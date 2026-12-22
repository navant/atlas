import json

import pytest

from atlas_cli import cli, commands, graph


@pytest.fixture
def team(sample, tmp_path):
    shared = tmp_path / "shared drive"
    commands.add("team-one", type="team", path=shared, members=["member-a"])
    (shared / "memory.md").write_text(
        "# Team\n\n- [decision] Team rollout approved. #budget [[Initiative one]]\n", encoding="utf-8")
    return shared


# ---------------------------------------------------------------- tags

def test_tags_counts_and_order(sample):
    res = graph.tags(ws="alpha")
    assert res["ok"]
    by = {t["tag"]: t["count"] for t in res["tags"]}
    assert by["budget"] == 1 and by["people"] == 1
    assert by["training"] == 1 and by["q1"] == 1  # front matter, once per file
    assert by["style"] == 1  # alpha reads me.md
    assert "pricing" not in by  # that line is sensitive
    counts = [t["count"] for t in res["tags"]]
    assert counts == sorted(counts, reverse=True)
    ties = [t["tag"] for t in res["tags"] if t["count"] == 1]
    assert ties == sorted(ties)


def test_tags_scope_follows_visibility(sample, team):
    team_tags = {t["tag"] for t in graph.tags(ws="team-one")["tags"]}
    assert "budget" in team_tags and "people" not in team_tags and "style" not in team_tags
    self_tags = {t["tag"] for t in graph.tags()["tags"]}
    assert {"people", "style", "training"} <= self_tags


# ---------------------------------------------------------------- backlinks

def test_backlinks_person_x_has_no_page(sample):
    assert not list(sample.rglob("Person X.md"))
    res = graph.backlinks("Person X", ws="alpha")
    assert res["ok"]
    got = {(h["rel"].split("/")[-1], h["relation"]) for h in res["hits"]}
    assert ("memory.md", "relates_to") in got
    assert ("brief.md", "sponsored_by") in got
    assert ("brief.md", "relates_to") in got  # the [next] line
    assert any("[next]" in h["raw"] for h in res["hits"])
    assert all(h["state"] == "current" for h in res["hits"])


def test_backlinks_alias_and_title_equal(sample):
    a = graph.backlinks("init-one", ws="alpha")["hits"]
    b = graph.backlinks("Initiative one", ws="alpha")["hits"]
    c = graph.backlinks("INITIATIVE ONE", ws="alpha")["hits"]
    d = graph.backlinks("INIT-ONE", ws="alpha")["hits"]
    key = lambda hits: [(h["file"], h["line_no"]) for h in hits]
    assert a and key(a) == key(b) == key(c) == key(d)


def test_backlinks_past_flag_includes_history(sample):
    now = graph.backlinks("Initiative one", ws="alpha")["hits"]
    assert not any(h["state"] == "past" for h in now)
    both = graph.backlinks("Initiative one", ws="alpha", past=True)["hits"]
    past = [h for h in both if h["state"] == "past"]
    assert len(past) == 2 and all("history.md" in h["file"] for h in past)
    states = [h["state"] for h in both]
    assert states == sorted(states, key=lambda s: s == "past")  # current first


def test_backlinks_hides_sensitive_unless_flag(sample):
    p = sample / "workspaces" / "alpha" / "memory.md"
    p.write_text(p.read_text(encoding="utf-8") + "- [fact] Secret deal with [[Person Y]] [sensitive]\n",
                 encoding="utf-8")
    assert graph.backlinks("Person Y", ws="alpha")["hits"] == []
    hits = graph.backlinks("Person Y", ws="alpha", sensitive=True)["hits"]
    assert len(hits) == 1


def test_backlinks_unknown_name_is_empty_ok(sample):
    res = graph.backlinks("Nobody", ws="alpha")
    assert res["ok"] and res["hits"] == []
    assert res["message"] == "Nothing links to Nobody."


def test_backlinks_respects_visibility(sample, team):
    assert graph.backlinks("Person X", ws="team-one")["hits"] == []
    team_hits = graph.backlinks("Initiative one", ws="team-one")["hits"]
    assert team_hits and all("memory.md" in h["file"] and h["level"] == "team:team-one" for h in team_hits)
    commands.add("beta")
    assert graph.backlinks("Initiative one", ws="beta")["hits"] == []
    assert graph.backlinks("Person X", ws="beta")["hits"] == []


def test_backlinks_self_sees_all_levels(sample, team):
    levels = {h["level"] for h in graph.backlinks("Initiative one")["hits"]}
    assert {"alpha", "team:team-one"} <= levels


def test_cli_tags_and_backlinks_json(sample, capsys):
    assert cli.main(["tags", "--ws", "alpha", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] and any(t["tag"] == "budget" for t in out["tags"])
    assert cli.main(["backlinks", "Person X", "--ws", "alpha", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["name"] == "Person X" and len(out["hits"]) == 3
    assert cli.main(["backlinks", "Person X", "--ws", "alpha"]) == 0
    assert "brief.md" in capsys.readouterr().out
