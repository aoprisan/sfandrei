'use strict'
// The plant as a map, and every message as a shape that travels from whoever sent it to whoever listens. Twice a second
// it asks `sfandrei panel` for what went by. Nothing here is made up: no message, no movement. Everything from the
// network goes in as text, never as markup.
const EVERY = 500
// A message is drawn this long after it was sent, so that those of one answer do not all start at once.
const LATE = 900
const STEPS = ['need', 'reserve', 'approval', 'discharge', 'settle']
const KIND = {
  load: 0, temperature: 0, cloud: 0, forecast: 1, need: 1, approval: 2, verdict: 2, discharge: 2, restart: 2, haunt: 2, wish: 2, questions: 2,
  reservation: 3, activation: 3, battery: 3, ledger: 3, ok: 3, refused: 4, unknown: 4, offline: 4, online: 3, crowd: 4,
}
const calm = matchMedia('(prefers-reduced-motion: reduce)')
const map = $('map'), dots = $('dots').getContext('2d'), wires = $('wires').getContext('2d')

let flow = null, page = null, lost = '', last = 0, picked = null, paused = false, own = 0
let before = {}, tape = []
const flying = [], pending = []

const make = (tag, className, ...inside) => { const el = document.createElement(tag); if (className) el.className = className; el.append(...inside); return el }
const icon = (kind, name = `s${kind}`) => {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg'), use = document.createElementNS('http://www.w3.org/2000/svg', 'use')
  svg.setAttribute('class', `k${kind}`); svg.setAttribute('aria-hidden', 'true'); use.setAttribute('href', `#${name}`); svg.append(use)
  return svg
}
const button = (text, act, className = 'other') => { const b = make('button', className, text); b.type = 'button'; b.addEventListener('click', act); return b }
const span = s => s < 90 ? `${s} s` : s < 5400 ? `${Math.round(s / 60)} min` : `${Math.round(s / 3600)} h`
const clock = t => t.toLocaleTimeString('en-GB')
// Changes what is inside only if it is different, so that a click or the focus never gets lost.
const remember = new WeakMap()
function fill(el, what, build) {
  const key = JSON.stringify(what)
  if (remember.get(el) === key) return
  remember.set(el, key); el.replaceChildren(...build())
  replot = true
}

// Where things are. Every element with `data-at` is a place, and a way is a list of places and lanes of the river.
let places = {}, river = null, narrow = false, size = [0, 0], replot = true
const LANE = 24
function survey() {
  const base = map.getBoundingClientRect(), ratio = devicePixelRatio || 1
  narrow = matchMedia('(max-width:1080px)').matches
  places = {}
  for (const el of map.querySelectorAll('[data-at]')) {
    const r = el.getBoundingClientRect(), box = el.closest('.actors,.runs')?.getBoundingClientRect()
    let y = r.top + r.height / 2
    // One that is scrolled away stands at the edge of its list.
    if (box) y = Math.max(box.top + 4, Math.min(box.bottom - 4, y))
    places[el.dataset.at] = [r.left - base.left + r.width / 2, y - base.top]
  }
  const r = $('river').getBoundingClientRect()
  river = { x: r.left - base.left, y: r.top - base.top, w: r.width }
  if (size[0] !== base.width || size[1] !== base.height) {
    size = [base.width, base.height]
    for (const c of [$('dots'), $('wires')]) { c.width = Math.round(base.width * ratio); c.height = Math.round(base.height * ratio); c.getContext('2d').setTransform(ratio, 0, 0, ratio, 0, 0) }
  }
  drawWires()
}

