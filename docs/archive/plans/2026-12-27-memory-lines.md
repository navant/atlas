# Memory Lines Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** One current line per memory, with type, AI tags, `#important`, source, date and a frequency count; a map of where things are at session start; conflicts checked on add and settled through `update --settle`; overflow into year-named subject files; newest-first search with date filters; cleanup lists; undo for every change.

**Architecture:** Pure line logic (parse, format, safe-repeat key, similarity, merge, strength) goes in `files.py`. The index stores frequency and since, rebuilds itself when its schema is old, and sorts newest first. `memory.py` owns add, settle and whole-file writes. `dream.py` owns merging repeats, overflow, review lists and undo. MCP tools come from the argparse parser, so `mcp_server.py` does not change.

**Tech Stack:** Python 3.10+, standard library only, pytest.

**Spec:** `docs/superpowers/specs/2026-12-27-memory-lines-design.md`

## Global Constraints

- Standard library only. Python 3.10 floor. Windows, macOS, Linux: `pathlib`, `files.write_text`, no hard-coded paths.
- No new modules and no new top-level commands. New options go on `update`, `search` and `admin undo`.
- Markdown files are the truth. Frequency and since live in the line. `atlas.db` is a cache.
- Types: `decision`, `fact`, `preference`, `risk`, `status`, `goal`, `next`, `output`. `pointer` is Atlas's own.
- Line order: `- [type] words #topic #important [[Link]] (src: who, date) (frequency N, since date)`.
- Real sources: `user` and `<connector>:<id>`. `inferred` ranks last.
- Strength: new (1), repeated (2 or more), strong (3 or more, spread over at least 30 days).
- Stale: `status`, `next`, `goal` over 30 days; `fact`, `risk` over 90 days.
- Overflow limit for subject files equals the `memory.md` limit (default 150).
- `[sensitive]` lines are never matched, listed, moved or settled automatically.
- No em or en dashes as punctuation in docs. No AI named as author anywhere in commits or PRs.
- Version `0.3.0`, written only in `atlas_cli/__init__.py` and matched in `.claude-plugin/plugin.json`.

## Review Focus

1. An index built by 0.2.x (no new columns): the first command rebuilds it and search works. Test in Task 2.
2. A line edited by hand between `add` and `settle`: settle changes nothing and says to fetch again. Test in Task 4.
3. A `[sensitive]` line next to a near copy: never merged, listed or moved. Tests in Tasks 3 and 6.
4. A CRLF memory file: merge, settle and overflow keep CRLF. Test in Task 4.
5. A user folder that already has its own `notes.md`: Atlas writes `atlas-notes.md` and never touches the user's file. Test in Task 6.

---

### Task 0: Branch and commit the spec

- [ ] **Step 1:** `git switch -c memory-lines origin/main` (the spec file comes along uncommitted).
- [ ] **Step 2:** Commit the spec and this plan.

```bash
git add docs/superpowers/specs/2026-12-27-memory-lines-design.md docs/superpowers/plans/2026-12-27-memory-lines.md
git commit -m "Memory lines: design and plan"
```

### Task 1: Line logic in files.py

**Files:** Modify `skills/atlas/scripts/atlas_cli/files.py`, `tests/conftest.py`. Test: `tests/test_files.py`.

**Interfaces (produces):**
- `TYPES: tuple[str, ...]` (the eight types).
- `Line` gains: `via: str | None`, `date_kind: str | None` (`"src"`, `"learned"`, `"added"` or None), `frequency: int` (default 1), `since: str | None`, `important: bool`.
- `parse_line(raw) -> Line | None`: reads `(src: a, b, date)` (src `a`, via `b`), `(added date)`, `(learned date)`, `(frequency N, since date)`, in any order. `Line.date` is the src date, else learned, else added.
- `format_line(ln: Line) -> str`: writes the fixed order. Replaces the old signature; update its callers.
- `real_source(src: str | None) -> bool`; `source_rank(src) -> int` (2 real, 1 tool or none, 0 `inferred`).
- `safe_key(ln: Line, strict: bool = False) -> tuple`: type, sorted links, normalized words (lowercase, no punctuation, drop "the", "a", "an", "is", "are", plural "s" on words over 3 letters). Tags, src, dates and frequency are ignored. `strict=True` (team) compares the text exactly.
- `similarity(a: Line, b: Line) -> float`: 0 to 1. Similar (at least 0.5) when they share a link or a non-important tag plus one meaningful word, or share at least half the meaningful words of the shorter line.
- `merge_lines(old: Line, new: Line) -> Line`: spec section 3 rules.
- `strength(ln: Line) -> str`.

