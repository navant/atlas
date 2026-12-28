from pathlib import Path
import json

import pytest

from atlas_cli import cli, memory, toolkit
from atlas_cli.config import AtlasError


# ---------------------------------------------------------------- task 1: basics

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
    (tmp_path / "b").mkdir()
    (tmp_path / "b" / "x.txt").write_bytes(b"1")
    (tmp_path / "a.md").write_bytes(b"2")
    h = toolkit.tree_hash(tmp_path)
    assert len(h) == 64 and h == toolkit.tree_hash(tmp_path)
    (tmp_path / "a.md").write_bytes(b"3")
    assert toolkit.tree_hash(tmp_path) != h


def test_tool_home_follows_env(tmp_path, monkeypatch):
    monkeypatch.setenv("ATLAS_TOOL_HOME", str(tmp_path))
    assert toolkit.tool_home() == tmp_path


# ---------------------------------------------------------------- task 2: file checks

def test_code_files_get_the_looser_check():
    toolkit.check_files({"build.py": b'api_key = os.environ["X"]\nsha = "' + b"a" * 40 + b'"\n'})


def test_markdown_gets_the_full_check():
    with pytest.raises(AtlasError) as e:
        toolkit.check_files({"SKILL.md": b"password = Hunter2pass99\n"})
    assert e.value.code == "secret_detected" and "SKILL.md:1" in e.value.message and "Hunter2" not in e.value.message


def test_known_key_in_code_is_blocked():
    with pytest.raises(AtlasError) as e:
        toolkit.check_files({"x.py": b'\nk = "AKIA' + b"A" * 16 + b'"\n'})
    assert e.value.code == "secret_detected" and "x.py:2" in e.value.message


def test_binary_is_refused():
    with pytest.raises(AtlasError) as e:
        toolkit.check_files({"logo.png": b"\x89PNG\x00\x01"})
    assert e.value.code == "binary_file" and "logo.png" in e.value.message


def test_collect_skips_symlinks_and_caps_size(tmp_path):
    src = tmp_path / "s"
    src.mkdir()
    (src / "SKILL.md").write_text("hi")
    outside = tmp_path / "secret.txt"
    outside.write_text("x")
    try:
        (src / "link.txt").symlink_to(outside)
    except OSError:
        pytest.skip("no symlinks here")
    assert set(toolkit.collect(src)) == {"SKILL.md"}
    (src / "big.md").write_bytes(b"x" * 1_100_000)
    with pytest.raises(AtlasError) as e:
        toolkit.collect(src)
    assert e.value.code == "too_big"


def test_collect_caps_file_count(tmp_path):
    for i in range(51):
        (tmp_path / f"f{i}.md").write_text("x")
    with pytest.raises(AtlasError) as e:
        toolkit.collect(tmp_path)
    assert e.value.code == "too_big"


# ---------------------------------------------------------------- task 3: register and list

def _skill_src(tmp_path, folder="PDF Report", body="Steps\n"):
    src = tmp_path / folder
    src.mkdir(parents=True, exist_ok=True)
    (src / "SKILL.md").write_text("---\nname: pdf-report\ndescription: Branded PDF\n---\n" + body)
    return src


def test_register_folder_writes_convention_subfolder_and_manifest(root, tmp_path):
    memory.setup(root, ["alpha"])
    r = toolkit.register(str(_skill_src(tmp_path)), "skills", tool="claude-code", description="Branded PDF")
    item = root / "self" / "AI-Toolkit" / "skills" / "pdf-report"
    assert r["ok"] and r["status"] == "registered" and r["name"] == "pdf-report"
    assert (item / "claude-code" / "SKILL.md").exists()
    m = json.loads((item / "toolkit.json").read_text())
    assert m["name"] == "pdf-report" and m["kind"] == "skills" and m["description"] == "Branded PDF"
    assert m["origin"] == "claude-code" and m["conventions"]["claude-code"]["files"] == ["SKILL.md"]
    assert m["conventions"]["claude-code"]["registered"] == "2026-12-22"
    assert m["conventions"]["claude-code"]["sha256"] == toolkit.tree_hash(item / "claude-code")


def test_same_convention_twice_needs_update(root, tmp_path):
    memory.setup(root)
    src = _skill_src(tmp_path)
    toolkit.register(str(src), "skills", tool="claude-code")
    with pytest.raises(AtlasError) as e:
        toolkit.register(str(src), "skills", tool="claude-code")
    assert e.value.code == "item_exists"
    (src / "SKILL.md").write_text("---\nname: pdf-report\n---\nNew steps\n")
    r = toolkit.register(str(src), "skills", tool="claude-code", update=True)
    assert r["status"] == "updated"
    kept = root / "self/Archive/versions/AI-Toolkit/skills/pdf-report/claude-code-2026-12-22/SKILL.md"
    assert "Steps" in kept.read_text() and "New steps" not in kept.read_text()
    assert "New steps" in (root / "self/AI-Toolkit/skills/pdf-report/claude-code/SKILL.md").read_text()


