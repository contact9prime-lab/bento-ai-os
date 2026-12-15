/* ================= Characters: one face per agent, everywhere =================
   Every agent on this machine — your agent, you, and each specialist — has a small
   pixel-art character, and this file is how the DESKTOP shows it. It does not draw
   anybody: the server does (agentos/avatars.py), once, from one stored recipe, and
   every surface here asks it for the same PNG. That is the whole point — the
   specialist on the Crew stage, beside its message in Chat, on its line in Logs, on
   its card in Missions and on an approval card is the same person, because there is
   only one painter and one recipe, and a second painter here would be a second
   definition of a face waiting to drift.

   What lives here: the list (`/api/avatars`, loaded once and again on the
   `avatars` / `fabric_defs` events), `avatarImg()` which every surface calls, the
   repaint that swaps every face on screen in place after an edit, and the editor.
   An edit is saved on every click, so the whole desktop — chat, logs, the stage —
   changes while you watch; there is no Save button to forget.

   Faces — GUI/SUI: this. TUI: `bento avatar` prints the same characters as
   half-block pixels from the same grid. The characters are per person (your own
   database) and never per space: switching project does not change who your
   colleagues look like.

   Loaded before 01d (the Crew scene reads AVATARS). `var`, not `let`. */
var AVATARS={list:[],by:{},pal:null,loaded:false,pending:null,uid:'',off:avatarsOffStored(''),twin:''};
/* "Faces beside messages" is a choice per ACCOUNT. One browser can be signed in as
   several people in turn, and a plain localStorage key made one person's "off" every
   account's: reported as "agents are not shown in the chat" by somebody who never
   switched it. On a machine with no accounts the key is the old one, unchanged. */
function avatarsOffKey(uid){return 'avatars.off'+(uid?':'+uid:'')}
function avatarsOffStored(uid){try{return localStorage.getItem(avatarsOffKey(uid))==='1'}catch(e){return false}}

function avatarsLoad(){
  if(AVATARS.pending)return AVATARS.pending;
  AVATARS.pending=fetch('/api/avatars').then(r=>r.json()).then(d=>{
    AVATARS.list=d.avatars||[];AVATARS.pal=d.palette||null;
    // the account is known now, so read its own choice; a change redraws the faces
    const uid=String(d.uid||''),off=avatarsOffStored(uid),changed=off!==AVATARS.off;
    AVATARS.uid=uid;AVATARS.off=off;
    if(changed&&typeof refreshApp==='function')setTimeout(()=>{refreshApp('chat');refreshApp('logs')},0);
    AVATARS.by=Object.fromEntries(AVATARS.list.map(a=>[a.key,a]));
    AVATARS.twin=String(d.twin||'');
    AVATARS.loaded=true;
  }).catch(()=>{}).finally(()=>{AVATARS.pending=null});
  return AVATARS.pending;
}
/* Whose face a principal gets. Only CHARACTERS get one: your agent (the `user`
   principal is your agent acting for you), you, and specialists. A flow, an app or
   the system is not a person, and giving one a face would be claiming it was. */
function avatarKeyOf(principal){
  const p=String(principal||'');
  if(p==='user'||p==='@agent')return '@agent';
  if(p==='@me')return '@me';
  if(p.startsWith('subagent:'))return p.slice(9);
  return '';
}
/* A guest lent by a pass (name@link) is painted from the recipe that came with the
   pass, wherever its name appears: the huddle, the play strip, the World, Settings.
   Filled by whoever learns a guest's look first; never stored. */
var AV_GUEST={};
function avatarGuest(key,rec){if(key&&rec&&typeof rec==='object'&&Object.keys(rec).length)AV_GUEST[key]=rec}
/* The lead's other self (twin.py) has no face of its own: it wears the lead's, wherever its
   name appears, and `av-twin` lets a surface say it is the copy (a ring the colour of its light). */
