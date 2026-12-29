# Architecture

Atlas is one Python package, `atlas_cli`, in `skills/atlas/scripts/atlas_cli/`. The repo is the plugin: the same folder ships to PyPI (`pip install .`), to the Claude Code plugin, and to the hand-upload zip `dist/Claude/atlas.plugin`.

## Modules

| Module | Job | Key symbols |
|---|---|---|
| `cli.py` (420 lines) | argparse tree, output, error handling | `build_parser` 431-445, `main` 463-476 |
| `mcp_server.py` (319) | JSON-RPC over stdio; tools generated from the parser | `build_tools` 116-120, `call_tool` 209-232, `serve` 290-319 |
| `config.py` (231) | local data dir, `config.json`, `atlas.json`, workspace lookup, `AtlasError` | `local_dir` 25-35, `read_atlas` 96-105, `resolve_target` 215-231 |
| `files.py` (405) | Markdown primitives: atomic IO, front matter, line parsing, merging, history rows | `write_text` 37-43, `parse_line` 150-173, `merge_lines` 253-282, `with_next` 401-405 |
| `index.py` (301) | `atlas.db` schema, incremental reindex, query, recheck | `SCHEMA` 16-36, `reindex` 185-214, `query` 241-291 |
| `memory.py` (2273) | every memory operation: setup, workspaces, load, search, file writes, line checks, settle, graph, ledger, init, pair, coding, hook, capture | `load` 973-1031, `add` 2259-2295, `update` 2299-2328 |
| `scan.py` (384) | secret detection, sensitive words, team rules, whole-tree scan | `find_secrets` 114-156, `check_write` 236-247, `scan_tree` 304-384 |
| `dream.py` (999) | upkeep run and undo | `dream` 759-851, `undo` 936-1001 |
| `toolkit.py` (829) | AI Toolkit: share skills, rules, hooks, MCP servers, evals between tools | `register` 496-608, `install` 664-691 |
| `templates/` | packaged AGENTS.md variants, `me.md`, `mcp_instructions.md`, `toolkit_conventions.json`, `notes/<type>.md` | |

There is no `atlas_cli/__main__.py`, so `python -m atlas_cli` does not work. Use `atlas`, `python skills/atlas/scripts/atlas.py`, or `python -c "from atlas_cli.cli import main; main()"`.

## How the layers connect

```mermaid
flowchart TD
    U[User or AI tool] -->|shell| CLI[cli.py argparse]
    U -->|JSON-RPC stdio| MCP[mcp_server.py]
    MCP -->|builds argv, same parser| CLI
    CLI --> MEM[memory.py]
    CLI --> DRM[dream.py]
    CLI --> TK[toolkit.py]
    CLI --> SC[scan.py]
    MEM --> SC
    MEM --> FIL[files.py]
    MEM --> IDX[index.py]
    DRM --> MEM
    TK --> MEM
    FIL --> MD[(Markdown files under the root)]
    IDX --> DB[(atlas.db in local app data)]
    MEM --> CFG[config.py]
    CFG --> J[(config.json, atlas.json, workspace.json)]
```

The MCP server never calls `memory.py` directly. It builds an argv list from the tool arguments, parses it with `cli.build_parser()`, and runs `args.run(args)` (`mcp_server.py` lines 209-232). This is how "CLI and MCP share all logic" is enforced. See [feature/mcp-server.md](feature/mcp-server.md).

## Data locations

| What | Where | Code |
|---|---|---|
| Local data dir | `ATLAS_HOME`, else `%LOCALAPPDATA%\atlas`, `~/Library/Application Support/atlas`, or `$XDG_DATA_HOME/atlas` | `config.py` 25-35 |
| Machine config | `<local>/config.json` (`{"root": ...}`) | `config.py` 38-59 |
| Index | `<local>/atlas.db` | `index.py` 43-57 |
| Dream logs | `<local>/logs/dream-<date>.log` | `dream.py` 840-845 |
| Memory root | any folder, for example `~/Memory` | |
| Memory description | `<root>/atlas.json` (folders, limits, places, self, workspaces) | `config.py` 82-111 |
| Team settings | `<team folder>/workspace.json`, wins over its `atlas.json` entry | `config.py` 154-175 |
| Note templates | `<root>/templates/<type>.md`, else packaged `templates/notes/<type>.md` | `memory.py` 43-48 |

Levels and their folders are described on [feature/memory-files-and-levels.md](feature/memory-files-and-levels.md).

## Request lifecycle (one write)

1. `cli.main` parses argv and calls `args.run(args)` (`cli.py` 409-412).
2. The run function calls one `memory.py` function, for example `memory.add`.
3. `memory._target(ws)` gets the root and resolves the level (`memory.py` 872-874, `config.resolve_target` 215-231). Commands aimed at Self fail with `no_self` when Self does not exist (`config.need_self` 206-212).
4. `_resolve` checks the path stays inside the level, is `.md`, is not in `.atlas`, and for writes is not in `Archive` (`memory.py` 858-869).
5. Team guard, then secret scan, then the file is written atomically (`files.write_text`: temp file plus `os.replace`, `files.py` 37-43).
6. Memory files get dates, repo tags, repeat merging and similar-line checks.
7. `_reindex` updates `atlas.db` (`memory.py` 371-377).
8. The result dict (`ok`, `message`, extra fields, often `next`) is printed as text or JSON (`cli.py` 388-392).

Full detail: [feature/write-path.md](feature/write-path.md).

## Conventions that cut across the code

- **Every public operation returns a dict** with `ok` and `message` (`memory.py` docstring lines 1-4). Errors are `AtlasError(code, message)` with a stable machine code (`config.py` 16-22). The CLI turns them into `{"ok": false, "error": code, "message": ...}` (`cli.py` 395-400).
- **Files first, index second.** Markdown is the truth; the db is a cache that can be deleted. Reads go to the index, then recheck each hit against its file (`index.recheck`, `index.py` 294-301).
- **Nothing old is deleted.** Updates copy the old file to `Archive/versions/`, deletes move to `Archive/deleted/`, removed lines go to `Archive/history.md` (`files.history_append`, `files.py` 368-377).
- **Never overwrite on setup.** `_Writer` skips files that exist (`memory.py` 87-112).
- **Newline style is kept.** `read_text` returns the original newline; writers pass it back (`files.py` 19-43).
- **Strict UTF-8 on edit.** A non-UTF-8 file raises `bad_encoding` instead of being rewritten; the indexer reads with `errors="replace"` (`files.py` 19-34).
- **One suggested next step.** `files.with_next` adds a `next` field and a `Next:` line ([feature/cli-and-next-hints.md](feature/cli-and-next-hints.md)).
- **Add functions to the module that owns the job.** AGENTS.md forbids new modules beyond the list above.
- **No new top-level commands.** New operations become flags or go under `atlas admin`.
- **Limits are defined three times** (`config.DEFAULT_ATLAS["limits"]` line 84, `memory.DEFAULT_LIMITS` line 1011, `dream.LIMITS` line 25). All read `atlas.json` first and fall back to their own copy. Change all three together; this is a drift risk.
