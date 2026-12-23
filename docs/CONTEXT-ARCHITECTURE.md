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
- **Never reads twice.** If one tool already read an email or file, the others reuse that summary.
- **Trusts the source.** Your connectors stay the truth. When a newer email changes a fact, the memory updates and the old version goes to Archive.
- **Learns from corrections.** Correct a bot once, and it becomes a rule every bot follows.
- **Looks after itself.** When it dreams, it cleans, shortens and links your memory. Nothing is lost and there's nothing to approve.
- **Keeps secrets safe.** Secrets are stored encrypted and sensitive lines are flagged.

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
| **CLI (`atlas`)** | Search and manage from any terminal, fast. Search order: SQLite cache, then Obsidian CLI, then ripgrep, then a plain file walk. |
| **MCP server** | Any AI tool can use it |
| **Skill** | Just ask: "remember this", "what do we know about X" |
| **Dreaming** (`atlas admin dream`) | Automatic cleanup, whenever you run or schedule it |

### Get started in three steps

```powershell
pipx install atlas-context
atlas create --root <dir>
atlas create my-workspace
```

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
6. Secrets are never stored in plain text. Sensitive content is flagged.
7. Obsidian is optional. Everything works without it.
8. Every file carries links and tags. Links are how a bot moves from one fact to the related ones without loading everything.

---

## 1. Three levels

| Level | What it is | Who uses it | Sees |
|---|---|---|---|
| **Self** | You, everything. Consolidates and links all levels. | You and your main assistant | Self plus every workspace |
| **Workspace** | One area of your work. Each is given to one bot. Add as many as you like. | That one bot | Itself, plus `self\me.md`, `self\AGENTS.md` and `self\Skills\` |
| **Team workspace** | Shared with others on a shared drive. | Everyone's bots on that team | Itself, plus `self\AGENTS.md` and `self\Skills\` (rules and methods only, never `me.md` or `memory.md`) |

Visibility goes downward only. A workspace cannot read Self's `memory.md` or another workspace. The only Self files it reads are `me.md`, `AGENTS.md` and `Skills\`. Nothing from Self or a personal workspace is ever written into a team workspace.

A workspace and a team workspace have the same layout. One setting, `type: personal` or `type: team`, is the only difference.

---

## 2. Folder structure

Legend: **[FIXED]** must exist. **[NAMED]** optional, but if used it has this name. **[FREE]** any layout you like, grows without limit.

```
<root>\                                       any synced folder
|
+-- self\                                     LEVEL 1: SELF
|   +-- workspaces.json          [FIXED]  list of all workspaces and where they live
|   +-- AGENTS.md                [FIXED]  rules for every bot, everywhere
|   +-- me.md                    [FIXED]  facts about you and your preferences
|   +-- memory.md                [FIXED]  key facts and decisions across all work
|   +-- Skills\                  [NAMED]  methods that apply everywhere
|   |   +-- weekly-status\SKILL.md
|   +-- Areas\ Resources\ ...    [FREE]
|   +-- Archive\                 [FIXED]
|   |   +-- history.md           [FIXED]  every replaced or removed line
|   |   +-- <finished things moved here whole>
|   +-- .atlas\                    [FIXED]
|       +-- ledger\<person>.jsonl         connector items already read
|       +-- secrets\                      encrypted shared secrets (if any)
|       +-- lock                          present only while dreaming runs
|
+-- workspaces\
|   +-- alpha\                                LEVEL 2: WORKSPACE (bot: bot-alpha)
|   |   +-- workspace.json       [FIXED]  name, type, bot, settings
|   |   +-- AGENTS.md            [FIXED]  rules for this bot
|   |   +-- memory.md            [FIXED]  key facts and decisions here
|   |   +-- Skills\              [NAMED]  methods this bot wrote
|   |   +-- Initiatives\         [NAMED]
|   |   |   +-- initiative-one\
|   |   |   |   +-- brief.md     [NAMED]  goal, status, next (about 20 lines)
|   |   |   |   +-- memory.md             overflow lines for this initiative only
|   |   |   |   +-- <any files>  [FREE]
|   |   +-- Areas\ Resources\    [FREE]
|   |   +-- Archive\             [FIXED]
|   |   |   +-- history.md       [FIXED]
|   |   +-- .atlas\                [FIXED]  ledger\, secrets\, lock
|   |
|   +-- beta\ ...                             another workspace, same fixed elements
|
+-- teams\
    +-- team-one\                             LEVEL 3: TEAM WORKSPACE (shared drive)
        +-- workspace.json       [FIXED]  type: team, members
        +-- AGENTS.md            [FIXED]  rules for everyone's bots
        +-- memory.md            [FIXED]
        +-- Skills\  Initiatives\  ...
        +-- Archive\history.md   [FIXED]
        +-- .atlas\                [FIXED]
            +-- ledger\member-a.jsonl     one ledger file per member, no write conflicts
            +-- ledger\member-b.jsonl

