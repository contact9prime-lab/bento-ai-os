/* The room a mission is worked in: a wall its papers go up on and a table its work lies on, in the world its subject
   has (world.js): a bright studio, a dark room of light, the Moon, open water, or paper by a window. Everything in it is in the record (workroom.py): a card for each question it looked into,
   blank until there is an answer; its plan, with a stamp on what is done; what it made, as pages you can read; what
   it is counted in, as many as there are; a sealed letter when something waits for a yes. The room is nearly empty
   in the first minute and fills as the mission goes. The words around it are the page's. */
const SL = LOOK !== 'paper', top = .17, k = D.tint % 6;
const ROOM = [['plaster', '#d8c9ae', '#c4b190', '#6d4a2c'], ['plaster', '#8fa39b', '#7b9088', '#3f2c20'], ['plaster', '#8b9270', '#767d5c', '#4a3324'], ['plaster', '#c98f6b', '#b57a57', '#5a3d28'], ['wood', '#6b4a30', '#4d3421', '#a87a4a'], ['plaster', '#5d7186', '#4d6075', '#7a5535']][k];
if (!SL) ACC = ['#8f2416', '#2f4a6b', '#3c5a46', '#8a5a1c', '#6b3550', '#a3401f'][k];
const Wd = tall ? 8.2 : 15.5, back = -2.6, deep = tall ? 3.6 : 3.4, WALL = { w: tall ? 8 : 14.4, h: tall ? 9.6 : 6, z: back };
if (SL) { SLAB.flat = DARK ? [.86, .88, .92] : night ? [.62, .66, .78] : LOOK === 'sea' ? [1.4, 1.38, 1.34] : [1.5, 1.52, 1.56]; const wall = room(); if (!DARK) B.look({ bloom: .015 }); if (wall) wall.receiveShadow = false; HUE = [ACC, '#' + new T.Color(ACC).lerp(new T.Color('#ffffff'), .45).getHexString(), night ? '#a9b4d0' : '#dbe3f3']; bench() } else {
B.look({ face: 'warm', accent: ACC, vignette: night ? .7 : .45, brightness: night ? .62 : 1.24 });
if (night) B.light({ from: [-4, 6.5, 5], color: '#ffcf96', power: 3.4, soft: .35, sky: '#2b3850', skyPower: .95, center: [0, 2, 0], radius: 11 });
else B.window({ on: [0, 2.2, back], from: [-.66, .50, .58], radius: 12, wide: 15, high: 9.5, panes: [4, 3], leaves: true });
B.box(60, 30, .4, ROOM[0], { color: ROOM[1], color2: ROOM[2], scale: .35, at: [0, 10, back - .2] });
B.box(60, .5, deep * 2 + 3, 'wood', { color: ROOM[3], color2: '#c69a66', scale: .55, at: [0, top - .25, back + deep + 1.4] });
B.box(60, .16, .10, 'wood', { color: '#efe4cf', at: [0, top + .08, back + .05] });
}
/* the table of the other worlds: one slab with round corners, lit along its edge where it's dark, a deck over water */
function bench() {
  const w = tall ? 8.2 : 14.6, d = deep + (tall ? 2.6 : 1.7), z = back - .35 + d / 2, y = top - .02;
  if (LOOK === 'sea') { for (let i = 0; i < 9; i++) B.box(w, .2, d / 9 - .03, 'wood', { color: i % 2 ? '#a08a70' : '#b49d80', color2: '#d3c1a5', scale: .5, at: [0, y - .1, back - .35 + (i + .5) * d / 9] }) }
  else { const g = new T.ExtrudeGeometry(rounded(w, d, .5), { depth: DARK ? .10 : .34, bevelEnabled: true, bevelSize: .03, bevelThickness: .03, bevelSegments: 3, curveSegments: 20 }).rotateX(-Math.PI / 2);
    const m = new T.MeshPhysicalMaterial({ color: LOOK === 'space' ? '#2a2f3b' : DARK ? '#0c1220' : night ? '#77839f' : '#eef2fb', roughness: DARK ? .22 : .5, metalness: DARK ? .35 : 0, clearcoat: DARK ? 1 : .3, clearcoatRoughness: .2 });
    B.mesh(g, m, { at: [0, y - (DARK ? .13 : .37), z] });
    if (DARK) { const p = rounded(w + .07, d + .07, .53).getPoints(20).map(q => new T.Vector3(q.x, y - .05, z - q.y)); B.mesh(new T.TubeGeometry(new T.CatmullRomCurve3(p, true), 260, .018, 8, true), lamp(ACC, 1.6), { casts: false }) } }
  TRAY = q => B.mesh(new T.ExtrudeGeometry(rounded(q.x1 - q.x0, q.z1 - q.z0, .22), { depth: .02, bevelEnabled: false, curveSegments: 16 }).rotateX(-Math.PI / 2), new T.MeshPhysicalMaterial({ color: DARK ? '#18213a' : LOOK === 'sea' ? '#f3ead8' : night ? '#93a0bf' : '#ffffff', roughness: .45, clearcoat: .4 }), { at: [(q.x0 + q.x1) / 2, .168, (q.z0 + q.z1) / 2] });
}

