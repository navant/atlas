"""The seven everyday verbs: create, add, update, delete, search, fetch, archive.

Upkeep and plumbing live under `atlas admin` (see the other modules in this package).
New command groups go in their own module; cli.py calls register() for top-level verbs
and register_admin() for commands that belong under `atlas admin`.
"""
from __future__ import annotations

from pathlib import Path

from atlas_cli import commands, graph
from atlas_cli.cmds import ws_opt
from atlas_cli.errors import AtlasError


def _create(a) -> dict:
    if a.root:
        if a.name:
            raise AtlasError("bad_arguments", "Use --root to set up Atlas, or a name to add a workspace, not both.")
        return commands.setup(Path(a.root), a.workspace)
    if not a.name:
        raise AtlasError("bad_arguments", "Give --root <dir> to set up Atlas, or a name to create a workspace.")
    return commands.add(a.name, a.type, a.bot, Path(a.path) if a.path else None,
                        [m for m in a.members.split(",") if m] if a.members else None)


def _search(a) -> dict:
    modes = [m for m in ("tags", "history", "backlinks", "related") if getattr(a, m)]
    if len(modes) > 1:
        raise AtlasError("bad_arguments", f"Pick one of --{' --'.join(modes)}.")
    if a.tags:
        return graph.tags(ws=a.ws)
    if a.history:
        return commands.show_history(ws=a.ws, limit=a.limit)
    if a.backlinks:
        return graph.backlinks(a.backlinks, ws=a.ws, past=a.past, sensitive=a.sensitive)
    if a.related:
        return graph.related(a.related, depth=a.depth, relation=a.relation, ws=a.ws,
                             past=a.past, sensitive=a.sensitive)
    return commands.search(a.text, ws=a.ws, past=a.past, sensitive=a.sensitive,
                           tag=a.tag, category=a.category, limit=a.limit)


def register(sub, common) -> None:
    s = sub.add_parser("create", parents=[common],
                       help="set up Atlas (--root) or create a workspace (name)")
    s.add_argument("name", nargs="?", help="workspace to create")
    s.add_argument("--root", help="folder that holds your memory (any synced folder); sets up Self and the index")
    s.add_argument("--workspace", action="append", default=[], help="with --root: personal workspace to create (repeatable)")
    s.add_argument("--type", choices=["personal", "team"], default="personal")
    s.add_argument("--bot")
    s.add_argument("--path", help="folder for the workspace (team workspaces live on a shared drive)")
    s.add_argument("--members", help="comma-separated member ids (team)")
    s.set_defaults(run=_create)

    s = sub.add_parser("add", parents=[common], help="add a line to memory")
    s.add_argument("text")
    s.add_argument("--src", help="source ref, for example mail:M004")
    ws_opt(s)
    s.add_argument("--file", default="memory.md")
    s.add_argument("--section")
    s.set_defaults(run=lambda a: commands.remember(a.text, src=a.src, ws=a.ws, file=a.file, section=a.section))

    s = sub.add_parser("update", parents=[common], help="replace a line, the old line goes to history")
    s.add_argument("old", help="text that identifies exactly one line")
    s.add_argument("new")
    s.add_argument("--src")
    ws_opt(s)
    s.add_argument("--file", default="memory.md")
    s.set_defaults(run=lambda a: commands.replace(a.old, a.new, src=a.src, ws=a.ws, file=a.file))

    s = sub.add_parser("delete", parents=[common], help="remove a line, it moves to history")
    s.add_argument("text", help="text that identifies exactly one line")
    ws_opt(s)
    s.add_argument("--file", default="memory.md")
    s.set_defaults(run=lambda a: commands.forget(a.text, ws=a.ws, file=a.file))

    s = sub.add_parser("search", parents=[common],
                       help="search memory; also tags, history, backlinks and related things")
    s.add_argument("text", nargs="?", default="")
    ws_opt(s)
    s.add_argument("--past", action="store_true", help="include Archive and history")
    s.add_argument("--sensitive", action="store_true", help="include lines tagged [sensitive]")
    s.add_argument("--tag")
    s.add_argument("--category")
    s.add_argument("--limit", type=int, default=50)
    s.add_argument("--tags", action="store_true", help="list tags in use with counts")
    s.add_argument("--history", action="store_true", help="show replaced and removed lines, newest first")
    s.add_argument("--backlinks", metavar="NAME", help="lines that link to NAME")
    s.add_argument("--related", metavar="NAME", help="things connected to NAME, and the lines that connect them")
    s.add_argument("--depth", type=int, default=2, help="with --related: hops to walk, 1 to 5")
    s.add_argument("--relation", help="with --related: only follow links with this relation word")
    s.set_defaults(run=_search)

    s = sub.add_parser("fetch", parents=[common], help="what a bot reads at session start")
    ws_opt(s)
    s.set_defaults(run=lambda a: commands.load(a.ws))

    s = sub.add_parser("archive", parents=[common], help="move a finished folder into Archive")
    s.add_argument("path", help="folder relative to the workspace, for example Initiatives/initiative-one")
    ws_opt(s)
    s.set_defaults(run=lambda a: commands.archive(a.path, ws=a.ws))


def register_admin(admin, common) -> None:
    s = admin.add_parser("status", parents=[common], help="show workspaces, sizes, and problems")
    s.set_defaults(run=lambda a: commands.status())
