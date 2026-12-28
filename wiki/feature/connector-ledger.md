# Connector ledger

Connectors (mail, chat, meetings, files, tickets, calendar) are the truth for events. Memory only supplements them, and Atlas has no connector code. When several bots or sessions share a workspace, the ledger stops them from reading and saving the same connector item twice. Code: `memory.ledger`, `memory.py` lines 1748-1785. CLI: `atlas admin ledger`.

## File

One per level, at `<level>/.atlas/ledger.md`:

```
# Connector items already read

- mail:M1 2026-12-22 acme-bot
- chat:C042/1734870000.1234 2026-12-22 ana
```

One line per item: `- <ref> <date> <by>`. `_ledger_rows` (1751-1758) parses lines that start with `- ` and have at least three fields; the first row for a ref wins.

`.atlas/` is skipped by the indexer and by dreaming, so the ledger is not searchable and never tidied. It is a plain Markdown file in the synced memory folder, so every machine sees it.

## Command

```
atlas admin ledger mail:M1 mail:M2 [--record] [--by acme-bot] [--ws acme]
```

```mermaid
sequenceDiagram
    participant B as Bot
    participant L as atlas admin ledger
    participant F as .atlas/ledger.md
    B->>L: ledger mail:M1 mail:M2
    L->>F: read rows
    L-->>B: new [mail:M2], seen [mail:M1 (date, by)]
    B->>B: read mail:M2 from the connector, save key facts with (src: mail:M2, date)
    B->>L: ledger mail:M2 --record
    L->>F: append "- mail:M2 <today> <by>"
```

- Refs must match `^[a-z][a-z0-9_-]*:\S{1,200}$` (`_REF`, line 1748), for example `mail:<id>`, `chat:<channel>/<ts>`, `meeting:`, `file:`, `ticket:`, `cal:`. Duplicates in one call are collapsed. A bad ref raises `bad_arguments`.
- Refs are secret-checked; a ref that looks like a secret raises `secret_detected` (1769-1770).
- Without `--record` nothing is written: the result splits refs into `new` and `seen`.
- With `--record`, new refs are appended with today's date and `by`: `--by`, else the workspace's `bot` setting, else `unknown` (whitespace turned into `-`). The header is written when the file is created.
- The write is a direct append, not through the file-then-index path, because the ledger is never indexed.

## How it fits the memory rules

The source of a memory line read from a connector is the same ref: `(src: mail:M1, 2026-12-22)` ([memory-lines.md](memory-lines.md)). `files.real_source` treats any `<connector>:<id>` as a real source, which ranks it above `inferred` when merging repeats. A repeat from the same connector item on a later day does not raise the frequency count (`files.merge_lines`, `files.py` 258-259).

Tests: `tests/test_memory.py` (ledger tests); the skill's connector flow is checked by `tests/test_skill.py::test_reading_connectors_checks_and_records_the_ledger`.
