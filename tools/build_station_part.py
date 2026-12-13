#!/usr/bin/env python3
"""Write oip/parts/user.compressor-station/manifest.json, the rig for the compressor station.

Run from the project folder:  python3 tools/build_station_part.py

Part-local metres, origin on the ground at the middle of the yard, +Y up, front = +Z (toward the control panels).
The mainline runs along X at the back (z = -7), with gas flowing toward +X. The station yard sits in front of it:
the suction lateral and SV-101 at x = -9, the V-110 scrubber, the suction header, two compressor units running
along Z (compressor at the back, gas turbine and exhaust stack in front), the discharge header, the E-301
aftercooler, and the discharge lateral and DV-102 at x = +10. BV-103 bypasses the yard on the mainline.

Constants marked "behavior" must match oip/parts/user.compressor-station/behavior.js. tools/test_part.js checks
that every joint and lamp the behavior drives exists here, and that each joint's range matches."""
import json
import os

H = 1.5708
# ---- shared with behavior.js -------------------------------------------------------------------------------------
VALVE_STROKE, RC_STROKE, LG_SPAN, PLUME_RISE = 0.12, 0.2, 1.5, 2.5      # behavior
UNIT_X = [-4.0, 1.5]                                                    # behavior
# ---- layout ------------------------------------------------------------------------------------------------------
MAIN_Y, MAIN_Z, MAIN_R, MAIN_X0, MAIN_X1 = 0.9, -7.0, 0.25, -14.0, 14.0
SUC_X, DIS_X, BV_X = -9.0, 10.0, 0.5
LAT_R, HDR_R, UP_R, RC_R = 0.2, 0.18, 0.12, 0.08
SCR_X, SCR_Z, SCR_R, SCR_Y0, SCR_H = -9.0, -2.3, 0.6, 0.4, 3.0
HS_Y, HS_Z, HS_X0 = 0.8, -2.3, -7.8          # suction header
HD_Y, HD_Z, HD_X0, HD_X1 = 2.3, -3.4, -4.3, 7.0   # discharge header
AC_X0, AC_X1 = 7.0, 9.4                      # aftercooler
BD_X, BD_Z, BD_TOP = -6.5, -4.4, 7.0         # blowdown stack
PSV_X, PSV_TOP = 5.5, 5.0
VALVE_SV_Z = -5.3

GAS = [0.86, 0.74, 0.22]       # aboveground gas piping, painted yellow
PIPE = [0.62, 0.64, 0.66]
DARK = [0.12, 0.13, 0.15]
STEEL = [0.72, 0.74, 0.78]
CONCRETE = [0.55, 0.55, 0.53]
GRAVEL = [0.42, 0.41, 0.38]
VALVE = [0.12, 0.42, 0.75]
ACTUATOR = [0.85, 0.85, 0.82]
CASE = [0.25, 0.36, 0.52]
TURB = [0.68, 0.70, 0.74]
MARK = [0.1, 0.95, 1.0]
PUFF = [0.92, 0.93, 0.95]
HAZE = [0.78, 0.78, 0.8]

links, joints = [], []
LABELS = {}   # Labels param -> its default text; written into behavior.js between the LABELS markers


def add(*ls):
    for l in ls:
        links.append(l)


def box(name, size, off, color, parent=None, **kw):
    l = {"name": name, "shape": {"kind": "box", "size": [round(v, 4) for v in size]}, "offset": [round(v, 4) for v in off],
         "color": color, "collision": "none"}
    if parent:
        l["parent"] = parent
    l.update(kw)
    return l


def cyl(name, r, h, off, color, parent=None, rot=None, **kw):
    l = {"name": name, "shape": {"kind": "cylinder", "radius": r, "height": round(h, 4)}, "offset": [round(v, 4) for v in off],
         "color": color, "collision": "none", "metalness": 0.4, "roughness": 0.5}
    if parent:
        l["parent"] = parent
    if rot:
        l["rotation"] = rot
    l.update(kw)
    return l


def frame(name, off, parent=None, **kw):
    l = {"name": name, "shape": {"kind": "frame"}, "offset": [round(v, 4) for v in off]}
    if parent:
        l["parent"] = parent
    l.update(kw)
    return l


def plate(name, param, size, off, color=(1, 1, 1)):
    """static text from a string param"""
    return {"name": name, "shape": {"kind": "label", "textParam": param, "size": size}, "offset": [round(v, 4) for v in off],
            "color": list(color), "collision": "none"}


def readout(name, key, size, off, color=(0.3, 1, 0.45)):
    """live text the behavior publishes with ctx.display(key, text)"""
    return {"name": name, "shape": {"kind": "label", "textFrom": key, "size": size}, "offset": [round(v, 4) for v in off],
            "color": list(color), "collision": "none"}


