import json
import pytest
import sqlite3

from atlas_cli import cli, memory
from atlas_cli import config, files, index
from atlas_cli.config import AtlasError


# ======================================================================
# from test_db.py
# ======================================================================

TABLES = {"workspaces", "files", "lines", "tags", "links", "text_fts", "hits"}


def q(conn, sql, *args):
    return [tuple(r) for r in conn.execute(sql, args).fetchall()]


def test_connect_creates_all_tables_and_fts5():
    conn = index.connect()
    names = {r[0] for r in conn.execute("select name from sqlite_master")}
    assert TABLES <= names
    assert (config.local_dir() / "atlas.db").exists()


def test_reindex_indexes_lines_tags_links(sample):
    conn = index.connect()
    index.reindex(conn, sample)
    assert q(conn, "select count(*) from lines where workspace='alpha' and file like '%memory.md'"
             " and coalesce(category, '') != 'heading'")[0][0] == 9
    assert ("budget",) in q(conn, "select tag from tags")
    assert q(conn, "select count(*) from links where target_name='Initiative one'")[0][0] >= 3
    assert q(conn, "select type from workspaces where name='alpha'") == [("personal",)]


def test_reindex_only_changed_files(sample):
    conn = index.connect()
    first = index.reindex(conn, sample)
    assert first["files"] > 0
    assert index.reindex(conn, sample)["files"] == 0
    files.append_line(sample / "workspaces" / "alpha" / "memory.md", "- [fact] new line")
    assert index.reindex(conn, sample)["files"] == 1


def test_reindex_removes_deleted_file_rows(sample):
    conn = index.connect()
    index.reindex(conn, sample)
    (sample / "workspaces" / "alpha" / "Initiatives" / "initiative-one" / "brief.md").unlink()
    res = index.reindex(conn, sample)
    assert res["removed"] == 1
    assert q(conn, "select count(*) from files where path like '%brief.md'")[0][0] == 0
    assert q(conn, "select count(*) from lines where file like '%brief.md'")[0][0] == 0


def test_front_matter_tags_have_null_line_id(sample):
    conn = index.connect()
    index.reindex(conn, sample)
    assert q(conn, "select count(*) from tags where tag='training' and line_id is null")[0][0] == 1


def test_relations_section_becomes_typed_links(sample):
    conn = index.connect()
    index.reindex(conn, sample)
    rows = q(conn, "select relation, target_name, target_file is null from links where from_file like '%memory.md' and relation='has_initiative' order by target_name")
    assert rows == [("has_initiative", "Initiative one", 0), ("has_initiative", "Initiative two", 1)]


def test_link_without_page_has_null_target_file(sample):
    conn = index.connect()
    index.reindex(conn, sample)
    rows = q(conn, "select distinct target_file from links where target_name='Person X'")
    assert rows == [(None,)]


def test_alias_resolves_link(sample):
    files.append_line(sample / "workspaces" / "alpha" / "memory.md", "- [fact] see [[init-one]]")
    conn = index.connect()
    index.reindex(conn, sample)
    rows = q(conn, "select target_file from links where target_name='init-one'")
    assert rows and rows[0][0].endswith("brief.md")


def test_archive_lines_are_past(sample):
    conn = index.connect()
    index.reindex(conn, sample)
    assert q(conn, "select distinct state from lines where file like '%history.md'") == [("past",)]
    assert q(conn, "select archived from files where path like '%history.md'") == [(1,)]


def test_sensitive_line_not_in_fts(sample):
    conn = index.connect()
    index.reindex(conn, sample)
    assert q(conn, "select count(*) from text_fts where text_fts match 'pricing'")[0][0] == 0
    assert q(conn, "select sensitive from lines where text like 'Pricing agreed%'") == [(1,)]


def test_query_level_isolation(sample):
    conn = index.connect()
    index.reindex(conn, sample)
    alpha = index.query(conn, "zebra", levels=["alpha"], past=False, sensitive=False, tag=None, category=None, limit=50)
    assert alpha == []
    selfhits = index.query(conn, "zebra", levels=["self"], past=False, sensitive=False, tag=None, category=None, limit=50)
    assert len(selfhits) == 1 and selfhits[0]["level"] == "self"


