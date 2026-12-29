# AI Toolkit

The AI Toolkit keeps a user's skills, rules, commands, hooks, MCP servers and evals in their memory, so they can move between AI tools. Atlas copies items in and hands them back out; converting an item for another tool, and writing it into that tool's folders, is the AI's job after the user says yes. Code: `skills/atlas/scripts/atlas_cli/toolkit.py`. CLI group: `atlas ai`.

## Layout

```
<level>/AI-Toolkit/
  skills/pdf-report/
    toolkit.json          name, kind, description, origin, conventions{...}
    claude-code/SKILL.md  one subfolder per tool convention
    codex/SKILL.md
  rules/ commands/ hooks/ mcp/ evals/ other/
```

- Kinds: `skills`, `rules`, `commands`, `hooks`, `mcp`, `evals`, `other` (`KINDS`, line 21). Main file per kind: `SKILL.md`, `rule.md`, `command.md`, `hook.md`, `server.json`, `eval.md`, `item.md` (22-23).
- Item names: lowercase, digits, hyphens, at most 64 characters (`_NAME` 26, `check_name` 65-69).
- `toolkit.json` `conventions.<tool>` holds `registered`, `sha256` (tree hash of the stored copy), `source_sha256`, `files`, `source_path`, and for hooks `event`, `matcher`, `command` (589-599).
- A level is the target (`--ws`) plus Self. A workspace copy wins over a Self copy with the same name (`_levels` 207-215, `list_items` 230-244).

Tool conventions (where each tool keeps each kind, and the convention text for the AI) are data, not code: `templates/toolkit_conventions.json`, ids `claude-code`, `codex`, `gemini-cli`, `grok`, `cursor`, `windsurf`, `copilot`, `opencode`, `generic`.

## Commands

| Command | Function | Writes |
|---|---|---|
| `atlas ai discover [--tool T] [--from DIR]` | `discover` 455-468 | nothing |
| `atlas ai register SOURCE\|ID --kind K [--tool T] [--name N] [--with FILE] [--update] [--text ...]` | `register` 496-608 | `AI-Toolkit/...` |
| `atlas ai list [--kind K]` | `list_items` 230-244 | nothing |
| `atlas ai migrate [NAME] --to T [--from T]` | `migrate` 636-661 | nothing |
| `atlas ai install NAME --tool T` | `install` 664-691 | nothing |
| `atlas admin move-skills [--apply\|--undo]` | `move_skills` 789-864 | moves old `Skills/` folders |

## discover

For each convention (or one `--tool`), expands its path patterns under `ATLAS_TOOL_HOME` (default home) and `--from` (`_expand` 264-274, `_candidates` 407-431). Hooks are read from Claude Code style settings JSON, one candidate per event group (`_hook_candidates` 291-325). MCP servers are read from JSON or TOML settings with every `env`, `headers`, `environment` value, secret-looking args and secret URL query values replaced by `<set in target>` (`mcp_server` 364-377, `_mcp_candidates` 380-405). Each candidate gets an id `<tool>:<kind>:<name>` and a status: `new`, `registered` (same hash), `changed`, or skipped with a warning (`_status` 435-452).

## register

```mermaid
sequenceDiagram
    participant AI
    participant R as toolkit.register
    participant S as scan
    AI->>R: register codex:skills:pdf-report --kind skills
    R->>R: resolve id or path or --text, collect files (max 50 files, 1 MB, no symlinks)
    R->>S: check_files: text and config get full secret check, code only known keys
    alt team level
        R->>R: team guard on each file (text files rewritten with tags)
    end
    R->>R: write to .<conv>.staging, then rename to <conv>/
    R->>R: on --update, old copy to Archive/versions/AI-Toolkit/..., history row
    R->>R: write toolkit.json, reindex
    R-->>AI: registered, Next: migrate or install
```

- Binary files are refused (`binary_file`). Secrets are refused with file and line, never the value (`check_files` 145-165).
- An existing convention copy needs `--update` (`item_exists`).
- Staging plus rename means a failed register leaves no half-written folder (561-582).
- Requires Self only when Self is the target (`config.need_self`).

## migrate and install

Both write nothing and return data for the AI:

- `migrate` returns the source files, the source and target convention texts, and the exact `save_with` command (`atlas ai register <folder> --kind K --name N --convention T`) to store the converted copy (`_migrate_entry` 621-633). Without a name it covers every item lacking a `--to` version.
- `install` returns the files in the requested tool's convention, where they go, and rules: show each file and where it goes, write only after a yes, add to existing files (such as `CLAUDE.md`) never replace them, and for MCP servers ask the user to fill each `<set in target>` value themselves (663-690). If that convention is missing it returns `missing_convention` and points to `migrate`.

## move-skills (old layout)

Before the toolkit, skills lived in `<level>/Skills/<name>/`. `atlas admin move-skills` plans moving each to `AI-Toolkit/skills/<name>/generic/` with a manifest; `--apply` moves, renames `Skills` to `AI-Toolkit` in `atlas.json` `folders`, removes the emptied `Skills/` folder (clearing a read-only mark first; one it still cannot remove is reported under `left`), and records the move in `.atlas/move-skills.json`; `--undo` moves them back (789-860, `_undo_moves` 752-786, `_remove_empty` 729-741). `status` flags any level that still has `Skills/`.

## Interaction with the rest of Atlas

- Session start lists skills from the old `Skills/` folder and from toolkit skills' origin copy, plus counts of rules, hooks and evals (`memory._skills` 819-838, `_toolkit_counts` 841-850).
- `AI-Toolkit/` is skipped by dreaming, by sensitive tagging in `scan_tree`, by the Map, and by `memory_files` (copies of another tool's setup are kept byte for byte).
- Empty kind folders are removed by dreaming ([dreaming.md](dreaming.md)).

Tests: `tests/test_toolkit.py`.