def lamp(name, lamp_name, r, off, on, off_color, rot=(H, 0, 0)):
    return {"name": name, "shape": {"kind": "cylinder", "radius": r, "height": 0.02}, "offset": [round(v, 4) for v in off],
            "rotation": list(rot), "collision": "none", "lamps": [{"name": lamp_name, "emissive": on, "offColor": off_color}]}


def xpipe(name, x0, x1, y, z, r, color=GAS):
    return cyl(name, r, abs(x1 - x0), [(x0 + x1) / 2, y, z], color, rot=[0, 0, H])


def zpipe(name, z0, z1, x, y, r, color=GAS):
    return cyl(name, r, abs(z1 - z0), [x, y, (z0 + z1) / 2], color, rot=[H, 0, 0])


def ypipe(name, y0, y1, x, z, r, color=GAS):
    return cyl(name, r, abs(y1 - y0), [x, (y0 + y1) / 2, z], color)


def tag(name, key, text, off, h=0.13, w=None):
    """a dark board with a static name label; the text is a 'Labels' param of the part (written into behavior.js)"""
    w = w or max(0.45, 0.075 * len(text))
    LABELS[key] = text
    return [box(f"{name}_tb", [w + 0.05, h + 0.05, 0.03], off, DARK),
            plate(f"{name}_tl", key, [w, h], [off[0], off[1], off[2] + 0.02])]


def leader(name, a, b, t=0.025):
    """a thin bar between two points that differ along one axis, from a label to what it names"""
    size = [abs(b[i] - a[i]) or t for i in range(3)]
    return box(name, size, [(a[i] + b[i]) / 2 for i in range(3)], STEEL)


def stem(name, s, stroke, out_end, parent, axis):
    """a stem long enough to stay in the bonnet/body over the whole stroke: in its joint frame it runs from
    -(stroke + 0.03) (inside the valve when closed) to out_end (inside the actuator); axis 'y' or '-x'"""
    lo, hi = -(stroke + 0.03), out_end
    c, h = (lo + hi) / 2, hi - lo
    if axis == "y":
        return cyl(name, 0.02 * s, h, [0, c, 0], STEEL, parent=parent)
    sign = -1 if axis == "-x" else 1
    return cyl(name, 0.02 * s, h, [sign * c, 0, 0], STEEL, parent=parent, rot=[0, 0, H])


def valve(name, x, y, z, r, axis="x", plate_param=None, scale=1.0, stem_dir="y", text=None, plate_at=None,
          pct_dy=None):
    """a gate valve with a rising stem and actuator on joint <name>, and an open (green) / closed (red) indicator.
    axis: the pipe direction ('x', 'z' or 'y'); stem_dir: 'y' rises, '-x' slides out sideways (for a vertical pipe).
    plate_param names an existing plate param; text makes a new Labels param <name>Lbl. plate_at = (dx, dy) moves
    the plate off the valve, where the valve body or something in front would hide it. pct_dy adds a live
    '% open' readout (display key <name>, like the ASV's) that far above (+) or below (-) the plate."""
    s = scale
    bw = max(2.2 * r, 0.22) * s
    out = [box(f"{name}_body", [bw if axis != "x" else bw * 1.3, bw, bw if axis != "z" else bw * 1.3], [x, y, z], VALVE,
               metalness=0.5, roughness=0.4)]
    if stem_dir == "y":
        out += [cyl(f"{name}_bonnet", 0.05 * s, 0.25 * s, [x, y + bw / 2 + 0.12 * s, z], DARK),
                frame(name, [x, y + bw / 2 + 0.25 * s, z]),
                stem(f"{name}_stem", s, VALVE_STROKE, 0.2 * s, name, "y"),
                cyl(f"{name}_act", 0.14 * s, 0.3 * s, [0, 0.3 * s, 0], ACTUATOR, parent=name)]
        ind = [x + bw / 2 + 0.1 * s, y + 0.05, z]
    else:  # sideways stem along -X
        out += [cyl(f"{name}_bonnet", 0.05 * s, 0.25 * s, [x - bw / 2 - 0.12 * s, y, z], DARK, rot=[0, 0, H]),
                frame(name, [x - bw / 2 - 0.25 * s, y, z]),
                stem(f"{name}_stem", s, VALVE_STROKE, 0.2 * s, name, "-x"),
                cyl(f"{name}_act", 0.14 * s, 0.3 * s, [-0.3 * s, 0, 0], ACTUATOR, parent=name, rot=[0, 0, H])]
        ind = [x, y + bw / 2 + 0.12 * s, z]
    out += [box(f"{name}_ind", [0.14, 0.24, 0.1], ind, DARK),
            lamp(f"{name}_lo", name + "_o", 0.035, [ind[0], ind[1] + 0.055, ind[2] + 0.055], [0.1, 1, 0.2], [0.02, 0.18, 0.04]),
            lamp(f"{name}_lc", name + "_c", 0.035, [ind[0], ind[1] - 0.055, ind[2] + 0.055], [1, 0.12, 0.08], [0.2, 0.03, 0.02])]
    zf = z + (bw / 2 + 0.05 if axis != "z" else bw * 0.65 + 0.05)
    px, py = (x + plate_at[0], y + plate_at[1]) if plate_at else (x, y - bw / 2 - 0.2)
    if plate_param:
        out += [box(f"{name}_pb", [0.9, 0.17, 0.03], [px, py, zf], DARK),
                plate(f"{name}_pl", plate_param, [0.85, 0.13], [px, py, zf + 0.02])]
    elif text:
        out += tag(name, name + "Lbl", text, [px, py, zf])
    if pct_dy is not None:
        out += [box(f"{name}_pctb", [0.9, 0.2, 0.03], [px, py + pct_dy, zf], DARK),
                readout(f"{name}_pct", name, [0.85, 0.14], [px, py + pct_dy, zf + 0.02], color=(1, 0.75, 0.2))]
    joints.append({"name": name, "link": name, "type": "prismatic", "axis": [0, 1, 0] if stem_dir == "y" else [-1, 0, 0],
                   "min": 0, "max": VALVE_STROKE})
    return out


