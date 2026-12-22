"""Graph queries over the derived index: tags, backlinks, related."""
from __future__ import annotations

import json
from pathlib import Path

from atlas_cli import commands, config, db
from atlas_cli.errors import AtlasError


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
            for r in conn.execute(f"select title, aliases from files where workspace in ({m})", levels):
                t = str(r["title"])
                canon.setdefault(t.lower(), t.lower())
                shown.setdefault(t.lower(), t)
                for a in json.loads(r["aliases"] or "[]"):
                    canon.setdefault(str(a).lower(), t.lower())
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
                        "file": r["file"], "rel": commands._rel(root, r["file"]), "level": r["workspace"],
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
