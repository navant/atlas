"""File-level commands: fetch, create, add, update, delete."""
import json

import pytest

from atlas_cli import cli, commands, fileops
from atlas_cli.errors import AtlasError

PW = "hunter2" + "Xq9"


@pytest.fixture
def alpha(sample):
    return sample / "workspaces" / "alpha"


def read(p):
    return p.read_text(encoding="utf-8")


# ---------------------------------------------------------------- fetch

def test_fetch_reads_a_file(alpha):
    r = fileops.fetch("Initiatives/initiative-one/brief.md", ws="alpha")
    assert r["ok"] and "Two hands-on sessions" in r["text"] and r["text"] == r["message"]


def test_fetch_hides_sensitive_lines_unless_asked(alpha):
    assert "Pricing agreed" not in fileops.fetch("memory.md", ws="alpha")["text"]
    assert "Pricing agreed" in fileops.fetch("memory.md", ws="alpha", sensitive=True)["text"]


def test_fetch_missing_and_outside_and_internal(alpha):
    for path, code in (("nope.md", "file_missing"), ("../beta/memory.md", "path_outside_target"),
                       (".atlas/lock", "bad_file")):
        with pytest.raises(AtlasError) as e:
            fileops.fetch(path, ws="alpha")
        assert e.value.code == code, path


def test_fetch_without_path_is_the_session_start_bundle(alpha):
    r = fileops.fetch(None, ws="alpha")
    assert "=== memory.md ===" in r["message"] and "agents" in r


# ---------------------------------------------------------------- create

def test_create_writes_a_new_file_and_indexes_it(alpha):
    r = fileops.create("Notes/plan.md", "# Plan\n\n- [fact] Zebra launch is in May.\n", ws="alpha")
    assert r["ok"] and read(alpha / "Notes" / "plan.md").startswith("# Plan")
    assert commands.search("zebra", ws="alpha")["hits"]


def test_create_refuses_existing_file(alpha):
    with pytest.raises(AtlasError) as e:
        fileops.create("memory.md", "x", ws="alpha")
    assert e.value.code == "file_exists"


@pytest.mark.parametrize("bad", ["../x.md", "notes.txt", ".atlas/x.md", "Archive/x.md", "Notes"])
def test_create_rejects_bad_paths(alpha, bad):
    with pytest.raises(AtlasError):
        fileops.create(bad, "x", ws="alpha")


def test_create_blocks_secret_and_writes_nothing(alpha):
    with pytest.raises(AtlasError) as e:
        fileops.create("Notes/s.md", f"- db password={PW}\n", ws="alpha")
    assert e.value.code == "secret_detected" and PW not in e.value.message
    assert not (alpha / "Notes" / "s.md").exists()


def test_create_tags_sensitive_lines(alpha):
    fileops.create("Notes/pay.md", "- [fact] salary band set\n- plain\n", ws="alpha")
    lines = read(alpha / "Notes" / "pay.md").splitlines()
    assert lines[0].endswith("[sensitive]") and lines[1] == "- plain"


def test_create_cannot_write_the_registry_on_self(sample):
    with pytest.raises(AtlasError):
        fileops.create("workspaces.json", "x")


# ---------------------------------------------------------------- add (append)

def test_add_appends_and_creates_missing_file(alpha):
    fileops.add("memory.md", "- [fact] Appended line.", ws="alpha")
    assert read(alpha / "memory.md").endswith("- [fact] Appended line.\n")
    fileops.add("Notes/new.md", "first", ws="alpha")
    assert read(alpha / "Notes" / "new.md") == "first\n"


def test_add_keeps_crlf_and_blocks_secret(alpha):
    p = alpha / "crlf.md"
    p.write_bytes(b"a\r\nb\r\n")
    fileops.add("crlf.md", "c", ws="alpha")
    assert p.read_bytes() == b"a\r\nb\r\nc\r\n"
    with pytest.raises(AtlasError):
        fileops.add("crlf.md", f"token={PW}", ws="alpha")
    assert PW.encode() not in p.read_bytes()


# ---------------------------------------------------------------- update

