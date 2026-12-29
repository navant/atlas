# Errors

Every error code the `atlas` CLI and MCP server can return, what it means and how to fix it.

## Error shape

A failed command returns a stable code and a plain message. The message names the cause, so read it first.

=== "CLI with --json"

    ```json
    {"ok": false, "error": "file_missing", "message": "No file brief.md in acme. Use create to make it."}
    ```

    The exit code is 1.

=== "CLI plain"

    ```text
    error: No file brief.md in acme. Use create to make it.
    ```

    Printed to stderr. The exit code is 1.

=== "MCP"

    The tool result has `isError: true` and one text item with the same JSON as `--json`.

A mistyped flag or a missing required argument on the command line is caught by the argument parser before Atlas runs: it prints the usage line and exits with code 2. Over MCP the same mistakes come back as `bad_arguments`.

!!! tip "For AI tools"
    Fix the cause named in `message` and retry once. If it fails again, tell the user.

## Setup and workspaces

| Code | Meaning | Fix |
|---|---|---|
| `not_set_up` | This computer has no memory root in `config.json`. | Run `atlas create --root ~/Memory` (or your synced folder). |
| `no_self` | The command aimed at Self, but this memory was set up without Self. | Pass `--ws <workspace>`, or add Self with `atlas create self`. |
| `workspace_not_found` | No workspace by that name in `atlas.json`. The message lists the known names. | Check the spelling, `ATLAS_WORKSPACE`, or create it with `atlas create <name>`. |
| `workspace_exists` | A workspace with that name already exists. | Pick another name, or use the existing one. |
| `bad_name` | The workspace or toolkit item name is not valid. | Use lowercase letters, digits and hyphens (items: at most 64 characters). `self` and `me` are reserved. |
| `bad_type` | Workspace type is not `personal` or `team`. | Use `--type personal` or `--type team`. |
| `bad_pair` | Pairing needs a personal and a team workspace, and one side is missing or the wrong type. | Check both names with `atlas admin status`. `--pair` on a team names a personal workspace, and the other way round. |
| `not_linked` | `admin repo --remove` was given a folder that is not linked to that workspace, or `admin capture-folder --remove` one that is not a capture folder of it. | List them with `atlas admin repo --ws <name>` or `atlas admin capture-folder --ws <name>`. |

## Files and paths

| Code | Meaning | Fix |
|---|---|---|
| `file_missing` | The file does not exist in that level. | Check the path and `--ws`. Use `create` to make a new file. |
| `file_exists` | `create` would overwrite a file, or a folder path is a file. | Use `add` to append or `update` to replace. |
| `bad_file` | The path is not a Markdown file Atlas can use, it points inside `Archive/` or `.atlas/`, no path was given, or it is a fixed file you tried to delete. | Use a `.md` path outside `Archive/` and `.atlas/`. Change fixed files (`AGENTS.md`, `memory.md`, `me.md`, `CLAUDE.md`) with `update`. |
| `path_outside_target` | The path leads outside the workspace folder. | Use a path relative to the workspace, without `..`. |
| `bad_path` | A folder name is not valid, a code or source folder does not exist on this computer, an extra toolkit file is not allowed, or a capture folder holds or sits inside the memory folder. | Check the folder exists. Folder names in `--folders` must be plain names inside the workspace. |
| `bad_archive_path` | `archive` cannot move that folder: outside the workspace, the whole workspace, already in Archive, missing, not a folder, internal, or already in Archive under that name. | Pass an existing folder relative to the workspace, for example `Projects/web-relaunch`. |
| `bad_encoding` | The file is not valid UTF-8, so Atlas will not rewrite it. | Convert the file to UTF-8, then retry. |
| `bad_template` | Unknown `--template`. | Use `memory`, `project`, `area`, `person`, `event` or `topic`. |
| `not_found` | A path given to `admin init --from` does not exist. | Check the path. |
| `no_content` | Nothing to write: no `--text` and nothing on stdin (or empty text for `ai register`). | Pass `--text`, or pipe the content. Over MCP always pass `text`. |

