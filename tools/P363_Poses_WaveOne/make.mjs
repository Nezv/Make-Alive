// The set of poses from its photos:  node make.mjs [name ...] [--save] [--sheet <file.png>]
// `set.mjs` says for each photo what the picture cannot: the weapon and where it is held, what the feet stand on, the mood. The landmarks come
// from detect.mjs (work/gated/P363/seen). Without --save it only draws: the photo, her and him from the front, her from the side.
import { readFileSync, writeFileSync, mkdirSync, existsSync } from 'node:fs'
import { join, dirname } from 'node:path'
import { fileURLToPath } from 'node:url'
import { Solver, setup, mirrorSeen, mirrorSetup } from '../../../Motion/ui/pose/solve.ts'
import { solveBoth, frontTurn, toEntry, show } from '../../../Motion/ui/pose/dictionary.ts'
import { propModel } from '../../../Motion/ui/pose/view3d.ts'
import { openLab } from '../../../Motion/lab.mjs'
import { SET, SOURCES } from './set.mjs'
const root = join(dirname(fileURLToPath(import.meta.url)), '..', '..'), work = join(root, 'work/gated/P363'), motion = join(root, '../Motion')
const args = process.argv.slice(2), save = args.includes('--save'), at = args.indexOf('--sheet')
const sheet = at >= 0 ? args[at + 1] : join(work, 'sheet.png')
const only = args.filter((a, i) => !a.startsWith('--') && i !== at + 1 || (at < 0 && !a.startsWith('--')))
const read = f => JSON.parse(readFileSync(f, 'utf8'))
const bodies = read(join(motion, 'ui/assets/bodies.json')), props = read(join(motion, 'ui/assets/props.json'))
const solvers = { her: new Solver(bodies.her), his: new Solver(bodies.his) }
const rows = []
for (const [name, p] of Object.entries(SET)) {
  if (only.length ? !only.some(o => name.includes(o)) : p.drop) continue
  const file = join(work, 'seen', p.photo + '.json')
  if (!existsSync(file)) { console.log(name, 'no landmarks for', p.photo); continue }
  let seen = read(file)
  const { weapon, hold = {}, ...asked } = p.setup ?? {}
  let set = { ...setup(), ...asked }
  for (const k of ['feet', 'hands', 'contact']) set[k] = { ...setup()[k], ...asked[k] }
  if (weapon) set.holding = { prop: propModel(weapon, props[weapon]), main: 'r', at: 0.1, flip: false, offFlip: false, ...hold }
  for (const i of p.blind ?? []) seen.body[i][3] = 0
  for (const s of p.blindHands ?? []) delete seen.hand[s]
  if (p.mirror) { seen = mirrorSeen(seen); set = mirrorSetup(set) }
  const t = performance.now(), pair = solveBoth(solvers, seen, set), ms = performance.now() - t
  if (asked.turn === undefined) set = { ...set, turn: frontTurn(pair) } // the front is where the picture is seen from
  const entry = toEntry({ name, title: p.title, mood: p.mood, stance: p.stance ?? 'standing', why: p.why, source: { photo: p.photo + '.jpg', ...SOURCES[p.photo] } }, set, solvers, pair)
  const line = w => { const r = pair[w], c = r.checks; return `cost ${r.cost.toFixed(0)} feet ${c.feet.toFixed(1)} grip ${c.grip.toFixed(1)} balance ${c.balance.toFixed(1)} inside ${c.inside.toFixed(1)}` }
  console.log(name.padEnd(26), line('her'), '|', line('his'), `| off ${Object.values(pair.her.limbs).map(l => l.off.toFixed(0)).join(' ')} cm | ${ms.toFixed(0)} ms`)
  if (save) { const out = join(root, 'assets/poses/dictionary'); mkdirSync(out, { recursive: true }); writeFileSync(join(out, name + '.json'), JSON.stringify(entry).replace(/,"(title|weapon|turn|grips|bodies|his|motion|source)":/g, ',\n"$1":') + '\n') }
  rows.push({ name, photo: p.photo, mirror: !!p.mirror, her: show(entry, 'her'), his: show(entry, 'his'), seen: { body: seen.body, hand: seen.hand }, line: seen && set.holding?.line })
}
const { page, close } = await openLab({ photos: join(work, 'refs/photos') })
const tiles = Math.min(rows.length, 3)
const url = await page.evaluate(async ([rows, tiles]) => {
  const { createView } = await import('/ui/pose/view3d.ts')
  const host = document.body.appendChild(document.createElement('div')); host.style.cssText = 'width:300px;height:480px;position:absolute'
  const view = createView(host, await lab.json('/ui/assets/bodies.json'), await lab.json('/ui/assets/props.json'))
  const H = 480, W = 300 * 4 + 12, c = document.createElement('canvas'); c.width = W * tiles; c.height = (H + 26) * Math.ceil(rows.length / tiles)
  const g = c.getContext('2d'); g.fillStyle = '#e6e6e6'; g.fillRect(0, 0, c.width, c.height); g.font = '15px sans-serif'
  const load = src => new Promise(ok => { const i = new Image(); i.onload = () => ok(i); i.onerror = () => ok(null); i.src = src })
  for (const [n, r] of rows.entries()) {
    const x = (n % tiles) * W, y = Math.floor(n / tiles) * (H + 26), img = await load(`/photos/${encodeURIComponent(r.photo)}.jpg`)
    if (img) {
      const k = Math.min(300 / img.width, H / img.height), w = img.width * k, h = img.height * k, ox = x + (300 - w) / 2, oy = y + (H - h) / 2
      g.save(); if (r.mirror) { g.translate(ox * 2 + w, 0); g.scale(-1, 1) } g.drawImage(img, ox, oy, w, h); g.restore()
      g.lineWidth = 1.5
      const dot = (p, col) => { g.fillStyle = col; g.beginPath(); g.arc(ox + p[0] * w, oy + p[1] * h, 2, 0, 7); g.fill() }
      for (const [a, b] of [[11, 12], [11, 13], [13, 15], [12, 14], [14, 16], [23, 24], [11, 23], [12, 24], [23, 25], [25, 27], [24, 26], [26, 28], [27, 31], [28, 32]]) {
        const p = r.seen.body[a], q = r.seen.body[b]; if (Math.min(p[3], q[3]) < 0.3) continue
        g.strokeStyle = a % 2 ? '#19c37d' : '#ff8a3d'; g.beginPath(); g.moveTo(ox + p[0] * w, oy + p[1] * h); g.lineTo(ox + q[0] * w, oy + q[1] * h); g.stroke()
      }
      for (const s of ['l', 'r']) for (const p of r.seen.hand[s]?.points ?? []) dot(p, s === 'l' ? '#19c37d' : '#ff8a3d')
      if (r.line) { g.strokeStyle = '#2b6cff'; g.beginPath(); g.moveTo(ox + r.line[0][0] * w, oy + r.line[0][1] * h); g.lineTo(ox + r.line[1][0] * w, oy + r.line[1][1] * h); g.stroke() }
    }
    for (const [i, [who, a]] of [['her', 0], ['his', 0], ['her', 1.05]].entries()) { const p = await load(view.picture(r[who], who, 300, H, a)); g.drawImage(p, x + 300 * (i + 1), y) }
    g.fillStyle = '#111'; g.fillText(r.name, x + 8, y + H + 18)
  }
  return c.toDataURL('image/jpeg', 0.88)
}, [rows, tiles])
writeFileSync(sheet.replace(/\.png$/, '.jpg'), Buffer.from(url.split(',')[1], 'base64'))
console.log('sheet', sheet.replace(/\.png$/, '.jpg'))
await close()
