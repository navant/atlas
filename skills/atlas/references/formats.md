# Atlas formats

Plain Markdown. Any tool and Obsidian can read it. Read this before writing a line.

## Front matter on every file

```yaml
---
title: Initiative one        # the link name; [[Initiative one]] resolves to this file
type: brief                  # memory, brief, skill, me, agents, note, or anything
tags: [training, q1]
aliases: [init-one]          # other names that resolve to this file
---
```

Add `sensitive: true` to mark a whole file as sensitive.

## Lines

```
- [decision] Deliver two sessions, not four. #budget #important [[Initiative one]] (src: mail:M004, 2026-12-18) (frequency 3, since 2026-10-02)
```

In this order: type, words, tags, links, then the markers Atlas reads.

| Part | Format | Purpose |
|---|---|---|
| Type | `[decision]`, `[fact]`, `[preference]`, `[risk]`, `[status]`, `[goal]`, `[next]`, `[output]` | Filter by kind. Another word is saved with a warning. Rules go in `AGENTS.md` |
| Tag | `#word` | Group across files and levels. Use tags already in use (`tag_hints`) |
| Important | `#important` | Only when the user says so. Never moved out of `memory.md` |
| Link | `[[Title]]` or `[[Title#Heading]]` | Connect to a file, a heading, or a thing |
| Source | `(src: <who>, <date>)` or `(src: user, claude-code, <date>)` | Who said it and when: `user`, a connector ref, or `inferred` for a guess |
| Added | `(added <date>)` | Atlas adds it when a memory line has no date |
| Frequency | `(frequency N, since <date>)` | Atlas counts a repeat from a real source on a later day |
| Sensitive | `[sensitive]` | Restricts the line (see Privacy) |

Dates are `YYYY-MM-DD`. A rule in `AGENTS.md` ends with `(learned <date>)`. Strength is shown in search results, never written: new (1), repeated (2 or more), strong (3 or more over at least 30 days).

In a coding workspace Atlas adds the repo as a tag (`#my-repo`) to every new memory line.

## Repeats and similar lines

Atlas combines a **safe repeat** by itself: same type and links, words that differ only in capitals, punctuation, a plural "s" or "the", "a", "is". A different number, date, name, word order, or a word like "not", "never", "only", "before", "after" is never a safe repeat. In a team workspace only identical lines combine.

Anything else that is close comes back as `similar`. Settle each pair:

```
atlas update <file of the old line> --settle "<exact old line>" --with "<exact new line>" --as <outcome>
```

| Outcome | When | Result |
|---|---|---|
| `same` | The same memory in other words | One line, counted if it qualifies. It keeps the wording of the better source, then the later date, and the tags of both |
| `replaced` | The new line is the truth now | The old line goes to history |
| `rejected` | The old line still holds | The new line goes to history |
| `both` | Both are true | Both stay, the pair is not raised again |

Which one wins, in order:

1. Different workspace, client or situation: not a conflict, `both`.
2. Dates and status of events: the live calendar, mail or ticket wins. With no live source to check, ask.
3. Preferences, decisions, and facts or status the user states: the user's latest clear statement wins, however high the old count. A one-off changes nothing and is not saved.
4. An `inferred` line loses to any real source (`rejected` when the older line wins).
5. Another source disagrees with the user, or it is unclear: ask the user.

A team workspace needs `--confirmed` for `same`, `replaced` and `rejected`: pass it only when the user asked. `atlas admin undo <date> --line "<old line>"` reverses one settle.

## When memory gets long

`memory.md` over its limit (150 in `atlas.json` `limits`): dreaming moves the biggest subject, except `#important` lines, to `<Subject>/notes.md` (`atlas-notes.md` if you already have your own `notes.md`) and leaves one pointer: `- [pointer] <Subject>: 190 lines in [[<Subject>]], 2025-03-02 to 2026-12-27 (updated 2026-12-27)`. When `notes.md` passes the same limit, its oldest lines move to `notes-<year>.md` by each line's own date. These files are searched and checked like `memory.md`, never loaded at session start. Atlas knows them by name (`notes.md`, `atlas-notes.md`, `notes-<year>.md`) and `type: subject`: rename one and it becomes an ordinary note. `atlas admin undo` puts moved lines back, at the end of the file rather than in their old place.

