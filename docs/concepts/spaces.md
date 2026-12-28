# Spaces and who sees what

Atlas keeps memory in spaces. Use any mix, and none needs another.

![Three levels. Self: who you are and rules for every AI, in self/. Workspace: decisions and facts for one client, project or bot, in workspaces/acme/. Team workspace: what the whole team should know, in a shared folder, written only when you say so.](../images/levels.svg)

## The four kinds

| Space | What it is for | Where it lives |
|---|---|---|
| :material-account: **Self** | You: your profile (`me.md`), your rules for every AI (`AGENTS.md`), your own memory | `self/` in your memory folder |
| :material-folder: **Workspace** | One client, project, area or bot | `workspaces/<name>/` |
| :material-code-braces: **Coding workspace** | Decisions, conventions and gotchas for one or more code repos | `workspaces/<name>/`, linked to your repo folders |
| :material-account-group: **Team workspace** | What the whole team should know | A folder on a shared drive, written only when you say so |

**Self.** What every AI should know about you: who you are, how you like answers, rules for every tool. When you create it, your AI drafts your profile from what your tools already know and saves it only after you say yes.

**Workspace.** Keeps one client or project apart from the rest. Your AI asks what it is for and whether a folder already holds notes for it, then drafts its rules and memory for you to confirm.

**Coding workspace.** For a code repo. Atlas holds the decisions and why, CodeGraph (if you use it) reads the code. Inside a linked repo it is the default space, so "remember we chose SQLite" lands there with no extra words. See [Coding workspaces](../guides/coding.md).

**Team.** A folder on a shared drive that every member's AI reads. Notes go there only when you say "tell the team", and a guard in the code blocks personal lines. See [Team workspaces](../guides/teams.md).

## Who sees what

Visibility goes downward only. Nothing from Self or a personal workspace is ever written into a team workspace.

![Each workspace sees your me.md from Self. A team workspace sees only AGENTS.md and the AI Toolkit from Self. When you say tell the team, a guard checks the line before it reaches the team workspace.](../images/visibility.svg)

| Space | Sees | Never sees |
|---|---|---|
| Self | Itself | Any workspace's files when loading Self |
| Personal or coding workspace | Itself, plus your `me.md` from Self | Self's `memory.md`, other workspaces |
| Team workspace | Itself, plus your `AGENTS.md` and `AI-Toolkit/` from Self | Your `me.md`, any `memory.md` outside the team |

- To stop a workspace's AI from seeing your `me.md`, set `"reads_self": []` on that workspace in `atlas.json`.
- Links never cross spaces. A workspace links only inside itself. Nightly dreaming removes links to another space and logs them.
- Search covers the spaces you can see from where you are.

## Which space am I in?

Every command works in one space. Atlas picks it in this order:

1. The space you name: `--ws acme`, or "atlas remember ... for acme".
2. `ATLAS_WORKSPACE`, if your tool sets it.
3. The coding workspace linked to the folder you are working in.
4. Self.

Say **"atlas status"** to see your spaces.

## Without Self

Memory set up straight into a workspace, coding workspace or team has no `self/` folder at all. Search, status, tidy-up and the index work across your spaces as usual. A save, read or profile step aimed at Self is refused with a clear message (`no_self`), so name the space, work inside a linked repo, or set `ATLAS_WORKSPACE` for that tool. Nothing is ever saved to a team unless you name it.

Add Self any time: say **"add Self"**, or run `atlas create self`.

## Create, pair and archive spaces

| To | Say | Or type |
|---|---|---|
| Make a workspace | "new workspace acme" | `atlas create acme` |
| Make a coding workspace | "new coding workspace web for this repo" | `atlas create web --coding --repo ~/code/web` |
| Make or join a team | "new team workspace acme-team in <shared folder>" | `atlas create acme-team --type team --path <dir>` |
| Link your workspace to its team | "pair acme with acme-team" | `atlas admin pair acme acme-team` |
| Put a finished project away | "archive the website project" | `atlas archive Projects/website --ws acme` |

Next: [everyday use](../guides/everyday-use.md).