def test_second_convention_is_added_beside_the_first(root, tmp_path):
    memory.setup(root)
    src = _skill_src(tmp_path)
    toolkit.register(str(src), "skills", tool="claude-code")
    toolkit.register(str(src), "skills", name="pdf-report", convention="codex")
    m = json.loads((root / "self/AI-Toolkit/skills/pdf-report/toolkit.json").read_text())
    assert set(m["conventions"]) == {"claude-code", "codex"} and m["origin"] == "claude-code"


def test_register_needs_a_convention(root, tmp_path):
    memory.setup(root)
    with pytest.raises(AtlasError) as e:
        toolkit.register(str(_skill_src(tmp_path)), "skills")
    assert e.value.code == "bad_arguments"


def test_register_text_as_a_rule(root):
    memory.setup(root)
    toolkit.register(None, "rules", name="no-ai-coauthor", tool="claude-code", text="- Never add an AI co-author.\n")
    assert (root / "self/AI-Toolkit/rules/no-ai-coauthor/claude-code/rule.md").read_text().startswith("- Never")


def test_register_secret_writes_nothing(root, tmp_path):
    memory.setup(root)
    src = _skill_src(tmp_path, body="password = Hunter2pass99\n")
    with pytest.raises(AtlasError) as e:
        toolkit.register(str(src), "skills", tool="claude-code")
    assert e.value.code == "secret_detected"
    assert not (root / "self/AI-Toolkit/skills/pdf-report").exists()


def test_register_into_team_goes_through_the_guard(root, tmp_path):
    memory.setup(root)
    memory.create("acme-team", "team", path=tmp_path / "shared")
    with pytest.raises(AtlasError) as e:
        toolkit.register(None, "rules", name="pay", tool="claude-code", text="- Ana's salary is 90k\n", ws="acme-team")
    assert e.value.code == "team_sensitive"
    r = toolkit.register(None, "rules", name="pay", tool="claude-code", text="- Ana's salary is 90k\n",
                         ws="acme-team", share=True)
    assert r["status"] == "registered"


def test_list_prefers_the_workspace_copy(root, tmp_path):
    memory.setup(root, ["alpha"])
    src = _skill_src(tmp_path)
    toolkit.register(str(src), "skills", tool="claude-code")
    toolkit.register(str(src), "skills", tool="claude-code", ws="alpha")
    items = toolkit.list_items(ws="alpha")["items"]
    assert [(i["name"], i["level"]) for i in items] == [("pdf-report", "alpha")]
    assert items[0]["conventions"] == ["claude-code"] and items[0]["origin"] == "claude-code"
    assert [i["level"] for i in toolkit.list_items()["items"]] == ["self"]


def test_find_item_is_ambiguous_across_kinds(root, tmp_path):
    memory.setup(root)
    toolkit.register(None, "rules", name="x", tool="codex", text="- a\n")
    toolkit.register(None, "other", name="x", tool="codex", text="b\n")
    with pytest.raises(AtlasError) as e:
        toolkit.find_item("x", None, None)
    assert e.value.code == "ambiguous"
    path, m = toolkit.find_item("x", "rules", None)
    assert m["kind"] == "rules"
    with pytest.raises(AtlasError) as e:
        toolkit.find_item("nope", None, None)
    assert e.value.code == "item_missing"


# ---------------------------------------------------------------- task 4: discover, ids, hooks

def _fake_claude(home):
    (home / ".claude/skills/pdf-report").mkdir(parents=True)
    (home / ".claude/skills/pdf-report/SKILL.md").write_text("---\nname: pdf-report\n---\nx\n")
    (home / ".claude/CLAUDE.md").write_text("- Short answers.\n")
    (home / ".claude/hooks").mkdir()
    (home / ".claude/hooks/scan.sh").write_text("echo ok\n")
    (home / ".claude/settings.json").write_text(json.dumps({"hooks": {"PreToolUse": [
        {"matcher": "Bash", "hooks": [{"type": "command", "command": "~/.claude/hooks/scan.sh"}]}]}}))


@pytest.fixture
def home(tmp_path, monkeypatch):
    h = tmp_path / "h"
    h.mkdir()
    monkeypatch.setenv("ATLAS_TOOL_HOME", str(h))
    return h


