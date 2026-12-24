"""Markdown file primitives: front matter, bullet lines, newline-safe IO, history."""
from __future__ import annotations

import datetime
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from atlas_cli.config import AtlasError


def today() -> str:
    return os.environ.get("ATLAS_TODAY") or datetime.date.today().isoformat()


# ---------------------------------------------------------------- IO

def read_text(path: Path, errors: str = "strict") -> tuple[str, str]:
    """Return (text with LF newlines, original newline style).

    Strict decoding raises AtlasError("bad_encoding") so a non-UTF-8 file is never rewritten.
    The indexer passes errors="replace" so such a file is still searchable.
    """
    try:
        raw = Path(path).read_bytes()
    except FileNotFoundError:
        raise AtlasError("file_missing", f"File not found: {path}") from None
    try:
        s = raw.decode("utf-8-sig", errors=errors)
    except UnicodeDecodeError:
        raise AtlasError("bad_encoding", f"{Path(path).name} is not valid UTF-8. Convert it before editing.") from None
    newline = "\r\n" if "\r\n" in s else "\n"
    return s.replace("\r\n", "\n"), newline


def write_text(path: Path, text: str, newline: str = "\n") -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = text.replace("\r\n", "\n").replace("\n", newline).encode("utf-8")
    tmp = path.with_name(path.name + ".atlas-tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


# ---------------------------------------------------------------- front matter

def _fm_value(v: str):
    v = v.strip()
    m = re.match(r"^(.*?)\s+#.*$", v)
    if m and not v.startswith(("'", '"')):
        v = m.group(1).strip()
    if v.startswith("[") and v.endswith("]"):
        inner = v[1:-1].strip()
        return [x.strip().strip("'\"") for x in inner.split(",") if x.strip()] if inner else []
    if v.lower() in ("true", "false"):
        return v.lower() == "true"
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "'\"":
        return v[1:-1]
    return v


def fm_end(lines: list[str]) -> int:
    """Number of leading lines taken by front matter (0 if none)."""
    if not lines or lines[0].strip() != "---":
        return 0
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            return i + 1
    return 0


def split_front_matter(text: str) -> tuple[dict, str]:
    lines = text.split("\n")
    n = fm_end(lines)
    if not n:
        return {}, text
    meta: dict = {}
    key = None
    for ln in lines[1 : n - 1]:
        item = ln.strip()
        if key and item.startswith("- ") and ln[:1] in (" ", "\t", "-"):
            # YAML block list item under the last key (Obsidian writes tags this way)
            if not isinstance(meta[key], list):
                meta[key] = []
            meta[key].append(str(_fm_value(item[2:])))
            continue
        if ":" in ln and not item.startswith("#") and ln[:1] not in (" ", "\t"):
            k, v = ln.split(":", 1)
            key = k.strip()
            meta[key] = _fm_value(v)
    return meta, "\n".join(lines[n:])


def _fm_dump(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, list):
        return "[" + ", ".join(str(x) for x in v) + "]"
    return str(v)


def join_front_matter(meta: dict, body: str) -> str:
    if not meta:
        return body
    head = "".join(f"{k}: {_fm_dump(v)}\n" for k, v in meta.items())
    return f"---\n{head}---\n{body}"


# ---------------------------------------------------------------- lines

@dataclass
class Line:
    raw: str
    category: str | None
    text: str
    tags: list[str] = field(default_factory=list)
    links: list[str] = field(default_factory=list)
    src: str | None = None
    date: str | None = None
    sensitive: bool = False


_CAT = re.compile(r"^\[([^\[\]]+)\] ?(.*)$")
_SRC = re.compile(r"\s*\(src: ([^,)]+), (\d{4}-\d{2}-\d{2})\)")
_LINK = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|[^\]]*)?\]\]")
_TAG = re.compile(r"(?:^|\s)#([\w-]+)")


