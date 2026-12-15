#!/usr/bin/env python3
"""
Builds the animated SVGs used by the profile README.

All colours, fonts and copy live in this file. Edit, then run:
    pip install fonttools brotli
    python assets/_src/build.py
Every SVG is self-contained: fonts are subset and embedded as base64,
so GitHub never has to fetch anything at render time.
"""
import base64
import io
import os
from xml.sax.saxutils import escape

from fontTools import subset
from fontTools.ttLib import TTFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(HERE)
FONTS = os.path.join(HERE, "fonts")

# ── Palette ──────────────────────────────────────────────────────────
BG = "#0b0d10"
SURFACE = "#13161b"
BORDER = "#1f242c"
TEXT = "#e8e9ec"
MUTED = "#8b949e"
ACCENT = "#f5a524"   # amber
RADAR = "#4ade80"    # secondary, used sparingly

# ── Fonts (family, weight, file) ─────────────────────────────────────
FONT_FILES = {
    ("Space Grotesk", 500): "space-grotesk-latin-500-normal.woff2",
    ("Space Grotesk", 700): "space-grotesk-latin-700-normal.woff2",
    ("JetBrains Mono", 400): "jetbrains-mono-latin-400-normal.woff2",
    ("JetBrains Mono", 600): "jetbrains-mono-latin-600-normal.woff2",
}


def _subset_b64(path, chars):
    font = TTFont(path)
    opts = subset.Options()
    opts.flavor = "woff2"
    opts.layout_features = ["kern", "liga"]
    opts.name_IDs = []
    opts.notdef_outline = True
    sub = subset.Subsetter(opts)
    sub.populate(text="".join(sorted(chars)) + " ")
    sub.subset(font)
    buf = io.BytesIO()
    font.flavor = "woff2"
    font.save(buf)
    return base64.b64encode(buf.getvalue()).decode()


def font_css(used):
    """used: dict {(family, weight): set(chars)}"""
    rules = []
    for (fam, w), chars in used.items():
        if not chars:
            continue
        b64 = _subset_b64(os.path.join(FONTS, FONT_FILES[(fam, w)]), chars)
        rules.append(
            f"@font-face{{font-family:'{fam}';font-weight:{w};font-style:normal;font-display:swap;"
            f"src:url(data:font/woff2;base64,{b64}) format('woff2');}}"
        )
    return "".join(rules)


def measure(s, family="Space Grotesk", weight=500, size=16, spacing=0):
    font = TTFont(os.path.join(FONTS, FONT_FILES[(family, weight)]))
    cmap, hmtx = font.getBestCmap(), font["hmtx"]
    upm = font["head"].unitsPerEm
    w = sum(hmtx[cmap[ord(c)]][0] for c in s if ord(c) in cmap)
    return w * size / upm + spacing * len(s)


class Svg:
    """Collects text per font so each SVG embeds only the glyphs it uses."""

    def __init__(self, w, h, label):
        self.w, self.h, self.label = w, h, label
        self.used = {k: set() for k in FONT_FILES}
        self.parts = []
        self.css = []

    def text(self, x, y, s, family="Space Grotesk", weight=500, size=16,
             fill=TEXT, cls="", anchor="start", extra=""):
        self.used[(family, weight)].update(s)
        c = f' class="{cls}"' if cls else ""
        self.parts.append(
            f'<text x="{x}" y="{y}"{c} font-family="\'{family}\', sans-serif" '
            f'font-weight="{weight}" font-size="{size}" fill="{fill}" '
            f'text-anchor="{anchor}" {extra}>{escape(s)}</text>'
        )

    def raw(self, s):
        self.parts.append(s)

    def style(self, s):
        self.css.append(s)

    def render(self):
        css = font_css(self.used) + "".join(self.css)
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" '
            f'height="{self.h}" viewBox="0 0 {self.w} {self.h}" fill="none" '
            f'role="img" aria-label="{escape(self.label)}">'
            f"<style>{css}</style>" + "".join(self.parts) + "</svg>"
        )


def save(name, svg):
    path = os.path.join(OUT, name)
    with open(path, "w", encoding="utf-8") as f:
        f.write(svg.render())
    print(f"{name:28s} {os.path.getsize(path)/1024:6.1f} KB")


