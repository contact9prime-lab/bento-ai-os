/* What things do in a shot. A clock rings, a ship sails, a bulb flickers on, a hammer comes down: each object has a way of
   moving that is its own (WAYS), worked out from the time and the beat alone, so the same frame comes out for the same moment.
   `ON` is the shot being drawn; reel.js sets it before a look paints, so every look gets this without knowing about it. */
import { clamp, lerp, seg, out3, out5, io, spring, rnd, rgba } from './base.js';
export const ON = { s: null, u: 0, t: 0, beat: .5, V: null, ink: '#15120f', full: false };
const W = (way, names) => names.split(' ').map(n => [n, way]);
export const WAYS = Object.fromEntries([
  ...W('ring', 'clock phone watch wristwatch'), ...W('sail', 'ship whale lifebuoy duck'), ...W('glow', 'bulb candle lantern oillamp streetlamp searchlight projector'),
  ...W('step', 'boots elephant lion horse gnome wheelchair guard'), ...W('hop', 'football baseball apple lemon avocado bananas box crate basket suitcase'), ...W('roll', 'wheel barrel tape spinning film'),
  ...W('steam', 'tea coffeecart pot pan bowl croissant'), ...W('pour', 'watering bucket jerrycan wine sprayer'), ...W('strike', 'hammer sledge katana saw wrench stapler chess'),
  ...W('shout', 'megaphone radio transmitter television cassette ukulele gamepad'), ...W('grow', 'plant ladder'), ...W('shine', 'trophy chest till cake glass spectacles medical compass'), ...W('flash', 'camera'),
  ...W('shake', 'warning barrier extinguisher trash cannon generator'), ...W('float', 'spacecraft moonrock hat')]);
