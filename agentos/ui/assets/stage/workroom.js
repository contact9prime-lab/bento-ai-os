/* The room a mission is worked in: a wall its papers go up on and a table its work lies on, by a window that keeps
   the hour. Everything in it is in the record (workroom.py): a card for each question it looked into,
   blank until there is an answer; its plan, with a stamp on what is done; what it made, as pages you can read; what
   it is counted in, as many as there are; a sealed letter when something waits for a yes. The room is nearly empty
   in the first minute and fills as the mission goes. The words around it are the page's. */
const D = B.data, tall = B.tall, night = D.night, top = .17, k = D.tint % 6;
const ROOM = [['plaster', '#d8c9ae', '#c4b190', '#6d4a2c'], ['plaster', '#8fa39b', '#7b9088', '#3f2c20'], ['plaster', '#8b9270', '#767d5c', '#4a3324'], ['plaster', '#c98f6b', '#b57a57', '#5a3d28'], ['wood', '#6b4a30', '#4d3421', '#a87a4a'], ['plaster', '#5d7186', '#4d6075', '#7a5535']][k];
const INK = '#2b211a', PAPER = ['#f7f0df', '#f3e9d2', '#fbf7ec', '#efe3c8'], ACC = ['#8f2416', '#2f4a6b', '#3c5a46', '#8a5a1c', '#6b3550', '#a3401f'][k];
B.look({ face: 'warm', accent: ACC, vignette: night ? .7 : .45, brightness: night ? .62 : 1.24 });
const Wd = tall ? 8.2 : 15.5, back = -2.6, deep = tall ? 3.6 : 3.4;
if (night) B.light({ from: [-4, 6.5, 5], color: '#ffcf96', power: 3.4, soft: .35, sky: '#2b3850', skyPower: .95, center: [0, 2, 0], radius: 11 });
else B.window({ on: [0, 2.2, back], from: [-.66, .50, .58], radius: 12, wide: 15, high: 9.5, panes: [4, 3], leaves: true });
B.box(60, 30, .4, ROOM[0], { color: ROOM[1], color2: ROOM[2], scale: .35, at: [0, 10, back - .2] });
B.box(60, .5, deep * 2 + 3, 'wood', { color: ROOM[3], color2: '#c69a66', scale: .55, at: [0, top - .25, back + deep + 1.4] });
B.box(60, .16, .10, 'wood', { color: '#efe4cf', at: [0, top + .08, back + .05] });

/* ---- paper: a sheet with real words on it, a little bent, a little askew ---- */
const FONT = { big: '"Fraunces"', text: '"Newsreader"', hand: 'italic 400 "Newsreader"' };
const wrap = (g, s, w, most) => { const out = []; let l = ''; for (const x of String(s).split(/\s+/)) { const n = l ? l + ' ' + x : x; if (g.measureText(n).width > w && l) { out.push(l); l = x } else l = n } if (l) out.push(l); if (most && out.length > most) { out.length = most; let e = out[most - 1]; while (e && g.measureText(e + '…').width > w) e = e.replace(/\s*\S+$/, ''); out[most - 1] = e + '…' } return out };
const put = (g, s, x, y, w, o) => { let z = o.size, L; do { g.font = `${o.weight || 400} ${z}px ${o.font || FONT.text}`; if (o.italic) g.font = 'italic ' + g.font; L = wrap(g, s, w); if (!o.most || L.length <= o.most || z <= (o.least || o.size * .62)) break; z *= .94 } while (true); if (o.most) L = wrap(g, s, w, o.most); g.fillStyle = o.color || INK; L.forEach((t, i) => g.fillText(t, x, y + z * .82 + i * z * (o.lead || 1.28))); return y + L.length * z * (o.lead || 1.28) };
const grain = (g, w, h, c) => { g.fillStyle = c; g.fillRect(0, 0, w, h); for (let i = 0; i < 900; i++) { g.fillStyle = i % 2 ? 'rgba(90,60,20,.035)' : 'rgba(255,255,255,.12)'; g.fillRect(B.rnd(i * 1.3) * w, B.rnd(i * 2.7) * h, 1 + B.rnd(i) * 26, 1.4) } };
function leafOf(w, h, bend) { const g = new T.PlaneGeometry(w, h, 14, 14), p = g.attributes.position; for (let i = 0; i < p.count; i++) { const x = p.getX(i) / w, y = p.getY(i) / h; p.setZ(i, bend * (Math.pow(Math.max(0, .5 - y), 2.2) * .9 + Math.pow(Math.max(0, Math.abs(x) - .2), 2) * .5) * Math.min(w, h)) } g.computeVertexNormals(); return g }
const PX = 190;
function sheetOn(w, h, draw, at, turn, o = {}) {              // on the wall when it stands, on the table when it lies
  const m = B.painted(Math.round(w * (o.px || PX)), Math.round(h * (o.px || PX)), (g, a, b) => { grain(g, a, b, o.color || PAPER[Math.floor(B.rnd(at[0] * 7 + at[1]) * 4)]); draw(g, a, b) }, { rough: .95, side: T.DoubleSide });
  const e = B.mesh(leafOf(w, h, o.lies ? .06 : .16), m, { at, turn: o.lies ? [-Math.PI / 2, 0, turn] : [0, 0, turn] });
  if (!o.lies && !o.bare) B.ball(.045, 'gold', { color: '#c79a4a', rough: .3, at: [at[0] - Math.sin(-turn) * h * .45, at[1] + h * .45, at[2] + .06] });
  return e;
}
const z0 = back + .06;

