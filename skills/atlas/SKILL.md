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
  "port to another tool", "move my setup to a new tool", "save this", "save everything Claude writes", "make a page for",
  "write up the meeting", "atlas tidy up", or any request that starts with "atlas"
  ("atlas read", "atlas clean up", "atlas pair").
allowed-tools: Bash(atlas *), Bash(python3 *), Bash(python *), Bash(py *), Bash(obsidian *), Read
---

# Atlas

Atlas is one shared memory for every AI tool the user works with: plain Markdown files in folders the user chose, plus a local search index (`atlas.db`). You read and write through the `atlas` command. Add `--json` to any call for short structured output.

- No `atlas` command? Run `python3 <this skill's folder>/scripts/atlas.py <args>` (Windows: `python` or `py`; Python 3.10+). Everything works the same.
- The same operations are MCP tools named `atlas_<command>` (`atlas_fetch`, `atlas_add`, `atlas_admin_dream`, ...).
- Formats for lines, tags, links and sources: `references/formats.md`. Read it before your first write. Every command: `references/commands.md`.

The core loop, every session:

0. **New conversation:** "First run" below (one `atlas admin status`), then pick the tool once ("Which tool").
1. **Start:** `atlas fetch`, follow its rules, use its map to know where things are.
2. **Before answering about past work:** `atlas search`.
3. **When the user decides, corrects you or says "remember":** preview the line with `atlas add --preview`, confirm suggested links and tags with the user, `atlas add` it, then settle any `similar` lines ("Confirm before saving" in Rules).
4. **End:** save only what meets the bar.

## Which tool

Pick once per session, then stay with it.

1. Run `obsidian version` and `obsidian vaults`. If both work and the Atlas root (or the workspace folder) is one of the vaults, Obsidian is available. Otherwise (not installed, not running, or not a vault) use `atlas` for everything, and do not ask the user to install Obsidian.
2. With Obsidian available, you may use it for these, always with `vault=<name>` and an exact `path=`:

| Job | Obsidian CLI | Same job in atlas |
|---|---|---|
| Read a file | `obsidian read path=<p>` | `atlas fetch <p>` |
| New file | `obsidian create path=<p> content="..."` (never `overwrite`) | `atlas create <p>.md` |
| Append | `obsidian append path=<p> content="..."` | `atlas add <p>` |
| Search text | `obsidian search query="..." format=json` | `atlas search "..."` |
| Links | `obsidian backlinks path=<p>`, `obsidian tags`, `obsidian unresolved` | `atlas search --backlinks/--tags` |

3. Always use `atlas` to replace a file (`update` keeps the old version), to delete (`delete` moves to `Archive/deleted/`), and for session start, `search --past`, `search --related`, workspaces, folders, `archive`, `admin dream` and `admin undo`.
4. Obsidian does not check for secrets or return similar lines and link hints. After any Obsidian write, run `atlas admin scan` and fix what it reports.
5. MCP clients other than this skill only see the `atlas_*` tools, so they always use Atlas.

## First run

Run this before anything else in a new conversation:

1. Run `atlas admin status --json`.
2. Not set up (error or no root): in one message, ask for one folder (any synced folder works) and which space to start with, unless the request already says. Then run one command:
   - Memory about the user (Self): `atlas create --root <dir> --json`.
   - A workspace for a client or project: `atlas create <name> --root <dir> --json`. Coding: add `--coding --repo <repo>`. Team: add `--type team --path <shared folder>`. These make no Self; `atlas create self` adds it later.
   - More than one: run the first, then `atlas create` for each other one. Ask nothing else yet.
3. Result says `existing: true` (memory from another computer): use it as it is, name its workspaces, skip filling, offer routines, carry on.
4. New memory (`existing: false`): run "Fill a new level" for each space just made, show the menu once, offer routines, then do what the user first asked.
5. Status says the root is gone: ask for the new location, then `atlas create --root <new dir>`.

**Fill a new level.** Right after `atlas create --root` (Self) or `atlas create <name>` (a workspace). Never leave starting files as bare templates.