def test_discover_lists_skills_rules_and_hooks(root, home):
    _fake_claude(home)
    memory.setup(root)
    ids = {c["id"]: c["status"] for c in toolkit.discover(tool="claude-code")["candidates"]}
    assert ids == {"claude-code:skills:pdf-report": "new", "claude-code:rules:claude": "new",
                   "claude-code:hooks:PreToolUse:0": "new"}


def test_discover_status_registered_then_changed(root, home):
    _fake_claude(home)
    memory.setup(root)
    toolkit.register("claude-code:skills:pdf-report", "skills")

    def status():
        return {c["id"]: c["status"] for c in toolkit.discover(tool="claude-code")["candidates"]}

    assert status()["claude-code:skills:pdf-report"] == "registered"
    (home / ".claude/skills/pdf-report/SKILL.md").write_text("---\nname: pdf-report\n---\ny\n")
    assert status()["claude-code:skills:pdf-report"] == "changed"


def test_register_hook_by_id_with_its_script(root, home):
    _fake_claude(home)
    memory.setup(root)
    r = toolkit.register("claude-code:hooks:PreToolUse:0", "hooks", with_files=[str(home / ".claude/hooks/scan.sh")])
    sub = root / "self/AI-Toolkit/hooks/pretooluse-scan/claude-code"
    assert r["name"] == "pretooluse-scan" and (sub / "scan.sh").exists()
    assert "~/.claude/hooks/scan.sh" in (sub / "hook.md").read_text()
    entry = json.loads((sub.parent / "toolkit.json").read_text())["conventions"]["claude-code"]
    assert entry["event"] == "PreToolUse" and entry["matcher"] == "Bash"
    assert entry["command"] == "~/.claude/hooks/scan.sh"
    assert {c["id"]: c["status"] for c in toolkit.discover(tool="claude-code")["candidates"]}[
        "claude-code:hooks:PreToolUse:0"] == "registered"


def test_broken_settings_file_is_a_warning(root, home):
    _fake_claude(home)
    (home / ".claude/settings.json").write_text("{not json")
    memory.setup(root)
    r = toolkit.discover(tool="claude-code")
    assert r["ok"] and not [c for c in r["candidates"] if c["kind"] == "hooks"]
    assert len(r["warnings"]) == 1 and "settings.json" in r["warnings"][0]


def test_with_file_outside_home_is_refused(root, home, tmp_path):
    _fake_claude(home)
    memory.setup(root)
    other = tmp_path / "elsewhere.sh"
    other.write_text("echo x\n")
    with pytest.raises(AtlasError) as e:
        toolkit.register("claude-code:hooks:PreToolUse:0", "hooks", with_files=[str(other)])
    assert e.value.code == "bad_path"


def test_unknown_id_is_refused(root, home):
    memory.setup(root)
    with pytest.raises(AtlasError) as e:
        toolkit.register("claude-code:skills:nope", "skills")
    assert e.value.code == "bad_id"


def test_discover_project_rules_with_from(root, home, tmp_path):
    proj = tmp_path / "proj"
    (proj / ".cursor/rules").mkdir(parents=True)
    (proj / ".cursor/rules/style.mdc").write_text("---\ndescription: style\n---\nUse tabs.\n")
    memory.setup(root)
    ids = [c["id"] for c in toolkit.discover(tool="cursor", from_path=str(proj))["candidates"]]
    assert ids == ["cursor:rules:style"]
    toolkit.register("cursor:rules:style", "rules", from_path=str(proj))
    assert (root / "self/AI-Toolkit/rules/style/cursor/style.mdc").exists()


# ---------------------------------------------------------------- task 5: migrate and install

def test_migrate_hands_over_source_and_both_conventions(root, tmp_path):
    memory.setup(root)
    toolkit.register(str(_skill_src(tmp_path)), "skills", tool="claude-code")
    r = toolkit.migrate("pdf-report", "codex")
    e = r["items"][0]
    assert e["from"] == "claude-code" and e["to"] == "codex" and "SKILL.md" in e["files"]
    assert e["to_convention"] == toolkit.convention("codex")["skills"]["convention"]
    assert e["from_convention"] == toolkit.convention("claude-code")["skills"]["convention"]
    assert "--convention codex" in e["save_with"]
    assert not (root / "self/AI-Toolkit/skills/pdf-report/codex").exists()


