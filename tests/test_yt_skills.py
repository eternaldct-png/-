"""YouTube の離脱分析（yt-retention）とネタ探し（yt-ideas）の計算をチェックする。"""
import importlib.util
from pathlib import Path

import pytest

SKILLS = Path(__file__).resolve().parent.parent / ".claude/skills"


def load(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


outliers = load(SKILLS / "yt-ideas/outliers.py")
retention = load(SKILLS / "yt-retention/retention.py")


@pytest.mark.parametrize("text,expected", [
    ("12,400", 12400), ("1.2万 回視聴", 12000), ("3億", 300000000), ("12.4K views", 12400),
    ("８５０回", 850), ("0", 0), ("", None), ("非公開", None),
])
def test_views(text, expected):
    assert outliers.views(text) == expected


def test_small_channel_breakout_beats_big_channel_and_formats_are_separate(tmp_path):
    rows = ["channel\tformat\tviews\ttitle\turl"]
    rows += [f"大手\tショート\t{v}\t大手の動画\t" for v in ("100万", "110万", "120万")]
    rows += [f"小さい\tショート\t{v}\t{t}\t" for v, t in (("1000", "a"), ("1000", "b"), ("8000", '伸びた"動画|'))]
    rows += ["小さい\t長尺\t50\t1本だけ\t", "小さい\tショート\t\t再生数なし\t"]
    path = tmp_path / "videos.tsv"
    path.write_text("\n".join(rows), encoding="utf-8")
    vids, skipped = outliers.load(path)
    ranked, thin = outliers.rank(vids)
    assert (ranked[0]["title"], ranked[0]["x"]) == ('伸びた"動画|', 8)
    assert thin == ["小さい（長尺）"] and skipped == 1
    assert '伸びた"動画\\|' in outliers.markdown(ranked)


def test_short_video_drop_inside_first_30_seconds_is_found(tmp_path, capsys):
    curve = tmp_path / "curve.txt"
    curve.write_text("0:00 100%\n0:03 80%\n0:06 79%\n0:09 78%\n0:12 77%\n0:14 55%\n０:１８ ５４％\n0:22 53%\n", encoding="utf-8")
    srt = tmp_path / "a.srt"
    srt.write_text("1\n00:00:00,000 --> 00:00:03,000\n夫が帰ってこない\n\n2\n00:00:11,000 --> 00:00:14,000\nその前に自己紹介です\n", encoding="utf-8")
    retention.drops(retention.read_curve(curve), retention.read_srt(srt), 3)
    out = capsys.readouterr().out
    assert "冒頭3秒: 20ポイント減" in out
    assert "1. 0:12〜0:14: 77% → 55%" in out and "その前に自己紹介です" in out
    assert "2. " not in out


def test_note_keeps_one_row_and_rejects_unknown_account(tmp_path):
    path = tmp_path / "research/notes.md"
    for _ in range(2):
        retention.note("drama-youtube", "夫婦|第1話", "0:12", "前置きが\n長い", "事件から始める", "1200", path)
    text = path.read_text(encoding="utf-8")
    assert text.count("# 離脱メモ") == 1
    assert text.count("| drama-youtube | 夫婦｜第1話 | 0:12 | 前置きが 長い | 事件から始める | 1200 |") == 2
    with pytest.raises(SystemExit):
        retention.note("nai", "x", "0:01", "x", "x", "1", path)
