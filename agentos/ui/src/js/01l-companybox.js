/* ================= changing company =================
   Asked for as "the change of the company should change the look and feel with animation in the desktop … if the
   chat changes that then say loading company". Every door (a menu, Settings, a desktop of its own, the chat, a
   phone, the terminal) ends in one event, `company_open` (company.take_opened), and this plays it.

   The desktop you're on shrinks into the big compartment of a bento box in the NEXT company's colours, beside the
   people who run it. In that compartment it turns into the next company's desktop, first as this browser last saw
   it (cbKept), then as it is drawn now underneath (cbShot, once cbSceneReady), and the compartment grows until it
   IS the desktop. The picture stays where the real one is, only its frame moves, so the two line up. It never holds anybody up: a click or Esc opens it at once,
   and CB_MAX opens it whatever the scene is doing. What you type meanwhile still reaches the chat.

   GUI and SUI: the same page. A phone: the same box, two compartments wide. TUI: a terminal has no desktop to
   change; `bento company open` says which company is open. `var`: earlier files ask companyBoxBusy(). */
var CBOX={on:null,t:0,seq:0};
var CB_IN=520,CB_HOLD=1100,CB_MAX=3200,CB_OUT=860;
function companyBoxBusy(){return !!(typeof CBOX!=='undefined'&&CBOX&&CBOX.on)}
function cbStill(){try{return matchMedia('(prefers-reduced-motion: reduce)').matches}catch(e){return false}}
function cbEl(t,c,s){const n=document.createElement(t);if(c)n.className=c;if(s!=null)n.textContent=s;return n}
/* Who changed it decides the words: you know what you pressed; the chat has to say it. */
function cbWords(name,by){return by==='you'?'Opening '+name:by==='telegram'?`Loading ${name}, from Telegram…`:by==='whatsapp'?`Loading ${name}, from WhatsApp…`:`Loading ${name}…`}
/* The scene has drawn itself: the drawn ones say when, the rest are ready with the page. */
function cbSceneReady(since){
  const s=IMMERSIVE.on?immersiveSceneNow():'';
  try{
    if(s==='hq'||s==='island')return !!(OF3.failed||(OF3.at||0)>since);
    if(s==='mind')return !!(MIND.snap&&MIND.last);
    if(s==='world')return !!WORLD.r;
  }catch(e){}
  return true;
}
/* The desktop's own picture: what the scene has drawn, over the wallpaper it stands on. A drawn scene is asked for
   one more frame, because a browser throws a finished 3D frame away. No windows and no words are in it. */
function cbShot(){
  const s=IMMERSIVE.on?immersiveSceneNow():'',W=innerWidth,H=innerHeight,k=Math.min(1,1280/W);
  const wall=document.getElementById('wall'),css=wall?getComputedStyle(wall).backgroundImage:'';
  const out={wall:css&&css!=='none'?css:'',cv:null};
  try{
    if((s==='hq'||s==='island')&&OF3.r&&OF3.scene)OF3.r.render(OF3.scene,OF3.cam);
    if(s==='world'&&WORLD.r)WORLD.r.render(WORLD.scene,WORLD.cam);
    const cv=document.createElement('canvas');cv.width=Math.round(W*k);cv.height=Math.round(H*k);const g=cv.getContext('2d');let any=false;
    document.querySelectorAll('#wall canvas,#wall img').forEach(n=>{
      const b=n.getBoundingClientRect();if(b.width*b.height<W*H*.3||!(n.width||n.naturalWidth)||getComputedStyle(n).visibility==='hidden')return;
      g.globalAlpha=+getComputedStyle(n).opacity||1;g.drawImage(n,b.left*k,b.top*k,b.width*k,b.height*k);any=true});
    if(any)out.cv=cv;
  }catch(e){}
  return out;
}
/* How each company's desktop looked when it was last left, kept in this browser for this account. Pictures of a
   scene only. A few, and small: the browser's room is shared with everything else. */
