#!/usr/bin/env python3
"""Draws a GitHub contribution calendar as an animated 53x7 LED panel.

A scan line sweeps across the year; every day with contributions lights up as
it passes, and a weekly signal trace is drawn underneath. Output is one
self-contained SVG, so GitHub can show it with an <img> tag.

    python3 scripts/led.py --user Its-Karo --out dist/activity-led.svg
    python3 scripts/led.py --sample --out preview.svg      # fake data, for design checks
"""
import argparse, datetime as dt, html, math, os, random, re, sys, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
PALETTES = {
    "ember": dict(BG="#16120e", CARD="#221b15", ST="#3b3025", TX="#f6ead4", MU="#b3a187", DIM="#7d6a52", P="#ff7a30", S1="#ff5d57", S2="#f3b53f", HAND="#ff9150", CHIP="#2c231b"),
    "plum": dict(BG="#150f1f", CARD="#1f1730", ST="#35294d", TX="#f4ecff", MU="#b3a5cc", DIM="#6e5f8a", P="#ff4f9a", S1="#ff9a3d", S2="#8f7bff", HAND="#ff7fb5", CHIP="#2a2040"),
    "indigo": dict(BG="#0d1226", CARD="#151c38", ST="#2a3566", TX="#eaf0ff", MU="#9fb0dd", DIM="#566291", P="#6c8cff", S1="#ff7a7a", S2="#ffd166", HAND="#ffd166", CHIP="#1c2547"),
    "signal": dict(BG="#0c0c0d", CARD="#161617", ST="#2e2e30", TX="#f5f5f2", MU="#a3a39c", DIM="#5c5c58", P="#ffd400", S1="#ff5a36", S2="#35e0ff", HAND="#ffd400", CHIP="#232324"),
    "paper": dict(BG="#f2f3f7", CARD="#ffffff", ST="#d5d9e6", TX="#14172a", MU="#5a617c", DIM="#9aa1b5", P="#5b5bf0", S1="#ff5a4f", S2="#f2a31b", HAND="#e8472f", CHIP="#e4e7f0"),
    "ice": dict(BG="#121417", CARD="#1a1d22", ST="#2d323a", TX="#eef2f6", MU="#9aa5b3", DIM="#566070", P="#8fd3ff", S1="#ff8fb1", S2="#b8f26a", HAND="#8fd3ff", CHIP="#232830"),
    "sy_red": dict(BG="#0d0b0b", CARD="#181515", ST="#352d2d", TX="#f6f3f1", MU="#a89f9c", DIM="#645a57", P="#ffd400", S1="#ff3b30", S2="#ffffff", HAND="#ffd400", CHIP="#251f1f"),
    "wine": dict(BG="#1a0d12", CARD="#26141b", ST="#43232f", TX="#fbeed6", MU="#c9a99a", DIM="#7d5a55", P="#e8b24a", S1="#e0556b", S2="#f08a4b", HAND="#f0b95e", CHIP="#33191f"),
}
PALETTE = "sy_red"

W, H = 1280, 400
PERIOD = 11.0      # seconds per loop
SWEEP = 7.0        # seconds the scan line takes to cross the panel
START = 0.6        # seconds before the scan starts


def fetch(user):
    url = f"https://github.com/users/{user}/contributions"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (profile-readme)"})
    page = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
    cells = {}
    for m in re.finditer(r'<td[^>]*?data-date="(\d{4}-\d{2}-\d{2})"[^>]*?id="([^"]+)"[^>]*?data-level="(\d)"', page):
        cells[m.group(2)] = [m.group(1), int(m.group(3)), None]
    for m in re.finditer(r'<td[^>]*?id="([^"]+)"[^>]*?data-date="(\d{4}-\d{2}-\d{2})"[^>]*?data-level="(\d)"', page):
        cells[m.group(1)] = [m.group(2), int(m.group(3)), None]
    for m in re.finditer(r'<tool-tip[^>]*?for="([^"]+)"[^>]*>([^<]*)</tool-tip>', page):
        cid, txt = m.group(1), m.group(2)
        if cid in cells:
            n = re.match(r"\s*(\d+)\s+contribution", txt)
            cells[cid][2] = int(n.group(1)) if n else 0
    days = sorted((d, lvl, cnt if cnt is not None else {0: 0, 1: 1, 2: 4, 3: 8, 4: 14}[lvl]) for d, lvl, cnt in cells.values())
    if not days:
        raise SystemExit("no contribution data found")
    return days


