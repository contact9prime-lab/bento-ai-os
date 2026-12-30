/* A reel: a few short sentences, each with one thing to look at, drawn frame by frame from the time and nothing else.
   `make(script, opt)` loads what it needs and gives back { dur, draw(ctx, t), shots, W, H }; the same frame comes out for the
   same t, so it plays live, stands still as a cover and films exactly even where a frame takes half a second to draw.
   What it looks like is a LOOK (looks.js); this file is the clock, the words, the cuts and what every look shares.
   The script is data (agentos/reel.py read it field by field). Nothing in it runs. */
import { clamp, lerp, seg, out3, out5, in3, io, spring, rnd, mix, rgba, light, cv, TYPE, face } from './base.js';
import { TRACKS } from './music.js';
import { ON, act, aura, front, mark, foley } from './act.js';
import { more, land } from './more.js';
export * from './base.js';
export const SIZES = { tall: [1080, 1920], wide: [1920, 1080], square: [1080, 1080] };
/* a room of any shape: the same measures as the nearest of the three, so the type is the size it was designed at */
export const fitted = k => k > 1.2 ? [Math.round(1080 * Math.min(k, 2.4)), 1080] : k < .84 ? [1080, Math.round(1080 / Math.max(k, .46))] : k > 1 ? [Math.round(1080 * k), 1080] : [1080, Math.round(1080 / k)];
/* ---- the clock: when each shot starts and when each word lands ---- */
const syl = w => Math.max(1, (w.toLowerCase().match(/[aeiouy\u0900-\u097f\u4e00-\u9fff]+/g) || [1]).length) + (/[.,!?;:…]$/.test(w) ? 1.1 : 0) + (/\d/.test(w) ? 1.2 : 0);
export function clock(script, voices = [], bpm = 100) {
  const beat = 60 / bpm, n = script.shots.length, turn = clamp(Number.isInteger(script.turn) ? script.turn : Math.floor(n * .55), Math.min(2, n - 1), n - 1);
  const D = script.shots.map((s, i) => {
    const words = String(s.say || '').split(/\s+/).filter(Boolean), v = voices[i], lead = i ? .22 : .3, w = words.map(syl), sum = w.reduce((a, b) => a + b, 0) || 1;
    const talk = v && v.dur ? v.dur : sum * .165 + .1, from = v && v.at || 0, till = v && v.end || talk; let c = 0;
    const at = w.map(x => { const p = lead + from + c / sum * (till - from); c += x; return p });
    const extra = (s.bars || s.list || s.points || s.share || s.versus ? .9 : s.num ? .5 : 0) + (i === n - 1 ? 1.1 : 0), see = s.chat ? .9 + s.chat.length * .62 : s.quote ? 1.6 + s.quote.text.split(' ').length * .17 : s.map ? 2.2 + (s.map.route ? s.map.places.length * .55 : 0) : s.times ? 1 + s.times.length * .45 : s.clip ? 2.6 : 0, raw = Math.max(lead + talk + .55 + extra, see + .4), b = Math.max(bpm > 128 ? 6 : 4, Math.ceil(raw / beat - .15));
    return { ...s, i, n, b, words, at, lead, talk, voice: v || null };
  });
  // the story turns on the first beat of a bar: the shots before it give a beat each until it does
  for (let k = turn - 1, need = (4 - D.slice(0, turn).reduce((a, s) => a + s.b, 0) % 4) % 4; need > 0 && turn > 0; need--) { D[k].b++; k = k > 0 ? k - 1 : turn - 1 }
  let t = 0; for (const s of D) { s.t0 = t; s.d = s.b * beat; t += s.d } D.turn = turn; return D;
}

