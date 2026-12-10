# Compressor Station 410: Open Industry Project + Nautilus

A two-unit natural gas compressor station on a transmission mainline, simulated in **Open Industry Project
(OIP)** and controlled by a **Nautilus** soft PLC over Modbus TCP. The control is written in all three IEC
languages, each where it fits best:

| Language | File | What it does |
|---|---|---|
| **ST** | `nautilus/sequence.st`, `lib/unit_sequencer.st` | station states, lead/lag auto sequencing, each unit's 13-step start/stop sequence |
| **LD** | `nautilus/protection.ld`, `lib/unit_protection.ld` | station ESD with first-out, unit shutdowns with first-out, output permissives, valve interlocks, scrubber dump, cooler fans, alarms, lamps |
| **FBD** | `nautilus/control.fbd`, `lib/antisurge.fbd` | PIC-102 discharge pressure with the PIC-101 suction override (low select), split range, per-unit anti-surge (UIC) |
| **ST** | `nautilus/panel.st` | panel displays, stack light, setpoint buttons |

For a file-by-file walkthrough of every program, the process model and the tools, see
**[Detailed_Code_Explanation.md](Detailed_Code_Explanation.md)**.

The process follows `~/Resume/Gas_Pipeline_Control_Processes.md` (sections 2 and 10). The section numbers
cited in each program header point there.

## The station

```text
 UPSTREAM                                                                  DOWNSTREAM
 MAINLINE ===PT-100===+========[ BV-103 bypass, check valve ]=======+===PT-103===> MAINLINE
                      |                                             |
                 [ SV-101 ]                                    [ DV-102 ]
                      |                                             |
             [ V-110 scrubber ]--[ LV-110 ]--> liquid drain   [ E-301 aftercooler ]  TT-105
                      |                                             |   (fans 1 and 2)
                      |  PT-101                                     |  PT-102
               SUCTION HEADER                               DISCHARGE HEADER
                      |                                             |
                      |                                             +--[ PSV-105 ]--> relief
                      |                                             |
                      +--[ USV ]--+--( C-1 / GT-1 )--+--[ UDV ]-----+
                      |           |                  |              |
                      |           +---[ ASV-1 ]<-----+              |
                      |                                             |
                      +--[ USV ]--+--( C-2 / GT-2 )--+--[ UDV ]-----+
                      |           |                  |
                      |           +---[ ASV-2 ]<-----+
                      |
                      +--[ BDV-104 ]--> blowdown stack   (vents both headers on ESD)
```

Gas normally takes the bypass (BV-103). When the station is online the bypass closes, so gas goes SV-101 ->
scrubber -> suction header -> the units -> discharge header -> aftercooler -> DV-102 and back to the mainline.
Each unit's anti-surge valve (ASV) recycles gas from its compressor's discharge back to its suction.

- Each unit is a gas turbine driving a centrifugal compressor. Each has a lube oil pump, starter, fuel valve,
  ignitor and flame detector, a case vent, suction and discharge valves, and an anti-surge recycle valve.
- Fail-safe outputs (de-energize to trip):
  - Fail closed: SV-101, DV-102 and fuel.
  - Fail open: BV-103, BDV-104, the unit case vents and the anti-surge valves. The ASV is commanded as a
    *close demand*, so a lost signal opens it.
- If Nautilus stops, OIP de-energizes every output within 1 s. The station then takes its ESD posture on its
  own: units off, gas through the bypass, yard blown down.
- In the 3D scene, gas flow shows as markers moving along the pipes. Plumes show at the blowdown stack, PSV,
  vents and turbine exhausts. Valve stems stroke, with open/closed lamps on each valve. Shafts, fans and the
  scrubber float move. Gauges are on posts in the yard. Every valve and machine carries a name label: the
  drive-train labels (compressor, coupling, gas producer, combustor/ignitor, power turbine) sit on the right side
  of each unit with leader bars, so the exhaust stack doesn't hide them from the front.

## Quick start

1. **OIP:** open the `oip/` folder (its `project.json`) in the OIP desktop app. In Simulation > PLC
   Controllers, PLC1 is the Modbus TCP server on port **5020**, unit 1. Press Play.
