# Installer (`install.py`)

`install.py` at the repo root is the one-line installer for the `atlas` command. It needs Python 3.10 or newer and nothing else: no git, no uv. It is standard library only and lives outside the package, so it can be piped straight from GitHub:

```
curl -LsSf https://raw.githubusercontent.com/navant/atlas/main/install.py | python3 -
(Invoke-WebRequest -Uri https://raw.githubusercontent.com/navant/atlas/main/install.py -UseBasicParsing).Content | py -
```

It never touches the memory folder.

## Flow

```mermaid
flowchart TD
    A[main] --> V{Python >= 3.10?}
    V -->|no| X[print how to get Python, exit 1]
    V -->|yes| U{--uninstall?}
    U -->|yes| UN[remove our link and data dir]
    U -->|no| C[create venv in data dir if missing]
    C --> P[pip install --upgrade --force-reinstall SOURCE]
    P --> L{link exists and not ours?}
    L -->|yes| K[leave it, tell the user]
    L -->|no| N[Windows: copy atlas.exe; else symlink]
    N --> Q[print version, PATH advice, Next]
```

## Locations

| What | Windows | macOS | Linux | Code |
|---|---|---|---|---|
| venv | `%APPDATA%\atlas-cli\venv` | `~/Library/Application Support/atlas-cli/venv` | `$XDG_DATA_HOME/atlas-cli/venv` (default `~/.local/share`) | `data_dir` 29-37 |
| command | `%APPDATA%\Python\Scripts\atlas.exe` (copy) | `~/.local/bin/atlas` (symlink) | same | `bin_dir` 40-44, 93-96 |

This venv folder (`atlas-cli`) is separate from Atlas's local data dir (`atlas`, which holds `config.json` and `atlas.db`).

## Options

| Flag | Effect | Code |
|---|---|---|
| (none) | install the latest PyPI release, `atlas-context` | `SOURCE` 22 |
| `--main` | install the `main` branch zip from GitHub (unreleased) | `MAIN_ZIP` 23, 130-131 |
| `--source X` | any pip target: package spec, zip URL, wheel, local folder. Default from `ATLAS_INSTALL_SOURCE` | 126-128 |
| `--uninstall` | remove the link (only if ours) and the whole data dir | `uninstall` 109-119 |

Running it again updates in place (`--upgrade --force-reinstall`).

## Safety rules

- `is_ours(link, venv)` (51-58): a symlink counts as ours if it points into our venv; a copied Windows launcher counts as ours if its bytes contain the venv path. Anything else is left alone, both on install and uninstall.
- If the venv cannot be created (for example Debian without `python3-venv`), it prints the fix and an alternative (uv) and exits 1.
- If the bin folder is not on PATH, it prints the exact command to add it for the user's shell (99-104).

## Relation to other install paths

- `pip install atlas-context` or `uv tool install atlas-context` install the same package.
- The Claude Code plugin runs `skills/atlas/scripts/atlas.py` with no install. The session-start hook prefers an installed `atlas` on PATH because the plugin cache path can change ([coding-workspaces-and-hook.md](coding-workspaces-and-hook.md)).

Tests: `tests/test_install.py` (offline; the real install needs the network).
