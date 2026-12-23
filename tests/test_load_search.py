import json

import pytest

from atlas_cli import cli, commands, config, db, files
from atlas_cli.errors import AtlasError


@pytest.fixture
def team(sample, tmp_path):
    shared = tmp_path / "shared drive"
    commands.add("team-one", type="team", path=shared, members=["member-a"])
    (shared / "memory.md").write_text("# Team\n\n- [decision] Team zebra rollout approved.\n", encoding="utf-8")
    return shared


# ---------------------------------------------------------------- load

def test_load_orders_self_then_workspace_agents(sample):
    res = commands.load("alpha")
    assert [(a["level"], "Never write secrets" in a["text"] or "Short answers" in a["text"]) for a in res["agents"]] == [("self", True), ("alpha", True)]
    assert "Never write secrets" in res["agents"][0]["text"] and "Short answers" in res["agents"][1]["text"]


def test_load_personal_includes_me_when_reads_self(sample):
    res = commands.load("alpha")
    assert res["me"] and "Role: Manager" in res["me"]["text"]


def test_load_excludes_me_when_reads_self_empty(sample):
    p = sample / "workspaces" / "alpha" / "workspace.json"
    cfg = json.loads(p.read_text(encoding="utf-8"))
    cfg["reads_self"] = []
    p.write_text(json.dumps(cfg), encoding="utf-8")
    assert commands.load("alpha")["me"] is None


def test_load_team_never_includes_me_or_self_memory(sample, team):
    res = commands.load("team-one")
    assert res["me"] is None
    everything = json.dumps(res)
    assert "Zebra project is confidential" not in everything and "Role: Manager" not in everything
    assert "Team zebra rollout" in res["memory"]["text"]


def test_load_self_returns_me_and_memory(sample):
    res = commands.load(None)
    assert len(res["agents"]) == 1 and res["agents"][0]["level"] == "self"
    assert "Role: Manager" in res["me"]["text"] and "Zebra project" in res["memory"]["text"]


def test_load_lists_skills_with_description(sample):
    skills = {s["name"]: s for s in commands.load("alpha")["skills"]}
    assert skills["session-prep"]["description"].startswith("Prepare a session pack")
    assert skills["session-prep"]["level"] == "alpha"


def test_load_workspace_includes_self_skills_and_workspace_wins_on_name_clash(sample):
    names = [s["name"] for s in commands.load("alpha")["skills"]]
    assert "weekly-status" in names
    clash = sample / "workspaces" / "alpha" / "Skills" / "weekly-status" / "SKILL.md"
    clash.parent.mkdir(parents=True)
    clash.write_text("---\nname: weekly-status\ndescription: Alpha version.\n---\nx\n", encoding="utf-8")
    [s] = [x for x in commands.load("alpha")["skills"] if x["name"] == "weekly-status"]
    assert s["level"] == "alpha" and s["description"] == "Alpha version."


def test_load_team_includes_self_skills_but_not_self_memory(sample, team):
    res = commands.load("team-one")
    assert "weekly-status" in [s["name"] for s in res["skills"]]


def test_load_missing_memory_warns(sample):
    (sample / "workspaces" / "alpha" / "memory.md").unlink()
    res = commands.load("alpha")
    assert res["memory"]["text"] == "" and any("memory.md" in w for w in res["warnings"])


def test_load_unknown_ws_error(sample):
    with pytest.raises(AtlasError) as e:
        commands.load("nope")
    assert e.value.code == "workspace_not_found"


def test_load_uses_env_workspace(sample, monkeypatch):
    monkeypatch.setenv("ATLAS_WORKSPACE", "alpha")
    assert commands.load()["target"] == "alpha"


def test_cli_load_text_prints_files(sample, capsys):
    assert cli.main(["fetch", "--ws", "alpha"]) == 0
    out = capsys.readouterr().out
    assert "Never write secrets" in out and "Alpha memory" in out and "session-prep" in out


# ---------------------------------------------------------------- search

def test_search_finds_memory_line(sample):
    res = commands.search("budget", ws="alpha")
    assert res["method"] == "sqlite" and len(res["hits"]) == 1
    assert res["hits"][0]["rel"] == "workspaces/alpha/memory.md"


def test_search_case_insensitive(sample):
    assert len(commands.search("VENUE CAPACITY", ws="alpha")["hits"]) == 1


