# Natural Gas Pipeline Control Processes: A Study Guide for a Controls Engineer

Written for someone with deep DCS/PLC experience in process plants who is new to natural gas. Each section covers **what the process does**, **how it's controlled**, **the key instruments and logic**, and **how it maps to what you already know**.

---

## 0. The Big Picture: Wellhead to Burner Tip

```
 Wells/Offshore ─► Gathering ─► Processing Plant ─► Transmission Pipeline ─► City Gate ─► Distribution ─► Customer
 (upstream)        (low P)      (dehy, NGL,        (high P, 500–1,440 psig;  (M&R,        (LDC, low P)
                                 treating)          compressor station every   odorize)
                                                    ~50–100 miles)
                                    │                         │
                                    └──── Storage (salt caverns / depleted reservoirs) ◄──┘
```

| Segment | Who | Main control concerns |
|---|---|---|
| **Gathering** | Midstream | Wellhead pressure, liquids handling, small field compressors |
| **Processing** | Midstream | Dehydration, CO₂/H₂S removal, NGL recovery, meeting **pipeline gas quality spec** |
| **Transmission** | Interstate (FERC-regulated) and intrastate pipelines | **Compression**, pressure/flow control, **custody transfer measurement**, SCADA, safety shutdowns |
| **Storage** | Pipelines/storage operators | Injection/withdrawal compression, wellhead control, dehydration on withdrawal |
| **Distribution** | Local utility (LDC) | Pressure regulation, odorization, overpressure protection |

**Gulf Coast context (Theodore/Mobile Bay):** offshore gas from Mobile Bay and the Gulf of Mexico comes ashore here, so the region has **offshore platforms → subsea pipelines → onshore receipt and processing plants → large transmission lines** (e.g., Transco, Gulfstream, Southern Natural Gas). The area also has **salt-cavern storage** and a petrochemical corridor.

**Your mental translation:** a transmission pipeline is one very long, slow-moving **process vessel** with pumps (compressors) every 50–100 miles. Its "inventory" is the gas packed into the pipe, called **linepack**. Control is mostly about **holding pressure** in the right places so contracted volumes get delivered.

---

## 1. Gas Physics You Need

- **Compressibility:** gas volume changes with pressure and temperature. Flow is reported at **standard conditions** (e.g., 60 °F, 14.73 psia), in **MSCF/d** or **MMSCF/d**. **Energy** (custody transfer is often billed in **Dth / MMBtu**) = volume × heating value.
- **Linepack:** the amount of gas stored in the pipe. Raising pressure "packs" the line and lowering it "drafts" the line. Gas control uses linepack as a buffer for daily demand swings.
- **Joule-Thomson (JT) effect:** gas cools when pressure drops across a regulator, about **7 °F per 100 psi** of drop. That can cause **hydrates** (ice-like plugs) or freezing, which is why **line heaters** sit upstream of large pressure cuts.
- **Hydrates:** form when free water is present at high pressure and low temperature. They're prevented by **dehydration** (keeping water below ~7 lb/MMSCF), heating, or methanol injection.
- **MAOP (Maximum Allowable Operating Pressure):** the legal pressure limit for each pipe segment. **Overpressure protection must keep pressure within MAOP plus a small allowance.** Almost all safety logic traces back to MAOP.
- **Compression ratio:** Pdischarge(abs) / Psuction(abs). Recips typically handle 1.2–4 per stage; centrifugals handle about 1.2–1.6 per stage. Discharge temperature rises with ratio, so there are **aftercoolers** and **high discharge temp shutdowns**.

---

## 2. Compressor Stations (the core of this job)

A compressor station raises pressure to make up for friction losses along the pipe. A typical station flows like this:

```
Mainline ─► Suction MLV/Station inlet valve ─► Scrubbers/Filter-separators ─► Compressor units (parallel)
          ─► Discharge gas coolers (aftercoolers) ─► Discharge check valve ─► Station outlet valve ─► Mainline
                     │                                                                        │
                     └──── Station bypass valve (gas flows around a station that's down) ─────┘
          Plus: blowdown stack, fuel gas system, starting gas/air, ESD system, fire & gas detection, MCC, control building
```

### 2.1 Types of Compressor

