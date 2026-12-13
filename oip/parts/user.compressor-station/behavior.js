// Natural Gas Compressor Station: a deterministic process model for a two-unit, gas-turbine-driven centrifugal
// compressor station on a transmission mainline. It's written for Gas_Pipeline_Control_Processes.md section 2.
//
//   upstream mainline ─┬─ BV-103 station bypass (check valve) ──────────────────────────┬─ downstream mainline ─► demand
//                      └─ SV-101 ─ V-110 scrubber ─ suction header ─┬─ USV ─ C-1 ─ check ─ UDV ─┐   │
//                                                                    │        └ ASV-1 recycle ┘  │   │
//                                                                    └─ USV ─ C-2 ─ check ─ UDV ─┴─ discharge header ─ E-301 cooler ─ DV-102
//   BDV-104 (two bodies, one command) vents both yard headers, PSV-105 relieves the discharge header, and each unit has a case vent.
//
// Pressures are kept in psia (gauge + 14.7) and flows in MMSCFD. Each volume integrates its net flow over a
// capacitance (MMSCFD·s/psi), with SUB substeps per physics tick so the small unit volumes stay stable.
// Compressor map (per unit), with N the speed fraction and hn = (Pd/Ps - 1) / (RMAX - 1):
//   Q = N · QCH · sqrt(1 - hn/N²) · Ps/PREF          surge when hn > SURGE_HN · N²
// In surge the flow collapses and oscillates, vibration jumps and the discharge heats. The PLC's anti-surge
// controller has to see it coming (from flow and pressures) and open the recycle valve.
//
// Every command reads FALSE when nothing drives it, which is also what OIP does when Modbus polls stop.
// So the station goes to its fail-safe state: SV/DV fail closed, BV-103 fails open, BDV-104 and the unit vents
// fail open (blow down), and fuel fails off. That's an ESD.

// ---- constants shared with tools/build_station_part.py (geometry) -----------------------------------------
const VALVE_STROKE = 0.12, RC_STROKE = 0.2, LG_SPAN = 1.5, PLUME_RISE = 2.5
const UNIT_X = [-4.0, 1.5]
// flow-marker paths: [name, length m]; three markers each (name1..3)
const PATHS = [['mainUp', 5.0], ['bypass', 19.0], ['mainDn', 4.0], ['sucLat', 4.1], ['disLat', 3.6],
  ['sucHdr', 9.3], ['disHdr', 11.0],
  ['u1suc', 1.4], ['u1dis', 3.4], ['u1rc', 1.5], ['u2suc', 1.4], ['u2dis', 3.4], ['u2rc', 1.5]]
const PLUMES = ['bdvStack', 'psvStack', 'u1vent', 'u2vent', 'u1exh', 'u2exh']
const VALVES = ['sv', 'dv', 'bv', 'bdv', 'bdv2', 'lv', 'u1usv', 'u1udv', 'u1vnt', 'u2usv', 'u2udv', 'u2vnt']
const SPINS = ['u1coup', 'u1start', 'u1lube', 'u2coup', 'u2start', 'u2lube', 'fan1', 'fan2']

// ---- process constants ---------------------------------------------------------------------------------------
const ATM = 14.7
const SUB = 30                      // substeps per physics tick
const PCG = 450 + ATM               // downstream delivery (city gate) pressure, psia
const K_SRC = 2.5, K_BV = 12, K_SV = 40, K_DV = 40, K_USV = 30, K_UDV = 30, K_RC = 8, K_PASS = 5
const K_BDV = 0.5, K_VENT = 0.1, K_PSV = 20, K_DEM = 1.0
const C_UP = 60, C_LINE = 60, C_YS = 3, C_YD = 3, C_CS = 0.6, C_CD = 0.6
const QCH = 400, RMAX = 1.8, SURGE_HN = 0.85, PREF = 615   // compressor map
const RATED_RPM = 14300                                    // power turbine speed at 100 %
const T_SUCT = 80                                          // suction gas temperature, F
const TWO_PI = Math.PI * 2

