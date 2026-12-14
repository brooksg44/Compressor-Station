# Surge and First-Out Guide

How to drive a compressor into surge on purpose, and how to trigger every first-out code (the **1ST OUT**
display and the amber name readout under it). It starts with background on the parts of each unit, and Part 2
explains the station equipment behind each first-out code. Part 3 covers lead/lag sequencing of the two units,
and Part 4 the PIC-102 discharge pressure control.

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

## Contents

- [Background: the parts of a unit](#background-the-parts-of-a-unit)
  - [STARTER](#starter)
  - [GAS PRODUCER (GT-1 / GT-2)](#gas-producer-gt-1--gt-2)
  - [COMBUSTOR / IGNITOR](#combustor--ignitor)
  - [POWER TURBINE](#power-turbine)
  - [EXHAUST STACK](#exhaust-stack)
  - [COUPLING](#coupling)
  - [COMPRESSOR (C-1 / C-2)](#compressor-c-1--c-2)
  - [CHECK (discharge check valve)](#check-discharge-check-valve)
  - [USV and UDV (unit suction and discharge valves)](#usv-and-udv-unit-suction-and-discharge-valves)
  - [LUBE OIL PUMP (the lube oil system)](#lube-oil-pump-the-lube-oil-system)
  - [How it all fits the start sequence](#how-it-all-fits-the-start-sequence)
- [Part 1: Making a compressor surge](#part-1-making-a-compressor-surge)
  - [What surge is](#what-surge-is)
  - [The anti-surge valve (ASV)](#the-anti-surge-valve-asv)
  - [Why it won't surge on its own](#why-it-wont-surge-on-its-own)
  - [Recipe A: watch the controller save it (layers intact)](#recipe-a-watch-the-controller-save-it-layers-intact)
  - [Recipe B: surge recovery cycling (layers 1 and 2 off)](#recipe-b-surge-recovery-cycling-layers-1-and-2-off)
  - [Recipe C: real surge (all three layers off)](#recipe-c-real-surge-all-three-layers-off)
- [Part 2: Triggering each first-out](#part-2-triggering-each-first-out)
  - [You don't set a first-out: you cause one](#you-dont-set-a-first-out-you-cause-one)
  - [Where you create the causes](#where-you-create-the-causes)
  - [The test cycle (same for every code)](#the-test-cycle-same-for-every-code)
  - [Worked example: getting `FO_VIB` (2)](#worked-example-getting-fo_vib-2)
  - [Every code and how to cause it](#every-code-and-how-to-cause-it)
  - [What a shutdown does: blowdown](#what-a-shutdown-does-blowdown)
  - [Code 1 in detail: the BV-103 station bypass](#code-1-in-detail-the-bv-103-station-bypass)
  - [Code 1 in detail: the SV-101 and DV-102 isolation valves](#code-1-in-detail-the-sv-101-and-dv-102-isolation-valves)
  - [Code 1 in detail: gas and fire detection](#code-1-in-detail-gas-and-fire-detection)
  - [Code 7 in detail: the V-110 scrubber](#code-7-in-detail-the-v-110-scrubber)
  - [Code 8 in detail: pressure protection and PSV-105](#code-8-in-detail-pressure-protection-and-psv-105)
  - [Code 9 in detail: the E-301 aftercooler](#code-9-in-detail-the-e-301-aftercooler)
  - [Why the same fault can give different codes](#why-the-same-fault-can-give-different-codes)
  - [Watching a first-out race](#watching-a-first-out-race)
  - [Station-level first-out](#station-level-first-out)
- [Part 3: Lead/lag sequencing](#part-3-leadlag-sequencing)
  - [The two panel selectors](#the-two-panel-selectors)
  - [The four rules in AUTO](#the-four-rules-in-auto)
  - [Why the start and stop points are so far apart](#why-the-start-and-stop-points-are-so-far-apart)
  - [How the units share load](#how-the-units-share-load)
  - [Why choose a lead at all](#why-choose-a-lead-at-all)
  - [The acceptance tests](#the-acceptance-tests)
  - [Trying it in the simulator](#trying-it-in-the-simulator)
- [Part 4: Discharge pressure control (PIC-102)](#part-4-discharge-pressure-control-pic-102)
  - [Why control discharge pressure](#why-control-discharge-pressure)
  - [The control loop](#the-control-loop)
  - [From load to speed and recycle: the split range](#from-load-to-speed-and-recycle-the-split-range)
  - [PIC-101: the suction override](#pic-101-the-suction-override)
  - [Changing the setpoint](#changing-the-setpoint)
  - [Where PIC-102 fits in the pressure layers](#where-pic-102-fits-in-the-pressure-layers)
  - [It also decides when the lag starts](#it-also-decides-when-the-lag-starts)
  - [Trying PIC-102 in the simulator](#trying-pic-102-in-the-simulator)
- [Resetting everything](#resetting-everything)

---

## Background: the parts of a unit

Each unit (GT-1 and GT-2) is a **gas turbine driving a centrifugal compressor**. The yard labels its main parts.
From the starter end to the compressor end:

```
STARTER ─► GAS PRODUCER ─► COMBUSTOR/IGNITOR ─► POWER TURBINE ─► COUPLING ─► COMPRESSOR
           (air compressor   (fuel + spark =     (free turbine,              (the gas
            + its turbine)    hot gas)            drives the load)            pipeline machine)
                                                        └──► EXHAUST STACK
```

The left side, from the gas producer through the power turbine, is the **driver**. The compressor on the right
is the **driven** machine. This layout is typical of a two-shaft industrial gas turbine such as a Solar Taurus
or Mars.

### STARTER

An electric or pneumatic motor that spins the gas producer up to a speed where it can sustain combustion. A
turbine can't start itself: until enough air is flowing, there's nothing to burn.

- **CRANK:** `StarterCmd` comes on. The unit must reach **20 % speed and hold it for 8 s**. That spin also pushes
  air through the engine and clears out any leftover gas before ignition.
- **IGNITE and ACCELERATE:** the starter keeps helping until **50 % speed** (`STARTER_CUTOUT`), then drops out.
  Above that speed the turbine runs on its own power.
- The protection refuses `StarterCmd` on a tripped unit.

### GAS PRODUCER (GT-1 / GT-2)

This is the core of the engine: an **axial air compressor** on the same shaft as a small turbine. The air
compressor squeezes outside air to around 15–20 times atmospheric pressure. The hot gas from the combustor then
drives the small turbine, which turns that same air compressor. It's called the gas producer because its whole
job is to produce a stream of hot, high-pressure gas. On its own it delivers no power to the pipeline
compressor.

### COMBUSTOR / IGNITOR

This is where fuel gas, taken from the pipeline itself, mixes with the compressed air and burns.

- **IGNITE:** `FuelCmd` opens the fuel valve and `IgnitorCmd` fires the spark igniter. The flame detector
  (`BE_Flame`) must see a flame within **6 s**, or the unit trips with `FO_FLAME` (fail to light).
- Once the flame is lit, the igniter turns off. The flame keeps itself going.
- If the flame goes out while fuel is on for 1 s, that's a **flameout**, also `FO_FLAME`. Unburnt gas would be
  pouring into a hot engine, so fuel closes immediately.
- **T5** (exhaust temperature) shows how hot the combustion is running. It alarms at 1,080 °F and trips at
  1,150 °F held for 2 s (`FO_T5`). Too much heat would damage the turbine blades.

### POWER TURBINE

A **separate turbine on its own shaft** that is not mechanically connected to the gas producer. The hot gas
leaving the gas producer expands through it, turns it, and then goes out the **exhaust stack**. It's the only
part that delivers power to the load.

Because it's a separate "free" turbine, the power turbine and the compressor can run at a different speed from
the gas producer. That's how the station controls throughput with **speed**: more fuel gives more gas-producer
output and a faster power turbine.

- The speed signal (`Speed`, 100 % = 14,300 rpm) is the power turbine's speed.
- **Overspeed** at 105 % trips the unit with no delay (`FO_OVERSPEED`). If the load suddenly disappears, a free
  turbine can run away in seconds.
- **Vibration** is measured on the shaft train: 2.5 mils alarm, 4.0 mils trip (`FO_VIB`).

### EXHAUST STACK

Each unit has an **EXHAUST STACK**: the chimney that carries the turbine's hot exhaust up and away after it
leaves the power turbine. It's the last stage of the gas path through the turbine:

```
air in ─► GAS PRODUCER (compress) ─► COMBUSTOR (burn) ─► gas producer turbine ─► POWER TURBINE ─► EXHAUST STACK ─► atmosphere
```

#### What goes up it

The exhaust is **combustion products**: mostly hot air (a turbine burns with a lot of excess air), plus CO₂,
water vapor, and small amounts of NOx and CO. **It isn't raw natural gas.** That's the key difference from the
station's other stacks:

| Stack | What comes out | When |
|---|---|---|
| **EXHAUST STACK** (one per unit) | Burned exhaust, around 800–1,000 °F | Whenever the unit is fired |
| **BLOWDOWN** (BDV-104) | Raw pipeline gas | Station ESD |
| **Case vent** (UBV-1 and UBV-2) | Raw pipeline gas | Unit trip, purge or stop |
| **PSV-105** | Raw pipeline gas | Overpressure |

A plume from an exhaust stack is normal. A plume from any of the others means gas is being released. In the
simulator, the exhaust plume shows whenever that unit has a flame, from light-off until the fuel closes.

#### Why it's tall and separate

- **Heat:** the exhaust is hot enough to burn people and equipment, and to start fires in grass or insulation.
  The stack carries it well above the yard.
- **Keeping exhaust out of the air inlet:** if hot exhaust is drawn back into the turbine's own air inlet, the
  turbine loses power and runs hotter. The inlet and the stack are placed to prevent that.
- **Away from the gas vents:** hot exhaust is an ignition source, and the gas vent stacks release flammable gas.
  They're kept apart.
- **Noise:** real stacks contain a **silencer**, because turbine exhaust is very loud.

#### T5: the temperature the PLC watches

**T5** (`U1_TT_T5`) is the unit's turbine exhaust temperature. It's the PLC's main window into how hard the
combustion is working:

| T5 | Meaning |
|---|---|
| ~950 °F briefly | Light-off spike as the flame establishes at low speed |
| ~830 °F at 70 % speed, rising to ~1,030 °F at 100 % | Normal. More load means more fuel, which means a hotter exhaust |
| 1,080 °F (`T5AlarmSP`) | Unit ALARM |
| 1,150 °F for 2 s (`T5TripSP`) | Shutdown, **`FO_T5` (4)** |

The limit exists to protect the **turbine blades**, not the stack. The blades upstream are even hotter than T5,
and they're the most heat-stressed parts of the engine. Too much heat makes the metal slowly stretch and crack
(creep) and burns the protective coatings. A rising T5 at the same load means something is wrong: a clogged air
inlet, a damaged combustor, a fuel nozzle problem, or worn blades. Real units also watch the **T5 spread**: if
one of the ring of thermocouples reads very differently from the others, a burner has failed. The simulator uses
one T5 value.

**Unit 1 fault** = `exhaust` in the station part adds up to 450 °F of extra heat on top of the normal T5. It
climbs through the alarm to the trip, which is how Part 2 triggers `FO_T5`.

A note on the name: on many real two-shaft turbines, such as Solar's, "T5" is measured **between** the gas
producer turbine and the power turbine, not in the stack, because that's closer to the hottest metal. The
simulator simply calls it the turbine exhaust. The idea is the same either way.

#### Other things the stack does

- **Purging:** during **CRANK** the starter spins the engine with no fuel, so air blows through the combustor and
  out the stack. Any leftover gas is cleared before the igniter fires. That's one reason CRANK has to hold 20 %
  speed for 8 s.
- **Cooldown:** after a stop, the unit runs at idle (COOLDOWN), then coasts down. Air keeps flowing out the stack
  and carries heat away from the turbine parts.
- **Emissions:** exhaust stacks are the station's regulated **air emission** points. NOx and CO limits come from
  air permits (for example, Title V and NSPS for turbines). Many modern turbines use low-NOx combustors (Solar's
  **SoLoNOx**). Some have stack sampling ports or continuous emissions monitors (CEMS).
- **Waste heat:** around 70 % of the fuel's energy leaves through the stack as heat. Some stations recover it
  with a waste-heat boiler or a combined-cycle system. Most simply let it go.

### COUPLING

A flexible shaft connection between the power turbine and the compressor. It carries the torque and absorbs
small misalignment and thermal growth between the two machines as they heat up. A worn or misaligned coupling
is a classic cause of **high vibration**.

### COMPRESSOR (C-1 / C-2)

The centrifugal compressor that actually moves pipeline gas. Impellers spin the gas outward and raise its
pressure from suction to discharge. Everything in Part 1 applies here: the surge line, the ASV and the margin.
It sits between its USV (suction valve) and UDV (discharge valve), with the case vent on its casing.

### CHECK (discharge check valve)

The **CHECK** valve sits in each unit's discharge line, between the compressor and its UDV. It's a **one-way
valve**: gas can flow out of the compressor into the discharge header, but never back:

```
suction header ─┬─ USV ─ C-1 ─┬─ CHECK ─ UDV ─┬─ discharge header
                │             └─ ASV-1 ─┘     │
                └─ USV ─ C-2 ─┬─ CHECK ─ UDV ─┘
                              └─ ASV-2 ─┘
```

Like PSV-105, it's **purely mechanical**. A hinged flap or spring-loaded disc is pushed open by forward flow and
slams shut when the flow reverses. The PLC doesn't command it, and in this project it has no limit switch.

#### Why each unit needs one

1. **Two compressors share one discharge header.** When unit 1 is running and unit 2 is stopped, the header is
   at about 850 psig, but unit 2's case is at suction pressure or vented to atmospheric. Without a check valve,
   header gas would flow **backward** through unit 2. It would **spin the compressor backward**, so the shaft,
   the coupling and the power turbine would all turn in reverse, and bearings and dry gas seals aren't designed
   for that. It would also dump compressed gas back to the suction side or out the case vent, and rob unit 1 of
   the flow it's working to deliver.
2. **It's faster than any valve the PLC can move.** When a unit trips, fuel cuts off and the compressor slows
   down within seconds. The UDV takes time to stroke closed. During that gap, the header pressure is higher than
   the slowing compressor's discharge, so the flow tries to reverse. The check valve closes **at once**, as soon
   as the flow reverses, without waiting for a command. That keeps a tripping unit from being driven backward or
   pushed into a deep surge by the header gas.
3. **It holds the header during a surge.** In a surge, the compressor's own flow reverses for a moment, several
   times a second. The check valve keeps the header's stored gas from rushing back into the machine on each
   cycle, which would make every surge cycle worse.

#### Why the ASV takes off upstream of it

The recycle line (ASV-1 or ASV-2, see "The anti-surge valve (ASV)" in Part 1) branches off **between the
compressor and the check valve** and returns to that unit's own suction. This is deliberate:

- When the unit is starting or unloaded, it recycles only **its own** gas. It doesn't pull gas back from the
  shared header that the other unit is supplying.
- During a trip or surge, the check valve closes and the unit's recycle loop is left as a small, fast loop. The
  ASV can open and keep flow going through the slowing compressor, which is exactly what protects it from surge
  while it runs down.

Real stations follow the same rule: the anti-surge recycle takes off as close to the compressor discharge as
possible, upstream of the discharge check valve.

The simulator's bypass, BV-103, also has a check valve, which lets gas flow only from the upstream mainline to
the downstream mainline. While compressing, it blocks discharge gas from flowing backward through the bypass to
the suction side. As "Code 1 in detail: the BV-103 station bypass" in Part 2 explains, the closed BV-103 is the
real seal, and the check valve is the backup.

#### What the simulator models

From `oip/parts/user.compressor-station/behavior.js`:

```js
u.qudv = u.udv * K_UDV * Math.max(0, u.pcd - S.pyd)   // check valve: out of the unit only
```

The flow out through the UDV is limited by `Math.max(0, …)`. It flows only when the compressor's discharge
(`pcd`) is above the header (`pyd`), and is zero otherwise. That `max(0, …)` is the check valve.

#### Limits of a check valve

- **It isn't a tight shutoff.** Check valves leak, especially once worn. That's why the UDV must still close and
  the case vent must still open before anyone works on the unit. The check valve protects the machine. The UDV
  and the vent are what make it safe for people.
- **Slam.** A check valve that closes hard on a fast flow reversal produces a pressure surge and a loud bang.
  Real compressor stations use non-slam (spring-assisted) check valves for this reason.
- **No PLC feedback.** If one sticks open, the first sign is usually a stopped unit turning backward, or a unit
  that won't hold pressure on a restart.

### USV and UDV (unit suction and discharge valves)

The **USV** (unit suction valve) and **UDV** (unit discharge valve) are each compressor's own **isolation
valves**. They connect one unit to the station's shared suction and discharge headers. SV-101 and DV-102 isolate
the whole **station** from the pipeline. The USV and UDV isolate a single **unit** from the station, so one unit
can be stopped, blown down or worked on while the other keeps running.

```
              station suction header                         station discharge header
                     │                                                 │
                     ├── USV ── C-1 ──┬── CHECK ── UDV ────────────────┤
                     │      (case vent)└── ASV-1 ──┘ (back to C-1 suction)
                     └── USV ── C-2 ──┬── CHECK ── UDV ────────────────┘
                            (case vent)└── ASV-2 ──┘
```

#### Station valves compared with unit valves

| | SV-101 / DV-102 | USV / UDV |
|---|---|---|
| Isolates | The whole station from the pipeline | One unit from the station headers |
| Moved by | The station sequence (`sequence.st`) | The unit sequencer (`unit_sequencer.st`) |
| Closes on | Station ESD | Any trip of **that** unit, or a station ESD |
| Blowdown that goes with it | BDV-104 (the yard) | Case vent (one unit) |

See "Code 1 in detail: the SV-101 and DV-102 isolation valves" in Part 2 for the station valves.

#### When they open

`nautilus/lib/unit_sequencer.st` requests them by step:

```
USVReq := (Step >= PURGE)          AND (Step <= COOLDOWN);
UDVReq := (Step >= OPEN_DISCHARGE) AND (Step <= COOLDOWN);
```

Within one start, the valves and the case vent move in a set order:

| Step | USV | Case vent | UDV | Why |
|---|---|---|---|---|
| STOPPED, PRELUBE | Closed | Open | Closed | Unit isolated and depressurized |
| **PURGE** | **Opens** | Open | Closed | Header gas flows in through the USV and out through the vent, sweeping air out of the case. Waits for **ZSO-USV** and 10 s |
| **PRESSURIZE** | Open | **Closes** | Closed | The case fills from the suction header. Waits for the vent to confirm closed and the case to come within **15 psi** of the header (`EQUALIZED`) |
| **OPEN DISCHARGE** | Open | Closed | **Opens** | Case and header are equalized. Waits for **ZSO-UDV** **and** DV-102 open (`ZSO102_DV`) |
| CRANK through COOLDOWN | Open | Closed | Open | Running. The unit draws from the suction header and delivers to the discharge header |
| RUNDOWN, POSTLUBE | **Closed** | Closed, then open | **Closed** | The unit is isolated, then vented on its way back to STOPPED |
| SHUTDOWN (trip) | **Closed** | **Open** | **Closed** | Isolated and blown down in the same scan |

The order is the important part:

1. **USV before UDV.** The case fills slowly from the **suction** side at the lower pressure, not from the
   discharge header at 850 psig. Filling from the discharge side would slam high-pressure gas backward into the
   case.
2. **Equalize before the UDV opens.** The sequencer waits until the case is within 15 psi of the header. Opening
   a large valve against a big pressure difference wears the seat and sends a pressure shock through the
   piping. The DV-102 interlock follows the same idea.
3. **Both open before cranking.** A compressor spinning against a closed suction valve pulls a vacuum. Against a
   closed discharge valve it heads straight into surge. CRANK doesn't start until the gas has a path in and a
   path out.

#### How the protection closes them

From `nautilus/lib/unit_protection.ld`:

```
RUNG cmd_usv
  USVReq /Trip /StationESD ( USVCmd )
RUNG cmd_udv
  UDVReq /Trip /StationESD ( UDVCmd )
```

Any trip of that unit, or a station ESD, closes both valves **in the same scan**, whatever the sequencer is
asking for. Together with the case vent opening (`cmd_vent`), that's the unit-level ESD: **isolate, then blow
down**. The other unit's valves don't move on a unit trip, so the station can keep running on one unit.

The UDV takes time to stroke closed. Meanwhile the **CHECK** valve between the compressor and the UDV has already
closed by itself, so header gas can't flow backward into the slowing compressor during that gap.

#### They fail closed

`U1_USV_OpenCmd` and `U1_UDV_OpenCmd` are **open** commands, the same as SV-101 and DV-102. If the signal is lost,
the valves close and the case vent opens, so a dead PLC leaves every unit isolated and blown down.

#### Feedback

Each valve has open and closed limit switches: `U1_ZSO_USV` and `U1_ZSC_USV`, and `U1_ZSO_UDV` and `U1_ZSC_UDV`.
The same exist for unit 2. The sequencer uses the **open** switches as conditions to move to the next step. If a
valve doesn't confirm open in time (PURGE has a 30 s limit and OPEN DISCHARGE 60 s), the step times out and the
unit shuts down with **`FO_START` (10)**.

#### In the yard

Each unit's USV is on the suction side of its compressor, and its UDV is on the discharge side after the CHECK
valve. In the simulator you can watch them stroke during a start: USV in PURGE, vent closing in PRESSURIZE, UDV
in OPEN DISCHARGE. They close together when the unit trips.

### LUBE OIL PUMP (the lube oil system)

Each unit has a **lube oil system**: a pump that pushes oil through the bearings of the whole shaft train (gas
producer, power turbine and compressor). In the yard, each unit's **LUBE OIL PUMP** spins whenever it's running.

#### What the oil does

A turbine-compressor shaft turns at up to 14,300 rpm on **hydrodynamic (journal) bearings**: the shaft rides on
a thin film of pressurized oil and never touches the metal. The oil:

- **Carries the load.** Without the oil film, the shaft and the bearing touch, and at that speed the babbitt (the
  soft bearing lining) melts within seconds. The result is a **wiped bearing**, and often a damaged shaft.
- **Removes heat.** Friction and heat flowing along the shaft from the turbine would overheat the bearings. The
  oil carries that heat away to an oil cooler.
- **Holds the thrust bearing.** The thrust bearing resists the shaft's axial push. Surge hammers it, as described
  in Part 1, and it needs oil to survive that.

#### The two critical moments: before turning and after stopping

| Moment | Why the oil matters |
|---|---|
| **Before the shaft turns (PRELUBE)** | The bearings must be flooded **before** the first rotation. Starting dry for even a few turns scuffs the bearings |
| **While running** | Continuous film and cooling |
| **After the shaft stops (POSTLUBE)** | A hot turbine keeps soaking heat into the bearings after shutdown. Without oil flow, the oil left in them cooks into varnish and coke, and the bearings overheat. Real units post-lube for 30–60 minutes or more |

#### How the PLC runs it

**The request**, from `nautilus/lib/unit_sequencer.st`:

```
LubeReq := ((Step >= PRELUBE) AND (Step <= POSTLUBE))
        OR ((Step = SHUTDOWN) AND ((Speed >= STOPPED_SPEED) OR (inStep.ET < T#20S)));
```

The pump runs from PRELUBE through POSTLUBE. After a **trip**, it keeps running while the shaft is still turning,
and for at least 20 s after the trip.

**The protection never refuses it**, from `nautilus/lib/unit_protection.ld`:

```
RUNG cmd_lube (* lube oil is never refused: it protects the bearings through a shutdown too *)
  LubeReq ( LubeCmd )
```

Every other unit output (fuel, starter, USV, UDV and vent) has `/Trip` in its rung. Lube oil deliberately
doesn't. A shutdown is exactly when the bearings need oil most, while the shaft runs down.

**The start permissive** (PRELUBE step):

```
lubeOk(IN := (Step = PRELUBE) AND (LubeOil >= LUBE_OK), PT := T#5S);
```

Lube header pressure must be at least **20 psig and held for 5 s** before the sequence moves on to PURGE. If that
doesn't happen within **20 s**, the step times out and the unit shuts down with **`FO_START` (10)**.

**The running protection:**

| Lube pressure | Device | Action |
|---|---|---|
| ~45 psig | Normal | Simulator's normal header pressure |
| below 25 psig, shaft turning | **PSL** alarm (`LubeAlarmSP`) | Unit ALARM |
| below 15 psig for 3 s, shaft turning | **PSLL** trip (`LubeTripSP`) | Shutdown, **`FO_LUBE` (3)** |

Both only count while the shaft is turning, above 10 % speed (rung `turning`). A stopped unit has no oil
pressure, and that's normal, not an alarm.

#### Why the same fault gives two first-outs

With **Unit 1 fault** = `lube`, the pump only makes 11 psig:

- **While running:** the pressure falls below 15 psig with the shaft turning, the PSLL trips after 3 s, and the
  code is **`FO_LUBE` (3)**.
- **Before a start:** the shaft isn't turning, so PSLL doesn't count. But PRELUBE never sees 20 psig, so after
  20 s the step times out and the code is **`FO_START` (10)**. The sequence stops the start before the shaft
  ever turns dry, which is exactly the point of the permissive.

See also "Why the same fault can give different codes" in Part 2.

#### Signals

| Signal | What it is |
|---|---|
| `U1_LubePumpCmd` (`%QX1.0`) | Pump run command |
| `U1_PT_LubeOil` (`%IW16`) | Lube oil header pressure, psig |
| `LubeAlarmSP` / `LubeTripSP` | 25 / 15 psig |

Unit 2 has the same signals.

#### What a real system has that the simulator leaves out

A real turbine lube system has more parts. They're useful to know when you read a real unit's P&ID:

- **An oil reservoir** with heaters, so the oil is warm enough to flow before a start.
- **A main pump**, either AC motor-driven or **shaft-driven**, which turns with the gearbox and makes pressure
  whenever the shaft spins.
- **An AC pre/post-lube pump** for starts and stops.
- **A DC emergency pump** run from the station batteries. If AC power fails during a run-down, this pump keeps oil
  on the bearings until the shaft stops. It's one of the most important backups on the unit.
- **An oil cooler**, often a fin-fan like E-301, and **duplex filters** that can be switched while running, with a
  filter ΔP alarm.
- **Bearing temperature RTDs** on each bearing, which often trip at 230–250 °F.
- **Dry gas seals.** These are a separate system that keeps process gas from leaking along the compressor shaft.
  Older units used **oil seals**, which are a related system.

The simulator models a single pump, a header pressure, and its alarm and trip. That's enough to demonstrate the
PRELUBE permissive and both lube first-outs.

### How it all fits the start sequence

| Step | Part involved |
|---|---|
| PRELUBE | Lube oil to all bearings: gas producer, power turbine and compressor |
| PURGE, PRESSURIZE, OPEN DISCHARGE | Compressor case filled with gas and lined up with the header (see "The unit case vent in detail" in Part 2) |
| CRANK | **Starter** spins the **gas producer** to 20 % |
| IGNITE | **Combustor/igniter** lights, confirmed by the flame detector |
| ACCELERATE | Gas producer speeds up; **starter** drops out at 50 % |
| WARM-UP, LOADED | **Power turbine** drives the **compressor** through the **coupling**, and the ASV closes as it loads |

The simulator simplifies this: it models one speed for the whole unit. In a real two-shaft turbine, the starter
spins only the gas producer. The power turbine and compressor start turning only once hot gas begins flowing
through them.

---

## Part 1: Making a compressor surge

### What surge is

A centrifugal compressor needs a minimum flow at each head (pressure rise). Below it, the compressor can't
hold the pressure it has built: gas flows backward through the wheel, the discharge pressure drops, the flow
recovers, and the cycle repeats a few times a second. Each surge cycle slams the thrust bearing and heats the
gas. Real machines can be wrecked in seconds.

On the panel the **U1 MARGIN %** display shows the distance from surge: `(flow / surge-line flow − 1) × 100`.
0 % is on the surge line.

### The anti-surge valve (ASV)

Each compressor has an **ASV** (anti-surge valve): ASV-1 on unit 1 and ASV-2 on unit 2. It's a **recycle
valve**. It takes gas from that compressor's discharge and sends it back to its own suction. The compressor then
sees more flow than the pipeline is actually taking, which keeps it out of surge.

When pipeline demand drops, the flow through the compressor drops with it and the machine moves toward the
surge line. Slowing the compressor down helps, but only down to minimum speed (70 % here). Below that, the only
way to keep enough flow through the machine is to **recycle** some of its own discharge gas: the gas goes
around the loop and comes back through the compressor again. The pipeline still gets only what it asks for,
while the compressor sees enough flow to stay stable.

#### Who moves it

`nautilus/lib/antisurge.fbd` (one instance per unit) opens the valve to the **largest** of four demands:

| Demand | When | What it does |
|---|---|---|
| **UIC (PI controller)** | Unit loaded, `U1_ASC_Auto` = true | Calculates the surge margin from flow, suction pressure and discharge pressure. Opens the ASV as needed to hold the margin at the **control line**, `ASC_ControlMargin` = 10 % |
| **Surge recovery** | Margin falls below `ASC_RecoveryMargin` (0 %) | Steps the valve **fully open for 3 s**, faster than the PI can move it. This works even in MANUAL |
| **Force** | Any step except `LOADED_STEP` | Holds the valve fully open during start, warm-up and stop, so an unloaded unit can't surge |
| **Capacity recycle** | Station load below `CapRecycleBand` (20 %) | The split range in `control.fbd`. At minimum speed, it opens the ASVs further to reduce the station's net throughput |

In MANUAL (`U1_ASC_Auto` = false), the PI is replaced by `U1_ASC_ManualPos`. Recovery and Force still apply.

How the margin is calculated:

```
head        hn  = (Pd/Ps − 1) / 0.8            (absolute pressures)
surge flow  Qsl = 168 × √hn × Ps/615           (MMSCFD)
margin      M   = (Q / Qsl − 1) × 100 %        0 % = on the surge line
```

**What MMSCFD means.** Every gas flow in this project is in **MMSCFD**: million standard cubic feet per
day. **MM** is a million (Roman M = 1,000, so MM is a thousand thousands). Don't confuse it with MSCFD, which
is *thousand* standard cubic feet per day. **Standard** means the volume the gas would take up at the reference
conditions of 60 °F and 14.73 psia, not the volume it actually takes up in the pipe. Gas compresses, so a
cubic foot of pipe at 800 psig holds about 55 standard cubic feet. Measuring at standard conditions turns
the flow into an amount of gas, like a mass flow: 100 MMSCFD into the station is 100 MMSCFD out of it,
whatever the pressures are. For scale, 1 MMSCFD is about 28,300 standard m³/day (about 1,180 m³/h), about
1,000 MMBtu/day of energy, and about 21 metric tons/day of pipeline gas. A unit here passes up to
400 MMSCFD.

The PI controller is **reverse-acting**: a margin below 10 % opens the valve more, and a margin above 10 %
closes it. The next section goes through this math step by step.

#### The math in `antisurge.fbd`, step by step

The block runs four networks every control scan (`ControlDtS` = 0.1 s). Each step is below, with the reason
for every constant in it.

**Step 1: absolute pressures.** The transmitters read gauge pressure (psig). Gas laws and pressure ratios
only work in absolute pressure, so the block adds `ATM` = 14.7 psi first:

```
psAbs = Ps + 14.7          pdAbs = Pd + 14.7          ratio = pdAbs / MAX(psAbs, 1)
```

The `MAX(psAbs, ONE)` guards against a divide by zero. It only matters for a dead transmitter or a
pipe at full vacuum, which can't happen here.

**Step 2: normalized head.** The head is the energy the compressor puts into each pound of gas. It
rises with the pressure ratio. The block uses the ratio as a stand-in for head and scales it so that
1.0 means "the most head this machine can make at 100 % speed":

```
hn = (ratio − 1) / RMAX_1          RMAX_1 = 0.8
```

`RMAX_1` is the map's **shut-off pressure ratio less one**. With the outlet blocked (no flow) at 100 % speed,
this compressor reaches Pd/Ps = 1.8. So a ratio of 1.0 (no rise) gives hn = 0, and a ratio of 1.8 gives
hn = 1. Real anti-surge controllers use polytropic head, `(ratio^((k−1)/k) − 1)`. Over this machine's range
the plain ratio is close enough, and it's what the simulator's map uses too.

`MAX(head, MIN_HEAD)` with `MIN_HEAD` = 0.001 keeps the square root in step 3 from seeing a negative
number. When the unit is stopped or just starting, Pd can be at or below Ps, and the ratio minus one goes
negative.

**Step 3: surge-line flow.** On a compressor map, the surge line is close to a parabola: the head at
surge goes up with the square of the flow. So the flow at surge goes up with the **square root** of head:

```
slFlow    = KSL × √hn          KSL = 168 MMSCFD
surgeFlow = slFlow × psAbs / PREF          PREF = 615 psia
```

`KSL` is not a tuning guess. It comes from the simulator's compressor map in `behavior.js`:

```
flow  Q = N × QCH × √(1 − hn/N²) × Ps/PREF        QCH = 400 MMSCFD (100 % speed, no head)
surge when hn > SURGE_HN × N²                      SURGE_HN = 0.85
```

N is the speed (1.0 = 100 %). Substitute the surge condition N² = hn / 0.85 into the flow equation, and the
speed drops out:

```
Qsl = 400 × √(hn/0.85) × √(1 − 0.85) × Ps/PREF
    = 400 × √(0.15/0.85) × √hn × Ps/PREF
    = 168.0 × √hn × Ps/PREF
```

That's why the block needs no speed input: the surge line, written as flow against head, is the same at
every speed. On a real machine `KSL` comes from the vendor's map, plotted from a surge test.

`PREF` = 615 psia (about 600 psig) is the suction pressure the map was drawn at. The flow element measures
standard flow (MMSCFD, defined above). At a fixed temperature, a cubic foot of gas holds more standard cubic feet the
higher its pressure. The wheel surges at a fixed **actual** volume flow, so the surge line in standard flow
moves up and down with `psAbs / PREF`. At 600 psig suction this term is 1.0. At 400 psig it's 0.67, and
the surge line drops by a third.

**Step 4: margin.**

```
Margin = LIMIT(−50, (Flow / MAX(surgeFlow, 1) − 1) × 100, 200)
```

The margin is how far the measured flow is above the surge-line flow, in percent of it. 0 % is on the
surge line, 10 % means 10 % more flow than surge needs, and a negative margin means the machine is in
surge. `MIN_FLOW` = 1.0 guards the divide when the surge flow is near zero (a stopped unit). The clamp
`MARGIN_LO` / `MARGIN_HI` = −50 / +200 % keeps the panel display readable. A stopped unit with no head
otherwise calculates margins in the thousands.

**A worked example.** Unit 1 at Ps = 600 psig, Pd = 850 psig, Flow = 150 MMSCFD:

| Quantity | Calculation | Result |
|---|---|---|
| psAbs, pdAbs | 600 + 14.7, 850 + 14.7 | 614.7, 864.7 psia |
| ratio | 864.7 / 614.7 | 1.407 |
| hn | (1.407 − 1) / 0.8 | 0.508 |
| slFlow | 168 × √0.508 = 168 × 0.713 | 119.8 MMSCFD |
| surgeFlow | 119.8 × 614.7 / 615 | 119.7 MMSCFD |
| Margin | (150 / 119.7 − 1) × 100 | **+25.3 %** |

The control line (10 %) is at 1.10 × 119.7 = 131.7 MMSCFD. If the flow through the compressor falls below
that, the UIC starts opening the ASV.

The same map shows why low speed is where surge happens. At minimum speed (N = 0.7) the compressor reaches
the surge line at hn = 0.85 × 0.7² = 0.42, a ratio of 1.33, or about 805 psig discharge from 600 psig
suction. The surge flow at that point is only 168 × √0.42 ≈ 108 MMSCFD. But the station is at minimum
speed because the pipeline wants little gas, so the flow keeps falling toward that line.

**Step 5: surge recovery.**

```
belowRecovery = NOT Force AND Margin < RecoveryMargin      (RecoveryMargin = 0 %)
recover       = TOF(belowRecovery, 3 s)
SurgeAlarm    = NOT Force AND Margin < 0
```

`TOF` is an off-delay timer. Its output turns on the moment its input does, and turns off 3 s **after** the
input goes false. So the valve is held fully open for the whole time the margin is below the recovery line,
**plus** 3 s after it comes back above. That 3 s lets the flow settle before the PI takes over again, so
the machine doesn't drop straight back into surge. Both signals ignore `Force`: when the sequence is already
holding the valve open, a low margin during start-up isn't a surge event.

**Step 6: the PI controller (UIC).**

```
PV  = LIMIT(−20, Margin, 40)           SP = ControlMargin = 10 %
PID   KP = ASC_Kp = 2.0 (% valve per % margin)   KI = ASC_Ki = 0.4 repeats/s
      DIRECT = FALSE (reverse acting)    CV_MIN = −5 %    CV_MAX = 100 %
```

- **Reverse acting** means the output goes up when the PV goes down. If the margin falls below 10 %, the
  valve opens.
- **Gain.** With `KP` = 2, a margin 1 % low opens the valve 2 % at once. The integral then keeps adding
  0.4 × that every second until the margin is back at 10 %.
- **The PV band, `PV_LO` / `PV_HI` = −20 / +40 %.** The PID builtin integrates only when a step keeps
  its output inside `CV_MIN`..`CV_MAX`. Running at full load, the margin can sit at 100–200 %. The error is
  then so large that the proportional term alone pins the output at its minimum, and the integral freezes
  wherever it was. Clipping the PV to 40 % caps the proportional term at 2 × (40 − 10) = 60 %, so the
  integral can still wind down and the valve fully shuts. Below −20 % the valve is already being stepped
  open by recovery, so no larger error is needed.
- **`UNDER_SHUT` = −5 %.** The PI can go a little below 0 %. A controller that settles exactly at 0 %
  can't tell "shut" from "about to open", and noise would crack the valve. With 5 % of room below shut, the
  integral rests clearly closed. The final `MAX(uic.CV, CLOSED)` makes sure the valve never gets less than
  0 %.
- **Bumpless transfer.** When the PI isn't in AUTO (`Enable` false, or `forced` true), it tracks `CV_MAN`.
  That's `ManualPos` in MANUAL, or 100 % while forced. When it returns to AUTO, its output starts from where
  the valve already is. After a recovery step or a start-up, the valve **ramps** shut under the PI instead
  of slamming shut.

**Step 7: the output.**

```
Out = MAX(MAX(uic.CV, 0), CapacityPos)
```

The valve goes to the larger of the anti-surge demand and the station's capacity recycle from the split
range in `control.fbd` (see Part 4). Taking the larger one means neither function can close the valve
against the other. `control.fbd` then sends the valve `100 − Out` as a close demand, so a dead signal fails
the valve open (next section).

**Constants at a glance:**

| Constant | Value | Meaning |
|---|---|---|
| `ATM` | 14.7 psi | gauge to absolute |
| `RMAX_1` | 0.8 | shut-off pressure ratio (1.8) less one: scales head so 1.0 = full head at 100 % speed |
| `KSL` | 168 MMSCFD | surge-line coefficient, = 400 × √(0.15/0.85) from the simulator's map |
| `PREF` | 615 psia | suction pressure the map is drawn at; corrects standard flow for gas density |
| `MIN_HEAD` | 0.001 | keeps √hn real when Pd ≤ Ps |
| `MIN_FLOW` | 1.0 MMSCFD | divide guard on the surge flow |
| `MARGIN_LO` / `MARGIN_HI` | −50 / +200 % | display clamp on the margin |
| `SURGE_LINE` | 0 % | `SurgeAlarm` threshold |
| `PV_LO` / `PV_HI` | −20 / +40 % | band of margin the PI sees, so the integral never freezes |
| `UNDER_SHUT` | −5 % | PI output floor, a little below shut |
| `FULL_OPEN` / `CLOSED` | 100 / 0 % | valve limits |
| T#3S (in the `TOF`) | 3 s | recovery hold after the margin comes back |

The tunable values are tags in `nautilus/tags/station.yaml`, not constants: `ASC_Kp`, `ASC_Ki`,
`ASC_ControlMargin` and `ASC_RecoveryMargin`. Both units share them.

#### It fails open

The output to the valve is a **close** demand, `U1_ASV_CloseDemand = 100 − % open`. A dead signal reads 0, and
0 means fully open. If the PLC loses power or communication, the ASV opens and the compressor is protected from
surge. This is the same fail-safe idea as BDV-104 and the case vents (see "What a shutdown does: blowdown" in
Part 2).

#### Where to see it

- **Panel:** **U1 ASV %** shows the position (`U1_D_ASV`). The **RECYCLE** lamp lights when the valve is open.
  **U1 MARGIN %** shows the margin.
- **Yard:** the orange stem on ASV-1 slides open, and the readout says `SURGE` when the margin goes below 0.
- **Feedback:** `U1_ZT_ASV` is the actual valve position measured by the transmitter, so you can compare it
  with the command.

#### The tradeoff

Recycled gas has been compressed for nothing. It burns fuel and heats the gas without moving any more product
down the pipeline. Operators therefore want the margin held close to the 10 % control line rather than far
above it, and they want the units slowed down before they start recycling. That's why the split range in
`control.fbd` gives up speed first and only opens the ASVs below 20 % station load.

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

### You don't set a first-out: you cause one

**1ST OUT** (and the amber name readout under it) is an output of the PLC logic, not a setting. There's no
tag or Inspector field where you type a code in. The logic writes the code of whatever shut the unit down
**first**. To see a particular code, create that kind of shutdown and the logic records it.

Here is how `nautilus/lib/unit_protection.ld` does it. Every cause has a rung like this one:

```
RUNG fo_vib (* high vibration *)
  TripVib EQ(FirstOut, FO_NONE) { FirstOut := FO_VIB }
```

In words: *if the vibration trip is active **and** FirstOut is still empty (0), write 2.* The first cause to
arrive passes that test and writes its code. From then on FirstOut isn't empty, so the `EQ(FirstOut, FO_NONE)`
contact in every first-out rung stays open, and later causes can't overwrite the code.

Only **RESET** empties FirstOut again (rung `fo_clear`), and only once **every** cause has cleared. If RESET
seems to do nothing, a cause is still active. Often it's a fault you left on or a setpoint you didn't put back.

### Where you create the causes

| To change | Where | How |
|---|---|---|
| A simulated fault (`u1Fault`, `u2Fault`, `slug`, `fanFail`, `ambientF`, `liquidRate`) | OIP, station part | Click anything in the yard to select **Compressor Station 410**. In the Inspector, open the **Faults** (or **Process**) group and change the setting. For example, `u1Fault` is the **Unit 1 fault** setting. |
| A trip setpoint (`OverspeedSP`, `DischargeHiSP`) | Nautilus tag | On the dashboard at http://127.0.0.1:8081, or with `curl` (see the top of this guide). Lowering a setpoint below the normal running value makes ordinary operation trip it. |
| An ESD | Panel or yard | Press **ESD 1** (panel) or **ESD 2** (yard gate post), or turn the **GAS** or **FIRE** selector. |

### The test cycle (same for every code)

1. **Start running.** **STN START**, AUTO selected, and U1 STEP shows `LOADED_STEP`. (The exception is code 10,
   which needs the unit at `STOPPED`.)
2. **Create the cause** from the table below.
3. **Watch.** The unit trips, and 1ST OUT shows the number while the readout shows the name.
4. **Remove the cause.** Set the fault back to `none`, `no` or the normal ambient, put the setpoint back,
   release the ESD button, or return the selector to NORMAL.
5. **Press RESET.** The trip and 1ST OUT both clear, and the readout returns to `FO_NONE`. In AUTO the station
   restarts a unit by itself.

### Worked example: getting `FO_VIB` (2)

1. Station running, U1 at `LOADED_STEP`.
2. Click the yard to select **Compressor Station 410**. In Inspector → **Faults**, set **Unit 1 fault** =
   `vibration`.
3. U1 VIB climbs from about 1 mil. **U1 ALARM** comes on at 2.5 mils. At 4.0 mils, held for 1 s (about 30 s
   after you set the fault), U1 shuts down. **1ST OUT = 2**, readout `FO_VIB`.
4. Set **Unit 1 fault** back to `none`.
5. Press **RESET**. 1ST OUT returns to 0 / `FO_NONE`.

### Every code and how to cause it

| Code | Name | Cause it with | What you'll see | Undo before RESET |
|---|---|---|---|---|
| 1 | `FO_ESD` | **ESD 1** or **ESD 2** button, or the **GAS** selector for 2 s, or **FIRE** | Station ESD: STATION shows `ESD`, the yard blows down through the stack, **both** units show `FO_ESD` | Release the button, or return the selector to NORMAL |
| 2 | `FO_VIB` | Station part: **Unit 1 fault** = `vibration` | ALARM at 2.5 mils. Shutdown at 4.0 mils held for 1 s, about 30 s after the fault is set | **Unit 1 fault** = `none` |
| 3 | `FO_LUBE` | **Unit 1 fault** = `lube`, **while the unit is running** | Lube oil pressure drops to 11 psig: ALARM below 25 psig, shutdown below 15 psig held for 3 s | **Unit 1 fault** = `none` |
| 4 | `FO_T5` | **Unit 1 fault** = `exhaust`, while running | T5 (exhaust temperature) climbs: ALARM at 1,080 °F, shutdown at 1,150 °F held for 2 s | **Unit 1 fault** = `none` |
| 5 | `FO_OVERSPEED` | Tag `OverspeedSP` = `65` while U1 is loaded (it runs at 70 % or more) | Immediate shutdown, no delay | `OverspeedSP` = `105` |
| 6 | `FO_FLAME` | **Unit 1 fault** = `flameout` while running, **or** `failToLight` before a start | Flameout: the flame lamp goes dark and the unit shuts down after 1 s. Fail to light: the unit cranks, sits in IGNITE for 6 s, then shuts down | **Unit 1 fault** = `none` |
| 7 | `FO_SCRUBBER` | Station part: **Liquid slug into the scrubber** (`slug`) = `yes`. To force it, also raise **Condensate** (`liquidRate`) | The scrubber level climbs and LV-110 dumps at 60 %. If the dump can't keep up, LSHH-110 trips after 1 s and **both** units show `FO_SCRUBBER` | `slug` = `no`, `liquidRate` = `0.5`, and wait for the level to fall |
| 8 | `FO_PSH` | Tag `DischargeHiSP` = `840`, below the 850 psig setpoint PIC-102 holds. Or run recipe C in Part 1 | Discharge at or above the setting for 2 s: **both** units shut down, without a station ESD | `DischargeHiSP` = `950` |
| 9 | `FO_TSH` | Station part: **Aftercooler fans failed** (`fanFail`) = `yes` **and** **Ambient temperature (F)** (`ambientF`) = `105` | TT-105 discharge temperature rises: alarm at 125 °F, **both** units shut down at 135 °F held for 5 s. It can take a few minutes | `fanFail` = `no`, `ambientF` = `92`, and wait for TT-105 to cool |
| 10 | `FO_START` | **Unit 1 fault** = `lube` **before** starting U1 (unit at `STOPPED`), then start it | PRELUBE waits for 20 psig of lube oil, which never comes (11 psig). After 20 s the step times out and the unit shuts down with `FO_START` (21 s on the bench) | **Unit 1 fault** = `none` |

For unit 2, use the **Unit 2 fault** setting (`u2Fault`) the same way.

### What a shutdown does: blowdown

Every first-out ends in a **blowdown**: the high-pressure gas trapped in the station piping, or in one
compressor, is released to a safe place, usually a tall vent stack, until it reaches atmospheric pressure.
That way a fire, a leak or a damaged machine isn't fed by hundreds of psi of gas, and the piping can be opened
safely for maintenance.

When the station isolates itself, the valves trap a large volume of gas at 800–950 psig in the yard piping,
the scrubber, the coolers and the compressor cases. Blowing it down through a stack:

- **removes the fuel** from the area of a fire or leak
- **lowers the pressure** on any damaged pipe or vessel, so it can't rupture
- releases the gas **high in the air, away from people and ignition sources**, so it disperses

Federal pipeline safety regulations (49 CFR 192.167) require a station ESD system that can isolate the station
and blow down its gas.

#### Two kinds in this project

**Station blowdown: BDV-104** (the **BLOWDOWN** stack in the yard). This happens on a station ESD, code 1
`FO_ESD`. The causes are ESD 1, ESD 2, gas detected, fire, or PSHH-102. Per `nautilus/protection.ld`:

- SV-101 (suction) and DV-102 (discharge) close and isolate the station from the pipeline.
- BV-103 (bypass) opens, so pipeline gas flows around the station.
- **BDV-104 opens and vents both yard headers, suction and discharge, out the blowdown stack.** In the
  simulator, BDV-104 has two bodies (BDV-104 and BDV-104B) driven by one command, and you can see the plume at
  the stack.
- Every unit shuts down.

**Unit blowdown: each unit's case vent.** On any unit shutdown (every first-out code), `unit_protection.ld`
closes that unit's suction and discharge valves (USV and UDV) and opens its case vent. That blows down only
that compressor, while the rest of the station can keep running. When the unit starts again, the sequencer
closes the vent and repressurizes the case before opening the discharge valve.

#### The unit case vent in detail

The case vent (**UBV-1 CASE VENT** and **UBV-2 CASE VENT** in the yard) is a small valve on each compressor's
casing. It connects the inside of that one compressor to atmosphere through its own vent stack. BDV-104 blows
down the whole yard. The case vent handles a **single unit**, and the unit sequencer uses it at several points in
every start and stop:

1. **It blows down a stopped or tripped unit.** With the USV and UDV closed, 800+ psig of gas is trapped in the
   case. Venting it means a shut-down unit isn't left pressurized with nobody watching. Mechanics can safely
   open the case, seals or piping, and a leak or fire at the unit loses its fuel. The rest of the station keeps
   running.
2. **It purges air out before a start.** A vented case may contain air, and gas mixed with air can be explosive.
   In **PURGE** the sequencer opens the USV while the vent is still open. Gas flows in through the suction and out
   through the vent, sweeping the air out for 10 s. (A real unit purges much longer. The times here are
   shortened for the simulation.)
3. **It lets the case pressurize evenly.** In **PRESSURIZE** the vent closes and the case fills from the suction
   header. The sequencer waits until the case pressure matches the header pressure, within the `EQUALIZED`
   tolerance, before it opens the discharge valve. Opening a valve against a large pressure difference would
   slam gas into the case and stress the seals and the valve.

`nautilus/lib/unit_sequencer.st` asks for the vent closed only in the middle of the sequence:

```
VentCloseReq := (Step >= PRESSURIZE) AND (Step <= RUNDOWN);
```

| Step | Vent | Why |
|---|---|---|
| STOPPED, PRELUBE | Open | Case depressurized and safe |
| PURGE | Open | Gas flows in through the USV and out through the vent, sweeping out the air |
| PRESSURIZE through RUNDOWN | **Closed** | Case at header pressure, unit running |
| POSTLUBE, back to STOPPED | Open | Normal-stop blowdown |
| SHUTDOWN (any trip) | **Open** | The protection refuses the close request on any trip or station ESD |

The protection in `unit_protection.ld` has the final say:

```
RUNG cmd_vent
  VentCloseReq /Trip /StationESD ( VentCloseCmd )
```

Even if the sequencer is asking for the vent closed, a trip opens it in the same scan. The `U1_ZSC_Vent` and
`U2_ZSC_Vent` limit switches confirm the vent is closed, and the sequencer won't leave PRESSURIZE without that
confirmation.

To watch it in the simulator:

- Trip a unit, for example with **Unit 1 fault** = `vibration`. When it shuts down, a plume rises from that
  unit's vent stack until the case reaches atmospheric pressure.
- Start a unit from STOPPED. The vent plume appears during PURGE and stops when the vent closes at PRESSURIZE.

#### The vents fail open on purpose

`BDV104_CloseCmd`, `U1_Vent_CloseCmd` and `U2_Vent_CloseCmd` are **hold-closed** signals. The PLC must actively
energize them to keep the valves shut. If the PLC stops, loses power or loses communication with OIP, the
command drops to FALSE and the valves **fail open**. A dead controller therefore blows the station down
instead of leaving it pressurized with nobody watching. This is called de-energize-to-trip (fail-safe) design.

#### The tradeoff

A blowdown releases methane, a strong greenhouse gas, and the gas is lost product. That's why it's reserved
for emergencies and maintenance, and why regulators now scrutinize blowdown emissions (EPA OOOOb/c). The
PSV-105 relief valve is different: it only vents enough gas to cap overpressure on the discharge header. It
doesn't empty the piping.

### Code 1 in detail: the BV-103 station bypass

**BV-103** is the **station bypass valve**. It connects the upstream mainline directly to the downstream
mainline, around the whole station, so gas can keep flowing down the pipeline when the station isn't
compressing:

```
upstream mainline ─┬─ BV-103 BYPASS (with a check valve) ──────────────────────┬─ downstream mainline
                   └─ SV-101 ─ V-110 ─ compressors ─ E-301 ─ DV-102 ───────────┘
```

#### Why a station needs a bypass

A compressor station sits in the middle of a pipeline that may run hundreds of miles. Customers downstream
depend on gas flowing whether or not this station is running. When the station is down for maintenance, after
a trip or ESD, or simply because demand is low enough that the pipeline pressure alone can move the gas, the
bypass lets gas **flow straight through without compression**. The station adds pressure when it's needed and
steps out of the way when it isn't.

#### When it's open

`nautilus/sequence.st` asks for the bypass closed in **only one station state**, and `protection.ld` refuses
even that on an ESD:

```
BV103_CloseReq := StationState = ONLINE;

RUNG bv_cmd
  BV103_CloseReq /StationESD ( BV103_CloseCmd )
```

| Station state | BV-103 | Gas path |
|---|---|---|
| 0 DOWN | **Open** | Everything through the bypass. SV-101 and DV-102 are closed |
| 1 PRESSURIZING | Open | The bypass still carries the line while SV-101 fills the yard |
| 2 READY | Open | The yard is pressurized and DV-102 opens once equalized, but no unit is loaded yet |
| 3 ONLINE | **Closed** | A unit is loaded, and all gas goes through the compressors |
| 4 STOPPING | Open | The units unload and the bypass takes the flow back |
| 9 ESD | **Open** | The station is isolated and blown down. The pipeline keeps flowing around it |

It stays open until a unit is actually loaded, so the pipeline never loses its flow path during a start.

#### Why close it when compressing

Once the compressors are running, the discharge side is at a higher pressure than the suction side. With the
bypass open, compressed gas would flow **backward** through it from discharge to suction and go round the
compressors again. That's the same waste as recycling through the ASV, without any surge protection to show for
it. Closing BV-103 makes all the gas take the path through the compressors and on to the pipeline.

The simulator's bypass also includes a **check valve** that lets gas flow only from upstream to downstream,
which blocks that backflow too. A real station still closes the block valve, because check valves leak and
wear, and an open bypass across a large pressure difference is a hazard. The check valve is the backup, and the
closed valve is the real seal.

#### It fails open

`BV103_CloseCmd` is a **close** command. If the signal is lost, the valve opens. This is the opposite of SV-101
and DV-102, which fail **closed**. On an ESD or a PLC failure:

- SV-101 and DV-102 close, which isolates the station.
- BV-103 opens, so the pipeline keeps flowing around the isolated station.
- BDV-104 opens, which blows the yard down.

The station takes itself out of the pipeline **without stopping the pipeline**. Downstream customers lose the
compression boost but not their gas supply.

#### Where to see it

- **Panel:** the **bypass open** lamp (`L_BypassOpen`), driven by the **ZSO-103** open limit switch. **ZSC-103**
  confirms it's closed.
- **Yard:** the BV-103 BYPASS valve and the bypass line. When the station goes ONLINE, you can watch the flow
  move off the bypass and through the compressors. On an ESD it swings back.

### Code 1 in detail: the SV-101 and DV-102 isolation valves

**SV-101** (station suction valve) and **DV-102** (station discharge valve) are the station's two **isolation
valves**, the doors between the yard and the pipeline. SV-101 lets gas in from the upstream mainline. DV-102
lets compressed gas out to the downstream mainline. Close both and the station is cut off from the pipeline.
With BV-103 open, the pipeline keeps flowing around it.

```
upstream ─┬─ BV-103 bypass ─────────────────────────────────────────────────────────┬─ downstream
mainline  └─ SV-101 ─ V-110 ─ suction header ─ C-1/C-2 ─ discharge header ─ E-301 ─ DV-102 ─┘  mainline
             PT-100 upstream   PT-101 suction                PT-102 discharge          PT-103 mainline
```

#### When they open

`nautilus/sequence.st` requests them by station state:

```
SV101_Req := (StationState >= PRESSURIZING) AND (StationState <= STOPPING);
DV102_Req := (StationState >= READY)        AND (StationState <= STOPPING);
```

| Station state | SV-101 | DV-102 | What's happening |
|---|---|---|---|
| 0 DOWN | Closed | Closed | Station isolated. The pipeline flows through BV-103 |
| 1 PRESSURIZING | **Opens** | Closed | Upstream gas fills the yard through SV-101 |
| 2 READY | Open | **Opens once equalized** | Yard pressurized, and units may start |
| 3 ONLINE | Open | Open | Compressing, with BV-103 closed |
| 4 STOPPING | Open | Open | Units unload and stop, then both valves close |
| 9 ESD | **Closed** | **Closed** | Isolated, and the yard blows down through BDV-104 |

#### SV-101: filling the yard

**STN START** moves the station to PRESSURIZING. SV-101 opens and gas flows in from the upstream line. The
station moves to READY only when **both** of these are true:

- **ZSO-101** confirms SV-101 is actually open
- suction pressure PT-101 is within **25 psi** (`PressurizedDP`) of upstream pressure PT-100

If that doesn't happen within **60 s**, the station falls back to DOWN and raises **StationStartFail**, which
sets the general alarm. A stuck valve or a big leak in the yard would show up this way.

Real stations usually fill through a small **pressurizing valve** piped around the large SV. Slamming a big
valve open against hundreds of psi of pressure difference can shock the scrubber and piping. The simulator lets
SV-101 do the filling.

#### DV-102: the equalizing interlock

DV-102 has a protection that SV-101 doesn't need. From `protection.ld`:

```
RUNG dv_equalized
  LT(SUB(PT103_Mainline, PT102_Discharge), DVEqualizeSP) ( DV102_Equalized )
RUNG dv_cmd
  DV102_Req /StationESD [ DV102_Equalized | DV102_OpenCmd ] ( DV102_OpenCmd )
```

- DV-102 may open only when the discharge header (PT-102) is no more than **50 psi below** the downstream
  mainline (PT-103), set by `DVEqualizeSP`. Without that check, mainline gas at 800+ psig would rush
  **backward** into a low-pressure header and slam the check valves and the cooler.
- If the header is **above** the mainline, for example after a stop when it was left full, that's fine: gas
  just flows out downstream. The test is one-sided for that reason.
- Once DV-102 opens, it **seals in**: `DV102_OpenCmd` is in parallel with the equalized contact. The valve then
  stays open even when PT-102 moves around during compression. Only the end of the request or an ESD closes it.

Units also depend on it. The unit sequencer's **OPEN DISCHARGE** step waits for **ZSO-102** (DV-102 open) before
cranking, because a compressor with no outlet would build pressure against a closed valve.

#### Normal stop compared with ESD

Both end with SV-101 and DV-102 closed, but the difference is important:

| | Normal stop (STOPPING to DOWN) | ESD |
|---|---|---|
| SV-101 and DV-102 | Close after the units stop | Close **at once** |
| BDV-104 | Stays closed | **Opens** |
| Yard | **Stays pressurized**, ready for a quick restart | **Blown down** to atmospheric |
| Restart | STN START, and the yard is already full | RESET, then STN START, and the yard must refill |

#### They fail closed

`SV101_OpenCmd` and `DV102_OpenCmd` are **open** commands. If the signal is lost, the valves close. Together with
BV-103 failing open and BDV-104 failing open, a dead PLC leaves the station isolated, bypassed and blown down.
That is the ESD state reached by de-energizing, which the protection is designed for.

| Valve | Command | Fails |
|---|---|---|
| SV-101 | Open | **Closed** (isolates the inlet) |
| DV-102 | Open | **Closed** (isolates the outlet) |
| BV-103 | Close | **Open** (keeps the pipeline flowing) |
| BDV-104 | Close | **Open** (blows the yard down) |

#### Where to see them

- **Limit switches:** ZSO-101 and ZSC-101, ZSO-102 and ZSC-102 (open and closed) on the PLC inputs.
- **Pressures:** PT-100 upstream, PT-101 suction, PT-102 discharge and PT-103 mainline show the fill and the
  equalizing.
- **Yard:** SV-101 and DV-102 stroke open when the station starts and close on a stop or ESD.

### Code 1 in detail: gas and fire detection

The station has two **fire and gas (F&G) detectors** in the compressor building. Both are wired straight into the
station **ESD**:

| Tag | Device | What it senses | Signal |
|---|---|---|---|
| **GD-201** | Combustible gas detector | Methane in the air at **40 % LEL** | `GD201_Gas` (`%IX4.7`) |
| **FD-202** | UV/IR flame detector | The light given off by a flame | `FD202_Fire` (`%IX5.0`) |

In this project the two **GAS** and **FIRE selector switches** on the panel stand in for the detectors. Turning a
selector to GAS or FIRE is the same as the detector seeing gas or a flame.

#### Why a compressor station needs them

A compressor building is full of high-pressure natural gas in flanges, seals, valve packing and instrument
tubing, as well as hot turbines, electrical equipment and exhaust. A leak in an enclosed building can build up to
an explosive mixture, and the hot surfaces are ready to light it. Federal pipeline regulations (**49 CFR
192.736**) require gas detection and alarms in compressor buildings, and **49 CFR 192.167** requires the ESD
system they trigger.

#### GD-201: combustible gas

**What 40 % LEL means.** Methane only burns in air between about **5 % and 15 %** by volume. The bottom of that
range, 5 %, is the **LEL** (lower explosive limit). Gas detectors read in **% of LEL**, so:

```
100 % LEL = 5 % methane in air   (burnable)
 40 % LEL = 2 % methane in air   (GD-201 trips here, well before it can burn)
```

Tripping at 40 % LEL leaves a wide margin: the station shuts down while the air is still far too lean to burn.

**The 2 s confirmation**, from `protection.ld`:

```
RUNG gas_confirm (* GD-201 must hold 2 s, so one spurious reading doesn't blow the station down *)
  GD201_Gas gasTmr:TON(PT := T#2S) ( GasConfirmed )
```

Gas detectors can give brief false readings from electrical noise, a draft carrying a puff of exhaust, or a
calibration bump. A station ESD is a big event: it blows the whole yard down, wastes gas and interrupts
compression. The gas must therefore be seen for **2 s** before it counts. The **gas lamp** (`L_GasDetected`) and
the general alarm come on **immediately**, before the 2 s is up, so the operator sees it at once.

#### FD-202: fire

FD-202 is a **UV/IR flame detector**. It watches for the ultraviolet and infrared radiation a flame gives off. It
sees a flame in milliseconds, across a whole room, without waiting for heat or smoke to reach it. Looking for
**both** UV and IR rejects most false sources: sunlight, welding arcs and hot surfaces each give only one of the
two.

**Fire has no delay** in the PLC:

```
RUNG esd_demand
  [ /ESD1_PB_NC | /ESD2_PB_NC | GasConfirmed | FD202_Fire | GE(PT102_Discharge, DischargeHHSP) ] ( ESDDemand )
```

`FD202_Fire` goes straight into the ESD with no timer. Gas is a **warning** that something might ignite. Fire means
it **already has**, and every second the fuel keeps flowing makes it worse. (Real flame detectors have a short
built-in confirmation delay inside the detector, so the PLC doesn't add another one.)

#### What a gas or fire ESD does

Either one latches the full **station ESD**, the same as pressing ESD 1:

1. **SV-101 and DV-102 close**, cutting off the supply of gas.
2. **BDV-104 opens** and blows the yard down through the stack, so the leak or fire runs out of fuel.
3. **BV-103 opens**, so the pipeline keeps flowing around the station.
4. **Every unit trips**: fuel off, USV and UDV closed, case vents open. Both units show **`FO_ESD` (1)**.

The station's own first-out, `ESD_FirstOut` (see "Station-level first-out" below), records which cause it was:
**3** for gas, **4** for fire.

#### The first-out race in the acceptance test

`nautilus/compressor_station_test.yaml` checks this exact behavior:

```yaml
- name: gas must hold 2 s, and the first-out keeps the first cause when fire follows
  given: { GD201_Gas: true }
  steps:
    - advance: 1.9s
      expect: { StationESD: false, L_GasDetected: true }   # lamp on, no ESD yet
    - advance: 0.2s
      expect: { StationESD: true, ESD_FirstOut: 3 }        # 2 s passed: gas ESD
    - given: { FD202_Fire: true }
      scans: 2
      expect: { ESD_FirstOut: 3, L_FireDetected: true }    # fire follows, but gas stays first
```

That's a realistic sequence: a leak is detected, the station ESDs, and **then** the gas cloud ignites. The
first-out correctly records the leak as the cause, not the fire that followed. The fire lamp still comes on, so
the operator knows about both.

#### Resetting

**RESET** clears the ESD only once **every** cause is gone (`esd_reset`). Return both selectors to **NORMAL**, then
press RESET. While gas is still present or a flame is still seen, RESET does nothing. You can't restart into a
hazard.

#### What real F&G systems add

- **Analog detectors.** Real gas detectors send 4–20 mA (0–100 % LEL), not just on/off. Typically **20 % LEL**
  gives an alarm and starts the building's exhaust fans, and **40–60 % LEL** triggers the ESD.
- **Several detectors and voting.** Buildings have many gas and flame detectors. Many ESDs need **2 out of N** to
  agree, so a single failed detector can neither trip the station nor stop it from tripping.
- **Other detector types.** Heat detectors, smoke detectors, and H₂S detectors for sour gas.
- **Separate safety logic.** F&G and ESD logic often run in a separate **safety PLC** (SIL-rated, such as a
  Triconex) rather than in the control PLC.
- **Fire suppression.** Turbine enclosures often have **CO₂ or water-mist systems** that the fire detection
  releases. This simulator doesn't model them.
- **Detector faults.** A dirty or failed detector reports a **fault** signal. That's an alarm too, because a blind
  detector is a hazard.

### Code 7 in detail: the V-110 scrubber

V-110 is the station's **inlet scrubber**. It's a vertical vessel on the suction side, between the station
inlet (SV-101) and the suction header that feeds both compressors. It **removes liquid from the gas before the
gas reaches the compressors.**

Pipeline gas often carries liquid: condensed water and hydrocarbons, pipeline-cleaning residue, and sometimes a
large slug of liquid arriving all at once. Centrifugal compressors are built for gas only. Liquid hitting the
impellers at speed can erode or break them, unbalance the rotor and wreck the bearings. In the scrubber the gas
slows down and changes direction, so droplets drop out and collect in the bottom of the vessel. Dry gas leaves
through the top.

#### Why the gas slows down in the scrubber

**The vessel is much wider than the pipe feeding it.** In steady flow, the gas volume entering each second must
equal the volume leaving:

```
Q = v × A      (flow = velocity × cross-sectional area)
```

The pipeline fixes Q. When the gas moves from the inlet pipe into the vessel, A goes up, so v goes down by the
same factor. Area grows with the square of the diameter, so the effect is large. For example, if a 24-inch
inlet pipe feeds a 72-inch scrubber:

```
area ratio = (72 / 24)² = 9   →   the gas moves about 1/9 as fast inside the vessel
```

Gas moving 30–60 ft/s in the pipe slows to a few ft/s in the vessel.

Each droplet is pulled two ways: **gravity** pulls it down, and **drag** from the upward-flowing gas carries
it up toward the outlet. In the pipe the gas is fast enough that drag wins, so the droplets ride along with
it. In the wide vessel the upward gas speed is lower than the speed at which the droplets fall, so gravity
wins and they settle. Engineers size the vessel diameter with the **Souders-Brown equation**. It gives the
highest gas velocity at which droplets of a given size still settle, based on the difference between the
liquid and gas densities. The vessel must be wide enough to keep the gas below that limit at the station's
maximum flow.

Slowing the gas is only part of it. A real scrubber also has:

- **An inlet diverter.** The incoming gas hits a plate and turns sharply. The heavier liquid can't follow the
  turn and hits the wall instead. This removes most of the liquid, including slugs.
- **A mist eliminator** (a mesh pad or vane pack) near the top. The fine mist that doesn't settle out sticks
  to the mesh, forms bigger drops and drains back down.

The same physics explains why a large slug can overwhelm the scrubber. The liquid arrives faster than LV-110
can drain it, the level climbs into the outlet zone, and LSHH-110 shuts the units down before liquid reaches
the compressors.

#### How the level is controlled

The liquid in the bottom must be removed. `protection.ld` handles it with these levels on LT-110:

| Level (LT-110) | Device | Action |
|---|---|---|
| 60 % | **LV-110** dump valve | Opens and drains the liquid (`DumpOpenSP`) |
| 20 % | LV-110 | Closes again (`DumpCloseSP`). The gap between 60 % and 20 % keeps the valve from cycling rapidly open and shut. |
| 75 % | **LAH-110** high alarm | Warns that the dump isn't keeping up (`ScrubberHighSP`). The scrubber lamp lights on the panel. |
| 90 % | **LSHH-110** high-high switch | Held for 1 s, it shuts down **both** units with `FO_SCRUBBER` (7). Liquid is about to carry over into the compressors. |

LSHH-110 is a separate switch, not a setpoint on the LT-110 reading. That's standard practice: the shutdown
device stays independent of the control instrument, so a failed transmitter can't disable the protection.

In the station part, **Condensate** (`liquidRate`) sets the normal rate at which liquid comes in. The level
rises slowly and LV-110 cycles to drain it. **Liquid slug into the scrubber** (`slug`) = `yes` sends in a
large slug. That's how you push the level past LAH-110 to LSHH-110.

### Code 8 in detail: pressure protection and PSV-105

**PSV-105** is the **pressure safety valve** (relief valve) on the station discharge header. It's the **last line
of defense against overpressure**. It's a purely mechanical, spring-loaded valve: no PLC, power, air or signal
is needed to open it. When the gas pressure under the seat overcomes the spring, the valve lifts and vents gas
to its own stack. When the pressure falls back, it closes again by itself.

#### Why it's needed

Everything downstream of the compressors (the discharge header, E-301, DV-102 and the pipeline itself) has a
**MAOP** (maximum allowable operating pressure) of **1,000 psig** in this project. A centrifugal compressor can
produce more than that, for example if the downstream valve is closed, demand suddenly drops, or a controller
fails. Federal pipeline regulations (49 CFR 192.195 and 192.199–201) require overpressure protection that
doesn't depend on the control system working correctly. The PLC protections are good, but they're software and
instruments, and they can fail. The PSV is the protection that still works when all of them have failed.

#### The pressure protection layers

Each layer is set higher than the one before it, so a lower layer normally deals with the problem before the
next one is needed. Code 8 `FO_PSH` is the third layer:

| Discharge pressure | Layer | What happens |
|---|---|---|
| 850 psig | **PIC-102** control (`DischargeSP`) | Normal: the controller holds the pressure here by adjusting station load |
| 925 psig | **PAH-102** alarm (`DischargeHiAlmSP`) | Warns the operator |
| 950 psig, held for 2 s | **PSH-102** (`DischargeHiSP`) | Shuts down both units, `FO_PSH` (8) |
| 985 psig | **PSHH-102** (`DischargeHHSP`) | Station ESD: isolates the station and blows it down, `ESD_FirstOut` = 5 |
| 1,000 psig | **MAOP** | Design limit of the piping |
| 1,010 psig | **PSV-105** | Lifts mechanically and vents gas until the pressure drops |

PSV-105 is set just above MAOP. That's allowed: 49 CFR 192.201 limits the pressure the relief device allows to
MAOP plus a margin (for most piping, 10 %), not to MAOP itself. Setting it above the PLC trips also means it
only lifts if every layer below it has failed. A PSV that lifts during normal operation wastes gas, and the
seat can be damaged so the valve leaks afterwards.

#### The PSV compared with the other vents

| | PSV-105 | BDV-104 | Case vent |
|---|---|---|---|
| Opened by | Pressure, mechanically | PLC (ESD) or loss of signal | PLC (trip) or loss of signal |
| Purpose | Limits overpressure | Empties the yard | Empties one unit |
| How much gas | Only enough to bring the pressure back under the set point, then closes | Down to atmospheric | Down to atmospheric |

#### What the PLC does with it

The PLC **doesn't control** PSV-105. It only watches it:

- **ZSO-105** is a position switch that's on when the valve is lifting (`ZSO105_PSV`).
- It lights the **PSV lifting** lamp on the panel (`L_PSVLifting`, rung `l_psv` in `protection.ld`) and sets the
  general alarm (`AnyAlarm`).

A PSV lift is always a reportable event. It means every control and trip layer below it failed to hold the
pressure. After a lift, the valve is usually inspected, because it may not reseat tightly.

#### In the simulator

- The station part has a **PSV-105 set pressure (psig)** setting in the Process group (default 1010, range
  900–1100).
- When the discharge header goes above the set point, the valve flows in proportion to how far above it is.
  You see a plume at the PSV stack, and the PSV lamp lights. A real PSV snaps open and reseats some percent
  below its set point. The simulator doesn't model that hysteresis.
- It's hard to make it lift on purpose, because the PLC layers trip first. That's exactly how it should be.

### Code 9 in detail: the E-301 aftercooler

**E-301** is the station's **aftercooler**: an air-cooled heat exchanger, often called a fin-fan cooler. It sits
on the discharge header after both compressors and before DV-102, the station outlet valve:

```
C-1 / C-2 ─ discharge header ─ E-301 AFTERCOOLER ─ TT-105 ─ DV-102 ─► pipeline
```

#### Why the gas needs cooling

Compressing gas heats it. With suction gas at 80 °F, the simulator's compressors discharge at roughly
**140–160 °F**, and higher at a bigger pressure ratio. That gas can't go straight into the pipeline, because:

- **Pipe coating:** buried pipelines are protected from corrosion by an external coating, often fusion-bonded
  epoxy. Above about 120–150 °F the coating softens, loses its bond with the steel and lets corrosion start.
  Most operators cap the discharge temperature at around 120 °F.
- **Capacity:** cooler gas is denser, so the same pipe carries more of it, and the next station downstream has
  less work to do.
- **Pipe stress:** hot pipe expands, which puts strain on the buried line.

#### How it works

The hot gas flows through rows of finned tubes. Fans blow outside air across the fins and carry the heat away.
Because the cooling medium is outside air, **the gas can never get colder than ambient**, and the cooler gets
weaker as the day gets hotter.

#### How the PLC controls it

`nautilus/protection.ld` stages the two fans on **TT-105**, the gas temperature measured after the cooler:

| Fan | On at | Off at |
|---|---|---|
| FAN-1 | 105 °F (`Fan1OnSP`) | 98 °F (`Fan1OffSP`) |
| FAN-2 | 112 °F (`Fan2OnSP`) | 104 °F (`Fan2OffSP`) |

Each fan runs as a latch with a **dead band**: it turns on at the higher temperature and stays on until the gas
cools to the lower one. That keeps the fans from starting and stopping repeatedly, which wears out motors and
belts. The LV-110 scrubber dump uses the same idea.

```
RUNG fan1
  [ GE(TT105_Discharge, Fan1OnSP) | E301_Fan1Cmd ] /LE(TT105_Discharge, Fan1OffSP) ( E301_Fan1Cmd )
```

In the simulator, cooling depends on how many fans are running:

| Fans running | Share of the gap between gas and ambient that's removed |
|---|---|
| None (natural draft) | 15 % |
| FAN-1 | 55 % |
| FAN-1 + FAN-2 | 80 % |

#### Protection on TT-105

| Temperature | Device | Action |
|---|---|---|
| 125 °F | **TAH-105** alarm (`DischTempAlarmSP`) | Warns that the cooler isn't keeping up |
| 135 °F, held for 5 s | **TSH-105** (`DischTempTripSP`) | Shuts down **both** units with `FO_TSH` (9) |

The 5 s delay stops a brief temperature spike from tripping the whole station. Both units shut down because
the gas from both goes through the same cooler. Shutting down only one unit wouldn't fix the problem.

#### Why the recipe sets two faults

With **Aftercooler fans failed** = `yes`, only natural draft is left, about 15 %. Gas at roughly 150 °F then
leaves the cooler only a few degrees cooler, so TT-105 climbs through 125 °F toward 135 °F. Whether it
actually reaches 135 °F depends on the discharge temperature at the time. Raising **Ambient temperature (F)**
to 105 °F leaves the air even less able to remove heat, which makes the trip certain and faster. The gas
temperature lags as the pipe warms, so it can still take a few minutes.

This is also why discharge temperature is a summer problem at real stations. On the hottest afternoons,
operators sometimes have to cut throughput to stay under the coating limit.

#### Where to see it

- **Panel:** the discharge temperature display (`D_DischTemp`) shows TT-105. The alarm lamp lights on TAH-105.
- **Yard:** FAN-1 and FAN-2 spin when they're running.

### Why the same fault can give different codes

- **Lube fault:** running → `FO_LUBE` (3), but before a start → `FO_START` (10). The low-lube trip counts only
  while the shaft turns (above 10 % speed). Before a start, what fails is the PRELUBE step that waits for
  pressure.
- **Station causes (1, 7, 8, 9)** shut down **every** unit and show on both 1ST OUT displays. Unit causes (2–6,
  10) affect only their own unit.
- **Surge** shows up as whichever protection catches its effects first: `FO_PSH` or `FO_VIB` (recipe C in
  Part 1). Real stations often add a dedicated "repeated surge" shutdown. This project doesn't have one, so
  surge with the protections removed ends in the PSH or vibration trip.

### Watching a first-out race

This shows the "first" in first-out:

1. Set **Unit 1 fault** = `vibration`.
2. Within about 20 s, before the vibration trips the unit, press **ESD 1**.
3. 1ST OUT reads `FO_ESD`, not `FO_VIB`. The vibration keeps rising and trips afterwards, but the ESD got there
   first, so its code stays.

The acceptance test `gas must hold 2 s, and the first-out keeps the first cause when fire follows` in
`nautilus/compressor_station_test.yaml` checks the same behavior.

### Station-level first-out

The station ESD keeps its own first-out in the `ESD_FirstOut` tag (`protection.ld`). It uses the same "write
only while empty" rungs. It isn't on the panel, so read it on the Nautilus dashboard:

| Code | Cause |
|---|---|
| 1 | ESD-1 (panel) |
| 2 | ESD-2 (yard gate) |
| 3 | Gas confirmed (GD-201) |
| 4 | Fire (FD-202) |
| 5 | Discharge high-high (PSHH-102, 985 psig) |

It clears on **RESET** once the ESD demand is gone.

---

## Part 3: Lead/lag sequencing

**Lead/lag sequencing** is how the station decides **which compressor runs, and when the second one joins or
drops out**, without the operator starting and stopping units by hand. The **lead** unit runs first and carries
the base load. The **lag** unit is the standby: it starts only when the lead can't keep up, takes over when the
lead is shut down, and stops again when demand falls.

It's all in `nautilus/sequence.st`, in the `lead/lag` section.

### The two panel selectors

| Selector | Tag | Positions |
|---|---|---|
| **Lead/lag** | `SS_AutoSequence` | **AUTO**: the PLC starts and stops units. **MAN**: only the unit START and STOP buttons do |
| **Lead unit** | `SS_LeadUnit2` | Unit 1 leads (default) or unit 2 leads |

In MAN, nothing happens automatically. The panel's U1 and U2 START and STOP buttons are the only way to start or
stop a unit. In AUTO, the buttons still work, and the PLC adds its own start and stop requests:

```
U1_StartReq := U1_PB_Start OR (startLead AND NOT leadIs2) OR (startLag AND leadIs2);
```

### The four rules in AUTO

**1. Start the lead when the station is ready.**

```
startLead := autoMode AND StationReady AND noneRunning AND leadAvail;
```

When the station reaches READY with no unit running, the lead starts. This is why the guide says "In AUTO the
station restarts a unit by itself" after RESET.

**2. If the lead can't start, start the lag instead.**

```
startLag := autoMode AND StationReady AND ((noneRunning AND NOT leadAvail AND lagAvail) OR lagStartTmr.Q);
```

A unit is **available** when it's stopped and not shut down (`Available := (Step = STOPPED) AND NOT Trip`). If
the lead is tripped and waiting for RESET, it isn't available, so the lag starts in its place. This covers a lead
trip **while running** too: once the tripped lead reaches its SHUTDOWN step and nothing else is running, the lag
starts automatically. A **unit** trip (codes 2–6 and 10) therefore costs one unit, not the whole station. A
**station** cause (codes 1, 7, 8 and 9) trips both units, so neither is available.

**3. Start the lag when the lead is at full load and still falling short.**

```
lagStartTmr(IN := autoMode AND StationOnline AND leadLoaded AND lagIdle
                  AND (StationLoad >= LagStartLoadSP)                   (* 95 % *)
                  AND (PT102_Discharge < DischargeSP - LagStartBelowSP), (* 15 psi below SP *)
            PT := T#20S);
```

All of these must hold for **20 s**:

- the lead is loaded
- station load is at **95 %** or more (`LagStartLoadSP`), so the lead is at about top speed
- discharge pressure is still **15 psi or more below** the setpoint (`LagStartBelowSP`), so the lead isn't
  meeting demand

Both conditions are needed. High load alone could just mean the lead is working hard and keeping up. Low pressure
alone could be a brief dip that the controller is about to correct. The 20 s keeps a short swing from starting a
turbine. Starts are expensive: each one wears the hot parts, and the start sequence takes minutes.

**4. Stop the lag when both units are barely loaded.**

```
lagStopTmr(IN := autoMode AND bothLoaded AND (StationLoad <= LagStopLoadSP), PT := T#30S);  (* 25 % *)
```

With both units loaded and station load at **25 % or less** for **30 s**, the lag stops (UNLOAD, COOLDOWN,
RUNDOWN, POSTLUBE) and the lead carries on. At that load, both units are near minimum speed and recycling through
their ASVs. One unit can do the job and burn half the fuel.

### Why the start and stop points are so far apart

The lag starts at 95 % and stops at 25 %. That wide gap is a **dead band**, the same idea as the aftercooler fans
and the scrubber dump, but it's especially important here. Both loaded units run at the **same** speed, so when
the lag joins, the two units share the work and station load drops sharply. If the stop point were close to the
start point, the lag would start, the load would drop, the lag would stop, the load would rise, and the lag would
start again. That cycling wears out turbines quickly.

### How the units share load

`control.fbd` turns one **station load** signal into one **speed** for every loaded unit:

```
U1_SpeedRef := SEL(U1_Loaded, U1_SeqSpeed, LoadSpeed);
U2_SpeedRef := SEL(U2_Loaded, U2_SeqSpeed, LoadSpeed);
```

A unit that's starting or stopping follows its own sequence's idle speed. Once loaded, it follows the station's
`LoadSpeed`. With identical machines, equal speed means roughly equal flow. Real stations with different-sized
units use more advanced **load sharing** that balances each unit's distance from surge.

### Why choose a lead at all

- **Equal running hours.** Turbines are overhauled by fired hours and start counts. Operators **rotate the
  lead**, often weekly or monthly, so both units wear evenly and don't both come due for overhaul at once.
- **Maintenance.** Make the healthy unit the lead while the other is being serviced.
- **Testing the standby.** A standby unit that never runs may not start when it's needed. Rotating the lead
  proves both units work.

### The acceptance tests

`nautilus/compressor_station_test.yaml` checks the basics:

| Test | What it proves |
|---|---|
| `in AUTO a ready station starts the lead unit, unit 1 by default` | STN START in AUTO puts U1 into PRELUBE and leaves U2 stopped |
| `the lead selector makes unit 2 lead` | With `SS_LeadUnit2`, U2 starts and U1 doesn't |
| `a shut-down lead hands the start to the lag` | U1 tripped on overspeed, so the station starts U2 instead |

### Trying it in the simulator

1. AUTO, unit 1 leads, **STN START**. U1 starts and loads.
2. Raise demand in the station part: **Downstream demand** = `Fixed` at a high value, so U1 runs at full load
   and discharge falls below setpoint. After 20 s, **U2 starts**.
3. Drop demand to something low, such as 15 %. Both units slow to minimum and recycle. After 30 s at 25 % load
   or less, **U2 stops**.
4. Trip U1 with **Unit 1 fault** = `vibration`. Once U1 is in SHUTDOWN, **U2 starts on its own**.

---

## Part 4: Discharge pressure control (PIC-102)

**PIC-102** is the station's main controller. It holds the **station discharge pressure** (PT-102) at a setpoint
by deciding how hard the compressors work. Every other control (unit speed, capacity recycle, and lag start and
stop) follows from its output.

The name follows ISA tag conventions: **P**ressure **I**ndicating **C**ontroller, loop **102**, the same loop
number as PT-102 and PSH/PSHH-102.

### Why control discharge pressure

A pipeline moves gas by pressure difference. The **gas control** center, the pipeline's dispatchers, decides what
pressure each station should deliver into the line downstream. That pressure must be:

- **high enough** to push the contracted volume to the next station or to the customers
- **low enough** to stay well under the line's MAOP (1,000 psig here)

The operator or gas control sets the target, and PIC-102 holds it as demand rises and falls through the day. The
station part's **Downstream demand** = `Swing` setting imitates that daily cycle (40 % to 115 % by default).

### The control loop

From `nautilus/control.fbd`:

```
PT-102 ──► PIC-102 (PI) ──┐
                          ├─► LOW SELECT ──► StationLoad (0–100 %) ──► split range ──┬─► unit speed (70–102 %)
PT-101 ──► PIC-101 (PI) ──┘                                                          └─► capacity recycle (ASVs)
```

```
dischPic : PID(AUTO := StationOnline, PV := PT102_Discharge, SP := DischargeSP, KP := PIC_Kp, KI := PIC_Ki,
               CV_MAN := 0.0, CV_MIN := 0.0, CV_MAX := LoadLimitHi, DIRECT := FALSE, DT := ControlDtS)
```

| Part | Value | Meaning |
|---|---|---|
| PV | `PT102_Discharge` | Measured discharge header pressure |
| SP | `DischargeSP` = 850 psig | Target |
| Output | % station load | How hard the station should work |
| Action | **Reverse** (`DIRECT := FALSE`) | Pressure **below** setpoint raises the load. Pressure **above** setpoint lowers it |
| Kp | 0.8 % per psi | 10 psi low gives an immediate 8 % more load |
| Ki | 0.03 repeats/s | About 33 s integral time. The integral keeps raising the load until the error is gone |
| AUTO | Only when `StationOnline` | Otherwise the output tracks 0 % |

**Why the output tracks 0 when not online.** With no unit loaded, the PID isn't controlling anything. If it kept
integrating, it would wind up to 100 % while the station started, and the first unit would load straight to full
speed. Tracking 0 means the first unit loads at **minimum speed**, and PIC-102 takes over smoothly from there (a
bumpless transfer).

### From load to speed and recycle: the split range

**Split range** means one controller output drives two final elements, one after the other, each over its own
part of the output range. Here the controller output is **StationLoad** (0–100 %), the low select of PIC-102 and
PIC-101. The two final elements are the **unit speed** and the **anti-surge valves** (ASVs), used as recycle
valves for capacity:

| StationLoad | Unit speed | ASV (capacity recycle) |
|---|---|---|
| 0 % | 70 % (minimum) | 100 % open |
| 10 % | 70 % | 50 % open |
| 20 % (`CapRecycleBand`) | 70 % | Closed |
| 60 % | 86 % | Closed |
| 100 % | 102 % (maximum) | Closed |

Above 20 %, more load means more **speed**. Below 20 %, the units are already at minimum speed and can't slow down
further, so less load means more **recycle**: gas goes round through the ASVs instead of out to the pipeline.
Speed is the efficient way to cut throughput. Recycle wastes fuel, so it's only used once speed has nothing left
to give. (This is "layer 2" in Part 1.)

Every loaded unit runs at the same `LoadSpeed`, as described in Part 3.

#### The turndown problem

A centrifugal compressor's throughput is set mainly by its **speed**. Slow it down and it moves less gas, using
less fuel. But a gas turbine and its compressor have a **minimum loaded speed** (`MinSpeedSP` = 70 %). Below it
the turbine runs inefficiently and hot, and the compressor can't make enough head to push gas into a discharge
header at 850 psig.

So speed only covers part of the range. At 70 % speed the unit still pushes out a sizable flow. On a light day,
when downstream demand is lower than that, speed has no move left, and the gas still has to go somewhere.
Without another handle:

1. the units keep pushing more gas into the discharge header than the pipeline takes away
2. discharge pressure climbs past the 850 psig setpoint
3. PIC-102 drives StationLoad to 0 %, but 0 % still means 70 % speed
4. pressure keeps climbing through PAH-102 (925 psig) to the PSH-102 trip at 950 psig

Recipe C in Part 1 shows exactly this. With capacity recycle turned off, a 15 % demand trips the unit on `FO_PSH`.

The second handle is **recycle**. Opening the ASV sends some of the compressor's discharge gas back to its own
suction. The compressor still moves its minimum-speed flow, but part of it goes round the loop, so less reaches
the discharge header and the pipeline. The station's **net** throughput can now go all the way down to zero.

#### Why the UIC alone isn't enough

The anti-surge controller (UIC) already opens the same valve, so why does the station need capacity recycle too?
Because the two controllers answer different questions:

| | UIC (anti-surge) | Capacity recycle (split range) |
|---|---|---|
| Protects | The **compressor** from surge | The **pipeline** from overpressure |
| Measures | Surge margin (flow and pressure ratio) | Discharge pressure, through PIC-102 |
| Opens the ASV when | Margin falls toward the 10 % control line | StationLoad falls below 20 % |
| Cares about discharge pressure | No | Yes, that's its whole job |

At minimum speed with low demand, the compressor can still be **comfortably away from surge**: plenty of flow
through it, with a margin well above 10 %. The UIC sees nothing wrong and keeps the valve shut. Meanwhile
discharge pressure is rising, because that flow has nowhere to go. Only the pressure loop knows that, so the
pressure loop needs a way to open the valve. The split range gives it one.

In practice the two often end up working together. Once capacity recycle has cut net flow far enough, the
compressor's own flow falls too, the margin drops toward 10 %, and the UIC adds whatever more opening surge
protection needs.

#### The arithmetic

From `nautilus/control.fbd`, network `Split range: station load to unit speed and capacity recycle`. With
B = `CapRecycleBand`:

```
speed leg      speedFrac       = LIMIT(0, (StationLoad − B) / (100 − B), 1)
               LoadSpeed       = MinSpeedSP + speedFrac × (MaxSpeedSP − MinSpeedSP)

recycle leg    recycleFrac     = LIMIT(0, (B − StationLoad) / B, 1)
               CapacityRecycle = recycleFrac × 100
```

Each leg turns its share of the load range into a fraction from 0 to 1 and scales that onto its final element:

- **Speed leg.** It uses the band from B to 100 %, which is 80 % of load with the defaults. Those 80 points map
  onto the 32 points of speed between 70 % and 102 %, so **every 1 % of load is 0.4 % of speed**.
- **Recycle leg.** It uses the band from B down to 0, 20 % of load, and runs **backwards**: less load means more
  recycle. Those 20 points map onto the full 0–100 % of valve opening, so **every 1 % of load is 5 % of ASV
  opening**.

Two worked points with the defaults (B = 20, speed 70–102 %):

| StationLoad | Speed leg | Recycle leg | Result |
|---|---|---|---|
| 12 % | (12 − 20) / 80 = −0.1, clamped to 0 | (20 − 12) / 20 = 0.4 | 70 % speed, ASVs 40 % open |
| 45 % | (45 − 20) / 80 = 0.3125 | (20 − 45) / 20 = −1.25, clamped to 0 | 70 + 0.3125 × 32 = 80 % speed, ASVs closed |

The `LIMIT` on each leg does two jobs. It keeps the leg at its resting end while the other leg is working (speed
stays at minimum below the band, and recycle stays shut above it). It also stops an out-of-range load from
pushing speed past maximum or the valve past fully open.

#### No gap and no overlap

At exactly StationLoad = B, both legs sit at their resting ends: recycle just shut, speed just at minimum. That
is a deliberate choice. The two alternatives both cause trouble:

- **A gap (dead band)** between the legs, for example recycle shut at 15 % but speed only rising from 25 %: a
  stretch of controller output where nothing moves. PIC-102 has to integrate across it before anything happens,
  so pressure drifts and the loop goes sluggish or cycles around the gap.
- **An overlap**, for example recycle still open while speed is already rising: the station burns fuel to
  compress gas faster while recycling part of it. That costs money for no benefit.

With the legs meeting at one point, there's exactly one final element moving at any load.

#### Where the two outputs go

**`LoadSpeed`** goes to each unit's speed reference, but only while that unit is loaded. A unit that is starting
or stopping follows its sequencer's idle speed instead:

```
U1_SpeedRef := SEL(U1_Loaded, U1_SeqSpeed, LoadSpeed);
```

So two loaded units always run at the same speed and share the load evenly (Part 3).

**`CapacityRecycle`** goes to each anti-surge block as its `CapacityPos` input. Inside `lib/antisurge.fbd` the
valve opens to the **largest** of everything that wants it open:

```
Out := MAX(MAX(uic.CV, CLOSED), CapacityPos);
```

Capacity recycle can open the valve further but never close it below what surge protection asks for. The UIC,
the 3 s recovery step and the Force (valve full open while the unit isn't loaded) all still win when they ask for
more. The output then goes to the valve as a close demand, `100 − Out`, so the valve still fails open.

Both ASVs receive the same `CapacityRecycle`, just as both turbines receive the same `LoadSpeed`.

#### One tuning across two different legs

PIC-102 has one set of gains (`PIC_Kp` 0.8 % per psi, `PIC_Ki` 0.03 repeats/s) for the whole 0–100 % range, but the
two legs don't move the plant the same way. On the speed leg, 1 % of load is 0.4 % of speed. On the recycle leg,
1 % of load is 5 % of valve travel, a much steeper slope, onto a completely different final element. The
discharge pressure therefore responds differently to the same controller move above and below the band.

The tuning is a compromise that has to be stable on both legs. This is common with split range control. Real
stations sometimes handle it with gain scheduling, giving the controller different gains depending on which leg
is active. This project keeps one set of gains for simplicity.

#### How it plays out over a day

**Station start.** Before the station is online, PIC-102 tracks 0 %, so the split range asks for minimum speed and
full capacity recycle. The acceptance test `offline, the split range asks for minimum speed and full capacity
recycle` checks this. While the unit is still in its start sequence, Force holds the ASV fully open anyway. When
the unit reaches `LOADED_STEP`, PIC-102 starts raising StationLoad from 0. The first 20 % of its travel closes the
ASV, and only then does the unit speed up. That's why the README describes the ASV closing from 100 % when the
station goes online.

**Demand falling.** Discharge pressure rises above 850 psig. PIC-102 is reverse acting, so it lowers StationLoad.
Above 20 %, the units slow down. At 20 % they reach minimum speed. Below 20 %, the ASVs start to open, and net
throughput keeps falling with the speed unchanged.

**Demand rising again.** The same path in reverse: first the ASVs close, then the units speed up.

**Suction override.** PIC-101 can take StationLoad below 20 % when suction is too low. Capacity recycle then opens
the ASVs, which cuts the station's net draw on the suction header and helps suction recover. The acceptance test
for the override checks that PIC-101 cuts the load below 20 %.

**Lag stop.** The lag-stop rule in Part 3 (both units at 25 % load or less for 30 s) sits just above the band. Two
units idling near minimum speed and about to start recycling is the signal that one compressor can carry the
station alone.

#### Changing `CapRecycleBand`

`CapRecycleBand` is a live setpoint and can be set anywhere from 0 to 100 %:

- **0 %**: no capacity recycle. The whole load range is speed, and below minimum speed only the UIC opens the
  valves. Part 1 uses this to remove layer 2 for the surge recipes. The acceptance test `with CapRecycleBand at 0
  the split range is all speed, and divides by nothing` checks that this gives `CapacityRecycle` = 0 and
  `LoadSpeed` = 70 with no division by zero.
- **Larger values, for example 30 %**: more of the controller's range goes to recycle. That gives finer control at
  low flow, but the speed leg gets steeper (1 % of load is 0.46 % of speed instead of 0.4 %).
- **100 %**: all recycle. The units stay at minimum speed, which is a test case rather than a way to run.

The spans are guarded with `MAX(…, 0.1)` (`loadSpan = MAX(100 − B, 0.1)` and `bandSpan = MAX(B, 0.1)`), so neither
end of that range divides by zero.

#### Trying the split range in the simulator

1. Station ONLINE, one unit loaded. On the Nautilus dashboard, watch `StationLoad`, `LoadSpeed` and
   `CapacityRecycle`.
2. Station part: **Downstream demand** = `Fixed`, **Fixed demand (%)** = `50`. StationLoad settles above 20 %,
   `LoadSpeed` is above 70 % and `CapacityRecycle` is 0.
3. Lower the fixed demand to `15`. StationLoad falls through 20 %. `LoadSpeed` stops at 70 %, then
   `CapacityRecycle` starts to rise. The **RECYCLE** lamp lights once the ASV is more than 5 % open, and U1 ASV %
   rises on the panel.
4. Compare `U1_ASV_Open` with `CapacityRecycle`. When they're equal, capacity recycle is setting the valve. When
   `U1_ASV_Open` is larger, the UIC is asking for more to protect the margin.
5. Raise the demand back to `50`. The ASV closes first, then speed rises.

### PIC-101: the suction override

**PIC-101** is a second pressure controller that sits beside PIC-102 and **takes the load away from it** if
running harder would pull the suction side too low.

#### The problem: discharge and suction pull in opposite directions

When downstream demand rises, PIC-102 raises station load and the units speed up. But faster compressors also
**draw gas out of the suction header faster**. If the upstream line can't supply gas that fast, suction pressure
(PT-101) falls.

Left alone, PIC-102 would keep pushing harder to meet its discharge target, and suction would keep falling. That
causes problems:

- **Upstream customers and the upstream station.** Taps and the line upstream need a minimum pressure. The station
  shouldn't take gas from them to feed customers downstream.
- **Pressure ratio.** Discharge divided by suction rises as suction falls. A higher ratio means more head, which
  moves the operating point **toward the surge line**, a **hotter discharge** (more work for E-301), and more
  **power and fuel**.
- **The compressor map.** At low suction pressure the gas is less dense, so the same speed moves fewer pounds of
  gas. The machine works harder for less.

So the station needs a rule: **meet the discharge target, but never at the cost of the suction minimum.** PIC-101
is that rule.

#### How it works

From `nautilus/control.fbd`:

```
suctPic : PID(AUTO := StationOnline, PV := PT101_Suction, SP := SuctionMinSP, KP := SPIC_Kp, KI := SPIC_Ki,
              CV_MAN := 100.0, CV_MIN := 0.0, CV_MAX := LoadLimitHi, DIRECT := TRUE, DT := ControlDtS)
```

| Part | Value | Meaning |
|---|---|---|
| PV | `PT101_Suction` | Measured suction header pressure |
| SP | `SuctionMinSP` = **500 psig** | Not a target but a **floor** |
| Output | % station load | The most load suction can tolerate |
| Action | **Direct** (`DIRECT := TRUE`) | Suction falling toward 500 **lowers** its output |
| Kp | 1.5 % per psi | Responds harder than PIC-102 (0.8), because it's protecting a limit |
| Ki | 0.05 repeats/s | About 20 s integral time, also faster than PIC-102 |
| Off AUTO | Output tracks **100 %** | Out of the way until the station is online |

PIC-101's output means "**the station may run at up to this much load**." PIC-102's output means "**the station
should run at this much load**." The **low select** takes whichever is smaller:

```
StationLoad     := MIN(dischPic.CV, suctPic.CV);
SuctionOverride := LT(suctPic.CV, dischPic.CV);
```

#### What happens in normal operation and in override

**Normal: suction well above 500 psig, for example 700.** PIC-101's error is large and positive, so its output
wants to go to 100 %. It's held just above the active load by the reset limit (next section). PIC-102 is lower, so
**PIC-102 controls** and `SuctionOverride` = false.

**Override: suction sags toward 500 psig.** PIC-101's output falls. Once it drops below PIC-102's output, the low
select switches over, **PIC-101 controls** and `SuctionOverride` = true. The station now runs at whatever load
holds suction at 500 psig. Discharge pressure falls short of 850, and that's accepted. The station delivers what
it can without starving the upstream line.

**Recovery.** When downstream demand falls or upstream pressure recovers, PIC-102's output drops below PIC-101's
again and control switches back, with no operator action needed.

#### External reset limiting: why the switch is smooth

Both PIDs use the same upper limit:

```
LoadLimitHi := MIN(100.0, ADD(StationLoad, OverrideMargin));   (* OverrideMargin = 10 % *)
```

Without it, the controller that isn't selected would keep integrating. PIC-101 in normal operation would wind up
to 100 %. When suction suddenly sagged, it would have to unwind all the way from 100 % down to the active load
before it could take over. That's tens of seconds while suction keeps falling.

With the limit, the idle controller sits **no more than 10 % above** the active load, so it can take over after a
small move. This is a standard technique for **override control**, also called **constraint control** or
**selector control**.

#### Override compared with a trip

PIC-101 is **control, not protection**:

| | PIC-101 suction override | A trip (for example PSH-102) |
|---|---|---|
| Action | Smoothly reduces load | Shuts the units down |
| Station keeps running | **Yes**, at reduced throughput | No |
| Resets itself | Yes, as soon as conditions improve | No, it needs a RESET |
| First-out | None | Yes |

The goal is to stay **inside** the limits by giving up some performance, so the protections never have to act.
There's no low-suction trip in this project. PIC-101 keeps suction from getting there.

#### Where to see it

- **SUCT OVR lamp** (white, on the panel's station section, right of HI DISCH): lit while PIC-101 is in control.
  It's driven by rung `l_suct_ovr` in `protection.ld` from the `SuctionOverride` tag, which you can also read on the
  Nautilus dashboard. Operators need this indicator, because otherwise they wonder why the discharge pressure
  isn't reaching setpoint.
- **Suction display** (PT-101): holds at about 500 psig during an override.
- **Discharge display:** sits below setpoint while suction is limiting.

#### Trying the override in the simulator

The station part has a setting for this: **Upstream supply pressure (psig)** in the Process group (default 760).
Its description says: *"Lower it to make the suction-pressure override take over."*

1. Station ONLINE, demand fairly high (for example **Fixed** at 90–100 %).
2. Lower **Upstream supply pressure** in steps, for example to 600, then 550.
3. Watch PT-101 fall toward 500. When it gets there, the **SUCT OVR** lamp lights, unit speed **drops**, suction
   holds near 500, and discharge falls below 850.
4. Raise the upstream pressure back to 760. The lamp goes out, PIC-102 takes control again, and discharge returns
   to setpoint.

The acceptance test `suction sagging below its minimum hands the load to PIC-101, lights the lamp, and hands it
back` checks the same sequence: with discharge 50 psi short, PIC-102 raises the load; suction at 480 psig makes
PIC-101 take over, light the lamp and cut the load below 20 %; suction back at 690 psig returns control to
PIC-102.

The exact point where the override takes over depends on demand. A higher demand pulls suction down sooner.

One thing to notice in step 3: discharge pressure is below setpoint, yet the lag unit **may not start**. The
lag-start rule needs StationLoad at 95 % or more. In an override, the load is being **held down** by PIC-101, so the
rule correctly doesn't add a second compressor. A second unit would only pull suction down further.

### Changing the setpoint

- **Panel:** **SP +10** and **SP −10** move `DischargeSP` 10 psi per press, within **700–940 psig** (`panel.st`).
  The top limit is deliberately under the 950 psig PSH-102 trip, so an operator can't put the setpoint where it
  would shut the station down. The panel shows it as `D_Setpoint`.
- **Gas control:** the same `DischargeSP` tag, written from the Nautilus dashboard. On a real pipeline it would
  come from SCADA.

The acceptance test `the setpoint buttons step 10 psi and stop below the PSH setting` checks the 10 psi steps and
the 940 psig cap.

### Where PIC-102 fits in the pressure layers

PIC-102 is the **first** of the discharge pressure layers described in "Code 8 in detail: pressure protection and
PSV-105" in Part 2:

| psig | Layer |
|---|---|
| **850** | **PIC-102 control**, the normal setpoint |
| 925 | PAH-102 alarm |
| 950 | PSH-102 unit shutdowns, `FO_PSH` |
| 985 | PSHH-102 station ESD |
| 1,010 | PSV-105 relief |

When PIC-102 works, nothing above it is ever needed. Recipe C in Part 1 shows a case where it can't help: at
minimum speed with no recycle, the units push out more gas than a 15 % demand can take, and the pressure climbs
through the layers to the PSH trip.

### It also decides when the lag starts

The lag-start rule in Part 3 uses PIC-102 directly: **StationLoad ≥ 95 %** (PIC-102 has used nearly all its
output) **and discharge still 15 psi below setpoint** (it still isn't keeping up). Together those mean one unit
can't hold the setpoint, so the second one starts.

### Trying PIC-102 in the simulator

1. Station ONLINE with one unit loaded. Watch the discharge pressure display settle at 850.
2. Press **SP +10** a few times. Unit speed rises, and discharge climbs to the new setpoint over a minute or so.
3. Set **Downstream demand** = `Fixed` at 15 %. Speed falls to 70 %, then the ASVs open (the RECYCLE lamp lights)
   to hold 850.
4. Set demand high (115 %). Speed goes to maximum. If discharge stays 15 psi short for 20 s, the lag unit starts.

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
