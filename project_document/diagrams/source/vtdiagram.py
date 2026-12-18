"""Small SVG drawing kit for the Vulntrack documentation diagrams.

Text is measured with the app's own font (Be Vietnam Pro, shipped in backend/static) so every box
is sized to its label. The glyphs a diagram actually uses are embedded as subset WOFF2, so the SVG
looks the same on any machine; PNG copies are rendered by headless Chromium.
"""

from __future__ import annotations

import base64
import io
import math
import os
import unicodedata
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from xml.sax.saxutils import escape

from fontTools import subset
from fontTools.ttLib import TTFont

REPO = Path(__file__).resolve().parents[3]
FONT_DIR = REPO / "backend/static/vulntrack/fonts"
FAMILY = "Be Vietnam Pro"
SUBSETS = ("latin", "latin-ext", "vietnamese")
WEIGHTS = (400, 600)

# Light theme tokens, kept in step with backend/static/vulntrack/css/tokens.css.
INK = "#142033"
INK_2 = "#364357"
MUTED = "#5d6a7c"
FAINT = "#8a95a5"
LINE = "#d5dbe3"
LINE_STRONG = "#b6c0cd"
SURFACE = "#ffffff"
SURFACE_2 = "#f5f7fa"


@dataclass(frozen=True)
class Role:
    name: str
    color: str  # strokes and markers; never used for body text
    soft: str  # fills behind ink text


# One colour per actor, used the same way on every diagram. Identity never rests on colour alone:
# every coloured shape carries the role name.
ROLES = {
    "guest": Role("Khách", "#7a8596", "#f1f3f6"),
    "user": Role("Người dùng", "#364357", "#eceff3"),
    "developer": Role("Developer", "#17734a", "#e3f2ea"),
    "pentester": Role("Pentester", "#0e6e8c", "#e1f1f6"),
    "lead": Role("Lead", "#6b3fb8", "#efe9fb"),
    "admin": Role("Admin", "#2b45c4", "#e5e9fb"),
    "system": Role("Hệ thống", "#364357", "#f5f7fa"),
}


# ---------------------------------------------------------------------------
# Font metrics and embedding
# ---------------------------------------------------------------------------

class _Face:
    def __init__(self, path: Path):
        self.path = path
        font = TTFont(path)
        self.cmap = font.getBestCmap()
        self.upm = font["head"].unitsPerEm
        hmtx = font["hmtx"]
        self.advance = {glyph: hmtx[glyph][0] for glyph in set(self.cmap.values())}


@cache
def _faces(weight: int) -> tuple[_Face, ...]:
    return tuple(_Face(FONT_DIR / f"be-vietnam-pro-{name}-{weight}-normal.woff2") for name in SUBSETS)


def text_width(text: str, size: float, weight: int = 400) -> float:
    """Advance width in px (kerning ignored, so slightly generous). Fails on glyphs the font lacks."""
    total = 0.0
    for ch in text:
        for face in _faces(weight):
            glyph = face.cmap.get(ord(ch))
            if glyph is not None:
                total += face.advance[glyph] / face.upm
                break
        else:
            raise ValueError(f"Be Vietnam Pro has no glyph for {ch!r} (U+{ord(ch):04X}) in {text!r}")
    return total * size


def wrap(text: str, size: float, weight: int, max_width: float) -> list[str]:
    """Greedy word wrap; an explicit newline forces a break."""
    lines: list[str] = []
    for paragraph in nfc(text).split("\n"):
        line = ""
        for word in paragraph.split(" "):
            candidate = f"{line} {word}" if line else word
            if line and text_width(candidate, size, weight) > max_width:
                lines.append(line)
                line = word
            else:
                line = candidate
        lines.append(line)
    return lines


def nfc(text: str) -> str:
    # Precomposed Vietnamese letters exist in the font; decomposed marks would fall back to another font.
    return unicodedata.normalize("NFC", text)


