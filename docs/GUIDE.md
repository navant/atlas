# Atlas: product and usage guide

Atlas gives all your AI tools one shared, long-term memory. The memory is plain Markdown files in a folder you choose. A small local index makes search fast. Your AI reads it at the start of a session and writes to it when something is worth keeping.

This guide covers what Atlas is, how to set it up, and how to use it day to day, through your AI or from the terminal.

## 1. What Atlas is, in one minute

- **One memory for every AI tool.** Claude, Claude Code, Cursor and any tool that speaks MCP read and write the same files.
- **Plain Markdown on your disk.** Open the files in any editor or in Obsidian. Nothing is locked in a database or a cloud service.
- **Key facts only.** Decisions, facts that will matter in a month, your preferences and rules. Not every message, not a diary.
- **Nothing old is lost.** Replacing a file keeps the old version. Deleting a file moves it to the archive. Cleanup logs every line it removes, and you can undo it.
- **Private by default.** Secrets (keys, tokens, passwords) are never written. Sensitive lines are tagged and kept out of normal search.

What Atlas is not: it does not copy your mail, chat or meetings. Those stay where they are and remain the source of truth for events. Atlas keeps the few lines worth remembering, each with a pointer back to where it came from.

## 2. How it works

```
your memory folder (any synced folder)         your machine only
+-- atlas.json        settings                 atlas.db   search index, rebuilt from files
+-- templates\        note templates           config.json  where your memory folder is
+-- self\             Self: you
+-- workspaces\       personal workspaces
team folders on shared drives                  
```

- **Files are the truth.** `atlas.db` is only a cache for speed. Delete it and Atlas rebuilds it from the files on the next search. It is never synced.
- **The index keeps itself current.** Setup indexes everything. Every Atlas write reindexes that file. Every search first checks which files changed (modified time and size) and reindexes only those, so edits made in Obsidian or any editor are picked up. You can also run `atlas admin index` yourself or on a schedule (see section 11). `admin` is only a group name for upkeep commands, not a permission.
- **Every Markdown file is indexed**, with or without front matter, tags or links. Headings, bullet lines and plain prose are all searchable. Tags, links and categories just make search sharper.

### Inside Atlas

<img alt="Your AI tools talk to Atlas on your machine over MCP. Atlas reads and writes your Markdown memory folder and keeps a local search index. Obsidian can open the same files." src="images/architecture.svg" width="100%">

### Who sees what

<img alt="Each workspace sees your me.md from Self. A team workspace sees only AGENTS.md and the AI Toolkit from Self. When you say tell the team, a guard checks the line before it reaches the team workspace." src="images/visibility.svg" width="100%">

### A day with Atlas

<img alt="Four steps: atlas fetch at session start, atlas search to answer, atlas add to remember a decision, atlas admin dream overnight." src="images/day.svg" width="100%">

### Three levels

<img alt="Three levels. Self: who you are and rules for every AI, in self/. Workspace: decisions and facts for one client, project or bot, in workspaces/acme/. Team workspace: what the whole team should know, in a shared folder, written only when you say so." src="images/levels.svg" width="100%">

| Level | What it is for | Who sees it |
|---|---|---|
| **Self** | You: your profile (`me.md`), your rules for every AI (`AGENTS.md`), your own memory | Only you. Workspaces read `me.md`, `AGENTS.md` and `AI-Toolkit\` from it, never your `memory.md`. |
| **Personal workspace** | One area of work, usually one per AI assistant or project | You and that workspace's AI. It also sees your `me.md`. |
| **Team workspace** | Shared work, in a folder on a shared drive | Every member's AI. It sees only itself plus your `AGENTS.md` and `AI-Toolkit\`. Never your `me.md` or `memory.md`. |

Visibility only goes downward. Nothing from Self or a personal workspace is ever written into a team workspace.

## 3. Install

You need Python 3.10 or newer. Atlas uses only the Python standard library.

**As a Claude plugin (recommended).** Add this repository as a plugin in Claude. The skill and the MCP server run the code from inside the plugin (`skills/atlas/scripts/atlas.py`), so there is nothing else to install. Then say "set up atlas".

**As a command in your terminal.** Use the installer, or the package tool you already have. None of them needs git:

```
curl -LsSf https://raw.githubusercontent.com/navant/atlas/main/install.py | python3 -   # installer, latest release, needs Python 3.10+
uv tool install atlas-context                                                           # uv, from PyPI
pipx install atlas-context                                                              # pipx, from PyPI
python3 -m pip install --user atlas-context                                             # plain pip
```

The package on PyPI is `atlas-context`; the command is `atlas`. For unreleased changes from `main`, add `--main` to the installer (`python3 - --main`), or install `https://github.com/navant/atlas/archive/refs/heads/main.zip` instead of `atlas-context`.

