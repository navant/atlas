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


# ---------------------------------------------------------------- task 2: file checks

def test_code_files_get_the_looser_check():
    toolkit.check_files({"build.py": b'api_key = os.environ["X"]\nsha = "' + b"a" * 40 + b'"\n'})


def test_markdown_gets_the_full_check():
    with pytest.raises(AtlasError) as e:
        toolkit.check_files({"SKILL.md": b"password = Hunter2pass99\n"})
    assert e.value.code == "secret_detected" and "SKILL.md:1" in e.value.message and "Hunter2" not in e.value.message


def test_known_key_in_code_is_blocked():
    with pytest.raises(AtlasError) as e:
        toolkit.check_files({"x.py": b'\nk = "AKIA' + b"A" * 16 + b'"\n'})
    assert e.value.code == "secret_detected" and "x.py:2" in e.value.message


def test_binary_is_refused():
    with pytest.raises(AtlasError) as e:
        toolkit.check_files({"logo.png": b"\x89PNG\x00\x01"})
    assert e.value.code == "binary_file" and "logo.png" in e.value.message


def test_collect_skips_symlinks_and_caps_size(tmp_path):
    src = tmp_path / "s"
    src.mkdir()
    (src / "SKILL.md").write_text("hi")
    outside = tmp_path / "secret.txt"
    outside.write_text("x")
    try:
        (src / "link.txt").symlink_to(outside)
    except OSError:
        pytest.skip("no symlinks here")
    assert set(toolkit.collect(src)) == {"SKILL.md"}
    (src / "big.md").write_bytes(b"x" * 1_100_000)
    with pytest.raises(AtlasError) as e:
        toolkit.collect(src)
    assert e.value.code == "too_big"


def test_collect_caps_file_count(tmp_path):
    for i in range(51):
        (tmp_path / f"f{i}.md").write_text("x")
    with pytest.raises(AtlasError) as e:
        toolkit.collect(tmp_path)
    assert e.value.code == "too_big"
