/* ================= A BIG answer on the Stage =================
   Bento answers in words, then offers to show it. On a yes a place is made for that one question (big.py):
   directed, gathered, drawn by the AI, looked at and put right. This file is everything outside the picture:
   the offer under the answer, the waiting with the picture appearing, the frame it stands in, and the
   finished pictures for a machine that can't draw it live. The picture itself is assets/stage/engine.js in
   its own locked frame. Design: docs/design/the-stage.md. Story: docs/stage.md.

   Six rules:
   - The scene is code an AI wrote. It lives in a sandboxed frame with no network and is only listened to
     here: a message is read field by field, and only from the frame it was sent by.
   - The finished picture is on screen first. The live one replaces it when it's as good.
   - A machine that draws slowly shows the finished pictures, and says so with a way to try.
   - Ready means BIG: it takes the whole screen (`bigArrive`), with the chat one press away. Waiting doesn't.
   - A repaint of the Stage never restarts the picture (`bigHolds`).
   - Text nodes only: a question, a direction and a label are somebody's words.

   GUI, phone and SUI: this. TUI: `bento stage pictures`. State is `var`: chat and the Stage call in before
   this file has run. */
var BIGV=window.BIGV||{by:{},host:null,id:'',frame:null,shot:0,sig:'',slow:0,live:false,chat:false};
var BIG_LEVEL={light:['Light','The finished pictures. Works on anything.'],full:['Full','Live: move the camera with a finger or the mouse.'],cinematic:['Cinematic','Live, with the finest light while it moves. For a strong graphics card.']};

/* ---- this device's look ---- */
function bigDevice(){
  let d={};try{d=JSON.parse(localStorage.getItem('stage.device')||'{}')}catch(e){}
  if(!d.id)d={id:Math.random().toString(36).slice(2,12)+'x',level:'auto',t:{}};
  d.name=(typeof DEVICE!=='undefined'&&DEVICE&&DEVICE.label)||navigator.platform||'This device';return d;
}
function bigKeep(patch){
  const d={...bigDevice(),...patch};try{localStorage.setItem('stage.device',JSON.stringify(d))}catch(e){}
  fetch('/api/stage/settings',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({device:d})}).catch(()=>{});return d;
}
function bigCard(){                                    // is there a graphics card behind WebGL?
  if(BIGV.card!=null)return BIGV.card;let ok=false;
  try{const c=document.createElement('canvas'),g=c.getContext('webgl2');if(g){const x=g.getExtension('WEBGL_debug_renderer_info'),n=x?g.getParameter(x.UNMASKED_RENDERER_WEBGL):'';ok=!/swiftshader|llvmpipe|software|basic render/i.test(n);const l=g.getExtension('WEBGL_lose_context');if(l)l.loseContext()}}catch(e){}
  return BIGV.card=ok;
}
function bigLevel(){
  const d=bigDevice();if(d.level&&d.level!=='auto')return d.level;
  if((typeof liteScreen==='function'&&liteScreen())||!bigCard()||(d.t&&d.t.full>140))return 'light';
  return 'full';
}
function bigSettingsRows(){
  const d=bigDevice();
  return pRow('Pictures on this device',pSelect('s-stage-look',[['auto','Best for it']].concat(Object.entries(BIG_LEVEL).map(([k,v])=>[k,v[0]])),d.level||'auto'),
    {desc:'How a BIG answer is drawn here.',more:'Light shows the finished pictures. Full is live, so you can move round in it. Cinematic draws finer light while it moves and uses more power. All three show the same facts.',
     f:'3d look quality graphics card light full cinematic stage big picture performance battery'});
}

