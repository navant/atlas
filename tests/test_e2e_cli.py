import json
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def test_new_user_flow(tmp_path):
    home, root = tmp_path / "home", tmp_path / "my notes \u00fc"
    env = {**os.environ, "ATLAS_HOME": str(home), "ATLAS_TODAY": "2026-12-22", "PYTHONIOENCODING": "utf-8"}
    env.pop("ATLAS_WORKSPACE", None)

    def atlas(*args, ok=True):
        p = subprocess.run([sys.executable, "-m", "atlas_cli", *args, "--json"], cwd=REPO, env=env,
                           capture_output=True, text=True, encoding="utf-8")
        assert (p.returncode == 0) == ok, p.stdout + p.stderr
        return json.loads(p.stdout)

    assert atlas("admin", "setup", "--root", str(root), "--workspace", "alpha")["ok"]
    assert (home / "atlas.db").exists() and not list(root.rglob("atlas.db"))

    assert atlas("create", "Notes/plan.md", "--text", "- [decision] Pick option B", "--ws", "alpha")["status"] == "created"
    [hit] = atlas("search", "option B", "--ws", "alpha")["hits"]
    assert hit["category"] == "decision"

    assert atlas("update", "Notes/plan.md", "--text", "- [decision] Pick option C", "--ws", "alpha")["status"] == "updated"
    assert atlas("search", "option B", "--ws", "alpha")["hits"] == []
    assert "Pick option C" in atlas("fetch", "Notes/plan.md", "--ws", "alpha")["text"]
    [row] = atlas("search", "--history", "--ws", "alpha")["entries"]
    assert row["file"] == "Notes/plan.md" and row["reason"] == "updated by user"

    loaded = atlas("fetch", "--ws", "alpha")
    assert [a["level"] for a in loaded["agents"]] == ["self", "alpha"]

    assert atlas("admin", "status")["workspaces"][0]["name"] == "alpha"
    err = atlas("add", "x.md", "--text", "x", "--ws", "nope", ok=False)
    assert err["error"] == "workspace_not_found"
