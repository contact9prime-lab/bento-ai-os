/* ================= The live Stage =================
   livescene.py says what is known, assets/stage/layout.js where it stands, and one of three drawers shows it:
   flat.js (Light), space.js (Full and Cinematic). This file is everything round the picture: which look this
   device gets, the camera under your hand, the words on the parts, the trail back, the panel, and keeping it
   up to date. Design: docs/design/missions-that-work-by-themselves.md, Part B. docs/stage.md.

   Six rules:
   - Every look gets the same scene, the same labels and the same list. Only the drawing changes.
   - A label never covers another. What finds no room is in the list, which holds everything anyway.
   - Measured is a solid mark, estimated dashed, guessed dotted, and each says its word. Nobody knows: it says so.
   - What needs you arrives first, is lit, and can be answered here.
   - The look is this device's: timed on it, kept for it, changed by the person, and stepped down with a word when
     frames slow. Cinematic is offered once.
   - Text nodes only: a mission's name and its beliefs are somebody's words.

   GUI, phone and SUI: this. TUI: `bento stage live`. State is `var`: the Stage paints before this file runs. */
var LVS=window.LVS||{id:'',scene:null,list:null,eng:null,lay:null,L:null,level:'',rig:null,to:null,focus:null,open:'',t:0,said:'',mods:{},err:'',busy:0};
var LVS_SURE={measured:'Measured',told:'From you',estimated:'Estimated',guessed:'Guess',unknown:'Not known'};
var LVS_LEVEL={light:['Light','Clean flat drawing. No graphics card needed.'],full:['Full','Glass, glow and movement. For an ordinary laptop or phone.'],cinematic:['Cinematic','Real reflections, depth and finer light. It uses more power.']};
var LVS_STEP={inside:'As expected',above:'Better than expected',below:'Less than expected',held:'Waits for your yes',doing:'Being done now',judging:'Done, not judged yet',failed:'Didn\u2019t work',cut:'Cut off',skipped:'Stopped',unclear:'Can\u2019t be told',planned:'Planned',waiting:'Waiting'};

/* ---- opening it ---- */
function stageLive(kind,id){
  LVS.id=id||'';LVS.scene=null;LVS.focus=null;LVS.open='';if(typeof STAGE!=='undefined')STAGE.tab='live';
  winRoom(openApp('stage'),1280);refreshApp('stage');
}
function lvsMounted(body){return !!(LVS.host&&body&&body.contains(LVS.host))}
function lvsStop(){
  cancelAnimationFrame(LVS.raf);LVS.raf=0;if(LVS.eng){try{LVS.eng.stop()}catch(e){}}if(LVS.ro)LVS.ro.disconnect();
  Object.assign(LVS,{eng:null,host:null,ro:null,rig:null,to:null,labels:null,level:''});
}
/* news about a mission, from anywhere (09c-live.js): only what changed is drawn again */
function lvsNews(){if(LVS.host&&LVS.host.isConnected){clearTimeout(LVS.newsT);LVS.newsT=setTimeout(()=>lvsLoad(false),300)}}

async function lvsRender(main){
  lvsStop();main.textContent='';main.classList.add('lvs-main');
  const root=sEl('div','lvs');main.append(root);LVS.host=root;
  const wait=sEl('div','lvs-wait','Reading its records\u2026');root.append(wait);
  try{
    LVS.list=(await apiJSON('/api/stage/live')).missions;
    if(LVS.host!==root)return;
    if(!LVS.list.length){wait.remove();return lvsNone(root)}
    if(!LVS.list.some(m=>m.id===LVS.id))LVS.id=(LVS.list.find(m=>m.waiting)||LVS.list.find(m=>m.state==='active')||LVS.list[0]).id;
    LVS.scene=await apiJSON('/api/stage/live?mission='+encodeURIComponent(LVS.id));
    await lvsMods();if(LVS.host!==root)return;
  }catch(e){wait.textContent='This can\u2019t be shown right now. '+(e.message||e);wait.classList.add('bad');return}
  lvsShell(root);root.append(wait);wait.textContent='Finding the best look for this screen\u2026';
  // one breath, so the words are on screen before a card spends a second on its first frames
  await new Promise(r=>setTimeout(r,30));
  const lv=await lvsPick(root);if(LVS.host!==root)return;
  await lvsUse(lv,true);wait.remove();lvsFrame();lvsOffer();
}
function lvsNone(root){
  const e=sEl('div','lvs-none');e.append(sEl('div','lvs-h','Nothing is working by itself yet'),sEl('p','','Give Bento a goal and it works on it day after day. This is where you watch it, take it apart and answer it.'));
  const b=sEl('button','lvs-b main','Set a goal');b.onclick=()=>pursuitNew('');e.append(b);root.append(e);
}
async function lvsMods(){
  if(LVS.L)return;const v='?v='+encodeURIComponent(typeof PAGE_BUILD==='string'&&PAGE_BUILD||'1');
  const [L,flat]=await Promise.all([import('/assets/stage/layout.js'+v),import('/assets/stage/flat.js'+v)]);Object.assign(LVS,{L,mods:{flat},v});
}
async function lvsThree(){
  if(!LVS.mods.T){const [T,space]=await Promise.all([(typeof OF3!=='undefined'&&OF3.T)||(typeof WORLD!=='undefined'&&WORLD.T)||import('/assets/three.module.min.js'),import('/assets/stage/space.js'+LVS.v)]);Object.assign(LVS.mods,{T,space})}
  return LVS.mods;
}

