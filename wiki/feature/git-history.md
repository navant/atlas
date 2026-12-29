# Git history

Optional local git history of memory (`atlas admin git`, MCP `atlas_admin_git`). Off by default. Code: the "git history" section of `skills/atlas/scripts/atlas_cli/memory.py`. Tests: `tests/test_git.py`. Design: `docs/archive/specs/2026-12-29-git-support-design.md`, part A (part B, worktree clean-up, is not built).

## Where things are

| Item | Place |
|---|---|
| Switch | `config.json`: `"git": {"enabled": true, "teams": ["team-one"]}`. Per computer, never in `atlas.json`, which syncs |
| History of the root | `<local data>/git/memory.git` |
| History of a team outside the root | `<local data>/git/team-<name>.git` |
| Tracking rules | `info/exclude` in that repo (`_GIT_RULES`): `*.md`, `atlas.json`, `workspace.json`, no dot folders |

Git is always called with `--git-dir` and `--work-tree` (`_git`), so nothing is added to the memory folder and a `.git` the user has there is not touched.

## After a write

```mermaid
flowchart TD
    W["@_tracked function returns"] --> D{outermost call, not preview or dry run?}
    D -->|no| X[return]
    D -->|yes| O{git on and installed?}
    O -->|no| X
    O -->|yes| A[git add -A]
    A --> L{repo inside the folder, or add failed?}
    L -->|yes| R[rewrite info/exclude, add again]
    L -->|no| C
    R --> C{anything staged?}
    C -->|yes| M["commit: atlas: verb level/file (+N other changed files)"]
    C -->|no| X
    M -->|problem| P[result gets warning, write stays ok]
```

- `_tracked(verb, every=False)` wraps `create`, `add_self`, `create_file`, `add`, `update`, `settle`, `delete`, `archive`, and in `dream.py` `dream` and `undo` with `every=True` (all repos that are on). `_git_depth` makes nested calls one commit.
- Every tracked change goes in, so a failed commit needs no pending list: the next one catches up. Writes that are not wrapped (`setup`, `pair`, `link_repo`, `scan`, the toolkit) are picked up the same way.
- `own()` decides what counts as "other": anything but the written path and files under `Archive/`.
- A new write function in `memory.py` needs `@_tracked`.

## Rules in `_git`

- The user's settings are overridden per call: no signing, no hooks (`core.hooksPath` points at a folder that does not exist), no line ending conversion, no fsmonitor. The user's name and email are used, else `Atlas <atlas@localhost>`.
- stdin is closed, because in the MCP server it carries the protocol.
- `GIT_*` environment variables are dropped, so a call from inside another git hook cannot redirect Atlas.
- On macOS `_git_exe` asks `xcode-select -p` first: the built-in `git` is a placeholder that opens an install window.
- Commits wait 10 seconds at most, the first one 300. A lock older than 5 minutes is removed (`_git_clear_old_locks`). A fresh lock is retried for about a second.

## Reading

`git_log` limits the path to what the level may see: Self sees the whole root, a workspace only its own folder. With `--diff`, `_hide_sensitive` drops lines that match a `[sensitive]` line by text (`_plain`), taken from the index and from the changes shown, so versions from before the tag stay hidden. Files with `sensitive: true` are dropped whole.

Error codes: `no_git`, `git_off`, `git_failed`.

## Cost

Measured on a Mac with 3,000 files: first commit 3.7 s, later commits about 160 ms each. Through the CLI, `add` took about 750 ms with history on and 450 ms with it off.

Related: [write-path.md](write-path.md), [dreaming.md](dreaming.md), [mcp-server.md](mcp-server.md).