def markers(path, start, axis, length, r, out_dir):
    """three flow markers riding on the outside of a pipe, moving along axis on joints <path>1..3"""
    res = []
    off = [start[i] + out_dir[i] * (r + 0.05) for i in range(3)]
    size = [0.26 if a else 0.07 for a in axis]
    size = [size[i] if axis[i] else (0.04 if out_dir[i] else 0.12) for i in range(3)]
    for i in (1, 2, 3):
        n = f"{path}{i}"
        res.append(frame(n, off))
        res.append(box(f"{n}_m", size, [0, 0, 0], MARK, parent=n))
        joints.append({"name": n, "link": n, "type": "prismatic", "axis": axis, "min": 0, "max": length})
    return res


def puffs(name, x, top, z, r, color, opacity):
    """three puffs parked inside a stack top, rising out of it on joints <name>1..3"""
    res = []
    for i in (1, 2, 3):
        n = f"{name}{i}"
        res.append(frame(n, [x, top - 0.35, z]))
        res.append(cyl(f"{n}_p", r, 0.3, [0, 0, 0], color, parent=n, opacity=opacity, metalness=0.0, roughness=1.0))
        joints.append({"name": n, "link": n, "type": "prismatic", "axis": [0, 1, 0], "min": 0, "max": PLUME_RISE})
    return res


def gauge(name, key, x, y, z, w=1.6):
    """a readout board on a post"""
    return [box(f"{name}_post", [0.06, y - 0.12, 0.06], [x, (y - 0.12) / 2, z - 0.05], STEEL),
            box(f"{name}_board", [w, 0.22, 0.04], [x, y, z], DARK),
            readout(f"{name}_txt", key, [w - 0.06, 0.15], [x, y, z + 0.025])]


def spinner(name, off, axis, r, length, color, rot=None):
    """a frame on a revolute joint with a hub and a contrasting stripe, so its turning shows"""
    res = [frame(name, off),
           cyl(f"{name}_hub", r, length, [0, 0, 0], color, parent=name, rot=rot),
           box(f"{name}_stripe", [0.04 if axis[0] == 0 else length + 0.01, 2 * r + 0.02 if axis[1] == 0 else length + 0.01,
                                  0.04 if axis[2] == 0 else length + 0.01] if axis != [0, 1, 0] else [2 * r + 0.02, 0.05, 0.05],
               [0, 0, 0], [0.98, 0.85, 0.1], parent=name)]
    joints.append({"name": name, "link": name, "type": "revolute", "axis": axis, "min": -3.1416, "max": 3.1416})
    return res


# =========================== the ground, the mainline and the station valves ===================================
add(box("pad", [30, 0.1, 12.5], [0, -0.05, -1.5], GRAVEL, roughness=1.0, metalness=0.0))
add(xpipe("main", MAIN_X0, MAIN_X1, MAIN_Y, MAIN_Z, MAIN_R))
for i, x in enumerate(range(-13, 14, 3)):
    add(box(f"main_sup{i}", [0.3, MAIN_Y - MAIN_R, 0.7], [x, (MAIN_Y - MAIN_R) / 2, MAIN_Z], CONCRETE))
add(box("tee_s", [0.62, 0.62, 0.62], [SUC_X, MAIN_Y, MAIN_Z], GAS), box("tee_d", [0.62, 0.62, 0.62], [DIS_X, MAIN_Y, MAIN_Z], GAS))
add(box("arrow_up_pb", [2.6, 0.2, 0.03], [MAIN_X0 + 1.6, MAIN_Y + 0.55, MAIN_Z + 0.02], DARK),
    plate("arrow_up_pl", "upPlate", [2.5, 0.15], [MAIN_X0 + 1.6, MAIN_Y + 0.55, MAIN_Z + 0.04]),
    box("arrow_dn_pb", [2.9, 0.2, 0.03], [MAIN_X1 - 1.7, MAIN_Y + 0.55, MAIN_Z + 0.02], DARK),
    plate("arrow_dn_pl", "dnPlate", [2.8, 0.15], [MAIN_X1 - 1.7, MAIN_Y + 0.55, MAIN_Z + 0.04]))
