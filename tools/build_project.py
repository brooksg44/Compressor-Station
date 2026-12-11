#!/usr/bin/env python3
"""The I/O map, in one place. Writes everything that has to agree on it:

  oip/scene.json                the OIP scene: the station part and the control panel, wired to Modbus addresses
  oip/project.json              the OIP manifest
  oip/oip_io_map.csv            every wired address
  nautilus/modbus_manifest.yaml the Nautilus Modbus driver map (OIP is the server, Nautilus polls it)
  nautilus/tags/io.yaml         the I/O tags, in engineering units

Run from the project folder:  python3 tools/build_project.py
Then rebuild the rig if the geometry changed:  python3 tools/build_station_part.py

OIP addresses: %IXb.n = discrete input b*8+n, %QXb.n = coil b*8+n, %IWn = input register n, %QWn = holding
register n. Analog values travel as INT with a fixed scale (x10 for most); the Nautilus driver's scale: turns
them into REAL engineering units, so the programs never see raw counts."""
import csv
import json
import os
import re

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OIP_HOST = "127.0.0.1"
# keep the host already set in nautilus/modbus_manifest.yaml (e.g. OIP on another computer or a VM), so rebuilding
# never undoes that edit
_mm = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "nautilus", "modbus_manifest.yaml")
if os.path.exists(_mm):
    _h = re.search(r"id: oip, host: ([^,\s]+)", open(_mm).read())
    if _h:
        OIP_HOST = _h.group(1)
OIP_PORT = 5020

# --------------------------------------------------------------------------------------------------------------
# The I/O. Each row: (nautilus tag, OIP address, type, scale, unit, desc, owner)
#   owner = ("station", param)  a tag param of the user.compressor-station part
#         = ("dev", device id, param)  a panel device in the scene (button, selector, lamp, display, stack light)
# Discrete inputs and input registers are the PLC's inputs; coils and holding registers its outputs.
# --------------------------------------------------------------------------------------------------------------
IO = []


def io(tag, addr, typ, desc, owner, scale=None, unit=""):
    IO.append(dict(tag=tag, addr=addr, type=typ, scale=scale, unit=unit, desc=desc, owner=owner))


# station commands (coils)
io("SV101_OpenCmd", "%QX0.0", "BOOL", "SV-101 station suction valve: open (fails closed)", ("station", "svOpenCmd"))
io("DV102_OpenCmd", "%QX0.1", "BOOL", "DV-102 station discharge valve: open (fails closed)", ("station", "dvOpenCmd"))
io("BV103_CloseCmd", "%QX0.2", "BOOL", "BV-103 station bypass: close (fails open)", ("station", "bvCloseCmd"))
io("BDV104_CloseCmd", "%QX0.3", "BOOL", "BDV-104 station blowdown: hold closed (fails open = vents the yard)", ("station", "bdvCloseCmd"))
io("LV110_DumpCmd", "%QX0.4", "BOOL", "LV-110 scrubber dump valve: open", ("station", "dumpCmd"))
io("E301_Fan1Cmd", "%QX0.5", "BOOL", "E-301 aftercooler fan 1", ("station", "fan1Cmd"))
io("E301_Fan2Cmd", "%QX0.6", "BOOL", "E-301 aftercooler fan 2", ("station", "fan2Cmd"))
# unit commands (coils) and analog commands (holding)
for k in (1, 2):
    u, b = f"u{k}", k
    U = f"U{k}_"
    io(U + "LubePumpCmd", f"%QX{b}.0", "BOOL", f"Unit {k} lube oil pump", ("station", u + "LubeCmd"))
    io(U + "USV_OpenCmd", f"%QX{b}.1", "BOOL", f"Unit {k} suction valve: open", ("station", u + "UsvOpenCmd"))
    io(U + "UDV_OpenCmd", f"%QX{b}.2", "BOOL", f"Unit {k} discharge valve: open", ("station", u + "UdvOpenCmd"))
    io(U + "Vent_CloseCmd", f"%QX{b}.3", "BOOL", f"Unit {k} case vent: hold closed (fails open = blows the unit down)", ("station", u + "VentCloseCmd"))
    io(U + "StarterCmd", f"%QX{b}.4", "BOOL", f"Unit {k} starter motor", ("station", u + "StarterCmd"))
    io(U + "FuelValveCmd", f"%QX{b}.5", "BOOL", f"Unit {k} fuel gas shutoff valve: open", ("station", u + "FuelCmd"))
    io(U + "IgnitorCmd", f"%QX{b}.6", "BOOL", f"Unit {k} ignitor", ("station", u + "IgnitorCmd"))
    io(U + "SpeedRef", f"%QW{2 * (k - 1)}", "REAL", f"Unit {k} power turbine speed reference", ("station", u + "SpeedRef"), 0.1, "%")
    io(U + "ASV_CloseDemand", f"%QW{2 * (k - 1) + 1}", "REAL",
       f"Unit {k} anti-surge valve CLOSE demand (100 - % open; 0 = fully open, so the valve fails open)", ("station", u + "RecycleCloseCmd"), 0.1, "%")
