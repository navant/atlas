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

# Three colours only: black, white and blue. Light copy: white background, black lines and text.
# Dark copy: GitHub's dark page colour (#0D1117) as background, white lines and text. Blue marks Atlas. Brand marks keep their colours.
THEMES = {
    "light": {"text": "#000000", "muted": "#000000", "line": "#000000", "card": "#FFFFFF", "bg": "#FFFFFF",
              "panel_op": "0", "card_op": "0", "chip_op": "0", "code_bg": "#FFFFFF"},
    "dark": {"text": "#FFFFFF", "muted": "#FFFFFF", "line": "#FFFFFF", "card": "#0D1117", "bg": "#0D1117",
             "panel_op": "0", "card_op": "0", "chip_op": "0", "code_bg": "#0D1117"},
}

BLUE = "#2F6FEB"
# Accent names kept so the layouts read the same; each is drawn black (light) or white (dark).
ORANGE, GREEN, AMBER, VIOLET, TEAL, ROSE = ("#E07A4F", "#10B981", "#E5A50A", "#8B5CF6", "#14B8A6", "#F43F5E")
INDIGO = BLUE
_MONO = (ORANGE, GREEN, AMBER, VIOLET, TEAL, ROSE)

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
    "plug": '<path d="M9 2v6M15 2v6M6 8h12v3a6 6 0 0 1-12 0zM12 17v5"/>',
    "sparkle": '<path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z"/><path d="M19 16l.7 1.8 1.8.7-1.8.7L19 21l-.7-1.8-1.8-.7 1.8-.7z"/>',
    "tool": '<path d="M14.7 6.3a4 4 0 0 0-5.4 5.4L3 18l3 3 6.3-6.3a4 4 0 0 0 5.4-5.4l-2.6 2.6-2.4-.6-.6-2.4z"/>',
    "hdd": '<rect x="2" y="13" width="20" height="8" rx="2"/><path d="M5 13l2.5-8h9L19 13M6 17h.01M10 17h.01"/>',
    "cloud": '<path d="M7 18a5 5 0 1 1 .9-9.9A6 6 0 0 1 19 10a4 4 0 0 1 0 8z"/>',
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