- [ ] **Step 1: Write the failing tests.** Add `PAIRS` to `tests/conftest.py`: 30 tuples `(old, new, kind)` with `kind` in `"repeat"`, `"conflict"`, `"both"`, `"safe"`. At least 8 conflicts (dates, numbers, "not", replaced preference), 8 same facts in other words, 6 both true (different client or situation), 8 safe repeats (capitals, punctuation, plural, filler). Then in `test_files.py`:

```python
def test_parse_two_part_source_keeps_date():
    ln = files.parse_line("- [preference] Short answers (src: user, claude-code, 2026-12-23)")
    assert (ln.src, ln.via, ln.date, ln.date_kind, ln.text) == ("user", "claude-code", "2026-12-23", "src", "Short answers")

def test_parse_frequency_added_important():
    ln = files.parse_line("- [fact] X. #a #important [[P]] (added 2026-12-01) (frequency 3, since 2026-10-02)")
    assert (ln.date, ln.date_kind, ln.frequency, ln.since, ln.important) == ("2026-12-01", "added", 3, "2026-10-02", True)

def test_format_line_fixed_order_and_roundtrip():
    raw = "- [fact] X. #a #important [[P]] (src: user, 2026-12-27) (frequency 2, since 2026-10-02)"
    assert files.format_line(files.parse_line(raw)) == raw

def test_safe_key_ignores_case_punctuation_plural_filler():
    a = files.parse_line("- [preference] Weekly report on Friday. [[Acme]]")
    b = files.parse_line("- [preference] The weekly reports on friday [[Acme]] (src: user, 2026-12-01)")
    assert files.safe_key(a) == files.safe_key(b)

@pytest.mark.parametrize("a,b", [("Review on 14 Jan", "Review on 21 Jan"), ("Send it", "Never send it"),
                                 ("Ann before Ben", "Ben before Ann")])
def test_safe_key_never_joins_different_meaning(a, b):
    assert files.safe_key(files.parse_line(f"- [fact] {a}")) != files.safe_key(files.parse_line(f"- [fact] {b}"))

def test_pairs_safe_repeats_match_and_conflicts_never_do(): ...
    # every "safe" pair has equal safe_key; no "conflict" or "both" pair does

def test_similarity_finds_80_percent_of_conflict_and_same_pairs(): ...
    # similarity >= 0.5 for at least 80% of "conflict" and "repeat" pairs

def test_merge_counts_only_later_real_source():
    old = files.parse_line("- [fact] X. (src: user, 2026-10-02)")
    new = files.parse_line("- [fact] x (src: user, 2026-11-14)")
    m = files.merge_lines(old, new)
    assert (m.frequency, m.since, m.date, m.text) == (2, "2026-10-02", "2026-11-14", "x")

def test_merge_same_day_or_inferred_or_tool_does_not_count(): ...
    # same date, src inferred, src claude-code: frequency unchanged; better source keeps its wording

def test_merge_takes_higher_count_never_sum(): ...
    # frequency 3 and frequency 4 merge to 4 (5 only if the newer one qualifies)

def test_merge_old_added_only_starts_at_one(): ...

def test_merge_keeps_important_from_either(): ...

def test_strength_levels(): ...
    # 1 new; 2 repeated; 3 with since 10 days before date repeated; 3 with 30 days strong
```

- [ ] **Step 2:** Run `.venv/bin/python -m pytest tests/test_files.py -q`. Expected: the new tests fail.
- [ ] **Step 3:** Implement the interfaces above. Keep `strip_src` working for existing callers until Task 6 replaces it.
- [ ] **Step 4:** Run `.venv/bin/python -m pytest -q`. Expected: all pass.
- [ ] **Step 5:** Commit: `git commit -am "Lines: parse and write frequency, added dates, two-part sources; safe repeats and merge rules"`

### Task 2: Index and search

**Files:** Modify `index.py`, `memory.py` (`search`), `cli.py` (search options). Test: `tests/test_index.py`, `tests/test_cli.py`.

**Interfaces:**
- Consumes: `files.parse_line`, `files.strength`.
- Produces: `files` table column `description TEXT` (front matter `description`, for Task 8); `lines` table columns `frequency INTEGER`, `since TEXT`, `date_kind TEXT`; `PRAGMA user_version = 2`; `connect()` drops and recreates every table when `user_version < 2`. `index.query(..., since: str | None, before: str | None)`. Hits add `frequency`, `since`, `strength`. `memory.search(..., since=None, before=None)`. CLI: `atlas search --since DATE --before DATE`.