This gives you the `atlas` command. If your shell cannot find it, run `uv tool update-shell` or `pipx ensurepath`. Desktop apps and schedulers often start with a short `PATH`, so give them the full path that `command -v atlas` prints. It runs the same code as the plugin. To register Atlas in Claude Code, Cursor, VS Code, Windsurf, Codex or Gemini, follow the steps for your tool in the README. Without installing, you can run any command as `python3 skills/atlas/scripts/atlas.py <command>` (`python` on Windows).

## 4. First run

Through your AI: say "set up atlas". It asks for one folder, nothing else, and sets everything up.

From the terminal:

```
atlas create --root "<your memory folder>"
atlas create alpha --bot claude-code
```

The first line creates your memory folder, Self, the settings file, the templates and the index. Any folder works. A synced folder (OneDrive, Dropbox, iCloud) gives you the same memory on every machine. The second line creates a personal workspace called `alpha`.

Only want a workspace, a coding workspace or a team, nothing about you? Set it up in one line. No `self/` folder is made and nothing personal is asked:

```
atlas create web --root "<your memory folder>" --coding --repo ~/code/web
atlas create acme-team --root "<your memory folder>" --type team --path "<shared folder>"
```

Without Self, search, status, tidy-up and the index work as usual. A save or read aimed at Self is refused with a clear message: name the workspace (`--ws`), work inside a linked repo, or set `ATLAS_WORKSPACE`. `atlas create self` adds Self later.

Two files hold the most useful context:

- `self\me.md`: who you are, your role, how you like answers.
- `self\AGENTS.md`: rules every AI should follow ("Always answer in tables", "Never email clients directly").

Through your AI you don't type these. Right after setup the skill runs `atlas admin init`, which reads what Claude Code, Codex, Gemini CLI, opencode and Windsurf already know about you (secrets removed, nothing written). It drafts both files, shows them to you, and saves them only after you say yes. If none of those tools has anything, it asks a few short questions instead. A new workspace works the same way: it asks what the workspace is for and whether a folder holds notes for it (`--from <folder>`), then drafts that workspace's `AGENTS.md` and `memory.md` for you to confirm.

## 5. Your memory folder

After setup and one workspace:

```
My Memory\
+-- atlas.json                 the one settings file
+-- templates\                 memory.md, project.md, area.md, person.md, event.md, topic.md
+-- self\
|   +-- AGENTS.md  CLAUDE.md  me.md  memory.md
|   +-- Archive\history.md
|   +-- Projects\  Outputs\  AI-Toolkit\     appear when something goes in them
+-- workspaces\alpha\
    +-- AGENTS.md  CLAUDE.md  memory.md
    +-- Archive\history.md
```

