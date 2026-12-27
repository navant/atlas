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

TYPES = ("decision", "fact", "preference", "risk", "status", "goal", "next", "output")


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
    via: str | None = None
    date_kind: str | None = None      # "src", "learned" or "added": where `date` came from
    frequency: int = 1
    since: str | None = None
    added: str | None = None
    learned: str | None = None
    important: bool = False


_CAT = re.compile(r"^\[([^\[\]]+)\] ?(.*)$")
_SRC = re.compile(r"\s*\(src: ([^,()]+)(?:, ([^,()]+))?, (\d{4}-\d{2}-\d{2})\)")
_ADDED = re.compile(r"\s*\(added (\d{4}-\d{2}-\d{2})\)")
_LEARNED = re.compile(r"\s*\(learned (\d{4}-\d{2}-\d{2})\)")
_FREQ = re.compile(r"\s*\(frequency (\d+), since (\d{4}-\d{2}-\d{2})\)")
_LINK = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|[^\]]*)?\]\]")
_TAG = re.compile(r"(?:^|\s)#([\w-]+)")


def _cut(rx: re.Pattern, rest: str):
    m = rx.search(rest)
    if not m:
        return None, rest
    return m, rest[: m.start()] + rest[m.end():]


def parse_line(raw: str) -> Line | None:
    if not raw.startswith("- "):
        return None
    rest = raw[2:].rstrip("\r\n")
    category = None
    m = _CAT.match(rest)
    if m:
        category, rest = m.group(1), m.group(2)
    sm, rest = _cut(_SRC, rest)
    am, rest = _cut(_ADDED, rest)
    lm, rest = _cut(_LEARNED, rest)
    fm, rest = _cut(_FREQ, rest)
    src = via = sdate = None
    if sm:
        src, via, sdate = sm.group(1).strip(), (sm.group(2) or "").strip() or None, sm.group(3)
    added = am.group(1) if am else None
    learned = lm.group(1) if lm else None
    date, kind = (sdate, "src") if sdate else (learned, "learned") if learned else (added, "added") if added else (None, None)
    text = rest.strip()
    links = [x.strip() for x in _LINK.findall(text)]
    tags = _TAG.findall(_LINK.sub("", text))
    return Line(raw.rstrip("\r\n"), category, text, tags, links, src, date, "[sensitive]" in raw,
                via=via, date_kind=kind, frequency=int(fm.group(1)) if fm else 1, since=fm.group(2) if fm else None,
                added=added, learned=learned, important=any(t.lower() == "important" for t in tags))


def format_parsed(ln: Line) -> str:
    """Write a parsed line back, with Atlas's markers at the end in the fixed order:
    (src: who, date) (added date) (learned date) (frequency N, since date)."""
    body = ln.text
    if ln.important and not any(t.lower() == "important" for t in _TAG.findall(_LINK.sub("", body))):
        i = body.find("[[")
        body = (body[:i].rstrip() + " #important " + body[i:]) if i >= 0 else (body + " #important")
    out = "- " + (f"[{ln.category}] " if ln.category else "") + body.strip()
    if ln.src and ln.date_kind == "src":
        out += f" (src: {ln.src}{', ' + ln.via if ln.via else ''}, {ln.date})"
    if ln.added:
        out += f" (added {ln.added})"
    if ln.learned:
        out += f" (learned {ln.learned})"
    if ln.frequency > 1 and ln.since:
        out += f" (frequency {ln.frequency}, since {ln.since})"
    return out


# ---------------------------------------------------------------- matching and merging

_FILLER = {"the", "a", "an", "is", "are"}
_STOP = _FILLER | {"was", "were", "be", "to", "of", "in", "on", "for", "and", "or", "with", "at", "by", "it",
                   "its", "this", "that", "from", "as", "each", "every", "about", "should", "must", "s"}
_WORD = re.compile(r"[-+<>%$€£≤≥]|\w+")


