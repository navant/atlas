# Coding workspaces and the session-start hook

A coding workspace holds what code cannot tell you: decisions and why, conventions, gotchas, owners. The code itself is read through CodeGraph or grep, never copied into memory. The session-start hook is an opt-in way to load a level automatically in Claude Code.

## Making a coding workspace

- `atlas create acme-api --coding [--repo ~/code/acme-api]...` (`--repo` implies `--coding`) (`memory.create` 590-625, `cli.py` 145-148).
- Or link code to an existing workspace: `atlas admin repo ~/code/acme-api --ws acme-api` (`memory.link_repo` 1101-1145).

Settings in the workspace's `atlas.json` entry: `"kind": "coding"`, `"repos": ["/abs/path", ...]`. Repo paths are absolute, must exist (`check_repos` 543-555), and are kept in `atlas.json` only, never in a shared team `workspace.json`, because they belong to one computer (218-220).

A new coding workspace gets `templates/coding_AGENTS.md` as its `AGENTS.md`. When `admin repo` turns an existing workspace into a coding one, the coding rules are appended to its `AGENTS.md` under `## Coding` through `memory.add` (2259-2295).

`admin repo` with no folder lists linked code; `--remove` unlinks one (the workspace stays coding, and the message reminds the user to remove any hook entry in that repo).

## Behaviour in code

| Behaviour | Code |
|---|---|
| Default level: inside a linked repo, that workspace is the default after `--ws` and `ATLAS_WORKSPACE` (deepest repo wins) | `config.resolve_target` 215-231, `coding_workspace_for` 182-198 |
| Repo tag: every new memory line gets `#<repo-folder-name>` (repo holding cwd, else the only repo, else the workspace name) | `memory.repo_tag` 1834-1851 |
| Session start adds a "Coding workspace" section: each repo, whether it exists here and has `.codegraph/`, and whether the `codegraph` CLI is installed | `memory.coding_info` 1040-1061 |
| CodeGraph is never run; `codegraph init` is suggested as the user's call | `link_repo` 1101-1145 |

## The SessionStart hook

Atlas never installs a hook. The flow is "show, ask, merge".

```mermaid
sequenceDiagram
    participant AI
    participant A as atlas admin hook --show
    participant U as User
    AI->>A: hook --show --ws acme-api
    A-->>AI: entry, where (paths), scope, stable
    AI->>U: show the entry and target file
    U-->>AI: yes
    AI->>AI: merge into that settings file, keep other hooks
```

`memory.hook_setup(ws, folder)` (1080-1098) returns, without writing:

- `hook`: `{"hooks": {"SessionStart": [{"matcher": "startup|resume|clear|compact", "hooks": [{"type": "command", "command": "<atlas> admin hook --ws <name>", "timeout": 15}]}]}}` (`hook_entry` 1074-1077).
- `where` and `scope`: with `--folder`, that folder's `.claude/settings.local.json`; for a coding workspace with repos, each repo's `.claude/settings.local.json`; otherwise `~/.claude/settings.json` (every session).
- `stable`: whether `atlas` is on PATH. If not, the command would point at this copy's Python and `atlas.py` (`_atlas_command` 1064-1071), which for the plugin lives in a cache folder that can change on update. A `warning` says to install the `atlas` command first.

The hook command itself is `atlas admin hook --ws <name>` without `--show` (`cli._hook` 103-118): it reads the Claude Code event JSON from stdin, takes `cwd`, calls `memory.hook_context` (1148-1159), and prints `{"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": <load(ws).message>}}`. With no `--ws`, it uses the coding workspace linked to `cwd`, and prints nothing elsewhere. Any exception returns an empty string: a hook must never break a session.

`atlas admin status` reports which settings files already contain `admin hook` (`_hook_files` 643-653) and suggests the hook once when none do.

Tests: mainly `tests/test_memory.py` and `tests/test_cli.py`; default-level resolution in `tests/test_config.py`.

Related: [memory-files-and-levels.md](memory-files-and-levels.md#what-fetch-returns-at-session-start), [../03-integration.md](../03-integration.md).
