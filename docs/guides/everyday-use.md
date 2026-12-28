# Everyday use

You rarely type commands. Talk to your AI and the Atlas skill does the rest. Prefer a terminal? Every phrase has a command.

## Through your AI

Start with "atlas" when you want to be sure your AI uses it. Say **"atlas help"** any time for the menu.

| To | Say | What happens |
|---|---|---|
| **Remember** | "atlas remember we chose option B" · "remember I like short answers" | One line is added to the right `memory.md` (or your profile), with its source and date |
| **Find** | "what do we know about pricing?" · "atlas find option B" · "atlas related Acme" | Search, answered with file, line and source |
| **Read** | "what does atlas know about me?" | Your profile, rules and memory for the current space |
| **Save an output** | "atlas save this" | A report or plan becomes a page. A PDF, deck or link gets one line pointing to it |
| **Start a page** | "start a project page for the website" · "make a page for Ana Lee" | A page from the matching template. See [People, events and topics](pages.md) |
| **Change a page** | "change the plan to say May" | The file is read, edited and replaced. The old version is kept |
| **Put away** | "remove that page" · "we're done with the website project" | The file moves to `Archive/deleted/`, or the folder to `Archive/`. Both stay searchable as past |
| **Keep it tidy** | "atlas status" · "atlas tidy up" · "atlas undo last cleanup" | Status, dreaming, undo. See [Upkeep](upkeep.md) |
| **Share** | "atlas tell the team the kickoff moved" | One line to the team workspace, after the team guard. See [Teams](teams.md) |
| **Switch tools** | "atlas port my setup to Codex" · "atlas import my memory" | See [Switch AI tools](switch-tools.md) |

!!! tip "Confirm before saving"
    When a new line names a person, event or topic that has a page, or could use a tag you already use, your AI first shows the line with the suggested links and tags ("Suggested: [[Ana Lee]], #pricing. Add these?") and saves after you say yes. With nothing to suggest, it saves at once. Say "just save it" to skip the question.

## From the terminal

Seven everyday commands. Add `--ws <name>` to pick a space and `--json` for structured output. Content for `create`, `add` and `update` comes from `--text`, or from standard input if you leave `--text` out.

### create

Makes a workspace, a folder or a file. What you give it decides which.

```bash
atlas create acme                                   # workspace
atlas create Projects/website/ --ws acme            # folder (ends in /)
atlas create Projects/website/plan.md --ws acme \
  --template project --text "- [decision] Launch in May. (src: meeting:K12, 2026-12-20)"
```

A new file starts from the template you name, or from a plain header with a title. It fails if the file already exists.

### fetch

Reads a file. With no path it returns what an AI reads at session start: the rules, profile and memory for the space, a short map of reference files, and your AI Toolkit.

```bash
atlas fetch --ws acme
atlas fetch Projects/website/plan.md --ws acme
```

### add

Appends to a file that exists. The secret check runs first.

```bash
atlas add memory.md --ws acme --text "- [preference] Short answers with tables. (src: user, 2026-12-23)"
atlas add memory.md --ws acme --preview --text "..."   # show suggested links and tags, write nothing
```

### update

Replaces a whole file. The old version goes to `Archive/versions/` and a row goes to `Archive/history.md`.

```bash
atlas update Projects/website/plan.md --ws acme --text "<the full new content>"
```

`update --settle` resolves two similar memory lines. See [Writing good memory](memory-lines.md#one-line-per-memory).

### delete

Moves a file to `Archive/deleted/`. `AGENTS.md`, `CLAUDE.md`, `memory.md` and `me.md` cannot be deleted.

```bash
atlas delete Projects/old-idea.md --ws acme
```

### search

Finds lines across the spaces you can see.

```bash
atlas search "launch" --ws acme
atlas search "launch" --past                 # also old versions, deleted files and the archive
atlas search --tag budget --category decision
atlas search "launch" --since 2026-11-01     # only lines dated on or after that day
atlas search --history                       # recent updates, deletes and archives
atlas search --backlinks "Website"           # everything that links to Website
atlas search --related "Acme"                # things linked to Acme, and their links
```

### archive

Moves a finished folder into `Archive/`. It stays searchable with `--past`.

```bash
atlas archive Projects/website --ws acme
```

Every flag of every command: [CLI reference](../reference/cli.md).

## Next-step hints

After each action Atlas returns one suggested next step (`next` in JSON output), and your AI offers it. For example, after creating a team workspace it suggests pairing it with your personal one.
