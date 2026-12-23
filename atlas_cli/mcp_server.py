"""MCP server over stdio (JSON-RPC 2.0, one JSON object per line).

The tool list is generated from the argparse parser in cli.build_parser(), so every
command in atlas_cli/cmds becomes a tool with no change here. A tool call builds argv,
parses it with the same parser and runs args.run(args): CLI and MCP share all logic.
Nothing but protocol messages may be written to stdout.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import sys

from atlas_cli import __version__
from atlas_cli.errors import AtlasError

SUPPORTED_VERSIONS = ("2024-11-05", "2025-03-26", "2025-06-18")
FALLBACK_VERSION = "2025-03-26"
SKIP_DESTS = {"help", "json", "version"}
SKIP_TOOLS = {("mcp",)}

# tool name -> spec, refreshed by every build_tools() call
_SPECS: dict[str, dict] = {}


def _subparsers_action(parser: argparse.ArgumentParser):
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            return action
    return None


def _prop(action: argparse.Action) -> dict:
    if isinstance(action, (argparse._StoreTrueAction, argparse._StoreFalseAction)):
        prop: dict = {"type": "boolean"}
    elif action.nargs in ("*", "+") or isinstance(action, argparse._AppendAction):
        prop = {"type": "array", "items": {"type": "string"}}
        if action.type is int:
            prop["items"] = {"type": "integer"}
    elif action.type is int:
        prop = {"type": "integer"}
    else:
        prop = {"type": "string"}
    if action.choices and prop["type"] == "string":
        prop["enum"] = list(action.choices)
    if action.help and action.help != argparse.SUPPRESS:
        prop["description"] = action.help
    return prop


def _leaf_spec(path: tuple[str, ...], parser: argparse.ArgumentParser, help_text: str | None) -> dict:
    props: dict = {}
    required: list[str] = []
    positionals: list[dict] = []
    options: list[dict] = []
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            continue
        if action.dest in SKIP_DESTS or action.dest == argparse.SUPPRESS:
            continue
        if action.option_strings and any(o in ("--help", "-h", "--json", "--version") for o in action.option_strings):
            continue
        prop = _prop(action)
        props[action.dest] = prop
        entry = {"dest": action.dest, "kind": prop["type"], "enum": prop.get("enum"),
                 "multi": prop["type"] == "array", "flag": action.option_strings[0] if action.option_strings else None,
                 "item_type": prop.get("items", {}).get("type")}
        if action.option_strings:
            options.append(entry)
            if action.required:
                required.append(action.dest)
        else:
            positionals.append(entry)
            if action.nargs not in ("?", "*"):
                required.append(action.dest)
    name = "atlas_" + "_".join(path).replace("-", "_").replace(" ", "_")
    return {
        "name": name,
        "path": list(path),
        "description": help_text or "Run atlas " + " ".join(path),
        "inputSchema": {"type": "object", "properties": props, "required": required,
                        "additionalProperties": False},
        "positionals": positionals,
        "options": options,
    }


def _secret_gated(path: tuple[str, ...]) -> bool:
    """Reading, writing or removing secrets over MCP is off unless the user opts in with ATLAS_MCP_SECRETS=1.

    Otherwise a prompt injection in any connector item could make the model read out a secret.
    """
    return (path[:2] == ("admin", "secret") and path[2:] in (("get",), ("set",), ("rm",))
            and not os.environ.get("ATLAS_MCP_SECRETS"))


def _walk(parser: argparse.ArgumentParser, path: tuple[str, ...], help_text: str | None, out: list[dict]) -> None:
    sub = _subparsers_action(parser)
    if sub is None:
        if path and path not in SKIP_TOOLS and not _secret_gated(path):
            out.append(_leaf_spec(path, parser, help_text))
        return
    helps = {a.dest: a.help for a in sub._choices_actions}
    for name, child in sub.choices.items():
        _walk(child, path + (name,), helps.get(name), out)


def _build(parser: argparse.ArgumentParser | None = None):
    if parser is None:
        from atlas_cli import cli
        parser = cli.build_parser()
    specs: list[dict] = []
    _walk(parser, (), None, specs)
    return parser, specs


def _public(spec: dict) -> dict:
    return {k: spec[k] for k in ("name", "description", "inputSchema")}


def build_tools(parser: argparse.ArgumentParser | None = None) -> list[dict]:
    _, specs = _build(parser)
    _SPECS.clear()
    _SPECS.update({s["name"]: s for s in specs})
    return [_public(s) for s in specs]


def _bad(message: str) -> AtlasError:
    return AtlasError("bad_arguments", message)


def _check(entry: dict, value, tool_name: str) -> list[str]:
    """Validate one argument value and return its argv strings (without the flag)."""
    dest, kind = entry["dest"], entry["kind"]
    if kind == "boolean":
        if not isinstance(value, bool):
            raise _bad(f"{tool_name}: '{dest}' must be a boolean")
        return []
    if kind == "array":
        if not isinstance(value, list):
            raise _bad(f"{tool_name}: '{dest}' must be an array")
        out = []
        for v in value:
            if entry["item_type"] == "integer":
                if isinstance(v, bool) or not isinstance(v, int):
                    raise _bad(f"{tool_name}: '{dest}' items must be integers")
            elif not isinstance(v, str):
                raise _bad(f"{tool_name}: '{dest}' items must be strings")
            out.append(str(v))
        return out
    if kind == "integer":
        if isinstance(value, bool) or not isinstance(value, int):
            raise _bad(f"{tool_name}: '{dest}' must be an integer")
        return [str(value)]
    if not isinstance(value, str):
        raise _bad(f"{tool_name}: '{dest}' must be a string")
    if entry["enum"] and value not in entry["enum"]:
        raise _bad(f"{tool_name}: '{dest}' must be one of {', '.join(entry['enum'])}")
    return [value]


def _argv_for(spec: dict, arguments: dict | None) -> list[str]:
    arguments = {k: v for k, v in (arguments or {}).items() if v is not None}
    name = spec["name"]
    known = {e["dest"] for e in spec["positionals"] + spec["options"]}
    unknown = sorted(set(arguments) - known)
    if unknown:
        raise _bad(f"{name}: unknown argument(s): {', '.join(unknown)}")
    missing = [r for r in spec["inputSchema"]["required"] if r not in arguments]
    if missing:
        raise _bad(f"{name}: missing required argument(s): {', '.join(missing)}")
    pos: list[str] = []
    for e in spec["positionals"]:
        if e["dest"] in arguments:
            pos.extend(_check(e, arguments[e["dest"]], name))
    flags: list[str] = []
    for e in spec["options"]:
        if e["dest"] not in arguments:
            continue
        value = arguments[e["dest"]]
        vals = _check(e, value, name)
        if e["kind"] == "boolean":
            if value:
                flags.append(e["flag"])
        elif e["multi"]:
            for v in vals:
                flags.append(f"{e['flag']}={v}")  # the = form keeps a value that starts with - from being read as a flag
        else:
            flags.append(f"{e['flag']}={vals[0]}")
    if any(p.startswith("-") for p in pos):
        return [*spec["path"], *flags, "--", *pos]
    return [*spec["path"], *pos, *flags]


def build_argv(tool: dict, arguments: dict | None) -> list[str]:
    spec = _SPECS.get(tool["name"])
    if spec is None:
        build_tools()
        spec = _SPECS.get(tool["name"])
    if spec is None:
        raise AtlasError("unknown_tool", f"unknown tool: {tool['name']}")
    return _argv_for(spec, arguments)


def _result(payload: dict, is_error: bool) -> dict:
    return {"content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False)}],
            "isError": is_error}


def _error(code: str, message: str) -> dict:
    return _result({"ok": False, "error": code, "message": message}, True)


def call_tool(name: str, arguments: dict | None = None) -> dict:
    try:
        parser, specs = _build()
        spec = {s["name"]: s for s in specs}.get(name)
        if spec is None:
            return _error("unknown_tool", f"unknown tool: {name}")
        argv = _argv_for(spec, arguments)
        err = io.StringIO()
        try:
            with contextlib.redirect_stderr(err):
                args = parser.parse_args(argv)
        except SystemExit:
            lines = [x for x in err.getvalue().strip().splitlines() if x]
            raise _bad(lines[-1] if lines else f"{name}: could not parse arguments")
        # Commands must never touch the protocol stream: stdout goes to stderr, stdin is empty.
        with contextlib.redirect_stdout(sys.stderr), _empty_stdin():
            result = args.run(args)
        if not isinstance(result, dict):
            result = {"ok": True, "message": "" if result is None else str(result)}
        return _result(result, False)
    except AtlasError as e:
        return _error(e.code, e.message)
    except (Exception, SystemExit) as e:
        return _error("internal", f"{type(e).__name__}: {e}")


@contextlib.contextmanager
def _empty_stdin():
    old = sys.stdin
    sys.stdin = io.StringIO("")
    try:
        yield
    finally:
        sys.stdin = old


def _reply(id_, result: dict) -> dict:
    return {"jsonrpc": "2.0", "id": id_, "result": result}


def _rpc_error(id_, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": id_, "error": {"code": code, "message": message}}


def handle(msg) -> dict | None:
    if not isinstance(msg, dict):
        return _rpc_error(None, -32600, "invalid request")
    if "id" not in msg:
        return None  # notification: never answered
    id_ = msg["id"]
    method = msg.get("method")
    params = msg.get("params")
    if not isinstance(method, str):
        return _rpc_error(id_, -32600, "invalid request")
    if params is not None and not isinstance(params, dict):
        return _rpc_error(id_, -32602, "params must be an object")
    params = params or {}
    if method == "initialize":
        wanted = params.get("protocolVersion")
        return _reply(id_, {"protocolVersion": wanted if wanted in SUPPORTED_VERSIONS else FALLBACK_VERSION,
                            "capabilities": {"tools": {}},
                            "serverInfo": {"name": "atlas", "version": __version__}})
    if method == "ping":
        return _reply(id_, {})
    if method == "tools/list":
        return _reply(id_, {"tools": build_tools()})
    if method == "tools/call":
        name = params.get("name")
        arguments = params.get("arguments", {})
        if not isinstance(name, str) or (arguments is not None and not isinstance(arguments, dict)):
            return _rpc_error(id_, -32602, "tools/call needs a string name and an object arguments")
        return _reply(id_, call_tool(name, arguments))
    return _rpc_error(id_, -32601, f"method not found: {method}")


def serve(stdin=None, stdout=None) -> None:
    if stdin is None:
        stdin = sys.stdin
        with contextlib.suppress(Exception):
            stdin.reconfigure(encoding="utf-8")
    if stdout is None:
        stdout = sys.stdout
        with contextlib.suppress(Exception):
            stdout.reconfigure(encoding="utf-8", newline="\n")

    def send(obj: dict) -> None:
        stdout.write(json.dumps(obj, ensure_ascii=True) + "\n")
        stdout.flush()

    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            send(_rpc_error(None, -32700, "parse error"))
            continue
        try:
            reply = handle(msg)
        except Exception as e:
            reply = _rpc_error(msg.get("id") if isinstance(msg, dict) else None, -32603,
                               f"internal error: {type(e).__name__}: {e}")
        if reply is not None:
            send(reply)
