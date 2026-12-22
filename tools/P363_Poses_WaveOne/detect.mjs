// Every photo of a folder to landmarks, with Motion's detector:  node detect.mjs <photo folder> <out folder> [photo:x,y ...]
// (x,y: which person, 0..1 of the picture; without it the largest one).
import { readdirSync, writeFileSync, mkdirSync, existsSync } from 'node:fs'
import { resolve, join } from 'node:path'
import { openLab } from '../../../Motion/lab.mjs'
const [dir, out, ...rest] = process.argv.slice(2)
const picks = Object.fromEntries(rest.filter(a => a.includes(':')).map(a => [a.split(':')[0], a.split(':')[1].split(',').map(Number)]))
mkdirSync(out, { recursive: true })
const names = readdirSync(dir).filter(f => /\.(jpe?g|png)$/i.test(f)).filter(f => picks[f.replace(/\.\w+$/, '')] || !existsSync(join(out, f.replace(/\.\w+$/, '.json'))))
const { page, close } = await openLab({ photos: resolve(dir) })
await page.evaluate(async () => { lab.det = await lab.detector() })
for (const f of names) {
  const name = f.replace(/\.\w+$/, '')
  const r = await page.evaluate(async ([url, pick]) => {
    const c = await lab.picture(url), people = lab.det.people(c)
    if (!people.length) return null
    const inside = p => pick && Math.hypot((p.box[0] + p.box[2]) / 2 - pick[0], (p.box[1] + p.box[3]) / 2 - pick[1])
    const t = performance.now(), who = pick ? [...people].sort((a, b) => inside(a) - inside(b))[0] : people[0]
    return { seen: lab.det.read(c, who), people: people.map(p => p.box), ms: performance.now() - t }
  }, ['/photos/' + encodeURIComponent(f), picks[name]]).catch(e => (console.log(f, e.message.slice(0, 200)), null))
  if (!r) { console.log(name, 'nobody found'); continue }
  writeFileSync(join(out, name + '.json'), JSON.stringify(r.seen, (k, v) => (typeof v === 'number' ? Math.round(v * 1e5) / 1e5 : v)))
  const s = r.seen, m = l => (l.reduce((n, i) => n + s.body[i][3], 0) / l.length).toFixed(2)
  console.log(name.padEnd(34), `people ${r.people.length}  arms ${m([13, 15])} ${m([14, 16])}  legs ${m([25, 27])} ${m([26, 28])}  hands ${(s.hand.l?.score ?? 0).toFixed(2)} ${(s.hand.r?.score ?? 0).toFixed(2)}  ${Math.round(r.ms)} ms`)
}
await close()
