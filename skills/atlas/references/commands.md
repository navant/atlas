# Atlas command reference

Seven everyday commands. `create` makes things: a workspace (`name`), a folder (`path/`) or a file (`path.md`); with `--root` it is the first-time setup. `fetch`, `add`, `update`, `delete` work on files. `search` and `archive`. Upkeep and plumbing sit under `atlas admin`.

Every CLI command has an MCP tool with the same arguments. The tool name is `atlas_` plus the command path with spaces and `-` replaced by `_` (for example `atlas admin dream` is `atlas_admin_dream`). In MCP, options are JSON properties (for example `{"path": "Notes/plan.md", "text": "...", "ws": "alpha"}`), and repeatable options are arrays.

Some results end with one suggested next step: a `next` field and a last `Next: ...` line in `message` (after setup, a new workspace, `add`, `ai register`, `admin dream` and `admin status`). Offer it to the user.

Add `--json` to any CLI command for the full result as JSON. `--ws <name>` picks the workspace (default: `ATLAS_WORKSPACE`, else the coding workspace linked to the current folder, else Self). Paths are relative to the workspace and must be Markdown (`.md`) files outside `.atlas` and `Archive`. Content comes from `--text`, or from stdin if `--text` is missing. Over MCP always pass `text`.

## Everyday commands

| Command | Does | MCP tool |
|---|---|---|
| `atlas create --root <dir> [--workspace <name>]...` | First-time setup: Self, the index, optional personal workspaces. Safe to repeat. | `atlas_create` |
| `atlas create <name> --root <dir> [--coding --repo <dir> \| --type team --path <dir>]` | First-time setup straight into one workspace, coding or team, with no Self. Commands aimed at Self then fail with `no_self`. | `atlas_create` |
| `atlas create self` | Add Self to memory that has none. Safe to repeat. | `atlas_create` |
| `atlas create <name> [--type personal\|team] [--bot <bot>] [--path <dir>] [--members <a,b>] [--pair <name>] [--folders <a,b>]` | Creates a workspace with its fixed files and registers it in `atlas.json`. No other folders are made unless named in `--folders`; a folder appears the first time something goes in it. Team: `--path` is the shared folder; if it already holds a team workspace, this joins it and changes nothing there. `--pair` links it with its personal (or team) counterpart, as `admin pair` does. | `atlas_create` |
| `atlas create <name> --coding [--repo <folder>]...` | A coding workspace: its `AGENTS.md` says to read code through CodeGraph and keep only decisions, conventions and gotchas in Atlas. `--repo` (repeatable, implies `--coding`) links code folders; the paths stay in `atlas.json`, never in a team's `workspace.json`. `fetch` adds a "Coding workspace" part: each repo and whether CodeGraph has indexed it | `atlas_create` |
| `atlas create <path/> [--ws <name>]` | Creates a folder (path ends in `/`) | `atlas_create` |
| `atlas create <path.md> [--template project\|area\|person\|event\|topic\|memory] [--text <content>] [--ws <name>]` | Creates a new file: from the template (or a plain front matter header), plus any text. Fails if it exists. With `person`, `event` or `topic`, a bare name goes to the level's `places` folder (default `People/`, `Events/`, `Topics/`); an event name without a date gets today's in front (`2026-12-22-board-review.md`) and the title drops it. `create`, `add` and `update` return `link_hints`: person, event and topic pages of the level named in the new text without a `[[link]]` (`name`, `page`, `path`, `link`). | `atlas_create` |
| `atlas fetch [<path>] [--ws <name>] [--sensitive]` | Reads a file. With no path: what a bot reads at session start (AGENTS.md Self then workspace, me.md, memory.md, coding workspace repos, a map of reference files, AI Toolkit counts and a short guide). `[sensitive]` lines are hidden unless `--sensitive`. | `atlas_fetch` |
| `atlas add <path> [--text <content>] [--ws <name>] [--share] [--preview]` | Appends to a file that exists. Use `create` for a new file. `--preview` writes nothing and returns each line as it would be saved, with `merged`, `similar`, `tag_hints` and `link_hints`, so the AI can confirm the suggested links and tags with the user first. | `atlas_add` |
| `atlas update <path> [--text <content>] [--ws <name>] [--share]` | Replaces the whole file. The old version is kept in `Archive/versions/`. Fetch first. In a memory file, new lines get a date and `similar` lines come back | `atlas_update` |
| `atlas update <path> --settle <old line> --with <new line> --as same\|replaced\|rejected\|both [--confirmed]` | Settles two similar memory lines (see `formats.md`). `--with` is found in any memory file of the level. `--confirmed` is needed in a team workspace, except for `both` | `atlas_update` (`settle`, `with_line`, `settle_as`, `confirmed`) |
| `atlas delete <path> [--ws <name>]` | Moves the file to `Archive/deleted/`. Fixed files (`AGENTS.md`, `memory.md`, `me.md`) cannot be deleted. | `atlas_delete` |
| `atlas search [<text>] [--ws <name>] [--past] [--sensitive] [--tag <t>] [--category <c>] [--since <date>] [--before <date>] [--limit <n>]` | Search memory, newest first, undated last. `--past` adds Archive. `--sensitive` includes `[sensitive]` lines. `--since` and `--before` leave out undated lines. Hits carry `frequency`, `since` and `strength` | `atlas_search` |
| `atlas search --tags` | Tags in use and their counts | `atlas_search` |
| `atlas search --history [--limit <n>]` | Recent updates, deletes and archives, newest first | `atlas_search` |
| `atlas search --backlinks <name>` | Everything that links to a thing | `atlas_search` |
| `atlas search --related <name> [--depth 2] [--relation <r>]` | Lines and files linked to a thing, following links | `atlas_search` |
| `atlas archive <folder> [--ws <name>]` | Moves a finished folder into `Archive/` | `atlas_archive` |
| `atlas mcp` | Runs the MCP server on stdio (not itself a tool). On connect it sends a short guide (`instructions`) with the main flows, for tools without this skill; `atlas fetch` returns the same guide under "How to use Atlas" | none |

