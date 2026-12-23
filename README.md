# Atlas

One shared, long-term memory for all your AI tools.

Atlas keeps memory as plain Markdown files in a folder you choose, with a small local index so search is fast. Claude, Cursor, Copilot, Codex, Gemini and any tool that speaks MCP read and write the same files. Nothing old is ever lost: an updated file keeps its old version and a deleted file moves to the archive.

Full guide: [docs/GUIDE.md](docs/GUIDE.md).

## How it works

```mermaid
flowchart LR
    subgraph Tools["Your AI tools"]
        CC[Claude Code / Claude Desktop]
        CU[Cursor / VS Code / Windsurf]
        OT[Codex / Gemini / any MCP tool]
    end
    subgraph Atlas["Atlas (runs on your machine)"]
        SK[Skill: when to remember, what to search]
        MCP[MCP server and atlas CLI]
    end
    subgraph Disk["Your memory folder (Markdown, can be synced)"]
        SELF[self: me.md, AGENTS.md, memory.md]
        WS[workspaces: one per project or assistant]
        TEAM[team workspaces on a shared drive]
    end
    DB[(atlas.db: local search index, never synced)]
    OB[Obsidian, optional]

    CC --> SK --> MCP
    CU --> MCP
    OT --> MCP
    MCP -->|read / write| Disk
    MCP -->|search| DB
    Disk -. rebuilt from .-> DB
    OB -. opens the same files .-> Disk
```