var CB_KEEP=5,CB_PIC=260000;
function cbPicKey(){return 'company.pics:'+THEME_UID}
function cbKept(id){try{const p=(JSON.parse(localStorage.getItem(cbPicKey())||'{}')||{})[id];return p&&/^data:image\/(webp|png|jpeg);base64,/.test(p.img||'')?p:null}catch(e){return null}}
function cbKeep(id,shot){
  if(!id||!shot||!shot.cv)return;
  const c=document.createElement('canvas'),k=Math.min(1,960/shot.cv.width);c.width=shot.cv.width*k;c.height=shot.cv.height*k;c.getContext('2d').drawImage(shot.cv,0,0,c.width,c.height);
  const img=c.toDataURL('image/webp',.8);if(img.length>CB_PIC)return;
  try{const all=JSON.parse(localStorage.getItem(cbPicKey())||'{}')||{};all[id]={img,at:Date.now()};
    Object.keys(all).sort((a,b)=>all[b].at-all[a].at).slice(CB_KEEP).forEach(k=>{delete all[k]});
    localStorage.setItem(cbPicKey(),JSON.stringify(all))}catch(e){}
}
/* One picture in the frame, faded over the one before it. */
function cbShow(box,shot,kept){
  const pic=box._pic,l=cbEl('div','cb-l');
  if(shot&&shot.wall)l.style.backgroundImage=shot.wall;
  if(shot&&shot.cv)l.append(shot.cv);else if(kept){const im=new Image();im.alt='';im.src=kept.img;l.append(im)}
  pic.append(l);requestAnimationFrame(()=>requestAnimationFrame(()=>l.classList.add('on')));
  return l;
}
/* The frame is the big compartment's own place, so the words over the picture stay inside it on any screen. */
function cbFrame(box){const a=box._a,W=box.clientWidth,H=box.clientHeight;
  return `inset(${a.offsetTop}px ${W-a.offsetLeft-a.offsetWidth}px ${H-a.offsetTop-a.offsetHeight}px ${a.offsetLeft}px round 26px)`}