add(*valve("bv", BV_X, MAIN_Y, MAIN_Z, MAIN_R, "x", "bvPlate", scale=1.4))
add(*markers("mainUp", [MAIN_X0, MAIN_Y, MAIN_Z], [1, 0, 0], 5.0, MAIN_R, [0, 1, 0]))
add(*markers("bypass", [SUC_X, MAIN_Y, MAIN_Z], [1, 0, 0], 19.0, MAIN_R, [0, 1, 0]))
add(*markers("mainDn", [DIS_X, MAIN_Y, MAIN_Z], [1, 0, 0], 4.0, MAIN_R, [0, 1, 0]))

# suction lateral, SV-101, V-110 scrubber, suction header
add(zpipe("suc_lat", MAIN_Z, SCR_Z - SCR_R, SUC_X, MAIN_Y, LAT_R))
add(*valve("sv", SUC_X, MAIN_Y, VALVE_SV_Z, LAT_R, "z", "svPlate", scale=1.2))
add(*markers("sucLat", [SUC_X, MAIN_Y, MAIN_Z], [0, 0, 1], 4.1, LAT_R, [0, 1, 0]))
add(cyl("scr_shell", SCR_R, SCR_H, [SCR_X, SCR_Y0 + SCR_H / 2, SCR_Z], [0.58, 0.62, 0.66]),
    cyl("scr_top", SCR_R * 0.85, 0.15, [SCR_X, SCR_Y0 + SCR_H + 0.07, SCR_Z], [0.58, 0.62, 0.66]),
    cyl("scr_bot", SCR_R * 0.85, 0.15, [SCR_X, SCR_Y0 - 0.07, SCR_Z], [0.58, 0.62, 0.66]))
for i, (dx, dz) in enumerate([(0.4, 0.3), (-0.4, 0.3), (0, -0.5)]):
    add(box(f"scr_leg{i}", [0.1, SCR_Y0, 0.1], [SCR_X + dx, SCR_Y0 / 2, SCR_Z + dz], STEEL))
add(box("scr_pb", [1.6, 0.2, 0.03], [SCR_X, 1.25, SCR_Z + SCR_R + 0.02], DARK),
    plate("scr_pl", "scrPlate", [1.5, 0.15], [SCR_X, 1.25, SCR_Z + SCR_R + 0.04]))
# LG-110 magnetic level gauge: a glass tube with an orange float on lgFloat (0..LG_SPAN for 0..100 %)
LG_X, LG_Z, LG_Y0 = SCR_X - 0.38, SCR_Z + SCR_R + 0.12, 0.9
add(cyl("lg_glass", 0.05, LG_SPAN + 0.1, [LG_X, LG_Y0 + LG_SPAN / 2, LG_Z], [0.8, 0.9, 0.95], opacity=0.35),
    box("lg_n1", [0.06, 0.06, 0.2], [LG_X, LG_Y0 - 0.02, LG_Z - 0.1], STEEL),
    box("lg_n2", [0.06, 0.06, 0.2], [LG_X, LG_Y0 + LG_SPAN + 0.02, LG_Z - 0.1], STEEL),
    frame("lgFloat", [LG_X, LG_Y0, LG_Z]),
    box("lg_float", [0.13, 0.08, 0.13], [0, 0, 0], [1, 0.5, 0.05], parent="lgFloat"),
    box("lshh_box", [0.12, 0.1, 0.08], [SCR_X + 0.2, LG_Y0 + 0.9 * LG_SPAN, SCR_Z + SCR_R + 0.04], [0.9, 0.75, 0.05]),
    lamp("lshh_led", "lshh", 0.03, [SCR_X + 0.2, LG_Y0 + 0.9 * LG_SPAN, SCR_Z + SCR_R + 0.09], [1, 0.1, 0.05], [0.2, 0.03, 0.02]))
joints.append({"name": "lgFloat", "link": "lgFloat", "type": "prismatic", "axis": [0, 1, 0], "min": 0, "max": LG_SPAN})
# dump line, LV-110 and the condensate tank
add(xpipe("dump_pipe", SCR_X - 0.3, SCR_X - 2.0, 0.3, SCR_Z, 0.06, PIPE),
    box("cond_tank", [1.2, 0.9, 1.1], [SCR_X - 2.6, 0.45, SCR_Z], [0.35, 0.33, 0.3]))
