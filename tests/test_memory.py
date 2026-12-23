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


def test_remember_adds_line_with_src_and_today(ws):
    res = commands.remember("[decision] Pick option B", src="mail:M001", ws="alpha")
    assert res["status"] == "added"
    assert "- [decision] Pick option B (src: mail:M001, 2026-12-22)" in mem(ws).read_text(encoding="utf-8")


def test_remember_keeps_existing_src(ws):
    commands.remember("- [fact] X (src: chat:C1/1, 2026-12-01)", src="mail:M001", ws="alpha")
    assert "(src: mail:M001" not in mem(ws).read_text(encoding="utf-8")


def test_remember_idempotent(ws):
    commands.remember("[fact] same", ws="alpha")
    before = mem(ws).read_bytes()
    res = commands.remember("[fact] same", ws="alpha")
    assert res["status"] == "exists"
    assert mem(ws).read_bytes() == before


def test_remember_rule_to_agents_md(ws):
    commands.remember("Never use tabs. (learned 2026-12-22)", ws="alpha", file="AGENTS.md")
    text = (ws / "workspaces" / "alpha" / "AGENTS.md").read_text(encoding="utf-8")
    assert "- Never use tabs. (learned 2026-12-22)" in text


def test_remember_preference_to_me_md_on_self(ws):
    commands.remember("[preference] Short answers", file="me.md")
    assert "- [preference] Short answers" in (ws / "self" / "me.md").read_text(encoding="utf-8")


def test_remember_with_section(ws):
    commands.remember("[fact] f", ws="alpha", section="Facts")
    assert "## Facts\n- [fact] f" in mem(ws).read_text(encoding="utf-8")


@pytest.mark.parametrize("bad", ["../other/memory.md", "..\\self\\memory.md", "/etc/passwd", "C:/Windows/x.md"])
def test_remember_rejects_path_outside_target(ws, bad):
    before = sha(ws / "self" / "memory.md")
    with pytest.raises(AtlasError) as e:
        commands.remember("[fact] x", ws="alpha", file=bad)
    assert e.value.code == "path_outside_target"
    assert sha(ws / "self" / "memory.md") == before


def test_remember_rejects_empty_text(ws):
    with pytest.raises(AtlasError) as e:
        commands.remember("   ", ws="alpha")
    assert e.value.code == "empty_text"


def test_remember_calls_scan_hook(ws, monkeypatch):
    monkeypatch.setattr(scan, "check_write", lambda t, target_dir=None: t.upper())
    commands.remember("[fact] quiet", ws="alpha")
    assert "- [FACT] QUIET" in mem(ws).read_text(encoding="utf-8")


def test_remember_updates_index_immediately(ws):
    commands.remember("[decision] zebra crossing approved", ws="alpha")
    [hit] = q(ws, "zebra")
    assert hit["category"] == "decision"


def test_remember_unicode_text(ws):
    commands.remember("[fact] caf\u00e9 \u4e2d\u6587 \U0001f600", ws="alpha")
    assert "caf\u00e9 \u4e2d\u6587 \U0001f600" in mem(ws).read_text(encoding="utf-8")


def test_team_remember_stays_in_team_dir(ws, tmp_path):
    shared = tmp_path / "shared"
    commands.add("team-one", type="team", path=shared, members=["a"])
    before_self = sha(ws / "self" / "memory.md")
    commands.remember("[fact] team fact", ws="team-one")
    assert "team fact" in (shared / "memory.md").read_text(encoding="utf-8")
    assert sha(ws / "self" / "memory.md") == before_self


def _seed_review(ws, monkeypatch):
    monkeypatch.setenv("ATLAS_TODAY", "2026-12-10")
    commands.remember("[decision] Review meeting on 14 Jan. [[Initiative one]]", src="mail:M001", ws="alpha")
    monkeypatch.setenv("ATLAS_TODAY", "2026-12-22")


def test_replace_archives_old_then_writes_new(ws, monkeypatch):
    _seed_review(ws, monkeypatch)
    res = commands.replace("Review meeting on 14 Jan", "[decision] Review meeting moved to 21 Jan, room conflict. [[Initiative one]]",
                           src="mail:M009", ws="alpha")
    assert res["ok"]
    text = mem(ws).read_text(encoding="utf-8")
    assert "14 Jan" not in text
    assert "- [decision] Review meeting moved to 21 Jan, room conflict. [[Initiative one]] (src: mail:M009, 2026-12-22)" in text
    [row] = files.history_read(hist(ws))
    assert (row["started"], row["ended"], row["file"]) == ("2026-12-10", "2026-12-22", "memory.md")
    assert row["reason"] == "superseded_by mail:M009"
    assert "Review meeting on 14 Jan" in row["text"]


