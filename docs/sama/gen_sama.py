#!/usr/bin/env python3
"""Generate the SAMA diagrams for nautilus/control.fbd and nautilus/lib/antisurge.fbd.

Coordinates are laid out by hand: when the FBD logic changes, edit the figure sections below to match.

    python3 docs/sama/gen_sama.py

writes, next to this script:
    compressor_station_sama.html   page with both figures and the symbol key (light and dark themes)
    control_fbd_sama.svg           figure 1, standalone (light)
    antisurge_fbd_sama.svg         figure 2, standalone (light)
"""
import html, re, pathlib

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "compressor_station_sama.html"
E = html.escape


class Fig:
    def __init__(s):
        s.o = []

    def add(s, x):
        s.o.append(x)

    # function block: square with SAMA symbol, optional note above (constant) and label below (signal)
    def box(s, x, y, sym, top=None, bot=None, w=52, h=52, fs=22):
        s.add(f'<rect class="b" x="{x-w/2}" y="{y-h/2}" width="{w}" height="{h}"/>')
        s.add(f'<text class="sym" x="{x}" y="{y}" font-size="{fs}">{sym}</text>')
        if top:
            s.add(f'<text class="n" x="{x}" y="{y-h/2-8}">{E(top)}</text>')
        if bot:
            s.add(f'<text class="l" x="{x}" y="{y+h/2+18}">{E(bot)}</text>')

    def pid(s, x, y, top=None, bot=None):  # proportional + integral controller block
        s.add(f'<rect class="b" x="{x-26}" y="{y-26}" width="52" height="52"/>')
        s.add(f'<text class="sym" x="{x-10}" y="{y}" font-size="20">K</text>')
        s.add(f'<text class="sym" x="{x+11}" y="{y}" font-size="22">&#8747;</text>')
        if top:
            s.add(f'<text class="n" x="{x}" y="{y-34}">{E(top)}</text>')
        if bot:
            s.add(f'<text class="l" x="{x}" y="{y+44}">{E(bot)}</text>')

    def bubble(s, x, y, a, b, r=24, lab=None):  # field instrument
        s.add(f'<circle class="b" cx="{x}" cy="{y}" r="{r}"/>')
        s.add(f'<text class="bt" x="{x}" y="{y-5}">{a}</text><text class="bt" x="{x}" y="{y+12}">{b}</text>')
        if lab:
            s.add(f'<text class="l" x="{x}" y="{y+r+17}">{E(lab)}</text>')

    def diamond(s, x, y, lab=None, side="r", t="A", r=22):  # manual / operator setpoint
        s.add(f'<polygon class="b" points="{x},{y-r} {x+r},{y} {x},{y+r} {x-r},{y}"/>')
        s.add(f'<text class="sym" x="{x}" y="{y}" font-size="16">{t}</text>')
        if lab:
            if side == "r":
                s.add(f'<text class="l" x="{x+r+6}" y="{y+5}" text-anchor="start">{E(lab)}</text>')
            elif side == "l":
                s.add(f'<text class="l" x="{x-r-6}" y="{y+5}" text-anchor="end">{E(lab)}</text>')
            elif side == "t":
                s.add(f'<text class="l" x="{x}" y="{y-r-8}">{E(lab)}</text>')
            else:
                s.add(f'<text class="l" x="{x}" y="{y+r+18}">{E(lab)}</text>')

    def wire(s, *pts, dash=False, acc=False, arrow=True):
        p = " ".join(f"{a},{b}" for a, b in pts)
        cls = "w" + (" d" if dash else "") + (" a" if acc else "")
        m = (' marker-end="url(#ha)"' if acc else ' marker-end="url(#h)"') if arrow else ""
        s.add(f'<polyline class="{cls}" points="{p}"{m}/>')

    def dot(s, x, y, acc=False):
        s.add(f'<circle class="dot{" a" if acc else ""}" cx="{x}" cy="{y}" r="3.5"/>')

    def text(s, x, y, t, a="middle", cls="l"):
        s.add(f'<text class="{cls}" x="{x}" y="{y}" text-anchor="{a}">{E(t)}</text>')

    def sign(s, x, y, t):
        s.add(f'<text class="sg" x="{x}" y="{y}">{t}</text>')

    def frame(s, x, y, w, h, title):
        s.add(f'<rect class="fr" x="{x}" y="{y}" width="{w}" height="{h}" rx="6"/>')
        s.add(f'<text class="ft" x="{x+10}" y="{y+19}" text-anchor="start">{E(title)}</text>')

    def flag(s, x, y, t, w=None):  # off-sheet connector (signal continues elsewhere on this sheet)
        w = w or 14 + 8 * len(t)
        s.add(f'<polygon class="b" points="{x-w/2},{y-12} {x+w/2-10},{y-12} {x+w/2},{y} {x+w/2-10},{y+12} {x-w/2},{y+12}"/>')
        s.add(f'<text class="fl" x="{x-5}" y="{y+5}">{E(t)}</text>')

    def valve(s, x, y, lab=None):  # final control element: control valve with diaphragm actuator
        s.add(f'<polygon class="b" points="{x-20},{y-12} {x+20},{y+12} {x+20},{y-12} {x-20},{y+12}"/>')
        s.add(f'<line class="w" x1="{x}" y1="{y}" x2="{x}" y2="{y-26}"/>')
        s.add(f'<path class="b" d="M{x-16},{y-26} A16,14 0 0 1 {x+16},{y-26} Z"/>')
        if lab:
            s.add(f'<text class="l" x="{x+28}" y="{y+5}" text-anchor="start">{E(lab)}</text>')

    def final(s, x, y, t, lab=None):  # final control element (trapezoid) for a non-valve actuator
        s.add(f'<polygon class="b" points="{x-26},{y-20} {x+26},{y-20} {x+16},{y+20} {x-16},{y+20}"/>')
        s.add(f'<text class="sym" x="{x}" y="{y}" font-size="14">{t}</text>')
        if lab:
            s.add(f'<text class="l" x="{x}" y="{y+40}">{E(lab)}</text>')

    def svg(s, w, h, label):
        defs = ('<defs>'
                '<marker id="h" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
                '<path d="M0,0 L10,5 L0,10 z" fill="currentColor"/></marker>'
                '<marker id="ha" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
                '<path d="M0,0 L10,5 L0,10 z" class="ah"/></marker></defs>')
        return (f'<svg text-anchor="middle" viewBox="0 0 {w} {h}" role="img" aria-label="{E(label)}">{defs}' + "".join(s.o) + "</svg>")


