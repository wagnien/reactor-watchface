"""Draw all Reactor watch-face images as SVG and render them to PNG with Playwright.

Layer order on the watch (see gen_wff.py):
  bg      black, the static (dim) gear movement, unlit colours under every segment slot
  gears   rotating gears of the movement
  live    arcs/bars the watch draws (bezel seconds, battery, heart, rain, steps)
  plate   steel bezel, hour markers, frame ring and housings; segment slots are holes,
          and the centre is open so the movement shows
  then text, icons, hands
"""
import math, os, sys
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(ROOT, "app", "src", "main", "res")
OUT = f"{RES}/drawable-nodpi"
CHROMIUM = os.environ.get("CHROMIUM") or ("/opt/pw-browsers/chromium" if os.path.exists("/opt/pw-browsers/chromium") else None)
C = 225

# ---- shared geometry (gen_wff.py and make_preview.py import these) ----------
PIVOT = (225, 210)                          # hands turn here (above centre, like the reference)
BEZEL = (201, 221)                          # seconds ring radii
SKIP_SEGMENTS = {i % 60 for h in range(12) for i in (5 * h - 1, 5 * h)}  # under the hour markers
GAUGE = (225, 112, 43, 55, -78, 78, 20)     # battery: cx, cy, r0, r1, start, end, segments
HR_C, WX_C, RING = (100, 208), (350, 208), (40, 46)
TIME_BOX = (117, 234, 216, 76)              # octagon frame x, y, w, h
STEPS_BOX = (135, 313, 180, 41)
STEPS_BAR = (172, 341, 112, 8, 12)          # x, y, w, h, segments (slanted)
PILL = (147, 358, 156, 40)
GEARS = {  # name: (centre, radius, teeth, spokes, ring)  -- rotating ones
    "gear_ring": ((225, 210), 74, 48, 10, True),
    "gear_hub": ((221, 168), 17, 12, 5, False),
    "gear_left": ((141, 122), 31, 18, 6, False),
    "gear_right": ((309, 122), 31, 18, 6, False),
}
GREEN, GREEN_HI = "#3DFF6E", "#B8FFC9"
HANDS = {  # name: (w, h, pivot_y)
    "hand_hour": (26, 140, 120), "hand_minute": (22, 200, 182), "hand_second": (12, 232, 206),
}

def pol(cx, cy, r, deg):
    a = math.radians(deg - 90)
    return cx + r * math.cos(a), cy + r * math.sin(a)

def sector(cx, cy, r0, r1, a0, a1):
    x0, y0 = pol(cx, cy, r1, a0); x1, y1 = pol(cx, cy, r1, a1)
    x2, y2 = pol(cx, cy, r0, a1); x3, y3 = pol(cx, cy, r0, a0)
    big = 1 if (a1 - a0) > 180 else 0
    return (f"M{x0:.2f},{y0:.2f}A{r1},{r1} 0 {big} 1 {x1:.2f},{y1:.2f}"
            f"L{x2:.2f},{y2:.2f}A{r0},{r0} 0 {big} 0 {x3:.2f},{y3:.2f}Z")

def ring_path(cx, cy, r0, r1):
    return sector(cx, cy, r0, r1, 0, 359.99)

def octagon(x, y, w, h, c):
    return f"M{x+c},{y}H{x+w-c}L{x+w},{y+c}V{y+h-c}L{x+w-c},{y+h}H{x+c}L{x},{y+h-c}V{y+c}Z"

def steps_slot(i):
    x, y, w, h, n = STEPS_BAR
    sw = w / n; sl = 3
    x0 = x + i * sw + 1
    return f"M{x0+sl:.2f},{y}H{x0+sw-2+sl:.2f}L{x0+sw-2:.2f},{y+h}H{x0:.2f}Z"

def slot_paths():
    p = []
    for i in range(60):
        if i not in SKIP_SEGMENTS:
            p.append(sector(C, C, *BEZEL, i * 6 + 0.6, i * 6 + 5.4))
    cx, cy, r0, r1, a0, a1, n = GAUGE
    step = (a1 - a0) / n
    for i in range(n):
        p.append(sector(cx, cy, r0, r1, a0 + i * step + 1.0, a0 + (i + 1) * step - 1.0))
    for (cx, cy) in (HR_C, WX_C):
        for i in range(30):
            p.append(sector(cx, cy, *RING, i * 12 + 1.2, i * 12 + 10.8))
    for i in range(STEPS_BAR[4]):
        p.append(steps_slot(i))
    return p

