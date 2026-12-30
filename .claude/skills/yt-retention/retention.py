#!/usr/bin/env python3
"""retention.py - 視聴者が離れた秒と、その時に話していた内容を出す。

  python3 .claude/skills/yt-retention/retention.py drops curve.txt [--srt 字幕.srt] [--top 3] [--intro 秒]
      curve.txt は視聴者維持率のグラフを1行1点で写したもの（「0:42 61%」「42,61」）。
      急に下がった所、見返された所と、その時の字幕を出す。
      冒頭の下がりは別枠で出す。冒頭の長さは、3分以内なら3秒、それより長ければ30秒（--intro で変更可）。

  python3 .claude/skills/yt-retention/retention.py note --account drama-youtube --title "動画名" \\
      --at 0:12 --why "離れた理由" --fix "次の直し方" --views 1200
      instagram/research/retention_notes.md に1件追記する。台本担当が書く前に読む。

Python 3 だけで動く。外部には何も送らない。
元: pedrambuilds/youtube-agent-skill（MIT。../YT-LICENSE）
"""
import argparse
import datetime
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
NOTES = ROOT / 'instagram/research/retention_notes.md'
ACCOUNTS = ROOT / 'persona/sns_accounts.yaml'
SHORT_MAX = 180  # YouTubeショートの上限（秒）


def secs(s):
    s = s.strip().replace(',', '.')
    v = 0.0
    for p in s.split(':'):
        v = v * 60 + float(p)
    return v


def clock(t):
    t = int(round(t))
    return f'{t // 3600}:{t % 3600 // 60:02d}:{t % 60:02d}' if t >= 3600 else f'{t // 60}:{t % 60:02d}'


def read_curve(path):
    pts = []
    with open(path, encoding='utf-8-sig') as f:
        for line in f:
            line = unicodedata.normalize('NFKC', line)
            m = re.match(r'\s*([\d:.]+)\s*[,;\t ]\s*([\d.]+)\s*%?', line)
            if m:
                pts.append((secs(m.group(1)), float(m.group(2))))
    pts.sort()
    out = []
    for t, p in pts:
        if out and t == out[-1][0]:
            continue
        out.append((t, p))
    return out


def read_plain(text):
    """YouTube の「文字起こしを表示」から写した文（時刻のあとに言葉）を読む。"""
    starts, pending = [], None
    for line in text.split('\n'):
        line = line.strip()
        if not line:
            continue
        m = re.match(r'^((?:\d{1,2}:)?\d{1,2}:\d{2})\s*(.*)$', line)
        if m:
            pending = secs(m.group(1))
            if m.group(2):
                starts.append((pending, m.group(2))); pending = None
        elif pending is not None:
            starts.append((pending, line)); pending = None
        elif starts:
            starts[-1] = (starts[-1][0], starts[-1][1] + ' ' + line)
    return [(t, min(starts[i + 1][0], t + 10) if i + 1 < len(starts) else t + 5, w) for i, (t, w) in enumerate(starts)]


def read_srt(path):
    with open(path, encoding='utf-8-sig') as f:
        text = f.read().replace('\r\n', '\n')
    if '-->' not in text:
        return read_plain(text)
    cues = []
    for block in re.split(r'\n\s*\n', text.strip()):
        lines = block.strip().split('\n')
        for i, line in enumerate(lines):
            m = re.match(r'\s*([\d:.,]+)\s*-->\s*([\d:.,]+)', line)
            if m:
                words = re.sub(r'<[^>]+>', '', ' '.join(l.strip() for l in lines[i + 1:] if l.strip()))
                cues.append((secs(m.group(1)), secs(m.group(2)), words))
                break
    return cues


def said_at(cues, a, b):
    """下がる少し前から下がり終わるまでの発言。人は直前に聞いたことで離れるため。"""
    lo = max(0.0, a - 4)
    return ' '.join(w for s, e, w in cues if e > lo and s < b + 0.5)