def test_search_skips_archive_unless_past(sample):
    assert commands.search("Four sessions planned", ws="alpha")["hits"] == []
    hits = commands.search("Four sessions planned", ws="alpha", past=True)["hits"]
    assert [h["state"] for h in hits] == ["past"]


def test_search_category_decision_in_alpha(sample):
    hits = commands.search("", ws="alpha", category="decision")["hits"]
    assert len(hits) == 2


def test_search_tag_filter(sample):
    assert len(commands.search("", ws="alpha", tag="people")["hits"]) == 1


def test_search_sensitive_hidden_then_shown_with_flag(sample):
    assert commands.search("pricing", ws="alpha")["hits"] == []
    [hit] = commands.search("pricing", ws="alpha", sensitive=True)["hits"]
    assert hit["sensitive"] is True


def test_search_sees_hand_edit_without_reindex_command(sample):
    commands.search("budget", ws="alpha")
    files.append_line(sample / "workspaces" / "alpha" / "memory.md", "- [fact] handwritten kumquat note")
    assert len(commands.search("kumquat", ws="alpha")["hits"]) == 1


def test_search_drops_hit_whose_line_was_edited_out(sample, monkeypatch):
    commands.search("sponsor", ws="alpha")
    monkeypatch.setattr(db, "ensure_fresh", lambda conn, root: None)
    p = sample / "workspaces" / "alpha" / "memory.md"
    p.write_text(p.read_text(encoding="utf-8").replace("is sponsor", "is NOT sponsor"), encoding="utf-8")
    hits = commands.search("Head of Operations", ws="alpha")["hits"]
    assert hits == []
    assert len(commands.search("NOT sponsor", ws="alpha")["hits"]) == 1


def test_search_after_db_deleted(sample):
    before = [h["raw"] for h in commands.search("session", ws="alpha")["hits"]]
    assert before
    (config.local_dir() / "atlas.db").unlink()
    assert [h["raw"] for h in commands.search("session", ws="alpha")["hits"]] == before


def test_search_from_self_spans_all_workspaces_with_level_on_each_hit(sample, team):
    res = commands.search("zebra")
    levels = {h["level"] for h in res["hits"]}
    assert levels == {"self", "team:team-one"}


def test_search_ws_flag_narrows_to_one_workspace(sample, team):
    hits = commands.search("zebra", ws="team-one")["hits"]
    assert {h["level"] for h in hits} == {"team:team-one"}


def test_search_as_workspace_never_returns_other_workspace_or_self_memory(sample, team):
    assert commands.search("zebra", ws="alpha")["hits"] == []
    assert commands.search("confidential", ws="alpha")["hits"] == []


def test_search_workspace_sees_me_when_reads_self(sample):
    hits = commands.search("Manager", ws="alpha")["hits"]
    assert [h["level"] for h in hits] == ["me"]


def test_search_team_never_sees_me(sample, team):
    assert commands.search("Manager", ws="team-one")["hits"] == []


def test_search_from_self_includes_team_workspace(sample, team):
    assert any(h["level"] == "team:team-one" for h in commands.search("rollout")["hits"])


def test_search_missing_fixed_file_no_crash(sample):
    (sample / "workspaces" / "alpha" / "AGENTS.md").unlink()
    (sample / "workspaces" / "alpha" / "Archive" / "history.md").unlink()
    assert len(commands.search("budget", ws="alpha")["hits"]) == 1


def test_search_limit(sample):
    assert len(commands.search("", ws="alpha", category="decision", limit=1)["hits"]) == 1


def test_search_unicode_query(sample):
    from atlas_cli import fileops
    fileops.add("memory.md", "- [fact] caf\u00e9 au lait", ws="alpha")
    assert len(commands.search("CAF\u00c9", ws="alpha")["hits"]) == 1


def test_search_message_lines_and_cli(sample, capsys):
    assert cli.main(["search", "budget", "--ws", "alpha"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("workspaces/alpha/memory.md:9: - [decision] Deliver two sessions")
    assert cli.main(["search", "pricing", "--ws", "alpha", "--sensitive", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["hits"][0]["sensitive"] is True
    assert cli.main(["search", "nothing-here-xyz", "--ws", "alpha"]) == 0
    assert "No matches" in capsys.readouterr().out
