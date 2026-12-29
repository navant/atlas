"""Memory operations: setup and workspaces, file reads and writes, search, archive, graph queries.

Each public function returns a dict with `ok` and `message`. The CLI and MCP server call these.
"""
from __future__ import annotations

from pathlib import Path
import datetime
import fnmatch
import functools
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata

from atlas_cli import config, files, index, scan
from atlas_cli.config import AtlasError


# ================================================================ commands

TEMPLATES = Path(__file__).parent / "templates"
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
RESERVED_NAMES = {"self", "me"}
WS_FIXED = ["AGENTS.md", "memory.md", "Archive/history.md", ".atlas"]
SELF_FIXED = ["AGENTS.md", "me.md", "memory.md", "Archive/history.md", ".atlas"]
NOTE_TYPES = ("memory", "project", "area", "person", "event", "topic")
PAGE_TYPES = ("person", "event", "topic")  # pages that get their own folder (atlas.json "places") and link hints


# ================================================================ git history (optional)

GIT_WAIT = 10          # seconds for one commit after a write
GIT_FIRST_WAIT = 300   # the first commit reads every file
_GIT_OLD_LOCK = 300    # a lock older than this was left by a git that died
_GIT_RULES = "*\n!*/\n!*.[mM][dD]\n!atlas.json\n!workspace.json\n.*/\n"  # tracked: Markdown and settings, no dot folders
_GIT_LINK = "160000"   # the mode git gives a repo inside the repo
_git_depth = 0


def _git_exe() -> str | None:
    exe = shutil.which("git")
    if exe and sys.platform == "darwin":
        # macOS ships a git placeholder that opens an install window; it sits next to xcode-select
        xcode = shutil.which("xcode-select")
        if xcode and Path(xcode).parent == Path(exe).parent:
            if subprocess.run([xcode, "-p"], capture_output=True, stdin=subprocess.DEVNULL).returncode:
                return None
    return exe


def _git_install() -> str:
    return {"win32": "winget install Git.Git", "darwin": "brew install git"}.get(sys.platform, "sudo apt install git")


def _git_dir(team: str | None = None) -> Path:
    return config.local_dir() / "git" / (f"team-{team}.git" if team else "memory.git")


def _git_settings() -> dict:
    g = config.read_config().get("git")
    return {"enabled": bool(isinstance(g, dict) and g.get("enabled")),
            "teams": list(g.get("teams") or []) if isinstance(g, dict) else []}


def git_state(root: Path) -> dict:
    return {"installed": _git_exe() is not None, **_git_settings(), "path": str(_git_dir())}


def _git_status_line(g: dict) -> str:
    if g["enabled"] or g["teams"]:
        if not g["installed"]:
            return f"Git history: on, but git is not installed here. Install it with: {_git_install()}"
        return f"Git history: on, kept on this computer only ({_git_dir().parent}). Read it with: atlas admin git --log"
    if not g["installed"]:
        return f"Git history: off (optional). It needs git: {_git_install()}"
    return "Git history: off (optional). See what it would do: atlas admin git"


def _git_repo_for(root: Path, target: config.Target) -> tuple[Path, Path, str | None]:
    """The repo that covers a level: (git folder, tracked folder, team name when it has its own)."""
    if target.type == "team" and not _inside(_real(target.dir), _real(root)):
        return _git_dir(target.name), target.dir, target.name
    return _git_dir(), root, None


