# Install

Install the `atlas` command, or let your coding agent do the whole setup for you.

| You | Do this |
|---|---|
| Use a coding agent (Claude Code, Codex, Gemini CLI, Cursor, Copilot) and are new to Atlas | [Let your AI set it up](#let-your-ai-set-it-up). Paste one prompt. |
| Use a desktop or chat app (Claude Desktop, Cowork, ChatGPT desktop), or want to do it by hand | [Install it yourself](#install-it-yourself), then [connect your tool](connect.md). About five minutes. |
| Already have Atlas in one AI and want it in another | Nothing to install. See [Add another AI](connect.md#add-another-ai). |

!!! tip "Claude Code users"
    The Claude Code plugin brings the Atlas code with it. You can skip this page and go straight to [Connect: Claude Code](connect.md#claude-code). Install the command too if you want the [session-start hook](../guides/coding.md#load-a-space-at-session-start) or terminal use.

## Let your AI set it up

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

It installs Atlas, connects the tools you pick, and asks you for the folder and which space to start with. Each change is shown to you first.

## Install it yourself

Atlas is on PyPI as [`atlas-context`](https://pypi.org/p/atlas-context). The command is `atlas`. It needs Python 3.10 or newer (uv brings its own).

=== "uv (recommended)"

    ```bash
    uv tool install atlas-context
    ```

=== "pipx"

    ```bash
    pipx install atlas-context
    ```

=== "pip"

    ```bash
    python3 -m pip install --user atlas-context
    ```

**Check:** open a new terminal and run `atlas --version`. It prints a version number.

### No uv, no Python, or not sure?

This installs [uv](https://docs.astral.sh/uv/) (a small installer that brings its own Python), then Atlas:

=== "macOS or Linux"

    ```bash
    curl -LsSf https://astral.sh/uv/install.sh | sh && ~/.local/bin/uv tool install atlas-context && ~/.local/bin/uv tool update-shell
    ```

=== "Windows (PowerShell)"

    ```powershell
    powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"; uv tool install atlas-context; uv tool update-shell
    ```

### Python but no uv or pipx

The Atlas installer (`install.py`, standard library only) makes its own virtual environment and links `atlas` into `~/.local/bin`:

=== "macOS or Linux"

    ```bash
    curl -LsSf https://raw.githubusercontent.com/navant/atlas/main/install.py | python3 -
    ```

=== "Windows (PowerShell)"

    ```powershell
    (Invoke-WebRequest -Uri https://raw.githubusercontent.com/navant/atlas/main/install.py -UseBasicParsing).Content | py -
    ```

Prefer to read it first? Download [`install.py`](https://raw.githubusercontent.com/navant/atlas/main/install.py), look it over, then run `python3 install.py`.

### Other ways

| You want | Run |
|---|---|
| Unreleased changes from `main` | `pipx install https://github.com/navant/atlas/archive/refs/heads/main.zip`, or the installer with `--main` |
| No install at all, from a clone of the repo | `python3 skills/atlas/scripts/atlas.py <command>` (`python` or `py` on Windows) |

!!! warning "macOS"
    The built-in `python3` on macOS is 3.9, and on a Mac without developer tools it asks to install them. Cancel, and use the uv line, or get Python from python.org (or `brew install python`).

## Update and remove

| | uv | pipx | Installer |
|---|---|---|---|
| Update | `uv tool upgrade atlas-context` | `pipx upgrade atlas-context` | Run it again |
| Remove | `uv tool uninstall atlas-context` | `pipx uninstall atlas-context` | Run it with `--uninstall` |

To install one exact version: `uv tool install --reinstall --refresh "atlas-context==0.3.0"`. Your memory folder is never touched by an update or a removal.

## Troubleshooting the install

| Problem | Fix |
|---|---|
| `command not found: atlas` | Run `uv tool update-shell` (or `pipx ensurepath`) and open a new terminal. For now: `export PATH="$HOME/.local/bin:$PATH"`. |
| A desktop app or scheduler cannot find `atlas` | They often start with a short `PATH`. Give them the full path from `command -v atlas` (macOS, Linux) or `where atlas` (Windows). |
| `python3` not found on Windows | Install Python from python.org or the Microsoft Store, or use the uv line above. |

Next: [connect your AI tool](connect.md).