/* ---- which look this device gets ---- */
function lvsDevice(){
  let d={};try{d=JSON.parse(localStorage.getItem('stage.device')||'{}')}catch(e){}
  if(!d.id){d={id:Math.random().toString(36).slice(2,12)+'x',level:'auto',t:{}};}
  d.name=(typeof DEVICE!=='undefined'&&DEVICE&&DEVICE.label)||(navigator.userAgentData&&navigator.userAgentData.platform)||navigator.platform||'This device';return d;
}
function lvsKeep(patch){
  const d={...lvsDevice(),...patch};try{localStorage.setItem('stage.device',JSON.stringify(d))}catch(e){}
  fetch('/api/stage/settings',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({device:d})}).catch(()=>{});return d;
}
function lvsSmall(){return typeof liteScreen==='function'&&liteScreen()}
/* The person's choice first. Then what this device timed at, on a picture this size. */
async function lvsPick(root){
  const d=lvsDevice();LVS.px=1.5;
  if(['light','full','cinematic'].includes(d.level)&&(d.level==='light'||stageFilmGL()))return d.level;
  if(lvsSmall()||!stageFilmGL())return 'light';
  const t=d.t&&d.t.at&&d.t.size===lvsSize(root)?d.t:await lvsTime(root);const c=LVS.L.choose(t);LVS.px=c.px;return c.level;
}
function lvsSize(root){return Math.round(root.clientWidth/200)*200+'x'+Math.round(root.clientHeight/200)*200}
async function lvsTime(root){
  const t={at:Math.round(Date.now()/1000),size:lvsSize(root)};let M;
  try{M=await lvsThree()}catch(e){t.none=true}
  if(M)for(const level of ['full','cinematic']){
    let e=null;try{
      e=M.space.make(M.T,LVS.L,document.createElement('canvas'),{level,still:true,px:level==='full'?1.5:2});t.card=e.name;t.soft=e.soft;if(e.soft)break;
      const w=Math.max(320,root.clientWidth),h=Math.max(300,root.clientHeight),lay=LVS.L.place(LVS.scene,w/h<.8);e.resize(w,h,window.devicePixelRatio||1);e.set(LVS.scene,lay,true);
      t[level==='full'?'full':'cine']=Math.round(e.bench(LVS.L.home(lay,w,h),10)*10)/10;
    }catch(x){if(level==='full')t.none=true;break}finally{if(e)e.stop()}
    if(level==='full'&&t.full>8)break;
  }
  lvsKeep({t});return t;
}
async function lvsUse(level,first){
  const root=LVS.host,pic=root.querySelector('.lvs-pic');if(LVS.eng)LVS.eng.stop();LVS.eng=null;pic.textContent='';
  const still=stageReduced();
  if(level!=='light')try{
    const M=await lvsThree(),cv=document.createElement('canvas');pic.append(cv);
    LVS.eng=M.space.make(M.T,LVS.L,cv,{level,still,px:level==='cinematic'?2:LVS.px||1.5,onLost:()=>lvsDown('light','The graphics card stopped answering, so this is the Light look.')});
  }catch(e){pic.textContent='';level='light';LVS.why='This browser couldn\u2019t start 3D, so this is the Light look.'}
  if(level==='light'){const s=document.createElementNS(SVGNS,'svg');s.setAttribute('aria-hidden','true');pic.append(s);LVS.eng=LVS.mods.flat.make(LVS.L,s)}
  LVS.level=level;root.dataset.level=level;LVS.slow=[];lvsLevelPaint();lvsFit();LVS.eng.set(LVS.scene,LVS.lay,true);LVS.eng.see(LVS.focus);
  LVS.fresh=!still&&level!=='light'&&first;root.classList.toggle('arriving',!!LVS.fresh);LVS.t0=performance.now();LVS.dirty=true;
  if(LVS.fresh)setTimeout(()=>lvsArrived(root),4300);
  if(level==='cinematic'&&navigator.getBattery)navigator.getBattery().then(b=>{if(!b.charging&&LVS.level==='cinematic'&&!LVS.hold)lvsDown('full','On battery, so it went down to Full. Cinematic is back when you plug in.')}).catch(()=>{});
}
function lvsArrived(root){root.classList.remove('arriving');LVS.fresh=false;LVS.dirty=true}
function lvsSkip(){if(LVS.fresh){LVS.eng.skip();lvsArrived(LVS.host)}}
/* it stepped down by itself, and says so. Only for this visit: the person's choice stays theirs. */
async function lvsDown(level,words){LVS.why=words;await lvsUse(level);lvsNote(words)}
function lvsNote(words){const n=LVS.host&&LVS.host.querySelector('.lvs-note');if(!n)return;n.textContent=words;n.hidden=false;clearTimeout(LVS.noteT);LVS.noteT=setTimeout(()=>{n.hidden=true},9000)}
function lvsLevelPaint(){const b=LVS.host&&LVS.host.querySelector('[data-lvs=look]');if(b){b.lastChild.textContent=LVS_LEVEL[LVS.level][0]}}
/* A capable card is offered Cinematic once, with both looks of this very scene side by side. */
async function lvsOffer(){
  const d=lvsDevice();if(d.asked||d.level!=='auto'||LVS.level!=='full'||!LVS.L.choose(d.t).offer)return;
  await new Promise(r=>setTimeout(r,5200));if(!LVS.host||LVS.level!=='full')return;
  const pics=await lvsBoth();if(!pics||!LVS.host)return;
  const c=sEl('div','lvs-offer'),row=sEl('div','lvs-two');c.setAttribute('role','dialog');c.setAttribute('aria-label','Use the Cinematic look?');
  for(const k of ['full','cinematic']){const f=sEl('figure','');const i=document.createElement('img');i.src=pics[k];i.alt=LVS_LEVEL[k][0]+' look of this scene';f.append(i,sEl('figcaption','',LVS_LEVEL[k][0]));row.append(f)}
  const say=(level,t)=>{c.remove();lvsKeep({level,asked:true});if(level==='cinematic')lvsUse(level);lvsNote(t)};
  const y=sEl('button','lvs-b main','Use Cinematic'),n=sEl('button','lvs-b','Stay with Full');y.onclick=()=>say('cinematic','Cinematic from now on, on this device. The look button changes it.');n.onclick=()=>say('full','Full it is. The look button changes it.');
  const acts=sEl('div','lvs-acts');acts.append(y,n);c.append(sEl('div','lvs-h','This device can draw it richer'),sEl('p','','Same facts, finer light. Cinematic uses more power.'),row,acts);LVS.host.append(c);y.focus();
}
async function lvsBoth(){
  const out={};try{const M=await lvsThree();for(const level of ['full','cinematic']){const cv=document.createElement('canvas'),e=M.space.make(M.T,LVS.L,cv,{level,still:true,px:1.5,keep:true}),lay=LVS.L.place(LVS.scene,false);e.resize(520,340,1.5);e.set(LVS.scene,lay,true);e.draw(LVS.L.home(lay,520,340),0);out[level]=cv.toDataURL('image/jpeg',.88);e.stop()}return out}catch(e){return null}
}
function lvsLookMenu(){
  const d=lvsDevice(),t=d.t||{},c=sEl('div','lvs-menu');lvsMenuClose();c.setAttribute('role','menu');
  const item=(v,name,sub)=>{const b=sEl('button','lvs-mi'+((d.level||'auto')===v?' on':''));b.setAttribute('role','menuitemradio');b.setAttribute('aria-checked',String((d.level||'auto')===v));b.append(sEl('b','',name),sEl('small','',sub));b.onclick=async()=>{lvsMenuClose();lvsKeep({level:v,asked:true});LVS.why='';const n=LVS.host.querySelector('.lvs-note');n.hidden=true;await lvsUse(v==='auto'?await lvsPick(LVS.host):v)};c.append(b)};
  item('auto','Best for this device',lvsTimes(t)||'Timed here, then chosen.');for(const k of ['light','full','cinematic'])item(k,...LVS_LEVEL[k]);
  const b=sEl('button','lvs-mi');b.append(sEl('b','','Time this device'),sEl('small','','Draws a few frames of each look and keeps the numbers.'));b.onclick=async()=>{lvsMenuClose();lvsNote('Timing\u2026');await new Promise(r=>setTimeout(r,40));const x=await lvsTime(LVS.host);lvsNote(lvsTimes(x)||'This device has no 3D, so Light is the look for it.')};c.append(b);
  LVS.host.append(c);const f=c.querySelector('.on')||c.firstChild;f.focus();setTimeout(()=>document.addEventListener('pointerdown',LVS.menuOff=e=>{if(!c.contains(e.target))lvsMenuClose()},{once:true}),0);
}
function lvsMenuClose(){const m=LVS.host&&LVS.host.querySelector('.lvs-menu');if(m)m.remove()}
function lvsTimes(t){
  if(!t||!t.at)return '';if(t.none)return 'No 3D here.';if(t.soft)return 'No graphics card here, so Light.';
  const f=x=>x+' ms a frame ('+(x<=16.7?'60 a second':Math.round(1000/x)+' a second')+')';return [t.full!=null?'Full '+f(t.full):'',t.cine!=null?'Cinematic '+f(t.cine):''].filter(Boolean).join(', ')+'.';
}