/* ---- the words: quiet ones small, the ones that matter large and in a second face ---- */
const bare = w => w.toLowerCase().replace(/[^\p{L}\p{N}%$€£₹.]/gu, '').replace(/\.$/, '');
/* one part of a sentence as a line of its own, its words still landing when they are said */
export const part = (s, ids) => ({ ...s, key: '', words: ids.map(i => s.words[i]), at: ids.map(i => s.at[i]) });
export function split(s) {                                       // [before, key, after] as word numbers
  const k = String(s.key || '').split(/\s+/).filter(Boolean).map(bare), W = s.words.map(bare); if (!k.length) return [W.map((_, i) => i), [], []];
  for (let i = 0; i + k.length <= W.length; i++) if (k.every((x, j) => W[i + j] === x)) return [W.map((_, j) => j).slice(0, i), k.map((_, j) => i + j), W.map((_, j) => j).slice(i + k.length)];
  return [W.map((_, i) => i), [], []];
}
const G = () => (G.c = G.c || cv(8, 8).getContext('2d'));
/* lay a shot's words out in a box: { words: [{text,x,y,size,face,w,key,at}], h } with x,y the left and the baseline */
export function lay(s, box, o) {
  if (box.bare) o = { ...o, v: 'mid', size: o.size * (box.bare > 1 ? 1.45 : 1.28), key: o.key * (box.bare > 1 ? 1.8 : 1.25) };            // no thing in this shot: the words are what there is to see
  const g = G(), [a, k, b] = split(s), up = o.caps, R = [];
  // what is set large carries no comma or colon, and 1500s is not 1500S
  const big = w => { w = w.replace(/[,;:]+$/, ''); return o.keyCaps ? w.toUpperCase().replace(/(\d)S\b/g, '$1s') : w };
  const run = (ids, fc, size, wt, lead, key) => {
    const T = ids.map(i => key ? big(s.words[i]) : up ? s.words[i].toUpperCase() : s.words[i]); face(g, fc, size, wt); const sp = g.measureText(' ').width * (fc === 'tall' ? 1.05 : 1), L = [];
    const ws = T.map(t => g.measureText(t).width), fill = m => { const R = [[]]; let x = 0; ids.forEach((id, j) => { if (x && x + ws[j] > m) { R.push([]); x = 0 } R[R.length - 1].push({ id, text: T[j], x, w: ws[j] }); x += ws[j] + sp }); return R };
    let B = fill(box.w); const n = B.length; if (n > 1) for (let m = box.w * .97; m > box.w * .5; m *= .97) { const q = fill(m); if (q.length > n || ws.some(w => w > m)) break; B = q } L.length = 0; L.push(...B);
    return L.map(l => ({ l, w: l.length ? l[l.length - 1].x + l[l.length - 1].w : 0, size, fc, wt, lead, key, tail: key && fc === 'italic' && l.some(w => /[gjpqy]/.test(w.text)) ? .15 : 0 }));
  };
  const keyRun = (max) => { if (!k.length) return []; const T = k.map(i => big(s.words[i])).join(' '); face(g, o.keyFace, 100, o.keyWeight); const one = g.measureText(T).width / 100, two = Math.max(...k.map(i => g.measureText(big(s.words[i])).width)) / 100;
    let size = Math.min(max, box.w / one); if (k.length > 1 && size < max * .55) size = Math.min(max * .8, box.w / two); return run(k, o.keyFace, size * .985, o.keyWeight, o.keyLead || (o.keyFace === 'tall' ? 1.06 : .98), true) };
  let q = o.size, K = o.key, rows;
  for (let z = 0; z < 24; z++) { rows = [...run(a, o.face, q, o.weight, o.lead || 1.16), ...keyRun(K), ...run(b, o.afterFace || o.face, q * (o.after || 1), o.weight, o.lead || 1.16)]; const h = rows.reduce((n, r) => n + r.size * (r.lead + r.tail), 0); if (h <= box.h || q < 20) break; q *= .94; K *= .94 }
  rows = rows.filter(r => r.l.length); const H = rows.reduce((n, r) => n + r.size * (r.lead + r.tail), 0); let y = box.y + (o.v === 'mid' ? (box.h - H) / 2 : o.v === 'low' ? box.h - H : 0);
  rows.forEach(r => { const x0 = box.x + (o.align === 'mid' ? (box.w - r.w) / 2 : o.align === 'right' ? box.w - r.w : 0); y += r.size * r.lead; const base = y - r.size * r.lead * .5 + r.size * (r.fc === 'tall' ? .42 : .34);
    r.l.forEach(w => R.push({ i: w.id, text: w.text, x: x0 + w.x, y: base, w: w.w, size: r.size, face: r.fc, weight: r.wt, key: !!r.key, at: s.at[w.id] })); y += r.size * r.tail });
  return { words: R, h: H, y0: box.y + (o.v === 'mid' ? (box.h - H) / 2 : o.v === 'low' ? box.h - H : 0), key: rows.find(r => r.key) };
}
/* how one word arrives. Each is over in about a sixth of a second, on the moment it is said. */
export function say(g, L, u, o) {
  for (const w of L.words) {
    const d = u - w.at + .05; if (d <= 0) continue; const p = clamp(d / (w.key ? .26 : .17)), c = (w.key ? o.keyColor : o.color), how = w.key ? o.keyHow || o.how : o.how;
    g.save(); face(g, w.face, w.size, w.weight); g.textBaseline = 'alphabetic'; g.fillStyle = c;
    if (how === 'blur') { if (p < 1) g.filter = `blur(${((1 - p) * w.size * .12).toFixed(1)}px)`; g.globalAlpha *= out3(p); g.fillText(w.text, w.x, w.y + (1 - out3(p)) * w.size * .16) }
    else if (how === 'rise') { g.beginPath(); g.rect(w.x - w.size, w.y - w.size * 1.08, w.w + w.size * 2, w.size * 1.4); g.clip(); g.fillText(w.text, w.x, w.y + (1 - out5(p)) * w.size * 1.1) }
    else if (how === 'slam') { const z = lerp(1.7, 1, out5(p)); g.globalAlpha *= clamp(p * 3); g.translate(w.x + w.w / 2, w.y - w.size * .36); g.scale(z, z); g.fillText(w.text, -w.w / 2, w.size * .36) }
    else if (how === 'pop') { const z = Math.max(.01, spring(d, 3.4, 11)); g.translate(w.x + w.w / 2, w.y - w.size * .36); g.rotate((rnd(w.i + L.words.length) - .5) * .05 * (o.tilt || 0)); g.scale(z, z); g.fillText(w.text, -w.w / 2, w.size * .36) }
    else { g.globalAlpha *= out3(p); g.fillText(w.text, w.x, w.y) }
    g.restore();
  }
}

