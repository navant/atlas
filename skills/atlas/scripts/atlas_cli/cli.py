"""The `atlas` command line: seven everyday verbs plus `atlas admin ...`. Same functions as the MCP server."""
from __future__ import annotations

from pathlib import Path
import argparse
import json
import sys

from atlas_cli import __version__, config, dream, index, memory, scan, toolkit
from atlas_cli.config import AtlasError


def ws_opt(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--ws", help="workspace name (default: ATLAS_WORKSPACE, else Self)")


# ================================================================ core

def _content(a) -> str | None:
    """--text, else whatever is piped on stdin."""
    if a.text is not None:
        return a.text
    try:
        if sys.stdin is not None and not sys.stdin.isatty():
            return sys.stdin.read()
    except (OSError, ValueError):
        pass
    return None


def _text_opt(p) -> None:
    p.add_argument("--text", help="the file content (otherwise read from stdin)")


def _share_opt(p) -> None:
    p.add_argument("--share", action="store_true",
                   help="team workspace: write lines that look personal or confidential anyway (tagged [sensitive])")


def _update(a) -> dict:
    if a.settle is not None or a.with_line is not None or a.settle_as is not None:
        if a.settle is None or a.with_line is None or a.settle_as is None:
            raise AtlasError("bad_arguments", "Settling needs all three: --settle OLD --with NEW --as same|replaced|rejected|both.")
        return memory.settle(a.path, a.settle, a.with_line, how=a.settle_as, ws=a.ws, confirmed=a.confirmed)
    return memory.update(a.path, _content(a), ws=a.ws, share=a.share)


def _search(a) -> dict:
    modes = [m for m in ("tags", "history", "backlinks", "related") if getattr(a, m)]
    if len(modes) > 1:
        raise AtlasError("bad_arguments", f"Pick one of --{' --'.join(modes)}.")
    if a.tags:
        return memory.tags(ws=a.ws)
    if a.history:
        return memory.show_history(ws=a.ws, limit=a.limit)
    if a.backlinks:
        return memory.backlinks(a.backlinks, ws=a.ws, past=a.past, sensitive=a.sensitive)
    if a.related:
        return memory.related(a.related, depth=a.depth, relation=a.relation, ws=a.ws,
                             past=a.past, sensitive=a.sensitive)
    return memory.search(a.text, ws=a.ws, past=a.past, sensitive=a.sensitive,
                           tag=a.tag, category=a.category, limit=a.limit, since=a.since, before=a.before)


def _create(a) -> dict:
    from pathlib import Path
    if a.root:
        if not a.name:
            return memory.setup(Path(a.root), a.workspace)
        # First-time setup straight into one workspace (coding or team too), with no Self.
        # Add Self later with: atlas create self.
        if a.name == "self":
            return memory.setup(Path(a.root), a.workspace)
        r = memory.setup(Path(a.root), a.workspace, make_self=False)
        if a.name in {w.name for w in config.load_workspaces(Path(r["root"]))}:
            return r
        made = _workspace_from_args(a)
        r["workspace"] = made
        r["message"] = r["message"].split("\nNext:")[0].rstrip() + " " + made["message"]
        r["next"] = made.get("next")
        return r
    target = (a.name or "").strip()
    if not target:
        raise AtlasError("bad_arguments", "Give a workspace name, a folder (ending in /), a file (.md), "
                                          "or --root <dir> for first-time setup.")
    if target == "self":
        return memory.add_self()
    if target.endswith(("/", "\\")):
        return memory.create_folder(target, ws=a.ws)
    if target.lower().endswith(".md"):
        return memory.create_file(target, _content(a), ws=a.ws, template=a.template, share=a.share)
    return _workspace_from_args(a)


def _workspace_from_args(a) -> dict:
    from pathlib import Path
    return memory.create(a.name, a.type, a.bot, Path(a.path) if a.path else None,
                         [m for m in a.members.split(",") if m] if a.members else None, pair_with=a.pair,
                         folders=[f for f in a.folders.split(",") if f.strip()] if a.folders else None,
                         coding=a.coding, repos=a.repo)


def _hook(a) -> dict:
    """SessionStart hook for Claude Code: read the event on stdin, answer with extra context.

    Opt in only: `atlas admin hook --show --ws <name>` returns the entry for the user to add.
    Prints nothing when no workspace applies. Never fails.
    """
    try:
        event = json.loads(sys.stdin.read() or "{}") if sys.stdin is not None and not sys.stdin.isatty() else {}
    except (OSError, ValueError):
        event = {}
    cwd = (event.get("cwd") if isinstance(event, dict) else None) or str(Path.cwd())
    text = memory.hook_context(cwd, a.ws)
    if not text:
        return {"ok": True, "message": ""}
    out = {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}}
    return {"ok": True, "message": json.dumps(out, ensure_ascii=False), "context": text}


