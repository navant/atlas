"""AI Toolkit: skills, rules, hooks and evals shared between AI tools.

Each item lives in <level>/AI-Toolkit/<kind>/<name>/, with one subfolder per tool convention
(claude-code/, codex/, ...) and a toolkit.json that lists them. Atlas only reads and writes inside
the memory root. Converting an item for another tool, and writing it into that tool's own folders,
is the AI's job, after the user says yes.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
import hashlib
import json
import os
import re
import shutil
import stat

from atlas_cli import config, files, scan
from atlas_cli.config import AtlasError

KINDS: tuple[str, ...] = ("skills", "rules", "commands", "hooks", "mcp", "evals", "other")
MAIN_FILE: dict[str, str] = {"skills": "SKILL.md", "rules": "rule.md", "commands": "command.md", "hooks": "hook.md",
                             "mcp": "server.json", "evals": "eval.md", "other": "item.md"}
UNSET = "<set in target>"  # what a key or token in an MCP server becomes in the toolkit
FOLDER = "AI-Toolkit"
_NAME = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
_CONVENTIONS = Path(__file__).parent / "templates" / "toolkit_conventions.json"
TEXT_SUFFIXES = {".md", ".markdown", ".txt"}
# Settings and data files hold values, not code: they get the full secret check too.
CONFIG_SUFFIXES = {".env", ".ini", ".cfg", ".conf", ".toml", ".yaml", ".yml", ".json", ".properties"}
MAX_ITEM_BYTES = 1024 * 1024
MAX_ITEM_FILES = 50
_SKIP_DIRS = {".git", ".atlas"}


# ---------------------------------------------------------------- basics

@lru_cache(maxsize=1)
def _load_conventions() -> tuple:
    return tuple(json.loads(_CONVENTIONS.read_text(encoding="utf-8")))


def conventions() -> list[dict]:
    return list(_load_conventions())


def convention(tool_id: str) -> dict:
    return _convention(tool_id)


def _convention(tool_id: str) -> dict:
    for c in _load_conventions():
        if c["id"] == tool_id:
            return c
    known = ", ".join(c["id"] for c in _load_conventions())
    raise AtlasError("bad_convention", f"Unknown tool or convention '{tool_id}'. Known: {known}.")


def tool_home() -> Path:
    env = os.environ.get("ATLAS_TOOL_HOME")
    return Path(env) if env else Path.home()


def check_name(name: str, what: str) -> str:
    if not isinstance(name, str) or not _NAME.match(name):
        raise AtlasError("bad_name", f"'{name}' is not a valid {what} name. Use lowercase letters, digits "
                                     "and hyphens, starting with a letter or digit, at most 64 characters.")
    return name


def check_kind(kind: str) -> str:
    if kind not in KINDS:
        raise AtlasError("bad_kind", f"Unknown kind '{kind}'. Use one of: {', '.join(KINDS)}.")
    return kind


def toolkit_dir(level_dir: Path) -> Path:
    return Path(level_dir) / FOLDER


def item_dir(level_dir: Path, kind: str, name: str) -> Path:
    return toolkit_dir(level_dir) / check_kind(kind) / check_name(name, "item")


def tree_hash(folder: Path) -> str:
    """sha256 over every regular file's relative path and bytes, in a fixed order."""
    folder = Path(folder)
    h = hashlib.sha256()
    found = []
    for dirpath, dirnames, filenames in os.walk(folder):
        dirnames.sort()
        for fn in filenames:
            p = Path(dirpath) / fn
            if p.is_file() and not p.is_symlink():
                found.append((p.relative_to(folder).as_posix(), p))
    for rel, p in sorted(found):
        h.update(rel.encode("utf-8") + b"\0" + p.read_bytes() + b"\0")
    return h.hexdigest()


def found_hash(found: dict[str, bytes]) -> str:
    """The same hash tree_hash gives for a folder holding exactly these files."""
    h = hashlib.sha256()
    for rel in sorted(found):
        h.update(rel.encode("utf-8") + b"\0" + found[rel] + b"\0")
    return h.hexdigest()


# ---------------------------------------------------------------- file checks

