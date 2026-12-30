/* ---------------- Reels: an answer as a short video, in a look you pick ----------------
   Asked for as "the stage has to be built like a reel factory". Three places, one player:
     - Now: a story that is numbers, steps, dates or a list plays as a reel that fills the Stage. A tap shows its pictures.
     - Reels: the room one is made in. It plays; nine looks play your own words beside it; the lines, the post and the
       finished videos are under it.
     - Chat and a phone get the finished video (agentos/reelroom.py).
   The drawing is assets/reel/reel.js and looks.js: our own code, handed a script of plain data, so it runs in this page and
   nothing in a script runs. Text nodes only.
   Faces: GUI, phone and SUI. TUI: `bento stage reel`. */
var REELS={list:null,looks:[],things:{},cur:null,tab:'lines',pick:new Set(),shape:'tall',kit:null,P:null,wall:[],busy:{},err:{},raf:0,small:0,host:null,now:'',nowT:0,asked:null,asks:[],loading:false,form:{},voices:{},styles:[],tracks:[],lengths:[30],makers:[],own:[],find:false,styling:false,autoplay:false};
var REEL_KINDS=['chart','numbers','steps','timeline','table','image'];
function reelSaved(k,d){try{return localStorage.getItem('reel.'+k)||d}catch(e){return d}}
function reelKeep(k,v){try{localStorage.setItem('reel.'+k,v)}catch(e){}}
/* the engine, its faces and its fonts, brought once and only when a reel is first shown */
function reelKit(){
  if(REELS.kit)return REELS.kit;
  return REELS.kit=(async()=>{
    const [E,L,S]=await Promise.all([import('/assets/reel/reel.js'),import('/assets/reel/looks.js'),import('/assets/reel/sound.js')]);
    const F=[['ReelAnton','/assets/reel/fonts/anton-latin-400-normal.woff2',{}],['ReelFraunces','/assets/reel/fonts/fraunces-latin-wght-italic.woff2',{style:'italic',weight:'100 900'}],['ReelBrush','/assets/reel/fonts/caveat-brush-latin-400-normal.woff2',{}],['ReelInter','/assets/InterVariable.woff2',{weight:'100 900'}]];
    await Promise.all(F.map(async([n,u,o])=>{const f=new FontFace(n,`url(${u})`,o);document.fonts.add(await f.load())}));
    return {make:E.make,fitted:E.fitted,LOOKS:L.LOOKS,score:S.score,heard:S.heard,takes:S.takes,wav:S.wav};
  })().catch(e=>{REELS.kit=null;throw e});
}
var REEL_IMG={};
function reelImg(u){return REEL_IMG[u]=REEL_IMG[u]||new Promise((ok,no)=>{const i=new Image();i.onload=()=>ok(i);i.onerror=()=>{delete REEL_IMG[u];no(new Error('no picture'))};i.src=u})}
function reelThing(n){return reelImg('/assets/reel/props/'+encodeURIComponent(n)+'.webp')}
/* one reel on one canvas. It stops by itself when its canvas leaves the page or can't be seen. */
function reelPlayer(cv,row,o){
  const P={cv,row,look:o.look||row.reel.look,shape:o.shape||'tall',R:null,t:0,on:false,loop:!!o.loop,small:!!o.small,sound:false,src:null,slow:0,dead:false,onTime:o.onTime||null,scale:0};
  const size=()=>{const w=cv.clientWidth||cv.width,h=cv.clientHeight||cv.height,d=Math.min(devicePixelRatio||1,P.small?1.5:2)*(P.slow>1?.5:1);return [Math.max(2,Math.round(w*d)),Math.max(2,Math.round(h*d))]};
  P.load=async()=>{
    const my=P.job=(P.job||0)+1,K=await reelKit(),[w,h]=size(),k=w/h;const W=P.shape==='fit'?K.fitted(k)[0]:{tall:1080,wide:1920,square:1080}[P.shape];
    const pic=n=>reelImg('/api/reels/'+encodeURIComponent(row.id)+'/pic/'+encodeURIComponent(n));
    const x=await reelScript(row,P.look);if(my!==P.job||P.dead)return P;const R=await K.make(x,{looks:{LOOKS:K.LOOKS},shape:P.shape,fit:P.shape==='fit'?k:0,scale:w/W,low:P.small||P.slow>0,thing:reelThing,pic,clip:reelClip(row,P),world:reelWorld,voices:P.voices||[],breathe:P.small?()=>new Promise(r=>setTimeout(r,0)):null});
    if(my!==P.job||P.dead)return P;P.R=R;cv.width=w;cv.height=h;P.scale=w/W;P.draw();return P;
  };
  P.draw=()=>{if(!P.R)return;const t0=performance.now();try{P.R.draw(cv.getContext('2d',{alpha:false}),P.t)}catch(e){if(!P.bad){P.bad=true;if(typeof pageReport==='function')pageReport('reel','a reel stopped drawing ('+P.look+'): '+(e.message||e))}}const d=performance.now()-t0;P.ms=P.ms?P.ms*.85+d*.15:d};
  P.seen=()=>cv.isConnected&&!document.hidden&&cv.clientWidth>0;
  P.at=()=>P.src?P.src.ctx.currentTime-P.src.t0:P.base+(performance.now()-P.began)/1000;
  P.tick=()=>{
    if(!P.on||P.dead)return;if(!cv.isConnected){P.stop();return}
    if(P.R&&P.seen()){let t=P.at();if(t>=P.R.dur){if(P.loop){P.seek(0);t=0}else{P.t=P.R.dur-.02;P.draw();P.pause();if(P.onTime)P.onTime(P,true);return}}
      P.t=Math.max(0,t);P.draw();if(P.onTime)P.onTime(P);
      // a machine that can't keep up draws it at half the size, once
      if(!P.small&&P.ms>46&&P.slow<2){P.slow=2;P.load()}}
    P.raf=setTimeout(()=>requestAnimationFrame(P.tick),P.small?60:P.ms>30?4:0);
  };
  P.play=async()=>{if(P.on)return;if(!P.R)await P.load();if(P.dead)return;if(P.R&&P.t>=P.R.dur-.05)P.t=0;P.on=true;P.base=P.t;P.began=performance.now();if(P.sound)await P.hear();P.began=performance.now();P.base=P.t;P.tick();if(P.onTime)P.onTime(P)};
  P.pause=()=>{P.on=false;(P.clips||[]).forEach(v=>v.pause());clearTimeout(P.raf);P.hush();if(P.onTime)P.onTime(P)};
  P.seek=t=>{const was=P.on;P.t=Math.max(0,Math.min(t,(P.R||{dur:0}).dur));P.base=P.t;P.began=performance.now();if(was&&P.src){P.hush();P.hear()}if(!was)P.draw();if(P.onTime)P.onTime(P)};
  P.hush=()=>{if(P.src){try{P.src.node.stop()}catch(e){}P.src=null}};
  /* its own track, made here (sound.js), with the lines read aloud where this computer has a voice */
  P.hear=async()=>{const R=P.R;if(!R)return;REELS.ac=REELS.ac||new AudioContext();const C=REELS.ac;try{await Promise.race([C.resume(),new Promise(r=>setTimeout(r,400))])}catch(e){}if(C.state!=='running')return;
    if(!P.track||P.track.R!==R){const K=await reelKit();P.track={R,b:await reelScore(P,K)}}if(!P.on||P.R!==R)return;const n=C.createBufferSource();n.buffer=P.track.b;n.connect(C.destination);n.start(C.currentTime+.03,P.t);P.src={node:n,ctx:C,t0:C.currentTime+.03-P.t}};
  P.setSound=async on=>{P.sound=on;if(!on){P.t=P.at&&P.on?P.at():P.t;P.base=P.t;P.began=performance.now();P.hush()}else if(P.on){P.base=P.t;await P.hear();if(P.onTime)P.onTime(P)}};
  P.stop=()=>{P.dead=true;P.on=false;(P.clips||[]).forEach(v=>{v.pause();v.removeAttribute('src');v.load()});clearTimeout(P.raf);P.hush()};
  return P;
}
function reelStop(){if(REELS.P){REELS.P.stop();REELS.P=null}REELS.wall.forEach(p=>p.stop());REELS.wall=[];clearTimeout(REELS.wallT);clearTimeout(REELS.nowT);REELS.host=null}
function reelHolds(body){                                         // a repaint of the Stage leaves a playing reel, and what is being typed, alone
  const h=REELS.host;if(!h||!h.isConnected||!body.contains(h))return false;
  if(STAGE.tab==='reels')return h.classList.contains('rl');
  const c=STAGE.cur;return STAGE.tab==='now'&&h.classList.contains('rl-now')&&!!c&&REELS.now===(c.cid||'')+':'+(c.answer_to||'')+':'+STAGE.scenes.length&&reelAs()==='reel';
}
/* ---------- Now: the story fills the Stage as a reel ---------- */
function reelAs(){return reelSaved('as','reel')}
function reelCan(){const c=STAGE.cur;return !!c&&!!c.cid&&!c.xray&&STAGE.scenes.length>0&&!STAGE.scenes.some(s=>!REEL_KINDS.includes(s.scene.kind))&&REEL_SKIP[c.cid+':'+(c.answer_to||'')]!==STAGE.scenes.length}
function reelBtn(){                                              // on a story shown as pictures
  const c=STAGE.cur;if(!c||!c.cid||c.xray||!STAGE.scenes.length)return null;
  const b=sEl('button','stg-b rl-go','▶ ');b.append(sEl('span','stg-long','As a reel'),sEl('span','stg-short','Reel'));b.type='button';b.title='The same answer as a short video, in nine looks';
  b.onclick=()=>{if(reelCan()){reelKeep('as','reel');if(typeof storyDrop==='function')storyDrop();stagePaint()}else reelOfStory(c.cid,c.answer_to)};return b;
}
function reelNow(th){
  if(!reelCan()||reelAs()!=='reel')return false;const c=STAGE.cur,key=(c.cid||'')+':'+(c.answer_to||'')+':'+STAGE.scenes.length;
  th.classList.remove('sy');th.classList.add('rl-now');REELS.host=th;REELS.now=key;
  const box=sEl('div','rl-stage'),cv=document.createElement('canvas');cv.className='rl-cv';cv.setAttribute('role','img');cv.setAttribute('aria-label',(c.question||'')+'. '+STAGE.scenes.map(s=>[s.scene.title,s.scene.caption].filter(Boolean).join(': ')).join('. '));box.append(cv);
  const wait=sEl('div','rl-wait',c.question||'Cutting it…');box.append(wait);th.append(box);
  const bar=sEl('div','stg-bar rl-bar'),play=sEl('button','stg-b stg-play','❚❚'),snd=sEl('button','stg-b',stageMusicOn()?'♪ On':'♪ Off'),looks=sEl('div','rl-looks'),make=sEl('button','stg-b rl-make','Make it a video'),pics=sEl('button','stg-b','Pictures'),time=sEl('div','rl-time');
  [play,snd,make,pics].forEach(b=>{b.type='button'});play.setAttribute('aria-label','Play or pause');snd.title='Its music and sounds';pics.title='The pictures and numbers behind it, one at a time';
  bar.append(play,snd,looks,make,pics);th.append(time,bar);let fill;
  pics.onclick=()=>{reelKeep('as','pictures');reelStop();stagePaint()};
  REELS.nowT=setTimeout(async()=>{                                // a story still arriving is cut when it has paused for breath
    try{
      const d=await apiJSON('/api/reels',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({conversation:c.cid,answer_to:c.answer_to})});if(REELS.now!==key||!th.isConnected)return;
      const row=d.reel;if(row.reel.shots.length<2)throw new Error('short');await reelInfo();if(REELS.now!==key||!th.isConnected)return;
      const start=async look=>{if(REELS.P)REELS.P.stop();const P=REELS.P=reelPlayer(cv,row,{look,shape:'fit',loop:true,onTime:P=>{play.textContent=P.on?'❚❚':'▶';if(fill&&P.R)fill.forEach((f,i)=>{const s=P.R.shots[i];f.style.transform='scaleX('+Math.max(0,Math.min(1,(P.t-s.t0)/s.d))+')'})}});
        P.sound=stageMusicOn();await P.load();if(P.dead)return;wait.remove();box.classList.add('on');time.textContent='';fill=P.R.shots.map((s,i)=>{const b=sEl('button','rl-seg');b.type='button';b.style.flexGrow=s.d;b.setAttribute('aria-label','Line '+(i+1)+': '+s.say);const f=sEl('i');b.append(f);b.onclick=()=>P.seek(s.t0+.02);time.append(b);return f});
        if(stageReduced()){P.t=P.R.still(0);P.draw();P.onTime(P)}else P.play()};
      reelLooks().forEach(l=>{const b=sEl('button','rl-look'+(l.id===row.reel.look?' on':''),l.name);b.type='button';b.title='Good for '+l.fits;b.onclick=()=>{[...looks.children].forEach(x=>x.classList.toggle('on',x===b));REELS.nowLook=l.id;start(l.id)};looks.append(b)});
      play.onclick=()=>{const P=REELS.P;if(P)P.on?P.pause():P.play()};cv.onclick=play.onclick;
      snd.onclick=()=>{const on=!(REELS.P&&REELS.P.sound);try{localStorage.setItem('stage.music',on?'1':'0')}catch(e){}snd.textContent=on?'♪ On':'♪ Off';if(REELS.P)REELS.P.setSound(on)};
      make.onclick=()=>{const look=REELS.P?REELS.P.look:row.reel.look;reelOpen(row.id,look)};
      await start(row.reel.look);let last=box.clientWidth+'x'+box.clientHeight,rt;if(typeof ResizeObserver==='function'){const ro=new ResizeObserver(()=>{if(!cv.isConnected){ro.disconnect();return}clearTimeout(rt);rt=setTimeout(()=>{if(!cv.isConnected||!REELS.P)return;const s=box.clientWidth+'x'+box.clientHeight;if(s!==last&&box.clientWidth>40){last=s;REELS.P.load()}},240)});ro.observe(box)}
    }catch(e){if(REELS.now===key&&th.isConnected){REELS.now='';if(String(e.message)!=='short'&&typeof pageReport==='function')pageReport('reel','an answer couldn’t be played as a reel: '+(e.message||e));reelKeepOnce();stagePaint()}}
  },STAGE.scenes.length>1||!STAGE.awaiting?120:1400);
  return true;
}
/* one story that can't be cut (too little to say) is shown as its pictures; the choice itself is left alone */
var REEL_SKIP={};function reelKeepOnce(){const c=STAGE.cur;REELS.host=null;if(c)REEL_SKIP[(c.cid||'')+':'+(c.answer_to||'')]=STAGE.scenes.length}
/* ---------- the room a reel is made in ---------- */
async function reelInfo(){
  if(REELS.looks.length&&REELS.list)return REELS;const d=await apiJSON('/api/reels');Object.assign(REELS,{list:d.reels,looks:d.looks,things:d.things,cant:d.cant,smooth:d.smooth,voices_from:d.voices_from,narrator:d.narrator,photos:d.photos,styles:d.styles,tracks:d.tracks,lengths:d.lengths,makers:d.makers,own:d.own,find:d.find});d.reels.forEach(r=>{REELS.busy[r.id]=r.busy});return REELS;
}
function reelRow(r){REELS.list=(REELS.list||[]).filter(x=>x.id!==r.id);REELS.list.unshift(r);REELS.list.sort((a,b)=>b.made-a.made);REELS.busy[r.id]=r.busy;return r}
async function reelOpen(id,look){await reelInfo();const r=(REELS.list||[]).find(x=>x.id===id)||reelRow((await apiJSON('/api/reels/'+encodeURIComponent(id))).reel);REELS.cur=r.id;REELS.look=look||r.reel.look;REELS.pick=new Set([REELS.look]);STAGE.tab='reels';reelStop();if(!WM.wins.get('stage'))openApp('stage');stagePaint()}
async function reelOfStory(cid,ans){try{const d=await apiJSON('/api/reels',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({conversation:cid,answer_to:ans})});await reelInfo();reelRow(d.reel);reelOpen(d.reel.id)}catch(e){toast('That can’t be cut into a reel: '+(e.message||e))}}
function reelRoom(main){
  main.classList.add('rl-main');const host=sEl('div','rl');main.append(host);REELS.host=host;
  if(!REELS.list){host.append(sEl('p','mut st-pad','Opening the reel room…'));reelInfo().then(()=>{if(host.isConnected)reelPaint()}).catch(e=>{host.textContent='';host.append(sEl('p','mut st-pad','The reels couldn’t be read: '+(e.message||e)))});return}
  reelPaint();
}
function reelCur(){return (REELS.list||[]).find(r=>r.id===REELS.cur)||null}
function reelPaint(){const h=REELS.host;if(!h||!h.classList.contains('rl')||!h.isConnected)return;if(REELS.P){REELS.P.stop();REELS.P=null}REELS.wall.forEach(p=>p.stop());REELS.wall=[];h.textContent='';const r=reelCur();r?reelOne(h,r):reelHome(h)}
/* ----- the first page: what should it be about ----- */
function reelHome(h){
  const top=sEl('div','rl-hero'),L=sEl('div','rl-hero-l');L.append(sEl('h2','rl-h','Make a reel of anything.'),sEl('p','rl-sub','Say what it’s about, or pick something Bento already knows. It’s written, drawn, scored and ready to post.'));
  const f=sEl('form','rl-ask'),t=document.createElement('textarea');t.rows=2;t.placeholder='Why octopuses have three hearts. Or paste an article, your notes, a price list…';t.setAttribute('aria-label','What the reel should be about');t.value=REELS.form.words||'';t.oninput=()=>{REELS.form.words=t.value};const go=sEl('button','rl-main-b','Write it');go.type='submit';f.append(t,go);
  f.onsubmit=async e=>{e.preventDefault();const w=t.value.trim();if(!w){t.focus();return}go.disabled=true;const o=REELS.form;await reelNew({words:w,seconds:o.seconds||30,parts:o.parts||0,find:!!(REELS.find&&o.find!==false)});go.disabled=false};t.onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();f.requestSubmit()}};
  L.append(f);reelAsks(f);top.append(L);
  const demo=sEl('div','rl-fan');top.append(demo);h.append(top);
  // what is already here to make one of
  const src=sEl('div','rl-src');h.append(src);
  (async()=>{
    const chips=[];if(!STAGE.lib)await stageLoadLib();((STAGE.lib||{}).stories||[]).filter(s=>s.answer_to&&!s.big).slice(0,5).forEach(s=>chips.push(['An answer',s.question||s.chat||'A story',()=>reelNew({conversation:s.conversation_id,answer_to:s.answer_to})]));
    try{const g=await apiJSON('/api/goals');(g.goals||[]).filter(x=>x.state!=='done'&&x.status!=='done').slice(0,3).forEach(x=>chips.push(['A goal',x.title,()=>reelNew({goal:x.id})]))}catch(e){}
    if(!src.isConnected||!chips.length)return;src.append(sEl('h3','rl-h3','From what’s here'));const row=sEl('div','rl-chips');chips.forEach(([k,n,fn])=>{const b=sEl('button','rl-chip');b.type='button';b.append(sEl('small','',k),sEl('span','',n));b.onclick=async()=>{b.disabled=true;await fn();b.disabled=false};row.append(b)});src.append(row);
  })();
  const rows=REELS.list||[];if(rows.length){h.append(sEl('h3','rl-h3','Your reels'));const g=sEl('div','rl-shelf');rows.forEach(r=>g.append(reelTile(r)));h.append(g)}
  reelFan(demo);
}
/* three looks playing one short script, so the page shows what it does before anything is typed */
var REEL_DEMO={id:'demo',reel:{title:'What Bento makes',tag:'Bento',look:'cutout',accent:'',source:'',shots:[{say:'Say what it is about.',key:'what',thing:'megaphone'},{say:'Bento writes every line.',key:'every line',thing:'books'},{say:'Then it is ready to post.',key:'ready',thing:'camera'}]}};
function reelFan(host){
  ['studio','cutout','popup'].forEach((look,i)=>{const c=sEl('div','rl-card f'+i),cv=document.createElement('canvas');cv.setAttribute('aria-hidden','true');c.append(cv);host.append(c);const P=reelPlayer(cv,REEL_DEMO,{look,small:true,loop:true});REELS.wall.push(P);P.load().then(()=>{if(!P.R)return;c.classList.add('on');P.t=P.R.still(i);P.draw();if(!stageReduced()&&!(typeof liteScreen==='function'&&liteScreen()))setTimeout(()=>P.play(),300*i)}).catch(()=>{})});
}
async function reelNew(b){
  try{const d=await apiJSON('/api/reels',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)});REELS.form.words='';reelRow(d.reel);REELS.cur=d.reel.id;REELS.look=d.reel.reel.look;REELS.pick=new Set([REELS.look]);REELS.tab='lines';reelPaint()}
  catch(e){toast('That didn’t work: '+(e.message||e),{kind:'err'})}
}
function reelTile(r){
  const b=sEl('button','rl-tile');b.type='button';const film=r.films[r.films.length-1],p=sEl('div','rl-tile-p');
  if(film){const i=document.createElement('img');i.alt='';i.loading='lazy';i.src='/api/reels/'+encodeURIComponent(r.id)+'/film/'+encodeURIComponent(film.cover);p.append(i)}else if(r.reel.shots.length){const cv=document.createElement('canvas');p.append(cv);const P=reelPlayer(cv,r,{small:true});REELS.wall.push(P);P.load().then(()=>{if(P.R){P.t=P.R.still(0);P.draw()}}).catch(()=>{})}
  if(r.films.length)p.append(sEl('span','rl-badge','▶ '+r.films.length+(r.films.length===1?' video':' videos')));else if(r.busy)p.append(sEl('span','rl-badge',({write:'Being written…',find:'Being looked up…',make:'Being made…'})[r.busy.what]||'Being filmed…'));
  b.append(p,sEl('b','',r.reel.title||r.from||'A reel'));b.onclick=()=>{REELS.cur=r.id;REELS.look=r.reel.look;REELS.pick=new Set([r.reel.look]);REELS.tab=r.films.length?'videos':'lines';reelPaint()};return b;
}
/* ----- one reel ----- */
function reelOne(h,r){
  const busy=REELS.busy[r.id],empty=!r.reel.shots.length;h.classList.toggle('rl-none',empty);
  const head=sEl('div','rl-head'),back=sEl('button','rl-back','‹ All reels');back.type='button';back.onclick=()=>{REELS.cur=null;reelPaint()};const ti=sEl('div','rl-title');ti.append(sEl('small','',r.basis==='story'?'From an answer':r.basis==='goal'?'From a goal':'From your words'),sEl('h2','',r.reel.title||r.from||'A reel'));const del=sEl('button','rl-ghost','Delete');del.type='button';
  del.onclick=async()=>{if(await osDialog({title:'Delete this reel?',message:'Its videos go too. Files already saved to your stage folder stay.',confirmText:'Delete',danger:true})){try{await apiJSON('/api/reels/'+encodeURIComponent(r.id),{method:'DELETE'})}catch(e){}REELS.list=REELS.list.filter(x=>x.id!==r.id);REELS.cur=null;reelPaint()}};head.append(back,ti,del);h.append(head);reelSeries(h,r);
  if(empty){const w=sEl('div','rl-writing');w.append(sEl('div','rl-pulse'),sEl('b','',busy?(busy.what==='find'?'Looking it up…':'Bento is writing it…'):'It isn’t written yet.'),sEl('p','',busy?(busy.what==='find'?'Reading what the best sources say first, and keeping where each fact came from. A few minutes.':'A first line that stops people, one idea a line, something to look at in each. About half a minute.'):(REELS.err[r.id]||'Something stopped it.')));REELS.words=()=>{const b=REELS.busy[r.id],p=w.querySelector('.rl-now-w');if(b&&p)p.textContent=reelBusyWords(b)};if(busy)w.append(sEl('p','mut rl-now-w',reelBusyWords(busy)));if(!busy){const a=sEl('button','rl-main-b','Try again');a.type='button';a.onclick=()=>reelAct(r,'write',{});w.append(a)}h.append(w);return}
  const grid=sEl('div','rl-grid');h.append(grid);
  /* the player */
  const left=sEl('div','rl-left'),fr=sEl('div','rl-frame');fr.dataset.shape=REELS.shape;const cv=document.createElement('canvas');cv.className='rl-cv';cv.setAttribute('role','img');cv.setAttribute('aria-label',r.reel.shots.map(s=>s.say).join(' '));fr.append(cv);const segs=sEl('div','rl-segs');fr.append(segs);left.append(fr);
  const ctl=sEl('div','rl-ctl'),play=sEl('button','rl-play','▶'),snd=sEl('button','rl-ghost',reelSaved('sound','1')==='1'?'♪ Sound on':'♪ Sound off'),shp=sEl('div','rl-shapes');play.type=snd.type='button';play.setAttribute('aria-label','Play or pause');
  [['tall','9:16','Reels, TikTok, Shorts'],['square','1:1','A feed post'],['wide','16:9','YouTube, a slide']].forEach(([k,n,w])=>{const b=sEl('button',REELS.shape===k?'on':'',n);b.type='button';b.title=w;b.setAttribute('aria-pressed',String(REELS.shape===k));b.onclick=()=>{REELS.shape=k;reelPaint()};shp.append(b)});ctl.append(play,snd,shp);left.append(ctl);grid.append(left);const nar=sEl('div'),mus=sEl('div');left.append(nar,mus);
  let fill=[];const P=REELS.P=reelPlayer(cv,r,{look:REELS.look,shape:REELS.shape,onTime:P=>{play.textContent=P.on?'❚❚':'▶';if(P.R)fill.forEach((f,i)=>{const s=P.R.shots[i];if(s)f.style.transform='scaleX('+Math.max(0,Math.min(1,(P.t-s.t0)/s.d))+')'})}});
  P.sound=reelSaved('sound','1')==='1';const line=()=>{segs.textContent='';fill=P.R.shots.map((s,i)=>{const b=sEl('button','rl-seg');b.type='button';b.style.flexGrow=s.d;b.setAttribute('aria-label','Line '+(i+1));const f=sEl('i');b.append(f);b.onclick=e=>{e.stopPropagation();P.seek(s.t0+.02)};segs.append(b);return f})};
  P.lines=line;P.sounds=()=>{snd.textContent=P.sound?'♪ Sound on':'♪ Sound off'};
  P.load().then(()=>{if(P.R){line();P.t=P.R.still(0);P.draw();fr.classList.add('on');reelNarrator(nar,r,P);reelMusic(mus,r,P);if(REELS.autoplay&&!stageReduced())toggle();REELS.autoplay=false}}).catch(e=>{fr.append(sEl('p','rl-bad','This browser can’t draw it: '+(e.message||e)))});
  const toggle=async()=>{if(P.on)return P.pause();if(P.reading)return;if(P.sound&&!P.voices){const tell=w=>{P.reading=w;if(P.told&&!P.dead)P.told()};play.textContent='…';try{P.voices=await reelVoices(r,(a,n)=>tell(`Reading line ${a} of ${n}…`));tell('')}catch(e){P.voices=[];tell('');toast('The narrator couldn’t read it: '+(e.message||e),{kind:'err',ms:8000})}if(P.dead)return;if(P.voices.length){P.t=0;await P.load();line()}}P.play()};play.onclick=toggle;cv.onclick=toggle;
  snd.onclick=()=>{const on=!P.sound;reelKeep('sound',on?'1':'0');snd.textContent=on?'♪ Sound on':'♪ Sound off';P.setSound(on)};
  /* the looks, each playing these very words */
  const right=sEl('div','rl-right'),wh=sEl('div','rl-wallh');wh.append(sEl('h3','rl-h3','Pick a look'),sEl('span','mut','Tap to see it. Tick the ones you want as videos.'));right.append(wh);const wall=sEl('div','rl-wall');right.append(wall);
  const LOOKS=reelLooks(),sty=sEl('div');LOOKS.forEach((l,i)=>{const c=sEl('div','rl-lk'+(l.id===REELS.look?' on':'')),b=sEl('button','rl-lk-b');b.type='button';b.title='Good for '+l.fits;const k=document.createElement('canvas');k.setAttribute('aria-hidden','true');b.append(k,sEl('span','',l.name));b.setAttribute('aria-pressed',String(l.id===REELS.look));c.append(b);
    const t=document.createElement('input');t.type='checkbox';t.checked=REELS.pick.has(l.id);t.setAttribute('aria-label','Make a video in '+l.name);const tl=sEl('label','rl-tick');tl.append(t,sEl('i'));c.append(tl);wall.append(c);
    t.onchange=()=>{t.checked?REELS.pick.add(l.id):REELS.pick.delete(l.id);makeWords()};
    const p=reelPlayer(k,r,{look:l.id,small:true,loop:true});REELS.wall.push(p);c._p=p;b.onmouseenter=()=>{if(!stageReduced())p.play()};b.onmouseleave=()=>{if(p.on){p.pause();if(p.R){p.t=p.R.still(1);p.draw()}}};
    b.onclick=()=>{REELS.pick.delete(REELS.look);REELS.pick.add(l.id);REELS.look=l.id;[...wall.children].forEach((x,j)=>{const on=x===c;x.classList.toggle('on',on);x.querySelector('button').setAttribute('aria-pressed',String(on));const q=x.querySelector('input');if(q)q.checked=REELS.pick.has(LOOKS[j].id)});REELS.styling=false;reelStyleBar(sty,r);P.look=l.id;P.track=null;const was=P.on;P.pause();P.t=0;P.load().then(()=>{line();if(P.music)P.music();if(was||!stageReduced())P.play()});makeWords()}});
  const add=sEl('div','rl-lk rl-lk-new'),ab=reelBtnEl('rl-lk-b','',()=>{REELS.styling=!REELS.styling;reelStyleBar(sty,r)});ab.append(sEl('i','','＋'),sEl('span','','Your own'));ab.title='A look of your own, from your words';add.append(ab);wall.append(add);right.append(sty);reelStyleBar(sty,r);
  // the small ones one after another, so the page is never held up by nine at once
  REELS.wallT=setTimeout(async()=>{for(const p of REELS.wall.slice()){if(p.dead)continue;try{await p.load();if(p.R){p.t=p.R.still(Math.min(1,p.R.shots.length-1));p.draw();p.cv.classList.add('on')}}catch(e){}await new Promise(r=>setTimeout(r,16))}},80);
  /* make them */
  const mk=sEl('div','rl-mk'),go=sEl('button','rl-main-b'),say=sEl('span','mut');go.type='button';const prog=sEl('div','rl-prog');prog.append(sEl('i'));
  const makeWords=()=>{const n=REELS.pick.size,b=REELS.busy[r.id];mk.classList.toggle('busy',!!b);go.disabled=!n&&!b;
    if(b){go.textContent='Stop';go.className='rl-ghost';prog.firstChild.style.width=Math.round((b.p||0)*100)+'%';say.textContent=reelBusyWords(b)}
    else{go.className='rl-main-b';go.textContent=n>1?'Make '+n+' videos':'Make the video';say.textContent=REELS.err[r.id]||REELS.cant||(REELS.smooth?(w=>w?`With music and sounds, read by ${w.by==='take'&&w.name==='Your voice'?'you':w.name||'the narrator'}.`:'With music and sounds. Nobody reads it aloud.')(reelWho(r)):'It’s recorded as it plays. Add ffmpeg in Settings → System for a smoother one.')}
    say.classList.toggle('bad',!b&&!!(REELS.err[r.id]||REELS.cant))};
  go.onclick=()=>{if(REELS.busy[r.id])return reelAct(r,'stop',{});if(REELS.cant)return placeSettings('system');reelAct(r,'film',{looks:reelLooks().map(l=>l.id).filter(l=>REELS.pick.has(l)),shape:REELS.shape})};mk.append(go,say,prog);right.append(mk);REELS.words=makeWords;makeWords();
  /* the lines, the post, the videos */
  const tabs=sEl('div','rl-tabs');[['lines','Lines'],['post','Post'],['videos','Videos'+(r.films.length?' '+r.films.length:'')]].forEach(([k,n])=>{const b=sEl('button',REELS.tab===k?'on':'',n);b.type='button';b.onclick=()=>{REELS.tab=k;[...tabs.children].forEach(x=>x.classList.toggle('on',x===b));part()};tabs.append(b)});const box=sEl('div','rl-part');right.append(tabs,box);grid.append(right);
  const part=()=>{box.textContent='';({lines:reelLines,post:reelPost,videos:reelVideos}[REELS.tab]||reelLines)(box,r,P)};part();
}
async function reelAct(r,act,b){
  REELS.err[r.id]='';try{const d=await apiJSON('/api/reels/'+encodeURIComponent(r.id)+'/'+act,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)});if(d.reel){REELS.busy[r.id]=d.reel.busy;const x=(REELS.list||[]).find(x=>x.id===r.id);if(x)x.busy=d.reel.busy}if(act==='write'&&!r.reel.shots.length)reelPaint();else if(REELS.words)REELS.words();return d}
  catch(e){REELS.err[r.id]=String(e.message||e);if(REELS.words)REELS.words();else toast(REELS.err[r.id])}
}
async function reelSave(r,patch,quiet){
  try{const d=await apiJSON('/api/reels/'+encodeURIComponent(r.id),{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(patch)});Object.assign(r,d.reel);if(!quiet)reelPaint();return true}catch(e){toast('That wasn’t saved: '+(e.message||e),{kind:'err'});return false}
}
function reelLines(box,r,P){
  const f=sEl('form','rl-chg'),i=document.createElement('input');i.type='text';i.placeholder=r.directed?innerWidth<600?'Make it funnier…':'Make the first line stronger, shorter, funnier, about the price…':'Ask Bento to write it properly, or change it in your words…';i.setAttribute('aria-label','Change it in your words');const b=sEl('button','rl-main-b sm',r.directed?'Change it':'Write it');b.type='submit';f.append(i,b);
  f.onsubmit=e=>{e.preventDefault();if(r.directed&&!i.value.trim()){i.focus();return}reelAct(r,'write',{ask:i.value.trim()})};box.append(f);
  if(!r.directed&&r.basis==='story')box.append(sEl('p','mut rl-note','This is a first cut of the answer, made at once. Write it has your AI turn it into a proper script.'));
  reelOpenings(box,r);(r.said||[]).slice(0,3).forEach(x=>box.append(sEl('p','mut rl-note',x[0].toUpperCase()+x.slice(1)+'.')));
  const L=sEl('ol','rl-lines');r.reel.shots.forEach((s,n)=>{const li=sEl('li','rl-line'),pic=sEl('button','rl-pic');pic.type='button';pic.title='Change what is shown';pic.setAttribute('aria-label','Change what line '+(n+1)+' shows');
    if(s.clip){const m=document.createElement('video');m.muted=true;m.preload='metadata';m.className='ph';m.src='/api/reels/'+encodeURIComponent(r.id)+'/pic/'+encodeURIComponent(s.clip)+'#t=0.5';pic.append(m)}else if(s.pic||s.thing){const m=document.createElement('img');m.alt='';m.src=s.pic?'/api/reels/'+encodeURIComponent(r.id)+'/pic/'+encodeURIComponent(s.pic):'/assets/reel/props/'+encodeURIComponent(s.thing)+'.webp';if(s.pic)m.className='ph';pic.append(m)}else pic.append(sEl('span','',reelSees(s)));
    pic.onclick=()=>reelPick(li,r,n,P);
    const t=document.createElement('textarea');t.rows=1;t.value=s.say;t.maxLength=150;t.setAttribute('aria-label','Line '+(n+1));const fit=()=>{t.style.height='auto';t.style.height=t.scrollHeight+'px'};t.oninput=fit;requestAnimationFrame(fit);t.onfocus=()=>{if(P&&P.R&&!P.on)P.seek(P.R.still(n))};
    t.onchange=()=>{const v=t.value.trim();if(v&&v!==s.say)reelSave(r,{shots:r.reel.shots.map((x,j)=>j===n?{...x,say:v,key:v.includes(x.key)?x.key:''}:x)})};t.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();t.blur()}};
    const key=sEl('div','rl-words');key.append(sEl('small','','Big:'));s.say.split(/\s+/).forEach((w,j)=>{const on=(' '+s.key+' ').includes(' '+w+' ')&&s.key;const q=sEl('button',on?'on':'',w);q.type='button';q.title='Make this the big word';q.onclick=()=>reelSave(r,{shots:r.reel.shots.map((x,k)=>k===n?{...x,key:w}:x)});key.append(q)});let own=null;if(reelWho(r)||s.voice){const vb=sEl('button','rl-lv'+(s.voice?' on':''),'🎙 '+(s.voice?(s.voice.by==='off'?'Silent':s.voice.name||'Another voice'):'Narrator'));vb.type='button';vb.title='Who says this line';vb.onclick=()=>reelLineVoice(li,r,n,P);if(s.voice)own=vb;else key.append(vb)}
    const mid=sEl('div','rl-mid');mid.append(t);if(own)mid.append(own);mid.append(key);const ops=sEl('div','rl-ops');[['↑','Move it up',n>0,()=>{const S=[...r.reel.shots];S.splice(n-1,0,S.splice(n,1)[0]);reelSave(r,{shots:S})}],['✕','Leave it out',r.reel.shots.length>2,()=>reelSave(r,{shots:r.reel.shots.filter((_,j)=>j!==n)})]].forEach(([g,w,ok,fn])=>{const q=sEl('button','',g);q.type='button';q.title=w;q.setAttribute('aria-label',w);q.disabled=!ok;q.onclick=fn;ops.append(q)});
    li.append(pic,mid,ops);L.append(li)});box.append(L);reelFacts(box,r);
  if(r.reel.shots.length<20){const a=sEl('button','rl-ghost','＋ Add a line');a.type='button';a.onclick=()=>reelSave(r,{shots:[...r.reel.shots,{say:'And one more thing.',key:'more'}]});box.append(a)}
}
/* the objects a line can show: a drawer under it, searched by word */
function reelPick(li,r,n,P){
  const was=li.querySelector('.rl-drawer');li.parentElement.querySelectorAll('.rl-drawer').forEach(x=>x.remove());if(was)return;const d=sEl('div','rl-drawer'),i=document.createElement('input'),g=sEl('div','rl-objs');i.type='search';i.placeholder='Find an object';i.setAttribute('aria-label','Find an object');const set=o=>reelSave(r,{shots:r.reel.shots.map((x,j)=>j===n?{say:x.say,key:x.key,...(x.voice?{voice:x.voice}:{}),...o}:x)});
  const draw=()=>{g.textContent='';const q=i.value.trim().toLowerCase();const none=sEl('button','rl-obj none','Words only');none.type='button';none.onclick=()=>set({});if(!q)g.append(none);Object.keys(REELS.things).filter(k=>!q||k.includes(q)).forEach(k=>{const b=sEl('button','rl-obj');b.type='button';b.title=k;b.setAttribute('aria-label',k);const m=document.createElement('img');m.loading='lazy';m.alt='';m.src='/assets/reel/props/'+encodeURIComponent(k)+'.webp';b.append(m);b.onclick=()=>set({thing:k});g.append(b)});if(!g.childElementCount)g.append(sEl('p','mut','No object by that name. Ask for it in words above and Bento looks for a free photograph.'))};
  // your own picture: made small here first, which also leaves where it was taken behind
  const f=document.createElement('input');f.type='file';f.accept='image/*';f.hidden=true;f.onchange=async()=>{const x=f.files[0];if(!x)return;mine.disabled=true;mine.textContent='Adding it…';try{const m=await createImageBitmap(x),k=Math.min(1,1600/Math.max(m.width,m.height)),c=document.createElement('canvas');c.width=Math.round(m.width*k);c.height=Math.round(m.height*k);c.getContext('2d').drawImage(m,0,0,c.width,c.height);const a=await apiJSON('/api/reels/'+encodeURIComponent(r.id)+'/pic',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({data:c.toDataURL('image/jpeg',.9).split(',')[1]})});await set({pic:a.name})}catch(e){toast('That picture couldn’t be added: '+(e.message||e),{kind:'err'});mine.disabled=false;mine.textContent='Use my own picture'}};
  const mine=sEl('button','rl-ghost','Use my own picture'),row=sEl('div','rl-own');mine.type='button';mine.onclick=()=>f.click();row.append(mine,f);
  const cf=document.createElement('input');cf.type='file';cf.accept='video/mp4,video/webm,video/quicktime';cf.hidden=true;const clip=reelBtnEl('rl-ghost','My own clip',()=>cf.click());cf.onchange=async()=>{const x=cf.files[0];if(!x)return;clip.disabled=true;clip.textContent='Adding it…';const name=await reelUpload(r,x);if(name)await set({clip:name});else{clip.disabled=false;clip.textContent='My own clip'}};row.append(clip,cf);
  if([...(REELS.makers||[]).flatMap(m=>m.makes),...(REELS.own||[]).map(o=>o.kind)].some(k=>k!=='music'))[['clip','Have a moving picture made'],['pic','Have a picture made']].forEach(([k,w])=>{if((REELS.makers||[]).some(m=>m.makes.includes(k))||(REELS.own||[]).some(o=>o.kind===k))row.append(reelBtnEl('rl-ghost',w,()=>{const was=d.querySelector('.rl-make-f');if(was)was.remove();if(!was||was.dataset.k!==k){reelMakeForm(d,r,k,n,P);d.querySelector('.rl-make-f').dataset.k=k;d.insertBefore(d.querySelector('.rl-make-f'),i)}}))});
  if(!REELS.photos){const w=sEl('button','rl-ghost','Look up photographs');w.type='button';w.onclick=async()=>{const c=await osPrompt('Look up free photographs',{message:'Wikimedia Commons asks for a web address or an email before it answers. It is sent to Wikimedia with each search, and to nobody else.',placeholder:'https://your-site.example',confirmText:'Switch on'});if(!c)return;try{await apiJSON('/api/stage/settings',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({contact:c})});REELS.photos=true;w.remove();toast('Photographs are looked up from now on. Ask for one in words above.',{kind:'ok'})}catch(e){toast('It wasn’t saved: '+(e.message||e),{kind:'err'})}};row.append(w)}
  i.oninput=draw;d.append(row,i,g);li.append(d);draw();if(!('ontouchstart' in window))i.focus();
}
function reelPost(box,r){
  const c=document.createElement('textarea');c.className='rl-cap';c.rows=7;c.value=r.reel.caption;c.placeholder='The words that go with it. Bento writes them when it writes the reel.';c.setAttribute('aria-label','Caption');c.onchange=()=>reelSave(r,{caption:c.value},true);
  const t=document.createElement('input');t.type='text';t.value=(r.reel.hashtags||[]).join(' ');t.placeholder='#hashtags';t.setAttribute('aria-label','Hashtags');t.onchange=()=>reelSave(r,{hashtags:t.value.split(/[\s,]+/).filter(Boolean)},true);
  const b=sEl('button','rl-main-b sm','Copy it all');b.type='button';b.onclick=async()=>{const s=[c.value.trim(),t.value.trim()].filter(Boolean).join('\n\n');try{await navigator.clipboard.writeText(s);toast('Copied. Paste it under your reel.',{kind:'ok'})}catch(e){c.select();document.execCommand('copy')}};box.append(c,t,b);
  const cr=[...new Set(r.reel.shots.map(s=>s.credit).filter(Boolean))];if(cr.length)box.append(sEl('p','mut rl-note','Photographs: '+cr.join('; ')));
}
function reelVideos(box,r){
  if(!r.films.length){box.append(sEl('p','mut rl-note','No videos yet. Tick the looks you like and press Make.'));return}
  const g=sEl('div','rl-films');r.films.slice().reverse().forEach(f=>{const u='/api/reels/'+encodeURIComponent(r.id)+'/film/'+encodeURIComponent(f.name),c=sEl('div','rl-film'),v=document.createElement('video');v.controls=true;v.playsInline=true;v.preload='none';v.poster='/api/reels/'+encodeURIComponent(r.id)+'/film/'+encodeURIComponent(f.cover);v.src=u;v.dataset.shape=f.shape;
    const w=sEl('div','rl-film-w');w.append(sEl('b','',(f.look_name||(reelLook(f.look)||{}).name||f.look)),sEl('small','',(f.old?'From before your last change · ':'')+f.mb+' MB'));const a=document.createElement('a');a.className='rl-main-b sm';a.href=u+'?save=1';a.setAttribute('download','');a.textContent='Save';const p=sEl('button','rl-ghost','To my phone');p.type='button';p.onclick=()=>reelSend(r,f,p);const row=sEl('div','rl-film-b');row.append(a,p);c.append(v,w,row);g.append(c)});box.append(g);
}
async function reelSend(r,f,btn){
  try{const d=await apiJSON('/api/phone/options?conversation_id=');const T=(d.targets||[]);if(!T.length)return toast('No phone is connected yet.',{label:'Connect one',go:()=>placeSettings('channels')});
    const old=btn.parentElement.querySelector('.rl-to');if(old)return old.remove();const m=sEl('div','rl-to');T.forEach(t=>{const b=sEl('button','',t.name+' · '+(t.channel==='telegram'?'Telegram':'WhatsApp'));b.type='button';b.disabled=!t.ready;if(t.why)b.title=t.why;b.onclick=async()=>{b.disabled=true;b.textContent='Sending…';try{const x=await apiJSON('/api/reels/'+encodeURIComponent(r.id)+'/send',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({channel:t.channel,to:t.to,film:f.name})});toast(x.message,{kind:x.ok?'ok':'err'})}catch(e){toast('It wasn’t sent: '+(e.message||e),{kind:'err'})}m.remove()};m.append(b)});btn.parentElement.append(m)}catch(e){toast('Your chats couldn’t be read: '+(e.message||e),{kind:'err'})}
}
/* written, filmed, or stopped: told by the server as it goes */
async function reelEvent(ev){
  if((ev.done||ev.error)&&ev.id&&typeof madeReels==='function')madeReels(ev.id);
  if(ev.styles){try{Object.assign(REELS,await apiJSON('/api/reels/kit'))}catch(e){}if(REELS.host&&REELS.host.isConnected&&REELS.host.classList.contains('rl')&&!REELS.P)reelPaint();return}
  if(ev.busy)REELS.busy[ev.id]=ev.busy;else delete REELS.busy[ev.id];if(ev.error)REELS.err[ev.id]=ev.error;else if(ev.done)REELS.err[ev.id]='';
  if(ev.open){REELS.cur=ev.id;REELS.tab='lines';if(stageAuto()&&(typeof stageMine!=='function'||stageMine(ev.conversation_id))){STAGE.tab='reels';if(!WM.wins.get('stage'))openApp('stage')}}
  if(!REELS.list&&!(REELS.host&&REELS.host.isConnected)&&!ev.open)return;
  if(ev.done||ev.error||ev.open){try{if(!REELS.list)await reelInfo();const had=(REELS.list||[]).find(x=>x.id===ev.id),films=had?had.films.length:0,d=await apiJSON('/api/reels/'+encodeURIComponent(ev.id));reelRow(d.reel);
      if(REELS.cur===ev.id){if(ev.done&&d.reel.films.length>films)REELS.tab='videos';if(ev.done&&had&&had.reel.look!==d.reel.reel.look||ev.open){REELS.look=d.reel.reel.look;REELS.pick=new Set([REELS.look])}}}catch(e){}
    if(ev.open)stagePaintIfOpen();if(REELS.host&&REELS.host.isConnected&&REELS.host.classList.contains('rl')){const f=document.activeElement,typing=f&&REELS.host.contains(f)&&/INPUT|TEXTAREA/.test(f.tagName)&&f.value!==f.defaultValue&&!ev.done;if(!typing&&(!REELS.cur||REELS.cur===ev.id))reelPaint()}
    else if(ev.done&&!ev.open)toast('Your reel is ready.',{label:'Watch it',go:()=>{REELS.tab='videos';reelOpen(ev.id)}});return}
  if(REELS.cur===ev.id&&REELS.words)REELS.words();
}
