# Configuration

Atlas reads settings from three JSON files and a few environment variables, and this page lists every key.

| File | Where | Holds | Synced? |
|---|---|---|---|
| `atlas.json` | Memory root, for example `~/Memory/atlas.json` | Folders, limits, places, Self's settings, every workspace and its settings | Yes, with your memory folder |
| `workspace.json` | Inside a team workspace folder | That team's own settings | Yes, with the shared folder |
| `config.json` | Local app data folder on this computer | Where your memory root is | No, one per computer |

All three are plain JSON. Edit them by hand if you need to. Atlas reads a broken or missing `atlas.json` as the defaults.

## atlas.json

The one file that describes your memory. `atlas create --root` writes it with the defaults below. Keys you leave out keep their default.

```json title="~/Memory/atlas.json"
{
  "folders": ["Projects", "Outputs"],
  "limits": {"memory.md": 150, "brief.md": 30, "me.md": 80},
  "places": {"person": "People", "event": "Events", "topic": "Topics"},
  "self": {"sensitive_words": []},
  "workspaces": [
    {"name": "acme", "type": "personal", "path": "workspaces/acme", "bot": "claude-code",
     "reads_self": ["me.md"], "sensitive_words": ["salary", "margin"], "team": "acme-team"},
    {"name": "acme-team", "type": "team", "path": "/Volumes/Shared/acme-team"},
    {"name": "billing-api", "type": "personal", "path": "workspaces/billing-api",
     "reads_self": ["me.md"], "sensitive_words": [], "kind": "coding",
     "repos": ["/Users/ana/code/billing-api"]}
  ]
}
```

### Top-level keys