def _font_css(used: dict[int, set[int]]) -> str:
    rules = []
    for weight, codepoints in used.items():
        remaining = set(codepoints)
        for face in _faces(weight):
            cps = sorted(c for c in remaining if c in face.cmap)
            if not cps:
                continue
            remaining.difference_update(cps)
            # Keep the font's own timestamp so rebuilding an unchanged diagram leaves the file byte-identical.
            font = TTFont(face.path, recalcTimestamp=False)
            options = subset.Options()
            options.flavor = "woff2"
            options.name_IDs = ["*"]  # keep the copyright and OFL licence records
            options.layout_features = ["kern", "liga", "ccmp", "locl", "mark", "mkmk"]
            subsetter = subset.Subsetter(options)
            subsetter.populate(unicodes=cps)
            subsetter.subset(font)
            font.flavor = "woff2"
            buffer = io.BytesIO()
            font.save(buffer)
            data = base64.b64encode(buffer.getvalue()).decode("ascii")
            ranges = ",".join(f"U+{c:04X}" for c in cps)
            rules.append(
                f'@font-face{{font-family:"{FAMILY}";font-style:normal;font-weight:{weight};'
                f'src:url(data:font/woff2;base64,{data}) format("woff2");unicode-range:{ranges}}}'
            )
    return "".join(rules)


# ---------------------------------------------------------------------------
# Geometry
# ---------------------------------------------------------------------------

Point = tuple[float, float]


@dataclass
class Node:
    """Axis-aligned bounds of a drawn shape, centre (x, y)."""

    x: float
    y: float
    w: float
    h: float
    shape: str = "box"

    @property
    def left(self) -> float:
        return self.x - self.w / 2

    @property
    def right(self) -> float:
        return self.x + self.w / 2

    @property
    def top(self) -> float:
        return self.y - self.h / 2

    @property
    def bottom(self) -> float:
        return self.y + self.h / 2

    def n(self, dx: float = 0) -> Point:
        return (self.x + dx, self.top)

    def s(self, dx: float = 0) -> Point:
        return (self.x + dx, self.bottom)

    def w_(self, dy: float = 0) -> Point:
        return (self.left, self.y + dy)

    def e(self, dy: float = 0) -> Point:
        return (self.right, self.y + dy)

    def toward(self, point: Point) -> Point:
        """Point on the outline in the direction of `point` (ellipses and boxes)."""
        dx, dy = point[0] - self.x, point[1] - self.y
        if dx == 0 and dy == 0:
            return (self.x, self.y)
        if self.shape == "ellipse":
            rx, ry = self.w / 2, self.h / 2
            k = 1 / math.sqrt((dx / rx) ** 2 + (dy / ry) ** 2)
        else:
            k = min(
                (self.w / 2) / abs(dx) if dx else math.inf,
                (self.h / 2) / abs(dy) if dy else math.inf,
            )
        return (self.x + dx * k, self.y + dy * k)


@dataclass
class Actor:
    x: float
    y: float  # shoulder line

    @property
    def head_top(self) -> Point:
        return (self.x, self.y - 34)

    @property
    def label_bottom(self) -> Point:
        return (self.x, self.y + 74)

    def hand(self, side: str) -> Point:
        return (self.x + (18 if side == "e" else -18), self.y)


def _shorten(a: Point, b: Point, by: float) -> Point:
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dy)
    if by == 0 or length == 0:
        return b
    if length <= by:
        raise ValueError(f"segment {a}->{b} is shorter than its arrow head")
    return (b[0] - dx / length * by, b[1] - dy / length * by)


