# Atlas: a context engine for your AI tools

**Atlas gives all your AI tools one shared, long-term memory that stays small, current and safe on its own.** All names, paths, people and IDs in this document are mock examples.

## Atlas at a glance

### What makes Atlas different

**Your memory lives on your own computer, in plain Markdown files, with a local SQLite index for speed.**

| Atlas | Typical AI memory |
|---|---|
| Plain Markdown files you can open, read and edit | Hidden in a vendor's cloud or a database you cannot read |
| Runs on your own computer, no server or cloud account needed | Needs a hosted service |
| Local SQLite index for fast search, rebuilt from the files at any time | Locked into one vendor's search |
| Works with any AI tool through a CLI and MCP | Tied to one tool |
| You own and move it: copy the folder and it goes with you | Hard to export |

Sync the folder with any drive if you want it on more than one machine. The index always stays local.

### The problem

Every AI tool starts from zero. You explain the same background again and again. Each tool reads the same emails and files again, which wastes tokens. Notes pile up until nobody can find anything, and secrets end up in plain text.

### What Atlas does

- **Remembers what matters.** It keeps key facts, decisions and your preferences, and skips everything else.
- **Shares memory across tools.** Claude, a chat bot and a coding agent all read and write the same memory.
- **Never reads twice.** A small ledger records which emails and files a bot already read, so another bot sharing the workspace skips them.
- **Trusts the source.** Your connectors stay the truth. When a newer email changes a fact, the memory updates and the old version goes to Archive.
- **Learns from corrections.** Correct a bot once, and it becomes a rule every bot follows.
- **Looks after itself.** When it dreams, it cleans, shortens and links your memory. Nothing is lost and there's nothing to approve.
- **Keeps secrets out.** A write that holds a secret is blocked, sensitive lines are tagged, and personal details are kept out of team workspaces.

### How it's organized

| Level | For |
|---|---|
| **Self** | You. Sees and links everything. |
| **Workspaces** | One per area of work. Each is given to one bot. |
| **Team workspaces** | Shared with your team. |

Everything is plain Markdown on your own drive. You can open it in any editor, or in Obsidian if you like.

### What you get

| Part | Use |
|---|---|
| **CLI (`atlas`)** | Search and manage from any terminal, fast, on a local SQLite index |
| **MCP server** | Any AI tool can use it: 15 `atlas_*` tools, the same operations as the CLI |
| **Skill** | Just ask: "remember this", "what do we know about X" |
| **Dreaming** (`atlas admin dream`) | Automatic cleanup, whenever you run or schedule it |

### Get started in three steps

In Claude Code, install the plugin (skill and MCP server, nothing else to install):

```
/plugin marketplace add navant/atlas
/plugin install atlas@atlas
```

Then say "set up my context". For any other tool, install the command and register its MCP server:

```powershell
uv tool install atlas-context
atlas create --root <dir>
atlas create my-workspace
```

Needs Python 3.10 or newer (uv brings its own). No other packages. Other install ways: the user docs, https://navant.github.io/atlas/getting-started/install/.

Then work as usual. Search with `atlas search "..."` or ask your AI, and run `atlas admin dream` (by hand or on a schedule) to keep the memory in shape.

**Install once, set up in five minutes, and you never have to manage the memory yourself.**

---

## Architecture

The rest of this document is the detailed design.

**Principles**

1. Markdown files are the truth. The SQLite cache is local, rebuilt from the files, and never synced.
2. Connectors (mail, chat, meetings, files, tickets, calendar) are the source of truth for events. Memory only supplements them.
3. Remember only key facts and decisions. No daily capture, no page for every thing.
4. Nothing old is deleted. It moves to Archive, so no context is lost.
5. Upkeep is one step, dreaming, that you run or schedule. No approval step.
6. Secrets are never written. Sensitive content is flagged and kept out of team workspaces.
7. Obsidian is optional. Everything works without it.
8. Every file carries links and tags. Links are how a bot moves from one fact to the related ones without loading everything.

---

## 1. Three levels

| Level | What it is | Who uses it | Sees |
|---|---|---|---|
| **Self** | You, everything. Brings together and links all levels. | You and your main assistant | Self plus every workspace |
| **Workspace** | One area of your work. Each is given to one bot. Add as many as you like. | That one bot | Itself, plus `self\me.md`, `self\AGENTS.md` and `self\AI-Toolkit\` |
| **Team workspace** | Shared with others on a shared drive. | Everyone's bots on that team | Itself, plus `self\AGENTS.md` and `self\AI-Toolkit\` (rules and methods only, never `me.md` or `memory.md`) |

Visibility goes downward only. A workspace cannot read Self's `memory.md` or another workspace. The only Self files it reads are `me.md`, `AGENTS.md` and `AI-Toolkit\`. Nothing from Self or a personal workspace is ever written into a team workspace.

A workspace and a team workspace have the same layout. One setting, `type: personal` or `type: team`, is the only difference.

Self is optional. Memory set up straight into a workspace, coding workspace or team (`atlas create <name> --root <dir>`) has no `self` folder. Search, status, the index and dreaming work across the other levels; a file read or write aimed at Self fails with `no_self`, and nothing falls back to a team. `atlas create self` adds Self later.

---

## 2. Folder structure

Legend: **[FIXED]** must exist. **[NAMED]** optional, but if used it has this name. **[FREE]** any layout you like, grows without limit.

```
<root>\                                       any synced folder
|
+-- atlas.json                   [FIXED]  folders, limits, places, every workspace and its settings
+-- templates\                   [FIXED]  one note template per type, not indexed
|   +-- memory.md  project.md  area.md  person.md  event.md  topic.md
|
+-- self\                                     LEVEL 1: SELF
|   +-- AGENTS.md                [FIXED]  rules for every bot, everywhere
|   +-- me.md                    [FIXED]  facts about you and your preferences
|   +-- memory.md                [FIXED]  key facts and decisions across all work
|   +-- AI-Toolkit\              [NAMED]  skills, rules, hooks, evals for every tool
|   |   +-- weekly-status\SKILL.md
|   +-- Projects\ Outputs\                from atlas.json folders, made when first used
|   +-- <any files>              [FREE]
|   +-- CLAUDE.md                         one line: "See AGENTS.md."
|   +-- Archive\                 [FIXED]
|   |   +-- history.md           [FIXED]  log of every update, delete, archive and dream change
|   |   +-- versions\                     previous copy of each file you updated
|   |   +-- deleted\                      files you deleted
|   |   +-- <finished folders moved here whole>
|   +-- .atlas\                  [FIXED]
|       +-- ledger.md                     connector items already read
|       +-- lock                          present only while dreaming runs
|
+-- workspaces\
|   +-- alpha\                                LEVEL 2: WORKSPACE (bot: bot-alpha)
|   |   +-- AGENTS.md            [FIXED]  rules for this bot
|   |   +-- CLAUDE.md                     one line: "See AGENTS.md." 
|   |   +-- memory.md            [FIXED]  key facts and decisions here
|   |   +-- AI-Toolkit\          [NAMED]  skills this bot wrote
|   |   +-- Initiatives\         [NAMED]
|   |   |   +-- initiative-one\
|   |   |   |   +-- brief.md     [NAMED]  goal, status, next (about 20 lines)
|   |   |   +-- Initiative one\          made by overflow
|   |   |   |   +-- notes.md              newest overflow lines on the subject
|   |   |   |   +-- notes-2025.md         older lines, by each line's year
|   |   |   |   +-- <any files>  [FREE]
|   |   +-- Projects\ Outputs\            from atlas.json folders, made when first used
|   |   +-- Archive\             [FIXED]  history.md, versions\, deleted\
|   |   +-- .atlas\              [FIXED]  ledger.md, lock
|   |
|   +-- beta\ ...                             another workspace, same fixed elements
|
+-- teams\
    +-- team-one\                             LEVEL 3: TEAM WORKSPACE (shared drive)
        +-- workspace.json       [FIXED]  type: team, members, dream_runner, sensitive_words
        +-- AGENTS.md            [FIXED]  rules for everyone's bots
        +-- memory.md            [FIXED]
        +-- Projects\ Outputs\ AI-Toolkit\  ...
        +-- Archive\history.md   [FIXED]
        +-- .atlas\              [FIXED]  ledger.md, lock

