# MCP tools

Atlas runs as an MCP server with 26 tools, one for each CLI command, so any MCP client can read and write your memory.

## How the tools are made

The server is `atlas mcp`. It speaks JSON-RPC 2.0 over stdio, one JSON object per line, and supports protocol versions `2024-11-05`, `2025-03-26` and `2025-06-18`.

The tool list is generated from the CLI's own argument parser. Every command in the CLI becomes a tool, except `atlas mcp` itself. A tool call is turned back into a command line, parsed by the same parser and run by the same function. The CLI and the MCP server share all their logic, so a tool always behaves like its command.

On connect the server sends a short guide (`instructions`) with the main flows, for clients that do not have the Atlas skill. `atlas fetch` returns the same guide under "How to use Atlas".

## Naming rules

| CLI | MCP |
|---|---|
| Command path | Tool name: `atlas_` plus the path, spaces and `-` turned into `_`. `atlas admin move-skills` is `atlas_admin_move_skills`. |
| Positional argument | Property with the argument's name, for example `path`, `text`, `date`. |
| `--flag value` | Property named after the flag, `-` turned into `_`: `--dry-run` is `dry_run`. |
| On/off flag | Boolean property: `{"preview": true}`. |
| Repeatable flag or multi-value argument | Array of strings: `{"repo": ["~/code/a", "~/code/b"]}`. |
| `--json` | Not needed. Every tool returns the full JSON result. |

A few flags use a different property name. These come from the parser, not from the flag text.

| Tool | Flag | Property |
|---|---|---|
| `atlas_create` | `target` (positional) | `name` |
| `atlas_update` | `--with` | `with_line` |
| `atlas_update` | `--as` | `settle_as` |
| `atlas_ai_discover`, `atlas_ai_register` | `--from` | `from_path` |
| `atlas_ai_register` | `--with` | `with_files` |
| `atlas_ai_migrate` | `--from` | `from_` |
| `atlas_admin_init` | `--from` | `from_paths` |

!!! note "Always pass `text`"
    Over MCP the server gives each command an empty stdin. Content must come in the `text` property.

Unknown properties, missing required ones and wrong types are rejected with `bad_arguments`. A value that is not in a list of choices (for example `settle_as`) is rejected the same way.

## Results

A tool result is one text item holding the same JSON the CLI prints with `--json`.

```json title="Success"
{"ok": true, "status": "appended", "path": "/Users/ana/Memory/workspaces/acme/memory.md", "message": "Appended to memory.md."}
```

```json title="Failure (isError: true)"
{"ok": false, "error": "file_missing", "message": "No file brief.md in acme. Use create to make it."}
```

See [Errors](errors.md) for every code.

## Tool list

| Tool | CLI command | Purpose | Required |
|---|---|---|---|
| `atlas_create` | `atlas create` | Create a workspace, folder or file; first-time setup with `root` | none |
| `atlas_fetch` | `atlas fetch` | Read a file, or the session-start view with no `path` | none |
| `atlas_add` | `atlas add` | Append to an existing file; `preview` writes nothing | `path` |
| `atlas_update` | `atlas update` | Replace a file (old version kept), or settle two lines | `path` |
| `atlas_delete` | `atlas delete` | Move a file to `Archive/deleted/` | `path` |
| `atlas_search` | `atlas search` | Search memory; tags, history, backlinks, related | none |
| `atlas_archive` | `atlas archive` | Move a finished folder into `Archive/` | `path` |
| `atlas_ai_discover` | `atlas ai discover` | Find items on this machine for the AI Toolkit (writes nothing) | none |
| `atlas_ai_register` | `atlas ai register` | Copy one item into the AI Toolkit | `kind` |
| `atlas_ai_list` | `atlas ai list` | Show what is in the AI Toolkit | none |
| `atlas_ai_migrate` | `atlas ai migrate` | Hand the AI an item and both conventions to convert it (writes nothing) | `to` |
| `atlas_ai_install` | `atlas ai install` | Hand the AI one item for its own tool (writes nothing) | `name`, `tool` |
| `atlas_admin_status` | `atlas admin status` | Workspaces, sizes, problems, upkeep | none |
| `atlas_admin_ledger` | `atlas admin ledger` | Check or record connector items already read | `refs` |
| `atlas_admin_pair` | `atlas admin pair` | Pair a personal workspace with a team one | `personal` |
| `atlas_admin_repo` | `atlas admin repo` | Link a code folder to a workspace, list or unlink | none (`ws` in practice) |
| `atlas_admin_hook` | `atlas admin hook` | Show the opt-in session-start hook entry, or run the hook | none |
| `atlas_admin_capture` | `atlas admin capture` | Show the opt-in capture hook entry for Claude Code or Codex (`tool`), or what to remove with `off` | none |
| `atlas_admin_capture_folder` | `atlas admin capture-folder` | Map a folder to a workspace for capture, list or remove | none (`ws` in practice) |
| `atlas_admin_git` | `atlas admin git` | Optional local git history: show, turn on (`apply`) or off, read (`log`) | none |
| `atlas_admin_move_skills` | `atlas admin move-skills` | Move old `Skills/` folders into the AI Toolkit | none |
| `atlas_admin_init` | `atlas admin init` | Read what other AI tools know, to draft new files (writes nothing) | none |
| `atlas_admin_dream` | `atlas admin dream` | Run upkeep (dreaming) | none |
| `atlas_admin_undo` | `atlas admin undo` | Restore what dreaming changed on a date | `date` |
| `atlas_admin_index` | `atlas admin index` | Rebuild or refresh the search index | none |
| `atlas_admin_scan` | `atlas admin scan` | Report secrets and tag sensitive lines | none |

Every property and default is the same as the flag in the [CLI reference](cli.md).

## Examples

```json title="atlas_add with a preview"
{
  "name": "atlas_add",
  "arguments": {
    "path": "memory.md",
    "ws": "acme",
    "preview": true,
    "text": "- [decision] Ana owns the pilot budget. (src: user, 2026-12-29)"
  }
}
```

```json title="atlas_update settling a pair"
{
  "name": "atlas_update",
  "arguments": {
    "path": "memory.md",
    "ws": "acme",
    "settle": "- [status] Pilot starts 2027-01-05. (src: mail:M101, 2026-12-10)",
    "with_line": "- [status] Pilot starts 2027-01-12. (src: mail:M144, 2026-12-28)",
    "settle_as": "replaced"
  }
}
```

```json title="atlas_create for a coding workspace"
{"name": "atlas_create", "arguments": {"name": "billing-api", "repo": ["/Users/ana/code/billing-api"]}}
```

## Connect a client

Any MCP client that can start a stdio server works. Give it the `atlas` command with the argument `mcp`. To pin a default workspace for that client, set `ATLAS_WORKSPACE`.

```json title="Generic MCP client config"
{
  "mcpServers": {
    "atlas": {
      "command": "atlas",
      "args": ["mcp"],
      "env": {"ATLAS_WORKSPACE": "acme"}
    }
  }
}
```

Leave out `env` to default to Self (or the coding workspace linked to the folder the client starts in).

=== "Claude Code"

    The `atlas@atlas` plugin already brings the server and the skill. Without the plugin:

    ```bash
    claude mcp add atlas -- atlas mcp
    ```

=== "Other clients"

    Add the JSON block above to the client's MCP settings file. If the client cannot find `atlas` on its `PATH`, use the full path to the command.

See [Connect your AI tools](../getting-started/connect.md) for step-by-step setup per tool.