function points(way) {
  const out = []
  // There is no way through the cards that lie between the father and a son.
  if (narrow && way[0].startsWith('life:')) return null
  for (const [i, stop] of way.entries()) {
    if (typeof stop === 'number') {
      const a = places[way[i - 1]], b = places[way[i + 1]]
      if (!a || !b) return null
      // A little to the side for each lane, so that two on the same way do not cover each other.
      const off = (stop - 1.5) * 6
      if (narrow) { const x = river.x + river.w / 2 + (stop - 1.5) * river.w / 4.6; out.push([x, a[1] + off / 2], [x, b[1] + off / 2]) }
      else { const y = river.y + 8 + LANE * (stop + .5); out.push([a[0] + off, y], [b[0] + off, y]) }
    } else {
      const p = places[stop]
      if (!p) return null
      const side = [way[i - 1], way[i + 1]].find(s => typeof s === 'number')
      const off = side === undefined ? 0 : (side - 1.5) * 6
      out.push(way.length === 2 && way[0].startsWith('life:') ? [places[way[0]][0], p[1]] : narrow ? [p[0], p[1] + off / 2] : [p[0] + off, p[1]])
    }
  }
  return out
}
function measure(list) {
  const at = [0]
  for (let i = 1; i < list.length; i++) at.push(at[i - 1] + Math.hypot(list[i][0] - list[i - 1][0], list[i][1] - list[i - 1][1]))
  return at
}
function spot(list, at, d) {
  let i = 1
  while (i < at.length - 1 && at[i] < d) i++
  const f = at[i] === at[i - 1] ? 1 : Math.min(1, (d - at[i - 1]) / (at[i] - at[i - 1]))
  return [list[i - 1][0] + (list[i][0] - list[i - 1][0]) * f, list[i - 1][1] + (list[i][1] - list[i - 1][1]) * f]
}

// Who sends what to whom. Two ways are two listeners.
const site = name => ({ load: `load:${name}`, battery: `battery:${name}`, grid: `grid:${name}`, actor: `actor:${name}`, step: s => `step:${name}:${s}` })
function ways(m) {
  const s = site(m.site)
  switch (m.kind) {
    case 'load': case 'temperature': case 'cloud': return [[s.load, 0, 'port:watch', 'window', s.actor]]
    case 'forecast': return [[s.actor, 'model', 'changes', 'port:watch', 1, 'port:you']]
    case 'need': return [[s.actor, 'changes', 'port:watch', 1, 'port:act', s.step('need')]]
    case 'reservation': return [[s.step('reserve'), 'port:act', 3, s.grid]]
    case 'activation': return [[s.step('approval'), 'port:act', 3, 'port:desk', 'door'], [s.step('approval'), 'port:act', 3, 'port:you', 'you']]
    case 'discharge': return [[s.step('discharge'), 'port:act', 2, s.battery]]
    case 'battery': return [[s.battery, 3, 'port:act', s.step('settle')]]
    case 'ledger': return [[s.step('settle'), 'port:act', 3, 'port:you']]
    case 'approval': return [['door', 'port:desk', 2, 'port:act', s.step('approval')]]
    case 'verdict': return [['door', 'port:desk', 2, 'port:act', s.step('discharge')]]
    case 'restart': case 'haunt': return [['door', 'port:desk', 2, 'port:watch', s.actor]]
    case 'wish': return [['you', 'nats', 'door']]
    case 'questions': return [['nats', 'door']]
    case 'crowd': return [['door', 'nats']]
    case 'ok': case 'refused': case 'unknown': return [['door', 'nats', 'you']]
    case 'offline': return [[`life:${m.text}`, `heart:${m.text}`]]
    case 'online': return [[`life:${m.text}`, `heart:${m.text}`]]
  }
  return []
}

let ink = []
function colours() {
  ink = ['k0', 'k1', 'k2', 'k3', 'k4'].map(c => getComputedStyle(map.querySelector(`.${c}`) || document.querySelector(`.${c}`)).color)
  const style = getComputedStyle(document.body), probe = make('i'); probe.style.color = 'var(--wire)'; map.append(probe)
  ink.wire = getComputedStyle(probe).color; probe.style.color = 'var(--card)'; ink.card = getComputedStyle(probe).color; probe.remove()
  ink.text = style.color; ink.font = `600 13px ${style.fontFamily}`
  replot = true
}