/* ---- the things: a cut-out photograph, and what may be done to it once ---- */
export function treat(img, how, o = {}) {                       // -> canvas, the thing as this look wants it
  const max = o.size || 900, k = max / Math.max(img.width, img.height), pad = o.pad || 0, w = Math.round(img.width * k), h = Math.round(img.height * k), c = cv(w + pad * 2, h + pad * 2), g = c.getContext('2d', { willReadFrequently: true });
  g.imageSmoothingQuality = 'high'; g.drawImage(img, pad, pad, w, h); c.name = img.name; if (img.parts) { c.show = [img.show[0] * k, img.show[1] * k]; c.parts = img.parts.map(p => ({ ...p, x: pad + p.x * k, y: pad + p.y * k, w: p.w * k, h: p.h * k, X: p.X * k, Y: p.Y * k })) } if (how === 'full') return c;
  const D = g.getImageData(0, 0, c.width, c.height), d = D.data; let lo = 1, hi = 0; const L = new Float32Array(c.width * c.height), hist = new Uint32Array(256); let n = 0;
  for (let i = 0; i < L.length; i++) if (d[i * 4 + 3] > 40) { L[i] = (d[i * 4] * .3 + d[i * 4 + 1] * .59 + d[i * 4 + 2] * .11) / 255; hist[L[i] * 255 | 0]++; n++ }
  let acc = 0; for (let i = 0; i < 256; i++) { acc += hist[i]; if (acc > n * .02 && lo === 1) lo = i / 255; if (acc < n * .985) hi = i / 255 } hi = Math.max(hi, lo + .15);
  const ink = [1, 3, 5].map(i => parseInt((o.ink || '#141210').slice(i, i + 2), 16)), pap = [1, 3, 5].map(i => parseInt((o.paper || '#f6f1e6').slice(i, i + 2), 16)), P = o.pitch || 6.2;
  for (let y = 0; y < c.height; y++)for (let x = 0; x < c.width; x++) { const i = y * c.width + x, a = d[i * 4 + 3]; if (!a) continue; let v = clamp((L[i] - lo) / (hi - lo));
    if (how === 'mono') { v = Math.pow(v, .85); v = v * v * (3 - 2 * v) * .5 + v * .5; const q = (o.lift || 0) + v * (1 - (o.lift || 0)); for (let j = 0; j < 3; j++)d[i * 4 + j] = lerp(ink[j], pap[j], q); continue }
    // cut like a printing block: lines that swell in the shade and bend with the light, crossed where it is darkest
    v = Math.pow(v, .72); const s = 1 - v, l1 = Math.abs(((y + x * .32 + v * 13) / P % 1 + 1) % 1 - .5) * 2, l2 = Math.abs(((y * .5 - x + v * 9) / (P * 1.1) % 1 + 1) % 1 - .5) * 2;
    let q = clamp((l1 - s * 1.02) * P * .42 + .5); if (s > .62) q = Math.min(q, clamp((l2 - (s - .62) * 2.3) * P * .42 + .5)); if (s > .93) q = 0; for (let j = 0; j < 3; j++)d[i * 4 + j] = lerp(ink[j], pap[j], q) }
  g.putImageData(D, 0, 0); return c;
}
/* the shape of it, grown outwards: a sticker's white edge, a crayon line round it */
export function grown(c, r, color) {
  const o = cv(c.width + r * 2, c.height + r * 2), g = o.getContext('2d'); o.name = c.name; if (c.parts) { o.show = [c.show[0] + r * 2, c.show[1] + r * 2]; o.parts = c.parts.map(p => ({ ...p, w: p.w + r * 2, h: p.h + r * 2 })) } const n = Math.max(16, Math.min(56, r * 1.6 | 0)); for (let i = 0; i < n; i++) { const a = i / n * 6.2832; g.drawImage(c, r + Math.cos(a) * r, r + Math.sin(a) * r) } g.drawImage(c, r, r);
  g.globalCompositeOperation = 'source-in'; g.fillStyle = color; g.fillRect(0, 0, o.width, o.height); return o;
}
export function sticker(c, r = 14, color = '#fffdf6') { const o = grown(c, r, color), g = o.getContext('2d'); g.drawImage(c, r, r); return o }
/* a soft shadow is worked out once, small, and laid under the thing each frame: blurring it anew was most of a frame's cost */
function shadeOf(c, i, p, b, col) { const id = i + ':' + b.toFixed(2) + col, S = c.shades = c.shades || {}; if (S[id]) return S[id]; const q = Math.min(1, 220 / Math.max(p.w, p.h)), m = Math.ceil(b * q * 1.6) + 3, t = cv(p.w * q + m * 2, p.h * q + m * 2), g = t.getContext('2d'); g.filter = `blur(${(b * q / 2).toFixed(2)}px)`; g.drawImage(c, p.x, p.y, p.w, p.h, m, m, p.w * q, p.h * q); g.filter = 'none'; g.globalCompositeOperation = 'source-in'; g.fillStyle = col; g.fillRect(0, 0, t.width, t.height); return S[id] = { t, m: m / q, q } }
export function put(g, c, x, y, w, o = {}) {                     // centre x, foot y (or middle), as wide or as tall as it may be
  const [cw, ch] = c.show || [c.width, c.height], k = o.fit ? Math.min(w / cw, o.fit / ch) : w / cw, W = cw * k, H = ch * k, P = c.name && !o.still ? c.parts || [{ x: 0, y: 0, w: c.width, h: c.height, name: c.name }] : null;
  const shade = (i, p, X, Y, pw, ph) => { if (!o.shadow) return; const f = pw / p.w, z = shadeOf(c, i, p, (o.blur || 40) / k, o.shadow), M = z.m * f; g.drawImage(z.t, X - M + (o.side || 0), Y - M + (o.drop == null ? 26 : o.drop), z.t.width / z.q * f, z.t.height / z.q * f) }; g.save(); g.translate(x, y); if (o.turn) g.rotate(o.turn); if (o.scale != null) g.scale(o.scale, o.scale);
  if (!P) { shade(0, { x: 0, y: 0, w: c.width, h: c.height }, -W / 2, o.mid ? -H / 2 : -H, W, H); g.drawImage(c, -W / 2, o.mid ? -H / 2 : -H, W, H) } else P.forEach((p, i) => {         // each thing moves in its own way (act.js), the others a moment after the first
    const d = ON.u - i * .16, e = P.length > 1 && i ? clamp(spring(d - .1, 2.4, 8), 0, 1.3) : 1; if (e <= 0) return; const m = act(p.name, d, i), pw = p.w * k, ph = p.h * k, cx = -W / 2 + ((p.X == null ? p.x : p.X) + p.w / 2) * k, foot = (o.mid ? -H / 2 : -H) + ((p.Y == null ? p.y : p.Y) + p.h) * k, my = foot - ph / 2;
    g.save(); g.translate(cx, my); g.scale(e, e); aura(g, m, d, 0, 0, pw, ph, true); g.restore();
    g.save(); g.translate(cx + m.dx * pw, foot + m.dy * ph); if (m.way === 'roll' || m.way === 'float') { g.translate(0, -ph / 2); g.rotate(m.turn); g.translate(0, ph / 2) } else if (m.way === 'pour') { g.translate(-pw * .1, -ph * .5); g.rotate(m.turn); g.translate(pw * .1, ph * .5) } else g.rotate(m.turn); g.scale(m.sx * e, m.sy * e); shade(i, p, -pw / 2, -ph, pw, ph); g.drawImage(c, p.x, p.y, p.w, p.h, -pw / 2, -ph, pw, ph); g.restore();
    g.save(); g.translate(cx + (m.way === 'sail' ? 0 : m.dx * pw), my + m.dy * ph); g.scale(e, e); aura(g, m, d, 0, 0, pw, ph, false); g.restore() });
  g.restore(); return [W, H];
}
/* several things as one: the first behind and largest, the others in front of its sides, each keeping its name and its place */
export function together(L) {
  const top = 760, G = 30, S = L.map((im, i) => { const k = (i ? .60 : 1) * top / Math.max(im.width, im.height); return [im.width * k, im.height * k] }), c = cv(S.reduce((a, s) => a + s[0] + G, 0), Math.max(...S.map(s => s[1]))), g = c.getContext('2d'); let x = 0; g.imageSmoothingQuality = 'high'; const [w0, h0] = S[0], r = S[1], l = S[2], left = l ? l[0] * .55 : 0, W = left + w0 + r[0] * .55, H = Math.max(h0, r[1], l ? l[1] : 0) + top * .06;
  c.show = [W, H]; c.name = L[0].name; c.parts = S.map(([w, h], i) => { g.drawImage(L[i], x, 0, w, h); const p = { x, y: 0, w, h, name: L[i].name, X: i === 0 ? left : i === 1 ? W - w : 0, Y: H - h - (i ? 0 : top * .06) }; x += w + G; return p }); return c;
}
/* the same, as one picture, for a look that cuts round the whole of it */
export function flat(c) { if (!c.parts) return c; const o = cv(c.show[0], c.show[1]), g = o.getContext('2d'); g.imageSmoothingQuality = 'high'; for (const p of c.parts) g.drawImage(c, p.x, p.y, p.w, p.h, p.X, p.Y, p.w, p.h); return o }
/* a picture treated as a photograph: filled into a shape */
export function cover(g, img, x, y, w, h, z = 1, px = .5, py = .4) { const k = Math.max(w / img.width, h / img.height) * z, W = img.width * k, H = img.height * k; g.drawImage(img, x + (w - W) * px, y + (h - H) * py, W, H) }