def test_query_text_hits_have_expected_fields(sample):
    conn = index.connect()
    index.reindex(conn, sample)
    [hit] = index.query(conn, "Head of Operations", levels=["alpha"], past=False, sensitive=False, tag=None, category=None, limit=50)
    assert hit["file"].endswith("memory.md")
    assert (hit["category"], hit["state"], hit["src"], hit["date"]) == ("fact", "current", "meeting:K201", "2026-11-30")
    assert hit["tags"] == ["people"] and hit["links"] == ["Person X"] and hit["line_no"] == 13


def test_query_tag_and_category_filters(sample):
    conn = index.connect()
    index.reindex(conn, sample)
    by_tag = index.query(conn, "", levels=["alpha"], past=False, sensitive=False, tag="budget", category=None, limit=50)
    assert len(by_tag) == 1
    by_cat = index.query(conn, "", levels=["alpha"], past=False, sensitive=False, tag=None, category="decision", limit=50)
    assert len(by_cat) == 2


def test_query_sensitive_and_past_flags(sample):
    conn = index.connect()
    index.reindex(conn, sample)
    args = dict(levels=["alpha"], tag=None, category=None, limit=50)
    assert index.query(conn, "pricing", past=False, sensitive=False, **args) == []
    assert len(index.query(conn, "pricing", past=False, sensitive=True, **args)) == 1
    past = index.query(conn, "Four sessions planned", past=True, sensitive=False, **args)
    assert [h["state"] for h in past] == ["past"]
    assert index.query(conn, "Four sessions planned", past=False, sensitive=False, **args) == []


def test_query_handles_special_characters(sample):
    conn = index.connect()
    index.reindex(conn, sample)
    assert index.query(conn, 'sponsor" OR (', levels=["alpha"], past=False, sensitive=False, tag=None, category=None, limit=5) == []


def test_recheck_false_after_hand_edit(sample):
    conn = index.connect()
    index.reindex(conn, sample)
    [hit] = index.query(conn, "Head of Operations", levels=["alpha"], past=False, sensitive=False, tag=None, category=None, limit=5)
    assert index.recheck(hit, sample) is True
    p = sample / "workspaces" / "alpha" / "memory.md"
    p.write_text(p.read_text(encoding="utf-8").replace("is sponsor", "is NOT sponsor"), encoding="utf-8")
    assert index.recheck(hit, sample) is False


def test_delete_db_rebuilds_same_results(sample):
    conn = index.connect()
    index.reindex(conn, sample)
    args = dict(levels=["alpha"], past=True, sensitive=True, tag=None, category=None, limit=100)
    before = [h["raw"] for h in index.query(conn, "", **args)]
    conn.close()
    (config.local_dir() / "atlas.db").unlink()
    conn = index.connect()
    index.reindex(conn, sample)
    assert [h["raw"] for h in index.query(conn, "", **args)] == before


# ======================================================================
# from test_graph.py
# ======================================================================

@pytest.fixture
def team(sample, tmp_path):
    shared = tmp_path / "shared drive"
    memory.create("team-one", type="team", path=shared, members=["member-a"])
    (shared / "memory.md").write_text(
        "# Team\n\n- [decision] Team rollout approved. #budget [[Initiative one]]\n", encoding="utf-8")
    return shared


# ---------------------------------------------------------------- tags

def test_tags_counts_and_order(sample):
    res = memory.tags(ws="alpha")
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
    team_tags = {t["tag"] for t in memory.tags(ws="team-one")["tags"]}
    assert "budget" in team_tags and "people" not in team_tags and "style" not in team_tags
    self_tags = {t["tag"] for t in memory.tags()["tags"]}
    assert {"people", "style", "training"} <= self_tags


# ---------------------------------------------------------------- backlinks

def test_backlinks_person_x_has_no_page(sample):
    assert not list(sample.rglob("Person X.md"))
    res = memory.backlinks("Person X", ws="alpha")
    assert res["ok"]
    got = {(h["rel"].split("/")[-1], h["relation"]) for h in res["hits"]}
    assert ("memory.md", "relates_to") in got
    assert ("brief.md", "sponsored_by") in got
    assert ("brief.md", "relates_to") in got  # the [next] line
    assert any("[next]" in h["raw"] for h in res["hits"])
    assert all(h["state"] == "current" for h in res["hits"])


