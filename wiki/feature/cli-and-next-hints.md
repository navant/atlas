# CLI and next-step hints

The `atlas` command is an argparse tree in `skills/atlas/scripts/atlas_cli/cli.py`. It is thin: each subcommand sets `run` to a lambda or small helper that calls one function in `memory.py`, `dream.py`, `toolkit.py` or `scan.py`. The MCP server reuses this exact tree ([mcp-server.md](mcp-server.md)).

## Command tree

```
atlas [--version]
  fetch [path] [--ws] [--sensitive]
  create [target] [--ws] [--text] [--template T] [--root DIR] [--workspace N]... [--type personal|team]
         [--bot] [--path] [--members] [--pair] [--folders] [--coding] [--repo DIR]... [--share]
  add path [--text] [--ws] [--share] [--preview]
  update path [--text] [--ws] [--share] [--settle OLD --with NEW --as how] [--confirmed]
  delete path [--ws]
  search [text] [--ws] [--past] [--sensitive] [--tag] [--category] [--since] [--before] [--limit 50]
         [--tags | --history | --backlinks NAME | --related NAME [--depth 2] [--relation R]]
  archive path [--ws]
  ai discover | register | list | migrate | install
  mcp
  admin status | ledger | pair | repo | hook | move-skills | init | dream | undo | index | scan
```

Registration: core verbs `_register_core` (150-230), admin plumbing `_register_core_admin` (233-311), AI Toolkit `_register_ai` (327-375), dream, undo, index `_register_dream_admin` (390-404), scan `_register_scan_admin` (409-413), `mcp` (358-366). `build_parser` (431-445) assembles them; a shared parent parser adds `--json` to every leaf.

Rule from AGENTS.md: seven everyday verbs only. New operations become flags or `atlas admin` subcommands.

### Dispatch helpers

| Helper | Lines | Job |
|---|---|---|
| `_content` | 19-28 | `--text`, else stdin when it is not a TTY |
| `_create` | 65-92 | `--root` setup (with or without a workspace name), `self`, a folder (`.../`), a file (`.md`), else a workspace |
| `_update` | 40-45 | settle mode needs all of `--settle`, `--with`, `--as`; else whole-file update |
| `_search` | 48-62 | at most one of `--tags`, `--history`, `--backlinks`, `--related` |
| `_hook` | 103-118 | the SessionStart hook body ([coding-workspaces-and-hook.md](coding-workspaces-and-hook.md)) |
| `_index` | 320-327 | `atlas admin index [--force]` |

## Output and errors

```mermaid
flowchart TD
    M[main argv] --> P[parse_args]
    P --> R[args.run]
    R -->|dict| O{--json?}
    O -->|yes| J[print full dict as JSON]
    O -->|no| T[print message]
    R -->|AtlasError| E{--json?}
    E -->|yes| EJ["print {ok: false, error, message}, exit 1"]
    E -->|no| ET["stderr: error: message, exit 1"]
    R -->|other exception| I[same, code internal]
```

`main` (463-476) reconfigures stdout and stderr to UTF-8 first, so non-ASCII text prints on Windows. `_out` (448-452) prints the whole result with `--json`, else only `message`. `_fail` (455-460) prints a structured error. Exit code 0 on success, 1 on any error. An unexpected exception never shows a traceback; it becomes `internal` with the exception type and text.

Error codes are stable strings raised as `AtlasError(code, message)` (`config.py` 16-22), for example `not_set_up`, `no_self`, `workspace_not_found`, `bad_file`, `file_missing`, `file_exists`, `path_outside_target`, `no_content`, `secret_detected`, `team_sensitive`, `needs_confirmation`, `line_not_found`, `line_not_unique`, `bad_encoding`, `bad_arguments`, `bad_date`. Skills and tests match on these codes, so do not rename them.

## Next-step hints

`files.with_next(result, text)` (`files.py` 401-405) adds `result["next"] = text` and appends a last line `Next: <text>` to `message`. The skill tells the AI to offer that one next step after every action.

Where hints are set:

| Command | Hint | Code |
|---|---|---|
| `create --root` (new) | fill your profile (`atlas admin init`), then set up routines (index hourly, dream nightly, scan weekly) | `memory.py` 161 |
| `create --root` (existing memory) | set up routines on this computer, dream on one computer only | 157 |
| `create self` | `atlas admin init` | 178 |
| `create <team>` with personal workspaces and no `--pair` | `atlas admin pair <personal> <team>` | 256 |
| `create --coding` | link code (`admin repo`), or show the hook | 258-261 |
| `create <name>` | `atlas admin init --ws <name> --from <folder>` | 262 |
| `admin status` | fix the first problem, else dream due, else show the hook, else preview a tidy-up | 350-358 |
| `fetch` with no Self | fetch a workspace or `atlas create self` | 612-615 |
| `admin repo` | `codegraph init` (your call), else show the hook for that folder | 792-794 |
| `add` | `search --related <first link>`, or add a `[[link]]` | 1519-1522 |
| `admin dream --dry-run` / real run | run without `--dry-run` / `atlas admin undo <today>` reverses it | `dream.py` 848-850 |
| `ai register` | `ai migrate` to another tool, or `ai install` | `toolkit.py` 602-607 |

`tests/test_next.py` checks the main ones.

## Adding a command or flag

1. Add the option in the right `_register_*` function with a clear `help` (it becomes the MCP description).
2. Implement in the module that owns the job; return a dict with `ok` and `message`; raise `AtlasError` with a code.
3. Update `skills/atlas/references/commands.md` and the skill so `tests/test_skill.py` passes.
4. Bump the version and rebuild `dist/Claude/atlas.plugin` ([../06-other.md](../06-other.md#release-process)).