add(*valve("lv", SCR_X - 1.15, 0.3, SCR_Z, 0.06, "x", "lvPlate", scale=0.6))
# scrubber outlet to the suction header
add(xpipe("scr_out", SCR_X + SCR_R, HS_X0, 2.8, SCR_Z, HDR_R), ypipe("scr_drop", 2.8, HS_Y, HS_X0, SCR_Z, HDR_R),
    xpipe("suc_hdr", HS_X0, UNIT_X[1] + 0.1, HS_Y, HS_Z, HDR_R))
add(*markers("sucHdr", [HS_X0, HS_Y, HS_Z], [1, 0, 0], 9.3, HDR_R, [0, 1, 0]))
for i, x in enumerate([-7.0, -2.0, 0.0]):
    add(box(f"hs_sup{i}", [0.25, HS_Y - HDR_R, 0.4], [x, (HS_Y - HDR_R) / 2, HS_Z], CONCRETE))

# blowdown: BDV-104 on the suction header branch, BDV-104B on the discharge header crossover, one stack
add(zpipe("bd_suc", HS_Z, BD_Z, BD_X, HS_Y, 0.1, PIPE), ypipe("bd_stack", HS_Y, BD_TOP, BD_X, BD_Z, 0.15, PIPE),
    xpipe("bd_x", HD_X0, BD_X, HD_Y, HD_Z, 0.1, PIPE), zpipe("bd_dis", HD_Z, BD_Z, BD_X, HD_Y, 0.1, PIPE))
add(*valve("bdv", BD_X, HS_Y, -3.0, 0.1, "z", "bdvPlate", scale=0.9))
add(*valve("bdv2", -5.4, HD_Y, HD_Z, 0.1, "x", None, scale=0.8, text="BDV-104B"))
add(box("bd_pb", [1.2, 0.2, 0.03], [BD_X + 0.0, 4.0, BD_Z + 0.17], DARK),
    plate("bd_pl", "bdStackPlate", [1.1, 0.15], [BD_X, 4.0, BD_Z + 0.19]))
add(*puffs("bdvStack", BD_X, BD_TOP, BD_Z, 0.13, PUFF, 0.6))

# discharge header, PSV-105, E-301 aftercooler, discharge lateral and DV-102
add(xpipe("dis_hdr", HD_X0, AC_X0, HD_Y, HD_Z, HDR_R))
add(*markers("disHdr", [UNIT_X[0], HD_Y, HD_Z], [1, 0, 0], 11.0, HDR_R, [0, 1, 0]))
for i, x in enumerate([-2.5, 3.0, 5.0]):
    add(box(f"hd_sup{i}", [0.25, HD_Y - HDR_R, 0.4], [x, (HD_Y - HDR_R) / 2, HD_Z], CONCRETE))
add(ypipe("psv_riser", HD_Y, 2.9, PSV_X, HD_Z, 0.08), box("psv_body", [0.22, 0.3, 0.22], [PSV_X, 3.05, HD_Z], [0.8, 0.15, 0.1]),
    ypipe("psv_stack", 3.2, PSV_TOP, PSV_X, HD_Z, 0.1, PIPE),
    lamp("psv_led", "psv", 0.04, [PSV_X, 3.05, HD_Z + 0.12], [1, 0.3, 0.05], [0.25, 0.05, 0.02]),
    box("psv_pb", [0.9, 0.17, 0.03], [PSV_X, 2.65, HD_Z + 0.2], DARK),
    plate("psv_pl", "psvPlate", [0.85, 0.13], [PSV_X, 2.65, HD_Z + 0.22]))
add(*puffs("psvStack", PSV_X, PSV_TOP, HD_Z, 0.085, PUFF, 0.6))
ACX = (AC_X0 + AC_X1) / 2
add(box("ac_bundle", [AC_X1 - AC_X0, 0.8, 1.6], [ACX, HD_Y, HD_Z], [0.6, 0.62, 0.66], metalness=0.6, roughness=0.4),
    box("ac_hdr_in", [0.25, 0.9, 1.7], [AC_X0 + 0.12, HD_Y, HD_Z], GAS), box("ac_hdr_out", [0.25, 0.9, 1.7], [AC_X1 - 0.12, HD_Y, HD_Z], GAS),
    box("ac_plenum", [AC_X1 - AC_X0, 0.35, 1.6], [ACX, HD_Y + 0.58, HD_Z], [0.3, 0.32, 0.35]))
for i, (dx, dz) in enumerate([(-1.1, -0.7), (1.1, -0.7), (-1.1, 0.7), (1.1, 0.7)]):
    add(box(f"ac_leg{i}", [0.1, HD_Y - 0.4, 0.1], [ACX + dx, (HD_Y - 0.4) / 2, HD_Z + dz], STEEL))
