"""Dreaming: the one upkeep step. Steps 1 to 6 and 8 are plain scripts, no AI.

Every removal goes to Archive/history.md first, so `undo` can bring it back.
Atlas never schedules this itself. The user runs `atlas dream` or schedules it.
"""
from __future__ import annotations

import datetime
import getpass
import json
import os
import re
import shutil
import socket
import time
from collections import Counter, defaultdict
from pathlib import Path

from atlas_cli import commands, config, db, files, scan
from atlas_cli.errors import AtlasError

LOCK_TTL = 3 * 3600
LEDGER_DAYS = 180
LIMITS = {"memory.md": 150, "brief.md": 30, "me.md": 80}
STALE_DAYS = {"date": 7, "status": 7, "role": 90, "person": 90, "people": 90}
_CONFLICT = [re.compile(r"^(?P<base>.+?) \(\d+\)\.md$", re.I),
             re.compile(r"^(?P<base>.+?)-conflict-.*\.md$", re.I),
             re.compile(r"^(?P<base>.+?) \([^)]*conflict[^)]*\)\.md$", re.I)]
_LINK = re.compile(r"\[\[([^\]|#]+)(#[^\]|]*)?(\|([^\]]*))?\]\]")
_TAG = re.compile(r"(?<![\w#/&])#([A-Za-z][\w-]*)")
_PROTECT = re.compile(r"\[\[.*?\]\]|`[^`]*`|\S*://\S*|secret:\S+|\(src: [^)]*\)|\[[^\]]*\]")
_TRAIL_DATE = re.compile(r"\((\d{4}-\d{2}-\d{2})\)\s*$")
_BAD_NAME = re.compile(r"[^\w .-]+")


def _machine() -> str:
    return socket.gethostname()


def _person() -> str:
    return os.environ.get("ATLAS_PERSON") or getpass.getuser() or ""


def _today() -> datetime.date:
    return datetime.date.fromisoformat(files.today())


# ---------------------------------------------------------------- lock

def _lock_path(base: Path) -> Path:
    return base / ".atlas" / "lock"


def acquire(base: Path) -> bool:
    p = _lock_path(base)
    p.parent.mkdir(parents=True, exist_ok=True)
    now = time.time()
    body = json.dumps({"machine": _machine(), "pid": os.getpid(), "time": now})
    try:
        fd = os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        try:
            held = json.loads(p.read_text(encoding="utf-8"))
            age = now - float(held.get("time", 0))
        except (OSError, ValueError, TypeError):
            age = LOCK_TTL + 1
        if age < LOCK_TTL:
            return False
        p.write_text(body, encoding="utf-8")  # dead lock: take over
        return True
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(body)
    return True


def release(base: Path) -> None:
    p = _lock_path(base)
    try:
        held = json.loads(p.read_text(encoding="utf-8"))
        if held.get("machine") == _machine() and held.get("pid") == os.getpid():
            p.unlink()
    except (OSError, ValueError):
        pass


# ---------------------------------------------------------------- helpers

class _Unit:
    def __init__(self, name: str, type_: str, base: Path, dry: bool):
        self.name, self.type, self.base, self.dry = name, type_, Path(base), dry
        self.history = self.base / "Archive" / "history.md"
        self.counts: Counter = Counter()
        self.notes: list[str] = []
        self.target = config.Target(name, type_, self.base)

    def md_files(self, include_archive: bool = False):
        for p in scan._md_files(self.base):
            rel = p.relative_to(self.base)
            if not include_archive and rel.parts[0] == "Archive":
                continue
            yield p

    def rel(self, p: Path) -> str:
        return p.relative_to(self.base).as_posix()

    def read(self, p: Path):
        try:
            if p.stat().st_size > scan.MAX_FILE_BYTES:
                return None
            return files.read_text(p)
        except (AtlasError, OSError):
            return None

    def write(self, p: Path, text: str, nl: str) -> None:
        if not self.dry:
            files.write_text(p, text, nl)

    def archive(self, p: Path, raw: str, reason: str) -> None:
        ln = files.parse_line(raw)
        if not self.dry:
            files.history_append(self.history, started=ln.date if ln else None, ended=files.today(),
                                 file=self.rel(p), text=raw[2:], reason=reason)