def test_backlinks_alias_and_title_equal(sample):
    a = memory.backlinks("init-one", ws="alpha")["hits"]
    b = memory.backlinks("Initiative one", ws="alpha")["hits"]
    c = memory.backlinks("INITIATIVE ONE", ws="alpha")["hits"]
    d = memory.backlinks("INIT-ONE", ws="alpha")["hits"]
    key = lambda hits: [(h["file"], h["line_no"]) for h in hits]
    assert a and key(a) == key(b) == key(c) == key(d)


def test_backlinks_past_flag_includes_history(sample):
    now = memory.backlinks("Initiative one", ws="alpha")["hits"]
    assert not any(h["state"] == "past" for h in now)
    both = memory.backlinks("Initiative one", ws="alpha", past=True)["hits"]
    past = [h for h in both if h["state"] == "past"]
    assert len(past) == 2 and all("history.md" in h["file"] for h in past)
    states = [h["state"] for h in both]
    assert states == sorted(states, key=lambda s: s == "past")  # current first


def test_backlinks_hides_sensitive_unless_flag(sample):
    p = sample / "workspaces" / "alpha" / "memory.md"
    p.write_text(p.read_text(encoding="utf-8") + "- [fact] Secret deal with [[Person Y]] [sensitive]\n",
                 encoding="utf-8")
    assert memory.backlinks("Person Y", ws="alpha")["hits"] == []
    hits = memory.backlinks("Person Y", ws="alpha", sensitive=True)["hits"]
    assert len(hits) == 1


def test_backlinks_unknown_name_is_empty_ok(sample):
    res = memory.backlinks("Nobody", ws="alpha")
    assert res["ok"] and res["hits"] == []
    assert res["message"] == "Nothing links to Nobody."


def test_backlinks_respects_visibility(sample, team):
    assert memory.backlinks("Person X", ws="team-one")["hits"] == []
    team_hits = memory.backlinks("Initiative one", ws="team-one")["hits"]
    assert team_hits and all("memory.md" in h["file"] and h["level"] == "team:team-one" for h in team_hits)
    memory.create("beta")
    assert memory.backlinks("Initiative one", ws="beta")["hits"] == []
    assert memory.backlinks("Person X", ws="beta")["hits"] == []


def test_backlinks_self_sees_all_levels(sample, team):
    levels = {h["level"] for h in memory.backlinks("Initiative one")["hits"]}
    assert {"alpha", "team:team-one"} <= levels


