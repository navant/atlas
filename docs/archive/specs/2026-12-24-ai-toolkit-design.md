# AI Toolkit: one place for every AI tool's skills, rules, hooks and evals

Date: 2026-12-24. Status: ready for approval.

## Why

Each AI tool keeps its own setup: Claude Code has skills and hooks, Codex has `AGENTS.md`, Cursor has `.cursor/rules`, and so on. Something you build in one tool stays there. The user wants one shared place that every AI tool can write to and read from, so a skill made in Claude can be picked up by Codex, Gemini, Grok or any MCP tool, always with the user's confirmation.

The AI tools are the main users. Both directions run as Atlas MCP tools that an AI calls during a conversation. Terminal commands are a fallback.

## Goals

- One folder per level, `AI-Toolkit/`, with one subfolder per kind: `skills/`, `rules/`, `hooks/`, `evals/`, `other/`.
- Five actions, each a CLI command and an MCP tool:
  - **discover**: find what the current AI tool has locally that could go into the toolkit.
  - **register**: copy one item into the toolkit.
  - **list**: show what is in the toolkit.
  - **migrate**: turn an item made in one tool's convention into another tool's convention, and keep both.
  - **install**: hand one item to the AI tool, with a hint on where that tool keeps that kind, so it can write it into its own setup.
- The user confirms every register and every install. The confirmation is the AI's job (it asks in chat), and the skill text says so.

## Non-goals

- Atlas never writes into another tool's folders (`~/.claude`, `~/.codex`, `.cursor`, ...). Installing is done by the AI tool, after the user says yes.
- No format conversion code. `migrate` hands the AI the source and both conventions; the AI converts, for example, a Claude hook into the Codex equivalent.
- No automatic sync. Nothing is registered or installed without being asked.
- Atlas never runs a hook or an eval.

## Anti-goals (a failure even if it works)

- A hook installed without the user seeing the exact command it runs.
- A secret (key, token, password) copied into the toolkit.
- Per-tool code in Atlas that breaks whenever a tool changes its layout.

## Approaches considered

- **A. Atlas copies both ways**, with code that knows every tool's folders. Predictable, but needs code per tool, breaks on tool changes, and cannot convert hooks between tools.
- **B. Atlas stores, the AI installs.** No per-tool code, works with any MCP tool. Quality of an install depends on the AI.
- **C. B plus a hints table** (chosen by the user). Atlas ships a data file that says where each known tool keeps skills, rules, hooks and evals. `discover` reads it to find candidates, `install` returns the matching hint. The table is data, so updating it needs no code change.

## Decided with the user

- Folder name `AI-Toolkit/` (no space, so paths work in commands).
- Command group `atlas ai`, with `discover`, `register`, `list`, `migrate`, `install`. MCP tools `atlas_ai_discover`, `atlas_ai_register`, `atlas_ai_list`, `atlas_ai_migrate`, `atlas_ai_install`. These come for free: MCP tools are generated from the argparse parser in `cli.py`.
- `Skills/` is replaced by `AI-Toolkit/skills/`.
- Approach C.
- Each tool has its own convention (a Claude skill, a Codex skill and a Gemini extension differ in file names, front matter and where they live). Every item records the convention it was made in, and keeps one subfolder per convention.
- `migrate` takes a target, and optionally a source: `--to codex`, or `--from claude-code --to codex`.

## Design

### Layout

Each item keeps one subfolder per convention. The first is the one it was registered in. `migrate` adds more.

```
<level>/AI-Toolkit/                  <level> is self/ or any workspace, like Skills/ today
├── skills/pdf-report/
│   ├── toolkit.json
│   ├── claude-code/                 as registered: SKILL.md, scripts/build.py
│   └── codex/                       added by: atlas ai migrate pdf-report --to codex
├── rules/<name>/<convention>/       rule file(s)
├── hooks/<name>/<convention>/       hook.md (event, matcher, command, what it does), any script it runs
├── evals/<name>/<convention>/       the eval files as found
└── other/<name>/<convention>/
```