| Item | Purpose |
|---|---|
| `memory.md` | Key facts and decisions for that level. Kept under 150 lines by dreaming. |
| `AGENTS.md` | Rules for the AI working in that level. `CLAUDE.md` just points to it. |
| `me.md` | Facts about you. Only in Self. |
| `Projects\` `Outputs\` | Your own notes and what your AI made for you (reports, plans, links to decks). Not created up front: a folder appears the first time something goes in it. Use any folders you like. |
| `AI-Toolkit\<kind>\<name>\` | Skills, rules, commands, hooks, MCP servers and evals shared between AI tools, one subfolder per tool convention. Self's are visible to every workspace. See section 16. |
| `Archive\` | Finished folders, old versions (`versions\`), deleted files (`deleted\`) and `history.md`. Managed by Atlas. |
| `.atlas\` | Atlas's own lock file. Leave it alone. |

### atlas.json: the one settings file

```json
{
  "folders": ["Projects", "Outputs"],
  "limits": {"memory.md": 150, "brief.md": 30, "me.md": 80},
  "places": {"person": "People", "event": "Events", "topic": "Topics"},
  "self": {"sensitive_words": []},
  "workspaces": [
    {"name": "alpha", "type": "personal", "path": "workspaces/alpha", "bot": "claude-code",
     "reads_self": ["me.md"], "sensitive_words": ["salary", "margin"]}
  ]
}
```

- `folders`: where things go, in your own names. Your AI follows it when it saves: project notes in the first, outputs ("save this") in the one named like Outputs. Nothing is created up front. `atlas create alpha --folders "Clients,Outputs"` makes folders right away if you want them. Dreaming removes empty folders Atlas made (`atlas admin undo <date>` brings them back).
- `limits`: the most lines a file may hold before dreaming moves the overflow out. These are also the only files dreaming changes.
- `places`: where person, event and topic pages go (see People, events and topics below). A workspace entry can carry its own `places`; a team workspace sets it in its `workspace.json`. Each key you leave out keeps its default.
- `dream_scope`: leave it out to keep dreaming to the files in `limits`. Set `"all"` to let it tidy every Markdown note.
- `sensitive_words`: lines that mention these words get the `[sensitive]` tag automatically.
- `reads_self`: set to `[]` to stop a workspace's AI from seeing your `me.md`.

### Templates

`templates\` holds one starting file per note type: `memory.md`, `project.md`, `area.md`, `person.md` and `event.md`. Edit them to change what a new note contains. `{{title}}` becomes the file's name and `{{name}}` the workspace's name. The templates folder is never searched.

## 6. Everyday use through your AI

You rarely type commands. Talk to your AI and the Atlas skill does the rest.

| You say | What happens |
|---|---|
| "Remember that we chose option B" | One line is appended to `memory.md` with its source and date |
| "What do we know about pricing?" | Search, answered with file, line and source |
| "Start a project page for the website" | `Projects\website.md` is created from the project template |
| "Change the plan to say May" | The file is read, edited and replaced. The old version is kept. |
| "Remove that page" | The file moves to `Archive\deleted\` |
| "We're done with the website project" | The folder moves to `Archive\` and stays searchable as past |
| "New workspace for client X" | A workspace is created with its folders |
| "Undo last cleanup" | Lines removed by the last dreaming run are put back |

At the end of a session the AI asks itself one question: did this session produce a decision, a correction or a preference worth keeping? If yes, it writes one line. If no, it writes nothing.

### Coding workspaces

A coding workspace keeps what the code cannot tell you: decisions and why, conventions, gotchas and owners. The code itself is read through [CodeGraph](https://github.com/colbymchenry/codegraph) when the repo has a `.codegraph/` folder.

```
atlas create web --coding --repo ~/code/web       a new one
atlas admin repo ~/code/web --ws web              link code to an existing workspace
```

Its `AGENTS.md` tells every AI: CodeGraph first for code questions, never store code, never run `codegraph init` (indexing is your call). In linked code it is the default workspace, so "remember this" goes there. `atlas fetch` lists each repo and whether CodeGraph has indexed it.

### Load a level at session start (opt in)

A hook is a command Claude Code runs on its own. The Atlas hook runs when a session starts or resumes, and after `/clear` or a compact, and hands Claude one level's rules and memory (Self, a workspace or a team), so it starts already knowing them. It only reads: nothing goes over the network, nothing is written, it prints nothing when no level applies, and it never stops a session. Each session then starts with that level's text (its rules, `memory.md` of at most 150 lines, your profile and a short guide), so load the level you use most.

Atlas adds no hooks on its own. Ask your AI for "the Atlas hook for <level>". It runs:

```
atlas admin hook --show --ws web [--folder <dir>]
```

That writes nothing. It shows the command the hook runs and where it would go: `<folder>/.claude/settings.local.json` for one folder, each linked repo for a coding workspace, otherwise `~/.claude/settings.json` for every session. Your AI adds it there only after you say yes. Remove the entry (or say "remove the Atlas hook") to turn it off.

Install the `atlas` command first (section 3). If it is not on your PATH, the hook points into the plugin's own folder, which can move when the plugin updates, and `--show` returns a `warning` saying so. Other tools have no Atlas hook yet: the rules in their instructions file (`atlas fetch` at session start) do the same job.

## 7. Everyday use from the terminal

Seven everyday commands. Add `--ws <name>` to pick a workspace (default: the `ATLAS_WORKSPACE` setting, otherwise Self). Add `--json` for structured output.

**create** makes a workspace, a folder or a file. What you give it decides which.

```
atlas create client-x                                   workspace
atlas create Projects/website/ --ws alpha               folder (ends in /)
atlas create Projects/website/plan.md --ws alpha \
       --template project --text "- [decision] Launch in May. (src: meeting:K12, 2026-12-20)"
                                                        file (ends in .md)