# ── Shared pieces ────────────────────────────────────────────────────
def card_bg(s, x=0, y=0, w=None, h=None, r=18, grid=True):
    w = w or s.w
    h = h or s.h
    s.raw(
        "<defs>"
        '<pattern id="grid" width="32" height="32" patternUnits="userSpaceOnUse">'
        f'<path d="M32 0H0V32" stroke="{BORDER}" stroke-width="1" opacity=".55"/>'
        "</pattern>"
        '<radialGradient id="glow" cx="78%" cy="50%" r="55%">'
        f'<stop offset="0" stop-color="{ACCENT}" stop-opacity=".10"/>'
        f'<stop offset="1" stop-color="{ACCENT}" stop-opacity="0"/>'
        "</radialGradient>"
        "</defs>"
    )
    s.raw(f'<rect x="{x+.5}" y="{y+.5}" width="{w-1}" height="{h-1}" rx="{r}" '
          f'fill="{BG}" stroke="{BORDER}"/>')
    if grid:
        s.raw(f'<rect x="{x+1}" y="{y+1}" width="{w-2}" height="{h-2}" rx="{r}" '
              'fill="url(#grid)"/>')
        s.raw(f'<rect x="{x+1}" y="{y+1}" width="{w-2}" height="{h-2}" rx="{r}" '
              'fill="url(#glow)"/>')


def radar(s, cx, cy, r, blips):
    rings = "".join(
        f'<circle cx="{cx}" cy="{cy}" r="{r*k/4:.1f}" stroke="{ACCENT}" '
        f'stroke-opacity="{.12 + .06*k:.2f}" stroke-width="1"/>'
        for k in range(1, 5)
    )
    ticks = "".join(
        f'<line x1="{cx}" y1="{cy-r}" x2="{cx}" y2="{cy-r+(10 if a % 30 == 0 else 5)}" '
        f'stroke="{ACCENT}" stroke-opacity=".45" transform="rotate({a} {cx} {cy})"/>'
        for a in range(0, 360, 10)
    )
    cross = (f'<line x1="{cx-r}" y1="{cy}" x2="{cx+r}" y2="{cy}" stroke="{ACCENT}" stroke-opacity=".12"/>'
             f'<line x1="{cx}" y1="{cy-r}" x2="{cx}" y2="{cy+r}" stroke="{ACCENT}" stroke-opacity=".12"/>')
    # sweep wedge: 0..60deg trailing fade
    import math
    steps = 12
    wedge = ""
    for i in range(steps):
        a0 = math.radians(-90 - (i + 1) * 5)
        a1 = math.radians(-90 - i * 5)
        p0 = (cx + r * math.cos(a0), cy + r * math.sin(a0))
        p1 = (cx + r * math.cos(a1), cy + r * math.sin(a1))
        op = .38 * (1 - i / steps) ** 1.6
        wedge += (f'<path d="M{cx} {cy}L{p0[0]:.1f} {p0[1]:.1f}A{r} {r} 0 0 1 '
                  f'{p1[0]:.1f} {p1[1]:.1f}Z" fill="{ACCENT}" fill-opacity="{op:.3f}"/>')
    wedge += (f'<line x1="{cx}" y1="{cy}" x2="{cx}" y2="{cy-r}" stroke="{ACCENT}" '
              'stroke-width="2" stroke-linecap="round"/>')
    s.raw(f'<g>{rings}{cross}{ticks}<g>{wedge}<animateTransform attributeName="transform" type="rotate" '
          f'from="0 {cx} {cy}" to="360 {cx} {cy}" dur="4s" repeatCount="indefinite"/></g>')
    for (ang, dist, label) in blips:
        # blip appears when the beam (clockwise from north) passes its angle
        a = math.radians(ang - 90)
        bx, by = cx + r * dist * math.cos(a), cy + r * dist * math.sin(a)
        delay = 4 * ang / 360
        s.raw(f'<g opacity="0"><animate attributeName="opacity" values="0;1;.15;0" keyTimes="0;.02;.4;1" '
              f'dur="4s" begin="{delay:.2f}s" repeatCount="indefinite"/>'
              f'<circle cx="{bx:.1f}" cy="{by:.1f}" r="9" fill="{RADAR}" fill-opacity=".18"/>'
              f'<circle cx="{bx:.1f}" cy="{by:.1f}" r="3.5" fill="{RADAR}"/>')
        if label:
            s.text(f"{bx+12:.1f}", f"{by+4:.1f}", label, "JetBrains Mono", 400, 12, RADAR)
        s.raw("</g>")
    s.raw(f'<circle cx="{cx}" cy="{cy}" r="4" fill="{ACCENT}"/></g>')


