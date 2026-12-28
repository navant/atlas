# Testing, builds, release and conventions

## Testing strategy

One test file per module in `tests/` (about 540 test functions):

| File | Covers |
|---|---|
| `test_files.py` | front matter, line parsing and formatting, `safe_key`, `similarity`, `merge_lines`, history rows |
| `test_config.py` | local dir, `atlas.json` defaults, places, settings lookup |
| `test_index.py` | schema, freshness, FTS, tags, links, link resolution, query filters |
| `test_memory.py` | setup, workspaces, load and Map, every write, settle, link and tag hints, team guard, graph queries, ledger, init, pair, coding |
| `test_scan.py` | every secret pattern, false-positive lines, sensitive words, `scan_tree` |
| `test_dream.py` | every dream step, lock, undo by date and by line |
| `test_toolkit.py` | discover, register, list, migrate, install, move-skills, toolkit MCP tools |
| `test_cli.py` | CLI output and errors, MCP protocol (`initialize`, `tools/list`, `tools/call`) |
| `test_next.py` | the `Next:` hint on key commands |
| `test_folders.py` | no empty folders at creation; dreaming removes only empty folders Atlas made; undo brings them back |
| `test_install.py` | `install.py` offline checks: source choice, Python floor, paths, only its own command replaced, uninstall |
| `test_skill.py` | skill, references, manifests, README, version, built artifacts |

### Fixtures

`tests/conftest.py`:

- `atlas_env` (autouse): `ATLAS_HOME` in a temp folder, `ATLAS_TODAY=2026-12-22`, no `ATLAS_WORKSPACE` (lines 4-10).
- `root`: a temp root whose name has a space and a non-ASCII character, to catch path bugs (lines 13-18).
- `sample`: Self plus workspace `alpha`, built from the sample records in spec section 11. This is the golden fixture (line 111 onward). Golden tests live in `test_memory.py` (marked `# from test_golden.py`).

### Guard tests

These encode the principles in AGENTS.md and must never be weakened:

- Dreaming never loses a line without a `history.md` row, and `undo` restores exactly (`test_dream.py`: `test_dream_merge_undo_restores_exactly`, `test_undo_reverses_overflow_and_pointer`, `test_cross_level_link_removed_logged_and_undone`).
- Dreaming never touches `[sensitive]` lines (`test_obsidian_link_fix_never_touches_sensitive_lines`, `test_overflow_skips_sensitive_lines`, `test_year_split_never_moves_sensitive_lines`) and never merges merely similar lines (`test_dream_never_merges_similar_lines`).
- Visibility: a workspace never sees another workspace or Self's memory; a team never sees `me.md` (`test_search_as_workspace_never_returns_other_workspace_or_self_memory`, `test_search_team_never_sees_me`, `test_load_team_never_includes_me_or_self_memory`, `test_link_hints_never_cross_levels`).
- Sensitive lines stay out of FTS (`test_index.py::test_sensitive_line_not_in_fts`).

### Secret tests

`test_scan.py` checks known key prefixes, private keys, JWTs, password assignments, connection strings, Luhn-valid cards (and that random 16 digits are not flagged), national IDs and high-entropy tokens. It also checks that writes are blocked without echoing the value (`test_check_write_blocks_and_never_echoes_secret`, `test_add_blocks_secret_and_writes_nothing`) and that `scan --json` has no values (`test_cli_scan_json_has_no_values`).

### Skill and artifact tests

`test_skill.py` keeps shipped text honest: the skill is under 250 lines with trigger phrases, every MCP tool has an "atlas ..." phrase in the skill, `references/commands.md` documents every live CLI command, no banned punctuation in the skill, README or manifests, no shell scripts or hardcoded system paths, the version is written in one place and `plugin.json` matches it, the release workflow checks the tag and waits for approval, `dist/Claude/atlas.plugin` matches the source, and `docs/images/*.svg` match `scripts/build_diagrams.py`.

## CI