```

A new file starts from the template you name, or from a plain header with a title. It fails if the file already exists.

**fetch** reads a file. With no path it returns what an AI reads at session start: your `AGENTS.md`, the workspace's `AGENTS.md`, `me.md`, `memory.md` and the list of skills.

```
atlas fetch Projects/website/plan.md --ws alpha
atlas fetch --ws alpha
```

**add** appends to a file that exists.

```
atlas add memory.md --ws alpha --text "- [preference] Short answers with tables. (src: user, 2026-12-23)"
```

**update** replaces a whole file. The old version goes to `Archive\versions\` and a row goes to `history.md`.

```
atlas update Projects/website/plan.md --ws alpha --text "<the full new content>"
```

**delete** moves a file to `Archive\deleted\`. `AGENTS.md`, `memory.md` and `me.md` cannot be deleted.

```
atlas delete Projects/old-idea.md --ws alpha
```

**search** finds lines across the levels you can see.

```
atlas search "launch" --ws alpha
atlas search "launch" --past              also old versions, deleted files and the archive
atlas search --tag budget --category decision
atlas search "launch" --since 2026-11-01   only lines dated on or after that day
atlas search --history                    recent updates, deletes and archives
atlas search --backlinks "Website"        everything that links to Website
```

**archive** moves a finished folder into `Archive\`. It stays searchable with `--past`.

```
atlas archive Projects/website --ws alpha
```

Content for `create`, `add` and `update` comes from `--text`, or from standard input if you leave `--text` out (`type notes.md | atlas add memory.md`).

## 8. Writing good memory lines

Any Markdown works. A memory line in this shape is the most useful, because search can filter on each part:

```
- [decision] Deliver two sessions, not four. #budget [[Initiative one]] (src: mail:M004, 2026-12-18) (frequency 2, since 2026-11-02)
```

| Part | Example | Why |
|---|---|---|
| Type | `[decision]` `[fact]` `[preference]` `[risk]` `[status]` `[goal]` `[next]` `[output]` | Filter by kind |
| Tag | `#budget`, and `#important` when you say so | Group across files. Important lines never move out of `memory.md` |
| Link | `[[Initiative one]]` | Connect to a file or a thing. No page is needed. |
| Source | `(src: mail:M004, 2026-12-18)` | Who said it and when |
| Frequency | `(frequency 2, since 2026-11-02)` | Added by Atlas when the same memory comes back from a real source on a later day |

Sources: `mail:<id>`, `chat:<channel>/<ts>`, `meeting:<id>`, `file:<id>`, `ticket:<key>`, `cal:<id>`, `user` when you said it yourself, or `inferred` when the AI guessed. A memory line with no date gets `(added <date>)`. In a coding workspace Atlas also tags each line with its repo.

