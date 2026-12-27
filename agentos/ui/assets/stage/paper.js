/* Paper with real words on it, for the drawings Bento makes from a record (workroom.js) and from a story (story.js). */
let INK = '#1c130c'; const PAPER = ['#f7f0df', '#f3e9d2', '#fbf7ec', '#efe3c8'];
/* ---- paper: a sheet with real words on it, a little bent, a little askew ---- */
let FONT = { big: '"Fraunces"', text: '"Newsreader"', hand: 'italic 400 "Newsreader"' };
const wrap = (g, s, w, most) => { const out = []; let l = ''; for (const x of String(s).split(/\s+/)) { const n = l ? l + ' ' + x : x; if (g.measureText(n).width > w && l) { out.push(l); l = x } else l = n } if (l) out.push(l); if (most && out.length > most) { out.length = most; let e = out[most - 1]; while (e && g.measureText(e + '…').width > w) e = e.replace(/\s*\S+$/, ''); out[most - 1] = e + '…' } return out };
const put = (g, s, x, y, w, o) => { let z = o.size, L; do { g.font = `${o.weight || 400} ${z}px ${o.font || FONT.text}`; if (o.italic) g.font = 'italic ' + g.font; L = wrap(g, s, w); if ((!o.most || L.length <= o.most) && !L.some(t => g.measureText(t).width > w + 1) || z <= (o.least || o.size * .62)) break; z *= .94 } while (true); if (o.most) L = wrap(g, s, w, o.most); g.fillStyle = o.color || INK; L.forEach((t, i) => g.fillText(t, x, y + z * .82 + i * z * (o.lead || 1.28))); return y + L.length * z * (o.lead || 1.28) };
const grain = (g, w, h, c) => { g.fillStyle = c; g.fillRect(0, 0, w, h); for (let i = 0; i < 900; i++) { g.fillStyle = i % 2 ? 'rgba(90,60,20,.035)' : 'rgba(255,255,255,.12)'; g.fillRect(B.rnd(i * 1.3) * w, B.rnd(i * 2.7) * h, 1 + B.rnd(i) * 26, 1.4) } };
function leafOf(w, h, bend) { const g = new T.PlaneGeometry(w, h, 14, 14), p = g.attributes.position; for (let i = 0; i < p.count; i++) { const x = p.getX(i) / w, y = p.getY(i) / h; p.setZ(i, bend * (Math.pow(Math.max(0, .5 - y), 2.2) * .9 + Math.pow(Math.max(0, Math.abs(x) - .2), 2) * .5) * Math.min(w, h)) } g.computeVertexNormals(); return g }
const PX = 190;
/* what a sheet is made of: null is paper; else {sheet, back, glow}: a slab of card or glass with rounded corners */
let SLAB = null;
const rounded = (w, h, r) => { const s = new T.Shape(), a = w / 2, b = h / 2; s.moveTo(-a + r, -b); s.lineTo(a - r, -b); s.quadraticCurveTo(a, -b, a, -b + r); s.lineTo(a, b - r); s.quadraticCurveTo(a, b, a - r, b); s.lineTo(-a + r, b); s.quadraticCurveTo(-a, b, -a, b - r); s.lineTo(-a, -b + r); s.quadraticCurveTo(-a, -b, -a + r, -b); return s };
/* a slab's face gives off a little light of its own, so its words stay black on white (or white on black) in any world */
const lit = m => { if (SLAB && SLAB.glow) { m.emissive = new T.Color('#ffffff'); m.emissiveMap = m.map; m.emissiveIntensity = SLAB.glow; if (SLAB.dark) { m.color.set('#3a3a3a'); m.envMapIntensity = .25 } else { m.envMapIntensity = .12; m.color.set('#b9bcc4') } } return m };
function slabOn(w, h, draw, at, o) {
  let m = B.painted(Math.round(w * (o.px || PX)), Math.round(h * (o.px || PX)), (g, a, b) => { g.fillStyle = SLAB.sheet; g.fillRect(0, 0, a, b); draw(g, a, b) }, { rough: SLAB.rough ?? .55 });
  lit(m); if (SLAB.flat) m = new T.MeshBasicMaterial({ map: m.map, color: new T.Color(...SLAB.flat), fog: false });      // words that have to be as dark as ink
  const r = Math.min(.16, w * .06, h * .12), f = new T.ShapeGeometry(rounded(w, h, r), 12), p = f.attributes.position, u = f.attributes.uv; for (let i = 0; i < p.count; i++) u.setXY(i, p.getX(i) / w + .5, p.getY(i) / h + .5);
  const g = new T.Group; g.position.set(at[0], at[1], at[2] + .05); if (o.lies) { g.position.z = at[2]; g.rotation.set(-Math.PI / 2, 0, o.turn || 0); g.scale.z = .5 } B.scene.add(g); const b = B.mesh(new T.ExtrudeGeometry(rounded(w, h, r), { depth: .09, bevelEnabled: true, bevelSize: .012, bevelThickness: .012, bevelSegments: 2, curveSegments: 12 }), 'plastic', { color: SLAB.back, rough: .3, at: [0, 0, -.012], on: g }); const e = B.mesh(f, m, { at: [0, 0, .094], on: g, casts: false }); e.receiveShadow = !SLAB.dark; return e;
}
function sheetOn(w, h, draw, at, turn, o = {}) {              // on the wall when it stands, on the table when it lies
  if (SLAB) return slabOn(w, h, draw, at, { ...o, turn });
  const m = B.painted(Math.round(w * (o.px || PX)), Math.round(h * (o.px || PX)), (g, a, b) => { grain(g, a, b, o.color || PAPER[Math.floor(B.rnd(at[0] * 7 + at[1]) * 4)]); draw(g, a, b) }, { rough: .95, side: T.DoubleSide });
  const e = B.mesh(o.flat ? new T.PlaneGeometry(w, h) : leafOf(w, h, o.lies ? .06 : .16), m, { at, turn: o.lies ? [-Math.PI / 2, 0, turn] : [0, 0, turn] });
  if (!o.lies && !o.bare) B.ball(.045, 'gold', { color: '#c79a4a', rough: .3, at: [at[0] - Math.sin(-turn) * h * .45, at[1] + h * .45, at[2] + .06] });
  return e;
}