function trace(c, list) {
  c.beginPath(); c.moveTo(...list[0])
  for (let i = 1; i < list.length - 1; i++) {
    const [a, b, d] = [list[i - 1], list[i], list[i + 1]]
    const r = Math.min(12, Math.hypot(b[0] - a[0], b[1] - a[1]) / 2, Math.hypot(d[0] - b[0], d[1] - b[1]) / 2)
    c.arcTo(b[0], b[1], d[0], d[1], r)
  }
  c.lineTo(...list.at(-1))
}
function drawWires() {
  wires.clearRect(0, 0, ...size)
  wires.strokeStyle = ink.wire; wires.lineWidth = 1.5
  const kinds = ['load', 'forecast', 'need', 'reservation', 'activation', 'discharge', 'battery', 'approval', 'restart']
  const all = page ? page.sites.flatMap(s => kinds.flatMap(kind => ways({ kind, site: s.name }))) : []
  all.push(['you', 'nats', 'door'])
  for (const son of ['watch', 'act', 'desk']) all.push([`life:${son}`, `heart:${son}`])
  const seen = new Set()
  for (const way of all) {
    const list = points(way), key = JSON.stringify(list)
    if (!list || seen.has(key)) continue
    seen.add(key); trace(wires, list); wires.stroke()
  }
}

function shape(c, kind, x, y, r) {
  c.beginPath()
  if (kind === 0) c.arc(x, y, r, 0, 7)
  else if (kind === 1) { c.moveTo(x, y - r * 1.25); c.lineTo(x + r * 1.25, y); c.lineTo(x, y + r * 1.25); c.lineTo(x - r * 1.25, y); c.closePath() }
  else if (kind === 2) c.rect(x - r * .95, y - r * .95, r * 1.9, r * 1.9)
  else if (kind === 3) { c.moveTo(x, y - r * 1.2); c.lineTo(x + r * 1.2, y + r); c.lineTo(x - r * 1.2, y + r); c.closePath() }
  else { for (const [i, [a, b]] of [[-1, -.5], [-.5, -1], [0, -.45], [.5, -1], [1, -.5], [.45, 0], [1, .5], [.5, 1], [0, .45], [-.5, 1], [-1, .5], [-.45, 0]].entries()) c[i ? 'lineTo' : 'moveTo'](x + a * r * 1.2, y + b * r * 1.2); c.closePath() }
}

function launch(m) {
  const kind = KIND[m.kind]
  if (kind === undefined) return
  for (const way of ways(m)) {
    if (flying.length > 260) return
    const words = m.kind === 'offline' ? `${m.text} is dead` : m.kind === 'online' ? `${m.text} lives` : kind && m.text && !['ledger', 'questions'].includes(m.kind) ? (m.site ? `${m.site}: ${m.text}` : m.text) : ''
    flying.push({ way, kind, words: words.length > 44 ? `${words.slice(0, 43)}…` : words, start: m.start, end: way.at(-1) })
  }
}
// The place where something arrives lights up for a moment.
function arrive(name, kind) {
  const el = map.querySelector(`[data-at="${CSS.escape(name)}"]`)
  if (el) el.animate([{ outline: `3px solid ${ink[kind]}`, outlineOffset: '0px' }, { outline: '3px solid transparent', outlineOffset: calm.matches ? '0px' : '5px' }], { duration: 700 })
}

