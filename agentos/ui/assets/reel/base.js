/* The small sums every part of a reel shares: easing, chance that is the same every time, colour, a canvas, the typefaces. */
export const clamp = (v, a = 0, b = 1) => v < a ? a : v > b ? b : v, lerp = (a, b, u) => a + (b - a) * u;
export const seg = (t, a, b) => clamp((t - a) / (b - a || 1e-6));
export const out3 = u => 1 - Math.pow(1 - u, 3), out5 = u => 1 - Math.pow(1 - u, 5), in3 = u => u * u * u, io = u => u < .5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2;
export const spring = (t, f = 2.6, d = 7.5) => t <= 0 ? 0 : 1 - Math.exp(-d * t) * Math.cos(f * 2 * Math.PI * t * .5);
export const rnd = n => { const x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x) };
export const mix = (a, b, u) => { const p = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16)), x = p(a), y = p(b); return '#' + x.map((v, i) => Math.round(lerp(v, y[i], u)).toString(16).padStart(2, '0')).join('') };
export const rgba = (h, a) => `rgba(${[1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16)).join(',')},${a})`;
export const light = h => { const [r, g, b] = [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16) / 255); return .2126 * r + .7152 * g + .0722 * b };
export function cv(w, h) { const c = document.createElement('canvas'); c.width = Math.max(1, Math.round(w)); c.height = Math.max(1, Math.round(h)); return c }
export const TYPE = { plain: 'ReelInter, Inter, system-ui, sans-serif', tall: 'ReelAnton, Anton, Impact, sans-serif', italic: 'ReelFraunces, Georgia, serif', hand: 'ReelBrush, cursive' };
export const face = (g, k, size, w = 600) => { g.font = `${k === 'italic' ? 'italic ' : ''}${k === 'tall' || k === 'hand' ? 400 : w} ${size}px ${TYPE[k]}`; try { g.letterSpacing = (k === 'plain' ? -size * .028 : k === 'italic' ? -size * .02 : 0) + 'px' } catch (e) { } };
