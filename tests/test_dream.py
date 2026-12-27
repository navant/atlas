"""Dreaming: steps 1 to 6 and 8, plus undo."""
import json
import os
import time

import pytest

from atlas_cli import config, dream, files
from atlas_cli.config import AtlasError


@pytest.fixture
def alpha(sample):
    return sample / "workspaces" / "alpha"


def read(p):
    return p.read_text(encoding="utf-8")


def history(alpha):
    return read(alpha / "Archive" / "history.md")


def scope_all(alpha):
    """Let the dream change every note, not only Atlas's memory files."""
    root = alpha.parents[1]
    data = config.read_atlas(root)
    data["dream_scope"] = "all"
    config.write_atlas(root, data)


# ---------------------------------------------------------------- lock

def test_run_releases_lock_and_writes_log(alpha, sample):
    res = dream.dream()
    assert res["ok"]
    assert not (alpha / ".atlas" / "lock").exists()
    assert not (sample / "self" / ".atlas" / "lock").exists()
    assert "dream-2026-12-22.log" in res["log"]
    assert "done" in open(res["log"], encoding="utf-8").read()


def test_fresh_lock_skips_workspace(alpha):
    (alpha / ".atlas").mkdir(exist_ok=True)
    (alpha / ".atlas" / "lock").write_text(json.dumps({"machine": "other", "pid": 1, "time": time.time()}))
    res = dream.dream(ws="alpha")
    assert res["units"]["alpha"]["status"] == "skipped"
    assert (alpha / ".atlas" / "lock").exists()


def test_dead_lock_is_taken_over(alpha):
    (alpha / ".atlas").mkdir(exist_ok=True)
    (alpha / ".atlas" / "lock").write_text(json.dumps({"machine": "other", "pid": 1, "time": time.time() - 4 * 3600}))
    res = dream.dream(ws="alpha")
    assert res["units"]["alpha"]["status"] == "done"
    assert not (alpha / ".atlas" / "lock").exists()


def test_team_dream_runner_other_member_skips(sample, tmp_path):
    from atlas_cli import memory
    team = tmp_path / "shared"
    memory.create("team-one", "team", None, team, ["ann"])
    cfg = json.loads(read(team / "workspace.json"))
    cfg["dream_runner"] = "someone-else"
    (team / "workspace.json").write_text(json.dumps(cfg))
    res = dream.dream(ws="team-one")
    assert res["units"]["team-one"]["status"] == "skipped"


# ---------------------------------------------------------------- scan step

def test_scan_runs_inside_dream_and_reports_without_changing(alpha):
    key = "AKIA" + "ABCDEFGHIJKLMNOP"
    with open(alpha / "memory.md", "a", encoding="utf-8") as f:
        f.write(f"- [fact] cloud key {key}\n")
    res = dream.dream(ws="alpha")
    assert res["units"]["alpha"]["counts"]["secrets"] == 1
    assert key not in res["message"]
    assert key in read(alpha / "memory.md")


# ---------------------------------------------------------------- clean

def test_dream_merge_undo_restores_exactly(alpha):
    mem = alpha / "memory.md"
    one = "- [fact] Duplicate fact here. (src: mail:M1, 2026-12-01)"
    two = "- [fact] Duplicate fact here. (src: mail:M2, 2026-12-02)"
    with open(mem, "a", encoding="utf-8") as f:
        f.write(one + "\n" + two + "\n")
    res = dream.dream(ws="alpha")
    assert res["units"]["alpha"]["counts"]["duplicates"] == 1
    assert read(mem).count("Duplicate fact here.") == 1
    assert "- [fact] Duplicate fact here. (src: mail:M2, 2026-12-02) (frequency 2, since 2026-12-01)" in read(mem)
    assert "dream clean: merged into memory.md" in history(alpha) and "dream clean: changed to" in history(alpha)
    dream.undo("2026-12-22", ws="alpha")
    lines = read(mem).split("\n")
    assert one in lines and two in lines and "frequency" not in read(mem)
    assert "dream clean" not in history(alpha)


def _year(alpha, *rows):
    p = alpha / "Topic" / "notes-2026.md"
    p.parent.mkdir(exist_ok=True)
    p.write_text("---\ntitle: Topic 2026\ntype: subject\n---\n# Topic 2026\n\n" + "".join(r + "\n" for r in rows),
                 encoding="utf-8")
    return p


