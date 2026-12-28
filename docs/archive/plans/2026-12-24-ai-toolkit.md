# AI Toolkit Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add `AI-Toolkit/` and the `atlas ai discover | register | list | migrate | install` commands (and their MCP tools), so any AI tool can share skills, rules, hooks and evals with every other tool, each item kept in one subfolder per tool convention.

**Architecture:** One new module, `atlas_cli/toolkit.py`, holds all toolkit logic. A JSON data file, `atlas_cli/templates/toolkit_conventions.json`, says where each tool keeps each kind and what its convention is. `cli.py` gets an `ai` command group; MCP tools are generated from the parser, so `mcp_server.py` does not change. Atlas only reads and writes inside the memory root; converting and installing into a tool is the AI's job.

**Tech Stack:** Python 3.10+, standard library only, pytest.

**Spec:** `docs/superpowers/specs/2026-12-24-ai-toolkit-design.md`

## Global Constraints

- Standard library only. No new dependencies.
- Python 3.10 floor (`requires-python = ">=3.10"`).
- Works on Windows, macOS and Linux: use `pathlib`, never hard-coded `/` in filesystem paths; write text with `files.write_text`.
- Folder name `AI-Toolkit`. Kinds, in this order: `skills`, `rules`, `hooks`, `evals`, `other`.
- Item names and convention ids: `^[a-z0-9][a-z0-9-]{0,63}$`.
- Item caps: 1 MB total, 50 files. Symlinks are not followed (skipped). Binary files are refused.
- Atlas never writes outside the memory root. `discover`, `list`, `migrate` and `install` write nothing.
- Every result is a dict with `"ok"` and `"message"`, as existing commands return. Errors are `AtlasError(code, message)`.
- No em or en dashes, and no ` -- ` in prose, in any doc or message text (existing tests enforce this for README).
- Commit messages and docs name no AI tool as author or co-author. No `Co-Authored-By` lines (see `AGENTS.md`).
- Tests isolate the home folder with the env var `ATLAS_TOOL_HOME` (read by `toolkit.tool_home()`), never the real home.
- After any change to shipped files, run `python3 scripts/build_plugin.py` so `dist/atlas.plugin` stays current (a test checks it).

## Review Focus

1. A tool's settings file that is missing, empty or not valid JSON: `discover` skips it and lists it under `warnings`, never crashes.
2. `register` of a folder holding a symlink pointing outside the folder: the link is skipped, nothing outside is copied.
3. A skill whose script contains a 40-character hex hash or a variable called `api_key`: registers fine (looser check for code). The same text in a `.md` file is blocked.
4. `install` or `migrate` for a name that exists at both Self and the workspace: the workspace copy wins, as `fetch` does for skills today.
5. `move-skills --apply` run twice, or when `AI-Toolkit/skills/<name>` already exists: second run moves nothing; the clash is skipped and reported, never overwritten.

---

## File Structure

| File | Responsibility |
|---|---|
| `skills/atlas/scripts/atlas_cli/toolkit.py` (new) | Everything toolkit: conventions loading, item paths, hashing, file checks, discover, register, list, migrate, install, move-skills |
| `skills/atlas/scripts/atlas_cli/templates/toolkit_conventions.json` (new) | Per-tool paths and convention text |
| `skills/atlas/scripts/atlas_cli/scan.py` | New `find_known_keys`; `scan_tree` stops tagging inside `AI-Toolkit/` |
| `skills/atlas/scripts/atlas_cli/dream.py` | `_Unit.md_files` skips `AI-Toolkit/` |
| `skills/atlas/scripts/atlas_cli/memory.py` | `_skills` reads `AI-Toolkit/skills/` too; `load` adds the toolkit count line; `_make_level` creates the kind subfolders |
| `skills/atlas/scripts/atlas_cli/config.py` | Default `folders` uses `AI-Toolkit` in place of `Skills` |
| `skills/atlas/scripts/atlas_cli/cli.py` | `ai` command group; `admin move-skills` |
| `pyproject.toml` | Ship `templates/*.json` |
| `tests/test_toolkit.py` (new) | All toolkit tests |
| `skills/atlas/SKILL.md`, `skills/atlas/references/commands.md`, `README.md`, `docs/GUIDE.md`, `docs/CONTEXT-ARCHITECTURE.md` | Docs |

---

### Task 1: Conventions table and toolkit basics

**Files:**
- Create: `skills/atlas/scripts/atlas_cli/toolkit.py`
- Create: `skills/atlas/scripts/atlas_cli/templates/toolkit_conventions.json`
- Modify: `pyproject.toml` (`package-data`: add `"templates/*.json"`)
- Test: `tests/test_toolkit.py`

