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
- [decision] Deliver two sessions, not four. #budget [[Initiative one]] (src: mail:M004, 2026-12-18)
```

| Part | Format | Purpose |
|---|---|---|
| Category | `[decision]`, `[fact]`, `[risk]`, `[preference]`, `[status]`, or any word | Filter by kind |
| Tag | `#word` | Group across files and levels |
| Link | `[[Title]]` or `[[Title#Heading]]` | Connect to a file, a heading, or a thing |
| Source | `(src: <ref>, <date>)` | Where it came from and when |
| Sensitive | `[sensitive]` | Restricts the line (see Privacy) |

Categories used by the nightly routine: `[decision]`, `[fact]`, `[risk]`, `[preference]`, `[status]`, `[goal]`, `[next]`. Add `[recheck]` to a line that needs confirming.

Dates are `YYYY-MM-DD`. A rule in `AGENTS.md` ends with `(learned <date>)`.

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

## Links without pages

A link does not need a file. `[[Person X]]` used in five files is one thing with five backlinks, and no `Person X.md` is created. Create a page only when the thing needs its own notes.

Links resolve by `title` or `aliases`, never by path, so moving or archiving a file never breaks them. A link to an archived file still resolves and shows as archived.

## Link visibility

A workspace may link to `[[me]]` in Self. It never links to another workspace. A team workspace links only inside itself.

## Where lines go

| Holds | File |
|---|---|
| Rules the bot must follow ("always", "never") | `AGENTS.md` |
| Facts about the user | `me.md` |
| Key facts and decisions about the work | `memory.md` |
| One initiative: goal, status, next, links (about 20 lines, replaced not appended) | `brief.md` |
| A step-by-step method for a repeated task | `Skills/<name>/SKILL.md` |
| Every replaced or removed line, with dates and source | `Archive/history.md` |

## Privacy

- A secret is never written. Memory holds only `secret:<name>`, for example `Ticket system access: secret:ticket-token`. Store the value with `atlas secret set <name>`.
- A sensitive line carries `[sensitive]`. It is not loaded at session start and is found only by `atlas search --sensitive` on the local machine. It keeps the tag in history.
