"""File-level operations: fetch (read), add (append, creates the file if missing), update (overwrite), delete.

Every write is scanned first: a secret blocks it, a sensitive line gets [sensitive].
Nothing is lost: update keeps the old version and delete moves the file, both under Archive.
"""
from __future__ import annotations

import shutil
from pathlib import Path

from atlas_cli import commands, config, files, scan
from atlas_cli.errors import AtlasError

FIXED = {"AGENTS.md", "memory.md", "me.md", "CLAUDE.md"}


def _resolve(target: config.Target, path: str, *, writing: bool) -> tuple[Path, Path]:
    """The absolute file and its path relative to the workspace. Markdown only, never internal."""
    if not path or not path.strip():
        raise AtlasError("bad_file", "Give a file path, for example Notes/plan.md.")
    root = config.get_root()
    p = commands._target_path(root, target, path.strip())
    rel = p.relative_to(target.dir.resolve())
    if p.suffix.lower() != ".md" or ".atlas" in rel.parts or p.is_dir():
        raise AtlasError("bad_file", f"'{path}' is not a Markdown file Atlas can use. Only .md files, never inside .atlas.")
    if writing and rel.parts[0] == "Archive":
        raise AtlasError("bad_file", "Archive is managed by Atlas. Write somewhere else.")
    return p, rel


def _target(ws: str | None) -> tuple[Path, config.Target]:
    root = config.get_root()
    return root, config.resolve_target(root, ws)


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


def fetch(path: str | None = None, *, ws: str | None = None, sensitive: bool = False) -> dict:
    if not path:
        return commands.load(ws)
    root, target = _target(ws)
    p, rel = _resolve(target, path, writing=False)
    if not p.exists():
        raise AtlasError("file_missing", f"No file {rel.as_posix()} in {target.name}.")
    text, _ = files.read_text(p)
    if not sensitive:
        text = commands._without_sensitive(text)
    return {"ok": True, "path": str(p), "text": text, "message": text}


def _title(p: Path) -> str:
    t = p.stem.replace("-", " ").replace("_", " ").strip()
    return t[:1].upper() + t[1:]


def add(path: str, text: str | None, *, ws: str | None = None, template: str | None = None) -> dict:
    """Append to a file, creating it if missing. A new file can start from a note template."""
    root, target = _target(ws)
    p, rel = _resolve(target, path, writing=True)
    if template and not p.exists():
        start = commands._render(commands.note_template(root, template), target.name, _title(p))
        extra = text.replace("\r\n", "\n") if text and text.strip() else ""
        new = _ready(start + ("\n" if extra and not start.endswith("\n") else "") + extra, target)
    else:
        if template:
            commands.note_template(root, template)  # still reject an unknown template name
        new = _ready(_body(text), target)
    if p.exists():
        old, nl = files.read_text(p)
        files.write_text(p, (old if old.endswith("\n") or not old else old + "\n") + new, nl)
        status = "appended"
    else:
        files.write_text(p, new)
        status = "created"
    commands._reindex(root, p)
    return {"ok": True, "status": status, "path": str(p),
            "message": f"{'Appended to' if status == 'appended' else 'Created'} {rel.as_posix()}."}


def update(path: str, text: str | None, *, ws: str | None = None) -> dict:
    root, target = _target(ws)
    p, rel = _resolve(target, path, writing=True)
    if not p.exists():
        raise AtlasError("file_missing", f"No file {rel.as_posix()} in {target.name}. Use add to make it.")
    body = _ready(_body(text), target)
    old, nl = files.read_text(p)
    if old == body:
        return {"ok": True, "status": "unchanged", "path": str(p), "message": f"{rel.as_posix()} is already up to date."}
    keep = _unique(target.dir.resolve() / "Archive" / "versions"
                   / f"{rel.as_posix()[:-3].replace('/', '__')}-{files.today()}.md")
    keep.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(p, keep)
    files.write_text(p, body, nl)
    files.history_append(commands._history_file(target), started=None, ended=files.today(), file=rel.as_posix(),
                         text=f"file updated, old version in Archive/versions/{keep.name}", reason="updated by user")
    commands._reindex(root, None)
    return {"ok": True, "status": "updated", "path": str(p), "old_version": str(keep),
            "message": f"Updated {rel.as_posix()}. Old version kept at Archive/versions/{keep.name}."}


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
    files.history_append(commands._history_file(target), started=None, ended=files.today(), file=rel.as_posix(),
                         text=f"file deleted, moved to Archive/deleted/{dest.relative_to(dest.parents[len(rel.parts) - 1]).as_posix()}",
                         reason="deleted by user")
    commands._reindex(root, None)
    return {"ok": True, "status": "deleted", "from": str(p), "to": str(dest),
            "message": f"Deleted {rel.as_posix()}. It is in Archive/deleted/ if you need it back."}
