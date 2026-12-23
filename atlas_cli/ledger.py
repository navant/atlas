"""Connector ledger: which refs were read, by whom, and what they said. Files are the truth."""
from __future__ import annotations

import datetime
import getpass
import json
import os
import re
from pathlib import Path

from atlas_cli import config, db, scan
from atlas_cli.errors import AtlasError

REF_RE = re.compile(r"^[a-z]+:\S+$")
MAX_SUMMARY = 500


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _person() -> str:
    raw = os.environ.get("ATLAS_PERSON") or getpass.getuser() or ""
    return re.sub(r"[^A-Za-z0-9_.-]", "_", raw).lstrip(".") or "unknown"


def _check_ref(ref: str) -> str:
    if not isinstance(ref, str) or not REF_RE.match(ref):
        raise AtlasError("bad_ref", f"Bad ref '{ref}'. Use a source and an id, for example mail:M004.")
    return ref


def _clean_field(value: str | None) -> str | None:
    """Ledger fields other than the summary are metadata. A credential in one is blocked, never stored."""
    if value is not None and scan.find_secrets(str(value), entropy=False):
        raise AtlasError("secret_detected", "A ledger field looks like it contains a secret. Nothing was written.")
    return value


def _summary(text: str) -> str:
    text = " ".join(scan.check_write(text or "").split())
    if not text:
        raise AtlasError("empty_summary", "Nothing to record: the summary is empty.")
    if len(text) > MAX_SUMMARY:
        text = text[: MAX_SUMMARY - 3] + "..."
    return text


def record(ref: str, summary: str, *, ws: str | None = None, modified: str | None = None,
           hash: str | None = None, by: str | None = None) -> dict:
    _check_ref(ref)
    for v in (ref, modified, hash, by):
        _clean_field(v)
    text = _summary(summary)
    root = config.get_root()
    target = config.resolve_target(root, ws)
    person = _person()
    row = {"ref": ref, "modified": modified, "hash": hash, "read_at": _now(),
           "read_by": by or os.environ.get("ATLAS_BOT") or person, "summary": text}
    path = target.dir / ".atlas" / "ledger" / f"{person}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    data = (json.dumps(row, ensure_ascii=False) + "\n").encode("utf-8")
    if path.exists() and path.stat().st_size:
        with open(path, "rb") as f:
            f.seek(-1, os.SEEK_END)
            if f.read(1) != b"\n":  # a half-written tail: start a fresh line
                data = b"\n" + data
    with open(path, "ab") as f:
        f.write(data)
    conn = db.connect()
    try:
        db.reindex_ledgers(conn, root)
    finally:
        conn.close()
    return {"ok": True, "message": f"Recorded {ref}.", "ref": ref, "path": str(path)}


def _level(target: config.Target) -> str:
    if target.type == "self":
        return "self"
    return f"team:{target.name}" if target.type == "team" else target.name


def seen(ref: str, *, ws: str | None = None, modified: str | None = None, hash: str | None = None) -> dict:
    _check_ref(ref)
    root = config.get_root()
    target = config.resolve_target(root, ws)
    conn = db.connect()
    try:
        db.reindex_ledgers(conn, root)
        row = conn.execute(
            "select * from ledger where ref=? and workspace=? order by read_at desc, rowid desc limit 1",
            (ref, _level(target))).fetchone()
    finally:
        conn.close()
    if row is None:
        return {"ok": True, "message": "unread", "ref": ref, "status": "unread",
                "summary": None, "read_at": None, "read_by": None}
    changed = (modified is not None and row["modified"] is not None and modified != row["modified"]) or \
              (hash is not None and row["hash"] is not None and hash != row["hash"])
    status = "changed" if changed else "read"
    return {"ok": True, "message": f"{status}: {row['summary']}", "ref": ref, "status": status,
            "summary": row["summary"], "read_at": row["read_at"], "read_by": row["read_by"]}
