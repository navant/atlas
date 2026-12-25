"""Dreaming: the one upkeep step. Plain scripts, no AI.

Steps: lock, index, scan (report only), clean, links and tags, overflow, log and unlock.

Every removal goes to Archive/history.md first, so `undo` can bring it back.
Atlas never schedules this itself. The user runs `atlas admin dream` or schedules it.
"""
from __future__ import annotations

import getpass
import json
import os
import re
import shutil
import socket
import time
from collections import Counter, defaultdict
from pathlib import Path

from atlas_cli import config, files, index, memory, scan
from atlas_cli.config import AtlasError

LOCK_TTL = 3 * 3600
LIMITS = {"memory.md": 150, "brief.md": 30, "me.md": 80}
_CONFLICT = [re.compile(r"^(?P<base>.+?) \(\d+\)\.md$", re.I),
             re.compile(r"^(?P<base>.+?)-conflict-.*\.md$", re.I),
             re.compile(r"^(?P<base>.+?) \([^)]*conflict[^)]*\)\.md$", re.I)]
_ATLAS_FOLDER = re.compile(r"(?i)^(\d+[\s._-]*)?(projects|areas|resources|outputs)$")
_JUNK = {".DS_Store", "Thumbs.db", "desktop.ini"}
_LINK = re.compile(r"\[\[([^\]|#]+)(#[^\]|]*)?(\|([^\]]*))?\]\]")
_TAG = re.compile(r"(?<![\w#/&])#([A-Za-z][\w-]*)")
_PROTECT = re.compile(r"\[\[.*?\]\]|`[^`]*`|\S*://\S*|\(src: [^)]*\)|\[[^\]]*\]")
# iCloud names a conflict copy "memory 2.md". Only the fixed files are treated that way: a note
# called "Chapter 2.md" is a real note.
_ICLOUD_COPY = re.compile(r"^(?P<base>memory|me|brief|AGENTS) \d+\.md$", re.I)
_CALENDAR = set("jan feb mar apr may jun jul aug sep sept oct nov dec january february march april june july "
                "august september october november december mon tue wed thu fri sat sun monday tuesday "
                "wednesday thursday friday saturday sunday today tomorrow yesterday daily weekly monthly "
                "yearly".split())
_DATE_LIKE = re.compile(r"^[\d\s./-]+$")
_LEAD = re.compile(r"^[\s>*_+\-]*(\[[ xX]\]\s*)?[*_\s]*")
_BAD_NAME = re.compile(r"[^\w .-]+")


def _machine() -> str:
    return socket.gethostname()


def _person() -> str:
    return os.environ.get("ATLAS_PERSON") or getpass.getuser() or ""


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
            if rel.parts[0] == "AI-Toolkit":  # copies of other tools' setup, kept byte for byte
                continue
            if any(part.lower() == "templates" for part in rel.parts[:-1]):  # note templates: slots repeat on purpose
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


def _is_memory_line(ln: str) -> bool:
    """A memory line, `- [category] text`. Empty bullets, task boxes and template slots like
    `- **This Year:**` repeat on purpose in notes, so they are never duplicates."""
    parsed = files.parse_line(ln)
    return bool(parsed and parsed.category and parsed.category.strip() and parsed.category.strip().lower() != "x"
                and parsed.text.strip())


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
            if i >= fm and _is_memory_line(ln) and "[sensitive]" not in ln:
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
        for rx in _CONFLICT + [_ICLOUD_COPY]:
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


_NOT_TARGETS = {"agents.md", "claude.md", "memory.md", "history.md"}


def _is_target(p: Path) -> bool:
    """Fixed files are rules and logs, not pages to link to. Their titles (often the workspace
    name) must not turn every mention of 'Claude' or a client into a link, or into a cross-level one."""
    return p.name.lower() not in _NOT_TARGETS


def _linkable(u: _Unit):
    """Files that links may point to. Archive copies (old versions, deleted files, conflict copies)
    and conflict copies still in place are not pages."""
    for p in u.md_files(include_archive=True):
        rel = p.relative_to(u.base).parts
        if rel[0] == "Archive" and len(rel) > 2 and rel[1] in ("versions", "deleted", "conflicts"):
            continue
        if any(rx.match(p.name) for rx in _CONFLICT + [_ICLOUD_COPY]):
            continue
        yield p


