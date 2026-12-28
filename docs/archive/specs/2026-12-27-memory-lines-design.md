# Memory lines that stay true: tags, dates, counts and conflicts

Date: 2026-12-27. Status: approved by the owner on 2026-12-27. No code written yet.

## Why

Atlas stores lines but does not look after them. Two lines that contradict each other both stay current, a line can be saved with no date, repeats are not counted, and the oldest match is often shown first. Old memory is then hard to clean up, and an AI can act on something that is no longer true.

**Goal:** for each subject there is one current version of the truth, with its type, topic, source, date and how often it was confirmed. Older versions stay in history.

**Principle:** the AI judges meaning, Atlas enforces the rules, the user settles unclear cases.

**Not in scope:** daily logs, the user's journal, scheduled AI jobs, AI inside dreaming, vector search, ranking by strength, a true "forget this", new top-level commands, a new database. Fixing existing undated or untyped lines is a separate task the user reviews.

**Would be a failure:** replacing a line that was still true, blocking a save because of a possible conflict, or a memory looking stronger only because an AI repeated it.

## Approaches considered

| Approach | Trade-off |
|---|---|
| Skill rules only | Cheapest, but every AI must remember. This is how undated lines got in. |
| **Check on add (picked)** | Atlas finds similar lines and makes the change, the AI already in the session judges. No extra AI calls. Misses some conflicts that are worded differently. |
| AI inside dreaming | Catches more, but costs more, can wrongly remove lines and breaks the "plain scripts, no AI" rule. |

## 1. Line format

```
- [preference] Weekly report on Friday. #reports [[Acme]] (src: user, 2026-11-14) (frequency 2, since 2026-10-02)
```

| Part | Written by | Rule |
|---|---|---|
| Type | AI | `decision`, `fact`, `preference`, `risk`, `status`, `goal`, `next`, `output` (a saved file or link). Any other word is saved with a warning. For `rule`, the warning points to `AGENTS.md`. `pointer` is Atlas's own: no warning, never matched or listed. |
| Tags | AI | One or two topics, reusing tags already in use. |
| `#important` | AI, only when the user says so | Marks a line that matters most. An ordinary tag, so no new format. |
| Link | AI | The person, project or thing the line is about. |
| Source and date | AI | Who said it and when they said it. The date is the source's date, not the day it was saved. |
| `(added <date>)` | Atlas | Added when a line has no date. It is the day it was saved, so it is used for sorting and age but never raises a count. |
| `(frequency N, since <date>)` | Atlas | Added from the second confirmation. `N` is the number of separate days, `since` is the first. |

- **Order.** Always the same: `- [type] words #topic #important [[Link]] (src: who, date) (frequency N, since date)`. Parts that do not apply are left out. Atlas still reads lines written in another order.
- **Important.** An AI may suggest the mark but never adds it on its own. Marked lines stay in `memory.md` when it overflows, so they load every session, and `--tag important` lists them. The mark carries over when a line is merged or replaced, unless the user says otherwise. It is not a topic: it is ignored when finding similar lines and when choosing a subject to move. It never decides which side of a conflict is true.
- **Repo tag in coding workspaces.** Every new memory line in a coding workspace gets a tag for its repo, added by Atlas when missing: the linked repo that holds the current folder (deepest wins), else the only linked repo, else the workspace name. The tag is the folder name in lowercase with spaces and other characters turned into `-` (`My Repo` becomes `#my-repo`). Search and the map can then filter by repo.
- **Sources.** `user` and `<connector>:<id>` are real sources. `inferred` marks an AI guess. A bare tool name (`claude-code`) or `<tool>-memory` is valid but does not count as a confirmation, because it does not show who said it. The skill and MCP instructions change to ask for `user` when the user said it.
- **Two-part sources.** `(src: user, claude-code, 2026-12-23)` must parse: source `user`, via `claude-code`, with its date. Today the date is lost.
- **Dates read by the index:** `src`, `added` and the existing `learned`.
- Lines already on disk stay valid and are not rewritten.
- These rules apply to `- ` lines in **memory files**: the files named in `limits` at the top of a level (`memory.md`, `me.md`, `brief.md` by default) and subject files (section 5). A `brief.md` inside a project folder, other notes and `AGENTS.md` work as they do today.