1. Self: `atlas admin init --json` (reads what other AI tools already know about the user). Workspace: ask "What is this workspace for, and is there a folder with notes for it?", then `atlas admin init --ws <name> --json`, adding `--from <folder>` if given. It writes nothing; secrets show as `<secret>`.
2. For each entry in `files` with `filled: false`, draft content from `sources`: Self `me.md` as `- [fact]` and `- [preference]` lines (under 80); Self `AGENTS.md` keeps the defaults plus the user's standing rules; workspace `AGENTS.md` says what it is for and its rules; workspace `memory.md` only settled facts and decisions with `(src: ...)`. Use only what sources say. Never copy a `<secret>` line. Keep front matter.
3. Show all drafts in one block: "Save these? Say yes, or tell me what to change." No sources: ask the few questions that fill the gaps, then draft and confirm the same way.
4. Yes: `atlas update <file> --text "<whole new content>"` (with `--ws <name>` for a workspace). Then offer the hook once.

**Menu** (after setup, and on "atlas", "atlas help", "what can atlas do"): remember and find; people, events and topics pages; workspaces and teams; AI Toolkit (port, register, install, migrate, import memory); coding workspaces; session hook; save what Claude writes (capture); upkeep (status, tidy up, undo, routines, git history).

**Routines** (offer once after setup, and on "set up routines"): index hourly (`atlas admin index`), tidy-up nightly (`atlas admin dream`), secret check weekly (`atlas admin scan`). Run `atlas admin dream --dry-run` and summarise it first. Schedule only what the user picks, with the OS scheduler and the full path to `atlas`; show the entries before adding them. Atlas never schedules itself.

**Hook** (offer once after "Fill a new level", and when asked): `atlas admin hook --show --ws <level> [--folder <dir>] --json`. Show the `Runs:` line and the file in `where`; merge it next to existing hooks only after a yes. If it has a `warning`, say so first. Never add a hook unasked.

**Capture** (only when asked: "save everything Claude writes", "capture my outputs"): `atlas admin capture --show [--ws <name>] [--folder <dir>] --json`. Show the `Runs:` line and the file in `where`; merge it next to existing hooks only after a yes. Each file Claude writes then goes to the workspace whose capture folders hold it, else Self: map a client folder with `atlas admin capture-folder <folder> --ws <name>`. To stop: `atlas admin capture --off` says which entry to remove. In Codex add `--tool codex`, and tell the user to trust it with `/hooks`.

**Git history** (offer once after setup when `git` in `atlas admin status --json` has `installed` true and `enabled` false): `atlas admin git` shows what it would do; run `atlas admin git --apply` only after a yes. It stays on this computer, is never pushed and is not a backup. If the user says no, record a `[preference]` as below.

**Nudge** (once per session, after session start): read `upkeep` in `atlas admin status --json`. `dream_due`: suggest a tidy-up and routines. Else no `hook_files`: suggest the hook. If the user says no, add `- [preference] No Atlas hook, do not suggest it. (src: <tool>, <date>)` to Self `memory.md` and stop.

## Session start

1. Run `atlas fetch --ws <name> --json` with no path (skip it if a hook already loaded it). With no name, Atlas uses `ATLAS_WORKSPACE`, else the coding workspace for this folder, else Self.
2. Follow the `AGENTS.md` text it returns. Self rules apply everywhere; workspace rules win on conflict.
3. Use `me.md` and `memory.md` as background. The `=== Map ===` part lists reference files (with what they are for), subjects, top tags and page counts: open a file only when the task needs it.
4. A "Coding workspace" part means: code questions through CodeGraph first; memory only for decisions, conventions and gotchas.
5. Give the one nudge if due.

## Flows

**Where a line goes.** "Remember ...", "atlas remember ..." and "note ..." mean the same. Know the workspaces from `atlas admin status --json` (once per session), then:

