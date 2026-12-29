# Integrations

Atlas calls no network service at runtime. Its integrations are: AI tools that talk to it (MCP, CLI, skill, hook), other AI tools whose files it reads, CodeGraph (detected, never run), and the build and release pipeline (GitHub Actions, PyPI, the Claude plugin marketplace).

## MCP clients (Claude Code, Claude Desktop, Codex, Cursor and others)

The plugin's `.mcp.json` starts `python3 ${CLAUDE_PLUGIN_ROOT}/skills/atlas/scripts/atlas.py mcp`. Other tools can run `atlas mcp`. The server speaks JSON-RPC 2.0, one JSON object per line, and supports protocol versions `2024-11-05`, `2025-03-26`, `2025-06-18` (fallback `2025-03-26`) (`mcp_server.py` lines 21-22).

```mermaid
sequenceDiagram
    participant C as MCP client
    participant S as mcp_server.py
    participant P as cli parser
    participant M as memory.py
    C->>S: initialize
    S-->>C: serverInfo, tools capability, instructions (mcp_instructions.md)
    C->>S: tools/list
    S->>P: build_parser, walk leaves
    S-->>C: 26 tools with JSON schemas
    C->>S: tools/call atlas_add {path, text}
    S->>P: parse_args([add, path, --text=...])
    P->>M: memory.add(...)
    M-->>S: result dict
    S-->>C: content[0].text = JSON, isError false
```

stdout is reserved for protocol messages: during a call, stdout is redirected to stderr and stdin is replaced with an empty stream (`mcp_server.py` 223-225, 235-242). Details: [feature/mcp-server.md](feature/mcp-server.md).

## Claude Code SessionStart hook (opt in)

Atlas never writes a hook into any settings file. `atlas admin hook --show` returns the entry and where it should go; the AI shows it and merges it only after the user says yes (`memory.py` 712-747). The hook itself is `atlas admin hook --ws <name>`: it reads the event JSON on stdin and prints `hookSpecificOutput.additionalContext` (`cli.py` 103-118).

```mermaid
sequenceDiagram
    participant CC as Claude Code
    participant H as atlas admin hook
    participant M as memory.hook_context
    CC->>H: stdin {"cwd": "~/code/acme-api", ...}
    H->>M: hook_context(cwd, ws)
    M->>M: named ws, else coding workspace linked to cwd
    M-->>H: load(ws).message, or "" on any error
    H-->>CC: {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": ...}}
```

`atlas admin status` reports which Claude Code settings files already contain `admin hook` (read only, `memory.py` 280-290). Details: [feature/coding-workspaces-and-hook.md](feature/coding-workspaces-and-hook.md).

## Claude Code and Codex PostToolUse capture hook (opt in)

The write-side pair of the SessionStart hook. `atlas admin capture --show` returns a `PostToolUse` entry (matcher `Write|Edit|MultiEdit|NotebookEdit`, `"async": true`) and where it goes, through the same show, ask, merge flow. The hook, `atlas admin capture`, reads the event JSON on stdin (`tool_name`, `tool_input.file_path` or `notebook_path`, `tool_response`, `cwd`, `session_id`, `scratchpad_dir`), saves the file into the routed level through `create_file`, `add` or `update`, prints nothing and exits 0. Details: [feature/capture-hook.md](feature/capture-hook.md).

## Other AI tools' files (read only)

- `atlas admin init` reads user-level instruction files of Claude Code (`~/.claude/CLAUDE.md`), Codex, Gemini CLI, opencode and Windsurf, follows `@file.md` imports one level, strips managed `<!-- X_START -->...<!-- X_END -->` blocks, and replaces secrets with `<secret>` (`memory.py` 1791-1896). It writes nothing.
- `atlas ai discover` reads skill, rule, command, hook, MCP and eval locations for 8 tools from `templates/toolkit_conventions.json` (claude-code, codex, gemini-cli, grok, cursor, windsurf, copilot, opencode, plus `generic`). MCP server entries have keys and tokens replaced by `<set in target>` (`toolkit.py` 363-376). See [feature/ai-toolkit.md](feature/ai-toolkit.md).

Writing into another tool's folders is the AI's job after a yes, never Atlas's.

## Obsidian (optional)

No code calls Obsidian. Compatibility is by file format: front matter `title`, `type`, `tags`, `aliases`; `[[links]]` resolved by title, alias, then unique file name (`index.py` 159-182). Dreaming rewrites `[[Title]]` to `[[file-name|Title]]` when they differ, so the Obsidian graph stays connected (`dream.py` 371-417). Choosing the Obsidian CLI over `atlas` is the skill's decision (`skills/atlas/SKILL.md`).

## CodeGraph (detected, never run)

For a coding workspace, `memory.coding_info` checks `shutil.which("codegraph")` and whether each linked repo has a `.codegraph/` folder, then tells the AI to use `codegraph_explore` first (`memory.py` 672-693). `link_repo` suggests `codegraph init <repo>` as the user's call; Atlas never runs it (`memory.py` 791-792).

## Connectors (mail, chat, meetings, files, tickets, calendar)

Atlas has no connector code. AI tools read connectors themselves, cite them as `(src: mail:<id>, <date>)`, and use the per-workspace ledger to avoid reading an item twice. See [feature/connector-ledger.md](feature/connector-ledger.md).

## CI and release pipeline

```mermaid
sequenceDiagram
    participant Dev as PR author
    participant GH as GitHub Actions
    participant O as Owner
    participant Py as PyPI
    Dev->>GH: push or pull_request
    GH->>GH: ci.yml: 3 OS x Python 3.10, 3.12, pytest
    O->>GH: push tag vX.Y.Z on main
    GH->>GH: release.yml build: tag == __version__, pytest, python -m build to pkg/
    GH->>O: wait for approval in pypi environment
    O-->>GH: approve
    GH->>Py: pypa/gh-action-pypi-publish (Trusted Publishing, no token)
```

The Claude Code plugin channel needs no release: `.claude-plugin/marketplace.json` points at this repo (`"source": "./"`), so the plugin updates when a PR merges to `main`. Details: [06-other.md](06-other.md#release-process).

## Installer downloads

`install.py` runs `pip install atlas-context` from PyPI, or the `main` branch zip with `--main`, inside its own venv. See [feature/installer.md](feature/installer.md).

## Local plugin packages

Run `python3 scripts/build_plugin.py` and commit both archives. Claude uses `dist/Claude/atlas.plugin`. Extract `dist/ChatGPT/atlas.zip` for the local marketplace. It packages the same skill and uses the installed `atlas mcp` on PATH.