/* ---- the frame round the picture ---- */
function lvsShell(root){
  root.textContent='';
  const pic=sEl('div','lvs-pic'),lead=document.createElementNS(SVGNS,'svg'),words=sEl('div','lvs-words');lead.setAttribute('class','lvs-leads');lead.setAttribute('aria-hidden','true');
  const top=sEl('div','lvs-top'),side=sEl('aside','lvs-side'),bar=sEl('div','lvs-bar'),note=sEl('div','lvs-note');note.hidden=true;note.setAttribute('role','status');side.setAttribute('aria-label','Everything known about it');
  const b=(k,ic,t,f)=>{const x=sEl('button','lvs-b');x.dataset.lvs=k;x.append(sEl('i','',ic),sEl('span','',t));x.onclick=f;bar.append(x);return x};
  b('look','\u25d0','Look',lvsLookMenu).setAttribute('aria-haspopup','menu');b('all','\u2922','See it all',()=>lvsGo(null));b('list','\u2630','List',()=>{root.classList.toggle('no-side');lvsFit()});b('page','\u2197','Its page',()=>pursuitOpen(LVS.id));
  const tip=sEl('div','lvs-tip');tip.hidden=true;root.append(pic,lead,words,tip,top,side,bar,note);
  root.tabIndex=-1;root.onkeydown=e=>{
    if(/^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName))return;
    if(e.key==='Escape'){if(root.querySelector('.lvs-menu'))lvsMenuClose();else if(LVS.focus||LVS.open)lvsUp();else return;e.preventDefault();e.stopPropagation()}
    else if(e.key==='ArrowRight'||e.key==='ArrowLeft'){lvsStepTo(e.key==='ArrowRight'?1:-1);e.preventDefault()}
  };
  lvsHand(pic);LVS.ro=new ResizeObserver(()=>{clearTimeout(LVS.fitT);LVS.fitT=setTimeout(lvsFit,60)});LVS.ro.observe(root);
  lvsTop();lvsSide();
  const w=typeof WM!=='undefined'&&WM.wins.get('stage');if(w)winTick(w,()=>{const s=LVS.scene;if(!LVS.host||STAGE.tab!=='live')return;if(!LVS.raf)lvsFrame();if(s&&(s.doing.busy||++LVS.busy%6===0))lvsLoad(false)},4000,{key:'lvs',now:false});
}
async function lvsLoad(){
  const id=LVS.id;try{const s=await apiJSON('/api/stage/live?mission='+encodeURIComponent(id));if(id!==LVS.id||!LVS.eng)return;
    const bare=x=>JSON.stringify({...x,at:0,parts:x.parts.map(p=>({...p,dial:p.dial?{...p.dial,at:0,low:0,high:0}:0,facts:p.facts.map(f=>({...f,age:'',value:f.sure==='estimated'?'':f.value,n:f.sure==='estimated'?0:f.n})),when:'',ask:p.ask?p.ask.id:0}))});
    if(bare(s)===bare(LVS.scene))return;
    LVS.scene=s;if(LVS.focus&&!s.parts.some(p=>p.id===LVS.focus))LVS.focus=null;
    lvsFit();LVS.eng.set(s,LVS.lay,false);LVS.eng.see(LVS.focus);lvsTop();lvsSide();LVS.dirty=true}catch(e){}
}
function lvsFit(){
  const r=LVS.host;if(!r||!LVS.eng)return;const w=r.clientWidth,h=r.clientHeight;if(w<40||h<40)return;
  // on a phone the list is under the picture; the picture is drawn in what is left
  const narrow=w<760;r.classList.toggle('narrow',narrow);const pic=r.querySelector('.lvs-pic'),pw=pic.clientWidth,ph=pic.clientHeight;
  LVS.w=pw;LVS.h=ph;LVS.lay=LVS.L.place(LVS.scene,pw/ph<.95);LVS.eng.resize(pw,ph,window.devicePixelRatio||1);LVS.eng.set(LVS.scene,LVS.lay,false);
  const was=LVS.to;lvsAim();if(!LVS.rig||!was)LVS.rig={...LVS.to};lvsLabels();LVS.dirty=true;
}
function lvsAim(){
  const it=LVS.focus&&LVS.lay.items.find(x=>x.id===LVS.focus),s=!LVS.host.classList.contains('no-side')&&!LVS.host.classList.contains('narrow')?LVS.host.querySelector('.lvs-side').offsetWidth+16:0;
  const w=LVS.w-s,c=it?LVS.L.near(LVS.lay,it,w,LVS.h):LVS.L.home(LVS.lay,w,LVS.h);
  // the panel lies over the right of the picture, so what you look at moves to the middle of what is left
  const u=c.dist*Math.tan(LVS.L.FOV*Math.PI/360)*2/LVS.h*s/2;c.x+=Math.cos(c.yaw)*u;c.z-=Math.sin(c.yaw)*u;
  // and on a phone the words at the top need their own room
  if(LVS.host.classList.contains('narrow'))c.y+=c.dist*Math.tan(LVS.L.FOV*Math.PI/360)*(it?.12:.22);LVS.to=c;
}
function lvsPart(id){return LVS.scene.parts.find(p=>p.id===id)}
/* fly to a part, or back out to all of it */
function lvsGo(id,quiet){
  lvsSkip();LVS.focus=id&&LVS.lay.items.some(x=>x.id===id)?id:null;LVS.open=id&&!LVS.focus?id:'';LVS.eng.see(LVS.focus);lvsAim();if(stageReduced()||LVS.level==='light')LVS.rig={...LVS.to};
  lvsTop();lvsSide();lvsLabels();LVS.dirty=true;if(id)LVS.host.classList.remove('no-side');if(!quiet){const h=LVS.host.querySelector('.lvs-side [data-h]');(h&&id?h:LVS.host).focus({preventScroll:true})}
}
function lvsUp(){const p=LVS.focus&&lvsPart(LVS.focus);lvsGo(p&&p.group!=='goal'&&LVS.scene.groups.find(g=>g.id===p.group&&g.n>1)?'g:'+p.group:null)}
function lvsStepTo(k){const o=LVS.lay.items.filter(x=>x.kind!=='hollow'&&x.kind!=='plain').map(x=>x.id),i=o.indexOf(LVS.focus);lvsGo(o[(i+k+o.length+(i<0&&k<0?1:0))%o.length])}