DEFS = f"""
<linearGradient id="steel" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#f4f6f7"/><stop offset=".28" stop-color="#9aa2a5"/><stop offset=".5" stop-color="#e2e6e8"/><stop offset=".75" stop-color="#5d6467"/><stop offset="1" stop-color="#c3c9cb"/></linearGradient>
<linearGradient id="steelV" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#d9dee0"/><stop offset=".45" stop-color="#7b8386"/><stop offset=".55" stop-color="#5b6265"/><stop offset="1" stop-color="#a9b0b3"/></linearGradient>
<linearGradient id="frame" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#cdd3d6"/><stop offset=".3" stop-color="#7a8285"/><stop offset=".65" stop-color="#3a4043"/><stop offset="1" stop-color="#626a6d"/></linearGradient>
<linearGradient id="dark" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#2a2f31"/><stop offset=".5" stop-color="#121516"/><stop offset="1" stop-color="#202426"/></linearGradient>
<radialGradient id="bezelG" cx=".5" cy=".5" r=".5"><stop offset=".88" stop-color="#050606"/><stop offset=".97" stop-color="#1c2022"/><stop offset=".99" stop-color="#5c6467"/><stop offset="1" stop-color="#0d0f10"/></radialGradient>
<linearGradient id="unlit" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#7d8588"/><stop offset=".5" stop-color="#3b4245"/><stop offset="1" stop-color="#626a6d"/></linearGradient>
<linearGradient id="gearM" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#a2a9ac"/><stop offset=".4" stop-color="#454c4f"/><stop offset=".7" stop-color="#6c7477"/><stop offset="1" stop-color="#25292b"/></linearGradient>
<linearGradient id="gearD" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#3b4144"/><stop offset="1" stop-color="#1a1e20"/></linearGradient>
<filter id="glow" x="-60%" y="-60%" width="220%" height="220%"><feGaussianBlur stdDeviation="2.6" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
<filter id="bevel" x="-10%" y="-10%" width="120%" height="120%" color-interpolation-filters="sRGB">
  <feGaussianBlur in="SourceAlpha" stdDeviation="1.8" result="b"/>
  <feDiffuseLighting in="b" surfaceScale="6" diffuseConstant="1.2" lighting-color="#fff" result="d"><feDistantLight azimuth="235" elevation="42"/></feDiffuseLighting>
  <feComposite in="SourceGraphic" in2="d" operator="arithmetic" k1="1.35" k2="0" k3="0" k4="0" result="m"/>
  <feSpecularLighting in="b" surfaceScale="6" specularConstant=".95" specularExponent="22" lighting-color="#fff" result="s"><feDistantLight azimuth="235" elevation="42"/></feSpecularLighting>
  <feComposite in="s" in2="SourceAlpha" operator="in" result="s2"/>
  <feComposite in="m" in2="s2" operator="arithmetic" k1="0" k2="1" k3=".75" k4="0" result="o"/>
  <feComposite in="o" in2="SourceAlpha" operator="in"/></filter>
<filter id="bevelFine" x="-10%" y="-10%" width="120%" height="120%" color-interpolation-filters="sRGB">
  <feGaussianBlur in="SourceAlpha" stdDeviation=".9" result="b"/>
  <feDiffuseLighting in="b" surfaceScale="2.5" diffuseConstant="1.15" lighting-color="#fff" result="d"><feDistantLight azimuth="235" elevation="45"/></feDiffuseLighting>
  <feComposite in="SourceGraphic" in2="d" operator="arithmetic" k1="1.3" k2="0" k3="0" k4="0" result="m"/>
  <feSpecularLighting in="b" surfaceScale="2.5" specularConstant=".9" specularExponent="25" lighting-color="#fff" result="s"><feDistantLight azimuth="235" elevation="45"/></feSpecularLighting>
  <feComposite in="s" in2="SourceAlpha" operator="in" result="s2"/>
  <feComposite in="m" in2="s2" operator="arithmetic" k1="0" k2="1" k3=".8" k4="0" result="o"/>
  <feComposite in="o" in2="SourceAlpha" operator="in"/></filter>
<filter id="inset" x="0" y="0" width="100%" height="100%">
  <feFlood flood-color="#000"/><feComposite in2="SourceAlpha" operator="out"/>
  <feGaussianBlur stdDeviation="3.2"/><feOffset dx="1" dy="3" result="sh"/>
  <feComposite in="sh" in2="SourceAlpha" operator="in" result="sh2"/>
  <feMerge><feMergeNode in="SourceGraphic"/><feMergeNode in="sh2"/><feMergeNode in="sh2"/></feMerge></filter>
<linearGradient id="field" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#020303"/><stop offset=".6" stop-color="#0a0d0e"/><stop offset="1" stop-color="#151a1c"/></linearGradient>
<linearGradient id="segShade" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".38"/><stop offset=".35" stop-color="#fff" stop-opacity=".06"/><stop offset=".7" stop-color="#000" stop-opacity=".12"/><stop offset="1" stop-color="#000" stop-opacity=".5"/></linearGradient>
<radialGradient id="ao" cx=".5" cy=".5" r=".5"><stop offset=".78" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".85"/></radialGradient>
<radialGradient id="dome" cx=".38" cy=".32" r=".75"><stop offset="0" stop-color="#ffffff"/><stop offset=".25" stop-color="#c9cfd2"/><stop offset=".7" stop-color="#4c5457"/><stop offset="1" stop-color="#1c2022"/></radialGradient>
<linearGradient id="lumeG" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#1fd558"/><stop offset=".45" stop-color="#b6ffca"/><stop offset=".55" stop-color="#5dff8a"/><stop offset="1" stop-color="#15b347"/></linearGradient>
<linearGradient id="glass" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".16"/><stop offset=".45" stop-color="#fff" stop-opacity=".02"/><stop offset=".5" stop-color="#fff" stop-opacity="0"/></linearGradient>
<filter id="brushed" x="0" y="0" width="100%" height="100%" color-interpolation-filters="sRGB">
  <feTurbulence type="fractalNoise" baseFrequency=".004 .95" numOctaves="3" seed="11" result="t"/>
  <feColorMatrix in="t" type="matrix" values="0 0 0 0 .5  0 0 0 0 .5  0 0 0 0 .5  1.6 0 0 0 -.3" result="n0"/>
  <feColorMatrix in="t" type="saturate" values="0" result="g"/>
  <feComponentTransfer in="g" result="n"><feFuncR type="linear" slope="2.2" intercept="-.6"/><feFuncG type="linear" slope="2.2" intercept="-.6"/><feFuncB type="linear" slope="2.2" intercept="-.6"/></feComponentTransfer>
  <feBlend in="SourceGraphic" in2="n" mode="overlay" result="bl"/>
  <feComposite in="bl" in2="SourceGraphic" operator="arithmetic" k2=".55" k3=".45"/>
  <feComposite in2="SourceAlpha" operator="in"/></filter>
<filter id="softglow" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="3"/></filter>
<filter id="drop" x="-30%" y="-30%" width="160%" height="160%"><feDropShadow dx="0" dy="2" stdDeviation="2" flood-color="#000" flood-opacity=".9"/></filter>
<filter id="brush" x="0" y="0" width="100%" height="100%"><feTurbulence type="fractalNoise" baseFrequency="1.2 .015" numOctaves="2" seed="7"/><feColorMatrix values="0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  0 0 0 .09 0"/><feComposite in2="SourceGraphic" operator="in"/></filter>
"""

