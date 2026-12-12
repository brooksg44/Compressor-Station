#!/usr/bin/env python3
"""Generate the process flow diagram (PFD) of Compressor Station 410.

The drawing follows the station in README.md, nautilus/tags/io.yaml and the process model in
oip/parts/user.compressor-station/behavior.js. Coordinates are laid out by hand.

    python3 docs/pfd/gen_pfd.py

writes, next to this script:
    compressor_station_pfd.html   page with the PFD, equipment list and stream table (light and dark themes)
    compressor_station_pfd.svg    the drawing, standalone (light)
"""
import html, re, pathlib

HERE = pathlib.Path(__file__).resolve().parent
E = html.escape
o = []


def add(x):
    o.append(x)


def line(*pts, cls="p", arrow=False):
    p = " ".join(f"{a},{b}" for a, b in pts)
    m = ' marker-end="url(#h)"' if arrow else ""
    add(f'<polyline class="{cls}" points="{p}"{m}/>')


def text(x, y, t, a="middle", cls="l"):
    add(f'<text class="{cls}" x="{x}" y="{y}" text-anchor="{a}">{E(t)}</text>')


def dot(x, y):
    add(f'<circle class="dot" cx="{x}" cy="{y}" r="4"/>')


def valve(x, y, vertical=False, act=True, s=14):
    """Gate/control valve: bowtie, with a diaphragm actuator if act."""
    if vertical:
        add(f'<polygon class="b" points="{x-s*.8},{y-s} {x+s*.8},{y-s} {x-s*.8},{y+s} {x+s*.8},{y+s}"/>')
        if act:
            add(f'<line class="u" x1="{x}" y1="{y}" x2="{x+22}" y2="{y}"/>')
            add(f'<path class="b" d="M{x+22},{y-12} A10,12 0 0 1 {x+22},{y+12} Z"/>')
    else:
        add(f'<polygon class="b" points="{x-s},{y-s*.8} {x+s},{y+s*.8} {x+s},{y-s*.8} {x-s},{y+s*.8}"/>')
        if act:
            add(f'<line class="u" x1="{x}" y1="{y}" x2="{x}" y2="{y-22}"/>')
            add(f'<path class="b" d="M{x-12},{y-22} A12,10 0 0 1 {x+12},{y-22} Z"/>')


def check(x, y):
    add(f'<polygon class="bk" points="{x-12},{y-10} {x+8},{y} {x-12},{y+10}"/>')
    add(f'<line class="p" x1="{x+9}" y1="{y-11}" x2="{x+9}" y2="{y+11}"/>')


def bubble(x, y, a, b, sig=False, r=20):
    add(f'<circle class="b" cx="{x}" cy="{y}" r="{r}"/>')
    add(f'<line class="u" x1="{x-r}" y1="{y}" x2="{x+r}" y2="{y}"/>' if sig else "")
    add(f'<text class="bt" x="{x}" y="{y-5}">{a}</text><text class="bt" x="{x}" y="{y+13}">{b}</text>')


def stream(x, y, n):
    add(f'<polygon class="st" points="{x},{y-12} {x+12},{y} {x},{y+12} {x-12},{y}"/>')
    add(f'<text class="sn" x="{x}" y="{y+4.5}">{n}</text>')


W, H = 1600, 880

# ---- mainline and bypass
line((20, 110), (1580, 110), arrow=True)
text(24, 30, "From upstream station", a="start", cls="tag")
text(1576, 30, "To downstream / city gate", a="end", cls="tag")
stream(110, 110, 1)
line((80, 110), (80, 84), cls="u")
bubble(80, 64, "PT", "100")
dot(150, 110)
dot(1420, 110)
valve(760, 110)
text(760, 66, "BV-103", cls="tag")
text(790, 132, "FO", a="start", cls="n")
check(880, 110)
text(880, 136, "check", cls="n")
stream(620, 110, 2)
text(620, 140, "bypass", cls="n")
line((1480, 110), (1480, 84), cls="u")
bubble(1480, 64, "PT", "103")
line((1530, 110), (1530, 84), cls="u")
bubble(1530, 64, "FT", "106")
stream(1450, 110, 10)

