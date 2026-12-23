"""Local data dir, machine config, and the workspace registry (all JSON)."""
from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path

from atlas_cli.errors import AtlasError


def local_dir() -> Path:
    home = os.environ.get("ATLAS_HOME")
    if home:
        return Path(home)
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / "atlas"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "atlas"
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "atlas"


def _config_path() -> Path:
    return local_dir() / "config.json"


def read_config() -> dict:
    p = _config_path()
    if not p.exists():
        return {}
    return json.loads(p.read_text(encoding="utf-8"))


def write_config(cfg: dict) -> None:
    p = _config_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")


def get_root() -> Path:
    root = read_config().get("root")
    if not root:
        raise AtlasError("not_set_up", "Atlas is not set up. Run: atlas admin setup --root <dir>")
    return Path(root)


@dataclass
class Workspace:
    name: str
    type: str
    path: Path
    bot: str | None = None


@dataclass
class Target:
    name: str
    type: str
    dir: Path


def self_dir(root: Path) -> Path:
    return root / "self"


def _registry_path(root: Path) -> Path:
    return self_dir(root) / "workspaces.json"


def _to_path(root: Path, value: str) -> Path:
    p = Path(value.replace("\\", "/"))
    return p if p.is_absolute() else root / p


def load_workspaces(root: Path) -> list[Workspace]:
    p = _registry_path(root)
    if not p.exists():
        return []
    data = json.loads(p.read_text(encoding="utf-8"))
    return [
        Workspace(w["name"], w["type"], _to_path(root, w["path"]), w.get("bot"))
        for w in data.get("workspaces", [])
    ]


def save_workspaces(root: Path, items: list[Workspace]) -> None:
    out = []
    for w in items:
        try:
            shown = w.path.relative_to(root).as_posix()
        except ValueError:
            shown = str(w.path)
        entry = {"name": w.name, "type": w.type, "path": shown}
        if w.bot:
            entry["bot"] = w.bot
        out.append(entry)
    p = _registry_path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"root": str(root), "workspaces": out}, indent=2) + "\n", encoding="utf-8")


def resolve_target(root: Path, ws: str | None) -> Target:
    name = ws or os.environ.get("ATLAS_WORKSPACE") or None
    if not name or name == "self":
        return Target("self", "self", self_dir(root))
    items = load_workspaces(root)
    for w in items:
        if w.name == name:
            return Target(w.name, w.type, w.path)
    known = ", ".join(w.name for w in items) or "none"
    raise AtlasError("workspace_not_found", f"Unknown workspace '{name}'. Known: {known}")
