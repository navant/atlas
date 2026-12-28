# File format

Atlas memory is plain Markdown in a folder you own, and this page describes its layout, line format and rules.

Any editor, any AI tool and Obsidian can read these files. Write through `atlas` or your AI's Atlas tools, so the index, history and secret check stay right.

## Folder layout

```text
~/Memory/                        memory root (any synced folder)
├── atlas.json                   settings: folders, limits, places, workspaces, capture
├── .atlas/                      capture-map.json, capture-errors.log (capture hook only)
├── templates/                   one starting file per note type
│   ├── memory.md  project.md  area.md
│   └── person.md  event.md   topic.md
├── self/                        Self (optional)
│   ├── AGENTS.md                rules for every AI
│   ├── CLAUDE.md                "See AGENTS.md."
│   ├── me.md                    facts about you
│   ├── memory.md                key facts and decisions
│   ├── AI-Toolkit/              shared skills, rules, hooks...
│   ├── Archive/
│   │   ├── history.md
│   │   ├── versions/
│   │   └── deleted/
│   └── .atlas/
├── workspaces/
│   └── acme/                    a personal workspace
│       ├── AGENTS.md  CLAUDE.md  memory.md
│       ├── People/  Events/  Topics/  Projects/  (appear when used)
│       ├── Incoming/claude/  Incoming/claude-writes.md  (capture hook, opt in; codex/ and codex-writes.md for Codex)
│       ├── Archive/history.md
│       └── .atlas/ledger.md
└── teams/
    └── acme-team/               a team workspace (often on a shared drive instead)
        ├── workspace.json
        └── AGENTS.md  CLAUDE.md  memory.md  Archive/  .atlas/
```

`Incoming/` is where the opt-in capture hook saves what Claude writes: copies in `Incoming/claude/<date>-<name>.md` (front matter `type: capture`, `source` as a `file:///` link, `captured`, `session`, `tool`) and one line per other file in `Incoming/claude-writes.md`. See [Save what Claude writes](../guides/capture.md).

