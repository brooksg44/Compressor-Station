// A stand-in for Open Industry Project's part API, enough to run a part's behavior.js outside the app.
// load(path) returns { spec, makeCtx(params) }; makeCtx gives a ctx whose tags live in ctx.tags.
// Used by tools/test_part.js (offline checks) and tools/oip_server.js (a Modbus TCP stand-in for OIP).
'use strict'
const fs = require('fs')
const vm = require('vm')

function load(behaviorPath) {
  let spec = null
  const sandbox = { definePart: (s) => { spec = s }, Math, Number, Object, Array, JSON, String, Boolean, isFinite }
  // each load gets a fresh module, so module-level state starts over (as a fresh run does in the app)
  vm.runInNewContext(fs.readFileSync(behaviorPath, 'utf8'), sandbox, { filename: behaviorPath })
  if (!spec) throw new Error('definePart was never called in ' + behaviorPath)
  return spec
}

function defaults(spec) {
  const p = {}
  for (const [k, v] of Object.entries(spec.params || {})) p[k] = v.default
  return p
}

function makeCtx(spec, params, dt = 1 / 60) {
  const tags = {}, joints = {}, lamps = {}, report = {}, display = {}, driven = new Set()
  let usedFlag = false
  const ctx = {
    params, dt, simTime: 0, joints, lamps, tags, reportData: report, displayData: display, driven,
    readTag: (t) => !!tags[t],
    writeTag: (t, v) => { tags[t] = !!v },
    readNumber: (t) => Number(tags[t]) || 0,
    writeNumber: (t, v) => { tags[t] = Number(v) },
    tagDriven: (t) => driven.has(t),
    approach: (c, w, s) => (c < w ? Math.min(w, c + s) : Math.max(w, c - s)),
    report: (k, v) => { report[k] = v },
    display: (k, v) => { display[k] = v },
    used: () => { const u = usedFlag; usedFlag = false; return u },
    use: () => { usedFlag = true },
    setSubPose: () => {},
  }
  return ctx
}

function step(spec, ctx) {
  ctx.simTime += ctx.dt
  spec.step(ctx)
  // a behavior must only write the joints and lamps it declared
  for (const k of Object.keys(ctx.joints)) if (spec.joints && !spec.joints.includes(k)) throw new Error('undeclared joint ' + k)
  for (const k of Object.keys(ctx.lamps)) if (spec.lamps && !spec.lamps.includes(k)) throw new Error('undeclared lamp ' + k)
}

module.exports = { load, defaults, makeCtx, step }