// ---- tag params: [key, dir, stType, label] -------------------------------------------------------------------
// dir 'in' = the PLC writes it (a command), 'out' = the part writes it (a sensor). Analog values are INT x10
// (vibration x100, T5 x1), matching scale: in the Nautilus Modbus manifest.
const STATION_TAGS = [
  ['svOpenCmd', 'in', 'BOOL', 'SV-101 station suction valve: open (fails closed)'],
  ['dvOpenCmd', 'in', 'BOOL', 'DV-102 station discharge valve: open (fails closed)'],
  ['bvCloseCmd', 'in', 'BOOL', 'BV-103 station bypass: close (fails open)'],
  ['bdvCloseCmd', 'in', 'BOOL', 'BDV-104 station blowdown: hold closed (fails open = vents)'],
  ['dumpCmd', 'in', 'BOOL', 'LV-110 scrubber dump valve: open'],
  ['fan1Cmd', 'in', 'BOOL', 'E-301 aftercooler fan 1'],
  ['fan2Cmd', 'in', 'BOOL', 'E-301 aftercooler fan 2'],
  ['svOpen', 'out', 'BOOL', 'ZSO-101 SV open'], ['svClosed', 'out', 'BOOL', 'ZSC-101 SV closed'],
  ['dvOpen', 'out', 'BOOL', 'ZSO-102 DV open'], ['dvClosed', 'out', 'BOOL', 'ZSC-102 DV closed'],
  ['bvOpen', 'out', 'BOOL', 'ZSO-103 BV open'], ['bvClosed', 'out', 'BOOL', 'ZSC-103 BV closed'],
  ['bdvClosed', 'out', 'BOOL', 'ZSC-104 BDV closed'],
  ['lshh', 'out', 'BOOL', 'LSHH-110 scrubber high-high level (TRUE = high-high)'],
  ['psvOpen', 'out', 'BOOL', 'ZSO-105 PSV lifting'],
  ['pt100', 'out', 'INT', 'PT-100 upstream mainline, psig x10'],
  ['pt101', 'out', 'INT', 'PT-101 station suction header, psig x10'],
  ['pt102', 'out', 'INT', 'PT-102 station discharge header, psig x10'],
  ['pt103', 'out', 'INT', 'PT-103 downstream mainline, psig x10'],
  ['ft104', 'out', 'INT', 'FT-104 station throughput, MMSCFD x10'],
  ['tt105', 'out', 'INT', 'TT-105 station discharge temperature after cooler, F x10'],
  ['lt110', 'out', 'INT', 'LT-110 scrubber level, % x10'],
  ['ft106', 'out', 'INT', 'FT-106 delivery to the downstream line, MMSCFD x10'],
]
const UNIT_TAGS = [
  ['LubeCmd', 'in', 'BOOL', 'lube oil pump'],
  ['UsvOpenCmd', 'in', 'BOOL', 'unit suction valve: open'],
  ['UdvOpenCmd', 'in', 'BOOL', 'unit discharge valve: open'],
  ['VentCloseCmd', 'in', 'BOOL', 'unit case vent: hold closed (fails open)'],
  ['StarterCmd', 'in', 'BOOL', 'starter motor'],
  ['FuelCmd', 'in', 'BOOL', 'fuel gas shutoff valve: open'],
  ['IgnitorCmd', 'in', 'BOOL', 'ignitor'],
  ['SpeedRef', 'in', 'INT', 'speed reference, % x10'],
  ['RecycleCloseCmd', 'in', 'INT', 'anti-surge valve CLOSE demand, % x10 (0 = fully open: the valve fails open)'],
  ['UsvOpen', 'out', 'BOOL', 'USV open limit'], ['UsvClosed', 'out', 'BOOL', 'USV closed limit'],
  ['UdvOpen', 'out', 'BOOL', 'UDV open limit'], ['UdvClosed', 'out', 'BOOL', 'UDV closed limit'],
  ['VentClosed', 'out', 'BOOL', 'case vent closed limit'],
  ['Flame', 'out', 'BOOL', 'BE flame detector'],
  ['Speed', 'out', 'INT', 'SE power turbine speed, % x10'],
  ['Flow', 'out', 'INT', 'FT compressor flow (anti-surge flow element), MMSCFD x10'],
  ['Ps', 'out', 'INT', 'PT compressor suction, psig x10'],
  ['Pd', 'out', 'INT', 'PT compressor discharge, psig x10'],
  ['Td', 'out', 'INT', 'TT compressor discharge temperature, F x10'],
  ['Vib', 'out', 'INT', 'VT shaft vibration, mils x100'],
  ['Lube', 'out', 'INT', 'PT lube oil header, psig x10'],
  ['T5', 'out', 'INT', 'TT turbine exhaust (T5), F'],
  ['RecyclePos', 'out', 'INT', 'ZT anti-surge valve position, % x10'],
]

const FAULTS = [{ value: 'none', label: 'None' }, { value: 'vibration', label: 'Bearing: rising vibration' },
  { value: 'lube', label: 'Lube oil pump: low pressure' }, { value: 'exhaust', label: 'Combustion: high T5' },
  { value: 'flameout', label: 'Flameout' }, { value: 'failToLight', label: 'Fails to light' }]

