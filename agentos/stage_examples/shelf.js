// "How is the pottery class filling up?" The world is a potter's shelf: 40 spots, one bowl for every booking.
B.look({ face: 'warm', accent: '#b9552a' });
B.window({ on: [1.8, 2.1, 0], from: [-.70, .50, .62], radius: 10, wide: 12, high: 8, leaves: true });
B.mesh(new T.PlaneGeometry(60, 40), 'plaster', { casts: false });

const X = i => -3.1 + (i % 10) * 1.08, Y = [4.55, 2.95, 1.35, -.25];
Y.forEach((y, k) => {
  B.box(11.2, .13, 1.35, 'wood', { at: [1.76, y - .065, .70], seed: k });
  for (const x of [-3.5, 7]) { B.box(.05, .72, .05, 'iron', { at: [x, y - .49, .03] }); B.tube([[x, y - .8, .06], [x, y - .16, 1.05]], .022, 'iron') }
});
// a pencilled ring for every place, so the empty ones can be counted
B.many(new T.RingGeometry(.205, .218, 40).rotateX(-Math.PI / 2), new T.MeshBasicMaterial({ color: '#3a2414', transparent: true, opacity: .5, depthWrite: false }),
  Array.from({ length: B.value('goal') }, (_, i) => ({ at: [X(i), Y[Math.floor(i / 10)] + .002, .78] })), { casts: false });

const glazes = { parents: ['#7c9a83', '#c0cba9', '#cfae78'], cards: ['#26417a', '#5a7cb0', '#ab9d88'], ads: ['#8d4526', '#c07844', '#6f4128'] };
let i = 0;
const bowl = (kind) => {
  const s = i * 7.3 + 1, h = .42 + .07 * (B.rnd(s) - .5), r = .43 + .035 * (B.rnd(s + 3) - .5), g = glazes[kind];
  B.turned([[.18, 0], [.19, .045], [r * .78, h * .42], [r, h]], g ? B.surface('glaze', { color: g[0], color2: g[1], color3: g[2], seed: i * 1.37, height: h, scale: 1 }) : B.surface('wetclay', { seed: i }),
    { at: [X(i) + (B.rnd(s + 8) - .5) * .05, Y[Math.floor(i / 10)], .78 + (B.rnd(s + 9) - .5) * .06], turn: [0, B.rnd(s + 5) * 6.3, 0], thick: .045, wobble: .012, seed: s });
  if (!g) B.box(.17, .27, .006, 'paper', { at: [X(i) + .16, Y[Math.floor(i / 10)] + .13, 1.24], turn: [.1, .15, -.1], color: '#f0e6cf' });
  i++;
};
const first = {};
for (const k of ['parents', 'cards', 'ads', 'waiting']) { first[k] = [X(i) - .1, Y[Math.floor(i / 10)] - .13, 1.38]; for (let n = B.value(k); n > 0; n--) bowl(k) }

B.words({
  title: `${B.fact('booked').value} of ${B.fact('goal').value} places, and the shelf is filling.`, text: 'Every bowl is a booking. The colour is what brought it in.', clear: 'left',
  notes: [{ title: 'Working on now', text: B.fact('now').value }, { title: 'What it believes', text: 'Parents answer other parents, so it’s asking two more schools.' }, { title: 'Four behind', text: `${B.fact('due').value} were due by today. The last day is ${B.fact('end').value}.` }],
  ask: 'Three replies are ready. Send them?', button: 'Read them',
});
const tag = (k, t, s) => B.label(first[k], t, s, { below: true });
tag('parents', 'The school parents’ group, 10', 'two messages, no cost'); tag('cards', 'Café and shop windows, 6', 'four cards'); tag('ads', 'Paid ads, 3', '$60 spent, so it stopped'); tag('waiting', 'Three wait for your yes', 'replies to people who asked');

B.shot('The shelf', { pos: [-1.3, 3.9, 18.6], look: [1.7, 2.1, .5], fov: 30, blur: .09, focus: [1.7, 3, 1], frame: [[-3.9, 5.2, .7], [7.5, 5.2, .7], [-3.9, -.5, 1.3], [7.5, -.5, 1.3]],
  tall: { pos: [-3, 4.2, 13], look: [-.8, 3, .5], frame: [[-3.8, 5.2, .7], [2.4, 5.2, .7], [-3.8, 1, 1.3], [2.4, 1, 1.3]] } });
B.shot('What’s waiting', { pos: [-3.8, 2.9, 5.6], look: [-2.3, 1.5, .8], fov: 34, blur: .06, focus: [-2.9, 1.6, 1] });
B.drawn('the room', 'the bowls');
