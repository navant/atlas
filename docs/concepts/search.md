# How search works

Atlas keeps a search index in one SQLite file, `atlas.db`, on each computer. It is a copy made for speed. Your Markdown files stay the truth, and Atlas can rebuild the index from them at any time.

## From a line to the index

Take this memory line:

```markdown
- [decision] Café pricing moves to monthly plans #pricing [[Acme]] (src: user, 2026-12-20) (frequency 2, since 2026-12-01)
```

Atlas reads it once and stores each part in its own place:

| Part of the line | Stored as | How you use it |
|---|---|---|
| `[decision]` | Type | `--category decision` |
| `Café pricing moves to monthly plans #pricing [[Acme]]` | Text, and the full-text index | `atlas search "pricing"` |
| `#pricing` | Tag | `--tag pricing`, and counts in `--tags` |
| `[[Acme]]` | Link | `--backlinks "Acme"`, `--related "Acme"` |
| `src: user` | Source | Shown with each result |
| `2026-12-20` | Date | `--since`, `--before`, and the order of results |
| `frequency 2, since 2026-12-01` | Count and first date | Shown with each result, and used for `strength` |

It also stores the file, the line number and the space, so every answer can point to its line. Tags in a file's front matter count for every line in that file.

All of this is indexed for every Markdown file, not only `memory.md`. Headings and plain sentences are indexed too.

## What FTS5 does

FTS5 is the full-text search built into SQLite. Without it, finding a word means reading every line. FTS5 works like the index at the back of a book: it keeps a list of words, each with the lines that hold it.

| Word | Lines |
|---|---|
| `cafe` | 17 |
| `monthly` | 17 |
| `pricing` | 17, 18 |

To answer `pricing monthly`, FTS5 looks up both words and keeps the lines found under both: line 17. Atlas then uses the other tables to apply your filters and add the tags, links, date and frequency.

## What matches

| You search | Finds | Why |
|---|---|---|
| `cafe` | Café | Capitals and accents are ignored |
| `pric` | pricing | A word matches from its start |
| `ricing` | nothing | The middle of a word does not match |
| `move` | moves | "moves" starts with "move" |
| `moved` | not "moves" | Word forms are not linked. Search the shorter form |
| `plans monthly` | monthly plans | Every word must be there, in any order |
| `monthly OR weekly` | lines with all three words | `OR` is a plain word here, not a command |

The type, source and date are not part of the searchable text. Searching `user` or `2026` does not find a line because of its source or date. Use `--category`, `--since` and `--before`.

`atlas search "#pricing"` is a word search, so it also finds lines that only mention pricing. `--tag pricing` finds only tagged lines.

## The order of results

1. Current lines come before archived ones.
2. Dated lines come before undated ones.
3. The newest date comes first.

Atlas does not rank by how well a line matches, or by frequency. The newest line is most often the one that is true now.

Frequency is shown as `strength` in the JSON result, so your AI can weigh it:

| Strength | Meaning |
|---|---|
| `new` | Seen once |
| `repeated` | Seen two or more times |
| `strong` | Seen three or more times, over 30 days or longer |

## Sensitive and archived lines

Lines tagged `[sensitive]` and lines in `Archive/` are left out of the full-text index. They appear only with `--sensitive` or `--past`. Atlas then compares the text directly, so for these lines the middle of a word matches too.

## Staying in step with your files

- Every Atlas write updates the index for that file.
- Every search first checks each file's modified time and size, and reindexes only the files that changed. Edits made in Obsidian or any editor are picked up this way.
- Before a result is returned, Atlas checks that the line is still in the file.
- When a new version of Atlas stores more details, the old index is dropped and rebuilt once, on the next command. This happened in 0.3.0, which added frequency, first date and kind of date.

If results look wrong, run `atlas admin index --force`. Deleting `atlas.db` is safe too.

Next: [every search flag](../reference/cli.md#search), or [writing good memory](../guides/memory-lines.md).
