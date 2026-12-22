# Track B: Secrets and Scan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans (inline, TDD, one commit per task). You run in your own git worktree on your own branch. Do not merge, push, or touch files owned by other tracks (see Boundaries).

**Goal:** Secrets never reach a Markdown file, ledger, history or `atlas.db`. Writes that contain a secret are blocked, sensitive words add `[sensitive]`, `atlas secret set|get|list|rm` stores values in the OS keychain (personal) or `age` files (team), and `atlas scan` finds and fixes existing secrets and sensitive content (spec section 6).

**Architecture:** `scan.py` detects (patterns, Luhn, entropy, sensitive words) and is called by every write path through the existing `scan.check_write` seam. `secrets.py` is a small backend layer (keychain, age, plus a test-only memory backend). `scan_tree` in `scan.py` is the function the nightly routine will call later. Commands live in `atlas_cli/cmds/secrets.py` and `atlas_cli/cmds/scan.py` (auto-discovered, do not edit `cli.py`).

**Tech Stack:** Python 3.10+, stdlib only (`ctypes` for Windows Credential Manager, `subprocess` for `security`, `secret-tool`, `age`). Spec: [docs/CONTEXT-ARCHITECTURE.md](../CONTEXT-ARCHITECTURE.md) section 6, plus 3.1 and 12 step 4.

## How to run

- Venv for tests (shared, do not recreate): `C:/Users/navan/Code/atlas/.venv/Scripts/python.exe -m pytest -q` run with your worktree as the current directory.
- Read first: `atlas_cli/scan.py` (the no-op seam), `atlas_cli/commands.py` (`_as_bullet`, `remember`, `replace`), `atlas_cli/cmds/core.py` (how a command module registers), `tests/conftest.py`, `tests/test_memory.py::test_remember_calls_scan_hook`.
- Every command returns a dict with `ok` and `message`. Domain errors raise `AtlasError(code, message)`.

## Global Constraints

- Standard library only at runtime. `age` is an optional external binary. Cross-platform. No em dashes, en dashes, or `--` as punctuation in any text.
- A secret value must never appear in: any file under the root, any log or message, `atlas.db`, exception text, `--json` output (except the explicit `secret get`), test output on failure. Findings report file, line number and kind only.
- Markdown holds only `secret:<name>`. Names match `^[a-z0-9][a-z0-9_.-]*$`.
- Test-only hook: env `ATLAS_SECRET_BACKEND=memory` selects an in-process dict (reset by a fixture). Real keychain tests are skipped unless env `ATLAS_TEST_REAL_KEYCHAIN=1`. `age` tests are skipped when `age` is not on PATH.
- Sensitive classes (spec 6.1): Secret = API keys, tokens, passwords, private keys, connection strings, card numbers, government IDs. Sensitive = compensation, health, personal contact, HR, legal, confidential figures (via words you configure).

## Boundaries

You own: `atlas_cli/scan.py`, `atlas_cli/secrets.py`, `atlas_cli/cmds/secrets.py`, `atlas_cli/cmds/scan.py`, `tests/test_scan.py`, `tests/test_secrets.py`, and a small edit to `atlas_cli/commands.py` (`_as_bullet` and its call sites in `remember` and `replace` only) plus the one test that monkeypatches `scan.check_write` in `tests/test_memory.py` and `tests/conftest.py` (add the memory-backend fixture). Do not edit `cli.py`, `db.py`, `ledger.py`, `graph.py`, `AGENTS.md`, docs or `pyproject.toml`. Track A (`ledger.record`) will call `scan.check_write(text)` with one argument, so keep that signature working.

## Review Focus

1. No false positives on normal memory lines: source refs (`mail:M004`, `chat:C01/17348`, `file:F310`), dates, `[[links]]`, `#tags`, URLs without credentials, 40-char git SHAs, UUIDs, plain long words, file paths. A normal sample workspace (the spec section 11 files in `tests/conftest.py`) must scan clean.
2. A line with a secret is blocked as a whole write, with a message that names the fix (`atlas secret set <name>`) and never echoes the secret.
3. `scan_tree` must store the secret before rewriting the file; if storing fails the file stays untouched. Running it twice must not create a second secret for the same value.
4. `[sensitive]` is added once (never doubled) and a line that already has it is left alone. Sensitive word match is case-insensitive and whole word.
5. `secret get` of a missing name is a clean `AtlasError("secret_not_found")`, and `secret list` never prints values.
6. Windows: the keychain backend must round-trip a value with non-ASCII characters and a value longer than 512 bytes (Credential Manager limit is 2560 bytes: reject longer with `secret_too_large`).

