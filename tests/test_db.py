import sqlite3

import pytest

from atlas_cli import config, db, files

TABLES = {"workspaces", "files", "lines", "tags", "links", "text_fts", "ledger", "hits"}


def q(conn, sql, *args):
    return [tuple(r) for r in conn.execute(sql, args).fetchall()]


def test_connect_creates_all_tables_and_fts5():
    conn = db.connect()
    names = {r[0] for r in conn.execute("select name from sqlite_master")}
    assert TABLES <= names
    assert (config.local_dir() / "atlas.db").exists()


def test_reindex_indexes_lines_tags_links(sample):
    conn = db.connect()
    db.reindex(conn, sample)
    assert q(conn, "select count(*) from lines where workspace='alpha' and file like '%memory.md'")[0][0] == 9
    assert ("budget",) in q(conn, "select tag from tags")
    assert q(conn, "select count(*) from links where target_name='Initiative one'")[0][0] >= 3
    assert q(conn, "select type from workspaces where name='alpha'") == [("personal",)]


def test_reindex_only_changed_files(sample):
    conn = db.connect()
    first = db.reindex(conn, sample)
    assert first["files"] > 0
    assert db.reindex(conn, sample)["files"] == 0
    files.append_line(sample / "workspaces" / "alpha" / "memory.md", "- [fact] new line")
    assert db.reindex(conn, sample)["files"] == 1


def test_reindex_removes_deleted_file_rows(sample):
    conn = db.connect()
    db.reindex(conn, sample)
    (sample / "workspaces" / "alpha" / "Initiatives" / "initiative-one" / "brief.md").unlink()
    res = db.reindex(conn, sample)
    assert res["removed"] == 1
    assert q(conn, "select count(*) from files where path like '%brief.md'")[0][0] == 0
    assert q(conn, "select count(*) from lines where file like '%brief.md'")[0][0] == 0


def test_front_matter_tags_have_null_line_id(sample):
    conn = db.connect()
    db.reindex(conn, sample)
    assert q(conn, "select count(*) from tags where tag='training' and line_id is null")[0][0] == 1


def test_relations_section_becomes_typed_links(sample):
    conn = db.connect()
    db.reindex(conn, sample)
    rows = q(conn, "select relation, target_name, target_file is null from links where from_file like '%memory.md' and relation='has_initiative' order by target_name")
    assert rows == [("has_initiative", "Initiative one", 0), ("has_initiative", "Initiative two", 1)]


def test_link_without_page_has_null_target_file(sample):
    conn = db.connect()
    db.reindex(conn, sample)
    rows = q(conn, "select distinct target_file from links where target_name='Person X'")
    assert rows == [(None,)]


def test_alias_resolves_link(sample):
    files.append_line(sample / "workspaces" / "alpha" / "memory.md", "- [fact] see [[init-one]]")
    conn = db.connect()
    db.reindex(conn, sample)
    rows = q(conn, "select target_file from links where target_name='init-one'")
    assert rows and rows[0][0].endswith("brief.md")


def test_archive_lines_are_past(sample):
    conn = db.connect()
    db.reindex(conn, sample)
    assert q(conn, "select distinct state from lines where file like '%history.md'") == [("past",)]
    assert q(conn, "select archived from files where path like '%history.md'") == [(1,)]


def test_sensitive_line_not_in_fts(sample):
    conn = db.connect()
    db.reindex(conn, sample)
    assert q(conn, "select count(*) from text_fts where text_fts match 'pricing'")[0][0] == 0
    assert q(conn, "select sensitive from lines where text like 'Pricing agreed%'") == [(1,)]


def test_query_level_isolation(sample):
    conn = db.connect()
    db.reindex(conn, sample)
    alpha = db.query(conn, "zebra", levels=["alpha"], past=False, sensitive=False, tag=None, category=None, limit=50)
    assert alpha == []
    selfhits = db.query(conn, "zebra", levels=["self"], past=False, sensitive=False, tag=None, category=None, limit=50)
    assert len(selfhits) == 1 and selfhits[0]["level"] == "self"


def test_query_text_hits_have_expected_fields(sample):
    conn = db.connect()
    db.reindex(conn, sample)
    [hit] = db.query(conn, "Head of Operations", levels=["alpha"], past=False, sensitive=False, tag=None, category=None, limit=50)
    assert hit["file"].endswith("memory.md")
    assert (hit["category"], hit["state"], hit["src"], hit["date"]) == ("fact", "current", "meeting:K201", "2026-11-30")
    assert hit["tags"] == ["people"] and hit["links"] == ["Person X"] and hit["line_no"] == 13


def test_query_tag_and_category_filters(sample):
    conn = db.connect()
    db.reindex(conn, sample)
    by_tag = db.query(conn, "", levels=["alpha"], past=False, sensitive=False, tag="budget", category=None, limit=50)
    assert len(by_tag) == 1
    by_cat = db.query(conn, "", levels=["alpha"], past=False, sensitive=False, tag=None, category="decision", limit=50)
    assert len(by_cat) == 2


def test_query_sensitive_and_past_flags(sample):
    conn = db.connect()
    db.reindex(conn, sample)
    args = dict(levels=["alpha"], tag=None, category=None, limit=50)
    assert db.query(conn, "pricing", past=False, sensitive=False, **args) == []
    assert len(db.query(conn, "pricing", past=False, sensitive=True, **args)) == 1
    past = db.query(conn, "Four sessions planned", past=True, sensitive=False, **args)
    assert [h["state"] for h in past] == ["past"]
    assert db.query(conn, "Four sessions planned", past=False, sensitive=False, **args) == []


def test_query_handles_special_characters(sample):
    conn = db.connect()
    db.reindex(conn, sample)
    assert db.query(conn, 'sponsor" OR (', levels=["alpha"], past=False, sensitive=False, tag=None, category=None, limit=5) == []


def test_recheck_false_after_hand_edit(sample):
    conn = db.connect()
    db.reindex(conn, sample)
    [hit] = db.query(conn, "Head of Operations", levels=["alpha"], past=False, sensitive=False, tag=None, category=None, limit=5)
    assert db.recheck(hit, sample) is True
    p = sample / "workspaces" / "alpha" / "memory.md"
    p.write_text(p.read_text(encoding="utf-8").replace("is sponsor", "is NOT sponsor"), encoding="utf-8")
    assert db.recheck(hit, sample) is False


def test_delete_db_rebuilds_same_results(sample):
    conn = db.connect()
    db.reindex(conn, sample)
    args = dict(levels=["alpha"], past=True, sensitive=True, tag=None, category=None, limit=100)
    before = [h["raw"] for h in db.query(conn, "", **args)]
    conn.close()
    (config.local_dir() / "atlas.db").unlink()
    conn = db.connect()
    db.reindex(conn, sample)
    assert [h["raw"] for h in db.query(conn, "", **args)] == before