# ── Hero ─────────────────────────────────────────────────────────────
def hero():
    s = Svg(1280, 420, "Nave Kapach — CS Student, Software Developer, Drone Builder. Open to opportunities.")
    card_bg(s)
    s.style(
        ".in{animation:fadeup .8s cubic-bezier(.2,.7,.2,1) both;}"
        "@keyframes fadeup{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:none}}"
        ".d1{animation-delay:.1s}.d2{animation-delay:.3s}.d3{animation-delay:.5s}.d4{animation-delay:.7s}.d5{animation-delay:.9s}"
    )
    s.raw('<g class="in d1">')
    s.text(80, 110, "// hello, world", "JetBrains Mono", 400, 18, ACCENT)
    s.raw("</g>")
    s.raw('<g class="in d2">')
    s.text(76, 196, "Nave Kapach", "Space Grotesk", 700, 92, TEXT, extra='letter-spacing="-2"')
    s.raw("</g>")
    s.raw('<g class="in d3">')
    s.text(80, 246, "CS Student", "JetBrains Mono", 400, 21, TEXT)
    s.text(212, 246, "·", "JetBrains Mono", 400, 21, ACCENT)
    s.text(238, 246, "Software Developer", "JetBrains Mono", 400, 21, TEXT)
    s.text(474, 246, "·", "JetBrains Mono", 400, 21, ACCENT)
    s.text(500, 246, "Drone Builder", "JetBrains Mono", 400, 21, TEXT)
    s.raw(f'<rect x="672" y="229" width="11" height="22" fill="{ACCENT}">'
          '<animate attributeName="opacity" values="1;0" calcMode="discrete" dur="1s" repeatCount="indefinite"/></rect>')
    s.raw("</g>")
    s.raw('<g class="in d4">')
    s.text(80, 290, "Ariel University  ·  3rd year  ·  Israel", "JetBrains Mono", 400, 16, MUTED)
    s.raw("</g>")
    # status pill
    s.raw('<g class="in d5">')
    s.raw(f'<rect x="80" y="320" width="252" height="42" rx="21" fill="{SURFACE}" stroke="{BORDER}"/>')
    s.raw(f'<circle cx="104" cy="341" r="5" fill="{RADAR}">'
          '<animate attributeName="r" values="5;15" dur="1.8s" repeatCount="indefinite"/>'
          '<animate attributeName="opacity" values=".6;0" dur="1.8s" repeatCount="indefinite"/></circle>')
    s.raw(f'<circle cx="104" cy="341" r="5" fill="{RADAR}"/>')
    s.text(120, 346, "Open to opportunities", "JetBrains Mono", 600, 15, TEXT)
    s.raw("</g>")
    radar(s, 1010, 210, 158, [(52, .62, "FPV"), (148, .78, "UAV"), (236, .45, "AI"), (318, .70, "NET")])
    s.text(1010, 400, "SCANNING…", "JetBrains Mono", 400, 11, MUTED, anchor="middle",
           extra='letter-spacing="3"')
    save("hero.svg", s)




# ── HUD helpers ──────────────────────────────────────────────────────
def brackets(s, x, y, w, h, L=16, color=ACCENT, op=.9):
    d = (f"M{x} {y+L}V{y}H{x+L} M{x+w-L} {y}H{x+w}V{y+L} "
         f"M{x+w} {y+h-L}V{y+h}H{x+w-L} M{x+L} {y+h}H{x}V{y+h-L}")
    s.raw(f'<path d="{d}" stroke="{color}" stroke-opacity="{op}" stroke-width="2" fill="none"/>')


def panel(s, x, y, w, h, r=14):
    s.raw(f'<rect x="{x+.5}" y="{y+.5}" width="{w-1}" height="{h-1}" rx="{r}" '
          f'fill="{SURFACE}" stroke="{BORDER}"/>')


def chip(s, x, y, label, dot=ACCENT, size=15, pad=14, h=34):
    w = measure(label, "JetBrains Mono", 400, size) + pad * 2 + 14
    s.raw(f'<rect x="{x+.5}" y="{y+.5}" width="{w:.0f}" height="{h}" rx="8" '
          f'fill="{BG}" stroke="{BORDER}"/>')
    s.raw(f'<rect x="{x+pad}" y="{y+h/2-3.5}" width="7" height="7" rx="1.5" fill="{dot}"/>')
    s.text(f"{x+pad+15:.0f}", f"{y+h/2+5:.0f}", label, "JetBrains Mono", 400, size, TEXT)
    return w


