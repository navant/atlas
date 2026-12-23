"""admin dream, undo, index: upkeep. Atlas never schedules these itself."""
from __future__ import annotations

from pathlib import Path

from atlas_cli import config, db, dream
from atlas_cli.cmds import ws_opt


def _index(a) -> dict:
    root = config.get_root()
    conn = db.connect()
    try:
        r = db.reindex(conn, root, force=a.force)
    finally:
        conn.close()
    return {"ok": True, **r, "message": f"Indexed {r['files']} files, removed {r['removed']}."}


def register_admin(admin, common) -> None:
    s = admin.add_parser("dream", parents=[common], help="run every upkeep step (clean, link, tag, overflow, stale)")
    ws_opt(s)
    s.add_argument("--no-consolidate", action="store_true", help="skip the optional AI step")
    s.add_argument("--dry-run", action="store_true", help="report what would change, change nothing")
    s.set_defaults(run=lambda a: dream.dream(ws=a.ws, dry_run=a.dry_run, consolidate=not a.no_consolidate))

    s = admin.add_parser("undo", parents=[common], help="restore lines dreaming moved to history on a date")
    s.add_argument("date", help="YYYY-MM-DD")
    ws_opt(s)
    s.set_defaults(run=lambda a: dream.undo(a.date, ws=a.ws))

    s = admin.add_parser("index", parents=[common], help="rebuild or refresh the local search index")
    s.add_argument("--force", action="store_true", help="reindex every file")
    s.set_defaults(run=_index)
