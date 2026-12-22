# Track C: MCP Server, Skill, and Plugin Bundle

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans (inline, TDD, one commit per task). You run in your own git worktree on your own branch. Do not merge, push, or touch files owned by other tracks (see Boundaries).

**Goal:** Any AI tool can use Atlas. An MCP server (`atlas mcp`) exposes every CLI command as a tool, a Claude skill teaches the flows and rules, and a plugin manifest bundles skill plus MCP server so it installs as one plugin (spec sections 13.1, 13.2, 13.3 build phase 6).

**Architecture:** The MCP tool list is generated from the argparse parser in `cli.build_parser()`, so every command added by any track (ledger, secrets, graph, later dreaming) appears as a tool with no MCP code change. A tool call builds argv, parses it with the same parser and runs `args.run(args)`, so CLI and MCP share all logic. The plugin lives at the repo root: `.claude-plugin\plugin.json`, `.mcp.json`, `skills\atlas\`.

**Tech Stack:** Python 3.10+, stdlib only (JSON-RPC 2.0 over stdio, newline-delimited). Spec: [docs/CONTEXT-ARCHITECTURE.md](../CONTEXT-ARCHITECTURE.md) sections 3.1, 5, 6, 8, 12, 13.

## How to run

- Venv for tests (shared, do not recreate): `C:/Users/navan/Code/atlas/.venv/Scripts/python.exe -m pytest -q` run with your worktree as the current directory.
- Read first: `atlas_cli/cli.py`, `atlas_cli/cmds/core.py` (how a command module registers), `atlas_cli/cmds/__init__.py`, `tests/test_e2e_cli.py` (subprocess pattern), and the spec sections above.
- Commands return dicts and never print. Only `cli.main` prints. The MCP server must never write anything to stdout except protocol messages.

## Global Constraints

- Standard library only. Cross-platform. No em dashes, en dashes, or `--` as punctuation in any text (including SKILL.md, README, JSON descriptions).
- Skill authoring rules: `SKILL.md` under 250 lines, no `.sh` files, no hardcoded `/tmp`, `/home`, `/usr`, `/mnt` paths, binary assets stay inside the skill folder.
- MCP protocol: JSON-RPC 2.0, one JSON object per line on stdin and stdout. Methods: `initialize` (reply with `protocolVersion` echoing the client's if it is `2024-11-05`, `2025-03-26` or `2025-06-18`, else `2025-03-26`; `capabilities: {"tools": {}}`; `serverInfo: {"name": "atlas", "version": <atlas_cli.__version__>}`), `notifications/initialized` (no reply), `ping` (reply `{}`), `tools/list`, `tools/call`. Unknown method with an id: error `-32601`. Invalid JSON: error `-32700` with `id: null`. Notifications (no id) never get a reply.
- Tool names: `atlas_` plus the command path with `-` and spaces replaced by `_` (for example `atlas_search`, `atlas_secret_set`). `mcp` itself is not a tool. A tool result is `{"content": [{"type": "text", "text": "<JSON of the command result>"}], "isError": false}`; domain errors give `isError: true` and text `{"ok": false, "error": "<code>", "message": "..."}`. An unexpected exception also gives `isError: true` with `error: "internal"`.

## Boundaries

You own: `atlas_cli/mcp_server.py`, `atlas_cli/cmds/mcp.py`, `tests/test_mcp.py`, `tests/test_skill.py`, `.claude-plugin\`, `.mcp.json`, `skills\`, `README.md`. Do not edit `cli.py`, `commands.py`, `db.py`, `scan.py`, `AGENTS.md`, other docs, or `pyproject.toml`. Other tracks are adding commands (`seen`, `record`, `tags`, `backlinks`, `related`, `secret set|get|list|rm`, `scan`) while you work; your docs must describe them anyway (see Task 3).

## Review Focus

1. A tool call that fails (bad argument, unknown workspace) returns `isError: true` and the server keeps running.
2. Nothing the commands do may corrupt the protocol stream: no stray prints, and a command that reads stdin (the CLI `secret set` without `--value`) is never invoked that way through MCP (the schema exposes `value`).
3. Boolean flags, integer options, repeatable options (`--workspace` on `setup`) and optional positionals (`search` text) map to correct JSON Schema and correct argv.
4. `tools/list` includes commands from modules that exist only in other branches once merged, without code changes here (test with a temporary extra command module).
5. The skill's trigger phrases and first-run flow match the spec exactly, and `commands.md` never goes stale (a test compares it with the live parser).

---

### Task 1: MCP server core

**Files:** Create `atlas_cli/mcp_server.py`, `atlas_cli/cmds/mcp.py`, `tests/test_mcp.py`.

**Interfaces:**
- Consumes: `cli.build_parser() -> argparse.ArgumentParser`, `errors.AtlasError`, `__version__`.
- Produces in `mcp_server.py`:
  - `build_tools(parser: argparse.ArgumentParser | None = None) -> list[dict]` each `{name, description, inputSchema}`. Walk the parser's subparsers recursively; a leaf parser is a tool. `description` is the subparser `help` (fallback `Run atlas <path>`). `inputSchema` is `{"type": "object", "properties": {...}, "required": [...], "additionalProperties": false}`. Argument mapping: positional becomes a property named after its dest, required unless `nargs` is `?` or `*`; `store_true` becomes `boolean`; `type=int` becomes `integer`; `action="append"` becomes `array` of `string`; `choices` become `enum`; everything else `string`. Skip `--help`, `--json`, `--version`, and the subparsers action itself.
  - `build_argv(tool: dict, arguments: dict) -> list[str]` (keep a private map from tool name to the command path and the parser's actions): emits command path, then positionals in order, then `--flag value` (booleans only when true, arrays repeated). Unknown argument names raise `AtlasError("bad_arguments", ...)`; a missing required argument raises the same.
  - `call_tool(name: str, arguments: dict | None) -> dict` returns the MCP result object described in Global Constraints. Unknown tool: `isError` result with `error: "unknown_tool"`.
  - `handle(msg: dict) -> dict | None` handles one JSON-RPC message and returns the response object or `None`.
  - `serve(stdin=None, stdout=None) -> None` reads lines until EOF, writes one JSON line per response, flushes after each, never raises on a bad line.
- `cmds/mcp.py`: `register(sub, common)` adds `atlas mcp` (help: `run the MCP server on stdio`), which calls `mcp_server.serve()` and returns no printable result (so `cli.main` must not print: return `None` and make `_out` tolerant, or have `run` return `{}` with a flag; choose the smallest change that does not edit `cli.py`: have `run` call `serve()` then `sys.exit(0)`).

- [ ] **Step 1: Write failing tests** in `tests/test_mcp.py`: `test_initialize_echoes_supported_version_and_falls_back`, `test_initialized_notification_has_no_reply`, `test_ping`, `test_tools_list_contains_core_commands_and_not_mcp` (assert `atlas_search`, `atlas_remember`, `atlas_replace`, `atlas_load`, `atlas_status` present, `atlas_mcp` absent), `test_search_schema_has_optional_text_and_boolean_flags_and_integer_limit` (Review Focus 3), `test_setup_schema_workspace_is_array`, `test_build_argv_maps_types_and_repeats`, `test_call_tool_remember_then_search_roundtrip` (uses the `sample` fixture; parse the text content as JSON), `test_call_tool_domain_error_is_iserror_and_server_continues` (Review Focus 1: unknown workspace, then a good call), `test_call_tool_bad_arguments`, `test_unknown_method_returns_32601`, `test_invalid_json_returns_32700_with_null_id`, `test_serve_never_writes_non_protocol_output` (run `serve` over `io.StringIO`, capture real `sys.stdout` with `capsys` and assert it is empty), `test_new_command_module_appears_as_tool` (Review Focus 4: write a temporary module with `register` into `atlas_cli/cmds` via `monkeypatch` of `cmds.__path__`, or register through a tmp package path, and assert `tools/list` includes it), `test_subprocess_stdio_smoke` (start `[sys.executable, "-m", "atlas_cli", "mcp"]` with `cwd` set to the repo root and env `ATLAS_HOME`, write initialize, notifications/initialized, tools/list, tools/call(atlas_status) lines, read replies, close stdin, assert exit code 0).
- [ ] **Step 2: Run** `pytest tests/test_mcp.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement** `mcp_server.py` and `cmds/mcp.py`.
- [ ] **Step 4: Run** the full suite. Expected: PASS.
- [ ] **Step 5: Commit** `Add MCP server generated from the CLI parser`.