# ── Section header (HUD style) ───────────────────────────────────────
def header(name, idx, total, title, sub, light=False):
    TEXT_, MUTED_, ACCENT_ = (("#1f2328", "#59636e", "#b86e00") if light else (TEXT, MUTED, ACCENT))
    s = Svg(1280, 104, f"{title} — {sub}")
    cx, cy = 26, 46
    # reticle
    s.raw(f'<circle cx="{cx}" cy="{cy}" r="17" stroke="{ACCENT_}" stroke-opacity=".35"/>')
    s.raw(f'<g><path d="M{cx} {cy-22}V{cy-12}M{cx} {cy+12}V{cy+22}'
          f'M{cx-22} {cy}H{cx-12}M{cx+12} {cy}H{cx+22}" stroke="{ACCENT_}" stroke-width="2"/>'
          f'<animateTransform attributeName="transform" type="rotate" from="0 {cx} {cy}" to="360 {cx} {cy}" dur="8s" repeatCount="indefinite"/></g>')
    s.raw(f'<circle cx="{cx}" cy="{cy}" r="3.5" fill="{ACCENT_}"/>')
    s.text(62, 60, title, "Space Grotesk", 700, 38, TEXT_, extra='letter-spacing="-.5"')
    s.text(64, 90, sub, "JetBrains Mono", 400, 14, MUTED_)
    tag = f"SECTOR {idx:02d}/{total:02d}"
    tw = measure(tag, "JetBrains Mono", 600, 13, 2)
    lx = round(62 + measure(title, "Space Grotesk", 700, 38, -.5) + 24)
    rx = round(1276 - tw - 16)
    s.raw(f'<line x1="{lx}" y1="47" x2="{rx}" y2="47" stroke="{ACCENT_}" stroke-opacity=".55" stroke-width="2" stroke-dasharray="4 8">'
          '<animate attributeName="stroke-dashoffset" from="0" to="-24" dur="1.2s" repeatCount="indefinite"/></line>')
    s.text(1276, 52, tag, "JetBrains Mono", 600, 13, ACCENT_, anchor="end", extra='letter-spacing="2"')
    save(name, s)


# ── Social buttons ───────────────────────────────────────────────────
def social(name, label):
    w, h = 210, 52
    s = Svg(w, h, label)
    s.raw(f'<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="10" fill="{SURFACE}" stroke="{BORDER}"/>')
    brackets(s, 4, 4, w - 8, h - 8, L=10, op=.8)
    s.text(24, 32, label.upper(), "JetBrains Mono", 600, 15, TEXT, extra='letter-spacing="2"')
    s.text(w - 22, 33, "↗", "JetBrains Mono", 600, 18, ACCENT, anchor="end")
    save(name, s)


# ── Pilot telemetry card (About, right column) ──────────────────────
TELEMETRY = [
    ("CALLSIGN", "Nave Kapach"),
    ("BASE", "Ariel University, IL"),
    ("RANK", "CS student · year 3"),
    ("FOCUS", "SWE · Networks · AI"),
    ("BUILDS", "Custom FPV drones"),
    ("SERVICE", "UAV operator, Golani"),
]


