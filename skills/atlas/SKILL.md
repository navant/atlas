---
name: atlas
description: >
  Context engine. Shared long-term memory for all AI tools, kept as plain Markdown files
  with a local search index. Read and write memory files, search them, keep them tidy.
  Trigger on: "set up my context", "set up atlas", "new workspace",
  "remember that", "record decision", "what do we know about", "search atlas",
  "what is related to", "atlas status", "undo last cleanup", "atlas remember",
  "atlas find", "atlas search", "tell the team", "share with the team",
  "register my skills", "AI toolkit", "install from my toolkit", "import my memory",
  "port to another tool", "move my setup to a new tool", "save this", or any
  request that starts with "atlas" ("atlas read", "atlas clean up", "atlas pair").
allowed-tools: Bash(atlas *), Bash(python3 *), Bash(python *), Bash(py *), Bash(obsidian *), Read
---

# Atlas

Atlas is one shared memory for every AI tool the user works with. Memory is plain Markdown files in folders the user chose. You work on whole files: read a file, write a file. A local search index (`atlas.db`) makes search fast. Add `--json` to any `atlas` call for short structured output. If the `atlas` command is not installed, run the same thing as `python3 <this skill's folder>/scripts/atlas.py <args>` (on Windows `python` or `py` if `python3` is missing; Python 3.10 or newer); everything below works the same. The same operations exist as MCP tools (`atlas_fetch`, `atlas_create`, `atlas_add`, `atlas_update`, `atlas_delete`, `atlas_search`, `atlas_archive`).

Full command list: `references/commands.md`. Line, tag, link and source formats: `references/formats.md`. Read the format file before you write anything.

## Which tool

Pick once per session, then stay with it.

1. Run `obsidian version` and `obsidian vaults`. If both work and the Atlas root (or the workspace folder) is one of the vaults, Obsidian is available: the app is running and keeps links, properties and the open notes in sync. Otherwise (not installed, not running, or not a vault) use `atlas` for everything, and do not ask the user to install Obsidian.
2. With Obsidian available, use it only for these, always with `vault=<name>` and an exact `path=` (paths are relative to the vault):

| Job | Obsidian CLI | Same job in atlas |
|---|---|---|
| Read a file | `obsidian read path=<p>` | `atlas fetch <p>` |
| New file | `obsidian create path=<p> content="..."` (never `overwrite`) | `atlas create <p>.md` |
| Append | `obsidian append path=<p> content="..."` (`heading=<h>` to target a section) | `atlas add <p>` |
| Search text | `obsidian search query="..." format=json` | `atlas search "..."` |
| Links | `obsidian backlinks path=<p>`, `obsidian links path=<p>`, `obsidian tags`, `obsidian unresolved` | `atlas search --backlinks/--tags` |

3. Always use `atlas` for these, even with Obsidian available, because Obsidian does them differently:
   - Replace a file: `atlas update` keeps the old version in `Archive/versions/`. Obsidian `create ... overwrite` keeps nothing.
   - Delete: `atlas delete` moves the file to `Archive/deleted/` and logs it. Obsidian `delete` sends it to its trash.
   - Session start (`atlas fetch`), `search --past`, `search --related`, `create` for workspaces and folders, `archive`, `admin dream`, `admin undo`.
4. Obsidian does not check for secrets. After any Obsidian write, run `atlas admin scan` and fix what it reports. The same line, tag and source formats apply either way (`references/formats.md`).
5. In Obsidian, `\n` in `content=` is a newline. Quote values with spaces: `content="- [decision] Chose B (src: mail:M1, 2026-12-23)"`.
6. MCP clients other than this skill only see the `atlas_*` tools, so they always use Atlas.

## First run

Run this before anything else in a new conversation:

