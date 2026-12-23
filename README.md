<div align="center">

# Atlas

### One shared, long-term memory for all your AI tools

Plain Markdown on your own disk. A local index for fast search. Every AI tool reads and writes the same files.

<img src="https://img.shields.io/badge/-Claude-D97757?logo=claude&logoColor=white" height="20" alt="Claude"> <img src="https://img.shields.io/badge/-Cursor-000000?logo=cursor&logoColor=white" height="20" alt="Cursor"> <img src="https://img.shields.io/badge/-VS_Code_%2B_Copilot-007ACC?logo=githubcopilot&logoColor=white" height="20" alt="VS Code + Copilot"> <img src="https://img.shields.io/badge/-Windsurf-0B100F?logo=windsurf&logoColor=white" height="20" alt="Windsurf"> <img src="https://img.shields.io/badge/-Codex-412991" height="20" alt="Codex"> <img src="https://img.shields.io/badge/-Gemini-8E75B2?logo=googlegemini&logoColor=white" height="20" alt="Gemini"> <img src="https://img.shields.io/badge/-Grok_and_your_bots-000000?logo=x&logoColor=white" height="20" alt="Grok and your bots"> <img src="https://img.shields.io/badge/-Any_MCP_tool-444444?logo=modelcontextprotocol&logoColor=white" height="20" alt="Any MCP tool"><br>
<img src="https://img.shields.io/badge/Obsidian-optional-7C3AED?logo=obsidian&logoColor=white" height="20" alt="Obsidian"> <img src="https://img.shields.io/badge/-Windows-0078D4" height="20" alt="Windows"> <img src="https://img.shields.io/badge/-macOS-555555?logo=apple&logoColor=white" height="20" alt="macOS"> <img src="https://img.shields.io/badge/-Linux-333333?logo=linux&logoColor=white" height="20" alt="Linux"> <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white" height="20" alt="Python 3.10+"> <img src="https://img.shields.io/badge/dependencies-none-2EA043" height="20" alt="No dependencies"> <img src="https://img.shields.io/badge/license-Apache_2.0-blue" height="20" alt="Apache 2.0">

