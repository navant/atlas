"""Secret and sensitive detection. Used by every write path and by `atlas scan`.

Findings carry a kind and a span, never the value, so callers can report without leaking.
"""
from __future__ import annotations

import json
import math
import os
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from atlas_cli.errors import AtlasError


@dataclass
class Finding:
    kind: str
    start: int
    end: int


# ---------------------------------------------------------------- patterns

_B = r"(?<![A-Za-z0-9])"
_KEY_PREFIX = re.compile(
    _B + r"(?:AKIA[0-9A-Z]{16}"
    r"|gh[pousr]_[A-Za-z0-9]{36,}"
    r"|github_pat_[A-Za-z0-9_]{20,}"
    r"|xox[abprs]-[A-Za-z0-9-]{10,}"
    r"|sk-[A-Za-z0-9_-]{20,}"
    r"|sk_live_[A-Za-z0-9]{10,}"
    r"|AIza[0-9A-Za-z_-]{35}"
    r"|glpat-[A-Za-z0-9_-]{20})")
_PRIVATE_KEY = re.compile(
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----(?:.*?-----END [A-Z ]*PRIVATE KEY-----)?", re.S)
_JWT = re.compile(_B + r"eyJ[A-Za-z0-9_-]+\.eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+")
_PASSWORD = re.compile(
    r"(?i)(password|passwd|pwd|secret|token|api[_-]?key)(\s*[=:]\s*)[\"']?([^\s\"']{4,})")
_CONN = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*://[^\s:/@]+:([^\s@/]+)@")
_CARD = re.compile(r"(?<![\d-])\d(?:[ -]?\d){12,18}(?![\d-])")
_SSN = re.compile(r"(?<!\d)\d{3}-\d{2}-\d{4}(?!\d)")
_TOKEN = re.compile(r"(?<![A-Za-z0-9+/=_-])[A-Za-z0-9+/=_-]{20,}(?![A-Za-z0-9+/=_-])")
_UUID = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
_HEX = re.compile(r"^(?:[0-9a-fA-F]{40}|[0-9a-fA-F]{64})$")


def _luhn(digits: str) -> bool:
    total = 0
    for i, ch in enumerate(reversed(digits)):
        d = int(ch)
        if i % 2:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def _entropy(s: str) -> float:
    n = len(s)
    return -sum(c / n * math.log2(c / n) for c in Counter(s).values())


def _looks_random(tok: str) -> bool:
    if not (re.search(r"[A-Za-z]", tok) and re.search(r"\d", tok)):
        return False
    if _UUID.match(tok) or _HEX.match(tok):
        return False
    if "/" in tok and any(re.fullmatch(r"[A-Za-z]{3,}", seg) for seg in tok.split("/")):
        return False  # a path such as dir/sub/file
    parts = [p for p in re.split(r"[-_]", tok) if p]
    if len(parts) >= 3 and sum(1 for p in parts if re.fullmatch(r"[a-z]+|\d+", p)) * 2 >= len(parts):
        return False  # a slug such as 2026-12-22-review-notes
    return _entropy(tok) >= 4.0


def find_secrets(text: str) -> list[Finding]:
    found: list[Finding] = []
    for m in _KEY_PREFIX.finditer(text):
        found.append(Finding("key_prefix", m.start(), m.end()))
    for m in _PRIVATE_KEY.finditer(text):
        found.append(Finding("private_key", m.start(), m.end()))
    for m in _JWT.finditer(text):
        found.append(Finding("jwt", m.start(), m.end()))
    for m in _PASSWORD.finditer(text):
        value = m.group(3)
        if value.startswith("secret:") or (m.group(1) == "secret" and m.group(2) == ":"):
            continue  # a secret:<name> reference (or the placeholder in advice text), not a value
        found.append(Finding("password_assign", m.start(3), m.end(3)))
    for m in _CONN.finditer(text):
        if m.group(1).startswith("secret:"):
            continue
        found.append(Finding("conn_string", m.start(1), m.end(1)))
    for m in _CARD.finditer(text):
        digits = re.sub(r"[ -]", "", m.group())
        if 13 <= len(digits) <= 19 and _luhn(digits):
            found.append(Finding("card", m.start(), m.end()))
    for m in _SSN.finditer(text):
        found.append(Finding("national_id", m.start(), m.end()))
    for m in _TOKEN.finditer(text):
        if _looks_random(m.group()):
            found.append(Finding("entropy", m.start(), m.end()))
    found.sort(key=lambda f: (f.start, -(f.end - f.start)))
    out: list[Finding] = []
    for f in found:  # keep the first of any overlapping group, so each secret is reported once
        if out and f.start < out[-1].end:
            continue
        out.append(f)
    return out


# ---------------------------------------------------------------- sensitive words

def find_sensitive(text: str, words: Iterable[str]) -> list[str]:
    hits = []
    for w in words:
        if w and re.search(r"(?<!\w)" + re.escape(w) + r"(?!\w)", text, re.I) and w not in hits:
            hits.append(w)
    return hits


def sensitive_words(target_dir: Path | None) -> list[str]:
    if target_dir is None:
        return []
    try:
        data = json.loads((Path(target_dir) / "workspace.json").read_text(encoding="utf-8-sig"))
        words = data.get("sensitive_words") or []
        return [w for w in words if isinstance(w, str)]
    except (OSError, ValueError, AttributeError):
        return []


_SRC_TAIL = re.compile(r"\s*\(src:[^)]*\)\s*$")


def add_sensitive_tag(text: str) -> str:
    if "[sensitive]" in text:
        return text
    m = _SRC_TAIL.search(text)
    if m:
        return text[:m.start()] + " [sensitive] " + text[m.start():].lstrip()
    return text.rstrip() + " [sensitive]"


def check_write(text: str, target_dir: Path | None = None) -> str:
    """Block a write that holds a secret; tag a sensitive one. Never echoes a value."""
    found = find_secrets(text)
    if found:
        kinds = ", ".join(sorted({f.kind for f in found}))
        raise AtlasError(
            "secret_detected",
            f"This text looks like it contains a secret ({kinds}). Nothing was written. "
            "Store it with: atlas admin secret set <name>, then write secret:<name> instead.")
    if "[sensitive]" not in text and find_sensitive(text, sensitive_words(target_dir)):
        return add_sensitive_tag(text)
    return text


# ---------------------------------------------------------------- whole-tree scan

MAX_FILE_BYTES = 5 * 1024 * 1024
_SKIP_DIRS = {".atlas", ".git"}
_BULLET = re.compile(r"^\s*[-*] ")


def _units(root: Path, ws: str | None):
    from atlas_cli import config

    items = [("self", config.self_dir(root))]
    items += [(w.name, w.path) for w in config.load_workspaces(root)]
    if ws and ws != "self":
        items = [i for i in items if i[0] == ws]
        if not items:
            config.resolve_target(root, ws)  # raises workspace_not_found
    elif ws == "self":
        items = items[:1]
    return items


def _md_files(base: Path):
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = sorted(d for d in dirnames if d not in _SKIP_DIRS)
        for fn in sorted(filenames):
            if fn.lower().endswith(".md"):
                yield Path(dirpath) / fn


def _rel(root: Path, p: Path) -> str:
    try:
        return p.relative_to(root).as_posix()
    except ValueError:
        return str(p)


def scan_tree(*, ws: str | None = None, fix: bool = True) -> dict:
    """Find secrets and sensitive lines in every Markdown file. The result never holds a secret value."""
    from atlas_cli import config, db, files, secrets

    root = config.get_root()
    out_secrets: list[dict] = []
    out_tagged: list[dict] = []
    errors: list[dict] = []
    touched: list[Path] = []
    scanned = 0
    for name, base in _units(root, ws):
        if not Path(base).exists():
            continue
        words = sensitive_words(base)
        for path in _md_files(Path(base)):
            rel = _rel(root, path)
            try:
                if path.stat().st_size > MAX_FILE_BYTES:
                    continue
                text, newline = files.read_text(path)
            except AtlasError as e:
                errors.append({"file": rel, "error": e.message})
                continue
            except OSError as e:
                errors.append({"file": rel, "error": f"{type(e).__name__}"})
                continue
            scanned += 1
            lines = text.split("\n")
            meta, _ = files.split_front_matter(text)
            file_sensitive = str(meta.get("sensitive")).lower() in ("true", "yes", "on")
            fm = files.fm_end(lines)
            starts = [0]
            for ln in lines[:-1]:
                starts.append(starts[-1] + len(ln) + 1)

            file_secrets: list[dict] = []
            new_text = text
            findings = find_secrets(text)
            try:
                if findings and fix:
                    replacements = []
                    for f in findings:
                        value = text[f.start:f.end]
                        ref = secrets.find_auto(value, ws=name) or secrets.store_auto(value, ws=name)
                        replacements.append((f, ref))
                        file_secrets.append({"file": rel, "line_no": text.count("\n", 0, f.start) + 1,
                                             "kind": f.kind, "name": ref})
                    for f, ref in reversed(replacements):
                        new_text = new_text[:f.start] + f"secret:{ref}" + new_text[f.end:]
                else:
                    file_secrets = [{"file": rel, "line_no": text.count("\n", 0, f.start) + 1,
                                     "kind": f.kind, "name": None} for f in findings]
            except AtlasError as e:
                errors.append({"file": rel, "error": e.message})
                continue  # nothing was written to this file

            file_tagged: list[dict] = []
            new_lines = new_text.split("\n")
            fm_new = files.fm_end(new_lines)
            if words and not file_sensitive:
                for i, ln in enumerate(new_lines):
                    if i < fm_new or not _BULLET.match(ln) or "[sensitive]" in ln:
                        continue
                    hit = find_sensitive(ln, words)
                    if hit:
                        file_tagged.append({"file": rel, "line_no": i + 1, "words": hit})
                        if fix:
                            new_lines[i] = add_sensitive_tag(ln)
                new_text = "\n".join(new_lines)

            out_secrets += file_secrets
            out_tagged += file_tagged
            if fix and new_text != text:
                files.write_text(path, new_text, newline)
                touched.append(path)

    if touched:
        conn = db.connect()
        try:
            for p in touched:
                db.reindex(conn, root, only=p)
        finally:
            conn.close()

    verb = "Found" if not fix else "Fixed"
    msg = [f"Scanned {scanned} files. {verb}: {len(out_secrets)} secrets, {len(out_tagged)} sensitive lines tagged"
           + (" (dry run, nothing changed)." if not fix else ".")
           + (f" {len(errors)} files could not be scanned." if errors else "")]
    msg += [f"{s['file']}:{s['line_no']} {s['kind']}" + (f" -> secret:{s['name']}" if s["name"] else "") for s in out_secrets]
    msg += [f"{t['file']}:{t['line_no']} sensitive ({', '.join(t['words'])})" for t in out_tagged]
    msg += [f"{e['file']}: {e['error']}" for e in errors]
    return {"ok": True, "message": "\n".join(msg), "files_scanned": scanned,
            "secrets": out_secrets, "tagged": out_tagged, "errors": errors}