/* ---- your hand on it ---- */
function lvsHand(pic){
  const on=new Map();let moved=0,gap=0;
  const near=(x,y)=>{let best=null,d=1e9;for(const it of LVS.lay.items){if(it.kind==='plain')continue;const q=LVS.L.project(LVS.rig,LVS.w,LVS.h,it.pos),r=(it.kind==='core'?LVS.L.G.core:it.kind==='drop'||it.kind==='next'?.6*it.scale:.5)*LVS.h/2/Math.tan(LVS.L.FOV*Math.PI/360)/q[2],k=Math.hypot(q[0]-x,q[1]-y);if(k<Math.max(24,r)&&k/r<d){d=k/r;best=it}}return best};
  const at=e=>{const r=pic.getBoundingClientRect(),k=LVS.w/r.width;return [(e.clientX-r.left)*k,(e.clientY-r.top)*k]};
  pic.onpointerdown=e=>{if(LVS.fresh){lvsSkip();return}on.set(e.pointerId,at(e));moved=0;gap=0;try{pic.setPointerCapture(e.pointerId)}catch(x){}};
  pic.onpointermove=e=>{
    if(!LVS.rig)return;const p=at(e),was=on.get(e.pointerId);if(!was){const it=e.pointerType==='mouse'&&near(...p);pic.style.cursor=it?'pointer':'grab';lvsTip(it,p);return}
    on.set(e.pointerId,p);LVS.touched=performance.now();
    if(on.size===2){const [a,b]=[...on.values()],g=Math.hypot(a[0]-b[0],a[1]-b[1]);if(gap)lvsZoom(gap/g);gap=g;moved=99;return}
    const dx=p[0]-was[0],dy=p[1]-was[1];moved+=Math.abs(dx)+Math.abs(dy);if(moved<5)return;
    LVS.to.yaw-=dx*.0042;LVS.to.pitch=LVS.L.clamp(LVS.to.pitch+dy*.0034,.02,1.25);LVS.rig.yaw+=(LVS.to.yaw-LVS.rig.yaw)*.6;LVS.rig.pitch+=(LVS.to.pitch-LVS.rig.pitch)*.6;LVS.settled=false;LVS.dirty=true;
  };
  const up=e=>{const p=on.get(e.pointerId);on.delete(e.pointerId);gap=0;if(p&&moved<5&&e.type==='pointerup'){const it=near(...p);if(it)lvsGo(it.empty?'g:'+it.group:it.id,true);else if(LVS.focus)lvsUp()}};
  pic.onpointerup=up;pic.onpointercancel=up;pic.onpointerleave=()=>lvsTip(null);pic.ondblclick=()=>lvsGo(null);
  pic.addEventListener('wheel',e=>{e.preventDefault();lvsZoom(Math.exp(e.deltaY*.0011))},{passive:false});
}
/* the name of what you point at, when it isn't said already */
function lvsTip(it,p){
  const t=LVS.host.querySelector('.lvs-tip'),said=it&&LVS.labels&&LVS.labels.some(l=>l.id===it.id&&l.keep);if(!it||said||it.empty){t.hidden=true;return}
  if(t.dataset.of!==it.id){t.dataset.of=it.id;const f=it.part.facts[0];t.textContent='';t.append(sEl('b','',it.part.name));if(f){const s=sEl('span','');s.append(lvsMark(f.sure),[lvsFactLine(f),it.group==='step'?LVS_STEP[it.part.state]:''].filter(Boolean).join(' \u00b7 '));t.append(s)}}
  t.hidden=false;const w=t.offsetWidth;t.style.transform=`translate(${LVS.L.clamp(p[0]-w/2,8,LVS.w-w-8)}px,${Math.max(8,p[1]-t.offsetHeight-18)}px)`;
}
function lvsZoom(k){const h=LVS.L.home(LVS.lay,LVS.w,LVS.h).dist;LVS.to.dist=LVS.L.clamp(LVS.to.dist*k,3.2,h*1.5);LVS.touched=performance.now();LVS.settled=false;LVS.dirty=true}

