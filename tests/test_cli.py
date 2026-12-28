from pathlib import Path
import io
import json
import os
import pytest
import subprocess
import sys

from atlas_cli import __version__, cli, mcp_server


# ======================================================================
# from test_e2e_cli.py
# ======================================================================

REPO = Path(__file__).resolve().parents[1]


def test_new_user_flow(tmp_path):
    home, root = tmp_path / "home", tmp_path / "my notes \u00fc"
    env = {**os.environ, "ATLAS_HOME": str(home), "ATLAS_TODAY": "2026-12-22", "PYTHONIOENCODING": "utf-8"}
    env.pop("ATLAS_WORKSPACE", None)

    def atlas(*args, ok=True):
        p = subprocess.run([sys.executable, str(REPO / "skills" / "atlas" / "scripts" / "atlas.py"), *args, "--json"], cwd=REPO, env=env,
                           capture_output=True, text=True, encoding="utf-8")
        assert (p.returncode == 0) == ok, p.stdout + p.stderr
        return json.loads(p.stdout)

    assert atlas("create", "--root", str(root), "--workspace", "alpha")["ok"]
    assert (home / "atlas.db").exists() and not list(root.rglob("atlas.db"))

    assert atlas("create", "Notes/plan.md", "--text", "- [decision] Pick option B", "--ws", "alpha")["status"] == "created"
    [hit] = atlas("search", "option B", "--ws", "alpha")["hits"]
    assert hit["category"] == "decision"

    assert atlas("update", "Notes/plan.md", "--text", "- [decision] Pick option C", "--ws", "alpha")["status"] == "updated"
    assert atlas("search", "option B", "--ws", "alpha")["hits"] == []
    assert "Pick option C" in atlas("fetch", "Notes/plan.md", "--ws", "alpha")["text"]
    [row] = atlas("search", "--history", "--ws", "alpha")["entries"]
    assert row["file"] == "Notes/plan.md" and row["reason"] == "updated by user"

    loaded = atlas("fetch", "--ws", "alpha")
    assert [a["level"] for a in loaded["agents"]] == ["self", "alpha"]

    assert atlas("admin", "status")["workspaces"][0]["name"] == "alpha"
    err = atlas("add", "x.md", "--text", "x", "--ws", "nope", ok=False)
    assert err["error"] == "workspace_not_found"


# ======================================================================
# from test_mcp.py
# ======================================================================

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
    s = tool("atlas_create")["inputSchema"]
    assert s["properties"]["workspace"] == {"type": "array", "items": {"type": "string"},
                                            "description": s["properties"]["workspace"]["description"]}
    assert s.get("required", []) == []
    assert s["properties"]["type"]["enum"] == ["personal", "team"]


def test_build_argv_maps_types_and_repeats():
    assert mcp_server.build_argv(tool("atlas_search"), {
        "text": "option B", "past": True, "sensitive": False, "limit": 5, "ws": "alpha"}) == [
        "search", "option B", "--ws=alpha", "--past", "--limit=5"]
    assert mcp_server.build_argv(tool("atlas_create"), {"root": "/x y", "workspace": ["a", "b"]}) == [
        "create", "--root=/x y", "--workspace=a", "--workspace=b"]
    assert mcp_server.build_argv(tool("atlas_admin_status"), {}) == ["admin", "status"]
    # a positional that looks like a flag must not be parsed as one
    argv = mcp_server.build_argv(tool("atlas_add"), {"path": "a.md", "text": "--src oops", "ws": "alpha"})
    assert argv[:2] == ["add", "a.md"] and set(argv[2:]) == {"--ws=alpha", "--text=--src oops"}


def test_build_argv_rejects_unknown_and_missing_arguments():
    from atlas_cli.config import AtlasError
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
    res, body = call("atlas_create", {"name": "x", "type": "galaxy"})
    assert res["isError"] is True and body["error"] == "bad_arguments"
    res, body = call("atlas_nonexistent", {})
    assert res["isError"] is True and body["error"] == "unknown_tool"
    r = mcp_server.handle(rpc("tools/call", {"name": "atlas_admin_status", "arguments": "oops"}))
    assert r["error"]["code"] == -32602


def test_unexpected_exception_is_internal_error(sample, monkeypatch):
    from atlas_cli import memory

    def boom():
        raise RuntimeError("kaput")
    monkeypatch.setattr(memory, "status", boom)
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
    from atlas_cli import memory

    real = memory.status

    def noisy():
        print("stray print")
        return real()
    monkeypatch.setattr(memory, "status", noisy)
    out = io.StringIO()
    msg = rpc("tools/call", {"name": "atlas_admin_status", "arguments": {}})
    mcp_server.serve(io.StringIO(json.dumps(msg) + "\n"), out)
    assert capsys.readouterr().out == ""
    [reply] = [json.loads(x) for x in out.getvalue().splitlines()]
    assert reply["result"]["isError"] is False
    assert "stray print" not in out.getvalue()