def _skip_prose(p: Path) -> bool:
    return p.name in ("AGENTS.md",) or p.name == "history.md"


def _segments(line: str) -> list[tuple[str, bool]]:
    out, pos = [], 0
    for m in _PROTECT.finditer(line):
        if m.start() > pos:
            out.append((line[pos:m.start()], False))
        out.append((m.group(0), True))
        pos = m.end()
    if pos < len(line):
        out.append((line[pos:], False))
    return out


def _is_bullet(ln: str) -> bool:
    return ln.startswith("- ")


# ---------------------------------------------------------------- step 4: clean

def _dedupe(u: _Unit) -> None:
    for p in u.md_files():
        if _skip_prose(p):
            continue
        got = u.read(p)
        if not got:
            continue
        text, nl = got
        lines = text.split("\n")
        seen: set[str] = set()
        keep, dropped = [], []
        fm = files.fm_end(lines)
        for i, ln in enumerate(lines):
            if i >= fm and _is_bullet(ln) and "[sensitive]" not in ln:
                key = files.strip_src(ln)
                if key in seen:
                    dropped.append(ln)
                    continue
                seen.add(key)
            keep.append(ln)
        if dropped:
            for ln in dropped:
                u.archive(p, ln, "dream clean: duplicate")
            u.write(p, "\n".join(keep), nl)
            u.counts["duplicates"] += len(dropped)


def _conflicts(u: _Unit) -> None:
    for p in list(u.md_files()):
        base = None
        for rx in _CONFLICT:
            m = rx.match(p.name)
            if m:
                base = m.group("base")
                break
        main = p.with_name(f"{base}.md") if base else None
        if not main or not main.exists() or main == p:
            continue
        got, mgot = u.read(p), u.read(main)
        if not got or not mgot:
            continue
        have = {files.strip_src(ln.raw) for _, ln in files.bullet_lines(main)}
        added = 0
        for _, ln in files.bullet_lines(p):
            if files.strip_src(ln.raw) not in have:
                if not u.dry:
                    files.append_line(main, ln.raw)
                have.add(files.strip_src(ln.raw))
                added += 1
        if not u.dry:
            dest = u.base / "Archive" / "conflicts" / u.rel(p).replace("/", "__")
            dest.parent.mkdir(parents=True, exist_ok=True)
            n = 1
            while dest.exists():
                dest = dest.with_name(f"{dest.stem}-{n}{dest.suffix}")
                n += 1
            shutil.move(str(p), str(dest))
        u.counts["conflict_copies"] += 1
        u.counts["conflict_lines_merged"] += added


def _old_ledger_rows(u: _Unit) -> None:
    cutoff = (_today() - datetime.timedelta(days=LEDGER_DAYS)).isoformat()
    for p in sorted((u.base / ".atlas" / "ledger").glob("*.jsonl")):
        try:
            data = p.read_bytes().decode("utf-8", errors="replace")
        except OSError:
            continue
        keep, moved = [], defaultdict(list)
        for ln in data.split("\n"):
            if not ln.strip():
                continue
            try:
                row = json.loads(ln)
                when = str(row.get("read_at", ""))[:10]
            except (ValueError, AttributeError):
                keep.append(ln)
                continue
            if re.fullmatch(r"\d{4}-\d{2}-\d{2}", when) and when < cutoff:
                moved[when[:4]].append(ln)
            else:
                keep.append(ln)
        if not moved:
            continue
        u.counts["ledger_rows_archived"] += sum(len(v) for v in moved.values())
        if u.dry:
            continue
        for year, rows in moved.items():
            dest = u.base / "Archive" / f"ledger-{year}.jsonl"
            dest.parent.mkdir(parents=True, exist_ok=True)
            with open(dest, "ab") as f:
                f.write(("\n".join(rows) + "\n").encode("utf-8"))
        tmp = p.with_name(p.name + ".atlas-tmp")
        tmp.write_bytes((("\n".join(keep) + "\n") if keep else "").encode("utf-8"))
        os.replace(tmp, p)