<local app data>\atlas\                         LOCAL ONLY, never synced
+-- atlas.db                                    SQLite cache for all levels
+-- config.json                               machine settings (paths, optional AI command)
+-- logs\dream-<date>.log                     what dreaming did
```

Team workspaces can live on a different drive. `self\workspaces.json` records each path, so the levels stay linked wherever they are.

**What is fixed in every workspace (5 items):** `workspace.json`, `AGENTS.md`, `memory.md`, `Archive\history.md`, `.atlas\`. Everything else is free.

---

## 3. What goes where

| File | Holds | Test |
|---|---|---|
| `AGENTS.md` | Rules the bot must follow | "Always" or "never" |
| `me.md` | Facts about you | True about you, not the work |
| `memory.md` | Key facts and decisions about the work | Matters in a month, and not quick to find in a connector |
| `brief.md` | One initiative: goal, status, next, links | Current state, replaced not appended |
| `Skills\<name>\SKILL.md` | Step-by-step method for a repeated task | "How to do X" |
| `Archive\history.md` | Every replaced or removed line, with date and source | Anything old |
| Connectors | Messages, chats, meetings, files | Everything else stays there |

**Bar for writing a memory line:** a decision was made, or a fact will matter in a month and cannot be found quickly in a connector, or you say "remember this". Otherwise nothing is written; the ledger just records that the item was read.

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

**When capture happens:** at session end (a `Stop` hook where the tool supports one, or an `AGENTS.md` rule otherwise), the bot asks itself one question: "Did this session produce a decision, a correction, or a preference that meets the bar?" If yes, it calls `atlas add` with the right category and file. If no, nothing is written. A replaced rule or preference goes to `history.md` as usual.

This differs from tools that record every tool call as an observation (for example claude-mem: hooks on each tool use, an AI worker that writes typed observations such as `decision`, `bugfix`, `discovery`, and SQLite with FTS5). That design captures more and costs more. Here, only lines that meet the bar are kept, and the connectors plus the ledger cover everything else.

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
| Category | `[decision]`, `[fact]`, `[risk]`, `[preference]`, `[status]`, or any word | Filter by kind ("all decisions in alpha") |
| Tag | `#word` | Group across files and levels |
| Link | `[[Title]]` or `[[Title#Heading]]` | Connect to another file, heading, or thing |
| Source | `(src: <ref>, <date>)` | Where the fact came from and when |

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

**5. Rules**

- Links resolve by `title` or `aliases`, not by path. Moving a file or archiving it never breaks a link.
- Links stay inside the level's visibility: a workspace may link to `[[me]]` in Self, never to another workspace. A team workspace links only inside itself.
- A link to an archived file still resolves and is shown as archived.
- `history.md` keeps the links of the old line, so the past stays connected.

---

## 4. How memory stays small