def _names(u: _Unit) -> dict[str, str]:
    """lowercase title or alias -> display title, for every linkable file in the unit."""
    out: dict[str, str] = {}
    for p in _linkable(u):
        if not _is_target(p):
            continue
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


def _stems(u: _Unit) -> dict[str, str]:
    """lowercase title or alias -> file name (no .md), when the two differ and the file name is unique.

    Obsidian resolves [[X]] by file name; Atlas by title or alias. Linking to the file name, with the
    title as the shown text, makes a link work in both and keeps the Obsidian graph connected.
    """
    by_stem: dict[str, list[Path]] = {}
    for p in _linkable(u):
        by_stem.setdefault(p.stem.lower(), []).append(p)
    out: dict[str, str] = {}
    for stem, paths in by_stem.items():
        if len(paths) != 1 or not _is_target(paths[0]):
            continue  # repeated names and fixed files are not link targets
        got = u.read(paths[0])
        if not got:
            continue
        meta, _ = files.split_front_matter(got[0])
        title = str(meta.get("title") or paths[0].stem)
        if title.lower() == stem:
            continue
        al = meta.get("aliases") or []
        for name in [title] + [str(a) for a in ([al] if isinstance(al, str) else al)]:
            out.setdefault(name.lower(), paths[0].stem)
    return out


def _file_names(u: _Unit) -> set[str]:
    return {p.stem.lower() for p in u.md_files(include_archive=True) if _is_target(p)}


def _front_matter(u: _Unit) -> None:
    for p in u.md_files():
        if p.name in ("AGENTS.md", "CLAUDE.md", "history.md"):  # rules, pointer, Atlas's own log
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


_NAMED_TYPES = {"person", "project", "client", "area", "company", "org", "organisation", "organization", "me"}
_LOOKS_NAMED = re.compile(r"^(?=.*[A-Z].*[A-Z]|.*\d)\S+$")   # OpenClaw, AltZero, NVDA, LLM, GPT4


def _forms(u: _Unit) -> dict[str, set[str]]:
    """Names that may become links, lowercase -> as written in a title or alias.

    A one-word title is often an ordinary word ("Nature", "Cloud", "What"), so it links only when it
    looks like a name (more than one capital, or a digit) or its page is a person, project, client or
    area page. Names of several words always qualify.
    """
    out: dict[str, set[str]] = {}
    for p in _linkable(u):
        if not _is_target(p):
            continue
        got = u.read(p)
        if not got:
            continue
        meta, _ = files.split_front_matter(got[0])
        named = str(meta.get("type") or "").lower() in _NAMED_TYPES
        al = meta.get("aliases") or []
        for name in [str(meta.get("title") or p.stem)] + [str(a) for a in ([al] if isinstance(al, str) else al)]:
            if " " in name.strip() or named or _LOOKS_NAMED.match(name):
                out.setdefault(name.lower(), set()).add(name)
    return out


def _worth_linking(name: str, shown: str, before: str, forms: dict[str, set[str]]) -> bool:
    """A plain mention becomes a link only when it surely means that page.

    `name` is the matched title or alias, lowercased. The mention must be written exactly as a title
    or alias ("Initiative one", not "initiative one"; add an alias for another spelling), so
    everyday words ("this month", "everything else") stay plain. A one-word name must also be one
    `_forms` allows and not open a sentence. Dates, numbers and calendar words are never linked.
    """
    if _DATE_LIKE.match(name) or name.lower() in _CALENDAR:
        return False
    if name not in forms or shown not in forms[name]:
        return False
    if " " in name.strip():
        return True
    lead = _LEAD.sub("", before, count=1)
    return bool(lead.strip()) and not re.search(r"[.!?:]\s*$", lead)