def test_update_overwrites_and_keeps_the_old_version(alpha):
    old = read(alpha / "memory.md")
    r = fileops.update("memory.md", "# Alpha memory\n\n- [fact] Fresh start.\n", ws="alpha")
    assert r["status"] == "updated" and read(alpha / "memory.md").endswith("Fresh start.\n")
    kept = list((alpha / "Archive" / "versions").iterdir())
    assert len(kept) == 1 and read(kept[0]) == old


def test_update_same_content_is_a_noop(alpha):
    r = fileops.update("memory.md", read(alpha / "memory.md"), ws="alpha")
    assert r["status"] == "unchanged" and not (alpha / "Archive" / "versions").exists()


def test_update_missing_file_says_use_create(alpha):
    with pytest.raises(AtlasError) as e:
        fileops.update("nope.md", "x", ws="alpha")
    assert e.value.code == "file_missing" and "create" in e.value.message


def test_update_blocks_secret_and_leaves_file(alpha):
    before = read(alpha / "memory.md")
    with pytest.raises(AtlasError):
        fileops.update("memory.md", f"- key {'AKIA' + 'ABCDEFGHIJKLMNOP'}\n", ws="alpha")
    assert read(alpha / "memory.md") == before and not (alpha / "Archive" / "versions").exists()


def test_two_updates_same_day_keep_both_versions(alpha):
    fileops.update("memory.md", "one\n", ws="alpha")
    fileops.update("memory.md", "two\n", ws="alpha")
    assert len(list((alpha / "Archive" / "versions").iterdir())) == 2


# ---------------------------------------------------------------- delete

def test_delete_moves_file_to_archive_and_reindexes_as_past(alpha):
    fileops.create("Notes/old.md", "- [fact] Quokka facts.\n", ws="alpha")
    r = fileops.delete("Notes/old.md", ws="alpha")
    assert r["ok"] and not (alpha / "Notes" / "old.md").exists()
    assert read(alpha / "Archive" / "deleted" / "Notes" / "old.md").startswith("- [fact] Quokka")
    assert commands.search("quokka", ws="alpha")["hits"] == []
    assert commands.search("quokka", ws="alpha", past=True)["hits"]


def test_delete_refuses_fixed_files_folders_and_archive(alpha):
    for path in ("AGENTS.md", "workspace.json", "Initiatives", "Archive/history.md", "nope.md"):
        with pytest.raises(AtlasError):
            fileops.delete(path, ws="alpha")


# ---------------------------------------------------------------- cli

def test_cli_roundtrip(sample, capsys):
    assert cli.main(["create", "Notes/a.md", "--text", "- [fact] Hello cli.", "--ws", "alpha", "--json"]) == 0
    capsys.readouterr()
    assert cli.main(["fetch", "Notes/a.md", "--ws", "alpha", "--json"]) == 0
    assert "Hello cli." in json.loads(capsys.readouterr().out)["text"]
    assert cli.main(["update", "Notes/a.md", "--text", "- [fact] Changed.", "--ws", "alpha"]) == 0
    assert cli.main(["add", "Notes/a.md", "--text", "- [fact] More.", "--ws", "alpha"]) == 0
    assert cli.main(["delete", "Notes/a.md", "--ws", "alpha"]) == 0
    capsys.readouterr()
    assert cli.main(["fetch", "Notes/a.md", "--ws", "alpha"]) == 1


def test_cli_reads_content_from_stdin(sample, monkeypatch, capsys):
    import io
    monkeypatch.setattr("sys.stdin", io.StringIO("from stdin\n"))
    assert cli.main(["create", "Notes/s.md", "--ws", "alpha"]) == 0
    assert read(sample / "workspaces" / "alpha" / "Notes" / "s.md") == "from stdin\n"


def test_cli_no_content_is_an_error(sample, monkeypatch, capsys):
    import io
    monkeypatch.setattr("sys.stdin", io.StringIO(""))
    assert cli.main(["create", "Notes/e.md", "--ws", "alpha", "--json"]) == 1
    assert json.loads(capsys.readouterr().out)["error"] == "no_content"
