"""AI Toolkit: skills, rules, hooks and evals shared between AI tools.

Each item lives in <level>/AI-Toolkit/<kind>/<name>/, with one subfolder per tool convention
(claude-code/, codex/, ...) and a toolkit.json that lists them. Atlas only reads and writes inside
the memory root. Converting an item for another tool, and writing it into that tool's own folders,
is the AI's job, after the user says yes.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
import hashlib
import json
import os
import re

from atlas_cli.config import AtlasError

KINDS: tuple[str, ...] = ("skills", "rules", "hooks", "evals", "other")
MAIN_FILE: dict[str, str] = {"skills": "SKILL.md", "rules": "rule.md", "hooks": "hook.md",
                             "evals": "eval.md", "other": "item.md"}
FOLDER = "AI-Toolkit"
_NAME = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
_CONVENTIONS = Path(__file__).parent / "templates" / "toolkit_conventions.json"


# ---------------------------------------------------------------- basics

@lru_cache(maxsize=1)
def _load_conventions() -> tuple:
    return tuple(json.loads(_CONVENTIONS.read_text(encoding="utf-8")))


def conventions() -> list[dict]:
    return list(_load_conventions())


def convention(tool_id: str) -> dict:
    for c in _load_conventions():
        if c["id"] == tool_id:
            return c
    known = ", ".join(c["id"] for c in _load_conventions())
    raise AtlasError("bad_convention", f"Unknown tool or convention '{tool_id}'. Known: {known}.")


def tool_home() -> Path:
    env = os.environ.get("ATLAS_TOOL_HOME")
    return Path(env) if env else Path.home()


def check_name(name: str, what: str) -> str:
    if not isinstance(name, str) or not _NAME.match(name):
        raise AtlasError("bad_name", f"'{name}' is not a valid {what} name. Use lowercase letters, digits "
                                     "and hyphens, starting with a letter or digit, at most 64 characters.")
    return name


def check_kind(kind: str) -> str:
    if kind not in KINDS:
        raise AtlasError("bad_kind", f"Unknown kind '{kind}'. Use one of: {', '.join(KINDS)}.")
    return kind


def toolkit_dir(level_dir: Path) -> Path:
    return Path(level_dir) / FOLDER


def item_dir(level_dir: Path, kind: str, name: str) -> Path:
    return toolkit_dir(level_dir) / check_kind(kind) / check_name(name, "item")


def tree_hash(folder: Path) -> str:
    """sha256 over every regular file's relative path and bytes, in a fixed order."""
    folder = Path(folder)
    h = hashlib.sha256()
    found = []
    for dirpath, dirnames, filenames in os.walk(folder):
        dirnames.sort()
        for fn in filenames:
            p = Path(dirpath) / fn
            if p.is_file() and not p.is_symlink():
                found.append((p.relative_to(folder).as_posix(), p))
    for rel, p in sorted(found):
        h.update(rel.encode("utf-8") + b"\0" + p.read_bytes() + b"\0")
    return h.hexdigest()