def _git(gitdir: Path, base: Path, *args: str, wait: float = GIT_WAIT) -> subprocess.CompletedProcess:
    """Run git on Atlas's own repo. The user's signing, hooks and line ending settings are kept out of it."""
    opts = {"commit.gpgsign": "false", "log.showSignature": "false", "core.hooksPath": str(gitdir / "no-hooks"),
            "core.autocrlf": "false", "core.safecrlf": "false", "core.fsmonitor": "false", "core.quotepath": "false",
            "core.longpaths": "true", "advice.addEmbeddedRepo": "false", "init.defaultBranch": "main"}
    cmd = [_git_exe() or "git", *(x for k, v in opts.items() for x in ("-c", f"{k}={v}")),
           "--literal-pathspecs", f"--git-dir={gitdir}", f"--work-tree={base}", *args]
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_TERMINAL_PROMPT="0", LC_ALL="C")
    # stdin is closed: in the MCP server it carries the protocol
    return subprocess.run(cmd, cwd=base, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=wait,
                          encoding="utf-8", errors="replace",
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def _git_walk(base: Path) -> tuple[int, list[str]]:
    """How many files the history would track, and the git repos inside the folder, which it skips."""
    count, inner = 0, []
    for d, dirs, names in os.walk(base):
        if Path(d) != base and (".git" in dirs or ".git" in names):
            inner.append(Path(d).relative_to(base).as_posix())
            dirs[:] = []
            continue
        dirs[:] = [x for x in dirs if not x.startswith(".")]
        count += sum(n.lower().endswith(".md") or n in ("atlas.json", "workspace.json") for n in names)
    return count, inner


def _git_rules(gitdir: Path, base: Path) -> None:
    skip = "".join("/" + re.sub(r"([\\*?\[\]])", r"\\\1", rel) + "/\n" for rel in _git_walk(base)[1])
    (gitdir / "info").mkdir(parents=True, exist_ok=True)
    (gitdir / "info" / "exclude").write_text(_GIT_RULES + skip, encoding="utf-8", newline="\n")


def _git_clear_old_locks(gitdir: Path) -> None:
    for f in [gitdir / "index.lock", gitdir / "HEAD.lock", *(gitdir / "refs").rglob("*.lock")]:
        try:
            if time.time() - f.stat().st_mtime > _GIT_OLD_LOCK:
                f.unlink()
        except OSError:
            pass


def _git_commit(gitdir: Path, base: Path, message: str, own=None, wait: float = GIT_WAIT) -> str | None:
    """Commit every tracked change. own(path) says which files the write itself touched. Returns a problem or None."""
    end = time.monotonic() + wait

    def run(*args: str) -> subprocess.CompletedProcess:
        for tries in range(4):
            r = _git(gitdir, base, *args, wait=max(0.1, end - time.monotonic()))
            if not r.returncode or ".lock" not in r.stderr or tries == 3:
                return r
            time.sleep(0.3)  # another Atlas is committing

    def staged() -> list[tuple[str, str]]:
        parts = run("diff", "--cached", "--raw", "--no-renames", "-z").stdout.split("\0")
        return [(meta.split(" ")[1], name) for meta, name in zip(parts[::2], parts[1::2])]

    try:
        _git_clear_old_locks(gitdir)
        r = run("add", "-A")
        changed = staged()
        links = [n for mode, n in changed if mode == _GIT_LINK]
        if links or (r.returncode and ".lock" not in r.stderr):  # a git repo appeared inside the folder: skip it
            _git_rules(gitdir, base)
            if links:
                run("rm", "--cached", "-q", "-f", "--", *links)
            r = run("add", "-A")
            changed = staged()
        if not r.returncode and changed:
            others = sum(not own(n) for _, n in changed) if own else 0
            if others:
                message += f" (+{others} other changed file{'' if others == 1 else 's'})"
            who = run("config", "--get-regexp", r"^user\.(name|email)$").stdout.lower()
            ident = [] if "user.name " in who and "user.email " in who else [
                "-c", "user.name=Atlas", "-c", "user.email=atlas@localhost"]
            r = run(*ident, "commit", "-q", "-m", message)
    except subprocess.TimeoutExpired:
        return f"git took longer than {wait:g} seconds"
    except OSError as e:
        return f"git could not run ({type(e).__name__})"
    if r.returncode:
        return ((r.stderr or r.stdout).strip().split("\n") or [""])[0] or f"git stopped with code {r.returncode}"
    return None


def _git_record(verb: str, args: tuple, kw: dict, r: dict, every: bool) -> str | None:
    on = _git_settings()
    if not (on["enabled"] or on["teams"]) or not _git_exe():
        return None
    root = config.get_root()
    what = str(args[0] if args else kw.get("path") or kw.get("name") or kw.get("date") or "").replace("\\", "/").strip("/")
    if every or verb == "create" and "name" in r or not what:  # not tied to one file in one level
        label = what or (files.today() if every else "self")
        repos = [(_git_dir(), root)] if on["enabled"] else []
        if every:
            repos += [(_git_dir(w.name), w.path) for w in config.load_workspaces(root)
                      if w.name in on["teams"] and w.path.exists()]
        touched = Path(r["path"]) if r.get("path") and not every else None
    else:
        target = config.resolve_target(root, kw.get("ws"))
        gitdir, base, team = _git_repo_for(root, target)
        repos = [(gitdir, base)] if (team in on["teams"] if team else on["enabled"]) else []
        touched = Path(r["path"]) if r.get("path") else target.dir / what
        label = f"{target.name}/{Path(os.path.relpath(_real(touched), _real(target.dir))).as_posix()}"
    problems = []
    for gitdir, base in repos:
        own = None
        if touched is not None:
            mine = unicodedata.normalize("NFC", Path(os.path.relpath(_real(touched), _real(base))).as_posix())

            def own(name: str, mine=mine) -> bool:
                n = unicodedata.normalize("NFC", name)
                return (n == mine or n.startswith(mine + "/") or "/Archive/" in f"/{n}"
                        or (n == "atlas.json" and "name" in r))
        why = _git_commit(gitdir, base, f"atlas: {verb} {label}", own)
        if why:
            problems.append(why)
    return "; ".join(problems) or None


def _tracked(verb: str, every: bool = False):
    """Commit to the git history after a write, once for the outermost call. A git problem is only a warning."""
    def wrap(fn):
        @functools.wraps(fn)
        def run(*args, **kw):
            global _git_depth
            _git_depth += 1
            try:
                r = fn(*args, **kw)
            finally:
                _git_depth -= 1
            if _git_depth or kw.get("preview") or kw.get("dry_run"):
                return r
            try:
                why = _git_record(verb, args, kw, r, every)
            except Exception as e:  # the write is done: never fail it here
                why = f"{type(e).__name__}: {e}"
            if why:
                r["warning"] = f"Saved, but the git history was not updated: {why}. The next write picks it up."
                r["message"] = (r.get("message") or "").rstrip() + "\nWarning: " + r["warning"]
            return r
        return run
    return wrap


def git_setup(ws: str | None = None, *, apply: bool = False, off: bool = False) -> dict:
    """Show what git history would do, turn it on (apply) or turn it off (the history stays)."""
    if apply and off:
        raise AtlasError("bad_arguments", "Pick one of --apply and --off.")
    root = config.get_root()
    gitdir, base, team = _git_repo_for(root, config.resolve_target(root, ws)) if ws else (_git_dir(), root, None)
    cfg, on = config.read_config(), _git_settings()
    if off:
        if team:
            on["teams"] = [x for x in on["teams"] if x != team]
        else:
            on = {"enabled": False, "teams": []}
        cfg["git"] = on
        config.write_config(cfg)
        return {"ok": True, "status": "off", "path": str(gitdir),
                "message": f"Git history is off{f' for {team}' if team else ''}. What was recorded stays in {gitdir}."}
    if not _git_exe():
        raise AtlasError("no_git", f"Git is not installed on this computer. Install it with: {_git_install()}. "
                                   "Atlas works the same without it.")
    if not base.is_dir():
        raise AtlasError("not_set_up", f"The folder {base} does not exist.")
    count, inner = _git_walk(base)
    r = {"ok": True, "folder": str(base), "path": str(gitdir), "files": count, "skipped_repos": inner}
    if not apply:
        is_on = team in on["teams"] if team else on["enabled"]
        r.update(status="on" if is_on else "preview", message="\n".join([
            f"Git history is {'on' if is_on else 'off'} for {base}.",
            f"It records {count} files (Markdown, atlas.json and workspace.json): one commit after each Atlas write.",
            f"The history is kept in {gitdir}. Nothing is added to your memory folder.",
            "It stays on this computer, is never pushed and is not a backup.",
            *([f"Skipped, they are git repos of their own: {', '.join(inner)}."] if inner else [])]))
        if is_on:
            return files.with_next(r, "read it: atlas admin git --log.")
        return files.with_next(r, f"turn it on: atlas admin git --apply{f' --ws {team}' if team else ''}.")
    known = (gitdir / "HEAD").exists()
    try:
        gitdir.mkdir(parents=True, exist_ok=True)
        made = _git(gitdir, base, "init", "-q", "--template=")
        why = made.stderr.strip() if made.returncode else None
        if not why:
            _git_rules(gitdir, base)
            why = _git_commit(gitdir, base, f"atlas: {'resume' if known else 'start'} tracking memory", wait=GIT_FIRST_WAIT)
    except (OSError, subprocess.TimeoutExpired) as e:
        why = f"{type(e).__name__}: {e}"
    if why:
        raise AtlasError("git_failed", f"Git history was not turned on: {why}")
    if team:
        on["teams"] = sorted({*on["teams"], team})
    else:
        on["enabled"] = True
    cfg["git"] = on
    config.write_config(cfg)
    r.update(status="on", message=f"Git history is on for {base}: {count} files, kept in {gitdir} on this computer only.")
    return files.with_next(r, "after your next change, read it: atlas admin git --log.")


def _plain(raw: str) -> str:
    """A line without its markers, to match a sensitive line with its older versions."""
    ln = files.parse_line(raw.strip())
    return " ".join((ln.text if ln else raw).replace("[sensitive]", " ").casefold().split())


def _git_changes(patch: str) -> list[dict]:
    """The added and removed lines per file, from a patch made with --no-prefix and no context."""
    out, header = [], True
    for x in patch.split("\n"):
        if x.startswith("diff --git "):
            out.append({"file": "", "added": [], "removed": []})
            header = True
        elif not out:
            continue
        elif x.startswith("@@"):
            header = False
        elif header:
            if x.startswith(("--- ", "+++ ")) and x[4:] != "/dev/null":
                out[-1]["file"] = x[4:].rstrip("\t").strip('"')
        elif x[:1] in ("+", "-"):
            out[-1]["added" if x[0] == "+" else "removed"].append(x[1:].rstrip("\r"))
    return [c for c in out if c["file"]]


def _hide_sensitive(root: Path, base: Path, entries: list[dict]) -> int:
    """Take [sensitive] lines, their older versions and sensitive files out of the changes."""
    conn = index.connect()
    try:
        index.ensure_fresh(conn, root)
        secret = {_plain(x) for (x,) in conn.execute("select raw from lines where sensitive=1")}
        whole = {Path(os.path.relpath(_real(x), _real(base))).as_posix()
                 for (x,) in conn.execute("select path from files where sensitive=1")}
    finally:
        conn.close()
    changes = [c for e in entries for c in e["changes"]]
    for c in changes:
        for x in c["added"] + c["removed"]:
            if "[sensitive]" in x:
                secret.add(_plain(x))
            elif re.match(r"sensitive:\s*[\"']?(true|yes|on)\b", x, re.I):
                whole.add(c["file"])
    secret.discard("")
    hidden = 0
    for c in changes:
        for side in ("added", "removed"):
            keep = [] if c["file"] in whole else [x for x in c[side] if _plain(x) not in secret]
            hidden += len(c[side]) - len(keep)
            c[side] = keep
    return hidden


def git_log(path: str | None = None, *, ws: str | None = None, diff: bool = False, sensitive: bool = False,
            limit: int = 20) -> dict:
    """The recorded changes, newest first, for one file or for everything this level may see."""
    root = config.get_root()
    target = config.resolve_target(root, ws)
    gitdir, base, _ = _git_repo_for(root, target)
    if not (gitdir / "HEAD").exists():
        raise AtlasError("git_off", "There is no git history here yet. See what it would do: atlas admin git")
    if not _git_exe():
        raise AtlasError("no_git", f"Git is not installed on this computer. Install it with: {_git_install()}")
    if path:
        where = _target_path(root, config.need_self(root, target), path)
    else:  # Self sees every level, a workspace only itself
        where = base if target.type == "self" else target.dir
    rel = Path(os.path.relpath(_real(where), _real(base))).as_posix()
    args = ["log", f"--max-count={max(1, limit)}", "--date=format:%Y-%m-%d %H:%M", "--format=%x1e%h%x1f%ad%x1f%s"]
    if diff:
        args += ["-p", "-U0", "--no-prefix", "--no-color", "--no-ext-diff", "--no-textconv", "--no-renames"]
    try:
        got = _git(gitdir, base, *args, "--", rel, wait=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise AtlasError("git_failed", f"Git could not read the history: {type(e).__name__}") from None
    if got.returncode:
        raise AtlasError("git_failed", f"Git could not read the history: {got.stderr.strip()}")
    entries = []
    for part in re.split(r"^\x1e", got.stdout, flags=re.M)[1:]:
        head, _, patch = part.partition("\n")
        commit, date, message = head.split("\x1f", 2)
        entries.append({"commit": commit, "date": date, "message": message})
        if diff:
            entries[-1]["changes"] = _git_changes(patch)
    hidden = _hide_sensitive(root, base, entries) if diff and not sensitive else 0
    out = []
    for e in entries:
        out.append(f"{e['date']}  {e['commit']}  {e['message']}")
        for c in e.get("changes", []):
            if c["added"] or c["removed"]:
                out += [f"  {c['file']}", *(f"  -{x}" for x in c["removed"]), *(f"  +{x}" for x in c["added"])]
    if hidden:
        out.append(f"{hidden} sensitive line{'' if hidden == 1 else 's'} left out. Add --sensitive to see them.")
    return {"ok": True, "entries": entries, "hidden": hidden, "message": "\n".join(out) or "No recorded changes."}


# ---------------------------------------------------------------- set up

def _template(name: str) -> str:
    return (TEMPLATES / name).read_text(encoding="utf-8")


def _render(text: str, name: str, title: str, date: str | None = None) -> str:
    return (text.replace("{{name}}", name).replace("{{title}}", title)
            .replace("{{date}}", date or files.today()))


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


def check_folders(folders: list[str] | None) -> list[str]:
    out = []
    for f in folders or []:
        f = f.strip().strip("/\\")
        if not f:
            continue
        parts = f.replace("\\", "/").split("/")
        if Path(f).is_absolute() or any(p in ("", ".", "..") or p.startswith(".") for p in parts):
            raise AtlasError("bad_path", f"'{f}' is not a folder name inside the workspace.")
        out.append(f)
    return out


def _make_level(root: Path, base: Path, w: "_Writer", name: str, title: str, agents: str,
                folders: list[str] | None = None) -> None:
    """Fixed files, plus only the folders asked for. Other folders appear when something goes in them."""
    w.file(base / "AGENTS.md", _template(agents))
    w.file(base / "CLAUDE.md", "See AGENTS.md.\n")
    w.file(base / "memory.md", _render(note_template(root, "memory"), name, title))
    w.file(base / "Archive" / "history.md", _history_text(name))
    for folder in check_folders(folders):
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


def setup(root: Path, workspaces: list[str] | None = None, make_self: bool = True) -> dict:
    """First-time setup, or this computer joining memory that already exists.

    Self is optional. It is made for new memory unless make_self is False (setup straight into
    a coding or team workspace), and never added to existing memory that has none.
    """
    root = Path(root).resolve()
    existing_memory = config.atlas_path(root).exists()
    root.mkdir(parents=True, exist_ok=True)
    w = _Writer(root)
    _seed(root, w)
    if config.has_self(root) or (make_self and not existing_memory):
        _make_self(root, w)
    cfg = config.read_config()
    cfg["root"] = str(root)
    config.write_config(cfg)
    conn = index.connect()
    existing = {x.name for x in config.load_workspaces(root)}
    for name in workspaces or []:
        if name in existing:
            w.skipped.append(f"workspaces/{name}/")
        else:
            _create_workspace(root, name, "personal", None, None, None, w)
    index.reindex(conn, root)
    conn.close()
    result = {
        "ok": True, "existing": existing_memory, "self": config.has_self(root),
        "root": str(root), "db": str(config.local_dir() / "atlas.db"),
        "created": w.created, "skipped": w.skipped,
    }
    routines = "atlas admin index hourly, atlas admin dream nightly, atlas admin scan weekly"
    if existing_memory:
        names = sorted(x.name for x in config.load_workspaces(root))
        result["workspaces"] = names
        result["message"] = (f"Found existing Atlas memory at {root}. Using it as it is"
                             f" ({len(names)} workspace{'' if len(names) == 1 else 's'}). Index: {config.local_dir() / 'atlas.db'}.")
        return files.with_next(result, f"set up routines on this computer if you want them: {routines} "
                                       "(dream on one computer only).")
    result["message"] = (f"Atlas set up at {root}. Created {len(w.created)} items, skipped {len(w.skipped)}. "
                         f"Index: {config.local_dir() / 'atlas.db'}.")
    return files.with_next(result, "fill your profile from what your AI tools already know (atlas admin init), "
                                   f"then set up routines: {routines}.")


@_tracked("create")
def add_self() -> dict:
    """Add Self to memory that was set up without it. Safe to repeat."""
    root = config.get_root()
    had = config.has_self(root)
    w = _Writer(root)
    _make_self(root, w)
    conn = index.connect()
    index.reindex(conn, root)
    conn.close()
    r = {"ok": True, "status": "exists" if had else "created", "path": str(config.self_dir(root)),
         "created": w.created,
         "message": f"Self is already set up at {config.self_dir(root)}." if had
         else f"Added Self at {config.self_dir(root)}. Every workspace can now read your profile (me.md)."}
    return r if had else files.with_next(r, "fill your profile from what your AI tools already know: atlas admin init.")


def check_repos(repos: list[str] | None) -> list[str]:
    """Code folders a coding workspace covers, as absolute paths. Each must exist."""
    out: list[str] = []
    for r in repos or []:
        r = (r or "").strip()
        if not r:
            continue
        p = Path(r).expanduser().resolve()
        if not p.is_dir():
            raise AtlasError("bad_path", f"'{r}' is not a folder on this computer.")
        if p.as_posix() not in out:
            out.append(p.as_posix())
    return out


def _create_workspace(root: Path, name: str, type_: str, bot: str | None, path: Path | None,
                      members: list[str] | None, w: _Writer, folders: list[str] | None = None,
                      coding: bool = False, repos: list[str] | None = None) -> Path:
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
        if coding:
            team_cfg["kind"] = "coding"
        w.file(d / "workspace.json", json.dumps(team_cfg, indent=2) + "\n")
        settings = {}
    else:
        settings = {"reads_self": ["me.md"], "sensitive_words": []}
    if coding:
        # repo paths belong to this computer, so they stay in atlas.json, never in a shared workspace.json
        settings.update({"kind": "coding", "repos": list(repos or [])})
    _make_level(root, d, w, name, name.capitalize(), "coding_AGENTS.md" if coding else "workspace_AGENTS.md", folders)
    items.append(config.Workspace(name, type_, d, bot, settings))
    config.save_workspaces(root, items)
    return d


@_tracked("create")
def create(name: str, type: str = "personal", bot: str | None = None, path: Path | None = None,
        members: list[str] | None = None, pair_with: str | None = None, folders: list[str] | None = None,
        coding: bool = False, repos: list[str] | None = None) -> dict:
    root = config.get_root()
    w = _Writer(root)
    folders = check_folders(folders)
    repos = check_repos(repos)
    coding = coding or bool(repos)
    if pair_with:  # check before anything is made
        other = {x.name: x for x in config.load_workspaces(root)}.get(pair_with)
        want = "personal" if type == "team" else "team"
        if not other or other.type != want:
            raise AtlasError("bad_pair", f"--pair needs an existing {want} workspace, not '{pair_with}'.")
    joined = type == "team" and path is not None and (Path(path) / "workspace.json").exists()
    d = _create_workspace(root, name, type, bot, path, members, w, folders, coding, repos)
    if pair_with:
        pair(*((pair_with, name) if type == "team" else (name, pair_with)))
    conn = index.connect()
    index.reindex(conn, root)
    conn.close()
    msg = (f"Joined team workspace '{name}' at {d}. Its files were left as they are." if joined
           else f"Added {type}{' coding' if coding else ''} workspace '{name}' at {d}.")
    if coding:
        msg += f" Linked code: {', '.join(repos)}." if repos else " No code linked yet."
    if pair_with:
        msg += f" Paired with '{pair_with}'."
    r = {"ok": True, "status": "joined" if joined else "created", "message": msg,
         "name": name, "path": str(d), "created": w.created}
    if type == "team" and not pair_with and any(x.type == "personal" for x in config.load_workspaces(root)):
        return files.with_next(r, f"link it to your personal workspace: atlas admin pair <personal> {name}.")
    if coding and not repos:
        return files.with_next(r, f"link the code it covers: atlas admin repo <folder> --ws {name}.")
    if coding:
        return files.with_next(r, f"load it on its own at session start in that code (opt in): "
                                  f"atlas admin hook --show --ws {name}.")
    return files.with_next(r, f"fill it from notes you already have: atlas admin init --ws {name} --from <folder>.")


def _missing(base: Path, fixed: list[str]) -> list[str]:
    return [rel for rel in fixed if not (base / rel).exists()]


def _memory_lines(base: Path) -> int:
    p = base / "memory.md"
    return len(files.bullet_lines(p)) if p.exists() else 0


def _last_dream() -> str | None:
    """Date of the newest dreaming run on this computer (its log name), or None."""
    logs = sorted((config.local_dir() / "logs").glob("dream-*.log"))
    return logs[-1].stem[len("dream-"):] if logs else None


def _hook_files() -> list[str]:
    """Claude Code settings files on this computer that already run the Atlas hook (read only)."""
    found = []
    for p in (Path.home() / ".claude" / "settings.json", Path.cwd() / ".claude" / "settings.json",
              Path.cwd() / ".claude" / "settings.local.json"):
        try:
            if p.is_file() and "admin hook" in p.read_text(encoding="utf-8", errors="replace"):
                found.append(p.as_posix())
        except OSError:
            pass
    return sorted(set(found))


def _days_since(day: str | None) -> int | None:
    import datetime as dt
    try:
        return (dt.date.fromisoformat(files.today()) - dt.date.fromisoformat(day)).days if day else None
    except ValueError:
        return None


def status() -> dict:
    root = config.get_root()
    conn = index.connect()
    index.ensure_fresh(conn, root)
    nfiles = conn.execute("select count(*) from files").fetchone()[0]
    nlines = conn.execute("select count(*) from lines").fetchone()[0]
    conn.close()
    dbpath = config.local_dir() / "atlas.db"
    s = config.self_dir(root)
    has_self = config.has_self(root)
    self_info = {"set_up": has_self, "memory_lines": _memory_lines(s) if has_self else 0,
                 "missing": _missing(s, SELF_FIXED) if has_self else []}
    wss = []
    for ws in config.load_workspaces(root):
        if not ws.path.exists():
            wss.append({"name": ws.name, "type": ws.type, "path": str(ws.path),
                        "memory_lines": 0, "missing": ["<workspace folder>"]})
        else:
            wss.append({"name": ws.name, "type": ws.type, "path": str(ws.path),
                        "memory_lines": _memory_lines(ws.path), "missing": _missing(ws.path, WS_FIXED)})
        if ws.type == "personal" and ws.settings.get("team"):
            wss[-1]["team"] = ws.settings["team"]
        if isinstance(ws.settings.get("places"), dict):
            wss[-1]["places"] = config.places(root, config.Target(ws.name, ws.type, ws.path))
        if config.is_coding(ws):
            wss[-1]["kind"] = "coding"
            wss[-1]["repos"] = list(ws.settings.get("repos") or [])
    out = [f"Root: {root}", f"Index: {nfiles} files, {nlines} lines ({dbpath})",
           (f"self: {self_info['memory_lines']} memory lines"
            + (f", missing: {', '.join(self_info['missing'])}" if self_info["missing"] else "")) if has_self
           else "self: not set up (optional). Add it with: atlas create self"]
    for x in wss:
        out.append(f"{x['name']} ({x['type']}{', coding' if x.get('kind') else ''}): {x['memory_lines']} memory lines"
                   + (f", team: {x['team']}" if x.get("team") else "")
                   + (f", missing: {', '.join(x['missing'])}" if x["missing"] else ""))
    # move-skills leaves team folders alone unless named, so a team's hint names it
    problems = [f"{name}: still has Skills/. Run: atlas admin move-skills" + (f" --ws {name}" if team else "")
                for name, d, team in [("self", s, False)]
                + [(x["name"], Path(x["path"]), x["type"] == "team") for x in wss]
                if (d / "Skills").is_dir()]
    out += problems
    where = config.places(root, config.resolve_target(root, "self") if has_self else config.Target("root", "personal", root))
    out.append(f"People, events and topics: {where['person']}/, {where['event']}/, {where['topic']}/ (atlas.json \"places\").")
    last, hooks = _last_dream(), _hook_files()
    age = _days_since(last)
    out.append(f"Last tidy-up here: {last or 'never'}. Session-start hook: {', '.join(hooks) or 'none'}.")
    git = git_state(root)
    out.append(_git_status_line(git))
    upkeep = {"last_dream": last, "dream_days": age, "dream_due": age is None or age > 7, "hook_files": hooks}
    r = {"ok": True, "message": "\n".join(out), "root": str(root), "problems": problems, "upkeep": upkeep, "git": git,
         "folders": config.read_atlas(root).get("folders") or [], "places": where,
            "db": {"path": str(dbpath), "exists": dbpath.exists(), "files": nfiles, "lines": nlines},
            "workspaces": wss, "self": self_info}
    fix = problems[0].split("Run: ", 1)[1] if problems and "Run: " in problems[0] else None
    if fix:
        return files.with_next(r, f"fix the first problem: {fix}.")
    if upkeep["dream_due"]:
        return files.with_next(r, "memory has not been tidied here in over a week: preview with atlas admin dream "
                                  "--dry-run, then schedule it nightly (set up routines).")
    if not hooks:
        return files.with_next(r, "load memory on its own at session start (opt in): atlas admin hook --show.")
    return files.with_next(r, "preview a tidy-up: atlas admin dream --dry-run.")


# ---------------------------------------------------------------- memory writes

def _target_path(root: Path, target: config.Target, file: str) -> Path:
    base = target.dir.resolve()
    p = (base / file.replace("\\", "/")).resolve()
    if p != base and base not in p.parents:
        raise AtlasError("path_outside_target", f"'{file}' is outside the {target.name} workspace.")
    return p


def _reindex(root: Path, *paths: Path | None, force: bool = False) -> None:
    conn = index.connect()
    try:
        for p in paths:
            index.reindex(conn, root, only=p, force=force) if p else index.reindex(conn, root)
    finally:
        conn.close()


def _history_file(target: config.Target) -> Path:
    return target.dir / "Archive" / "history.md"


def show_history(*, ws: str | None = None, limit: int = 20) -> dict:
    root = config.get_root()
    target = config.need_self(root, config.resolve_target(root, ws))
    rows = list(reversed(files.history_read(_history_file(target))))[: max(limit, 0)]
    lines = [f"{(r['started'] + ' to ') if r['started'] else ''}{r['ended']} | {r['file']} | {r['text']}"
             + (f" | {r['reason']}" if r["reason"] else "") for r in rows]
    return {"ok": True, "entries": rows, "message": "\n".join(lines) or "No history yet."}


@_tracked("archive")
def archive(path: str, *, ws: str | None = None) -> dict:
    root = config.get_root()
    target = config.need_self(root, config.resolve_target(root, ws))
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
    """Skills at one level: the old Skills/ folder, then the AI Toolkit (which wins on a name clash)."""
    from atlas_cli import toolkit

    found: list[Path] = sorted((base / "Skills").glob("*/SKILL.md"))
    for item in sorted((base / toolkit.FOLDER / "skills").glob("*/toolkit.json")):
        m = toolkit.read_manifest(item.parent) or {}
        origin = m.get("origin")
        if origin and (item.parent / origin / "SKILL.md").is_file():
            found.append(item.parent / origin / "SKILL.md")
    out: dict[str, dict] = {}
    for sk in found:
        try:
            meta, _ = files.split_front_matter(files.read_text(sk)[0])
        except AtlasError:
            continue
        folder = sk.parent.parent.name if sk.parent.parent.parent.name == "skills" else sk.parent.name
        name = str(meta.get("name") or folder)
        out[name] = {"name": name, "description": str(meta.get("description") or ""), "path": str(sk), "level": level}
    return list(out.values())


def _toolkit_counts(*bases: Path) -> dict[str, int]:
    from atlas_cli import toolkit

    counts = {k: 0 for k in ("rules", "hooks", "evals")}
    for base in bases:
        for k in counts:
            d = base / toolkit.FOLDER / k
            if d.is_dir():
                counts[k] += sum(1 for p in d.iterdir() if (p / "toolkit.json").is_file())
    return counts


def _without_sensitive(text: str) -> str:
    """Drop [sensitive] lines, and whole files marked sensitive, from session-start output."""
    meta, _ = files.split_front_matter(text)
    if str(meta.get("sensitive")).lower() in ("true", "yes", "on"):
        return ""
    return "\n".join(l for l in text.split("\n") if "[sensitive]" not in l)


# ---------------------------------------------------------------- map at session start

MAP_LINES = 40
_NOT_IN_MAP = {"agents.md", "claude.md", "memory.md", "me.md", "brief.md", "history.md"}


def _purpose(folder: Path) -> str | None:
    """A workspace's purpose: description in its AGENTS.md front matter, else a "- Purpose:" line."""
    p = folder / "AGENTS.md"
    if not p.exists():
        return None
    text = files.read_text(p, errors="replace")[0]
    meta, _ = files.split_front_matter(text)
    if str(meta.get("description") or "").strip():
        return str(meta["description"]).strip()
    m = re.search(r"^- Purpose:\s*(.+)$", text, flags=re.MULTILINE)
    return m.group(1).strip() if m else None


def map_for(conn, root: Path, target: config.Target) -> dict:
    """Where things are in this level, built from the index: reference files, subjects, tags, workspaces."""
    level = "self" if target.type == "self" else f"team:{target.name}" if target.type == "team" else target.name
    base = target.dir.resolve()

    def rel(path: str) -> str | None:
        try:
            r = Path(path).resolve().relative_to(base)
        except ValueError:
            return None
        return None if r.parts[0] in ("Archive", "AI-Toolkit", "Skills", ".atlas") else r.as_posix()

    reference = []
    for row in conn.execute("select path, type, description from files where workspace=? and archived=0 and "
                            "sensitive=0 and description is not null and description != '' order by path", (level,)):
        rp = rel(row["path"])
        if rp and Path(rp).name.lower() not in _NOT_IN_MAP and row["type"] not in ("skill", "subject") + PAGE_TYPES:
            reference.append({"path": rp, "type": row["type"] or "note", "description": row["description"]})
    subjects: dict[str, dict] = {}
    for row in conn.execute("select f.path, f.title, count(l.id) n, min(l.date) a, max(l.date) b from files f "
                            "left join lines l on l.file=f.path and l.state='current' and l.sensitive=0 "
                            "and coalesce(l.category,'')!='pointer' and l.raw like '- %' and l.raw not like '- part\\_of %' escape '\\' "
                            "where f.workspace=? and f.type='subject' and f.archived=0 group by f.path", (level,)):
        rp = rel(row["path"])
        if not rp:
            continue
        folder = str(Path(rp).parent.as_posix())
        s_ = subjects.setdefault(folder, {"name": None, "files": 0, "lines": 0, "first": None, "last": None})
        if Path(rp).name in ("notes.md", "atlas-notes.md") or not s_["name"]:
            s_["name"] = row["title"] if Path(rp).name in ("notes.md", "atlas-notes.md") else (s_["name"] or folder)
        s_["files"] += 1
        s_["lines"] += row["n"]
        s_["first"] = min(x for x in (s_["first"], row["a"]) if x) if (s_["first"] or row["a"]) else None
        s_["last"] = max(x for x in (s_["last"], row["b"]) if x) if (s_["last"] or row["b"]) else None
    tag_rows = conn.execute("select lower(t.tag) tag, count(*) n from tags t join lines l on l.id=t.line_id "
                            "where l.workspace=? and l.state='current' and l.sensitive=0 group by lower(t.tag) "
                            "order by n desc, tag", (level,)).fetchall()
    important = next((r_["n"] for r_ in tag_rows if r_["tag"] == "important"), 0)
    tags = [{"tag": r_["tag"], "count": r_["n"]} for r_ in tag_rows if r_["tag"] != "important"][:10]
    workspaces = ([{"name": w.name, "type": w.type, "purpose": _purpose(w.path)} for w in config.load_workspaces(root)]
                  if target.type == "self" else [])
    reads_me = target.type != "self" and config.has_self(root) and _reads_me(target)
    where = config.places(root, target)
    pages = {t: [] for t in PAGE_TYPES}
    for row in conn.execute("select path, title, type from files where workspace=? and archived=0 and sensitive=0 "
                            "and type in (?,?,?) order by path", (level,) + PAGE_TYPES):
        if rel(row["path"]):
            pages[row["type"]].append(row)
    people = {"folder": where["person"], "count": len(pages["person"])}
    dated = sorted(((m.group(1), r_["title"]) for r_ in pages["event"]
                    for m in [_DATED.match(Path(r_["path"]).name)] if m), reverse=True)
    events = {"folder": where["event"], "count": len(pages["event"]),
              "latest": {"title": dated[0][1], "date": dated[0][0]} if dated else None}
    topics = {"folder": where["topic"], "count": len(pages["topic"])}

    out = [f"Level: {target.name}." + (" Can also read: self/me.md" if reads_me else "")]
    if people["count"] or events["count"] or topics["count"]:  # counts only; names come from link hints
        part = [f"People: {people['count']} page{'s' if people['count'] != 1 else ''} in {people['folder']}/"]
        if topics["count"]:
            part.append(f"Topics: {topics['count']} in {topics['folder']}/")
        if events["count"]:
            part.append(f"Events: {events['count']} in {events['folder']}/"
                        + (f", latest {events['latest']['date']} {events['latest']['title']}" if events["latest"] else ""))
        out.append(". ".join(part) + ".")
    by_type: dict[str, list[dict]] = {}
    for x in reference:
        by_type.setdefault(x["type"], []).append(x)
    for typ in sorted(by_type):
        out.append(f"{typ.capitalize()} (open when the task matches):")
        width = max(len(x["path"]) for x in by_type[typ]) + 3
        out += [f"  {x['path'].ljust(width)}{x['description']}" for x in by_type[typ]]
    subj = [dict(v, folder=k) for k, v in sorted(subjects.items())]
    if subj:
        out.append("Subjects:")
        for v in subj:
            span = f", {v['first']} to {v['last']}" if v["first"] else ""
            out.append(f"  {v['folder']}/   {v['lines']} lines{span}")
    if tags:
        out.append("Top tags: " + ", ".join(f"#{t['tag']} {t['count']}" for t in tags))
    if important:
        out.append(f"Important: {important} line{'s' if important != 1 else ''} (atlas search --tag important)")
    if workspaces:
        out.append("Workspaces (fetch one with --ws <name>):")
        out += [f"  {w['name']}   {w['purpose'] or w['type']}" for w in workspaces]
    if len(out) > MAP_LINES:
        extra = len(out) - (MAP_LINES - 1)
        out = out[:MAP_LINES - 1] + [f"... {extra} more lines. Search by tag or type: atlas search --tag <tag>"]
    return {"level": target.name, "reads_me": reads_me, "reference": reference,
            "subjects": [{k: v[k] for k in ("name", "files", "lines", "first", "last")} for v in subj],
            "tags": tags, "important": important, "workspaces": workspaces, "people": people, "events": events, "topics": topics,
            "text": "\n".join(out)}


def load(ws: str | None = None) -> dict:
    root = config.get_root()
    target = config.resolve_target(root, ws)
    self_d = config.self_dir(root)
    has_self = config.has_self(root)
    if not has_self and target.type == "self":
        names = [w.name for w in config.load_workspaces(root)]
        return files.with_next({"ok": True, "level": "self", "self": False, "workspaces": names,
                                "message": "This memory has no Self. Workspaces: " + (", ".join(names) or "none") + "."},
                               "load one: atlas fetch --ws <name>" + (f" (for example {names[0]})" if names else "")
                               + ", or add Self with: atlas create self.")
    warnings: list[str] = []
    agents = ([{"level": "self", "path": str(self_d / "AGENTS.md"),
                "text": _read_or_warn(self_d / "AGENTS.md", warnings)}] if has_self else [])
    if target.type != "self":
        agents.append({"level": target.name, "path": str(target.dir / "AGENTS.md"),
                       "text": _read_or_warn(target.dir / "AGENTS.md", warnings)})
    me = None
    if has_self and _reads_me(target):
        me = {"path": str(self_d / "me.md"), "text": _read_or_warn(self_d / "me.md", warnings)}
    memory = {"path": str(target.dir / "memory.md"), "text": _read_or_warn(target.dir / "memory.md", warnings)}
    for a in agents:
        a["text"] = _without_sensitive(a["text"])
    if me:
        me["text"] = _without_sensitive(me["text"])
    memory["text"] = _without_sensitive(memory["text"])
    skills = {s["name"]: s for s in _skills(self_d, "self")} if has_self else {}
    if target.type != "self":
        skills.update({s["name"]: s for s in _skills(target.dir, target.name)})
    skills = sorted(skills.values(), key=lambda s: s["name"])

    team = _workspace_cfg(target).get("team") if target.type == "personal" else None
    parts = [f"=== {a['level']} AGENTS.md ===\n{a['text'].rstrip()}" for a in agents]
    if team:
        parts.append(f"=== Team workspace ===\n{team} (write there only when the user asks for the team)")
    coding = coding_info(root, target)
    if coding:
        parts.append("=== Coding workspace ===\n" + coding["text"])
    if me:
        parts.append(f"=== me.md ===\n{me['text'].rstrip()}")
    conn = index.connect()
    try:
        index.ensure_fresh(conn, root)
        site = map_for(conn, root, target)
    finally:
        conn.close()
    parts.append("=== Map ===\n" + site["text"])
    parts.append(f"=== memory.md ===\n{memory['text'].rstrip()}")
    parts.append("=== Skills ===\n" + ("\n".join(f"- {s['name']}: {s['description']} ({s['level']})" for s in skills) or "none"))
    counts = _toolkit_counts(*([self_d] if has_self else []), *([target.dir] if target.type != "self" else []))
    if any(counts.values()):
        parts.append("=== AI Toolkit ===\n" + ", ".join(f"{n} {k}" for k, n in counts.items())
                     + ". See: atlas ai list")
    from atlas_cli import mcp_server
    parts.append("=== How to use Atlas ===\n" + mcp_server.guide())
    if warnings:
        parts.append("=== Warnings ===\n" + "\n".join(warnings))
    return {"ok": True, "target": target.name, "team": team, "coding": coding, "agents": agents, "me": me, "map": site,
            "memory": memory, "skills": skills, "warnings": warnings, "message": "\n\n".join(parts)}


# ---------------------------------------------------------------- coding workspaces

def _workspace(root: Path, name: str) -> config.Workspace | None:
    return next((w for w in config.load_workspaces(root) if w.name == name), None)


def coding_info(root: Path, target: config.Target) -> dict | None:
    """Linked repos and their CodeGraph index, for a coding workspace. None for any other level."""
    ws = _workspace(root, target.name) if target.type != "self" else None
    if not ws or not config.is_coding(ws):
        return None
    has_cli = shutil.which("codegraph") is not None
    repos = []
    for r in ws.settings.get("repos") or []:
        p = Path(r)
        repos.append({"path": r, "exists": p.is_dir(), "codegraph": (p / ".codegraph").is_dir()})
    lines = ["This workspace is for code. Keep decisions, conventions and gotchas here; "
             "read the code itself through CodeGraph."]
    for x in repos:
        state = ("missing on this computer" if not x["exists"] else "CodeGraph indexed" if x["codegraph"]
                 else "not indexed by CodeGraph (say so once; indexing is the user's decision)")
        lines.append(f"- {x['path']}: {state}")
    if not repos:
        lines.append(f"- no code linked yet: atlas admin repo <folder> --ws {ws.name}")
    lines.append("- Code questions: codegraph_explore (MCP) or `codegraph explore \"<question>\"` first, "
                 "then grep and file reads." if has_cli else
                 "- CodeGraph is not installed on this computer: use grep and file reads, and tell the user once.")
    return {"name": ws.name, "repos": repos, "codegraph_installed": has_cli, "text": "\n".join(lines)}


def _atlas_command() -> str:
    """How a hook should call Atlas on this computer: `atlas` on PATH, else this Python and script."""
    import sys
    found = shutil.which("atlas")
    if found:
        return f'"{Path(found).as_posix()}"'
    script = Path(__file__).resolve().parents[1] / "atlas.py"
    return f'"{Path(sys.executable).as_posix()}" "{script.as_posix()}"'


def hook_entry(ws: str) -> dict:
    """The Claude Code SessionStart hook that loads one workspace. Atlas never installs it itself."""
    return {"hooks": {"SessionStart": [{"matcher": "startup|resume|clear|compact", "hooks": [
        {"type": "command", "command": f"{_atlas_command()} admin hook --ws {ws}", "timeout": 15}]}]}}


def hook_setup(ws: str | None = None, folder: str | None = None) -> dict:
    """The opt-in SessionStart hook for one level (Self, a workspace or a team). Writes nothing.

    With a folder, it goes in that folder's .claude/settings.local.json (sessions opened there).
    A coding workspace with no folder: each linked repo. Otherwise ~/.claude/settings.json (every session).
    """
    root = config.get_root()
    target = config.need_self(root, config.resolve_target(root, ws or "self"))
    entry = hook_entry(target.name)
    cmd = entry["hooks"]["SessionStart"][0]["hooks"][0]["command"]
    where, scope = _hook_where(root, target, folder)
    note = (" This loads it in every session on this computer." if scope == "user"
            else " Only sessions opened in that folder load it.")
    msg = (f"Runs: {cmd}\nOpt-in hook for {target.name} ({target.type}), written nowhere yet.{note} "
           f"Show it to the user and, only after a yes, merge it into {', '.join(where)} next to the hooks "
           "already there. Never replace the file. To turn it off later, remove that entry.")
    r = {"ok": True, "status": "shown", "name": target.name, "type": target.type, "scope": scope,
         "hook": entry, "where": where, "message": msg}
    return _path_warning(r, "at every session start")


def link_repo(path: str | None = None, *, ws: str | None = None, remove: bool = False) -> dict:
    """Link a code folder to a workspace and make it a coding workspace. No path: list linked code."""
    root = config.get_root()
    if not ws:
        raise AtlasError("bad_arguments", "Name the workspace: --ws <name>.")
    items = config.load_workspaces(root)
    ws_obj = next((w for w in items if w.name == ws), None)
    if not ws_obj:
        known = ", ".join(w.name for w in items) or "none"
        raise AtlasError("workspace_not_found", f"Unknown workspace '{ws}'. Known: {known}")
    repos = list(ws_obj.settings.get("repos") or [])
    if not path:
        msg = (f"{ws} is a coding workspace. Linked code: {', '.join(repos) or 'none'}." if config.is_coding(ws_obj)
               else f"{ws} is not a coding workspace. Link code with: atlas admin repo <folder> --ws {ws}.")
        return {"ok": True, "status": "listed", "name": ws, "coding": config.is_coding(ws_obj),
                "repos": repos, "message": msg}
    if remove:
        p = Path(path).expanduser().resolve().as_posix()
        if p not in repos:
            raise AtlasError("not_linked", f"'{path}' is not linked to {ws}.")
        repos.remove(p)
        ws_obj.settings["repos"] = repos
        config.save_workspaces(root, items)
        return {"ok": True, "status": "unlinked", "name": ws, "repos": repos,
                "message": f"Unlinked {p} from {ws}. It stays a coding workspace. If you added the Atlas hook to "
                           f"{p}/.claude/settings.local.json, remove that entry there too."}
    new = check_repos([path])[0]
    became = not config.is_coding(ws_obj)
    if new not in repos:
        repos.append(new)
    ws_obj.settings.update({"kind": "coding", "repos": repos})
    config.save_workspaces(root, items)
    msg = f"Linked {new} to {ws}."
    if became:
        msg += " It is now a coding workspace."
        agents = ws_obj.path / "AGENTS.md"
        rules = _template("coding_AGENTS.md").split("\n", 2)[2].lstrip("\n")
        if agents.exists() and "This is a coding workspace" not in files.read_text(agents)[0]:
            add("AGENTS.md", "\n## Coding\n\n" + rules, ws=ws)
            msg += " Coding rules added to its AGENTS.md."
    r = {"ok": True, "status": "linked", "name": ws, "repos": repos, "message": msg}
    if not (Path(new) / ".codegraph").is_dir():
        return files.with_next(r, f"index the code so bots can read it fast: codegraph init {new} (your call).")
    return files.with_next(r, f"load {ws} on its own at session start in {new} (opt in): "
                              f"atlas admin hook --show --ws {ws} --folder {new}.")


def hook_context(cwd: str | None, ws: str | None = None) -> str:
    """SessionStart hook body: the named level, else the coding workspace linked to cwd. Empty elsewhere."""
    try:
        root = config.get_root()
        if not ws:
            found = config.coding_workspace_for(root, cwd)
            if not found:
                return ""
            ws = found.name
        return load(ws)["message"]
    except Exception:  # a hook must never break a session
        return ""


# ---------------------------------------------------------------- capture hook (save what Claude writes)

CAPTURE_DEFAULTS = {
    "copy_extensions": [".md", ".txt"],
    "log_extensions": "*",
    "max_copy_kb": 512,
    "exclude": ["**/node_modules/**", "**/.git/**", "**/.venv/**", "**/__pycache__/**", "**/dist/**", "**/build/**"],
}
CAPTURE_TOOLS = ("Write", "Edit", "MultiEdit", "NotebookEdit")
CAPTURE_SECRET_NAMES = (".env", ".env.*", "*.pem", "*.key", "id_rsa*", "*.pfx", "credentials*.json", ".npmrc", ".pypirc")
_CAPTURE_LOG_MAX = 256 * 1024
CAPTURE_AGENTS = ("claude", "codex")
# Codex writes files with apply_patch: the patch text names them
_PATCH_FILE = re.compile(r"^\*\*\* (Add File|Update File|Delete File|Move to): (.+?)\s*$", re.M)
_CAPTURE_DUP_LINES = 200


def capture_entry(ws: str | None = None, tool: str = "claude") -> dict:
    """The PostToolUse hook that saves what Claude Code or Codex writes. Runs in the background (async)."""
    cmd = f"{_atlas_command()} admin capture" + (f" --ws {ws}" if ws else "")
    matcher = "apply_patch" if tool == "codex" else "|".join(CAPTURE_TOOLS)
    return {"hooks": {"PostToolUse": [{"matcher": matcher, "hooks": [
        {"type": "command", "command": cmd, "async": True, "timeout": 30}]}]}}


def _hook_where(root: Path, target: config.Target | None, folder: str | None) -> tuple[list[str], str]:
    """Where an opt-in hook goes: a folder's settings.local.json, a coding workspace's repos, else the user's."""
    if folder:
        d = Path(folder).expanduser().resolve()
        if not d.is_dir():
            raise AtlasError("bad_path", f"'{folder}' is not a folder on this computer.")
        return [(d / ".claude" / "settings.local.json").as_posix()], "folder"
    ws_obj = _workspace(root, target.name) if target and target.type != "self" else None
    repos = list(ws_obj.settings.get("repos") or []) if ws_obj and config.is_coding(ws_obj) else []
    if repos:
        return [(Path(x) / ".claude" / "settings.local.json").as_posix() for x in repos], "repos"
    return [(Path.home() / ".claude" / "settings.json").as_posix()], "user"


def _path_warning(r: dict, what: str) -> dict:
    r["stable"] = bool(shutil.which("atlas"))
    if not r["stable"]:
        r["warning"] = ("The atlas command is not on PATH, so this hook would run Atlas from where this copy "
                        "lives (for the Claude Code plugin, its cache folder). That path can change when the "
                        f"plugin is updated or reinstalled, and the hook would then fail {what}. "
                        "Install the atlas command first (README, step 1), then show the hook again.")
        r["message"] = r["warning"] + "\n" + r["message"]
    return r


def capture_setup(ws: str | None = None, folder: str | None = None, off: bool = False,
                  tool: str = "claude") -> dict:
    """The opt-in capture hook: entry, where it goes, and how to turn it off. Writes nothing."""
    root = config.get_root()
    target = config.resolve_target(root, ws) if ws else None
    if tool not in CAPTURE_AGENTS:
        raise AtlasError("bad_arguments", f"--tool must be one of: {', '.join(CAPTURE_AGENTS)}.")
    agent = "Codex" if tool == "codex" else "Claude"
    entry = capture_entry(target.name if target else None, tool)
    cmd = entry["hooks"]["PostToolUse"][0]["hooks"][0]["command"]
    where, scope = _hook_where(root, target, folder)
    if tool == "codex":
        if scope == "user":
            where = [(_codex_home() / "hooks.json").as_posix()]
        else:
            where = [(Path(x).parents[1] / ".codex" / "hooks.json").as_posix() for x in where]
    if off:
        return {"ok": True, "status": "off", "scope": scope, "where": where, "hook": entry,
                "message": f"To stop capture, remove the PostToolUse entry that runs '{cmd}' from "
                           f"{', '.join(where)}. Atlas edits nothing. Captures already saved stay in Incoming/."}
    if target:
        dest = f"everything {agent} writes goes to {target.name}"
        if target.type == "team":
            dest += " (a team: captures go to its paired personal workspace, else Self)"
    else:
        dest = ("each file goes to the workspace whose capture folders hold it, else a coding workspace's code, "
                "else Self")
    note = (" This captures in every session on this computer." if scope == "user"
            else " Only sessions opened in that folder capture.")
    when = "apply_patch file edit" if tool == "codex" else "Write, Edit, MultiEdit or NotebookEdit"
    msg = (f"Runs: {cmd} (after each {when}, in the background)\n"
           f"Opt-in capture hook, written nowhere yet: {dest}. Markdown and text files are copied to "
           f"Incoming/{tool}/, other files get one line in Incoming/{tool}-writes.md.{note} Show it to the user and, "
           f"only after a yes, merge it into {', '.join(where)} next to the hooks already there. Never replace "
           "the file. To turn it off later, remove that entry (atlas admin capture --off says which).")
    if tool == "codex":
        msg += " Then run /hooks in Codex and trust the hook: Codex skips it until you do."
    r = {"ok": True, "status": "shown", "name": target.name if target else None, "scope": scope,
         "hook": entry, "where": where, "message": msg}
    return _path_warning(r, "after every write")


def capture_folder(path: str | None = None, *, ws: str | None = None, remove: bool = False) -> dict:
    """Map a folder to a workspace, so files Claude writes there are captured into it. No path: list."""
    root = config.get_root()
    if not ws:
        raise AtlasError("bad_arguments", "Name the workspace: --ws <name>.")
    items = config.load_workspaces(root)
    ws_obj = next((w for w in items if w.name == ws), None)
    if not ws_obj:
        known = ", ".join(w.name for w in items) or "none"
        raise AtlasError("workspace_not_found", f"Unknown workspace '{ws}'. Known: {known}")
    folders = list(ws_obj.settings.get("capture_folders") or [])
    if not path:
        return {"ok": True, "status": "listed", "name": ws, "capture_folders": folders,
                "message": f"Capture folders for {ws}: {', '.join(folders) or 'none'}."}
    p = Path(path).expanduser().resolve()
    if remove:
        key = os.path.normcase(str(p))
        kept = [f for f in folders if os.path.normcase(str(Path(f).resolve())) != key]
        if len(kept) == len(folders):
            raise AtlasError("not_linked", f"'{path}' is not a capture folder of {ws}.")
        ws_obj.settings["capture_folders"] = kept
        if not kept:
            ws_obj.settings.pop("capture_folders")
        config.save_workspaces(root, items)
        return {"ok": True, "status": "removed", "name": ws, "capture_folders": kept,
                "message": f"Files Claude writes in {p.as_posix()} no longer go to {ws}."}
    if not p.is_dir():
        raise AtlasError("bad_path", f"'{path}' is not a folder on this computer.")
    if _inside(p, _real(root)) or _inside(_real(root), p):
        raise AtlasError("bad_path", "A capture folder cannot hold or sit inside the Atlas memory folder.")
    if p.as_posix() not in folders:
        folders.append(p.as_posix())
    ws_obj.settings["capture_folders"] = folders
    config.save_workspaces(root, items)
    r = {"ok": True, "status": "added", "name": ws, "capture_folders": folders,
         "message": f"Files Claude writes in {p.as_posix()} will be captured into {ws}."}
    return files.with_next(r, "turn capture on (opt in): atlas admin capture --show.")


def _norm(p: Path | str) -> str:
    return os.path.normcase(os.path.normpath(str(p)))


def _inside(p: Path | str, folder: Path | str) -> bool:
    a, b = _norm(p), _norm(folder)
    return a == b or a.startswith(b.rstrip(os.sep) + os.sep)


def _capture_settings(root: Path) -> dict:
    out = {k: (list(v) if isinstance(v, list) else v) for k, v in CAPTURE_DEFAULTS.items()}
    got = config.read_atlas(root).get("capture")
    if isinstance(got, dict):
        out.update({k: v for k, v in got.items() if k in out})
    return out


def _folder_match(root: Path, path: Path) -> config.Workspace | None:
    """The workspace whose capture_folders hold this path (the longest folder wins)."""
    best, size = None, -1
    for w in config.load_workspaces(root):
        for f in w.settings.get("capture_folders") or []:
            try:
                d = Path(f).expanduser().resolve()
            except OSError:
                continue
            if _inside(path, d) and len(_norm(d)) > size:
                best, size = w, len(_norm(d))
    return best


def _capture_space(root: Path, name: str, type_: str, dir_: Path) -> config.Target | None:
    """A team workspace is never captured into: its paired personal workspace, else Self, else nothing."""
    if type_ != "team":
        return config.Target(name, type_, dir_)
    home = _paired_personal(root, name)
    if home:
        w = _workspace(root, home)
        return config.Target(w.name, w.type, w.path)
    return config.Target("self", "self", config.self_dir(root)) if config.has_self(root) else None


def capture_target(root: Path, path: Path, cwd: str | None, ws: str | None = None) -> config.Target | None:
    """Which level a written file is captured into. First match wins (spec: --ws, capture folders for the
    file, ATLAS_WORKSPACE, coding workspace for the file then cwd, capture folders for cwd, Self)."""
    pick = None
    name = ws or None
    if not name:
        pick = _folder_match(root, path)
    if not name and not pick:
        name = os.environ.get("ATLAS_WORKSPACE") or None
    if not name and not pick:
        pick = config.coding_workspace_for(root, path) or config.coding_workspace_for(root, cwd)
    if not name and not pick and cwd:
        pick = _folder_match(root, Path(cwd))
    if pick:
        return _capture_space(root, pick.name, pick.type, pick.path)
    if name and name != "self":
        w = _workspace(root, name)
        if not w:
            raise AtlasError("workspace_not_found", f"Unknown workspace '{name}'.")
        return _capture_space(root, w.name, w.type, w.path)
    return config.Target("self", "self", config.self_dir(root)) if config.has_self(root) else None


def _temp_folders() -> list[str]:
    """System temp folders on this computer (files written there are scratch, never captured)."""
    import tempfile
    found = {os.environ.get(k) for k in ("TMP", "TEMP", "TMPDIR")} | {tempfile.gettempdir()}
    return [t for t in found if t]


def _real(p: Path | str) -> Path:
    try:
        return Path(p).expanduser().resolve()
    except OSError:
        return Path(p)


def _codex_home() -> Path:
    return Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")


def _capture_skip(root: Path, path: Path, event: dict, settings: dict) -> str | None:
    """Why a written file is not captured, or None."""
    if _inside(path, _real(root)):
        return "inside the Atlas memory folder"
    temps = _temp_folders() + ([event["scratchpad_dir"]] if event.get("scratchpad_dir") else [])
    if any(_inside(path, _real(t)) for t in temps):
        return "temp folder"
    if _inside(path, _real(Path.home() / ".claude")):
        return "Claude's own folder"
    codex = _real(_codex_home())
    if _inside(path, codex) and not _inside(path, codex / "worktrees"):  # Codex keeps repo worktrees there
        return "Codex's own folder"
    name = path.name.lower()
    if any(fnmatch.fnmatch(name, pat) for pat in CAPTURE_SECRET_NAMES):
        return "secret file"
    posix = path.as_posix()
    if any(fnmatch.fnmatch(posix, pat) or fnmatch.fnmatch(posix + "/", pat) for pat in settings.get("exclude") or []):
        return "excluded"
    return None


def _capture_log(root: Path, kind: str, message: str) -> None:
    """Append to <root>/.atlas/capture-errors.log (rotated at 256 KB). Never raises."""
    try:
        log = root / ".atlas" / "capture-errors.log"
        log.parent.mkdir(parents=True, exist_ok=True)
        if log.exists() and log.stat().st_size > _CAPTURE_LOG_MAX:
            log.replace(log.with_suffix(".log.1"))
        stamp = datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
        with log.open("a", encoding="utf-8") as f:
            f.write(f"{stamp} {kind}: {message}\n")
    except Exception:
        pass


def _capture_map_path(root: Path) -> Path:
    return root / ".atlas" / "capture-map.json"


def _capture_map(root: Path) -> dict:
    try:
        data = json.loads(_capture_map_path(root).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "file"


def _capture_agent(tool: str) -> str:
    return "codex" if tool == "apply_patch" else "claude"


def _capture_copy(root: Path, target: config.Target, path: Path, text: str, event: dict, tool: str) -> dict:
    """Copy a text file into <level>/Incoming/claude/ (codex/ for Codex), or update the copy made from it before.

    The source is stored as a file:// link: the secret check skips links, so a long path never reads as a key."""
    src = path.as_uri()
    meta, body = files.split_front_matter(text.replace("\r\n", "\n"))
    now = datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    head = {"title": meta.get("title") or path.name, "type": "capture",
            "tags": meta.get("tags") if isinstance(meta.get("tags"), list) and meta.get("tags") else ["capture"],
            "aliases": meta.get("aliases") if isinstance(meta.get("aliases"), list) else []}
    head.update({k: v for k, v in meta.items() if k not in head})
    head.update({"source": src, "captured": now, "session": event.get("session_id") or "unknown", "tool": tool})
    doc = files.join_front_matter(head, body.lstrip("\n") or "\n")
    cmap = _capture_map(root)
    spaces = cmap.setdefault(target.name, {})
    rel = spaces.get(_norm(path))
    if rel and (target.dir / rel).is_file():
        old_meta, old_body = files.split_front_matter(files.read_text(target.dir / rel)[0])
        if old_body.strip() == body.strip() and old_meta.get("source") == src:
            return {"status": "unchanged", "path": rel}
        update(rel, doc, ws=target.name)
        return {"status": "updated", "path": rel}
    dest = _unique(target.dir.resolve() / "Incoming" / _capture_agent(tool) / f"{files.today()}-{_slug(path.stem)}.md")
    rel = dest.relative_to(target.dir.resolve()).as_posix()
    create_file(rel, doc, ws=target.name, whole=True)
    spaces[_norm(path)] = rel
    p = _capture_map_path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(cmap, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"status": "copied", "path": rel}


def _capture_line(target: config.Target, path: Path, event: dict, tool: str, note: str | None = None) -> dict:
    """One line in <level>/Incoming/claude-writes.md (codex-writes.md), once per file per session."""
    sid = str(event.get("session_id") or "unknown")[:8]
    mark = f"| {path.as_uri()} | session {sid}"
    name = f"Incoming/{_capture_agent(tool)}-writes.md"
    log = target.dir / name
    if log.is_file():
        tail = files.read_text(log, errors="replace")[0].split("\n")[-_CAPTURE_DUP_LINES:]
        if any(mark in ln for ln in tail):
            return {"status": "seen", "path": name}
    else:
        create_file(name, None, ws=target.name)
    stamp = datetime.datetime.now().strftime("%H:%M")
    line = f"- {files.today()} {stamp} | {tool} {mark}" + (f" | {note}" if note else "")
    add(name, line, ws=target.name)
    return {"status": "logged", "path": name, "note": note}


def _written_files(tool: str, tin: dict) -> list[str]:
    """The files a tool call wrote. A Codex patch can name several; deleted and moved-from files are dropped."""
    if tool != "apply_patch":
        raw = tin.get("file_path") or tin.get("notebook_path")
        return [raw] if raw else []
    out: list[str | None] = []
    for kind, name in _PATCH_FILE.findall(str(tin.get("command") or "")):
        if kind == "Move to" and out:
            out[-1] = name
        else:
            out.append(None if kind == "Delete File" else name)
    return list(dict.fromkeys(x for x in out if x))


def _capture_file(root: Path, raw: str, event: dict, tool: str, ws: str | None) -> dict:
    cwd = event.get("cwd")
    path = Path(raw).expanduser()
    if not path.is_absolute() and cwd:
        path = Path(cwd) / path
    path = path.resolve()
    if not path.is_file():
        return {"status": "skipped", "why": "file missing"}
    settings = _capture_settings(root)
    why = _capture_skip(root, path, event, settings)
    if why:
        return {"status": "skipped", "why": why}
    target = capture_target(root, path, cwd, ws)
    if target is None:
        log = root / ".atlas" / "capture-errors.log"
        if not (log.exists() and "no_self:" in log.read_text(encoding="utf-8", errors="replace")):
            _capture_log(root, "no_self", "a file matched no workspace and this memory has no Self; "
                                          "add capture folders (atlas admin capture-folder) or Self")
        return {"status": "skipped", "why": "no level"}
    ext = path.suffix.lower()
    copy_ext = [str(x).lower() for x in settings.get("copy_extensions") or []]
    log_ext = settings.get("log_extensions")
    if ext in copy_ext:
        limit = int(settings.get("max_copy_kb") or 0) * 1024
        with path.open("rb") as f:
            data = f.read(limit + 1)
        if len(data) > limit:
            r = _capture_line(target, path, event, tool, "too big to copy")
        else:
            try:
                text = data.decode("utf-8-sig")
            except UnicodeDecodeError:
                r = _capture_line(target, path, event, tool, "not utf-8 text")
            else:
                try:
                    r = _capture_copy(root, target, path, text, event, tool)
                except AtlasError as e:
                    if e.code != "secret_detected":
                        raise
                    r = _capture_line(target, path, event, tool, "secret-blocked")
    elif log_ext == "*" or (isinstance(log_ext, list) and ext in [str(x).lower() for x in log_ext]):
        r = _capture_line(target, path, event, tool)
    else:
        return {"status": "skipped", "why": "extension not logged"}
    return dict(r, target=target.name)


def capture(event: dict, ws: str | None = None) -> dict:
    """PostToolUse hook body: save the file Claude just wrote into the right level. Never raises.

    Returns {"status": ...}: skipped (with why), copied, updated, unchanged, logged, seen, or error."""
    root = None
    try:
        root = config.get_root()
        if not isinstance(event, dict):
            return {"status": "skipped", "why": "no event"}
        tool = str(event.get("tool_name") or "")
        tin = event.get("tool_input") if isinstance(event.get("tool_input"), dict) else {}
        written = _written_files(tool, tin)
        resp = event.get("tool_response")
        if not written:
            return {"status": "skipped", "why": "no file"}
        # Codex answers apply_patch with plain text, so only Claude's string means failure
        if (isinstance(resp, str) and tool != "apply_patch") or (isinstance(resp, dict) and resp.get("success") is False):
            return {"status": "skipped", "why": "tool failed"}
        results = [_capture_file(root, raw, event, tool, ws) for raw in written]
        if len(results) == 1:
            return results[0]
        main = next((r for r in results if r["status"] != "skipped"), results[0])
        return dict(main, files=results)
    except Exception as e:  # a hook must never break or slow a session
        if root is not None:
            _capture_log(root, "error", f"{type(e).__name__}: {e}")
        return {"status": "error", "why": f"{type(e).__name__}"}


def _search_levels(root: Path, ws: str | None) -> list[str]:
    target = config.resolve_target(root, ws)
    if target.type == "self":
        return ["self", "me"] + [index.level_for(w) for w in config.load_workspaces(root)]
    level = f"team:{target.name}" if target.type == "team" else target.name
    return [level] + (["me"] if _reads_me(target) else [])


def _rel(root: Path, p: str) -> str:
    try:
        return Path(p).relative_to(root).as_posix()
    except ValueError:
        return p.replace("\\", "/")


def search(text: str, *, ws: str | None = None, past: bool = False, sensitive: bool = False,
           tag: str | None = None, category: str | None = None, limit: int = 50,
           since: str | None = None, before: str | None = None) -> dict:
    for name, d in (("since", since), ("before", before)):
        if d and not re.match(r"^\d{4}-\d{2}-\d{2}$", d):
            raise AtlasError("bad_date", f"--{name} '{d}' is not a date. Use YYYY-MM-DD.")
    root = config.get_root()
    levels = _search_levels(root, ws)
    conn = index.connect()
    try:
        index.ensure_fresh(conn, root)
        raw_hits = index.query(conn, text, levels=levels, past=past, sensitive=sensitive,
                            tag=tag, category=category, limit=limit, since=since, before=before)
    finally:
        conn.close()
    hits = []
    for h in raw_hits:
        if index.recheck(h, root):
            h["rel"] = _rel(root, h["file"])
            hits.append(h)
        else:
            _reindex(root, Path(h["file"]), force=True)
    lines = [f"{h['rel']}:{h['line_no']}: {h['raw']}" for h in hits]
    return {"ok": True, "method": "sqlite", "hits": hits,
            "message": "\n".join(lines) if lines else "No matches."}


# ================================================================ fileops

FIXED = {"AGENTS.md", "memory.md", "me.md", "CLAUDE.md"}


def _resolve(target: config.Target, path: str, *, writing: bool) -> tuple[Path, Path]:
    """The absolute file and its path relative to the workspace. Markdown only, never internal."""
    if not path or not path.strip():
        raise AtlasError("bad_file", "Give a file path, for example Notes/plan.md.")
    root = config.get_root()
    p = _target_path(root, target, path.strip())
    rel = p.relative_to(target.dir.resolve())
    if p.suffix.lower() != ".md" or ".atlas" in rel.parts or p.is_dir():
        raise AtlasError("bad_file", f"'{path}' is not a Markdown file Atlas can use. Only .md files, never inside .atlas.")
    if writing and rel.parts[0] == "Archive":
        raise AtlasError("bad_file", "Archive is managed by Atlas. Write somewhere else.")
    return p, rel


def _target(ws: str | None) -> tuple[Path, config.Target]:
    root = config.get_root()
    return root, config.need_self(root, config.resolve_target(root, ws))


def _unique(dest: Path) -> Path:
    n, cand = 1, dest
    while cand.exists():
        n += 1
        cand = dest.with_name(f"{dest.stem}-{n}{dest.suffix}")
    return cand


def _body(text: str | None) -> str:
    if text is None or not text.strip():
        raise AtlasError("no_content", "Nothing to write. Pass --text, or pipe the content on stdin.")
    return text.replace("\r\n", "\n")


def _ready(text: str, target: config.Target) -> str:
    out = scan.check_file_text(text, target.dir)
    return out if out.endswith("\n") else out + "\n"


def _paired_personal(root: Path, team: str) -> str | None:
    for w in config.load_workspaces(root):
        if w.type == "personal" and w.settings.get("team") == team:
            return w.name
    return None


def _team_guard(root: Path, target: config.Target, text: str, share: bool, old: str = "") -> str:
    """A team workspace never gets personal or confidential lines unless the user said share.

    Only lines that are new (not already in the old file) are checked. With share, the flagged
    new bullet lines are written with a [sensitive] tag.
    """
    if target.type != "team":
        return text
    words = scan.sensitive_words(config.self_dir(root))
    before = set(old.split("\n"))
    fresh = [ln for ln in text.split("\n") if ln not in before]
    kinds = scan.team_flags("\n".join(fresh), words)
    if not kinds:
        return text
    if not share:
        home = _paired_personal(root, target.name)
        where = f"the personal workspace '{home}'" if home else "a personal workspace"
        raise AtlasError("team_sensitive",
                         f"This looks personal or confidential for team workspace '{target.name}' "
                         f"({', '.join(kinds)}). Nothing was written. Keep it in {where}, "
                         "or pass --share to write it to the team anyway.")
    lines = text.split("\n")
    for i, ln in enumerate(lines):
        if ln not in before and ln.startswith("- ") and scan.team_flags(ln, words):
            lines[i] = scan.add_sensitive_tag(ln)
    return "\n".join(lines)


def team_guard(root: Path, target: config.Target, text: str, share: bool, old: str = "") -> str:
    """Public form of the team guard, for other modules that write into a level (the AI Toolkit)."""
    return _team_guard(root, target, text, share, old)


def fetch(path: str | None = None, *, ws: str | None = None, sensitive: bool = False) -> dict:
    if not path:
        return load(ws)
    root, target = _target(ws)
    p, rel = _resolve(target, path, writing=False)
    if not p.exists():
        raise AtlasError("file_missing", f"No file {rel.as_posix()} in {target.name}.")
    text, _ = files.read_text(p)
    if not sensitive:
        text = _without_sensitive(text)
    return {"ok": True, "path": str(p), "text": text, "message": text}


def _title(p: Path) -> str:
    t = p.stem.replace("-", " ").replace("_", " ").strip()
    return t[:1].upper() + t[1:]


def create_folder(path: str, *, ws: str | None = None) -> dict:
    """Make a folder inside the workspace (never inside .atlas or Archive)."""
    root, target = _target(ws)
    clean = (path or "").strip().rstrip("/\\")
    if not clean:
        raise AtlasError("bad_file", "Give a folder path, for example Projects/website/.")
    p = _target_path(root, target, clean)
    rel = p.relative_to(target.dir.resolve())
    if ".atlas" in rel.parts or rel.parts[0] == "Archive":
        raise AtlasError("bad_file", "Archive and .atlas are managed by Atlas. Make the folder somewhere else.")
    if p.exists() and not p.is_dir():
        raise AtlasError("file_exists", f"{rel.as_posix()} is a file, not a folder.")
    if p.is_dir():
        return {"ok": True, "status": "exists", "path": str(p), "message": f"{rel.as_posix()}/ already exists."}
    p.mkdir(parents=True)
    return {"ok": True, "status": "created", "path": str(p), "message": f"Created folder {rel.as_posix()}/."}


@_tracked("create")
def create_file(path: str, text: str | None = None, *, ws: str | None = None, template: str | None = None,
                share: bool = False, whole: bool = False) -> dict:
    """Make a new Markdown file: from a note template, or a plain front matter header, plus any text.

    whole: text is the entire file, front matter included (Atlas adds no header of its own)."""
    root, target = _target(ws)
    if whole:
        p, rel = _resolve(target, path, writing=True)
        if p.exists():
            raise AtlasError("file_exists", f"{rel.as_posix()} already exists. Use add to append or update to replace it.")
        body = _ready(_team_guard(root, target, _body(text), share), target)
        files.write_text(p, body)
        _reindex(root, p)
        return {"ok": True, "status": "created", "path": str(p), "message": f"Created {rel.as_posix()}."}
    date = None
    if template in PAGE_TYPES:
        clean = (path or "").replace("\\", "/")
        if template == "event":
            m = _DATED.match(Path(clean).name)
            date = m.group(1) if m else files.today()
            if not m:  # event pages are named by date, so they sort and stay unique
                clean = str(Path(clean).with_name(f"{date}-{Path(clean).name}").as_posix())
        if "/" not in clean:  # a bare name goes to the configured folder; a path is used as given
            clean = f"{config.places(root, target)[template]}/{clean}"
        path = clean
    p, rel = _resolve(target, path, writing=True)
    title = _title(p)
    if date:
        title = _title(Path(p.name[len(date) + 1:] or p.name))
    start = (_render(note_template(root, template), target.name, title, date) if template else
             f"---\ntitle: {title}\ntype: note\ntags: []\naliases: []\n---\n# {title}\n")
    if p.exists():
        raise AtlasError("file_exists", f"{rel.as_posix()} already exists. Use add to append or update to replace it.")
    extra = text.replace("\r\n", "\n").strip("\n") if text and text.strip() else ""
    extra = _team_guard(root, target, extra, share) if extra else extra
    body = _ready(start + ("\n" if not start.endswith("\n") else "") + (("\n" + extra) if extra else ""), target)
    files.write_text(p, body)
    r = {"ok": True, "status": "created", "path": str(p), "message": f"Created {rel.as_posix()}."}
    if extra and _is_memory_file(root, target, p):
        files.write_text(p, _date_new_lines(body, start))
        checked = _check_new_lines(root, target, files.read_text(p)[0], start)
        r.update(lines=checked, warnings=[w for c in checked for w in c["warnings"]],
                 similar=[s for c in checked for s in c["similar"]])
    _reindex(root, p)
    return _with_link_hints(r, root, target, extra, p)


# ---------------------------------------------------------------- memory lines (dates, repeats, similar lines)

DEFAULT_LIMITS = {"memory.md": 150, "brief.md": 30, "me.md": 80}


def _is_subject(p: Path) -> bool:
    try:
        with open(p, encoding="utf-8", errors="replace") as f:
            head = f.read(2048)
    except OSError:
        return False
    meta, _ = files.split_front_matter(head + ("\n---\n" if head.count("---") < 2 else ""))
    return str(meta.get("type") or "") == "subject"


_SUBJECT_NAME = re.compile(r"^(?:atlas-)?notes(?:-\d{4})?\.md$")


def memory_files(root: Path, target: config.Target) -> list[Path]:
    """Files whose lines get dates, counts and conflict checks: the limits files at the top of the
    level, plus the subject files Atlas made for overflow (front matter type: subject)."""
    limits = config.read_atlas(root).get("limits") or DEFAULT_LIMITS
    base = target.dir
    out = [base / n for n in limits if (base / n).is_file()]
    for dirpath, dirnames, filenames in os.walk(base):
        if Path(dirpath) == base:  # Atlas upkeep and copies of other tools' setup are never memory
            dirnames[:] = [d for d in dirnames if d not in ("Archive", "AI-Toolkit")]
        dirnames[:] = sorted(d for d in dirnames if d not in scan._SKIP_DIRS)
        for fn in sorted(filenames):
            # only names Atlas gives to subject files, so other notes are never opened
            if _SUBJECT_NAME.match(fn) and not (Path(dirpath) == base and fn in limits):
                q = Path(dirpath) / fn
                if _is_subject(q):
                    out.append(q)
    return out


def _is_memory_file(root: Path, target: config.Target, p: Path) -> bool:
    return p.resolve() in {m.resolve() for m in memory_files(root, target)}


def _dated(raw: str) -> str:
    ln = files.parse_line(raw)
    if not ln or ln.date or ln.category == "pointer":
        return raw
    ln.added, ln.date, ln.date_kind = files.today(), files.today(), "added"
    return files.format_parsed(ln)


def _date_new_lines(text: str, old: str = "") -> str:
    before = set(old.split("\n"))
    return "\n".join(_dated(x) if x not in before else x for x in text.split("\n"))


def repo_tag(root: Path, target: config.Target) -> str | None:
    """The tag every new memory line gets in a coding workspace: the linked repo holding the current
    folder (deepest wins), else the only linked repo, else the workspace name."""
    ws = _workspace(root, target.name) if target.type != "self" else None
    if not ws or not config.is_coding(ws):
        return None
    repos = [Path(r) for r in ws.settings.get("repos") or []]
    name = ws.name
    try:
        here = Path.cwd().resolve()
        inside = [r for r in repos if here == r.resolve() or r.resolve() in here.parents]
    except OSError:
        inside = []
    if inside:
        name = max(inside, key=lambda r: len(r.resolve().parts)).name
    elif len(repos) == 1:
        name = repos[0].name
    return re.sub(r"-+", "-", re.sub(r"[^\w-]+", "-", name.lower())).strip("-") or None


def _with_tag(raw: str, tag: str) -> str:
    ln = files.parse_line(raw)
    if not ln or ln.category == "pointer" or tag in [t.lower() for t in ln.tags]:
        return raw
    i = raw.find("[[")
    tail_at = min([m.start() for m in re.finditer(r"\s\((?:src|added|learned|frequency) ", raw)] or [len(raw)])
    at = i if 0 <= i < tail_at else tail_at
    return raw[:at].rstrip() + f" #{tag}" + (" " + raw[at:].lstrip() if raw[at:].strip() else "")


def _type_warning(ln: files.Line) -> str | None:
    cat = (ln.category or "").lower()
    if cat in files.TYPES or cat == "pointer":
        return None
    if cat == "rule":
        return "Rules go in AGENTS.md, not memory. Saved as written."
    return (f"'{ln.category}' is not a memory type. Use one of: {', '.join(files.TYPES)}. Saved as written."
            if cat else f"No type. Start the line with one of: {', '.join(files.TYPES)}. Saved as written.")


_RELATION = re.compile(r"^[a-z][a-z_]*\s+\[\[[^\]]+\]\]$")


def memory_bullets(lines: list[str]) -> list[tuple[int, files.Line]]:
    """The memory lines of a file: bullets after the front matter, leaving out pointers, [sensitive]
    lines and typed relations such as "- part_of [[X]]". Used by add, settle and dreaming alike."""
    out = []
    for i in range(files.fm_end(lines), len(lines)):
        ln = files.parse_line(lines[i])
        if (ln and not ln.sensitive and ln.category != "pointer"
                and not (ln.category is None and _RELATION.match(ln.text))):
            out.append((i, ln))
    return out


def _candidates(root: Path, target: config.Target) -> list[tuple[Path, int, files.Line]]:
    """Every current memory line in the level's memory files: (file, 0-based index, line)."""
    out = []
    for p in memory_files(root, target):
        lines = files.read_text(p, errors="replace")[0].split("\n")
        out += [(p, i, ln) for i, ln in memory_bullets(lines)]
    return out


def _edit(path: Path, changes: dict[int, str | None]) -> None:
    """Change lines by 0-based index (None removes it), keeping the file's newline style."""
    lines, nl = files._load_lines(path)
    for i in sorted(changes, reverse=True):
        if changes[i] is None:
            del lines[i]
        else:
            lines[i] = changes[i]
    files._save_lines(path, lines, nl)


def _rel_to(target: config.Target, p: Path) -> str:
    return p.resolve().relative_to(target.dir.resolve()).as_posix()


def similar_lines(root: Path, target: config.Target, ln: files.Line, exclude: tuple[Path, int] | None = None,
                  cands: list | None = None) -> list[dict]:
    """Up to 5 current memory lines close enough for an AI to judge, best first."""
    scored = []
    for p, i, c in (cands if cands is not None else _candidates(root, target)):
        if exclude and p.resolve() == exclude[0].resolve() and i == exclude[1]:
            continue
        sc = files.similarity(ln, c)
        if sc >= 0.5:
            scored.append((sc, c.date or "", p, i, c))
    scored.sort(key=lambda t: (-t[0], t[1]), reverse=False)
    return [{"file": _rel_to(target, p), "line_no": i + 1, "raw": c.raw, "date": c.date, "frequency": c.frequency}
            for _, _, p, i, c in scored[:5]]


_DATED = re.compile(r"^(\d{4}-\d{2}-\d{2})-")
_LINKED = re.compile(r"\[\[[^\]]*\]\]")


def _level(target: config.Target) -> str:
    return "self" if target.type == "self" else f"team:{target.name}" if target.type == "team" else target.name


def link_hints(root: Path, target: config.Target, text: str, skip: Path | None = None) -> list[dict]:
    """Person and event pages of this level whose title or alias appears in text without a [[link]].
    Whole words, exact case, names of 3 letters or more. The AI adds the link; Atlas never rewrites text."""
    plain = _LINKED.sub(" ", text or "")
    if not plain.strip():
        return []
    conn = index.connect()
    try:
        rows = conn.execute("select path, title, type, aliases from files where workspace=? and archived=0 "
                            "and sensitive=0 and type in (?,?,?) order by path", (_level(target),) + PAGE_TYPES).fetchall()
    finally:
        conn.close()
    base, out = target.dir.resolve(), []
    for row in rows:
        p = Path(row["path"])
        if skip is not None and p.resolve() == Path(skip).resolve():
            continue
        title = row["title"] or p.stem
        for name in [title] + list(json.loads(row["aliases"] or "[]")):
            name = str(name).strip()
            if len(name) >= 3 and re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)", plain):
                try:
                    rp = p.resolve().relative_to(base).as_posix()
                except ValueError:
                    rp = row["path"]
                out.append({"name": name, "page": title, "type": row["type"], "path": rp, "link": f"[[{title}]]"})
                break
    return out


PAGE_SUGGEST_LINKS = 5   # a name linked this often with no page is worth a page
PAGE_STALE_DAYS = 90


def page_suggestions(ws: str | None = None, *, conn=None) -> dict:
    """Report only, for the AI pass after dreaming: names linked often with no page (missing), person, event
    and topic pages nothing links to (orphans), and pages untouched for 90 days while newer lines link to them."""
    root, target = _target(ws)
    own = conn is None
    if own:
        conn = index.connect()
        index.ensure_fresh(conn, root)
    level, base = _level(target), target.dir.resolve()

    def rel(path: str) -> str:
        try:
            return Path(path).resolve().relative_to(base).as_posix()
        except ValueError:
            return path
    try:
        missing = [{"name": r_["name"], "links": r_["n"]} for r_ in conn.execute(
            "select min(target_name) name, count(*) n from links where workspace=? and target_file is null "
            "and lower(target_name) not in ('me', '...') group by lower(target_name) having count(*) >= ? "
            "order by n desc, name", (level, PAGE_SUGGEST_LINKS))]
        today = datetime.date.fromisoformat(files.today())
        orphans, stale = [], []
        for f in conn.execute("select path, title, type, modified from files where workspace=? and archived=0 "
                              "and sensitive=0 and type in (?,?,?) order by path", (level,) + PAGE_TYPES).fetchall():
            linked = conn.execute("select l.from_file, ln.date from links l left join lines ln on ln.file=l.from_file "
                                  "and ln.line_no=l.from_line where l.target_file=? and l.from_file!=?",
                                  (f["path"], f["path"])).fetchall()
            item = {"path": rel(f["path"]), "title": f["title"], "type": f["type"]}
            if not linked:
                orphans.append(item)
                continue
            mdate = datetime.date.fromtimestamp((f["modified"] or 0) / 1e9)
            newer = [x for x in linked if x["date"] and x["date"] > mdate.isoformat()]
            if (today - mdate).days > PAGE_STALE_DAYS and newer:
                stale.append(dict(item, last_edit=mdate.isoformat(), newer_lines=len(newer)))
    finally:
        if own:
            conn.close()
    return {"missing": missing, "orphans": orphans, "stale": stale}


def _with_link_hints(r: dict, root: Path, target: config.Target, text: str, skip: Path | None) -> dict:
    hints = link_hints(root, target, text, skip)
    r["link_hints"] = hints
    if hints:
        r["message"] += " Names with pages, add the links: " + ", ".join(
            f"{h['name']} -> {h['link']}" for h in hints) + "."
    return r


def tag_hints(root: Path, target: config.Target, ln: files.Line, cands: list | None = None) -> list[str]:
    """Tags already in use that fit the line, when it has no topic tag or uses a new one."""
    cands = cands if cands is not None else _candidates(root, target)
    used: dict[str, int] = {}
    for _, _, c in cands:
        for t in c.tags:
            used[t.lower()] = used.get(t.lower(), 0) + 1
    mine = [t.lower() for t in ln.tags if t.lower() != "important"]
    if mine and all(t in used for t in mine):
        return []
    near: dict[str, float] = {}
    for _, _, c in cands:
        sc = files.similarity(ln, c)
        if sc > 0:
            for t in c.tags:
                if t.lower() != "important":
                    near[t.lower()] = near.get(t.lower(), 0) + sc
    pick = sorted(near, key=lambda t: (-near[t], -used[t], t))
    pick += sorted((t for t in used if t not in near and t != "important"), key=lambda t: (-used[t], t))
    return [t for t in pick if t not in mine][:5]


def _after_add(root: Path, target: config.Target, p: Path, count: int) -> list[dict]:
    """Check the last `count` lines just written to memory file p: combine a safe repeat, else
    return similar lines, type warnings and tag hints."""
    strict = target.type == "team"
    out = []
    lines, _ = files._load_lines(p)
    i = len(lines) - count
    while True:
        lines, _ = files._load_lines(p)
        if i >= len(lines):
            break
        ln = files.parse_line(lines[i])
        i += 1
        if not ln or ln.category == "pointer":
            continue
        here = i - 1
        res = {"saved": ln.raw, "merged": False, "similar": [], "warnings": [], "tag_hints": []}
        w = _type_warning(ln)
        if w:
            res["warnings"].append(w)
        if ln.sensitive:
            out.append(res)
            continue
        cands = [c for c in _candidates(root, target) if not (c[0].resolve() == p.resolve() and c[1] == here)]
        key = files.safe_key(ln, strict=strict)
        twin = next((c for c in cands if files.safe_key(c[2], strict=strict) == key), None)
        if twin:
            op, oi, old = twin
            merged = files.merge_lines(old, ln)
            if op.resolve() == p.resolve():
                _edit(p, {here: merged.raw, oi: None})
            else:
                _edit(p, {here: merged.raw})
                _edit(op, {oi: None})
            hist = _history_file(target)
            files.history_append(hist, started=old.since or old.date, ended=files.today(),
                                 file=_rel_to(target, op), text=old.raw[2:], reason=f"merged_into {_rel_to(target, p)}")
            if merged.raw != ln.raw:  # so undo --line puts back the line exactly as it was written
                files.history_append(hist, started=None, ended=files.today(), file=_rel_to(target, p),
                                     text=ln.raw[2:], reason=f"settle_changed_to {merged.raw[2:]}")
            res.update(saved=merged.raw, merged=True)
            if op.resolve() == p.resolve() and oi < here:
                i -= 1  # a line above moved out, so the next new line is one up
        else:
            res["similar"] = similar_lines(root, target, ln, cands=cands)
            res["tag_hints"] = tag_hints(root, target, ln, cands=cands)
        out.append(res)
    return out


_FREQ_MARK = re.compile(r"\s*\(frequency \d+, since \d{4}-\d{2}-\d{2}\)")


def _restore_counts(text: str, old: str) -> str:
    """A whole-file write that drops "(frequency N, since date)" from an otherwise unchanged line keeps it."""
    before = set(old.split("\n"))
    counted = {_FREQ_MARK.sub("", x): x for x in before if _FREQ_MARK.search(x)}
    return "\n".join(counted.get(x, x) if x not in before else x for x in text.split("\n"))


def _check_new_lines(root: Path, target: config.Target, text: str, old: str) -> list[dict]:
    """Warnings and similar lines for each bullet line that was not in the old text."""
    before = set(old.split("\n"))
    cands = _candidates(root, target)
    out = []
    for x in text.split("\n"):
        ln = files.parse_line(x) if x not in before else None
        if not ln or ln.category == "pointer":
            continue
        w = _type_warning(ln)
        sim = [] if ln.sensitive else [s for s in similar_lines(root, target, ln, cands=cands) if s["raw"] != ln.raw]
        out.append({"saved": ln.raw, "warnings": [w] if w else [], "similar": sim})
    return out


def _review_key(ln: files.Line) -> str:
    """Type, link titles and words. A link counts by its shown title, so dreaming rewriting
    [[Acme]] to [[acme-file|Acme]] does not reopen the pair, while [[Globex]] is still a new pair."""
    k = files.safe_key(ln)
    titles = sorted(((m.group(2) or m.group(1)).strip().lower()
                     for m in re.finditer(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|([^\]]*))?\]\]", ln.text)))
    return hashlib.sha1(repr((k[0], tuple(titles), k[2])).encode("utf-8")).hexdigest()[:12]


def _reviewed_file(target: config.Target) -> Path:
    return target.dir / ".atlas" / "reviewed.md"


def is_reviewed(target: config.Target, a: files.Line, b: files.Line) -> bool:
    """True when the user or an AI already settled this pair as both true."""
    p = _reviewed_file(target)
    if not p.exists():
        return False
    pair = " ".join(sorted((_review_key(a), _review_key(b))))
    return any(x.strip().endswith(pair) for x in p.read_text(encoding="utf-8", errors="replace").split("\n"))


SETTLE_HOW = ("same", "replaced", "rejected", "both")


def _find_once(target: config.Target, paths: list[Path], raw: str, what: str) -> tuple[Path, int]:
    hits = []
    for q in paths:
        if not q.exists():
            continue
        lines, _ = files._load_lines(q)
        hits += [(q, i) for i, x in enumerate(lines) if x == raw]
    if not hits:
        raise AtlasError("line_not_found", f"The {what} line was not found as written. It may have changed: "
                                           "fetch the file again and pass the exact line.")
    if len(hits) > 1:
        raise AtlasError("line_not_unique", f"The {what} line appears {len(hits)} times. Fetch the files and remove "
                                            "the extra copy first, or settle with a line that appears once.")
    return hits[0]


@_tracked("settle")
def settle(path: str, old: str, new: str, *, how: str, ws: str | None = None, confirmed: bool = False) -> dict:
    """Settle two similar memory lines: same (combine), replaced (new wins), rejected (old wins) or both (keep)."""
    if how not in SETTLE_HOW:
        raise AtlasError("bad_arguments", f"--as must be one of: {', '.join(SETTLE_HOW)}.")
    root, target = _target(ws)
    old, new = old.rstrip("\r\n"), new.rstrip("\r\n")
    if not old.strip() or not new.strip():
        raise AtlasError("no_line", "Settle needs the exact old line (--settle) and the new line (--with), as shown in similar.")
    scan.check_write(new, target.dir)
    if target.type == "team" and how != "both" and not confirmed:
        raise AtlasError("needs_confirmation", f"'{target.name}' is a team workspace and someone else may have written "
                                               "these lines. Ask the user, then pass --confirmed.")
    p, rel = _resolve(target, path, writing=True)
    op, oi = _find_once(target, [p], old, "old")
    mems = memory_files(root, target)
    np_, ni = _find_once(target, mems if any(m.resolve() == p.resolve() for m in mems) else mems + [p], new, "new")
    if op.resolve() == np_.resolve() and oi == ni:
        raise AtlasError("bad_arguments", "The old and new lines are the same line.")
    o, n = files.parse_line(old), files.parse_line(new)
    if not o or not n:
        raise AtlasError("bad_arguments", "Both lines must be memory lines starting with '- '.")
    hist, today = _history_file(target), files.today()
    orel, nrel = _rel_to(target, op), _rel_to(target, np_)

    def change(q: Path, edits: dict[int, str | None]) -> None:
        if edits:
            _edit(q, edits)

    if how == "both":
        f = _reviewed_file(target)
        f.parent.mkdir(parents=True, exist_ok=True)
        with open(f, "a", encoding="utf-8", newline="") as fh:
            fh.write(f"- {today} {' '.join(sorted((_review_key(o), _review_key(n))))}\n")
        saved = None
    elif how == "rejected":
        change(np_, {ni: None})
        files.history_append(hist, started=n.since or n.date, ended=today, file=nrel, text=new[2:],
                             reason=f"rejected_for {o.src or 'unknown'}")
        saved = old
    else:
        if how == "same":
            survivor = files.merge_lines(o, n)
            reason = f"merged_into {nrel}"
        else:
            survivor = files.Line(**{**n.__dict__})
            if o.important and not n.important:
                survivor.important = True
                survivor.tags = survivor.tags + ["important"]
            survivor.raw = files.format_parsed(survivor)
            reason = f"superseded_by {n.src or 'unknown'}"
        saved = survivor.raw
        if op.resolve() == np_.resolve():
            change(np_, {ni: saved, oi: None})
        else:
            change(np_, {ni: saved})
            change(op, {oi: None})
        files.history_append(hist, started=o.since or o.date, ended=today, file=orel, text=old[2:], reason=reason)
        if saved != new:
            files.history_append(hist, started=None, ended=today, file=nrel, text=new[2:],
                                 reason=f"settle_changed_to {saved[2:]}")
    _reindex(root, None)
    msg = {"same": "Combined into one line.", "replaced": "The new line replaces the old one (kept in history).",
           "rejected": "The old line stays; the new one is in history.",
           "both": "Both lines stay and the pair will not be raised again."}[how]
    return {"ok": True, "status": "settled", "how": how, "saved": saved, "message": msg}


def _preview(root: Path, target: config.Target, p: Path, rel: Path, new: str, mem: bool) -> dict:
    """What add would do, without writing: each line as it would be saved, merges, similar lines,
    tag hints and link hints. The AI shows these to the user and writes after a yes."""
    strict = target.type == "team"
    cands = _candidates(root, target) if mem else []
    lines = []
    for x in new.rstrip("\n").split("\n"):
        ln = files.parse_line(x)
        res = {"saved": x, "merged": False, "similar": [], "warnings": [], "tag_hints": []}
        if ln and mem and ln.category != "pointer":
            w = _type_warning(ln)
            if w:
                res["warnings"].append(w)
            if not ln.sensitive:
                key = files.safe_key(ln, strict=strict)
                twin = next((c for c in cands if files.safe_key(c[2], strict=strict) == key), None)
                if twin:
                    res.update(saved=files.merge_lines(twin[2], ln).raw, merged=True)
                else:
                    res["similar"] = similar_lines(root, target, ln, cands=cands)
                    res["tag_hints"] = tag_hints(root, target, ln, cands=cands)
        lines.append(res)
    r = {"ok": True, "status": "preview", "path": str(p), "lines": lines,
         "message": f"Preview only, nothing written to {rel.as_posix()}."}
    if len(lines) == 1:
        r.update(lines[0])
    r = _with_link_hints(r, root, target, new, p)
    if r["link_hints"] or any(x["tag_hints"] for x in lines):
        r["message"] += " Show the suggested links and tags, confirm with the user, then add without --preview."
    return r


@_tracked("add")
def add(path: str, text: str | None, *, ws: str | None = None, share: bool = False, preview: bool = False) -> dict:
    """Append to an existing file. Use create_file to make a new one. preview: report, write nothing."""
    root, target = _target(ws)
    p, rel = _resolve(target, path, writing=True)
    if not p.exists():
        raise AtlasError("file_missing", f"No file {rel.as_posix()} in {target.name}. Use create to make it.")
    old, nl = files.read_text(p)
    new = _ready(_team_guard(root, target, _body(text), share), target)
    mem = _is_memory_file(root, target, p)
    if mem:
        tag = repo_tag(root, target)
        if tag:
            new = "\n".join(_with_tag(x, tag) for x in new.split("\n"))
        new = _date_new_lines(new)
    if preview:
        return _preview(root, target, p, rel, new, mem)
    files.write_text(p, (old if old.endswith("\n") or not old else old + "\n") + new, nl)
    r = {"ok": True, "status": "appended", "path": str(p), "message": f"Appended to {rel.as_posix()}."}
    if mem:
        count = len(new.rstrip("\n").split("\n"))
        checked = _after_add(root, target, p, count)
        r["lines"] = checked
        if len(checked) == 1:
            r.update(checked[0])
        merged = [c for c in checked if c["merged"]]
        if merged:
            r["status"] = "merged"
            r["message"] = (f"Combined with a line already in memory ({len(merged)} line"
                            f"{'s' if len(merged) > 1 else ''}). " + r["message"])
        if any(c["similar"] for c in checked):
            r["message"] += " Similar lines found: settle each with atlas update --settle."
    _reindex(root, None)
    r = _with_link_hints(r, root, target, new, p)
    link = re.search(r"\[\[([^\]|#]+)", new)
    if link:
        return files.with_next(r, f"see what else connects: atlas search --related {link.group(1).strip()}.")
    return files.with_next(r, "add a [[link]] to a project or person so this line connects in search and the graph.")


@_tracked("update")
def update(path: str, text: str | None, *, ws: str | None = None, share: bool = False) -> dict:
    root, target = _target(ws)
    p, rel = _resolve(target, path, writing=True)
    if not p.exists():
        raise AtlasError("file_missing", f"No file {rel.as_posix()} in {target.name}. Use create to make it.")
    old, nl = files.read_text(p)
    body = _ready(_team_guard(root, target, _body(text), share, old), target)
    mem = _is_memory_file(root, target, p)
    if mem:
        body = _date_new_lines(_restore_counts(body, old), old)
    if old == body:
        return {"ok": True, "status": "unchanged", "path": str(p), "message": f"{rel.as_posix()} is already up to date."}
    keep = _unique(target.dir.resolve() / "Archive" / "versions"
                   / f"{rel.as_posix()[:-3].replace('/', '__')}-{files.today()}.md")
    keep.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(p, keep)
    files.write_text(p, body, nl)
    files.history_append(_history_file(target), started=None, ended=files.today(), file=rel.as_posix(),
                         text=f"file updated, old version in Archive/versions/{keep.name}", reason="updated by user")
    _reindex(root, None)
    r = {"ok": True, "status": "updated", "path": str(p), "old_version": str(keep),
         "message": f"Updated {rel.as_posix()}. Old version kept at Archive/versions/{keep.name}."}
    if mem:
        checked = _check_new_lines(root, target, body, old)
        r.update(lines=checked, warnings=[w for c in checked for w in c["warnings"]],
                 similar=[s for c in checked for s in c["similar"]])
        if r["similar"]:
            r["message"] += " Similar lines found: settle each with atlas update --settle."
    before = set(old.split("\n"))
    return _with_link_hints(r, root, target, "\n".join(x for x in body.split("\n") if x not in before), p)


@_tracked("delete")
def delete(path: str, *, ws: str | None = None) -> dict:
    root, target = _target(ws)
    p, rel = _resolve(target, path, writing=True)
    if not p.exists():
        raise AtlasError("file_missing", f"No file {rel.as_posix()} in {target.name}.")
    if len(rel.parts) == 1 and rel.name in FIXED:
        raise AtlasError("bad_file", f"{rel.name} is a fixed file and cannot be deleted. Use update to change it.")
    dest = _unique(target.dir.resolve() / "Archive" / "deleted" / rel)
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(p), str(dest))
    files.history_append(_history_file(target), started=None, ended=files.today(), file=rel.as_posix(),
                         text=f"file deleted, moved to Archive/deleted/{dest.relative_to(dest.parents[len(rel.parts) - 1]).as_posix()}",
                         reason="deleted by user")
    _reindex(root, None)
    return {"ok": True, "status": "deleted", "from": str(p), "to": str(dest),
            "message": f"Deleted {rel.as_posix()}. It is in Archive/deleted/ if you need it back."}