**Interfaces:**
- Produces:
  - `KINDS: tuple[str, ...] = ("skills", "rules", "hooks", "evals", "other")`
  - `MAIN_FILE: dict[str, str] = {"skills": "SKILL.md", "rules": "rule.md", "hooks": "hook.md", "evals": "eval.md", "other": "item.md"}`
  - `conventions() -> list[dict]`: the parsed JSON list.
  - `convention(tool_id: str) -> dict`: one entry; raises `AtlasError("bad_convention", ...)` naming the known ids.
  - `tool_home() -> Path`: `Path(os.environ["ATLAS_TOOL_HOME"])` if set, else `Path.home()`.
  - `check_name(name: str, what: str) -> str`: validates against the name regex; raises `AtlasError("bad_name", ...)`.
  - `toolkit_dir(level_dir: Path) -> Path`: `level_dir / "AI-Toolkit"`.
  - `item_dir(level_dir: Path, kind: str, name: str) -> Path`.
  - `tree_hash(folder: Path) -> str`: sha256 hex over sorted `(posix relative path, NUL, bytes, NUL)` of every regular file.

JSON entry shape (one per tool; ids `claude-code`, `codex`, `gemini-cli`, `grok`, `cursor`, `windsurf`, `copilot`, `opencode`, and last `generic`, a tool-neutral convention with empty paths, used for skills moved from the old `Skills/` folder):

```json
{"id": "claude-code", "tool": "Claude Code",
 "skills": {"paths": ["~/.claude/skills/*/SKILL.md", ".claude/skills/*/SKILL.md"], "convention": "..."},
 "rules":  {"paths": ["~/.claude/CLAUDE.md", ".claude/rules/*.md"], "convention": "..."},
 "hooks":  {"file": "~/.claude/settings.json", "shape": "claude-settings", "convention": "..."},
 "evals":  {"paths": [], "convention": ""},
 "other":  {"paths": [], "convention": ""}}
```

Paths starting `~/` are under `tool_home()`; other paths are under the `--from` project folder. Only `"shape": "claude-settings"` is parsed for hooks in this version; a tool with no `hooks.file` has no hook discovery. Check each tool's paths and convention text against its current docs while writing the file.

- [ ] **Step 1: Write failing tests**

```python
from atlas_cli import toolkit
from atlas_cli.config import AtlasError

def test_conventions_cover_the_first_tools():
    ids = [c["id"] for c in toolkit.conventions()]
    assert ids == ["claude-code", "codex", "gemini-cli", "grok", "cursor", "windsurf", "copilot", "opencode", "generic"]
    for c in toolkit.conventions():
        assert set(toolkit.KINDS) <= set(c)

def test_unknown_convention_is_refused():
    with pytest.raises(AtlasError) as e:
        toolkit.convention("nope")
    assert e.value.code == "bad_convention" and "claude-code" in e.value.message

@pytest.mark.parametrize("bad", ["", "Pdf", "a b", "../x", "-x", "x" * 65])
def test_bad_names_are_refused(bad):
    with pytest.raises(AtlasError):
        toolkit.check_name(bad, "item")

def test_tree_hash_is_order_and_platform_stable(tmp_path):
    (tmp_path / "b").mkdir(); (tmp_path / "b" / "x.txt").write_bytes(b"1")
    (tmp_path / "a.md").write_bytes(b"2")
    h = toolkit.tree_hash(tmp_path)
    assert len(h) == 64 and h == toolkit.tree_hash(tmp_path)
    (tmp_path / "a.md").write_bytes(b"3")
    assert toolkit.tree_hash(tmp_path) != h

def test_tool_home_follows_env(tmp_path, monkeypatch):
    monkeypatch.setenv("ATLAS_TOOL_HOME", str(tmp_path))
    assert toolkit.tool_home() == tmp_path
```

- [ ] **Step 2:** Run `.venv/bin/python -m pytest tests/test_toolkit.py -q`. Expected: FAIL, `toolkit` does not exist.
- [ ] **Step 3:** Implement the names above in `toolkit.py`; load the JSON from `memory.TEMPLATES` style path (`Path(__file__).parent / "templates" / "toolkit_conventions.json"`, as `memory._template` reads templates) and cache it. Add `"templates/*.json"` to `package-data`.
- [ ] **Step 4:** Run the same command. Expected: PASS.
- [ ] **Step 5:** Commit: `git commit -m "AI Toolkit: conventions table and basics"`.

---

### Task 2: File checks for register (looser for code)

