"""The everyday verbs: create (a workspace), fetch, add, update, delete (files), search, archive.

Setup, upkeep and plumbing live under `atlas admin` (see the other modules in this package).
cli.py calls register() for top-level verbs and register_admin() for commands under `atlas admin`.
"""
from __future__ import annotations

import sys

from atlas_cli import commands, fileops, graph
from atlas_cli.cmds import ws_opt
from atlas_cli.errors import AtlasError


def _content(a) -> str | None:
    """--text, else whatever is piped on stdin."""
    if a.text is not None:
        return a.text
    if sys.stdin is not None and not sys.stdin.isatty():
        return sys.stdin.read()
    return None


def _text_opt(p) -> None:
    p.add_argument("--text", help="the file content (otherwise read from stdin)")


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


def _create(a) -> dict:
    from pathlib import Path
    if a.root:
        names = ([a.name] if a.name else []) + a.workspace
        return commands.setup(Path(a.root), names)
    if not a.name:
        raise AtlasError("bad_arguments", "Give a workspace name, or --root <dir> for first-time setup.")
    return commands.add(a.name, a.type, a.bot, Path(a.path) if a.path else None,
                        [m for m in a.members.split(",") if m] if a.members else None)


def register(sub, common) -> None:
    s = sub.add_parser("fetch", parents=[common], help="read a file (no path: what a bot reads at session start)")
    s.add_argument("path", nargs="?", help="file in the workspace, for example Notes/plan.md")
    ws_opt(s)
    s.add_argument("--sensitive", action="store_true", help="include lines tagged [sensitive]")
    s.set_defaults(run=lambda a: fileops.fetch(a.path, ws=a.ws, sensitive=a.sensitive))

    s = sub.add_parser("create", parents=[common],
                       help="create a workspace, or with --root do first-time setup")
    s.add_argument("name", nargs="?", help="workspace name")
    s.add_argument("--root", help="first-time setup: folder that holds your memory (any synced folder)")
    s.add_argument("--workspace", action="append", default=[],
                   help="with --root: personal workspace to create too (repeatable)")
    s.add_argument("--type", choices=["personal", "team"], default="personal")
    s.add_argument("--bot")
    s.add_argument("--path", help="folder for the workspace (team workspaces live on a shared drive)")
    s.add_argument("--members", help="comma-separated member ids (team)")
    s.set_defaults(run=_create)

    s = sub.add_parser("add", parents=[common], help="append to a file (creates it if missing)")
    s.add_argument("path")
    _text_opt(s)
    ws_opt(s)
    s.add_argument("--template", choices=list(commands.NOTE_TYPES),
                   help="start a new file from <root>/templates/<type>.md")
    s.set_defaults(run=lambda a: fileops.add(a.path, _content(a), ws=a.ws, template=a.template))

    s = sub.add_parser("update", parents=[common], help="replace a file's content, the old version is kept")
    s.add_argument("path")
    _text_opt(s)
    ws_opt(s)
    s.set_defaults(run=lambda a: fileops.update(a.path, _content(a), ws=a.ws))

    s = sub.add_parser("delete", parents=[common], help="remove a file, it moves to Archive")
    s.add_argument("path")
    ws_opt(s)
    s.set_defaults(run=lambda a: fileops.delete(a.path, ws=a.ws))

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
    s.add_argument("--history", action="store_true", help="show recent updates, deletes and archives, newest first")
    s.add_argument("--backlinks", metavar="NAME", help="lines that link to NAME")
    s.add_argument("--related", metavar="NAME", help="things connected to NAME, and the lines that connect them")
    s.add_argument("--depth", type=int, default=2, help="with --related: hops to walk, 1 to 5")
    s.add_argument("--relation", help="with --related: only follow links with this relation word")
    s.set_defaults(run=_search)

    s = sub.add_parser("archive", parents=[common], help="move a finished folder into Archive")
    s.add_argument("path", help="folder relative to the workspace, for example Initiatives/initiative-one")
    ws_opt(s)
    s.set_defaults(run=lambda a: commands.archive(a.path, ws=a.ws))


def register_admin(admin, common) -> None:
    s = admin.add_parser("status", parents=[common], help="show workspaces, sizes, and problems")
    s.set_defaults(run=lambda a: commands.status())