# ================================================================ graph

def _open(ws: str | None):
    root = config.get_root()
    levels = _search_levels(root, ws)
    conn = index.connect()
    try:
        index.ensure_fresh(conn, root)
    except Exception:
        conn.close()
        raise
    return root, levels, conn


def _marks(levels: list[str]) -> str:
    return ",".join("?" * len(levels))


def _unique_stems(rows) -> set[str]:
    seen: dict[str, int] = {}
    for r in rows:
        s = Path(r["path"]).stem.lower()
        seen[s] = seen.get(s, 0) + 1
    return {s for s, n in seen.items() if n == 1}


def _name_forms(conn, levels: list[str], name: str) -> set[str]:
    """The name plus the title, aliases and (unique) file name of every visible file it identifies."""
    key = name.strip().lower()
    forms = {key}
    rows = conn.execute(
        f"select path, title, aliases from files where workspace in ({_marks(levels)})", levels).fetchall()
    unique = _unique_stems(rows)
    for r in rows:
        names = [str(r["title"]).lower()] + [str(a).lower() for a in json.loads(r["aliases"] or "[]")]
        stem = Path(r["path"]).stem.lower()
        if stem in unique:
            names.append(stem)
        if key in names:
            forms.update(names)
    return forms


def tags(*, ws: str | None = None) -> dict:
    root, levels, conn = _open(ws)
    try:
        counts: dict[str, int] = {}
        if levels:
            m = _marks(levels)
            line_tags = conn.execute(
                f"select t.tag from tags t join lines l on l.id=t.line_id"
                f" where l.workspace in ({m}) and l.state='current' and l.sensitive=0", levels)
            file_tags = conn.execute(
                f"select t.tag from tags t join files f on f.path=t.file"
                f" where t.line_id is null and f.workspace in ({m}) and f.archived=0 and f.sensitive=0", levels)
            for (tag,) in list(line_tags) + list(file_tags):
                counts[tag] = counts.get(tag, 0) + 1
    finally:
        conn.close()
    out = [{"tag": t, "count": c} for t, c in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))]
    msg = "\n".join(f"{t['count']:>4}  #{t['tag']}" for t in out) or "No tags."
    return {"ok": True, "message": msg, "tags": out}


