# Secrets, sensitive lines and the team guard

All of this lives in `skills/atlas/scripts/atlas_cli/scan.py`. Two classes of content:

- **Secret**: a key, token, password, card or ID number. A write that holds one is blocked. v1 has no secret store; keys belong in the user's password manager.
- **Sensitive**: allowed, but tagged `[sensitive]` and kept out of search, FTS, session start and other levels.

Findings carry a kind and a span, never the value (`Finding`, lines 20-24), so nothing reports or logs a secret.

## Secret detection

`find_secrets(text)` (114-156):

| Kind | Rule |
|---|---|
| `key_prefix` | AWS `AKIA...`, GitHub `ghp_`/`github_pat_`, Slack `xox?-` and webhook URLs, `sk-...`, Stripe `sk_/rk_live/test_`, `whsec_`, Google `AIza...`, GitLab `glpat-` (29-39, 47) |
| `private_key` | `-----BEGIN ... PRIVATE KEY-----` block (40-41) |
| `jwt` | `eyJ...eyJ...sig` (42) |
| `password_assign` | `secret=`, `token:`, `api_key=`, `password is X` and similar, when the value looks like a credential (`_credentialish` 94-100); `secret:<name>` references are allowed |
| `bearer` | `Bearer <16+ chars with a digit>` |
| `conn_string` | password in `scheme://user:pass@host` |
| `card` | 13 to 19 digits passing Luhn (`_luhn` 62-71) |
| `national_id` | `NNN-NN-NNNN` |
| `entropy` | 20+ char token with letters and digits and Shannon entropy 4.0 or more, excluding UUIDs, git hashes, paths, slugs, `(src: ...)`, `[[links]]`, URLs and `mail:` style refs (`_looks_random` 79-91) |

Overlaps are reported once (`_dedupe` 159-166). `find_known_keys` (103-111) runs only the prefix, private key and JWT rules; the AI Toolkit uses it for code files, where hashes and `api_key` names are normal. `redact` (169-176) replaces findings with `<secret>` (used by `admin init`).

## On every write

```mermaid
flowchart TD
    T[new text] --> S{find_secrets}
    S -->|hit| X[AtlasError secret_detected, nothing written]
    S -->|none| W{sensitive words in level settings?}
    W -->|match on a bullet| TAG["add [sensitive] before (src: ...)"]
    W -->|no| OK[write]
    TAG --> OK
```

- `check_write(text, dir)` (236-247): block on secrets; tag the text if it contains a sensitive word. Used by `settle` for the new line.
- `check_file_text(text, dir)` (250-265): the whole-file form used by `create`, `add` and `update` (`memory._ready`). Blocks on secrets, then tags each bullet that contains a sensitive word, unless the file is marked `sensitive: true`.
- Sensitive words come from the level's settings: `sensitive_words` in its `atlas.json` entry, Self's `self` entry, or a team's `workspace.json` (`sensitive_words` 189-192). Whole-word, case-insensitive (`find_sensitive` 181-186).
- The error message names the kinds found and never echoes the value.

## What `[sensitive]` changes

| Where | Effect | Code |
|---|---|---|
| Index | row kept in `lines` with `sensitive=1`, never in `text_fts` | `index.py` 139, 148 |
| Search | hidden unless `--sensitive`; then matched by substring | `index.py` 251-252, 267-271 |
| `fetch` | lines hidden unless `--sensitive`; session start drops them and files marked `sensitive: true` | `memory._without_sensitive` 853-858 |
| Map, link hints, tags | sensitive lines and files excluded | `memory.map_for`, `link_hints`, `tags` |
| Repeats and similar lines | never matched or merged | `memory.memory_bullets` 1877-1886 |
| Dreaming | never relinked, moved by overflow or split by year | `dream.py` 409, 646, 585 |

A whole file is sensitive with front matter `sensitive: true` (also `yes`, `on`).

## `atlas admin scan`

`scan_tree(ws=None, fix=True)` (304-384) walks every `.md` file of Self and each workspace (or one with `--ws`), skipping `.atlas` and `.git`, and files over 5 MB.

- Secrets: reported as `file:line kind`, never changed. The user removes them by hand.
- Sensitive words: missing `[sensitive]` tags are added to bullet lines, except in `AI-Toolkit/` (copies of other tools' setup) and in files marked sensitive. `--dry-run` reports only.
- If the file changed while scanning, nothing is written for it and an error asks to run again (354-362).
- Touched files are reindexed.

Dreaming runs this same function as its scan step with `fix=True` ([dreaming.md](dreaming.md)).

## Team guard

A team workspace should never get one person's private or confidential content unasked. `memory._team_guard` (`memory.py` 1663-1688) runs on `create`, `add` and `update` into a team level, and on `ai register` into a team (`toolkit.py` 545-549).

- Only lines not already in the old file are checked.
- `scan.team_flags` (222-233) checks each line, with its `(src: ...)` tail removed, for: `pay`, `health`, `HR`, `legal`, `money` (currency amounts, `5k`, `2 million`, fees, budget, pricing, rate card, contract value, margins), `contact` (email, phone numbers), a `[sensitive]` tag, or any of Self's sensitive words.
- A hit raises `team_sensitive`, names the kinds, and points at the paired personal workspace if there is one.
- With `--share`, the write goes through and each flagged new bullet gets `[sensitive]`.

Settling in a team also needs `--confirmed` for `same`, `replaced` and `rejected` ([memory-lines.md](memory-lines.md#settle)).

## Tests

`tests/test_scan.py` covers every pattern, common false positives, sensitive words, and `scan_tree`. Team guard tests are in `tests/test_memory.py` (`test_team_guard_*`). See [../06-other.md](../06-other.md#secret-tests).