for i, fx in enumerate([ACX - 0.6, ACX + 0.6]):
    n = f"fan{i + 1}"
    add(cyl(f"{n}_ring", 0.52, 0.25, [fx, HD_Y + 0.85, HD_Z], DARK, opacity=0.6))
    add(frame(n, [fx, HD_Y + 0.9, HD_Z]),
        box(f"{n}_b1", [0.95, 0.03, 0.12], [0, 0, 0], [0.85, 0.85, 0.85], parent=n),
        box(f"{n}_b2", [0.12, 0.03, 0.95], [0, 0, 0], [0.85, 0.85, 0.85], parent=n),
        cyl(f"{n}_motor", 0.09, 0.2, [0, 0.12, 0], DARK, parent=n))
    joints.append({"name": n, "link": n, "type": "revolute", "axis": [0, -1, 0], "min": -3.1416, "max": 3.1416})
add(box("ac_pb", [2.0, 0.2, 0.03], [ACX, HD_Y - 0.25, HD_Z + 0.82], DARK),
    plate("ac_pl", "acPlate", [1.9, 0.15], [ACX, HD_Y - 0.25, HD_Z + 0.84]))
add(xpipe("ac_out", AC_X1, DIS_X, HD_Y, HD_Z, HDR_R), ypipe("dis_drop", HD_Y, MAIN_Y, DIS_X, HD_Z, LAT_R),
    zpipe("dis_lat", HD_Z, MAIN_Z, DIS_X, MAIN_Y, LAT_R))
add(*valve("dv", DIS_X, MAIN_Y, VALVE_SV_Z, LAT_R, "z", "dvPlate", scale=1.2))
add(*markers("disLat", [DIS_X, MAIN_Y, HD_Z], [0, 0, -1], 3.6, LAT_R, [0, 1, 0]))