def _capture(a) -> dict:
    """PostToolUse hook for Claude Code and Codex: save the files just written into the right level.

    Opt in only: `atlas admin capture --show` returns the entry for the user to add.
    Prints nothing (ATLAS_CAPTURE_DEBUG=1 prints a short systemMessage). Never fails.
    """
    import os
    try:
        event = json.loads(sys.stdin.read() or "{}") if sys.stdin is not None and not sys.stdin.isatty() else {}
    except (OSError, ValueError):
        event = {}
    r = memory.capture(event, a.ws)
    msg = ""
    if os.environ.get("ATLAS_CAPTURE_DEBUG") == "1":
        msg = json.dumps({"systemMessage": "Atlas capture: " + ", ".join(f"{k} {v}" for k, v in r.items())},
                         ensure_ascii=False)
    return {"ok": True, "message": msg, **r}


def _git(a) -> dict:
    if a.log:
        if a.apply or a.off:
            raise AtlasError("bad_arguments", "Use --log on its own, without --apply or --off.")
        return memory.git_log(a.path, ws=a.ws, diff=a.diff, sensitive=a.sensitive, limit=a.limit)
    if a.path or a.diff or a.sensitive:
        raise AtlasError("bad_arguments", "A path, --diff and --sensitive go with --log.")
    return memory.git_setup(a.ws, apply=a.apply, off=a.off)


def _register_core(sub, common) -> None:
    s = sub.add_parser("fetch", parents=[common], help="read a file (no path: what a bot reads at session start)")
    s.add_argument("path", nargs="?", help="file in the workspace, for example Notes/plan.md")
    ws_opt(s)
    s.add_argument("--sensitive", action="store_true", help="include lines tagged [sensitive]")
    s.set_defaults(run=lambda a: memory.fetch(a.path, ws=a.ws, sensitive=a.sensitive))

    s = sub.add_parser("create", parents=[common],
                       help="create a workspace (name), a folder (path/) or a file (path.md); --root for first-time setup")
    s.add_argument("name", nargs="?", metavar="target",
                   help="workspace name, 'self' (add Self), folder ending in /, or file ending in .md")
    ws_opt(s)
    _text_opt(s)
    s.add_argument("--template", choices=list(memory.NOTE_TYPES),
                   help="new file: start from <root>/templates/<type>.md")
    s.add_argument("--root", help="first-time setup: folder that holds your memory (any synced folder)")
    s.add_argument("--workspace", action="append", default=[],
                   help="with --root: personal workspace to create too (repeatable)")
    s.add_argument("--type", choices=["personal", "team"], default="personal")
    s.add_argument("--bot")
    s.add_argument("--path", help="folder for the workspace (team workspaces live on a shared drive)")
    s.add_argument("--members", help="comma-separated member ids (team)")
    s.add_argument("--pair", help="workspace: the personal workspace this team one goes with (or the team one for a personal)")
    s.add_argument("--folders", help="workspace: comma-separated folders to make now (none by default; folders appear when used)")
    s.add_argument("--coding", action="store_true",
                   help="workspace: a coding workspace (decisions and conventions here, code read through CodeGraph)")
    s.add_argument("--repo", action="append", default=[],
                   help="workspace: code folder this coding workspace covers (repeatable; implies --coding)")
    _share_opt(s)
    s.set_defaults(run=_create)

    s = sub.add_parser("add", parents=[common], help="append to an existing file")
    s.add_argument("path")
    _text_opt(s)
    ws_opt(s)
    _share_opt(s)
    s.add_argument("--preview", action="store_true",
                   help="write nothing: show each line as it would be saved, with suggested links, tags and similar lines")
    s.set_defaults(run=lambda a: memory.add(a.path, _content(a), ws=a.ws, share=a.share, preview=a.preview))

    s = sub.add_parser("update", parents=[common], help="replace a file's content, the old version is kept")
    s.add_argument("path")
    _text_opt(s)
    ws_opt(s)
    _share_opt(s)
    s.add_argument("--settle", metavar="OLD", help="settle two similar memory lines: the exact old line in this file")
    s.add_argument("--with", dest="with_line", metavar="NEW", help="with --settle: the exact new line (any memory file)")
    s.add_argument("--as", dest="settle_as", choices=memory.SETTLE_HOW,
                   help="with --settle: same (combine), replaced (new wins), rejected (old wins), both (keep both)")
    s.add_argument("--confirmed", action="store_true",
                   help="team workspace: the user confirmed this settle (needed for same, replaced, rejected)")
    s.set_defaults(run=_update)

    s = sub.add_parser("delete", parents=[common], help="remove a file, it moves to Archive")
    s.add_argument("path")
    ws_opt(s)
    s.set_defaults(run=lambda a: memory.delete(a.path, ws=a.ws))

    s = sub.add_parser("search", parents=[common],
                       help="search memory; also tags, history, backlinks and related things")
    s.add_argument("text", nargs="?", default="")
    ws_opt(s)
    s.add_argument("--past", action="store_true", help="include Archive and history")
    s.add_argument("--sensitive", action="store_true", help="include lines tagged [sensitive]")
    s.add_argument("--tag")
    s.add_argument("--category")
    s.add_argument("--since", metavar="DATE", help="only lines dated on or after this day (YYYY-MM-DD)")
    s.add_argument("--before", metavar="DATE", help="only lines dated before this day (YYYY-MM-DD)")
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
    s.set_defaults(run=lambda a: memory.archive(a.path, ws=a.ws))


