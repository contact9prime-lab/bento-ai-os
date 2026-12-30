/* The sound of a reel: its music (music.js, or a song somebody brought), a voice reading the lines, and what the picture itself
   sounds like: air on a cut, a low hit under the words that matter, a pop as something lands. `score` makes the whole track at
   once (an OfflineAudioContext), so what plays on screen and what is filmed are the same samples. */
import { compose, perform, hit, room, ahead } from './music.js';
export async function score(R, voices = [], o = {}) {
  const SR = 48000, dur = R.dur + .25, C = new OfflineAudioContext(2, Math.ceil(dur * SR), SR), B = o.band || null, beat = 60 / R.bpm, Q = ahead(C);
  const master = C.createDynamicsCompressor(); master.threshold.value = -10; master.ratio.value = 2.4; master.attack.value = .006; master.release.value = .18; master.knee.value = 8; const out = C.createGain(); master.connect(out).connect(C.destination);
  out.gain.setValueAtTime(1, Math.max(0, R.dur - .5)); out.gain.linearRampToValueAtTime(0, R.dur + .12);
  const music = C.createGain(), fx = C.createGain(), low = o.fx == null ? 1 : o.fx; music.gain.value = o.music === false ? 0 : o.level || .9; fx.gain.value = .8 * low; music.connect(master); fx.connect(master);
  if (o.song && o.music !== false) { const s = C.createBufferSource(), g = C.createGain(); s.buffer = o.song.buffer; s.loop = true; g.gain.value = o.song.gain || .8; s.connect(g).connect(music); s.start(0, o.song.at || 0) }
  else if (B && o.music !== false) perform(C, B, compose({ track: R.track, seed: R.seed, bpm: R.bpm, beats: Math.round(R.dur / beat), turn: Math.round(R.turn / beat), cuts: R.shots.map(s => Math.round(s.t0 / beat)), dur: R.dur }), music, Q);
  if (B && low) { const F = room(C, 1.1), w = C.createGain(); w.gain.value = .4; F.connect(w).connect(fx); const at = (t, i, v, d, x = {}) => { if (t >= 0 && t < R.dur) Q.add(t, () => hit(C, B, { i, n: 0, v, d, p: 0, r: .2, ...x }, t, fx, F)) };
    R.shots.forEach((s, i) => {
      if (i) at(s.t0 - .16, 'swoosh', .30, .42, { k: 1.25 + (i % 3) * .2, p: i % 2 ? .35 : -.35 }); if (s.img || s.photo || s.clip) at(s.t0 + .05, i % 2 ? 'pop' : 'wood', .20, .18, { k: .8 + (i % 4) * .1 });
      const k = String(s.key || '').split(/\s+/)[0]; if (k) { const n = s.words.findIndex(w => w.toLowerCase().startsWith(k.toLowerCase().slice(0, 4))); if (n >= 0) { at(s.t0 + s.at[n], 'kick_heavy', .46, .4, { k: .72 }); if (i === 0 || s.t0 === R.turn) at(s.t0 + s.at[n], 'boom', .34, 1.8) } }
      if (s.num) for (let j = 0; j < 14; j++) at(s.t0 + .18 + j * j * .0055 + j * .016, 'tick', .22, .08, { k: 1 + j * .03 }); const L = s.bars || s.list || s.points || s.times; if (L) L.forEach((_, j) => at(s.t0 + .28 + j * (s.list ? .28 : .13), 'blip', .16, .16, { k: Math.pow(2, [0, 4, 7, 12, 14, 16, 19, 24][j % 8] / 12), p: (j % 3 - 1) * .3 }));
      for (const f of s.foley || []) at(s.t0 + f.t, f.i, f.v, f.d, f);
    }) }
  // the voice, with the music stepping back under it
  voices.forEach((v, i) => { if (!v || !v.buffer || !R.shots[i]) return; const t = R.shots[i].t0 + R.shots[i].lead, s = C.createBufferSource(), g = C.createGain(), up = music.gain.value; s.buffer = v.buffer; g.gain.value = v.gain || 1.25; s.connect(g).connect(master); s.start(t); const e = t + v.dur; music.gain.setTargetAtTime(up * .42, Math.max(0, t - .08), .05); music.gain.setTargetAtTime(up, e, .18) });
  Q.run(); return loud(await C.startRendering());
}
/* as loud as the reels it will stand between, its peaks rounded off and never clipped */
function loud(b) { let e = 0, n = 0; const D = [0, 1].map(i => b.getChannelData(i)); for (let i = 0; i < D[0].length; i += 7) { const v = D[0][i]; if (Math.abs(v) > .004) { e += v * v; n++ } } const k = Math.min(6, .17 / Math.sqrt(e / (n || 1) || 1)); for (const d of D) for (let i = 0; i < d.length; i++) { const v = d[i] * k; d[i] = Math.abs(v) < .72 ? v : Math.sign(v) * (.72 + .26 * Math.tanh((Math.abs(v) - .72) / .26)) } return b }
/* when a spoken line really starts and ends inside its recording, so the words land on it */
export function heard(buffer) { const d = buffer.getChannelData(0), n = Math.floor(buffer.sampleRate * .02), L = []; let m = 0; for (let i = 0; i + n <= d.length; i += n) { let e = 0; for (let j = 0; j < n; j++) e += d[i + j] * d[i + j]; e = Math.sqrt(e / n); L.push(e); m = Math.max(m, e) } const a = L.findIndex(e => e > m * .06), b = L.length - 1 - [...L].reverse().findIndex(e => e > m * .06); return { buffer, dur: buffer.duration, at: Math.max(0, a) * .02, end: Math.min(buffer.duration, (b + 1) * .02), gain: m ? Math.min(2.4, .5 / m) : 1 } }
export function wav(buffer) { const n = buffer.length, L = buffer.getChannelData(0), R = buffer.numberOfChannels > 1 ? buffer.getChannelData(1) : L, b = new ArrayBuffer(44 + n * 4), v = new DataView(b), w = (o, s) => [...s].forEach((c, i) => v.setUint8(o + i, c.charCodeAt(0))), S = buffer.sampleRate; w(0, 'RIFF'); v.setUint32(4, 36 + n * 4, true); w(8, 'WAVEfmt '); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 2, true); v.setUint32(24, S, true); v.setUint32(28, S * 4, true); v.setUint16(32, 4, true); v.setUint16(34, 16, true); w(36, 'data'); v.setUint32(40, n * 4, true); for (let i = 0; i < n; i++) { v.setInt16(44 + i * 4, Math.max(-1, Math.min(1, L[i])) * 32767, true); v.setInt16(46 + i * 4, Math.max(-1, Math.min(1, R[i])) * 32767, true) } return new Uint8Array(b) }