const z0 = back + .06, rim = (g, w, h) => { if (DARK) { g.strokeStyle = ACC; g.globalAlpha = .42; g.lineWidth = 3; g.beginPath(); g.roundRect(3, 3, w - 6, h - 6, Math.min(.16 * PX, w * .06, h * .12)); g.stroke(); g.globalAlpha = 1 } };

/* ---- the name of it, on the biggest sheet ---- */
const tw = tall ? 5.6 : 5.9, th = tall ? 2.72 : 3.35, tx = tall ? -.75 : -3.9, ty = tall ? 8.22 : 4.15;
sheetOn(tw, th, (g, w, h) => {
  if (SL) { rim(g, w, h); const m = w * .07, y = put(g, D.title, m, h * .09, w - 2 * m, { size: Math.min(w * .098, h * .165), least: h * .1, weight: 720, font: FONT.big, lead: 1.08, most: 3 }), f = D.of ? Math.min(1, D.marks / D.of) : -1, by = h * .76;
    if (D.now) { g.font = `760 ${w * .066}px ${FONT.big}`; g.fillStyle = ACC; g.fillText(D.now, m, by); const a = g.measureText(D.now).width; if (D.ends) { let z = w * .040; do g.font = `500 ${z *= .97}px ${FONT.big}`; while (g.measureText('of ' + D.ends).width > w - 2 * m - a - w * .02 && z > w * .02); g.fillStyle = DIM; g.fillText('of ' + D.ends, m + a + w * .02, by) } }
    if (f >= 0) { const bh = h * .035, x = (v, c) => { g.fillStyle = c; g.beginPath(); g.roundRect(m, h * .83, Math.max(bh, (w - 2 * m) * v), bh, bh / 2); g.fill() }; x(1, RULE); if (f) x(f, ACC) }
    if (D.over) { g.font = `800 ${w * .05}px ${FONT.big}`; const a = g.measureText(D.over).width; g.fillStyle = ACC; g.beginPath(); g.roundRect(w - m - a - w * .06, h * .66, a + w * .06, w * .085, w * .02); g.fill(); g.fillStyle = DARK ? '#0a0f1c' : '#ffffff'; g.fillText(D.over, w - m - a - w * .03, h * .66 + w * .061) } return }
  const m = w * .075; const y = put(g, D.title, m, h * .09, w - 2 * m, { size: w * .104, least: w * .058, weight: 560, font: FONT.big, lead: 1.08, most: 3 });
  g.fillStyle = ACC; g.fillRect(m, Math.max(y + h * .04, h * .74), w * .16, 6);
  if (D.now) put(g, D.now + (D.ends ? ', of ' + D.ends : ''), m, Math.max(y + h * .075, h * .80), w - 2 * m, { size: w * .05, least: w * .03, most: 1, italic: true, color: '#5d4a38' });
  if (D.over) { g.save(); g.translate(w * .77, h * .80); g.rotate(-.12); g.strokeStyle = g.fillStyle = 'rgba(143,36,22,.85)'; g.lineWidth = 9; g.strokeRect(-w * .19, -h * .10, w * .38, h * .20); g.font = `700 ${w * .066}px ${FONT.big}`; g.textAlign = 'center'; g.fillText(D.over, 0, w * .023); g.restore() }
}, [tx, ty, z0], .008, { color: '#fbf6e8', px: 170 });