- [ ] **Step 1: Write the failing tests.**

```python
def test_old_schema_db_is_rebuilt(sample): ...
    # create atlas.db with the 0.2.8 lines table and user_version 0; memory.search works and returns frequency

def test_search_newest_first_undated_last(root): ...
    # three matching lines dated 2026-10-01, none, 2026-12-01: order 12-01, 10-01, undated

def test_search_since_before_leave_out_undated(root): ...
    # --since 2026-11-01 returns only 12-01; --before 2026-11-01 returns only 10-01

def test_category_ignores_case(sample): ...

def test_hits_have_frequency_since_strength(root): ...
```

- [ ] **Step 2:** Run the tests. Expected: fail.
- [ ] **Step 3:** Implement. Order: `(state='past'), (date is null), date desc, file, line_no`, with the limit after sorting.
- [ ] **Step 4:** Run `.venv/bin/python -m pytest -q`. Expected: all pass.
- [ ] **Step 5:** Commit: `git commit -am "Search: newest first, --since and --before, frequency in results; rebuild old index"`

### Task 3: Adding a line

**Files:** Modify `memory.py`. Test: `tests/test_memory.py`.

**Interfaces:**
- Consumes: Task 1 functions, `index.connect`, `index.recheck`.
- Produces:
  - `memory.memory_files(root: Path, target) -> list[Path]`: the `limits` files at the top of the level, plus every `.md` with front matter `type: subject` (not in `Archive/` or `AI-Toolkit/`).
  - `memory.similar(conn, root, target, ln: files.Line, exclude: tuple[str, int] | None) -> list[dict]`: at most 5, best first. Each dict has `file`, `line_no`, `raw`, `date`, `frequency`. Candidates come from the index (current, not sensitive, in `memory_files`), each rechecked against its file.
  - `memory.tag_hints(conn, target, ln) -> list[str]`: at most 5 tags in use, only when the line has no tag or a tag never used.
  - `memory.add` on a memory file: fills `(added <today>)` when undated, saves, then merges a safe repeat (strict key in a team workspace) into the new line's position and writes a history row `merged_into <file>`. The result gets `lines: [{saved, merged, similar, warnings, tag_hints}]`; for a single line, the same keys are also at the top level.
  - `memory.repo_tag(root, target) -> str | None`: coding workspaces only (spec section 1, repo tag). `add` inserts it before the first `[[` when the line lacks it.
  - Warning text for an unknown type names the eight types; for `rule` it says rules go in `AGENTS.md`.

- [ ] **Step 1: Write the failing tests.**

```python
def test_add_fills_missing_date(sample): ...            # line ends with (added 2026-12-22)
def test_add_safe_repeat_merges_into_one_line(sample): ...  # one line left, frequency 2, history row merged_into
def test_add_repeat_found_in_year_file(sample): ...     # old line in Topic/notes-2026.md (type: subject): merged
def test_add_similar_returned_not_merged(sample): ...   # "Review on 21 Jan" returns the 14 Jan line in similar
def test_add_unknown_type_warns_but_saves(sample): ...
def test_add_sensitive_lines_never_matched(sample): ... # near copy of a [sensitive] line: no merge, not in similar
def test_add_team_only_identical_lines_merge(sample, team): ...
def test_add_to_plain_note_unchanged(sample): ...       # Notes/plan.md: no date filled, no new fields
def test_add_tag_hints_when_tag_unknown(sample): ...
```

- [ ] **Step 2:** Run the tests. Expected: fail.
- [ ] **Step 3:** Implement. The secret scan and team guard still run first, unchanged.
- [ ] **Step 4:** Run `.venv/bin/python -m pytest -q`. Expected: all pass.
- [ ] **Step 5:** Commit: `git commit -am "Add: date every memory line, merge safe repeats, return similar lines and tag hints"`

### Task 4: Settling and whole-file writes

**Files:** Modify `memory.py`, `cli.py` (update options). Test: `tests/test_memory.py`, `tests/test_cli.py`.

