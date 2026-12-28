# Obsidian

Atlas does not need Obsidian. Search, links, backlinks, related things, every command and every AI tool work without it. If you already use it, or want a visual way into your memory, it adds a lot.

| Benefit | What you get |
|---|---|
| Graph view | Clients, projects, people and decisions as one connected map |
| Backlinks panel | Every note that mentions the one you are reading |
| A good editor | Read and edit memory by hand, with live preview and properties |
| Live sync with your AI | When the Obsidian app is running, the Atlas skill can use the Obsidian CLI for reading, creating, appending and searching, so open notes update at once |
| Phone access | The same folder in Obsidian mobile, through your synced folder |

The skill still uses Atlas for replacing and deleting files, because Atlas keeps the old version and Obsidian does not. Obsidian does not check for secrets, so after any write through Obsidian the skill runs `atlas admin scan`. Edits you make by hand are picked up on the next search.

## Set it up

1. In Obsidian, choose **Open folder as vault** and pick your memory folder.
2. Open **Graph view** (Ctrl/Cmd+G). Turn off **Existing files only** to also see people and clients that have no page yet. Add the filter `-path:Archive -file:AGENTS -file:CLAUDE` to hide upkeep files.
3. Optional: under **Groups**, colour each workspace, for example `path:workspaces/acme` and `path:teams/acme-team`.

## How the graph stays connected

- **Every memory line links its subject.** Your AI writes each line with a `[[link]]` to the client, project, person or topic it is about. A link needs no page: Obsidian shows it as a node anyway.
- **Name pages after their title.** `atlas create Projects/WebRelaunch.md` gives a file `WebRelaunch.md` titled `WebRelaunch`, so `[[WebRelaunch]]` resolves in Atlas and in Obsidian.
- **Dreaming repairs the rest.** It rewrites `[[Title]]` to `[[file-name|Title]]` wherever a page's title differs from its file name. Atlas resolves links by title, Obsidian by file name, so this form works in both. If a file name later repeats (two `plan.md` files), the link goes back to `[[Title]]`.
- **Links never cross spaces.** Dreaming removes links to another space and logs them, so the graph never connects a team workspace to anything personal.

## Use an existing vault as Self

Atlas can use your existing vault as your own memory (Self). Your notes move into a `self/` folder, through Obsidian so every link updates. Paste this into a coding agent:

```text
I want Atlas to use my existing Obsidian vault at "<vault folder>" as Self, and keep my own folder names.
1. Back up the vault to a .tgz outside the vault first and tell me where it is.
2. Run `atlas create --root "<vault folder>"`.
3. List the plugins that write files on their own (task sync, reminders, backups). Ask me which to turn off while notes move.
4. With Obsidian running, move every top-level note and folder into `self/` through Obsidian (Obsidian CLI `move`), so links update. One item at a time.
5. With Obsidian closed, update every plugin setting that holds a folder or template path to the new `self/...` path. Back up each settings file first.
6. Prefix folder paths in Dataview queries with `self/`.
7. Set "folders" in atlas.json to my own folder names (for example "01 Projects", "04 Outputs"), and add a rule to self/AGENTS.md to always use them.
8. Reopen Obsidian and check that today's daily note and its template resolve, and that unresolved links did not grow.
9. Run `atlas admin index` and `atlas admin scan`, and report what scan found without changing any file.
```

Dreaming changes only Atlas's own memory files by default, so the rest of your vault is never edited.