def test_migrate_with_explicit_source(root, tmp_path):
    memory.setup(root)
    src = _skill_src(tmp_path)
    toolkit.register(str(src), "skills", tool="claude-code")
    toolkit.register(str(src), "skills", name="pdf-report", convention="codex")
    assert toolkit.migrate("pdf-report", "gemini-cli", from_="codex")["items"][0]["from"] == "codex"
    with pytest.raises(AtlasError) as e:
        toolkit.migrate("pdf-report", "gemini-cli", from_="cursor")
    assert e.value.code == "bad_convention"


def test_migrate_to_existing_convention_says_so(root, tmp_path):
    memory.setup(root)
    toolkit.register(str(_skill_src(tmp_path)), "skills", tool="claude-code")
    e = toolkit.migrate("pdf-report", "claude-code")["items"][0]
    assert e["status"] == "exists" and "files" not in e


def test_migrate_all_lists_only_items_missing_the_target(root, tmp_path):
    memory.setup(root)
    toolkit.register(str(_skill_src(tmp_path / "a", "one")), "skills", tool="claude-code")
    src2 = _skill_src(tmp_path / "b", "two")
    toolkit.register(str(src2), "skills", tool="claude-code")
    toolkit.register(str(src2), "skills", name="two", convention="codex")
    assert [e["name"] for e in toolkit.migrate(None, "codex")["items"]] == ["one"]


def test_install_returns_the_matching_convention(root, tmp_path):
    memory.setup(root)
    toolkit.register(str(_skill_src(tmp_path)), "skills", tool="claude-code")
    r = toolkit.install("pdf-report", "claude-code")
    assert r["status"] == "ready" and "SKILL.md" in r["files"] and r["convention"] == "claude-code"
    assert r["where"] == toolkit.convention("claude-code")["skills"]["paths"]
    assert r["toolkit"]["origin"] == "claude-code"


def test_install_missing_convention_points_to_migrate(root, tmp_path):
    memory.setup(root)
    toolkit.register(str(_skill_src(tmp_path)), "skills", tool="claude-code")
    r = toolkit.install("pdf-report", "codex")
    assert r["ok"] and r["status"] == "missing_convention" and r["available"] == ["claude-code"]
    assert "atlas ai migrate pdf-report --to codex" in r["message"]


def test_install_hook_shows_the_command_first(root, home):
    _fake_claude(home)
    memory.setup(root)
    toolkit.register("claude-code:hooks:PreToolUse:0", "hooks")
    r = toolkit.install("pretooluse-scan", "claude-code")
    assert r["message"].splitlines()[0] == "Runs: ~/.claude/hooks/scan.sh"


def test_workspace_copy_wins_for_install(root, tmp_path):
    memory.setup(root, ["alpha"])
    toolkit.register(str(_skill_src(tmp_path / "s", body="self text\n")), "skills", name="pdf-report", tool="claude-code")
    toolkit.register(str(_skill_src(tmp_path / "a", body="alpha text\n")), "skills", name="pdf-report",
                     tool="claude-code", ws="alpha")
    assert "alpha text" in toolkit.install("pdf-report", "claude-code", ws="alpha")["files"]["SKILL.md"]
    assert "self text" in toolkit.install("pdf-report", "claude-code")["files"]["SKILL.md"]


# ---------------------------------------------------------------- task 6: commands and MCP tools

def test_ai_commands_become_mcp_tools():
    from atlas_cli import mcp_server
    names = {t["name"] for t in mcp_server.build_tools()}
    assert {"atlas_ai_discover", "atlas_ai_register", "atlas_ai_list", "atlas_ai_migrate", "atlas_ai_install"} <= names


def test_cli_register_and_list_round_trip(root, tmp_path, capsys):
    memory.setup(root)
    src = tmp_path / "s"
    src.mkdir()
    (src / "SKILL.md").write_text("x\n")
    assert cli.main(["ai", "register", str(src), "--kind", "skills", "--name", "s1", "--tool", "codex"]) == 0
    assert cli.main(["ai", "list", "--json"]) == 0
    assert '"s1"' in capsys.readouterr().out


def test_mcp_register_with_text_and_install(root):
    from atlas_cli import mcp_server
    memory.setup(root)
    r = mcp_server.call_tool("atlas_ai_register", {"kind": "rules", "name": "tabs", "tool": "cursor",
                                                    "text": "- Use tabs.\n"})
    assert not r.get("isError"), r
    r = mcp_server.call_tool("atlas_ai_install", {"name": "tabs", "tool": "cursor"})
    assert not r.get("isError") and "Use tabs" in json.dumps(r)
    r = mcp_server.call_tool("atlas_ai_migrate", {"name": "tabs", "to": "windsurf"})
    assert not r.get("isError") and "windsurf" in json.dumps(r)