## 2. Adding a line

1. The secret scan and team guard run first, as today.
2. Atlas adds a missing date and saves the line. A possible conflict never blocks or delays the save.
3. A **safe repeat** (defined below) is merged at once by the rules in section 3, with no question to the AI. This covers every memory file in the level.
4. Otherwise the result adds: `saved` (the full line as written), `warnings` (such as an unknown type), `similar` (up to 5 current lines, each with its file, line number, full line, date and count) and `tag_hints` (up to 5 tags in use, only when the new line has no tag or a tag never used before).
5. The AI picks an outcome:

| Outcome | What the AI does | Result |
|---|---|---|
| New | Nothing | The line stays |
| Same | Settles it as `same` | One line is left, counted if it qualifies |
| Replaces | Settles it as `replaced` | The old line moves to history, the new line starts at 1 |
| Old one wins | Settles it as `rejected` | The new line moves to history, the old line stays exactly as it was |
| Both true | Settles it as `both` | Both stay and the pair is not raised again |
| Unclear | Asks the user | Both stay until answered |

**One line per memory.** Similar lines are not meant to pile up. Matching is fuzzy, in two levels:

| Level | What it means | What happens |
|---|---|---|
| **Safe repeat** | Same type and links, and the words differ only in capitals, punctuation, a plural "s" or filler words ("the", "a", "is") | Atlas combines them, on add and in dreaming |
| **Similar** | Close in words or topic, but something else differs | An AI decides. Atlas never combines these on its own. |

A different number, date, name, word order or word such as "not", "never", "only", "before" or "after" is never a safe repeat. "Review on 14 Jan" and "Review on 21 Jan" are almost the same text and are a conflict, not a repeat. In a team workspace only identical lines (apart from source, date and count) are combined automatically.

**Confirming something already known.** The skill tells the AI: when the user or a real source confirms a memory that is already loaded, add it again so it is counted. Atlas combines it, so no extra line is left.

**Finding similar lines.** Search current, non-sensitive lines in memory files of the same level only. A line is similar when it shares a link or tag plus at least one meaningful word, or shares at least half of the meaningful words. The best matches come first. These thresholds are a starting point, tuned with the test pairs.

**Settling** is a form of `update`, not a new command:

```
atlas update <file of the old line> --settle "<exact old line>" --with "<exact new line>" --as same|replaced|rejected|both
```

- `--with` is looked up across the level's memory files, so it needs no second path. Both lines must be found exactly once and still match exactly. If not, nothing changes and the error says to fetch again.
- For `same` and `replaced`, the surviving line stays where the new line was written, so an active memory returns to `memory.md`.
- `replaced` writes the old line to `Archive/history.md` in the format the main spec already shows: `- 2026-10-02 to 2026-12-27 | memory.md | <old line> | superseded_by user`. The start date is the line's `since`, else its own date.
- `rejected` writes the new line to history as `rejected_for <source of the old line>`.
- `same` merges the two by section 3 and records the old one in history as `merged_into`.
- `both` records the pair in `.atlas/reviewed.md`, plain Markdown like the ledger.
- In a team workspace, `same`, `replaced` and `rejected` need `--confirmed`, which the AI passes only when the user asked. Someone else may have written the line.
- The MCP tool `atlas_update` takes the same options and calls the same function.

**Whole-file writes.** `update` and `create` on a memory file treat each line that was not there before like an added line: missing dates are filled in, and `similar` and `warnings` are returned. If an update drops a count from a line that is otherwise unchanged, Atlas puts it back. The docs and skill change so that a changed fact uses `add` and then settle, not a rewrite of the whole file.

## 3. Repeats

A repeat raises the count only when all of these hold:

- the source is `user` or a connector item,
- its date is later than the line's current date, so once a day at most,
- for a connector item, it is not the same item as the line's current source.

If it does not qualify, the lines still merge but the count does not change. Search hits and an AI reading its own memory never count.

**Merging two lines.** Wording, source and date are kept together, from one line:

1. The better source wins: `user` or a connector item, then a tool name or no source, then `inferred`.
2. If equal, the later date wins.
3. The count is the higher of the two, plus 1 if the repeat qualifies. Counts are never added together. `since` is the earlier date from a real source.
4. If the old line has no date, or only an `added` date, the merged line starts at 1.

