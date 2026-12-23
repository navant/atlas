"""Command implementations. Each returns a dict with `ok` and `message`."""
from __future__ import annotations

import json
import shutil
import re
from pathlib import Path

from atlas_cli import config, db, files, scan
from atlas_cli.errors import AtlasError

TEMPLATES = Path(__file__).parent / "templates"
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
RESERVED_NAMES = {"self", "me"}
WS_FIXED = ["AGENTS.md", "memory.md", "Archive/history.md", ".atlas"]
SELF_FIXED = ["AGENTS.md", "me.md", "memory.md", "Archive/history.md", ".atlas"]
NOTE_TYPES = ("memory", "project", "area", "person")


def _template(name: str) -> str:
    return (TEMPLATES / name).read_text(encoding="utf-8")


def _render(text: str, name: str, title: str) -> str:
    return text.replace("{{name}}", name).replace("{{title}}", title)


def _history_text(name: str) -> str:
    return f"---\ntitle: {name} history\ntype: history\n---\n# History\n\n"


def note_template(root: Path, kind: str) -> str:
    """The user's <root>/templates/<kind>.md, else the packaged one."""
    if kind not in NOTE_TYPES:
        raise AtlasError("bad_template", f"Unknown template '{kind}'. Use one of: {', '.join(NOTE_TYPES)}.")
    own = Path(root) / "templates" / f"{kind}.md"
    return own.read_text(encoding="utf-8") if own.exists() else _template(f"notes/{kind}.md")


def _seed(root: Path, w: "_Writer") -> None:
    """atlas.json and templates/<type>.md at the root. Existing files are never overwritten."""
    if config.atlas_path(root).exists():
        w.skipped.append("atlas.json")
    else:
        config.write_atlas(root, config.read_atlas(root))
        w.created.append("atlas.json")
    for kind in NOTE_TYPES:
        w.file(root / "templates" / f"{kind}.md", _template(f"notes/{kind}.md"))


def _make_level(root: Path, base: Path, w: "_Writer", name: str, title: str, agents: str) -> None:
    """Fixed files plus the folders listed in atlas.json."""
    w.file(base / "AGENTS.md", _template(agents))
    w.file(base / "CLAUDE.md", "See AGENTS.md.\n")
    w.file(base / "memory.md", _render(note_template(root, "memory"), name, title))
    w.file(base / "Archive" / "history.md", _history_text(name))
    for folder in config.read_atlas(root).get("folders") or []:
        w.dir(base / folder)
    w.dir(base / ".atlas")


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
    _make_level(root, s, w, "self", "Self", "self_AGENTS.md")
    w.file(s / "me.md", _template("me.md"))


def setup(root: Path, workspaces: list[str] | None = None) -> dict:
    root = Path(root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    w = _Writer(root)
    _seed(root, w)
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
                   f"Index: {config.local_dir() / 'atlas.db'}.",
        "root": str(root), "db": str(config.local_dir() / "atlas.db"),
        "created": w.created, "skipped": w.skipped,
    }


def _create_workspace(root: Path, name: str, type_: str, bot: str | None, path: Path | None,
                      members: list[str] | None, w: _Writer) -> Path:
    if not NAME_RE.fullmatch(name or "") or name in RESERVED_NAMES:
        raise AtlasError("bad_name", f"Bad workspace name '{name}'. Use lowercase letters, digits and hyphens. 'self' and 'me' are reserved.")
    if type_ not in ("personal", "team"):
        raise AtlasError("bad_type", f"Type must be personal or team, not '{type_}'.")
    items = config.load_workspaces(root)
    if any(x.name == name for x in items):
        raise AtlasError("workspace_exists", f"Workspace '{name}' already exists.")
    d = Path(path).resolve() if path else root / ("teams" if type_ == "team" else "workspaces") / name
    settings: dict = {"sensitive_words": []}
    if type_ == "team":
        # a team folder is shared, so its settings travel with it in its own workspace.json
        team_cfg = {"name": name, "type": "team",
                    "members": [{"id": m} for m in (members or [])], "dream_runner": "", "sensitive_words": []}
        w.file(d / "workspace.json", json.dumps(team_cfg, indent=2) + "\n")
        settings = {}
    else:
        settings = {"reads_self": ["me.md"], "sensitive_words": []}
    _make_level(root, d, w, name, name.capitalize(), "workspace_AGENTS.md")
    items.append(config.Workspace(name, type_, d, bot, settings))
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