# ---------------------------------------------------------------- figure 1: control.fbd
f = Fig()

# PIC-102 discharge pressure
f.frame(160, 96, 346, 176, "PIC-102  discharge")
f.bubble(70, 110, "PT", "102", lab="discharge")
f.diamond(70, 210, "DischargeSP", side="b")
f.box(200, 150, "&#916;")
f.wire((94, 110), (150, 110), (150, 138), (174, 138))
f.wire((92, 210), (150, 210), (150, 162), (174, 162))
f.pid(290, 150, bot="reverse")
f.wire((226, 150), (264, 150))
f.box(380, 150, "T")
f.wire((316, 150), (354, 150))
f.text(380, 80, "StationOnline")
f.wire((380, 88), (380, 124), dash=True)
f.diamond(380, 226, "0 %")
f.wire((380, 204), (380, 176))
f.box(470, 150, "&#8815;")
f.wire((406, 150), (444, 150))

# PIC-101 suction override
f.frame(160, 366, 346, 176, "PIC-101  suction override")
f.bubble(70, 380, "PT", "101", lab="suction")
f.diamond(70, 480, "SuctionMinSP", side="b")
f.box(200, 420, "&#916;")
f.wire((94, 380), (150, 380), (150, 408), (174, 408))
f.wire((92, 480), (150, 480), (150, 432), (174, 432))
f.pid(290, 420, bot="direct")
f.wire((226, 420), (264, 420))
f.box(380, 420, "T")
f.wire((316, 420), (354, 420))
f.text(380, 350, "StationOnline")
f.wire((380, 358), (380, 394), dash=True)
f.diamond(380, 496, "100 %")
f.wire((380, 474), (380, 446))
f.box(470, 420, "&#8815;")
f.wire((406, 420), (444, 420))