def _register_core_admin(admin, common) -> None:
    s = admin.add_parser("status", parents=[common], help="show workspaces, sizes, and problems")
    s.set_defaults(run=lambda a: memory.status())

    s = admin.add_parser("ledger", parents=[common],
                         help="check which connector items were already read (--record to add the new ones)")
    s.add_argument("refs", nargs="+", help="connector refs, e.g. mail:<id> chat:<channel>/<ts>")
    s.add_argument("--record", action="store_true", help="add the new refs to the ledger")
    s.add_argument("--by", help="who read them (default: the workspace's bot)")
    ws_opt(s)
    s.set_defaults(run=lambda a: memory.ledger(a.refs, ws=a.ws, record=a.record, by=a.by))

    s = admin.add_parser("pair", parents=[common],
                         help="record which team workspace goes with a personal one (--clear to remove)")
    s.add_argument("personal", help="personal workspace name")
    s.add_argument("team", nargs="?", help="team workspace name")
    s.add_argument("--clear", action="store_true", help="remove the pairing")
    s.set_defaults(run=lambda a: memory.pair(a.personal, a.team, clear=a.clear))

    s = admin.add_parser("repo", parents=[common],
                         help="link a code folder to a workspace, making it a coding workspace (no folder: list; --remove to unlink)")
    s.add_argument("path", nargs="?", help="code folder, for example a git repo")
    s.add_argument("--remove", action="store_true", help="unlink the folder")
    ws_opt(s)
    s.set_defaults(run=lambda a: memory.link_repo(a.path, ws=a.ws, remove=a.remove))

    s = admin.add_parser("hook", parents=[common],
                         help="opt-in session-start hook: --show gives the entry for a level to add (writes nothing); "
                              "without --show it is the hook itself")
    s.add_argument("--show", action="store_true", help="return the hook entry and where it goes, for the user to approve")
    s.add_argument("--folder", help="with --show: only sessions opened in this folder (default: a coding "
                                    "workspace's linked code, else every session)")
    ws_opt(s)
    s.set_defaults(run=lambda a: memory.hook_setup(a.ws, a.folder) if a.show else _hook(a))

    s = admin.add_parser("capture", parents=[common],
                         help="opt-in hook that saves what Claude or Codex writes: --show gives the entry to add (writes nothing), "
                              "--off says what to remove; without either it is the hook itself")
    s.add_argument("--show", action="store_true", help="return the hook entry and where it goes, for the user to approve")
    s.add_argument("--off", action="store_true", help="say which hook entry to remove to stop capture (edits nothing)")
    s.add_argument("--folder", help="with --show: only sessions opened in this folder (default: every session)")
    s.add_argument("--ws", help="send every capture from this entry to one workspace (default: chosen per file)")
    s.add_argument("--tool", choices=list(memory.CAPTURE_AGENTS), default="claude",
                   help="with --show or --off: which AI tool the hook entry is for (default: claude)")
    s.set_defaults(run=lambda a: memory.capture_setup(a.ws, a.folder, off=a.off, tool=a.tool) if a.show or a.off else _capture(a))

    s = admin.add_parser("capture-folder", parents=[common],
                         help="capture files Claude writes in a folder into a workspace (no folder: list; --remove to unmap)")
    s.add_argument("path", nargs="?", help="folder, for example a client folder")
    s.add_argument("--remove", action="store_true", help="stop capturing that folder into the workspace")
    ws_opt(s)
    s.set_defaults(run=lambda a: memory.capture_folder(a.path, ws=a.ws, remove=a.remove))

    s = admin.add_parser("git", parents=[common],
                         help="optional git history of memory, on this computer only: shows what it would do; "
                              "--apply turns it on, --off turns it off, --log reads it")
    s.add_argument("path", nargs="?", help="with --log: only this file or folder, relative to the workspace")
    s.add_argument("--apply", action="store_true", help="turn it on (after the user says yes)")
    s.add_argument("--off", action="store_true", help="turn it off; the recorded history stays")
    s.add_argument("--log", action="store_true", help="show recorded changes, newest first")
    s.add_argument("--diff", action="store_true", help="with --log: also the lines that changed")
    s.add_argument("--sensitive", action="store_true", help="with --diff: include lines tagged [sensitive]")
    s.add_argument("--limit", type=int, default=20, help="with --log: most changes to show")
    ws_opt(s)
    s.set_defaults(run=_git)

    s = admin.add_parser("move-skills", parents=[common],
                         help="move old Skills/ folders into the AI Toolkit (shows the plan; --apply to move, --undo to move back)")
    s.add_argument("--apply", action="store_true", help="move now")
    s.add_argument("--undo", action="store_true", help="move the folders back")
    ws_opt(s)
    s.set_defaults(run=lambda a: toolkit.move_skills(ws=a.ws, apply=a.apply, undo=a.undo))

    s = admin.add_parser("init", parents=[common],
                         help="read what other AI tools already know, to draft a new level's files (writes nothing)")
    s.add_argument("--from", dest="from_paths", nargs="+", metavar="PATH",
                   help="files or folders to read instead (a project folder, an export)")
    ws_opt(s)
    s.set_defaults(run=lambda a: memory.init_sources(ws=a.ws, from_paths=a.from_paths))