# ---------------------------------------------------------------- step 4b: links and tags

def _names(u: _Unit) -> dict[str, str]:
    """lowercase title or alias -> display title, for every file in the unit."""
    out: dict[str, str] = {}
    for p in u.md_files(include_archive=True):
        got = u.read(p)
        if not got:
            continue
        meta, _ = files.split_front_matter(got[0])
        title = str(meta.get("title") or p.stem)
        out.setdefault(title.lower(), title)
        al = meta.get("aliases") or []
        for a in ([al] if isinstance(al, str) else al):
            out.setdefault(str(a).lower(), title)
    return out


def _front_matter(u: _Unit) -> None:
    for p in u.md_files():
        if p.name == "AGENTS.md":
            continue
        got = u.read(p)
        if not got:
            continue
        text, nl = got
        lines = text.split("\n")
        fm = files.fm_end(lines)
        need = {"title": p.stem, "type": "note", "tags": "[]", "aliases": "[]"}
        if not fm:
            head = ["---"] + [f"{k}: {v}" for k, v in need.items()] + ["---"]
            u.write(p, "\n".join(head + lines), nl)
            u.counts["front_matter_added"] += 1
            continue
        meta, _ = files.split_front_matter(text)
        missing = [f"{k}: {v}" for k, v in need.items() if k not in meta]
        if missing:
            u.write(p, "\n".join(lines[:fm - 1] + missing + lines[fm - 1:]), nl)
            u.counts["front_matter_added"] += 1


def _add_links(u: _Unit, names: dict[str, str]) -> None:
    cands = sorted((n for n in names if len(n) >= 3), key=len, reverse=True)
    if not cands:
        return
    for p in u.md_files():
        if _skip_prose(p):
            continue
        got = u.read(p)
        if not got:
            continue
        text, nl = got
        lines = text.split("\n")
        meta, _ = files.split_front_matter(text)
        own = {str(meta.get("title") or p.stem).lower()}
        fm = files.fm_end(lines)
        section, changed = "", 0
        for i in range(fm, len(lines)):
            ln = lines[i]
            if ln.startswith("#"):
                section = ln.lstrip("#").strip().lower()
                continue
            if not _is_bullet(ln) or section == "relations" or "[sensitive]" in ln:
                continue
            segs = _segments(ln)
            existing = {m.group(1).strip().lower() for m in _LINK.finditer(ln)}
            for name in cands:
                if name in own or name in existing:
                    continue
                rx = re.compile(r"(?<![\w-])" + re.escape(name) + r"(?![\w-])", re.I)
                for k, (seg, prot) in enumerate(segs):
                    if prot:
                        continue
                    m = rx.search(seg)
                    if m:
                        shown, title = m.group(0), names[name]
                        link = f"[[{title}]]" if shown == title else f"[[{title}|{shown}]]"
                        segs[k:k + 1] = [(seg[:m.start()], False), (link, True), (seg[m.end():], False)]
                        existing.add(name)
                        changed += 1
                        break
            lines[i] = "".join(s for s, _ in segs)
        if changed:
            u.write(p, "\n".join(lines), nl)
            u.counts["links_added"] += changed


