"""AI社員が Claude Code と Codex の両方で同じように動く状態かをチェックする。"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
tomllib = pytest.importorskip("tomllib")
import ai_staff_sync as sync  # noqa: E402


def apply(root):
    for path, text in sync.plan(root).items():
        if text is None:
            path.unlink()
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")


@pytest.fixture
def repo(tmp_path):
    (tmp_path / ".claude/agents").mkdir(parents=True)
    (tmp_path / ".codex/agents").mkdir(parents=True)
    return tmp_path


def codex_agent(repo, text, file="uriage.toml"):
    (repo / ".codex/agents" / file).write_text(text, encoding="utf-8")


def test_repo_is_in_sync():
    assert sync.plan(ROOT) == {}, "python3 tools/ai_staff_sync.py を実行してください"


def test_codex_reads_the_same_rules_and_skills():
    assert (ROOT / "AGENTS.md").resolve() == ROOT / "CLAUDE.md"
    assert (ROOT / ".agents/skills").resolve() == ROOT / ".claude/skills"


def test_rules_fit_in_codex_limit():
    # Codex は 32KiB を超えた分を黙って切り捨てる
    assert (ROOT / "CLAUDE.md").stat().st_size < 32 * 1024


def test_codex_made_staff_moves_to_source_and_keeps_codex_settings(repo):
    codex_agent(repo, 'name = "uriage"\ndescription = "売上: 集計"\nmodel = "m"\ndeveloper_instructions = """\n数字は\n"原票"だけ\n"""\n')
    apply(repo)
    source = repo / ".claude/agents/uriage.md"
    assert '数字は\n"原票"だけ' in source.read_text(encoding="utf-8")
    assert sync.read_md(source)["description"] == "売上: 集計"
    toml = tomllib.loads((repo / ".codex/agents/uriage.toml").read_text(encoding="utf-8"))
    assert toml["model"] == "m" and "原票" not in toml["developer_instructions"]
    assert sync.plan(repo) == {}


def test_same_name_is_never_overwritten(repo):
    (repo / ".claude/agents/uriage.md").write_text("---\nname: uriage\ndescription: 元の社員\n---\n本文\n", encoding="utf-8")
    codex_agent(repo, 'name = "uriage"\ndescription = "別の社員"\ndeveloper_instructions = "別の指示"\n')
    with pytest.raises(ValueError):
        sync.plan(repo)


def test_removing_source_removes_codex_entry(repo):
    codex_agent(repo, 'name = "uriage"\ndescription = "売上"\ndeveloper_instructions = "集計する"\n')
    apply(repo)
    (repo / ".claude/agents/uriage.md").unlink()
    apply(repo)
    assert not (repo / ".codex/agents/uriage.toml").exists()