Strength is worked out from the line, never stored: **new** (1 day), **repeated** (2 or more), **strong** (3 or more, spread over at least 30 days). In this version it is only shown in results. It never decides what is true.

## 4. Conflicts: which one wins

The skill gives the AI these rules in order:

1. Different workspace, client or situation: not a conflict, settle as `both`.
2. Dates and status of events: the live calendar, mail or ticket wins.
3. Preferences and decisions: the user's latest clear statement wins, however high the old count. A one-off ("a long answer today") changes nothing and is not saved.
4. An `inferred` line loses to any real source. If the older line wins here or in rule 2, settle as `rejected`.
5. Another source disagrees with something the user said, or it is unclear: ask the user.

## 5. When memory gets too long

The limit stays at 150 memory lines for `memory.md`, set in `limits` in `atlas.json`. It runs during dreaming, as today.

```
workspaces/acme/
  memory.md                 loaded every session
  Initiative one/
    notes.md                newest lines on the subject, up to the memory.md limit
    notes-2026.md           older lines from 2026
    notes-2025.md           older lines from 2025
```

1. `memory.md` over its limit: the biggest subject moves to `<Subject>/notes.md`, as today, except lines marked `#important`. If those alone pass the limit, dreaming says so and moves none of them.
2. `notes.md` over the same limit: its oldest lines move to `notes-<year>.md`, by the year of each line's own date, not the day it moved. Files are named by date, never by number.
3. Year files have no limit. They are searched, never loaded at session start.
4. `notes.md` and year files are sorted newest first.
5. Undated lines stay in `notes.md` and are listed for review.
6. Old does not mean wrong: lines in these files are still current for search and for the conflict check.
7. `memory.md` keeps one pointer per subject, updated each time: `- [pointer] Initiative one: 190 lines in [[Initiative one]], 2025-03-02 to 2026-12-27 (updated 2026-12-27)`. Today a second move adds a second pointer.

**Overflow files are full members of memory.** Everything that covers `memory.md` covers `notes.md`, `atlas-notes.md` and the year files too: search, similar lines, settling, repeat counts, the secret scan, duplicate removal, tag and link tidying, the cleanup lists in section 7, and undo. The only differences are that they are not loaded at session start and year files have no limit. Tests run each of these against a line in a year file.

Dreaming changes only subject files Atlas made (`type: subject` in the front matter), and tidies them like `memory.md`: duplicates, tags and links. If the user already has their own `<Subject>/notes.md`, Atlas leaves it alone and uses `<Subject>/atlas-notes.md`. A year file has the title `<Subject> <year>` and a `part_of [[<Subject>]]` relation. Files the user wrote are never appended to, sorted or split.

## 6. Search

- Order: current before past, then newest first, with undated lines last. The limit applies after sorting.
- New flags: `--since <date>` (that day or later) and `--before <date>` (earlier than that day). Undated lines are left out when either is used.
- `--category` ignores case.
- Results add the count, the `since` date and the strength.

## 7. Cleanup (dreaming)

Dreaming combines safe repeats across all memory files in the level. It uses no AI, so it does not combine lines that are only similar. When an AI runs dreaming, the skill tells it to go through the list of similar pairs and settle each one as in section 2, asking the user when unclear. When a plain scheduler runs it, the pairs wait in the list.

New lists, report only, in the dreaming result and log:

- similar pairs that may be repeats or conflicts, leaving out pairs in `.atlas/reviewed.md`,
- lines with no date,
- `status`, `next` and `goal` lines older than 30 days,
- `fact` and `risk` lines older than 90 days.

Decisions, preferences and outputs never go stale. Nothing on these lists is changed or removed.

**Fix:** safe repeats and sync conflict copies are merged by the rules in section 3. Today the first copy wins and a newer date can be lost.

## 8. Safety and undo

- `atlas admin undo <date>` also reverses moves to subject and year files. Today it does not.
- `atlas admin undo <date> --line "<old line>"` reverses one settled line, putting both lines back as they were before. A plain undo by date does not touch settled lines, so it never reverses the user's decisions by accident.
- Lines tagged `[sensitive]` are never matched, listed, moved or settled automatically.
- The secret scan still runs on every write, including `--with`.

## 9. Testing

