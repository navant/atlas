from pathlib import Path
import hashlib
import json
import os
import pytest
import re

from atlas_cli import cli, config, files, index, memory
from atlas_cli import cli, config, files, index, memory, scan
from atlas_cli import cli, config, files, memory
from atlas_cli import cli, memory
from atlas_cli import config, index, memory
from atlas_cli import memory, scan
from atlas_cli.config import AtlasError


# ======================================================================
# from test_memory.py
# ======================================================================

@pytest.fixture
def ws(root):
    memory.setup(root, ["alpha"])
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
    conn = index.connect()
    try:
        return index.query(conn, text, **args)
    finally:
        conn.close()


def _seed_review(ws, monkeypatch):
    monkeypatch.setenv("ATLAS_TODAY", "2026-12-10")
    memory.remember("[decision] Review meeting on 14 Jan. [[Initiative one]]", src="mail:M001", ws="alpha")
    monkeypatch.setenv("ATLAS_TODAY", "2026-12-22")


def test_archive_moves_folder_whole_and_reindexes_as_past(ws):
    d = ws / "workspaces" / "alpha" / "Initiatives" / "initiative-one"
    d.mkdir(parents=True)
    (d / "brief.md").write_text("---\ntitle: Initiative one\ntype: brief\n---\n- [goal] ship it\n", encoding="utf-8")
    (d / "notes.txt").write_text("keep me", encoding="utf-8")
    from atlas_cli import memory
    memory.add("memory.md", "- [decision] see [[Initiative one]]", ws="alpha")
    res = memory.archive("Initiatives/initiative-one", ws="alpha")
    dest = ws / "workspaces" / "alpha" / "Archive" / "Initiatives" / "initiative-one"
    assert not d.exists() and (dest / "brief.md").exists() and (dest / "notes.txt").read_text(encoding="utf-8") == "keep me"
    assert res["to"].endswith("initiative-one")
    assert q(ws, "ship it") == []
    assert [h["state"] for h in q(ws, "ship it", past=True)] == ["past"]
    conn = index.connect()
    [(target,)] = conn.execute("select distinct target_file from links where target_name='Initiative one'").fetchall()
    assert target.replace("\\", "/").endswith("Archive/Initiatives/initiative-one/brief.md")


def test_archive_writes_history_row(ws):
    d = ws / "workspaces" / "alpha" / "Initiatives" / "x"
    d.mkdir(parents=True)
    (d / "brief.md").write_text("- [goal] g\n", encoding="utf-8")
    memory.archive("Initiatives/x", ws="alpha")
    [row] = files.history_read(hist(ws))
    assert (row["file"], row["text"], row["reason"]) == ("Initiatives/x", "folder archived", "archived by user")


def test_archive_rejects_bad_paths(ws):
    base = ws / "workspaces" / "alpha"
    (base / "Initiatives" / "x").mkdir(parents=True)
    (base / "Archive" / "Initiatives" / "x").mkdir(parents=True)
    (base / "afile.md").write_text("x", encoding="utf-8")
    for bad in ["Missing", "../beta", "Archive", "Archive/Initiatives/x", ".", "afile.md", "Initiatives/x"]:
        with pytest.raises(AtlasError) as e:
            memory.archive(bad, ws="alpha")
        assert e.value.code == "bad_archive_path", bad
    assert (base / "Initiatives" / "x").exists()


def test_history_lists_deletes_and_updates_newest_first(ws):
    from atlas_cli import memory
    memory.create_file("a.md", "one", ws="alpha")
    memory.create_file("b.md", "two", ws="alpha")
    memory.delete("a.md", ws="alpha")
    memory.update("b.md", "three", ws="alpha")
    res = memory.show_history(ws="alpha", limit=1)
    assert len(res["entries"]) == 1 and res["entries"][0]["file"] == "b.md"
    assert [r["file"] for r in memory.show_history(ws="alpha")["entries"]] == ["b.md", "a.md"]


def test_cli_archive_unknown_folder_fails(ws, capsys):
    assert cli.main(["archive", "Nope", "--ws", "alpha"]) == 1


# ======================================================================
# from test_fileops.py
# ======================================================================

PW = "hunter2" + "Xq9"


@pytest.fixture
def alpha(sample):
    return sample / "workspaces" / "alpha"


def read(p):
    return p.read_text(encoding="utf-8")


# ---------------------------------------------------------------- fetch

def test_fetch_reads_a_file(alpha):
    r = memory.fetch("Initiatives/initiative-one/brief.md", ws="alpha")
    assert r["ok"] and "Two hands-on sessions" in r["text"] and r["text"] == r["message"]


def test_fetch_hides_sensitive_lines_unless_asked(alpha):
    assert "Pricing agreed" not in memory.fetch("memory.md", ws="alpha")["text"]
    assert "Pricing agreed" in memory.fetch("memory.md", ws="alpha", sensitive=True)["text"]


def test_fetch_missing_and_outside_and_internal(alpha):
    for path, code in (("nope.md", "file_missing"), ("../beta/memory.md", "path_outside_target"),
                       (".atlas/lock", "bad_file")):
        with pytest.raises(AtlasError) as e:
            memory.fetch(path, ws="alpha")
        assert e.value.code == code, path


def test_fetch_without_path_is_the_session_start_bundle(alpha):
    r = memory.fetch(None, ws="alpha")
    assert "=== memory.md ===" in r["message"] and "agents" in r


# ---------------------------------------------------------------- new files (add)

def test_new_file_writes_a_new_file_and_indexes_it(alpha):
    r = memory.create_file("Notes/plan.md", "- [fact] Zebra launch is in May.\n", ws="alpha")
    text = read(alpha / "Notes" / "plan.md")
    assert r["ok"] and text.startswith("---\ntitle: Plan\ntype: note\n") and "# Plan" in text
    assert text.endswith("- [fact] Zebra launch is in May.\n")
    assert memory.search("zebra", ws="alpha")["hits"]


def test_create_file_refuses_existing_file(alpha):
    with pytest.raises(AtlasError) as e:
        memory.create_file("memory.md", "x", ws="alpha")
    assert e.value.code == "file_exists"


def test_create_folder(alpha):
    r = memory.create_folder("Projects/website/", ws="alpha")
    assert r["status"] == "created" and (alpha / "Projects" / "website").is_dir()
    assert memory.create_folder("Projects/website", ws="alpha")["status"] == "exists"
    for bad in ("Archive/x/", ".atlas/x/", "../out/"):
        with pytest.raises(AtlasError):
            memory.create_folder(bad, ws="alpha")


@pytest.mark.parametrize("bad", ["../x.md", "notes.txt", ".atlas/x.md", "Archive/x.md", "Notes"])
def test_new_file_rejects_bad_paths(alpha, bad):
    with pytest.raises(AtlasError):
        memory.add(bad, "x", ws="alpha")


def test_new_file_blocks_secret_and_writes_nothing(alpha):
    with pytest.raises(AtlasError) as e:
        memory.create_file("Notes/s.md", f"- db password={PW}\n", ws="alpha")
    assert e.value.code == "secret_detected" and PW not in e.value.message
    assert not (alpha / "Notes" / "s.md").exists()


def test_new_file_tags_sensitive_lines(alpha):
    memory.create_file("Notes/pay.md", "- [fact] salary band set\n- plain\n", ws="alpha")
    lines = read(alpha / "Notes" / "pay.md").splitlines()
    assert lines[-2].endswith("[sensitive]") and lines[-1] == "- plain"


def test_new_file_cannot_write_the_registry_on_self(sample):
    with pytest.raises(AtlasError):
        memory.add("workspaces.json", "x")


# ---------------------------------------------------------------- add (append)

def test_add_appends_and_refuses_missing_file(alpha):
    memory.add("memory.md", "- [fact] Appended line.", ws="alpha")
    assert read(alpha / "memory.md").endswith("- [fact] Appended line. (added 2026-12-22)\n")  # memory files get a date
    with pytest.raises(AtlasError) as e:
        memory.add("Notes/new.md", "first", ws="alpha")
    assert e.value.code == "file_missing" and "create" in e.value.message


def test_add_keeps_crlf_and_blocks_secret(alpha):
    p = alpha / "crlf.md"
    p.write_bytes(b"a\r\nb\r\n")
    memory.add("crlf.md", "c", ws="alpha")
    assert p.read_bytes() == b"a\r\nb\r\nc\r\n"
    with pytest.raises(AtlasError):
        memory.add("crlf.md", f"token={PW}", ws="alpha")
    assert PW.encode() not in p.read_bytes()


# ---------------------------------------------------------------- update

def test_update_overwrites_and_keeps_the_old_version(alpha):
    old = read(alpha / "memory.md")
    r = memory.update("memory.md", "# Alpha memory\n\n- [fact] Fresh start.\n", ws="alpha")
    assert r["status"] == "updated" and read(alpha / "memory.md").endswith("Fresh start. (added 2026-12-22)\n")
    kept = list((alpha / "Archive" / "versions").iterdir())
    assert len(kept) == 1 and read(kept[0]) == old


def test_update_same_content_is_a_noop(alpha):
    r = memory.update("memory.md", read(alpha / "memory.md"), ws="alpha")
    assert r["status"] == "unchanged" and not (alpha / "Archive" / "versions").exists()


def test_update_missing_file_says_use_create(alpha):
    with pytest.raises(AtlasError) as e:
        memory.update("nope.md", "x", ws="alpha")
    assert e.value.code == "file_missing" and "create" in e.value.message


def test_update_blocks_secret_and_leaves_file(alpha):
    before = read(alpha / "memory.md")
    with pytest.raises(AtlasError):
        memory.update("memory.md", f"- key {'AKIA' + 'ABCDEFGHIJKLMNOP'}\n", ws="alpha")
    assert read(alpha / "memory.md") == before and not (alpha / "Archive" / "versions").exists()


def test_two_updates_same_day_keep_both_versions(alpha):
    memory.update("memory.md", "one\n", ws="alpha")
    memory.update("memory.md", "two\n", ws="alpha")
    assert len(list((alpha / "Archive" / "versions").iterdir())) == 2


# ---------------------------------------------------------------- delete

def test_delete_moves_file_to_archive_and_reindexes_as_past(alpha):
    memory.create_file("Notes/old.md", "- [fact] Quokka facts.\n", ws="alpha")
    r = memory.delete("Notes/old.md", ws="alpha")
    assert r["ok"] and not (alpha / "Notes" / "old.md").exists()
    assert "- [fact] Quokka" in read(alpha / "Archive" / "deleted" / "Notes" / "old.md")
    assert memory.search("quokka", ws="alpha")["hits"] == []
    assert memory.search("quokka", ws="alpha", past=True)["hits"]


def test_delete_refuses_fixed_files_folders_and_archive(alpha):
    for path in ("AGENTS.md", "workspace.json", "Initiatives", "Archive/history.md", "nope.md"):
        with pytest.raises(AtlasError):
            memory.delete(path, ws="alpha")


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
    assert read(sample / "workspaces" / "alpha" / "Notes" / "s.md").endswith("from stdin\n")


def test_cli_no_content_is_an_error(sample, monkeypatch, capsys):
    import io
    monkeypatch.setattr("sys.stdin", io.StringIO(""))
    assert cli.main(["add", "memory.md", "--ws", "alpha", "--json"]) == 1
    assert json.loads(capsys.readouterr().out)["error"] == "no_content"


# ======================================================================
# from test_load_search.py
# ======================================================================

@pytest.fixture
def team(sample, tmp_path):
    shared = tmp_path / "shared drive"
    memory.create("team-one", type="team", path=shared, members=["member-a"])
    (shared / "memory.md").write_text("# Team\n\n- [decision] Team zebra rollout approved.\n", encoding="utf-8")
    return shared


# ---------------------------------------------------------------- load

def test_load_orders_self_then_workspace_agents(sample):
    res = memory.load("alpha")
    assert [(a["level"], "Never write secrets" in a["text"] or "Short answers" in a["text"]) for a in res["agents"]] == [("self", True), ("alpha", True)]
    assert "Never write secrets" in res["agents"][0]["text"] and "Short answers" in res["agents"][1]["text"]


def test_load_personal_includes_me_when_reads_self(sample):
    res = memory.load("alpha")
    assert res["me"] and "Role: Manager" in res["me"]["text"]


def test_load_excludes_me_when_reads_self_empty(sample):
    p = sample / "atlas.json"
    cfg = json.loads(p.read_text(encoding="utf-8"))
    cfg["workspaces"][0]["reads_self"] = []
    p.write_text(json.dumps(cfg), encoding="utf-8")
    assert memory.load("alpha")["me"] is None


def test_load_team_never_includes_me_or_self_memory(sample, team):
    res = memory.load("team-one")
    assert res["me"] is None
    everything = json.dumps(res)
    assert "Zebra project is confidential" not in everything and "Role: Manager" not in everything
    assert "Team zebra rollout" in res["memory"]["text"]


def test_load_self_returns_me_and_memory(sample):
    res = memory.load(None)
    assert len(res["agents"]) == 1 and res["agents"][0]["level"] == "self"
    assert "Role: Manager" in res["me"]["text"] and "Zebra project" in res["memory"]["text"]


def test_load_lists_skills_with_description(sample):
    skills = {s["name"]: s for s in memory.load("alpha")["skills"]}
    assert skills["session-prep"]["description"].startswith("Prepare a session pack")
    assert skills["session-prep"]["level"] == "alpha"


