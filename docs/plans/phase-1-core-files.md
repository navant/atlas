# Milestone 1: Files and Index Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `atlas setup` creates Self, optional workspaces and `atlas.db` in one command. After that a user can `add`, `load`, `remember`, `replace`, `forget`, `history`, `archive`, `search` and `status` from the CLI. This merges spec build phases 1 and 2 (minus `related`, `backlinks`, `tags`, which come next).

**Architecture:** Plain Markdown files are the truth. `atlas.db` (SQLite, FTS5) is a cache rebuilt from them. Every write goes file first, then history, then a reindex of that one file. Every read goes to the db and rechecks each hit against its file. Config is JSON.

**Tech Stack:** Python 3.10 or later, standard library only (`sqlite3`, `json`, `argparse`, `pathlib`). `pytest` for dev. GitHub Actions CI.

**Spec:** [docs/CONTEXT-ARCHITECTURE.md](../CONTEXT-ARCHITECTURE.md). Sections: 1 to 4, 3.2, 7, 8, 11, 13.1, 13.4.

## Global Constraints

- Standard library only at runtime. Cross-platform. No shell scripts. `pathlib` for all paths.
- Markdown is the truth. Deleting `atlas.db` changes nothing but speed: the next command rebuilds it.
- Nothing old is deleted. Replaced or removed lines go to `Archive\history.md` before the file changes.
- Fixed items in every workspace (5): `workspace.json`, `AGENTS.md`, `memory.md`, `Archive\history.md`, `.atlas\`. Self also has `me.md` and `workspaces.json`.
- Line format: `- [category] text #tag [[Link]] (src: <ref>, <date>)`. Front matter keys: `title`, `type`, `tags`, `aliases`.
- A workspace reads itself plus `self\me.md` (when `reads_self` lists `me.md`), `self\AGENTS.md` and `self\Skills\`. A team workspace reads itself plus `self\AGENTS.md` and `self\Skills\`, never `me.md` or `memory.md`.
- `atlas.db` lives in the local data dir, never in the synced root. Lines tagged `[sensitive]` and files with `sensitive: true` are never put in `text_fts`.
- Every command returns a dict with `ok` and `message`. `--json` prints it. Exit codes: 0 ok, 1 domain error (`{"ok": false, "error": "<code>", "message": "..."}`), 2 usage.
- No em dashes, en dashes, or `--` as punctuation in any text.

## Decisions

| # | Decision | Chosen |
|---|---|---|
| D1 | Config format | JSON: `config.json` (local), `workspaces.json` (Self), `workspace.json` (each workspace). Front matter in `.md` files stays YAML-style, parsed by a small flat `key: value` and `[a, b]` reader |
| D2 | Python floor | 3.10 |
| D3 | Templates | `atlas_cli/templates/` inside the package |
| D4 | Test hooks | `ATLAS_HOME` sets the local data dir. `ATLAS_TODAY` sets today's date. `ATLAS_WORKSPACE` is the default `--ws` |
| D5 | Workspace `load` Skills | Its own `Skills\` plus Self's `Skills\`. A workspace may read only `me.md`, `AGENTS.md` and `Skills\` from Self. Spec section 1 updated to say so |
| D6 | Nightly job | `setup` reports it as not registered. Registration lands with the nightly milestone. `archive` is a standalone command now, and the nightly routine will call the same function later |

Local data dir: `ATLAS_HOME`, else `%LOCALAPPDATA%\atlas`, `~/Library/Application Support/atlas`, or `$XDG_DATA_HOME/atlas` (default `~/.local/share/atlas`).

## Review Focus

1. **CRLF files.** A `memory.md` saved with CRLF must parse, and writes keep CRLF. (Task 2)
2. **Ambiguous `replace`.** Zero or several matches: fail, change nothing. (Task 5)
3. **Repeated `remember`.** The same line twice gives no duplicate. (Task 5)
4. **Hand edits and a deleted db.** A file edited outside atlas, or `atlas.db` deleted, still gives correct search results. (Task 3 and Task 6)
5. **Hand-deleted fixed file.** `status` reports it. `load` and `search` do not crash. (Task 4 and Task 6)
6. **Wrong `--ws`, and odd paths.** Unknown workspace gives a clear error. A root with spaces and non-ASCII characters works. (Task 1 and Task 4)

## Files

```
pyproject.toml    .github/workflows/ci.yml
atlas_cli/
  __init__.py  __main__.py
  errors.py      AtlasError
  config.py      local dir, config.json, workspaces.json, resolve_target
  files.py       front matter, Line, newline-safe read/write, history, today()
  scan.py        check_write seam (no-op now, secrets in a later milestone)
  db.py          schema, reindex, freshness, search
  commands.py    setup, add, status, load, remember, replace, forget, show_history, search
  cli.py         argparse and output
  templates/     AGENTS.md, me.md, memory.md
