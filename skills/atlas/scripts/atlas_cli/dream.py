"""Dreaming: the one upkeep step. Plain scripts, no AI.

Steps: lock, index, scan, clean, links and tags, overflow, empty folders, review, log and unlock.

Every removal goes to Archive/history.md first, so `undo` can bring it back.
Atlas never schedules this itself. The user runs `atlas admin dream` or schedules it.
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
        atlas = config.read_atlas(config.get_root())
        self.scope = atlas.get("dream_scope") or "memory"
        self.memory_files = set(atlas.get("limits") or LIMITS)

    def owns(self, p: Path) -> bool:
        """True when the dream may change this file. By default that is only Atlas's own memory
        files at the top of the level (memory.md, me.md, brief.md): other notes in the folder are
        the user's. dream_scope "all" in atlas.json opens every Markdown file to the dream."""
        return (self.scope == "all" or (p.parent == self.base and p.name in self.memory_files)
                or (memory._SUBJECT_NAME.match(p.name) is not None and memory._is_subject(p)))

    def edits(self):
        """Files the dream may change. Every file is still read for link targets."""
        return (p for p in self.md_files() if self.owns(p))

    def md_files(self, include_archive: bool = False):
        for p in scan._md_files(self.base):
            rel = p.relative_to(self.base)
            if not include_archive and rel.parts[0] == "Archive":
                continue
            if rel.parts[0] == "AI-Toolkit":  # copies of other tools' setup, kept byte for byte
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

def _file_rank(u: _Unit, p: Path) -> tuple:
    """Where a merged line lives: memory.md first, then notes.md, then the newest year file."""
    if p.parent == u.base and p.name in u.memory_files:
        return (0, p.name != "memory.md", "")
    m = re.match(r"^(?:atlas-)?notes(?:-(\d{4}))?\.md$", p.name)
    if m:
        return (1 if not m.group(1) else 2, -int(m.group(1) or 0), u.rel(p))
    return (3, 0, u.rel(p))


def _memory_lines(u: _Unit) -> list[tuple[Path, int, files.Line]]:
    """Current, non-sensitive bullet lines of every memory file in the level, best file first."""
    out = []
    for p in sorted(memory.memory_files(config.get_root(), u.target), key=lambda q: _file_rank(u, q)):
        got = u.read(p)
        if not got:
            continue
        out += [(p, i, ln) for i, ln in memory.memory_bullets(got[0].split("\n"))]
    return out


def _merge_repeats(u: _Unit) -> None:
    """Combine safe repeats across all memory files (section 3 rules). Only identical text in a team."""
    strict = u.type == "team"
    groups: dict[tuple, list] = {}
    for item in _memory_lines(u):
        groups.setdefault(files.safe_key(item[2], strict=strict), []).append(item)
    edits: dict[Path, dict[int, str | None]] = {}
    for items in groups.values():
        if len(items) < 2:
            continue
        sp, si, merged = items[0]
        for _, _, ln in items[1:]:
            merged = files.merge_lines(merged, ln)
        keep = u.rel(sp)
        for p, i, ln in items[1:]:
            u.archive(p, ln.raw, f"dream clean: merged into {keep}")
            edits.setdefault(p, {})[i] = None
            u.counts["duplicates"] += 1
        if merged.raw != items[0][2].raw:
            if not u.dry:
                files.history_append(u.history, started=None, ended=files.today(), file=keep,
                                     text=items[0][2].raw[2:], reason=f"dream clean: changed to {merged.raw[2:]}")
            edits.setdefault(sp, {})[si] = merged.raw
    for p, ch in edits.items():
        got = u.read(p)
        if not got or not u.owns(p):
            continue
        lines = got[0].split("\n")
        for i in sorted(ch, reverse=True):
            if ch[i] is None:
                del lines[i]
            else:
                lines[i] = ch[i]
        u.write(p, "\n".join(lines), got[1])