def _append(alpha, *rows):
    with open(alpha / "memory.md", "a", encoding="utf-8") as f:
        f.write("".join(r + "\n" for r in rows))


def test_dream_merges_safe_repeats_across_memory_and_year_files(alpha):
    year = _year(alpha, "- [fact] Zeta runs nightly. [[Topic]] (src: user, 2026-03-01)")
    _append(alpha, "- [fact] zeta runs nightly [[Topic]] (src: user, 2026-12-01)")
    dream.dream(ws="alpha")
    assert "Zeta runs nightly" not in read(year)
    assert "- [fact] zeta runs nightly [[Topic]] (src: user, 2026-12-01) (frequency 2, since 2026-03-01)" in read(alpha / "memory.md")
    assert "Topic/notes-2026.md | [fact] Zeta runs nightly." in history(alpha)


def test_dream_merge_keeps_newer_date_and_count(alpha):
    _append(alpha, "- [fact] Alpha beta gamma. (src: user, 2026-11-01)", "- [fact] alpha beta gamma (src: user, 2026-12-10)")
    dream.dream(ws="alpha")
    text = read(alpha / "memory.md")
    assert text.lower().count("alpha beta gamma") == 1
    assert "- [fact] alpha beta gamma (src: user, 2026-12-10) (frequency 2, since 2026-11-01)" in text


def test_dream_never_merges_similar_lines(alpha):
    a = "- [decision] Review set for 14 Jan. #schedule [[Initiative one]] (src: user, 2026-12-01)"
    b = "- [decision] Review set for 21 Jan. #schedule [[Initiative one]] (src: user, 2026-12-10)"
    _append(alpha, a, b)
    res = dream.dream(ws="alpha")
    text = read(alpha / "memory.md")
    assert "Review set for 14 Jan." in text and "Review set for 21 Jan." in text  # links may be rewritten for Obsidian
    pairs = res["units"]["alpha"]["review"]["similar_pairs"]
    assert any("set for 14 Jan" in p["a"]["raw"] + p["b"]["raw"] and "set for 21 Jan" in p["a"]["raw"] + p["b"]["raw"] for p in pairs)


def test_dream_review_lists_undated_and_stale(alpha):
    _append(alpha, "- [status] Old status here. (src: user, 2026-11-01)", "- [decision] Old decision here. (src: user, 2025-11-01)",
            "- [fact] Fact with no date.", "- [fact] Older fact. (src: user, 2026-08-01)", "- [fact] Newer fact. (src: user, 2026-11-01)")
    rev = dream.dream(ws="alpha")["units"]["alpha"]["review"]
    stale = {x["raw"] for x in rev["stale"]}
    assert "- [status] Old status here. (src: user, 2026-11-01)" in stale
    assert "- [fact] Older fact. (src: user, 2026-08-01)" in stale
    assert not any("Old decision" in x or "Newer fact" in x for x in stale)
    assert any(x["raw"] == "- [fact] Fact with no date." for x in rev["undated"])
    assert all("line_no" in x and "file" in x for x in rev["undated"])


def test_dream_review_skips_reviewed_pairs(alpha):
    from atlas_cli import memory
    a = "- [decision] Review set for 14 Jan. #schedule [[Initiative one]] (src: user, 2026-12-01)"
    b = "- [decision] Review set for 21 Jan. #schedule [[Initiative one]] (src: user, 2026-12-10)"
    _append(alpha, a, b)
    memory.settle("memory.md", a, b, how="both", ws="alpha")
    for _ in range(2):  # the second run sees the links dreaming rewrote
        pairs = dream.dream(ws="alpha")["units"]["alpha"]["review"]["similar_pairs"]
        assert not any("set for 14 Jan" in p["a"]["raw"] + p["b"]["raw"] and "set for 21 Jan" in p["a"]["raw"] + p["b"]["raw"] for p in pairs)


def test_conflict_copy_merged_and_moved(alpha):
    (alpha / "memory (1).md").write_text("# copy\n\n- [fact] Only in the copy. (src: mail:M7, 2026-12-10)\n", encoding="utf-8")
    dream.dream(ws="alpha")
    assert "Only in the copy." in read(alpha / "memory.md")
    assert not (alpha / "memory (1).md").exists()
    assert list((alpha / "Archive" / "conflicts").iterdir())


# ---------------------------------------------------------------- links and tags

