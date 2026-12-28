"""Build the Claude archive and the ChatGPT desktop marketplace.

Run it after changing anything the plugin ships (skill, code, manifest, MCP config, README):

    python3 scripts/build_plugin.py

The build is reproducible: same files in, same zip out, on any OS. Text files are stored with
LF line endings and every entry gets a fixed date, so a Windows and a Mac checkout give the same
bytes. tests/test_skill.py fails when dist/Claude/atlas.plugin no longer matches the source.
"""
from __future__ import annotations

from pathlib import Path
import json
import zipfile

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "dist" / "Claude" / "atlas.plugin"
SHIPPED = [".claude-plugin", ".mcp.json", "skills", "README.md", "LICENSE"]
SKIP_PARTS = {"__pycache__", ".pytest_cache"}
FIXED_DATE = (2026, 1, 1, 0, 0, 0)


def plugin_files(repo: Path = REPO) -> dict[str, bytes]:
    """Every shipped file, path inside the plugin -> content (text normalized to LF)."""
    out: dict[str, bytes] = {}
    for name in SHIPPED:
        top = repo / name
        paths = [top] if top.is_file() else sorted(p for p in top.rglob("*") if p.is_file())
        for p in paths:
            rel = p.relative_to(repo)
            if SKIP_PARTS & set(rel.parts) or p.suffix in (".pyc", ".pyo") \
                    or any(part.endswith(".egg-info") for part in rel.parts):
                continue
            data = p.read_bytes()
            try:
                data = data.decode("utf-8").replace("\r\n", "\n").encode("utf-8")
            except UnicodeDecodeError:
                pass  # binary, for example the icon
            out[rel.as_posix()] = data
    return dict(sorted(out.items()))


CHATGPT = REPO / "dist" / "ChatGPT" / "atlas.zip"


def chatgpt_files(repo: Path = REPO) -> dict[str, bytes]:
    """Local marketplace for ChatGPT desktop and Codex."""
    files = plugin_files(repo)
    manifest = json.loads(files[".claude-plugin/plugin.json"])
    manifest.pop("icon")
    manifest["interface"] = {"displayName": "Atlas", "category": "Productivity"}
    marketplace = {
        "name": "atlas-local",
        "interface": {"displayName": "Atlas"},
        "plugins": [{
            "name": manifest["name"],
            "source": {"source": "local", "path": "./plugins/atlas"},
            "policy": {"installation": "AVAILABLE", "authentication": "ON_INSTALL"},
            "category": "Productivity",
        }],
    }
    server = {"mcpServers": {"atlas": {"command": "atlas", "args": ["mcp"]}}}

    def encode(value):
        return (json.dumps(value, indent=2) + "\n").encode()

    return {
        ".agents/plugins/marketplace.json": encode(marketplace),
        "plugins/atlas/.codex-plugin/plugin.json": encode(manifest),
        "plugins/atlas/.mcp.json": encode(server),
        **{"plugins/atlas/" + name: data for name, data in files.items()
           if name.startswith("skills/") or name in ("README.md", "LICENSE")},
    }


def write_archive(out: Path, files: dict[str, bytes]) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            info = zipfile.ZipInfo(name, FIXED_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, data)
    return out


def build(out: Path = OUT, repo: Path = REPO) -> Path:
    return write_archive(out, plugin_files(repo))


if __name__ == "__main__":
    for path in (build(), write_archive(CHATGPT, chatgpt_files())):
        print(f"Built {path.relative_to(REPO).as_posix()} ({path.stat().st_size} bytes).")