# low select and override indication
f.box(590, 285, "&lt;", bot=None)
f.text(590, 250, "low select")
f.wire((496, 150), (530, 150), (530, 273), (564, 273))
f.wire((496, 420), (550, 420), (550, 297), (564, 297))
f.dot(530, 273)
f.wire((530, 273), (530, 382), (564, 382))
f.dot(550, 358)
f.wire((550, 358), (564, 358))
f.box(590, 370, "A&lt;B", fs=15)
f.wire((616, 370), (700, 370), dash=True)
f.text(706, 375, "SuctionOverride", a="start")

# external reset limiting
f.wire((616, 285), (900, 285), arrow=False)
f.text(760, 278, "StationLoad")
f.dot(650, 285)
f.wire((650, 285), (650, 190), (674, 190))
f.box(700, 190, "&#931;")
f.diamond(700, 100, "OverrideMargin", side="l")
f.wire((700, 122), (700, 164))
f.box(790, 190, "&#8815;", top="100 %")
f.wire((726, 190), (764, 190))
f.wire((816, 190), (840, 190), arrow=False, acc=True)
f.dot(840, 190, acc=True)
f.wire((840, 190), (840, 60), (470, 60), (470, 124), acc=True)
f.wire((840, 190), (840, 620), (470, 620), (470, 446), acc=True)
f.text(655, 52, "LoadLimitHi  →  CV_MAX", cls="l acc")
f.text(655, 612, "LoadLimitHi  →  CV_MAX", cls="l acc")

# split range
f.text(900, 30, "Split range", a="start", cls="ft")
f.dot(900, 285)
f.wire((900, 285), (900, 200), (934, 200))
f.wire((900, 285), (900, 400), (934, 400))
f.diamond(880, 540, "CapRecycleBand", side="r")
f.wire((880, 518), (880, 110), (1024, 110))
for yy in (140, 460, 490):
    f.dot(880, yy)
f.wire((880, 140), (960, 140), (960, 174))
f.wire((880, 460), (960, 460), (960, 426))
f.wire((880, 490), (1024, 490))
# speed leg
f.box(960, 200, "&#916;")
f.sign(926, 192, "+")
f.sign(968, 170, "&#8722;")
f.box(1050, 110, "f(x)", top="max(100 − B, 0.1)", fs=17)
f.box(1050, 200, "&#247;")
f.wire((986, 200), (1024, 200))
f.wire((1050, 136), (1050, 174))
f.box(1140, 200, "&#8815;&#8814;", bot="0 … 1", fs=18)
f.wire((1076, 200), (1114, 200))
f.diamond(1140, 110, "MaxSpeedSP", side="b")
f.box(1230, 110, "&#916;")
f.wire((1162, 110), (1204, 110))
f.sign(1196, 102, "+")
f.sign(1238, 80, "&#8722;")
f.diamond(1320, 40, "MinSpeedSP", side="r")
f.wire((1320, 62), (1320, 174))
f.dot(1320, 70)
f.wire((1320, 70), (1230, 70), (1230, 84))
f.box(1230, 200, "&#215;")
f.wire((1166, 200), (1204, 200))
f.wire((1230, 136), (1230, 174))
f.box(1320, 200, "&#931;")
f.wire((1256, 200), (1294, 200))
f.text(1390, 190, "LoadSpeed")
f.wire((1346, 200), (1434, 200))
f.dot(1390, 200)
f.wire((1390, 200), (1390, 390), (1434, 390))
# unit speed references
for (yy, n) in ((200, 1), (390, 2)):
    f.box(1460, yy, "T")
    f.text(1460, yy - 68, f"U{n}_Loaded")
    f.wire((1460, yy - 60), (1460, yy - 26), dash=True)
    f.text(1460, yy + 76, f"U{n}_SeqSpeed")
    f.wire((1460, yy + 62), (1460, yy + 26))
    f.wire((1486, yy), (1538, yy))
    f.final(1566, yy, "SC", lab=f"U{n} governor")
# capacity recycle leg
f.box(960, 400, "&#916;")
f.sign(926, 392, "&#8722;")
f.sign(968, 440, "+")
f.box(1050, 490, "f(x)", fs=17)
f.text(1084, 495, "max(B, 0.1)", a="start", cls="n")
f.box(1050, 400, "&#247;")
f.wire((986, 400), (1024, 400))
f.wire((1050, 464), (1050, 426))
f.box(1140, 400, "&#8815;&#8814;", bot="0 … 1", fs=18)
f.wire((1076, 400), (1114, 400))
f.box(1230, 400, "K", bot="× 100")
f.wire((1166, 400), (1204, 400))
f.wire((1256, 400), (1290, 400), (1290, 660), (600, 660), (600, 700))
f.text(1300, 540, "CapacityRecycle", a="start")
f.dot(1140, 660)
f.wire((1140, 660), (1140, 700))


