# Compressor Station 410: Detailed Code Explanation

This document walks through every piece of code in the project, file by file. It explains what the code does
and why it is written that way. Read `README.md` first for the overview and how to run it.

**Contents**

1. [The big picture](#1-the-big-picture)
2. [Following one signal end to end](#2-following-one-signal-end-to-end)
3. [The process model: `oip/parts/user.compressor-station/behavior.js`](#3-the-process-model)
4. [The generators: `tools/build_station_part.py` and `tools/build_project.py`](#4-the-generators)
5. [Nautilus configuration: `nautilus.yaml`, the Modbus manifest, the tags](#5-nautilus-configuration)
6. [ST: `sequence.st` and `lib/unit_sequencer.st`](#6-st-the-sequences)
7. [LD: `protection.ld` and `lib/unit_protection.ld`](#7-ld-protection-and-interlocks)
8. [FBD: `control.fbd` and `lib/antisurge.fbd`](#8-fbd-pressure-control-and-anti-surge)
9. [ST: `panel.st`](#9-st-the-panel)
10. [The acceptance tests: `compressor_station_test.yaml`](#10-the-acceptance-tests)
11. [Bench tools: `oip_mock.js`, `oip_server.js`, `test_part.js`](#11-bench-tools)
12. [Design rules and the bugs they prevent](#12-design-rules-and-the-bugs-they-prevent)
13. [How to extend it](#13-how-to-extend-it)

---

## 1. The big picture

```
 +---------------- Open Industry Project (OIP) ----------------+         +-------------- Nautilus (naut run) --------------+
 |                                                              |         |                                                 |
 |  user.compressor-station part  (behavior.js, 60 Hz)          |         |  task sequence    sequence.st     ST    100 ms  |
 |    gas network, compressors, turbines, scrubber, cooler      | Modbus  |  task protection  protection.ld   LD     50 ms  |
 |    writes sensors -------------> %IX / %IW -----------------+-- TCP --+-> tag store (REAL engineering units)            |
 |    reads commands <------------ %QX / %QW <-----------------+- :5020 -+-- task control     control.fbd    FBD   100 ms  |
 |                                                              |         |  task panel       panel.st        ST    100 ms  |
 |  panel parts: push buttons, selectors, pilot lights,         |         |                                                 |
 |    digital displays, stack light (also bound to %I / %Q)     |         |  dashboard + tag API  http://127.0.0.1:8081     |
 +--------------------------------------------------------------+         +-------------------------------------------------+
```

- **OIP is the Modbus TCP server and Nautilus is the client.** Every 50 ms the Nautilus Modbus driver reads
  the discrete inputs and input registers and writes the coils and holding registers.
- **OIP knows nothing about control.** The station part only simulates physics: it reads commands and writes
  sensor values.
- **Nautilus knows nothing about physics.** It only sees tags.

All four Nautilus programs share one **tag store**. Each language does the job it suits:

| Job | Language | Why there |
|---|---|---|
| Step sequences, state machines, counting, lead/lag decisions | **ST** | `CASE` on a step number is the clearest way to write a sequence |
| Shutdowns, interlocks, permissives, latches, alarms, lamps | **LD** | the way safety logic is traditionally written and reviewed: each condition is a contact you can trace |
| Analog signal flow: PID loops, selectors, scaling, the surge math | **FBD** | the data flow *is* the diagram: wire → block → wire |

### The "request → permission → command" pattern

The most important structural idea in the project:

```
 sequence.st (ST)             protection.ld (LD)                      field
 -----------------            ---------------------------            --------------
 U1_FuelReq  ---------------> FuelReq /Trip /StationESD  ( FuelCmd ) --> U1_FuelValveCmd --> %QX1.5 --> fuel valve
   "I would like fuel"          "you may have it only if not tripped
                                 and no ESD"
```

- The sequence never writes an output. It only writes `…Req` tags.
- The ladder owns every output and decides whether each request is honored.

So no sequence bug can open a fuel valve during an ESD. The safety logic is short, separate, and reviewable on
its own. This is how real turbine control systems separate *sequencing* from *protection*.

---

## 2. Following one signal end to end

Here is the full life of **pressing U1 START** until fuel flows, to show how the pieces connect.

1. **OIP panel.** The `u1_pb_start` push-button part is bound to `%IX6.0`. A momentary press makes it TRUE for
   0.3 s.
2. **Modbus.** `%IX6.0` is discrete input 6·8+0 = **48**. The Nautilus driver reads it into the tag
   **`U1_PB_Start`**. The map entry is in `modbus_manifest.yaml`, generated from `tools/build_project.py`.
3. **`sequence.st`.**
   - `U1_StartReq := U1_PB_Start OR (lead/lag start)`.
   - The `u1 : UnitSequencer` instance sees `Start` rise. If the station is READY and the unit is not
     tripped, it moves from step 0 STOPPED to step 1 PRELUBE and raises `LubeReq`.
4. **`protection.ld`.** The `u1p : UnitProtection` block's rung `cmd_lube` copies `LubeReq` to `LubeCmd`, which
   is wired to the output tag **`U1_LubePumpCmd`**.
5. **Modbus.** `U1_LubePumpCmd` is coil `%QX1.0` = coil **8**. The driver writes it, and again every 100 ms
   (`rewrite: 100ms`).
6. **`behavior.js`.** Each tick it reads the coil, `lubeOn = cmd(ctx, p.u1LubeCmd)`, and the lube header
   pressure rises toward 45 psig.
7. **Back to the PLC.** The behavior writes `u1Lube` = 450 (psig ×10) to `%IW16`. The driver scales it by 0.1,
   so **`U1_PT_LubeOil`** = 45.0.
8. The sequencer's `lubeOk` timer sees ≥ 20 psig for 5 s and moves to step 2 PURGE.

   The steps continue the same way until step 6 IGNITE raises `FuelReq` and `IgnitorReq`. The ladder passes
   them through only with `/Trip /StationESD`. The behavior lights the flame after 1 s of fuel and spark above
   15% speed and sets `u1Flame`. The sequencer sees `Flame` and moves on to ACCELERATE.

Every interaction in the station follows this loop: **panel or plant → %I → tag → ST request → LD permission →
tag → %Q → plant**.

---

## 3. The process model

`oip/parts/user.compressor-station/behavior.js` (431 lines) is an OIP part behavior. OIP calls `step(ctx)` at
60 Hz. The part reads its command tags, advances the physics by `ctx.dt`, and writes sensor tags, joint
positions (moving 3D pieces), lamps, and text.

### 3.1 Constants (lines 21–42)

```js
const VALVE_STROKE = 0.12, RC_STROKE = 0.2, LG_SPAN = 1.5, PLUME_RISE = 2.5
const PATHS = [['mainUp', 5.0], ['bypass', 19.0], ...]   // flow-marker paths and their lengths in metres
```

The first block is shared with the geometry generator, `build_station_part.py`. For example, a valve stem's
prismatic joint travels 0 to 0.12 m, so the behavior must write `0.12 × position`. Both files must agree; the
comment says so.

The process constants define the gas network:

| Constant | Meaning |
|---|---|
| `ATM = 14.7` | pressures are kept **absolute** (psia) inside the model, and gauge (psig) at the tags |
| `PCG = 464.7` | the downstream "city gate" pressure the demand flows into (450 psig) |
| `K_*` | valve and pipe **conductances**, MMSCFD per psi when fully open. `K_SV = 40` means SV-101 passes 40 MMSCFD per psi of difference across it |
| `C_*` | **capacitances** of each volume, MMSCFD·s per psi. The mainline volumes (`C_UP`, `C_LINE` = 60) are big and slow; the unit cases (`C_CS`, `C_CD` = 0.6) are small and fast |
| `QCH, RMAX, SURGE_HN, PREF` | the compressor map (below) |

### 3.2 Tag parameters (lines 44–139)

`STATION_TAGS` and `UNIT_TAGS` list every signal as `[key, dir, type, label]`:

- `dir: 'in'` means the PLC writes it (a command), and `'out'` means the part writes it (a sensor).
- The loop at line 136 turns each into an OIP **tag parameter**, which shows up in OIP's Inspector under
  "Comms". The scene binds each one to a Modbus address, e.g. `"svOpenCmd": "%QX0.0"`.
- Unit tags are generated twice, with `u1` / `u2` prefixes, so `UNIT_TAGS` describes one unit and the code stays
  symmetric.

Analog values travel as **INT ×10** (one decimal place), because a Modbus register is a 16-bit integer.
Vibration is ×100 (mils need two decimals) and T5 is ×1 (1,150°F ×10 would overflow 32,767). The Nautilus
manifest's `scale:` undoes each factor.

The other params (lines 99–135) appear in the Inspector as knobs:

- **Plates** (text on signs).
- **Labels:** the name tags on every valve and machine (USV-1, UDV-1, LUBE OIL PUMP, STARTER, COMBUSTOR /
  IGNITOR and so on). `build_station_part.py` writes them between the `// <labels>` markers of `LABELS`, and each becomes
  a string param, so you can rename any of them in the Inspector.
- **Process:** demand, upstream pressure, ambient temperature, condensate rate, PSV set.
- **Faults** to inject: `u1Fault`, `u2Fault`, `slug`, `fanFail`.

### 3.3 State and initialization (lines 148–170)

`S` holds everything that changes: pressures, valve positions, unit states, and animation state. `newUnit()`
creates one unit's state: case pressures `pcs` / `pcd`, speed `N` (0–1), flame, T5, lube, vibration, the
valve positions, and surge bookkeeping.

`init()` starts the station in the **bypass-only steady state**, so nothing lurches when you press Play. With
the station closed, gas flows source → upstream line → bypass → downstream line → demand. In steady state the
three flows are equal:

```
K_SRC*(Psrc - Pu) = K_BV*(Pu - Pl) = Kd*(Pl - PCG)
```

The code solves this for `pl` in closed form (line 164). With the defaults that gives the downstream line
≈ 659 psig at ≈ 209 MMSCFD. `test_part.js` checks this. The yard (`pys`, `pyd`) starts at atmospheric: blown
down, as a station would be after maintenance.

`demandAt()` returns the downstream draw as a fraction:

- In `fixed` mode it is the `demand` param.
- In `swing` mode it is a sine between `swingLow` and `swingHigh` over `swingPeriod` seconds, a compressed daily
  load cycle.

### 3.4 One tick: valves (lines 220–233)

```js
S.sv = stroke(ctx, S.sv, cmd(ctx, p.svOpenCmd), 6)          // fails closed: no command -> closes
S.bv = stroke(ctx, S.bv, !cmd(ctx, p.bvCloseCmd), 6)        // fails open: the command is "close"
S.bdv = stroke(ctx, S.bdv, !cmd(ctx, p.bdvCloseCmd), 2)     // fails open = blows the yard down
```

`stroke()` moves a position (0 = closed, 1 = open) toward its target at full stroke in N seconds. **The polarity
of each command is chosen so that FALSE is the safe state.** OIP sets every PLC output to FALSE when Modbus
polls stop for 1 s, so a dead PLC automatically gives the ESD posture: suction and discharge closed, bypass
open, yard vented, fuel off.

The anti-surge valve is the analog case. Its command is a **close demand** in % ×10:

```js
const rcWant = 1 - clamp(num(ctx, p[pre + 'RecycleCloseCmd']) / 1000, 0, 1)   // 0 -> fully open
u.rc = ctx.approach(u.rc, rcWant, dt / (rcWant > u.rc ? 1.0 : 4.0))           // opens in 1 s, closes in 4 s
```

A lost signal reads 0, which means fully open: the safe position for an anti-surge valve. The valve also
**opens fast and closes slowly**, as real ASV actuators are built to: surge develops in under a second, but
closing fast would upset the process.

### 3.5 One tick: the gas network (lines 235–265)

This is the heart of the model: a lumped-volume network integrated with **30 substeps per tick** (`SUB = 30`,
so h ≈ 0.56 ms). The unit cases are tiny volumes with big conductances, and a single 16 ms Euler step would
oscillate and blow up. Substepping keeps it stable.

Each substep computes every flow from the current pressures:

```js
f = { src: K_SRC * (psrc - S.pu),                       // upstream station feeding the line
      bv:  S.bv * K_BV * Math.max(0, S.pu - S.pl),      // bypass: a check valve, forward only
      sv:  S.sv * K_SV * (S.pu - S.pys),                // into the station
      dv:  S.dv * K_DV * (S.pyd - S.pl),                // out of the station
      dem: D * K_DEM * Math.max(0, S.pl - PCG),         // the customers
      bdvS/bdvD: blowdown to atmosphere, psv: relief above set }
```

Then it integrates each volume's pressure from its net flow: `P += h · (in − out) / C`. Four volumes are
station-level: upstream line `pu`, downstream line `pl`, suction yard `pys`, discharge yard `pyd`. Each unit has
two: case suction `pcs` and case discharge `pcd`.

Per unit, the flows are:

- `qusv`: suction valve, yard → case.
- `qc`: through the compressor wheel (from the map). A stopped wheel still lets gas pass forward:
  `K_PASS·(pcs−pcd)`.
- `qrc`: the recycle (anti-surge) valve, discharge → suction.
- `qudv`: the discharge valve, with a **check valve** so gas only leaves the unit.
- `vs` / `vd`: case vent to atmosphere.

The check valves matter physically:
- On the unit discharge, the line can't backflow into a stopped compressor.
- On the bypass, gas can't flow backward around the station when it's compressing above the upstream pressure.

### 3.6 The compressor map (lines 178–184)

```js
hn  = (pcd/pcs - 1) / (RMAX - 1)                      // normalized head: 0 = no lift, 1 = the shut-off ratio 1.8
Q   = N * QCH * sqrt(1 - hn/N^2) * pcs/PREF            // the speed line
surge when hn > SURGE_HN * N^2                         // SURGE_HN = 0.85
```

- **Each speed line** (fixed N) is an ellipse-like curve: flow falls as head rises, reaching zero at hn = N².
  Flow scales with suction density (`pcs/PREF`), because the map is in standard volumetric flow.
- **Surge** is the region left of the curve hn = 0.85·N², where the compressor can no longer hold the head.
  In surge (lines 296–299, 248):
  - Flow collapses and oscillates at 1.5 Hz: `qc *= 0.35 + 0.3·sin(…)`.
  - Vibration jumps by 3.8 mils.
  - Discharge temperature rises 40°F.
  - The surge lamp flashes and the surge counter increments.
  
  Surge is detected on a 0.2 s filtered head with a 1 s hold, so it doesn't chatter.

**Why the PLC's surge line matches the plant exactly.** At the surge boundary hn = 0.85·N², so
N = √(hn/0.85), and the flow there is Q = N·400·√(1 − 0.85) = 154.9·N. Substituting N:

```
Q_surge = 154.9 * sqrt(hn / 0.85) = 168.0 * sqrt(hn)    (x pcs/615 for density)
```

That 168.0 is `KSL` in `lib/antisurge.fbd`. The PLC computes the true surge line from the same three
measurements a real anti-surge controller uses: suction pressure, discharge pressure, and flow.

### 3.7 The gas turbines (lines 267–316)

For each unit:

- **Combustion:**
  - Fuel off (or a `flameout` fault) kills the flame.
  - With fuel *and* ignitor *and* N ≥ 15%, the flame lights after 1 s, unless the fault is `failToLight`.
- **Speed:**

  | Condition | Speed behavior |
  |---|---|
  | Flame lit | approaches `max(45%, SpeedRef)`. Acceleration is 6%/s below 50% with the starter helping, 2%/s without, 4%/s above 50% |
  | Starter only | cranks toward 25% |
  | Neither | coasts down at 5%/s |

- **T5 (exhaust temperature):**
  - A 950°F light-off spike below 55% speed.
  - Then `760 + 300·(N−0.6)/0.45`, so ≈ 1,040°F at maximum speed (102%), under the 1,080 alarm and 1,150 trip.
  - The `exhaust` fault adds up to +450°F over 15 s.
- **Lube oil:** 45 psig with the pump on; the `lube` fault gives 11 psig, below the 15 psig trip.
- **Vibration:** `0.3 + 1.3·N²` mils, plus the surge term, plus the `vibration` fault ramp of 0.08 mils/s.
  At full speed (1.6 mils baseline) it crosses the 2.5 alarm about 11 s into the fault and the 4.0 trip about 30 s in; a little later at lower speed.
- **Discharge temperature:** the isentropic temperature rise for gas (k ≈ 1.4, exponent 0.2857) at 78%
  efficiency: `Td = Ts·(1 + (r^0.2857 − 1)/0.78)`.
- **Animation angles:** coupling, starter and lube pump.

### 3.8 Aftercooler and scrubber (lines 318–332)

**E-301 aftercooler:**
- Mixes the two units' discharge temperatures, weighted by flow.
- Removes a fraction of the approach to ambient: effectiveness 0.15 with natural draft, +0.40 for fan 1,
  +0.25 for fan 2.
- `fanFail = yes` stops both fans regardless of command.

**V-110 scrubber:**
- Liquid arrives in proportion to the gas through SV-101 (`liquidRate`), plus 6%/s with `slug = yes`.
- The dump valve drains 5%/s when the vessel has pressure behind it.
- LSHH is the 90% level.

### 3.9 Outputs (lines 334–431)

- **Sensors to the PLC:**
  - The `W()` and `N10()` helpers write booleans and scaled integers, skipping any tag left unbound.
  - Limit switches are true at ≥ 98% (open) or ≤ 2% (closed). In mid-stroke both are false, as on a real valve.
- **3D:**
  - Valve stems: `J[v] = VALVE_STROKE·pos`.
  - Open and closed lamps on each valve.
  - The recycle valve stem, the scrubber float (`lgFloat`), and the spinning shafts and fans.
- **Flow markers:**
  - Three markers per pipe run move at a speed proportional to the flow through it, and wrap around.
  - With no flow they stop. Reverse flow runs them backward.
- **Plumes:** three puffs rise from a stack top while it is venting or burning, and finish their rise when it
  stops.
- **Step, state and first-out names on the panel:** `oip/parts/user.step-display` is a small amber readout that
  decodes a number display into its constant name. It reads the same output the number display shows, so it adds
  no I/O. Each one's `states` param (`0=DOWN;1=PRESSURIZING;...`) is built by `build_project.py` from the INT
  entries of a `VAR CONSTANT` block, so the panel can't drift from the PLC:

  | Under | Reads | Names from |
  |---|---|---|
  | STATION | `%QW17` | `nautilus/sequence.st` (DOWN ... ESD) |
  | U# STEP | `%QW23` / `%QW33` | `nautilus/lib/unit_sequencer.st` (STOPPED ... SHUTDOWN) |
  | U# 1ST OUT | `%QW24` / `%QW34` | `nautilus/lib/unit_protection.ld` (FO_NONE ... FO_START) |

  The readouts are 0.26 m wide, wider than the 0.14 m column pitch. So each unit's row reads SPEED, ASV, MARGIN,
  STEP, a gap, 1ST OUT: the empty column keeps the STEP and 1ST OUT readouts apart. Only the positions moved; the
  Modbus addresses are unchanged. Add or renumber a constant and rerun the generator, and the panel follows. A number
  with no constant shows `STEP n ?`.
- **Gauges:** `ctx.display(key, text)` publishes every readout on every tick, as OIP's own Digital Display
  part does. An earlier version published only when the text changed, and the gauges flashed in OIP.
- **Inspector:** `ctx.report()` lines for the OIP Inspector panel.

---

## 4. The generators

Two Python scripts write the files that would otherwise have to be kept in sync by hand.

### 4.1 `tools/build_station_part.py`: the 3D rig

This script writes `oip/parts/user.compressor-station/manifest.json`. OIP rigs are JSON: a list of **links**
(shapes with offset, rotation, color, collision, optional lamps and text labels) and **joints** that move a
link: prismatic (slides) or revolute (rotates).

The helpers build the equipment from primitives:

| Helper | Builds |
|---|---|
| `valve()` | body, flanges, actuator, a stem on a prismatic joint, open/closed lamps, and its name plate |
| `stem()` | a stem long enough to stay inside the bonnet over the whole stroke, so it never floats when the valve opens |
| `markers()` | three small spheres on prismatic joints along a pipe run |
| `puffs()` | three translucent spheres rising from a stack top |
| `spinner()` | a revolute joint for a shaft or fan |
| `gauge()` / `readout()` | a post with a text label bound by `textFrom` to a `ctx.display()` key |
| `plate()` | a sign whose text comes from a `textParam` (the Plates params) |
| `tag()` / `leader()` | a name label on a dark board (a Labels param), and a thin bar from a label to the machine it names |

The layout:
- The mainline runs along z = −7.
- The scrubber, suction header and blowdown stack are on the left; the discharge header, aftercooler and PSV are
  on the right.
- The two units are at x = −4.0 and 1.5, with each turbine's exhaust stack behind it.

At the end the script checks that every link's parent exists before it is used and that no name repeats.
`test_part.js` then checks the rig against `behavior.js`: every joint and lamp the behavior drives exists, and
nothing in the rig is left undriven.

### 4.2 `tools/build_project.py`: the I/O map

This is the **single source of truth** for the 124 I/O points. Each row is created by a call to `io()`:

```python
io("SV101_OpenCmd", "%QX0.0", "BOOL", "SV-101 station suction valve: open (fails closed)", ("station", "svOpenCmd"))
#   Nautilus tag    OIP addr  type    description                                      who owns it in the scene
```

The owner is either `("station", param)`, a tag param of the station part, or `("dev", id, param)`, a panel
device. Panel devices are created with small helpers (`button()`, `estop()`, `selector()`, `pilot()`,
`display()`) that position them on the panel face and register their I/O in the same call.

From that one list the script writes:

1. **`oip/scene.json`:**
   - The station part, with every tag param bound to its address.
   - The panel body and dividers.
   - The ESD-2 post and every device.
   - `plcs: [{name: PLC1, protocol: serve}]`.
2. **`oip/project.json`:** the package list.
3. **`nautilus/modbus_manifest.yaml`:**
   - Address conversion: `%QX1.3` becomes coil 1·8+3 = 11.
   - Analogs get `format: int16` and `scale:`.
   - Outputs get `writable: true, writeonly: true, rewrite: 100ms`, so OIP never loses an output even after a
     reconnect.
4. **`nautilus/tags/io.yaml`:**
   - Role `input` or `output`, type, unit and description.
   - `…_NC` tags start TRUE, so a test without a panel isn't permanently "stop pressed".
5. **`oip/oip_io_map.csv`:** the I/O list for humans.

Before writing, it **validates** the map:
- No Modbus address used twice.
- BOOLs only on coils and discrete inputs, analogs only on registers.
- No duplicate tag names.

---

## 5. Nautilus configuration

### `nautilus/nautilus.yaml`

```yaml
tasks:
  - program: sequence.st        # main task, 100 ms
  - { name: protection, program: protection.ld, scan: 50ms }
  - { name: control, program: control.fbd, scan: 100ms, dt-tag: ControlDtS }
  - { name: panel, program: panel.st, scan: 100ms }
tag-files: [tags/io.yaml, tags/station.yaml]
driver: { type: modbus, manifest: modbus_manifest.yaml, scan-rate: 50ms }
```

- **Protection runs fastest (50 ms).** Shutdowns should react within a scan or two.
- **`dt-tag: ControlDtS`** makes Nautilus write the control task's measured scan interval into a tag each scan.
  Every PID's `DT` input uses it, so the integral is correct even if the scan jitters.
- Tasks share tags but run on their own schedules. A value one task writes is seen by another on its next scan.
  This is why a trip latched in `protection.ld` reaches the sequencer's step one sequence scan later; the test
  allows for it (§10).

### `nautilus/tags/station.yaml`

This file holds everything that is not I/O:

- **Setpoints (role `setpoint`):** pressure setpoints and PID gains, anti-surge gains and lines, lead/lag
  thresholds, protection limits, fan and dump band. They can be changed live from the dashboard, and they are
  the tuning surface of the station.
- **States (role `state`):**
  - Station: `StationState`, `StationESD`, `ESD_FirstOut`, `StationLoad`…
  - Units: 24 tags per unit, generated for U1 and U2. These are the sequencer outputs (`U1_Step`,
    `U1_FuelReq`, …), the protection outputs (`U1_Trip`, `U1_FirstOut`, `U1_Alarm`) and the anti-surge outputs
    (`U1_SurgeMargin`, `U1_ASV_Open`).

Every tag has an `init` and a `desc`. The descriptions show in the dashboard, in test failure traces, and as
hover text in the editor.

---

## 6. ST: the sequences

### 6.1 `lib/unit_sequencer.st`: one unit's start/stop sequence

A `FUNCTION_BLOCK`, instantiated twice (`u1`, `u2`). It is a classic **step sequencer**: an INT `Step` and a
`CASE` that only ever moves forward on a transition condition.

```
 0 STOPPED -Start^-> 1 PRELUBE -lube>=20 for 5 s-> 2 PURGE -USV open, 10 s-> 3 PRESSURIZE
   -vent closed, |case-header|<15, 2 s-> 4 OPEN DISCHARGE -UDV open & station DV open-> 5 CRANK
   -speed>=20 % for 8 s-> 6 IGNITE -flame-> 7 ACCELERATE -speed>=idle-2-> 8 WARM-UP -20 s-> 9 LOADED
 9 -Stop-> 10 UNLOAD -at idle-> 11 COOLDOWN -20 s-> 12 RUNDOWN -speed<5 %-> 13 POSTLUBE -20 s-> 0
 any -Trip-> 20 SHUTDOWN -trip reset, stopped, 20 s-> 0
```

**The step timer:**

```st
inStep(IN := (Step = prevStep), PT := T#24H);
prevStep := Step;
```

`inStep.ET` is "time in the current step". When the step changes, `Step = prevStep` is FALSE for one scan,
which resets the TON. Then it counts again. Every step's timeout (`inStep.ET >= T#20S`) uses it, so no step can
hang forever. A stuck step sets **`SeqFault`**, which the protection turns into a shutdown with first-out 10.

**Priority order** at the top of each scan:

1. **Trip wins.** Any step other than 0 or 20 jumps to 20 SHUTDOWN.
2. **Stop** depends on where the unit is:
   - Before light-off (steps 1–5) there is nothing hot, so it goes straight to POSTLUBE.
   - While fired but not loaded (6–8), it goes to RUNDOWN: fuel off.
   - Loaded (9), it goes to UNLOAD: a controlled stop through idle and cooldown.
3. Then the `CASE` evaluates the current step's transition.

**Outputs are computed from the step**, after the `CASE`, as plain range comparisons:

```st
FuelReq := (Step >= IGNITE) AND (Step <= COOLDOWN);
VentCloseReq := (Step >= PRESSURIZE) AND (Step <= RUNDOWN);
StarterReq := (Step = CRANK) OR (Step = IGNITE) OR ((Step = ACCELERATE) AND (Speed < STARTER_CUTOUT));
```

This is the "outputs as a function of state" style:
- The output for a step lives in exactly one place.
- It can't be left on by a forgotten reset.
- You can read the whole output table at a glance.

The lube oil request also covers SHUTDOWN while the shaft still turns plus 20 s: **post-lube after a trip
protects the bearings**.

`ASCForce := NOT Loaded` tells the anti-surge block to hold the recycle valve **fully open** in every step but
LOADED. Starting, warming up and stopping are all at low flow, which is exactly where a compressor surges.

`SeqSpeed` is the idle speed (68%) during ACCELERATE, WARM-UP, UNLOAD and COOLDOWN, and 0 otherwise. Once
LOADED, the station's split range sets speed instead (§8.1).

### 6.2 `sequence.st`: the station

**Station state machine** (`StationState`):

| State | Name | Entry / exit |
|---|---|---|
| 0 | DOWN | STN START pressed → 1 |
| 1 | PRESSURIZING | SV-101 open and suction within `PressurizedDP` of the upstream line → 2. Not in 60 s → back to 0 with `StationStartFail` |
| 2 | READY | units may start. A unit LOADED → 3 |
| 3 | ONLINE | no unit loaded → back to 2 |
| 4 | STOPPING | both units at 0 or 20 → 0 |
| 9 | ESD | while `StationESD`. On reset → 0 |

STN STOP from any of states 1–3 goes to 4. ESD overrides everything: the `IF StationESD` wraps the `CASE`.

The station's requests follow from the state:

```st
SV101_Req := (StationState >= PRESSURIZING) AND (StationState <= STOPPING);
DV102_Req := (StationState >= READY) AND (StationState <= STOPPING);
BV103_CloseReq := StationState = ONLINE;            (* bypass closes only while compressing *)
BDV104_CloseReq := StationState <> ESD;             (* blowdown held closed except in ESD *)
```

**Lead/lag** (only with the AUTO selector on):

- `SS_LeadUnit2` swaps which unit is "lead". The code maps the two units into lead and lag variables first, so
  the decisions are written once.
- **Start the lead:** the station is READY and no unit is running.
- **Start the lag**, either:
  - immediately, if the lead is shut down and can't start; or
  - after `lagStartTmr`: the lead loaded, `StationLoad ≥ 95%` and discharge still 15 psi under setpoint for
    20 s. The lead is flat out and still can't make pressure.
- **Stop the lag:** `lagStopTmr`, both loaded with station load ≤ 25% for 30 s. Both are recycling, which
  wastes fuel.

The timers are the **hysteresis**: neither decision is made on a transient.

Finally the unit commands combine the panel buttons, lead/lag and the station state:

```st
U1_StopReq := NOT U1_PB_Stop_NC OR (StationState = STOPPING) OR (StationState = DOWN) OR (stopLag AND leadIs2);
```

The stop buttons are **normally closed**: they read TRUE at rest and FALSE when pressed, so a broken wire acts
as a stop. Hence `NOT U1_PB_Stop_NC`.

Both `UnitSequencer` instances are called with named inputs (`:=`) and named outputs (`=>`). Every output goes
straight to a station tag.

---

## 7. LD: protection and interlocks

### 7.1 Ladder conventions used here

| Element | Meaning |
|---|---|
| `X` / `/X` | normally open / normally closed contact |
| `+X` | rising-edge contact (true for one scan when X goes TRUE) |
| `[ A \| B ]` | a parallel branch (OR) |
| `GE(a,b)`, `LT(a,b)`… | comparison contacts |
| `( X )` | coil: X follows the rung |
| `( S X )` / `( R X )` | set / reset (latch) coils |
| `{ X := v }` | move, executed when the rung is true |
| `t:TON(PT := T#1S)` | an on-delay in series: the rung must hold true for 1 s |

Every rung has a name and a comment, and stays at about six elements or fewer.

### 7.2 `lib/unit_protection.ld`: one unit

**1. Detection rungs.** Each shutdown has a dedicated rung with its own delay, chosen per hazard:

```
RUNG vib        GE(Vibration, VibTripSP) tv:TON(PT := T#1S) ( TripVib )
RUNG lube       Turning LT(LubeOil, LubeTripSP) tl:TON(PT := T#3S) ( TripLube )
RUNG overspeed  GE(Speed, OverspeedSP) ( TripOverspeed )             (* no delay: runaway is fast *)
RUNG flame      Fired /Flame tf:TON(PT := T#1S) ( TripFlame )        (* fuel on, no flame = raw gas *)
```

- Low lube counts only while `Turning` (speed ≥ 10%). A stopped unit with the pump off isn't a fault.
- Flame failure counts only while `Fired`.

These **conditioning contacts** are what make a trip system usable instead of nuisance-tripping.

**2. First-out.** Each cause writes its code only while `FirstOut` is still 0:

```
RUNG fo_vib   TripVib EQ(FirstOut, FO_NONE) { FirstOut := FO_VIB }
```

The first rung to fire wins. A unit that trips on vibration will often show a flame failure a second later as
it runs down. First-out tells the operator which one *caused* the shutdown. The rungs are ordered by priority,
so when two causes arrive in the same scan, the earlier rung wins.

**3. Lockout:**

```
RUNG trip_set    [ UnitCause | StationCause ] ( S Trip )
RUNG trip_reset  +Reset /UnitCause /StationCause ( R Trip )
```

- `Trip` is **latched**.
- RESET releases it only on its rising edge, and only if no cause is still present. Holding RESET, or pressing
  it with the vibration still high, does nothing.
- The same conditions clear `FirstOut`.

**4. Output permissives.** The request → command step from §1:

```
RUNG cmd_fuel    FuelReq /Trip /StationESD ( FuelCmd )
RUNG cmd_vent    VentCloseReq /Trip /StationESD ( VentCloseCmd )
RUNG cmd_lube    LubeReq ( LubeCmd )                 (* never blocked: bearings need oil during a trip *)
```

On a trip, fuel closes **in the same scan**, the unit valves close, and the vent opens: the unit blows down.
Lube oil is deliberately not interlocked.

### 7.3 `protection.ld`: the station

**ESD (49 CFR 192.167):**

```
RUNG esd_demand  [ /ESD1_PB_NC | /ESD2_PB_NC | GasConfirmed | FD202_Fire | GE(PT102_Discharge, DischargeHHSP) ] ( ESDDemand )
RUNG esd_set     ESDDemand ( S StationESD )
RUNG esd_reset   +PB_Reset /ESDDemand ( R StationESD )
```

- The structure is the same as the unit trips: causes, first-out, latch, and a guarded reset.
- Gas detection is confirmed for 2 s first (`gas_confirm`), so one spurious reading doesn't blow down a
  station.

**Valve rungs** turn the sequence's requests into commands, each blocked by `/StationESD`. DV-102 has two
extra features:

```
RUNG dv_equalized  LT(SUB(PT103_Mainline, PT102_Discharge), DVEqualizeSP) ( DV102_Equalized )
RUNG dv_cmd        DV102_Req /StationESD [ DV102_Equalized | DV102_OpenCmd ] ( DV102_OpenCmd )
```

1. **The equalizing permissive.**
   - It is one-sided: the line may be at most 50 psi *above* the header.
   - A large valve opening against a big differential would slam the empty header and the compressors
     behind it.
   - A header *above* the line (blocked in after a stop) just flows out, so that case is allowed. Bench
     testing showed this matters: §12.
2. **The seal-in.** `DV102_OpenCmd` in parallel keeps the valve open once opened, even if the header later
   sags below the line.

**Station shutdowns that trip the units but don't ESD the station:**
- `ScrubberHH`: LSHH for 1 s.
- `DischargeHigh`: PSH for 2 s, which takes the units off before PSHH would ESD the station.
- `DischTempHigh`: TSH for 5 s.

These are passed into both `UnitProtection` instances.

**Two FB instances as rungs:**

```
RUNG unit1  u1p:UnitProtection(StationESD := StationESD, ..., Trip => U1_Trip, FuelCmd => U1_FuelValveCmd, ...)
```

The instance's I/O is bound by name, as in ST. The instances are declared inline in the rung (`u1p:`), which is
why a separate `VAR … u1p, u2p : UnitProtection` was a duplicate-declaration error (§12).

**Snap-acting controls with hysteresis**, all one pattern:

```
RUNG dump  [ GE(LT110_Scrubber, DumpOpenSP) | LV110_DumpCmd ] /LE(LT110_Scrubber, DumpCloseSP) ( LV110_DumpCmd )
```

"Turn on at the high setting, stay on (seal-in), turn off at the low setting." It is used for the scrubber dump
(60 / 20%) and the two cooler fans (105 / 98°F and 112 / 104°F, staged).

**Alarms and lamps:**
- OIP lamps can only show PLC outputs, so every lamp has a rung copying a state to its output tag.
- `AnyAlarm` and `AnyShutdown` feed the stack light (§9).

---

## 8. FBD: pressure control and anti-surge

### 8.1 `control.fbd`

FBD syntax here:
- `wire = BLOCK(...)` is an internal connection.
- `Tag := expr` drives a tag.
- `inst : PID(...)` is a block instance, read as `inst.CV`.

**PIC-102 (discharge pressure):**

```
dischPic : PID(AUTO := StationOnline, PV := PT102_Discharge, SP := DischargeSP, KP := PIC_Kp, KI := PIC_Ki,
               CV_MAN := 0.0, CV_MIN := 0.0, CV_MAX := LoadLimitHi, DIRECT := FALSE, DT := ControlDtS)
```

- It is **reverse acting** (`DIRECT := FALSE`): pressure above setpoint lowers the output.
- Off AUTO (station not online) the PID **tracks** `CV_MAN = 0`. When the first unit loads, it starts from 0%
  (minimum speed) and ramps: **bumpless transfer**.

**PIC-101 (suction override)** is direct acting on suction pressure against `SuctionMinSP`. Normally suction is
well above 500 psig, so its output sits high. When the upstream pressure drops, it comes down.

**Low select with external reset limiting:**

```
StationLoad := MIN(dischPic.CV, suctPic.CV)
LoadLimitHi := MIN(100.0, ADD(StationLoad, OverrideMargin))
```

- Whichever controller wants *less* load wins. Discharge control is normal; the suction override protects the
  upstream line from being pulled down.
- **The classic problem with override control is windup.** The deselected controller keeps integrating toward
  100% and must unwind before it can take over. Feeding `LoadLimitHi` back as both PIDs' `CV_MAX` keeps each
  within `OverrideMargin` (10%) of the selected output. This is **external reset feedback**: the takeover is
  immediate.
- `LoadLimitHi` is written after both PIDs read it, so they use the previous scan's value. That one-scan delay
  is normal for this pattern.

**Split range:** one station load 0–100% drives two final elements:

```
load  0 -- CapRecycleBand (20) ------------------------- 100
speed  MinSpeed (70) -- flat --+-- rises linearly --> MaxSpeed (102)
recycle 100 % ---- falls to 0 -+-- 0 ------------------
```

- Below the band the units sit at minimum speed and the recycle valves open for **capacity control**: there's
  nothing slower to turn down to.
- Above it, load raises speed.
- Both divisions are guarded (`MAX(span, 0.1)`) so a band of 0 or 100 can't divide by zero.

**Speed references:** `U1_SpeedRef := SEL(U1_Loaded, U1_SeqSpeed, LoadSpeed)`. `SEL(G, IN0, IN1)` returns IN1
when G is TRUE. Loaded units take the station's speed; all others take the sequencer's idle or zero.

**Anti-surge per unit:** two `AntiSurge` instances. The output is converted to the fail-open close demand:

```
U1_ASV_CloseDemand := SUB(100.0, asc1.Out)
```

### 8.2 `lib/antisurge.fbd`: the UIC

**Network 1, the operating point.** It computes the surge-line flow at the present head, using the same
measurements a real Compressor Controls or Woodward controller uses:

```
ratio     = (Pd + 14.7) / (Ps + 14.7)
head      = (ratio - 1) / 0.8
surgeFlow = 168 * sqrt(max(head, 0.001)) * (Ps + 14.7)/615
```

**Network 2, the margin.** `Margin = (Flow/surgeFlow − 1) × 100`, clipped to −50…200 %.

- 0% means on the surge line. 10% means 10% more flow than the surge line.
- Worked example (it's also a test): Ps 600, Pd 800 → ratio 1.3254 → head 0.4068 → surge flow 107.1 MMSCFD.
  So 117.8 MMSCFD gives a margin of exactly 10%.

**Network 3, recovery.**

```
belowRecovery = AND(NOT Force, LT(Margin, RecoveryMargin))
recover : TOF(IN := belowRecovery, PT := T#3S)
forced = OR(Force, recover.Q)
```

If the margin crosses the **recovery line**, the PI is too slow. The valve steps fully open, and the TOF holds
it open 3 s after the margin recovers. This works **even in MANUAL**, a deliberate safety feature seen on the
bench (§12).

**Network 4, the PI.**

```
valveManual = SEL(forced, ManualPos, FULL_OPEN)
uicAuto     = AND(Enable, NOT forced)
uicPV       = LIMIT(PV_LO, Margin, PV_HI)          (* -20 ... 40 % *)
uic : PID(AUTO := uicAuto, PV := uicPV, SP := ControlMargin, ..., CV_MAN := valveManual,
          CV_MIN := UNDER_SHUT (-5), CV_MAX := 100, DIRECT := FALSE)
Out := MAX(MAX(uic.CV, 0), CapacityPos)
```

- **Reverse acting:** margin below the 10% control line raises the output, which opens the valve.
- **Forced** (not loaded, or recovering): the PID tracks 100%. When forcing ends, the PI starts from fully open
  and closes the valve smoothly.
- **MANUAL** (`Enable` FALSE): it tracks `ManualPos`.
- **The PV clip and the −5% floor** are workarounds for the PID builtin's anti-windup (§12).
- **`MAX(…, CapacityPos)`:** the valve opens to whichever is larger, anti-surge or capacity recycle. Neither
  function can close the valve below what the other needs.

---

## 9. ST: the panel

`panel.st` is deliberately simple:

- **SP +10 / SP −10:** each rising edge (`R_TRIG`) moves `DischargeSP` 10 psi, clamped to 700…940 psig. The top
  is held below the 950 PSH shutdown, so an operator can't ask for a pressure that trips the units.
- **Displays:** `REAL_TO_INT` copies of the values the panel shows. Displays are INT holding registers.
- **Stack light:** a bitmask, built by adding bits:

  ```st
  StackLight := 0;
  IF StationOnline THEN StackLight := StackLight + GREEN; END_IF;   (* 1 *)
  IF AnyAlarm      THEN StackLight := StackLight + AMBER; END_IF;   (* 2 *)
  IF AnyShutdown   THEN StackLight := StackLight + RED;   END_IF;   (* 4 *)
  ```

  So 3 means online with an alarm, and 4 means ESD or a unit shut down.

---

## 10. The acceptance tests

`nautilus/compressor_station_test.yaml` holds 31 tests that run in **virtual time** (`naut test .`): 60 seconds
of sequence runs in milliseconds, and timers assert exactly.

**There is no plant in a test.** Each test plays the plant by hand: it *gives* limit switches, pressures, and
speeds, and *expects* commands. That's what makes them unit tests of the control logic.

```yaml
- name: gas must hold 2 s, and the first-out keeps the first cause when fire follows
  given: { GD201_Gas: true }
  steps:
    - advance: 1.9s
      expect: { StationESD: false, L_GasDetected: true }
    - advance: 0.2s
      expect: { StationESD: true, ESD_FirstOut: 3 }
    - given: { FD202_Fire: true }
      scans: 2
      expect: { ESD_FirstOut: 3 }
```

The patterns used:

- **Timers are tested on both sides:** 1.9 s → not yet, 2.1 s → done. This catches a wrong preset in either
  direction.
- **Every abort path:**
  - fail-to-light;
  - a step timeout (prelube never sees oil);
  - the yard not pressurizing in 60 s;
  - start refused while the station is down.
- **Latch behavior:** RESET refused while the cause persists, then accepted.
- **Hysteresis:** the dump and the fans are tested at the on point, inside the band, and at the off point.
- **`until: 60s` with `expect`:** run until the expectation holds, failing if it takes longer. Used to get a
  unit to step 6 without scripting every step.
- **ST expressions** for approximate checks: `- ABS(U1_SurgeMargin - 10.0) < 0.1`.
- **The full happy path:** "unit 1 starts step by step, loads, and stops" walks all 13 steps in about 30 test
  steps, checking the commands at each.

When a test fails, `naut test` prints a trace of every tag the expectation touched over the last few scans,
with its description. That's how the two failures in the first run were found to be wrong tests:
- the unit was already at idle, so UNLOAD correctly went straight to COOLDOWN;
- the one-scan latency between the protection and sequence tasks.

---

## 11. Bench tools

### `tools/oip_mock.js`

A 50-line reimplementation of the OIP part runtime:

- `load()` evaluates a `behavior.js` with a `definePart` that captures its spec.
- `defaults()` reads param defaults.
- `makeCtx()` builds a `ctx` with `readTag` / `writeTag`, `approach`, `display`, `report`, `joints`, `lamps`.
- `step()` runs one tick and **fails if the behavior writes a joint or lamp it didn't declare**.

### `tools/oip_server.js`: a stand-in for OIP

It lets the whole system run closed loop without the OIP app:

- Loads `oip/scene.json`, runs the station part's real `behavior.js` at 60 Hz, and emulates every panel device
  from its scene params:
  - momentary buttons pulse 0.3 s;
  - E-stops are normally closed;
  - selectors drive their left/right tags.
- Implements a Modbus TCP server (function codes 1, 2, 3, 4, 5, 6, 15, 16) on port 5020, reading and writing the
  same `%IX/%QX/%IW/%QW` tag store the behavior uses.
- Copies OIP's watchdog: no poll for 1 s turns every `%Q` output off.
- Has an HTTP side on 5021:
  - `/state`: tags, Inspector readouts and the panel;
  - `/press?id=…`: operate a device;
  - `/param?key=…&value=…`: change a part param live.

It's a bench tool. It validates logic and the Modbus contract, not OIP's rendering.

### `tools/test_part.js`

Offline checks of the OIP side:

1. Every scene part's params exist in its package's behavior, with legal enum values.
2. The rig's joints and lamps equal the behavior's, both ways.
3. Five simulated minutes with no PLC:
   - the bypass equilibrium is ≈ 659 psig;
   - the bypass is open and SV-101 closed (fail-safe);
   - every register value fits in int16.

---

## 12. Design rules and the bugs they prevent

| Rule | Why | Where it showed up |
|---|---|---|
| **De-energize to trip.** Every command's FALSE state is the safe state | a dead PLC, cut cable or lost Modbus gives an ESD, not an uncontrolled plant | restarting Nautilus mid-run tripped U1 on low lube (first-out 3): the outputs dropped, the pump stopped while the shaft was still turning. Correct |
| **The anti-surge valve is commanded as a close demand** | 0 (lost signal) means fully open, the safe position | `RecycleCloseCmd`. Its first version closed the valve when unwired |
| **One writer per tag** | two programs writing a tag means whichever ran last wins | requests (`…Req`) are written only by ST; commands only by LD |
| **Sequences request, protection commands** | a sequencing bug can't bypass a trip | §1 |
| **Latch + first-out + guarded reset** | operators must see the *initiating* cause, and a reset must not re-arm a live fault | unit and station trips |
| **Timers on both sides of every limit** | a missing or wrong delay is caught by tests, not in the field | §10 |
| **Bumpless transfer and external reset** | no output jump on AUTO/MAN switching; overrides take over without unwinding | PIC-102/101, UIC |

**Four bugs found by running closed loop on the bench, and how each was fixed:**

1. **The PID builtin's anti-windup parks the output.**
   - Nautilus's `PID` integrates only when the step keeps the output within `CV_MIN…CV_MAX` (conditional
     integration).
   - With the margin at 200% (error −190, P term −380), every integral step would have taken the output below
     0. So the integral froze, and the valve sat **8.8% open** forever.
   - The fix has two parts:
     - The PI sees the margin clipped to −20…40%, so each integral step is small.
     - `CV_MIN` is −5%, so a frozen integral lands below zero, and `MAX(…, 0)` makes that a shut valve.
   - Lesson: **know your PID block's windup strategy**; it differs between vendors.
2. **A two-sided equalizing permissive deadlocked the restart.**
   - After a trip, the discharge header was blocked in at 809 psig while the line fell to 650.
   - `|ΔP| < 50` could never come true, so step 4 timed out and the unit shut down with first-out 10.
   - The permissive's real purpose is only to stop the line rushing *into* an empty header, so it is now
     one-sided.
3. **Divide by zero.** Setting `CapRecycleBand` to 0 divided by zero in the split range 1,120 times
   (Nautilus counts these in its scan statistics). Both spans are now floored at 0.1, and there's a test.
4. **Duplicate declarations.**
   - LD timers and FB instances placed inline in rungs (`tv:TON`, `u1p:UnitProtection`) are declared by the
     rung itself. Also listing them in `VAR` was an error.
   - An FBD wire named like an input pin (`manualPos` vs `ManualPos`; IEC names are case-insensitive) made a
     combinational loop.

---

## 13. How to extend it

**Add an I/O point:**

1. Add an `io(...)` line in `tools/build_project.py`, or a device helper call for a panel item.
2. If it's a station sensor or command, add the matching entry in `STATION_TAGS` / `UNIT_TAGS` in
   `behavior.js` and drive it.
3. Run `python3 tools/build_project.py` to regenerate the scene, manifest, tags and CSV.
4. Use the tag in a program and add a test. Then run `naut check .`, `naut test .` and
   `node tools/test_part.js`.

**Add a shutdown:**

1. Add a detection rung with a delay in `lib/unit_protection.ld`.
2. Add it to `unit_cause`.
3. Add a first-out code and rung, and document the code in the `U1_FirstOut` / `U2_FirstOut` desc.
4. Add a test for both sides of its timer.

**Add a third unit:** the unit logic is all function blocks, so this is mostly wiring.

1. In `behavior.js`, extend `UNIT_X` and the loops over `units`, and add `u3` tags.
2. In `build_station_part.py`, add the unit's geometry.
3. In `build_project.py`, extend the `for k in (1, 2)` loops and the panel.
4. In `station.yaml`, add the `U3_` state tags.
5. Add `u3 : UnitSequencer`, `u3p : UnitProtection` and `asc3 : AntiSurge` instances.
6. Generalize lead/lag to a duty rotation.

**Change tuning live:**
- Every gain and limit is a `setpoint` tag. Change it from the dashboard at http://127.0.0.1:8081 while the
  station runs. Watch `U1_SurgeMargin` and `PT102_Discharge`.
- When you're happy, copy the value into `init:` in `tags/station.yaml`.