/* ---- what it looked into: blank until there's an answer ---- */
const cards = D.cards.slice(0, tall ? 4 : 6), few = cards.length < 4 && !tall, cw = tall ? 2.45 : 2.32, ch = tall ? 1.86 : few ? 2.75 : 1.92, cx = i => tall ? [-2.05, .55][i % 2] : [.55, 3.02, 5.5][i % 3], cy = i => tall ? 5.82 - Math.floor(i / 2) * 2.0 : few ? 4.42 : 4.92 - Math.floor(i / 3) * 2.12;
cards.forEach((c, i) => sheetOn(cw, ch, (g, w, h) => {
  if (SL) { rim(g, w, h); const m = w * .085, col = INKS[(i + 1) % 6]; g.fillStyle = c.a ? col : RULE; g.beginPath(); g.roundRect(m, h * .075, w * .16, h * .022, h * .011); g.fill();
    if (c.a) { put(g, c.a, m, h * .15, w - 2 * m, { size: w * (few ? .102 : .088), least: w * .052, most: few ? 7 : 5, weight: 600, lead: 1.2 }); if (c.src) put(g, c.src, m, h * .87, w - 2 * m, { size: w * .05, most: 1, color: DIM }) }
    else { put(g, c.q || '', m, h * .15, w - 2 * m, { size: w * (few ? .098 : .086), least: w * .05, most: 4, weight: 500, lead: 1.2, color: DIM }); for (let l = 0; l < 3; l++) { g.fillStyle = l ? RULE : col; g.beginPath(); g.arc(m + w * .022 + l * w * .07, h * .885, w * .022, 0, 7); g.fill() } } return }
  const m = w * .085; g.fillStyle = c.a ? ACC : '#b9a88a'; g.fillRect(0, 0, w, h * .028);
  const y = put(g, c.q || '', m, h * (few ? .08 : .10), w - 2 * m, { size: w * (c.a ? .06 : few ? .118 : .1), least: w * .05, most: c.a ? 1 : 3, italic: true, color: c.a ? '#7a6650' : '#8d7a62' });
  if (c.a) { put(g, c.a, m, c.q ? y + h * .045 : h * .13, w - 2 * m, { size: w * (few ? .112 : .092), least: w * .058, most: few ? 7 : 5, weight: 500, lead: 1.16 }); if (c.src) put(g, c.src, m, h * .885, w - 2 * m, { size: w * .048, most: 1, color: '#9a8468' }) }
  else { g.strokeStyle = 'rgba(120,95,60,.28)'; g.lineWidth = 2; for (let l = 0; l < 3; l++) { g.beginPath(); g.moveTo(m, h * (.58 + l * .13)); g.lineTo(w - m, h * (.58 + l * .13)); g.stroke() } }
}, [cx(i) + (B.rnd(i + 3) - .5) * .12, cy(i) + (B.rnd(i + 9) - .5) * .14, z0 + .01 * (i % 2)], (B.rnd(i * 5 + 1) - .5) * .075));

