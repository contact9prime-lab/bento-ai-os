/* ================= app icon system =================
   Squircle tiles: a curated duotone gradient + a white SVG glyph per app.
   Unknown / user-built apps fall back to their emoji on a generated gradient tile. */
const ICONS={
  work:['#818CF8','#4338CA','<path d="M5 18.5h14"/><path d="M6.5 15v-3.2M11 15V8.6M15.5 15v-5"/><path d="M15.5 6.2l.7-1.7.7 1.7 1.7.7-1.7.7-.7 1.7-.7-1.7-1.7-.7Z"/>'],
  chat:['#4AA9FF','#0A5FD9','<path d="M12 4.3c-4.5 0-8.1 2.9-8.1 6.5 0 2 1.1 3.9 2.9 5.1l-.6 3.6 3.6-1.9c.7.1 1.4.2 2.2.2 4.5 0 8.1-2.9 8.1-6.5S16.5 4.3 12 4.3Z"/><path d="M8.6 10.8h.01M12 10.8h.01M15.4 10.8h.01" stroke-width="2.3"/>'],
  office:['#FBBF24','#EA580C','<path d="M5.5 11.2h13v2.4h-13z"/><path d="M7.2 13.6V19M16.8 13.6V19"/><circle cx="9" cy="6.8" r="2"/><path d="M6.4 11.2c0-1.6 1.2-2.6 2.6-2.6s2.6 1 2.6 2.6"/><path d="M14.2 4.4h5.2a1.2 1.2 0 0 1 1.2 1.2v2.2a1.2 1.2 0 0 1-1.2 1.2h-2.6l-1.8 1.4V9h-.8A1.2 1.2 0 0 1 13 7.8V5.6a1.2 1.2 0 0 1 1.2-1.2Z"/>'],
  timetravel:['#22D3EE','#0E7490','<circle cx="12" cy="12" r="7.6"/><path d="M12 7.6V12l3 2"/><path d="M3.6 9.4 4.4 12l2.6-.8"/>'],
  arena:['#F59E0B','#B45309','<rect x="3.8" y="5" width="7.4" height="14" rx="1.6"/><rect x="12.8" y="5" width="7.4" height="14" rx="1.6"/><path d="M6 9h3M15 9h3M6 12h2M15 12h2.4"/>'],
  shortcuts:['#94A3B8','#475569','<rect x="3" y="6.5" width="18" height="11" rx="2"/><path d="M6.5 10h.01M9.5 10h.01M12.5 10h.01M15.5 10h.01M17.5 10h.01M6.5 13.2h.01M17.5 13.2h.01M9 14h6" stroke-width="1.9"/>'],
  drama:['#F472B6','#BE185D','<rect x="4" y="5.5" width="16" height="13" rx="2"/><path d="M4 9.5h16"/><path d="M7.5 5.5l1.6 4M12 5.5l1.6 4M16.5 5.5l1.6 4"/><path d="M10.4 12.6l3.8 2.1-3.8 2.1z"/>'],
  teamchat:['#34D399','#047857','<path d="M4 6.6c0-.9.7-1.6 1.6-1.6h8.2c.9 0 1.6.7 1.6 1.6v5.2c0 .9-.7 1.6-1.6 1.6H9.2L6 16v-2.6h-.4c-.9 0-1.6-.7-1.6-1.6Z"/><path d="M18.2 9.4h.2c.9 0 1.6.7 1.6 1.6v5c0 .9-.7 1.6-1.6 1.6H18V20l-3.2-2.4h-3.4c-.9 0-1.6-.7-1.6-1.6v-.4"/>'],
  taskmgr:['#6B7684','#39414E','<path d="M3.8 12.2h3.6l2.4-5.8 4.2 11.2 2.4-5.4h3.8"/>'],
  terminal:['#4A5160','#1E222B','<path d="M6.5 8.2l4 3.8-4 3.8"/><path d="M12.8 16.4h4.7"/>'],
  appwindow:['#64748B','#334155','<rect x="4" y="5" width="16" height="13" rx="2"/><path d="M4 9h16"/><path d="M9 13.5l2 2 4-4"/>'],
  browser:['#38BDF8','#0369A1','<circle cx="12" cy="12" r="7.8"/><path d="M4.2 12h15.6"/><path d="M12 4.2c2.3 2.2 3.6 4.9 3.6 7.8s-1.3 5.6-3.6 7.8c-2.3-2.2-3.6-4.9-3.6-7.8S9.7 6.4 12 4.2Z"/>'],
  files:['#60A5FA','#2563EB','<path d="M4 7.3c0-.8.6-1.4 1.4-1.4h4.1l1.9 2.4h7.2c.8 0 1.4.6 1.4 1.4v7.9c0 .8-.6 1.4-1.4 1.4H5.4c-.8 0-1.4-.6-1.4-1.4Z"/><path d="M4 10.7h16"/>'],
  apps:['#A78BFA','#6D28D9','<rect x="4.6" y="4.6" width="6" height="6" rx="1.7"/><rect x="13.4" y="4.6" width="6" height="6" rx="1.7"/><rect x="4.6" y="13.4" width="6" height="6" rx="1.7"/><rect x="13.4" y="13.4" width="6" height="6" rx="1.7"/>'],
  control:['#94A3B8','#475569','<path d="M4.5 8.2h6.6m4.2 0h4.2M4.5 15.8h2.4m4.2 0h8.4"/><circle cx="13.5" cy="8.2" r="2.1"/><circle cx="9" cy="15.8" r="2.1"/>'],
  models:['#C084FC','#7C3AED','<rect x="7.2" y="7.2" width="9.6" height="9.6" rx="2"/><path d="M10 4.2v3M14 4.2v3M10 16.8v3M14 16.8v3M4.2 10h3M4.2 14h3M16.8 10h3M16.8 14h3"/>'],
  profile:['#22D3EE','#0891B2','<rect x="3.8" y="5.8" width="16.4" height="12.4" rx="2"/><circle cx="9" cy="10.8" r="1.7"/><path d="M6.3 15.6c.5-1.4 1.5-2.1 2.7-2.1s2.2.7 2.7 2.1M14.6 9.8h3.6M14.6 13h3.6"/>'],
  flowrun:['#FDBA74','#C2410C','<circle cx="5.6" cy="12" r="2"/><circle cx="18.4" cy="7.4" r="2"/><circle cx="18.4" cy="16.6" r="2"/><path d="M7.5 11.2l9-3.2M7.5 12.8l9 3.2"/>'],
  task:['#38BDF8','#0369A1','<rect x="3.6" y="5" width="16.8" height="14" rx="2"/><path d="M7.4 10l2.6 2.4-2.6 2.4"/><path d="M12.4 15h4.2"/>'],
  publish:['#A78BFA','#6366F1','<path d="M12 15V4.6"/><path d="M7.6 8.8 12 4.4l4.4 4.4"/><path d="M4.6 14.4v3.4a1.8 1.8 0 0 0 1.8 1.8h11.2a1.8 1.8 0 0 0 1.8-1.8v-3.4"/>'],
  stage:['#FB7185','#BE123C','<rect x="3.6" y="5" width="16.8" height="11.4" rx="2"/><path d="M10.4 8.4v4.8l4-2.4z"/><path d="M8 19.4h8"/>'],
  brief:['#F59E0B','#B45309','<path d="M12 4l7 14H5z"/><path d="M12 10v4"/>'],
  jobs:['#34D399','#059669','<circle cx="12" cy="12.6" r="7.2"/><path d="M12 8.8v3.8l2.6 1.6"/><path d="M9.2 3.8h5.6"/>'],
  spaces:['#F472B6','#BE185D','<rect x="4" y="4.6" width="7" height="7" rx="1.6"/><rect x="13" y="4.6" width="7" height="7" rx="1.6"/><rect x="4" y="13.4" width="7" height="7" rx="1.6"/><path d="M16.5 13.8v6.4M13.3 17h6.4"/>'],
  timeline:['#38BDF8','#1D4ED8','<path d="M6.4 4.4v15.2"/><circle cx="6.4" cy="8" r="1.8"/><circle cx="6.4" cy="16" r="1.8"/><path d="M10 8h9.6M10 16h6.4"/>'],
  gallery:['#F59E0B','#B45309','<rect x="3.6" y="5.2" width="16.8" height="13.6" rx="2"/><circle cx="8.6" cy="10" r="1.6"/><path d="M3.9 16.4l4.5-4.2 3.4 3.1 3-2.7 5.1 4.5"/>'],
  mcp:['#FBBF24','#D97706','<path d="M9.2 4.4v3.4M14.8 4.4v3.4"/><path d="M7 7.8h10v3.2a5 5 0 0 1-10 0Z"/><path d="M12 16v3.6"/>'],
  telegram:['#3EB6F1','#1D6FD2','<path d="M20.3 4.6 4.2 11.4l4.8 1.8 1.9 4.9 2.8-3.5 4.3 2Z"/><path d="M9 13.2l10.4-8"/>'],
  logs:['#A8A29E','#57534E','<path d="M7 4.6h6.8l3.8 3.8v11H7Z"/><path d="M13.6 4.8v3.8h3.8"/><path d="M9.6 12.6h4.8M9.6 15.6h4.8"/>'],
  remotedesk:['#34D399','#064E3B','<rect x="2.6" y="4.4" width="13.4" height="9.2" rx="1.6"/><path d="M6.6 16.6h5.4"/><rect x="15.6" y="10.4" width="5.8" height="9.6" rx="1.6"/><path d="M17.9 18.2h1.2"/>'],
  hostscreen:['#38BDF8','#0C4A6E','<rect x="3.2" y="5" width="17.6" height="11.4" rx="1.8"/><path d="M8.4 19.4h7.2M12 16.4v3"/><path d="M6.6 12.6l2.6-2.6 2 2 3.2-3.4 3 3.2"/>'],
  skills:['#34D399','#059669','<path d="M5.4 5.6c0-.9.7-1.6 1.6-1.6h11.6v14.4H7a1.6 1.6 0 0 0-1.6 1.6Z"/><path d="M5.4 5.6V20M9.3 8h5.4"/>'],
  store:['#3B82F6','#1E40AF','<path d="M6.2 8.6h11.6l-1 10.8H7.2Z"/><path d="M9.1 8.6V7.2a2.9 2.9 0 0 1 5.8 0v1.4"/>'],
  studio:['#FB7185','#E11D48','<path d="M14.9 6.1a4 4 0 0 0-5.3 5L4.5 16.2l3.3 3.3 5.1-5.1a4 4 0 0 0 5-5.3l-2.7 2.7-2-2Z"/>'],
  themes:['#F472B6','#DB2777','<path d="M12 4.2a7.8 7.8 0 1 0 0 15.6c1.2 0 1.9-.7 1.9-1.7 0-.6-.3-1-.7-1.4-.3-.4-.5-.7-.5-1.1 0-.9.8-1.6 1.9-1.6h1.6a3.5 3.5 0 0 0 3.5-3.4C19.6 6.9 16.1 4.2 12 4.2Z"/><circle cx="8.2" cy="9" r=".9" fill="#fff" stroke="none"/><circle cx="12" cy="7.4" r=".9" fill="#fff" stroke="none"/><circle cx="15.8" cy="9" r=".9" fill="#fff" stroke="none"/><circle cx="7.6" cy="13" r=".9" fill="#fff" stroke="none"/>'],
  personalize:['#2DD4BF','#0EA5E9','<rect x="4" y="5.2" width="16" height="13.6" rx="2"/><circle cx="9" cy="9.8" r="1.5"/><path d="M4.4 16.2l4.3-3.8 3.4 2.9 3-2.5 4.5 3.6"/>'],
  snapshots:['#67E8F9','#0E7490','<path d="M5.4 5.6v3.8h3.8"/><path d="M5.7 9.2A7.8 7.8 0 1 1 4.2 12"/><path d="M12 8.6V12l2.6 1.6"/>'],
  tokens:['#86EFAC','#16A34A','<path d="M5.2 19.4v-5.6M9.8 19.4V9.4M14.4 19.4v-7.6M19 19.4V5.2"/>'],
  settings:['#9CA3AF','#4B5563','<circle cx="12" cy="12" r="3.1"/><path d="M12 3.8v2.4M12 17.8v2.4M20.2 12h-2.4M6.2 12H3.8M17.8 6.2l-1.7 1.7M7.9 16.1l-1.7 1.7M17.8 17.8l-1.7-1.7M7.9 7.9 6.2 6.2"/>'],
  about:['#6366F1','#7E22CE','<rect x="4" y="4" width="7" height="7" rx="2.4"/><rect x="13" y="4" width="7" height="7" rx="2.4"/><path d="M5.8 8.4q1.7-2 3.4 0M14.8 8.4q1.7-2 3.4 0"/><path d="M6 13.2h12a.8.8 0 0 1 .8.8c0 3-3 5.4-6.8 5.4S5.2 17 5.2 14a.8.8 0 0 1 .8-.8Z"/>'],
  docs:['#D9A66C','#A16207','<path d="M12 6.6C10.6 5.5 8.7 4.9 6.6 4.9c-.9 0-1.8.1-2.6.4v13c.8-.3 1.7-.4 2.6-.4 2.1 0 4 .6 5.4 1.7 1.4-1.1 3.3-1.7 5.4-1.7.9 0 1.8.1 2.6.4v-13c-.8-.3-1.7-.4-2.6-.4-2.1 0-4 .6-5.4 1.7Z"/><path d="M12 6.6v13"/>'],
  /* The eight below are System apps that had no tile at all. `appIcon()` falls back
     to `iconTile()`, so they were drawn either as a bare text glyph on a generated
     gradient (⚙ ◎ ⛔ ▲ ◱ 🧪) or — for `permissions` and `train`, whose icon field is
     empty — as a single monogram letter. Every one of them sits in the System group
     of the deck, so the one screen where they all appear together was also the
     screen where the inconsistency was most obvious. */
  mission:['#818CF8','#3730A3','<circle cx="12" cy="12" r="7.8"/><circle cx="12" cy="12" r="3.4"/><path d="M12 1.8v2.6M12 19.6v2.6M1.8 12h2.6M19.6 12h2.6"/>'],
  /* A display with its own controls, NOT another gear: `settings` is already a gear
     and `control` is already bare sliders, so at 46px a third variation on either
     reads as a duplicate of whichever it sits next to in the deck. Two gears was the
     first attempt and became visual noise at tile size. */
  syssettings:['#8B93A5','#3B4453','<rect x="3.2" y="4.8" width="17.6" height="12" rx="1.8"/><path d="M8.6 19.8h6.8M12 16.8v3"/><path d="M6.6 8.6h4.2m2.4 0h4.2M6.6 12.8h7.4m2.4 0h1.4"/><circle cx="12.2" cy="8.6" r="1.5"/><circle cx="15.2" cy="12.8" r="1.5"/>'],
  permissions:['#F2B33D','#B45309','<circle cx="8.6" cy="10.2" r="3.4"/><path d="M11.4 12.4l7 7M16.6 17.6l1.6-1.6M18.9 15.3l1.5-1.5"/>'],
  setup:['#5EEAD4','#0F766E','<path d="M6.2 20V4.6l10.2 3.2-10.2 3.2"/><path d="M6.2 4.6h.01"/><circle cx="17.6" cy="16.4" r="2.6"/><path d="M17.6 12.6v1M17.6 19.2v1M13.8 16.4h1M20.4 16.4h1"/>'],
  devices:['#34D399','#0F766E','<rect x="3.5" y="5" width="10" height="7.5" rx="1.4"/><path d="M6.5 15.5h4"/><rect x="15" y="8" width="5.5" height="9" rx="1.2"/><circle cx="8.5" cy="18.6" r="1.3"/><path d="M8.5 15.5v1.8"/>'],
  users:['#38BDF8','#1E40AF','<circle cx="9" cy="9.2" r="2.9"/><path d="M3.6 18.6c.7-3 2.8-4.6 5.4-4.6s4.7 1.6 5.4 4.6"/><circle cx="16.8" cy="10.2" r="2.1"/><path d="M15.6 14.2c2.2.2 3.9 1.7 4.6 4.4"/>'],
  goals:['#5EEAD4','#0F766E','<path d="M6 21V4.5"/><path d="M6 5h11.5l-2.8 4 2.8 4H6"/><path d="M10 21h8"/>'],
  projects:['#7DD3FC','#2563EB','<path d="M6 3.5v11"/><circle cx="6" cy="17.5" r="2.5"/><circle cx="18" cy="6.5" r="2.5"/><path d="M18 9c0 5-6 4.5-10.5 7.2"/>'],
  train:['#C084FC','#6D28D9','<path d="M3.8 5.6 12 9.2l8.2-3.6L12 2Z"/><path d="M6.6 10.6v3.9c0 1.8 2.4 3.2 5.4 3.2s5.4-1.4 5.4-3.2v-3.9"/><path d="M20.2 5.6v6.2"/>'],
  /* a shield with a pulse on it: what protects this machine, and whether it is working */
  oversight:['#FDBA74','#C2410C','<path d="M12 3.2 5.2 5.7v5.4c0 4.2 2.8 7.7 6.8 9.4 4-1.7 6.800-5.200 6.800-9.400V5.700Z"/><path d="M8 12.300h2l1.300-2.600 1.800 4.800 1.200-2.200H16.200"/>'],
  evals:['#4ADE80','#15803D','<path d="M9.6 3.4v5.2L5.2 17a2.4 2.4 0 0 0 2.1 3.6h9.4a2.4 2.4 0 0 0 2.1-3.6l-4.4-8.4V3.4"/><path d="M8.6 3.4h6.8"/><path d="M7.4 13.6h9.2"/>'],
};
/* A built app may choose one of the SAME glyph tiles the OS uses for itself, by
   storing `glyph:<key>` as its icon. That is the whole reason this is not an
   emoji field: a user app picking "tasks" gets the real duotone tile, so a built
   app sits on the desktop looking like it belongs there rather than like a
   sticker. An empty icon still means "monogram", which stays the default. */
