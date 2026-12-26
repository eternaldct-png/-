import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools/reel_maker"))
import reel  # noqa: E402


def test_saved_scripts_are_valid():
    files = list((ROOT / "instagram/reels").glob("*/reel.yaml"))
    assert files
    for f in files:
        assert reel.validate(yaml.safe_load(f.read_text(encoding="utf-8"))) == [], f


def test_every_scene_type_and_design_exists_in_template_and_docs():
    html = (reel.HERE / "template.html").read_text(encoding="utf-8")
    doc = (ROOT / "docs/apps/reel-maker.md").read_text(encoding="utf-8")
    for t in reel.NEED:
        assert f"\n{t}(s)" in html and f"| `{t}` |" in doc, t
    for d in reel.DESIGNS:
        assert f"body.{d}{{" in html and f"\n{d}(t)" in html and f"| `{d}` |" in doc, d


def test_validate_tells_what_to_fix():
    d = {"design": "x", "scenes": [{"type": "turn", "say": ["あ" * 17], "from": "A"}, {"type": "zzz"}]}
    text = "\n".join(reel.validate(d))
    for word in ("design", "to が無い", "16文字まで", "zzz"):
        assert word in text


def test_match_survives_misheard_words():
    words = [("事務所", 0.0, 0.6), ("に", 0.6, 0.7), ("ハイル前", 0.7, 1.2), ("費用", 2.0, 2.4), ("は?", 2.4, 2.6)]
    a, b = reel.match(["事務所に入る前、", "費用は？"], words)
    assert a[0] == 0 and 1.1 <= a[1] <= 1.3 and a[2] < 1
    assert b == [2.0, 2.6, 1.0]


def test_match_reports_missing_line_and_keeps_order():
    out = reel.match(["こんにちは", "読んでいない行", "さようなら"], [("こんにちは", 0, 1), ("さようなら", 2, 3)])
    assert out[1][2] < 0.6
    assert all(x[0] < x[1] for x in out) and all(x[1] <= y[0] for x, y in zip(out, out[1:]))


def test_scenes_cover_whole_video():
    d = {"scenes": [{"type": "title", "say": ["あ", "い"]}, {"type": "point", "say": ["う"]}]}
    s = reel.scenes_of(d, reel.estimate(["あ", "い", "う"]), 5.0)
    assert s[0]["t0"] == 0 and s[0]["t1"] == s[1]["t0"] and s[1]["t1"] == 5.0
    assert [c[2] for c in s[0]["cues"]] == ["あ", "い"]


def test_no_paid_service_or_private_address():
    text = "".join(p.read_text(encoding="utf-8") for p in reel.HERE.iterdir() if p.is_file())
    for word in ("api_key", "API_KEY", "@gmail", "/tmp/claude"):
        assert word not in text


def test_snap_moves_captions_to_where_the_voice_starts():
    out = reel.snap([[0.0, 1.0, 1.0], [1.0, 2.4, 1.0], [2.4, 3.0, 1.0]], [(0.95, 1.3), (1.7, 1.9)])
    assert out == [[0.0, 0.95, 1.0], [1.3, 2.4, 1.0], [2.4, 3.0, 1.0]]