# ---------------------------------------------------------------- task 7: session start, levels, dream, scan

def test_new_levels_get_no_empty_toolkit_folders(root):
    memory.setup(root, ["alpha"])
    for lvl in (root / "self", root / "workspaces" / "alpha"):
        assert not (lvl / "AI-Toolkit").exists() and not (lvl / "Skills").exists()


def test_fetch_lists_toolkit_and_legacy_skills(root, tmp_path):
    memory.setup(root)
    old = root / "self" / "Skills" / "old"
    old.mkdir(parents=True)
    (old / "SKILL.md").write_text("---\nname: old\ndescription: Legacy one\n---\nx\n")
    toolkit.register(str(_skill_src(tmp_path)), "skills", tool="claude-code")
    toolkit.register(None, "rules", name="tabs", tool="cursor", text="- Use tabs.\n")
    r = memory.load()
    assert {s["name"] for s in r["skills"]} == {"old", "pdf-report"}
    assert "1 rules" in r["message"] and "atlas ai list" in r["message"]


def test_fetch_without_toolkit_extras_has_no_toolkit_line(root):
    memory.setup(root)
    assert "=== AI Toolkit ===" not in memory.load()["message"]


def test_dream_leaves_the_toolkit_alone(root, tmp_path):
    from atlas_cli import dream
    memory.setup(root)
    memory.create_file("Projects/Acme.md", "# Acme\n")
    src = tmp_path / "plain"
    src.mkdir()
    (src / "SKILL.md").write_text("Work with Acme on the report.\n- dup\n- dup\n")
    toolkit.register(str(src), "skills", tool="claude-code")
    stored = root / "self/AI-Toolkit/skills/plain/claude-code/SKILL.md"
    before = stored.read_bytes()
    dream.dream()
    assert stored.read_bytes() == before


def test_scan_reports_but_does_not_tag_in_the_toolkit(root):
    from atlas_cli import config, scan
    memory.setup(root)
    d = config.read_atlas(root)
    d.setdefault("self", {})["sensitive_words"] = ["zebraproject"]
    config.write_atlas(root, d)
    toolkit.register(None, "rules", name="z", tool="codex", text="- About zebraproject.\n")
    stored = root / "self/AI-Toolkit/rules/z/codex/rule.md"
    before = stored.read_bytes()
    r = scan.scan_tree()
    assert stored.read_bytes() == before
    assert not [t for t in r["tagged"] if "AI-Toolkit" in t["file"]]


# ---------------------------------------------------------------- task 8: move-skills

def _legacy(level: Path, name: str, text: str = "---\nname: weekly\ndescription: Weekly status\n---\nx\n"):
    d = level / "Skills" / name
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text(text)
    return d


def _old_folders(root):
    from atlas_cli import config
    d = config.read_atlas(root)
    d["folders"] = ["Projects", "Areas", "Resources", "Archive", "Skills"]
    config.write_atlas(root, d)


def test_move_skills_plans_then_applies_then_undoes(root):
    from atlas_cli import config
    memory.setup(root)
    _old_folders(root)
    _legacy(root / "self", "weekly")
    plan = toolkit.move_skills()
    assert [m["to"].endswith("AI-Toolkit/skills/weekly/generic") for m in plan["moves"]] == [True]
    assert not plan["applied"] and (root / "self/Skills/weekly/SKILL.md").exists()
    r = toolkit.move_skills(apply=True)
    assert r["applied"]
    assert (root / "self/AI-Toolkit/skills/weekly/generic/SKILL.md").exists()
    assert not (root / "self/Skills").exists()
    m = json.loads((root / "self/AI-Toolkit/skills/weekly/toolkit.json").read_text())
    assert m["origin"] == "generic" and m["description"] == "Weekly status"
    assert config.read_atlas(root)["folders"][-1] == "AI-Toolkit"
    assert "weekly" in {s["name"] for s in memory.load()["skills"]}
    toolkit.move_skills(undo=True)
    assert (root / "self/Skills/weekly/SKILL.md").exists()
    assert not (root / "self/AI-Toolkit/skills/weekly").exists()
    assert config.read_atlas(root)["folders"][-1] == "Skills"
    assert not (root / "self/.atlas/move-skills.json").exists()


def test_move_skills_twice_moves_nothing(root):
    memory.setup(root)
    _legacy(root / "self", "weekly")
    toolkit.move_skills(apply=True)
    r = toolkit.move_skills(apply=True)
    assert r["moves"] == [] and r["skipped"] == []


