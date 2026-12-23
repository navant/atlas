import hashlib
import json
import re

import pytest

from atlas_cli import cli, commands, config, db, files, scan
from atlas_cli.errors import AtlasError


@pytest.fixture
def ws(root):
    commands.setup(root, ["alpha"])
    return root


def mem(root, name="alpha"):
    return root / "workspaces" / name / "memory.md"


def hist(root, name="alpha"):
    return root / "workspaces" / name / "Archive" / "history.md"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def q(root, text, **kw):
    args = dict(levels=["alpha"], past=False, sensitive=False, tag=None, category=None, limit=50)
    args.update(kw)
    conn = db.connect()
    try:
        return db.query(conn, text, **args)
    finally:
        conn.close()


def _seed_review(ws, monkeypatch):
    monkeypatch.setenv("ATLAS_TODAY", "2026-12-10")
    commands.remember("[decision] Review meeting on 14 Jan. [[Initiative one]]", src="mail:M001", ws="alpha")
    monkeypatch.setenv("ATLAS_TODAY", "2026-12-22")


def test_archive_moves_folder_whole_and_reindexes_as_past(ws):
    d = ws / "workspaces" / "alpha" / "Initiatives" / "initiative-one"
    d.mkdir(parents=True)
    (d / "brief.md").write_text("---\ntitle: Initiative one\ntype: brief\n---\n- [goal] ship it\n", encoding="utf-8")
    (d / "notes.txt").write_text("keep me", encoding="utf-8")
    from atlas_cli import fileops
    fileops.add("memory.md", "- [decision] see [[Initiative one]]", ws="alpha")
    res = commands.archive("Initiatives/initiative-one", ws="alpha")
    dest = ws / "workspaces" / "alpha" / "Archive" / "Initiatives" / "initiative-one"
    assert not d.exists() and (dest / "brief.md").exists() and (dest / "notes.txt").read_text(encoding="utf-8") == "keep me"
    assert res["to"].endswith("initiative-one")
    assert q(ws, "ship it") == []
    assert [h["state"] for h in q(ws, "ship it", past=True)] == ["past"]
    conn = db.connect()
    [(target,)] = conn.execute("select distinct target_file from links where target_name='Initiative one'").fetchall()
    assert target.replace("\\", "/").endswith("Archive/Initiatives/initiative-one/brief.md")


def test_archive_writes_history_row(ws):
    d = ws / "workspaces" / "alpha" / "Initiatives" / "x"
    d.mkdir(parents=True)
    (d / "brief.md").write_text("- [goal] g\n", encoding="utf-8")
    commands.archive("Initiatives/x", ws="alpha")
    [row] = files.history_read(hist(ws))
    assert (row["file"], row["text"], row["reason"]) == ("Initiatives/x", "folder archived", "archived by user")


def test_archive_rejects_bad_paths(ws):
    base = ws / "workspaces" / "alpha"
    (base / "Initiatives" / "x").mkdir(parents=True)
    (base / "Archive" / "Initiatives" / "x").mkdir(parents=True)
    (base / "afile.md").write_text("x", encoding="utf-8")
    for bad in ["Missing", "../beta", "Archive", "Archive/Initiatives/x", ".", "afile.md", "Initiatives/x"]:
        with pytest.raises(AtlasError) as e:
            commands.archive(bad, ws="alpha")
        assert e.value.code == "bad_archive_path", bad
    assert (base / "Initiatives" / "x").exists()


def test_history_lists_deletes_and_updates_newest_first(ws):
    from atlas_cli import fileops
    fileops.create("a.md", "one", ws="alpha")
    fileops.create("b.md", "two", ws="alpha")
    fileops.delete("a.md", ws="alpha")
    fileops.update("b.md", "three", ws="alpha")
    res = commands.show_history(ws="alpha", limit=1)
    assert len(res["entries"]) == 1 and res["entries"][0]["file"] == "b.md"
    assert [r["file"] for r in commands.show_history(ws="alpha")["entries"]] == ["b.md", "a.md"]


def test_cli_archive_unknown_folder_fails(ws, capsys):
    assert cli.main(["archive", "Nope", "--ws", "alpha"]) == 1
