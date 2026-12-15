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
        css += ("@media (prefers-reduced-motion: reduce)"
                "{*{animation:none!important;}}")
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
    s.style(
        f".sweep{{transform-origin:{cx}px {cy}px;transform-box:view-box;"
        "animation:spin 4s linear infinite;}"
        "@keyframes spin{to{transform:rotate(360deg);}}"
        ".blip{opacity:0;animation:blip 4s linear infinite;}"
        "@keyframes blip{0%{opacity:0}2%{opacity:1}40%{opacity:.15}100%{opacity:0}}"
    )
    s.raw(f'<g>{rings}{cross}{ticks}<g class="sweep">{wedge}</g>')
    for (ang, dist, label) in blips:
        # blip appears when the beam (clockwise from north) passes its angle
        a = math.radians(ang - 90)
        bx, by = cx + r * dist * math.cos(a), cy + r * dist * math.sin(a)
        delay = 4 * ang / 360
        s.raw(f'<g class="blip" style="animation-delay:{delay:.2f}s">'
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
        ".pulse{transform-box:fill-box;transform-origin:center;animation:pulse 1.8s ease-out infinite;}"
        "@keyframes pulse{0%{transform:scale(1);opacity:.6}100%{transform:scale(3);opacity:0}}"
        ".caret{animation:blink 1s steps(1) infinite;}@keyframes blink{50%{opacity:0}}"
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
    s.raw(f'<rect class="caret" x="672" y="229" width="11" height="22" fill="{ACCENT}"/>')
    s.raw("</g>")
    s.raw('<g class="in d4">')
    s.text(80, 290, "Ariel University  ·  3rd year  ·  Israel", "JetBrains Mono", 400, 16, MUTED)
    s.raw("</g>")
    # status pill
    s.raw('<g class="in d5">')
    s.raw(f'<rect x="80" y="320" width="252" height="42" rx="21" fill="{SURFACE}" stroke="{BORDER}"/>')
    s.raw(f'<circle class="pulse" cx="104" cy="341" r="5" fill="{RADAR}"/>')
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
    s.style(
        f".ret{{transform-origin:{cx}px {cy}px;transform-box:view-box;animation:spin 8s linear infinite;}}"
        "@keyframes spin{to{transform:rotate(360deg);}}"
        ".dash{stroke-dasharray:4 8;animation:march 1.2s linear infinite;}"
        "@keyframes march{to{stroke-dashoffset:-24;}}"
    )
    # reticle
    s.raw(f'<circle cx="{cx}" cy="{cy}" r="17" stroke="{ACCENT_}" stroke-opacity=".35"/>')
    s.raw(f'<g class="ret"><path d="M{cx} {cy-22}V{cy-12}M{cx} {cy+12}V{cy+22}'
          f'M{cx-22} {cy}H{cx-12}M{cx+12} {cy}H{cx+22}" stroke="{ACCENT_}" stroke-width="2"/></g>')
    s.raw(f'<circle cx="{cx}" cy="{cy}" r="3.5" fill="{ACCENT_}"/>')
    s.text(62, 60, title, "Space Grotesk", 700, 38, TEXT_, extra='letter-spacing="-.5"')
    s.text(64, 90, sub, "JetBrains Mono", 400, 14, MUTED_)
    tag = f"SECTOR {idx:02d}/{total:02d}"
    tw = measure(tag, "JetBrains Mono", 600, 13, 2)
    lx = round(62 + measure(title, "Space Grotesk", 700, 38, -.5) + 24)
    rx = round(1276 - tw - 16)
    s.raw(f'<line class="dash" x1="{lx}" y1="47" x2="{rx}" y2="47" stroke="{ACCENT_}" stroke-opacity=".55" stroke-width="2"/>')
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
        ".live{animation:blink 1.2s steps(1) infinite;}@keyframes blink{50%{opacity:.15}}"
        ".wave{stroke-dasharray:900;stroke-dashoffset:900;animation:draw 3s ease-in-out infinite;}"
        "@keyframes draw{0%{stroke-dashoffset:900}60%{stroke-dashoffset:0}100%{stroke-dashoffset:0;opacity:0}}"
    )
    panel(s, 0, 0, W, H, 16)
    brackets(s, 10, 10, W - 20, H - 20, L=18, op=.7)
    s.raw(f'<line x1="28" y1="66" x2="{W-28}" y2="66" stroke="{BORDER}"/>')
    s.raw(f'<circle class="live" cx="36" cy="42" r="5" fill="{RADAR}"/>')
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
    s.raw(f'<polyline class="wave" points="{pts}" stroke="{ACCENT}" stroke-width="2" fill="none"/>')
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
        ".scan{animation:scan 5s ease-in-out infinite;}"
        f"@keyframes scan{{0%{{transform:translateX(0);opacity:0}}10%{{opacity:1}}90%{{opacity:1}}100%{{transform:translateX({W-120}px);opacity:0}}}}"
        ".chip{animation:pop .45s ease-out both;}"
        "@keyframes pop{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}"
    )
    s.raw("<defs><linearGradient id='sc' x1='0' x2='1'>"
          f"<stop offset='0' stop-color='{ACCENT}' stop-opacity='0'/>"
          f"<stop offset='1' stop-color='{ACCENT}' stop-opacity='.12'/></linearGradient>"
          f"<clipPath id='cl'><rect x='1' y='1' width='{W-2}' height='{H-2}' rx='16'/></clipPath></defs>")
    panel(s, 0, 0, W, H, 16)
    s.raw(f'<g clip-path="url(#cl)"><rect class="scan" x="0" y="0" width="120" height="{H}" fill="url(#sc)"/>'
          f'<line class="scan" x1="120" y1="0" x2="120" y2="{H}" stroke="{ACCENT}" stroke-opacity=".35"/></g>')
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
    s.raw(f'<rect class="bar" x="{rx+24}" y="104" width="292" height="8" rx="4" fill="{ACCENT}"/>')
    s.style(f".bar{{transform-origin:{rx+24}px 108px;transform-box:view-box;animation:fill 2.2s cubic-bezier(.3,.7,.2,1) both}}"
            "@keyframes fill{from{transform:scaleX(0)}to{transform:scaleX(1)}}"
            ".ok{animation:pop .4s ease-out 2.2s both;}")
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
    s.style(
        ".pt{animation:fl 3s ease-in-out infinite;}"
        "@keyframes fl{0%,100%{transform:translate(0,0)}50%{transform:translate(var(--dx),var(--dy))}}"
        ".pk{animation:pk 2.4s linear infinite;opacity:0}"
        "@keyframes pk{0%{transform:translateX(0);opacity:0}10%{opacity:1}90%{opacity:1}100%{transform:translateX(240px);opacity:0}}"
        ".eq{transform-box:fill-box;transform-origin:bottom;animation:eq 1.1s ease-in-out infinite alternate;}"
        "@keyframes eq{from{transform:scaleY(.25)}to{transform:scaleY(1)}}"
    )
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
        s.raw(f'<circle class="pt" style="--dx:{dx:.1f}px;--dy:{dy:.1f}px;animation-delay:{-rnd.random()*3:.2f}s" '
              f'cx="{px:.1f}" cy="{py:.1f}" r="3" fill="{col}" fill-opacity=".8"/>')