| The line is | It goes to |
|---|---|
| About the user: a preference, how they work | Self `me.md` as `[preference]` |
| A rule for every bot ("always", "never") | Self `AGENTS.md` |
| About a client or project with a workspace | That **personal** workspace's `memory.md` (`AGENTS.md` for a rule) |
| Anything else that meets the bar | Self `memory.md` |
| For the team: "tell the team", "share with the team", "team note" | The personal workspace's paired team (`team` in status). No pair: ask which, then offer `atlas admin pair <personal> <team>` |

Team writes only when the user says team, never by default. Atlas blocks a team write holding pay, health, HR, legal, money, contact details, a `[sensitive]` tag or the user's sensitive words (error `team_sensitive`). Also hold back a personal view of a named person. Either way, save the line to the paired personal workspace and say so ("Kept this in acme, it names a fee. Say 'share it anyway' to send it to the team."). Only "share it anyway" for that line allows a retry with `--share`. Tell the user where each line went ("Saved to acme/memory.md").

Paths are relative to the workspace. Pass `--ws self` for Self and `--ws <name>` for a workspace; with no `--ws`, Atlas uses `ATLAS_WORKSPACE`, else the coding workspace for this folder, else Self. Pass content with `--text "..."`, or on stdin when long. Turn relative dates ("Monday", "next March") into dates before writing; ask if unsure. When a team line obviously holds money, pay or contact details, skip the team attempt: save it to the personal workspace and say so.

| The user says | You run |
|---|---|
| "Set up my context" | `atlas admin status --json`, then `atlas create --root <dir>` |
| "New workspace alpha" | `atlas create alpha` (personal), then "Fill a new level". `--folders "Projects,Outputs"` only if asked |
| "New coding workspace for <repo>" | `atlas create web --coding --repo <repo folder>`. Existing workspace: `atlas admin repo <folder> --ws web` |
| "New team workspace" / "join the team workspace" | `atlas create team-one --type team --path <shared folder> --members <ids> --pair <personal>`. Each member runs the same command |
| "Add Self" (or error `no_self`) | `atlas create self`, then "Fill a new level". Other `no_self` errors: ask which workspace, retry with `--ws` |
| "Remember that we chose B" | `atlas add memory.md --text "- [decision] Chose B. #topic [[Thing]] (src: user, <date>)" --ws alpha --preview`, confirm the suggestions, then the same without `--preview`, then settle `similar` (Rules) |
| "What do we know about pricing" | `atlas search "pricing" --ws alpha --json`; `--past` if nothing fits; `--since`/`--before <date>` to limit |
| "What is related to X" | `atlas search --related "X" --depth 1 --json` or `--backlinks "X"` |
| "Read the plan" | `atlas fetch Notes/plan.md --ws alpha` |
| "Add this to the plan" | `atlas add <path> --text "<lines>"` (never rewrite a file to add a line) |
| "Change the plan" | `atlas fetch` it, edit, `atlas update <path> --text "<whole new content>"` (old version kept) |
| "Start a project page for X" | `atlas create Projects/x.md --template project` (types: project, area, person, event, topic, memory) |
| "Make a page for Ana Lee" (only when asked) | `atlas create "Ana Lee.md" --template person`. Other spellings go in `aliases` |
| "Make a topic page for pricing" (only when asked) | `atlas create Pricing.md --template topic`, filled from `atlas search "pricing"` with `--text` (summary, key facts, open questions); show the draft first |
| "Write up the Acme offsite" (after it happened) | `atlas create <event date>-acme-offsite.md --template event --text "<body>"` in one call (what happened, decisions, follow-ups, people with `[[links]]`). Decisions also go to `memory.md`. Each person with a page who owns a follow-up gets that line on their page, linked to the event. Attendance alone needs no line |
| A reference file (standards, policy, ownership) | Create it, then `atlas update` it with front matter `description:` (what it is, when to read it) so the map lists it |
| "Save this" (a report, plan, deck) | Text: `atlas create <Outputs folder>/<name>.md --text "<content>"` ending `(src: <tool>, <date>)`. A file or link: one line, `atlas add <project note> --text "- [output] <what> for [[Project]]: <link> (src: <tool>, <date>)"`. Folders come from `folders` in status. Never copy a binary file |
| "Remove that page" | `atlas delete <path>` (moves to `Archive/deleted/`) |
| "Archive a finished initiative" | `atlas archive <folder>` |
| "What did we change lately" | `atlas search --history` |
| "Atlas status" | `atlas admin status --json`, report workspaces, sizes, problems |
| "Undo last cleanup" | `atlas admin undo <date>` (`--line "<text>"` for one line) |
| "Add the Atlas rules to my tools" | Show four lines (fetch at session start; search before answering about past work; save decisions with `atlas add`; never save passwords or keys), then add them to each tool's global instructions file after a yes |