| Type | Driver | Typical use | Control character |
|---|---|---|---|
| **Reciprocating** (Ariel, Dresser-Rand, Cooper) | Gas engine (Caterpillar, Waukesha, Cooper-Bessemer, Ajax integral) or electric motor | Gathering, storage, older transmission, high ratio | Positive displacement; **capacity steps** (pockets, unloaders) plus speed |
| **Centrifugal** | Gas turbine (**Solar** Taurus/Mars/Titan, GE, Siemens) or electric motor/VFD | Large-volume transmission | Dynamic; **surge** is the main hazard; controlled through speed and recycle |
| **Screw** | Motor/engine | Low-pressure gathering, vapor recovery | Slide valve capacity control |

### 2.2 Unit Control Panel (UCP): Sequencing

Each unit has its own PLC (often **ControlLogix/CompactLogix**, **Solar Turbotronic**, Murphy, Altronic or Enerflex packages). Its job is the **start/stop sequence state machine**:

1. **Permissives check:** no shutdowns active, ESD reset, lube oil level OK, valves in position, fuel gas available
2. **Purge:** the unit is pressurized and vented with process gas to remove air (prevents an explosive mixture). Purge timers are critical.
3. **Prelube:** lube oil pump runs until header pressure is proven
4. **Crank / start:** starter motor (air/gas/hydraulic/electric) spins the driver; ignition is enabled above a set speed; fuel valve ramps
5. **Warm-up at idle:** wait for jacket water and oil temperatures
6. **Load:** close the recycle/bypass, open the suction/discharge valves, bring the unit online, then hand over to the capacity/pressure controller
7. **Normal run:** capacity control plus continuous protection monitoring
8. **Normal stop:** unload → cooldown timer → stop fuel → postlube → **depressurize (blowdown)** or stay pressurized, depending on company practice
9. **Shutdown types:**
   - **Alarm** (warning only)
   - **Normal shutdown** (cooldown)
   - **Fast / lockout shutdown** (immediate stop, needs manual reset)
   - **ESD with blowdown** (unit or whole station isolated and vented)

**First-out annunciation** is very important here: when a unit trips, you need to know *which* shutdown tripped first. Expect to write and troubleshoot first-out logic.

### 2.3 Unit Protection (Typical Shutdowns)

- **Vibration:** proximity probes (Bently Nevada 3500) on turbines/centrifugals; velocity/accelerometers or seismic switches on recips
- **Overspeed:** usually a separate, independent overspeed trip
- **Lube oil:** low pressure, high temperature, low level, no-flow on the lubricator (recip cylinder lubrication)
- **High discharge temperature** for each cylinder/stage
- **Suction pressure** low/high, **discharge pressure** high (protects against MAOP)
- **Scrubber high-high liquid level** (liquid slugs destroy compressors)
- **Engine:** jacket water temperature, detonation/knock, misfire, exhaust temperature spread, high manifold pressure
- **Turbine:** T5 (exhaust/interstage) temperature spread, flameout, bearing temperatures
- **Rod load and reversal** limits (recips)
- **Gas detection and fire detection** inside the unit enclosure

**Mapping:** this is the same thinking as your **Triconex turbine-generator protection** work: rotating equipment, trip logic, first-out, overspeed, bearing temperatures and vibration.

### 2.4 Capacity / Load Control

The station controller (or the unit PLC) chooses an output to hold **one controlling variable**, usually **discharge pressure** or **suction pressure**, sometimes **flow**, with **overriding limits** on the others. This is classic **override (low/high select) control**:

```
 Discharge P PID  ─┐
 Suction P PID    ─┼─► LOW SELECT ─► Speed / load setpoint
 Flow PID         ─┤   (whichever controller asks for the LEAST load wins)
 Driver load/temp ─┘   (with anti-windup / external reset feedback on the non-selected PIDs)
```

- **Recips:** engine **speed** (governor), **variable-volume clearance pockets**, **suction valve unloaders** (step changes), deactivating cylinder ends, and **recycle** as the last resort
- **Centrifugals:** **speed** (turbine gas producer/power turbine speed, or VFD), plus **recycle** for anti-surge

**Mapping:** this is the override/selector control you know from DeltaV, e.g., boiler air/fuel cross-limiting, and you should **mention external reset feedback/anti-windup**.

### 2.5 Anti-Surge Control (centrifugal compressors, a likely interview topic)

**Surge** happens when flow through a centrifugal compressor drops too low for the head it's producing. The flow reverses briefly, then recovers, then reverses again, cycling many times per second. It causes violent vibration, overheating and seal/bearing damage within seconds.