def test_front_matter_added(alpha):
    scope_all(alpha)
    (alpha / "notes.md").write_text("- [fact] A loose note.\n", encoding="utf-8")
    dream.dream(ws="alpha")
    text = read(alpha / "notes.md")
    assert text.startswith("---\ntitle: notes\n")
    assert "aliases: []" in text


def test_plain_mentions_are_never_turned_into_links(alpha):
    # links are written with the line; guessing them from page titles links ordinary words
    scope_all(alpha)
    (alpha / "talk.md").write_text(
        "---\ntitle: talk\ntype: note\ntags: []\naliases: []\n---\n- [fact] Talked about initiative one today.\n",
        encoding="utf-8")
    dream.dream(ws="alpha")
    assert "- [fact] Talked about initiative one today." in read(alpha / "talk.md")


def test_archive_copies_are_not_link_targets(alpha):
    _page(alpha, "Projects/plan.md", "plan")
    _page(alpha, "Archive/versions/plan-2026-12-01.md", "plan")   # an old version keeps the title
    mem = alpha / "memory.md"
    mem.write_text(read(mem).replace("## Decisions\n", "## Decisions\n- [decision] Keep the [[plan]]. "
                                     "(src: mail:M7, 2026-12-20)\n"), encoding="utf-8")
    dream.dream(ws="alpha")
    assert "Keep the [[plan]]." in read(mem)


def _page(base, rel, title, body="", aliases="[]"):
    p = base / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(f"---\ntitle: {title}\ntype: note\ntags: []\naliases: {aliases}\n---\n{body}", encoding="utf-8")
    return p


def test_title_links_are_pointed_at_the_file_name_for_obsidian(alpha):
    scope_all(alpha)
    _page(alpha, "Projects/web-relaunch.md", "WebRelaunch", aliases="[Fusion]")
    talk = _page(alpha, "talk.md", "talk", "- [fact] Kickoff for [[WebRelaunch]] and [[Fusion#Scope|the scope]].\n"
                                           "- [fact] Plain [[Initiative two]] stays.\n")
    res = dream.dream(ws="alpha")
    text = read(talk)
    assert "[[web-relaunch|WebRelaunch]]" in text and "[[web-relaunch#Scope|the scope]]" in text
    assert "[[Initiative two]]" in text
    assert res["units"]["alpha"]["counts"]["links_fixed_for_obsidian"] >= 1


def test_file_name_links_resolve_in_atlas(alpha):
    from atlas_cli import memory
    _page(alpha, "Projects/web-relaunch.md", "WebRelaunch")
    _page(alpha, "talk.md", "talk", "- [fact] Kickoff for [[web-relaunch|WebRelaunch]].\n")
    hits = memory.backlinks("WebRelaunch", ws="alpha")["hits"]
    assert any("talk.md" in h["file"] for h in hits)


def test_link_to_a_file_name_that_repeats_falls_back_to_the_title(alpha):
    scope_all(alpha)
    _page(alpha, "Projects/a/plan.md", "Alpha plan")
    talk = _page(alpha, "talk.md", "talk", "- [fact] See [[plan|Alpha plan]].\n")
    _page(alpha, "Projects/b/plan.md", "Beta plan")      # plan.md is no longer unique
    dream.dream(ws="alpha")
    assert "[[Alpha plan]]" in read(talk)


def test_by_default_only_memory_files_change(alpha):
    _page(alpha, "Projects/web-relaunch.md", "WebRelaunch")
    note = alpha / "Notes" / "weekly.md"
    note.parent.mkdir()
    body = "## Monday\n- Goal:\n- [ ] \n## Tuesday\n- Goal:\n- [ ] \n- WebRelaunch review.\n"
    note.write_text(body, encoding="utf-8")
    copy = alpha / "Notes" / "weekly (1).md"
    copy.write_text("- Only in the copy.\n", encoding="utf-8")
    mem = alpha / "memory.md"
    mem.write_text(read(mem).replace("## Decisions\n", "## Decisions\n- [decision] Ship [[WebRelaunch]] in May. "
                                     "(src: mail:M9, 2026-12-20)\n"), encoding="utf-8")
    dream.dream(ws="alpha")
    assert read(note) == body                       # no front matter, no dedupe, no links
    assert copy.exists()                            # a user note's copy is the user's to merge
    assert "Ship [[web-relaunch|WebRelaunch]] in May." in read(mem)