**One line per memory.** When a new line is the same memory in other words (only capitals, punctuation, a plural or "the" differ), Atlas combines the two and counts it. When it is only close, for example "Review on 14 Jan" against "Review on 21 Jan", the AI gets the old line back as `similar` and settles the pair:

```
atlas update memory.md --settle "<old line>" --with "<new line>" --as replaced
```

`same` combines them, `replaced` keeps the new one, `rejected` keeps the old one, `both` keeps both and stops asking. The removed line goes to `Archive\history.md`, and `atlas admin undo <date> --line "<old line>"` brings it back.

**Reference files.** Give a file such as coding standards or a deployment policy a `description:` in its front matter (what it is and when to read it). `atlas fetch` ends with a short map that lists these files, the subject files with their dates, and the top tags, so the AI knows where to look.

Links resolve by a file's `title` or `aliases`, then by its file name when that is unique, never by its folder path, so moving or archiving a file never breaks a link.

**People, events and topics.** Ask your AI to "make a page for Ana Lee" or "write up the Acme offsite" and it creates one: `atlas create "Ana Lee.md" --template person`, or `atlas create 2026-12-20-acme-offsite.md --template event` for something that already happened (what happened, decisions, follow-ups, people; your calendar stays the truth for what is planned). A bare name goes to `People/` or `Events/`, or the folders you set in `atlas.json` under `places`. Put other spellings in the page's `aliases`. From then on, when you ask your AI to remember something that names Ana or the offsite, it first shows the line with the suggested links and tags ("Suggested: [[Ana Lee]], [[Acme offsite]], #pricing. Add these?") and saves after you say yes, so the page collects everything about her. With nothing to suggest, it saves straight away. Topics work the same way: "make a topic page for pricing" gives `Topics/Pricing.md` with a summary, key facts and open questions. `atlas fetch` shows how many pages of each kind there are, and dreaming suggests pages worth making (a name linked 5 times with no page) or refreshing.

Write a line only for a decision, a fact that will matter in a month, a preference, or when you say "remember this". For dates and status older than 7 days, or roles and people older than 90 days, the AI checks the live source (mail, calendar) before answering.

## 9. Team workspaces

A team workspace lives in a shared folder (SharePoint, OneDrive shared library, Dropbox, network drive). Everyone on the team points their own Atlas at it.

The first person creates it:

```
atlas create team-one --type team --path "<shared folder>" --members ana,ben
```

Every other member runs the same command on their own machine. Atlas sees the folder already holds a team workspace, so it joins it, registers it in their own `atlas.json`, and changes nothing in the shared folder.

Things to know:

- The team folder keeps its own `workspace.json` (members, `dream_runner`, `sensitive_words`), because every member needs to read it.
- Each member has their own `atlas.db`. Only the Markdown files are shared.
- Set `dream_runner` in the team's `workspace.json` to one member's id so only that machine runs cleanup. If it is empty, whoever gets the lock first runs it.
- A team workspace never sees anyone's `me.md` or `memory.md`, and nothing personal is ever written into it.
- Pair it with your personal workspace for the same client: `atlas create acme-team --type team --path <shared> --pair acme`, or later `atlas admin pair acme acme-team`. Your AI then writes client notes to `acme` by default and to `acme-team` only when you say "tell the team".
- The team guard blocks any new line about pay, health, HR, legal matters, money (amounts, fees, budgets, pricing), contact details, or your own sensitive words from going into a team workspace. The error names your personal workspace. Add `--share` (or tell your AI "share it anyway") to write it to the team, tagged `[sensitive]`.

## 10. Obsidian (optional, and worth it)

**Atlas does not need Obsidian.** Search, links, backlinks, related things, every command and every AI tool work without it. Never install it just for Atlas. If you already use it, or want a visual way into your memory, it adds:

| Benefit | What you get |
|---|---|
| Graph view | Clients, projects, people and decisions as one connected map |
| Backlinks panel | Every note that mentions the one you are reading |
| A good editor | Read and edit memory by hand, with live preview and properties |
| Live sync with your AI | When the Obsidian app is running, the Atlas skill uses the Obsidian CLI for reading, creating, appending and searching, so open notes update at once |
| Phone access | The same folder in Obsidian mobile, through your synced folder |

The skill still uses Atlas for replacing and deleting files, because Atlas keeps the old version and Obsidian does not. Obsidian does not check for secrets, so after any write through Obsidian the skill runs `atlas admin scan`. Edits you make in Obsidian by hand are picked up on the next search.

### Set it up

1. In Obsidian, **Open folder as vault** and pick your memory folder.
2. Open **Graph view** (Ctrl/Cmd+G). Turn off **Existing files only** to also see people and clients that have no page yet. Add the filter `-path:Archive -file:AGENTS -file:CLAUDE` to hide upkeep files.
3. Optional: under **Groups**, colour each workspace, for example `path:workspaces/acme` and `path:teams/acme-team`.

### How the graph stays connected

Obsidian draws a line for every `[[link]]`. Atlas makes sure the links are there and that Obsidian can follow them:

- **Every memory line links its subject.** The skill writes each line with a `[[link]]` to the client, project, person or topic it is about: `- [decision] Kickoff moved to Monday. [[Acme]] [[WebRelaunch]] (src: mail:M12, 2026-12-20)`. A link needs no page; Obsidian shows it as a node anyway.
- **Name pages after their title.** `atlas create Projects/WebRelaunch.md` gives a file `WebRelaunch.md` titled `WebRelaunch`, so `[[WebRelaunch]]` resolves in Atlas and in Obsidian.
- **Dreaming repairs the rest every night.** It never guesses new links from plain words (the AI writes the `[[link]]` with the line). It rewrites `[[Title]]` to `[[file-name|Title]]` wherever a page's title differs from its file name. Atlas resolves links by title, Obsidian by file name, so this form works in both. If a file name later repeats (two `plan.md` files), the link goes back to `[[Title]]`.
- **Links never cross workspaces.** A workspace links only inside itself (and to `[[me]]`). Dreaming removes links to another workspace and logs them, so the graph never connects a team workspace to anything personal.

## 11. Dreaming: keeping memory tidy

To keep the index fresh on a schedule, run `atlas admin index` from a Claude Code routine, Windows Task Scheduler or cron. It only updates the index and never changes your files.

Dreaming is Atlas's cleanup step. It never runs on its own. Run it yourself or schedule it (for example as a nightly Claude Code routine):

```
atlas admin dream              all levels
atlas admin dream --ws alpha   one workspace
atlas admin dream --dry-run    report what would change, change nothing
```

Dreaming only changes Atlas's memory files (`memory.md`, `me.md`, `brief.md`) and the subject files it made for overflow. Your other notes are read for links but never edited. To let it tidy every note too, add `"dream_scope": "all"` to `atlas.json`.

| Step | What it does |
|---|---|
| Lock | Stops two runs at once. A lock older than 3 hours is ignored. |
| Index | Brings `atlas.db` up to date |
| Scan | Reports any secrets found. Never changes or prints them. |
| Clean | Combines repeated lines across memory, subject and year files (the better source and the later date win, the count goes up) and merges sync conflict copies (`memory (1).md`) |
| Links and tags | Adds missing front matter, points links at the right file name, merges tag spellings (`#Budget`, `#budgets` to `#budget`), removes links that cross levels |
| Overflow | When `memory.md` passes its limit, moves the biggest subject (not `#important` lines) to `<Subject>/notes.md` and keeps one pointer line per subject. When `notes.md` passes the same limit, its oldest lines move to `notes-<year>.md` by each line's date |
| Review | Lists similar pairs, undated lines, status, next and goal lines older than 30 days (facts and risks after 90), and page suggestions: names linked 5 times with no page, pages nothing links to, pages not edited for 90 days while new lines mention them. Report only: an AI running dreaming settles the pairs and makes or refreshes pages |
| Log | Writes a log to your local app data folder |