const LABELS = {
  // <labels> written by tools/build_station_part.py: name labels on the valves and machines
  bdv2Lbl: "BDV-104B",
  u1usvLbl: "USV-1",
  u1chkLbl: "CHECK",
  u1udvLbl: "UDV-1",
  u1vntLbl: "UBV-1 CASE VENT",
  u1lubeLbl: "LUBE OIL PUMP",
  u1startLbl: "STARTER",
  u1stackLbl: "EXHAUST STACK",
  u1compLbl: "C-1 COMPRESSOR",
  u1coupLbl: "COUPLING",
  u1gpLbl: "GT-1 GAS PRODUCER",
  u1combLbl: "COMBUSTOR / IGNITOR",
  u1ptLbl: "POWER TURBINE",
  u2usvLbl: "USV-2",
  u2chkLbl: "CHECK",
  u2udvLbl: "UDV-2",
  u2vntLbl: "UBV-2 CASE VENT",
  u2lubeLbl: "LUBE OIL PUMP",
  u2startLbl: "STARTER",
  u2stackLbl: "EXHAUST STACK",
  u2compLbl: "C-2 COMPRESSOR",
  u2coupLbl: "COUPLING",
  u2gpLbl: "GT-2 GAS PRODUCER",
  u2combLbl: "COMBUSTOR / IGNITOR",
  u2ptLbl: "POWER TURBINE",
  condLbl: "CONDENSATE TANK",
  lgLbl: "LG-110",
  lshhLbl: "LSHH-110",
  fan1Lbl: "FAN-1",
  fan2Lbl: "FAN-2",
  // </labels>
}

const params = {
  title: { type: 'string', default: 'COMPRESSOR STATION 410', label: 'Station name plate', group: 'Plates' },
  u1Plate: { type: 'string', default: 'UNIT 1  GT-1 / C-1', label: 'Unit 1 plate', group: 'Plates' },
  u2Plate: { type: 'string', default: 'UNIT 2  GT-2 / C-2', label: 'Unit 2 plate', group: 'Plates' },
  svPlate: { type: 'string', default: 'SV-101', label: 'SV-101 plate', group: 'Plates' },
  dvPlate: { type: 'string', default: 'DV-102', label: 'DV-102 plate', group: 'Plates' },
  bvPlate: { type: 'string', default: 'BV-103 BYPASS', label: 'BV-103 BYPASS plate', group: 'Plates' },
  bdvPlate: { type: 'string', default: 'BDV-104', label: 'BDV-104 plate', group: 'Plates' },
  lvPlate: { type: 'string', default: 'LV-110', label: 'LV-110 plate', group: 'Plates' },
  psvPlate: { type: 'string', default: 'PSV-105', label: 'PSV-105 plate', group: 'Plates' },
  scrPlate: { type: 'string', default: 'V-110 SCRUBBER', label: 'V-110 SCRUBBER plate', group: 'Plates' },
  acPlate: { type: 'string', default: 'E-301 AFTERCOOLER', label: 'E-301 AFTERCOOLER plate', group: 'Plates' },
  bdStackPlate: { type: 'string', default: 'BLOWDOWN', label: 'BLOWDOWN plate', group: 'Plates' },
  u1asvPlate: { type: 'string', default: 'ASV-1', label: 'ASV-1 plate', group: 'Plates' },
  u2asvPlate: { type: 'string', default: 'ASV-2', label: 'ASV-2 plate', group: 'Plates' },
  upPlate: { type: 'string', default: 'FROM UPSTREAM STATION', label: 'FROM UPSTREAM STATION plate', group: 'Plates' },
  dnPlate: { type: 'string', default: 'TO DOWNSTREAM / CITY GATE', label: 'TO DOWNSTREAM / CITY GATE plate', group: 'Plates' },
  demandMode: { type: 'enum', default: 'swing', label: 'Downstream demand', group: 'Process',
    desc: 'Swing: the demand cycles between the low and high values over the swing period, as a day of load does. Fixed: the demand value below.',
    options: [{ value: 'swing', label: 'Swing (daily load cycle)' }, { value: 'fixed', label: 'Fixed' }] },
  demand: { type: 'number', default: 80, min: 0, max: 130, step: 5, label: 'Fixed demand (%)', group: 'Process',
    desc: '100 % takes 400 MMSCFD at 850 psig. Step it down to 10 % while running to watch the recycle valves open.' },
  swingLow: { type: 'number', default: 40, min: 0, max: 130, step: 5, label: 'Swing low (%)', group: 'Process' },
  swingHigh: { type: 'number', default: 115, min: 0, max: 130, step: 5, label: 'Swing high (%)', group: 'Process' },
  swingPeriod: { type: 'number', default: 480, min: 60, max: 3600, step: 30, label: 'Swing period (s)', group: 'Process' },
  upstreamPsig: { type: 'number', default: 760, min: 400, max: 900, step: 10, label: 'Upstream supply pressure (psig)', group: 'Process',
    desc: 'The pressure of the upstream station feeding this one. Lower it to make the suction-pressure override take over.' },
  ambientF: { type: 'number', default: 92, min: 0, max: 120, step: 1, label: 'Ambient temperature (F)', group: 'Process' },
  liquidRate: { type: 'number', default: 0.5, min: 0, max: 10, step: 0.1, label: 'Condensate (%/s at 400 MMSCFD)', group: 'Process' },
  psvSet: { type: 'number', default: 1010, min: 900, max: 1100, step: 5, label: 'PSV-105 set pressure (psig)', group: 'Process' },
  u1Fault: { type: 'enum', default: 'none', label: 'Unit 1 fault', group: 'Faults', options: FAULTS },
  u2Fault: { type: 'enum', default: 'none', label: 'Unit 2 fault', group: 'Faults', options: FAULTS },
  slug: { type: 'enum', default: 'no', label: 'Liquid slug into the scrubber', group: 'Faults',
    options: [{ value: 'no', label: 'No' }, { value: 'yes', label: 'Yes (more liquid than the dump can handle)' }] },
  fanFail: { type: 'enum', default: 'no', label: 'Aftercooler fans failed', group: 'Faults',
    options: [{ value: 'no', label: 'No' }, { value: 'yes', label: 'Yes' }] },
}
for (const [k, v] of Object.entries(LABELS)) params[k] = { type: 'string', default: v, label: (/^u\d/.test(k) ? 'Unit ' + k[1] + ' ' : '') + v + ' label', group: 'Labels' }
for (const [k, dir, st, label] of STATION_TAGS) params[k] = { type: 'tag', dir, stType: st, default: '', label, group: 'Comms' }
for (const u of ['u1', 'u2']) {
  for (const [k, dir, st, label] of UNIT_TAGS) params[u + k] = { type: 'tag', dir, stType: st, default: '', label: (u === 'u1' ? 'Unit 1 ' : 'Unit 2 ') + label, group: 'Comms' }
}