/* ---- paper, grain, small marks ---- */
export function paper(w, h, color, o = {}) {
  const c = cv(w, h), g = c.getContext('2d'); g.fillStyle = color; g.fillRect(0, 0, w, h); const n = cv(w / 9, h / 9), q = n.getContext('2d'), D = q.createImageData(n.width, n.height), R = o.seed || 3, A = (o.blot == null ? 1 : o.blot) * 9;
  const val = (x, y, s) => { const X = Math.floor(x / s), Y = Math.floor(y / s), f = x / s - X, e = y / s - Y, F = f * f * (3 - 2 * f), E = e * e * (3 - 2 * e), r = (i, j) => rnd(i * 1.7 + j * 57.3 + R * 9.1); return lerp(lerp(r(X, Y), r(X + 1, Y), F), lerp(r(X, Y + 1), r(X + 1, Y + 1), F), E) };
  for (let y = 0; y < n.height; y++)for (let x = 0; x < n.width; x++) { const v = (val(x, y, 26) * .6 + val(x, y, 9) * .3 + val(x, y, 3) * .1 - .5) * A * 2, i = (y * n.width + x) * 4; D.data[i] = D.data[i + 1] = D.data[i + 2] = v > 0 ? 255 : 0; D.data[i + 3] = Math.abs(v) * 1.5 }
  q.putImageData(D, 0, 0); g.imageSmoothingQuality = 'high'; g.drawImage(n, 0, 0, w, h);
  if (o.fibre !== 0) { g.lineWidth = 1; for (let i = 0; i < w * h / 5200; i++) { const x = rnd(i + R) * w, y = rnd(i * 3.3 + R) * h, a = rnd(i * 7.7) * 6.3, l = 5 + rnd(i * 2.2) * 16; g.strokeStyle = i % 2 ? 'rgba(255,255,255,.10)' : 'rgba(40,30,20,.06)'; g.beginPath(); g.moveTo(x, y); g.quadraticCurveTo(x + Math.cos(a) * l * .5 + 2, y + Math.sin(a) * l * .5, x + Math.cos(a) * l, y + Math.sin(a) * l); g.stroke() } }
  if (o.edge) { const r = g.createRadialGradient(w / 2, h * .45, Math.min(w, h) * .35, w / 2, h / 2, Math.hypot(w, h) * .58); r.addColorStop(0, 'rgba(0,0,0,0)'); r.addColorStop(1, `rgba(30,18,8,${o.edge})`); g.fillStyle = r; g.fillRect(0, 0, w, h) } return c;
}
let GR = null; const grain = () => { if (GR) return GR; GR = cv(256, 256); const g = GR.getContext('2d'), D = g.createImageData(256, 256); for (let i = 0; i < 65536; i++) { const v = rnd(i * .731) * 255; D.data[i * 4] = D.data[i * 4 + 1] = D.data[i * 4 + 2] = v; D.data[i * 4 + 3] = 255 } g.putImageData(D, 0, 0); return GR };
export function film(g, W, H, t, a = .07) { const k = Math.floor(t * 12), p = g.createPattern(grain(), 'repeat'); g.save(); g.globalCompositeOperation = 'overlay'; g.globalAlpha = a; g.translate(-(rnd(k) * 256 | 0), -(rnd(k + 9) * 256 | 0)); g.scale(1.6, 1.6); g.fillStyle = p; g.fillRect(0, 0, W + 256, H + 256); g.restore() }
export function star(g, x, y, r, c) { g.fillStyle = c; g.beginPath(); for (let i = 0; i < 4; i++) { const a = i * Math.PI / 2; g.lineTo(x + Math.cos(a) * r, y + Math.sin(a) * r); g.quadraticCurveTo(x, y, x + Math.cos(a + Math.PI / 2) * r, y + Math.sin(a + Math.PI / 2) * r) } g.fill() }
export function torn(g, x, y, w, h, seed, amp = 9, step = 15) {   // a path with torn edges
  const E = (x0, y0, x1, y1, s) => { const L = Math.hypot(x1 - x0, y1 - y0), n = Math.max(2, L / step | 0), nx = -(y1 - y0) / L, ny = (x1 - x0) / L; for (let i = 1; i <= n; i++) { const u = i / n, d = i === n ? 0 : (rnd(s + i * 1.37) - .5) * amp * 2 + (rnd(s + (i >> 2) * 3.1) - .5) * amp * 2; g.lineTo(lerp(x0, x1, u) + nx * d, lerp(y0, y1, u) + ny * d) } };
  g.beginPath(); g.moveTo(x, y); E(x, y, x + w, y, seed); E(x + w, y, x + w, y + h, seed + 50); E(x + w, y + h, x, y + h, seed + 90); E(x, y + h, x, y, seed + 140); g.closePath();
}