const near = (u, beat) => { const k = u / beat; return (k - Math.floor(k)) * beat };       // seconds since the last beat
/* how it is moved now: how far (in its own sizes), how much turned, how big each way */
export function act(name, d, i) {
  const { beat, full } = ON, way = WAYS[name] || 'rest', b = near(d, beat), hitb = Math.exp(-b * 9), half = Math.floor(d / beat), m = { dx: 0, dy: 0, turn: 0, sx: 1, sy: 1, way }; if (d <= 0) return m; const up = 1 + (full ? .035 : .018) * hitb; m.sx = m.sy = up;
  if (way === 'ring') { const on = d > .45 && half % 4 < 2 ? 1 : 0; m.turn = on * Math.sin(d * 74) * .055; m.dy = -on * .012 * Math.abs(Math.sin(d * 37)) }
  else if (way === 'sail') { m.dx = lerp(-.10, .10, io(clamp(d / 5))) + Math.sin(d * .9) * .015; m.dy = Math.sin(d * 1.9) * .022; m.turn = Math.sin(d * 1.9 + .8) * .045 }
  else if (way === 'step') { const s = half % 2 ? 1 : -1, a = Math.sin(clamp(b / beat) * Math.PI); m.dy = -.05 * a; m.turn = s * .05 * a; m.dx = s * .012 * a }
  else if (way === 'hop') { const a = clamp(b / beat), h = 4 * a * (1 - a); m.dy = -.10 * h; const q = Math.exp(-b * 16) * .11; m.sy = 1 - q + .03 * h; m.sx = 1 + q * .7 }
  else if (way === 'roll') { const p = out3(clamp(d / 1.3)); m.dx = (1 - p) * -1.1; m.turn = p * 6.283 + d * .16 - .2 }
  else if (way === 'pour') { const p = io(seg(d, .4, .95)); m.turn = -.42 * p + Math.sin(d * 5) * .012 * p; m.dy = -.05 * p }
  else if (way === 'strike') { const c = (d - .25) / (beat * 2), k = c - Math.floor(c), a = c < 0 ? 0 : k < .62 ? -.42 * io(k / .62) : k < .72 ? lerp(-.42, .12, (k - .62) / .1) : lerp(.12, 0, out5((k - .72) / .28)); m.turn = a; m.hit = c >= 0 && k >= .72 ? (k - .72) * beat * 2 : 9 }
  else if (way === 'shout') { m.sx = m.sy = 1 + .07 * hitb; m.turn = Math.sin(half * 2.4) * .03 * hitb }
  else if (way === 'grow') { const p = spring(d, 1.5, 4.5); m.sy = clamp(p, .02, 1.2); m.sx = .6 + .4 * m.sy; m.turn = Math.sin(d * 1.6) * .025 }
  else if (way === 'shake') { const on = Math.exp(-b * 6); m.turn = Math.sin(d * 52) * .03 * on; m.dx = Math.sin(d * 61) * .008 * on }
  else if (way === 'float') { m.dy = Math.sin(d * 1.3 + i) * .035 - .02; m.turn = Math.sin(d * .8 + i) * .07 }
  else if (way === 'glow') m.lit = d < .55 ? (Math.floor(d * 22) % 3 ? 0 : .8) : .82 + .18 * hitb;
  else m.turn = Math.sin(d * 1.1 + i) * .012;
  return m;
}
/* what comes off it: drawn round the object, in the look's own ink. x,y its middle; w,h its size */
export function aura(g, m, d, x, y, w, h, back) {
  const { beat, ink, V } = ON, C = V.accent, way = m.way, line = Math.max(3, w * .011), b = near(d, beat); g.save(); g.lineCap = 'round'; g.lineWidth = line; g.strokeStyle = ink;
  if (back) {
    if (way === 'glow' && m.lit > .05) { const r = Math.max(w, h) * .95, G = g.createRadialGradient(x, y - h * .16, 4, x, y - h * .16, r); G.addColorStop(0, `rgba(255,214,120,${.62 * m.lit})`); G.addColorStop(.4, `rgba(255,190,80,${.22 * m.lit})`); G.addColorStop(1, 'rgba(255,190,80,0)'); g.fillStyle = G; g.fillRect(x - r, y - h * .16 - r, r * 2, r * 2); g.strokeStyle = rgba('#ffc24a', .85 * m.lit); for (let i = 0; i < 12; i++) { const a = i / 12 * 6.283 + d * .25, q = r * .62, l = r * (.09 + .05 * Math.sin(i * 2.6 + d * 5)); g.beginPath(); g.moveTo(x + Math.cos(a) * q, y - h * .16 + Math.sin(a) * q); g.lineTo(x + Math.cos(a) * (q + l), y - h * .16 + Math.sin(a) * (q + l)); g.stroke() } }
    if (way === 'shine') { const r = Math.max(w, h) * .7; g.globalAlpha = .5 * clamp(d * 2); g.strokeStyle = C; for (let i = 0; i < 16; i++) { const a = i / 16 * 6.283 + d * .18; g.beginPath(); g.moveTo(x + Math.cos(a) * r, y + Math.sin(a) * r); g.lineTo(x + Math.cos(a) * r * (i % 2 ? 1.12 : 1.22), y + Math.sin(a) * r * (i % 2 ? 1.12 : 1.22)); g.stroke() } }
  } else {
    if (way === 'ring' && d > .45 && Math.floor(d / beat) % 4 < 2) for (const k of [-1, 1]) for (let i = 0; i < 3; i++) { g.globalAlpha = .8 - i * .22; g.beginPath(); g.arc(x + k * w * .34, y - h * .30, w * (.16 + i * .075 + (d * 6 % 1) * .02), k > 0 ? -1.0 : 2.5, k > 0 ? .5 : 4.1); g.stroke() }
    if (way === 'shout') for (let i = 0; i < 3; i++) { const p = ((d / beat + i / 3) % 1); g.globalAlpha = (1 - p) * .75; g.beginPath(); g.arc(x - w * .30, y - h * .05, w * (.24 + p * .42), 2.5, 3.8); g.stroke() }
    if (way === 'steam') for (let i = 0; i < 4; i++) { const p = ((d * .42 + i * .27) % 1), X = x + (i - 1.5) * w * .11; g.globalAlpha = Math.sin(p * 3.14) * .55; g.lineWidth = line * 1.7; g.beginPath(); for (let k = 0; k <= 10; k++) { const q = k / 10, yy = y - h * (.44 + p * .26 + q * .16); g.lineTo(X + Math.sin(q * 5 + d * 2.4 + i * 2) * w * .022, yy) } g.stroke() }
    if (way === 'pour' && d > .8) for (let i = 0; i < 16; i++) { const p = ((d * 1.5 + rnd(i) * 1) % 1); g.globalAlpha = .85 * (1 - p); g.fillStyle = i % 3 ? C : ink; g.beginPath(); g.ellipse(x - w * (.50 + rnd(i * 3) * .13 + p * .06), y - h * .10 + p * p * h * .72, line * 1.1, line * 2, .1, 0, 7); g.fill() }
    if (way === 'strike' && m.hit < .3) { const p = m.hit / .3; g.globalAlpha = 1 - p; for (let i = 0; i < 9; i++) { const a = -2.9 + i * .36, r = w * (.18 + p * .34); g.strokeStyle = i % 2 ? C : ink; g.beginPath(); g.moveTo(x - w * .24 + Math.cos(a) * r, y + h * .34 + Math.sin(a) * r); g.lineTo(x - w * .24 + Math.cos(a) * r * 1.35, y + h * .34 + Math.sin(a) * r * 1.35); g.stroke() } }
    if (way === 'sail') for (let i = 0; i < 3; i++) { g.globalAlpha = .55 - i * .12; g.beginPath(); for (let k = 0; k <= 24; k++) { const q = k / 24; g.lineTo(x + (q - .5) * w * (1.15 - i * .16), y + h * (.485 + i * .055) + Math.sin(q * 19 + d * (3 + i) + i) * h * .012) } g.stroke() }
    if (way === 'shine' || way === 'flash') for (let i = 0; i < 6; i++) { const p = ((d * .8 + rnd(i * 5)) % 1), k = Math.sin(p * 3.14), a = rnd(i * 7 + Math.floor(d * .8 + rnd(i * 5))) * 6.28, r = Math.max(w, h) * (.36 + rnd(i * 2) * .2); star4(g, x + Math.cos(a) * r, y + Math.sin(a) * r * .8, w * .055 * k, i % 2 ? C : ink) }
    if (way === 'roll' && d < 1.2) for (let i = 0; i < 5; i++) { g.globalAlpha = .5 * (1 - d / 1.2); g.beginPath(); g.moveTo(x - w * (.58 + rnd(i) * .12), y - h * .3 + i * h * .16); g.lineTo(x - w * (.82 + rnd(i * 3) * .22), y - h * .3 + i * h * .16); g.stroke() }
    if (way === 'step' && b < .16) { g.globalAlpha = .6 * (1 - b / .16); for (const k of [-1, 1]) { g.beginPath(); g.ellipse(x + k * w * .3, y + h * .49, w * (.05 + b), h * .014, 0, 0, 7); g.stroke() } }
  } g.restore();
}
function star4(g, x, y, r, c) { if (r < 1) return; g.fillStyle = c; g.beginPath(); for (let i = 0; i < 4; i++) { const a = i * 1.5708; g.lineTo(x + Math.cos(a) * r, y + Math.sin(a) * r); g.quadraticCurveTo(x, y, x + Math.cos(a + 1.5708) * r, y + Math.sin(a + 1.5708) * r) } g.fill() }
/* the word that matters gets a mark of the look's own the moment it lands */
export function mark(g, L, u, kind, kit) {
  if (!kind) return; let K = L && L.words ? L.words.filter(w => w.key) : []; if (!K.length) { if (!kit || !kit.word || !/burst|stars/.test(kind)) return; const { W, H } = ON.V; K = [{ x: W * .16, w: W * .68, y: H * .30, size: H * .055, at: kit.wat || 0 }] }  /* a look that draws its big word itself */ const at = Math.max(...K.map(w => w.at)) + .16, d = u - at; if (d <= 0) return; const y = Math.max(...K.map(w => w.y)), R = K.filter(w => Math.abs(w.y - y) < 4), x0 = Math.min(...R.map(w => w.x)), x1 = Math.max(...R.map(w => w.x + w.w)), z = K[0].size, C = ON.V.accent, { ink } = ON, p = out3(clamp(d / .34)); g.save(); g.lineCap = 'round'; g.lineJoin = 'round';
  if (kind === 'brush') { g.strokeStyle = C; g.lineWidth = z * .075; g.beginPath(); const n = 26, m = Math.max(1, Math.round(n * p)); for (let i = 0; i <= m; i++) { const q = i / n; g.lineTo(lerp(x0 - z * .05, x1 + z * .05, q), y + z * (.17 + Math.sin(q * 9) * .022 + q * -.03)) } g.stroke() }
  if (kind === 'bar') { g.fillStyle = C; g.fillRect(x0, y + z * .13, (x1 - x0) * p, z * .07) }
  if (kind === 'burst') { for (let i = 0; i < 22; i++) { const a = rnd(i) * 6.283, v = z * (1.2 + rnd(i * 3) * 2.4), q = clamp(d / 1.1), X = (x0 + x1) / 2 + Math.cos(a) * (x1 - x0) * .42 + Math.cos(a) * v * out3(q), Y = y - z * .35 + Math.sin(a) * v * .7 * out3(q) + 520 * q * q; g.globalAlpha = 1 - q; g.fillStyle = [C, '#ffd34d', '#ffffff', '#4aa8ff'][i % 4]; g.save(); g.translate(X, Y); g.rotate(a + d * 7 * (rnd(i * 9) - .5)); g.fillRect(-z * .05, -z * .025, z * .10, z * .05); g.restore() } }
  if (kind === 'ring') { g.strokeStyle = C; g.lineWidth = Math.max(3, z * .035); g.beginPath(); g.ellipse((x0 + x1) / 2, y - z * .30, (x1 - x0) / 2 + z * .22, z * .62, -.03, -2.6, -2.6 + 6.7 * p); g.stroke() }
  if (kind === 'stars') for (let i = 0; i < 9; i++) { const q = clamp((d - i * .05) / .9); star4(g, lerp(x0, x1, rnd(i * 3 + 1)), y - z * (rnd(i * 5) * 1.0 - .12), z * .14 * Math.sin(q * 3.14), i % 2 ? '#fff3c4' : C) }
  if (kind === 'box') { const a = z * .10, X = x0 - a, Y = y - z * .86, w = (x1 - x0 + a * 2), h = z * 1.12; g.strokeStyle = C; g.lineWidth = 3; g.globalAlpha = p; g.strokeRect(X, Y, w, h); g.fillStyle = '#fff'; for (const [i, j] of [[0, 0], [1, 0], [0, 1], [1, 1]]) { g.beginPath(); g.rect(X + w * i - 7, Y + h * j - 7, 14, 14); g.fill(); g.stroke() } }
  if (kind === 'sweep') { const G = g.createLinearGradient(x0 + (x1 - x0) * (p * 1.6 - .5), 0, x0 + (x1 - x0) * (p * 1.6 - .2), 0); G.addColorStop(0, 'rgba(255,255,255,0)'); G.addColorStop(.5, 'rgba(255,255,255,.55)'); G.addColorStop(1, 'rgba(255,255,255,0)'); g.globalCompositeOperation = 'overlay'; g.fillStyle = G; g.fillRect(x0, y - z, x1 - x0, z * 1.3) }
  g.restore();
}
/* things passing close to the eye, out of focus: copies of the object when there are many of it */
export function front(g, s, u, W, H) { if (!s.soft) return; for (let i = 0; i < 4; i++) { const c = s.soft[i % s.soft.length], v = .10 + rnd(i * 3) * .16, side = i % 2 ? .93 : .06, x = W * (side + (rnd(i * 7) - .5) * .12), y = H * (((rnd(i) + u * v) % 1.3) - .15), k = W * (.22 + rnd(i * 5) * .16) / c.width; g.save(); g.globalAlpha = .92; g.translate(x, y); g.rotate(rnd(i * 2) * 6 + u * (rnd(i * 9) - .5)); g.drawImage(c, -c.width * k / 2, -c.height * k / 2, c.width * k, c.height * k); g.restore() } }
/* what it sounds like: [{ t, i, v, d, k }] */
export function foley(s, beat) {
  const F = [], w = WAYS[s.thing], n = Math.floor(s.d / beat), a = (t, i, v, d, k = 1) => { if (t < s.d - .1) F.push({ t, i, v, d, k }) };
  if (w === 'ring') for (let i = 0; i < n; i++) if (i % 4 < 2 && i * beat > .4) for (let q = 0; q < 6; q++) a(i * beat + q * beat / 6, 'ping', .10, .09, q % 2 ? 2.1 : 1.9);
  if (w === 'strike') for (let i = 0; i < n / 2; i++) a(.25 + beat * 2 * (i + .72), 'tom_lo', .34, .4, 1.1); if (w === 'flash') { a(.5, 'tick', .5, .1, .7); a(.56, 'snap', .3, .2, 1.4) } if (s.thing === 'till') a(.25, 'till', .3, 1.4);
  if (w === 'step') for (let i = 1; i < n; i++) a(i * beat, 'wood', .10, .14, i % 2 ? .55 : .48); if (w === 'glow') { a(.05, 'tick', .3, .1); a(.3, 'tick', .22, .1, 1.3); a(.55, 'chime', .10, 1.4, 1.2) } if (w === 'shine') a(.2, 'chime', .13, 1.5, 1.5); if (w === 'hop') for (let i = 1; i < Math.min(n, 5); i++) a(i * beat, 'pop', .10, .15, .6); return F;
}