[How it works](#how-it-works) · [Set it up with your agent](#set-it-up-with-your-coding-agent) · [Quick start](#1-quick-start) · [After you install](#4-after-you-install) · [Full guide](docs/GUIDE.md)

</div>

---

## How it works

Your AI tools do the work, with their own connectors (mail, chat, meetings, files) and skills. Atlas is the layer under all of them that keeps the context: about you, your work and interests, and your team. Your memory sits in your own storage. A team's memory sits in its own, separate shared folder.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/layers-dark.svg">
  <img alt="Four layers. 1: your AI tools. 2: what they use, connectors, skills and other MCP tools. 3: Atlas, the context layer, holding memory for you, your work and interests, and your team. 4: storage, a folder on your disk or synced drive, and a separate shared folder for the team." src="docs/images/layers-light.svg" width="100%">
</picture>

### Inside Atlas

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/architecture-dark.svg">
  <img alt="Your AI tools (Claude, OpenAI Codex, Gemini, Grok, DeepSeek, OpenBot, Cursor, any MCP tool) talk to Atlas on your machine. Atlas reads and writes your Markdown memory folder and keeps a local search index. Obsidian can open the same files." src="docs/images/architecture-light.svg" width="100%">
</picture>

- **Markdown is the truth.** `atlas.db` is only a cache. Delete it and Atlas rebuilds it.
- **Any Markdown works.** Notes, clippings and daily notes you drop into a workspace are searchable too, with or without front matter, tags or links.
- **The index keeps itself current.** Every search reindexes changed files first. You can also run it on a schedule (see [Routines](#3-routines-you-can-set-up)).

### Three levels

Your memory has three levels. Self is you. A workspace is one client, project or bot. A team workspace is shared with your team, and gets a line only when you say so.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/levels-dark.svg">
  <img alt="Three levels. Self: who you are and rules for every AI, in self/. Workspace: decisions and facts for one client, project or bot, in workspaces/acme/. Team workspace: what the whole team should know, in a shared folder, written only when you say so." src="docs/images/levels-light.svg" width="100%">
</picture>

### Who sees what

Visibility only goes down: a workspace sees itself and your `me.md`, never another workspace. A team workspace never sees anything personal.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/visibility-dark.svg">
  <img alt="Each workspace sees your me.md from Self. A team workspace sees only AGENTS.md and Skills from Self. When you say tell the team, a guard checks the line before it reaches the team workspace." src="docs/images/visibility-light.svg" width="100%">
</picture>

### A day with Atlas

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/day-dark.svg">
  <img alt="Four steps: atlas fetch at session start, atlas search to answer, atlas add to remember a decision, atlas admin dream overnight." src="docs/images/day-light.svg" width="100%">
</picture>

## Why Atlas

| | |
|---|---|
| 🧠 **One memory, every tool** | Claude, OpenAI Codex, Gemini, Grok, DeepSeek, Cursor, Copilot, your own bots and any MCP tool read and write the same files. Tell one tool, every tool knows. |
| 📄 **Your files, your disk** | Plain Markdown in a folder you choose. Put it in OneDrive, Dropbox or iCloud and it follows you to every machine. |
| ⚡ **Fast search** | A local SQLite index (`atlas.db`) that rebuilds itself from the files. Delete it and nothing is lost. |
| 🕰️ **Nothing old is lost** | An update keeps the old version. A delete moves the file to the archive. A cleanup can be undone. |
| 🔒 **Secrets stay out** | A write that holds a key, token or password is blocked, for every tool, because the check is in the code. |
| 👥 **Personal by default, team when asked** | Team workspaces on a shared drive, with a guard that keeps pay, health, HR, legal and money lines out. |
| 🕸️ **Obsidian optional** | Works without it. With it, you get a live graph of your clients, projects, people and decisions. |

## Set it up with your coding agent

The fastest way to install: give your coding agent (Claude Code, Codex, Gemini CLI or any agent that can run commands) one prompt. It checks what you have, installs Atlas with uv, pipx or pip, registers it in every AI tool it finds, and asks you before anything it should not decide alone.

<details>
<summary>📋 <b>Setup prompt</b>: install, register and set up Atlas</summary>

```text
Install Atlas (https://github.com/navant/atlas) on this machine and use it as the shared long-term memory for my AI tools: Claude Code, OpenAI Codex, Gemini CLI and Grok.

Install:
1. Read the repo README first. If anything below conflicts with it, follow the README.
2. Check for Python 3.10+. Then use the first package tool already installed: uv, pipx, then pip. If none is there, or Python is too old, ask me before installing anything.
3. If `atlas` is not already installed, run one of:
   uv tool install git+https://github.com/navant/atlas
   pipx install git+https://github.com/navant/atlas
   If `atlas` is then not found, run `uv tool update-shell` or `pipx ensurepath` and use the full path to `atlas` in the commands below.
4. Check which of these tools are installed. Register Atlas in each one, skipping any that already have it:
   - Claude Code: `claude plugin marketplace add navant/atlas`, then `claude plugin install atlas@atlas`
   - OpenAI Codex: `codex mcp add atlas -- atlas mcp`. No `codex` command but a ~/.codex/config.toml (the desktop app)? Add an [mcp_servers.atlas] block to that file instead.
   - Gemini: `gemini mcp add --scope user atlas atlas mcp`
   - Grok: `grok mcp add atlas -- atlas mcp`
   Desktop apps often do not see ~/.local/bin, so write the full path to `atlas` in their config.
   If a command fails, check that tool's --help or the README's config file steps. Back up any config file before editing it and keep my existing settings.

Set up:
5. Run `atlas admin status --json`. If Atlas is already set up, keep the existing folder. If not, ask me which folder to use, and whether I already have an Obsidian vault I want Atlas to use. Then run: atlas create --root "<folder>"
6. Read skills/atlas/SKILL.md from the repo and follow its "First run" section. Show me the drafted profile and rules, and save only after I say yes.

Use it from now on:
7. At the start of each session, run `atlas fetch` and follow the rules it returns.
8. Search with `atlas search "<topic>"` before answering about my past work, clients or decisions.
9. When I make a decision, correct you or say "remember", save it with `atlas add`, including a [[link]], source and date.
10. Never save passwords or keys. Write to a team workspace only when I ask.
11. Add rules 7 to 10 to the global instructions file of each tool you registered (for example ~/.claude/CLAUDE.md, ~/.codex/AGENTS.md, ~/.gemini/GEMINI.md, and Grok's equivalent). Show me the changes first, and keep what is already there.

Finish by running `atlas admin status` and listing each tool you registered, any that failed, which ones I need to restart, and the "After you install" steps from the README that are still open.
```

</details>

<details>
<summary>🗂️ <b>Optional prompt</b>: use an Obsidian vault you already have</summary>

Atlas keeps your own memory (Self) in a `self/` folder under the root. To make an existing vault your Self, the notes move into `self/`. Done through Obsidian, every link updates. Paste this after the prompt above, or on its own:

```text
I want Atlas to use my existing Obsidian vault at "<vault folder>" as Self, and keep my own folder names.

1. Back up the vault to a .tgz outside the vault first and tell me where it is.
2. Run `atlas create --root "<vault folder>"`.
3. List the plugins that write files on their own (task sync, reminders, backups). Ask me which to turn off while notes move, and turn them off with disablePluginAndSave, so they do not come back on reload.
4. With Obsidian running, move every top-level note and folder into `self/` through Obsidian (Obsidian CLI `move`, or app.fileManager.renameFile), so links update. One item at a time. If Obsidian stops responding, reopen it and carry on.
5. With Obsidian closed, update every plugin setting that holds a folder or template path (daily notes, templates, periodic notes, Templater, people or habit plugins) to the new `self/...` path. Back up each settings file first.
6. Prefix folder paths in Dataview queries (`FROM "..."`, `dv.pages('"..."')`) and similar code blocks with `self/`.
7. Set "folders" in atlas.json to my existing folder names (for example "01 Projects", "02 Areas", "03 Resources"), remove any empty Projects/, Areas/ or Resources/ folder Atlas made, and add a rule to self/AGENTS.md to always use my folder names.
8. Reopen Obsidian. Check the vault root holds only self/, templates/ and atlas.json beside what was there before, that today's daily note and its template resolve, and that unresolved links did not grow.
9. Run `atlas admin index` and `atlas admin scan`, and report what scan found without changing any file.
```

</details>

## 1. Quick start

You need Python 3.10 or newer (on macOS the built-in `python3` is 3.9: `brew install python` or python.org). Atlas has no dependencies beyond the standard library.

**Install** (pick one)

| You have | Run |
|---|---|
| Claude Code | `/plugin marketplace add navant/atlas` then `/plugin install atlas@atlas` (skill and MCP server, nothing else to install) |
| [uv](https://docs.astral.sh/uv/) | `uv tool install git+https://github.com/navant/atlas` |
| [pipx](https://pipx.pypa.io/) | `pipx install git+https://github.com/navant/atlas` |
| Only pip | `python3 -m pip install --user git+https://github.com/navant/atlas` |
| Nothing installed | Run any command as `python3 skills/atlas/scripts/atlas.py <command>` from a clone of this repo |

The plugin and the `atlas` command run the same code, so you can have both. Cowork or anywhere you upload plugins by hand: use [`dist/atlas.plugin`](dist/atlas.plugin). To update later: `uv tool upgrade atlas-context` or `pipx upgrade atlas-context`.

**Set up your memory folder** (once)

In Claude, say **"set up my context"**. It asks for one folder, then reads what Claude, Codex, Gemini and other tools already know about you and drafts your profile (`me.md`) and rules (`AGENTS.md`) for you to confirm. From the terminal:

```
atlas create --root "<your memory folder>"
```

Any folder works. A synced folder (OneDrive, Dropbox, iCloud) gives you the same memory on every machine. Already have an Obsidian vault? See [use an Obsidian vault you already have](#set-it-up-with-your-coding-agent).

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

Atlas never schedules itself. Pick the routines you want and schedule them with your OS (Windows Task Scheduler, `cron` or `launchd` on macOS, `cron` on Linux) or with an AI tool that runs on your machine.

| Routine | How often | Command | What it does |
|---|---|---|---|
| Keep search fresh | Hourly | `atlas admin index` | Picks up files you added or edited by hand. Never changes your files |
| Tidy up (dreaming) | Nightly | `atlas admin dream` | Removes duplicates, merges sync conflict copies, adds links and tags, keeps the Obsidian graph connected, moves overflow. Every removed line is saved and `atlas admin undo <date>` reverses a run |
| Secret check | Weekly | `atlas admin scan` | Reports any key or password that got into a file by hand |
| Inbox or daily brief | Each morning | an AI prompt, below | Reads new mail, chat or meetings for a workspace and keeps only the key points |

Schedulers start with a short `PATH`, so give the full path to `atlas` (`command -v atlas` prints it, for example `~/.local/bin/atlas`):

```
# macOS / Linux: crontab -e
0 * * * *  /full/path/to/atlas admin index
30 2 * * * /full/path/to/atlas admin dream
0 9 * * 1  /full/path/to/atlas admin scan >> ~/atlas-scan.log 2>&1

# Windows: Task Scheduler, program "atlas", arguments "admin dream", daily at 02:30
```

Run `atlas admin dream --dry-run` once and read what it would change before you schedule dreaming, above all on a folder that already held many notes.

**AI routines** (inbox, daily brief) use your AI tool's connectors. A headless Claude Code run works from any scheduler:

```
claude -p "atlas: read today's new emails for acme, check the ledger, keep the key decisions in acme, record what you read"
```

<details>
<summary>⏰ <b>Routines prompt</b>: let your coding agent schedule them</summary>

```text
Set up Atlas routines on this machine with the scheduler my OS has: `atlas admin index` hourly, `atlas admin scan` weekly into a log file, and `atlas admin dream` nightly at 02:30. Use the full path to atlas. Before scheduling dreaming, run `atlas admin dream --dry-run`, show me a summary, and schedule it only after I say yes. Show me the schedule entries before you add them.
```

</details>

Several bots can share one workspace (for example Claude and Grokbot both reading `acme` mail). The workspace ledger (`atlas admin ledger`) makes sure no email or chat is read twice.

## 4. After you install

A short checklist. Your coding agent can do each step if you paste the line.

| | Step | How |
|---|---|---|
| 🔄 | **Restart every tool you registered** | Claude Code, Claude Desktop, Codex, Gemini CLI, Cursor. Check Atlas shows up: `/mcp` in Claude Code and Gemini CLI, Settings > MCP in Cursor |
| 👤 | **Fill your profile** | Say "fill in my profile", or edit `self/me.md` (who you are, how you like answers) and `self/AGENTS.md` (rules every AI follows) |
| 🔐 | **Check for secrets already in your files** | `atlas admin scan` reports any key or password in your notes, without changing anything. Move real ones into your password manager |
| 🧹 | **Preview a cleanup** | `atlas admin dream --dry-run`. Read it before you schedule dreaming |
| ⏰ | **Schedule routines** | Index hourly, scan weekly, dream nightly once the preview looks right (see [Routines](#3-routines-you-can-set-up)) |
| 💻 | **Each other machine** | Install Atlas, then `atlas create --root` on the same synced folder. Atlas keeps the existing memory. The index is per machine and builds itself |
| ➕ | **Add your first workspace** | When a client or project needs its own memory: "new workspace acme" |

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

Every tool runs the same MCP server. If you installed with uv, pipx or pip, the command is `atlas mcp` (desktop apps may need the full path, from `command -v atlas`). Without installing, use `python3 <path to repo>/skills/atlas/scripts/atlas.py mcp` instead (`python` or `py` on Windows). `ATLAS_WORKSPACE` picks the workspace that tool uses by default. Leave it out to use your personal area (Self).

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

Any bot that can start a local process or call a command can use Atlas. Point it at the MCP server (`atlas mcp`) or have it call the `atlas` command directly.

Register it in Grok Bot (or any desktop bot) like this:

| Field | Value |
|---|---|
| Command | the full path from `command -v atlas`, for example `/Users/<you>/.local/bin/atlas` (desktop apps often do not see `~/.local/bin`) |
| Args | `["mcp"]` |
| Env | none (uses Self). Optional: `ATLAS_WORKSPACE=<name>` to pin a workspace |
| Run on | This computer |

**Bots that run in the cloud.** Atlas needs the memory folder as a real folder on the machine it runs on. A cloud bot can use your memory only if that machine mounts or syncs your drive (rclone, or the OneDrive or Google Drive client), then runs `atlas create --root <mounted folder>`. A Drive or OneDrive connector alone is not enough, and iCloud has no client for a Linux cloud machine. Each machine keeps its own index. Run dreaming on one machine only, and expect a short sync delay between machines.

Create the bot's workspace with `--bot <name>` so the ledger records which bot read what:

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
uv tool install git+https://github.com/navant/atlas    # or: pipx install ...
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