_STALE_DAYS = {"status": 30, "next": 30, "goal": 30, "fact": 90, "risk": 90}


def _review(u: _Unit) -> dict:
    """Report only: similar pairs for an AI to settle, undated lines and stale lines."""
    today = datetime.date.fromisoformat(files.today())
    items = _memory_lines(u)
    where = lambda p, i, ln: {"file": u.rel(p), "line_no": i + 1, "raw": ln.raw}
    undated = [where(*x) for x in items if not x[2].date]
    stale = []
    for p, i, ln in items:
        days = _STALE_DAYS.get((ln.category or "").lower())
        if days and ln.date and (today - datetime.date.fromisoformat(ln.date)).days > days:
            stale.append(where(p, i, ln))
    by_token: dict[str, list[int]] = {}
    for n, (_, _, ln) in enumerate(items):
        toks = {w for w in files._words(ln) if w not in files._STOP}
        toks |= {"[[" + x.lower() for x in ln.links} | {"#" + t.lower() for t in ln.tags if t.lower() != "important"}
        for t in toks:
            by_token.setdefault(t, []).append(n)
    seen, pairs = set(), []
    for ids in by_token.values():
        for x in range(len(ids)):
            for y in range(x + 1, len(ids)):
                a, b = ids[x], ids[y]
                if (a, b) in seen:
                    continue
                seen.add((a, b))
                la, lb = items[a][2], items[b][2]
                if files.safe_key(la) == files.safe_key(lb) or files.similarity(la, lb) < 0.5:
                    continue
                if memory.is_reviewed(u.target, la, lb):
                    continue
                pairs.append({"a": where(*items[a]), "b": where(*items[b])})
    return {"similar_pairs": pairs, "undated": undated, "stale": stale,
            "pages": memory.page_suggestions(u.target.name if u.target.type != "self" else "self")}


def _conflicts(u: _Unit) -> None:
    for p in list(u.md_files()):
        base = None
        for rx in _CONFLICT:
            m = rx.match(p.name)
            if m:
                base = m.group("base")
                break
        main = p.with_name(f"{base}.md") if base else None
        if not main or not main.exists() or main == p or not u.owns(main):
            continue
        got, mgot = u.read(p), u.read(main)
        if not got or not mgot:
            continue
        have = {ln.raw for _, ln in files.bullet_lines(main)}
        added = 0
        for _, ln in files.bullet_lines(p):
            if ln.raw not in have:  # repeats are combined by the next step, by the section 3 rules
                if not u.dry:
                    files.append_line(main, ln.raw)
                have.add(ln.raw)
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


def _names(u: _Unit) -> dict[str, str]:
    """lowercase title or alias -> display title, for every linkable file in the unit."""
    out: dict[str, str] = {}
    for p in u.md_files(include_archive=True):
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
    for p in u.md_files(include_archive=True):
        by_stem.setdefault(p.stem.lower(), []).append(p)
    out: dict[str, str] = {}
    for stem, paths in by_stem.items():
        if len(paths) != 1 or not _is_target(paths[0]):
            continue  # repeated names and fixed files are not link targets
        if u.rel(paths[0]).split("/")[0] == "Archive":
            continue  # old versions and deleted files keep their titles, but a link must point at the live page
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
    for p in u.edits():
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

    for p in u.edits():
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
    paths = [p for p in u.edits() if not _skip_prose(p)]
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
    for p in u.edits():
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
    m = re.search(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|([^\]]*))?\]\]", ln.text)
    if m:  # the shown title, so [[notes|Big topic]] and [[Big topic]] are one subject
        return (m.group(2) or m.group(1)).strip()
    tags = [t for t in ln.tags if t.lower() != "important"]
    return tags[0] if tags else None


def _split_relations(lines: list[str]) -> tuple[list[str], list[str]]:
    i = next((n for n, x in enumerate(lines) if x.strip() == "## Relations"), len(lines))
    return lines[:i], lines[i:]