def uic(x0, y0, n):
    f.add(f'<rect class="b" x="{x0}" y="{y0}" width="150" height="120"/>')
    f.add(f'<text class="bh" x="{x0+80}" y="{y0+52}">UIC-{n}</text>')
    f.text(x0 + 80, y0 + 74, "AntiSurge")
    f.text(x0 + 80, y0 + 96, "figure 2", cls="n")
    for (dy, a, b, p) in ((20, "FT", f"{n}", "Flow"), (60, "PT", f"{n}S", "Ps"), (100, "PT", f"{n}D", "Pd")):
        f.bubble(x0 - 70, y0 + dy, a, b, r=20)
        f.wire((x0 - 50, y0 + dy), (x0, y0 + dy))
        f.text(x0 + 14, y0 + dy + 5, p, a="start", cls="n")
    f.text(x0 + 106, y0 - 12, "Auto, Force", a="start", cls="n")
    f.wire((x0 + 100, y0 - 26), (x0 + 100, y0), dash=True)
    f.wire((x0 + 150, y0 + 30), (x0 + 176, y0 + 30))
    f.box(x0 + 202, y0 + 30, "&#916;", top="100 −")
    f.wire((x0 + 228, y0 + 30), (x0 + 266, y0 + 30))
    f.valve(x0 + 290, y0 + 30, f"ASV-{n}, fails open")
    f.wire((x0 + 150, y0 + 75), (x0 + 190, y0 + 75))
    f.text(x0 + 196, y0 + 80, f"U{n}_SurgeMargin", a="start")
    f.wire((x0 + 150, y0 + 105), (x0 + 190, y0 + 105), dash=True)
    f.text(x0 + 196, y0 + 110, f"U{n}_SurgeAlarm", a="start")


uic(560, 700, 1)
uic(1100, 700, 2)
FIG1 = f.svg(1640, 840, "SAMA diagram of control.fbd: PIC-102 and PIC-101 low-selected with external reset "
             "limiting, split range to unit speed and capacity recycle, and two anti-surge controllers.")

# ---------------------------------------------------------------- figure 2: AntiSurge
g = Fig()
g.text(150, 30, "Operating point and surge margin", a="start", cls="ft")
g.bubble(60, 50, "FT", "n")
g.wire((84, 50), (1030, 50), (1030, 184))
g.text(600, 42, "Flow (MMSCFD)")
g.bubble(60, 120, "PT", "nS")
g.bubble(60, 300, "PT", "nD")
g.box(170, 120, "&#931;", top="+ 14.7", bot="Ps abs")
g.box(170, 300, "&#931;", top="+ 14.7", bot="Pd abs")
g.wire((84, 120), (144, 120))
g.wire((84, 300), (144, 300))
g.wire((196, 120), (264, 120))
g.box(290, 120, "K", top="1 / 615", bot="density")
g.dot(230, 120)
g.wire((230, 120), (230, 210), (264, 210))
g.box(290, 210, "&gt;", top=None)
g.text(322, 205, "1", a="start", cls="n")
g.wire((290, 236), (290, 274))
g.box(290, 300, "&#247;", bot="ratio")
g.wire((196, 300), (264, 300))
g.box(380, 300, "&#916;", top="− 1")
g.wire((316, 300), (354, 300))
g.box(470, 300, "K", top="1 / 0.8", bot="head")
g.wire((406, 300), (444, 300))
g.box(560, 300, "&gt;", top="0.001")
g.wire((496, 300), (534, 300))
g.box(650, 300, "&#8730;")
g.wire((586, 300), (624, 300))
g.box(740, 300, "K", top="168", bot="surge-line flow")
g.wire((676, 300), (714, 300))
g.wire((316, 120), (830, 120), (830, 184))
g.wire((766, 300), (830, 300), (830, 236))
g.box(830, 210, "&#215;")
g.text(872, 256, "surge flow")
g.box(940, 210, "&gt;", top="1")
g.wire((856, 210), (914, 210))
g.box(1030, 210, "&#247;", bot="Q / Qsl")
g.wire((966, 210), (1004, 210))
g.box(1120, 210, "&#916;", top="− 1")
g.wire((1056, 210), (1094, 210))
g.box(1210, 210, "K", top="100")
g.wire((1146, 210), (1184, 210))
g.box(1300, 210, "&#8815;&#8814;", top="−50 … 200", fs=18)
g.wire((1236, 210), (1274, 210))
g.wire((1326, 210), (1420, 210))
g.text(1426, 215, "Margin (%)", a="start")
g.dot(1370, 210)
g.wire((1370, 210), (1370, 380), (150, 380), (150, 480), (174, 480))

