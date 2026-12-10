#!/usr/bin/env node
// Offline checks of the OIP side, no app needed:
//  1. every scene part's params are params its package declares, with a legal value
//  2. the station rig (manifest.json) and its behavior agree on joints, lamps and text params
//  3. the station's physics: open loop it settles on the bypass, and every output stays in range
//   node tools/test_part.js
'use strict'
const fs = require('fs'), path = require('path'), M = require('./oip_mock')
const ROOT = path.join(__dirname, '..', 'oip')
let fails = 0
const check = (ok, msg) => { if (!ok) { fails++; console.log('FAIL ' + msg) } }

const scene = JSON.parse(fs.readFileSync(path.join(ROOT, 'scene.json'), 'utf8'))
const project = JSON.parse(fs.readFileSync(path.join(ROOT, 'project.json'), 'utf8'))
const specs = {}
for (const pkg of project.packages) {
  const id = path.basename(pkg)
  check(fs.existsSync(path.join(ROOT, pkg, 'manifest.json')), `package ${pkg} has no manifest.json`)
  const b = path.join(ROOT, pkg, 'behavior.js')
  if (fs.existsSync(b)) specs[id] = M.load(b)
}
for (const p of scene.parts) {
  const spec = specs[p.packageId]
  check(project.packages.some((k) => path.basename(k) === p.packageId), `${p.id}: package ${p.packageId} not in project.json`)
  if (!spec) continue
  for (const [k, v] of Object.entries(p.params || {})) {
    const d = spec.params && spec.params[k]
    check(!!d, `${p.id}: param ${k} is not declared by ${p.packageId}`)
    if (d && d.options) check(d.options.map((o) => (typeof o === 'object' ? o.value : o)).includes(v), `${p.id}: ${k}=${v} not one of its options`)
  }
}

const man = JSON.parse(fs.readFileSync(path.join(ROOT, 'parts', 'user.compressor-station', 'manifest.json'), 'utf8'))
const spec = specs['user.compressor-station']
const g = man.geometry
const mj = new Set(g.joints.map((j) => j.name)), ml = new Set(g.links.flatMap((l) => (l.lamps || []).map((x) => x.name)))
const names = (x) => new Set(Array.isArray(x) ? x.map((e) => (typeof e === 'object' ? e.name : e)) : Object.keys(x || {}))
const sj = names(spec.joints), sl = names(spec.lamps)
for (const j of sj) check(mj.has(j), `behavior joint ${j} not in the rig`)
for (const j of mj) check(sj.has(j), `rig joint ${j} not driven`)
for (const l of sl) check(ml.has(l), `behavior lamp ${l} not in the rig`)
for (const l of ml) check(sl.has(l), `rig lamp ${l} not driven`)
for (const l of g.links) if (l.shape.textParam) check(!!spec.params[l.shape.textParam], `rig label ${l.name}: param ${l.shape.textParam} not declared`)

const params = Object.assign(M.defaults(spec), scene.parts.find((p) => p.id === 'station').params)
const ctx = M.makeCtx(spec, params)
for (let i = 0; i < 60 * 300; i++) M.step(spec, ctx)    // 5 minutes, no PLC
const t = ctx.tags
check(Math.abs(t['%IW3'] / 10 - 659) < 30, `bypass-only line pressure ${t['%IW3'] / 10}, want about 659 psig`)
check(t['%IX0.4'] === true && t['%IX0.1'] === true, 'no PLC: the bypass should be open and SV-101 closed')
for (const [k, v] of Object.entries(t)) if (typeof v === 'number') check(Number.isFinite(v) && Math.abs(v) <= 32767, `${k} = ${v} out of int16`)
console.log(fails ? `${fails} failure(s)` : 'test_part: all checks passed')
process.exit(fails ? 1 : 0)