def _subject_bullets(p: Path) -> list[str]:
    """Bullet lines of an Atlas subject file, leaving out its ## Relations section."""
    if not p.exists():
        return []
    lines = files.read_text(p, errors="replace")[0].split("\n")
    main, _ = _split_relations(lines[files.fm_end(lines):])
    return [x for x in main if _is_bullet(x)]


def _new_subject_file(dest: Path, title: str, part_of: str | None = None) -> None:
    rel = f"\n## Relations\n- part_of [[{part_of}]]\n" if part_of else ""
    files.write_text(dest, f"---\ntitle: {title}\ntype: subject\ntags: []\naliases: []\n---\n# {title}\n\n{rel}")


def _add_lines(dest: Path, rows: list[str]) -> None:
    """Add bullet lines to an Atlas subject file, before its ## Relations section."""
    text, nl = files.read_text(dest)
    lines = text.rstrip("\n").split("\n")
    main, rel = _split_relations(lines)
    while main and not main[-1].strip() and rel:
        main.pop()
    have = set(main)
    main += [r for r in rows if r not in have]
    files.write_text(dest, "\n".join(main + ([""] + rel if rel else [])) + "\n", nl)


def _sort_subject(u: _Unit, p: Path) -> None:
    """Newest first, undated last, ## Relations kept at the end."""
    got = u.read(p)
    if not got or u.dry:
        return
    lines = got[0].split("\n")
    fm = files.fm_end(lines)
    main, rel = _split_relations(lines[fm:])
    bullets = [x for x in main if _is_bullet(x)]
    dated = sorted(bullets, key=lambda x: (files.parse_line(x).date or ""), reverse=True)
    it = iter(dated)
    out = [next(it) if _is_bullet(x) else x for x in main]
    if out != main:
        u.write(p, "\n".join(lines[:fm] + out + rel), got[1])


def _subject_dest(u: _Unit, name: str) -> Path:
    folder = u.base / (_BAD_NAME.sub("", name).strip() or "subject")
    notes = folder / "notes.md"
    return notes if not notes.exists() or memory._is_subject(notes) else folder / "atlas-notes.md"


def _move_out(u: _Unit, src: Path, rows: list[str], dest: Path) -> None:
    for r in rows:
        u.archive(src, r, f"dream overflow to {u.rel(dest)}")
    _add_lines(dest, rows)


def _split_years(u: _Unit, p: Path, limit: int) -> None:
    """A subject file over the limit keeps undated and newest lines; older lines go to <stem>-<year>.md."""
    bullets = _subject_bullets(p)
    if len(bullets) <= limit:
        return
    parsed = [(x, files.parse_line(x)) for x in bullets]
    # [sensitive] lines are never moved automatically: they stay, counted with the undated ones
    dated = sorted([t for t in parsed if t[1] and t[1].date and not t[1].sensitive],
                   key=lambda t: t[1].date, reverse=True)
    undated = len(parsed) - len(dated)
    move = [t for t in dated[max(limit - undated, 0):]]
    if not move:
        u.notes.append(f"{u.rel(p)} is over its limit but its extra lines have no date")
        return
    if u.dry:
        u.counts["overflow_lines_moved"] += len(move)
        return
    meta, _ = files.split_front_matter(files.read_text(p)[0])
    title = str(meta.get("title") or p.parent.name)
    by_year: dict[str, list[str]] = defaultdict(list)
    for raw, ln in move:
        by_year[ln.date[:4]].append(raw)
    for year, rows in sorted(by_year.items()):
        dest = p.with_name(f"{p.stem}-{year}.md")
        if not dest.exists():
            _new_subject_file(dest, f"{title} {year}", part_of=title)
        _move_out(u, p, rows, dest)
        _sort_subject(u, dest)
    gone = {raw for raw, _ in move}
    text, nl = files.read_text(p)
    files.write_text(p, "\n".join(x for x in text.split("\n") if x not in gone), nl)
    u.counts["overflow_lines_moved"] += len(move)