// ---- joints and lamps (names built by the generator's rules) -------------------------------------------------
const JOINTS = [...VALVES, 'u1rcv', 'u2rcv', 'lgFloat', ...SPINS]
for (const [p] of PATHS) for (let i = 1; i <= 3; i++) JOINTS.push(p + i)
for (const s of PLUMES) for (let i = 1; i <= 3; i++) JOINTS.push(s + i)
const LAMPS = ['u1flame', 'u2flame', 'u1surge', 'u2surge', 'lshh', 'psv', 'u1rcv_o', 'u2rcv_o']
for (const v of VALVES) LAMPS.push(v + '_o', v + '_c')

// ---- state -----------------------------------------------------------------------------------------------------
let S = null
function newUnit() {
  return { pcs: ATM, pcd: ATM, N: 0, flame: false, ignT: 0, T5: 90, lube: 0, vib: 0.3, vibFault: 0, td: T_SUCT,
    usv: 0, udv: 0, vnt: 1, rc: 1, hnF: 0, surging: false, surgeHold: 0, surges: 0, q: 0, qMeas: 0,
    qusv: 0, qudv: 0, qrc: 0, coup: 0, start: 0, lubeA: 0, exhaustHeat: 0 }
}
function demandAt(p, t) {
  if (p.demandMode === 'fixed') return Math.max(0, p.demand) / 100
  const lo = p.swingLow / 100, hi = p.swingHigh / 100
  return (lo + hi) / 2 + (hi - lo) / 2 * Math.sin(TWO_PI * t / Math.max(60, p.swingPeriod))
}
function init(p) {
  const psrc = p.upstreamPsig + ATM, kd = K_DEM * demandAt(p, 0)
  // the bypass-only equilibrium: Ksrc(Psrc - Pu) = Kbv(Pu - Pl) = Kd(Pl - Pcg)
  const a = K_SRC / K_BV + 1
  const pl = (K_SRC * psrc + a * kd * PCG) / (K_SRC + a * kd)
  const q = kd * (pl - PCG)
  S = { t: 0, pu: pl + q / K_BV, pl, pys: ATM, pyd: ATM, sv: 0, dv: 0, bv: 1, bdv: 1, lv: 0, fan: [0, 0], fanA: [0, 0],
    level: 20, tout: p.ambientF, u: [newUnit(), newUnit()], flows: {}, paths: {}, plumes: {} }
  for (const [n] of PATHS) S.paths[n] = [0, 0, 0]
  for (const n of PLUMES) S.plumes[n] = [0, 0, 0]
}

