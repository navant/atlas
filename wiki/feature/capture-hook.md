# Capture hook (save what Claude writes)

The capture hook is the write-side pair of the SessionStart hook ([coding-workspaces-and-hook.md](coding-workspaces-and-hook.md)). After each Claude Code `Write`, `Edit`, `MultiEdit` or `NotebookEdit`, or each Codex `apply_patch`, it saves the files into the right level. It never writes memory lines: only copies in `Incoming/claude/` and log lines in `Incoming/claude-writes.md`. Opt in, never installed by Atlas. User guide: [docs/guides/capture.md](../../docs/guides/capture.md).

## Commands

| Command | Code | What it does |
|---|---|---|
| `atlas admin capture --show [--ws] [--folder]` | `memory.capture_setup` 1212-1251 | Returns the entry (`capture_entry` 1179-1184), `where` and `scope`. Writes nothing |
| `atlas admin capture --off` | `capture_setup(off=True)` | Says which entry to remove. Edits nothing |
| `atlas admin capture [--ws]` | `cli._capture` 121-137, `memory.capture` 1542-1568 | The hook: event JSON on stdin, prints nothing |
| `atlas admin capture-folder [path] --ws [--remove]` | `memory.capture_folder` 1254-1290 | Adds, lists or removes `capture_folders` in the workspace's `atlas.json` entry |

Codex: `--tool codex` gives matcher `apply_patch` in `.codex/hooks.json` (user file under `CODEX_HOME`), and Codex needs the hook trusted with `/hooks`. The patch text is in `tool_input.command`; `_written_files` reads its `*** Add File:`, `*** Update File:`, `*** Move to:` headers and drops deletes; `_capture_file` then handles each file. Codex's `tool_response` is plain text, so it does not mark failure. Output goes to `Incoming/codex/` and `Incoming/codex-writes.md`. On Windows Codex runs the command with `cmd /C`.

`capture_entry` builds a `PostToolUse` entry with matcher `Write|Edit|MultiEdit|NotebookEdit`, `"async": true` (Claude Code runs it in the background and does not wait) and `timeout` 30. Where it goes comes from `_hook_where` (1187-1198), shared with `hook_setup`: `--folder` gives that folder's `.claude/settings.local.json`, a coding workspace's repos come next, else `~/.claude/settings.json`. `_path_warning` (1201-1209), also shared, warns when `atlas` is not on PATH.

## Flow

```mermaid
sequenceDiagram
    participant CC as Claude Code
    participant H as atlas admin capture
    participant M as memory.capture
    participant W as create_file / add / update
    CC->>H: PostToolUse event on stdin (async)
    H->>M: capture(event, ws)
    M->>M: file path, tool ok, file exists
    M->>M: _capture_skip (root, temp, ~/.claude, secret names, exclude)
    M->>M: capture_target (routing)
    alt copy_extensions and small enough
        M->>W: create_file(whole=True) or update (same source)
    else other file, too big, or secret-blocked
        M->>W: add one line to Incoming/claude-writes.md
    end
    M-->>H: {"status": ...}
    H-->>CC: nothing (or systemMessage with ATLAS_CAPTURE_DEBUG=1)
```

## Routing

`capture_target` (1335-1355), first match wins:

1. `--ws` on the hook command.
2. `_folder_match` (1310-1321) on the file: a workspace whose `capture_folders` hold it, longest folder wins.
3. `ATLAS_WORKSPACE`.
4. `config.coding_workspace_for` on the file, then on the event `cwd`.
5. `_folder_match` on the event `cwd`.
6. Self, if the memory has one. Otherwise `None`: skipped, and logged once as `no_self`.

`_capture_space` (1324-1332) turns a team workspace into its paired personal workspace (`_paired_personal`), else Self, so a team is never captured into. Paths compare with `os.path.normcase(os.path.normpath(...))` after `resolve()` (`_norm`, `_inside`).

## Skips

`_capture_skip` (1376-1394), in order: inside the memory root; inside a temp folder (`_temp_folders` 1358-1362: `TMP`, `TEMP`, `TMPDIR`, `tempfile.gettempdir()`, plus the event's `scratchpad_dir`); inside `~/.claude`; a secret file name (`CAPTURE_SECRET_NAMES`); a `capture.exclude` glob (fnmatch on the POSIX path). Tests patch `_temp_folders`, because pytest's `tmp_path` sits in the system temp folder.

Earlier exits in `capture`: no file path, a failed tool (`tool_response` is a string, or `success: false`), a missing file.

## Saving

- **Copy** (`_capture_copy` 1431-1460): extension in `copy_extensions`, at most `max_copy_kb` (read capped at that size), valid UTF-8. The copy's front matter keeps the original's keys and adds `type: capture`, `source` (`Path.as_uri()`, a `file:///` link: the secret scan exempts links, so a long path with random-looking parts is not read as a key), `captured`, `session`, `tool`. `<root>/.atlas/capture-map.json` maps `{level: {normalized source path: copy path}}`. A known source updates its copy through `update` (old version to `Archive/versions/`), unless the body is unchanged. A new one gets `Incoming/claude/<date>-<slug>.md` (`_unique` adds `-2`, `-3`). `create_file(..., whole=True)` (1316) writes the text as the whole file, front matter included.
- **Line** (`_capture_line` 1463-1478): `- <date> <HH:MM> | <tool> | <file uri> | session <first 8>` plus an optional note (`too big to copy`, `not utf-8 text`, `secret-blocked`). Skipped if the same file and session appear in the last 200 lines. The file is made with `create_file` first.
- A `secret_detected` error from the copy becomes a `secret-blocked` line. The value never reaches a file.

## Never fails

`capture` wraps everything in `try/except Exception`. Errors go to `<root>/.atlas/capture-errors.log` (`_capture_log` 1397-1408, rotated to `.log.1` above 256 KB) and the result is `{"status": "error"}`. `cli._capture` returns an empty message, and `cli._out` prints nothing for an empty message, so the hook's stdout stays empty and its exit code is 0. A missing setup (`not_set_up`) is caught too.

## Settings

`CAPTURE_DEFAULTS` (799-804), merged key by key with `atlas.json` `"capture"` by `_capture_settings` (1302-1307): `copy_extensions`, `log_extensions` (`"*"` or a list), `max_copy_kb`, `exclude`.

## Tests

`tests/test_memory.py` (`test_capture_*`): routing order and longest prefix, team redirect, no Self, every skip, copy then update with an archived version, log once per session, too big and secret-blocked, a random-looking path, error logging, `--show` writes nothing, `capture-folder` add, list, remove and `bad_path`. `tests/test_cli.py`: the hook prints nothing on good, bad and empty input, and before setup.