def test_load_workspace_includes_self_skills_and_workspace_wins_on_name_clash(sample):
    names = [s["name"] for s in memory.load("alpha")["skills"]]
    assert "weekly-status" in names
    clash = sample / "workspaces" / "alpha" / "Skills" / "weekly-status" / "SKILL.md"
    clash.parent.mkdir(parents=True)
    clash.write_text("---\nname: weekly-status\ndescription: Alpha version.\n---\nx\n", encoding="utf-8")
    [s] = [x for x in memory.load("alpha")["skills"] if x["name"] == "weekly-status"]
    assert s["level"] == "alpha" and s["description"] == "Alpha version."


def test_load_team_includes_self_skills_but_not_self_memory(sample, team):
    res = memory.load("team-one")
    assert "weekly-status" in [s["name"] for s in res["skills"]]


def test_load_missing_memory_warns(sample):
    (sample / "workspaces" / "alpha" / "memory.md").unlink()
    res = memory.load("alpha")
    assert res["memory"]["text"] == "" and any("memory.md" in w for w in res["warnings"])


def test_load_unknown_ws_error(sample):
    with pytest.raises(AtlasError) as e:
        memory.load("nope")
    assert e.value.code == "workspace_not_found"


def test_load_uses_env_workspace(sample, monkeypatch):
    monkeypatch.setenv("ATLAS_WORKSPACE", "alpha")
    assert memory.load()["target"] == "alpha"


def test_cli_load_text_prints_files(sample, capsys):
    assert cli.main(["fetch", "--ws", "alpha"]) == 0
    out = capsys.readouterr().out
    assert "Never write secrets" in out and "Alpha memory" in out and "session-prep" in out


# ---------------------------------------------------------------- search

def test_search_finds_memory_line(sample):
    res = memory.search("budget", ws="alpha")
    assert res["method"] == "sqlite" and len(res["hits"]) == 1
    assert res["hits"][0]["rel"] == "workspaces/alpha/memory.md"


def test_search_case_insensitive(sample):
    assert len(memory.search("VENUE CAPACITY", ws="alpha")["hits"]) == 1


def test_search_skips_archive_unless_past(sample):
    assert memory.search("Four sessions planned", ws="alpha")["hits"] == []
    hits = memory.search("Four sessions planned", ws="alpha", past=True)["hits"]
    assert [h["state"] for h in hits] == ["past"]


def test_search_category_decision_in_alpha(sample):
    hits = memory.search("", ws="alpha", category="decision")["hits"]
    assert len(hits) == 2


def test_search_tag_filter(sample):
    assert len(memory.search("", ws="alpha", tag="people")["hits"]) == 1


def test_search_sensitive_hidden_then_shown_with_flag(sample):
    assert memory.search("pricing", ws="alpha")["hits"] == []
    [hit] = memory.search("pricing", ws="alpha", sensitive=True)["hits"]
    assert hit["sensitive"] is True


def test_search_sees_hand_edit_without_reindex_command(sample):
    memory.search("budget", ws="alpha")
    files.append_line(sample / "workspaces" / "alpha" / "memory.md", "- [fact] handwritten kumquat note")
    assert len(memory.search("kumquat", ws="alpha")["hits"]) == 1


def test_search_drops_hit_whose_line_was_edited_out(sample, monkeypatch):
    memory.search("sponsor", ws="alpha")
    monkeypatch.setattr(index, "ensure_fresh", lambda conn, root: None)
    p = sample / "workspaces" / "alpha" / "memory.md"
    p.write_text(p.read_text(encoding="utf-8").replace("is sponsor", "is NOT sponsor"), encoding="utf-8")
    hits = memory.search("Head of Operations", ws="alpha")["hits"]
    assert hits == []
    assert len(memory.search("NOT sponsor", ws="alpha")["hits"]) == 1


def test_search_after_db_deleted(sample):
    before = [h["raw"] for h in memory.search("session", ws="alpha")["hits"]]
    assert before
    (config.local_dir() / "atlas.db").unlink()
    assert [h["raw"] for h in memory.search("session", ws="alpha")["hits"]] == before


def test_search_from_self_spans_all_workspaces_with_level_on_each_hit(sample, team):
    res = memory.search("zebra")
    levels = {h["level"] for h in res["hits"]}
    assert levels == {"self", "team:team-one"}


def test_search_ws_flag_narrows_to_one_workspace(sample, team):
    hits = memory.search("zebra", ws="team-one")["hits"]
    assert {h["level"] for h in hits} == {"team:team-one"}


def test_search_as_workspace_never_returns_other_workspace_or_self_memory(sample, team):
    assert memory.search("zebra", ws="alpha")["hits"] == []
    assert memory.search("confidential", ws="alpha")["hits"] == []


def test_search_workspace_sees_me_when_reads_self(sample):
    hits = memory.search("Manager", ws="alpha")["hits"]
    assert [h["level"] for h in hits] == ["me"]


def test_search_team_never_sees_me(sample, team):
    assert memory.search("Manager", ws="team-one")["hits"] == []


def test_search_from_self_includes_team_workspace(sample, team):
    assert any(h["level"] == "team:team-one" for h in memory.search("rollout")["hits"])


def test_search_missing_fixed_file_no_crash(sample):
    (sample / "workspaces" / "alpha" / "AGENTS.md").unlink()
    (sample / "workspaces" / "alpha" / "Archive" / "history.md").unlink()
    assert len(memory.search("budget", ws="alpha")["hits"]) == 1


def test_search_limit(sample):
    assert len(memory.search("", ws="alpha", category="decision", limit=1)["hits"]) == 1


def test_search_unicode_query(sample):
    from atlas_cli import memory
    memory.add("memory.md", "- [fact] caf\u00e9 au lait", ws="alpha")
    assert len(memory.search("CAF\u00c9", ws="alpha")["hits"]) == 1