/* ---- numbers: counted up, and bars as long as they are ---- */
export const fmt = v => { const a = Math.abs(v); return a >= 1000 ? Math.round(v).toLocaleString('en-US') : Number.isInteger(v) ? String(v) : (Math.round(v * 100) / 100).toString() };
export function counted(num, u) { const m = String(num.value).match(/^([^\d-]*)(-?[\d,]*\.?\d+)(.*)$/s); if (!m) return String(num.value); const v = parseFloat(m[2].replace(/,/g, '')), dec = (m[2].split('.')[1] || '').length, now = v * out3(clamp(u)); return m[1] + (u >= 1 ? m[2] : dec ? now.toFixed(dec) : /,/.test(m[2]) || Math.abs(v) < 1000 ? fmt(Math.round(now)) : String(Math.round(now))) + m[3] }
export function bars(g, B, box, u, o) {                           // horizontal, the largest one in the colour
  if (!B) return more(g, ON.s, box, u, o);                       // or whatever else this shot shows (more.js)
  const m = Math.max(...B.map(b => Math.abs(b.value))) || 1, n = B.length, rh = Math.min(box.h / n, 250), top = B.findIndex(b => Math.abs(b.value) === m), y0 = box.y + (box.h - rh * n) / 2, fs = Math.min(rh * .26, 58);
  B.forEach((b, i) => { const p = out5(seg(u, .25 + i * .13, .95 + i * .13)); if (p <= 0) return; const y = y0 + i * rh, bw = Math.max(6, box.w * .74 * Math.abs(b.value) / m * p), bh = rh * .36; g.save(); g.globalAlpha *= clamp(p * 2); face(g, 'plain', fs, 600); g.fillStyle = o.color; g.textBaseline = 'alphabetic'; let L = b.label; while (g.measureText(L).width > box.w * .98 && L.length > 4) L = L.slice(0, -2).trimEnd() + '…'; g.fillText(L, box.x, y + fs);
    g.fillStyle = i === top ? o.accent : o.soft; if (o.bar) o.bar(g, box.x, y + fs * 1.42, bw, bh, i, i === top); else { g.beginPath(); g.roundRect(box.x, y + fs * 1.42, bw, bh, o.round == null ? 6 : o.round); g.fill() }
    face(g, o.numFace || 'plain', bh * (o.numFace === 'tall' ? .92 : .8), 700); g.fillStyle = o.color; g.fillText(counted({ value: b.text || fmt(b.value) }, p), box.x + bw + 18, y + fs * 1.42 + bh * .82); g.restore() });
}
export function list(g, L, box, u, o) { const n = L.length, rh = Math.min(box.h / n, 190), y0 = box.y + (box.h - rh * n) / 2; let fs = Math.min(rh * .42, 74); face(g, 'plain', fs, 640); const w = Math.max(...L.map(x => g.measureText(x).width)); if (w > box.w - fs * 1.9) fs *= (box.w - fs * 1.9) / w; L.forEach((x, i) => { const p = out5(seg(u, .3 + i * .28, .7 + i * .28)); if (p <= 0) return; const y = y0 + (i + .5) * rh; g.save(); g.globalAlpha *= p; g.translate((1 - p) * -50, 0); if (o.mark) o.mark(g, box.x + fs * .55, y, fs, i); else { g.fillStyle = o.accent; g.beginPath(); g.arc(box.x + fs * .55, y, fs * .55, 0, 7); g.fill(); g.fillStyle = o.onAccent || '#fff'; face(g, 'plain', fs * .66, 700); g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(i + 1, box.x + fs * .55, y + fs * .03); g.textAlign = 'left' } face(g, 'plain', fs, 640); g.fillStyle = o.color; g.textBaseline = 'middle'; g.fillText(x, box.x + fs * 1.7, y + fs * .03); g.restore() }) }