def test_move_skills_skips_a_clash(root):
    memory.setup(root)
    _legacy(root / "self", "weekly")
    toolkit.register(None, "skills", name="weekly", tool="codex", text="new\n")
    r = toolkit.move_skills(apply=True)
    assert r["moves"] == [] and r["skipped"] == [{"level": "self", "name": "weekly", "reason": "exists"}]
    assert (root / "self/Skills/weekly/SKILL.md").exists()


def test_move_skills_skips_a_bad_name(root):
    memory.setup(root)
    _legacy(root / "self", "Weekly Status")
    r = toolkit.move_skills()
    assert r["skipped"] == [{"level": "self", "name": "Weekly Status", "reason": "bad_name"}]


def test_move_skills_leaves_team_folders_unless_named(root, tmp_path):
    memory.setup(root)
    memory.create("acme-team", "team", path=tmp_path / "shared")
    _legacy(tmp_path / "shared", "weekly")
    assert toolkit.move_skills(apply=True)["moves"] == []
    assert (tmp_path / "shared/Skills/weekly/SKILL.md").exists()
    r = toolkit.move_skills(ws="acme-team", apply=True)
    assert [m["level"] for m in r["moves"]] == ["acme-team"]
    assert (tmp_path / "shared/AI-Toolkit/skills/weekly/generic/SKILL.md").exists()


def test_status_reports_leftover_skills(root):
    memory.setup(root)
    _legacy(root / "self", "weekly")
    r = memory.status()
    assert "self: still has Skills/. Run: atlas admin move-skills" in r["problems"]
    assert "atlas admin move-skills" in r["message"]


def test_move_skills_cli(root, capsys):
    memory.setup(root)
    _legacy(root / "self", "weekly")
    assert cli.main(["admin", "move-skills", "--apply"]) == 0
    assert (root / "self/AI-Toolkit/skills/weekly/generic/SKILL.md").exists()


# ---------------------------------------------------------------- final review fixes

def test_discover_survives_odd_hooks_and_unreadable_files(root, home, monkeypatch):
    _fake_claude(home)
    (home / ".claude/settings.json").write_text(json.dumps({"hooks": {"Stop": [
        {"hooks": [{"command": 5}, {"command": ["a", "b"]}]}]}}))
    locked = home / ".claude/skills/pdf-report/secret.txt"
    locked.write_text("x\n")
    memory.setup(root)
    real = Path.read_bytes

    def denied(self):  # chmod 0 does not block reads on Windows, so fake the error
        if self.name == "secret.txt":
            raise PermissionError(13, "Permission denied", str(self))
        return real(self)

    monkeypatch.setattr(Path, "read_bytes", denied)
    r = toolkit.discover(tool="claude-code")
    assert "claude-code:hooks:Stop:0" not in {c["id"] for c in r["candidates"]}
    assert any("secret.txt" in w or "pdf-report" in w for w in r["warnings"])


def test_symlinked_skill_folder_is_discovered_and_registered(root, home, tmp_path):
    real = _skill_src(tmp_path / "store", folder="linked")
    (home / ".claude/skills").mkdir(parents=True)
    (home / ".claude/skills/linked").symlink_to(real, target_is_directory=True)
    memory.setup(root)
    ids = {c["id"] for c in toolkit.discover(tool="claude-code")["candidates"]}
    assert "claude-code:skills:linked" in ids
    toolkit.register("claude-code:skills:linked", "skills")
    assert (root / "self/AI-Toolkit/skills/linked/claude-code/SKILL.md").exists()


def test_failed_update_keeps_the_old_version(root, tmp_path, monkeypatch):
    memory.setup(root)
    src = _skill_src(tmp_path)
    toolkit.register(str(src), "skills", tool="claude-code")
    (src / "b.md").write_text("new\n")
    real = Path.write_bytes

    def boom(self, data):
        if self.name == "b.md":
            raise OSError("disk full")
        return real(self, data)

    monkeypatch.setattr(Path, "write_bytes", boom)
    with pytest.raises(OSError):
        toolkit.register(str(src), "skills", tool="claude-code", update=True)
    monkeypatch.setattr(Path, "write_bytes", real)
    assert toolkit.install("pdf-report", "claude-code")["status"] == "ready"
    assert not (root / "self/Archive/versions/AI-Toolkit").exists()
    other = _skill_src(tmp_path / "o", folder="other")
    (other / "b.md").write_text("x\n")
    monkeypatch.setattr(Path, "write_bytes", boom)
    with pytest.raises(OSError):
        toolkit.register(str(other), "skills", tool="claude-code")
    monkeypatch.setattr(Path, "write_bytes", real)
    toolkit.register(str(other), "skills", tool="claude-code")  # a plain retry works