1. Run `atlas admin status --json`.
2. Not set up (error or no root): in one message, ask for one folder (any synced folder works) and which space to start with, unless the request already says: memory about you (Self), a workspace for a client or project, a coding workspace for a repo, or a team in a shared folder. Then run one command:
   - Self: `atlas create --root <dir> --json`.
   - Workspace: `atlas create <name> --root <dir> --json`. Coding: add `--coding --repo <repo>`. Team: add `--type team --path <shared folder>`. These make no Self; `atlas create self` adds it later.
   - More than one: run the first, then `atlas create` for each other one (`atlas create self` for Self). Do not ask about bots or anything else yet.
   - The result says `existing: true` (the folder already holds Atlas memory, for example from another computer): use it as it is. Tell the user you found their memory and name its workspaces. Skip step 3: do not fill Self, do not redraft any file. Offer routines for this computer, then carry on.
3. New memory (`existing: false`): run "Fill a new level" (below) for each space just made, Self or workspace, show the menu below once, in one short block, then offer routines (below). Then carry on with what the user originally asked.
4. Folder missing (status reports the root is gone): ask for the new location, then run `atlas create --root <new dir>`.
5. Ready: carry on.

Fill a new level. Run it right after `atlas create --root` (Self) and after `atlas create <name>` (a workspace). Never leave the starting files as bare templates.

1. Self: run `atlas admin init --json`. It reads what Claude Code, Codex, Gemini CLI, opencode and Windsurf already hold about the user (including files a `CLAUDE.md` imports). Workspace: first ask one question, "What is this workspace for, and is there a folder (a repo, a client folder) with notes for it?", then run `atlas admin init --ws <name> --json`, adding `--from <folder>` if they gave one. The command writes nothing and replaces secrets with `<secret>`.
2. For each entry in `files` whose `filled` is false, draft its new content from `sources`:
   - Self `me.md`: who the user is and how they work, as `- [fact] ...` and `- [preference] ...` lines, under 80 lines.
   - Self `AGENTS.md`: keep the default rules, add the standing rules the user gave other tools (`- Always ...`, `- Never ...`).
   - Workspace `AGENTS.md`: what it is for, who it serves, its own rules.
   - Workspace `memory.md`: only facts and decisions already settled, with `(src: ...)`. Leave it as is if there are none.
   Use only what the sources say. Skip tool setup, file paths, install steps and coding rules for one repo. Never copy a `<secret>` line. Keep each file's front matter.
3. Show all drafts in one block and ask: "Save these? Say yes, or tell me what to change." If `sources` is empty, ask instead, in one message, the few questions that fill the gaps (Self: role and organisation, main focus, how they like answers; workspace: purpose, people, rules), then draft from the answers and confirm the same way.
4. Yes: `atlas update <file> --text "<whole new content>"` (add `--ws <name>` for a workspace). Changes: revise the draft and ask again. "Skip": leave the files as they are.
5. Then offer the hook for this level once (see "Hook" below), with `--folder` for a coding workspace's repo or a client folder.

Menu ("what Atlas can do"). Show it once after setup, and whenever the user says "atlas", "atlas help" or "what can atlas do":

- Remember and find: "remember that ...", "what do we know about ...", "what is related to ...", "save this"
- Workspaces and teams: "new workspace <name>", "fill <workspace> from <folder>", "tell the team ..."
- AI Toolkit: "port my setup to <tool>", "register my skills", "install <item>", "migrate <item> to <tool>", "import my memory"
- Coding: "new coding workspace for <repo>", "atlas link <folder> to <workspace>", "atlas repos"
- Load at session start (Claude Code): "add the Atlas hook", "add the Atlas hook for <workspace>"
- Upkeep: "atlas status", "clean up", "undo last cleanup", "set up routines"

Routines. Offer them once at the end of setup, and when the user says "set up routines": "Want me to schedule these? Search index hourly (`atlas admin index`), tidy-up nightly (`atlas admin dream`), secret check weekly (`atlas admin scan`)." Schedule only the ones the user picks, with the OS scheduler (cron or launchd on macOS and Linux, Task Scheduler on Windows) and the full path to `atlas` (`command -v atlas`). Show the exact entries before adding them. Before scheduling dream, run `atlas admin dream --dry-run` and summarise it. Atlas never schedules itself; if you cannot schedule on this machine, give the user the entries to add.