def backlinks(name: str, *, ws: str | None = None, past: bool = False, sensitive: bool = False) -> dict:
    root, levels, conn = _open(ws)
    try:
        hits = []
        if levels:
            forms = sorted(_name_forms(conn, levels, name))
            where = [f"l.workspace in ({_marks(levels)})", f"lower(k.target_name) in ({_marks(forms)})"]
            if not past:
                where.append("l.state='current'")
            if not sensitive:
                where.append("l.sensitive=0")
            sql = ("select distinct l.file, l.workspace, l.line_no, l.raw, l.state, k.relation"
                   " from links k join lines l on l.file=k.from_file and l.line_no=k.from_line"
                   f" where {' and '.join(where)}"
                   " order by (l.state='past'), l.file, l.line_no, k.relation")
            for r in conn.execute(sql, levels + forms):
                hits.append({"file": r["file"], "rel": _rel(root, r["file"]),
                             "level": r["workspace"], "line_no": r["line_no"], "raw": r["raw"],
                             "relation": r["relation"], "state": r["state"]})
    finally:
        conn.close()
    if hits:
        msg = "\n".join(f"{h['rel']}:{h['line_no']}: {h['raw']}" for h in hits)
    else:
        msg = f"Nothing links to {name}."
    return {"ok": True, "message": msg, "name": name, "hits": hits}


