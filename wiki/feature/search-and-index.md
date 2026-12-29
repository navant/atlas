# Search and index

`atlas search` always answers from `atlas.db` and says so (`"method": "sqlite"`). There is no ripgrep or file-walk fallback yet (spec 13.5). The schema is on [../04-db-schema.md](../04-db-schema.md).

## Indexing

`index.reindex(conn, root, only=None, force=False)` (`index.py` 185-214):

1. Upserts one `workspaces` row per unit: Self (always listed) plus every workspace in `atlas.json` (`_units` 64-68).
2. With `only=<path>`: finds the unit that holds it and indexes or drops just that file.
3. Without: walks every unit folder (skipping `.atlas` and `.git`, only `*.md`, ignoring `*.atlas-tmp`), indexes changed files, then drops db rows for files that are gone.
4. Resolves every link target (`_resolve_links` 159-182).

A file is "changed" when its `st_mtime_ns` or size differs from the stored row (`_maybe_index` 217-223). `--force` reindexes everything (`atlas admin index --force`, `cli.py` 357-364).

`_index_file` (97-156) reads with `errors="replace"`, parses front matter, then makes one `lines` row per non-blank line after front matter:

- `# Heading` lines: category `heading`, and they set the current section.
- `- ` bullets: parsed by `files.parse_line` (type, markers, tags, links).
- Other prose: category `text`. Markup-only lines are skipped.
- Untyped lines in `AGENTS.md`: category `rule`.
- Under a `## Relations` heading, an untyped line's first word is the link relation (`part_of [[X]]`); every other link is `relates_to`.
- Files under `Archive/` are `archived=1` and their lines are `state='past'`.
- Only current, non-sensitive lines go into `text_fts`.

`index.ensure_fresh` is a full incremental `reindex` (233-234). It runs before every search, status, Map and graph query, so the index catches edits made outside Atlas (Obsidian, a text editor, sync).

## Query

`memory.search` (`memory.py` 1221-1245) validates `--since`/`--before` as `YYYY-MM-DD`, picks the levels the caller may see (`_search_levels` 1206-1211), refreshes the index, then calls `index.query` (241-291).

```mermaid
sequenceDiagram
    participant C as caller
    participant M as memory.search
    participant I as index.query
    participant F as Markdown file
    C->>M: search("acme budget", ws="acme")
    M->>M: levels = ["acme", "me"]
    M->>I: ensure_fresh, then query
    I-->>M: rows ordered by state, date desc
    loop each hit
        M->>F: recheck line_no still equals raw
        alt matches
            M->>M: keep hit
        else changed on disk
            M->>M: force reindex that file, drop hit
        end
    end
    M-->>C: hits, method "sqlite"
```

Filters in `index.query`:

| Option | SQL |
|---|---|
| levels | `l.workspace in (...)` |
| default | `state='current'`; `--past` adds Archive lines |
| default | `sensitive=0`; `--sensitive` includes them |
| `--tag` | the line's own tag or a front matter tag of its file, case-insensitive |
| `--category` | `lower(category)` match |
| `--since`, `--before` | string compare on `date` |
| text | each `\w+` term as an FTS5 prefix phrase (`"term"*`, all terms must match), or for past/sensitive lines `ulike` substring on every term |

Order: current before past, dated before undated, newest date first, then file and line. Default `--limit 50`. Each hit carries `tags`, `links`, `frequency`, `since` and a `strength` (`new`, `repeated`, or `strong` when frequency is 3+ over 30+ days, `files.strength` 285-290).

`index.recheck` (294-301) compares the file's current line at `line_no` with the stored `raw`. A stale hit is dropped and its file force-reindexed, so a search never returns text that is no longer on disk.

## How FTS5 is used

`text_fts` is an inverted index: each word points to the rowids that hold it, and a rowid is a `lines.id`. The query joins back to `lines` for filters and order, and to `tags` and `links` for the details of each hit.

| Line part | Stored in | In `text_fts` |
|---|---|---|
| words, `#tag`, `[[Link]]` | `lines.text` | yes, as plain words |
| `#tag` | `tags` | also as a word |
| `[[Link]]` | `links` | also as a word |
| `[type]` | `lines.category` | no |
| `(src: ref, date)`, `(added date)` | `lines.src`, `date`, `date_kind` | no |
| `(frequency N, since date)` | `lines.frequency`, `since` | no |

- `_fts_query` (237-238) turns `plans monthly` into `"plans"* "monthly"*`. FTS5 reads a space as AND, `*` makes each a prefix match, and the quotes stop `OR`, `NOT` and `NEAR` from acting as operators.
- No stemming: `move` finds "moves", `moved` does not.
- The match is inside `l.id in (select rowid ...)`, so bm25 is not used. Order comes only from state and date. `frequency` reaches the caller as `strength` and does not affect order.
- Sensitive and past lines use `ulike`, a substring test. `ricing` finds "pricing" there, but not in current lines.
- `hits` is still empty, so there is no ranking by use.

The user-facing version is `docs/concepts/search.md`. Change both together.

## Other search modes

`cli._search` (`cli.py` 48-62) allows one of these at a time:

| Mode | Function | What it does |
|---|---|---|
| `--tags` | `memory.tags` 2023-2041 | tag counts from current, non-sensitive lines plus front matter tags of live files |
| `--history` | `memory.show_history` 387-393 | the level's `Archive/history.md`, newest first |
| `--backlinks NAME` | `memory.backlinks` 2044-2069 | lines whose link target is NAME or any title, alias or unique file name of the file NAME identifies (`_name_forms` 2006-2020) |
| `--related NAME [--depth 1..5] [--relation R]` | `memory.related` 2072-2146 | breadth-first walk over link edges (source file title to target), both directions, returns things with distance and the lines that connect them |

`related` loads edges with one SQL query and walks them in Python. Names are made canonical through title, aliases, then unique file stems, so `[[acme]]`, `[[Acme Corp]]` and the file `acme-corp.md` land on one node.

## Link resolution rules

Same in the index (`_resolve_links`), backlinks and related: title or alias first, then file stem only when that stem is unique in the level. Never by folder path. A link needs no target file; unresolved links keep `target_file` NULL and feed dreaming's "missing page" suggestions ([memory-lines.md](memory-lines.md#link-and-tag-hints)).

## Performance notes

- One SQLite connection per command; `memory._reindex` opens and closes its own.
- Freshness is a stat per file per command. AGENTS.md sets a target of search under 100 ms on 5,000 files; no test in `tests/` asserts a timing.

Related: [../04-db-schema.md](../04-db-schema.md), [memory-files-and-levels.md](memory-files-and-levels.md#visibility).