Person, event and topic pages are optional and made only when the user asks. A bare name goes to the folder in `places` (status; defaults `People/`, `Events/`, `Topics/`). An event page is history written after the fact: the calendar stays the truth for the schedule.

**Tidy up with AI** ("atlas tidy up", "clean up and fix what you can"). Dreaming is plain scripts and works alone; you can run it and then finish the job:

1. `atlas admin dream --json` (or `--dry-run` if the user says preview). It changes only memory files and logs every move.
2. Read `review` for each workspace and act, one item at a time:
   - `similar_pairs`: settle each with `atlas update --settle` (Rules). Ask when unclear.
   - `undated`: if you know the date from a source, `atlas update` the line with it; else leave it.
   - `stale`: check the live connector; update the line if it changed.
   - `pages.missing` (a name linked 5 or more times, no page): ask once, listing them, before creating any page.
   - `pages.stale` (page not edited for 90 days, newer lines link to it): refresh its summary from `atlas search --backlinks "<page>"`, with `atlas update` (old version kept).
   - `pages.orphans`: mention them; never delete.
3. Report in a few lines what changed and what is left.

**Short form.** "atlas <word> ..." always means this skill:

| Say | Tool |
|---|---|
| "atlas remember ..." / "atlas note ..." | `atlas add` (`atlas_add`), routed by the table above |
| "atlas tell the team ..." | `atlas add --ws <paired team>` (`atlas_add`) |
| "atlas read <file>" / "atlas start" | `atlas fetch` (`atlas_fetch`); no file: session start |
| "atlas new workspace / folder / page ..." | `atlas create` (`atlas_create`) |
| "atlas change <file> ..." | `atlas fetch`, then `atlas update` (`atlas_update`) |
| "atlas delete <file>" | `atlas delete` (`atlas_delete`) |
| "atlas find ..." / "atlas related <thing>" / "atlas tags" / "atlas history" | `atlas search` (`atlas_search`) with `--related`, `--backlinks`, `--tags` or `--history` |
| "atlas archive <folder>" | `atlas archive` (`atlas_archive`) |
| "atlas status" | `atlas admin status` (`atlas_admin_status`) |
| "atlas fill <profile or workspace>" | `atlas admin init` (`atlas_admin_init`), then "Fill a new level" |
| "atlas link <folder> to <workspace>" / "atlas repos" | `atlas admin repo` (`atlas_admin_repo`) |
| "atlas hook for <level>" | `atlas admin hook --show` (`atlas_admin_hook`), add after a yes |
| "atlas capture what Claude writes" / "save everything Claude writes" / "save everything Codex writes" (add `--tool codex`) | `atlas admin capture --show` (`atlas_admin_capture`), add after a yes |
| "atlas capture <folder> into <workspace>" | `atlas admin capture-folder` (`atlas_admin_capture_folder`) |
| "atlas git history" / "what changed in <file>" | `atlas admin git` (`atlas_admin_git`), `--apply` after a yes; read with `--log [file] --diff` |
| "atlas pair <personal> with <team>" | `atlas admin pair` (`atlas_admin_pair`) |
| "atlas check <refs>" | `atlas admin ledger` (`atlas_admin_ledger`) |
| "atlas clean up" / "atlas dream" / "atlas tidy up" | `atlas admin dream` (`atlas_admin_dream`); "tidy up" adds the AI steps above |
| "atlas undo <date>" | `atlas admin undo` (`atlas_admin_undo`) |
| "atlas reindex" | `atlas admin index` (`atlas_admin_index`); `--force` if search looks wrong |
| "atlas scan" | `atlas admin scan` (`atlas_admin_scan`) |
| "atlas register my skills" | `atlas ai discover` (`atlas_ai_discover`), then `atlas ai register` (`atlas_ai_register`) for each yes |
| "atlas what's in my AI toolkit" | `atlas ai list` (`atlas_ai_list`) |
| "atlas migrate <item> to <tool>" | `atlas ai migrate` (`atlas_ai_migrate`) |
| "atlas install <item>" | `atlas ai install` (`atlas_ai_install`), write after a yes |
| "atlas port to <tool>" / "atlas import my memory" | Follow "Port" or "Import memory" in AI Toolkit |
| "atlas move my skills" | `atlas admin move-skills` (`atlas_admin_move_skills`): plan, then `--apply` after a yes |

