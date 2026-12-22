"""Command implementations. Each returns a dict with `ok` and `message`."""
from __future__ import annotations

import json
import re
from pathlib import Path

from atlas_cli import config, db, files
from atlas_cli.errors import AtlasError

TEMPLATES = Path(__file__).parent / "templates"
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
WS_FIXED = ["workspace.json", "AGENTS.md", "memory.md", "Archive/history.md", ".atlas"]
SELF_FIXED = ["workspaces.json", "AGENTS.md", "me.md", "memory.md", "Archive/history.md", ".atlas"]


def _template(name: str, **kw) -> str:
    text = (TEMPLATES / name).read_text(encoding="utf-8")
    return text.format(**kw) if kw else text


def _history_text(name: str) -> str:
    return f"---\ntitle: {name} history\ntype: history\n---\n# History\n\n"


class _Writer:
    """Creates files and folders without ever overwriting, and reports what it did."""

    def __init__(self, root: Path):
        self.root = root
        self.created: list[str] = []
        self.skipped: list[str] = []

    def _rel(self, p: Path) -> str:
        try:
            return p.relative_to(self.root).as_posix()
        except ValueError:
            return str(p)

    def file(self, path: Path, text: str) -> None:
        if path.exists():
            self.skipped.append(self._rel(path))
            return
        files.write_text(path, text, "\n")
        self.created.append(self._rel(path))

    def dir(self, path: Path) -> None:
        if path.exists():
            return
        path.mkdir(parents=True)
        self.created.append(self._rel(path) + "/")


def _make_self(root: Path, w: _Writer) -> None:
    s = config.self_dir(root)
    w.file(s / "AGENTS.md", _template("self_AGENTS.md"))
    w.file(s / "CLAUDE.md", "See AGENTS.md.\n")
    w.file(s / "me.md", _template("me.md"))
    w.file(s / "memory.md", _template("memory.md", title="Self", tag="self"))
    w.file(s / "Archive" / "history.md", _history_text("self"))
    w.dir(s / ".atlas" / "ledger")
    w.dir(s / ".atlas" / "secrets")
    if not (s / "workspaces.json").exists():
        config.save_workspaces(root, [])
        w.created.append("self/workspaces.json")
    else:
        w.skipped.append("self/workspaces.json")


def setup(root: Path, workspaces: list[str] | None = None) -> dict:
    root = Path(root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    w = _Writer(root)
    _make_self(root, w)
    cfg = config.read_config()
    cfg["root"] = str(root)
    config.write_config(cfg)
    conn = db.connect()
    existing = {x.name for x in config.load_workspaces(root)}
    for name in workspaces or []:
        if name in existing:
            w.skipped.append(f"workspaces/{name}/")
        else:
            _create_workspace(root, name, "personal", None, None, None, w)
    db.reindex(conn, root)
    conn.close()
    return {
        "ok": True,
        "message": f"Atlas set up at {root}. Created {len(w.created)} items, skipped {len(w.skipped)}. "
                   f"Index: {config.local_dir() / 'atlas.db'}. Nightly job: not registered.",
        "root": str(root), "db": str(config.local_dir() / "atlas.db"),
        "created": w.created, "skipped": w.skipped, "nightly": "not registered",
    }


def _create_workspace(root: Path, name: str, type_: str, bot: str | None, path: Path | None,
                      members: list[str] | None, w: _Writer) -> Path:
    if not NAME_RE.fullmatch(name or ""):
        raise AtlasError("bad_name", f"Bad workspace name '{name}'. Use lowercase letters, digits and hyphens.")
    if type_ not in ("personal", "team"):
        raise AtlasError("bad_type", f"Type must be personal or team, not '{type_}'.")
    items = config.load_workspaces(root)
    if any(x.name == name for x in items):
        raise AtlasError("workspace_exists", f"Workspace '{name}' already exists.")
    d = Path(path) if path else root / ("teams" if type_ == "team" else "workspaces") / name
    if type_ == "team":
        cfg = {"name": name, "type": "team",
               "members": [{"id": m} for m in (members or [])], "nightly_runner": ""}
    else:
        cfg = {"name": name, "type": "personal"}
        if bot:
            cfg["bot"] = bot
        cfg.update({"reads_self": ["me.md"], "limits": {"memory_lines": 150, "brief_lines": 30},
                    "stale_days": {"status": 7, "roles": 90}, "sensitive_words": []})
    w.file(d / "workspace.json", json.dumps(cfg, indent=2) + "\n")
    w.file(d / "AGENTS.md", _template("workspace_AGENTS.md"))
    w.file(d / "CLAUDE.md", "See AGENTS.md.\n")
    w.file(d / "memory.md", _template("memory.md", title=name.capitalize(), tag=name))
    w.file(d / "Archive" / "history.md", _history_text(name))
    w.dir(d / ".atlas" / "ledger")
    w.dir(d / ".atlas" / "secrets")
    items.append(config.Workspace(name, type_, d, bot))
    config.save_workspaces(root, items)
    return d


def add(name: str, type: str = "personal", bot: str | None = None, path: Path | None = None,
        members: list[str] | None = None) -> dict:
    root = config.get_root()
    w = _Writer(root)
    d = _create_workspace(root, name, type, bot, path, members, w)
    conn = db.connect()
    db.reindex(conn, root)
    conn.close()
    return {"ok": True, "message": f"Added {type} workspace '{name}' at {d}.",
            "name": name, "path": str(d), "created": w.created}


def _missing(base: Path, fixed: list[str]) -> list[str]:
    return [rel for rel in fixed if not (base / rel).exists()]


def _memory_lines(base: Path) -> int:
    p = base / "memory.md"
    return len(files.bullet_lines(p)) if p.exists() else 0


def status() -> dict:
    root = config.get_root()
    conn = db.connect()
    db.ensure_fresh(conn, root)
    nfiles = conn.execute("select count(*) from files").fetchone()[0]
    nlines = conn.execute("select count(*) from lines").fetchone()[0]
    conn.close()
    dbpath = config.local_dir() / "atlas.db"
    s = config.self_dir(root)
    self_info = {"memory_lines": _memory_lines(s), "missing": _missing(s, SELF_FIXED)}
    wss = []
    for ws in config.load_workspaces(root):
        if not ws.path.exists():
            wss.append({"name": ws.name, "type": ws.type, "path": str(ws.path),
                        "memory_lines": 0, "missing": ["<workspace folder>"]})
        else:
            wss.append({"name": ws.name, "type": ws.type, "path": str(ws.path),
                        "memory_lines": _memory_lines(ws.path), "missing": _missing(ws.path, WS_FIXED)})
    out = [f"Root: {root}", f"Index: {nfiles} files, {nlines} lines ({dbpath})",
           f"self: {self_info['memory_lines']} memory lines"
           + (f", missing: {', '.join(self_info['missing'])}" if self_info["missing"] else "")]
    for x in wss:
        out.append(f"{x['name']} ({x['type']}): {x['memory_lines']} memory lines"
                   + (f", missing: {', '.join(x['missing'])}" if x["missing"] else ""))
    return {"ok": True, "message": "\n".join(out), "root": str(root),
            "db": {"path": str(dbpath), "exists": dbpath.exists(), "files": nfiles, "lines": nlines},
            "workspaces": wss, "self": self_info}
