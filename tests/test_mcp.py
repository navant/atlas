import io
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from atlas_cli import __version__, cmds, mcp_server

REPO = Path(__file__).resolve().parents[1]


def rpc(method, params=None, id=1):
    msg = {"jsonrpc": "2.0", "method": method}
    if id is not None:
        msg["id"] = id
    if params is not None:
        msg["params"] = params
    return msg


def tool(name):
    [t] = [t for t in mcp_server.build_tools() if t["name"] == name]
    return t


def call(name, arguments=None):
    res = mcp_server.handle(rpc("tools/call", {"name": name, "arguments": arguments or {}}))["result"]
    return res, json.loads(res["content"][0]["text"])


def test_initialize_echoes_supported_version_and_falls_back():
    r = mcp_server.handle(rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}}))
    assert r["jsonrpc"] == "2.0" and r["id"] == 1
    assert r["result"]["protocolVersion"] == "2025-06-18"
    assert r["result"]["capabilities"] == {"tools": {}}
    assert r["result"]["serverInfo"] == {"name": "atlas", "version": __version__}
    r = mcp_server.handle(rpc("initialize", {"protocolVersion": "2024-11-05"}))
    assert r["result"]["protocolVersion"] == "2024-11-05"
    r = mcp_server.handle(rpc("initialize", {"protocolVersion": "1999-01-01"}))
    assert r["result"]["protocolVersion"] == "2025-03-26"
    r = mcp_server.handle(rpc("initialize"))
    assert r["result"]["protocolVersion"] == "2025-03-26"


def test_initialized_notification_has_no_reply():
    assert mcp_server.handle(rpc("notifications/initialized", id=None)) is None
    assert mcp_server.handle(rpc("some/unknown/notification", id=None)) is None


def test_ping():
    assert mcp_server.handle(rpc("ping", id=7)) == {"jsonrpc": "2.0", "id": 7, "result": {}}


def test_tools_list_contains_core_commands_and_not_mcp():
    r = mcp_server.handle(rpc("tools/list"))
    names = {t["name"] for t in r["result"]["tools"]}
    assert {"atlas_search", "atlas_add", "atlas_update", "atlas_fetch", "atlas_admin_status"} <= names
    assert "atlas_mcp" not in names
    for t in r["result"]["tools"]:
        assert t["description"]
        assert t["inputSchema"]["type"] == "object"
        assert t["inputSchema"]["additionalProperties"] is False


def test_search_schema_has_optional_text_and_boolean_flags_and_integer_limit():
    s = tool("atlas_search")["inputSchema"]
    assert s["properties"]["text"]["type"] == "string"
    assert "text" not in s["required"]
    assert s["properties"]["past"]["type"] == "boolean"
    assert s["properties"]["sensitive"]["type"] == "boolean"
    assert s["properties"]["limit"]["type"] == "integer"
    assert s["properties"]["ws"]["type"] == "string"
    assert "json" not in s["properties"] and "help" not in s["properties"]
    r = tool("atlas_add")["inputSchema"]
    assert r["required"] == ["path"]


def test_setup_schema_workspace_is_array():
    s = tool("atlas_admin_setup")["inputSchema"]
    assert s["properties"]["workspace"] == {"type": "array", "items": {"type": "string"},
                                            "description": s["properties"]["workspace"]["description"]}
    assert s["required"] == ["root"]
    assert tool("atlas_admin_workspace")["inputSchema"]["properties"]["type"]["enum"] == ["personal", "team"]


def test_build_argv_maps_types_and_repeats():
    assert mcp_server.build_argv(tool("atlas_search"), {
        "text": "option B", "past": True, "sensitive": False, "limit": 5, "ws": "alpha"}) == [
        "search", "option B", "--ws=alpha", "--past", "--limit=5"]
    assert mcp_server.build_argv(tool("atlas_admin_setup"), {"root": "/x y", "workspace": ["a", "b"]}) == [
        "admin", "setup", "--root=/x y", "--workspace=a", "--workspace=b"]
    assert mcp_server.build_argv(tool("atlas_admin_status"), {}) == ["admin", "status"]
    # a positional that looks like a flag must not be parsed as one
    argv = mcp_server.build_argv(tool("atlas_add"), {"path": "a.md", "text": "--src oops", "ws": "alpha"})
    assert argv[:2] == ["add", "a.md"] and set(argv[2:]) == {"--ws=alpha", "--text=--src oops"}


def test_build_argv_rejects_unknown_and_missing_arguments():
    from atlas_cli.errors import AtlasError
    with pytest.raises(AtlasError) as e:
        mcp_server.build_argv(tool("atlas_admin_status"), {"nope": 1})
    assert e.value.code == "bad_arguments"
    with pytest.raises(AtlasError) as e:
        mcp_server.build_argv(tool("atlas_add"), {})
    assert e.value.code == "bad_arguments"
    with pytest.raises(AtlasError) as e:
        mcp_server.build_argv(tool("atlas_search"), {"limit": "five"})
    assert e.value.code == "bad_arguments"


def test_call_tool_remember_then_search_roundtrip(sample):
    res, body = call("atlas_add", {"path": "memory.md", "text": "- [decision] Pick vendor Q", "ws": "alpha"})
    assert res["isError"] is False and body["status"] == "appended"
    res, body = call("atlas_search", {"text": "vendor Q", "ws": "alpha"})
    assert res["isError"] is False
    [hit] = body["hits"]
    assert hit["category"] == "decision"
    assert res["content"][0]["type"] == "text"