def test_memory_file_conflict_copy_is_still_merged(alpha):
    (alpha / "memory (1).md").write_text("- [fact] Only in the copy. (src: mail:M8, 2026-12-10)\n",
                                         encoding="utf-8")
    dream.dream(ws="alpha")
    assert "Only in the copy." in read(alpha / "memory.md")
    assert not (alpha / "memory (1).md").exists()


def test_obsidian_link_fix_never_touches_sensitive_lines(alpha):
    _page(alpha, "Projects/web-relaunch.md", "WebRelaunch")
    talk = _page(alpha, "talk.md", "talk", "- [fact] Fee for [[WebRelaunch]]. [sensitive]\n")
    dream.dream(ws="alpha")
    assert "- [fact] Fee for [[WebRelaunch]]. [sensitive]" in read(talk)


def test_tag_spellings_merged(alpha):
    with open(alpha / "memory.md", "a", encoding="utf-8") as f:
        f.write("- [fact] One #Budget\n- [fact] Two #budgets\n- [fact] Three #budget\n- [fact] Four #budget\n")
    dream.dream(ws="alpha")
    text = read(alpha / "memory.md")
    assert "#Budget" not in text and "#budgets" not in text
    assert text.count("#budget") >= 5  # the original #budget line in the spec sample plus four


def test_cross_level_link_removed_logged_and_undone(alpha, sample):
    (sample / "self" / "Zebra.md").write_text("---\ntitle: Zebra\n---\n# Zebra\n", encoding="utf-8")
    with open(alpha / "memory.md", "a", encoding="utf-8") as f:
        f.write("- [fact] Ask about [[Zebra]] soon.\n")
    res = dream.dream(ws="alpha")
    assert res["units"]["alpha"]["counts"]["cross_level_links"] == 1
    assert "[[Zebra]]" not in read(alpha / "memory.md")
    assert "Ask about Zebra soon." in read(alpha / "memory.md")
    assert "dream links" in history(alpha)
    dream.undo("2026-12-22", ws="alpha")
    assert "Ask about [[Zebra]] soon." in read(alpha / "memory.md")
    assert "Ask about Zebra soon." not in read(alpha / "memory.md")


def test_link_to_me_stays_for_personal_workspace(alpha):
    dream.dream(ws="alpha")
    assert "[[me]]" in read(alpha / "memory.md")


def test_fixed_files_are_not_link_targets(alpha, sample):
    # alpha's memory.md is titled "Alpha" (the workspace name); CLAUDE.md and AGENTS.md exist too.
    (sample / "self" / "CLAUDE.md").write_text("Rules for Claude.\n", encoding="utf-8")
    brief = _page(sample / "self", "Areas/briefs/Brief one.md", "Brief one",
                  "- [fact] Call with [[Alpha]] about Claude and the agents setup. Memory is fine.\n")
    res = dream.dream(ws="self")
    text = read(brief)
    assert "[[Alpha]]" in text                       # a client link, not a cross-level link
    assert "[[" not in text.replace("[[Alpha]]", "")  # Claude, agents, memory stay plain words
    assert res["units"]["self"]["counts"].get("cross_level_links", 0) == 0


# ---------------------------------------------------------------- overflow

def test_overflow_moves_largest_subject(alpha):
    rows = "".join(f"- [fact] Topic fact number {i}. [[Big topic]]\n" for i in range(40))
    rows += "".join(f"- [fact] Filler {i}. #misc{i}\n" for i in range(130))
    (alpha / "memory.md").write_text("---\ntitle: Alpha\ntype: memory\ntags: []\naliases: []\n---\n" + rows, encoding="utf-8")
    res = dream.dream(ws="alpha")
    assert res["units"]["alpha"]["counts"]["overflow_lines_moved"] == 40
    moved = read(alpha / "Big topic" / "notes.md")
    assert moved.count("Topic fact number") == 40
    mem = read(alpha / "memory.md")
    assert "Topic fact number" not in mem
    assert "- [pointer] Big topic: 40 lines in [[notes|Big topic]] (updated 2026-12-22)" in mem
    assert "dream overflow to Big topic/notes.md" in history(alpha)
    before = read(alpha / "memory.md")
    dream.dream(ws="alpha")
    assert read(alpha / "memory.md") == before  # a second run the same day changes nothing


FM = "---\ntitle: Alpha\ntype: memory\ntags: []\naliases: []\n---\n"