# station feedback (discrete inputs)
io("ZSO101_SV", "%IX0.0", "BOOL", "SV-101 open limit", ("station", "svOpen"))
io("ZSC101_SV", "%IX0.1", "BOOL", "SV-101 closed limit", ("station", "svClosed"))
io("ZSO102_DV", "%IX0.2", "BOOL", "DV-102 open limit", ("station", "dvOpen"))
io("ZSC102_DV", "%IX0.3", "BOOL", "DV-102 closed limit", ("station", "dvClosed"))
io("ZSO103_BV", "%IX0.4", "BOOL", "BV-103 bypass open limit", ("station", "bvOpen"))
io("ZSC103_BV", "%IX0.5", "BOOL", "BV-103 bypass closed limit", ("station", "bvClosed"))
io("ZSC104_BDV", "%IX0.6", "BOOL", "BDV-104 blowdown closed limit", ("station", "bdvClosed"))
io("LSHH110", "%IX0.7", "BOOL", "LSHH-110 scrubber high-high level (TRUE = high-high)", ("station", "lshh"))
io("ZSO105_PSV", "%IX1.0", "BOOL", "PSV-105 lifting (position switch)", ("station", "psvOpen"))
for k in (1, 2):
    u, b, U = f"u{k}", k + 1, f"U{k}_"
    io(U + "ZSO_USV", f"%IX{b}.0", "BOOL", f"Unit {k} suction valve open limit", ("station", u + "UsvOpen"))
    io(U + "ZSC_USV", f"%IX{b}.1", "BOOL", f"Unit {k} suction valve closed limit", ("station", u + "UsvClosed"))
    io(U + "ZSO_UDV", f"%IX{b}.2", "BOOL", f"Unit {k} discharge valve open limit", ("station", u + "UdvOpen"))
    io(U + "ZSC_UDV", f"%IX{b}.3", "BOOL", f"Unit {k} discharge valve closed limit", ("station", u + "UdvClosed"))
    io(U + "ZSC_Vent", f"%IX{b}.4", "BOOL", f"Unit {k} case vent closed limit", ("station", u + "VentClosed"))
    io(U + "BE_Flame", f"%IX{b}.5", "BOOL", f"Unit {k} flame detector", ("station", u + "Flame"))