/* ---- the name of it, on the biggest sheet ---- */
const tw = tall ? 5.6 : 5.9, th = tall ? 2.72 : 3.35, tx = tall ? -.75 : -3.9, ty = tall ? 8.22 : 4.15;
sheetOn(tw, th, (g, w, h) => {
  const m = w * .075; const y = put(g, D.title, m, h * .09, w - 2 * m, { size: w * .104, least: w * .058, weight: 560, font: FONT.big, lead: 1.08, most: 3 });
  g.fillStyle = ACC; g.fillRect(m, Math.max(y + h * .04, h * .74), w * .16, 6);
  if (D.now) put(g, D.now + (D.ends ? ', of ' + D.ends : ''), m, Math.max(y + h * .075, h * .80), w - 2 * m, { size: w * .05, least: w * .03, most: 1, italic: true, color: '#5d4a38' });
  if (D.over) { g.save(); g.translate(w * .77, h * .80); g.rotate(-.12); g.strokeStyle = g.fillStyle = 'rgba(143,36,22,.85)'; g.lineWidth = 9; g.strokeRect(-w * .19, -h * .10, w * .38, h * .20); g.font = `700 ${w * .066}px ${FONT.big}`; g.textAlign = 'center'; g.fillText(D.over, 0, w * .023); g.restore() }
}, [tx, ty, z0], .008, { color: '#fbf6e8', px: 170 });

/* ---- what it looked into: blank until there's an answer ---- */
const cards = D.cards.slice(0, tall ? 4 : 6), few = cards.length < 4 && !tall, cw = tall ? 2.45 : 2.32, ch = tall ? 1.86 : few ? 2.75 : 1.92, cx = i => tall ? [-2.05, .55][i % 2] : [.55, 3.02, 5.5][i % 3], cy = i => tall ? 5.82 - Math.floor(i / 2) * 2.0 : few ? 4.42 : 4.92 - Math.floor(i / 3) * 2.12;
cards.forEach((c, i) => sheetOn(cw, ch, (g, w, h) => {
  const m = w * .085; g.fillStyle = c.a ? ACC : '#b9a88a'; g.fillRect(0, 0, w, h * .028);
  const y = put(g, c.q || '', m, h * (few ? .08 : .10), w - 2 * m, { size: w * (c.a ? .06 : few ? .118 : .1), least: w * .05, most: c.a ? 1 : 3, italic: true, color: c.a ? '#7a6650' : '#8d7a62' });
  if (c.a) { put(g, c.a, m, c.q ? y + h * .045 : h * .13, w - 2 * m, { size: w * (few ? .112 : .092), least: w * .058, most: few ? 7 : 5, weight: 500, lead: 1.16 }); if (c.src) put(g, c.src, m, h * .885, w - 2 * m, { size: w * .048, most: 1, color: '#9a8468' }) }
  else { g.strokeStyle = 'rgba(120,95,60,.28)'; g.lineWidth = 2; for (let l = 0; l < 3; l++) { g.beginPath(); g.moveTo(m, h * (.58 + l * .13)); g.lineTo(w - m, h * (.58 + l * .13)); g.stroke() } }
}, [cx(i) + (B.rnd(i + 3) - .5) * .12, cy(i) + (B.rnd(i + 9) - .5) * .14, z0 + .01 * (i % 2)], (B.rnd(i * 5 + 1) - .5) * .075));