def test_search_message_lines_and_cli(sample, capsys):
    assert cli.main(["search", "budget", "--ws", "alpha"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("workspaces/alpha/memory.md:9: - [decision] Deliver two sessions")
    assert cli.main(["search", "pricing", "--ws", "alpha", "--sensitive", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["hits"][0]["sensitive"] is True
    assert cli.main(["search", "nothing-here-xyz", "--ws", "alpha"]) == 0
    assert "No matches" in capsys.readouterr().out


# ======================================================================
# from test_setup.py
# ======================================================================

WS_FIXED = ["AGENTS.md", "memory.md", "Archive/history.md", ".atlas"]


def test_setup_creates_self_layout_and_db(root, atlas_env):
    res = memory.setup(root)
    s = root / "self"
    for rel in ["AGENTS.md", "me.md", "memory.md", "CLAUDE.md", "Archive/history.md", ".atlas"]:
        assert (s / rel).exists(), rel
    assert (root / "atlas.json").exists() and not (s / "workspaces.json").exists()
    assert (atlas_env / "atlas.db").exists()
    assert not list(root.rglob("atlas.db"))
    assert res["ok"] and "nightly" not in res
    assert config.get_root() == root
    assert (s / "CLAUDE.md").read_text(encoding="utf-8").strip() == "See AGENTS.md."


def test_setup_with_workspaces_flag(root):
    res = memory.setup(root, ["alpha", "beta"])
    for name in ("alpha", "beta"):
        for rel in WS_FIXED:
            assert (root / "workspaces" / name / rel).exists(), (name, rel)
    assert [w.name for w in config.load_workspaces(root)] == ["alpha", "beta"]
    assert any(p.endswith("alpha/memory.md") for p in res["created"])


def test_setup_twice_keeps_user_edits(root):
    memory.setup(root, ["alpha"])
    me = root / "self" / "me.md"
    me.write_text("---\ntitle: me\n---\n- [fact] I edited this\n", encoding="utf-8")
    res = memory.setup(root, ["alpha"])
    assert "I edited this" in me.read_text(encoding="utf-8")
    assert "self/me.md" in res["skipped"]
    assert [w.name for w in config.load_workspaces(root)] == ["alpha"]


def test_setup_new_folder_is_not_existing(root):
    res = memory.setup(root)
    assert res["existing"] is False
    assert "admin init" in res["next"]


def test_setup_on_existing_memory_uses_it_as_is(root, atlas_env):
    """A second computer: same synced folder, empty local data dir."""
    import shutil
    memory.setup(root, ["alpha"])
    me = root / "self" / "me.md"
    me.write_text("---\ntitle: me\n---\n- [fact] I edited this\n", encoding="utf-8")
    shutil.rmtree(atlas_env)
    res = memory.setup(root)
    assert res["existing"] is True
    assert res["created"] == []
    assert res["workspaces"] == ["alpha"]
    assert "Found existing Atlas memory" in res["message"]
    assert "admin init" not in res["next"]
    assert "I edited this" in me.read_text(encoding="utf-8")
    assert memory.status()["db"]["exists"]


def test_setup_indexes_everything(root):
    memory.setup(root, ["alpha"])
    st = memory.status()
    assert st["db"]["exists"] and st["db"]["files"] >= 8


def test_add_personal_creates_five_fixed_items(root):
    memory.setup(root)
    res = memory.create("alpha", bot="bot-alpha")
    d = root / "workspaces" / "alpha"
    for rel in WS_FIXED:
        assert (d / rel).exists(), rel
    assert not (d / "workspace.json").exists()
    [cfg] = json.loads((root / "atlas.json").read_text(encoding="utf-8"))["workspaces"]
    assert cfg["type"] == "personal" and cfg["bot"] == "bot-alpha" and cfg["reads_self"] == ["me.md"]
    assert res["path"] == str(d)


def test_add_team_with_members_and_external_path(root, tmp_path):
    memory.setup(root)
    shared = tmp_path / "shared drive"
    memory.create("team-one", type="team", path=shared, members=["member-a", "member-b"])
    cfg = json.loads((shared / "workspace.json").read_text(encoding="utf-8"))
    assert cfg["type"] == "team" and [m["id"] for m in cfg["members"]] == ["member-a", "member-b"]
    assert cfg["dream_runner"] == ""
    [ws] = config.load_workspaces(root)
    assert ws.path == shared and ws.type == "team"


def test_add_registers_and_indexes(root):
    from atlas_cli import index
    memory.setup(root)
    memory.create("alpha")
    conn = index.connect()
    assert conn.execute("select count(*) from workspaces where name='alpha'").fetchone()[0] == 1
    assert conn.execute("select count(*) from files where workspace='alpha'").fetchone()[0] >= 2


@pytest.mark.parametrize("bad", ["Alpha", "-x", "a b", "", "a/b"])
def test_add_bad_name(root, bad):
    memory.setup(root)
    with pytest.raises(AtlasError) as e:
        memory.create(bad)
    assert e.value.code == "bad_name"


def test_add_duplicate(root):
    memory.setup(root)
    memory.create("alpha")
    with pytest.raises(AtlasError) as e:
        memory.create("alpha")
    assert e.value.code == "workspace_exists"


def test_status_before_setup_not_set_up():
    with pytest.raises(AtlasError) as e:
        memory.status()
    assert e.value.code == "not_set_up"


def test_status_lists_workspaces_and_counts(root):
    memory.setup(root, ["alpha"])
    files.append_line(root / "workspaces" / "alpha" / "memory.md", "- [fact] one")
    st = memory.status()
    [alpha] = st["workspaces"]
    assert alpha["name"] == "alpha" and alpha["memory_lines"] == 1 and alpha["missing"] == []
    assert st["self"]["missing"] == []


def test_status_reports_missing_fixed_file_without_crash(root):
    memory.setup(root, ["alpha"])
    (root / "workspaces" / "alpha" / "memory.md").unlink()
    st = memory.status()
    assert st["workspaces"][0]["missing"] == ["memory.md"]
    assert st["workspaces"][0]["memory_lines"] == 0


def test_status_reports_missing_workspace_folder(root):
    import shutil
    memory.setup(root, ["alpha"])
    shutil.rmtree(root / "workspaces" / "alpha")
    st = memory.status()
    assert st["workspaces"][0]["missing"] == ["<workspace folder>"]


def test_cli_setup_json_and_error_exit_codes(root, capsys):
    assert cli.main(["create", "--root", str(root), "--workspace", "alpha", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] is True and (root / "workspaces" / "alpha").exists()
    assert cli.main(["create", "alpha", "--json"]) == 1
    err = json.loads(capsys.readouterr().out)
    assert err == {"ok": False, "error": "workspace_exists", "message": err["message"]}
    assert cli.main(["admin", "status"]) == 0
    assert "alpha" in capsys.readouterr().out


def test_cli_create_makes_a_workspace_and_needs_a_name(root, capsys):
    assert cli.main(["create", "--root", str(root), "--json"]) == 0
    capsys.readouterr()
    assert cli.main(["create", "beta", "--json"]) == 0
    assert (root / "workspaces" / "beta" / "memory.md").exists()
    capsys.readouterr()
    assert cli.main(["create", "--json"]) == 1
    assert json.loads(capsys.readouterr().out)["error"] == "bad_arguments"


# ---------------------------------------------------------------- atlas.json folders and note templates

def test_setup_creates_no_empty_folders(root):
    memory.setup(root, ["alpha"])
    for base in (root / "self", root / "workspaces" / "alpha"):
        for d in ["Projects", "Outputs", "Areas", "Resources", "AI-Toolkit"]:
            assert not (base / d).exists(), (base, d)
        assert (base / "AGENTS.md").is_file() and (base / "Archive" / "history.md").is_file()
    empty = [p for p in root.rglob("*") if p.is_dir() and not any(p.iterdir()) and ".atlas" not in p.parts]
    assert empty == []


def test_new_workspace_creates_only_the_folders_asked_for(root):
    memory.setup(root)
    memory.create("alpha", folders=["Clients", "Outputs"])
    d = root / "workspaces" / "alpha"
    assert (d / "Clients").is_dir() and (d / "Outputs").is_dir() and not (d / "Projects").exists()


def test_create_folders_rejects_paths_outside(root):
    memory.setup(root)
    with pytest.raises(AtlasError):
        memory.create("alpha", folders=["../escape"])


def test_setup_writes_one_template_per_type(root):
    memory.setup(root)
    for kind in ("memory", "project", "area", "person"):
        assert (root / "templates" / f"{kind}.md").exists(), kind


def test_memory_md_comes_from_template_with_name_filled(root):
    memory.setup(root, ["alpha"])
    mem = (root / "workspaces" / "alpha" / "memory.md").read_text(encoding="utf-8")
    assert "title: Alpha" in mem and "{{" not in mem


def test_setup_again_keeps_user_edits_to_atlas_json_and_templates(root):
    memory.setup(root)
    cfg = config.read_atlas(root)
    cfg["folders"] = ["Mine"]
    config.write_atlas(root, cfg)
    (root / "templates" / "project.md").write_text("# mine\n", encoding="utf-8")
    memory.setup(root)
    assert config.read_atlas(root)["folders"] == ["Mine"]
    assert (root / "templates" / "project.md").read_text(encoding="utf-8") == "# mine\n"


def test_create_with_template_starts_new_file(root, capsys, monkeypatch):
    import io
    from atlas_cli import memory
    monkeypatch.setattr("sys.stdin", io.StringIO(""))
    memory.setup(root, ["alpha"])
    (root / "templates" / "project.md").write_text("---\ntitle: {{title}}\ntype: project\n---\n## Goal\n", encoding="utf-8")
    memory.create_file("Projects/website-redesign.md", "- [decision] Launch in May.", ws="alpha", template="project")
    text = (root / "workspaces" / "alpha" / "Projects" / "website-redesign.md").read_text(encoding="utf-8")
    assert text.startswith("---\ntitle: Website redesign\n") and text.endswith("- [decision] Launch in May.\n")
    memory.add("Projects/website-redesign.md", "- [fact] More.", ws="alpha")
    assert (root / "workspaces" / "alpha" / "Projects" / "website-redesign.md").read_text(encoding="utf-8").count("## Goal") == 1
    assert cli.main(["create", "Projects/x.md", "--template", "person", "--ws", "alpha", "--json"]) == 0
    assert cli.main(["create", "Projects/new-folder/", "--ws", "alpha", "--json"]) == 0
    assert (root / "workspaces" / "alpha" / "Projects" / "new-folder").is_dir()
    assert "type: person" in (root / "workspaces" / "alpha" / "Projects" / "x.md").read_text(encoding="utf-8")


def test_create_with_unknown_template_is_an_error(root):
    from atlas_cli import memory
    memory.setup(root, ["alpha"])
    with pytest.raises(AtlasError) as e:
        memory.create_file("a.md", "x", ws="alpha", template="nope")
    assert e.value.code == "bad_template"


def test_templates_folder_is_not_indexed(root):
    memory.setup(root)
    hits = memory.search("decisions", limit=50)["hits"]
    assert hits and not any(h["file"].replace("\\", "/").startswith((root / "templates").as_posix()) for h in hits)


# ======================================================================
# from test_golden.py
# ======================================================================

def test_load_alpha_matches_spec(sample):
    res = memory.load("alpha")
    assert [a["level"] for a in res["agents"]] == ["self", "alpha"]
    assert res["me"]["text"].count("[fact]") == 2
    assert "session-prep" in [s["name"] for s in res["skills"]]
    assert "Decisions" in res["memory"]["text"]


def test_search_pricing_hidden_without_sensitive_flag(sample):
    assert memory.search("Pricing agreed", ws="alpha")["hits"] == []
    assert len(memory.search("Pricing agreed", ws="alpha", sensitive=True)["hits"]) == 1


def test_decisions_in_alpha_returns_two_lines(sample):
    texts = [h["text"] for h in memory.search("", ws="alpha", category="decision")["hits"]]
    assert len(texts) == 2 and any("two sessions, not four" in t for t in texts)


def test_search_past_finds_four_sessions_decision(sample):
    [hit] = memory.search("Four sessions planned", ws="alpha", past=True)["hits"]
    assert hit["state"] == "past" and hit["file"].endswith("history.md")


def test_person_x_is_linked_in_several_files_with_no_page(sample):
    conn = index.connect()
    index.reindex(conn, sample)
    rows = conn.execute("select from_file, relation, target_file from links where target_name='Person X'").fetchall()
    assert {r["relation"] for r in rows} == {"relates_to", "sponsored_by"}
    assert {r["from_file"].replace("\\", "/").rsplit("/", 1)[1] for r in rows} == {"memory.md", "brief.md"}
    assert all(r["target_file"] is None for r in rows)
    assert not list(sample.rglob("Person X.md"))


def test_status_lists_three_workspaces(sample, tmp_path):
    memory.create("beta", bot="bot-beta")
    memory.create("team-one", type="team", path=tmp_path / "shared", members=["member-a", "member-b"])
    st = memory.status()
    assert [w["name"] for w in st["workspaces"]] == ["alpha", "beta", "team-one"]
    assert [w["type"] for w in st["workspaces"]] == ["personal", "personal", "team"]


# ======================================================================
# from test_review_fixes.py
# ======================================================================

def test_stale_index_heals_when_mtime_and_size_unchanged(sample):
    p = sample / "workspaces" / "alpha" / "memory.md"
    assert len(memory.search("Head of Operations", ws="alpha")["hits"]) == 1
    st = p.stat()
    p.write_text(p.read_text(encoding="utf-8").replace("sponsor,", "sponsoX,"), encoding="utf-8")
    os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns))
    assert p.stat().st_size == st.st_size
    assert memory.search("Head of Operations", ws="alpha")["hits"] == []
    assert len(memory.search("sponsoX", ws="alpha")["hits"]) == 1


@pytest.mark.parametrize("name", ["me", "self"])
def test_reserved_workspace_names(sample, name):
    with pytest.raises(AtlasError) as e:
        memory.create(name)
    assert e.value.code == "bad_name"


def test_non_utf8_file_does_not_break_other_commands(sample):
    memory.create("beta")
    old = sample / "workspaces" / "beta" / "Resources" / "old.md"
    old.parent.mkdir(parents=True, exist_ok=True)
    old.write_bytes("- [fact] caf\u00e9 legacyterm\n".encode("cp1252"))
    assert len(memory.search("budget", ws="alpha")["hits"]) == 1
    assert memory.status()["ok"]
    assert len(memory.search("legacyterm", ws="beta")["hits"]) == 1
    before = old.read_bytes()
    with pytest.raises(AtlasError) as e:
        memory.add("Resources/old.md", "x", ws="beta")
    assert e.value.code == "bad_encoding" and old.read_bytes() == before


@pytest.mark.parametrize("bad", ["workspace.json", ".atlas/ledger/a.jsonl", "Archive", "notes.txt", ".atlas/x.md"])
def test_file_option_only_allows_markdown_outside_atlas_dir(sample, bad):
    before = (sample / "atlas.json").read_bytes()
    with pytest.raises(AtlasError) as e:
        memory.add(bad, "x", ws="alpha")
    assert e.value.code == "bad_file"
    assert (sample / "atlas.json").read_bytes() == before


def test_file_option_blocks_registry_on_self(sample):
    before = (sample / "atlas.json").read_bytes()
    with pytest.raises(AtlasError) as e:
        memory.add("workspaces.json", "x")
    assert e.value.code == "bad_file" and (sample / "atlas.json").read_bytes() == before


def test_unexpected_exception_still_returns_json_error(sample, monkeypatch, capsys):
    def boom():
        raise RuntimeError("disk exploded")
    monkeypatch.setattr(memory, "status", boom)
    assert cli.main(["admin", "status", "--json"]) == 1
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] is False and out["error"] == "internal" and "disk exploded" in out["message"]


def test_load_hides_sensitive_lines_and_files(sample):
    memory.add("memory.md", "- [fact] Salary is 100k [sensitive]", ws="alpha")
    hr = sample / "workspaces" / "alpha" / "hr.md"
    hr.write_text("---\ntitle: HR\nsensitive: true\n---\n- [fact] bonus walrus\n", encoding="utf-8")
    res = memory.load("alpha")
    blob = json.dumps(res)
    assert "Salary" not in blob and "Pricing agreed" not in blob
    assert "Decisions" in res["memory"]["text"]


@pytest.mark.parametrize("value", ["true", "True", "TRUE", "yes", "on"])
def test_front_matter_sensitive_flag_is_case_and_yaml_tolerant(sample, value):
    hr = sample / "workspaces" / "alpha" / "hr.md"
    hr.write_text(f"---\ntitle: HR\nsensitive: {value}\n---\n- Bonus pool walrus\n", encoding="utf-8")
    assert memory.search("walrus", ws="alpha")["hits"] == []
    assert len(memory.search("walrus", ws="alpha", sensitive=True)["hits"]) == 1


def test_search_finds_prose_and_numbered_steps(sample):
    [hit] = memory.search("Links section", ws="alpha")["hits"]
    assert hit["category"] == "text" and hit["file"].endswith("SKILL.md")
    assert hit["raw"].startswith("2. Open the plan file")


def test_prose_and_headings_in_archive_are_past(sample):
    arch = sample / "workspaces" / "alpha" / "Archive" / "old-notes.md"
    arch.write_text("# Heading xylophone\n\nThe quarterly review prose marimba.\n", encoding="utf-8")
    assert memory.search("marimba", ws="alpha")["hits"] == []
    assert [h["state"] for h in memory.search("marimba", ws="alpha", past=True)["hits"]] == ["past"]
    assert memory.search("xylophone", ws="alpha")["hits"] == []
    assert [h["category"] for h in memory.search("xylophone", ws="alpha", past=True)["hits"]] == ["heading"]


def test_add_resolves_relative_path_against_cwd(sample, tmp_path, monkeypatch):
    cwd = tmp_path / "a" / "b"
    cwd.mkdir(parents=True)
    monkeypatch.chdir(cwd)
    memory.create("team-one", type="team", path=Path("../../shared/tm"), members=["a"])
    expected = (tmp_path / "shared" / "tm").resolve()
    assert (expected / "workspace.json").exists()
    [ws] = [w for w in config.load_workspaces(sample) if w.name == "team-one"]
    assert ws.path.resolve() == expected
    assert memory.search("", ws="team-one", category="rule")["ok"]


# ======================================================================
# from test_review_fixes2.py
# ======================================================================

AWS_SECRET = "wJalrXUtnFEMI/K7MDENG/" + "bPxRfiCYEXAMPLEKEY"
SK_TEST = "sk_" + "test_" + "4eC39HqLyjWDarjtT1zdp7dc"
SLACK_HOOK = "https://hooks.slack.com/" + "services/T024BE7LD/B01ABCDEF12/aB3dE5fG7hI9jK1lM3nO5pQ7"
BEARER = "Authorization: Bearer " + "7f3a9c2b8e1d4f6a0b5c7e9d2a4f6b8c"
HEX64 = "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08"
GRAPH_ID = "AAMkADk0ZWYwNjFmLTAxNDQtNDk3Ny1iZWJkLTQ1MjYzMTAwYjQ2ZgBGAAAAAAC"


# ---------------------------------------------------------------- critical 1: src and section


# ---------------------------------------------------------------- important 3: forget and update


# ---------------------------------------------------------------- important 4 and 5: detector

@pytest.mark.parametrize("text", [
    f"AWS_SECRET_ACCESS_KEY={AWS_SECRET}", AWS_SECRET, SK_TEST, SLACK_HOOK, BEARER,
    f"api_secret={HEX64}", "the wifi password is Tr0ub4dor&3", f"client_secret: {PW}",
])
def test_detector_catches_real_world_secrets(text):
    assert scan.find_secrets(text), text


@pytest.mark.parametrize("text", [
    "API token: needed before Friday", "Password: reset by IT on Monday",
    "token = rotate quarterly per policy",
    f"- Budget (src: mail:{GRAPH_ID}, 2026-12-18)",
    "- Thread (src: chat:19:meeting_NjA5ZTk2ZmQtYzI2Ny00NWQ1@thread.v2, 2026-12-18)",
    "- Doc (src: file:1A2b3C4d5E6f7G8h9I0jKlMnOpQrStUvWxYz, 2026-12-18)",
    "See https://contoso.sharepoint.com/sites/x/Shared%20Documents/Q3Budget2026Final.xlsx for it",
    "- [[Some Long Title With Words]] and secret:ticket-token",
])
def test_detector_leaves_ordinary_text_alone(text):
    assert scan.find_secrets(text) == [], text


def test_keyed_secret_still_found_inside_src_tail():
    assert scan.find_secrets(f"- x (src: url:https://a:{PW}@h.example.com, 2026-12-18)")


# ---------------------------------------------------------------- important 6: spans keep the label


# ---------------------------------------------------------------- important 7: concurrent edit


# ---------------------------------------------------------------- important 8: store_auto never overwrites


# ---------------------------------------------------------------- important 11 and 12: MCP


# ---------------------------------------------------------------- important 9: Windows blob size


def test_second_member_joins_existing_team_workspace(root, tmp_path, monkeypatch):
    shared = tmp_path / "shared drive"
    memory.setup(root)
    memory.create("team-one", type="team", path=shared, members=["ana", "ben"])
    memory.create_file("Projects/launch.md", "- [decision] Launch in May.", ws="team-one")
    before = (shared / "workspace.json").read_text(encoding="utf-8")
    # member b: own machine data and own root, same shared folder
    monkeypatch.setenv("ATLAS_HOME", str(tmp_path / "b-home"))
    memory.setup(tmp_path / "b-root")
    r = memory.create("team-one", type="team", path=shared)
    assert r["status"] == "joined"
    assert (shared / "workspace.json").read_text(encoding="utf-8") == before
    assert memory.search("launch", ws="team-one")["hits"]


# ---------------------------------------------------------------- ledger

def test_ledger_check_then_record_then_seen(root):
    memory.setup(root, ["alpha"])
    r = memory.ledger(["mail:A1", "mail:A2"], ws="alpha")
    assert r["new"] == ["mail:A1", "mail:A2"] and r["seen"] == []
    memory.ledger(["mail:A1"], ws="alpha", record=True, by="grokbot")
    r = memory.ledger(["mail:A1", "mail:A2"], ws="alpha")
    assert r["new"] == ["mail:A2"]
    assert r["seen"] == [{"ref": "mail:A1", "date": "2026-12-22", "by": "grokbot"}]
    text = (root / "workspaces" / "alpha" / ".atlas" / "ledger.md").read_text(encoding="utf-8")
    assert "- mail:A1 2026-12-22 grokbot\n" in text


def test_ledger_record_skips_refs_already_there(root):
    memory.setup(root, ["alpha"])
    memory.ledger(["chat:c1/9"], ws="alpha", record=True, by="claude")
    r = memory.ledger(["chat:c1/9", "cal:E5"], ws="alpha", record=True, by="grokbot")
    assert r["new"] == ["cal:E5"]
    lines = (root / "workspaces" / "alpha" / ".atlas" / "ledger.md").read_text(encoding="utf-8").splitlines()
    assert sum("chat:c1/9" in l for l in lines) == 1


def test_ledger_is_per_workspace_and_not_searchable(root):
    memory.setup(root, ["alpha", "beta"])
    memory.ledger(["mail:Z9"], ws="alpha", record=True, by="grokbot")
    assert memory.ledger(["mail:Z9"], ws="beta")["new"] == ["mail:Z9"]
    assert not memory.search("Z9", ws="alpha")["hits"]


def test_ledger_rejects_text_that_is_not_a_ref(root):
    memory.setup(root, ["alpha"])
    for bad in ["just some words", "mail:", "Mail:x", "mail:a b"]:
        with pytest.raises(AtlasError):
            memory.ledger([bad], ws="alpha", record=True)


def test_ledger_cli_json(root, capsys):
    memory.setup(root, ["alpha"])
    assert cli.main(["admin", "ledger", "mail:Q1", "--record", "--by", "grokbot", "--ws", "alpha", "--json"]) == 0
    capsys.readouterr()
    assert cli.main(["admin", "ledger", "mail:Q1", "mail:Q2", "--ws", "alpha", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["new"] == ["mail:Q2"]


# ======================================================================
# admin init: draft a new level from what other AI tools already know
# ======================================================================

def _home(tmp_path):
    home = tmp_path / "home"
    (home / ".claude").mkdir(parents=True)
    (home / ".codex").mkdir()
    return home


def test_init_self_reads_tool_files_and_claude_imports(ws, tmp_path):
    home = _home(tmp_path)
    (home / ".claude" / "CLAUDE.md").write_text("# Global\n- Short answers.\n@about-me.md\n@~/notes/role.md\n", encoding="utf-8")
    (home / ".claude" / "about-me.md").write_text("I work at Example Co.\n", encoding="utf-8")
    (home / "notes").mkdir()
    (home / "notes" / "role.md").write_text("Role: analyst\n", encoding="utf-8")
    (home / ".codex" / "AGENTS.md").write_text("Use pytest.\n", encoding="utf-8")
    r = memory.init_sources(home=home)
    paths = [Path(s["path"]).name for s in r["sources"]]
    assert paths == ["CLAUDE.md", "about-me.md", "role.md", "AGENTS.md"]
    assert r["target"] == "self"
    assert {f["file"]: f["filled"] for f in r["files"]} == {"me.md": False, "AGENTS.md": False}


def test_init_drops_tool_managed_blocks(ws, tmp_path):
    """Blocks another tool keeps between START/END markers are setup, not facts about the user."""
    home = _home(tmp_path)
    (home / ".claude" / "CLAUDE.md").write_text(
        "<!-- CODEGRAPH_START -->\n## CodeGraph\nUse codegraph_explore.\n<!-- CODEGRAPH_END -->\n"
        "- Short answers.\n", encoding="utf-8")
    (home / ".codex" / "AGENTS.md").write_text(
        "<!-- TOOL_START -->\nOnly setup here.\n<!-- TOOL_END -->\n", encoding="utf-8")
    r = memory.init_sources(home=home)
    [src] = r["sources"]
    assert Path(src["path"]).name == "CLAUDE.md"
    assert "CodeGraph" not in src["text"] and "- Short answers." in src["text"]


def test_init_writes_nothing(ws, tmp_path):
    home = _home(tmp_path)
    (home / ".claude" / "CLAUDE.md").write_text("- Be brief.\n", encoding="utf-8")
    before = {p: sha(p) for p in ws.rglob("*") if p.is_file()}
    memory.init_sources(home=home)
    memory.init_sources(ws="alpha", from_paths=[str(home / ".claude")])
    assert {p: sha(p) for p in ws.rglob("*") if p.is_file()} == before


def test_init_removes_secrets_from_sources(ws, tmp_path):
    home = _home(tmp_path)
    key = "AKIA" + "ABCDEFGHIJKLMNOP"
    (home / ".claude" / "CLAUDE.md").write_text(f"- deploy key {key}\n", encoding="utf-8")
    r = memory.init_sources(home=home)
    [src] = r["sources"]
    assert key not in src["text"] and "<secret>" in src["text"] and src["secrets_removed"] == 1
    assert key not in json.dumps(r)


def test_init_workspace_reads_only_from_paths(ws, tmp_path):
    home = _home(tmp_path)
    (home / ".claude" / "CLAUDE.md").write_text("- global rule\n", encoding="utf-8")
    proj = tmp_path / "proj"
    (proj / ".cursor" / "rules").mkdir(parents=True)
    (proj / "AGENTS.md").write_text("- project rule\n", encoding="utf-8")
    (proj / ".cursor" / "rules" / "style.mdc").write_text("- tabs\n", encoding="utf-8")
    assert memory.init_sources(ws="alpha", home=home)["sources"] == []
    r = memory.init_sources(ws="alpha", from_paths=[str(proj)], home=home)
    assert [Path(s["path"]).name for s in r["sources"]] == ["AGENTS.md", "style.mdc"]
    assert [f["file"] for f in r["files"]] == ["AGENTS.md", "memory.md"]
    assert not any(f["filled"] for f in r["files"])


def test_init_skips_atlas_own_files_and_reports_filled(ws, tmp_path):
    memory.add("memory.md", "- [decision] Chose B. (src: mail:M1, 2026-12-01)\n", ws="alpha")
    r = memory.init_sources(ws="alpha", from_paths=[str(ws / "workspaces" / "alpha")], home=_home(tmp_path))
    assert r["sources"] == []
    assert {f["file"]: f["filled"] for f in r["files"]}["memory.md"] is True


def test_init_caps_file_size(ws, tmp_path):
    home = _home(tmp_path)
    (home / ".claude" / "CLAUDE.md").write_text("x" * (memory.INIT_MAX_BYTES + 500), encoding="utf-8")
    [src] = memory.init_sources(home=home)["sources"]
    assert src["truncated"] and len(src["text"]) == memory.INIT_MAX_BYTES


def test_init_missing_from_path_fails(ws, tmp_path):
    with pytest.raises(AtlasError) as e:
        memory.init_sources(from_paths=[str(tmp_path / "nope")], home=_home(tmp_path))
    assert e.value.code == "not_found"


# ======================================================================
# pairing (personal <-> team) and the team guard
# ======================================================================

@pytest.fixture
def paired(root):
    memory.setup(root, ["acme"])
    memory.create("acme-team", type="team", pair_with="acme")
    return root


def test_create_with_pair_records_team_on_personal_entry(paired):
    [entry] = [w for w in config.read_atlas(paired)["workspaces"] if w["name"] == "acme"]
    assert entry["team"] == "acme-team"
    st = memory.status()
    assert [w for w in st["workspaces"] if w["name"] == "acme"][0]["team"] == "acme-team"
    assert "team: acme-team" in st["message"]


def test_pair_needs_the_right_types_and_makes_nothing_on_error(root):
    memory.setup(root, ["acme", "beta"])
    with pytest.raises(AtlasError) as e:
        memory.create("x-team", type="team", pair_with="nope")
    assert e.value.code == "bad_pair"
    assert "x-team" not in [w.name for w in config.load_workspaces(root)]
    with pytest.raises(AtlasError):
        memory.pair("acme", "beta")  # beta is personal


def test_admin_pair_and_clear(root):
    memory.setup(root, ["acme"])
    memory.create("acme-team", type="team")
    assert memory.pair("acme", "acme-team")["team"] == "acme-team"
    assert memory.fetch(ws="acme")["team"] == "acme-team"
    memory.pair("acme", clear=True)
    assert memory.fetch(ws="acme")["team"] is None


def test_personal_create_can_pair_with_existing_team(root):
    memory.setup(root)
    memory.create("acme-team", type="team")
    memory.create("acme", pair_with="acme-team")
    assert memory.fetch(ws="acme")["team"] == "acme-team"


@pytest.mark.parametrize("line", [
    "- [fact] SOW is an $85k fixed fee.",
    "- [fact] Budget approved at 140k.",
    "- [fact] Ana is on sick leave until May.",
    "- [fact] Ben's performance review is due.",
    "- [fact] Reach Ana at ana@example.com.",
    "- [fact] Ana's salary band is changing.",
    "- [fact] Legal is reviewing the contract.",
    "- [fact] Something private. [sensitive]",
])
def test_team_guard_blocks_personal_or_confidential_lines(paired, line):
    mem_file = paired / "teams" / "acme-team" / "memory.md"
    before = mem_file.read_text(encoding="utf-8")
    with pytest.raises(AtlasError) as e:
        memory.add("memory.md", line, ws="acme-team")
    assert e.value.code == "team_sensitive"
    assert "'acme'" in e.value.message and "--share" in e.value.message
    assert mem_file.read_text(encoding="utf-8") == before


def test_team_guard_lets_plain_team_facts_through(paired):
    r = memory.add("memory.md", "- [decision] Kickoff moved to Monday. #plan (src: mail:M12, 2026-12-20)",
                   ws="acme-team")
    assert r["status"] == "appended"


def test_team_guard_share_writes_and_tags_sensitive(paired):
    memory.add("memory.md", "- [fact] SOW is an $85k fixed fee.", ws="acme-team", share=True)
    text = (paired / "teams" / "acme-team" / "memory.md").read_text(encoding="utf-8")
    assert "- [fact] SOW is an $85k fixed fee. [sensitive]" in text


def test_team_guard_only_checks_new_lines_on_update(paired):
    memory.add("memory.md", "- [fact] SOW is an $85k fixed fee.", ws="acme-team", share=True)
    p = paired / "teams" / "acme-team" / "memory.md"
    memory.update("memory.md", p.read_text(encoding="utf-8") + "- [decision] Weekly sync on Tuesdays.\n", ws="acme-team")
    with pytest.raises(AtlasError):
        memory.update("memory.md", p.read_text(encoding="utf-8") + "- [fact] Margin is thin.\n", ws="acme-team")


def test_team_guard_on_create_file_and_never_on_personal(paired):
    with pytest.raises(AtlasError):
        memory.create_file("Notes/fees.md", "- [fact] Fee is $10k.", ws="acme-team")
    assert not (paired / "teams" / "acme-team" / "Notes" / "fees.md").exists()
    memory.add("memory.md", "- [fact] SOW is an $85k fixed fee.", ws="acme")


def test_team_guard_ignores_source_refs_and_dates(paired):
    memory.add("memory.md", "- [status] Sync held. (src: meeting:2026-12-20-555-1234, 2026-12-20)", ws="acme-team")


def test_team_guard_uses_self_sensitive_words(paired):
    data = config.read_atlas(paired)
    data["self"]["sensitive_words"] = ["Project Falcon"]
    config.write_atlas(paired, data)
    with pytest.raises(AtlasError):
        memory.add("memory.md", "- [fact] Project Falcon starts soon.", ws="acme-team")


def test_cli_share_flag_and_admin_pair(paired, capsys):
    assert cli.main(["add", "memory.md", "--ws", "acme-team", "--text", "- [fact] Fee is $5k."]) == 1
    assert cli.main(["add", "memory.md", "--ws", "acme-team", "--share", "--text", "- [fact] Fee is $5k."]) == 0
    assert cli.main(["admin", "pair", "acme", "--clear"]) == 0


# ======================================================================
# coding workspaces, the opt-in hook, upkeep nudges
# ======================================================================

@pytest.fixture
def fake_home(tmp_path, monkeypatch):
    h = tmp_path / "home"
    (h / ".claude").mkdir(parents=True)
    monkeypatch.setenv("HOME", str(h))
    monkeypatch.setenv("USERPROFILE", str(h))
    monkeypatch.chdir(tmp_path)
    return h


@pytest.fixture
def repo(tmp_path):
    r = tmp_path / "code" / "web"
    (r / "src").mkdir(parents=True)
    return r


def test_create_coding_workspace_links_repo_and_uses_coding_rules(root, repo, fake_home):
    memory.setup(root)
    r = memory.create("web", repos=[str(repo)])
    assert "coding" in r["message"] and "admin hook --show" in r["next"]
    w = {x.name: x for x in config.load_workspaces(root)}["web"]
    assert w.settings["kind"] == "coding" and w.settings["repos"] == [repo.resolve().as_posix()]
    agents = (root / "workspaces/web/AGENTS.md").read_text()
    assert "CodeGraph" in agents and "Never run `codegraph init`" in agents


def test_create_coding_refuses_missing_repo(root, tmp_path, fake_home):
    memory.setup(root)
    with pytest.raises(AtlasError) as e:
        memory.create("web", coding=True, repos=[str(tmp_path / "nope")])
    assert e.value.code == "bad_path"
    assert "web" not in {x.name for x in config.load_workspaces(root)}


def test_team_coding_keeps_repo_paths_out_of_shared_workspace_json(root, repo, tmp_path, fake_home):
    memory.setup(root)
    memory.create("web-team", type="team", path=tmp_path / "shared", repos=[str(repo)])
    shared = json.loads((tmp_path / "shared/workspace.json").read_text())
    assert shared["kind"] == "coding" and "repos" not in shared


def test_linked_repo_is_the_default_workspace(root, repo, fake_home, monkeypatch):
    memory.setup(root)
    memory.create("web", repos=[str(repo)])
    monkeypatch.chdir(repo / "src")
    assert config.resolve_target(root, None).name == "web"
    assert config.resolve_target(root, "self").name == "self"
    monkeypatch.setenv("ATLAS_WORKSPACE", "self")
    assert config.resolve_target(root, None).name == "self"


def test_deepest_linked_repo_wins(root, repo, fake_home):
    memory.setup(root)
    memory.create("mono", repos=[str(repo.parent)])
    memory.create("web", repos=[str(repo)])
    assert config.coding_workspace_for(root, repo / "src").name == "web"
    assert config.coding_workspace_for(root, repo.parent).name == "mono"
    assert config.coding_workspace_for(root, repo.parent.parent) is None


def test_fetch_adds_coding_part_with_codegraph_state(root, repo, fake_home):
    memory.setup(root)
    memory.create("web", repos=[str(repo)])
    r = memory.load("web")
    assert "=== Coding workspace ===" in r["message"]
    assert r["coding"]["repos"][0]["codegraph"] is False
    (repo / ".codegraph").mkdir()
    assert "CodeGraph indexed" in memory.load("web")["message"]
    assert memory.load(None)["coding"] is None  # Self is not a coding workspace


def test_admin_repo_turns_existing_workspace_into_coding_once(root, repo, fake_home):
    memory.setup(root, ["alpha"])
    r = memory.link_repo(str(repo), ws="alpha")
    assert r["status"] == "linked" and "now a coding workspace" in r["message"]
    agents = root / "workspaces/alpha/AGENTS.md"
    assert agents.read_text().count("This is a coding workspace") == 1
    other = repo.parent / "api"
    other.mkdir()
    memory.link_repo(str(other), ws="alpha")
    assert agents.read_text().count("This is a coding workspace") == 1
    assert len(memory.link_repo(ws="alpha")["repos"]) == 2
    r = memory.link_repo(str(other), ws="alpha", remove=True)
    assert r["repos"] == [repo.resolve().as_posix()]
    with pytest.raises(AtlasError):
        memory.link_repo(str(other), ws="alpha", remove=True)


def test_hook_setup_writes_nothing_and_picks_where(root, repo, fake_home, tmp_path):
    memory.setup(root, ["alpha"])
    memory.create("web", repos=[str(repo)])
    before = sorted(p for p in tmp_path.rglob("*") if p.is_file())
    r = memory.hook_setup()
    assert r["name"] == "self" and r["scope"] == "user"
    assert r["where"] == [(fake_home / ".claude/settings.json").as_posix()]
    assert "admin hook --ws self" in r["hook"]["hooks"]["SessionStart"][0]["hooks"][0]["command"]
    assert memory.hook_setup("web")["where"] == [(repo.resolve() / ".claude/settings.local.json").as_posix()]
    r = memory.hook_setup("alpha", folder=str(repo))
    assert r["scope"] == "folder" and "--ws alpha" in r["message"]
    assert sorted(p for p in tmp_path.rglob("*") if p.is_file() and "atlas_home" not in p.parts) == \
        [p for p in before if "atlas_home" not in p.parts]
    with pytest.raises(AtlasError):
        memory.hook_setup("nope")


def test_hook_context_named_level_else_linked_repo_else_nothing(root, repo, fake_home, tmp_path):
    memory.setup(root, ["alpha"])
    memory.create("web", repos=[str(repo)])
    assert "=== alpha AGENTS.md ===" in memory.hook_context(str(tmp_path), "alpha")
    assert "=== Coding workspace ===" in memory.hook_context(str(repo / "src"))
    assert memory.hook_context(str(tmp_path)) == ""
    assert memory.hook_context(str(tmp_path), "nope") == ""


def test_status_reports_upkeep_and_nudges_dream_then_hook(root, fake_home, atlas_env):
    memory.setup(root)
    r = memory.status()
    assert r["upkeep"]["last_dream"] is None and r["upkeep"]["dream_due"] is True
    assert "atlas admin dream --dry-run" in r["next"]
    (atlas_env / "logs").mkdir(parents=True, exist_ok=True)
    (atlas_env / "logs" / "dream-2026-12-20.log").write_text("ok\n")
    r = memory.status()
    assert r["upkeep"]["dream_days"] == 2 and r["upkeep"]["dream_due"] is False
    assert "admin hook --show" in r["next"]
    (fake_home / ".claude/settings.json").write_text(json.dumps(memory.hook_entry("self")))
    r = memory.status()
    assert r["upkeep"]["hook_files"] and "admin hook --show" not in r["next"]


def test_hook_setup_warns_when_atlas_is_not_on_path(root, fake_home, monkeypatch):
    memory.setup(root, ["alpha"])
    monkeypatch.setattr(memory.shutil, "which", lambda name: None)
    r = memory.hook_setup("alpha")
    assert r["stable"] is False and "not on PATH" in r["warning"] and r["message"].startswith(r["warning"])
    assert "atlas.py" in r["hook"]["hooks"]["SessionStart"][0]["hooks"][0]["command"]
    monkeypatch.setattr(memory.shutil, "which", lambda name: "/opt/bin/atlas")
    r = memory.hook_setup("alpha")
    assert r["stable"] is True and "warning" not in r
    assert r["hook"]["hooks"]["SessionStart"][0]["hooks"][0]["command"].startswith('"/opt/bin/atlas" admin hook')


# ---------------------------------------------------------------- memory lines: adding

def _mem(alpha):
    return (alpha / "memory.md").read_text(encoding="utf-8")


def test_add_fills_missing_date(alpha):
    r = memory.add("memory.md", "- [fact] Fresh thing.", ws="alpha")
    assert _mem(alpha).rstrip().endswith("- [fact] Fresh thing. (added 2026-12-22)")
    assert r["saved"] == "- [fact] Fresh thing. (added 2026-12-22)"
    assert r["similar"] == [] and r["warnings"] == []


def test_add_keeps_given_date(alpha):
    memory.add("memory.md", "- [fact] Dated thing. (src: user, 2026-12-01)", ws="alpha")
    assert "- [fact] Dated thing. (src: user, 2026-12-01)\n" in _mem(alpha)
    assert "(added" not in _mem(alpha)


def test_add_safe_repeat_merges_into_one_line(alpha):
    r = memory.add("memory.md", "- [decision] deliver two sessions, not four, budget cut [[Initiative one]] (src: user, 2026-12-22)",
                   ws="alpha")
    text = _mem(alpha)
    assert text.lower().count("deliver two sessions") == 1
    assert r["merged"] is True
    assert r["saved"] == ("- [decision] deliver two sessions, not four, budget cut #budget [[Initiative one]] (src: user, 2026-12-22)"
                          " (frequency 2, since 2026-12-18)")
    assert text.rstrip().endswith(r["saved"])
    hist = (alpha / "Archive" / "history.md").read_text(encoding="utf-8")
    assert "2026-12-18 to 2026-12-22 | memory.md | [decision] Deliver two sessions" in hist and "merged_into memory.md" in hist


def test_add_repeat_found_in_year_file(alpha):
    year = alpha / "Topic" / "notes-2026.md"
    year.parent.mkdir()
    year.write_text("---\ntitle: Topic 2026\ntype: subject\n---\n# Topic 2026\n\n- [fact] Zeta runs nightly. [[Topic]] (src: user, 2026-03-01)\n",
                    encoding="utf-8")
    r = memory.add("memory.md", "- [fact] zeta runs nightly [[Topic]] (src: user, 2026-12-22)", ws="alpha")
    assert r["merged"] and "(frequency 2, since 2026-03-01)" in r["saved"]
    assert "Zeta runs nightly" not in year.read_text(encoding="utf-8")


def test_add_similar_returned_not_merged(alpha):
    r = memory.add("memory.md", "- [decision] Review meeting moved to 28 Jan, room conflict. #schedule [[Initiative one]]"
                                " (src: user, 2026-12-22)", ws="alpha")
    assert r["merged"] is False
    raws = [s["raw"] for s in r["similar"]]
    assert any("21 Jan" in x for x in raws)
    first = r["similar"][0]
    assert set(first) >= {"file", "line_no", "raw", "date", "frequency"}
    assert "21 Jan" in _mem(alpha) and "28 Jan" in _mem(alpha)


def test_add_unknown_type_warns_but_saves(alpha):
    r = memory.add("memory.md", "- [banana] Odd one.", ws="alpha")
    assert "Odd one." in _mem(alpha) and r["warnings"] and "decision" in r["warnings"][0]
    r = memory.add("memory.md", "- [rule] Always do X.", ws="alpha")
    assert "AGENTS.md" in r["warnings"][0]


def test_add_sensitive_lines_never_matched(alpha):
    r = memory.add("memory.md", "- [fact] Pricing agreed for next year. #pricing (src: user, 2026-12-22)", ws="alpha")
    assert _mem(alpha).count("Pricing agreed for next year.") == 2
    assert not any("Pricing" in s["raw"] for s in r["similar"])


def test_add_team_only_identical_lines_merge(team):
    memory.add("memory.md", "- [decision] team zebra rollout approved (src: user, 2026-12-22)", ws="team-one")
    text = (team / "memory.md").read_text(encoding="utf-8")
    assert "Team zebra rollout approved." in text and "team zebra rollout approved" in text
    r = memory.add("memory.md", "- [decision] Team zebra rollout approved. (src: user, 2026-12-22)", ws="team-one")
    assert r["merged"]
    assert (team / "memory.md").read_text(encoding="utf-8").count("Team zebra rollout approved.") == 1


def test_add_to_plain_note_unchanged(alpha):
    (alpha / "Notes").mkdir()
    (alpha / "Notes" / "plan.md").write_text("# Plan\n", encoding="utf-8")
    r = memory.add("Notes/plan.md", "- [fact] Plain.", ws="alpha")
    assert (alpha / "Notes" / "plan.md").read_text(encoding="utf-8").endswith("- [fact] Plain.\n")
    assert "similar" not in r


def test_add_tag_hints_when_tag_unknown(alpha):
    r = memory.add("memory.md", "- [decision] Budget for the second session cut. #newtag [[Initiative one]]", ws="alpha")
    assert "budget" in r["tag_hints"]
    r = memory.add("memory.md", "- [fact] Something on schedule. #schedule", ws="alpha")
    assert r["tag_hints"] == []


def _coding(root, tmp_path, *names):
    repos = []
    for n in names:
        d = tmp_path / "code" / n
        (d / "src").mkdir(parents=True)
        repos.append(str(d))
    memory.create("code-ws", coding=True, repos=repos)
    return root / "workspaces" / "code-ws", [Path(r) for r in repos]


def test_add_in_coding_workspace_tags_the_repo(sample, tmp_path, monkeypatch):
    ws, repos = _coding(sample, tmp_path, "My Repo", "other")
    monkeypatch.chdir(repos[0] / "src")
    r = memory.add("memory.md", "- [decision] Use pytest. [[Tests]]", ws="code-ws")
    assert "- [decision] Use pytest. #my-repo [[Tests]] (added 2026-12-22)" in (ws / "memory.md").read_text(encoding="utf-8")
    r = memory.add("memory.md", "- [decision] Keep CI green. #my-repo", ws="code-ws")
    assert r["saved"].count("#my-repo") == 1


def test_add_coding_tag_falls_back_to_only_repo_then_workspace(sample, tmp_path, monkeypatch):
    ws, repos = _coding(sample, tmp_path, "solo")
    monkeypatch.chdir(tmp_path)
    assert "#solo" in memory.add("memory.md", "- [fact] One repo.", ws="code-ws")["saved"]
    memory.link_repo(str(tmp_path / "code" / "solo"), ws="code-ws", remove=True)
    assert "#code-ws" in memory.add("memory.md", "- [fact] No repo.", ws="code-ws")["saved"]


def test_add_outside_coding_gets_no_repo_tag(alpha):
    assert "#" not in memory.add("memory.md", "- [fact] Plain fact.", ws="alpha")["saved"]


# ---------------------------------------------------------------- memory lines: settling

OLD = "- [decision] Review meeting moved to 21 Jan. #schedule [[Initiative one]] (src: user, 2026-10-02)"
NEW = "- [decision] Review meeting moved to 28 Jan. #schedule [[Initiative one]] (src: user, 2026-12-22)"


def _two(alpha, old=OLD, new=NEW, old_file="memory.md"):
    p = alpha / old_file
    if old_file != "memory.md":
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("---\ntitle: Topic\ntype: subject\n---\n# Topic\n\n" + old + "\n", encoding="utf-8")
    else:
        with open(p, "a", encoding="utf-8") as f:
            f.write(old + "\n")
    with open(alpha / "memory.md", "a", encoding="utf-8") as f:
        f.write(new + "\n")


def _hist(alpha):
    return (alpha / "Archive" / "history.md").read_text(encoding="utf-8")


def test_settle_replaced_moves_old_to_history_with_range(alpha):
    _two(alpha)
    r = memory.settle("memory.md", OLD, NEW, how="replaced", ws="alpha")
    assert r["ok"] and r["status"] == "settled"
    text = _mem(alpha)
    assert OLD not in text and NEW in text
    assert ("- 2026-10-02 to 2026-12-22 | memory.md | " + OLD[2:] + " | superseded_by user") in _hist(alpha)


def test_settle_rejected_removes_new_keeps_old_exactly(alpha):
    _two(alpha)
    memory.settle("memory.md", OLD, NEW, how="rejected", ws="alpha")
    text = _mem(alpha)
    assert OLD in text and NEW not in text
    assert ("| memory.md | " + NEW[2:] + " | rejected_for user") in _hist(alpha)


def test_settle_same_merges_counts_and_keeps_new_position(alpha):
    old = "- [fact] Zeta runs nightly. [[Topic]] (src: user, 2026-03-01)"
    new = "- [fact] Zeta runs every night. [[Topic]] (src: user, 2026-12-22)"
    _two(alpha, old, new, old_file="Topic/notes.md")
    r = memory.settle("Topic/notes.md", old, new, how="same", ws="alpha")
    assert "Zeta" not in (alpha / "Topic" / "notes.md").read_text(encoding="utf-8")
    assert r["saved"] == "- [fact] Zeta runs every night. [[Topic]] (src: user, 2026-12-22) (frequency 2, since 2026-03-01)"
    assert _mem(alpha).rstrip().endswith(r["saved"])
    assert "| Topic/notes.md | " + old[2:] + " | merged_into memory.md" in _hist(alpha)


def test_settle_both_recorded_and_not_raised_again(alpha):
    _two(alpha)
    memory.settle("memory.md", OLD, NEW, how="both", ws="alpha")
    assert OLD in _mem(alpha) and NEW in _mem(alpha)
    rev = (alpha / ".atlas" / "reviewed.md").read_text(encoding="utf-8")
    assert rev.startswith("- 2026-12-22 ") and len(rev.split()) == 4
    target = config.resolve_target(config.get_root(), "alpha")
    assert memory.is_reviewed(target, files.parse_line(OLD), files.parse_line(NEW))
    assert memory.is_reviewed(target, files.parse_line(NEW), files.parse_line(OLD))


def test_settle_keeps_important_from_old(alpha):
    old = OLD.replace("#schedule", "#schedule #important")
    _two(alpha, old=old)
    r = memory.settle("memory.md", old, NEW, how="replaced", ws="alpha")
    assert "#important" in r["saved"] and "#important" in _mem(alpha)
    assert "settle_changed_to" in _hist(alpha)


def test_settle_refuses_when_line_changed(alpha):
    _two(alpha)
    before = _mem(alpha)
    with pytest.raises(AtlasError) as e:
        memory.settle("memory.md", OLD.replace("21 Jan", "22 Jan"), NEW, how="replaced", ws="alpha")
    assert e.value.code == "line_not_found" and "fetch" in e.value.message
    assert _mem(alpha) == before


def test_settle_refuses_duplicate_line(alpha):
    _two(alpha)
    with open(alpha / "memory.md", "a", encoding="utf-8") as f:
        f.write(OLD + "\n")
    with pytest.raises(AtlasError) as e:
        memory.settle("memory.md", OLD, NEW, how="replaced", ws="alpha")
    assert e.value.code == "line_not_unique"


def test_settle_team_needs_confirmed(team):
    old = "- [decision] Team zebra rollout approved."
    new = "- [decision] Team zebra rollout paused. (src: user, 2026-12-22)"
    with open(team / "memory.md", "a", encoding="utf-8") as f:
        f.write(new + "\n")
    with pytest.raises(AtlasError) as e:
        memory.settle("memory.md", old, new, how="replaced", ws="team-one")
    assert e.value.code == "needs_confirmation"
    memory.settle("memory.md", old, new, how="both", ws="team-one")
    memory.settle("memory.md", old, new, how="replaced", ws="team-one", confirmed=True)
    assert old not in (team / "memory.md").read_text(encoding="utf-8")


def test_settle_keeps_crlf(alpha):
    p = alpha / "memory.md"
    p.write_bytes(p.read_bytes().replace(b"\n", b"\r\n") + (OLD + "\r\n" + NEW + "\r\n").encode())
    memory.settle("memory.md", OLD, NEW, how="replaced", ws="alpha")
    raw = p.read_bytes()
    assert b"\r\n" in raw and b"\n" not in raw.replace(b"\r\n", b"")


def test_settle_blocks_secret_in_with(alpha):
    _two(alpha)
    with pytest.raises(AtlasError) as e:
        memory.settle("memory.md", OLD, f"- [fact] token={PW}", how="replaced", ws="alpha")
    assert e.value.code == "secret_detected"


def test_update_fills_dates_and_restores_dropped_frequency(alpha):
    line = "- [fact] Kept fact. (src: user, 2026-12-01) (frequency 3, since 2026-10-01)"
    with open(alpha / "memory.md", "a", encoding="utf-8") as f:
        f.write(line + "\n")
    text = _mem(alpha).replace(" (frequency 3, since 2026-10-01)", "") + "- [banana] Brand new line.\n"
    r = memory.update("memory.md", text, ws="alpha")
    out = _mem(alpha)
    assert line in out and "- [banana] Brand new line. (added 2026-12-22)" in out
    assert r["warnings"] and "similar" in r


def test_cli_update_settle_json(alpha, capsys):
    _two(alpha)
    assert cli.main(["update", "memory.md", "--settle", OLD, "--with", NEW, "--as", "replaced",
                     "--ws", "alpha", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "settled" and OLD not in _mem(alpha)


def test_mcp_atlas_update_has_settle_options():
    from atlas_cli import mcp_server
    tool = next(t for t in mcp_server.build_tools() if t["name"] == "atlas_update")
    assert {"settle", "with_line", "settle_as", "confirmed"} <= set(tool["inputSchema"]["properties"])


# ---------------------------------------------------------------- map at session start

def _doc(alpha, rel, typ, desc, extra=""):
    p = alpha / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    d = f"description: {desc}\n" if desc else ""
    p.write_text(f"---\ntitle: {p.stem}\ntype: {typ}\n{d}{extra}---\n# {p.stem}\n", encoding="utf-8")
    return p


def test_map_lists_reference_files_with_description(alpha):
    _doc(alpha, "Standards/coding.md", "reference", "How we write code. Read before writing code.")
    _doc(alpha, "Standards/plain.md", "reference", None)
    m = memory.load("alpha")["map"]
    assert {"path": "Standards/coding.md", "type": "reference",
            "description": "How we write code. Read before writing code."} in m["reference"]
    assert not any(r["path"] == "Standards/plain.md" for r in m["reference"])
    assert "Standards/coding.md" in m["text"] and "Read before writing code." in m["text"]


def test_map_groups_by_type(alpha):
    _doc(alpha, "Ops/deploy.md", "policy", "How we deploy.")
    _doc(alpha, "Standards/coding.md", "reference", "How we code.")
    text = memory.load("alpha")["map"]["text"]
    assert "Policy" in text and "Reference" in text
    assert text.index("Ops/deploy.md") > text.index("Policy") and text.index("Standards/coding.md") > text.index("Reference")


def test_map_subjects_with_counts_and_range(alpha):
    p = alpha / "Big topic" / "notes.md"
    p.parent.mkdir()
    p.write_text("---\ntitle: Big topic\ntype: subject\n---\n# Big topic\n\n- [fact] One. (src: user, 2026-03-02)\n"
                 "- [fact] Two. (src: user, 2026-12-01)\n", encoding="utf-8")
    y = alpha / "Big topic" / "notes-2025.md"
    y.write_text("---\ntitle: Big topic 2025\ntype: subject\n---\n# Big topic 2025\n\n- [fact] Old. (src: user, 2025-05-01)\n",
                 encoding="utf-8")
    m = memory.load("alpha")["map"]
    assert {"name": "Big topic", "files": 2, "lines": 3, "first": "2025-05-01", "last": "2026-12-01"} in m["subjects"]
    assert "Big topic/   3 lines, 2025-05-01 to 2026-12-01" in m["text"]


def test_map_top_tags_and_important(alpha):
    with open(alpha / "memory.md", "a", encoding="utf-8") as f:
        f.write("- [fact] A. #release #important\n- [fact] B. #release\n- [fact] C. #docs\n")
    m = memory.load("alpha")["map"]
    tags = {t["tag"]: t["count"] for t in m["tags"]}
    assert tags["release"] == 2 and "important" not in tags and len(m["tags"]) <= 10
    assert m["important"] == 1 and "Important: 1 line" in m["text"]


def test_map_self_lists_workspaces_with_purpose_not_contents(sample):
    alpha = sample / "workspaces" / "alpha"
    (alpha / "AGENTS.md").write_text("# Rules\n\n- Purpose: client work for alpha.\n", encoding="utf-8")
    _doc(alpha, "Standards/coding.md", "reference", "Alpha only.")
    m = memory.load("self")["map"]
    assert {"name": "alpha", "type": "personal", "purpose": "client work for alpha."} in m["workspaces"]
    assert "Alpha only." not in m["text"]
    (alpha / "AGENTS.md").write_text("---\ntitle: Rules\ndescription: Alpha from front matter.\n---\n# Rules\n",
                                     encoding="utf-8")
    assert any(w["purpose"] == "Alpha from front matter." for w in memory.load("self")["map"]["workspaces"])


def test_map_workspace_never_shows_other_workspaces(alpha, team):
    _doc(team, "Policy/team-only.md", "policy", "Team secret process.")
    m = memory.load("alpha")["map"]
    assert m["workspaces"] == [] and "team-one" not in m["text"] and "Team secret process." not in m["text"]
    _doc(alpha, "Standards/coding.md", "reference", "Alpha only.")
    assert "Alpha only." not in memory.load("team-one")["map"]["text"]


def test_map_hides_sensitive_archive_and_toolkit(alpha):
    _doc(alpha, "Private/plan.md", "reference", "Hidden plan.", extra="sensitive: true\n")
    _doc(alpha, "Archive/versions/old.md", "reference", "Old version.")
    _doc(alpha, "AI-Toolkit/skills/x.md", "reference", "Toolkit copy.")
    text = memory.load("alpha")["map"]["text"]
    assert "Hidden plan." not in text and "Old version." not in text and "Toolkit copy." not in text


def test_map_capped_at_40_lines(alpha):
    for i in range(60):
        _doc(alpha, f"Ref/doc{i:02d}.md", "reference", f"Doc {i}.")
    text = memory.load("alpha")["map"]["text"]
    assert len(text.split("\n")) <= 40 and "more" in text


def test_map_rebuilt_after_db_deleted(alpha):
    _doc(alpha, "Standards/coding.md", "reference", "Read before writing code.")
    memory.load("alpha")
    (config.local_dir() / "atlas.db").unlink()
    assert "Read before writing code." in memory.load("alpha")["map"]["text"]


def test_fetch_message_has_map_section(alpha):
    msg = memory.load("alpha")["message"]
    assert "=== Map ===" in msg and msg.index("=== Map ===") < msg.index("=== memory.md ===")


def test_memory_files_only_atlas_subject_names(alpha):
    for rel in ("Topic/notes.md", "Topic/notes-2025.md", "Topic/atlas-notes.md", "Topic/atlas-notes-2024.md", "Topic/plan.md"):
        p = alpha / rel
        p.parent.mkdir(exist_ok=True)
        p.write_text("---\ntitle: Topic\ntype: subject\n---\n# Topic\n", encoding="utf-8")
    target = config.resolve_target(config.get_root(), "alpha")
    names = {p.name for p in memory.memory_files(config.get_root(), target)}
    assert {"notes.md", "notes-2025.md", "atlas-notes.md", "atlas-notes-2024.md", "memory.md"} <= names
    assert "plan.md" not in names  # Atlas never names a subject file this way, so it is the user's


def test_add_two_lines_first_merges_second_still_checked(alpha):
    with open(alpha / "memory.md", "a", encoding="utf-8") as f:
        f.write("- [fact] Sponsor is Bob. [[Initiative one]] (src: user, 2026-11-01)\n")
    r = memory.add("memory.md", "- [fact] sponsor is bob [[Initiative one]] (src: user, 2026-12-20)\n"
                                "- [fact] Sponsor is Carol. [[Initiative one]] (src: user, 2026-12-21)", ws="alpha")
    assert len(r["lines"]) == 2 and r["lines"][0]["merged"]
    assert any("sponsor is bob" in s["raw"].lower() for s in r["lines"][1]["similar"])


def test_add_merge_where_old_wins_can_be_undone_exactly(alpha):
    from atlas_cli import dream
    old = "- [fact] Zeta runs nightly. [[Topic]] (src: mail:M1, 2026-11-01)"
    new = "- [fact] zeta runs nightly [[Topic]] (src: inferred, 2026-12-20)"
    with open(alpha / "memory.md", "a", encoding="utf-8") as f:
        f.write(old + "\n")
    memory.add("memory.md", new, ws="alpha")
    assert "settle_changed_to" in _hist(alpha)
    dream.undo("2026-12-22", ws="alpha", line=old)
    lines = _mem(alpha).split("\n")
    assert old in lines and new in lines and _mem(alpha).lower().count("zeta runs nightly") == 2


def test_settle_both_with_different_links_does_not_hide_other_pairs(alpha):
    a = "- [fact] Office in Sydney. [[Acme]] (src: user, 2026-12-01)"
    b = "- [fact] Office in Sydney. [[Initech]] (src: user, 2026-12-02)"
    with open(alpha / "memory.md", "a", encoding="utf-8") as f:
        f.write(a + "\n" + b + "\n")
    memory.settle("memory.md", a, b, how="both", ws="alpha")
    target = config.resolve_target(config.get_root(), "alpha")
    c = files.parse_line("- [fact] Office in Sydney. [[Globex]] (src: user, 2026-12-03)")
    assert memory.is_reviewed(target, files.parse_line(a), files.parse_line(b))
    assert not memory.is_reviewed(target, c, files.parse_line(a))
    assert memory.is_reviewed(target, files.parse_line(a.replace("[[Acme]]", "[[acme-file|Acme]]")), files.parse_line(b))


# ---------------------------------------------------------------- people and events

def _set_atlas(root, **kw):
    data = config.read_atlas(root)
    data.update(kw)
    config.write_atlas(root, data)


def test_places_default_and_override(sample):
    root = config.get_root()
    t = config.resolve_target(root, "alpha")
    assert config.places(root, t) == {"person": "People", "event": "Events", "topic": "Topics"}
    _set_atlas(root, places={"person": "03 Resources/People"})  # event keeps its default
    assert config.places(root, t) == {"person": "03 Resources/People", "event": "Events", "topic": "Topics"}
    data = config.read_atlas(root)
    for w in data["workspaces"]:
        if w["name"] == "alpha":
            w["places"] = {"event": "Meetings"}
    config.write_atlas(root, data)
    assert config.places(root, t) == {"person": "03 Resources/People", "event": "Meetings", "topic": "Topics"}


def test_places_team_reads_workspace_json(sample, team):
    import json
    cfg = json.loads((team / "workspace.json").read_text(encoding="utf-8"))
    cfg["places"] = {"person": "Team/People"}
    (team / "workspace.json").write_text(json.dumps(cfg), encoding="utf-8")
    t = config.resolve_target(config.get_root(), "team-one")
    assert config.places(config.get_root(), t)["person"] == "Team/People"


def test_create_person_goes_to_people_folder(alpha):
    r = memory.create_file("Ana Lee.md", ws="alpha", template="person")
    p = alpha / "People" / "Ana Lee.md"
    assert p.exists() and r["path"] == str(p)
    assert "title: Ana Lee" in read(p) and "type: person" in read(p)


def test_create_person_uses_configured_folder_and_full_path_wins(alpha):
    _set_atlas(config.get_root(), places={"person": "Contacts"})
    memory.create_file("raj-patel.md", ws="alpha", template="person")
    assert (alpha / "Contacts" / "raj-patel.md").exists()
    memory.create_file("Team/kim.md", ws="alpha", template="person")
    assert (alpha / "Team" / "kim.md").exists()


def test_create_event_template_dated_name_title_and_date(alpha):
    memory.create_file("2026-12-20-acme-offsite.md", ws="alpha", template="event")
    text = read(alpha / "Events" / "2026-12-20-acme-offsite.md")
    assert "title: Acme offsite" in text and "type: event" in text and "date: 2026-12-20" in text
    for h in ("## What happened", "## Decisions", "## Follow-ups", "## People"):
        assert h in text


def test_create_event_without_date_gets_today(alpha):
    memory.create_file("board-review.md", ws="alpha", template="event")
    text = read(alpha / "Events" / "2026-12-22-board-review.md")
    assert "title: Board review" in text and "date: 2026-12-22" in text


def test_event_is_a_template_choice():
    assert "event" in memory.NOTE_TYPES


def test_link_hints_on_add_for_people_and_events(alpha):
    memory.create_file("Ana Lee.md", ws="alpha", template="person")
    memory.update("People/Ana Lee.md", read(alpha / "People" / "Ana Lee.md").replace("aliases: []", "aliases: [Ana]"), ws="alpha")
    memory.create_file("2026-12-20-acme-offsite.md", ws="alpha", template="event")
    r = memory.add("memory.md", "- [decision] Ana agreed at the Acme offsite to two sessions. [[Initiative one]]", ws="alpha")
    names = {h["page"] for h in r["link_hints"]}
    assert names == {"Ana Lee", "Acme offsite"}
    assert any(h["link"] == "[[Ana Lee]]" and h["name"] == "Ana" for h in r["link_hints"])
    assert "[[Ana Lee]]" in r["message"] or "link" in r["message"].lower()


def test_link_hints_skip_linked_names_short_names_and_case(alpha):
    memory.create_file("Ana Lee.md", ws="alpha", template="person")
    memory.create_file("Al.md", ws="alpha", template="person")
    memory.create_file("Mark.md", ws="alpha", template="person")
    r = memory.add("memory.md", "- [fact] [[Ana Lee]] will mark the plan, Al too. [[Initiative one]]", ws="alpha")
    assert r["link_hints"] == []


def test_link_hints_never_cross_levels(sample, alpha):
    memory.create_file("Ana Lee.md", ws="self", template="person")
    r = memory.add("memory.md", "- [fact] Ana Lee owns billing. [[Initiative one]]", ws="alpha")
    assert r["link_hints"] == []


def test_link_hints_skip_the_page_itself(alpha):
    memory.create_file("Ana Lee.md", ws="alpha", template="person")
    r = memory.add("People/Ana Lee.md", "- [fact] Ana Lee runs finance.", ws="alpha")
    assert r["link_hints"] == []


def test_link_hints_on_update_new_lines_only_and_on_create(alpha):
    memory.create_file("Ana Lee.md", ws="alpha", template="person")
    old = read(alpha / "memory.md") + "- [fact] Ana Lee joined. [[Initiative one]] (src: user, 2026-12-01)\n"
    (alpha / "memory.md").write_text(old, encoding="utf-8")
    assert memory.update("memory.md", old + "- [fact] Budget set. [[Initiative one]]\n", ws="alpha")["link_hints"] == []
    r = memory.update("memory.md", old + "- [fact] Ana Lee approved. [[Initiative one]]\n", ws="alpha")
    assert [h["page"] for h in r["link_hints"]] == ["Ana Lee"]
    r = memory.create_file("Notes/sync.md", "Met Ana Lee about scope.", ws="alpha")
    assert [h["page"] for h in r["link_hints"]] == ["Ana Lee"]


def test_map_shows_people_and_events_counts_not_lists(alpha):
    memory.create_file("Ana Lee.md", ws="alpha", template="person")
    memory.create_file("Raj Patel.md", ws="alpha", template="person")
    memory.create_file("2026-12-20-acme-offsite.md", ws="alpha", template="event")
    memory.create_file("2026-11-02-kickoff.md", ws="alpha", template="event")
    m = memory.load("alpha")["map"]
    assert m["people"] == {"folder": "People", "count": 2}
    assert m["events"]["count"] == 2 and m["events"]["latest"] == {"title": "Acme offsite", "date": "2026-12-20"}
    assert "People: 2 pages in People/" in m["text"] and "Events: 2 in Events/, latest 2026-12-20 Acme offsite" in m["text"]
    assert "Ana Lee" not in m["text"]


def test_status_reports_places(sample):
    r = memory.status()
    assert r["places"] == {"person": "People", "event": "Events", "topic": "Topics"}
    assert "People, events and topics: People/, Events/, Topics/" in r["message"]
    assert all("places" not in w for w in r["workspaces"])
    data = config.read_atlas(config.get_root())
    data["workspaces"][0]["places"] = {"event": "Meetings"}
    config.write_atlas(config.get_root(), data)
    assert memory.status()["workspaces"][0]["places"] == {"person": "People", "event": "Meetings", "topic": "Topics"}


def test_create_topic_page_and_hints_and_map(alpha):
    assert "topic" in memory.NOTE_TYPES
    memory.create_file("Pricing.md", ws="alpha", template="topic")
    text = read(alpha / "Topics" / "Pricing.md")
    assert "title: Pricing" in text and "type: topic" in text and "## Summary" in text
    r = memory.add("memory.md", "- [fact] Pricing review moves to March. [[Initiative one]]", ws="alpha")
    assert [h["page"] for h in r["link_hints"]] == ["Pricing"]
    m = memory.load("alpha")["map"]
    assert m["topics"] == {"folder": "Topics", "count": 1} and "Topics: 1 in Topics/" in m["text"]


def test_page_suggestions_missing_orphan_stale(alpha):
    import os, time
    rows = "".join(f"- [fact] Item {i} with [[Raj Patel]]. (src: user, 2026-12-{i + 1:02d})\n" for i in range(5))
    rows += "- [fact] Only twice [[Kim]]. (src: user, 2026-12-01)\n- [fact] Again [[Kim]]. (src: user, 2026-12-02)\n"
    rows += "- [fact] Ana Lee update [[Ana Lee]]. (src: user, 2026-12-10)\n"
    (alpha / "memory.md").write_text(read(alpha / "memory.md") + rows, encoding="utf-8")
    memory.create_file("Ana Lee.md", ws="alpha", template="person")
    memory.create_file("Nobody.md", ws="alpha", template="topic")
    old = time.time() - 200 * 86400
    os.utime(alpha / "People" / "Ana Lee.md", (old, old))
    s = memory.page_suggestions(ws="alpha")
    assert {x["name"]: x["links"] for x in s["missing"]} == {"Raj Patel": 5}
    assert [x["path"] for x in s["orphans"]] == ["Topics/Nobody.md"]
    assert [x["path"] for x in s["stale"]] == ["People/Ana Lee.md"] and s["stale"][0]["newer_lines"] == 1


def test_add_preview_suggests_without_writing(alpha):
    memory.create_file("Ana Lee.md", ws="alpha", template="person")
    memory.create_file("Pricing.md", ws="alpha", template="topic")
    with open(alpha / "memory.md", "a", encoding="utf-8") as f:
        f.write("- [fact] Workshop venue is Hall B. #venue [[Initiative one]] (src: user, 2026-11-01)\n")
    before, hist = read(alpha / "memory.md"), read(alpha / "Archive" / "history.md")
    r = memory.add("memory.md", "- [fact] Ana Lee wants the workshop venue moved. [[Initiative one]]", ws="alpha", preview=True)
    assert r["status"] == "preview" and read(alpha / "memory.md") == before
    assert read(alpha / "Archive" / "history.md") == hist
    assert r["saved"].endswith("(added 2026-12-22)") and r["merged"] is False
    assert {h["page"] for h in r["link_hints"]} == {"Ana Lee"}
    assert "venue" in r["tag_hints"]
    assert "Confirm" in r["message"] or "confirm" in r["message"]


def test_add_preview_reports_a_merge_and_blocks_secrets(alpha):
    with open(alpha / "memory.md", "a", encoding="utf-8") as f:
        f.write("- [fact] Zeta runs nightly. [[Topic]] (src: user, 2026-11-01)\n")
    r = memory.add("memory.md", "- [fact] zeta runs nightly [[Topic]] (src: user, 2026-12-20)", ws="alpha", preview=True)
    assert r["merged"] is True and "frequency 2" in r["saved"]
    with pytest.raises(memory.AtlasError):
        memory.add("memory.md", "- [fact] key AKIAIOSFODNN7EXAMPLE [[Topic]]", ws="alpha", preview=True)


def test_add_preview_cli_flag(alpha, capsys):
    from atlas_cli import cli
    before = read(alpha / "memory.md")
    cli.main(["add", "memory.md", "--ws", "alpha", "--preview", "--json", "--text", "- [fact] New plan. [[Initiative one]]"])
    assert '"preview"' in capsys.readouterr().out and read(alpha / "memory.md") == before


def test_settle_with_an_empty_old_line_says_so(alpha):
    with pytest.raises(memory.AtlasError) as e:
        memory.settle("memory.md", "  ", "- [fact] New. [[Topic]]", how="replaced", ws="alpha")
    assert e.value.code == "no_line" and "old line" in str(e.value.message)


# ---------------------------------------------------------------- capture hook (save what Claude writes)

@pytest.fixture
def cap(root, fake_home, tmp_path, monkeypatch):
    """Self, personal workspaces alpha and beta, a team paired with alpha, and a client folder for alpha.

    tmp_path sits in the system temp folder, so the capture's temp list points somewhere else."""
    monkeypatch.setattr(memory, "_temp_folders", lambda: [str(tmp_path / "systemp")])
    memory.setup(root, ["alpha", "beta"])
    memory.create("crew", type="team", path=tmp_path / "shared" / "crew", pair_with="alpha")
    client = tmp_path / "clients" / "rock"
    client.mkdir(parents=True)
    memory.capture_folder(str(client), ws="alpha")
    return {"root": root, "client": client, "tmp": tmp_path,
            "alpha": root / "workspaces" / "alpha", "beta": root / "workspaces" / "beta", "self": root / "self"}


def _write(path: Path, text: str = "# Findings\n\nThe plant runs two shifts.\n") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _ev(path: Path, tool: str = "Write", cwd: Path | None = None, session: str = "sess-1234abcd", **extra) -> dict:
    key = "notebook_path" if tool == "NotebookEdit" else "file_path"
    return {"session_id": session, "cwd": str(cwd or path.parent), "hook_event_name": "PostToolUse",
            "tool_name": tool, "tool_input": {key: str(path)},
            "tool_response": {"filePath": str(path), "type": "create"}, **extra}


def test_capture_routes_by_capture_folder_longest_prefix_ws_env_coding_and_self(cap, tmp_path, monkeypatch, repo):
    root, client = cap["root"], cap["client"]
    t = lambda p, cwd=None, ws=None: memory.capture_target(root, Path(p).resolve(), cwd, ws).name
    assert t(client / "a.md") == "alpha"
    deep = client / "beta-part"
    deep.mkdir()
    memory.capture_folder(str(deep), ws="beta")
    assert t(deep / "a.md") == "beta" and t(client / "a.md") == "alpha"
    assert t(client / "a.md", ws="beta") == "beta"
    other = tmp_path / "loose" / "a.md"
    assert t(other) == "self"
    monkeypatch.setenv("ATLAS_WORKSPACE", "beta")
    assert t(other) == "beta" and t(client / "a.md") == "alpha"
    monkeypatch.delenv("ATLAS_WORKSPACE")
    memory.create("web", repos=[str(repo)])
    assert t(repo / "src" / "x.md") == "web"
    assert t(other, cwd=str(repo)) == "web"
    assert t(other, cwd=str(client)) == "alpha"
    with pytest.raises(AtlasError):
        t(other, ws="nope")


def test_capture_team_match_goes_to_paired_personal_else_self(cap, tmp_path):
    root = cap["root"]
    shared = tmp_path / "team-folder"
    shared.mkdir()
    memory.capture_folder(str(shared), ws="crew")
    assert memory.capture_target(root, (shared / "a.md").resolve(), None).name == "alpha"
    assert memory.capture_target(root, (shared / "a.md").resolve(), None, "crew").name == "alpha"
    memory.pair("alpha", clear=True)
    assert memory.capture_target(root, (shared / "a.md").resolve(), None).name == "self"


def test_capture_with_no_self_skips_and_logs_once(root, fake_home, tmp_path, monkeypatch):
    monkeypatch.setattr(memory, "_temp_folders", lambda: [str(tmp_path / "systemp")])
    memory.setup(root, ["alpha"], make_self=False)
    f = _write(tmp_path / "loose" / "a.md")
    assert memory.capture(_ev(f))["status"] == "skipped"
    assert memory.capture(_ev(f))["why"] == "no level"
    log = (root / ".atlas" / "capture-errors.log").read_text(encoding="utf-8")
    assert log.count("no_self:") == 1


def test_capture_skips_atlas_root_temp_claude_secrets_and_excludes(cap, fake_home, tmp_path, monkeypatch):
    root, client = cap["root"], cap["client"]
    skip = lambda p, **kw: memory.capture(_ev(_write(p), **kw))
    assert skip(root / "self" / "x.md")["why"] == "inside the Atlas memory folder"
    assert skip(tmp_path / "systemp" / "x.md")["why"] == "temp folder"
    assert skip(tmp_path / "pad" / "x.md", scratchpad_dir=str(tmp_path / "pad"))["why"] == "temp folder"
    assert skip(fake_home / ".claude" / "plans" / "x.md")["why"] == "Claude's own folder"
    for name in (".env", ".env.local", "server.pem", "api.key", "id_rsa", "cert.pfx", "credentials-prod.json", ".npmrc"):
        assert skip(client / name)["why"] == "secret file", name
    assert skip(client / "node_modules" / "pkg" / "README.md")["why"] == "excluded"
    assert skip(client / ".git" / "COMMIT.md")["why"] == "excluded"
    assert not (cap["alpha"] / "Incoming").exists()


def test_capture_copies_markdown_then_updates_the_same_copy(cap):
    alpha, client = cap["alpha"], cap["client"]
    f = _write(client / "Findings.md", "---\ntitle: Plant findings\ntags: [ops]\n---\n# Findings\n\nTwo shifts.\n")
    r = memory.capture(_ev(f))
    assert r["status"] == "copied" and r["target"] == "alpha"
    copy = alpha / "Incoming" / "claude" / "2026-12-22-findings.md"
    meta, body = files.split_front_matter(copy.read_text(encoding="utf-8"))
    assert meta["source"] == f.resolve().as_uri() and meta["tool"] == "Write" and meta["session"] == "sess-1234abcd"
    assert meta["title"] == "Plant findings" and meta["tags"] == ["ops"] and meta["type"] == "capture" and meta["captured"]
    assert "Two shifts." in body
    assert memory.capture(_ev(f, tool="Edit"))["status"] == "unchanged"
    _write(f, "# Findings\n\nThree shifts now.\n")
    r = memory.capture(_ev(f, tool="Edit"))
    assert r["status"] == "updated" and r["path"] == "Incoming/claude/2026-12-22-findings.md"
    assert "Three shifts now." in copy.read_text(encoding="utf-8")
    assert list((alpha / "Archive" / "versions").glob("Incoming__claude__2026-12-22-findings-*.md"))
    assert len(list((alpha / "Incoming" / "claude").iterdir())) == 1
    other = _write(client / "sub" / "findings.txt", "plain notes\n")
    assert memory.capture(_ev(other))["path"] == "Incoming/claude/2026-12-22-findings-2.md"
    assert memory.search("shifts", ws="alpha")["hits"]


def test_capture_logs_other_files_once_per_session(cap):
    alpha, client = cap["alpha"], cap["client"]
    deck = _write(client / "deck.pptx", "binary-ish")
    r = memory.capture(_ev(deck))
    assert r["status"] == "logged"
    log = alpha / "Incoming" / "claude-writes.md"
    text = log.read_text(encoding="utf-8")
    assert text.startswith("---\n") and f"| Write | {deck.resolve().as_uri()} | session sess-123" in text
    assert memory.capture(_ev(deck, tool="Edit"))["status"] == "seen"
    assert memory.capture(_ev(deck, session="other-session"))["status"] == "logged"
    assert log.read_text(encoding="utf-8").count("deck.pptx") == 2
    nb = _write(client / "model.ipynb", "{}")
    assert memory.capture(_ev(nb, tool="NotebookEdit"))["status"] == "logged"


def test_capture_big_or_secret_text_becomes_a_line_not_a_copy(cap, monkeypatch):
    alpha, client, root = cap["alpha"], cap["client"], cap["root"]
    data = config.read_atlas(root)
    data["capture"] = {"max_copy_kb": 1}
    config.write_atlas(root, data)
    big = _write(client / "big.md", "x" * 2048)
    assert memory.capture(_ev(big))["note"] == "too big to copy"
    leak = _write(client / "keys.md", "# Keys\n\naws AKIA" + "ABCDEFGHIJKLMNOP" + " here\n")
    assert memory.capture(_ev(leak))["note"] == "secret-blocked"
    assert not (alpha / "Incoming" / "claude").exists() or not list((alpha / "Incoming" / "claude").iterdir())
    text = (alpha / "Incoming" / "claude-writes.md").read_text(encoding="utf-8")
    assert "too big to copy" in text and "secret-blocked" in text and "AKIA" not in text
    data["capture"] = {"log_extensions": [".pptx"]}
    config.write_atlas(root, data)
    assert memory.capture(_ev(_write(client / "data.csv", "a,b")))["why"] == "extension not logged"


def test_capture_never_raises_and_logs_errors(cap, monkeypatch):
    client, root = cap["client"], cap["root"]
    assert memory.capture("not a dict")["status"] == "skipped"
    assert memory.capture({})["why"] == "no file"
    assert memory.capture(_ev(client / "missing.md"))["why"] == "file missing"
    failed = dict(_ev(_write(client / "a.md")), tool_response="Error: could not write")
    assert memory.capture(failed)["why"] == "tool failed"

    def boom(*a, **k):
        raise RuntimeError("disk full")
    monkeypatch.setattr(memory, "_capture_copy", boom)
    r = memory.capture(_ev(client / "a.md"))
    assert r["status"] == "error"
    assert "RuntimeError: disk full" in (root / ".atlas" / "capture-errors.log").read_text(encoding="utf-8")


def test_capture_setup_writes_nothing_and_picks_where(cap, fake_home, repo, tmp_path, monkeypatch):
    memory.create("web", repos=[str(repo)])
    before = sorted(p for p in tmp_path.rglob("*") if p.is_file() and "atlas_home" not in p.parts)
    r = memory.capture_setup()
    entry = r["hook"]["hooks"]["PostToolUse"][0]
    assert r["scope"] == "user" and r["where"] == [(fake_home / ".claude/settings.json").as_posix()]
    assert entry["matcher"] == "Write|Edit|MultiEdit|NotebookEdit" and entry["hooks"][0]["async"] is True
    assert entry["hooks"][0]["command"].endswith("admin capture")
    r = memory.capture_setup("beta", folder=str(cap["client"]))
    assert r["scope"] == "folder" and r["hook"]["hooks"]["PostToolUse"][0]["hooks"][0]["command"].endswith("--ws beta")
    assert memory.capture_setup("web")["where"] == [(repo.resolve() / ".claude/settings.local.json").as_posix()]
    off = memory.capture_setup(off=True)
    assert off["status"] == "off" and "admin capture" in off["message"]
    monkeypatch.setattr(memory.shutil, "which", lambda name: None)
    r = memory.capture_setup()
    assert r["stable"] is False and "not on PATH" in r["warning"]
    after = sorted(p for p in tmp_path.rglob("*") if p.is_file() and "atlas_home" not in p.parts)
    assert after == before
    with pytest.raises(AtlasError):
        memory.capture_setup(folder=str(tmp_path / "nope"))


def test_capture_folder_add_list_remove_and_bad_paths(cap, tmp_path):
    root, client = cap["root"], cap["client"]
    entry = lambda: next(w for w in config.read_atlas(root)["workspaces"] if w["name"] == "alpha")
    assert entry()["capture_folders"] == [client.resolve().as_posix()]
    assert memory.capture_folder(ws="alpha")["capture_folders"] == [client.resolve().as_posix()]
    memory.capture_folder(str(client), ws="alpha")
    assert len(entry()["capture_folders"]) == 1
    for bad in (tmp_path / "nope", root / "self", root.parent):
        with pytest.raises(AtlasError) as e:
            memory.capture_folder(str(bad), ws="alpha")
        assert e.value.code == "bad_path"
    with pytest.raises(AtlasError):
        memory.capture_folder(str(client), ws="nope")
    memory.capture_folder(str(client), ws="alpha", remove=True)
    assert "capture_folders" not in entry()
    with pytest.raises(AtlasError):
        memory.capture_folder(str(client), ws="alpha", remove=True)


def test_capture_a_random_looking_path_is_not_taken_for_a_secret(cap, tmp_path):
    client = cap["client"] / "s" / "924136761964" / "x9Qz7Lk2Pw8Rt5Vb3Nm6"
    client.mkdir(parents=True)
    r = memory.capture(_ev(_write(client / "notes.md")))
    assert r["status"] == "copied", r
    assert memory.capture(_ev(_write(client / "deck.pptx", "x")))["status"] == "logged"


def _patch(cwd: Path, *lines: str, **extra) -> dict:
    """A Codex PostToolUse event: the patch text is in tool_input.command."""
    patch = "\n".join(["*** Begin Patch", *lines, "*** End Patch"])
    return {"session_id": "codex-1234abcd", "cwd": str(cwd), "hook_event_name": "PostToolUse",
            "tool_name": "apply_patch", "tool_input": {"command": patch},
            "tool_response": "Success. Updated the following files:", **extra}


def test_capture_codex_patch_copies_and_logs_each_written_file(cap):
    alpha, client = cap["alpha"], cap["client"]
    _write(client / "notes.md", "# Notes\n\nAdded.\n")
    _write(client / "new name.md", "# Moved\n")
    _write(client / "data.csv", "a,b\n")
    r = memory.capture(_patch(client, "*** Add File: notes.md", "+# Notes",
                              "*** Update File: old.md", "*** Move to: new name.md", "@@", "+# Moved",
                              "*** Add File: data.csv", "+a,b", "*** Delete File: gone.md"))
    assert r["status"] == "copied"
    assert [f["status"] for f in r["files"]] == ["copied", "copied", "logged"]
    copies = sorted(p.name for p in (alpha / "Incoming" / "codex").iterdir())
    assert copies == ["2026-12-22-new-name.md", "2026-12-22-notes.md"]
    assert "data.csv" in (alpha / "Incoming" / "codex-writes.md").read_text(encoding="utf-8")
    assert not (alpha / "Incoming" / "claude").exists()


def test_capture_codex_skips_its_own_folder_but_not_its_worktrees(cap, fake_home, tmp_path):
    client = cap["client"]
    own = _write(fake_home / ".codex" / "memories" / "x.md")
    tree = _write(fake_home / ".codex" / "worktrees" / "ab12" / "repo" / "y.md")
    assert memory.capture(_patch(client, f"*** Add File: {own}"))["why"] == "Codex's own folder"
    assert memory.capture(_patch(client, f"*** Add File: {tree}"))["status"] == "copied"
    assert memory.capture(_patch(client, "*** Delete File: gone.md"))["why"] == "no file"


def test_capture_setup_for_codex_names_hooks_json_and_trust(cap, fake_home, tmp_path, monkeypatch):
    monkeypatch.delenv("CODEX_HOME", raising=False)
    r = memory.capture_setup(tool="codex")
    group = r["hook"]["hooks"]["PostToolUse"][0]
    assert group["matcher"] == "apply_patch" and group["hooks"][0]["command"].endswith("admin capture")
    assert r["where"] == [(fake_home / ".codex" / "hooks.json").as_posix()]
    assert "/hooks" in r["message"]
    inside = memory.capture_setup(tool="codex", folder=str(tmp_path))
    assert inside["where"] == [(tmp_path / ".codex" / "hooks.json").resolve().as_posix()]
    assert "Remove" in memory.capture_setup(tool="codex", off=True)["message"] or "remove" in memory.capture_setup(tool="codex", off=True)["message"]
