---
title: Atlas
hide:
  - navigation
  - toc
---

<div align="center" markdown>

# Atlas

**One memory for all your AI tools. Plain Markdown in a folder you own.**

Tell one AI tool something, and every other tool knows it. Switching tools? Take your memory, skills, rules, commands and MCP servers with you.

[Get started](getting-started/install.md){ .md-button .md-button--primary }
[Connect your AI tool](getting-started/connect.md){ .md-button }
[View on GitHub](https://github.com/navant/atlas){ .md-button }

</div>

![Four layers. 1: your AI tools. 2: what they use, connectors, skills and other MCP tools. 3: Atlas, the context layer: the Atlas skill, then the atlas CLI and MCP server, then three memories: you, your work and interests, your team. 4: storage, a folder on your disk or synced drive, and a separate shared folder for the team.](images/layers.svg)

Your AI tools do the work, with their own connectors and skills. Atlas is the layer under all of them that keeps the context. The **Atlas skill** tells your AI when to remember, search, save and port. The **atlas CLI and MCP server** do the work, the same way for every tool.

## Why Atlas

<div class="grid cards" markdown>

-   :material-brain: **One memory, every tool**

    ---

    Claude, Codex, Gemini, Cursor, Copilot, Grok, your own bots and any MCP tool read and write the same files.

-   :material-truck-fast: **Switch tools freely**

    ---

    Move your memory, skills, rules, slash commands and MCP servers from one AI tool to another. Nothing is locked in.

-   :material-file-document-outline: **Your files, your folder**

    ---

    Plain Markdown in any folder: your computer, OneDrive, Google Drive, Dropbox or iCloud. No server, no account.

-   :material-history: **Nothing old is lost**

    ---

    An update keeps the old version, a delete goes to the archive, and a cleanup can be undone.

-   :material-shield-lock: **Safe by default**

    ---

    A key, token or password is never saved, for every tool, because the check is in the code. Team memory gets only what you share.

-   :material-feather: **Small and local**

    ---

    One Python package with no dependencies. A local SQLite index makes search fast. Works on Windows, macOS and Linux.

</div>

## See it work

```text
Monday, in Claude Code
  you    atlas remember we chose option B for Acme pricing
  atlas  saved to workspaces/acme/memory.md

Wednesday, in Codex
  you    what did we decide on Acme pricing?
  atlas  [decision] Chose option B for pricing. [[Acme]] (2026-12-21)
```

## Start in three steps

| Step | What you do | Time |
|---|---|---|
| 1. [Install](getting-started/install.md) | `uv tool install atlas-context`, or paste one prompt into your coding agent | 1 minute |
| 2. [Connect](getting-started/connect.md) | Add Atlas to Claude Code, Claude Desktop, Codex, Cursor, Copilot, Gemini CLI and others | 2 minutes |
| 3. [First steps](getting-started/first-steps.md) | Pick a folder, create your first space, teach your tools the rules | 2 minutes |

## Learn more

- [How Atlas works](concepts/how-it-works.md): files, index, and a day with Atlas.
- [Spaces](concepts/spaces.md): Self, workspaces, coding workspaces and teams.
- [Everyday use](guides/everyday-use.md): what to say to your AI, and the seven terminal commands.
- [CLI reference](reference/cli.md) and [MCP tools](reference/mcp-tools.md).
