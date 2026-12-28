# Memory lines

A memory line is one bullet holding one key fact or decision. Atlas parses, dates, merges and compares these lines. The design history is in `docs/archive/specs/2026-12-27-memory-lines-design.md`; the code below is current.

## Line format

```
- [type] text #tag #important [[Link]] (src: <ref>, <date>) (added <date>) (learned <date>) (frequency N, since <date>)
- [decision] Weekly status goes to ana on Fridays #reporting [[Acme]] (src: user, 2026-12-20)
- [fact] Acme renewal is in March [[Acme]] (src: mail:M1, 2026-12-18) (frequency 2, since 2026-11-02)
```

- Types: `decision`, `fact`, `preference`, `risk`, `status`, `goal`, `next`, `output` (`files.TYPES`, `files.py` 112). `pointer` is Atlas's own (overflow).
- Source ref: `user`, `inferred`, or `<connector>:<id>`. `(src: user, <tool>, <date>)` carries a "via" tool.
- `[sensitive]` anywhere in the line marks it sensitive.

`files.parse_line` (150-173) cuts each marker out with its own regex (134-140), wherever it sits, and returns a `Line` dataclass (115-131). `date` comes from `src`, else `learned`, else `added`, and `date_kind` records which. `files.format_parsed` (176-192) writes the markers back in the fixed order and re-inserts `#important` before the first link.

## Which files are memory files

`memory.memory_files` (`memory.py` 1027-1043): the files named in `limits` at the top of the level (`memory.md`, `brief.md`, `me.md`), plus subject files that overflow made: names matching `notes.md`, `atlas-notes.md`, `notes-<year>.md` whose front matter says `type: subject`. `Archive/` and `AI-Toolkit/` are never searched. Other notes are not memory files, so they get no dates, merging or similar-line checks.

`memory_bullets` (1106-1115) is the shared filter used by add, settle and dreaming: bullets after front matter, excluding pointers, `[sensitive]` lines and typed relations like `- part_of [[X]]`.

## On write

For each new line in a memory file:

1. **Repo tag** in a coding workspace: `#<repo>` before the first link or marker (`repo_tag` 1063-1080, `_with_tag` 1083-1090).
2. **Date**: a line with no date gets `(added <today>)` (`_dated` 1050-1055). Pointers are left alone.
3. **Type warning**: unknown or missing type, or `[rule]` (rules belong in `AGENTS.md`). Saved as written anyway (`_type_warning` 1093-1100).
4. **Safe repeat**: merged automatically (below).
5. Otherwise **similar lines** and **tag hints** are returned for the AI to act on.

## Safe repeats (merged without asking)

`files.safe_key` (228-233): same type, same set of link targets, and the same word list after dropping `the a an is are`, tags, links and `[sensitive]`, and trimming a plural `s` from words over 4 letters. Order, numbers, names and "not" all count. In a team workspace the key is strict: type plus exact text.

`files.merge_lines(old, new)` (253-282):

- Wording, source and date come from the better line: real source (`user` or `connector:id`) beats unknown beats `inferred`, then later date, then the new line.
- `frequency` is the higher count, plus 1 when the later line is a real, dated repeat on a later day and not the same connector item.
- `since` is the earliest date among the counted lines.
- Tags only on the losing line are added, so both topics stay findable; `#important` survives.

In `add`, `_after_add` (1271-1318) finds a twin among all current memory lines of the level, writes the merged line in place of the new one, removes the old one, and records `merged_into <file>` (plus `settle_changed_to <line>` when the saved line differs from what was written) in history, so `undo --line` can reverse it.

## Similar lines (the AI decides)

`files.similarity(a, b)` (236-246): word overlap over the smaller set, ignoring a longer stop list. If the two share a link or a non-important tag and at least one word, the score is at least 0.5. `similar_lines` returns up to 5 current memory lines scoring 0.5 or more, best first (`memory.py` 1142-1154).

## Settle

`atlas update <file> --settle OLD --with NEW --as how` calls `memory.settle` (1387-1451). Both lines must appear exactly once (`_find_once` 1371-1384); `NEW` may be in any memory file of the level.

| `--as` | Result | History reason |
|---|---|---|
| `same` | one merged line (`merge_lines`) where NEW was; OLD removed | `merged_into <file>` |
| `replaced` | NEW stays (keeps `#important` from OLD); OLD removed | `superseded_by <src>` |
| `rejected` | OLD stays; NEW removed | `rejected_for <src>` |
| `both` | both stay; the pair is recorded in `.atlas/reviewed.md` and never raised again | none |

In a team workspace, `same`, `replaced` and `rejected` need `--confirmed` (`needs_confirmation`), because another member may have written the line. The new line is secret-checked first.

`.atlas/reviewed.md` stores a hash per line (`_review_key` 1346-1352: type, link titles as shown, words), so dreaming rewriting `[[Acme]]` to `[[acme-file|Acme]]` does not reopen a settled pair.

## Link and tag hints

- `link_hints` (1165-1192): titles and aliases (3+ letters, whole word, exact case) of person, event and topic pages in the same level that appear in the text without a `[[link]]`. Returned by create, add, update and preview. Atlas never rewrites the text; the AI asks the user.
- `tag_hints` (1249-1268): when a line has no topic tag or only new ones, up to 5 existing tags ranked by similarity to nearby lines, then by use.
- `page_suggestions` (1199-1237), used by dreaming's review: names linked 5+ times with no page (`missing`), person/event/topic pages nothing links to (`orphans`), and pages untouched for 90+ days while newer lines link to them (`stale`).

## Confirm before saving

The skill flow uses `add --preview` first. It writes nothing and returns each line as it would be saved, whether it would merge, `similar`, `tag_hints` and `link_hints`. With hints, the AI shows them and asks; with none, it saves at once (`templates/mcp_instructions.md`).

```mermaid
sequenceDiagram
    participant AI
    participant A as atlas add
    AI->>A: add memory.md --preview
    A-->>AI: saved, similar, tag_hints, link_hints
    AI->>AI: ask user "Add these?"
    AI->>A: add memory.md --text (final line)
    A-->>AI: merged or similar[]
    AI->>A: update --settle OLD --with NEW --as same|replaced|rejected|both
```

Related: [write-path.md](write-path.md), [dreaming.md](dreaming.md) (repeats across files, review lists).
