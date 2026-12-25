// "What happens on Mars?" Real pictures exist, so they are the answer: you stand in one of them and the rest hang in front of you.
B.look({ face: 'news', accent: '#bfe0ff', ink: 'light', vignette: .25 });
B.light({ from: [.5, .7, .6], power: 2.4, sky: '#9fc4e8', skyPower: 1.1, center: [0, 1, -9], radius: 8 });
await B.backdrop('ground');
const hang = [['sunset', 'The sunset is blue.', 'dust lets the blue light through', [0, .12, 1, .86], -3.1, .16], ['avalanche', 'Cliffs fall, and we saw it happen.', 'four avalanches in one picture', [.29, .052, .985, .69], 0, .02], ['devils', 'The wind has shape.', 'dust devils crossing a crater', [.40, .06, .84, .98], 3.1, -.14]];
const up = [];
for (const [name, t, s, crop, x, turn] of hang) { const p = await B.print(name, { wide: 2.3, crop, at: [x, 1.75, -9.8], turn: [0, turn, 0] }); B.label([x, 1.75 - p.high / 2 - .06, -9.7], t, s, { below: true, shots: ['Gale Crater', t.replace(/\.$/, '')] }); up.push({ p, x, turn }) }
B.words({ title: 'What happens on Mars.', text: 'You’re standing in Gale Crater, behind the Curiosity rover. The view is two of its photographs, joined and coloured by NASA.', clear: 'top', ask: 'Take me closer to the avalanche', button: 'Go' });
B.shot('Gale Crater', { pos: [0, .55, 1.2], look: [0, .55, -10], fov: 34, blur: .01, focus: 11, frame: B.tall ? [[-1.4, 2.8, -9.8], [1.4, 2.8, -9.8], [0, -1.6, -9.8]] : [[-4.4, 2.7, -9.8], [4.4, 2.7, -9.8], [0, -2.2, -9.8]] });
hang.forEach(([, t], i) => { const { x, turn, p } = up[i], y = 1.75; B.shot(t.replace(/\.$/, ''), { pos: [x * .72 + turn * 4, 1.6, -5.2], look: [x, y, -9.8], fov: 36, frame: [[x - p.wide * .52, y + p.high * .56, -9.8], [x + p.wide * .52, y + p.high * .56, -9.8], [x, y - p.high * .56 - .3, -9.8]] }) });
