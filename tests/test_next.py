"""Each key command ends with one suggested next step (field `next`, last line of `message`)."""
from atlas_cli import dream, memory, toolkit


def _has_next(r, *words):
    assert r["next"] and r["message"].rstrip().endswith(r["next"])
    assert r["message"].rstrip().splitlines()[-1].startswith("Next: ")
    for w in words:
        assert w in r["next"], (w, r["next"])


def test_setup_points_to_profile_and_routines(root):
    _has_next(memory.setup(root), "atlas admin init", "routines")


def test_new_workspace_points_to_filling_it(root):
    memory.setup(root)
    _has_next(memory.create("acme"), "atlas admin init --ws acme")


def test_team_workspace_without_pair_points_to_pairing(root, tmp_path):
    memory.setup(root)
    memory.create("acme")
    _has_next(memory.create("acme-team", "team", path=tmp_path / "shared"), "atlas admin pair")


def test_add_without_link_suggests_one_and_with_link_suggests_related(root):
    memory.setup(root)
    _has_next(memory.add("memory.md", "- [decision] Use tabs."), "[[link]]")
    _has_next(memory.add("memory.md", "- [decision] Ship v2 for [[Acme]]."), "atlas search --related Acme")


def test_register_points_to_migrate_or_install(root):
    memory.setup(root)
    _has_next(toolkit.register(None, "rules", name="tabs", tool="claude-code", text="- Use tabs.\n"),
              "atlas ai migrate tabs --to")


def test_dream_dry_run_then_real_run(root):
    memory.setup(root)
    _has_next(dream.dream(dry_run=True), "without --dry-run")
    _has_next(dream.dream(), "atlas admin undo")


def test_status_points_to_first_problem_or_preview(root):
    memory.setup(root)
    _has_next(memory.status(), "atlas admin dream --dry-run")
    (root / "self/Skills").mkdir()
    _has_next(memory.status(), "atlas admin move-skills")
