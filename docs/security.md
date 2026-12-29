# Security and privacy

Atlas runs on your computer and keeps your memory in your own folder. There is no Atlas server, no account and no telemetry.

## Where your data goes

| Data | Where it lives | Leaves your computer? |
|---|---|---|
| Memory files (Markdown) | Your memory folder | Only if you put that folder in a synced drive |
| Search index (`atlas.db`) | Local app data | Never. It is never synced |
| `config.json` | Local app data | Never |
| Git history (optional, off by default) | Local app data | Never through Atlas. It holds every recorded version, `[sensitive]` lines included |
| What your AI reads | Sent to your AI tool when it calls Atlas | Yes, to the AI tool you connected, as with any context you give it |

Atlas itself makes no network calls. The MCP server talks to your AI tool over stdio on your computer.

## Secrets are never written

API keys, tokens, passwords, private keys, JWTs, connection strings and card numbers (Luhn-checked) are blocked on every write: `create`, `add`, `update`, and AI Toolkit `register`. Nothing is written and the value is never echoed back:

```text
error: This text looks like it contains a secret (key_prefix). Nothing was written. Remove it and keep the value in your password manager.
```

Write where the secret lives instead:

```text
- [fact] Ticket system token: in the password manager. (src: user, 2026-12-21)
```

The check is in the code, so it holds for every AI tool and bot, with or without the Atlas skill. Secrets are also never copied to `Archive/history.md` or `atlas.db`.

`atlas admin scan` checks all your files and reports any secret that got in by hand (file, line, kind). It never prints the value and never changes the file. Schedule it weekly: see [Upkeep](guides/upkeep.md#schedule-routines).

!!! note "No secret store"
    Atlas does not store secrets, in a keychain or encrypted. Keep them in your password manager.

## Sensitive lines

Sensitive content (pay, health, personal details) can be written, tagged `[sensitive]`:

- Lines that contain a word from `sensitive_words` (in `atlas.json`, per space) get the tag automatically.
- Sensitive lines are left out of normal search and of what an AI loads at session start.
- `atlas search --sensitive` includes them, on your own computer.
- Sensitive lines are never copied across spaces.

## Team guard

A team workspace never gets personal or confidential lines unless you say "share it anyway". See [Team workspaces](guides/teams.md#the-team-guard).

## Nothing old is lost

| Action | What is kept |
|---|---|
| `update` | The old file goes to `Archive/versions/`, a row to `Archive/history.md` |
| `delete` | The file moves to `Archive/deleted/`, a row to `history.md` |
| `archive` | The folder moves to `Archive/`, still searchable with `--past` |
| Dreaming | Every removed or rewritten line goes to `history.md` first. `atlas admin undo <date>` restores it |

## AI Toolkit

Registering an item copies it into your memory folder after the secret check. MCP server configs are copied with every env and header value, and any secret in args or URLs, replaced by `<set in target>`. Installing writes to another tool's folder only after you say yes. See [Switch AI tools](guides/switch-tools.md#safety).

## The session-start hook

Opt in only. It only reads your memory folder and never stops a session. See [the hook](guides/coding.md#load-a-space-at-session-start).

## Report a vulnerability

Open a private security advisory on [GitHub](https://github.com/navant/atlas/security/advisories/new).
