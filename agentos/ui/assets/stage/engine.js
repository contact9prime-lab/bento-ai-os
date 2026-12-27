/* The Stage's drawing engine (agentos/big.py puts it in the box). A scene is a function the AI writes: it gets
   `B`, places objects in B.scene, and says its words through B. It never touches the page, so every word on the
   screen passed through here, where it can be placed, read back and checked.

   A still frame is many: each sample moves the camera inside its pixel and its lens, the sun inside its disc, and
   lights the sky from another direction. Averaged, that is soft shadow, light in the corners and real focus. While
   something moves there is one sample a frame, and the picture refines itself when it stops. */

const V3 = (T, p) => p.isVector3 ? p.clone() : new T.Vector3(...p);
export const halton = (i, b) => { let f = 1 / b, x = 0; while (i > 0) { x += f * (i % b); i = Math.floor(i / b); f /= b } return x };

function studio(T, canvas, msaa) {
  const r = new T.WebGLRenderer({ canvas, antialias: false, powerPreference: 'high-performance', preserveDrawingBuffer: true });
  r.setPixelRatio(1); r.shadowMap.enabled = true; r.shadowMap.type = T.PCFShadowMap; r.toneMapping = T.NoToneMapping;
  const gl = r.getContext(), deep = gl.getExtension('EXT_color_buffer_float') && gl.getExtension('EXT_float_blend') ? T.FloatType : T.HalfFloatType;
  const half = { type: T.HalfFloatType, minFilter: T.LinearFilter, magFilter: T.LinearFilter };
  const A = new T.WebGLRenderTarget(4, 4, { ...half, samples: msaa }), S = new T.WebGLRenderTarget(4, 4, { type: deep, minFilter: T.NearestFilter, magFilter: T.NearestFilter, depthBuffer: false });
  const L = Array.from({ length: 6 }, () => [new T.WebGLRenderTarget(2, 2, half), new T.WebGLRenderTarget(2, 2, half)]);
  const cam = new T.OrthographicCamera(-1, 1, 1, -1, 0, 1), quad = new T.Mesh(new T.PlaneGeometry(2, 2)), sc = new T.Scene(); quad.frustumCulled = false; sc.add(quad);
  const vs = 'varying vec2 v;void main(){v=uv;gl_Position=vec4(position.xy,0.,1.);}';
  const mk = (f, u, x = {}) => new T.ShaderMaterial({ vertexShader: vs, fragmentShader: 'varying vec2 v;' + f, uniforms: u, depthTest: false, depthWrite: false, toneMapped: false, ...x });
  const nine = 'vec3 c=vec3(0);for(int i=-1;i<2;i++)for(int j=-1;j<2;j++)c+=texture2D(t,v+p*vec2(i,j)).rgb*(i==0?2.:1.)*(j==0?2.:1.)/16.;';
  const add = mk('uniform sampler2D t;void main(){vec3 c=texture2D(t,v).rgb;gl_FragColor=vec4(c==c?min(c,vec3(40.)):vec3(0.),1.);}', { t: { value: A.texture } }, { blending: T.AdditiveBlending, transparent: true });
  const down = mk(`uniform sampler2D t;uniform vec2 p;uniform float k;void main(){${nine}gl_FragColor=vec4(c*k,1.);}`, { t: {}, p: { value: new T.Vector2 }, k: { value: 1 } });
  const up = mk(`uniform sampler2D t,u;uniform vec2 p;void main(){${nine}gl_FragColor=vec4(texture2D(u,v).rgb+c*.9,1.);}`, { t: {}, u: {}, p: { value: new T.Vector2 } });
  const fin = mk(`uniform sampler2D t,b;uniform float k,ex,bl,vg,gr,sat;uniform vec2 rs;uniform vec3 tint;
   vec3 film(vec3 c){c=mat3(.59719,.07600,.02840,.35458,.90834,.13383,.04823,.01566,.83777)*c;vec3 a=c*(c+.0245786)-.000090537,b=c*(.983729*c+.4329510)+.238081;c=mat3(1.60475,-.10208,-.00327,-.53108,1.10813,-.07276,-.07367,-.00605,1.07602)*(a/b);
    c=clamp(c,0.,1.);c=mix(vec3(dot(c,vec3(.2126,.7152,.0722))),c,sat);return pow(max(c,0.),vec3(1./2.2));}
   float h(vec2 p){return fract(sin(dot(p,vec2(12.9898,78.233)))*43758.5453);}
   void main(){vec3 c=texture2D(t,v).rgb*k;c=mix(c,texture2D(b,v).rgb,bl);vec2 d=(v-.5)*vec2(min(rs.x/rs.y,1.6),1.);c*=1.-vg*smoothstep(.25,1.05,length(d));c=clamp(film(max(c*ex*tint-vec3(.0045),0.)),0.,1.);c=mix(c,c*c*(3.-2.*c),.38);c+=(h(v*rs)-.5)*gr;gl_FragColor=vec4(c,1.);}`,
    { t: { value: S.texture }, b: {}, k: { value: 1 }, ex: { value: 1 }, bl: { value: .045 }, vg: { value: .2 }, gr: { value: .008 }, sat: { value: 1.06 }, rs: { value: new T.Vector2(1, 1) }, tint: { value: new T.Vector3(1, 1, 1) } });
  const run = (m, t) => { quad.material = m; r.setRenderTarget(t); r.render(sc, cam) };
  let W = 0, H = 0, n = 0;
  const small = () => { // a small picture of the average, for the light meter
    let src = S.texture;
    L.forEach((l, i) => { down.uniforms.t.value = src; down.uniforms.k.value = i ? 1 : 1 / Math.max(1, n); down.uniforms.p.value.set(.5 / l[0].width, .5 / l[0].height); run(down, l[0]); src = l[0].texture });
  };
  return {
    r, look: fin.uniforms, get n() { return n },
    size(w, h) { if (w === W && h === H) return; W = w; H = h; r.setSize(w, h, false); A.setSize(w, h); S.setSize(w, h); let a = w, b = h; for (const l of L) { a = Math.max(2, a >> 1); b = Math.max(2, b >> 1); l[0].setSize(a, b); l[1].setSize(a, b) } fin.uniforms.rs.value.set(w, h); n = 0 },
    reset() { n = 0; r.setRenderTarget(S); r.setClearColor(0, 1); r.clear() },
    // o: {pos, look, up, fov, near, far, ap, focus, ox, oy, before(i)}
    sample(scene, c, o) {
      n++; const i = n; c.position.copy(o.pos); c.up.set(0, 1, 0); c.lookAt(o.look); c.fov = o.fov; c.aspect = W / H; c.near = o.near; c.far = o.far; c.updateMatrixWorld();
      let x = o.ox * W + halton(i, 2) - .5, y = o.oy * H + halton(i, 3) - .5;
      if (o.ap && !o.fast) { // sheared, so the plane in focus stays where it was
        const a = 6.2832 * halton(i, 5), d = Math.sqrt(halton(i, 7)) * o.ap, R = new T.Vector3().setFromMatrixColumn(c.matrixWorld, 0), U = new T.Vector3().setFromMatrixColumn(c.matrixWorld, 1), h2 = Math.tan(o.fov * Math.PI / 360) * o.focus;
        c.position.addScaledVector(R, Math.cos(a) * d).addScaledVector(U, Math.sin(a) * d); x -= Math.cos(a) * d / h2 * H / 2; y += Math.sin(a) * d / h2 * H / 2;
      }
      c.setViewOffset(W, H, x, y, W, H); c.updateMatrixWorld(); o.before(i);
      r.setRenderTarget(A); r.setClearColor(0, 1); r.autoClear = true; r.clear(); r.render(scene, c); r.autoClear = false; run(add, S); r.autoClear = true;
    },
    meter(skip) { small(); const l = L[4][0], b = new Uint16Array(l.width * l.height * 4), a = []; r.readRenderTargetPixels(l, 0, 0, l.width, l.height, b); for (let i = 0; i < b.length; i += 4) { const f = T.DataUtils.fromHalfFloat, y = .2126 * f(b[i]) + .7152 * f(b[i + 1]) + .0722 * f(b[i + 2]); if (y === y && !(skip && y < 1e-6)) a.push(y) } if (skip && a.length < b.length / 4 * .05) return null; a.sort((p, q) => p - q); let s = 0; for (const y of a) s += Math.log(y + 1e-4); return { mean: Math.exp(s / a.length), hi: a[Math.floor(a.length * .97)] || 0 } },
    show() {
      small(); for (let i = L.length - 2; i >= 0; i--) { up.uniforms.t.value = L[i + 1][i === L.length - 2 ? 0 : 1].texture; up.uniforms.u.value = L[i][0].texture; up.uniforms.p.value.set(1 / L[i + 1][0].width, 1 / L[i + 1][0].height); run(up, L[i][1]) }
      fin.uniforms.k.value = 1 / Math.max(1, n); fin.uniforms.b.value = L[0][1].texture; run(fin, null);
    },
  };
}

