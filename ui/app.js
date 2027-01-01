'use strict'
// The page of `sfandrei panel`. It asks for the whole state once a second and changes only what is different, so that
// a click or the focus never gets lost. Everything from the network goes in as text, never as markup. What it shares
// with the flow is in common.js.
const EVERY = 1000
const SVG = 'http://www.w3.org/2000/svg'
let page = null, lost = ''
const cards = new Map()

function card(name) {
  const el = $('site').content.firstElementChild.cloneNode(true)
  const c = { el, q: s => el.querySelector(s), points: [], hover: null }
  put(c.q('h2'), name)
  const plot = c.q('.plot')
  new ResizeObserver(() => c.site && draw(c)).observe(plot)
  const at = x => { c.hover = x; draw(c) }
  plot.addEventListener('pointermove', e => at(e.clientX - plot.getBoundingClientRect().left))
  plot.addEventListener('pointerleave', () => at(null))
  plot.addEventListener('blur', () => at(null))
  plot.addEventListener('keydown', e => {
    if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return
    e.preventDefault()
    at(Math.max(0, Math.min(plot.clientWidth, (c.hover ?? plot.clientWidth * .75) + (e.key === 'ArrowLeft' ? -8 : 8))))
  })
  for (const [i, b] of [c.q('.main'), c.q('.other')].entries()) b.addEventListener('click', () => sure(c.site, WORDS[c.site.now.stage]?.[i]))
  $('sites').append(el)
  return c
}

function show(c, s) {
  const st = stage(s), f = s.forecast
  c.site = s
  c.el.classList.toggle('wants', !!st.wants)
  put(c.q('.chip'), st.chip); c.q('.chip').className = `chip ${st.kind}`
  const silent = s.load === null || s.age > OLD
  put(c.q('.big b'), s.load === null ? '–' : String(kw(s.load)))
  put(c.q('.big span'), s.load === null ? 'kW, no word from the meter yet' : silent ? `kW, ${ago(s.age)}` : 'kW now')
  c.q('.big').classList.toggle('old', silent)
  const next = c.q('.next')
  if (!f) put(next, silent && s.load !== null ? 'No forecast without the load meter' : 'No forecast yet')
  else {
    if (!next.firstElementChild) next.replaceChildren(document.createElement('span'), ' ', document.createElement('strong'))
    put(next.firstElementChild, `Forecast for ${hour(f.hour)}`)
    put(next.lastElementChild, `${f.low} to ${f.high} kW, likely ${f.mid}`)
  }
  const about = []
  if (s.temperature !== null) about.push(`${(s.temperature / 1000).toFixed(1)} °C`)
  if (s.cloud !== null) about.push(`${Math.round(s.cloud / 10)}% cloud`)
  if (f?.silent.length) about.push(`no word from: ${f.silent.join(', ')}`)
  if (f && page.watch !== 'online') about.push('watch is away, so this forecast is old')
  put(c.q('figcaption'), about.join(' · '))
  for (const [i, li] of [...c.q('.steps').children].entries()) {
    li.className = i < st.at ? 'done' : i === st.at ? 'here' : ''
    if (i === st.at) li.setAttribute('aria-current', 'step'); else li.removeAttribute('aria-current')
  }
  put(c.q('.what'), st.text)
  const words = WORDS[s.now.stage], mine = page.answers.filter(a => a.run === s.now.run && a.since === s.now.since).at(-1)
  const sending = mine?.state === 'sending'
  c.q('.buttons').hidden = !words
  if (words) for (const [i, b] of [c.q('.main'), c.q('.other')].entries()) { put(b, words[i].label(s)); b.disabled = sending || !!page.room || !!lost }
  const came = c.q('.came')
  // What came of an answer matters only while the question stands.
  const text = words && page.room ? `You can only look: ${page.room}.` : words && mine ? { sending: 'Sending your answer…', ok: 'Passed on. Waiting for it to be carried out.', refused: `Refused: ${mine.why}.`, unknown: `Nobody knows whether it arrived: ${mine.why}.` }[mine.state] : ''
  put(came, text); came.classList.toggle('bad', /^(Refused|Nobody)/.test(text))
  draw(c)
  if (c.q('details').open) numbers(c)
}