# =========================== the two compressor units ==========================================================
for k, ux in enumerate(UNIT_X):
    u = f"u{k + 1}"
    # skid, compressor and its piping
    add(box(f"{u}_skid", [2.4, 0.2, 5.8], [ux, 0.1, 1.5], [0.3, 0.3, 0.3]),
        box(f"{u}_ped", [1.0, 0.5, 1.2], [ux, 0.45, -0.2], [0.3, 0.3, 0.3]),
        cyl(f"{u}_case", 0.5, 1.4, [ux, 1.1, -0.2], CASE, rot=[H, 0, 0], metalness=0.6),
        lamp(f"{u}_beacon", f"{u}surge", 0.08, [ux, 1.63, -0.55], [1, 0.1, 0.05], [0.25, 0.04, 0.03], rot=[0, 0, 0]))
    add(zpipe(f"{u}_suc", HS_Z, -0.9, ux, HS_Y, UP_R))
    add(*valve(f"{u}usv", ux, HS_Y, -1.75, UP_R, "z", None, scale=0.8, text=f"USV-{k + 1}", plate_at=(-0.95, 0.0),
                pct_dy=-0.24))
    add(leader(f"{u}usv_ld", [ux - 0.1, HS_Y, -1.6], [ux - 0.95 + 0.25, HS_Y, -1.6]))
    add(ypipe(f"{u}_noz", 1.55, HD_Y, ux, 0.0, UP_R), zpipe(f"{u}_dis", 0.0, HD_Z, ux, HD_Y, UP_R),
        box(f"{u}_chk", [0.3, 0.3, 0.35], [ux, HD_Y, -1.9], DARK))
    add(*tag(f"{u}chk", f"{u}chkLbl", "CHECK", [ux + 0.05, HD_Y + 0.32, -1.69]))
    add(*valve(f"{u}udv", ux, HD_Y, -2.6, UP_R, "z", None, scale=0.8, text=f"UDV-{k + 1}", plate_at=(0.75, 0.4),
                pct_dy=0.24))
    add(*markers(f"{u}suc", [ux, HS_Y, HS_Z], [0, 0, 1], 1.4, UP_R, [0, 1, 0]))
    add(*markers(f"{u}dis", [ux, HD_Y, 0.0], [0, 0, -1], 3.4, UP_R, [0, 1, 0]))
    # anti-surge recycle loop and ASV (stem slides along +X with the opening)
    RX = ux + 0.9
    add(xpipe(f"{u}_rc_a", ux, RX, HD_Y, -1.25, RC_R), ypipe(f"{u}_rc_b", HD_Y, HS_Y, RX, -1.25, RC_R),
        xpipe(f"{u}_rc_c", RX, ux, HS_Y, -1.25, RC_R),
        box(f"{u}_rcv_body", [0.26, 0.32, 0.26], [RX, 1.55, -1.25], [0.1, 0.55, 0.3], metalness=0.5),
        frame(f"{u}rcv", [RX + 0.13, 1.55, -1.25]),
        stem(f"{u}rcv_stem", 1.0, RC_STROKE, 0.2, f"{u}rcv", "+x"),
        cyl(f"{u}rcv_act", 0.15, 0.25, [0.3, 0, 0], ACTUATOR, parent=f"{u}rcv", rot=[0, 0, H]),
        lamp(f"{u}rcv_led", f"{u}rcv_o", 0.04, [RX, 1.55, -1.25 + 0.14], [1, 0.55, 0.05], [0.22, 0.12, 0.02]),
        box(f"{u}_asv_pb", [0.7, 0.17, 0.03], [RX, 1.2, -1.08], DARK),
        plate(f"{u}_asv_pl", f"{u}asvPlate", [0.6, 0.13], [RX, 1.2, -1.06]),
        box(f"{u}_asvr_b", [1.1, 0.2, 0.03], [RX + 0.25, 2.0, -1.08], DARK),
        readout(f"{u}_asvr", f"{u}asv", [1.05, 0.14], [RX + 0.25, 2.0, -1.06], color=(1, 0.75, 0.2)))
    joints.append({"name": f"{u}rcv", "link": f"{u}rcv", "type": "prismatic", "axis": [1, 0, 0], "min": 0, "max": RC_STROKE})
    add(*markers(f"{u}rc", [RX, HD_Y, -1.25], [0, -1, 0], 1.5, RC_R, [0, 0, 1]))
    # case vent with its valve (stem slides out sideways) and a stack
    VX = ux - 0.35
    add(ypipe(f"{u}_vent", 1.55, 4.2, VX, -0.6, 0.1, PIPE))
    add(*valve(f"{u}vnt", VX, 2.9, -0.6, 0.1, "y", None, scale=0.7, stem_dir="-x", text=f"UBV-{k + 1} CASE VENT",
               plate_at=(-0.6, -0.28)))
    add(*puffs(f"{u}vent", VX, 4.2, -0.6, 0.085, PUFF, 0.6))
    # coupling (see-through guard, spinning hub), gas turbine, exhaust and starter
    add(cyl(f"{u}_guard", 0.22, 0.5, [ux, 1.1, 0.75], [0.9, 0.7, 0.1], rot=[H, 0, 0], opacity=0.3))
    add(*spinner(f"{u}coup", [ux, 1.1, 0.75], [0, 0, 1], 0.12, 0.45, STEEL, rot=[H, 0, 0]))
    add(cyl(f"{u}_gp", 0.45, 1.0, [ux, 1.1, 1.5], TURB, rot=[H, 0, 0], metalness=0.7),
        {"name": f"{u}_comb", "shape": {"kind": "cylinder", "radius": 0.6, "height": 0.6}, "offset": [ux, 1.1, 2.3],
         "rotation": [H, 0, 0], "collision": "none",
         "lamps": [{"name": f"{u}flame", "emissive": [1, 0.45, 0.05], "offColor": [0.42, 0.43, 0.46]}]},
        cyl(f"{u}_pt", 0.5, 0.6, [ux, 1.1, 2.9], TURB, rot=[H, 0, 0], metalness=0.7),
        box(f"{u}_collector", [1.3, 1.3, 0.6], [ux, 1.2, 3.5], [0.5, 0.5, 0.52]),
        box(f"{u}_stack", [0.9, 3.65, 0.9], [ux, 1.85 + 3.65 / 2, 3.5], [0.55, 0.55, 0.57]))
    add(*puffs(f"{u}exh", ux, 5.5, 3.5, 0.4, HAZE, 0.3))
    add(cyl(f"{u}_starter_h", 0.2, 0.3, [ux, 1.1, 4.0], DARK, rot=[H, 0, 0]))
    add(*spinner(f"{u}start", [ux, 1.1, 4.2], [0, 0, 1], 0.1, 0.12, [0.8, 0.2, 0.1], rot=[H, 0, 0]))
    # lube oil console with its pump motor
    LX = ux - 1.55
    add(box(f"{u}_lube", [0.9, 0.7, 1.4], [LX, 0.55, 2.0], [0.35, 0.36, 0.3]))
    add(*spinner(f"{u}lube", [LX, 1.05, 2.3], [0, 1, 0], 0.13, 0.28, [0.15, 0.4, 0.2]))
    add(*tag(f"{u}lube", f"{u}lubeLbl", "LUBE OIL PUMP", [LX, 1.45, 2.3]))
    add(*tag(f"{u}st", f"{u}startLbl", "STARTER", [ux, 1.45, 4.38]))
    add(*tag(f"{u}stk", f"{u}stackLbl", "EXHAUST STACK", [ux, 3.3, 3.97]))
    # the drive train, named on the +X flank: a leader runs out from each machine at shaft height, then up or down
    # to its label; nearer machines get lower labels, so the row reads from the front without the stack in the way
    FL = ux + 0.65
    for key, text, cz, edge, ly in [("comp", f"C-{k + 1} COMPRESSOR", -0.2, 0.5, 1.75), ("coup", "COUPLING", 0.75, 0.22, 1.55),
                                    ("gp", f"GT-{k + 1} GAS PRODUCER", 1.5, 0.45, 1.3), ("comb", "COMBUSTOR / IGNITOR", 2.3, 0.6, 1.1),
                                    ("pt", "POWER TURBINE", 2.9, 0.5, 0.85)]:
        w = max(0.45, 0.075 * len(text))
        add(leader(f"{u}{key}_lh", [ux + edge, 1.1, cz], [FL, 1.1, cz]))
        if abs(ly - 1.1) > 0.01:
            add(leader(f"{u}{key}_lv", [FL, 1.1, cz], [FL, ly, cz]))
        add(*tag(f"{u}{key}", f"{u}{key}Lbl", text, [FL + w / 2 + 0.03, ly, cz + 0.02], w=w))
    # unit sign: name plate and live speed readout, on two posts
    add(box(f"{u}_post_l", [0.08, 2.9, 0.08], [ux - 0.95, 1.45, 4.55], STEEL),
        box(f"{u}_post_r", [0.08, 2.9, 0.08], [ux + 0.95, 1.45, 4.55], STEEL),
        box(f"{u}_sign", [2.0, 0.62, 0.05], [ux, 2.6, 4.6], DARK),
        plate(f"{u}_sign_pl", f"{u}Plate", [1.9, 0.22], [ux, 2.75, 4.63]),
        readout(f"{u}_sign_rd", f"{u}info", [1.9, 0.18], [ux, 2.47, 4.63]))