def related(name: str, *, depth: int = 2, relation: str | None = None, ws: str | None = None,
            past: bool = False, sensitive: bool = False) -> dict:
    if not isinstance(depth, int) or not 1 <= depth <= 5:
        raise AtlasError("bad_depth", f"Depth must be between 1 and 5, not {depth}.")
    root, levels, conn = _open(ws)
    try:
        canon: dict[str, str] = {}   # lowercase title or alias -> lowercase title
        shown: dict[str, str] = {}   # lowercase title -> title as written
        edges = []
        if levels:
            m = _marks(levels)
            rows = conn.execute(f"select path, title, aliases from files where workspace in ({m})", levels).fetchall()
            unique = _unique_stems(rows)
            for r in rows:
                t = str(r["title"])
                canon.setdefault(t.lower(), t.lower())
                shown.setdefault(t.lower(), t)
                for a in json.loads(r["aliases"] or "[]"):
                    canon.setdefault(str(a).lower(), t.lower())
            for r in rows:  # file names last, as Obsidian resolves them, and only when unique
                stem = Path(r["path"]).stem.lower()
                if stem in unique:
                    canon.setdefault(stem, str(r["title"]).lower())
            where = [f"l.workspace in ({m})"]
            if not past:
                where.append("l.state='current'")
            if not sensitive:
                where.append("l.sensitive=0")
            sql = ("select distinct f.title, k.target_name, k.relation, l.file, l.workspace, l.line_no, l.raw, l.state"
                   " from links k join lines l on l.file=k.from_file and l.line_no=k.from_line"
                   " join files f on f.path=k.from_file"
                   f" where {' and '.join(where)} order by l.file, l.line_no")
            for r in conn.execute(sql, levels):
                src = str(r["title"]).lower()
                dst = canon.get(r["target_name"].lower(), r["target_name"].lower())
                shown.setdefault(dst, r["target_name"])
                if relation and r["relation"].lower() != relation.lower():
                    continue
                edges.append((src, dst, r))
    finally:
        conn.close()

    start = canon.get(name.strip().lower(), name.strip().lower())
    adj: dict[str, list] = {}
    for e in edges:
        adj.setdefault(e[0], []).append(e)
        adj.setdefault(e[1], []).append(e)
    dist: dict[str, int] = {}
    walked: dict[tuple, dict] = {}
    if start in adj or start in shown:
        dist[start] = 0
        frontier = [start]
        for d in range(depth):
            nxt = []
            for node in frontier:
                for src, dst, r in adj.get(node, []):
                    key = (r["file"], r["line_no"], r["relation"], src, dst)
                    walked.setdefault(key, {
                        "file": r["file"], "rel": _rel(root, r["file"]), "level": r["workspace"],
                        "line_no": r["line_no"], "raw": r["raw"], "relation": r["relation"],
                        "from_thing": shown.get(src, src), "to_thing": shown.get(dst, dst), "state": r["state"]})
                    other = dst if src == node else src
                    if other not in dist:
                        dist[other] = d + 1
                        nxt.append(other)
            frontier = nxt
    things = [{"name": shown.get(k, k), "distance": v} for k, v in sorted(dist.items(), key=lambda kv: (kv[1], shown.get(kv[0], kv[0]).lower()))]
    lines = list(walked.values())
    if things:
        msg = "\n".join(f"{t['distance']}  {t['name']}" for t in things)
        if lines:
            msg += "\n\n" + "\n".join(f"{l['rel']}:{l['line_no']}: {l['raw']}" for l in lines)
    else:
        msg = f"Nothing related to {name}."
    return {"ok": True, "message": msg, "name": name, "depth": depth, "things": things, "lines": lines}