def parse_line(raw: str) -> Line | None:
    if not raw.startswith("- "):
        return None
    rest = raw[2:].rstrip("\r\n")
    category = None
    m = _CAT.match(rest)
    if m:
        category, rest = m.group(1), m.group(2)
    src = date = None
    sm = _SRC.search(rest)
    if sm:
        src, date = sm.group(1).strip(), sm.group(2)
        rest = (rest[: sm.start()] + rest[sm.end() :])
    text = rest.strip()
    links = [x.strip() for x in _LINK.findall(text)]
    tags = _TAG.findall(_LINK.sub("", text))
    return Line(raw.rstrip("\r\n"), category, text, tags, links, src, date, "[sensitive]" in raw)


def strip_src(raw: str) -> str:
    """The line without its trailing (src: ..., date) part, for duplicate checks."""
    return _SRC.sub("", raw).rstrip()


def bullet_lines(path: Path) -> list[tuple[int, Line]]:
    text, _ = read_text(path)
    lines = text.split("\n")
    out = []
    for i in range(fm_end(lines), len(lines)):
        ln = parse_line(lines[i])
        if ln:
            out.append((i + 1, ln))
    return out


def format_line(category: str | None, text: str, src: str | None = None, date: str | None = None) -> str:
    cat = f"[{category}] " if category else ""
    tail = f" (src: {src}, {date})" if src and date else ""
    return f"- {cat}{text}{tail}"


def _load_lines(path: Path) -> tuple[list[str], str]:
    path = Path(path)
    if not path.exists():
        return [], "\n"
    text, nl = read_text(path)
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return lines, nl


def _save_lines(path: Path, lines: list[str], nl: str) -> None:
    write_text(path, "\n".join(lines) + "\n" if lines else "", nl)


def append_line(path: Path, raw: str, section: str | None = None) -> bool:
    lines, nl = _load_lines(path)
    if any(l.rstrip() == raw.rstrip() for l in lines):
        return False
    if section:
        idx = next((i for i, l in enumerate(lines) if l.strip() == f"## {section}"), None)
        if idx is None:
            if lines and lines[-1].strip():
                lines.append("")
            lines += [f"## {section}", raw]
        else:
            j = idx + 1
            while j < len(lines) and not lines[j].startswith("#"):
                j += 1
            while j > idx + 1 and not lines[j - 1].strip():
                j -= 1
            lines.insert(j, raw)
    else:
        lines.append(raw)
    _save_lines(path, lines, nl)
    return True


def replace_line(path: Path, old_raw: str, new_raw: str | None) -> None:
    lines, nl = _load_lines(path)
    for i, l in enumerate(lines):
        if l.rstrip() == old_raw.rstrip():
            if new_raw is None:
                del lines[i]
            else:
                lines[i] = new_raw
            _save_lines(path, lines, nl)
            return
    raise AtlasError("line_not_found", f"Line not found in {Path(path).name}: {old_raw}")


# ---------------------------------------------------------------- history

def history_append(path: Path, *, started: str | None, ended: str, file: str, text: str, reason: str) -> None:
    path = Path(path)
    when = f"{started} to {ended}" if started else ended
    row = f"- {when} | {file} | {text} | {reason}" if reason else f"- {when} | {file} | {text}"
    lines, nl = _load_lines(path)
    if not lines:
        name = path.parent.parent.name or "history"
        lines = ["---", f"title: {name} history", "type: history", "---", "# History", ""]
    lines.append(row)
    _save_lines(path, lines, nl)


def history_read(path: Path) -> list[dict]:
    path = Path(path)
    if not path.exists():
        return []
    rows = []
    for _, ln in bullet_lines(path):
        parts = ln.raw[2:].split(" | ")
        if len(parts) < 3:
            continue
        when = parts[0]
        started, _, ended = when.partition(" to ")
        if not ended:
            started, ended = None, when
        if len(parts) == 3:
            text, reason = parts[2], ""
        else:
            text, reason = " | ".join(parts[2:-1]), parts[-1]
        rows.append({"started": started, "ended": ended, "file": parts[1], "text": text, "reason": reason})
    return rows


def with_next(result: dict, text: str) -> dict:
    """Add one suggested next step: a `next` field and a last `Next: ...` line in the message."""
    result["next"] = text
    result["message"] = (result.get("message") or "").rstrip() + f"\nNext: {text}"
    return result
