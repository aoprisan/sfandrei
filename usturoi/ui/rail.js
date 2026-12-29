'use strict'
// The rail. It asks for the state twice a second and moves the bars in between by the kitchen's clock.
const $ = id => document.getElementById(id)
const el = (tag, name, parent) => { const e = document.createElement(tag); if (name) e.className = name; parent.append(e); return e }
const put = (e, text) => { if (e.textContent !== text) e.textContent = text }
const secs = ms => `${Math.max(0, Math.ceil(ms / 1000))} s`
const late = ms => Math.abs(ms) < 500 ? 'on time' : `${(Math.abs(ms) / 1000).toFixed(1)} s ${ms > 0 ? 'late' : 'early'}`
const calm = matchMedia('(prefers-reduced-motion: reduce)')

let state = null, offset = 0, heard = 0
const now = () => Date.now() + offset
const cards = new Map()

// What a dish does, in words, and whether somebody should worry.
function words(b, t, at) {
  switch (b.stage) {
    case 'waits': return [at < b.start ? `starts in ${secs(b.start - at)}` : 'starts now', false]
    case 'starts': return ['told the station', false]
    case 'cooking': return [`cooks, ${secs(b.start + b.takes - at)} to go`, false]
    case 'done': return [`done, ${late(b.ended - t.ready)}`, false]
    case 'away': return ['no word from the station', true]
    case 'in doubt': return ['in doubt: look at the station', true]
    case 'lost': return ['lost: the station was off', true]
    default: return [b.stage, true]
  }
}

function card(t) {
  const li = el('article', 'ticket', $('rail')), paper = el('div', 'paper', li), top = el('div', 'top', paper)
  put(el('h3', '', top), t.id)
  const c = { li, when: el('p', '', top), bars: [] }
  const list = el('ol', 'bars', paper)
  for (const b of t.bars) {
    const row = el('li', '', list), line = el('div', 'line', row)
    put(el('strong', '', line), b.dish)
    const say = el('span', '', line), track = el('div', 'track', row)
    c.bars.push({ row, say, plan: el('i', 'plan', track), real: el('i', 'real', track), ready: el('i', 'ready', track), now: el('i', 'now', track) })
  }
  return c
}

function draw() {
  if (!state) return
  const at = now()
  for (const t of state.tickets) {
    const c = cards.get(t.id)
    if (!c) continue
    // The axis goes on for as long as the order does.
    const last = Math.max(t.ready, t.served || at), from = t.came, to = last + (t.ready - from) * .08
    const x = ms => Math.min(100, Math.max(0, (ms - from) / (to - from) * 100))
    const place = (e, a, b) => { e.style.left = `${x(a)}%`; e.style.width = `${Math.max(0, x(b) - x(a))}%` }
    put(c.when, t.served ? `Served, ${late(t.served - t.ready)}` : at < t.ready ? `Ready in ${secs(t.ready - at)}` : `${((at - t.ready) / 1000).toFixed(0)} s over`)
    c.li.classList.toggle('served', t.served > 0)
    t.bars.forEach((b, i) => {
      const v = c.bars[i], [say, bad] = words(b, t, at)
      put(v.say, `${b.station}: ${say}`)
      v.say.className = bad ? 'bad' : ''
      v.row.className = b.stage === 'done' ? 'is-done' : bad ? 'is-bad' : ''
      place(v.plan, b.start, b.start + b.takes)
      place(v.real, b.began || b.start, b.ended || (b.began ? at : b.start))
      v.ready.style.left = `${x(t.ready)}%`
      v.now.style.left = `${x(at)}%`
    })
  }
}

function show() {
  put($('speed'), `One second here is ${state.speed === 60 ? 'a minute' : `${state.speed} seconds`} in the kitchen`)
  const shelf = $('stations')
  state.names.forEach((name, i) => {
    const s = state.stations[i]
    const li = shelf.children[i] || el('li', '', shelf)
    if (!li.children.length) { put(el('b', '', li), name); el('span', '', li) }
    li.className = !s.alive ? 'gone' : s.cooking ? 'hot' : ''
    put(li.children[1], !s.alive ? 'no word from it' : `${Math.round(s.celsius)} °C, ${s.cooking ? `${s.cooking} cooking` : 'free'}`)
  })
  const ids = new Set(state.tickets.map(t => t.id))
  for (const [id, c] of cards) if (!ids.has(id)) { c.li.remove(); cards.delete(id) }
  for (const t of state.tickets) if (!cards.has(t.id)) cards.set(t.id, card(t))
  // Open orders first, the next one ready before the others. Then those that were served, the last one first.
  const order = [...state.tickets].sort((a, b) => (a.served > 0) - (b.served > 0) || (a.served ? b.served - a.served : a.ready - b.ready))
  order.forEach((t, i) => { const e = cards.get(t.id).li; if ($('rail').children[i] !== e) $('rail').insertBefore(e, $('rail').children[i]) })
  $('legend').hidden = !state.tickets.length
  $('empty').hidden = state.tickets.length > 0
  const open = order.filter(t => !t.served), bad = open.filter(t => t.bars.some(b => words(b, t, now())[1])).length
  put($('headline'), bad ? `${bad} ${bad === 1 ? 'order needs' : 'orders need'} a look` : open.length ? `${open.length} ${open.length === 1 ? 'order' : 'orders'} on the rail` : 'Nothing on the stove')
  trouble(state.orders ? '' : 'No new orders can come in: the kitchen has no line to its NATS server.')
}

function trouble(text) { put($('alert'), text); $('alert').hidden = !text }

async function look() {
  try {
    const r = await fetch('/api/rail', { cache: 'no-store', signal: AbortSignal.timeout(3000) })
    if (!r.ok) throw new Error(r.status)
    state = await r.json()
    offset = state.now - Date.now()
    heard = Date.now()
    show()
    if (calm.matches) draw()
  } catch { if (Date.now() - heard > 1500) trouble('The kitchen does not answer. What you see is old.') }
  setTimeout(look, 500)
}
// Bars of a kitchen that does not answer stand still.
function tick() { if (!calm.matches && Date.now() - heard < 1500) draw(); requestAnimationFrame(tick) }
look()
tick()
