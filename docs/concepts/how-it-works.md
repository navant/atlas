# How Atlas works

Atlas keeps memory as plain Markdown files in a folder you choose, and keeps a small search index on each computer.

![Your AI tools talk to Atlas on your machine over MCP. Atlas reads and writes your Markdown memory folder and keeps a local search index. Obsidian can open the same files.](../images/architecture.svg)

## Five ideas

1. **Files are the truth.** Your memory is Markdown. Open it in any editor or in Obsidian. The search index, `atlas.db`, is only a cache for speed. Delete it and Atlas rebuilds it from the files. It is never synced.
2. **Your tools stay the truth for events.** Atlas does not copy your mail, chat or meetings. It keeps the few lines worth remembering, each with a pointer back to where it came from (`src: mail:M12`).
3. **Key facts only.** Decisions, facts that will matter in a month, preferences and rules. Not every message, and not a diary.
4. **Nothing old is lost.** Replacing a file keeps the old version. Deleting a file moves it to the archive. Cleanup logs every line it removes, and you can undo it.
5. **The checks are in the code.** The secret check, the team guard and version history run in the `atlas` program, so every AI tool and every bot gets them, with or without the Atlas skill.

## The parts

| Part | What it does |
|---|---|
| **Atlas skill** | Tells your AI when to load, search, remember and save, and how to write a good memory line. Ships in the Claude Code plugin and works as a skill in any tool that reads skills. |
| **`atlas` CLI** | Does the work: create, fetch, add, update, delete, search, archive, plus the AI Toolkit and upkeep. |
| **MCP server** (`atlas mcp`) | The same operations as 25 MCP tools, for any AI tool. CLI and MCP call the same code. |
| **Memory folder** | Your Markdown files, in any folder, synced or not. |
| **Local data** | `atlas.db` (search index) and `config.json` (where your memory folder is), on this computer only. |

## Where your data lives

```text
My Memory/                    your folder, can be synced
├── atlas.json                the one settings file
├── templates/                memory, project, area, person, event, topic
├── self/                     you: AGENTS.md, me.md, memory.md, AI-Toolkit/, Archive/
└── workspaces/acme/          AGENTS.md, memory.md, Archive/ (other folders appear when used)

<local app data>/atlas/       this computer only
├── atlas.db                  search index, rebuilt from the files
└── config.json               where your memory folder is
```

A team workspace lives in its own shared folder. A coding workspace lives here like any other, and your code stays where it is. Every file and setting is described in [Files and line format](../reference/file-format.md) and [Configuration](../reference/configuration.md).

## The search index keeps itself current

- Setup indexes everything.
- Every Atlas write reindexes that file.
- Every search first checks which files changed (modified time and size) and reindexes only those, so edits you make in Obsidian or any editor are picked up.
- Every Markdown file is indexed, with or without front matter, tags or links. Tags, links and types just make search sharper.

You can also run `atlas admin index` yourself or on a schedule. It never changes your files.

What the index stores, what a search matches and how results are ordered: [How search works](search.md).

## A day with Atlas

A session loads memory, searches it to answer, saves decisions, and a nightly tidy-up keeps it clean.

![Four steps: atlas fetch at session start, atlas search to answer, atlas add to remember a decision, atlas admin dream overnight.](../images/day.svg)

| When | What happens | Command |
|---|---|---|
| Session start | Your AI loads your rules, profile and memory for the current space | `atlas fetch` |
| You ask about past work | Your AI searches memory, then checks the live source for anything dated and old | `atlas search` |
| You decide something | Your AI saves one line, with a link, source and date | `atlas add` |
| Overnight (if you schedule it) | Dreaming removes repeats, repairs links, moves overflow out | `atlas admin dream` |

At the end of a session your AI asks itself one question: did this session produce a decision, a correction or a preference worth keeping? If yes, it writes one line. If no, it writes nothing.

Next: [Spaces and who sees what](spaces.md).