function frame(now) {
  requestAnimationFrame(frame)
  if (replot) { replot = false; survey() }
  while (pending.length && pending[0].start <= now) { const m = pending.shift(); if (!paused) launch(m) }
  if (!flying.length && !frame.dirty) return
  dots.clearRect(0, 0, ...size)
  frame.dirty = flying.length > 0
  const labels = []
  for (let i = flying.length - 1; i >= 0; i--) {
    const f = flying[i], list = points(f.way)
    if (!list) { flying.splice(i, 1); continue }
    const at = measure(list), long = at.at(-1)
    const lasts = calm.matches ? 1600 : Math.max(700, Math.min(2800, long * 2.4)), t = (now - f.start) / lasts
    if (t >= 1) { flying.splice(i, 1); arrive(f.end, f.kind); continue }
    dots.fillStyle = dots.strokeStyle = ink[f.kind]
    if (calm.matches) {
      // Without movement the whole way lights up and fades.
      // Readings come all the time, so theirs stays faint.
      dots.globalAlpha = Math.max(0, 1 - t) * (f.kind ? 1 : .35); dots.lineWidth = 3; trace(dots, list); dots.stroke()
      shape(dots, f.kind, ...list.at(-1), 7); dots.fill(); dots.globalAlpha = 1
      continue
    }
    const d = long * (t < .5 ? 2 * t * t : 1 - (2 - 2 * t) ** 2 / 2), r = f.kind ? 7 : 4.5
    for (let k = 6; k > 0; k--) { const [x, y] = spot(list, at, Math.max(0, d - k * 7)); dots.globalAlpha = .34 - k * .05; dots.beginPath(); dots.arc(x, y, r * (1 - k * .09), 0, 7); dots.fill() }
    dots.globalAlpha = 1
    const [x, y] = spot(list, at, d)
    shape(dots, f.kind, x, y, r); dots.fill()
    dots.strokeStyle = ink.card; dots.lineWidth = 1.5; dots.stroke()
    if (f.words) labels.push([f.words, x, y])
  }
  // Words last, so that no shape covers them, and never two on top of each other.
  dots.font = ink.font; dots.textBaseline = 'middle'
  const taken = []
  for (const [text, x, y] of labels) {
    const w = dots.measureText(text).width + 14, left = Math.max(2, Math.min(size[0] - w - 2, x + 13)), top = y - 11
    if (taken.some(([a, b, c]) => left < a + c && a < left + w && Math.abs(top - b) < 23)) continue
    taken.push([left, top, w])
    dots.fillStyle = ink.text; dots.beginPath(); dots.roundRect(left, top, w, 22, 6); dots.fill()
    dots.fillStyle = ink.card; dots.fillText(text, left + 7, y + .5)
  }
}

// The cards.
const LIBRARY = {
  father: ['The father', 'draculea starts watch, act and desk as processes of their own. Each has to say often enough that it is alive. A son that dies or hangs is ended and gets another life, after a wait that doubles. Five deaths in a minute are too many, and then all of it ends.'],
  watch: ['watch', 'skeyti brings the readings. kvisl makes one average of each window and finds the meter that fell silent. leikari gives each site an actor of its own, so a crash touches nobody else. transilvania runs the trees that XGBoost trained, and kvisl lets only changes out.'],
  act: ['act', 'strigoi writes down every step before and after it is done. So a killed act goes on where it was, a reservation is made once, and an order that may or may not have gone out is never sent again without a person or the battery saying so.'],
  desk: ['desk', 'vircolac takes the requests of operators from NATS. pricolici lets only so many wait: fewer when the plant is slow, more when it is well. A quarter of the places is for answers, so a crowd of questions cannot keep a yes out.'],
  you: ['You', 'This page hears the plant over MQTT with an account that may only listen. What you say goes over NATS to the desk, as from everybody else.'],
  river: ['MQTT', 'Every message of the plant goes through one server, spoken to by skeyti in version 5, so that a forbidden message is said to be forbidden. Most topics hold a state that is kept for whoever comes later. An order to a battery is the exception: it is never kept.'],
}
const pick = name => { picked = name; render() }
for (const b of map.querySelectorAll('[data-node] h2 button')) b.addEventListener('click', () => pick(b.closest('[data-node]').dataset.node))