function glyphTile(key,px,cls){
  const ic=ICONS[key];if(!ic)return '';
  return `<span class="aicon${cls?' '+cls:''}" style="width:${px}px;height:${px}px;background:linear-gradient(180deg,${ic[0]},${ic[1]})">`+
    `<svg viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">${ic[2]}</svg></span>`;
}
/* One place that turns a stored icon value into a tile, for anything that holds
   an app record rather than an app id (App Studio, the Store, import previews). */
/* Is this icon string something we can draw AS TEXT in a tile?

   An icon is an emoji or a short glyph. It is also model-supplied — the builder
   writes it — so this has to hold for anything a model might put there, not for
   what a well-behaved one would. Two things went wrong when it did not:

   - A URL (`https://raw.githubusercontent.com/…/pill.svg`) was drawn as text at
     half the tile height, so seventy characters ran out of a 28px box and across
     the name field and the sidebar behind it.
   - It was interpolated UNESCAPED into the desktop's own innerHTML — not the app's
     sandboxed iframe, the parent page — so an icon of `<img src=x onerror=…>` ran
     there. That is the boundary the whole app sandbox is built on.

   Anything that is not a short, whitespace-free glyph falls back to the monogram,
   which is what `create_app`'s own schema tells the model to want anyway. Remote
   URLs are deliberately NOT fetched: an icon is not worth a request to somebody
   else's server from the desktop, and it would break offline. */