def test_command_reading_stdin_gets_nothing(sample, monkeypatch):
    from atlas_cli import memory

    seen = []

    def reader():
        seen.append(sys.stdin.read())
        return {"ok": True, "message": "x"}
    monkeypatch.setattr(memory, "status", reader)
    monkeypatch.setattr(sys, "stdin", io.StringIO("PROTOCOL DATA"))
    call("atlas_admin_status")
    assert seen == [""]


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
    p = subprocess.run([sys.executable, str(REPO / "skills" / "atlas" / "scripts" / "atlas.py"), "mcp"], cwd=REPO, env=env, capture_output=True,
                       text=True, encoding="utf-8", input="".join(json.dumps(m) + "\n" for m in msgs),
                       timeout=60)
    assert p.returncode == 0, p.stderr
    replies = [json.loads(x) for x in p.stdout.splitlines()]
    assert [r["id"] for r in replies] == [1, 2, 3]
    assert replies[0]["result"]["serverInfo"]["name"] == "atlas"
    assert "atlas_search" in {t["name"] for t in replies[1]["result"]["tools"]}
    assert replies[2]["result"]["content"][0]["type"] == "text"


def test_initialize_sends_a_short_guide_naming_every_tool():
    r = mcp_server.handle(rpc("initialize", {"protocolVersion": "2025-06-18"}))
    text = r["result"]["instructions"]
    assert len(text) < 4000
    for t in mcp_server.build_tools():
        assert t["name"] in text, t["name"]
    for phrase in ("atlas import my memory", "never replace", "Never save passwords"):
        assert phrase in text


def test_fetch_carries_the_same_guide_for_tools_without_mcp_instructions(root):
    from atlas_cli import memory
    memory.setup(root)
    msg = memory.load()["message"]
    assert "=== How to use Atlas ===" in msg and "atlas_search" in msg


