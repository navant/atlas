# Git support: memory history and worktree clean-up

Date: 2026-12-29. Status: draft for the owner's review. No code written yet.

## Why

Atlas keeps every old version in `Archive\`, but there is no easy way to see what changed, when, or across which files. Many users already have git. When it is there, Atlas can use it to give memory a full history, and dreaming can point out the git worktrees that AI coding sessions leave behind.

**Goal:** git is an optional extra. On a computer with git, the user turns it on with one yes. Atlas then records each change to memory as a commit, and dreaming lists old worktrees so an AI can clear the safe ones after the user agrees.

**Two parts, two pull requests.** Part A is memory history (sections 1 to 3). Part B is worktree clean-up (sections 4 and 5). They share almost no code, and only part B removes anything, so A ships first.

**Not in scope:** installing git, pushing or pulling, merging, branches for memory, deleting branches, scanning the whole disk, a new top-level command.

**Would be a failure:** losing uncommitted code or an ignored file such as `.env` in a worktree, a write that fails because git failed, or Atlas behaving differently on a computer without git.

## Approaches considered

| Approach | Trade-off |
|---|---|
| Atlas installs git | Easiest for the user, but Atlas would change the system, needs admin rights on managed laptops, and breaks the "standard library only" rule. |
| **Offer git when it is installed (picked)** | Atlas checks for git, offers it once, and prints the install command when it is missing. Nothing changes on computers without git. |
| Git required | Simplest code, but shuts out users who cannot install software. |

| Where git's data lives | Trade-off |
|---|---|
| `.git` in the memory root | Plain `git log` works there, but drive sync can damage it, and two computers would commit into the same synced repo. |
| **Local app data, next to `atlas.db` (picked)** | Safe in any synced folder and adds nothing to the root. History is separate on each computer, and is read through Atlas. |

| Worktree clean-up | Trade-off |
|---|---|
| Dreaming removes old worktrees | Hands-off, but dreaming would change code repos with no approval step, which breaks the dreaming rules. |
| **Dreaming reports, a command removes after a yes (picked)** | Dreaming stays read-only outside memory. The AI shows the list and removes only what the user agrees to. |

# Part A: memory history

## 1. Turning git on

1. **Check.** `atlas create --root` and `atlas admin status` look for `git` on the PATH (`shutil.which`). Atlas never installs it.
   - Found: the result suggests the next step "track memory in git: atlas admin git".
   - Not found: status shows one line with the install command for the OS (`winget install Git.Git`, `brew install git`, `sudo apt install git`) and nothing else changes.
2. **Show.** `atlas admin git` writes nothing. It lists what it would do: the memory folder, where the history is kept, and how many files it would track.
3. **Apply.** `atlas admin git --apply`:
   - Makes the repo in local app data, next to `atlas.db`. Atlas always calls git with `--git-dir` (that repo) and `--work-tree` (the memory root). No `.git`, `.gitignore` or hook is added to the root.
   - Writes the tracking rules to the repo's own `info/exclude`. Tracked: `*.md`, `atlas.json` and `workspace.json`. Not tracked: every other file, folders whose name starts with a dot (`.obsidian`, `.trash`, `.atlas`), and any folder that is its own git repo.
   - Makes the first commit: "atlas: start tracking memory".
   - Sets `"git": {"enabled": true}` in `config.json`, which is per computer. It is not in `atlas.json`, because that file syncs and would turn git on everywhere.
4. **Off.** `atlas admin git --off` sets `enabled` to false. The history and the files stay.

**A root that is already a git repo.** Atlas leaves that repo alone and keeps its own history beside it.

**Team workspaces.** A team workspace inside the root is part of the root's history. One outside the root gets its own repo in local app data when `atlas admin git --apply --ws <team>` is run. Each member's history stays on their computer.

**Not a backup.** The history is on one computer and is not synced. If that computer is lost, the notes are still in the synced folder and the history is gone. `Archive\` keeps old versions as it does today.

## 2. Commits after each write

When git is on and found on this computer:

- `add`, `update`, `delete`, `archive`, `create` and settling each make one commit. Message: `atlas: <verb> <file>` (for example `atlas: add rockwell/memory.md`).
- A dreaming run makes one commit at the end: `atlas: dream <date>`. `atlas admin undo` makes one commit too.
- **Every tracked change goes in.** A commit takes all tracked files that changed, not only the ones that call wrote. Hand edits and changes synced from another computer are recorded too, and the message says so: `atlas: add rockwell/memory.md (+2 other changed files)`.
- **Commit only.** Atlas never pushes, pulls or changes branches.
- **Order.** File, then index, then commit. A failed commit never fails the write: the result carries a `warning`. The next commit catches up by itself, because the missed files still show as changed. No pending list is kept.
- **Identity.** Atlas uses the user's git name and email. When none is set, it passes `-c user.name=Atlas -c user.email=atlas@localhost` on that command only. It never changes git config.
- **Speed.** Each commit has a 10 second timeout. A slow or locked repo gives a warning, not a wait.
- **Git removed later.** If git is on but no longer installed, the commit is skipped and status says "git: on, not installed here".

## 3. Secrets and reading the history

**Secrets.** Git adds no check of its own: no commit scan and no hook. Every Atlas write is already checked before the file is written, and the history never leaves the computer through Atlas. A key typed into a file by hand can end up in the local history, as it can in the file itself. `atlas admin scan` reports it, as today.

**Reading.** Plain `git log` does not work in the memory folder, so Atlas shows the history:

- `atlas admin git --log [file]`: commits, newest first, for everything or one file.
- `atlas admin git --log <file> --diff`: the same with the lines that changed.

`[sensitive]` lines are left out of `--log --diff` unless `--sensitive` is given, as in `search`.

# Part B: worktree clean-up

## 4. Worktree check in dreaming

**Which repos.** Every git repo under the user's code folders, plus every repo linked to a coding workspace. Code folders are per computer, so they live in `config.json` (local app data), not in `atlas.json`:

```json
{"code_folders": ["C:/Users/mock-user/Code"]}
```

Atlas asks for them once, the first time the worktree list is used. Part B does not need part A to be on. `atlas admin repo --code-folder <path>` adds one, `--remove` takes one away. Atlas looks two levels deep inside each folder for a `.git` and never scans the whole disk.

**What dreaming does.** After the memory steps, one read-only step runs `git worktree list --porcelain` and `git status --porcelain --ignored` for each worktree and adds a `worktrees` list to the result. It changes nothing, so it also runs in `--dry-run`.

| Group | Meaning | Removable by Atlas |
|---|---|---|
| `missing` | The folder is gone but git still lists it | Yes (`git worktree prune`, git's records only) |
| `clean` | No uncommitted changes, on a branch, and no ignored files except rebuildable ones | Yes (`git worktree remove`, the branch stays) |
| `dirty` | Uncommitted or untracked changes | No |
| `keeps_files` | No uncommitted changes, but holds ignored files such as `.env` or a local database | No: `git worktree remove` deletes ignored files without asking |
| `detached` | No branch | No, even when clean: commits there are easy to lose |
| `locked` | Locked with `git worktree lock` | No |
| `active` | Changed in the last 24 hours, or holds the current folder | No |

**Rebuildable ignored files** do not block removal: `node_modules`, `.venv`, `venv`, `__pycache__`, `.pytest_cache`, `.next`. Anything else ignored puts the worktree in `keeps_files`, and the entry names those files. When a worktree fits several groups, the one Atlas may not remove wins.

Each entry gives the repo, path, branch, group, age (newest of the last commit and the last change to the worktree's index) and commits ahead of the main branch. A worktree is listed as old after 14 days. The main checkout of a repo is never listed.

Status warns once when any repo has more than 5 extra worktrees or one older than 30 days.

## 5. Removing worktrees

`atlas admin repo --worktrees` shows the same list. `atlas admin repo --worktrees --apply` acts:

- `missing`: `git worktree prune`.
- `clean` and old: `git worktree remove <path>`, without `--force`. Atlas checks the group again right before each removal, so a worktree that changed since the list was made stays. Git's own refusal is not enough: it covers changed and untracked files, not ignored ones.
- `--path <worktree>` removes one worktree, still only when it is `clean`.
- Never touched: `dirty`, `keeps_files`, `detached`, `locked`, `active`, the main checkout. Branches are never deleted.
- Each removal is written to `logs\worktrees-<date>.log` in local app data (repo, path, branch, last commit). The branch keeps every commit, so `git worktree add <path> <branch>` brings a worktree back.

**Skill flow ("atlas tidy up").** After dreaming, the AI shows: "26 old worktrees are clean and can go (their branches stay). 2 hold unsaved work: 52 and wt77. 1 holds a `.env` file: wt80." It runs `--apply` only after a yes. Deleting a branch is a separate question per branch; the AI may check the pull request first (for example with `gh`), and Atlas does not do it.

## 6. Commands and tools

No new top-level verb.

| CLI | MCP tool |
|---|---|
| `atlas admin git [--apply] [--off] [--ws <team>]` | `atlas_admin_git` (new) |
| `atlas admin git --log [file] [--diff] [--sensitive]` | `atlas_admin_git`, `log`, `path`, `diff`, `sensitive` arguments |
| `atlas admin repo --worktrees [--apply] [--path <worktree>]` | `atlas_admin_repo`, new `worktrees`, `apply`, `path` arguments |
| `atlas admin repo --code-folder <path> [--remove]` | `atlas_admin_repo`, new `code_folder` argument |

CLI and MCP call the same functions. The git work goes in a new section of `memory.py` (turning git on, commits) and `dream.py` (the worktree step), with subprocess calls to `git` only, standard library only.

## 7. Safety

- Commits only, never a push: memory leaves the computer only when the user pushes it.
- Atlas never runs `git worktree remove --force`, `git branch -D`, `git clean`, `git reset` or `git push`.
- A failed git call never stops a memory write or a dreaming run.
- Secrets: the existing check on every write is the only one (section 3).
- `[sensitive]` lines are committed like any other line, since the history is local. The skill says so when it offers git.

## 8. Testing

- Every test that needs git is skipped when git is not installed. CI installs git on all three systems.
- Turning on: a fresh root, a root that is already a repo (left alone), a repo inside the root (skipped), nothing new in the root, only `*.md`, `atlas.json` and `workspace.json` tracked, `--off` keeps the history.
- Commits: one per write, one per dreaming run, a hand edit goes into the next commit, a write after a failed commit records both, a missing git or a failed commit gives a warning and the write still succeeds, no git config changes.
- History: `--log` and `--diff` for one file, `[sensitive]` lines left out by default.
- Worktrees, against temporary repos: each group is detected; `--apply` removes `missing` and `clean` only; a worktree that gets a change between list and apply stays; one with an ignored `.env` stays; one with only `node_modules` goes; branches survive; the current folder is never removed.
- A computer without git: every command works as in 0.5.

## 9. What ships with it

- Part A: version 0.6.0 (new command and tool). Part B: the next MINOR version.
- `SKILL.md` and the MCP instructions: offer git once when it is installed and off; the tidy-up flow for worktrees.
- Docs and wiki, in the same pull request as the code (AGENTS.md, "Documentation"):

| Where | Part A | Part B |
|---|---|---|
| `docs/guides/` | New page `history.md`: turn on and off, read the history, not a backup | `upkeep.md` and `coding.md`: the worktree list and clean-up |
| `docs/reference/` | `cli.md`, `mcp-tools.md`, `configuration.md` (`git` in `config.json`, the repo in local data), `errors.md` for new codes | `cli.md`, `mcp-tools.md`, `configuration.md` (`code_folders`), `errors.md` |
| `docs/security.md` | Where the history lives, `[sensitive]` lines in it | Not affected |
| `docs/CONTEXT-ARCHITECTURE.md` | A git section and the commands | The dreaming step and the commands |
| `README.md`, `docs/changelog.md` | Yes, with the MCP tool count | Yes |
| `mkdocs.yml`, `llms.txt` | The new page | No new page |
| `wiki/feature/` | New page `git-history.md`; `write-path.md` and `mcp-server.md` | `dreaming.md`, `coding-workspaces-and-hook.md` |
| `wiki/` root pages | The pages it touches, then `.wiki-meta.json` | Same |

- `dist/Claude/atlas.plugin` and `dist/ChatGPT/atlas.zip` rebuilt.

## Left to the builder

- The repo's folder name in local app data, and what happens when the memory root moves (the history should continue).
- Commit time on a large vault (thousands of files).
- How deep to look inside code folders (two levels proposed).
- Whether `atlas admin status` lists worktree counts per repo or only the warning.