/* ---- the plan, on a long strip, a stamp on what is done ---- */
const road = D.road.slice(0, 5);
if (road.length) { const n = road.length, w = tall ? 5.0 : 5.4, h = .42 + n * .37, x = tall ? -.75 : -3.75, y = tall ? 2.72 - h / 2 : 2.28 - h / 2;
  sheetOn(w, h, (g, a, b) => { if (SL) { rim(g, a, b); const m = a * .055, row = (b - a * .05) / n; road.forEach((s, i) => { const y = a * .025 + i * row, now = s.s === 'now', c = [m + row * .26, y + row / 2], r = row * .24;
      if (now) { g.fillStyle = ACC; g.globalAlpha = DARK ? .22 : .13; g.beginPath(); g.roundRect(a * .025, y + row * .05, a * .95, row * .9, row * .28); g.fill(); g.globalAlpha = 1 }
      if (i < n - 1) { g.fillStyle = s.s === 'done' ? ACC : RULE; g.fillRect(c[0] - 2, c[1] + r, 4, row - 2 * r) }
      g.beginPath(); g.arc(c[0], c[1], r, 0, 7); g.lineWidth = row * .06; g.strokeStyle = s.s ? ACC : DIM; if (s.s === 'done') { g.fillStyle = ACC; g.fill(); g.strokeStyle = DARK ? '#0a0f1c' : '#ffffff'; g.lineWidth = row * .075; g.lineCap = 'round'; g.beginPath(); g.moveTo(c[0] - r * .42, c[1] + r * .04); g.lineTo(c[0] - r * .1, c[1] + r * .36); g.lineTo(c[0] + r * .46, c[1] - r * .32); g.stroke() } else { g.stroke(); if (now) { g.fillStyle = ACC; g.beginPath(); g.arc(c[0], c[1], r * .45, 0, 7); g.fill() } }
      put(g, s.t, m + row * .78, y + row * .24, a * .93 - m - row * .78, { size: row * .42, most: 1, least: row * .3, weight: now ? 700 : 500, color: s.s === 'done' ? DIM : INK }) }); return }
    const m = a * .05, row = (b - a * .05) / n; road.forEach((s, i) => { const y = a * .03 + i * row, now = s.s === 'now';
    if (now) { g.fillStyle = 'rgba(214,160,60,.30)'; g.fillRect(0, y, a, row) }
    put(g, String(i + 1), m, y + row * .17, a * .1, { size: row * .56, font: FONT.big, weight: 600, color: s.s ? ACC : '#b5a386' });
    put(g, s.t, m + a * .075, y + row * .20, a * .72, { size: row * .50, most: 1, least: row * .34, weight: now ? 600 : 400, color: s.s === 'done' ? '#7a6650' : INK });
    if (s.s === 'done') { g.save(); g.translate(a * .90, y + row * .5); g.rotate(-.14); g.strokeStyle = g.fillStyle = 'rgba(143,36,22,.82)'; g.lineWidth = 4; g.strokeRect(-a * .058, -row * .30, a * .116, row * .60); g.font = `700 ${row * .36}px ${FONT.big}`; g.textAlign = 'center'; g.fillText('DONE', 0, row * .13); g.restore() }
    if (now) put(g, 'now', a * .87, y + row * .24, a * .12, { size: row * .42, italic: true, color: ACC }) }) }, [x, y, z0], -.006, { color: '#f1e6cc' }) }

/* ---- the table: what it is counted in, and what it made ---- */
const q = tall ? { x0: -3.5, x1: 2.0, z0: back + .5, z1: back + 2.3, head: 0 } : { x0: .1, x1: 6.7, z0: back + .75, z1: back + 3.1, head: 0 };
/* in the dark each one is a block of light: lit when it's reached, a place kept for it when it isn't */
function lights(c, q) { TRAY(q); const L = lay(Math.max(1, c.of), q, 1, .95), s = L.s * .78, on = [], off = [], g = new T.ExtrudeGeometry(rounded(1, 1, .2), { depth: 1, bevelEnabled: true, bevelSize: .03, bevelThickness: .03, bevelSegments: 2, curveSegments: 8 }).rotateX(-Math.PI / 2); for (let i = 0; i < c.of; i++) { const [x, z] = L.at(i), h = s * (.55 + .5 * B.rnd(i * 3 + 1)); (i < c.marks ? on : off).push({ at: [x, .2, z], size: [s, i < c.marks ? h : .03, s] }) }
  if (on.length) B.many(g, new T.MeshPhysicalMaterial({ color: ACC, emissive: ACC, emissiveIntensity: .42, roughness: .25, clearcoat: 1 }), on); if (off.length) B.many(g, new T.MeshPhysicalMaterial({ color: '#34456e', emissive: ACC, emissiveIntensity: .05, roughness: .3, clearcoat: 1 }), off) }
