"""Graph commands: tags, backlinks, related."""
from __future__ import annotations

from atlas_cli import graph
from atlas_cli.cmds import ws_opt


def register(sub, common) -> None:
    s = sub.add_parser("tags", parents=[common], help="list tags with counts")
    ws_opt(s)
    s.set_defaults(run=lambda a: graph.tags(ws=a.ws))

    s = sub.add_parser("backlinks", parents=[common], help="lines that link to a name")
    s.add_argument("name")
    ws_opt(s)
    s.add_argument("--past", action="store_true", help="include Archive and history")
    s.add_argument("--sensitive", action="store_true", help="include lines tagged [sensitive]")
    s.set_defaults(run=lambda a: graph.backlinks(a.name, ws=a.ws, past=a.past, sensitive=a.sensitive))