def _pointer_for(u: _Unit, main: Path) -> str | None:
    meta, _ = files.split_front_matter(files.read_text(main, errors="replace")[0])
    name = str(meta.get("title") or main.parent.name)
    rows = list(_subject_bullets(main))
    for q in sorted(main.parent.glob(f"{main.stem}-[0-9][0-9][0-9][0-9].md")):
        rows += _subject_bullets(q)
    if not rows:
        return None
    dates = sorted(d for d in (getattr(files.parse_line(x), "date", None) for x in rows) if d)
    span = f", {dates[0]} to {dates[-1]}" if dates else ""
    stem = _stems(u).get(name.lower())
    link = f"[[{stem}|{name}]]" if stem else f"[[{name}]]"  # the form the links step writes, so runs stay stable
    return f"- [pointer] {name}: {len(rows)} lines in {link}{span} (updated {files.today()})"


def _overflow(u: _Unit) -> None:
    limits = config.read_atlas(config.get_root()).get("limits") or LIMITS
    u.counts["overflow_lines_moved"] += 0
    touched: dict[str, Path] = {}
    for fname, limit in limits.items():
        p = u.base / fname
        if not p.exists():
            continue
        for _round in range(10):
            got = u.read(p)
            if not got:
                break
            lines = got[0].split("\n")
            fm = files.fm_end(lines)
            bullets = [(i, files.parse_line(l)) for i, l in enumerate(lines) if i >= fm and _is_bullet(l)]
            if len(bullets) <= limit:
                break
            groups: dict[str, list[int]] = defaultdict(list)
            for i, ln in bullets:
                if ln and not ln.sensitive and not ln.important and (s := _subject(ln)):
                    groups[s].append(i)
            groups = {k: v for k, v in groups.items() if len(v) >= 2}
            if not groups:
                left = sum(1 for _, ln in bullets if ln and ln.important)
                u.notes.append(f"{fname} is over its limit of {limit}, but the lines left are #important ({left})"
                               " or have no subject; nothing moved" if left else
                               f"{fname} is over its limit of {limit} but has no subject to move")
                break
            name = max(groups, key=lambda k: (len(groups[k]), k))
            idx = groups[name]
            dest = _subject_dest(u, name)
            u.counts["overflow_lines_moved"] += len(idx)
            u.notes.append(f"{fname}: moved {len(idx)} lines about {name} to {u.rel(dest)}")
            if u.dry:
                break
            if not dest.exists():
                _new_subject_file(dest, name)
            _move_out(u, p, [lines[i] for i in idx], dest)
            gone = set(idx)
            marker = f"\0pointer {name}"
            keep = [(marker if i == idx[0] else l) for i, l in enumerate(lines) if i not in gone or i == idx[0]]
            u.write(p, "\n".join(keep), got[1])
            touched[name] = dest
        if u.dry or fname != "memory.md":
            continue
        _pointers(u, p, touched)
    for q in list(u.md_files()):
        if q.name in ("notes.md", "atlas-notes.md") and memory._is_subject(q):
            _split_years(u, q, limits.get("memory.md", 150))
            if not u.dry:
                for y in [q, *sorted(q.parent.glob(f"{q.stem}-[0-9][0-9][0-9][0-9].md"))]:
                    _sort_subject(u, y)