# station analogs (input registers)
io("PT100_Upstream", "%IW0", "REAL", "PT-100 upstream mainline pressure", ("station", "pt100"), 0.1, "psig")
io("PT101_Suction", "%IW1", "REAL", "PT-101 station suction header pressure", ("station", "pt101"), 0.1, "psig")
io("PT102_Discharge", "%IW2", "REAL", "PT-102 station discharge header pressure", ("station", "pt102"), 0.1, "psig")
io("PT103_Mainline", "%IW3", "REAL", "PT-103 downstream mainline pressure", ("station", "pt103"), 0.1, "psig")
io("FT104_Station", "%IW4", "REAL", "FT-104 station throughput", ("station", "ft104"), 0.1, "MMSCFD")
io("TT105_Discharge", "%IW5", "REAL", "TT-105 station discharge temperature, after the aftercooler", ("station", "tt105"), 0.1, "F")
io("LT110_Scrubber", "%IW6", "REAL", "LT-110 scrubber liquid level", ("station", "lt110"), 0.1, "%")
io("FT106_Delivery", "%IW7", "REAL", "FT-106 delivery to the downstream line", ("station", "ft106"), 0.1, "MMSCFD")
for k in (1, 2):
    u, base, U = f"u{k}", 10 * k, f"U{k}_"
    io(U + "SE_Speed", f"%IW{base}", "REAL", f"Unit {k} power turbine speed", ("station", u + "Speed"), 0.1, "%")
    io(U + "FT_Flow", f"%IW{base + 1}", "REAL", f"Unit {k} compressor flow (anti-surge flow element)", ("station", u + "Flow"), 0.1, "MMSCFD")
    io(U + "PT_Suction", f"%IW{base + 2}", "REAL", f"Unit {k} compressor suction pressure", ("station", u + "Ps"), 0.1, "psig")
    io(U + "PT_Discharge", f"%IW{base + 3}", "REAL", f"Unit {k} compressor discharge pressure", ("station", u + "Pd"), 0.1, "psig")
    io(U + "TT_Discharge", f"%IW{base + 4}", "REAL", f"Unit {k} compressor discharge temperature", ("station", u + "Td"), 0.1, "F")
    io(U + "VT_Vibration", f"%IW{base + 5}", "REAL", f"Unit {k} shaft vibration", ("station", u + "Vib"), 0.01, "mils")
    io(U + "PT_LubeOil", f"%IW{base + 6}", "REAL", f"Unit {k} lube oil header pressure", ("station", u + "Lube"), 0.1, "psig")
    io(U + "TT_T5", f"%IW{base + 7}", "REAL", f"Unit {k} turbine exhaust temperature (T5)", ("station", u + "T5"), 1.0, "F")
    io(U + "ZT_ASV", f"%IW{base + 8}", "REAL", f"Unit {k} anti-surge valve position (% open)", ("station", u + "RecyclePos"), 0.1, "%")

# --------------------------------------------------------------------------------------------------------------
# The control panel: one long panel facing the yard, with a station section and a section per unit.
# Each device: (id, package, name, x, y, params, io row or None). Positions are filled in below.
# --------------------------------------------------------------------------------------------------------------
PANEL_Z = 6.6            # panel centre (z); its front face is at PANEL_Z + 0.075
FACE = PANEL_Z + 0.075
DEVICES = []


def dev(id, pkg, name, x, y, params, tag=None, addr=None, typ="BOOL", desc="", param="tag", scale=None, unit="", z_off=0.0):
    DEVICES.append(dict(id=id, pkg=pkg, name=name, pos=[round(x, 3), round(y, 3), round(FACE + z_off, 3)], params=params))
    if tag:
        params[param] = addr
        io(tag, addr, typ, desc, ("dev", id, param), scale, unit)


def button(id, text, color, x, y, tag, addr, desc, nc=False):
    p = {"emergencyStop": False, "text": text, "buttonColor": color, "momentary": True, "startPressed": False, "startStruck": False,
         "normallyClosed": nc, "lampSource": "press", "tag": "", "lampTag": ""}
    dev(id, "oip.push-button", desc, x, y, p, tag, addr, desc=desc, z_off=0.03)


def estop(id, text, x, y, tag, addr, desc, z=None):
    p = {"emergencyStop": True, "text": text, "buttonColor": "#b3140f", "momentary": True, "startPressed": False, "startStruck": False,
         "normallyClosed": False, "lampSource": "press", "tag": "", "lampTag": ""}
    dev(id, "oip.push-button", desc, x, y, p, tag, addr, desc=desc, z_off=0.03)
    if z is not None:
        DEVICES[-1]["pos"][2] = z


def selector(id, left, right, x, y, tag, addr, desc, start_right=False):
    p = {"leftText": left, "rightText": right, "right": start_right, "leftTag": "", "rightTag": ""}
    dev(id, "user.selector-switch", desc, x, y, p, tag, addr, desc=desc, param="rightTag")


def pilot(id, text, color, x, y, tag, addr, desc):
    dev(id, "user.pilot-light", desc, x, y, {"text": text, "color": color, "tag": ""}, tag, addr, desc=desc)


def display(id, text, x, y, tag, addr, desc, unit=""):
    dev(id, "user.digital-display", desc, x, y, {"text": text, "decimals": 0, "tag": ""}, tag, addr, typ="INT", desc=desc, unit=unit)


def st_states(rel):
    """the INT constants of the first VAR CONSTANT block of a Nautilus ST file, as "0=DOWN;1=PRESSURIZING;...", so a
    state-text display and the PLC can't disagree"""
    src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "nautilus", rel)).read()
    block = src[src.index("VAR CONSTANT"):]
    block = block[:block.index("END_VAR")]
    return ";".join(f"{v}={n}" for n, v in re.findall(r"(\w+)\s*:\s*INT\s*:=\s*(\d+)\s*;", block))