function sons() {
  const v = { watch: flow.watch, act: flow.act, desk: flow.desk }
  fill($('lives'), 'once', () => Object.keys(v).map(n => { const li = make('li', '', make('b'), ' ', make('span')); li.dataset.at = `life:${n}`; return li }))
  for (const [i, n] of Object.keys(v).entries()) {
    const card = $(n), is = page[n], lives = v[n]?.lives, p = card.querySelector('.pulse'), li = $('lives').children[i]
    p.dataset.at = `heart:${n}`
    card.classList.toggle('gone', is === 'offline')
    put(p.lastElementChild, is === 'offline' ? 'dead' : !lives ? is === 'online' ? 'alive' : 'unknown' : `up ${span(lives.up)}`)
    put(li.firstElementChild, lives ? `${n}, life ${lives.life}` : n)
    put(li.lastElementChild, is === 'offline' ? 'is dead' : lives ? lives.life > 1 ? `last death: ${lives.died || 'unknown'}` : 'never died' : '')
    const old = before[n]
    if (lives && old && old.up !== lives.up && !calm.matches) p.firstElementChild.animate([{ transform: 'scale(1)' }, { transform: 'scale(1.45)' }, { transform: 'scale(1)' }], { duration: 420 })
    if (lives) before[n] = lives
  }
}

function watch() {
  const stuck = flow.watch?.stuck ?? []
  fill($('actors'), page.sites.map(s => [s.name, stuck.includes(s.name)]), () => page.sites.map(s => {
    const bad = stuck.includes(s.name), li = make('li', bad ? 'bad' : '', make('b', '', s.name), make('span', '', bad ? 'stuck' : ''))
    li.dataset.at = `actor:${s.name}`
    return li
  }))
  for (const [i, s] of page.sites.entries()) { const li = $('actors').children[i]; if (!stuck.includes(s.name)) put(li.lastElementChild, s.forecast ? `${s.forecast.mid} kW` : '') }
}

const stateOf = (i, step) => {
  const c = flow.depths[i]?.chronicle, now = page.sites[i].now
  // The chronicle of an older run says nothing about this one.
  return c && c.run === now.run ? c.steps.find(s => s.name === step)?.state ?? '' : ''
}
function act() {
  fill($('runs'), page.sites.map(s => s.name), () => page.sites.map(s => {
    const steps = STEPS.map(step => { const li = make('li', '', { approval: 'ask', discharge: 'order' }[step] ?? step); li.dataset.at = `step:${s.name}:${step}`; return li })
    return make('div', 'run', make('p', '', make('b', '', s.name), make('span')), make('ol', '', ...steps))
  }))
  for (const [i, s] of page.sites.entries()) {
    const run = $('runs').children[i]
    put(run.querySelector('span'), s.now.stage ? `${s.now.stage}${s.now.kw ? `, ${s.now.kw} kW` : ''}` : 'quiet')
    for (const [k, li] of [...run.querySelectorAll('li')].entries()) { const is = stateOf(i, STEPS[k]); if (li.className !== is) li.className = is }
  }
}

function desk() {
  const d = flow.desk
  put($('mode'), d ? { normal: 'all is well', degraded: 'is careful', shedding: 'sends people away' }[d.mode] ?? d.mode : '')
  if (!d) { put($('crowd'), 'No word from the desk'); return }
  // Sixteen marks for all places, however many there are.
  const taken = Math.min(16, Math.ceil(d.waiting / Math.max(1, d.limit) * 16))
  fill($('places'), taken, () => Array.from({ length: 16 }, (_, i) => make('i', i < taken ? 'taken' : i >= 12 ? 'kept' : '')))
  put($('crowd'), `${d.waiting} wait, ${d.limit} places. ${d.served} served, ${d.shed_questions + d.shed_answers} sent away`)
}

function you() {
  const open = page.sites.filter(s => WORDS[s.now.stage])
  $('you').classList.toggle('wants', open.length > 0)
  const mine = s => page.answers.filter(a => a.run === s.now.run && a.since === s.now.since).at(-1)
  const shut = !!page.room || !!lost
  fill($('questions'), [open.map(s => [s.name, s.now, mine(s)]), shut], () => open.length ? open.map(s => {
    const buttons = WORDS[s.now.stage].map((w, i) => { const b = button(w.label(s), () => sure(page.sites.find(x => x.name === s.name), w), i ? 'other' : 'main'); b.disabled = shut || mine(s)?.state === 'sending'; return b })
    const a = mine(s), came = a ? { sending: 'Sending your answer…', ok: 'Passed on.', refused: `Refused: ${a.why}.`, unknown: `Nobody knows whether it arrived: ${a.why}.` }[a.state] : ''
    return make('div', 'question', make('p', '', `${s.name}: ${stage(s).text}`), make('div', 'buttons', ...buttons), ...(came ? [make('p', 'small', came)] : []))
  }) : [make('p', 'calm', page.room ? `You can only look: ${page.room}.` : 'Nothing to answer. When a site is about to go over its limit, the question comes here.')])
}

