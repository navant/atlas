# Atlas

Atlas gives all your AI tools one shared, long-term memory. It keeps the memory as plain Markdown files on your own disk, with a small local index so search is fast.

You decide what is worth remembering. Atlas keeps it tidy, and nothing old is ever deleted: an updated file keeps its old version and a deleted file moves to the archive.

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
| `atlas fetch [<file>]` | Read a file. With no file: what an AI reads at the start of a session |
| `atlas create <name>` | Create a workspace (`--root <dir>` the first time, `--type team --path <shared folder>` for a team) |
| `atlas create <folder>/` | Create a folder |
| `atlas create <file>.md` | Create a file (`--template project` and so on) |
| `atlas add <file>` | Append to a file |
| `atlas update <file>` | Replace a file, the old version is kept |
| `atlas delete <file>` | Move a file to the archive |
| `atlas search <text>` | Search memory (`--past` includes old files; `--tags`, `--history`, `--backlinks`, `--related` for the rest) |
| `atlas archive <folder>` | Move a finished folder to the archive |
| `atlas mcp` | Run the MCP server for other AI tools |
| `atlas admin ...` | Upkeep and plumbing: `dream`, `undo`, `index`, `status`, `scan` |

File content comes from `--text` or stdin. If the Obsidian CLI is installed, the skill uses it for reading and writing notes and falls back to `atlas` when it is not. Everything else lives under `atlas admin`. The full list is in `skills/atlas/references/commands.md`. Add `--json` to any command for structured output.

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

This repository is a Claude plugin (manifest in `.claude-plugin/plugin.json`, MCP server in `.mcp.json`). The skill is in `skills/atlas/`, and the code ships inside it in `skills/atlas/scripts/`, so the plugin works with no separate install: the skill and the MCP server run `python skills/atlas/scripts/atlas.py`. Add this folder as a plugin in Claude. Installing with pipx (step one above) is only needed to use `atlas` from your own terminal. Say "set up my context" and the skill walks you through the rest.

## Where your data lives

- `atlas.json`, at the root of your memory folder, is the one settings file: the folders every workspace gets (default `Projects`, `Areas`, `Resources`, `Archive`, `Skills`), line limits, and your workspaces with their settings. Edit it to change any of these. A team workspace on a shared drive also keeps its own `workspace.json`.
- `templates/` holds one starting file per note type: `memory.md`, `project.md`, `area.md`, `person.md`. `atlas create Projects/x.md --template project` starts a new file from one. Edit them to change what a new note contains.
- Skills go in `self/Skills/<name>/SKILL.md` (every workspace sees them) or a workspace's own `Skills/`.
- Your memory is Markdown files in the folder you chose. You can open them in any editor or in Obsidian.
- The search index, `atlas.db`, lives in your local app data folder. It is never synced. Delete it and Atlas rebuilds it from your files, only slower.

## Privacy

- Secrets (API keys, tokens, passwords) are never written to your Markdown files. Atlas blocks a write that contains one, and `atlas admin scan` reports any already in your files. Keep them in your password manager.
- Sensitive content (pay, health, personal details) can be written but is tagged `[sensitive]`. It is left out of normal search and of what an AI loads at the start of a session.

## Development

```
python -m venv .venv
.venv/Scripts/python -m pip install -e .[dev]
.venv/Scripts/python -m pytest
```

On macOS and Linux use `.venv/bin/python`. Atlas uses only the Python standard library. The design is in `docs/CONTEXT-ARCHITECTURE.md`.
