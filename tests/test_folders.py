"""Empty folders: none at creation, and dream removes the empty ones Atlas made."""
import json

from atlas_cli import cli, dream, memory


def _make(base, *rels):
    for r in rels:
        (base / r).mkdir(parents=True, exist_ok=True)


def test_dream_removes_empty_atlas_folders_only(root):
    memory.setup(root, ["alpha"])
    a = root / "workspaces" / "alpha"
    _make(a, "Projects", "02 Areas", "03 Resources", "Outputs", "AI-Toolkit/hooks", "AI-Toolkit/mcp",
          "AI-Toolkit/skills/pdf", "OneNote", "Projects2")
    (a / "AI-Toolkit/skills/pdf/SKILL.md").write_text("x\n")
    _make(a, "01 Projects")
    (a / "01 Projects/.DS_Store").write_bytes(b"\0")
    r = dream.dream(ws="alpha")
    for gone in ("Projects", "02 Areas", "03 Resources", "Outputs", "AI-Toolkit/hooks", "AI-Toolkit/mcp", "01 Projects"):
        assert not (a / gone).exists(), gone
    for kept in ("AI-Toolkit/skills/pdf/SKILL.md", "OneNote", "Projects2"):
        assert (a / kept).exists(), kept
    assert r["units"]["alpha"]["counts"]["empty_folders_removed"] == 7
    assert "dream empty folder" in (a / "Archive/history.md").read_text()


def test_dream_dry_run_keeps_folders_and_undo_brings_them_back(root):
    memory.setup(root, ["alpha"])
    a = root / "workspaces" / "alpha"
    _make(a, "Areas", "AI-Toolkit/evals")
    r = dream.dream(ws="alpha", dry_run=True)
    assert (a / "Areas").is_dir() and r["units"]["alpha"]["counts"]["empty_folders_removed"] == 3
    dream.dream(ws="alpha")
    assert not (a / "Areas").exists() and not (a / "AI-Toolkit").exists()
    dream.undo("2026-12-22", ws="alpha")
    assert (a / "Areas").is_dir() and (a / "AI-Toolkit/evals").is_dir()


def test_cli_create_with_folders(root, capsys):
    memory.setup(root)
    cli.main(["create", "beta", "--folders", "Projects, Outputs", "--json"])
    out = json.loads(capsys.readouterr().out)
    b = root / "workspaces" / "beta"
    assert out["ok"] and (b / "Projects").is_dir() and (b / "Outputs").is_dir()


def test_status_returns_the_folder_guide(root):
    memory.setup(root)
    assert memory.status()["folders"] == ["Projects", "Outputs"]