def real_source(src: str | None) -> bool:
    """A source that shows who said it: the user, or a connector item like mail:M1."""
    return bool(src) and (src == "user" or bool(re.match(r"^[a-z][a-z0-9_-]*:\S", src)))


def source_rank(src: str | None) -> int:
    if real_source(src):
        return 2
    return 0 if src == "inferred" else 1


def _words(ln: Line) -> list[str]:
    t = _LINK.sub(" ", ln.text)
    t = _TAG.sub(" ", t)
    t = t.replace("[sensitive]", " ")
    out = []
    for w in _WORD.findall(t.lower()):  # signs like - < > % $ count: "-5" is not "5"
        if w in _FILLER:
            continue
        if len(w) > 4 and w.endswith("s") and not w.endswith("ss"):  # "news" stays, "sessions" loses its s
            w = w[:-1]
        out.append(w)
    return out


def safe_key(ln: Line, strict: bool = False) -> tuple:
    """Two lines with the same key are the same memory and may be combined without asking.
    Order, numbers, names and words like "not" all count. strict compares the text exactly (team)."""
    if strict:
        return ((ln.category or "").lower(), ln.text)
    return ((ln.category or "").lower(), tuple(sorted(x.lower() for x in ln.links)), tuple(_words(ln)))


def similarity(a: Line, b: Line) -> float:
    """0 to 1. At least 0.5 means similar enough for an AI to look at the pair."""
    wa = {w for w in _words(a) if w not in _STOP}
    wb = {w for w in _words(b) if w not in _STOP}
    shared = len(wa & wb)
    overlap = shared / (min(len(wa), len(wb)) or 1)
    tags = lambda ln: {t.lower() for t in ln.tags if t.lower() != "important"}
    context = bool({x.lower() for x in a.links} & {x.lower() for x in b.links}) or bool(tags(a) & tags(b))
    if context and shared:
        return max(0.5, overlap)
    return overlap


def _real_dated(ln: Line) -> bool:
    return ln.date_kind == "src" and real_source(ln.src)


def merge_lines(old: Line, new: Line) -> Line:
    """Combine two lines that are the same memory (spec section 3). Wording, source and date come
    from the better line; the count is the higher one, plus 1 for a repeat from a real source on a later day."""
    winner = max((old, new), key=lambda ln: (source_rank(ln.src), ln.date or "", ln is new))
    first, second = sorted((old, new), key=lambda ln: ln.date or "")
    counts = (_real_dated(second) and first.date_kind in ("src", "learned") and bool(first.date)
              and second.date > first.date and not (second.src == first.src and ":" in (second.src or "")))
    freq = max(old.frequency, new.frequency) + (1 if counts else 0)
    since = None
    if freq > 1:
        dates = [d for d in (old.since, new.since) if d]
        dates += [ln.date for ln in (old, new) if _real_dated(ln) or ln.date_kind == "learned"]
        since = min(dates) if dates else None
    out = Line(**{**winner.__dict__})
    out.frequency, out.since = freq, since
    loser = new if winner is old else old
    have = {t.lower() for t in out.tags}
    extra = [t for t in loser.tags if t.lower() not in have and t.lower() != "important"]
    if extra:  # both lines' topics stay findable, for example two repo tags
        add = " ".join("#" + t for t in extra)
        i = out.text.find("[[")
        out.text = (out.text[:i].rstrip() + " " + add + " " + out.text[i:]) if i >= 0 else (out.text + " " + add)
        out.tags = out.tags + extra
    if old.important or new.important:
        out.important = True
        if "important" not in [t.lower() for t in out.tags]:
            out.tags = out.tags + ["important"]
    out.raw = format_parsed(out)
    out.text = parse_line(out.raw).text
    return out


def strength(ln: Line) -> str:
    if ln.frequency >= 3 and ln.since and ln.date:
        span = (datetime.date.fromisoformat(ln.date) - datetime.date.fromisoformat(ln.since)).days
        if span >= 30:
            return "strong"
    return "repeated" if ln.frequency >= 2 else "new"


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