/* ---- the offer, under the answer ---- */
async function bigAct(id,act){
  const r=await fetch('/api/stage/big/'+encodeURIComponent(id)+'/'+act,{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});
  const d=await r.json().catch(()=>({}));if(!r.ok)throw new Error(d.error||r.status);bigNews(d.big);return d.big;
}
function bigOfferCard(p){
  const el=sEl('div','bigo');el.dataset.big=p.id;bigOfferPaint(el,p);return el;
}
function bigOfferPaint(el,p){
  el.textContent='';el.className='bigo '+p.state;if(p.state==='declined'){el.hidden=true;return}el.hidden=false;
  const press=(b,act)=>{b.onclick=async()=>{el.querySelectorAll('button').forEach(x=>x.disabled=true);try{await bigAct(p.id,act)}catch(e){toast('That didn\u2019t work: '+(e.message||e));bigOfferPaint(el,p)}}};
  if(p.state!=='offered'&&p.has_first){const im=document.createElement('img');im.alt='';im.src='/api/stage/big/'+p.id+'/still/wide/0?'+(p.tries||0)+(p.ready_at||'');im.className='bigo-pic';el.append(im)}
  const t=sEl('div','bigo-t'),acts=sEl('div','bigo-a');
  if(p.state==='offered'){
    t.append(sEl('b','','Would you like to see it?'),sEl('span','','Bento makes a place for this one question. It takes several minutes and more AI.'));
    const y=sEl('button','bigo-yes','Show me'),n=sEl('button','bigo-no','Not now');press(y,'start');press(n,'decline');acts.append(y,n);
  }else if(p.busy){
    const l=(p.lines||[])[(p.lines||[]).length-1];t.append(sEl('b','',p.words),sEl('span','bigo-line',l?l.text:''));
    const w=sEl('button','bigo-yes','Watch'),s=sEl('button','bigo-no','Stop');w.onclick=()=>stageOpen(p.conversation_id,p.answer_to,0);press(s,'stop');acts.append(w,s);
  }else if(p.state==='ready'){
    t.append(sEl('b','',p.point||p.question),sEl('span','','On the Stage'));const b=sEl('button','bigo-yes','Open it');b.onclick=()=>stageOpen(p.conversation_id,p.answer_to,0);acts.append(b);
  }else{
    t.append(sEl('b','',p.state==='stopped'?'It was stopped.':'It couldn\u2019t be drawn.'),sEl('span','',p.error||''));const b=sEl('button','bigo-yes','Try again');press(b,'start');acts.append(b);
  }
  el.append(t,acts);
}
/* a reopened chat: each offer after the reply to its question */
async function bigAttach(cid){
  if(!cid||typeof feed==='undefined'||!feed)return;
  let d;try{d=await apiJSON('/api/stage/big?conversation='+encodeURIComponent(cid))}catch(e){return}
  if(currentConv!==cid)return;(d.pictures||[]).forEach(p=>{BIGV.by[p.id]=p;bigPlace(p)});
}
function bigPlace(p){
  if(typeof feed==='undefined'||!feed||currentConv!==p.conversation_id||p.state==='declined')return;
  const had=feed.querySelector('.bigo[data-big="'+CSS.escape(p.id)+'"]');if(had){bigOfferPaint(had,p);return}
  const el=bigOfferCard(p),u=p.answer_to&&feed.querySelector('.msg.user[data-mid="'+CSS.escape(p.answer_to)+'"]');let host=u&&u.nextElementSibling;
  while(host&&!host.classList.contains('assistant')&&!host.classList.contains('user'))host=host.nextElementSibling;
  if(host&&host.classList.contains('assistant'))host.append(el);
  else if(u)u.after(el);
  else if(typeof curBody!=='undefined'&&curBody&&curBody.parentNode)curBody.parentNode.append(el);   // the answer is still being written: under it
  if(el.isConnected)scrollDown();   // the card came after the chat had gone to its end
}
/* news of one picture, wherever it stands */
function bigNews(p){
  if(!p||!p.id)return;const was=BIGV.by[p.id];BIGV.by[p.id]=p;bigPlace(p);
  document.querySelectorAll('.stage-chip').forEach(c=>{if(c.dataset.key===p.conversation_id+':'+(p.answer_to||''))c.remove()});   // the card says it all
  if(BIGV.id===p.id&&BIGV.host&&BIGV.host.isConnected){
    if(was&&was.state===p.state&&p.busy)bigMakingPaint(p);
    else if(was&&was.busy&&p.state==='ready'&&bigInFront()){bigArrive();BIGV.host=null;stagePaint()}   // they waited here: now it's BIG
    else bigFill(p);
  }
  if(was&&was.busy&&p.state==='ready'&&!(BIGV.id===p.id&&BIGV.host&&BIGV.host.isConnected))toast('Your picture is ready: '+(p.point||p.question),{label:'Open it',go:()=>stageOpen(p.conversation_id,p.answer_to,0)});
}
function bigEvent(ev){bigNews(ev.big)}

