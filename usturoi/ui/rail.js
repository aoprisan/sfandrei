'use strict'
// The rail. It asks for the state twice a second and moves the bars in between by the kitchen's clock.
const $ = id => document.getElementById(id)
const el = (tag, name, parent) => { const e = document.createElement(tag); if (name) e.className = name; parent.append(e); return e }
const put = (e, text) => { if (e.textContent !== text) e.textContent = text }
const secs = ms => `${Math.max(0, Math.ceil(ms / 1000))} s`
const late = ms => Math.abs(ms) < 500 ? 'on time' : `${(Math.abs(ms) / 1000).toFixed(1)} s ${ms > 0 ? 'late' : 'early'}`
const calm = matchMedia('(prefers-reduced-motion: reduce)')

// The key comes after the `#`, which a browser sends to nobody. It leaves the address bar at once.
if (location.hash.length > 1) {
  sessionStorage.setItem('key', location.hash.slice(1))
  history.replaceState(null, '', location.pathname)
}

let state = null, offset = 0, heard = 0
const now = () => Date.now() + offset
const cards = new Map()

// What a dish does, in words, and whether somebody should worry.
function words(b, t, at) {
  switch (b.stage) {
    case 'waits': return [at < b.start ? `starts in ${secs(b.start - at)}` : 'starts now', false]
    case 'held': return ['held back', false]
    case 'queued': return ['waits for a burner', false]
    case 'starts': return ['told the station', false]
    case 'cooking': return [`cooks, ${secs((b.began || b.start) + b.takes - at)} to go`, false]
    case 'answered': return ['told the kitchen', false]
    case 'called off': return ['called off', false]
    case 'done': return [`done, ${late(b.ended - t.ready)}`, false]
    case 'away': return ['no word from the station', true]
    case 'in doubt': return ['in doubt: look at the station', true]
    case 'lost': return ['lost: the station was off', true]
    default: return [b.stage, true]
  }
}

// What a person can say, and what it means for this dish.
const ANSWERS = [['Again', 'Cook it again'], ['Ready', 'It is ready'], ['Off', 'Call the order off']]
const question = b => b.stage === 'lost' ? `The ${b.station} was off while it had the ${b.dish}. Look at it. Can it be served?`
  : `The kitchen crashed while it was starting the ${b.dish}, and the ${b.station} does not know. Is it there?`

async function answer(job, what, buttons) {
  for (const b of buttons) b.disabled = true
  let bad = ''
  try {
    const r = await fetch('/api/answer', { method: 'POST', cache: 'no-store', signal: AbortSignal.timeout(5000), body: JSON.stringify({ job, answer: what }),
      headers: { authorization: `Bearer ${sessionStorage.getItem('key') || ''}`, 'content-type': 'application/json' } })
    if (!r.ok) bad = `Not done: ${await r.text()}.`
  } catch { bad = 'The kitchen did not answer. Look at the ticket before you try again.' }
  put($('said'), bad)
  $('said').hidden = !bad
  for (const b of buttons) b.disabled = false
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
    const box = el('div', 'ask', row), text = el('p', '', box), keys = el('div', '', box), v = { job: b.job }
    box.hidden = true
    const buttons = ANSWERS.map(([what, label]) => {
      const e = el('button', what === 'Off' ? 'off' : '', keys)
      e.type = 'button'
      put(e, label)
      e.setAttribute('aria-label', `${label}: ${b.dish}, ${t.id}`)
      e.onclick = () => answer(v.job, what, buttons)
      return e
    })
    c.bars.push(Object.assign(v, { box, text, row, say, plan: el('i', 'plan', track), real: el('i', 'real', track), ready: el('i', 'ready', track), now: el('i', 'now', track) }))
  }
  return c
}

// When the order can be ready: the plan, or later if a dish that cooks needs longer. `null` if that is up to a person.
function due(t, at) {
  let end = t.ready
  for (const b of t.bars) {
    if (words(b, t, at)[1]) return null
    if (b.stage === 'cooking') end = Math.max(end, b.began + b.takes)
    else if (b.stage !== 'done') end = Math.max(end, Math.max(b.start, at) + b.takes)
  }
  return end
}
const countdown = (t, at) => {
  const end = due(t, at)
  return end === null ? 'Waits' : at >= end ? `${((at - t.ready) / 1000).toFixed(0)} s over` : `Ready in ${secs(end - at)}`
}