# ---- station inlet, scrubber
line((150, 110), (150, 260), (293, 260), arrow=True)
valve(150, 185, vertical=True)
text(196, 179, "SV-101", a="start", cls="tag")
text(196, 197, "FC", a="start", cls="n")
stream(220, 260, 3)
add('<rect class="v" x="295" y="200" width="70" height="190" rx="30"/>')
add('<rect class="liq" x="297" y="330" width="66" height="44" />')
add('<path class="liq" d="M297,372 L297,360 A33,28 0 0 0 363,360 L363,372 Z" transform="translate(0,0)"/>')
line((299, 236), (361, 236), cls="u dsh")
text(330, 300, "V-110", cls="eq")
text(288, 300, "inlet scrubber", a="end", cls="n")
line((330, 200), (330, 160), (480, 160), (480, 690), cls="p")
stream(410, 160, 4)
text(486, 182, "suction header", a="start", cls="n")
# PT-101 / PIC-101
line((480, 236), (452, 236), cls="u")
bubble(432, 236, "PIC", "101", sig=True)
# blowdown
dot(480, 290)
line((480, 290), (610, 290), (610, 236), cls="p", arrow=True)
valve(560, 290)
text(560, 250, "BDV-104", cls="tag")
text(560, 316, "FO", cls="n")
text(610, 226, "blowdown stack", cls="n")
stream(610, 262, 12)
# liquids
line((330, 390), (330, 540), cls="p", arrow=True)
valve(330, 470, vertical=True)
text(306, 475, "LV-110", a="end", cls="tag")
text(330, 560, "condensate to drain", cls="n")
stream(330, 425, 11)
line((365, 352), (382, 352), cls="u")
bubble(402, 352, "LT", "110")
line((402, 372), (402, 470), (374, 470), cls="sig", arrow=True)


# ---- compressor units
def unit(y, n):
    dot(480, y) if n == 1 else None
    line((480, y), (640, y), cls="p", arrow=True)
    valve(530, y)
    text(530, y - 42, f"USV-{n}", cls="tag")
    add(f'<polygon class="eqp" points="640,{y-40} 720,{y-22} 720,{y+22} 640,{y+40}"/>')
    text(678, y + 6, f"C-{n}", cls="eq")
    add(f'<line class="shaft" x1="720" y1="{y}" x2="780" y2="{y}"/>')
    add(f'<polygon class="eqp" points="780,{y-22} 880,{y-40} 880,{y+40} 780,{y+22}"/>')
    text(836, y + 6, f"GT-{n}", cls="eq")
    # case vent
    line((656, y - 36), (656, y - 92), cls="u", arrow=True)
    valve(656, y - 62, vertical=True, act=False, s=9)
    text(648, y - 100, "case vent", a="end", cls="n")
    # fuel and exhaust
    line((812, y - 96), (812, y - 30), cls="u", arrow=True)
    valve(812, y - 70, vertical=True, act=False, s=9)
    text(820, y - 104, "fuel gas", a="end", cls="n")
    line((866, y - 38), (866, y - 96), cls="u", arrow=True)
    text(870, y - 104, "exhaust", a="start", cls="n")
    # discharge
    line((705, y + 26), (705, y + 70), (1060, y + 70), cls="p")
    valve(960, y + 70)
    text(960, y + 36, f"UDV-{n}", cls="tag")
    dot(740, y + 70)
    stream(900, y + 70, 6)
    # anti-surge recycle
    line((740, y + 70), (740, y + 110), (600, y + 110), (600, y + 8), cls="p", arrow=True)
    dot(600, y)
    valve(670, y + 110)
    text(670, y + 140, f"ASV-{n}  FO", cls="tag")
    stream(712, y + 110, 7)
    stream(618, y - 22, 5)
    bubble(560, y + 110, "UIC", str(n), sig=True)
    line((560, y + 90), (560, y + 82), (670, y + 82), (670, y + 90), cls="sig")


unit(430, 1)
unit(690, 2)

# ---- discharge header, PSV, aftercooler, outlet
line((1060, 760), (1060, 250), (1138, 250), cls="p", arrow=True)
dot(1060, 500)
text(1068, 600, "discharge header", a="start", cls="n")
stream(1060, 660, 8)
dot(1060, 350)
line((1060, 350), (1104, 350), cls="p")
add('<polygon class="b" points="1104,340 1120,350 1104,360"/>')
add('<polygon class="b" points="1136,340 1120,350 1136,360"/>')
add('<polyline class="u" points="1120,350 1120,338 1114,334 1126,328 1114,322 1126,316 1120,312"/>')
line((1136, 350), (1180, 350), cls="u", arrow=True)
text(1120, 382, "PSV-105", cls="tag")
text(1186, 355, "to relief vent", a="start", cls="n")
dot(1060, 440)
line((1060, 440), (1090, 440), cls="u")
bubble(1110, 440, "PIC", "102", sig=True)
# aftercooler
add('<rect class="eqp" x="1140" y="228" width="100" height="44"/>')
add('<polyline class="u" points="1146,250 1158,238 1170,262 1182,238 1194,262 1206,238 1218,262 1230,238 1236,250"/>')
for fx in (1165, 1215):
    add(f'<circle class="b" cx="{fx}" cy="200" r="16"/>')
    add(f'<path class="u" d="M{fx-11},{200-6} L{fx+11},{200+6} M{fx-11},{200+6} L{fx+11},{200-6}"/>')
    line((fx, 216), (fx, 228), cls="u")