import random
def circular_brush(cx, cy, r0, r1, seed=1, strength=1.0):
    rnd = random.Random(seed); out = []
    r = r0
    while r < r1:
        v = rnd.randint(0, 255); a = rnd.uniform(.04, .16) * strength
        out.append(f'<circle cx="{cx}" cy="{cy}" r="{r:.2f}" fill="none" stroke="rgb({v},{v},{v})" stroke-opacity="{a:.3f}" stroke-width=".55"/>')
        r += rnd.uniform(.35, .7)
    return "".join(out)

def screw(x, y, r=4.2):
    return (f'<circle cx="{x}" cy="{y}" r="{r+1}" fill="#0b0d0e"/><circle cx="{x}" cy="{y}" r="{r}" fill="url(#steel)"/>'
            f'<path d="M{x-r*.65},{y}h{r*1.3}M{x},{y-r*.65}v{r*1.3}" stroke="#30373a" stroke-width="1.2" transform="rotate(30 {x} {y})"/>')

def bevel_shape(d, inner_d, glow=False):
    """Steel frame (outer path) with a black inner field."""
    g = f'<path d="{inner_d}" fill="none" stroke="{GREEN}" stroke-width="1.4" opacity=".75" filter="url(#glow)"/>' if glow else ""
    return (f'<path d="{d}" fill="#000" opacity="1" transform="translate(2 7)" filter="url(#softglow)"/>'
            f'<path d="{d}" fill="#000" opacity=".8" transform="translate(1 3)" filter="url(#softglow)"/>'
            f'<g filter="url(#bevel)"><path d="{d}" fill="url(#frame)" filter="url(#brushed)"/></g>'
            f'<path d="{inner_d}" fill="none" stroke="url(#frame)" stroke-width="5" filter="url(#bevelFine)"/>'
            f'<path d="{inner_d}" fill="#000" stroke="#000" stroke-width="2.4" opacity=".8"/>'
            f'<path d="{inner_d}" fill="url(#field)" filter="url(#inset)"/>'
            f'<path d="{inner_d}" fill="url(#glass)"/>{g}')