def test_cli_tags_and_backlinks_json(sample, capsys):
    assert cli.main(["search", "--tags", "--ws", "alpha", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] and any(t["tag"] == "budget" for t in out["tags"])
    assert cli.main(["search", "--backlinks", "Person X", "--ws", "alpha", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["name"] == "Person X" and len(out["hits"]) == 3
    assert cli.main(["search", "--backlinks", "Person X", "--ws", "alpha"]) == 0
    assert "brief.md" in capsys.readouterr().out


# ---------------------------------------------------------------- related

def _write(sample, rel, text):
    p = sample / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def _dist(res):
    return {t["name"]: t["distance"] for t in res["things"]}


def test_related_depth_1_returns_direct_links(sample):
    res = memory.related("Initiative one", depth=1, ws="alpha")
    d = _dist(res)
    assert d["Initiative one"] == 0
    assert d["Person X"] == d["Initiative two"] == d["session-prep"] == 1
    assert res["depth"] == 1 and res["lines"]
    assert all(t["distance"] <= 1 for t in res["things"])


def test_related_depth_2_reaches_second_hop(sample):
    _write(sample, "workspaces/alpha/People/person-x.md",
           "---\ntitle: Person X\ntype: person\n---\n- [fact] Role is [[Head of Operations]].\n")
    assert "Head of Operations" not in _dist(memory.related("Initiative one", depth=1, ws="alpha"))
    res = memory.related("Initiative one", depth=2, ws="alpha")
    assert _dist(res)["Head of Operations"] == 2
    assert any(l["to_thing"] == "Head of Operations" for l in res["lines"])


def test_related_cycle_terminates(sample):
    _write(sample, "workspaces/alpha/a.md", "---\ntitle: Aaa\n---\n- links [[Bbb]]\n")
    _write(sample, "workspaces/alpha/b.md", "---\ntitle: Bbb\n---\n- links [[Aaa]]\n")
    res = memory.related("Aaa", depth=5, ws="alpha")
    assert _dist(res) == {"Aaa": 0, "Bbb": 1}


def test_related_relation_filter(sample):
    res = memory.related("Initiative one", depth=1, relation="depends_on", ws="alpha")
    assert set(_dist(res)) == {"Initiative one", "Initiative two"}
    assert {l["relation"] for l in res["lines"]} == {"depends_on"}


def test_related_alias_start(sample):
    a = memory.related("init-one", depth=1, ws="alpha")
    b = memory.related("INITIATIVE ONE", depth=1, ws="alpha")
    assert _dist(a) == _dist(b) and a["things"][0] == {"name": "Initiative one", "distance": 0}


def test_related_unknown_name_empty_ok(sample):
    res = memory.related("Nobody", ws="alpha")
    assert res["ok"] and res["things"] == [] and res["lines"] == []


def test_related_bad_depth(sample):
    for bad in (0, 6, -1):
        with pytest.raises(AtlasError) as e:
            memory.related("Initiative one", depth=bad, ws="alpha")
        assert e.value.code == "bad_depth"


def test_related_respects_visibility_and_sensitive_and_past(sample, team):
    assert memory.related("Person X", ws="team-one")["things"] == []
    p = sample / "workspaces" / "alpha" / "memory.md"
    p.write_text(p.read_text(encoding="utf-8") + "- [fact] Deal with [[Person Y]] [sensitive]\n"
                 "", encoding="utf-8")
    assert "Person Y" not in _dist(memory.related("Alpha", depth=1, ws="alpha"))
    assert "Person Y" in _dist(memory.related("Alpha", depth=1, ws="alpha", sensitive=True))
    assert not any(l["state"] == "past" for l in memory.related("Initiative one", ws="alpha")["lines"])
    assert any(l["state"] == "past" for l in memory.related("Initiative one", ws="alpha", past=True)["lines"])
    # team sees only itself: no alpha line leaks through the shared name
    for l in memory.related("Initiative one", ws="team-one", depth=3)["lines"]:
        assert l["level"] == "team:team-one"


def test_cli_related_json(sample, capsys):
    assert cli.main(["search", "--related", "Initiative one", "--depth", "1", "--ws", "alpha", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] and out["depth"] == 1 and out["things"][0]["distance"] == 0
    assert cli.main(["search", "--related", "Initiative one", "--depth", "9", "--json"]) == 1
    assert json.loads(capsys.readouterr().out)["error"] == "bad_depth"


def test_plain_markdown_without_front_matter_tags_or_links_is_searchable(root):
    from atlas_cli import memory
    memory.setup(root, ["alpha"])
    d = root / "workspaces" / "alpha" / "Resources"
    d.mkdir()
    (d / "meeting notes.md").write_text("# Quarterly offsite\n\nWe agreed the venue is Lisbon.\n\n"
                                        "Some more prose about catering.\n", encoding="utf-8")
    assert memory.search("Lisbon", ws="alpha")["hits"]
    assert memory.search("catering", ws="alpha")["hits"]
    assert memory.search("offsite", ws="alpha")["hits"]   # headings count too


def test_tag_filter_finds_lines_of_files_tagged_in_front_matter(root):
    from atlas_cli import memory
    memory.setup(root, ["alpha"])
    d = root / "workspaces" / "alpha"
    (d / "Clippings").mkdir()
    (d / "Clippings" / "price.md").write_text(
        '---\ntitle: How to price\ntags:\n  - "clippings"\n---\nQuoted text on elasticity.\n', encoding="utf-8")
    (d / "Clippings" / "one.md").write_text(
        "---\ntitle: One\ntags: daily\n---\nMet vendor about renewal.\n", encoding="utf-8")
    hits = memory.search("", ws="alpha", tag="clippings")["hits"]
    assert any("elasticity" in h["text"] for h in hits)
    assert any("renewal" in h["text"] for h in memory.search("", ws="alpha", tag="daily")["hits"])
    assert not memory.search("", ws="alpha", tag="d")["hits"]   # a single tag is not split into letters


# ---------------------------------------------------------------- memory lines: order, dates, frequency

def _alpha_lines(sample, *rows):
    p = sample / "workspaces" / "alpha" / "memory.md"
    with open(p, "a", encoding="utf-8") as f:
        f.write("".join(r + "\n" for r in rows))


def test_old_schema_db_is_rebuilt(sample):
    db = config.local_dir() / "atlas.db"
    db.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db)
    conn.executescript("CREATE TABLE lines (id INTEGER PRIMARY KEY, file TEXT, workspace TEXT, category TEXT, text TEXT,"
                       " date TEXT, src TEXT, state TEXT, sensitive INTEGER, line_no INTEGER, raw TEXT);"
                       "CREATE TABLE files (path TEXT PRIMARY KEY, workspace TEXT, title TEXT, type TEXT, aliases TEXT,"
                       " modified INTEGER, size INTEGER, hash TEXT, archived INTEGER, sensitive INTEGER);")
    conn.close()
    hits = memory.search("sponsor", ws="alpha")["hits"]
    assert hits and hits[0]["frequency"] == 1


def test_search_newest_first_undated_last(sample):
    _alpha_lines(sample, "- [fact] Zorblat one. (src: user, 2026-10-01)", "- [fact] Zorblat two.",
                 "- [fact] Zorblat three. (src: user, 2026-12-01)")
    texts = [h["text"] for h in memory.search("zorblat", ws="alpha")["hits"]]
    assert texts == ["Zorblat three.", "Zorblat one.", "Zorblat two."]


def test_search_limit_applies_after_sorting(sample):
    _alpha_lines(sample, "- [fact] Zorblat old. (src: user, 2026-01-01)", "- [fact] Zorblat new. (src: user, 2026-12-01)")
    assert [h["text"] for h in memory.search("zorblat", ws="alpha", limit=1)["hits"]] == ["Zorblat new."]


def test_search_since_before_leave_out_undated(sample):
    _alpha_lines(sample, "- [fact] Zorblat one. (src: user, 2026-10-01)", "- [fact] Zorblat two.",
                 "- [fact] Zorblat three. (src: user, 2026-12-01)")
    assert [h["text"] for h in memory.search("zorblat", ws="alpha", since="2026-11-01")["hits"]] == ["Zorblat three."]
    assert [h["text"] for h in memory.search("zorblat", ws="alpha", before="2026-11-01")["hits"]] == ["Zorblat one."]
    assert [h["text"] for h in memory.search("zorblat", ws="alpha", since="2026-12-01")["hits"]] == ["Zorblat three."]
    assert memory.search("zorblat", ws="alpha", before="2026-10-01")["hits"] == []


def test_category_ignores_case(sample):
    assert memory.search("", ws="alpha", category="DECISION")["hits"]


def test_hits_have_frequency_since_strength(sample):
    _alpha_lines(sample, "- [fact] Zorblat x. (src: user, 2026-12-01) (frequency 3, since 2026-10-01)")
    h = memory.search("zorblat", ws="alpha")["hits"][0]
    assert (h["frequency"], h["since"], h["strength"], h["date"]) == (3, "2026-10-01", "strong", "2026-12-01")


def test_two_part_source_date_is_indexed(sample):
    _alpha_lines(sample, "- [preference] Zorblat style (src: user, claude-code, 2026-12-23)")
    h = memory.search("zorblat", ws="alpha")["hits"][0]
    assert (h["src"], h["date"]) == ("user", "2026-12-23")


def test_file_description_is_indexed(sample):
    p = sample / "workspaces" / "alpha" / "Standards" / "coding.md"
    p.parent.mkdir(parents=True)
    p.write_text("---\ntitle: Coding standards\ntype: reference\ndescription: Read before writing code.\n---\n# Coding\n",
                 encoding="utf-8")
    memory.search("coding", ws="alpha")
    conn = index.connect()
    try:
        row = conn.execute("select description from files where path=?", (str(p),)).fetchone()
    finally:
        conn.close()
    assert row["description"] == "Read before writing code."


def test_cli_search_since_and_before(sample, capsys):
    _alpha_lines(sample, "- [fact] Zorblat one. (src: user, 2026-10-01)", "- [fact] Zorblat three. (src: user, 2026-12-01)")
    assert cli.main(["search", "zorblat", "--ws", "alpha", "--since", "2026-11-01", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert [h["text"] for h in out["hits"]] == ["Zorblat three."]
    assert cli.main(["search", "zorblat", "--before", "bad", "--json"]) != 0