# ---------------------------------------------------------------- memory writes

def _target_path(root: Path, target: config.Target, file: str) -> Path:
    base = target.dir.resolve()
    p = (base / file.replace("\\", "/")).resolve()
    if p != base and base not in p.parents:
        raise AtlasError("path_outside_target", f"'{file}' is outside the {target.name} workspace.")
    return p


def _reindex(root: Path, *paths: Path | None, force: bool = False) -> None:
    conn = db.connect()
    try:
        for p in paths:
            db.reindex(conn, root, only=p, force=force) if p else db.reindex(conn, root)
    finally:
        conn.close()


def _history_file(target: config.Target) -> Path:
    return target.dir / "Archive" / "history.md"


def show_history(*, ws: str | None = None, limit: int = 20) -> dict:
    root = config.get_root()
    target = config.resolve_target(root, ws)
    rows = list(reversed(files.history_read(_history_file(target))))[: max(limit, 0)]
    lines = [f"{(r['started'] + ' to ') if r['started'] else ''}{r['ended']} | {r['file']} | {r['text']}"
             + (f" | {r['reason']}" if r["reason"] else "") for r in rows]
    return {"ok": True, "entries": rows, "message": "\n".join(lines) or "No history yet."}


def archive(path: str, *, ws: str | None = None) -> dict:
    root = config.get_root()
    target = config.resolve_target(root, ws)
    base = target.dir.resolve()
    arch = base / "Archive"
    try:
        src = _target_path(root, target, path)
    except AtlasError:
        raise AtlasError("bad_archive_path", f"'{path}' is outside the {target.name} workspace.") from None

    def bad(why: str):
        return AtlasError("bad_archive_path", f"Cannot archive '{path}': {why}.")

    if src == base:
        raise bad("that is the whole workspace")
    if src == arch or arch in src.parents:
        raise bad("it is already in Archive")
    if not src.exists():
        raise bad("it does not exist")
    if not src.is_dir():
        raise bad("it is not a folder")
    rel = src.relative_to(base)
    if rel.parts[0] == ".atlas":
        raise bad("it is internal")
    dest = arch / rel
    if dest.exists():
        raise bad("the destination already exists in Archive")
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(src), str(dest))
    files.history_append(_history_file(target), started=None, ended=files.today(),
                         file=rel.as_posix(), text="folder archived", reason="archived by user")
    _reindex(root, None)
    return {"ok": True, "from": str(src), "to": str(dest),
            "message": f"Archived {rel.as_posix()} to Archive/{rel.as_posix()}."}


# ---------------------------------------------------------------- load and search

def _read_or_warn(path: Path, warnings: list[str]) -> str:
    try:
        return files.read_text(path)[0]
    except AtlasError:
        warnings.append(f"missing: {path.name}")
        return ""


def _workspace_cfg(target: config.Target) -> dict:
    return config.settings_for(target.dir)


def _reads_me(target: config.Target) -> bool:
    if target.type == "self":
        return True
    if target.type == "team":
        return False
    return "me.md" in (_workspace_cfg(target).get("reads_self") or [])


def _skills(base: Path, level: str) -> list[dict]:
    out = []
    for sk in sorted((base / "Skills").glob("*/SKILL.md")):
        try:
            meta, _ = files.split_front_matter(files.read_text(sk)[0])
        except AtlasError:
            continue
        out.append({"name": str(meta.get("name") or sk.parent.name),
                    "description": str(meta.get("description") or ""), "path": str(sk), "level": level})
    return out