def drops(curve, cues, top, intro_s=None):
    if len(curve) < 3:
        sys.exit('グラフの点が3つ以上必要です')
    if intro_s is None:
        intro_s = 3 if curve[-1][0] <= SHORT_MAX else 30
    steps = []
    for (t0, p0), (t1, p1) in zip(curve, curve[1:]):
        dt = max(t1 - t0, 0.001)
        steps.append({'a': t0, 'b': t1, 'from': p0, 'to': p1, 'rate': (p0 - p1) / dt * 10})
    # 普段の下がり方: 冒頭のあと、10秒あたりの下がり幅の中央値
    body = sorted(s['rate'] for s in steps if s['a'] >= intro_s and s['rate'] > 0) or [0.0]
    typical = body[len(body) // 2]
    steep = max(3 * typical, 1.5)
    # それよりずっと速く下がった区間を拾い、続いていれば1つにまとめる
    falls, cur = [], None
    for i, s in enumerate(steps):
        if s['a'] >= intro_s and s['rate'] >= steep:
            if cur and abs(cur['b'] - s['a']) < 1e-6:
                cur.update(b=s['b'], to=s['to'])
            else:
                cur = dict(s, rose=0.0)
                # 見返しで上がった直後に元へ戻るのは、離脱に数えない
                j = i - 1
                while j >= 0 and steps[j]['to'] > steps[j]['from']:
                    cur['rose'] += steps[j]['to'] - steps[j]['from']; j -= 1
                falls.append(cur)
        else:
            cur = None
    for f in falls:
        f['lost'] = f['from'] - f['to'] - f['rose']
        f['rate'] = (f['from'] - f['to']) / max(f['b'] - f['a'], 0.001) * 10
    later = [f for f in falls if f['lost'] >= 1.0]
    intro = [s for s in steps if s['a'] < intro_s]
    ranked = sorted(later, key=lambda f: f['lost'] * f['rate'], reverse=True)[:top]
    spikes, up = [], None
    for st in steps:
        if st['to'] > st['from']:
            if up and abs(up['b'] - st['a']) < 1e-6:
                up.update(b=st['b'], to=st['to'])
            else:
                up = dict(st); spikes.append(up)
        else:
            up = None
    spikes = sorted((x for x in spikes if x['to'] - x['from'] >= 1.0), key=lambda x: x['to'] - x['from'], reverse=True)

    end = curve[-1]
    print(f'{len(curve)}点、{clock(curve[0][0])}〜{clock(end[0])}。最後まで残った割合 {end[1]:.0f}%')
    if intro:
        lost = curve[0][1] - min(p for t, p in curve if t <= max(intro_s, intro[0]['b']))
        print(f'\n冒頭{intro_s:g}秒: {lost:.0f}ポイント減（どの動画でも減る所。フックの強さを見る）')
        if cues:
            print(f'   発言: 「{said_at(cues, 0, intro_s) or "（字幕なし）"}」')
    print('\n冒頭のあと、急に下がった所:' if ranked else '\n冒頭のあとに、急に下がった所はありません。')
    for i, f in enumerate(ranked, 1):
        sharp = f['rate'] / typical if typical > 0 else 0
        print(f'\n{i}. {clock(f["a"])}〜{clock(f["b"])}: {f["from"]:.0f}% → {f["to"]:.0f}%'
              f'（{f["lost"]:.0f}ポイント減' + (f'、普段の{sharp:.1f}倍の速さ' if sharp >= 1.5 else '') + '）')
        if cues:
            print(f'   発言: 「{said_at(cues, f["a"], f["b"]) or "（字幕なし）"}」')
    if spikes:
        print('\n見返された所（線が上がった所）:')
        for s in spikes[:3]:
            print(f'   {clock(s["a"])}〜{clock(s["b"])}: +{s["to"] - s["from"]:.0f}ポイント'
                  + (f' 「{said_at(cues, s["a"], s["b"])}」' if cues else ''))


def account_ids():
    return re.findall(r'^\s*- \{id: ([\w-]+),', ACCOUNTS.read_text(encoding='utf-8'), re.M)


def note(account, title, at, why, fix, views, path=NOTES):
    if account not in account_ids():
        sys.exit(f'{account} は persona/sns_accounts.yaml にありません: {", ".join(account_ids())}')
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists()
    with open(path, 'a', encoding='utf-8') as f:
        if new:
            f.write('# 離脱メモ\n\n視聴者が離れた所・理由（推測）・次の直し方。台本を書く前に、同じアカウントの行を読む。\n\n'
                    '| 日付 | アカウント | 動画 | 秒 | 離れた理由（推測） | 次の直し方 | 再生数 |\n|---|---|---|---|---|---|---|\n')
        cells = [datetime.date.today().isoformat(), account, title, at, why, fix, views]
        f.write('| ' + ' | '.join(' '.join(str(c).replace('|', '｜').split()) for c in cells) + ' |\n')
    print(f'追記しました: {path}')


def main():
    ap = argparse.ArgumentParser(description='視聴者が離れた所を探す')
    sub = ap.add_subparsers(dest='cmd', required=True)
    d = sub.add_parser('drops')
    d.add_argument('curve')
    d.add_argument('--srt')
    d.add_argument('--top', type=int, default=3)
    d.add_argument('--intro', type=float)
    n = sub.add_parser('note')
    for name in ('account', 'title', 'at', 'why', 'fix'):
        n.add_argument(f'--{name}', required=True)
    n.add_argument('--views', default='未取得')
    args = ap.parse_args()
    if args.cmd == 'drops':
        drops(read_curve(args.curve), read_srt(args.srt) if args.srt else [], args.top, args.intro)
    else:
        note(args.account, args.title, args.at, args.why, args.fix, args.views)


if __name__ == '__main__':
    main()