# =========================== other equipment labels ============================================================
add(*tag("cond", "condLbl", "CONDENSATE TANK", [SCR_X - 2.6, 0.7, SCR_Z + 0.57]))
add(*tag("lg", "lgLbl", "LG-110", [LG_X, LG_Y0 + LG_SPAN + 0.2, LG_Z]))
add(*tag("lshh", "lshhLbl", "LSHH-110", [SCR_X + 0.55, LG_Y0 + 0.9 * LG_SPAN, SCR_Z + SCR_R + 0.06]))
for i, fx in enumerate([ACX - 0.6, ACX + 0.6]):
    add(*tag(f"fan{i + 1}l", f"fan{i + 1}Lbl", f"FAN-{i + 1}", [fx, HD_Y + 0.58, HD_Z + 0.82]))

# =========================== gauges and the station sign =======================================================
add(*gauge("g_pi100", "pi100", -12.0, 1.7, -6.3))
add(*gauge("g_pi103", "pi103", 12.0, 1.7, -6.3))
add(*gauge("g_fi106", "fi106", 12.0, 2.0, -6.3))
add(*gauge("g_dem", "demand", 12.0, 2.3, -6.3))
add(*gauge("g_pi101", "pi101", -7.2, 1.5, -1.85))
add(*gauge("g_pi102", "pi102", 3.6, 3.0, -2.95))
add(*gauge("g_fi104", "fi104", 11.1, 1.8, -4.9))
add(*gauge("g_ti105", "ti105", 9.9, 3.5, -2.5, w=1.2))
add(*gauge("g_li110", "li110", -9.0, 3.9, -1.6, w=1.2))
add(box("sign_l", [0.1, 1.6, 0.1], [6.3, 0.8, 4.2], STEEL), box("sign_r", [0.1, 1.6, 0.1], [10.7, 0.8, 4.2], STEEL),
    box("sign", [4.6, 0.55, 0.06], [8.5, 1.75, 4.2], [0.08, 0.25, 0.45]),
    plate("sign_pl", "title", [4.4, 0.32], [8.5, 1.75, 4.24]))

# =========================== checks ==============================================================================
names = set()
for l in links:  # a parent must come before its children, and names are unique
    assert l["name"] not in names, "duplicate link " + l["name"]
    assert l.get("parent") is None or l["parent"] in names, l["name"]
    names.add(l["name"])
for j in joints:
    assert j["link"] in names, j
m = {"id": "user.compressor-station", "name": "Compressor Station", "category": "Equipment",
     "geometry": {"kind": "rig", "links": links, "joints": joints,
                  "bounds": {"length": 30.0, "width": 12.5, "top": 7.6, "centerX": 0.0}},
     "sdk": {"level": 15, "of": "v2:24220:1an25iuxhmt"}}
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "oip", "parts", "user.compressor-station", "manifest.json")
json.dump(m, open(out, "w"), indent=1)
beh = os.path.join(os.path.dirname(out), "behavior.js")
src = open(beh).read()
a, b = src.index("// <labels>"), src.index("// </labels>")
block = "// <labels> written by tools/build_station_part.py: name labels on the valves and machines\n" + "".join(
    f"  {k}: {json.dumps(v)},\n" for k, v in LABELS.items()) + "  "
open(beh, "w").write(src[:a] + block + src[b:])
lamps = [lp["name"] for l in links for lp in l.get("lamps", [])]
print(f"wrote {os.path.relpath(out)}: {len(links)} links, {len(joints)} joints, {len(lamps)} lamps")
