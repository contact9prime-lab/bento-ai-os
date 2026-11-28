/* ================= Shortcuts: every key, for this computer or another =================
   Asked for as "the shortcuts should be an app" and "many shortcuts from a mac,
   windows and linux perspective". It reads SC_DEFAULTS/SHORTCUTS (29-keyboard-palette.js),
   the same table the key handler runs, so the two cannot disagree: a key you change
   in Settings → Shortcuts shows here at once, and a row here is a key that works.

   It shows the keys for the computer you are on (scPlatform) and switches to show
   another, because people move between machines and ask "what is it on Windows?".
   A note on a row (behind its ⓘ) says what a browser or the computer takes first.

   Faces: GUI and SUI (this page; in the session the `session` rows are bound in the
   compositor as well). On a phone there is usually no keyboard, and the app says so
   rather than pretending; it still reads fine at 390px. TUI: a terminal has its own
   keys, which `bento help keys` lists. `var`, not `let`: the bundle is one script. */
var SCAPP={plat:'',q:''};
function renderShortcuts(body,w){
  if(!SCAPP.plat)SCAPP.plat=scPlatform();
  const own=scPlatform();
  body.innerHTML=`<div class="scapp">
    <div class="apptop sca-top">
      <span class="psearch">${SVG_SEARCH}<input class="sca-q" type="search" placeholder="Find a shortcut…" aria-label="Find a shortcut" autocomplete="off" data-1p-ignore data-lpignore="true" data-form-type="other"></span>
      <span class="seg sca-plat" role="group" aria-label="Show the keys for">${['mac','win','linux'].map(p=>
        `<button type="button" data-p="${p}" aria-pressed="false">${SC_PLATFORM_NAMES[p]}</button>`).join('')}</span>
      <button type="button" class="endbtn sca-edit">Change keys</button>
    </div>
    <p class="sca-note"></p>
    <div class="sca-list"></div>
  </div>`;
  const q=body.querySelector('.sca-q');q.value=SCAPP.q;
  q.addEventListener('input',()=>{SCAPP.q=q.value;scappPaint(body)});
  body.querySelectorAll('.sca-plat button').forEach(b=>b.onclick=()=>{SCAPP.plat=b.dataset.p;scappPaint(body)});
  body.querySelector('.sca-edit').onclick=()=>{if(typeof placeSettings==='function')placeSettings('keys')();else openApp('settings')};
  if(typeof pTipBind==='function')pTipBind();
  scappPaint(body);
  // the caret goes to the search on a keyboard, never on a phone (it would pop the keyboard up)
  if(!(typeof isHandheld==='function'&&isHandheld()))setTimeout(()=>{try{q.focus({preventScroll:true})}catch(e){}},60);
}
/* the rows for one search, grouped in the table's order */
function scappRows(plat,query){
  const words=String(query||'').toLowerCase().split(/\s+/).filter(Boolean);
  const out=[];
  SC_GROUPS.forEach(g=>{
    const rows=Object.keys(SHORTCUTS).filter(n=>(SHORTCUTS[n].group||'')===g).map(n=>({name:n,row:SHORTCUTS[n]}))
      .filter(({name,row})=>{
        if(!words.length)return true;
        const caps=scCaps(row,plat).join(' ');
        const hay=(row.label+' '+g+' '+name+' '+caps+' '+(row.keys||'')+' '+scNote(row,plat)).toLowerCase();
        return words.every(w=>hay.includes(w));
      });
    if(rows.length)out.push({group:g,rows});
  });
  return out;
}
function scappPaint(body){
  const plat=SCAPP.plat,own=scPlatform();
  body.querySelectorAll('.sca-plat button').forEach(b=>{
    const on=b.dataset.p===plat;b.classList.toggle('on',on);b.setAttribute('aria-pressed',on?'true':'false');
    b.title=b.dataset.p===own?'This computer':'';
  });
  const note=body.querySelector('.sca-note');
  const touchOnly=typeof isHandheld==='function'&&isHandheld();
  note.textContent=touchOnly?'Keyboard shortcuts need a keyboard. On a phone the same things are in the menus and the prompt bar.'
    :plat!==own?`These are the keys on ${SC_PLATFORM_NAMES[plat]}. This computer is ${own==='mac'?'a Mac':SC_PLATFORM_NAMES[own]}.`
    :'';
  note.hidden=!note.textContent;
  const list=body.querySelector('.sca-list');
  const groups=scappRows(plat,SCAPP.q);
  if(!groups.length){list.innerHTML=`<div class="sca-empty">No shortcut matches “${esc(SCAPP.q)}”.</div>`;return}
  list.innerHTML=groups.map(({group,rows})=>`<section class="sca-group">
    <h3>${esc(group)}</h3>${group==='Your computer'?`<p class="sca-gnote">Your computer’s own keys. Bento never sees them, so they are here to save you looking.</p>`:''}
    ${rows.map(({name,row})=>{
      const caps=scCaps(row,plat),n=scNote(row,plat);
      const word=caps.length===1&&/ /.test(caps[0]);
      return `<div class="sca-row" data-n="${esc(name)}">
        <span class="sca-l">${esc(row.label)}${n?typeof pInfo==='function'?pInfo(n):'':''}</span>
        <span class="sca-k">${word?`<span class="sca-w">${esc(caps[0])}</span>`:caps.map(c=>`<kbd>${esc(c)}</kbd>`).join(plat==='mac'?'':'<i>+</i>')}</span>
      </div>`}).join('')}
  </section>`).join('');
}