---

### Task 1: Detection and the write-time check

**Files:** Modify `atlas_cli/scan.py`, `atlas_cli/commands.py`, `tests/test_memory.py`. Create `tests/test_scan.py`.

**Interfaces:**
- Produces in `scan.py`:
  - `@dataclass Finding: kind: str; start: int; end: int` (`kind` one of `key_prefix, private_key, jwt, password_assign, conn_string, card, national_id, entropy`).
  - `scan.find_secrets(text: str) -> list[Finding]` (spans of the secret value only, not the whole match; for `password=hunter2`, the span covers `hunter2`). Detects: provider prefixes (`AKIA[0-9A-Z]{16}`, `ghp_`/`gho_`/`ghs_`/`ghu_` + 36 or more, `github_pat_`, `xox[abprs]-`, `sk-` + 20 or more, `sk_live_`, `AIza` + 35, `glpat-`), `-----BEGIN ... PRIVATE KEY-----` blocks, JWTs (`eyJ...\.eyJ...\....`), `password|passwd|pwd|secret|token|api[_-]?key` followed by `=` or `:` and a non-space value of 4 or more characters that is not already a `secret:` reference, connection strings with credentials (`scheme://user:pass@host`), card numbers (13 to 19 digits with optional spaces or hyphens that pass the Luhn check), US SSN `\d{3}-\d{2}-\d{4}`, and high-entropy tokens (20 or more characters of `[A-Za-z0-9+/=_-]`, Shannon entropy at least 4.0, containing both letters and digits, not a path, URL, UUID, or 40/64-character hex string).
  - `scan.find_sensitive(text: str, words: Iterable[str]) -> list[str]` returns the matched words (case-insensitive, whole word).
  - `scan.sensitive_words(target_dir: Path | None) -> list[str]` reads `sensitive_words` from `<target_dir>\workspace.json`; missing or invalid file gives `[]`.
  - `scan.check_write(text: str, target_dir: Path | None = None) -> str`: if `find_secrets` finds anything, raise `AtlasError("secret_detected", "...")` whose message says what kinds were found, that nothing was written, and `store it with: atlas secret set <name>, then write secret:<name>`. Otherwise, if sensitive words match and the text has no `[sensitive]`, return the text with ` [sensitive]` inserted before a trailing `(src: ...)` part (or appended). Else return the text unchanged.
- In `commands.py`: `_as_bullet(text, src, target_dir=None)` passes `target_dir` through; `remember` and `replace` pass `target.dir`. Update the existing test that monkeypatches `scan.check_write` so its stub accepts `(text, target_dir=None)`.