const FACES = { warm: 'Fraunces', news: 'Newsreader', city: 'Corm', plain: 'Inter' };
const CSS = `*{box-sizing:border-box}html,body{margin:0;height:100%;overflow:hidden;background:#0d0c0b;-webkit-tap-highlight-color:transparent}
#c{position:absolute;inset:0;width:100%;height:100%;touch-action:none;cursor:grab}#c.drag{cursor:grabbing}
#u{position:absolute;inset:0;pointer-events:none;font:450 14px/1.42 Inter,system-ui,sans-serif;font-variant-numeric:lining-nums;-webkit-font-smoothing:antialiased;color:var(--ink)}
#u svg{position:absolute;inset:0;width:100%;height:100%}#u.light{--ink:#fff;--soft:#ffffffd6;--line:#ffffff3d}#u.dark{--ink:#211a13;--soft:#211a13cc;--line:#211a1330}
.bare .bar,.bare .shots,.bare.tall .notes{visibility:hidden}.shade{position:absolute;left:0;right:0;top:0;pointer-events:none}
.w{position:absolute;left:52px;top:40px;width:min(560px,46vw)}.w.right{left:auto;right:52px;top:78px;text-align:right}.w .k{font:500 20px/1.3 var(--face);opacity:.86;margin-bottom:8px;text-wrap:balance}
.w h1{font:440 48px/1.03 var(--face);letter-spacing:-.024em;margin:0;text-wrap:balance}.w p{margin:12px 0 0;font-size:15px;color:var(--soft);max-width:46ch}.w.right p{margin-left:auto}
.w.slim{width:290px}.w.slim h1{font-size:40px}.notes{margin-top:22px}.notes>div{border-top:1px solid var(--line);padding:10px 0 14px;font-size:13.5px;color:var(--soft)}.notes b{display:block;font:480 19px/1.2 var(--face);color:var(--ink);margin-bottom:2px}
.n{position:absolute;white-space:nowrap;font:500 18px/1.12 var(--face);pointer-events:auto;cursor:pointer;background:none;border:0;padding:0;color:var(--ink);text-align:center}.n small{display:block;font:500 12.5px/1.35 Inter,sans-serif;color:var(--soft);margin-top:2px}.n.big{font-size:26px}
::selection{background:var(--acc)}.src.light{--ink:#fff;--soft:#ffffffe0;text-shadow:0 1px 8px #000c,0 0 3px #0009}.src.dark{--ink:#211a13;--soft:#211a13d8;text-shadow:0 0 8px #fffc,0 0 3px #fffa}#u.dark .w{text-shadow:0 0 14px #fff8}#u.light .w{text-shadow:0 1px 14px #0006}.n.light{--ink:#fff;--soft:#ffffffe0;text-shadow:0 1px 9px #000b,0 0 3px #0008}.n.dark{--ink:#211a13;--soft:#211a13d0;text-shadow:0 0 10px #fff9}
.bar{position:absolute;left:50%;bottom:26px;transform:translateX(-50%);display:flex;align-items:center;gap:14px;padding:7px 8px 7px 20px;border-radius:999px;min-width:min(500px,60vw);font-size:15px;pointer-events:auto;color:#fff;background:#14100ccf;box-shadow:0 0 0 1px #ffffff24,0 12px 38px #0006}
#u.dark .bar{color:#211a13;background:#fffaf1ec;box-shadow:0 0 0 1px #211a1314,0 10px 34px #3a2a1a33}.bar span{flex:1}.bar button{font:560 14px/1 Inter,sans-serif;min-height:44px;padding:0 18px;border:0;border-radius:999px;cursor:pointer;background:var(--acc);color:var(--onacc)}
.shots{position:absolute;left:50%;transform:translateX(-50%);display:flex;gap:2px;padding:0 4px;border-radius:999px;background:#14100c8c;--ink:#fff;--soft:#ffffffd9;pointer-events:auto;max-width:calc(100% - 24px);overflow-x:auto;scrollbar-width:none}.shots button{font:520 13px/1 Inter,sans-serif;min-height:44px;padding:0 14px;border:0;background:none;color:var(--soft);cursor:pointer;white-space:nowrap;border-radius:999px}.shots button.on{color:var(--ink);box-shadow:inset 0 -2px 0 -0px var(--acc);border-radius:0}#u.dark .shots{background:#fffaf1c9;--ink:#211a13;--soft:#211a13d0}
.src{position:absolute;right:24px;bottom:28px;font-size:11.5px;color:var(--soft);text-align:right;width:240px}
.tall .w,.tall .w.right{left:20px;right:20px;top:62px;width:auto;text-align:left}.tall .w h1{font-size:33px}.tall .w .k{font-size:16px;margin-bottom:4px}.tall .w p{font-size:14px;margin-top:7px;margin-left:0}
.tall .notes{position:fixed;left:0;right:0;margin:0;display:flex;gap:10px;overflow-x:auto;padding:0 20px;scrollbar-width:none;pointer-events:auto;scroll-snap-type:x mandatory;scroll-padding:20px}.tall .notes>div{flex:0 0 min(250px,68vw);scroll-snap-align:start;border:0;border-radius:14px;padding:11px 13px;background:#14100cb8;color:#ffffffd8;font-size:13px}.tall #x,.tall .notes b{color:#fff;font-size:16px}.tall#u.dark .notes>div{background:#fffaf1e6;color:#211a13cc}.tall#u.dark .notes b{color:#211a13}
.tall .bar{left:14px;right:14px;transform:none;min-width:0;bottom:14px;padding-left:16px;font-size:14px;line-height:1.25}.tall .src{left:20px;right:20px;width:auto;text-align:left;font-size:10.5px;line-height:1.35}.tall .n{font-size:16px}.tall .n.big{font-size:21px}
#u.words-off>*:not(.bar):not(.shots):not(.src){opacity:0}`;