def telemetry():
    W, H = 560, 400
    s = Svg(W, H, "Pilot telemetry: " + "; ".join(f"{k} {v}" for k, v in TELEMETRY))
    s.style(
        ".row{animation:row .5s ease-out both;}"
        "@keyframes row{from{opacity:0;transform:translateX(-8px)}to{opacity:1;transform:none}}"
    )
    panel(s, 0, 0, W, H, 16)
    brackets(s, 10, 10, W - 20, H - 20, L=18, op=.7)
    s.raw(f'<line x1="28" y1="66" x2="{W-28}" y2="66" stroke="{BORDER}"/>')
    s.raw(f'<circle cx="36" cy="42" r="5" fill="{RADAR}"><animate attributeName="opacity" values="1;.15" '
          'calcMode="discrete" dur="1.2s" repeatCount="indefinite"/></circle>')
    s.text(50, 47, "PILOT TELEMETRY", "JetBrains Mono", 600, 14, TEXT, extra='letter-spacing="2"')
    s.text(W - 30, 47, "LIVE", "JetBrains Mono", 600, 12, RADAR, anchor="end",
           cls="live", extra='letter-spacing="2"')
    y = 104
    for i, (k, v) in enumerate(TELEMETRY):
        s.raw(f'<g class="row" style="animation-delay:{.15 + i*.18:.2f}s">')
        s.text(32, y, k, "JetBrains Mono", 400, 13, MUTED, extra='letter-spacing="1.5"')
        s.text(158, y, v, "JetBrains Mono", 600, 16, TEXT)
        s.raw(f'<line x1="32" y1="{y+15}" x2="{W-32}" y2="{y+15}" stroke="{BORDER}" stroke-dasharray="2 4"/>')
        s.raw("</g>")
        y += 40
    # signal trace
    import math
    pts = " ".join(f"{32 + i*4},{368 + 10*math.sin(i/3.2)*math.sin(i/11):.1f}" for i in range(125))
    s.text(32, 352, "SIGNAL", "JetBrains Mono", 400, 11, MUTED, extra='letter-spacing="2"')
    s.raw(f'<polyline points="{pts}" stroke="{BORDER}" stroke-width="2" fill="none"/>')
    s.raw(f'<polyline points="{pts}" stroke="{ACCENT}" stroke-width="2" fill="none" stroke-dasharray="900" stroke-dashoffset="900">'
          '<animate attributeName="stroke-dashoffset" values="900;0;0" keyTimes="0;.6;1" dur="3s" repeatCount="indefinite"/>'
          '<animate attributeName="opacity" values="1;1;0" keyTimes="0;.85;1" dur="3s" repeatCount="indefinite"/></polyline>')
    save("telemetry.svg", s)


# ── Loadout (stack) ──────────────────────────────────────────────────
LOADOUT = [
    ("LANGUAGES", ACCENT, ["Java", "Python", "C", "C++"]),
    ("TOOLS", RADAR, ["Git", "GitHub", "Linux"]),
]


def loadout():
    W, H = 1280, 250
    s = Svg(W, H, "Loadout — " + "; ".join(f"{g}: {', '.join(items)}" for g, _, items in LOADOUT))
    s.style(
        ".chip{animation:pop .45s ease-out both;}"
        "@keyframes pop{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}"
    )
    s.raw("<defs><linearGradient id='sc' x1='0' x2='1'>"
          f"<stop offset='0' stop-color='{ACCENT}' stop-opacity='0'/>"
          f"<stop offset='1' stop-color='{ACCENT}' stop-opacity='.12'/></linearGradient>"
          f"<clipPath id='cl'><rect x='1' y='1' width='{W-2}' height='{H-2}' rx='16'/></clipPath></defs>")
    panel(s, 0, 0, W, H, 16)
    s.raw(f'<g clip-path="url(#cl)"><g><rect x="0" y="0" width="120" height="{H}" fill="url(#sc)"/>'
          f'<line x1="120" y1="0" x2="120" y2="{H}" stroke="{ACCENT}" stroke-opacity=".35"/>'
          f'<animateTransform attributeName="transform" type="translate" from="0 0" to="{W-120} 0" dur="5s" repeatCount="indefinite"/>'
          '<animate attributeName="opacity" values="0;1;1;0" keyTimes="0;.1;.9;1" dur="5s" repeatCount="indefinite"/></g></g>')
    y = 44
    n = 0
    for gname, col, items in LOADOUT:
        s.text(40, y + 22, gname, "JetBrains Mono", 600, 13, col, extra='letter-spacing="2"')
        x = 200
        for it in items:
            s.raw(f'<g class="chip" style="animation-delay:{.1 + n*.08:.2f}s">')
            w = chip(s, x, y, it, dot=col, size=17, h=40)
            s.raw("</g>")
            x += w + 14
            n += 1
        y += 92
    s.raw(f'<line x1="40" y1="125" x2="820" y2="125" stroke="{BORDER}" stroke-dasharray="2 6"/>')
    # readout on the right
    total = sum(len(i) for _, _, i in LOADOUT)
    rx = 900
    s.raw(f'<rect x="{rx}" y="44" width="340" height="162" rx="12" fill="{BG}" stroke="{BORDER}"/>')
    brackets(s, rx + 6, 50, 328, 150, L=10, op=.5)
    s.text(rx + 24, 82, "MODULES LOADED", "JetBrains Mono", 600, 12, MUTED, extra='letter-spacing="2"')
    s.text(rx + 316, 84, f"{total:02d}", "JetBrains Mono", 600, 22, ACCENT, anchor="end")
    s.raw(f'<rect x="{rx+24}" y="104" width="292" height="8" rx="4" fill="{SURFACE}"/>')
    s.raw(f'<rect x="{rx+24}" y="104" width="292" height="8" rx="4" fill="{ACCENT}">'
          '<animate attributeName="width" from="0" to="292" dur="2.2s" calcMode="spline" keyTimes="0;1" keySplines=".3 .7 .2 1"/></rect>')
    s.style(".ok{animation:pop .4s ease-out 2.2s both;}")
    s.raw('<g class="ok">')
    s.raw(f'<circle cx="{rx+30}" cy="150" r="5" fill="{RADAR}"/>')
    s.text(rx + 44, 155, "ALL SYSTEMS GO", "JetBrains Mono", 600, 14, RADAR, extra='letter-spacing="2"')
    s.text(rx + 24, 184, "ready for the next mission", "JetBrains Mono", 400, 13, MUTED)
    s.raw("</g>")
    save("loadout.svg", s)