# ---- gears --------------------------------------------------------------------
def gear_svg(r, teeth, spokes, ring, fill="url(#gearM)", edge="#c7cdd0", hub=True):
    s = 2 * r + 8; c = s / 2
    ro, ri = r, r - max(3.2, r * 0.09)
    pts = []
    for i in range(teeth):
        a = 360 / teeth
        for frac, rr in ((0, ri), (.2, ro), (.5, ro), (.7, ri)):
            pts.append(pol(c, c, rr, (i + frac) * a))
    d = "M" + "L".join(f"{x:.2f},{y:.2f}" for x, y in pts) + "Z"
    rim_in = ri - (r * 0.14 if ring else r * 0.2)
    hub_r = r * (0.18 if ring else 0.3)
    cut = ""
    for k in range(spokes):
        a0 = k * 360 / spokes + (360 / spokes) * (0.12 if ring else 0.2)
        a1 = (k + 1) * 360 / spokes - (360 / spokes) * (0.12 if ring else 0.2)
        cut += f'<path d="{sector(c, c, hub_r + 3, rim_in, a0, a1)}" fill="#000"/>'
    mid = f'<circle cx="{c}" cy="{c}" r="{(rim_in+hub_r)/2:.1f}" fill="none" stroke="{fill}" stroke-width="{max(2, r*0.06):.1f}"/>' if ring else ""
    out = (f'<mask id="gm{r}" maskUnits="userSpaceOnUse" x="0" y="0" width="{s}" height="{s}"><rect width="{s}" height="{s}" fill="#fff"/>{cut}</mask>'
           f'<circle cx="{c}" cy="{c}" r="{r-1}" fill="#000" opacity=".55" filter="url(#softglow)"/>'
           f'<g mask="url(#gm{r})" filter="url(#{'bevel' if r > 40 else 'bevelFine'})"><path d="{d}" fill="{fill}" stroke="{edge}" stroke-opacity=".6" stroke-width=".7"/>'
           f'<circle cx="{c}" cy="{c}" r="{rim_in}" fill="none" stroke="#0e1112" stroke-width="1.6"/></g>{mid}')
    if hub:
        out += (f'<circle cx="{c}" cy="{c}" r="{hub_r+1.5}" fill="#111415"/><circle cx="{c}" cy="{c}" r="{hub_r}" fill="url(#dome)" opacity=".85"/>'
                f'<circle cx="{c}" cy="{c}" r="{hub_r*0.4}" fill="#0b0d0e" stroke="{edge}" stroke-opacity=".5"/>')
    return out

def placed_gear(cx, cy, r, teeth, spokes, ring, fill, edge, rot=0):
    s = 2 * r + 8
    return (f'<g transform="translate({cx - s/2} {cy - s/2}) rotate({rot} {s/2} {s/2})">'
            + gear_svg(r, teeth, spokes, ring, fill, edge) + '</g>')

def movement_static():
    """Dim, non-moving parts of the movement seen through the open centre."""
    g = [
        placed_gear(225, 210, 118, 64, 12, True, "url(#gearD)", "#596164", 4),
        placed_gear(120, 300, 44, 24, 6, False, "url(#gearD)", "#596164", 10),
        placed_gear(330, 300, 44, 24, 6, False, "url(#gearD)", "#596164", 0),
        placed_gear(170, 160, 24, 14, 5, False, "url(#gearD)", "#596164", 12),
        placed_gear(282, 162, 22, 13, 5, False, "url(#gearD)", "#596164", 3),
    ]
    rings = "".join(f'<circle cx="{PIVOT[0]}" cy="{PIVOT[1]}" r="{r}" fill="none" stroke="#2c3234" stroke-width="{w}"/>' for r, w in ((92, 3), (100, 1.5), (60, 2)))
    bridges = (f'<path d="M140,150 L195,120 L205,140 L150,172Z M310,150 L255,120 L245,140 L300,172Z" fill="url(#dark)" stroke="#4a5255" stroke-width=".8"/>')
    ao = f'<circle cx="{PIVOT[0]}" cy="{PIVOT[1]}" r="160" fill="url(#ao)"/>'
    jewels = "".join(f'<circle cx="{x}" cy="{y}" r="3.2" fill="#7a0f1a" stroke="#c9cfd2" stroke-width="1.2"/><circle cx="{x-1}" cy="{y-1}" r="1" fill="#ff8a95"/>' for x, y in ((170, 160), (282, 162), (120, 300), (330, 300)))
    return (f'<g filter="url(#bevelFine)">{"".join(g)}</g>' + rings
            + f'<g filter="url(#bevel)"><g filter="url(#brushed)">{bridges}</g></g>' + jewels + ao)

# ---- big layers ------------------------------------------------------------------
def background():
    cx, cy, r0, r1, a0, a1, _ = GAUGE
    x, y, w, h, _ = STEPS_BAR
    return (f'<circle cx="{C}" cy="{C}" r="225" fill="#000"/>'
            + movement_static()
            + f'<path d="{ring_path(C, C, BEZEL[0]-2, BEZEL[1]+2)}" fill="url(#unlit)"/>'
            + f'<path d="{sector(cx, cy, r0-2, r1+2, a0-2, a1+2)}" fill="#163a22"/>'
            + f'<path d="{ring_path(*HR_C, RING[0]-2, RING[1]+2)}" fill="#3a0d10"/>'
            + f'<path d="{ring_path(*WX_C, RING[0]-2, RING[1]+2)}" fill="#163a22"/>'
            + f'<rect x="{x-2}" y="{y-2}" width="{w+8}" height="{h+4}" fill="#163a22"/>')