`toolkit.json` per item:

```json
{
  "name": "pdf-report",
  "kind": "skills",
  "description": "Build a branded PDF report",
  "origin": "claude-code",
  "conventions": {
    "claude-code": {"source_path": "~/.claude/skills/pdf-report", "registered": "2026-12-24",
                    "sha256": "<hash of this subfolder>", "files": ["SKILL.md", "scripts/build.py"]},
    "codex":       {"migrated_from": "claude-code", "migrated": "2026-12-26",
                    "sha256": "<hash>", "files": ["SKILL.md", "scripts/build.py"]}
  }
}
```

Hooks also carry `"event"`, `"matcher"` and `"command"` per convention, and the same in readable form in `hook.md`. Convention ids are the tool ids from the conventions table (`claude-code`, `codex`, `gemini-cli`, `grok`, `cursor`, ...).

### Commands

| Command | Does | Writes |
|---|---|---|
| `atlas ai discover [--tool <name>] [--from <folder>]` | Reads the hints table, looks in the home folder (and `--from`, a project folder) for each known tool's items. Returns candidates with kind, name, tool, path, and status: `new`, `registered`, or `changed` (hash differs from the toolkit copy). | Nothing |
| `atlas ai register <path or id> --kind <kind> [--name] [--tool] [--convention <tool>] [--description] [--with <file>] [--ws] [--update] [--share]` | Copies a file or folder into `AI-Toolkit/<kind>/<name>/<convention>/` and writes or updates `toolkit.json`. The convention is `--convention`, else the tool it was discovered in. Runs the secret check on every file. Refuses if the name exists, unless `--update`, which first moves the old copy to `Archive/` (as `atlas update` does). | `AI-Toolkit/` only |
| `atlas ai list [--kind <kind>] [--ws]` | Lists items at Self and the workspace, the workspace winning on a name clash (as skills do today). | Nothing |
| `atlas ai migrate [<name>] --to <tool> [--from <tool>] [--kind] [--ws]` | Returns what the AI needs to convert: the source subfolder's files (`--from`, else the item's `origin`), and the conventions of both tools for that kind. With no name: every item that has no `--to` subfolder yet. The AI converts, shows the user the result, and on a yes saves it with `atlas ai register <name> --convention <tool>`. | Nothing |
| `atlas ai install <name> [--kind] [--tool <tool>] [--ws]` | Returns the item's files for `--tool`'s convention, its `toolkit.json`, and where that tool keeps this kind. If that convention is missing, says so and points to `migrate`. | Nothing |

For a hook, `discover` reads each hook entry from a tool's settings file (for example the `hooks` block of `~/.claude/settings.json`) and offers each entry as one item. A script the command runs is copied only if it is a file under the home folder that the user registers along with it.

### Pointing at one item (my call)

- `discover` gives each candidate an `id`, for example `claude-code:skills:pdf-report` or `claude-code:hooks:PreToolUse:0` (event and position in the settings file).
- `register` takes either a path or a discover `id` as its first argument. For a hook id, Atlas reads that entry from the tool's settings file and writes `hook.md` and the hook fields in `toolkit.json` itself.
- `--with <file>` (repeatable) adds files that belong to the item, such as the script a hook runs.
- A rules file (for example `CLAUDE.md`) is registered whole by default. To register one rule from a shared file, the AI passes the rule's text on standard input with `--name`, as `atlas add` does today.

### Conventions table

A JSON data file shipped with the package (`atlas_cli/templates/toolkit_conventions.json`), one entry per tool. For each kind it says where the tool keeps it (`discover` reads this) and what the convention is: file names, front matter fields, hook events (`migrate` and `install` return this to the AI). Updating it needs no code change.

