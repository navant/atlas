import re
from pathlib import Path

from atlas_cli import cli, mcp_server

REPO = Path(__file__).resolve().parents[1]
SKILL_DIR = REPO / "skills" / "atlas"
SKILL = SKILL_DIR / "SKILL.md"
FORMATS = SKILL_DIR / "references" / "formats.md"
COMMANDS = SKILL_DIR / "references" / "commands.md"

TRIGGERS = ["set up my context", "set up atlas", "new workspace", "remember that", "record decision",
            "what do we know about", "search atlas", "what is related to", "atlas status",
            "undo last cleanup"]
SECTIONS = ["Which tool", "First run", "Session start", "Flows", "AI Toolkit", "Session end", "Reading connectors (ingestion)", "Rules", "Gotchas"]


def read(p):
    return p.read_text(encoding="utf-8")


def front_matter(text):
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    assert m, "missing front matter"
    return m.group(1)


def section(text, name):
    parts = re.split(r"^## ", text, flags=re.M)
    [body] = [p for p in parts if p.startswith(name)]
    return body


def skill_files():
    # Skip build output: `pip install -e .` writes *.egg-info (a copy of the README) here.
    return [p for p in SKILL_DIR.rglob("*") if p.is_file() and "__pycache__" not in p.parts
            and not any(part.endswith(".egg-info") for part in p.parts)]


def leaf_paths(parser, prefix=()):
    import argparse
    for a in parser._actions:
        if isinstance(a, argparse._SubParsersAction):
            for name, child in a.choices.items():
                has_sub = any(isinstance(x, argparse._SubParsersAction) for x in child._actions)
                if has_sub:
                    yield from leaf_paths(child, prefix + (name,))
                else:
                    yield prefix + (name,)


def test_skill_description_passes_the_upload_check():
    # Claude's plugin upload refuses a skill whose description looks like it holds an XML
    # tag (for example "<tool>"), and descriptions are capped at 1024 characters.
    head = read(SKILL).split("---")[1]
    desc = " ".join(head.split("description:", 1)[1].split("allowed-tools:", 1)[0].split())
    assert desc.startswith(">") and len(desc) <= 1024
    assert "<" not in desc[1:] and ">" not in desc[1:], desc


def test_skill_is_under_250_lines():
    assert len(read(SKILL).splitlines()) < 250


def test_front_matter_has_all_trigger_phrases_and_allowed_tools():
    fm = front_matter(read(SKILL))
    assert re.search(r"^name: atlas$", fm, re.M)
    for phrase in TRIGGERS:
        assert f'"{phrase}"' in fm, phrase
    assert re.search(r"^allowed-tools: Bash\(atlas \*\), Bash\(python3 \*\), Bash\(python \*\), Bash\(py \*\), Bash\(obsidian \*\), Read$", fm, re.M)


def test_skill_sections_present_in_order():
    headings = re.findall(r"^## (.+)$", read(SKILL), re.M)
    assert headings == SECTIONS


def test_reading_connectors_checks_and_records_the_ledger():
    body = section(read(SKILL), "Reading connectors (ingestion)")
    assert "atlas admin ledger" in body and "--record" in body and "seen" in body


def test_first_run_asks_for_exactly_one_folder():
    body = section(read(SKILL), "First run")
    assert "atlas admin status --json" in body
    assert "atlas create --root" in body
    assert "one folder" in body


def test_session_start_and_end_follow_the_spec():
    text = read(SKILL)
    assert "atlas fetch --ws" in section(text, "Session start")
    end = section(text, "Session end")
    for fragment in ("Did this session produce a decision, a correction, or a preference",
                     "- [decision]", "- Never", "(learned ", "- [preference]", "## Gotchas", "nothing"):
        assert fragment in end, fragment


def test_rules_cover_memory_bar_and_connector_first():
    rules = section(read(SKILL), "Rules")
    for fragment in ("7 days", "90 days", "atlas.db"):
        assert fragment in rules, fragment


def test_skill_never_tells_agent_to_edit_files_or_db_by_hand():
    text = read(SKILL)
    assert re.search(r"Never open `atlas\.db`", text)
    assert "by hand" in section(text, "Rules")
    assert not re.search(r"(?i)sqlite3|edit (the )?(file|memory)\w* directly", text)


def test_skill_prefers_obsidian_cli_when_present_and_falls_back_to_atlas():
    body = section(read(SKILL), "Which tool")
    assert "obsidian version" in body and "obsidian vaults" in body
    assert "not installed" in body and "use `atlas` for everything" in body
    assert "atlas admin scan" in body


def test_commands_md_documents_every_live_cli_command():
    text = read(COMMANDS)
    for path in leaf_paths(cli.build_parser()):
        assert "atlas " + " ".join(path) in text, path