Write about 30 example pairs before the code: real conflicts, the same fact in other words, and lines that look alike but are both true.

- **Must pass:** Atlas never combines two lines that differ in meaning, no true line is lost, and every settle, merge and move can be undone exactly.
- **Measured:** how many real conflicts appear in `similar`. Target: at least 80% of the conflict and same-fact pairs.
- **Skill check:** given the pairs, the AI makes no wrong replacement.
- Existing tests still pass, and search stays under 100 ms on 5,000 files.

## 10. Map at session start

An AI should know where things are before it searches. Session start (`atlas fetch` with no path, and the hook) adds a short `=== Map ===` section. It is built from the index on every fetch and never stored as a file, so it cannot go stale.

```
=== Map ===
Level: coding. Can also read: self/me.md
Reference (open when the task matches):
  Standards/coding-standards.md   How we write and review code. Read before writing or reviewing code.
  Ops/deployment-policy.md        How and when we deploy. Read before any deploy.
Subjects:
  Atlas/   200 lines, 2025-03-02 to 2026-12-27
Top tags: #memory 12, #release 5, #docs 4
Important: 3 lines (atlas search --tag important)
```

- **Reference files:** every file in the level with a `description` in its front matter, grouped by its `type`, one line each. The description says what the file is and when to read it. Files without one are left out of the map but still searchable.
- **Subjects:** each subject's files (section 5) with their line count and date range.
- **Top tags:** up to 10, with counts, and the number of `#important` lines.
- **Workspaces:** only Self's map lists them, by name and purpose, never their contents. A workspace's purpose is the `description` in the front matter of its `AGENTS.md`, else a `- Purpose:` line in it.
- **Visibility** is the same as search: a workspace sees only itself (and `me.md` as a file it can read), a team workspace only itself. `[sensitive]` files, `Archive/` and `AI-Toolkit/` never appear.
- **Size:** at most 40 lines. Past that it says how many more and to search by tag.
- **Truth stays in Markdown.** The index gains a `description` column in `files`, read from front matter. Nothing is written by the map.
- `AGENTS.md` keeps rules only. A must-read file gets one rule line, such as `- Always read [[Deployment policy]] before any deploy.`
- The skill tells the AI to add a `description` when it creates a reference file, and it may suggest descriptions for existing files for the user to approve.

## 11. What ships with it

- Version `0.3.0`, because the line format and flags change.
- The map is shown in the hook output too. Updated: the main spec (Markdown and HTML), `GUIDE.md`, `SKILL.md` and its references, the MCP instructions, the coding template, the repo's `AGENTS.md`, and `dist/atlas.plugin`.
- The main spec's overflow example is corrected: lines go to `notes.md`, not `memory.md`.

## Left to the builder

Exact matching and scoring, the list of words to ignore, the layout of `reviewed.md`, how history records enough to undo exactly, error names, and which existing module each function goes in (no new modules).

## 11. People, events and topics (optional pages)

- A person page is a reference; an event page is history written after it happened. The calendar stays the truth for the schedule.
- `atlas create <name> --template person|event`: a bare name goes to `atlas.json` `"places"` (defaults `People`, `Events`). A workspace's own `places` (its `atlas.json` entry, Self's `self` entry or a team's `workspace.json`) wins key by key. A full path is used as given.
- Event files start with the date; a name without one gets today's. Front matter `date:`, title without the date.
- Pages are found by `type`, not folder. `create`, `add` and `update` return `link_hints` for pages of the same level named in the new text without a link (whole words, exact case, 3 letters or more, not the page itself, not sensitive pages). The AI adds the link; Atlas never rewrites text.
- The map shows counts and the latest event only. `admin status` returns `places`.
- Confirm before saving: `atlas add --preview` writes nothing and returns the line as it would be saved with `link_hints`, `tag_hints`, `similar` and `merged`. The AI shows the suggested links and tags, asks once, then adds. No suggestions, or "just save it": it saves at once.
- Topic pages (`--template topic`, folder `Topics`): summary, key facts, open questions. Different from overflow subject files.
- Dreaming's review gains `pages`: `missing` (linked 5 or more times, no page), `orphans`, `stale` (no edit for 90 days, newer linking lines). Report only. An AI may run dreaming and act on the list through the CLI.
- Not built: automatic linking in dreaming (later, opt in).