/* ---- on the Stage ---- */
function bigSig(){const c=STAGE.cur||{};return [c.cid,c.answer_to,STAGE.at,STAGE.tab,typeof stageChatWanted==='function'&&stageChatWanted(),(c.versions||[]).length,STAGE.scenes.length,!!STAGE.settings.big,typeof stageMusicOn==='function'&&stageMusicOn()].join('|')}
function bigHolds(body){return !!(BIGV.host&&body&&body.contains(BIGV.host)&&BIGV.sig===bigSig())}
/* a finished picture takes the whole screen; on a phone it has it already */
function bigReady(){const c=(STAGE.scenes||[])[STAGE.at];const p=c&&c.scene&&c.scene.kind==='big'&&BIGV.by[c.scene.big];return !!(p&&p.state==='ready')||!!(c&&c.scene&&c.scene.kind==='big'&&!p)}
function bigPhone(){return typeof phoneOn==='function'&&phoneOn()}
function bigIsFull(){const w=typeof WM!=='undefined'&&WM.wins.get('stage');return !!(w&&(w.fs||bigPhone())&&STAGE.tab==='now'&&bigReady())}
function bigArrive(){
  const w=WM.wins.get('stage');if(!w||w.fs||!bigReady()||bigPhone()||document.body.classList.contains('dev-mobile'))return;
  BIGV.chat=false;if(w.min&&typeof restoreWin==='function')restoreWin(w);toggleFullWin(w,true);   // its own ✕ says how to leave
}
function bigInFront(){const w=WM.wins.get('stage');return !!(w&&!w.min&&w.el.classList.contains('active'))}
function bigLeave(){
  if(bigPhone())return phoneBack();const w=WM.wins.get('stage');if(w&&w.fs){toggleFullWin(w);bigCtl(BIGV.host.querySelector('.bigv-ui'),BIGV.by[BIGV.id])}}
/* the chat beside it, put there and taken away without starting the picture again */
function bigChat(on){
  const h=BIGV.host,main=h&&h.isConnected&&h.closest('.st-main');if(!main)return false;const had=main.querySelector('.st-chat');
  if(on&&!had){const p=stageChatPanel();if(!p)return false;main.classList.add('with-chat');main.append(p)}else if(!on&&had){had.remove();main.classList.remove('with-chat')}
  BIGV.sig=bigSig();const p=BIGV.by[BIGV.id],ui=h.querySelector('.bigv-ui');if(p&&ui)bigCtl(ui,p);const b=document.querySelector('.st-chat-b');if(b)b.classList.toggle('on',on);return true;
}
function bigStop(){const w=typeof WM!=='undefined'&&WM.wins.get('stage');if(w)w.el.classList.remove('bigfull');BIGV.host=null;BIGV.frame=null;BIGV.id='';BIGV.live=false}
/* the whole room, for a scene of kind big. Called by stageNow. */
function bigNow(th,sc){
  bigStop();const h=BIGV.host=sEl('div','bigv');BIGV.id=sc.big;BIGV.sig=bigSig();BIGV.shot=0;BIGV.slow=0;th.classList.add('big');th.append(h);
  const p=BIGV.by[sc.big];if(p)bigFill(p);else h.append(sEl('div','bigv-wait','Opening\u2026'));
  apiJSON('/api/stage/big/'+encodeURIComponent(sc.big)).then(d=>{const q=BIGV.by[sc.big]=d.big;if(BIGV.host===h&&!(p&&p.state===q.state&&!q.busy))bigFill(q)}).catch(e=>{if(BIGV.host===h){h.textContent='';h.append(sEl('div','bigv-wait','This picture isn\u2019t here any more.'))}});
}
function bigFill(p){const h=BIGV.host;if(!h)return;h.textContent='';h.className='bigv '+p.state;BIGV.frame=null;BIGV.live=false;const w=WM.wins.get('stage');if(w)w.el.classList.toggle('bigfull',p.state==='ready');if(p.state==='ready')bigShow(h,p);else bigMaking(h,p)}
function bigTall(h){return h.clientWidth/Math.max(1,h.clientHeight)<.8}

