# atlas.db schema

`atlas.db` is a SQLite cache at `<local data dir>/atlas.db` (`index.py` lines 43-47). It is never synced and holds no secrets. Deleting it changes nothing but speed: the next command rebuilds it from the Markdown files. All DDL is the `SCHEMA` string in `skills/atlas/scripts/atlas_cli/index.py` lines 16-36.

## Migration strategy

There are no migrations. `SCHEMA_VERSION = 2` (line 38) is stored in `pragma user_version`. On connect, if the stored version is lower, every table is dropped and recreated, then the files are reindexed on the next freshness check (lines 49-55). Version 2 came with 0.3.0 and added `frequency`, `since` and `date_kind` to `lines`. To change the schema: edit `SCHEMA`, bump `SCHEMA_VERSION`, and update the insert in `_index_file`.

`connect()` also registers a SQL function `ulike(text, term)`: case-insensitive substring test used for past and sensitive lines, which are not in FTS (line 48).

## Tables

### workspaces

| Column | Type | Notes |
|---|---|---|
| name | TEXT PRIMARY KEY | `self` or the workspace name |
| type | TEXT | `self`, `personal` or `team` |
| path | TEXT | absolute folder |
| bot | TEXT | from `atlas.json` |
| last_indexed | REAL | `time.time()` of the last reindex |

Written with `insert or replace` on every `reindex` (lines 185-214).

### files

| Column | Type | Notes |
|---|---|---|
| path | TEXT PRIMARY KEY | absolute file path |
| workspace | TEXT | level: `self`, `me` (only `self/me.md`), `<name>`, or `team:<name>` |
| title | TEXT | front matter `title`, else file stem |
| type | TEXT | front matter `type`, else `note` |
| aliases | TEXT | JSON array |
| modified | INTEGER | `st_mtime_ns`, used with `size` for freshness |
| size | INTEGER | bytes |
| hash | TEXT | sha256 of the raw bytes (stored, not used for freshness) |
| archived | INTEGER | 1 when the first path part under the level is `Archive` |
| sensitive | INTEGER | front matter `sensitive: true/yes/on` |
| description | TEXT | front matter `description`, used by the session-start Map |

### lines

| Column | Type | Notes |
|---|---|---|
| id | INTEGER PRIMARY KEY | rowid, also the `text_fts` rowid |
| file | TEXT | `files.path` |
| workspace | TEXT | level, as in `files` |
| category | TEXT | `[type]` of the line; `heading` for `#` headings; `text` for prose lines; `rule` for untyped lines in `AGENTS.md` |
| text | TEXT | line text without markers |
| date | TEXT | from `(src: ..., date)`, else `(learned date)`, else `(added date)` |
| src | TEXT | source ref (`user`, `inferred`, `mail:M1`, ...) |
| state | TEXT | `current`, or `past` for files under `Archive` |
| sensitive | INTEGER | line has `[sensitive]` or file is sensitive |
| line_no | INTEGER | 1-based |
| raw | TEXT | the full line as written, used by `recheck` |
| frequency | INTEGER | from `(frequency N, since date)` |
| since | TEXT | first date of a repeated memory |
| date_kind | TEXT | `src`, `learned` or `added` |

Indexes: `lines_file(file)`, `lines_ws(workspace, state)`.

Every non-blank line after front matter becomes a row, not only bullets. Lines that are only markup (`---`, table rules, `#` comments) are skipped by `_NOT_PROSE` (line 40, used at 136).

### tags

| Column | Type | Notes |
|---|---|---|
| tag | TEXT | without `#` |
| file | TEXT | `files.path` |
| line_id | INTEGER | `lines.id`, or NULL for a front matter tag |

Indexes: `tags_tag(tag)`, `tags_file(file)`.

### links

| Column | Type | Notes |
|---|---|---|
| from_file | TEXT | `files.path` |
| from_line | INTEGER | `lines.line_no` |
| relation | TEXT | `relates_to`, or the first word of an untyped line under `## Relations` (for example `part_of`) |
| target_name | TEXT | the name inside `[[...]]`, before `#` or `|` |
| target_file | TEXT | resolved path, NULL when no page exists |
| workspace | TEXT | level of the source file |

Indexes: `links_from(from_file)`, `links_target(target_name)`. `target_file` is filled by `_resolve_links` after each reindex (lines 159-182): title or alias first, then a unique file stem, all within the same level. `[[me]]` resolves to `self/me.md`.

### text_fts

`CREATE VIRTUAL TABLE text_fts USING fts5(text)`. One row per line, rowid equal to `lines.id`. Only `current`, non-sensitive lines are inserted (line 148). Past and sensitive lines are found with `ulike` instead. `text` is `Line.text`: tags and links stay in it, while type, source, date and frequency do not. The tokenizer is the FTS5 default, `unicode61` (case and accents folded, no stemming). See [feature/search-and-index.md](feature/search-and-index.md#how-fts5-is-used).

### hits

`line_id INTEGER, used_at REAL`. Created but never written. Reserved for ranking by use (spec 13.5, "Usage ranking").

## Relationships

```mermaid
erDiagram
    WORKSPACES ||--o{ FILES : "level (by name)"
    FILES ||--o{ LINES : "file = path"
    FILES ||--o{ TAGS : "file = path"
    LINES ||--o{ TAGS : "line_id = id (NULL for front matter)"
    LINES ||--|| TEXT_FTS : "rowid = id (current, not sensitive)"
    FILES ||--o{ LINKS : "from_file = path"
    LINES ||--o{ LINKS : "from_line = line_no"
    LINKS }o--o| FILES : "target_file = path"
    LINES ||--o{ HITS : "line_id (unused)"
```

There are no SQL foreign keys. `_drop_file` deletes a file's rows from `text_fts`, `lines`, `tags`, `links` and `files` by hand (lines 87-94).

## Level values

The `workspace` column is how visibility is enforced in queries. `index.level_for` gives `team:<name>` for a team and the plain name otherwise (lines 60-61). `self/me.md` is stored as level `me`, so a workspace can see `me.md` without seeing the rest of Self (line 106-107). The level list for a search comes from `memory._search_levels` (`memory.py` 1571-1576). See [feature/memory-files-and-levels.md](feature/memory-files-and-levels.md) and [feature/search-and-index.md](feature/search-and-index.md).
