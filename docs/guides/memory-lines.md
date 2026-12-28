# Writing good memory

Any Markdown works, but a memory line in Atlas's shape is the most useful, because search can filter on each part.

```text
- [decision] Deliver two sessions, not four. #budget [[Initiative one]] (src: mail:M004, 2026-12-18) (frequency 2, since 2026-11-02)
```

| Part | Example | Why |
|---|---|---|
| Type | `[decision]` `[fact]` `[preference]` `[risk]` `[status]` `[goal]` `[next]` `[output]` | Filter by kind |
| Tag | `#budget`, and `#important` when you say so | Group across files. Important lines never move out of `memory.md` |
| Link | `[[Initiative one]]` | Connect to a file or a thing. No page is needed |
| Source | `(src: mail:M004, 2026-12-18)` | Who said it and when |
| Frequency | `(frequency 2, since 2026-11-02)` | Added by Atlas when the same memory comes back from a real source on a later day |

Sources: `mail:<id>`, `chat:<channel>/<ts>`, `meeting:<id>`, `file:<id>`, `ticket:<key>`, `cal:<id>`, `user` when you said it yourself, or `inferred` when the AI worked it out. A line with no date gets `(added <date>)`. In a coding workspace Atlas also tags each new line with its repo. The exact format: [Files and line format](../reference/file-format.md).

## What is worth a line

Write a line only for:

- a decision,
- a fact that will matter in a month,
- a preference or a correction,
- anything you say "remember" about.

Not every message, and not a diary. Dates and status older than 7 days, and roles and people older than 90 days, are checked against the live source (mail, calendar) before your AI answers from them. If the live source differs, it wins: the new line is added and the old one settled.

## Where a line goes

| It is about | It goes to |
|---|---|
| You (a preference, how you like answers) | Self, `me.md` |
| A rule for every AI ("never email clients directly") | Self, `AGENTS.md` |
| A client or project | That workspace's `memory.md` |
| A repo | Its coding workspace |
| The team, and you said "tell the team" | The team workspace, after the [team guard](teams.md#the-team-guard) |
| Anything else | Self, `memory.md` |

## One line per memory

When a new line is the same memory in other words (only capitals, punctuation, a plural or "the" differ), Atlas combines the two and counts it. When it is only close, for example "Review on 14 Jan" against "Review on 21 Jan", your AI gets the old line back as `similar` and settles the pair:

```bash
atlas update memory.md --settle "<old line>" --with "<new line>" --as replaced
```

| Settle as | Means | Result |
|---|---|---|
| `same` | One memory in other words | Combined, count goes up |
| `replaced` | The new line is true now | New line kept, old one removed |
| `rejected` | The new line is wrong | Old line kept |
| `both` | Both are true (different clients, say) | Both kept, never asked again |

The removed line goes to `Archive/history.md`, and `atlas admin undo <date> --line "<old line>"` brings it back. When it is unclear, your AI asks you.

## Links and tags

- Links resolve by a file's `title` or `aliases`, then by its file name when that is unique, never by its folder path. Moving or archiving a file never breaks a link.
- A link needs no page. Obsidian and Atlas both show it as a thing.
- Use tags you already use. Your AI suggests them (`tag_hints`), and dreaming merges spellings (`#Budget`, `#budgets` become `#budget`).

## Reference files and the map

Give a file such as coding standards or a deployment policy a `description:` in its front matter: what it is and when to read it. `atlas fetch` ends with a short map that lists these files, the subject files with their dates, and the top tags, so your AI knows where to look.

```markdown
---
title: Deployment policy
type: note
tags: [ops]
aliases: []
description: How and when we deploy. Read before any release question.
---
```

## Saving outputs

Say **"atlas save this"**. A report or plan becomes a page in your outputs folder. A file or link (a PDF, a deck, a URL) gets one line pointing to it, and binary files are never copied:

```text
- [output] Pricing review deck for [[Acme]]: https://example.com/deck (src: claude-code, 2026-12-21)
```

## When memory.md gets long

`memory.md` holds up to 150 lines (`me.md` 80, `brief.md` 30). When it passes the limit, dreaming moves the biggest subject to `<Subject>/notes.md` and leaves one pointer line. Later, old lines move on to `notes-<year>.md`. `#important` lines never move. See [Upkeep and dreaming](upkeep.md).
