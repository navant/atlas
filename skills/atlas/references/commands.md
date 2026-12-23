# Atlas command reference

Seven everyday commands. `create` makes things: a workspace (`name`), a folder (`path/`) or a file (`path.md`); with `--root` it is the first-time setup. `fetch`, `add`, `update`, `delete` work on files. `search` and `archive`. Upkeep and plumbing sit under `atlas admin`.

Every CLI command has an MCP tool with the same arguments. The tool name is `atlas_` plus the command path with spaces and `-` replaced by `_` (for example `atlas admin dream` is `atlas_admin_dream`). In MCP, options are JSON properties (for example `{"path": "Notes/plan.md", "text": "...", "ws": "alpha"}`), and repeatable options are arrays.

Add `--json` to any CLI command for the full result as JSON. `--ws <name>` picks the workspace (default: `ATLAS_WORKSPACE`, else Self). Paths are relative to the workspace and must be Markdown (`.md`) files outside `.atlas` and `Archive`. Content comes from `--text`, or from stdin if `--text` is missing. Over MCP always pass `text`.

## Everyday commands

| Command | Does | MCP tool |
|---|---|---|
| `atlas create --root <dir> [--workspace <name>]...` | First-time setup: Self, the index, optional personal workspaces. Safe to repeat. | `atlas_create` |
| `atlas create <name> [--type personal\|team] [--bot <bot>] [--path <dir>] [--members <a,b>]` | Creates a workspace with its fixed files and registers it in `atlas.json`. Team: `--path` is the shared folder; if it already holds a team workspace, this joins it and changes nothing there. | `atlas_create` |
| `atlas create <path/> [--ws <name>]` | Creates a folder (path ends in `/`) | `atlas_create` |
| `atlas create <path.md> [--template project\|area\|person\|memory] [--text <content>] [--ws <name>]` | Creates a new file: from the template (or a plain front matter header), plus any text. Fails if it exists. | `atlas_create` |
| `atlas fetch [<path>] [--ws <name>] [--sensitive]` | Reads a file. With no path: what a bot reads at session start (AGENTS.md Self then workspace, me.md, memory.md, skills list). `[sensitive]` lines are hidden unless `--sensitive`. | `atlas_fetch` |
| `atlas add <path> [--text <content>] [--ws <name>]` | Appends to a file that exists. Use `create` for a new file. | `atlas_add` |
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

## Upkeep and plumbing (`atlas admin ...`)

| Command | Does | MCP tool |
|---|---|---|
| `atlas admin status` | Workspaces, sizes, problems | `atlas_admin_status` |
| `atlas admin init [--ws <name>] [--from <path>...]` | Reads, never writes. Lists which starting files of Self (`me.md`, `AGENTS.md`) or a workspace (`AGENTS.md`, `memory.md`) still hold only their template (`filled`), and returns what other AI tools already know (`sources`, secrets replaced by `<secret>`): for Self the user-level files of Claude Code, Codex, Gemini CLI, opencode and Windsurf plus `CLAUDE.md` imports; for a workspace only the files or folders in `--from`. The skill drafts from it and writes with `update` after the user confirms | `atlas_admin_init` |
| `atlas admin dream [--ws <name>] [--dry-run]` | Runs dreaming: lock, index, scan (report only), clean duplicates and conflict copies, links and tags, overflow, log. Atlas never schedules it. | `atlas_admin_dream` |
| `atlas admin ledger <ref>... [--record] [--by <bot>] [--ws <name>]` | Splits connector refs (`mail:<id>` ...) into `new` and `seen` (already read, with date and who). `--record` adds the new ones to `.atlas/ledger.md` of that workspace | `atlas_admin_ledger` |
| `atlas admin undo <date>` | Restores lines dreaming moved to history on that date (YYYY-MM-DD) | `atlas_admin_undo` |
| `atlas admin index [--force]` | Refreshes the local search index | `atlas_admin_index` |
| `atlas admin scan [--dry-run]` | Reports secrets in existing files (never changes or prints them) and tags sensitive lines | `atlas_admin_scan` |

## Errors

Failures return `{"ok": false, "error": "<code>", "message": "..."}`. Over MCP the result has `isError: true`. Common codes: `file_missing`, `file_exists`, `bad_file`, `no_content`, `secret_detected`, `workspace_not_found`, `bad_arguments`, `unknown_tool`, `internal`. Fix the cause named in `message` and retry once.
