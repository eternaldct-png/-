"""台本（reel.yaml）と録音から、縦型リールを1本作る。使い方は docs/apps/reel-maker.md。

  python3 tools/reel_maker/reel.py voice  録音.m4a 作業フォルダ [--keep 1.8-3.9,9.5-12.0]
  python3 tools/reel_maker/reel.py align  reel.yaml 作業フォルダ
  python3 tools/reel_maker/reel.py check  reel.yaml 作業フォルダ [--design stage]
  python3 tools/reel_maker/reel.py render reel.yaml 作業フォルダ [--design stage] [--seconds 10]
"""
import argparse
import difflib
import json
import os
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
DESIGNS = {"tunnel": "枠の中を奥へ進む（濃紺×黄）", "stage": "ステージ（黒×ピンク紫）",
           "note": "ノート（生成り×赤・手書き風）", "window": "画面操作（白×青）"}
NEED = {"title": ["lines"], "choices": ["items", "label"], "number": ["n", "label"], "rows": ["items"],
        "turn": ["from", "to"], "calendar": ["label"], "compare": ["badge", "top", "bottom"],
        "list": ["title", "items"], "facts": ["title", "cards"], "check": ["paper", "label"],
        "chat": ["title", "message"], "point": ["lines"], "person": ["clip"]}
JUMP = {"title", "number", "list", "facts", "chat", "person"}  # 大きく切り替える場面
SR = 44100


def load(path, design=None):
    d = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    d["design"] = design or d.get("design", "tunnel")
    errors = validate(d)
    if errors:
        sys.exit("reel.yaml を直してください:\n- " + "\n- ".join(errors))
    return d


def validate(d):
    e = []
    if d.get("design") not in DESIGNS:
        e.append(f"design は {'・'.join(DESIGNS)} のどれか（今: {d.get('design')}）")
    if not d.get("scenes"):
        e.append("scenes が空")
    for i, s in enumerate(d.get("scenes") or [], 1):
        kind = s.get("type")
        if kind not in NEED:
            e.append(f"場面{i}: type「{kind}」は使えない（{'・'.join(NEED)}）")
            continue
        e += [f"場面{i}（{kind}）: {k} が無い" for k in NEED[kind] if s.get(k) in (None, "", [])]
        if not s.get("say"):
            e.append(f"場面{i}: say（セリフ）が無い")
        e += [f"場面{i}: 字幕は16文字まで「{x}」（{len(x)}文字）" for x in s.get("say") or []
              if len(x) > 16 and not s.get("hide_caption")]
    return e


def norm(text):
    text = unicodedata.normalize("NFKC", text).lower()
    return "".join(c for c in text if unicodedata.category(c)[0] in "LN" or c == "ー")


def match(captions, words):
    """文字起こし words=[(文字, 開始, 終了)] から、各字幕の (開始, 終了, 一致率) を出す。"""
    chars = []
    for w, a, b in words:
        n = norm(w)
        chars += [(c, a + (b - a) * k / len(n), a + (b - a) * (k + 1) / len(n)) for k, c in enumerate(n)]
    script = "".join(norm(c) for c in captions)
    if not chars or not script:
        raise ValueError("文字起こしか台本が空です")
    to = {}
    for m in difflib.SequenceMatcher(None, script, "".join(c[0] for c in chars), autojunk=False).get_matching_blocks():
        to.update({m.a + k: m.b + k for k in range(m.size)})
    known = sorted(to)

    def find(i, end):
        if i in to:
            return chars[to[i]][2 if end else 1]
        lo, hi = [k for k in known if k < i], [k for k in known if k > i]
        a = (lo[-1], chars[to[lo[-1]]][2]) if lo else (-1, chars[0][1])
        b = (hi[0], chars[to[hi[0]]][1]) if hi else (len(script), chars[-1][2])
        return a[1] + (b[1] - a[1]) * (i - a[0]) / (b[0] - a[0])
    out, pos = [], 0
    for c in captions:
        n = len(norm(c))
        hit = sum(k in to for k in range(pos, pos + n)) / n
        out.append([round(find(pos, False), 2), round(find(pos + n - 1, True), 2), round(hit, 2)])
        pos += n
    for a, b in zip(out, out[1:]):  # 前後が逆にならないようにする
        b[0] = max(b[0], a[0] + 0.1)
        a[1] = max(a[0] + 0.1, min(a[1], b[0]))
    out[-1][1] = max(out[-1][1], out[-1][0] + 0.1)
    return out


