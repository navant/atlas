# Track A: Graph Commands and Ledger

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans (inline, TDD, one commit per task). You run in your own git worktree on your own branch. Do not merge, push, or touch files owned by other tracks (see Boundaries).

**Goal:** Add `atlas tags`, `atlas backlinks`, `atlas related` (spec sections 3.2, 7, 8) and the connector ledger `atlas seen`, `atlas record` (spec section 5), so two tools share reads and a bot loads only related lines.

**Architecture:** New modules `graph.py` and `ledger.py`, each with a command module in `atlas_cli/cmds/` (auto-discovered by `cli.py`, do not edit `cli.py`). The only shared file you edit is `db.py` (ledger ingest). The `links`, `tags`, `ledger` tables already exist. Files stay the truth: the ledger lives in `.atlas\ledger\<person>.jsonl`, the db row is derived.

**Tech Stack:** Python 3.10+, stdlib only. Spec: [docs/CONTEXT-ARCHITECTURE.md](../CONTEXT-ARCHITECTURE.md) sections 3.2, 5, 7, 8, 11, 12.

## How to run

- Venv for tests (shared, do not recreate): `C:/Users/navan/Code/atlas/.venv/Scripts/python.exe -m pytest -q` run with your worktree as the current directory. `pyproject.toml` sets `pythonpath = ["."]`, so your worktree's package is the one tested.
- Read first: `atlas_cli/commands.py` (patterns: `config.get_root`, `config.resolve_target`, `_search_levels`, `_rel`, `_reindex`), `atlas_cli/db.py`, `atlas_cli/cmds/core.py` (how a command module registers), `tests/conftest.py` (`sample`, `root` fixtures; `sample` is the spec section 11 workspace).
- Every command returns a dict with `ok` and `message`. Domain errors raise `AtlasError(code, message)`. `--json` prints the dict.

## Global Constraints

- Standard library only. Cross-platform. `pathlib`. No em dashes, en dashes, or `--` as punctuation in any text.
- Files are the truth. Never write sensitive text to `text_fts`. Respect visibility: search scope comes from `commands._search_levels(root, ws)` (Self sees all, a workspace sees itself plus `me` when allowed, team sees only itself).
- Lines tagged `[sensitive]` and past (archived) lines are hidden unless `--sensitive` / `--past`.
- Ledger summaries are written through `scan.check_write(text)` (a no-op now, secret blocking arrives in track B). Never write a ledger summary containing a newline.

## Boundaries

You own: `atlas_cli/graph.py`, `atlas_cli/ledger.py`, `atlas_cli/cmds/graph.py`, `atlas_cli/cmds/ledger.py`, `atlas_cli/db.py` (ledger ingest only), `tests/test_graph.py`, `tests/test_ledger.py`. Do not edit `commands.py`, `cli.py`, `scan.py`, `AGENTS.md`, docs, or `pyproject.toml`. Another track documents your commands at integration.

## Review Focus

1. A name that exists only as `[[Link]]` with no page (`Person X`) still returns its backlinks (spec section 11).
2. An alias (`init-one`) and the title (`Initiative one`) return the same results, case-insensitively.
3. `related` must terminate on cycles (A links B, B links A) and respect `--depth`.
4. A corrupt or half-written line in a `.jsonl` ledger must be skipped, not crash `seen` or reindex.
5. `seen` with a changed `modified` or `hash` must say `changed`, not `read`.
6. Visibility: a workspace never gets another workspace's ledger rows or links.

---

### Task 1: `tags` and `backlinks`

**Files:** Create `atlas_cli/graph.py`, `atlas_cli/cmds/graph.py`, `tests/test_graph.py`.

**Interfaces:**
- Consumes: `commands._search_levels(root: Path, ws: str | None) -> list[str]`, `commands._rel(root, path) -> str`, `db.connect()`, `db.ensure_fresh(conn, root)`.
- Produces:
  - `graph.tags(*, ws: str | None = None) -> dict` returns `{ok, message, tags: [{tag: str, count: int}]}` sorted by count descending then tag. Counts current, non-sensitive lines plus front matter tags (each file counts once per front matter tag).
  - `graph.backlinks(name: str, *, ws: str | None = None, past: bool = False, sensitive: bool = False) -> dict` returns `{ok, message, name, hits: [{file, rel, level, line_no, raw, relation, state}]}`. Match names case-insensitively against `links.target_name`, expanding the name to the title and aliases of any indexed file whose title or alias equals it. Ordered by state (current first), file, line number. Unknown names return `ok` with no hits and message `Nothing links to <name>.`
  - CLI: `atlas tags [--ws]`, `atlas backlinks NAME [--ws] [--past] [--sensitive]`.

