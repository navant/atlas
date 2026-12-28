# First steps

Pick a folder, create your first space, then teach your tools to use it.

## 1. Create your first space

Pick where your memory lives: any folder on your computer, or in OneDrive, Google Drive, Dropbox or iCloud so it follows you to every computer. Then pick what to start with. Start with one and add others any time. You don't need Self for a workspace, a coding workspace or a team.

| Start with | Holds | Say to your AI | Or in a terminal |
|---|---|---|---|
| :material-account: **Self** | You: profile, preferences, your own rules | "set up atlas for me" | `atlas create --root <folder>` |
| :material-folder: **Workspace** | One client, project or area | "set up atlas for my acme work" | `atlas create acme --root <folder>` |
| :material-code-braces: **Coding workspace** | Decisions and conventions for a repo | "set up atlas for this repo" | `atlas create web --root <folder> --coding --repo <repo>` |
| :material-account-group: **Team** | Shared memory in a shared folder | "set up atlas for the acme team" | `atlas create acme-team --root <folder> --type team --path <shared folder>` |

Just say **"set up atlas"** and your AI asks both questions in one message. Add more later: "new workspace beta", "add Self", or the same commands without `--root`. What each space is for: [Spaces](../concepts/spaces.md).

!!! tip "Already have Atlas memory?"
    On another computer, or in a synced folder? Give Atlas that folder. It uses your memory as it is: nothing is overwritten and nothing is asked again. Only this computer's search index is built.

**Check:** say **"atlas status"** (or run `atlas admin status`). It names your memory folder and lists your spaces.

**Try it:** in one tool say **"atlas remember we chose option B"**. Open a different tool, or a new chat, and ask **"what did we decide?"** It answers with what you just saved.

## 2. Fill your space

Right after setup your AI runs `atlas admin init`. It reads what Claude Code, Codex, Gemini CLI, opencode and Windsurf already know about you (secrets removed, nothing written), drafts your profile (`me.md`) and rules (`AGENTS.md`), shows them, and saves them only after you say yes. If no tool has anything, it asks a few short questions instead.

A new workspace works the same way. Your AI asks what it is for and whether a folder already holds notes for it (`atlas admin init --ws acme --from <folder>`), then drafts that workspace's `AGENTS.md` and `memory.md` for you to confirm.

Say: "fill in my profile", or "fill web from this repo".

## 3. Next steps

These make Atlas work well. Your AI offers the important ones after setup. You can also just say the words.

| | Step | Why it matters | Say |
|---|---|---|---|
| 1 | :material-ruler: **Teach every tool the rules** | Without them, a tool may never load or save memory | "add the Atlas rules to my tools" |
| 2 | :material-download: **Capture what your AI already knows** | Brings over this tool's memory of you, duplicates skipped | "atlas import my memory" |
| 3 | :material-toolbox: **Register your skills and tools** | Skills, rules, commands and MCP servers saved once, ready for any tool | "atlas register my skills" |
| 4 | :material-weather-night: **Schedule dreaming** | A nightly tidy-up keeps memory small, and can be undone | "set up routines" |
| 5 | :material-hook: **Load at session start** (Claude Code) | Your space is loaded every time, not only when the AI remembers | "add the Atlas hook for web" |

### The rules

Your AI shows these four lines and adds them to each tool's global instructions file (`~/.claude/CLAUDE.md`, `~/.codex/AGENTS.md`, `~/.gemini/GEMINI.md`, Cursor rules) only after you say yes, next to what is already there:

```text
- At the start of each session, run `atlas fetch` and follow the rules it returns.
- Search Atlas before answering about my past work, clients or decisions.
- When I decide something or say "remember", save it with `atlas add`, with a [[link]], source and date.
- Never save passwords or keys.
```

### Capture and register

**"atlas import my memory"**: your AI lists what this tool remembers about you, drops what Atlas already knows, asks about anything stale, and saves each line after a yes. Personal lines go to Self only.

**"atlas register my skills"**: your AI finds the skills, rules, slash commands, hooks and MCP servers in your tools and saves the ones you pick into your AI Toolkit. Keys and tokens are never copied. See [Switch AI tools](../guides/switch-tools.md).

### Routines and the hook

- Routines (index, dreaming, secret scan): see [Upkeep and dreaming](../guides/upkeep.md#schedule-routines).
- The session-start hook for Claude Code: see [Coding workspaces and the hook](../guides/coding.md#load-a-space-at-session-start).

## Say "atlas help"

Any time, say **"atlas help"** for the menu of things Atlas can do. Start a request with "atlas" when you want to be sure your AI uses it. After each action your AI suggests one sensible next step.

Next: [how Atlas works](../concepts/how-it-works.md), or straight to [everyday use](../guides/everyday-use.md).
