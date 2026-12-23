"""Draw the README diagrams as SVG, one light and one dark copy of each.

    python3 scripts/build_diagrams.py

Writes docs/images/<name>-light.svg and docs/images/<name>-dark.svg. The README shows them with
<picture>, so GitHub picks the copy that matches the reader's theme. Standard library only.
Edit the text or layout here, then run the script again and commit the SVGs.
"""
from __future__ import annotations

from pathlib import Path
from xml.sax.saxutils import escape

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "docs" / "images"

FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"

THEMES = {
    "light": {"text": "#1F2328", "muted": "#59636E", "line": "#8C959F", "card": "#FFFFFF",
              "panel_op": "0.07", "card_op": "0.10", "chip_op": "0.14", "code_bg": "#EFF2F5"},
    "dark": {"text": "#E6EDF3", "muted": "#9198A1", "line": "#6E7681", "card": "#161B22",
             "panel_op": "0.10", "card_op": "0.16", "chip_op": "0.22", "code_bg": "#262C36"},
}

ORANGE, INDIGO, GREEN, AMBER, VIOLET, TEAL, ROSE = (
    "#E07A4F", "#6366F1", "#10B981", "#E5A50A", "#8B5CF6", "#14B8A6", "#F43F5E")

# Icons drawn on a 24 x 24 grid, stroked in the accent colour.
ICONS = {
    "bot": '<rect x="4" y="8" width="16" height="12" rx="3"/><path d="M12 8V4"/><circle cx="12" cy="3" r="1"/>'
           '<circle cx="9" cy="14" r="1.3"/><circle cx="15" cy="14" r="1.3"/><path d="M2 13v3M22 13v3"/>',
    "chip": '<rect x="6" y="6" width="12" height="12" rx="2"/><rect x="9.5" y="9.5" width="5" height="5" rx="1"/>'
            '<path d="M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4"/>',
    "folder": '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    "db": '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 1.7 3.6 3 8 3s8-1.3 8-3V5"/>'
          '<path d="M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
    "graph": '<circle cx="6" cy="6" r="2.5"/><circle cx="18" cy="8" r="2.5"/><circle cx="10" cy="18" r="2.5"/>'
             '<path d="M8.3 7l7.4.6M7 8.3l2.2 7.4M16.6 10l-5 6"/>',
    "book": '<path d="M4 4.5A1.5 1.5 0 0 1 5.5 3H20v15H5.5A1.5 1.5 0 0 0 4 19.5z"/><path d="M4 19.5A1.5 1.5 0 0 0 5.5 21H20v-3"/>'
            '<path d="M9 7h7M9 11h5"/>',
    "monitor": '<rect x="2" y="3" width="20" height="14" rx="2"/><path d="M8 21h8M12 17v4"/>',
    "code": '<path d="M16 18l6-6-6-6M8 6l-6 6 6 6"/>',
    "terminal": '<rect x="2" y="4" width="20" height="16" rx="2"/><path d="M6 9l3 3-3 3M12 15h6"/>',
    "user": '<circle cx="12" cy="8" r="4"/><path d="M4 21v-1a6 6 0 0 1 6-6h4a6 6 0 0 1 6 6v1"/>',
    "users": '<circle cx="9" cy="8" r="3.5"/><path d="M2 21v-1a5 5 0 0 1 5-5h4a5 5 0 0 1 5 5v1"/>'
             '<path d="M16 4.3a3.5 3.5 0 0 1 0 7.4M19 15a5 5 0 0 1 3 4.6V21"/>',
    "brief": '<rect x="3" y="7" width="18" height="13" rx="2"/><path d="M9 7V5a2 2 0 0 1 2-2h2a2 2 0 0 1 2 2v2M3 13h18"/>',
    "shield": '<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/><path d="M9 12l2 2 4-4"/>',
    "search": '<circle cx="11" cy="11" r="7"/><path d="M21 21l-5-5"/>',
    "pen": '<path d="M4 20h4L19 9a2.8 2.8 0 0 0-4-4L4 16z"/><path d="M13.5 6.5l4 4"/>',
    "moon": '<path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"/>',
    "play": '<circle cx="12" cy="12" r="9"/><path d="M10 8.5l5 3.5-5 3.5z"/>',
    "history": '<path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5M12 7v5l3 2"/>',
    "lock": '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
}