function avatarIsTwin(key){return !!(AVATARS.twin&&String(key||'').toLowerCase()===AVATARS.twin.toLowerCase())}
function avatarSrc(key,o){
  o=o||{};
  if(AV_GUEST[key])return avatarRecipeSrc(AV_GUEST[key],o);
  if(avatarIsTwin(key))key='@agent';
  const a=AVATARS.by[key],v=a?a.v:0;
  return '/api/avatar.png?key='+encodeURIComponent(key)
    +(o.body?'&body=1':o.sheet?'&sheet=1':o.crop===''?'':'&crop='+(o.crop||'face'))
    +(o.frame?'&frame='+o.frame:'')
    // a scene's costume and the smooth drawing are asked for with the picture, never stored
    +(o.costume?'&costume='+encodeURIComponent(o.costume):'')+(o.draw?'&draw='+o.draw:'')+'&v='+v;
}
/* A face from ANOTHER team — a linked machine's agent, a person who sent a message.
   Their recipe travelled with the link; the server paints it (and holds it to the
   closed set). Still this file, so there is still one door that builds the URL. */
function avatarRecipeSrc(rec,o){
  o=o||{};
  return '/api/avatar.png?recipe='+encodeURIComponent(JSON.stringify(rec||{}))
    +(o.body?'&body=1':o.sheet?'&sheet=1':o.crop===''?'':'&crop='+(o.crop||'face'))
    +(o.costume?'&costume='+encodeURIComponent(o.costume):'')+(o.draw?'&draw='+o.draw:'');
}
function avatarRecipeImg(rec,cls,alt){
  if(AVATARS.off||!rec)return '';
  return `<img class="av ${cls||''}" src="${avatarRecipeSrc(rec)}" alt="${esc(alt||'')}" title="${esc(alt||'')}" loading="lazy" draggable="false">`;
}
/* The one way a face goes on screen. `data-av` is what the repaint looks for; the
   alt text is the character in words, which is also what a screen reader hears. */
function avatarImg(key,cls,o){
  if(!key||AVATARS.off)return '';
  const tw=avatarIsTwin(key),a=AVATARS.by[tw?'@agent':key];
  const label=tw?key:a?a.label:key, about=tw?'the other self of your lead agent':a?a.about:'';
  return `<img class="av ${cls||''}${tw?' av-twin':''}" data-av="${esc(key)}" src="${avatarSrc(key,o)}" alt="${esc(about||label)}" title="${esc(label)}${about?' — '+esc(about):''}" draggable="false">`;
}
/* A chat header: the face, then the label. The live relabel (engine_info) goes
   through here too, or it would wipe the face it did not know was there. */
function chatWho(key,label){return avatarImg(key,'av-who')+label}
/* After an edit, every face already on screen changes in place — chat history,
   log rows, cards — rather than on the next render. */
function avatarsRepaint(){
  document.querySelectorAll('img.av[data-av]').forEach(img=>{
    const k=img.dataset.av,a=AVATARS.by[k];if(!a)return;
    const u=new URL(img.src,location.href);
    if(u.searchParams.get('v')!==String(a.v)){u.searchParams.set('v',a.v);img.src=u.pathname+u.search}
    img.alt=a.about||a.label;img.title=a.label+(a.about?' — '+a.about:'');
  });
  document.querySelectorAll('.av-sprite[data-av]').forEach(el=>{
    const a=AVATARS.by[el.dataset.av];if(a)el.style.backgroundImage=`url("${avatarSrc(el.dataset.av,{sheet:1})}")`;
  });
  if(typeof crewAvatarsChanged==='function')crewAvatarsChanged();
  if(typeof paintLogo==='function')paintLogo();   // the brand mark is the agent's face
}
function avatarsChanged(){return avatarsLoad().then(avatarsRepaint)}
function setAvatarsOff(off){
  AVATARS.off=!!off;try{localStorage.setItem(avatarsOffKey(AVATARS.uid),off?'1':'0')}catch(e){}
  if(typeof paintLogo==='function')paintLogo();
  if(typeof refreshApp==='function'){refreshApp('chat');refreshApp('logs');refreshApp('settings')}
}
/* A full, animated figure: the four-frame sheet as a background, stepped by CSS —
   stand, blink, wave one arm, then the other. No timer, so nothing to stop when it
   is removed, and reduced motion holds it on the first frame (21-avatars.css). */