STEP_NAMES = st_states("lib/unit_sequencer.st")
STATION_STATES = st_states("sequence.st")
FIRST_OUTS = st_states("lib/unit_protection.ld")


def step_display(id, x, y, tag, addr, desc, states=None):
    """a step or state number decoded to its constant name; reads the same output the number display shows"""
    DEVICES.append(dict(id=id, pkg="user.step-display", name=desc, pos=[round(x, 3), round(y, 3), round(FACE, 3)],
                        params={"states": states or STEP_NAMES, "tag": addr}))


# station section
SX0, STEP = -4.86, 0.14
for i, (tag, text, desc, unit) in enumerate([
        ("D_Suction", "SUCT PSIG", "panel display: station suction pressure", "psig"),
        ("D_Discharge", "DISCH PSIG", "panel display: station discharge pressure", "psig"),
        ("D_Mainline", "LINE PSIG", "panel display: downstream mainline pressure", "psig"),
        ("D_Flow", "FLOW MMSCFD", "panel display: station throughput", "MMSCFD"),
        ("D_DischTemp", "DISCH F", "panel display: station discharge temperature", "F"),
        ("D_Setpoint", "DISCH SP", "panel display: discharge pressure setpoint", "psig"),
        ("D_Scrubber", "SCRUB %", "panel display: scrubber level", "%"),
        ("D_StationState", "STATION", "panel display: station state (0 down, 1 pressurizing, 2 ready, 3 online, 4 stopping, 9 ESD)", "")]):
    display(f"d_{tag.lower()}", text, SX0 + i * STEP, 1.6, tag, f"%QW{10 + i}", desc, unit)
    if tag == "D_StationState":   # its name, in the gap between the displays and the lamps
        step_display("d_stationstate_text", SX0 + i * STEP, 1.556, tag, f"%QW{10 + i}",
                     f"panel display: station state name (decodes %QW{10 + i})", STATION_STATES)
for i, (tag, text, color, desc) in enumerate([
        ("L_StationOnline", "ONLINE", "green", "lamp: station online (a unit is loaded)"),
        ("L_ESD", "ESD", "red", "lamp: station ESD"),
        ("L_GasDetected", "GAS", "yellow", "lamp: combustible gas detected"),
        ("L_FireDetected", "FIRE", "red", "lamp: fire detected"),
        ("L_ScrubberHigh", "SCRUB HI", "yellow", "lamp: scrubber high level"),
        ("L_BypassOpen", "BYPASS", "white", "lamp: station bypass open"),
        ("L_PSVLifting", "PSV", "red", "lamp: PSV-105 lifting"),
        ("L_HighDischarge", "HI DISCH", "yellow", "lamp: high discharge pressure")]):
    pilot(f"l_{tag.lower()}", text, color, SX0 + i * STEP, 1.45, tag, f"%QX4.{i}", desc)
# %QX4 is full, so the ninth station lamp starts %QX7
pilot("l_l_suctionoverride", "SUCT OVR", "white", SX0 + 8 * STEP, 1.45, "L_SuctionOverride", "%QX7.0",
      "lamp: suction override (PIC-101 is limiting station load)")
button("pb_station_start", "STN START", "#1f9d3a", SX0, 1.3, "PB_StationStart", "%IX4.0", "STATION START pushbutton")
button("pb_station_stop", "STN STOP", "#cc2222", SX0 + STEP, 1.3, "PB_StationStop_NC", "%IX4.1",
       "STATION STOP pushbutton (normally closed: FALSE while pressed)", nc=True)
button("pb_reset", "RESET", "#2255cc", SX0 + 2 * STEP, 1.3, "PB_Reset", "%IX4.4", "RESET pushbutton (ESD and unit trips)")
button("pb_sp_up", "SP +10", "#e8e8e8", SX0 + 3 * STEP, 1.3, "PB_SetpointUp", "%IX4.5", "discharge setpoint +10 psi")
button("pb_sp_down", "SP -10", "#e8e8e8", SX0 + 4 * STEP, 1.3, "PB_SetpointDown", "%IX4.6", "discharge setpoint -10 psi")
selector("ss_lead", "LEAD U1", "LEAD U2", SX0, 1.13, "SS_LeadUnit2", "%IX5.1", "lead unit selector (TRUE = unit 2 leads)")
selector("ss_auto", "MAN", "AUTO", SX0 + STEP, 1.13, "SS_AutoSequence", "%IX5.2", "lead/lag selector (TRUE = AUTO sequencing)", start_right=True)
selector("gd201", "NORMAL", "GAS", SX0 + 3 * STEP, 1.13, "GD201_Gas", "%IX4.7",
         "GD-201 combustible gas detector at 40 % LEL (the selector stands in for it: GAS = detected)")
