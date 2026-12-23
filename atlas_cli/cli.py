from __future__ import annotations

import argparse
import json
import sys

import importlib
import pkgutil

from atlas_cli import __version__, cmds
from atlas_cli.errors import AtlasError


def _command_modules():
    for info in sorted(pkgutil.iter_modules(cmds.__path__), key=lambda i: i.name):
        mod = importlib.import_module(f"atlas_cli.cmds.{info.name}")
        if hasattr(mod, "register") or hasattr(mod, "register_admin"):
            yield mod


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="atlas", description="Shared long-term memory for AI tools.")
    p.add_argument("--version", action="version", version=__version__)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--json", action="store_true", help="print the full result as JSON")
    sub = p.add_subparsers(dest="cmd", required=True)

    mods = list(_command_modules())
    for mod in mods:
        if hasattr(mod, "register"):
            mod.register(sub, common)
    admin = sub.add_parser("admin", help="upkeep and plumbing: dream, undo, index, scan, secret, seen, record, status")
    asub = admin.add_subparsers(dest="admin_cmd", required=True)
    for mod in mods:
        if hasattr(mod, "register_admin"):
            mod.register_admin(asub, common)
    return p


def _out(args, result: dict) -> None:
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(result.get("message", ""))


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
