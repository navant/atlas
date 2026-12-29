# Upkeep and dreaming

Dreaming is Atlas's tidy-up. It never runs on its own: run it yourself, ask your AI ("atlas tidy up"), or schedule it.

```bash
atlas admin dream              # all spaces
atlas admin dream --ws acme    # one space
atlas admin dream --dry-run    # report what would change, change nothing
```

## What dreaming changes

By default only Atlas's own memory files: `memory.md`, `me.md`, `brief.md`, and the subject files it made for overflow, plus their sync conflict copies. Your other notes are read for links but never edited. To let it tidy every Markdown note too, add `"dream_scope": "all"` to `atlas.json`.

| Step | What it does |
|---|---|
| Lock | Stops two runs at once. A lock older than 3 hours is ignored |
| Index | Brings `atlas.db` up to date |
| Scan | Reports any secrets found. Never changes or prints them |
| Clean | Merges sync conflict copies (`memory (1).md`), then combines repeated lines across memory, subject and year files: the better source and the later date win, and the count goes up |
| Links and tags | Adds missing front matter, points links at the right file name, merges tag spellings (`#Budget`, `#budgets` to `#budget`), removes links that cross spaces |
| Overflow | When `memory.md` passes its limit, moves the biggest subject (not `#important` lines) to `<Subject>/notes.md` and keeps one pointer line. When `notes.md` passes the limit, its oldest lines move to `notes-<year>.md` |
| Empty folders | Removes empty folders that Atlas made |
| Review | Lists similar pairs, undated lines, stale lines and page suggestions. Report only |
| Log | Writes a log to your local app data folder, and unlocks |

Dreaming is plain scripts, no AI. It never guesses new links from plain words: your AI writes the `[[link]]` with each line.

## The review list

The review step reports, and changes nothing:

- **similar pairs:** lines that may be the same memory,
- **undated lines,**
- **stale lines:** status, next and goal lines older than 30 days, facts and risks older than 90,
- **page suggestions:** names linked 5 times with no page, pages nothing links to, pages not edited for 90 days while new lines mention them.

When you say **"atlas tidy up"**, your AI runs dreaming, then settles the similar pairs (asking only on unclear ones), checks stale lines against live sources, refreshes stale pages from their backlinks, and asks before making missing pages. It never deletes orphan pages. Then it reports.

## Undo

Every line dreaming removes or rewrites goes to `Archive/history.md` first.

```bash
atlas admin undo 2026-12-23                        # put back everything dreaming changed that day
atlas admin undo 2026-12-23 --line "<old line>"    # put back one settled line
```

Undo restores merges, overflow moves and removed empty folders. Lines you or your AI settled stay settled, unless you undo them by `--line`.

## Schedule routines

Say **"set up routines"**: your AI offers these and schedules only what you pick. Atlas never schedules itself. Use your computer's scheduler (Task Scheduler on Windows, `cron` or `launchd` on macOS, `cron` on Linux), or a Claude Code routine, with the full path to `atlas`.

| Routine | How often | Command | What it does |
|---|---|---|---|
| Keep search fresh | Hourly | `atlas admin index` | Picks up files you added or edited by hand. Never changes files |
| Tidy up (dreaming) | Nightly | `atlas admin dream` | Everything above |
| Secret check | Weekly | `atlas admin scan` | Reports any key or password that got into a file by hand |

```text title="crontab -e (macOS, Linux)"
0 * * * *  /full/path/to/atlas admin index
30 2 * * * /full/path/to/atlas admin dream
0 9 * * 1  /full/path/to/atlas admin scan >> ~/atlas-scan.log 2>&1
```

!!! tip
    Run `atlas admin dream --dry-run` once before you schedule dreaming. If no tidy-up has run for a week, your AI reminds you once. Run dreaming on one computer only, and for a team, set its `dream_runner`.

## Status

`atlas admin status` shows your memory folder, the index, each space and its size, problems with a fix for each, and upkeep: when dreaming last ran, whether it is due, and whether a session-start hook is set.

To see what a tidy-up or any other write changed, line by line, turn on [git history](history.md).