Hook. Offer it once at the end of setup, after "Fill a new level", and when the user asks: "Want Atlas loaded on its own when a session starts? I can add a hook for <level>, for every session or only in <folder>." Run `atlas admin hook --show --ws <level> [--folder <dir>] --json`, show the `Runs:` line and the file in `where`, and merge `hook` into that file only after a yes, next to the hooks already there. If the result has a `warning` (atlas not on PATH), tell the user first and offer to install the atlas command before adding the hook. Never add a hook unasked, and never one for a level the user did not name.

Nudge. These keep Atlas working, so do not skip them. After the session-start fetch, read `upkeep` from `atlas admin status --json`: if `dream_due` is true, suggest a tidy-up and routines in one line; else if `hook_files` is empty, suggest the hook in one line. At most one nudge per session. If the user says no or "stop asking", record it once in Self `memory.md` (`- [preference] No Atlas hook, do not suggest it. (src: <tool>, <date>)`) and never suggest that one again.

## Session start

1. Run `atlas fetch --ws <name> --json` with no path. Use the workspace name the user or the tool configuration gives you. With no name, Atlas uses `ATLAS_WORKSPACE`, else the coding workspace linked to the current folder, else Self. If a hook already loaded it, skip this step. A "Coding workspace" part means: code questions through CodeGraph first, and memory lines only for decisions, conventions and gotchas.
2. Follow the `AGENTS.md` text it returns. Self rules apply everywhere. The workspace rules win if they conflict.
3. Use `me.md` and `memory.md` from the same result as background. Open other files only when a question needs them.
4. Give the one nudge (see "Nudge" in First run) if one is due.

## Flows

Where a line goes. "Remember ...", "atlas remember ..." and "note ..." all mean the same. Run `atlas admin status --json` once per session to know the workspaces, then pick the file by what the line is and where it is aimed:

| The line is | It goes to |
|---|---|
| About the user: a preference, how they work | Self `me.md` as `[preference]` |
| A rule for every bot ("always", "never") | Self `AGENTS.md` |
| About a client or project that has a workspace | That **personal** workspace's `memory.md` (or its `AGENTS.md` for a rule) |
| Anything else that meets the bar | Self `memory.md` |
| Asked for the team: "tell the team", "share with the team", "in acme-team", "team note" | The personal workspace's paired team: the `team` field in `atlas admin status --json` (or in `fetch`). No pair: ask which team workspace, then offer `atlas admin pair <personal> <team>` |

Team writes only when the user says team, never by default. Atlas itself blocks a team write that holds pay, health, HR, legal, money (amounts, fees, budgets, pricing), contact details, a `[sensitive]` tag or Self's sensitive words: the error is `team_sensitive`. Also hold back a personal view of a named person, which Atlas cannot detect. On either, write the line to the paired personal workspace instead and say so in one line ("Kept this in acme, it names a fee. Say 'share it anyway' to send it to the team."). Only an explicit "share it anyway" for that one line lets you retry with `--share`. Never copy a line from Self or a personal workspace into a team workspace on your own. Tell the user where each line went ("Saved to acme/memory.md").

Paths are relative to the workspace. Add `--ws <name>` when the work belongs to one workspace. Pass file content with `--text "..."`, or pipe it on stdin for anything long.