| Key | Type | Default | Meaning |
|---|---|---|---|
| `folders` | list of strings | `["Projects", "Outputs"]` | Where things go, in your own names. Your AI follows it when it saves. Nothing is created up front: a folder appears the first time something goes in it. Dreaming removes empty folders named here (`admin undo` brings them back). |
| `limits` | object | `{"memory.md": 150, "brief.md": 30, "me.md": 80}` | The most lines each file may hold before dreaming moves the overflow out. These are also the files dreaming may change, unless `dream_scope` is `"all"`. |
| `places` | object | `{"person": "People", "event": "Events", "topic": "Topics"}` | Folders for person, event and topic pages. A bare name in `create --template person` goes here. Keys merge one by one with a level's own `places`. |
| `self` | object | `{"sensitive_words": []}` | Self's settings. See [Level settings](#level-settings). |
| `workspaces` | list of objects | `[]` | Every workspace. See [Workspace entries](#workspace-entries). |
| `capture` | object | see [Capture](#capture) | Settings for the opt-in capture hook. |
| `dream_scope` | string | not set (`"memory"`) | Set `"all"` to let dreaming tidy every Markdown note. Left out, dreaming changes only the files in `limits` and the subject files overflow made. |

### Workspace entries

Each item in `workspaces` describes one workspace. `atlas create <name>` adds it.

| Key | Type | Set by | Meaning |
|---|---|---|---|
| `name` | string | `create` | Lowercase letters, digits and hyphens. `self` and `me` are reserved. |
| `type` | `"personal"` or `"team"` | `create --type` | The workspace kind. |
| `path` | string | `create --path` | The folder. Relative paths are relative to the memory root. Default `workspaces/<name>` or `teams/<name>`. |
| `bot` | string | `create --bot` | The bot that reads and writes it. Used as the reader in `admin ledger --record`. |
| `reads_self` | list of strings | `create` (personal only) | Files from Self this workspace may read. Default `["me.md"]`. Set `[]` to hide your profile from it. |
| `sensitive_words` | list of strings | `create` | Lines with these words get `[sensitive]` on write and in `admin scan`. |
| `team` | string | `admin pair`, `create --pair` | Personal workspace only: its paired team workspace. |
| `kind` | `"coding"` | `create --coding`, `admin repo` | Marks a coding workspace. |
| `repos` | list of strings | `create --repo`, `admin repo` | Coding workspace: absolute paths of linked code folders. They stay in `atlas.json` because they belong to one computer. |
| `places` | object | by hand | This workspace's own page folders. Wins over the top-level `places`, key by key. |
| `capture_folders` | list of strings | `admin capture-folder` | Absolute paths of folders whose files Claude writes are captured into this workspace. The longest matching folder wins. A team workspace's matches go to its paired personal workspace. |

### Capture

Optional settings for the capture hook ([Save what Claude writes](../guides/capture.md)). Each key falls back to its default on its own.

| Key | Type | Default | Meaning |
|---|---|---|---|
| `copy_extensions` | list of strings | `[".md", ".txt"]` | Files copied whole into `Incoming/claude/`. |
| `log_extensions` | `"*"` or list of strings | `"*"` | Other files that get a line in `Incoming/claude-writes.md`. A list logs only those. |
| `max_copy_kb` | number | `512` | A bigger file gets a `too big to copy` line instead of a copy. |
| `exclude` | list of globs | `node_modules`, `.git`, `.venv`, `__pycache__`, `dist`, `build` (each as `**/<name>/**`) | Paths never captured. |

A team workspace's entry in `atlas.json` holds only `name`, `type`, `path` (and `bot` if set). Its other settings live in its own `workspace.json`, plus `kind` and `repos` for a coding team.

### Level settings

Settings for one level come from, in order:

1. The level's own `workspace.json`, if the folder has one (team workspaces).
2. Self: the `self` object in `atlas.json`.
3. A workspace: its entry in `workspaces`.

| Key | Applies to | Meaning |
|---|---|---|
| `sensitive_words` | Self, personal, team | Words that make a line `[sensitive]`. Self's list also feeds the team guard: a new line with one of these words is blocked from any team workspace. |
| `places` | any level | Page folders for that level. |
| `reads_self` | personal | See above. |

## workspace.json

A team workspace lives on a shared drive, so its settings travel with the folder. `atlas create <name> --type team` writes it. When another member runs the same command with the same `--path`, Atlas joins the existing workspace and changes nothing there.

```json title="/Volumes/Shared/acme-team/workspace.json"
{
  "name": "acme-team",
  "type": "team",
  "members": [{"id": "ana"}, {"id": "raj"}],
  "dream_runner": "",
  "sensitive_words": []
}
```

| Key | Default | Meaning |
|---|---|---|
| `name` | from `create` | Team workspace name. |
| `type` | `"team"` | Always `team`. |
| `members` | from `--members` | Member ids, each as `{"id": "<id>"}`. |
| `dream_runner` | `""` | Who runs dreaming for this team: a computer name or a person (`ATLAS_PERSON`, else the login name). Other computers skip the team. Empty: whoever gets the lock first. |
| `sensitive_words` | `[]` | The team's own sensitive words. |
| `kind` | not set | `"coding"` for a coding team workspace. Repo paths never go here. |
| `places` | not set | The team's page folders. |

## config.json and local data

Each computer keeps a small local folder that is never synced. It holds `config.json`, the search index and logs.

=== "Windows"

    `%LOCALAPPDATA%\atlas\`

=== "macOS"

    `~/Library/Application Support/atlas/`

=== "Linux"

    `$XDG_DATA_HOME/atlas/`, else `~/.local/share/atlas/`

| Item | Meaning |
|---|---|
| `config.json` | `{"root": "<memory root>"}`. Written by `atlas create --root`. Without it, commands fail with `not_set_up`. With git history on, also `"git": {"enabled": true, "teams": []}`; `teams` lists team workspaces with their own history. |
| `atlas.db` | The SQLite search index. A cache rebuilt from your files. Deleting it changes nothing but speed. |
| `git/` | The optional [git history](../guides/history.md): `memory.git`, and `team-<name>.git` for a team in its own shared folder. Deleting it loses the history, never your notes. |
| `logs/dream-<date>.log` | One log per dreaming day. `admin status` reads the newest for `last_dream`. |

```json title="config.json"
{
  "root": "/Users/ana/Memory"
}
```

To move to a new computer, point Atlas at the same synced folder: `atlas create --root ~/Memory`. It finds the existing memory and uses it as it is.

## Environment variables

| Variable | Meaning |
|---|---|
| `ATLAS_WORKSPACE` | Default workspace when `--ws` is not given. Handy per MCP client. |
| `ATLAS_HOME` | Use this folder instead of the local app data folder (for `config.json`, `atlas.db`, logs). Lets you run a second, separate Atlas. |
| `ATLAS_PERSON` | Who you are for a team's `dream_runner` check. Default: your login name. |

Mostly for tests and development:

| Variable | Meaning |
|---|---|
| `ATLAS_TODAY` | Pretend today is this date (`YYYY-MM-DD`). |
| `ATLAS_TOOL_HOME` | Home folder that the AI Toolkit commands (`atlas ai ...`) look in for other tools' files. Default: your home folder. |
| `ATLAS_INSTALL_SOURCE` | Package source that `install.py` installs from. |

## Templates

`<root>/templates/` holds one starting file per note type: `memory.md`, `project.md`, `area.md`, `person.md`, `event.md`, `topic.md`. Setup copies them in and never overwrites your edits. `create <file>.md --template <type>` uses your copy, else the built-in one. Placeholders: `{{title}}`, `{{name}}` (the workspace) and `{{date}}`. See [File format](file-format.md#templates).