# ================================================================ ledger
# Which connector items a workspace has already read, so two bots never ingest the same
# email twice. One Markdown file per workspace, one line per item: "- <ref> <date> <by>".

_REF = re.compile(r"^[a-z][a-z0-9_-]*:\S{1,200}$")


def _ledger_rows(path: Path) -> dict[str, dict]:
    rows: dict[str, dict] = {}
    if path.exists():
        for ln in files.read_text(path)[0].splitlines():
            parts = ln[2:].split() if ln.startswith("- ") else []
            if len(parts) >= 3:
                rows.setdefault(parts[0], {"ref": parts[0], "date": parts[1], "by": parts[2]})
    return rows


def ledger(refs: list[str], *, ws: str | None = None, record: bool = False, by: str | None = None) -> dict:
    """Split connector refs into new and already read. With record, add the new ones."""
    _root, target = _target(ws)
    refs = list(dict.fromkeys(r.strip() for r in refs if r.strip()))
    bad = [r for r in refs if not _REF.match(r)]
    if not refs or bad:
        raise AtlasError("bad_arguments", "Give connector refs like mail:<id> or chat:<channel>/<ts>"
                                          + (f", not {bad[0]!r}." if bad else "."))
    if scan.find_secrets(" ".join(refs)):
        raise AtlasError("secret_detected", "A ref looks like a secret. Nothing was written.")
    path = target.dir / ".atlas" / "ledger.md"
    rows = _ledger_rows(path)
    new = [r for r in refs if r not in rows]
    seen = [rows[r] for r in refs if r in rows]
    if record and new:
        who = re.sub(r"\s+", "-", (by or _workspace_cfg(target).get("bot") or "unknown").strip()) or "unknown"
        path.parent.mkdir(parents=True, exist_ok=True)
        head = "" if path.exists() else "# Connector items already read\n\n"
        with open(path, "a", encoding="utf-8", newline="\n") as f:
            f.write(head + "".join(f"- {r} {files.today()} {who}\n" for r in new))
    verb = "Recorded" if record else "New"
    return {"ok": True, "new": new, "seen": seen,
            "message": f"{verb}: {len(new)}. Already read: {len(seen)}."
                       + "".join(f"\n  new {r}" for r in new)
                       + "".join(f"\n  seen {s['ref']} ({s['date']}, {s['by']})" for s in seen)}