function iconGlyphOK(v){
  if(!v||/\s/.test(v))return false;
  if(/^[a-z][a-z0-9+.-]*:/i.test(v))return false;         // a URL or data: payload
  // Code points, not UTF-16 units — and 8 rather than a tight 1-2, because a single
  // visible emoji is often several: 👨‍👩‍👧‍👦 is seven joined by ZWJs, and flags and
  // skin tones stack the same way. The URL check above is what actually keeps long
  // strings out; this only stops a sentence being drawn as a glyph.
  return [...v].length<=8;
}
function iconTile(icon,label,seed,px,cls){
  px=px||46;const v=String(icon||'').trim();
  if(v.startsWith('glyph:')){const t=glyphTile(v.slice(6),px,cls);if(t)return t}
  const st=`width:${px}px;height:${px}px;overflow:hidden`;
  if(iconGlyphOK(v))return `<span class="aicon${cls?' '+cls:''}" style="${st};background:${tileBg(seed||label||'?')}">`+
    `<span class="em" style="font-size:${Math.round(px*.5)}px">${esc(v)}</span></span>`;
  const ch=(String(label||seed||'?').trim().charAt(0)||'?').toUpperCase();
  return `<span class="aicon${cls?' '+cls:''}" style="${st};background:${tileBg(seed||label||'?')}">`+
    `<span class="em" style="font-size:${Math.round(px*.44)}px;font-weight:800;color:#fff">${esc(ch)}</span></span>`;
}
/* the same tile as an element, for a page built from nodes */
function iconTileEl(icon,label,seed,px){const s=document.createElement('span');s.innerHTML=iconTile(icon,label,seed,px);return s.firstElementChild||s}
function appIcon(id,px,cls){
  px=px||46;
  const st=`width:${px}px;height:${px}px`;
  const ic=ICONS[id];
  if(ic)return `<span class="aicon${cls?' '+cls:''}" style="${st};background:linear-gradient(180deg,${ic[0]},${ic[1]})">`+
    `<svg viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">${ic[2]}</svg></span>`;
  const a=(APPS_READY&&APPS[id])||null;   // APPS is a const in TDZ until defined — gate on APPS_READY first
  // the monogram falls back to the id with its `ua_` prefix stripped, never "u"
  return iconTile((a&&a.icon)||'',(a&&a.title)||String(id).replace(/^ua_/,''),id,px,cls);
}
function emojiIcon(emoji,px,cls){
  return `<span class="aicon${cls?' '+cls:''}" style="width:${px}px;height:${px}px;background:linear-gradient(180deg,#3f4653,#242a34)">`+
    `<span class="em" style="font-size:${Math.round(px*.5)}px">${emoji||'▭'}</span></span>`;
}