| Event | What happens |
|---|---|
| A fact changes | The line is replaced. The old line goes to `Archive\history.md` with its source and an "until" date. |
| `memory.md` passes 150 lines | Dreaming moves the largest subject's lines into that subject's folder (for example `Initiatives\initiative-one\memory.md`) and leaves one pointer line. |
| An initiative finishes | `atlas archive` moves the folder whole into `Archive\`. Dreaming also does this for initiatives marked done. |
| `me.md` or `AGENTS.md` changes | Same rule. Old line to `history.md`. |
| A day happens | No daily file. Decisions go to `memory.md`, progress to the initiative's `brief.md` Status and Next lines, methods to `Skills\`. |

Archive is never loaded at session start and is skipped by default search. It is searched when you ask about the past (`atlas search --past`).

---

## 5. Connector first, and the ledger

1. Before answering about a fact that has a date or status, the bot checks the live connector if the memory line is older than its limit: **7 days** for dates and status, **90 days** for roles and people.
2. If the connector disagrees, the connector wins. The memory line is replaced and the old one goes to `history.md`.
3. Before reading a connector item, the bot runs `atlas admin seen <ref>`. If it was already read and unchanged, it uses the stored summary and does not read it again. This saves tokens across every tool.
4. After reading, the bot runs `atlas admin record <ref>` with a one-line summary.

**Source ref format:** `<connector>:<id>`, for example `mail:<id>`, `chat:<channel>/<ts>`, `meeting:<id>`, `file:<id>`, `ticket:<key>`, `cal:<id>`. Each connector plugin picks its own prefix.

**Superseding example:** memory says "Review meeting on 14 Jan (src: mail:M001, 2026-12-10)". A new message moves it to 21 Jan. The bot reads it, replaces the line with "Review meeting moved to 21 Jan, room conflict (src: mail:M009, 2026-12-22)", and the old line goes to `history.md` with `until: 2026-12-22`.

---

## 6. Secrets and sensitive content

### 6.1 Two classes

| Class | Examples | Rule |
|---|---|---|
| **Secret** | API keys, tokens, passwords, private keys, connection strings, card numbers, government IDs | Never written to any Markdown file, ledger, history or `atlas.db`. Stored encrypted. Markdown holds only a reference: `secret:<name>`. |
| **Sensitive** | Compensation, health, personal contact details, HR, legal, confidential figures | Allowed in Markdown, but tagged `[sensitive]`. Restricted as below. |

### 6.2 Where secrets are stored

| Scope | Store | Encryption |
|---|---|---|
| Personal (Self and personal workspaces) | OS keychain: Windows Credential Manager, macOS Keychain, Linux Secret Service | Done by the OS, tied to your login |
| Team workspace | `.atlas\secrets\<name>.age` on the shared drive | `age` encryption to each member's public key, listed in `workspace.json`. Removing a member means re-encrypting. |

Commands: `atlas admin secret set <name>`, `atlas admin secret get <name>`, `atlas admin secret list`, `atlas admin secret rm <name>`. A bot that needs the value calls `atlas admin secret get` at run time; the value is never written into a file or a log.

### 6.3 Detection: `atlas admin scan`

Runs on every write (`remember`, `replace`, `record`) and during dreaming over all files.

| Check | Detects |
|---|---|
| Pattern rules | Common key and token prefixes, `-----BEGIN ... PRIVATE KEY-----` blocks, JWTs, `password=`, connection strings, card numbers that pass the Luhn check, national ID patterns |
| Entropy | Long random-looking strings (over 20 chars, high entropy) |
| Sensitive words | A list in `AGENTS.md` and `workspace.json` that you set |

| Found on | Secret | Sensitive |
|---|---|---|
| Write | **Blocked.** The write fails: store it with `atlas admin secret set`, then write `secret:<name>`. | Written, tag `[sensitive]` added automatically. |
| Scan during dreaming | Value moved into the keychain under a generated name (`secret:auto-0001`), line rewritten to use the reference. Never copied to `history.md`. Noted in the log. | Missing tag added. |

### 6.4 What `[sensitive]` changes

- Not indexed into `text_fts`. Found only by `atlas search --sensitive` on the local machine.
- Not loaded at session start unless the workspace `AGENTS.md` says so.
- Never copied into Self or into a team workspace.
- Logged by line id only, never by text.
- Kept in `history.md` with the tag, so it stays restricted after it is replaced.
- A whole file can be marked with front matter `sensitive: true`.

### 6.5 Storage protection

- `atlas.db` lives in local app data, protected by your OS profile, never synced. It holds no secrets. Sensitive lines are kept in its `lines` table only, never in `text_fts`, so `--sensitive` search works on this machine.
- Ledger summaries go through `atlas admin scan` before they are saved.
- Optional: full-disk encryption (BitLocker or FileVault).

---

## 7. SQLite cache (`atlas.db`)

One file per machine. Indexes Self plus every workspace in `self\workspaces.json`. Every row carries its level: `me`, the workspace name, or `team:<name>`.

| Table | Columns |
|---|---|
| `workspaces` | name, type, path, bot, last_indexed |
| `files` | path, workspace, title, type, aliases, modified, size, hash, archived, sensitive |
| `lines` | file, workspace, category, text, date, src, state (`current` or `past`), sensitive |
| `tags` | tag, file, line_id (null for front matter tags) |
| `links` | from_file, from_line, relation, target_name, target_file (null if no page), workspace |
| `text_fts` | FTS5 over file text and current lines, excluding sensitive |
| `ledger` | ref, workspace, person, modified, hash, read_at, read_by, summary |
| `hits` | line_id, used_at (how often a line is used) |

**Freshness:** before each search, compare each file's modified time and size with the cache and reindex only what changed. Each hit is rechecked against its file before it is returned. Delete `atlas.db` and it rebuilds on the next command.

**Following links:** `atlas search --related <name> --depth 2` walks `links` with a recursive SQL query and returns the connected lines, so a bot loads only what is related. Search results can be expanded one hop the same way. No graph database is needed.

**Search order:** SQLite, then Obsidian CLI if installed, then ripgrep, then a plain file walk. The result says which method answered. Synced folders must be kept available offline so search reads local files.

---

## 8. The `atlas` plugin

A Python package, standard library only (plus the optional `age` binary for team secrets). The CLI and the MCP server expose the same operations.

| Command | Does |
|---|---|
| `atlas create --root <dir>` | Creates Self, writes fixed files, creates `atlas.db` |
| `atlas create <name> --type personal\|team --bot <bot> --path <dir>` | Creates a workspace with its fixed elements and adds it to `workspaces.json` |
| `atlas fetch [--ws <name>]` | Returns what a bot loads at start: AGENTS.md (Self then workspace), me.md, memory.md, Skills list |
| `atlas search <text> [--ws] [--past] [--sensitive] [--tag <t>] [--category <c>]` | Searches using the order above |
| `atlas search --related <name> [--depth 2] [--relation <r>]` | Lines and files linked to a thing, following links |
| `atlas search --backlinks <name>` | Everything that links to a thing |
| `atlas search --tags [--ws]` | Tags in use and their counts |
| `atlas add <text> --src <ref> [--ws <name>] [--file <name>]` | Adds a line to memory.md, or to another file such as AGENTS.md or me.md (scan runs first) |
| `atlas update <old> <new> --src <ref>` | Replaces a line, old line to `history.md` |
| `atlas delete <text>` | Moves a line to `history.md` |
| `atlas admin seen <ref>` / `atlas admin record <ref> --summary` | Ledger check and write |
| `atlas archive <path>` | Moves a finished folder to `Archive\` |
| `atlas admin secret set\|get\|list\|rm <name>` | Encrypted secret store |
| `atlas admin scan` | Finds and fixes secrets and sensitive content |
| `atlas admin index` | Reindexes changed files |
| `atlas admin dream [--ws <name>] [--no-consolidate] [--dry-run]` | Runs every dreaming step (section 9) |
| `atlas admin undo <date>` | Restores lines dreaming moved to `history.md` on that date |
| `atlas admin status` | Workspaces, sizes, last dreaming run, flags |

---

## 9. Dreaming

`atlas admin dream` runs for Self and every workspace that machine can reach. Run it by hand or let a scheduler trigger it (see Running dreaming). Every step applies on its own. There is no review or approval step. Nothing is lost: anything removed or replaced goes to `Archive\history.md`, and `atlas admin undo <date>` brings it back.

| # | Step | Result |
|---|---|---|
| 1 | **Lock** | Writes `.atlas\lock` (machine, time). If a fresh lock from another machine exists, skips that workspace. A lock older than 3 hours is treated as dead. |
| 2 | **Index** | Reindexes changed files into `atlas.db` |
| 3 | **Scan** | Secrets moved to the keychain, sensitive tags added (section 6.3) |
| 4 | **Clean** | Removes exact duplicate lines, merges sync conflict copies (`memory (1).md`, `*-conflict-*.md`) into the main file, moves ledger rows older than 180 days to `Archive\ledger-<year>.jsonl` |
| 4b | **Links and tags** | Adds missing front matter, turns plain mentions of an existing title or alias into `[[links]]`, merges tag spellings (`#Budget`, `#budgets` to `#budget`), lists links that point across levels in the log and removes them |
| 5 | **Overflow** | A file over its limit (`memory.md` 150, `brief.md` 30, `me.md` 80) has its largest subject moved into that subject's folder, with a pointer line left behind |
| 6 | **Stale mark** | Lines past their limit (7 or 90 days) get a `[recheck]` tag, so the next bot that uses the line checks the connector first |
| 7 | **Consolidate** (optional) | AI step, see below |
| 8 | **Log and unlock** | Writes `logs\dream-<date>.log` and removes the lock |

