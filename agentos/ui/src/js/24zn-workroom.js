/* ---------------- The room a mission is worked in, on the whole screen ----------------
   workroom.py says what is in it and how it is told; the drawing is assets/stage/workroom.js in the Stage's locked
   frame. It opens by itself when a mission starts, and from Show me anywhere. It goes from one place in the room to
   the next while nobody touches it, and stays where somebody goes. Live where there is a graphics card, finished
   pictures where there isn't, and the words are there from the first moment either way.
   Text nodes only; the frame can only say it is ready and how fast it draws.
   Faces: GUI, phone and SUI. TUI: `bento mission room` prints the same chapters. */
var WR={on:false,ref:null,d:null,at:0,play:true,el:null,frame:null,sig:'',t:0,poll:0,slow:false};
function wrEl(tag,cls,text,...kids){const e=document.createElement(tag);if(cls)e.className=cls;if(text!=null&&text!=='')e.textContent=text;e.append(...kids.filter(Boolean));return e}
function wrBtn(text,on,cls){const b=wrEl('button','wr-b '+(cls||''),text);b.type='button';b.onclick=on;return b}
function wrTall(){return innerWidth/innerHeight<.8}
function wrShape(){return wrTall()?'tall':'wide'}
function wrNight(){const h=new Date().getHours();return h>=20||h<6}
function wrLive(){return !WR.slow&&typeof gbLive==='function'&&gbLive()&&!wrTall()}
function wrUrl(more){return '/api/workroom/'+WR.ref.kind+'/'+encodeURIComponent(WR.ref.id)+(more||'')}
/* what a button, a card or a phone's message calls: {kind:'mission'|'goal'|'project', id} */
function lookOpen(ref){
  if(ref.kind==='project'){openApp('projects');return projOpen(ref.id)}
  WR.ref=ref;WR.d=null;WR.at=0;WR.pick=false;WR.play=!matchMedia('(prefers-reduced-motion: reduce)').matches;WR.sig='';wrShow();wrLoad();
}
function wrShow(){
  if(!WR.el){
    const el=WR.el=wrEl('div','wr');el.id='workroom';el.setAttribute('role','dialog');el.setAttribute('aria-modal','true');el.tabIndex=-1;
    el.append(wrEl('div','wr-pics'),wrEl('div','wr-shade'),wrEl('div','wr-top'),wrEl('div','wr-say'),wrEl('div','wr-foot'));document.body.append(el);
    el.addEventListener('keydown',e=>{if(e.key==='Escape'){e.stopPropagation();wrClose()}else if(e.key==='ArrowRight')wrGo(WR.at+1,true);else if(e.key==='ArrowLeft')wrGo(WR.at-1,true);else if(e.key===' '&&e.target===el){e.preventDefault();wrPlay(!WR.play)}});
    let x0=null;el.addEventListener('pointerdown',e=>{x0=e.target.closest('button')?null:e.clientX});el.addEventListener('pointerup',e=>{if(x0!=null&&Math.abs(e.clientX-x0)>60&&!WR.frame)wrGo(WR.at+(e.clientX<x0?1:-1),true);x0=null});
    addEventListener('resize',()=>{if(WR.on){clearTimeout(WR.rt);WR.rt=setTimeout(()=>{wrDrop();wrPicture()},240)}});
  }
  WR.on=true;WR.back=document.activeElement;WR.el.hidden=false;document.body.classList.add('wr-on');WR.el.querySelector('.wr-say').replaceChildren(wrEl('p','wr-eye','Opening the room\u2026'));
  requestAnimationFrame(()=>{WR.el.classList.add('in');WR.el.focus({preventScroll:true})});
  clearInterval(WR.poll);WR.poll=setInterval(()=>{if(WR.on&&!document.hidden)wrLoad(true)},6000);
}
function wrClose(){
  WR.on=false;clearInterval(WR.poll);clearTimeout(WR.t);wrDrop();document.body.classList.remove('wr-on');if(!WR.el)return;WR.el.classList.remove('in');WR.el.hidden=true;WR.el.querySelector('.wr-pics').replaceChildren();
  if(WR.back&&WR.back.focus)try{WR.back.focus({preventScroll:true})}catch(e){}
}
async function wrLoad(quiet){
  const ref=WR.ref;let d;
  try{d=await apiJSON(wrUrl('?shape='+wrShape()+'&night='+wrNight()))}catch(e){if(!quiet){toast(String(e.message||e),{kind:'err'});wrClose()}return}
  if(!WR.on||ref!==WR.ref)return;
  const was=WR.d,shot=was&&was.chapters[WR.at]&&was.chapters[WR.at].shot;
  WR.d=d;
  if(was){const i=d.chapters.findIndex(c=>c.shot===shot);WR.at=Math.max(0,i);if(JSON.stringify(was.chapters)!==JSON.stringify(d.chapters)||JSON.stringify(was.own)!==JSON.stringify(d.own))wrWords()}
  else{wrWords();wrTick()}
  wrPicture();
}
/* the same wall in plain paper: there from the first moment, and all there is where nothing can draw it */
function wrPlain(){
  const d=WR.d,w=d.wall||{},host=WR.el.querySelector('.wr-pics'),old=host.querySelector('.wr-plain'),p=wrEl('div','wr-plain t'+(w.tint||0)+' w-'+(w.look||'paper'));
  const left=wrEl('div','wr-left'),road=(w.road||[]).slice(0,5);
  left.append(wrEl('div','wr-sheet','',wrEl('b','',d.title),w.now?wrEl('i','',w.now+(w.ends?', of '+w.ends:'')):null,w.over?wrEl('span','wr-stamp',w.over):null));
  if(road.length){const l=wrEl('ol','wr-road');road.forEach(x=>l.append(wrEl('li',x.s||'',x.t)));left.append(l)}
  p.append(left);
  const c=wrEl('div','wr-cards');(w.cards||[]).slice(0,wrTall()?4:6).forEach(x=>c.append(wrEl('div','wr-card'+(x.a?'':' open'),'',x.q?wrEl('i','',x.q):null,x.a?wrEl('b','',x.a):null)));
  p.append(c);old?old.replaceWith(p):host.prepend(p);
}
/* ---- the picture ---- */
function wrDrop(){if(WR.frame){WR.frame.remove();WR.frame=null}WR.sig=''}
function wrPicture(){
  if(!WR.d||!WR.on)return;wrPlain();const host=WR.el.querySelector('.wr-pics'),c=WR.d.chapters[WR.at];
  if(wrLive()){
    const key=WR.d.sig+wrNight();if(WR.sig===key)return;
    WR.sig=key;const old=WR.frame,f=WR.frame=document.createElement('iframe');f.className='wr-frame';f.setAttribute('sandbox','allow-scripts');f.referrerPolicy='no-referrer';f.title=WR.d.title;f.tabIndex=-1;
    f.src=wrUrl('/page?night='+wrNight()+'&level='+bigLevel()+'&pad=66,0,215,0&v='+WR.d.sig);host.append(f);f._old=old;f._t=setTimeout(()=>{if(!f._ok){WR.slow=true;wrDrop();wrPicture()}},25000);return}
  const url=s=>'/api/workroom/still/'+WR.d.sig+'/'+wrShape()+'/'+(wrNight()?'night':'day')+'/'+s;
  if((WR.d.taken||[]).includes(c.shot)){
    const src=url(c.shot);if(host.dataset.src===src)return;host.dataset.src=src;
    const i=wrEl('img','wr-pic');i.alt='';i.src=src;i.onload=()=>{i.classList.add('in');[...host.children].forEach(x=>{if(x!==i&&!x.classList.contains('wr-plain'))setTimeout(()=>x.remove(),900)})};host.append(i);return}
  if(!WR.d.cant&&WR.asked!==WR.d.sig+wrShape()){WR.asked=WR.d.sig+wrShape();apiJSON(wrUrl('/draw'),{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({shape:wrShape(),night:wrNight()})}).catch(()=>{})}
}
addEventListener('message',e=>{                                 // only from the frame it made, and only two things
  const f=WR.frame;if(!f||e.source!==f.contentWindow)return;const m=e.data||{};
  if(m.ready){f._ok=true;clearTimeout(f._t);if((m.errors||[]).length){WR.slow=true;wrDrop();return wrPicture()}f.classList.add('in');if(f._old)setTimeout(()=>f._old.remove(),900);wrPost()}
  if(typeof m.pace==='number'&&m.pace>120){WR.slow=true;wrDrop();wrPicture()}
});
function wrPost(){const f=WR.frame,c=WR.d&&WR.d.chapters[WR.at];if(f&&f._ok&&c)f.contentWindow.postMessage({shot:c.shot},'*')}
/* a picture is taken: the server says so to every screen of this person */
function workroomEvent(ev){roomPicsLoad();if(WR.on&&(!ev.sig||!WR.d||ev.sig===WR.d.sig))wrLoad(true)}
/* the same room small, at the head of a goal's or a mission's page: tap it and it opens. The box's picture stands there
   until this one is taken, and stays where nothing can draw one. */