# ---------------------------------------------------------------- init (fill a new level from what exists)

# User-level instruction files other AI tools keep, relative to the home folder.
INIT_SELF_SOURCES = [
    ("Claude Code", ".claude/CLAUDE.md"),
    ("Codex", ".codex/AGENTS.md"),
    ("Gemini CLI", ".gemini/GEMINI.md"),
    ("opencode", ".config/opencode/AGENTS.md"),
    ("Windsurf", ".codeium/windsurf/memories/global_rules.md"),
]
# Files looked for inside a folder given with --from.
INIT_FOLDER_FILES = ["CLAUDE.md", "AGENTS.md", "GEMINI.md", ".cursorrules", ".windsurfrules",
                     ".github/copilot-instructions.md", "README.md"]
INIT_FOLDER_GLOBS = [".cursor/rules/*.md", ".cursor/rules/*.mdc", ".claude/rules/*.md"]
INIT_MAX_BYTES = 20_000
INIT_MAX_SOURCES = 20
_IMPORT = re.compile(r"^@(\S+\.md)\s*$", re.M)
# A block another tool manages in a shared file: <!-- NAME_START --> ... <!-- NAME_END -->.
# It holds that tool's setup, not facts about the user, so init leaves it out.
_MANAGED = re.compile(r"<!--\s*([A-Za-z0-9_-]+)_START\s*-->.*?<!--\s*\1_END\s*-->\n?", re.S)