def _canon_tags(u: _Unit) -> None:
    def key(t: str) -> str:
        k = t.lower()
        return k[:-1] if len(k) > 3 and k.endswith("s") and not k.endswith("ss") else k

    seen: dict[str, Counter] = defaultdict(Counter)
    paths = [p for p in u.md_files() if not _skip_prose(p)]
    for p in paths:
        got = u.read(p)
        if not got:
            continue
        for ln in got[0].split("\n"):
            if _is_bullet(ln):
                for seg, prot in _segments(ln):
                    if not prot:
                        for t in _TAG.findall(seg):
                            seen[key(t)][t] += 1
    canon: dict[str, str] = {}
    for k, variants in seen.items():
        if len(variants) < 2:
            continue
        lower = Counter()
        for t, n in variants.items():
            lower[t.lower()] += n
        best = sorted(lower, key=lambda t: (-lower[t], len(t), t))[0]
        for t in variants:
            if t != best:
                canon[t] = best
    if not canon:
        return
    for p in paths:
        got = u.read(p)
        if not got:
            continue
        text, nl = got
        lines, changed = text.split("\n"), 0
        for i, ln in enumerate(lines):
            if not _is_bullet(ln):
                continue
            segs = _segments(ln)
            for k, (seg, prot) in enumerate(segs):
                if prot:
                    continue
                new = _TAG.sub(lambda m: "#" + canon.get(m.group(1), m.group(1)), seg)
                if new != seg:
                    segs[k] = (new, False)
                    changed += 1
            lines[i] = "".join(s for s, _ in segs)
        if changed:
            u.write(p, "\n".join(lines), nl)
            u.counts["tags_merged"] += changed


def _cross_level(u: _Unit, allowed: set[str], elsewhere: set[str]) -> None:
    """Remove links whose target exists only in another level, archiving the old line."""
    for p in u.md_files():
        if _skip_prose(p):
            continue
        got = u.read(p)
        if not got:
            continue
        text, nl = got
        lines = text.split("\n")
        fm = files.fm_end(lines)
        changed = 0
        for i in range(fm, len(lines)):
            ln = lines[i]
            if not _is_bullet(ln) or "[[" not in ln:
                continue

            def fix(m):
                name = m.group(1).strip().lower()
                if name in allowed or name not in elsewhere:
                    return m.group(0)
                return (m.group(4) or m.group(1)).strip()

            new = _LINK.sub(fix, ln)
            if new != ln:
                u.archive(p, ln, "dream links: cross-level link removed")
                u.notes.append(f"cross-level link removed in {u.rel(p)}:{i + 1}")
                lines[i] = new
                changed += 1
        if changed:
            u.write(p, "\n".join(lines), nl)
            u.counts["cross_level_links"] += changed


# ---------------------------------------------------------------- step 5: overflow

def _subject(ln: files.Line) -> str | None:
    if ln.category == "pointer":
        return None
    if ln.links:
        return ln.links[0]
    return ln.tags[0] if ln.tags else None


def _overflow(u: _Unit) -> None:
    for fname, limit in LIMITS.items():
        p = u.base / fname
        if not p.exists():
            continue
        for _round in range(10):
            got = u.read(p)
            if not got:
                break
            text, nl = got
            lines = text.split("\n")
            fm = files.fm_end(lines)
            bullets = [(i, files.parse_line(l)) for i, l in enumerate(lines) if i >= fm and _is_bullet(l)]
            if len(bullets) <= limit:
                break
            groups: dict[str, list[int]] = defaultdict(list)
            for i, ln in bullets:
                if ln and not ln.sensitive and (s := _subject(ln)):
                    groups[s].append(i)
            groups = {k: v for k, v in groups.items() if len(v) >= 2}
            if not groups:
                u.notes.append(f"{fname} is over its limit of {limit} but has no subject to move")
                break
            name = max(groups, key=lambda k: (len(groups[k]), k))
            idx = groups[name]
            safe = _BAD_NAME.sub("", name).strip() or "subject"
            dest = u.base / safe / "notes.md"
            if not u.dry:
                if not dest.exists():
                    files.write_text(dest, f"---\ntitle: {name}\ntype: subject\ntags: []\naliases: []\n---\n# {name}\n\n")
                for i in idx:
                    files.append_line(dest, lines[i])
                pointer = f"- [pointer] {name}: {len(idx)} lines moved to [[{name}]]"
                keep = []
                for i, l in enumerate(lines):
                    if i == idx[0]:
                        keep.append(pointer)
                    if i not in idx:
                        keep.append(l)
                files.write_text(p, "\n".join(keep), nl)
            u.counts["overflow_lines_moved"] += len(idx)
            u.notes.append(f"{fname}: moved {len(idx)} lines about {name} to {safe}/notes.md")
            if u.dry:
                break