// ---- helpers ---------------------------------------------------------------------------------------------------
const clamp = (x, a, b) => Math.max(a, Math.min(b, x))
function wrap(a) { a %= TWO_PI; if (a > Math.PI) a -= TWO_PI; if (a < -Math.PI) a += TWO_PI; return a }
function cmd(ctx, tag) { return tag ? !!ctx.readTag(tag) : false }
function num(ctx, tag) { const v = tag ? Number(ctx.readNumber(tag)) : 0; return Number.isFinite(v) ? v : 0 }
function stroke(ctx, pos, open, seconds) { return ctx.approach(pos, open ? 1 : 0, ctx.dt / seconds) }
function compressor(u) {
  if (u.N < 0.05 || u.pcs < 20) return { q: 0, hn: 0 }
  let hn = (u.pcd / u.pcs - 1) / (RMAX - 1)
  if (hn < 0) hn = 0
  const phi2 = 1 - hn / (u.N * u.N)
  return { q: phi2 > 0 ? u.N * QCH * Math.sqrt(phi2) * (u.pcs / PREF) : 0, hn }
}
// markers move along their path at a speed set by the flow, and wrap; with no flow they stop where they are
function moveMarkers(arr, len, q, dt) {
  const v = clamp(Math.abs(q) / 60, 0, 4) * Math.sign(q)
  return arr.map((x, i) => {
    if (x === 0 && i > 0 && arr.every((y) => y === 0)) x = len * i / 3   // spread them out the first time
    x += v * dt
    while (x >= len) x -= len
    while (x < 0) x += len
    return x
  })
}
// puffs rise out of a stack top while active and wrap; when it stops, each finishes its rise and parks at 0
function movePuffs(arr, active, dt) {
  const step = 1.2 * dt
  if (active && arr.every((x) => x === 0)) arr = [0.001, -PLUME_RISE / 3, -2 * PLUME_RISE / 3]
  return arr.map((x) => {
    if (active) { x += step; return x >= PLUME_RISE ? x - PLUME_RISE : x }
    if (x > 0) { x += step; return x >= PLUME_RISE ? 0 : x }
    return 0
  })
}

