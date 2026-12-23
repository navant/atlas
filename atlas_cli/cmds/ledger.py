"""Ledger commands: record, seen."""
from __future__ import annotations

from atlas_cli import ledger
from atlas_cli.cmds import ws_opt


def register_admin(sub, common) -> None:
    s = sub.add_parser("record", parents=[common], help="note that a source was read, with a short summary")
    s.add_argument("ref", help="source ref, for example mail:M004")
    s.add_argument("--summary", required=True)
    ws_opt(s)
    s.add_argument("--modified", help="modified time of the source when read (ISO)")
    s.add_argument("--hash", help="content hash of the source when read")
    s.add_argument("--by", help="who read it (default: ATLAS_BOT, else the person)")
    s.set_defaults(run=lambda a: ledger.record(
        a.ref, a.summary, ws=a.ws, modified=a.modified, hash=a.hash, by=a.by))

    s = sub.add_parser("seen", parents=[common], help="was a source already read: unread, read, or changed")
    s.add_argument("ref", help="source ref, for example mail:M004")
    ws_opt(s)
    s.add_argument("--modified", help="current modified time of the source (ISO)")
    s.add_argument("--hash", help="current content hash of the source")
    s.set_defaults(run=lambda a: ledger.seen(a.ref, ws=a.ws, modified=a.modified, hash=a.hash))