def _pointers(u: _Unit, mem: Path, touched: dict[str, Path]) -> None:
    """One pointer per subject in memory.md, replaced each run (history keeps the old one)."""
    got = u.read(mem)
    if not got:
        return
    lines = got[0].split("\n")
    subjects = dict(touched)
    for x in lines:
        m = re.match(r"^- \[pointer\] (.+?): ", x)
        if m and m.group(1) not in subjects:
            dest = _subject_dest(u, m.group(1))
            if dest.exists():
                subjects[m.group(1)] = dest
    for name, dest in subjects.items():
        new = _pointer_for(u, dest)
        if not new:
            continue
        marker = f"\0pointer {name}"
        olds = [i for i, x in enumerate(lines) if x.startswith(f"- [pointer] {name}: ")]
        spots = [i for i, x in enumerate(lines) if x == marker]
        if olds and lines[olds[0]] == new and not spots:
            continue
        before = lines[olds[0]] if olds else None
        at = olds[0] if olds else spots[0]
        lines[at] = new
        lines = [x for i, x in enumerate(lines) if i == at or (i not in olds and x != marker)]
        files.history_append(u.history, started=None, ended=files.today(), file=u.rel(mem),
                             text=before[2:] if before else "(none)", reason=f"dream pointer: replaced by {new[2:]}")
    lines = [x for x in lines if not x.startswith("\0pointer ")]
    if lines != got[0].split("\n"):
        u.write(mem, "\n".join(lines), got[1])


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


@memory._tracked("dream", every=True)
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
            _conflicts(u)
            _merge_repeats(u)
            say(f"clean: {u.counts['duplicates']} duplicates, {u.counts['conflict_copies']} conflict copies merged")
            _front_matter(u)
            own = set(_names(u)) | _file_names(u)
            elsewhere = {n for k, v in all_names.items() if k != name for n in v} - own
            allowed = own | ({"me"} if memory._reads_me(target) and typ != "self" else set())
            _cross_level(u, allowed, elsewhere)
            stems = _stems(u)
            _obsidian_links(u, stems, _names(u))
            _canon_tags(u)
            say(f"links and tags: {u.counts['links_fixed_for_obsidian']} links pointed at file names, {u.counts['tags_merged']} tags merged, "
                f"{u.counts['cross_level_links']} cross-level links removed, "
                f"{u.counts['front_matter_added']} front matter fixes")
            _overflow(u)
            say(f"overflow: {u.counts['overflow_lines_moved']} lines moved")
            _empty_folders(u, set(config.read_atlas(root).get("folders") or []))
            say(f"empty folders: {u.counts['empty_folders_removed']} removed")
            for n in u.notes:
                say(f"note: {n}")
            review = _review(u)
            say(f"review: {len(review['similar_pairs'])} similar pairs, {len(review['undated'])} undated, "
                f"{len(review['stale'])} stale")
            results[name] = {"status": "done", "counts": dict(u.counts), "review": review, "notes": list(u.notes)}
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


def _rows(hist: Path) -> list[tuple[str, str, str, str, str]]:
    """History rows as (raw, ended, file, text, reason), in file order."""
    out = []
    for _, ln in files.bullet_lines(hist):
        parts = ln.raw[2:].split(" | ")
        if len(parts) < 4:
            continue
        out.append((ln.raw, parts[0].partition(" to ")[2] or parts[0], parts[1], " | ".join(parts[2:-1]), parts[-1]))
    return out


def _inside(base: Path, rel: str) -> Path | None:
    path = (Path(base) / rel).resolve()
    try:
        path.relative_to(Path(base).resolve())
    except ValueError:
        return None
    return path


def _swap(path: Path, cur: str, old: str | None) -> bool:
    try:
        files.replace_line(path, cur, old)
        return True
    except AtlasError:
        return False


def _link_form(raw: str) -> str:
    """[[file|Title]] and [[Title]] compare equal."""
    return re.sub(r"\[\[[^\]|]+\|([^\]]+)\]\]", r"[[\1]]", raw)


_SETTLE_REASONS = ("superseded_by ", "rejected_for ", "merged_into ")