- The **compressor map** plots head (or pressure ratio) against flow, with the **surge line** on the left.
- A **surge control line** sits about 10% to the right of the surge line.
- The **anti-surge controller** measures flow (dP across the suction flow element), suction/discharge pressure and temperature, and calculates the operating point's distance from surge.
- When the operating point approaches the control line, it **opens the recycle valve** (discharge → cooler → back to suction), which raises flow through the compressor.
- Requirements: a **fast valve** (full stroke in under 2 s, with boosters/quick-exhaust), fast scan rate (tens of ms), **open-loop step response** if the operating point crosses a second, tighter line, and **surge detection/counting**.
- Often done in dedicated controllers (**CCC** Series 5, Woodward, or Solar's own) or in a carefully engineered PLC task.
- **Recycle-trip cases:** on a unit ESD, the recycle valve opens immediately to stop the compressor surging while it coasts down.

### 2.6 Station-Level Control

- **Unit sequencing and load sharing:** which units run, the lead/lag order, and how load is balanced (equal speed or equal distance-to-surge)
- **Station setpoint:** gas control (SCADA) usually sends **discharge pressure or flow setpoints**; the station control system is in "remote" mode
- **Station valves:** suction/discharge/bypass/blowdown valve sequencing; **valve position feedback** and **valve fail-to-travel alarms**
- **Gas coolers:** fan VFD/staging to hold discharge temperature (pipe coating limits, often ~120 °F)
- **Fuel gas system:** pressure regulation plus heating for engines/turbines; fuel metering
- **Auxiliaries:** instrument air compressors, standby generators, MCC, HVAC, building ventilation
- **Station ESD (49 CFR §192.167):** a hardwired system that can **isolate the station** (close the inlet/outlet valves), **blow down station piping** to a safe vent location, and **shut down the gas compression equipment**, from **at least two locations** (manual ESD pushbuttons at exits). Triggers include **fire, gas detection, manual pushbuttons**, and sometimes station overpressure.
  - **Unit ESD vs. station ESD:** know the difference.
  - **ESD must be fail-safe:** de-energize-to-trip, and it does not depend on the PLC network. Often a hardwired relay circuit or a separate safety PLC.
- **Fire & gas (F&G):** combustible gas detectors (catalytic/IR, alarm ~20% LEL, ESD ~40–60% LEL), flame detectors (UV/IR), heat detectors, fire suppression in enclosures

---

## 3. Mainline Valves (MLVs) and Line Break Protection

- **Block valves** are spaced along the line by class location (49 CFR §192.179: e.g., every 20 miles in Class 1, 7.5 miles in Class 4).
- **Valve types:** gate/ball, with **gas-over-oil** or **gas-powered** actuators (they use pipeline gas itself as the power source).
- **Automation options:**
  - **Manual** (a crew drives out)
  - **RCV, Remote Control Valve:** gas control can close it through SCADA
  - **ASV, Automatic Shutoff Valve:** closes by itself on a **line break**. Detection is based on **rate-of-pressure-drop** ("ROC") or low pressure.
- **PHMSA's 2022 Valve Rule** (for new/replaced pipe ≥6") requires **RMVs (rupture mitigation valves)**, either RCV or ASV, to identify a rupture and **close within 30 minutes** of identification. This is a current hot topic.
- **Logic considerations:** filter out pressure transients (false trips are costly), voting, battery/solar power supply, comms backup, valve position confirmation.

---

## 4. Measurement (Custody Transfer): Meter & Regulation (M&R) Stations

**Why it matters:** this is the cash register. Gas is bought and sold on these numbers, so accuracy and audit trails are regulated by contract and tariff.

### 4.1 Meters
| Meter | Principle | Standard |
|---|---|---|
| **Orifice** | dP across a plate | **AGA Report No. 3** (API 14.3) |
| **Turbine** | rotor speed | **AGA Report No. 7** |
| **Ultrasonic** (multipath) | transit time | **AGA Report No. 9**, now the transmission standard |
| **Coriolis** | mass flow | **AGA Report No. 11** |
| **Rotary/diaphragm** | positive displacement | Distribution |

### 4.2 Flow Computers / EFM
- **Electronic Flow Measurement (EFM)** devices (e.g., **ABB TotalFlow, Emerson ROC/FloBoss, Thermo Fisher AutoPILOT, OMNI, Emerson S600**) calculate:
  - Flow from the meter signal plus pressure plus temperature
  - **Compressibility (supercompressibility) per AGA Report No. 8** (equation of state using the gas composition)
  - **Heating value / energy per AGA 5 / GPA 2172**
- **API MPMS Chapter 21.1** governs EFM: hourly/daily **audit records**, **event logs** (every configuration change), alarm logs and data retention. **Any change to a flow computer must be logged and witnessed.**
- **Gas chromatographs (GC)** measure composition (C1–C6+, N₂, CO₂) and feed it to the flow computer for AGA 8 and BTU. Other quality analyzers check **H₂S, moisture (lb/MMSCF), O₂ and hydrocarbon dew point** against the **tariff gas quality spec**. If gas goes off-spec, that can trigger **shut-in of a receipt point**.
- **Meter proving/verification:** transmitter calibration, ultrasonic diagnostics (speed of sound comparison against AGA 10 calculated SOS)

### 4.3 Pressure Regulation
- **Regulator runs:** worker regulator plus **monitor regulator** (takes over if the worker fails open), or a **control valve** with PID control in the flow computer/RTU.
- **Flow control at interconnects:** a station limits delivery to the **scheduled/nominated** quantity (flow PID with a pressure override, which is again override control).
- **Overpressure protection (49 CFR §192.195 / 192.199–201):** **relief valves**, **monitor regulators**, **series regulators** or **automatic shutoff (slam-shut)** devices must protect the downstream system from exceeding MAOP. This is mechanical **independent protection layers**, similar to SIS layers.
- **Heaters:** an indirect-fired **line heater** (water bath) upstream of large pressure cuts prevents JT freezing/hydrates. Control holds bath temperature or downstream gas temperature, with burner management.

### 4.4 Odorization
- Transmission gas is usually **unodorized**; **distribution** gas must be odorized (§192.625) so leaks can be smelled.
- Odorant (**mercaptans / TBM**) is injected at the **city gate**, in **proportion to flow** (pulse/injection pump paced by the flow computer signal, i.e., ratio control).
- Monitored by odorant tank level and verified by "sniff tests."

---

## 5. Gas Processing and Conditioning (very relevant on the Gulf Coast)

Raw gas from wells/offshore must be cleaned to **pipeline quality** (typical tariff: ≤7 lb water/MMSCF, ≤0.25 grain H₂S/100 scf, ≤2–3% CO₂, heating value 950–1,150 BTU/scf, hydrocarbon dew point spec).

| Unit | Purpose | Key control loops |
|---|---|---|
| **Inlet slug catcher / separation** | Remove liquids and condensate arriving in slugs | Level control (with high-high shutdown), pressure control |
| **Amine treating** (MDEA) | Remove **CO₂ / H₂S** | Contactor level/dP, amine circulation flow, **regenerator reboiler temperature**, lean amine temperature; **foaming** detection |
| **Glycol dehydration** (TEG) | Remove water | Glycol circulation rate (ratio to gas flow), **reboiler temperature ~380–400 °F** (TEG degrades above ~404 °F), flash tank pressure/level, contactor level; **BTEX emissions** control |
| **Mole sieve dehydration** | Deep drying before cryo | Sequenced bed **adsorb/regenerate switching** (a batch sequence, like your BATCH90 work), regen gas heater temperature ramp |
| **Cryogenic NGL recovery** (turboexpander) | Recover ethane, propane and heavier as liquids | **Turboexpander/recompressor** control (speed, inlet guide vanes, **JT valve** bypass), demethanizer tower **pressure, reboiler, reflux, bottom temperature** (C1/C2 ratio spec), brazed-aluminum heat exchanger temperature limits |
| **Fractionation** | Split NGL into ethane, propane, butanes, natural gasoline | Distillation tower control: column pressure, reflux, reboiler duty, analyzer-based quality control (a good **MPC** candidate, which is your strength) |
| **Sulfur recovery** (Claus) | Convert H₂S to elemental sulfur | Air/acid gas ratio control, **burner management**, tail-gas analyzer trim |
| **Residue compression** | Recompress dry gas into the transmission line | See §2 |

**Mapping:** processing plants look much more like your mill. Expect **DCS (DeltaV, Honeywell, Yokogawa)**, **SIS (Triconex, Honeywell Safety Manager)**, **burner management systems (NFPA 85/86)**, distillation and **MPC**. Your recovery boiler/recaust/lime kiln/MPC experience transfers directly.

---

## 6. Storage

- **Salt caverns** (fast cycling, common on the Gulf Coast in salt domes) and **depleted reservoirs/aquifers**
- **Injection:** compressors raise pipeline gas to cavern/reservoir pressure
- **Withdrawal:** gas flows back, often through **pressure reduction, heating, and dehydration** (gas picks up water in storage)
- **Controls:** wellhead **SSVs/SCSSVs** (surface/subsurface safety valves), cavern pressure limits (geomechanical **max/min pressure** and **rate-of-change limits**), inventory tracking, brine handling for caverns

---

## 7. Offshore (Mobile Bay / Gulf of Mexico)

- **Platforms:** wells, separation, dehydration, compression and metering; a platform PLC/SCADA connected by microwave/satellite
- **Safety: API RP 14C** (safety analysis of offshore process systems, using **SAFE charts**), **API RP 14H**, **BSEE** regulations (30 CFR 250). Every process component gets standard sensors: PSH, PSL, LSH, LSL, TSH, plus an **SSV/SDV**. That is a very structured version of cause-and-effect logic.
- **Subsea:** subsea control modules, umbilicals, hydraulic/electro-hydraulic valve control
- **Hurricane procedures:** **shut-in** (wells closed, platform evacuated), then **restart** with careful equipment checks. Onshore plants and pipelines that depend on offshore volumes must ramp down and back up in step.

---

## 8. SCADA and Gas Control (the system above the stations)

```
 Level 4  Business: gas scheduling/nominations, billing, measurement (Flowcal/PGAS), Maximo, GIS
 ─────────── IT/OT DMZ (historian replica, patch server, jump host with MFA) ───────────
 Level 3  Gas Control Center: SCADA masters (e.g., OSI monarch, AVEVA/Telvent OASyS, GE/Emerson), historians (PI), leak detection
 Level 2  Station HMI (FT View SE/ME, Wonderware), local historians, engineering workstations, AssetCentre agents
 Level 1  Station PLCs, unit control panels, flow computers, RTUs, anti-surge controllers, SIS/ESD
 Level 0  Transmitters, analyzers, valve actuators, vibration probes, F&G detectors
 Comms: fiber, licensed radio, cellular, VSAT satellite — protocols: Modbus, DNP3, EtherNet/IP, OPC UA, BSAP (legacy)
```

- **Gas controllers** (pipeline operators) monitor the whole system 24/7 from a central control room. They send **setpoints** to stations, open/close RCVs, and respond to alarms.
- **Report-by-exception and polling cycles:** remote sites may update every 10 s to several minutes. Design logic so the **station is safe on its own** if comms are lost (the station holds its last setpoint or goes to a safe state, like your MPC watchdog design).
- **Control Room Management, 49 CFR §192.631:**
  - Roles and responsibilities, shift handover
  - **SCADA display standards (API RP 1165)**
  - **Point-to-point verification** of SCADA points whenever field equipment or displays change. You'll be involved whenever you commission anything.
  - **Alarm management (ISA-18.2 / API RP 1167):** alarm rationalization, monthly review of alarm floods, nuisance alarms, out-of-service/suppressed alarms
  - **Fatigue management** and **MOC** for SCADA changes
- **Leak detection:** **Computational Pipeline Monitoring (CPM), API RP 1130**: mass-balance, real-time transient modeling (RTTM), and pressure/flow deviation methods. Gas leak detection is harder than liquids because of compressibility and linepack.
- **Simulation/modeling:** hydraulic models (e.g., Synergi Gas, Atmos, PSI) used for planning and as an operator aid

---

## 9. Supporting Systems

- **Cathodic protection (CP):** rectifiers impress a DC current so the pipe acts as a cathode and doesn't corrode. **Remote monitoring units** report rectifier volts/amps and pipe-to-soil potentials (criterion: −850 mV CSE). Gulf Coast soils and water crossings make CP especially important.
- **Pigging:** **pig launchers/receivers** for cleaning and **inline inspection (ILI / smart pigs)**. Controls include **pig signalers/passage indicators**, launcher/receiver **pressure interlocks** (you can't open the closure door while it's pressurized), and flow adjustment during a run.
- **Blowdown / venting:** controlled depressurization for maintenance or ESD. **Methane emissions** are now heavily scrutinized (**EPA OOOOb/c**, Waste Emissions Charge), so expect projects like **pneumatic controller replacement** (gas-driven → instrument air or electric actuators), **blowdown recovery**, **rod packing vent capture** and **LDAR**. This may fall under "hardware refresh."
- **Power:** utility feed, standby generators, **UPS/DC battery systems** for controls and ESD, solar/battery at remote valve sites
- **Instrument air / gas:** many remote sites run actuators and pneumatics on **pipeline gas**; stations usually have instrument air.

---

## 10. Safety and Regulatory Framework (the vocabulary to use)

| Reference | What it covers |
|---|---|
| **49 CFR Part 192** (PHMSA) | Federal gas pipeline safety: design, construction, O&M, MAOP, overpressure protection, compressor stations (§192.163–173), valves, odorization, integrity management (Subpart O), Control Room Management (§192.631), Operator Qualification (Subpart N) |
| **49 CFR Part 191** | Incident reporting |
| **FERC** | Interstate rates/tariffs, certificates for new facilities |
| **TSA Security Directive Pipeline-2021-02 series** | Mandatory OT cybersecurity for critical pipelines: segmentation, access control, continuous monitoring, patching, incident response plan, annual architecture design review |
| **API 1164** | Pipeline control systems cybersecurity |
| **ISA/IEC 62443** | Industrial cybersecurity: zones, conduits, security levels |
| **ISA-84 / IEC 61511** | Safety instrumented systems (more common in processing plants than on pipelines) |
| **API RP 14C / BSEE** | Offshore safety systems |
| **NFPA 70 (NEC) Art. 500/505, API RP 500** | **Hazardous area classification** (Class I Div 1/2, Group D for methane). Affects every enclosure, instrument and wiring method at a station. Know purged enclosures, explosion-proof (XP) and intrinsically safe (IS) barriers. |
| **NFPA 85/86** | Burner management (heaters, reboilers) |
| **OSHA PSM (29 CFR 1910.119)** | Process safety management, applies to processing plants above threshold quantities |
| **MOC / PSSR** | Management of change and pre-startup safety review, required for any logic change that affects safety |

---

## 11. Cheat Sheet: Translating Your Background

| You did (pulp & paper) | Their equivalent (gas) |
|---|---|
| Triconex turbine-generator control | Turbine/engine compressor unit control and protection; SIS/ESD |
| Steam turbine governor (Woodward) via Modbus | Engine/turbine governors, Woodward controllers, Modbus to OEM packages |
| Recovery boiler / lime kiln burner logic | Line heaters, TEG reboilers, BMS |
| MPC on recaust with DCS watchdog fallback | Anti-surge/station optimization; fail-safe on SCADA comms loss |
| DeltaV class-based standards | Enterprise automation standards, templates, AML, variance process |
| PI System manager | Pipeline historians, EFM data, SCADA data |
| DeltaV migration, PLC5 → ControlLogix | Hardware refresh programs (PLC5/SLC500 → CompactLogix/ControlLogix) |
| ID fan hardwired 4-20 mA instead of Modbus | Hardwired ESD/critical signals independent of networks |
| Rapper panel: Modbus-to-CAN plus DF1 | Integrating OEM compressor packages, flow computers and analyzers |
| Bailey lab training / ISU teaching | Field technician training, OQ support, commissioning training |

---

## 12. Suggested Study Order Before Monday

1. **§2 Compressor stations**, especially the start sequence, shutdowns, override control and **anti-surge**. Be able to sketch a compressor map from memory.
2. **§8 SCADA / Control Room Management** and **§10 TSA SD-02 / 62443**
3. **§4 Measurement**: AGA 3/7/8/9, EFM, API 21.1, and why an audit trail matters
4. **§5 Processing**, since it's likely relevant on the Gulf Coast and where you're strongest
5. Skim the rest for vocabulary

**Good free resources:** PHMSA's eCFR text for 49 CFR 192; Solar Turbines' and CCC's (Compressor Controls Corp) technical papers on anti-surge; Ariel's recip compressor basics; the GPSA Engineering Data Book (processing); YouTube "compressor station tour" videos from pipeline operators; INGAA (Interstate Natural Gas Association of America) fact sheets.