# control
g.text(150, 420, "UIC: PI on margin", a="start", cls="ft")
g.box(200, 480, "&#8815;&#8814;", bot="−20 … 40", fs=18)
g.box(300, 480, "&#916;")
g.wire((226, 480), (274, 480))
g.diamond(300, 570, "ControlMargin", side="l")
g.wire((300, 548), (300, 506))
g.pid(390, 480, bot="reverse")
g.wire((326, 480), (364, 480))
g.box(480, 480, "T")
g.wire((416, 480), (454, 480))
g.flag(480, 420, "uicAuto")
g.wire((480, 432), (480, 454), dash=True)
g.box(480, 590, "T")
g.wire((480, 564), (480, 506))
g.diamond(410, 590, "ManualPos", side="b")
g.wire((432, 590), (454, 590))
g.wire((540, 590), (506, 590))
g.text(546, 595, "100 %", a="start")
g.flag(480, 668, "forced")
g.wire((480, 656), (480, 616), dash=True)
g.box(570, 480, "&gt;", top="0")
g.wire((506, 480), (544, 480))
g.box(660, 480, "&gt;")
g.wire((596, 480), (634, 480))
g.text(660, 412, "CapacityPos")
g.wire((660, 420), (660, 454))
g.wire((686, 480), (766, 480))
g.text(724, 472, "Out")
g.valve(790, 480)
g.text(790, 516, "ASV, fails open")

# logic
g.text(1140, 430, "Surge recovery and alarm", a="start", cls="ft")
g.dot(920, 380)
g.wire((920, 380), (920, 480), (934, 480))
g.dot(920, 480)
g.wire((920, 480), (920, 600), (934, 600))
g.box(960, 480, "L/")
g.diamond(960, 420, "RecoveryMargin", side="r")
g.wire((960, 442), (960, 454))
g.box(960, 600, "L/", top=None)
g.text(992, 630, "0", a="start", cls="n")
g.flag(940, 550 - 0, "Force", w=56)
g.box(1020, 550, "NOT", w=48, h=36, fs=13)
g.wire((968, 550), (996, 550), dash=True)
g.dot(1060, 550)
g.wire((1044, 550), (1060, 550), dash=True, arrow=False)
g.wire((1060, 550), (1060, 504), (1094, 504), dash=True)
g.wire((1060, 550), (1060, 624), (1094, 624), dash=True)
g.wire((986, 480), (1094, 480), dash=True)
g.wire((986, 600), (1094, 600), dash=True)
g.box(1120, 492, "A", w=52, h=52, fs=18)
g.box(1120, 612, "A", w=52, h=52, fs=18)
g.wire((1146, 492), (1204, 492), dash=True)
g.box(1240, 492, "TOF", top="3 s", w=72, fs=15)
g.wire((1276, 492), (1500, 492), dash=True)
g.text(1506, 497, "Recovering", a="start")
g.dot(1330, 492)
g.wire((1330, 492), (1330, 538), (1354, 538), dash=True)
g.flag(1300, 572, "Force", w=56)
g.wire((1328, 572), (1340, 572), (1340, 562), (1354, 562), dash=True)
g.box(1380, 550, "OR", fs=15)
g.wire((1406, 550), (1444, 550), dash=True)
g.flag(1480, 550, "forced")
g.wire((1146, 612), (1500, 612), dash=True)
g.text(1506, 617, "SurgeAlarm", a="start")
# uicAuto = Enable AND NOT forced
g.flag(950, 690, "Enable")
g.flag(940, 740, "forced")
g.box(1020, 740, "NOT", w=48, h=36, fs=13)
g.wire((978, 740), (996, 740), dash=True)
g.wire((986, 690), (1060, 690), (1060, 704), (1094, 704), dash=True)
g.wire((1044, 740), (1060, 740), (1060, 728), (1094, 728), dash=True)
g.box(1120, 716, "A", fs=18)
g.wire((1146, 716), (1194, 716), dash=True)
g.flag(1236, 716, "uicAuto")
FIG2 = g.svg(1640, 780, "SAMA diagram of the AntiSurge function block: surge margin from flow and pressure ratio, "
             "a PI controller holding margin at the control line, and a 3 s recovery step.")