Every write is scanned first. A secret blocks it (nothing is written). A line with a word the user marked sensitive gets `[sensitive]`.

Team guard: `create`, `add` and `update` into a team workspace check every new line for content that belongs to one person: pay, health, HR, legal, money (amounts, fees, budgets, pricing, margins), contact details, a `[sensitive]` tag, or a word in Self's `sensitive_words`. A hit blocks the write with `team_sensitive` and names the paired personal workspace. `--share` writes it anyway and tags those lines `[sensitive]`. Lines already in the file are not checked again.

## AI Toolkit (`atlas ai ...`)

Skills, rules, commands, hooks, MCP servers (`mcp`) and evals shared between AI tools. Each item lives in `<level>/AI-Toolkit/<kind>/<name>/` with one subfolder per tool convention and a `toolkit.json`. Atlas only reads and writes inside the memory folder: the AI converts an item and writes it into its own tool, after the user says yes.

| Command | What it does | MCP tool |
|---|---|---|
| `atlas ai discover [--tool <id>] [--from <project>] [--ws <name>]` | Reads, never writes. Lists this machine's skills, rules, commands, hooks, MCP servers and evals for each known tool (MCP servers with every key and token replaced by `<set in target>`), with an `id` and a status: `new`, `registered` or `changed` | `atlas_ai_discover` |
| `atlas ai register [<path or id>] --kind <kind> [--name] [--tool <id>] [--convention <id>] [--description] [--with <file>]... [--from <project>] [--text] [--update] [--share] [--ws <name>]` | Copies one item into `AI-Toolkit/<kind>/<name>/<convention>/`. Every file is checked first: Markdown and text get the full secret check, code and data only known key formats, binary files are refused. The same convention again needs `--update` (the old copy goes to `Archive/versions/`). A team workspace goes through the team guard | `atlas_ai_register` |
| `atlas ai list [--kind <kind>] [--ws <name>]` | What is in the toolkit, at Self and the workspace (the workspace copy wins) | `atlas_ai_list` |
| `atlas ai migrate [<name>] --to <id> [--from <id>] [--kind] [--ws <name>]` | Reads, never writes. Returns the item's files and both tools' conventions so the AI can convert it; with no name, every item without a `--to` version. Save the result with the returned `save_with` command | `atlas_ai_migrate` |
| `atlas ai install <name> --tool <id> [--kind] [--ws <name>]` | Reads, never writes. Returns the item's files for that tool, and where the tool keeps them. A hook's message starts with `Runs: <command>`. No version for that tool: status `missing_convention` and a pointer to `migrate` | `atlas_ai_install` |

Tool ids: `claude-code`, `codex`, `gemini-cli`, `grok`, `cursor`, `windsurf`, `copilot`, `opencode`, `generic`. Kinds: `skills`, `rules`, `commands`, `hooks`, `mcp`, `evals`, `other`.

## Upkeep and plumbing (`atlas admin ...`)