| The user says | You run |
|---|---|
| "Set up my context" | `atlas admin status --json`, then `atlas create --root <dir>` |
| "New workspace alpha" | `atlas create alpha --bot bot-alpha` (personal, private to the user), then "Fill a new level" (First run). No folders are made up front; add `--folders "Projects,Outputs"` only if the user asks for them |
| "Fill in my profile" or "fill workspace alpha" | "Fill a new level" (First run) for Self, or with `--ws alpha` |
| "New coding workspace for <repo>" | `atlas create web --coding --repo <repo folder>` (personal or `--type team`). Its `AGENTS.md` says: code through CodeGraph, Atlas for decisions and conventions. Existing workspace: `atlas admin repo <folder> --ws web`. In linked code it is the default workspace |
| "Add Self" / "fill in my profile" with no Self (error `no_self`) | `atlas create self`, then "Fill a new level" for Self. Any other `no_self` error: ask which workspace, then retry with `--ws <name>` |
| "Add the Atlas rules to my tools" | Show these four lines, then add them to each tool's global instructions file (`~/.claude/CLAUDE.md`, `~/.codex/AGENTS.md`, `~/.gemini/GEMINI.md`, Cursor rules) only after a yes, next to what is there: at session start run `atlas fetch`; search Atlas before answering about past work; save decisions with `atlas add`; never save passwords or keys |
| "Load <level> at session start" / "add the Atlas hook" | Opt in only. `atlas admin hook --show --ws <self, workspace or team> [--folder <dir>]`, show the `Runs:` line and where it goes, and merge it into that settings file only after a yes, next to the hooks there. Never add a hook unasked. "Remove the Atlas hook": find the entry running `admin hook` in that file, show it, delete only it after a yes |
| "New team workspace" or "join the team workspace" | `atlas create team-one --type team --path <shared folder> --members <ids> --pair <personal>` (`--pair` when it goes with a personal workspace). Run the same command on each member's machine: the first creates it, the others join it. |
| "New folder for X" | `atlas create Projects/x/ --ws alpha` (trailing `/`) |
| "Remember that we chose option B" | `atlas add memory.md --text "- [decision] Chose option B. #topic [[Thing]] (src: user, <date>)" --ws alpha`, then settle any `similar` lines (Rules) |
| "What do we know about pricing" | `atlas search "pricing" --ws alpha --json`, then add `--past` if nothing fits. `--since <date>` and `--before <date>` limit by date |
| A reference file (standards, policy, ownership) | Create it, then `atlas update` it with `description:` in the front matter: what it is and when to read it. The `=== Map ===` at session start lists it |
| "Read the plan" | `atlas fetch Notes/plan.md --ws alpha` |
| "Start a project page for X" | `atlas create Projects/x.md --template project --ws alpha` (types: project, area, person, event, topic, memory; `--text` adds lines). `add` only appends to a file that exists. |
| "Make a page for Ana Lee" / "write up the Acme offsite" (only when the user asks) | `atlas create "Ana Lee.md" --template person` or `atlas create 2026-12-20-acme-offsite.md --template event`. A bare name goes to the folder in `places` (`atlas admin status`; defaults `People/`, `Events/`). Put other spellings in `aliases`. An event page is history, written after it happened: what happened, decisions, follow-ups, people. The calendar stays the truth for the schedule. Then, for each person with a page who owns a decision or follow-up there, `atlas add` that one line to their page linked to the event (`- [next] Sends pricing by Friday. [[Acme offsite]]`). Attendance alone needs no line: the event's `[[link]]` already shows in their backlinks |
| "Change the plan" | `atlas fetch` the file, edit it, then `atlas update <path> --text "<whole new content>"`. The old version is kept. |
| "Add this to the plan" | `atlas add <path> --text "<lines to append>"` (never rewrite a file just to add a line) |
| "Remove that page" | `atlas delete <path> --ws alpha` (it moves to `Archive/deleted/`) |
| "What is related to Initiative one" | `atlas search --related "Initiative one" --depth 1 --json`, or `atlas search --backlinks "Initiative one" --json` |
| "What did we change lately" | `atlas search --history --ws alpha` |
| "Archive a finished initiative" | `atlas archive <folder> --ws alpha` |
| "Atlas status" | `atlas admin status --json`, then report workspaces, sizes, problems |
| "Undo last cleanup" | `atlas admin undo <date>` (the date of the dreaming run to reverse) |
| "Save this" (a report, plan, deck or other output) | Where: the `folders` list in `atlas.json` (from `atlas admin status --json`) is the guide. Outputs go in the folder named like Outputs (`Outputs/`, `04 Outputs`), project notes in the one named like Projects; with no match, use `Outputs/`. Ask only if the project is unclear. Text or Markdown: `atlas create <folder>/<name>.md --text "<content>"`, ending with `(src: <tool>, <date>)`. A file or link (PDF, slides, image, a web app's artifact): one pointer line, `atlas add <project note> --text "- [output] <what it is> for [[Project]]: <link or path> (src: <tool>, <date>)"`. Never copy a binary file into Atlas. Ask which project if it is not clear. |

Short form. "atlas <word> ..." always means this skill. Each word maps to one tool (CLI command, or the MCP tool in brackets):

| Say | Tool |
|---|---|
| "atlas remember ..." / "atlas note ..." | `atlas add` (`atlas_add`), file and workspace picked by the routing table above |
| "atlas tell the team ..." | `atlas add --ws <paired team>` (`atlas_add`), guard applies |
| "atlas read <file>" / "atlas open <file>" / "atlas start" | `atlas fetch` (`atlas_fetch`); no file: session start |
| "atlas new workspace / folder / page ..." | `atlas create` (`atlas_create`) |
| "atlas add to <file> ..." | `atlas add <file>` (`atlas_add`) |
| "atlas change <file> ..." | `atlas fetch`, then `atlas update` (`atlas_update`) |
| "atlas delete <file>" | `atlas delete` (`atlas_delete`) |
| "atlas find ..." / "atlas search ..." | `atlas search` (`atlas_search`) |
| "atlas related <thing>" / "atlas links to <thing>" | `atlas search --related` or `--backlinks` (`atlas_search`) |
| "atlas tags" / "atlas history" | `atlas search --tags` or `--history` (`atlas_search`) |
| "atlas archive <folder>" | `atlas archive` (`atlas_archive`) |
| "atlas status" | `atlas admin status` (`atlas_admin_status`) |
| "atlas" / "atlas help" / "what can atlas do" | Show the menu from "First run" |
| "atlas set up routines" | Offer routines (see "First run"); schedule only after a yes |
| "atlas fill <profile or workspace>" | `atlas admin init` (`atlas_admin_init`), then "Fill a new level" |
| "atlas link <folder> to <workspace>" / "atlas repos" | `atlas admin repo` (`atlas_admin_repo`); `--remove` to unlink |
| "atlas hook for <level>" | `atlas admin hook --show` (`atlas_admin_hook`), then add it after a yes |
| "atlas pair <personal> with <team>" | `atlas admin pair` (`atlas_admin_pair`) |
| "atlas check <refs>" (already read?) | `atlas admin ledger` (`atlas_admin_ledger`) |
| "atlas clean up" / "atlas dream" | `atlas admin dream` (`atlas_admin_dream`); `--dry-run` if they say "preview" |
| "atlas undo <date>" | `atlas admin undo` (`atlas_admin_undo`) |
| "atlas reindex" | `atlas admin index` (`atlas_admin_index`); `--force` if search looks wrong |
| "atlas scan" | `atlas admin scan` (`atlas_admin_scan`) |
| "atlas register my skills" / "share my setup" | `atlas ai discover` (`atlas_ai_discover`), then `atlas ai register` (`atlas_ai_register`) for each item the user says yes to |
| "atlas what's in my AI toolkit" | `atlas ai list` (`atlas_ai_list`) |
| "atlas migrate <item> to <tool>" | `atlas ai migrate` (`atlas_ai_migrate`), then register the converted version |
| "atlas install <item>" | `atlas ai install` (`atlas_ai_install`), then write it into your own tool after a yes |
| "atlas port to <tool>" / "move my setup to <tool>" | No new command: follow "Port" in the AI Toolkit section |
| "atlas save this" | "Save this" in the table above |
| "atlas import my memory" | No new command: follow "Import memory" in the AI Toolkit section, using `atlas search` (`atlas_search`) and `atlas add` (`atlas_add`) |
| "atlas move my skills" (status says Skills/ is left) | `atlas admin move-skills` (`atlas_admin_move_skills`): show the plan, then `--apply` after a yes |

`update` replaces the whole file. Always fetch first and send the full new content, or you will drop what was there.

Search answers are short: file, line, text, source, date. Read those lines, not whole files. If a hit looks stale, apply the connector-first rule below.

Follow-ups. After every Atlas action, offer one next step: the result's `next` field if it has one, otherwise one step that fits what just happened. One suggestion, never a list.

If a command fails, read the `error` and `message` fields, fix the cause (for example a wrong path or workspace), and retry once. Do not work around an error by writing files another way.

## AI Toolkit

`AI-Toolkit/` holds skills, rules, commands (slash commands, saved prompts), hooks, MCP servers and evals that every AI tool can share. Each item keeps one subfolder per tool convention (`claude-code/`, `codex/`, ...). Your own tool's id: `claude-code`, `codex`, `gemini-cli`, `grok`, `cursor`, `windsurf`, `copilot` or `opencode`.

1. **Register.** Call `atlas ai discover --tool <your id>`. Show the user each candidate (id, kind, status). Register only the ones they say yes to: `atlas ai register <id> --kind <kind>`. For a hook, show the command it runs before asking, and offer `--with <script>` for a script it calls. For an MCP server, say that its keys and tokens are not copied: they become `<set in target>`.
2. **Install.** Call `atlas ai install <name> --tool <your id>`. If the status is `missing_convention`, offer to migrate first. Show every file and where it will go (from `where` and `convention_text`), and write it into your own tool only after a yes. If the file is already there (for example `CLAUDE.md`), add to it, never replace it. For a hook, show the `Runs: ...` line first. For an MCP server, merge it into the tool's server list next to the others, and ask the user to fill in each `<set in target>` value themselves.
3. **Migrate.** Call `atlas ai migrate <name> --to <tool>`. Convert the files using `from_convention` and `to_convention`, show the user the result, and on a yes write it to a temporary folder and save it with the returned `save_with` command.
4. **Import memory.** When the user says "atlas import my memory": list everything your own tool remembers about the user (for a web app Atlas cannot reach, ask the user to paste that list). Run `atlas search` for each line and drop what Atlas already knows. Ask about anything that looks stale or conflicts with what Atlas has. Show the rest with where each line would go (`me.md`, `memory.md`, a project note), and `atlas add` each one after a yes, tagged `(src: <tool>-memory, <date>)`. Personal lines go to Self, never to a team workspace.
5. **Port.** When the user says "port my setup to <tool>" or "move from <tool> to <tool>": in the source tool, run `atlas ai discover --tool <source>` and show what was found as one list grouped by kind (memory, rules, skills, commands, hooks, MCP servers), each marked with what happens: moves as is, gets converted, or cannot move (for example hooks to a tool without hooks, which can become a written rule instead). Let the user pick (all, or by name). Register what they picked, `atlas ai migrate` each one to the target, and run "Import memory". Then tell them the last step happens in the target tool: say "atlas install <item>" there (memory needs no step, the target reads it at session start). Always end with this note: "Not moved: chat history, logins and keys, model and plan settings, and project files in web apps. Keys in MCP servers must be filled in again." For a web app Atlas cannot reach (ChatGPT, Claude.ai, the Grok app), give the user the converted text to paste.
6. **Never** register, migrate or install without the user's yes in this conversation, and never put a key or token in a toolkit file.

## Session end

Ask yourself one question: "Did this session produce a decision, a correction, or a preference that meets the bar?" If yes, append it to the right file. If no, write nothing.

| What happened | Where it goes | Line to append |
|---|---|---|
| A decision was made | `memory.md` | `- [decision] ... (src: <ref or session>, <date>)` |
| The user corrected you, or was frustrated by the same mistake twice | `AGENTS.md` of that level | `- Never <thing>. (learned <date>)` or `- Always <thing>. (learned <date>)` |
| The user stated how they like things done | `me.md` in Self | `- [preference] ...` |
| A method failed and was fixed | That skill's `SKILL.md`, under `## Gotchas` | `- <what goes wrong> -> <what to do>` |
| Anything else | Not stored | nothing |

Use `atlas add <file> --text "<line>"`. Store the lesson, never the emotion. A rule that replaces an older one means fetching the file and using `atlas update`, so the old version is kept.

## Reading connectors (ingestion)

Several bots can share one workspace. The ledger stops them reading the same email twice. Any skill that pulls from a connector (an ingest skill, a daily brief) does this:

1. Fetch the items from the connector as usual (ids only if the connector allows).
2. `atlas admin ledger <ref> <ref> ... --ws <name> --json`. Process only the refs in `new`. Skip `seen`: another bot already read them, and its key points are in memory.
3. Write the key points that meet the bar, each with `(src: <ref>, <date>)`. A brief goes to its own file (for example `Daily/<date>.md`, created with `atlas create`).
4. `atlas admin ledger <refs you read> --record --by <bot name> --ws <name>`. Record items you read even when nothing met the bar, so no one reads them again.

Before building a brief, check whether today's brief file already exists. If it does, read it instead.

The skill that reads the connector decides **when** to write (after its own run). This skill decides **what** qualifies (the bar below), **where** it goes and **the format**. Atlas never writes on its own, and no hook writes for you.

## Rules

- **The memory bar.** Write only if a decision was made, or a fact will matter in a month and is not quick to find in a connector, or the user says "remember this". Otherwise write nothing. No daily notes, no page per thing.
- **Connector first.** Memory supplements mail, chat, meetings, files, tickets and calendar. Before you answer about a date or a status from a memory line older than 7 days, check the live connector. The limit is 90 days for roles and people. If the connector disagrees, the connector wins: update the file with the new fact and its source.
- **Line format.** `- [type] words #tag [[Link]] (src: <who>, <date>)`. Types: decision, fact, preference, risk, status, goal, next, output. `src: user` when the user said it, a connector ref (`mail:<id>`, `chat:<channel>/<ts>`, `meeting:<id>`, `file:<id>`, `ticket:<key>`, `cal:<id>`) when read from one, `inferred` for your own guess. `#important` only when the user says so. Atlas adds the date and `(frequency N, since <date>)` for repeats. Details: `references/formats.md`.
- **Similar lines.** After every add, read `similar` and settle each pair: `atlas update <file of old> --settle "<old>" --with "<new>" --as same|replaced|rejected|both`. Rules in `references/formats.md`; ask the user when unclear. When the user or a real source confirms a known memory, add it again so it is counted. Change a fact with add then settle, not a whole-file rewrite. After `atlas admin dream`, settle its `similar_pairs` the same way.
- **Never write secrets.** API keys, tokens, passwords, private keys, connection strings, card numbers and government IDs never go into any file. Atlas blocks a write that holds one. If a write is blocked, do not retry with the value changed. Tell the user to keep it in their password manager and write what it is for instead (for example "the ticket system token lives in the password manager").
- **Sensitive content.** Pay, health, personal contact details, HR, legal and confidential figures may be written, but carry the `[sensitive]` tag. Atlas adds it for the words the user listed. Never copy them into Self or into a team workspace.
- **Give a source.** End a fact line with `(src: <ref>, <date>)` whenever you have one.
- **Links and tags.** Add `#tags` and `[[Links]]` that fit, as in `references/formats.md`. A link does not need a page.
- **Link every line to its subject.** Each line you write carries at least one `[[link]]` to what it is about: the client, project, person or topic (`[[WebRelaunch]]`, `[[Ana Lee]]`). This is what connects the Obsidian graph. Use the exact name of an existing page (find it with `atlas search --related <name>`); a link with no page is fine and shows as a placeholder node. Name new pages after their title (`atlas create Projects/WebRelaunch.md`), so the file name and the link match. Dreaming never adds links from plain words, so write the link yourself. When `create`, `add` or `update` returns `link_hints` (a person or event page named without a link), add the link: `atlas update` the line with `[[Ana Lee]]`, unless the word is not that person or event. It rewrites links to `[[file-name|Title]]` when they differ, so Obsidian resolves them too.
- **Never open `atlas.db` or edit memory files by hand.** Read and write only through `atlas` (or the Obsidian CLI as described above), so the index, version history and scan stay in step. Reading a file `atlas` pointed you to is fine.
- **Nothing old is deleted.** `update` keeps the previous version in `Archive/versions/`. `delete` moves the file to `Archive/deleted/`. Never remove a file any other way.
- **Workspaces stay apart.** A workspace may use Self. It never reads or links another workspace.

## Gotchas

<!-- Empty on purpose. Real use fills this in: <what goes wrong> -> <what to do>. -->