Every line dreaming removes or rewrites goes to `Archive\history.md` first. If a run did something you do not like:

```
atlas admin undo 2026-12-23
```

That puts back everything dreaming changed on that date, including merges and overflow moves. Lines you or your AI settled stay settled.

## 12. Connectors: never read the same email twice

Several bots can share one workspace, for example Grokbot and Claude both pointed at `alpha`, each with a Gmail connector. The workspace ledger, `.atlas/ledger.md`, stops them reading the same item twice. It has one line per item read:

```
- mail:18c2f9ab 2026-12-23 grokbot
```

Any skill that reads a connector (an ingest skill, a daily brief) does this, as the Atlas skill tells it:

1. Get the item ids from the connector.
2. `atlas admin ledger mail:18c2f9ab mail:19d0e1 --ws alpha` shows which are new and which were already read (and by whom).
3. Read only the new ones. Write the key points that meet the bar, each with its source.
4. `atlas admin ledger mail:18c2f9ab mail:19d0e1 --record --by grokbot --ws alpha` records them.

The skill that reads the connector decides when to write. The Atlas skill decides what qualifies, where it goes and the format. Atlas never writes on its own. A brief is a file (for example `Daily/2026-12-23.md`), so a second bot reads it instead of building it again.

## 13. Secrets and sensitive content

- **Secrets are never written.** API keys, tokens, passwords, private keys, connection strings and card numbers are blocked. Nothing is written and the value is never echoed back:

  ```
  error: This text looks like it contains a secret (key_prefix). Nothing was written. Remove it and keep the value in your password manager.
  ```

  Write where the secret lives instead: `- [fact] Ticket system token: in the password manager.`
- **`atlas admin scan`** checks all your files and reports any secret already there (file, line, kind). It never prints the value and never changes the file.
- **Sensitive lines** (pay, health, personal details) can be written. Lines that contain a word from `sensitive_words` get `[sensitive]` automatically. Sensitive lines are left out of normal search and session start. Use `--sensitive` to include them on your own machine.

## 14. Connect other AI tools (MCP)

Every command is also an MCP tool (`atlas_create`, `atlas_fetch`, `atlas_add`, `atlas_update`, `atlas_delete`, `atlas_search`, `atlas_archive`, `atlas_admin_dream` and so on), with the same arguments. Add Atlas to any MCP client:

```json
{
  "mcpServers": {
    "atlas": {
      "command": "atlas",
      "args": ["mcp"],
      "env": { "ATLAS_WORKSPACE": "alpha" }
    }
  }
}
```

If you did not install the `atlas` command, use `"command": "python3"` (`python` or `py` on Windows) and `"args": ["<repo>/skills/atlas/scripts/atlas.py", "mcp"]`. `ATLAS_WORKSPACE` sets which workspace that tool works in by default. MCP clients only see the Atlas tools. They do not use Obsidian.

## 15. Command reference

| Command | Does |
|---|---|
| `atlas create --root <dir>` | First-time setup |
| `atlas create <name> --root <dir> --coding --repo <dir>` | First-time setup straight into a coding workspace (`--type team --path <dir>` for a team) |
| `atlas create <name> [--type personal\|team] [--bot <bot>] [--path <dir>] [--members a,b]` | Create or join a workspace |
| `atlas create <path/>` | Create a folder |
| `atlas create <path.md> [--template project\|area\|person\|memory] [--text ...]` | Create a file |
| `atlas fetch [<path>]` | Read a file, or the session-start bundle |
| `atlas add <path> --text ... [--preview]` | Append to a file. `--preview` shows the line as it would be saved with suggested links and tags, and writes nothing |
| `atlas update <path> --text ...` | Replace a file, keeping the old version |
| `atlas delete <path>` | Move a file to the archive |
| `atlas search [<text>] [--past] [--sensitive] [--tag t] [--category c]` | Search |
| `atlas search --history \| --tags \| --backlinks <name> \| --related <name>` | History and link queries |
| `atlas archive <folder>` | Move a finished folder to the archive |
| `atlas mcp` | Run the MCP server |
| `atlas admin status` | Workspaces, sizes and problems |
| `atlas admin pair <personal> <team>` | Link a personal workspace with its team one (`--clear` to remove) |
| `atlas admin init [--ws <name>] [--from <path>...]` | What other AI tools already know, to fill a new level's starting files (writes nothing) |
| `atlas admin dream [--ws <name>] [--dry-run]` | Run cleanup |
| `atlas admin undo <date>` | Undo cleanup from that date |
| `atlas admin index [--force]` | Rebuild the index from scratch (rarely needed) |
| `atlas admin scan [--dry-run]` | Report secrets in your files |
| `atlas admin ledger <ref>... [--record] [--by <bot>]` | Which connector items were already read |