Steps 1 to 6 are plain scripts and need no AI.

### Consolidate step (optional, applied directly)

The purpose is to keep memory short without losing context. It is off if no AI command is set in `config.json` (`ai_cmd`, any CLI model or a local model), or with `--no-consolidate`.

Input: the current `memory.md` and `brief.md` files, today's ledger summaries, and `hits` counts.

It may do only these things, and applies them directly:

| Action | Example |
|---|---|
| Merge | Two lines that say the same thing become one, keeping both sources, tags and links |
| Link | Adds a missing `[[link]]` or relation where a line clearly refers to a known thing |
| Rewrite shorter | A long line becomes one clear line, same facts |
| Replace | A newer ledger summary contradicts a line; the newer source wins |
| Retire | A line not used in 90 days and marked done moves to `history.md` |
| Update brief | Status and Next lines refreshed from today's ledger summaries |
| Archive | An initiative marked done with no change in 60 days moves to `Archive\` |

**Guards, so no context is lost:**
- Every removed or rewritten line is written to `history.md` first.
- It may not remove more than 25 percent of any file in one run.
- It never adds new facts that are not in a file or a ledger summary.
- It never touches `AGENTS.md`, `[sensitive]` lines, or `secret:` references.
- It never copies anything across levels.
- If the result fails a check (line count, scan, guards), the run is discarded and the files stay as they were.

### Running dreaming

Atlas does not schedule itself. Run `atlas admin dream` whenever you like, or have something else trigger it, for example a Claude Code routine (a scheduled task), Windows Task Scheduler, or cron. Two optional examples:

```powershell
schtasks /Create /TN "atlas-dream" /SC DAILY /ST 02:00 /TR "pythonw.exe -m atlas_cli admin dream" /F
```

```
0 2 * * * python3 -m atlas_cli admin dream
```

A team workspace can set `dream_runner` in its `workspace.json`. If it is set, only that member's machine dreams for the team. If it is empty, whichever machine gets the lock first runs it.

---

## 10. Setup steps

1. Install the `atlas` package.
2. `atlas create --root <dir>`. Creates Self and `atlas.db`.
3. Edit `self\me.md` and `self\AGENTS.md`.
4. Add a workspace: `atlas create alpha --type personal --bot bot-alpha`.
5. Add a team workspace: `atlas create team-one --type team --path <shared dir> --members member-a,member-b`.
6. Point each bot at its workspace: add the `atlas` MCP server with `ATLAS_WORKSPACE=alpha`.
7. Keep synced folders available offline.
8. Optional: open the root folder as an Obsidian vault.

---

## 11. Sample records

### self\workspaces.json
```json
{
  "root": "<root>",
  "workspaces": [
    { "name": "alpha", "type": "personal", "path": "workspaces\\alpha", "bot": "bot-alpha" },
    { "name": "beta", "type": "personal", "path": "workspaces\\beta", "bot": "bot-beta" },
    { "name": "team-one", "type": "team", "path": "<shared dir>" }
  ]
}
```

### workspaces\alpha\workspace.json
```json
{
  "name": "alpha",
  "type": "personal",
  "bot": "bot-alpha",
  "reads_self": ["me.md"],
  "limits": { "memory_lines": 150, "brief_lines": 30 },
  "stale_days": { "status": 7, "roles": 90 },
  "sensitive_words": ["pricing", "margin", "salary"]
}
```

### teams\team-one\workspace.json
```json
{
  "name": "team-one",
  "type": "team",
  "members": [
    { "id": "member-a", "age_key": "age1aaaa...0001" },
    { "id": "member-b", "age_key": "age1bbbb...0002" }
  ],
  "dream_runner": "member-a"
}
```

### self\AGENTS.md
```markdown
# Rules for every bot

