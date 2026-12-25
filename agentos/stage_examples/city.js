// "What's the most popular food in Florence, and where?" The world is the city itself, at dusk; the answer is a place in it.
B.look({ face: 'city', accent: '#ffd9a0', ink: 'light', vignette: .35 });
const c = await B.place('florence'), shop = c.find('Da Nerbone'), dome = c.find('Cattedrale di Santa Maria del Fiore');
const [x, , z] = shop.at, D = dome.at, away = [x - D[0], z - D[2]].map(v => v / Math.hypot(x - D[0], z - D[2]));
B.outdoor({ hour: 'sunset', from: [-away[0] - .9 * away[1], 0, -away[1] + .9 * away[0]], center: shop.at, radius: 900, haze: 3200 });
c.lights(shop, ...c.near(shop, 60).slice(0, 14)).build({ style: 'old', hills: true });
const way = c.route(dome, shop); c.path(way.points, { wide: 2.2, step: 9 });
c.people(way.points.flatMap((p, i) => Array.from({ length: 6 }, (_, j) => [p[0] + 14 * (B.rnd(i * 7 + j) - .5), 0, p[2] + 14 * (B.rnd(i * 5 + j * 3) - .5)])));
B.words({ title: 'The lampredotto sandwich.', text: `Tripe, slow-cooked and served in its broth. ${shop.name} is ${way.minutes} minutes on foot from the Duomo.`, clear: 'top', ask: 'What’s in the lane beside it?', button: 'Go there' });
B.label([x, 16, z], shop.name, 'inside the central market', { big: true }); B.label([D[0], 92, D[2]], 'The Duomo', `${way.metres} m away`);
// low enough that the horizon and the hills are in the picture, high enough to see the way
B.shot('The city', { pos: [x + away[0] * 330, 150, z + away[1] * 330], look: [D[0], 40, D[2]], fov: 38, blur: .004, focus: 400, frame: [[x, 0, z], [D[0], 150, D[2]], [D[0] + 260, 60, D[2]], [D[0] - 200, 60, D[2]]] });
B.shot('The market', { pos: [x - 150, 95, z - 95], look: [x, 6, z], fov: 34, blur: .03 });
