# Troubleshooting and FAQ

## Common problems

| Problem | Fix |
|---|---|
| "Atlas is not set up" | Run `atlas create --root <folder>`, or say "set up atlas" |
| "Unknown workspace" | Check the name with `atlas admin status`, or create it |
| "No Self" (`no_self`) | Your memory has no `self/` folder. Name the space (`--ws`), work inside a linked repo, set `ATLAS_WORKSPACE`, or add Self with `atlas create self` |
| "No file ... Use create to make it" | `add` and `update` need an existing file. Use `atlas create <path>.md` first |
| "... already exists" | `create` never overwrites. Use `add` to append or `update` to replace |
| "looks like it contains a secret" | Remove the value and write where it is kept instead. See [Security](security.md) |
| "looks personal or confidential for team workspace" | The team guard blocked it. Keep it in your personal workspace, or say "share it anyway" (`--share`) |
| Search misses a file you just edited | It is picked up on the next search. If not, run `atlas admin index --force` |
| The memory folder moved | Run `atlas create --root <new folder>`. Nothing is overwritten |
| `atlas.db` is broken or deleted | Nothing is lost. The next command rebuilds it |
| A cleanup removed something | `atlas admin undo <date>`, or look in `Archive/history.md` |
| "still has Skills/" in status | Run `atlas admin move-skills`, then `--apply`. See [Switch AI tools](guides/switch-tools.md#upgrading-from-skills-folders) |

Every error code, with its fix: [Errors](reference/errors.md).

## Connection problems

| Problem | Fix |
|---|---|
| My AI tool does not list Atlas | Restart the tool fully. Use the full path to `atlas` in its config. Check the tool's MCP log |
| Claude Code plugin shows Atlas failed to connect | The plugin starts `python3`. Check `python3 --version` is 3.10 or newer, or install the `atlas` command and add it with `claude mcp add --scope user atlas -- atlas mcp` |
| Cowork does not see Atlas | Start a new task. Cowork uses Atlas only in tasks that run on this computer |
| Atlas commands fail with a read-only or sandbox error | Your AI tool runs commands in a sandbox. Approve the command, or let the AI use the Atlas MCP tools instead |
| `command not found: atlas` | See [Install](getting-started/install.md#troubleshooting-the-install) |

## FAQ

??? question "Does Atlas send my data anywhere?"
    No. Atlas makes no network calls. Your AI tool sees what it reads through Atlas, like any other context. See [Security and privacy](security.md).

??? question "Can I use it on two computers?"
    Yes. Put your memory folder in a synced drive (OneDrive, Google Drive, Dropbox, iCloud). On the second computer, install Atlas, then say "set up atlas" and give it the same folder. Atlas uses your memory as it is and only builds that computer's index. Keep the folder available offline, and run dreaming on one computer only.

??? question "Do I need Obsidian?"
    No. Everything works without it. Obsidian is a nice way to see your memory as a graph. See [Obsidian](guides/obsidian.md).

??? question "Can I edit the files by hand?"
    Yes. They are plain Markdown. The next search picks up your changes. Run `atlas admin scan` now and then, since a hand edit skips the secret check.

??? question "What happens to sync conflict copies?"
    Dreaming merges copies like `memory (1).md` back into the main file.

??? question "Does Atlas work with web chat apps?"
    Not directly. Claude.ai, ChatGPT on the web and grok.com only reach servers on the internet. Use their desktop apps, or a coding agent.

??? question "How big can memory get?"
    `memory.md` holds up to 150 lines, `me.md` 80 and `brief.md` 30. Dreaming moves overflow to subject files, which are still searched. Search stays fast on thousands of files.

## Not in this version

- Storing secrets (keychain or encrypted references). Keep secrets in your password manager.
- An AI step inside dreaming. Dreaming is plain scripts. Your AI acts on its review list.
- Vector or semantic search. Search is full-text over your files.
- A session-start hook for tools other than Claude Code. The rules in their instructions file do the same job.

## Still stuck?

Open an issue on [GitHub](https://github.com/navant/atlas/issues) with the output of `atlas --version` and `atlas admin status --json` (check it first for anything private).
