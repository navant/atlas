"""Secret and sensitive detection. Used by every write path and by `atlas scan`.

Findings carry a kind and a span, never the value, so callers can report without leaking.
"""
from __future__ import annotations

import json
import math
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
_SECRET_REF = re.compile(r"^secret:[a-z0-9][a-z0-9_.-]*$")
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
        if value.startswith("secret:") or (m.group(1).lower() == "secret" and ":" in m.group(2)
                                           and _SECRET_REF.match("secret:" + value)):
            continue
        found.append(Finding("password_assign", m.start(3), m.end(3)))
    for m in _CONN.finditer(text):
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
            "Store it with: atlas secret set <name>, then write secret:<name> instead.")
    if "[sensitive]" not in text and find_sensitive(text, sensitive_words(target_dir)):
        return add_sensitive_tag(text)
    return text
