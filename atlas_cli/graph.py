"""Graph queries over the derived index: tags, backlinks, related."""
from __future__ import annotations

import json
from pathlib import Path

from atlas_cli import commands, config, db


def _open(ws: str | None):
    root = config.get_root()
    levels = commands._search_levels(root, ws)
    conn = db.connect()
    try:
        db.ensure_fresh(conn, root)
    except Exception:
        conn.close()
        raise
    return root, levels, conn


def _marks(levels: list[str]) -> str:
    return ",".join("?" * len(levels))


def _name_forms(conn, levels: list[str], name: str) -> set[str]:
    """The name plus the title and aliases of every visible file the name identifies."""
    key = name.strip().lower()
    forms = {key}
    rows = conn.execute(
        f"select title, aliases from files where workspace in ({_marks(levels)})", levels).fetchall()
    for r in rows:
        names = [str(r["title"]).lower()] + [str(a).lower() for a in json.loads(r["aliases"] or "[]")]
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
                hits.append({"file": r["file"], "rel": commands._rel(root, r["file"]),
                             "level": r["workspace"], "line_no": r["line_no"], "raw": r["raw"],
                             "relation": r["relation"], "state": r["state"]})
    finally:
        conn.close()
    if hits:
        msg = "\n".join(f"{h['rel']}:{h['line_no']}: {h['raw']}" for h in hits)
    else:
        msg = f"Nothing links to {name}."
    return {"ok": True, "message": msg, "name": name, "hits": hits}
