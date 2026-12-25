// "How did the shop do this week?" The world is the shop's own table: the week's fruit laid out, one piece for every 3 kilos.
B.look({ face: 'warm', accent: '#a03a12' });
B.window({ on: [0, 0, 0], from: [-.72, .52, -.46], radius: 9, wide: 15, high: 11, panes: [3, 3] });
B.floor('linen', { wide: 60, deep: 40, color: '#e2d6bf' });
const each = B.value('piece'), rows = [['onion', 'Onions', .60], ['sweetpotato', 'Sweet potatoes', .92], ['apple', 'Apples', .62], ['avocado', 'Avocados', .74], ['lime', 'Limes', .50]];
// on a phone a long row folds, so the pieces stay big enough to see
const fold = B.tall ? 10 : 40, step = .56, x0 = B.tall ? -2.2 : -5.4; let z = 0, far = 0;
for (const [id, name, size] of rows) {
  const g = await B.model(id), sold = B.value(id + '_sold') / each, bin = B.value(id + '_bin') / each, r = z; let k = 0, x = 0;
  const lay = (n, tint) => { for (let q = 0; q < n; q++, k++) { if (x >= fold) { x = 0; z += .72 } far = Math.max(far, x); B.clone(g, { fit: size, at: [x0 + x * step, 0, z + (B.rnd(z * 31 + k) - .5) * .08], turn: B.rnd(z * 17 + k) * 6.3, tint }); x++ } };
  lay(sold); if (bin) { x += B.tall ? .4 : 1.2; if (x + bin > fold) { x = 0; z += .72 } } const a = x; lay(bin, '#6b5038');
  B.label([x0 - (B.tall ? .3 : .5), .1, B.tall ? r - .62 : r], name, `${B.fact(id + '_sold').value} kg sold`, { flat: B.tall ? 'right' : 'left' });
  if (bin > 3) { const l = x0 + a * step - .3, q = x0 + x * step - .25; B.tube([[l, .02, z + .42], [q, .02, z + .42]], .018, 'plain', { color: '#a03a12' }); B.label([(l + q) / 2, 0, z + .45], `${B.fact(id + '_bin').value} kg thrown away`, 'more than everything else together', { big: true, below: true }) }
  z += B.tall ? 1.5 : 1.15;
}
B.words({ title: 'One avocado in four goes in the bin.', text: `Everything that crossed the counter this week. Each piece is ${each} kilos.`, clear: 'top', ask: 'What if I order a quarter less on Tuesdays?', button: 'Try it' });
const w = x0 - (B.tall ? .4 : 2.4), e = x0 + far * step + .4, m = (w + e) / 2;
B.shot('The week', { pos: [m, 26, z / 2 + (B.tall ? 9 : 12)], look: [m, 0, z / 2 - .4], fov: 24, blur: .07, frame: [[w, 0, -.9], [e, 0, -.9], [w, 0, z - .4], [e, 0, z - .4]] });
B.drawn('the table', 'the light');
