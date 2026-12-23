from pathlib import Path
import json

import pytest

from atlas_cli import cli, memory, toolkit
from atlas_cli.config import AtlasError


# ---------------------------------------------------------------- task 1: basics

def test_conventions_cover_the_first_tools():
    ids = [c["id"] for c in toolkit.conventions()]
    assert ids == ["claude-code", "codex", "gemini-cli", "grok", "cursor", "windsurf", "copilot", "opencode", "generic"]
    for c in toolkit.conventions():
        assert set(toolkit.KINDS) <= set(c)


def test_unknown_convention_is_refused():
    with pytest.raises(AtlasError) as e:
        toolkit.convention("nope")
    assert e.value.code == "bad_convention" and "claude-code" in e.value.message


@pytest.mark.parametrize("bad", ["", "Pdf", "a b", "../x", "-x", "x" * 65])
def test_bad_names_are_refused(bad):
    with pytest.raises(AtlasError):
        toolkit.check_name(bad, "item")


def test_tree_hash_is_order_and_platform_stable(tmp_path):
    (tmp_path / "b").mkdir()
    (tmp_path / "b" / "x.txt").write_bytes(b"1")
    (tmp_path / "a.md").write_bytes(b"2")
    h = toolkit.tree_hash(tmp_path)
    assert len(h) == 64 and h == toolkit.tree_hash(tmp_path)
    (tmp_path / "a.md").write_bytes(b"3")
    assert toolkit.tree_hash(tmp_path) != h


def test_tool_home_follows_env(tmp_path, monkeypatch):
    monkeypatch.setenv("ATLAS_TOOL_HOME", str(tmp_path))
    assert toolkit.tool_home() == tmp_path