def _add_links(u: _Unit, names: dict[str, str], stems: dict[str, str] | None = None) -> None:
    cands = sorted((n for n in names if len(n) >= 3), key=len, reverse=True)
    if not cands:
        return
    forms = _forms(u)
    rx = re.compile(r"(?<![\w#/-])(?:" + "|".join(re.escape(n) for n in cands) + r")(?![\w-])", re.I)
    for p in u.md_files():
        if _skip_prose(p):
            continue
        got = u.read(p)
        if not got:
            continue
        text, nl = got
        lines = text.split("\n")
        meta, _ = files.split_front_matter(text)
        al = meta.get("aliases") or []
        own = {str(meta.get("title") or p.stem).lower(), p.stem.lower()}
        own |= {str(a).lower() for a in ([al] if isinstance(al, str) else al)}
        fm = files.fm_end(lines)
        section, changed = "", 0
        for i in range(fm, len(lines)):
            ln = lines[i]
            if ln.startswith("#"):
                section = ln.lstrip("#").strip().lower()
                continue
            if not _is_bullet(ln) or section == "relations" or "[sensitive]" in ln:
                continue
            existing = set()
            for m in _LINK.finditer(ln):
                existing.add(m.group(1).strip().lower())
                if m.group(3):
                    existing.add(m.group(4).strip().lower())
            existing |= {k for k, s in (stems or {}).items() if s.lower() in existing}
            out, done = [], 0
            for seg, prot in _segments(ln):
                if prot:
                    out.append(seg)
                    done += len(seg)
                    continue
                pos, parts = 0, []
                for m in rx.finditer(seg):
                    name, shown = m.group(0).lower(), m.group(0)
                    if name in own or name in existing or name not in names:
                        continue
                    if not _worth_linking(name, shown, ln[:done + m.start()], forms):
                        continue
                    title = names[name]
                    target = (stems or {}).get(name) or title
                    parts += [seg[pos:m.start()], f"[[{target}]]" if shown == target else f"[[{target}|{shown}]]"]
                    pos = m.end()
                    existing.add(name)
                    changed += 1
                parts.append(seg[pos:])
                out.append("".join(parts))
                done += len(seg)
            lines[i] = "".join(out)
        if changed:
            u.write(p, "\n".join(lines), nl)
            u.counts["links_added"] += changed


def _obsidian_links(u: _Unit, stems: dict[str, str], names: dict[str, str] | None = None) -> None:
    """Point [[Title]] and [[alias]] links at the file name, so Obsidian resolves them too.

    A link to a file name that is no longer unique (a second brief.md appeared) goes back to
    [[Title]], or to the new unique file name of that title.
    """
    counts: dict[str, int] = {}
    for f in u.md_files(include_archive=True):
        counts[f.stem.lower()] = counts.get(f.stem.lower(), 0) + 1
    ambiguous = {s for s, n in counts.items() if n > 1}
    names = names or {}
    if not stems and not ambiguous:
        return

    def fix(m: re.Match) -> str:
        name = m.group(1).strip()
        if name.lower() in ambiguous and m.group(3) and m.group(4).strip().lower() in names:
            title = names[m.group(4).strip().lower()]
            target = stems.get(title.lower()) or title
            shown = m.group(4)
            return f"[[{target}{m.group(2) or ''}]]" if shown == target else f"[[{target}{m.group(2) or ''}|{shown}]]"
        stem = stems.get(name.lower())
        if not stem or stem.lower() == name.lower():
            return m.group(0)
        shown = m.group(4) if m.group(3) else name
        return f"[[{stem}{m.group(2) or ''}|{shown}]]"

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
            ln = lines[i]
            if not _is_bullet(ln) or "[sensitive]" in ln or "[[" not in ln:
                continue
            new = _LINK.sub(fix, ln)
            if new != ln:
                lines[i] = new
                changed += 1
        if changed:
            u.write(p, "\n".join(lines), nl)
            u.counts["links_fixed_for_obsidian"] += changed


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
    limits = config.read_atlas(config.get_root()).get("limits") or LIMITS
    for fname, limit in limits.items():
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


def _is_empty(p: Path) -> bool:
    return p.is_dir() and not p.is_symlink() and all(c.name in _JUNK and c.is_file() for c in p.iterdir())


