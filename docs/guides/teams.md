# Team workspaces

A team workspace is a folder on a shared drive (SharePoint, a shared OneDrive library, Dropbox, a network drive) that every member's AI reads.

## Create or join

The first person creates it:

```bash
atlas create acme-team --type team --path "<shared folder>" --members ana,ben
```

Every other member runs the same command on their own computer. Atlas sees that the folder already holds a team workspace, so it joins it, registers it in their own `atlas.json`, and changes nothing in the shared folder.

Through your AI: "new team workspace acme-team in <shared folder>".

## Pair it with your own workspace

Pair the team workspace with your personal workspace for the same client:

```bash
atlas create acme-team --type team --path "<shared folder>" --pair acme   # when creating
atlas admin pair acme acme-team                                           # later
atlas admin pair acme --clear                                             # undo
```

Your AI then writes client notes to `acme` by default, and to `acme-team` only when you say **"tell the team"**.

## The team guard

The team guard blocks any new line about these from going into a team workspace:

- pay,
- health,
- HR,
- legal matters,
- money (amounts, fees, budgets, pricing),
- contact details,
- any of your own `sensitive_words` (set in Self in `atlas.json`).

The error (`team_sensitive`) names your paired personal workspace. Nothing is written. To write it anyway, tell your AI **"share it anyway"** (`--share`): the line goes to the team tagged `[sensitive]`.

The guard is in the code, so it holds for every tool and bot, with or without the Atlas skill. It checks only new lines, so editing a team file never re-blocks lines already there.

## What a team workspace sees

- Only itself, plus your `AGENTS.md` and `AI-Toolkit/` from Self.
- Never anyone's `me.md` or `memory.md`.
- Nothing from Self or a personal workspace is ever written into it.

## Things to know

| Topic | Detail |
|---|---|
| Settings | The team folder keeps its own `workspace.json` (members, `dream_runner`, `sensitive_words`, `places`), because every member needs to read it |
| Index | Each member has their own `atlas.db`. Only the Markdown files are shared |
| Dreaming | Set `dream_runner` in `workspace.json` to one member's id (their user name, or `ATLAS_PERSON`), so only that computer tidies the team. If it is empty, whoever gets the lock first runs it |
| Sync conflicts | Dreaming merges sync conflict copies (`memory (1).md`, `*-conflict-*.md`) back into the main file |
| Session start | A Claude Code hook can load the team space when a session starts. See [the hook](coding.md#load-a-space-at-session-start) |
