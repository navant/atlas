# CLI reference

Every `atlas` command and flag, with the default for each and a short example.

The CLI has seven everyday commands, an `atlas ai` group for the AI Toolkit, an `atlas admin` group for upkeep and plumbing, and `atlas mcp` to run the MCP server. Every command except `atlas mcp` is also an [MCP tool](mcp-tools.md) with the same arguments.

```text
atlas create | fetch | add | update | delete | search | archive
atlas ai     discover | register | list | migrate | install
atlas admin  status | init | pair | repo | hook | git | move-skills | ledger | dream | undo | index | scan
atlas mcp
```

## Global behavior

These rules apply to every command.

| Behavior | Details |
|---|---|
| `--json` | Prints the full result as JSON. Without it, Atlas prints only the `message` text. Works on every command except `atlas mcp`. |
| `--ws <name>` | Picks the level: `self`, a personal workspace or a team workspace. Default: `ATLAS_WORKSPACE`, else the coding workspace whose linked repo holds the current folder, else Self. |
| Content | Commands that take content (`create`, `add`, `update`, `ai register`) read `--text`. If `--text` is missing, they read stdin. |
| Paths | File paths are relative to the workspace folder. They must be Markdown (`.md`) files outside `Archive/` and `.atlas/`. |
| `next` hints | Some results end with one suggested next step: a `next` field in JSON and a last `Next: ...` line in the message. You get one after setup, a new workspace, `add`, `ai register`, `admin dream` and `admin status`. |
| Errors | A failure exits with code 1. Plain mode prints `error: <message>` to stderr. With `--json` it prints `{"ok": false, "error": "<code>", "message": "..."}`. See [Errors](errors.md). |
| Secret check | Every write is scanned first. A secret blocks the write and nothing is written. A line with one of your sensitive words gets `[sensitive]`. |
| `--version` | `atlas --version` prints the installed version (for example `0.3.0`). |

```bash title="Pipe content on stdin"
echo "- [decision] Kickoff moves to 2027-01-12. [[Acme]] (src: user, 2026-12-29)" | atlas add memory.md --ws acme
```

## Everyday commands

### create

Creates a workspace, a folder, or a file. With `--root` it runs first-time setup.

What it makes depends on the target:

| Target | Makes |
|---|---|
| none, with `--root <dir>` | First-time setup: `atlas.json`, `templates/`, Self, the local index. Safe to repeat. |
| `<name>` with `--root <dir>` | First-time setup straight into one workspace (personal, coding or team), with no Self. |
| `self` | Adds Self to memory that has none. Safe to repeat. |
| `<name>` | A new workspace with its fixed files, registered in `atlas.json`. |
| `<path>/` (ends in `/`) | A folder inside the workspace. |
| `<path>.md` (ends in `.md`) | A new file, from a template or a plain front matter header, plus any text. Fails if it exists. |

```text
atlas create [target] [--ws WS] [--text TEXT] [--template TYPE] [--root ROOT]
             [--workspace NAME]... [--type personal|team] [--bot BOT] [--path PATH]
             [--members IDS] [--pair NAME] [--folders LIST] [--coding] [--repo DIR]... [--share] [--json]
```

