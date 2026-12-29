# Write path

Every change to memory goes through five functions in `memory.py`: `create_file`, `add`, `update`, `delete`, `archive` (plus `create_folder`). The skill and agents never edit memory files or `atlas.db` directly.

## Shared checks

| Step | Code |
|---|---|
| Resolve root and level; Self must exist when targeted | `_target` 1632-1634 |
| Path stays inside the level (`path_outside_target`) | `_target_path` 730-735 |
| Only `.md`, never inside `.atlas`, never a folder; writes never into `Archive` (`bad_file`) | `_resolve` 1618-1629 |
| Content required (`--text` or stdin) | `_body` 1645-1648, `cli._content` 19-28 |
| Team guard for team levels | `_team_guard` 1663-1688 |
| Secret block and sensitive tagging over the whole text | `_ready` 1651-1653 -> `scan.check_file_text` |
| Atomic write keeping the file's newline style | `files.write_text` (`files.py` 37-43) |
| Reindex | `_reindex` 738-744 |

Order matters: guard first, secret scan second, write third, index last. If the index step fails after the write, the file is still correct and the next command's freshness check reindexes it. With git history on, `_tracked` commits after all of this ([git-history.md](git-history.md)).

## The operations

```mermaid
flowchart TD
    A[add / update / create file] --> G{team level?}
    G -->|yes| TG[team guard: block or tag]
    G -->|no| SC
    TG --> SC[secret scan: block, sensitive words: tag]
    SC --> MF{memory file?}
    MF -->|yes| D[date new lines, repo tag, merge safe repeats, similar lines]
    MF -->|no| W
    D --> W[write file atomically]
    W --> H[history row if update or delete]
    H --> I[reindex atlas.db]
    I --> GH[git commit, only when git history is on]
    GH --> R[result + link_hints + Next]
```

(For `add` the memory-file checks run partly after the write: `_after_add` re-reads the new lines and merges in place.)

### create (file)

`atlas create notes/plan.md [--template T] [--text ...]` calls `create_file` (1733-1777).

- A person, event or topic template with a bare name goes into its `places` folder. Event files get a `YYYY-MM-DD-` prefix (today, unless already present) and the title drops the date (977-990).
- Without a template the file starts with `title`, `type: note`, empty `tags` and `aliases`, and an H1 (992).
- Refuses an existing file with `file_exists`.
- If the new file is a memory file, new lines get dates and similar lines are reported (1000-1004).

`atlas create <dir>/` makes a folder (`create_folder` 1714-1729), never under `Archive` or `.atlas`.

### add

`atlas add <path> --text ...` (1486-1522) appends to an existing file (`file_missing` otherwise; use `create`).

- In a memory file: adds the coding repo tag, dates undated lines `(added <today>)`, then `_after_add` merges a safe repeat or returns `similar` and `tag_hints` per line ([memory-lines.md](memory-lines.md)).
- `--preview` stops before writing and returns what would be saved, merges, similar lines, tag hints and link hints (`_preview` 2226-2255).
- Always returns `link_hints` for names that have a person, event or topic page but no link.

### update

`atlas update <path> --text ...` (1525-1554) replaces the whole file.

1. Guard and scan only look at lines not already in the old file (`old` is passed to `_team_guard`).
2. For memory files, `_restore_counts` keeps a `(frequency N, since date)` marker that the new text dropped from an otherwise unchanged line, and new lines are dated.
3. Identical content returns `status: unchanged` and writes nothing.
4. The old file is copied to `Archive/versions/<path with / as __>-<date>.md` (a `-2`, `-3` suffix if taken, `_unique` 1637-1642).
5. Writes, appends a history row ("file updated, old version in ..."), reindexes, returns similar lines for new lines.

`atlas update --settle OLD --with NEW --as same|replaced|rejected|both` is a different operation, settling two lines ([memory-lines.md](memory-lines.md)). `cli._update` requires all three flags together (`cli.py` 40-45).

### delete

`atlas delete <path>` (1557-1572) moves the file to `Archive/deleted/<same path>` (unique name if taken), writes a history row and reindexes. Top-level fixed files cannot be deleted.

### archive

`atlas archive <folder>` (393-426) moves a whole finished folder to `Archive/<same path>`. Refuses the level itself, anything already in `Archive`, a missing path, a file, `.atlas`, or an existing destination (`bad_archive_path`).

## Archive and history

```
<level>/Archive/
  history.md        one row per removed line or file event
  versions/         old copies from update (and AI-Toolkit/... from ai register --update)
  deleted/          files from delete
  conflicts/        sync conflict copies merged by dreaming
  <folders>/        folders from archive
```

History row format (`files.history_append`, `files.py` 368-377):

```
- <started> to <ended> | <file> | <text> | <reason>
- 2026-12-22 | memory.md | file updated, old version in Archive/versions/memory-2026-12-22.md | updated by user
```

The file is created with front matter `type: history` on first use. `atlas search --history` lists rows newest first (`show_history` 751-757). Reasons that start with `dream` are what `atlas admin undo <date>` reverses; `merged_into`, `superseded_by`, `rejected_for` and `settle_changed_to` are what `undo --line` reverses ([dreaming.md](dreaming.md#undo)).

## Encoding and newlines

`read_text` decodes UTF-8 (BOM allowed) strictly and raises `bad_encoding` for anything else, so a non-UTF-8 file is never rewritten. It returns LF text plus the original newline, and writers put CRLF back when the file had it (`files.py` 19-43).

Related: [memory-files-and-levels.md](memory-files-and-levels.md), [secrets-and-team-guard.md](secrets-and-team-guard.md), [search-and-index.md](search-and-index.md).