**Files:**
- Modify: `skills/atlas/scripts/atlas_cli/scan.py`
- Modify: `skills/atlas/scripts/atlas_cli/toolkit.py`
- Test: `tests/test_toolkit.py`

**Interfaces:**
- Consumes: Task 1.
- Produces:
  - `scan.find_known_keys(text: str) -> list[Finding]`: only `_KEY_PREFIX`, `_SLACK_HOOK`, `_PRIVATE_KEY`, `_JWT` matches.
  - `toolkit.TEXT_SUFFIXES = {".md", ".markdown", ".txt"}`
  - `toolkit.collect(src: Path) -> dict[str, bytes]`: relative posix path to bytes, for a file or folder. Skips symlinks and `.git`/`.atlas` folders. Raises `AtlasError("too_big", ...)` over 1 MB total or 50 files.
  - `toolkit.check_files(found: dict[str, bytes]) -> None`: a file with a NUL byte or invalid UTF-8 raises `AtlasError("binary_file", ...)` naming it. Text suffixes use `scan.find_secrets`; any other suffix uses `scan.find_known_keys`. A hit raises `AtlasError("secret_detected", ...)` naming `file:line` and the kind, never the value.

- [ ] **Step 1: Write failing tests**

```python
def _files(**kw):
    return {k.replace("__", "/").replace("_md", ".md").replace("_py", ".py"): v.encode() for k, v in kw.items()}

def test_code_files_get_the_looser_check():
    toolkit.check_files({"build.py": b'api_key = os.environ["X"]\nsha = "' + b"a" * 40 + b'"\n'})

def test_markdown_gets_the_full_check():
    with pytest.raises(AtlasError) as e:
        toolkit.check_files({"SKILL.md": b"password = Hunter2pass99\n"})
    assert e.value.code == "secret_detected" and "SKILL.md:1" in e.value.message and "Hunter2" not in e.value.message

def test_known_key_in_code_is_blocked():
    with pytest.raises(AtlasError) as e:
        toolkit.check_files({"x.py": b'k = "AKIA' + b"A" * 16 + b'"\n'})
    assert e.value.code == "secret_detected" and "x.py:1" in e.value.message

def test_binary_is_refused():
    with pytest.raises(AtlasError) as e:
        toolkit.check_files({"logo.png": b"\x89PNG\x00\x01"})
    assert e.value.code == "binary_file"

def test_collect_skips_symlinks_and_caps_size(tmp_path):
    src = tmp_path / "s"; src.mkdir(); (src / "SKILL.md").write_text("hi")
    outside = tmp_path / "secret.txt"; outside.write_text("x")
    try:
        (src / "link.txt").symlink_to(outside)
    except OSError:
        pytest.skip("no symlinks here")
    assert set(toolkit.collect(src)) == {"SKILL.md"}
    (src / "big.md").write_bytes(b"x" * 1_100_000)
    with pytest.raises(AtlasError) as e:
        toolkit.collect(src)
    assert e.value.code == "too_big"
```

- [ ] **Step 2:** Run `.venv/bin/python -m pytest tests/test_toolkit.py -q -k "check or collect"`. Expected: FAIL.
- [ ] **Step 3:** Implement `find_known_keys` in `scan.py` and `collect`, `check_files` in `toolkit.py`.
- [ ] **Step 4:** Run the same command, then the full suite. Expected: PASS.
- [ ] **Step 5:** Commit: `git commit -m "AI Toolkit: file checks, looser for code"`.

---

### Task 3: Register from a path or text, and list

**Files:**
- Modify: `skills/atlas/scripts/atlas_cli/toolkit.py`
- Test: `tests/test_toolkit.py`