function companyArrives(ev){
  const co=ev&&ev.company;if(!co||!co.id)return;
  const put=()=>companyLookSet(co,ev.many!==false),left=COLOOK&&COLOOK.id||'';
  // a page nobody is looking at only needs to be right when they come back
  if(document.hidden||!document.body){put();return}
  if(CBOX.on)cbGone();
  const seq=++CBOX.seq,box=cbDraw(co,ev),phone=typeof phoneOn==='function'&&phoneOn(),was=phone?{}:cbShot();
  document.body.append(box);CBOX.on=box;
  if(phone)box.classList.add('plain');else{cbShow(box,was);setTimeout(()=>cbKeep(left,was),1400)}
  const lift=()=>{if(CBOX.seq===seq)cbLift(co,ev)};
  const key=e=>{if(e.key==='Escape'){e.stopPropagation();lift()}};
  box._key=key;document.addEventListener('keydown',key,true);box.onclick=()=>{put();lift()};
  requestAnimationFrame(()=>requestAnimationFrame(()=>{box.classList.add('in');box._pic.style.clipPath=cbFrame(box)}));
  const still=cbStill();
  setTimeout(()=>{if(CBOX.seq!==seq)return;
    const t0=performance.now(),kept=phone?null:cbKept(co.id);let fresh=0;put();
    if(!phone)cbShow(box,{wall:box._wall},kept);
    const wait=()=>{if(CBOX.seq!==seq||CBOX.on!==box)return;
      const now=performance.now()-t0;
      if(now>CB_MAX)return lift();
      // drawn: the frame shows the desktop that is waiting under it, then opens on it
      if(!fresh&&!phone&&cbSceneReady(t0)&&now>(kept?500:260)){fresh=now;cbShow(box,cbShot())}
      if(now>(still?900:CB_HOLD)&&(phone||(fresh&&now-fresh>(still?200:420))))return lift();
      setTimeout(wait,60)};
    wait();
  },still?60:CB_IN);
}
function cbDraw(co,ev){
  const all=typeof allThemes==='function'?allThemes():{},t=all[co.theme]||all[cbOwnTheme()]||{},v=t.v||t.vars||{};
  const box=cbEl('div','cbox'+(cbStill()?' still':''));
  box.dataset.mode=t.mode==='light'?'light':'dark';
  ['bg','bg2','bg3','txt','dim','acc','line'].forEach(k=>{if(v[k])box.style.setProperty('--cb-'+k,v[k])});
  if(v['acc-grad'])box.style.setProperty('--cb-grad',v['acc-grad']);
  box.setAttribute('role','status');box.setAttribute('aria-live','polite');
  const cell=(c,...kids)=>{const n=cbEl('div','cb-c '+c);n.append(...kids.filter(Boolean));return n};
  const name=cbEl('b','cb-name',co.name),say=cbEl('b','cb-say',cbWords(co.name,ev.by||'you'));
  const faces=cbEl('div','cb-faces');
  const heads=(ev.heads||[]).slice(0,5),off=typeof AVATARS!=='undefined'&&AVATARS.off;
  if(!off)(heads.length?heads:['@agent']).forEach((h,i)=>{const im=new Image();im.alt='';im.src=avatarSrc(h,{crop:''});im.style.setProperty('--i',i);faces.append(im)});
  faces.style.setProperty('--n',Math.max(1,faces.children.length));
  const n=co.people||0,d=co.departments||0;
  const scene=(co.scene||(co.scenes||{})[deskNow()]||''),sc=IMMERSIVE.on?(scene||immersiveSceneOf(deskNow())):'';
  const bar=cbEl('i','cb-bar');
  // what stands in the frame until its desktop is drawn: its theme's wallpaper, else its colours
  box._wall=t.wall_img&&BUILTIN_WALLS.includes(t.wall_img)?`url("${builtinWallURL(t.wall_img)}")`:`linear-gradient(150deg,${v.bg3||'#1d2130'},${v.acc||'#6d5efc'})`;
  box._pic=cbEl('div','cb-pic');box._pic.setAttribute('aria-hidden','true');
  box._a=cell('cb-a',name,co.about?cbEl('span','cb-about',co.about):null);
  box.append(cbEl('div','cb-bg'),box._pic,box._a,
    cell('cb-b',faces),
    cell('cb-d',cbEl('span','cb-k',d?`${d} department${d===1?'':'s'}`:'No departments yet'),cbEl('span','cb-m',n?`${n} ${n===1?'person':'people'}`:'Just you and your agent'),sc?cbEl('span','cb-m',`Opens on ${IMMERSIVE_NAMES[sc]||sc}`):null),
    cell('cb-e',say,bar));
  return box;
}
function cbOwnTheme(){try{return localStorage.getItem(themeKey())||localStorage.getItem('theme')||DEFAULT_THEME}catch(e){return 'porcelain'}}
function cbGone(){const b=CBOX.on;CBOX.on=null;if(!b)return;if(b._key)document.removeEventListener('keydown',b._key,true);b.remove()}
function cbLift(co,ev){
  const b=CBOX.on;if(!b||b.classList.contains('out'))return;
  if(b._key){document.removeEventListener('keydown',b._key,true);b._key=null}
  b._pic.style.clipPath='inset(0 0 0 0 round 0px)';b.classList.add('out');
  setTimeout(()=>{b.remove();if(CBOX.on===b)CBOX.on=null;
    if(ev.first&&typeof toast==='function')toast(`${co.name} has a look of its own now. What you change here stays with it.`,
      {label:'Keep the one I had',ms:14000,go:()=>cbKeepMine(co)});
  },cbStill()?160:CB_OUT);
}
/* The look it was given isn't wanted: back to this desktop's own. */
async function cbKeepMine(co){
  const j=await companyDesktopPut({scene:'',theme:''},co.id);
  if(j&&j.company)companyLookSet({...co,...j.company,id:co.id,name:co.name});
}
/* A space of yours that isn't a company has no look: one line says it is opening. */
function spaceArrives(name){
  if(companyBoxBusy()||document.hidden)return;
  const old=document.querySelector('.cb-line');if(old)old.remove();
  const p=cbEl('div','cb-line','Loading '+name+'…');p.setAttribute('role','status');document.body.append(p);
  setTimeout(()=>p.classList.add('out'),1100);setTimeout(()=>p.remove(),1500);
}
