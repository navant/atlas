from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from atlas_cli import __version__, commands
from atlas_cli.errors import AtlasError


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="atlas", description="Shared long-term memory for AI tools.")
    p.add_argument("--version", action="version", version=__version__)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--json", action="store_true", help="print the full result as JSON")
    sub = p.add_subparsers(dest="cmd", required=True)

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

    s = sub.add_parser("status", parents=[common], help="show workspaces, sizes, and problems")
    s.set_defaults(run=lambda a: commands.status())
    return p


def _out(args, result: dict) -> None:
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(result.get("message", ""))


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
        result = {"ok": False, "error": e.code, "message": e.message}
        if args.json:
            print(json.dumps(result, indent=2, ensure_ascii=False))
        else:
            print(f"error: {e.message}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