/* being made: the question, what it's becoming, and the picture as soon as there is one */
function bigMaking(h,p){
  const pic=document.createElement('img');pic.className='bigv-first';pic.alt='';const w=sEl('div','bigv-make');
  w.append(sEl('div','bigv-q',p.question),sEl('p','bigv-world'),sEl('ol','bigv-lines'),sEl('div','bigv-acts'));h.append(pic,w);bigMakingPaint(p);
}
function bigMakingPaint(p){
  const h=BIGV.host,w=h&&h.querySelector('.bigv-make');if(!w)return bigFill(p);
  w.querySelector('.bigv-world').textContent=p.world||(p.busy?'Working out what it should be\u2026':'');
  const pic=h.querySelector('.bigv-first'),src=p.has_first?'/api/stage/big/'+p.id+'/still/'+(bigTall(h)?'tall':'wide')+'/0?n='+(p.lines||[]).filter(l=>/^Try /.test(l.text)).length:'';if(src&&!pic.src.endsWith(src)){pic.src=src;pic.classList.add('on')}
  const ol=w.querySelector('.bigv-lines'),ls=(p.lines||[]).slice(-6);ol.textContent='';ls.forEach((l,i)=>{const li=sEl('li',i===ls.length-1&&p.busy?'now':'',l.text);ol.append(li)});
  const a=w.querySelector('.bigv-acts');a.textContent='';
  if(p.busy){
    if(p.has_first){const on=h.classList.contains('peek'),k=sEl('button','bigv-b main',on?'Back to the words':'Look at it so far');k.onclick=()=>{h.classList.toggle('peek');bigMakingPaint(p)};a.append(k)}
    const b=sEl('button','bigv-b','Stop');b.onclick=()=>bigAct(p.id,'stop').catch(()=>{});a.append(b,sEl('span','','You can carry on with something else. It says when it\u2019s ready.'))}
  else{const b=sEl('button','bigv-b main',p.state==='offered'?'Show me':'Try again');b.onclick=()=>{b.disabled=true;bigAct(p.id,'start').catch(e=>{b.disabled=false;toast(String(e.message||e))})};a.append(b);if(p.error)a.append(sEl('span','',p.error))}
}