---

### Task 2: Skill and references

**Files:** Create `skills\atlas\SKILL.md`, `skills\atlas\references\formats.md`, `skills\atlas\references\commands.md`, `tests/test_skill.py`.

**Interfaces:**
- Produces: the skill content described in spec 13.2 and 13.3:
  - `SKILL.md` front matter: `name: atlas`, a `description` containing every trigger phrase from the spec ("set up my context", "set up atlas", "new workspace", "remember that", "record decision", "what do we know about", "search atlas", "what is related to", "atlas status", "store this secret", "undo last cleanup"), and `allowed-tools: Bash(atlas *), Read`.
  - Sections in order: First run (run `atlas status --json`; not set up: ask for one folder only, run `atlas setup --root <dir>`, show the command menu once, then continue the request; folder missing: ask for the new location), Session start (`atlas load --ws <name>`, follow the returned `AGENTS.md`), Flows (remember, search, related, new workspace, secret, status, undo: each one or two CLI calls, using the spec 13.4 flow table), Session end (the section 3.1 capture question: decision, correction, preference, or nothing, with the exact line formats), Rules (the memory bar, connector first with the 7 and 90 day limits, `atlas seen` before and `atlas record` after reading a connector item, never write secrets, never open `atlas.db` or edit memory files by hand), Gotchas (empty list with a comment that real use fills it in).
  - `references\formats.md`: line format, front matter, relations section, source ref format, categories, tags, links without pages, from spec 3.2 and 5.
  - `references\commands.md`: every CLI command with its arguments, one line each, plus the matching MCP tool name. Include the commands other tracks are adding: `seen`, `record`, `tags`, `backlinks`, `related`, `secret set|get|list|rm|rekey`, `scan`, and the dreaming commands from the spec (`dream`, `undo`, `index`) marked `(planned)`. Group commands as in spec section 8.
