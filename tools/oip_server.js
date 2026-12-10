#!/usr/bin/env node
// A bench stand-in for Open Industry Project: it runs oip/scene.json's compressor station part (the real
// behavior.js) and its panel devices at 60 Hz, and serves them over Modbus TCP the way OIP's "PLC polls the
// simulator" mode does. So the Nautilus controller can run closed loop without the OIP app.
//
//   node tools/oip_server.js [--port 5020] [--http 5021] [--log 5]
//
// Modbus: %IXb.n = discrete b*8+n, %QXb.n = coil b*8+n, %IWn = input register n, %QWn = holding register n.
// As in OIP, if no poll arrives for 1 s every PLC-driven output goes off.
//
// HTTP (for scripts and for you):
//   GET /state                    tags, the station's Inspector readouts and gauges, and the panel
//   GET /press?id=pb_reset        operate a panel device: a momentary button pulses 0.3 s; a selector or an
//                                 E-stop changes state
//   GET /param?key=demand&value=10   change a station part param while running (as the Inspector does)
// It is a bench tool: it checks logic, not geometry. The scene still needs one look in OIP.
'use strict'
const fs = require('fs')
const net = require('net')
const http = require('http')
const path = require('path')
const M = require('./oip_mock')

const arg = (name, def) => { const i = process.argv.indexOf('--' + name); return i > 0 ? process.argv[i + 1] : def }
const PORT = Number(arg('port', 5020)), HTTP_PORT = Number(arg('http', 5021)), LOG_S = Number(arg('log', 0))
const ROOT = path.join(__dirname, '..', 'oip')
const scene = JSON.parse(fs.readFileSync(path.join(ROOT, 'scene.json'), 'utf8'))

// ---- the tag store, keyed by OIP address ----
const tags = {}
const driven = new Set()            // addresses the PLC has written
let lastPoll = 0

// ---- the station part ----
const stationPart = scene.parts.find((p) => p.packageId === 'user.compressor-station')
const spec = M.load(path.join(ROOT, 'parts', 'user.compressor-station', 'behavior.js'))
const params = Object.assign(M.defaults(spec), stationPart.params)
const ctx = M.makeCtx(spec, params)
ctx.readTag = (t) => !!tags[t]
ctx.writeTag = (t, v) => { tags[t] = !!v }
ctx.readNumber = (t) => Number(tags[t]) || 0
ctx.writeNumber = (t, v) => { tags[t] = Math.max(-32768, Math.min(32767, Math.round(Number(v) || 0))) }
ctx.tagDriven = (t) => driven.has(t)

// ---- panel devices: their behavior, enough to drive their tags ----
const devices = {}
for (const p of scene.parts) {
  const q = p.params || {}
  if (p.packageId === 'oip.push-button') {
    devices[p.id] = { kind: q.emergencyStop ? 'estop' : (q.momentary ? 'momentary' : 'latch'), nc: !!q.normallyClosed, tag: q.tag,
      pressed: q.emergencyStop ? !!q.startStruck : !!q.startPressed, pulse: 0, name: p.name }
  } else if (p.packageId === 'user.selector-switch') {
    devices[p.id] = { kind: 'selector', right: !!q.right, leftTag: q.leftTag, rightTag: q.rightTag, name: p.name, left: q.leftText, rightText: q.rightText }
  } else if (['user.pilot-light', 'user.digital-display', 'oip.stack-light'].includes(p.packageId)) {
    devices[p.id] = { kind: 'indicator', tag: q.tag, text: q.text || 'STACK', name: p.name, pkg: p.packageId }
  }
}
function stepDevices(dt) {
  for (const d of Object.values(devices)) {
    if (d.kind === 'momentary') { d.pressed = d.pulse > 0; d.pulse = Math.max(0, d.pulse - dt) }
    if (d.kind === 'momentary' || d.kind === 'latch') { if (d.tag) tags[d.tag] = d.pressed !== d.nc }
    if (d.kind === 'estop') { if (d.tag) tags[d.tag] = !d.pressed }   // normally closed: TRUE while released
    if (d.kind === 'selector') { if (d.leftTag) tags[d.leftTag] = !d.right; if (d.rightTag) tags[d.rightTag] = d.right }
  }
}
function operate(id) {
  const d = devices[id]
  if (!d) return false
  if (d.kind === 'momentary') d.pulse = 0.3
  else if (d.kind === 'latch' || d.kind === 'estop') d.pressed = !d.pressed
  else if (d.kind === 'selector') d.right = !d.right
  else return false
  return true
}

// ---- the simulation loop (real time, 60 Hz) ----
const DT = 1 / 60
let simT = 0, lastLog = 0
function tick() {
  if (lastPoll && Date.now() - lastPoll > 1000) {      // OIP: no poll for 1 s turns PLC-driven outputs off
    for (const t of Object.keys(tags)) if (t.startsWith('%Q')) tags[t] = t.startsWith('%QX') ? false : 0
  }
  stepDevices(DT)
  M.step(spec, ctx)
  simT += DT
  if (LOG_S && simT - lastLog >= LOG_S) { lastLog = simT; console.log(summary()) }
}
let next = Date.now()
setInterval(() => { const now = Date.now(); while (next <= now) { tick(); next += 1000 / 60 } }, 5)