def _fill(alpha, topic_rows, filler=130):
    rows = "".join(r + "\n" for r in topic_rows) + "".join(f"- [fact] Filler {i}. #misc{i}\n" for i in range(filler))
    (alpha / "memory.md").write_text(FM + rows, encoding="utf-8")


def test_overflow_keeps_important_lines(alpha):
    _fill(alpha, [f"- [fact] Topic fact {i}. [[Big topic]] (src: user, 2026-12-{i % 28 + 1:02d})" for i in range(38)]
          + ["- [decision] Key rule. #important [[Big topic]] (src: user, 2026-12-01)"] * 1
          + ["- [decision] Other key. #important [[Big topic]] (src: user, 2026-12-02)"])
    dream.dream(ws="alpha")
    mem = read(alpha / "memory.md")
    assert "Key rule." in mem and "Other key." in mem and "Topic fact 3." not in mem
    assert "- [pointer] Big topic: 38 lines in [[notes|Big topic]], 2026-12-01 to 2026-12-28 (updated 2026-12-22)" in mem


def test_overflow_only_important_left_writes_note(alpha):
    rows = [f"- [fact] Must keep {i}. #important [[Big topic]]" for i in range(160)]
    (alpha / "memory.md").write_text(FM + "".join(r + "\n" for r in rows), encoding="utf-8")
    res = dream.dream(ws="alpha")
    assert res["units"]["alpha"]["counts"]["overflow_lines_moved"] == 0
    assert read(alpha / "memory.md").count("Must keep") == 160
    assert any("important" in n for n in res["units"]["alpha"]["notes"])
    assert not (alpha / "Big topic").exists()


def test_overflow_uses_atlas_notes_when_user_owns_notes(alpha):
    own = alpha / "Big topic" / "notes.md"
    own.parent.mkdir()
    own.write_bytes(b"# My own notes\n\n- my line\n")
    _fill(alpha, [f"- [fact] Topic fact {i}. [[Big topic]]" for i in range(40)])
    dream.dream(ws="alpha")
    assert own.read_bytes() == b"# My own notes\n\n- my line\n"
    assert read(alpha / "Big topic" / "atlas-notes.md").count("Topic fact") == 40


def _subject_file(alpha, name, rows, title="Big topic"):
    p = alpha / "Big topic" / name
    p.parent.mkdir(exist_ok=True)
    p.write_text(f"---\ntitle: {title}\ntype: subject\ntags: []\naliases: []\n---\n# {title}\n\n"
                 + "".join(r + "\n" for r in rows), encoding="utf-8")
    return p


def test_notes_over_limit_split_by_line_year(alpha):
    rows = [f"- [fact] New fact {i}. [[Big topic]] (src: user, 2026-06-{i % 28 + 1:02d})" for i in range(150)]
    rows += [f"- [fact] Old fact {i}. [[Big topic]] (src: user, 2025-03-{i % 28 + 1:02d})" for i in range(10)]
    rows += ["- [fact] No date fact. [[Big topic]]"]
    notes = _subject_file(alpha, "notes.md", rows)
    dream.dream(ws="alpha")
    text = read(notes)
    year = read(alpha / "Big topic" / "notes-2025.md")
    assert "No date fact." in text and "Old fact" not in text and year.count("Old fact") == 10
    assert "title: Big topic 2025" in year and "type: subject" in year and "- part_of [[Big topic]]" in year
    assert sum(1 for x in text.split("\n") if x.startswith("- ")) <= 151
    assert "dream overflow to Big topic/notes-2025.md" in history(alpha)


def test_subject_files_sorted_newest_first(alpha):
    notes = _subject_file(alpha, "notes.md", ["- [fact] B. (src: user, 2026-01-01)", "- [fact] Undated.",
                                              "- [fact] C. (src: user, 2026-12-01)", "- [fact] A. (src: user, 2025-01-01)"])
    dream.dream(ws="alpha")
    bullets = [x for x in read(notes).split("\n") if x.startswith("- ")]
    assert [b.split("]")[1].split(".")[0].strip() for b in bullets] == ["C", "B", "A", "Undated"]