def hour_markers(ambient=False):
    out = []
    for hh in range(12):
        deg = hh * 30
        if hh in (0, 6):
            # glowing triangle set into the bezel, steel frame around it
            t = pol(C, C, BEZEL[0] + 2, deg); b1 = pol(C, C, BEZEL[1] + 1, deg - 3.4); b2 = pol(C, C, BEZEL[1] + 1, deg + 3.4)
            fr = [pol(C, C, BEZEL[0] - 4, deg), pol(C, C, BEZEL[1] + 3, deg - 5.4), pol(C, C, BEZEL[1] + 3, deg + 5.4)]
            tri = f"M{t[0]:.1f},{t[1]:.1f}L{b1[0]:.1f},{b1[1]:.1f}L{b2[0]:.1f},{b2[1]:.1f}Z"
            frm = "M" + "L".join(f"{x:.1f},{y:.1f}" for x, y in fr) + "Z"
            if not ambient:
                out.append(f'<path d="{frm}" fill="url(#frame)" filter="url(#bevelFine)"/>')
            out.append(f'<path d="{tri}" fill="{GREEN}" opacity="{.6 if ambient else 1}" filter="url(#glow)"/>')
            if not ambient:
                out.append(f'<path d="{tri}" fill="{GREEN_HI}" opacity=".45" transform="translate(0 0)"/>')
            continue
        r0, r1, w0, w1 = BEZEL[0] + 1, BEZEL[1] - 1, 2.6, 3.4   # half-widths in degrees-ish (converted below)
        a = [pol(C, C, r0, deg - w0 * 180 / (math.pi * r0) * 2.2), pol(C, C, r1, deg - w1 * 180 / (math.pi * r1) * 2.2),
             pol(C, C, r1, deg + w1 * 180 / (math.pi * r1) * 2.2), pol(C, C, r0, deg + w0 * 180 / (math.pi * r0) * 2.2)]
        d = "M" + "L".join(f"{x:.1f},{y:.1f}" for x, y in a) + "Z"
        if not ambient:
            o = [pol(C, C, r0 - 3, deg - 2.0), pol(C, C, r1 + 2, deg - 2.6), pol(C, C, r1 + 2, deg + 2.6), pol(C, C, r0 - 3, deg + 2.0)]
            out.append('<path d="M' + "L".join(f"{x:.1f},{y:.1f}" for x, y in o) + 'Z" fill="url(#frame)" filter="url(#bevelFine)"/>')
        out.append(f'<path d="{d}" fill="{GREEN}" opacity="{.6 if ambient else 1}" filter="url(#glow)"/>')
        if not ambient:
            out.append(f'<path d="{d}" fill="{GREEN_HI}" opacity=".25"/>')
    return "".join(out)

def minute_dashes():
    out = []
    for m in range(60):
        if m % 5 == 0:
            continue
        x0, y0 = pol(C, C, 168, m * 6); x1, y1 = pol(C, C, 177, m * 6)
        out.append(f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}" stroke="{GREEN}" stroke-width="2.4" stroke-linecap="round" opacity=".85"/>')
    return f'<g filter="url(#glow)">{"".join(out)}</g>'

def housings():
    cx, cy, r0, r1, a0, a1, _ = GAUGE
    # battery dome
    R = r1 + 13
    p0 = pol(cx, cy, R, -92); p1 = pol(cx, cy, R, 92)
    dome = f"M{p0[0]-6:.1f},{cy+16}L{p0[0]:.1f},{p0[1]:.1f}A{R},{R} 0 0 1 {p1[0]:.1f},{p1[1]:.1f}L{p1[0]+6:.1f},{cy+16}Z"
    Ri = r1 + 7
    q0 = pol(cx, cy, Ri, -92); q1 = pol(cx, cy, Ri, 92)
    dome_in = f"M{q0[0]-3:.1f},{cy+11}L{q0[0]:.1f},{q0[1]:.1f}A{Ri},{Ri} 0 0 1 {q1[0]:.1f},{q1[1]:.1f}L{q1[0]+3:.1f},{cy+11}Z"
    out = [bevel_shape(dome, dome_in)]
    # heart / weather circles
    for (x, y) in (HR_C, WX_C):
        o, i = RING[1] + 9, RING[1] + 4
        out.append(bevel_shape(f"M{x-o},{y}a{o},{o} 0 1 0 {2*o},0a{o},{o} 0 1 0 {-2*o},0Z",
                               f"M{x-i},{y}a{i},{i} 0 1 0 {2*i},0a{i},{i} 0 1 0 {-2*i},0Z"))
    # brackets joining the housings (X-shaped arms like the reference)
    br = ("M132,246 L150,234 L117,234 L104,252Z M318,246 L300,234 L333,234 L346,252Z"
          "M150,310 L172,292 L135,300 L120,322Z M300,310 L278,292 L315,300 L330,322Z")
    out.append(f'<path d="{br}" fill="url(#frame)" stroke="#9aa2a5" stroke-opacity=".35" stroke-width=".8"/>')
    # time octagon
    x, y, w, h = TIME_BOX
    out.append(bevel_shape(octagon(x, y, w, h, 18), octagon(x + 7, y + 6, w - 14, h - 12, 13), glow=True))
    out.append(f'<path d="M{x+40},{y+50}H{x+w-40}" stroke="#2b3a30" stroke-width="1"/>')
    # steps hexagon
    x, y, w, h = STEPS_BOX
    out.append(bevel_shape(octagon(x, y, w, h, 16), octagon(x + 6, y + 5, w - 12, h - 10, 12), glow=True))
    # sun pill
    x, y, w, h = PILL
    out.append(bevel_shape(f"M{x+h/2},{y}H{x+w-h/2}A{h/2},{h/2} 0 0 1 {x+w-h/2},{y+h}H{x+h/2}A{h/2},{h/2} 0 0 1 {x+h/2},{y}Z",
                           f"M{x+h/2},{y+4}H{x+w-h/2}A{h/2-4},{h/2-4} 0 0 1 {x+w-h/2},{y+h-4}H{x+h/2}A{h/2-4},{h/2-4} 0 0 1 {x+h/2},{y+4}Z"))
    out.append(f'<line x1="{x+w/2}" y1="{y+9}" x2="{x+w/2}" y2="{y+h-9}" stroke="#7d868a" stroke-width="1.2"/>')
    out += [screw(118, 98), screw(332, 98), screw(64, 290), screw(386, 290), screw(160, 70), screw(290, 70)]
    return "".join(out)