**Interfaces:**
- Consumes: Tasks 1 and 2; `config.get_root`, `config.resolve_target`, `config.self_dir`, `files.history_append`, `files.today`, `memory._team_guard` (via a small public wrapper `memory.team_guard(root, target, text, share)` that calls it; add the wrapper).
- Produces:
  - `register(source: str | None, kind: str, *, name: str | None = None, tool: str | None = None, convention: str | None = None, description: str | None = None, with_files: list[str] | None = None, text: str | None = None, ws: str | None = None, update: bool = False, share: bool = False) -> dict`
    - `source` is a file or folder path, or a discover id (Task 4), or `None` when `text` is given.
    - `text` is written as `MAIN_FILE[kind]`.
    - The convention is `convention`, else `tool`, else (for an id) the id's tool, else `AtlasError("bad_arguments", ...)`.
    - `name` defaults to the folder name, or the file stem, lowercased with spaces and `_` turned into `-`.
    - Writes `<level>/AI-Toolkit/<kind>/<name>/<convention>/...` and `toolkit.json`.
    - The same convention already present: `AtlasError("item_exists", ...)` unless `update`, which moves the old subfolder to `Archive/versions/AI-Toolkit/<kind>/<name>/<convention>-<date>/` and appends a history row (as `memory.update` does).
    - A new convention for an existing item is added beside the others; `origin` stays.
    - A team workspace target: every text file goes through `memory.team_guard` (`share` passed on).
    - Returns `{"ok": True, "status": "registered" | "updated", "kind", "name", "convention", "path", "files", "message"}`.
  - `toolkit.json` shape, exactly as in the spec: `name`, `kind`, `description`, `origin`, `conventions: {<id>: {source_path?, registered | migrated, migrated_from?, sha256, files}}`. Hooks add `event`, `matcher`, `command` inside the convention entry (Task 4 fills them).
  - `list_items(kind: str | None = None, ws: str | None = None) -> dict`: `{"ok", "items": [{"name", "kind", "description", "origin", "conventions": [ids], "level", "path"}], "message"}`. Reads Self, then the workspace; on a `(kind, name)` clash the workspace wins.
  - `find_item(name: str, kind: str | None, ws: str | None) -> tuple[Path, dict]`: item folder and parsed `toolkit.json`, workspace first, then Self. `AtlasError("item_missing", ...)` or, if the name is in more than one kind and `kind` is not given, `AtlasError("ambiguous", ...)` listing the kinds.

- [ ] **Step 1: Write failing tests** (use `memory.setup(root, ["alpha"])`; make a source skill in `tmp_path`)

```python
def test_register_folder_writes_convention_subfolder_and_manifest(root, tmp_path):
    memory.setup(root, ["alpha"])
    src = tmp_path / "PDF Report"; src.mkdir()
    (src / "SKILL.md").write_text("---\nname: pdf-report\ndescription: Branded PDF\n---\nSteps\n")
    r = toolkit.register(str(src), "skills", tool="claude-code", description="Branded PDF")
    item = root / "self" / "AI-Toolkit" / "skills" / "pdf-report"
    assert r["status"] == "registered" and (item / "claude-code" / "SKILL.md").exists()
    m = json.loads((item / "toolkit.json").read_text())
    assert m["origin"] == "claude-code" and m["conventions"]["claude-code"]["files"] == ["SKILL.md"]
    assert m["conventions"]["claude-code"]["sha256"] == toolkit.tree_hash(item / "claude-code")

def test_same_convention_twice_needs_update(root, tmp_path): ...
    # second register -> AtlasError item_exists; with update=True -> status "updated",
    # old copy under self/Archive/versions/AI-Toolkit/skills/pdf-report/claude-code-2026-12-22/

def test_second_convention_is_added_beside_the_first(root, tmp_path): ...
    # register with convention="codex" -> conventions has both ids, origin still "claude-code"

def test_register_text_as_a_rule(root):
    memory.setup(root)
    toolkit.register(None, "rules", name="no-ai-coauthor", tool="claude-code", text="- Never add an AI co-author.\n")
    assert (root / "self/AI-Toolkit/rules/no-ai-coauthor/claude-code/rule.md").read_text().startswith("- Never")

def test_register_into_team_goes_through_the_guard(root, tmp_path): ...
    # memory.create("acme-team", "team", path=tmp_path/"shared"); text "- Ana's salary is 90k" -> AtlasError team_sensitive;
    # with share=True -> registered

def test_list_prefers_the_workspace_copy(root, tmp_path): ...
    # register same name at Self and ws="alpha"; list_items(ws="alpha") -> one item, level "alpha"
```

Write the `...` tests out in full with the assertions given in their comments.

- [ ] **Step 2:** Run `.venv/bin/python -m pytest tests/test_toolkit.py -q -k "register or list"`. Expected: FAIL.
- [ ] **Step 3:** Implement `register`, `list_items`, `find_item`, and `memory.team_guard`.
- [ ] **Step 4:** Run the same command, then the full suite. Expected: PASS.
- [ ] **Step 5:** Commit: `git commit -m "AI Toolkit: register and list"`.

---

### Task 4: Discover, ids, hooks and extra files

**Files:**
- Modify: `skills/atlas/scripts/atlas_cli/toolkit.py`
- Test: `tests/test_toolkit.py`