After every Atlas action, offer one next step: the result's `next` field, or one that fits. Never a list. If a command fails, read `error` and `message`, fix the cause and retry once. Never work around an error by writing files another way.

## AI Toolkit

`AI-Toolkit/` holds skills, rules, commands, hooks, MCP servers and evals shared by every AI tool, one subfolder per tool convention. Your tool id: `claude-code`, `codex`, `gemini-cli`, `grok`, `cursor`, `windsurf`, `copilot` or `opencode`.

1. **Register.** `atlas ai discover --tool <your id>`, show each candidate, then `atlas ai register <id> --kind <kind>` only for the ones the user says yes to. For a hook, show the command it runs first. MCP server keys are never copied: they become `<set in target>`.
2. **Install.** `atlas ai install <name> --tool <your id>` (`missing_convention`: offer to migrate first). Show every file and where it goes; write only after a yes. If the file exists (for example `CLAUDE.md`), add to it, never replace it. MCP servers: merge next to the others; the user fills each `<set in target>`.
3. **Migrate.** `atlas ai migrate <name> --to <tool>`, convert using `from_convention` and `to_convention`, show the result, then save with the returned `save_with` command after a yes.
4. **Import memory** ("atlas import my memory"). List what your own tool remembers about the user (a web app: ask the user to paste it). `atlas search` each line and drop what Atlas knows. Ask about stale or conflicting lines. Show where each goes, then `atlas add` each after a yes with `(src: <tool>-memory, <date>)`. Personal lines go to Self, never to a team.
5. **Port** ("port my setup to <tool>"). In the source tool, `atlas ai discover --tool <source>`, show one list grouped by kind (memory, rules, skills, commands, hooks, MCP servers) with what happens to each (moves, gets converted, cannot move). Register what the user picks, migrate each to the target, run "Import memory", then tell them to say "atlas install <item>" in the target tool. End with: "Not moved: chat history, logins and keys, model and plan settings, and project files in web apps. Keys in MCP servers must be filled in again."
6. **Never** register, migrate or install without the user's yes in this conversation, and never put a key or token in a toolkit file.

## Session end

Ask yourself one question: "Did this session produce a decision, a correction, or a preference that meets the bar?" If yes, append it to the right file. If no, write nothing.

| What happened | Where it goes | Line to append |
|---|---|---|
| A decision was made | `memory.md` | `- [decision] ... [[Link]] (src: <ref or session>, <date>)` |
| The user corrected you, or the same mistake upset them twice | `AGENTS.md` of that level | `- Never <thing>. (learned <date>)` or `- Always <thing>. (learned <date>)` |
| The user said how they like things done | `me.md` in Self | `- [preference] ...` |
| A method failed and was fixed | That skill's `SKILL.md`, under `## Gotchas` | `- <what goes wrong> -> <what to do>` |
| Anything else | Not stored | nothing |

Use `atlas add <file> --text "<line>"`. Store the lesson, never the emotion. A rule that replaces an older one: fetch the file and `atlas update` it, so the old version is kept.

## Reading connectors (ingestion)

Several bots can share one workspace. The ledger stops them reading the same item twice. Any skill that pulls from a connector does this:

1. Fetch the items (ids only if the connector allows).
2. `atlas admin ledger <ref> <ref> ... --ws <name> --json`. Process only the refs in `new`. Skip `seen`: another bot read them already.
3. Write the key points that meet the bar, each with `(src: <ref>, <date>)`. A brief goes to its own file (`Daily/<date>.md`, via `atlas create`). If today's brief already exists, read it instead.
4. `atlas admin ledger <refs you read> --record --by <bot name> --ws <name>`, even when nothing met the bar.

The connector skill decides when to write. This skill decides what qualifies, where it goes and the format. Atlas never writes on its own.

## Rules

- **The memory bar.** Write only a decision, a fact that will matter in a month and is not quick to find in a connector, or what the user says to remember. No daily notes, no page per thing.
- **Connector first.** Before answering about a date or status from a memory line older than 7 days, check the live connector (90 days for roles and people). If they disagree, the connector wins: add the new fact with its source and settle the old line.
- **Line format.** `- [type] words #tag [[Link]] (src: <who>, <date>)`. Types: decision, fact, preference, risk, status, goal, next, output. Source: `user`, a connector ref (`mail:<id>`, `chat:<channel>/<ts>`, `meeting:<id>`, `file:<id>`, `ticket:<key>`, `cal:<id>`), or `inferred`. `#important` only when the user says so. Atlas adds dates and `(frequency N, since <date>)`. In a coding workspace Atlas adds the repo tag.
- **Link every line.** Each memory line (`memory.md`, project and page notes) carries at least one `[[link]]` to its subject: client, project, person, event or topic (`[[WebRelaunch]]`, `[[Ana Lee]]`). Use the exact name of an existing page (`atlas search --related <name>`); a link with no page is fine. Name new pages after their title. Rules in `AGENTS.md` and preferences in `me.md` need no link.
- **Confirm before saving.** For a memory line, run `atlas add ... --preview` first. It writes nothing and returns the line as it would be saved, `link_hints` (person, event and topic pages named without a link), `tag_hints`, `similar` and `merged`. If it suggests links or tags, show one short proposal and wait:
  `Save to acme/memory.md: - [decision] Ana agreed to two sessions. [[Acme]]` / `Suggested: [[Ana Lee]], [[Acme offsite]], #pricing. Add these? (yes / pick / no)`
  Then `atlas add` the line with what the user chose. Skip a hint whose word means something else ("May" the month). No suggestions: save straight away. "Just save it": skip the preview and add directly. Lines written by `update` or `create` also return `link_hints`; offer them the same way.
- **Similar lines.** After every add, settle each `similar` entry: `atlas update <its file> --settle "<old line exactly as shown>" --with "<new line exactly as add returned it in saved>" --as same|replaced|rejected|both`. `same`: one memory in other words. `replaced`: the new one is true now (a live source wins on events; the user's latest word wins on decisions, preferences and facts they state; `inferred` loses). `rejected`: the new one is wrong. `both`: both true (different clients, projects or times). Unclear, or no live source for an event: ask. To change a fact, add the new line and settle; never rewrite the whole file for it.
- **Never write secrets.** Keys, tokens, passwords, private keys, connection strings, card numbers and government IDs never go in any file. Atlas blocks them; do not retry with the value changed. Write what it is for instead ("the ticket token lives in the password manager").
- **Sensitive content.** Pay, health, personal contact details, HR, legal and confidential figures may be written with the `[sensitive]` tag (Atlas adds it for the user's words). Never copy them into Self or a team workspace.
- **Never open `atlas.db` or edit memory files by hand.** Read and write only through `atlas` (or the Obsidian CLI as above), so the index, history and secret check stay in step.
- **Nothing old is deleted.** `update` keeps the old version, `delete` moves the file to `Archive/deleted/`. Never remove a file another way.
- **Workspaces stay apart.** A workspace may use Self's `me.md`. It never reads or links another workspace.

## Gotchas

<!-- Empty on purpose. Real use fills this in: <what goes wrong> -> <what to do>. -->
