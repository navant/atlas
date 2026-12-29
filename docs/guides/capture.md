# Save what Claude and Codex write

The [session-start hook](coding.md) reads memory into Claude Code. The capture hook is its pair: after every file Claude Code or Codex writes or edits, it saves the result in Atlas, in the right space. The work is then searchable, versioned, and readable by your other AI tools and in Obsidian.

It is opt in and works in Claude Code and Codex on your own computer only. Cloud sessions cannot reach your memory folder.

## Turn it on

Ask your AI: "save everything Claude writes". It runs:

```bash
atlas admin capture --show
```

That writes nothing. It shows the command the hook runs and the settings file it goes in, and your AI adds it there only after you say yes. What gets added:

```json
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Write|Edit|MultiEdit|NotebookEdit",
        "hooks": [{ "type": "command", "command": "\"/full/path/to/atlas\" admin capture", "async": true, "timeout": 30 }]
      }
    ]
  }
}
```

| Capture | Goes in | Ask |
|---|---|---|
| Every session, each file routed by its folder | `~/.claude/settings.json` | "save everything Claude writes" |
| Only sessions opened in one folder | `<folder>/.claude/settings.local.json` | "capture what Claude writes in ~/clients/acme" |
| Everything from that entry into one space | either of the above, with `--ws <space>` | "capture everything into acme" |

**To turn it off**, delete that entry. `atlas admin capture --off` says which one. Captures already saved stay where they are.

Install the `atlas` command first ([Install](../getting-started/install.md)). Without it the hook points into the plugin's own folder, which can move when the plugin updates, and `--show` warns you.

## Codex

Ask Codex: "save everything Codex writes". It runs:

```bash
atlas admin capture --show --tool codex
```

The entry goes in `~/.codex/hooks.json` (or `<folder>/.codex/hooks.json` with `--folder`) and matches `apply_patch`, the tool Codex edits files with. **Then run `/hooks` in Codex and trust it.** Codex skips a hook you have not trusted. `atlas admin capture --off --tool codex` says what to remove.

Codex copies go to `Incoming/codex/` and other files to `Incoming/codex-writes.md`. Everything else on this page works the same. Two limits:

- A file written by a shell command, not by `apply_patch`, is not captured.
- A project's `.codex/hooks.json` loads only when Codex trusts that project.

## Where each file goes

The first match wins:

1. `--ws` on the hook command.
2. A workspace whose capture folders hold the file. The longest folder wins.
3. `ATLAS_WORKSPACE`.
4. A coding workspace whose code holds the file, then one that holds the session's folder.
5. A workspace whose capture folders hold the session's folder.
6. Self. With no Self the file is skipped (logged once).

A team workspace is never written to this way. A file that matches one goes to its paired personal workspace, else Self. Team writes stay deliberate.

Map a client folder to a workspace once:

```bash
atlas admin capture-folder ~/clients/acme --ws acme
atlas admin capture-folder --ws acme              # list
atlas admin capture-folder ~/clients/acme --ws acme --remove
```

## What gets saved

- **Markdown and text** (`.md`, `.txt`, up to 512 KB) are copied to `Incoming/claude/<date>-<name>.md`. Front matter holds `source` (a `file:///` link to the original), `captured`, `session` and `tool`, plus the original's own front matter. Editing the file again updates the same copy, and the old version goes to `Archive/versions/`. An edit that changes nothing saves nothing.
- **Anything else** (a deck, a spreadsheet, a notebook) gets one line in `Incoming/claude-writes.md`, once per file per session:

```markdown
- 2026-12-29 14:03 | Write | file:///C:/Users/ana/clients/acme/deck.pptx | session 3f9a1c2e
```

- **Too big, or holding a secret:** no copy. The line is marked `too big to copy` or `secret-blocked`. The secret itself is never written.

Every save goes through the same `create`, `add` and `update` as any other write, so the secret check, `[sensitive]` tags, old versions, history and the search index all apply.

## What is never captured

- Anything inside your memory folder (no loops).
- Temp and scratch folders, including Claude's scratchpad.
- `~/.claude` (Claude's own settings, plans and memory).
- `~/.codex` or `CODEX_HOME` (Codex's own folder), except the code worktrees inside it.
- Secret files: `.env*`, `*.pem`, `*.key`, `id_rsa*`, `*.pfx`, `credentials*.json`, `.npmrc`, `.pypirc`.
- Paths matching `capture.exclude` (by default `node_modules`, `.git`, `.venv`, `__pycache__`, `dist`, `build`).

## Is it safe?

The hook runs in the background, prints nothing, never stops or slows a session and makes no network calls. It writes only inside your memory folder. Errors go to `<root>/.atlas/capture-errors.log`. Set `ATLAS_CAPTURE_DEBUG=1` to have it report each capture to Claude.

## Settings

In `atlas.json`, all optional (see [Configuration](../reference/configuration.md)):

```json
"capture": {
  "copy_extensions": [".md", ".txt"],
  "log_extensions": "*",
  "max_copy_kb": 512,
  "exclude": ["**/node_modules/**", "**/.git/**", "**/.venv/**", "**/__pycache__/**", "**/dist/**", "**/build/**"]
}
```

`log_extensions` is `"*"` (log every other file) or a list such as `[".pptx", ".xlsx"]`.
