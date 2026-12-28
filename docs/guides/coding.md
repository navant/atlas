# Coding workspaces and the hook

A coding workspace keeps what the code cannot tell you: decisions and why, conventions, gotchas and owners. The code itself stays in your repo.

## Create one

```bash
atlas create web --coding --repo ~/code/web          # a new coding workspace
atlas admin repo ~/code/web --ws web                 # link more code to an existing workspace
atlas admin repo --ws web                            # list linked folders
atlas admin repo ~/code/old --ws web --remove        # unlink
```

Through your AI: "set up atlas for this repo", or "link this repo to web".

## How it behaves

- **It is the default inside linked code.** Work in `~/code/web` and "remember we chose SQLite" lands in `web` with no `--ws`.
- **Lines are tagged with the repo.** Each new memory line gets the repo's tag, so one workspace can cover several repos.
- **Its rules tell every AI how to split the work.** The workspace's `AGENTS.md` says: use [CodeGraph](https://github.com/colbymchenry/codegraph) first for code questions when the repo has a `.codegraph/` folder, keep only decisions in Atlas, never store code, and never run `codegraph init` (indexing a repo is your call).
- **`atlas fetch` lists each linked repo** and whether CodeGraph has indexed it.

## Load a space at session start

A hook is a command Claude Code runs on its own at a set moment. The Atlas hook runs when a session starts or resumes, and after `/clear` or a compact. It hands Claude one space's rules and memory (Self, a workspace, a coding workspace or a team), so the session starts already knowing them.

!!! success "Is it safe?"
    It only reads your memory folder. It sends nothing over the network, writes nothing, prints nothing when no space applies, and never stops a session. Atlas never adds it by itself: you choose the space and the place, and your AI adds it only after you say yes.

**What it costs.** Every session starts with that space's text: its rules, its `memory.md` (at most 150 lines) and your profile, plus a short Atlas guide. Pick the space you use most, not all of them.

### Where it goes

| Load | Goes in | Ask |
|---|---|---|
| A space in every session | `~/.claude/settings.json` | "add the Atlas hook for me" (Self) or "for acme" |
| A space only in one folder | `<folder>/.claude/settings.local.json` | "add the Atlas hook for acme in ~/clients/acme" |
| A coding workspace in its repos | Each linked repo's `.claude/settings.local.json` | "add the Atlas hook for web" |

### What gets added

See it yourself first. This writes nothing:

```bash
atlas admin hook --show --ws web
atlas admin hook --show --ws acme --folder ~/clients/acme
```

Your AI shows you the entry before adding it:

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

**To turn it off**, delete that entry, or say "remove the Atlas hook".

!!! warning "Plugin only?"
    Install the `atlas` command first ([Install](../getting-started/install.md)). Without it the hook points into the plugin's own folder, which can move when the plugin updates, and `--show` warns you.

**Its pair:** the [capture hook](capture.md) saves what Claude writes back into Atlas.

**Other tools** have no Atlas hook yet. The rules in their instructions file (`atlas fetch` at session start) do the same job, as long as the AI follows them. See [First steps](../getting-started/first-steps.md#the-rules).