def test_admin_hook_reads_stdin_and_prints_hook_json(root, tmp_path, monkeypatch, capsys):
    import io
    from atlas_cli import memory
    memory.setup(root)
    repo = tmp_path / "repo"
    repo.mkdir()
    memory.create("web", repos=[str(repo)])
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps({"cwd": str(repo), "hook_event_name": "SessionStart"})))
    assert cli.main(["admin", "hook"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["hookSpecificOutput"]["hookEventName"] == "SessionStart"
    assert "=== Coding workspace ===" in out["hookSpecificOutput"]["additionalContext"]
    monkeypatch.setattr("sys.stdin", io.StringIO("not json"))
    monkeypatch.chdir(tmp_path)
    assert cli.main(["admin", "hook"]) == 0
    assert capsys.readouterr().out.strip() == ""


def test_admin_hook_never_fails_before_setup(monkeypatch, capsys):
    import io
    monkeypatch.setattr("sys.stdin", io.StringIO("{}"))
    assert cli.main(["admin", "hook", "--ws", "self"]) == 0
    assert capsys.readouterr().out.strip() == ""


def _run(home, *args, cwd=REPO, ok=True, stdin=None):
    env = {**os.environ, "ATLAS_HOME": str(home), "ATLAS_TODAY": "2026-12-26", "PYTHONIOENCODING": "utf-8"}
    env.pop("ATLAS_WORKSPACE", None)
    p = subprocess.run([sys.executable, str(REPO / "skills" / "atlas" / "scripts" / "atlas.py"), *args, "--json"],
                       cwd=cwd, env=env, capture_output=True, text=True, encoding="utf-8", input=stdin)
    assert (p.returncode == 0) == ok, p.stdout + p.stderr
    return json.loads(p.stdout or p.stderr)


def test_first_setup_straight_into_a_coding_workspace_has_no_self(tmp_path):
    home, mem, repo = tmp_path / "home", tmp_path / "mem", tmp_path / "repo"
    repo.mkdir()
    r = _run(home, "create", "web", "--root", str(mem), "--coding", "--repo", str(repo))
    assert r["workspace"]["status"] == "created" and r["self"] is False
    assert "atlas admin hook --show --ws web" in r["next"] and "init" not in r["next"]
    assert not (mem / "self").exists()
    assert "This is a coding workspace" in (mem / "workspaces" / "web" / "AGENTS.md").read_text(encoding="utf-8")
    # Running it again, or reconnecting the folder, never adds Self.
    assert _run(home, "create", "web", "--root", str(mem), "--coding", "--repo", str(repo))["existing"] is True
    assert _run(home, "create", "--root", str(mem))["self"] is False
    assert not (mem / "self").exists()


def test_every_command_works_with_no_self(tmp_path):
    home, mem, repo, shared = tmp_path / "home", tmp_path / "mem", tmp_path / "repo", tmp_path / "shared"
    repo.mkdir()
    _run(home, "create", "web", "--root", str(mem), "--coding", "--repo", str(repo))
    t = _run(home, "create", "acme-team", "--type", "team", "--path", str(shared))
    assert "atlas admin pair <personal> acme-team" in t["next"]  # web is personal, so pairing fits

    st = _run(home, "admin", "status")
    assert st["self"]["set_up"] is False and st["self"]["missing"] == [] and st["problems"] == []
    assert "self: not set up (optional)" in st["message"]

    # Writes: a named workspace or the linked repo work; Self is refused with a clear error.
    _run(home, "add", "memory.md", "--text", "- [decision] Use SQLite [[Web]]", "--ws", "web")
    _run(home, "add", "memory.md", "--text", "- [decision] Use WAL mode [[Web]]", cwd=repo)
    for args in (["add", "memory.md", "--text", "- [fact] x"], ["create", "notes.md", "--text", "x"],
                 ["create", "Notes/"], ["fetch", "memory.md"], ["update", "memory.md", "--text", "x"],
                 ["delete", "memory.md"], ["admin", "init"], ["admin", "hook", "--show"],
                 ["search", "--history"]):
        err = _run(home, *args, ok=False)
        assert err["error"] == "no_self" and "atlas create self" in err["message"], args
    assert not (mem / "self").exists()

    # Reads: sqlite index and search see every workspace; fetch and the hook skip Self.
    assert [h["text"] for h in _run(home, "search", "SQLite")["hits"]] == ["Use SQLite #repo [[Web]]"]  # coding lines carry the repo tag
    assert len(_run(home, "search", "WAL", "--ws", "web")["hits"]) == 1
    f = _run(home, "fetch")
    assert f["self"] is False and "--ws" in f["next"]
    w = _run(home, "fetch", "--ws", "web")["message"]
    assert "=== self AGENTS.md ===" not in w and "=== me.md ===" not in w and "Use WAL mode" in w
    hook = json.loads(subprocess.run(
        [sys.executable, str(REPO / "skills" / "atlas" / "scripts" / "atlas.py"), "admin", "hook"],
        input=json.dumps({"cwd": str(repo)}), capture_output=True, text=True, encoding="utf-8",
        env={**os.environ, "ATLAS_HOME": str(home)}).stdout)
    ctx = hook["hookSpecificOutput"]["additionalContext"]
    assert "self AGENTS.md" not in ctx and "coding workspace" in ctx
    assert _run(home, "fetch", "--ws", "acme-team")["ok"]

    # Upkeep runs and touches no Self.
    _run(home, "admin", "index")
    _run(home, "admin", "scan")
    _run(home, "admin", "dream", "--dry-run")
    _run(home, "admin", "dream")
    _run(home, "admin", "init", "--ws", "web")
    _run(home, "admin", "hook", "--show", "--ws", "web")
    _run(home, "ai", "list")
    _run(home, "admin", "move-skills")
    assert not (mem / "self").exists()

    # Self can be added later, and then works like any first setup.
    s = _run(home, "create", "self")
    assert s["status"] == "created" and (mem / "self" / "me.md").exists() and "admin init" in s["next"]
    _run(home, "add", "memory.md", "--text", "- [preference] Short answers")
    assert _run(home, "admin", "status")["self"]["set_up"] is True
    assert _run(home, "create", "self")["status"] == "exists"


def test_plain_first_setup_still_makes_self(tmp_path):
    r = _run(tmp_path / "home", "create", "--root", str(tmp_path / "mem"))
    assert r["self"] is True and (tmp_path / "mem" / "self" / "me.md").exists()


def test_first_setup_straight_into_a_team_needs_no_personal_workspace(tmp_path):
    r = _run(tmp_path / "home", "create", "acme-team", "--root", str(tmp_path / "mem"),
             "--type", "team", "--path", str(tmp_path / "shared"))
    assert r["workspace"]["status"] == "created" and r["self"] is False
    assert (tmp_path / "shared" / "workspace.json").exists()
    assert "pair" not in r["next"]


def test_admin_capture_reads_stdin_prints_nothing_and_never_fails(root, tmp_path, monkeypatch, capsys):
    from atlas_cli import memory
    monkeypatch.setattr(memory, "_temp_folders", lambda: [str(tmp_path / "systemp")])
    memory.setup(root)
    f = tmp_path / "work" / "notes.md"
    f.parent.mkdir()
    f.write_text("# Notes\n\nhello\n", encoding="utf-8")
    ev = {"session_id": "s1", "cwd": str(f.parent), "tool_name": "Write", "tool_input": {"file_path": str(f)},
          "tool_response": {"filePath": str(f)}}
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(ev)))
    assert cli.main(["admin", "capture"]) == 0
    assert capsys.readouterr().out == ""
    assert (root / "self" / "Incoming" / "claude" / "2026-12-22-notes.md").is_file()
    monkeypatch.setenv("ATLAS_CAPTURE_DEBUG", "1")
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(ev)))
    assert cli.main(["admin", "capture"]) == 0
    assert "unchanged" in json.loads(capsys.readouterr().out)["systemMessage"]
    monkeypatch.delenv("ATLAS_CAPTURE_DEBUG")
    for bad in ("not json", "[]", ""):
        monkeypatch.setattr("sys.stdin", io.StringIO(bad))
        assert cli.main(["admin", "capture"]) == 0
        assert capsys.readouterr().out == ""


def test_admin_capture_never_fails_before_setup(monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO("{}"))
    assert cli.main(["admin", "capture"]) == 0
    assert capsys.readouterr().out == ""