/* ---- the clock: as often as something moves, slower at rest, never when nobody can see it ---- */
function lvsFrame(now){
  const root=LVS.host,w=typeof WM!=='undefined'&&WM.wins.get('stage');LVS.raf=0;
  if(!root||!root.isConnected||!LVS.eng||(w&&!winAwake(w)))return;                              // winTick starts it again
  LVS.raf=requestAnimationFrame(lvsFrame);now=now||performance.now();
  const flat=LVS.level==='light',still=stageReduced(),gap=now-(LVS.last||0),rest=!LVS.moving&&!LVS.fresh&&!LVS.dirty;
  // at rest the drift is drawn 30 times a second, and 15 once nobody has touched it for a while
  if(rest&&(flat||still))return;if(rest&&gap<(now-(LVS.touched||LVS.t0)>60000&&!LVS.scene.doing.busy?64:30))return;
  const dt=Math.min(.1,gap/1000);LVS.last=now;LVS.dirty=false;
  const going=LVS.L.ease(LVS.rig,LVS.to,dt,still),t=(now-LVS.t0)/1000,c={...LVS.rig};
  if(!flat&&!still){const k=LVS.focus?.35:1;c.yaw+=Math.sin(t*.13)*.045*k;c.pitch+=Math.sin(t*.17+1)*.012*k;c.dist*=1+Math.sin(t*.11+2)*.008*k}
  const more=LVS.eng.draw(c,t+.001);LVS.moving=going||more;lvsPlace(c,going);if(!going&&!LVS.settled)LVS.dirty=true;
  if(!rest&&!flat)lvsPace(gap);
}
/* frames that stay slow while it moves: one step down, said out loud */
function lvsPace(gap){
  if(LVS.hold==null)try{LVS.hold=localStorage.getItem('stage.hold')==='1'}catch(e){LVS.hold=false}
  if(LVS.hold||performance.now()-LVS.t0<1500)return;const s=LVS.slow;if(gap<400)s.push(gap);if(s.length<45)return;
  const m=[...s].sort((a,b)=>a-b)[s.length>>1];s.length=0;if(m<=38)return;
  lvsDown(LVS.level==='cinematic'?'full':'light',LVS.level==='cinematic'?'Frames slowed down, so it went to Full. Every fact is the same.':'Frames slowed down, so it went to Light. Every fact is the same.');
}

