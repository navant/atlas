"""Regression tests for the final whole-branch review findings."""
import json
import os
from pathlib import Path

import pytest

from atlas_cli import cli, commands, config, files
from atlas_cli.errors import AtlasError


def test_stale_index_heals_when_mtime_and_size_unchanged(sample):
    p = sample / "workspaces" / "alpha" / "memory.md"
    assert len(commands.search("Head of Operations", ws="alpha")["hits"]) == 1
    st = p.stat()
    p.write_text(p.read_text(encoding="utf-8").replace("sponsor,", "sponsoX,"), encoding="utf-8")
    os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns))
    assert p.stat().st_size == st.st_size
    assert commands.search("Head of Operations", ws="alpha")["hits"] == []
    assert len(commands.search("sponsoX", ws="alpha")["hits"]) == 1


@pytest.mark.parametrize("name", ["me", "self"])
def test_reserved_workspace_names(sample, name):
    with pytest.raises(AtlasError) as e:
        commands.add(name)
    assert e.value.code == "bad_name"


def test_non_utf8_file_does_not_break_other_commands(sample):
    commands.add("beta")
    old = sample / "workspaces" / "beta" / "Resources" / "old.md"
    old.parent.mkdir(parents=True)
    old.write_bytes("- [fact] caf\u00e9 legacyterm\n".encode("cp1252"))
    assert len(commands.search("budget", ws="alpha")["hits"]) == 1
    assert commands.status()["ok"]
    assert len(commands.search("legacyterm", ws="beta")["hits"]) == 1
    before = old.read_bytes()
    with pytest.raises(AtlasError) as e:
        commands.remember("x", ws="beta", file="Resources/old.md")
    assert e.value.code == "bad_encoding" and old.read_bytes() == before


@pytest.mark.parametrize("bad", ["workspace.json", ".atlas/ledger/a.jsonl", "Archive", "notes.txt"])
def test_file_option_only_allows_markdown_outside_atlas_dir(sample, bad):
    before = (sample / "workspaces" / "alpha" / "workspace.json").read_bytes()
    with pytest.raises(AtlasError) as e:
        commands.remember("x", ws="alpha", file=bad)
    assert e.value.code == "bad_file"
    assert (sample / "workspaces" / "alpha" / "workspace.json").read_bytes() == before


def test_file_option_blocks_registry_on_self(sample):
    before = (sample / "self" / "workspaces.json").read_bytes()
    with pytest.raises(AtlasError) as e:
        commands.remember("x", file="workspaces.json")
    assert e.value.code == "bad_file" and (sample / "self" / "workspaces.json").read_bytes() == before


def test_unexpected_exception_still_returns_json_error(sample, monkeypatch, capsys):
    def boom():
        raise RuntimeError("disk exploded")
    monkeypatch.setattr(commands, "status", boom)
    assert cli.main(["admin", "status", "--json"]) == 1
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] is False and out["error"] == "internal" and "disk exploded" in out["message"]


def test_load_hides_sensitive_lines_and_files(sample):
    commands.remember("[fact] Salary is 100k [sensitive]", ws="alpha")
    hr = sample / "workspaces" / "alpha" / "hr.md"
    hr.write_text("---\ntitle: HR\nsensitive: true\n---\n- [fact] bonus walrus\n", encoding="utf-8")
    res = commands.load("alpha")
    blob = json.dumps(res)
    assert "Salary" not in blob and "Pricing agreed" not in blob
    assert "Decisions" in res["memory"]["text"]


@pytest.mark.parametrize("value", ["true", "True", "TRUE", "yes", "on"])
def test_front_matter_sensitive_flag_is_case_and_yaml_tolerant(sample, value):
    hr = sample / "workspaces" / "alpha" / "hr.md"
    hr.write_text(f"---\ntitle: HR\nsensitive: {value}\n---\n- Bonus pool walrus\n", encoding="utf-8")
    assert commands.search("walrus", ws="alpha")["hits"] == []
    assert len(commands.search("walrus", ws="alpha", sensitive=True)["hits"]) == 1


def test_search_finds_prose_and_numbered_steps(sample):
    [hit] = commands.search("Links section", ws="alpha")["hits"]
    assert hit["category"] == "text" and hit["file"].endswith("SKILL.md")
    assert hit["raw"].startswith("2. Open the plan file")


def test_prose_in_archive_is_past_and_headings_are_not_indexed(sample):
    arch = sample / "workspaces" / "alpha" / "Archive" / "old-notes.md"
    arch.write_text("# Heading xylophone\n\nThe quarterly review prose marimba.\n", encoding="utf-8")
    assert commands.search("marimba", ws="alpha")["hits"] == []
    assert [h["state"] for h in commands.search("marimba", ws="alpha", past=True)["hits"]] == ["past"]
    assert commands.search("xylophone", ws="alpha", past=True)["hits"] == []


def test_remember_with_src_is_idempotent_across_days(sample, monkeypatch):
    commands.remember("Vendor is Acme", src="mail:M1", ws="alpha")
    monkeypatch.setenv("ATLAS_TODAY", "2026-12-23")
    res = commands.remember("Vendor is Acme", src="mail:M1", ws="alpha")
    assert res["status"] == "exists"
    text = (sample / "workspaces" / "alpha" / "memory.md").read_text(encoding="utf-8")
    assert text.count("Vendor is Acme") == 1


def test_add_resolves_relative_path_against_cwd(sample, tmp_path, monkeypatch):
    cwd = tmp_path / "a" / "b"
    cwd.mkdir(parents=True)
    monkeypatch.chdir(cwd)
    commands.add("team-one", type="team", path=Path("../../shared/tm"), members=["a"])
    expected = (tmp_path / "shared" / "tm").resolve()
    assert (expected / "workspace.json").exists()
    [ws] = [w for w in config.load_workspaces(sample) if w.name == "team-one"]
    assert ws.path.resolve() == expected
    assert commands.search("", ws="team-one", category="rule")["ok"]