var ROOMPIC={d:{},el:{},t:0};
function roomPic(kind,id,ref){
  const e=gbPic(ref);e.dataset.room=kind+'/'+id;e.removeAttribute('aria-hidden');roomPicPaint(e);
  clearTimeout(ROOMPIC.t);ROOMPIC.t=setTimeout(roomPicsLoad,80);return e;
}
function roomPics(){return [...document.querySelectorAll('[data-room]')]}
function roomPicOpen(key,src){
  const [kind,id]=key.split('/'),b=wrEl('button','rm-open'),i=wrEl('img');b.type='button';b.setAttribute('aria-label','Open its room');b.onclick=ev=>{ev.stopPropagation();lookOpen({kind,id})};i.alt='';i.decoding='sync';i.src=src;b.append(i);return b;      // one already fetched is there in the same frame (measured), so a redraw never blinks
}
function roomPicPaint(e){
  const src=(ROOMPIC.d[e.dataset.room]||{}).src;if(!src||e.dataset.shown===src)return;e.dataset.shown=src;
  const key=e.dataset.room,had=ROOMPIC.el[key],put=(x,b)=>{x.className='rm-pic';x.hidden=false;x.replaceChildren(b)};
  // the page is drawn again every few seconds while something is on: the same picture moves over, so it never blinks. One that is on
  // screen somewhere else stays there, and this place gets its own: moved, it left an empty box beside the chat of a goal whose page was open
  if(had&&had.src===src){if(had.b.isConnected&&!e.contains(had.b))return put(e,roomPicOpen(key,src));return put(e,had.b)}
  const b=roomPicOpen(key,src),i=b.firstChild,done=()=>{ROOMPIC.el[key]={src,b};roomPics().filter(x=>x.dataset.room===key).forEach((x,n)=>put(x,n?roomPicOpen(key,src):b))};
  if(i.complete&&i.naturalWidth)done();else i.onload=done;
}
async function roomPicsLoad(){
  for(const e of roomPics()){
    const key=e.dataset.room,was=ROOMPIC.d[key]||{},night=wrNight(),when=night?'night':'day';let d;
    try{d=await apiJSON('/api/workroom/'+key+'?shape=wide&night='+night)}catch(err){continue}
    const now=d.sig+when,there=(d.taken||[]).includes('room'),src=there?'/api/workroom/still/'+d.sig+'/wide/'+when+'/room':was.src||'';
    ROOMPIC.d[key]={src,asked:was.asked};if(e.isConnected)roomPicPaint(e);
    if(!d.cant&&!there&&was.asked!==now){ROOMPIC.d[key].asked=now;
      fetch('/api/workroom/'+key+'/draw',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({shape:'wide',night,only:'room'})}).catch(()=>{})}
  }
}
/* ---- going through it ---- */
function wrTick(){clearTimeout(WR.t);if(!WR.on||!WR.play||!WR.d||WR.d.chapters.length<2)return;WR.t=setTimeout(()=>{const n=WR.d.chapters.length;if(WR.at+1>=n){WR.play=false;wrGo(0)}else wrGo(WR.at+1)},WR.at?7000:6000)}
function wrPlay(on){WR.play=on;if(on&&WR.at+1>=WR.d.chapters.length)WR.at=0;wrWords();wrPicture();wrPost();wrTick()}
/* which world it stands in: Bento's own choice, or yours */
function wrWorlds(){
  const d=WR.d,foot=wrEl('div','wr-in');foot.append(wrBtn('\u2190',()=>{WR.pick=false;wrWords()},'icon'));foot.lastChild.setAttribute('aria-label','Back');
  const set=look=>apiJSON(wrUrl('/look'),{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({look})}).then(()=>{WR.pick=false;WR.el.querySelector('.wr-foot').scrollLeft=0;const h=WR.el.querySelector('.wr-pics');h.dataset.src='';h.querySelectorAll('.wr-pic').forEach(x=>x.remove());return wrLoad(true)}).then(()=>WR.on&&wrWords()).catch(e=>toast(String(e.message||e),{kind:'err'}));
  Object.entries(d.worlds||{}).forEach(([k,t])=>{const on=d.wall.look===k,b=wrBtn(t,()=>set(k),'tab'+(on?' on':''));b.setAttribute('aria-pressed',on);foot.append(b)});
  if(d.chosen)foot.append(wrBtn('Let Bento choose',()=>set(''),'tab'));
  WR.el.querySelector('.wr-foot').replaceChildren(foot);
}
function wrGo(i,mine){
  if(!WR.d)return;if(mine)WR.play=false;WR.at=Math.max(0,Math.min(WR.d.chapters.length-1,i));wrWords();wrPicture();wrPost();wrTick();
}
var WR_NAME={room:'The room',you:'It needs you',found:'Found out',plan:'The plan',made:'Made',count:'How far'};
function wrWords(){
  const d=WR.d,c=d.chapters[WR.at],el=WR.el,mission=d.kind==='mission',say=wrEl('div');
  el.setAttribute('aria-label',d.title);el.dataset.shot=c.shot;
  say.append(wrEl('p','wr-eye',c.eye),wrEl('h1','wr-h',c.say));if(c.line)say.append(wrEl('p','wr-line',c.line));
  const acts=wrEl('div','wr-acts');
  if(c.ask)acts.append(wrBtn('Answer it',()=>{wrClose();mission?pursuitOpen(d.id):goalOpen(d.id)},'first'));
  (c.files||[]).slice(0,3).forEach(f=>acts.append(wrBtn(f.title,()=>pursuitRead(f))));
  if(acts.children.length)say.append(acts);
  el.querySelector('.wr-say').replaceChildren(say);
  const own=d.own,busy=own&&['directing','gathering','drawing','finishing'].includes(own.state),top=wrEl('div','wr-in');
  top.append(wrBtn('\u2190 Close',wrClose,'quiet'),wrEl('span','wr-sp'));
  if(!d.cant)top.append(wrBtn('Change the scene',()=>{WR.pick=true;WR.play=false;clearTimeout(WR.t);wrWorlds()},'quiet'));
  top.append(wrBtn('Open the goal',()=>{wrClose();mission?pursuitOpen(d.id):goalOpen(d.id)},'quiet'));
  if(mission&&own&&own.state==='ready')top.append(wrBtn('Its own picture',()=>{wrClose();bigMission(d.id)},'quiet'));
  else if(mission&&busy)top.append(wrEl('span','wr-note','Its own picture is being drawn'));
  else if(mission&&!d.cant)top.append(wrBtn('Draw its own picture',()=>{wrClose();bigMission(d.id)},'quiet'));
  el.querySelector('.wr-top').replaceChildren(top);
  if(WR.pick)return wrWorlds();
  const foot=wrEl('div','wr-in');foot.setAttribute('role','tablist');
  if(d.chapters.length>1)foot.append(wrBtn(WR.play?'\u275a\u275a':'\u25b6',()=>wrPlay(!WR.play),'icon'));foot.lastChild&&foot.lastChild.setAttribute('aria-label',WR.play?'Stop going through it':'Go through it');
  d.chapters.forEach((x,i)=>{const b=wrBtn(WR_NAME[x.shot],()=>wrGo(i,true),'tab'+(i===WR.at?' on':''));b.setAttribute('role','tab');b.setAttribute('aria-selected',i===WR.at);b.dataset.shot=x.shot;foot.append(b)});
  el.querySelector('.wr-foot').replaceChildren(foot);
}
/* a mission was kept: its room opens on the screen of whoever started it, unless they are in the middle of typing */
function workroomStarted(ev){
  if(!ev.id||document.hidden||!document.hasFocus()||document.body.classList.contains('kiosk'))return;
  const f=document.activeElement,typing=f&&(f.isContentEditable||/^(TEXTAREA|INPUT)$/.test(f.tagName))&&(f.value||f.textContent||'').trim();
  if(typing||document.querySelector('.dlg-scrim,.k-scrim')&&!ev.sure)return toast('\u201c'+ev.title+'\u201d has started.',{label:'Show me',go:()=>lookOpen(ev)});
  lookOpen({kind:'mission',id:ev.id});
}