/* ---- the words on the parts ---- */
function lvsClip(t,n){t=String(t||'');if(t.length<=n)return t;const c=t.slice(0,n),i=c.lastIndexOf(' ');return (i>n*.6?c.slice(0,i):c)+'\u2026'}
function lvsMark(sure){const m=sEl('i','lvs-m '+sure);m.title=LVS_SURE[sure];return m}
function lvsFactLine(f){return [f.value,f.limit].filter(Boolean).join(' ')}
/* what is said beside the picture, most important first: everything on a big screen, the few that matter on a phone */
function lvsRows(){
  const s=LVS.scene,I=new Map(LVS.lay.items.map(x=>[x.id,x])),small=LVS.w<620,out=[],add=(id,at,prio,head,fact,sub,more)=>out.push({id,at,prio,head,fact,sub,...(more||{})});
  if(LVS.focus){
    const it=I.get(LVS.focus),p=it.part,x=p.xray;if(small)return out;
    if(x){const u=.62*it.scale,o=(a,b)=>[it.pos[0]+a,it.pos[1]+b,it.pos[2]];
      if(x.knew.length)add('x:knew',o(-u,.35*u),60,'It knew',null,lvsClip(x.knew[0],90),{cls:'soft',side:-1});
      x.dropped.slice(0,2).forEach((d,i)=>add('x:drop'+i,o(-u*.7,-u*.7),50-i,'Not chosen: '+lvsClip(d.title,40),null,lvsClip(d.why,80),{cls:'soft',side:-1}));
      if(x.expected)add('x:exp',o(0,u*1.25),70,'It expected',{sure:'guessed',value:lvsClip(x.expected,60)},'',{up:true});}
    return out;
  }
  const g=I.get('goal'),steps=s.parts.filter(p=>p.group==='step'),study=s.parts.filter(p=>p.group==='study'),lim=s.parts.filter(p=>p.group==='limit');
  s.parts.filter(p=>p.group==='ask').forEach((p,i)=>add(p.id,I.get(p.id).anchor,120-i,lvsClip(p.name,small?46:64),null,'Waits for you',{cls:'you'}));
  if(g)add('goal',[0,LVS.L.G.coreY+LVS.L.G.core,0],110,small?'':lvsClip(g.part.name,44),g.part.facts[0],'',{cls:'big',up:true});
  // a drop says its result itself, so only the last one, and any that is going on or went wrong, says its name. The rest do when you point at them.
  const asks=s.parts.some(p=>p.group==='ask'),plain=steps.filter(p=>p.state!=='held'&&p.state!=='doing');
  steps.forEach(p=>{const it=I.get(p.id),live=p.state==='doing',held=p.state==='held';if(held&&asks)return;if(!live&&!held&&!p.alert&&(small||p!==plain[plain.length-1]))return;
    add(p.id,it.anchor,live?100:p.alert?90:62,lvsClip(p.name,live||p.alert?48:34),null,LVS_STEP[p.state]||'',{cls:live?'now':held?'you':'',up:true})});
  const n=I.get('next');if(n)add('next',n.anchor,80,lvsClip(n.part.name,small?30:46),null,'Next \u00b7 '+n.part.facts[0].value,{});
  if(small)return out;
  s.parts.filter(p=>p.group==='belief'||p.group==='lesson').forEach((p,i)=>add(p.id,I.get(p.id).anchor,56-i*2,lvsClip(p.name,42),p.facts[0],'',{cls:p.alert?'warn':''}));
  if(!s.parts.some(p=>p.group==='lesson')&&I.get('none:lesson'))add('g:lesson',I.get('none:lesson').anchor,30,'Lessons',{sure:'unknown',value:'None yet'},'',{});
  if(study.length)add('g:study',I.get(study[0].id).cluster,46,'What it studied',{sure:'measured',value:study.filter(p=>p.state==='done').length+' of '+study.length+' answered'},'',{});
  const L=lim[0]&&I.get(lim[0].id);if(L)add('g:limit',L.anchor,44,'Today\u2019s limits',{sure:'measured',value:lim.slice(0,2).map(p=>lvsFactLine(p.facts[0])+' '+(p.id.endsWith('looks')?'looks':'messages')).join(', ')},'',{cls:lim.some(p=>p.alert)?'warn':''});
  return out;
}
function lvsLabels(){
  const box=LVS.host.querySelector('.lvs-words');box.textContent='';LVS.settled=false;LVS.placed0=0;
  LVS.labels=lvsRows().map(r=>{const b=sEl(r.id.startsWith('x:')?'div':'button','lvs-l '+(r.cls||''));
    if(r.head)b.append(sEl('span','lvs-lh',r.head));if(r.fact){const f=sEl('span','lvs-lf');f.append(lvsMark(r.fact.sure),sEl('b','',lvsFactLine(r.fact)));b.append(f);const w=[r.fact.sure!=='unknown'?LVS_SURE[r.fact.sure]:'',r.cls==='big'?r.fact.trend:'',r.fact.age].filter(Boolean).join(' \u00b7 ');if(w)b.append(sEl('span','lvs-ls',w))}
    if(r.sub)b.append(sEl('span','lvs-ls',r.sub));if(b.tagName==='BUTTON'){b.type='button';b.dataset.part=r.id;b.onclick=()=>lvsGo(r.id)}box.append(b);return {...r,el:b,w:b.offsetWidth,h:b.offsetHeight,keep:null}});
}
/* follows the parts every frame; chooses new places only when the view has settled */
function lvsPlace(c,moving){
  const rows=LVS.labels,root=LVS.host;if(!rows)return;const lead=root.querySelector('.lvs-leads');
  if(LVS.fresh){return}
  const now=performance.now(),pts=rows.map(r=>LVS.L.project(c,LVS.w,LVS.h,r.at));
  if(!moving?!LVS.settled:now-LVS.placed0>260){
    LVS.placed0=now;LVS.settled=!moving;
    const base=root.getBoundingClientRect(),k=LVS.w/(root.querySelector('.lvs-pic').getBoundingClientRect().width||1),blocks=[...root.querySelectorAll('.lvs-top,.lvs-side,.lvs-bar')].filter(e=>e.offsetParent!==null).map(e=>{const r=e.getBoundingClientRect();return {x:(r.left-base.left)*k,y:(r.top-base.top)*k,w:r.width*k,h:r.height*k}});
    // a label may lie over the river, never over the goal or a drop
    if(!LVS.focus)LVS.lay.items.forEach(it=>{const r0={core:LVS.L.G.core*.96,drop:.5*it.scale,next:.42,ask:.3,seed:.3}[it.kind];if(!r0)return;const q=LVS.L.project(c,LVS.w,LVS.h,it.pos),r=r0*LVS.h/2/Math.tan(LVS.L.FOV*Math.PI/360)/q[2];blocks.push({x:q[0]-r,y:q[1]-r,w:2*r,h:2*r})});
    else{const it=LVS.lay.items.find(x=>x.id===LVS.focus),q=LVS.L.project(c,LVS.w,LVS.h,it.pos),r=.68*it.scale*LVS.h/2/Math.tan(LVS.L.FOV*Math.PI/360)/q[2];blocks.push({x:q[0]-r,y:q[1]-r,w:2*r,h:2*r})}
    const got=LVS.L.labels(rows.map((r,i)=>({id:r.id,x:pts[i][0],y:pts[i][1],w:r.w,h:r.h,prio:r.prio,keep:r.keep,up:r.up})),LVS.w,LVS.h,blocks);
    const by=new Map(got.placed.map(p=>[p.id,p]));rows.forEach(r=>{const p=by.get(r.id);r.keep=p?[p.dx,p.dy]:null});
  }
  const P=[];rows.forEach((r,i)=>{
    const s=r.el.style;if(!r.keep){s.visibility='hidden';s.opacity='0';return}
    const x=pts[i][0]+r.keep[0],y=pts[i][1]+r.keep[1];s.transform=`translate(${x.toFixed(1)}px,${y.toFixed(1)}px)`;s.visibility='visible';s.opacity='1';
    const tx=LVS.L.clamp(pts[i][0],x,x+r.w),ty=LVS.L.clamp(pts[i][1],y,y+r.h),l=document.createElementNS(SVGNS,'path');
    if(Math.hypot(tx-pts[i][0],ty-pts[i][1])<10)return;l.setAttribute('d',`M${pts[i][0].toFixed(1)} ${pts[i][1].toFixed(1)}Q${((pts[i][0]+tx)/2).toFixed(1)} ${ty.toFixed(1)} ${tx.toFixed(1)} ${ty.toFixed(1)}`);l.setAttribute('class',r.cls||'');P.push(l);
  });
  lead.setAttribute('viewBox',`0 0 ${LVS.w} ${LVS.h}`);lead.replaceChildren(...P);
}

