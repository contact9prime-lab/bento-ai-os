/* The Goals scene: a bento box seen from above, a compartment for each thing the person is after, and in it
   the count of how far they are. Drawn on the Stage's engine through B (goalbox.py says what stands where).
   `one` thing is drawn for each mark: finished ones are whole, the ones ahead are an outline or an empty
   place, so the picture can be read without its words. Nothing is drawn that isn't counted, but moss. */
const V = (a, b, c) => new T.Vector3(a, b, c), r = B.rnd, tall = B.tall, night = B.data.night, room = B.room, cells = B.data.cells;
const shape = Math.max(.35, Math.min(2.4, room.w / Math.max(1, room.h)));
const W = tall ? 9.5 : Math.max(12, Math.min(16.5, 8.4 * shape)), D = tall ? Math.max(10, Math.min(17.5, 9.5 / shape)) : 8.4, H = 1.1, t = .2;
const px = Math.min(room.w / (W + t), room.h / (D + t)), type = tall ? 1 : Math.max(.8, Math.min(1.35, px * W / 1230)), RED = '#8f2416';          // pixels to one unit, so the words get the room they need

B.look({ face: 'warm', accent: '#b8321a', vignette: night ? .6 : .35, ...(night ? { brightness: .56, saturation: .86 } : { brightness: 1.18 }) });
const R = Math.hypot(W, D) * .66;
if (night) B.light({ from: [-5, 15, 5], color: '#ffdcb0', power: 2.6, soft: .5, sky: '#31415f', skyPower: .5, center: [0, 0, 0], radius: R });
else B.window({ on: [0, 0, 0], from: [-.80, .46, -.40], radius: Math.max(11, R), wide: 17, high: 13, panes: [3, 3], leaves: true });
B.floor('linen', { wide: 500, deep: 500, color: night ? '#4a4038' : '#cfc5b4' });

/* ---- the box: black lacquer with a red rim ---- */
const wood = { color: '#1d1412', rough: .22 }, rects = [];
const wall = (x, z, w, d, h = H) => { B.box(w, h, d, 'plastic', { ...wood, at: [x, h / 2, z] }); B.box(w + .002, .035, d + .002, 'plastic', { color: '#6f1a13', rough: .25, at: [x, h + .012, z] }) };
B.box(W, .16, D, 'plastic', { ...wood, at: [0, .08, 0] });
wall(0, -D / 2, W + t, t); wall(0, D / 2, W + t, t); wall(-W / 2, 0, t, D); wall(W / 2, 0, t, D);
const seams = new Map;                                          // a wall shared by two compartments is one wall
for (const c of cells) {
  const [a, b, d, e] = c[tall ? 'tall' : 'wide'], q = { x0: -W / 2 + a * W, x1: -W / 2 + b * W, z0: -D / 2 + d * D, z1: -D / 2 + e * D };
  if (b < .999) { const k = 'x' + b.toFixed(3), s = seams.get(k) || { x: q.x1, a: q.z0, b: q.z1 }; s.a = Math.min(s.a, q.z0); s.b = Math.max(s.b, q.z1); seams.set(k, s) }
  if (e < .999) { const k = 'z' + e.toFixed(3), s = seams.get(k) || { z: q.z1, a: q.x0, b: q.x1 }; s.a = Math.min(s.a, q.x0); s.b = Math.max(s.b, q.x1); seams.set(k, s) }
  rects.push({ x0: q.x0 + (a < .001 ? .1 : .065), x1: q.x1 - (b > .999 ? .1 : .065), z0: q.z0 + (d < .001 ? .1 : .065), z1: q.z1 - (e > .999 ? .1 : .065) });
}
for (const s of seams.values()) s.x != null ? wall(s.x, (s.a + s.b) / 2, .13, s.b - s.a - .13, H * .86) : wall((s.a + s.b) / 2, s.z, s.b - s.a - .13, .13, H * .86);