def slot_shading():
    """Semi-transparent light/shadow inside every slot, so lit and unlit blocks both look raised."""
    sh = "".join(f'<path d="{d}" fill="url(#segShade)"/>' for d in slot_paths())
    edge = "".join(f'<path d="{d}" fill="none" stroke="#000" stroke-opacity=".55" stroke-width=".9"/>' for d in slot_paths())
    return sh + edge

def plate():
    holes = "".join(f'<path d="{d}" fill="#000"/>' for d in slot_paths())
    body = (
        f'<path d="{ring_path(C, C, 163, 225)}" fill="url(#bezelG)" filter="url(#bevel)"/>'
        + circular_brush(C, C, 200, 225, seed=3, strength=1.3)
        + f'<path d="{ring_path(C, C, 163, 200)}" fill="url(#dark)"/>'
        + circular_brush(C, C, 164, 200, seed=5, strength=.9)
        + f'<path d="{ring_path(C, C, 222, 225)}" fill="none" stroke="#c9cfd2" stroke-opacity=".45" stroke-width="1"/>'
        + f'<path d="{ring_path(C, C, 163, 200)}" fill="#fff" filter="url(#brush)" opacity=".35"/>'
        f'<circle cx="{C}" cy="{C}" r="200" fill="none" stroke="#8a9295" stroke-width="1.2"/>'
        # steel frame ring around the open movement
        f'<path d="{ring_path(C, C, 118, 152)}" fill="url(#ao)" transform="translate(0 0)"/>'
        f'<path d="{ring_path(C, C, 152, 164)}" fill="url(#frame)" filter="url(#bevel)"/>'
        + circular_brush(C, C, 152.5, 163.5, seed=9, strength=1.4)
        + f'<path d="{ring_path(C, C, 140, 152)}" fill="url(#ao)"/>'
        f'<circle cx="{C}" cy="{C}" r="152" fill="none" stroke="#0a0c0d" stroke-width="1.5"/>'
        + "".join(screw(*pol(C, C, 158, a), 3.6) for a in (22, 68, 112, 158, 202, 248, 292, 338))
        + minute_dashes() + housings()
    )
    return (f'<mask id="m" maskUnits="userSpaceOnUse" x="0" y="0" width="450" height="450">'
            f'<rect width="450" height="450" fill="#fff"/>{holes}</mask>'
            f'<g mask="url(#m)">{body}</g>' + slot_shading() + hour_markers())