2. **Nautilus:**
   ```
   cd nautilus
   naut check .      # 0 errors
   naut test .       # 31 acceptance tests in virtual time
   naut run .        # dashboard and tag API on http://127.0.0.1:8081
   ```
   If OIP runs on another computer, change `host:` in `modbus_manifest.yaml` (better: in the map in
   `tools/build_project.py`, then rebuild).
3. **On the panel** (in front of the yard):
   - Press **STN START**. With **AUTO** selected (the default), the lead unit starts by itself.
   - In **MAN**, press **U1 START** or **U2 START**.

**No OIP to hand?** `node tools/oip_server.js --log 10` runs the same station behavior and panel on port
5020, and `naut run .` controls it. Operate the panel over HTTP:
- `curl 127.0.0.1:5021/press?id=pb_station_start`
- `curl 127.0.0.1:5021/param?key=demand&value=30`
- `curl 127.0.0.1:5021/state`

Device ids are in `oip/scene.json`.

## What you'll see

1. **Station start:** SV-101 opens and the yard pressurizes from the upstream line (STATION display shows 1,
   then 2; the amber readout under it names the state: PRESSURIZING, READY).
2. **Unit start** (U1 STEP display; the amber readout under it names the step, e.g. `OPEN_DISCHARGE`):
   - 1 prelube, 2 purge, 3 pressurize the case, 4 open discharge.
   - DV-102 opens once the discharge header is no more than 50 psi below the line.
   - 5 crank (starter spins), 6 ignite (exhaust plume and flame lamp).
   - 7 accelerate, 8 warm up at idle.
   - 9 **loaded**: the station goes ONLINE (green), the bypass closes, and the ASV closes from 100%.
3. **Load control:** PIC-102 raises speed until discharge reaches the 850 psig setpoint (SP +10 / SP −10
   buttons). The default `swing` demand cycles the downstream draw 40 → 115 MMSCFD over 8 minutes.
4. **Lead/lag:**
   - Lead at full load and discharge still 15 psi short for 20 s: the lag unit starts.
   - Both units at low load for 30 s: the lag unit unloads, cools down 20 s, runs down, postlubes and stops.
5. **Anti-surge:** as demand falls, each unit's margin drops toward the 10% control line. The UIC opens the
   recycle valve and holds it there (U1 MARGIN display, RECYCLE lamp). Below 20% station load the split range
   opens the recycle valves for capacity too.

## Demos

| Try | How | Expect |
|---|---|---|
| **ESD** | press **ESD 1** (panel) or **ESD 2** (yard gate post) | SV/DV close, bypass and BDV-104 open, the yard blows down through the stack, both units shut down; first-out 1 or 2; red stack light. Release, then RESET |
| **Gas / fire** | turn the GAS selector (2 s confirm) or FIRE | ESD with first-out 3 or 4 |
| **Vibration trip** | station part param `u1Fault` = `vibration` | amber alarm at 2.5 mils, shutdown at 4.0, U1 1ST OUT = 2. Set the fault back to `none`, RESET |
| **Other unit faults** | `lube`, `exhaust`, `flameout`, `failToLight` | first-outs 3, 4, 6, 6 |
| **Liquid slug** | `slug` = `yes` | scrubber fills, LV-110 dumps at 60%; if it can't keep up, LSHH shuts both units down (first-out 7) |
| **Hot day, fan failure** | `fanFail` = `yes`, `ambientF` = 105 | TAH-105 at 125°F, TSH at 135°F (first-out 9) |
| **Demand step** | `demandMode` = `fixed`, `demand` 90 → 20 | PIC-102 unloads, the ASVs and the capacity recycle open, the lag unit stops |
| **Surge recovery** | at low demand, dashboard: `U1_ASC_Auto` = false, `CapRecycleBand` = 0 | with the PI off the margin falls to the surge line. The recovery response still steps the valve fully open for 3 s, so it cycles around the line. Set `ASC_RecoveryMargin` = −100 to remove that too and see the unit surge (vibration, surge lamp) |
| **Suction override** | lower `upstreamPsig` to 560 | PIC-101 takes the load (`SuctionOverride`) to keep suction above 500 psig |