def _empty_folders(u: _Unit, listed: set[str]) -> None:
    """Remove empty folders Atlas made: folders from atlas.json or the old defaults, and empty
    AI-Toolkit kind folders. A folder holding anything, or one Atlas did not make, stays."""
    found: list[Path] = []
    tk = u.base / "AI-Toolkit"
    if tk.is_dir() and not tk.is_symlink():
        kinds = [k for k in sorted(tk.iterdir()) if _is_empty(k)]
        found += kinds
        rest = [c for c in tk.iterdir() if c not in kinds and c.name not in _JUNK]
        if not rest:
            found.append(tk)
    for c in sorted(u.base.iterdir()):
        if c.name in ("Archive", "AI-Toolkit") or c.name.startswith("."):
            continue
        if (c.name in listed or _ATLAS_FOLDER.match(c.name)) and _is_empty(c):
            found.append(c)
    for p in found:
        u.counts["empty_folders_removed"] += 1
        if u.dry:
            continue
        for junk in p.iterdir():
            junk.unlink()
        p.rmdir()
        files.history_append(u.history, started=None, ended=files.today(), file=u.rel(p) + "/",
                             text="empty folder", reason="dream empty folder")


def _units(root: Path, ws: str | None):
    return scan._units(root, ws)


def _runner_ok(target: config.Target) -> str | None:
    if target.type != "team":
        return None
    runner = str(memory._workspace_cfg(target).get("dream_runner") or "")
    if runner and runner not in (_machine(), _person()):
        return f"dream_runner is {runner}"
    return None


def dream(*, ws: str | None = None, dry_run: bool = False) -> dict:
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
            probe = _Unit(name, "x", base, True)
            all_names[name] = {**_names(probe), **{s: s for s in _file_names(probe)}}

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
                conn = index.connect()
                try:
                    r = index.reindex(conn, root)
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
            say(f"clean: {u.counts['duplicates']} duplicates, {u.counts['conflict_copies']} conflict copies merged")
            _front_matter(u)
            own = set(_names(u)) | _file_names(u)
            elsewhere = {n for k, v in all_names.items() if k != name for n in v} - own
            allowed = own | ({"me"} if memory._reads_me(target) and typ != "self" else set())
            _cross_level(u, allowed, elsewhere)
            stems = _stems(u)
            _add_links(u, _names(u), stems)
            _obsidian_links(u, stems, _names(u))
            _canon_tags(u)
            say(f"links and tags: {u.counts['links_added']} links added, "
                f"{u.counts['links_fixed_for_obsidian']} links pointed at file names, {u.counts['tags_merged']} tags merged, "
                f"{u.counts['cross_level_links']} cross-level links removed, "
                f"{u.counts['front_matter_added']} front matter fixes")
            _overflow(u)
            say(f"overflow: {u.counts['overflow_lines_moved']} lines moved")
            _empty_folders(u, set(config.read_atlas(root).get("folders") or []))
            say(f"empty folders: {u.counts['empty_folders_removed']} removed")
            for n in u.notes:
                say(f"note: {n}")
            results[name] = {"status": "done", "counts": dict(u.counts)}
        finally:
            if not dry_run:
                release(base)
    if not dry_run:
        conn = index.connect()
        try:
            index.reindex(conn, root)
        finally:
            conn.close()
    say("done" + (" (dry run, nothing changed)" if dry_run else ", unlocked"))
    log_path = None
    if not dry_run:
        log_path = config.local_dir() / "logs" / f"dream-{files.today()}.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with open(log_path, "a", encoding="utf-8") as f:
            f.write("\n".join(log) + "\n")
    r = {"ok": True, "dry_run": dry_run, "units": results, "log": str(log_path) if log_path else None,
         "message": "\n".join(log)}
    if dry_run:
        return files.with_next(r, "if the preview looks right, run it without --dry-run.")
    return files.with_next(r, f"check the changes in Archive/history.md; atlas admin undo {files.today()} reverses this run.")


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
            if reason.startswith("dream empty folder"):
                path.mkdir(parents=True, exist_ok=True)
                files.replace_line(hist, ln.raw, None)
                restored += 1
                continue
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
        conn = index.connect()
        try:
            index.reindex(conn, root)
        finally:
            conn.close()
    msg = f"Restored {restored} lines that dreaming moved to history on {date}." + "".join(f"\n{n}" for n in notes)
    return {"ok": True, "restored": restored, "message": msg}
