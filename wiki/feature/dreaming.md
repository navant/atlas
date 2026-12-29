# Dreaming

Dreaming is Atlas's one upkeep step: `atlas admin dream [--ws <name>] [--dry-run]`. It is plain Python, no AI, and has no approval step. Every removal goes to `Archive/history.md` first, so `atlas admin undo <date>` can bring it back. Atlas never schedules it; the user runs it or schedules it (for example a Claude Code routine or cron running `atlas admin dream`). Code: `skills/atlas/scripts/atlas_cli/dream.py`.

## Scope: which files may change

`_Unit.owns(p)` (lines 96-101): by default only the `limits` files at the top of the level (`memory.md`, `brief.md`, `me.md`) and subject files that overflow made (`type: subject`), plus their conflict copies. Every other note is read for link targets but not edited. `"dream_scope": "all"` in `atlas.json` opens every Markdown file. `AI-Toolkit/` is never touched (112-113), and `Archive/` is read only for link targets.

Exception: the scan step (below) uses `scan.scan_tree`, which tags sensitive bullets in any Markdown file of the level regardless of `dream_scope`.

## Steps

`dream()` (759-851) first builds the names (titles, aliases, file stems) of every level, then for each level (Self and each workspace, or just `--ws`):

```mermaid
flowchart TD
    L[1 lock .atlas/lock] --> I[2 reindex]
    I --> S[3 scan: report secrets, tag sensitive]
    S --> C[4 clean: conflict copies, then safe repeats]
    C --> K[5 links and tags: front matter, cross-level, Obsidian links, tag spellings]
    K --> O[6 overflow: subjects, pointers, year files]
    O --> E[7 empty folders]
    E --> R[8 review lists, report only]
    R --> U[9 unlock]
    U --> G[final reindex, log to local logs/dream-date.log]
```