Step-by-step recipes for surge and for every first-out code are in
[Surge_and_First_Out_Guide.md](Surge_and_First_Out_Guide.md).

## Panel and I/O

The complete map is in `oip/oip_io_map.csv`: 124 points, with Nautilus tag, OIP address, Modbus table and
offset, scaling and description. It is generated, together with `oip/scene.json`,
`nautilus/modbus_manifest.yaml` and `nautilus/tags/io.yaml`, by **`tools/build_project.py`**, the one place
the map is edited.

| OIP address | Modbus | Contents |
|---|---|---|
| `%IX0.0–1.0` | discrete 0–8 | station valve limits, LSHH-110, PSV lifting |
| `%IX2.x` / `%IX3.x` | discrete 16–21 / 24–29 | unit 1 / 2 valve limits, vent closed, flame |
| `%IX4.0–6.3` | discrete 32–51 | panel: STN START, STN STOP (NC), ESD 1/2 (NC), RESET, SP±, GAS, FIRE, LEAD, AUTO, unit START/STOP (NC) |
| `%IW0–7` | input 0–7 | PT-100…103, FT-104, TT-105, LT-110, FT-106 (×10) |
| `%IW10–18` / `%IW20–28` | input | unit speed, flow, Ps, Pd, Td, vibration (×100), lube, T5 (×1), ASV position |
| `%QX0.0–0.6` | coil 0–6 | SV open, DV open, BV close, BDV hold closed, LV dump, fans 1 and 2 |
| `%QX1.x` / `%QX2.x` | coil 8–14 / 16–22 | unit lube, USV, UDV, vent hold closed, starter, fuel, ignitor |
| `%QX4.x–6.x` | coil 32–52 | panel lamps |
| `%QW0–3` | holding 0–3 | unit speed refs, ASV close demands (×10) |
| `%QW10–34`, `%QW40` | holding | panel displays, stack light |

## Files

```
README.md                    this file
Detailed_Code_Explanation.md how every file works, and the design rules behind it
oip/                         the OIP project: project.json, scene.json, parts/ (the station part and the panel parts)
  parts/user.compressor-station/behavior.js   the process model: pressures, flows, compressor map, turbines, faults
  oip_io_map.csv
nautilus/                    the Nautilus project (nautilus.yaml, programs, lib/, tags/, tests)
tools/
  build_project.py           the I/O map → scene, Modbus manifest, I/O tags, CSV
  build_station_part.py      the station's 3D rig → parts/user.compressor-station/manifest.json
  oip_server.js              bench stand-in for OIP (Modbus TCP + HTTP) running the real behavior.js
  oip_mock.js                the part runtime the two scripts above use
  test_part.js               offline checks: scene params, rig vs behavior, open-loop physics
```

## What has been verified, and what hasn't

- `naut check`: 0 errors. `naut test`: 31/31. `node tools/test_part.js`: all checks pass.
- **Closed loop against `tools/oip_server.js`**, which runs the real `behavior.js` over real Modbus TCP:
  - station start and unit start to loaded;
  - lag start and lag stop;
  - the anti-surge holding the 10% line, and the recovery response;
  - ESD blowdown and reset;
  - restart after a trip.
  
  Scan counters: 0 I/O errors, 0 logic errors, 0 divide-by-zero.
- **Not verified in the OIP desktop app itself.** The 3D layout, the panel's look and reach, and the OIP
  app's own Modbus server are untested. Open it once, check the scene renders and that PLC1 shows connected,
  and adjust positions in `tools/build_project.py` / `build_station_part.py` if anything overlaps.
- Two things found and fixed on the bench:
  - **The PID builtin's anti-windup.** It integrates only when the step keeps the output inside its limits, so
    with a large error it parked the ASV at 9% open. The anti-surge PI now sees the margin clipped to −20…40%
    and may run to −5% (read as shut).
  - **The DV-102 permissive.** It was two-sided, so it deadlocked when the discharge header was blocked in
    above the line after a stop. It now only stops the line from rushing back into a header that is below it.
