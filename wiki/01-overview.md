# Atlas developer wiki: overview

Internal wiki for engineers and AI agents who change the Atlas code. It describes what the code does today, with file and line references. When this wiki and the code disagree, the code wins. Fix the page.

- User docs (public product guide, rendered by MkDocs): [docs/](../docs/)
- Design spec: [docs/CONTEXT-ARCHITECTURE.md](../docs/CONTEXT-ARCHITECTURE.md). Some parts of it are stale. See "Known drift" on [06-other.md](06-other.md).
- Agent rules for this repo: [AGENTS.md](../AGENTS.md)

## What Atlas is

Atlas is a context engine: one shared, long-term memory for all AI tools. Memory is plain Markdown on the user's own disk (any synced folder, for example `~/Memory`). A local SQLite file (`atlas.db`) is a cache for search and links. It is rebuilt from the files and never synced.

Atlas ships four ways, all from the same code:

| Surface | Entry point |
|---|---|
| CLI `atlas` | `skills/atlas/scripts/atlas_cli/cli.py` `main()` lines 463-476 (console script in `pyproject.toml`) |
| Run without install | `skills/atlas/scripts/atlas.py` (puts its folder on `sys.path`, calls `cli.main`) |
| MCP server (stdio) | `atlas mcp`, `skills/atlas/scripts/atlas_cli/mcp_server.py` `serve()` lines 290-319 |
| Claude plugin and skill | `.claude-plugin/plugin.json`, `.mcp.json`, `skills/atlas/SKILL.md` |

The CLI has seven everyday verbs (`fetch`, `create`, `add`, `update`, `delete`, `search`, `archive`), an `ai` group for the AI Toolkit, and an `admin` group for upkeep. The MCP server turns every CLI leaf command into a tool: 26 tools (7 core, 5 `ai`, 14 `admin`).

## Tech stack in one paragraph

Python 3.10 or newer, standard library only (`dependencies = []` in `pyproject.toml`). SQLite with FTS5 through the `sqlite3` module. JSON for config (`config.json` on the machine, `atlas.json` at the memory root, `workspace.json` in team folders). pytest for tests, GitHub Actions for CI on Windows, macOS and Linux. Version `0.6.0`, written only in `skills/atlas/scripts/atlas_cli/__init__.py`. Details: [05-technology.md](05-technology.md).

## Run it locally

From `AGENTS.md` ("Dev setup"):

```
python -m venv .venv
.venv/Scripts/python -m pip install pytest      # Windows
.venv/Scripts/python -m pytest
# macOS or Linux: .venv/bin/python -m pip install pytest, then .venv/bin/python -m pytest
```

CI installs the package in editable mode instead: `python -m pip install -e .[dev]` then `python -m pytest -v` (`.github/workflows/ci.yml`).

Try the CLI against a throwaway memory without touching your real setup:

```
export ATLAS_HOME="$PWD/.atlas-home"   # keeps config.json and atlas.db out of your real app data
python skills/atlas/scripts/atlas.py create --root ~/Memory-test
python skills/atlas/scripts/atlas.py add memory.md --text "- [decision] Use weekly status for acme (src: user, 2026-12-22)"
python skills/atlas/scripts/atlas.py search acme --json
```

Test hooks (environment variables) are listed on [05-technology.md](05-technology.md#environment-variables).

## Pages

Core pages:

- [02-architecture.md](02-architecture.md): modules, layers, data flow, shared conventions
- [03-integration.md](03-integration.md): MCP clients, Claude Code hooks (session start, capture), PyPI, GitHub, CodeGraph, other AI tools
- [04-db-schema.md](04-db-schema.md): the `atlas.db` SQLite schema
- [05-technology.md](05-technology.md): runtime, dependencies, tooling, env vars
- [06-other.md](06-other.md): testing, CI, release, plugin and diagram builds, conventions, known drift

Feature pages:

- [feature/memory-files-and-levels.md](feature/memory-files-and-levels.md): Self, workspace, team; visibility; fixed items
- [feature/write-path.md](feature/write-path.md): create, add, update, delete, archive; versions and history
- [feature/search-and-index.md](feature/search-and-index.md): reindex, query, recheck, tags, backlinks, related
- [feature/memory-lines.md](feature/memory-lines.md): line format, dates, safe repeats, similar lines, settle
- [feature/secrets-and-team-guard.md](feature/secrets-and-team-guard.md): secret detection, `[sensitive]`, team guard
- [feature/dreaming.md](feature/dreaming.md): upkeep steps, lock, review lists, undo
- [feature/ai-toolkit.md](feature/ai-toolkit.md): discover, register, list, migrate, install, move-skills
- [feature/coding-workspaces-and-hook.md](feature/coding-workspaces-and-hook.md): `--coding`, `admin repo`, `admin hook`
- [feature/capture-hook.md](feature/capture-hook.md): `admin capture`, `admin capture-folder`, saving what Claude writes
- [feature/git-history.md](feature/git-history.md): `admin git`, optional commits after each write, reading them
- [feature/mcp-server.md](feature/mcp-server.md): tools generated from argparse
- [feature/cli-and-next-hints.md](feature/cli-and-next-hints.md): parser, output, errors, `Next:` hints
- [feature/installer.md](feature/installer.md): `install.py`
- [feature/connector-ledger.md](feature/connector-ledger.md): `atlas admin ledger`
