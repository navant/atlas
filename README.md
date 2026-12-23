# Atlas

One shared, long-term memory for all your AI tools.

<img src="https://img.shields.io/badge/-Claude-D97757?logo=claude&logoColor=white" height="20" alt="Claude"> <img src="https://img.shields.io/badge/-Cursor-000000?logo=cursor&logoColor=white" height="20" alt="Cursor"> <img src="https://img.shields.io/badge/-VS_Code_%2B_Copilot-007ACC?logo=githubcopilot&logoColor=white" height="20" alt="VS Code + Copilot"> <img src="https://img.shields.io/badge/-Windsurf-0B100F?logo=windsurf&logoColor=white" height="20" alt="Windsurf"> <img src="https://img.shields.io/badge/-Codex-412991" height="20" alt="Codex"> <img src="https://img.shields.io/badge/-Gemini-8E75B2?logo=googlegemini&logoColor=white" height="20" alt="Gemini"> <img src="https://img.shields.io/badge/-Grok_and_your_bots-000000?logo=x&logoColor=white" height="20" alt="Grok and your bots"> <img src="https://img.shields.io/badge/-Any_MCP_tool-444444?logo=modelcontextprotocol&logoColor=white" height="20" alt="Any MCP tool"><br>
<img src="https://img.shields.io/badge/Obsidian-optional-7C3AED?logo=obsidian&logoColor=white" height="20" alt="Obsidian"> <img src="https://img.shields.io/badge/-Windows-0078D4" height="20" alt="Windows"> <img src="https://img.shields.io/badge/-macOS-555555?logo=apple&logoColor=white" height="20" alt="macOS"> <img src="https://img.shields.io/badge/-Linux-333333?logo=linux&logoColor=white" height="20" alt="Linux">