selector("fd202", "NORMAL", "FIRE", SX0 + 4 * STEP, 1.13, "FD202_Fire", "%IX5.0",
         "FD-202 UV/IR flame detector in the compressor building (the selector stands in for it: FIRE = detected)")
estop("esd1", "ESD 1", SX0 + 6 * STEP, 1.13, "ESD1_PB_NC", "%IX4.2", "ESD-1 station emergency shutdown, panel (TRUE while released)")
# unit sections
for k, ux0 in ((1, -2.9), (2, -1.9)):   # each section spans 6 columns, between the dividers at x -3.0 and -1.99
    U = f"U{k}_"
    # i fixes the Modbus address (%QW 10k+i); col is the panel column. 1ST OUT skips column 4 so the 0.26 m name
    # readouts under STEP and 1ST OUT (wider than the 0.14 m column pitch) don't overlap
    for i, (tag, text, desc, unit, col) in enumerate([
            ("D_Speed", f"U{k} SPEED %", "speed", "%", 0),
            ("D_ASV", f"U{k} ASV %", "anti-surge valve position", "%", 1),
            ("D_Margin", f"U{k} MARGIN %", "surge margin", "%", 2),
            ("D_Step", f"U{k} STEP", "start/stop sequence step", "", 3),
            ("D_FirstOut", f"U{k} 1ST OUT", "first-out shutdown code", "", 5)]):
        x, addr = ux0 + col * STEP, f"%QW{10 + 10 * k + i}"
        display(f"u{k}_{tag.lower()}", text, x, 1.6, U + tag, addr, f"panel display: unit {k} {desc}", unit)
        if tag == "D_Step":   # its name, in the gap between the displays and the lamps
            step_display(f"u{k}_d_steptext", x, 1.556, U + tag, addr,
                         f"panel display: unit {k} sequence step name (decodes {addr})")
        if tag == "D_FirstOut":
            step_display(f"u{k}_d_firstouttext", x, 1.556, U + tag, addr,
                         f"panel display: unit {k} first-out cause name (decodes {addr})", FIRST_OUTS)
    for i, (tag, text, color, desc) in enumerate([
            ("L_Running", "RUNNING", "green", "running (in its start/stop sequence)"),
            ("L_Loaded", "LOADED", "blue", "loaded (on the line)"),
            ("L_Alarm", "ALARM", "yellow", "alarm"),
            ("L_Shutdown", "SHUTDOWN", "red", "shut down (locked out until RESET)"),
            ("L_Recycle", "RECYCLE", "white", "anti-surge valve open")]):
        pilot(f"u{k}_{tag.lower()}", text, color, ux0 + i * STEP, 1.45, U + tag, f"%QX{4 + k}.{i}", f"lamp: unit {k} {desc}")
    button(f"u{k}_pb_start", f"U{k} START", "#1f9d3a", ux0, 1.3, U + "PB_Start", f"%IX6.{2 * (k - 1)}", f"Unit {k} START pushbutton")
    button(f"u{k}_pb_stop", f"U{k} STOP", "#cc2222", ux0 + STEP, 1.3, U + "PB_Stop_NC", f"%IX6.{2 * (k - 1) + 1}",
           f"Unit {k} STOP pushbutton (normally closed: FALSE while pressed)", nc=True)
# stack light on top of the panel, centred on its length (the panel box spans x -5.1 to -1.0, top at y 1.8), and
# ESD-2 on a post by the yard gate
DEVICES.append(dict(id="stack", pkg="oip.stack-light", name="Station stack light (green online, amber alarm, red ESD or a unit shut down)",
                    pos=[-3.05, 1.8, PANEL_Z], params={"segments": 3, "value": 0, "tag": "%QW40"}))