| Flag | Meaning | Default |
|---|---|---|
| `target` | Workspace name, `self`, a folder ending in `/`, or a file ending in `.md`. | none |
| `--ws` | Level the folder or file goes in. | see Global behavior |
| `--text` | New file: content to add after the template. | stdin |
| `--template` | New file: start from `<root>/templates/<type>.md`. One of `memory`, `project`, `area`, `person`, `event`, `topic`. | plain front matter |
| `--root` | First-time setup: the folder that holds your memory. Any synced folder works. | none |
| `--workspace` | With `--root`: a personal workspace to create too. Repeatable. | none |
| `--type` | Workspace type: `personal` or `team`. | `personal` |
| `--bot` | Workspace: the bot name that reads and writes it. Used by `admin ledger --record`. | none |
| `--path` | Workspace folder. Team workspaces live on a shared drive. If the folder already holds a team workspace, Atlas joins it and changes nothing there. | `<root>/workspaces/<name>` or `<root>/teams/<name>` |
| `--members` | Team: comma-separated member ids. | none |
| `--pair` | Workspace: the personal workspace this team one goes with, or the team one for a personal workspace. Same as `admin pair`. | none |
| `--folders` | Workspace: comma-separated folders to make now. Other folders appear the first time something goes in them. | none |
| `--coding` | Workspace: a coding workspace. Its `AGENTS.md` says to read code through CodeGraph and keep only decisions, conventions and gotchas in Atlas. | off |
| `--repo` | Workspace: a code folder this coding workspace covers. Repeatable. Implies `--coding`. | none |
| `--share` | Team workspace: write lines that look personal or confidential anyway, tagged `[sensitive]`. | off |

With `--template person`, `event` or `topic`, a bare file name goes to the level's `places` folder (`People/`, `Events/`, `Topics/` by default). An event name without a date gets today's date in front. `create`, `add` and `update` return `link_hints`: person, event and topic pages named in the new text without a `[[link]]`.

```bash title="First-time setup with one workspace"
atlas create --root ~/Memory --workspace acme
```

```bash title="A coding workspace, a team workspace, a person page"
atlas create billing-api --coding --repo ~/code/billing-api
atlas create acme-team --type team --path /Volumes/Shared/acme-team --members ana,raj --pair acme
atlas create "Ana Silva.md" --template person --ws acme
```

### fetch

Reads a file. With no path, returns what a bot reads at session start.

```text
atlas fetch [path] [--ws WS] [--sensitive] [--json]
```

| Flag | Meaning | Default |
|---|---|---|
| `path` | File in the workspace, for example `Notes/plan.md`. | session-start view |
| `--ws` | Level to read. | see Global behavior |
| `--sensitive` | Include lines tagged `[sensitive]`. | off |

With no path you get: `AGENTS.md` of Self then of the workspace, `me.md` (when the workspace reads it), `memory.md`, the skills list, a "How to use Atlas" guide, and a `=== Map ===` of described files, subjects and top tags. A coding workspace adds each linked repo and whether CodeGraph has indexed it.

```bash
atlas fetch --ws acme
atlas fetch Projects/web-relaunch/brief.md --ws acme
```

### add

Appends text to a file that already exists. Use `create` for a new file.

```text
atlas add path [--text TEXT] [--ws WS] [--share] [--preview] [--json]
```

| Flag | Meaning | Default |
|---|---|---|
| `path` | Existing file in the workspace. Required. | none |
| `--text` | Text to append. | stdin |
| `--ws` | Level. | see Global behavior |
| `--share` | Team workspace: write flagged lines anyway, tagged `[sensitive]`. | off |
| `--preview` | Write nothing. Return each line as it would be saved, with `merged`, `similar`, `tag_hints` and `link_hints`. | off |

In a memory file, a line with no date gets `(added <date>)`, a safe repeat is combined with the existing line, and close matches come back as `similar` for you to settle with `update --settle`.

```bash
atlas add memory.md --ws acme --preview --text "- [decision] Ana owns the pilot budget. (src: user, 2026-12-29)"
atlas add memory.md --ws acme --text "- [decision] Ana owns the pilot budget. [[Ana Silva]] #budget (src: user, 2026-12-29)"
```

### update

Replaces a file's whole content and keeps the old version. Also settles two similar memory lines.

```text
atlas update path [--text TEXT] [--ws WS] [--share] [--json]
atlas update path --settle OLD --with NEW --as same|replaced|rejected|both [--confirmed] [--ws WS] [--json]
```