Atlas keeps memory as plain Markdown files in a folder you choose, with a small local index so search is fast. Claude, Cursor, Copilot, Codex, Gemini, your own bots and any tool that speaks MCP read and write the same files. Nothing old is ever lost: an updated file keeps its old version and a deleted file moves to the archive. **Obsidian is optional**: everything works without it, and if you use it you get a live graph of your memory (see [Obsidian](#obsidian-optional)).

Full guide: [docs/GUIDE.md](docs/GUIDE.md).

## How it works

```mermaid
flowchart LR
    subgraph Tools["Your AI tools"]
        CC[Claude Code / Claude Desktop / Cowork]
        CU[Cursor / VS Code / Windsurf]
        OT[Codex / Gemini / your bots / any MCP tool]
    end
    subgraph Atlas["Atlas (runs on your machine)"]
        SK[Skill: when to remember, what to search]
        MCP[MCP server and atlas CLI]
    end
    subgraph Disk["Your memory folder (Markdown, can be synced)"]
        SELF[self: me.md, AGENTS.md, memory.md]
        WS[workspaces: one per client, project or bot]
        TEAM[team workspaces on a shared drive]
    end
    DB[(atlas.db: local search index, never synced)]
    OB[Obsidian, optional: graph and editor]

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
- **The index keeps itself current.** Every search reindexes changed files first. You can also run it on a schedule (see [Routines](#3-routines-you-can-set-up)).

## 1. Quick start

You need Python 3.10 or newer (on macOS the built-in `python3` is 3.9: `brew install python` or python.org).

**Install** (pick one)

```
# Claude Code: plugin (skill + MCP server, no other install)
/plugin marketplace add navant/atlas
/plugin install atlas@atlas

# Any tool: the atlas command
pipx install git+https://github.com/navant/atlas
```

Cowork or anywhere you upload plugins by hand: use [`dist/atlas.plugin`](dist/atlas.plugin).

**Set up your memory folder** (once)

In Claude, say **"set up my context"**. It asks for one folder, then reads what Claude, Codex, Gemini and other tools already know about you and drafts your profile (`me.md`) and rules (`AGENTS.md`) for you to confirm. From the terminal:

```
atlas create --root "<your memory folder>"
```

Any folder works. A synced folder (OneDrive, Dropbox, iCloud) gives you the same memory on every machine.

**Use it** by talking to your AI. Start with "atlas" or just say it:

| Say | What happens |
|---|---|
| "atlas remember we chose option B" | Saved to the right file, with a source and date |
| "atlas find pricing" / "what do we know about pricing?" | Fast search across your memory |
| "atlas related Acme" | Everything linked to Acme |
| "atlas tell the team the kickoff moved" | Written to the team workspace (personal and confidential lines are blocked) |
| "atlas status" / "atlas clean up" / "atlas undo" | Health, tidy-up, and reversing a tidy-up |

Or from the terminal:

```
atlas add memory.md --ws acme --text "- [decision] Chose option B. [[Acme]] (src: user, 2026-12-23)"
atlas search "option B"
```

## 2. Add new workspaces

A workspace is one area of memory: a client, a project, or one bot. You start with **Self** (you, across everything). Add workspaces as you need them.

| You want | Say | Or run |
|---|---|---|
| A private workspace for a client | "new workspace acme" | `atlas create acme` |
| A workspace shared with your team | "new team workspace acme-team in <shared folder>, paired with acme" | `atlas create acme-team --type team --path "<shared folder>" --members ana,ben --pair acme` |
| To join a teammate's team workspace | "join the team workspace acme-team in <shared folder>" | the same command on your machine |
| To link an existing personal and team workspace | "atlas pair acme with acme-team" | `atlas admin pair acme acme-team` |
| To fill a new workspace from notes you already have | "atlas fill acme from <folder>" | `atlas admin init --ws acme --from "<folder>"` |

What happens:

- **Nothing starts empty.** After creating a workspace, your AI asks what it is for and whether a folder holds notes for it, drafts its rules and starting memory, and saves only after you say yes.
- **Personal by default, team only when asked.** Notes about a client go to its personal workspace. They go to the paired team workspace only when you say "tell the team" or "share with the team".
- **The team guard is in the code,** so it holds for every tool: a line about pay, health, HR, legal matters, money (fees, budgets, amounts), contact details or your own sensitive words is not written to a team workspace unless you say "share it anyway" (`--share`).
- **Visibility goes downward only.** A workspace sees itself and your `me.md`, never another workspace. A team workspace never sees anything personal.

## 3. Routines you can set up

Atlas never schedules itself. Pick the routines you want and schedule them with your OS (Windows Task Scheduler, `cron` on macOS and Linux) or with an AI tool that runs on your machine.

| Routine | How often | Command | What it does |
|---|---|---|---|
| Keep search fresh | Hourly | `atlas admin index` | Picks up files you added or edited by hand. Never changes your files |
| Tidy up (dreaming) | Nightly | `atlas admin dream` | Removes duplicates, merges sync conflict copies, adds links and tags, keeps the Obsidian graph connected, moves overflow. Every removed line is saved and `atlas admin undo <date>` reverses a run |
| Secret check | Weekly | `atlas admin scan` | Reports any key or password that got into a file by hand |
| Inbox or daily brief | Each morning | an AI prompt, below | Reads new mail, chat or meetings for a workspace and keeps only the key points |

Examples:

```
# macOS / Linux: crontab -e
0 * * * *  atlas admin index
30 2 * * * atlas admin dream

# Windows: Task Scheduler, program "atlas", arguments "admin dream", daily at 02:30
```

**AI routines** (inbox, daily brief) use your AI tool's connectors. A headless Claude Code run works from any scheduler:

```
claude -p "atlas: read today's new emails for acme, check the ledger, keep the key decisions in acme, record what you read"
```

Several bots can share one workspace (for example Claude and Grokbot both reading `acme` mail). The workspace ledger (`atlas admin ledger`) makes sure no email or chat is read twice.

## Obsidian (optional)

<img src="https://img.shields.io/badge/-Obsidian-7C3AED?logo=obsidian&logoColor=white" height="20" alt="Obsidian">

**Atlas does not need Obsidian.** Search, links, backlinks, related things and every command work without it. Obsidian is a free app that opens the same Markdown files, and it adds a few things worth having:

| Benefit | What you get |
|---|---|
| Graph view | Your clients, projects, people and decisions as one connected map |
| Backlinks panel | Every note that mentions the one you are reading |
| A good editor | Read and edit memory by hand, with live preview |
| Live sync with your AI | When Obsidian is running, the Atlas skill uses the Obsidian CLI for reads and appends, so open notes update at once |
| Phone access | Open the same folder in Obsidian mobile through your synced folder |

**Set it up:**

1. In Obsidian, **Open folder as vault** and pick your memory folder.
2. Open **Graph view** (Ctrl/Cmd+G). Turn off **Existing files only** to also see people and clients that have no page yet. Add the filter `-path:Archive -file:AGENTS -file:CLAUDE` to hide upkeep files.
3. Optional: in Graph view, **Groups**, colour by workspace with `path:workspaces/acme`, `path:teams/acme-team`.

**How Atlas keeps the graph connected:**

- **Every memory line links its subject.** The skill writes each line with a `[[link]]` to the client, project, person or topic it is about, for example `[[Acme]]` or `[[Ana Lee]]`. A link needs no page: it shows as a node anyway.
- **Pages are named after their title** (`atlas create Projects/WebRelaunch.md`), so the file name and the link match.
- **Nightly dreaming fixes the rest:** it links plain mentions of existing pages, and rewrites `[[Title]]` to `[[file-name|Title]]` wherever a page's title differs from its file name. Atlas resolves links by title, Obsidian by file name, so this form works in both.
- Edits you make in Obsidian are picked up on the next search. Obsidian does not check for secrets, so the skill runs `atlas admin scan` after it writes through Obsidian.

## Register Atlas in your AI tool

Every tool runs the same MCP server. If you installed with pipx, the command is `atlas mcp`. Without pipx, use `python3 <path to repo>/skills/atlas/scripts/atlas.py mcp` instead (`python` or `py` on Windows). `ATLAS_WORKSPACE` picks the workspace that tool uses by default. Leave it out to use your personal area (Self).

<details>
<summary><img src="https://img.shields.io/badge/-Claude-D97757?logo=claude&logoColor=white" height="20" alt="Claude"> <b>Claude Code</b></summary>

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
<summary><img src="https://img.shields.io/badge/-Claude-D97757?logo=claude&logoColor=white" height="20" alt="Claude"> <b>Claude Desktop</b></summary>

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
<summary><img src="https://img.shields.io/badge/-Claude-D97757?logo=claude&logoColor=white" height="20" alt="Claude"> <b>Claude.ai (web)</b></summary>

The web app cannot start a local MCP server. Use Claude Desktop or Claude Code for full Atlas. You can still upload the skill (zip `skills/atlas`, then **Settings > Capabilities > Skills**) so Claude knows the memory format.
</details>

<details>
<summary><img src="https://img.shields.io/badge/-Cursor-000000?logo=cursor&logoColor=white" height="20" alt="Cursor"> <b>Cursor</b></summary>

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
<summary><img src="https://img.shields.io/badge/-VS_Code_%2B_Copilot-007ACC?logo=githubcopilot&logoColor=white" height="20" alt="VS Code + Copilot"> <b>VS Code (GitHub Copilot)</b></summary>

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
<summary><img src="https://img.shields.io/badge/-Windsurf-0B100F?logo=windsurf&logoColor=white" height="20" alt="Windsurf"> <b>Windsurf</b></summary>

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
<summary><img src="https://img.shields.io/badge/-Codex-412991" height="20" alt="Codex"> <b>OpenAI Codex CLI</b></summary>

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
<summary><img src="https://img.shields.io/badge/-Gemini-8E75B2?logo=googlegemini&logoColor=white" height="20" alt="Gemini"> <b>Gemini CLI</b></summary>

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
<summary><img src="https://img.shields.io/badge/-Grok_and_your_bots-000000?logo=x&logoColor=white" height="20" alt="Grok and your bots"> <b>Grok and your own bots</b></summary>

Any bot that can start a local process or call a command can use Atlas. Point it at the MCP server (`atlas mcp`) or have it call the `atlas` command directly, with `ATLAS_WORKSPACE` set to its workspace (for example `ATLAS_WORKSPACE=acme`). Create the workspace with `--bot <name>` so the ledger records which bot read what:

```
atlas create acme --bot grokbot
atlas admin ledger mail:<id> --ws acme            # which items are new
atlas admin ledger mail:<id> --record --by grokbot --ws acme
```

A bot that only uses the tools, without the Atlas skill, still gets the secret check, the team guard and version history, because those are in the code.
</details>

<details>
<summary><img src="https://img.shields.io/badge/-Any_MCP_tool-444444?logo=modelcontextprotocol&logoColor=white" height="20" alt="Any MCP tool"> <b>Any other MCP tool</b></summary>

Atlas is a standard MCP server over stdio. Give the tool:

- command: `atlas` (or `python`)
- args: `["mcp"]` (or `["<repo>/skills/atlas/scripts/atlas.py", "mcp"]`)
- env (optional): `ATLAS_WORKSPACE=<workspace name>`

Tools exposed: `atlas_create`, `atlas_fetch`, `atlas_add`, `atlas_update`, `atlas_delete`, `atlas_search`, `atlas_archive`, `atlas_admin_dream`, `atlas_admin_index` and the rest of `atlas admin`.
</details>

<details>
<summary><img src="https://img.shields.io/badge/-Terminal-2E3440?logo=gnubash&logoColor=white" height="20" alt="Terminal"> <b>Terminal only (no AI tool)</b></summary>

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
| `atlas admin ...` | Upkeep: `status`, `init`, `pair`, `ledger`, `index`, `dream`, `undo`, `scan` |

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
| Add or join a workspace | See [Add new workspaces](#2-add-new-workspaces) |
| Change folders, line limits, sensitive words | Edit `atlas.json` in your memory folder |
| Change note templates | Edit the files in `templates/` in your memory folder |

To run any of these on a schedule, see [Routines](#3-routines-you-can-set-up).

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
