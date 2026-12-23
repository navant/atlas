"""atlas scan: find secrets and sensitive lines in existing files and fix them."""
from __future__ import annotations

from atlas_cli import scan
from atlas_cli.cmds import ws_opt


def register_admin(sub, common) -> None:
    s = sub.add_parser("scan", parents=[common], help="move secrets to the keychain and tag sensitive lines")
    ws_opt(s)
    s.add_argument("--dry-run", action="store_true", help="report only, change nothing")
    s.set_defaults(run=lambda a: scan.scan_tree(ws=a.ws, fix=not a.dry_run))
