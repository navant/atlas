# Git support: memory history and worktree clean-up

Date: 2026-12-29. Status: draft for the owner's review. No code written yet.

## Why

Atlas keeps every old version in `Archive\`, but there is no easy way to see what changed, when, or across which files. Many users already have git. When it is there, Atlas can use it to give memory a full history, and dreaming can point out the git worktrees that AI coding sessions leave behind.

**Goal:** git is an optional extra. On a computer with git, the user turns it on with one yes. Atlas then records each change to memory as a commit, and dreaming lists old worktrees so an AI can clear the safe ones after the user agrees.

**Not in scope:** installing git, pushing or pulling, merging, branches for memory, deleting branches, scanning the whole disk, a new top-level command.

**Would be a failure:** losing uncommitted code in a worktree, a secret reaching a commit through Atlas, a write that fails because git failed, or Atlas behaving differently on a computer without git.

## Approaches considered

| Approach | Trade-off |
|---|---|
| Atlas installs git | Easiest for the user, but Atlas would change the system, needs admin rights on managed laptops, and breaks the "standard library only" rule. |
| **Offer git when it is installed (picked)** | Atlas checks for git, offers it once, and prints the install command when it is missing. Nothing changes on computers without git. |
| Git required | Simplest code, but shuts out users who cannot install software. |

| Worktree clean-up | Trade-off |
|---|---|
| Dreaming removes old worktrees | Hands-off, but dreaming would change code repos with no approval step, which breaks the dreaming rules. |
| **Dreaming reports, a command removes after a yes (picked)** | Dreaming stays read-only outside memory. The AI shows the list and removes only what the user agrees to. |

## 1. Turning git on

1. **Check.** `atlas create --root` and `atlas admin status` look for `git` on the PATH (`shutil.which`). Atlas never installs it.
   - Found: the result suggests the next step "track memory in git: atlas admin git".
   - Not found: status shows one line with the install command for the OS (`winget install Git.Git`, `brew install git`, `sudo apt install git`) and nothing else changes.
2. **Show.** `atlas admin git` writes nothing. It lists what it would do: the folder, the `.gitignore` lines, the hook, and any warning (below).
3. **Apply.** `atlas admin git --apply`:
   - `git init` in the memory root, unless it is already a repo (then it is reused as is).
   - Writes `.gitignore` lines (added to an existing file, never replacing it): `.atlas/lock`, `*.atlas-tmp`, `.obsidian/workspace*.json`, `.obsidian/cache`. `atlas.db` is not in the root, so it needs no line.
   - Installs the pre-commit hook (section 3).
   - Makes the first commit: "atlas: start tracking memory".
   - Sets `"git": {"enabled": true}` in `atlas.json`.
4. **Off.** `atlas admin git --off` removes the hook and sets `enabled` to false. The `.git` folder, the history and the files stay.

**Team workspaces.** A team workspace inside the root is part of the root's repo. A team workspace outside the root (for example a shared folder) gets its own repo when `atlas admin git --apply --ws <team>` is run, with the flag in its `workspace.json`. Team members' commits stay local, as for everyone else.

**Warning shown before apply:** when the root is inside a cloud-synced folder (OneDrive, Dropbox, iCloud Drive, Google Drive), git's own files can be damaged by sync. Atlas says so and asks for a yes. It does not refuse.

## 2. Commits after each write

When git is on and found on this computer:

- `add`, `update`, `delete`, `archive`, `create` and settling each make one commit of the files that call wrote (the file, its `Archive\versions\` copy, `history.md`). Message: `atlas: <verb> <file>` (for example `atlas: add rockwell/memory.md`).
- A dreaming run makes one commit at the end: `atlas: dream <date>`. `atlas admin undo` makes one commit too.
- **Commit only.** Atlas never pushes, pulls or changes branches.
- **Order.** File, then index, then commit. A failed commit never fails the write: the result carries a `warning` and the next commit picks the file up.
- **Identity.** Atlas uses the user's git name and email. When none is set, it passes `-c user.name=Atlas -c user.email=atlas@localhost` on that command only. It never changes git config.
- **Speed.** Each commit has a 10 second timeout. A slow or locked repo gives a warning, not a wait.
- **No git here.** A computer without git, sharing the same memory, skips the commit silently and status says "git: on in atlas.json, not installed here".

## 3. The pre-commit hook

Atlas's own writes are already checked. The hook guards commits made outside Atlas (by hand, by Obsidian's git plugin, by another tool).

- It runs `atlas admin scan` on the staged Markdown files and blocks the commit when one holds a secret, naming the file and line, never the value.
- Atlas's own commits set `ATLAS_COMMIT=1` so the hook does not scan the same files twice.
- The hook file is a two-line launcher that Atlas writes into `.git/hooks/pre-commit`, calling Atlas with the same command `admin hook` uses (`_atlas_command`). Atlas ships no shell script.
- An existing `pre-commit` hook is never replaced: Atlas shows its line and asks the user to add it.

## 4. Worktree check in dreaming

**Which repos.** Every git repo under the user's code folders, plus every repo linked to a coding workspace. Code folders are per computer, so they live in `config.json` (local app data), not in `atlas.json`:

```json
{"code_folders": ["C:/Users/mock-user/Code"]}
```

Atlas asks for them once, the first time git is turned on or the first time dreaming runs with git present. `atlas admin repo --code-folder <path>` adds one, `--remove` takes one away. Atlas looks two levels deep inside each folder for a `.git` and never scans the whole disk.

**What dreaming does.** After the memory steps, one read-only step runs `git worktree list --porcelain` and `git status --porcelain` for each repo and adds a `worktrees` list to the result. It changes nothing, so it also runs in `--dry-run`.

| Group | Meaning | Removable by Atlas |
|---|---|---|
| `missing` | The folder is gone but git still lists it | Yes (`git worktree prune`, git's records only) |
| `clean` | No uncommitted changes, on a branch | Yes (`git worktree remove`, the branch stays) |
| `dirty` | Uncommitted or untracked changes | No |
| `detached` | No branch | No, even when clean: commits there are easy to lose |
| `locked` | Locked with `git worktree lock` | No |
| `active` | Changed in the last 24 hours, or holds the current folder | No |

Each entry gives the repo, path, branch, group, age (newest of the last commit and the last change to the worktree's index) and commits ahead of the main branch. A worktree is listed as old after 14 days. The main checkout of a repo is never listed.

Status warns once when any repo has more than 5 extra worktrees or one older than 30 days.

## 5. Removing worktrees

`atlas admin repo --worktrees` shows the same list. `atlas admin repo --worktrees --apply` acts:

- `missing`: `git worktree prune`.
- `clean` and old: `git worktree remove <path>`, without `--force`. Git itself refuses a folder with changes, so a worktree that changed since the list was made stays.
- `--path <worktree>` removes one worktree, still only when it is `clean`.
- Never touched: `dirty`, `detached`, `locked`, `active`, the main checkout. Branches are never deleted.
- Each removal is written to `logs\worktrees-<date>.log` in local app data (repo, path, branch, last commit). The branch keeps every commit, so `git worktree add <path> <branch>` brings a worktree back.

**Skill flow ("atlas tidy up").** After dreaming, the AI shows: "26 old worktrees are clean and can go (their branches stay). 2 hold unsaved work: 52 and wt77." It runs `--apply` only after a yes. Deleting a branch is a separate question per branch; the AI may check the pull request first (for example with `gh`), and Atlas does not do it.

## 6. Commands and tools

No new top-level verb.

| CLI | MCP tool |
|---|---|
| `atlas admin git [--apply] [--off] [--ws <team>]` | `atlas_admin_git` (new) |
| `atlas admin repo --worktrees [--apply] [--path <worktree>]` | `atlas_admin_repo`, new `worktrees`, `apply`, `path` arguments |
| `atlas admin repo --code-folder <path> [--remove]` | `atlas_admin_repo`, new `code_folder` argument |

CLI and MCP call the same functions. The git work goes in a new section of `memory.py` (turning git on, commits) and `dream.py` (the worktree step), with subprocess calls to `git` only, standard library only.

## 7. Safety

- Commits only, never a push: memory leaves the computer only when the user pushes it.
- Atlas never runs `git worktree remove --force`, `git branch -D`, `git clean`, `git reset` or `git push`.
- A failed git call never stops a memory write or a dreaming run.
- Secrets: Atlas writes are scanned before the file is written, and the hook scans other commits.
- `[sensitive]` lines are committed like any other line, since the repo is local. The status and skill say so, and the user decides before pushing anywhere.

## 8. Testing

- Every test that needs git is skipped when git is not installed. CI installs git on all three systems.
- Turning on: a fresh root, an existing repo, an existing `.gitignore` (added to, not replaced), an existing pre-commit hook (left alone), `--off` keeps the history.
- Commits: one per write with the right files, one per dreaming run, a missing git or a failed commit gives a warning and the write still succeeds, no git config changes.
- Hook: a staged secret blocks a manual commit, an Atlas commit is not scanned twice.
- Worktrees, against temporary repos: each group is detected; `--apply` removes `missing` and `clean` only; a worktree that gets a change between list and apply stays; branches survive; the current folder is never removed.
- A computer without git: every command works as in 0.5.

## 9. What ships with it

- Version 0.6.0 (new command and tool).
- `SKILL.md` and the MCP instructions: offer git once when it is installed and off; the tidy-up flow for worktrees.
- `docs/CONTEXT-ARCHITECTURE.md` and its HTML copy: a git section, the dreaming step, the commands. `docs/GUIDE.md`: how to turn git on and off.
- `dist/Claude/atlas.plugin` and `dist/ChatGPT/atlas.zip` rebuilt.

## Left to the builder

- The exact `.gitignore` lines for Obsidian, checked against a real vault.
- How deep to look inside code folders (two levels proposed).
- Whether `atlas admin status` lists worktree counts per repo or only the warning.