**Interfaces:**
- Consumes: Task 3 `memory_files`, Task 1 `merge_lines`.
- Produces:
  - `memory.settle(path: str, old: str, new: str, *, how: str, ws=None, confirmed=False) -> dict`, with `how` in `same`, `replaced`, `rejected`, `both`.
  - CLI on `update`: `--settle OLD`, `--with NEW` (dest `with_line`), `--as` (dest `settle_as`, choices above), `--confirmed`. `--text` is not needed when `--settle` is given.
  - History rows (text without the leading `- `):
    - removed line: `<start> to <today> | <file> | <removed> | superseded_by <src>`, `rejected_for <src>` or `merged_into <file>`;
    - when the survivor's text changed: `<today> | <file> | <survivor before> | settle_changed_to <survivor after>`, written right after it.
  - `.atlas/reviewed.md`: `- <today> <key-a> <key-b>`, where a key is the first 12 hex characters of SHA-1 over `repr(safe_key)`, the pair sorted. `memory.is_reviewed(target, a: Line, b: Line) -> bool`.
  - Whole-file `update` and `create` on a memory file: new lines get `(added <today>)` when undated, and `similar` and `warnings` are returned. A line that matches an old line except for a dropped frequency gets its frequency back.
- Errors: `line_not_found` (missing or changed), `line_not_unique`, `needs_confirmation` (team without `--confirmed`), `secret_detected`.

- [ ] **Step 1: Write the failing tests.**

```python
def test_settle_replaced_moves_old_to_history_with_range(sample): ...
    # row "2026-10-02 to 2026-12-22 | memory.md | <old> | superseded_by user"
def test_settle_rejected_removes_new_keeps_old_exactly(sample): ...
def test_settle_same_merges_counts_and_keeps_new_position(sample): ... # old in notes.md, new in memory.md
def test_settle_both_recorded_and_not_raised_again(sample): ...
def test_settle_keeps_important_from_old(sample): ...
def test_settle_refuses_when_line_changed(sample): ...  # hand edit; file unchanged; error line_not_found
def test_settle_team_needs_confirmed(sample, team): ...
def test_settle_keeps_crlf(sample): ...
def test_settle_blocks_secret_in_with(sample): ...
def test_update_fills_dates_and_restores_dropped_frequency(sample): ...
def test_cli_update_settle_json(sample, capsys): ...
def test_mcp_atlas_update_has_settle_options(): ...     # mcp_server.build_tools() lists settle, with_line, settle_as, confirmed
```

- [ ] **Step 2:** Run the tests. Expected: fail.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run `.venv/bin/python -m pytest -q`. Expected: all pass.
- [ ] **Step 5:** Commit: `git commit -am "Update: settle a conflict as same, replaced, rejected or both; date new lines in whole-file writes"`

### Task 5: Dreaming merges repeats and lists what needs review

**Files:** Modify `dream.py`. Test: `tests/test_dream.py`.

**Interfaces:**
- Consumes: `memory.memory_files`, `memory.is_reviewed`, Task 1 functions.
- Produces:
  - `_Unit.owns(p)` is also true for subject files (`type: subject`).
  - `_merge_repeats(u)` replaces `_dedupe`: across all memory files in the level, safe repeats (strict in a team) merge by `merge_lines`. The survivor keeps the position of the copy in the file nearest the top (`memory.md`, then `notes.md`, then newer year files). History rows: `dream clean: merged into <file>` per removed line, plus `dream clean: changed to <after>` when the survivor changed. Count key: `duplicates` (kept for the log).
  - `_conflicts` runs before `_merge_repeats` and merges copies by the same rules.
  - `_review(u) -> dict` with `similar_pairs`, `undated`, `stale` (each a list of `{file, line_no, raw}`, pairs as `{a, b}`), leaving out pointers, sensitive lines and reviewed pairs. Compare only lines that share a link, tag or meaningful word. The dream result puts it under `units[name]["review"]`; the log gets one count line.

- [ ] **Step 1: Write the failing tests.** Rename `test_duplicates_removed_archived_and_undone` to cover the new reason. Add:

```python
def test_dream_merges_safe_repeats_across_memory_and_year_files(alpha): ...
def test_dream_merge_keeps_newer_date_and_count(alpha): ...   # today the first copy wins; now newer date kept
def test_dream_never_merges_similar_lines(alpha): ...         # 14 Jan and 21 Jan both stay, listed as a pair
def test_dream_review_lists_undated_and_stale(alpha): ...      # status 40 days old listed; decision 400 days old not
def test_dream_review_skips_reviewed_pairs(alpha): ...
def test_dream_merge_undo_restores_exactly(alpha): ...
```