def test_commands_md_mentions_mcp_tool_names():
    text = read(COMMANDS)
    for t in mcp_server.build_tools():
        assert t["name"] in text, t["name"]


def test_commands_md_lists_admin_and_search_modes():
    text = read(COMMANDS)
    for fragment in ("atlas search --tags", "atlas search --backlinks",
                     "atlas search --related", "atlas search --history", "atlas admin scan", "atlas admin dream", "atlas admin undo",
                     "atlas admin index"):
        assert fragment in text, fragment
    assert "(planned)" not in text


def test_formats_md_covers_formats():
    text = read(FORMATS)
    for fragment in ("(src: ", "[[", "## Relations", "aliases", "#budget", "mail:", "[sensitive]"):
        assert fragment in text, fragment


def test_no_banned_punctuation():
    for p in skill_files():
        text = read(p)
        assert "\u2014" not in text and "\u2013" not in text, p
        assert " -- " not in text, p


def test_no_shell_scripts_or_hardcoded_system_paths():
    for p in skill_files():
        assert p.suffix != ".sh", p
        text = read(p)
        for bad in ("/tmp", "/home/", "/usr/", "/mnt/"):
            assert bad not in text, (p, bad)


# Task 3: plugin manifest, MCP config, README

PLUGIN = REPO / ".claude-plugin" / "plugin.json"
MCP_JSON = REPO / ".mcp.json"
README = REPO / "README.md"


def test_plugin_manifest_valid_json_with_required_fields():
    import json
    m = json.loads(read(PLUGIN))
    assert m["name"] == "atlas"
    assert m["description"] and "memory" in m["description"].lower()
    assert m["skills"] == "./skills/"
    assert m["mcpServers"] == "./.mcp.json"
    assert (REPO / "skills" / "atlas" / "SKILL.md").exists()


def test_mcp_json_points_at_atlas_mcp():
    import json
    cfg = json.loads(read(MCP_JSON))
    assert cfg == {"mcpServers": {"atlas": {"command": "python3",
                                          "args": ["${CLAUDE_PLUGIN_ROOT}/skills/atlas/scripts/atlas.py", "mcp"]}}}


def test_version_is_written_in_one_place():
    # pyproject.toml reads it from atlas_cli.__version__; a static copy would drift.
    text = read(REPO / "pyproject.toml")
    assert 'dynamic = ["version"]' in text and 'version = {attr = "atlas_cli.__version__"}' in text
    assert not re.search(r'^version\s*=\s*"', text, flags=re.M)


def test_release_workflow_checks_the_tag_and_waits_for_approval():
    text = read(REPO / ".github" / "workflows" / "release.yml")
    assert 'tags: ["v*"]' in text and "GITHUB_REF_NAME" in text and "atlas_cli.__version__" in text
    assert "environment:" in text and "name: pypi" in text and "id-token: write" in text
    assert "--outdir pkg/" in text and "packages-dir: pkg/" in text  # never upload dist/Claude/atlas.plugin
    assert "password" not in text and "PYPI_API_TOKEN" not in text


def test_plugin_version_matches_package_version():
    import json
    from atlas_cli import __version__
    assert json.loads(read(PLUGIN))["version"] == __version__


def test_readme_mentions_install_setup_add_and_mcp():
    text = read(README)
    for fragment in ("uv tool install atlas-context", "pipx install https://github.com/navant/atlas/archive/refs/heads/main.zip", "install.py | python3 -", "/plugin marketplace add", "atlas create", "atlas add", "atlas mcp", "ATLAS_WORKSPACE",
                     "mcpServers", ".claude-plugin", "atlas.db", "password manager", "[sensitive]", "pytest"):
        assert fragment in text, fragment


def test_readme_has_no_banned_punctuation():
    text = read(README)
    assert "\u2014" not in text and "\u2013" not in text
    # " -- " is banned as punctuation. In code it is a command's argument separator
    # (`codex mcp add atlas -- atlas mcp`), so code blocks and code spans are left out.
    prose = re.sub(r"`[^`\n]*`", "", re.sub(r"```.*?```", "", text, flags=re.S))
    assert " -- " not in prose


def test_manifest_files_have_no_banned_punctuation():
    for p in (PLUGIN, MCP_JSON):
        text = read(p)
        assert "\u2014" not in text and "\u2013" not in text and " -- " not in text


def test_new_levels_are_filled_from_existing_context_and_confirmed():
    body = section(read(SKILL), "First run")
    assert "atlas admin init --json" in body and "atlas admin init --ws" in body and "--from" in body
    assert "Save these?" in body and "atlas update" in body
    assert "Fill a new level" in section(read(SKILL), "Flows")


def test_remember_defaults_to_personal_and_keeps_sensitive_out_of_team():
    flows = section(read(SKILL), "Flows")
    for fragment in ("atlas remember", "personal", "Team writes only when the user says team",
                     "team_sensitive", "--share", "atlas admin pair", "share it anyway", "Saved to"):
        assert fragment in flows, fragment
    fm = front_matter(read(SKILL))
    assert '"atlas remember"' in fm and '"tell the team"' in fm