# ---------------------------------------------------------------- key
KEY = [
    ('<circle class="b" cx="30" cy="30" r="20"/><text class="bt" x="30" y="26">PT</text><text class="bt" x="30" y="42">101</text>', "Field transmitter"),
    ('<polygon class="b" points="30,10 50,30 30,50 10,30"/><text class="sym" x="30" y="30" font-size="15">A</text>', "Operator setpoint (tag)"),
    ('<rect class="b" x="6" y="6" width="48" height="48"/><text class="sym" x="17" y="30" font-size="18">K</text><text class="sym" x="39" y="30" font-size="20">&#8747;</text>', "PI controller"),
    ('<rect class="b" x="6" y="6" width="48" height="48"/><text class="sym" x="30" y="30" font-size="20">&#916;</text>', "Difference / error"),
    ('<rect class="b" x="6" y="6" width="48" height="48"/><text class="sym" x="30" y="30" font-size="20">&#931;</text>', "Sum (bias)"),
    ('<rect class="b" x="6" y="6" width="48" height="48"/><text class="sym" x="30" y="30" font-size="20">&lt;</text>', "Low select (> high select)"),
    ('<rect class="b" x="6" y="6" width="48" height="48"/><text class="sym" x="30" y="30" font-size="18">&#8815;&#8814;</text>', "High / low limiter"),
    ('<rect class="b" x="6" y="6" width="48" height="48"/><text class="sym" x="30" y="30" font-size="20">T</text>', "Transfer (switched by logic)"),
    ('<rect class="b" x="6" y="6" width="48" height="48"/><text class="sym" x="30" y="30" font-size="20">L/</text>', "Low signal monitor"),
    ('<polygon class="b" points="10,20 50,40 50,20 10,40"/><line class="w" x1="30" y1="30" x2="30" y2="8"/><path class="b" d="M16,10 A14,10 0 0 1 44,10 Z"/>', "Control valve"),
    ('<line class="w" x1="6" y1="22" x2="54" y2="22"/><line class="w d" x1="6" y1="40" x2="54" y2="40"/>', "Analog / logic signal"),
]
KEYHTML = "".join(f'<li><svg viewBox="0 0 60 60" aria-hidden="true">{s}</svg><span>{E(t)}</span></li>' for s, t in KEY)

page = (HERE / "sama_page_template.html").read_text()
page = page.replace("{{FIG1}}", FIG1).replace("{{FIG2}}", FIG2).replace("{{KEY}}", KEYHTML)
OUT.write_text(page)
print("wrote", OUT.name)

# standalone SVGs: the page's drawing CSS, resolved to the light theme
css = re.search(r"<style>(.*?)</style>", page, re.S).group(1)
css = re.sub(r"light-dark\((#[0-9a-f]+),#[0-9a-f]+\)", r"\1", css)
for k, v in {"--sheet": "#fbfbf9", "--rule": "#d5d9dd", "--mute": "#5b636b", "--acc": "#d2361f"}.items():
    css = css.replace(f"var({k})", v)
css = "svg text" + css.split("svg text", 1)[1].split(".key")[0]
for name, svg in (("control_fbd_sama.svg", FIG1), ("antisurge_fbd_sama.svg", FIG2)):
    svg = svg.replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" style="color:#121417;background:#fbfbf9" ', 1)
    svg = svg.replace("</defs>", "</defs><style>" + css + "</style>", 1)
    (HERE / name).write_text('<?xml version="1.0" encoding="UTF-8"?>\n' + svg)
    print("wrote", name)
