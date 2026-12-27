"""Local data dir, machine config, and atlas.json (all JSON).

atlas.json, at the memory root, is the one file that describes the memory: the folders every
workspace gets, the line limits, Self's settings, and every workspace with its settings.
A team workspace on a shared drive also keeps its own workspace.json, which wins for that folder.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import json
import os
import sys


class AtlasError(Exception):
    """A domain error with a stable machine-readable code and a human message."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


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
        raise AtlasError("not_set_up", "Atlas is not set up. Run: atlas create --root <dir>")
    return Path(root)


@dataclass
class Workspace:
    name: str
    type: str
    path: Path
    bot: str | None = None
    settings: dict = field(default_factory=dict)


@dataclass
class Target:
    name: str
    type: str
    dir: Path


def self_dir(root: Path) -> Path:
    return root / "self"


DEFAULT_ATLAS = {
    "folders": ["Projects", "Outputs"],  # where things go; created only when first used
    "limits": {"memory.md": 150, "brief.md": 30, "me.md": 80},
    "places": {"person": "People", "event": "Events", "topic": "Topics"},  # where person, event and topic pages go
    "self": {"sensitive_words": []},
    "workspaces": [],
}
_CORE = ("name", "type", "path", "bot")


def atlas_path(root: Path) -> Path:
    return Path(root) / "atlas.json"


def read_atlas(root: Path) -> dict:
    """atlas.json merged over the defaults. A missing or broken file gives the defaults."""
    data = {k: (v.copy() if isinstance(v, (dict, list)) else v) for k, v in DEFAULT_ATLAS.items()}
    p = atlas_path(root)
    if p.exists():
        try:
            data.update(json.loads(p.read_text(encoding="utf-8-sig")))
        except (OSError, ValueError):
            pass
    return data


def write_atlas(root: Path, data: dict) -> None:
    p = atlas_path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def _to_path(root: Path, value: str) -> Path:
    p = Path(value.replace("\\", "/"))
    return p if p.is_absolute() else root / p


def load_workspaces(root: Path) -> list[Workspace]:
    return [
        Workspace(w["name"], w["type"], _to_path(root, w["path"]), w.get("bot"),
                  {k: v for k, v in w.items() if k not in _CORE})
        for w in read_atlas(root).get("workspaces", [])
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
        entry.update(w.settings)
        out.append(entry)
    data = read_atlas(root)
    data["workspaces"] = out
    write_atlas(root, data)


def places(root: Path, target: "Target") -> dict:
    """Folders for person and event pages: the defaults, then atlas.json "places", then the level's own
    "places" (its atlas.json entry, Self's "self" entry, or a team's workspace.json). Keys merge one by one."""
    out = dict(DEFAULT_ATLAS["places"])
    for layer in (read_atlas(root).get("places"), settings_for(target.dir, root).get("places")):
        if isinstance(layer, dict):
            out.update({k: str(v).strip().strip("/\\") for k, v in layer.items() if k in out and str(v).strip()})
    return out


def settings_for(folder: Path | None, root: Path | None = None) -> dict:
    """Settings for one level folder: its own workspace.json if present, else its atlas.json entry."""
    if folder is None:
        return {}
    folder = Path(folder)
    own = folder / "workspace.json"
    if own.exists():
        try:
            return json.loads(own.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            return {}
    if root is None:
        root = read_config().get("root")
        if not root:
            return {}
    root = Path(root)
    if folder.resolve() == self_dir(root).resolve():
        return dict(read_atlas(root).get("self") or {})
    for w in load_workspaces(root):
        if w.path.resolve() == folder.resolve():
            return dict(w.settings, name=w.name, type=w.type)
    return {}


def is_coding(w: Workspace) -> bool:
    return w.settings.get("kind") == "coding"


def coding_workspace_for(root: Path, folder: Path | str | None) -> Workspace | None:
    """The coding workspace whose linked repo holds this folder (the deepest repo wins)."""
    if not folder:
        return None
    try:
        here = Path(folder).resolve()
    except OSError:
        return None
    best, depth = None, -1
    for w in load_workspaces(root):
        if not is_coding(w):
            continue
        for repo in w.settings.get("repos") or []:
            r = Path(repo).resolve()
            if (here == r or r in here.parents) and len(r.parts) > depth:
                best, depth = w, len(r.parts)
    return best


def has_self(root: Path) -> bool:
    """Self is optional: memory set up straight into a coding or team workspace has none."""
    return self_dir(root).is_dir()


def need_self(root: Path, target: Target) -> Target:
    """Refuse to read or write a file in Self when this memory has no Self."""
    if target.type == "self" and not has_self(root):
        names = ", ".join(w.name for w in load_workspaces(root)) or "none"
        raise AtlasError("no_self", f"This memory has no Self. Name a workspace with --ws <name> (known: {names}), "
                                    "or add Self with: atlas create self")
    return target


def resolve_target(root: Path, ws: str | None) -> Target:
    name = ws or os.environ.get("ATLAS_WORKSPACE") or None
    if not name:
        try:
            coding = coding_workspace_for(root, Path.cwd())
        except OSError:
            coding = None
        if coding:
            return Target(coding.name, coding.type, coding.path)
    if not name or name == "self":
        return Target("self", "self", self_dir(root))
    items = load_workspaces(root)
    for w in items:
        if w.name == name:
            return Target(w.name, w.type, w.path)
    known = ", ".join(w.name for w in items) or "none"
    raise AtlasError("workspace_not_found", f"Unknown workspace '{name}'. Known: {known}")
