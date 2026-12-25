"""AI社員ボードに、正本の社員全員と必要な情報が載るかをチェックする。"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools/staff_board"))
import build as board  # noqa: E402


def test_all_staff_have_what_the_page_shows():
    staff = board.staff()
    assert {s["id"] for s in staff} == {p.stem for p in (ROOT / ".claude/agents").glob("*.md")}
    for s in staff:
        assert s["role"] and s["duty"] and s["todo"] and s["output"], s["id"]


def test_rules_reach_every_staff():
    team = board.common()["team"]
    for word in ("人の悪口", "保存数", "ひらがな", "自社で"):
        assert word in team


def test_reel_flow_uses_existing_staff():
    ids = {s["id"] for s in board.staff()}
    flow = re.search(r"const FLOW=(.*);", board.HERE.joinpath("index.html").read_text(encoding="utf-8")).group(1)
    assert set(re.findall(r"'(ig-[a-z-]+)'", flow)) <= ids
    assert {i for v in board.REEL_FILES.values() for i in v} <= ids
