# Memory files and levels

Memory is a folder tree under one root (for example `~/Memory`) with three kinds of level: Self, personal workspaces and team workspaces. Each level is a folder with a few fixed files and free layout below. This page covers the layout, setup, and who can see what.

## Root layout

```
~/Memory/
  atlas.json              folders, limits, places, self settings, workspaces
  templates/              memory.md project.md area.md person.md event.md topic.md
  self/                   optional
    AGENTS.md CLAUDE.md me.md memory.md Archive/history.md .atlas/
  workspaces/acme/        personal (default path)
    AGENTS.md CLAUDE.md memory.md Archive/history.md .atlas/
  teams/team-one/         team (default path; usually --path on a shared drive)
    workspace.json AGENTS.md CLAUDE.md memory.md Archive/history.md .atlas/
```

Default folder for a new workspace: `<root>/workspaces/<name>` or `<root>/teams/<name>`, unless `--path` is given (`memory.py` line 206).

## Fixed items

| Level | Fixed (checked by `status`) | Code |
|---|---|---|
| Self | `AGENTS.md`, `me.md`, `memory.md`, `Archive/history.md`, `.atlas` | `memory.py` 25 `SELF_FIXED` |
| Workspace | `AGENTS.md`, `memory.md`, `Archive/history.md`, `.atlas` | `memory.py` 24 `WS_FIXED` |
| Team | the above plus `workspace.json` | `memory.py` 208-215 |

`_make_level` also writes `CLAUDE.md` with one line, "See AGENTS.md." (`memory.py` 79). `delete` refuses top-level `AGENTS.md`, `memory.md`, `me.md` and `CLAUDE.md` (`FIXED`, line 855; check at 1562-1563).

`AGENTS.md` comes from a packaged template: `self_AGENTS.md`, `workspace_AGENTS.md` or `coding_AGENTS.md`. `memory.md` comes from the user's `<root>/templates/memory.md`, else the packaged `templates/notes/memory.md` (`note_template`, lines 43-48).

## atlas.json

Defaults (`config.py` 82-88), merged under whatever the file holds (`read_atlas`, 96-105; a missing or broken file gives the defaults):

```json
{
  "folders": ["Projects", "Outputs"],
  "limits": {"memory.md": 150, "brief.md": 30, "me.md": 80},
  "places": {"person": "People", "event": "Events", "topic": "Topics"},
  "self": {"sensitive_words": []},
  "workspaces": []
}
```

- `folders`: where things go. They are not created up front. `create --folders a,b` makes some now; dreaming removes empty ones Atlas made ([dreaming.md](dreaming.md)).
- `places`: folders for person, event and topic pages. Merged key by key: defaults, then root `places`, then the level's own `places` (its entry, Self's `self` entry, or a team's `workspace.json`) (`config.places`, 144-151).
- Each `workspaces` entry has `name`, `type`, `path` (relative to root when inside it), optional `bot`, plus settings such as `reads_self`, `sensitive_words`, `team` (pairing), `kind: "coding"`, `repos`, `places` (`config.load_workspaces` 119-124, `save_workspaces` 127-141).
- Optional `dream_scope: "all"` lets dreaming edit every Markdown file ([dreaming.md](dreaming.md)).

A team folder keeps its own `workspace.json` (`name`, `type`, `members`, `dream_runner`, `sensitive_words`, optional `kind`), which wins over its `atlas.json` entry, because the folder is shared (`config.settings_for`, 154-175). Repo paths for a coding team stay in `atlas.json`, never in the shared file (`memory.py` 218-220).

## Setup

`atlas create --root <dir>` calls `memory.setup` (`memory.py` 482-523):

1. Seeds `atlas.json` and the six templates, never overwriting (`_seed` 412-420, `_Writer` 448-473).
2. Makes Self for new memory, unless `make_self=False`. Existing memory without Self never gets one added here.
3. Writes `{"root": ...}` to `config.json`, creates any `--workspace` names, reindexes.
4. If `atlas.json` already existed, reports "Found existing Atlas memory" (a second computer joining).