def _body_bullets(text: str) -> set[str]:
    lines = text.replace("\r\n", "\n").split("\n")
    return {ln.strip() for ln in lines[files.fm_end(lines):] if ln.strip().startswith("- ")}


def _init_targets(root: Path, target: config.Target) -> list[dict]:
    """The files init fills for this level, and whether each still holds only its template."""
    if target.type == "self":
        names = [("me.md", _template("me.md")), ("AGENTS.md", _template("self_AGENTS.md"))]
    else:
        names = [("AGENTS.md", _template("workspace_AGENTS.md")),
                 ("memory.md", _render(note_template(root, "memory"), target.name, target.name.capitalize()))]
    out = []
    for name, tmpl in names:
        p = target.dir / name
        text = files.read_text(p)[0] if p.exists() else ""
        out.append({"file": name, "path": str(p), "filled": bool(_body_bullets(text) - _body_bullets(tmpl)),
                    "text": text})
    return out


def _init_source(path: Path, tool: str, root: Path, home: Path, seen: set, out: list, follow: bool) -> None:
    try:
        p = path.expanduser().resolve()
    except (OSError, RuntimeError):
        return
    if p in seen or len(out) >= INIT_MAX_SOURCES or not p.is_file():
        return
    if p == root or root in p.parents:  # never feed Atlas its own files
        return
    seen.add(p)
    try:
        size = p.stat().st_size
        with open(p, "rb") as f:
            raw = f.read(INIT_MAX_BYTES)
    except OSError:
        return
    text = _MANAGED.sub("", raw.decode("utf-8", errors="replace").replace("\r\n", "\n"))
    if not text.strip():
        return
    clean = scan.redact(text)
    out.append({"tool": tool, "path": str(p), "text": clean, "truncated": size > INIT_MAX_BYTES,
                "secrets_removed": clean.count("<secret>") - text.count("<secret>")})
    if follow:  # Claude Code style imports: a line "@path/to/file.md"
        for m in _IMPORT.finditer(text):
            ref = m.group(1)
            ip = Path(ref.replace("~", str(home), 1)) if ref.startswith("~") else Path(ref)
            _init_source(ip if ip.is_absolute() else p.parent / ip, tool, root, home, seen, out, False)


def init_sources(*, ws: str | None = None, from_paths: list[str] | None = None,
                 home: Path | None = None) -> dict:
    """Read-only. What other AI tools already know, to draft a level's starting files.

    Self: the user-level files of Claude Code, Codex, Gemini CLI, opencode and Windsurf, plus files a
    CLAUDE.md imports. A workspace: only the files or folders given with from_paths. Secrets are
    replaced by <secret>. Nothing is written: the caller drafts, the user confirms, then update writes.
    """
    root, target = _target(ws)
    root = root.resolve()
    home = Path(home) if home else Path.home()
    seen: set = set()
    sources: list[dict] = []
    if target.type == "self" and not from_paths:
        for tool, rel in INIT_SELF_SOURCES:
            _init_source(home / rel, tool, root, home, seen, sources, follow=True)
    for raw in from_paths or []:
        base = Path(raw).expanduser()
        if not base.exists():
            raise AtlasError("not_found", f"'{raw}' does not exist.")
        if base.is_dir():
            for rel in INIT_FOLDER_FILES:
                _init_source(base / rel, f"folder {base.name}", root, home, seen, sources, follow=True)
            for pattern in INIT_FOLDER_GLOBS:
                for p in sorted(base.glob(pattern)):
                    _init_source(p, f"folder {base.name}", root, home, seen, sources, follow=False)
        else:
            _init_source(base, "file", root, home, seen, sources, follow=True)
    targets = _init_targets(root, target)
    todo = [t["file"] for t in targets if not t["filled"]]
    lines = [f"Init for {target.name}. To fill: {', '.join(todo) or 'nothing, all filled'}.",
             f"Sources found: {len(sources)}."]
    lines += [f"  {s['tool']}: {s['path']}" + (" (cut at 20 KB)" if s["truncated"] else "")
              + (f" ({s['secrets_removed']} secret(s) removed)" if s["secrets_removed"] else "")
              for s in sources]
    return {"ok": True, "target": target.name, "type": target.type, "files": targets,
            "sources": sources, "message": "\n".join(lines)}


# ---------------------------------------------------------------- pairing (personal workspace <-> its team)

def pair(personal: str, team: str | None = None, *, clear: bool = False) -> dict:
    """Record which team workspace goes with a personal one, in the personal entry of atlas.json."""
    root = config.get_root()
    items = config.load_workspaces(root)
    by = {x.name: x for x in items}
    p = by.get(personal)
    if not p or p.type != "personal":
        raise AtlasError("bad_pair", f"'{personal}' is not a personal workspace.")
    if clear:
        p.settings.pop("team", None)
        config.save_workspaces(root, items)
        return {"ok": True, "personal": personal, "team": None, "message": f"'{personal}' has no team workspace now."}
    t = by.get(team or "")
    if not t or t.type != "team":
        raise AtlasError("bad_pair", f"'{team}' is not a team workspace.")
    p.settings["team"] = team
    config.save_workspaces(root, items)
    return {"ok": True, "personal": personal, "team": team,
            "message": f"Paired personal '{personal}' with team '{team}'."}