if (D.of) (DARK ? lights : DRAW[D.thing] || DRAW.stones)({ thing: D.thing, kind: 'goal', marks: D.marks, of: D.of, tint: k }, q, 1 + k * 3.1);
const page = (x, z, t, m, i) => sheetOn(1.5, 1.95, (g, w, h) => { if (SL) rim(g, w, h); const a = w * .1; let y = put(g, m.t, a, h * .075, w - 2 * a, { size: w * .092, most: 2, weight: SL ? 720 : 600, font: FONT.big, lead: 1.12 }) + h * .03;
  for (const l of m.lines) { if (y > h * .86) break; y = put(g, l, a, y, w - 2 * a, { size: w * .054, most: 3, lead: 1.34, color: SL ? SOFT : '#4a3b2e' }) + h * .018 } }, [x, top + .03 + i * .012, z], t, { lies: true, px: 260, color: PAPER[(i + 2) % 4] });
D.made.slice(0, tall && D.ask ? 2 : 3).forEach((m, i) => page((tall ? -2.6 : -5.6) + i * (tall ? 1.3 : 1.42), back + deep - .55 + (i % 2) * .16 + (tall ? .9 : .25), (B.rnd(i + 31) - .5) * .3, m, i));
if (!SL) { const x = tall ? 2.6 : -6.6, z = back + 1.25; B.turned([[.30, 0], [.33, .1], [.33, .85], [.30, .9]], 'glaze', { at: [x, top, z], color: '#4b6a70', color2: '#9fbcb4', thick: .04 }); for (let i = 0; i < 7; i++) { const a = i * 2.4, s = [x + Math.cos(a) * .1, top + .3, z + Math.sin(a) * .1], e = [x + Math.cos(a) * .3, top + 1.35 + B.rnd(i) * .5, z + Math.sin(a) * .26]; B.tube([s, e], .028, 'wood', { color: ['#8f2416', '#c79a4a', '#2f4a6b', '#d8c39a'][i % 4] }) } }
if (D.ask) { const x = tall ? 1.02 : -1.15, z = back + deep + (tall ? .62 : -.42), w = 1.75, d = 1.08, t = [0, .16, 0]; B.box(w, .05, d, SL && DARK ? 'plastic' : 'paper', { color: SL ? DARK ? '#3a4766' : '#ffffff' : '#f6ecd8', at: [x, top + .03, z], turn: t });
  const f = new T.Shape(); f.moveTo(-w / 2, -d / 2); f.lineTo(w / 2, -d / 2); f.lineTo(0, d * .16); const g = new T.ExtrudeGeometry(f, { depth: .012, bevelEnabled: false }); g.rotateX(Math.PI / 2); B.mesh(g, SL && DARK ? 'plastic' : 'paper', { color: SL ? DARK ? '#4a5a80' : '#e3e9f6' : '#eadcc0', at: [x, top + .072, z], turn: t }); B.turned([[.17, 0], [.165, .035], [.12, .05], [.115, .035], [0, .035]], solid(ACC, { glow: 1.2 }) || 'plastic', { at: [x + .03, top + .07, z + .12], color: '#9c2a18', wobble: .05 });
  sheetOn(2.0, 1.36, (g, a, b) => { if (SL) { g.fillStyle = ACC; g.fillRect(0, 0, a, b * .045) } else { g.strokeStyle = 'rgba(143,36,22,.55)'; g.lineWidth = 3; g.strokeRect(a * .035, a * .035, a * .93, b - a * .07) } g.textBaseline = 'top';
    put(g, D.ask.t, a * .10, b * .15, a * .80, { size: a * (D.ask.t.length > 90 ? .072 : D.ask.t.length > 45 ? .092 : .112), least: a * .05, most: 5, lead: 1.2, weight: SL ? 640 : 520, font: FONT.big }) },
    [x + .12, top + .115, z + .98], -.07, { lies: true, px: 340, color: '#fbf3e0' });                  // what it asks, written out in front of its envelope
  B.spot('you', [[x - w / 2, top, z - d / 2], [x + w / 2, top, z + 1.7]]) }