```json
{"id": "claude-code", "tool": "Claude Code",
 "skills": {"paths": ["~/.claude/skills/*/SKILL.md", ".claude/skills/*/SKILL.md"],
            "convention": "One folder per skill. SKILL.md with front matter name and description, then instructions. Extra files sit beside it."},
 "rules":  {"paths": ["~/.claude/CLAUDE.md", ".claude/rules/*.md"],
            "convention": "Plain Markdown. CLAUDE.md can import other files with @path."},
 "hooks":  {"file": "~/.claude/settings.json", "key": "hooks",
            "convention": "settings.json hooks.<Event>: [{matcher, hooks: [{type: command, command}]}]. Events: PreToolUse, PostToolUse, UserPromptSubmit, Stop, SessionStart ..."},
 "evals":  {"paths": [], "convention": ""}}
```

First set of tools: Claude Code, Codex, Gemini CLI, Grok, Cursor, Windsurf, GitHub Copilot, opencode. Paths not found on disk are skipped.

### Session start

`atlas fetch` keeps listing skills (now from `AI-Toolkit/skills/`), and adds one line with the count of rules, hooks and evals, pointing to `atlas ai list`. The `skills` key in `--json` output stays for compatibility.

### Visibility

The same rule as `Skills/` today: a workspace and a team workspace see Self's `AI-Toolkit/`. Registering into a team workspace happens only when the user asks for the team, as with memory lines.

### Migration from `Skills/` (my call)

- Reading: `fetch` and `list` read both `Skills/` and `AI-Toolkit/skills/`, so nothing disappears before or without migration.
- Moving: a one-time command, `atlas admin move-skills`, not part of dream. It shows the planned moves by default and moves only with `--apply`. `atlas admin status` reports levels that still have `Skills/`, so the AI can offer it.
- It moves `<level>/Skills/<name>/` to `<level>/AI-Toolkit/skills/<name>/generic/` (a tool-neutral convention, since an old skill records no tool), writes a `toolkit.json` for each, and replaces `"Skills"` with `"AI-Toolkit"` in `atlas.json` `folders`.
- Team workspaces are moved only when named with `--ws`, because others share them.
- A name that already exists in `AI-Toolkit/skills/` is skipped and reported, never overwritten.
- Undo: `atlas admin move-skills --undo` moves the folders back and restores `folders`, from a record the move writes to `.atlas/`. `atlas admin undo` stays as it is.

### Dream, scan and search (my call)

- Dream does not touch `AI-Toolkit/`: no front matter, links, tags, overflow or sensitive tagging. These files are copies of another tool's setup and must stay byte-for-byte, so the change check stays true.
- The search index still reads `AI-Toolkit/` Markdown, so `atlas search` finds skills and rules.
- `atlas admin scan` still reports secrets found there, without changing files.

### Safety

- Secret check on every file before register writes anything. One hit blocks the whole item, and the result names the file and line.
  - Markdown and text files: the full check, as for memory lines.
  - Scripts and data files (any other extension): only known key formats (for example AWS, GitHub, OpenAI and Anthropic keys, private key blocks). The random-string and keyword checks are skipped there, because hashes, IDs and names like `api_key` are normal in code. Chosen by the user: fewer false blocks, at the cost that an unusual secret in a script may get through.
  - Binary files are refused.
- Registering into a team workspace goes through the same team guard as memory lines, including `--share` to override it (my call).
- Size caps per item: 1 MB and 50 files. Symlinks are not followed. Names are kebab-case and validated.
- `install` output for a hook starts with the exact command, and the skill text tells the AI to show it and get a yes before writing.
- The Atlas skill (`SKILL.md`) gets a short section: when the user says "register my skills" or "install X from my toolkit", call discover or list, show each item, confirm one by one, then register or write locally.

## Left to the builder

- Exact paths and convention text per tool, checked against each tool's current docs.
- How `discover` names a hook item when the tool gives it no name (for example `<event>-<first word of command>`).
- Output wording and the `--json` shapes, following the existing commands.
- Test layout, following `tests/`.
- Docs: README (a short "AI Toolkit" section), GUIDE, `references/commands.md`, `CONTEXT-ARCHITECTURE.md` where `Skills\` appears, and a rebuilt `dist/atlas.plugin`.
