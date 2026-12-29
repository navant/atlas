# AGENTS.md

Rules for any AI coding agent working in this repo. Source of truth for the design: [docs/CONTEXT-ARCHITECTURE.md](docs/CONTEXT-ARCHITECTURE.md). If this file and the spec disagree, the spec wins. Fix this file.

## What Atlas is

Atlas is a context engine: one shared, long-term memory for all AI tools. Memory is plain Markdown on the user's own disk, with a local SQLite index for speed. It ships as a Python CLI (`atlas`), an MCP server, a Claude skill, and a dreaming.

This is a standalone project. It has no dependency on, and no shared code or data format with, any other memory or skill system. Do not import from or stay compatible with one.

## Repo status

Built: files, index, search, secrets check, dreaming (`atlas admin dream`, `undo`), connector ledger, `admin init`, workspace pairing and the team guard, coding workspaces (`--coding`, `admin repo`), the opt-in session-start hook (`admin hook`) and capture hook (`admin capture`, `admin capture-folder`), never installed by Atlas, the opt-in local git history (`admin git`), skill, MCP server and plugin (26 tools). Everyday commands are seven: `create` (a workspace, a folder ending in `/`, a file ending in `.md`, or first-time setup with `--root`), then file-level `fetch`, `add` (append to an existing file), `update` (overwrite, old version kept), `delete` (to Archive), `search`, `archive`. Choosing Obsidian CLI over `atlas` is the skill's job, not the code's. The AI Toolkit lives under `atlas ai`, everything else under `atlas admin`. User docs: [docs/](docs/) (MkDocs site, https://navant.github.io/atlas/). Internal wiki: [wiki/](wiki/). Spec: [docs/CONTEXT-ARCHITECTURE.md](docs/CONTEXT-ARCHITECTURE.md).

Dev setup: `python -m venv .venv`, install pytest into it, run `.venv/Scripts/python -m pytest` (Windows) or `.venv/bin/python -m pytest`. Config files are JSON: `config.json` (machine, local app data) and `atlas.json` (memory root). Team workspaces also keep a `workspace.json`. Test hooks: `ATLAS_HOME` (local data dir), `ATLAS_TODAY` (date), `ATLAS_WORKSPACE` (default workspace), `ATLAS_PERSON` (who runs dreaming, for a team's `dream_runner`), `ATLAS_TOOL_HOME` (home folder the AI Toolkit scans), `ATLAS_INSTALL_SOURCE` (installer package source).

## Core principles (never violate)

1. Markdown files are the truth. `atlas.db` is a local cache, rebuilt from files, never synced. Deleting it must change nothing but speed.
2. Connectors (mail, chat, meetings, files, tickets, calendar) are the truth for events. Memory only supplements them. Each workspace keeps a small ledger (`.atlas/ledger.md`, `atlas admin ledger`) of connector items already read, so bots sharing it never read an item twice.
3. Remember only key facts and decisions. No daily capture, no page per thing.
4. Nothing old is deleted. `update` keeps the old file in `Archive\versions\`, `delete` moves the file to `Archive\deleted\`, and lines that dreaming removes go to `Archive\history.md` first.
5. Upkeep is one step, dreaming, that you run or schedule. No approval step.
6. Secrets are never written to Markdown, history or `atlas.db`. v1 has no secret store: Atlas blocks a write that holds one and `atlas admin scan` only reports. Keys live in the user's password manager. Sensitive content is tagged `[sensitive]`.
7. Obsidian is optional. Everything works without it.
8. Every file carries links and tags. Links resolve by `title` or `aliases`, then by unique file name (as Obsidian does), never by folder path. Dreaming rewrites a link to `[[file-name|Title]]` when the two differ, so the Obsidian graph stays connected.

## Build rules

- Python, standard library only.
- Cross-platform: Windows, macOS, Linux. No shell scripts. Start subprocesses with `sys.executable`. No hardcoded system paths (`/tmp`, `/usr`, `C:\...`).
- Package name `atlas_cli`, console script `atlas = atlas_cli.cli:main`.
- The CLI has seven everyday verbs: `create` (workspace, folder or file), file-level `fetch`, `add`, `update`, `delete`, plus `search` and `archive`, and three groups: `ai` (AI Toolkit), `admin` (upkeep) and `mcp` (the server). Do not add more top-level commands: new operations become flags or go under `atlas admin`.
- CLI and MCP server expose the same operations and call the same functions. Never fork logic between them.
- CLI output: short JSON with `--json` (file, line, text, source, date, links), plain text otherwise.
- Layout: the repo is the plugin. Code lives in `skills/atlas/scripts/atlas_cli/`: `cli.py`, `config.py`, `files.py`, `index.py`, `memory.py`, `scan.py`, `dream.py`, `toolkit.py`, `mcp_server.py`, plus `templates/`. `skills/atlas/scripts/atlas.py` runs it from the skill with no install; `pip install .` installs the same code as `atlas`. `install.py` at the root is the one-line installer (standard library only): it makes its own virtual environment and links `atlas` into the user's bin folder, with no git or uv needed. Keep it to these modules: add functions to the module that owns the job, not new files. Tests: one file per module in `tests/`.

## Data model invariants

Three levels: Self, Workspace, Team workspace. Visibility goes downward only.

- Self is optional. Setup straight into a workspace or team (`create <name> --root`) makes no `self` folder. Commands aimed at Self fail with `no_self` (`config.need_self`); search, status, index and dreaming skip it. Never fall back to a team. `atlas create self` adds it.

- A workspace sees itself plus `self\me.md` (controlled by `reads_self`). It never sees Self's `memory.md` or another workspace.
- A team workspace sees only itself, plus `self\AGENTS.md` and `self\AI-Toolkit\` (never `me.md` or `memory.md`). Nothing from Self or a personal workspace is ever written into a team workspace.
- Cross-level links are removed by dreaming and logged.

Fixed items in every workspace (5): `AGENTS.md`, `CLAUDE.md` (points to `AGENTS.md`), `memory.md`, `Archive\history.md`, `.atlas\`. A team workspace adds `workspace.json`. Self also has `me.md`. The root holds `atlas.json` (folders, limits, places, workspaces and their settings) and `templates\` (one Markdown template per note type: memory, project, area, person, event, topic). Person, event and topic pages are optional; a bare name goes to the `places` folder (defaults `People`, `Events`, `Topics`, a workspace may override), and `create`, `add`, `update` return `link_hints` for names that have a page but no link. `add --preview` writes nothing and returns those suggestions so the AI confirms links and tags with the user before saving. Everything else is free layout.

Line format: `- [type] text #tag #important [[Link]] (src: <ref>, <date>) (added <date>) (frequency N, since <date>)`, markers in that order. Types: decision, fact, preference, risk, status, goal, next, output (`pointer` is Atlas's own). Source ref: `user`, `inferred`, or `<connector>:<id>` (`mail:`, `chat:`, `meeting:`, `file:`, `ticket:`, `cal:`); `(src: user, <tool>, <date>)` keeps its date. Safe repeats are combined (`files.safe_key`, `merge_lines`); similar lines are settled with `update --settle`. A coding workspace tags new lines with the repo. Design history: `docs/archive/specs/2026-12-27-memory-lines-design.md`.

Front matter on every file: `title`, `type`, `tags`, `aliases`. Typed relations live under `## Relations` (`part_of [[X]]`). A plain `[[link]]` means `relates_to`. A link needs no target file.

Overflow limits: `memory.md` 150 lines, `brief.md` 30, `me.md` 80. Overflow goes to `<Subject>/notes.md` (`atlas-notes.md` when the user owns `notes.md`), then `notes-<year>.md` by each line's date, never numbered. One pointer per subject; `#important` lines never move. Subject and year files (`type: subject`) are memory files for search, settling, repeats and dreaming.

## Write path rules

1. Skill and agents never open `atlas.db` or hand-edit memory files. Everything goes through the CLI or MCP tool.
2. Writes: file first, then index, in one call. If the index update fails, the file is still correct and the next command reindexes.
3. Reads: index first, then recheck each hit against its file. If the db is missing or stale, rebuild it from the files.
4. Search always uses `atlas.db` and the result reports `method: sqlite`. A ripgrep or file-walk fallback is not built yet (spec 13.5). Using Obsidian CLI instead is the skill's choice, not a code fallback.
5. The secret scan runs on every write (`add`, `update`). A secret blocks the write. A sensitive hit adds `[sensitive]`. A write into a team workspace also runs the team guard (spec 6.4a): personal or confidential new lines are blocked unless `--share`.
6. Updating a file: copy the old file to `Archive\versions\`, add a row to `history.md`, write the new file, then reindex. Deleting a file: move it to `Archive\deleted\`, add a `history.md` row, reindex.
7. Sensitive lines are excluded from `text_fts` and never copied across levels. Secrets are never copied to `history.md`.

## Dreaming

Steps in order: lock, index, scan (reports secrets, tags sensitive lines in every level file outside `AI-Toolkit`), clean (conflict copies, then safe repeats merged across memory files), links and tags, overflow, empty folders Atlas made, review lists (similar pairs, undated, stale, page suggestions; report only), log and unlock. By default every step changes only the memory files listed in `limits`, the subject files overflow made (`type: subject`) and their conflict copies; other notes are read, never edited, unless `atlas.json` sets `"dream_scope": "all"`. All plain scripts, no AI. An AI may run dreaming and act on its review lists through the CLI (settle, make or refresh pages); the skill says how. A lock older than 3 hours is dead. Atlas never schedules dreaming itself: the user runs `atlas admin dream` or schedules it (for example with a Claude Code routine). `atlas admin undo <date>` must restore exactly what a run moved to `history.md`.

## Build order

Each phase ships something usable with its own tests (spec 13.4).

1. Core files: `fetch`, `create`, `add`, `update`, `delete`, `search`, `archive`, file-walk search.
2. Index and links: `atlas.db`, freshness, FTS5, tags, links, `related`, `backlinks`, full search order. Search under 100 ms on 5,000 files.
3. Secrets: `scan` (report only), write blocking, sensitive tags. No test secret pattern may reach a file or the db. No keychain, no `age`, no secret store in v1.
4. Dreaming: all steps, `undo`.
5. Skill and MCP: SKILL.md, references, MCP server, plugin manifest.

Do not start a phase before the previous one passes its tests.

## Testing

- Unit tests per module against temporary folders.
- Golden fixture: the sample records in spec section 11.
- Guard tests: dreaming never loses a line without a `history.md` entry and never touches `[sensitive]` lines.
- Secret tests: known key, token, JWT, private key and Luhn-valid card patterns must be blocked on write and reported by `admin scan`.
- Skill evals: trigger phrases fire the skill, unrelated requests do not, first run asks for exactly one path.
- CI on Windows, macOS and Linux.

## Conventions for work in this repo

- `dist/Claude/atlas.plugin` is the hand-upload copy of the plugin. After changing anything it ships (`skills/`, `.claude-plugin/`, `.mcp.json`, `README.md`, `LICENSE`), run `python3 scripts/build_plugin.py` and commit the result. `tests/test_skill.py` fails when it is out of date.

- The README diagrams are drawn by `scripts/build_diagrams.py` (one SVG each in `docs/images/`, white background, black text, blue for Atlas, shown the same in light and dark mode). Change the script, not the SVGs, then run it and commit them. `tests/test_skill.py` fails when they are out of date.

- Plain, short writing. No em dashes or en dashes as punctuation. Use commas, periods or parentheses.
- Spec examples use mock names, paths and IDs. Do not replace them with real user data.
- Commit as the repo-local identity already configured. Do not change global git config.
- Never name an AI tool or model as author, co-author or contributor. No `Co-Authored-By:` trailers, no "Generated with" lines, and no AI tool named in commit messages, PR titles or PR descriptions.
- Do not commit secrets, `atlas.db`, or anything from a local app data folder.

## Documentation (keep it current, every PR)

Two sets of docs, both updated in the same pull request as the change they describe, never in a later one:

- **User docs**, `docs/`, published by the `docs` workflow to https://navant.github.io/atlas/ (MkDocs Material, `mkdocs.yml`). Guides in `docs/guides/`, reference in `docs/reference/`, release notes in `docs/changelog.md`. The README stays the full one-page version and must agree with them.
- **Internal wiki**, `wiki/`, for people and agents changing the code. Written in the repo-wiki format (`01-overview.md` to `06-other.md`, `feature/<slug>.md`, `.wiki-meta.json`).

Before a pull request that changes behavior, a command, a flag, an MCP tool, an error code, a file format or a default is ready to merge:

1. Update the user docs it touches: the guide, `docs/reference/` (CLI flags, MCP tools, configuration, file format, errors) and the README.
2. Refresh the wiki: the root pages and the `wiki/feature/` page for each feature it touches (repo-wiki update or feature mode), then set `gitHead` and `updatedAt` in `wiki/.wiki-meta.json`. A new feature gets a new feature page.
3. Add a line to `docs/changelog.md` under the version the PR brings.
4. Run `.venv/Scripts/python -m pytest tests/test_docs.py` (it fails when a command, flag, MCP tool or error code is missing from the reference, or a module is missing from the wiki) and, if MkDocs is installed, `mkdocs build --strict`.

`llms.txt` (repo root, published at the site root) is the map of the docs for AI tools: add a line when a page is added or removed (`tests/test_docs.py` checks).

Old plans and specs go to `docs/archive/` (not published). Do not add a second copy of any page (HTML, PDF): the site renders the Markdown.

## Versions and releases

Atlas is published to PyPI as `atlas-context` (command `atlas`). Releases belong to the owner.

- **One version.** `__version__` in `skills/atlas/scripts/atlas_cli/__init__.py` is the only place it is written. `pyproject.toml` reads it, and `.claude-plugin/plugin.json` must match it (`tests/test_skill.py` checks). Never write a version anywhere else.
- **Format: PEP 440, `MAJOR.MINOR.PATCH`.** Below 1.0: PATCH for fixes and doc changes that ship, MINOR for new commands, flags or tools, a changed file format, or anything that breaks a user's setup. From 1.0, semantic versioning: breaking changes bump MAJOR. Pre-releases look like `0.3.0rc1`.
- **Bump in the change.** A pull request that changes anything that ships (`skills/`, `.claude-plugin/`, `.mcp.json`, `pyproject.toml`, `README.md`, `LICENSE`) bumps the version at least one PATCH above what is on `main`, so `claude plugin update` and `pip` see a new version. Skipped numbers are fine.
- **A published version is final.** PyPI never accepts the same version twice, even after a delete. Never reuse a version, and never move or delete a `v*` tag. A bad release is fixed by a new PATCH (and yanked on PyPI by the owner).
- **Only the owner releases.** After the change is on `main`, the owner pushes tag `vX.Y.Z` matching `__version__`. The `release` workflow checks the tag, runs the tests, builds into `pkg/` and waits for the owner's approval in the `pypi` environment before it uploads (Trusted Publishing, no token). AI agents never push tags, never run or approve the release, and never upload to PyPI.
- **Tell the owner what to release.** In every PR that changes what ships, say in the description which version it brings and that a release follows the merge. Once such a PR is merged, give the owner, in one message:
  1. `git switch main && git pull`
  2. `git tag -a vX.Y.Z -m "atlas-context X.Y.Z"` and `git push origin vX.Y.Z` (the version now on `main`)
  3. Approve the `pypi` deployment in the `release` run (link it: `https://github.com/navant/atlas/actions/workflows/release.yml`).
  4. Update locally: `uv tool install --reinstall --refresh "atlas-context==X.Y.Z"` (pin the version: the PyPI index can lag a few minutes), then `claude plugin marketplace update atlas` and `claude plugin update atlas@atlas`.
  Then check the run and PyPI (`https://pypi.org/pypi/atlas-context/X.Y.Z/json`) and report. Never run steps 2 or 3 yourself.
- **Two channels, one version.** The terminal command comes from PyPI (`atlas-context`) and changes only when the owner releases. The Claude Code plugin (`atlas@atlas`) comes from this repo's `main` through the marketplace, so it changes as soon as a PR merges. The bump keeps both on the same number.
- **`main` is protected.** Every change goes through a pull request with passing CI and the owner's review (`.github/CODEOWNERS`). Never push to `main`, force-push, or change repository settings, rulesets or the `pypi` environment.

## Open items (from spec section 14)

- Confirm workspace bots read `self\me.md` (assumed yes, `me.md` only, via `reads_self`).
- Vector search later: local embedding model only, extra column in `atlas.db`, same files.
- Relation words start free. Add a suggested list to the template `AGENTS.md` if they drift.
- Secret storage (OS keychain, `age` for team workspaces, `secret:<name>` references) is deferred past v1. If it returns, start from the git history before the commit that removed `atlas_cli/secrets.py`.

## Local plugin packages

Run `python3 scripts/build_plugin.py` and commit both archives. Claude uses `dist/Claude/atlas.plugin`. Extract `dist/ChatGPT/atlas.zip` for the local marketplace. It packages the same skill and uses the installed `atlas mcp` on PATH.
