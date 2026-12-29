# How memory stays clean

Memory is only useful when it is current. Atlas keeps one true version of each memory, shows how well it is confirmed, and keeps every older version so nothing is lost.

All of this is plain rules and text matching, with no AI and no embeddings. Your AI, or you, make the judgment calls.

## Conflicts

Two lines can disagree, for example "Review on 14 Jan" and "Review on 21 Jan".

1. **Saving never waits.** The new line is saved at once.
2. **Atlas finds similar lines** in the same space and returns them with the save.
3. **Your AI settles each pair**, or asks you when it is unclear:

| Outcome | Result |
|---|---|
| Same | One memory in other words. They merge into one line and the count goes up |
| Replaced | The new line is true now. The old one moves to `Archive/history.md` |
| Rejected | The new line is wrong. It moves to history and the old one stays |
| Both | Both are true, for example for two clients. Both stay and are not raised again |

**Who wins:**

1. A different client or situation is not a conflict. Both stay.
2. For dates and status of events, the live calendar, mail or ticket wins.
3. For preferences and decisions, your latest clear word wins, however strong the old line is.
4. A guess (`inferred`) loses to any real source.
5. Anything else unclear: your AI asks you.

**Repeats** that differ only in capitals, punctuation, a plural or filler words are merged on their own. A different number, date, name, or a word like "not" or "never" always goes to your AI.

**Sync copies** such as `memory (1).md` from OneDrive or Dropbox are merged back into the main file by dreaming.

In a team space only identical lines merge on their own, and replacing someone else's line needs your yes.

## Strength

Each line shows how well it is confirmed. It is worked out from the line, never stored.

| Strength | Meaning |
|---|---|
| new | Confirmed on one day |
| repeated | Confirmed on two or more days |
| strong | Confirmed three or more times, over at least 30 days |

Only a real source on a later day counts: you, or a connector item such as a mail or a ticket. An AI repeating itself, or a search hit, never counts. Strength is shown in search results. It never decides what is true.

**Stale lines.** Status, next and goal lines are flagged after 30 days, facts and risks after 90. Your AI checks them against live sources.

**Important lines.** A line tagged `#important` always stays in `memory.md`, so it loads every session.

## Tags and links

- Your AI gives each line one or two topic tags. Atlas suggests tags already in use, so spellings do not drift.
- Dreaming merges spellings of the same tag: `#Budget` and `#budgets` become `#budget`. The most used spelling wins.
- In a coding space each new line gets a tag for its repo.
- `[[Name]]` links find a page by title or alias, then by file name, as Obsidian does. Dreaming points links at the file name so the Obsidian graph stays connected.

## Git

Git is optional. When git is installed, turn it on once:

```bash
atlas admin git                          # show what it will do
atlas admin git --apply                  # turn it on
atlas admin git --log memory.md --diff   # see what changed in a file
atlas admin git --off                    # turn it off, history stays
```

- **An entry for every change.** Each save, update, delete, settle, dreaming run and undo is recorded, so you can see what changed, when and in which file. Edits made by hand or in Obsidian go in with the next Atlas write.
- **Local only.** The history lives in Atlas's local app data folder, not in your memory folder, so drive sync cannot damage it. Each computer keeps its own, and Atlas never pushes it anywhere.
- **Private per space.** A workspace sees only its own history, and `--diff` leaves out `[sensitive]` lines unless you ask.
- **Never in the way.** A git problem never stops a save. You get a warning and the next write catches up.

Without git, everything works the same, and `Archive/` still keeps every old version. More in [See what changed (git history)](../guides/history.md).

Planned next: dreaming will list old git worktrees in your code folders, and remove the ones with nothing unsaved after your yes. Branches and unsaved work will never be touched.

## Nothing is lost

- `update` keeps the old file in `Archive/versions/`.
- `delete` moves the file to `Archive/deleted/`.
- Every line that dreaming or settling removes goes to `Archive/history.md` first.
- `atlas admin undo <date>` puts back what a dreaming run changed.
- With git on, `atlas admin git --log` shows every change over time.

## In industry terms

| Atlas | Common name |
|---|---|
| Strength (new, repeated, strong) | Reinforcement, confidence score |
| Count and "since" date | Access frequency, evidence count |
| Stale lines | Recency decay, time to live (TTL) |
| `#important` | Salience, importance score |
| Source order (you, connector, guess) | Provenance, source trust |
| Merging repeats | Deduplication |
| Similar pairs | Fuzzy matching (word overlap on text, links and tags) |
| Same, replaced, rejected, both | Memory update operations (add, update, delete, no-op) |
| Dreaming | Memory consolidation |
| History, undo and git | Versioning, audit trail |

Most AI memory tools use an AI model and vector embeddings to score and merge memories. Atlas uses plain rules you can read and predict, and leaves judgment to the AI in your session and to you.

See also: [Upkeep and dreaming](../guides/upkeep.md) and [Writing good memory](../guides/memory-lines.md).