function numbers(c) {
  const rows = [], seen = new Set()
  for (const p of [...c.site.points].reverse()) {
    const m = Math.floor(p.ago / 30000)
    if (seen.has(m)) continue
    seen.add(m)
    const tr = document.createElement('tr')
    for (const t of [ago(p.ago), `${(p.load / 1000).toFixed(1)} kW`]) { const td = document.createElement('td'); td.textContent = t; tr.append(td) }
    rows.push(tr)
  }
  c.q('tbody').replaceChildren(...rows)
}

const shape = (name, attributes, text) => {
  const el = document.createElementNS(SVG, name)
  for (const [k, v] of Object.entries(attributes)) el.setAttribute(k, v)
  if (text !== undefined) el.textContent = text
  return el
}

// Ten minutes of load on the left, the next hour as a band on the right, and the limit across both.
function draw(c) {
  const svg = c.q('.plot'), w = svg.clientWidth, h = svg.clientHeight, s = c.site, f = s.forecast, tip = c.q('.tip')
  if (!w) return
  const left = 40, right = w - 74, top = 22, bottom = h - 24
  const values = s.points.map(p => p.load / 1000)
  if (f) values.push(f.low, f.high, f.limit)
  if (!values.length) { svg.replaceChildren(shape('text', { x: w / 2, y: h / 2, 'text-anchor': 'middle' }, 'Nothing measured yet')); return }
  let min = Math.min(...values), max = Math.max(...values)
  const step = [5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000, 50000].find(n => (max - min) / n <= 3) || 100000
  min = Math.max(0, Math.floor((min - step / 4) / step) * step); max = Math.ceil((max + step / 4) / step) * step
  // At first there is little to show. Then the time axis is shorter, and grows up to ten minutes.
  const minutes = [2, 5, 10].find(m => (s.points[0]?.ago ?? 0) <= m * 60000) ?? 10, span = minutes * 60000
  const x = t => right - t / span * (right - left), y = v => bottom - (v - min) / (max - min) * (bottom - top)
  const out = []
  for (let v = min; v <= max; v += step) {
    out.push(shape('line', { class: 'grid', x1: left, x2: w, y1: y(v), y2: y(v) }))
    out.push(shape('text', { x: left - 8, y: y(v) + 4, 'text-anchor': 'end' }, String(v)))
  }
  out.push(shape('text', { x: left, y: h - 5 }, `${minutes} min ago`), shape('text', { x: right, y: h - 5, 'text-anchor': 'middle' }, 'now'))
  if (f) {
    out.push(shape('line', { class: 'limit', x1: left, x2: w, y1: y(f.limit), y2: y(f.limit) }))
    const mid = right + 46
    out.push(shape('rect', { class: 'band', x: mid - 9, width: 18, y: y(f.high), height: Math.max(3, y(f.low) - y(f.high)), rx: 4 }))
    out.push(shape('circle', { class: 'dot', cx: mid, cy: y(f.mid), r: 5 }))
    out.push(shape('text', { x: mid, y: h - 5, 'text-anchor': 'middle' }, hour(f.hour)))
  }
  let path = '', before = null
  for (const p of s.points) {
    path += `${before === null || before - p.ago > 8000 ? 'M' : 'L'}${x(p.ago).toFixed(1)} ${y(p.load / 1000).toFixed(1)}`
    before = p.ago
  }
  if (path) out.push(shape('path', { class: 'line', d: path }))
  const last = s.points.at(-1)
  if (last && last.ago < OLD) out.push(shape('circle', { class: 'dot', cx: x(last.ago), cy: y(last.load / 1000), r: 4.5 }))
  // The name of the limit goes where the line is not.
  if (f) {
    const near = s.points.filter(p => x(p.ago) < left + 110).map(p => p.load / 1000)
    const below = near.length && near[0] > f.limit && y(f.limit) + 17 < bottom
    out.push(shape('text', { class: 'bold', x: left + 4, y: y(f.limit) + (below ? 16 : -6) }, `Limit ${f.limit} kW`))
  }
  tip.hidden = true
  if (c.hover !== null) {
    let text = '', px = 0, py = 0
    if (c.hover > right + 18 && f) { text = `${hour(f.hour)}: ${f.low} to ${f.high}, likely ${f.mid} kW`; px = right + 46; py = y(f.high) }
    else if (s.points.length) {
      const p = s.points.reduce((a, b) => Math.abs(x(b.ago) - c.hover) < Math.abs(x(a.ago) - c.hover) ? b : a)
      text = `${(p.load / 1000).toFixed(1)} kW, ${ago(p.ago)}`; px = x(p.ago); py = y(p.load / 1000)
      out.push(shape('line', { class: 'cross', x1: px, x2: px, y1: top, y2: bottom }), shape('circle', { class: 'dot', cx: px, cy: py, r: 5 }))
    }
    if (text) { put(tip, text); tip.hidden = false; tip.style.left = `${Math.max(0, Math.min(w - tip.offsetWidth, px - tip.offsetWidth / 2))}px`; tip.style.top = `${Math.max(0, py - 40)}px` }
  }
  svg.setAttribute('aria-label', `Load of ${s.name}: ${s.load === null ? 'unknown' : `${kw(s.load)} kW`}${f ? `. Limit ${f.limit} kW. Forecast for ${hour(f.hour)}: ${f.low} to ${f.high} kW` : ''}`)
  svg.replaceChildren(...out)
}