Every command takes `--json`. Every file command takes `--ws <name>`.

## 16. AI Toolkit: share and port skills, rules, commands, hooks, MCP servers and evals

Every AI tool keeps its own setup: Claude Code has skills, slash commands, hooks and MCP servers, Codex has `AGENTS.md` and skills, Cursor has `.cursor\rules`. The AI Toolkit is one place for all of them, so something you build in one tool can be used in another.

```
self\AI-Toolkit\
+-- skills\pdf-report\
|   +-- toolkit.json      what it is, which tool it came from, which versions exist
|   +-- claude-code\      the version you registered
|   +-- codex\            added later by migrate
+-- rules\  commands\  hooks\  mcp\  evals\  other\
```

Five commands, each also an MCP tool your AI calls for you:

| Command | What it does |
|---|---|
| `atlas ai discover` | Lists what each AI tool on this machine has, with an id and a status: `new`, `registered` or `changed`. Add `--from <project>` to look in a project folder too |
| `atlas ai register <id or path> --kind skills` | Copies one item in. Markdown gets the full secret check; scripts and data files only known key formats; binary files are refused |
| `atlas ai list` | What is in the toolkit |
| `atlas ai migrate <name> --to codex` | Hands your AI the item and both tools' conventions so it can convert it. `--from <tool>` picks the version to convert from. With no name: every item that has no Codex version yet |
| `atlas ai install <name> --tool codex` | Hands your AI that tool's version and where it goes. A hook shows the exact command first |

MCP servers are copied without their keys and tokens: every env and header value, and any secret in the args or URL, becomes `<set in target>`.

**Moving to another AI tool.** Say "atlas port my setup to <tool>" in the tool you use now. Your AI runs `discover`, shows everything grouped by kind with what happens to each, registers and migrates what you pick, and imports your memory. Then say "atlas install <item>" in the new tool. Not moved: chat history, logins and keys, model and plan settings, and project files inside web apps.

Your AI asks before each register and each install. Atlas itself only reads and writes inside your memory folder. Upgrading from a version with `Skills\` folders: `atlas admin move-skills` shows the plan, `--apply` moves them into `AI-Toolkit\skills\<name>\generic\`, and `--undo` moves them back.

## 17. Troubleshooting

| Problem | Fix |
|---|---|
| "Atlas is not set up" | Run `atlas create --root <dir>` |
| "Unknown workspace" | Check the name with `atlas admin status`, or create it |
| "No file ... Use create to make it" | `add` and `update` need an existing file. Use `atlas create <path>.md` first. |
| "... already exists" | `create` never overwrites. Use `add` to append or `update` to replace. |
| "looks like it contains a secret" | Remove the value and write where it is kept instead |
| Search misses a file you just edited | It is picked up on the next search. If not, run `atlas admin index --force`. |
| The memory folder moved | Run `atlas create --root <new dir>`. Nothing is overwritten. |
| `atlas.db` is broken or deleted | Nothing is lost. The next command rebuilds it. |
| A cleanup removed something | `atlas admin undo <date>`, or look in `Archive\history.md` |

## 18. Not in this version

- Storing secrets (keychain or encrypted references). Keep secrets in your password manager.
- An AI step inside dreaming that merges or rewrites lines. Dreaming is plain scripts only.
- Vector or semantic search. Search is full-text over your files.