function avatarSprite(key,px){
  const u=Math.max(2,Math.round((px||104)/26));
  return `<div class="av-sprite" data-av="${esc(key)}" style="--u:${u}px;background-image:url('${avatarSrc(key,{sheet:1})}')" role="img" aria-label="${esc((AVATARS.by[key]||{}).about||key)}"></div>`;
}

/* ---- the editor ----
   One dialog, the dialog kit every other prompt uses. Each choice is saved the
   moment it is clicked and the whole desktop repaints, so the thing you are
   editing changes in Chat, in Logs and on the stage behind the dialog while you
   pick. The options are the server's own closed set (`palette`), so nothing can be
   offered here that the server would then refuse. */
/* The same editor, opened on its "describe it" box — the Agents page's ✦ button. */
async function avatarDesignAsk(key){
  await avatarEdit(key);
  const d=document.querySelector('.dlg-scrim .ave-desc');if(d)d.focus();
}
/* The editor's rows: swatches and chips over the palette, the recipe's choice lit. The
   Agents page's dialog and a device's (avatarEditStaged) draw the same rows. */
function aveRowsHTML(P,r){
  const sw=(field,items,cur,rgbOf)=>items.map(it=>{
    const val=field==='hue'?it.hue:it.i;const on=val===cur;
    return `<button class="ave-sw${on?' on':''}" data-f="${field}" data-v="${val}" title="${esc(it.name)}" aria-label="${esc(it.name)}" aria-pressed="${on}" style="--c:rgb(${rgbOf(it).join(',')})"></button>`}).join('');
  return `
      <div class="ave-row"><span>Skin</span><div>${sw('skin',P.skin,r.skin,x=>x.rgb)}</div></div>
      <div class="ave-row"><span>Hair</span><div>${sw('hair',P.hair,r.hair,x=>x.rgb)}</div></div>
      <div class="ave-row"><span>Style</span><div class="ave-chips">${P.style.map(s=>`<button class="ave-chip${s===r.style?' on':''}" data-f="style" data-v="${s}" aria-pressed="${s===r.style}">${s}</button>`).join('')}</div></div>
      <div class="ave-row"><span>Colour</span><div>${sw('hue',P.shirt,r.hue,x=>x.rgb)}</div></div>
      <div class="ave-row"><span>Wears</span><div class="ave-chips">${(P.outfit||[]).map(o=>`<button class="ave-chip${o===r.outfit?' on':''}" data-f="outfit" data-v="${o}" aria-pressed="${o===r.outfit}">${o}${o==='blazer'?' · the lead':''}</button>`).join('')}</div></div>
      <div class="ave-row"><span>Trousers</span><div>${sw('pants',P.pants,r.pants,x=>x.rgb)}</div></div>
      <div class="ave-row"><span>Extras</span><div class="ave-chips">
        <button class="ave-chip${r.glasses?' on':''}" data-f="glasses" data-v="${!r.glasses}" aria-pressed="${!!r.glasses}">glasses</button>
        <button class="ave-chip${r.blush?' on':''}" data-f="blush" data-v="${!r.blush}" aria-pressed="${!!r.blush}">blush</button></div></div>`;
}
/* The animated figure from a recipe this machine does not store (another machine's agent). */
function avatarRecipeSprite(rec,px){
  const u=Math.max(2,Math.round((px||104)/26));
  return `<div class="av-sprite" style="--u:${u}px;background-image:url('${avatarRecipeSrc(rec,{sheet:1})}')" role="img" aria-label="its look"></div>`;
}
/* The same editor for a character that lives on ANOTHER machine (a Pi's agent, from the
   Devices app). Each change there is a login, so choices are staged here and painted from
   the recipe, and one Save sends them, as names. `o.save(patch)` and `o.design(words)` return
   the recipe read back there; either may throw with the reason. */
