"""Build dist/atlas.plugin, the file people upload to Cowork or Claude by hand.

Run it after changing anything the plugin ships (skill, code, manifest, MCP config, README):

    python3 scripts/build_plugin.py

The build is reproducible: same files in, same zip out, on any OS. Text files are stored with
LF line endings and every entry gets a fixed date, so a Windows and a Mac checkout give the same
bytes. tests/test_skill.py fails when dist/atlas.plugin no longer matches the source.
"""
from __future__ import annotations

from pathlib import Path
import sys
import zipfile

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "dist" / "atlas.plugin"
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


def build(out: Path = OUT, repo: Path = REPO) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in plugin_files(repo).items():
            info = zipfile.ZipInfo(name, FIXED_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, data)
    return out


if __name__ == "__main__":
    path = build()
    print(f"Built {path.relative_to(REPO).as_posix()} ({len(plugin_files())} files, {path.stat().st_size} bytes).")
    sys.exit(0)
