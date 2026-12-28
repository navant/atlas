# Connect your AI tool

Your AI tool starts Atlas as a small local server (MCP, over stdio) with the command `atlas mcp`. Each tool keeps that setting in its own place.

Two tips for every tool:

- **Use the full path** to `atlas`. `command -v atlas` (macOS, Linux) or `where atlas` (Windows) prints it. Desktop apps often cannot find `atlas` on their own.
- **To start in one workspace**, add the environment value `ATLAS_WORKSPACE=<name>`. Leave it out to start in your own memory (Self).

| Tool | Where Atlas goes | Check |
|---|---|---|
| [Claude Code](#claude-code) | The plugin: `/plugin marketplace add navant/atlas`, `/plugin install atlas@atlas` | `/mcp` |
| [Claude Desktop, Cowork](#claude-desktop-and-cowork) | `claude_desktop_config.json` (Settings > Developer > Edit Config) | Connectors list |
| [ChatGPT desktop, Codex](#chatgpt-desktop-and-codex) | Settings > MCP servers, or `~/.codex/config.toml` (shared) | `/mcp` |
| [Cursor](#cursor) | `~/.cursor/mcp.json` | MCP list shows Atlas enabled |
| [VS Code with Copilot](#github-copilot) | `code --add-mcp ...` or **MCP: Add Server** | **MCP: List Servers** |
| [Copilot CLI](#github-copilot) | `copilot mcp add atlas -- atlas mcp` | `/mcp` |
| [Gemini CLI](#gemini-cli) | `gemini mcp add -s user atlas atlas mcp` | `gemini mcp list` |
| [Windsurf](#windsurf) | The MCP config file, opened from Windsurf | MCP list after refresh |
| [opencode](#opencode) | `opencode mcp add atlas --global -- atlas mcp` | `opencode mcp list` |
| [Grok Bot desktop, your own bots](#grok-bot-and-your-own-bots) | Command, args and env fields in the app | Tools list |
| Claude.ai, ChatGPT web, grok.com | Not possible. They only reach servers on the internet, not your computer. | |

## Claude Code

The plugin gives you the skill and the MCP server together, and brings the `atlas` code with it.

```text
/plugin marketplace add navant/atlas
/plugin install atlas@atlas
```

Restart Claude Code. **Check:** `/mcp` lists Atlas.

??? note "More options: file install, Python, updating, server or skill only"
    **Install from a file.** Where you cannot add a marketplace, use [`dist/Claude/atlas.plugin`](https://github.com/navant/atlas/blob/main/dist/Claude/atlas.plugin).

    **Python.** The plugin starts its server with `python3` (Python 3.10 or newer). On macOS the built-in `python3` is 3.9, so install a newer one. On Windows, if `python3` is not found, install Python from python.org or the Microsoft Store, or edit the plugin's `.mcp.json` to use `py`.

    **Updating.** `claude plugin marketplace update atlas`, then `claude plugin update atlas@atlas`, then restart Claude Code. If it says "already at the latest version" on an install from before 0.2.0, reinstall once: `claude plugin uninstall atlas@atlas`, then `claude plugin install atlas@atlas`.

    **MCP server only:** `claude mcp add --scope user atlas -- atlas mcp`. **Skill only:** copy `skills/atlas` to `~/.claude/skills/atlas`.

!!! info "Plugin and command update separately"
    The plugin comes from the GitHub repo and updates when you run `claude plugin update`. The `atlas` command comes from PyPI and updates with `uv tool upgrade atlas-context`. Both carry the same version number.

## Claude Desktop and Cowork

Atlas must run on your computer to reach your memory folder, so add it as a local MCP server. Desktop chats and Cowork then share it.

1. Find the full path of `atlas`: `command -v atlas` (macOS, Linux) or `where atlas` (Windows).
2. In the Claude app open **Settings > Developer > Edit Config**. This opens `claude_desktop_config.json` (macOS `~/Library/Application Support/Claude/`, Windows `%APPDATA%\Claude\`). Add Atlas under `mcpServers` and keep everything else in the file:

    ```json
    {
      "mcpServers": {
        "atlas": { "command": "/full/path/to/atlas", "args": ["mcp"] }
      }
    }
    ```

    Optional: add `"env": { "ATLAS_WORKSPACE": "<your workspace>" }`.

3. Quit the Claude app fully (on macOS, Cmd+Q) and reopen it.

**Check:** the **+** button > **Connectors** lists Atlas. In Cowork, start a new task: an open task does not pick up new tools. Cowork can use Atlas only in tasks that run on this computer. Not there? See `mcp-server-atlas.log` in `~/Library/Logs/Claude` (Windows `%APPDATA%\Claude\logs`).

!!! question "Why not upload `atlas.plugin` to the Claude app?"
    An uploaded plugin runs in Claude's own sandbox, which cannot see a memory folder on your computer. Use the config above.

## ChatGPT desktop and Codex

**Local plugin for ChatGPT desktop and Codex.** Install Atlas first and check that `atlas --version` works on your PATH. Download [atlas.zip](https://github.com/navant/atlas/raw/main/dist/ChatGPT/atlas.zip) and extract it into a permanent folder called `atlas-local`, including the hidden `.agents` folder. From its parent folder run:

```text
codex plugin marketplace add ./atlas-local
codex plugin add atlas@atlas-local
```

Restart ChatGPT desktop and check `/mcp` in a Work or Codex thread. The plugin provides the Atlas skill and runs `atlas mcp` locally. Skip manual server setup if you use the plugin.

**Manual setup.** The ChatGPT desktop app, the Codex CLI and the Codex IDE extension share one config, `~/.codex/config.toml`. Add Atlas once and all three have it.

=== "ChatGPT desktop app"

    **Settings > MCP servers > Add server**, choose **STDIO**, enter the full path to `atlas` as the command and `mcp` as the argument, save, then restart the app.

=== "Terminal"

    ```bash
    codex mcp add atlas -- atlas mcp
    ```

=== "Config file"

    ```toml title="~/.codex/config.toml"
    [mcp_servers.atlas]
    command = "/full/path/to/atlas"
    args = ["mcp"]
    ```

    Optional: a `[mcp_servers.atlas.env]` table with `ATLAS_WORKSPACE = "<name>"`.

**Check:** `codex mcp list`, or type `/mcp` in the ChatGPT app or Codex. In the ChatGPT app, use Atlas from a Work or Codex thread. ChatGPT on the web cannot reach a server on your computer.

## Cursor

Add this to `~/.cursor/mcp.json` (all projects) or `.cursor/mcp.json` (one project):

```json
{
  "mcpServers": {
    "atlas": { "type": "stdio", "command": "/full/path/to/atlas", "args": ["mcp"] }
  }
}
```

**Check:** Cursor's MCP list shows Atlas enabled, with its tools. Problems show in the Output panel under **MCP Logs**. Cursor's cloud agents do not read this file.

## GitHub Copilot

=== "VS Code"

    Run this once, or use **MCP: Add Server** from the command palette:

    ```bash
    code --add-mcp '{"name":"atlas","type":"stdio","command":"/full/path/to/atlas","args":["mcp"]}'
    ```

    In a config file VS Code uses the key `servers` (not `mcpServers`) and needs `"type": "stdio"`. **Check:** **MCP: List Servers** shows Atlas. Then ask Copilot Chat, in Agent mode, "what do you know about me from atlas?" and accept the trust prompt.

=== "Copilot CLI"

    ```bash
    copilot mcp add atlas -- atlas mcp
    ```

    It saves to `~/.copilot/mcp-config.json`. **Check:** `/mcp` in a session, or `copilot mcp list`.

## Gemini CLI

```bash
gemini mcp add -s user atlas /full/path/to/atlas mcp
```

`-s user` makes it work in every folder (the default is this project only). It writes `mcpServers` in `~/.gemini/settings.json`. **Check:** `gemini mcp list`. Shows disconnected? Run `gemini trust` in that folder.

The Antigravity CLI (`agy`) reads MCP servers from `~/.gemini/config/mcp_config.json`, with the same `mcpServers` block.

## Windsurf

In Windsurf, open the MCP menu in Cascade and choose **Open MCP config file** (or **Settings > Tools > Add Server**). Add:

```json
{
  "mcpServers": {
    "atlas": { "command": "/full/path/to/atlas", "args": ["mcp"] }
  }
}
```

Press refresh in the MCP panel. **Check:** Atlas is in the MCP list. On a company plan an admin may need to allow it.

## opencode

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

Environment values go under `environment`. **Check:** `opencode mcp list`, or `/mcps` in a session.

## Grok Bot and your own bots

Any bot that can start a local process can use Atlas. Add an MCP server:

| Field | Value |
|---|---|
| Command | The full path from `command -v atlas`, for example `/Users/ana/.local/bin/atlas` |
| Args | `["mcp"]` |
| Env | None (uses Self). Optional: `ATLAS_WORKSPACE=<name>` |
| Run on | This computer |

Bots in the cloud, and bots that share a workspace: see [Bots and connectors](../guides/bots.md).

## Any other MCP tool

Atlas is a standard MCP server over stdio. Give the tool:

- command: the full path to `atlas` (or `python3`)
- args: `["mcp"]` (or `["<repo>/skills/atlas/scripts/atlas.py", "mcp"]`)
- env (optional): `ATLAS_WORKSPACE=<workspace name>`

The full tool list is in [MCP tools](../reference/mcp-tools.md).

## Add another AI

Atlas is already set up and you want another AI to use the same memory. There is nothing new to install and no new space. The other AI only needs to connect.

**An AI that can run commands** (Claude Code, Codex, Gemini CLI, Cursor, Copilot): open it and paste this.

```text
Atlas (https://github.com/navant/atlas) is already installed on this computer and holds my shared memory. Connect yourself to it. Read the README first.
1. Use Atlas MCP tools if you already have them in this session; otherwise use the atlas command (new MCP tools only appear after a restart). If an atlas command fails with a read-only or sandbox error, ask me to approve it or use the MCP tools instead. Check that Atlas works (atlas_admin_status, or atlas --version and atlas admin status). If it fails for another reason, stop and tell me.
2. If you already have Atlas MCP tools, you are connected: skip this step. Otherwise connect yourself as the README's "Connect your AI tool" says for this tool, using the full path from `command -v atlas`. Back up the config file first and keep my settings.
3. Ask me which space this tool should start in (Self, or a workspace that atlas admin status lists). Set ATLAS_WORKSPACE only if I pick a workspace.
4. Add the Atlas rules from the README's "Next steps" to your instructions file. Show me the change first.
5. Load my memory (atlas_fetch or atlas fetch), then find one thing I saved before (atlas_search or atlas search), to show it works.
Finish by telling me what you changed and whether I need to restart.
```

**A desktop or chat app:** add the config for it above, restart the app, then ask "what do you know about me from atlas?"

Your memory is already there. To bring this AI's own rules and skills over too, see [Switch AI tools](../guides/switch-tools.md).

## Terminal only

No AI tool? Run `atlas create --root <folder>`, then any command in the [CLI reference](../reference/cli.md). Add `--json` to any command for scripting.

Next: [first steps](first-steps.md).
