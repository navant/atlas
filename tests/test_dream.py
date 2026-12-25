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

def test_duplicates_removed_archived_and_undone(alpha):
    mem = alpha / "memory.md"
    line = "- [fact] Duplicate fact here. (src: mail:M1, 2026-12-01)"
    with open(mem, "a", encoding="utf-8") as f:
        f.write(line + "\n- [fact] Duplicate fact here. (src: mail:M2, 2026-12-02)\n")
    res = dream.dream(ws="alpha")
    assert res["units"]["alpha"]["counts"]["duplicates"] == 1
    assert read(mem).count("Duplicate fact here.") == 1
    assert "dream clean: duplicate" in history(alpha)
    out = dream.undo("2026-12-22", ws="alpha")
    assert out["restored"] == 1
    assert read(mem).count("Duplicate fact here.") == 2
    assert "dream clean: duplicate" not in history(alpha)


def test_conflict_copy_merged_and_moved(alpha):
    (alpha / "memory (1).md").write_text("# copy\n\n- [fact] Only in the copy. (src: mail:M7, 2026-12-10)\n", encoding="utf-8")
    dream.dream(ws="alpha")
    assert "Only in the copy." in read(alpha / "memory.md")
    assert not (alpha / "memory (1).md").exists()
    assert list((alpha / "Archive" / "conflicts").iterdir())


# ---------------------------------------------------------------- links and tags

def test_front_matter_added(alpha):
    (alpha / "notes.md").write_text("- [fact] A loose note.\n", encoding="utf-8")
    dream.dream(ws="alpha")
    text = read(alpha / "notes.md")
    assert text.startswith("---\ntitle: notes\n")
    assert "aliases: []" in text


def test_plain_mention_becomes_link(alpha):
    (alpha / "talk.md").write_text(
        "---\ntitle: talk\ntype: note\ntags: []\naliases: []\n---\n- [fact] Talked about Initiative one today.\n"
        "- [fact] Plan for this month and everything else.\n",
        encoding="utf-8")
    dream.dream(ws="alpha")
    # the page titled "Initiative one" is brief.md: link by file name so Obsidian resolves it too
    text = read(alpha / "talk.md")
    assert "[[brief|Initiative one]]" in text
    assert "Plan for this month and everything else." in text   # only names as written link


def _page(base, rel, title, body="", aliases="[]"):
    p = base / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(f"---\ntitle: {title}\ntype: note\ntags: []\naliases: {aliases}\n---\n{body}", encoding="utf-8")
    return p


def test_title_links_are_pointed_at_the_file_name_for_obsidian(alpha):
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
    _page(alpha, "Projects/a/plan.md", "Alpha plan")
    talk = _page(alpha, "talk.md", "talk", "- [fact] See [[plan|Alpha plan]].\n")
    _page(alpha, "Projects/b/plan.md", "Beta plan")      # plan.md is no longer unique
    dream.dream(ws="alpha")
    assert "[[Alpha plan]]" in read(talk)


def test_obsidian_link_fix_never_touches_sensitive_lines(alpha):
    _page(alpha, "Projects/web-relaunch.md", "WebRelaunch")
    talk = _page(alpha, "talk.md", "talk", "- [fact] Fee for [[WebRelaunch]]. [sensitive]\n")
    dream.dream(ws="alpha")
    assert "- [fact] Fee for [[WebRelaunch]]. [sensitive]" in read(talk)


# ---------------------------------------------------------------- a full Obsidian vault

def test_template_slots_and_empty_bullets_are_not_duplicates(alpha):
    note = _page(alpha, "Areas/year.md", "year",
                 "### Spiritual\n- **This Year:** \n- \n- [ ] \n### Experience\n- **This Year:** \n- \n- [ ] \n"
                 "- Results Manager\n- Results Manager\n")
    before = read(note)
    res = dream.dream(ws="alpha")
    assert read(note) == before
    assert res["units"]["alpha"]["counts"].get("duplicates", 0) == 0


def test_note_templates_folder_is_left_alone(alpha):
    tpl = alpha / "Inbox" / "templates" / "daily.md"
    tpl.parent.mkdir(parents=True)
    tpl.write_text("# {{date}}\n- **Goal:** \n- **Goal:** \n- Talked about initiative one.\n", encoding="utf-8")
    before = read(tpl)
    dream.dream(ws="alpha")
    assert read(tpl) == before


def test_one_word_names_link_only_in_their_own_case_and_mid_sentence(alpha):
    _page(alpha, "Areas/What.md", "What")
    _page(alpha, "Areas/Metis.md", "Metis").write_text("---\ntitle: Metis\ntype: client\n---\n", encoding="utf-8")
    _page(alpha, "Areas/Nature.md", "Nature")
    _page(alpha, "Areas/OpenClaw.md", "OpenClaw")
    _page(alpha, "Areas/General.md", "General")
    talk = _page(alpha, "talk.md", "talk",
                 "- What type of work suits me?\n"
                 "- **What** went well\n"
                 "- General mood: fine\n"
                 "- [ ] Reply to Ana. #metis\n"
                 "- a metis-style plan, metis lowercase\n"
                 "- Call with Metis on Friday.\n"
                 "- More time in Nature, then OpenClaw.\n")
    dream.dream(ws="alpha")
    text = read(talk)
    assert "[[What" not in text and "[[General" not in text
    assert "#metis" in text and "#[[" not in text
    assert "metis lowercase" in text
    assert "Call with [[Metis]] on Friday." in text
    assert "time in Nature" in text and "[[OpenClaw]]" in text


def test_dates_and_calendar_words_are_never_linked(alpha):
    _page(alpha, "Journal/2026-02-14.md", "2026-02-14")
    _page(alpha, "Journal/Feb.md", "Feb")
    talk = _page(alpha, "talk.md", "talk", "- Bought the Feb dip on 2026-02-14 again.\n")
    dream.dream(ws="alpha")
    assert "[[" not in read(talk)


def test_archive_copies_and_conflict_copies_are_not_link_targets(alpha):
    _page(alpha, "Archive/versions/memory-2026-12-24.md", "Finance team")
    _page(alpha, "Notes/Plan 2.md", "Old plan")              # a real note with a number stays a target
    (alpha / "me 2.md").write_text("---\ntitle: Navan profile\n---\n", encoding="utf-8")
    talk = _page(alpha, "talk.md", "talk", "- Spoke to the Finance team about the Old plan and Navan profile.\n")
    dream.dream(ws="alpha")
    text = read(talk)
    assert "memory-2026-12-24" not in text and "me 2" not in text
    assert "[[Plan 2|Old plan]]" in text


def test_icloud_conflict_copy_of_a_fixed_file_is_merged_but_numbered_notes_stay(alpha):
    (alpha / "memory 2.md").write_text("# copy\n\n- [fact] Only in the iCloud copy. (src: mail:M8, 2026-12-10)\n",
                                       encoding="utf-8")
    chapter = _page(alpha, "Notes/Chapter 2.md", "Chapter 2", "- [fact] Real note.\n")
    _page(alpha, "Notes/Chapter.md", "Chapter")
    dream.dream(ws="alpha")
    assert "Only in the iCloud copy." in read(alpha / "memory.md")
    assert not (alpha / "memory 2.md").exists()
    assert chapter.exists()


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
    assert "[pointer] Big topic: 40 lines moved to [[Big topic]]" in mem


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