## Privacy and teams

| Code | Meaning | Fix |
|---|---|---|
| `secret_detected` | The text holds something that looks like a key, token, password, private key or card number. Nothing was written. | Remove the value and keep it in your password manager. Write where it lives instead. |
| `team_sensitive` | A new line for a team workspace looks personal or confidential (pay, health, HR, legal, money, contact details, `[sensitive]`, or one of your sensitive words). Nothing was written. | Save it in your personal workspace (the message names the paired one). Use `--share` only if the user says to share it anyway. |
| `needs_confirmation` | A settle in a team workspace (`same`, `replaced` or `rejected`) needs the user's yes. | Ask the user, then pass `--confirmed`. |

## Memory lines and settling

| Code | Meaning | Fix |
|---|---|---|
| `line_not_found` | The exact line was not found, it has changed since, or no settled line on that date matches (`admin undo --line`). | Fetch the file again and pass the line exactly as it is now. |
| `line_not_unique` | The line appears more than once, so Atlas cannot tell which to settle. | Remove the extra copy first, or settle with a line that appears once. |
| `no_line` | A settle is missing the old or new line. | Pass both `--settle` and `--with`, exactly as shown in `similar`. |
| `bad_date` | A date is not `YYYY-MM-DD` (`admin undo`, `search --since`, `search --before`). | Use the `YYYY-MM-DD` form. |
| `bad_depth` | `search --related --depth` is outside 1 to 5. | Use a depth from 1 to 5. |

## AI Toolkit

| Code | Meaning | Fix |
|---|---|---|
| `item_missing` | No toolkit item by that name. | See what exists with `atlas ai list`. |
| `item_exists` | The item already has a version in this convention. | Pass `--update` to replace it. The old one goes to `Archive/versions/`. |
| `ambiguous` | The name exists in more than one kind. | Pass `--kind`. |
| `bad_kind` | Unknown kind. | Use `skills`, `rules`, `commands`, `hooks`, `mcp`, `evals` or `other`. |
| `bad_convention` | Unknown tool id, or the item has no version for that tool. | Use a known tool id (the message lists them), or run `atlas ai migrate` first. |
| `bad_id` | Not a valid id from `atlas ai discover`, or no item has that id now. | Run `atlas ai discover` again and use an id from it. |
| `binary_file` | The item holds a binary file. | Register text files only. |
| `too_big` | The item is over 1 MB or 50 files. | Register a smaller item. |

## Arguments and internals

| Code | Meaning | Fix |
|---|---|---|
| `bad_arguments` | Arguments do not fit together: `create` with no target, more than one of `--tags`, `--history`, `--backlinks`, `--related`, a settle without all of `--settle`, `--with`, `--as`, `admin repo` without `--ws`, bad ledger refs, `ai register` without a source or `--tool`. Over MCP also unknown, missing or wrongly typed properties. | Follow the message. Check the [CLI reference](cli.md) or [MCP tools](mcp-tools.md). |
| `unknown_tool` | MCP: no tool by that name. | List tools again (`tools/list`). Names are `atlas_` plus the command path. |
| `no_git` | Git is not installed on this computer (`admin git`). | Install it with the command in the message, or leave git history off. |
| `git_off` | `admin git --log` found no history here. | Turn it on with `atlas admin git --apply`. |
| `git_failed` | Git could not make or read the history. The message has git's reason. | Fix the reason and run it again. Your memory files are not affected. |
| `internal` | An unexpected error. The message names the Python exception. | Run `atlas admin index --force` and retry. If it persists, report it with the message. |

## Not errors

Some results succeed with a status you should act on. They return `ok: true`.

| Result | Meaning |
|---|---|
| `status: missing_convention` | `ai install`: no version for that tool yet. Run `ai migrate`. |
| `status: unchanged` | `update`: the new content is the same as the file. |
| `status: exists` | `create`: the folder or Self already exists. |
| `units.<level>.status: skipped` | `admin dream`: the level was skipped (locked by another run, folder missing, or another computer is the team's `dream_runner`). |