<local data folder>\atlas\                     LOCAL ONLY, never synced
+-- atlas.db                                  SQLite index for all levels
+-- config.json                               this machine's settings (where the root is)
+-- logs\dream-<date>.log                     what dreaming did
```

The local data folder is `%LOCALAPPDATA%\atlas` on Windows, `~/Library/Application Support/atlas` on macOS, and `~/.local/share/atlas` on Linux. Team workspaces can live on a different drive. `<root>\atlas.json` records each path, so the levels stay linked wherever they are.

**What is fixed:** a personal workspace has 4 items: `AGENTS.md`, `memory.md`, `Archive\history.md`, `.atlas\`. A team workspace adds its own `workspace.json`, because other members need it. Self has `AGENTS.md`, `me.md`, `memory.md`, `Archive\history.md`, `.atlas\`. `atlas.json` and `templates\` sit at the root. Everything else is free.

---

## 3. What goes where

| File | Holds | Test |
|---|---|---|
| `AGENTS.md` | Rules the bot must follow | "Always" or "never" |
| `me.md` | Facts about you | True about you, not the work |
| `memory.md` | Key facts and decisions about the work | Matters in a month, and not quick to find in a connector |
| `brief.md` | One initiative: goal, status, next, links | Current state, replaced not appended |
| `AI-Toolkit\skills\<name>\<tool>\SKILL.md` | Step-by-step method for a repeated task, one version per tool | "How to do X" |
| `Archive\history.md` | Every replaced or removed line, with date and source | Anything old |
| Connectors | Messages, chats, meetings, files | Everything else stays there |

**Bar for writing a memory line:** a decision was made, or a fact will matter in a month and cannot be found quickly in a connector, or you say "remember this". Otherwise nothing is written.

**AGENTS.md layering:** Self's rules apply everywhere, then the workspace's rules. If they conflict, the workspace rule wins in that workspace. Setup writes a one-line `CLAUDE.md` pointing to `AGENTS.md` for tools that look for that name.

### 3.1 Capturing decisions, corrections and frustrations

| What happened in a session | Where it goes | Format |
|---|---|---|
| A decision was made | `memory.md` (or the initiative's `memory.md`) | `- [decision] ... (src: <ref or session>, <date>)` |
| You corrected the bot, or were frustrated by the same mistake twice | `AGENTS.md` of that level, as an always or never rule | `- Never <thing>. (learned 2026-12-22)` |
| You stated how you like things done | `me.md` | `- [preference] ...` |
| A method failed and was fixed | That skill's `SKILL.md`, under `## Gotchas` | `- <what goes wrong> -> <what to do>` |
| Anything else in the conversation | Not stored | |

The emotion itself is not stored. Its lesson becomes a rule, a preference, or a gotcha, so the bot does not repeat the mistake.