# ── Mission cards (projects) ─────────────────────────────────────────
def mission(name, num, domain, title, lines, tags, art, link_hint=None):
    W, H = 1280, 230
    s = Svg(W, H, f"{title} — {' '.join(lines)} ({', '.join(tags)})")
    panel(s, 0, 0, W, H, 16)
    s.raw(f'<rect x="0" y="24" width="4" height="{H-48}" rx="2" fill="{ACCENT}"/>')
    s.text(40, 46, f"MISSION {num:02d}", "JetBrains Mono", 600, 13, ACCENT, extra='letter-spacing="2"')
    s.text(40 + measure(f"MISSION {num:02d}", "JetBrains Mono", 600, 13, 2) + 14, 46,
           f"// {domain}", "JetBrains Mono", 400, 13, MUTED, extra='letter-spacing="1"')
    s.text(40, 92, title, "Space Grotesk", 700, 34, TEXT, extra='letter-spacing="-.3"')
    for i, ln in enumerate(lines):
        s.text(40, 128 + i * 24, ln, "JetBrains Mono", 400, 15, MUTED)
    x = 40
    for t in tags:
        x += chip(s, x, 172, t, size=13, h=30, pad=11) + 10
    if link_hint:
        s.text(840, 192, link_hint, "JetBrains Mono", 600, 13, ACCENT, anchor="end", extra='letter-spacing="1"')
    # art area
    ax, ay, aw, ah = 880, 20, 380, H - 40
    s.raw(f'<rect x="{ax}" y="{ay}" width="{aw}" height="{ah}" rx="12" fill="{BG}" stroke="{BORDER}"/>')
    brackets(s, ax + 8, ay + 8, aw - 16, ah - 16, L=12, op=.5)
    art(s, ax, ay, aw, ah)
    save(name, s)


def art_pca(s, ax, ay, aw, ah):
    import math, random
    rnd = random.Random(7)
    cx, cy = ax + aw / 2, ay + ah / 2
    ang = math.radians(-25)
    s.raw(f'<line x1="{cx-150*math.cos(ang):.0f}" y1="{cy-150*math.sin(ang):.0f}" '
          f'x2="{cx+150*math.cos(ang):.0f}" y2="{cy+150*math.sin(ang):.0f}" stroke="{ACCENT}" stroke-width="2"/>')
    s.raw(f'<line x1="{cx-50*math.sin(ang):.0f}" y1="{cy+50*math.cos(ang):.0f}" '
          f'x2="{cx+50*math.sin(ang):.0f}" y2="{cy-50*math.cos(ang):.0f}" stroke="{ACCENT}" stroke-opacity=".5" stroke-width="2"/>')
    s.text(f"{cx+150*math.cos(ang)-6:.0f}", f"{cy+150*math.sin(ang)-10:.0f}", "PC1", "JetBrains Mono", 600, 11, ACCENT, anchor="end")
    for i in range(46):
        u, v = rnd.gauss(0, 55), rnd.gauss(0, 16)
        px = cx + u * math.cos(ang) - v * math.sin(ang)
        py = cy + u * math.sin(ang) + v * math.cos(ang)
        col = RADAR if i % 5 == 0 else TEXT
        dx, dy = rnd.uniform(-4, 4), rnd.uniform(-4, 4)
        s.raw(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="3" fill="{col}" fill-opacity=".8">'
              f'<animateTransform attributeName="transform" type="translate" values="0 0;{dx:.1f} {dy:.1f};0 0" '
              f'dur="3s" begin="{-rnd.random()*3:.2f}s" repeatCount="indefinite"/></circle>')