# ================================================================ ai toolkit

def _kind_opt(p, required: bool = False) -> None:
    p.add_argument("--kind", choices=toolkit.KINDS, required=required, help="skills, rules, commands, hooks, mcp, evals or other")


def _ai_register(a) -> dict:
    text = a.text if a.text is not None else (_content(a) if not a.source else None)
    return toolkit.register(a.source, a.kind, name=a.name, tool=a.tool, convention=a.convention,
                            description=a.description, with_files=a.with_files, text=text, ws=a.ws,
                            update=a.update, share=a.share, from_path=a.from_path)


def _register_ai(sub, common) -> None:
    ai = sub.add_parser("ai", help="AI Toolkit: share skills, rules, hooks and evals between AI tools")
    asub = ai.add_subparsers(dest="ai_cmd", required=True)

    s = asub.add_parser("discover", parents=[common],
                        help="find this machine's skills, rules, hooks and evals that could go into the AI Toolkit (writes nothing)")
    s.add_argument("--tool", help="only this tool (claude-code, codex, gemini-cli, grok, cursor, windsurf, copilot, opencode)")
    s.add_argument("--from", dest="from_path", help="a project folder to look in too")
    ws_opt(s)
    s.set_defaults(run=lambda a: toolkit.discover(tool=a.tool, from_path=a.from_path, ws=a.ws))

    s = asub.add_parser("register", parents=[common],
                        help="copy one item into the AI Toolkit. The AI asks the user before calling this")
    s.add_argument("source", nargs="?", help="a file or folder, or an id from discover (leave out with --text)")
    _kind_opt(s, required=True)
    s.add_argument("--name", help="item name (default: from the file or folder)")
    s.add_argument("--tool", help="the tool it comes from, which is also its convention")
    s.add_argument("--convention", help="the tool convention it is written in, when it differs from --tool")
    s.add_argument("--description", help="one line on what it does")
    s.add_argument("--with", dest="with_files", action="append", metavar="FILE",
                   help="an extra file that belongs to it, such as the script a hook runs (repeatable)")
    s.add_argument("--from", dest="from_path", help="the project folder a discover id or --with file is in")
    s.add_argument("--update", action="store_true", help="replace this convention's copy (the old one goes to Archive)")
    _text_opt(s)
    _share_opt(s)
    ws_opt(s)
    s.set_defaults(run=_ai_register)

    s = asub.add_parser("list", parents=[common], help="show what is in the AI Toolkit")
    _kind_opt(s)
    ws_opt(s)
    s.set_defaults(run=lambda a: toolkit.list_items(kind=a.kind, ws=a.ws))

    s = asub.add_parser("migrate", parents=[common],
                        help="hand the AI an item and both tools' conventions, to convert it for another tool (writes nothing)")
    s.add_argument("name", nargs="?", help="item name (leave out for every item without a --to version)")
    s.add_argument("--to", required=True, help="the tool to convert to")
    s.add_argument("--from", dest="from_", help="the version to convert from (default: the one it was registered in)")
    _kind_opt(s)
    ws_opt(s)
    s.set_defaults(run=lambda a: toolkit.migrate(a.name, a.to, from_=a.from_, kind=a.kind, ws=a.ws))

    s = asub.add_parser("install", parents=[common],
                        help="hand the AI one item for its own tool. The AI asks the user before writing it (writes nothing)")
    s.add_argument("name", help="item name")
    s.add_argument("--tool", required=True, help="the tool to install into")
    _kind_opt(s)
    ws_opt(s)
    s.set_defaults(run=lambda a: toolkit.install(a.name, a.tool, kind=a.kind, ws=a.ws))


