---
name: atlas
description: >
  Context engine. Shared long-term memory for all AI tools, in local Markdown with a
  SQLite index. Trigger on: "set up my context", "set up atlas", "new workspace",
  "remember that", "record decision", "what do we know about", "search atlas",
  "what is related to", "atlas status", "store this secret", "undo last cleanup".
allowed-tools: Bash(atlas *), Read
---

# Atlas

Atlas is one shared memory for every AI tool the user works with. Memory is plain Markdown on the user's disk. A local SQLite index (`atlas.db`) makes search fast. You reach both only through the `atlas` CLI, or through the matching MCP tool (`atlas_search`, `atlas_remember`, and so on). Add `--json` to any CLI call to get short structured output.

Full command list: `references/commands.md`. Line, tag, link and source formats: `references/formats.md`. Read the format file before you write anything.

## First run

Run this before anything else in a new conversation:

1. Run `atlas admin status --json`.
2. Not set up (error or no root): ask the user for one folder, and only that. Any synced folder works. Then run `atlas create --root <dir>`. Do not ask about workspaces, bots, or anything else yet.
3. Show the menu below once, in one short block, then carry on with what the user originally asked.
4. Folder missing (status reports the root is gone): ask for the new location, then run `atlas create --root <new dir>`.
5. Ready: carry on.

Menu to show once after setup:

- Remember something: "remember that ..."
- Find something: "what do we know about ..."
- See connections: "what is related to ..."
- Add a workspace: "new workspace <name>"
- Store a secret: "store this secret"
- Check health: "atlas status"
- Undo a cleanup: "undo last cleanup"

## Session start

1. Run `atlas fetch --ws <name> --json`. Use the workspace name the user or the tool configuration gives you. With no name, Atlas uses `ATLAS_WORKSPACE`, else Self.
2. Follow the `AGENTS.md` text it returns. Self rules apply everywhere. The workspace rules win if they conflict.
3. Use `me.md` and `memory.md` from the same result as background. Do not read other files unless a question needs them.

## Flows

Each flow is one or two CLI calls. Add `--ws <name>` when the work belongs to one workspace.

| The user says | You run |
|---|---|
| "Set up my context" | `atlas admin status --json`, then `atlas create --root <dir>` |
| "New workspace alpha" | `atlas create alpha --bot bot-alpha` (add `--type team --path <dir>` for a team workspace) |
| "Remember that we chose option B" | `atlas add "[decision] Chose option B. #topic [[Thing]]" --src <ref> --ws alpha` |
| "What do we know about pricing" | `atlas search "pricing" --ws alpha --json`, then `atlas search "pricing" --ws alpha --past --json` if nothing fits |
| "What is related to Initiative one" | `atlas search --related "Initiative one" --depth 1 --json`, or `atlas search --backlinks "Initiative one" --json` for who links to it |
| A newer source changes a fact | `atlas update "<old text>" "<new line>" --src <ref> --ws alpha` |
| "Forget that" | `atlas delete "<text that identifies one line>" --ws alpha` |
| "Record decision X" | `atlas add "[decision] X ..." --src <ref> --ws alpha` |
| "Store this secret" | Ask for a short name. Tell the user to run `atlas admin secret set <name>` in their own terminal (it prompts for the value). Never ask them to paste the value into chat, and never pass it with `--value`. Put only `secret:<name>` in memory. |
| "Atlas status" | `atlas admin status --json` and report workspaces, sizes, problems |
| "Undo last cleanup" | `atlas admin undo <date>` (the date of the dreaming run to reverse) |
| "Archive a finished initiative" | `atlas archive <folder> --ws alpha` |
| "What did we replace" | `atlas search --history --ws alpha` |

Search answers are short: file, line, text, source, date. Read those lines, not whole files. If a hit looks stale, apply the connector-first rule below.

If a command fails, read the `error` and `message` fields, fix the cause (for example a wrong workspace name), and retry once. Do not work around an error by editing files.

## Session end

Ask yourself one question: "Did this session produce a decision, a correction, or a preference that meets the bar?" If yes, write it with `atlas add`. If no, write nothing.

| What happened | Where it goes | Exact line |
|---|---|---|
| A decision was made | `memory.md` | `- [decision] ... (src: <ref or session>, <date>)` |
| The user corrected you, or was frustrated by the same mistake twice | `AGENTS.md` of that level, with `--file AGENTS.md` | `- Never <thing>. (learned <date>)` or `- Always <thing>. (learned <date>)` |
| The user stated how they like things done | `me.md`, with `--file me.md` in Self | `- [preference] ...` |
| A method failed and was fixed | That skill's `SKILL.md`, under `## Gotchas` | `- <what goes wrong> -> <what to do>` |
| Anything else | Not stored | nothing |

Store the lesson, never the emotion. A rule or preference that replaces an older one goes through `atlas update`, so the old line lands in `history.md`.

## Rules

- **The memory bar.** Write a line only if a decision was made, or a fact will matter in a month and is not quick to find in a connector, or the user says "remember this". Otherwise write nothing. No daily notes, no page per thing.
- **Connector first.** Memory supplements mail, chat, meetings, files, tickets and calendar. Before you answer about a date or a status from a memory line older than 7 days, check the live connector. The limit is 90 days for roles and people. If the connector disagrees, the connector wins: run `atlas update` with the new fact and its source.
- **Ledger.** Before you read a connector item, run `atlas admin seen <ref> --json`. If it was read and is unchanged, use the stored summary and skip the read. After you read an item, run `atlas admin record <ref> --summary "<one line>"`. Refs look like `mail:<id>`, `chat:<channel>/<ts>`, `meeting:<id>`, `file:<id>`, `ticket:<key>`, `cal:<id>`.
- **Never write secrets.** API keys, tokens, passwords, private keys, connection strings, card numbers and government IDs never go into any file or any command argument that writes memory. Store them with `atlas admin secret set <name>` and write only `secret:<name>`. If `atlas add` blocks a write, follow its message.
- **Sensitive content.** Pay, health, personal contact details, HR, legal and confidential figures may be written, but carry the `[sensitive]` tag. Never copy them into Self or into a team workspace.
- **Always give a source.** Pass `--src <ref>` on `add` and `update` whenever you have one.
- **Links and tags.** Add `#tags` and `[[Links]]` that fit, as in `references/formats.md`. A link does not need a page.
- **Never open `atlas.db` or edit memory files by hand.** Every read and write goes through the `atlas` CLI or the same MCP tool, so files, index, history and scan stay in step. Reading a file the CLI pointed you to is fine.
- **Nothing old is deleted.** Replaced and forgotten lines go to `Archive/history.md`. Use `atlas update` or `atlas delete`, never a manual delete.
- **Workspaces stay apart.** A workspace may use Self. It never reads or links another workspace.

## Gotchas

<!-- Empty on purpose. Real use fills this in: <what goes wrong> -> <what to do>. -->