/* ---- the plan, on a long strip, a stamp on what is done ---- */
const road = D.road.slice(0, 5);
if (road.length) { const n = road.length, w = tall ? 5.0 : 5.4, h = .42 + n * .37, x = tall ? -.75 : -3.75, y = tall ? 2.72 - h / 2 : 2.28 - h / 2;
  sheetOn(w, h, (g, a, b) => { const m = a * .05, row = (b - a * .05) / n; road.forEach((s, i) => { const y = a * .03 + i * row, now = s.s === 'now';
    if (now) { g.fillStyle = 'rgba(214,160,60,.30)'; g.fillRect(0, y, a, row) }
    put(g, String(i + 1), m, y + row * .17, a * .1, { size: row * .56, font: FONT.big, weight: 600, color: s.s ? ACC : '#b5a386' });
    put(g, s.t, m + a * .075, y + row * .20, a * .72, { size: row * .50, most: 1, least: row * .34, weight: now ? 600 : 400, color: s.s === 'done' ? '#7a6650' : INK });
    if (s.s === 'done') { g.save(); g.translate(a * .90, y + row * .5); g.rotate(-.14); g.strokeStyle = g.fillStyle = 'rgba(143,36,22,.82)'; g.lineWidth = 4; g.strokeRect(-a * .058, -row * .30, a * .116, row * .60); g.font = `700 ${row * .36}px ${FONT.big}`; g.textAlign = 'center'; g.fillText('DONE', 0, row * .13); g.restore() }
    if (now) put(g, 'now', a * .87, y + row * .24, a * .12, { size: row * .42, italic: true, color: ACC }) }) }, [x, y, z0], -.006, { color: '#f1e6cc' }) }

/* ---- the table: what it is counted in, and what it made ---- */
const q = tall ? { x0: -3.5, x1: 2.0, z0: back + .5, z1: back + 2.3, head: 0 } : { x0: .1, x1: 6.7, z0: back + .75, z1: back + 3.1, head: 0 };
if (D.of) (DRAW[D.thing] || DRAW.stones)({ thing: D.thing, kind: 'goal', marks: D.marks, of: D.of, tint: k }, q, 1 + k * 3.1);
const page = (x, z, t, m, i) => sheetOn(1.5, 1.95, (g, w, h) => { const a = w * .1; let y = put(g, m.t, a, h * .075, w - 2 * a, { size: w * .092, most: 2, weight: 600, font: FONT.big, lead: 1.12 }) + h * .03;
  for (const l of m.lines) { if (y > h * .86) break; y = put(g, l, a, y, w - 2 * a, { size: w * .054, most: 3, lead: 1.34, color: '#4a3b2e' }) + h * .018 } }, [x, top + .03 + i * .012, z], t, { lies: true, px: 260, color: PAPER[(i + 2) % 4] });
D.made.slice(0, tall && D.ask ? 2 : 3).forEach((m, i) => page((tall ? -2.6 : -5.6) + i * (tall ? 1.3 : 1.42), back + deep - .55 + (i % 2) * .16 + (tall ? .9 : .25), (B.rnd(i + 31) - .5) * .3, m, i));
{ const x = tall ? 2.6 : -6.6, z = back + 1.25; B.turned([[.30, 0], [.33, .1], [.33, .85], [.30, .9]], 'glaze', { at: [x, top, z], color: '#4b6a70', color2: '#9fbcb4', thick: .04 }); for (let i = 0; i < 7; i++) { const a = i * 2.4, s = [x + Math.cos(a) * .1, top + .3, z + Math.sin(a) * .1], e = [x + Math.cos(a) * .3, top + 1.35 + B.rnd(i) * .5, z + Math.sin(a) * .26]; B.tube([s, e], .028, 'wood', { color: ['#8f2416', '#c79a4a', '#2f4a6b', '#d8c39a'][i % 4] }) } }
if (D.ask) { const x = tall ? 1.02 : -1.15, z = back + deep + (tall ? .62 : -.42), w = 1.75, d = 1.08, t = [0, .16, 0]; B.box(w, .05, d, 'paper', { color: '#f6ecd8', at: [x, top + .03, z], turn: t });
  const f = new T.Shape(); f.moveTo(-w / 2, -d / 2); f.lineTo(w / 2, -d / 2); f.lineTo(0, d * .16); const g = new T.ExtrudeGeometry(f, { depth: .012, bevelEnabled: false }); g.rotateX(Math.PI / 2); B.mesh(g, 'paper', { color: '#eadcc0', at: [x, top + .072, z], turn: t }); B.turned([[.17, 0], [.165, .035], [.12, .05], [.115, .035], [0, .035]], 'plastic', { at: [x + .03, top + .07, z + .12], color: '#9c2a18', wobble: .05 });
  sheetOn(2.0, 1.36, (g, a, b) => { g.strokeStyle = 'rgba(143,36,22,.55)'; g.lineWidth = 3; g.strokeRect(a * .035, a * .035, a * .93, b - a * .07); g.textBaseline = 'top';
    put(g, D.ask.t, a * .10, b * .15, a * .80, { size: a * (D.ask.t.length > 90 ? .072 : D.ask.t.length > 45 ? .092 : .112), least: a * .05, most: 5, lead: 1.2, weight: 520, font: FONT.big }) },
    [x + .12, top + .115, z + .98], -.07, { lies: true, px: 340, color: '#fbf3e0' });                  // what it asks, written out in front of its envelope
  B.spot('you', [[x - w / 2, top, z - d / 2], [x + w / 2, top, z + 1.7]]) }

