"""Spec section 11 sample workspace, exercised through the public commands."""
from atlas_cli import commands, config, db


def test_load_alpha_matches_spec(sample):
    res = commands.load("alpha")
    assert [a["level"] for a in res["agents"]] == ["self", "alpha"]
    assert res["me"]["text"].count("[fact]") == 2
    assert "session-prep" in [s["name"] for s in res["skills"]]
    assert "Decisions" in res["memory"]["text"]


def test_search_pricing_hidden_without_sensitive_flag(sample):
    assert commands.search("Pricing agreed", ws="alpha")["hits"] == []
    assert len(commands.search("Pricing agreed", ws="alpha", sensitive=True)["hits"]) == 1


def test_decisions_in_alpha_returns_two_lines(sample):
    texts = [h["text"] for h in commands.search("", ws="alpha", category="decision")["hits"]]
    assert len(texts) == 2 and any("two sessions, not four" in t for t in texts)


def test_search_past_finds_four_sessions_decision(sample):
    [hit] = commands.search("Four sessions planned", ws="alpha", past=True)["hits"]
    assert hit["state"] == "past" and hit["file"].endswith("history.md")


def test_replace_review_meeting_matches_spec_history_row(sample, monkeypatch):
    monkeypatch.setenv("ATLAS_TODAY", "2026-12-10")
    commands.remember("[decision] Review meeting on 14 Jan. [[Initiative one]]", src="mail:M001", ws="alpha")
    monkeypatch.setenv("ATLAS_TODAY", "2026-12-22")
    commands.replace("Review meeting on 14 Jan", "[decision] Review meeting moved to 21 Jan, room conflict. [[Initiative one]]",
                     src="mail:M009", ws="alpha")
    rows = commands.show_history(ws="alpha")["entries"]
    row = next(r for r in rows if "14 Jan" in r["text"])
    assert (row["started"], row["ended"], row["reason"]) == ("2026-12-10", "2026-12-22", "superseded_by mail:M009")
    assert "(src: mail:M001)" not in row["text"] and "(src: mail:M001, 2026-12-10)" in row["text"]


def test_person_x_is_linked_in_several_files_with_no_page(sample):
    conn = db.connect()
    db.reindex(conn, sample)
    rows = conn.execute("select from_file, relation, target_file from links where target_name='Person X'").fetchall()
    assert {r["relation"] for r in rows} == {"relates_to", "sponsored_by"}
    assert {r["from_file"].replace("\\", "/").rsplit("/", 1)[1] for r in rows} == {"memory.md", "brief.md"}
    assert all(r["target_file"] is None for r in rows)
    assert not list(sample.rglob("Person X.md"))


def test_status_lists_three_workspaces(sample, tmp_path):
    commands.add("beta", bot="bot-beta")
    commands.add("team-one", type="team", path=tmp_path / "shared", members=["member-a", "member-b"])
    st = commands.status()
    assert [w["name"] for w in st["workspaces"]] == ["alpha", "beta", "team-one"]
    assert [w["type"] for w in st["workspaces"]] == ["personal", "personal", "team"]