# ---- hands -------------------------------------------------------------------------
def blade(w, h, py, half, lume_len, ambient):
    c = w / 2
    outer = f"M{c},2L{c+half},{16}L{c+half-1.5},{py-22}L{c+3.5},{py-2}L{c-3.5},{py-2}L{c-half+1.5},{py-22}L{c-half},{16}Z"
    lume = f"M{c},14L{c+half-6},{24}L{c+half-6.5},{20+lume_len}L{c-half+6.5},{20+lume_len}L{c-half+6},{24}Z"
    if ambient:
        return (f'<path d="{outer}" fill="#000" stroke="#cfd5d7" stroke-width="1.5"/>'
                f'<path d="{lume}" fill="none" stroke="{GREEN}" stroke-width="1.3"/>')
    left = f"M{c},2L{c-half},{16}L{c-half+1.5},{py-22}L{c-3.5},{py-2}L{c},{py-2}Z"
    right = f"M{c},2L{c+half},{16}L{c+half-1.5},{py-22}L{c+3.5},{py-2}L{c},{py-2}Z"
    return (f'<path d="{outer}" fill="#000" opacity=".9" transform="translate(2.5 5)" filter="url(#softglow)"/>'
            f'<g filter="url(#bevelFine)"><path d="{outer}" fill="#5d6568"/>'
            f'<g filter="url(#brushed)"><path d="{left}" fill="url(#steelV)"/><path d="{right}" fill="#7a8285"/></g>'
            f'<path d="{right}" fill="#000" opacity=".25"/></g>'
            f'<path d="M{c},3L{c},{py-4}" stroke="#ffffff" stroke-opacity=".7" stroke-width=".6"/>'
            f'<path d="M{c},{18+lume_len}L{c},{py-12}" stroke="#20262a" stroke-width="2.2" stroke-linecap="round"/>'
            f'<path d="{lume}" fill="{GREEN}" filter="url(#glow)"/><path d="{lume}" fill="url(#lumeG)"/><path d="M{c-half+5},{30+lume_len}L{c+half-5},{30+lume_len}L{c+3},{py-30}L{c-3},{py-30}Z" fill="#14181a" opacity=".85"/>')

def second_hand():
    w, h, py = HANDS["hand_second"]; c = w / 2
    red = "#FF2E3C"
    return (f'<g filter="url(#glow)"><path d="M{c-0.8},2H{c+0.8}L{c+1.4},{h-4}H{c-1.4}Z" fill="{red}"/>'
            f'<circle cx="{c}" cy="{py}" r="4.5" fill="{red}"/></g>'
            f'<path d="M{c},4V{py-8}" stroke="#ffb3b8" stroke-width=".6" opacity=".8"/>')

def cap():
    return (f'<circle cx="13" cy="13" r="12" fill="url(#dome)" stroke="#1c2123" stroke-width="1"/>'
            f'<circle cx="13" cy="13" r="7" fill="#0d1011" stroke="#b9c0c3" stroke-width="1.2"/>'
            f'<path d="M7.5,9.5A7,7 0 0 1 13,6" stroke="#fff" stroke-width="1.2" fill="none" opacity=".8"/>'
            f'<circle cx="13" cy="13" r="3.2" fill="#FF2E3C" filter="url(#glow)"/>')  # matches the red second hand

# ---- icons ---------------------------------------------------------------------------
def heart():
    return (f'<path d="M15 26C5.5 19 2 14 2 9 2 5 5 2 8.7 2c2.6 0 4.8 1.4 6.3 3.6C16.5 3.4 18.7 2 21.3 2 25 2 28 5 28 9c0 5-3.5 10-13 17Z" fill="#F0222E"/>'
            f'<path d="M5 6.5C6 4.5 8 3.8 10 4.6" stroke="#ff9aa0" stroke-width="1.6" fill="none" stroke-linecap="round"/>'
            f'<path d="M4 12.5h6.5l2-4.5 3.2 8.5 2.2-4h8" fill="none" stroke="#fff" stroke-width="1.7" stroke-linejoin="round"/>')

def footprints():
    f = lambda dx, dy, flip: (f'<g transform="translate({dx} {dy}) scale({flip} 1)"><ellipse cx="0" cy="6.5" rx="3.6" ry="6.5"/>'
                              f'<ellipse cx="0.4" cy="15.6" rx="2.8" ry="2.6"/></g>')
    return f'<g fill="{GREEN}" filter="url(#glow)">' + f(6, 2, 1) + f(16, 6, -1) + '</g>'

def battery():
    return (f'<rect x="1.5" y="1.5" width="25" height="14" rx="3" fill="none" stroke="#fff" stroke-width="2"/>'
            f'<rect x="27.5" y="5.5" width="3" height="6" rx="1" fill="#fff"/>'
            f'<rect x="4.5" y="4.5" width="15" height="8" rx="1.3" fill="{GREEN}" filter="url(#glow)"/>')

