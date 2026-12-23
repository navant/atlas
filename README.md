# Atlas

Atlas gives all your AI tools one shared, long-term memory. It keeps the memory as plain Markdown files on your own disk, with a small local index so search is fast.

You decide what is worth remembering. Atlas keeps it tidy, and nothing old is ever deleted: replaced lines move to a history file.

## Get started in three steps

```
pipx install atlas-context
atlas create --root <dir>
atlas create my-workspace
```

`atlas create --root` asks for one folder (any synced folder works) and creates your personal area. `atlas create <name>` creates a workspace, usually one per AI assistant or project. Then work as usual, and search with `atlas search "..."` or just ask your AI.

## Commands

| Command | What it does |
|---|---|
| `atlas create --root <dir>` | First-time setup |
| `atlas create <name>` | Create a workspace |
| `atlas fetch` | What an AI reads at the start of a session |
| `atlas search <text>` | Search memory (`--past` includes old lines; `--tags`, `--history`, `--backlinks`, `--related` for the rest) |
| `atlas add <text>` | Add a line to memory |
| `atlas update <old> <new>` | Replace a line, the old one goes to history |
| `atlas delete <text>` | Move a line to history |
| `atlas archive <folder>` | Move a finished folder to the archive |
| `atlas mcp` | Run the MCP server for other AI tools |
| `atlas admin ...` | Upkeep and plumbing: `dream`, `undo`, `index`, `status`, `scan`, `secret`, `seen`, `record` |

Everything else lives under `atlas admin`. The full list is in `skills/atlas/references/commands.md`. Add `--json` to any command for structured output.

## Connect another AI tool (MCP)

Any tool that supports MCP can use Atlas. Every command above becomes a tool (`atlas_search`, `atlas_add`, and so on). Add this to the tool's MCP settings:

```json
{
  "mcpServers": {
    "atlas": {
      "command": "atlas",
      "args": ["mcp"],
      "env": { "ATLAS_WORKSPACE": "my-workspace" }
    }
  }
}
```

`ATLAS_WORKSPACE` is the per-assistant setting. It names the workspace the tool uses when a call does not say which one. Leave it out to default to your personal area.

## Install as a Claude plugin

This repository is also a Claude plugin that bundles the Atlas skill and the MCP server. The plugin manifest is in `.claude-plugin/plugin.json`, the MCP server is declared in `.mcp.json`, and the skill is in `skills/atlas/`. Install the `atlas` command first (step one above), then add this folder as a plugin in Claude. Say "set up my context" and the skill walks you through the rest.

## Where your data lives

- Your memory is Markdown files in the folder you chose. You can open them in any editor or in Obsidian.
- The search index, `atlas.db`, lives in your local app data folder. It is never synced and holds no secrets. Delete it and Atlas rebuilds it from your files, only slower.

## Privacy

- Secrets (API keys, tokens, passwords) are never written to your Markdown files. They go to your operating system keychain, and the files hold only a reference such as `secret:my-token`.
- Sensitive content (pay, health, personal details) can be written but is tagged `[sensitive]`. It is left out of normal search and of what an AI loads at the start of a session.

## Development

```
python -m venv .venv
.venv/Scripts/python -m pip install -e .[dev]
.venv/Scripts/python -m pytest
```

On macOS and Linux use `.venv/bin/python`. Atlas uses only the Python standard library. The design is in `docs/CONTEXT-ARCHITECTURE.md`.
