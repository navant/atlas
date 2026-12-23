# Atlas command reference

Seven everyday commands: `create`, `add`, `update`, `delete`, `search`, `fetch`, `archive`. Upkeep and plumbing sit under `atlas admin`.

Every CLI command has an MCP tool with the same arguments. The tool name is `atlas_` plus the command path with spaces and `-` replaced by `_` (for example `atlas admin dream` is `atlas_admin_dream`). In MCP, flag arguments are JSON properties (for example `{"text": "pricing", "ws": "alpha", "past": true}`), and repeatable flags are arrays.

Add `--json` to any CLI command for the full result as JSON. `--ws <name>` picks the workspace (default: `ATLAS_WORKSPACE`, else Self).

## Everyday commands

| Command | Does | MCP tool |
|---|---|---|
| `atlas create --root <dir> [--workspace <name>]...` | Sets up Self, the index, and optional personal workspaces. Safe to repeat. | `atlas_create` |
| `atlas create <name> [--type personal\|team] [--bot <bot>] [--path <dir>] [--members <a,b>]` | Creates a workspace with its fixed files and registers it | `atlas_create` |
| `atlas add <text> [--src <ref>] [--ws <name>] [--file <name>] [--section <name>]` | Adds a line to `memory.md`, or to another file such as `AGENTS.md` or `me.md`. The scan runs first. | `atlas_add` |
| `atlas update <old> <new> [--src <ref>] [--ws <name>] [--file <name>]` | Replaces the one line that matches `<old>`. The old line goes to history. | `atlas_update` |
| `atlas delete <text> [--ws <name>] [--file <name>]` | Moves the one matching line to history. Nothing is lost. | `atlas_delete` |
| `atlas search [<text>] [--ws <name>] [--past] [--sensitive] [--tag <t>] [--category <c>] [--limit <n>]` | Search memory. `--past` adds Archive and history. `--sensitive` includes `[sensitive]` lines. | `atlas_search` |
| `atlas search --tags` | Tags in use and their counts | `atlas_search` |
| `atlas search --history [--limit <n>]` | Replaced and removed lines, newest first | `atlas_search` |
| `atlas search --backlinks <name>` | Everything that links to a thing | `atlas_search` |
| `atlas search --related <name> [--depth 2] [--relation <r>]` | Lines and files linked to a thing, following links | `atlas_search` |
| `atlas fetch [--ws <name>]` | What a bot reads at session start: AGENTS.md (Self then workspace), me.md, memory.md, skills list | `atlas_fetch` |
| `atlas archive <path> [--ws <name>]` | Moves a finished folder (relative to the workspace) into `Archive/` | `atlas_archive` |
| `atlas mcp` | Runs the MCP server on stdio (not itself a tool) | none |

## Upkeep and plumbing (`atlas admin ...`)

| Command | Does | MCP tool |
|---|---|---|
| `atlas admin dream [--ws <name>] [--no-consolidate] [--dry-run]` | Runs every dreaming step: lock, index, scan, clean, links and tags, overflow, stale mark, log. Atlas never schedules it. | `atlas_admin_dream` |
| `atlas admin undo <date>` | Restores lines dreaming moved to history on that date (YYYY-MM-DD) | `atlas_admin_undo` |
| `atlas admin index [--force]` | Refreshes the local search index | `atlas_admin_index` |
| `atlas admin status` | Workspaces, sizes, problems | `atlas_admin_status` |
| `atlas admin scan [--dry-run]` | Moves secrets to the keychain and tags sensitive lines in existing files | `atlas_admin_scan` |
| `atlas admin seen <ref>` | Was this connector item already read: unread, changed, or read with summary | `atlas_admin_seen` |
| `atlas admin record <ref> --summary "<one line>"` | Records that an item was read, with a one-line summary | `atlas_admin_record` |
| `atlas admin secret set <name> [--value <v>]` | Stores a secret in the OS keychain (team workspaces use `age`). Over MCP pass `value`. | `atlas_admin_secret_set` |
| `atlas admin secret get <name>` | Returns a secret at run time. Never write it to a file. | `atlas_admin_secret_get` |
| `atlas admin secret list` | Lists secret names (never values) | `atlas_admin_secret_list` |
| `atlas admin secret rm <name>` | Removes a secret | `atlas_admin_secret_rm` |
| `atlas admin secret rekey` | Re-encrypts team secrets after a member change | `atlas_admin_secret_rekey` |

Over MCP, `atlas_admin_secret_get`, `_set` and `_rm` are hidden unless the user sets `ATLAS_MCP_SECRETS=1` for the server, so a prompt injection in a connector item cannot read out secrets. `atlas_admin_secret_list` is always available. A value sent through MCP passes through the model, so prefer the user's own terminal for `secret set`.

## Errors

Failures return `{"ok": false, "error": "<code>", "message": "..."}`. Over MCP the result has `isError: true`. Common codes: `workspace_not_found`, `bad_arguments`, `unknown_tool`, `internal`. Fix the cause named in `message` and retry once.
