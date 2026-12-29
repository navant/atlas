<div align="center">

# Atlas

### One memory for all your AI tools. Plain Markdown in a folder you own.

Tell one AI tool something, and every other tool knows it. Switching tools? Take your memory, skills, rules, commands and MCP servers with you.

<a href="https://github.com/navant/atlas/actions/workflows/ci.yml"><img src="https://github.com/navant/atlas/actions/workflows/ci.yml/badge.svg" alt="CI"></a> <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white" alt="Python 3.10+"> <img src="https://img.shields.io/badge/dependencies-none-2EA043" alt="No dependencies"> <img src="https://img.shields.io/badge/license-Apache_2.0-blue" alt="Apache 2.0"> <a href="https://navant.github.io/atlas/"><img src="https://img.shields.io/badge/docs-navant.github.io%2Fatlas-4051B5" alt="Documentation"></a>

[Install](#install) · [Add another AI](#add-another-ai) · [Connect your AI tool](#connect-your-ai-tool) · [Next steps](#next-steps) · [Your spaces](#your-spaces) · [Switch AI tools](#switch-ai-tools) · [Commands](#commands) · [Documentation](https://navant.github.io/atlas/) · [Developer wiki](https://github.com/navant/atlas/tree/main/wiki)

</div>

<img alt="Four layers. 1: your AI tools. 2: what they use, connectors, skills and other MCP tools. 3: Atlas, the context layer: the Atlas skill, then the atlas CLI and MCP server with its tools (fetch, search, add, update, create, AI toolkit, port, dream, undo, scan), then three memories: you, your work and interests, your team. 4: storage, a folder on your disk or synced drive, and a separate shared folder for the team." src="https://raw.githubusercontent.com/navant/atlas/main/docs/images/layers.svg" width="100%">

Your AI tools do the work, with their own connectors and skills. Atlas is the layer under all of them that keeps the context. The **Atlas skill** tells your AI when to remember, search, save and port. The **atlas CLI and MCP server** does the work, the same way for every tool. Your memory has three parts: **you**, **your work and interests**, and **your team**. It sits in your own storage, and a team's memory sits in its own shared folder.

## Why Atlas

| | |
|---|---|
| 🧠 **One memory, every tool** | Claude, OpenAI Codex, Gemini, Grok, DeepSeek, Cursor, Copilot, your own bots and any MCP tool read and write the same files. |
| 🚚 **Switch tools freely** | Move your memory, skills, rules, slash commands and MCP servers from one AI tool to another. Nothing is locked in. |
| 📄 **Your files, your folder** | Plain Markdown in any folder: on your computer, OneDrive, Google Drive, Dropbox or iCloud. No server, no account. |
| 🕰️ **Nothing old is lost** | An update keeps the old version, a delete goes to the archive, and a cleanup can be undone. |
| 🔒 **Safe by default** | A key, token or password is never saved, for every tool, because the check is in the code. Team memory gets only what you share. |

**Status:** 0.4. Early, tested on Windows, macOS and Linux. Full documentation: **[navant.github.io/atlas](https://navant.github.io/atlas/)**.

## Install

| You | Do this |
|---|---|
| Use a coding agent (Claude Code, Codex, Gemini CLI, Cursor, Copilot) and are new to Atlas | **[Way 1](#way-1-let-your-ai-set-it-up).** Paste one prompt; your agent does it all. |
| Use a desktop or chat app (Claude Desktop, Cowork, ChatGPT desktop), or want to do it by hand | **[Way 2](#way-2-do-it-yourself).** Install, connect, create your space. About five minutes. |
| Already have Atlas in one AI and want it in another | **[Add another AI](#add-another-ai).** A short prompt, or one config block. |

## Way 1: Let your AI set it up

Works with any AI that can run commands on your computer: Claude Code, Codex, Gemini CLI, Cursor, Copilot agent. Paste this:

```text
Install Atlas (https://github.com/navant/atlas) and set it up as the shared memory for my AI tools. Read the README first.
1. Install the atlas command as the README's "Way 2", step 1 says. Ask me before installing anything other than uv and Atlas. Check: atlas --version.
2. List the AI tools installed on this computer and ask which to connect. Connect each one I pick as the README's "Connect your AI tool" says (Claude Code: the plugin only; desktop apps: the full path from `command -v atlas`). Back up each config file first and keep my settings.
3. Use Atlas MCP tools if you already have them in this session; otherwise use the atlas command (new MCP tools only appear after a restart). If an atlas command fails with a read-only or sandbox error, ask me to approve it or use the MCP tools instead. Ask me, in one message, which folder to keep my memory in and which space to start with (Self, a workspace, a coding workspace for a repo, or a team). If the folder already holds Atlas memory, use it as it is. Otherwise create the space as "Way 2", step 3 says. Check: atlas admin status.
4. Fill that space as "First run" in https://raw.githubusercontent.com/navant/atlas/main/skills/atlas/SKILL.md says. Show me the drafts and save them only after I say yes.
5. Go through the README's "Next steps" with me: add the rules to each connected tool's instructions file, then offer capture, skills, routines and the hook one at a time. Show me each change first.
6. Check it works: ask me for one real thing to remember, save it with atlas add, then find it with atlas search.
Finish by listing what you connected, anything that failed, and which tools I need to restart.
```

It installs Atlas, connects the tools you pick, and asks you for the folder and which space to start with. Each change is shown to you first. Your AI can't run commands on your computer (Claude Desktop, Cowork, a chat app)? Use Way 2.

## Add another AI

Atlas is already set up and you want another AI to use the same memory. Nothing new to install and no new space: the other AI only needs to connect.

**An AI that can run commands** (Claude Code, Codex, ChatGPT desktop, Gemini CLI, Cursor, Copilot): open it and paste this.

```text
Atlas (https://github.com/navant/atlas) is already installed on this computer and holds my shared memory. Connect yourself to it. Read the README first.
1. Use Atlas MCP tools if you already have them in this session; otherwise use the atlas command (new MCP tools only appear after a restart). If an atlas command fails with a read-only or sandbox error, ask me to approve it or use the MCP tools instead. Check that Atlas works (atlas_admin_status, or atlas --version and atlas admin status). If it fails for another reason, stop and tell me.
2. If you already have Atlas MCP tools, you are connected: skip this step. Otherwise connect yourself as the README's "Connect your AI tool" says for this tool, using the full path from `command -v atlas`. Back up the config file first and keep my settings.
3. Ask me which space this tool should start in (Self, or a workspace that atlas admin status lists). Set ATLAS_WORKSPACE only if I pick a workspace.
4. Add the Atlas rules from the README's "Next steps" to your instructions file. Show me the change first.
5. Load my memory (atlas_fetch or atlas fetch), then find one thing I saved before (atlas_search or atlas search), to show it works.
Finish by telling me what you changed and whether I need to restart.
```

**A desktop or chat app** (Claude Desktop, Cowork, ChatGPT desktop, Grok Bot): open it in [Connect your AI tool](#connect-your-ai-tool), add the config, restart the app, then ask "what do you know about me from atlas?"

Your memory is already there: the new AI sees everything you saved from the first one. To bring this AI's own rules and skills over too, see [Switch AI tools](#switch-ai-tools).

## Way 2: Do it yourself

Three steps, each with a check: install the `atlas` command, connect your AI tool, create your space.

<details>
<summary>📋 <b>Show the three steps</b></summary>

### 1. Install the CLI

Atlas is on PyPI as [`atlas-context`](https://pypi.org/p/atlas-context). The command is `atlas`. It needs Python 3.10 or newer (uv brings its own).

```bash
uv tool install atlas-context
```

Or, with pipx:

```bash
pipx install atlas-context
```

**Check:** open a new terminal and run `atlas --version`. It prints a version number.

<details>
<summary>📦 <b>No uv or pipx? Other ways, updating and removing</b></summary>

**No uv, no Python, or not sure?** This installs [uv](https://docs.astral.sh/uv/) (a small installer that brings its own Python), then Atlas:

```bash
# macOS or Linux
curl -LsSf https://astral.sh/uv/install.sh | sh && ~/.local/bin/uv tool install atlas-context && ~/.local/bin/uv tool update-shell
```

```powershell
# Windows (PowerShell)
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"; uv tool install atlas-context; uv tool update-shell
```

**Have Python 3.10+ but no uv or pipx?** The Atlas installer makes its own virtual environment and links `atlas` into `~/.local/bin`:

```bash
# macOS or Linux
curl -LsSf https://raw.githubusercontent.com/navant/atlas/main/install.py | python3 -
```

```powershell
# Windows (PowerShell)
(Invoke-WebRequest -Uri https://raw.githubusercontent.com/navant/atlas/main/install.py -UseBasicParsing).Content | py -
```

Prefer to read it first? Download [`install.py`](https://raw.githubusercontent.com/navant/atlas/main/install.py), look it over, then run `python3 install.py`.

| You have | Run |
|---|---|
| Only pip | `python3 -m pip install --user atlas-context` |
| Want unreleased changes from `main` | `pipx install https://github.com/navant/atlas/archive/refs/heads/main.zip` (or the installer with `--main`) |
| A clone of this repo | Run any command as `python3 skills/atlas/scripts/atlas.py <command>` |

On macOS the built-in `python3` is 3.9, and on a Mac without developer tools it asks to install them: cancel, and use the uv line or get Python from python.org (or `brew install python`).

**`command not found`?** Run `export PATH="$HOME/.local/bin:$PATH"` for now, or `~/.local/bin/uv tool update-shell` and open a new terminal.

**To update:** `uv tool upgrade atlas-context` or `pipx upgrade atlas-context` (installer: run it again). Each release has a new version number. **To remove:** `uv tool uninstall atlas-context` or `pipx uninstall atlas-context`. Installer: `curl -LsSf https://raw.githubusercontent.com/navant/atlas/main/install.py | python3 - --uninstall`. Your memory folder is never touched.

</details>

### 2. Connect your AI tool

Open your tool in [Connect your AI tool](#connect-your-ai-tool) and add the config shown there. **Claude Code** needs no step 1: its plugin brings the command too.

### 3. Create your space

Pick where your memory lives: any folder, on your computer or in **OneDrive, Google Drive, Dropbox or iCloud** so it follows you to every computer. Then pick what to start with. Start with one, add others any time. **You don't need Self** for a workspace, a coding workspace or a team.

| Start with | Holds | Say to your AI | Or in a terminal |
|---|---|---|---|
| 👤 **Self** | You: profile, preferences, your own rules | "set up atlas for me" | `atlas create --root <folder>` |
| 📁 **Workspace** | One client, project or area | "set up atlas for my acme work" | `atlas create acme --root <folder>` |
| 💻 **Coding workspace** | Decisions and conventions for a repo | "set up atlas for this repo" | `atlas create web --root <folder> --coding --repo <repo>` |
| 👥 **Team** | Shared memory in a shared folder | "set up atlas for the acme team" | `atlas create acme-team --root <folder> --type team --path <shared folder>` |

Just say **"set up atlas"** and your AI asks both questions in one message. Add more later: "new workspace beta", "add Self", or the same commands without `--root`. What each space does: [Your spaces](#your-spaces).

Already have Atlas memory (another computer, a synced folder)? Give it that folder. Atlas uses it as it is: nothing is overwritten and nothing is asked again.

**Check:** say **"atlas status"**. It names your memory folder and lists your spaces.

Then see [Next steps](#next-steps).

**Try it:** in one tool say **"atlas remember we chose option B"** (in a repo or with your workspace named). Open a different tool, or a new chat, and ask **"what did we decide?"** It answers with what you just saved.

</details>

## Connect your AI tool

Your AI tool starts Atlas as a small local server (MCP, over stdio) with the command `atlas mcp`. Each tool keeps that setting in its own place, so pick yours below. Claude Code's plugin does it for you.

Two tips for every tool:

- **Use the full path** to `atlas`: `command -v atlas` (macOS, Linux) or `where atlas` (Windows) prints it. Desktop apps often cannot find `atlas` on their own.
- **To start in one workspace**, add the env value `ATLAS_WORKSPACE=<name>`. Leave it out to start in your own memory (Self).

| Tool | Where Atlas goes | Check |
|---|---|---|
| Claude Code | The plugin: `/plugin marketplace add navant/atlas`, `/plugin install atlas@atlas` | `/mcp` |
| Claude Desktop, Cowork | `claude_desktop_config.json` (Settings > Developer > Edit Config) | Connectors list |
| ChatGPT desktop, Codex | Settings > MCP servers, or `~/.codex/config.toml` (shared) | `/mcp` |
| Cursor | `~/.cursor/mcp.json` | MCP list shows Atlas enabled |
| VS Code with Copilot | `code --add-mcp ...` or **MCP: Add Server** | **MCP: List Servers** |
| Copilot CLI | `copilot mcp add atlas -- atlas mcp` | `/mcp` |
| Gemini CLI | `gemini mcp add -s user atlas atlas mcp` | `gemini mcp list` |
| Windsurf | The MCP config file, opened from Windsurf | MCP list after refresh |
| opencode | `opencode mcp add atlas --global -- atlas mcp` | `opencode mcp list` |
| Grok Bot desktop | Command, args and env fields in the app | Tools list |
| Claude.ai, ChatGPT web, grok.com | Not possible: they only reach servers on the internet, not your computer | |

<details>
<summary><img src="https://img.shields.io/badge/-Claude-D97757&logo=claude&logoColor=white" height="20" alt="Claude"> <b>Claude Code</b></summary>

The plugin gives you the skill and the MCP server together, and brings the `atlas` code with it.

```
/plugin marketplace add navant/atlas
/plugin install atlas@atlas
```

Restart Claude Code. **Check:** `/mcp` lists Atlas.
</details>

<details>
<summary><img src="https://img.shields.io/badge/-Claude-D97757?logo=claude&logoColor=white" height="20" alt="Claude"> <b>Claude Code: more options</b></summary>

**Install from a file.** Where you can't add a marketplace, use [`dist/Claude/atlas.plugin`](https://github.com/navant/atlas/blob/main/dist/Claude/atlas.plugin). It is rebuilt with `python3 scripts/build_plugin.py` whenever the plugin changes.

**Python.** The plugin starts its server with `python3` (Python 3.10 or newer). macOS: the built-in `python3` is 3.9, so install a newer one (`brew install python` or python.org). Windows: if `python3` is not found, install Python from the Microsoft Store or the Python install manager, or edit the plugin's `.mcp.json` to use `py`. The plugin files are `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` and `.mcp.json`. The code ships inside the skill, so nothing else needs installing.

**Updating.** Each release has a new version number, so `claude plugin marketplace update atlas`, then `claude plugin update atlas@atlas`, then restart Claude Code. If it still says "already at the latest version" (installs from before 0.2.0), reinstall once: `claude plugin uninstall atlas@atlas`, `claude plugin install atlas@atlas`.

**MCP server only:** `claude mcp add --scope user atlas -- atlas mcp`, then `claude mcp list` shows it Connected. **Skill only:** copy `skills/atlas` to `~/.claude/skills/atlas`.
</details>

<details>
<summary><img src="https://img.shields.io/badge/-Claude-D97757&logo=claude&logoColor=white" height="20" alt="Claude"> <b>Claude Desktop and Cowork</b></summary>

Atlas must run on your computer to reach your memory folder, so add it as a local MCP server. Desktop chats and Cowork then share it.

1. Find the full path of `atlas`: `command -v atlas` (macOS, Linux) or `where atlas` (Windows).
2. In the Claude app open **Settings > Developer > Edit Config** (on macOS, Settings is in the Claude menu in the menu bar). This opens `claude_desktop_config.json` (macOS `~/Library/Application Support/Claude/`, Windows `%APPDATA%\Claude\`). Add Atlas under `mcpServers` and keep everything else in the file:

   ```json
   {
     "mcpServers": {
       "atlas": { "command": "/full/path/to/atlas", "args": ["mcp"] }
     }
   }
   ```

   Optional: add `"env": { "ATLAS_WORKSPACE": "<your workspace>" }`.
3. Quit the Claude app fully (on macOS, Cmd+Q) and reopen it.

**Check:** the **+** button > **Connectors** lists Atlas. In Cowork, start a new task: an open task does not pick up new tools. Cowork can use Atlas only in tasks that run on this computer, not in the cloud. Not there? See `mcp-server-atlas.log` in `~/Library/Logs/Claude` (Windows `%APPDATA%\Claude\logs`).

**Why not upload `atlas.plugin`?** An uploaded plugin runs in Claude's own sandbox, which cannot see a memory folder on your computer. Use the config above.

**After an Atlas update:** update the command, quit and reopen the Claude app, and start a new Cowork task.
</details>

<details>
<summary><img src="https://img.shields.io/badge/-ChatGPT_and_Codex-412991" height="20" alt="ChatGPT and Codex"> <b>ChatGPT desktop and Codex</b></summary>

**Local plugin for ChatGPT desktop and Codex.** Install Atlas first and check that `atlas --version` works on your PATH. Download [atlas.zip](https://github.com/navant/atlas/raw/main/dist/ChatGPT/atlas.zip) and extract it into a permanent folder called `atlas-local`, including the hidden `.agents` folder. From its parent folder run:

```text
codex plugin marketplace add ./atlas-local
codex plugin add atlas@atlas-local
```

Restart ChatGPT desktop and check `/mcp` in a Work or Codex thread. The plugin provides the Atlas skill and runs `atlas mcp` locally. Skip manual server setup if you use the plugin.

**Manual setup.** The ChatGPT desktop app, the Codex CLI and the Codex IDE extension share one config, `~/.codex/config.toml`. Add Atlas once and all three have it.

**In the ChatGPT desktop app:** **Settings > MCP servers > Add server**, choose **STDIO**, enter the full path to `atlas` as the command and `mcp` as the argument, save, then restart the app.

**Or in a terminal:**

```bash
codex mcp add atlas -- atlas mcp
```

**Or in the file** `~/.codex/config.toml`:

```toml
[mcp_servers.atlas]
command = "/full/path/to/atlas"
args = ["mcp"]
```

Optional: a `[mcp_servers.atlas.env]` table with `ATLAS_WORKSPACE = "<name>"`.

**Check:** `codex mcp list`, or type `/mcp` in the ChatGPT app or Codex. In the ChatGPT app, use Atlas from a Work or Codex thread: local tools may not show up in a plain chat yet.

**ChatGPT on the web** cannot reach a server on your computer.

Optional: add "Use Atlas tools for memory" to your `AGENTS.md`.
</details>

<details>
<summary><img src="https://img.shields.io/badge/-Cursor-000000&logo=cursor&logoColor=white" height="20" alt="Cursor"> <b>Cursor</b></summary>

Add this to `~/.cursor/mcp.json` (all projects) or `.cursor/mcp.json` (one project):

```json
{
  "mcpServers": {
    "atlas": { "type": "stdio", "command": "/full/path/to/atlas", "args": ["mcp"] }
  }
}
```

**Check:** Cursor's MCP list shows Atlas enabled, with its tools listed. Problems show in the Output panel under **MCP Logs**. Cursor asks before it runs a tool. Its cloud agents do not read this file.
</details>

<details>
<summary><img src="https://img.shields.io/badge/-Copilot-007ACC&logo=githubcopilot&logoColor=white" height="20" alt="Copilot"> <b>GitHub Copilot (VS Code and Copilot CLI)</b></summary>

**VS Code:** run this once, or use **MCP: Add Server** from the command palette:

```bash
code --add-mcp '{"name":"atlas","type":"stdio","command":"/full/path/to/atlas","args":["mcp"]}'
```

In a config file VS Code uses the key `servers` (not `mcpServers`) and needs `"type": "stdio"`. **Check:** **MCP: List Servers** shows Atlas. Then ask Copilot Chat, in Agent mode, "what do you know about me from atlas?" and accept the trust prompt.

**Copilot CLI:**

```bash
copilot mcp add atlas -- atlas mcp
```

It saves to `~/.copilot/mcp-config.json`. **Check:** `/mcp` in a session, or `copilot mcp list`.
</details>

<details>
<summary><img src="https://img.shields.io/badge/-Gemini-8E75B2&logo=googlegemini&logoColor=white" height="20" alt="Gemini"> <b>Gemini CLI</b></summary>

```bash
gemini mcp add -s user atlas /full/path/to/atlas mcp
```

`-s user` makes it work in every folder (the default is this project only). It writes `mcpServers` in `~/.gemini/settings.json`. **Check:** `gemini mcp list` shows Atlas connected, or `/mcp` in a session. Shows disconnected? Run `gemini trust` in that folder.

**Antigravity CLI** (`agy`, which took over from Gemini CLI) reads MCP servers from `~/.gemini/config/mcp_config.json`, with the same `mcpServers` block.
</details>

<details>
<summary><img src="https://img.shields.io/badge/-Windsurf-0B100F&logo=windsurf&logoColor=white" height="20" alt="Windsurf"> <b>Windsurf</b></summary>

In Windsurf, open the MCP menu in Cascade and choose **Open MCP config file** (or **Settings > Tools > Add Server**). The file's location has changed between versions, so open it from Windsurf. Add:

```json
{
  "mcpServers": {
    "atlas": { "command": "/full/path/to/atlas", "args": ["mcp"] }
  }
}
```

Then press refresh in the MCP panel. **Check:** Atlas is in the MCP list. On a company plan an admin may need to allow it.
</details>

<details>
<summary><img src="https://img.shields.io/badge/-opencode-333333" height="20" alt="opencode"> <b>opencode</b></summary>

```bash
opencode mcp add atlas --global -- atlas mcp
```

Or in `~/.config/opencode/opencode.json`:

```json
{
  "mcp": {
    "servers": {
      "atlas": { "type": "local", "command": ["/full/path/to/atlas", "mcp"] }
    }
  }
}
```

Env goes under `environment`. **Check:** `opencode mcp list`, or `/mcps` in a session.
</details>

<details>
<summary><img src="https://img.shields.io/badge/-Grok_Bot-000000&logo=x&logoColor=white" height="20" alt="Grok Bot"> <b>Grok Bot (desktop) and your own bots</b></summary>

Any bot that can start a local process can use Atlas. In Grok Bot (or any desktop bot), add an MCP server:

| Field | Value |
|---|---|
| Command | the full path from `command -v atlas`, for example `/Users/<you>/.local/bin/atlas` |
| Args | `["mcp"]` |
| Env | none (uses Self). Optional: `ATLAS_WORKSPACE=<name>` |
| Run on | This computer |

**grok.com** connectors only accept servers on the internet, so they cannot reach Atlas on your computer.

**Bots in the cloud.** Atlas needs the memory folder as a real folder on the machine it runs on. A cloud bot can use your memory only if that machine mounts or syncs your drive (rclone, or the OneDrive or Google Drive client), then runs `atlas create --root <mounted folder>`. A Drive or OneDrive connector alone is not enough. Each machine keeps its own index. Run dreaming on one machine only.

Create the bot's workspace with `--bot <name>` so the ledger records which bot read what:

```
atlas create acme --bot grokbot
atlas admin ledger mail:<id> --ws acme            # which items are new
atlas admin ledger mail:<id> --record --by grokbot --ws acme
```

A bot that only uses the tools, without the Atlas skill, still gets the secret check, the team guard and version history, because those are in the code.
</details>

<details>
<summary><img src="https://img.shields.io/badge/-Any_MCP_tool-444444&logo=modelcontextprotocol&logoColor=white" height="20" alt="Any MCP tool"> <b>Any other MCP tool</b></summary>

Atlas is a standard MCP server over stdio. Give the tool:

- command: the full path to `atlas` (or `python3`)
- args: `["mcp"]` (or `["<repo>/skills/atlas/scripts/atlas.py", "mcp"]`)
- env (optional): `ATLAS_WORKSPACE=<workspace name>`

Tools exposed (25): `atlas_create`, `atlas_fetch`, `atlas_add`, `atlas_update`, `atlas_delete`, `atlas_search`, `atlas_archive`, the five `atlas_ai_*` tools and the thirteen `atlas_admin_*` tools. Full list: [MCP tools](https://navant.github.io/atlas/reference/mcp-tools/).
</details>

<details>
<summary><img src="https://img.shields.io/badge/-Terminal-2E3440?logo=gnubash&logoColor=white" height="20" alt="Terminal"> <b>Terminal only (no AI tool)</b></summary>

Run `atlas create --root <dir>`, then any command in [Commands](#commands). Add `--json` to any of them for scripting.
</details>

## Next steps

Atlas is set up. These six make it work well. Your AI offers the important ones after setup; you can also just say the words.

| | Step | Why it matters | Say |
|---|---|---|---|
| 1 | 📝 **Fill your space** | Your AI knows who you are, or what a workspace is for | "fill in my profile" · "fill web from this repo" |
| 2 | 📏 **Teach every tool the rules** | Without them, a tool may never load or save memory | "add the Atlas rules to my tools" |
| 3 | 📥 **Capture what your AI already knows** | Brings over this tool's memory of you, duplicates skipped | "atlas import my memory" |
| 4 | 🧰 **Register your skills and tools** | Skills, rules, commands and MCP servers saved once, ready for any tool | "atlas register my skills" |
| 5 | 🌙 **Schedule dreaming** | A nightly tidy-up keeps memory small and tidy, and can be undone | "set up routines" |
| 6 | 🪝 **Load at session start** (Claude Code) | Your space is loaded every time, not only when the AI remembers | "add the Atlas hook for web" |

<details>
<summary>📏 <b>2. The rules</b></summary>

Your AI shows these four lines and adds them to each tool's global instructions file (`~/.claude/CLAUDE.md`, `~/.codex/AGENTS.md`, `~/.gemini/GEMINI.md`, Cursor rules) only after you say yes, next to what is already there:

```text
- At the start of each session, run `atlas fetch` and follow the rules it returns.
- Search Atlas before answering about my past work, clients or decisions.
- When I decide something or say "remember", save it with `atlas add`, with a [[link]], source and date.
- Never save passwords or keys.
```

</details>

<details>
<summary>📥 <b>3 and 4. Capture memory, register skills (AI Toolkit)</b></summary>

**"atlas import my memory"**: your AI lists what this tool remembers about you, drops what Atlas already knows, asks about anything stale, and saves each line after a yes. Personal lines go to Self only.

**"atlas register my skills"**: your AI finds the skills, rules, slash commands, hooks and MCP servers in your tools (`atlas ai discover`) and saves the ones you pick into your AI Toolkit, inside your memory folder. Keys and tokens are never copied. Later, in any tool, "atlas install <item>" writes it there after you say yes, and "atlas migrate <item> to <tool>" converts it. See [Switch AI tools](#switch-ai-tools).

</details>

<details>
<summary>🌙 <b>5. Dreaming and other routines</b></summary>


Say "set up routines": your AI offers these and schedules only what you pick. Atlas never schedules itself. Your AI, or you, add them to your computer's scheduler (Task Scheduler on Windows, `cron` or `launchd` on macOS, `cron` on Linux), with the full path to `atlas`:

| Routine | How often | Command | What it does |
|---|---|---|---|
| Keep search fresh | Hourly | `atlas admin index` | Picks up files you added or edited by hand |
| Tidy up (dreaming) | Nightly | `atlas admin dream` | Tidies Atlas's memory files: removes duplicates, merges sync conflict copies, repairs links, merges tag spellings, removes empty folders Atlas made. Your other notes are left alone. `atlas admin undo <date>` reverses a run |
| Secret check | Weekly | `atlas admin scan` | Reports any key or password that got into a file by hand |

```
# macOS / Linux: crontab -e
0 * * * *  /full/path/to/atlas admin index
30 2 * * * /full/path/to/atlas admin dream
0 9 * * 1  /full/path/to/atlas admin scan >> ~/atlas-scan.log 2>&1
```

Run `atlas admin dream --dry-run` once before you schedule dreaming. If no tidy-up has run for a week, your AI reminds you once. Several bots can share one workspace: the ledger (`atlas admin ledger`) makes sure no email or chat is read twice.

</details>

<details>
<summary>🪝 <b>6. The session-start hook</b> (Claude Code)</summary>

**What it is.** A hook is a command Claude Code runs on its own at a set moment. This one runs when a session starts or resumes, and after `/clear` or a compact, and hands Claude your space's rules and memory, so it starts already knowing them.

**Is it safe?** It only reads your memory folder. It sends nothing over the network, writes nothing, prints nothing when no space applies, and never stops a session. Atlas never adds it by itself: you choose the space and the place, and your AI adds it only after you say yes.

**What it costs.** Every session starts with that space's text: its rules, its `memory.md` (at most 150 lines) and your profile, plus a short Atlas guide. Pick the space you use most, not all of them.

**Where it goes.** One place per hook:

| Load | Goes in | Ask |
|---|---|---|
| A space in every session | `~/.claude/settings.json` | "add the Atlas hook for me" (Self) or "for acme" |
| A space only in one folder | `<folder>/.claude/settings.local.json` | "add the Atlas hook for acme in ~/clients/acme" |
| A coding workspace in its repos | each linked repo's `.claude/settings.local.json` | "add the Atlas hook for web" |

**What gets added.** Your AI shows you this before adding it:

```json
{
  "hooks": {
    "SessionStart": [
      {
        "matcher": "startup|resume|clear|compact",
        "hooks": [{ "type": "command", "command": "\"/full/path/to/atlas\" admin hook --ws web", "timeout": 15 }]
      }
    ]
  }
}
```

See it yourself: `atlas admin hook --show --ws <space> [--folder <dir>]` (writes nothing). **To turn it off**, delete that entry, or say "remove the Atlas hook".

**Plugin only?** Install the atlas command first (step 1). Without it the hook points into the plugin's own folder, which can move when the plugin updates, and `--show` warns you.

**Other tools** have no Atlas hook yet. The rules in step 2 do the same job there, as long as the AI follows them.

</details>

<details>
<summary>💾 <b>7. Save what Claude writes</b> (Claude Code, opt in)</summary>

**What it is.** The session-start hook reads memory into Claude. The capture hook is its pair: after every file Claude writes or edits (`Write`, `Edit`, `MultiEdit`, `NotebookEdit`), it saves the result in Atlas, so the work is searchable, versioned and readable by your other AI tools and in Obsidian.

**Where it goes.** Each file goes to the right space, chosen from its folder: a workspace whose capture folders hold it, else a coding workspace for that code, else Self. A team workspace is never written to this way: those files go to its paired personal workspace. Map a client folder once: "capture ~/clients/acme into acme" (`atlas admin capture-folder ~/clients/acme --ws acme`).

**What gets saved.** Markdown and text files are copied to `Incoming/claude/<date>-<name>.md`, with a `file:///` link to the source, the time and the session in front matter. Editing the file again updates that copy (the old version is kept). Anything else (a deck, a spreadsheet) gets one line in `Incoming/claude-writes.md`. Nothing is saved from the memory folder, temp folders, `~/.claude`, secret files (`.env`, keys) or `node_modules` and the like. A file that holds a secret is never copied: it gets a `secret-blocked` line.

**Is it safe?** It runs in the background, prints nothing, never stops a session, and writes only inside your memory folder, through the same secret check as every Atlas write. Errors go to `.atlas/capture-errors.log` in the memory folder.

**How to turn it on.** Say "save everything Claude writes". Your AI runs `atlas admin capture --show` (writes nothing), shows you the entry and where it goes (`~/.claude/settings.json` by default, or one folder with `--folder`), and adds it only after you say yes. `--ws <space>` sends every capture to one space. **To turn it off**, delete that entry: `atlas admin capture --off` says which.

**Codex too.** Say "save everything Codex writes": `atlas admin capture --show --tool codex` gives the entry for `~/.codex/hooks.json`. Trust it with `/hooks` in Codex. See [the guide](https://navant.github.io/atlas/guides/capture/).

Copied types, size limit and skipped folders can be changed in `atlas.json` under `"capture"`: `copy_extensions` (default `[".md", ".txt"]`), `log_extensions` (`"*"`), `max_copy_kb` (512) and `exclude` (globs).

</details>

## Your spaces

Atlas has four kinds of space. Use any mix; none needs another.

**Self.** What every AI should know about you: who you are, how you like answers, rules for every tool. When you create it, your AI drafts your profile from what your tools already know about you and saves it only after you say yes. Every workspace can read your profile (`me.md`), never your private notes.

**Workspace.** Keeps one client or project apart from the rest. Your AI asks what it is for and whether a folder already holds notes for it, then drafts its rules and memory for you to confirm.

**Coding workspace.** For a code repo. Atlas holds the decisions, conventions and gotchas. CodeGraph, if you use it, reads the code. The workspace's rules tell every AI: use CodeGraph first for code questions, keep only decisions in Atlas, never code. Inside a linked repo it is the default, so "remember we chose SQLite" lands there with no `--ws`. Link more folders with `atlas admin repo <folder> --ws web`. Indexing a repo with CodeGraph stays your call.

**Team.** A folder on a shared drive that every member's AI reads. Each member runs the same command; the first creates it, the others join it. Add `--members ana,ben` and `--pair <your workspace>` to link it to your own. Notes go to the team only when you say "tell the team". A line about pay, health, HR, legal matters, money, contact details or your own sensitive words is blocked unless you say "share it anyway". The guard is in the code, so it holds for every tool.

**Without Self.** Memory set up straight into a workspace, coding workspace or team has no `self/` folder at all. Search, status, tidy-up and the index work across your spaces as usual. A save, read or profile step aimed at Self is refused with a clear message, so name the space (`--ws <name>`), work inside a linked repo, or set `ATLAS_WORKSPACE=<name>` for a tool. Nothing is ever saved to a team unless you name it. Add Self any time with **"add Self"** (`atlas create self`).

**Load a space at session start (optional).** In Claude Code, a hook can load any space, Self, a workspace or a team, when a session starts. See [Next steps, step 6](#next-steps).

## Switch AI tools

Leaving one AI tool for another, or using several? Atlas carries your setup across in two places:

1. **In the tool you use now**, say **"atlas port my setup to <new tool>"**. Your AI lists everything it found, grouped by kind, and says what moves as is, what gets converted, and what cannot move. You pick; it saves your choices to Atlas and converts them for the new tool. Say **"atlas import my memory"** to bring along what this tool remembers about you.
2. **In the new tool**, say **"atlas install <item>"** for each item. Your AI shows each file and where it goes, and writes it only after you say yes. Your memory needs no step: the new tool reads it at the start of every session.

| Moves | Notes |
|---|---|
| Memory: facts, preferences, decisions | Through "atlas import my memory". Duplicates are skipped |
| Rules and custom instructions | `CLAUDE.md`, `AGENTS.md`, `GEMINI.md`, Cursor rules, converted to the new tool's format |
| Skills, slash commands, saved prompts, evals | Converted to the new tool's format |
| MCP servers | Copied without keys and tokens: you fill those in again |
| Hooks | Only where the new tool has hooks; otherwise they become a written rule |

> **What does not move:** chat history, logins and keys, model and plan settings, and project files inside web apps (ChatGPT, Claude.ai, the Grok app). For a web app, your AI gives you the converted text to paste.

## Commands

Talk to your AI, and start with "atlas" when you want to be sure it uses Atlas. Say **"atlas help"** any time for the list. Prefer a terminal? Every phrase has a command.

```text
Monday, in Claude Code
  you    atlas remember we chose option B for Acme pricing
  atlas  saved to workspaces/acme/memory.md

Wednesday, in Codex
  you    what did we decide on Acme pricing?
  atlas  [decision] Chose option B for pricing. [[Acme]] (2026-12-21)
```

| To | Say | Or type |
|---|---|---|
| **Get started** | "set up atlas" · "set up atlas for this repo" · "add Self" · "fill in my profile" | `atlas create --root <dir>` · `atlas create self` · `atlas admin init` |
| **Remember** | "atlas remember we chose option B" · "remember I like short answers" | `atlas add memory.md --text "<line>"` (`--preview` to see suggested links first) · `atlas update memory.md --settle "<old>" --with "<new>" --as replaced` |
| **Make a page** | "make a page for Ana Lee" · "write up the Acme offsite" · "make a topic page for pricing" | `atlas create "Ana Lee.md" --template person` (also `event`, `topic`) |
| **Find** | "what do we know about pricing?" · "atlas find option B" · "atlas related Acme" | `atlas search <text>` (`--tag`, `--category`, `--past`, `--history`, `--backlinks`, `--related`) |
| **Read** | "what does atlas know about me?" | `atlas fetch [<file>]` (no file: what an AI reads at session start) |
| **Save an output** | "atlas save this" (a report or plan becomes a page; a PDF, deck or link gets a line pointing to it) | `atlas create <file>.md` (`--template project`, `area`, `person`, `event`, `topic`) · `atlas update <file>` (old version kept) |
| **Keep a client or project apart** | "new workspace acme" · "fill acme from my Acme folder" | `atlas create acme` · `atlas create <folder>/` |
| **Remember decisions for code** | "new coding workspace web for this repo" · "link this repo to web" | `atlas create web --coding --repo <dir>` · `atlas admin repo <dir> --ws web` |
| **Share with your team** | "new team workspace acme-team in <shared folder>" · "atlas tell the team the kickoff moved" | `atlas create acme-team --type team --path <dir>` · `atlas admin pair` |
| **Move to another AI tool** | "atlas port my setup to Codex" · "atlas import my memory" | `atlas ai discover` · `atlas ai migrate <item> --to <tool>` |
| **Share skills between tools** | "atlas register my skills" · "atlas install pdf-report" | `atlas ai register` · `atlas ai list` · `atlas ai install <item> --tool <tool>` |
| **Put away** | "delete this note" · "archive the acme project" | `atlas delete <file>` (to the archive) · `atlas archive <folder>` |
| **Keep it tidy** | "atlas status" · "atlas clean up" · "atlas undo last cleanup" · "set up routines" · "add the Atlas hook" | `atlas admin status` · `atlas admin dream` · `atlas admin undo <date>` · `atlas admin hook --show` |
| **See what changed** | "atlas git history" · "what changed in memory.md?" | `atlas admin git` · `atlas admin git --log memory.md --diff` (optional, needs git, stays on this computer) |
| **Save what Claude writes** | "save everything Claude writes" · "capture ~/clients/acme into acme" | `atlas admin capture --show` · `atlas admin capture-folder <dir> --ws acme` |

After each action your AI suggests one sensible next step. In a terminal, content comes from `--text` or standard input, `--ws <name>` picks a workspace and `--json` gives short JSON. `atlas mcp` runs the MCP server. More: [everyday use](https://navant.github.io/atlas/guides/everyday-use/) and the [CLI reference](https://navant.github.io/atlas/reference/cli/).

## How it works

<details>
<summary>🧭 <b>Inside Atlas, and a day with Atlas</b></summary>

Your AI tools talk to Atlas on your machine over MCP. Atlas reads and writes your Markdown folder and keeps a local search index.

<img alt="Your AI tools talk to Atlas on your machine over MCP. Atlas reads and writes your Markdown memory folder and keeps a local search index. Obsidian can open the same files." src="https://raw.githubusercontent.com/navant/atlas/main/docs/images/architecture.svg" width="100%">

A session loads memory, searches it to answer, saves decisions, and a nightly tidy-up keeps it clean.

<img alt="Four steps: atlas fetch at session start, atlas search to answer, atlas add to remember a decision, atlas admin dream overnight." src="https://raw.githubusercontent.com/navant/atlas/main/docs/images/day.svg" width="100%">

</details>

## More

<details>
<summary>🕸️ <b>Obsidian (optional)</b>: see your memory as a graph</summary>

Atlas does not need Obsidian. Obsidian is a free app that opens the same Markdown files and adds a graph of your clients, projects, people and decisions, backlinks and phone access.

**New to Obsidian:** in Obsidian, choose **Open folder as vault** and pick your memory folder. That's all. Atlas writes each memory line with a `[[link]]`, and nightly dreaming keeps the graph connected.

**Already have a vault?** Atlas can use it as your own memory (Self). Your notes move into a `self/` folder, through Obsidian so every link updates. Paste this into a coding agent:

```text
I want Atlas to use my existing Obsidian vault at "<vault folder>" as Self, and keep my own folder names.
1. Back up the vault to a .tgz outside the vault first and tell me where it is.
2. Run `atlas create --root "<vault folder>"`.
3. List the plugins that write files on their own (task sync, reminders, backups). Ask me which to turn off while notes move.
4. With Obsidian running, move every top-level note and folder into `self/` through Obsidian (Obsidian CLI `move`), so links update. One item at a time.
5. With Obsidian closed, update every plugin setting that holds a folder or template path to the new `self/...` path. Back up each settings file first.
6. Prefix folder paths in Dataview queries with `self/`.
7. Set "folders" in atlas.json to my own folder names (for example "01 Projects", "04 Outputs"), and add a rule to self/AGENTS.md to always use them.
8. Reopen Obsidian and check that today's daily note and its template resolve, and that unresolved links did not grow.
9. Run `atlas admin index` and `atlas admin scan`, and report what scan found without changing any file.
```

More: [Obsidian guide](https://navant.github.io/atlas/guides/obsidian/).

</details>

<details>
<summary>💻 <b>Another computer</b></summary>

Install Atlas there (steps 1 and 2), then say "set up atlas" and give it the folder you already have. Atlas uses your memory as it is and only builds this computer's search index. Run dreaming on one computer only.

</details>

## Where your data lives

```
My Memory/                    your folder, can be synced
├── atlas.json                the one settings file
├── templates/                memory, project, area, person, event, topic
├── self/                     you: AGENTS.md, me.md, memory.md, AI-Toolkit/, Archive/
└── workspaces/alpha/         AGENTS.md, memory.md, Archive/ (other folders appear when used)
                              plus anything you add: Clippings/, Daily Notes/ ...

<local app data>/atlas/       this machine only
├── atlas.db                  search index, rebuilt from the files
└── config.json               where your memory folder is
```

A team workspace lives in its own shared folder. A coding workspace lives here like any other; your code stays where it is.

## Privacy

- Secrets (API keys, tokens, passwords) are never written. Atlas blocks a write that holds one, and `atlas admin scan` reports any already in your files. Keep them in your password manager.
- Sensitive content (pay, health, personal details) is tagged `[sensitive]`. It is left out of normal search and of what an AI loads at session start.

## Development

```
python -m venv .venv
.venv/Scripts/python -m pip install -e .[dev]
.venv/Scripts/python -m pytest
```

On macOS and Linux use `.venv/bin/python`. Standard library only. Design: [docs/CONTEXT-ARCHITECTURE.md](https://github.com/navant/atlas/blob/main/docs/CONTEXT-ARCHITECTURE.md). Internal developer wiki: [wiki/](https://github.com/navant/atlas/tree/main/wiki). Documentation rules: [AGENTS.md](https://github.com/navant/atlas/blob/main/AGENTS.md).
