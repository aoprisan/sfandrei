'use strict'
// The page of `sfandrei panel`. It asks for the whole state once a second and changes only what is different, so that
// a click or the focus never gets lost. Everything from the network goes in as text, never as markup.
const $ = id => document.getElementById(id)
const EVERY = 1000, OLD = 10000
const SVG = 'http://www.w3.org/2000/svg'

// The secret comes after the `#`, which a browser sends to nobody. It leaves the address bar at once.
if (location.hash.length > 1) {
  sessionStorage.setItem('secret', location.hash.slice(1))
  history.replaceState(null, '', location.pathname)
}
const ask = (path, options = {}) => fetch(path, {
  ...options, cache: 'no-store', signal: AbortSignal.timeout(5000),
  headers: { authorization: `Bearer ${sessionStorage.getItem('secret') || ''}` },
})

const put = (el, text) => { if (el.textContent !== text) el.textContent = text }
const kw = milli => Math.round(milli / 1000)
const ago = ms => ms < 5000 ? 'just now' : ms < 90000 ? `${Math.round(ms / 1000)} s ago` : ms < 5400000 ? `${Math.round(ms / 60000)} min ago` : `${Math.round(ms / 3600000)} h ago`
const hour = h => `${String(h % 24).padStart(2, '0')}:00`
const list = names => names.length < 2 ? names.join('') : `${names.slice(0, -1).join(', ')} and ${names.at(-1)}`
const newId = () => [...crypto.getRandomValues(new Uint8Array(8))].map(b => b.toString(16).padStart(2, '0')).join('')

let page = null, asked = null, lost = ''
const cards = new Map()

// What each stage means for a person: the step it is at (of four), the words, and whether it waits for us.
function stage(s) {
  const { stage: now, kw: much, ask: question } = s.now
  switch (now) {
    case '': return { at: -1, chip: 'All quiet', kind: 'good', text: 'The battery is not needed.' }
    case 'asking': return { at: 1, chip: 'Waits for you', kind: 'bad', wants: true, text: question || `Take ${much} kW from the battery?` }
    case 'in doubt': return { at: 2, chip: 'In doubt', kind: 'bad', wants: true, text: `${question} Go and look: only a person can know.` }
    case 'discharging': return { at: 2, chip: 'Discharging', kind: '', text: `The battery was told to give ${much} kW. Waiting for its report.` }
    case 'settled': return { at: 4, chip: 'Settled', kind: 'good', text: `The battery gave ${much} kW, and the grid was told.` }
    case 'called off': return { at: -1, chip: 'Called off', kind: '', text: 'No battery this time. What was reserved is given back.' }
    case 'stuck': return { at: -1, chip: 'Stuck', kind: 'bad', text: question }
    default: return { at: 0, chip: now[0].toUpperCase() + now.slice(1), kind: '', text: question }
  }
}

const WORDS = {
  asking: [
    { word: 'yes', main: true, label: s => `Take ${s.now.kw} kW`, title: s => `Take ${s.now.kw} kW from the battery of ${s.name}?`, text: 'The order goes to the battery at once and cannot be called back.', sure: 'Yes, take it' },
    { word: 'no', label: () => 'Not now', title: s => `Leave the battery of ${s.name} alone?`, text: 'What was reserved is given back. The site may go over its limit, and you are not asked again for this hour.', sure: 'Leave it alone' },
  ],
  'in doubt': [
    { word: 'happened', main: true, label: () => 'It got the order', title: s => `Did the battery of ${s.name} get the order?`, text: 'Say so only if you have seen it. Nothing more is sent.', sure: 'It got the order' },
    { word: 'nothing', label: () => 'It did not', title: s => `The battery of ${s.name} did not get the order?`, text: 'Say so only if you have seen it. The order is sent again, and if you are wrong, the battery gives twice.', sure: 'It did not, send again' },
  ],
}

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
  if (!f) put(next, 'No forecast yet')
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

function sure(s, w) {
  if (!w) return
  // What is asked now. If that changes while the question is open, the question goes.
  asked = { site: s.name, run: s.now.run, since: s.now.since, stage: s.now.stage, word: w.word }
  put($('sure-title'), w.title(s)); put($('sure-text'), w.text); put($('sure-yes'), w.sure)
  $('sure').showModal()
  $('sure-no').focus()
}
$('sure-no').addEventListener('click', () => $('sure').close())
$('sure').addEventListener('close', () => { asked = null })
$('sure-yes').addEventListener('click', async () => {
  const { site, run, since, word } = asked
  $('sure').close()
  try {
    const r = await ask('/api/answer', { method: 'POST', body: JSON.stringify({ id: newId(), site, word, run, since }) })
    if (!r.ok) alarm(`Your answer for ${site} was not sent: ${(await r.json()).message ?? r.status}.`, 8000)
  } catch { alarm(`Nobody knows whether your answer for ${site} was sent. Look before you say it again.`, 8000) }
  look()
})

let quietAt = 0
function alarm(text, ms) { quietAt = Date.now() + ms; put($('alert'), text); $('alert').hidden = false }

function render() {
  const p = page
  const sons = [['MQTT', p.mqtt, p.mqtt ? 'there' : 'away'], ...['watch', 'act', 'desk'].map(n => [n, p[n] === 'online' ? true : p[n] ? false : null, p[n] === 'online' ? 'on' : p[n] ? 'gone' : 'unknown']), ['Your line', !p.room, p.room ? 'closed' : 'open']]
  if ($('sons').children.length !== sons.length) $('sons').replaceChildren(...sons.map(() => document.createElement('li')))
  for (const [i, [name, ok, word]] of sons.entries()) { const li = $('sons').children[i]; put(li, `${name} ${word}`); li.className = ok ? 'good' : ok === false ? 'bad' : '' }

  for (const s of p.sites) { if (!cards.has(s.name)) cards.set(s.name, card(s.name)); show(cards.get(s.name), s) }
  const wants = p.sites.filter(s => stage(s).wants).map(s => s.name), over = p.sites.filter(s => s.forecast && s.forecast.high > s.forecast.limit).map(s => s.name)
  const mute = p.sites.filter(s => s.load === null || s.age > OLD).map(s => s.name), gone = ['watch', 'act', 'desk'].filter(n => p[n] === 'offline')
  // What needs an answer comes first, then what we cannot see. "Nothing needs you" is only said when we do see.
  const [head, sub] = !p.mqtt ? ['The plant is out of sight', 'The MQTT server does not answer. What you see below is old.']
    : wants.length ? [`${list(wants)} ${wants.length > 1 ? 'need' : 'needs'} your answer`, 'Without an answer nothing is sent to a battery.']
    : gone.length ? [`${list(gone)} ${gone.length > 1 ? 'are' : 'is'} gone`, 'It is started again by itself. If it stays away, look at the log of sfandrei.']
    : mute.length ? [`No word from ${list(mute)}`, 'The load meter is silent, so the forecast knows less.']
    : over.length ? [`${list(over)} may go over the limit`, 'You are asked here before any battery gives power.']
    : ['Nothing needs you', 'You are asked here before any battery gives power.']
  put($('headline'), head); put($('sub'), sub)
  document.title = wants.length ? `(${wants.length}) sfandrei control room` : 'sfandrei control room'

  if (asked) {
    const s = p.sites.find(s => s.name === asked.site)
    if (!s || s.now.run !== asked.run || s.now.since !== asked.since || s.now.stage !== asked.stage) { const name = asked.site; $('sure').close(); alarm(`The question about ${name} is over. Your answer was not sent.`, 8000) }
  }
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