# Brand marks from Simple Icons (CC0, https://simpleicons.org), 24 x 24, drawn filled.
BRANDS = {
    "claude": "m4.7144 15.9555 4.7174-2.6471.079-.2307-.079-.1275h-.2307l-.7893-.0486-2.6956-.0729-2.3375-.0971-2.2646-.1214-.5707-.1215-.5343-.7042.0546-.3522.4797-.3218.686.0608 1.5179.1032 2.2767.1578 1.6514.0972 2.4468.255h.3886l.0546-.1579-.1336-.0971-.1032-.0972L6.973 9.8356l-2.55-1.6879-1.3356-.9714-.7225-.4918-.3643-.4614-.1578-1.0078.6557-.7225.8803.0607.2246.0607.8925.686 1.9064 1.4754 2.4893 1.8336.3643.3035.1457-.1032.0182-.0728-.164-.2733-1.3539-2.4467-1.445-2.4893-.6435-1.032-.17-.6194c-.0607-.255-.1032-.4674-.1032-.7285L6.287.1335 6.6997 0l.9957.1336.419.3642.6192 1.4147 1.0018 2.2282 1.5543 3.0296.4553.8985.2429.8318.091.255h.1579v-.1457l.1275-1.706.2368-2.0947.2307-2.6957.0789-.7589.3764-.9107.7468-.4918.5828.2793.4797.686-.0668.4433-.2853 1.8517-.5586 2.9021-.3643 1.9429h.2125l.2429-.2429.9835-1.3053 1.6514-2.0643.7286-.8196.85-.9046.5464-.4311h1.0321l.759 1.1293-.34 1.1657-1.0625 1.3478-.8804 1.1414-1.2628 1.7-.7893 1.36.0729.1093.1882-.0183 2.8535-.607 1.5421-.2794 1.8396-.3157.8318.3886.091.3946-.3278.8075-1.967.4857-2.3072.4614-3.4364.8136-.0425.0304.0486.0607 1.5482.1457.6618.0364h1.621l3.0175.2247.7892.522.4736.6376-.079.4857-1.2142.6193-1.6393-.3886-3.825-.9107-1.3113-.3279h-.1822v.1093l1.0929 1.0686 2.0035 1.8092 2.5075 2.3314.1275.5768-.3218.4554-.34-.0486-2.2039-1.6575-.85-.7468-1.9246-1.621h-.1275v.17l.4432.6496 2.3436 3.5214.1214 1.0807-.17.3521-.6071.2125-.6679-.1214-1.3721-1.9246L14.38 17.959l-1.1414-1.9428-.1397.079-.674 7.2552-.3156.3703-.7286.2793-.6071-.4614-.3218-.7468.3218-1.4753.3886-1.9246.3157-1.53.2853-1.9004.17-.6314-.0121-.0425-.1397.0182-1.4328 1.9672-2.1796 2.9446-1.7243 1.8456-.4128.164-.7164-.3704.0667-.6618.4008-.5889 2.386-3.0357 1.4389-1.882.929-1.0868-.0062-.1579h-.0546l-6.3385 4.1164-1.1293.1457-.4857-.4554.0608-.7467.2307-.2429 1.9064-1.3114Z",
    "openai": "M22.2819 9.8211a5.9847 5.9847 0 0 0-.5157-4.9108 6.0462 6.0462 0 0 0-6.5098-2.9A6.0651 6.0651 0 0 0 4.9807 4.1818a5.9847 5.9847 0 0 0-3.9977 2.9 6.0462 6.0462 0 0 0 .7427 7.0966 5.98 5.98 0 0 0 .511 4.9107 6.051 6.051 0 0 0 6.5146 2.9001A5.9847 5.9847 0 0 0 13.2599 24a6.0557 6.0557 0 0 0 5.7718-4.2058 5.9894 5.9894 0 0 0 3.9977-2.9001 6.0557 6.0557 0 0 0-.7475-7.0729zm-9.022 12.6081a4.4755 4.4755 0 0 1-2.8764-1.0408l.1419-.0804 4.7783-2.7582a.7948.7948 0 0 0 .3927-.6813v-6.7369l2.02 1.1686a.071.071 0 0 1 .038.052v5.5826a4.504 4.504 0 0 1-4.4945 4.4944zm-9.6607-4.1254a4.4708 4.4708 0 0 1-.5346-3.0137l.142.0852 4.783 2.7582a.7712.7712 0 0 0 .7806 0l5.8428-3.3685v2.3324a.0804.0804 0 0 1-.0332.0615L9.74 19.9502a4.4992 4.4992 0 0 1-6.1408-1.6464zM2.3408 7.8956a4.485 4.485 0 0 1 2.3655-1.9728V11.6a.7664.7664 0 0 0 .3879.6765l5.8144 3.3543-2.0201 1.1685a.0757.0757 0 0 1-.071 0l-4.8303-2.7865A4.504 4.504 0 0 1 2.3408 7.872zm16.5963 3.8558L13.1038 8.364 15.1192 7.2a.0757.0757 0 0 1 .071 0l4.8303 2.7913a4.4944 4.4944 0 0 1-.6765 8.1042v-5.6772a.79.79 0 0 0-.407-.667zm2.0107-3.0231l-.142-.0852-4.7735-2.7818a.7759.7759 0 0 0-.7854 0L9.409 9.2297V6.8974a.0662.0662 0 0 1 .0284-.0615l4.8303-2.7866a4.4992 4.4992 0 0 1 6.6802 4.66zM8.3065 12.863l-2.02-1.1638a.0804.0804 0 0 1-.038-.0567V6.0742a4.4992 4.4992 0 0 1 7.3757-3.4537l-.142.0805L8.704 5.459a.7948.7948 0 0 0-.3927.6813zm1.0976-2.3654l2.602-1.4998 2.6069 1.4998v2.9994l-2.5974 1.4997-2.6067-1.4997Z",
    "googlegemini": "M11.04 19.32Q12 21.51 12 24q0-2.49.93-4.68.96-2.19 2.58-3.81t3.81-2.55Q21.51 12 24 12q-2.49 0-4.68-.93a12.3 12.3 0 0 1-3.81-2.58 12.3 12.3 0 0 1-2.58-3.81Q12 2.49 12 0q0 2.49-.96 4.68-.93 2.19-2.55 3.81a12.3 12.3 0 0 1-3.81 2.58Q2.49 12 0 12q2.49 0 4.68.96 2.19.93 3.81 2.55t2.55 3.81",
    "x": "M14.234 10.162 22.977 0h-2.072l-7.591 8.824L7.251 0H.258l9.168 13.343L.258 24H2.33l8.016-9.318L16.749 24h6.993zm-2.837 3.299-.929-1.329L3.076 1.56h3.182l5.965 8.532.929 1.329 7.754 11.09h-3.182z",
    "deepseek": "M23.748 4.651c-.254-.124-.364.113-.512.233-.051.04-.094.09-.137.137-.372.397-.806.657-1.373.626-.829-.046-1.537.214-2.163.848-.133-.782-.575-1.248-1.247-1.548-.352-.155-.708-.311-.955-.65-.172-.24-.219-.509-.305-.774-.055-.16-.11-.323-.293-.35-.2-.031-.278.136-.356.276-.313.572-.434 1.202-.422 1.84.027 1.436.633 2.58 1.838 3.393.137.094.172.187.129.323-.082.28-.18.553-.266.833-.055.179-.137.218-.328.14a5.5 5.5 0 0 1-1.737-1.179c-.857-.828-1.631-1.743-2.597-2.46a12 12 0 0 0-.689-.47c-.985-.957.13-1.743.387-1.836.27-.098.094-.433-.778-.428-.872.003-1.67.295-2.687.685a3 3 0 0 1-.465.136 9.6 9.6 0 0 0-2.883-.101c-1.885.21-3.39 1.1-4.497 2.622C.082 8.776-.231 10.854.152 13.02c.403 2.284 1.568 4.175 3.36 5.653 1.857 1.533 3.997 2.284 6.438 2.14 1.482-.085 3.132-.284 4.994-1.86.47.234.962.328 1.78.398.629.058 1.235-.031 1.705-.129.735-.155.684-.836.418-.961-2.155-1.004-1.682-.595-2.112-.926 1.095-1.295 2.768-3.598 3.284-6.733.05-.346.115-.834.108-1.114-.004-.171.035-.238.23-.257a4.2 4.2 0 0 0 1.545-.475c1.397-.763 1.96-2.016 2.093-3.517.02-.23-.004-.467-.247-.588M11.58 18.168c-2.088-1.642-3.101-2.183-3.52-2.16-.39.024-.32.472-.234.763.09.288.207.487.371.74.114.167.192.416-.113.603-.673.416-1.842-.14-1.897-.168-1.361-.801-2.5-1.86-3.301-3.306-.775-1.393-1.225-2.888-1.299-4.482-.02-.385.094-.522.477-.592a4.7 4.7 0 0 1 1.53-.038c2.131.311 3.946 1.264 5.467 2.774.868.86 1.525 1.887 2.202 2.89.72 1.066 1.494 2.082 2.48 2.915.348.291.626.513.892.677-.802.09-2.14.109-3.055-.615zm1.001-6.44a.306.306 0 0 1 .415-.287.3.3 0 0 1 .113.074.3.3 0 0 1 .086.214c0 .17-.136.307-.308.307a.303.303 0 0 1-.306-.307m3.11 1.596c-.2.081-.4.151-.591.16a1.25 1.25 0 0 1-.798-.254c-.274-.23-.47-.358-.551-.758a1.7 1.7 0 0 1 .015-.588c.07-.327-.007-.537-.238-.727-.188-.156-.426-.199-.689-.199a.6.6 0 0 1-.254-.078.253.253 0 0 1-.114-.358 1 1 0 0 1 .192-.21c.356-.202.767-.136 1.146.016.352.144.618.408 1.001.782.392.451.462.576.685.915.176.264.336.536.446.848.066.194-.02.353-.25.45",
    "cursor": "M11.503.131 1.891 5.678a.84.84 0 0 0-.42.726v11.188c0 .3.162.575.42.724l9.609 5.55a1 1 0 0 0 .998 0l9.61-5.55a.84.84 0 0 0 .42-.724V6.404a.84.84 0 0 0-.42-.726L12.497.131a1.01 1.01 0 0 0-.996 0M2.657 6.338h18.55c.263 0 .43.287.297.515L12.23 22.918c-.062.107-.229.064-.229-.06V12.335a.59.59 0 0 0-.295-.51l-9.11-5.257c-.109-.063-.064-.23.061-.23",
    "modelcontextprotocol": "M13.85 0a4.16 4.16 0 0 0-2.95 1.217L1.456 10.66a.835.835 0 0 0 0 1.18.835.835 0 0 0 1.18 0l9.442-9.442a2.49 2.49 0 0 1 3.541 0 2.49 2.49 0 0 1 0 3.541L8.59 12.97l-.1.1a.835.835 0 0 0 0 1.18.835.835 0 0 0 1.18 0l.1-.098 7.03-7.034a2.49 2.49 0 0 1 3.542 0l.049.05a2.49 2.49 0 0 1 0 3.54l-8.54 8.54a1.96 1.96 0 0 0 0 2.755l1.753 1.753a.835.835 0 0 0 1.18 0 .835.835 0 0 0 0-1.18l-1.753-1.753a.266.266 0 0 1 0-.394l8.54-8.54a4.185 4.185 0 0 0 0-5.9l-.05-.05a4.16 4.16 0 0 0-2.95-1.218c-.2 0-.401.02-.6.048a4.17 4.17 0 0 0-1.17-3.552A4.16 4.16 0 0 0 13.85 0m0 3.333a.84.84 0 0 0-.59.245L6.275 10.56a4.186 4.186 0 0 0 0 5.902 4.186 4.186 0 0 0 5.902 0L19.16 9.48a.835.835 0 0 0 0-1.18.835.835 0 0 0-1.18 0l-6.985 6.984a2.49 2.49 0 0 1-3.54 0 2.49 2.49 0 0 1 0-3.54l6.983-6.985a.835.835 0 0 0 0-1.18.84.84 0 0 0-.59-.245",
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
                 f'fill-opacity="{self.t["panel_op"]}" stroke="{color}" stroke-width="{2.5 if color == BLUE else 1.5}"/>')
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

    def brand(self, name, x, y, color, size=22):
        k = size / 24
        self.add(f'<path transform="translate({x} {y}) scale({k})" fill="{color}" d="{BRANDS[name]}"/>')

    def tile(self, x, y, w, h, accent, name, line, mark, color):
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{self.t["card"]}" '
                 f'stroke="{accent}" stroke-opacity="0.75" stroke-width="1.5"/>')
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{accent}" fill-opacity="{self.t["card_op"]}"/>')
        if mark in BRANDS:
            self.brand(mark, x + 13, y + h / 2 - 11, color)
        else:
            self.icon(mark, x + 12, y + h / 2 - 12, color)
        self.text(x + 45, y + h / 2 - 3, name, 14.5, 700)
        self.text(x + 45, y + h / 2 + 15, line, 12, 400, self.t["muted"])

    def vtile(self, x, y, w, h, accent, name, line, mark, color):
        """A tile with the mark on top and the text centred under it."""
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{self.t["card"]}" '
                 f'stroke="{accent}" stroke-opacity="0.75" stroke-width="1.5"/>')
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{accent}" fill-opacity="{self.t["card_op"]}"/>')
        cx = x + w / 2
        if mark in BRANDS:
            self.brand(mark, cx - 11, y + 12, color)
        else:
            self.icon(mark, cx - 12, y + 11, color)
        self.text(cx, y + 54, name, 14.5, 700, anchor="middle")
        self.text(cx, y + 73, line, 12, 400, self.t["muted"], "middle")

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
        body = "".join(self.parts)
        for c in _MONO:
            body = body.replace(f'"{c}"', f'"{self.t["text"]}"')
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
                f'viewBox="0 0 {self.w} {self.h}" role="img" aria-label="{escape(self.title)}">'
                f'<title>{escape(self.title)}</title>'
                f'<rect width="{self.w}" height="{self.h}" fill="{self.t["bg"]}"/>' + body + "</svg>\n")