class Svg:
    def __init__(self, w: int, h: int, theme: dict, title: str):
        self.w, self.h, self.t = w, h, theme
        self.parts: list[str] = []
        self.title = title
        self.n = 0

    def add(self, s: str) -> None:
        self.parts.append(s)

    def text(self, x, y, s, size=15, weight=400, color=None, anchor="start", mono=False):
        self.add(f'<text x="{x}" y="{y}" font-family="{MONO if mono else FONT}" font-size="{size}" '
                 f'font-weight="{weight}" fill="{color or self.t["text"]}" text-anchor="{anchor}">{escape(s)}</text>')

    def icon(self, name, x, y, color, size=24):
        k = size / 24
        self.add(f'<g transform="translate({x} {y}) scale({k})" fill="none" stroke="{color}" stroke-width="2" '
                 f'stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</g>')

    def panel(self, x, y, w, h, color, title, icon):
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="18" fill="{color}" '
                 f'fill-opacity="{self.t["panel_op"]}" stroke="{color}" stroke-opacity="0.55" stroke-width="1.5"/>')
        self.icon(icon, x + 20, y + 18, color, 22)
        self.text(x + 50, y + 35, title, 16, 700, color)

    def card(self, x, y, w, h, color, title, lines=(), icon=None, dashed=False, mono_lines=False):
        dash = ' stroke-dasharray="6 5"' if dashed else ""
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{self.t["card"]}" '
                 f'stroke="{color}" stroke-width="2"{dash}/>')
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{color}" fill-opacity="{self.t["card_op"]}"/>')
        tx = x + 18
        if icon:
            self.add(f'<circle cx="{x + 34}" cy="{y + h / 2}" r="19" fill="{color}" fill-opacity="{self.t["chip_op"]}"/>')
            self.icon(icon, x + 22, y + h / 2 - 12, color)
            tx = x + 66
        top = y + h / 2 - (len(lines) * 19) / 2 + 5
        self.text(tx, top, title, 16, 700)
        for i, ln in enumerate(lines):
            self.text(tx, top + 21 + i * 19, ln, 13.5 if mono_lines else 14, 400, self.t["muted"], mono=mono_lines)

    def chip(self, x, y, w, color, label, icon):
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="30" rx="15" fill="{color}" fill-opacity="{self.t["chip_op"]}" '
                 f'stroke="{color}" stroke-opacity="0.6"/>')
        self.icon(icon, x + 10, y + 7, color, 16)
        self.text(x + 32, y + 20, label, 13, 600)

    def arrow(self, d, color=None, width=2, dashed=False, label=None, lx=0, ly=0, both=False):
        color = color or self.t["line"]
        self.n += 1
        mid = f"arrow{self.n}"
        self.add(f'<defs><marker id="{mid}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" '
                 f'orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="{color}"/></marker></defs>')
        dash = ' stroke-dasharray="6 6"' if dashed else ""
        start = f' marker-start="url(#{mid})"' if both else ""
        self.add(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width}"{dash}{start} '
                 f'marker-end="url(#{mid})"/>')
        if label:
            self.pill(lx, ly, label)

    def pill(self, cx, cy, label, size=13):
        w = len(label) * size * 0.56 + 20
        self.add(f'<rect x="{cx - w / 2}" y="{cy - 13}" width="{w}" height="26" rx="13" fill="{self.t["card"]}" '
                 f'stroke="{self.t["line"]}" stroke-opacity="0.6"/>')
        self.text(cx, cy + 4.5, label, size, 600, self.t["muted"], "middle")

    def render(self) -> str:
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
                f'viewBox="0 0 {self.w} {self.h}" role="img" aria-label="{escape(self.title)}">'
                f'<title>{escape(self.title)}</title>' + "".join(self.parts) + "</svg>\n")


def architecture(t: dict) -> Svg:
    s = Svg(1200, 600, t, "How Atlas works: your AI tools, Atlas on your machine, your memory folder")
    # tools
    s.panel(20, 20, 330, 400, ORANGE, "Your AI tools", "bot")
    s.card(40, 74, 290, 98, ORANGE, "Desktop apps", ["Claude Desktop · Cowork", "Codex app · Grok Bot"], "monitor")
    s.card(40, 188, 290, 98, ORANGE, "Editors", ["Cursor · VS Code", "Windsurf · Copilot"], "code")
    s.card(40, 302, 290, 98, ORANGE, "CLIs and bots", ["Claude Code · Codex · Gemini", "your bots · any MCP tool"], "terminal")
    # engine
    s.panel(435, 20, 330, 400, INDIGO, "Atlas, on your machine", "chip")
    s.card(455, 80, 290, 88, INDIGO, "Skill", ["when to save, what to search"], "book")
    s.card(455, 200, 290, 110, INDIGO, "MCP server + atlas CLI", ["15 tools, one code path", "plain Markdown in, JSON out"], "terminal")
    s.chip(455, 334, 140, ROSE, "secret check", "lock")
    s.chip(605, 334, 140, TEAL, "team guard", "shield")
    s.chip(455, 372, 290, AMBER, "every old version kept", "history")
    # memory
    s.panel(850, 20, 330, 400, GREEN, "Your memory folder", "folder")
    s.card(870, 80, 290, 88, GREEN, "self/", ["me.md · AGENTS.md", "memory.md · Skills/"], "user")
    s.card(870, 190, 290, 88, GREEN, "workspaces/", ["one per client, project or bot"], "brief")
    s.card(870, 300, 290, 98, GREEN, "team workspaces", ["on a shared drive", "OneDrive · Dropbox · iCloud"], "users")
    # bottom row
    s.card(455, 490, 290, 90, AMBER, "atlas.db", ["local search index, never synced"], "db")
    s.card(870, 490, 290, 90, VIOLET, "Obsidian (optional)", ["graph · backlinks · editor"], "graph", dashed=True)
    # arrows
    for y in (123, 237, 351):
        s.arrow(f"M330 {y} C 395 {y}, 395 255, 453 255", ORANGE, 2)
    s.arrow("M600 168 L600 198", INDIGO, 2)
    s.arrow("M745 255 C 800 255, 800 234, 868 234", GREEN, 3.5, label="read / write", lx=807, ly=212)
    s.arrow("M600 420 L600 488", AMBER, 2, label="search", lx=655, ly=454)
    s.arrow("M900 420 C 900 470, 800 535, 747 535", t["line"], 2, dashed=True, label="rebuilt from the files", lx=830, ly=462)
    s.arrow("M1015 490 L1015 422", VIOLET, 2, dashed=True, label="opens the same files", lx=1100, ly=455)
    return s