/* data: {facts, sources, assets, ask, stills, level, dpr}   kit: {surfaces, place, map} */
export async function start({ T, GLTF, scene, data, kit, mode = 'live' }) {
  const el = (t, c, s, up) => { const e = document.createElement(t); if (c) e.className = c; if (s != null) e.textContent = String(s); (up || ui).append(e); return e };
  const st = document.createElement('style'); st.textContent = CSS + (data.fonts || ''); document.head.append(st);
  const cv = document.createElement('canvas'); cv.id = 'c'; const ui = document.createElement('div'); ui.id = 'u'; ui.className = 'light'; document.body.append(cv, ui);
  const still = mode === 'still', post = m => { try { parent !== window && parent.postMessage({ big: 1, ...m }, '*') } catch (e) { } };
  const errors = []; addEventListener('error', e => errors.push(String(e.message).slice(0, 300))); addEventListener('unhandledrejection', e => errors.push(String(e.reason && e.reason.message || e.reason).slice(0, 300)));
  const con = console.error; console.error = (...a) => { const s = a.map(String).join(' '); if (/ERROR:|shader/i.test(s)) errors.push('shader: ' + (s.match(/ERROR:.*/g) || [s]).slice(0, 4).join(' | ').slice(0, 500)); con(...a) };
  const level = data.level || 'full', S = studio(T, cv, still ? 0 : level === 'cinematic' ? 4 : 2), cam = new T.PerspectiveCamera(35, 1, .1, 1e4), world = new T.Scene();
  let W = innerWidth, H = innerHeight, tall = W / H < .8;

  /* ---- light: one sun, one sky, both soft ---- */
  const lit = { dir: new T.Vector3(-.5, .7, .4).normalize(), sun: new T.Color(1, .92, .8), power: 4.2, soft: .03, sky: new T.Color(.8, .88, 1), skyPower: 1.3, center: new T.Vector3(), radius: 10, up: .08 };
  const sun = new T.DirectionalLight(0xffffff, 1), sky = new T.DirectionalLight(0xffffff, 1), hemi = new T.HemisphereLight(0xffffff, 0x88776a, 0);
  for (const l of [sun, sky]) { l.castShadow = true; const s = still || level === 'cinematic' ? 4096 : 2048; l.shadow.mapSize.set(s, s); world.add(l, l.target) } world.add(hemi);
  function aim(i, fast) {
    const { dir, radius: R, center: C } = lit, side = new T.Vector3(0, 1, 0).cross(dir); if (side.lengthSq() < 1e-6) side.set(1, 0, 0); side.normalize(); const t = dir.clone().cross(side);
    const a = 6.2832 * halton(i, 5), q = fast ? 0 : Math.sqrt(halton(i, 7)) * lit.soft, d = dir.clone().addScaledVector(side, Math.cos(a) * q).addScaledVector(t, Math.sin(a) * q).normalize();
    const b = 6.2832 * halton(i, 3), y = Math.sqrt(1 - halton(i, 2) * (1 - lit.up)), k = Math.sqrt(1 - y * y), e = new T.Vector3(Math.cos(b) * k, y, Math.sin(b) * k);
    for (const [l, v] of [[sun, d], [sky, e]]) { l.target.position.copy(C); l.position.copy(C).addScaledVector(v, R * 3); const c = l.shadow.camera; if (c.right !== R) { c.left = c.bottom = -R; c.right = c.top = R; c.near = R * .05; c.far = R * 6.5; c.updateProjectionMatrix(); l.shadow.bias = -.00025; l.shadow.normalBias = R * .0011 } l.target.updateMatrixWorld(); l.updateMatrixWorld() }
    sun.color.copy(lit.sun); sun.intensity = lit.power; sky.color.copy(lit.sky); hemi.color.copy(lit.sky); sky.intensity = fast ? 0 : lit.skyPower; sky.castShadow = !fast; hemi.intensity = fast ? lit.skyPower * 1.5 : 0;
  }

  /* ---- what the scene says ---- */
  const words = {}, spots = [], labels = [], shots = [], ticks = [], hooks = [], used = new Set(), drawn = [], measured = [], logs = [], photos = { n: 0, on: { value: 1 } }; let face = 'warm', accent = '#ffd9a0', ink = 'auto', clear = 'none', exposure = 0, key = 1, keyed = false;
  const num = (v, d) => Number.isFinite(+v) ? +v : d, fact = id => { const f = (data.facts || []).find(f => f.id === id); if (!f) throw new Error(`there is no fact "${id}"; the facts are ${(data.facts || []).map(f => f.id).join(', ')}`); return f.text ? f : Object.assign(f, { text: f.value + (f.unit ? (/^[%°]/.test(f.unit) ? '' : ' ') + f.unit : ''), toString() { return this.text } }) };
  const src = (n, kind) => { const s = (data.sources || {})[n]; if (!s || kind && s.kind !== kind) throw new Error(`there is no ${kind || 'source'} "${n}"; there are ${Object.keys(data.sources || {}).filter(k => !kind || data.sources[k].kind === kind).join(', ') || 'none'}`); used.add(n); return s };
  const url = p => { const a = (data.assets || {})[p]; if (!a) throw new Error('missing asset ' + p); return a };
  const B = {
    T, scene: world, get tall() { return tall }, get wide() { return !tall }, still, facts: data.facts || [], sources: data.sources || {}, fact,
    value(id) { const v = String(fact(id).value), m = v.replace(/(\d)[, \u00a0\u202f](?=\d{3}(?!\d))/g, '$1').match(/-?\d+(?:\.\d+)?/g); if (!m || m.length > 1) throw new Error(`fact ${id} is “${v.slice(0, 80)}”, which is ${m ? 'more than one number' : 'not a number'}: write its value in the geometry another way`); return Number(m[0]) },
    rnd: s => { const x = Math.sin(s * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x) },
    look(o = {}) { if (FACES[o.face]) face = o.face; if (o.accent) accent = o.accent; if (o.ink) ink = o.ink; if (o.exposure) exposure = num(o.exposure, 0); if (o.brightness) { key = num(o.brightness, 1); keyed = true } for (const [a, b] of [['vignette', 'vg'], ['bloom', 'bl'], ['grain', 'gr'], ['saturation', 'sat']]) if (o[a] != null) S.look[b].value = num(o[a], S.look[b].value); if (o.background) world.background = new T.Color(o.background) },
    light(o = {}) { if (o.from) lit.dir.copy(V3(T, o.from)).normalize(); if (o.color) lit.sun.set(o.color); if (o.power != null) lit.power = num(o.power, 4); if (o.soft != null) lit.soft = num(o.soft, .03); if (o.sky) lit.sky.set(o.sky); if (o.skyPower != null) lit.skyPower = num(o.skyPower, 1); if (o.center) lit.center.copy(V3(T, o.center)); if (o.radius) lit.radius = num(o.radius, 10) },
    around(build, o = {}) { const p = new T.PMREMGenerator(S.r), s = new T.Scene(); build(s); world.environment = p.fromScene(s, o.blur ?? .02, .1, 1e5).texture; world.environmentIntensity = o.power ?? .6 },
    words(o) { Object.assign(words, o); if (o.clear) clear = o.clear },
    label(at, text, sub, o = {}) { labels.push({ at: V3(T, at), text: String(text), sub: sub ? String(sub) : '', ...o }) },
    shot(name, o) { shots.push({ name: String(name), pos: V3(T, o.pos), look: V3(T, o.look), fov: num(o.fov, 32), blur: num(o.blur, 0), focus: o.focus == null ? null : typeof o.focus === 'number' ? o.focus : V3(T, o.focus), frame: (o.frame || []).map(p => V3(T, p)), only: o.only || null, enter: o.enter || null, tall: o.tall ? { ...o.tall, pos: o.tall.pos && V3(T, o.tall.pos), look: o.tall.look && V3(T, o.tall.look), frame: o.tall.frame && o.tall.frame.map(p => V3(T, p)) } : null }) },
    /* a place on the picture the page outside lays its own words over (the Goals scene); data: what it handed in */
    data: data.box || null, get room() { const p = data.pad || [0, 0, 0, 0]; return { w: W - p[1] - p[3], h: H - p[0] - p[2] } }, spot(name, corners) { spots.push({ name: String(name), at: corners.map(p => V3(T, p)) }) },
    log(...a) { if (logs.length < 60) logs.push(a.map(x => typeof x === 'string' ? x : JSON.stringify(x, (k, v) => typeof v === 'number' ? Math.round(v * 100) / 100 : v)).join(' ').slice(0, 1500)) },
    /* a number that was measured here, on the real map: it may be shown */
    measured(...n) { for (const v of n) if (Number.isFinite(v)) measured.push(v); return n[0] }, mood(k) { if (!keyed) key = k },
    drawn(...a) { drawn.push(...a.map(String)) }, tick(f) { ticks.push(f) }, every(f) { hooks.push(f) },
    async model(name) { const s = src(name, 'model'), g = await GLTF(url(s.file), p => (data.assets || {})[s.base + p]); g.scene.traverse(o => { if (o.isMesh) { o.castShadow = o.receiveShadow = true; for (const m of [].concat(o.material)) for (const t of [m.map, m.normalMap, m.roughnessMap]) if (t) t.anisotropy = 8 } }); return g.scene },
    async photo(name) { const s = src(name, 'photo'), t = await new T.TextureLoader().loadAsync(url(s.file)); t.colorSpace = T.SRGBColorSpace; t.anisotropy = 16; t.generateMipmaps = true; return t },
    surrounds: null,
    /* the material a photograph is shown with */
    asTaken(m) {
      photos.n++; m.toneMapped = false; m.customProgramCacheKey = () => 'taken';
      m.onBeforeCompile = s => {
        s.uniforms.uEx = S.look.ex; s.uniforms.uOn = photos.on; s.fragmentShader = `uniform float uEx,uOn;
vec3 asTaken(vec3 l){vec3 t=clamp(pow(max(l,0.),vec3(1./2.2)),0.,.985),x=t;for(int i=0;i<4;i++){vec3 f=.62*x+.38*x*x*(3.-2.*x)-t,g=.62+.38*6.*x*(1.-x);x=clamp(x-f/g,0.,1.);}
 vec3 r=clamp(inverse(mat3(1.60475,-.10208,-.00327,-.53108,1.10813,-.07276,-.07367,-.00605,1.07602))*pow(x,vec3(2.2)),0.,.96);
 vec3 a=1.-.983729*r,b=.0245786-.4329510*r,c=-(.000090537+.238081*r),q=(-b+sqrt(max(b*b-4.*a*c,0.)))/(2.*a);
 return max(inverse(mat3(.59719,.07600,.02840,.35458,.90834,.13383,.04823,.01566,.83777))*q+.0045,0.)/max(uEx,1e-3);}
` + s.fragmentShader.replace('#include <opaque_fragment>', 'gl_FragColor=vec4(asTaken(outgoingLight)*uOn,1.);')
      }; return m
    },
  };
  for (const x of ['OES_texture_float_linear', 'EXT_color_buffer_float']) S.r.getContext().getExtension(x); kit.surfaces(T, B, S.r); if (kit.place) B.place = (n, o) => kit.place(T, B, JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(url(src(n, 'place').file).split(',')[1]), c => c.charCodeAt(0)))), o); if (kit.map) B.map = o => { used.add('world'); return kit.map(T, B, JSON.parse(data.world), o) };
  B.shadowless = o => { o.traverse(m => { m.castShadow = false }); return o };

  const bad = async f => { try { await f() } catch (e) { errors.push(String(e && e.message || e).slice(0, 400) + (e && e.stack ? ' @ ' + (String(e.stack).match(/<anonymous>:\d+:\d+|blob:[^)]*:\d+:\d+/) || [''])[0].replace(/blob:.*?:(\d+:\d+)$/, 'line $1') : '')) } };
  if (data.box) await Promise.all(['500 40px Inter', '600 40px Inter', '600 40px Fraunces', '400 40px Fraunces', '400 40px Newsreader', '500 40px Newsreader', 'italic 400 40px Newsreader'].map(f => document.fonts.load(f).catch(() => 0)));   // words painted on things need the type first
  await bad(() => scene(B)); if (!shots.length) { errors.push('the scene has no shot: call B.shot(name, {pos, look, fov, frame})'); shots.push({ name: 'view', pos: new T.Vector3(0, 5, 12), look: new T.Vector3(), fov: 35, blur: 0, frame: [] }) }
  if (!world.environment) B.around(s => { s.background = lit.sky.clone().multiplyScalar(.5) }, { power: .5 });

  /* ---- the words on the screen ---- */
  const dom = {}; let at = 0, view = null, off = { yaw: 0, pitch: 0, zoom: 1 }, tone = 'light', from0 = 1, to0 = 1;
  function build() {
    ui.textContent = ''; ui.classList.toggle('tall', tall); ui.style.setProperty('--face', FACES[face] + ',Georgia,serif'); ui.style.setProperty('--acc', accent); const c = new T.Color(accent), y = .2126 * c.r + .7152 * c.g + .0722 * c.b; ui.style.setProperty('--onacc', y > .22 ? '#1a130b' : '#fff');
    dom.shade = el('div', 'shade'); if (data.quiet) dom.shade.style.display = 'none'; dom.svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); ui.append(dom.svg); dom.tags = labels.map(l => { const b = el('button', 'n' + (l.big ? ' big' : '')); b.type = 'button'; b.append(l.text); if (l.sub) el('small', '', l.sub, b); b.onclick = () => post({ tap: l.text }); return b });
    const w = dom.words = el('div', 'w' + (words.side === 'right' ? ' right' : '') + (words.notes && words.notes.length && !tall ? ' slim' : '')); if (words.kicker) el('div', 'k', words.kicker, w); if (words.title) el('h1', '', words.title, w); if (words.text) el('p', '', words.text, w);
    dom.notes = null; if (words.notes && words.notes.length) { const n = dom.notes = el('div', 'notes', null, w); for (const q of words.notes.slice(0, 5)) { const d = el('div', '', null, n); el('b', '', q.title, d); d.append(String(q.text || '')) } }
    dom.shots = null; if (shots.length > 1 && !data.quiet) { const s = dom.shots = el('div', 'shots'); shots.forEach((q, i) => { const b = el('button', i === at ? 'on' : '', q.name, s); b.type = 'button'; b.onclick = () => go(i) }) }
    dom.bar = null; if (words.ask) { const b = dom.bar = el('div', 'bar'); el('span', '', words.ask, b); const g = el('button', '', words.button || 'Ask', b); g.type = 'button'; g.onclick = () => post({ ask: words.ask }) }
    const cr = [...used].map(n => n === 'world' ? 'Coasts: Natural Earth' : data.sources[n].kind === 'photo' ? 'Photographs: ' + (data.sources[n].short || data.sources[n].credit) : data.sources[n].short || data.sources[n].credit).filter(Boolean); // the whole of it is behind ⋯
    dom.src = el('div', 'src', [...new Set(cr)].join('. ') + (cr.length ? '. ' : '') + (drawn.length ? (drawn.length > 1 ? drawn.slice(0, -1).join(', ') + ' and ' + drawn[drawn.length - 1] : drawn[0]).replace(/^./, m => m.toUpperCase()) + (drawn.length > 1 || /s$/.test(drawn[0]) ? ' are' : ' is') + ' drawn.' : '')); if (data.quiet) dom.src.style.display = 'none';
    place();
  }
  const R = e => { const b = e.getBoundingClientRect(); return { x: b.left, y: b.top, w: b.width, h: b.height } };
  function place() { // from the bottom up: bar, shots, credit, notes
    let y = H - 14; if (dom.bar) y = H - (tall ? 14 : 26) - dom.bar.offsetHeight; if (dom.shots) { dom.shots.style.top = (y - dom.shots.offsetHeight - 4) + 'px'; y -= dom.shots.offsetHeight + (tall ? 12 : 4) }
    if (tall) { dom.src.style.bottom = 'auto'; dom.src.style.top = (y - dom.src.offsetHeight - 6) + 'px'; y -= dom.src.offsetHeight + 10; if (dom.notes) { dom.notes.style.top = (y - dom.notes.offsetHeight - 4) + 'px'; y -= dom.notes.offsetHeight + 8 } }
    if (!tall && !still) { // a small window: the last notes and the credit give way to the bar (all of it is under ⋯ outside)
      const low = dom.bar ? R(dom.bar) : null, s = R(dom.src); if (low && s.x < low.x + low.w + 10) dom.src.style.display = 'none';
      if (dom.notes) for (const d of [...dom.notes.children].reverse()) { const q = R(d); if (q.y + q.h > y - 6) d.remove() }
    }
    const w = dom.words, b = { x: w.offsetLeft, y: w.offsetTop, w: w.offsetWidth, h: tall && dom.notes ? [...w.children].filter(c => c !== dom.notes).reduce((a, c) => Math.max(a, c.offsetTop + c.offsetHeight), 0) : w.offsetHeight }; dom.head = b;
    dom.safe = tall ? { l: 14, r: W - 14, t: b.y + b.h + 12, b: y - 6 } : { l: clear === 'left' ? b.x + b.w + 28 : 30, r: clear === 'right' ? b.x - 28 : W - 30, t: clear === 'top' ? b.y + b.h + 14 : 24, b: y - 8 };
    if (data.pad) { const p = data.pad; dom.safe = { l: p[3], r: W - p[1], t: p[0], b: H - p[2] } }
  }

  /* ---- the camera: a shot is fitted to the screen it is on, by what must be seen ---- */
  function frameOf(s) {
    const q = tall && s.tall ? { ...s, ...Object.fromEntries(Object.entries(s.tall).filter(([, v]) => v != null)) } : s, pos = q.pos.clone(), look = q.look.clone(); let fov = q.fov, ox = 0, oy = 0; const pts = q.frame;
    if (pts.length) for (let k = 0; k < 14; k++) {
      const c = new T.PerspectiveCamera(); c.position.copy(pos); c.lookAt(look); c.updateMatrixWorld(); const m = c.matrixWorldInverse; let a = 1e9, b = -1e9, d = 1e9, e = -1e9, behind = false;
      for (const p of pts) { const v = p.clone().applyMatrix4(m); if (v.z > -.01) { behind = true; continue } const x = v.x / -v.z, y = v.y / -v.z; a = Math.min(a, x); b = Math.max(b, x); d = Math.min(d, y); e = Math.max(e, y) }
      const sf = dom.safe, f = Math.min((sf.r - sf.l) / Math.max(1e-4, b - a), (sf.b - sf.t) / Math.max(1e-4, e - d)); fov = 2 * Math.atan(H / 2 / f) * 180 / Math.PI;
      if ((fov > (tall ? 62 : 58) || behind) && k < 13) { pos.sub(look).multiplyScalar(1.12).add(look); continue }
      ox = ((a + b) / 2 * f + W / 2 - (sf.l + sf.r) / 2) / W; oy = (H / 2 - (d + e) / 2 * f - (sf.t + sf.b) / 2) / H; break
    } else if (tall) fov = Math.min(66, 2 * Math.atan(Math.tan(q.fov * Math.PI / 360) * 1.45) * 180 / Math.PI);
    if (!pts.length && data.pad) { const sf = dom.safe; ox = (W / 2 - (sf.l + sf.r) / 2) / W; oy = (H / 2 - (sf.t + sf.b) / 2) / H }
    const D = pos.distanceTo(look), focus = q.focus == null ? D : typeof q.focus === 'number' ? q.focus : q.focus.clone().sub(pos).dot(look.clone().sub(pos).normalize());
    return { pos, look, fov, ox, oy, ap: q.blur, focus };
  }
  const turned = f => { const d = f.pos.clone().sub(f.look), s = new T.Spherical().setFromVector3(d); s.theta += off.yaw; s.phi = Math.min(1.54, Math.max(.05, s.phi + off.pitch)); s.radius *= off.zoom; const pos = f.look.clone().add(new T.Vector3().setFromSpherical(s)); return { ...f, pos, focus: f.focus * off.zoom } };
  const mix = (a, b, u) => { const l = (x, y) => x + (y - x) * u, d = Math.min(1, a.pos.distanceTo(b.pos) / 60) * 0; return { pos: a.pos.clone().lerp(b.pos, u).add(new T.Vector3(0, d, 0)), look: a.look.clone().lerp(b.look, u), fov: l(a.fov, b.fov), ox: l(a.ox, b.ox), oy: l(a.oy, b.oy), ap: l(a.ap, b.ap), focus: l(a.focus, b.focus) } };
  const paint = (fast) => { const o = turned(view), D = Math.max(o.pos.distanceTo(o.look), .5); for (const h of hooks) h({ camera: o.pos, look: o.look, fov: o.fov, aspect: W / H, ox: o.ox, oy: o.oy, shot: shots[at].name }); S.sample(world, cam, { ...o, near: Math.max(.02, D * .004), far: Math.max(D * 60, lit.radius * 40), fast, before: i => aim(i, fast) }) };

  /* ---- the light meter: a scene picks its mood, this picks the exposure ---- */
  /* A photograph is shown as it was taken, whatever light the scene is in: its material undoes the film (`asTaken`), so the
     meter looks at everything but the photographs, once for each shot, and then leaves the light alone. */
  const seen = q => { const v = view; view = q; photos.on.value = 0; S.reset(); paint(true); paint(true); const m = S.meter(true); photos.on.value = 1; view = v; S.reset(); return Math.max(.12, Math.min(8, m ? Math.min(.22 * key / Math.max(1e-4, m.mean), .62 * key / Math.max(1e-4, m.hi)) : 1)) };
  const calm = () => photos.n && !exposure;
  let metered = false; const expose = () => { if (calm()) return; if (exposure) { S.look.ex.value = exposure; return } const m = S.meter(), e = Math.min(.30 * key / Math.max(1e-4, m.mean), 2.1 * key / Math.max(1e-4, m.hi)); S.look.ex.value = metered ? S.look.ex.value * .5 + e * .5 : e; metered = true };

  /* ---- ink that can be read: light or dark is chosen from what is behind the words ---- */
  const px = document.createElement('canvas'), pc = px.getContext('2d', { willReadFrequently: true }); let grid = null;
  function look2() { px.width = 96; px.height = Math.max(8, Math.round(96 * H / W)); pc.drawImage(cv, 0, 0, px.width, px.height); const d = pc.getImageData(0, 0, px.width, px.height).data; grid = new Float32Array(px.width * px.height); for (let i = 0; i < grid.length; i++) grid[i] = (.2126 * d[i * 4] + .7152 * d[i * 4 + 1] + .0722 * d[i * 4 + 2]) / 255 }
  const under = r => { let s = 0, q = 0, n = 0; const k = px.width / W, all = []; for (let y = Math.max(0, Math.floor(r.y * k)); y < Math.min(px.height, Math.ceil((r.y + r.h) * k)); y++)for (let x = Math.max(0, Math.floor(r.x * k)); x < Math.min(px.width, Math.ceil((r.x + r.w) * k)); x++) { const v = grid[y * px.width + x]; s += v; q += v * v; n++; all.push(v) } if (!n) return { m: .5, d: 0, lo: .5, hi: .5 }; all.sort((a, b) => a - b); return { lo: all[Math.floor(n * .06)], hi: all[Math.min(n - 1, Math.floor(n * .94))], m: s / n, d: Math.sqrt(Math.max(0, q / n - s * s / n / n)) } };
  function tint() {
    look2(); const u = under(dom.head); const wl = Math.max(0, (u.hi - .46) * 1.5), wd = Math.max(0, (.60 - u.lo) * 1.45); tone = ink === 'auto' ? (wd < wl - .06 ? 'dark' : 'light') : ink; ui.classList.toggle('dark', tone === 'dark'); ui.classList.toggle('light', tone !== 'dark');
    // a shade behind the words only where the picture would make them hard to read
    const need = tone === 'light' ? wl : wd, c = tone === 'light' ? '10,8,6' : '250,245,235', h = dom.head.y + dom.head.h, a = Math.min(.78, need); dom.shade.style.height = (tall || clear === 'top' ? h + 70 : h * 1.9) + 'px'; dom.shade.style.background = a > .05 ? (tall || clear === 'top' || words.side === 'center' ? `linear-gradient(rgba(${c},${a}),rgba(${c},${a * .9}) 66%,rgba(${c},0))` : `radial-gradient(120% 130% at ${words.side === 'right' ? 100 : 0}% 0%,rgba(${c},${a}),rgba(${c},${a * .9}) 38%,rgba(${c},0) 76%)`) : 'none';
    for (const e of [dom.src]) if (e) { const q = under(R(e)), d = q.lo + q.hi > 1.12; e.classList.toggle('dark', d); e.classList.toggle('light', !d) }
  }

  /* ---- labels: on the thing they name, never over each other or the words ---- */
  const placed = [];
  function tags() {
    placed.length = 0; dom.svg.textContent = ''; const o = turned(view); cam.position.copy(o.pos); cam.lookAt(o.look); cam.fov = o.fov; cam.aspect = W / H; cam.setViewOffset(W, H, o.ox * W, o.oy * H, W, H); cam.updateMatrixWorld();
    const taken = [dom.bar, dom.shots, dom.src].filter(Boolean).map(R); if (dom.notes && tall) taken.push(R(dom.notes)); taken.push(dom.head, { x: W - 172, y: 0, w: 172, h: 62 }); if (data.quiet && data.pad) taken.push({ x: 0, y: H - data.pad[2] + 6, w: W, h: data.pad[2] }, { x: 0, y: -40, w: W, h: 44 + data.pad[0] * .9 }); const hit = b => taken.some(q => b.x < q.x + q.w + 6 && b.x + b.w + 6 > q.x && b.y < q.y + q.h + 4 && b.y + b.h + 4 > q.y);
    const pts = labels.map((l, i) => { const p = l.at.clone().project(cam); return { l, i, x: (p.x + 1) / 2 * W, y: (1 - p.y) / 2 * H, on: p.z < 1 && p.z > -1 } }).sort((a, b) => (b.l.big ? 1 : 0) - (a.l.big ? 1 : 0) || a.i - b.i);
    for (const p of pts) {
      const b = dom.tags[p.i], show = p.on && p.x > 4 && p.x < W - 4 && p.y > 4 && p.y < H - 4 && (!p.l.shots || p.l.shots.includes(shots[at].name)) && !(tall && p.l.wideOnly); b.style.display = show ? '' : 'none'; if (!show) { placed.push({ text: p.l.text, hidden: 'not in view' }); continue }
      const w = b.offsetWidth, h = b.offsetHeight; let done = null; const ups = p.l.flat ? [0] : p.l.close ? [16, 34, 56, 78] : [16, 34, 56, 82, 112, 146, 184], order = p.l.below ? [-1, 1] : [1, -1];
      find: for (const g of ups) for (const s of order) for (const sh of [0, -.32, .32, -.5, .5]) { const x = Math.max(10, Math.min(W - w - 10, p.l.flat === 'left' ? p.x - w : p.l.flat === 'right' ? p.x : p.x - w / 2 + sh * w)), y = p.l.flat ? p.y - h / 2 : s > 0 ? p.y - g - h : p.y + g, r = { x, y, w, h }; if (y < 8 || y + h > H - 8 || hit(r)) continue; done = { ...r, s, g }; break find }
      if (!done) { b.style.display = 'none'; placed.push({ text: p.l.text, hidden: 'no room' }); continue }
      taken.push(done); b.style.textAlign = p.l.flat === 'left' ? 'right' : p.l.flat === 'right' ? 'left' : ''; b.style.left = done.x + 'px'; b.style.top = done.y + 'px'; const u = under(done), dk = data.quiet && ink !== 'auto' ? ink === 'dark' : u.m > .58; b.classList.toggle('dark', dk); b.classList.toggle('light', !dk); placed.push({ text: p.l.text, x: done.x, y: done.y, w, h });
      if (!p.l.flat) { const col = p.l.big ? accent : dk ? '#211a13' : '#fff', y2 = done.s > 0 ? done.y + h + 3 : done.y - 3, x2 = Math.max(done.x + 8, Math.min(done.x + w - 8, p.x)), mk = (t, a) => { const e = document.createElementNS('http://www.w3.org/2000/svg', t); for (const k in a) e.setAttribute(k, a[k]); dom.svg.append(e) }; mk('line', { x1: p.x, y1: p.y, x2, y2, stroke: col, 'stroke-opacity': .75, 'stroke-width': 1.2 }); mk('circle', { cx: p.x, cy: p.y, r: p.l.big ? 4.5 : 2.8, fill: col }) }
    }
  }

  /* where each named spot is on this picture, and whether dark or light words can be read on it */
  function spotted() {
    if (!spots.length) return {}; const o = turned(view), c = new T.PerspectiveCamera(o.fov, W / H, .1, 1e4), out = {}; c.position.copy(o.pos); c.lookAt(o.look); c.setViewOffset(W, H, o.ox * W, o.oy * H, W, H); c.updateMatrixWorld();
    for (const s of spots) { let a = 1e9, b = -1e9, d = 1e9, e = -1e9; for (const p of s.at) { const v = p.clone().project(c), x = (v.x + 1) / 2 * W, y = (1 - v.y) / 2 * H; a = Math.min(a, x); b = Math.max(b, x); d = Math.min(d, y); e = Math.max(e, y) } const [L, R] = [s.at[0], s.at[1] || s.at[0]].map(p => (p.clone().project(c).x + 1) / 2 * W), u = grid ? under({ x: a, y: d, w: b - a, h: (e - d) * .34 }) : { m: .7 }; out[s.name] = { x: +(a / W).toFixed(4), y: +(d / H).toFixed(4), w: +((b - a) / W).toFixed(4), h: +((e - d) / H).toFixed(4), l: +((L - a) / W).toFixed(4), r: +((b - R) / W).toFixed(4), ink: u.m > .46 ? 'dark' : 'light' } }
    return out;
  }

  /* ---- running ---- */
  let from = null, t0 = 0, dur = 0, moving = 0, dirty = true, busy = false, want = 1, target = still ? 0 : level === 'cinematic' ? 96 : 48, slow = [];
  const dpr = () => Math.min(data.dpr || devicePixelRatio || 1, 2);
  function resize() { W = innerWidth; H = innerHeight; const was = tall; tall = W / H < .8; if (was !== tall && !still) { } build(); view = frameOf(shots[at]); dirty = true }
  async function go(i, instant) { at = (i + shots.length) % shots.length; if (dom.shots) [...dom.shots.children].forEach((b, k) => { b.classList.toggle('on', k === at); if (k === at) b.scrollIntoView({ inline: 'center', block: 'nearest' }) }); const to = frameOf(shots[at]); if (calm() && !still) { from0 = S.look.ex.value; to0 = seen(to) } if (shots[at].enter) await bad(() => shots[at].enter()); from = view; off = { yaw: 0, pitch: 0, zoom: 1 }; if (instant || !from) { view = to; from = null } else { t0 = performance.now(); dur = 1700; from.to = to } dirty = true; post({ shot: shots[at].name }) }
  const report = () => ({ errors: [...new Set(errors)].slice(0, 8), shot: shots[at].name, shots: shots.map(s => s.name), size: [W, H], notes: (words.notes || []).map(n => [String(n.title || ''), String(n.text || '')]), words: [words.kicker, words.title, words.text, words.ask, words.button, ...(words.notes || []).flatMap(n => [n.title, n.text]), ...labels.flatMap(l => [l.text, l.sub]), ...shots.map(s => s.name)].filter(Boolean).map(String), title: words.title || '', labels: placed, spots: spotted(), head: dom.head, safe: dom.safe, measured, logs, used: [...used], drawn, light: (() => { look2(); const a = [...grid].sort((p, q) => p - q); return { mean: +(a.reduce((p, q) => p + q, 0) / a.length).toFixed(3), lo: +a[Math.floor(a.length * .05)].toFixed(3), hi: +a[Math.floor(a.length * .95)].toFixed(3) } })(), triangles: (() => { let n = 0; world.traverse(o => { if (o.isMesh && o.geometry) n += (o.geometry.index ? o.geometry.index.count : (o.geometry.attributes.position || { count: 0 }).count) / 3 * (o.count || 1) }); return Math.round(n) })(), samples: S.n });

  // the type first: a line that wraps after the layout was worked out puts the bar over the shots
  await Promise.all([FACES[face], 'Inter'].flatMap(n => ['440 20px ', '560 14px '].map(w => document.fonts.load(w + n).catch(() => 0))));
  build(); view = frameOf(shots[0]); if (shots[0].enter) await bad(() => shots[0].enter());
  await Promise.all(['Fraunces', 'Newsreader', 'Corm', 'Inter'].map(f => document.fonts.load(`500 20px ${f}`).catch(() => 0)));
  if (still) { // a photograph: one shot, painted to the end
    window.BIG = { report, shots: shots.map(s => s.name), async take(name, n = 16, bare = false) { ui.classList.toggle('bare', bare); const i = shots.findIndex(s => s.name === name); await go(i < 0 ? 0 : i, true); W = innerWidth; H = innerHeight; tall = W / H < .8; build(); view = frameOf(shots[at]); S.size(Math.round(W * (data.dpr || 1)), Math.round(H * (data.dpr || 1))); if (calm()) S.look.ex.value = seen(view); S.reset(); metered = false; for (let k = 0; k < n; k++) { await bad(() => { for (const f of ticks) f(0, 0) }); paint(false); if (k === Math.min(3, n - 1)) expose(); await new Promise(r => setTimeout(r)) } expose(); S.show(); tint(); tags(); await document.fonts.ready; return report() } };
    window.BIG_READY = true; return;
  }
  let paused = false; if (calm()) { from0 = to0 = S.look.ex.value = seen(view); metered = true }
  let last = 0, alive = performance.now() + 5000, clock = 0;
  const fit = q => S.size(Math.max(2, Math.round(W * q)), Math.max(2, Math.round(H * q)));
  function loop(now) {
    requestAnimationFrame(loop); if (document.hidden || paused) return; const dt = Math.min(.1, (now - last) / 1000 || 0); last = now;
    if (from) { const u = Math.min(1, (now - t0) / dur), e = u * u * u * (u * (u * 6 - 15) + 10); view = mix(from, from.to, e); if (calm()) S.look.ex.value = from0 + (to0 - from0) * e; if (u >= 1) { view = from.to; from = null } dirty = true }
    const go2 = dirty || now < moving || ticks.length && now < alive;
    if (go2) {
      const a = performance.now(); clock += dt; for (const f of ticks) bad(() => f(clock, dt)); fit(want); S.reset(); paint(true); if (level === 'cinematic') { paint(true); paint(true) } if (!metered || now - (loop.m || 0) > 400) { expose(); loop.m = now } S.show(); S.r.getContext().finish(); if (!grid || now - (loop.g || 0) > 300) { tint(); loop.g = now } tags(); dirty = false; loop.done = 0;
      if (slow.length < 24) { slow.push(performance.now() - a); if (slow.length === 24) { const s = [...slow].sort((p, q) => p - q)[12]; post({ pace: +s.toFixed(1) }) } }
    } else if (!loop.done || S.n < target) {
      if (!loop.done) { fit(dpr()); S.reset(); loop.done = 1; loop.x = 0 } const a = performance.now(); do { paint(false) } while (performance.now() - a < 12 && S.n < target); if (S.n === 4 || S.n === target) expose(); if (S.n > 3) S.show(); if (S.n === 5 || S.n >= target) { tint(); tags() } if (spots.length && (S.n === 5 || S.n >= target)) post({ spots: spotted(), shot: shots[at].name }); if (S.n >= target) post({ painted: S.n });
    }
  }
  const touch = () => { moving = performance.now() + 160; dirty = true; alive = performance.now() + 2500 };
  const P = new Map; let pin = 0; cv.addEventListener('pointerdown', e => { cv.setPointerCapture(e.pointerId); P.set(e.pointerId, [e.clientX, e.clientY]); cv.classList.add('drag') }); for (const n of ['pointerup', 'pointercancel']) cv.addEventListener(n, e => { P.delete(e.pointerId); pin = 0; if (!P.size) cv.classList.remove('drag') });
  cv.addEventListener('pointermove', e => { const p = P.get(e.pointerId); if (!p) return; const dx = e.clientX - p[0], dy = e.clientY - p[1]; P.set(e.pointerId, [e.clientX, e.clientY]); if (P.size > 1) { const [a, b] = [...P.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]); if (pin) off.zoom = Math.max(.35, Math.min(1.9, off.zoom * pin / d)); pin = d } else { off.yaw = Math.max(-1.1, Math.min(1.1, off.yaw - dx * .0042)); off.pitch = Math.max(-.5, Math.min(.45, off.pitch - dy * .0032)) } touch() });
  cv.addEventListener('wheel', e => { e.preventDefault(); off.zoom = Math.max(.35, Math.min(1.9, off.zoom * Math.exp(Math.max(-60, Math.min(60, e.deltaY)) * .0016))); touch() }, { passive: false }); cv.addEventListener('dblclick', () => go(at));
  addEventListener('keydown', e => { if (e.key === 'ArrowRight') go(at + 1); else if (e.key === 'ArrowLeft') go(at - 1) }); addEventListener('resize', resize);
  addEventListener('message', e => { if (e.source !== parent) return; const m = e.data || {}; if (Array.isArray(m.pad)) { data.pad = m.pad.slice(0, 4).map(v => num(v, 0)); place(); if (m.shot == null) go(at) } if (m.shot != null) go(typeof m.shot === 'number' ? m.shot : Math.max(0, shots.findIndex(s => s.name === m.shot))); if (m.pause != null) paused = !!m.pause; if (m.words != null) ui.classList.toggle('words-off', !m.words) });
  // it opens with a slow push in, unless motion is unwelcome
  if (!matchMedia('(prefers-reduced-motion: reduce)').matches) { const to = view; from = { ...to, pos: to.pos.clone().sub(to.look).multiplyScalar(1.16).add(to.look), focus: to.focus * 1.16, to }; view = from; t0 = performance.now() + 60; dur = 2600 }
  requestAnimationFrame(loop); post({ ready: 1, shots: shots.map(s => s.name), errors });
}