## The map

`atlas fetch` with no path ends with a `=== Map ===`: the files that have a `description:` in their front matter, grouped by type, the subjects with their line counts and dates, the top tags and the number of `#important` lines. Give every reference file a description saying what it is and when to read it.

## Source refs

`<connector>:<id>`. Each connector picks its prefix.

| Ref | Meaning |
|---|---|
| `mail:<id>` | An email message |
| `chat:<channel>/<ts>` | A chat message |
| `meeting:<id>` | A meeting or transcript |
| `file:<id>` | A file |
| `ticket:<key>` | A ticket |
| `cal:<id>` | A calendar event |
| `user` | The user said it directly |

## Relations section

Typed links, at the end of a file:

```markdown
## Relations
- part_of [[Alpha]]
- sponsored_by [[Person X]]
- depends_on [[Initiative two]]
- uses [[session-prep]]
```

Any relation word works (`part_of`, `owned_by`, `depends_on`, `supersedes`, `uses`, `relates_to`). A plain `[[link]]` inside a line counts as `relates_to`.

## People, events and topics

Optional pages, made only when the user asks. A person page is a reference (who, role, what they own, how to reach them). An event page is history, written after it happened: what happened, decisions, follow-ups, people. The calendar stays the truth for what is planned.

- Folders come from `atlas.json` `"places": {"person": "People", "event": "Events", "topic": "Topics"}` (the defaults). A workspace's own `places` (its `atlas.json` entry, or a team's `workspace.json`) wins, key by key. A full path in `create` is used as given.
- A topic page (`--template topic`) is a subject you choose to follow: summary, key facts, open questions. Overflow subject files are different: storage for lines moved out of `memory.md`.
- Pages are found by `type: person`, `event` or `topic`, not by folder, so a moved page still counts.
- Event files start with the date (`2026-12-20-acme-offsite.md`), front matter `date:`.
- Link hints: `create`, `add` and `update` list pages whose title or alias appears in the new text without a link (whole words, exact case, 3 letters or more, same level only). The AI adds the `[[link]]`; Atlas never rewrites the text.
- After an event page, a person who owns a decision or follow-up there gets that one line on their own page, linked to the event. Attendance alone needs no line: backlinks show it.
- Dreaming's review list has `pages`: `missing` (a name linked 5 times or more with no page), `orphans` (pages nothing links to), `stale` (not edited for 90 days while newer lines link to them). Report only.
- The session map shows counts only: `People: 24 pages in People/. Events: 6 in Events/, latest 2026-12-20 Acme offsite.`

## Links without pages

A link does not need a file. `[[Person X]]` used in five files is one thing with five backlinks, and no `Person X.md` is created. Create a page only when the thing needs its own notes.

Links resolve by `title` or `aliases`, then by file name when it is unique, never by folder path, so moving or archiving a file never breaks them. Obsidian resolves by file name only, so when a page's title and file name differ, write `[[file-name|Title]]` (dreaming does this for you). Simplest: name the file after its title (`WebRelaunch.md` titled `WebRelaunch`). A link to an archived file still resolves and shows as archived.

## Link visibility

A workspace may link to `[[me]]` in Self. It never links to another workspace. A team workspace links only inside itself.

## Where lines go

| Holds | File |
|---|---|
| Rules the bot must follow ("always", "never") | `AGENTS.md` |
| Facts about the user | `me.md` |
| Key facts and decisions about the work | `memory.md` |
| One initiative: goal, status, next, links (about 20 lines, replaced not appended) | `brief.md` |
| A step-by-step method for a repeated task | `AI-Toolkit/skills/<name>/<tool>/SKILL.md`, through `atlas ai register` |
| Every replaced or removed line, with dates and source | `Archive/history.md` |

## Privacy

- A secret is never written. Atlas blocks a write that holds one. Say where it lives instead, for example `Ticket system token: in the password manager`.
- A sensitive line carries `[sensitive]`. It is not loaded at session start and is found only by `atlas search --sensitive` on the local machine. It keeps the tag in history.