async function avatarEditStaged(o){
  await avatarsLoad();
  const P=AVATARS.pal;if(!P){if(typeof toast==='function')toast('The character palette did not load');return}
  const base={...(o.recipe||{})};let r={...base};
  const scr=document.createElement('div');scr.className='dlg-scrim';
  scr.innerHTML=`<div class="dlg ave" role="dialog" aria-modal="true" aria-label="Character of ${esc(o.title)}">
      <div class="dlg-t">${esc(o.title)}</div>
      <div class="dlg-m">${esc(o.msg||'')}</div>
      <form class="ave-design"><input class="ave-desc" maxlength="200" autocomplete="off"
          placeholder="Describe them — e.g. a cheerful chef with curly grey hair" aria-label="Describe the character"><button class="pact" type="submit">Design</button></form>
      <div class="ave-said mut" aria-live="polite"></div>
      <div class="ave-body"><div class="ave-stage"></div><div class="ave-rows"></div></div>
      <div class="dlg-b"><button class="ave-reset" type="button">Put back</button><button class="ave-cancel" type="button">Cancel</button><button class="dlg-ok" type="button">${esc(o.saveText||'Save')}</button></div></div>`;
  document.body.appendChild(scr);
  const said=scr.querySelector('.ave-said'),ok=scr.querySelector('.dlg-ok');
  const changed=()=>{const p={};
    for(const f of ['skin','hair','pants']){if(r[f]!==base[f]){const it=(P[f]||[])[r[f]];if(it)p[f]=it.name}}
    for(const f of ['style','outfit'])if(r[f]!==base[f]&&r[f]!=null)p[f]=r[f];
    if(r.hue!==base.hue){const it=(P.shirt||[]).find(x=>x.hue===r.hue);if(it)p.shirt=it.name}
    for(const f of ['glasses','blush'])if(!!r[f]!==!!base[f])p[f]=!!r[f];
    return p};
  const draw=()=>{
    scr.querySelector('.ave-stage').innerHTML=avatarRecipeSprite(r,208);
    scr.querySelector('.ave-rows').innerHTML=aveRowsHTML(P,r);
    const n=Object.keys(changed()).length;ok.disabled=!n;scr.querySelector('.ave-reset').disabled=!n;
    scr.querySelectorAll('.ave-rows [data-f]').forEach(b=>b.onclick=()=>{
      const f=b.dataset.f;let v=b.dataset.v;
      r[f]=(f==='style'||f==='outfit')?v:(f==='glasses'||f==='blush')?(v==='true'):Number(v);
      said.textContent='';draw()})};
  draw();
  const close=()=>scr.remove();
  const busy=(on,words)=>{scr.querySelectorAll('button,input').forEach(e=>e.disabled=on);said.textContent=words||'';if(!on)draw()};
  scr.querySelector('.ave-cancel').onclick=close;
  scr.onclick=e=>{if(e.target===scr)close()};
  scr.addEventListener('keydown',e=>{if(e.key==='Escape')close()});
  scr.querySelector('.ave-reset').onclick=()=>{r={...base};said.textContent='';draw()};
  ok.onclick=async()=>{
    busy(true,o.saving||'Saving…');
    try{await o.save(changed());close()}catch(e){busy(false);said.textContent='✗ '+(e.message||e)}};
  scr.querySelector('.ave-design').onsubmit=async e=>{
    e.preventDefault();
    const words=scr.querySelector('.ave-desc').value.trim();if(!words){scr.querySelector('.ave-desc').focus();return}
    busy(true,o.designing||'Designing…');
    try{const rec=await o.design(words);Object.assign(base,rec||{});r={...base};busy(false);said.textContent=o.designed||'Done. It has the new look.'}
    catch(e){busy(false);said.textContent='✗ '+(e.message||e)}};
  ok.focus();
}
async function avatarEdit(key){
  await avatarsLoad();
  const a=AVATARS.by[key];if(!a||!AVATARS.pal){if(typeof toast==='function')toast('No character called '+key);return}
  const P=AVATARS.pal;
  const scr=document.createElement('div');scr.className='dlg-scrim';
  const draw=()=>{
    const r=AVATARS.by[key].recipe;
    scr.querySelector('.ave-stage').innerHTML=avatarSprite(key,208);
    scr.querySelector('.ave-about').textContent=AVATARS.by[key].about;
    scr.querySelector('.ave-rows').innerHTML=aveRowsHTML(P,r);
    scr.querySelectorAll('[data-f]').forEach(b=>b.onclick=async()=>{
      const f=b.dataset.f;let v=b.dataset.v;
      v=(f==='style'||f==='outfit')?v:(f==='glasses'||f==='blush')?(v==='true'):Number(v);
      const res=await fetch('/api/avatars/'+encodeURIComponent(key),{method:'PUT',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({[f]:v})}).then(r=>r.json()).catch(()=>({error:'the server did not answer'}));
      if(res.error){if(typeof toast==='function')toast(res.error);return}
      await avatarsChanged();draw();
    });
  };
  scr.innerHTML=`<div class="dlg ave" role="dialog" aria-modal="true" aria-label="Character of ${esc(a.label)}">
      <div class="dlg-t">${esc(a.key==='@me'?'Your character':a.label)}</div>
      <div class="dlg-m">${a.key==='@me'?'You, as the crew sees you — beside your messages.'
        :a.key==='@agent'?'Your agent — in the middle of the stage, and beside every reply.'
        :'This specialist, everywhere it appears: the stage, chat, logs and Missions.'}</div>
      <form class="ave-design"><input class="ave-desc" maxlength="300" autocomplete="off"
          placeholder="Describe them — e.g. a calm lead with a grey bun and glasses, in a violet blazer"
          aria-label="Describe the character"><button class="pact" type="submit">Design</button></form>
      <div class="ave-said mut" aria-live="polite"></div>
      <div class="ave-body"><div class="ave-stage"></div><div class="ave-rows"></div></div>
      <div class="ave-about mut"></div>
      <div class="dlg-b"><button class="ave-reroll" title="A new look, keeping the shirt colour">Surprise me</button><button class="dlg-ok">Done</button></div></div>`;
  document.body.appendChild(scr);
  draw();
  const close=()=>scr.remove();
  scr.querySelector('.dlg-ok').onclick=close;
  scr.onclick=e=>{if(e.target===scr)close()};
  scr.addEventListener('keydown',e=>{if(e.key==='Escape')close()});
  /* Design with AI: the machine's model picks from the same closed set the swatches
     offer, so what comes back is always something this editor could have clicked. It
     applies at once like every other choice here, and Undo puts the look back. */
  scr.querySelector('.ave-design').onsubmit=async e=>{
    e.preventDefault();
    const inp=scr.querySelector('.ave-desc'),said=scr.querySelector('.ave-said'),btn=scr.querySelector('.ave-design button');
    const description=inp.value.trim();if(!description){inp.focus();return}
    btn.disabled=true;said.textContent='Designing…';
    const r=await fetch('/api/avatars/'+encodeURIComponent(key)+'/design',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({description})}).then(r=>r.json()).catch(()=>({error:'the server did not answer'}));
    btn.disabled=false;
    if(r.error){said.textContent=r.error;return}
    await avatarsChanged();draw();
    const by=r.how==='model'?'Designed by '+(r.model||'your model')+(r.note?' — '+r.note:'.'):r.said;
    said.innerHTML=esc(by)+(r.dropped&&r.dropped.length?' <span>Left out (not an option): '+esc(r.dropped.join(', '))+'.</span>':'')
      +' <button class="endbtn ave-undo" type="button">Undo</button>';
    said.querySelector('.ave-undo').onclick=async()=>{
      const p=r.previous||{};
      await fetch('/api/avatars/'+encodeURIComponent(key),{method:'PUT',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({skin:p.skin,hair:p.hair,style:p.style,pants:p.pants,glasses:!!p.glasses,blush:!!p.blush,hue:p.hue,outfit:p.outfit})});
      await avatarsChanged();draw();said.textContent='Put back as it was.';
    };
  };
  scr.querySelector('.ave-reroll').onclick=async()=>{
    await fetch('/api/avatars/'+encodeURIComponent(key)+'/reroll',{method:'POST'});
    await avatarsChanged();draw();
  };
  scr.querySelector('.dlg-ok').focus();
}
avatarsLoad();