def _without_sensitive(text: str) -> str:
    """Drop [sensitive] lines, and whole files marked sensitive, from session-start output."""
    meta, _ = files.split_front_matter(text)
    if str(meta.get("sensitive")).lower() in ("true", "yes", "on"):
        return ""
    return "\n".join(l for l in text.split("\n") if "[sensitive]" not in l)


def load(ws: str | None = None) -> dict:
    root = config.get_root()
    target = config.resolve_target(root, ws)
    self_d = config.self_dir(root)
    warnings: list[str] = []
    agents = [{"level": "self", "path": str(self_d / "AGENTS.md"),
               "text": _read_or_warn(self_d / "AGENTS.md", warnings)}]
    if target.type != "self":
        agents.append({"level": target.name, "path": str(target.dir / "AGENTS.md"),
                       "text": _read_or_warn(target.dir / "AGENTS.md", warnings)})
    me = None
    if _reads_me(target):
        me = {"path": str(self_d / "me.md"), "text": _read_or_warn(self_d / "me.md", warnings)}
    memory = {"path": str(target.dir / "memory.md"), "text": _read_or_warn(target.dir / "memory.md", warnings)}
    for a in agents:
        a["text"] = _without_sensitive(a["text"])
    if me:
        me["text"] = _without_sensitive(me["text"])
    memory["text"] = _without_sensitive(memory["text"])
    skills = {s["name"]: s for s in _skills(self_d, "self")}
    if target.type != "self":
        skills.update({s["name"]: s for s in _skills(target.dir, target.name)})
    skills = sorted(skills.values(), key=lambda s: s["name"])

    parts = [f"=== {a['level']} AGENTS.md ===\n{a['text'].rstrip()}" for a in agents]
    if me:
        parts.append(f"=== me.md ===\n{me['text'].rstrip()}")
    parts.append(f"=== memory.md ===\n{memory['text'].rstrip()}")
    parts.append("=== Skills ===\n" + ("\n".join(f"- {s['name']}: {s['description']} ({s['level']})" for s in skills) or "none"))
    if warnings:
        parts.append("=== Warnings ===\n" + "\n".join(warnings))
    return {"ok": True, "target": target.name, "agents": agents, "me": me, "memory": memory,
            "skills": skills, "warnings": warnings, "message": "\n\n".join(parts)}


def _search_levels(root: Path, ws: str | None) -> list[str]:
    target = config.resolve_target(root, ws)
    if target.type == "self":
        return ["self", "me"] + [db.level_for(w) for w in config.load_workspaces(root)]
    level = f"team:{target.name}" if target.type == "team" else target.name
    return [level] + (["me"] if _reads_me(target) else [])


def _rel(root: Path, p: str) -> str:
    try:
        return Path(p).relative_to(root).as_posix()
    except ValueError:
        return p.replace("\\", "/")


def search(text: str, *, ws: str | None = None, past: bool = False, sensitive: bool = False,
           tag: str | None = None, category: str | None = None, limit: int = 50) -> dict:
    root = config.get_root()
    levels = _search_levels(root, ws)
    conn = db.connect()
    try:
        db.ensure_fresh(conn, root)
        raw_hits = db.query(conn, text, levels=levels, past=past, sensitive=sensitive,
                            tag=tag, category=category, limit=limit)
    finally:
        conn.close()
    hits = []
    for h in raw_hits:
        if db.recheck(h, root):
            h["rel"] = _rel(root, h["file"])
            hits.append(h)
        else:
            _reindex(root, Path(h["file"]), force=True)
    lines = [f"{h['rel']}:{h['line_no']}: {h['raw']}" for h in hits]
    return {"ok": True, "method": "sqlite", "hits": hits,
            "message": "\n".join(lines) if lines else "No matches."}