def snap(times, quiet):
    """文字起こしの時刻は直前の無音を含むことがあるので、無音 quiet=[(開始, 終了)] を外して声の始まり・終わりに合わせる。"""
    out = []
    for a, b, hit in times:
        for q0, q1 in quiet:
            if q0 - 0.12 <= a < q1 < b - 0.1:
                a = q1
        for q0, q1 in quiet:
            if a + 0.1 < q0 < b <= q1 + 0.12:
                b = q0
        out.append([round(a, 2), round(b, 2), hit])
    return out


def silences(a, sr=SR):
    """0.15秒以上の無音の (開始, 終了)。"""
    import numpy as np
    step = sr // 100
    level = np.array([np.sqrt(np.mean(a[i:i + step] ** 2)) for i in range(0, len(a) - step, step)])
    out, start = [], None
    for i, q in enumerate(np.append(level < np.percentile(level, 95) * 0.06, False)):
        if q and start is None:
            start = i
        elif not q and start is not None:
            if i - start >= 15:
                out.append((start / 100, i / 100))
            start = None
    return out


def estimate(captions):
    """録音が無いときの仮の時刻（1秒7文字）。"""
    t, out = 0.15, []
    for c in captions:
        d = max(0.5, len(norm(c)) / 7)
        out.append([round(t, 2), round(t + d, 2), 1.0])
        t += d + 0.12
    return out


def captions_of(d):
    return [c for s in d["scenes"] for c in s["say"]]


def scenes_of(d, times, total):
    out, i = [], 0
    for s in d["scenes"]:
        cues = [[times[i + k][0], times[i + k][1], c] for k, c in enumerate(s["say"])]
        i += len(cues)
        out.append({**s, "cues": cues, "jump": s.get("jump", s["type"] in JUMP), "t0": max(0, round(cues[0][0] - 0.08, 2))})
    out[0]["t0"] = 0
    for a, b in zip(out, out[1:]):
        a["t1"] = b["t0"]
    out[-1]["t1"] = total
    return out


def run(cmd, **k):
    return subprocess.run([str(c) for c in cmd], check=True, **k)


def pcm(path, sr=SR):
    import numpy as np
    raw = run(["ffmpeg", "-v", "error", "-i", path, "-ac", 1, "-ar", sr, "-f", "f32le", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.float32)


def voice(src, work, keep=None):
    """使う区間だけをつなぎ、長い間を詰め、音量をそろえて narration.mp3 にする。"""
    import numpy as np
    a = pcm(src)
    step = SR // 50
    level = np.array([np.sqrt(np.mean(a[i:i + step] ** 2)) for i in range(0, len(a) - step, step)])
    loud = level > max(0.006, np.percentile(level, 95) * 0.04)
    spans = []
    for i in np.flatnonzero(loud):
        if spans and i - spans[-1][1] <= 14:
            spans[-1][1] = i
        else:
            spans.append([i, i])
    spans = [(s / 50, (e + 1) / 50) for s, e in spans if e - s >= 4]
    if keep:
        ranges = [tuple(map(float, r.split("-"))) for r in keep.split(",")]
        spans = [(max(s, r0), min(e, r1)) for r0, r1 in ranges for s, e in spans if min(e, r1) - max(s, r0) > 0.08]
    if not spans:
        sys.exit("声が見つかりません")
    fade, out = int(0.012 * SR), [np.zeros(int(0.1 * SR), np.float32)]
    for s, e in spans:
        x = a[max(0, int((s - 0.05) * SR)):int((e + 0.09) * SR)].copy()
        w = np.linspace(0, 1, fade)
        x[:fade] *= w
        x[-fade:] *= w[::-1]
        out += [x, np.zeros(int(0.16 * SR), np.float32)]
    out.append(np.zeros(int(0.9 * SR), np.float32))
    run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", SR, "-ac", 1, "-i", "-", "-af",
         "highpass=f=70,acompressor=threshold=-20dB:ratio=2.5:attack=8:release=120,loudnorm=I=-15:TP=-1.5:LRA=7",
         "-ar", SR, "-ac", 2, "-b:a", "192k", work / "narration.mp3"], input=np.concatenate(out).astype(np.float32).tobytes())
    (work / "times.json").unlink(missing_ok=True)
    print(f"{work / 'narration.mp3'}（{sum(map(len, out)) / SR:.1f}秒）")