# ---------------------------------------------------------------- step 6: stale mark

def _stale(u: _Unit) -> None:
    today = _today()
    for p in u.md_files():
        if _skip_prose(p):
            continue
        got = u.read(p)
        if not got:
            continue
        text, nl = got
        lines = text.split("\n")
        changed = 0
        for i in range(files.fm_end(lines), len(lines)):
            ln = files.parse_line(lines[i]) if _is_bullet(lines[i]) else None
            if not ln or "[recheck]" in ln.raw or not ln.category:
                continue
            limit = STALE_DAYS.get(ln.category.lower())
            when = ln.date
            if not when and (m := _TRAIL_DATE.search(ln.raw)):
                when = m.group(1)
            if not limit or not when:
                continue
            try:
                age = (today - datetime.date.fromisoformat(when)).days
            except ValueError:
                continue
            if age > limit:
                tail = scan._SRC_TAIL.search(ln.raw)
                lines[i] = (ln.raw[:tail.start()] + " [recheck] " + ln.raw[tail.start():].lstrip()
                            if tail else ln.raw.rstrip() + " [recheck]")
                changed += 1
        if changed:
            u.write(p, "\n".join(lines), nl)
            u.counts["marked_recheck"] += changed


# ---------------------------------------------------------------- the run

def _units(root: Path, ws: str | None):
    return scan._units(root, ws)


def _runner_ok(target: config.Target) -> str | None:
    if target.type != "team":
        return None
    runner = str(commands._workspace_cfg(target).get("dream_runner") or "")
    if runner and runner not in (_machine(), _person()):
        return f"dream_runner is {runner}"
    return None