- [ ] **Step 2:** Run `.venv/bin/python -m pytest tests/test_dream.py -q`. Expected: the new tests fail.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run `.venv/bin/python -m pytest -q`. Expected: all pass, including `test_second_run_is_stable`.
- [ ] **Step 5:** Commit: `git commit -am "Dreaming: merge safe repeats across memory files, keep newer dates, list pairs and stale lines"`

### Task 6: Overflow into subject and year files

**Files:** Modify `dream.py`. Test: `tests/test_dream.py`.

**Interfaces:**
- Consumes: Task 5 `owns`, Task 1 `parse_line`, `format_line`.
- Produces `_overflow(u)` with these rules:
  - `memory.md` over its limit: the biggest subject (first link, else first tag other than `important`) moves, leaving out `#important`, `[pointer]` and `[sensitive]` lines. If only important lines are left over the limit, write a note and move nothing.
  - Destination: `<Subject>/notes.md` when missing or `type: subject`, else `<Subject>/atlas-notes.md`. New files get front matter `title: <Subject>`, `type: subject`, `tags: []`, `aliases: []`.
  - A subject file over the limit keeps its undated lines plus its newest dated lines up to the limit. The rest move to `<stem>-<year>.md` by each line's year (`notes-2026.md`, `atlas-notes-2026.md`), with front matter `title: <Subject> <year>`, `type: subject` and a `## Relations` section with `- part_of [[<Subject>]]`.
  - Subject and year files are sorted newest first, undated last, keeping `## Relations` at the end.
  - One pointer per subject in `memory.md`, replaced each run: `- [pointer] <Subject>: <N> lines in [[<Subject>]], <earliest> to <latest> (updated <today>)`. Leave out the date range when there are no dated lines.
  - History: each moved line `dream overflow to <dest rel>`; the pointer `dream pointer: replaced by <new pointer>`, with the old pointer or `(none)` as text.

- [ ] **Step 1: Write the failing tests.** Update `test_overflow_moves_largest_subject` for the new pointer text. Add:

```python
def test_overflow_keeps_important_lines(alpha): ...
def test_overflow_only_important_left_writes_note(alpha): ...
def test_overflow_uses_atlas_notes_when_user_owns_notes(alpha): ...  # user notes.md byte-for-byte unchanged
def test_notes_over_limit_split_by_line_year(alpha): ...             # 2025 lines -> notes-2025.md, part_of relation
def test_subject_files_sorted_newest_first(alpha): ...
def test_one_pointer_per_subject_updated(alpha): ...                 # two runs leave one pointer
def test_overflow_skips_sensitive_lines(alpha): ...
def test_search_and_similar_find_year_file_lines(alpha): ...
```

- [ ] **Step 2:** Run the tests. Expected: fail.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run `.venv/bin/python -m pytest -q`. Expected: all pass.
- [ ] **Step 5:** Commit: `git commit -am "Overflow: keep important lines, subject notes and year files named by date, one pointer per subject"`

### Task 7: Undo

**Files:** Modify `dream.py`, `cli.py` (`admin undo --line`). Test: `tests/test_dream.py`.