def test_replace_without_src_reason(ws, monkeypatch):
    _seed_review(ws, monkeypatch)
    commands.replace("14 Jan", "[decision] Review on 15 Jan", ws="alpha")
    assert files.history_read(hist(ws))[0]["reason"] == "replaced by user"


def test_replace_ambiguous_changes_nothing(ws):
    commands.remember("[fact] Review one", ws="alpha")
    commands.remember("[fact] Review two", ws="alpha")
    a, b = sha(mem(ws)), sha(hist(ws))
    with pytest.raises(AtlasError) as e:
        commands.replace("Review", "[fact] x", ws="alpha")
    assert e.value.code == "ambiguous_match"
    assert "Review one" in e.value.message and "Review two" in e.value.message
    assert (sha(mem(ws)), sha(hist(ws))) == (a, b)


def test_replace_no_match_changes_nothing(ws):
    commands.remember("[fact] one", ws="alpha")
    a, b = sha(mem(ws)), sha(hist(ws))
    with pytest.raises(AtlasError) as e:
        commands.replace("nothing like this", "[fact] x", ws="alpha")
    assert e.value.code == "line_not_found"
    assert (sha(mem(ws)), sha(hist(ws))) == (a, b)


def test_replace_keeps_crlf(ws):
    p = mem(ws)
    p.write_bytes(b"---\r\ntitle: Alpha\r\n---\r\n# Alpha memory\r\n\r\n- [fact] old thing\r\n")
    commands.replace("old thing", "[fact] new thing", ws="alpha")
    data = p.read_bytes()
    assert b"new thing" in data and re.search(rb"(?<!\r)\n", data) is None


def test_replace_old_row_is_past_in_index(ws, monkeypatch):
    _seed_review(ws, monkeypatch)
    commands.replace("14 Jan", "[decision] Review meeting moved to 21 Jan", src="mail:M009", ws="alpha")
    current = q(ws, "Review meeting")
    assert [h["state"] for h in current] == ["current"] and "21 Jan" in current[0]["text"]
    past = q(ws, "14 Jan", past=True)
    assert past and all(h["state"] == "past" for h in past)


def test_forget_moves_line_to_history(ws):
    commands.remember("[fact] temporary", src="mail:M5", ws="alpha")
    commands.forget("temporary", ws="alpha")
    assert "temporary" not in mem(ws).read_text(encoding="utf-8")
    [row] = files.history_read(hist(ws))
    assert row["reason"] == "forgotten by user" and "temporary" in row["text"]


def test_history_newest_first_and_limit(ws):
    for i in range(3):
        commands.remember(f"[fact] item{i}", ws="alpha")
    for i in range(3):
        commands.forget(f"item{i}", ws="alpha")
    res = commands.show_history(ws="alpha", limit=2)
    assert ["item2" in res["entries"][0]["text"], "item1" in res["entries"][1]["text"]] == [True, True]
    assert len(res["entries"]) == 2


def test_archive_moves_folder_whole_and_reindexes_as_past(ws):
    d = ws / "workspaces" / "alpha" / "Initiatives" / "initiative-one"
    d.mkdir(parents=True)
    (d / "brief.md").write_text("---\ntitle: Initiative one\ntype: brief\n---\n- [goal] ship it\n", encoding="utf-8")
    (d / "notes.txt").write_text("keep me", encoding="utf-8")
    commands.remember("[decision] see [[Initiative one]]", ws="alpha")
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


def test_cli_remember_search_free_roundtrip(ws, capsys):
    assert cli.main(["add", "[decision] Pick option B", "--src", "mail:M001", "--ws", "alpha", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "added"
    assert cli.main(["update", "option B", "[decision] Pick option C", "--src", "mail:M002", "--ws", "alpha", "--json"]) == 0
    capsys.readouterr()
    assert cli.main(["search", "--history", "--ws", "alpha", "--json"]) == 0
    assert "option B" in json.loads(capsys.readouterr().out)["entries"][0]["text"]
    assert cli.main(["update", "zzz", "x", "--ws", "alpha", "--json"]) == 1
    assert json.loads(capsys.readouterr().out)["error"] == "line_not_found"
    assert cli.main(["delete", "option C", "--ws", "alpha"]) == 0
    assert cli.main(["archive", "Nope", "--ws", "alpha"]) == 1
