"""SQLite cache: schema, incremental reindex, and queries. Files stay the truth."""
from __future__ import annotations

import dataclasses
import hashlib
import json
import os
import re
import sqlite3
import time
from pathlib import Path

from atlas_cli import config, files

SCHEMA = """
CREATE TABLE IF NOT EXISTS workspaces (name TEXT PRIMARY KEY, type TEXT, path TEXT, bot TEXT, last_indexed REAL);
CREATE TABLE IF NOT EXISTS files (
  path TEXT PRIMARY KEY, workspace TEXT, title TEXT, type TEXT, aliases TEXT,
  modified INTEGER, size INTEGER, hash TEXT, archived INTEGER, sensitive INTEGER);
CREATE TABLE IF NOT EXISTS lines (
  id INTEGER PRIMARY KEY, file TEXT, workspace TEXT, category TEXT, text TEXT, date TEXT,
  src TEXT, state TEXT, sensitive INTEGER, line_no INTEGER, raw TEXT);
CREATE INDEX IF NOT EXISTS lines_file ON lines(file);
CREATE INDEX IF NOT EXISTS lines_ws ON lines(workspace, state);
CREATE TABLE IF NOT EXISTS tags (tag TEXT, file TEXT, line_id INTEGER);
CREATE INDEX IF NOT EXISTS tags_tag ON tags(tag);
CREATE INDEX IF NOT EXISTS tags_file ON tags(file);
CREATE TABLE IF NOT EXISTS links (
  from_file TEXT, from_line INTEGER, relation TEXT, target_name TEXT, target_file TEXT, workspace TEXT);
CREATE INDEX IF NOT EXISTS links_from ON links(from_file);
CREATE INDEX IF NOT EXISTS links_target ON links(target_name);
CREATE VIRTUAL TABLE IF NOT EXISTS text_fts USING fts5(text);
CREATE TABLE IF NOT EXISTS ledger (
  ref TEXT, workspace TEXT, person TEXT, modified TEXT, hash TEXT, read_at TEXT, read_by TEXT, summary TEXT);
CREATE TABLE IF NOT EXISTS ledger_files (path TEXT PRIMARY KEY, modified INTEGER, size INTEGER);
CREATE TABLE IF NOT EXISTS hits (line_id INTEGER, used_at REAL);
"""

SKIP_DIRS = {".atlas", ".git"}
_NOT_PROSE = re.compile(r"^(\s*[-*_=`|:+]{2,}\s*|\s*#.*)$")


def connect() -> sqlite3.Connection:
    d = config.local_dir()
    d.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(d / "atlas.db")
    conn.row_factory = sqlite3.Row
    conn.create_function("ulike", 2, lambda text, term: int(term.lower() in (text or "").lower()), deterministic=True)
    conn.executescript(SCHEMA)
    return conn


def level_for(w: config.Workspace) -> str:
    return f"team:{w.name}" if w.type == "team" else w.name


def _units(root: Path):
    units = [("self", "self", "self", config.self_dir(root), None)]
    for w in config.load_workspaces(root):
        units.append((level_for(w), w.name, w.type, w.path, w.bot))
    return units


def _is_inside(path: Path, base: Path) -> bool:
    try:
        path.relative_to(base)
        return True
    except ValueError:
        return False


def _walk(unit_dir: Path):
    for dirpath, dirnames, filenames in os.walk(unit_dir):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for fn in sorted(filenames):
            if fn.lower().endswith(".md") and not fn.endswith(".atlas-tmp"):
                yield Path(dirpath) / fn


def _drop_file(conn, path: str) -> None:
    ids = [r[0] for r in conn.execute("select id from lines where file=?", (path,))]
    if ids:
        conn.executemany("delete from text_fts where rowid=?", [(i,) for i in ids])
    conn.execute("delete from lines where file=?", (path,))
    conn.execute("delete from tags where file=?", (path,))
    conn.execute("delete from links where from_file=?", (path,))
    conn.execute("delete from files where path=?", (path,))