def test_call_tool_domain_error_is_iserror_and_server_continues(sample):
    out = io.StringIO()
    lines = [
        rpc("tools/call", {"name": "atlas_add", "arguments": {"path": "x.md", "text": "x", "ws": "nope"}}, id=1),
        rpc("tools/call", {"name": "atlas_admin_status", "arguments": {}}, id=2),
    ]
    mcp_server.serve(io.StringIO("\n".join(json.dumps(m) for m in lines) + "\n"), out)
    first, second = [json.loads(x) for x in out.getvalue().splitlines()]
    assert first["result"]["isError"] is True
    body = json.loads(first["result"]["content"][0]["text"])
    assert body["ok"] is False and body["error"] == "workspace_not_found" and body["message"]
    assert second["result"]["isError"] is False


def test_call_tool_bad_arguments(sample):
    res, body = call("atlas_search", {"bogus": 1})
    assert res["isError"] is True and body["error"] == "bad_arguments"
    res, body = call("atlas_admin_workspace", {"name": "x", "type": "galaxy"})
    assert res["isError"] is True and body["error"] == "bad_arguments"
    res, body = call("atlas_nonexistent", {})
    assert res["isError"] is True and body["error"] == "unknown_tool"
    r = mcp_server.handle(rpc("tools/call", {"name": "atlas_admin_status", "arguments": "oops"}))
    assert r["error"]["code"] == -32602


def test_unexpected_exception_is_internal_error(sample, monkeypatch):
    from atlas_cli import commands

    def boom():
        raise RuntimeError("kaput")
    monkeypatch.setattr(commands, "status", boom)
    res, body = call("atlas_admin_status")
    assert res["isError"] is True and body["error"] == "internal" and "kaput" in body["message"]


def test_unknown_method_returns_32601():
    r = mcp_server.handle(rpc("resources/list", id=3))
    assert r["id"] == 3 and r["error"]["code"] == -32601


def test_invalid_json_returns_32700_with_null_id():
    out = io.StringIO()
    mcp_server.serve(io.StringIO("{not json\n" + json.dumps(rpc("ping", id=2)) + "\n"), out)
    first, second = [json.loads(x) for x in out.getvalue().splitlines()]
    assert first["error"]["code"] == -32700 and first["id"] is None
    assert second["result"] == {}


def test_serve_never_writes_non_protocol_output(sample, capsys, monkeypatch):
    from atlas_cli import commands

    real = commands.status

    def noisy():
        print("stray print")
        return real()
    monkeypatch.setattr(commands, "status", noisy)
    out = io.StringIO()
    msg = rpc("tools/call", {"name": "atlas_admin_status", "arguments": {}})
    mcp_server.serve(io.StringIO(json.dumps(msg) + "\n"), out)
    assert capsys.readouterr().out == ""
    [reply] = [json.loads(x) for x in out.getvalue().splitlines()]
    assert reply["result"]["isError"] is False
    assert "stray print" not in out.getvalue()


def test_command_reading_stdin_gets_nothing(sample, monkeypatch):
    from atlas_cli import commands

    seen = []

    def reader():
        seen.append(sys.stdin.read())
        return {"ok": True, "message": "x"}
    monkeypatch.setattr(commands, "status", reader)
    monkeypatch.setattr(sys, "stdin", io.StringIO("PROTOCOL DATA"))
    call("atlas_admin_status")
    assert seen == [""]


def test_new_command_module_appears_as_tool(tmp_path, monkeypatch):
    pkg = tmp_path / "extra"
    pkg.mkdir()
    (pkg / "zz_demo.py").write_text(
        "def register(sub, common):\n"
        "    g = sub.add_parser('demo-group', parents=[common], help='demo group')\n"
        "    s = g.add_argument('--n', type=int, default=1)\n"
        "    g.set_defaults(run=lambda a: {'ok': True, 'message': 'n=%d' % a.n})\n",
        encoding="utf-8")
    monkeypatch.setattr(cmds, "__path__", [*cmds.__path__, str(pkg)])
    monkeypatch.delitem(sys.modules, "atlas_cli.cmds.zz_demo", raising=False)
    import importlib
    importlib.invalidate_caches()
    try:
        names = {t["name"] for t in mcp_server.handle(rpc("tools/list"))["result"]["tools"]}
        assert "atlas_demo_group" in names
        res, body = call("atlas_demo_group", {"n": 4})
        assert res["isError"] is False and body["message"] == "n=4"
    finally:
        sys.modules.pop("atlas_cli.cmds.zz_demo", None)


def test_subprocess_stdio_smoke(tmp_path):
    env = {**os.environ, "ATLAS_HOME": str(tmp_path / "home"), "ATLAS_TODAY": "2026-12-22",
           "PYTHONIOENCODING": "utf-8"}
    env.pop("ATLAS_WORKSPACE", None)
    msgs = [
        rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                           "clientInfo": {"name": "t", "version": "0"}}, id=1),
        rpc("notifications/initialized", id=None),
        rpc("tools/list", id=2),
        rpc("tools/call", {"name": "atlas_admin_status", "arguments": {}}, id=3),
    ]
    p = subprocess.run([sys.executable, "-m", "atlas_cli", "mcp"], cwd=REPO, env=env, capture_output=True,
                       text=True, encoding="utf-8", input="".join(json.dumps(m) + "\n" for m in msgs),
                       timeout=60)
    assert p.returncode == 0, p.stderr
    replies = [json.loads(x) for x in p.stdout.splitlines()]
    assert [r["id"] for r in replies] == [1, 2, 3]
    assert replies[0]["result"]["serverInfo"]["name"] == "atlas"
    assert "atlas_search" in {t["name"] for t in replies[1]["result"]["tools"]}
    assert replies[2]["result"]["content"][0]["type"] == "text"