def test_undo_keeps_other_conventions(root):
    memory.setup(root)
    _legacy(root / "self", "weekly")
    toolkit.move_skills(apply=True)
    toolkit.register(None, "skills", name="weekly", tool="codex", text="codex version\n")
    toolkit.move_skills(undo=True)
    assert (root / "self/Skills/weekly/SKILL.md").exists()
    items = toolkit.list_items()["items"]
    assert [(i["name"], i["conventions"]) for i in items] == [("weekly", ["codex"])]


def test_share_into_team_keeps_code_and_data_bytes(root, tmp_path):
    memory.setup(root)
    memory.create("acme-team", "team", path=tmp_path / "shared")
    src = tmp_path / "s" / "owners"
    src.mkdir(parents=True)
    (src / "SKILL.md").write_text("Owners list.\n")
    (src / "list.yaml").write_text("- owner: ana@example.com\n")
    toolkit.register(str(src), "skills", tool="claude-code", ws="acme-team", share=True)
    stored = tmp_path / "shared/AI-Toolkit/skills/owners/claude-code/list.yaml"
    assert stored.read_text() == "- owner: ana@example.com\n"


@pytest.mark.parametrize("fname,body", [
    (".env", "DB_PASSWORD=hunter2hunter2Xy\n"),
    ("config.json", '{"password": "Sup3rS3cretPass!"}\n'),
    ("notes", "password = Hunter2pass99\n"),
])
def test_secrets_in_config_files_are_refused(fname, body):
    with pytest.raises(AtlasError) as e:
        toolkit.check_files({fname: body.encode()})
    assert e.value.code == "secret_detected"


def test_gemini_extensions_are_named_after_their_folder(root, home):
    for n in ("alpha", "beta"):
        d = home / ".gemini/extensions" / n
        d.mkdir(parents=True)
        (d / "gemini-extension.json").write_text('{"name": "%s"}\n' % n)
    memory.setup(root)
    names = {c["name"] for c in toolkit.discover(tool="gemini-cli")["candidates"] if c["kind"] == "skills"}
    assert names == {"alpha", "beta"}


def test_install_tells_the_ai_not_to_replace_existing_files(root):
    memory.setup(root)
    toolkit.register(None, "rules", name="tabs", tool="claude-code", text="- Use tabs.\n")
    r = toolkit.install("tabs", "claude-code")
    assert "Add to an existing file" in r["message"]
    skill = (Path(__file__).parents[1] / "skills/atlas/SKILL.md").read_text()
    assert "add to it, never replace it" in skill


def test_move_skills_renames_an_empty_skills_folder(root):
    from atlas_cli import config
    memory.setup(root)
    _old_folders(root)
    (root / "self/Skills").mkdir()
    plan = toolkit.move_skills(ws="self")
    assert plan["emptied"] == ["self"] and (root / "self/Skills").exists()
    toolkit.move_skills(ws="self", apply=True)
    assert not (root / "self/Skills").exists()
    assert all((root / "self/AI-Toolkit" / k).is_dir() for k in toolkit.KINDS)
    assert config.read_atlas(root)["folders"][-1] == "AI-Toolkit"
    assert not memory.status()["problems"]
    toolkit.move_skills(ws="self", undo=True)
    assert (root / "self/Skills").is_dir()
    assert config.read_atlas(root)["folders"][-1] == "Skills"


def test_move_skills_removes_a_read_only_skills_folder(root):
    import os
    import stat
    memory.setup(root)
    old = root / "self/Skills"
    old.mkdir()
    (old / "desktop.ini").write_text("[.ShellClassInfo]\n")
    os.chmod(old / "desktop.ini", stat.S_IREAD)
    os.chmod(old, stat.S_IREAD | stat.S_IEXEC)  # on Windows: the read-only attribute
    r = toolkit.move_skills(ws="self", apply=True)
    assert not old.exists()
    assert "Renamed the empty self/Skills/ to AI-Toolkit/" in r["message"]
    assert not memory.status()["problems"]


def test_move_skills_says_so_when_a_folder_cannot_be_removed(root, monkeypatch):
    memory.setup(root)
    (root / "self/Skills").mkdir()
    real = Path.rmdir

    def refuse(self):
        if self.name == "Skills":
            raise PermissionError(13, "Access is denied")
        return real(self)

    monkeypatch.setattr(Path, "rmdir", refuse)
    r = toolkit.move_skills(ws="self", apply=True)
    assert "Renamed" not in r["message"]
    assert "Could not remove the empty self/Skills/" in r["message"]
    assert r["left"] == ["self"]