- [ ] **Step 1: Write failing tests** in `tests/test_graph.py` using the `sample` fixture: `test_tags_counts_and_order` (assert `budget`, `people`, and front matter `training` appear; counts for `alpha` workspace scope), `test_backlinks_person_x_has_no_page` (hits include the sponsor fact in `memory.md`, the `[next]` line and the `sponsored_by` relation line in `brief.md`; no `Person X.md` exists), `test_backlinks_alias_and_title_equal` (`init-one` vs `Initiative one` vs `INITIATIVE ONE`), `test_backlinks_past_flag_includes_history` (the history rows in `Archive\history.md` appear only with `past=True`, state `past`), `test_backlinks_hides_sensitive_unless_flag`, `test_backlinks_unknown_name_is_empty_ok`, `test_backlinks_respects_visibility` (searching as `team-one` or another workspace never returns alpha lines), `test_cli_tags_and_backlinks_json`.
- [ ] **Step 2: Run** `pytest tests/test_graph.py -q`. Expected: FAIL (module not found).
- [ ] **Step 3: Implement** `graph.tags`, `graph.backlinks`, and `cmds/graph.py` with `register(sub, common)` following `cmds/core.py`. Use parameterised SQL joins over `links`, `lines`, `files`, `tags`.
- [ ] **Step 4: Run** the full suite. Expected: all PASS.
- [ ] **Step 5: Commit** `Add tags and backlinks`.

---

### Task 2: `related`

**Files:** Modify `atlas_cli/graph.py`, `atlas_cli/cmds/graph.py`, `tests/test_graph.py`.

**Interfaces:**
- Produces: `graph.related(name: str, *, depth: int = 2, relation: str | None = None, ws: str | None = None, past: bool = False, sensitive: bool = False) -> dict` returns `{ok, message, name, depth, things: [{name: str, distance: int}], lines: [{file, rel, level, line_no, raw, relation, from_thing, to_thing, state}]}`.
  - A thing is a file title (or a bare link target with no page). Edges: every link row is an edge from the thing named by its source file's title to `target_name`, usable in both directions. Walk breadth first from `name` (resolved through titles and aliases to a canonical thing, case-insensitive) up to `depth` hops. `lines` are the source lines of the edges walked. `relation` keeps only edges with that relation word.
  - `depth` outside 1 to 5 raises `AtlasError("bad_depth", ...)`. A visited set makes cycles terminate. Distance 0 is the start thing.
  - CLI: `atlas related NAME [--depth N] [--relation R] [--ws] [--past] [--sensitive]`.

