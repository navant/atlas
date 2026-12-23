# Atlas command reference

Seven everyday commands work on files: `fetch`, `create`, `add`, `update`, `delete`, `search`, `archive`. Setup, upkeep and plumbing sit under `atlas admin`.

Every CLI command has an MCP tool with the same arguments. The tool name is `atlas_` plus the command path with spaces and `-` replaced by `_` (for example `atlas admin dream` is `atlas_admin_dream`). In MCP, options are JSON properties (for example `{"path": "Notes/plan.md", "text": "...", "ws": "alpha"}`), and repeatable options are arrays.

Add `--json` to any CLI command for the full result as JSON. `--ws <name>` picks the workspace (default: `ATLAS_WORKSPACE`, else Self). Paths are relative to the workspace and must be Markdown (`.md`) files outside `.atlas` and `Archive`. Content comes from `--text`, or from stdin if `--text` is missing. Over MCP always pass `text`.

## Everyday commands

| Command | Does | MCP tool |
|---|---|---|
| `atlas fetch [<path>] [--ws <name>] [--sensitive]` | Reads a file. With no path: what a bot reads at session start (AGENTS.md Self then workspace, me.md, memory.md, skills list). `[sensitive]` lines are hidden unless `--sensitive`. | `atlas_fetch` |
| `atlas create <path> [--text <content>] [--ws <name>]` | Writes a new file. Fails if it exists. | `atlas_create` |
| `atlas add <path> [--text <content>] [--ws <name>]` | Appends to a file. Creates it if missing. | `atlas_add` |
| `atlas update <path> [--text <content>] [--ws <name>]` | Replaces the whole file. The old version is kept in `Archive/versions/`. Fetch first. | `atlas_update` |
| `atlas delete <path> [--ws <name>]` | Moves the file to `Archive/deleted/`. Fixed files (`AGENTS.md`, `memory.md`, `me.md`) cannot be deleted. | `atlas_delete` |
| `atlas search [<text>] [--ws <name>] [--past] [--sensitive] [--tag <t>] [--category <c>] [--limit <n>]` | Search memory. `--past` adds Archive. `--sensitive` includes `[sensitive]` lines. | `atlas_search` |
| `atlas search --tags` | Tags in use and their counts | `atlas_search` |
| `atlas search --history [--limit <n>]` | Recent updates, deletes and archives, newest first | `atlas_search` |
| `atlas search --backlinks <name>` | Everything that links to a thing | `atlas_search` |
| `atlas search --related <name> [--depth 2] [--relation <r>]` | Lines and files linked to a thing, following links | `atlas_search` |
| `atlas archive <folder> [--ws <name>]` | Moves a finished folder into `Archive/` | `atlas_archive` |
| `atlas mcp` | Runs the MCP server on stdio (not itself a tool) | none |

Every write is scanned first. A secret blocks it (nothing is written). A line with a word the user marked sensitive gets `[sensitive]`.

## Setup, upkeep and plumbing (`atlas admin ...`)

| Command | Does | MCP tool |
|---|---|---|
| `atlas admin setup --root <dir> [--workspace <name>]...` | First-time setup: Self, the index, optional personal workspaces. Safe to repeat. | `atlas_admin_setup` |
| `atlas admin workspace <name> [--type personal\|team] [--bot <bot>] [--path <dir>] [--members <a,b>]` | Creates a workspace with its fixed files and registers it | `atlas_admin_workspace` |
| `atlas admin status` | Workspaces, sizes, problems | `atlas_admin_status` |
| `atlas admin dream [--ws <name>] [--no-consolidate] [--dry-run]` | Runs every dreaming step: lock, index, scan, clean, links and tags, overflow, stale mark, log. Atlas never schedules it. | `atlas_admin_dream` |
| `atlas admin undo <date>` | Restores lines dreaming moved to history on that date (YYYY-MM-DD) | `atlas_admin_undo` |
| `atlas admin index [--force]` | Refreshes the local search index | `atlas_admin_index` |
| `atlas admin scan [--dry-run]` | Reports secrets in existing files (never changes or prints them) and tags sensitive lines | `atlas_admin_scan` |
| `atlas admin seen <ref>` | Was this connector item already read: unread, changed, or read with summary | `atlas_admin_seen` |
| `atlas admin record <ref> --summary "<one line>"` | Records that an item was read, with a one-line summary | `atlas_admin_record` |

## Errors

Failures return `{"ok": false, "error": "<code>", "message": "..."}`. Over MCP the result has `isError: true`. Common codes: `file_missing`, `file_exists`, `bad_file`, `no_content`, `secret_detected`, `workspace_not_found`, `bad_arguments`, `unknown_tool`, `internal`. Fix the cause named in `message` and retry once.