| Command | Does | MCP tool |
|---|---|---|
| `atlas admin status` | Workspaces, sizes, problems, each personal workspace's paired team (`team`), coding workspaces (`kind`, `repos`), `places` (person, event and topic folders, per workspace when it overrides them), and `upkeep`: last tidy-up on this computer (`last_dream`, `dream_due` after 7 days) and settings files that already run the Atlas hook (`hook_files`). `next` suggests a tidy-up when due, else the hook | `atlas_admin_status` |
| `atlas admin pair <personal> <team>` / `atlas admin pair <personal> --clear` | Records which team workspace goes with a personal one (`"team"` in its `atlas.json` entry). `fetch` with no path then names it, so bots know where a team note goes | `atlas_admin_pair` |
| `atlas admin repo [<folder>] --ws <name> [--remove]` | Links a code folder to a workspace and makes it a coding workspace (coding rules are appended to its `AGENTS.md` once). No folder: lists linked code. `--remove` unlinks | `atlas_admin_repo` |
| `atlas admin hook --show [--ws <name>] [--folder <dir>]` | Opt-in session-start hook for Self, a workspace or a team. Writes nothing: returns the Claude Code hook entry (`hook`), where it goes (`where`) and a `Runs:` line. With `--folder`: that folder's `.claude/settings.local.json`. A coding workspace with no folder: each linked repo. Otherwise `~/.claude/settings.json` (every session). The AI adds it only after the user says yes | `atlas_admin_hook` |
| `atlas admin hook [--ws <name>]` | The hook itself: reads the Claude Code event on stdin and prints the level's session-start context (as `fetch`). No `--ws`: the coding workspace linked to the event's folder, else nothing. Never fails a session | `atlas_admin_hook` |
| `atlas admin move-skills [--ws <name>] [--apply] [--undo]` | Moves each old `Skills/<name>/` into `AI-Toolkit/skills/<name>/generic/` with a `toolkit.json`, and `Skills` to `AI-Toolkit` in `atlas.json` `folders`. Shows the plan unless `--apply`. Self and personal workspaces; a team workspace only when named with `--ws`. A name already in the toolkit is skipped, never overwritten. `--undo` moves them back. `atlas admin status` lists levels that still have `Skills/` | `atlas_admin_move_skills` |
| `atlas admin init [--ws <name>] [--from <path>...]` | Reads, never writes. Lists which starting files of Self (`me.md`, `AGENTS.md`) or a workspace (`AGENTS.md`, `memory.md`) still hold only their template (`filled`), and returns what other AI tools already know (`sources`, secrets replaced by `<secret>`): for Self the user-level files of Claude Code, Codex, Gemini CLI, opencode and Windsurf plus `CLAUDE.md` imports; for a workspace only the files or folders in `--from`. The skill drafts from it and writes with `update` after the user confirms | `atlas_admin_init` |
| `atlas admin dream [--ws <name>] [--dry-run]` | Runs dreaming on Atlas's memory files (every note only with `"dream_scope": "all"` in `atlas.json`): lock, index, scan (reports secrets, tags sensitive lines), clean (merges safe repeats across memory, subject and year files, and conflict copies), links and tags, overflow (to `<Subject>/notes.md` and `notes-<year>.md`, one pointer per subject), remove empty folders Atlas made (folders from `atlas.json`, old Projects, Areas, Resources and Outputs folders, empty `AI-Toolkit` kind folders; `admin undo` recreates them), log. The result lists `pages` (page suggestions: `missing`, `orphans`, `stale`), `similar_pairs`, `undated` and `stale` lines for each level, report only. Atlas never schedules it. | `atlas_admin_dream` |
| `atlas admin ledger <ref>... [--record] [--by <bot>] [--ws <name>]` | Splits connector refs (`mail:<id>` ...) into `new` and `seen` (already read, with date and who). `--record` adds the new ones to `.atlas/ledger.md` of that workspace | `atlas_admin_ledger` |
| `atlas admin undo <date> [--line <old line>]` | Restores what dreaming changed on that date (YYYY-MM-DD): removed lines, merges, overflow moves and pointers. Settled lines are never touched. `--line` reverses one settle instead | `atlas_admin_undo` |
| `atlas admin index [--force]` | Refreshes the local search index | `atlas_admin_index` |
| `atlas admin scan [--dry-run]` | Reports secrets in existing files (never changes or prints them) and tags sensitive lines | `atlas_admin_scan` |

## Errors

Failures return `{"ok": false, "error": "<code>", "message": "..."}`. Over MCP the result has `isError: true`. Common codes: `file_missing`, `file_exists`, `bad_file`, `no_content`, `secret_detected`, `team_sensitive` (ask the user, keep it personal, or `--share`), `bad_pair`, `workspace_not_found`, `bad_arguments`, `unknown_tool`, `internal`. Fix the cause named in `message` and retry once.
