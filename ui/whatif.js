'use strict'
// What a day would be like in other weather. The panel calculates it with the plant's own model, and nobody acts on it.
const SVG = 'http://www.w3.org/2000/svg', EVERY = 5000
let page = null, chosen = 0, touched = false, day = null, hover = null, marks = null

const make = (name, className = '') => { const el = document.createElementNS(SVG, name); if (className) el.setAttribute('class', className); return el }
const set = (el, attributes) => { for (const [k, v] of Object.entries(attributes)) el.setAttribute(k, v); return el }
const between = (n, low, high) => Math.max(low, Math.min(high, n))
const weather = () => ({ temperature: +$('temperature').value, cloud: +$('cloud').value })
const degrees = n => `${String(n).replace('-', '\u2212')} °C`

function present() {
  const s = page.sites[chosen]
  $('temperature').value = between(Math.round((s.temperature ?? 8000) / 1000), -10, 26)
  $('cloud').value = between(Math.round((s.cloud ?? 500) / 10), 0, 100)
}
function choose(i) { chosen = i; hover = null; if (!touched) present(); render(); wonder() }

function render() {
  const { temperature, cloud } = weather()
  put($('degrees'), degrees(temperature)); put($('percent'), `${cloud}%`)
  if ($('names').children.length !== page.sites.length) {
    $('names').replaceChildren(...page.sites.map((s, i) => { const b = document.createElement('button'); b.type = 'button'; b.addEventListener('click', () => choose(i)); return b }))
  }
  for (const [i, b] of [...$('names').children].entries()) { put(b, page.sites[i].name); b.setAttribute('aria-pressed', i === chosen) }
}

// One question at a time. If the sliders moved meanwhile, the newest place is asked next.
let asking = false, again = false
async function wonder() {
  if (asking) { again = true; return }
  asking = true
  const { temperature, cloud } = weather(), site = chosen
  try {
    const r = await ask(`/api/day?site=${site}&temperature=${temperature}&cloud=${cloud}`), body = await r.json()
    if (site !== chosen) again = true
    else if (r.ok) { day = body; show() }
    else { day = null; show(body.message) }
  } catch { alarm('sfandrei panel does not answer. What you see here is old.', 6000) }
  finally { asking = false }
  if (again) { again = false; wonder() }
}

function show(why = '') {
  $('day').toggleAttribute('hidden', !day)
  if (!day) { put($('headline'), 'Nobody can say'); put($('sub'), why ? `${why[0].toUpperCase()}${why.slice(1)}.` : ''); $('rows').replaceChildren(); return }
  const over = day.hours.filter(h => h.need), short = over.filter(h => h.need > day.battery), worst = over.reduce((a, b) => b.need > (a?.need ?? 0) ? b : a, null)
  const hours = n => n === 1 ? '1 hour' : `${n} hours`
  put($('headline'), over.length ? `${day.site} could go over its limit in ${hours(over.length)}` : `${day.site} would stay under its limit`)
  put($('sub'), !over.length ? `The limit is ${day.limit} kW. Its battery would not be needed.`
    : short.length ? `In ${hours(short.length)} its battery is too small: it has ${day.battery} kW, and ${worst.need} kW could be missing at ${hour(worst.hour)}.`
    : `Its battery has ${day.battery} kW and would do. The most is ${worst.need} kW, at ${hour(worst.hour)}.`)
  $('rows').replaceChildren(...day.hours.map(h => {
    const tr = document.createElement('tr')
    for (const t of [hour(h.hour), `${h.low} to ${h.high} kW`, `${h.mid} kW`, h.need ? `${h.need} kW` : 'not needed']) { const td = document.createElement('td'); td.textContent = t; tr.append(td) }
    return tr
  }))
  draw()
}

