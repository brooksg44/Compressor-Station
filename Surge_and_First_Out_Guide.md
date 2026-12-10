# Surge and First-Out Guide

How to drive a compressor into surge on purpose, and how to trigger every first-out code (the **1ST OUT**
display and the amber name readout under it).

Two kinds of knobs are used:

- **OIP station part settings.** Click anything in the yard to select **Compressor Station 410**. The settings
  are in the Inspector, under the **Process** and **Faults** groups.
- **Nautilus tags.** Change them on the Nautilus dashboard (http://127.0.0.1:8081) or from a terminal:
  ```
  curl -X POST 127.0.0.1:8081/api/tags -H 'Content-Type: application/json' \
       -d '{"name": "U1_ASC_Auto", "value": false}'
  ```
  These are live changes. A tag goes back to its value in `nautilus/tags/station.yaml` when `naut run` restarts.

Start every exercise from a running station: **STN START**, AUTO selected, and U1 LOADED (U1 STEP shows
`LOADED_STEP`).

---

## Part 1: Making a compressor surge

### What surge is

A centrifugal compressor needs a minimum flow at each head (pressure rise). Below it, the compressor can't
hold the pressure it has built: gas flows backward through the wheel, the discharge pressure drops, the flow
recovers, and the cycle repeats a few times a second. Each surge cycle slams the thrust bearing and heats the
gas. Real machines can be wrecked in seconds.

On the panel the **U1 MARGIN %** display shows the distance from surge: `(flow / surge-line flow − 1) × 100`.
0 % is on the surge line.

### Why it won't surge on its own

Three layers of protection keep the margin positive. To see surge you remove them one at a time:

| Layer | Where | What it does | Tag that disables it |
|---|---|---|---|
| 1. UIC (anti-surge PI controller) | `lib/antisurge.fbd` | Opens the recycle valve (ASV) to hold the margin at the 10 % control line | `U1_ASC_Auto` = false (the valve goes to `U1_ASC_ManualPos`, default 0 % = shut) |
| 2. Capacity recycle (split range) | `control.fbd` | Below 20 % station load, opens the ASVs for capacity | `CapRecycleBand` = 0 |
| 3. Surge recovery | `lib/antisurge.fbd` | Margin below `ASC_RecoveryMargin` (0 %) → valve steps fully open for 3 s, even in MANUAL | `ASC_RecoveryMargin` = −100 (the margin can't go that low, so recovery never fires) |

### Recipe A: watch the controller save it (layers intact)

1. Station part: **Downstream demand** = `Fixed`, **Fixed demand (%)** = `15`.
2. Speed falls to minimum (70 %). Over a minute or two, U1 MARGIN % drops toward **10**.
3. At 10 % the UIC opens the ASV: U1 ASV % rises, the **RECYCLE** lamp lights, the orange stem slides open, and
   the margin holds at 10 %. That is normal low-load operation.

### Recipe B: surge recovery cycling (layers 1 and 2 off)

1. Same low demand as recipe A.
2. Set `U1_ASC_Auto` = `false` and `CapRecycleBand` = `0`.
3. The ASV closes and the margin falls through 10 % toward 0.
4. At 0 % the recovery step fires: the ASV opens fully for 3 s, the margin jumps, then the valve shuts again.
   The margin cycles around the surge line. **U1 ALARM** flickers with the surge alarm (margin below 0).

### Recipe C: real surge (all three layers off)

1. Recipe B, plus `ASC_RecoveryMargin` = `-100`.
2. Nothing opens the valve now. Here is what a bench run with the station simulator showed (timings will vary):

   | Time after U1_ASC_Auto = false | What happened |
   |---|---|
   | 0 | Margin about 120 %, speed coming down to 70 % |
   | about 3 min | Margin reaches 10 %; nothing opens |
   | about 3.5 min | Margin reaches 0 %: **U1 ALARM** on, surge beacon on the compressor flashes red, ASV readout in the yard says `SURGE` |
   | the next 60–75 s | Repeated surges (the station part counted 29). MARGIN % swings between about 0 and −50, flow collapses and rebounds, vibration spikes to about 4 mils, discharge temperature rises |
   | then | **U1 shut down, 1ST OUT = 8 `FO_PSH`.** At minimum speed with no recycle, the unit pushed more gas than the 15 % demand could take, and discharge pressure reached the 950 psig PSH setting |

   Vibration peaks are right at the 4.0 mil trip setting. If they stay over it for a full second, the shutdown is
   `FO_VIB` (2) instead. Whichever arrives first wins: that is exactly what a first-out is for.

3. **Put it back:**
   - `ASC_RecoveryMargin` = `0`
   - `CapRecycleBand` = `20`
   - `U1_ASC_Auto` = `true`
   - press **RESET**
   - In AUTO the station restarts a unit by itself.

Use `U2_ASC_Auto` for unit 2. In MANUAL you can also crack the valve by hand with `U1_ASC_ManualPos` (% open):
at about 30–40 % the margin settles positive without the controller. This shows what the UIC is doing for you.

---

## Part 2: Triggering each first-out

1ST OUT (and the amber readout under it) records the **first** cause that shut the unit down. Later causes
can't overwrite it. After every test: clear the cause, then press **RESET**. RESET does nothing while a cause is
still active. Both the trip and 1ST OUT clear, and the readout returns to `FO_NONE`.

| Code | Name | How to trigger it | What you'll see |
|---|---|---|---|
| 1 | `FO_ESD` | Press **ESD 1** (panel) or **ESD 2** (yard gate post). Or turn the **GAS** selector for 2 s, or **FIRE**. | Station ESD: STATION shows `ESD`, the yard blows down through the stack, **both** units show `FO_ESD`. Release the button or return the selector to NORMAL, then RESET. |
| 2 | `FO_VIB` | Station part **Unit 1 fault** (`u1Fault`) = `vibration` | Vibration climbs from about 1 mil. ALARM at 2.5 mils, shutdown at 4.0 mils held for 1 s, about 30 s after the fault is set. |
| 3 | `FO_LUBE` | `u1Fault` = `lube` **while the unit is running** | Lube oil pressure drops to 11 psig: ALARM below 25, shutdown below 15 psig held for 3 s. |
| 4 | `FO_T5` | `u1Fault` = `exhaust` while running | T5 (exhaust temperature) climbs: ALARM at 1,080 °F, shutdown at 1,150 °F held for 2 s. |
| 5 | `FO_OVERSPEED` | Nautilus tag `OverspeedSP` = `65` while U1 is loaded (it runs at 70 % or more) | Immediate shutdown, no delay. Set `OverspeedSP` back to `105` before RESET. |
| 6 | `FO_FLAME` | `u1Fault` = `flameout` while running, **or** `failToLight` before a start | Flameout: the flame lamp goes dark and the unit shuts down after 1 s. Fail to light: the unit cranks, sits in IGNITE for 6 s, and shuts down. |
| 7 | `FO_SCRUBBER` | Station part **Liquid slug** (`slug`) = `yes` | The scrubber level climbs and LV-110 dumps at 60 %. If the dump can't keep up, LSHH-110 trips after 1 s and **both** units show `FO_SCRUBBER`. To force it, also raise `liquidRate`. |
| 8 | `FO_PSH` | Nautilus tag `DischargeHiSP` = `840`, below the 850 psig setpoint PIC-102 holds. Or run recipe C above. | Discharge at or above the setting for 2 s: **both** units shut down, without a station ESD. Set `DischargeHiSP` back to `950`. |
| 9 | `FO_TSH` | Station part **Aftercooler fans failed** (`fanFail`) = `yes` and **ambient** (`ambientF`) = `105` | TT-105 discharge temperature rises: alarm at 125 °F, **both** units shut down at 135 °F held for 5 s. It can take a few minutes. |
| 10 | `FO_START` | `u1Fault` = `lube` **before** starting U1 (unit at `STOPPED`), then start it | PRELUBE waits for 20 psig of lube oil, which never comes (11 psig). After 20 s the step times out: shutdown with `FO_START`. Checked on the bench: 21 s. |

### Why the same fault gives different first-outs

- **Lube fault:** running → `FO_LUBE` (3), but before a start → `FO_START` (10). The low-lube trip counts only
  while the shaft turns (above 10 % speed). Before a start, what fails is the PRELUBE step waiting for
  pressure.
- **Station causes (1, 7, 8, 9)** shut down **every** unit and show on both 1ST OUT displays. Unit causes (2–6,
  10) affect only their own unit.
- **Surge** shows as whichever protection catches its effects first: `FO_PSH` or `FO_VIB` (recipe C).
  Real stations often add a dedicated "repeated surge" shutdown. This project doesn't, which is why surge with
  the protections removed ends in the PSH or vibration trip.

### Watching a first-out race

`gas must hold 2 s, and the first-out keeps the first cause when fire follows` in
`nautilus/compressor_station_test.yaml` shows the idea. To see it live:

1. Set `u1Fault` = `vibration`.
2. Within about 20 s, before it trips, press **ESD 1**.
3. 1ST OUT reads `FO_ESD`, not `FO_VIB`, even though the vibration keeps rising afterwards.

### Station-level first-out

The station ESD has its own first-out, the `ESD_FirstOut` tag in `protection.ld`. It isn't on the panel; read
it on the Nautilus dashboard:

| Code | Cause |
|---|---|
| 1 | ESD-1 (panel) |
| 2 | ESD-2 (yard gate) |
| 3 | Gas confirmed (GD-201) |
| 4 | Fire (FD-202) |
| 5 | Discharge high-high (PSHH-102, 985 psig) |

---

## Resetting everything

Station part:

| Setting | Value |
|---|---|
| `u1Fault` / `u2Fault` | `none` |
| `slug` | `no` |
| `fanFail` | `no` |
| `ambientF` | `92` |
| `demandMode` | `swing` (or `fixed` at a value you like) |

Nautilus tags (or restart `naut run`):

| Tag | Value |
|---|---|
| `U1_ASC_Auto` / `U2_ASC_Auto` | `true` |
| `CapRecycleBand` | `20` |
| `ASC_RecoveryMargin` | `0` |
| `OverspeedSP` | `105` |
| `DischargeHiSP` | `950` |

Then release any ESD button and put GAS and FIRE on NORMAL. Press **RESET**, then **STN START** if the station
is DOWN.