**Interfaces:**
- Consumes: the history reasons from Tasks 4, 5 and 6.
- Produces `dream.undo(date, *, ws=None, line: str | None = None)`:
  - Without `line`: reverses every `dream ...` row of that date, including `dream overflow to` (removes the line from the destination, puts it back in the row's file), `dream pointer` (restores or removes the pointer) and `dream clean: changed to` (puts the before text back). Settle rows are never touched.
  - With `line`: reverses one settle. It finds the latest row whose text equals the line and whose reason is `superseded_by`, `rejected_for` or `merged_into`, puts the line back, applies a following `settle_changed_to` row, and removes both rows. Error `line_not_found` when no row or the survivor has changed.

- [ ] **Step 1: Write the failing tests.**

```python
def test_undo_reverses_overflow_and_pointer(alpha): ...   # memory.md byte-for-byte as before the run
def test_undo_by_date_skips_settled_lines(alpha): ...
def test_undo_line_reverses_one_settle(alpha): ...         # both lines back as before, rows gone
def test_undo_line_refuses_if_survivor_changed(alpha): ...
```

- [ ] **Step 2:** Run the tests. Expected: fail.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run `.venv/bin/python -m pytest -q`. Expected: all pass.
- [ ] **Step 5:** Commit: `git commit -am "Undo: reverse overflow moves and pointers; undo one settled line with --line"`

### Task 8: Map at session start

**Files:** Modify `index.py` (if Task 2 did not add the column), `memory.py` (`load`). Test: `tests/test_memory.py`, `tests/test_index.py`.

**Interfaces:**
- Consumes: Task 2 `files.description` column, Task 3 `memory_files`.
- Produces: `memory.map_for(conn, root, target) -> dict` with keys `level`, `reads_me`, `reference` (list of `{path, type, description}`), `subjects` (list of `{name, files, lines, first, last}`), `tags` (list of `{tag, count}`, at most 10), `important` (int), `workspaces` (Self only: list of `{name, type, purpose}`), and `text` (at most 40 lines, as in spec section 10). `load()` adds `map` to its result and a `=== Map ===` part before `=== memory.md ===`.

- [ ] **Step 1: Write the failing tests.**

```python
def test_map_lists_reference_files_with_description(sample): ...   # Standards/coding.md with description shown; one without is not
def test_map_groups_by_type(sample): ...
def test_map_subjects_with_counts_and_range(sample): ...
def test_map_top_tags_and_important(sample): ...
def test_map_self_lists_workspaces_with_purpose_not_contents(sample): ...  # purpose from AGENTS.md description, else "- Purpose:"
def test_map_workspace_never_shows_other_workspaces(sample, team): ...
def test_map_hides_sensitive_archive_and_toolkit(sample): ...
def test_map_capped_at_40_lines(sample): ...
def test_map_rebuilt_after_db_deleted(sample): ...
def test_fetch_message_has_map_section(sample): ...
```

- [ ] **Step 2:** Run the tests. Expected: fail.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run `.venv/bin/python -m pytest -q`. Expected: all pass.
- [ ] **Step 5:** Commit: `git commit -am "Map: where things are, built from the index at session start"`

### Task 9: Skill, docs and release files

**Files:** `skills/atlas/SKILL.md`, `skills/atlas/references/formats.md`, `skills/atlas/references/commands.md`, `skills/atlas/scripts/atlas_cli/templates/mcp_instructions.md`, `skills/atlas/scripts/atlas_cli/templates/coding_AGENTS.md`, `docs/GUIDE.md`, `docs/CONTEXT-ARCHITECTURE.md`, `docs/context-architecture.html`, `AGENTS.md`, `skills/atlas/scripts/atlas_cli/__init__.py`, `.claude-plugin/plugin.json`, `dist/atlas.plugin`. Test: `tests/test_skill.py`.

- [ ] **Step 1:** Skill and MCP instructions: add a `description` (what it is, when to read it) when creating a reference file; the line order and eight types; `src: user` when the user said it, `inferred` for guesses; `#important` only when the user says so; after every add, read `similar` and settle (outcome table, conflict rules from spec section 4); add again when the user or a real source confirms a known memory; when you run dreaming, settle the listed pairs and ask when unclear; change a fact with add and settle, not a whole-file rewrite.
- [ ] **Step 2:** Docs: line format, frequency, `--since` and `--before`, `update --settle`, `admin undo --line`, overflow to `notes.md` and year files (correct the main spec's old `memory.md` example), cleanup lists. Keep the Markdown and HTML specs in sync. Update the repo `AGENTS.md` sections on line format, dreaming scope (subject files) and overflow.
- [ ] **Step 3:** Set `__version__ = "0.3.0"` and the same in `plugin.json`. Run `python3 scripts/build_plugin.py`.
- [ ] **Step 4:** Run `.venv/bin/python -m pytest -q`. Expected: all pass, including `tests/test_skill.py`.
- [ ] **Step 5:** Commit: `git commit -am "Docs and skill: memory lines, settling, overflow by year; version 0.3.0"`

### Task 10: Final check

- [ ] **Step 1:** In a scratch memory (`ATLAS_HOME` in a temp folder), run the Friday to Monday example from the spec end to end with the CLI: add, repeat, settle as replaced, dream, undo `--line`. Each step's output should match the spec.
- [ ] **Step 2:** Skill check: give an AI the new skill text and the 30 `PAIRS` as add results. Expected: no wrong `replaced` or `same`.
- [ ] **Step 3:** Time `atlas search` on 5,000 generated files. Expected: under 100 ms.
- [ ] **Step 4:** Run `.venv/bin/python -m pytest -q`. Expected: all pass.
- [ ] **Step 5:** Push the branch and open a PR that says it brings 0.3.0 and a release follows the merge. Only after the owner says so.