def test_one_pointer_per_subject_updated(alpha):
    _fill(alpha, [f"- [fact] Topic fact {i}. [[Big topic]]" for i in range(40)])
    dream.dream(ws="alpha")
    with open(alpha / "memory.md", "a", encoding="utf-8") as f:
        f.write("".join(f"- [fact] More topic {i}. [[Big topic]]\n" for i in range(40)))
    dream.dream(ws="alpha")
    mem = read(alpha / "memory.md")
    assert mem.count("[pointer] Big topic") == 1
    assert "- [pointer] Big topic: 80 lines in [[notes|Big topic]] (updated 2026-12-22)" in mem  # Obsidian form
    assert "dream pointer: replaced by [pointer] Big topic: 80 lines" in history(alpha)


def test_overflow_skips_sensitive_lines(alpha):
    _fill(alpha, [f"- [fact] Topic fact {i}. [[Big topic]]" for i in range(40)] + ["- [fact] Secret plan. [sensitive] [[Big topic]]"])
    dream.dream(ws="alpha")
    assert "Secret plan." in read(alpha / "memory.md")
    assert "Secret plan." not in read(alpha / "Big topic" / "notes.md")


def test_search_and_similar_find_year_file_lines(alpha):
    from atlas_cli import memory
    _subject_file(alpha, "notes-2025.md", ["- [fact] Quokka export runs weekly. [[Big topic]] (src: user, 2025-04-01)"],
                  title="Big topic 2025")
    assert memory.search("quokka", ws="alpha")["hits"]
    r = memory.add("memory.md", "- [fact] Quokka export runs daily now. [[Big topic]] (src: user, 2026-12-22)", ws="alpha")
    assert any("notes-2025.md" in x["file"] for x in r["similar"])


# ---------------------------------------------------------------- dry run and undo

def test_dry_run_changes_nothing(alpha):
    mem = alpha / "memory.md"
    with open(mem, "a", encoding="utf-8") as f:
        f.write("- [fact] Dup.\n- [fact] Dup.\n")
    before = read(mem)
    res = dream.dream(ws="alpha", dry_run=True)
    assert res["units"]["alpha"]["counts"]["duplicates"] == 1
    assert read(mem) == before
    assert not (alpha / ".atlas" / "lock").exists()
    assert res["log"] is None


def test_undo_bad_date(alpha):
    with pytest.raises(AtlasError) as e:
        dream.undo("yesterday")
    assert e.value.code == "bad_date"


def test_undo_ignores_other_dates_and_user_rows(alpha):
    dream.dream(ws="alpha")
    out = dream.undo("2026-12-22", ws="alpha")
    assert out["restored"] == 0
    assert "Always answer in bullet points." in history(alpha)  # user rows untouched


def test_second_run_is_stable(alpha):
    dream.dream(ws="alpha")
    snap = {p: read(p) for p in alpha.rglob("*.md")}
    dream.dream(ws="alpha")
    assert {p: read(p) for p in alpha.rglob("*.md")} == snap


def test_fresh_setup_needs_no_front_matter_fixes(root):
    from atlas_cli import memory
    memory.setup(root, ["alpha"])
    res = dream.dream(dry_run=True)
    assert all(u["counts"].get("front_matter_added", 0) == 0 for u in res["units"].values()), res["units"]


# ---------------------------------------------------------------- undo: overflow, pointers, settled lines

def _lines(p):
    return sorted(x for x in read(p).split("\n") if x)


def test_undo_reverses_overflow_and_pointer(alpha):
    _fill(alpha, [f"- [fact] Topic fact {i}. [[Big topic]]" for i in range(40)])
    before = _lines(alpha / "memory.md")
    dream.dream(ws="alpha")
    with open(alpha / "memory.md", "a", encoding="utf-8") as f:
        f.write("".join(f"- [fact] More topic {i}. [[Big topic]]\n" for i in range(40)))
    before2 = before + [f"- [fact] More topic {i}. [[notes|Big topic]]" for i in range(40)]
    dream.dream(ws="alpha")
    dream.undo("2026-12-22", ws="alpha")
    after = _lines(alpha / "memory.md")
    assert "[pointer]" not in read(alpha / "memory.md")
    assert sorted(x.replace("[[notes|Big topic]]", "[[Big topic]]") for x in after) == \
        sorted(x.replace("[[notes|Big topic]]", "[[Big topic]]") for x in before2)
    assert "Topic fact" not in read(alpha / "Big topic" / "notes.md")
    assert "dream" not in history(alpha)


