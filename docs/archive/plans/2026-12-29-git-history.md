# Git history (part A) build plan

**Goal:** `atlas admin git` keeps a local git history of memory: one commit per write, readable with `--log`.

**Spec:** `docs/archive/specs/2026-12-29-git-support-design.md`, part A. Version 0.6.0.

**Approach:** a "git history" section in `memory.py`. Every public write function gets a `_tracked(verb)` decorator, which commits after the outermost call. The repo is always called with `--git-dir` (local app data) and `--work-tree` (the memory root), so nothing is added to the root.

**Measured:** 3,000 files on a Mac: first commit 3.7 s, each later commit about 160 ms.

## Constraints

- Standard library only, `git` through `subprocess`, stdin closed (an MCP server's stdin carries the protocol).
- A git problem never fails a write: the result carries `warning`.
- The user's own git settings must not leak in: no signing, no global hooks, no line ending changes. Git config is never written outside Atlas's own repo.
- Without git, or with git off, every command behaves as in 0.5.

## Names

| Function | Job |
|---|---|
| `git_setup(ws=None, apply=False, off=False)` | Show, turn on, turn off |
| `git_log(path=None, ws=None, diff=False, sensitive=False, limit=20)` | Read the history |
| `git_state(root)` | `installed`, `enabled`, `teams`, `path` for `status` |
| `_tracked(verb, every=False)` | Decorator; `every` commits all repos (dreaming, undo) |
| `_commit(gitdir, base, message, own, wait)` | Stage all tracked changes, commit, return a warning or None |

Settings in `config.json`: `"git": {"enabled": true, "teams": ["team-one"]}`. Repos: `<local data>/git/memory.git`, `<local data>/git/team-<name>.git`.

## Tasks

- [x] 1. On, off, show, state, tracking rules. Tests: nothing written by show, nothing new in the root, only the right files tracked, a repo as root or inside it, off keeps the history, no git.
- [x] 2. Commits: add, update, delete, archive, create, settle, dream, undo. Tests: one each, hand edits counted, catch-up after a failure, no commit for preview, dry run or an unchanged file.
- [x] 3. `--log`, `--diff`, `[sensitive]` left out, a workspace sees only its own history. CLI and MCP.
- [x] 4. Docs, wiki, skill, version, plugin archives.

## Likely to bite, each with a test

1. The user signs commits or has global hooks: Atlas commits still work.
2. A git repo inside the memory folder, also one with no commits yet (git refuses to add it).
3. A lock left by a killed git: cleared once it is old.
4. A line tagged `[sensitive]` later: its older, untagged version stays hidden in `--diff`.
5. Folder names with spaces, brackets or non-ASCII letters.
