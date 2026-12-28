"""The user docs (docs/) and the internal wiki (wiki/) must keep up with the code.

Each test names what is missing and where to add it. See AGENTS.md, "Documentation".
"""
import argparse
import re
from pathlib import Path

from atlas_cli import cli, mcp_server

REPO = Path(__file__).resolve().parents[1]
CODE = REPO / "skills" / "atlas" / "scripts" / "atlas_cli"
REFERENCE = REPO / "docs" / "reference"
WIKI = REPO / "wiki"


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8")


def _subparsers(p: argparse.ArgumentParser) -> dict[str, argparse.ArgumentParser]:
    for a in p._actions:
        if isinstance(a, argparse._SubParsersAction):
            return dict(a.choices)
    return {}


def commands() -> list[tuple[str, argparse.ArgumentParser]]:
    """Every runnable command as ("create", parser) or ("admin dream", parser)."""
    out = []
    for name, p in _subparsers(cli.build_parser()).items():
        sub = _subparsers(p)
        out += [(f"{name} {s}", sp) for s, sp in sub.items()] if sub else [(name, p)]
    return out


def flags(p: argparse.ArgumentParser) -> list[str]:
    return [o for a in p._actions for o in a.option_strings if o.startswith("--") and o != "--help"]


def section(text: str, heading: str) -> str:
    """The text under '### <heading>' up to the next heading of level 2 or 3."""
    m = re.search(rf"^###\s+`?(?:atlas\s+)?{re.escape(heading)}`?\s*$(.*?)(?=^##\s|^###\s|\Z)", text, re.M | re.S)
    return m.group(1) if m else ""


def test_every_command_and_flag_is_in_the_cli_reference():
    text = read(REFERENCE / "cli.md")
    missing = []
    for name, p in commands():
        if name == "mcp":
            body = text  # 'atlas mcp' has its own '##' section and no flags worth a table
        else:
            body = section(text, name)
            if not body:
                missing.append(f"### {name}")
                continue
        missing += [f"{name} {f}" for f in flags(p) if f not in body and f != "--json"]
    assert not missing, f"docs/reference/cli.md is missing: {', '.join(missing)}"


def test_every_mcp_tool_is_in_the_mcp_reference():
    text = read(REFERENCE / "mcp-tools.md")
    names = [t["name"] for t in mcp_server.build_tools()]
    missing = [n for n in names if n not in text]
    assert not missing, f"docs/reference/mcp-tools.md is missing: {', '.join(missing)}"


def test_every_error_code_is_in_the_errors_reference():
    codes = set()
    for f in CODE.glob("*.py"):
        codes |= set(re.findall(r'AtlasError\(\s*"([a-z_]+)"', read(f)))
    text = read(REFERENCE / "errors.md")
    missing = sorted(c for c in codes if f"`{c}`" not in text)
    assert not missing, f"docs/reference/errors.md is missing: {', '.join(missing)}"


def test_every_module_is_in_the_wiki():
    text = "\n".join(read(p) for p in WIKI.rglob("*.md"))
    missing = [f.name for f in CODE.glob("*.py") if f.name != "__init__.py" and f.name not in text]
    assert not missing, f"wiki/ does not mention: {', '.join(missing)}. Refresh the wiki (AGENTS.md, Documentation)."


def test_wiki_meta_names_a_commit():
    import json
    meta = json.loads(read(WIKI / ".wiki-meta.json"))
    assert re.fullmatch(r"[0-9a-f]{40}", meta.get("gitHead", "")), "wiki/.wiki-meta.json needs the gitHead it was refreshed at"


def test_site_nav_pages_exist():
    nav = re.findall(r":\s+(\S+\.md)\s*$", read(REPO / "mkdocs.yml"), re.M)
    assert nav, "mkdocs.yml has no nav"
    missing = [p for p in nav if not (REPO / "docs" / p).exists()]
    assert not missing, f"mkdocs.yml nav points at missing pages: {', '.join(missing)}"


def test_no_dashes_as_punctuation_in_docs():
    bad = []
    for p in list((REPO / "docs").rglob("*.md")) + list(WIKI.rglob("*.md")):
        if "archive" in p.parts:
            continue
        for i, line in enumerate(read(p).splitlines(), 1):
            if "\u2014" in line or "\u2013" in line:
                bad.append(f"{p.relative_to(REPO).as_posix()}:{i}")
    assert not bad, f"em or en dash used as punctuation: {', '.join(bad[:10])}"


def test_llms_txt_links_every_site_page_and_no_missing_one():
    """llms.txt is the map an AI reads: it must list each published page and nothing that is gone."""
    text = (REPO / "llms.txt").read_text(encoding="utf-8")
    linked = {m.strip("/") for m in re.findall(r"\(https://navant\.github\.io/atlas/([^)]*)\)", text)}
    pages = {p.relative_to(REPO / "docs").with_suffix("").as_posix() for p in (REPO / "docs").rglob("*.md")
             if p.relative_to(REPO / "docs").parts[0] != "archive"}
    pages = {"" if p == "index" else p for p in pages} - {"CONTEXT-ARCHITECTURE"}  # linked on GitHub
    assert linked == pages