def test_undo_by_date_skips_settled_lines(alpha):
    from atlas_cli import memory
    a = "- [decision] Review set for 14 Jan. #schedule (src: user, 2026-12-01)"
    b = "- [decision] Review set for 21 Jan. #schedule (src: user, 2026-12-10)"
    _append(alpha, a, b)
    memory.settle("memory.md", a, b, how="replaced", ws="alpha")
    dream.undo("2026-12-22", ws="alpha")
    assert a not in read(alpha / "memory.md") and "superseded_by user" in history(alpha)


def test_undo_line_reverses_one_settle(alpha):
    from atlas_cli import memory
    a = "- [decision] Review set for 14 Jan. #schedule #important (src: user, 2026-12-01)"
    b = "- [decision] Review set for 21 Jan. #schedule (src: user, 2026-12-10)"
    _append(alpha, a, b)
    memory.settle("memory.md", a, b, how="replaced", ws="alpha")
    out = dream.undo("2026-12-22", ws="alpha", line=a)
    lines = read(alpha / "memory.md").split("\n")
    assert out["restored"] == 1 and a in lines and b in lines
    assert "Review set for 14 Jan" not in history(alpha) and "settle_changed_to" not in history(alpha)


def test_undo_line_refuses_if_survivor_changed(alpha):
    from atlas_cli import memory
    a = "- [decision] Review set for 14 Jan. #schedule #important (src: user, 2026-12-01)"
    b = "- [decision] Review set for 21 Jan. #schedule (src: user, 2026-12-10)"
    _append(alpha, a, b)
    r = memory.settle("memory.md", a, b, how="replaced", ws="alpha")
    mem = alpha / "memory.md"
    mem.write_text(read(mem).replace(r["saved"], r["saved"].replace("21 Jan", "22 Jan")), encoding="utf-8")
    before = read(mem)
    with pytest.raises(AtlasError) as e:
        dream.undo("2026-12-22", ws="alpha", line=a)
    assert e.value.code == "line_not_found" and read(mem) == before


def test_cli_admin_undo_line(alpha, capsys):
    from atlas_cli import cli, memory
    a = "- [decision] Review set for 14 Jan. #schedule (src: user, 2026-12-01)"
    b = "- [decision] Review set for 21 Jan. #schedule (src: user, 2026-12-10)"
    _append(alpha, a, b)
    memory.settle("memory.md", a, b, how="rejected", ws="alpha")
    assert cli.main(["admin", "undo", "2026-12-22", "--line", b, "--ws", "alpha", "--json"]) == 0
    assert b in read(alpha / "memory.md").split("\n")


def test_year_split_never_moves_sensitive_lines(alpha):
    rows = [f"- [fact] New fact {i}. [[Big topic]] (src: user, 2026-06-{i % 28 + 1:02d})" for i in range(150)]
    rows += ["- [fact] Secret pricing deal [sensitive] [[Big topic]] (src: user, 2024-01-05)"]
    notes = _subject_file(alpha, "notes.md", rows)
    dream.dream(ws="alpha")
    assert "Secret pricing deal" in read(notes)
    assert not (alpha / "Big topic" / "notes-2024.md").exists()
    assert "Secret pricing" not in history(alpha)


def test_relation_lines_are_not_memory(alpha):
    for y in ("2023", "2024"):
        p = _subject_file(alpha, f"notes-{y}.md", [f"- [fact] Fact of {y}. [[Big topic]] (src: user, {y}-02-01)"],
                          title=f"Big topic {y}")
        with open(p, "a", encoding="utf-8") as f:
            f.write("\n## Relations\n- part_of [[Big topic]]\n")
    for _ in range(2):
        res = dream.dream(ws="alpha")
    for y in ("2023", "2024"):
        assert "- part_of [[Big topic]]" in read(alpha / "Big topic" / f"notes-{y}.md")
    assert "part_of" not in history(alpha)
    rev = res["units"]["alpha"]["review"]
    assert not any("part_of" in x["raw"] for x in rev["undated"])


def test_dream_review_lists_page_suggestions(alpha):
    rows = "".join(f"- [fact] Item {i} with [[Raj Patel]]. (src: user, 2026-12-{i + 1:02d})\n" for i in range(5))
    (alpha / "memory.md").write_text(read(alpha / "memory.md") + rows, encoding="utf-8")
    res = dream.dream(ws="alpha")
    pages = res["units"]["alpha"]["review"]["pages"]
    assert [x["name"] for x in pages["missing"]] == ["Raj Patel"]
    assert "Raj Patel" not in history(alpha)
