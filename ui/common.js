'use strict'
// What the pages share: the way to `sfandrei panel`, the words for each stage, and the question
// before anything is sent. Both pages have a `look` that asks for the newest state.
const $ = id => document.getElementById(id)
const OLD = 10000

// The secret comes after the `#`, which a browser sends to nobody. It leaves the address bar at once.
if (location.hash.length > 1) {
  sessionStorage.setItem('secret', location.hash.slice(1))
  history.replaceState(null, '', location.pathname)
}
// demo.js, which only the picture book has, answers in place of a plant.
const ask = window.demo || ((path, options = {}) => fetch(path, {
  ...options, cache: 'no-store', signal: AbortSignal.timeout(5000),
  headers: { authorization: `Bearer ${sessionStorage.getItem('secret') || ''}` },
}))

const put = (el, text) => { if (el.textContent !== text) el.textContent = text }
const kw = milli => Math.round(milli / 1000)
const ago = ms => ms < 5000 ? 'just now' : ms < 90000 ? `${Math.round(ms / 1000)} s ago` : ms < 5400000 ? `${Math.round(ms / 60000)} min ago` : `${Math.round(ms / 3600000)} h ago`
const hour = h => `${String(h % 24).padStart(2, '0')}:00`
const list = names => names.length < 2 ? names.join('') : `${names.slice(0, -1).join(', ')} and ${names.at(-1)}`
const newId = () => [...crypto.getRandomValues(new Uint8Array(8))].map(b => b.toString(16).padStart(2, '0')).join('')

// What each stage means for a person: the step it is at (of four), the words, and whether it waits for us.
function stage(s) {
  const { stage: now, kw: much, ask: question, by } = s.now
  switch (now) {
    case '': return { at: -1, chip: 'All quiet', kind: 'good', text: 'The battery is not needed.' }
    case 'asking': return { at: 1, chip: 'Waits for you', kind: 'bad', wants: true, text: question || `Take ${much} kW from the battery?` }
    case 'in doubt': return { at: 2, chip: 'In doubt', kind: 'bad', wants: true, text: `${question} Go and look: only a person can know.` }
    case 'discharging': return { at: 2, chip: 'Discharging', kind: '', text: `${by ? `${by} said yes. ` : ''}The battery was told to give ${much} kW. Waiting for its report.` }
    case 'settled': return { at: 4, chip: 'Settled', kind: 'good', text: `${by ? `${by} said yes. ` : ''}The battery gave ${much} kW, and the grid was told.` }
    case 'called off': return { at: -1, chip: 'Called off', kind: '', text: `${by ? `${by} said no. ` : ''}No battery this time. What was reserved is given back.` }
    case 'forbidden': return { at: 2, chip: 'Forbidden', kind: 'bad', text: question }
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

// What an admin can do to the actor of a site. The ghosts are only taken in a haunted night.
const ADMIN = [
  { word: 'restart', label: () => 'Start its actor over', title: s => `Start the actor of ${s.name} over?`, text: 'It forgets its readings of the last minutes and begins with the next ones. Nothing is sent to a battery.', sure: 'Start it over' },
  { word: 'crash', ghost: true, label: () => 'Crash it', title: s => `Crash the actor of ${s.name}?`, text: 'leikari starts it over.', sure: 'Crash it' },
  { word: 'trap', ghost: true, label: () => 'Kill watch', title: () => 'Kill the whole of watch?', text: 'draculea starts it over.', sure: 'Kill it' },
  { word: 'hang', ghost: true, label: () => 'Hang it', title: s => `Hang the actor of ${s.name}?`, text: 'leikari sees that it is stuck, watch stops its beat, and draculea kills it.', sure: 'Hang it' },
  { word: 'stall', ghost: true, label: () => 'Hang a stream', title: () => 'Hang the averages of all sites?', text: 'The stream has no pulse any more, watch stops its beat, and draculea kills it.', sure: 'Hang it' },
]

// The most important thing first: what needs an answer, then what we cannot see. "Nothing needs you" is only said when we do see.
function summary(p) {
  const wants = p.sites.filter(s => stage(s).wants).map(s => s.name), over = p.sites.filter(s => s.forecast && s.forecast.high > s.forecast.limit).map(s => s.name)
  const mute = p.sites.filter(s => s.load === null || s.age > OLD).map(s => s.name), gone = ['watch', 'act', 'desk'].filter(n => p[n] === 'offline')
  const [head, sub] = !p.mqtt ? ['The plant is out of sight', 'The MQTT server does not answer. What you see below is old.']
    : wants.length ? [`${list(wants)} ${wants.length > 1 ? 'need' : 'needs'} your answer`, 'Without an answer nothing is sent to a battery.']
    : gone.length ? [`${list(gone)} ${gone.length > 1 ? 'are' : 'is'} gone`, 'It is started again by itself. If it stays away, look at the log of sfandrei.']
    : mute.length ? [`No word from ${list(mute)}`, 'The load meter is silent, so there is no forecast.']
    : over.length ? [`${list(over)} may go over the limit`, 'You are asked here before any battery gives power.']
    : ['Nothing needs you', 'You are asked here before any battery gives power.']
  return { head, sub, wants }
}

let asked = null
function sure(s, w) {
  if (!w) return
  const admin = ADMIN.includes(w)
  // What is asked now. If that changes while the question is open, the question goes.
  asked = { site: s.name, run: admin ? '' : s.now.run, since: admin ? 0 : s.now.since, stage: s.now.stage, word: w.word, admin }
  put($('sure-title'), w.title(s)); put($('sure-text'), page.you ? `${w.text} You answer as ${page.you}.` : w.text); put($('sure-yes'), w.sure)
  $('sure').showModal()
  $('sure-no').focus()
}
// Only a page that can send something has the question.
$('sure-no')?.addEventListener('click', () => $('sure').close())
$('sure')?.addEventListener('close', () => { asked = null })
$('sure-yes')?.addEventListener('click', async () => {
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

// The question is open while something new came in: is it still the same one?
function over(p) {
  if (asked.admin) return
  const s = p.sites.find(s => s.name === asked.site)
  if (!s || s.now.run !== asked.run || s.now.since !== asked.since || s.now.stage !== asked.stage) { const name = asked.site; $('sure').close(); alarm(`The question about ${name} is over. Your answer was not sent.`, 8000) }
}
