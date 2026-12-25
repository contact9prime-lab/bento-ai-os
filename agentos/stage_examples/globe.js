// "Where does our coffee come from?" The world is the sea it crosses. A country's height is what it sent.
B.look({ face: 'news', accent: '#ffcf8a', vignette: .4 });
B.outdoor({ hour: 'golden', from: [-.8, 0, -.35], center: [0, 0, 0], radius: 62, clouds: .6 });
const from = ['Brazil', 'Colombia', 'Ethiopia'], top = Math.max(...from.map(n => B.value(n.toLowerCase())));
const m = B.map({ west: -92, east: 52, south: -36, north: 62, countries: Object.fromEntries(from.map(n => [n, { color: '#b4552a', lift: 5.5 * B.value(n.toLowerCase()) / top }])) });
const home = [-4.5, 50.4], legs = { Brazil: [[-41, -25], [-34, -8], [-26, 14], [-14, 40], home], Colombia: [[-75.5, 10.4], [-62, 19], [-34, 38], [-12, 48], home], Ethiopia: [[43, 11.6], [39, 20], [33, 29], [32, 32], [18, 35], [-4, 36], [-11, 41], home] };
for (const n of from) { m.path(legs[n], { wide: .5, color: '#ffe0b0', glow: .5 }); const [a, b] = m.middle(n); B.label(m.at(a, b, .6), n, `${B.value(n.toLowerCase())} sacks`, { big: B.value(n.toLowerCase()) === top }) }
B.label(m.at(...home, .5), 'Home', 'one roastery, three roads');
B.words({ title: 'Two thirds of your coffee crosses one sea.', text: 'Each country stands as high as the sacks it sent this year.', clear: 'top', ask: 'What if the Brazil harvest is late?', button: 'Show me' });
B.shot('The whole way', { pos: [4, 66, 78], look: [2, 0, 4], fov: 34, blur: .06, frame: m.corners(-84, 46, -26, 53),
  // on a phone the sea runs up the screen: you stand behind Brazil and look towards home
  tall: { pos: [-58, 44, 44], look: m.at(-22, 14), frame: [m.at(-76, 6), m.at(-42, -26), m.at(...home, 4), m.at(42, 10)] } });
B.shot('Brazil', { pos: [-34, 20, 62], look: m.at(-50, -12), fov: 34, blur: .08 });
