# See what changed (git history)

If git is on your computer, Atlas can record every change to your memory. You can then see what changed, when, and in which file. It is optional and off until you turn it on.

## Turn it on

Say "atlas git history", or run:

```bash
atlas admin git
atlas admin git --apply
```

The first command changes nothing. It shows the folder, how many files it would record and where the history is kept. The second turns it on. The first recording reads every file, so it takes a few seconds on a large folder.

No git? `atlas admin git` gives the install command for your system. Atlas never installs it, and works the same without it.

## What is recorded

- One entry after each `create`, `add`, `update`, `delete`, `archive` and settle, one for each dreaming run and one for each undo.
- Markdown files, `atlas.json` and `workspace.json`. Folders that start with a dot and folders that are git repos of their own are skipped. If your memory folder has a `.gitignore`, files it names are skipped too.
- Edits you make by hand or in Obsidian go in with the next Atlas write. The entry says so: `atlas: add acme/memory.md (+2 other changed files)`.

## Read it

```bash
atlas admin git --log                                 # everything you can see from here
atlas admin git --log memory.md --ws acme             # one file
atlas admin git --log memory.md --ws acme --diff      # with the lines that changed
```

A workspace sees only its own history. From Self you see everything.

`--diff` leaves out `[sensitive]` lines, including older versions written before the line was tagged. Add `--sensitive` to see them.

To bring an old version back, use the copy in `Archive/versions/`. To reverse a tidy-up, use `atlas admin undo`.

## Where it lives

The history is in Atlas's local app data folder, not in your memory folder. That keeps it safe when the memory folder is synced with iCloud, OneDrive or another drive. It also means:

- **Each computer has its own history.** Turn it on where you want it.
- **It is not a backup.** If the computer is lost, your notes are still in the synced folder but the history is gone.
- **Atlas never pushes it anywhere.**
- Plain `git log` does not work in the memory folder. Use `atlas admin git --log`.

A key or password you type into a file by hand can end up in the history, as it does in the file. Atlas blocks secrets in its own writes, and `atlas admin scan` reports the ones that got in by hand.

## Teams

A team workspace inside your memory folder is part of the same history. One in a shared folder has its own, on your computer only:

```bash
atlas admin git --apply --ws team-one
```

## Turn it off

```bash
atlas admin git --off
```

What was recorded stays, and turning it on again continues from there. With `--ws <team>` only that team's history stops.

## If something goes wrong

Each save takes a little longer with history on, about a third of a second in a folder of 3,000 files. A git problem never stops a save. The result shows a warning, and the next write records what was missed.