definePart({
  joints: JOINTS,
  lamps: LAMPS,
  params,
  step(ctx) {
    const p = ctx.params
    const dt = ctx.dt
    if (S === null) init(p)
    S.t += dt
    const psrc = p.upstreamPsig + ATM
    const D = demandAt(p, S.t)
    const units = S.u

    // ---- valves (stroke times are shortened for the demo) ----
    S.sv = stroke(ctx, S.sv, cmd(ctx, p.svOpenCmd), 6)
    S.dv = stroke(ctx, S.dv, cmd(ctx, p.dvOpenCmd), 6)
    S.bv = stroke(ctx, S.bv, !cmd(ctx, p.bvCloseCmd), 6)
    S.bdv = stroke(ctx, S.bdv, !cmd(ctx, p.bdvCloseCmd), 2)
    S.lv = stroke(ctx, S.lv, cmd(ctx, p.dumpCmd), 1)
    for (let k = 0; k < 2; k++) {
      const u = units[k], pre = 'u' + (k + 1)
      u.usv = stroke(ctx, u.usv, cmd(ctx, p[pre + 'UsvOpenCmd']), 4)
      u.udv = stroke(ctx, u.udv, cmd(ctx, p[pre + 'UdvOpenCmd']), 4)
      u.vnt = stroke(ctx, u.vnt, !cmd(ctx, p[pre + 'VentCloseCmd']), 1)
      const rcWant = 1 - clamp(num(ctx, p[pre + 'RecycleCloseCmd']) / 1000, 0, 1)   // fails open
      u.rc = ctx.approach(u.rc, rcWant, dt / (rcWant > u.rc ? 1.0 : 4.0))   // fast to open, slower to close
    }

    // ---- gas flows and pressures (substeps) ----
    const h = dt / SUB
    let f = {}
    for (let s = 0; s < SUB; s++) {
      f = { src: K_SRC * (psrc - S.pu), bv: S.bv * K_BV * Math.max(0, S.pu - S.pl), sv: S.sv * K_SV * (S.pu - S.pys),
        dv: S.dv * K_DV * (S.pyd - S.pl), dem: D * K_DEM * Math.max(0, S.pl - PCG),
        bdvS: S.bdv * K_BDV * (S.pys - ATM), bdvD: S.bdv * K_BDV * (S.pyd - ATM),
        psv: K_PSV * Math.max(0, S.pyd - (p.psvSet + ATM)) }
      let sumUsv = 0, sumUdv = 0
      for (const u of units) {
        const c = compressor(u)
        u.hnNow = c.hn
        let qc = c.q
        if (u.surging) qc *= 0.35 + 0.3 * Math.sin(TWO_PI * 1.5 * S.t)
        qc += K_PASS * Math.max(0, u.pcs - u.pcd)          // gas passes through a stopped or slow wheel
        u.q = qc
        u.qusv = u.usv * K_USV * (S.pys - u.pcs)
        u.qudv = u.udv * K_UDV * Math.max(0, u.pcd - S.pyd)   // check valve: out of the unit only
        u.qrc = u.rc * K_RC * Math.max(0, u.pcd - u.pcs)
        const vs = u.vnt * K_VENT * (u.pcs - ATM), vd = u.vnt * K_VENT * (u.pcd - ATM)
        u.pcs = Math.max(ATM, u.pcs + h * (u.qusv + u.qrc - qc - vs) / C_CS)
        u.pcd = Math.max(ATM, u.pcd + h * (qc - u.qrc - u.qudv - vd) / C_CD)
        sumUsv += u.qusv
        sumUdv += u.qudv
      }
      S.pu = Math.max(ATM, S.pu + h * (f.src - f.bv - f.sv) / C_UP)
      S.pl = Math.max(ATM, S.pl + h * (f.bv + f.dv - f.dem) / C_LINE)
      S.pys = Math.max(ATM, S.pys + h * (f.sv - sumUsv - f.bdvS) / C_YS)
      S.pyd = Math.max(ATM, S.pyd + h * (sumUdv - f.dv - f.bdvD - f.psv) / C_YD)
    }
    S.flows = f

    // ---- the gas turbines and compressors ----
    let qOut = 0, heatOut = 0
    for (let k = 0; k < 2; k++) {
      const u = units[k], pre = 'u' + (k + 1), fault = p[pre + 'Fault']
      const lubeOn = cmd(ctx, p[pre + 'LubeCmd']), starter = cmd(ctx, p[pre + 'StarterCmd'])
      const fuel = cmd(ctx, p[pre + 'FuelCmd']), ign = cmd(ctx, p[pre + 'IgnitorCmd'])
      const ref = clamp(num(ctx, p[pre + 'SpeedRef']) / 1000, 0, 1.05)
      // combustion: lights after 1 s of fuel and spark above 15 % speed; holds while fuel flows
      if (!fuel || fault === 'flameout') { u.flame = false; u.ignT = 0 }
      else if (!u.flame && ign && u.N >= 0.15 && fault !== 'failToLight') { u.ignT += dt; if (u.ignT >= 1.0) u.flame = true }
      // speed
      if (u.flame) {
        const target = Math.max(0.45, ref)
        const up = u.N < 0.5 ? (starter ? 0.06 : 0.02) : 0.04
        u.N = ctx.approach(u.N, target, dt * (target > u.N ? up : 0.06))
      } else if (starter) {
        u.N = ctx.approach(u.N, 0.25, dt * 0.08)
      } else {
        u.N = Math.max(0, u.N - dt * 0.05)
      }
      // exhaust temperature: a light-off spike, then rising with load
      let t5t = 90
      if (u.flame) t5t = u.N < 0.55 ? 950 : 760 + 300 * (u.N - 0.6) / 0.45
      u.exhaustHeat = fault === 'exhaust' && u.flame ? Math.min(450, u.exhaustHeat + 30 * dt) : Math.max(0, u.exhaustHeat - 60 * dt)
      u.T5 += (t5t + u.exhaustHeat - u.T5) * Math.min(1, dt / (u.flame ? 2.5 : 15))
      // lube oil header
      const lubeT = lubeOn ? (fault === 'lube' ? 11 : 45) : 0
      u.lube += (lubeT - u.lube) * Math.min(1, dt / (lubeOn ? 1.2 : 2.0))
      // surge detection on a filtered head
      u.hnF += ((u.hnNow || 0) - u.hnF) * Math.min(1, dt / 0.2)
      const inSurge = u.N > 0.3 && u.hnF > SURGE_HN * u.N * u.N
      if (inSurge) { if (!u.surging) u.surges++; u.surging = true; u.surgeHold = 1.0 }
      else { u.surgeHold -= dt; if (u.surgeHold <= 0) u.surging = false }
      u.qMeas = Math.max(0, u.q)
      // vibration: speed, surge, and a bearing that is failing
      u.vibFault = fault === 'vibration' && u.N > 0.1 ? Math.min(4.5, u.vibFault + 0.08 * dt) : Math.max(0, u.vibFault - 0.5 * dt)
      const vibT = 0.3 + 1.3 * u.N * u.N + (u.surging ? 3.8 : 0) + u.vibFault + 0.04 * Math.sin(TWO_PI * 0.7 * S.t + k)
      u.vib += (vibT - u.vib) * Math.min(1, dt / 0.5)
      // compressor discharge temperature
      const r = u.pcs > 20 ? Math.max(1, u.pcd / u.pcs) : 1
      let tdT = u.N > 0.05 ? (T_SUCT + 460) * (1 + (Math.pow(r, 0.2857) - 1) / 0.78) - 460 : T_SUCT
      if (u.surging) tdT += 40
      u.td += (tdT - u.td) * Math.min(1, dt / 4)
      qOut += u.qudv
      heatOut += u.qudv * u.td
      // spinning things
      u.coup = wrap(u.coup + u.N * 12.6 * dt)
      u.start = wrap(u.start + (starter ? 14 : 0) * dt)
      u.lubeA = wrap(u.lubeA + (lubeOn ? 12 : 0) * dt)
    }

    // ---- E-301 aftercooler ----
    for (let i = 0; i < 2; i++) {
      const on = cmd(ctx, p['fan' + (i + 1) + 'Cmd']) && p.fanFail !== 'yes'
      S.fan[i] = ctx.approach(S.fan[i], on ? 1 : 0, dt / 2)
      S.fanA[i] = wrap(S.fanA[i] + S.fan[i] * 9 * dt)
    }
    const tin = qOut > 1 ? heatOut / qOut : p.ambientF
    const eff = 0.15 + 0.4 * S.fan[0] + 0.25 * S.fan[1]
    const toutT = tin - eff * (tin - p.ambientF)
    S.tout += (toutT - S.tout) * Math.min(1, dt / 8)

    // ---- V-110 inlet scrubber ----
    const liquidIn = p.liquidRate * Math.max(0, S.flows.sv) / 400 + (p.slug === 'yes' ? 6 : 0)
    const liquidOut = S.lv * (S.pys > ATM + 20 ? 5 : 1)
    S.level = clamp(S.level + (liquidIn - liquidOut) * dt, 0, 100)

    // ---- signals to the PLC ----
    const W = (key, v) => { if (p[key]) ctx.writeTag(p[key], !!v) }
    const N10 = (key, v) => { if (p[key]) ctx.writeNumber(p[key], Math.round(v)) }
    W('svOpen', S.sv >= 0.98); W('svClosed', S.sv <= 0.02)
    W('dvOpen', S.dv >= 0.98); W('dvClosed', S.dv <= 0.02)
    W('bvOpen', S.bv >= 0.98); W('bvClosed', S.bv <= 0.02)
    W('bdvClosed', S.bdv <= 0.02)
    W('lshh', S.level >= 90)
    W('psvOpen', S.flows.psv > 1)
    N10('pt100', (S.pu - ATM) * 10); N10('pt101', (S.pys - ATM) * 10); N10('pt102', (S.pyd - ATM) * 10)
    N10('pt103', (S.pl - ATM) * 10); N10('ft104', S.flows.dv * 10); N10('tt105', S.tout * 10)
    N10('lt110', S.level * 10); N10('ft106', S.flows.dem * 10)
    for (let k = 0; k < 2; k++) {
      const u = units[k], pre = 'u' + (k + 1)
      W(pre + 'UsvOpen', u.usv >= 0.98); W(pre + 'UsvClosed', u.usv <= 0.02)
      W(pre + 'UdvOpen', u.udv >= 0.98); W(pre + 'UdvClosed', u.udv <= 0.02)
      W(pre + 'VentClosed', u.vnt <= 0.02)
      W(pre + 'Flame', u.flame)
      N10(pre + 'Speed', u.N * 1000); N10(pre + 'Flow', u.qMeas * 10)
      N10(pre + 'Ps', (u.pcs - ATM) * 10); N10(pre + 'Pd', (u.pcd - ATM) * 10)
      N10(pre + 'Td', u.td * 10); N10(pre + 'Vib', u.vib * 100); N10(pre + 'Lube', u.lube * 10)
      N10(pre + 'T5', u.T5); N10(pre + 'RecyclePos', u.rc * 1000)
    }

    // ---- the 3D scene ----
    const J = ctx.joints, L = ctx.lamps
    const valvePos = { sv: S.sv, dv: S.dv, bv: S.bv, bdv: S.bdv, bdv2: S.bdv, lv: S.lv,
      u1usv: units[0].usv, u1udv: units[0].udv, u1vnt: units[0].vnt, u2usv: units[1].usv, u2udv: units[1].udv, u2vnt: units[1].vnt }
    for (const v of VALVES) {
      J[v] = VALVE_STROKE * valvePos[v]
      L[v + '_o'] = valvePos[v] >= 0.98
      L[v + '_c'] = valvePos[v] <= 0.02
    }
    for (let k = 0; k < 2; k++) {
      const u = units[k], pre = 'u' + (k + 1)
      J[pre + 'rcv'] = RC_STROKE * u.rc
      L[pre + 'rcv_o'] = u.rc > 0.05
      L[pre + 'flame'] = u.flame
      L[pre + 'surge'] = u.surging && Math.sin(TWO_PI * 3 * S.t) > 0
      J[pre + 'coup'] = u.coup; J[pre + 'start'] = u.start; J[pre + 'lube'] = u.lubeA
    }
    J.fan1 = S.fanA[0]; J.fan2 = S.fanA[1]
    J.lgFloat = LG_SPAN * S.level / 100
    L.lshh = S.level >= 90
    L.psv = S.flows.psv > 1

    const q = { mainUp: S.flows.src, bypass: S.flows.bv, mainDn: S.flows.dem, sucLat: S.flows.sv, disLat: S.flows.dv,
      sucHdr: S.flows.sv, disHdr: Math.max(0, units[0].qudv + units[1].qudv),
      u1suc: units[0].qusv, u1dis: units[0].qudv, u1rc: units[0].qrc, u2suc: units[1].qusv, u2dis: units[1].qudv, u2rc: units[1].qrc }
    for (const [n, len] of PATHS) {
      S.paths[n] = moveMarkers(S.paths[n], len, q[n], dt)
      for (let i = 0; i < 3; i++) J[n + (i + 1)] = S.paths[n][i]
    }
    const active = { bdvStack: S.bdv > 0.1 && Math.max(S.pys, S.pyd) > ATM + 5, psvStack: S.flows.psv > 1,
      u1vent: units[0].vnt > 0.1 && Math.max(units[0].pcs, units[0].pcd) > ATM + 5,
      u2vent: units[1].vnt > 0.1 && Math.max(units[1].pcs, units[1].pcd) > ATM + 5,
      u1exh: units[0].flame, u2exh: units[1].flame }
    for (const n of PLUMES) {
      S.plumes[n] = movePuffs(S.plumes[n], active[n], dt)
      for (let i = 0; i < 3; i++) J[n + (i + 1)] = Math.max(0, S.plumes[n][i])
    }

    // local gauges
    const g = (x) => Math.round(x)
    const show = {
      pi100: 'PT-100 UPSTREAM ' + g(S.pu - ATM) + ' psig',
      pi101: 'PT-101 SUCTION ' + g(S.pys - ATM) + ' psig',
      pi102: 'PT-102 DISCHARGE ' + g(S.pyd - ATM) + ' psig',
      pi103: 'PT-103 MAINLINE ' + g(S.pl - ATM) + ' psig',
      fi104: 'FT-104 STATION ' + g(S.flows.dv) + ' MMSCFD',
      fi106: 'FT-106 DELIVERY ' + g(S.flows.dem) + ' MMSCFD',
      ti105: 'TT-105 ' + g(S.tout) + ' F',
      li110: 'LT-110 ' + g(S.level) + ' %',
      demand: 'DEMAND ' + g(D * 100) + ' %',
    }
    for (let k = 0; k < 2; k++) {
      const u = units[k]
      show['u' + (k + 1) + 'info'] = g(u.N * 100) + ' %  ' + g(u.N * RATED_RPM) + ' rpm  T5 ' + g(u.T5) + ' F'
      show['u' + (k + 1) + 'asv'] = 'ASV ' + g(u.rc * 100) + ' %' + (u.surging ? '  SURGE' : '')
      show['u' + (k + 1) + 'usv'] = 'USV ' + g(u.usv * 100) + ' %'
      show['u' + (k + 1) + 'udv'] = 'UDV ' + g(u.udv * 100) + ' %'
    }
    // publish every readout on every tick, as OIP's own Digital Display does: a textFrom label that isn't
    // refreshed in a step is not kept, so publishing only on change made the gauges flash
    for (const key in show) ctx.display(key, show[key])

    // Inspector readouts
    ctx.report('demand %', g(D * 100))
    ctx.report('suction / discharge psig', g(S.pys - ATM) + ' / ' + g(S.pyd - ATM))
    ctx.report('line psig', g(S.pl - ATM))
    ctx.report('bypass / station MMSCFD', g(S.flows.bv) + ' / ' + g(S.flows.dv))
    for (let k = 0; k < 2; k++) {
      const u = units[k]
      ctx.report('unit ' + (k + 1), g(u.N * 100) + ' %, ' + g(u.qMeas) + ' MMSCFD, recycle ' + g(u.rc * 100) + ' %, surges ' + u.surges)
    }
  },
})
