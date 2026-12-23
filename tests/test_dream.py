"""Dreaming: steps 1 to 6 and 8, plus undo."""
import json
import os
import time

import pytest

from atlas_cli import config, dream, files
from atlas_cli.errors import AtlasError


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
    from atlas_cli import commands
    team = tmp_path / "shared"
    commands.add("team-one", "team", None, team, ["ann"])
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


def test_old_ledger_rows_archived(alpha):
    led = alpha / ".atlas" / "ledger"
    led.mkdir(parents=True, exist_ok=True)
    old = {"ref": "mail:A", "read_at": "2025-01-05T10:00:00Z", "summary": "old"}
    new = {"ref": "mail:B", "read_at": "2026-12-20T10:00:00Z", "summary": "new"}
    (led / "me.jsonl").write_text(json.dumps(old) + "\n" + json.dumps(new) + "\n")
    dream.dream(ws="alpha")
    assert "mail:A" not in read(led / "me.jsonl") and "mail:B" in read(led / "me.jsonl")
    assert "mail:A" in read(alpha / "Archive" / "ledger-2025.jsonl")


# ---------------------------------------------------------------- links and tags

def test_front_matter_added(alpha):
    (alpha / "notes.md").write_text("- [fact] A loose note.\n", encoding="utf-8")
    dream.dream(ws="alpha")
    text = read(alpha / "notes.md")
    assert text.startswith("---\ntitle: notes\n")
    assert "aliases: []" in text


def test_plain_mention_becomes_link(alpha):
    (alpha / "talk.md").write_text(
        "---\ntitle: talk\ntype: note\ntags: []\naliases: []\n---\n- [fact] Talked about initiative one today.\n",
        encoding="utf-8")
    dream.dream(ws="alpha")
    assert "[[Initiative one|initiative one]]" in read(alpha / "talk.md")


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


# ---------------------------------------------------------------- overflow and stale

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


def test_stale_lines_tagged_recheck(alpha):
    with open(alpha / "memory.md", "a", encoding="utf-8") as f:
        f.write("- [status] Old status line. (src: chat:C1, 2026-12-01)\n"
                "- [status] Fresh status. (src: chat:C2, 2026-12-21)\n"
                "- [role] Old role. (src: meeting:K1, 2026-12-01)\n")
    dream.dream(ws="alpha")
    text = read(alpha / "memory.md")
    assert "Old status line. [recheck] (src: chat:C1, 2026-12-01)" in text
    assert "Fresh status. (src" in text
    assert "Old role. (src" in text  # roles only go stale after 90 days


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