def visibility(t: dict) -> Svg:
    s = Svg(1200, 520, t, "Who sees what: visibility only goes down from Self")
    s.card(420, 20, 360, 110, ORANGE, "Self", ["you, across everything", "me.md · AGENTS.md · memory.md · Skills/"], "user")
    s.card(40, 280, 330, 110, INDIGO, "Workspace: acme", ["personal, private to you", "AGENTS.md · memory.md · notes"], "brief")
    s.card(435, 280, 330, 110, INDIGO, "Workspace: bot-alpha", ["one bot's own memory", "its ledger: what it already read"], "bot")
    s.card(830, 280, 330, 110, GREEN, "Team: acme-team", ["shared folder", "on every member's machine"], "users")
    s.arrow("M470 130 C 470 200, 205 200, 205 276", ORANGE, 2.5, label="me.md only", lx=320, ly=190)
    s.arrow("M600 130 L600 276", ORANGE, 2.5, label="me.md only", lx=600, ly=205)
    s.arrow("M730 130 C 730 200, 995 200, 995 276", TEAL, 2.5, dashed=True, label="AGENTS.md + Skills/ only", lx=890, ly=190)
    s.arrow("M205 392 C 205 470, 995 470, 995 394", GREEN, 3.5, both=True)
    s.pill(600, 452, "paired: “tell the team”  ·  team guard blocks pay, HR, legal, money")
    s.text(600, 505, "Workspaces never see each other. A team workspace never sees anything personal.", 14, 400, t["muted"], "middle")
    return s


def day(t: dict) -> Svg:
    s = Svg(1200, 300, t, "A day with Atlas: fetch, search, add, dream")
    steps = [
        (ORANGE, "play", "Start a session", "atlas fetch", ["loads your rules, profile", "and key memory"]),
        (INDIGO, "search", "Ask", 'atlas search "pricing"', ["file, line, source and", "date, in milliseconds"]),
        (GREEN, "pen", "Decide", "atlas add memory.md", ["secret check, team guard,", "saved with [[link]] + source"]),
        (VIOLET, "moon", "Overnight", "atlas admin dream", ["dedupe, link and tidy.", "Every run can be undone."]),
    ]
    w, gap, x0 = 254, 48, 22
    for i, (c, ic, title, cmd, lines) in enumerate(steps):
        x = x0 + i * (w + gap)
        s.add(f'<rect x="{x}" y="20" width="{w}" height="250" rx="16" fill="{t["card"]}" stroke="{c}" stroke-width="2"/>')
        s.add(f'<rect x="{x}" y="20" width="{w}" height="250" rx="16" fill="{c}" fill-opacity="{t["card_op"]}"/>')
        s.add(f'<circle cx="{x + 40}" cy="64" r="24" fill="{c}" fill-opacity="{t["chip_op"]}"/>')
        s.icon(ic, x + 28, 52, c)
        s.text(x + w - 22, 72, str(i + 1), 30, 800, c, "end")
        s.text(x + 22, 124, title, 19, 700)
        s.add(f'<rect x="{x + 18}" y="142" width="{w - 36}" height="34" rx="8" fill="{t["code_bg"]}"/>')
        s.text(x + 30, 164, cmd, 13.5, 600, c, mono=True)
        for j, ln in enumerate(lines):
            s.text(x + 22, 210 + j * 21, ln, 14.5, 400, t["muted"])
        if i < len(steps) - 1:
            ax = x + w + 6
            s.arrow(f"M{ax} 145 L{ax + gap - 12} 145", t["line"], 2.5)
    return s


DIAGRAMS = {"architecture": architecture, "visibility": visibility, "day": day}


def build(out: Path = OUT) -> list[Path]:
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for name, fn in DIAGRAMS.items():
        for theme, t in THEMES.items():
            p = out / f"{name}-{theme}.svg"
            p.write_text(fn(t).render(), encoding="utf-8", newline="\n")
            written.append(p)
    return written


if __name__ == "__main__":
    for p in build():
        print(p.relative_to(REPO).as_posix())