def collect(src: Path) -> dict[str, bytes]:
    """The files of one item: relative posix path -> bytes. Symlinks are skipped, never followed."""
    src = Path(src)
    if not src.exists():
        raise AtlasError("bad_path", f"{src} does not exist.")
    src = src.resolve()
    out: dict[str, bytes] = {}
    total = 0

    def take(p: Path, rel: str) -> None:
        nonlocal total
        if len(out) >= MAX_ITEM_FILES:
            raise AtlasError("too_big", f"{src.name} has more than {MAX_ITEM_FILES} files. Register a smaller item.")
        data = p.read_bytes()
        total += len(data)
        if total > MAX_ITEM_BYTES:
            raise AtlasError("too_big", f"{src.name} is over 1 MB. Register a smaller item.")
        out[rel] = data

    if src.is_file():
        take(src, src.name)
        return out
    for dirpath, dirnames, filenames in os.walk(src):
        here = Path(dirpath)
        dirnames[:] = sorted(d for d in dirnames if d not in _SKIP_DIRS and not (here / d).is_symlink())
        for fn in sorted(filenames):
            p = here / fn
            if p.is_symlink() or not p.is_file():
                continue
            take(p, p.relative_to(src).as_posix())
    return out


def check_files(found: dict[str, bytes]) -> None:
    """Refuse binary files and secrets. Markdown and text get the full check, code and data only
    known key formats. A hit names the file and line, never the value."""
    for rel, data in found.items():
        try:
            if b"\0" in data:
                raise UnicodeDecodeError("utf-8", data, 0, 1, "nul byte")
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            raise AtlasError("binary_file", f"{rel} is a binary file. The toolkit takes text files only.")
        name = Path(rel).name.lower()
        suffix = Path(rel).suffix.lower()
        full = (suffix in TEXT_SUFFIXES or suffix in CONFIG_SUFFIXES or not suffix
                or name.startswith(".env") or name.startswith("credentials"))
        hits = scan.find_secrets(text) if full else scan.find_known_keys(text)
        if hits:
            f = hits[0]
            line = text.count("\n", 0, f.start) + 1
            raise AtlasError("secret_detected",
                             f"{rel}:{line} looks like it contains a secret ({f.kind}). Nothing was written. "
                             "Remove it and keep the value in your password manager.")


# ---------------------------------------------------------------- items

def _manifest_path(item: Path) -> Path:
    return item / "toolkit.json"