function render() {
  const p = page
  const sons = [['MQTT', p.mqtt, p.mqtt ? 'there' : 'away'], ...['watch', 'act', 'desk'].map(n => [n, p[n] === 'online' ? true : p[n] ? false : null, p[n] === 'online' ? 'on' : p[n] ? 'gone' : 'unknown']), [p.you ? `${p.you}, your line` : 'Your line', !p.room, p.room ? 'closed' : 'open']]
  if ($('sons').children.length !== sons.length) $('sons').replaceChildren(...sons.map(() => document.createElement('li')))
  for (const [i, [name, ok, word]] of sons.entries()) { const li = $('sons').children[i]; put(li, `${name} ${word}`); li.className = ok ? 'good' : ok === false ? 'bad' : '' }

  for (const s of p.sites) { if (!cards.has(s.name)) cards.set(s.name, card(s.name)); show(cards.get(s.name), s) }
  const { head, sub, wants } = summary(p)
  put($('headline'), head); put($('sub'), sub)
  document.title = wants.length ? `(${wants.length}) sfandrei control room` : 'sfandrei control room'

  if (asked) over(p)
  $('quiet').hidden = p.events.length > 0
  const lines = p.events.slice(0, 30).map(e => [ago(e.ago), e.site || 'everywhere', e.text])
  while ($('events').children.length > lines.length) $('events').lastElementChild.remove()
  while ($('events').children.length < lines.length) { const li = document.createElement('li'); li.append(document.createElement('time'), document.createElement('b'), document.createElement('span')); $('events').append(li) }
  for (const [i, line] of lines.entries()) for (const [k, text] of line.entries()) put($('events').children[i].children[k], text)
}

let busy = false
async function look() {
  if (busy) return
  busy = true
  try {
    const r = await ask('/api/state')
    if (r.status === 401) lost = 'This page has no key. Open the link that sfandrei panel printed.'
    else if (!r.ok) lost = `sfandrei panel says ${r.status}.`
    else { page = await r.json(); lost = '' }
  } catch { lost = 'sfandrei panel does not answer. What you see here is old.' }
  finally { busy = false }
  if (page) render()
  if (lost) alarm(lost, 0)
  else if (Date.now() > quietAt) $('alert').hidden = true
}
look()
setInterval(look, EVERY)