io("StackLight", "%QW40", "INT", "stack light bitmask: 1 green online, 2 amber alarm, 4 red ESD or a unit shut down", ("dev", "stack", "tag"))
estop("esd2", "ESD 2", 13.0, 1.25, "ESD2_PB_NC", "%IX4.3", "ESD-2 emergency shutdown at the yard gate (TRUE while released)", z=5.0 + 0.075 + 0.03)

# --------------------------------------------------------------------------------------------------------------
# write the scene
# --------------------------------------------------------------------------------------------------------------
station_params = {
    "title": "COMPRESSOR STATION 410", "u1Plate": "UNIT 1  GT-1 / C-1", "u2Plate": "UNIT 2  GT-2 / C-2",
    "demandMode": "swing", "demand": 80, "swingLow": 40, "swingHigh": 115, "swingPeriod": 480, "upstreamPsig": 760,
    "ambientF": 92, "liquidRate": 0.5, "psvSet": 1010, "u1Fault": "none", "u2Fault": "none", "slug": "no", "fanFail": "no",
}
for r in IO:
    if r["owner"][0] == "station":
        station_params[r["owner"][1]] = r["addr"]
parts = [
    {"id": "station", "name": "Compressor Station 410 (two gas-turbine centrifugal units)", "type": "part",
     "packageId": "user.compressor-station", "position": [0, 0, 0], "rotationY": 0, "params": station_params},
    {"id": "panel", "name": "Station control panel", "type": "part", "packageId": "oip.shape", "position": [-3.05, 0, PANEL_Z],
     "rotationY": 0, "params": {"shape": "box", "length": 4.1, "width": 0.15, "height": 1.8, "sides": 20, "color": "#4f5b66", "solid": True}},
    {"id": "panel_div1", "name": "Panel divider (station | unit 1)", "type": "part", "packageId": "oip.shape", "position": [-3.0, 0.9, FACE + 0.005],
     "rotationY": 0, "params": {"shape": "box", "length": 0.03, "width": 0.01, "height": 0.85, "sides": 20, "color": "#d0d4d8", "solid": False}},
    {"id": "panel_div2", "name": "Panel divider (unit 1 | unit 2)", "type": "part", "packageId": "oip.shape", "position": [-1.99, 0.9, FACE + 0.005],
     "rotationY": 0, "params": {"shape": "box", "length": 0.03, "width": 0.01, "height": 0.85, "sides": 20, "color": "#d0d4d8", "solid": False}},
    {"id": "esd2_post", "name": "ESD-2 post at the yard gate", "type": "part", "packageId": "oip.shape", "position": [13.0, 0, 5.0],
     "rotationY": 0, "params": {"shape": "box", "length": 0.25, "width": 0.15, "height": 1.4, "sides": 20, "color": "#e3b20f", "solid": True}},
]
for d in DEVICES:
    parts.append({"id": d["id"], "name": d["name"], "type": "part", "packageId": d["pkg"], "position": d["pos"], "rotationY": 0,
                  "params": d["params"]})
scene = {"version": 4, "units": "metric", "plcs": [{"name": "PLC1", "runsOn": "plc", "protocol": "serve", "connect": True}], "parts": parts}
json.dump(scene, open(os.path.join(ROOT, "oip", "scene.json"), "w"), indent=1)
project = {"version": 7, "name": "Compressor Station (Nautilus)",
           "packages": ["parts/user.compressor-station", "parts/oip.shape", "parts/oip.push-button", "parts/oip.stack-light",
                        "parts/user.pilot-light", "parts/user.digital-display", "parts/user.selector-switch",
                        "parts/user.step-display"],
           "scene": "scene.json"}
json.dump(project, open(os.path.join(ROOT, "oip", "project.json"), "w"), indent=2)

# --------------------------------------------------------------------------------------------------------------
# check the map: no address used twice, every address well formed
# --------------------------------------------------------------------------------------------------------------
import re


def modbus(addr):
    m = re.fullmatch(r"%([IQ])([XW])(\d+)(?:\.(\d))?", addr)
    assert m, addr
    io_, kind, a, bit = m.groups()
    if kind == "X":
        assert bit is not None, addr
        return ("discrete" if io_ == "I" else "coil"), int(a) * 8 + int(bit)
    return ("input" if io_ == "I" else "holding"), int(a)


