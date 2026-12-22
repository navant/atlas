"""Core commands. New command groups go in their own module in this package;
cli.py discovers every module here that defines register(sub, common)."""
from __future__ import annotations

from pathlib import Path

from atlas_cli import commands
from atlas_cli.cmds import ws_opt


def register(sub, common) -> None:
    s = sub.add_parser("setup", parents=[common], help="create Self, the index, and optional workspaces")
    s.add_argument("--root", required=True, help="folder that holds your memory (any synced folder)")
    s.add_argument("--workspace", action="append", default=[], help="personal workspace to create (repeatable)")
    s.set_defaults(run=lambda a: commands.setup(Path(a.root), a.workspace))

    s = sub.add_parser("add", parents=[common], help="add a workspace")
    s.add_argument("name")
    s.add_argument("--type", choices=["personal", "team"], default="personal")
    s.add_argument("--bot")
    s.add_argument("--path")
    s.add_argument("--members", help="comma-separated member ids (team)")
    s.set_defaults(run=lambda a: commands.add(
        a.name, a.type, a.bot, Path(a.path) if a.path else None,
        [m for m in a.members.split(",") if m] if a.members else None))

    s = sub.add_parser("remember", parents=[common], help="add a line to memory")
    s.add_argument("text")
    s.add_argument("--src", help="source ref, for example mail:M004")
    ws_opt(s)
    s.add_argument("--file", default="memory.md")
    s.add_argument("--section")
    s.set_defaults(run=lambda a: commands.remember(a.text, src=a.src, ws=a.ws, file=a.file, section=a.section))

    s = sub.add_parser("replace", parents=[common], help="replace a line, old line goes to history")
    s.add_argument("old", help="text that identifies exactly one line")
    s.add_argument("new")
    s.add_argument("--src")
    ws_opt(s)
    s.add_argument("--file", default="memory.md")
    s.set_defaults(run=lambda a: commands.replace(a.old, a.new, src=a.src, ws=a.ws, file=a.file))

    s = sub.add_parser("forget", parents=[common], help="move a line to history")
    s.add_argument("text", help="text that identifies exactly one line")
    ws_opt(s)
    s.add_argument("--file", default="memory.md")
    s.set_defaults(run=lambda a: commands.forget(a.text, ws=a.ws, file=a.file))

    s = sub.add_parser("history", parents=[common], help="show replaced and removed lines, newest first")
    ws_opt(s)
    s.add_argument("--limit", type=int, default=20)
    s.set_defaults(run=lambda a: commands.show_history(ws=a.ws, limit=a.limit))

    s = sub.add_parser("archive", parents=[common], help="move a finished folder into Archive")
    s.add_argument("path", help="folder relative to the workspace, for example Initiatives/initiative-one")
    ws_opt(s)
    s.set_defaults(run=lambda a: commands.archive(a.path, ws=a.ws))

    s = sub.add_parser("load", parents=[common], help="what a bot reads at session start")
    ws_opt(s)
    s.set_defaults(run=lambda a: commands.load(a.ws))

    s = sub.add_parser("search", parents=[common], help="search memory")
    s.add_argument("text", nargs="?", default="")
    ws_opt(s)
    s.add_argument("--past", action="store_true", help="include Archive and history")
    s.add_argument("--sensitive", action="store_true", help="include lines tagged [sensitive]")
    s.add_argument("--tag")
    s.add_argument("--category")
    s.add_argument("--limit", type=int, default=50)
    s.set_defaults(run=lambda a: commands.search(
        a.text, ws=a.ws, past=a.past, sensitive=a.sensitive, tag=a.tag, category=a.category, limit=a.limit))

    s = sub.add_parser("status", parents=[common], help="show workspaces, sizes, and problems")
    s.set_defaults(run=lambda a: commands.status())