function draw() {
  if (!state) return
  const at = now()
  for (const t of state.tickets) {
    const c = cards.get(t.id)
    if (!c) continue
    // The axis goes on for as long as the order does.
    const last = Math.max(t.ready, t.served || t.off || due(t, at) || at, t.served || t.off || at), from = t.came, to = last + (t.ready - from) * .08
    const x = ms => Math.min(100, Math.max(0, (ms - from) / (to - from) * 100))
    const place = (e, a, b) => { e.style.left = `${x(a)}%`; e.style.width = `${Math.max(0, x(b) - x(a))}%` }
    put(c.when, t.off ? 'Called off' : t.served ? `Served, ${late(t.served - t.ready)}` : countdown(t, at))
    c.li.classList.toggle('served', t.served > 0)
    c.li.classList.toggle('off', t.off > 0)
    t.bars.forEach((b, i) => {
      const v = c.bars[i], [say, bad] = words(b, t, at)
      put(v.say, `${b.station}: ${say}${b.tries > 1 && !t.off ? `, try ${b.tries}` : ''}`)
      v.say.className = bad ? 'bad' : ''
      v.row.className = b.stage === 'done' ? 'is-done' : bad ? 'is-bad' : ''
      place(v.plan, b.start, b.start + b.takes)
      place(v.real, b.began || b.start, b.ended || (b.began ? t.off || at : b.start))
      v.ready.style.left = `${x(t.ready)}%`
      v.now.style.left = `${x(at)}%`
    })
  }
}

function show() {
  door(state.door)
  put($('speed'), `One second here is ${state.speed === 60 ? 'a minute' : `${state.speed} seconds`} in the kitchen${state.life > 1 ? `. It was started again ${state.life === 2 ? 'once' : `${state.life - 1} times`}` : ''}`)
  const shelf = $('stations')
  state.names.forEach((name, i) => {
    const s = state.stations[i], line = state.tickets.flatMap(t => t.bars).filter(b => b.station === name && b.stage === 'queued').length
    const li = shelf.children[i] || el('li', '', shelf)
    if (!li.children.length) { put(el('b', '', li), name); el('span', '', li) }
    li.className = !s.alive ? 'gone' : s.cooking ? 'hot' : ''
    put(li.children[1], !s.alive ? 'no word from it' : `${Math.round(s.celsius)} °C, ${s.cooking ? `${s.cooking} of ${state.burners[i]} cooking` : 'free'}${line ? `, ${line} ${line === 1 ? 'waits' : 'wait'}` : ''}`)
  })
  const ids = new Set(state.tickets.map(t => t.id))
  for (const [id, c] of cards) if (!ids.has(id)) { c.li.remove(); cards.delete(id) }
  for (const t of state.tickets) if (!cards.has(t.id)) cards.set(t.id, card(t))
  // Open orders first, the next one ready before the others. Then those that were served, the last one first.
  for (const t of state.tickets) t.bars.forEach((b, i) => {
    const v = cards.get(t.id).bars[i], asks = !t.off && (b.stage === 'lost' || b.stage === 'in doubt')
    v.job = b.job
    if (asks) put(v.text, question(b))
    v.box.hidden = !asks
  })
  const over = t => t.served || t.off
  const order = [...state.tickets].sort((a, b) => (over(a) > 0) - (over(b) > 0) || (over(a) ? over(b) - over(a) : a.ready - b.ready))
  order.forEach((t, i) => { const e = cards.get(t.id).li; if ($('rail').children[i] !== e) $('rail').insertBefore(e, $('rail').children[i]) })
  $('legend').hidden = !state.tickets.length
  $('empty').hidden = state.tickets.length > 0
  const open = order.filter(t => !over(t)), bad = open.filter(t => t.bars.some(b => words(b, t, now())[1])).length
  put($('headline'), bad ? `${bad} ${bad === 1 ? 'order needs' : 'orders need'} a look` : open.length ? `${open.length} ${open.length === 1 ? 'order' : 'orders'} on the rail` : 'Nothing on the stove')
  trouble(state.orders ? '' : 'No new orders can come in: the kitchen has no line to its NATS server.')
}

// Who is in the house, and who was turned away. The letter in a place is the app's first.
function door(d) {
  $('door').hidden = !d
  if (!d) return
  const free = d.places - d.inside
  put($('house'), free > 0 ? `The door is open: ${free} of ${d.places} places free` : `The house is full. Apps are told to come back in ${d.wait} s`)
  const who = d.apps.flatMap(a => Array(a.inside).fill(a.app[0]))
  while (who.length < d.inside) who.push('·')
  const row = $('places'), n = Math.min(40, Math.max(d.places, d.inside))
  while (row.children.length < n) el('li', '', row)
  while (row.children.length > n) row.lastChild.remove()
  for (let i = 0; i < n; i++) { row.children[i].className = who[i] ? 'taken' : ''; put(row.children[i], who[i] || '') }
  d.apps.forEach((a, i) => {
    const li = $('apps').children[i] || el('li', '', $('apps'))
    if (!li.children.length) { el('b', '', li); el('span', '', li) }
    put(li.children[0], a.app)
    put(li.children[1], `${a.inside} inside, ${a.taken} let in, ${a.refused} turned away`)
  })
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