function summary() {
  const r = ctx.reportData
  return `t=${simT.toFixed(0)}s demand ${r['demand %']}% | suct/disch ${r['suction / discharge psig']} line ${r['line psig']} | bypass/station ${r['bypass / station MMSCFD']} | U1 ${r['unit 1']} | U2 ${r['unit 2']}`
}

// ---- Modbus TCP server ----
const addrOf = (table, n) => table === 'discrete' ? `%IX${n >> 3}.${n & 7}` : table === 'coil' ? `%QX${n >> 3}.${n & 7}`
  : table === 'input' ? `%IW${n}` : `%QW${n}`
function handle(fc, data) {
  const a = data.readUInt16BE(0)
  if (fc === 1 || fc === 2) {
    const n = data.readUInt16BE(2), table = fc === 1 ? 'coil' : 'discrete'
    const out = Buffer.alloc(1 + Math.ceil(n / 8))
    out[0] = Math.ceil(n / 8)
    for (let i = 0; i < n; i++) if (tags[addrOf(table, a + i)]) out[1 + (i >> 3)] |= 1 << (i & 7)
    return out
  }
  if (fc === 3 || fc === 4) {
    const n = data.readUInt16BE(2), table = fc === 3 ? 'holding' : 'input'
    const out = Buffer.alloc(1 + 2 * n)
    out[0] = 2 * n
    for (let i = 0; i < n; i++) out.writeInt16BE(Math.max(-32768, Math.min(32767, Math.round(Number(tags[addrOf(table, a + i)]) || 0))), 1 + 2 * i)
    return out
  }
  if (fc === 5) { const t = addrOf('coil', a); tags[t] = data.readUInt16BE(2) === 0xff00; driven.add(t); return data.subarray(0, 4) }
  if (fc === 6) { const t = addrOf('holding', a); tags[t] = data.readInt16BE(2); driven.add(t); return data.subarray(0, 4) }
  if (fc === 15) {
    const n = data.readUInt16BE(2)
    for (let i = 0; i < n; i++) { const t = addrOf('coil', a + i); tags[t] = !!(data[5 + (i >> 3)] & (1 << (i & 7))); driven.add(t) }
    return data.subarray(0, 4)
  }
  if (fc === 16) {
    const n = data.readUInt16BE(2)
    for (let i = 0; i < n; i++) { const t = addrOf('holding', a + i); tags[t] = data.readInt16BE(5 + 2 * i); driven.add(t) }
    return data.subarray(0, 4)
  }
  return null
}
net.createServer((sock) => {
  let buf = Buffer.alloc(0)
  sock.on('data', (chunk) => {
    buf = Buffer.concat([buf, chunk])
    while (buf.length >= 7) {
      const len = buf.readUInt16BE(4)
      if (buf.length < 6 + len) break
      const frame = buf.subarray(0, 6 + len)
      buf = buf.subarray(6 + len)
      const unit = frame[6], fc = frame[7], data = frame.subarray(8)
      lastPoll = Date.now()
      const body = handle(fc, data)
      const pdu = body ? Buffer.concat([Buffer.from([fc]), body]) : Buffer.from([fc | 0x80, 1])
      const hdr = Buffer.alloc(7)
      frame.copy(hdr, 0, 0, 4)
      hdr.writeUInt16BE(pdu.length + 1, 4)
      hdr[6] = unit
      sock.write(Buffer.concat([hdr, pdu]))
    }
  })
  sock.on('error', () => {})
}).listen(PORT, '127.0.0.1', () => console.log(`OIP stand-in: Modbus TCP on 127.0.0.1:${PORT}, HTTP on 127.0.0.1:${HTTP_PORT}`))

// ---- HTTP ----
http.createServer((req, res) => {
  const u = new URL(req.url, 'http://x')
  let body
  if (u.pathname === '/state') {
    const panel = {}
    for (const [id, d] of Object.entries(devices)) {
      if (d.kind === 'indicator') panel[id] = tags[d.tag] ?? null
      else if (d.kind === 'selector') panel[id] = d.right ? d.rightText : d.left
      else panel[id] = d.pressed
    }
    body = { t: simT, tags, report: ctx.reportData, gauges: ctx.displayData, panel, polled: lastPoll ? (Date.now() - lastPoll) / 1000 : null }
  } else if (u.pathname === '/press') {
    body = { ok: operate(u.searchParams.get('id')) }
  } else if (u.pathname === '/param') {
    const k = u.searchParams.get('key'), v = u.searchParams.get('value')
    if (!(k in params)) body = { ok: false, error: 'no such param' }
    else { params[k] = typeof spec.params[k].default === 'number' ? Number(v) : v; body = { ok: true, [k]: params[k] } }
  } else { res.writeHead(404); res.end(); return }
  res.writeHead(200, { 'content-type': 'application/json' })
  res.end(JSON.stringify(body))
}).listen(HTTP_PORT, '127.0.0.1')
