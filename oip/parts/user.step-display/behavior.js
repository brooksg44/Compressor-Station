// Step Display - a panel readout that shows the NAME of a sequence step instead of its number.
// The names come from the 'states' param, "0=STOPPED;1=PRELUBE;...", which tools/build_project.py writes from the
// VAR CONSTANT block of nautilus/lib/unit_sequencer.st, so the panel always matches the PLC's own step constants.
let cacheKey = null, cacheMap = {}
function names(states) {
  if (states !== cacheKey) {
    cacheKey = states
    cacheMap = {}
    for (const pair of String(states || '').split(';')) {
      const i = pair.indexOf('=')
      if (i > 0) cacheMap[pair.slice(0, i).trim()] = pair.slice(i + 1).trim()
    }
  }
  return cacheMap
}
definePart({
  params: {
    states: { type: 'string', default: '0=STOPPED', label: 'Step names', desc: 'number=NAME pairs separated by ;' },
    tag: { type: 'tag', dir: 'in', stType: 'INT', default: '', label: 'Step tag (the number decoded)', group: 'Comms',
      desc: 'The program output holding the step number.' },
  },
  step(ctx) {
    const v = ctx.params.tag ? Math.round(ctx.readNumber(ctx.params.tag)) : 0
    const n = names(ctx.params.states)[String(v)]
    ctx.display('value', n !== undefined ? n : 'STEP ' + v + ' ?')
  },
})