**When capture happens:** at session end (the skill's session-end step; Atlas never writes memory lines on its own and no hook writes them for you), the bot asks itself one question: "Did this session produce a decision, a correction, or a preference that meets the bar?" If yes, it calls `atlas add` with the right category and file. If no, nothing is written. A rule that replaces an older one uses `atlas update`, so the previous copy is kept.

This differs from tools that record every tool call as an observation (for example claude-mem: hooks on each tool use, an AI worker that writes typed observations such as `decision`, `bugfix`, `discovery`, and SQLite with FTS5). That design captures more and costs more. Here, only lines that meet the bar are kept, and the connectors cover everything else.

### 3.2 Links and tags

Plain Markdown, readable by any tool and by Obsidian. The format follows the observation and relation style used by Basic Memory, with no dependency on it.

**1. Front matter on every file**

```yaml
---
title: Initiative one        # the link name; [[Initiative one]] resolves to this file
type: brief                  # memory, brief, skill, me, agents, note, or anything
tags: [training, q1]
aliases: [init-one]          # other names that resolve to this file
---
```

**2. Lines: category, text, tags, links, source**

```
- [decision] Deliver two sessions, not four. #budget [[Initiative one]] (src: mail:M004, 2026-12-18)
```

| Part | Format | Purpose |
|---|---|---|
| Type | `[decision]`, `[fact]`, `[preference]`, `[risk]`, `[status]`, `[goal]`, `[next]`, `[output]` | Filter by kind ("all decisions in alpha") |
| Tag | `#word`, `#important` | Group across files and levels. Important lines stay in `memory.md` |
| Link | `[[Title]]` or `[[Title#Heading]]` | Connect to another file, heading, or thing |
| Source | `(src: <ref>, <date>)` | Who said it (`user`, a connector ref, `inferred`) and when |
| Frequency | `(frequency N, since <date>)` | Added by Atlas when a real source repeats the memory on a later day |

Atlas adds `(added <date>)` to a memory line with no date. A repeat in other words is combined into one line; a line that is only similar comes back to the AI, which settles the pair with `atlas update --settle` as same, replaced, rejected or both. Session start ends with a map of the files that have a `description:` in their front matter.

**3. Relations section: typed links**

```markdown
## Relations
- part_of [[Alpha]]
- sponsored_by [[Person X]]
- depends_on [[Initiative two]]
- uses [[session-prep]]
```

Any relation word is allowed (`part_of`, `owned_by`, `depends_on`, `supersedes`, `uses`, `relates_to`). A plain `[[link]]` inside a line counts as `relates_to`.

**4. Links without pages.** A link does not need a file to exist. `[[Person X]]` used in five files is tracked in the index as one thing with five backlinks, and no `Person X.md` is ever created. This gives a graph of people, systems and topics without a page for every thing. A page is created only if you decide a thing needs its own notes.

**5. People, events and topics (optional pages).** When the user asks, a person gets a page (a reference: who, role, what they own, how to reach them) and an event gets one (history written after it happened: what happened, decisions, follow-ups, people; the calendar stays the truth for the schedule). `atlas create "Ana Lee.md" --template person` or `atlas create 2026-12-20-acme-offsite.md --template event`: a bare name goes to the folder in `atlas.json` `"places"` (defaults `People`, `Events`; a workspace entry or a team's `workspace.json` may override each key). Pages are found by `type: person` or `type: event`, not by folder. `create`, `add` and `update` return `link_hints`: pages of the same level whose title or alias appears in the new text without a link (whole words, exact case, 3 letters or more). The AI adds the `[[link]]`; Atlas never rewrites text. The session map shows only counts and the latest event. A topic gets a page the same way (`--template topic`, folder `Topics`): a short summary, key facts and open questions about one subject you choose to follow. It differs from the subject files overflow makes, which only store lines moved out of `memory.md`. Dreaming's review list also has `pages` (report only): names linked 5 times or more with no page (`missing`), person, event and topic pages nothing links to (`orphans`), and pages not edited for 90 days while newer lines link to them (`stale`). Dreaming itself stays plain scripts. An AI may run it and then act on the list (settle pairs, make or refresh pages) through `atlas update`, so old versions are kept.

**5. Rules**

- Links resolve by `title` or `aliases`, then by file name when it is unique, not by folder path. Moving a file or archiving it never breaks a link.
- Obsidian resolves links by file name only. When a page's title and file name differ, dreaming rewrites `[[Title]]` to `[[file-name|Title]]`, which works in both, so the Obsidian graph stays connected. If a file name stops being unique, the link goes back to `[[Title]]`.
- Links stay inside the level's visibility: a workspace may link to `[[me]]` in Self, never to another workspace. A team workspace links only inside itself.
- A link to an archived file still resolves and is shown as archived.
- `history.md` keeps the links of the old line, so the past stays connected.

---

## 4. How memory stays small

| Event | What happens |
|---|---|
| A fact changes | The bot adds the new line and settles it against the old one (`atlas update --settle`). The old line goes to `history.md`. |
| `memory.md` passes 150 lines | Dreaming moves the largest subject's lines, except `#important` ones, to `<Subject>\notes.md` and keeps one pointer line per subject. When `notes.md` passes the limit, its oldest lines go to `notes-<year>.md` by each line's date. |
| An initiative finishes | `atlas archive` moves the folder whole into `Archive\`. |
| A file is no longer needed | `atlas delete` moves it to `Archive\deleted\`. Fixed files cannot be deleted. |
| `me.md` or `AGENTS.md` changes | Same rule: `atlas update`, previous copy kept. |
| A day happens | No daily file. Decisions go to `memory.md`, progress to the initiative's `brief.md` Status and Next lines, methods to `AI-Toolkit\`. |

Archive is never loaded at session start and is skipped by default search. It is searched when you ask about the past (`atlas search --past`).

---

## 5. Connector first

1. Before answering about a fact that has a date or status, the bot checks the live connector if the memory line is older than **7 days** (dates and status) or **90 days** (roles and people).
2. If the connector disagrees, the connector wins. The bot updates the file with the new fact and its source; the previous copy is kept in `Archive\versions\`.
3. The bot reads connector items directly. Each workspace keeps a small ledger, `.atlas/ledger.md`, one line per item already read: `- mail:<id> <date> <bot>`. Before ingesting, a bot runs `atlas admin ledger <refs>` and processes only the new ones. After, it records what it read with `--record`. So two bots sharing a workspace (for example a chat bot and a coding agent) never read the same email twice.
4. The skill that reads the connector decides when to write (after its own run). The Atlas skill decides what meets the bar, where it goes, and the format. Atlas never writes on its own.

**Source ref format:** `<connector>:<id>`, for example `mail:<id>`, `chat:<channel>/<ts>`, `meeting:<id>`, `file:<id>`, `ticket:<key>`, `cal:<id>`. Each connector plugin picks its own prefix.

**Superseding example:** memory says "Review meeting on 14 Jan (src: mail:M001, 2026-12-10)". A new message moves it to 21 Jan. The bot reads it, updates memory.md so the line reads "Review meeting moved to 21 Jan, room conflict (src: mail:M009, 2026-12-22)". The previous copy of memory.md stays in `Archive\versions\` and `history.md` logs the update.

---

## 6. Secrets and sensitive content

### 6.1 Two classes

| Class | Examples | Rule |
|---|---|---|
| **Secret** | API keys, tokens, passwords, private keys, connection strings, card numbers, government IDs | Never written to any Markdown file, history or `atlas.db`. Atlas blocks the write. Keep the value in your password manager and write where it lives instead. |
| **Sensitive** | Compensation, health, personal contact details, HR, legal, confidential figures | Allowed in Markdown, but tagged `[sensitive]`. Restricted as below. |

### 6.2 No secret store in v1

Atlas v1 does not store secrets. There is no keychain, no `age` encryption and no `atlas admin secret` command. A secret is blocked on write and reported by `atlas admin scan`. Storing secrets (OS keychain for personal scopes, `age` for team workspaces, `secret:<name>` references) is a later version.

### 6.3 Detection: `atlas admin scan`

Runs on every write (`create`, `add`, `update`) and during dreaming over all files. `atlas admin scan` runs it on demand.

| Check | Detects |
|---|---|
| Pattern rules | Common key and token prefixes, `-----BEGIN ... PRIVATE KEY-----` blocks, JWTs, `password=`, connection strings, card numbers that pass the Luhn check, national ID patterns |
| Entropy | Long random-looking strings (over 20 chars, high entropy) |
| Sensitive words | A list you set in `atlas.json` (or a team's `workspace.json`) |

| Found on | Secret | Sensitive |
|---|---|---|
| Write | **Blocked.** The write fails. Keep the value in your password manager. | Written, tag `[sensitive]` added automatically. |
| Scan during dreaming | **Reported** in the log (file, line, kind), never changed and never printed. You remove it by hand. | Missing tag added. |

### 6.4 What `[sensitive]` changes

- Not indexed into `text_fts`. Found only by `atlas search --sensitive` on the local machine.
- Not loaded at session start unless the workspace `AGENTS.md` says so.
- Never copied into Self or into a team workspace.
- Logged by line id only, never by text.
- Kept in `history.md` with the tag, so it stays restricted after it is replaced.
- A whole file can be marked with front matter `sensitive: true`.

### 6.4a Team guard

A personal workspace can name its team workspace (`"team"` in its `atlas.json` entry, set with `atlas admin pair` or `create --pair`). Every `create`, `add` and `update` into a team workspace checks each new line for content that belongs to one person: pay, health, HR, legal, money (amounts, fees, budgets, pricing, margins), contact details, a `[sensitive]` tag, or a word in Self's `sensitive_words`. A hit blocks the write (`team_sensitive`) and names the paired personal workspace. `--share` writes it anyway, tagged `[sensitive]`. Lines already in the file are not checked again. This runs in the CLI and MCP server, so it holds for every tool, not only the skill.

### 6.5 Storage protection

- `atlas.db` lives in local app data, protected by your OS profile, never synced. It holds no secrets. Sensitive lines are kept in its `lines` table only, never in `text_fts`, so `--sensitive` search works on this machine.
- Optional: full-disk encryption (BitLocker or FileVault).

---

## 7. SQLite cache (`atlas.db`)

One file per machine. Indexes Self plus every workspace in `<root>\atlas.json`. Every row carries its level: `me`, the workspace name, or `team:<name>`.

| Table | Columns |
|---|---|
| `workspaces` | name, type, path, bot, last_indexed |
| `files` | path, workspace, title, type, aliases, modified, size, hash, archived, sensitive, description |
| `lines` | id, file, workspace, category, text, date, src, state (`current` or `past`), sensitive, line_no, raw, frequency, since, date_kind |
| `tags` | tag, file, line_id (null for front matter tags) |
| `links` | from_file, from_line, relation, target_name, target_file (null if no page), workspace |
| `text_fts` | FTS5 over the text of current lines, excluding sensitive; `rowid` is the line `id` |
| `hits` | line_id, used_at (created for ranking by use; not filled yet) |

**Freshness:** before each search, compare each file's modified time and size with the cache and reindex only what changed. Each hit is rechecked against its file before it is returned. Delete `atlas.db` and it rebuilds on the next command.

**What is indexed:** each line's type, text, tags, links, source, date, `frequency` and `since` (the last two, with `date_kind`, since 0.3.0). A layout change bumps `SCHEMA_VERSION`, and an older `atlas.db` is dropped and rebuilt from the files.

**Matching and order:** `text_fts` holds the line's text without its type, source, date and frequency. Every search word must match, as a prefix, ignoring case and accents. No stemming and no operators. Sensitive and past lines are not in `text_fts` and are matched by substring. Results are ordered current first, then newest date. There is no relevance ranking (bm25), and frequency is returned as `strength` but does not change the order.

**Following links:** `atlas search --related <name> --depth 2` loads the visible `links` with one SQL query, walks them breadth first, and returns the connected lines, so a bot loads only what is related. Search results can be expanded one hop the same way. No graph database is needed.

**Search:** `atlas search` always answers from `atlas.db`, and says so (`"method": "sqlite"`). SQLite is part of Python's standard library, so the index is always available; if `atlas.db` is missing it is built on the spot. When the Obsidian app is running and the root is one of its vaults, the skill can use the Obsidian CLI for reading, appending, text search and links instead (section 13.2). Synced folders must be kept available offline so the index reads local files.

---

## 8. The `atlas` plugin

A Python package, standard library only. The CLI and the MCP server expose the same operations. Every command takes `--json` for short structured output, and `--ws <name>` (default: `ATLAS_WORKSPACE`, else Self). `atlas mcp` starts the MCP server.

| Command | Does |
|---|---|
| `atlas create --root <dir>` | Creates Self, `atlas.json`, `templates\`, fixed files and `atlas.db` |
| `atlas create <name> --type personal\|team --bot <bot> --path <dir>` | Creates a workspace with its fixed items and `atlas.json` folders, and adds it to `atlas.json` |
| `atlas fetch [--ws <name>]` | Returns what a bot loads at start: AGENTS.md (Self then workspace), me.md, memory.md, the coding workspace's repos, a map of reference files, AI Toolkit counts and a short Atlas guide |
| `atlas search <text> [--ws] [--past] [--sensitive] [--tag <t>] [--category <c>]` | Searches using the order above |
| `atlas search --related <name> [--depth 2] [--relation <r>]` | Lines and files linked to a thing, following links |
| `atlas search --backlinks <name>` | Everything that links to a thing |
| `atlas search --tags [--ws]` | Tags in use and their counts |
| `atlas fetch <path> [--ws <name>]` | Reads one file (`[sensitive]` lines hidden unless `--sensitive`) |
| `atlas create <path/>` | Creates a folder |
| `atlas create <path.md> [--template project\|area\|person\|event\|topic\|memory] [--text <content>]` | Creates a new file from `templates\<type>.md` (or a plain front matter header), plus any text. Scan runs first. A person, event or topic page with a bare name goes to its `places` folder. |
| `atlas add <path> --text <content> [--preview]` | Appends to a file that exists. Scan runs first. `--preview` writes nothing and returns the suggested links, tags and similar lines, so the AI confirms them with the user before saving. |
| `atlas update <path> --text <content>` | Replaces a file. The old version is kept in `Archive\versions\`. |
| `atlas delete <path>` | Moves a file to `Archive\deleted\` |
| `atlas archive <path>` | Moves a finished folder to `Archive\` |
| `atlas search --history [--ws]` | Recent updates, deletes and archives, newest first |
| `atlas admin scan [--dry-run]` | Reports secrets, adds missing `[sensitive]` tags |
| `atlas admin index [--force]` | Reindexes changed files (`--force`: every file) |
| `atlas admin dream [--ws <name>] [--dry-run]` | Runs every dreaming step (section 9) |
| `atlas admin undo <date>` | Restores what a dreaming run on that date moved to `history.md` |
| `atlas admin status` | Workspaces, sizes, last dreaming run, flags |
| `atlas admin ledger <ref>... [--record --by <bot>]` | Which connector items are new; `--record` marks them read |
| `atlas admin pair <personal> <team>` | Links a personal workspace with its team workspace (`--clear` removes it) |
| `atlas create <name> --coding [--repo <folder>]...` | A coding workspace: decisions and conventions in Atlas, code read through CodeGraph. Repo paths stay in `atlas.json` |
| `atlas admin repo [<folder>] --ws <name> [--remove]` | Links a code folder to a workspace and makes it a coding workspace. No folder: lists linked code |
| `atlas admin hook --show [--ws <name>] [--folder <dir>]` | Opt-in session-start hook for Self, a workspace or a team. Writes nothing: returns the entry and where it goes. Without `--show` it is the hook itself |
| `atlas admin capture --show [--ws <name>] [--folder <dir>]` | Opt-in capture hook (Claude Code `PostToolUse`, async): saves each file Claude writes into the level chosen from its path. Writes nothing: returns the entry and where it goes. `--off` says what to remove. Without either it is the hook itself (see below) |
| `atlas admin git [--apply\|--off]`, `atlas admin git --log [path] [--diff]` | Optional git history of memory (see below). Shows the plan unless `--apply` |
| `atlas admin capture-folder [<folder>] --ws <name> [--remove]` | Maps a folder to a workspace (`capture_folders` in `atlas.json`), so captures from it go there |
| `atlas admin init [--ws <name>] [--from <path>...]` | Reads, never writes: which starting files are still bare templates, and what other AI tools already hold (secrets removed). Self reads user-level tool files; a workspace reads only `--from` |

**Git history** is optional and off until the user turns it on; Atlas never installs git. Each write, dreaming run and undo then makes one commit of every tracked change (`*.md`, `atlas.json`, `workspace.json`). The repo and the switch live in local app data, not in the root, so drive sync cannot damage them and each computer has its own history. Atlas never pushes, and a git problem is a warning, never a failed write. Git adds no secret check of its own: the check on every write is the only one. `--log --diff` leaves out `[sensitive]` lines.

In code linked to a coding workspace, that workspace is the default (after `--ws` and `ATLAS_WORKSPACE`). Atlas never installs a hook: `atlas admin hook --show` returns one for the user to approve, per folder or for every session.

The capture hook (`atlas admin capture`) is the write-side pair of the session-start hook. It never writes memory lines: Markdown and text files are copied to `<level>/Incoming/claude/<date>-<name>.md` (front matter `source` as a `file:///` link, `captured`, `session`, `tool`; a later write updates the same copy through `update`, so the old version is kept; `<root>/.atlas/capture-map.json` maps source to copy), and other files get one line in `<level>/Incoming/claude-writes.md`. Routing, first match: `--ws`, `capture_folders` holding the file (longest wins), `ATLAS_WORKSPACE`, a coding workspace for the file then the session folder, `capture_folders` holding the session folder, Self. Team workspaces are never captured into (paired personal workspace, else Self). It skips the memory folder, temp and scratch folders, `~/.claude`, secret files and `capture.exclude`; a copy the secret check blocks becomes a `secret-blocked` line. Every write goes through `create`, `add` or `update`, so the secret check, versions, history and the index apply. It prints nothing, never fails, and logs errors to `<root>/.atlas/capture-errors.log`.

---

## 9. Dreaming

`atlas admin dream` runs for Self and every workspace that machine can reach. Run it by hand or let a scheduler trigger it (see Running dreaming). Every step applies on its own. There is no review or approval step. Nothing is lost: anything removed or replaced goes to `Archive\history.md`, and `atlas admin undo <date>` brings it back.

**What dreaming may change.** By default only Atlas's own memory files at the top of each level: `memory.md`, `me.md` and `brief.md` (the files listed under `limits`), the subject and year files overflow made (`type: subject`), plus their sync conflict copies. Every other note in the folder belongs to the user: dreaming reads it for link targets but never edits, dedupes, links or moves it. Set `"dream_scope": "all"` in `atlas.json` to let dreaming tidy every Markdown file.

| # | Step | Result |
|---|---|---|
| 1 | **Lock** | Writes `.atlas\lock` (machine, time). If a fresh lock exists (from any machine, or another run on this one), skips that workspace. A lock older than 3 hours is treated as dead. |
| 2 | **Index** | Reindexes changed files into `atlas.db` |
| 3 | **Scan** | Secrets reported, sensitive tags added (section 6.3). This step tags every Markdown file in the level except `AI-Toolkit\`, whatever `dream_scope` says |
| 4 | **Clean** | Merges sync conflict copies (`memory (1).md`, `*-conflict-*.md`) into the main file, then combines repeated lines across memory, subject and year files: the better source and the later date win, and the count goes up |
| 5 | **Links and tags** | Adds missing front matter, points links at the file name when it differs from the title (for Obsidian; never at a copy in `Archive`), merges tag spellings (`#Budget`, `#budgets` to `#budget`), lists links that point across levels in the log and removes them |
| 6 | **Overflow** | A file over its limit (`memory.md` 150, `brief.md` 30, `me.md` 80) has its largest subject, except `#important` lines, moved to `<Subject>\notes.md`, with one pointer line per subject. A `notes.md` over the limit moves its oldest lines to `notes-<year>.md` |
| 7 | **Empty folders** | Removes empty folders Atlas made. Undo brings them back |
| 8 | **Review** | Lists similar pairs, undated lines, stale lines and page suggestions (`pages`: missing, orphans, stale). Report only |
| 9 | **Log and unlock** | Writes `logs\dream-<date>.log` and removes the lock |

Every step is a plain script and needs no AI.

### Running dreaming

Atlas does not schedule itself. Run `atlas admin dream` whenever you like, or have something else trigger it, for example a Claude Code routine (a scheduled task), Windows Task Scheduler, or cron. Two optional examples:

```powershell
schtasks /Create /TN "atlas-dream" /SC DAILY /ST 02:00 /TR "\"C:\full\path\to\atlas.exe\" admin dream" /F
```

```
0 2 * * * /full/path/to/atlas admin dream
```

A team workspace can set `dream_runner` in its `workspace.json`. If it is set, only that member's machine dreams for the team. If it is empty, whichever machine gets the lock first runs it.

---

## 10. Setup steps

1. Install the `atlas` package.
2. `atlas create --root <dir>`. Creates Self, `atlas.json`, `templates\` and `atlas.db`.
3. Edit `self\me.md` and `self\AGENTS.md`.
4. Add a workspace: `atlas create alpha --type personal --bot bot-alpha`.
5. Add a team workspace: `atlas create team-one --type team --path <shared dir> --members member-a,member-b`. Each other member runs the same command on their machine to join it; the shared folder is left as it is.
6. Point each bot at its workspace: add the `atlas` MCP server with `ATLAS_WORKSPACE=alpha`.
7. Keep synced folders available offline.
8. Optional: open the root folder as an Obsidian vault.

One file holds the settings: `<root>\atlas.json`. It lists the folders your AI saves into, the overflow limits, the folders for person, event and topic pages (`places`), Self's settings, and every workspace with its path, bot and settings. `folders` (by default `Projects\` and `Outputs\`) are not created up front: a folder appears the first time something goes in it, or right away with `atlas create <name> --folders "A,B"`. Edit `atlas.json` to change folders, limits or workspace settings. Existing workspaces are never changed, and fixed files are always created.

A team workspace also keeps its own `workspace.json` in the shared folder (members, `dream_runner`, `sensitive_words`), because other members need it. A folder's own `workspace.json` wins over `atlas.json`.

Setup also writes one Markdown template per type to `<root>\templates\`: `memory.md`, `project.md`, `area.md`, `person.md`, `event.md`, `topic.md`. `{{title}}` and `{{name}}` are filled in. Every new `memory.md` comes from `templates\memory.md`. `atlas create <path.md> --template project` starts a new file from that template, then appends any `--text`. Edit these files to change what a new note contains.

---

## 11. Sample records

### atlas.json
```json
{
  "folders": ["Projects", "Outputs"],
  "limits": { "memory.md": 150, "brief.md": 30, "me.md": 80 },
  "places": { "person": "People", "event": "Events", "topic": "Topics" },
  "self": { "sensitive_words": [] },
  "workspaces": [
    { "name": "alpha", "type": "personal", "path": "workspaces/alpha", "bot": "bot-alpha",
      "reads_self": ["me.md"], "sensitive_words": ["pricing", "margin", "salary"],
      "capture_folders": ["<client folder>"] },
    { "name": "beta", "type": "personal", "path": "workspaces/beta", "bot": "bot-beta" },
    { "name": "team-one", "type": "team", "path": "<shared dir>" }
  ],
  "capture": { "copy_extensions": [".md", ".txt"], "log_extensions": "*", "max_copy_kb": 512,
               "exclude": ["**/node_modules/**", "**/.git/**", "**/.venv/**", "**/__pycache__/**", "**/dist/**", "**/build/**"] }
}
```

### teams\team-one\workspace.json
```json
{
  "name": "team-one",
  "type": "team",
  "members": [
    { "id": "member-a" },
    { "id": "member-b" }
  ],
  "dream_runner": "member-a",
  "sensitive_words": ["pricing"]
}
```

### self\AGENTS.md
```markdown
# Rules for every bot

- Check the connector before answering about any date or status older than 7 days.
- Write a memory line only for a decision, a fact that matters in a month, or "remember this".
- Never write secrets. Keep them in your password manager.
- Never copy anything from Self or a personal workspace into a team workspace.
- Short answers.
```

### self\me.md
```markdown
---
title: me
type: me
tags: [profile]
---
# Me

- [fact] Role: Manager. (src: user, 2026-12-01)
- [preference] Short answers with tables. #style (src: user, 2026-12-01)
- [preference] Working hours 08:00 to 18:00. (src: user, 2026-12-01)
- [fact] Ticket system token: kept in the password manager.
```

### workspaces\alpha\memory.md
```markdown
---
title: Alpha
type: memory
tags: [alpha]
---
# Alpha memory

## Decisions
- [decision] Deliver two sessions, not four, budget cut. #budget [[Initiative one]] (src: mail:M004, 2026-12-18)
- [decision] Review meeting moved to 21 Jan, room conflict. #schedule [[Initiative one]] (src: mail:M009, 2026-12-22)

## Facts
- [fact] [[Person X]] is sponsor, Head of Operations. #people (src: meeting:K201, 2026-11-30)
- [fact] Pricing agreed for next year. #pricing [sensitive] (src: file:F310, 2026-12-05)
- [risk] Venue capacity may limit the second session. [[Initiative one]] (src: chat:C01/17348, 2026-12-12)

## Moved
- Initiative one details: [[Initiative one#memory]]

## Relations
- owned_by [[me]]
- has_initiative [[Initiative one]]
- has_initiative [[Initiative two]]
```

### workspaces\alpha\Initiatives\initiative-one\brief.md
```markdown
---
title: Initiative one
type: brief
tags: [training, q1]
aliases: [init-one]
---
# Initiative one

- [goal] Two hands-on sessions for 40 people.
- [status] Content 80 percent done. (2026-12-22)
- [next] Dry run with [[Person X]] on 14 Jan.

## Links
- deck file:F101, plan file:F102, tracker ticket:T-12

## Relations
- part_of [[Alpha]]
- sponsored_by [[Person X]]
- depends_on [[Initiative two]]
- uses [[session-prep]]
```

### workspaces\alpha\AI-Toolkit\skills\session-prep\generic\SKILL.md
```markdown
---
name: session-prep
title: session-prep
type: skill
description: Prepare a session pack from the plan and recent feedback.
tags: [sessions]
written_by: bot-alpha
updated: 2026-12-20
---
1. Run `atlas search --related "<initiative>" --depth 1` to load the brief and its linked lines.
2. Open the plan file from the brief's Links section.
3. Check mail and chat for feedback since the last session.
4. Build agenda, exercises, and a one-page pre-read.

## Relations
- used_by [[Initiative one]]
```

### workspaces\alpha\Archive\history.md
```markdown
---
title: Alpha history
type: history
---
# History

- 2026-12-10 to 2026-12-22 | memory.md | [decision] Review meeting on 14 Jan. [[Initiative one]] (src: mail:M001) | superseded_by mail:M009
- 2026-11-01 to 2026-12-18 | memory.md | [decision] Four sessions planned. [[Initiative one]] (src: meeting:K150) | superseded_by mail:M004
- 2026-12-01 to 2026-12-15 | AGENTS.md | Always answer in bullet points. | replaced by user
- 2026-12-21 | dream clean | duplicate removed: [fact] [[Person X]] is sponsor.
```

### What the index holds for these files (from `atlas.db`)

| Table | Sample rows |
|---|---|
| `links` | memory.md, line 2, `relates_to`, "Initiative one", brief.md |
| | brief.md, Relations, `sponsored_by`, "Person X", null (no page) |
| | brief.md, Relations, `depends_on`, "Initiative two", Initiatives\initiative-two\brief.md |
| `tags` | `budget` memory.md line 1; `training` brief.md front matter |

`atlas search --backlinks "Person X"` returns the sponsor fact in memory.md, the `[next]` line and the relation in brief.md, and the old line in history.md if asked with `--past`, with no page for Person X anywhere.

### workspaces\alpha\.atlas\ledger.md
```markdown
- mail:M009 2026-12-22 bot-alpha
- chat:C01/1734860000.1234 2026-12-22 bot-main
```

### logs\dream-2026-12-22.log
```
02:00:01 lock alpha, beta, self (team-one locked by another machine, skipped)
02:00:03 index: 6 files changed
02:00:04 scan: 1 secret reported (alpha\Projects\notes.md:14, kind: token), 1 sensitive tag added
02:00:05 clean: 2 duplicates, 1 conflict copy merged
02:00:05 links and tags: 2 links added, 1 tag merged
02:00:05 overflow: none
02:00:06 done, unlocked
```

---

## 12. Worked example: one day

1. 09:20 bot-alpha starts: `atlas fetch --ws alpha` returns AGENTS.md (Self then alpha), me.md, memory.md (about 40 lines), the map and the AI Toolkit counts.
2. You ask "when is the review meeting?" The line is 12 days old, past the 7-day limit, so the bot checks mail. `atlas admin ledger mail:M009` says it is new, so the bot reads it, finds the new date, runs `atlas update` (previous copy kept), and records the read with `--record`.
3. 10:05 another bot in the same workspace runs its mail ingest. The ledger marks `mail:M009` as seen, so it skips that message.
4. 11:00 you paste a token and say "remember this". `atlas add` blocks it. The bot writes "Ticket system token: in the password manager" to me.md instead.
5. Later, `atlas admin dream` runs (by hand or from your schedule). It indexes, scans, cleans, fixes links and tags, and moves overflow. Memory is shorter, nothing is lost, and nothing waits for you.

---

## 13. How we build it

Atlas is one Python CLI that does all the work, with a skill and an MCP server on top.

### 13.1 Plugin layout

```
atlas\                                the repo is the plugin
+-- .claude-plugin\plugin.json        plugin manifest (name, version, skills, MCP)
+-- .mcp.json                         starts the MCP server: python3 skills/atlas/scripts/atlas.py mcp
+-- skills\atlas\
|   +-- SKILL.md                      under 250 lines: which tool, first run, flows, rules, gotchas
|   +-- references\
|   |   +-- formats.md                line, front matter, relation formats (loaded when writing)
|   |   +-- commands.md               full CLI reference (loaded when needed)
|   +-- scripts\
|       +-- atlas.py                  runs the CLI from the skill with no install
|       +-- atlas_cli\                Python package, standard library only
|           +-- cli.py                every command, argument parsing, JSON or text output
|           +-- config.py             errors, config.json, atlas.json, team workspace.json
|           +-- files.py              front matter, lines, history
|           +-- index.py              atlas.db: schema, freshness, FTS5, search order
|           +-- memory.py             setup, workspaces, fetch, add, update, delete, search, archive, links
|           +-- scan.py               secret and sensitive checks
|           +-- dream.py              dreaming steps, undo
|           +-- mcp_server.py         MCP over stdio, calls the same functions as the CLI
|           +-- templates\            AGENTS.md, me.md, notes\ (memory, project, area, person, event, topic)
+-- tests\                            one test file per module, plus the sample workspace from section 11
+-- pyproject.toml                    pip install . gives the same CLI as the `atlas` command
```

Build rules: cross-platform Python only (no shell scripts), started with `sys.executable`, no fixed system paths, no third-party packages. The CLI runs two ways with the same code: from the skill (`python <skill>/scripts/atlas.py ...`, no install) or installed (`atlas ...`).

### 13.2 How the skill works

```yaml
---
name: atlas
description: >
  Context engine. Shared long-term memory for all AI tools, kept as plain Markdown files
  with a local search index. Read and write memory files, search them, keep them tidy.
  Trigger on: "set up my context", "set up atlas", "new workspace", "remember that",
  "record decision", "what do we know about", "search atlas", "what is related to",
  "atlas status", "undo last cleanup", "atlas remember", "atlas find", "atlas search",
  "tell the team", "share with the team", or any request that starts with "atlas".
allowed-tools: Bash(atlas *), Bash(python3 *), Bash(python *), Bash(py *), Bash(obsidian *), Read
---
```

| SKILL.md section | Content |
|---|---|
| Which tool | Checks once per session whether the Obsidian app is running with the root as a vault. If yes, uses the Obsidian CLI only for read, new file, append, text search and links. Always uses `atlas` for update, delete, session start, `--past`, `--related`, archive, dream and undo, and runs `atlas admin scan` after any Obsidian write. |
| First run | `atlas admin status --json`. Not set up: ask for one folder, run `atlas create --root <dir>`, then fill Self: `atlas admin init` reads what other AI tools already hold, the skill drafts `me.md` and `AGENTS.md`, and saves only after the user says yes. Show the menu once, then continue. A new workspace is filled the same way after one question about its purpose. |
| Session start | `atlas fetch --ws <name>` with no path, then follow the AGENTS.md it returns |
| Flows | A routing table (which file a line goes to: Self `me.md`, Self `AGENTS.md`, a personal workspace, Self `memory.md`, or the paired team only when the user says "team"), and one CLI call per request |
| Short form | "atlas <word>" maps to one tool each, for example "atlas remember", "atlas find", "atlas related", "atlas clean up", "atlas undo". A test fails if any tool has no phrase. |
| Session end | The capture question from section 3.1: decision, correction, preference, or nothing |
| Reading connectors | Before ingesting, `atlas admin ledger <refs>`; process only `new`; after, `--record --by <bot>` |
| Rules | The memory bar, connector first, sources, never write secrets, sensitive and team guard, links and tags, never open `atlas.db` by hand, nothing old is deleted, workspaces stay apart |
| Gotchas | Empty until real use fills it in |

The MCP server exposes the same operations as 26 tools: `atlas_fetch`, `atlas_create`, `atlas_add`, `atlas_update`, `atlas_delete`, `atlas_search`, `atlas_archive`, `atlas_ai_discover`, `atlas_ai_register`, `atlas_ai_list`, `atlas_ai_migrate`, `atlas_ai_install`, `atlas_admin_status`, `atlas_admin_move_skills`, `atlas_admin_init`, `atlas_admin_pair`, `atlas_admin_repo`, `atlas_admin_hook`, `atlas_admin_git`, `atlas_admin_capture`, `atlas_admin_capture_folder`, `atlas_admin_ledger`, `atlas_admin_dream`, `atlas_admin_undo`, `atlas_admin_index`, `atlas_admin_scan`. Tools without a skill system get the same behavior, and the rules travel in `AGENTS.md`. The team guard and the secret block run inside the CLI and MCP server, so they hold for every tool.

### 13.3 How the skill works with the files and `atlas.db`

**Three rules the skill follows**

1. **The skill never opens `atlas.db` or edits memory files by hand.** Every read and write goes through the `atlas` CLI (or the same MCP tool). That keeps files, index, history and scan in step.
2. **Writes go to the files first, then to the index.** The CLI writes the Markdown file, moves any old line to `history.md`, then updates the affected rows in `atlas.db` in the same call. If the index update fails, the file is still correct and the next command reindexes it.
3. **Reads go to the index first, then to the files.** The CLI checks freshness, searches `atlas.db`, and rechecks each hit against its file before returning it. If `atlas.db` is missing, it is rebuilt from the files first.

**Each skill flow, end to end**

| Flow (user says) | Skill calls | Files | `atlas.db` |
|---|---|---|---|
| First run: "set up my context" | `atlas admin status --json`, then `atlas create --root <dir>` | Creates Self and fixed files | Creates the db and all tables, indexes Self |
| "New workspace alpha" | `atlas create alpha --bot bot-alpha` | Creates the 4 fixed items and the `atlas.json` folders, adds the workspace to `atlas.json` | Adds a `workspaces` row, indexes the new files |
| Session start | `atlas fetch --ws alpha --json` | Reads AGENTS.md (Self, then alpha), me.md, memory.md, map, AI Toolkit counts, paired team | Freshness check first |
| "What do we know about pricing" | `atlas search "pricing" --ws alpha --json` | Each hit rechecked against its file | FTS5 query on `text_fts`, limited to the levels this workspace can see; sensitive lines left out unless `--sensitive` |
| "What is related to Initiative one" | `atlas search --related "Initiative one" --depth 1 --json` | Returns the linked lines and file paths | Recursive query over `links`, joined to `lines` |
| "Remember we chose option B" | `atlas add memory.md --text "- [decision] ... (src: <ref>, <date>)" --ws alpha` | Scan, then line added to `memory.md` | New `lines` row, plus its `tags` and `links` rows |
| Newer source changes a fact | `atlas fetch memory.md`, then `atlas update memory.md --text "<full new content>"` | Previous copy to `Archive\versions\`, change logged in `history.md` | File reindexed |
| Before and after reading a connector | `atlas admin ledger <refs> --json`, then `--record --by <bot>` | `.atlas\ledger.md` gets one line per item read | None |
| "Tell the team ..." | `atlas add memory.md --ws <paired team> --text "..."` | Written, or blocked with `team_sensitive` and kept in the personal workspace | New rows only if written |
| User pastes a token | `atlas add` (blocked) | Nothing written | Nothing stored |
| Session end, correction found | `atlas add AGENTS.md --text "- Never ..."` | Rule appended | `lines` row with category `rule` |
| "Atlas status" | `atlas admin status --json` | None | Reads `workspaces`, `files` and the last dreaming run |
| "Undo last cleanup" | `atlas admin undo <date>` | Lines restored from `history.md` | Affected rows reindexed |

**Why the db makes the skill cheaper.** The skill never loads whole folders. It loads AGENTS.md, me.md and memory.md (about 200 lines), then pulls only what a question needs with `search` or `related`. Every CLI answer comes as short JSON (file, line, text, source, date, links), so the AI reads a few lines instead of whole files.

**What lives where**

| Data | Truth | In `atlas.db` |
|---|---|---|
| Facts, decisions, rules, preferences | Markdown files | `lines`, `text_fts` |
| Tags and links | Markdown files | `tags`, `links` |
| Old versions and dream removals | `Archive\versions\`, `Archive\deleted\`, `Archive\history.md` | Searched only with `--past` |
| Connector reads | `.atlas\ledger.md` | Not indexed |
| Usage | Not in files | `hits` (reserved, not filled yet) |
| Secrets | Not stored in v1 | Never |

### 13.4 What is built (0.3.0)

| Area | Status |
|---|---|
| Core files: `create`, `fetch`, `add`, `update`, `delete`, `archive`, templates, `atlas.json` | Built |
| Index: `atlas.db`, freshness, FTS5, tags, links, `--related`, `--backlinks`, `--history` | Built |
| Safety: secret block, `[sensitive]` tags, scan, team guard with `--share` | Built |
| Ledger: `.atlas\ledger.md`, `admin ledger` | Built |
| Dreaming: all steps (section 9), `--dry-run`, `undo`, `undo --line` | Built |
| Memory lines: safe repeats, `similar`, `update --settle`, `add --preview` with link and tag hints | Built |
| AI Toolkit: `atlas ai discover`, `register`, `list`, `migrate`, `install`, `admin move-skills` | Built |
| Coding workspaces (`--coding`, `admin repo`) and the opt-in session-start hook (`admin hook`) | Built |
| Fill a level: `admin init` reads Claude Code, Codex, Gemini CLI, opencode and Windsurf context | Built |
| Pairing: `admin pair`, `create --pair` | Built |
| Git history: `admin git` (opt in, local only) | Built (0.6.0) |
| Skill, MCP server (26 tools), plugin manifest and marketplace entry | Built |
| Runs on Windows, macOS and Linux (Python 3.10+) | Built, tested in CI |

### 13.5 Not built yet

| Item | Note |
|---|---|
| Secret store | OS keychain for personal, `age` for teams, `secret:<name>` references |
| Search fallback | ripgrep or file walk if SQLite cannot be used; SQLite ships with Python, so this is rarely needed |
| Usage ranking | Fill `hits` and rank search by use |
| Worktree clean-up | Dreaming lists old git worktrees of linked code; a command removes the safe ones after a yes |
| Archive on done | Dreaming moving finished initiatives to Archive |
| Vectors | A local embedding model only, added as a column in `atlas.db` |

### 13.6 Testing

- **Unit tests** per module, run against temporary folders.
- **Fixture:** the sample records in section 11, used as a golden workspace.
- **Guard tests:** dreaming never loses a line without writing it to history, and `undo` restores exactly what a run moved.
- **Skill tests:** every CLI tool has an "atlas <word>" phrase in SKILL.md; trigger phrases fire the skill, and the first-run flow asks for exactly one path.
- **Cross-platform:** CI runs on Windows, macOS and Linux.
- **Files:** one test file per module (`test_cli`, `test_config`, `test_files`, `test_index`, `test_memory`, `test_scan`, `test_dream`, `test_skill`).

---

## 14. Open items

- Confirm that workspace bots read `self\me.md` (assumed yes, `me.md` only, controlled by `reads_self`).
- Relation words: start free, and add a suggested list to `AGENTS.md` if they drift.