tests/           conftest.py, one test file per module, fixtures/sample_root/
```

---

### Task 1: Scaffold, CI, config

**Files:** Create `pyproject.toml`, `.github/workflows/ci.yml`, `atlas_cli/{__init__,__main__,errors,config,cli}.py`, `tests/conftest.py`, `tests/test_config.py`. Modify `.gitignore`, `AGENTS.md` (layout: templates path, module list, JSON config).

**Interfaces:**
- Produces:
  - `errors.AtlasError(code: str, message: str)`.
  - `config.local_dir() -> Path`; `config.read_config() -> dict`; `config.write_config(cfg: dict) -> None`; `config.get_root() -> Path` (raises `AtlasError("not_set_up", ...)`).
  - `@dataclass Workspace: name: str; type: str; path: Path; bot: str | None`.
  - `config.load_workspaces(root: Path) -> list[Workspace]`; `config.save_workspaces(root: Path, items: list[Workspace]) -> None`. Relative paths resolve against `root`.
  - `@dataclass Target: name: str; type: str; dir: Path` (Self is `name="self", type="self"`).
  - `config.resolve_target(root: Path, ws: str | None) -> Target`. `None` falls back to `ATLAS_WORKSPACE`, then Self. Unknown name raises `AtlasError("workspace_not_found", ...)` listing known names.
  - `cli.main(argv: list[str] | None = None) -> int` (skeleton: `--version`).
  - conftest fixtures: `root` (temp dir whose name has a space and a non-ASCII character), autouse `atlas_env` (sets `ATLAS_HOME` to a temp dir, `ATLAS_TODAY=2026-12-22`).

- [ ] **Step 1: Write failing tests** in `tests/test_config.py`: `test_local_dir_honors_atlas_home`, `test_config_roundtrip`, `test_get_root_not_set_up`, `test_workspaces_roundtrip_relative_and_absolute` (the three workspaces from spec section 11, team path stays absolute), `test_resolve_target_default_self`, `test_resolve_target_env_workspace`, `test_resolve_target_unknown_lists_known_names` (`code == "workspace_not_found"`, `"alpha"` in message).
- [ ] **Step 2: Run** `pytest tests/test_config.py -v`. Expected: FAIL (module not found).
- [ ] **Step 3: Implement** `errors.py`, `config.py`, the `cli.main` skeleton and `__main__.py`.
- [ ] **Step 4: Write `pyproject.toml`** (name `atlas-context`, `requires-python = ">=3.10"`, script `atlas = "atlas_cli.cli:main"`, dev extra `pytest`, package data `atlas_cli/templates/*`) and `ci.yml` (matrix windows, macos, ubuntu; Python 3.10 and 3.12; `pip install -e .[dev]`; `pytest`).
- [ ] **Step 5: Update AGENTS.md** layout line. Run `pytest -v` (PASS) and `python -m atlas_cli --version` (prints `0.1.0`).
- [ ] **Step 6: Commit** `Scaffold package, CI, and JSON config`.

---

### Task 2: File primitives and history

**Files:** Create `atlas_cli/files.py`, `atlas_cli/scan.py`, `tests/test_files.py`.

**Interfaces:**
- Consumes: `AtlasError`.
- Produces:
  - `files.today() -> str` (`ATLAS_TODAY` or the real date, `YYYY-MM-DD`).
  - `files.read_text(path: Path) -> tuple[str, str]` returns `(text, newline)`; newline is `"\r\n"` if the file has any CRLF, else `"\n"`. Handles a BOM. Missing file raises `AtlasError("file_missing", ...)`.
  - `files.write_text(path: Path, text: str, newline: str) -> None` (UTF-8, no BOM, temp file plus `os.replace`, creates parent dirs).
  - `files.split_front_matter(text: str) -> tuple[dict, str]`; `files.join_front_matter(meta: dict, body: str) -> str`. Supports flat `key: value`, `true/false`, and `[a, b]` lists only.
  - `@dataclass Line: raw: str; category: str | None; text: str; tags: list[str]; links: list[str]; src: str | None; date: str | None; sensitive: bool`.
  - `files.parse_line(raw: str) -> Line | None` (`None` if not a `- ` bullet; `[[Title#Heading]]` link target is `Title`).
  - `files.bullet_lines(path: Path) -> list[tuple[int, Line]]` (1-based line numbers, body only).
  - `files.append_line(path: Path, raw: str, section: str | None = None) -> bool` (adds under `## section`, creating it if needed; returns `False` and does not write if an identical line exists).
  - `files.replace_line(path: Path, old_raw: str, new_raw: str | None) -> None` (`None` removes; raises `AtlasError("line_not_found", ...)` if absent).
  - `files.history_append(path: Path, *, started: str | None, ended: str, file: str, text: str, reason: str) -> None` writes `- <started> to <ended> | <file> | <text> | <reason>` (no `<started> to ` when `None`), creating front matter `title: <dir name> history`, `type: history` if the file is empty.
  - `files.history_read(path: Path) -> list[dict]` keys `started, ended, file, text, reason`.
  - `scan.check_write(text: str) -> str` returns `text` unchanged.

- [ ] **Step 1: Write failing tests** in `tests/test_files.py`: `test_parse_line_spec_example` (the `[decision]` line from spec 3.2: category, tags `["budget"]`, links `["Initiative one"]`, src `mail:M004`, date `2026-12-18`), `test_parse_line_no_category`, `test_parse_line_sensitive`, `test_parse_non_bullet_none`, `test_front_matter_roundtrip`, `test_crlf_parses_and_write_keeps_crlf` (Review Focus 1), `test_bom_reads`, `test_append_line_idempotent`, `test_append_line_creates_section`, `test_replace_line_missing_raises`, `test_unicode_roundtrip`, `test_history_append_range_and_single_date`, `test_history_read_spec_sample` (rows from spec section 11), `test_history_creates_front_matter`.
- [ ] **Step 2: Run** `pytest tests/test_files.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement** `files.py` and `scan.py`. Regexes: `\[([^\]]+)\]` category at start, `#([\w-]+)`, `\[\[([^\]#|]+)`, `\(src: ([^,)]+), (\d{4}-\d{2}-\d{2})\)`.
- [ ] **Step 4: Run** the same command. Expected: PASS.
- [ ] **Step 5: Commit** `Add line, front matter, and history primitives`.

---

### Task 3: SQLite index

**Files:** Create `atlas_cli/db.py`, `tests/test_db.py`.

**Interfaces:**
- Consumes: `config.*`, `files.*`.
- Produces:
  - `db.connect() -> sqlite3.Connection` opens `local_dir()/atlas.db`, creates all tables from spec section 7 if missing: `workspaces, files, lines, tags, links, text_fts (FTS5), ledger, hits`. Column names exactly as the spec. `lines` has an integer primary key `id`.
  - `db.reindex(conn, root: Path, only: Path | None = None) -> dict` returns `{"files": n_changed, "removed": n_gone}`. Walks Self plus every registered workspace (or just `only`), skips `.atlas\`. A file is reindexed when its modified time or size differs from the `files` row. Fills `workspaces`, `files` (title, type, aliases, hash, archived, sensitive), `lines` (state `past` for lines under `Archive\`, else `current`), `tags` (line tags, plus front matter tags with `line_id` null), `links` (relation `relates_to` for inline links, the word for lines under `## Relations`), and `text_fts` (current, non-sensitive lines and file text only). Rows for deleted files are removed. Each row carries its level: `me` for `me.md`, else `self`, the workspace name, or `team:<name>`.
  - `db.ensure_fresh(conn, root: Path) -> None` runs `reindex` (cheap when nothing changed).
  - `db.query(conn, text: str, *, levels: list[str], past: bool, sensitive: bool, tag: str | None, category: str | None, limit: int) -> list[dict]` keys `file, level, line_no, category, text, src, date, state, tags, links`. FTS5 match on `text`; empty `text` with a filter lists all lines matching the filter. `levels` is a list of level names to include (`self`, `me`, a workspace name, or `team:<name>`); the caller decides the scope. `sensitive=True` additionally scans `[sensitive]` lines directly from `lines` (they are not in FTS).
  - `db.recheck(hit: dict, root: Path) -> bool` true if the hit's line still exists at that file and line text.

- [ ] **Step 1: Write failing tests** in `tests/test_db.py` using the sample root from Task 2's spec examples built by a small helper in `conftest.py` (`make_root(root)` writes Self plus workspace `alpha` with the spec section 11 `memory.md`, `brief.md`, `history.md`): `test_connect_creates_all_tables_and_fts5`, `test_reindex_indexes_lines_tags_links`, `test_reindex_only_changed_files` (second run returns `files: 0`; touching one file returns `files: 1`), `test_reindex_removes_deleted_file_rows`, `test_front_matter_tags_have_null_line_id`, `test_relations_section_becomes_typed_links`, `test_link_without_page_has_null_target_file` (`[[Person X]]`), `test_archive_lines_are_past`, `test_sensitive_line_not_in_fts`, `test_query_level_isolation` (alpha query never returns Self `memory.md` lines), `test_query_tag_and_category_filters`, `test_recheck_false_after_hand_edit`, `test_delete_db_rebuilds_same_results` (Review Focus 4: delete `atlas.db`, reconnect, reindex, same query results).
- [ ] **Step 2: Run** `pytest tests/test_db.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement** `db.py`. Use one transaction per `reindex` call. Hash is SHA-256 of file bytes.
- [ ] **Step 4: Run** the same command. Expected: PASS.
- [ ] **Step 5: Commit** `Add SQLite schema, indexer, and query`.

---

### Task 4: `setup`, `add`, `status`

**Files:** Create `atlas_cli/commands.py`, `atlas_cli/templates/{AGENTS.md,me.md,memory.md}`, `tests/test_setup.py`. Modify `cli.py`.

**Interfaces:**
- Consumes: `config.*`, `files.*`, `db.*`.
- Produces:
  - `commands.setup(root: Path, workspaces: list[str] | None = None) -> dict`. One run creates: `self\` with `workspaces.json`, `AGENTS.md` (spec section 11 text), `me.md`, `memory.md`, `Archive\history.md`, `.atlas\ledger\`, `.atlas\secrets\`, `CLAUDE.md` (one line: `See AGENTS.md.`); writes `config.json` in the local data dir; creates `atlas.db`; creates each named personal workspace (same as `add`); indexes everything. Never overwrites an existing file. Safe to re-run. Returns `{ok, message, root, db, created: [...], skipped: [...], nightly: "not registered"}`.
  - `commands.add(name: str, type: str = "personal", bot: str | None = None, path: Path | None = None, members: list[str] | None = None) -> dict`. Creates the 5 fixed items plus `CLAUDE.md`. Default path `root\workspaces\<name>` or `root\teams\<name>`. Personal `workspace.json` has `reads_self`, `limits`, `stale_days` as in spec section 11. Team has `members` (ids) and `nightly_runner: ""`. Name must match `^[a-z0-9][a-z0-9-]*$` (`AtlasError("bad_name")`); duplicate raises `AtlasError("workspace_exists")`. Updates `workspaces.json`, indexes the new files.
  - `commands.status() -> dict` returns `{ok, message, root, db: {path, exists, files, lines}, workspaces: [{name, type, path, memory_lines, missing: [...]}], self: {memory_lines, missing}}`. A registered path that is gone lists `missing: ["<workspace folder>"]`. Does not crash on missing fixed files (Review Focus 5).
  - CLI: `atlas setup --root DIR [--workspace NAME ...]`, `atlas add NAME [--type personal|team] [--bot B] [--path DIR] [--members a,b]`, `atlas status`, global `--json`.

- [ ] **Step 1: Write failing tests** in `tests/test_setup.py`: `test_setup_creates_self_layout_and_db` (every fixed path from spec section 2 exists, `atlas.db` exists in `ATLAS_HOME` and not in the root), `test_setup_with_workspaces_flag`, `test_setup_twice_keeps_user_edits` (edit `me.md`, re-run, content kept, `skipped` non-empty), `test_setup_root_with_space_and_unicode` (Review Focus 6), `test_add_personal_creates_five_fixed_items`, `test_add_team_with_members_and_external_path`, `test_add_registers_and_indexes` (new workspace rows in the db), `test_add_duplicate_and_bad_name`, `test_status_before_setup_not_set_up`, `test_status_reports_missing_fixed_file_without_crash`, `test_cli_setup_json` (call `cli.main([...,"--json"])`, parse stdout, exit 0).
- [ ] **Step 2: Run** `pytest tests/test_setup.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement** `commands.setup`, `add`, `status`, the three templates, and CLI wiring with exit codes and `--json`.
- [ ] **Step 4: Run** `pytest -v`. Expected: PASS.
- [ ] **Step 5: Commit** `Add setup, add, and status`.

---

### Task 5: `remember`, `replace`, `forget`, `history`, `archive`

**Files:** Modify `atlas_cli/commands.py`, `atlas_cli/cli.py`. Create `tests/test_memory.py`.

**Interfaces:**
- Consumes: `config.resolve_target`, `files.*`, `scan.check_write`, `db.reindex`.
- Produces:
  - `commands.remember(text: str, *, src: str | None = None, ws: str | None = None, file: str = "memory.md", section: str | None = None) -> dict`. `file` is any path inside the target dir; one that resolves outside raises `AtlasError("path_outside_target")`. Text passes `scan.check_write`, is wrapped as `- <text>` if it is not already a bullet, and gets `(src: <src>, <today>)` appended when `src` is given and absent. Writes the file, then reindexes that file. Returns `{ok, message, status: "added" | "exists", path, line}`; a repeat returns `exists` and leaves the file byte-identical.
  - `commands.replace(old: str, new: str, *, src: str | None = None, ws: str | None = None, file: str = "memory.md") -> dict`. `old` matches bullet lines by substring. Zero matches: `AtlasError("line_not_found")`. Several: `AtlasError("ambiguous_match")` with the lines in the message. Both write nothing. Otherwise: append the old line to `Archive\history.md` (`started` is the old line's date if any, `ended` today, reason `superseded_by <src>` or `replaced by user`), then replace the line in place, then reindex.
  - `commands.forget(text: str, *, ws: str | None = None, file: str = "memory.md") -> dict` same matching, history reason `forgotten by user`, removes the line.
  - `commands.show_history(*, ws: str | None = None, limit: int = 20) -> dict` returns `{ok, message, entries}` newest first.
  - `commands.archive(path: str, *, ws: str | None = None) -> dict`. `path` is a folder inside the target, relative to it (for example `Initiatives\initiative-one`). Moves it whole to `Archive\<same relative path>`. Refuses `Archive\` itself, a path outside the target, a missing path, or a destination that already exists (`AtlasError("bad_archive_path")`). Appends one history row (`file` is the old relative path, `text` is `folder archived`, reason `archived by user`). Reindexes: the moved files become `state = past`, links to them still resolve and show as archived. Returns `{ok, message, from, to}`.
  - CLI: `atlas remember TEXT [--src] [--ws] [--file] [--section]`, `atlas replace OLD NEW [--src] [--ws] [--file]`, `atlas forget TEXT [--ws] [--file]`, `atlas history [--ws] [--limit]`, `atlas archive PATH [--ws]`.

- [ ] **Step 1: Write failing tests** in `tests/test_memory.py`: `test_remember_adds_line_with_src_and_today`, `test_remember_idempotent` (Review Focus 3: file bytes unchanged, status `exists`), `test_remember_rule_to_agents_md`, `test_remember_preference_to_me_md`, `test_remember_rejects_path_outside_target`, `test_remember_calls_scan_hook` (monkeypatch `scan.check_write`), `test_remember_updates_index` (a search finds it right away), `test_replace_archives_old_then_writes_new` (spec section 5 example: history row `2026-12-10 to 2026-12-22`, `superseded_by mail:M009`), `test_replace_ambiguous_changes_nothing` (Review Focus 2: hashes of `memory.md` and `history.md` unchanged), `test_replace_no_match_changes_nothing`, `test_replace_keeps_crlf`, `test_replace_marks_old_row_past_in_db`, `test_forget_moves_line_to_history`, `test_history_newest_first_and_limit`, `test_team_remember_stays_in_team_dir`, `test_unicode_text`, `test_archive_moves_folder_whole_and_reindexes_as_past`, `test_archive_writes_history_row`, `test_archive_rejects_missing_outside_and_existing_destination`, `test_archive_link_still_resolves_after_move` (a `[[Initiative one]]` link still returns the archived file).
- [ ] **Step 2: Run** `pytest tests/test_memory.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement** the four commands and CLI subcommands. Old line goes to history before the file is changed.
- [ ] **Step 4: Run** `pytest -v`. Expected: PASS.
- [ ] **Step 5: Commit** `Add remember, replace, forget, history, and archive`.

---

### Task 6: `load` and `search`

**Files:** Modify `atlas_cli/commands.py`, `atlas_cli/cli.py`. Create `tests/test_load_search.py`.

**Interfaces:**
- Consumes: `config.resolve_target`, `db.ensure_fresh`, `db.query`, `db.recheck`, `files.*`.
- Produces:
  - `commands.load(ws: str | None = None) -> dict`: `{ok, message, target, agents: [{level, path, text}], me: {path, text} | None, memory: {path, text}, skills: [{name, description, path}], warnings: [...]}`. `agents` is Self then the workspace (Self load: one entry). `me` for Self, and for a personal workspace only when `reads_self` has `me.md`; never for a team. Skills: `Skills\*\SKILL.md` of the target plus Self's (D5); each entry has `level` (`self` or the workspace name). A workspace skill with the same `name` as a Self skill wins. Missing `AGENTS.md` or `memory.md` gives `text: ""` plus a warning, not an exception.
  - `commands.search(text: str, *, ws: str | None = None, past: bool = False, sensitive: bool = False, tag: str | None = None, category: str | None = None, limit: int = 50) -> dict`: `{ok, message, method: "sqlite", hits: [{file, level, line_no, ...}]}`. Calls `ensure_fresh` first (this also rebuilds a deleted db), queries, drops hits that fail `recheck` (and reindexes their file). `past=False` skips `Archive\`. Scope: with no workspace (Self), search spans Self, `me.md` and every registered workspace, personal and team, and each hit carries a `level` key. `--ws NAME` narrows to that one workspace. A workspace searched as itself (`ATLAS_WORKSPACE` set, or `--ws`) sees only itself, plus `me.md` when `reads_self` allows it.
  - CLI: `atlas load [--ws]` (text mode prints each file under a header, then memory, then the skills list), `atlas search TEXT [--ws] [--past] [--sensitive] [--tag] [--category] [--limit]` (text mode: `<relative path>:<line_no>: <raw line>`).

- [ ] **Step 1: Write failing tests** in `tests/test_load_search.py`: load: `test_load_orders_self_then_workspace_agents`, `test_load_personal_includes_me_when_reads_self`, `test_load_excludes_me_when_reads_self_empty`, `test_load_team_never_includes_me_or_self_memory`, `test_load_lists_skills_with_description`, `test_load_workspace_includes_self_skills_and_workspace_wins_on_name_clash`, `test_load_team_includes_self_skills_but_not_self_memory`, `test_load_missing_memory_warns` (Review Focus 5), `test_load_unknown_ws_error` (Review Focus 6). search: `test_search_finds_memory_line`, `test_search_case_insensitive`, `test_search_skips_archive_unless_past`, `test_search_past_marks_history_rows_past`, `test_search_category_decision_in_alpha`, `test_search_sensitive_hidden_then_shown_with_flag` (the spec `Pricing agreed` line), `test_search_sees_hand_edit_without_reindex_command` (edit a file with a plain write, search finds the new text), `test_search_drops_hit_whose_line_was_edited_out`, `test_search_after_db_deleted` (Review Focus 4), `test_search_from_self_spans_all_workspaces_with_level_on_each_hit`, `test_search_ws_flag_narrows_to_one_workspace`, `test_search_as_workspace_never_returns_other_workspace_or_self_memory`, `test_search_from_self_includes_team_workspace`, `test_search_missing_fixed_file_no_crash`, `test_search_unicode_query`, `test_search_reports_method_sqlite`.
- [ ] **Step 2: Run** `pytest tests/test_load_search.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement** `load`, `search` and the CLI subcommands.
- [ ] **Step 4: Run** `pytest -v`. Expected: PASS.
- [ ] **Step 5: Commit** `Add load and search`.

---

### Task 7: Golden fixture and end-to-end check

**Files:** Create `tests/fixtures/sample_root/` (the spec section 11 files laid out as a root), `tests/test_golden.py`, `tests/test_e2e_cli.py`. Modify `AGENTS.md` (Repo status).

- [ ] **Step 1: Build the fixture** from spec section 11: `self/{workspaces.json,AGENTS.md,me.md}`, `workspaces/alpha/{workspace.json,memory.md,Initiatives/initiative-one/brief.md,Skills/session-prep/SKILL.md,Archive/history.md}`, `teams/team-one/workspace.json`. Copy text verbatim; replace `<root>` and `<shared dir>` with relative paths.
- [ ] **Step 2: Write `tests/test_golden.py`** (copy the fixture to a temp root, run `reindex`): `test_load_alpha_matches_spec`, `test_search_pricing_hidden_without_sensitive_flag`, `test_decisions_in_alpha_returns_two_lines`, `test_search_past_finds_four_sessions_decision`, `test_replace_review_meeting_matches_spec_history_row`, `test_backlink_rows_exist_for_person_x` (`links` table has `Person X` with null `target_file`), `test_status_lists_three_workspaces`.
- [ ] **Step 3: Write `tests/test_e2e_cli.py`** with `subprocess.run([sys.executable, "-m", "atlas_cli", ...])`, env `ATLAS_HOME` and `ATLAS_TODAY` set. One test, `test_new_user_flow`: `setup --root R --workspace alpha`, assert `atlas.db` exists; `remember "[decision] Pick option B" --src mail:M001 --ws alpha`; `search "option B" --ws alpha --json` finds it; `replace` it with a new line and `--src mail:M002`; `history --ws alpha --json` shows the old line; `load --ws alpha --json` returns the new line. This is the done-when check.
- [ ] **Step 4: Run** `pytest -v` locally (PASS). Push and confirm CI is green on Windows, macOS, Linux.
- [ ] **Step 5: Update AGENTS.md** Repo status: milestone 1 done, `pytest` is the test command, list of working commands.
- [ ] **Step 6: Commit** `Add golden fixture and end-to-end test`.

---

## Self-review

- **Coverage:** `setup` (Self, workspaces, db, index) T4; `add` T4; `status` T4; `remember`, `replace`, `forget`, `history` T5; `load`, `search` T6; db schema and freshness T3; done-when "search under 100 ms" is not measured here (add a benchmark in the next milestone).
- **Deferred on purpose:** `related`, `backlinks`, `tags` commands, `seen`, `record`, secrets and scan, `nightly`, `undo`, MCP and SKILL.md, consolidate. The tables for links, tags and ledger already exist.
- **Types:** `Target`, `Workspace`, `Line`, `AtlasError`, `resolve_target`, `check_write` are defined once (Tasks 1 and 2) and reused with the same names.
- **Open questions:** none.