def sample():
    rnd = random.Random(7)
    end = dt.date.today()
    start = end - dt.timedelta(days=364)
    days = []
    d = start
    while d <= end:
        busy = 0.35 + 0.3 * math.sin(d.toordinal() / 23.0) + (0.25 if d.weekday() < 5 else -0.15)
        if rnd.random() < max(0.05, busy * 0.8):
            n = max(1, int(rnd.expovariate(1 / 4.5) + (3 if rnd.random() < 0.15 else 0)))
        else:
            n = 0
        days.append((d.isoformat(), 0, n))
        d += dt.timedelta(days=1)
    top = max(n for _, _, n in days) or 1
    out = []
    for d, _, n in days:
        lvl = 0 if n == 0 else 1 if n <= top * 0.25 else 2 if n <= top * 0.5 else 3 if n <= top * 0.75 else 4
        out.append((d, lvl, n))
    return out


def streaks(days):
    best = cur = 0
    for _, _, n in days:
        cur = cur + 1 if n else 0
        best = max(best, cur)
    return best


def build(days, pal, show_sample=False):
    p = PALETTES[pal]
    fonts = open(os.path.join(HERE, "led_fonts.css")).read() if os.path.exists(os.path.join(HERE, "led_fonts.css")) else ""
    dates = [dt.date.fromisoformat(d) for d, _, _ in days]
    first = dates[0]
    # column = week starting Sunday
    start_sun = first - dt.timedelta(days=(first.weekday() + 1) % 7)
    cols = (dates[-1] - start_sun).days // 7 + 1
    x0, y0, pitch = 84, 138, (W - 84 - 40) / max(cols, 53)
    size = pitch * 0.78
    total = sum(n for _, _, n in days)
    best = streaks(days)
    peak = max(n for _, _, n in days)
    out = []
    out.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Contribution calendar for the last year, shown as an LED panel. {total} contributions, longest streak {best} days.">')
    css = fonts + f"""
.ledp{{fill:{p['P']}}}
.cell{{opacity:var(--o);transform-box:fill-box;transform-origin:center;animation:ping {PERIOD}s linear infinite;animation-delay:var(--d)}}
@keyframes ping{{0%{{opacity:var(--o);transform:scale(1)}}1%{{opacity:1;transform:scale(1.3)}}9%{{opacity:var(--o);transform:scale(1)}}100%{{opacity:var(--o);transform:scale(1)}}}}
.beam{{animation:sweep {PERIOD}s linear infinite;opacity:0}}
@keyframes sweep{{0%,{START/PERIOD*100:.2f}%{{transform:translateX(0);opacity:0}}{START/PERIOD*100+1.5:.2f}%{{opacity:1}}{(START+SWEEP)/PERIOD*100:.2f}%{{transform:translateX({(cols*pitch):.1f}px);opacity:1}}{(START+SWEEP)/PERIOD*100+2:.2f}%,100%{{transform:translateX({(cols*pitch):.1f}px);opacity:0}}}}
.trace{{stroke-dasharray:1;stroke-dashoffset:1;animation:draw {PERIOD}s linear infinite}}
@keyframes draw{{0%,{START/PERIOD*100:.2f}%{{stroke-dashoffset:1;opacity:1}}{(START+SWEEP)/PERIOD*100:.2f}%{{stroke-dashoffset:0;opacity:1}}93%{{stroke-dashoffset:0;opacity:1}}100%{{stroke-dashoffset:0;opacity:0}}}}
.now{{animation:blink 1.2s steps(1) infinite}}
@keyframes blink{{0%{{opacity:1}}50%{{opacity:.25}}100%{{opacity:1}}}}
@media (prefers-reduced-motion:reduce){{.cell,.beam,.trace,.now{{animation:none}}.beam{{display:none}}.trace{{stroke-dashoffset:0}}}}
"""
    out.append(f'<defs><style>{css}</style>'
               f'<pattern id="dots" width="24" height="24" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1.3" fill="{p["DIM"]}" fill-opacity=".38"/></pattern>'
               f'<clipPath id="cv"><rect width="{W}" height="{H}" rx="22"/></clipPath>'
               f'<linearGradient id="bm" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{p["P"]}" stop-opacity="0"/><stop offset="1" stop-color="{p["P"]}" stop-opacity=".55"/></linearGradient>'
               f'<filter id="gl" x="-60%" y="-60%" width="220%" height="220%"><feGaussianBlur stdDeviation="3.2"/></filter></defs>')
    out.append(f'<g clip-path="url(#cv)"><rect width="{W}" height="{H}" fill="{p["BG"]}"/><rect width="{W}" height="{H}" fill="url(#dots)"/></g>')
    out.append(f'<rect x=".5" y=".5" width="{W-1}" height="{H-1}" rx="21.5" fill="none" stroke="{p["CHIP"]}"/>')
    out.append(f'<text x="40" y="70" font-family="S6, ui-sans-serif, system-ui, sans-serif" font-size="44" font-weight="600" letter-spacing="-0.8" fill="{p["TX"]}">Activity</text>')
    out.append(f'<text x="40" y="100" font-family="M4, ui-monospace, Menlo, Consolas, monospace" font-size="16" fill="{p["MU"]}">one LED per day, the last 12 months, including private work</text>')
    out.append(f'<text x="{W-40}" y="62" text-anchor="end" font-family="M5, ui-monospace, Menlo, Consolas, monospace" font-size="20" fill="{p["TX"]}">{total:,} contributions</text>')
    out.append(f'<text x="{W-40}" y="90" text-anchor="end" font-family="M4, ui-monospace, Menlo, Consolas, monospace" font-size="16" fill="{p["MU"]}">longest streak {best} days · busiest day {peak}</text>')
    # month labels + weekday labels (silkscreen)
    seen = set()
    for i, d in enumerate(dates):
        col = (d - start_sun).days // 7
        if d.day <= 7 and d.weekday() == 6 and (d.month, d.year) not in seen or (i == 0):
            seen.add((d.month, d.year))
            out.append(f'<text x="{x0 + col*pitch:.1f}" y="{y0-12}" font-family="M4, ui-monospace, monospace" font-size="13" fill="{p["DIM"]}">{d.strftime("%b")}</text>')
    for r, lab in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        out.append(f'<text x="{x0-14}" y="{y0 + r*pitch + size*0.72:.1f}" text-anchor="end" font-family="M4, ui-monospace, monospace" font-size="13" fill="{p["DIM"]}">{lab}</text>')
    # LEDs
    ramp = {1: 0.34, 2: 0.58, 3: 0.82, 4: 1.0}
    glow, leds = [], []
    last_idx = len(days) - 1
    for i, (ds, lvl, n) in enumerate(days):
        d = dates[i]
        col = (d - start_sun).days // 7
        row = (d.weekday() + 1) % 7
        x, y = x0 + col * pitch, y0 + row * pitch
        if lvl == 0:
            leds.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{size:.1f}" height="{size:.1f}" rx="{size*0.28:.1f}" fill="{p["CHIP"]}"/>')
            continue
        t = START + 0.4 + (col / cols) * SWEEP
        style = f"--o:{ramp[lvl]};--d:{t:.2f}s"
        leds.append(f'<rect class="cell" x="{x:.1f}" y="{y:.1f}" width="{size:.1f}" height="{size:.1f}" rx="{size*0.28:.1f}" fill="{p["P"]}" style="{style}"><title>{ds}: {n}</title></rect>')
        if lvl >= 3:
            glow.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{size:.1f}" height="{size:.1f}" rx="{size*0.28:.1f}" fill="{p["P"]}" opacity="{0.55 if lvl==4 else 0.3}"/>')
    out.append(f'<g filter="url(#gl)">{"".join(glow)}</g>')
    out.append("".join(leds))
    # today marker
    d = dates[last_idx]
    col, row = (d - start_sun).days // 7, (d.weekday() + 1) % 7
    out.append(f'<rect class="now" x="{x0+col*pitch-3:.1f}" y="{y0+row*pitch-3:.1f}" width="{size+6:.1f}" height="{size+6:.1f}" rx="{size*0.34:.1f}" fill="none" stroke="{p["S2"]}" stroke-width="2"/>')
    # scan beam
    bw = 70
    out.append(f'<g class="beam"><rect x="{x0-bw}" y="{y0-8}" width="{bw}" height="{7*pitch+10:.1f}" fill="url(#bm)"/><rect x="{x0-2}" y="{y0-10}" width="3" height="{7*pitch+14:.1f}" rx="1.5" fill="{p["P"]}"/></g>')
    # weekly trace
    weeks = [0] * cols
    for i, (ds, lvl, n) in enumerate(days):
        weeks[(dates[i] - start_sun).days // 7] += n
    wmax = max(weeks) or 1
    ty0, th = y0 + 7 * pitch + 22, 64
    pts = []
    for c, v in enumerate(weeks):
        x = x0 + c * pitch + size / 2
        y = ty0 + th - (v / wmax) * (th - 6) - 3
        pts.append((x, y))
    path = "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in pts)
    out.append(f'<path d="M{x0} {ty0+th} H{x0+cols*pitch:.1f}" stroke="{p["ST"]}" stroke-width="1.5"/>')
    out.append(f'<path d="{path}" fill="none" stroke="{p["S1"]}" stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round" pathLength="1" class="trace"/>')
    out.append(f'<text x="40" y="{ty0+th-4}" font-family="M4, ui-monospace, monospace" font-size="13" fill="{p["DIM"]}">per week</text>')
    out.append("</svg>")
    return "".join(out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--user")
    ap.add_argument("--out", required=True)
    ap.add_argument("--palette", default=PALETTE)
    ap.add_argument("--sample", action="store_true")
    a = ap.parse_args()
    days = sample() if a.sample else fetch(a.user)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    open(a.out, "w", encoding="utf-8").write(build(days, a.palette))
    print(f"wrote {a.out} ({len(days)} days)")