/* ready: the finished picture at once, then the live one over it */
function bigShow(h,p){
  const soft=document.createElement('img');soft.className='bigv-soft';soft.alt='';h.append(soft);   // a window of another shape gets the whole picture over a soft copy of itself, never a cut one
  const pic=document.createElement('img');pic.className='bigv-pic';pic.alt=(p.point||p.question)+'. '+(p.facts||[]).slice(0,12).map(f=>f.label+': '+f.value+(f.unit?' '+f.unit:'')).join('. ');h.append(pic);
  const ui=sEl('div','bigv-ui');h.append(ui);BIGV.ro&&BIGV.ro.disconnect();BIGV.ro=new ResizeObserver(()=>{const t=bigTall(h);if(BIGV.wasTall!==t){BIGV.wasTall=t;bigStill(p)}});BIGV.ro.observe(h);
  BIGV.wasTall=bigTall(h);bigStill(p);bigCtl(ui,p);
  if(bigLevel()!=='light')bigLive(h,p);
}
function bigStill(p){const h=BIGV.host,pic=h&&h.querySelector('.bigv-pic');if(pic){pic.src='/api/stage/big/'+p.id+'/still/'+(bigTall(h)?'tall':'wide')+'/'+BIGV.shot+'?'+(p.ready_at||'');h.querySelector('.bigv-soft').src=pic.src}}
function bigCtl(ui,p){
  ui.textContent='';
  if(!BIGV.live){                                        // the finished picture has no controls painted in it: these are they
    const c=sEl('div','bigv-ctl');if((p.shots||[]).length>1){const s=sEl('div','bigv-shots');p.shots.forEach((n,i)=>{const b=sEl('button',i===BIGV.shot?'on':'',n);b.setAttribute('aria-pressed',String(i===BIGV.shot));b.onclick=()=>{BIGV.shot=i;bigStill(p);bigCtl(ui,p)};s.append(b)});c.append(s)}
    if(p.next){const q=sEl('div','bigv-ask');q.append(sEl('span','',p.next));const b=sEl('button','','Ask');b.onclick=()=>bigAsk(p,p.next);q.append(b);c.append(q)}ui.append(c);
  }
  const top=sEl('div','bigv-top'),w=WM.wins.get('stage'),full=!!(w&&w.fs)||bigPhone();ui.append(top);
  if(full){const c=sEl('button','bigv-more'+(BIGV.chat?' on':''),'\u2726');c.setAttribute('aria-label','Chat about it');c.title='Chat about it';c.setAttribute('aria-pressed',String(!!BIGV.chat));c.onclick=()=>stageChatSet(!BIGV.chat,true);top.append(c)}
  const m=sEl('button','bigv-more bigv-dots','\u22ef');m.setAttribute('aria-label','About this picture');m.title='What it\u2019s made from, and how it\u2019s drawn here';m.onclick=()=>bigAbout(p);top.append(m);
  if(full){const x=sEl('button','bigv-more','\u2715');x.setAttribute('aria-label',bigPhone()?'Back':'Leave full screen');x.title=bigPhone()?'Back':'Leave full screen (Esc)';x.onclick=bigLeave;top.append(x)}
}
function bigLive(h,p){
  const f=document.createElement('iframe');f.className='bigv-frame';f.setAttribute('sandbox','allow-scripts');f.title=p.point||p.question;f.referrerPolicy='no-referrer';
  f.src='/api/stage/big/'+encodeURIComponent(p.id)+'/page?level='+bigLevel()+'&v='+encodeURIComponent(p.ready_at||'');h.insertBefore(f,h.querySelector('.bigv-ui'));BIGV.frame=f;BIGV.slow=0;
}
function bigUse(level){bigKeep({level,asked:true});const p=BIGV.by[BIGV.id];if(p&&BIGV.host)bigFill(p)}
addEventListener('message',e=>{
  const f=BIGV.frame,m=e.data;if(!f||e.source!==f.contentWindow||!m||typeof m!=='object'||m.big!==1)return;const p=BIGV.by[BIGV.id],h=BIGV.host;if(!p||!h)return;
  if(m.failed||(m.ready&&Array.isArray(m.errors)&&m.errors.length)){f.remove();BIGV.frame=null;BIGV.live=false;bigCtl(h.querySelector('.bigv-ui'),p);if(typeof pageReport==='function')pageReport('stage picture',String(m.failed||m.errors[0]).slice(0,200));return}
  if((m.painted||typeof m.pace==='number')&&!BIGV.live){BIGV.live=true;f.classList.add('on');bigCtl(h.querySelector('.bigv-ui'),p)}
  if(typeof m.pace==='number'&&isFinite(m.pace)){             // frames too slow to be a pleasure: the finished pictures are better
    BIGV.slow=m.pace>140?BIGV.slow+1:0;const d=bigDevice();if(BIGV.slow>=3&&(d.level||'auto')==='auto'){bigKeep({t:{...(d.t||{}),full:Math.round(m.pace),at:Math.floor(Date.now()/1000)}});f.remove();BIGV.frame=null;BIGV.live=false;bigCtl(h.querySelector('.bigv-ui'),p);
      toast('Drawing it live is slow here, so you see the finished pictures.',{label:'Live anyway',go:()=>bigUse('full')})}
  }
  if(typeof m.shot==='string'){const i=(p.shots||[]).indexOf(m.shot);if(i>=0){BIGV.shot=i;bigStill(p)}}
  if(typeof m.ask==='string'&&m.ask.trim())bigAsk(p,m.ask.trim().slice(0,300));
  if(typeof m.tap==='string'&&m.tap.trim())bigTap(p,m.tap.trim().slice(0,120));
});
/* the next question, pressed: it's asked in the chat this picture came from */
async function bigAsk(p,text){
  if(typeof openConv!=='function'||typeof send!=='function')return;const sw=WM.wins.get('stage');
  if(!WM.wins.get('chat'))openApp('chat');if(currentConv!==p.conversation_id)await openConv(p.conversation_id);
  if(typeof input!=='undefined'&&input){input.value=text;send()}
  if(sw&&typeof stageChatWanted==='function'&&stageChatWanted())focusWin(sw);
}
/* a label pressed: what is known about it, with where it came from */
function bigTap(p,label){
  const w=label.toLowerCase().split(/[^\p{L}\p{N}]+/u).filter(x=>x.length>2),hit=(p.facts||[]).filter(f=>{const t=(f.label+' '+f.value).toLowerCase();return w.some(x=>t.includes(x))}).slice(0,6);bigAbout(p,label,hit);
}
function bigAbout(p,label,hit){
  const h=BIGV.host;if(!h)return;const old=h.querySelector('.bigv-about');if(old){old.remove();if(!label)return}
  const s=sEl('div','bigv-about');s.setAttribute('role','dialog');s.setAttribute('aria-label',label||'About this picture');const x=sEl('button','bigv-x','\u2715');x.setAttribute('aria-label','Close');x.onclick=()=>s.remove();s.append(x,sEl('h3','',label||p.point||p.question));
  const link=u=>/^https:\/\//.test(u||''),facts=(rows)=>{const ul=sEl('ul','bigv-facts');rows.forEach(f=>{const li=sEl('li');li.append(sEl('b','',f.value+(f.unit?' '+f.unit:'')),sEl('span','',f.label+(f.sure==='estimated'?' \u00b7 estimated':f.sure==='guessed'?' \u00b7 a guess':'')));
    if(link(f.source)){const a=document.createElement('a');a.href=f.source;a.target='_blank';a.rel='noopener noreferrer';try{a.textContent=new URL(f.source).hostname.replace(/^www\./,'')}catch(e){a.textContent='Source'}li.append(a)}else if(f.source)li.append(sEl('small','',f.source));ul.append(li)});return ul};
  if(label){if(hit&&hit.length)s.append(facts(hit));const b=sEl('button','bigv-b main','Ask about it');b.onclick=()=>{s.remove();bigAsk(p,'Tell me more about '+label+'.')};s.append(b);h.append(s);x.focus({preventScroll:true});return}
  s.append(sEl('p','bigv-dim',p.question));if((p.said||[]).length){const ul=sEl('ul','bigv-facts');p.said.forEach(n=>{const li=sEl('li');li.append(sEl('b','',n[0]),sEl('span','',n[1]));ul.append(li)});s.append(ul)}
  if((p.facts||[]).length)s.append(sEl('h4','','What it shows'),facts(p.facts));
  if((p.sources||[]).length){s.append(sEl('h4','','What it\u2019s made from'));const ul=sEl('ul','bigv-facts');p.sources.forEach(q=>{const li=sEl('li');li.append(sEl('span','',q.credit||q.name));if(link(q.page)){const a=document.createElement('a');a.href=q.page;a.target='_blank';a.rel='noopener noreferrer';a.textContent='Open';li.append(a)}ul.append(li)});s.append(ul)}
  s.append(sEl('h4','','On this device'));const seg=sEl('div','bigv-seg'),d=bigDevice();[['auto','Best for it']].concat(Object.entries(BIG_LEVEL).map(([k,v])=>[k,v[0]])).forEach(([k,n])=>{const b=sEl('button',(d.level||'auto')===k?'on':'',n);b.onclick=()=>bigUse(k);seg.append(b)});s.append(seg);
  const again=sEl('button','bigv-b','Draw it again');again.onclick=()=>{s.remove();bigAct(p.id,'start').catch(e=>toast(String(e.message||e)))};s.append(again);
  if(p.seconds)s.append(sEl('p','bigv-dim','Made in '+Math.max(1,Math.round(p.seconds/60))+' minutes, '+p.tries+' tries.'));h.append(s);x.focus({preventScroll:true});
}

/* one of your missions as the thing it's building: the picture it has, or a new one */
async function bigMission(id){
  try{
    const d=await apiJSON('/api/stage/big'),mine=(d.pictures||[]).filter(p=>p.mission===id&&(p.state==='ready'||p.busy)).pop();
    if(mine){BIGV.by[mine.id]=mine;return stageOpen(mine.conversation_id,mine.answer_to,0)}
    if(typeof osConfirm==='function'&&!await osConfirm('Make a picture of this mission?','Bento draws where it stands as a place you can move round in. It takes several minutes and more AI. After that it follows the mission\u2019s own numbers.',{confirmText:'Make it'}))return;
    const r=await fetch('/api/stage/big',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({mission:id})}),q=await r.json();if(!r.ok)throw new Error(q.error||r.status);bigNews(q.big);stageOpen(q.big.conversation_id,q.big.answer_to,0);
  }catch(e){toast('That didn\u2019t work: '+(e.message||e))}
}