/* ---- laying things out: as large as they fit, in rows, under the words ---- */
function lay(n, q, ratio, most) {                                // ratio: how much wider a place is than deep
  const w = q.x1 - q.x0 - .5, d = q.z1 - q.z0 - q.head - .3; let best = { s: 0 };
  for (let c = 1; c <= n; c++) { const k = Math.ceil(n / c), s = Math.min(w / c / ratio, d / k); if (s > best.s + 1e-6) best = { s, c, k } }
  const s = Math.min(best.s, most), c = Math.min(n, Math.max(best.c, Math.min(n, Math.floor(w / s / ratio)))), k = Math.ceil(n / c), step = Math.min(w / c, s * ratio * 1.12), down = Math.min(d / k, s * 1.12);
  const x0 = q.x0 + .25, z0 = q.z0 + q.head + Math.min(.5, Math.max(0, (d - down * k) * .28));
  return { s, at: i => [x0 + step * (i % c + .5), z0 + down * (Math.floor(i / c) + .5)] };
}
const each = (c, q, ratio, most, f) => { const L = lay(Math.max(1, c.of), q, ratio, most); for (let i = 0; i < c.of; i++) { const [x, z] = L.at(i); f(i, x, z, L.s, i < c.marks) } q.last = c.marks ? L.at(c.marks - 1) : null; q.end = c.of ? L.at(c.of - 1) : null };
const liner = (q, surf, color, o) => B.box(q.x1 - q.x0, .02, q.z1 - q.z0, surf, { color, ...o, at: [(q.x0 + q.x1) / 2, .18, (q.z0 + q.z1) / 2] });
const edge = (x, z, w, d, color) => { const e = [[-w / 2, -d / 2], [w / 2, -d / 2], [w / 2, d / 2], [-w / 2, d / 2], [-w / 2, -d / 2]].map(([a, b]) => [x + a, .2, z + b]); for (let i = 0; i < 4; i++) B.tube([e[i], e[i + 1]], .009, 'plain', { color }) };
const ring = (x, z, s, color) => { const g = new T.TorusGeometry(s, Math.max(.008, s * .09), 8, 34); g.rotateX(Math.PI / 2); B.mesh(g, 'plain', { color, at: [x, .195, z] }) };
const GLAZE = [['#5f8b7c', '#a9c3ab'], ['#2b4a86', '#6f8fc0'], ['#9c3a20', '#cf7a4a'], ['#6b5a86', '#a99ac0'], ['#8a6a2c', '#d0b06a'], ['#33564a', '#7fa38c']];
const COVER = ['#8f2416', '#2f4a6b', '#b08542', '#3c5a46', '#6b3550', '#d8cbb0', '#22262d', '#a5603a'];

/* ---- moss and stones ---- */
const mossy = B.custom('float f=fb(p*7.),q=n3(p*60.),h=n3(p*130.);c=mix(A,B,smoothstep(.3,.7,f))*(.62+.5*q);c=mix(c,C,smoothstep(.72,.95,h)*.5);bu=(q*.6+h*.4)*.05;ro=1.;', { color: '#4e5f2c', color2: '#7f8a3c', color3: '#b9b765', rough: 1 });
const lump = new T.SphereGeometry(1, 90, 60); { const p = lump.attributes.position; for (let k = 0; k < p.count; k++) { const x = p.getX(k), y = p.getY(k), z = p.getZ(k), n = 1 + .05 * Math.sin(x * 5 + z * 3) + .04 * Math.sin(z * 9 - x * 7) + .02 * Math.sin(x * 23) * Math.sin(z * 21); p.setXYZ(k, x * n, y * n, z * n) } lump.computeVertexNormals() }
const pebble = new T.SphereGeometry(1, 40, 26); { const p = pebble.attributes.position; for (let k = 0; k < p.count; k++) { const x = p.getX(k), y = p.getY(k), z = p.getZ(k); p.setXYZ(k, x * (1 + .06 * Math.sin(z * 3 + 1)), Math.sign(y) * Math.pow(Math.abs(y), .45), z * (1 + .05 * Math.sin(x * 4))) } pebble.computeVertexNormals() }

