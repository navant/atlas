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

from atlas_cli import config
from atlas_cli.config import AtlasError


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
    r"|(?:sk|rk)_(?:live|test)_[A-Za-z0-9]{10,}"
    r"|whsec_[A-Za-z0-9]{16,}"
    r"|AIza[0-9A-Za-z_-]{35}"
    r"|glpat-[A-Za-z0-9_-]{20})")
_PRIVATE_KEY = re.compile(
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----(?:.*?-----END [A-Z ]*PRIVATE KEY-----)?", re.S)
_JWT = re.compile(_B + r"eyJ[A-Za-z0-9_-]+\.eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+")
_KEYWORD = r"[\w.-]*(?:secret|token|passw(?:or)?d|passcode|pwd|api[_-]?key|access[_-]?key|credential)s?[\w.-]*"
_PASSWORD = re.compile(r"(?i)(?<![\w.-])(" + _KEYWORD + r")([\"']?\s*[=:]\s*)[\"']?([^\s\"']{4,})")
_PASSWORD_PROSE = re.compile(r"(?i)\b(?:password|passcode|passphrase)\s+(?:is|was)\s+([^\s]{6,})")
_BEARER = re.compile(r"(?i)\bbearer\s+([A-Za-z0-9._~+/=-]{16,})")
_SLACK_HOOK = re.compile(r"hooks\.slack\.com/services/T[A-Z0-9]+/B[A-Z0-9]+/[A-Za-z0-9]{16,}")
_EXEMPT = re.compile(r"\(src: [^)]*\)|\[\[.*?\]\]|(?<![\w@])[A-Za-z][A-Za-z0-9+.-]*://(?![^\s/@]*@)\S*")
_CONNECTOR = re.compile(r"(?<![A-Za-z0-9])[a-z]{2,10}:$")
_STOP = {"needed", "required", "reset", "rotate", "rotated", "tbd", "todo", "none", "null", "true", "false",
         "empty", "unknown", "secret", "pending", "expired", "revoked", "yes", "no", "n/a", "set", "stored",
         "hidden", "redacted", "changed", "managed", "shared", "see", "per", "via", "quarterly", "monthly",
         "weekly", "annually", "policy", "vault", "keychain", "manager"}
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
    if "/" in tok:
        segs = [x for x in tok.split("/") if len(x) >= 3]
        if any(re.fullmatch(r"[A-Za-z]{3,}", x) for x in segs) and all(re.fullmatch(r"[A-Z]?[a-z0-9._-]+", x) for x in segs):
            return False  # a path such as dir/Sub/file2 (words, not random mixed case)
    parts = [p for p in re.split(r"[-_]", tok) if p]
    if len(parts) >= 3 and sum(1 for p in parts if re.fullmatch(r"[a-z]+|\d+", p)) * 2 >= len(parts):
        return False  # a slug such as 2026-12-22-review-notes
    return _entropy(tok) >= 4.0


def _credentialish(value: str) -> bool:
    """Does an assigned value look like a credential, not a word of ordinary prose?"""
    v = value.strip(".,;:)(")
    if len(v) < 4 or v.lower() in _STOP:
        return False
    return bool(re.search(r"\d", v) or re.search(r"[!@#$%^&*/+=~]", v)
                or (len(v) >= 10 and re.search(r"[a-z]", v) and re.search(r"[A-Z]", v)) or len(v) >= 16)


def find_known_keys(text: str) -> list[Finding]:
    """Only well-known key formats. For code and data files, where hashes, IDs and names like
    api_key are normal and the keyword and random-string checks would block harmless files."""
    found: list[Finding] = []
    for pattern, kind in ((_KEY_PREFIX, "key_prefix"), (_SLACK_HOOK, "key_prefix"),
                          (_PRIVATE_KEY, "private_key"), (_JWT, "jwt")):
        for m in pattern.finditer(text):
            found.append(Finding(kind, m.start(), m.end()))
    return _dedupe(found)


def find_secrets(text: str, entropy: bool = True) -> list[Finding]:
    found: list[Finding] = []
    for m in _KEY_PREFIX.finditer(text):
        found.append(Finding("key_prefix", m.start(), m.end()))
    for m in _SLACK_HOOK.finditer(text):
        found.append(Finding("key_prefix", m.start(), m.end()))
    for m in _PRIVATE_KEY.finditer(text):
        found.append(Finding("private_key", m.start(), m.end()))
    for m in _JWT.finditer(text):
        found.append(Finding("jwt", m.start(), m.end()))
    for m in _PASSWORD.finditer(text):
        value = m.group(3)
        if value.startswith("secret:") or (m.group(1).lower() == "secret" and m.group(2) == ":"):
            continue  # a secret:<name> reference (or the placeholder in advice text), not a value
        if _credentialish(value):
            found.append(Finding("password_assign", m.start(3), m.end(3)))
    for m in _PASSWORD_PROSE.finditer(text):
        if _credentialish(m.group(1)):
            found.append(Finding("password_assign", m.start(1), m.end(1)))
    for m in _BEARER.finditer(text):
        if re.search(r"\d", m.group(1)):
            found.append(Finding("bearer", m.start(1), m.end(1)))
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
    strong = _dedupe(found)
    if entropy:
        exempt = [(m.start(), m.end()) for m in _EXEMPT.finditer(text)]
        for m in _TOKEN.finditer(text):
            if any(a <= m.start() and m.end() <= b for a, b in exempt) or _CONNECTOR.search(text[:m.start()]):
                continue
            if any(m.start() < f.end and f.start < m.end() for f in strong):
                continue  # a specific rule already covers it, keep its narrower span
            if _looks_random(m.group()):
                strong.append(Finding("entropy", m.start(), m.end()))
    return sorted(strong, key=lambda f: f.start)


def _dedupe(found: list[Finding]) -> list[Finding]:
    found = sorted(found, key=lambda f: (f.start, -(f.end - f.start)))
    out: list[Finding] = []
    for f in found:  # keep the first of any overlapping group, so each secret is reported once
        if out and f.start < out[-1].end:
            continue
        out.append(f)
    return out


def redact(text: str) -> str:
    """The text with every detected secret replaced by <secret>. For messages that quote a line."""
    out, pos = [], 0
    for f in find_secrets(text):
        out.append(text[pos:f.start])
        out.append("<secret>")
        pos = f.end
    return "".join(out) + text[pos:]


# ---------------------------------------------------------------- sensitive words

def find_sensitive(text: str, words: Iterable[str]) -> list[str]:
    hits = []
    for w in words:
        if w and re.search(r"(?<!\w)" + re.escape(w) + r"(?!\w)", text, re.I) and w not in hits:
            hits.append(w)
    return hits


def sensitive_words(target_dir: Path | None) -> list[str]:
    """Words from the folder's settings (atlas.json, or a team folder's workspace.json)."""
    words = config.settings_for(target_dir).get("sensitive_words") or []
    return [w for w in words if isinstance(w, str)] if isinstance(words, list) else []


_SRC_TAIL = re.compile(r"\s*\(src:[^)]*\)\s*$")


def add_sensitive_tag(text: str) -> str:
    if "[sensitive]" in text:
        return text
    m = _SRC_TAIL.search(text)
    if m:
        return text[:m.start()] + " [sensitive] " + text[m.start():].lstrip()
    return text.rstrip() + " [sensitive]"


# ---------------------------------------------------------------- team guard

# Content that belongs to one person, not a team: checked on every write to a team workspace.
_TEAM_RULES = [
    ("pay", r"salar(?:y|ies)|payroll|payslip|\bpay (?:rise|raise|cut)\b|compensation|\bbonus(?:es)?\b|stock options?"),
    ("health", r"medical|diagnos\w*|illness|sick leave|maternity|paternity|pregnan\w*|therapy|disabilit\w*"),
    ("HR", r"\bHR\b|performance review|\bPIP\b|disciplinary|grievance|termination|\bfired\b|laid off|layoffs?|redundanc\w*"),
    ("legal", r"\blegal\b|lawsuit|litigation|\bsued\b|settlement|\bprivileged\b"),
    ("money", r"[$\u20ac\u00a3\u00a5\u20b9]\s?\d|\b\d+(?:\.\d+)?\s?(?:k|m|bn|million|billion)\b"
              r"|\bfees?\b|\bbudgets?\b|\bpricing\b|rate card|contract value|\bmargins?\b"),
    ("contact", r"[\w.+-]+@[\w-]+\.[\w.-]+|\+\d[\d ().-]{7,}\d|\(\d{3}\)\s?\d{3}[-\s]\d{4}|\b\d{3}[-.\s]\d{3}[-.\s]\d{4}\b"),
]
_TEAM_RES = [(kind, re.compile(rx, re.I if kind != "HR" else 0)) for kind, rx in _TEAM_RULES]


def team_flags(text: str, extra_words: Iterable[str] = ()) -> list[str]:
    """Kinds of personal or confidential content in the text that a team workspace should not get unasked."""
    kinds: list[str] = []
    for line in text.split("\n"):
        body = _SRC_TAIL.sub("", line)
        found = [k for k, rx in _TEAM_RES if rx.search(body)]
        if "[sensitive]" in body:
            found.append("tagged sensitive")
        if find_sensitive(body, extra_words):
            found.append("your sensitive words")
        kinds += [k for k in found if k not in kinds]
    return kinds


def check_write(text: str, target_dir: Path | None = None) -> str:
    """Block a write that holds a secret; tag a sensitive one. Never echoes a value."""
    found = find_secrets(text)
    if found:
        kinds = ", ".join(sorted({f.kind for f in found}))
        raise AtlasError(
            "secret_detected",
            f"This text looks like it contains a secret ({kinds}). Nothing was written. "
            "Remove it and keep the value in your password manager.")
    if "[sensitive]" not in text and find_sensitive(text, sensitive_words(target_dir)):
        return add_sensitive_tag(text)
    return text


def check_file_text(text: str, target_dir: Path | None = None) -> str:
    """For a whole file: block if it holds a secret, else tag every sensitive bullet line."""
    from atlas_cli import files

    if find_secrets(text):
        check_write(text, target_dir)  # raises secret_detected with the standard message
    words = sensitive_words(target_dir)
    meta, _ = files.split_front_matter(text)
    if not words or str(meta.get("sensitive")).lower() in ("true", "yes", "on"):
        return text
    lines = text.split("\n")
    for i in range(files.fm_end(lines), len(lines)):
        ln = lines[i]
        if ln.startswith("- ") and "[sensitive]" not in ln and find_sensitive(ln, words):
            lines[i] = add_sensitive_tag(ln)
    return "\n".join(lines)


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
    """Report secrets and tag sensitive lines in every Markdown file.

    A secret is only reported (file, line, kind), never changed and never echoed: remove it by hand and
    keep the value in a password manager. Sensitive lines get a [sensitive] tag unless fix is False.
    """
    from atlas_cli import config, files, index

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
                    errors.append({"file": rel, "error": "skipped, file is over 5 MB"})
                    continue
                text, newline = files.read_text(path)
            except AtlasError as e:
                errors.append({"file": rel, "error": e.message})
                continue
            except OSError as e:
                errors.append({"file": rel, "error": f"{type(e).__name__}"})
                continue
            scanned += 1
            for f in find_secrets(text):
                out_secrets.append({"file": rel, "line_no": text.count("\n", 0, f.start) + 1, "kind": f.kind})
            if not words or path.relative_to(base).parts[0] == "AI-Toolkit":
                continue  # toolkit files are copies of another tool's setup: report, never rewrite
            lines = text.split("\n")
            meta, _ = files.split_front_matter(text)
            if str(meta.get("sensitive")).lower() in ("true", "yes", "on"):
                continue
            fm = files.fm_end(lines)
            new_lines = list(lines)
            for i, ln in enumerate(lines):
                if i < fm or not _BULLET.match(ln) or "[sensitive]" in ln:
                    continue
                hit = find_sensitive(ln, words)
                if hit:
                    out_tagged.append({"file": rel, "line_no": i + 1, "words": hit})
                    if fix:
                        new_lines[i] = add_sensitive_tag(ln)
            if fix and new_lines != lines:
                try:
                    now_text = files.read_text(path)[0]
                except (AtlasError, OSError):
                    now_text = None
                if now_text != text:  # edited while we worked: keep their edit
                    errors.append({"file": rel, "error": "file changed while scanning, nothing written. Run the scan again."})
                    out_tagged[:] = [t for t in out_tagged if t["file"] != rel]
                    continue
                files.write_text(path, "\n".join(new_lines), newline)
                touched.append(path)

    if touched:
        conn = index.connect()
        try:
            for p in touched:
                index.reindex(conn, root, only=p)
        finally:
            conn.close()

    msg = [f"Scanned {scanned} files. Found {len(out_secrets)} secrets (not changed), "
           f"{'would tag' if not fix else 'tagged'} {len(out_tagged)} sensitive lines"
           + (" (dry run, nothing changed)." if not fix else ".")
           + (f" {len(errors)} files had problems." if errors else "")]
    if out_secrets:
        msg.append("Remove each secret from its file and keep the value in your password manager:")
    msg += [f"{s['file']}:{s['line_no']} {s['kind']}" for s in out_secrets]
    msg += [f"{t['file']}:{t['line_no']} sensitive ({', '.join(t['words'])})" for t in out_tagged]
    msg += [f"{e['file']}: {e['error']}" for e in errors]
    return {"ok": True, "message": "\n".join(msg), "files_scanned": scanned,
            "secrets": out_secrets, "tagged": out_tagged, "errors": errors}