/* ---- the cut: a quarter of a second, one shot leaving as fast as the next arrives, smeared by its own speed ---- */
const MOVE = {
  zoom: (p, W, H, i) => p < .5 ? { z: 1 + in3(p * 2) * 2.6, x: W * .5, y: H * (.36 + .1 * rnd(i)) } : { z: .72 + .28 * out3(p * 2 - 1), x: W / 2, y: H / 2 },
  out: (p, W, H) => p < .5 ? { z: 1 - .35 * in3(p * 2), x: W / 2, y: H / 2 } : { z: 1 + 1.4 * Math.pow(2 - p * 2, 3), x: W / 2, y: H * .5 },
  focus: (p, W, H) => p < .5 ? { z: 1 + .12 * p, blur: 46 * in3(p * 2), x: W / 2, y: H / 2 } : { z: 1.14 - .14 * out3(p * 2 - 1), blur: 46 * Math.pow(2 - p * 2, 2), x: W / 2, y: H / 2 },
  spin: (p, W, H) => p < .5 ? { z: 1 + in3(p * 2) * .9, rot: in3(p * 2) * .9, x: W / 2, y: H / 2, blur: 14 * in3(p * 2) } : { z: 1.9 - .9 * out3(p * 2 - 1), rot: -.9 * Math.pow(2 - p * 2, 3), x: W / 2, y: H / 2, blur: 14 * Math.pow(2 - p * 2, 3) },
  cut: () => ({}),
};
/* cuts where both pictures are there at once: the next one opens inside the last */
const PUSH = { left: [1, 0], right: [-1, 0], up: [0, 1], down: [0, -1], whip: [1, .12] };
const OPEN = {
  iris: (g, p, W, H) => { g.arc(W / 2, H * .52, Math.hypot(W, H) * .56 * io(p), 0, 7) },
  blinds: (g, p, W, H) => { const n = 7; for (let i = 0; i < n; i++) { const q = out3(clamp(p * 1.7 - i * .10)); g.rect(0, H * i / n, W * q, H / n + 1) } },
  slash: (g, p, W, H) => { const x = lerp(-H * .5, W + H * .5, io(p)); g.moveTo(-H, 0); g.lineTo(x + H * .25, 0); g.lineTo(x - H * .25, H); g.lineTo(-H, H); g.closePath() },
  drop: (g, p, W, H) => { const q = io(p), y = H * q; g.moveTo(0, 0); g.lineTo(W, 0); for (let i = 0; i <= 8; i++) g.lineTo(W * (1 - i / 8), y + Math.sin(i * 1.7 + p * 5) * H * .05 * Math.sin(q * 3.14)); g.closePath() },
};
const TR = .34;                                                  // seconds, centred on the cut
let SOFT = null;
export function place(g, src, m, W, H) {
  if (m.blur > 5) { const q = 1 / Math.min(6, m.blur / 2.5); SOFT = SOFT || cv(8, 8); const w = Math.round(W * q), h = Math.round(H * q); if (SOFT.width !== w || SOFT.height !== h) { SOFT.width = w; SOFT.height = h } const s = SOFT.getContext('2d'); s.imageSmoothingQuality = 'medium'; s.filter = `blur(${(m.blur * q).toFixed(1)}px)`; s.globalCompositeOperation = 'copy'; s.drawImage(src, -1, -1, w + 2, h + 2); src = SOFT }      // a blur that wide is the same made small
  g.save(); if (m.blur > .4 && src !== SOFT) g.filter = `blur(${m.blur.toFixed(1)}px)`; g.translate((m.dx || 0) + (m.x || 0), (m.dy || 0) + (m.y || 0)); if (m.rot) g.rotate(m.rot); if (m.z) g.scale(m.z, m.z); g.translate(-(m.x || 0), -(m.y || 0)); g.drawImage(src, 0, 0, W, H); g.restore();
}

/* ---- the whole thing ---- */
/* a style of somebody's own (agentos/reelstyle.py): one of the looks with its own colours, letters, cuts, mark, light and frame */
const styled = (Y, LOOKS) => { const b = LOOKS[Y.base] || LOOKS.poster; return { ...b, accents: [Y.accent || b.accents[0]], track: Y.track || b.track, cuts: Y.cuts && Y.cuts.length ? Y.cuts : b.cuts, mark: Y.mark == null ? b.mark : Y.mark, grain: Y.grain == null ? b.grain : Y.grain } };
const wash = (g, W, H, c, how, a) => { g.save(); g.globalCompositeOperation = how; g.globalAlpha = a; g.fillStyle = c; g.fillRect(-50, -50, W + 100, H + 100); g.restore() };
export const GRADE = {
  warm: (g, W, H) => { wash(g, W, H, '#ff9a3c', 'soft-light', .55); wash(g, W, H, '#3a1408', 'lighten', .5) }, cool: (g, W, H) => { wash(g, W, H, '#2f7bff', 'soft-light', .5); wash(g, W, H, '#08162e', 'lighten', .6) },
  mono: (g, W, H) => wash(g, W, H, '#808080', 'saturation', 1), sepia: (g, W, H) => { wash(g, W, H, '#808080', 'saturation', 1); wash(g, W, H, '#c98a3a', 'color', .42) }, duo: (g, W, H, c) => wash(g, W, H, c, 'color', .86),
  fade: (g, W, H) => { wash(g, W, H, '#808080', 'saturation', .32); wash(g, W, H, '#3b3440', 'lighten', .8) }, vivid: (g, W, H, c, A) => { g.save(); g.globalCompositeOperation = 'overlay'; g.globalAlpha = .42; g.drawImage(A, 0, 0, W, H); g.restore() } };
export const FRAME = {
  white: (g, W, H) => { const b = Math.min(W, H) * .032; g.strokeStyle = '#fffdf7'; g.lineWidth = b * 2; g.strokeRect(0, 0, W, H) },
  round: (g, W, H, c) => { const b = Math.min(W, H) * .034; g.fillStyle = c; g.beginPath(); g.rect(0, 0, W, H); g.roundRect(b, b, W - b * 2, H - b * 2, b * 1.7); g.fill('evenodd') },
  film: (g, W, H) => { const b = Math.min(W, H) * .052, n = Math.round(H / (b * 1.7)); g.fillStyle = '#0b0a09'; g.fillRect(0, 0, b, H); g.fillRect(W - b, 0, b, H); g.fillStyle = '#efe8d8'; for (let i = 0; i < n; i++) for (const x of [b * .27, W - b * .73]) { g.beginPath(); g.roundRect(x, (i + .27) * H / n, b * .46, H / n * .46, b * .09); g.fill() } },
  corners: (g, W, H, c) => { const m = Math.min(W, H) * .04, l = m * 1.6; g.strokeStyle = c; g.lineWidth = Math.max(4, m * .12); g.beginPath(); for (const [x, y, i, j] of [[m, m, 1, 1], [W - m, m, -1, 1], [m, H - m, 1, -1], [W - m, H - m, -1, -1]]) { g.moveTo(x + l * i, y); g.lineTo(x, y); g.lineTo(x, y + l * j) } g.stroke() } };