const DRAW = {
  /* a dry garden: the road is walked from the near corner to the far one */
  stones(c, q, seed) {
    const w = q.x1 - q.x0, z0 = q.z0 + q.head, d = q.z1 - z0, n = c.of, turns = d / w > .95 ? 2.5 : d / w > .6 ? 1.5 : 1, m = Math.min(w, d) * .14, pts = [];
    for (let i = 0; i <= 14; i++) { const u = i / 14, amp = w * .5 - m - w * .12; d / w > .55 ? pts.push(V((q.x0 + q.x1) / 2 - Math.cos(u * Math.PI * turns) * amp * (1 - .12 * u), 0, q.z1 - m * .9 - u * (d - m * 1.7))) : pts.push(V(q.x0 + m + u * (w - m * 2.2), 0, z0 + d * (.56 - .24 * Math.sin(u * Math.PI * 2)))) }
    const road = new T.CatmullRomCurve3(pts), long = road.getLength(), s = Math.min(.27, long / Math.max(1, n) * .5), near = road.getPoints(120);
    const mounds = []; for (let k = 0; k < 400 && mounds.length < Math.round(Math.min(6, w * d / 5.5)); k++) { const rad = (.36 + .52 * r(seed + k * 2.3)) * Math.min(1, w / 4.2), x = q.x0 + r(seed + k * 7.1) * w, z = z0 + .25 + r(seed + k * 3.7) * (d - .35); if (x - rad * 1.08 < q.x0 || x + rad * 1.08 > q.x1 || z + rad > q.z1 || z - rad < z0) continue; if (n && near.some(p => Math.hypot(p.x - x, p.z - z) < rad + s + .13) || mounds.some(o => Math.hypot(o[0] - x, o[1] - z) < o[2] + rad + .5)) continue; mounds.push([x, z, rad]) }
    const cx = (q.x0 + q.x1) / 2, cz = (q.z0 + q.z1) / 2, glsl = `float d=9.;${mounds.map(([x, z, a]) => `d=min(d,length(vec2(p.x-(${(x - cx).toFixed(3)}),p.z-(${(z - cz).toFixed(3)})))-${a.toFixed(3)});`).join('')}
 float a=smoothstep(.95,.55,d),line=mix(sin(p.x*30.+.5*sin(p.z*.9)*2.2),sin(d*30.),a),g=n3(p*90.),calm=smoothstep(${(z0 - cz - .35).toFixed(2)},${(z0 - cz + .15).toFixed(2)},p.z+.12*sin(p.x*1.3));line*=calm;bu=line*.018+g*.004;c=mix(A,B,.62+.5*line*.55+.18*(g-.5)+.2*(1.-calm));ro=.95;`;
    B.mesh(new T.BoxGeometry(w, .14, q.z1 - q.z0), B.custom(glsl, { color: '#cbb999', color2: '#efe4cb', rough: .95 }), { at: [cx, .2, cz] });
    mounds.forEach(([x, z, a], k) => { const o = B.mesh(lump, mossy, { at: [x, .2, z], turn: [0, k * 1.7 + seed, 0] }); o.scale.set(a, a * .52, a * .92) });
    const done = [], ahead = [], at = k => road.getPointAt((k + .5) / n);
    for (let k = 0; k < n; k++) { const p = at(k), a = r(k + 3), y = k < c.marks; (y ? done : ahead).push({ at: [p.x + (r(k) - .5) * s * .25, .3, p.z], turn: [0, r(k * 3) * 6.2, 0], size: [s * (.84 + a * .18), Math.max(.05, s * .32) + (y ? .02 : 0), s * (.72 + a * .16)] }) }
    if (done.length) B.many(pebble, B.surface('plastic', { color: RED, rough: .25 }), done);
    if (ahead.length) B.many(pebble, 'stone', ahead, { color: '#77726a', color2: '#55514b', scale: 5 });
    q.last = c.marks ? at(c.marks - 1).toArray().filter((_, i) => i !== 1) : null; q.end = n ? at(n - 1).toArray().filter((_, i) => i !== 1) : null;
  },
  parcels(c, q, seed) {
    liner(q, 'paper', '#f1e8d6'); const red = [RED, '#2f4a6b', '#3c5a46', '#8a6a2c', '#6b3550', RED][c.tint];
    each(c, q, 1.22, 1.15, (i, x, z, s, yes) => { const w = s * .96, d = s * .78, a = (r(i + 5 + seed) - .5) * .12, turn = [0, a, 0];
      if (yes) { const h = s * .36; B.box(w, h, d, 'paper', { color: red, at: [x, .19 + h / 2, z], turn }); B.box(w * 1.01, h * 1.02, d * .13, 'linen', { color: '#f3e7cd', at: [x, .191 + h / 2, z], turn }); B.box(w * .105, h * 1.025, d * 1.01, 'linen', { color: '#f3e7cd', at: [x, .191 + h / 2, z], turn }) }
      else { B.box(w, .05, d, 'paper', { color: '#e2d3b4', at: [x, .215, z], turn }); B.box(w * .93, .012, d * .91, 'paper', { color: '#d6c49f', at: [x, .245, z], turn }) } });
  },
  bowls(c, q, seed) {
    liner(q, 'clay', '#cdbba1'); const [a, b] = GLAZE[c.tint];
    each(c, q, 1, .95, (i, x, z, s, yes) => { const k = s * .42 / .19; if (yes) B.turned([[.085 * k, 0], [.09 * k, .03 * k], [.15 * k, .1 * k], [.19 * k, .22 * k]], B.surface('glaze', { color: a, color2: b, color3: '#d9c08f', seed: seed + i * 1.4, height: .22 * k, scale: 2.2 / k }), { at: [x, .19, z], thick: .02 * k }); else ring(x, z, s * .3, '#a58f70') });
  },
  pages(c, q, seed) {
    liner(q, 'cloth', '#56655c');
    each(c, q, .8, 1.5, (i, x, z, s, yes) => { const w = s * .66, d = s * .92, turn = [0, (r(i + seed) - .5) * .08, 0];
      if (!yes) return edge(x, z, w, d, '#e9d6b4');
      B.box(w, .02, d, 'paper', { color: '#fbf6ea', at: [x, .21, z], turn }); const g = new T.PlaneGeometry(w, d); g.rotateX(-Math.PI / 2); B.mesh(g, sheet((i + c.tint) % 5), { at: [x, .2225, z], turn }) });
  },
  books(c, q, seed) {
    liner(q, 'cloth', '#7b6a55');
    each(c, q, .8, 1.35, (i, x, z, s, yes) => { const w = s * .66, d = s * .9, h = Math.min(.24, s * .2) * (.8 + .5 * r(i + seed)), a = (r(i * 2 + seed) - .5) * .1, turn = [0, a, 0], k = COVER[Math.floor(r(i * 5 + seed) * COVER.length)], ink = k === '#d8cbb0' ? '#5a4635' : '#eadfc8';
      if (!yes) return edge(x, z, w, d, '#cdb994');
      B.box(w, h, d, 'linen', { color: k, at: [x, .19 + h / 2, z], turn }); B.box(w * .93, h * .76, d * 1.004, 'paper', { color: '#f3ead6', at: [x + w * .042, .19 + h / 2, z], turn });
      const p = B.painted(200, 280, (g, a, b) => { g.fillStyle = k; g.fillRect(0, 0, a, b); g.fillStyle = ink; const m = i % 3; if (m === 0) { g.fillRect(34, 50, 132, 9); g.fillRect(34, 70, 90, 9); g.fillRect(34, 236, 60, 6) } else if (m === 1) { g.beginPath(); g.arc(100, 118, 44, 0, 7); g.fill(); g.fillRect(50, 206, 100, 8) } else { g.lineWidth = 5; g.strokeStyle = ink; g.strokeRect(26, 26, 148, 228); g.fillRect(60, 122, 80, 9); g.fillRect(74, 142, 52, 7) } }), f = new T.PlaneGeometry(w * .985, d * .985); f.rotateX(-Math.PI / 2); B.mesh(f, p, { at: [x, .1925 + h, z], turn }) });
  },
  coins(c, q, seed) {
    liner(q, 'cloth', '#2b3040'); const g = new T.CylinderGeometry(1, 1, 1, 48), at = [], rim = [], hole = [];
    each(c, q, 1, .95, (i, x, z, s, yes) => { const a = s * .36, h = s * .11; if (!yes) return ring(x, z, a * .92, '#8d835f'); at.push({ at: [x, .19 + h / 2, z], size: [a, h, a], turn: [(r(i + seed) - .5) * .02, r(i) * 6, 0] }); const e = new T.TorusGeometry(a * .84, a * .045, 8, 40); e.rotateX(Math.PI / 2); rim.push(e.translate(x, .19 + h, z)); const m = new T.BoxGeometry(a * .56, .012, a * .56), k = r(i + seed) * 1.5, o = new T.BoxGeometry(a * .4, .016, a * .4); m.rotateY(k); o.rotateY(k); rim.push(m.translate(x, .192 + h, z)); hole.push(o.translate(x, .194 + h, z)) });
    const brass = B.surface('gold', { color: '#c8a052', rough: .38 }); for (const e of hole) B.mesh(e, 'plain', { color: '#20242f' }); if (at.length) B.many(g, brass, at); for (const e of rim) B.mesh(e, brass);
  },
  plants(c, q, seed) {
    liner(q, 'plaster', '#d9cdb4'); const leaf = new T.SphereGeometry(1, 14, 10), leaves = [];
    each(c, q, 1, 1.15, (i, x, z, s, yes) => { const a = s * .36, k = a / .19; B.turned([[.13 * k, 0], [.15 * k, .06 * k], [.185 * k, .2 * k], [.2 * k, .23 * k]], 'clay', { at: [x, .19, z], thick: .022 * k, color: '#a5613c', color2: '#c07c52' });
      const e = new T.CylinderGeometry(a * .9, a * .86, .02, 36); B.mesh(e, 'soil', { at: [x, .19 + a * .95, z] });
      if (yes) for (let j = 0, n = 7 + Math.floor(r(i + seed) * 4); j < n; j++) { const b = j * 2.4 + r(i) * 6, l = a * (.42 + .3 * r(i * 9 + j)), o = a * (.18 + .055 * j); leaves.push({ at: [x + Math.cos(b) * o, .19 + a * (1.25 + .5 * r(j + i) - .03 * j), z + Math.sin(b) * o], turn: [0, -b, .35], size: [l, a * .05, l * .46] }) } });
    if (leaves.length) B.many(leaf, 'leaf', leaves, { color: '#46642f', color2: '#86a04c', scale: 5 });
  },
  blocks(c, q, seed) {
    liner(q, 'paper', '#b9b3a6'); const tone = ['#b98a58', '#c79a68', '#a87a4a', '#d0a877'];
    each(c, q, 1.3, 1.0, (i, x, z, s, yes) => { const w = s * 1.16, d = s * .84, h = Math.min(.5, s * .42); if (!yes) return edge(x, z, w * .92, d * .9, '#8d8676'); B.box(w * .95, h, d * .93, 'wood', { color: tone[i % 4], color2: '#d9b98a', scale: 2.2, seed: i + seed, rough: .6, at: [x, .19 + h / 2, z], turn: [0, (r(i + seed) - .5) * .03, 0] }) });
  },
  letters(c, q, seed) {
    liner(q, 'cloth', '#2d3a4c'); const waits = c.kind === 'mail', n = c.of;
    const one = (x, y, z, s, a, seal) => { const w = s, d = s * .61, turn = [0, a, 0]; B.box(w, .035, d, 'paper', { color: '#f6efe0', at: [x, y, z], turn }); const f = new T.Shape(); f.moveTo(-w / 2, -d / 2); f.lineTo(w / 2, -d / 2); f.lineTo(0, d * .14); const g = new T.ExtrudeGeometry(f, { depth: .012, bevelEnabled: false }); g.rotateX(Math.PI / 2); B.mesh(g, 'paper', { color: '#ece1cb', at: [x, y + .032, z], turn });
      if (!seal) return; const k = new T.SphereGeometry(s * .068, 34, 18), p = k.attributes.position; for (let i = 0; i < p.count; i++) { const X = p.getX(i), Z = p.getZ(i), b = Math.atan2(Z, X), e = 1 + .08 * Math.sin(b * 5 + 1) + .05 * Math.sin(b * 9); p.setX(i, X * e); p.setZ(i, Z * e) } k.computeVertexNormals(); const o = B.mesh(k, 'plastic', { color: '#a92a18', rough: .3, at: [x + Math.sin(a) * d * .14, y + .04, z + Math.cos(a) * d * .14] }); o.scale.y = .4 };
    if (waits) { const w = q.x1 - q.x0, d = q.z1 - q.z0 - q.head, s = Math.min(w * .66, d * .98, 2.4); for (let k = 0; k < n; k++) { const u = n > 1 ? k / (n - 1) - .5 : 0; one((q.x0 + q.x1) / 2 + u * Math.min(.5, w * .16) * (n > 2 ? 1.4 : 1), .21 + k * .05, q.z1 - d * .47 - u * Math.min(.5, d * .22), s, .12 - k * .24 + (k > 1 ? .2 * (k % 2) : 0), true) } return }
    each(c, q, 1.4, 1.1, (i, x, z, s, yes) => yes ? one(x, .21, z, s * 1.2, (r(i + seed) - .5) * .12, true) : edge(x, z, s * 1.12, s * .68, '#7f8ea3'));
  },
};
const FACE = {}, sheet = k => FACE[k] = FACE[k] || B.painted(320, 460, (g, w, h) => {
  g.fillStyle = '#fbf6ea'; g.fillRect(0, 0, w, h); const line = (y, n, m = 26) => { g.fillStyle = '#d9cdb8'; for (let i = 0; i < n; i++) g.fillRect(m, y + i * 26, w - 2 * m - (i % 3) * 46, 11) };
  if (k === 0) { g.fillStyle = '#a92a18'; g.fillRect(26, 30, 268, 150); line(212, 6) }
  if (k === 1) for (let i = 0; i < 6; i++) { g.fillStyle = ['#caa77b', '#8d5f38', '#e6c99a'][i % 3]; g.fillRect(26 + (i % 2) * 140, 30 + Math.floor(i / 2) * 136, 126, 118) }
  if (k === 2) { g.fillStyle = '#5b7f73'; g.beginPath(); g.arc(160, 130, 90, 0, 7); g.fill(); line(258, 6) }
  if (k === 3) { g.fillStyle = '#3a2c22'; g.fillRect(26, 34, 170, 24); line(86, 13) }
  if (k === 4) { g.fillStyle = '#2f4a6b'; for (let i = 0; i < 5; i++) g.fillRect(38 + i * 52, 210 - (i * 29 + 40), 34, i * 29 + 40); line(250, 7) }
});