/* ---- where to stand ---- */
const see = (name, pos, look, frame, o = {}) => B.shot(name, { pos, look, frame, fov: o.fov || 34, blur: o.blur ?? .012, focus: o.focus || look });
if (tall) {
  see('room', [.4, 4.9, 15], [-.75, 4.3, back], [[-3.6, 9.65, back], [2.1, 9.65, back], [-3.6, .1, back + 2.4], [2.1, .1, back + 2.4]]);
  see('found', [-.3, 5.0, 6], [-.75, 4.8, back], [[-3.75, 6.8, back], [2.25, 6.8, back], [-3.75, 2.85, back], [2.25, 2.85, back]], { blur: .02 });
  see('plan', [-.2, 2.2, 5], [-.75, 1.8, back], [[-3.6, 2.8, back], [2.1, 2.8, back], [-3.6, .6, back], [2.1, .6, back]], { blur: .02 });
  see('made', [-.8, 5.2, 4.4], [-1.1, .1, back + deep + .4], [[-3.6, .1, back + deep - .8], [1.0, .1, back + deep - .8], [-3.6, .1, back + deep + 1.7], [1.0, .1, back + deep + 1.7]], { blur: .02 });
  see('you', [.9, 4.4, 4.9], [1.1, .15, back + deep + 1.3], [[-.06, .1, back + deep + .1], [2.28, .1, back + deep + .1], [-.06, .1, back + deep + 2.4], [2.28, .1, back + deep + 2.4]], { blur: .04 });
  see('count', [-.4, 2.8, 4], [-.75, .3, back + 1.4], [[-3.5, .9, back + .5], [2.0, .9, back + .5], [-3.5, .1, back + 2.3], [2.0, .1, back + 2.3]], { blur: .03 });
} else {
  see('room', [1.6, 4.9, 11.5], [-.1, 2.6, back], [[-6.95, 5.9, back], [6.75, 5.9, back], [-6.4, .1, back + deep + .9], [6.4, .1, back + deep + .5]]);
  see('found', [4.7, 4.0, 5.2], [3.12, 3.95, back], [[-.4, 5.95, back], [6.7, 5.95, back], [-.4, few ? 3.0 : 2.0, back], [6.7, few ? 3.0 : 2.0, back]], { blur: .03 });
  see('plan', [-2.2, 2.1, 4.2], [-3.75, 1.75, back], [[-6.6, 2.4, back], [-.9, 2.4, back], [-6.6, .2, back], [-.9, .2, back]], { blur: .04 });
  see('made', [-3.4, 4.4, 4.6], [-4.0, .1, back + deep - .3], [[-6.6, .1, back + deep - 1.7], [-1.7, .1, back + deep - 1.7], [-6.6, .1, back + deep + .8], [-1.7, .1, back + deep + .8]], { blur: .03 });
  see('you', [-.9, 4.4, 3.9], [-1.05, .15, back + deep + .2], [[-2.5, .1, back + deep - 1.0], [.4, .1, back + deep - 1.0], [-2.5, .1, back + deep + 1.6], [.4, .1, back + deep + 1.6]], { blur: .04 });
  see('count', [1.0, 2.6, 4.6], [3.4, .3, back + 1.9], [[.1, .9, back + .7], [6.7, .9, back + .7], [.1, .1, back + 3.1], [6.7, .1, back + 3.1]], { blur: .05 });
}
B.drawn('the room');