`.github/workflows/ci.yml` runs on every push and pull request. Matrix: `windows-latest`, `macos-latest`, `ubuntu-latest` x Python `3.10`, `3.12`, `fail-fast: false`. Steps: checkout, setup-python, `python -m pip install -e .[dev]`, `python -m pytest -v`.

## Release process

From AGENTS.md, "Versions and releases":

- One version, PEP 440 `MAJOR.MINOR.PATCH`, written only in `skills/atlas/scripts/atlas_cli/__init__.py`. Below 1.0: PATCH for fixes and shipped doc changes, MINOR for new commands, flags, tools, file format changes or anything that breaks a setup.
- A PR that changes anything shipped (`skills/`, `.claude-plugin/`, `.mcp.json`, `pyproject.toml`, `README.md`, `LICENSE`) bumps the version at least one PATCH above `main`, and `.claude-plugin/plugin.json` with it.
- A published version is final. Never reuse a version or move a `v*` tag.
- Only the owner releases. After merge the owner tags `vX.Y.Z` on `main`. `release.yml` checks the tag equals `__version__`, runs the tests, builds into `pkg/` (not `dist/`, which holds the plugin zip), and waits for approval in the `pypi` environment before uploading with Trusted Publishing.
- AI agents never push tags, never run or approve the release, never upload to PyPI, never push to `main`, and never change repo settings.
- Two channels, one version: PyPI (`atlas-context`) changes only on release; the Claude Code plugin (`atlas@atlas`) follows `main` through the marketplace.

## Plugin build

`scripts/build_plugin.py` zips `.claude-plugin`, `.mcp.json`, `skills`, `README.md` and `LICENSE` into `dist/Claude/atlas.plugin` (lines 17-21). It skips `__pycache__`, `.pytest_cache`, `.pyc`/`.pyo` and any `*.egg-info` folder, converts text to LF, and gives every entry the fixed date 2026-01-01 with mode 0644, so the zip is byte-identical on every OS (lines 24-52). After changing anything it ships, run `python3 scripts/build_plugin.py` and commit the result; `test_dist_plugin_matches_the_source` fails otherwise.

## Diagram build

`scripts/build_diagrams.py` draws the README diagrams as SVG into `docs/images/` (`architecture`, `visibility`, `layers`, `levels`, `day`, functions at lines 195-328). One copy per diagram: white background, black text and lines, blue for Atlas. Edit the script, never the SVGs, then run it and commit. `test_readme_diagrams_match_their_script` fails when they differ.

## Conventions for changes

- Standard library only. Cross-platform. No shell scripts; start subprocesses with `sys.executable`. No hardcoded `/tmp`, `/usr` or `C:\` paths.
- Keep to the existing modules. New operations become flags or `atlas admin` subcommands, never new top-level verbs.
- CLI and MCP must call the same functions. Adding an argparse option automatically adds an MCP tool argument ([feature/mcp-server.md](feature/mcp-server.md)), and `test_skill.py` then expects `references/commands.md` and the skill to mention it.
- Plain, short writing. No em dashes or en dashes as punctuation, anywhere.
- Spec and test examples use mock names (acme, ana, alpha, team-one), never real user data.
- Never name an AI tool as author or co-author in commits or PRs (AGENTS.md).
- Never commit `atlas.db`, local app data or secrets.

## Known drift between code and docs

Code is the truth. The doc fixes found while writing this wiki were made in 0.3.1 (spec sections 7, 9 and 13.4, AGENTS.md, the `dream.py` and `build_diagrams.py` docstrings). One code risk is left:

| Risk | Detail |
|---|---|
| Limits | The default limits are defined in three places (`config.py` 84, `memory.py` 1011, `dream.py` 25). Change all three together, or move them to one place |

Note for doc writers: the dreaming scan step tags `[sensitive]` lines in every Markdown file of a level except `AI-Toolkit/`, whatever `dream_scope` says (`dream.py` 801, `scan.py` 338-364).


## Local plugin packages

Run `python3 scripts/build_plugin.py` and commit both archives. Claude uses `dist/Claude/atlas.plugin`. Extract `dist/ChatGPT/atlas.zip` for the local marketplace. It packages the same skill and uses the installed `atlas mcp` on PATH.
