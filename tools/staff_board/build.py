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

# リール1本分のファイル → 書いた社員
REEL_FILES = {
    "01_research_trend.md": ["ig-trend-researcher"],
    "01_research_viral.md": ["ig-viral-collector"],
    "02_plan.md": ["ig-idea-generator", "ig-structure-designer", "ig-hook-writer"],
    "03_script.md": ["ig-script-writer"],
    "03_script_title.md": ["ig-title-writer"],
    "03_script_caption.md": ["ig-caption-writer"],
    "04_review.md": ["ig-fact-checker", "ig-content-reviewer"],
    "05_edit.md": ["ig-video-editor"],
    "05_edit_bgm.md": ["ig-bgm-selector"],
    "05_edit_sfx.md": ["ig-sfx-designer"],
    "05_edit_thumbnail.md": ["ig-thumbnail-designer"],
    "06_result.md": ["ig-data-analyst", "ig-improvement-advisor"],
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


def history():
    out = []
    for folder in sorted((ROOT / "instagram/reels").glob("????-??-??_*"), reverse=True):
        for name, ids in REEL_FILES.items():
            path = folder / name
            if path.exists():
                out.append({"date": folder.name[:10], "theme": folder.name[11:], "file": name,
                            "staff": ids, "text": path.read_text(encoding="utf-8")})
    return out


def build(dest):
    dest.mkdir(parents=True, exist_ok=True)
    data = {"staff.json": {"staff": staff(), "common": common()}, "history.json": history()}
    for name, value in data.items():
        (dest / name).write_text(json.dumps(value, ensure_ascii=False, indent=1), encoding="utf-8")
    shutil.copy(HERE / "index.html", dest / "index.html")
    return data


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    made = build(Path(sys.argv[1]))
    print(f"社員 {len(made['staff.json']['staff'])}人・過去の成果物 {len(made['history.json'])}件")