The local data folder (not synced) holds `config.json`, `atlas.db` and `logs/`. See [Configuration](configuration.md#configjson-and-local-data).

### Fixed items per level

| Item | Self | Personal workspace | Team workspace | Purpose |
|---|---|---|---|---|
| `AGENTS.md` | yes | yes | yes | Rules the AI must follow there |
| `CLAUDE.md` | yes | yes | yes | Points to `AGENTS.md` |
| `memory.md` | yes | yes | yes | Key facts and decisions |
| `Archive/history.md` | yes | yes | yes | Every replaced or removed line |
| `.atlas/` | yes | yes | yes | Lock and ledger. Leave it alone. |
| `me.md` | yes | no | no | Facts about you |
| `workspace.json` | no | no | yes | Team settings |

`AGENTS.md`, `CLAUDE.md`, `memory.md` and `me.md` at the top of a level cannot be deleted. Everything else is free layout.

### What each level can see

| Level | Sees |
|---|---|
| Self | Itself |
| Personal workspace | Itself, plus `self/me.md` (controlled by `reads_self`) and Self's AI Toolkit. Never Self's `memory.md` or another workspace. |
| Team workspace | Itself, plus `self/AGENTS.md` and Self's skills. Never `me.md` or `memory.md`. |

Nothing from Self or a personal workspace is ever written into a team workspace. Links across levels are removed by dreaming and logged.

### Where lines go

| Holds | File |
|---|---|
| Rules ("always", "never") | `AGENTS.md`, each ending `(learned <date>)` |
| Facts about you | `me.md` |
| Key facts and decisions about the work | `memory.md` |
| One initiative: goal, status, next, links (about 20 lines, replaced not appended) | `brief.md` |
| A repeated method | `AI-Toolkit/skills/<name>/<tool>/SKILL.md`, through `atlas ai register` |
| Every replaced or removed line | `Archive/history.md` |

## Front matter

Every file starts with YAML front matter.

```yaml
---
title: Web relaunch           # the link name: [[Web relaunch]] resolves here
type: project                 # memory, project, area, person, event, topic, me, agents, subject, or any word
tags: [acme, q1]
aliases: [relaunch, WR]       # other names that resolve here
description: Plan and status of the Acme web relaunch. Read before relaunch work.
---
```

| Key | Required | Meaning |
|---|---|---|
| `title` | yes | The name links resolve to. |
| `type` | yes | What the file is. `person`, `event`, `topic` mark pages. `subject` marks an overflow file. |
| `tags` | yes | Tags for the whole file. |
| `aliases` | yes | Other names that resolve to this file. |
| `description` | no | One line on what the file is and when to read it. Files with one appear in the session map. |
| `date` | events | The event date (`YYYY-MM-DD`). |
| `status` | no | Used by the project template (`active`). |
| `sensitive` | no | `true` marks the whole file as sensitive. |

Dreaming adds missing front matter to the files it may change.

## Memory lines

One fact or decision per line.

```text
- [type] text #tag #important [[Link]] (src: <ref>, <date>) (added <date>) (frequency N, since <date>)
```

```markdown title="Examples"
- [decision] Deliver two sessions, not four. #budget #important [[Web relaunch]] (src: mail:M004, 2026-12-18) (frequency 3, since 2026-10-02)
- [preference] Ana wants decks in 16:9. [[Ana Silva]] (src: user, claude-code, 2026-12-20)
- [risk] Vendor contract ends before go-live. [[Web relaunch]] (src: inferred, 2026-12-22)
- [next] Send the revised timeline to Raj. (added 2026-12-29)
```

Parts come in this order: type, words, tags, links, then the markers Atlas reads.

| Part | Format | Meaning |
|---|---|---|
| Type | `[decision]` etc. | The kind of line. Lets you filter with `search --category`. |
| Text | words | The fact itself. Turn "Monday" into a date. |
| Tag | `#word` | Groups lines across files. Reuse tags already in use. |
| Important | `#important` | Only when you say so. Never moved out of `memory.md` by overflow. |
| Link | `[[Title]]` or `[[Title#Heading]]` | Connects the line to a thing. A link needs no file. See [Links](#links). |
| Source | `(src: <ref>, <date>)` or `(src: user, <tool>, <date>)` | Who said it and when. |
| Added | `(added <date>)` | Atlas adds it when a memory line has no date. |
| Learned | `(learned <date>)` | Ends a rule in `AGENTS.md`. |
| Frequency | `(frequency N, since <date>)` | Atlas counts a repeat from a real source on a later day. |
| Sensitive | `[sensitive]` | Restricts the line. See [Sensitive content](#sensitive-content). |

Dates are `YYYY-MM-DD`.

### Types

| Type | Use for |
|---|---|
| `decision` | Something decided |
| `fact` | Something true about the work or a person |
| `preference` | How someone likes things done |
| `risk` | Something that could go wrong |
| `status` | Where something stands |
| `goal` | What someone is aiming for |
| `next` | A next step |
| `output` | Something made, with a link: `- [output] Q1 plan deck for [[Web relaunch]]: <link> (src: claude-code, 2026-12-29)` |
| `pointer` | Atlas's own: points to an overflow subject file. Do not write it yourself. |

Another word is saved with a warning.

### Sources

| Ref | Meaning |
|---|---|
| `user` | You said it directly. `(src: user, claude-code, 2026-12-29)` also names the tool. |
| `inferred` | A guess by the AI. Loses to any real source. |
| `mail:<id>` | An email message |
| `chat:<channel>/<ts>` | A chat message |
| `meeting:<id>` | A meeting or transcript |
| `file:<id>` | A file |
| `ticket:<key>` | A ticket |
| `cal:<id>` | A calendar event |

Any `<connector>:<id>` works. Each connector picks its prefix. The same refs go in the connector ledger (`.atlas/ledger.md`, see [`admin ledger`](cli.md#admin-ledger)).

### Strength

Search results show a strength, never written to the file: **new** (seen once), **repeated** (2 or more), **strong** (3 or more over at least 30 days).

### Coding workspaces

In a coding workspace Atlas tags every new memory line with the repo name, for example `#billing-api`.

## Repeats and similar lines

Atlas combines a **safe repeat** by itself: same type and links, with words that differ only in capitals, punctuation, a plural "s", or "the", "a", "is". A different number, date, name, word order, or a word like "not", "never", "only", "before" or "after" is never a safe repeat. In a team workspace only identical lines combine.

Anything else that is close comes back as `similar`. Settle each pair with [`update --settle`](cli.md#update):

| Outcome | When | Result |
|---|---|---|
| `same` | The same memory in other words | One line. It keeps the wording of the better source, then the later date, and the tags of both. |
| `replaced` | The new line is true now | The old line goes to history. |
| `rejected` | The old line still holds | The new line goes to history. |
| `both` | Both are true (different clients, for example) | Both stay. The pair is not raised again. |

A team workspace needs `--confirmed` for `same`, `replaced` and `rejected`.

## Relations

Typed links go in a `## Relations` section at the end of a file.

```markdown
## Relations
- part_of [[Acme]]
- owned_by [[Ana Silva]]
- depends_on [[Vendor contract]]
```

Any relation word works. A plain `[[link]]` in a line counts as `relates_to`. `search --related NAME --relation part_of` follows only that word.

## Links

Links resolve in this order:

1. A file whose `title` or `aliases` match.
2. A file whose name matches, when it is unique.

Never by folder path, so moving or archiving a file never breaks a link. A link to an archived file still resolves and shows as archived. Obsidian resolves by file name only, so when a page's title and file name differ, dreaming rewrites the link to `[[file-name|Title]]`. Simplest: name the file after its title.

A link does not need a file. `[[Raj Patel]]` in five files is one thing with five backlinks. Make a page only when the thing needs its own notes.

A workspace may link to `[[me]]` in Self. It never links to another workspace. A team workspace links only inside itself.

## Templates

`atlas create <file>.md --template <type>` starts a file from `<root>/templates/<type>.md`.

| Template | `type` | Sections |
|---|---|---|
| `memory` | `memory` | Heading and the line format hint |
| `project` | `project` (with `status: active`) | Goal, Status, Decisions, Next, People, Relations |
| `area` | `area` | Standards, Facts, Open questions, Relations. An ongoing responsibility, no end date. |
| `person` | `person` | Role, Preferences, Notes, Relations |
| `event` | `event` (with `date:`) | What happened, Decisions, Follow-ups, People |
| `topic` | `topic` | Summary, Key facts, Open questions |

Person, event and topic pages are optional and made only when you ask. A bare name goes to the level's `places` folder (`People/`, `Events/`, `Topics/`). Event files start with the event date (`2026-12-20-acme-offsite.md`). Pages are found by `type`, not by folder, so a moved page still counts.

When new text in `create`, `add` or `update` names a page without linking it, the result has `link_hints` (whole words, exact case, 3 letters or more, same level only). Atlas never rewrites your text: your AI adds the link after you confirm.

## Limits and overflow

| File | Line limit |
|---|---|
| `memory.md` | 150 |
| `brief.md` | 30 |
| `me.md` | 80 |

Change them under `limits` in [`atlas.json`](configuration.md#top-level-keys).

When `memory.md` passes its limit, dreaming moves the biggest subject (except `#important` lines) to `<Subject>/notes.md` and leaves one pointer:

```text
- [pointer] Web relaunch: 190 lines in [[Web relaunch]], 2025-03-02 to 2026-12-27 (updated 2026-12-27)
```

If you already own a `notes.md` there, Atlas uses `atlas-notes.md`. When a notes file passes the same limit, its oldest lines move to `notes-<year>.md` by each line's own date. Files are never numbered.

Subject files have `type: subject`. They are searched, settled and tidied like `memory.md`, but never loaded at session start. Rename one and it becomes an ordinary note. `atlas admin undo <date>` puts moved lines back, at the end of the file.

## Archive

Nothing old is deleted.

| Path | Written by | Holds |
|---|---|---|
| `Archive/versions/` | `update`, `ai register --update` | The old file, named `<path with / as __>-<date>.md`, for example `Projects__web-relaunch__brief-2026-12-29.md` |
| `Archive/deleted/` | `delete` | The deleted file at its old relative path |
| `Archive/<folder>/` | `archive` | A finished folder at its old relative path |
| `Archive/history.md` | every update, delete, archive, settle and dreaming change | One row per change |

```markdown title="Archive/history.md rows"
- 2026-12-29 | Projects/web-relaunch/brief.md | file updated, old version in Archive/versions/Projects__web-relaunch__brief-2026-12-29.md | updated by user
- 2026-12-10 to 2026-12-29 | memory.md | [status] Pilot starts 2027-01-05. (src: mail:M101, 2026-12-10) | superseded_by mail:M144
```

Format: `- <started> to <ended> | <file> | <text> | <reason>`. `atlas search --history` lists recent rows and `atlas search --past` includes Archive in search. Secrets are never copied to history.

## Sensitive content

| Kind | What happens |
|---|---|
| Secret (API key, token, JWT, private key, password, card number) | The write is blocked. Nothing is written. Keep it in your password manager and write where it lives instead: `Ticket system token: in the password manager`. |
| Sensitive word (your `sensitive_words`) | The line gets `[sensitive]`. |
| `[sensitive]` line | Not loaded at session start, not in normal search. Found only with `search --sensitive` or `fetch --sensitive` on your machine. Never copied across levels. Keeps the tag in history. |
| `sensitive: true` in front matter | The whole file is sensitive. |

Writes into a team workspace also pass the team guard. New lines about pay, health, HR, legal, money (amounts, fees, budgets, pricing, margins), contact details, a `[sensitive]` tag or one of Self's sensitive words are blocked with `team_sensitive`. `--share` writes them anyway, tagged `[sensitive]`.
