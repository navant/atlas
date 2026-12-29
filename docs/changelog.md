# Release notes

Atlas is published to PyPI as [`atlas-context`](https://pypi.org/p/atlas-context). The Claude Code plugin `atlas@atlas` carries the same version. To update, see [Install](getting-started/install.md#update-and-remove).

## 0.6.0

- **Git history** (opt in). If git is installed, `atlas admin git --apply` records each change to memory as a commit, kept on this computer outside your memory folder. `atlas admin git --log [file] [--diff]` shows what changed. New MCP tool `atlas_admin_git`. Never pushed, and not a backup. See [See what changed](guides/history.md).
- New docs page: [How search works](concepts/search.md).

## 0.5.0

- **Capture for Codex** (opt in). `atlas admin capture --show --tool codex` gives a `PostToolUse` entry for `~/.codex/hooks.json`; trust it with `/hooks` in Codex. Files Codex edits with `apply_patch` are copied to `Incoming/codex/`, others get a line in `Incoming/codex-writes.md`. See [Save what Claude and Codex write](guides/capture.md#codex).

## 0.4.0

- **Save what Claude writes** (opt in). A Claude Code `PostToolUse` hook, run in the background, saves each file Claude writes or edits into the right space: Markdown and text are copied to `Incoming/claude/` (later edits update the copy, old version kept), other files get a line in `Incoming/claude-writes.md`. `atlas admin capture --show` gives the entry, `--off` says what to remove, and `atlas admin capture-folder` maps a client folder to a workspace. New MCP tools `atlas_admin_capture` and `atlas_admin_capture_folder`, and `capture` and `capture_folders` settings in `atlas.json`. See [Save what Claude writes](guides/capture.md).
- **Fix:** `atlas admin move-skills --apply` now removes an emptied `Skills/` folder that Windows marks read-only, and reports a folder it still cannot remove instead of saying it was renamed. `status` names a team workspace with `--ws` when it still has `Skills/`.

## 0.3.1

- Added a local ChatGPT desktop and Codex plugin in `dist/ChatGPT/atlas.zip`. The Claude archive moved to `dist/Claude/atlas.plugin`.

- **Documentation site** at https://navant.github.io/atlas/: install, connect, guides, and a full reference for every command, MCP tool, setting, file format and error code.
- Stale details fixed in the README, the skill's command reference, the design spec and the diagrams (23 MCP tools, six templates, `Topics/`, all dreaming steps).
- No change to how Atlas behaves.

## 0.3.0 (2026-12-27)

- **Memory lines.** One line format for every memory, with type, tags, links, source and date. Same memories in other words are combined and counted (`frequency N, since <date>`). Close ones come back as `similar`, and `atlas update --settle` resolves them as same, replaced, rejected or both. `atlas admin undo --line` brings a settled line back.
- **People, events and topics.** New `person`, `event` and `topic` templates. A bare name goes to `People/`, `Events/` or `Topics/` (set under `places`).
- **Confirm before saving.** `atlas add --preview` writes nothing and returns suggested links (`link_hints`), tags and similar lines, so your AI asks before saving.
- **Dreaming review** suggests pages to make or refresh.

## 0.2.x (2026-12-26)

- **PyPI release.** `uv tool install atlas-context`. The installer now installs the latest PyPI release, with `--main` for unreleased changes.
- **Coding workspaces** (`--coding`, `atlas admin repo`) and the opt-in **session-start hook** for Claude Code (`atlas admin hook`).
- **AI Toolkit**: `atlas ai discover`, `register`, `list`, `migrate`, `install`. Port skills, rules, commands, hooks, MCP servers and evals between AI tools. `atlas admin move-skills` moves old `Skills/` folders.
- **Onboarding menu**, routines offer and next-step hints after each action.
- **Dreaming** changes only Atlas's own memory files by default (`dream_scope: all` to widen it), removes empty folders it made, and no longer guesses links from plain words.
- Fixes: plugin upload accepts the skill, release tests skip generated files.

## 0.1.0

First version: Markdown memory at three levels (Self, workspace, team), local SQLite search index, secret check on every write, team guard, dreaming and undo, connector ledger, `atlas admin init`, Claude Code plugin and MCP server.