seen = {}
for r in IO:
    key = modbus(r["addr"])
    assert key not in seen, f"{r['addr']} used by {seen[key]} and {r['tag']}"
    seen[key] = r["tag"]
    assert (key[0] in ("coil", "discrete")) == (r["type"] == "BOOL"), r["tag"]
tags = [r["tag"] for r in IO]
assert len(tags) == len(set(tags)), "duplicate tag"

# --------------------------------------------------------------------------------------------------------------
# Nautilus: Modbus manifest and I/O tags
# --------------------------------------------------------------------------------------------------------------
order = {"discrete": 0, "input": 1, "coil": 2, "holding": 3}
rows = sorted(IO, key=lambda r: (order[modbus(r["addr"])[0]], modbus(r["addr"])[1]))
lines = [
    "# GENERATED by tools/build_project.py from its I/O map. Edit the map there, not this file.",
    "# Open Industry Project (OIP) is the Modbus TCP server: desktop app, Simulation > PLC Controllers, PLC1, port 5020.",
    "# %IXb.n = discrete b*8+n, %QXb.n = coil b*8+n, %IWn = input register n, %QWn = holding register n.",
    "# Analogs travel as int16 counts; scale: turns them into engineering units (REAL) both ways.",
    "# Set host to the computer running OIP (127.0.0.1 when both run on one machine).",
    "sources:",
    f"  - {{ id: oip, host: {OIP_HOST}, port: {OIP_PORT}, unitid: 1, wordorder: little, timeout: 200ms, retrymin: 100ms, retrymax: 1s }}",
    "tags:",
]
last = None
for r in rows:
    table, a = modbus(r["addr"])
    if table != last:
        lines.append(f"  # {table}: " + {"discrete": "PLC inputs from OIP (limit switches, detectors, panel buttons)",
                                        "input": "PLC inputs from OIP (transmitters)",
                                        "coil": "PLC outputs to OIP (valves, motors, lamps)",
                                        "holding": "PLC outputs to OIP (speed and valve demands, panel displays, stack light)"}[table])
        last = table
    fmt = "bool" if r["type"] == "BOOL" else "int16"
    extra = f", scale: {r['scale']}" if r["scale"] is not None else ""
    w = ", writable: true, writeonly: true, rewrite: 100ms" if table in ("coil", "holding") else ""
    lines.append(f"  - {{ name: {r['tag']}, source: oip, table: {table}, address: {a}, format: {fmt}{extra}{w} }}   # {r['addr']}")
open(os.path.join(ROOT, "nautilus", "modbus_manifest.yaml"), "w").write("\n".join(lines) + "\n")

tl = ["# GENERATED by tools/build_project.py from its I/O map. Edit the map there, not this file.",
      "# Every Modbus-bound tag: inputs from OIP, outputs to OIP. Analogs are REAL in engineering units."]
for r in rows:
    table, _ = modbus(r["addr"])
    role = "input" if table in ("discrete", "input") else "output"
    init = {"BOOL": "false", "INT": "0", "REAL": "0.0"}[r["type"]]
    # a normally-closed stop or an E-stop reads TRUE at rest; start there, so a test without a panel is not stopped
    if r["tag"].endswith("_NC"):
        init = "true"
    unit = f', unit: "{r["unit"]}"' if r["unit"] else ""
    desc = r["desc"].replace('"', "'")
    tl.append(f'  - {{ name: {r["tag"]}, role: {role}, type: {r["type"]}, init: {init}{unit}, desc: "{r["addr"]} {desc}" }}')
open(os.path.join(ROOT, "nautilus", "tags", "io.yaml"), "w").write("\n".join(tl) + "\n")

with open(os.path.join(ROOT, "oip", "oip_io_map.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["address", "modbus table", "modbus address", "direction", "nautilus tag", "type", "scale", "unit", "part", "parameter", "description"])
    for r in rows:
        table, a = modbus(r["addr"])
        part, param = ("station", r["owner"][1]) if r["owner"][0] == "station" else (r["owner"][1], r["owner"][2])
        w.writerow([r["addr"], table, a, "PLC reads" if table in ("discrete", "input") else "PLC writes", r["tag"], r["type"],
                    r["scale"] or "", r["unit"], part, param, r["desc"]])
print(f"wrote scene ({len(parts)} parts), project.json, oip_io_map.csv, modbus_manifest.yaml and tags/io.yaml ({len(IO)} tags)")