- [ ] **Step 1: Write failing tests:** `test_related_depth_1_returns_direct_links` (from `Initiative one`: `Person X`, `Initiative two`, `session-prep` at distance 1), `test_related_depth_2_reaches_second_hop` (add a fixture file linking `Person X` to `Head of Operations` and assert it appears only at depth 2), `test_related_cycle_terminates` (two files linking each other), `test_related_relation_filter` (`--relation depends_on` returns only that edge), `test_related_alias_start`, `test_related_unknown_name_empty_ok`, `test_related_bad_depth`, `test_related_respects_visibility_and_sensitive_and_past`.
- [ ] **Step 2: Run** `pytest tests/test_graph.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement** `graph.related` (a Python BFS over rows fetched with one SQL query per hop is fine) and the CLI subcommand.
- [ ] **Step 4: Run** the full suite. Expected: PASS.
- [ ] **Step 5: Commit** `Add related`.

---

### Task 3: Ledger storage and `record`

**Files:** Create `atlas_cli/ledger.py`, `atlas_cli/cmds/ledger.py`, `tests/test_ledger.py`. Modify `atlas_cli/db.py`.

**Interfaces:**
- Consumes: `scan.check_write(text: str) -> str`, `config.resolve_target`, `files.today`.
- Produces:
  - `ledger.record(ref: str, summary: str, *, ws: str | None = None, modified: str | None = None, hash: str | None = None, by: str | None = None) -> dict` returns `{ok, message, ref, path}`. `ref` must match `^[a-z]+:\S+$` else `AtlasError("bad_ref")`. Summary: run through `scan.check_write`, collapse all whitespace to single spaces, reject empty (`empty_summary`), truncate to 500 characters with a trailing `...`. Appends one JSON object per line to `<target>\.atlas\ledger\<person>.jsonl` with keys `ref, modified, hash, read_at, read_by, summary` (`read_at` is a UTC ISO timestamp with `Z`, `modified` and `hash` null when not given). `person` is env `ATLAS_PERSON`, else `getpass.getuser()`, reduced to `[A-Za-z0-9_.-]`. `read_by` is `by`, else env `ATLAS_BOT`, else `person`. Creates folders as needed. Then reindexes the ledger into the db.
  - In `db.py`: add table `ledger_files(path TEXT PRIMARY KEY, modified INTEGER, size INTEGER)` to the schema. `db.reindex` also ingests every `.atlas\ledger\*.jsonl` of every unit: if a file's modified time or size changed (or it is new), delete the `ledger` rows for that unit and person (filename stem) and insert its valid rows (`workspace` is the level, `person` the stem). Invalid JSON lines and rows without a `ref` are skipped. Deleted ledger files remove their rows. `reindex(..., only=...)` is unchanged for markdown.
  - CLI: `atlas record REF --summary TEXT [--ws] [--modified ISO] [--hash H] [--by NAME]`.

- [ ] **Step 1: Write failing tests** in `tests/test_ledger.py`: `test_record_appends_jsonl_line_with_expected_keys`, `test_record_uses_person_and_bot_env` (set `ATLAS_PERSON`, `ATLAS_BOT`, assert file name and `read_by`), `test_record_collapses_whitespace_and_truncates`, `test_record_bad_ref_and_empty_summary`, `test_record_calls_scan_hook` (monkeypatch `scan.check_write`), `test_record_indexes_into_ledger_table`, `test_reindex_skips_corrupt_jsonl_lines` (Review Focus 4), `test_deleting_ledger_file_removes_rows`, `test_team_ledger_is_one_file_per_person` (two persons, two files, no write to each other's file), `test_record_never_writes_outside_target_ledger` (the file lands under `.atlas\ledger\` of the right workspace).
- [ ] **Step 2: Run** `pytest tests/test_ledger.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement** `ledger.record`, the schema addition and ingest in `db.py`, and `cmds/ledger.py` (`register` adds `record` now, `seen` in Task 4).
- [ ] **Step 4: Run** the full suite. Expected: PASS (existing db tests must still pass).
- [ ] **Step 5: Commit** `Add ledger storage and record`.

---

### Task 4: `seen`

**Files:** Modify `atlas_cli/ledger.py`, `atlas_cli/cmds/ledger.py`, `tests/test_ledger.py`.

**Interfaces:**
- Produces: `ledger.seen(ref: str, *, ws: str | None = None, modified: str | None = None, hash: str | None = None) -> dict` returns `{ok, message, ref, status: "unread" | "read" | "changed", summary: str | None, read_at: str | None, read_by: str | None}`. Uses the newest row (by `read_at`) for the ref in the target's level across all persons. No row: `unread`. Row exists and `modified` or `hash` was given and differs from the stored non-null value: `changed` (summary still returned). Otherwise `read`. Bad ref raises `bad_ref`. Never reads another level's rows.
  - CLI: `atlas seen REF [--ws] [--modified ISO] [--hash H]`. Text mode prints `read: <summary>`, `changed: ...` or `unread`.

- [ ] **Step 1: Write failing tests:** `test_seen_unread_then_read_after_record`, `test_seen_changed_when_modified_differs` (Review Focus 5), `test_seen_changed_when_hash_differs`, `test_seen_read_when_no_modified_given`, `test_seen_picks_newest_row_across_persons`, `test_two_tools_share_reads` (record as bot A via env, seen as bot B returns the summary: the spec section 12 step 3 flow), `test_seen_is_scoped_to_workspace` (record in alpha, unread in team or Self), `test_seen_bad_ref`, `test_cli_record_then_seen_json`.
- [ ] **Step 2: Run** `pytest tests/test_ledger.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement** `ledger.seen` and the CLI subcommand.
- [ ] **Step 4: Run** the full suite. Expected: PASS.
- [ ] **Step 5: Commit** `Add seen`.

---

## Done when

`pytest` is green in your worktree; `atlas backlinks "Person X"` returns the spec section 11 results; two shell sessions with different `ATLAS_BOT` share one ledger row. Report: branch name, commit list, test count, any rulings (decisions where this plan was ambiguous), and anything you could not finish.