def art_stream(s, ax, ay, aw, ah):
    cy = ay + ah / 2
    x0, x1 = ax + 40, ax + aw - 40
    for nx, lab in ((x0, "SERVER"), (x1, "CLIENT")):
        s.raw(f'<rect x="{nx-22}" y="{cy-22}" width="44" height="44" rx="8" fill="{SURFACE}" stroke="{ACCENT}" stroke-opacity=".7"/>')
        s.text(nx, cy + 44, lab, "JetBrains Mono", 400, 10, MUTED, anchor="middle", extra='letter-spacing="1.5"')
    s.raw(f'<line x1="{x0+26}" y1="{cy}" x2="{x1-26}" y2="{cy}" stroke="{BORDER}" stroke-width="2" stroke-dasharray="3 5"/>')
    for i in range(6):
        col = ACCENT if i % 3 else RADAR
        s.raw(f'<rect x="{x0+20}" y="{cy-5}" width="14" height="10" rx="2" fill="{col}" opacity="0">'
              f'<animateTransform attributeName="transform" type="translate" from="0 0" to="{x1-x0-60} 0" dur="2.4s" begin="{i*.4:.1f}s" repeatCount="indefinite"/>'
              f'<animate attributeName="opacity" values="0;1;1;0" keyTimes="0;.1;.9;1" dur="2.4s" begin="{i*.4:.1f}s" repeatCount="indefinite"/></rect>')
    s.text(ax + aw / 2, ay + 34, "RUDP  ·  DASH", "JetBrains Mono", 600, 11, ACCENT, anchor="middle", extra='letter-spacing="2"')


def art_eq(s, ax, ay, aw, ah):
    n = 22
    bw = (aw - 80) / n
    base = ay + ah - 36
    import random
    rnd = random.Random(3)
    for i in range(n):
        h = rnd.uniform(40, ah - 70)
        col = ACCENT if i % 4 else RADAR
        lo = h * .25
        d = rnd.uniform(.7, 1.4) * 2
        b = -rnd.random() * d
        s.raw(f'<rect x="{ax+40+i*bw:.1f}" y="{base-h:.1f}" width="{bw-5:.1f}" height="{h:.1f}" rx="2" fill="{col}" fill-opacity=".85">'
              f'<animate attributeName="height" values="{lo:.1f};{h:.1f};{lo:.1f}" dur="{d:.2f}s" begin="{b:.2f}s" repeatCount="indefinite"/>'
              f'<animate attributeName="y" values="{base-lo:.1f};{base-h:.1f};{base-lo:.1f}" dur="{d:.2f}s" begin="{b:.2f}s" repeatCount="indefinite"/></rect>')
    s.raw(f'<line x1="{ax+36}" y1="{base+1}" x2="{ax+aw-36}" y2="{base+1}" stroke="{BORDER}" stroke-width="2"/>')