def test_every_mcp_tool_has_an_atlas_phrase_in_the_skill():
    flows = section(read(SKILL), "Flows")
    for t in mcp_server.build_tools():
        assert f"(`{t['name']}`" in flows, t["name"]
    assert '"atlas clean up"' in flows and '"atlas scan"' in flows
    assert 'starts with "atlas"' in front_matter(read(SKILL))


def _build_module():
    import importlib.util
    spec = importlib.util.spec_from_file_location("build_plugin", REPO / "scripts" / "build_plugin.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_dist_plugin_matches_the_source():
    """Changed the skill, code or manifest? Run: python3 scripts/build_plugin.py"""
    import zipfile
    build = _build_module()
    dist = REPO / "dist" / "Claude" / "atlas.plugin"
    assert dist.exists(), "dist/Claude/atlas.plugin is missing. Run: python3 scripts/build_plugin.py"
    with zipfile.ZipFile(dist) as z:
        shipped = {n: z.read(n) for n in z.namelist()}
    expected = build.plugin_files()
    stale = sorted(set(shipped) ^ set(expected)) + sorted(n for n in expected if n in shipped and shipped[n] != expected[n])
    assert not stale, f"dist/Claude/atlas.plugin is out of date ({', '.join(stale[:5])}). Run: python3 scripts/build_plugin.py"


def test_plugin_build_skips_editable_install_metadata(tmp_path):
    """pip install -e . writes *.egg-info next to the code. It is not part of the plugin."""
    build = _build_module()
    (tmp_path / "skills" / "atlas" / "scripts" / "atlas_context.egg-info").mkdir(parents=True)
    (tmp_path / "skills" / "atlas" / "scripts" / "atlas_context.egg-info" / "SOURCES.txt").write_text("x")
    (tmp_path / "skills" / "atlas" / "SKILL.md").write_text("skill")
    assert list(build.plugin_files(tmp_path)) == ["skills/atlas/SKILL.md"]


def test_readme_diagrams_match_their_script(tmp_path):
    """Changed scripts/build_diagrams.py? Run: python3 scripts/build_diagrams.py"""
    import importlib.util
    spec = importlib.util.spec_from_file_location("build_diagrams", REPO / "scripts" / "build_diagrams.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for fresh in mod.build(tmp_path):
        committed = REPO / "docs" / "images" / fresh.name
        lf = lambda b: b.replace(b"\r\n", b"\n")  # a Windows checkout may turn LF into CRLF
        assert committed.exists() and lf(committed.read_bytes()) == fresh.read_bytes(), (
            f"docs/images/{fresh.name} is out of date. Run: python3 scripts/build_diagrams.py")
        shown = read(README) + "".join(read(p) for p in (REPO / "docs").rglob("*.md") if "archive" not in p.parts)
        assert f"images/{fresh.name}" in shown, f"{fresh.name} is not shown in README.md or the docs site"


def test_plugin_build_is_reproducible(tmp_path):
    build = _build_module()
    a, b = build.build(tmp_path / "a.plugin"), build.build(tmp_path / "b.plugin")
    assert a.read_bytes() == b.read_bytes()
    import zipfile
    names = zipfile.ZipFile(a).namelist()
    assert ".claude-plugin/plugin.json" in names and ".mcp.json" in names and "skills/atlas/SKILL.md" in names
    assert not any("__pycache__" in n or n.startswith("tests/") for n in names)


def test_import_memory_is_a_skill_flow_without_a_new_command():
    body = section(read(SKILL), "AI Toolkit")
    assert "atlas import my memory" in body and "atlas search" in body and "-memory, <date>" in body
    assert '"atlas import my memory"' in section(read(SKILL), "Flows")


def test_chatgpt_marketplace_matches_source():
    import json
    import zipfile

    build = _build_module()
    with zipfile.ZipFile(build.CHATGPT) as archive:
        files = {name: archive.read(name) for name in archive.namelist()}
    assert files == build.chatgpt_files(), "Run python3 scripts/build_plugin.py"
    entry, = json.loads(files[".agents/plugins/marketplace.json"])["plugins"]
    root = entry["source"]["path"].removeprefix("./")
    manifest = json.loads(files[f"{root}/.codex-plugin/plugin.json"])
    assert manifest["name"] == entry["name"] == "atlas"
    assert manifest["version"] == json.loads(PLUGIN.read_text())["version"]
    assert files[f"{root}/skills/atlas/SKILL.md"] == build.plugin_files()["skills/atlas/SKILL.md"]
    config = json.loads(files[f"{root}/.mcp.json"])
    assert config["mcpServers"]["atlas"] == {"command": "atlas", "args": ["mcp"]}