def align(d, work, model):
    import whisper
    r = whisper.load_model(model).transcribe(str(work / "narration.mp3"), language="ja", word_timestamps=True,
                                             condition_on_previous_text=False, fp16=False)
    words = [(w["word"], float(w["start"]), float(w["end"])) for s in r["segments"] for w in s["words"]]
    caps = captions_of(d)
    times = snap(match(caps, words), silences(pcm(work / "narration.mp3")))
    (work / "times.json").write_text(json.dumps({"captions": caps, "times": times}, ensure_ascii=False), encoding="utf-8")
    for c, (a, b, hit) in zip(caps, times):
        print(f"{a:6.2f}〜{b:6.2f} {c}" + ("" if hit >= 0.6 else f"  ← 録音と合わない（一致{hit:.0%}）。聞いて確かめる"))


def sounds(scenes, total):
    """効果音を計算で作る（外部の素材を使わない）。"""
    import numpy as np
    o, rg = np.zeros(int(total * SR)), np.random.default_rng(3)

    def add(t, x, g):
        i = max(0, int(t * SR))
        x = x[:max(0, len(o) - i)]
        o[i:i + len(x)] += x * g

    def whoosh(d):
        m, w = int(d * SR), 1024
        x, y, h, f = rg.normal(size=m), np.zeros(m), np.hanning(w), np.fft.rfftfreq(w, 1 / SR)
        for i in range(0, m - w, w // 2):
            c = 400 + 3200 * np.sin(np.pi * i / m)
            y[i:i + w] += np.fft.irfft(np.fft.rfft(x[i:i + w] * h) * np.exp(-((f - c) / (c * 0.5)) ** 2))
        y *= np.sin(np.pi * np.arange(m) / m) ** 2
        return y / np.abs(y).max()
    t = np.arange(int(0.11 * SR)) / SR
    pop = np.sin(2 * np.pi * (520 * t + 1560 * t * t)) * np.exp(-t * 38) * np.minimum(1, t * 600)
    t = np.arange(int(0.6 * SR)) / SR
    ding = (np.sin(2 * np.pi * 1318 * t) + 0.5 * np.sin(2 * np.pi * 1976 * t)) * np.exp(-t * 8) * np.minimum(1, t * 300) / 1.5
    for i, s in enumerate(scenes):
        if i and not s.get("quiet"):
            add(s["t0"] - 0.2, whoosh(0.42 if s["jump"] else 0.32), 0.10 if s["jump"] else 0.05)
        if s["type"] == "chat":
            add(s["cues"][min(1, len(s["cues"]) - 1)][0] + 0.95, ding, 0.10)
        elif s["type"] != "list" and not s.get("quiet"):
            for c in s["cues"][1:]:
                add(c[0], pop, 0.13)
    return o.astype(np.float32)


def fonts():
    """書体を npm から取り、@font-face を返す（どちらも SIL Open Font License）。"""
    base = Path(os.environ.get("REEL_FONTS", Path.home() / ".cache/reel_maker"))
    css = ""
    for name, pack, weights in (("Noto", "noto-sans-jp", (700, 900)), ("Klee", "klee-one", (600,))):
        d = base / pack
        if not (d / "package/files").exists():
            d.mkdir(parents=True, exist_ok=True)
            tgz = run(["npm", "pack", f"@fontsource/{pack}", "--silent"], cwd=d, capture_output=True, text=True).stdout.split()[-1]
            run(["tar", "xzf", tgz], cwd=d)
        for w in weights:
            for sub, rng in (("japanese", ""), ("latin", ";unicode-range:U+0020-007E")):
                css += f"@font-face{{font-family:{name};font-weight:{w};src:url(file://{d}/package/files/{pack}-{sub}-{w}-normal.woff2){rng}}}\n"
    return css


def page(d, work):
    """画面のデータを作る。返り値は (場面, 秒数)。"""
    import numpy as np
    caps, mp3, tj = captions_of(d), work / "narration.mp3", work / "times.json"
    env = []
    if mp3.exists():
        if not tj.exists():
            sys.exit("先に align を実行してください（声と字幕の時刻合わせ）")
        saved = json.loads(tj.read_text(encoding="utf-8"))
        if saved["captions"] != caps:
            sys.exit("セリフが変わっています。align をもう一度実行してください")
        a, times = pcm(mp3), saved["times"]
        total, n = len(a) / SR, SR // 30
        env = [float(np.sqrt(np.mean(a[i:i + n] ** 2))) for i in range(0, len(a), n)]
        top = max(env) or 1
        env = [round(x / top, 3) for x in env]
    else:
        print("録音が無いので、仮の時刻で作ります（音なし）")
        times = estimate(caps)
        total = times[-1][1] + 1
        env = [round(abs(np.sin(i / 4)) * 0.6, 3) for i in range(int(total * 30))]
    scenes = scenes_of(d, times, total)
    for i, s in enumerate(scenes):
        if s["type"] == "list" and s["t1"] - s["t0"] < 3.5:
            print(f"注意: 場面{i + 1}の一覧が{s['t1'] - s['t0']:.1f}秒。保存・スクショ用に3.5秒以上ほしい")
        if s["type"] == "person":
            clip = Path(s["clip"]) if Path(s["clip"]).is_absolute() else work / s["clip"]
            f = work / f"clip{i}"
            f.mkdir(exist_ok=True)
            run(["ffmpeg", "-v", "error", "-y", "-ss", s.get("start", 0), "-i", clip, "-t", s["t1"] - s["t0"] + 0.2,
                 "-vf", "fps=30,scale=720:-2", "-q:v", 3, f / "%05d.jpg"])
            s["dir"], s["frames"] = f"file://{f}", len(list(f.glob("*.jpg")))
    data = json.dumps({"design": d["design"], "scenes": scenes, "env": env}, ensure_ascii=False).replace("</", "<\\/")
    html = (HERE / "template.html").read_text(encoding="utf-8")
    (work / "page.html").write_text(html.replace("/*FONTS*/", fonts()).replace("/*DATA*/", f"const D={data};"), encoding="utf-8")
    return scenes, total


def check(d, work):
    scenes, total = page(d, work)
    for f in work.glob("still*.jpg"):
        f.unlink()
    run(["node", HERE / "render.js", work, "stills"])
    out = work / f"check_{d['design']}.jpg"
    rows = -(-len(scenes) // 5)
    run(["ffmpeg", "-v", "error", "-y", "-framerate", 1, "-i", work / "still%02d.jpg", "-vf", f"scale=300:-1,tile=5x{rows}", "-frames:v", 1, out])
    print(f"{out}（{len(scenes)}場面・{total:.1f}秒）")


def render(d, work, seconds=None):
    scenes, total = page(d, work)
    total = min(total, seconds or total)
    frames, n = int(total * 30), max(1, min(4, os.cpu_count() or 1))
    jobs = [subprocess.Popen(["node", str(HERE / "render.js"), str(work), "frames", str(k), str(n), str(frames)]) for k in range(n)]
    if any([j.wait() for j in jobs]):
        sys.exit("書き出しに失敗しました")
    (work / "parts.txt").write_text("".join(f"file p{k}.mp4\n" for k in range(n)))
    sounds(scenes, total).tofile(work / "sfx.f32")
    out = work / f"reel_{d['design']}{'_preview' if seconds else ''}.mp4"
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "concat", "-i", work / "parts.txt", "-f", "f32le", "-ar", SR, "-ac", 1, "-i", work / "sfx.f32"]
    mix = "[1:a]aformat=channel_layouts=stereo[a]"
    if (work / "narration.mp3").exists():
        cmd += ["-i", work / "narration.mp3"]
        mix = "[1:a]aformat=channel_layouts=stereo[s];[2:a][s]amix=inputs=2:normalize=0,alimiter=limit=0.85[a]"
    run(cmd + ["-filter_complex", mix, "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
               "-t", frames / 30, "-movflags", "+faststart", out])
    print(f"{out}（{frames / 30:.1f}秒）")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("step", choices=["voice", "align", "check", "render"])
    p.add_argument("source")
    p.add_argument("work", type=lambda x: Path(x).resolve())
    p.add_argument("--keep", help="使う区間（秒）。言い直しを外すとき")
    p.add_argument("--design", choices=list(DESIGNS))
    p.add_argument("--seconds", type=float, help="最初の数秒だけ書き出す")
    p.add_argument("--model", default="turbo")
    a = p.parse_args()
    a.work.mkdir(parents=True, exist_ok=True)
    if a.step == "voice":
        return voice(a.source, a.work, a.keep)
    d = load(a.source, a.design)
    if a.step == "align":
        return align(d, a.work, a.model)
    return check(d, a.work) if a.step == "check" else render(d, a.work, a.seconds)


if __name__ == "__main__":
    main()