// The marks stay and only move, so that a slider shows what it does.
function draw() {
  const svg = $('day'), w = svg.clientWidth, h = svg.clientHeight, tip = $('tip')
  if (!day || !w) return
  if (!marks) {
    marks = { back: make('g'), here: make('rect', 'here'), hours: day.hours.map(() => ({ range: make('rect', 'range'), over: make('rect', 'over'), was: make('line', 'was'), mid: make('circle', 'mid') })), front: make('g') }
    svg.replaceChildren(marks.here, marks.back, ...marks.hours.flatMap(m => [m.range, m.over, m.was, m.mid]), marks.front)
  }
  const left = 40, top = 16, bottom = h - 26, wide = (w - left) / day.hours.length, bar = Math.min(26, wide * .62)
  const values = [...day.hours.flatMap(x => [x.low, x.high, x.usual]), day.limit]
  const min = Math.max(0, Math.floor(Math.min(...values) / 100) * 100), max = Math.ceil((Math.max(...values) + 5) / 100) * 100
  const y = v => bottom - (v - min) / (max - min) * (bottom - top), x = i => left + (i + .5) * wide, text = (t, a, c = '') => { const el = set(make('text', c), a); el.textContent = t; return el }
  const step = (max - min) / 50 > 6 ? 100 : 50, back = []
  for (let v = min; v <= max; v += step) back.push(set(make('line', 'grid'), { x1: left, x2: w, y1: y(v), y2: y(v) }), text(String(v), { x: left - 8, y: y(v) + 4, 'text-anchor': 'end' }))
  const every = wide * 3 < 44 ? 6 : 3
  day.hours.forEach((o, i) => { if (o.hour % every === 0) back.push(text(hour(o.hour), { x: x(i), y: h - 6, 'text-anchor': 'middle' })) })
  marks.back.replaceChildren(...back)
  day.hours.forEach((o, i) => {
    const m = marks.hours[i], edge = between(day.limit, o.low, o.high)
    set(m.range, { x: x(i) - bar / 2, width: bar, y: y(edge), height: Math.max(0, y(o.low) - y(edge)), rx: 3 })
    set(m.over, { x: x(i) - bar / 2, width: bar, y: y(o.high), height: Math.max(0, y(edge) - y(o.high)), rx: 3 })
    set(m.was, { x1: x(i) - wide * .44, x2: x(i) + wide * .44, y1: y(o.usual), y2: y(o.usual) })
    set(m.mid, { cx: x(i), cy: y(o.mid), r: Math.min(4.5, bar / 3) })
  })
  // The name of the limit goes where the first hours leave room.
  const near = day.hours.slice(0, Math.ceil(110 / wide)), below = near.some(o => Math.max(o.high, o.usual) > day.limit) && near.every(o => o.low > day.limit)
  marks.front.replaceChildren(set(make('line', 'limit'), { x1: left, x2: w, y1: y(day.limit), y2: y(day.limit) }), text(`Limit ${day.limit} kW`, { x: left + 4, y: below ? y(day.limit) + 16 : Math.min(y(day.limit), ...near.map(o => y(Math.max(o.high, o.usual)))) - 7 }, 'bold'))
  tip.hidden = hover === null
  marks.here.toggleAttribute('hidden', hover === null)
  if (hover !== null) {
    const o = day.hours[hover]
    set(marks.here, { x: x(hover) - wide / 2, width: wide, y: top, height: bottom - top })
    put(tip, `${hour(o.hour)}: ${o.low} to ${o.high}, likely ${o.mid} kW${o.need ? `. Battery: ${o.need} kW` : ''}`)
    tip.style.left = `${between(x(hover) - tip.offsetWidth / 2, 0, w - tip.offsetWidth)}px`
  }
  svg.setAttribute('aria-label', `The next 24 hours of ${day.site}. ${$('headline').textContent}. ${$('sub').textContent}`)
}

for (const id of ['temperature', 'cloud']) $(id).addEventListener('input', () => { touched = true; if (page) { render(); wonder() } })
$('present').addEventListener('click', () => { touched = false; if (page) { present(); render(); wonder() } })
$('day').addEventListener('pointermove', e => { if (!day) return; const w = $('day').clientWidth; hover = between(Math.floor((e.clientX - $('day').getBoundingClientRect().left - 40) / (w - 40) * 24), 0, 23); draw() })
for (const name of ['pointerleave', 'blur']) $('day').addEventListener(name, () => { hover = null; draw() })
$('day').addEventListener('keydown', e => {
  if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return
  e.preventDefault(); hover = between((hover ?? (e.key === 'ArrowLeft' ? 24 : -1)) + (e.key === 'ArrowLeft' ? -1 : 1), 0, 23); draw()
})
new ResizeObserver(draw).observe($('day'))

async function look() {
  let lost = ''
  try {
    const r = await ask('/api/state')
    if (r.status === 401) lost = 'This page has no key. Open the link that sfandrei panel printed.'
    else if (!r.ok) lost = `sfandrei panel says ${r.status}.`
    else { page = await r.json(); if (!touched) present(); render(); wonder() }
  } catch { lost = 'sfandrei panel does not answer. What you see here is old.' }
  if (lost) alarm(lost, 0)
  else if (Date.now() > quietAt) $('alert').hidden = true
}
look()
setInterval(look, EVERY)