/* ---- each compartment, and the way inside it ---- */
const F = [[-W / 2, -D / 2], [W / 2, -D / 2], [-W / 2, D / 2], [W / 2, D / 2]].map(([x, z]) => [x * 1.012, H * .4, z * 1.012]);
B.shot('box', { pos: [0, tall ? 60 : 40, tall ? 12 : 9.5], look: [0, 0, .1], fov: 14, blur: 0, frame: F });
cells.forEach((c, i) => {
  const q = rects[i], w = q.x1 - q.x0, d = q.z1 - q.z0, m = Math.max(w, d) * (c.thing === 'stones' ? 1 : c.kind === 'mail' ? 1.9 : 1.45), said = { shots: [c.ref] };
  q.head = Math.min(d * .5, (c.kind === 'new' ? 236 : c.acts && !tall ? 160 : 96) * type / px); (DRAW[c.thing] || DRAW.stones)(c, q, 1 + c.tint * 3.1);
  B.spot(c.ref, [[q.x0, .2, q.z0], [q.x1, .2, q.z0], [q.x0, .2, q.z1], [q.x1, .2, q.z1]]);
  const cx = (q.x0 + q.x1) / 2, cz = (q.z0 + q.z1) / 2, deep = Math.min(1, d / 5);
  B.shot(c.ref, { pos: [cx - w * .2, 1.25 + m * .19, q.z1 + .25 - d * .06 + (c.thing === 'stones' ? 0 : m * .1)], look: [cx - w * .02, .05, cz - d * .02 + deep * .2], fov: 50, blur: .02, focus: [cx, .3, cz + d * .1], tall: { pos: [cx - w * .06, 2.1 + m * .5, q.z1 + m * .16], look: [cx, 0, cz + d * .04], fov: 46 } });
  // on a road the ends are worth a name; anywhere else the words beside the picture have already said it
  if (B.data.names && c.thing === 'stones' && c.now && q.last && c.marks) B.label([q.last[0], .9, q.last[1]], c.now, 'now', { ...said, big: true });
  if (B.data.names && c.thing === 'stones' && c.ends[0] && q.end && c.marks < c.of) B.label([q.end[0], .35, q.end[1]], c.ends[0], c.ends[1], said);
});
B.drawn('the box');