def art_stream(s, ax, ay, aw, ah):
    cy = ay + ah / 2
    x0, x1 = ax + 40, ax + aw - 40
    for nx, lab in ((x0, "SERVER"), (x1, "CLIENT")):
        s.raw(f'<rect x="{nx-22}" y="{cy-22}" width="44" height="44" rx="8" fill="{SURFACE}" stroke="{ACCENT}" stroke-opacity=".7"/>')
        s.text(nx, cy + 44, lab, "JetBrains Mono", 400, 10, MUTED, anchor="middle", extra='letter-spacing="1.5"')
    s.raw(f'<line x1="{x0+26}" y1="{cy}" x2="{x1-26}" y2="{cy}" stroke="{BORDER}" stroke-width="2" stroke-dasharray="3 5"/>')
    for i in range(6):
        col = ACCENT if i % 3 else RADAR
        s.raw(f'<rect class="pk" style="animation-delay:{i*.4:.1f}s" x="{x0+20}" y="{cy-5}" width="14" height="10" rx="2" fill="{col}"/>')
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
        s.raw(f'<rect class="eq" style="animation-delay:{-rnd.random():.2f}s;animation-duration:{rnd.uniform(.7,1.4):.2f}s" '
              f'x="{ax+40+i*bw:.1f}" y="{base-h:.1f}" width="{bw-5:.1f}" height="{h:.1f}" rx="2" fill="{col}" fill-opacity=".85"/>')
    s.raw(f'<line x1="{ax+36}" y1="{base+1}" x2="{ax+aw-36}" y2="{base+1}" stroke="{BORDER}" stroke-width="2"/>')


# ── Sign-off ─────────────────────────────────────────────────────────
def signoff(name="signoff.svg", light=False):
    TEXT_, MUTED_, ACCENT_ = (("#1f2328", "#59636e", "#b86e00") if light else (TEXT, MUTED, ACCENT))
    W, H = 1280, 150
    s = Svg(W, H, "Thanks for stopping by — let's build something together.")
    s.style(".ping{transform-box:fill-box;transform-origin:center;animation:ping 2.2s ease-out infinite;}"
            "@keyframes ping{0%{transform:scale(.3);opacity:.9}100%{transform:scale(2.6);opacity:0}}")
    cx = W / 2
    s.raw(f'<circle class="ping" cx="{cx}" cy="34" r="14" stroke="{ACCENT_}" stroke-width="2"/>')
    s.raw(f'<circle class="ping" style="animation-delay:1.1s" cx="{cx}" cy="34" r="14" stroke="{ACCENT_}" stroke-width="2"/>')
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
    mission("mission-music.svg", 3, "SYSTEMS · OOP", "Music Library Manager",
            ["Object-oriented C++ application built around",
             "custom memory management and the Rule of Five."],
            ["C++", "OOP", "Memory mgmt"], art_eq)