function plants() {
  fill($('plants'), page.sites.map(s => s.name), () => page.sites.map(s => {
    const tap = (at, text) => { const p = make('p', 'port', text); p.dataset.at = `${at}:${s.name}`; return p }
    const el = make('article', 'plant', make('div', 'taps', tap('load', 'meters'), tap('battery', 'battery'), tap('grid', 'grid')),
      make('div', 'now', make('h2', '', button(s.name, () => pick(`site:${s.name}`), '')), make('p', '', make('b'), ' kW')),
      make('div', 'meter', make('i', 'is'), make('i', 'will'), make('i', 'limit')), make('div', 'foot', make('p', 'chip'), make('p', 'says')))
    el.dataset.node = `site:${s.name}`
    return el
  }))
  for (const [i, s] of page.sites.entries()) {
    const el = $('plants').children[i], q = x => el.querySelector(x), f = s.forecast, load = s.load === null ? null : s.load / 1000, st = stage(s), l = flow.depths[i]?.ledger
    put(q('.now b'), load === null ? '–' : String(Math.round(load)))
    const top = Math.max(f ? f.limit * 1.25 : 0, f ? f.high : 0, load ?? 0, 1), pc = v => `${Math.max(0, v / top * 100).toFixed(2)}%`
    q('.is').style.width = pc(load ?? 0)
    q('.will').hidden = q('.limit').hidden = !f
    if (f) { q('.will').style.left = pc(f.low); q('.will').style.width = pc(f.high - f.low); q('.limit').style.left = pc(f.limit) }
    q('.meter').title = f ? `Now ${Math.round(load ?? 0)} kW. Next hour ${f.low} to ${f.high} kW. Limit ${f.limit} kW` : ''
    put(q('.chip'), st.chip); q('.chip').className = `chip ${st.kind}`
    put(q('.says'), s.load !== null && s.age > OLD ? `silent, ${ago(s.age)}` : l ? `battery: ${l.calls} ${l.calls === 1 ? 'call' : 'calls'}, ${l.kw} kW` : f ? `limit ${f.limit} kW` : '')
  }
}