def ai_tiles(t: dict) -> list:
    mono = t["text"]
    return [
        ("Claude", "Code · Desktop", "claude", "#D97757"),
        ("OpenAI", "Codex", "openai", mono),
        ("Gemini", "Gemini CLI", "googlegemini", "#8E75B2"),
        ("Grok", "Grok Bot", "x", mono),
        ("DeepSeek", "via MCP clients", "deepseek", "#4D6BFE"),
        ("OpenBot", "your own bots", "bot", ORANGE),
        ("Cursor", "and other IDEs", "cursor", mono),
        ("Any MCP", "stdio server", "modelcontextprotocol", mono),
    ]


def architecture(t: dict) -> Svg:
    s = Svg(1200, 600, t, "How Atlas works: your AI tools, Atlas on your machine, your memory folder")
    # tools
    s.panel(20, 20, 330, 400, ORANGE, "Your AI tools", "bot")
    tiles = ai_tiles(t)
    for i, (name, line, mark, color) in enumerate(tiles):
        s.tile(40 + (i % 2) * 150, 70 + (i // 2) * 82, 140, 72, ORANGE, name, line, mark, color)
    # engine
    s.panel(435, 20, 330, 400, INDIGO, "Atlas, on your machine", "chip")
    s.card(455, 80, 290, 88, BLUE, "Skill", ["when to save, what to search"], "book")
    s.card(455, 200, 290, 110, BLUE, "MCP server + atlas CLI", ["21 tools, one code path", "plain Markdown in, JSON out"], "terminal")
    s.chip(455, 334, 140, BLUE, "secret check", "lock")
    s.chip(605, 334, 140, BLUE, "team guard", "shield")
    s.chip(455, 372, 290, BLUE, "every old version kept", "history")
    # memory
    s.panel(850, 20, 330, 400, GREEN, "Your memory folder", "folder")
    s.card(870, 80, 290, 88, GREEN, "self/  ·  you", ["me.md · AGENTS.md", "memory.md · AI-Toolkit/"], "user")
    s.card(870, 190, 290, 88, GREEN, "workspaces/  ·  yours", ["one per client, project or bot"], "brief")
    s.card(870, 300, 290, 98, GREEN, "teams  ·  shared", ["a folder on a shared drive", "OneDrive · Dropbox · iCloud"], "users")
    # bottom row
    s.card(455, 490, 290, 90, AMBER, "atlas.db", ["local search index, never synced"], "db")
    s.card(870, 490, 290, 90, VIOLET, "Obsidian (optional)", ["graph · backlinks · editor"], "graph", dashed=True)
    # arrows
    s.arrow("M352 255 L453 255", ORANGE, 3.5, label="MCP", lx=402, ly=233)
    s.arrow("M600 168 L600 198", ORANGE, 2)
    s.arrow("M745 255 C 800 255, 800 234, 868 234", GREEN, 3.5, label="read / write", lx=807, ly=212)
    s.arrow("M600 420 L600 488", AMBER, 2, label="search", lx=655, ly=454)
    s.arrow("M900 420 C 900 470, 800 535, 747 535", t["line"], 2, dashed=True, label="rebuilt from the files", lx=830, ly=462)
    s.arrow("M1015 490 L1015 422", VIOLET, 2, dashed=True, label="opens the same files", lx=1100, ly=455)
    return s


def visibility(t: dict) -> Svg:
    s = Svg(1200, 540, t, "Who sees what: each workspace sees only itself and what it reads from Self")
    s.card(390, 20, 420, 110, ORANGE, "Self", ["you, across everything", "me.md · AGENTS.md · memory.md · AI-Toolkit/"], "user")
    s.card(40, 280, 330, 110, INDIGO, "Workspace: acme", ["a client, private to you", "AGENTS.md · memory.md · notes"], "brief")
    s.card(435, 280, 330, 110, INDIGO, "Bot workspace: bot-alpha", ["one bot's own memory", "its ledger: what it already read"], "bot")
    s.card(830, 280, 330, 110, GREEN, "Team workspace: acme-team", ["a shared folder", "on every member's machine"], "users")
    s.arrow("M205 276 C 205 200, 470 200, 470 133", ORANGE, 2.5, label="sees your me.md", lx=310, ly=192)
    s.arrow("M600 276 L600 133", ORANGE, 2.5, label="sees your me.md", lx=600, ly=205)
    s.arrow("M995 276 C 995 200, 730 200, 730 133", TEAL, 2.5, dashed=True, label="sees AGENTS.md + AI-Toolkit/ only", lx=895, ly=192)
    s.arrow("M205 392 C 205 475, 995 475, 995 396", GREEN, 3.5)
    s.pill(600, 456, "you say “tell the team”  →  guard checks the line  →  acme-team")
    s.text(600, 505, "Workspaces never see each other or Self's memory.md.", 14.5, 600, t["text"], "middle")
    s.text(600, 527, "The guard keeps pay, health, HR, legal and money lines out of the team.", 14, 400, t["muted"], "middle")
    return s


def layers(t: dict) -> Svg:
    s = Svg(1200, 950, t, "Layers: your AI tools, what they use, Atlas (skill, CLI and MCP tools, three memories), and your storage")
    # 1. AI tools
    s.panel(20, 20, 1160, 160, ORANGE, "1 · Your AI tools", "bot")
    s.text(1160, 55, "any tool that speaks MCP", 14, 400, t["muted"], "end")
    for i, (name, line, mark, color) in enumerate(ai_tiles(t)):
        s.vtile(36 + i * 141, 66, 132, 92, ORANGE, name, line, mark, color)
    s.arrow("M600 182 L600 208", t["line"], 2.5)
    # 2. what they use
    s.panel(20, 210, 1160, 140, TEAL, "2 · What they use", "plug")
    s.text(1160, 245, "your tools' own connectors and skills", 14, 400, t["muted"], "end")
    s.card(40, 262, 360, 72, TEAL, "Connectors", ["mail · chat · meetings · files", "the live source for events"], "plug")
    s.card(420, 262, 360, 72, TEAL, "Skills", ["how to do a task well", "a brief, a report, a review"], "sparkle")
    s.card(800, 262, 360, 72, TEAL, "Other MCP tools", ["search, code, data, apps", "anything the tool can call"], "tool")
    s.arrow("M600 352 L600 378", t["line"], 2.5)
    # 3. Atlas: skill, then CLI and MCP tools, then the three memories
    s.panel(20, 380, 1160, 390, INDIGO, "3 · Atlas: the context layer", "chip")
    s.text(1160, 415, "plain Markdown · linked · every version kept · secrets blocked", 14, 400, t["muted"], "end")
    s.card(40, 432, 1120, 64, BLUE, "Atlas skill",
           ["knows when to remember, search, save and port · the same guide reaches every MCP tool"], "book")
    s.arrow("M600 498 L600 512", BLUE, 2)
    s.card(40, 514, 1120, 64, BLUE, "atlas CLI and MCP server",
           ["one program, 21 tools: your AI calls them, or you type them in a terminal"], "terminal")
    tools = [("fetch", "book"), ("search", "search"), ("add", "pen"), ("update", "pen"), ("create", "folder"),
             ("ai toolkit", "tool"), ("port", "play"), ("dream", "moon"), ("undo", "history"), ("scan", "lock")]
    for i, (label, icon) in enumerate(tools):
        s.chip(44 + i * 112, 590, 104, BLUE, label, icon)
    s.arrow("M600 622 L600 640", BLUE, 2)
    s.card(40, 644, 360, 104, BLUE, "You", ["Self: your profile, preferences", "and the rules every AI follows"], "user")
    s.card(420, 644, 360, 104, BLUE, "Your work and interests", ["one workspace per client,", "project, interest or bot"], "brief")
    s.card(800, 644, 360, 104, BLUE, "Your team", ["team workspaces: shared decisions,", "written only when you say so"], "users")
    # 4. storage
    s.panel(20, 790, 1160, 140, GREEN, "4 · Where it is stored", "hdd")
    s.card(40, 842, 740, 72, GREEN, "Your storage",
           ["a folder on your disk or a synced drive (iCloud, OneDrive, Dropbox)",
            "plus a local search index (atlas.db) on each machine"], "hdd")
    s.card(800, 842, 360, 72, GREEN, "Team storage", ["a separate shared folder", "OneDrive, Google Drive, Dropbox"], "cloud")
    s.arrow("M320 750 L320 840", ORANGE, 2.5)
    s.arrow("M600 750 L600 840", ORANGE, 2.5)
    s.arrow("M980 750 L980 840", GREEN, 2.5)
    return s


def levels(t: dict) -> Svg:
    s = Svg(1200, 445, t, "Three levels of memory: Self, Workspace, Team workspace")
    cols = [
        (ORANGE, "user", "Self", "you, across everything",
         ["Who you are, how you work, and the", "rules every AI follows."],
         "- [preference] Short answers. [[me]]",
         ["Every workspace sees your me.md.", "Teams see only AGENTS.md and AI-Toolkit/."],
         "self/"),
        (INDIGO, "brief", "Workspace", "one client, project or bot",
         ["Decisions and facts for one area,", "private to you or to one bot."],
         "- [decision] Chose option B. [[Acme]]",
         ["Only itself, plus your me.md.", "Never another workspace."],
         "workspaces/acme/"),
        (GREEN, "users", "Team workspace", "shared with your team",
         ["What the whole team should know.", "Written only when you say so."],
         "- [status] Kickoff moved. [[Acme]]",
         ["Every member, on their machine.", "Never anything personal."],
         "a shared folder (OneDrive, Dropbox)"),
    ]
    w, gap = 370, 25
    for i, (c, ic, title, sub, what, example, who, where) in enumerate(cols):
        x = 20 + i * (w + gap)
        s.add(f'<rect x="{x}" y="20" width="{w}" height="405" rx="16" fill="{t["card"]}" stroke="{c}" stroke-width="2"/>')
        s.add(f'<rect x="{x}" y="20" width="{w}" height="405" rx="16" fill="{c}" fill-opacity="{t["card_op"]}"/>')
        s.add(f'<circle cx="{x + 44}" cy="66" r="24" fill="{c}" fill-opacity="{t["chip_op"]}"/>')
        s.icon(ic, x + 32, 54, c)
        s.text(x + 80, 62, title, 20, 700)
        s.text(x + 80, 84, sub, 14, 400, t["muted"])
        s.add(f'<path d="M{x + 20} 112 H{x + w - 20}" stroke="{c}" stroke-opacity="0.35"/>')
        rows = [("WHAT IT HOLDS", 142), ("EXAMPLE LINE", 222), ("WHO SEES IT", 300), ("LIVES IN", 380)]
        for label, y in rows:
            s.text(x + 22, y, label, 11.5, 700, c)
        for k, ln in enumerate(what):
            s.text(x + 22, 165 + k * 20, ln, 14.5)
        s.add(f'<rect x="{x + 18}" y="234" width="{w - 36}" height="34" rx="8" fill="{t["code_bg"]}"/>')
        s.text(x + 30, 256, example, 13, 600, c, mono=True)
        for k, ln in enumerate(who):
            s.text(x + 22, 323 + k * 20, ln, 14.5)
        s.text(x + 22, 405, where, 14, 600, t["muted"], mono=True)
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


DIAGRAMS = {"layers": layers, "architecture": architecture, "levels": levels, "visibility": visibility, "day": day}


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