text(1190, 294, "E-301 aftercooler", cls="eq")
line((1240, 250), (1420, 250), (1420, 118), cls="p", arrow=True)
line((1270, 250), (1270, 228), cls="u")
bubble(1270, 208, "TT", "105")
line((1250, 204), (1232, 200), cls="sig", arrow=True)
valve(1340, 250)
text(1340, 210, "DV-102", cls="tag")
text(1340, 276, "FC", cls="n")
line((1385, 250), (1385, 272), cls="u")
bubble(1385, 292, "FT", "104")
stream(1300, 250, 9)
# load control: PIC-102 (low-selected with PIC-101) sets both turbines' speed
line((1110, 460), (1110, 560), (930, 560), cls="sig")
line((930, 430), (930, 690), cls="sig")
line((930, 430), (888, 430), cls="sig", arrow=True)
line((930, 690), (888, 690), cls="sig", arrow=True)
text(938, 580, "speed reference", a="start", cls="n")

svg = (f'<svg text-anchor="middle" viewBox="0 0 {W} {H}" role="img" aria-label="Process flow diagram of a '
       'two-unit gas compressor station: mainline with bypass, inlet scrubber, two turbine-driven centrifugal '
       'compressors with anti-surge recycle, discharge header, aftercooler and outlet back to the mainline.">'
       '<defs><marker id="h" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
       '<path d="M0,0 L10,5 L0,10 z" fill="currentColor"/></marker></defs>' + "".join(o) + "</svg>")

EQUIP = [
    ("V-110", "Inlet scrubber", "Removes liquids ahead of the units. LV-110 dumps at 60 % level; LSHH-110 shuts both units down."),
    ("C-1, C-2", "Centrifugal compressors", "In parallel. Each has suction and discharge valves (USV, UDV), a case vent and an anti-surge recycle valve (ASV, fails open)."),
    ("GT-1, GT-2", "Gas turbine drivers", "Power turbine 14,300 rpm at 100 %; loaded speed 70–102 %. Lube oil pump, starter, fuel valve, ignitor, flame detector."),
    ("E-301", "Aftercooler", "Air-cooled, two fans. TAH-105 alarm at 125 °F, TSH-105 unit shutdown at 135 °F."),
    ("PSV-105", "Discharge relief valve", "Set at 1,010 psig on the discharge header."),
    ("BDV-104", "Blowdown valve", "Fails open: on ESD it vents the station headers to the blowdown stack."),
    ("BV-103", "Station bypass", "Fails open. Gas takes the bypass whenever the station is offline; closes once a unit is loaded."),
    ("SV-101, DV-102", "Station suction and discharge valves", "Both fail closed. DV-102 opens only when the discharge header is within 50 psi of the line."),
]
STREAMS = [
    (1, "Upstream mainline", "760 psig supply"),
    (2, "Bypass", "station offline"),
    (3, "Station inlet", ""),
    (4, "Suction header, scrubbed gas", "80 °F; PIC-101 keeps ≥ 500 psig"),
    (5, "Unit suction", ""),
    (6, "Unit discharge", ""),
    (7, "Anti-surge recycle", "UIC holds 10 % surge margin"),
    (8, "Discharge header", "PIC-102 setpoint 850 psig"),
    (9, "Cooled discharge", "≤ 125 °F (TAH-105)"),
    (10, "To downstream", "100 % demand = 400 MMSCFD at 850 psig"),
    (11, "Condensate", "to drain"),
    (12, "Blowdown", "to stack, on ESD"),
]
eq = "".join(f"<tr><td><b>{E(a)}</b></td><td>{E(b)}</td><td>{E(c)}</td></tr>" for a, b, c in EQUIP)
st = "".join(f"<tr><td><b>{n}</b></td><td>{E(a)}</td><td>{E(b)}</td></tr>" for n, a, b in STREAMS)

page = (HERE / "pfd_page_template.html").read_text()
page = page.replace("{{SVG}}", svg).replace("{{EQUIP}}", eq).replace("{{STREAMS}}", st)
(HERE / "compressor_station_pfd.html").write_text(page)
print("wrote compressor_station_pfd.html")

css = re.search(r"<style>(.*?)</style>", page, re.S).group(1)
css = re.sub(r"light-dark\((#[0-9a-f]+),#[0-9a-f]+\)", r"\1", css)
for k, v in re.findall(r"(--[a-z]+):(#[0-9a-f]+)", css):
    css = css.replace(f"var({k})", v)
css = "svg text" + css.split("svg text", 1)[1].split("/*end svg*/")[0]
alone = svg.replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" style="color:#121417;background:#ffffff" ', 1)
alone = alone.replace("</defs>", "</defs><style>" + css + "</style>", 1)
(HERE / "compressor_station_pfd.svg").write_text('<?xml version="1.0" encoding="UTF-8"?>\n' + alone)
print("wrote compressor_station_pfd.svg")