SUN_C, SUN_E, CLOUD_C, RAIN_C, MOON_C = "#FFC72C", "#FF9A1F", "#EEF3F6", "#5BC8FF", "#E8EEF5"
def _sun(cx, cy, r):
    rays = "".join(f'<line x1="{pol(cx,cy,r+3,a)[0]:.1f}" y1="{pol(cx,cy,r+3,a)[1]:.1f}" x2="{pol(cx,cy,r+7,a)[0]:.1f}" y2="{pol(cx,cy,r+7,a)[1]:.1f}" stroke="{SUN_C}" stroke-width="2.4" stroke-linecap="round"/>' for a in range(0, 360, 45))
    return (f'<radialGradient id="sunG" cx=".4" cy=".35" r=".7"><stop offset="0" stop-color="#FFF3A0"/><stop offset=".6" stop-color="{SUN_C}"/><stop offset="1" stop-color="{SUN_E}"/></radialGradient>'
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="url(#sunG)"/>' + rays)
def _moon(cx, cy, r):
    return f'<path d="M{cx+r*0.35},{cy-r} A{r},{r} 0 1 0 {cx+r},{cy+r*0.3} A{r*0.8},{r*0.8} 0 0 1 {cx+r*0.35},{cy-r}Z" fill="{MOON_C}"/>'
def _cloud(dx=0, dy=0, col=CLOUD_C, s=1.0):
    return (f'<linearGradient id="cl{abs(hash(col))%999}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="{col}"/></linearGradient>'
            f'<g transform="translate({dx} {dy}) scale({s})"><path d="M9 30h21a7 7 0 0 0 0-14 9.5 9.5 0 0 0-18.3 2.2A6 6 0 0 0 9 30Z" fill="{"#9fb3c2" if col==CLOUD_C else col}"/>'
            f'<path d="M9 29h21a6.3 6.3 0 0 0 0-12.6 9 9 0 0 0-17.4 2.2A5.5 5.5 0 0 0 9 29Z" fill="{col}"/></g>')
WEATHER = {
    "wx_sun": _sun(20, 20, 8.5), "wx_moon": _moon(19, 20, 11),
    "wx_pc_day": _sun(24, 13, 7.5) + _cloud(-2, 6, s=.95), "wx_pc_night": _moon(24, 12, 8) + _cloud(-2, 6, s=.95),
    "wx_cloud": _cloud(4, 0, "#aeb9bf", .85) + _cloud(-1, 6),
    "wx_rain": _cloud(0, -3) + "".join(f'<line x1="{x}" y1="30" x2="{x-3}" y2="37" stroke="{RAIN_C}" stroke-width="2.2" stroke-linecap="round"/>' for x in (14, 21, 28)),
    "wx_storm": _cloud(0, -4, "#b7c2c8") + f'<path d="M21 25l-6 8h5l-3 6 8-9h-5l3-5z" fill="{SUN_C}"/>',
    "wx_snow": _cloud(0, -4) + "".join(f'<circle cx="{x}" cy="{y}" r="1.9" fill="#fff"/>' for x, y in ((13, 31), (20, 35), (27, 31), (17, 38), (24, 38))),
    "wx_fog": _cloud(0, -6) + "".join(f'<line x1="{x0}" y1="{y}" x2="{x1}" y2="{y}" stroke="#b7c2c8" stroke-width="2.4" stroke-linecap="round"/>' for x0, x1, y in ((7, 33, 30), (11, 29, 35))),
    "wx_wind": "".join(f'<path d="{d}" fill="none" stroke="{CLOUD_C}" stroke-width="2.6" stroke-linecap="round"/>' for d in ("M5 15h20a4.5 4.5 0 1 0-4.5-4.5", "M5 22h27a4.5 4.5 0 1 1-4.5 4.5", "M5 29h14")),
    "wx_none": _cloud(0, 0, "#6b777b") + '<text x="20" y="27" font-family="sans-serif" font-size="12" font-weight="700" fill="#0b0f0e" text-anchor="middle">?</text>',
}

def background_ambient():
    return f'<circle cx="{C}" cy="{C}" r="225" fill="#000"/>' + hour_markers(ambient=True)

def build_assets():
    a = {
        "bg": (450, 450, background()), "plate": (450, 450, plate()), "bg_aod": (450, 450, background_ambient()),
        "cap": (26, 26, cap()), "hand_second": (*HANDS["hand_second"][:2], second_hand()),
        "ic_heart": (30, 28, heart()), "ic_steps": (22, 22, footprints()), "ic_battery": (32, 17, battery()),
    }
    for nm, (cen, r, t, sp, ring) in GEARS.items():
        s = 2 * r + 8
        a[nm] = (s, s, gear_svg(r, t, sp, ring))
    for nm, half, lume in (("hand_hour", 12, 34), ("hand_minute", 10, 52)):
        w, h, py = HANDS[nm]
        a[nm] = (w, h, blade(w, h, py, half, lume, False))
        a[nm + "_aod"] = (w, h, blade(w, h, py, half, lume, True))
    for nm, body in WEATHER.items():
        a[nm] = (40, 40, body)
    return a

def render(names=None):
    assets = build_assets()
    os.makedirs(OUT, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROMIUM)
        pg = b.new_page(device_scale_factor=1)
        for name, (w, h, body) in assets.items():
            if names and name not in names:
                continue
            html = (f"<html><head><style>html,body{{margin:0;background:transparent}}</style></head>"
                    f"<body><svg xmlns='http://www.w3.org/2000/svg' width='{w}' height='{h}' viewBox='0 0 {w} {h}'><defs>{DEFS}</defs>{body}</svg></body></html>")
            pg.set_viewport_size({"width": w, "height": h})
            pg.set_content(html)
            pg.wait_for_timeout(80)
            pg.screenshot(path=f"{OUT}/{name}.png", omit_background=True, clip={"x": 0, "y": 0, "width": w, "height": h})
        b.close()
    print("rendered", len(names) if names else len(assets), "images")

if __name__ == "__main__":
    render(sys.argv[1:] or None)