- Check the connector before answering about any date or status older than 7 days, or any line tagged [recheck].
- Run `atlas admin seen` before reading a connector item and `atlas admin record` after.
- Write a memory line only for a decision, a fact that matters in a month, or "remember this".
- Never write secrets. Use `atlas admin secret set` and write `secret:<name>`.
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
- [fact] Ticket system access: secret:ticket-token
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
- [risk] Venue capacity may limit the second session. [[Initiative one]] [recheck] (src: chat:C01/17348, 2026-12-12)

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

### workspaces\alpha\Skills\session-prep\SKILL.md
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
3. Check the ledger for feedback since the last session.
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
- 2026-12-21 | dream consolidate | merged 2 lines on session format into 1 (src: mail:M004, meeting:K150)
```

### What the index holds for these files (from `atlas.db`)

| Table | Sample rows |
|---|---|
| `links` | memory.md, line 2, `relates_to`, "Initiative one", brief.md |
| | brief.md, Relations, `sponsored_by`, "Person X", null (no page) |
| | brief.md, Relations, `depends_on`, "Initiative two", Initiatives\initiative-two\brief.md |
| `tags` | `budget` memory.md line 1; `training` brief.md front matter |

`atlas search --backlinks "Person X"` returns the sponsor fact in memory.md, the `[next]` line and the relation in brief.md, and the old line in history.md if asked with `--past`, with no page for Person X anywhere.

### workspaces\alpha\.atlas\ledger\member-a.jsonl
```json
{"ref":"mail:M009","modified":"2026-12-22T09:14:00Z","hash":"b41c9e","read_at":"2026-12-22T09:20:11Z","read_by":"bot-alpha","summary":"Person X moves review meeting to 21 Jan due to room conflict."}
{"ref":"chat:C01/1734860000.1234","modified":"2026-12-22T10:02:00Z","hash":"77ad10","read_at":"2026-12-22T10:05:40Z","read_by":"bot-main","summary":"Person Y shares an exercise idea, no decision."}
```

### logs\dream-2026-12-22.log
```
02:00:01 lock alpha, beta, self (team-one locked by another machine, skipped)
02:00:03 index: 6 files changed
02:00:04 scan: 1 secret moved to secret:auto-0001 (alpha\Resources\notes.md:14), 1 sensitive tag added
02:00:05 clean: 2 duplicates, 1 conflict copy merged
02:00:05 overflow: none
02:00:06 stale: 3 lines tagged [recheck]
02:00:20 consolidate alpha: 2 merged, 1 rewritten, brief.md status updated (removed 4 percent)
02:00:21 done, unlocked
```

---

## 12. Worked example: one day

1. 09:20 bot-alpha starts: `atlas fetch --ws alpha` returns AGENTS.md (Self then alpha), me.md, memory.md (about 40 lines), and the Skills list.
2. You ask "when is the review meeting?" The line is 12 days old, past the 7-day limit, so the bot checks mail. `atlas admin seen mail:M009` says not read. It reads the message, finds the new date, runs `atlas update` (old line to `history.md`), then `atlas admin record`.
3. 10:05 another tool reads a chat thread. `atlas admin seen` says bot-alpha already read it with no decision. It uses the summary and skips the read.
4. 11:00 you paste a token and say "remember this". `atlas add` blocks it and the bot runs `atlas admin secret set ticket-token`. me.md gets `secret:ticket-token`.
5. Later, `atlas admin dream` runs (by hand or from your schedule). It indexes, scans, cleans, tags stale lines, and consolidates. Memory is shorter, nothing is lost, and nothing waits for you.

---

## 13. How we build it

Atlas is one Python CLI that does all the work, with a skill and an MCP server on top.

### 13.1 Plugin layout

```
atlas-plugin\
+-- .claude-plugin\plugin.json        plugin manifest (name, version, skill, MCP)
+-- .mcp.json                         starts the MCP server: atlas mcp
+-- skills\atlas\
|   +-- SKILL.md                      under 250 lines: first run, menu, flows, rules, gotchas
|   +-- references\
|       +-- formats.md                line, front matter, relation formats (loaded when writing)
|       +-- commands.md               full CLI reference (loaded when needed)
+-- atlas_cli\                        Python package, standard library only
|   +-- __main__.py  cli.py           argument parsing, JSON or text output
|   +-- config.py                     workspaces.json, workspace.json, config.json
|   +-- files.py                      front matter, lines, replace, history
|   +-- index.py                      SQLite schema, freshness, FTS5
|   +-- links.py                      [[links]], #tags, relations, related, backlinks
|   +-- search.py                     the four-step search order
|   +-- ledger.py                     seen, record
|   +-- secrets.py  scan.py           keychain and age, pattern and entropy checks
|   +-- dream.py  consolidate.py      dreaming steps, guards, undo
|   +-- mcp_server.py                 MCP over stdio, calls the same functions as the CLI
+-- templates\                        AGENTS.md, me.md, memory.md, workspace.json, brief.md
+-- tests\                            unit tests plus the sample workspace from section 11
+-- pyproject.toml                    console script: atlas = atlas_cli.cli:main
```

Build rules: cross-platform Python only (no shell scripts), started with `sys.executable`, no fixed system paths, no third-party packages (the `age` binary is optional for team secrets).

### 13.2 How the skill works

```yaml
---
name: atlas
description: >
  Context engine. Shared long-term memory for all AI tools, in local Markdown with a
  SQLite index. Trigger on: "set up my context", "set up atlas", "new workspace",
  "remember that", "record decision", "what do we know about", "search atlas",
  "what is related to", "atlas admin status", "store this secret", "undo last cleanup".