def _rounded_path(points: list[Point], radius: float) -> str:
    d = [f"M{points[0][0]:.1f},{points[0][1]:.1f}"]
    for prev, cur, nxt in zip(points, points[1:], points[2:], strict=False):
        v1 = (prev[0] - cur[0], prev[1] - cur[1])
        v2 = (nxt[0] - cur[0], nxt[1] - cur[1])
        l1, l2 = math.hypot(*v1), math.hypot(*v2)
        r = min(radius, l1 / 2, l2 / 2)
        a = (cur[0] + v1[0] / l1 * r, cur[1] + v1[1] / l1 * r)
        b = (cur[0] + v2[0] / l2 * r, cur[1] + v2[1] / l2 * r)
        d.append(f"L{a[0]:.1f},{a[1]:.1f}Q{cur[0]:.1f},{cur[1]:.1f} {b[0]:.1f},{b[1]:.1f}")
    d.append(f"L{points[-1][0]:.1f},{points[-1][1]:.1f}")
    return "".join(d)


def _ellipse_metrics(w, text, sub, size, sub_size):
    lines = wrap(text, size, 400, w * 0.74)
    sub_lines = wrap(sub, sub_size, 400, w * 0.74) if sub else []
    lh, slh = size * 1.34, sub_size * 1.34
    block_h = len(lines) * lh + len(sub_lines) * slh
    block_w = max(text_width(s, size) for s in lines)
    if sub_lines:
        block_w = max(block_w, *(text_width(s, sub_size) for s in sub_lines))
    # Smallest ry for which the text block's corners stay inside the ellipse.
    ry = max(21.0, (block_h / 2 + 3) / math.sqrt(max(0.05, 1 - (block_w / 2 / (w / 2)) ** 2)))
    return lines, sub_lines, lh, slh, block_h, ry


def ellipse_height(w, text, sub=None, size=13, sub_size=11.5) -> float:
    return 2 * _ellipse_metrics(w, text, sub, size, sub_size)[-1]


# Arrow heads: (length the line is shortened by, marker markup with {c} = colour)
_HEADS = {
    "filled": (10, '<path d="M0,0L10,5L0,10z" fill="{c}"/>', "0 0 10 10", 0, 5),
    "hollow": (13, '<path d="M1,1L13,7L1,13z" fill="#fff" stroke="{c}" stroke-width="1.4"/>', "0 0 14 14", 1, 7),
    "open": (0, '<path d="M0,0L10,5L0,10" fill="none" stroke="{c}" stroke-width="1.4"/>', "0 0 11 10", 10, 5),
}


# ---------------------------------------------------------------------------
# Canvas
# ---------------------------------------------------------------------------

