"""Optional git history of memory (atlas admin git)."""
import json
import os
import shutil
import subprocess
import time

import pytest

from atlas_cli import cli, config, dream, mcp_server, memory
from atlas_cli.config import AtlasError

pytestmark = pytest.mark.skipif(not shutil.which("git"), reason="git is not installed")


@pytest.fixture(autouse=True)
def git_home(tmp_path, monkeypatch):
    """No global git settings from the computer running the tests."""
    h = tmp_path / "git_home"
    h.mkdir()
    for k in ("HOME", "USERPROFILE", "XDG_CONFIG_HOME"):
        monkeypatch.setenv(k, str(h))
    return h


@pytest.fixture
def on(root):
    memory.setup(root, ["acme"])
    memory.git_setup(apply=True)
    return root


def repo(name="memory"):
    return config.local_dir() / "git" / f"{name}.git"


def git(*args, name="memory"):
    r = subprocess.run(["git", "-c", "core.quotepath=false", f"--git-dir={repo(name)}", *args],
                       capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    return r.stdout.rstrip("\n")


def subjects(name="memory"):
    return git("log", "--format=%s", name=name).split("\n")


def tree(name="memory"):
    return git("ls-tree", "-r", "--name-only", "HEAD", name=name).split("\n")


def snapshot(folder):
    return sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*"))


# ---------------------------------------------------------------- on and off

def test_show_writes_nothing(root):
    memory.setup(root, ["acme"])
    before = snapshot(root)
    r = memory.git_setup()
    assert r["status"] == "preview" and r["files"] > 0 and str(root) in r["message"]
    assert snapshot(root) == before and not repo().exists() and "git" not in config.read_config()


def test_apply_keeps_the_root_clean_and_tracks_only_memory(root):
    memory.setup(root, ["acme"])
    (root / ".obsidian").mkdir()
    (root / ".obsidian" / "x.md").write_text("x")
    (root / "photo.png").write_bytes(b"1")
    before = snapshot(root)
    r = memory.git_setup(apply=True)
    assert r["status"] == "on" and snapshot(root) == before
    assert config.read_config()["git"]["enabled"] is True and "git" not in config.read_atlas(root)
    t = tree()
    assert "atlas.json" in t and "workspaces/acme/memory.md" in t
    assert all(x.endswith((".md", "atlas.json", "workspace.json")) for x in t)
    assert not any(part.startswith(".") for x in t for part in x.split("/"))
    assert subjects() == ["atlas: start tracking memory"]


def test_root_that_is_already_a_repo_is_left_alone(root):
    memory.setup(root)
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    before = snapshot(root / ".git")
    memory.git_setup(apply=True)
    memory.add("memory.md", "- [fact] One. (src: user, 2026-12-01)")
    assert snapshot(root / ".git") == before and len(subjects()) == 2


@pytest.mark.parametrize("with_commit", [True, False])
def test_repo_inside_the_root_is_skipped(on, with_commit):
    inner = on / "workspaces" / "acme" / "side [x] project"
    inner.mkdir()
    subprocess.run(["git", "init", "-q", str(inner)], check=True)
    (inner / "n.md").write_text("n\n")
    if with_commit:
        subprocess.run(["git", "-C", str(inner), "add", "."], check=True)
        subprocess.run(["git", "-C", str(inner), "-c", "user.name=t", "-c", "user.email=t@localhost",
                        "commit", "-qm", "n"], check=True)
    r = memory.add("memory.md", "- [fact] One. (src: user, 2026-12-01)", ws="acme")
    assert "warning" not in r and not any("side" in x for x in tree())
    assert subjects()[0] == "atlas: add acme/memory.md"


def test_off_keeps_history_and_on_again_continues(on):
    memory.git_setup(off=True)
    memory.add("memory.md", "- [fact] While off. (src: user, 2026-12-01)", ws="acme")
    assert len(subjects()) == 1 and memory.git_log()["entries"]
    memory.git_setup(apply=True)
    assert subjects()[0] == "atlas: resume tracking memory" and len(subjects()) == 2


def test_no_git_on_this_computer(root, monkeypatch):
    memory.setup(root, ["acme"])
    memory.git_setup(apply=True)
    monkeypatch.setattr(memory, "_git_exe", lambda: None)
    r = memory.add("memory.md", "- [fact] One. (src: user, 2026-12-01)", ws="acme")
    assert r["ok"] and "warning" not in r
    assert "on, but git is not installed here" in memory.status()["message"]
    with pytest.raises(AtlasError) as e:
        memory.git_setup(apply=True)
    assert e.value.code == "no_git"


def test_status_says_off_then_on(root):
    memory.setup(root)
    s = memory.status()
    assert s["git"]["installed"] and not s["git"]["enabled"] and "atlas admin git" in s["message"]
    memory.git_setup(apply=True)
    assert memory.status()["git"]["enabled"]


def test_team_outside_the_root_has_its_own_repo(on, tmp_path):
    memory.create("team-one", "team", path=tmp_path / "shared", members=["a"])
    memory.add("memory.md", "- [fact] Kickoff in May. (src: user, 2026-12-01)", ws="team-one")
    assert not repo("team-team-one").exists() and not any("Kickoff" in x for x in subjects())
    memory.git_setup(ws="team-one", apply=True)
    n = len(subjects())
    memory.add("memory.md", "- [fact] Launch in June. (src: user, 2026-12-01)", ws="team-one")
    assert subjects("team-team-one")[0] == "atlas: add team-one/memory.md" and len(subjects()) == n
    assert "workspace.json" in tree("team-team-one")
    memory.git_setup(ws="team-one", off=True)
    assert memory.git_state(on)["teams"] == [] and memory.git_state(on)["enabled"]


# ---------------------------------------------------------------- commits

def test_one_commit_per_write(on):
    a, b = "- [fact] Budget is 40k. (src: user, 2026-12-01)", "- [fact] Budget is 25k. (src: user, 2026-12-02)"
    memory.create_file("Notes/plan.md", "First", ws="acme")
    memory.update("Notes/plan.md", "# Plan\n\nSecond", ws="acme")
    memory.add("memory.md", a, ws="acme")
    memory.add("memory.md", b, ws="acme")
    memory.settle("memory.md", a, b, how="replaced", ws="acme")
    memory.archive("Notes", ws="acme")
    memory.create_file("old.md", "x", ws="acme")
    memory.delete("old.md", ws="acme")
    memory.create("beta")
    assert subjects()[::-1][1:] == [
        "atlas: create acme/Notes/plan.md", "atlas: update acme/Notes/plan.md", "atlas: add acme/memory.md",
        "atlas: add acme/memory.md", "atlas: settle acme/memory.md", "atlas: archive acme/Notes",
        "atlas: create acme/old.md", "atlas: delete acme/old.md", "atlas: create beta"]
    assert "workspaces/acme/Archive/Notes/plan.md" in tree() and "workspaces/acme/old.md" not in tree()


def test_preview_dry_run_and_no_change_make_no_commit(on):
    n = len(subjects())
    memory.add("memory.md", "- [fact] One. (src: user, 2026-12-01)", ws="acme", preview=True)
    dream.dream(dry_run=True)
    memory.update("memory.md", memory.fetch("memory.md", ws="acme")["text"], ws="acme")
    assert len(subjects()) == n


def test_dream_and_undo_make_one_commit_each(on):
    p = on / "workspaces" / "acme" / "memory.md"
    p.write_text(p.read_text(encoding="utf-8") + "- [fact] Same thing. (src: user, 2026-12-01)\n" * 2, encoding="utf-8")
    n = len(subjects())
    dream.dream()
    assert subjects()[0] == "atlas: dream 2026-12-22" and len(subjects()) == n + 1
    dream.undo("2026-12-22")
    assert subjects()[0] == "atlas: undo 2026-12-22" and len(subjects()) == n + 2


def test_hand_edits_go_in_and_are_counted(on):
    (on / "workspaces" / "acme" / "by hand.md").write_text("hand\n", encoding="utf-8")
    memory.add("memory.md", "- [fact] One. (src: user, 2026-12-01)", ws="acme")
    assert subjects()[0] == "atlas: add acme/memory.md (+1 other changed file)"
    assert "workspaces/acme/by hand.md" in tree()


def test_failed_commit_warns_and_the_next_one_catches_up(on):
    lock = repo() / "index.lock"
    lock.write_text("")
    r = memory.add("memory.md", "- [fact] One. (src: user, 2026-12-01)", ws="acme")
    assert r["ok"] and "history" in r["warning"] and len(subjects()) == 1
    lock.unlink()
    r = memory.add("memory.md", "- [fact] Two. (src: user, 2026-12-01)", ws="acme")
    text = git("show", "HEAD:workspaces/acme/memory.md")
    assert "warning" not in r and "One." in text and "Two." in text


def test_old_lock_is_cleared(on):
    lock = repo() / "index.lock"
    lock.write_text("")
    old = time.time() - 3600
    os.utime(lock, (old, old))
    assert "warning" not in memory.add("memory.md", "- [fact] One. (src: user, 2026-12-01)", ws="acme")
    assert len(subjects()) == 2


def test_user_git_settings_do_not_get_in_the_way(root, git_home):
    hooks = git_home / "hooks"
    hooks.mkdir()
    for h in ("pre-commit", "commit-msg", "post-commit"):
        (hooks / h).write_text("#!/bin/sh\nexit 1\n")
        (hooks / h).chmod(0o755)
    text = (f"[commit]\n\tgpgsign = true\n[gpg]\n\tprogram = no-such-program\n[core]\n\thooksPath = {hooks.as_posix()}\n"
            "\tautocrlf = true\n[user]\n\tname = Ana Lee\n\temail = ana@localhost\n")
    (git_home / ".gitconfig").write_text(text)
    memory.setup(root, ["acme"])
    memory.git_setup(apply=True)
    assert git("log", "-1", "--format=%an") == "Ana Lee"
    assert (git_home / ".gitconfig").read_text() == text


def test_no_identity_uses_atlas(on):
    assert git("log", "-1", "--format=%an <%ae>") == "Atlas <atlas@localhost>"


# ---------------------------------------------------------------- reading

def test_log_and_diff_of_one_file(on):
    memory.add("memory.md", "- [fact] One. (src: user, 2026-12-01)", ws="acme")
    memory.create_file("other.md", "x", ws="acme")
    r = memory.git_log("memory.md", ws="acme", diff=True)
    assert [e["message"] for e in r["entries"]] == ["atlas: add acme/memory.md", "atlas: start tracking memory"]
    assert "+- [fact] One. (src: user, 2026-12-01)" in r["message"]
    assert len(memory.git_log(limit=1)["entries"]) == 1


def test_log_works_for_a_deleted_file(on):
    memory.create_file("old.md", "x", ws="acme")
    memory.delete("old.md", ws="acme")
    assert [e["message"] for e in memory.git_log("old.md", ws="acme")["entries"]] == [
        "atlas: delete acme/old.md", "atlas: create acme/old.md"]


def test_sensitive_lines_are_left_out_even_before_they_were_tagged(on):
    p = on / "workspaces" / "acme" / "memory.md"
    start = p.read_text(encoding="utf-8")
    p.write_text(start + "- [fact] Band is seven. (src: user, 2026-12-01)\n", encoding="utf-8")
    memory.add("memory.md", "- [fact] Plain. (src: user, 2026-12-01)", ws="acme")
    p.write_text(start + "- [fact] Band is seven. [sensitive] (src: user, 2026-12-01)\n", encoding="utf-8")
    memory.add("memory.md", "- [fact] Other. (src: user, 2026-12-01)", ws="acme")
    r = memory.git_log("memory.md", ws="acme", diff=True)
    assert "Band" not in json.dumps(r) and "Plain." in r["message"] and r["hidden"] >= 2
    assert "Band" in memory.git_log("memory.md", ws="acme", diff=True, sensitive=True)["message"]


def test_sensitive_file_is_left_out(on):
    memory.create_file("pay.md", "---\ntitle: Pay\nsensitive: true\n---\nGrade seven\n", ws="acme", whole=True)
    assert "Grade" not in json.dumps(memory.git_log(ws="acme", diff=True))


def test_workspace_sees_only_its_own_history(on):
    memory.create("beta")
    memory.add("memory.md", "- [fact] Beta only. (src: user, 2026-12-01)", ws="beta")
    assert "Beta only" not in json.dumps(memory.git_log(ws="acme", diff=True))
    assert "Beta only" in memory.git_log(ws="self", diff=True)["message"]
    with pytest.raises(AtlasError):
        memory.git_log("../beta/memory.md", ws="acme")


def test_log_before_it_was_ever_on(root):
    memory.setup(root)
    with pytest.raises(AtlasError) as e:
        memory.git_log()
    assert e.value.code == "git_off"


def test_cli_and_mcp(root, capsys):
    memory.setup(root, ["acme"])
    assert cli.main(["admin", "git", "--apply", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "on"
    memory.add("memory.md", "- [fact] One. (src: user, 2026-12-01)", ws="acme")
    assert cli.main(["admin", "git", "--log", "memory.md", "--diff", "--ws", "acme"]) == 0
    assert "One." in capsys.readouterr().out
    r = mcp_server.call_tool("atlas_admin_git", {"log": True, "path": "memory.md", "ws": "acme"})
    assert not r["isError"] and "atlas: add acme/memory.md" in r["content"][0]["text"]
    assert cli.main(["admin", "git", "--apply", "--off"]) == 1
    assert cli.main(["admin", "git", "--diff"]) == 1
