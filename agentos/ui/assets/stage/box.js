/* The Goals scene: a bento box seen from above, a compartment for each thing the person is after, and in it
   the count of how far they are. Drawn on the Stage's engine through B (goalbox.py says what stands where).
   `one` thing is drawn for each mark: finished ones are whole, the ones ahead are an outline or an empty
   place, so the picture can be read without its words. Nothing is drawn that isn't counted, but moss. */
const tall = B.tall, night = B.data.night, room = B.room, cells = B.data.cells;
const shape = Math.max(.35, Math.min(2.4, room.w / Math.max(1, room.h)));
const W = tall ? 9.5 : Math.max(12, Math.min(16.5, 8.4 * shape)), D = tall ? Math.max(10, Math.min(17.5, 9.5 / shape)) : 8.4, H = 1.1, t = .2;
const px = Math.min(room.w / (W + t), room.h / (D + t)), type = tall ? 1 : Math.max(.8, Math.min(1.35, px * W / 1230));          // pixels to one unit, so the words get the room they need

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