def test_status_names_the_team_when_its_skills_folder_is_left(root, tmp_path):
    memory.setup(root)
    memory.create("acme-team", "team", path=tmp_path / "shared")
    (tmp_path / "shared/Skills").mkdir()
    r = memory.status()
    assert "acme-team: still has Skills/. Run: atlas admin move-skills --ws acme-team" in r["problems"]


# ---------------------------------------------------------------- commands and MCP connections

def test_every_convention_has_commands_and_mcp():
    for c in toolkit.conventions():
        assert "commands" in c and "mcp" in c, c["id"]
    assert {"commands", "mcp"} <= set(toolkit.KINDS)


def test_discover_and_register_a_slash_command(root, home):
    (home / ".claude/commands").mkdir(parents=True)
    (home / ".claude/commands/review.md").write_text("Review the diff for bugs. $ARGUMENTS\n")
    memory.setup(root)
    ids = {c["id"] for c in toolkit.discover(tool="claude-code")["candidates"]}
    assert "claude-code:commands:review" in ids
    toolkit.register("claude-code:commands:review", "commands")
    assert (root / "self/AI-Toolkit/commands/review/claude-code/review.md").exists()


def test_copilot_prompt_files_are_named_without_the_double_suffix(root, home, tmp_path):
    proj = tmp_path / "proj"
    (proj / ".github/prompts").mkdir(parents=True)
    (proj / ".github/prompts/release.prompt.md").write_text("Draft release notes.\n")
    memory.setup(root)
    names = {c["name"] for c in toolkit.discover(tool="copilot", from_path=str(proj))["candidates"]}
    assert "release" in names


def test_mcp_servers_are_discovered_with_secrets_removed(root, home):
    (home / ".claude.json").write_text(json.dumps({"mcpServers": {
        "github": {"command": "npx", "args": ["-y", "@modelcontextprotocol/server-github"],
                   "env": {"GITHUB_TOKEN": "ghp_" + "a" * 36}},
        "docs": {"type": "http", "url": "https://example.com/mcp", "headers": {"Authorization": "Bearer abc123def456ghi789"}}}}))
    memory.setup(root)
    ids = {c["id"] for c in toolkit.discover(tool="claude-code")["candidates"]}
    assert {"claude-code:mcp:github", "claude-code:mcp:docs"} <= ids
    toolkit.register("claude-code:mcp:github", "mcp")
    stored = (root / "self/AI-Toolkit/mcp/github/claude-code/server.json").read_text()
    assert "ghp_" not in stored and "GITHUB_TOKEN" in stored and "server-github" in stored
    toolkit.register("claude-code:mcp:docs", "mcp")
    assert "abc123" not in (root / "self/AI-Toolkit/mcp/docs/claude-code/server.json").read_text()


def test_gemini_mcp_servers_are_discovered(root, home):
    (home / ".gemini").mkdir()
    (home / ".gemini/settings.json").write_text(json.dumps({"mcpServers": {"atlas": {"command": "atlas", "args": ["mcp"]}}}))
    memory.setup(root)
    assert "gemini-cli:mcp:atlas" in {c["id"] for c in toolkit.discover(tool="gemini-cli")["candidates"]}


def test_codex_mcp_servers_from_toml(root, home):
    pytest.importorskip("tomllib")
    (home / ".codex").mkdir()
    (home / ".codex/config.toml").write_text('[mcp_servers.atlas]\ncommand = "atlas"\nargs = ["mcp"]\n')
    memory.setup(root)
    assert "codex:mcp:atlas" in {c["id"] for c in toolkit.discover(tool="codex")["candidates"]}


def test_install_mcp_says_where_and_to_fill_secrets(root, home):
    (home / ".claude.json").write_text(json.dumps({"mcpServers": {"gh": {"command": "npx", "env": {"TOKEN": "x" * 20}}}}))
    memory.setup(root)
    toolkit.register("claude-code:mcp:gh", "mcp")
    r = toolkit.install("gh", "claude-code")
    assert r["status"] == "ready" and "~/.claude.json" in r["where"]
    assert "<set in target>" in r["files"]["server.json"]


def test_mcp_tokens_in_args_and_urls_are_removed():
    s = toolkit.mcp_server({"command": "npx", "args": ["-y", "srv", "--api-key", "sk-live-" + "b" * 30,
                                                       "--token=" + "c" * 32, "--port", "8080"],
                            "url": "https://x.example.com/mcp?api_key=abcdef123456&region=au"})
    flat = json.dumps(s)
    assert "bbbb" not in flat and "cccc" not in flat and "abcdef123456" not in flat
    assert "8080" in flat and "region=au" in flat and "--api-key" in flat