def dream(*, ws: str | None = None, dry_run: bool = False, consolidate: bool = True) -> dict:
    root = config.get_root()
    units = _units(root, ws)
    wss = {w.name: w for w in config.load_workspaces(root)}
    all_names: dict[str, dict[str, str]] = {}
    log: list[str] = []
    results: dict[str, dict] = {}

    def say(msg: str) -> None:
        log.append(f"{time.strftime('%H:%M:%S')} {msg}")

    for name, base in _units(root, None):
        if Path(base).exists():
            all_names[name] = _names(_Unit(name, "x", base, True))

    for name, base in units:
        base = Path(base)
        typ = "self" if name == "self" else wss[name].type
        if not base.exists():
            say(f"{name}: folder missing, skipped")
            results[name] = {"status": "skipped", "reason": "folder missing"}
            continue
        target = config.Target(name, typ, base)
        why = _runner_ok(target)
        if why:
            say(f"{name}: skipped ({why})")
            results[name] = {"status": "skipped", "reason": why}
            continue
        if not dry_run and not acquire(base):
            say(f"{name}: skipped (locked by another run)")
            results[name] = {"status": "skipped", "reason": "locked"}
            continue
        u = _Unit(name, typ, base, dry_run)
        try:
            say(f"lock {name}" if not dry_run else f"dry run {name}")
            if not dry_run:
                conn = db.connect()
                try:
                    r = db.reindex(conn, root)
                finally:
                    conn.close()
                say(f"index: {r['files']} files changed, {r['removed']} removed")
            sc = scan.scan_tree(ws=name, fix=not dry_run)
            say(f"scan: {len(sc['secrets'])} secrets, {len(sc['tagged'])} sensitive tagged"
                + (f", {len(sc['errors'])} files unreadable" if sc["errors"] else ""))
            u.counts["secrets"] = len(sc["secrets"])
            u.counts["sensitive_tagged"] = len(sc["tagged"])
            _dedupe(u)
            _conflicts(u)
            _old_ledger_rows(u)
            say(f"clean: {u.counts['duplicates']} duplicates, {u.counts['conflict_copies']} conflict copies merged, "
                f"{u.counts['ledger_rows_archived']} old ledger rows archived")
            _front_matter(u)
            own = _names(u)
            elsewhere = {n for k, v in all_names.items() if k != name for n in v} - set(own)
            allowed = set(own) | ({"me"} if commands._reads_me(target) and typ != "self" else set())
            _cross_level(u, allowed, elsewhere)
            _add_links(u, _names(u))
            _canon_tags(u)
            say(f"links and tags: {u.counts['links_added']} links added, {u.counts['tags_merged']} tags merged, "
                f"{u.counts['cross_level_links']} cross-level links removed, "
                f"{u.counts['front_matter_added']} front matter fixes")
            _overflow(u)
            say(f"overflow: {u.counts['overflow_lines_moved']} lines moved")
            _stale(u)
            say(f"stale: {u.counts['marked_recheck']} lines tagged [recheck]")
            for n in u.notes:
                say(f"note: {n}")
            results[name] = {"status": "done", "counts": dict(u.counts)}
        finally:
            if not dry_run:
                release(base)
    if not dry_run:
        conn = db.connect()
        try:
            db.reindex(conn, root)
        finally:
            conn.close()
    say("consolidate: not available yet" if consolidate else "consolidate: off")
    say("done" + (" (dry run, nothing changed)" if dry_run else ", unlocked"))
    log_path = None
    if not dry_run:
        log_path = config.local_dir() / "logs" / f"dream-{files.today()}.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with open(log_path, "a", encoding="utf-8") as f:
            f.write("\n".join(log) + "\n")
    return {"ok": True, "dry_run": dry_run, "units": results, "log": str(log_path) if log_path else None,
            "message": "\n".join(log)}


# ---------------------------------------------------------------- undo

_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _unlinked(s: str) -> str:
    return _LINK.sub(lambda m: (m.group(4) or m.group(1)).strip(), s)


def undo(date: str, *, ws: str | None = None) -> dict:
    if not _DATE.match(date or ""):
        raise AtlasError("bad_date", f"'{date}' is not a date. Use YYYY-MM-DD.")
    root = config.get_root()
    restored, notes = 0, []
    touched: list[Path] = []
    for name, base in _units(root, ws):
        hist = Path(base) / "Archive" / "history.md"
        if not hist.exists():
            continue
        for _, ln in files.bullet_lines(hist):
            parts = ln.raw[2:].split(" | ")
            if len(parts) < 4:
                continue
            ended = parts[0].partition(" to ")[2] or parts[0]
            reason = parts[-1]
            if ended != date or not reason.startswith("dream"):
                continue
            rel, text = parts[1], " | ".join(parts[2:-1])
            path = (Path(base) / rel).resolve()
            try:
                path.relative_to(Path(base).resolve())
            except ValueError:
                notes.append(f"skipped a row with a path outside {name}")
                continue
            old = "- " + text
            if reason.startswith("dream links") and path.exists():
                want = _unlinked(old)
                cur = next((l for _, l in files.bullet_lines(path)
                            if l.raw != old and _unlinked(l.raw) == want), None)
                if cur:
                    files.replace_line(path, cur.raw, old)
                else:
                    files.append_line(path, old)
            else:
                files.append_line(path, old)
            files.replace_line(hist, ln.raw, None)
            touched.append(path)
            restored += 1
    if touched:
        conn = db.connect()
        try:
            db.reindex(conn, root)
        finally:
            conn.close()
    msg = f"Restored {restored} lines that dreaming moved to history on {date}." + "".join(f"\n{n}" for n in notes)
    return {"ok": True, "restored": restored, "message": msg}