def _index_file(conn, path: Path, level: str, unit_dir: Path) -> None:
    sp = str(path)
    _drop_file(conn, sp)
    raw = path.read_bytes()
    st = path.stat()
    text, _ = files.read_text(path, errors="replace")
    meta, _body = files.split_front_matter(text)
    rel = path.relative_to(unit_dir)
    archived = int(rel.parts[0] == "Archive")
    if level == "self" and rel.as_posix() == "me.md":
        level = "me"
    file_sensitive = int(str(meta.get("sensitive")).lower() in ("true", "yes", "on"))
    aliases = meta.get("aliases") or []
    if isinstance(aliases, str):
        aliases = [aliases]
    conn.execute(
        "insert into files values (?,?,?,?,?,?,?,?,?,?)",
        (sp, level, str(meta.get("title") or path.stem), str(meta.get("type") or "note"),
         json.dumps(aliases), st.st_mtime_ns, st.st_size, hashlib.sha256(raw).hexdigest(),
         archived, file_sensitive),
    )
    for t in meta.get("tags") or []:
        conn.execute("insert into tags values (?,?,NULL)", (str(t), sp))
    lines = text.split("\n")
    section = ""
    state = "past" if archived else "current"
    for i in range(files.fm_end(lines), len(lines)):
        row = lines[i]
        if row.startswith("#"):
            section = row.lstrip("#").strip()
            continue
        ln = files.parse_line(row)
        if not ln:
            if not row.strip() or _NOT_PROSE.match(row):
                continue
            ln = dataclasses.replace(files.parse_line("- " + row.strip()), raw=row.rstrip(), category="text")
        sens = int(ln.sensitive or file_sensitive)
        category = ln.category or ("rule" if path.name == "AGENTS.md" else None)
        cur = conn.execute(
            "insert into lines (file, workspace, category, text, date, src, state, sensitive, line_no, raw)"
            " values (?,?,?,?,?,?,?,?,?,?)",
            (sp, level, category, ln.text, ln.date, ln.src, state, sens, i + 1, ln.raw),
        )
        lid = cur.lastrowid
        if state == "current" and not sens:
            conn.execute("insert into text_fts (rowid, text) values (?,?)", (lid, ln.text))
        for tag in ln.tags:
            conn.execute("insert into tags values (?,?,?)", (tag, sp, lid))
        relation = "relates_to"
        if section.lower() == "relations" and ln.category is None:
            relation = ln.text.split(" ", 1)[0] or "relates_to"
        for target in ln.links:
            conn.execute("insert into links values (?,?,?,?,NULL,?)", (sp, i + 1, relation, target, level))


def _resolve_links(conn) -> None:
    by_level: dict[str, dict[str, str]] = {}
    me_file = None
    for r in conn.execute("select path, workspace, title, aliases from files"):
        names = by_level.setdefault(r["workspace"], {})
        names.setdefault(r["title"].lower(), r["path"])
        for a in json.loads(r["aliases"] or "[]"):
            names.setdefault(str(a).lower(), r["path"])
        if r["workspace"] == "me":
            me_file = r["path"]
    for r in conn.execute("select rowid, workspace, target_name from links").fetchall():
        key = r["target_name"].lower()
        lv = "self" if r["workspace"] == "me" else r["workspace"]
        target = by_level.get(lv, {}).get(key)
        if target is None and key == "me":
            target = me_file
        conn.execute("update links set target_file=? where rowid=?", (target, r["rowid"]))


def reindex(conn: sqlite3.Connection, root: Path, only: Path | None = None, force: bool = False) -> dict:
    changed = removed = 0
    units = _units(root)
    with conn:
        now = time.time()
        for level, name, typ, d, bot in units:
            conn.execute(
                "insert or replace into workspaces values (?,?,?,?,?)", (name, typ, str(d), bot, now))
        if only is not None:
            only = Path(only)
            for level, _n, _t, d, _b in units:
                if _is_inside(only, d):
                    if only.exists():
                        changed += _maybe_index(conn, only, level, d, force)
                    else:
                        removed += _remove_if_known(conn, str(only))
                    break
        else:
            seen = set()
            for level, _n, _t, d, _b in units:
                if not d.exists():
                    continue
                for p in _walk(d):
                    seen.add(str(p))
                    changed += _maybe_index(conn, p, level, d, force)
            for (path,) in conn.execute("select path from files").fetchall():
                if path not in seen:
                    removed += _remove_if_known(conn, path)
            _ingest_ledgers(conn, units)
        _resolve_links(conn)
    return {"files": changed, "removed": removed}


def _ledger_rows(path: Path):
    """Valid ledger rows of one .jsonl file. Corrupt or half-written lines are skipped."""
    try:
        data = path.read_bytes().decode("utf-8", errors="replace")
    except OSError:
        return
    for line in data.split("\n"):
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except ValueError:
            continue
        if not isinstance(obj, dict) or not isinstance(obj.get("ref"), str) or not obj["ref"]:
            continue
        def val(k):
            v = obj.get(k)
            return None if v is None else str(v)
        yield (obj["ref"], val("modified"), val("hash"), val("read_at"), val("read_by"), val("summary"))


def _ingest_ledger_file(conn, path: Path, level: str) -> None:
    conn.execute("delete from ledger where workspace=? and person=?", (level, path.stem))
    conn.executemany(
        "insert into ledger (ref, workspace, person, modified, hash, read_at, read_by, summary)"
        " values (?,?,?,?,?,?,?,?)",
        [(r[0], level, path.stem, *r[1:]) for r in _ledger_rows(path)])


