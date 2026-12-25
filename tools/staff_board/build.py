#!/usr/bin/env python3
"""AI社員ボード（claude.ai のページ）に載せるデータを、リポジトリの正本から作る。

  python3 tools/staff_board/build.py <出力フォルダ>

出力フォルダに index.html・staff.json・history.json ができる。使い方は docs/apps/staff-board.md。
"""
import json
import re
import shutil
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent

# リール1本分のファイル → {書いた社員: その社員が書いた「## 見出し」の先頭の文字（空ならファイル全部）}
REEL_FILES = {
    "01_research_trend.md": {"ig-trend-researcher": ()},
    "01_research_viral.md": {"ig-viral-collector": ()},
    "02_plan.md": {"ig-idea-generator": ("ネタ出し",), "ig-structure-designer": ("構成",), "ig-hook-writer": ("フック",)},
    "03_script.md": {"ig-script-writer": ()},
    "03_script_title.md": {"ig-title-writer": ()},
    "03_script_caption.md": {"ig-caption-writer": ()},
    "04_review.md": {"ig-fact-checker": ("事実確認",), "ig-content-reviewer": ("最終レビュー", "再レビュー")},
    "05_edit.md": {"ig-video-editor": ()},
    "05_edit_bgm.md": {"ig-bgm-selector": ()},
    "05_edit_sfx.md": {"ig-sfx-designer": ()},
    "05_edit_thumbnail.md": {"ig-thumbnail-designer": ()},
    "06_result.md": {"ig-data-analyst": (), "ig-improvement-advisor": ()},
}


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def section(text, heading):
    """「## 見出し」や「### 見出し」の中身（次の同じ深さ以上の見出しか --- まで）。"""
    m = re.search(rf"(?ms)^(#+) [^\n]*{re.escape(heading)}[^\n]*\n(.*?)(?=^#{{1,3}} |^---$|\Z)", text)
    return m.group(2).strip() if m else ""


def staff():
    out = []
    for path in sorted((ROOT / ".claude/agents").glob("*.md")):
        _, head, body = path.read_text(encoding="utf-8").split("---\n", 2)
        meta = dict(re.findall(r"(?m)^(\w+):[ \t]*(.+)$", head))
        title = re.search(r"(?m)^# (.+)$", body)
        dept, _, role = (title.group(1) if title else path.stem).partition("／")
        out.append({
            "id": path.stem,
            "dept": dept.strip() if role else "その他",
            "role": (role or dept).strip(),
            "when": meta.get("description", "").strip('"'),
            "duty": section(body, "役割"),
            "todo": [line[2:] for line in section(body, "やること").splitlines() if line.startswith("- ")],
            "output": section(body, "出す物"),
            "web": "WebSearch" in meta.get("tools", ""),
            "script": "ig-script-writing" in meta.get("skills", ""),
            "body": body.strip(),
        })
    return out


def common():
    rules = read("CLAUDE.md")
    biz = yaml.safe_load(read("persona/sales_leads_config.yaml"))["business"]
    return {
        "team": "\n\n".join([
            read("docs/instagram_team.md"),
            "# インスタAI社員の絶対ルール\n" + section(rules, "インスタAI社員の絶対ルール"),
            "# 読み上げ文のコツ\n" + section(rules, "リールの読み上げ文"),
            "# 事業の情報（実績はここの事実だけ）\n" + "\n".join(
                [f"- {k}: {biz[k]}" for k in ("company", "service", "price_range", "offer")]
                + ["- 実績: " + a for a in biz["achievements"]]),
        ]),
        "script": read(".claude/skills/ig-script-writing/SKILL.md").split("---\n", 2)[2]
        + "\n\n# 見本/伸びた台本.md\n" + read("見本/伸びた台本.md"),
    }


def own_part(text, heads):
    """その社員の節だけを取り出す。見出しが見つからなければファイル全部を返す。"""
    parts = [p.strip() for p in re.split(r"(?m)^(?=## )", text) if heads and p[3:].startswith(heads)]
    return "\n\n".join(parts) or text


def accounts():
    """SNSアカウントの一覧。存在しない事業・SNS・種類を指していたら止める。"""
    cfg = yaml.safe_load(read("persona/sns_accounts.yaml"))
    persona = yaml.safe_load(read("persona/config.yaml"))
    out = []
    for a in cfg["accounts"]:
        biz, platform = cfg["businesses"][a["business"]], cfg["platforms"][a["platform"]]
        lines = [f"対象: {biz['name']}／{platform['name']}（{a['format']}）／@{a['handle']}／{a['kind']}",
                 f"目的: {biz['goal']}", f"ターゲット: {biz['target']}", f"CTA: {biz['cta']}",
                 f"「{a['kind']}」の作り方: {cfg['kinds'][a['kind']]}", f"{platform['name']}での書き方: {platform['write']}"]
        if biz.get("facts"):
            lines.append("使ってよい事実（ここに無い条件は「未確認」と書く）:\n" + "\n".join("- " + f for f in biz["facts"]))
        if a.get("note"):
            lines.append(f"注意: {a['note']}")
        if a["handle"] == persona["screen_name"].lstrip("@"):
            lines.append("人物設定: " + persona["bio"].strip().replace("\n", " ") + " 性格: " + "／".join(persona["personality"]))
        out.append({"id": a["id"], "biz": biz["name"], "platform": platform["name"], "format": a["format"],
                    "kind": a["kind"], "handle": a["handle"], "url": platform["url"].format(a["handle"]),
                    "brief": "\n".join(lines)})
    return {"default": cfg["default"], "list": out}


def history():
    out = []
    for folder in sorted((ROOT / "instagram/reels").glob("????-??-??_*"), reverse=True):
        for name, writers in REEL_FILES.items():
            path = folder / name
            if path.exists():
                text = path.read_text(encoding="utf-8")
                out += [{"date": folder.name[:10], "theme": folder.name[11:], "file": name,
                         "staff": who, "text": own_part(text, heads)} for who, heads in writers.items()]
    ideas = ROOT / "instagram/plan/ideas.md"  # ネタ帳は「## 日付 題名」ごとに1件
    if ideas.exists():
        for m in re.finditer(r"(?ms)^## (\d{4}-\d\d-\d\d) ([^\n]+)\n(.*?)(?=^## |\Z)", ideas.read_text(encoding="utf-8")):
            out.append({"date": m[1], "theme": m[2], "file": "ideas.md", "staff": "ig-idea-generator", "text": m[3].strip()})
    return sorted(out, key=lambda h: h["date"], reverse=True)


def build(dest):
    dest.mkdir(parents=True, exist_ok=True)
    data = {"staff.json": {"staff": staff(), "common": common(), "accounts": accounts()}, "history.json": history()}
    for name, value in data.items():
        (dest / name).write_text(json.dumps(value, ensure_ascii=False, indent=1), encoding="utf-8")
    shutil.copy(HERE / "index.html", dest / "index.html")
    return data


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    made = build(Path(sys.argv[1]))
    print(f"社員 {len(made['staff.json']['staff'])}人・過去の成果物 {len(made['history.json'])}件")