- Tests in `tests/test_skill.py`: `test_skill_is_under_250_lines`, `test_front_matter_has_all_trigger_phrases_and_allowed_tools`, `test_skill_sections_present_in_order`, `test_first_run_asks_for_exactly_one_folder` (the First run section contains `atlas status --json` and `atlas setup --root` and the words "one folder"), `test_skill_never_tells_agent_to_edit_files_or_db_by_hand`, `test_commands_md_documents_every_live_cli_command` (walk `cli.build_parser()`, assert every leaf command path appears in `commands.md`; documenting extra planned commands is allowed), `test_commands_md_mentions_mcp_tool_names` (every live tool name from `mcp_server.build_tools()` appears), `test_no_banned_punctuation` (no em dash, en dash, or ` -- ` in any skill file), `test_no_shell_scripts_or_hardcoded_system_paths`.

- [ ] **Step 1: Write the failing tests** above.
- [ ] **Step 2: Run** `pytest tests/test_skill.py -q`. Expected: FAIL (files missing).
- [ ] **Step 3: Write** the three markdown files. Keep wording short and imperative, written for an AI agent reader.
- [ ] **Step 4: Run** the full suite. Expected: PASS.
- [ ] **Step 5: Commit** `Add atlas skill and references`.

---

### Task 3: Plugin manifest, MCP config, README

**Files:** Create `.claude-plugin\plugin.json`, `.mcp.json`, `README.md`. Modify `tests/test_skill.py`.

**Interfaces:**
- Produces:
  - `.claude-plugin\plugin.json`: `{"name": "atlas", "version": "0.1.0", "description": "Shared long-term memory for all your AI tools, in local Markdown with a SQLite index.", "skills": "./skills/", "mcpServers": "./.mcp.json"}` (check the current plugin manifest field names in the Claude Code plugin docs and match them; if unsure, use `skills` and `mcpServers` as shown and note it in your report).
  - `.mcp.json`: `{"mcpServers": {"atlas": {"command": "atlas", "args": ["mcp"]}}}`. Document `ATLAS_WORKSPACE` in the README as the per-bot setting.
  - `README.md` (written for a new user, no jargon): what Atlas is in two sentences, the three-step start from spec section "Get started in three steps" (`pipx install atlas-context`, `atlas setup`, `atlas add`), a short command table, how to connect an MCP tool (the JSON above plus `ATLAS_WORKSPACE`), how to install the plugin, where the data lives (Markdown in your root, `atlas.db` local only), privacy (secrets in the OS keychain, `[sensitive]` lines), and the dev setup (venv, `pytest`).
- Tests added to `tests/test_skill.py`: `test_plugin_manifest_valid_json_with_required_fields`, `test_mcp_json_points_at_atlas_mcp`, `test_plugin_version_matches_package_version` (compare with `atlas_cli.__version__`), `test_readme_mentions_install_setup_add_and_mcp`, `test_readme_has_no_banned_punctuation`.

- [ ] **Step 1: Write the failing tests.**
- [ ] **Step 2: Run** `pytest tests/test_skill.py -q`. Expected: FAIL.
- [ ] **Step 3: Write** the three files.
- [ ] **Step 4: Run** the full suite. Expected: PASS.
- [ ] **Step 5: Commit** `Add plugin manifest, MCP config, and README`.

---

## Done when

`pytest` is green in your worktree; the subprocess smoke test shows a real stdio session listing tools; the plugin folder structure matches spec 13.1. Report: branch name, commit list, test count, any rulings, and anything unfinished.