def art_fair(s, ax, ay, aw, ah):
    """Tasks flow from a dispatcher to three operators whose queues rise and fall."""
    sx, sy = ax + 52, ay + ah / 2
    s.raw(f'<rect x="{sx-24}" y="{sy-24}" width="48" height="48" rx="10" fill="{SURFACE}" stroke="{ACCENT}" stroke-opacity=".8"/>')
    s.text(sx, sy + 5, "LP", "JetBrains Mono", 600, 14, ACCENT, anchor="middle")
    s.text(sx, sy + 44, "DISPATCH", "JetBrains Mono", 400, 10, MUTED, anchor="middle", extra='letter-spacing="1.5"')
    ox = ax + 210
    ys = [ay + 44, ay + ah / 2, ay + ah - 44]
    queues = [("6;14;9;6", 0), ("10;5;12;10", .7), ("4;11;7;4", 1.4)]
    for k, oy in enumerate(ys):
        s.raw(f'<path d="M{sx+26} {sy} C{sx+80} {sy} {ox-70} {oy} {ox-14} {oy}" stroke="{BORDER}" stroke-width="2" stroke-dasharray="3 5"/>')
        s.raw(f'<circle cx="{ox}" cy="{oy}" r="13" fill="{SURFACE}" stroke="{RADAR}" stroke-opacity=".8"/>')
        s.text(ox, oy + 4, f"O{k+1}", "JetBrains Mono", 600, 10, RADAR, anchor="middle")
        vals, _ = queues[k]
        widths = ";".join(str(int(v) * 7) for v in vals.split(";"))
        s.raw(f'<rect x="{ox+22}" y="{oy-5}" width="40" height="10" rx="3" fill="{ACCENT}" fill-opacity=".75">'
              f'<animate attributeName="width" values="{widths}" dur="4.8s" repeatCount="indefinite"/></rect>')
        for i in range(2):
            b = k * .55 + i * 1.6
            s.raw(f'<circle r="4" fill="{ACCENT}" opacity="0">'
                  f'<animateMotion dur="1.6s" begin="{b:.2f}s" repeatCount="indefinite" '
                  f'path="M{sx+26} {sy} C{sx+80} {sy} {ox-70} {oy} {ox-14} {oy}"/>'
                  f'<animate attributeName="opacity" values="0;1;1;0" keyTimes="0;.1;.85;1" dur="1.6s" begin="{b:.2f}s" repeatCount="indefinite"/></circle>')
    s.text(ax + aw - 20, ay + 32, "PS · GTW · GWU", "JetBrains Mono", 600, 11, ACCENT, anchor="end", extra='letter-spacing="1.5"')


# ── Sign-off ─────────────────────────────────────────────────────────
def signoff(name="signoff.svg", light=False):
    TEXT_, MUTED_, ACCENT_ = (("#1f2328", "#59636e", "#b86e00") if light else (TEXT, MUTED, ACCENT))
    W, H = 1280, 150
    s = Svg(W, H, "Thanks for stopping by — let's build something together.")
    cx = W / 2
    for b in (0, 1.1):
        s.raw(f'<circle cx="{cx}" cy="34" r="4" stroke="{ACCENT_}" stroke-width="2" opacity="0">'
              f'<animate attributeName="r" values="4;36" dur="2.2s" begin="{b}s" repeatCount="indefinite"/>'
              f'<animate attributeName="opacity" values=".9;0" dur="2.2s" begin="{b}s" repeatCount="indefinite"/></circle>')
    s.raw(f'<circle cx="{cx}" cy="34" r="5" fill="{ACCENT_}"/>')
    s.text(cx, 96, "Thanks for stopping by.", "Space Grotesk", 700, 30, TEXT_, anchor="middle")
    s.text(cx, 128, "Let's build something together — signal's always open.", "JetBrains Mono", 400, 15, MUTED_, anchor="middle")
    save(name, s)


if __name__ == "__main__":
    hero()
    social("social-linkedin.svg", "LinkedIn")
    social("social-github.svg", "GitHub")
    for light, sfx in ((False, ""), (True, "-light")):
        header(f"header-about{sfx}.svg", 1, 3, "About Me", "the person behind the code", light)
        header(f"header-loadout{sfx}.svg", 2, 3, "Loadout", "languages & tools I fly with", light)
        header(f"header-missions{sfx}.svg", 3, 3, "Missions", "things I've built", light)
        signoff(f"signoff{sfx}.svg", light)
    telemetry()
    loadout()
    mission("mission-latent.svg", 1, "DATA · VISUALIZATION", "Latent Space Explorer",
            ["Full-stack app: a Python backend runs PCA analysis,",
             "an interactive JavaFX frontend lets you explore the result."],
            ["Python", "JavaFX", "PCA"], art_pca, "VIEW REPO ↗")
    mission("mission-streaming.svg", 2, "NETWORKING", "Video Streaming Server",
            ["Video streaming over custom RUDP and DASH protocols,",
             "with packet management and simulated DHCP / DNS."],
            ["RUDP", "DASH", "DHCP / DNS"], art_stream)
    mission("mission-fairtask.svg", 3, "TEAM PROJECT · OPTIMIZATION", "FairTask",
            ["Fair allocation of autonomous-vehicle help requests to human",
             "operators: an LP model vs. greedy policies, in an event simulator."],
            ["Python", "SciPy · LP", "Simulation"], art_fair)