| # | Step | Function | What changes |
|---|---|---|---|
| 0 | Runner check | `_runner_ok` 749-755 | A team with `dream_runner` set skips unless it matches this machine name or `ATLAS_PERSON` (else the OS user) |
| 1 | Lock | `acquire` 51-70 | `.atlas/lock` with machine, pid, time, created exclusively. A lock under 3 hours old (`LOCK_TTL`) skips the level; an older one is taken over. Not taken in `--dry-run`. |
| 2 | Index | `index.reindex` | Not in `--dry-run` |
| 3 | Scan | `scan.scan_tree(fix=not dry_run)` | Secrets counted and reported; `[sensitive]` tags added ([secrets-and-team-guard.md](secrets-and-team-guard.md#atlas-admin-scan)) |
| 4a | Conflict copies | `_conflicts` 255-286 | `memory (1).md`, `x-conflict-*.md`, `x (... conflict ...).md` whose main file the dream owns: new bullets appended to the main file, the copy moved to `Archive/conflicts/` |
| 4b | Safe repeats | `_merge_repeats` 181-214 | Lines with the same `safe_key` across all memory files are merged into the one in the best file (`memory.md` first, then `notes.md`, then newest year file, `_file_rank` 160-167). Others go to history as `dream clean: merged into <file>`; a changed survivor logs `dream clean: changed to ...`. Strict text match in a team. |
| 5a | Front matter | `_front_matter` 348-368 | Adds missing `title`, `type: note`, `tags: []`, `aliases: []` (not to `AGENTS.md`, `CLAUDE.md`, `history.md`) |
| 5b | Cross-level links | `_cross_level` 473-504 | A `[[link]]` whose target exists only in another level becomes plain text; the old line goes to history (`dream links: cross-level link removed`). `[[me]]` is allowed where the level reads `me.md`. |
| 5c | Obsidian links | `_obsidian_links` 371-417 | `[[Title]]` or `[[alias]]` becomes `[[file-name|Title]]` when the file name differs and is unique, never pointing into `Archive`. A link to a name that became ambiguous is pointed back at the title. Skips `[sensitive]` lines. |
| 5d | Tag spellings | `_canon_tags` 420-470 | `#Budget`, `#budgets`, `#budget` become the most used lowercase form. Text inside links, code, URLs, `(src: ...)` and `[...]` is protected (`_PROTECT` 33). |
| 6 | Overflow | `_overflow` 627-678 | See below |
| 7 | Empty folders | `_empty_folders` 718-742 | Removes empty folders Atlas made: names in `atlas.json` `folders` or matching projects/areas/resources/outputs (with an optional number prefix), and empty `AI-Toolkit` kind folders (and `AI-Toolkit` itself when empty). Junk files like `.DS_Store` count as empty. Logged as `dream empty folder`. |
| 8 | Review | `_review` 220-252 | Report only (below) |
| 9 | Unlock | `release` 73-80 | Removes the lock only if this machine and pid own it |

`--dry-run` sets `_Unit.dry`: every writer checks it, history is not written, and the result says what would change. The run result has per-level `counts`, `notes` and `review`, plus a `Next:` hint pointing at `atlas admin undo <today>`.

## Overflow

Limits come from `atlas.json` `limits` (defaults `memory.md` 150, `brief.md` 30, `me.md` 80).

For each limits file over its limit, up to 10 rounds (`_overflow` 627-678):

1. Group bullets by subject: the shown title of the first link, else the first non-`important` tag (`_subject` 509-516). Sensitive and `#important` lines never move.
2. Take the largest subject with 2+ lines. Its lines move to `<Subject>/notes.md` (or `atlas-notes.md` if the user already owns a `notes.md` that is not `type: subject`), created with `type: subject` front matter (`_subject_dest` 566-569, `_new_subject_file` 533-535). Each moved line is logged `dream overflow to <dest>`.
3. In `memory.md`, one pointer line per subject replaces the moved lines and is refreshed every run: `- [pointer] Acme: 42 lines in [[notes|Acme]], 2026-03-01 to 2026-12-20 (updated 2026-12-22)`. The link uses the file-name form when the stem is unique in the level, else `[[Acme]]` (`_pointer_for` 612-624, `_pointers` 681-711). A replaced pointer is logged `dream pointer: replaced by ...`.

Then every subject `notes.md` over the `memory.md` limit keeps undated and newest lines and moves older dated lines to `notes-<year>.md` by each line's year, with `## Relations` `part_of [[<subject>]]` (`_split_years` 578-609). Subject files are sorted newest first, `## Relations` kept last (`_sort_subject` 550-563). Year files are never numbered.

## Review lists (report only)

`_review` returns, per level:

- `similar_pairs`: pairs of memory lines with similarity 0.5 or more that are not safe repeats and not already settled as `both` (`memory.is_reviewed`). Candidates are found through shared words, links and tags.
- `undated`: memory lines with no date.
- `stale`: `status`, `next`, `goal` older than 30 days; `fact`, `risk` older than 90 (`_STALE_DAYS` 217).
- `pages`: `memory.page_suggestions` (missing pages, orphans, stale pages).

An AI may then act through the CLI: settle pairs, refresh or make pages, check stale lines against live connectors ("atlas tidy up" in `templates/mcp_instructions.md`).

## Undo

`atlas admin undo <date>` (`undo` 936-1001) walks each level's `history.md` newest first and reverses every row dated `<date>` whose reason starts with `dream`:

| Reason | Reverse |
|---|---|
| `dream empty folder` | recreate the folder |
| `dream pointer: replaced by X` | put the old pointer back, or remove a new one |
| `dream overflow to <dest>` | remove the line from the subject file (matching `[[x|T]]` and `[[T]]` forms), append it back to the source |
| `dream clean: changed to X` | swap the survivor back to the old text |
| `dream links ...` | swap the unlinked line back to the linked original |
| other `dream ...` | append the line back |

Each reversed history row is deleted, then the index is refreshed. User rows (updates, deletes, settles) are never touched by a date undo.

`atlas admin undo <date> --line "<exact removed line>"` (`_undo_line` 899-932) reverses one settle or add-merge: it finds a row with reason `superseded_by`, `rejected_for` or `merged_into`, restores the line, and if a following `settle_changed_to` row exists, puts the survivor back as it was. It refuses (`line_not_found`) if the survivor has changed since.

## Testing

`tests/test_dream.py` and `tests/test_folders.py`. Guard tests: undo restores exactly; sensitive lines are never moved or relinked; similar lines are never merged. See [../06-other.md](../06-other.md#guard-tests).

Related: [memory-lines.md](memory-lines.md), [secrets-and-team-guard.md](secrets-and-team-guard.md).
