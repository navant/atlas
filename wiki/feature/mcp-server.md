# MCP server

`atlas mcp` runs an MCP server over stdio: JSON-RPC 2.0, one JSON object per line. It has no tool list of its own. Every leaf command of the argparse tree in `cli.build_parser()` becomes a tool, and every call runs through that same parser. Code: `skills/atlas/scripts/atlas_cli/mcp_server.py`.

## Tool generation

```mermaid
flowchart TD
    P[cli.build_parser] --> W[_walk subparsers]
    W -->|leaf, not in SKIP_TOOLS| L[_leaf_spec]
    L --> N["name = atlas_ + path joined by _ (dashes to _)"]
    L --> S[inputSchema from argparse actions]
    L --> A[positionals and options for argv]
```

- `_walk` (92-100) recurses into sub-parsers and makes a spec for each leaf, skipping paths in `SKIP_TOOLS = {("mcp",)}` (line 24) so the server does not expose itself.
- `_leaf_spec` (55-89) skips `help`, `json` and `version` (`SKIP_DESTS`, line 23). Tool description is the subcommand's `help`.
- `_prop` (37-52) maps actions to JSON schema: `store_true` to boolean, `nargs` `*`/`+` or `append` to array, `type=int` to integer, else string; `choices` become `enum`; `help` becomes `description`.
- Required: options with `required=True`, and positionals whose `nargs` is not `?` or `*`. `additionalProperties: false`.

Result: 26 tools today.

| Group | Tools |
|---|---|
| core (7) | `atlas_fetch`, `atlas_create`, `atlas_add`, `atlas_update`, `atlas_delete`, `atlas_search`, `atlas_archive` |
| ai (5) | `atlas_ai_discover`, `atlas_ai_register`, `atlas_ai_list`, `atlas_ai_migrate`, `atlas_ai_install` |
| admin (14) | `atlas_admin_status`, `atlas_admin_ledger`, `atlas_admin_pair`, `atlas_admin_repo`, `atlas_admin_hook`, `atlas_admin_git`, `atlas_admin_capture`, `atlas_admin_capture_folder`, `atlas_admin_move_skills`, `atlas_admin_init`, `atlas_admin_dream`, `atlas_admin_undo`, `atlas_admin_index`, `atlas_admin_scan` |

Argument names are argparse `dest` names, so `atlas update --with` is `with_line`, `--as` is `settle_as`, and `--from` is `from_paths`, `from_path` or `from_` depending on the command.

Adding an argparse option or subcommand automatically changes the MCP surface. `tests/test_skill.py` then expects the skill and `references/commands.md` to mention new tools, and the plugin zip must be rebuilt ([../06-other.md](../06-other.md)).

## Calling a tool

`call_tool(name, arguments)` (209-232):

1. Rebuild the parser and specs, find the spec (`unknown_tool` otherwise).
2. `_argv_for` (157-187): drop `None` values, reject unknown or missing arguments, type-check each value (`_check` 127-154), then build argv. Booleans become bare flags; other options use `--flag=value` so a value starting with `-` is not read as a flag; if a positional starts with `-`, `--` is inserted before positionals.
3. `parser.parse_args(argv)` with stderr captured; an argparse exit becomes `bad_arguments` with argparse's last error line.
4. Run `args.run(args)` with stdout redirected to stderr and stdin replaced by an empty stream (223-225, 235-242). This keeps protocol output clean and stops commands that read stdin (like `add` without `text`) from blocking.
5. Return `{"content": [{"type": "text", "text": <result JSON>}], "isError": false}`. `AtlasError` returns `{"ok": false, "error": code, "message": ...}` with `isError: true`; any other exception returns code `internal`.

## Protocol handling

`handle(msg)` (253-282):

| Method | Reply |
|---|---|
| `initialize` | requested `protocolVersion` if supported (`2024-11-05`, `2025-03-26`, `2025-06-18`), else `2025-03-26`; `capabilities: {"tools": {}}`; `serverInfo` with `__version__`; `instructions` |
| `ping` | `{}` |
| `tools/list` | all tools (`name`, `description`, `inputSchema`) |
| `tools/call` | as above |
| notification (no `id`) | no reply |
| anything else | JSON-RPC error `-32601` |

Bad JSON gives `-32700`; a non-object message or non-string method `-32600`; bad params `-32602`; an unexpected exception in `handle` `-32603` (`serve` 290-319). Output is `json.dumps(..., ensure_ascii=True)` plus `\n`, flushed per message.

## Instructions file

`guide()` (285-287) returns `templates/mcp_instructions.md`. It is sent as `instructions` on `initialize`, and also appended to `atlas fetch` output as "How to use Atlas" (`memory.load` 973-1031), so tools without MCP instructions support get the same guidance. It covers the core loop (fetch at start, search before answering, add one typed line, settle similar lines, confirm with `--preview`), where things go, and the flows (first run, pages, tidy up, toolkit, coding, hooks). Keep it short: every client loads it.

## Wiring

- Plugin: `.mcp.json` runs `python3 ${CLAUDE_PLUGIN_ROOT}/skills/atlas/scripts/atlas.py mcp`.
- Installed CLI: `atlas mcp` (`cli._register_mcp`, `cli.py` 358-366).

Tests: `tests/test_cli.py` (protocol, tool list, calls), `tests/test_toolkit.py::test_ai_commands_become_mcp_tools`, `tests/test_memory.py::test_mcp_atlas_update_has_settle_options`.

Related: [cli-and-next-hints.md](cli-and-next-hints.md), [../03-integration.md](../03-integration.md).

## Local plugin packages

Run `python3 scripts/build_plugin.py` and commit both archives. Claude uses `dist/Claude/atlas.plugin`. Extract `dist/ChatGPT/atlas.zip` for the local marketplace. It packages the same skill and uses the installed `atlas mcp` on PATH.