class Canvas:
    LAYERS = ("back", "zones", "edges", "nodes", "text")

    def __init__(self, width: int, height: int, title: str):
        self.width, self.height, self.title = width, height, title
        self.layers: dict[str, list[str]] = {name: [] for name in self.LAYERS}
        self.used: dict[int, set[int]] = {w: set() for w in WEIGHTS}
        self.markers: dict[str, str] = {}

    # -- text ---------------------------------------------------------------
    def text(self, x, y, s, *, size=13.5, weight=400, fill=INK, anchor="middle", halo=False, layer="text"):
        s = nfc(s)
        text_width(s, size, weight)  # validates glyph coverage
        self.used[weight].update(map(ord, s))
        # Presentation attributes lose to any stylesheet rule, so anchor and fill are always set here and
        # never in the <style> block. SVG's default anchor is "start".
        attrs = f'x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}"'
        if weight != 400:
            attrs += f' font-weight="{weight}"'
        if anchor != "start":
            attrs += f' text-anchor="{anchor}"'
        if halo:
            attrs += ' class="halo"'
        self.layers[layer].append(f"<text {attrs}>{escape(s)}</text>")

    def lines(self, x, cy, lines, *, size=13.5, weight=400, fill=INK, anchor="middle", halo=False, lh=None):
        lh = lh or size * 1.38
        top = cy - lh * len(lines) / 2
        for i, line in enumerate(lines):
            self.text(x, top + lh * (i + 0.5), line, size=size, weight=weight, fill=fill, anchor=anchor, halo=halo)
        return lh * len(lines)

    def label(self, x, y, s, *, size=12, max_width=240, anchor="middle", fill=INK_2, weight=400, valign="middle"):
        """Edge label with a white halo so it stays legible over lines."""
        lines = wrap(s, size, weight, max_width)
        lh = size * 1.38
        height = lh * len(lines)
        cy = {"middle": y, "top": y + height / 2, "bottom": y - height / 2}[valign]
        self.lines(x, cy, lines, size=size, weight=weight, fill=fill, anchor=anchor, halo=True)
        return height

    # -- shapes -------------------------------------------------------------
    def rect(self, x0, y0, w, h, *, fill=SURFACE, stroke=None, width=1.5, r=8, dash=None, layer="nodes",
             opacity=None):
        attrs = f'x="{x0:.1f}" y="{y0:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{r}" fill="{fill}"'
        if stroke:
            attrs += f' stroke="{stroke}" stroke-width="{width}"'
        if dash:
            attrs += f' stroke-dasharray="{dash}"'
        if opacity is not None:
            attrs += f' opacity="{opacity}"'
        self.layers[layer].append(f"<rect {attrs}/>")

    def line(self, a: Point, b: Point, *, color=LINE, width=1, dash=None, layer="back"):
        attrs = f'x1="{a[0]:.1f}" y1="{a[1]:.1f}" x2="{b[0]:.1f}" y2="{b[1]:.1f}"'
        attrs += f' stroke="{color}" stroke-width="{width}"'
        if dash:
            attrs += f' stroke-dasharray="{dash}"'
        self.layers[layer].append(f"<line {attrs}/>")

    def box(self, x, y, w, text, *, stroke=INK_2, fill=SURFACE, size=13.5, weight=400, sub=None, sub_size=12,
            dash=None, r=8, pad_x=14, pad_y=11, min_h=0, stroke_width=1.5) -> Node:
        lines = wrap(text, size, weight, w - 2 * pad_x)
        sub_lines = wrap(sub, sub_size, 400, w - 2 * pad_x) if sub else []
        lh, slh = size * 1.38, sub_size * 1.38
        gap = 3 if sub_lines else 0
        content = len(lines) * lh + gap + len(sub_lines) * slh
        h = max(min_h, content + 2 * pad_y)
        self.rect(x - w / 2, y - h / 2, w, h, fill=fill, stroke=stroke, width=stroke_width, r=r, dash=dash)
        top = y - content / 2
        self.lines(x, top + len(lines) * lh / 2, lines, size=size, weight=weight)
        if sub_lines:
            self.lines(x, top + len(lines) * lh + gap + len(sub_lines) * slh / 2, sub_lines, size=sub_size,
                       fill=MUTED)
        return Node(x, y, w, h)

    def diamond(self, x, y, w, text, *, stroke=INK_2, fill=SURFACE, size=13, weight=600, min_h=78) -> Node:
        lines = wrap(text, size, weight, w * 0.56)
        block = len(lines) * size * 1.32
        h = max(min_h, block * 2 + 14)
        pts = f"{x:.1f},{y - h / 2:.1f} {x + w / 2:.1f},{y:.1f} {x:.1f},{y + h / 2:.1f} {x - w / 2:.1f},{y:.1f}"
        self.layers["nodes"].append(
            f'<polygon points="{pts}" fill="{fill}" stroke="{stroke}" stroke-width="1.5" stroke-linejoin="round"/>'
        )
        self.lines(x, y, lines, size=size, weight=weight, lh=size * 1.32)
        return Node(x, y, w, h, shape="diamond")

    def ellipse(self, x, y, w, text, *, stroke=INK_2, fill=SURFACE, size=13, sub=None, sub_size=11.5) -> Node:
        """Use case: the ellipse grows in height until the wrapped label fits inside it."""
        lines, sub_lines, lh, slh, block_h, ry = _ellipse_metrics(w, text, sub, size, sub_size)
        rx = w / 2
        self.layers["nodes"].append(
            f'<ellipse cx="{x:.1f}" cy="{y:.1f}" rx="{rx:.1f}" ry="{ry:.1f}" fill="{fill}" '
            f'stroke="{stroke}" stroke-width="1.4"/>'
        )
        top = y - block_h / 2
        self.lines(x, top + len(lines) * lh / 2, lines, size=size, lh=lh)
        if sub_lines:
            self.lines(x, top + len(lines) * lh + len(sub_lines) * slh / 2, sub_lines, size=sub_size, fill=MUTED,
                       lh=slh)
        return Node(x, y, w, 2 * ry, shape="ellipse")

    def circle(self, x, y, r, *, fill=INK, stroke=None, width=2):
        attrs = f'cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{fill}"'
        if stroke:
            attrs += f' stroke="{stroke}" stroke-width="{width}"'
        self.layers["nodes"].append(f"<circle {attrs}/>")
        return Node(x, y, 2 * r, 2 * r, shape="ellipse")

    def start(self, x, y) -> Node:
        return self.circle(x, y, 9)

    def end(self, x, y) -> Node:
        self.circle(x, y, 12, fill=SURFACE, stroke=INK, width=2)
        self.circle(x, y, 7)
        return Node(x, y, 24, 24, shape="ellipse")

    def note(self, x, y, w, text, *, size=12.5, fold=12) -> Node:
        lines = wrap(text, size, 400, w - 28)
        h = len(lines) * size * 1.42 + 20
        x0, y0, x1, y1 = x - w / 2, y - h / 2, x + w / 2, y + h / 2
        corners = [(x0, y0), (x1 - fold, y0), (x1, y0 + fold), (x1, y1), (x0, y1)]
        body = " ".join(f"{px:.1f},{py:.1f}" for px, py in corners)
        self.layers["nodes"].append(
            f'<polygon points="{body}" fill="{SURFACE_2}" stroke="{LINE_STRONG}" stroke-width="1.2" '
            'stroke-linejoin="round"/>'
        )
        self.layers["nodes"].append(
            f'<path d="M{x1 - fold:.1f},{y0:.1f}V{y0 + fold:.1f}H{x1:.1f}" fill="none" stroke="{LINE_STRONG}" '
            'stroke-width="1.2"/>'
        )
        self.lines(x0 + 14, y, lines, size=size, fill=INK_2, anchor="start", lh=size * 1.42)
        return Node(x, y, w, h)

    def actor(self, x, y, name, role: Role, sub=None) -> Actor:
        """UML stick figure; `y` is the shoulder line."""
        c = role.color
        parts = [
            f'<circle cx="{x}" cy="{y - 22}" r="11" fill="{role.soft}" stroke="{c}" stroke-width="2"/>',
            f'<path d="M{x},{y - 11}V{y + 14}M{x - 18},{y}H{x + 18}M{x},{y + 14}L{x - 13},{y + 34}'
            f'M{x},{y + 14}L{x + 13},{y + 34}" fill="none" stroke="{c}" stroke-width="2" stroke-linecap="round"/>',
        ]
        self.layers["nodes"].extend(parts)
        self.text(x, y + 50, name, size=14, weight=600)
        if sub:
            self.text(x, y + 67, sub, size=11.5, fill=MUTED)
        return Actor(x, y)

    # -- connectors ---------------------------------------------------------
    def _marker(self, kind: str, color: str) -> str:
        key = f"{kind}-{color.lstrip('#')}"
        if key not in self.markers:
            _, body, view_box, ref_x, ref_y = _HEADS[kind]
            w, h = view_box.split()[2:]
            self.markers[key] = (
                f'<marker id="{key}" viewBox="{view_box}" refX="{ref_x}" refY="{ref_y}" markerWidth="{w}" '
                f'markerHeight="{h}" markerUnits="userSpaceOnUse" orient="auto-start-reverse">'
                f"{body.format(c=color)}</marker>"
            )
        return key

    def path(self, points, *, color=INK_2, width=1.5, dash=None, head="filled", tail=None, radius=10,
             layer="edges"):
        pts = [tuple(p) for p in points]
        if head:
            pts[-1] = _shorten(pts[-2], pts[-1], _HEADS[head][0])
        if tail:
            pts[0] = _shorten(pts[1], pts[0], _HEADS[tail][0])
        attrs = f'd="{_rounded_path(pts, radius)}" fill="none" stroke="{color}" stroke-width="{width}"'
        attrs += ' stroke-linejoin="round"'
        if dash:
            attrs += f' stroke-dasharray="{dash}"'
        if head:
            attrs += f' marker-end="url(#{self._marker(head, color)})"'
        if tail:
            attrs += f' marker-start="url(#{self._marker(tail, color)})"'
        self.layers[layer].append(f"<path {attrs}/>")

    # -- page furniture -----------------------------------------------------
    def header(self, title, subtitle, *, max_width=1040):
        self.text(48, 50, title, size=26, weight=600, anchor="start")
        lines = wrap(subtitle, 14.5, 400, max_width)
        self.lines(48, 86 + (len(lines) - 1) * 10, lines, size=14.5, fill=MUTED, anchor="start", lh=20)

    def footer(self, source):
        self.text(48, self.height - 26, source, size=12, fill=MUTED, anchor="start")

    # -- output -------------------------------------------------------------
    def svg(self) -> str:
        style = (
            _font_css(self.used)
            + f'text{{font-family:"{FAMILY}",system-ui,sans-serif;dominant-baseline:central}}'
            + ".halo{paint-order:stroke;stroke:#fff;stroke-width:5px;stroke-linejoin:round}"
        )
        body = "".join("".join(self.layers[name]) for name in self.LAYERS)
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.width}" height="{self.height}" '
            f'viewBox="0 0 {self.width} {self.height}" role="img" aria-labelledby="title">'
            f"<title id=\"title\">{escape(nfc(self.title))}</title>"
            f"<defs><style>{style}</style>{''.join(self.markers.values())}</defs>"
            f'<rect width="{self.width}" height="{self.height}" fill="#fff"/>{body}</svg>\n'
        )

    def save(self, path: Path) -> Path:
        path.write_text(self.svg(), encoding="utf-8")
        return path