/* the name it is signed with, small, where the apps leave room for it */
const signed = (g, t, W, H) => { const z = Math.min(W, H) * .030; g.save(); face(g, 'plain', z, 660); const w = g.measureText(t).width + z * 1.5, x = W / 2 - w / 2, y = H * .935; g.globalAlpha = .92; g.fillStyle = 'rgba(12,10,9,.62)'; g.beginPath(); g.roundRect(x, y - z * .95, w, z * 1.9, z); g.fill(); g.fillStyle = '#fff'; g.textBaseline = 'middle'; g.textAlign = 'left'; g.fillText(t, x + z * .75, y + z * .04); g.restore() };
export async function make(script, opt = {}) {
  const { LOOKS } = opt.looks || await import('./looks.js'), Y = script.style || null, look = Y ? styled(Y, LOOKS) : LOOKS[script.look] || LOOKS.poster, M = script.music || {}, track = TRACKS[M.track] ? M.track : look.track, bpm = M.song && M.bpm || TRACKS[track].bpm, [W, H] = opt.fit ? fitted(opt.fit) : SIZES[opt.shape || 'tall'];
  const S = clock(script, opt.voices, bpm), dur = S.reduce((n, s) => n + s.d, 0), V = { W, H, wide: W > H * 1.2, tall: H > W * 1.2, script, accent: script.accent || look.accents[0], n: S.length, low: !!opt.low, faces: Y && Y.faces || {}, ground: Y && Y.ground || '', wild: { calm: .45, lively: 1, wild: 1.7 }[Y && Y.motion] || 1 };
  if (S.some(s => s.map) && opt.world) land(await opt.world().catch(() => null));
  const one = async n => { const i = await opt.thing(n).catch(() => null); if (i) i.name = n; return i };
  for (const s of S) { const L = opt.thing ? (await Promise.all((s.things || (s.thing ? [s.thing] : [])).map(one))).filter(Boolean) : []; if (L.length && !s.thing) s.thing = L[0].name; s.img = L.length > 1 ? together(L) : L[0] || null; s.photo = s.pic && opt.pic ? await opt.pic(s.pic).catch(() => null) : null; if (s.clip && opt.clip) s.photo = await opt.clip(s.clip).catch(() => null) || s.photo;
    if (s.many && L.length) s.soft = [11, 6].map(b => { const I = L[L.length - 1], k = 260 / Math.max(I.width, I.height), c = cv(I.width * k + 80, I.height * k + 80), q = c.getContext('2d'); q.filter = `blur(${b}px)`; q.drawImage(I, 40, 40, I.width * k, I.height * k); return c }); s.beside = s.photo && s.img ? sticker(treat(s.img, 'full', { size: 520 }), 10, '#ffffff') : null; const K = split(s)[1]; s.land = K.length ? s.at[K[0]] : s.d * .5; s.foley = foley(s, 60 / bpm) }
  const st = look.set ? look.set(V, S) : {}; for (const s of S) { s.kit = look.prep(s, V, st) || {}; if (opt.breathe) await opt.breathe() }
  // drawn at the size it is shown, so nine of them can play at once on a small one
  const Z = clamp(opt.scale || 1, .1, 1), A = cv(W * Z, H * Z), a = A.getContext('2d'); let P2 = null;
  const scene = (i, t) => { const s = S[i], u = t - s.t0; if (s.photo && s.photo.live) s.photo.at(clamp(u, 0, s.d)); a.setTransform(Z, 0, 0, Z, 0, 0); a.globalAlpha = 1; a.filter = 'none'; a.globalCompositeOperation = 'source-over'; a.save(); const e = eye(i, t); a.translate(W / 2 + e.dx, H / 2 + e.dy); if (e.rot) a.rotate(e.rot); a.scale(e.z, e.z); a.translate(-W / 2, -H / 2); a.save(); const k = s.kit; Object.assign(ON, { s, u, t, beat: 60 / bpm, V, full: i >= S.turn, ink: k.dark ? '#fbf8f1' : k.ink || k.fg || (look.night ? '#fbf8f1' : '#15120f') }); look.draw(a, s, u, V, st, t); a.restore();
    if (s.beside) { a.save(); const e = spring(u - .45, 2.2, 7); if (e > 0) put(a, s.beside, W * (V.wide ? .90 : i % 2 ? .24 : .76), H * (V.wide ? .93 : .875), W * (V.wide ? .17 : .40), { fit: H * (V.wide ? .42 : .24), scale: e, turn: i % 2 ? -.06 : .06, shadow: 'rgba(0,0,0,.4)', blur: 24, drop: 14 }); a.restore() }
    a.save(); if (look.mark) mark(a, k.L, u, look.mark, k); a.restore(); front(a, s, u, W, H); a.restore(); if (Y && Y.grade) GRADE[Y.grade](a, W, H, V.accent, A) };
  // the eye: always going somewhere slowly, closer on the word that matters, and a jolt when something lands
  const CAM = [[1.0, 1.05, 0, 0, 0], [1.055, 1.0, 0, 0, 0], [1.045, 1.045, -.018, 0, 0], [1.03, 1.05, 0, -.012, .010], [1.045, 1.045, .018, 0, 0], [1.05, 1.02, 0, .012, -.010]], eye = (i, t) => { const s = S[i], u = t - s.t0, p = u / s.d, c = CAM[(i * 5 + (script.look || '').length) % 6], d = u - s.land, hit = d > 0 ? Math.exp(-d * 7) * (1 - Math.exp(-d * 60)) : 0, big = i === S.turn && u >= 0 ? Math.exp(-u * 6) : 0, sh = big + (hit * .25), z = lerp(c[0], c[1], p) + hit * .035 + big * .05; const q = V.wild; return { z: 1 + (z - 1) * q, dx: W * (c[2] * (p * 2 - 1) + sh * .006 * Math.sin(t * 91)), dy: H * (c[3] * (p * 2 - 1) + sh * .005 * Math.sin(t * 77)), rot: c[4] * (p * 2 - 1), flash: big } };
  const show = (g, i, t) => { g.drawImage(A, 0, 0, W, H); const f = eye(i, t).flash; if (f > .02) { g.fillStyle = `rgba(255,255,255,${.55 * f})`; g.fillRect(0, 0, W, H) } };
  const draw = (g, t) => {
    t = clamp(t, 0, dur - 1e-3); let i = S.findIndex(s => t < s.t0 + s.d); if (i < 0) i = S.length - 1; const k = g.canvas.width / W; g.save(); g.setTransform(k, 0, 0, g.canvas.height / H, 0, 0); g.imageSmoothingQuality = 'high';
    let cut = -1; if (i < S.length - 1 && t > S[i + 1].t0 - TR / 2) cut = i + 1; else if (i > 0 && t < S[i].t0 + TR / 2) cut = i;
    const kind = cut < 0 ? '' : cut === S.turn ? 'zoom' : look.cuts[(cut - 1) % look.cuts.length];
    if (cut < 0) { scene(i, t); show(g, i, t) } else if (OPEN[kind]) {
      const p = clamp((t - S[cut].t0 + TR / 2) / TR); scene(cut - 1, Math.min(t, S[cut].t0 - 1e-4)); show(g, cut - 1, Math.min(t, S[cut].t0 - 1e-4)); if (p > 0) { scene(cut, Math.max(t, S[cut].t0)); g.save(); g.beginPath(); OPEN[kind](g, p, W, H); g.clip(); show(g, cut, Math.max(t, S[cut].t0)); g.restore() }
    } else if (PUSH[kind]) {                                      // one picture shoves the other out, both smeared by their own speed
      const [px, py] = PUSH[kind], hard = q => { const p = clamp((q - S[cut].t0 + TR / 2) / TR); return p < .5 ? 8 * p * p * p * p : 1 - Math.pow(-2 * p + 2, 4) / 2 }; P2 = P2 || cv(A.width, A.height); scene(cut - 1, Math.min(t, S[cut].t0 - 1e-4)); const q2 = P2.getContext('2d'); q2.globalCompositeOperation = 'copy'; q2.drawImage(A, 0, 0); scene(cut, Math.max(t, S[cut].t0)); const n = V.low || Z < .5 ? 4 : 6;
      for (let j = 0; j < n; j++) { const e = hard(t + (j / n - .5) / 40); g.globalAlpha = 1 / (j + 1); for (const [src, d] of [[P2, -e], [A, 1 - e]]) if (Math.abs(d) < 1) g.drawImage(src, W * px * d - 1, H * py * d - 1, W + 2, H + 2) } g.globalAlpha = 1;
    } else {
      const f = MOVE[kind], at = q => f(clamp((q - S[cut].t0 + TR / 2) / TR), W, H, cut), late = t >= S[cut].t0; scene(late ? cut : cut - 1, t); g.fillStyle = look.under ? look.under(V, st, S[late ? cut : cut - 1]) : '#000'; g.fillRect(0, 0, W, H);
      if (/zoom|out/.test(kind)) g.drawImage(A, -W * .12, -H * .12, W * 1.24, H * 1.24);   // no empty edge round a picture still arriving
      const n = kind === 'cut' || kind === 'focus' ? 1 : V.low || Z < .5 ? 4 : 6; for (let j = 0; j < n; j++) { let q = t + (j / n - .5) / 42; q = late ? Math.max(q, S[cut].t0) : Math.min(q, S[cut].t0 - 1e-4); g.globalAlpha = 1 / (j + 1); place(g, A, at(q), W, H) } g.globalAlpha = 1 }
    // a number says where it came from, on the picture itself
    const q = S[i]; const by = q.src || (S.some(s => s.src) ? '' : script.source); if (by && (q.num || q.bars || q.share || q.versus || q.points)) { const u = t - q.t0, f = V.wide ? 20 : 22, T = 'Source: ' + by; g.save(); g.globalAlpha = .75 * clamp((u - .6) * 3) * clamp((q.d - .2 - u) * 6); face(g, 'plain', f, 520); g.textAlign = 'center'; const w = Math.min(W * .8, g.measureText(T).width) + 36, y = H * (V.wide ? .955 : V.tall ? .905 : .965); g.fillStyle = 'rgba(12,10,8,.62)'; g.beginPath(); g.roundRect(W / 2 - w / 2, y - f * .95, w, f * 1.7, f); g.fill(); g.fillStyle = '#fff'; g.fillText(T, W / 2, y + f * .28, W * .8); g.restore() }
    if (look.over) look.over(g, t, V, st, S[i]); if (Y && Y.frame) FRAME[Y.frame](g, W, H, V.accent); if (Y && Y.sign) signed(g, Y.sign, W, H); film(g, W, H, t, look.grain == null ? .10 : look.grain); g.restore();
  };
  // moving pictures brought to the moment about to be drawn, for a film that waits for each frame
  const ready = t => Promise.all(S.filter(s => s.photo && s.photo.at && t > s.t0 - TR && t < s.t0 + s.d + TR).map(s => s.photo.at(clamp(t - s.t0, 0, s.d))));
  return { W, H, dur, bpm, track, ready, seed: M.seed || 0, turn: S[S.turn].t0, shots: S, look, draw, accent: V.accent, still: j => S[j].t0 + S[j].d - TR * .7 };
}