/* ---- where to stand ---- */
const sky = LOOK === 'space' ? 7.5 : LOOK === 'sea' ? 6.5 : 5.9, see = (name, pos, look, frame, o = {}) => B.shot(name, { pos, look, frame, fov: o.fov || 34, blur: o.blur ?? .012, focus: o.focus || look });
if (tall) {
  see('room', [.4, 4.9, 15], [-.75, 4.3, back], [[-3.6, 9.65, back], [2.1, 9.65, back], [-3.6, .1, back + 2.4], [2.1, .1, back + 2.4]]);
  see('found', [-.3, 5.0, 6], [-.75, 4.8, back], [[-3.75, 6.8, back], [2.25, 6.8, back], [-3.75, 2.85, back], [2.25, 2.85, back]], { blur: .02 });
  see('plan', [-.2, 2.2, 5], [-.75, 1.8, back], [[-3.6, 2.8, back], [2.1, 2.8, back], [-3.6, .6, back], [2.1, .6, back]], { blur: .02 });
  see('made', [-.8, 5.2, 4.4], [-1.1, .1, back + deep + .4], [[-3.6, .1, back + deep - .8], [1.0, .1, back + deep - .8], [-3.6, .1, back + deep + 1.7], [1.0, .1, back + deep + 1.7]], { blur: .02 });
  see('you', [.9, 4.4, 4.9], [1.1, .15, back + deep + 1.3], [[-.06, .1, back + deep + .1], [2.28, .1, back + deep + .1], [-.06, .1, back + deep + 2.4], [2.28, .1, back + deep + 2.4]], { blur: .04 });
  see('count', [-.4, 2.8, 4], [-.75, .3, back + 1.4], [[-3.5, .9, back + .5], [2.0, .9, back + .5], [-3.5, .1, back + 2.3], [2.0, .1, back + 2.3]], { blur: .03 });
} else {
  see('room', [1.6, 4.9, 11.5], [-.1, 2.6, back], [[-6.95, sky, back], [6.75, sky, back], [-6.4, .1, back + deep + .9], [6.4, .1, back + deep + .5]]);
  see('found', [4.7, 4.0, 5.2], [3.12, 3.95, back], [[SL ? -.8 : -.4, 5.95, back], [6.7, 5.95, back], [SL ? -.8 : -.4, few ? 3.0 : 2.0, back], [6.7, few ? 3.0 : 2.0, back]], { blur: .03 });
  see('plan', [-2.2, 2.1, 4.2], [-3.75, 1.75, back], [[-6.6, 2.4, back], [-.9, 2.4, back], [-6.6, .2, back], [-.9, .2, back]], { blur: .04 });
  see('made', [-3.4, 4.4, 4.6], [-4.0, .1, back + deep - .3], [[-6.6, .1, back + deep - 1.7], [-1.7, .1, back + deep - 1.7], [-6.6, .1, back + deep + .8], [-1.7, .1, back + deep + .8]], { blur: .03 });
  see('you', [-.9, 4.4, 3.9], [-1.05, .15, back + deep + .2], [[-2.5, .1, back + deep - 1.0], [.4, .1, back + deep - 1.0], [-2.5, .1, back + deep + 1.6], [.4, .1, back + deep + 1.6]], { blur: .04 });
  see('count', [1.0, 2.6, 4.6], [3.4, .3, back + 1.9], [[.1, .9, back + .7], [6.7, .9, back + .7], [.1, .1, back + 3.1], [6.7, .1, back + 3.1]], { blur: .05 });
}
B.drawn('the room');