const facts = pairs => { const dl = make('dl', 'facts'); for (const [k, v] of pairs) dl.append(make('div', '', make('dt', '', k), make('dd', '', String(v)))); return dl }
function closer() {
  const named = picked?.startsWith('site:') ? picked.slice(5) : null, i = page.sites.findIndex(s => s.name === named)
  if (!picked || (named !== null && i < 0)) picked = page.sites.length ? `site:${page.sites[0].name}` : 'father'
  for (const el of map.querySelectorAll('[data-node]')) el.classList.toggle('picked', el.dataset.node === picked)
  const body = $('closer-body')
  if (picked.startsWith('site:')) { if (i >= 0) return closerSite(page.sites[i], flow.depths[i] ?? {}, body); return closer() }
  const [title, does] = LIBRARY[picked]
  put($('closer-title'), title); put($('closer-does'), does)
  const { watch: w, act: a, desk: d } = flow, lives = v => v ? [['Life', v.lives.life], ['Up', span(v.lives.up)], ['Last death', v.lives.died || 'none']] : []
  const rows = {
    father: [['watch', w], ['act', a], ['desk', d]].map(([n, v]) => [n, page[n] === 'offline' ? 'dead' : v ? `life ${v.lives.life}` : 'unknown']),
    watch: w ? [...lives(w), ['Readings', w.readings], ['Messages sent', w.said], ['Actors crashed', w.crashes], ['Started over by you', w.restarts]] : [],
    act: a ? [...lives(a), ['Open runs', a.open], ['Orders sent', a.orders], ['Last look at the journal', a.look < 1000 ? `${a.look} µs` : `${(a.look / 1000).toFixed(1)} ms`]] : [],
    desk: d ? [...lives(d), ['Places', d.limit], ['Waiting', d.waiting], ['Served', d.served], ['Questions sent away', d.shed_questions], ['Answers sent away', d.shed_answers]] : [],
    you: [['Line to the desk', page.room ? 'closed' : 'open']],
    river: [['Server', page.mqtt ? 'there' : 'away'], ['Messages seen here', flow.last]],
  }[picked]
  fill(body, [picked, rows], () => [facts(rows)])
}
function closerSite(s, depth, body) {
  put($('closer-title'), s.name)
  const f = s.forecast
  put($('closer-does'), f ? `Forecast for ${hour(f.hour)}: ${f.low} to ${f.high} kW, likely ${f.mid}. The limit is ${f.limit} kW.` : 'No forecast yet.')
  const w = depth.why, c = depth.chronicle, l = depth.ledger, haunted = !!flow.watch?.haunted, shut = !!page.room || !!lost
  // Seconds are not in the key, or the buttons would be made anew all the time.
  fill(body, [s.name, w, c, l, depth.past, haunted, shut], () => {
    const out = []
    if (w) {
      const parts = [['The hour', w.hour], ['The weekday', w.weekday], ['Temperature', w.temperature], ['Clouds', w.cloud], ['How wrong it is today', w.today]]
      const top = Math.max(...parts.map(p => Math.abs(p[1])), 1)
      const grid = make('div', 'why', make('span', '', 'Usually'), make('span'), make('b', '', `${w.usual} kW`))
      for (const [name, v] of parts) {
        const bar = make('div', v < 0 ? 'bar less' : 'bar', make('i')), half = Math.abs(v) / top * 50
        bar.firstChild.style.width = `${half}%`; bar.firstChild.style.left = `${v < 0 ? 50 - half : 50}%`
        grid.append(make('span', '', name), bar, make('b', '', `${v < 0 ? '−' : '+'}${Math.abs(v)}`))
      }
      grid.append(make('span', '', 'Likely'), make('span'), make('b', '', `${w.mid} kW`))
      out.push(make('h3', '', 'What moved the forecast'), grid)
    }
    if (c?.steps.length) {
      const time = t => t ? clock(new Date(t)) : ''
      const rows = c.steps.map(x => make('tr', '', make('td', '', x.name), make('td', '', x.state), make('td', '', time(x.began)), make('td', '', x.ended ? x.ended - x.began < 1000 ? `${x.ended - x.began} ms` : span(Math.round((x.ended - x.began) / 1000)) : '')))
      out.push(make('h3', '', `Run ${c.run}, as strigoi has it on disk`), make('table', '', make('thead', '', make('tr', '', ...['Step', 'State', 'Began', 'Took'].map(t => make('th', '', t)))), make('tbody', '', ...rows)))
    }
    if (l) out.push(make('h3', '', 'The battery so far'), facts([['Calls', l.calls], ['Called off', l.refusals], ['Given in all', `${l.kw} kW`]]))
    if (depth.past?.length) {
      const rows = depth.past.slice(0, 8).map(x => make('tr', '', make('td', '', new Date(x.at).toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })), make('td', '', x.stage), make('td', '', x.kw ? `${x.kw} kW` : ''), make('td', '', x.by ? `${x.by} said ${x.stage === 'settled' ? 'yes' : 'no'}` : '')))
      out.push(make('h3', '', 'Earlier runs, from the book of the desk'), make('table', '', make('tbody', '', ...rows)))
    }
    const buttons = ADMIN.filter(a => !a.ghost || haunted).map(a => { const b = button(a.label(s), () => sure(page.sites.find(x => x.name === s.name), a)); b.disabled = shut; return b })
    out.push(make('h3', '', haunted ? 'Admin, in a haunted night' : 'Admin'), make('div', 'buttons', ...buttons))
    return out
  })
}