def _undo_line(root: Path, date: str, ws: str | None, line: str) -> dict:
    """Reverse one settle: put the removed line back and the survivor as it was."""
    line = line.rstrip("\r\n")
    for name, base in _units(root, ws):
        hist = Path(base) / "Archive" / "history.md"
        if not hist.exists():
            continue
        rows = _rows(hist)
        for n in range(len(rows) - 1, -1, -1):
            raw, ended, rel, text, reason = rows[n]
            if ended != date or "- " + text != line or not reason.startswith(_SETTLE_REASONS):
                continue
            path = _inside(base, rel)
            nxt = rows[n + 1] if n + 1 < len(rows) and rows[n + 1][4].startswith("settle_changed_to ") else None
            if not path:
                break
            if nxt:
                spath = _inside(base, nxt[2])
                after = "- " + nxt[4][len("settle_changed_to "):]
                if not spath or not spath.exists() or not any(l.raw == after for _, l in files.bullet_lines(spath)):
                    raise AtlasError("line_not_found", "The line that replaced it has changed since, so it cannot be "
                                                       "undone safely. Fetch the file and fix it by hand.")
                files.replace_line(spath, after, "- " + nxt[3])
                files.replace_line(hist, nxt[0], None)
            path.parent.mkdir(parents=True, exist_ok=True)
            files.append_line(path, line)
            files.replace_line(hist, raw, None)
            conn = index.connect()
            try:
                index.reindex(conn, root)
            finally:
                conn.close()
            return {"ok": True, "restored": 1, "message": f"Put back the settled line in {name}/{rel}."}
    raise AtlasError("line_not_found", f"No settled line on {date} matches that text exactly.")


@memory._tracked("undo", every=True)
def undo(date: str, *, ws: str | None = None, line: str | None = None) -> dict:
    if not _DATE.match(date or ""):
        raise AtlasError("bad_date", f"'{date}' is not a date. Use YYYY-MM-DD.")
    root = config.get_root()
    if line:
        return _undo_line(root, date, ws, line)
    restored, notes = 0, []
    touched: list[Path] = []
    for name, base in _units(root, ws):
        hist = Path(base) / "Archive" / "history.md"
        if not hist.exists():
            continue
        for raw, ended, rel, text, reason in reversed(_rows(hist)):  # newest first, so later runs undo first
            if ended != date or not reason.startswith("dream"):
                continue
            path = _inside(base, rel)
            if not path:
                notes.append(f"skipped a row with a path outside {name}")
                continue
            old = "- " + text
            if reason.startswith("dream empty folder"):
                path.mkdir(parents=True, exist_ok=True)
                files.replace_line(hist, raw, None)
                restored += 1
                continue
            if reason.startswith("dream pointer: replaced by "):
                new = "- " + reason[len("dream pointer: replaced by "):]
                if path.exists():
                    cur = next((l.raw for _, l in files.bullet_lines(path)
                                if l.raw == new or l.raw.startswith(new.split(": ")[0] + ": ")), None)
                    if cur:
                        _swap(path, cur, None if text == "(none)" else old)
                    elif text != "(none)":
                        files.append_line(path, old)
            elif reason.startswith("dream overflow to "):
                dest = _inside(base, reason[len("dream overflow to "):])
                if dest and dest.exists():  # the links step may have rewritten [[X]] to [[file|X]] since
                    cur = next((l.raw for _, l in files.bullet_lines(dest) if _link_form(l.raw) == _link_form(old)), None)
                    if cur:
                        _swap(dest, cur, None)
                    touched.append(dest)
                files.append_line(path, old)
            elif reason.startswith("dream clean: changed to ") and path.exists():
                if not _swap(path, "- " + reason[len("dream clean: changed to "):], old):
                    files.append_line(path, old)
            elif reason.startswith("dream links") and path.exists():
                want = _unlinked(old)
                cur = next((l for _, l in files.bullet_lines(path)
                            if l.raw != old and _unlinked(l.raw) == want), None)
                if cur:
                    files.replace_line(path, cur.raw, old)
                else:
                    files.append_line(path, old)
            else:
                files.append_line(path, old)
            files.replace_line(hist, raw, None)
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