def reindex_ledgers(conn: sqlite3.Connection, root: Path) -> None:
    with conn:
        _ingest_ledgers(conn, _units(root))


def _ingest_ledgers(conn, units) -> None:
    """Derive ledger rows from every .atlas/ledger/*.jsonl. Files stay the truth."""
    present: dict[str, tuple[str, str]] = {}
    for level, _n, _t, d, _b in units:
        ld = d / ".atlas" / "ledger"
        if not ld.is_dir():
            continue
        for p in sorted(ld.glob("*.jsonl")):
            present[str(p)] = (level, p.stem)
            try:
                st = p.stat()
            except OSError:
                continue
            row = conn.execute("select modified, size from ledger_files where path=?", (str(p),)).fetchone()
            if row and row["modified"] == st.st_mtime_ns and row["size"] == st.st_size:
                continue
            _ingest_ledger_file(conn, p, level)
            conn.execute("insert or replace into ledger_files values (?,?,?)", (str(p), st.st_mtime_ns, st.st_size))
    by_dir = {str(d / ".atlas" / "ledger"): level for level, _n, _t, d, _b in units}
    for (path,) in conn.execute("select path from ledger_files").fetchall():
        if path in present:
            continue
        p = Path(path)
        level = by_dir.get(str(p.parent))
        if level is not None:
            conn.execute("delete from ledger where workspace=? and person=?", (level, p.stem))
        conn.execute("delete from ledger_files where path=?", (path,))
    known = [level for level, *_ in units]
    conn.execute(f"delete from ledger where workspace not in ({','.join('?' * len(known))})", known)


def _maybe_index(conn, path: Path, level: str, unit_dir: Path, force: bool = False) -> int:
    st = path.stat()
    row = conn.execute("select modified, size from files where path=?", (str(path),)).fetchone()
    if not force and row and row["modified"] == st.st_mtime_ns and row["size"] == st.st_size:
        return 0
    _index_file(conn, path, level, unit_dir)
    return 1


def _remove_if_known(conn, path: str) -> int:
    if conn.execute("select 1 from files where path=?", (path,)).fetchone():
        _drop_file(conn, path)
        return 1
    return 0


def ensure_fresh(conn: sqlite3.Connection, root: Path) -> None:
    reindex(conn, root)


def _fts_query(terms: list[str]) -> str:
    return " ".join('"' + t.replace('"', '""') + '"*' for t in terms)


def query(conn, text: str, *, levels: list[str], past: bool, sensitive: bool,
          tag: str | None, category: str | None, limit: int) -> list[dict]:
    if not levels:
        return []
    terms = re.findall(r"\w+", text, flags=re.UNICODE)
    where = [f"l.workspace in ({','.join('?' * len(levels))})"]
    args: list = list(levels)
    if not past:
        where.append("l.state='current'")
    if not sensitive:
        where.append("l.sensitive=0")
    if tag:
        where.append("l.id in (select line_id from tags where lower(tag)=lower(?) and line_id is not null)")
        args.append(tag.lstrip("#"))
    if category:
        where.append("l.category=?")
        args.append(category)
    if terms:
        like = " and ".join("ulike(l.text, ?)" for _ in terms)
        where.append(
            f"(l.id in (select rowid from text_fts where text_fts match ?)"
            f" or ((l.state='past' or l.sensitive=1) and {like}))")
        args.append(_fts_query(terms))
        args.extend(terms)
    sql = (f"select l.*, f.path from lines l join files f on f.path=l.file where {' and '.join(where)}"
           " order by (l.state='past'), l.file, l.line_no limit ?")
    args.append(limit)
    hits = []
    for r in conn.execute(sql, args).fetchall():
        tags = [t[0] for t in conn.execute("select tag from tags where line_id=?", (r["id"],))]
        links = [t[0] for t in conn.execute(
            "select target_name from links where from_file=? and from_line=?", (r["file"], r["line_no"]))]
        hits.append({
            "id": r["id"], "file": r["file"], "level": r["workspace"], "line_no": r["line_no"],
            "category": r["category"], "text": r["text"], "src": r["src"], "date": r["date"],
            "state": r["state"], "tags": tags, "links": links, "raw": r["raw"],
            "sensitive": bool(r["sensitive"]),
        })
    return hits


def recheck(hit: dict, root: Path) -> bool:
    try:
        text, _ = files.read_text(Path(hit["file"]), errors="replace")
    except Exception:
        return False
    lines = text.split("\n")
    n = hit["line_no"]
    return 0 < n <= len(lines) and lines[n - 1].rstrip() == hit["raw"].rstrip()
