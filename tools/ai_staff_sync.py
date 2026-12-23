#!/usr/bin/env python3
"""AI社員を Claude Code と Codex の両方で使えるようにそろえる。

正本は .claude/agents/<名前>.md。Codex 用の .codex/agents/<名前>.toml には、
正本を読ませる案内だけを書く（指示文を2か所に持たない）。

  python3 tools/ai_staff_sync.py          そろえる
  python3 tools/ai_staff_sync.py --check  ずれを表示するだけ（ずれがあれば終了コード1）

指示文が入った .toml（Codex で作った社員）があれば、指示文を正本に移してから案内に置き換える。
"""
import json
import re
import sys
from pathlib import Path

try:
    import tomllib
except ImportError:
    sys.exit("Python 3.11 以上で実行してください（例: python3.12 tools/ai_staff_sync.py）")

NAME = re.compile(r"[a-z0-9][a-z0-9_-]*")


def pointer(name):
    return (
        f"あなたはAI社員「{name}」です。作業の前に、リポジトリの `.claude/agents/{name}.md` を全部読み、"
        "そこに書かれた役割・出す物・ルールに従ってください。読めないときは作業せず、そのことを報告してください。"
    )


def read_md(path):
    """正本の先頭（--- で囲んだ部分）を {項目: 値} で返す。"""
    m = re.match(r"---\n(.*?)\n---\n", path.read_text(encoding="utf-8"), re.S)
    meta = dict(re.findall(r"(?m)^(\w+):[ \t]*(.+)$", m.group(1))) if m else {}
    if meta.get("name") != path.stem or not meta.get("description"):
        raise ValueError(f"{path}: name（ファイル名と同じ）と description が必要です")
    if meta["description"].startswith('"'):
        meta["description"] = json.loads(meta["description"])
    return meta


def to_toml(meta, extra):
    data = {"name": meta["name"], "description": meta["description"], **extra}
    data["developer_instructions"] = pointer(meta["name"])
    head = "# 自動生成。直すのは .claude/agents/ の正本 → python3 tools/ai_staff_sync.py\n"
    return head + "".join(f"{k} = {json.dumps(v, ensure_ascii=False)}\n" for k, v in data.items())


def plan(root):
    """そろえるために必要な書き込み {パス: 内容（None は削除）} を返す。"""
    md_dir, toml_dir = root / ".claude/agents", root / ".codex/agents"
    staff = {p.stem: read_md(p) for p in sorted(md_dir.glob("*.md"))}
    changes, extras = {}, {}
    for path in sorted(toml_dir.glob("*.toml")):
        data = tomllib.loads(path.read_text(encoding="utf-8"))
        name, text = data.pop("name", path.stem), data.pop("developer_instructions", "")
        description = data.pop("description", "")
        if not NAME.fullmatch(name) or not text or not description:
            raise ValueError(f"{path}: name（半角英数字と - _）・description・developer_instructions が必要です")
        if any(not isinstance(v, (str, int, bool)) for v in data.values()):
            raise ValueError(f"{path}: 表や一覧の設定は自動で移せません。手で確認してください")
        if text != pointer(name):
            if name in staff:
                raise ValueError(f"{path}: 「{name}」は正本にもいます。どちらを残すか決めてください")
            meta = {"name": name, "description": description}
            changes[md_dir / f"{name}.md"] = (
                f"---\nname: {name}\ndescription: {json.dumps(description, ensure_ascii=False)}\n---\n\n{text.strip()}\n"
            )
            staff[name] = meta
        if name not in staff or path.stem != name:
            changes[path] = None
        extras[name] = data
    for name, meta in staff.items():
        path, text = toml_dir / f"{name}.toml", to_toml(meta, extras.get(name, {}))
        if not path.exists() or path.read_text(encoding="utf-8") != text:
            changes[path] = text
    return changes


def main():
    root = Path(__file__).resolve().parent.parent
    try:
        changes = plan(root)
    except ValueError as e:
        sys.exit(f"中止しました（何も変更していません）: {e}")
    check = "--check" in sys.argv[1:]
    for path, text in changes.items():
        print("削除" if text is None else "書き込み", path.relative_to(root))
        if check:
            continue
        if text is None:
            path.unlink()
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
    if not changes:
        print("そろっています")
    return 1 if check and changes else 0


if __name__ == "__main__":
    sys.exit(main())