function news() {
  const all = $('readings').getAttribute('aria-pressed') === 'true'
  const rows = tape.filter(m => all || (KIND[m.kind] && m.kind !== 'forecast')).slice(-14).reverse()
  $('quiet').hidden = rows.length > 0
  const wanted = new Set(rows.map(m => m.n))
  for (const li of [...$('tape').children]) if (!wanted.has(+li.dataset.n)) li.remove()
  for (const [i, m] of rows.entries()) {
    let li = $('tape').children[i]
    if (li?.dataset.n !== String(m.n)) {
      li = make('li', '', make('time', '', clock(m.at)), icon(KIND[m.kind]), make('b', '', m.site || m.text), make('span', '', m.site ? ['wish', 'ok', 'refused', 'unknown'].includes(m.kind) ? `you: ${m.text}${m.kind === 'wish' ? '' : `, ${m.kind}`}` : `${m.kind}: ${m.text}` : m.kind === 'online' ? 'is back' : 'is dead'))
      li.dataset.n = m.n
      $('tape').insertBefore(li, $('tape').children[i] ?? null)
    }
  }
}

function render() {
  if (!page) return
  sons(); watch(); act(); desk(); you(); plants(); closer()
  if (!paused) news()
  const { head, wants } = summary(page)
  put($('headline'), head)
  document.title = wants.length ? `(${wants.length}) sfandrei flow` : 'sfandrei flow'
  if (asked) over(page)
}

function take(f) {
  const now = performance.now(), first = !flow
  // The program was started again and counts from the beginning.
  if (f.last < last) { tape = []; last = 0 }
  for (const m of f.moves) {
    if (m.n <= last) continue
    tape.push({ ...m, at: new Date(Date.now() - m.ago) })
    if (m.kind === 'wish') own++
    const start = now + LATE - m.ago
    if (start > now - 400 && !document.hidden) pending.push({ ...m, start })
  }
  // The desk only counts how many it served. Others than us get a shape each, up to a handful.
  const d = f.desk, o = before.door
  if (d && o && d.served >= o.served && !document.hidden) {
    const others = Math.max(0, d.served - o.served - own), away = d.shed_questions + d.shed_answers - o.away
    for (let i = 0; i < Math.min(8, others); i++) pending.push({ kind: 'questions', site: '', text: '', start: now + i * 90 })
    for (let i = 0; i < Math.min(8, away); i++) pending.push({ kind: 'crowd', site: '', text: i ? '' : `${away} sent away`, start: now + 60 + i * 90 })
    if (d.served !== o.served) own = 0
  }
  before.door = d && { served: d.served, away: d.shed_questions + d.shed_answers }
  pending.sort((a, b) => a.start - b.start)
  if (tape.length > 400) tape = tape.slice(-400)
  last = f.last; flow = f; page = f.page
  if (first) colours()
}

let busy = false
async function look() {
  if (busy) return
  busy = true
  try {
    const r = await ask(`/api/flow?after=${last}`)
    if (r.status === 401) lost = 'This page has no key. Open the link that sfandrei panel printed.'
    else if (!r.ok) lost = `sfandrei panel says ${r.status}.`
    else { take(await r.json()); lost = '' }
  } catch { lost = 'sfandrei panel does not answer. What you see here is old.' }
  finally { busy = false }
  render()
  if (lost) alarm(lost, 0)
  else if (Date.now() > quietAt) $('alert').hidden = true
}

$('pause').addEventListener('click', () => {
  paused = !paused
  $('pause').setAttribute('aria-pressed', paused)
  if (paused) { flying.length = 0; frame.dirty = true }
})
$('readings').addEventListener('click', e => { const b = e.currentTarget; b.setAttribute('aria-pressed', b.getAttribute('aria-pressed') !== 'true'); news() })
new ResizeObserver(() => { replot = true }).observe(map)
for (const list of [$('actors'), $('runs')]) list.addEventListener('scroll', () => { replot = true }, { passive: true })
matchMedia('(prefers-color-scheme: dark)').addEventListener('change', colours)
colours()
requestAnimationFrame(frame)
look()
setInterval(look, EVERY)