/* ---- the trail and the panel: everything the picture shows, in words ---- */
function lvsTop(){
  const t=LVS.host.querySelector('.lvs-top'),s=LVS.scene,p=LVS.focus&&lvsPart(LVS.focus),g=p?p.group:LVS.open.startsWith('g:')?LVS.open.slice(2):'';t.textContent='';
  const trail=sEl('nav','lvs-trail');trail.setAttribute('aria-label','Where you are');const step=(x,on)=>{const b=sEl(on?'button':'span','lvs-t',x);if(on)b.onclick=on;else b.setAttribute('aria-current','page');trail.append(b)};
  if((LVS.list||[]).length>1&&!g){const sel=document.createElement('select');sel.className='lvs-pickm';sel.setAttribute('aria-label','Which mission');LVS.list.forEach(m=>{const o=sEl('option','',m.title);o.value=m.id;o.selected=m.id===LVS.id;sel.append(o)});sel.onchange=()=>stageLive('mission',sel.value);trail.append(sel)}
  else step(s.title,g?()=>lvsGo(null):null);
  const G=g&&g!=='goal'&&s.groups.find(x=>x.id===g);if(G)step(G.label,p?()=>lvsGo('g:'+g):null);if(p&&p.group!=='goal')step(lvsClip(p.name,48));
  t.append(trail);if(!g)t.append(sEl('div','lvs-say',s.say),sEl('div','lvs-sub',[s.sub,s.paper?'On paper, nothing is spent':'',s.doing.title&&s.doing.title!=='Sleeping'?'Now: '+s.doing.title:s.doing.sub].filter(Boolean).join(' \u00b7 ')));
}
function lvsFacts(p){
  const d=sEl('dl','lvs-facts');p.facts.forEach(f=>{const r=sEl('div','lvs-f '+f.sure);const v=sEl('dd','');v.append(sEl('b','',f.value),f.limit?sEl('span','lvs-lim',' '+f.limit):'');
    const m=sEl('small','');m.append(lvsMark(f.sure),[f.sure!=='unknown'?LVS_SURE[f.sure]:'',f.trend,f.source,f.age].filter(Boolean).join(' \u00b7 '));r.append(sEl('dt','',f.label),v,m);d.append(r)});return d;
}
function lvsSide(){
  const el=LVS.host.querySelector('.lvs-side'),s=LVS.scene,p=LVS.focus&&lvsPart(LVS.focus);el.textContent='';el.scrollTop=0;
  if(p)return lvsDetail(el,p);
  const only=LVS.open.startsWith('g:')?LVS.open.slice(2):'';
  s.groups.filter(g=>only?g.id===only:g.n||g.empty&&g.id!=='ask').forEach(g=>{
    const rows=s.parts.filter(x=>x.group===g.id),sec=sEl('section','lvs-g');const h=sEl('h3','',g.label);if(only){h.tabIndex=-1;h.dataset.h='1'}if(g.n>1)h.append(sEl('span','',' '+g.n));sec.append(h);
    if(!rows.length)sec.append(sEl('p','lvs-empty',g.empty));
    (g.id==='step'?[...rows].reverse():rows).forEach(x=>{const b=sEl('button','lvs-row'+(x.alert?' '+x.alert:''));b.type='button';b.dataset.row=x.id;const f=x.facts[0]||{};
      b.append(sEl('span','lvs-rn',x.name));const v=sEl('span','lvs-rv');v.append(lvsMark(f.sure||'unknown'),[lvsFactLine(f),x.group==='step'?LVS_STEP[x.state]:f.trend].filter(Boolean).join(' \u00b7 '));b.append(v);b.onclick=()=>lvsGo(x.id);sec.append(b)});
    el.append(sec)});
  if(!only&&s.more)el.append(sEl('p','lvs-empty',s.more+' earlier steps are on its page.'));
}
/* One part, with every fact. A step opens to what it knew, what it dropped, what it expected and what happened. */
function lvsDetail(el,p){
  const h=sEl('h2','lvs-dh',p.name);h.tabIndex=-1;h.dataset.h='1';el.append(h);
  if(p.when)el.append(sEl('div','lvs-when',[p.when,LVS_STEP[p.state]].filter(Boolean).join(' \u00b7 ')));
  if(p.ask)el.append(lvsAnswer(p.ask));
  el.append(lvsFacts(p));p.words.forEach(w=>el.append(sEl('p','',w)));
  const x=p.xray,sec=(t,cls,...k)=>{const s=sEl('section','lvs-x '+(cls||''));s.append(sEl('h3','',t),...k.filter(Boolean));el.append(s)},list=a=>{const u=sEl('ul','');a.forEach(t=>u.append(sEl('li','',t)));return u};
  if(x){
    if(x.why)sec('Why it chose this','',sEl('p','',x.why));
    if(x.knew.length)sec('What it knew then','',list(x.knew));
    if(x.dropped.length)sec('What it dropped','dotted',list(x.dropped.map(d=>d.title+(d.why?'. '+d.why:''))));
    if(x.expected)sec('What it expected','dotted',sEl('p','',x.expected));
    sec('What happened',x.happened?'solid':'',sEl('p','',x.happened||'Not known yet.'),x.fair?sEl('p','lvs-fair',x.fair):null);
    if(p.file){const b=sEl('button','lvs-b','Read what it made');b.onclick=()=>{const k=typeof pursuitFile==='function'&&pursuitFile({title:p.name,file:p.file});if(k)k.click()};el.append(b)}
  }
  if(p.belief){const b=sEl('button','lvs-b','Say if it\u2019s right');b.onclick=()=>{pursuitOpen(LVS.id)};el.append(b)}
}
/* what waits, answered here: the mission page's own card, so there is one way to say yes */
function lvsAnswer(a){
  const w=sEl('div','lvs-ans');if(['brief','turn'].includes(a.kind)||a.first){const b=sEl('button','lvs-b main','Read it and answer');b.onclick=()=>pursuitOpen(LVS.id);w.append(b);return w}
  if(typeof pursuitWaiting==='function'){const k=kInline(pursuitWaiting(a));w.append(k)}return w;
}
/* Settings \u2192 Appearance: the same choice, for this device, and what each device measured */
function lvsSettingsRows(){
  const d=lvsDevice(),seen=((typeof STAGE!=='undefined'&&STAGE.settings.devices)||[]).filter(x=>x.id!==d.id&&x.t.at);
  return pRow('3D on this device',pSelect('s-stage-look',[['auto','Best for it']].concat(Object.entries(LVS_LEVEL).map(([k,v])=>[k,v[0]])),d.level||'auto'),
    {desc:lvsTimes(d.t)||'How the live Stage is drawn here. It\u2019s timed the first time you open one.',
     more:'Light is a flat drawing. Full adds glass and glow. Cinematic adds real reflections and depth, and uses more power. All three show the same facts.'+(seen.length?' Your other devices: '+seen.map(x=>x.name+', '+lvsTimes(x.t)).join(' '):''),
     f:'3d look quality graphics card light full cinematic stage live performance frames battery'});
}