- **Markdown is the truth.** `atlas.db` is only a cache. Delete it and Atlas rebuilds it.
- **Any Markdown works.** Notes, clippings and daily notes you drop into a workspace are searchable too, with or without front matter, tags or links.
- **The index keeps itself current.** Every search reindexes changed files first. You can also run it yourself or on a schedule (see [Manage](#manage)).

## Quick start

You need Python 3.10 or newer.

**1. Install** (pick one)

```
# Claude Code: plugin (skill + MCP server, no other install)
/plugin marketplace add navant/atlas
/plugin install atlas@atlas

# Any tool: the atlas command
pipx install git+https://github.com/navant/atlas
```

**2. Set up your memory folder** (once)

```
atlas create --root "D:\OneDrive\My Memory"
atlas create alpha
```

Or in Claude, just say "set up my context". Any folder works. A synced folder (OneDrive, Dropbox, iCloud) gives you the same memory on every machine.

**3. Use it**

Talk to your AI: "remember we chose option B", "what do we know about pricing?", "start a project page for the website". Or from the terminal:

```
atlas add memory.md --ws alpha --text "- [decision] Chose option B. (src: user, 2026-12-23)"
atlas search "option B"
```

## Register Atlas in your AI tool

Every tool runs the same MCP server. If you installed with pipx, the command is `atlas mcp`. Without pipx, use `python3 <path to repo>/skills/atlas/scripts/atlas.py mcp` instead (`python` or `py` on Windows). `ATLAS_WORKSPACE` picks the workspace that tool uses by default. Leave it out to use your personal area (Self).

<details>
<summary><b>Claude Code</b></summary>

**As a plugin (recommended).** Gives you the skill and the MCP server together.

```
/plugin marketplace add navant/atlas
/plugin install atlas@atlas
```

**Or upload the file.** For Cowork or anywhere you can't add a marketplace, download [`dist/atlas.plugin`](dist/atlas.plugin) and upload it (in Cowork: drag it into a chat, or Customize > Plugins). It is rebuilt with `python3 scripts/build_plugin.py` whenever the plugin changes.

Restart Claude Code, then say "set up my context". The plugin starts its server with `python3` (Python 3.10 or newer). macOS: the built-in `python3` is 3.9, so install a newer one (`brew install python` or python.org). Windows: if `python3` is not found, install Python from the Microsoft Store or the Python install manager, or edit the plugin's `.mcp.json` to use `py`. The plugin files are `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` and `.mcp.json`. The code ships inside the skill, so nothing else needs installing.

**MCP server only:**

```
claude mcp add atlas --scope user -e ATLAS_WORKSPACE=alpha atlas mcp
```

**Skill only:** copy `skills/atlas` to `~/.claude/skills/atlas`.

Check with `/mcp` (Atlas listed) and `/plugin` (Atlas installed).
</details>

<details>
<summary><b>Claude Desktop</b></summary>

1. Open **Settings > Developer > Edit Config**. This opens `claude_desktop_config.json`.
2. Add:

   ```json
   {
     "mcpServers": {
       "atlas": { "command": "atlas", "args": ["mcp"], "env": { "ATLAS_WORKSPACE": "alpha" } }
     }
   }
   ```
3. Quit and reopen Claude Desktop. Atlas tools show under the tools icon.
4. Optional, for the skill: zip the `skills/atlas` folder and upload it under **Settings > Capabilities > Skills**.
</details>

<details>
<summary><b>Claude.ai (web)</b></summary>

The web app cannot start a local MCP server. Use Claude Desktop or Claude Code for full Atlas. You can still upload the skill (zip `skills/atlas`, then **Settings > Capabilities > Skills**) so Claude knows the memory format.
</details>

<details>
<summary><b>Cursor</b></summary>

1. Open `~/.cursor/mcp.json` (all projects) or `.cursor/mcp.json` in one project. Or go to **Settings > MCP > Add new MCP server**.
2. Add:

   ```json
   {
     "mcpServers": {
       "atlas": { "command": "atlas", "args": ["mcp"], "env": { "ATLAS_WORKSPACE": "alpha" } }
     }
   }
   ```
3. In **Settings > MCP**, check Atlas shows a green dot.
4. Optional: add a rule (`.cursor/rules/atlas.md`) saying "Use Atlas tools to search and save memory", or copy the text of `skills/atlas/SKILL.md` into it.
</details>

<details>
<summary><b>VS Code (GitHub Copilot)</b></summary>

1. Create `.vscode/mcp.json` in your project, or run **MCP: Add Server** from the command palette for all projects.
2. Add (note the key is `servers`, not `mcpServers`):

   ```json
   {
     "servers": {
       "atlas": { "type": "stdio", "command": "atlas", "args": ["mcp"], "env": { "ATLAS_WORKSPACE": "alpha" } }
     }
   }
   ```
3. Open Copilot Chat in **Agent** mode. Atlas tools appear in the tools list.
</details>

<details>
<summary><b>Windsurf</b></summary>

1. Open `~/.codeium/windsurf/mcp_config.json`, or **Settings > Cascade > MCP Servers > View raw config**.
2. Add:

   ```json
   {
     "mcpServers": {
       "atlas": { "command": "atlas", "args": ["mcp"], "env": { "ATLAS_WORKSPACE": "alpha" } }
     }
   }
   ```
3. Press refresh in the MCP panel.
</details>

<details>
<summary><b>OpenAI Codex CLI</b></summary>

Add this to `~/.codex/config.toml`:

```toml
[mcp_servers.atlas]
command = "atlas"
args = ["mcp"]
env = { ATLAS_WORKSPACE = "alpha" }
```

Optional: add "Use Atlas tools for memory" to your `AGENTS.md`.
</details>

<details>
<summary><b>Gemini CLI</b></summary>

Add to `~/.gemini/settings.json`:

```json
{
  "mcpServers": {
    "atlas": { "command": "atlas", "args": ["mcp"], "env": { "ATLAS_WORKSPACE": "alpha" } }
  }
}
```

Run `/mcp` in Gemini CLI to check.
</details>

<details>
<summary><b>Any other MCP tool</b></summary>

Atlas is a standard MCP server over stdio. Give the tool:

- command: `atlas` (or `python`)
- args: `["mcp"]` (or `["<repo>/skills/atlas/scripts/atlas.py", "mcp"]`)
- env (optional): `ATLAS_WORKSPACE=<workspace name>`

Tools exposed: `atlas_create`, `atlas_fetch`, `atlas_add`, `atlas_update`, `atlas_delete`, `atlas_search`, `atlas_archive`, `atlas_admin_dream`, `atlas_admin_index` and the rest of `atlas admin`.
</details>

<details>
<summary><b>Terminal only (no AI tool)</b></summary>

```
pipx install git+https://github.com/navant/atlas
atlas create --root <dir>
```

Every command is in [Commands](#commands). Add `--json` to any of them for scripting.
</details>

## Commands

| Command | What it does |
|---|---|
| `atlas create --root <dir>` | First-time setup |
| `atlas create <name>` | Create a workspace (`--type team --path <shared folder>` for a team) |
| `atlas create <folder>/` | Create a folder |
| `atlas create <file>.md` | Create a file (`--template project`, `area`, `person`, `memory`) |
| `atlas fetch [<file>]` | Read a file. With no file: what an AI reads at the start of a session |
| `atlas add <file>` | Append to a file |
| `atlas update <file>` | Replace a file, the old version is kept |
| `atlas delete <file>` | Move a file to the archive |
| `atlas search <text>` | Search (`--tag`, `--category`, `--past`, `--history`, `--backlinks`, `--related`) |
| `atlas archive <folder>` | Move a finished folder to the archive |
| `atlas mcp` | Run the MCP server |
| `atlas admin ...` | Upkeep: `index`, `dream`, `undo`, `status`, `scan` |

Content comes from `--text` or standard input. `--ws <name>` picks a workspace. The full list is in [skills/atlas/references/commands.md](skills/atlas/references/commands.md).

## Manage

`admin` is only a group name for upkeep commands. It is not a permission: anyone can run them on their own memory.

| Task | Command |
|---|---|
| See workspaces, sizes and problems | `atlas admin status` |
| Link a personal workspace with its team one | `atlas admin pair acme acme-team` |
| Gather what other AI tools know, to fill `me.md` or a new workspace | `atlas admin init [--ws <name>] [--from <folder>]` |
| Reindex now (picks up new or changed files) | `atlas admin index` |
| Rebuild the index from scratch | `atlas admin index --force` |
| Clean up (duplicates, links, tags, overflow) | `atlas admin dream` (try `--dry-run` first) |
| Undo a cleanup | `atlas admin undo <date>` |
| Check files for secrets | `atlas admin scan` |
| Check which emails or chats a workspace already read | `atlas admin ledger mail:<id> ...` (`--record` to add) |
| Add a workspace | `atlas create <name>` |
| Join a team workspace | `atlas create <name> --type team --path <shared folder>` (same command on each member's machine) |
| Change folders, line limits, sensitive words | Edit `atlas.json` in your memory folder |
| Change note templates | Edit the files in `templates/` in your memory folder |

**Run on a schedule.** Atlas never schedules itself. Pick one:

- **Claude Code routine:** ask Claude Code to "schedule `atlas admin index` every hour" or "run `atlas admin dream` every night".
- **Windows:** Task Scheduler, action `atlas` with arguments `admin index`.
- **macOS / Linux:** `crontab -e`, then `0 * * * * atlas admin index`.

`index` only updates the search index and never changes your files. `dream` also tidies your files (and adds missing front matter), with every removed line saved to `Archive/history.md`.

## Where your data lives

```
My Memory/                    your folder, can be synced
├── atlas.json                the one settings file
├── templates/                memory, project, area, person
├── self/                     you: AGENTS.md, me.md, memory.md, Skills/, Archive/
└── workspaces/alpha/         AGENTS.md, memory.md, Projects/, Areas/, Resources/, Archive/
                              plus anything you add: Clippings/, Daily Notes/ ...

<local app data>/atlas/       this machine only
├── atlas.db                  search index, rebuilt from the files
└── config.json               where your memory folder is
```

## Privacy

- Secrets (API keys, tokens, passwords) are never written. Atlas blocks a write that holds one, and `atlas admin scan` reports any already in your files. Keep them in your password manager.
- Sensitive content (pay, health, personal details) is tagged `[sensitive]`. It is left out of normal search and of what an AI loads at session start.

## Development

```
python -m venv .venv
.venv/Scripts/python -m pip install -e .[dev]
.venv/Scripts/python -m pytest
```

On macOS and Linux use `.venv/bin/python`. Standard library only. Design: [docs/CONTEXT-ARCHITECTURE.md](docs/CONTEXT-ARCHITECTURE.md).