**Interfaces:**
- Consumes: Tasks 1 to 3.
- Produces:
  - `discover(tool: str | None = None, from_path: str | None = None, ws: str | None = None) -> dict`: `{"ok", "candidates": [{"id", "kind", "name", "tool", "path", "status"}], "warnings": [str], "message"}`.
    - Ids: `<tool>:<kind>:<name>` for files and folders (a skill's id names its folder); `<tool>:hooks:<Event>:<index>` for hooks, index being the position of the matcher group in `hooks.<Event>`.
    - `status`: `"new"` (no such item, or item without this convention), `"registered"` (hash equal), `"changed"` (hash differs). The hash of a file or folder candidate is `tree_hash` of what `collect` would copy; for a hook, the sha256 of its generated `hook.md`.
    - A missing, empty or invalid settings file goes to `warnings`, never raises.
  - `resolve_id(item_id: str, from_path: str | None) -> dict`: `{"kind", "tool", "name", "path" | None, "hook": {"event", "matcher", "command", "commands": [str]} | None}`; `AtlasError("bad_id", ...)` when it does not resolve.
  - `register` accepts an id as `source`. For a hook id it writes `hook.md` (event, matcher, each command in a fenced block, a "What it does" line left for the AI to fill) and puts `event`, `matcher`, `command` (first command) in the convention entry. Default hook name: `<event lowercased>-<basename of first command word without extension>`, made a valid name.
  - `with_files` (`--with`, repeatable): files copied into the convention subfolder beside the main file; each must be a regular file under `tool_home()` or `from_path`, else `AtlasError("bad_path", ...)`.

- [ ] **Step 1: Write failing tests** (set `ATLAS_TOOL_HOME` to a tmp folder and build a fake `~/.claude`)

```python
def _fake_claude(home):
    (home / ".claude/skills/pdf-report").mkdir(parents=True)
    (home / ".claude/skills/pdf-report/SKILL.md").write_text("---\nname: pdf-report\n---\nx\n")
    (home / ".claude/CLAUDE.md").write_text("- Short answers.\n")
    (home / ".claude/hooks").mkdir()
    (home / ".claude/hooks/scan.sh").write_text("echo ok\n")
    (home / ".claude/settings.json").write_text(json.dumps({"hooks": {"PreToolUse": [
        {"matcher": "Bash", "hooks": [{"type": "command", "command": "~/.claude/hooks/scan.sh"}]}]}}))

def test_discover_lists_skills_rules_and_hooks(root, tmp_path, monkeypatch):
    home = tmp_path / "h"; _fake_claude(home); monkeypatch.setenv("ATLAS_TOOL_HOME", str(home))
    memory.setup(root)
    ids = {c["id"]: c["status"] for c in toolkit.discover(tool="claude-code")["candidates"]}
    assert ids == {"claude-code:skills:pdf-report": "new", "claude-code:rules:claude": "new",
                   "claude-code:hooks:PreToolUse:0": "new"}

def test_discover_status_registered_then_changed(root, tmp_path, monkeypatch): ...
    # register "claude-code:skills:pdf-report" -> status "registered"; edit SKILL.md -> "changed"

def test_register_hook_by_id_with_its_script(root, tmp_path, monkeypatch): ...
    # register("claude-code:hooks:PreToolUse:0", "hooks", with_files=[str(home/".claude/hooks/scan.sh")])
    # -> self/AI-Toolkit/hooks/pretooluse-scan/claude-code/{hook.md,scan.sh}; hook.md contains the command;
    # toolkit.json convention entry has event "PreToolUse", matcher "Bash"

def test_broken_settings_file_is_a_warning(root, tmp_path, monkeypatch): ...
    # settings.json = "{not json" -> discover ok, no hook candidates, one warning naming settings.json

def test_with_file_outside_home_is_refused(root, tmp_path, monkeypatch): ...
    # with_files=[str(tmp_path/"elsewhere.sh")] -> AtlasError bad_path
```

Write the `...` tests out in full with the assertions given in their comments.

- [ ] **Step 2:** Run `.venv/bin/python -m pytest tests/test_toolkit.py -q -k "discover or hook or with_file"`. Expected: FAIL.
- [ ] **Step 3:** Implement `discover`, `resolve_id` and the id, hook and `with_files` branches of `register`.
- [ ] **Step 4:** Run the same command, then the full suite. Expected: PASS.
- [ ] **Step 5:** Commit: `git commit -m "AI Toolkit: discover, ids and hooks"`.

---

### Task 5: Migrate and install

**Files:**
- Modify: `skills/atlas/scripts/atlas_cli/toolkit.py`
- Test: `tests/test_toolkit.py`

**Interfaces:**
- Consumes: Tasks 1 to 4 (`find_item`, `list_items`, `convention`).
- Produces:
  - `migrate(name: str | None, to: str, *, from_: str | None = None, kind: str | None = None, ws: str | None = None) -> dict`:
    - With a name: `{"ok", "items": [one entry], "message"}`. Entry: `{"name", "kind", "from", "to", "files": {rel: text}, "from_convention": str, "to_convention": str, "save_with": "atlas ai register <folder> --kind <kind> --name <name> --convention <to>"}`. `from` is `from_`, else the item's `origin`.
    - `to` already present: entry gets `"status": "exists"` and no files.
    - `from_` not present on the item: `AtlasError("bad_convention", ...)`.
    - Without a name: one entry per item (filtered by `kind`) that lacks `to`.
    - `to` and `from_` must be known convention ids.
  - `install(name: str, tool: str, *, kind: str | None = None, ws: str | None = None) -> dict`:
    - Present: `{"ok": True, "status": "ready", "name", "kind", "convention": tool, "files": {rel: text}, "toolkit": manifest, "where": the tool's paths for that kind, "convention_text": str, "message"}`. For a hook, `message` starts with `Runs: <command>` on its first line.
    - Missing: `{"ok": True, "status": "missing_convention", "available": [ids], "message": "... Run: atlas ai migrate <name> --to <tool>"}`.
  - Both write nothing.

- [ ] **Step 1: Write failing tests**

```python
def test_migrate_hands_over_source_and_both_conventions(root, tmp_path): ...
    # register pdf-report as claude-code; migrate("pdf-report", "codex") -> items[0]["from"] == "claude-code",
    # "SKILL.md" in files, to_convention == toolkit.convention("codex")["skills"]["convention"],
    # and no codex/ folder was created

def test_migrate_with_explicit_source(root, tmp_path): ...
    # add a codex convention; migrate(..., to="gemini-cli", from_="codex") -> from == "codex"

def test_migrate_all_lists_only_items_missing_the_target(root, tmp_path): ...
    # two skills, one already has codex -> migrate(None, "codex") returns only the other

def test_install_returns_the_matching_convention(root, tmp_path): ...
    # install("pdf-report", "claude-code") -> status "ready", files has SKILL.md, where == claude-code skills paths

def test_install_missing_convention_points_to_migrate(root, tmp_path): ...
    # install("pdf-report", "codex") -> status "missing_convention", "atlas ai migrate pdf-report --to codex" in message

def test_install_hook_shows_the_command_first(root, tmp_path, monkeypatch): ...
    # register the fake hook (Task 4); install(..., "claude-code")["message"].splitlines()[0] == "Runs: ~/.claude/hooks/scan.sh"

def test_workspace_copy_wins_for_install(root, tmp_path): ...
    # same name at Self and alpha with different SKILL.md text -> install(ws="alpha") returns alpha's text
```

Write the `...` tests out in full with the assertions given in their comments.

- [ ] **Step 2:** Run `.venv/bin/python -m pytest tests/test_toolkit.py -q -k "migrate or install"`. Expected: FAIL.
- [ ] **Step 3:** Implement `migrate` and `install`.
- [ ] **Step 4:** Run the same command, then the full suite. Expected: PASS.
- [ ] **Step 5:** Commit: `git commit -m "AI Toolkit: migrate and install"`.

---

### Task 6: `atlas ai` commands and MCP tools

**Files:**
- Modify: `skills/atlas/scripts/atlas_cli/cli.py`
- Test: `tests/test_toolkit.py`

**Interfaces:**
- Consumes: Tasks 3 to 5.
- Produces, in a new `_register_ai(sub, common)` called from `build_parser` after `_register_core`:
  - `atlas ai discover [--tool T] [--from PATH] [--ws]`
  - `atlas ai register [source] --kind {skills,rules,hooks,evals,other} [--name] [--tool] [--convention] [--description] [--with FILE ...] [--text] [--ws] [--update] [--share]` (`--with` uses `action="append"`, dest `with_files`; text from `--text` or stdin via `_content`)
  - `atlas ai list [--kind] [--ws]`
  - `atlas ai migrate [name] --to T [--from T] [--kind] [--ws]` (`--from` dest `from_`)
  - `atlas ai install name --tool T [--kind] [--ws]`
  - Help texts say "the AI asks the user before" for register and install. The `ai` group help: `"AI Toolkit: share skills, rules, hooks and evals between AI tools"`.
  - Resulting MCP tool names: `atlas_ai_discover`, `atlas_ai_register`, `atlas_ai_list`, `atlas_ai_migrate`, `atlas_ai_install`.

- [ ] **Step 1: Write failing tests**

```python
def test_ai_commands_become_mcp_tools():
    from atlas_cli import mcp_server
    names = {t["name"] for t in mcp_server.build_tools()}
    assert {"atlas_ai_discover", "atlas_ai_register", "atlas_ai_list", "atlas_ai_migrate", "atlas_ai_install"} <= names

def test_cli_register_and_list_round_trip(root, tmp_path, capsys):
    memory.setup(root)
    src = tmp_path / "s"; src.mkdir(); (src / "SKILL.md").write_text("x\n")
    assert cli.main(["ai", "register", str(src), "--kind", "skills", "--name", "s1", "--tool", "codex"]) == 0
    assert cli.main(["ai", "list", "--json"]) == 0
    assert '"s1"' in capsys.readouterr().out
```

- [ ] **Step 2:** Run `.venv/bin/python -m pytest tests/test_toolkit.py -q -k "ai_commands or round_trip"`. Expected: FAIL.
- [ ] **Step 3:** Add `_register_ai`.
- [ ] **Step 4:** Run the same command, then the full suite. Expected: PASS.
- [ ] **Step 5:** Commit: `git commit -m "AI Toolkit: atlas ai commands"`.

---

### Task 7: Session start, new levels, dream and scan

**Files:**
- Modify: `skills/atlas/scripts/atlas_cli/memory.py` (`_skills`, `load`, `_make_level`)
- Modify: `skills/atlas/scripts/atlas_cli/config.py:83`
- Modify: `skills/atlas/scripts/atlas_cli/dream.py` (`_Unit.md_files`)
- Modify: `skills/atlas/scripts/atlas_cli/scan.py` (`scan_tree`)
- Modify: `tests/test_config.py:83`, `tests/test_memory.py:650`
- Test: `tests/test_toolkit.py`

**Interfaces:**
- Consumes: Task 3 (`toolkit.json` shape).
- Produces:
  - Default `folders`: `["Projects", "Areas", "Resources", "Archive", "AI-Toolkit"]`.
  - `_make_level`: when a folder in `folders` is `"AI-Toolkit"`, also create its five kind subfolders.
  - `_skills(base, level)`: legacy `Skills/*/SKILL.md` plus `AI-Toolkit/skills/<name>/<origin>/SKILL.md` (origin from `toolkit.json`); the toolkit copy wins on a name clash. Same dict shape as today.
  - `load`: after the Skills part, if the target level or Self has rules, hooks or evals, add `=== AI Toolkit ===\n<n> rules, <n> hooks, <n> evals. See: atlas ai list`. The `skills` key in the result is unchanged.
  - `dream._Unit.md_files` skips files whose first relative part is `"AI-Toolkit"`.
  - `scan_tree` still reports secrets in `AI-Toolkit/` but never tags or rewrites files there.

- [ ] **Step 1: Write failing tests**

```python
def test_new_levels_get_the_toolkit_folders(root):
    memory.setup(root, ["alpha"])
    for lvl in (root / "self", root / "workspaces" / "alpha"):
        assert all((lvl / "AI-Toolkit" / k).is_dir() for k in toolkit.KINDS)
        assert not (lvl / "Skills").exists()

def test_fetch_lists_toolkit_and_legacy_skills(root, tmp_path): ...
    # a legacy self/Skills/old/SKILL.md and a registered pdf-report -> load()["skills"] names both;
    # a registered rule -> "1 rules" in load()["message"]

def test_dream_leaves_the_toolkit_alone(root, tmp_path): ...
    # register a skill whose SKILL.md has no front matter and mentions an existing page title;
    # run dream; file bytes unchanged and discover/hash status still "registered"

def test_scan_reports_but_does_not_tag_in_the_toolkit(root, tmp_path): ...
    # sensitive word configured; register a rule containing it; scan_tree(); file unchanged
```

Write the `...` tests out in full with the assertions given in their comments. Update the two existing tests that assert `"Skills"` in the default folders.

- [ ] **Step 2:** Run `.venv/bin/python -m pytest tests/test_toolkit.py -q -k "levels or fetch or dream or scan"`. Expected: FAIL.
- [ ] **Step 3:** Implement the changes above.
- [ ] **Step 4:** Run the full suite. Expected: PASS.
- [ ] **Step 5:** Commit: `git commit -m "AI Toolkit: session start, new levels, dream and scan"`.

---

### Task 8: `atlas admin move-skills`

**Files:**
- Modify: `skills/atlas/scripts/atlas_cli/toolkit.py`
- Modify: `skills/atlas/scripts/atlas_cli/cli.py` (`_register_core_admin`)
- Modify: `skills/atlas/scripts/atlas_cli/memory.py` (`status`: add a problem line per level that still has `Skills/`)
- Test: `tests/test_toolkit.py`

**Interfaces:**
- Consumes: Tasks 1, 3, 7.
- Produces:
  - `move_skills(*, ws: str | None = None, apply: bool = False, undo: bool = False) -> dict`: `{"ok", "moves": [{"level", "from", "to"}], "skipped": [{"level", "name", "reason"}], "applied": bool, "message"}`.
    - Levels: Self and every personal workspace; a team workspace only when named with `ws`.
    - Each `<level>/Skills/<name>/` goes to `<level>/AI-Toolkit/skills/<name>/generic/`, with a `toolkit.json` whose origin is `"generic"` (the `generic` convention from Task 1).
    - Name already in `AI-Toolkit/skills/`: skipped with reason `"exists"`. Invalid name: skipped with reason `"bad_name"`.
    - With `apply`: moves, removes the empty `Skills/`, replaces `"Skills"` with `"AI-Toolkit"` in `atlas.json` `folders` once, and writes `<level>/.atlas/move-skills.json` (`{"date", "moved": [names], "folders_changed": bool}`).
    - Without `apply`: plan only.
    - `undo`: reads each record, moves the folders back, removes the `toolkit.json` it wrote, restores `folders` if it changed them, deletes the record.
  - CLI: `atlas admin move-skills [--ws] [--apply] [--undo]`.
  - `status()` adds `"<level>: still has Skills/. Run: atlas admin move-skills"` to its problems.

- [ ] **Step 1: Write failing tests**

```python
def test_move_skills_plans_then_applies_then_undoes(root): ...
    # legacy self/Skills/weekly/SKILL.md; move_skills() -> 1 move, nothing moved on disk;
    # apply=True -> self/AI-Toolkit/skills/weekly/generic/SKILL.md exists, no self/Skills, atlas.json folders has "AI-Toolkit";
    # undo=True -> self/Skills/weekly/SKILL.md back, folders back to "Skills"

def test_move_skills_twice_moves_nothing(root): ...
def test_move_skills_skips_a_clash(root): ...
    # same name already registered -> skipped reason "exists", legacy folder untouched
def test_move_skills_leaves_team_folders_unless_named(root, tmp_path): ...
def test_status_reports_leftover_skills(root): ...
```

Write the `...` tests out in full with the assertions given in their comments.

- [ ] **Step 2:** Run `.venv/bin/python -m pytest tests/test_toolkit.py -q -k "move_skills or leftover"`. Expected: FAIL.
- [ ] **Step 3:** Implement `move_skills`, the CLI entry and the status line.
- [ ] **Step 4:** Run the full suite. Expected: PASS.
- [ ] **Step 5:** Commit: `git commit -m "AI Toolkit: move existing Skills folders"`.

---

### Task 9: Skill text, docs and plugin

**Files:**
- Modify: `skills/atlas/SKILL.md`: a short "AI Toolkit" section and new triggers ("register my skills", "what's in my AI toolkit", "install X from my toolkit", "migrate X to Codex").
- Modify: `skills/atlas/references/commands.md`: the five `atlas ai` commands and `admin move-skills`.
- Modify: `skills/atlas/references/formats.md:82`: `Skills/<name>/SKILL.md` becomes `AI-Toolkit/skills/<name>/<convention>/SKILL.md`.
- Modify: `README.md`: a short "AI Toolkit" section after "Add new workspaces", with the five commands and the confirm-before-write rule.
- Modify: `docs/GUIDE.md` and `docs/CONTEXT-ARCHITECTURE.md`: every `Skills\` mention, plus an "AI Toolkit" section in the guide.
- Rebuild: `dist/atlas.plugin`.

The SKILL.md section must tell the AI:
1. Register: call `atlas_ai_discover`, show each candidate, register only the ones the user says yes to. For a hook, show the command it runs.
2. Install: call `atlas_ai_install`; if `missing_convention`, offer `atlas_ai_migrate`. Show the files and where they will go, write them only after a yes. For a hook, show `Runs: ...` first.
3. Migrate: convert using both convention texts, show the result, and on a yes save it with the returned `save_with` command.
4. Never install or register without the user's yes in this conversation.

- [ ] **Step 1:** Edit the files above.
- [ ] **Step 2:** Run `python3 scripts/build_plugin.py`, then `.venv/bin/python -m pytest -q`. Expected: PASS, including the README punctuation and plugin freshness tests.
- [ ] **Step 3:** Commit: `git commit -m "AI Toolkit: skill text and docs"`.