# ================================================================ dream

def _index(a) -> dict:
    root = config.get_root()
    conn = index.connect()
    try:
        r = index.reindex(conn, root, force=a.force)
    finally:
        conn.close()
    return {"ok": True, **r, "message": f"Indexed {r['files']} files, removed {r['removed']}."}


def _register_dream_admin(admin, common) -> None:
    s = admin.add_parser("dream", parents=[common], help="run upkeep: index, scan, clean, links and tags, overflow")
    ws_opt(s)
    s.add_argument("--dry-run", action="store_true", help="report what would change, change nothing")
    s.set_defaults(run=lambda a: dream.dream(ws=a.ws, dry_run=a.dry_run))

    s = admin.add_parser("undo", parents=[common], help="restore lines dreaming moved to history on a date")
    s.add_argument("date", help="YYYY-MM-DD")
    s.add_argument("--line", help="undo one settled line instead: the exact line that was removed")
    ws_opt(s)
    s.set_defaults(run=lambda a: dream.undo(a.date, ws=a.ws, line=a.line))

    s = admin.add_parser("index", parents=[common], help="rebuild or refresh the local search index")
    s.add_argument("--force", action="store_true", help="reindex every file")
    s.set_defaults(run=_index)


# ================================================================ scan

def _register_scan_admin(sub, common) -> None:
    s = sub.add_parser("scan", parents=[common], help="report secrets and tag sensitive lines")
    ws_opt(s)
    s.add_argument("--dry-run", action="store_true", help="report only, change nothing")
    s.set_defaults(run=lambda a: scan.scan_tree(ws=a.ws, fix=not a.dry_run))


# ================================================================ mcp

def _register_mcp(sub, common) -> None:
    s = sub.add_parser("mcp", help="run the MCP server on stdio")

    def run(args):
        from atlas_cli import mcp_server
        mcp_server.serve()
        sys.exit(0)

    s.set_defaults(run=run)


# ================================================================ entry point

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="atlas", description="Shared long-term memory for AI tools.")
    p.add_argument("--version", action="version", version=__version__)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--json", action="store_true", help="print the full result as JSON")
    sub = p.add_subparsers(dest="cmd", required=True)
    _register_core(sub, common)
    _register_ai(sub, common)
    _register_mcp(sub, common)
    admin = sub.add_parser("admin", help="upkeep and plumbing: status, init, pair, ledger, dream, undo, index, scan")
    asub = admin.add_subparsers(dest="admin_cmd", required=True)
    _register_core_admin(asub, common)
    _register_dream_admin(asub, common)
    _register_scan_admin(asub, common)
    return p


def _out(args, result: dict) -> None:
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    elif result.get("message", "") != "":
        print(result["message"])


def _fail(args, code: str, message: str) -> int:
    if args.json:
        print(json.dumps({"ok": False, "error": code, "message": message}, indent=2, ensure_ascii=False))
    else:
        print(f"error: {message}", file=sys.stderr)
    return 1


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass
    args = build_parser().parse_args(argv)
    try:
        _out(args, args.run(args))
        return 0
    except AtlasError as e:
        return _fail(args, e.code, e.message)
    except Exception as e:  # last resort: callers always get a structured error
        return _fail(args, "internal", f"{type(e).__name__}: {e}")


if __name__ == "__main__":
    sys.exit(main())