allowed-tools: Bash(atlas *), Read
---
```

| SKILL.md section | Content |
|---|---|
| First run | Run `atlas admin status --json`. Not set up: ask for one folder, run `atlas create --root <dir>`, show the menu, then continue the request. Folder missing: ask for the new location. Ready: continue. |
| Session start | `atlas fetch --ws <name>` and follow the AGENTS.md it returns |
| Flows | remember, search, related, new workspace, secret, status, undo: each is one or two CLI calls |
| Session end | The capture question from section 3.1: decision, correction, preference, or nothing |
| Rules | The memory bar, connector first, `seen` before reading, never write secrets |
| Gotchas | Filled in as real use finds problems |

The MCP server exposes the same operations as tools (`atlas_search`, `atlas_remember`, `atlas_related`, and so on), so tools without a skill system get the same behavior. The rules travel in `AGENTS.md`.

### 13.3 How the skill works with the files and `atlas.db`

**Three rules the skill follows**

1. **The skill never opens `atlas.db` or edits memory files by hand.** Every read and write goes through the `atlas` CLI (or the same MCP tool). That keeps files, index, history and scan in step.
2. **Writes go to the files first, then to the index.** The CLI writes the Markdown file, moves any old line to `history.md`, then updates the affected rows in `atlas.db` in the same call. If the index update fails, the file is still correct and the next command reindexes it.
3. **Reads go to the index first, then to the files.** The CLI checks freshness, searches `atlas.db`, and rechecks each hit against its file before returning it. If `atlas.db` is missing, it falls back down the search order and rebuilds the index in the background.

**Each skill flow, end to end**

| Flow (user says) | Skill calls | Files | `atlas.db` |
|---|---|---|---|
| First run: "set up my context" | `atlas admin status --json`, then `atlas create --root <dir>` | Creates Self and fixed files | Creates the db and all tables, indexes Self |
| "New workspace alpha" | `atlas create alpha --bot bot-alpha` | Creates the 5 fixed items, adds to `workspaces.json` | Adds a `workspaces` row, indexes the new files |
| Session start | `atlas fetch --ws alpha --json` | Reads AGENTS.md (Self, then alpha), me.md, memory.md | Freshness check first; logs a `hits` row for each line loaded |
| "What do we know about pricing" | `atlas search "pricing" --ws alpha --json` | Each hit rechecked against its file | FTS5 query on `text_fts`, ranked by match, recency and `hits`; sensitive lines left out |
| "What is related to Initiative one" | `atlas search --related "Initiative one" --depth 1 --json` | Returns the linked lines and file paths | Recursive query over `links`, joined to `lines` |
| "Remember we chose option B" | `atlas add "[decision] ..." --src <ref> --ws alpha` | Scan, then line added to `memory.md` | New `lines` row, plus its `tags` and `links` rows |
| Newer source changes a fact | `atlas update "<old>" "<new>" --src <ref>` | Old line to `history.md`, new line written | Old row set to `state = past`, new row added |
| Before reading a connector item | `atlas admin seen <ref> --json` | None | Lookup in `ledger`: unread, changed, or read with summary |
| After reading it | `atlas admin record <ref> --summary "..."` | Line appended to `.atlas\ledger\<person>.jsonl` | `ledger` row added or updated |
| User pastes a token | `atlas admin secret set <name>` | Only `secret:<name>` in the file | Nothing stored; the value goes to the keychain |
| Session end, correction found | `atlas add "Never ..." --file AGENTS.md` | Rule added; any replaced rule to `history.md` | `lines` row with category `rule` |
| "Atlas status" | `atlas admin status --json` | None | Reads `workspaces`, `files` and the last dreaming run |
| "Undo last cleanup" | `atlas admin undo <date>` | Lines restored from `history.md` | Affected rows reindexed |

**Why the db makes the skill cheaper.** The skill never loads whole folders. It loads AGENTS.md, me.md and memory.md (about 200 lines), then pulls only what a question needs with `search` or `related`. Every CLI answer comes as short JSON (file, line, text, source, date, links), so the AI reads a few lines instead of whole files.

**What lives where**

| Data | Truth | In `atlas.db` |
|---|---|---|
| Facts, decisions, rules, preferences | Markdown files | `lines`, `text_fts` |
| Tags and links | Markdown files | `tags`, `links` |
| Old lines | `Archive\history.md` | `lines` with `state = past` |
| Connector reads | `.atlas\ledger\<person>.jsonl` | `ledger` |
| Usage | Not in files | `hits` only (lost on rebuild, which is fine) |
| Secrets | OS keychain or `.age` files | Never |

### 13.4 Build order

Each phase ships something usable and has its own tests.

| Phase | Delivers | Done when |
|---|---|---|
| 1. Core files | `setup`, `add`, `load`, `remember`, `replace`, `forget`, `history`, `status`, file walk search | A new user can set up and remember from the CLI |
| 2. Index and links | `atlas.db`, freshness checks, FTS5, tags, links, `related`, `backlinks`, full search order | Search under 100 ms on 5,000 files; deleting the db changes nothing but speed |
| 3. Ledger | `seen`, `record` | Two tools share reads with no repeat |
| 4. Secrets | `secret`, `scan`, write blocking, sensitive tags | No test secret pattern ever reaches a file or the db |
| 5. Dreaming | Steps 1 to 6 and 8, `undo` | Runs from the CLI on Windows and macOS; undo restores exactly |
| 6. Skill and MCP | SKILL.md, references, MCP server, plugin manifest | The same flows work from Claude and from one other MCP tool |
| 7. Consolidate | Optional AI step with all guards | Guard tests pass; a failed run leaves files untouched |

### 13.5 Testing

- **Unit tests** per module, run against temporary folders.
- **Fixture:** the sample records in section 11, used as a golden workspace.
- **Guard tests:** consolidate can never remove more than 25 percent of a file, never touches sensitive lines, and never loses a line without writing it to history.
- **Skill evals:** trigger phrases fire the skill, unrelated requests do not, and the first-run flow asks for exactly one path.
- **Cross-platform:** CI runs on Windows, macOS and Linux.

---

## 14. Open items

- Confirm that workspace bots read `self\me.md` (assumed yes, `me.md` only, controlled by `reads_self`).
- Vectors later: a local embedding model only, added as a column in `atlas.db`, same files.
- Relation words: start free, and add a suggested list to `AGENTS.md` if they drift.