- [ ] **Step 1: Write failing tests** in `tests/test_scan.py`. Positive cases (one test per kind, using obviously fake values built at runtime so no real-looking secret is committed, for example `"AKIA" + "ABCDEFGHIJKLMNOP"`): `test_detects_<kind>` for each kind, `test_password_assignment_span_covers_value_only`, `test_luhn_card_detected_but_random_16_digits_not`. Negative cases: `test_normal_memory_lines_have_no_findings` (feed every line of the spec section 11 sample files from `tests/conftest.py` constants plus source refs, git SHA, UUID, URLs, paths: expect no findings), `test_secret_reference_is_not_a_secret` (`secret:ticket-token`). Check: `test_check_write_blocks_and_never_echoes_secret` (message must not contain the value), `test_check_write_adds_sensitive_once_before_src`, `test_check_write_leaves_existing_sensitive_alone`, `test_sensitive_word_case_insensitive_whole_word` (`salary` matches, `salaryman` does not), `test_sensitive_words_from_workspace_json`, `test_remember_blocks_secret_and_writes_nothing` (file bytes unchanged), `test_remember_tags_sensitive_word_line`, `test_replace_blocks_secret_in_new_line`.
- [ ] **Step 2: Run** `pytest tests/test_scan.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement** `scan.py` and the `commands.py` edit.
- [ ] **Step 4: Run** the full suite. Expected: PASS.
- [ ] **Step 5: Commit** `Add secret and sensitive detection to writes`.

---

### Task 2: Secret store and `secret` commands

**Files:** Create `atlas_cli/secrets.py`, `atlas_cli/cmds/secrets.py`, `tests/test_secrets.py`. Modify `tests/conftest.py` (autouse-free fixture `memory_secrets` that sets `ATLAS_SECRET_BACKEND=memory` and clears the dict).

**Interfaces:**
- Consumes: `config.resolve_target`, `config.get_root`, `AtlasError`.
- Produces in `secrets.py`:
  - `secrets.set_secret(name: str, value: str, *, ws: str | None = None) -> dict`, `secrets.get_secret(name: str, *, ws: str | None = None) -> dict` (returns `{ok, name, value, message}`), `secrets.list_secrets(*, ws: str | None = None) -> dict` (names only), `secrets.rm_secret(name: str, *, ws: str | None = None) -> dict`.
  - Scope key: `self` for Self, the workspace name for personal workspaces. Personal and Self use the keychain backend with service `atlas` and account `<scope>:<name>`. Team workspaces use the age backend (Task 3). Backend choice: env `ATLAS_SECRET_BACKEND` (`memory`, `keychain`), default `keychain`.
  - Backends implement `put(scope, name, value)`, `get(scope, name) -> str | None`, `delete(scope, name) -> bool`, `names(scope) -> list[str]`. Windows: `ctypes` calls to `CredWriteW`, `CredReadW`, `CredDeleteW`, `CredEnumerateW` with target `atlas/<scope>/<name>`, value stored as UTF-16 blob, max 2560 bytes (`secret_too_large`). macOS: `security add-generic-password -U`, `find-generic-password -w`, `delete-generic-password`, `dump-keychain` is not allowed (use a names index stored as a JSON array in a second item `atlas/<scope>/__index__`). Linux: `secret-tool store|lookup|clear` with attributes `service atlas scope <scope> name <name>`, names index stored the same way. No backend available: `AtlasError("no_keychain", ...)` with install advice.
  - `secrets.store_auto(value: str, *, ws: str | None = None) -> str` stores under the next free `auto-NNNN` name (4 digits, max existing plus 1) and returns the name. Used by `scan_tree` in Task 4.
  - Name validation `^[a-z0-9][a-z0-9_.-]*$` else `bad_name`. Empty value: `empty_secret`.
  - CLI: `atlas secret set NAME [--ws] [--value V]` (when `--value` is omitted read the value from stdin: if stdin is a tty use `getpass`, else read all of stdin and strip one trailing newline), `atlas secret get NAME [--ws]` (text mode prints only the value), `atlas secret list [--ws]`, `atlas secret rm NAME [--ws]`. `--json` output of `set`, `list`, `rm` never contains the value.

- [ ] **Step 1: Write failing tests** in `tests/test_secrets.py` (all using the memory backend unless marked): `test_set_get_roundtrip_and_unicode`, `test_get_missing_raises_secret_not_found` (Review Focus 5), `test_list_returns_names_only`, `test_rm_then_get_missing`, `test_bad_name_and_empty_value`, `test_scopes_are_isolated` (same name in two workspaces, two values), `test_set_from_stdin_strips_one_newline` (call `cli.main` with a patched `sys.stdin`), `test_set_json_output_has_no_value`, `test_store_auto_numbers_from_max_plus_one`, `test_value_never_written_under_root` (after set, grep every file under the root for the value: none), `test_no_backend_error_message`, `test_windows_keychain_roundtrip_long_and_unicode_value` (skipif not win32 or no `ATLAS_TEST_REAL_KEYCHAIN`; cleans up after itself), `test_windows_keychain_rejects_over_2560_bytes`.
- [ ] **Step 2: Run** `pytest tests/test_secrets.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement** `secrets.py` and `cmds/secrets.py`. Never print or log the value outside `get`.
- [ ] **Step 4: Run** the full suite. Expected: PASS.
- [ ] **Step 5: Commit** `Add secret store and secret commands`.

---

### Task 3: Team secrets with `age`

**Files:** Modify `atlas_cli/secrets.py`, `tests/test_secrets.py`.

**Interfaces:**
- Produces: the age backend, used for team workspaces. `set`: encrypt the value to every `age_key` listed under `members` in the team's `workspace.json` with `age -r <key> ... -o <team>\.atlas\secrets\<name>.age`, value passed on stdin (never as an argument). `get`: `age -d -i <identity> <file>` where `<identity>` is `age_identity` in `config.json` (set through env `ATLAS_AGE_IDENTITY` for tests). `list`: names from `*.age` files. `rm`: delete the file. Missing `age` binary: `AtlasError("age_missing", ...)`. A team with no `age_key` members: `AtlasError("no_recipients", ...)`. A team `workspace.json` key list change means re-encrypting: add `atlas secret rekey [--ws]` that decrypts every secret with the identity and re-encrypts to the current members.
  - Personal and Self scopes never use `age`; team scope never uses the keychain.