# ---------------------------------------------------------------------------
# PNG export
# ---------------------------------------------------------------------------

def render_png(items: list[tuple[Path, int, int]], scale: float = 2) -> list[Path]:
    """Rasterise SVGs with headless Chromium so the embedded fonts render exactly as in a browser."""
    from selenium import webdriver
    from selenium.webdriver.chrome.service import Service

    options = webdriver.ChromeOptions()
    options.binary_location = os.environ.get("CHROME_BIN", "/usr/bin/chromium")
    for arg in ("--headless=new", "--no-sandbox", "--hide-scrollbars", "--force-color-profile=srgb"):
        options.add_argument(arg)
    driver = webdriver.Chrome(service=Service(os.environ.get("CHROMEDRIVER", "/usr/bin/chromedriver")),
                              options=options)
    written = []
    try:
        for svg_path, width, height in items:
            driver.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {
                "width": width, "height": height, "deviceScaleFactor": scale, "mobile": False,
            })
            driver.get(svg_path.as_uri())
            driver.execute_async_script(
                "const done = arguments[arguments.length - 1];"
                "document.fonts.ready.then(() => requestAnimationFrame(() => requestAnimationFrame(done)));"
            )
            shot = driver.execute_cdp_cmd("Page.captureScreenshot", {
                "format": "png",
                "clip": {"x": 0, "y": 0, "width": width, "height": height, "scale": 1},
            })
            png_path = svg_path.with_suffix(".png")
            png_path.write_bytes(base64.b64decode(shot["data"]))
            written.append(png_path)
    finally:
        driver.quit()
    return written
