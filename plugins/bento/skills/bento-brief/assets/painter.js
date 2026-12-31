/* ================= the Stage: an answer shown, not only written =================
   agentos/stage.py is the closed set and the record; this file draws it. While the agent
   answers it calls `show_scene`, the server files the scene with the chat and sends a
   `stage` event, and the Stage window plays it: a chart that draws itself, a world map
   that lights its places, numbers that count up, steps that follow each other. Each scene
   is read aloud when voice replies are on. Four rules:

   - Every word is text. Scenes carry other people's words (a page the agent read), so
     labels go in with textContent and SVG text nodes, never markup.
   - A scene opens the Stage only for the chat on THIS screen (Chat's open conversation,
     the Office's, the prompt bar's card), never for a turn somebody started elsewhere,
     and only while "Open by itself" is on (per browser, `stage.auto`).
   - Numbers say where they came from: the source, or "Illustrative, not data", is drawn
     on every scene that carries measurements.
   - The person may give the Stage to an app of their own (`stage.app`): the scene is
     posted into that app's frame as an `appstage` event and the Stage stays closed.

   The map is Natural Earth's 1:110m countries (public domain), fetched the first time a
   map is drawn (/assets/world-110m.json, 107 kB) and never in the bundle. */

var STAGE=window.STAGE||{
  cur:null,           // {cid, answer_to, question}
  scenes:[],          // [{id, seq, scene}]
  at:0,               // the scene on screen
  tab:'now',
  settings:{big:true,app:'',apps:[]},
  world:null, worldP:null,
  playing:false, held:0,     // a person stepping back holds the live scene off for a while
  chips:{},           // cid:answer_to -> chip element in Chat
  lib:null,
};
window.STAGE=STAGE;
var STAGE_DOWN='#F43F5E',STAGE_UP='#34D399';
var STAGE_PAL=['var(--acc)','#F59E0B','#22D3EE','#F472B6','#34D399','#A78BFA','#F87171','#94A3B8'];

function stageAuto(){try{return localStorage.getItem('stage.auto')!=='0'}catch(e){return true}}
function stageSetAuto(on){try{localStorage.setItem('stage.auto',on?'1':'0')}catch(e){}}

function sEl(tag,cls,text){const e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=String(text);return e}
var SVGNS='http://www.w3.org/2000/svg';
/* How much a 960x500 drawing (or the map's own w x h) is shrunk where it is shown, so its
   text is drawn that much larger: the SVG keeps its shape, so the scale is the tighter of
   width and height. */
function stageK(svg,w,h){
  w=w||960;h=h||500;
  const b=svg.getBoundingClientRect();
  const s=Math.min((b.width||w)/w,(b.height||h)/h);
  return Math.max(1,Math.min(2.8,1/Math.max(.2,s)));
}
function sSvg(tag,attrs,text){const e=document.createElementNS(SVGNS,tag);
  for(const k in attrs||{})e.setAttribute(k,attrs[k]);if(text!=null)e.textContent=String(text);return e}
function stageReduced(){try{return matchMedia('(prefers-reduced-motion: reduce)').matches}catch(e){return false}}

/* ---------- which screen shows which chat ---------- */
function stageMine(cid){
  if(!cid)return false;
  if(STAGE.awaiting&&STAGE.awaiting.cid===cid)return true;     // a Go deeper from the Stage itself
  if(typeof STAGE_CHAT!=='undefined'&&STAGE_CHAT.cid===cid&&STAGE_CHAT.el&&STAGE_CHAT.el.isConnected)return true;   // asked in the Stage's chat
  if(typeof currentConv!=='undefined'&&currentConv===cid&&typeof WM!=='undefined'&&WM.wins.get('chat'))return true;
  if(typeof OFFICE_CHAT!=='undefined'&&OFFICE_CHAT&&OFFICE_CHAT.cid===cid)return true;
  if(typeof OMNI!=='undefined'&&OMNI&&OMNI.cid===cid)return true;
  if(typeof currentConv!=='undefined'&&currentConv===cid)return true;
  return false;
}

/* ---------- the live event ---------- */
function stageEvent(ev){
  if(ev.scene&&ev.scene.kind==='big')STAGE.held=0;
  const key=ev.conversation_id+':'+(ev.answer_to||'');
  const same=STAGE.cur&&STAGE.cur.cid===ev.conversation_id&&STAGE.cur.answer_to===(ev.answer_to||'');
  if(same){
    if(!STAGE.scenes.some(s=>s.id===ev.id))STAGE.scenes.push({id:ev.id,seq:ev.seq,scene:ev.scene});
    STAGE.scenes.sort((a,b)=>a.seq-b.seq);
  }
  if(!(ev.scene&&ev.scene.kind==='big'))stageChipUpdate(ev.conversation_id,ev.answer_to||'',ev.seq);     // its own card is there (24zm-big.js)
  const app=STAGE.settings.app;
  if(app){stageToApp(app,ev);return}
  if(!stageMine(ev.conversation_id)){if(same)stagePaintIfOpen();return}
  if(!same){
    let was=STAGE.awaiting&&STAGE.awaiting.cid===ev.conversation_id&&STAGE.cur?{answer_to:STAGE.cur.answer_to,seq:(STAGE.scenes[STAGE.at]||{}).seq||1}:null;
    // asked in the Stage's chat from inside a part: the new story is that part gone deeper (stage._asked_inside)
    const la=typeof STAGE_CHAT!=='undefined'&&STAGE_CHAT.cid===ev.conversation_id&&STAGE_CHAT.lastAt;
    if(!was&&la&&la.path.length&&la.answer_to!==(ev.answer_to||''))was={answer_to:la.answer_to,seq:la.seq,path:la.path,scene:la.scene};
    STAGE.awaiting=null;
    STAGE.cur={cid:ev.conversation_id,answer_to:ev.answer_to||'',question:'',parent:was,deeper:{},versions:[]};
    stageVersions(STAGE.cur);
    STAGE.scenes=[{id:ev.id,seq:ev.seq,scene:ev.scene}];STAGE.at=0;STAGE.tab='now';STAGE.held=0;
    stageQuestion();
  }
  const big=ev.scene&&ev.scene.kind==='big';if(big&&stageIsBeside())stageBesideClose(true);          // a finished picture takes the whole Stage
  const w=stageBody();
  if(!w&&!stageAuto()){return}
  // follow the story as it arrives, unless the person just stepped back to look
  if(Date.now()>STAGE.held)STAGE.at=STAGE.scenes.findIndex(s=>s.id===ev.id);
  if(STAGE.at<0)STAGE.at=STAGE.scenes.length-1;
  // while you're in the chat it was asked in, it stands beside it (24lb); else in its own window
  if(!w&&!big&&currentConv===ev.conversation_id&&stageBeside()){STAGE.tab='now';stagePaint()}
  else if(!w){openApp('stage');}
  else{STAGE.tab='now';stagePaint();}
  if(Date.now()>STAGE.held)stageSay(ev.scene);
}
/* A blueprint filling itself in (bpfill.py): the part that landed is redrawn where you are. */
function stageFill(ev){
  const hit=(STAGE.scenes||[]).find(s=>s.id===ev.id);
  if(!hit)return;
  const old=hit.scene;hit.scene=ev.scene;
  if(ev.models){stagePaintIfOpen();return}     // real models were found for its solids: the drawing is mounted again with them
  document.querySelectorAll('.bp-art').forEach(art=>{if(art._bp&&art._bp.sc===old)bpRefill(art._bp,ev.scene)});
}
function stagePaintIfOpen(){if(stageBody())stagePaint()}
function stageToApp(aid,ev){
  let frames=document.querySelectorAll('iframe[src^="/api/apps/'+aid+'/page"]');
  const post=()=>document.querySelectorAll('iframe[src^="/api/apps/'+aid+'/page"]').forEach(f=>{
    try{f.contentWindow.postMessage({agentos:'stage',scene:ev.scene,seq:ev.seq,story:(ev.conversation_id||'')+':'+(ev.answer_to||'')},'*')}catch(_){}});
  if(!frames.length&&stageMine(ev.conversation_id)&&stageAuto()){
    openApp('ua_'+aid);
    // the frame needs a moment to load its runtime before it can hear anything
    setTimeout(post,1500);return;
  }
  post();
}
async function stageQuestion(){
  const c=STAGE.cur;if(!c||!c.cid)return;
  try{const d=await apiJSON('/api/conversations/'+c.cid);
    const m=(d.messages||[]).find(x=>x.id===c.answer_to);
    if(m&&STAGE.cur===c){c.question=stageStrip(m.content||'');stagePaintIfOpen()}}catch(e){}
}
function stageStrip(t){t=String(t||'').trim();while(t.startsWith('[')){const i=t.indexOf(']');if(i<0)break;t=t.slice(i+1).trim()}
  // a Go deeper question reads as what it went deeper on, not the whole instruction
  const m=t.match(/^Go deeper on "([^"]+)"/);return m?'Deeper: '+m[1]:t}

/* ---------- voice: each scene's line, when voice replies are on ---------- */
function stageSay(sc){
  try{if(typeof VOICE==='undefined'||!VOICE.tts||typeof speakAs!=='function')return;
    const line=sc.say||sc.caption||sc.title;if(line)speakAs(typeof agentName==='function'?agentName():'agent',line)}catch(e){}
}

/* ---------- opening a story ---------- */
async function stageOpen(cid,answer_to,at,from){
  try{await stageFetch(cid,answer_to,at);
    if((from||stageIsBeside())&&!STAGE.scenes.some(s=>s.scene.kind==='big')&&stageBeside(from)){STAGE.tab='now';STAGE.held=Date.now()+15000;return stagePaint()}
    if(stageIsBeside())stageBesideClose(true);
    STAGE.tab='now';STAGE.held=Date.now()+15000;if(!WM.wins.get('stage'))openApp('stage');if(typeof bigArrive==='function')bigArrive();
    const w=WM.wins.get('stage');if(w){focusWin(w);stagePaint()}else openApp('stage');
  }catch(e){toast('could not open that story: '+(e.message||e))}
}

/* ---------- Chat: one chip per answer that has a story ---------- */
function stageChip(cid,answer_to,n){
  const el=sEl('div','handoff stage-chip');
  el.append(sEl('span','ho-what','▶ Shown on the Stage'),sEl('span','ho-note',n+' scene'+(n===1?'':'s')));
  const b=sEl('button','ho-go','Play');b.onclick=()=>stageOpen(cid,answer_to,0,b);el.append(b);
  el.dataset.key=cid+':'+answer_to;return el;
}
function stageChipUpdate(cid,answer_to,n){
  if(typeof feed==='undefined'||!feed||typeof currentConv==='undefined'||currentConv!==cid)return;
  const key=cid+':'+answer_to;
  let chip=feed.querySelector('.stage-chip[data-key="'+CSS.escape(key)+'"]');
  if(chip){chip.querySelector('.ho-note').textContent=n+' scene'+(n===1?'':'s');return}
  chip=stageChip(cid,answer_to,n);
  if(typeof curBody!=='undefined'&&curBody&&curBody.parentNode)curBody.parentNode.insertBefore(chip,curBody);
  else feed.appendChild(chip);
}
/* A reopened chat: each answer's chip goes after the reply to the message it answers. */
async function stageAttach(cid){
  if(!cid||typeof feed==='undefined'||!feed)return;
  let d;try{d=await apiJSON('/api/stage?conversation='+encodeURIComponent(cid))}catch(e){return}
  if(d.settings)STAGE.settings=d.settings;
  if(currentConv!==cid)return;
  (d.stories||[]).forEach(st=>{
    const key=cid+':'+st.answer_to;
    if(feed.querySelector('.stage-chip[data-key="'+CSS.escape(key)+'"]'))return;
    const u=st.answer_to&&feed.querySelector('.msg.user[data-mid="'+CSS.escape(st.answer_to)+'"]');
    let host=u&&u.nextElementSibling;
    while(host&&!host.classList.contains('assistant')&&!host.classList.contains('user'))host=host.nextElementSibling;
    /* A story whose question is not in this chat any more (wiped by /clear, or not loaded)
       gets no chip. It used to go at the END of the feed, so an old story sat under the
       newest answer: "Weather for Bangalore" below a question about the market. It is
       still in the Stage's library. */
    if(!u)return;
    if(st.scenes.every(s=>s.scene.kind==='big'))return;                 // its own card is there (24zm-big.js)
    const chip=stageChip(cid,st.answer_to,st.scenes.length);
    if(host&&host.classList.contains('assistant'))host.appendChild(chip);
    else u.after(chip);
  });
}

/* ---------- the window: a theater ---------- */
/* The Now tab is a dark, full-bleed room the story plays in: a moving field of light
   behind each scene (its hue from the kind of scene), one progress segment per scene,
   a big title, the drawing, and the narrator's line arriving word by word, like a
   subtitle. "Go deeper" on any scene asks for its own story, which plays here next and
   keeps a way back. Asked for as "the look and feel is really horrible, it needs a very
   good immersive experience", with background sound, pictures and videos. */
var STAGE_KIND={chart:'Chart',map:'Map',numbers:'Key numbers',timeline:'Timeline',steps:'How it works',
  table:'Table',image:'Picture',video:'Video',film:'Film',blueprint:'Blueprint',model:'3D model',big:'Picture'};
var STAGE_HUE={chart:255,map:200,numbers:280,timeline:170,steps:320,table:225,image:30,video:350,film:265,blueprint:205,model:32};
/* it isn't on any screen any more: nothing plays on */
function stageQuiet(){stageMusic(false,true);STAGE.playing=false;if(typeof bigStop==='function')bigStop();if(typeof reelStop==='function')reelStop()}
async function renderStage(body,w){
  body.classList.add('stage-body');
  if(w&&w.app&&!w.app.onClose)w.app.onClose=()=>{if(!stageIsBeside())stageQuiet()};
  if(stageIsBeside())stageBesideClose(true);                            // opened on its own: it comes along (24lb)
  if(!STAGE.lib)stageLoadLib();
  stagePaint(body);
}
async function stageLoadLib(){
  try{const d=await apiJSON('/api/stage/library');STAGE.lib=d;if(d.settings)STAGE.settings=d.settings;
    if(!STAGE.cur&&STAGE.tab==='now'&&(d.stories||[]).length){
      const s=d.stories[0];await stageFetch(s.conversation_id,s.answer_to,0);
    }
    stagePaintIfOpen();
  }catch(e){STAGE.lib={stories:[],boards:[],error:String(e.message||e)};stagePaintIfOpen()}
}
function stageBody(){if(typeof stageIsBeside==='function'&&stageIsBeside())return SBESIDE.el;const w=typeof WM!=='undefined'&&WM.wins.get('stage');         // a story saved as a page has neither
  return w&&w.el.querySelector('.wbody')}

function stagePaint(body){
  body=body||stageBody();if(!body)return;
  // a BIG picture goes on through a repaint that changes nothing about it: a frame that is moved starts again
  if(typeof bigHolds==='function'){if(bigHolds(body))return;bigStop()}
  // a reel plays on through one too (24zp-reels.js), and the room it is made in keeps what is being typed
  if(typeof reelHolds==='function'){if(reelHolds(body))return;reelStop()}
  // and so does the room an ordinary answer stands in (24zo-story.js): what lies over it is drawn again, never it
  const ways=STAGE.tab==='now'&&STAGE.cur&&STAGE.cur.paths&&typeof chatPathsPaint==='function';         // the whole chat as a tree (24zq-chatpaths.js)
  const sc=ways&&body.querySelector('.cpt'),top0=sc?sc.scrollTop:0;
  const keep=!ways&&typeof storyKeep==='function'?storyKeep(body):null;
  if(!keep){if(typeof storyDrop==='function')storyDrop();body.textContent=''}
  const top=sEl('div','st-top');
  const seg=sEl('div','seg st-tabs');
  [['now','Now'],['reels','Reels'],['library','Library'],['boards','Boards']].forEach(([id,label])=>{
    const b=sEl('button',STAGE.tab===id?'on':'',label);b.onclick=()=>{STAGE.tab=id;if(id==='library'||id==='boards')stageLoadLib();stagePaint()};seg.append(b)});
  top.append(seg);
  const sw=sEl('label','st-big');const cb=document.createElement('input');cb.type='checkbox';cb.checked=!!STAGE.settings.big;
  cb.onchange=()=>stageSettings({big:cb.checked});
  // on a phone the label is one word, so the whole bar fits one row
  sw.append(cb,sEl('span','stg-long','Answer BIG'),sEl('span','stg-short','BIG'));
  sw.title='On: when seeing it would tell you more, Bento offers to show it here. Off: only when you ask.';
  top.append(sw);
  const mu=sEl('button','st-icon'+(stageMusicOn()?' on':''),'♪');mu.append(sEl('span','stg-long',stageMusicOn()?' On':' Off'));
  mu.title='Background music, made on this screen. Tap to play or pause.';mu.setAttribute('aria-label','Background music');mu.setAttribute('aria-pressed',String(stageMusicOn()));
  mu.onclick=()=>{stageMusic(!stageMusicOn());stagePaint()};
  top.append(mu);
  // offered only where the browser can do it: an iPhone has no full screen for a page, and a
  // button that does nothing there reads as the Stage being broken
  if(document.fullscreenEnabled){
    const fs=sEl('button','st-icon','⛶');fs.title='Full screen';fs.setAttribute('aria-label','Full screen');
    fs.onclick=()=>{const t=body.closest('.win')||body;try{document.fullscreenElement?document.exitFullscreen():t.requestFullscreen()}catch(e){}};
    top.append(fs);
  }
  // the story's chat on the right (24w-stagechat.js), to ask more about what is on screen
  const talk=!ways&&STAGE.tab==='now'&&STAGE.cur&&STAGE.cur.cid&&typeof stageChatPanel==='function';
  if(talk){
    const on=stageChatWanted();
    const cb=sEl('button','st-icon st-chat-b'+(on?' on':''),'✦');cb.append(sEl('span','stg-long',' Chat'));
    cb.title=on?'Hide the chat':'Chat about this story';cb.setAttribute('aria-pressed',String(on));
    cb.onclick=()=>stageChatSet(!on,true);top.append(cb);
  }
  if(keep)body.querySelector('.st-top').replaceWith(top);else body.append(top);
  const w=WM.wins.get('stage');if(w&&typeof stageChatButton==='function')stageChatButton(w);
  if(keep){
    const at=keep.closest('.st-main'),had=at.querySelector('.st-chat'),on=talk&&stageChatWanted();
    // another answer's chat is another panel, so the one that stood here goes
    if(on){const p=stageChatPanel();if(p&&p!==had){if(had)had.remove();at.classList.add('with-chat');at.append(p)}}else if(had){had.remove();at.classList.remove('with-chat')}
    return stageNow(at,keep);
  }
  const main=sEl('div','st-main'+(STAGE.tab==='now'?' now':''));body.append(main);
  if(STAGE.tab==='reels')reelRoom(main);
  else if(STAGE.tab==='library')stageLibrary(main);
  else if(STAGE.tab==='boards')stageBoards(main);
  else if(ways){chatPathsPaint(main);const n=main.querySelector('.cpt');if(n)n.scrollTop=top0}
  else{
    stageNow(main);
    const p=talk&&stageChatWanted()?stageChatPanel():null;
    if(p){main.classList.add('with-chat');main.append(p)}
  }
}

function stageNow(main,keep){
  const th=keep||sEl('div','stg');if(keep)[...th.children].forEach(c=>{if(!c.classList.contains('sy-pics'))c.remove()});else main.append(th);
  if(typeof storyScene==='function')th.classList.add('sy');
  const bg=sEl('div','stg-bg');th.append(bg);
  if(!STAGE.cur||!STAGE.scenes.length){
    const e=sEl('div','stg-empty');
    e.append(sEl('div','stg-empty-h','Ask something worth seeing.'),
      sEl('p','','"Where are the hottest places on earth?", "how does El Niño work?" or "teach me to make a sourdough starter". The answer plays here as it is written: maps, charts, pictures, videos and the steps in between.'));
    th.append(e);if(STAGE.awaiting)th.append(stageWaiting());return;
  }
  const n=STAGE.scenes.length,cur=STAGE.scenes[STAGE.at],sc=cur.scene;
  th.style.setProperty('--hue',STAGE_HUE[sc.kind]||250);
  if(sc.kind==='big'&&typeof bigNow==='function'){
    bigNow(th,sc);const over=sEl('div','stg-over'),pa=STAGE.cur.parent;
    if(pa){const b=sEl('button','','\u2196 Back');b.onclick=()=>stageOpen(STAGE.cur.cid,pa.answer_to,(pa.seq||1)-1);over.append(b)}
    if(n>1){const a=sEl('button','','\u2039'),b=sEl('button','','\u203a');a.setAttribute('aria-label','Previous scene');b.setAttribute('aria-label','Next scene');a.disabled=STAGE.at===0;b.disabled=STAGE.at>=n-1;a.onclick=()=>stageGo(STAGE.at-1);b.onclick=()=>stageGo(STAGE.at+1);over.append(a,b)}
    if(over.childElementCount)th.append(over);return;
  }
  // the story as a reel: it fills the Stage, one line at a time (24zp-reels.js). A tap shows the pictures it was cut from
  if(!keep&&typeof reelNow==='function'&&reelNow(th))return;
  // one segment per scene, the current one filling while the story plays
  const prog=sEl('div','stg-prog');
  STAGE.scenes.forEach((s,i)=>{const b=sEl('button',i<STAGE.at?'done':i===STAGE.at?'on'+(STAGE.playing?' run':''):'');
    b.title=(i+1)+'. '+(s.scene.title||STAGE_KIND[s.scene.kind]);b.setAttribute('aria-label','scene '+(i+1));
    b.onclick=()=>stageGo(i);prog.append(b)});
  if(n>1)th.append(prog);
  const head=sEl('div','stg-head');
  if(STAGE.cur.parent){
    const up=sEl('button','stg-crumb','↖ Back to the story this came from');
    const pa=STAGE.cur.parent;
    // back up the tree: the parent blueprint opens at the part this went deeper on (24w-stagechat.js)
    if((pa.path||[]).length){up.textContent='↖ Back up to the part this came from'}
    up.onclick=()=>{if(typeof STAGE_CHAT!=='undefined'&&(pa.path||[]).length)STAGE_CHAT.want={scene:pa.scene,path:pa.path,until:Date.now()+5000};
      stageOpen(STAGE.cur.cid,pa.answer_to,(pa.seq||1)-1)};
    head.append(up);
  }
  if(STAGE.cur.question)head.append(sEl('div','stg-q',STAGE.cur.question));
  const vs=STAGE.cur.versions||[],vi=vs.indexOf(STAGE.cur.answer_to);
  if(vs.length>1&&vi>=0){
    const v=sEl('div','stg-ver');
    const a=sEl('button','','‹');a.title='The version before';a.disabled=vi===0;a.onclick=()=>stageOpen(STAGE.cur.cid,vs[vi-1],0);
    const b=sEl('button','','›');b.title='The version after';b.disabled=vi===vs.length-1;b.onclick=()=>stageOpen(STAGE.cur.cid,vs[vi+1],0);
    v.append(a,sEl('span','',`Version ${vi+1} of ${vs.length}`),b);head.append(v);
  }
  th.append(head);
  const box=sEl('div','stg-scene k-'+sc.kind);
  const room=typeof storyScene==='function'&&storyRoom(sc);     // its words are under the picture then
  if(!room){box.append(sEl('div','stg-kicker',`${STAGE.at+1} of ${n} · ${sc.kind==='steps'&&sc.ordered===false?'List':STAGE_KIND[sc.kind]||sc.kind}`));
  box.append(sEl('div','stg-title',sc.title||STAGE_KIND[sc.kind]))}
  const art=sEl('div','stg-art st-art'+(room?' flat':''));box.append(art);
  th.append(box);
  // the narrator's line is a subtitle over the bottom of the picture, as in a film
  const foot=sEl('div','stg-foot');
  if(sc.caption&&!room){const cap=sEl('div','stg-cap');
    // the narrator's line, word by word: CSS delays, no timers to leak
    sc.caption.split(/\s+/).forEach((w,i)=>{const sp=sEl('span','',w+' ');sp.style.animationDelay=(250+i*55)+'ms';cap.append(sp)});
    foot.append(cap)}
  if(room);else if(sc.illustrative)foot.append(sEl('div','st-src st-illus','Illustrative, not data'));
  else if(sc.source)foot.append(stageSource(sc.source));
  if(!room)box.append(foot);
  try{stageDraw(art,sc)}catch(e){art.append(sEl('p','mut','Could not draw this scene: '+(e.message||e)))}
  if(room&&!storyScene(th,cur,box)){const w=sEl('div','sy-words');box.append(w);storyWords(w,cur)}
  // the controls: a glass bar along the bottom
  const bar=sEl('div','stg-bar');
  // a map with one scene is walked place by place, so the arrows and Play say so (24zo-story.js)
  const walk=typeof storyStep==='function'&&room,places=walk&&storyStops()>1,go=d=>{if(!(walk&&storyStep(d)))stageGo(STAGE.at+d)};
  const prev=sEl('button','stg-b stg-prev','‹');prev.title=places?'The place before':'Previous scene';prev.setAttribute('aria-label',prev.title);prev.disabled=STAGE.at===0&&!(walk&&storyStep(-1,true));prev.onclick=()=>go(-1);
  const play=sEl('button','stg-b stg-play'+(places?' wide':''),STAGE.playing?'❚❚':'▶');play.title=STAGE.playing?'Pause':places?'Go to each place in turn':'Play the story';play.setAttribute('aria-label',play.title);if(places)play.append(sEl('span','stg-long',STAGE.playing?' Pause':' Show me round'));play.onclick=stagePlay;
  const next=sEl('button','stg-b stg-next','›');next.title=places?'The next place':'Next scene';next.setAttribute('aria-label',next.title);next.disabled=STAGE.at>=n-1&&!(walk&&storyStep(1,true));next.onclick=()=>go(1);
  if(n>1||places)bar.append(prev,play,next);else if(sc.kind==='film'||sc.kind==='video'||sc.kind==='model'||sc.kind==='blueprint'||sc.say)bar.append(play);
  if(!STAGE.cur.xray){
    const deep=sEl('button','stg-b stg-deep','⤵ ');deep.append(sEl('span','stg-long','Go deeper'),sEl('span','stg-short','Deeper'));
    deep.title='Ask for this scene as its own story';
    deep.onclick=()=>stageDeeper(cur.seq);bar.append(deep);
  }else{
    // an X-ray is read from the records, so it can be read again while a run is still going
    const re=sEl('button','stg-b','↻ ');re.append(sEl('span','stg-long','Read again'));re.title='Read the records again';
    re.onclick=()=>stageXray(STAGE.cur.xray,STAGE.cur.question);bar.append(re);
    if(STAGE.cur.xray.conversation&&typeof chatPathsOpen==='function'){const up=sEl('button','stg-b','');up.append(sEl('span','stg-long','The whole chat'),sEl('span','stg-short','Chat'));up.title='Every way this chat took, as a tree: go back, take another, compare';
      up.onclick=()=>chatPathsOpen(STAGE.cur.cid,null,STAGE.cur.xray.answer_to||'');bar.append(up)}
    if(STAGE.cur.xray.conversation||STAGE.cur.xray.run){const j=document.createElement('a');j.className='stg-b';
      j.textContent='⤓ JSON';j.title='Everything it did, as one file to read or hand to an AI';j.setAttribute('download','');
      j.href=STAGE.cur.xray.run?'/api/trace/run/'+encodeURIComponent(STAGE.cur.xray.run)
        :'/api/trace/conversation/'+encodeURIComponent(STAGE.cur.xray.conversation);bar.append(j)}
  }
  const kids=(STAGE.cur.deeper||{})[String(cur.seq)]||[];
  kids.forEach((a,i)=>{const k=sEl('button','stg-b stg-kid',kids.length>1?`Deeper story ${i+1} ›`:'The deeper story ›');
    k.onclick=()=>stageOpen(STAGE.cur.cid,a,0);bar.append(k)});
  const sp=sEl('span','stg-sp');bar.append(sp);
  const rb=typeof reelBtn==='function'?reelBtn():null;if(rb)bar.append(rb);
  const mk=typeof storyBigBtn==='function'?storyBigBtn():null;if(mk)bar.append(mk);
  if(STAGE.cur.cid||!STAGE.cur.xray){const more=sEl('button','stg-b stg-more-b','⋯');more.append(sEl('span','stg-long',' Keep or send'));more.type='button';more.title='Keep it, save it as a file, send it to your phone';
    more.setAttribute('aria-label',more.title);more.setAttribute('aria-haspopup','true');more.onclick=()=>stageMoreMenu(more);bar.append(more)}
  th.append(bar);
  if(STAGE.awaiting)th.append(stageWaiting());
  stageMusicMood(sc.kind);
}
/* What you can do with a story besides look at it. One list behind one button: four buttons in a row said nothing about
   which to press, and "Chat" stood there twice. */
function stageMoreMenu(btn){
  const host=btn.closest('.stg');if(!host)return;const was=host.querySelector('.stg-more');host.querySelectorAll('.st-keepbox').forEach(x=>x.remove());if(was)return;
  const c=STAGE.cur,box=sEl('div','st-keepbox stg-more'),row=(ic,label,sub,fn)=>{const b=sEl('button','stg-more-i');b.type='button';b.append(sEl('i','',ic),sEl('b','',label),sEl('span','',sub));b.onclick=fn;box.append(b)};
  if(!c.xray)row('★','Keep as a board','Ask it again every day if you like',()=>{box.remove();stageKeepMenu(btn)});
  if(!c.xray&&c.cid)row('⤓','Save as a file','PowerPoint, Word or PDF',()=>{const b=stageSaveMenu('conv='+encodeURIComponent(c.cid)+'&answer='+encodeURIComponent(c.answer_to||''));b.hidden=true;host.append(b);box.remove();b.onclick();b.remove()});
  if(!c.xray&&c.cid&&typeof phoneSend==='function')row('➤','Send to your phone','Telegram or WhatsApp',()=>{box.remove();phoneSend({cid:c.cid,what:'stage',answer_to:c.answer_to||''})});
  if(c.cid&&typeof openConv==='function')row('✦','Open in Chat','The whole conversation',()=>{openApp('chat');openConv(c.cid)});
  host.append(box);const f=box.querySelector('button');if(f)f.focus();
  const off=e=>{if(!box.isConnected||!box.contains(e.target)&&!btn.contains(e.target)||e.key==='Escape'){box.remove();removeEventListener('pointerdown',off,true);box.onkeydown=null}};addEventListener('pointerdown',off,true);box.onkeydown=e=>{if(e.key==='Escape'){e.stopPropagation();off(e);btn.focus()}};
}
/* The story as a file to keep or pass on (stagedoc.py): a deck, a document, a PDF. Plain links with
   `download`, so the browser saves them and a remote browser gets the file where the person is.
   `which` names the story: conv=…&answer=…, or sid=… for one of its scenes. */
var STAGE_FILES=[['pptx','PowerPoint','A slide for each scene'],['docx','Word','A document with each picture and its words'],['pdf','PDF','Pages ready to print or send']];
function stageSaveMenu(which,cls){
  const b=sEl('button',cls||'stg-b','⤓');b.append(sEl('span','stg-long',' Save as'));b.type='button';
  b.title='Save this story as a PowerPoint, a Word document or a PDF';b.setAttribute('aria-label','Save as');b.setAttribute('aria-haspopup','true');
  // the list is put in the Stage itself, as Keep's is: inside the bar it was cut off by the bar's own scrolling
  b.onclick=()=>{const host=b.closest('.stg')||b.closest('.st-main');if(!host)return;
    const old=host.querySelector('.st-savebox');if(old){old.remove();return}
    host.querySelectorAll('.st-keepbox').forEach(x=>x.remove());
    const box=sEl('div','st-keepbox st-savebox');box.append(sEl('div','st-keep-h','Save this story as'));
    STAGE_FILES.forEach(f=>{const a=document.createElement('a');a.className='stg-save-a';a.href='/api/stage/story/file?format='+f[0]+'&'+which;
      a.setAttribute('download','');a.append(sEl('b','',f[1]),sEl('span','',f[2]));
      a.onclick=()=>{box.remove();if(typeof toast==='function')toast('Making the '+f[1]+' file… it downloads in a moment')};box.append(a)});
    const no=sEl('button','endbtn','Cancel');no.onclick=()=>box.remove();box.append(no);host.append(box)};
  return b;
}
/* Every story a chat showed, outside the deeper ones, is a version of its Stage: asking
   "add Japan to the map" in the chat shows the story again with the change, and the one
   before stays one tap away. Asked for as "update the stage or add a new face to the same
   stage with the previous one there as well, like a new version". */
async function stageVersions(c){
  if(c.xray)return;
  try{const d=await apiJSON('/api/stage?conversation='+encodeURIComponent(c.cid));
    c.versions=(d.stories||[]).filter(s=>!s.parent).map(s=>s.answer_to);
    if(STAGE.cur===c&&c.versions.length>1)stagePaintIfOpen()}catch(e){}
}
function stageWaiting(){
  const w=sEl('div','stg-wait');w.append(sEl('i',''),sEl('span','','Going deeper…'));return w;
}
function stageSource(src){
  const d=sEl('div','st-src');
  if(/^https?:\/\//i.test(src)){const a=document.createElement('a');a.href=src;a.target='_blank';a.rel='noopener noreferrer';
    let host=src;try{host=new URL(src).host}catch(e){}a.textContent='Source: '+host;d.append(a)}
  else d.textContent='Source: '+src;
  return d;
}
async function stageFetch(cid,answer_to,at){
  const d=await apiJSON('/api/stage/story?conversation='+encodeURIComponent(cid)+'&answer_to='+encodeURIComponent(answer_to||''));
  STAGE.cur={cid,answer_to:answer_to||'',question:'',parent:d.parent||null,deeper:d.deeper||{},branches:d.branches||[],versions:[]};
  stageVersions(STAGE.cur);
  STAGE.scenes=d.scenes||[];STAGE.at=Math.max(0,Math.min(at||0,STAGE.scenes.length-1));
  stageQuestion();
}
function stageGo(i){if(i<0||i>=STAGE.scenes.length)return;STAGE.at=i;STAGE.held=Date.now()+20000;stagePaint();}
function stagePlay(){
  if(STAGE.playing){STAGE.playing=false;stagePaint();return}
  STAGE.playing=true;if(STAGE.at>=STAGE.scenes.length-1)STAGE.at=0;STAGE.held=Date.now()+600000;stagePaint();
  if(stageMusicOn())stageMusic(true);
  const step=()=>{
    if(!STAGE.playing)return;
    const sc=STAGE.scenes[STAGE.at]&&STAGE.scenes[STAGE.at].scene;if(!sc){STAGE.playing=false;stagePaint();return}
    const line=sc.say||sc.caption||sc.title||'';
    const after=()=>setTimeout(()=>{if(!STAGE.playing)return;
      if(STAGE.at>=STAGE.scenes.length-1){STAGE.playing=false;STAGE.held=0;stagePaint();return}
      STAGE.at++;stagePaint();step()},900);
    // a video plays at its own pace: the story waits on it rather than cutting it off
    const hold=typeof storyRoom==='function'&&storyRoom(sc)?storyWalk(STAGE.scenes[STAGE.at]):sc.kind==='video'?20000:sc.kind==='film'?stageFilmSeconds(sc)*1000:sc.kind==='blueprint'?bpTourMs(sc):sc.kind==='model'||((sc.kind==='chart'||sc.kind==='map')&&stageD3ok()&&!stageD3flat())?stageModelMs():0;
    if(typeof VOICE!=='undefined'&&VOICE.tts&&typeof speakAs==='function'&&line)speakAs(agentName(),line,()=>setTimeout(after,hold));
    else setTimeout(after,Math.max(4500,line.length*60)+hold);
  };
  step();
}
/* Go deeper: the scene becomes a question in its own chat, sent as the person's message,
   and the story that answers it plays here next with a way back up. */
async function stageDeeper(seq,part){
  const c=STAGE.cur;if(!c||c.xray)return;
  let d;
  try{const r=await fetch('/api/stage/deeper',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({conversation_id:c.cid,answer_to:c.answer_to,seq,part:part||''})});
    d=await r.json();if(!r.ok)throw new Error(d.error||r.status)}
  catch(e){toast('could not go deeper: '+(e.message||e));return}
  STAGE.awaiting={cid:c.cid,at:Date.now()};
  const sw=WM.wins.get('stage');
  if(typeof openConv==='function'&&typeof send==='function'){
    if(!WM.wins.get('chat'))openApp('chat');
    if(currentConv!==c.cid)await openConv(c.cid);
    if(typeof input!=='undefined'&&input){input.value=d.text;send()}
  }else if(typeof ws!=='undefined'&&ws&&ws.readyState===1){
    ws.send(JSON.stringify({type:'chat',text:d.text,conversation_id:c.cid,model:''}));
  }
  if(sw)focusWin(sw);
  stagePaint();
}
/* A turn that ended with no new story: say so, and stop waiting. */
function stageTurnEnd(cid){
  const a=STAGE.awaiting;if(!a||a.cid!==cid)return;
  setTimeout(()=>{if(STAGE.awaiting===a){STAGE.awaiting=null;stagePaintIfOpen();
    toast('The answer came back in words, without a new story. It is in the chat.')}},1500);
}
function stageKeepMenu(btn){
  const c=STAGE.cur;if(!c)return;
  const host=btn.closest('.stg')||btn.closest('.st-main');
  const old=host.querySelector('.st-keepbox');if(old){old.remove();return}
  const box=sEl('div','st-keepbox');
  box.append(sEl('div','st-keep-h','Keep this story'));
  const sel=document.createElement('select');
  [['','As it is'],['hour','Ask again every hour'],['day','Ask again every day'],['week','Ask again every week']]
    .forEach(([v,l])=>{const o=document.createElement('option');o.value=v;o.textContent=l;sel.append(o)});
  sel.value='day';
  const ok=sEl('button','endbtn pri','Keep');
  ok.onclick=async()=>{
    try{const r=await fetch('/api/stage/boards',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({conversation_id:c.cid,answer_to:c.answer_to,every:sel.value})});
      const d=await r.json();if(!r.ok)throw new Error(d.error||r.status);
      toast('kept: '+d.title+' · '+d.when);box.remove();STAGE.lib=null;
    }catch(e){toast('could not keep it: '+(e.message||e))}};
  const no=sEl('button','endbtn','Cancel');no.onclick=()=>box.remove();
  box.append(sel,sEl('p','mut','A refresh asks the same question again, looks the facts up afresh and shows the new story here.'),ok,no);
  host.append(box);
}
async function stageSettings(patch){
  try{const r=await fetch('/api/stage/settings',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(patch)});
    const d=await r.json();if(!r.ok)throw new Error(d.error||r.status);STAGE.settings=d;
    toast(patch.big!==undefined?('Answer BIG is '+(d.big?'on':'off')):('scenes are shown in '+(d.app?d.app_name:'the Stage')));
    stagePaintIfOpen();if(typeof refreshApp==='function')refreshApp('settings');
  }catch(e){toast('could not save: '+(e.message||e))}
}

/* ---------- the music: a soft score made on this screen ---------- */
/* No files and nothing fetched: a pad of detuned voices through a slowly opening filter
   and a little echo, moving through four chords, with a quiet bell now and then. The
   mood follows the scene (brighter for numbers, darker for a map at night). Off until the
   person turns it on (`stage.music`, per browser); a browser starts sound only after a
   tap, so a scene arriving on its own waits for one. It stops with the window. */
var STAGE_MU={ctx:null,master:null,voices:[],timer:0,chord:0,mood:''};
var STAGE_CHORDS=[[57,64,67,71,72],[53,60,64,67,69],[48,55,59,62,64],[55,62,66,69,71]];
function stageMusicOn(){try{return localStorage.getItem('stage.music')==='1'}catch(e){return false}}
function stageMusic(on,closing){
  try{if(!closing)localStorage.setItem('stage.music',on?'1':'0')}catch(e){}
  const M=STAGE_MU;
  if(!on){if(M.master&&M.ctx){M.master.gain.setTargetAtTime(0,M.ctx.currentTime,.4);
      clearInterval(M.timer);M.timer=0;setTimeout(()=>{if(!stageMusicOn()||closing){try{M.ctx.suspend()}catch(e){}}},1600)}return}
  try{
    if(!M.ctx){
      const C=window.AudioContext||window.webkitAudioContext;if(!C){toast('This browser cannot play sound.');return}
      M.ctx=new C();
      M.master=M.ctx.createGain();M.master.gain.value=0;
      const lp=M.ctx.createBiquadFilter();lp.type='lowpass';lp.frequency.value=900;lp.Q.value=.6;
      const lfo=M.ctx.createOscillator(),lg=M.ctx.createGain();lfo.frequency.value=.05;lg.gain.value=420;lfo.connect(lg);lg.connect(lp.frequency);lfo.start();
      const dl=M.ctx.createDelay(1),fb=M.ctx.createGain(),wet=M.ctx.createGain();dl.delayTime.value=.42;fb.gain.value=.33;wet.gain.value=.35;
      lp.connect(M.master);lp.connect(dl);dl.connect(fb);fb.connect(dl);dl.connect(wet);wet.connect(M.master);
      M.master.connect(M.ctx.destination);M.lp=lp;
      for(let i=0;i<5;i++){
        const g=M.ctx.createGain();g.gain.value=.05;g.connect(lp);
        const a=M.ctx.createOscillator(),b=M.ctx.createOscillator();a.type='sawtooth';b.type='triangle';b.detune.value=7;a.detune.value=-6;
        a.connect(g);b.connect(g);a.start();b.start();M.voices.push({a,b,g});
      }
    }
    M.ctx.resume();
    stageChord(true);
    clearInterval(M.timer);M.timer=setInterval(()=>{stageChord();if(Math.random()<.5)stageBell()},8000);
    M.master.gain.setTargetAtTime(.14,M.ctx.currentTime,1.2);
  }catch(e){}
}
function stageMidi(n){return 440*Math.pow(2,(n-69)/12)}
function stageChord(now){
  const M=STAGE_MU;if(!M.ctx)return;
  if(!now)M.chord=(M.chord+1)%STAGE_CHORDS.length;
  const lift=M.mood==='bright'?12:M.mood==='low'?-12:0;
  STAGE_CHORDS[M.chord].forEach((n,i)=>{const v=M.voices[i];if(!v)return;const f=stageMidi(n+(i===0?-12:0)+(i>2?lift:0));
    v.a.frequency.setTargetAtTime(f,M.ctx.currentTime,now?.01:1.6);v.b.frequency.setTargetAtTime(f,M.ctx.currentTime,now?.01:1.6)});
}
function stageBell(){
  const M=STAGE_MU;if(!M.ctx)return;
  const o=M.ctx.createOscillator(),g=M.ctx.createGain(),t=M.ctx.currentTime;
  const scale=[72,74,76,79,81,84];o.type='sine';o.frequency.value=stageMidi(scale[Math.floor(Math.random()*scale.length)]);
  g.gain.setValueAtTime(0,t);g.gain.linearRampToValueAtTime(.05,t+.02);g.gain.exponentialRampToValueAtTime(.0001,t+3.2);
  o.connect(g);g.connect(M.lp||M.master);o.start(t);o.stop(t+3.3);
}
function stageMusicMood(kind){
  const M=STAGE_MU;const m=kind==='numbers'||kind==='chart'||kind==='steps'?'bright':kind==='map'||kind==='video'?'low':'';
  if(m===M.mood)return;M.mood=m;if(M.ctx&&stageMusicOn())stageChord(true);
}

/* ---------- the library: every story you were shown ---------- */
function stageLibrary(main){
  const lib=STAGE.lib;
  if(!lib){main.append(sEl('p','mut','Reading…'));return}
  const st=lib.stories||[];
  if(!st.length){main.append(sEl('p','mut st-pad','Nothing yet. Every story an answer shows is kept here, with the chat it came from.'));return}
  const grid=sEl('div','st-grid');
  const KI={chart:'📈',map:'🗺',numbers:'#',timeline:'⟶',steps:'⇢',table:'▦',image:'🖼',video:'▶',big:'◉'};
  st.forEach(s=>{
    const c=sEl('button','st-tile');
    if(s.big){const im=document.createElement('img');im.className='bigo-pic';im.alt='';im.loading='lazy';im.src='/api/stage/big/'+encodeURIComponent(s.big)+'/still/wide/0';im.onerror=()=>im.remove();c.append(im)}
    c.append(sEl('div','st-tile-k',(s.kinds||[]).map(k=>KI[k]||'·').join(' ')),
      sEl('div','st-tile-q',s.question||s.chat||'(a story)'),
      sEl('div','st-tile-t',(s.titles||[]).slice(0,3).join(' · ')),
      sEl('div','st-tile-m',s.scenes+' scene'+(s.scenes===1?'':'s')+' · '+new Date(s.last_at*1000).toLocaleString(undefined,{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'})));
    c.onclick=()=>stageOpen(s.conversation_id,s.answer_to,0);
    grid.append(c)});
  main.append(grid);
}

/* ---------- boards: stories kept, some asking again on their own ---------- */
function stageBoards(main){
  const lib=STAGE.lib;
  if(!lib){main.append(sEl('p','mut','Reading…'));return}
  const bs=lib.boards||[];
  // where scenes are drawn: the Stage, or one of the person's own apps
  const where=sEl('div','st-where');
  where.append(sEl('span','','Show answers in'));
  const sel=document.createElement('select');
  const o0=document.createElement('option');o0.value='';o0.textContent='the Stage';sel.append(o0);
  (STAGE.settings.apps||[]).forEach(a=>{const o=document.createElement('option');o.value=a.id;o.textContent=a.name;sel.append(o)});
  sel.value=STAGE.settings.app||'';sel.onchange=()=>stageSettings({app:sel.value});
  const auto=sEl('label','');const ab=document.createElement('input');ab.type='checkbox';ab.checked=stageAuto();
  ab.onchange=()=>stageSetAuto(ab.checked);auto.append(ab,sEl('span','',' Open by itself on this screen'));
  where.append(sel,auto);
  main.append(where);
  if(STAGE.settings.app)main.append(sEl('p','mut st-pad','Your app receives each scene as an appstage event. App Studio can build one: ask it for "an app that draws my Stage".'));
  if(!bs.length){main.append(sEl('p','mut st-pad','No boards yet. ★ Keep a story on the Now tab to make one; it can ask its question again every hour, day or week.'));return}
  const list=sEl('div','st-boards');
  bs.forEach(b=>{
    const row=sEl('div','st-board');
    const info=sEl('div','st-board-i');
    info.append(sEl('div','st-board-t',b.title),
      sEl('div','mut',b.when+' · '+(b.last_run?'last '+new Date(b.last_run*1000).toLocaleString(undefined,{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'}):'not refreshed yet')
        +(b.last_status&&b.last_status!=='ok'?' · '+b.last_status:'')));
    info.onclick=()=>stageOpen(b.conversation_id,b.answer_to,0);
    const ev=document.createElement('select');
    [['','As it is'],['hour','Every hour'],['day','Every day'],['week','Every week']].forEach(([v,l])=>{const o=document.createElement('option');o.value=v;o.textContent=l;ev.append(o)});
    ev.value=b.every||'';
    ev.onchange=async()=>{try{const r=await fetch('/api/stage/boards',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({conversation_id:b.conversation_id,answer_to:b.answer_to,title:b.title,every:ev.value})});
      const d=await r.json();if(!r.ok)throw new Error(d.error||r.status);toast(d.title+': '+d.when);STAGE.lib=null;stageLoadLib()}catch(e){toast('could not save: '+(e.message||e))}};
    const now=sEl('button','endbtn',b.last_status==='refreshing'?'Refreshing…':'↻ Now');now.disabled=b.last_status==='refreshing'||!b.question;
    now.onclick=async()=>{now.disabled=true;now.textContent='Refreshing…';
      try{const r=await fetch('/api/stage/boards/'+b.id+'/refresh',{method:'POST'});const d=await r.json();if(!r.ok)throw new Error(d.error||r.status);
        toast('asking it again: the new story arrives here')}catch(e){toast('could not refresh: '+(e.message||e));now.disabled=false;now.textContent='↻ Now'}};
    const del=sEl('button','endbtn','Remove');del.onclick=async()=>{
      try{await fetch('/api/stage/boards/'+b.id,{method:'DELETE'});STAGE.lib=null;stageLoadLib()}catch(e){}};
    row.append(info,ev,now,del);list.append(row)});
  main.append(list);
}

/* ================= drawing ================= */
function stageDraw(art,sc){
  ({chart:stageChart,map:stageMap,numbers:stageNumbers,timeline:stageTimeline,steps:stageSteps,table:stageTable,
    image:stageImage,video:stageVideo,film:stageFilm,blueprint:stageBlueprint,model:stageModel}[sc.kind]||(()=>{}))(art,sc);
  if(stageReduced())art.classList.add('still');
}

/* Glow and gradients, shared by every drawing: defined once per SVG, by id. */
var STAGE_UID=0;
function stageDefs(svg,cols){
  const id='sg'+(++STAGE_UID),d=sSvg('defs');
  const f=sSvg('filter',{id:id+'-glow',x:'-50%',y:'-50%',width:'200%',height:'200%'});
  f.append(sSvg('feGaussianBlur',{stdDeviation:'4',result:'b'}));
  const m=sSvg('feMerge');m.append(sSvg('feMergeNode',{in:'b'}),sSvg('feMergeNode',{in:'SourceGraphic'}));f.append(m);d.append(f);
  (cols||[]).forEach((c,i)=>{
    const g=sSvg('linearGradient',{id:id+'-g'+i,x1:'0',y1:'0',x2:'0',y2:'1'});
    const a=sSvg('stop',{offset:'0'});a.style.stopColor=c;a.style.stopOpacity='.55';
    const b=sSvg('stop',{offset:'1'});b.style.stopColor=c;b.style.stopOpacity='0';g.append(a,b);d.append(g);
    const h=sSvg('linearGradient',{id:id+'-b'+i,x1:'0',y1:'0',x2:'0',y2:'1'});
    const p=sSvg('stop',{offset:'0'});p.style.stopColor=c;const q=sSvg('stop',{offset:'1'});q.style.stopColor=c;q.style.stopOpacity='.45';
    h.append(p,q);d.append(h);
  });
  svg.append(d);return id;
}

/* --- a picture, slowly moving (Ken Burns), with its credit --- */
function stageImage(art,sc){
  const fr=sEl('div','stg-pic');
  const img=document.createElement('img');
  img.alt=sc.alt||sc.title||'';img.decoding='async';img.referrerPolicy='no-referrer';
  img.src=sc.asset?'/api/assets/'+encodeURIComponent(sc.asset)+'/file':sc.url;
  // a picture host may refuse a first request (busy, or rate-limited): ask once more first
  let tries=0;
  img.onerror=()=>{if(tries++<1){setTimeout(()=>{img.src=img.src.split('#')[0]+'#retry'},1500);return}
    fr.textContent='';fr.classList.add('broken');
    fr.append(sEl('div','stg-pic-x','This picture could not be loaded.'));
    if(sc.url){const a=document.createElement('a');a.href=sc.url;a.target='_blank';a.rel='noopener noreferrer';a.textContent='Open it where it lives';fr.append(a)}};
  fr.append(img);
  if(sc.credit)fr.append(sEl('div','stg-credit',sc.credit));
  art.append(fr);
}
/* --- a YouTube video, played from youtube-nocookie.com. In the Telegram page (no
   frames there), its picture links to YouTube instead. --- */
function stageVideo(art,sc){
  const fr=sEl('div','stg-vid');
  if(window.STAGE_REPORT){
    const a=document.createElement('a');a.href='https://www.youtube.com/watch?v='+encodeURIComponent(sc.video)+(sc.start?'&t='+sc.start:'');
    a.target='_blank';a.rel='noopener noreferrer';a.className='stg-vid-link';
    const img=document.createElement('img');img.alt=sc.title||'video';img.referrerPolicy='no-referrer';
    img.src='https://i.ytimg.com/vi/'+encodeURIComponent(sc.video)+'/hqdefault.jpg';
    a.append(img,sEl('span','stg-vid-play','▶'));fr.append(a);art.append(fr);return;
  }
  const f=document.createElement('iframe');
  f.src='https://www.youtube-nocookie.com/embed/'+encodeURIComponent(sc.video)+'?rel=0&modestbranding=1&playsinline=1'+(sc.start?'&start='+sc.start:'');
  f.title=sc.title||'video';f.allow='encrypted-media; picture-in-picture; fullscreen';f.allowFullscreen=true;
  f.referrerPolicy='strict-origin-when-cross-origin';f.loading='lazy';
  fr.append(f);art.append(fr);
}

/* --- numbers that read as numbers --- */
function stageFmt(n,unit){
  if(n==null||!isFinite(n))return '';
  const a=Math.abs(n);
  const s=a>=1e9?(n/1e9).toFixed(1)+'B':a>=1e6?(n/1e6).toFixed(1)+'M':a>=1e4?(n/1e3).toFixed(0)+'k'
    :a>=100?Math.round(n).toLocaleString():a>=1?(+n.toFixed(2)).toString():(+n.toPrecision(2)).toString();
  const cur=/^[$€£₹¥]$/.test(unit||'');if(cur)return (n<0?'-':'')+unit+s.replace(/^-/,'');
  // a word is a word apart ("8 billion"); a symbol sits on the number ("56.7°C", "12%")
  return s+(unit?(/^[A-Za-z]{2}/.test(unit)?' ':'')+unit:'');
}
/* A move is read by its sign: when a set of values has both, a rise says "+" as a fall says "-". */
function stageSigned(vals){const v=(vals||[]).filter(x=>x!=null&&isFinite(x));return v.some(x=>x>0)&&v.some(x=>x<0)}
function stageFmtS(n,unit,signed){const s=stageFmt(n,unit);return signed&&n>0?'+'+s:s}
function stageTicks(lo,hi,n){
  if(lo===hi){lo-=1;hi+=1}
  const span=hi-lo,raw=span/Math.max(1,n),mag=Math.pow(10,Math.floor(Math.log10(raw)));
  const step=[1,2,2.5,5,10].map(f=>f*mag).find(s=>s>=raw)||raw;
  const t0=Math.floor(lo/step)*step,out=[];
  for(let t=t0;t<=hi+step*0.001;t+=step)out.push(+t.toFixed(10));
  return out;
}
/* "2015-07" reads as "Jul 15", a day as "3 Jul 15": short enough for its slot. */
function stageDateLabel(x){
  const m=String(x).match(/^(\d{4})(?:-(\d{1,2}))?(?:-(\d{1,2}))?/);if(!m)return String(x);
  if(!m[2])return m[1];
  const mon=new Date(Date.UTC(2000,+m[2]-1,1)).toLocaleString(undefined,{month:'short',timeZone:'UTC'});
  return (m[3]?(+m[3])+' ':'')+mon+' '+m[1].slice(2);
}
function stageDate(x){
  if(typeof x!=='string')return null;
  const m=x.match(/^(\d{4})(?:-(\d{1,2}))?(?:-(\d{1,2}))?(?:[T ](\d{1,2}):(\d{2}))?/);
  if(!m||x.length>25)return null;
  return Date.UTC(+m[1],(+m[2]||1)-1,+m[3]||1,+m[4]||0,+m[5]||0);
}

/* --- charts --- */
function stageChart(art,sc){
  if(stageD3(art,sc,mdlOfChart(sc),stageChart))return;
  const W=960,H=500,R=24;
  const svg=sSvg('svg',{viewBox:`0 0 ${W} ${H}`,class:'st-svg',role:'img','aria-label':sc.title||'chart'});
  art.append(svg);const K=stageK(svg);svg.style.setProperty('--k',K);
  // the margins make room for the text at the size it is drawn
  const T=Math.round(18*K)+8;let B=Math.round((sc.x_label?40:22)*K)+14;
  let L=72;
  const series=sc.series||[];
  if(sc.chart_type==='pie'){stagePie(svg,series[0],sc,W,H);return}
  const all=series.flatMap(s=>s.points);
  const xs=all.map(p=>p[0]);
  const isNum=xs.every(x=>typeof x==='number'), dates=!isNum&&xs.every(x=>stageDate(x)!=null);
  const cats=[];if(!isNum&&!dates)xs.forEach(x=>{if(!cats.includes(x))cats.push(x)});
  const xv=x=>isNum?x:dates?stageDate(x):cats.indexOf(x);
  // a long category name gets a second line rather than an ellipsis (a picture on a phone
  // has no hover to read the rest), and the bottom margin makes room for it
  // A name whose one word cannot fit its slot is drawn at an angle instead: cut, "Nasdaq"
  // became "Nasda q" (found with a market's ten indexes on a phone).
  const slotW=(W-72-R)/Math.max(1,cats.length)-6;
  const tilt=cats.length>0&&cats.some(c=>String(c).split(/\s+/).some(w=>w.length*7.2*K>slotW));
  const twoLines=!tilt&&cats.length>0&&cats.some(c=>String(c).length*7.2*K>slotW);
  if(twoLines)B+=Math.round(16*K);
  if(tilt)B+=Math.round(Math.min(18,Math.max(...cats.map(c=>String(c).length)))*7.2*K*0.62+8*K);
  const bar=sc.chart_type==='bar';
  let x0=Math.min(...all.map(p=>xv(p[0]))),x1=Math.max(...all.map(p=>xv(p[0])));
  if(bar||(!isNum&&!dates)){x0-=0.5;x1+=0.5}
  if(x0===x1){x0-=1;x1+=1}
  let ys=all.map(p=>p[1]).concat((sc.marks||[]).filter(m=>m.y!=null).map(m=>m.y));
  let y0=Math.min(...ys),y1=Math.max(...ys);
  if(bar||sc.chart_type==='area')y0=Math.min(0,y0);
  const pad=(y1-y0)*0.08||1;if(!(bar&&y0===0))y0-=pad;y1+=pad;
  const yt=stageTicks(y0,y1,5);y0=Math.min(y0,yt[0]);y1=Math.max(y1,yt[yt.length-1]);
  // a unit that is a word ("million") is said once, by the axis, not on every tick
  const wordUnit=/^[A-Za-z]{2}/.test(sc.unit||''),tu=wordUnit?'':sc.unit,ylab=sc.y_label||(wordUnit?sc.unit:'');
  L=Math.round(Math.max(...yt.map(t=>stageFmt(t,tu).length))*7.4*K+(ylab?24*K:0)+18);
  const fitText=(text,room)=>{const n=Math.floor(room/(7.2*K));return n>=String(text).length?String(text):n>=3?String(text).slice(0,n-1)+'…':''};
  const X=v=>L+(v-x0)/(x1-x0)*(W-L-R),Y=v=>T+(1-(v-y0)/(y1-y0))*(H-T-B);
  const g=sSvg('g',{class:'st-axis'});svg.append(g);
  yt.forEach(t=>{g.append(sSvg('line',{x1:L,x2:W-R,y1:Y(t),y2:Y(t),class:'st-grid'}));
    g.append(sSvg('text',{x:L-10,y:Y(t)+4*K,'text-anchor':'end'},stageFmt(t,tu)))});
  // x labels: at most eight, evenly picked
  let xl=[];
  if(isNum)xl=stageTicks(x0,x1,7).filter(t=>t>=x0&&t<=x1).map((t,_,a)=>[t,a.every(v=>Number.isInteger(v)&&v>1500&&v<2200)?String(t):stageFmt(t)]);
  else if(dates){const pts=[...new Set(xs)];const k=Math.ceil(pts.length/8);xl=pts.filter((_,i)=>i%k===0).map(x=>[stageDate(x),stageDateLabel(x)])}
  else{const k=Math.ceil(cats.length/10);xl=cats.map((c,i)=>[i,c]).filter((_,i)=>i%k===0)}
  // each name gets its slot and is cut to it, so neighbours never run into each other
  const room=xl.length>1?Math.abs(X(xl[1][0])-X(xl[0][0]))-6:W-L-R;
  xl.forEach(([v,label])=>{
    if(tilt){const s=String(label),ln=s.length>18?s.slice(0,17)+'…':s,ty=H-B+16*K;
      g.append(sSvg('text',{x:X(v),y:ty,'text-anchor':'end',transform:`rotate(-35 ${X(v)} ${ty})`},ln));return}
    const lines=twoLines?stageTwoLines(label,Math.floor(room/(7.2*K))):[fitText(label,room)];
    const t=sSvg('text',{x:X(v),y:H-B+18*K,'text-anchor':'middle'});
    lines.filter(Boolean).forEach((ln,i)=>t.append(sSvg('tspan',{x:X(v),dy:i?16*K:0},ln)));
    if(t.childNodes.length)g.append(t)});
  if(sc.x_label)g.append(sSvg('text',{x:(L+W-R)/2,y:H-6*K,'text-anchor':'middle',class:'st-axlabel'},sc.x_label));
  if(ylab)g.append(sSvg('text',{x:14*K,y:(T+H-B)/2,'text-anchor':'middle',class:'st-axlabel',transform:`rotate(-90 ${14*K} ${(T+H-B)/2})`},ylab));
  // marks: the lines the answer is about ("low IV under 12")
  (sc.marks||[]).forEach(m=>{
    if(m.y!=null){svg.append(sSvg('line',{x1:L,x2:W-R,y1:Y(m.y),y2:Y(m.y),class:'st-mark'}));
      svg.append(sSvg('text',{x:W-R-6,y:Y(m.y)-6,'text-anchor':'end',class:'st-marktext'},m.text||stageFmt(m.y,sc.unit)))}
    else if(m.x!=null){const v=xv(m.x);if(v==null||v<0&&!isNum)return;
      svg.append(sSvg('line',{x1:X(v),x2:X(v),y1:T,y2:H-B,class:'st-mark'}));
      svg.append(sSvg('text',{x:X(v)+6,y:T+14,class:'st-marktext'},m.text||''))}
  });
  const n=series.length;
  const signed=stageSigned(all.map(p=>p[1]));
  // one series that rises and falls (a market's day): rises green, falls red, as the map
  const tones=bar&&signed&&n===1;
  const gid=stageDefs(svg,series.map((_,si)=>STAGE_PAL[si%STAGE_PAL.length]).concat([STAGE_DOWN,STAGE_UP]));
  // one size for every value on the bars, the size the tightest one needs
  const barSlot=bar?(W-L-R)/((x1-x0)||1)*0.95/n:0;
  const valFs=bar?Math.min(...all.map(p=>{const need=stageFmtS(p[1],tu,signed).length*7.2*K;return need<=barSlot?1:need*0.75<=barSlot?0.75:0})):1;
  series.forEach((s,si)=>{
    const col=STAGE_PAL[si%STAGE_PAL.length];
    const pts=s.points.map(p=>[xv(p[0]),p[1]]).sort((a,b)=>a[0]-b[0]);
    if(bar){
      const slot=(W-L-R)/((x1-x0)||1),bw=Math.max(2,slot*0.7/n);
      pts.forEach((p,i)=>{const x=X(p[0])-slot*0.35+si*bw,y=Y(Math.max(0,p[1])),h=Math.abs(Y(p[1])-Y(0));
        const tone=tones?(p[1]<0?n:p[1]>0?n+1:si):si;
        const r=sSvg('rect',{x,y,width:bw-2,height:Math.max(1,h),rx:Math.min(8,(bw-2)/4),fill:`url(#${gid}-b${tone})`,class:'st-bar',style:`animation-delay:${i*40}ms`});
        r.append(sSvg('title',{},`${s.name?s.name+': ':''}${stageFmt(p[1],sc.unit)}`));svg.append(r);
        // the value over its bar only when it fits the bar's slot
        // every value is shown, smaller when its slot is tight, and a fall's under its bar
        const vt=stageFmtS(p[1],tu,signed),fs=valFs;
        if(fs){const vy=p[1]<0?Y(p[1])+15*K*fs:y-6*K;
          const t=sSvg('text',{x:x+(bw-2)/2,y:vy,'text-anchor':'middle',class:'st-val'},vt);
          if(fs<1)t.style.fontSize=`calc(${13*fs}px * var(--k,1))`;svg.append(t)}});
      return;
    }
    if(sc.chart_type==='scatter'){
      pts.forEach((p,i)=>svg.append(sSvg('circle',{cx:X(p[0]),cy:Y(p[1]),r:5,fill:col,class:'st-dot',style:`animation-delay:${Math.min(i,60)*15}ms`})));return}
    const d=pts.map((p,i)=>(i?'L':'M')+X(p[0]).toFixed(1)+' '+Y(p[1]).toFixed(1)).join('');
    // a line always stands on its own light: the area under it fades to nothing
    if(sc.chart_type==='area'||n<=2){
      const base=Y(Math.max(y0,Math.min(0,y1)));
      const a=d+`L${X(pts[pts.length-1][0]).toFixed(1)} ${base}L${X(pts[0][0]).toFixed(1)} ${base}Z`;
      svg.append(sSvg('path',{d:a,fill:`url(#${gid}-g${si})`,class:'st-area'}))}
    svg.append(sSvg('path',{d,stroke:col,class:'st-line',pathLength:1000,filter:`url(#${gid}-glow)`}));
    const last=pts[pts.length-1];
    svg.append(sSvg('circle',{cx:X(last[0]),cy:Y(last[1]),r:14,fill:col,class:'st-endglow'}));
    svg.append(sSvg('circle',{cx:X(last[0]),cy:Y(last[1]),r:5.5,fill:col,class:'st-end',filter:`url(#${gid}-glow)`}));
    svg.append(sSvg('text',{x:Math.min(X(last[0])+8,W-R-4),y:Y(last[1])-8,'text-anchor':X(last[0])>W-140?'end':'start',class:'st-val'},stageFmt(last[1],sc.unit)));
  });
  // a rising-and-falling single series is coloured by sign, so one swatch would mislead
  if(n>1||series[0]&&series[0].name&&!tones){
    const lg=sEl('div','st-legend');
    series.forEach((s,si)=>{const it=sEl('span','');const sw=sEl('i','');sw.style.background=STAGE_PAL[si%STAGE_PAL.length];it.append(sw,document.createTextNode(s.name||('series '+(si+1))));lg.append(it)});
    art.append(lg);
  }
}
function stagePie(svg,s,sc,W,H){
  const pts=(s&&s.points)||[];const tot=pts.reduce((a,p)=>a+p[1],0)||1;
  const cx=W/2-120,cy=H/2,r=190,ri=110;let a0=-Math.PI/2;
  pts.forEach((p,i)=>{
    const a1=a0+p[1]/tot*Math.PI*2,large=a1-a0>Math.PI?1:0,col=STAGE_PAL[i%STAGE_PAL.length];
    const pt=(a,rr)=>[cx+Math.cos(a)*rr,cy+Math.sin(a)*rr];
    const [ax,ay]=pt(a0,r),[bx,by]=pt(a1,r),[cx2,cy2]=pt(a1,ri),[dx,dy]=pt(a0,ri);
    const path=sSvg('path',{d:`M${ax} ${ay}A${r} ${r} 0 ${large} 1 ${bx} ${by}L${cx2} ${cy2}A${ri} ${ri} 0 ${large} 0 ${dx} ${dy}Z`,fill:col,class:'st-slice',style:`animation-delay:${i*90}ms`});
    path.append(sSvg('title',{},`${p[0]}: ${stageFmt(p[1],sc.unit)}`));svg.append(path);
    const ly=60+i*38;svg.append(sSvg('rect',{x:W/2+130,y:ly-14,width:18,height:18,rx:4,fill:col}));
    svg.append(sSvg('text',{x:W/2+158,y:ly,class:'st-pie-l'},`${String(p[0]).slice(0,26)}  ${stageFmt(p[1],sc.unit)} · ${Math.round(p[1]/tot*100)}%`));
    a0=a1;
  });
}

/* --- the map --- */
/* The map's lookup by every name a country goes by, built once. The Telegram report
   (stage.report_html) calls it on the copy it carries inline. */
function stageWorldIndex(d){
  const idx={};
  const al={usa:'USA',us:'USA',america:'USA','united states':'USA',uk:'GBR',britain:'GBR','great britain':'GBR',england:'GBR',
    russia:'RUS','south korea':'KOR',korea:'KOR','north korea':'PRK',uae:'ARE',iran:'IRN',syria:'SYR',vietnam:'VNM',
    laos:'LAO',bolivia:'BOL',venezuela:'VEN',tanzania:'TZA',congo:'COG',drc:'COD','dr congo':'COD','czech republic':'CZE',
    'ivory coast':'CIV',burma:'MMR',taiwan:'TWN',palestine:'PSE',holland:'NLD'};
  d.countries.forEach(c=>{[c.n,...(c.alt||[]),c.a3,c.a2].filter(Boolean).forEach(k=>idx[String(k).toLowerCase()]=c)});
  Object.entries(al).forEach(([k,a3])=>{const c=d.countries.find(x=>x.a3===a3);if(c&&!idx[k])idx[k]=c});
  // borders as the viewer's country draws them, where the map file has them (pov): India's own
  // boundary for a viewer in India
  const pv=d.pov&&d.pov[stagePov()];
  if(pv&&!d.povOn){d.povOn=true;d.countries.forEach(c=>{if(pv[c.a3])c.r=pv[c.a3]})}
  d.idx=idx;STAGE.world=d;return d;
}
/* Whose borders a map shows: the person's choice (localStorage stage.borders: a country code, or
   'default'), else where this screen is. A phone's picture is drawn on this machine, so it follows it. */
function stagePov(){
  try{const v=localStorage.getItem('stage.borders');if(v)return v==='default'?'':v.toUpperCase()}catch(e){}
  try{const tz=Intl.DateTimeFormat().resolvedOptions().timeZone||'';if(tz==='Asia/Kolkata'||tz==='Asia/Calcutta')return 'IN'}catch(e){}
  try{if(/-IN$/i.test(navigator.language||''))return 'IN'}catch(e){}
  return '';
}
async function stageWorld(){
  if(STAGE.world)return STAGE.world;
  if(!STAGE.worldP)STAGE.worldP=fetch('/assets/world-110m.json').then(r=>{if(!r.ok)throw new Error('the world map did not load ('+r.status+')');return r.json()})
    .then(d=>stageWorldIndex(d));
  return STAGE.worldP;
}
var STAGE_VIEW={world:[-180,-58,180,84],africa:[-20,-36,53,38],asia:[25,-12,150,60],europe:[-25,34,45,72],
  'north america':[-170,7,-50,75],'south america':[-85,-57,-32,14],oceania:[110,-50,180,5],'middle east':[25,10,65,42],india:[66,5,98,37]};
async function stageMap(art,sc){
  // the world first: awaiting it lets the scene finish laying out (the controls bar is added
  // after this returns), so the room measured below is the room the map really gets
  let world;
  try{world=await stageWorld()}catch(e){art.textContent='';art.append(sEl('p','mut',String(e.message||e)));return}
  // The drawing takes the shape of the room it really gets: the places' notes go in first and
  // the map has what they leave. A fixed 960x500 left the world a thin strip on a phone held
  // upright, and sized before the notes it came out a quarter of its box.
  let ol=null;const notes=(sc.points||[]).filter(p=>p.note);
  const nsigned=stageSigned((sc.points||[]).map(p=>p.value));
  if(notes.length){ol=sEl('ol','st-mapnotes');
    notes.forEach((p,i)=>{const li=sEl('li','');li.style.animationDelay=(600+i*160)+'ms';
      li.append(sEl('b','',(i+1)+' · '+(p.label||'')+(p.value!=null?' '+stageFmtS(p.value,sc.unit,nsigned):'')),sEl('span','',p.note));
      if(nsigned&&p.value)li.classList.add(p.value<0?'down':'up');ol.append(li)});
    art.append(ol)}
  if(stageD3(art,sc,mdlOfMap(sc,world),stageMap,ol)){
    const gone=(sc.regions||[]).filter(r=>!world.idx[String(r.country).toLowerCase()]).map(r=>r.country);
    if(gone.length)art.append(sEl('p','mut st-note','Not on this map: '+gone.join(', ')));return}
  const W=960,fw=art.clientWidth,fh=art.clientHeight-(ol?ol.offsetHeight+10:0);
  const H=fw>40&&fh>40?Math.round(Math.min(1400,Math.max(320,W*fh/fw))):500;
  const svg=sSvg('svg',{viewBox:`0 0 ${W} ${H}`,class:'st-svg st-mapsvg',role:'img','aria-label':sc.title||'map'});
  art.insertBefore(svg,ol);const K=stageK(svg,W,H);svg.style.setProperty('--k',K);
  // the box: the view named, else the places and countries shown, padded, else the world
  let box=STAGE_VIEW[sc.view]||null;
  const hits=(sc.regions||[]).map(r=>({r,c:world.idx[String(r.country).toLowerCase()]}));
  const lons=[],lats=[];
  (sc.points||[]).forEach(p=>{lons.push(p.lon);lats.push(p.lat)});
  hits.forEach(h=>{if(h.c)h.c.r.forEach(ring=>{for(let i=0;i<ring.length;i+=2){lons.push(ring[i]/10);lats.push(ring[i+1]/10)}})});
  if(!box){
    if(lons.length){
      let a=Math.min(...lons),b=Math.max(...lons),c=Math.min(...lats),d=Math.max(...lats);
      const pw=Math.max(12,(b-a)*0.15),ph=Math.max(8,(d-c)*0.15);
      box=[Math.max(-180,a-pw),Math.max(-60,c-ph),Math.min(180,b+pw),Math.min(85,d+ph)];
      if(box[2]-box[0]>230)box=STAGE_VIEW.world;
    }else box=STAGE_VIEW.world;
  }
  let [lo0,la0,lo1,la1]=box;const aspect=W/H;
  // an upright frame cannot show every longitude at a size anybody can read, so it keeps
  // the longitudes the places are in (never wider than the view asked for)
  if(aspect<1.6&&lons.length){
    const pw=Math.max(12,(Math.max(...lons)-Math.min(...lons))*0.12);
    const a=Math.max(lo0,Math.min(...lons)-pw),b=Math.min(lo1,Math.max(...lons)+pw);
    if(b-a>=20){lo0=a;lo1=b}
  }
  // keep the shape: widen the shorter side to the frame's aspect
  const midLat=(la0+la1)/2,kx=Math.cos(midLat*Math.PI/180)||1;
  let bw=(lo1-lo0)*kx,bh=la1-la0;
  if(bw/bh>aspect){const nh=bw/aspect;la0=midLat-nh/2;la1=midLat+nh/2}
  else{const nw=bh*aspect/kx,mid=(lo0+lo1)/2;lo0=mid-nw/2;lo1=mid+nw/2}
  const X=lon=>(lon-lo0)/(lo1-lo0)*W,Y=lat=>(la1-lat)/(la1-la0)*H;
  svg.append(sSvg('rect',{x:0,y:0,width:W,height:H,class:'st-sea'}));
  const mid=stageDefs(svg,['#F43F5E']);
  // the lines of latitude and longitude, faint, every 30 degrees
  const gr=sSvg('g',{class:'st-grat'});
  for(let lo=-180;lo<=180;lo+=30)gr.append(sSvg('line',{x1:X(lo),x2:X(lo),y1:0,y2:H}));
  for(let la=-60;la<=90;la+=30)gr.append(sSvg('line',{x1:0,x2:W,y1:Y(la),y2:Y(la)}));
  svg.append(gr);
  // shaded countries by value
  const vals=hits.map(h=>h.r.value).filter(v=>v!=null);
  const vmin=Math.min(...vals),vmax=Math.max(...vals);
  const shade=new Map();hits.forEach(h=>{if(h.c)shade.set(h.c.a3,h.r)});
  const land=sSvg('g',{class:'st-land'});svg.append(land);
  world.countries.forEach(c=>{
    const d=c.r.map(ring=>{let s='';for(let i=0;i<ring.length;i+=2)s+=(i?'L':'M')+X(ring[i]/10).toFixed(1)+' '+Y(ring[i+1]/10).toFixed(1);return s+'Z'}).join('');
    const p=sSvg('path',{d,class:'st-country'});
    const r=shade.get(c.a3);
    if(r){p.classList.add('on');
      const t=vals.length>1&&r.value!=null?(r.value-vmin)/((vmax-vmin)||1):1;
      p.style.setProperty('--t',(0.35+0.65*t).toFixed(2));
      p.append(sSvg('title',{},c.n+(r.value!=null?': '+stageFmt(r.value,sc.unit):'')+(r.label?' · '+r.label:'')))}
    else p.append(sSvg('title',{},c.n));
    land.append(p)});
  const missing=hits.filter(h=>!h.c).map(h=>h.r.country);
  // places: sized by value, labelled where the label fits
  const pts=(sc.points||[]).slice();
  const pv0=pts.map(p=>p.value).filter(v=>v!=null),signed=stageSigned(pv0);
  // with rises and falls, a pin is as big as the move: by raw value the biggest fall was the
  // smallest pin on the map
  const mag=v=>signed?Math.abs(v):v;
  const pv=pv0.map(mag),pmin=Math.min(...pv),pmax=Math.max(...pv);
  const taken=[];
  // every pin's dot is kept clear of labels, so a label never hides a place
  pts.forEach(p=>{const x=X(p.lon),y=Y(p.lat);taken.push([x-9,y-9,x+9,y+9])});
  const order=pts.map((p,i)=>[p,i]).sort((a,b)=>mag(b[0].value||0)-mag(a[0].value||0));
  // a few places in order are a journey: arcs join them, drawn one after another
  if(sc.route&&pts.length>=2&&pts.length<=12){
    const arcs=sSvg('g',{class:'st-arcs'});
    for(let i=1;i<pts.length;i++){const a=pts[i-1],b=pts[i],ax=X(a.lon),ay=Y(a.lat),bx=X(b.lon),by=Y(b.lat);
      const mx=(ax+bx)/2,my=(ay+by)/2-Math.hypot(bx-ax,by-ay)*.25;
      arcs.append(sSvg('path',{d:`M${ax} ${ay}Q${mx} ${my} ${bx} ${by}`,pathLength:100,style:`animation-delay:${400+i*250}ms`}))}
    svg.append(arcs);
  }
  const noted=pts.filter(p=>p.note);
  const fits=(lx,ly,lw,th)=>lx>=2&&lx+lw<=W-2&&ly>=2&&ly+th<=H-2
    &&!taken.some(b=>lx<b[2]&&lx+lw>b[0]&&ly<b[3]&&ly+th>b[1]);
  order.forEach(([p],rank)=>{
    const x=X(p.lon),y=Y(p.lat);if(x<-10||x>W+10||y<-10||y>H+10)return;
    const t=p.value!=null&&pv.length>1?(mag(p.value)-pmin)/((pmax-pmin)||1):0.5;
    const tone=signed&&p.value!=null?(p.value<0?' down':p.value>0?' up':''):'';
    const r=6+t*10,delay=Math.min(rank,30)*120;
    const g=sSvg('g',{class:'st-pin',style:`animation-delay:${delay}ms`});
    g.append(sSvg('circle',{cx:x,cy:y,r:r*1.9,class:'st-pulse'+tone}),sSvg('circle',{cx:x,cy:y,r,class:'st-pt'+tone,filter:`url(#${mid}-glow)`}));
    g.append(sSvg('title',{},(p.label||'')+(p.value!=null?': '+stageFmtS(p.value,sc.unit,signed):'')+(p.note?' · '+p.note:'')));
    // a place with a note is numbered, and its note is listed under the map: a picture has
    // no hover, and the note is what happened there
    const n=noted.indexOf(p);
    if(n>=0)g.append(sSvg('text',{x,y:y+4*K,'text-anchor':'middle',class:'st-pinno'},String(n+1)));
    svg.append(g);
    // the full name, then its first part ("Furnace Creek"), placed where it touches no
    // other label: right, left, above, below. A place with no room keeps its dot and title.
    const val=p.value!=null?' '+stageFmtS(p.value,sc.unit,signed):'';
    const names=[(p.label||'')+val];
    const short=String(p.label||'').split(',')[0].trim();
    if(short&&short!==p.label)names.push(short+val);
    const th=20*K;
    for(const label of names){
      if(!label.trim())continue;
      const tx=sSvg('text',{x:0,y:0,class:'st-tagtext',style:`animation-delay:${delay+200}ms`},label);
      svg.append(tx);
      let lw=label.length*7.4*K+10*K;try{const bb=tx.getBBox();if(bb.width)lw=bb.width+12*K}catch(e){}
      const cx=Math.max(2,Math.min(W-lw-2,x-lw/2));   // above and below slide to stay in the frame
      const spot=[[x+r+6,y-th/2],[x-r-6-lw,y-th/2],[cx,y-r-th-6],[cx,y+r+6]].find(([lx,ly])=>fits(lx,ly,lw,th));
      if(!spot){tx.remove();continue}
      const [lx,ly]=spot;taken.push([lx,ly,lx+lw,ly+th]);
      tx.setAttribute('x',lx+6*K);tx.setAttribute('y',ly+th*0.7);
      svg.insertBefore(sSvg('rect',{x:lx,y:ly,width:lw,height:th,rx:6*K,class:'st-tag',style:`animation-delay:${delay+200}ms`}),tx);
      break;
    }
  });
  if(missing.length)art.append(sEl('p','mut st-note','Not on this map: '+missing.join(', ')));
  if(vals.length>1){const lg=sEl('div','st-scale');lg.append(sEl('span','',stageFmt(vmin,sc.unit)),sEl('i',''),sEl('span','',stageFmt(vmax,sc.unit)));art.append(lg)}
}

/* --- numbers, timeline, steps, table --- */
/* A name on two lines at most, broken at a space, each line cut to n characters. */
function stageTwoLines(text,n){
  const s=String(text);if(n<3)return [];if(s.length<=n)return [s];
  let cut=s.lastIndexOf(' ',n);if(cut<=0)cut=n;
  const a=s.slice(0,cut).trim(),b=s.slice(cut).trim();
  return [a.length>n?a.slice(0,n-1)+'…':a,b.length>n?b.slice(0,n-1)+'…':b];
}
/* A value and its unit as people write them: "$2.6 billion", "10–15 years", "45%". */
function stageWithUnit(value,unit){
  const v=String(value),u=String(unit||'');if(!u)return v;
  const cur=u.match(/^([$€£₹¥])\s*(.*)$/);
  if(cur)return cur[1]+v+(cur[2]?' '+cur[2]:'');
  return /^[A-Za-z]/.test(u)?v+' '+u:v+u;
}
function stageNumbers(art,sc){
  const g=sEl('div','st-nums');
  sc.items.forEach((it,i)=>{
    const c=stageCard(it.open,'st-num');c.style.animationDelay=(i*120)+'ms';
    const v=sEl('div','st-num-v');c.append(v);
    const unit=it.unit||'';
    const m=String(it.value).match(/^(-?[\d,]*\.?\d+)(.*)$/);
    if(m&&!stageReduced()){
      const target=parseFloat(m[1].replace(/,/g,'')),rest=m[2],dec=(m[1].split('.')[1]||'').length,t0=performance.now()+i*120;
      const tick=now=>{const k=Math.min(1,Math.max(0,(now-t0)/900)),e=1-Math.pow(1-k,3);
        v.textContent=stageWithUnit((target*e).toLocaleString(undefined,{minimumFractionDigits:dec,maximumFractionDigits:dec})+rest,unit);
        if(k<1&&v.isConnected)requestAnimationFrame(tick)};
      requestAnimationFrame(tick);
    }else v.textContent=stageWithUnit(it.value,unit);
    c.append(sEl('div','st-num-l',it.label));
    if(it.delta){const d=sEl('div','st-num-d',it.delta);if(/^[-−▼↓]/.test(it.delta))d.classList.add('down');c.append(d)}
    if(it.note)c.append(sEl('div','st-num-n',it.note));
    g.append(c)});
  art.append(g);
}
function stageTimeline(art,sc){
  const t=sEl('div','st-tl'+(sc.events.length>7?' tall':''));
  sc.events.forEach((e,i)=>{const r=sEl('div','st-tl-e');r.style.animationDelay=(i*140)+'ms';
    r.append(sEl('div','st-tl-w',e.when),sEl('div','st-tl-dot'),sEl('div','st-tl-l',e.label));
    if(e.note)r.append(sEl('div','st-tl-n',e.note));t.append(r)});
  art.append(t);
}
function stageSteps(art,sc){
  const list=sc.ordered===false;   // things waiting, not a sequence: no numbers, no arrows
  const s=sEl('div','st-steps'+(list?' list':'')+(sc.items.length>4?' tall':''));
  sc.items.forEach((it,i)=>{
    if(i&&!list){const a=sEl('div','st-arrow','→');a.style.animationDelay=(i*260-130)+'ms';s.append(a)}
    const c=stageCard(it.open,'st-step');c.style.animationDelay=(i*260)+'ms';
    if(!list)c.append(sEl('div','st-step-n',String(i+1)));
    c.append(sEl('div','st-step-t',it.title));
    if(it.text)c.append(sEl('div','st-step-x',it.text));
    if(it.note)c.append(sEl('div','st-step-m',it.note));
    s.append(c)});
  art.append(s);
}
/* A card with a door (stage._OPEN: a Brief item or group) is a button that opens it; on
   the Telegram page, where there is no desktop to open, it stays a card. */
function stageCard(open,cls){
  if(!open||typeof openApp!=='function')return sEl('div',cls);
  const b=sEl('button',cls+' st-go');b.type='button';b.title='Open it in the Brief';
  b.onclick=()=>stageOpenRef(open);return b;
}
async function stageOpenRef(ref){
  const m=/^brief:(.+)$/.exec(ref||'');if(!m)return;
  if(typeof STAGE!=='undefined'&&STAGE.playing){STAGE.playing=false;if(typeof speechStop==='function')speechStop();stagePaintIfOpen()}
  openApp('brief');
  // the Brief paints after a fetch: wait for it, then show the item or the group
  for(let n=0;n<40;n++){
    const app=document.querySelector('[data-brief="today"]');
    if(app){
      if(/^(needs_you|decide|fyi|done)$/.test(m[1])){if(typeof briefJump==='function')briefJump(m[1]);return}
      let el=[...app.querySelectorAll('[data-item]')].find(x=>x.dataset.item===m[1]);
      // a phone shows one item at a time: turn the stack to this one
      const live=((typeof BRIEF==='object'&&BRIEF&&BRIEF.page&&BRIEF.page.items)||[])
        .filter(i=>i.state==='open'||i.state==='later'||i.state==='decided');
      const at=live.findIndex(i=>i.id===m[1]);
      if(!el&&at>=0){BRIEF.i=at;await renderBrief(app.parentElement);
        el=document.querySelector('[data-brief] [data-item="'+m[1]+'"]')}
      if(el){el.scrollIntoView({behavior:'smooth',block:'center'});el.classList.add('on');
        setTimeout(()=>el.classList.remove('on'),2400)}
      else toast('That one is already handled.');
      return}
    await new Promise(r=>setTimeout(r,100))}
}
function stageTable(art,sc){
  const wrap=sEl('div','st-tablewrap'),tb=document.createElement('table');tb.className='st-table';
  // a column of numbers is right-aligned, its heading with it
  const isN=v=>/^[-+]?[\d,.]+%?$/.test(String(v==null?'':v));
  const numCol=sc.columns.map((_,j)=>sc.rows.length>0&&sc.rows.every(r=>r[j]==null||r[j]===''||isN(r[j])));
  const hr=document.createElement('tr');sc.columns.forEach((c,j)=>hr.append(sEl('th',numCol[j]?'n':'',c)));
  const th=document.createElement('thead');th.append(hr);tb.append(th);
  const body=document.createElement('tbody');
  sc.rows.forEach((r,i)=>{const tr=document.createElement('tr');tr.style.animationDelay=Math.min(i,20)*40+'ms';
    sc.columns.forEach((_,j)=>{const td=sEl('td','',r[j]==null?'':r[j]);if(numCol[j]||isN(r[j]))td.className='n';tr.append(td)});body.append(tr)});
  tb.append(body);wrap.append(tb);art.append(wrap);
}

/* --- a film: a short 3D animation played from the agent's shot list ---
   The model picks each shot's subject and camera from a closed set (stage.FILM_*) and this
   builds and moves the scene with three.js (vendored, MIT, imported on first use, as the
   World does). Nothing the model wrote runs here. One small renderer per film, at most 30
   frames a second, none while the window is hidden, stopped the moment the drawing leaves
   the page. With no WebGL, under reduced motion, or on the Telegram page (no server to load
   three.js from), it is a storyboard: the shots as cards, which is also what a phone's
   picture shows. */
var STAGE_FILM_COL=[0x8b5cf6,0xf59e0b,0x22d3ee,0xf472b6,0x34d399,0xa78bfa,0xf87171,0x94a3b8];
var STAGE_FILM_GLYPH={city:'▦',tower:'▮',bars:'▥',rocket:'⬆',factory:'⌂',solar:'▤',road:'⇢',
  conveyor:'⇉',crowd:'⁂',globe:'◍'};
function stageFilmSeconds(sc){return (sc.shots||[]).reduce((t,s)=>t+(s.seconds||4),0)}
function stageFilmBoard(fr,sc){
  fr.classList.add('board');
  const row=sEl('div','film-board');
  (sc.shots||[]).forEach((sh,i)=>{
    const c=sEl('div','film-card');
    c.append(sEl('div','film-glyph',STAGE_FILM_GLYPH[sh.subject]||'◇'),
      sEl('div','film-n',`${i+1} · ${sh.seconds}s · ${sh.camera}`));
    if(sh.value!=null)c.append(sEl('div','film-v',stageWithUnit(stageFmt(sh.value),sh.unit)));
    if(sh.text)c.append(sEl('div','film-t',sh.text));
    row.append(c)});
  fr.append(row);
}
function stageFilmGL(){try{const c=document.createElement('canvas');return !!(c.getContext('webgl2')||c.getContext('webgl'))}catch(e){return false}}
async function stageFilm(art,sc){
  const fr=sEl('div','stg-film');art.append(fr);
  if(window.STAGE_REPORT||stageReduced()||!stageFilmGL()){stageFilmBoard(fr,sc);return}
  let T;
  try{T=(typeof WORLD!=='undefined'&&WORLD.T)||(typeof OF3!=='undefined'&&OF3.T)||await import('/assets/three.module.min.js')}
  catch(e){stageFilmBoard(fr,sc);return}
  if(!fr.isConnected)return;
  const cv=document.createElement('canvas');fr.append(cv);
  const labels=sEl('div','film-labels'),sub=sEl('div','film-sub'),val=sEl('div','film-val'),
        dots=sEl('div','film-dots'),again=sEl('button','film-again','↻ Play again');
  again.hidden=true;fr.append(labels,val,sub,dots,again);
  (sc.shots||[]).forEach(()=>dots.append(sEl('i','')));
  let R;
  try{R=new T.WebGLRenderer({canvas:cv,antialias:true,alpha:false,powerPreference:'low-power'})}
  catch(e){cv.remove();labels.remove();sub.remove();val.remove();dots.remove();again.remove();stageFilmBoard(fr,sc);return}
  R.setPixelRatio(Math.min(window.devicePixelRatio||1,1.5));
  const LOOK={day:{sky:0xcfe0f5,ground:0xf4f5f8,sun:1.25,amb:.9,fog:0xcfe0f5},
              dusk:{sky:0x6a4a7e,ground:0xe9d9e4,sun:1.05,amb:.8,fog:0x6a4a7e},
              night:{sky:0x0a1024,ground:0x232a44,sun:.45,amb:.45,fog:0x0a1024}}[sc.look||'day'];
  // the ground runs out past the fog, so no edge of the world is ever on screen
  const S=new T.Scene();S.background=new T.Color(LOOK.sky);S.fog=new T.Fog(LOOK.fog,45,110);
  const cam=new T.PerspectiveCamera(40,1,.1,400);
  S.add(new T.HemisphereLight(0xffffff,LOOK.ground,LOOK.amb));
  const sun=new T.DirectionalLight(0xffffff,LOOK.sun);sun.position.set(30,50,20);S.add(sun);
  const ground=new T.Mesh(new T.CircleGeometry(400,48),new T.MeshLambertMaterial({color:LOOK.ground}));
  ground.rotation.x=-Math.PI/2;S.add(ground);
  const night=sc.look==='night';
  const M=c=>new T.MeshLambertMaterial({color:c,emissive:night?c:0,emissiveIntensity:night?.25:0});
  const box=(w,h,d,c)=>{const m=new T.Mesh(new T.BoxGeometry(w,h,d),M(c));return m};
  const tree=(x,z)=>{const g=new T.Group();const t=new T.Mesh(new T.CylinderGeometry(.15,.15,.8,6),M(0x8d6e63));t.position.y=.4;
    const l=new T.Mesh(new T.ConeGeometry(.7,1.6,8),M(0x4caf50));l.position.y=1.5;g.add(t,l);g.position.set(x,0,z);return g};
  // a seeded random, so a film looks the same every time it is played
  let seed=7;const rnd=()=>(seed=(seed*16807)%2147483647)/2147483647;
  const H=Math.max(...(sc.shots||[]).flatMap(s=>(s.items||[]).map(i=>Math.abs(i.value))).concat([1]));
  /* each builder makes its subject in `g` and returns {tick(u), r (how far the camera
     stands), y (where it looks), tags: [[Object3D, text]]} — u runs 0→1 over the shot */
  const B={
    city(g){seed=11;const bs=[];for(let i=-3;i<=3;i++)for(let j=-3;j<=3;j++){if(rnd()<.18){g.add(tree(i*3.2,j*3.2));continue}
        const h=1+rnd()*8,b=box(2.2,h,2.2,[0xffffff,0xe8ecf4,0x3949ab][rnd()<.15?2:rnd()<.5?1:0]);b.position.set(i*3.2,h/2,j*3.2);g.add(b);bs.push([b,h])}
      return {r:30,y:2,tick:u=>bs.forEach(([b,h],k)=>{const e=Math.min(1,Math.max(0,u*1.6-k/bs.length*.6));b.scale.y=Math.max(.01,e);b.position.y=h*e/2})}},
    tower(g,sh){const b=box(3,1,3,0x3949ab);g.add(b);for(let i=0;i<8;i++){const a=i/8*Math.PI*2;g.add(tree(Math.cos(a)*7,Math.sin(a)*7))}
      const top=16;return {r:30,y:6,tick:u=>{const e=1-Math.pow(1-u,3);b.scale.y=Math.max(.01,top*e);b.position.y=top*e/2;
        if(sh.value!=null)val.textContent=stageWithUnit(stageFmt(sh.value*e),sh.unit)}}},
    bars(g,sh){const it=sh.items||[],n=it.length,w=2.2,tags=[];
      const bs=it.map((x,i)=>{const b=box(w,1,w,STAGE_FILM_COL[i%8]);b.position.x=(i-(n-1)/2)*(w+1.2);g.add(b);
        const t=new T.Object3D();g.add(t);tags.push([t,x.label+' '+stageWithUnit(stageFmt(x.value),sh.unit)]);return [b,t,Math.abs(x.value)/H*12]});
      return {r:Math.max(32,n*5.5),y:6,tags,tick:u=>bs.forEach(([b,t,h],k)=>{const e=Math.min(1,Math.max(0,u*1.5-k*.08));const v=1-Math.pow(1-e,3);
        b.scale.y=Math.max(.01,h*v);b.position.y=h*v/2;t.position.set(b.position.x,h*v+.8,0)})}},
    rocket(g){const pad=box(6,.6,6,0x9e9e9e);pad.position.y=.3;g.add(pad);
      const tw=box(.6,14,.6,0xd32f2f);tw.position.set(-2.4,7,0);g.add(tw);
      const r=new T.Group(),body=new T.Mesh(new T.CylinderGeometry(.8,.8,7,16),M(0xffffff)),nose=new T.Mesh(new T.ConeGeometry(.8,2,16),M(0x3949ab));
      body.position.y=3.5;nose.position.y=8;r.add(body,nose);
      for(let i=0;i<4;i++){const f=box(.12,1.6,1.2,0x3949ab);const a=i*Math.PI/2;f.position.set(Math.cos(a)*.85,.8,Math.sin(a)*.85);f.rotation.y=-a;r.add(f)}
      r.position.y=.6;g.add(r);const puffs=[];
      for(let i=0;i<26;i++){const p=new T.Mesh(new T.SphereGeometry(.7,8,6),new T.MeshLambertMaterial({color:0xf5f5f5,transparent:true,opacity:.85}));p.visible=false;g.add(p);puffs.push(p)}
      const out={r:30,y:6,tick:u=>{const lift=u<.2?0:Math.pow((u-.2)/.8,2)*26;r.position.y=.6+lift;out.y=6+lift*.8;
        puffs.forEach((p,k)=>{const age=(u*26-k);p.visible=u>.15&&age>0;const s=1+age*.25;p.scale.setScalar(s);
          p.position.set(Math.sin(k*1.7)*age*.4,Math.max(.5,r.position.y-(k%6)*1.2-1),Math.cos(k*2.3)*age*.4);p.material.opacity=Math.max(0,.85-age*.05)})}};
      return out},
    factory(g){const f=box(10,4,6,0xffffff);f.position.y=2;g.add(f);const st=box(10.1,.6,6.1,0x3949ab);st.position.y=3.2;g.add(st);
      const ch=[-3,0,3].map(x=>{const c=new T.Mesh(new T.CylinderGeometry(.5,.6,5,10),M(0xb0bec5));c.position.set(x,6.5,-1.5);g.add(c);return c});
      for(let i=-2;i<=2;i++){const p=box(1.6,.1,1,0x1a237e);p.position.set(i*1.9,4.1,1.5);p.rotation.x=-.3;g.add(p)}
      for(let i=0;i<6;i++)g.add(tree(-9+i*3.6,7));
      const puffs=[];ch.forEach(c=>{for(let i=0;i<6;i++){const p=new T.Mesh(new T.SphereGeometry(.6,8,6),new T.MeshLambertMaterial({color:0xeceff1,transparent:true,opacity:.7}));
        g.add(p);puffs.push([p,c,i/6])}});
      return {r:26,y:3,tick:u=>puffs.forEach(([p,c,o])=>{const k=(u*3+o)%1;p.position.set(c.position.x+k*1.5,9+k*6,c.position.z);p.scale.setScalar(.6+k*1.6);p.material.opacity=.75*(1-k)})}},
    solar(g){const ps=[];for(let r=-3;r<=3;r++)for(let c=-4;c<=4;c++){const p=box(2,.12,1.2,0x1a237e);p.position.set(c*2.4,.8,r*2.2);p.rotation.x=-.45;p.visible=false;g.add(p);ps.push(p)}
      return {r:28,y:0,tick:u=>ps.forEach((p,k)=>{p.visible=k/ps.length<u*1.3})}},
    road(g){const rd=box(60,.05,4,0x424242);rd.position.y=.03;g.add(rd);
      for(let i=-6;i<=6;i++){const m=box(1.5,.06,.15,0xffffff);m.position.set(i*4.5,.06,0);g.add(m)}
      for(let i=0;i<8;i++)g.add(tree(-24+i*7,5));
      const cars=[...Array(7)].map((_,k)=>{const c=box(1.8,.9,1,STAGE_FILM_COL[k%8]);c.position.set(0,.5,k%2?-1:1);g.add(c);return [c,k]});
      return {r:24,y:0,tick:u=>cars.forEach(([c,k])=>{const d=k%2?-1:1;c.position.x=((u*60*d+k*9)%60+60)%60-30})}},
    conveyor(g){const belt=box(30,.5,2.4,0x37474f);belt.position.y=1;g.add(belt);
      const items=[...Array(9)].map((_,k)=>{const b=box(1.2,1.2,1.2,[0xffb74d,0xa1887f,0xffffff][k%3]);b.position.y=1.85;g.add(b);return [b,k]});
      const mk=box(5,4,4,0x3949ab);mk.position.set(-15,2,0);g.add(mk);const tr=box(4,3,3,0xffffff);tr.position.set(15,1.5,0);g.add(tr);
      return {r:22,y:1,tick:u=>items.forEach(([b,k])=>{b.position.x=((u*30+k*3.4)%30)-15})}},
    crowd(g,sh){seed=5;const ppl=[];for(let i=0;i<120;i++){const a=rnd()*Math.PI*2,d=Math.sqrt(rnd())*12;
        const p=new T.Group(),b=new T.Mesh(new T.CylinderGeometry(.28,.34,1.1,8),M(STAGE_FILM_COL[i%8])),h=new T.Mesh(new T.SphereGeometry(.28,10,8),M(0xffcc80));
        b.position.y=.55;h.position.y=1.35;p.add(b,h);p.position.set(Math.cos(a)*d,0,Math.sin(a)*d);p.visible=false;g.add(p);ppl.push(p)}
      return {r:26,y:0,tick:u=>{ppl.forEach((p,k)=>{p.visible=k/ppl.length<u*1.2});
        if(sh.value!=null)val.textContent=stageWithUnit(stageFmt(Math.round(sh.value*Math.min(1,u*1.2))),sh.unit)}}},
    globe(g,sh){const R=7,e=new T.Mesh(new T.SphereGeometry(R,48,32),new T.MeshLambertMaterial({color:0x1e3a8a,emissive:0x0b1a4a,emissiveIntensity:.4}));
      e.position.y=R+1;g.add(e);const ring=new T.Mesh(new T.TorusGeometry(R+.2,.05,6,96),new T.MeshBasicMaterial({color:0x93c5fd}));ring.rotation.x=Math.PI/2;e.add(ring);
      const tags=[];(sh.points||[]).forEach((pt,i)=>{const la=pt.lat*Math.PI/180,lo=pt.lon*Math.PI/180;
        const m=new T.Mesh(new T.SphereGeometry(.28,10,8),new T.MeshBasicMaterial({color:STAGE_FILM_COL[(i+1)%8]}));
        m.position.set(R*Math.cos(la)*Math.sin(lo),R*Math.sin(la),R*Math.cos(la)*Math.cos(lo));e.add(m);if(pt.label)tags.push([m,pt.label])});
      return {r:24,y:R+1,tags,tick:u=>{e.rotation.y=-.6+u*1.6}}},
  };
  const shots=sc.shots||[];let i=-1,t0=0,cur=null,grp=null,stopped=false,last=0;
  const CAM={orbit:(u,r,y)=>[Math.cos(.6+u*1.1)*r,y+r*.45,Math.sin(.6+u*1.1)*r],
    push:(u,r,y)=>{const d=r*(1.35-u*.55);return [d*.62,y+d*.4,d*.78]},
    rise:(u,r,y)=>[r*.7,y+.5+u*r*.9,r*.7],
    fly:(u,r,y)=>[-r*.7+u*r*1.4,y+r*.35,r*.85],
    top:(u,r,y)=>[r*.5*(1-u),y+r*(.6+u*.7),r*.8*(1-u)+.01]};
  const show=k=>{
    if(grp){S.remove(grp);grp.traverse(o=>{if(o.geometry)o.geometry.dispose();if(o.material)o.material.dispose()})}
    i=k;const sh=shots[k];grp=new T.Group();S.add(grp);val.textContent='';labels.textContent='';
    cur=(B[sh.subject]||B.city)(grp,sh)||{r:28,y:2,tick:()=>{}};
    (cur.tags||[]).forEach(t=>{t.el=sEl('span','',t[1]);labels.append(t.el)});
    if(sh.value!=null&&!['tower','crowd'].includes(sh.subject))val.textContent=stageWithUnit(stageFmt(sh.value),sh.unit);
    sub.textContent='';(sh.text||'').split(/\s+/).filter(Boolean).forEach((w,j)=>{const s=sEl('span','',w+' ');s.style.animationDelay=(150+j*60)+'ms';sub.append(s)});
    [...dots.children].forEach((d,j)=>d.className=j<k?'done':j===k?'on':'');
    t0=performance.now();
  };
  const size=()=>{const w=fr.clientWidth||640,h=fr.clientHeight||360;R.setSize(w,h,false);cam.aspect=w/h;cam.updateProjectionMatrix()};
  const v=new T.Vector3();
  const frame=now=>{
    if(stopped)return;
    if(!fr.isConnected){stopped=true;R.dispose();if(grp)grp.traverse(o=>{if(o.geometry)o.geometry.dispose()});return}
    requestAnimationFrame(frame);
    if(document.hidden||now-last<33)return;last=now;
    const sh=shots[i],u=Math.min(1,(now-t0)/(sh.seconds*1000));
    cur.tick(u);
    // a wide, short drawing would leave the subject small in the middle: come closer
    const near=Math.min(1,Math.max(.7,1.5/cam.aspect));
    const p=(CAM[sh.camera]||CAM.orbit)(u,cur.r*near,cur.y);cam.position.set(p[0],p[1],p[2]);cam.lookAt(0,cur.y,0);
    if(cv.width!==Math.round(fr.clientWidth*R.getPixelRatio()))size();
    R.render(S,cam);
    (cur.tags||[]).forEach(t=>{t[0].getWorldPosition(v);v.project(cam);
      t.el.style.left=((v.x+1)/2*100)+'%';t.el.style.top=((1-v.y)/2*100)+'%';t.el.style.opacity=v.z<1?'1':'0'});
    if(u>=1){if(i<shots.length-1)show(i+1);else if(again.hidden){again.hidden=false;[...dots.children].forEach(d=>d.className='done')}}
  };
  again.onclick=()=>{again.hidden=true;show(0)};
  size();show(0);requestAnimationFrame(frame);
}

/* ================= the Stage's blueprint: a thing taken apart, level by level =================
   stage.py's `blueprint` kind is the closed set; this draws it. Asked for as "give me a fine
   blueprint of Burj Khalifa … it opens the building inside out and I can drill into anything",
   and as a Jarvis-style look that gets to the bottom of things rather than presenting a chart.
   The X-ray (agentos/xray.py) is the same scene built from this machine's own records.

   Five rules:
   - Every word is text (textContent, SVG text nodes), the Stage's rule: a part's words are a
     model's, often copied off a page.
   - The parts nest, so drilling is drawn here at once with no model call. Past the last level,
     "Take this apart" asks the agent (stageDeeper with the part's id), and the answer plays
     next on the Stage with the way back.
   - A state is never colour alone: each status is an icon AND a word, and certainty is the
     line itself (solid known, dashed estimated, dotted unclear), with a legend.
   - Sized from the drawing's LAYOUT box (clientWidth), never getBoundingClientRect: a window
     opening under a scale transform made the remote page 320x240 once. A ResizeObserver
     redraws it, and is dropped when the drawing leaves the page.
   - Nothing moves forever: the parts draw in once, the scan line crosses once, the tour (while
     the story plays) stops at the first touch. Reduced motion draws it still.

   Three faces: the GUI is this file; the TUI and the terminal chat print a blueprint as an
   indented tree (stage.text) and `bento stage xray` prints an X-ray the same way; in SUI it is a
   page like any other, and nothing here touches the compositor.

   Loaded after 24l-stage.js, whose sEl/sSvg/stageTicks/stageReduced it uses; function
   declarations hoist across the bundle, and the Telegram page embeds both files. */

var BP_INK='#7dd3fc', BP_HI='#f8fafc', BP_DIM='rgba(125,211,252,.42)';
var BP_STATUS={ok:['✓','done','#34d399'],refused:['✕','refused','#f87171'],asked:['?','asked you','#fbbf24'],
  waiting:['⏸','waiting','#fbbf24'],failed:['⚠','failed','#f87171'],stopped:['■','stopped','#94a3b8'],
  running:['●','running','#7dd3fc']};
var BP_DASH={known:'',estimated:'7 5',unclear:'1.5 4.5'};
var BP_CERT_WORD={known:'known',estimated:'estimated',unclear:'unclear'};

function bpKids(n){return (n&&n.parts)||[]}
function bpNode(st){   // the level on screen: the subject, or the part at the end of the path
  let n={name:st.sc.subject||st.sc.title,parts:st.sc.parts,form:st.sc.form,role:'',root:true,facts:st.sc.facts||[]};
  for(const id of st.path){const k=bpKids(n).find(p=>p.id===id);if(!k)break;n=k}
  return n;
}
function bpFind(parts,id){for(const p of parts||[]){if(p.id===id)return p;const k=bpFind(p.parts,id);if(k)return k}return null}
function bpCount(parts){return (parts||[]).reduce((t,p)=>t+1+bpCount(p.parts),0)}
function bpDepth(parts){return (parts||[]).reduce((d,p)=>Math.max(d,1+bpDepth(p.parts)),0)}
function bpVal(f){const v=String(f.value==null?'':f.value),u=String(f.unit||'');
  if(!u||v.indexOf(u)>=0)return v;return /^[A-Za-z]/.test(u)?v+' '+u:v+u}
function bpFmt(n){if(n==null||!isFinite(n))return '';const a=Math.abs(n);
  return a>=1000?Math.round(n).toLocaleString():a>=10?String(Math.round(n)):String(Math.round(n*10)/10)}
/* a part that names a thing and says almost nothing about it (stage.bp_thin) */
function bpThin(p){return (p.facts||[]).length<2&&!p.how&&!p.detail}
/* the parts bpfill.py is filling in right now; a server stopped mid-fill leaves `until` behind */
function bpFillingIds(sc){const f=sc&&sc.filling;return f&&Date.now()/1000<(f.until||0)?(f.ids||[]):[]}
function bpIsFilling(st,p){return bpFillingIds(st.sc).indexOf(p.id)>=0}
function bpFailed(st,p){return ((st.sc.fill&&st.sc.fill.failed)||[]).find(f=>f.id===p.id)}
/* what to call the parts inside, in a line: "Mast, Antenna and 4 more" */
function bpInside(p,max){const k=bpKids(p).map(x=>x.name);if(!k.length)return '';
  max=max||4;return k.length<=max?k.join(' · '):k.slice(0,max).join(' · ')+' +'+(k.length-max)}
function bpHover(){try{return matchMedia('(hover:hover)').matches}catch(e){return false}}

/* ---------- the scene ---------- */
function stageBlueprint(art,sc){
  art.classList.add('bp-art');
  const st={sc,path:[],sel:null,peek:null,tour:null,art,
    live:!window.STAGE_REPORT&&typeof STAGE!=='undefined'&&STAGE.cur&&!STAGE.cur.xray,
    seq:(typeof STAGE!=='undefined'&&STAGE.scenes&&STAGE.scenes[STAGE.at]&&STAGE.scenes[STAGE.at].scene===sc)?STAGE.scenes[STAGE.at].seq:0};
  st.sid=st.seq?STAGE.scenes[STAGE.at].id:'';
  // a phone's album opens it for the person: one view per picture (stage.still_views)
  // a repaint of the Stage (the chat shown or hidden, the question loading) keeps your place
  const kept=st.sid&&!sc._view&&BP_KEEP[st.sid];
  if(kept){let n={parts:sc.parts};const ok=[];
    for(const id of kept.path){const k=bpKids(n).find(p=>p.id===id);if(!k||!bpKids(k).length)break;ok.push(id);n=k}
    st.path=ok;st.mode=kept.mode}
  // back up the tree from a deeper story: open at the part it went deeper on
  // (kept a few seconds, not used up: the Stage paints again when the story's question loads)
  if(typeof STAGE_CHAT!=='undefined'&&STAGE_CHAT.want&&STAGE_CHAT.want.scene===st.sid&&Date.now()<(STAGE_CHAT.want.until||0)){
    let n={parts:sc.parts};const ok=[];
    for(const id of STAGE_CHAT.want.path){const k=bpKids(n).find(p=>p.id===id);if(!k)break;ok.push(id);n=k}
    st.path=bpKids(n).length?ok:ok.slice(0,-1)}
  if(sc._view){art.classList.add('bp-v-'+sc._view.mode);st.mode=sc._view.mode;st.path=(sc._view.path||[]).filter(id=>(sc.parts||[]).some(p=>p.id===id))}
  // a blueprint that can be built in 3D opens that way (24x-model.js); your own choice is kept
  if(!st.mode&&!st.path.length&&!sc._view&&bpModelOf(sc))st.mode='model';
  art._bp=st;
  const wrap=sEl('div','bp');
  const crumbs=sEl('div','bp-crumbs');
  const body=sEl('div','bp-body');
  const draw=sEl('div','bp-draw');
  const svg=sSvg('svg',{class:'bp-svg',role:'group','aria-label':'Blueprint of '+(sc.subject||sc.title||'it')});
  draw.append(svg);
  const spec=sEl('aside','bp-spec');spec.setAttribute('aria-live','polite');
  const loc=sEl('div','bp-loc');loc.setAttribute('aria-hidden','true');
  body.append(draw,spec);wrap.append(crumbs,body);art.append(wrap);
  const info=sEl('div','bp-info');
  // a phone reads the part under its finger here, over the drawing; the panel is below it
  const peek=sEl('div','bp-peek');peek.hidden=true;draw.append(peek);
  st.el={wrap,crumbs,draw,svg,loc,spec,info,peek};
  art.tabIndex=-1;
  art.addEventListener('keydown',e=>bpKey(st,e));
  if(typeof ResizeObserver!=='undefined'){
    let last='';st.ro=new ResizeObserver(()=>{
      if(!art.isConnected){st.ro.disconnect();return}
      const k=draw.clientWidth+'x'+draw.clientHeight;if(k!==last){last=k;bpRender(st,'')}});
    st.ro.observe(draw);
  }
  bpRender(st,'in');
  if(typeof STAGE!=='undefined'&&STAGE.playing&&!window.STAGE_REPORT)bpTour(st);
}

/* bpfill.py landed a part: the same place, the new words */
function bpRefill(st,sc){
  st.sc=sc;
  let n={parts:sc.parts},ok=[];
  for(const id of st.path){const k=bpKids(n).find(p=>p.id===id);if(!k)break;ok.push(id);n=k}
  st.path=ok;
  if(st.sel&&!bpKids(bpNode(st)).some(k=>k.id===st.sel))st.sel=null;
  st.peek=null;bpRender(st,'');
}
function bpNarrow(st){return st.art.clientWidth<700}
function bpRender(st,how){
  const {svg,draw}=st.el;
  // a narrow Stage scrolls: the drawing takes the room you can see, the panel waits below
  const lvl=st.path.join('/');if(st.wantFor!==lvl){st.wantFor=lvl;st.wantH=0}
  if(bpNarrow(st)&&!window.STAGE_REPORT){
    const h=Math.max(300,st.art.clientHeight-st.el.crumbs.offsetHeight-12,st.wantH||0);
    if(Math.abs((parseFloat(draw.style.height)||0)-h)>2)draw.style.height=h+'px';
  }else if(draw.style.height)draw.style.height='';
  const W=Math.max(280,draw.clientWidth||900),H=Math.max(260,draw.clientHeight||520);
  svg.setAttribute('viewBox',`0 0 ${W} ${H}`);svg.setAttribute('width',W);svg.setAttribute('height',H);
  svg.style.setProperty('--bp-h',H+'px');
  svg.textContent='';
  svg.classList.toggle('bp-still',stageReduced()||!!window.STAGE_STILL);
  svg.classList.remove('bp-in','bp-back');void svg.getBoundingClientRect();
  if(how&&!stageReduced())svg.classList.add('bp-'+how);
  bpGrid(svg,W,H);
  const node=bpNode(st),kids=bpKids(node);
  const world=sSvg('g',{class:'bp-world'});svg.append(world);
  const form=node.form||(node.root?st.sc.form:'')||'exploded';
  st.needH=0;
  // the 3D model is kept across a repaint: mounting it again would start its build over
  if(st.mode==='model'&&st.path.length)st.mode='parts';
  const built=st.mode==='model'&&st.el.draw.querySelector('.bp-model');
  const look=st.el.draw.querySelector('.bp-look');if(look&&look!==built)look.remove();
  svg.style.display='';
  if(st.mode==='model'&&(built||bpModelView(st))){svg.style.display='none';st.items=[];st.form=form;bpCrumbs(st);bpSpec(st);
    if(st.live&&typeof stageChatFollow==='function')stageChatFollow(st);
    if(st.sid)BP_KEEP[st.sid]={path:[],mode:'model'};return}
  if(st.mode==='look'){bpLook(st);st.items=[];st.form=form;bpCrumbs(st);bpSpec(st);bpMark(st);
    if(st.live&&typeof stageChatFollow==='function')stageChatFollow(st);
    if(st.sid)BP_KEEP[st.sid]={path:st.path.slice(),mode:'look'};return}
  const flows=st.mode==='flows'&&bpFlowEdges(st,kids).length;
  const L=flows?bpFlows(world,node,kids,W,H,st):(form==='tower'?bpTower:form==='flow'?bpFlow:bpExploded)(world,node,kids,W,H,st);
  if(st.needH>H+2&&bpNarrow(st)&&!st.grown){st.grown=true;st.wantH=st.needH;const r=bpRender(st,how);st.grown=false;return r}
  st.items=L;
  // links over the cards cut their words: How it works draws them, the panel lists them
  if(!stageReduced()&&!window.STAGE_STILL&&how){
    const scan=sSvg('rect',{class:'bp-scan',x:0,y:0,width:W,height:3});svg.append(scan)}
  st.form=form;
  bpCrumbs(st);
  bpSpec(st);
  bpMark(st);
  // the Stage's chat follows the tree: each level has its own thread (24w-stagechat.js)
  if(st.live&&typeof stageChatFollow==='function')stageChatFollow(st);
  if(st.sid)BP_KEEP[st.sid]={path:st.path.slice(),mode:st.mode||'parts'};
}
var BP_KEEP={};   // where you were in each blueprint, for a repaint of the Stage

/* ---------- the drafting sheet ---------- */
var BP_UID=0;
function bpGrid(svg,W,H){
  const id='bp'+(++BP_UID),d=sSvg('defs');
  const p1=sSvg('pattern',{id:id+'-g',width:16,height:16,patternUnits:'userSpaceOnUse'});
  p1.append(sSvg('path',{d:'M16 0H0V16',fill:'none',stroke:'rgba(125,211,252,.07)','stroke-width':1}));
  const p2=sSvg('pattern',{id:id+'-G',width:80,height:80,patternUnits:'userSpaceOnUse'});
  p2.append(sSvg('rect',{width:80,height:80,fill:'url(#'+id+'-g)'}),
    sSvg('path',{d:'M80 0H0V80',fill:'none',stroke:'rgba(125,211,252,.14)','stroke-width':1}));
  const hatch=sSvg('pattern',{id:id+'-h',width:8,height:8,patternUnits:'userSpaceOnUse',patternTransform:'rotate(45)'});
  hatch.append(sSvg('line',{x1:0,y1:0,x2:0,y2:8,stroke:'rgba(125,211,252,.28)','stroke-width':1.2}));
  const glow=sSvg('filter',{id:id+'-glow',x:'-30%',y:'-30%',width:'160%',height:'160%'});
  glow.append(sSvg('feGaussianBlur',{stdDeviation:'2.4',result:'b'}));
  const m=sSvg('feMerge');m.append(sSvg('feMergeNode',{in:'b'}),sSvg('feMergeNode',{in:'SourceGraphic'}));glow.append(m);
  const ah=sSvg('marker',{id:id+'-a',viewBox:'0 0 10 10',refX:9,refY:5,markerWidth:7,markerHeight:7,orient:'auto-start-reverse'});
  ah.append(sSvg('path',{d:'M0 1L10 5L0 9z',fill:BP_INK}));
  d.append(p1,p2,hatch,glow,ah);svg.append(d);
  svg.append(sSvg('rect',{class:'bp-sheet',x:0,y:0,width:W,height:H,fill:'url(#'+id+'-G)'}));
  // registration marks in the corners, as on a drawing
  [[10,10,1,1],[W-10,10,-1,1],[10,H-10,1,-1],[W-10,H-10,-1,-1]].forEach(([x,y,a,b])=>
    svg.append(sSvg('path',{d:`M${x} ${y+14*b}V${y}H${x+14*a}`,class:'bp-reg'})));
  svg.dataset.uid=id;
}
function bpId(svg,k){return 'url(#'+svg.dataset.uid+'-'+k+')'}
function bpSvgOf(g){return g.ownerSVGElement||g}

/* ---------- a part on the sheet ---------- */
function bpPartG(world,p,i,st){
  const g=sSvg('g',{class:'bp-p c-'+(p.certainty||'known')+(p.status?' s-'+p.status:''),tabindex:0,role:'button',
    'data-id':p.id,'aria-label':p.name+(p.role?': '+p.role:'')+(bpKids(p).length?'. '+bpKids(p).length+' parts inside':'')});
  g.style.setProperty('--i',i);
  g.addEventListener('click',e=>{e.stopPropagation();bpTap(st,p,e)});
  g.addEventListener('pointerenter',e=>{if(e.pointerType==='mouse'){st.peek=p.id;bpSpec(st);bpMark(st)}});
  g.addEventListener('pointerleave',e=>{if(e.pointerType==='mouse'&&st.peek===p.id){st.peek=null;bpSpec(st);bpMark(st)}});
  g.addEventListener('focus',()=>{st.peek=p.id;bpSpec(st);bpMark(st)});
  g.addEventListener('blur',()=>{if(st.peek===p.id){st.peek=null;bpSpec(st);bpMark(st)}});
  world.append(g);return g;
}
function bpShape(g,tag,attrs,p){
  const e=sSvg(tag,Object.assign({class:'bp-edge'},attrs));
  const d=BP_DASH[p.certainty||'known'];if(d)e.setAttribute('stroke-dasharray',d);
  g.append(e);return e;
}
function bpBadge(g,p,x,y){
  if(!p.status||!BP_STATUS[p.status])return;
  const [ic,,col]=BP_STATUS[p.status];
  const b=sSvg('g',{class:'bp-badge'});
  b.append(sSvg('circle',{cx:x,cy:y,r:8,fill:'#061a33',stroke:col,'stroke-width':1.4}),
    sSvg('text',{x,y:y+3.6,'text-anchor':'middle',fill:col,'font-size':10,'font-weight':700},ic));
  g.append(b);
}
/* one line of text that fits `w` px, cut at a word */
function bpText(parent,x,y,str,w,cls,anchor){
  const t=sSvg('text',{x,y,class:cls||'','text-anchor':anchor||'start'},str);parent.append(t);
  if(w&&t.getComputedTextLength&&t.getComputedTextLength()>w){
    let s=String(str);while(s.length>3&&t.getComputedTextLength()>w){s=s.replace(/\s*\S+$/,'');if(!/\s/.test(s)){s=s.slice(0,-2)}t.textContent=s+'…'}
  }
  return t;
}
/* up to `lines` lines that fit `w` px, words kept whole, the last cut with an ellipsis */
function bpWrap(parent,x,y,str,w,lines,cls,lh,anchor){
  const words=String(str||'').split(/\s+/).filter(Boolean);let line='',n=0,i=0;lh=lh||14;
  while(i<words.length&&n<lines){
    const t=sSvg('text',{x,y:y+n*lh,class:cls||'','text-anchor':anchor||'start'},'');parent.append(t);line='';
    while(i<words.length){const nxt=line?line+' '+words[i]:words[i];t.textContent=nxt;
      if(t.getComputedTextLength&&t.getComputedTextLength()>w){
        if(line){t.textContent=line;break}
        // one word wider than the line (a path, a URL): keep its end, which is the part that names it
        let wd=words[i];while(wd.length>4&&t.getComputedTextLength()>w){wd=wd.slice(2);t.textContent='…'+wd}
        line=t.textContent;i++;break}
      line=nxt;i++}
    if(n===lines-1&&i<words.length){bpText(parent,x,y+n*lh,t.textContent+' '+words.slice(i).join(' '),w,cls,anchor);t.remove()}
    n++;
  }
  return n;
}
function bpSub(p){   // the second line under a part's name: its first two facts, else its role
  const fs=(p.facts||[]).filter(f=>f.value!==''&&f.value!=null).slice(0,2);
  return fs.length?fs.map(f=>(f.label?f.label+' ':'')+bpVal(f)).join(' · '):(p.role||'')}

/* ---------- tower: built in layers along a height, bottom first ---------- */
function bpTower(world,node,kids,W,H,st){
  const out=[],unit=node.root?(st.sc.unit||''):(st.sc.unit||'');
  const have=kids.every(p=>p.from!=null&&p.to!=null);
  const spans=kids.map((p,i)=>have?[p.from,p.to]:[i,i+1]);
  let lo=Math.min(0,...spans.map(s=>s[0])),hi=Math.max(...spans.map(s=>s[1]));if(hi<=lo)hi=lo+1;
  // a part that runs most of the height beside others is inside the tower (a core, a lift
  // shaft): drawn as a shaft, not stacked as a floor
  const range=hi-lo;
  const shaft=kids.map((p,i)=>have&&(spans[i][1]-spans[i][0])>=range*.55&&
    spans.some((s,j)=>j!==i&&s[0]<spans[i][1]&&s[1]>spans[i][0]));
  const narrow=W<560,two=!narrow&&kids.length>7;
  const top=30,bot=narrow?34:44,left=narrow?54:64;
  const cx=narrow?Math.max(left+56,W*.3):two?W*.5:W*.38;
  const plotH=H-top-bot,k=plotH/(hi-lo);
  // a width over 1 is the real width in the drawing's unit, drawn to the same scale as the
  // height: the Burj Khalifa comes out as slender as it is. 0 to 1 is a share of the widest.
  const real=kids.some(p=>p.width!=null&&p.width>1);
  const cap=narrow?W*.3:two?W*.2:W*.26;
  const maxW=real?Math.min(cap,Math.max(...kids.map(p=>(p.width||0)))*k):Math.min(cap,240,plotH*.62);
  const wScale=real?Math.min(k,cap/Math.max(1,...kids.map(p=>p.width||0))):0;
  const y=v=>top+(hi-v)*k;
  const svg=bpSvgOf(world);
  // ground and what is under it
  if(lo<0){
    const gy=y(0);
    world.append(sSvg('rect',{x:16,y:gy,width:W-32,height:Math.max(0,y(lo)-gy+10),fill:bpId(svg,'h'),class:'bp-earth'}));
    world.append(sSvg('line',{x1:16,y1:gy,x2:W-16,y2:gy,class:'bp-ground'}));
    // the axis marks 0 already; on a narrow sheet this word would sit on a label
    if(!narrow)bpText(world,W-20,gy-6,'ground · 0'+(unit?' '+unit:''),0,'bp-tiny','end');
  }else world.append(sSvg('line',{x1:16,y1:y(lo),x2:W-16,y2:y(lo),class:'bp-ground'}));
  // the height axis
  world.append(sSvg('line',{x1:left-14,y1:y(hi),x2:left-14,y2:y(lo),class:'bp-axis'}));
  (typeof stageTicks==='function'?stageTicks(lo,hi,narrow?4:6):[lo,hi]).forEach(t=>{
    const ty=y(t);world.append(sSvg('line',{x1:left-19,y1:ty,x2:left-9,y2:ty,class:'bp-axis'}));
    bpText(world,left-22,ty+3.5,(t>0?'+':'')+bpFmt(t),0,'bp-tiny','end')});
  if(unit)bpText(world,left-14,top-12,unit,0,'bp-tiny','middle');
  // the centreline, dash-dot, as on a drawing
  world.append(sSvg('line',{x1:cx,y1:y(hi)-10,x2:cx,y2:y(lo)+6,class:'bp-cl'}));
  const stacked=kids.map((p,i)=>i).filter(i=>!shaft[i]);
  const wOf=i=>{const p=kids[i];if(p.width!=null)return p.width;
    const j=stacked.indexOf(i),n=Math.max(1,stacked.length-1);return j<0?.08:.92-.7*(j/n)};
  const pxW=i=>real?(kids[i].width!=null?(kids[i].width>1?kids[i].width*wScale:kids[i].width*maxW):maxW*.5):maxW*wOf(i);
  // the outline of the whole, drawn once behind the parts with a glow: the silhouette
  const sil=stacked.map(i=>[spans[i][0],spans[i][1],Math.max(4,pxW(i))]).sort((a,b)=>a[0]-b[0]);
  if(sil.length>1){let r='',l='';sil.forEach(([a,b,w])=>{r+=`L${cx+w/2} ${y(a)}L${cx+w/2} ${y(b)}`;l=`L${cx-w/2} ${y(b)}L${cx-w/2} ${y(a)}`+l});
    world.append(sSvg('path',{d:'M'+cx+' '+y(sil[0][0])+r+'L'+cx+' '+y(sil[sil.length-1][1])+l+'Z',class:'bp-sil',filter:bpId(svg,'glow')}))}
  stacked.forEach((i,j)=>{
    const p=kids[i],[a,b]=spans[i];const w=Math.max(4,pxW(i));
    const y0=y(b),y1=y(a),h=Math.max(3,y1-y0);
    const g=bpPartG(world,p,j,st);
    g.append(sSvg('rect',{x:cx-Math.max(w,24)/2,y:y0-Math.max(0,(14-h)/2),width:Math.max(w,24),height:Math.max(h,14),class:'bp-hit'}));
    g.append(sSvg('rect',{x:cx-w/2,y:y0,width:w,height:h,class:'bp-fill'}));
    // floor lines inside a section
    if(h>14){const fl=sSvg('g',{class:'bp-floors'});const step=Math.max(5,Math.min(9,h/10));
      for(let fy=y0+step;fy<y1-2;fy+=step)fl.append(sSvg('line',{x1:cx-w/2+2,y1:fy,x2:cx+w/2-2,y2:fy}));g.append(fl)}
    bpShape(g,'rect',{x:cx-w/2,y:y0,width:w,height:h},p);
    if(bpKids(p).length&&h>16)g.append(sSvg('text',{x:cx,y:y0+h/2+4,'text-anchor':'middle',class:'bp-plus'},'⊕'));
    bpBadge(g,p,cx+w/2,y0);
    // an elevation mark at the top of each section
    world.append(sSvg('path',{d:`M${cx-w/2-9} ${y0-5}l4 5l4 -5z`,class:'bp-elev'}));
    // what is inside a section, where it sits: a line at each inner part's boundary
    const ks=bpKids(p).filter(c=>c.from!=null&&c.to!=null);
    if(ks.length>1&&h>20){const sub=sSvg('g',{class:'bp-subs'});
      ks.forEach(c=>[c.from,c.to].forEach(v=>{if(v>a&&v<b){const ly=y(v);sub.append(sSvg('line',{x1:cx-w/2,y1:ly,x2:cx+w/2,y2:ly}))}}));
      g.append(sub)}
    if(bpIsFilling(st,p))g.classList.add('bp-filling');
    out.push({p,g,st,box:[cx-w/2,y0,w,h],anchor:[cx+w/2,y0+h/2],left:[cx-w/2,y0+h/2]});
  });
  // a part as wide as the tower that runs its height wraps it (a facade, a skin): drawn as an
  // envelope round the outline, not as a line down the middle
  const widestW=Math.max(1,...stacked.map(i=>kids[i].width||0));
  const wraps=i=>shaft[i]&&kids[i].width!=null&&kids[i].width>=(real?widestW*.9:.9);
  kids.forEach((p,i)=>{if(!wraps(i))return;
    const [a,b]=spans[i],secs=sil.filter(([s0,s1])=>s1>a&&s0<b);if(!secs.length)return;
    const pad=6;let r='',l='';
    secs.forEach(([s0,s1,w])=>{const y0=y(Math.min(s1,b)),y1=y(Math.max(s0,a));r+=`L${cx+w/2+pad} ${y1}L${cx+w/2+pad} ${y0}`;l=`L${cx-w/2-pad} ${y0}L${cx-w/2-pad} ${y1}`+l});
    const g=bpPartG(world,p,stacked.length,st);g.classList.add('bp-wrap');
    const d='M'+cx+' '+y(Math.max(secs[0][0],a))+r+'L'+cx+' '+y(Math.min(secs[secs.length-1][1],b))+l+'Z';
    g.append(sSvg('path',{d,class:'bp-hitline'}));
    bpShape(g,'path',{d},p);
    const hy=y(Math.max(secs[0][0],a))-(y(Math.max(secs[0][0],a))-y(Math.min(secs[secs.length-1][1],b)))*.62;
    const hw=(secs.find(([s0,s1])=>y(s0)>=hy&&y(s1)<=hy)||secs[0])[2];
    out.push({p,g,st,box:[cx-hw/2-pad,hy-6,hw+pad*2,12],anchor:[cx+hw/2+pad,hy],left:[cx-hw/2-pad,hy]});
    shaft[i]=false;
  });
  // the shafts inside, side by side on the centreline
  const sh=kids.map((p,i)=>i).filter(i=>shaft[i]&&!wraps(i));
  sh.forEach((i,k)=>{
    const p=kids[i],[a,b]=spans[i],w=Math.max(4,Math.min(maxW*.12,10));
    const x=cx-(sh.length*w*1.6)/2+k*w*1.6+w*.3,y0=y(b),h=Math.max(3,y(a)-y0);
    const g=bpPartG(world,p,stacked.length+k,st);g.classList.add('bp-shaft');
    bpShape(g,'rect',{x,y:y0,width:w,height:h},p);
    g.append(sSvg('rect',{x:x-6,y:y0,width:w+12,height:h,class:'bp-hit'}));
    out.push({p,g,st,box:[x,y0,w,h],anchor:[x+w,y0+h*.3],left:[x,y0+h*.3]});
  });
  // the overall height, as a dimension line beside the tower
  const above=Math.max(...spans.map(s=>s[1]));
  const widest=Math.max(8,...stacked.map(pxW));
  if(!narrow){const dx=cx-widest/2-34;
    world.append(sSvg('line',{x1:dx,y1:y(above),x2:dx,y2:y(Math.max(0,lo)),class:'bp-dim',
      'marker-start':bpId(svg,'a'),'marker-end':bpId(svg,'a')}));
    const ty=(y(above)+y(Math.max(0,lo)))/2;
    const t=sSvg('text',{x:dx-6,y:ty,class:'bp-dimt','text-anchor':'middle',transform:`rotate(-90 ${dx-6} ${ty})`},
      bpFmt(above-Math.max(0,lo))+(unit?' '+unit:''));world.append(t)}
  bpLabels(world,out,W,H,top,bot,cx,widest,two,narrow);
  return out;
}
/* Leader lines to labels in a column, spread so no two touch, the shortest way. */
function bpLabels(world,items,W,H,top,bot,cx,maxW,two,narrow){
  const cols=two?[[],[]]:[[]];
  items.slice().sort((a,b)=>a.anchor[1]-b.anchor[1]).forEach((it,i)=>cols[two?(i%2):0].push(it));
  cols.forEach((col,c)=>{
    const right=c===0;
    const lx=right?cx+maxW/2+(narrow?22:44):cx-maxW/2-60;
    const tw=right?W-lx-14:lx-74;
    const lo=top+8,hi=H-bot-6,avail=hi-lo,n=col.length;
    // three lines a label while they fit (name, numbers, what is inside), then two, then one;
    // never on top of each other
    let gap=narrow?44:48,lines=3;
    if(n*gap>avail){gap=narrow?30:34;lines=2}
    if(n*gap>avail){gap=Math.max(15,Math.min(20,avail/Math.max(1,n)));lines=1}
    const one=lines===1;
    const yy=col.map(it=>it.anchor[1]);
    for(let k=0;k<n;k++)yy[k]=Math.max(yy[k],k?yy[k-1]+gap:lo);
    for(let k=n-1;k>=0;k--)yy[k]=Math.min(yy[k],k===n-1?hi:yy[k+1]-gap);
    if(n&&yy[0]<lo)for(let k=0;k<n;k++)yy[k]=lo+k*gap;
    col.forEach((it,k)=>{
      const [ax,ay]=right?it.anchor:it.left,ty=yy[k],ex=right?lx-6:lx+6;
      it.g.append(sSvg('path',{d:`M${ax} ${ay}H${(ax+ex)/2}L${ex} ${ty-4}`,class:'bp-lead'}));
      it.g.append(sSvg('circle',{cx:ax,cy:ay,r:2,class:'bp-dot'}));
      const lab=sSvg('g',{class:'bp-label'});it.g.append(lab);
      lab.append(sSvg('rect',{x:right?lx-4:lx-tw-4,y:ty-16,width:tw+8,height:one?gap:gap-2,class:'bp-hit'}));
      // a backing in the paper's colour: the ground line or a leader passing under a label
      // once read "Floors=Concourse=8"
      const bg=sSvg('rect',{class:'bp-lbg',rx:3});lab.append(bg);
      const ts=[bpText(lab,lx,ty,it.p.name,tw,'bp-name',right?'start':'end')];
      const sub=!one&&bpSub(it.p);if(sub)ts.push(bpText(lab,lx,ty+14,sub,tw,'bp-subt',right?'start':'end'));
      const fil=bpIsFilling(it.st||{sc:{}},it.p);
      const in3=lines===3&&(fil?'◌ filling in…':bpInside(it.p,4));
      if(in3)ts.push(bpText(lab,lx,ty+28,(fil?'':'⊂ ')+in3,tw,fil?'bp-insidet bp-fillt':'bp-insidet',right?'start':'end'));
      try{const ws=ts.map(t=>t.getComputedTextLength());const mw=Math.max(...ws);
        bg.setAttribute('x',right?lx-3:lx-mw-3);bg.setAttribute('y',ty-12);
        bg.setAttribute('width',mw+6);bg.setAttribute('height',14*ts.length+2)}catch(e){bg.remove()}
      it.label=[lx,ty];
    });
  });
}
/* ---------- exploded: a thing made of parts round a core ---------- */
function bpExploded(world,node,kids,W,H,st){
  const out=[],n=kids.length,narrow=W<560;
  const svg=bpSvgOf(world);
  if(narrow){   // a phone: the whole on top and the parts in two columns under it, scrolled
    const cols=n>3?2:1,cw=(W-36)/cols,bh=cols===2?150:128,cy=40;
    const core=sSvg('g',{class:'bp-core'});world.append(core);
    core.append(sSvg('rect',{x:18,y:cy-22,width:W-36,height:44,rx:22,class:'bp-hub'}));
    bpWrap(core,W/2,cy+5,node.name,W-70,1,'bp-corename',15,'middle');
    const y0=cy+48,rows=Math.ceil(n/cols);
    world.append(sSvg('line',{x1:W/2,y1:cy+22,x2:W/2,y2:y0+(rows-1)*(bh+14)+bh/2,class:'bp-ex'}));
    kids.forEach((p,i)=>{const c=i%cols,r=Math.floor(i/cols);
      const x=18+c*cw+(cols>1?4:0),y=y0+r*(bh+14),w=cw-(cols>1?8:0);
      if(cols>1)world.append(sSvg('line',{x1:W/2,y1:y+bh/2,x2:c?x:x+w,y2:y+bh/2,class:'bp-ex'}));
      out.push(bpBox(world,p,i,st,x,y,w,bh))});
    st.needH=y0+rows*(bh+14)+20;
    return out;
  }
  if(n<=4){   // a few big parts pulled out round the hub
    const bw=Math.min(300,W*.3),bh=Math.min(176,H*.4);
    const cx=W/2,cy=H/2-6,cr=Math.min(62,H*.12);
    const core=sSvg('g',{class:'bp-core'});world.append(core);
    core.append(sSvg('circle',{cx,cy,r:cr*1.9,class:'bp-ring'}),sSvg('circle',{cx,cy,r:cr*1.35,class:'bp-ring2'}),
      sSvg('circle',{cx,cy,r:cr,class:'bp-hub'}));
    const probe=sSvg('text',{class:'bp-corename'},node.name||'');core.append(probe);
    const two=probe.getComputedTextLength&&probe.getComputedTextLength()>cr*1.7;probe.remove();
    bpWrap(core,cx,cy+(two?-3:4),node.name,cr*1.7,two?2:1,'bp-corename',15,'middle');
    const rx=(W-bw)/2-18,ry=(H-bh)/2-14;
    kids.forEach((p,i)=>{
      const a=-Math.PI*3/4+i*Math.PI/2,px=cx+Math.cos(a)*rx,py=cy+Math.sin(a)*ry;
      const sx=cx+Math.cos(a)*cr*1.35,sy=cy+Math.sin(a)*cr*1.35;
      const ex=px+(px<cx?bw/2:-bw/2),ey=py+(py<cy?bh/2:-bh/2);
      world.append(sSvg('line',{x1:sx,y1:sy,x2:ex,y2:ey,class:'bp-ex','marker-end':bpId(svg,'a')}));
      out.push(bpBox(world,p,i,st,px-bw/2,py-bh/2,bw,bh))});
    return out;
  }
  // the whole, assembled, as a band across the middle; its parts pulled out above and below,
  // each on a dimension line from the place it fits. Two levels at once: every card shows
  // what is inside it, so the first screen is the thing taken apart, not a list of names.
  const per=Math.ceil(n/2),gap=14,pad=16;
  const bw=(W-pad*2-gap*(per-1))/per,band=40,lane=26;
  const bh=Math.max(96,Math.min(210,(H-pad*2-band-lane*2)/2));
  const by=pad+bh+lane,cx=W/2;
  const core=sSvg('g',{class:'bp-core'});world.append(core);
  core.append(sSvg('rect',{x:pad,y:by,width:W-pad*2,height:band,rx:band/2,class:'bp-hub'}));
  bpText(core,cx,by+band/2+5,node.name,W*.5,'bp-corename','middle');
  const rowOf=i=>i<per?0:1;
  kids.forEach((p,i)=>{
    const r=rowOf(i),c=r?i-per:i,inRow=r?n-per:per;
    const off=(per-inRow)*(bw+gap)/2;
    const x=pad+off+c*(bw+gap),y=r?by+band+lane:pad;
    const mx=x+bw/2,y1=r?by+band:by,y2=r?y:y+bh;
    world.append(sSvg('line',{x1:mx,y1,x2:mx,y2:r?y2-2:y2+2,class:'bp-ex','marker-end':bpId(svg,'a')}));
    world.append(sSvg('path',{d:`M${mx-4} ${y1}h8`,class:'bp-reg'}));
    out.push(bpBox(world,p,i,st,x,y,bw,bh));
  });
  return out;
}
function bpBox(world,p,i,st,x,y,w,h){
  const g=bpPartG(world,p,i,st);
  const filling=bpIsFilling(st,p),thin=!filling&&bpThin(p);
  if(filling)g.classList.add('bp-filling');
  if(thin)g.classList.add('bp-thinp');
  g.append(sSvg('rect',{x,y,width:w,height:h,rx:3,class:'bp-fill'}));
  bpShape(g,'rect',{x,y,width:w,height:h,rx:3},p);
  // corner ticks, as a drawing frames a detail
  [[x,y,1,1],[x+w,y,-1,1],[x,y+h,1,-1],[x+w,y+h,-1,-1]].forEach(([a,b,s,t])=>
    g.append(sSvg('path',{d:`M${a+7*s} ${b-3*t}H${a-3*s}V${b+7*t}`,class:'bp-tick'})));
  const iw=w-20,L=x+10,R=x+w-10;
  bpText(g,L,y+19,p.name,iw-(p.status?14:0),'bp-name');
  // a card is read top down: what it is for, its numbers, then what is inside it. The lines
  // the box has are shared out with numbers first, because a number is what a name lacks.
  const facts=(p.facts||[]).filter(f=>f.value!==''&&f.value!=null);
  const inside=bpInside(p,w>220?5:3);
  let lines=Math.max(0,Math.floor((h-22-36)/13.5)+1);
  const insN=inside&&lines>1?1:0;lines-=insN;
  const roleN=p.role?(lines>=6?2:lines>=1?1:0):0;lines-=roleN;
  const fN=Math.min(facts.length,w>200?5:3,lines);
  let cy=y+36;const foot=y+h-9;
  if(roleN)cy+=bpWrap(g,L,cy,p.role,iw,roleN,'bp-rolet',13)*13.5+2;
  facts.slice(0,fN).forEach(f=>{
    const v=bpText(g,R,cy,bpVal(f),iw*.5,'bp-fv','end');
    const vw=v.getComputedTextLength?v.getComputedTextLength():iw*.4;
    bpText(g,L,cy,f.label||'·',Math.max(20,iw-vw-10),'bp-fl');
    g.append(sSvg('line',{x1:L,y1:cy+4,x2:R,y2:cy+4,class:'bp-rule'}));
    cy+=13.5});
  // room left over goes to how it works, which is what a tall card was missing
  const left=lines-fN;
  if(p.how&&left>=2){cy+=3;cy+=bpWrap(g,L,cy,p.how,iw,Math.min(5,left),'bp-howt',13)*13}
  if(insN)bpText(g,L,cy+1,'⊂ '+inside,iw,'bp-insidet');
  const k=bpKids(p).length,deep=bpCount(p.parts);
  const ft=filling?'◌ filling in…':k?'⊕ '+k+' inside'+(deep>k?' · '+deep+' in all':''):thin?'· little known yet':(p.evidence?'⌖ record':'');
  bpText(g,L,foot,ft,iw,'bp-more'+(filling?' bp-fillt':thin?' bp-thint':''));
  bpBadge(g,p,x+w-12,y+12);
  return {p,g,box:[x,y,w,h],anchor:[x+w,y+h/2],left:[x,y+h/2]};
}
/* ---------- flow: a process, in order ---------- */
function bpFlow(world,node,kids,W,H,st){
  const out=[],n=kids.length;
  const few=n<=4;
  const gap=W<560?16:34,bw=W<560?W-56:Math.max(150,Math.min(few?270:240,(W-48-gap*(few?n-1:3))/(few?Math.max(n,3):4)));
  const rowsGuess=Math.ceil(n/Math.max(1,Math.floor((W-40+gap)/(bw+gap))));
  const bh=W<560?132:Math.max(96,Math.min(few?170:150,(H-60)/Math.max(1,rowsGuess)-44));
  const per=Math.max(1,Math.min(n,Math.floor((W-40+gap)/(bw+gap))));
  const rows=Math.ceil(n/per),rowH=bh+(per===1?20:44);
  const total=rows*rowH-(rowH-bh),y0=Math.max(46,(H-total)/2-6);
  st.needH=total+70;      // a narrow sheet scrolls, so a long flow asks for the height it needs
  const svg=bpSvgOf(world);
  const x0=(W-(per*bw+(per-1)*gap))/2;
  const pos=[];
  kids.forEach((p,i)=>{const r=Math.floor(i/per);let c=i%per;if(r%2)c=per-1-c;   // a snake: the next row comes back
    pos.push([x0+c*(bw+gap),y0+r*rowH])});
  kids.forEach((p,i)=>{if(!i)return;
    const [ax,ay]=pos[i-1],[bx,by]=pos[i];let d;
    if(ay===by){const fwd=bx>ax;d=fwd?`M${ax+bw} ${ay+bh/2}H${bx}`:`M${ax} ${ay+bh/2}H${bx+bw}`}
    else d=`M${ax+bw/2} ${ay+bh}V${by}`;
    world.append(sSvg('path',{d,class:'bp-flow','marker-end':bpId(svg,'a')}))});
  kids.forEach((p,i)=>out.push(bpBox(world,p,i,st,pos[i][0],pos[i][1],bw,bh)));
  return out;
}

/* ---------- how it works: what flows between the parts of this level ----------
   A link between two parts deeper down counts for the parts of THIS level that hold them, so
   the top of a jet engine shows air and power moving between its sections even though the
   links were written between blades and shafts. Each kind is its own line and its own word. */
var BP_FLOW_STYLE={load:['',2.6],power:['10 4',1.8],fluid:['6 3 1.5 3',1.8],heat:['2 3',1.8],air:['1 5',2.2],
  data:['8 3 2 3',1.6],signal:['3 3',1.6],control:['12 3 3 3',1.6],material:['',1.6],money:['5 5',1.6],people:['1.5 3',2]};
function bpFlowEdges(st,kids){
  const own={};kids.forEach(k=>{own[k.id]=k.id;for(const [d] of bpWalkJs(k.parts))own[d.id]=k.id});
  const seen={},out=[];
  (st.sc.links||[]).forEach(l=>{const a=own[l.from],b=own[l.to];if(!a||!b||a===b)return;
    const key=a+'>'+b+'>'+(l.kind||'');if(seen[key]){seen[key].n++;return}
    const e={from:a,to:b,verb:l.verb||'',kind:l.kind||'',n:1};seen[key]=e;out.push(e)});
  return out.slice(0,24);
}
function bpWalkJs(parts,acc){acc=acc||[];(parts||[]).forEach(p=>{acc.push([p]);bpWalkJs(p.parts,acc)});return acc}
function bpFlows(world,node,kids,W,H,st){
  const edges=bpFlowEdges(st,kids),svg=bpSvgOf(world),out=[];
  const used=kids.filter(k=>edges.some(e=>e.from===k.id||e.to===k.id));
  // layers by the longest path from a part nothing flows into; a loop is cut where it closes
  const state={},back=new Set();
  const dfs=u=>{state[u]=1;edges.forEach((e,i)=>{if(e.from!==u)return;
    if(state[e.to]===1)back.add(i);else if(!state[e.to])dfs(e.to)});state[u]=2};
  used.forEach(k=>{if(!state[k.id])dfs(k.id)});
  const layer={};used.forEach(k=>layer[k.id]=0);
  for(let pass=0;pass<used.length;pass++){let moved=false;
    edges.forEach((e,i)=>{if(!back.has(i)&&layer[e.to]<layer[e.from]+1){layer[e.to]=layer[e.from]+1;moved=true}});
    if(!moved)break}
  const cols=[];used.forEach(k=>{(cols[layer[k.id]]=cols[layer[k.id]]||[]).push(k)});
  const live=cols.filter(Boolean),narrow=W<560;
  // the layers run left to right and wrap into rows, the next row coming back (a snake), so
  // a long chain stays readable instead of shrinking ten boxes into one line
  const gx=narrow?0:64,minW=narrow?W-60:170;
  const per=narrow?1:Math.max(1,Math.min(live.length,Math.floor((W-40+gx)/(minW+gx))));
  const bw=narrow?W-60:Math.min(230,(W-40-gx*(per-1))/per),bh=56,gy=12,rowGap=narrow?30:46;
  const rows=[];live.forEach((col,i)=>{(rows[Math.floor(i/per)]=rows[Math.floor(i/per)]||[]).push(col)});
  const rowH=rows.map(r=>Math.max(...r.map(c=>c.length))*(bh+gy)-gy);
  const total=rowH.reduce((a,b)=>a+b,0)+rowGap*(rows.length-1);
  const pos={};let ry=Math.max(18,(H-34-total)/2);
  rows.forEach((r,ri)=>{
    const x0=(W-(r.length*bw+(r.length-1)*gx))/2;
    r.forEach((col,ci)=>{const c=ri%2?r.length-1-ci:ci;
      const top=ry+(rowH[ri]-(col.length*(bh+gy)-gy))/2;
      col.forEach((k,ki)=>{pos[k.id]=[x0+c*(bw+gx),top+ki*(bh+gy)]})});
    ry+=rowH[ri]+rowGap});
  st.needH=ry+40;
  const words=edges.length<=6;
  edges.forEach((e,i)=>{
    const [ax,ay]=pos[e.from],[bx,by]=pos[e.to];const sty=BP_FLOW_STYLE[e.kind]||['4 4',1.4];
    const acx=ax+bw/2,acy=ay+bh/2,bcx=bx+bw/2,bcy=by+bh/2,dx=bcx-acx,dy=bcy-acy;
    let s1,s2,n1,n2;
    if(Math.abs(dx)>=Math.abs(dy)*1.4&&Math.abs(dx)>bw*.6){const r=dx>0?1:-1;
      s1=[acx+r*bw/2,acy];s2=[bcx-r*bw/2,bcy];n1=[r,0];n2=[-r,0]}
    else if(Math.abs(dy)>bh*.6){const r=dy>0?1:-1;
      s1=[acx,acy+r*bh/2];s2=[bcx,bcy-r*bh/2];n1=[0,r];n2=[0,-r]}
    else{s1=[acx+bw/2,acy];s2=[bcx+bw/2,bcy];n1=[1,0];n2=[1,0]}   // side by side: out and back round
    const k=Math.max(30,Math.min(90,Math.hypot(dx,dy)/2.5))+(i%3)*6;
    const c1=[s1[0]+n1[0]*k,s1[1]+n1[1]*k],c2=[s2[0]+n2[0]*k,s2[1]+n2[1]*k];
    const d=`M${s1[0]} ${s1[1]}C${c1[0]} ${c1[1]} ${c2[0]} ${c2[1]} ${s2[0]} ${s2[1]}`;
    const path=sSvg('path',{d,class:'bp-fl-line k-'+(e.kind||'none'),'marker-end':bpId(svg,'a'),'data-from':e.from,'data-to':e.to});
    if(sty[0])path.setAttribute('stroke-dasharray',sty[0]);path.setAttribute('stroke-width',sty[1]);
    world.append(path);
    const word=(e.kind?e.kind+(e.verb?' · ':''):'')+(e.verb||'')+(e.n>1?' ×'+e.n:'');
    // the midpoint of the curve; crowded, a word shows with the part you point at
    const mx=(s1[0]+3*c1[0]+3*c2[0]+s2[0])/8,my=(s1[1]+3*c1[1]+3*c2[1]+s2[1])/8;
    if(word)world.append(sSvg('text',{x:mx,y:my-5,'text-anchor':'middle','class':'bp-fl-word'+(words?' on always':''),'data-from':e.from,'data-to':e.to},word));
  });
  used.forEach((k,i)=>{const [x,y]=pos[k.id];
    const g=bpPartG(world,k,i,st);g.append(sSvg('rect',{x,y,width:bw,height:bh,rx:6,class:'bp-fill'}));
    bpShape(g,'rect',{x,y,width:bw,height:bh,rx:6},k);
    bpText(g,x+10,y+21,k.name,bw-20,'bp-name');
    bpText(g,x+10,y+39,bpSub(k)||k.role||'',bw-20,'bp-subt');
    out.push({p:k,g,box:[x,y,bw,bh],anchor:[x+bw,y+bh/2],left:[x,y+bh/2]})});
  // the key: each kind on the sheet, with its own line
  const kinds=[...new Set(edges.map(e=>e.kind).filter(Boolean))];
  const left=kids.length-used.length;
  let kx=18;const ky=H-14;
  kinds.forEach(kd=>{const sty=BP_FLOW_STYLE[kd];
    const ln=sSvg('line',{x1:kx,y1:ky-4,x2:kx+22,y2:ky-4,class:'bp-fl-line k-'+kd});
    if(sty[0])ln.setAttribute('stroke-dasharray',sty[0]);ln.setAttribute('stroke-width',sty[1]);world.append(ln);
    const t=bpText(world,kx+27,ky,kd,0,'bp-tiny');kx+=27+(t.getComputedTextLength?t.getComputedTextLength():40)+14});
  const tail=[edges.length>6?(bpHover()?'point at a part to read its flows':'tap a part to read its flows'):'',
    left>0?left+' part'+(left===1?'':'s')+' with no known flow':''].filter(Boolean).join(' · ');
  if(tail)bpText(world,W-16,ky,tail,0,'bp-tiny','end');
  return out;
}

/* ---------- the title block, as on a drawing: at the foot of the panel ---------- */
function bpTitleBlock(st){
  const el=st.el.info;el.textContent='';
  const node=bpNode(st),n=bpCount(st.sc.parts),dp=bpDepth(st.sc.parts);
  [['Subject',st.sc.subject||st.sc.title||''],['Level',(st.path.length+1)+' of '+dp+' · '+(st.form||'')],
   ['Parts',bpKids(node).length+' here · '+n+' in all'],
   ['Source',st.sc.illustrative?'illustrative, not data':(st.sc.source||'—')]].forEach(([k,v])=>{
    el.append(sEl('span','bp-tbk',k),sEl('span','bp-tbv',v))});
  return el;
}
/* ---------- where you are ---------- */
function bpCrumbs(st){
  const c=st.el.crumbs;c.textContent='';
  const home=sEl('button','bp-crumb'+(st.path.length?'':' on'),st.sc.subject||st.sc.title||'Blueprint');
  home.onclick=()=>bpGo(st,[]);c.append(home);
  let n={parts:st.sc.parts};
  st.path.forEach((id,i)=>{n=bpKids(n).find(p=>p.id===id);if(!n)return;
    c.append(sEl('span','bp-sep','›'));
    const b=sEl('button','bp-crumb'+(i===st.path.length-1?' on':''),n.name);
    const to=st.path.slice(0,i+1);b.onclick=()=>bpGo(st,to);c.append(b)});
  c.append(sEl('span','bp-sp'));
  // two ways to read a level: what it is made of, and what flows between its parts
  const ne=bpFlowEdges(st,bpKids(bpNode(st))).length;
  const pic=bpPicOf(st),canLook=!!pic||bpLooking(st)||(st.live&&!!st.sid);
  if(ne||canLook||bpModelOf(st.sc)){const seg=sEl('span','bp-modes');seg.setAttribute('role','group');
    (!st.path.length&&bpModelOf(st.sc)?[['model','◈ 3D']]:[]).concat([['parts','Parts']]).concat(ne?[['flows','How it works · '+ne]]:[]).concat(canLook?[['look',pic?'Drawing':'◌ Drawing']]:[]).forEach(([m,w])=>{
      const b=sEl('button','bp-mode'+((st.mode||'parts')===m?' on':''),w);b.setAttribute('aria-pressed',String((st.mode||'parts')===m));
      b.onclick=()=>{st.mode=m;st.sel=null;st.peek=null;bpRender(st,'in')};seg.append(b)});
    c.append(seg)}
  // the blueprint as a document of drawing sheets (bpdoc.py): a PDF, or the page itself
  if(st.sid&&!window.STAGE_REPORT){const d=document.createElement('details');d.className='bp-exp';
    const sm=sEl('summary','bp-up','⤓ Export');sm.title='Keep it as a document: a set of drawing sheets';d.append(sm);
    const m=sEl('div','bp-exp-m');
    [['pdf','Document (PDF)','Drawing sheets, ready to print or send'],['html','Web page','The same sheets as one page you can open anywhere']].forEach(([f,w,t])=>{
      const a=document.createElement('a');a.className='bp-exp-a';a.href='/api/stage/scene/'+encodeURIComponent(st.sid)+'/export?format='+f;
      a.setAttribute('download','');a.title=t;a.append(sEl('b','',w),sEl('span','',t));
      a.onclick=()=>{d.open=false;if(typeof toast==='function')toast(f==='pdf'?'Printing the blueprint… it downloads in a moment':'Downloading the blueprint')};m.append(a)});
    // and as a deck or a Word document, with the pictures a phone gets (stagedoc.py)
    if(typeof STAGE_FILES!=='undefined')STAGE_FILES.filter(f=>f[0]!=='pdf').forEach(f=>{const a=document.createElement('a');a.className='bp-exp-a';
      a.href='/api/stage/story/file?format='+f[0]+'&sid='+encodeURIComponent(st.sid);a.setAttribute('download','');a.title=f[2];
      a.append(sEl('b','',f[1]),sEl('span','',f[2]));a.onclick=()=>{d.open=false;if(typeof toast==='function')toast('Making the '+f[1]+' file… it downloads in a moment')};m.append(a)});
    d.append(m);c.append(d)}
  if(st.path.length){const up=sEl('button','bp-up','↥ Up');up.title='Back up one level (Esc)';up.onclick=()=>bpGo(st,st.path.slice(0,-1),'back');c.append(up)}
  // the legend: what a dashed or dotted line means
  const lg=sEl('span','bp-legend');
  [['known','known'],['estimated','estimated'],['unclear','unclear']].forEach(([k,w])=>{
    const s=sEl('span','bp-lg c-'+k);s.append(sEl('i',''),document.createTextNode(w));lg.append(s)});
  c.append(lg);
}
function bpLocator(st){
  const box=st.el.loc;box.textContent='';
  if(!st.path.length)return null;
  const W=150,H=110,svg=sSvg('svg',{viewBox:`0 0 ${W} ${H}`,width:W,height:H});box.append(svg);
  // the top level, small, with the branch you are in lit: you are here
  const root={name:'',parts:st.sc.parts,form:st.sc.form,root:true};
  svg.dataset.uid='bpl';
  const g=sSvg('g',{class:'bp-world bp-mini'});svg.append(g);
  const fake={sc:st.sc,path:[],sel:null};
  try{const L=(st.sc.form==='tower'?bpTower:st.sc.form==='flow'?bpFlow:bpExploded)(g,root,bpKids(root),W*4,H*4,fake);
    g.setAttribute('transform','scale(.25)');
    L.forEach(it=>{if(it.p.id===st.path[0])it.g.classList.add('here')});
  }catch(e){}
  box.append(sEl('div','bp-loc-t','You are here: '+st.path.length+' level'+(st.path.length===1?'':'s')+' in'));
  return box;
}
/* ---------- the drawing: a picture of the real thing, in blueprint ink (bppicture.py) ---------- */
function bpPicOf(st){   // the level's own picture, else the nearest one above it
  let n={parts:st.sc.parts},pic=st.sc.picture||null;
  for(const id of st.path){n=bpKids(n).find(p=>p.id===id);if(!n)break;if(n.picture)pic=n.picture}
  return pic}
function bpLooking(st){return !!st.sc.looking&&Date.now()/1000<st.sc.looking}
function bpCredit(pic){
  const cap=sEl('figcaption','bp-cred');
  if(pic.made==='drawn'){cap.textContent='Illustrative drawing by '+(pic.credit||'an image model')+'. It may not match the real thing.';return cap}
  cap.append(document.createTextNode([pic.title,pic.credit,pic.licence].filter(Boolean).join(' · ')+' · '));
  if(pic.page&&!window.STAGE_STILL){const a=document.createElement('a');a.href=pic.page;a.target='_blank';a.rel='noopener noreferrer';a.textContent='Wikimedia Commons';cap.append(a)}
  else cap.append(document.createTextNode('Wikimedia Commons'));
  return cap}
function bpImg(pic,name){const img=document.createElement('img');img.src=pic.url||'';img.alt='Drawing of '+(name||'it');
  img.decoding='async';img.referrerPolicy='no-referrer';return img}
function bpThumb(pic,name){const b=sEl('button','bp-thumb'+(pic.made==='drawn'?' drawn':''));b.title='See the drawing';
  b.append(bpImg(pic,name),sEl('span','bp-thumb-t','▣ Drawing ›'));return b}
function bpLook(st){
  const {draw,svg}=st.el;svg.style.display='none';
  const box=sEl('div','bp-look');draw.append(box);
  const node=bpNode(st),pic=bpPicOf(st),kids=bpKids(node);
  if(!pic){
    box.append(sEl('div','bp-look-none',bpLooking(st)?'◌ Looking for a free drawing of it…':'No free drawing of this was found.'));
    if(!bpLooking(st)&&st.live&&st.sid)box.append(bpDrawBtn(st,'✎ Draw one'));
    return}
  const fig=sEl('figure','bp-fig'+(pic.made==='drawn'?' drawn':'')+(st.orig?' orig':''));
  const img=bpImg(pic,node.name||st.sc.subject);
  img.onerror=()=>{fig.replaceWith(sEl('div','bp-look-none bp-fail','The drawing could not be loaded.'))};
  fig.append(img,bpCredit(pic));box.append(fig);
  // the parts of this level beside it, numbered: the picture cannot be pointed at reliably
  if(kids.length){const ol=sEl('ol','bp-look-parts');
    kids.forEach(k=>{const li=sEl('li','');const b=sEl('button','bp-in-b',k.name);
      b.onclick=()=>{st.sel=k.id;bpSpec(st)};li.append(b);ol.append(li)});box.append(ol)}
  if(!window.STAGE_REPORT){const acts=sEl('div','bp-look-acts');
    if(pic.made!=='drawn'){const o=sEl('button','bp-mode',st.orig?'Blueprint ink':'Original colours');
      o.onclick=()=>{st.orig=!st.orig;bpRender(st,'')};acts.append(o)}
    if(st.live&&st.sid)acts.append(bpDrawBtn(st,pic.made==='drawn'?'✎ Draw again':'✎ Draw one instead'));
    box.append(acts)}
}
/* a drawing made on the person's tap with this machine's image engine; the scene comes back on stage_fill */
function bpDrawBtn(st,w){
  const b=sEl('button','bp-open',w);b.title='Draw it with this machine\'s image engine. It is illustrative.';
  b.onclick=async()=>{b.disabled=true;b.textContent='✎ Drawing…';
    try{const r=await fetch('/api/stage/draw',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({id:st.sid,part:st.path.length?st.path[0]:''})});
      const j=await r.json().catch(()=>({}));if(!r.ok)throw new Error(j.error||('HTTP '+r.status))}
    catch(e){b.disabled=false;b.textContent=w;if(typeof toast==='function')toast('Could not draw it: '+e.message)}};
  return b}
/* ---------- the spec panel: what the part under your finger is ---------- */
function bpSpec(st){
  const el=st.el.spec;el.textContent='';
  const node=bpNode(st),kids=bpKids(node);
  const id=st.peek||st.sel,p=id?kids.find(k=>k.id===id):null;
  if(!p){
    el.append(sEl('div','bp-k',(st.path.length?'Inside ':'Blueprint · ')+(st.path.length?'':'')+kids.length+' parts'+(st.path.length?'':' · '+bpDepth(st.sc.parts)+' levels deep')));
    el.append(sEl('div','bp-h',node.name||st.sc.subject));
    if(node.root&&st.sc.caption)el.append(sEl('p','bp-role',st.sc.caption));
    if(node.role)el.append(sEl('p','bp-role',node.role));
    if(node.root)bpFillNote(st,el);
    bpAbout(el,node);
    if((node.facts||[]).length){el.append(sEl('div','bp-k2 bp-k2b',node.root?'Key numbers':'Numbers'));bpFacts(el,node.facts)}
    const un=(node.root?st.sc.unknowns:node.unknowns)||[];
    if(un.length){el.append(sEl('div','bp-k2','Still unclear'));const u=sEl('ul','bp-unk');un.forEach(x=>u.append(sEl('li','',x)));el.append(u)}
    const hint=sEl('p','bp-hint',bpHover()?'Point at a part to read it. Click to open it.':'Tap a part to read it. Tap again to open it.');
    el.append(hint);
    if(!node.root&&node.evidence)el.append(sEl('div','bp-ev',node.evidence));
    bpPanelFoot(st,el);
    return;
  }
  const i=kids.indexOf(p);
  const k=sEl('div','bp-k','Part '+(i+1)+' of '+kids.length+' · ');
  const c=sEl('span','bp-cert c-'+(p.certainty||'known'),BP_CERT_WORD[p.certainty||'known']);k.append(c);el.append(k);
  el.append(sEl('div','bp-h',p.name));
  if(p.status&&BP_STATUS[p.status]){const [ic,w,col]=BP_STATUS[p.status];
    const s=sEl('span','bp-status',ic+' '+w);s.style.color=col;s.style.borderColor=col;el.append(s)}
  if(p.role)el.append(sEl('p','bp-role',p.role));
  if(p.picture&&bpKids(p).length){const t=bpThumb(p.picture,p.name);
    t.onclick=()=>{st.mode='look';bpOpen(st,p)};el.append(t)}
  if(bpIsFilling(st,p))el.append(sEl('p','bp-note bp-fillt','◌ Filling this part in. It updates here when it lands.'));
  else{const f=bpFailed(st,p);
    if(f)el.append(sEl('p','bp-note','Couldn\'t fill this part in: '+f.why));
    else if(bpThin(p))el.append(sEl('p','bp-note','Only a little is known about this part.'))}
  bpAbout(el,p);
  if(p.from!=null||p.to!=null){
    const u=st.sc.unit?' '+st.sc.unit:'';
    bpFacts(el,[{label:'from',value:bpFmt(p.from),unit:u.trim()},{label:'to',value:bpFmt(p.to),unit:u.trim()}].concat(p.facts||[]));
  }else bpFacts(el,p.facts);
  if((p.unknowns||[]).length){el.append(sEl('div','bp-k2','Still unclear'));const u=sEl('ul','bp-unk');p.unknowns.forEach(x=>u.append(sEl('li','',x)));el.append(u)}
  if(bpKids(p).length){el.append(sEl('div','bp-k2 bp-k2b','Inside'));const u=sEl('ul','bp-in-list');
    bpKids(p).forEach(c=>{const li=sEl('li','');const b=sEl('button','bp-in-b',c.name);
      b.onclick=()=>{bpOpen(st,p);setTimeout(()=>{st.sel=c.id;bpSpec(st);bpMark(st)},460)};
      li.append(b);if(c.role)li.append(sEl('span','bp-in-r',c.role));u.append(li)});el.append(u)}
  if(p.evidence)el.append(sEl('div','bp-ev',p.evidence));
  if(p.source)el.append(typeof stageSource==='function'?stageSource(p.source):sEl('div','st-src','Source: '+p.source));
  const n=bpKids(p).length;
  const acts=sEl('div','bp-acts');
  if(n){const b=sEl('button','bp-open','Open inside · '+n+' part'+(n===1?'':'s')+' ›');b.onclick=()=>bpOpen(st,p);acts.append(b)}
  else if(st.live&&st.seq&&typeof stageDeeper==='function'){
    const b=sEl('button','bp-open','⤵ Take this apart');b.title='Ask for this part as its own blueprint';
    b.onclick=()=>stageDeeper(st.seq,p.id);acts.append(b)}
  else if(p.evidence)acts.append(sEl('span','bp-bottom','This is a record: the bottom of it.'));
  // the story's chat beside the Stage: ask about this part in words (24w-stagechat.js)
  if(st.live&&typeof stageAskAbout==='function'){const a=sEl('button','bp-more-b','✦ Ask about this');
    a.title='Ask your agent about '+p.name+' in the chat beside the Stage';a.onclick=()=>stageAskAbout(p.name);acts.append(a)}
  el.append(acts);
  bpPanelFoot(st,el,p);
}
/* What the panel ends on: how this part depends on others, where you are, the title block. */
function bpPanelFoot(st,el,p){
  const name=id=>{const x=bpFind(st.sc.parts,id);return x?x.name:id};
  const here=new Set(bpKids(bpNode(st)).map(k=>k.id));
  const ls=(st.sc.links||[]).filter(l=>p?(l.from===p.id||l.to===p.id):(here.has(l.from)||here.has(l.to)));
  if(ls.length){el.append(sEl('div','bp-k2 bp-k2b','How it connects'));const u=sEl('ul','bp-conn');
    ls.slice(0,8).forEach(l=>u.append(sEl('li','',name(l.from)+' '+(l.verb||'→')+' '+name(l.to))));el.append(u)}
  const loc=bpLocator(st);if(loc)el.append(loc);
  el.append(bpTitleBlock(st));
}
/* how it works, what it is made of, its limits: the three things a name never says */
function bpAbout(el,p){
  if(p.how){el.append(sEl('div','bp-k2 bp-k2b','How it works'));el.append(sEl('p','bp-detail',p.how))}
  if((p.steps||[]).length){if(!p.how)el.append(sEl('div','bp-k2 bp-k2b','How it works'));
    const ol=sEl('ol','bp-steps');p.steps.forEach(x=>ol.append(sEl('li','',x)));el.append(ol)}
  if(p.like)el.append(sEl('p','bp-like','≈ '+p.like));
  if(p.detail)el.append(sEl('p','bp-detail',p.detail));
  if(p.made_of){el.append(sEl('div','bp-k2 bp-k2b','Made of'));el.append(sEl('p','bp-detail',p.made_of))}
  if(p.limits){el.append(sEl('div','bp-k2','Limits'));el.append(sEl('p','bp-detail',p.limits))}
}
/* where the filling in is: how many parts landed, looked up or not, and which could not */
function bpFillNote(st,el){
  const f=st.sc.fill;if(!f)return;
  const going=bpFillingIds(st.sc).length,done=(f.done||[]).length,bad=(f.failed||[]).length;
  const all=done+bad+going;
  let w=going?'◌ Filling in '+(done+bad)+' of '+all+' parts…':'Filled in '+done+' of '+all+' parts';
  if(f.looked_up)w+=' · '+f.looked_up+' look-up'+(f.looked_up===1?'':'s');
  else if(done&&!going)w+=' · from what the model knew, nothing looked up';
  el.append(sEl('p','bp-note'+(going?' bp-fillt':''),w));
}
function bpFacts(el,facts){
  if(!(facts||[]).length)return;
  const dl=sEl('dl','bp-facts');
  facts.forEach(f=>{if(f.value===''||f.value==null)return;dl.append(sEl('dt','',f.label||'·'),sEl('dd','',bpVal(f)))});
  el.append(dl);
}
function bpPeek(st){
  const el=st.el.peek;el.textContent='';
  const p=st.sel&&bpNarrow(st)?bpKids(bpNode(st)).find(k=>k.id===st.sel):null;
  el.hidden=!p;if(!p)return;
  // never over the part it is about: low on the drawing, the sheet sits at the top
  const it=(st.items||[]).find(x=>x.p.id===p.id),H=st.el.draw.clientHeight||1;
  el.classList.toggle('up',!!it&&(it.box[1]+it.box[3]/2)>H*.55);
  const top=sEl('div','bp-peek-h');top.append(sEl('b','',p.name));
  if(p.status&&BP_STATUS[p.status]){const [ic,w,col]=BP_STATUS[p.status];const s=sEl('span','bp-status',ic+' '+w);s.style.color=col;s.style.borderColor=col;top.append(s)}
  el.append(top);
  const f=(p.facts||[])[0];
  el.append(sEl('div','bp-peek-r',p.role||(f?(f.label+' '+bpVal(f)):'')));
  const acts=sEl('div','bp-acts');
  const n=bpKids(p).length;
  if(n){const b=sEl('button','bp-open','Open inside · '+n+' ›');b.onclick=()=>bpOpen(st,p);acts.append(b)}
  // only the scene scrolls: scrollIntoView would scroll the Stage's own room too
  const more=sEl('button','bp-more-b','Details ↓');more.onclick=()=>st.art.scrollTo({top:st.el.spec.offsetTop-8,behavior:stageReduced()?'auto':'smooth'});
  acts.append(more);
  const x=sEl('button','bp-x','✕');x.setAttribute('aria-label','Close');x.onclick=()=>{st.sel=null;bpSpec(st);bpMark(st)};acts.append(x);
  el.append(acts);
}
function bpMark(st){
  bpPeek(st);
  const id=st.peek||st.sel;
  st.el.svg.classList.toggle('bp-focus',!!id);
  (st.items||[]).forEach(it=>it.g.classList.toggle('on',it.p.id===id));
  st.el.svg.querySelectorAll('.bp-link,.bp-verb,.bp-fl-line[data-from],.bp-fl-word').forEach(l=>l.classList.toggle('on',l.classList.contains('always')||(!!id&&(l.dataset.from===id||l.dataset.to===id))));
}

/* ---------- moving through it ---------- */
function bpTap(st,p,e){
  bpTourStop(st);
  const kids=bpKids(p).length;
  // a mouse reads by pointing, so a click opens; a finger reads by the first tap
  if(kids&&(st.sel===p.id||(e&&e.pointerType==='mouse')||bpHover())){bpOpen(st,p);return}
  st.sel=st.sel===p.id&&!kids?null:p.id;st.peek=null;bpSpec(st);bpMark(st);
}
function bpOpen(st,p){
  if(!bpKids(p).length)return;
  const it=(st.items||[]).find(x=>x.p.id===p.id),world=st.el.svg.querySelector('.bp-world');
  const go=()=>{st.path=st.path.concat(p.id);st.sel=null;st.peek=null;bpRender(st,'in');bpFocusFirst(st)};
  if(!it||!world||stageReduced()){go();return}
  // the drawing flies into the part, then the part's own drawing comes up
  const W=+st.el.svg.getAttribute('width'),H=+st.el.svg.getAttribute('height');
  const [x,y,w,h]=it.box,s=Math.min(6,Math.max(1.6,Math.min(W/Math.max(w,30),H/Math.max(h,30))*.7));
  world.style.transformOrigin=(x+w/2)+'px '+(y+h/2)+'px';
  world.style.transform=`translate(${W/2-(x+w/2)}px,${H/2-(y+h/2)}px) scale(${s})`;
  world.classList.add('bp-dive');
  setTimeout(go,420);
}
function bpGo(st,path,how){bpTourStop(st);const was=st.path.length;st.path=path;st.sel=null;st.peek=null;
  bpRender(st,how||(path.length<was?'back':'in'));bpFocusFirst(st)}
function bpFocusFirst(st){try{if(st.art.contains(document.activeElement)){const g=st.el.svg.querySelector('.bp-p');if(g)g.focus({preventScroll:true})}}catch(e){}}
function bpKey(st,e){
  if(e.key==='Escape'&&st.path.length){e.preventDefault();e.stopPropagation();bpGo(st,st.path.slice(0,-1),'back');return}
  const gs=[...st.el.svg.querySelectorAll('.bp-p')];const i=gs.indexOf(document.activeElement);
  if(i<0)return;
  if(e.key==='Enter'||e.key===' '){e.preventDefault();e.stopPropagation();
    const p=bpKids(bpNode(st)).find(k=>k.id===gs[i].dataset.id);if(p){if(bpKids(p).length)bpOpen(st,p);else{st.sel=p.id;bpSpec(st);bpMark(st)}}return}
  const d={ArrowRight:1,ArrowDown:1,ArrowLeft:-1,ArrowUp:-1}[e.key];
  if(d){e.preventDefault();e.stopPropagation();gs[(i+d+gs.length)%gs.length].focus()}
}

/* ---------- the tour: while the story plays, each part is pointed out in turn ---------- */
function bpTourMs(sc){return Math.min(14000,(sc.parts||[]).length*1700+1200)}
function bpTour(st){
  const kids=bpKids(bpNode(st));let i=0;
  const step=()=>{if(!st.art.isConnected||typeof STAGE==='undefined'||!STAGE.playing){bpTourStop(st);return}
    if(i>=kids.length){st.peek=null;bpSpec(st);bpMark(st);return}
    st.peek=kids[i++].id;bpSpec(st);bpMark(st);st.tour=setTimeout(step,1700)};
  st.tour=setTimeout(step,900);
}
function bpTourStop(st){if(st.tour){clearTimeout(st.tour);st.tour=null}}

/* ---------- X-ray: this machine's own record of an answer or a run, as a blueprint ---------- */
async function stageXray(q,label,from){
  let d;
  try{d=await apiJSON('/api/stage/xray?'+new URLSearchParams(q).toString())}
  catch(e){toast('could not X-ray it: '+(e.message||e));return}
  if(!d||!d.scene){toast('could not X-ray it: '+((d&&d.error)||'no record'));return}
  STAGE.cur={cid:q.conversation||d.conversation_id||'',answer_to:'xray:'+(q.answer_to||q.run||''),
    question:label||d.scene.subject||'',parent:null,deeper:{},versions:[],xray:q};
  STAGE.scenes=[{id:'xray',seq:1,scene:d.scene}];STAGE.at=0;STAGE.tab='now';STAGE.held=Date.now()+600000;
  if((from||stageIsBeside())&&stageBeside(from))return stagePaint();          // beside the chat it was pressed in (24lb)
  const w=typeof WM!=='undefined'&&WM.wins.get('stage');
  if(w){focusWin(w);stagePaint()}else openApp('stage');
}
function xrayButton(q,label){
  const b=sEl('button','xray-btn','⌖ X-ray');
  b.title='Take this apart: who did what, every decision the gate made, what it cost';
  b.onclick=e=>{e.stopPropagation();stageXray(q,label,b)};return b;
}
/* It goes in the row with Copy and Try again (10i chatBar takes it in when that row is made later). */
function xrayPut(msgEl,b){(msgEl.querySelector(':scope>.mbar')||msgEl).append(b)}
/* Chat: an X-ray under each answer, for the question it answers. */
function xrayAttach(cid){
  if(!cid||typeof feed==='undefined'||!feed)return;
  feed.querySelectorAll('.msg.user[data-mid]').forEach(u=>{
    let a=u.nextElementSibling;
    while(a&&!a.classList.contains('assistant')&&!a.classList.contains('user'))a=a.nextElementSibling;
    if(!a||!a.classList.contains('assistant')||a.querySelector('.xray-btn'))return;
    xrayPut(a,xrayButton({conversation:cid,answer_to:u.dataset.mid},'X-ray · '+(u.textContent||'').trim().slice(0,80)));
  });
}
/* A turn that just ended has no message id on the page yet: its X-ray asks for the last one. */
async function xrayLive(cid,msgEl){
  if(!cid||!msgEl||msgEl.querySelector('.xray-btn'))return;
  // pinned to this question now, so a later turn in the chat never changes what it opens
  let mid='';try{const d=await apiJSON('/api/conversations/'+encodeURIComponent(cid));
    const us=(d.messages||[]).filter(m=>m.role==='user');mid=us.length?us[us.length-1].id:''}catch(e){}
  if(!msgEl.isConnected||msgEl.querySelector('.xray-btn'))return;
  xrayPut(msgEl,xrayButton(mid?{conversation:cid,answer_to:mid}:{conversation:cid},'X-ray of this answer'));
}

/* ================= the Stage's model: a thing or a place, built in 3D on the sheet =================
   stage.py's `model` kind (and a blueprint's `model`) is the closed set; this draws it. Asked for
   as "paper style detailed blueprint with brown paper and black lines, a bit animated … projected
   in the air … if I have to build Kyoto with pink leaves and trees I should be able to see them
   coming to life". The agent places solids (a shape, where, how big, what colour); nothing it
   wrote runs. The page inks the plan on the sheet line by line, raises each solid out of the
   paper, lets the colour wash in, and then the place lives: leaves sway, petals fall, water runs.

   Three looks, one model: paper (ink and hatching on brown paper, colour as a wash), blueprint
   (white line on blue) and hologram (lines of light over a projector). The person picks; the
   scene's own `style` is where it starts.

   Seven rules:
   - Every word is text (textContent, SVG text nodes): a label is a model's words.
   - One geometry, two painters. mdlBuild turns solids into faces; the WebGL painter (mdlGL) and
     the still one (mdlStill, an ink drawing in SVG) both draw those faces, so a phone's picture,
     a small machine's screen and reduced motion show the same thing the desk does.
   - Lines are real width: each edge is a quad widened on screen in the vertex shader, because
     WebGL lines are one pixel. An edge is drawn where two faces meet at an angle; the outline
     of a round thing is the back faces pushed out (so a sphere has an edge from every side).
   - Hatching is shade: the fragment shader crosses the unlit side with pen strokes in screen
     space, and a colour is a wash that pools unevenly, never a flat fill.
   - Nothing runs forever. The build plays once; the place lives for MDL_LIFE_S after the last
     touch and then rests on one frame. No frame is drawn while hidden or off the page, and the
     renderer is released when the drawing leaves.
   - A small machine's own screen (liteScreen), reduced motion, the Telegram page and a browser
     with no WebGL get the still drawing.
   - Sized from the layout box (clientWidth), the blueprint's rule.

   Three faces: the GUI is this file; the TUI and the terminal chat print a model in words
   (stage.model_line); SUI is a page like any other and nothing here touches the compositor.

   Loaded after 24l-stage.js and 24v-blueprint.js (sEl, sSvg, stageReduced, bp*); function
   declarations hoist across the bundle, and the Telegram page embeds all three files. */

var MDL_COL={pink:'#f2a3bf',red:'#c4452f',orange:'#de8a3e',gold:'#d6a41f',yellow:'#ead05a',green:'#84b061',
  leaf:'#3f7f4c',teal:'#3a9c95',blue:'#4a7fc9',sky:'#a3cdea',navy:'#2b446f',purple:'#8b63b9',brown:'#7b5337',
  wood:'#a87a4f',stone:'#aaa79c',grey:'#8e9197',white:'#f6f2e7',black:'#51473f',sand:'#e2cd9a',glass:'#a8d5df'};
var MDL_LOOK={
  // drawn and raised on paper like the first, then it comes to life: sky, sunlight, cast shadows, real surfaces
  real:{name:'Real',bg:'#c8a675',paper:[.784,.651,.459],ink:[.125,.094,.063],style:0,lw:1.3,hull:1.15,hatch:.6,real:1},
  paper:{name:'Paper',bg:'#c8a675',paper:[.784,.651,.459],ink:[.125,.094,.063],style:0,lw:1.3,hull:1.15,hatch:.6},
  blueprint:{name:'Blueprint',bg:'#12437b',paper:[.071,.263,.482],ink:[.93,.97,1],style:1,lw:1.15,hull:1.05,hatch:.34},
  hologram:{name:'Hologram',bg:'#02060e',paper:[.008,.024,.055],ink:[.36,.95,1],style:2,lw:1.5,hull:0,hatch:0}};
var MDL_GROUND={grass:'#a9c07a',water:'#7fb3d0',sand:'#dcc58f',snow:'#f2f0e9',stone:'#b4afa3',space:'#1b2540'};
var MDL_WEATHER={petals:{c:'#f7b4ca',n:260,sp:.55,dr:1.3,sz:7},leaves:{c:'#d8842c',n:170,sp:.75,dr:1.5,sz:7},
  snow:{c:'#ffffff',n:340,sp:.5,dr:.6,sz:5},rain:{c:'#c3dcf1',n:420,sp:7,dr:.04,sz:3},
  fireflies:{c:'#ffe68c',n:90,sp:0,dr:1,sz:7,glow:1},sparks:{c:'#ffb24c',n:170,sp:-1.7,dr:.5,sz:5,glow:1}};
var MDL_NATURAL={tree:1,blossom:1,pine:1,palm:1,bamboo:1,bush:1,rock:1,cloud:1,bird:1,person:2,boat:2,car:2};
var MDL_MOVE={cloud:'drift',bird:'orbit',plane:'orbit',water:'flow',boat:'walk',person:'walk',car:'walk'};
var MDL_LIFE_S=40;       // how long the place lives after the last touch, before it rests
var MDL_FIT=20;          // the model is scaled so its longest side is this many units

function mdlRnd(seed){let s=seed%2147483647;if(s<=0)s+=2147483646;return ()=>(s=s*16807%2147483647)/2147483647}
function mdlRGB(c){if(!c)return null;const h=MDL_COL[c]||c;if(!/^#[0-9a-f]{6}$/i.test(h))return null;
  return [parseInt(h.slice(1,3),16)/255,parseInt(h.slice(3,5),16)/255,parseInt(h.slice(5,7),16)/255]}
function mdlHex(rgb){return '#'+rgb.map(x=>('0'+Math.round(Math.max(0,Math.min(1,x))*255).toString(16)).slice(-2)).join('')}
var MDL_KEEP={};         // per drawing: the look you picked and whether it has been built, for a repaint of the Stage
function mdlGLok(){try{const c=document.createElement('canvas');return !!(c.getContext('webgl2')||c.getContext('webgl'))}catch(e){return false}}
function mdlLite(){try{return typeof liteScreen==='function'&&liteScreen()}catch(e){return false}}

/* ---------- a solid, as the simple pieces it is made of ---------- */
/* Each piece: k (box, cone, sph, dome, roof, ring, arch), where its base centre is in the
   solid (x, y, z), its size (w, h, d) and its colour (undefined = the solid's own). A cone
   with n sides and a top ratio tp is every prism, frustum and pyramid. */
function mdlPieces(so){
  const w=so.size[0],h=so.size[1],d=so.size[2],c=so.color||null,P=[],T=so.tiers||0;
  const p=(k,x,y,z,pw,ph,pd,col,o)=>{P.push(Object.assign({k,x,y,z,w:pw,h:ph,d:pd,c:col===undefined?c:col},o||{}))};
  const R=mdlRnd(97+Math.round(w*31+h*17));
  switch(so.shape){
  case 'box':p('box',0,0,0,w,h,d);break;
  case 'cylinder':p('cone',0,0,0,w,h,d,c,{n:so._tp?24:20,tp:so._tp||1,bands:so._bands||0});break;
  case 'cone':p('cone',0,0,0,w,h,d,c,{n:20,tp:0});break;
  case 'pyramid':p('cone',0,0,0,w,h,d,c,{n:4,tp:0});break;
  case 'sphere':p('sph',0,0,0,w,h,d,c,{n:14,m:8});break;
  case 'dome':p('dome',0,0,0,w,h,d,c,{n:14,m:5});break;
  case 'roof':p('roof',0,0,0,w,h,d,c,{tiles:Math.max(3,Math.min(12,Math.round(w/Math.max(h,.01)*1.6)))});break;
  case 'ring':p('ring',0,0,0,w,h,d);break;
  case 'arch':p('arch',0,0,0,w,h,d,c,{th:.16});break;
  case 'tree':p('cone',0,0,0,w*.13,h*.5,w*.13,'wood',{n:6,tp:.75});
    p('sph',0,h*.3,0,w,h*.7,d,c||'green',{leaf:1,n:8,m:5});break;
  case 'blossom':p('cone',0,0,0,w*.12,h*.5,w*.12,'brown',{n:6,tp:.7});
    p('sph',-w*.2,h*.34,w*.06,w*.7,h*.5,d*.7,c||'pink',{leaf:1,n:7,m:4});
    p('sph',w*.22,h*.4,-w*.08,w*.66,h*.48,d*.66,c||'pink',{leaf:1,n:7,m:4});
    p('sph',0,h*.54,w*.12,w*.6,h*.46,d*.6,c||'pink',{leaf:1,n:7,m:4});break;
  case 'pine':p('cone',0,0,0,w*.12,h*.3,w*.12,'wood',{n:6,tp:.8});
    p('cone',0,h*.16,0,w,h*.42,d,c||'leaf',{n:7,tp:0,leaf:1});
    p('cone',0,h*.4,0,w*.74,h*.36,d*.74,c||'leaf',{n:7,tp:0,leaf:1});
    p('cone',0,h*.63,0,w*.48,h*.37,d*.48,c||'leaf',{n:7,tp:0,leaf:1});break;
  case 'palm':p('cone',0,0,0,w*.1,h*.86,w*.1,'wood',{n:6,tp:.6});
    for(let i=0;i<6;i++){const a=i/6*6.2832;p('sph',Math.cos(a)*w*.3,h*.8,Math.sin(a)*w*.3,w*.62,h*.13,w*.24,c||'leaf',{leaf:1,n:6,m:3,r:-a})}break;
  case 'bamboo':for(let i=0;i<3;i++){const ox=(R()-.5)*w*.8,oz=(R()-.5)*d*.8,hh=h*(.75+R()*.25);
      p('cone',ox,0,oz,w*.07,hh,w*.07,c||'green',{n:5,tp:.8});
      p('sph',ox,hh*.72,oz,w*.34,hh*.3,w*.34,'leaf',{leaf:1,n:5,m:3})}break;
  case 'bush':p('sph',-w*.15,0,0,w*.7,h,d*.8,c||'leaf',{leaf:1,n:7,m:4});
    p('sph',w*.2,0,d*.1,w*.6,h*.8,d*.7,c||'leaf',{leaf:1,n:7,m:4});break;
  case 'rock':p('sph',0,-h*.22,0,w,h*1.22,d,c||'stone',{n:6,m:3,rough:.2});break;
  case 'mountain':p('dome',0,0,0,w,h,d,c||'stone',{n:11,m:5,peak:1,rough:.13,snow:h>Math.max(w,d)*.3?.7:2});break;
  case 'cloud':p('sph',-w*.24,0,0,w*.5,h*.8,d*.8,c||'white',{n:8,m:4});
    p('sph',w*.04,h*.1,0,w*.56,h,d,c||'white',{n:8,m:4});
    p('sph',w*.3,0,d*.06,w*.44,h*.7,d*.7,c||'white',{n:8,m:4});break;
  case 'water':p('box',0,0,0,w,Math.max(w,d)*.003,d,c||'blue',{flow:1,plate:1});break;
  case 'path':p('box',0,0,0,w,Math.max(w,d)*.004,d,c||'sand',{plate:1});break;
  case 'house':p('box',0,0,0,w,h*.6,d,c||'white',{windows:2});p('roof',0,h*.6,0,w*1.12,h*.4,d*1.16,'brown',{tiles:7});
    p('box',0,0,d*.5,w*.18,h*.36,w*.02,'wood');break;
  case 'building':p('box',0,0,0,w,h,d,c,{win:T||Math.max(2,Math.min(30,Math.round(h/(Math.min(w,d)*.42))))});break;
  case 'pagoda':{const t=T||3;p('box',0,0,0,w,h*.04,d,'stone');let y=h*.04;const th=h*.78/t;
    for(let i=0;i<t;i++){const s=1-.12*i;p('box',0,y,0,w*.5*s,th*.56,d*.5*s,c||'red');
      p('cone',0,y+th*.56,0,w*.98*s,th*.44,d*.98*s,'black',{n:4,tp:.42,tiles:5});y+=th}
    p('cone',0,y,0,w*.06,h*.15,w*.06,'gold',{n:6,tp:.3});p('sph',0,y+h*.14,0,w*.1,w*.1,w*.1,'gold',{n:6,m:4});break}
  case 'torii':{const dd=Math.min(d,w*.12);
    p('cone',-w*.36,0,0,w*.085,h*.9,w*.085,c||'red',{n:8,tp:.85});p('cone',w*.36,0,0,w*.085,h*.9,w*.085,c||'red',{n:8,tp:.85});
    p('box',0,h*.64,0,w*.86,h*.07,dd*.6,c||'red');p('box',0,h*.85,0,w*1.08,h*.075,dd,c||'red');
    p('box',0,h*.925,0,w*1.18,h*.05,dd*1.25,'black');break}
  case 'bridge':p('arch',0,0,0,w,h,d,c||'red',{th:.26,planks:1});
    p('arch',0,h*.14,d*.47,w,h,d*.05,c||'red',{th:.07});p('arch',0,h*.14,-d*.47,w,h,d*.05,c||'red',{th:.07});break;
  case 'lantern':p('cone',0,0,0,w*.7,h*.1,d*.7,'stone',{n:6,tp:.8});p('cone',0,h*.1,0,w*.22,h*.42,d*.22,'stone',{n:6,tp:.9});
    p('box',0,h*.52,0,w*.5,h*.2,d*.5,c||'gold');p('cone',0,h*.72,0,w,h*.2,d,'stone',{n:4,tp:.1});
    p('sph',0,h*.9,0,w*.16,h*.1,d*.16,'stone',{n:6,m:3});break;
  case 'wall':p('box',0,0,0,w,h*.85,d,c||'white',{courses:2});p('roof',0,h*.85,0,w,h*.15,d*1.6,'black',{tiles:Math.max(4,Math.min(16,Math.round(w/Math.max(h,.01)*1.5)))});break;
  case 'column':p('box',0,0,0,w,h*.06,d,c);p('cone',0,h*.06,0,w*.72,h*.86,d*.72,c,{n:14,tp:.86});p('box',0,h*.92,0,w,h*.08,d,c);break;
  case 'stairs':{const n=T||6;for(let i=0;i<n;i++)p('box',0,0,d/2-d*(i+.5)/n,w,h*(i+1)/n,d/n,c||'stone')}break;
  case 'person':p('box',-w*.17,0,0,w*.26,h*.46,d*.6,'navy');p('box',w*.17,0,0,w*.26,h*.46,d*.6,'navy');
    p('cone',0,h*.46,0,w*.8,h*.34,d*.9,c||'red',{n:4,tp:.82});
    p('box',-w*.5,h*.5,0,w*.16,h*.29,d*.5,c||'red');p('box',w*.5,h*.5,0,w*.16,h*.29,d*.5,c||'red');
    p('sph',0,h*.81,0,h*.17,h*.19,h*.17,'sand',{n:8,m:5});break;
  case 'bird':p('sph',0,0,0,w*.3,h*.6,d,c||'black',{n:6,m:3});p('box',0,h*.34,0,w,h*.08,d*.42,c||'black');break;
  case 'boat':p('cone',0,0,0,w*.8,h*.28,d*.8,c||'wood',{n:4,tp:1.25});
    p('cone',0,h*.28,0,w*.035,h*.72,w*.035,'wood',{n:5,tp:.8});p('box',w*.13,h*.42,0,w*.42,h*.5,w*.012,'white');break;
  case 'car':p('box',0,h*.2,0,w,h*.42,d,c||'red');p('box',-w*.04,h*.62,0,w*.55,h*.38,d*.86,'glass');
    [[-1,-1],[1,-1],[-1,1],[1,1]].forEach(q=>p('sph',q[0]*w*.3,0,q[1]*d*.46,h*.44,h*.44,d*.2,'black',{n:8,m:4}));break;
  case 'plane':p('sph',0,0,0,w,h*.5,d*.14,c||'white',{n:8,m:5});p('box',0,h*.2,0,w*.2,h*.06,d,c||'white');
    p('box',-w*.44,h*.3,0,w*.1,h*.6,d*.02,c||'white');p('box',-w*.44,h*.26,0,w*.1,h*.05,d*.36,c||'white');break;
  case '_poly':P.push({k:'poly',x:0,y:0,z:0,w:1,h,d:1,c,ring:so._ring});break;
  case '_land':(so._rings||[]).forEach(rg=>P.push({k:'poly',x:0,y:0,z:0,w:1,h,d:1,c,ring:rg,plate:1}));break;
  default:p('box',0,0,0,w,h,d);
  }
  return P;
}

/* ---------- a piece as faces ---------- */
/* Vertices round the piece's base centre, faces counter-clockwise seen from outside (checked
   by the signed volume, so a generator only has to be consistent with itself). */
function mdlMesh(pc){
  const v=[],f=[],w=pc.w/2,h=pc.h,d=pc.d/2,k=pc.k;
  const ring=(n,y,rx,rz,ph)=>{const s=v.length;for(let i=0;i<n;i++){const a=(ph||0)+i/n*6.283185;v.push([Math.cos(a)*rx,y,Math.sin(a)*rz])}return s};
  const strip=(b,t,n)=>{for(let i=0;i<n;i++){const j=(i+1)%n;f.push({i:[b+i,t+i,t+j,b+j]})}};
  if(k==='box'){
    [[-1,0,-1],[1,0,-1],[1,0,1],[-1,0,1],[-1,1,-1],[1,1,-1],[1,1,1],[-1,1,1]].forEach(q=>v.push([q[0]*w,q[1]*h,q[2]*d]));
    [[0,1,2,3],[7,6,5,4],[3,2,6,7],[1,0,4,5],[0,3,7,4],[2,1,5,6]].forEach(q=>f.push({i:q}));
    if(pc.win){   // a building's floors and mullions, ruled on its four walls
      const fl=pc.win,line=(a,b,fi)=>{const s=v.length;v.push(a,b);(f[fi].lines=f[fi].lines||[]).push([s,s+1])};
      [[2,-w,d,w,d],[3,w,-d,-w,-d],[4,-w,-d,-w,d],[5,w,d,w,-d]].forEach(q=>{const fi=q[0],x0=q[1],z0=q[2],x1=q[3],z1=q[4];
        for(let j=1;j<fl;j++){const y=h*j/fl;line([x0,y,z0],[x1,y,z1],fi)}
        const L=Math.hypot(x1-x0,z1-z0),cols=Math.max(2,Math.min(9,Math.round(L/(h/fl)/1.1)));
        for(let j=1;j<cols;j++){const u=j/cols;line([x0+(x1-x0)*u,0,z0+(z1-z0)*u],[x0+(x1-x0)*u,h,z0+(z1-z0)*u],fi)}});
    }
  }else if(k==='cone'){
    const n=pc.n||16,tp=pc.tp==null?1:pc.tp,sq=n===4?1.41421:1,ph=n===4?.785398:0;
    const b=ring(n,0,w*sq,d*sq,ph);
    if(tp<.02){const a=v.length;v.push([0,h,0]);for(let i=0;i<n;i++)f.push({i:[b+i,a,b+(i+1)%n]})}
    else{const t=ring(n,h,w*sq*tp,d*sq*tp,ph);strip(b,t,n);const cap=[];for(let i=n-1;i>=0;i--)cap.push(t+i);f.push({i:cap});
      // storeys, ruled round it
      for(let j=1;j<=(pc.bands||0);j++){const u=j/(pc.bands+1),r=1+(tp-1)*u,s0=v.length;
        for(let i=0;i<n;i++){const a=ph+i/n*6.283185;v.push([Math.cos(a)*w*sq*r,h*u,Math.sin(a)*d*sq*r])}
        for(let i=0;i<n;i++)(f[i].lines=f[i].lines||[]).push([s0+i,s0+(i+1)%n])}}
    const bot=[];for(let i=0;i<n;i++)bot.push(b+i);f.push({i:bot});
  }else if(k==='sph'||k==='dome'){
    const n=pc.n||12,m=pc.m||6,dome=k==='dome',rings=[];
    if(dome){for(let j=0;j<m;j++){const a=j/m*1.570796,u=j/m,r=pc.peak?Math.pow(1-u,1.25):Math.cos(a);
        rings.push(ring(n,pc.peak?u*h:Math.sin(a)*h,r*w,r*d,pc.peak?j*.3:0))}
      const top=v.length;v.push([0,h,0]);for(let j=0;j<m-1;j++)strip(rings[j],rings[j+1],n);
      for(let i=0;i<n;i++)f.push({i:[top,rings[m-1]+(i+1)%n,rings[m-1]+i]});
      const bot=[];for(let i=0;i<n;i++)bot.push(rings[0]+i);f.push({i:bot})}
    else{const lo=v.length;v.push([0,0,0]);
      for(let j=1;j<m;j++){const a=-1.570796+j/m*3.141593;rings.push(ring(n,h/2+Math.sin(a)*h/2,Math.cos(a)*w,Math.cos(a)*d))}
      const top=v.length;v.push([0,h,0]);
      for(let i=0;i<n;i++)f.push({i:[lo,rings[0]+i,rings[0]+(i+1)%n]});
      for(let j=0;j<rings.length-1;j++)strip(rings[j],rings[j+1],n);
      const r=rings[rings.length-1];for(let i=0;i<n;i++)f.push({i:[top,r+(i+1)%n,r+i]})}
  }else if(k==='roof'){
    v.push([-w,0,-d],[w,0,-d],[w,0,d],[-w,0,d],[-w,h,0],[w,h,0]);
    [[3,2,5,4],[1,0,4,5],[0,3,4],[2,1,5],[0,1,2,3]].forEach(q=>f.push({i:q}));
  }else if(k==='ring'){
    const n=24,m=8,r=Math.min(h/2,w*.45),R=w-r,q=d/w;
    for(let i=0;i<n;i++){const a=i/n*6.283185;for(let j=0;j<m;j++){const b=j/m*6.283185;
      v.push([(R+r*Math.cos(b))*Math.cos(a),r+r*Math.sin(b),(R+r*Math.cos(b))*Math.sin(a)*q])}}
    for(let i=0;i<n;i++)for(let j=0;j<m;j++){const i2=(i+1)%n,j2=(j+1)%m;f.push({i:[i*m+j,i*m+j2,i2*m+j2,i2*m+j]})}
  }else if(k==='arch'){
    const s=14,th=Math.min(w,h)*(pc.th||.16)*2,ri=Math.max(.02,w-th),hi=Math.max(.02,h-th);
    for(let i=0;i<=s;i++){const a=3.141593-i/s*3.141593,cx=Math.cos(a),sy=Math.sin(a);
      v.push([cx*w,sy*h,d],[cx*w,sy*h,-d],[cx*ri,sy*hi,-d],[cx*ri,sy*hi,d])}
    for(let i=0;i<s;i++)for(let j=0;j<4;j++){const j2=(j+1)%4;f.push({i:[i*4+j,(i+1)*4+j,(i+1)*4+j2,i*4+j2]})}
    f.push({i:[0,1,2,3]},{i:[s*4+3,s*4+2,s*4+1,s*4]});
  }else if(k==='poly'){   // an outline raised into a plate: its top cut into triangles, whose shared edges are never inked
    const rg=pc.ring,n=rg.length;rg.forEach(q=>v.push([q[0],0,q[1]]));rg.forEach(q=>v.push([q[0],h,q[1]]));
    let ar=0;rg.forEach((a,i)=>{const b=rg[(i+1)%n];ar+=a[0]*b[1]-b[0]*a[1]});
    strip(0,n,n);mdlEar(rg).forEach(t=>{const a=rg[t[0]],b=rg[t[1]],c=rg[t[2]];
      if(((b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]))*ar<0)t.reverse();f.push({i:[n+t[2],n+t[1],n+t[0]]},{i:[t[0],t[1],t[2]]})});
  }
  // detail ruled on a face: tiles down a roof, courses along a wall, a window's frame, a deck's planks
  const lerp=(a,b,u)=>[a[0]+(b[0]-a[0])*u,a[1]+(b[1]-a[1])*u,a[2]+(b[2]-a[2])*u];
  const addLine=(fi,a,b)=>{const s0=v.length;v.push(a.slice(),b.slice());(f[fi].lines=f[fi].lines||[]).push([s0,s0+1])};
  const rule=(fi,n,across)=>{const q=f[fi].i;if(q.length!==4)return;const A=v[q[0]],Bq=v[q[1]],C=v[q[2]],D=v[q[3]];
    for(let j=1;j<=n;j++){const u=j/(n+1);if(across)addLine(fi,lerp(A,Bq,u),lerp(D,C,u));else addLine(fi,lerp(A,D,u),lerp(Bq,C,u))}};
  const frameOn=(fi,u0,v0,u1,v1)=>{const q=f[fi].i,A=v[q[0]],Bq=v[q[1]],C=v[q[2]],D=v[q[3]];
    const at=(u,t)=>lerp(lerp(A,Bq,u),lerp(D,C,u),t),c=[at(u0,v0),at(u1,v0),at(u1,v1),at(u0,v1)];
    for(let j=0;j<4;j++)addLine(fi,c[j],c[(j+1)%4])};
  if(pc.tiles&&k==='roof'){rule(0,pc.tiles,true);rule(1,pc.tiles,true);rule(0,1,false);rule(1,1,false)}
  if(pc.tiles&&k==='cone'&&(pc.tp||0)>=.02){const n=pc.n||16;for(let i=0;i<n;i++)rule(i,pc.tiles,false)}
  if(pc.courses&&k==='box')[2,3,4,5].forEach(fi=>rule(fi,pc.courses,false));
  if(pc.windows&&k==='box')[2,3].forEach(fi=>{for(let j=0;j<pc.windows;j++){const u=(j+.5)/pc.windows,hw=.26/pc.windows;frameOn(fi,u-hw,.44,u+hw,.8)}});
  if(pc.planks&&k==='arch')for(let i=1;i<14;i++)addLine(i*4,v[i*4],v[i*4+1]);
  if(pc.rough){const R=mdlRnd(11+v.length*7+Math.round(w*13));v.forEach(p=>{if(p[1]>h*.02||k==='sph'){
    const j=1+(R()-.5)*2*pc.rough;p[0]*=j;p[2]*=1+(R()-.5)*2*pc.rough;if(p[1]<h*.98)p[1]*=1+(R()-.5)*pc.rough}})}
  // outward: a closed mesh wound outward has a positive volume
  let vol=0;f.forEach(fc=>{const a=v[fc.i[0]];for(let t=1;t<fc.i.length-1;t++){const b=v[fc.i[t]],c=v[fc.i[t+1]];
    vol+=a[0]*(b[1]*c[2]-b[2]*c[1])-a[1]*(b[0]*c[2]-b[2]*c[0])+a[2]*(b[0]*c[1]-b[1]*c[0])}});
  if(vol<0)f.forEach(fc=>fc.i.reverse());
  if(pc.snow)f.forEach(fc=>{let y=0;fc.i.forEach(i=>{y+=v[i][1]});if(y/fc.i.length>h*pc.snow)fc.c='white'});
  return {v,f};
}

/* An outline cut into triangles (ear clipping), each wound as the outline is. A ring that
   crosses itself loses a corner and carries on: a map's coast is never worth failing a drawing for. */
function mdlEar(P){
  const n=P.length,idx=[],tri=[];let area=0;
  for(let i=0;i<n;i++){const a=P[i],b=P[(i+1)%n];area+=a[0]*b[1]-b[0]*a[1]}
  for(let i=0;i<n;i++)idx.push(area>0?i:n-1-i);
  const cr=(a,b,c)=>(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]);
  let guard=n*n+8;
  while(idx.length>3&&guard-->0){let cut=false;const m=idx.length;
    for(let i=0;i<m&&!cut;i++){const ia=idx[(i+m-1)%m],ib=idx[i],ic=idx[(i+1)%m],a=P[ia],b=P[ib],c=P[ic];
      if(cr(a,b,c)<=1e-12)continue;
      let inside=false;
      for(let j=0;j<m&&!inside;j++){const q=idx[j];if(q===ia||q===ib||q===ic)continue;const p=P[q];
        inside=cr(a,b,p)>=0&&cr(b,c,p)>=0&&cr(c,a,p)>=0}
      if(inside)continue;
      tri.push(area>0?[ia,ib,ic]:[ic,ib,ia]);idx.splice(i,1);cut=true}
    if(!cut)idx.splice(0,1)}
  if(idx.length===3)tri.push(area>0?[idx[0],idx[1],idx[2]]:[idx[2],idx[1],idx[0]]);
  return tri;
}

/* Normals, and which edges are drawn. A face's normal is Newell's; a corner is shaded with the
   faces round it that turn less than the smoothing angle; an edge is inked where its two faces
   turn more than that, or where it has only one. */
function mdlFinish(mesh,smooth){
  const v=mesh.v,f=mesh.f,cut=smooth===2?.93:smooth?.34:.8;
  f.forEach(fc=>{let x=0,y=0,z=0;const n=fc.i.length;
    for(let a=0;a<n;a++){const p=v[fc.i[a]],q=v[fc.i[(a+1)%n]];x+=(p[1]-q[1])*(p[2]+q[2]);y+=(p[2]-q[2])*(p[0]+q[0]);z+=(p[0]-q[0])*(p[1]+q[1])}
    const l=Math.hypot(x,y,z)||1;fc.n=[x/l,y/l,z/l]});
  // vertices that sit in one place are one corner (a sphere's rings share nothing by index at the poles)
  const key=p=>Math.round(p[0]*500)+','+Math.round(p[1]*500)+','+Math.round(p[2]*500),at={},same=[];
  v.forEach((p,i)=>{const k=key(p);if(at[k]==null)at[k]=i;same[i]=at[k]});
  const round=[];f.forEach((fc,fi)=>fc.i.forEach(i=>{(round[same[i]]=round[same[i]]||[]).push(fi)}));
  mesh.hn=v.map((p,i)=>{const fs=round[same[i]]||[];let x=0,y=0,z=0;fs.forEach(fi=>{x+=f[fi].n[0];y+=f[fi].n[1];z+=f[fi].n[2]});
    const l=Math.hypot(x,y,z)||1;return [x/l,y/l,z/l]});
  const edges={};
  f.forEach((fc,fi)=>{const n=fc.i.length;fc.vn=[];fc.e=[];
    for(let a=0;a<n;a++){const i=same[fc.i[a]],fs=round[i]||[];let x=0,y=0,z=0;
      fs.forEach(g=>{const m=f[g].n;if(m[0]*fc.n[0]+m[1]*fc.n[1]+m[2]*fc.n[2]>=cut){x+=m[0];y+=m[1];z+=m[2]}});
      const l=Math.hypot(x,y,z)||1;fc.vn.push([x/l,y/l,z/l]);
      const j=same[fc.i[(a+1)%n]];if(i===j){fc.e.push(null);continue}
      const ek=i<j?i+'_'+j:j+'_'+i;(edges[ek]=edges[ek]||[]).push([fi,a]);fc.e.push(ek)}});
  mesh.hard={};
  Object.keys(edges).forEach(ek=>{const us=edges[ek];
    if(us.length<2){mesh.hard[ek]=1;return}
    const a=f[us[0][0]].n,b=f[us[1][0]].n;if(a[0]*b[0]+a[1]*b[1]+a[2]*b[2]<cut)mesh.hard[ek]=1});
  mesh.edges=edges;mesh.same=same;
  return mesh;
}

/* ---------- the whole model as faces, in the page's own units ---------- */
function mdlBuild(model){
  const solids=model.solids||[],rnd=mdlRnd(4211),out=[];
  // what stands where, so a grove grows round the temple and beside the river, never through them
  const fixed=solids.map((s,i)=>({i,x:s.at[0],z:s.at[2],rx:s.size[0]/2,rz:s.size[2]/2,
    on:!(s.count>1)&&s.at[1]<s.size[1]*.5&&(s.shape==='water'||s.shape==='path'||s.size[1]>=Math.max(s.size[0],s.size[2])*.08)}));
  solids.forEach((so,si)=>{
    const pieces=mdlPieces(so),n=so.count||1,nat=MDL_NATURAL[so.shape],copies=[],gap=Math.max(so.size[0],so.size[2])*.62;
    const yaw0=(so.turn||0)*Math.PI/180;
    for(let c=0;c<n;c++){
      let x=so.at[0],z=so.at[2],yaw=yaw0,sc=1;
      if(n>1){let tries=0,bad=true;
        while(bad&&tries++<12){x=so.at[0]+(rnd()-.5)*so.spread[0];z=so.at[2]+(rnd()-.5)*so.spread[1];
          bad=copies.some(q=>Math.hypot(q.x-x,q.z-z)<gap)||(so.at[1]<.01&&so.shape!=='boat'&&
            fixed.some(fx=>fx.on&&fx.i!==si&&Math.abs(x-fx.x)<fx.rx+gap*.4&&Math.abs(z-fx.z)<fx.rz+gap*.4))}
        if(nat){yaw+=rnd()*6.2832;if(nat===1)sc=.74+rnd()*.52}}
      copies.push({x,z,yaw,sc});
    }
    const meshes=[];
    // tilt lays it over (90 is on its side, along x before it is turned): it turns about its own
    // middle and is then set back down, so `at` stays where its lowest point is
    const tl=(so.tilt||0)*Math.PI/180,ct=Math.cos(tl),stl=Math.sin(tl),hm=so.size[1]/2;
    const local=pieces.map(pc=>{const m=mdlMesh(pc),cy=Math.cos(pc.r||0),sy=Math.sin(pc.r||0);
      m.v=m.v.map(p=>{let x=p[0]*cy+p[2]*sy+pc.x,y=p[1]+pc.y,z=-p[0]*sy+p[2]*cy+pc.z;
        if(tl){const yy=y-hm;y=x*stl+yy*ct+hm;x=x*ct-yy*stl}
        return [x,y,z]});return m});
    let drop=0;if(tl){drop=1e9;local.forEach(m=>m.v.forEach(p=>{if(p[1]<drop)drop=p[1]}))}
    copies.forEach((cp,ci)=>{pieces.forEach((pc,pi)=>{
      const CY=Math.cos(cp.yaw),SY=Math.sin(cp.yaw),src=local[pi];
      const m={v:src.v.map(p=>{const x=p[0]*cp.sc,y=(p[1]-drop)*cp.sc,z=p[2]*cp.sc;return [x*CY+z*SY+cp.x,y+so.at[1],-x*SY+z*CY+cp.z]}),
        f:ci?src.f.map(fc=>({i:fc.i,lines:fc.lines,c:fc.c})):src.f};
      const round=pc.k==='sph'||pc.k==='dome'||pc.k==='ring'||(pc.k==='cone'&&(pc.n||16)>=10);
      mdlFinish(m,pc.rough?2:round||pc.leaf?1:0);
      m.c=mdlRGB(pc.c);m.leaf=!!pc.leaf;m.flow=!!pc.flow;m.plate=!!pc.plate;
      // which way this copy walks, sails or drives: a person the way it faces, a boat or a car along its length
      m.go=so.shape==='person'?[SY,CY,(ci*.37)%1]:[CY,-SY,(ci*.37)%1];
      m.straight=!round&&!pc.leaf&&!pc.rough&&pc.k!=='arch'&&pc.k!=='poly';
      meshes.push(m)})});
    let lo=[1e9,1e9,1e9],hi=[-1e9,-1e9,-1e9];
    meshes.forEach(m=>m.v.forEach(p=>{for(let a=0;a<3;a++){if(p[a]<lo[a])lo[a]=p[a];if(p[a]>hi[a])hi[a]=p[a]}}));
    out.push({so,i:si,meshes,lo,hi,copies:copies.map(cp=>({p:[cp.x,so.at[1],cp.z],yaw:cp.yaw,sc:cp.sc})),flat:hi[1]-lo[1]<Math.max(hi[0]-lo[0],hi[2]-lo[2])*.03,
      move:so.move||MDL_MOVE[so.shape]||''});
  });
  // fit: the longest side becomes MDL_FIT, the middle of the plan the origin, the lowest point the
  // sheet. Mountains, clouds and what flies are a backdrop: the eye frames what stands in front of them.
  let lo=[1e9,1e9,1e9],hi=[-1e9,-1e9,-1e9];
  const back={mountain:1,cloud:1,bird:1,plane:1},front=out.filter(s=>!back[s.so.shape]);
  (front.length?front:out).forEach(s=>{for(let a=0;a<3;a++){if(s.lo[a]<lo[a])lo[a]=s.lo[a];if(s.hi[a]>hi[a])hi[a]=s.hi[a]}});
  // lines ruled on the sheet or in the air (a chart's grid, a map's graticule, a journey's arcs):
  // the ones drawn with the plan count towards the room the drawing takes
  const lines=(model.lines||[]).map(l=>({late:!!l.late,p:l.p.map(q=>[q[0],q[1],q[2]])}));
  lines.forEach(l=>{if(!l.late)l.p.forEach(q=>{for(let a=0;a<3;a++){if(q[a]<lo[a])lo[a]=q[a];if(q[a]>hi[a])hi[a]=q[a]}})});
  if(lo[0]>hi[0]){lo=[0,0,0];hi=[1,1,1]}
  const ext=Math.max(hi[0]-lo[0],hi[2]-lo[2],(hi[1]-lo[1])*1.05,.001),k=MDL_FIT/ext;
  const cx=(lo[0]+hi[0])/2,cz=(lo[2]+hi[2])/2,y0=Math.min(lo[1],0);
  const fit=p=>{p[0]=(p[0]-cx)*k;p[1]=(p[1]-y0)*k;p[2]=(p[2]-cz)*k};
  out.forEach(s=>{s.meshes.forEach(m=>m.v.forEach(fit));fit(s.lo);fit(s.hi);s.copies.forEach(cp=>fit(cp.p));
    s.c=[(s.lo[0]+s.hi[0])/2,s.lo[1],(s.lo[2]+s.hi[2])/2]});
  lines.forEach(l=>l.p.forEach(fit));
  const W=(hi[0]-lo[0])*k,H=(hi[1]-y0)*k,D=(hi[2]-lo[2])*k;
  let far=0;out.forEach(s=>{far=Math.max(far,Math.hypot(Math.max(Math.abs(s.lo[0]),Math.abs(s.hi[0])),Math.max(Math.abs(s.lo[2]),Math.abs(s.hi[2]))))});
  return {solids:out,lines,W,H,D,R:Math.max(Math.hypot(W,D)/2,H*.5,2),far:Math.max(far,2),k};
}

/* the order things are inked and raised: the ground first, then outward from the middle */
function mdlOrder(B){
  const key=s=>(s.flat?0:1e3)+Math.hypot(s.c[0],s.c[2])+(s.so.count>1?40:0)+s.lo[1]*2;
  const idx=B.solids.map((s,i)=>i).sort((a,b)=>key(B.solids[a])-key(B.solids[b]));
  const rank=[];idx.forEach((si,r)=>{rank[si]=idx.length>1?r/(idx.length-1):0});
  return rank;
}

/* ---------- the still drawing: ink on the sheet, in SVG ---------- */
/* An axonometric view with hidden lines removed the old way: faces sorted far to near, each
   painted over what is behind it, then its drawn edges. Shade is hatching (three weights). */
function mdlStill(host,model,style,opts){
  opts=opts||{};
  const B=mdlBuild(model),L=MDL_LOOK[style]||MDL_LOOK.paper,holo=style==='hologram';
  const Wd=Math.max(280,host.clientWidth||900),Hd=Math.max(240,host.clientHeight||520);
  const svg=sSvg('svg',{class:'mdl-svg mdl-'+style,viewBox:`0 0 ${Wd} ${Hd}`,width:Wd,height:Hd,role:'img',
    'aria-label':(model.title||'A model')+', drawn in 3D'});
  const uid='mdl'+(++STAGE_UID),defs=sSvg('defs');svg.append(defs);
  const ink=mdlHex(L.ink),paper=mdlHex(L.paper);
  // the sheet: fibres in the paper, a grid on the blueprint
  if(style==='paper'){
    const fl=sSvg('filter',{id:uid+'-grain',x:0,y:0,width:'100%',height:'100%'});
    fl.append(sSvg('feTurbulence',{type:'fractalNoise',baseFrequency:'.9 .35',numOctaves:2,seed:7,result:'n'}),
      sSvg('feColorMatrix',{in:'n',type:'matrix',values:'0 0 0 0 .2  0 0 0 0 .13  0 0 0 0 .06  0 0 0 .22 0'}),
      sSvg('feComposite',{operator:'over',in2:'SourceGraphic'}));
    defs.append(fl);
    svg.append(sSvg('rect',{x:0,y:0,width:Wd,height:Hd,fill:L.bg}),sSvg('rect',{x:0,y:0,width:Wd,height:Hd,fill:L.bg,filter:`url(#${uid}-grain)`}));
  }else{
    svg.append(sSvg('rect',{x:0,y:0,width:Wd,height:Hd,fill:L.bg}));
    if(style==='blueprint'){const g=sSvg('pattern',{id:uid+'-grid',width:32,height:32,patternUnits:'userSpaceOnUse'});
      g.append(sSvg('path',{d:'M32 0H0V32',fill:'none',stroke:'rgba(255,255,255,.13)','stroke-width':1}));defs.append(g);
      svg.append(sSvg('rect',{x:0,y:0,width:Wd,height:Hd,fill:`url(#${uid}-grid)`}))}
  }
  // three weights of hatching
  [['h1',7,.5,0],['h2',5,.62,0],['h3',5,.62,1]].forEach(q=>{
    const pt=sSvg('pattern',{id:uid+'-'+q[0],width:q[1],height:q[1],patternUnits:'userSpaceOnUse',patternTransform:'rotate(-45)'});
    pt.append(sSvg('line',{x1:0,y1:q[1]/2,x2:q[1],y2:q[1]/2,stroke:ink,'stroke-width':.9,opacity:q[2]}));
    if(q[3])pt.append(sSvg('line',{x1:q[1]/2,y1:0,x2:q[1]/2,y2:q[1],stroke:ink,'stroke-width':.9,opacity:q[2]}));
    defs.append(pt)});
  if(holo){const gl=sSvg('filter',{id:uid+'-glow',x:'-20%',y:'-20%',width:'140%',height:'140%'});
    gl.append(sSvg('feGaussianBlur',{stdDeviation:2.2,result:'b'}));const mg=sSvg('feMerge');
    mg.append(sSvg('feMergeNode',{in:'b'}),sSvg('feMergeNode',{in:'SourceGraphic'}));gl.append(mg);defs.append(gl)}
  // the view: turned and tipped, drawn to scale (no perspective: a drawing, not a photograph)
  const az=(opts.az==null?-22:opts.az)*Math.PI/180,el=(opts.el==null?27:opts.el)*Math.PI/180;
  const ca=Math.cos(az),sa=Math.sin(az),ce=Math.cos(el),se=Math.sin(el);
  const view=p=>{const x=p[0]*ca-p[2]*sa,z=p[0]*sa+p[2]*ca;return [x,p[1]*ce-z*se,p[1]*se+z*ce]};   // x right, y up, z towards the eye
  const eye=[sa*ce,se,ca*ce];                // towards the eye, in the model's space
  const sun=[-.62,.75,.12],sl=Math.hypot(sun[0],sun[1],sun[2]);
  let x0=1e9,x1=-1e9,y0=1e9,y1=-1e9;
  B.solids.forEach(s=>s.meshes.forEach(m=>m.v.forEach(p=>{const q=view(p);if(q[0]<x0)x0=q[0];if(q[0]>x1)x1=q[0];if(q[1]<y0)y0=q[1];if(q[1]>y1)y1=q[1]})));
  const pad=opts.pad==null?46:opts.pad,k=Math.min((Wd-pad*2)/Math.max(x1-x0,.01),(Hd-pad*2)/Math.max(y1-y0,.01));
  const ox=Wd/2-(x0+x1)/2*k,oy=Hd/2+(y0+y1)/2*k;
  const P=p=>{const q=view(p);return [ox+q[0]*k,oy-q[1]*k,q[2]]};
  // what it stands on: a wash that pools unevenly on paper, rings of light under a hologram
  const g0=sSvg('g',{class:'mdl-ground'});svg.append(g0);
  const gr=MDL_GROUND[model.ground];
  const rim=(r,n)=>{let d='';for(let i=0;i<=n;i++){const a=i/n*6.2832,w=1+(style==='paper'?Math.sin(a*3+1)*.05+Math.sin(a*7)*.03:0);
    const q=P([Math.cos(a)*r*w,0,Math.sin(a)*r*w]);d+=(i?'L':'M')+q[0].toFixed(1)+' '+q[1].toFixed(1)}return d+'Z'};
  if(holo){[1,.72,.44].forEach((r,i)=>g0.append(sSvg('path',{d:rim(B.R*1.08*r,64),fill:i?'none':'rgba(60,220,255,.06)',stroke:ink,'stroke-width':i?.8:1.4,opacity:i?.4:.8})));
    for(let i=0;i<12;i++){const a=i/12*6.2832,p=P([0,0,0]),q=P([Math.cos(a)*B.R*1.08,0,Math.sin(a)*B.R*1.08]);
      g0.append(sSvg('line',{x1:p[0],y1:p[1],x2:q[0],y2:q[1],stroke:ink,'stroke-width':.6,opacity:.25}))}}
  else if(gr&&style==='paper')g0.append(sSvg('path',{d:rim(B.R*1.12,72),fill:gr,opacity:.5}),sSvg('path',{d:rim(B.R*.9,72),fill:gr,opacity:.32}));
  else g0.append(sSvg('path',{d:rim(B.R*1.1,72),fill:'none',stroke:ink,'stroke-width':.8,'stroke-dasharray':'10 6',opacity:.35}));
  const ruled=late=>{let d='';B.lines.forEach(l=>{if(l.late!==late)return;l.p.forEach((q,i)=>{const a=P(q);d+=(i?'L':'M')+a[0].toFixed(1)+' '+a[1].toFixed(1)})});
    return d?sSvg('path',{d,fill:'none',stroke:ink,'stroke-width':late?1.6:.7,opacity:late?.95:.6,'stroke-linecap':'round','stroke-linejoin':'round'}):null};
  const r0=ruled(false);if(r0)svg.append(r0);
  // what each piece casts on the sheet: its box flattened along the light, hatched
  if(!holo){const gs=sSvg('g',{class:'mdl-shade'}),kx=sun[0]/sun[1],kz=sun[2]/sun[1];
    B.solids.forEach(s=>{if(s.flat)return;s.meshes.forEach(m=>{if(m.plate)return;
      let lo=[1e9,1e9,1e9],hi=[-1e9,-1e9,-1e9];m.v.forEach(p=>{for(let a=0;a<3;a++){if(p[a]<lo[a])lo[a]=p[a];if(p[a]>hi[a])hi[a]=p[a]}});
      if(hi[1]-lo[1]<.05)return;
      const pts=[];[lo[1],hi[1]].forEach(y=>[[lo[0],lo[2]],[hi[0],lo[2]],[hi[0],hi[2]],[lo[0],hi[2]]].forEach(c=>{const q=P([c[0]-kx*y,0,c[1]-kz*y]);pts.push([q[0],q[1]])}));
      // the hull of those eight points
      pts.sort((a,b)=>a[0]-b[0]||a[1]-b[1]);const cr=(o,a,b)=>(a[0]-o[0])*(b[1]-o[1])-(a[1]-o[1])*(b[0]-o[0]),lw=[],up=[];
      pts.forEach(q=>{while(lw.length>1&&cr(lw[lw.length-2],lw[lw.length-1],q)<=0)lw.pop();lw.push(q)});
      pts.slice().reverse().forEach(q=>{while(up.length>1&&cr(up[up.length-2],up[up.length-1],q)<=0)up.pop();up.push(q)});
      const hull=lw.slice(0,-1).concat(up.slice(0,-1));
      gs.append(sSvg('path',{d:hull.map((q,i)=>(i?'L':'M')+q[0].toFixed(1)+' '+q[1].toFixed(1)).join('')+'Z',fill:`url(#${uid}-h2)`,opacity:style==='paper'?.55:.3}))})});
    svg.append(gs)}
  // faces, far to near
  const faces=[];
  B.solids.forEach(s=>s.meshes.forEach(m=>{
    const pv=m.v.map(P);
    const front=m.f.map(fc=>fc.n[0]*eye[0]+fc.n[1]*eye[1]+fc.n[2]*eye[2]>1e-4);
    m.f.forEach((fc,fi)=>{
      if(!front[fi]&&!holo)return;
      let z=0;fc.i.forEach(i=>{z+=pv[i][2]});z/=fc.i.length;
      const lit=(fc.n[0]*sun[0]+fc.n[1]*sun[1]+fc.n[2]*sun[2])/sl*.5+.5;
      let d='',ed='';fc.i.forEach((i,a)=>{d+=(a?'L':'M')+pv[i][0].toFixed(1)+' '+pv[i][1].toFixed(1)});d+='Z';
      fc.e.forEach((ek,a)=>{if(!ek)return;
        let draw=!!m.hard[ek];
        if(!draw&&!holo){const us=m.edges[ek];const other=us[0][0]===fi?(us[1]||us[0])[0]:us[0][0];draw=!front[other]}   // the outline of a round thing
        if(draw){const p=pv[fc.i[a]],q=pv[fc.i[(a+1)%fc.i.length]];ed+='M'+p[0].toFixed(1)+' '+p[1].toFixed(1)+'L'+q[0].toFixed(1)+' '+q[1].toFixed(1)}});
      (fc.lines||[]).forEach(ln=>{const p=pv[ln[0]],q=pv[ln[1]];ed+='M'+p[0].toFixed(1)+' '+p[1].toFixed(1)+'L'+q[0].toFixed(1)+' '+q[1].toFixed(1)});
      faces.push({z,d,ed,lit,c:fc.c?mdlRGB(fc.c):m.c,front:front[fi],plate:m.plate})})}));
  faces.sort((a,b)=>a.z-b.z);
  const g=sSvg('g',{class:'mdl-ink','stroke-linecap':'round','stroke-linejoin':'round'});if(holo)g.setAttribute('filter',`url(#${uid}-glow)`);
  svg.append(g);
  faces.forEach(fc=>{
    if(holo){g.append(sSvg('path',{d:fc.d,fill:fc.front?'rgba(70,225,255,.07)':'none',stroke:'none'}));
      if(fc.ed&&fc.front)g.append(sSvg('path',{d:fc.ed,fill:'none',stroke:fc.c?mdlHex(fc.c.map((x,i)=>x*.5+L.ink[i]*.5)):ink,'stroke-width':1.1}));return}
    const base=fc.c&&style==='paper'?mdlHex(fc.c.map((x,i)=>(x*(.74+.26*fc.lit))*.74+L.paper[i]*.26)):paper;
    g.append(sSvg('path',{d:fc.d,fill:base,stroke:base,'stroke-width':.6}));
    if(!fc.plate){const hk=fc.lit<.3?'h3':fc.lit<.46?'h2':fc.lit<.6?'h1':'';
      if(hk)g.append(sSvg('path',{d:fc.d,fill:`url(#${uid}-${hk})`,stroke:'none',opacity:style==='paper'?.8:.5}))}
    if(fc.ed)g.append(sSvg('path',{d:fc.ed,fill:'none',stroke:ink,'stroke-width':style==='paper'?1.25:1}))});
  const r1=ruled(true);if(r1)svg.append(r1);
  // what falls: a few, caught mid-air
  const wx=MDL_WEATHER[model.weather]||(B.solids.some(s=>s.so.shape==='blossom')&&!model.weather?MDL_WEATHER.petals:null);
  if(wx){const R=mdlRnd(77),gw=sSvg('g',{class:'mdl-wx'});
    for(let i=0;i<Math.min(90,wx.n/3);i++){const q=P([(R()-.5)*B.R*2,R()*Math.max(B.H,6)*1.1,(R()-.5)*B.R*2]);
      gw.append(sSvg('ellipse',{cx:q[0],cy:q[1],rx:wx.sz*.42,ry:wx.sz*.26,fill:wx.c,opacity:.55+R()*.4,transform:`rotate(${Math.round(R()*180)} ${q[0].toFixed(1)} ${q[1].toFixed(1)})`}))}
    svg.append(gw)}
  // names, on leaders, kept clear of each other
  const tags=[],gt=sSvg('g',{class:'mdl-tags'});
  const named={};
  B.solids.forEach(s=>{const text=opts.tag?opts.tag(s.so):s.so.label;if(!text||named[text])return;named[text]=1;
    const q=P([(s.lo[0]+s.hi[0])/2,s.hi[1],(s.lo[2]+s.hi[2])/2]);tags.push({x:q[0],y:q[1],text,s})});
  // a photograph cannot be turned to read a crowded name: it keeps the eight biggest things' names
  const vol=t=>(t.s.hi[0]-t.s.lo[0])*(t.s.hi[1]-t.s.lo[1])*(t.s.hi[2]-t.s.lo[2])/(t.s.so.count||1);
  const keep=tags.sort((a,b)=>vol(b)-vol(a)).slice(0,window.STAGE_STILL?8:14).sort((a,b)=>a.y-b.y),used=[];
  keep.forEach(t=>{let y=t.y-22;const wpx=t.text.length*7.5+16;
    let x=Math.max(wpx/2+4,Math.min(Wd-wpx/2-4,t.x));
    for(let n=0;n<12&&used.some(u=>Math.abs(u.y-y)<19&&Math.abs(u.x-x)<(u.w+wpx)/2+8);n++)y-=19;
    y=Math.max(14,y);used.push({x,y,w:wpx});
    gt.append(sSvg('line',{x1:t.x,y1:t.y-2,x2:x,y2:y+5,stroke:ink,'stroke-width':.8,opacity:.7}),
      sSvg('circle',{cx:t.x,cy:t.y-2,r:2,fill:ink}));
    const tx=sSvg('text',{x,y,'text-anchor':'middle',class:'mdl-tag'},t.text);tx.style.fill=ink;gt.append(tx)});
  svg.append(gt);
  host.append(svg);
  return {B,svg};
}

/* ---------- the shaders ---------- */
var MDL_SWAY='vec3 mdlSway(vec3 p,float s,float t,float amp){if(s>0.){float ph=t*1.25+p.x*.33+p.z*.27;p.x+=sin(ph)*s*amp;p.z+=cos(ph*.8)*s*amp*.6;}return p;}'+
  'vec3 mdlGo(vec3 p,vec3 g,float t,float k){p.xz+=g.xy*sin(t*.45+g.z*6.2832)*k;return p;}';
var MDL_NOISE='float mdlH(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}'+
  'float mdlN(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(mdlH(i),mdlH(i+vec2(1.,0.)),f.x),mix(mdlH(i+vec2(0.,1.)),mdlH(i+vec2(1.,1.)),f.x),f.y);}';
var MDL_VS_FILL='attribute vec3 aColor,aGo;attribute float aSway;uniform float uTime,uAmp,uGo;varying vec3 vN,vC,vW;'+MDL_SWAY+
  'void main(){vec3 p=mdlGo(mdlSway(position,aSway,uTime,uAmp),aGo,uTime,uGo);vec4 w=modelMatrix*vec4(p,1.);vW=w.xyz;vN=normalize(mat3(modelMatrix)*normal);vC=aColor;gl_Position=projectionMatrix*viewMatrix*w;}';
var MDL_FS_FILL='uniform vec3 uPaper,uInk,uLight;uniform float uStyle,uWash,uTime,uTop,uHatch,uSel,uFlow,uPx,uDim;varying vec3 vN,vC,vW;'+MDL_NOISE+
  'float pen(float t,float w){float s=abs(fract(t)-.5);return 1.-smoothstep(w,w+.09,s);}'+
  'void main(){vec3 n=normalize(vN);if(!gl_FrontFacing)n=-n;float l=dot(n,normalize(uLight))*.5+.5;vec2 fc=gl_FragCoord.xy/uPx;'+
  'if(uStyle<1.5){'+
    'float g=mdlN(fc*.03)*.5+mdlN(fc*.1)*.32+mdlH(floor(fc))*.18;'+
    'vec3 base=uPaper*(.965+.07*g);'+
    'if(vC.r>=0.&&uStyle<.5){vec3 wash=vC*(.7+.3*l);wash=mix(wash,wash*(.8+.42*g),.7);base=mix(base,mix(wash,uPaper,.26),uWash);}'+
    'float h=0.;float d=clamp((.62-l)*2.6,0.,1.);'+
    'h+=pen((fc.x+fc.y)/6.5+mdlN(fc*.05)*.35,.1)*d;'+
    'h+=pen((fc.x-fc.y)/6.5+mdlN(fc*.05+9.)*.35,.1)*clamp((.36-l)*4.,0.,1.);'+
    'if(uFlow>0.){float r=pen(vW.z*1.6+sin(vW.x*1.1+uTime*.9)*.35-uTime*.25,.05);h=max(h*.3,r*.5);}'+
    'base=mix(base,uInk,clamp(h,0.,1.)*uHatch);'+
    'base=mix(base,uInk,uSel*.2);'+
    'gl_FragColor=vec4(base,1.);'+
  '}else{'+
    'if(vW.y>uTop)discard;'+
    'vec3 v=normalize(cameraPosition-vW);float fr=pow(1.-abs(dot(n,v)),2.6);'+
    'float scan=.62+.38*sin(vW.y*26.-uTime*3.2);'+
    'vec3 c=vC.r<0.?uInk:mix(uInk,vC,.55);'+
    'float a=(.035+.95*fr)*scan+smoothstep(.5,0.,uTop-vW.y)*.5+uSel*.25;a*=uDim;'+
    'gl_FragColor=vec4(c*a,a);'+
  '}}';
var MDL_VS_HULL='attribute vec3 aHull,aGo;attribute float aSway;uniform float uTime,uAmp,uW,uGo;uniform vec2 uRes;'+MDL_SWAY+
  'void main(){vec3 p=mdlGo(mdlSway(position,aSway,uTime,uAmp),aGo,uTime,uGo);vec4 c=projectionMatrix*modelViewMatrix*vec4(p,1.);'+
  'vec4 c2=projectionMatrix*modelViewMatrix*vec4(p+aHull*.02,1.);vec2 dir=(c2.xy/c2.w-c.xy/c.w)*uRes;float L=length(dir);'+
  'if(L>1e-5)c.xy+=dir/L*uW*2./uRes*c.w;gl_Position=c;}';
var MDL_FS_HULL='uniform vec3 uInk;void main(){gl_FragColor=vec4(uInk,1.);}';
var MDL_VS_LINE='attribute vec3 aOther,aGo;attribute float aSide,aSeed,aSway;uniform float uTime,uAmp,uLW,uGo;uniform vec2 uRes;varying vec3 vW;varying float vS;'+MDL_SWAY+
  'void main(){vec3 p=mdlGo(mdlSway(position,aSway,uTime,uAmp),aGo,uTime,uGo),q=mdlGo(mdlSway(aOther,aSway,uTime,uAmp),aGo,uTime,uGo);'+
  'vec4 ma=modelViewMatrix*vec4(p,1.),mb=modelViewMatrix*vec4(q,1.);ma.xyz*=.9988;mb.xyz*=.9988;vec4 a=projectionMatrix*ma,b=projectionMatrix*mb;'+
  'vec2 d=(b.xy/b.w-a.xy/a.w)*uRes;float L=length(d);d=L>1e-5?d/L:vec2(1.,0.);'+
  'a.xy+=vec2(-d.y,d.x)*aSide*uLW*(.72+.56*aSeed)/uRes*a.w;gl_Position=a;vW=(modelMatrix*vec4(p,1.)).xyz;vS=aSeed;}';
var MDL_FS_LINE='uniform vec3 uInk;uniform float uStyle,uTop,uTime,uDim,uFade;varying vec3 vW;varying float vS;'+
  'void main(){if(uStyle>1.5){if(vW.y>uTop)discard;float a=(.7+.3*sin(vW.y*26.-uTime*3.2))*uDim;gl_FragColor=vec4(uInk*a,a);}'+
  'else gl_FragColor=vec4(uInk,(uStyle<.5?.86+.14*vS:.95)*uFade);}';
/* What it casts on the sheet: every solid flattened along the light onto the ground and hatched,
   as a draughtsman shades. Drawn once per pixel (the stencil), or two shadows crossing would be darker. */
var MDL_VS_SHADE='attribute vec3 aGo;attribute float aSway;uniform float uTime,uAmp,uGo;uniform vec3 uLight;'+MDL_SWAY+
  'void main(){vec3 p=mdlGo(mdlSway(position,aSway,uTime,uAmp),aGo,uTime,uGo);vec4 w=modelMatrix*vec4(p,1.);'+
  'w.xz-=uLight.xz/uLight.y*max(w.y,0.);w.y=.09;gl_Position=projectionMatrix*viewMatrix*w;}';
var MDL_FS_SHADE='uniform vec3 uInk;uniform float uStyle,uShade,uPx;'+MDL_NOISE+
  'void main(){vec2 fc=gl_FragCoord.xy/uPx;float s=abs(fract((fc.x+fc.y)/5.+mdlN(fc*.05)*.4)-.5);float h=1.-smoothstep(.13,.24,s);'+
  'float a=(uStyle<.5?.17+h*.42:h*.26)*uShade;gl_FragColor=vec4(uInk,a);}';
/* the sheet under it: paper with fibres and a wash, a ruled blue sheet, or rings of light */
var MDL_VS_SHEET='varying vec3 vW;void main(){vec4 w=modelMatrix*vec4(position,1.);vW=w.xyz;gl_Position=projectionMatrix*viewMatrix*w;}';
var MDL_FS_SHEET='uniform vec3 uPaper,uInk,uGround;uniform float uStyle,uR,uHas,uTime,uPx,uShow;varying vec3 vW;'+MDL_NOISE+
    'void main(){vec2 fc=gl_FragCoord.xy/uPx;float r=length(vW.xz);'+
  'if(uStyle<.5){float g=mdlN(fc*.03)*.5+mdlN(fc*.1)*.32+mdlH(floor(fc))*.18;float fib=mdlN(vec2(fc.x*.05,fc.y*.9))*.03;'+
    'vec3 c=uPaper*(.965+.07*g-fib);'+
    'float edge=uR*(1.06+.1*mdlN(vW.xz*.22)+.05*mdlN(vW.xz*.9));float m=(1.-smoothstep(edge-.9,edge,r))*uHas*uShow;'+
    'vec3 wash=mix(uGround,uGround*(.82+.36*mdlN(vW.xz*.5+3.)),.7);float pool=smoothstep(edge-2.2,edge-.2,r)*.25;'+
    'c=mix(c,mix(wash,c,.3),m*(.62+pool));'+
    'vec2 gq=abs(fract(vW.xz/2.-.5)-.5)/fwidth(vW.xz/2.);float gl=1.-min(min(gq.x,gq.y),1.);c=mix(c,uInk,gl*.07*(1.-smoothstep(uR*1.3,uR*2.2,r)));'+
    'gl_FragColor=vec4(c,1.);'+
  '}else if(uStyle<1.5){vec3 c=uPaper*(.97+.05*mdlN(fc*.04));'+
    'vec2 a=abs(fract(vW.xz/2.-.5)-.5)/fwidth(vW.xz/2.);vec2 b=abs(fract(vW.xz/10.-.5)-.5)/fwidth(vW.xz/10.);'+
    'float g1=1.-min(min(a.x,a.y),1.),g2=1.-min(min(b.x,b.y),1.);float fade=1.-smoothstep(uR*1.6,uR*3.4,r);'+
    'c=mix(c,uInk,(g1*.1+g2*.2)*fade);gl_FragColor=vec4(c,1.);'+
  '}else{float ring=0.;for(int i=1;i<=4;i++){float rr=uR*1.08*float(i)/4.;ring+=1.-smoothstep(0.,.06,abs(r-rr));}'+
    'float ang=atan(vW.z,vW.x);'+
    'float sp=1.-smoothstep(0.,.012,abs(fract(ang/6.2832*24.+.5)-.5));'+
    'float in_=1.-smoothstep(uR*1.08,uR*1.1,r);float a=(ring*.55+sp*.16*in_+in_*.05)*(.8+.2*sin(uTime*2.+r))*uShow;'+
    'gl_FragColor=vec4(uInk*a,a);}}';

/* A lit surface that still sways and walks: the standard material, with the drawing's own
   movement put in front of its vertex stage (and the same for the shadow it casts). */
function mdlLive(m,U,own){
  m.onBeforeCompile=sh=>{sh.uniforms.uTime=U.uTime;sh.uniforms.uAmp=U.uAmp;sh.uniforms.uGo=own.uGo;
    sh.vertexShader='attribute float aSway;attribute vec3 aGo;uniform float uTime,uAmp,uGo;'+MDL_SWAY+'\n'+
      sh.vertexShader.replace('#include <begin_vertex>','vec3 transformed=mdlGo(mdlSway(position,aSway,uTime,uAmp),aGo,uTime,uGo);')};
  return m;
}

/* ---------- the live painter ---------- */
async function mdlGL(host,model,style,opts){
  opts=opts||{};
  let T;
  try{T=(typeof WORLD!=='undefined'&&WORLD.T)||(typeof OF3!=='undefined'&&OF3.T)||await import(window.MDL_THREE||'/assets/three.module.min.js')}catch(e){return null}
  if(!host.isConnected)return null;
  const cv=document.createElement('canvas');cv.className='mdl-cv';
  let R;
  try{R=new T.WebGLRenderer({canvas:cv,antialias:true,alpha:false,stencil:true,powerPreference:'low-power'})}catch(e){return null}
  host.append(cv);
  R.shadowMap.enabled=true;R.shadowMap.type=T.PCFSoftShadowMap;R.toneMapping=T.ACESFilmicToneMapping;R.toneMappingExposure=1.08;
  const px=Math.min(window.devicePixelRatio||1,2);R.setPixelRatio(px);
  const B=mdlBuild(model),rank=mdlOrder(B);
  const S=new T.Scene(),cam=new T.PerspectiveCamera(30,1,.1,600),root=new T.Group();S.add(root);
  const U={uTime:{value:0},uRes:{value:new T.Vector2(1,1)},uPaper:{value:new T.Color()},uInk:{value:new T.Color()},
    uStyle:{value:0},uTop:{value:1e4},uHatch:{value:.6},uLight:{value:new T.Vector3(-.62,.75,.12)},uPx:{value:px},
    uLW:{value:1.6*px},uW:{value:1.5*px},uAmp:{value:0},uDim:{value:1},uFade:{value:1}};
  const mats=[];
  const mk=(vs,fs,extra,o)=>{const m=new T.ShaderMaterial(Object.assign({vertexShader:vs,fragmentShader:fs,
    uniforms:Object.assign({},U,extra||{})},o||{}));mats.push(m);return m};
  // the sheet
  const sheetU={uGround:{value:new T.Color(MDL_GROUND[model.ground]||'#c8a675')},uR:{value:B.R},uHas:{value:MDL_GROUND[model.ground]?1:0},uShow:{value:1}};
  const sheet=new T.Mesh(new T.CircleGeometry(Math.max(B.R,B.far)*14,48),mk(MDL_VS_SHEET,MDL_FS_SHEET,sheetU));
  sheet.rotation.x=-Math.PI/2;sheet.position.y=-.004;sheet.renderOrder=-2;S.add(sheet);
  // a projector under a hologram: a cone of light and the puck it comes from
  const beam=new T.Mesh(new T.CylinderGeometry(B.R*1.08,B.R*.1,B.R*.9,40,1,true),new T.ShaderMaterial({transparent:true,depthWrite:false,
    blending:T.AdditiveBlending,side:T.DoubleSide,uniforms:{uInk:U.uInk,uTime:U.uTime,uShow:sheetU.uShow},
    vertexShader:'varying vec2 vU;void main(){vU=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
    fragmentShader:'uniform vec3 uInk;uniform float uTime,uShow;varying vec2 vU;void main(){float a=(1.-vU.y)*.34*(.75+.25*sin(vU.x*190.+uTime*1.3))*(.86+.14*sin(uTime*9.))*uShow;gl_FragColor=vec4(uInk*a,a);}'}));
  const lift=B.R*.6;beam.position.y=-B.R*.45;beam.scale.y=lift/(B.R*.9);beam.position.y=-lift/2;beam.visible=false;beam.renderOrder=-1;S.add(beam);
  const puck=new T.Mesh(new T.CylinderGeometry(B.R*.16,B.R*.2,B.R*.05,32),new T.MeshBasicMaterial({color:0x0a2a3a}));
  const puckTop=new T.Mesh(new T.RingGeometry(B.R*.05,B.R*.11,40),new T.MeshBasicMaterial({color:0x8ff6ff,transparent:true,opacity:.55,blending:T.AdditiveBlending,depthWrite:false}));
  puck.position.y=-lift-B.R*.025;puckTop.rotation.x=-Math.PI/2;puckTop.position.y=-lift+.01;puck.visible=puckTop.visible=false;S.add(puck,puckTop);
  // each solid: its faces, its outline, its lines
  const solids=[],picks=[];
  B.solids.forEach((s,si)=>{
    const pos=[],nor=[],hull=[],col=[],sway=[],go=[];
    const lp=[],lo=[],lside=[],lseed=[],lsway=[],lgo=[],lidx=[],segs=[];
    const walks=s.move==='walk';
    const cx=s.c[0],cz=s.c[2],rn=mdlRnd(31+si*17);
    s.meshes.forEach(m=>{
      let ylo=1e9,yhi=-1e9;m.v.forEach(p=>{if(p[1]<ylo)ylo=p[1];if(p[1]>yhi)yhi=p[1]});
      const sways=m.leaf||s.move==='sway';     // leaves always, and anything told to (a flag, a reed)
      const sw=p=>sways?(m.leaf?.35:0)+(m.leaf?.65:1)*(p[1]-ylo)/Math.max(yhi-ylo,.001):0;
      const c=m.c||[-1,-1,-1];
      m.f.forEach(fc=>{const fcol=fc.c?mdlRGB(fc.c):c;for(let t=1;t<fc.i.length-1;t++)[0,t,t+1].forEach(a=>{const p=m.v[fc.i[a]],n=fc.vn[a],hn=m.hn[fc.i[a]];
        pos.push(p[0]-cx,p[1],p[2]-cz);nor.push(n[0],n[1],n[2]);hull.push(hn[0],hn[1],hn[2]);col.push(fcol[0],fcol[1],fcol[2]);sway.push(sw(p));if(walks)go.push(m.go[0],m.go[1],m.go[2]);else go.push(0,0,0)})});
      const seg=(a,b,over)=>{let ax=a[0],ay=a[1],az=a[2],bx=b[0],by=b[1],bz=b[2];
        if(over){   // a draughtsman's line runs a little past the corner
          const L=Math.hypot(bx-ax,by-ay,bz-az)||1,o1=Math.min(L*.07,.16)*rn(),o2=Math.min(L*.07,.16)*rn();
          const dx=(bx-ax)/L,dy=(by-ay)/L,dz=(bz-az)/L;ax-=dx*o1;ay-=dy*o1;az-=dz*o1;bx+=dx*o2;by+=dy*o2;bz+=dz*o2}
        segs.push({a:[ax-cx,ay,az-cz],b:[bx-cx,by,bz-cz],s:(sw(a)+sw(b))/2,y:Math.min(ay,by),g:walks?m.go:[0,0,0]})};
      Object.keys(m.hard).forEach(ek=>{const u=m.edges[ek][0],fc=m.f[u[0]];
        seg(m.v[fc.i[u[1]]],m.v[fc.i[(u[1]+1)%fc.i.length]],m.straight)});
      m.f.forEach(fc=>(fc.lines||[]).forEach(ln=>seg(m.v[ln[0]],m.v[ln[1]],false)));
    });
    segs.sort((a,b)=>a.y-b.y||a.a[0]-b.a[0]);
    segs.forEach(sg=>{const k=lp.length/3,sd=rn();
      [[sg.a,sg.b,1],[sg.a,sg.b,-1],[sg.b,sg.a,-1],[sg.b,sg.a,1]].forEach(q=>{lp.push(q[0][0],q[0][1],q[0][2]);lo.push(q[1][0],q[1][1],q[1][2]);lside.push(q[2]);lseed.push(sd);lsway.push(sg.s);lgo.push(sg.g[0],sg.g[1],sg.g[2])});
      lidx.push(k,k+1,k+2,k+2,k+1,k+3)});
    const g=new T.BufferGeometry();
    g.setAttribute('position',new T.Float32BufferAttribute(pos,3));g.setAttribute('normal',new T.Float32BufferAttribute(nor,3));
    g.setAttribute('aHull',new T.Float32BufferAttribute(hull,3));g.setAttribute('aColor',new T.Float32BufferAttribute(col,3));
    g.setAttribute('aSway',new T.Float32BufferAttribute(sway,1));g.setAttribute('aGo',new T.Float32BufferAttribute(go,3));
    const lg=new T.BufferGeometry();
    lg.setAttribute('position',new T.Float32BufferAttribute(lp,3));lg.setAttribute('aOther',new T.Float32BufferAttribute(lo,3));
    lg.setAttribute('aSide',new T.Float32BufferAttribute(lside,1));lg.setAttribute('aSeed',new T.Float32BufferAttribute(lseed,1));
    lg.setAttribute('aSway',new T.Float32BufferAttribute(lsway,1));lg.setAttribute('aGo',new T.Float32BufferAttribute(lgo,3));lg.setIndex(lidx);
    const pen=Math.max(.5,Math.min(1,Math.pow((s.hi[1]-s.lo[1])/(s.so.count>1?s.so.count>8?5.5:4.4:3.2),.6)));
    const own={uWash:{value:0},uSel:{value:0},uFlow:{value:s.move==='flow'?1:0},uLW:{value:1},uW:{value:1},uGo:{value:0},uShade:{value:0}};
    const fill=new T.Mesh(g,mk(MDL_VS_FILL,MDL_FS_FILL,own,{polygonOffset:true,polygonOffsetFactor:1,polygonOffsetUnits:1}));
    const out=new T.Mesh(g,mk(MDL_VS_HULL,MDL_FS_HULL,own,{side:T.BackSide}));
    // the same faces as a lit surface, for when the drawing comes to life
    g.setAttribute('color',new T.Float32BufferAttribute(col.map((x,i)=>Math.pow(x<0?[.9,.87,.8][i%3]:x,2.2)),3));
    const wet=s.move==='flow'||s.so.color==='glass',clear=s.so.color==='glass'&&!!model.whole;   // one thing taken apart: glass is seen through
    const real=new T.Mesh(g,mdlLive(new T.MeshStandardMaterial({vertexColors:true,roughness:wet?.16:.82,metalness:wet?.15:0,transparent:true,opacity:0,
      polygonOffset:true,polygonOffsetFactor:-1,polygonOffsetUnits:-1}),U,own));mats.push(real.material);
    real.customDepthMaterial=mdlLive(new T.MeshDepthMaterial({depthPacking:T.RGBADepthPacking}),U,own);mats.push(real.customDepthMaterial);
    real.castShadow=!s.flat;real.receiveShadow=true;real.visible=false;real.frustumCulled=false;
    const lines=new T.Mesh(lg,mk(MDL_VS_LINE,MDL_FS_LINE,own,{side:T.DoubleSide,transparent:true}));
    lines.frustumCulled=false;out.frustumCulled=false;
    const grp=new T.Group();grp.position.set(cx,0,cz);grp.add(fill,out,lines,real);root.add(grp);
    let shade=null;
    if(!s.flat){shade=new T.Mesh(g,mk(MDL_VS_SHADE,MDL_FS_SHADE,own,{transparent:true,depthWrite:false,side:T.DoubleSide,
        stencilWrite:true,stencilRef:1,stencilFunc:T.NotEqualStencilFunc,stencilZPass:T.ReplaceStencilOp}));
      shade.frustumCulled=false;shade.renderOrder=-1;grp.add(shade)}
    fill.userData.si=si;fill.userData.real=real;picks.push(fill);
    const span=walks?(s.so.shape==='person'?Math.max((s.hi[1]-s.lo[1])*1.4,.5):MDL_FIT*.11):0;
    if(clear){real.material.depthWrite=false;real.castShadow=false;real.renderOrder=2}
    solids.push({s,grp,fill,out,lines,shade,real,clear,span,own,pen,nseg:segs.length,base:[cx,0,cz],r:Math.hypot(cx,cz),a0:Math.atan2(cz,cx),
      rank:rank[si],h:Math.max(s.hi[1],.01),tall:s.hi[1]-s.lo[1],wide:Math.max(s.hi[0]-s.lo[0],s.hi[1]-s.lo[1],s.hi[2]-s.lo[2])});
  });
  // the world a drawing comes to life in: a sky, a sun that casts, the ground it stands on, haze far off
  const space=model.ground==='space';
  const SKY=new T.Color('#eadfcb'),reach=Math.max(B.R,6)*1.35;
  const sun=new T.DirectionalLight(0xfff0d8,2.8),hemi=new T.HemisphereLight(0xd6e8ff,0x9a8a68,1.1);
  const sd=model.sun||[-.72,.5,.24];sun.position.set(sd[0],sd[1],sd[2]).normalize().multiplyScalar(reach*3);sun.castShadow=true;
  // drawn by the processor (no graphics card): a smaller shadow map, or the lit look costs more than it gives
  let soft=false;try{const gx=R.getContext(),ex=gx.getExtension('WEBGL_debug_renderer_info');soft=/swiftshader|llvmpipe|software/i.test(ex?gx.getParameter(ex.UNMASKED_RENDERER_WEBGL):'')}catch(e){}
  sun.shadow.mapSize.set(soft?1024:2048,soft?1024:2048);
  Object.assign(sun.shadow.camera,{left:-reach,right:reach,top:reach,bottom:-reach,near:.5,far:reach*7});sun.shadow.camera.updateProjectionMatrix();
  sun.shadow.bias=-.0005;sun.shadow.normalBias=.04;sun.shadow.radius=4;sun.visible=hemi.visible=false;S.add(sun,sun.target,hemi);
  const land=new T.Mesh(new T.CircleGeometry(Math.max(B.R,B.far)*14,64),new T.MeshStandardMaterial({color:new T.Color(MDL_GROUND[model.ground]||'#d6c7a6'),
    roughness:model.ground==='water'?.2:1,metalness:model.ground==='water'?.1:0,transparent:true,opacity:0}));
  land.rotation.x=-Math.PI/2;land.position.y=-.002;land.receiveShadow=true;land.visible=false;land.renderOrder=-2;S.add(land);mats.push(land.material);
  const dome=new T.Mesh(new T.SphereGeometry(Math.max(B.R,B.far)*13,24,12),new T.ShaderMaterial({side:T.BackSide,depthWrite:false,transparent:true,uniforms:{uK:{value:0}},
    vertexShader:'varying vec3 vD;void main(){vD=normalize(position);gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
    fragmentShader:space?'uniform float uK;varying vec3 vD;float hs(vec3 p){return fract(sin(dot(p,vec3(127.1,311.7,74.7)))*43758.5453);}'+
      'void main(){vec3 q=vD*360.,g=floor(q);float s=hs(g),dd=length(fract(q)-.5);float st=step(.9935,s)*smoothstep(.42,.08,dd)*(.35+.65*hs(g+7.));vec3 c=vec3(.012,.018,.04)+vec3(.05,.03,.09)*smoothstep(.2,.9,sin(vD.x*2.1+vD.y*3.)*.5+.5)+st*vec3(1.,.96,.9);gl_FragColor=vec4(c,uK);}'
      :'uniform float uK;varying vec3 vD;void main(){float h=clamp(vD.y,0.,1.);vec3 c=mix(vec3(.918,.875,.796),vec3(.33,.58,.86),pow(h,.6));gl_FragColor=vec4(c,uK);}'}));
  // among the stars: the sphere in the middle is the light, and nothing lies under anything
  const star=space?new T.PointLight(0xfff2dc,3.2,0,0):null;if(star){star.visible=false;S.add(star);SKY.set('#03050c')}
  const mids=space?solids.filter(o=>o.r<B.R*.1&&o.s.so.shape==='sphere').sort((a,b)=>b.tall-a.tall):[];
  const core=mids.find(o=>o.s.so.color==='black')||mids.find(o=>!o.clear)||null;   // a black middle is the middle, whatever glass is round it
  if(star&&core)star.position.set(core.base[0],(core.s.lo[1]+core.s.hi[1])/2,core.base[2]);
  if(core&&core.s.so.color==='black')core.real.material.color.setScalar(.012);   // a black hole lights nothing: it stays black
  else if(core){core.real.material.emissive.set(1,.6,.16);core.real.material.emissiveIntensity=1.15;core.real.castShadow=false}
  // Things that go round a middle go as planets do: each at its own distance, the nearer the faster, and
  // spread round their paths (told in a row, their names piled up and the inner ones could not be told apart).
  // Found with a blueprint of the solar system: a floor meant for circling birds had put Mercury, Venus,
  // Earth and Mars on one path at one place. One or two things circling (birds, a plane) fly as before.
  const rounders=solids.filter(o=>o.s.move==='orbit'&&o.r>B.R*.02),radii=[...new Set(rounders.map(o=>o.r.toFixed(2)))].sort((a,b)=>a-b);
  const kepler=space||radii.length>=3,near=rounders.length?Math.min(...rounders.map(o=>o.r)):1;
  const lined=radii.length>=3&&rounders.every(o=>Math.abs(Math.sin(o.a0-rounders[0].a0))<.05);
  solids.forEach(o=>{o.a1=o.a0+(lined?radii.indexOf(o.r.toFixed(2))*2.399:0)});
  dome.visible=false;dome.renderOrder=-3;S.add(dome);mats.push(dome.material);
  const haze=new T.Fog(SKY,10,100);
  // the sky as light: it fills the shade from every side and is what a shiny thing reflects
  let envTex=null;
  try{const pm=new T.PMREMGenerator(R),es=new T.Scene(),em=dome.material.clone();em.uniforms.uK={value:1};em.transparent=false;
    es.add(new T.Mesh(new T.SphereGeometry(40,24,12),em));envTex=pm.fromScene(es,0,.1,100).texture;pm.dispose();em.dispose()}catch(e){envTex=null}
  // real models (stagemodels.py): what the server found for a solid stands where the solid was, at its size
  // A room is looked into, as a doll's house is: a wall on the eye's side is not drawn while the scene is lit.
  // Found with a reading corner built by the agent: the tour went to the armchair and showed the back of a wall.
  solids.forEach(o=>{const s=o.s,w=s.hi[0]-s.lo[0],h=s.hi[1]-s.lo[1],d=s.hi[2]-s.lo[2],thin=Math.min(w,d),long=Math.max(w,d),off=Math.hypot(s.c[0],s.c[2]);
    if(!(s.so.count>1)&&!s.so.move&&thin<long*.14&&h>long*.25&&h>B.H*.3&&off>B.R*.18){const nx=w<d?Math.sign(s.c[0]):0,nz=w<d?0:Math.sign(s.c[2]);o.wall=[nx,nz,(w<d?Math.abs(s.c[0]):Math.abs(s.c[2]))]}});
  const walls=solids.filter(o=>o.wall);
  // what hangs on a wall goes with it
  if(walls.length)solids.forEach(o=>{if(o.wall||o.s.so.count>1)return;const s=o.s;
    const on=walls.find(wl=>{const a=wl.wall[0]?0:2,dist=Math.abs(s.c[a]-wl.s.c[a]),depth=Math.max(s.hi[a]-s.lo[a],.01);return dist<depth*.5+(wl.s.hi[a]-wl.s.lo[a])*.5+B.R*.03&&s.lo[1]>B.H*.08&&depth<B.R*.08});
    if(on)o.hung=on});
  const meshed=solids.filter(o=>o.s.so.mesh&&o.s.so.mesh.id&&o.s.so.mesh.file),mixers=[],credits=[];
  if(meshed.length&&!window.MDL_THREE)(async()=>{
    let GL;try{GL=(await import('/assets/three-addons/GLTFLoader.js')).GLTFLoader}catch(e){console.error('no model loader: '+(e&&e.message||e));return}
    const loader=new GL(),seen={};
    for(const o of meshed){const mi=o.s.so.mesh;
      try{const key=mi.id,gl=seen[key]||(seen[key]=await loader.loadAsync('/api/stage/model/'+encodeURIComponent(mi.id)+'/'+mi.file));
        if(st.stopped)return;
        const src=gl.scene,bb=new T.Box3().setFromObject(src),sz=bb.getSize(new T.Vector3()),ct=bb.getCenter(new T.Vector3());
        // the size the agent gave is the room it has: the model keeps its own proportions inside it
        const one=o.s.copies.length||1,w=(o.s.hi[0]-o.s.lo[0]),hh=(o.s.hi[1]-o.s.lo[1]),dd=(o.s.hi[2]-o.s.lo[2]);
        const room=one>1?[o.s.so.size[0]*B.k,o.s.so.size[1]*B.k,o.s.so.size[2]*B.k]:[w,hh,dd];
        const k=Math.min(room[0]/Math.max(sz.x,1e-6),room[1]/Math.max(sz.y,1e-6),room[2]/Math.max(sz.z,1e-6));
        const hold=new T.Group();
        o.s.copies.forEach(cp=>{const c=one>1||o.s.copies.indexOf(cp)?src.clone(true):src,g2=new T.Group();
          c.position.set(-ct.x,-bb.min.y,-ct.z);g2.add(c);g2.scale.setScalar(k*cp.sc);g2.rotation.y=cp.yaw;
          g2.position.set(cp.p[0]-o.base[0],cp.p[1],cp.p[2]-o.base[2]);hold.add(g2)});
        hold.traverse(n=>{if(n.isMesh){n.castShadow=true;n.receiveShadow=true;n.frustumCulled=false}});
        hold.visible=false;o.grp.add(hold);o.asset=hold;
        if(gl.animations&&gl.animations.length){const mx=new T.AnimationMixer(hold);gl.animations.forEach(a=>mx.clipAction(a).play());mixers.push(mx)}
        const line=(mi.name||mi.id)+' by '+(mi.credit||mi.library||'')+' ('+(mi.licence||'')+', '+(mi.library||'')+')';
        if(credits.indexOf(line)<0)credits.push(line);
        if(opts.credit)opts.credit(credits);wake()}catch(e){console.error('model '+mi.id+': '+(e&&e.message||e))}}
  })();
  // lines ruled on the sheet with the plan, and the ones drawn in the air once it stands
  const ruled=[];
  [false,true].forEach(late=>{const lp=[],lo=[],sd=[],sds=[],idx=[],rn=mdlRnd(late?53:59);let n=0;
    B.lines.forEach(l=>{if(l.late!==late)return;for(let i=0;i+1<l.p.length;i++){const a=l.p[i],b=l.p[i+1],k=lp.length/3,r=rn();
      [[a,b,1],[a,b,-1],[b,a,-1],[b,a,1]].forEach(q=>{lp.push(q[0][0],q[0][1],q[0][2]);lo.push(q[1][0],q[1][1],q[1][2]);sd.push(q[2]);sds.push(r)});
      idx.push(k,k+1,k+2,k+2,k+1,k+3);n++}});
    if(!n)return;
    const g=new T.BufferGeometry(),nv=lp.length/3;
    g.setAttribute('position',new T.Float32BufferAttribute(lp,3));g.setAttribute('aOther',new T.Float32BufferAttribute(lo,3));
    g.setAttribute('aSide',new T.Float32BufferAttribute(sd,1));g.setAttribute('aSeed',new T.Float32BufferAttribute(sds,1));
    g.setAttribute('aSway',new T.Float32BufferAttribute(new Float32Array(nv),1));g.setAttribute('aGo',new T.Float32BufferAttribute(new Float32Array(nv*3),3));g.setIndex(idx);
    const own={uLW:{value:1},uGo:{value:0}},mesh=new T.Mesh(g,mk(MDL_VS_LINE,MDL_FS_LINE,own,{side:T.DoubleSide,transparent:true}));
    mesh.frustumCulled=false;root.add(mesh);ruled.push({mesh,own,late,n,pen:late?1.7:.62})});
  // what falls or drifts
  const wxK=model.weather&&model.weather!=='none'?model.weather:(B.solids.some(s=>s.so.shape==='blossom')?'petals':'');
  let wx=null;
  if(MDL_WEATHER[wxK]){const w=MDL_WEATHER[wxK],n=w.n,p=[],sd=[],rn=mdlRnd(911),top=Math.max(B.H*1.25,8);
    for(let i=0;i<n;i++){const a=rn()*6.2832,r=Math.sqrt(rn())*B.R*1.25;p.push(Math.cos(a)*r,rn()*top,Math.sin(a)*r);sd.push(rn())}
    const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(p,3));g.setAttribute('aSeed',new T.Float32BufferAttribute(sd,1));
    const m=new T.ShaderMaterial({transparent:true,depthWrite:false,blending:w.glow?T.AdditiveBlending:T.NormalBlending,
      uniforms:{uTime:U.uTime,uC:{value:new T.Color(w.c)},uTop:{value:top},uSp:{value:w.sp},uDr:{value:w.dr},uSz:{value:w.sz*px},uOn:{value:0},uGlow:{value:w.glow?1:0}},
      vertexShader:'attribute float aSeed;uniform float uTime,uTop,uSp,uDr,uSz;varying float vA;void main(){vec3 p=position;float t=uTime;'+
        'if(uSp!=0.){p.y=mod(p.y-t*uSp*(.7+.6*aSeed),uTop);}else{p.y+=sin(t*.7+aSeed*40.)*.6;}'+
        'p.x+=sin(t*.6+aSeed*31.)*uDr;p.z+=cos(t*.5+aSeed*17.)*uDr*.8;'+
        'vA=uSp==0.?.35+.65*abs(sin(t*1.7+aSeed*50.)):1.;vA*=smoothstep(0.,.6,p.y)*(1.-smoothstep(uTop*.9,uTop,p.y));'+
        'vec4 mv=modelViewMatrix*vec4(p,1.);gl_Position=projectionMatrix*mv;gl_PointSize=uSz*(.6+.8*aSeed)*(30./-mv.z);}',
      fragmentShader:'uniform vec3 uC;uniform float uOn,uGlow;varying float vA;void main(){vec2 q=gl_PointCoord-.5;float d=length(q*vec2(1.,1.5));if(d>.5)discard;'+
        'float a=(uGlow>0.?1.-d*2.:.9)*vA*uOn;gl_FragColor=uGlow>0.?vec4(uC*a,a):vec4(uC,a);}'});
    wx=new T.Points(g,m);wx.frustumCulled=false;wx.renderOrder=5;root.add(wx)}
  // names
  const tagHost=sEl('div','mdl-tags');host.append(tagHost);
  const tags=[];
  const named={};
  solids.forEach(o=>{const text=opts.tag?opts.tag(o.s.so):o.s.so.label;if(!text||tags.length>=(opts.maxTags||14)||named[text])return;named[text]=1;
    const el=sEl('button','mdl-tag',text);el.style.opacity='0';el.type='button';
    el.onclick=e=>{e.stopPropagation();if(opts.pick)opts.pick(o.s.so,o.s.i);else if(opts.tap)opts.tap(o.s.i)};
    tagHost.append(el);tags.push({el,o,text,w:text.length*6.8+18})});
  // a rule on the sheet: how long a round number of the model's own unit is, as the eye now stands
  let scaleEl=null,scaleTx=null;
  if(opts.unit){scaleEl=sEl('div','mdl-scale');scaleTx=sEl('span','');scaleEl.append(sEl('i',''),scaleTx);host.append(scaleEl)}
  // state
  const st={style:'',t0:performance.now(),t:0,az:-.9,el:1.45,dist:1,azU:0,elU:0,zoom:1,user:false,lastTouch:performance.now(),
    explode:0,explodeTo:0,sel:-1,hover:-1,fit:0,fk:0,focus:null,fp:null,sw:0,sL:0,stopped:false,running:false,last:0,done:false,seek:opts.seek};
  const look=()=>MDL_LOOK[st.style];
  const apply=s=>{st.style=s;const L=look();
    U.uPaper.value.setRGB(L.paper[0],L.paper[1],L.paper[2]);U.uInk.value.setRGB(L.ink[0],L.ink[1],L.ink[2]);
    U.uStyle.value=L.style;U.uHatch.value=L.hatch;U.uLW.value=L.lw*px;U.uW.value=L.hull*px;
    S.background=new T.Color(L.bg);host.dataset.style=s;
    const holo=s==='hologram';beam.visible=puck.visible=puckTop.visible=holo;
    sheet.material.transparent=holo;sheet.material.depthWrite=!holo;sheet.material.blending=holo?T.AdditiveBlending:T.NormalBlending;sheet.material.needsUpdate=true;
    ruled.forEach(x=>{x.own.uLW.value=L.lw*px*x.pen;x.mesh.material.blending=holo?T.AdditiveBlending:T.NormalBlending;
      x.mesh.material.depthWrite=!holo;x.mesh.material.depthTest=!holo;x.mesh.material.needsUpdate=true});
    solids.forEach(o=>{o.out.visible=!holo;if(o.shade)o.shade.visible=!holo;o.own.uLW.value=L.lw*px*o.pen;o.own.uW.value=L.hull*px*o.pen;
      o.fill.material.transparent=holo;o.fill.material.depthWrite=!holo;o.fill.material.side=holo?T.DoubleSide:T.FrontSide;
      o.fill.material.blending=holo?T.AdditiveBlending:T.NormalBlending;
      o.lines.material.blending=holo?T.AdditiveBlending:T.NormalBlending;o.lines.material.depthWrite=!holo;o.lines.material.depthTest=!holo;
      o.fill.material.needsUpdate=true;o.lines.material.needsUpdate=true})};
  const BAR=46;       // the controls' strip: the eye frames the model in the room above it
  const size=()=>{const w=Math.max(160,host.clientWidth||640),h=Math.max(140,host.clientHeight||380);R.setSize(w,h,false);
    cam.aspect=w/(h+BAR);cam.setViewOffset(w,h+BAR,0,0,w,h);cam.updateProjectionMatrix();U.uRes.value.set(w*px,h*px)};
  const ease=u=>u<0?0:u>1?1:u*u*(3-2*u),back=u=>{if(u<=0)return 0;if(u>=1)return 1;const c=1.5;return 1+(c+1)*Math.pow(u-1,3)+c*Math.pow(u-1,2)};
  // the build, in seconds: the plan is inked, then it rises, then the colour comes
  const INK0=.25,INKW=2.3,INKD=.9,RISE0=3.1,RISEW=2.7,RISED=1.15,END=RISE0+RISEW+RISED+1.1;
  const v=new T.Vector3(),ray=new T.Raycaster(),ptr=new T.Vector2();
  const tall=B.H>Math.max(B.W,B.D)*1.25;
  const byY=solids.slice().sort((a,b)=>a.s.lo[1]-b.s.lo[1]);byY.forEach((o,i)=>{o.yr=byY.length>1?i/(byY.length-1):0});
  const frame=now=>{
    st.running=false;
    if(st.stopped)return;
    if(!host.isConnected){dispose();return}
    if(document.hidden){st.running=true;requestAnimationFrame(frame);return}
    if(now-st.last<30){st.running=true;requestAnimationFrame(frame);return}
    st.last=now;
    const t=st.seek!=null?st.seek:(now-st.t0)/1000;st.t=t;U.uTime.value=t;
    const holo=st.style==='hologram',L=look();
    // each solid
    const life=L.real?ease((t-END+.3)/2.4):0,alive0=(now-st.lastTouch)/1000<MDL_LIFE_S;
    let moving=t<END+(ruled.length?2:0)||(L.real&&life<1);
    sun.visible=hemi.visible=land.visible=dome.visible=life>0;sheet.visible=life<1;
    if(space){sun.visible=land.visible=false;star.visible=life>0}
    if(space&&L.real){const k=life;U.uInk.value.setRGB(L.ink[0]+(.5-L.ink[0])*k,L.ink[1]+(.64-L.ink[1])*k,L.ink[2]+(.9-L.ink[2])*k)}   // a path among the stars is drawn in light
    land.material.opacity=life;land.material.transparent=life<1;dome.material.uniforms.uK.value=life;U.uFade.value=1-.45*life;
    if(L.real)S.background.set(L.bg).lerp(SKY,life);S.fog=life>0&&!space?haze:null;
    S.environment=life>0&&envTex&&!space?envTex:null;S.environmentIntensity=.7*life;hemi.intensity=space?.16:envTex?.4:1.1;
    if(mixers.length&&life>=1){const dt=Math.min(.1,Math.max(0,t-(st.mt||t)));st.mt=t;mixers.forEach(m=>m.update(dt));moving=moving||alive0}
    ruled.forEach(x=>{const k=x.late?ease((t-(holo?3:END-.4))/1.9):holo?1:ease((t-INK0)/(INKW+INKD));x.mesh.geometry.setDrawRange(0,Math.round(x.n*k)*6)});
    solids.forEach(o=>{
      const a=INK0+o.rank*INKW,ink=holo?1:ease((t-a)/INKD);
      o.lines.geometry.setDrawRange(0,Math.round(o.nseg*ink)*6);
      const r0=RISE0+o.rank*RISEW,up=holo?1:(o.s.flat?ease((t-r0)/.5):back((t-r0)/RISED));
      o.grp.scale.y=Math.max(.0012,up);
      const shown=holo||t>r0;o.fill.visible=shown;o.out.visible=shown&&!holo&&up>.2;
      o.own.uWash.value=ease((t-r0-RISED*.55)/1.1);o.own.uShade.value=holo?0:ease((t-r0)/RISED);
      o.own.uGo.value=o.span*ease((t-END)/3);
      o.real.visible=life>0&&shown&&!(o.asset&&life>=1);o.real.material.opacity=life*(o.clear?.3:1);o.real.material.transparent=life<1||o.clear;
      if(o.asset){o.asset.visible=life>=1;o.lines.visible=life<1;if(o.shade)o.shade.visible=o.shade.visible&&life<1;const k2=ease((t-END-2.1-o.rank*.5)/.9);o.asset.scale.setScalar(.6+.4*k2)}
      if(life>=1)o.fill.visible=o.out.visible=false;
      if(life>0){o.own.uShade.value*=1-life;o.own.uLW.value=L.lw*px*o.pen*(1-.4*life);if(o!==core||core.s.so.color==='black')o.real.material.emissive.setScalar(o.own.uSel.value*.1)}
      // pulled apart: up a tower, outward from the middle of anything else
      const e=st.explode;let x=o.base[0],y=0,z=o.base[2];
      if(e>0){if(tall)y+=o.yr*B.H*.55*e;else{x*=1+.7*e;z*=1+.7*e}}     // along its own layout, so a row of parts stays a row
      // what moves, once it stands
      const live=Math.max(0,t-END+1);
      if(live>0&&o.s.move){const m=o.s.move;
        if(m==='spin')o.grp.rotation.y=live*.6;
        else if(m==='bob')y+=Math.sin(live*1.4+o.rank*9)*Math.max(.05,o.tall*.04);
        else if(m==='drift'){const span=B.R*2.6;x=((o.base[0]+live*.35+span/2)%span+span)%span-span/2}
        else if(m==='orbit'&&kepler){const rr=o.r,a2=o.a1+live*.55*Math.pow(near/rr,1.5);x=Math.cos(a2)*rr;z=Math.sin(a2)*rr;o.grp.rotation.y=live*.5}   // the nearer, the faster
        else if(m==='orbit'){const a2=o.a0+live*.22,rr=o.r>B.R*.02?o.r:B.R*.3;x=Math.cos(a2)*rr;z=Math.sin(a2)*rr;o.grp.rotation.y=-a2-Math.PI/2+Math.PI;y+=Math.sin(live*1.1+o.rank*5)*.25}
      }
      o.grp.position.set(x,y,z);
      o.own.uSel.value+=((st.sel===o.s.i||st.hover===o.s.i?1:0)-o.own.uSel.value)*.25;
    });
    U.uAmp.value=.05*ease((t-END+1)/2);
    if(wx)wx.material.uniforms.uOn.value=ease((t-END+1.2)/2.5);
    // a hologram is swept in from the projector up
    U.uTop.value=holo?ease((t-.5)/3.4)*(B.H*1.7+1)+.001:1e4;
    U.uDim.value=holo?.9+.1*Math.sin(t*23.)*Math.sin(t*3.1):1;
    sheetU.uShow.value=holo?ease(t/.6):ease((t-RISE0+.4)/2.2);
    if(Math.abs(st.explodeTo-st.explode)>.002){st.explode+=(st.explodeTo-st.explode)*.14;moving=true}else st.explode=st.explodeTo;
    // the eye: over the sheet while it is drawn, then down and round it
    const k=holo?1:ease((t-RISE0+.5)/3.2);
    const EL=model.el||.46,AZ=model.az||1.95;
    const elA=holo?Math.max(.4,EL*.8):1.44+(EL-1.44)*k,azA=model.map?AZ:(holo?AZ-.05:AZ-.55+.55*k)+(st.user?0:Math.max(0,t-END)*.04)+(holo&&!st.user?t*.1:0);
    const el=Math.max(.06,Math.min(1.5,elA+st.elU)),az=azA+st.azU;
    const cy=(holo?B.H*.45-lift*.3:B.H*.42*k)+(tall?B.H*.25*st.explode:0);
    // far enough that every corner of its box is on the sheet, and no farther
    const dx=Math.cos(az)*Math.cos(el),dy=Math.sin(el),dz=Math.sin(az)*Math.cos(el);     // towards the eye
    const rx=-Math.sin(az),rz=Math.cos(az),ux=-Math.cos(az)*dy,uy=Math.cos(el),uz=-Math.sin(az)*dy;
    const tv=Math.tan(cam.fov*Math.PI/360)*.8,th=tv*cam.aspect,grow=1+st.explode*(tall?.45:.7);
    let fit=1;
    for(let c=0;c<8;c++){const px_=(c&1?B.W:-B.W)/2*grow,py_=(c&2?B.H*grow:(holo?-lift*.9:0))-cy,pz_=(c&4?B.D:-B.D)/2*grow;
      const zr=px_*dx+py_*dy+pz_*dz,xr=Math.abs(px_*rx+pz_*rz),yr=Math.abs(px_*ux+py_*uy+pz_*uz);
      fit=Math.max(fit,zr+xr/th,zr+yr/tv)}
    st.fit+=(fit-st.fit)*(st.fit>1?.12:1);
    // a tour, or a tapped name, brings the eye to one thing and back
    const goal=st.focus?1:0;st.fk+=(goal-st.fk)*.07;if(Math.abs(goal-st.fk)>.003)moving=true;else st.fk=goal;
    // from one thing to the next the eye travels, and pulls back on a long way: a cut from Thailand to Portugal says nothing of where either is
    let hop=0;
    if(st.focus){const f=st.focus,q=st.fp&&st.fk>.05?st.fp:(st.fp={x:f.x,y:f.y,z:f.z,r:f.r});
      hop=Math.hypot(f.x-q.x,f.z-q.z);const e=hop>.02?.11:1;
      q.x+=(f.x-q.x)*e;q.y+=(f.y-q.y)*e;q.z+=(f.z-q.z)*e;q.r+=(f.r-q.r)*e;if(hop>.02)moving=true}
    const fp=st.fp||{x:0,y:cy,z:0,r:B.R},fk=ease(st.fk);
    const tx=fp.x*fk,ty=cy+(fp.y-cy)*fk,tz=fp.z*fk;
    const dist=Math.min(st.fit*1.02,(st.fit+(Math.max(fp.r/tv/.46,2)-st.fit)*fk+hop*.9*fk))*st.zoom*(holo?.88:1);
    cam.position.set(tx+dx*dist,ty+dy*dist,tz+dz*dist);cam.lookAt(tx,ty,tz);
    if(walls.length&&life>=1){walls.forEach(o=>{const wl=o.wall;o.away=(cam.position.x*wl[0]+cam.position.z*wl[1])>wl[2]&&(dx*wl[0]+dz*wl[1])>.12});
      solids.forEach(o=>{const gone=o.wall?o.away:o.hung?o.hung.away:false;if(gone){o.real.visible=false;o.lines.visible=false;if(o.asset)o.asset.visible=false}else if(o.wall||o.hung)o.lines.visible=!o.asset})}
    haze.near=dist*1.15;haze.far=dist*1.15+Math.max(B.R,B.far)*9;
    cam.near=Math.max(.3,dist*.12);cam.far=dist*5+Math.max(B.R,B.far)*16;cam.updateProjectionMatrix();
    if(cv.width!==Math.round(Math.max(160,host.clientWidth)*px)||cv.height!==Math.round(Math.max(140,host.clientHeight)*px))size();
    R.render(S,cam);
    // names follow, and step aside for each other
    const W=host.clientWidth,H=host.clientHeight,used=[];
    tags.forEach(tg=>{const o=tg.o;v.set(o.grp.position.x,o.grp.position.y+o.h*o.grp.scale.y+.3,o.grp.position.z);const far_=cam.position.distanceTo(v);v.project(cam);
      const on=(holo?t>1.2+o.rank*2:t>RISE0+o.rank*RISEW+RISED*.8)&&v.z<1;
      let x=(v.x+1)/2*W,y=(1-v.y)/2*H-10;
      const clash=()=>used.some(u=>Math.abs(u.y-y)<20&&Math.abs(u.x-x)<(u.w+tg.w)/2);
      let hit=clash(),lead=9;
      if(on)for(let n=0;n<6&&hit&&y>40;n++){y-=21;lead+=21;hit=clash()}
      const show=on&&!hit&&x>20&&x<W-20&&y>14&&y<H-8;if(show)used.push({x,y,w:tg.w});
      if(tg.lead!==lead){tg.lead=lead;tg.el.style.setProperty('--lead',lead+'px')}
      const small=o.wide*H/(2*Math.tan(cam.fov*Math.PI/360)*Math.max(far_,.01))<9;if(small!==tg.small){tg.small=small;tg.el.classList.toggle('tiny',small)}
      tg.x=x;tg.y=y;tg.on=show;
      tg.el.style.transform=`translate(${x.toFixed(1)}px,${y.toFixed(1)}px) translate(-50%,-100%)`;tg.el.style.opacity=show?'1':'0';
      tg.el.style.pointerEvents=show?'':'none'});
    if(scaleEl){v.set(tx,ty,tz).project(cam);const x0=(v.x+1)/2*W;v.set(tx+rx,ty,tz+rz).project(cam);
      const ppu=Math.abs((v.x+1)/2*W-x0),want=90/Math.max(ppu,.01)/B.k,e=Math.pow(10,Math.floor(Math.log10(Math.max(want,1e-6))));
      const L=[1,2,5,10].map(f=>f*e).reduce((a,b)=>Math.abs(b-want)<Math.abs(a-want)?b:a),wpx=L*B.k*ppu;
      if(Math.abs(wpx-st.sw)>1||L!==st.sL){st.sw=wpx;st.sL=L;scaleEl.querySelector('i').style.width=wpx.toFixed(0)+'px';
        scaleTx.textContent=(L>=1?String(Math.round(L)):L.toPrecision(1))+' '+opts.unit}}
    if(window.MDL_ONFRAME)window.MDL_ONFRAME(cv,tags,host);
    if(!st.done&&t>=END){st.done=true;host.classList.add('mdl-built');if(opts.built)opts.built()}
    const alive=(now-st.lastTouch)/1000<MDL_LIFE_S;
    if(st.seek!=null){host.dataset.frame=String(st.seek);return}
    if(moving||alive){st.running=true;requestAnimationFrame(frame)}
    else host.classList.add('mdl-rest');
  };
  const wake=()=>{st.lastTouch=performance.now();host.classList.remove('mdl-rest');if(!st.running&&!st.stopped){st.running=true;requestAnimationFrame(frame)}};
  const dispose=()=>{if(st.stopped)return;st.stopped=true;
    S.traverse(o=>{if(o.geometry)o.geometry.dispose();if(o.isMesh&&o.material&&o.material.map)[o.material.map,o.material.normalMap,o.material.roughnessMap].forEach(x=>x&&x.dispose())});
    if(envTex)envTex.dispose();mats.forEach(m=>m.dispose());R.dispose();
    try{R.forceContextLoss()}catch(e){}
    if(ro)ro.disconnect()};
  // turning it: drag to turn, pinch or the buttons to come closer, a tap to pick
  let drag=null;const pts=new Map();
  cv.addEventListener('pointerdown',e=>{pts.set(e.pointerId,[e.clientX,e.clientY]);try{cv.setPointerCapture(e.pointerId)}catch(_){}
    drag={x:e.clientX,y:e.clientY,moved:0,az:st.azU,el:st.elU,pinch:0,zoom:st.zoom};wake()});
  cv.addEventListener('pointermove',e=>{
    if(!drag){   // pointing lights the thing under the pointer
      if(e.pointerType==='mouse'&&st.done){const i=pickAt(e);cv.style.cursor=i>=0&&opts.pick?'pointer':'grab';if(i!==st.hover){st.hover=i;wake()}}
      return}
    pts.set(e.pointerId,[e.clientX,e.clientY]);
    if(pts.size>=2){const a=[...pts.values()],d=Math.hypot(a[0][0]-a[1][0],a[0][1]-a[1][1]);
      if(!drag.pinch)drag.pinch=d;else st.zoom=Math.max(.35,Math.min(2.4,drag.zoom*drag.pinch/Math.max(d,1)));drag.moved=9;wake();return}
    const dx=e.clientX-drag.x,dy=e.clientY-drag.y;drag.moved=Math.max(drag.moved,Math.abs(dx)+Math.abs(dy));
    if(drag.moved>4){st.user=true;st.azU=drag.az+dx*.008;st.elU=drag.el+dy*.006;wake()}});
  const up=e=>{pts.delete(e.pointerId);if(!drag)return;const d=drag;if(!pts.size)drag=null;
    if(d.moved<=4&&st.done){const i=pickAt(e);st.sel=i===st.sel?-1:i;if(i>=0){if(opts.pick)opts.pick(B.solids[i].so,i);else if(opts.tap)opts.tap(i)}wake()}};
  cv.addEventListener('pointerup',up);cv.addEventListener('pointercancel',e=>{pts.delete(e.pointerId);drag=null});
  const pickAt=e=>{const r=cv.getBoundingClientRect();if(!r.width)return -1;
    ptr.set((e.clientX-r.left)/r.width*2-1,-((e.clientY-r.top)/r.height*2-1));ray.setFromCamera(ptr,cam);
    const hit=ray.intersectObjects(picks.filter(p=>p.visible||p.userData.real.visible),false).find(h=>!B.solids[h.object.userData.si].flat);
    return hit?hit.object.userData.si:-1};
  let ro=null;if(typeof ResizeObserver!=='undefined'){ro=new ResizeObserver(()=>{if(!host.isConnected){dispose();return}size();wake()});ro.observe(host)}
  if(opts.skip)st.t0-=END*1000;
  apply(style);size();st.running=true;requestAnimationFrame(frame);
  return {B,
    style:s=>{apply(s);st.t0=performance.now();st.done=false;st.user=false;st.azU=0;st.elU=0;host.classList.remove('mdl-built');wake()},
    replay:()=>{st.t0=performance.now();st.done=false;st.user=false;st.azU=0;st.elU=0;st.explodeTo=0;host.classList.remove('mdl-built');wake()},
    explode:on=>{st.explodeTo=on?1:0;wake()},
    zoom:f=>{st.zoom=Math.max(.35,Math.min(2.4,st.zoom*f));wake()},
    select:i=>{st.sel=i;wake()},
    // bring the eye to one named thing (by its place in the solids), or back to the whole
    focus:i=>{const o=i==null?null:solids.find(q=>q.s.i===i);if(o&&!st.done)st.t0=performance.now()-END*1000;   // a tour of a thing half built shows it built

      const cl=(x,m)=>Math.max(-m,Math.min(m,x));
      st.focus=o?{x:cl(o.grp.position.x,B.W*.6),y:Math.min((o.s.lo[1]+o.s.hi[1])/2,B.H),z:cl(o.grp.position.z,B.D*.6),
        // a river or a range of hills is wider than the sheet: the eye comes in to a part of it, never out
        // on a map the eye stops at a region: closer, the coast is the few points it was drawn from
        r:model.map?B.R*.14:Math.min(Math.max(Math.max(o.s.hi[0]-o.s.lo[0],o.s.hi[1]-o.s.lo[1],o.s.hi[2]-o.s.lo[2])/2,B.R*(model.whole?.3:.1)),B.R*(model.whole?.5:.34))}:null;st.sel=o?i:-1;wake()},
    named:tags.filter(tg=>!tg.o.s.so._quiet).map(tg=>({i:tg.o.s.i,text:tg.text,so:tg.o.s.so})),
    dispose,state:st};
}

/* ---------- the drawing with its controls: what a scene and a blueprint both mount ---------- */
/* model: {solids, style, weather, ground, title}. opts: tag(solid) → the name over it,
   pick(solid, i) → a tap on it, still: true for a drawing with no controls. */
function mdlMount(host,model,opts){
  opts=opts||{};
  host.classList.add('mdl');host.textContent='';
  const kept=opts.key?(MDL_KEEP[opts.key]=MDL_KEEP[opts.key]||{}):{};
  const start=MDL_LOOK[kept.style]?kept.style:(MDL_LOOK[model.style]?model.style:'real');
  const M={host,model,style:start,gl:null,note:so=>opts.note?opts.note(so):(so.note||'')};host._mdl=M;
  const still=opts.still||(window.STAGE_REPORT&&!window.MDL_THREE)||window.STAGE_STILL||stageReduced()||mdlLite()||!mdlGLok();
  const bar=sEl('div','mdl-bar');
  const paintStill=()=>{host.querySelectorAll('.mdl-svg').forEach(e=>e.remove());host.dataset.style=M.style;
    mdlStill(host,model,M.style,{tag:opts.tag});host.append(bar)};
  const seg=sEl('div','mdl-seg');seg.setAttribute('role','group');seg.setAttribute('aria-label','How it is drawn');
  const setStyle=s=>{M.style=s;kept.style=s;[...seg.children].forEach(b=>{const on=b.dataset.s===s;b.classList.toggle('on',on);b.setAttribute('aria-pressed',String(on))});
    if(M.gl)M.gl.style(s);else paintStill()};
  Object.keys(MDL_LOOK).forEach(s=>{const b=sEl('button','mdl-b'+(s===start?' on':''),MDL_LOOK[s].name.slice(0,s==='paper'?5:4));b.append(sEl('span','mdl-w',MDL_LOOK[s].name.slice(s==='paper'?5:4)));
    b.type='button';b.dataset.s=s;b.setAttribute('aria-label',MDL_LOOK[s].name);
    b.setAttribute('aria-pressed',String(s===start));b.onclick=()=>setStyle(s);seg.append(b)});
  if(!window.STAGE_STILL&&!opts.still)bar.append(seg);
  if(still){paintStill();
    if(!window.STAGE_REPORT&&!opts.still&&(stageReduced()||mdlLite()))host.title='A still drawing: this screen draws it without motion';
    // the layout box settles after the first paint: draw it again to fit
    if(typeof ResizeObserver!=='undefined'){let last='';const ro=new ResizeObserver(()=>{if(!host.isConnected){ro.disconnect();return}
      const k=host.clientWidth+'x'+host.clientHeight;if(k!==last){last=k;paintStill()}});ro.observe(host)}
    return M}
  host.append(bar);
  const acts=sEl('div','mdl-acts');
  const btn=(text,title,fn)=>{const cut=text.indexOf(' '),b=sEl('button','mdl-b',cut<0?text:text.slice(0,cut));if(cut>0)b.append(sEl('span','mdl-w',text.slice(cut)));
    b.type='button';b.title=title;b.setAttribute('aria-label',title);b.onclick=fn;acts.append(b);return b};
  let apart=false;
  const ex=btn('✥ Pull apart','Pull it apart, or put it back',()=>{apart=!apart;ex.classList.toggle('on',apart);ex.setAttribute('aria-pressed',String(apart));if(M.gl)M.gl.explode(apart)});
  ex.setAttribute('aria-pressed','false');
  btn('↻ Build again','Watch it being drawn and built again',()=>{apart=false;ex.classList.remove('on');if(M.gl)M.gl.replay()});
  btn('＋','Come closer',()=>M.gl&&M.gl.zoom(.82));btn('－','Step back',()=>M.gl&&M.gl.zoom(1.22));
  (opts.more||[]).forEach(m=>btn(m.text,m.title,m.fn));
  // a clip of it being built, with sound, saved as a file: made off to the side, so this drawing is left as it is
  if(!window.STAGE_CLIP&&typeof MediaRecorder!=='undefined'){const cb=btn('⏺ Clip','Save a video of it being built, with sound',()=>{
    if(cb.disabled)return;cb.disabled=true;cb.classList.add('on');
    const box=sEl('div','mdl-clipbox');document.body.append(box);
    mdlClip(box,a=>mdlMount(a,model,{tag:opts.tag,note:opts.note,unit:opts.unit,maxTags:opts.maxTags,stack:opts.stack}),{title:model.title||'',style:M.style}).then(r=>{
      box.remove();cb.disabled=false;cb.classList.remove('on');if(!r)return;
      const a=document.createElement('a');a.href=URL.createObjectURL(r.blob);
      a.download=(String(model.title||'model').replace(/[^\w-]+/g,'-').slice(0,50)||'model')+(r.mime.indexOf('mp4')>=0?'.mp4':'.webm');
      document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(a.href),4000)})})}
  bar.append(acts);
  const hint=sEl('div','mdl-hint','Drag to turn it');host.append(hint);
  // the tour: the eye goes to each named thing in turn and says what it is; a tapped name does one stop
  const cap=sEl('div','mdl-cap');cap.setAttribute('aria-live','polite');cap.hidden=true;host.append(cap);
  const noteOf=so=>opts.note?opts.note(so):(so.note||'');
  let tour=0,at=-1;
  const stop=()=>{if(tour){clearTimeout(tour);tour=0}at=-1;cap.hidden=true;if(tb){tb.classList.remove('on');tb.setAttribute('aria-pressed','false')}if(M.gl)M.gl.focus(null)};
  const show=k=>{const n=M.gl.named[k];at=k;cap.textContent='';cap.append(sEl('b','',n.text));const nt=noteOf(n.so);if(nt)cap.append(sEl('span','',nt));
    cap.hidden=false;M.gl.focus(n.i);
    if(tour&&nt&&typeof VOICE!=='undefined'&&VOICE.tts&&typeof speakAs==='function'&&typeof agentName==='function')speakAs(agentName(),n.text+'. '+nt)};
  const step=k=>{if(!host.isConnected||!M.gl){tour=0;return}if(k>=M.gl.named.length){stop();return}
    show(k);tour=setTimeout(()=>step(k+1),Math.max(3800,noteOf(M.gl.named[k].so).length*55+2200))};
  let tb=null;
  mdlGL(host,model,start,{tag:opts.tag,pick:opts.pick,unit:opts.unit,maxTags:opts.maxTags,stack:opts.stack,
    credit:list=>{let c=host.querySelector('.mdl-credit');if(!c){c=sEl('div','mdl-credit');host.append(c)}c.textContent='Models: '+list.join(' · ')},seek:opts.seek!=null?opts.seek:window.MDL_SEEK,skip:!!kept.built,
    tap:i=>{const k=M.gl.named.findIndex(n=>n.i===i);if(tour){clearTimeout(tour);tour=0;tb&&tb.classList.remove('on')}if(k===at)stop();else if(k>=0)show(k)},
    built:()=>{if(!kept.built){hint.classList.add('on');try{if(typeof stageMusicOn==='function'&&stageMusicOn()&&typeof stageBell==='function')stageBell()}catch(e){}}kept.built=true}}).then(gl=>{
    if(!host.isConnected){if(gl)gl.dispose();return}
    if(!gl){hint.remove();acts.remove();cap.remove();paintStill();return}   // no renderer after all: the ink drawing
    M.gl=gl;host.append(bar,hint);if(!kept.built&&start!=='hologram')mdlSound(3.2);
    if(gl.named.length>1){tb=sEl('button','mdl-b','▸');tb.append(sEl('span','mdl-w',' Tour'));tb.type='button';tb.title='Go round it, one named thing at a time';
      tb.setAttribute('aria-label',tb.title);tb.setAttribute('aria-pressed','false');
      tb.onclick=()=>{if(tour||at>=0){stop();return}tb.classList.add('on');tb.setAttribute('aria-pressed','true');tour=1;step(0)};acts.prepend(tb)}});
  cv0(host,stop);
  return M;
}

/* turning it yourself ends a tour */
function cv0(host,stop){host.addEventListener('pointerdown',e=>{if(e.target&&e.target.tagName==='CANVAS')stop()})}

/* A dimension line beside the tallest named thing: a pole, two ticks and its height in words,
   as on a drawing. The height is the one the agent gave it. */
function mdlDimension(solids,unit){
  const back={mountain:1,cloud:1,bird:1,plane:1};let best=null;
  solids.forEach(so=>{if(so.label&&!(so.count>1)&&!so.tilt&&!back[so.shape]&&(!best||so.size[1]>best.size[1]))best=so});
  if(!best||best.size[1]<=0)return [];
  const h=best.size[1],w=best.size[0],t=h*.007,g=Math.max(w*.22,h*.05),x=best.at[0]+w/2+g,y=best.at[1],z=best.at[2];
  const txt=(h>=10?String(Math.round(h)):String(Math.round(h*10)/10))+' '+unit;
  return [{shape:'box',at:[x,y,z],size:[t,h,t],label:txt,note:'How tall '+best.label+' stands.'},
    {shape:'box',at:[x,y,z],size:[g*.9,t,t]},{shape:'box',at:[x,y+h-t,z],size:[g*.9,t,t]}];
}

/* The pen is heard while the plan is inked, and a bell when it stands: only when the person has
   the Stage's music on, and only from the context that music already opened. */
function mdlSound(seconds){
  try{if(typeof stageMusicOn!=='function'||!stageMusicOn()||typeof STAGE_MU==='undefined'||!STAGE_MU.ctx)return;
    const ctx=STAGE_MU.ctx,n=Math.floor(ctx.sampleRate*seconds),buf=ctx.createBuffer(1,n,ctx.sampleRate),d=buf.getChannelData(0);
    let on=0;for(let i=0;i<n;i++){if(i%Math.floor(ctx.sampleRate*.09)===0)on=Math.random()<.7?1:0;   // strokes, with the pen lifted between them
      d[i]=(Math.random()*2-1)*on*(.5+.5*Math.sin(i/ctx.sampleRate*38))}
    const src=ctx.createBufferSource(),bp=ctx.createBiquadFilter(),g=ctx.createGain();src.buffer=buf;bp.type='bandpass';bp.frequency.value=3400;bp.Q.value=.8;
    g.gain.setValueAtTime(0,ctx.currentTime);g.gain.linearRampToValueAtTime(.035,ctx.currentTime+.3);g.gain.linearRampToValueAtTime(0,ctx.currentTime+seconds);
    src.connect(bp);bp.connect(g);g.connect(STAGE_MU.master||ctx.destination);src.start();
  }catch(e){}
}

/* the scene kind */
/* A scene built in 3D takes the whole theater: its title and the narrator's line are laid over it. */
function stageWide(art,on){const sn=!window.STAGE_REPORT&&art.closest&&art.closest('.stg-scene');if(sn)sn.classList.toggle('k-3d',!!on)}
function stageModel(art,sc){
  const fr=sEl('div','stg-model');art.append(fr);stageWide(art,true);
  const cur=typeof STAGE!=='undefined'&&STAGE.scenes&&STAGE.scenes[STAGE.at];
  const space=sc.ground==='space',solids=(sc.solids||[]).concat(space?[]:mdlDimension(sc.solids||[],'m')),lines=[];
  // among the stars each thing that goes round has its path drawn, at its own distance from the middle
  if(space){let cx=0,cz=0,n=0;(sc.solids||[]).forEach(so=>{if(so.move!=='orbit'){cx+=so.at[0];cz+=so.at[2];n++}});if(n){cx/=n;cz/=n}
    const seen={};(sc.solids||[]).forEach(so=>{if(so.move!=='orbit')return;const r=Math.hypot(so.at[0]-cx,so.at[2]-cz),y=so.at[1]+so.size[1]/2,k=r.toFixed(2);
      if(r<1e-6||seen[k])return;seen[k]=1;const p=[];for(let i=0;i<=72;i++){const a=i/72*6.2832;p.push([cx+Math.cos(a)*r,y,cz+Math.sin(a)*r])}lines.push({p})})}
  mdlMount(fr,{solids,lines,style:sc.style,weather:sc.weather,ground:sc.ground,title:sc.title,el:space?.62:0},
    {key:cur&&cur.scene===sc?cur.id:'',unit:space?'':'m'});
}
function stageModelMs(){return 9500}

/* ---------- a blueprint's own model ---------- */
/* What the thing looks like, for the blueprint's 3D view: the solids the agent gave, or, for a
   tower with heights, its parts stacked to scale (each a storey of the outline). */
function bpModelOf(sc){
  if(sc.model&&sc.model.length)return {solids:sc.model,style:sc.style,ground:sc.ground,auto:false};
  if(sc.form!=='tower')return null;
  const ps=(sc.parts||[]).filter(p=>p.from!=null&&p.to!=null&&p.to>p.from);
  if(ps.length<2)return null;
  const lo=Math.min(...ps.map(p=>p.from)),hi=Math.max(...ps.map(p=>p.to)),span=hi-lo||1;
  const real=ps.filter(p=>p.width>1).map(p=>p.width),wide=real.length?Math.max(...real):span*.24;
  const wOf=p=>{const mid=((p.from+p.to)/2-lo)/span;
    return Math.max(p.width>1?p.width:p.width?p.width*wide:wide*(1-.55*mid),span*.012)};
  const up=ps.slice().sort((a,b)=>a.from-b.from);
  const solids=up.map((p,i)=>{const w=wOf(p),nx=up.slice(i+1).find(q=>q.from>=p.to-span*.01),hh=p.to-p.from;
    // it narrows towards the part above it, and its storeys are ruled round it
    return {shape:'cylinder',at:[0,p.from-lo,0],size:[w,hh,w],part:p.id,color:p.to<=0&&lo<0?'stone':'glass',
      _tp:nx?Math.max(.74,Math.min(1,wOf(nx)/w)):p.to>=hi-span*.01&&hh>w*4?.35:1,_bands:Math.max(1,Math.min(14,Math.round(hh/span*26)))}});
  // the ground it stands on, when part of it is below, and a rule beside it with the heights
  if(lo<0)solids.push({shape:'ring',at:[0,-lo-span*.003,0],size:[wide*3.4,span*.006,wide*3.4],label:'Ground'});
  const off=wide*1.25,t=span*.004,unit=sc.unit||'';
  solids.push({shape:'box',at:[off,0,0],size:[t,span,t]});
  stageTicks(lo,hi,5).concat([hi]).filter((v,i,a)=>v>=lo&&v<=hi&&a.indexOf(v)===i&&(v===hi||hi-v>span*.06)).forEach(v=>{
    solids.push({shape:'box',at:[off+wide*.09,v-lo-t/2,0],size:[wide*.18,t,t],label:bpFmt(v)+(unit?' '+unit:'')})});
  return {solids,style:sc.style,auto:true,unit:sc.unit||''};
}
function bpModelView(st){
  const {draw,svg}=st.el;svg.style.display='none';
  const mdl=bpModelOf(st.sc);if(!mdl){st.mode='parts';return false}
  const box=sEl('div','bp-look bp-model');draw.append(box);
  const name={};(function walk(ps){(ps||[]).forEach(p=>{name[p.id]=p;walk(p.parts)})})(st.sc.parts);
  const top={};(st.sc.parts||[]).forEach(t=>{(function walk(ps){(ps||[]).forEach(p=>{top[p.id]=t.id;walk(p.parts)})})([t])});
  // whole: the eye stays outside the one thing this is, and its glass is seen through
  mdlMount(box,{solids:mdl.solids,style:mdl.style,ground:mdl.ground,whole:true,el:mdl.ground==='space'?.5:0,title:st.sc.subject||st.sc.title},{key:st.sid,unit:mdl.unit||'',
    note:so=>{const p=so.part&&name[so.part];return so.note||(p?p.role||'':'')},
    tag:so=>so.label||(so.part&&name[so.part]?name[so.part].name:''),
    pick:so=>{if(!so.part||!top[so.part])return;
      // a tap reads the part in the panel; a second tap on it opens it
      const id=top[so.part],p=name[id];
      if(st.sel===id&&bpKids(p).length){st.mode='parts';bpGo(st,[id]);return}
      st.sel=id;bpSpec(st)}});
  return true;
}

/* ---------- a chart and a map, built as models ---------- */
/* The page turns a chart's own numbers and a map's own places into solids and ruled lines, so
   they are inked, raised and toured like any model. Every bar and pin carries its value in its
   name (a turned drawing is harder to read off than a flat one), the rule beside a chart is
   labelled, and the flat drawing is one button away. Nothing is added to the data: a note on a
   bar is its rank, worked out here from the numbers shown. */
var MDL_SERIES=['blue','orange','teal','pink','purple','gold','green','grey'];
function mdlOrd(n){const s=['th','st','nd','rd'],v=n%100;return n+(s[(v-20)%10]||s[v]||s[0])}
/* a rule up the back corner: a pole, a level line across for each round value, its value named */
function mdlRule(solids,lines,o){
  const t=.035;solids.push({shape:'box',at:[o.x,0,o.z],size:[t,o.h,t]});
  stageTicks(o.lo,o.hi,4).filter(v=>v>=o.lo&&v<=o.hi+1e-9).forEach(v=>{const y=(v-o.lo)*o.ky;
    if(y>.01)lines.push({p:[[o.x,y,o.z],[o.x1,y,o.z]]});
    solids.push({shape:'box',at:[o.x-.3,Math.max(0,y-t/2),o.z],size:[.6,t,t],label:o.fmt(v),_quiet:1})});
  lines.push({p:[[o.x,0,o.z],[o.x1,0,o.z],[o.x1,0,o.z1],[o.x,0,o.z1],[o.x,0,o.z]]});
}
function mdlOfChart(sc){
  const type=sc.chart_type||'line',series=(sc.series||[]).filter(s=>s&&(s.points||[]).length);
  if(!series.length||type==='pie'||type==='scatter')return null;
  const all=series.flatMap(s=>s.points).filter(p=>p[1]!=null&&isFinite(p[1]));
  if(all.length<2||all.length>220)return null;
  const xs=all.map(p=>p[0]),isNum=xs.every(x=>typeof x==='number'),dates=!isNum&&xs.every(x=>stageDate(x)!=null);
  const cats=[];xs.forEach(x=>{if(!cats.includes(x))cats.push(x)});
  const W=16,solids=[],lines=[],unit=sc.unit,vals=all.map(p=>p[1]),rows=series.length;
  const name=x=>dates?stageDateLabel(x):String(x);
  let yOf=null;
  if(type==='bar'){
    const Hh=8.5,signed=stageSigned(vals),top=Math.max(...vals.map(Math.abs))||1,ky=Hh/top;
    const n=cats.length,slot=W/n,bw=slot*.62,bd=Math.min(bw,2.4)*(rows>1?.8:1),gap=bd*1.45,D=gap*(rows-1)+bd;
    const ranked=all.slice().sort((a,b)=>Math.abs(b[1])-Math.abs(a[1])),label=new Set(ranked.slice(0,14)),first=name(ranked[0][0]);
    mdlRule(solids,lines,{x:-W/2-.5,x1:W/2+.2,z:-D/2-.5,z1:D/2+.5,h:Hh,lo:0,hi:top,ky,fmt:v=>(signed&&v?'±':'')+stageFmt(v,unit)});
    series.forEach((s,r)=>s.points.forEach(p=>{const v=p[1];if(v==null||!isFinite(v))return;
      const i=cats.indexOf(p[0]),rk=ranked.indexOf(p),who=name(p[0])+(rows>1&&s.name?' · '+s.name:'');
      const note=signed?(v<0?'A fall':'A rise')+(rk?', the '+mdlOrd(rk+1)+' biggest move of '+all.length+'.':', the biggest move of '+all.length+'.')
        :rk===0?'The highest of '+all.length+'.':mdlOrd(rk+1)+' of '+all.length+', '+Math.round((1-Math.abs(v)/top)*100)+'% below '+first+'.';
      solids.push({shape:'box',at:[-W/2+slot*(i+.5),0,D/2-bd/2-r*gap],size:[bw,Math.max(Math.abs(v)*ky,Hh*.004),bd],
        color:signed?(v<0?'red':'green'):rows>1?MDL_SERIES[r%8]:rk===0?'gold':'blue',
        label:label.has(p)?who+' '+(signed&&v<0?'▼ ':signed&&v>0?'▲ ':'')+stageFmtS(v,unit,signed):'',note,_name:who,_val:stageFmtS(v,unit,signed),_v:v})}));
    if(!signed)yOf=v=>v*ky;
  }else{
    const Hh=7.5;let lo=Math.min(...vals),hi=Math.max(...vals);
    if(type==='area'||(lo>0&&(hi-lo)>=hi*.35))lo=Math.min(lo,0);else if(lo>0)lo=stageTicks(lo,hi,4)[0];
    if(hi===lo)hi=lo+1;
    const ky=Hh/(hi-lo),xv=x=>isNum?x:dates?stageDate(x):cats.indexOf(x),xa=Math.min(...xs.map(xv)),xb=Math.max(...xs.map(xv));
    const X=x=>-W/2+(xb>xa?(xv(x)-xa)/(xb-xa):.5)*W,gap=1.7,D=gap*(rows-1);
    yOf=v=>(v-lo)*ky;
    mdlRule(solids,lines,{x:-W/2-.7,x1:W/2+.3,z:-D/2-.7,z1:D/2+.7,h:Hh,lo,hi,ky,fmt:v=>stageFmt(v,unit)});
    series.forEach((s,r)=>{const ps=s.points.filter(p=>p[1]!=null&&isFinite(p[1])).slice().sort((a,b)=>xv(a[0])-xv(b[0]));if(!ps.length)return;
      const z=D/2-r*gap,n=ps.length,sr=Math.max(.2,Math.min(.5,W/n*.5)),every=Math.max(1,Math.ceil(n*rows/44));
      const hiP=ps.reduce((a,b)=>b[1]>a[1]?b:a),loP=ps.reduce((a,b)=>b[1]<a[1]?b:a),a0=ps[0],z1=ps[n-1];
      lines.push({late:1,p:ps.map(p=>[X(p[0]),yOf(p[1]),z])});
      ps.forEach((p,i)=>{const x=X(p[0]),y=yOf(p[1]);
        if(type==='area'||i%every===0||p===z1)lines.push({p:[[x,0,z],[x,y,z]]});
        const key=p===z1||(rows===1&&(p===hiP||p===loP||p===a0));
        if(!key&&i%every)return;
        const ch=a0[1]?Math.round((z1[1]-a0[1])/Math.abs(a0[1])*100):0;
        const note=p===z1&&n>1?'From '+stageFmt(a0[1],unit)+' to '+stageFmt(z1[1],unit)+(a0[1]?': '+(ch>=0?'up ':'down ')+Math.abs(ch)+'%.':'.')
          :p===hiP?'The peak.':p===loP?'The low.':p===a0?'Where it starts.':'';
        solids.push({shape:'sphere',at:[x,Math.max(0,y-sr/2),z],size:[sr,sr,sr],color:MDL_SERIES[r%8],note,
          label:key?(p===z1&&s.name?s.name+' ':name(p[0])+' ')+stageFmt(p[1],unit):''})})});
  }
  if(yOf)(sc.marks||[]).forEach(m=>{if(m.y==null)return;const y=yOf(m.y);if(y<0||y>9)return;
    lines.push({late:1,p:[[-W/2-.5,y,-.9],[W/2+.2,y,-.9]]});
    solids.push({shape:'box',at:[W/2+.2,Math.max(0,y-.02),-.9],size:[.3,.04,.04],label:(m.text?m.text+' ':'')+stageFmt(m.y,unit),_quiet:1})});
  return {solids,lines,style:sc.style,el:.36,az:1.9,sun:[-.22,.82,.52]};
}
function mdlOfMap(sc,world){
  const pts=(sc.points||[]).filter(p=>p.lon!=null&&p.lat!=null);
  const regs=(sc.regions||[]).map(r=>({r,c:world.idx[String(r.country).toLowerCase()]})).filter(h=>h.c);
  if(!pts.length&&!regs.length)return null;
  let box=STAGE_VIEW[sc.view]||null;const lons=[],lats=[];
  pts.forEach(p=>{lons.push(p.lon);lats.push(p.lat)});
  regs.forEach(h=>h.c.r.forEach(ring=>{for(let i=0;i<ring.length;i+=2){lons.push(ring[i]/10);lats.push(ring[i+1]/10)}}));
  if(!box){let a=Math.min(...lons),b=Math.max(...lons),c=Math.min(...lats),d=Math.max(...lats);
    const pw=Math.max(12,(b-a)*.15),ph=Math.max(8,(d-c)*.15);
    box=[Math.max(-180,a-pw),Math.max(-60,c-ph),Math.min(180,b+pw),Math.min(85,d+ph)];if(box[2]-box[0]>230)box=STAGE_VIEW.world}
  let lo0=box[0],la0=box[1],lo1=box[2],la1=box[3];
  const midLat=(la0+la1)/2,kx=Math.cos(midLat*Math.PI/180)||1,bw=(lo1-lo0)*kx,bh=la1-la0,asp=Math.max(1.3,Math.min(2.1,bw/bh));
  if(bw/bh>asp){const nh=bw/asp;la0=Math.max(-89,midLat-nh/2);la1=Math.min(89,midLat+nh/2)}
  else{const nw=bh*asp/kx,mid=(lo0+lo1)/2;lo0=mid-nw/2;lo1=mid+nw/2}
  const Wm=60,S=Wm/((lo1-lo0)*kx),mx=(lo0+lo1)/2,mz=(la0+la1)/2,Dm=(la1-la0)*S,th=.14;
  const X=lon=>(Math.max(lo0,Math.min(lo1,lon))-mx)*kx*S,Z=lat=>-(Math.max(la0,Math.min(la1,lat))-mz)*S;
  const span=lo1-lo0,cap=span>150?150:span>60?240:360;   // a country cut to 48 points left gaps between neighbours, seen in a phone's video
  // an outline is cut at the sheet's edge (never pulled to it: that drew a wedge of land across the sea)
  const cut=P=>{[[0,lo0,1],[0,lo1,-1],[1,la0,1],[1,la1,-1]].forEach(e=>{const ax=e[0],lim=e[1],sg=e[2],inn=q=>(q[ax]-lim)*sg>=0,o=[];
    for(let i=0;i<P.length;i++){const a=P[i],b=P[(i+1)%P.length],ia=inn(a),ib=inn(b);
      if(ia)o.push(a);if(ia!==ib){const t=(lim-a[ax])/(b[ax]-a[ax]);o.push([a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t])}}P=o});return P};
  const ringOf=(ring,any)=>{const n=ring.length/2,step=Math.max(1,Math.ceil(n/cap)),ll=[],out=[];
    for(let i=0;i<n;i+=step)ll.push([ring[i*2]/10,ring[i*2+1]/10]);
    const inb=cut(ll);
    inb.forEach(g=>{const q=[X(g[0]),Z(g[1])],l=out[out.length-1];if(!l||Math.abs(l[0]-q[0])+Math.abs(l[1]-q[1])>.03)out.push(q)});
    while(out.length>3&&Math.abs(out[0][0]-out[out.length-1][0])+Math.abs(out[0][1]-out[out.length-1][1])<.03)out.pop();
    if(out.length<3)return null;
    let ar=0;out.forEach((a,i)=>{const b=out[(i+1)%out.length];ar+=a[0]*b[1]-b[0]*a[1]});ar=Math.abs(ar)/2;
    if(ar<1e-4||(!any&&ar<Wm*Dm*5e-5))return null;out.area=ar;return out};
  const solids=[],lines=[],rings=[];
  world.countries.forEach(c=>c.r.forEach(ring=>{const q=ringOf(ring);if(q)rings.push(q)}));
  if(rings.length)solids.push({shape:'_land',at:[0,0,0],size:[Wm,th,Dm],color:'sand',_rings:rings});
  // the lines of latitude and longitude, on the sea, and the sheet's edge
  const gs=span>150?30:span>50?10:5;
  for(let lo=Math.ceil(lo0/gs)*gs;lo<=lo1;lo+=gs)lines.push({p:[[X(lo),.01,Z(la0)],[X(lo),.01,Z(la1)]]});
  for(let la=Math.ceil(la0/gs)*gs;la<=la1;la+=gs)lines.push({p:[[X(lo0),.01,Z(la)],[X(lo1),.01,Z(la)]]});
  lines.push({p:[[X(lo0),.01,Z(la0)],[X(lo1),.01,Z(la0)],[X(lo1),.01,Z(la1)],[X(lo0),.01,Z(la1)],[X(lo0),.01,Z(la0)]]});
  // countries with a value stand up out of the land, as tall as the value
  const rv=regs.map(h=>h.r.value).filter(v=>v!=null),rs=stageSigned(rv),rm=v=>rs?Math.abs(v):v,r0=Math.min(...rv.map(rm)),r1=Math.max(...rv.map(rm));
  regs.forEach(h=>{const v=h.r.value,t=v!=null&&rv.length>1?(rm(v)-r0)/((r1-r0)||1):.5;
    const qs=h.c.r.map(ring=>ringOf(ring,true)).filter(Boolean).sort((a,b)=>b.area-a.area).filter((q,i)=>!i||q.area>Wm*Dm*5e-5);
    const col=rs&&v?(v<0?'red':'green'):mdlHex([.89+(.23-.89)*(.25+.75*t),.8+(.61-.8)*(.25+.75*t),.6+(.58-.6)*(.25+.75*t)]);
    qs.forEach((q,i)=>solids.push({shape:'_poly',at:[0,th,0],size:[1,.5+t*2.6,1],color:col,_ring:q,
      label:i?'':h.c.n+(v!=null?' '+stageFmtS(v,sc.unit,rs):''),note:i?'':(h.r.note||h.r.label||'')}))});
  // places: a pin as tall as its value, numbered when it has a note, in the order they were told
  const pv=pts.map(p=>p.value).filter(v=>v!=null),ps=stageSigned(pv),pm=v=>ps?Math.abs(v):v,p0=Math.min(...pv.map(pm)),p1=Math.max(...pv.map(pm));
  const noted=pts.filter(p=>p.note),tops=[];
  pts.forEach(p=>{const t=p.value!=null&&pv.length>1?(pm(p.value)-p0)/((p1-p0)||1):.5,h=pv.length?2.4+t*7.5:3.4;
    const x=X(p.lon),z=Z(p.lat),col=ps&&p.value?(p.value<0?'red':'green'):'red',n=noted.indexOf(p);
    solids.push({shape:'cylinder',at:[x,th,z],size:[.26,h,.26],color:'black',_tp:1.6});
    solids.push({shape:'sphere',at:[x,th+h-.15,z],size:[1.15,1.15,1.15],color:col,note:p.note||'',_name:String(p.label||'').split(',')[0].trim(),_val:p.value!=null?stageFmtS(p.value,sc.unit,ps):'',_v:p.value!=null?p.value:null,
      label:(n>=0?(n+1)+' · ':'')+String(p.label||'').split(',')[0].trim()+(p.value!=null?' '+stageFmtS(p.value,sc.unit,ps):'')});
    tops.push([x,th+h+.4,z])});
  // a journey: an arc in the air from each place to the next
  if(sc.route&&tops.length>=2&&tops.length<=12)for(let i=1;i<tops.length;i++){const a=tops[i-1],b=tops[i],d=Math.hypot(b[0]-a[0],b[2]-a[2]),arc=[];
    for(let k=0;k<=24;k++){const u=k/24;arc.push([a[0]+(b[0]-a[0])*u,a[1]+(b[1]-a[1])*u+Math.sin(u*Math.PI)*d*.22,a[2]+(b[2]-a[2])*u])}
    lines.push({late:1,p:arc})}
  // north is up and stays up: a map turned 40 degrees (az drifted as the clip ran) is a map nobody recognises
  return {solids,lines,ground:'water',style:sc.style,el:.95,az:Math.PI/2,map:true,sun:[-.5,.62,.4]};
}
/* Whether this screen builds charts and maps in 3D, and the person's choice to keep them flat. */
function stageD3ok(){return !(window.STAGE_REPORT&&!window.MDL_THREE)&&!window.STAGE_STILL&&!stageReduced()&&!mdlLite()&&mdlGLok()}
function stageD3flat(){try{return localStorage.getItem('stage.flat')==='1'}catch(e){return false}}   // '1' flat, '0' asked for 3D, nothing: 3D where there is room
function stageD3(art,sc,model,redraw,before){
  if(!model||!stageD3ok()||art.classList.contains('flat'))return false;     // on paper, under a picture of its own (24zo-story.js)
  const flip=flat=>{try{localStorage.setItem('stage.flat',flat?'1':'0')}catch(e){}art.textContent='';stageWide(art,false);redraw(art,sc)};
  // a phone's width holds a chart's names and values better flat: there it is built only when asked
  let asked=false;try{asked=localStorage.getItem('stage.flat')==='0'}catch(e){}
  if(stageD3flat()||(!asked&&art.clientWidth>0&&art.clientWidth<520)){const b=sEl('button','stg-d3btn','◈ 3D');b.type='button';b.title='Build this in 3D';b.onclick=()=>flip(false);art.append(b);return false}
  const host=sEl('div','stg-model stg-d3');art.insertBefore(host,before||null);stageWide(art,true);
  const cur=typeof STAGE!=='undefined'&&STAGE.scenes&&STAGE.scenes[STAGE.at];
  mdlMount(host,Object.assign({title:sc.title},model),{key:cur&&cur.scene===sc?cur.id+':3d':'',maxTags:24,stack:true,
    more:[{text:'▤ Flat',title:'The flat drawing, for reading the values closely',fn:()=>flip(true)}]});
  return true;
}

/* ---------- a clip: the build, the tour and its sound, as one video ---------- */
/* What a phone gets instead of a still picture, and what the Clip button saves. The drawing is
   made in `box` by `draw`, each of its frames is copied onto a tall canvas with its title, the
   names over it and the tour's caption, and that canvas is recorded with a soundtrack made
   here (a held chord, the pen, a swell as it rises, a bell when it stands) and, when the caller
   has one, the story read aloud. Real time: a clip of N seconds takes N seconds to make.
   o: {title, say, narr (a URL of audio), w, h, stops, style, kind, line}. Resolves {blob, mime, seconds}.
   A map or a chart (o.kind) is told as a count: its line first, then EVERY place or bar in turn with its
   number, and all of them on one board at the end. Reported from a phone as "there are 10 of these places,
   it has only sneak-peeked these": the tour stopped at five and never showed the whole. */
async function mdlClip(box,draw,o){
  o=o||{};const W=o.w||720,H=o.h||1280,TOP=150,BOT=190;
  box.style.cssText='position:fixed;left:-9999px;top:0;width:'+W+'px;height:'+(H-TOP-BOT)+'px;contain:strict';
  const art=sEl('div','stg-art');art.style.cssText='position:absolute;inset:0;display:flex;flex-direction:column';box.append(art);
  const cv=document.createElement('canvas');cv.width=W;cv.height=H;const g=cv.getContext('2d');
  let cap=null,capAt=0,done=false,frames=0,list=null,board=0,intro=0;
  const count=o.kind==='map'||o.kind==='chart',bare=x=>String(x||'').replace(/^\d+ · /,'');
  const wrap=(text,maxW,font)=>{g.font=font;const out=[];let line='';String(text||'').split(/\s+/).forEach(w=>{const t=line?line+' '+w:w;
    if(g.measureText(t).width>maxW&&line){out.push(line);line=w}else line=t});if(line)out.push(line);return out};
  const paint=(src,tags,host)=>{
    if(done||!box.contains(host))return;frames++;
    const st=host.dataset.style||'paper',dark=st==='hologram'||st==='blueprint';
    g.fillStyle=st==='hologram'?'#02060e':st==='blueprint'?'#0d3564':'#1c1611';g.fillRect(0,0,W,H);
    g.drawImage(src,0,TOP,W,H-TOP-BOT);
    g.textBaseline='middle';g.textAlign='center';
    // the names over it
    g.font='600 19px ui-monospace,Menlo,monospace';
    // counted: each thing wears its number, and only the one being told wears its name
    if(count&&list){const cur=cap?cap.k:-1;let curT=null;
      tags.forEach(t=>{const k=list.findIndex(n=>n.text===t.text);if(k<0||!(t.x>8&&t.x<W-8))return;const y=TOP+t.y+(t.lead||9)-9-14;if(y<TOP+12||y>H-BOT-6)return;
        if(k===cur){curT={t,y};return}
        g.fillStyle=dark?'rgba(6,24,46,.92)':'rgba(32,24,15,.88)';g.beginPath();g.arc(t.x,y,13,0,7);g.fill();
        g.fillStyle='#f4ead6';g.font='700 15px ui-monospace,Menlo,monospace';g.fillText(String(k+1),t.x,y+1)});
      if(curT){const t=curT.t,tx=(cur+1)+'  '+list[cur].name+(list[cur].val?'  '+list[cur].val:'');g.font='700 22px system-ui,sans-serif';
        const w=g.measureText(tx).width+30,x=Math.max(w/2+6,Math.min(W-w/2-6,t.x)),y=curT.y-8;
        g.fillStyle='#ffd98a';g.beginPath();g.roundRect(x-w/2,y-19,w,38,8);g.fill();
        g.beginPath();g.moveTo(t.x-7,y+18);g.lineTo(t.x+7,y+18);g.lineTo(t.x,y+28);g.fill();
        g.fillStyle='#20180f';g.fillText(tx,x,y+1)}}
    else tags.forEach(t=>{if(!t.on)return;const w=g.measureText(t.text).width+22,x=Math.max(w/2+4,Math.min(W-w/2-4,t.x)),y=TOP+t.y-16;
      g.fillStyle=dark?'rgba(6,24,46,.9)':'rgba(248,238,216,.94)';g.beginPath();g.roundRect(x-w/2,y-15,w,30,6);g.fill();
      g.strokeStyle=dark?'rgba(200,235,255,.5)':'rgba(32,24,15,.4)';g.lineWidth=1;g.stroke();
      g.beginPath();g.moveTo(t.x,y+15);g.lineTo(t.x,y+15+(t.lead||9));g.stroke();
      g.fillStyle=dark?'#dff4ff':'#20180f';g.fillText(t.text,x,y+1)});
    // the title above, the caption below
    g.fillStyle='#f4ead6';const tl=wrap(o.title,W-70,'700 34px system-ui,sans-serif').slice(0,2);
    tl.forEach((l,i)=>g.fillText(l,W/2,TOP/2+(i-(tl.length-1)/2)*42));
    if(count&&list){const now=performance.now(),n=list.length,gap=5,sw=(W-36-gap*(n-1))/n;
      // where it is in the count
      list.forEach((u,i)=>{const sx=18+i*(sw+gap);g.fillStyle='rgba(244,234,214,.2)';g.beginPath();g.roundRect(sx,14,sw,5,2.5);g.fill();
        if(board||(cap&&i<=cap.k)){g.fillStyle='#ffd98a';g.beginPath();g.roundRect(sx,14,sw,5,2.5);g.fill()}});
      const vmax=Math.max(0,...list.map(u=>u.v==null?0:Math.abs(u.v)));
      if(board){   // every one of them, on one sheet: the frame worth keeping
        const rh=Math.min(44,Math.floor(400/n)),hl=wrap(o.line,W-96,'500 20px system-ui,sans-serif').slice(0,2),hh=hl.length?hl.length*26+18:8,bh=hh+n*rh+18,by=H-34-bh,a=Math.min(1,(now-board)/400);
        g.globalAlpha=a;g.fillStyle='rgba(20,15,10,.9)';g.beginPath();g.roundRect(18,by,W-36,bh,14);g.fill();
        g.fillStyle='rgba(244,234,214,.78)';g.font='500 20px system-ui,sans-serif';hl.forEach((l,i)=>g.fillText(l,W/2,by+22+i*26));
        list.forEach((u,i)=>{const ra=Math.max(0,Math.min(1,(now-board-250-i*110)/300));if(!ra)return;g.globalAlpha=a*ra;const y=by+hh+i*rh+rh/2;
          if(vmax&&u.v!=null){g.fillStyle='rgba(255,217,138,.16)';g.beginPath();g.roundRect(72,y-rh/2+4,(W-72-40)*Math.abs(u.v)/vmax,rh-8,5);g.fill()}
          g.fillStyle='#ffd98a';g.font='700 17px ui-monospace,Menlo,monospace';g.textAlign='center';g.fillText(String(i+1),50,y+1);
          g.fillStyle='#f4ead6';g.font='600 '+(rh>36?23:19)+'px system-ui,sans-serif';g.textAlign='left';g.fillText(u.name.slice(0,30),84,y+1);
          g.textAlign='right';g.font='700 '+(rh>36?23:19)+'px ui-monospace,Menlo,monospace';g.fillText(u.val,W-52,y+1);g.textAlign='center'});
        g.globalAlpha=1}
      else if(cap){const a=Math.min(1,(now-capAt)/300),u=list[cap.k];g.globalAlpha=a;
        g.fillStyle='#ffd98a';g.font='700 19px ui-monospace,Menlo,monospace';g.fillText((cap.k+1)+' OF '+n,W/2,H-BOT+26);
        g.fillStyle='#f4ead6';g.font='700 34px system-ui,sans-serif';g.fillText((u.name+(u.val?'   '+u.val:'')).slice(0,36),W/2,H-BOT+66);
        if(vmax&&u.v!=null){const bw=W-200,f=Math.abs(u.v)/vmax*Math.min(1,(now-capAt)/700);g.fillStyle='rgba(244,234,214,.18)';g.beginPath();g.roundRect(100,H-BOT+92,bw,7,3.5);g.fill();
          g.fillStyle='#ffd98a';g.beginPath();g.roundRect(100,H-BOT+92,Math.max(7,bw*f),7,3.5);g.fill()}
        const ls=wrap(u.note,W-80,'500 25px system-ui,sans-serif').slice(0,2);ls.forEach((l,i)=>g.fillText(l,W/2,H-BOT+126+i*31));g.globalAlpha=1}
      else if(intro&&o.line){const a=Math.min(1,(now-intro)/500);g.globalAlpha=a;g.fillStyle='#f4ead6';   // what the numbers are, before any of them
        const ls=wrap(o.line,W-80,'500 27px system-ui,sans-serif').slice(0,3);ls.forEach((l,i)=>g.fillText(l,W/2,H-BOT+52+i*34));g.globalAlpha=1}}
    else if(cap){const a=Math.min(1,(performance.now()-capAt)/350);g.globalAlpha=a;
      g.fillStyle='#ffd98a';g.font='700 22px ui-monospace,Menlo,monospace';g.fillText(cap.name.toUpperCase().slice(0,44),W/2,H-BOT+38);
      g.fillStyle='#f4ead6';const ls=wrap(cap.note,W-80,'500 27px system-ui,sans-serif').slice(0,3);
      ls.forEach((l,i)=>g.fillText(l,W/2,H-BOT+76+i*33));g.globalAlpha=1}
    g.fillStyle='rgba(244,234,214,.5)';g.font='600 16px ui-monospace,Menlo,monospace';g.fillText('BENTO BOX AI',W/2,H-18);
  };
  window.MDL_ONFRAME=paint;
  const wait=ms=>new Promise(r=>setTimeout(r,ms));
  let rec=null,ctx=null;
  try{
    draw(art);
    // the drawing mounts at once or after its data arrives (a map waits for the world)
    let M=null;for(let i=0;i<80&&!(M&&M.gl);i++){await wait(100);const h=box.querySelector('.mdl');M=h&&h._mdl}
    if(!M||!M.gl)return null;
    // the drawing takes the whole frame: a map's notes and source line shared it, and the picture was stretched back to fit, its names off their pins
    {const h=box.querySelector('.mdl'),f=h.closest('.stg-d3,.stg-model')||h;f.style.cssText+=';position:absolute;inset:0;width:auto;height:auto;min-height:0;flex:none;z-index:5';
      if(f!==h)h.style.height='100%';await wait(120)}
    if(o.style&&MDL_LOOK[o.style]&&M.style!==o.style){M.style=o.style;M.gl.style(o.style)}else M.gl.replay();
    // a counted clip opens on the thing standing, not on eight seconds of it being drawn
    const SKIP=count&&M.style!=='hologram'?4.2:0;if(SKIP)M.gl.state.t0-=SKIP*1000;
    if(count){list=M.gl.named.slice(0,o.stops||12).map(n=>({i:n.i,text:n.text,so:n.so,name:n.so._name||bare(n.text),val:n.so._val||'',v:n.so._v==null?null:n.so._v,note:M.note(n.so)}));
      if(list.length<2)list=null}
    intro=performance.now();
    // the sound
    const AC=window.AudioContext||window.webkitAudioContext;ctx=new AC();try{await ctx.resume()}catch(e){}
    const out=ctx.createMediaStreamDestination(),t0=ctx.currentTime+.05,master=ctx.createGain();master.gain.value=1.7;master.connect(out);
    const tone=(f,at,dur,vol,type)=>{const os=ctx.createOscillator(),ga=ctx.createGain();os.type=type||'sine';os.frequency.value=f;
      ga.gain.setValueAtTime(0,t0+at);ga.gain.linearRampToValueAtTime(vol,t0+at+Math.min(.6,dur*.3));ga.gain.exponentialRampToValueAtTime(.0001,t0+at+dur);
      os.connect(ga);ga.connect(master);os.start(t0+at);os.stop(t0+at+dur+.1)};
    const noise=(at,dur,f0,f1,vol,chop)=>{const n=Math.floor(ctx.sampleRate*dur),b=ctx.createBuffer(1,n,ctx.sampleRate),d=b.getChannelData(0);let on=1;
      for(let i=0;i<n;i++){if(chop&&i%Math.floor(ctx.sampleRate*.09)===0)on=Math.random()<.7?1:0;d[i]=(Math.random()*2-1)*on}
      const sr=ctx.createBufferSource(),bp=ctx.createBiquadFilter(),ga=ctx.createGain();sr.buffer=b;bp.type='bandpass';bp.Q.value=.9;
      bp.frequency.setValueAtTime(f0,t0+at);bp.frequency.exponentialRampToValueAtTime(f1,t0+at+dur);
      ga.gain.setValueAtTime(0,t0+at);ga.gain.linearRampToValueAtTime(vol,t0+at+dur*.4);ga.gain.linearRampToValueAtTime(0,t0+at+dur);
      sr.connect(bp);bp.connect(ga);ga.connect(master);sr.start(t0+at)};
    const holo=M.style==='hologram',quiet=o.narr?.45:1;
    [110,164.8,220,261.6,329.6].forEach((f,i)=>tone(f,0,9.2,.05*quiet,i<2?'triangle':'sine'));       // the plan: A minor, held
    if(!holo)noise(.3,3,3000,3800,.05,true);                                                        // the pen
    noise(3.1,3.6,180,1400,.06*quiet,false);                                                        // it rises
    [880,1318.5,1760].forEach((f,i)=>tone(f,8.05+i*.07,2.6,.07,'sine'));                             // it stands
    [130.8,196,261.6,329.6,392,523.3].forEach((f,i)=>tone(f,8.3+i*.12,30,.04*quiet,i<2?'triangle':'sine'));   // it comes to life: C major, to the end
    let speak=0;
    if(o.narr){try{const buf=await ctx.decodeAudioData(await (await fetch(o.narr)).arrayBuffer());const sr=ctx.createBufferSource(),ga=ctx.createGain();
      sr.buffer=buf;ga.gain.value=1.5;sr.connect(ga);ga.connect(master);sr.start(t0+.9);speak=buf.duration+.9}catch(e){}}
    // the recorder: mp4 where this browser makes one, webm otherwise
    const mime=['video/mp4;codecs=avc1.42E01E,mp4a.40.2','video/webm;codecs=vp9,opus','video/webm;codecs=vp8,opus','video/webm'].find(m=>{try{return MediaRecorder.isTypeSupported(m)}catch(e){return false}});
    if(!mime)return null;
    const stream=new MediaStream(cv.captureStream(30).getVideoTracks().concat(out.stream.getAudioTracks())),chunks=[];
    rec=new MediaRecorder(stream,{mimeType:mime,videoBitsPerSecond:3e6,audioBitsPerSecond:128000});
    rec.ondataavailable=e=>{if(e.data&&e.data.size)chunks.push(e.data)};
    const ended=new Promise(r=>{rec.onstop=r});rec.start(500);const began=performance.now();
    // the build, then round its named things, then the whole once more
    const keep=setInterval(()=>{try{M.gl.zoom(1)}catch(e){}},list?400:3000);   // a drawing at rest paints nothing, and the board is painted with it
    const built=(holo?5.2:M.style==='real'?10.8:8.6)-SKIP;await wait(built*1000);
    const stops=list||M.gl.named.slice(0,o.stops||5);let k=0;
    for(const n of stops){const note=M.note(n.so);cap={name:n.text,note,k:k++};capAt=performance.now();M.gl.focus(n.i);
      await wait(list?Math.max(3000,note.length*62+2400):Math.max(2700,(n.text.length+note.length)*68+1300))}
    cap=null;intro=0;M.gl.focus(null);
    if(list){await wait(1100);board=performance.now();await wait(1200+list.length*110+3200)}
    await wait(Math.max(list?300:2200,(speak-(performance.now()-began)/1000)*1000+600));
    clearInterval(keep);const secs=(performance.now()-began)/1000;
    master.gain.linearRampToValueAtTime(0,ctx.currentTime+.4);await wait(450);
    await mdlClipDrain(rec,chunks);
    rec.stop();await ended;done=true;
    return {blob:new Blob(chunks,{type:mime.split(';')[0]}),mime:mime.split(';')[0],seconds:secs,frames};
  }catch(e){return null}
  finally{done=true;if(window.MDL_ONFRAME===paint)window.MDL_ONFRAME=null;try{if(rec&&rec.state!=='inactive')rec.stop()}catch(e){}try{if(ctx)ctx.close()}catch(e){}}
}
/* Stopping a recorder drops the pictures it has not encoded yet. On a machine drawing in software the encoder
   ran ten seconds behind a forty second clip (measured: 43 s of sound, 33 s of picture), so every video lost its
   ending. The recorder is paused, which takes no new pictures, and stopped once nothing more comes out of it. */
async function mdlClipDrain(rec,chunks){
  try{rec.pause()}catch(e){return}
  const size=()=>chunks.reduce((a,c)=>a+c.size,0);let last=size(),still=0;
  for(let i=0;i<60&&still<3;i++){await new Promise(r=>setTimeout(r,500));try{rec.requestData()}catch(e){}
    await new Promise(r=>setTimeout(r,60));const n=size();still=n-last<600?still+1:0;last=n}
}
/* A blueprint's walk-through as a video (stage.walk_html): its pictures one after another on the sheet, each
   moved through from top to bottom, its words under it and read over it. slides: [{img, head, text, narr}].
   The 3D clip's recorder and frame, with pictures in place of a model. Not for a screen: a screen opens the
   blueprint itself. */
async function mdlWalk(slides,o){
  o=o||{};const W=o.w||720,H=o.h||1280,TOP=176,BOT=292,PX=18,PW=W-PX*2,AV=H-TOP-BOT;
  const cv=document.createElement('canvas');cv.width=W;cv.height=H;const g=cv.getContext('2d');
  const wait=ms=>new Promise(r=>setTimeout(r,ms));
  const wrap=(text,maxW,font)=>{g.font=font;const out=[];let line='';String(text||'').split(/\s+/).forEach(w=>{const t=line?line+' '+w:w;
    if(g.measureText(t).width>maxW&&line){out.push(line);line=w}else line=t});if(line)out.push(line);return out};
  let rec=null,ctx=null,tick=0;
  try{
    const pics=await Promise.all(slides.map(sl=>new Promise(r=>{const im=new Image();im.onload=()=>r(im);im.onerror=()=>r(null);im.src=sl.img})));
    const use=slides.map((sl,i)=>({sl,im:pics[i]})).filter(x=>x.im&&x.im.width);if(!use.length)return null;
    const AC=window.AudioContext||window.webkitAudioContext;ctx=new AC();try{await ctx.resume()}catch(e){}
    const out=ctx.createMediaStreamDestination(),master=ctx.createGain();master.gain.value=1.6;master.connect(out);
    for(const x of use){x.buf=null;
      if(x.sl.narr){try{x.buf=await ctx.decodeAudioData(await (await fetch(x.sl.narr)).arrayBuffer())}catch(e){}}
      const words=String(x.sl.text||'').split(/\s+/).length;
      x.dur=x.buf?Math.max(4,x.buf.duration+1.1):Math.max(4.6,Math.min(9.5,words*.27+2.4));
      x.sc=PW/x.im.width;x.h=x.im.height*x.sc;x.lines=wrap(x.sl.text,W-84,'500 25px system-ui,sans-serif')}
    const total=use.reduce((a,x)=>a+x.dur,0)+1,voiced=use.some(x=>x.buf),t0=ctx.currentTime+.05;
    const tone=(f,at,dur,vol,type)=>{const os=ctx.createOscillator(),ga=ctx.createGain();os.type=type||'sine';os.frequency.value=f;
      ga.gain.setValueAtTime(0,t0+at);ga.gain.linearRampToValueAtTime(vol,t0+at+Math.min(1.2,dur*.3));ga.gain.exponentialRampToValueAtTime(.0001,t0+at+dur);
      os.connect(ga);ga.connect(master);os.start(t0+at);os.stop(t0+at+dur+.1)};
    const quiet=voiced?.4:1;
    [110,164.8,220,261.6,329.6].forEach((f,i)=>tone(f,0,total+.5,.045*quiet,i<2?'triangle':'sine'));   // the sheet: A minor, held
    const mime=['video/mp4;codecs=avc1.42E01E,mp4a.40.2','video/webm;codecs=vp9,opus','video/webm;codecs=vp8,opus','video/webm'].find(m=>{try{return MediaRecorder.isTypeSupported(m)}catch(e){return false}});
    if(!mime)return null;
    let cur=0,curAt=performance.now(),frames=0;
    const ease=p=>p<.5?2*p*p:1-Math.pow(-2*p+2,2)/2;
    const pic=(x,t,a)=>{                                    // one picture, at t seconds into its turn
      g.save();g.globalAlpha=a;g.beginPath();g.roundRect(PX,TOP,PW,AV,14);g.clip();
      g.fillStyle='#0b0d1a';g.fillRect(PX,TOP,PW,AV);
      if(x.h<=AV)g.drawImage(x.im,PX,TOP+(AV-x.h)/2,PW,x.h);
      else{const p=ease(Math.max(0,Math.min(1,(t-1)/Math.max(1,x.dur-2.2))));
        g.drawImage(x.im,0,(x.h-AV)*p/x.sc,x.im.width,AV/x.sc,PX,TOP,PW,AV)}
      g.restore();g.save();g.globalAlpha=a;g.strokeStyle='rgba(160,214,255,.35)';g.lineWidth=1.5;g.beginPath();g.roundRect(PX,TOP,PW,AV,14);g.stroke();g.restore()};
    const frame=()=>{frames++;const x=use[cur],t=(performance.now()-curAt)/1000,a=Math.min(1,t/.5);
      g.fillStyle='#0a2444';g.fillRect(0,0,W,H);
      g.strokeStyle='rgba(160,214,255,.055)';g.lineWidth=1;g.beginPath();
      for(let i=40;i<W;i+=40){g.moveTo(i+.5,0);g.lineTo(i+.5,H)}for(let j=40;j<H;j+=40){g.moveTo(0,j+.5);g.lineTo(W,j+.5)}g.stroke();
      // where it is in the walk
      const n=use.length,gap=6,sw=(W-36-gap*(n-1))/n;
      use.forEach((u,i)=>{const sx=18+i*(sw+gap);g.fillStyle='rgba(223,244,255,.22)';g.beginPath();g.roundRect(sx,22,sw,5,2.5);g.fill();
        const f=i<cur?1:i===cur?Math.min(1,t/u.dur):0;if(f>0){g.fillStyle='#ffd98a';g.beginPath();g.roundRect(sx,22,sw*f,5,2.5);g.fill()}});
      g.textAlign='center';g.textBaseline='middle';
      g.fillStyle='#f4ead6';const tl=wrap(o.title,W-70,'700 33px system-ui,sans-serif').slice(0,2);
      tl.forEach((l,i)=>g.fillText(l,W/2,100+(i-(tl.length-1)/2)*42));
      if(cur>0&&a<1)pic(use[cur-1],use[cur-1].dur,1);
      pic(x,t,a);
      g.globalAlpha=a;g.fillStyle='#ffd98a';g.font='700 21px ui-monospace,Menlo,monospace';
      g.fillText(String(x.sl.head||'').toUpperCase().slice(0,46),W/2,H-BOT+40);
      g.fillStyle='#f4ead6';g.font='500 25px system-ui,sans-serif';
      // more words than fit are shown a few lines at a time, as they are read
      const per=5,pages=Math.max(1,Math.ceil(x.lines.length/per)),pg=Math.min(pages-1,Math.floor(t/x.dur*pages));
      x.lines.slice(pg*per,pg*per+per).forEach((l,i)=>g.fillText(l,W/2,H-BOT+86+i*34));g.globalAlpha=1;
      g.fillStyle='rgba(244,234,214,.5)';g.font='600 16px ui-monospace,Menlo,monospace';g.fillText('BENTO BOX AI',W/2,H-18)};
    frame();
    const stream=new MediaStream(cv.captureStream(30).getVideoTracks().concat(out.stream.getAudioTracks())),chunks=[];
    rec=new MediaRecorder(stream,{mimeType:mime,videoBitsPerSecond:o.bits||1.3e6,audioBitsPerSecond:96000});
    rec.ondataavailable=e=>{if(e.data&&e.data.size)chunks.push(e.data)};
    const ended=new Promise(r=>{rec.onstop=r});rec.start(500);const began=performance.now();
    tick=setInterval(frame,33);
    for(let i=0;i<use.length;i++){const x=use[i];cur=i;curAt=performance.now();
      const at=ctx.currentTime-t0;[880,1318.5].forEach((f,k)=>tone(f,at+k*.06,1.6,.035,'sine'));             // a page turns
      if(x.buf){const sr=ctx.createBufferSource(),ga=ctx.createGain();sr.buffer=x.buf;ga.gain.value=1.5;sr.connect(ga);ga.connect(master);sr.start(ctx.currentTime+.45)}
      await wait(x.dur*1000)}
    const secs=(performance.now()-began)/1000;
    master.gain.linearRampToValueAtTime(0,ctx.currentTime+.4);await wait(450);
    clearInterval(tick);await mdlClipDrain(rec,chunks);rec.stop();await ended;
    return {blob:new Blob(chunks,{type:mime.split(';')[0]}),mime:mime.split(';')[0],seconds:secs,frames};
  }catch(e){return null}
  finally{clearInterval(tick);try{if(rec&&rec.state!=='inactive')rec.stop()}catch(e){}try{if(ctx)ctx.close()}catch(e){}}
}
function stageClipLeave(r){
  if(!r){window.STAGE_CLIP_DONE='none';return null}
  return new Promise(done=>{const fr=new FileReader();fr.onload=()=>{window.STAGE_CLIP_DATA={mime:r.mime,seconds:r.seconds,frames:r.frames,b64:String(fr.result).split(',')[1]};
    window.STAGE_CLIP_DONE='ok';done(r)};fr.readAsDataURL(r.blob)});
}
function stageWalk(slides,o){return mdlWalk(slides,o).then(stageClipLeave)}
/* A scene's clip, for the page a phone's video is made on (stage.clip_html): the answer is left on window. */
function stageClip(sc,o){
  const box=sEl('div','mdl-clipbox');document.body.append(box);
  return mdlClip(box,art=>stageDraw(art,sc),Object.assign({title:sc.title||sc.subject||'',kind:sc.kind,line:sc.caption||sc.say||''},o||{})).then(stageClipLeave);
}