def read_manifest(item: Path) -> dict | None:
    p = _manifest_path(item)
    if not p.is_file():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _write_manifest(item: Path, data: dict) -> None:
    item.mkdir(parents=True, exist_ok=True)
    files.write_text(_manifest_path(item), json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def default_name(path: Path) -> str:
    """pdf-report from 'PDF Report/', '.../pdf-report/SKILL.md' or 'No_AI.md'."""
    path = Path(path)
    stem = path.parent.name if path.name.upper() == "SKILL.MD" else (path.name if path.is_dir() else path.stem)
    if stem.lower().endswith(".prompt"):  # Copilot's release.prompt.md
        stem = stem[:-7]
    name = re.sub(r"[\s_]+", "-", stem.strip().lower().lstrip("."))
    return re.sub(r"[^a-z0-9-]", "", name).strip("-")[:64]


def _shown_path(p: Path) -> str:
    try:
        return "~/" + p.resolve().relative_to(tool_home().resolve()).as_posix()
    except ValueError:
        return str(p)


def _levels(ws: str | None) -> tuple[Path, config.Target, list[tuple[str, Path]]]:
    """Root, the target level, and the levels to read: the target first, then Self."""
    root = config.get_root()
    target = config.resolve_target(root, ws)
    levels = [(target.name, target.dir)]
    if target.type != "self":
        levels.append(("self", config.self_dir(root)))
    # Self is optional: with none, there is nothing to read there.
    return root, target, [(n, d) for n, d in levels if n != "self" or config.has_self(root)]


def _items_at(level_dir: Path, kind: str | None = None):
    base = toolkit_dir(level_dir)
    for k in ([kind] if kind else KINDS):
        d = base / k
        if not d.is_dir():
            continue
        for item in sorted(d.iterdir()):
            m = read_manifest(item) if item.is_dir() else None
            if m:
                yield k, item, m


def list_items(kind: str | None = None, ws: str | None = None) -> dict:
    if kind:
        check_kind(kind)
    _, _, levels = _levels(ws)
    seen: dict[tuple[str, str], dict] = {}
    for level, d in reversed(levels):  # Self first, so the workspace copy overwrites it
        for k, item, m in _items_at(d, kind):
            seen[(k, item.name)] = {"name": item.name, "kind": k, "description": m.get("description", ""),
                                    "origin": m.get("origin"), "conventions": sorted(m.get("conventions") or {}),
                                    "level": level, "path": str(item)}
    items = sorted(seen.values(), key=lambda i: (KINDS.index(i["kind"]), i["name"]))
    lines = [f"{i['kind']}/{i['name']}: {i['description'] or 'no description'} "
             f"[{', '.join(i['conventions'])}] ({i['level']})" for i in items]
    return {"ok": True, "items": items,
            "message": "\n".join(lines) if lines else "The AI Toolkit is empty. Register an item with: atlas ai register"}


def find_item(name: str, kind: str | None, ws: str | None) -> tuple[Path, dict]:
    if kind:
        check_kind(kind)
    _, _, levels = _levels(ws)
    for level, d in levels:
        hits = [(item, m) for k, item, m in _items_at(d, kind) if item.name == name]
        if len(hits) > 1:
            kinds = ", ".join(m.get("kind", "?") for _, m in hits)
            raise AtlasError("ambiguous", f"'{name}' is in more than one kind ({kinds}). Pass --kind.")
        if hits:
            return hits[0]
    raise AtlasError("item_missing", f"No AI Toolkit item '{name}'. See: atlas ai list")


_ID = re.compile(r"^([a-z0-9-]+):(" + "|".join(KINDS) + r"):(.+)$")


def _expand(pattern: str, from_path: str | None) -> list[Path]:
    if pattern.startswith("~/"):
        base, rest = tool_home(), pattern[2:]
    elif from_path:
        base, rest = Path(from_path).expanduser(), pattern
    else:
        return []
    if not any(ch in rest for ch in "*?["):
        p = base / rest
        return [p] if p.is_file() and not p.is_symlink() else []
    return sorted(p for p in base.glob(rest) if p.is_file() and not p.is_symlink())


def hook_text(name: str, tool: str, event: str, matcher: str, commands: list[str]) -> str:
    cmds = "\n".join(commands)
    return (f"# Hook: {name}\n\n- Event: {event}\n- Matcher: {matcher or '(any)'}\n- Tool: {tool}\n\n"
            f"## Command\n\n```\n{cmds}\n```\n\n## What it does\n\n"
            "(Say what this hook does before sharing it.)\n")


def _hook_name(event: str, commands: list[str]) -> str:
    first = commands[0].split()[0] if commands and commands[0].split() else "hook"
    base = Path(first.replace("\\", "/")).stem or "hook"
    name = re.sub(r"[^a-z0-9-]", "", re.sub(r"[\s_.]+", "-", f"{event}-{base}".lower())).strip("-")
    return name[:64] or "hook"


def _hook_candidates(conv: dict, warnings: list[str]) -> list[dict]:
    spec = conv.get("hooks") or {}
    if not spec.get("file") or spec.get("shape") != "claude-settings":
        return []
    paths = _expand(spec["file"], None)
    if not paths:
        return []
    p = paths[0]
    try:
        raw = p.read_text(encoding="utf-8")
        data = json.loads(raw) if raw.strip() else None
    except (OSError, ValueError):
        data = None
    if not isinstance(data, dict):
        warnings.append(f"{_shown_path(p)} is empty or not valid JSON, so its hooks were skipped.")
        return []
    out = []
    hooks = data.get("hooks") if isinstance(data.get("hooks"), dict) else {}
    for event, groups in hooks.items():
        if not isinstance(groups, list):
            continue
        for i, g in enumerate(groups):
            if not isinstance(g, dict):
                continue
            commands = [h["command"] for h in (g.get("hooks") or [])
                        if isinstance(h, dict) and isinstance(h.get("command"), str) and h["command"].strip()]
            if not commands:
                continue
            name = _hook_name(event, commands)
            matcher = str(g.get("matcher") or "")
            hook = {"event": event, "matcher": matcher, "command": commands[0], "commands": commands}
            text = hook_text(name, conv["tool"], event, matcher, commands)
            out.append({"id": f"{conv['id']}:hooks:{event}:{i}", "kind": "hooks", "name": name, "tool": conv["id"],
                        "path": _shown_path(p), "hook": hook, "found": {"hook.md": text.encode("utf-8")}})
    return out


def _read_settings(p: Path, shape: str):
    raw = p.read_text(encoding="utf-8")
    if not raw.strip():
        return None
    if shape == "toml":
        try:
            import tomllib
        except ImportError:  # Python 3.10
            return None
        return tomllib.loads(raw)
    return json.loads(raw)


_SECRET_WORD = re.compile(r"(?i)secret|token|passw|api[_-]?key|access[_-]?key|credential|auth")
_SECRET_QUERY = re.compile(r"(?i)([?&][^=&#]*(?:secret|token|passw|key|credential|auth)[^=&#]*=)[^&#]*")


def _clean_args(args: list) -> list:
    out, hide_next = [], False
    for a in args:
        if not isinstance(a, str):
            out.append(a)
            continue
        flag, eq, value = a.partition("=")
        if hide_next:
            out.append(UNSET)
        elif eq and flag.startswith("-") and _SECRET_WORD.search(flag):
            out.append(f"{flag}={UNSET}")
        elif scan.find_secrets(a):
            out.append(UNSET)
        else:
            out.append(_SECRET_QUERY.sub(lambda m: m.group(1) + UNSET, a))
        hide_next = a.startswith("-") and not eq and bool(_SECRET_WORD.search(a))
    return out


def mcp_server(server: dict) -> dict:
    """An MCP server entry with keys and tokens replaced by UNSET: every env, header and environment
    value, secret-looking args (and the value after a --token style flag), and secret URL query values."""
    out = dict(server)
    for key in ("env", "headers", "environment"):
        if isinstance(out.get(key), dict):
            out[key] = {k: UNSET for k in out[key]}
    for key in ("args", "command"):
        if isinstance(out.get(key), list):
            out[key] = _clean_args(out[key])
    for key in ("url", "httpUrl", "serverUrl"):
        if isinstance(out.get(key), str):
            out[key] = _SECRET_QUERY.sub(lambda m: m.group(1) + UNSET, out[key])
    return out


def _mcp_candidates(conv: dict, warnings: list[str]) -> list[dict]:
    spec = conv.get("mcp") or {}
    if not spec.get("file") or not spec.get("key"):
        return []
    paths = _expand(spec["file"], None)
    if not paths:
        return []
    p = paths[0]
    try:
        data = _read_settings(p, spec.get("shape", "json"))
    except (OSError, ValueError):
        data = None
    if not isinstance(data, dict):
        warnings.append(f"{_shown_path(p)} is empty or could not be read, so its MCP servers were skipped.")
        return []
    servers = data.get(spec["key"])
    out = []
    for raw_name, server in (servers.items() if isinstance(servers, dict) else []):
        if not isinstance(server, dict):
            continue
        name = re.sub(r"[^a-z0-9-]", "", re.sub(r"[\s_.]+", "-", str(raw_name).lower())).strip("-")[:64] or "server"
        body = {"name": str(raw_name), "tool": conv["tool"], "server": mcp_server(server)}
        out.append({"id": f"{conv['id']}:mcp:{name}", "kind": "mcp", "name": name, "tool": conv["id"],
                    "path": _shown_path(p), "hook": None,
                    "found": {"server.json": (json.dumps(body, indent=2) + "\n").encode("utf-8")}})
    return out


def _candidates(tool: str | None, from_path: str | None, warnings: list[str]) -> list[dict]:
    convs = [_convention(tool)] if tool else [c for c in _load_conventions() if c["id"] != "generic"]
    out: list[dict] = []
    for conv in convs:
        ids: set[str] = set()
        for kind in KINDS:
            spec = conv.get(kind) or {}
            if kind == "hooks":
                out += _hook_candidates(conv, warnings)
                continue
            if kind == "mcp":
                out += _mcp_candidates(conv, warnings)
                continue
            for pattern in spec.get("paths") or []:
                for p in _expand(pattern, from_path):
                    item = p.parent if kind == "skills" else p
                    name = default_name(item if kind == "skills" else p) or "item"
                    cid, n = f"{conv['id']}:{kind}:{name}", 1
                    while cid in ids:
                        n += 1
                        cid = f"{conv['id']}:{kind}:{name}-{n}"
                    ids.add(cid)
                    out.append({"id": cid, "kind": kind, "name": cid.split(":", 2)[2], "tool": conv["id"],
                                "path": _shown_path(item), "source": item, "hook": None})
    return out


def _status(levels: list[tuple[str, Path]], c: dict, warnings: list[str]) -> str:
    try:
        found = c["found"] if "found" in c else collect(c["source"])
    except AtlasError as e:
        warnings.append(f"{c['path']}: {e.message}")
        return "skipped"
    except OSError as e:
        warnings.append(f"{c['path']}: could not read {e.filename or 'a file'} ({e.strerror or e}).")
        return "skipped"
    for _, d in levels:
        m = read_manifest(toolkit_dir(d) / c["kind"] / c["name"])
        if m:
            entry = (m.get("conventions") or {}).get(c["tool"])
            if not entry:
                return "new"
            seen = entry.get("source_sha256") or entry.get("sha256")
            return "registered" if seen == found_hash(found) else "changed"
    return "new"


def discover(tool: str | None = None, from_path: str | None = None, ws: str | None = None) -> dict:
    """What this machine's AI tools have that could go into the toolkit. Writes nothing."""
    _, _, levels = _levels(ws)
    warnings: list[str] = []
    cands = _candidates(tool, from_path, warnings)
    rows = []
    for c in cands:
        st = _status(levels, c, warnings)
        if st != "skipped":
            rows.append({"id": c["id"], "kind": c["kind"], "name": c["name"], "tool": c["tool"],
                         "path": c["path"], "status": st})
    lines = [f"{r['id']}  {r['status']}  {r['path']}" for r in rows] or ["Nothing found to register."]
    lines += [f"warning: {w}" for w in warnings]
    return {"ok": True, "candidates": rows, "warnings": warnings, "message": "\n".join(lines)}


def resolve_id(item_id: str, from_path: str | None) -> dict:
    m = _ID.match(item_id or "")
    if not m:
        raise AtlasError("bad_id", f"'{item_id}' is not a discover id.")
    for c in _candidates(m.group(1), from_path, []):
        if c["id"] == item_id:
            return {"kind": c["kind"], "tool": c["tool"], "name": c["name"], "path": c.get("source"),
                    "hook": c.get("hook"), "found": c.get("found")}
    raise AtlasError("bad_id", f"No item with id '{item_id}' was found. Run: atlas ai discover")


def _extra_files(paths: list[str], from_path: str | None) -> dict[str, bytes]:
    allowed = [tool_home().resolve()] + ([Path(from_path).expanduser().resolve()] if from_path else [])
    out: dict[str, bytes] = {}
    for raw in paths:
        p = Path(raw).expanduser()
        rp = p.resolve()
        if p.is_symlink() or not p.is_file() or not any(rp == a or a in rp.parents for a in allowed):
            raise AtlasError("bad_path", f"{raw} must be a regular file in your home folder or the project folder.")
        if p.name in out:
            raise AtlasError("bad_path", f"Two extra files are both named {p.name}.")
        out[p.name] = p.read_bytes()
    return out


def register(source: str | None, kind: str, *, name: str | None = None, tool: str | None = None,
             convention: str | None = None, description: str | None = None, with_files: list[str] | None = None,
             text: str | None = None, ws: str | None = None, update: bool = False, share: bool = False,
             from_path: str | None = None) -> dict:
    """Copy one item into <level>/AI-Toolkit/<kind>/<name>/<convention>/ and record it in toolkit.json."""
    from atlas_cli import memory

    check_kind(kind)
    root, target, _ = _levels(ws)
    config.need_self(root, target)
    conv = convention or tool
    source_path: Path | None = None
    hook = None
    if source and _ID.match(source) and not Path(source).expanduser().exists():
        r = resolve_id(source, from_path)
        if r["kind"] != kind:
            raise AtlasError("bad_arguments", f"{source} is a {r['kind']} item, not {kind}.")
        conv = conv or r["tool"]
        name = name or r["name"]
        hook = r["hook"]
        if r["found"] is not None:
            found = dict(r["found"])
        else:
            source_path = Path(r["path"])
            found = collect(source_path)
    elif text is not None:
        if not text.strip():
            raise AtlasError("no_content", "Nothing to register: the text is empty.")
        if not name:
            raise AtlasError("bad_arguments", "Give --name when registering text.")
        found = {MAIN_FILE[kind]: text.replace("\r\n", "\n").encode("utf-8")}
    elif source:
        source_path = Path(source).expanduser()
        found = collect(source_path)
        name = name or default_name(source_path)
    else:
        raise AtlasError("bad_arguments", "Give a file or folder to register, or --text.")
    if not conv:
        raise AtlasError("bad_arguments", "Say which tool this comes from: --tool <id> (or --convention <id>).")
    _convention(conv)
    check_name(name, "item")
    source_hash = found_hash(found)
    if with_files:
        for rel, data in _extra_files(with_files, from_path).items():
            if rel in found:
                raise AtlasError("bad_path", f"{rel} is already part of this item.")
            found[rel] = data
    if len(found) > MAX_ITEM_FILES or sum(map(len, found.values())) > MAX_ITEM_BYTES:
        raise AtlasError("too_big", f"{name} is over 1 MB or {MAX_ITEM_FILES} files. Register a smaller item.")
    check_files(found)
    if target.type == "team":
        for rel, data in list(found.items()):
            checked = memory.team_guard(root, target, data.decode("utf-8"), share)
            if Path(rel).suffix.lower() in TEXT_SUFFIXES:  # code and data stay byte for byte
                found[rel] = checked.encode("utf-8")

    item = item_dir(target.dir, kind, name)
    sub = item / conv
    manifest = read_manifest(item) or {"name": name, "kind": kind, "description": "", "origin": conv,
                                       "conventions": {}}
    status = "registered"
    if conv in manifest["conventions"] or sub.exists():
        if not update:
            raise AtlasError("item_exists", f"{kind}/{name} already has a {conv} version. "
                                            "Pass --update to replace it (the old one is kept in Archive).")
        status = "updated"
    stage = item / f".{conv}.staging"
    try:
        if stage.exists():
            shutil.rmtree(stage)
        for rel, data in found.items():
            dest = stage / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
        if status == "updated" and sub.exists():
            keep = memory._unique(target.dir / "Archive" / "versions" / FOLDER / kind / name
                                  / f"{conv}-{files.today()}")
            keep.parent.mkdir(parents=True, exist_ok=True)
            sub.rename(keep)
        stage.rename(sub)
    except BaseException:
        shutil.rmtree(stage, ignore_errors=True)
        if read_manifest(item) is None:
            try:
                item.rmdir()
            except OSError:
                pass
        raise
    if status == "updated":
        files.history_append(memory._history_file(target), started=None, ended=files.today(),
                             file=f"{FOLDER}/{kind}/{name}/{conv}",
                             text=f"toolkit item updated, old version in {keep.relative_to(target.dir).as_posix()}"
                             if "keep" in locals() else "toolkit item updated",
                             reason="updated by user")
    entry: dict = {}
    if source_path is not None:
        entry["source_path"] = _shown_path(source_path)
    entry.update({"registered": files.today(), "sha256": tree_hash(sub), "source_sha256": source_hash,
                  "files": sorted(found)})
    if hook:
        entry.update({"event": hook["event"], "matcher": hook["matcher"], "command": hook["command"]})
    manifest["conventions"][conv] = entry
    if description:
        manifest["description"] = description
    _write_manifest(item, manifest)
    memory._reindex(root, None)
    other = next(c["id"] for c in _load_conventions() if c["id"] not in (conv, "generic"))
    return files.with_next({"ok": True, "status": status, "kind": kind, "name": name, "convention": conv,
                            "path": str(sub), "files": sorted(found),
                            "message": f"{'Updated' if status == 'updated' else 'Registered'} {kind}/{name} ({conv}) "
                                       f"in {target.name}'s AI Toolkit."},
                           f"make a version for another tool (atlas ai migrate {name} --to {other}), "
                           f"or install it there (atlas ai install {name} --tool <tool>).")


# ---------------------------------------------------------------- migrate and install

def _texts(sub: Path) -> dict[str, str]:
    return {rel: data.decode("utf-8", errors="replace") for rel, data in collect(sub).items()}


def _kind_spec(tool_id: str, kind: str) -> dict:
    return _convention(tool_id).get(kind) or {}


def _migrate_entry(item: Path, m: dict, to: str, from_: str | None) -> dict:
    name, kind = item.name, m.get("kind")
    convs = m.get("conventions") or {}
    src = from_ or m.get("origin")
    if to in convs:
        return {"name": name, "kind": kind, "from": src, "to": to, "status": "exists"}
    if src not in convs:
        raise AtlasError("bad_convention", f"{kind}/{name} has no {src} version. It has: {', '.join(sorted(convs))}.")
    return {"name": name, "kind": kind, "from": src, "to": to, "status": "ready",
            "files": _texts(item / src),
            "from_convention": _kind_spec(src, kind).get("convention", ""),
            "to_convention": _kind_spec(to, kind).get("convention", ""),
            "save_with": f"atlas ai register <folder> --kind {kind} --name {name} --convention {to}"}


def migrate(name: str | None, to: str, *, from_: str | None = None, kind: str | None = None,
            ws: str | None = None) -> dict:
    """What the AI needs to turn an item into another tool's convention. Writes nothing."""
    _convention(to)
    if from_:
        _convention(from_)
    if name:
        item, m = find_item(name, kind, ws)
        entries = [_migrate_entry(item, m, to, from_)]
    else:
        entries = []
        for i in list_items(kind, ws)["items"]:
            item = Path(i["path"])
            m = read_manifest(item) or {}
            if to in (m.get("conventions") or {}):
                continue
            if from_ and from_ not in (m.get("conventions") or {}):
                continue
            entries.append(_migrate_entry(item, m, to, from_))
    ready = [e for e in entries if e["status"] == "ready"]
    lines = [f"{e['kind']}/{e['name']}: {e['from']} -> {e['to']}"
             + (" (already there)" if e["status"] == "exists" else "") for e in entries]
    if ready:
        lines.append("Convert each one using both conventions, show the user the result, and on a yes "
                     "save it with the save_with command.")
    return {"ok": True, "items": entries, "message": "\n".join(lines) or f"Every item already has a {to} version."}


def install(name: str, tool: str, *, kind: str | None = None, ws: str | None = None) -> dict:
    """One item in tool's convention, for the AI to write into that tool after the user says yes.
    Writes nothing."""
    _convention(tool)
    item, m = find_item(name, kind, ws)
    k = m.get("kind")
    convs = m.get("conventions") or {}
    if tool not in convs:
        return {"ok": True, "status": "missing_convention", "name": name, "kind": k, "available": sorted(convs),
                "message": f"{k}/{name} has no {tool} version yet (it has: {', '.join(sorted(convs))}). "
                           f"Run: atlas ai migrate {name} --to {tool}"}
    spec = _kind_spec(tool, k)
    where = spec.get("paths") or ([spec["file"]] if spec.get("file") else [])
    lines = []
    if k == "hooks" and convs[tool].get("command"):
        lines.append(f"Runs: {convs[tool]['command']}")
    if k == "mcp":
        lines.append(f"Merge the server into {spec.get('key') or 'the MCP list'} in {spec.get('file') or 'the tool settings'}, "
                     f"keeping every other server. Each {UNSET} is a key or token: ask the user to fill it in "
                     "themselves, never guess or copy one.")
    lines.append(f"{k}/{name} ({tool}): {len(convs[tool].get('files') or [])} files. "
                 f"Goes to: {', '.join(where) or 'see the convention text'}. "
                 "Show the user each file and where it goes, and write it only after a yes. "
                 "Add to an existing file (such as CLAUDE.md or AGENTS.md), never replace it, "
                 f"and put '{name}' where a path has *.")
    return {"ok": True, "status": "ready", "name": name, "kind": k, "convention": tool,
            "files": _texts(item / tool), "toolkit": m, "where": where,
            "convention_text": spec.get("convention", ""), "message": "\n".join(lines)}


# ---------------------------------------------------------------- move the old Skills/ folders

_MOVE_RECORD = "move-skills.json"
_JUNK = {".DS_Store", "Thumbs.db", "desktop.ini"}


def _move_levels(ws: str | None) -> list[tuple[str, Path]]:
    root = config.get_root()
    if ws:
        t = config.resolve_target(root, ws)
        return [(t.name, t.dir)]
    levels = [("self", config.self_dir(root))] if config.has_self(root) else []
    levels += [(w.name, w.path) for w in config.load_workspaces(root) if w.type == "personal"]
    return levels


def _swap_folder(old: str, new: str) -> bool:
    root = config.get_root()
    data = config.read_atlas(root)
    folders = data.get("folders") or []
    if old not in folders or new in folders:
        return False
    data["folders"] = [new if f == old else f for f in folders]
    config.write_atlas(root, data)
    return True


def _writable(p: Path) -> None:
    """Clear the read-only mark (the Windows attribute, or missing write bits) so p can be removed."""
    try:
        os.chmod(p, stat.S_IMODE(p.stat().st_mode) | stat.S_IWRITE | (stat.S_IEXEC if p.is_dir() else 0))
    except OSError:
        pass


def _remove_empty(folder: Path) -> str | None:
    """Remove an empty folder, read-only or not. Returns why it failed, or None when it is gone."""
    for attempt in (1, 2):
        try:
            folder.rmdir()
            return None
        except FileNotFoundError:
            return None
        except OSError as e:
            if attempt == 2:
                return e.strerror or str(e)
            _writable(folder)
    return None


def _skill_description(skill_md: Path) -> str:
    try:
        meta, _ = files.split_front_matter(files.read_text(skill_md)[0])
    except (AtlasError, OSError):
        return ""
    return str(meta.get("description") or "")


def _undo_moves(levels: list[tuple[str, Path]]) -> dict:
    restored = []
    for level, d in levels:
        rec_path = d / ".atlas" / _MOVE_RECORD
        if not rec_path.is_file():
            continue
        rec = json.loads(rec_path.read_text(encoding="utf-8"))
        for name in rec.get("moved") or []:
            item = toolkit_dir(d) / "skills" / name
            back = d / "Skills" / name
            if (item / "generic").is_dir() and not back.exists():
                back.parent.mkdir(parents=True, exist_ok=True)
                (item / "generic").rename(back)
                m = read_manifest(item) or {}
                others = {k: v for k, v in (m.get("conventions") or {}).items() if k != "generic"}
                if others:  # versions added after the move stay in the toolkit
                    m["conventions"] = others
                    if m.get("origin") == "generic":
                        m["origin"] = sorted(others)[0]
                    _write_manifest(item, m)
                else:
                    _manifest_path(item).unlink(missing_ok=True)
                    try:
                        item.rmdir()
                    except OSError:
                        pass
                restored.append({"level": level, "name": name})
        if rec.get("emptied") and not (d / "Skills").exists():
            (d / "Skills").mkdir()
            restored.append({"level": level, "name": "(empty Skills/)"})
        if rec.get("folders_changed"):
            _swap_folder("AI-Toolkit", "Skills")
        rec_path.unlink()
    msg = "\n".join(f"Moved back {r['level']}/Skills/{r['name']}" for r in restored) or "Nothing to undo."
    return {"ok": True, "moves": [], "skipped": [], "restored": restored, "applied": True, "message": msg}


def move_skills(*, ws: str | None = None, apply: bool = False, undo: bool = False) -> dict:
    """Move each <level>/Skills/<name>/ to <level>/AI-Toolkit/skills/<name>/generic/. Plan only unless apply."""
    levels = _move_levels(ws)
    if undo:
        return _undo_moves(levels)
    moves, skipped, emptied, left = [], [], [], []
    for level, d in levels:
        old = d / "Skills"
        if not old.is_dir() or old.is_symlink():
            continue
        if all(p.name in _JUNK for p in old.iterdir()):
            emptied.append(level)
            continue
        for child in sorted(p for p in old.iterdir() if p.is_dir() and not p.is_symlink()):
            if not _NAME.match(child.name):
                skipped.append({"level": level, "name": child.name, "reason": "bad_name"})
            elif (toolkit_dir(d) / "skills" / child.name).exists():
                skipped.append({"level": level, "name": child.name, "reason": "exists"})
            else:
                moves.append({"level": level, "name": child.name, "from": str(child),
                              "to": (toolkit_dir(d) / "skills" / child.name / "generic").as_posix(), "_dir": d})
    level_dirs = dict(levels)
    if apply and (moves or emptied):
        folders_changed = _swap_folder("Skills", "AI-Toolkit")
        by_level: dict[str, list] = {lv: [level_dirs[lv], []] for lv in emptied}
        for mv in moves:
            d = mv["_dir"]
            item = toolkit_dir(d) / "skills" / mv["name"]
            item.mkdir(parents=True, exist_ok=True)
            Path(mv["from"]).rename(item / "generic")
            sub = item / "generic"
            _write_manifest(item, {"name": mv["name"], "kind": "skills",
                                   "description": _skill_description(sub / "SKILL.md"), "origin": "generic",
                                   "conventions": {"generic": {"moved_from": f"Skills/{mv['name']}",
                                                               "registered": files.today(), "sha256": tree_hash(sub),
                                                               "files": sorted(collect(sub))}}})
            by_level.setdefault(mv["level"], [d, []])[1].append(mv["name"])
        for i, (level, (d, names)) in enumerate(by_level.items()):
            if level in emptied:
                _writable(d / "Skills")  # on macOS and Linux a file is removed through its folder
                for junk in (d / "Skills").iterdir():
                    _writable(junk)  # desktop.ini is often read-only
                    try:
                        junk.unlink()
                    except OSError:
                        pass  # the folder then stays and is reported as left below
            old = d / "Skills"
            if old.is_dir() and (level in emptied or not any(old.iterdir())):
                why = "a file in it could not be removed" if any(old.iterdir()) else _remove_empty(old)
                if why:
                    left.append(level)
                    skipped.append({"level": level, "name": "Skills/", "reason": why})
            for k in KINDS:
                (toolkit_dir(d) / k).mkdir(parents=True, exist_ok=True)
            rec_path = d / ".atlas" / _MOVE_RECORD
            rec = json.loads(rec_path.read_text(encoding="utf-8")) if rec_path.is_file() else {"moved": []}
            rec.update({"date": files.today(), "moved": rec["moved"] + names,
                        "emptied": rec.get("emptied", False) or level in emptied,
                        "folders_changed": rec.get("folders_changed", False) or (folders_changed and i == 0)})
            rec_path.parent.mkdir(parents=True, exist_ok=True)
            files.write_text(rec_path, json.dumps(rec, indent=2) + "\n")
    for mv in moves:
        mv.pop("_dir", None)
    lines = [f"{'Moved' if apply else 'Would move'} {m['level']}/Skills/{m['name']} to AI-Toolkit/skills/{m['name']}/generic"
             for m in moves]
    lines += [f"Skipped {s['level']}/Skills/{s['name']}: {s['reason']}" for s in skipped if s["name"] != "Skills/"]
    lines += [f"{'Renamed' if apply else 'Would rename'} the empty {lv}/Skills/ to AI-Toolkit/"
              for lv in emptied if lv not in left]
    lines += [f"Could not remove the empty {s['level']}/Skills/ ({s['reason']}). AI-Toolkit/ is ready; "
              "close any app using that folder, then run this again or remove it by hand."
              for s in skipped if s["name"] == "Skills/"]
    if (moves or emptied) and not apply:
        lines.append("Nothing moved yet. Run again with --apply.")
    return {"ok": True, "moves": moves, "skipped": skipped, "emptied": emptied, "left": left,
            "applied": bool(apply and (moves or emptied)),
            "message": "\n".join(lines) or "No Skills/ folders left to move."}