| Flag | Meaning | Default |
|---|---|---|
| `path` | Existing file. For a settle: the file that holds the old line. Required. | none |
| `--text` | The new full content. Fetch the file first. | stdin |
| `--ws` | Level. | see Global behavior |
| `--share` | Team workspace: write flagged lines anyway, tagged `[sensitive]`. | off |
| `--settle` | The exact old line in this file. | none |
| `--with` | With `--settle`: the exact new line. It may be in any memory file of the level. | none |
| `--as` | With `--settle`: `same` (combine), `replaced` (new wins), `rejected` (old wins), `both` (keep both). | none |
| `--confirmed` | Team workspace: the user confirmed this settle. Needed for `same`, `replaced` and `rejected`. | off |

Settling needs all three of `--settle`, `--with` and `--as`. The old file is copied to `Archive/versions/` and a row is added to `Archive/history.md`. See [File format](file-format.md#repeats-and-similar-lines) for what each outcome does.

```bash
atlas fetch Projects/web-relaunch/brief.md --ws acme > brief.md
atlas update Projects/web-relaunch/brief.md --ws acme < brief.md
```

```bash title="Settle a similar pair"
atlas update memory.md --ws acme \
  --settle "- [status] Pilot starts 2027-01-05. (src: mail:M101, 2026-12-10)" \
  --with "- [status] Pilot starts 2027-01-12. (src: mail:M144, 2026-12-28)" \
  --as replaced
```

### delete

Removes a file by moving it to `Archive/deleted/`.

```text
atlas delete path [--ws WS] [--json]
```

| Flag | Meaning | Default |
|---|---|---|
| `path` | File in the workspace. Required. | none |
| `--ws` | Level. | see Global behavior |

Fixed files (`AGENTS.md`, `memory.md`, `me.md`, `CLAUDE.md` at the top of a level) cannot be deleted. Use `update` to change them.

```bash
atlas delete Notes/old-agenda.md --ws acme
```

### search

Searches memory. Also lists tags, history, backlinks and related things.

```text
atlas search [text] [--ws WS] [--past] [--sensitive] [--tag TAG] [--category TYPE]
             [--since DATE] [--before DATE] [--limit N] [--json]
atlas search --tags | --history [--limit N] | --backlinks NAME | --related NAME [--depth N] [--relation WORD]
```

| Flag | Meaning | Default |
|---|---|---|
| `text` | Words to find. Every word must match, from the start of a word. | empty |
| `--ws` | Level to search. A workspace also sees what it may read from Self. | see Global behavior |
| `--past` | Include Archive and history. | off |
| `--sensitive` | Include lines tagged `[sensitive]`. | off |
| `--tag` | Only lines with this tag. | none |
| `--category` | Only lines of this type, for example `decision`. | none |
| `--since` | Only lines dated on or after this day (`YYYY-MM-DD`). Leaves out undated lines. | none |
| `--before` | Only lines dated before this day (`YYYY-MM-DD`). Leaves out undated lines. | none |
| `--limit` | Most results to return. | `50` |
| `--tags` | List tags in use, with counts. | off |
| `--history` | Recent updates, deletes and archives, newest first. | off |
| `--backlinks` | Lines that link to NAME. | none |
| `--related` | Things connected to NAME, and the lines that connect them. | none |
| `--depth` | With `--related`: hops to walk, 1 to 5. | `2` |
| `--relation` | With `--related`: only follow links with this relation word. | none |

Pick at most one of `--tags`, `--history`, `--backlinks`, `--related`. Results come newest first, undated last. Each hit carries `frequency`, `since` and `strength`. The JSON result reports `method: sqlite`. What matches and why: [How search works](../concepts/search.md).

```bash
atlas search "pilot budget" --ws acme --category decision --since 2026-12-01
atlas search --related "Web relaunch" --ws acme --depth 1
```

### archive

Moves a finished folder into `Archive/`.

```text
atlas archive path [--ws WS] [--json]
```

| Flag | Meaning | Default |
|---|---|---|
| `path` | Folder relative to the workspace, for example `Projects/web-relaunch`. Required. | none |
| `--ws` | Level. | see Global behavior |

The folder keeps its relative path under `Archive/`. Links to files in it still resolve and show as archived.

```bash
atlas archive Projects/web-relaunch --ws acme
```

## AI Toolkit: `atlas ai`

Share skills, rules, commands, hooks, MCP servers and evals between AI tools. Items live in `<level>/AI-Toolkit/<kind>/<name>/<convention>/`. Atlas only reads and writes inside the memory folder. Your AI converts an item and writes it into its own tool, after you say yes.

| Value | Allowed |
|---|---|
| Tool ids | `claude-code`, `codex`, `gemini-cli`, `grok`, `cursor`, `windsurf`, `copilot`, `opencode`, `generic` |
| Kinds | `skills`, `rules`, `commands`, `hooks`, `mcp`, `evals`, `other` |

### ai discover

Finds this machine's skills, rules, hooks and other items that could go into the toolkit. Writes nothing.

```text
atlas ai discover [--tool ID] [--from DIR] [--ws WS] [--json]
```

| Flag | Meaning | Default |
|---|---|---|
| `--tool` | Only this tool. | all known tools |
| `--from` | A project folder to look in too. | none |
| `--ws` | Level to compare against. | see Global behavior |

Each item has an `id` and a status: `new`, `registered` or `changed`. MCP servers show every key and token as `<set in target>`.

```bash
atlas ai discover --tool claude-code
```

### ai register

Copies one item into the toolkit. Your AI asks you before calling it.

```text
atlas ai register [source] --kind KIND [--name NAME] [--tool ID] [--convention ID] [--description TEXT]
                  [--with FILE]... [--from DIR] [--update] [--text TEXT] [--share] [--ws WS] [--json]
```

| Flag | Meaning | Default |
|---|---|---|
| `source` | A file or folder, or an id from `ai discover`. Leave out with `--text`. | none |
| `--kind` | Item kind. Required. | none |
| `--name` | Item name: lowercase letters, digits and hyphens, at most 64 characters. | from the file or folder |
| `--tool` | The tool it comes from, which is also its convention. | from the discover id |
| `--convention` | The tool convention it is written in, when it differs from `--tool`. | `--tool` |
| `--description` | One line on what it does. | none |
| `--with` | An extra file that belongs to it, such as the script a hook runs. Repeatable. | none |
| `--from` | The project folder a discover id or `--with` file is in. | none |
| `--update` | Replace this convention's copy. The old one goes to `Archive/versions/`. | off |
| `--text` | Register text as the item's main file (needs `--name`). | stdin when no `source` |
| `--share` | Team workspace: write it even if the team guard flags it. | off |
| `--ws` | Level. | see Global behavior |

Every file is checked first. Markdown and text get the full secret check, code and data only known key formats. Binary files are refused. Limit: 1 MB and 50 files per item.

```bash
atlas ai register claude-code:skills:session-prep --kind skills
atlas ai register ~/.claude/skills/weekly-review --kind skills --tool claude-code --description "Weekly review steps"
```

### ai list

Shows what is in the toolkit, at Self and the workspace. The workspace copy wins.

```text
atlas ai list [--kind KIND] [--ws WS] [--json]
```

| Flag | Meaning | Default |
|---|---|---|
| `--kind` | Only this kind. | all kinds |
| `--ws` | Level. | see Global behavior |

```bash
atlas ai list --kind skills
```

### ai migrate

Hands your AI an item and both tools' conventions, so it can convert the item for another tool. Writes nothing.

```text
atlas ai migrate [name] --to ID [--from ID] [--kind KIND] [--ws WS] [--json]
```

| Flag | Meaning | Default |
|---|---|---|
| `name` | Item name. Leave out for every item without a `--to` version. | all such items |
| `--to` | The tool to convert to. Required. | none |
| `--from` | The version to convert from. | the one it was registered in |
| `--kind` | Item kind, when the name is in more than one kind. | none |
| `--ws` | Level. | see Global behavior |

Save the converted version with the `save_with` command in the result.

```bash
atlas ai migrate session-prep --to codex
```

### ai install

Hands your AI one item for its own tool, and where that tool keeps it. Writes nothing.

```text
atlas ai install name --tool ID [--kind KIND] [--ws WS] [--json]
```

| Flag | Meaning | Default |
|---|---|---|
| `name` | Item name. Required. | none |
| `--tool` | The tool to install into. Required. | none |
| `--kind` | Item kind, when the name is in more than one kind. | none |
| `--ws` | Level. | see Global behavior |

A hook's message starts with `Runs: <command>`. If there is no version for that tool, the status is `missing_convention` and the result points to `ai migrate`.

```bash
atlas ai install session-prep --tool cursor
```

## Upkeep and plumbing: `atlas admin`

### admin status

Shows workspaces, sizes and problems.

```text
atlas admin status [--json]
```

No flags besides `--json`. The result lists each workspace with its type, paired team, coding repos and `places`, plus `upkeep`: the last tidy-up on this computer (`last_dream`), `dream_due` (after 7 days) and settings files that already run the Atlas hook (`hook_files`). It also lists levels that still have an old `Skills/` folder.

```bash
atlas admin status --json
```

### admin init

Reads what other AI tools already know, so your AI can draft a new level's files. Writes nothing.

```text
atlas admin init [--from PATH...] [--ws WS] [--json]
```

| Flag | Meaning | Default |
|---|---|---|
| `--from` | Files or folders to read instead, such as a project folder or an export. Takes one or more paths. | the AI tools' user-level files (Self only) |
| `--ws` | Level to draft for. | see Global behavior |

The result says which starting files still hold only their template (`filled`) and returns `sources` with secrets replaced by `<secret>`. For Self it reads the user-level files of Claude Code, Codex, Gemini CLI, opencode and Windsurf. For a workspace it reads only `--from`.

```bash
atlas admin init
atlas admin init --ws acme --from ~/code/acme-portal
```

### admin pair

Records which team workspace goes with a personal one.

```text
atlas admin pair personal [team] [--clear] [--json]
```

| Flag | Meaning | Default |
|---|---|---|
| `personal` | Personal workspace name. Required. | none |
| `team` | Team workspace name. | none |
| `--clear` | Remove the pairing. | off |

`fetch` with no path then names the team, so bots know where a team note goes. The team guard also names the paired personal workspace when it blocks a write.

```bash
atlas admin pair acme acme-team
atlas admin pair acme --clear
```

### admin repo

Links a code folder to a workspace, which makes it a coding workspace.

```text
atlas admin repo [path] --ws WS [--remove] [--json]
```

| Flag | Meaning | Default |
|---|---|---|
| `path` | Code folder, for example a git repo. Leave out to list linked folders. | list |
| `--remove` | Unlink the folder. | off |
| `--ws` | Workspace. Required in practice: the command fails without it. | none |

Coding rules are appended to the workspace's `AGENTS.md` once. Repo paths stay in `atlas.json`, never in a team's `workspace.json`.

```bash
atlas admin repo ~/code/billing-api --ws billing-api
atlas admin repo --ws billing-api
```

### admin hook

The opt-in Claude Code session-start hook. Atlas never installs it for you.

```text
atlas admin hook --show [--folder DIR] [--ws WS] [--json]
atlas admin hook [--ws WS]
```

| Flag | Meaning | Default |
|---|---|---|
| `--show` | Return the hook entry (`hook`), where it goes (`where`) and a `Runs:` line. Writes nothing. | off |
| `--folder` | With `--show`: only sessions opened in this folder, through its `.claude/settings.local.json`. | a coding workspace's linked repos, else `~/.claude/settings.json` |
| `--ws` | Level the hook loads. | see below |

Without `--show`, the command is the hook itself. It reads the Claude Code or Codex event on stdin (a Codex `apply_patch` can name several files) and prints the level's session-start context, the same as `fetch` with no path. With no `--ws` it uses the coding workspace linked to the event's folder, and prints nothing if none applies. It never fails a session.

```bash
atlas admin hook --show --ws billing-api
```

### admin capture

The opt-in capture hook for Claude Code and Codex: saves each file they write into the right level. Atlas never installs it for you. See [Save what Claude writes](../guides/capture.md).

```text
atlas admin capture --show [--tool claude|codex] [--folder DIR] [--ws WS] [--json]
atlas admin capture --off [--tool claude|codex] [--folder DIR] [--ws WS] [--json]
atlas admin capture [--ws WS]
```

| Flag | Meaning | Default |
|---|---|---|
| `--show` | Return the `PostToolUse` entry (`hook`, async), where it goes (`where`) and a `Runs:` line. Writes nothing. | off |
| `--off` | Say which entry to remove to stop capture. Edits nothing. | off |
| `--tool` | With `--show` or `--off`: `claude` or `codex`. | `claude` |
| `--folder` | With `--show` or `--off`: only sessions opened in this folder, through its `.claude/settings.local.json`. | a coding workspace's linked repos (with `--ws`), else `~/.claude/settings.json` |
| `--ws` | Send every capture from this entry to one workspace. | chosen per file |

Without `--show` or `--off`, the command is the hook itself. It reads the Claude Code event on stdin, picks the level (`--ws`, `capture_folders` holding the file, `ATLAS_WORKSPACE`, a coding workspace for the file then the session folder, `capture_folders` holding the session folder, Self) and saves the file: a copy in `Incoming/claude/` for `capture.copy_extensions`, else a line in `Incoming/claude-writes.md`. A team workspace match goes to its paired personal workspace, else Self. It prints nothing and never fails; errors go to `<root>/.atlas/capture-errors.log`. `ATLAS_CAPTURE_DEBUG=1` prints a short `systemMessage`.

```bash
atlas admin capture --show
atlas admin capture --show --tool codex
atlas admin capture --show --ws acme --folder ~/clients/acme
atlas admin capture --off
```

### admin capture-folder

Maps a folder to a workspace, so files Claude writes there are captured into it.

```text
atlas admin capture-folder [path] --ws WS [--remove] [--json]
```

| Flag | Meaning | Default |
|---|---|---|
| `path` | Folder, for example a client folder. Leave out to list the workspace's capture folders. | list |
| `--remove` | Stop capturing that folder into the workspace. | off |
| `--ws` | Workspace. Required. | none |

The folder must exist and must not hold or sit inside the memory folder (`bad_path`). Folders are stored as absolute paths in the workspace's `capture_folders` in `atlas.json`.

```bash
atlas admin capture-folder ~/clients/acme --ws acme
atlas admin capture-folder --ws acme
```

### admin git

Optional git history of your memory, on this computer only. Without a flag it shows what it would do and changes nothing.

```text
atlas admin git [--apply | --off] [--ws TEAM] [--json]
atlas admin git --log [path] [--diff] [--sensitive] [--limit N] [--ws WS] [--json]
```

| Flag | Meaning | Default |
|---|---|---|
| `--apply` | Turn it on and record the current files. | off |
| `--off` | Turn it off. What was recorded stays. | off |
| `--log` | Show recorded changes, newest first. | off |
| `path` | With `--log`: only this file or folder, relative to the workspace. | everything the level may see |
| `--diff` | With `--log`: also the lines that changed. | off |
| `--sensitive` | With `--diff`: include `[sensitive]` lines. | off |
| `--limit` | With `--log`: most changes to show. | `20` |
| `--ws` | With `--log`: the level. With `--apply` or `--off`: a team workspace in its own shared folder. | see Global behavior |

Once it is on, each write makes one commit. If the commit fails, the write still succeeds and the result has a `warning`. See [See what changed](../guides/history.md).

```bash
atlas admin git --apply
atlas admin git --log memory.md --ws acme --diff
```

### admin move-skills

Moves old `Skills/` folders into the AI Toolkit.

```text
atlas admin move-skills [--apply] [--undo] [--ws WS] [--json]
```

| Flag | Meaning | Default |
|---|---|---|
| `--apply` | Move now. | off (shows the plan) |
| `--undo` | Move the folders back. | off |
| `--ws` | Level. A team workspace moves only when named here. | Self and personal workspaces |

Each `Skills/<name>/` becomes `AI-Toolkit/skills/<name>/generic/` with a `toolkit.json`. A name already in the toolkit is skipped, never overwritten. The emptied `Skills/` folder is then removed, even when Windows marks it read-only; one Atlas cannot remove is reported, not hidden.

```bash
atlas admin move-skills
atlas admin move-skills --apply
```

### admin ledger

Checks which connector items were already read, so bots sharing a workspace never read one twice.

```text
atlas admin ledger REF... [--record] [--by BOT] [--ws WS] [--json]
```

| Flag | Meaning | Default |
|---|---|---|
| `REF` | One or more connector refs, for example `mail:M144` or `chat:C042/1735400000.1`. Required. | none |
| `--record` | Add the new refs to `.atlas/ledger.md` of the workspace. | off |
| `--by` | Who read them. | the workspace's `bot` |
| `--ws` | Workspace. | see Global behavior |

The result splits the refs into `new` and `seen` (with the date and who).

```bash
atlas admin ledger mail:M144 mail:M145 --ws acme
atlas admin ledger mail:M145 --ws acme --record --by acme-bot
```

### admin dream

Runs upkeep (dreaming): lock, index, scan, clean, links and tags, overflow, review lists, log.

```text
atlas admin dream [--dry-run] [--ws WS] [--json]
```

| Flag | Meaning | Default |
|---|---|---|
| `--dry-run` | Report what would change, change nothing. | off |
| `--ws` | Only this level. | every level |

By default dreaming changes only the memory files listed in `limits` and the subject files overflow made. Set `"dream_scope": "all"` in [`atlas.json`](configuration.md#atlasjson) to open every note. The result has, per level, `counts` and a `review` with `similar_pairs`, `undated`, `stale` and `pages` (`missing`, `orphans`, `stale`). Review lists are report only. A level locked by another run (less than 3 hours old) is skipped. Atlas never schedules dreaming: run it yourself or schedule it.

```bash
atlas admin dream --dry-run
atlas admin dream
```

### admin undo

Restores what dreaming changed on a date.

```text
atlas admin undo DATE [--line LINE] [--ws WS] [--json]
```

| Flag | Meaning | Default |
|---|---|---|
| `DATE` | `YYYY-MM-DD`. Required. | none |
| `--line` | Undo one settle instead: the exact line that was removed. | none |
| `--ws` | Level. | every level |

It puts back removed lines, merges, overflow moves and pointers. Settled lines are never touched unless you pass `--line`. Moved lines return at the end of the file.

```bash
atlas admin undo 2026-12-29
atlas admin undo 2026-12-29 --line "- [status] Pilot starts 2027-01-05. (src: mail:M101, 2026-12-10)"
```

### admin index

Rebuilds or refreshes the local search index (`atlas.db`).

```text
atlas admin index [--force] [--json]
```

| Flag | Meaning | Default |
|---|---|---|
| `--force` | Reindex every file, not only changed ones. | off |

Safe at any time. Deleting `atlas.db` and running this changes nothing but speed.

```bash
atlas admin index --force
```

### admin scan

Reports secrets in existing files and tags sensitive lines.

```text
atlas admin scan [--dry-run] [--ws WS] [--json]
```

| Flag | Meaning | Default |
|---|---|---|
| `--dry-run` | Report only, change nothing. | off |
| `--ws` | Only this level. | every level |

Secrets are reported by file, line and kind. Atlas never prints or changes the secret itself. Move it to your password manager and edit the line.

```bash
atlas admin scan --dry-run
```

## atlas mcp

Runs the MCP server on stdio.

```text
atlas mcp
```

No flags. It is not itself an MCP tool. See [MCP tools](mcp-tools.md) for the tool list and client setup.