`atlas create <name> --root <dir>` sets up with no Self and creates that workspace (`cli.py` 67-81). `atlas create self` adds Self later (`memory.add_self` 527-540).

Workspace names: lowercase letters, digits and hyphens; `self` and `me` are reserved (`NAME_RE`, `RESERVED_NAMES`, lines 22-23, check 199-200). Joining a team folder that already has `workspace.json` reports `joined` and leaves its files alone (lines 240, 247).

## Self is optional

`config.has_self` is just "does `<root>/self` exist" (201-203). Commands aimed at Self fail with `no_self` through `config.need_self` (206-212). `fetch` with no Self returns the workspace list and a hint instead of failing (`memory.load`, 610-615). Search, index, status and dreaming skip a missing Self folder. Never fall back to a team.

## Resolving the level

`config.resolve_target(root, ws)` (215-231): explicit `--ws`, else `ATLAS_WORKSPACE`, else the coding workspace whose linked repo contains the current folder (deepest repo wins, `coding_workspace_for` 182-198), else Self.

## Visibility

```mermaid
flowchart TD
    S[Self: AGENTS.md, me.md, memory.md] -->|me.md only, if reads_self| W[Personal workspace acme]
    S -->|AGENTS.md and Skills only| T[Team workspace team-one]
    W -.->|never| T
    W -.->|never| W2[Personal workspace globex]
```

| Reader | Sees | Code |
|---|---|---|
| Self | Self, `me`, and every workspace and team (search) | `memory._search_levels` 1571-1576 |
| Personal workspace | itself, plus `self/me.md` when `reads_self` contains `me.md` (default on create) | `_reads_me` 811-816, default at 217 |
| Team workspace | itself only for search; at session start also `self/AGENTS.md` and Self's skills | `_search_levels`, `load` 973-1031 |

`load` (session start) for a team never includes `me.md` or Self's `memory.md` (`_reads_me` returns False for teams). The Map lists other workspaces only when the target is Self (`map_for` 880-970). Link hints and page suggestions only look in the same level ([memory-lines.md](memory-lines.md)). Dreaming removes links that point only into another level ([dreaming.md](dreaming.md)).

Nothing from Self or a personal workspace is copied into a team by Atlas. Writes into a team pass the team guard ([secrets-and-team-guard.md](secrets-and-team-guard.md)).

## Pairing

A personal workspace can name its team: `"team": "<name>"` in its `atlas.json` entry, set by `atlas admin pair <personal> <team>` or `create --pair` (`memory.pair` 2676-2694, `create` 590-625). `load` then adds a "Team workspace" section saying to write there only when asked (636-639), and the team guard names the paired workspace in its error (896-900, 918-919).

## What `fetch` returns at session start

`atlas fetch` with no path calls `memory.load` (973-1031). Sections, in order: Self `AGENTS.md`, the level's `AGENTS.md`, Team workspace, Coding workspace, `me.md`, Map, `memory.md`, Skills, AI Toolkit counts, How to use Atlas (`templates/mcp_instructions.md`), Warnings. `[sensitive]` lines and files marked `sensitive: true` are dropped (`_without_sensitive` 853-858).

The Map (`map_for` 880-970) is built from the index and capped at 40 lines (`MAP_LINES`): reference files with a front matter `description`, overflow subjects with line counts and date span, person/event/topic counts, top 10 tags, the `#important` count, and (for Self) workspaces with their purpose.

## Status

`atlas admin status` (`memory.py` 301-358) reindexes, then reports each level's memory line count and missing fixed items, leftover `Skills/` folders, places, the last dream date on this computer (from `logs/dream-*.log`), and Claude Code settings files that already run the hook. `upkeep.dream_due` is true when no dream ran here in over 7 days.

Related: [write-path.md](write-path.md), [../04-db-schema.md](../04-db-schema.md) (level values), [coding-workspaces-and-hook.md](coding-workspaces-and-hook.md).
