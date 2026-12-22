# Atlas command reference

Every CLI command has an MCP tool with the same arguments. The tool name is `atlas_` plus the command with spaces and `-` replaced by `_`. In MCP, flag arguments are JSON properties (for example `{"text": "pricing", "ws": "alpha", "past": true}`), and repeatable flags are arrays.

Add `--json` to any CLI command for the full result as JSON. `--ws <name>` picks the workspace (default: `ATLAS_WORKSPACE`, else Self).

Commands marked `(planned)` are in the spec but may not exist yet. Run `atlas --help` to see what the installed version has. Commands from the other milestone 2 tracks (ledger, graph, secrets, scan) are listed here and exist once those tracks are merged.

## Setup and workspaces

| Command | Does | MCP tool |
|---|---|---|
| `atlas setup --root <dir> [--workspace <name>]...` | Creates Self, the index, and optional personal workspaces. Safe to repeat. | `atlas_setup` |
| `atlas add <name> [--type personal\|team] [--bot <bot>] [--path <dir>] [--members <a,b>]` | Creates a workspace with its fixed files and registers it | `atlas_add` |
| `atlas status` | Workspaces, sizes, problems | `atlas_status` |
| `atlas mcp` | Runs the MCP server on stdio (not itself a tool) | none |

## Reading

| Command | Does | MCP tool |
|---|---|---|
| `atlas load [--ws <name>]` | What a bot reads at session start: AGENTS.md (Self then workspace), me.md, memory.md, skills list | `atlas_load` |
| `atlas search [<text>] [--ws <name>] [--past] [--sensitive] [--tag <t>] [--category <c>] [--limit <n>]` | Search memory. `--past` adds Archive and history. `--sensitive` includes `[sensitive]` lines. | `atlas_search` |
| `atlas related <name> [--depth 2] [--relation <r>]` | Lines and files linked to a thing, following links | `atlas_related` |
| `atlas backlinks <name>` | Everything that links to a thing | `atlas_backlinks` |
| `atlas tags [--ws <name>]` | Tags in use and their counts | `atlas_tags` |
| `atlas history [--ws <name>] [--limit <n>]` | Replaced and removed lines, newest first | `atlas_history` |

## Writing

| Command | Does | MCP tool |
|---|---|---|
| `atlas remember <text> [--src <ref>] [--ws <name>] [--file <name>] [--section <name>]` | Adds a line to `memory.md`, or to another file such as `AGENTS.md` or `me.md`. The scan runs first. | `atlas_remember` |
| `atlas replace <old> <new> [--src <ref>] [--ws <name>] [--file <name>]` | Replaces the one line that matches `<old>`. The old line goes to history. | `atlas_replace` |
| `atlas forget <text> [--ws <name>] [--file <name>]` | Moves the one matching line to history | `atlas_forget` |
| `atlas archive <path> [--ws <name>]` | Moves a finished folder (relative to the workspace) into `Archive/` | `atlas_archive` |

## Ledger

| Command | Does | MCP tool |
|---|---|---|
| `atlas seen <ref>` | Was this connector item already read: unread, changed, or read with summary | `atlas_seen` |
| `atlas record <ref> --summary "<one line>"` | Records that an item was read, with a one-line summary | `atlas_record` |

## Secrets

| Command | Does | MCP tool |
|---|---|---|
| `atlas secret set <name> [--value <v>]` | Stores a secret in the OS keychain. Over MCP pass `value`. | `atlas_secret_set` |
| `atlas secret get <name>` | Returns a secret at run time. Never write it to a file. | `atlas_secret_get` |
| `atlas secret list` | Lists secret names (never values) | `atlas_secret_list` |
| `atlas secret rm <name>` | Removes a secret | `atlas_secret_rm` |
| `atlas secret rekey` | Re-encrypts team secrets after a member change | `atlas_secret_rekey` |
| `atlas scan` | Finds secrets and sensitive content in files | `atlas_scan` |

## Maintenance

| Command | Does | MCP tool |
|---|---|---|
| `atlas index` (planned) | Reindexes changed files | `atlas_index` |
| `atlas dream [--ws <name>] [--no-consolidate] [--dry-run]` (planned) | Runs every dreaming step | `atlas_dream` |
| `atlas undo <date>` (planned) | Restores lines dreaming moved to history on that date | `atlas_undo` |

## Errors

Failures return `{"ok": false, "error": "<code>", "message": "..."}`. Over MCP the result has `isError: true`. Common codes: `workspace_not_found`, `bad_arguments`, `unknown_tool`, `internal`. Fix the cause named in `message` and retry once.
