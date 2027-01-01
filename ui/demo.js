'use strict'
// A made-up plant for the picture book, where no sfandrei runs. It answers in place of `sfandrei panel` with the same
// JSON, so the two pages are the real ones. The panel never serves this file. Everything here is invented: three sites,
// a load that goes up and down, an operator who answers if you do not, and now and then a ghost.
;(() => {
  const NAMES = ['north', 'south', 'east'], MIDDLE = [386, 402, 292], SWING = [26, 22, 24], LIMIT = 400, SLOW = 74000
  const born = Date.now() - 90000, moves = [], events = [], answers = [], later = []
  let n = 0, ghosts = 0
  const kw = (i, t) => MIDDLE[i] + SWING[i] * Math.sin((t - born) / SLOW * 2 * Math.PI + i * 1.9) + 2 * Math.sin(t / 900 + i)
  const son = up => ({ on: true, life: 1, died: '', born: Date.now() - up })
  const sons = { watch: son(90000), act: son(90000), desk: son(90000) }
  const desk = { limit: 128, waiting: 0, served: 41, away: 0 }, count = { readings: 1080, said: 120, crashes: 0, restarts: 0, orders: 2 }
  const sites = NAMES.map((name, i) => ({ name, i, now: { run: '', kw: 0, stage: '', ask: '', since: 0, by: '' }, changed: 0, steps: [], past: Array.from({ length: 2 + (i < 2) }, (_, k) => ({ run: `${name}-${498998 - k}`, kw: k === 1 && i % 2 ? 0 : [21, 24, 45][k], stage: k === 1 && i % 2 ? 'called off' : 'settled', by: ['ana', 'ben'][(k + i) % 2], at: Date.now() - (k + 1) * 86400000 + i * 2400000 })), need: 0, slot: 499000, quiet: Date.now() + 2500 + i * 9000, ledger: { calls: 2 - (i > 1), refusals: i % 2, kw: [66, 71, 24][i], last: '' }, f: null, why: null }))
  const at = (ms, act) => { later.push([Date.now() + ms, act]); later.sort((a, b) => a[0] - b[0]) }
  const went = (kind, site, text) => { moves.push({ n: ++n, t: Date.now(), kind, site, text }); if (moves.length > 400) moves.shift() }
  const tell = (site, text) => { events.unshift({ t: Date.now(), site, text }); events.length = Math.min(events.length, 60) }

  function forecast(s) {
    const mid = Math.round(kw(s.i, Date.now()) + 6), low = mid - 38 + s.i * 3, high = mid + 27
    if (s.f && s.f.mid === mid) return
    s.f = { hour: 18, low, mid, high, limit: LIMIT, silent: [] }
    s.why = { mid, now: mid - 6, usual: 0, hour: 9, weekday: -1, temperature: -1, cloud: -1 }
    count.said++; went('forecast', s.name, `${low} to ${high} kW next hour`)
    const need = Math.max(0, high - LIMIT)
    if ((need > 0) !== (s.need > 0)) { went('need', s.name, need ? `${need} kW too much` : 'nothing is missing') }
    s.need = need
  }
  function step(s, name, state) {
    const old = s.steps.find(x => x.name === name), t = Date.now()
    if (old) { old.state = state; if (state === 'done' || state === 'settled') old.ended = t } else s.steps.push({ name, state, began: t, ended: state === 'done' ? t + 1 : 0 })
  }
  function turn(s, stage, question = '') {
    s.now = { ...s.now, stage, ask: question, since: stage === 'in doubt' ? Date.now() * 1000 : 0 }; s.changed = Date.now()
    const text = `${stage}, ${s.now.kw} kW${s.now.by && `. ${s.now.by} said ${stage === 'called off' ? 'no' : 'yes'}`}`
    went('activation', s.name, text); tell(s.name, text)
  }
  function begin(s) {
    s.slot++; s.steps = []; s.now = { run: `${s.name}-${s.slot}`, kw: s.need, stage: '', ask: '', since: 0, by: '' }
    step(s, 'need', 'done')
    at(500, () => { step(s, 'reserve', 'done'); went('reservation', s.name, `${s.now.kw} kW held`) })
    at(1100, () => { step(s, 'approval', 'awaiting'); turn(s, 'asking', `Take ${s.now.kw} kW from the battery?`); const run = s.now.run; at(16000, () => { if (s.now.run === run && s.now.stage === 'asking' && !busy(s)) say(s, 'yes', false) }) })
  }
  const busy = s => answers.some(a => a.site === s.name && a.state === 'sending')
  // `mine` is an answer from this page. Otherwise ben gave it.
  function say(s, word, mine) {
    const who = mine ? 'ana' : 'ben'
    if (!mine) desk.served++
    if (word === 'yes' || word === 'no') s.now = { ...s.now, by: who }
    if (word === 'yes') { went('approval', s.name, `${who} says yes`); step(s, 'approval', 'done'); at(600, () => order(s)) }
    if (word === 'no') { went('approval', s.name, `${who} says no`); step(s, 'approval', 'done'); at(700, () => { went('reservation', s.name, `${s.now.kw} kW released`); turn(s, 'called off'); finish(s, false) }) }
    if (word === 'happened' || word === 'nothing') { went('verdict', s.name, `${who} says ${word === 'happened' ? 'it happened' : 'it did not happen'}`); step(s, 'discharge', 'done'); if (word === 'happened') at(900, () => settle(s)); else at(600, () => order(s, true)) }
  }
  function order(s, again) {
    count.orders++; step(s, 'discharge', 'started'); went('discharge', s.name, `discharge ${s.now.kw} kW`)
    // Every third order a ghost takes act before it has written that the order is out.
    if (!again && ++ghosts % 3 === 2) { at(350, () => die('act', 'signal 9', () => turn(s, 'in doubt', 'Did the battery get the order?'))); at(9000, () => { if (s.now.stage === 'in doubt') report(s) }); return }
    step(s, 'discharge', 'done'); at(300, () => turn(s, 'discharging')); at(3200, () => report(s))
  }
  function report(s) { went('battery', s.name, `gave ${s.now.kw} kW`); step(s, 'discharge', 'done'); at(1000, () => settle(s)) }
  function settle(s) { step(s, 'settle', 'done'); went('reservation', s.name, `${s.now.kw} kW settled`); turn(s, 'settled'); finish(s, true) }
  function finish(s, called) {
    const l = s.ledger
    s.ledger = { calls: l.calls + called, refusals: l.refusals + !called, kw: l.kw + (called ? s.now.kw : 0), last: s.now.run }
    s.past = [{ run: s.now.run, kw: called ? s.now.kw : 0, stage: called ? 'settled' : 'called off', by: s.now.by, at: Date.now() }, ...s.past]
    at(800, () => went('ledger', s.name, `${s.ledger.calls} ${s.ledger.calls === 1 ? 'call' : 'calls'}, ${s.ledger.kw} kW in all`)); s.quiet = Date.now() + 24000
  }
  function die(name, cause, then) {
    const x = sons[name]
    if (!x.on) return
    x.on = false; went('offline', '', name); tell('', `${name} is gone`)
    at(1800, () => { Object.assign(x, { on: true, life: x.life + 1, died: cause, born: Date.now() }); went('online', '', name); tell('', `${name} is back`); then?.() })
  }
  // A crowd at the desk: the questions beyond the places are sent away at once.
  function crowd() {
    const come = 60, room = desk.limit - 8
    desk.waiting = room; desk.away += come - room
    at(1200, () => { desk.waiting = 0; desk.served += room })
    at(40000, crowd)
  }
  at(23000, crowd)
  at(52000, function hung() { die('watch', 'it hung'); at(150000, hung) })

  for (const s of sites) forecast(s)
  let beat = 0
  setInterval(() => {
    while (later.length && later[0][0] <= Date.now()) later.shift()[1]()
    beat++
    if (beat % 10 === 0) for (const s of sites) { count.readings += 12; went('load', s.name, `${Math.round(kw(s.i, Date.now()))} kW`); if (beat % 40 === s.i * 10) went('temperature', s.name, '4 °C') }
    if (beat % 40 === 20 && sons.watch.on) sites.forEach((s, k) => at(k * 260, () => forecast(s)))
    if (beat % 80 === 0) desk.served++
    for (const s of sites) if (s.need && Date.now() > s.quiet && sons.act.on) { s.quiet = Infinity; begin(s) }
  }, 100)

  const lives = x => ({ life: x.life, died: x.died, up: Math.round((Date.now() - x.born) / 1000) })
  const page = points => ({
    watch: sons.watch.on ? 'online' : 'offline', act: sons.act.on ? 'online' : 'offline', desk: sons.desk.on ? 'online' : 'offline', mqtt: true, room: '', you: 'ana',
    sites: sites.map(s => ({
      name: s.name, load: Math.round(kw(s.i, Date.now()) * 1000), temperature: 4500, cloud: 400, age: Date.now() % 250, forecast: s.f, now: s.now, since: s.changed ? Date.now() - s.changed : 0,
      points: points ? Array.from({ length: 300 }, (_, k) => ({ ago: (299 - k) * 2000, load: Math.round(kw(s.i, Date.now() - (299 - k) * 2000) * 1000) })) : [],
    })),
    events: events.map(e => ({ ago: Date.now() - e.t, site: e.site, text: e.text })), answers,
  })
  const flow = after => ({
    page: page(false), last: n, moves: moves.filter(m => m.n > after).map(m => ({ n: m.n, ago: Date.now() - m.t, kind: m.kind, site: m.site, text: m.text })),
    watch: sons.watch.on ? { lives: lives(sons.watch), readings: count.readings, said: count.said, crashes: count.crashes, restarts: count.restarts, stuck: [], haunted: true } : null,
    act: sons.act.on ? { lives: lives(sons.act), open: sites.filter(s => ['asking', 'discharging', 'in doubt'].includes(s.now.stage)).length, orders: count.orders, look: 640 } : null,
    desk: { lives: lives(sons.desk), room: true, mode: 'normal', limit: desk.limit, waiting: desk.waiting, served: desk.served, shed_answers: 0, shed_questions: desk.away },
    depths: sites.map(s => ({ why: s.why, chronicle: s.steps.length ? { run: s.now.run, steps: s.steps } : null, ledger: s.ledger, past: s.past })),
  })
  function wish(w) {
    const s = sites.find(x => x.name === w.site), a = { id: w.id, site: w.site, run: w.run, since: w.since, state: 'sending', why: '' }
    answers.push(a); went('wish', w.site, w.word)
    at(500, () => {
      const stage = { yes: 'asking', no: 'asking', happened: 'in doubt', nothing: 'in doubt' }[w.word], away = w.word === 'yes' || w.word === 'no' ? !sons.act.on : !stage && !sons.watch.on
      if (away || (stage && s.now.stage !== stage)) { a.state = 'refused'; a.why = away ? 'it is away, say it again later' : 'nobody asks that now' }
      else {
        a.state = 'ok'; desk.served++
        if (stage) say(s, w.word, true)
        if (w.word === 'restart') { went('restart', s.name, 'start over'); count.restarts++; tell(s.name, 'its actor starts over') }
        if (w.word === 'crash') { count.crashes++; tell(s.name, 'its actor crashed, and leikari started it over') }
        if (w.word === 'trap') at(400, () => die('watch', 'a trap'))
        if (w.word === 'hang' || w.word === 'stall') at(2500, () => die('watch', 'it hung'))
      }
      went(a.state, s.name, a.why ? `${w.word}: ${a.why}` : w.word)
    })
  }
  // No trees here, only a curve that looks like what they say: a peak at noon, and more when it is cold or grey.
  function dayAhead(path) {
    const [i, warm, cloud] = path.match(/-?\d+/g).map(Number), s = sites[i], f = s.f
    const guess = (h, t, c) => 80 * Math.sin((h - 6) / 24 * 2 * Math.PI) - 3 * t + .3 * c, off = f.mid - guess(f.hour, 4.5, 40)
    const hours = Array.from({ length: 24 }, (_, k) => {
      const h = (f.hour + k) % 24, mid = Math.round(guess(h, warm, cloud) + off), wide = 24 + Math.abs(warm - 8) * .5
      return { hour: h, weekday: 0, low: Math.round(mid - wide), mid, high: Math.round(mid + wide), need: mid + wide - LIMIT < 5 ? 0 : Math.round(mid + wide - LIMIT), usual: Math.round(guess(h, 4.5, 40) + off + 26) }
    })
    return { site: s.name, limit: LIMIT, battery: 100, hours }
  }
  const answer = (status, body) => ({ ok: status < 300, status, json: async () => structuredClone(body) })
  window.demo = async (path, options = {}) => {
    if (path === '/api/state') return answer(200, page(true))
    if (path.startsWith('/api/flow')) return answer(200, flow(+path.split('=')[1] || 0))
    if (path.startsWith('/api/day')) return answer(200, dayAhead(path))
    wish(JSON.parse(options.body)); return answer(202, {})
  }
  addEventListener('DOMContentLoaded', () => {
    const p = document.createElement('p'), a = document.createElement('a')
    p.className = 'made-up'; a.href = '../'; a.textContent = 'Back to the picture book'
    p.append('Simulated: no plant and no server is behind this page. With sfandrei it is live. ', a)
    document.querySelector('header').after(p)
    const sub = document.getElementById('sub')
    if (sub.textContent.startsWith('Each shape')) sub.textContent = 'Each shape that moves is a message on its way to one listener. With a real plant they are the real ones.'
  })
})()
