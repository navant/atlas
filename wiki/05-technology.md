# Technology

## Language and runtime

- Python `>=3.10` (`pyproject.toml` `requires-python`). Classifiers list 3.10 to 3.13. CI tests 3.10 and 3.12.
- `skills/atlas/scripts/atlas.py` refuses to run below 3.10 with a clear message.
- `install.py` checks the same floor (`install.py` lines 132-136).
- TOML MCP settings (Codex) need `tomllib`, which is 3.11+. On 3.10 those settings are skipped (`toolkit.py` lines 331-336).

## Dependencies

None at runtime: `dependencies = []`. AGENTS.md makes this a rule: standard library only. Modules that shape the design:

| Module | Used for |
|---|---|
| `sqlite3` (with FTS5) | the `atlas.db` cache ([04-db-schema.md](04-db-schema.md)) |
| `argparse` | the CLI, and the source of MCP tool schemas |
| `json` | all config files, MCP protocol |
| `os.replace` | atomic writes (`files.py` 37-43) |
| `re` | line format, secret patterns, team rules |
| `hashlib` | review keys, toolkit tree hashes, file hash column |
| `zipfile` | `scripts/build_plugin.py` |
| `venv`, `subprocess` | `install.py` |

Dev only: `pytest` (`[project.optional-dependencies] dev`). The release job also installs `build`.

## Packaging

- Distribution name `atlas-context`, import package `atlas_cli`, console script `atlas = atlas_cli.cli:main`.
- setuptools (`>=77`) finds packages under `skills/atlas/scripts` and ships `templates/*.md`, `templates/*.json`, `templates/notes/*.md` as package data.
- Version is dynamic: `{attr = "atlas_cli.__version__"}`. The only place it is written is `skills/atlas/scripts/atlas_cli/__init__.py` (now `0.3.0`). `.claude-plugin/plugin.json` must match; `tests/test_skill.py` checks both.
- `[project.urls] Documentation` points at the docs site, https://navant.github.io/atlas/.

## Dev tooling

| Tool | Where |
|---|---|
| Test runner | pytest, `testpaths = ["tests"]`, `pythonpath = ["skills/atlas/scripts"]` (`pyproject.toml`) |
| CI | `.github/workflows/ci.yml`: Windows, macOS, Ubuntu x Python 3.10, 3.12; `pip install -e .[dev]`; `pytest -v` |
| Release | `.github/workflows/release.yml` on `v*` tags, pinned action SHAs, Trusted Publishing |
| Plugin zip | `python3 scripts/build_plugin.py` writes `dist/Claude/atlas.plugin` |
| README diagrams | `python3 scripts/build_diagrams.py` writes `docs/images/*.svg` |
| Lint and format | none configured. `tests/test_skill.py` enforces the punctuation ban and "no shell scripts, no hardcoded system paths" in shipped files. |

Details on tests and builds: [06-other.md](06-other.md).

## Environment variables

| Variable | Effect | Code |
|---|---|---|
| `ATLAS_HOME` | local data dir (config.json, atlas.db, logs) | `config.py` 25-28 |
| `ATLAS_TODAY` | today's date for every write, history row and stale check | `files.py` 13-14 |
| `ATLAS_WORKSPACE` | default workspace when `--ws` is not given | `config.py` 215-216 |
| `ATLAS_PERSON` | who this user is, for a team's `dream_runner` | `dream.py` 41-42 |
| `ATLAS_TOOL_HOME` | home folder that `atlas ai discover` scans (default `Path.home()`) | `toolkit.py` 59-61 |
| `ATLAS_INSTALL_SOURCE` | default `--source` for `install.py` | `install.py` 126 |

`tests/conftest.py` sets `ATLAS_HOME` to a temp folder and `ATLAS_TODAY` to `2026-12-22` for every test, and clears `ATLAS_WORKSPACE` (lines 4-10).

## Platform notes

- Paths: `pathlib` everywhere; config paths accept `\` or `/` (`config._to_path`, lines 114-116).
- Encoding: stdout and stderr are reconfigured to UTF-8 at start (`cli.py` 404-408); the MCP server writes ASCII-escaped JSON with `\n` newlines (`mcp_server.py` 296-301).
- Windows installer copies the venv's `atlas.exe` launcher into `%APPDATA%\Python\Scripts`; macOS and Linux symlink into `~/.local/bin` (`install.py` 93-96).