- [ ] **Step 1: Write failing tests** (all `skipif` `age` or `age-keygen` is missing): `test_team_set_get_roundtrip` (generate an identity with `age-keygen` in a tmp dir, write its public key into the team `workspace.json`), `test_team_secret_file_is_encrypted_not_plaintext` (the `.age` file does not contain the value), `test_team_list_and_rm`, `test_team_rekey_after_member_change`, `test_team_no_recipients_error`, `test_age_missing_error` (works without age: monkeypatch `shutil.which` to return None, always runs).
- [ ] **Step 2: Run** `pytest tests/test_secrets.py -q`. Expected: FAIL for the always-run test, others skipped or failing.
- [ ] **Step 3: Implement** the age backend and `rekey`.
- [ ] **Step 4: Run** the full suite. Expected: PASS (skips are fine, report how many).
- [ ] **Step 5: Commit** `Add age backend for team secrets`.

---

### Task 4: `scan_tree` and `atlas scan`

**Files:** Modify `atlas_cli/scan.py`. Create `atlas_cli/cmds/scan.py`. Modify `tests/test_scan.py`.

**Interfaces:**
- Consumes: `secrets.store_auto`, `scan.find_secrets`, `scan.find_sensitive`, `scan.sensitive_words`, `config.load_workspaces`, `config.get_root`, `files.read_text/write_text`.
- Produces: `scan.scan_tree(*, ws: str | None = None, fix: bool = True) -> dict` returns `{ok, message, files_scanned: int, secrets: [{file, line_no, kind, name}], tagged: [{file, line_no, words}], errors: [{file, error}]}` with no secret values anywhere. With `ws=None` it covers Self and every registered workspace; with a name, only that one. Skips `.atlas\`, non-UTF-8 files (reported under `errors`), and files over 5 MB. For each Markdown line (every line, including `Archive\history.md`):
  - Secret found and `fix`: `secrets.store_auto(value, ws=<that workspace>)` first, then rewrite the line replacing each value span with `secret:auto-NNNN`, write the file with its original newline style, never write the value to `history.md`. If `store_auto` raises, leave the file untouched and report the error. The same value already stored under an `auto-*` name in that scope is reused (no second secret): compare by reading existing auto secrets.
  - Sensitive word found, no `[sensitive]` on the line, and `fix`: add `[sensitive]` (same placement as `check_write`).
  - `fix=False` only reports (`name` is null).
  - Lines inside a file whose front matter has `sensitive: true` are not tagged individually.
  - After fixing, reindex the touched files.
  - CLI: `atlas scan [--ws] [--dry-run]`. Text mode summarises counts and lists `file:line kind`, never values.

- [ ] **Step 1: Write failing tests:** `test_scan_tree_moves_secret_and_rewrites_line` (the file no longer contains the value, contains `secret:auto-0001`, `secret get auto-0001` returns it), `test_scan_tree_second_run_is_a_noop_and_reuses_secret`, `test_scan_tree_store_failure_leaves_file_untouched` (Review Focus 3: monkeypatch the backend to raise), `test_scan_tree_never_writes_value_to_history_or_db` (grep history and `atlas.db` bytes), `test_scan_tree_adds_sensitive_tag_once`, `test_scan_tree_dry_run_changes_nothing`, `test_scan_tree_keeps_crlf`, `test_scan_tree_skips_atlas_dir_and_reports_non_utf8`, `test_scan_tree_clean_sample_workspace_reports_nothing` (Review Focus 1), `test_scan_tree_scopes_secret_to_its_workspace`, `test_cli_scan_json_has_no_values`.
- [ ] **Step 2: Run** `pytest tests/test_scan.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement** `scan_tree` and `cmds/scan.py`.
- [ ] **Step 4: Run** the full suite. Expected: PASS.
- [ ] **Step 5: Commit** `Add scan_tree and atlas scan`.

---

## Done when

`pytest` is green in your worktree; `atlas remember "token=<fake>"` is blocked with nothing written; `atlas scan` moves a planted fake key into the (memory) store and leaves `secret:auto-0001`. Report: branch name, commit list, test count and skips, any rulings, and anything unfinished. Mention exactly which real-keychain behaviour you could not test on this machine.
