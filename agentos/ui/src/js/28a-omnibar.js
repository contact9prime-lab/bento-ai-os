/* ================= omnibar: the always-present prompt bar =================
   The OS's one prompt surface. It sits above the dock permanently and is the
   launcher too: Ctrl+Space (or Ctrl+K / Alt+Space) pops it — bar grows, results
   list rises above it, input focused and selected. Typing filters direct
   actions (intent grammar) + apps; Enter runs the highlighted row, or asks the
   agent when the row is "Ask …". Answers stream into cards above the bar. */
const OMNI={cid:null,matches:[],idx:0,pop:false,imgs:[]};

function omniPresence(force){
  const orb=$('#omni-orb'),inp=$('#omni-in');if(!orb)return;
  // A turn already on screen in Chat or an agent panel does not raise the bar over the
  // desktop: that was a second "Aria · reading the task" beside the window saying it.
  const shown=[...RUNNING].filter(c=>!(typeof turnInWindow==='function'&&turnInWindow(c)));
  const n=shown.length;
  orb.classList.toggle('busy',n>0);
  // `force`: the config just arrived (a signed-in person's agent has its own name) —
  // the bar is often focused at first paint, and the Aria it showed then would stay
  if(!inp||inp.value||(document.activeElement===inp&&!force))return;
  // The bar is the one thing always on screen, so it is often where somebody
  // looks to ask "is it stuck?" — it answers with the step, not with "working".
  // Home right below it says what is being made and how far it is: the bar stays an open question
  const said=n===1&&typeof workWords==='function'&&homeBoxShown()&&!!workWords(shown[0]);
  const live=n===1?actLine(shown[0]):'';
  const want=n>1?`${agentName()} · ${n} turns running…`
          :n&&!said?(live?`${agentName()} · ${live}`:`${agentName()} is working…`)
             :`Ask ${agentName()} anything`;      // the key is in the bar's tooltip and in Shortcuts: here it was cut off half-way
  if(!inp.title&&!(typeof isTouch==='function'&&isTouch()))inp.title='Ctrl+Space from anywhere';
  if(inp.placeholder!==want)inp.placeholder=want;   // once a second, only when it changed
}
/* ---- pop: the launcher state. Pure state — it never re-selects text, so
   popping open as you type can't swallow the next keystroke. ---- */
function omniPop(on){
  const bar=$('#omnibar'),inp=$('#omni-in');if(!bar)return;
  on=!!on;
  const changed=on!==OMNI.pop;
  OMNI.pop=on;
  bar.classList.toggle('pop',on);
  document.body.classList.toggle('omni-pop',on);
  if(on){
    // typing IS the other way to find an app, so the wall stands down rather
    // than sitting invisible behind the results it was just replaced by
    if(typeof deckFull==='function')deckFull(false);
    if(changed)popCloseAll();     // the palette is a popover too: not beside Quick Settings
    if(document.activeElement!==inp)inp.focus();
    omniRender(inp.value);
    // a bar docked on the right has no centring transform to keep: this threw it half its width left
    const x=getComputedStyle(bar).transform==='none'?'':'translateX(-50%) ';
    if(changed)Motion.run(bar,[{transform:x+'scale(.97)'},{transform:x+'scale(1)'}],
      {duration:180,easing:EASE.spring});
  }else{
    $('#omnilist').classList.remove('on');
    OMNI.matches=[];OMNI.idx=0;
    if(!OMNI.imgs.length&&!$('#omnicards').children.length)omniSummon(false);
  }
}
/* the hotkey entry point (Ctrl+Space / Ctrl+K / Alt+Space): focus, select what's
   there so you can just retype, and show the list */
function omniSummon(on){
  const bar=$('#omnibar');if(!bar)return;
  const want=on!==false;
  bar.classList.toggle('summoned',want);
  // In session mode the whole shell is behind the native windows, so a z-index
  // inside the page cannot help: the desktop itself has to come forward.
  if(typeof raiseShell==='function')raiseShell(want);
}
function omniFocus(){
  const inp=$('#omni-in');if(!inp)return;
  omniSummon(true);                       // come to the front, over any window
  if(typeof devChatOpen==='function')devChatOpen();
  inp.focus();inp.select();
  omniPop(true);
}
function omniOpen(){return OMNI.pop}

/* ---- the results list (direct actions first, then apps, then "ask") ----
   Ranking rules that keep it a LAUNCHER, not a search box:
   - the name is what matters; a hint only counts as a whole-word match
   - when anything matches by prefix/substring, scattered-letter matches are
     dropped entirely (they are what turned "logs" into "Clipboard Manager")
   - Bento apps outrank built-in actions, which outrank host apps */
function omniScore(q,it){
  const ql=q.toLowerCase();
  const t=palScore(q,it.label);                       // 3 prefix · 2 substring · 1 scattered
  // a word people use for it: "flow" is Missions, "channel" is Settings → Channels
  const w=typeof placeWordScore==='function'?placeWordScore(q,it.words):0;
  if(t>=2||w>=2)return Math.max(t,w);
  if((it.hint||'').toLowerCase().includes(ql))return 1.5;
  return t;                                           // 1 (scattered) or 0
}
function omniRender(q){
  const list=$('#omnilist');if(!list)return;
  q=(q||'').trim();
  const items=typeof palActions==='function'?palActions():[];
  const direct=q&&typeof palIntent==='function'?palIntent(q):[];
  let fuzzy;
  if(q){
    const scored=items.map(it=>({it,s:omniScore(q,it)})).filter(x=>x.s>0);
    const best=scored.reduce((m,x)=>Math.max(m,x.s),0);
    const kept=best>=1.5?scored.filter(x=>x.s>=1.5):scored;     // drop the scattered tail
    const rank=x=>x.s+(x.it.id?0.4:x.it.place?0.3:x.it.nat?0:0.2);   // apps > places > actions > host apps
    fuzzy=kept.sort((a,b)=>rank(b)-rank(a)).slice(0,Math.max(3,7-direct.length));
    fuzzy.forEach(x=>x.it._t=x.s);
    fuzzy=fuzzy.map(x=>x.it);
  }else fuzzy=items.slice(0,7);
  OMNI.matches=[...direct,...fuzzy];
  // a sentence is for the agent: it comes first, with at most three places under it
  const talk=q&&omniTalks(q)&&!direct.length;if(talk)OMNI.matches=OMNI.matches.slice(0,3);
  if(q)OMNI.matches[talk?'unshift':'push']({icon:'▲',label:`Ask ${agentName()}: “${q}”`,hint:'send to the agent · ⇧⏎',
    ask:true,run:()=>omniAsk(q)});
  OMNI.idx=omniDefaultIdx(q,direct);
  omniPaint();
  if(q&&!direct.length&&typeof palIntentAsync==='function')palIntentAsync(q);
}
/* What should Enter do? Launch, unless the query reads like something to ask. */
function omniTalks(q){
  return q.split(/\s+/).length>3||/\?$/.test(q)||/^(what|who|why|how|when|where|is|are|can|should|do|does|tell|explain|summar|write|find out)\b/i.test(q);
}
function omniDefaultIdx(q,direct){
  if(!q)return 0;
  if(direct.length)return 0;                                    // a command → run it
  const top=OMNI.matches[0];
  if(omniTalks(q))return 0;                                      // the ask is first
  if(top&&!top.ask&&(top._t>=2))return 0;       // a name → launch it
  return OMNI.matches.length-1;                                 // otherwise → ask
}
function omniPaint(){
  const list=$('#omnilist');if(!list)return;
  if(!OMNI.matches.length){list.classList.remove('on');list.innerHTML='';return}
  // section labels between groups (actions · apps · on this machine · ask):
  // emitted always, shown by the immersive look — see .omni-sec
  const kind=it=>it.ask?'Ask':it.intent?'Actions':it.id?'Apps':it.place?'In apps':it.nat?'On this machine':'More';
  let last='';
  list.innerHTML=OMNI.matches.map((it,i)=>{const k=kind(it);const sec=k!==last?`<div class="omni-sec">${k}</div>`:'';last=k;return sec+`<div class="palitem${i===OMNI.idx?' sel':''}${it.intent?' act':''}${it.ask?' ask':''}" data-i="${i}">
    ${it.id?appIcon(it.id,32):it.pid?appIcon(it.pid,32):it.nat?nativeIcon(it.nat,32):`<span class="pi">${it.icon||'▸'}</span>`}<span class="ptext"><div class="pl">${esc(it.label)}</div><div class="ph">${esc(it.hint||'')}</div></span>
    ${i<9?`<kbd class="ok">alt+${i+1}</kbd>`:''}</div>`}).join('')
    +`<div class="omni-hint"><span><kbd>⏎</kbd> ${OMNI.matches[OMNI.idx]&&OMNI.matches[OMNI.idx].ask?'ask':'launch'}</span><span><kbd>⇧⏎</kbd> always ask</span><span><kbd>alt+1…9</kbd> quick launch</span><span><kbd>↑↓</kbd> pick</span></div>`;
  list.classList.add('on');
  list.querySelectorAll('.palitem').forEach(el=>{
    el.onmousedown=e=>{e.preventDefault();omniRun(+el.dataset.i)};      // keep focus in the input
    el.onmousemove=()=>{OMNI.idx=+el.dataset.i;
      list.querySelectorAll('.palitem').forEach((x,i)=>x.classList.toggle('sel',i===OMNI.idx))};
  });
}
function omniRun(i){
  const it=OMNI.matches[i!==undefined?i:OMNI.idx];
  if(!it)return omniAsk($('#omni-in').value);
  $('#omni-in').value='';
  omniPop(false);
  it.run();
}
/* palIntentAsync (model-classified fallback) appends into whichever list is live */
function palRenderList(){omniPaint()}

/* The bar's threads — "From the prompt bar" in Chat's sidebar.
   Each is CREATED here rather than waited for. The turn you type can sit queued
   behind another one for half a minute, and while it did there was no
   conversation anywhere: the sidebar showed nothing, "Open in Chat" landed on
   whatever was open before, and the bar looked like it had swallowed the
   question. A thread that exists the moment you press Enter is the difference
   between a prompt bar and a text field that maybe did something. */
/* Which conversation a question from the bar goes to. It used to be ONE thread for
   ever, titled "◉ Desktop": every question anybody asked the bar landed at the bottom
   of it, so Chat's list showed "Desktop" and nothing else, and what was asked read as
   lost. Now a new question starts its own thread, titled with the question; a
   follow-up asked while the last answer's card is still up continues that thread,
   because that is a conversation. The thread exists before the send (POST
   /api/conversations) so the sidebar shows it the moment Enter is pressed. */
function omniTitle(q){
  const t=String(q||'').replace(/\s+/g,' ').trim();
  return t.length>60?t.slice(0,59).replace(/\s+\S*$/,'')+'…':(t||'A question');
}
async function omniThread(q){
  const open=[...document.querySelectorAll('#omnicards .ocard')].some(c=>c.dataset.cid===OMNI.cid);
  if(OMNI.cid&&open)return OMNI.cid;
  OMNI.cid=null;
  try{
    const r=await fetch('/api/conversations',{method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({origin:'omni',title:omniTitle(q),surface:'gui'})});
    const d=await r.json();
    if(d&&d.id){OMNI.cid=d.id;if(typeof loadConvs==='function')loadConvs()}
  }catch(e){}
  return OMNI.cid;
}
function omniCard(question){
  const wrap=$('#omnicards');
  const card=document.createElement('div');card.className='ocard';
  card.innerHTML=`<div class="oc-q">${esc(question)}</div><div class="oc-feed"></div>
    <div class="oc-tools"><button class="oc-stopnow" style="display:none">◼ Stop</button>
      <button class="oc-chat">Open in Chat</button><button class="oc-x">✕</button></div>`;
  wrap.appendChild(card);
  wrap.classList.add('raised');
  if(typeof devChatOpen==='function')devChatOpen();
  while(wrap.children.length>3)wrap.firstChild.remove();
  popIn(card,{origin:'bottom'});
  const close=()=>{popOut(card,()=>{card.remove();
    if(!wrap.children.length){wrap.classList.remove('raised');if(!OMNI.pop)omniSummon(false)}})};
  card.querySelector('.oc-x').onclick=close;
  // this card's own thread — a later question may already have started another one
  card.dataset.cid=OMNI.cid||'';
  card.querySelector('.oc-chat').onclick=()=>{const cid=card.dataset.cid||OMNI.cid;openApp('chat');if(cid)openConv(cid);close()};
  card._close=close;
  return {card,feed:card.querySelector('.oc-feed'),close};
}
/* A window coming to the front takes the cards with it — under it. A card is
   raised above windows while it answers (so an answer is never behind your work),
   and it used to stay there for its whole 30s linger: ask from the bar, open the
   app the card suggests, and the card sat over that app's composer. Finished
   cards leave on the next focus; a card still streaming just drops below the
   window and is there again when the window goes. */
function omniCardsYield(){
  const wrap=$('#omnicards');if(!wrap||!wrap.children.length)return;
  wrap.classList.remove('raised');
  if(typeof devChatKeeps==='function'&&devChatKeeps())return;   // the panel keeps its answers
  [...wrap.children].forEach(c=>{if(c.dataset.done&&c._close&&!c.matches(':hover'))c._close()});
}
function omniContext(){
  const open=[];WM.wins.forEach(w=>{if(!w.min)open.push(w.app.title)});
  return [
    `You are ${agentName()}, answering from the Bento omnibar — the always-present prompt bar on the desktop.`,
    `The user asked in passing; be FAST and BRIEF (1-3 sentences unless asked for more), and prefer acting`,
    `through tools over explaining. It is its own thread in Chat, titled with what they asked.`,
    open.length?`Open right now: ${open.join(', ')}. Current desktop ${curDesk}/${DESKS}, theme ${CURRENT_THEME}.`:'',
  ].filter(Boolean).join('\n');
}
/* ---- attachments: a screenshot is often the whole question ---- */
function omniShots(){
  let box=$('#omni-shots');
  if(!box){box=document.createElement('div');box.id='omni-shots';$('#omnibar').appendChild(box)}
  box.innerHTML=OMNI.imgs.map((u,i)=>`<span class="oshot"><img src="${u}"><button data-i="${i}" title="Remove">✕</button></span>`).join('');
  box.classList.toggle('on',OMNI.imgs.length>0);
  box.querySelectorAll('button').forEach(b=>b.onclick=e=>{e.stopPropagation();OMNI.imgs.splice(+b.dataset.i,1);omniShots()});
}
function omniAddImage(fileOrUrl){
  const done=u=>{if(OMNI.imgs.length>=IMG_MAX_PER_TURN)return toast(`up to ${IMG_MAX_PER_TURN} images`);OMNI.imgs.push(u);omniShots()};
  if(typeof fileOrUrl==='string')return done(fileOrUrl);
  downscaleImage(fileOrUrl,done);     // the one downscale every surface uses (04a-copilot.js)
}
async function omniShoot(){
  if(!cap('screen.capture').available)return toast('screen capture is not available here');
  toast('capturing the screen…');
  try{
    const r=await fetch('/api/screenshot',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({area:'full',inline:true})});
    const d=await r.json();
    if(!r.ok||!d.data_url)return toast(d.error||'could not capture the screen');
    omniAddImage(d.data_url);
    omniFocus();
  }catch(e){toast('screenshot failed')}
}
async function omniAsk(q,automation){
  q=(q||'').trim();
  const imgs=OMNI.imgs.slice();
  if(!q&&!imgs.length)return;
  if(!q)q='What do you see here?';
  const inp=$('#omni-in');inp.value='';
  OMNI.imgs=[];omniShots();
  omniPop(false);
  if(/^\/(goals?|missions?|projects?)\b/i.test(q)){openApp('chat');return setTimeout(()=>chatSlashThing(q),300)}   // the card is Chat's
  await omniThread(q);
  const {card,feed,close}=omniCard(q);
  const stopBtn=card.querySelector('.oc-stopnow');
  stopBtn.onclick=()=>{stopAgent(OMNI.cid);stopBtn.textContent='stopping…';stopBtn.disabled=true};
  const sink=miniFeed(feed,{scrollEl:feed,showThinking:false,
    onStart:()=>{stopBtn.style.display='';stopBtn.disabled=false;stopBtn.textContent='◼ Stop'},
    onEnd:()=>{
    stopBtn.style.display='none';
    card.dataset.done='1';
    if(typeof devChatNews==='function')devChatNews();
    // it stays until they do something else (omniCardsYield) or five minutes pass, unless the pointer is on it or an approval is pending
    setTimeout(()=>{if(card.isConnected&&!card.matches(':hover')&&!card.querySelector('.approval:not(.resolved)')
      &&!(typeof devChatKeeps==='function'&&devChatKeeps()))close()},300000);
  }});
  const ok=agentTurn({text:q,cid:OMNI.cid,origin:'omni',title:omniTitle(q),images:imgs,
    context:omniContext(),sink,automation,onCid:id=>{OMNI.cid=id;card.dataset.cid=id},
    onQueued:stop=>{
      const tools=card.querySelector('.oc-tools');
      // Only one stop on a card that has not started: "Stop" would kill the turn
      // running AHEAD of this one, which is what the button below says properly.
      stopBtn.style.display='none';
      if(tools.querySelector('.oc-stop'))return;
      const b=document.createElement('button');b.className='oc-stop';b.textContent='Stop current & send';
      b.onclick=()=>{b.disabled=true;b.textContent='stopping…';stop()};
      tools.prepend(b);
    }});
  if(!ok)close();
}
(function(){
  const inp=$('#omni-in'),bar=$('#omnibar');if(!inp)return;
  $('#omni-mic').innerHTML=svgMic(13);
  const shot=$('#omni-shot');
  if(shot){shot.innerHTML='▣';shot.onmousedown=e=>{e.preventDefault();omniShoot()}}
  // paste or drop an image straight onto the bar
  inp.addEventListener('paste',e=>{
    const files=clipboardImages(e);if(!files.length)return;
    e.preventDefault();files.forEach(omniAddImage);
  });
  ['dragover','drop'].forEach(ev=>bar.addEventListener(ev,e=>{
    if(!(e.dataTransfer&&[...(e.dataTransfer.types||[])].includes('Files')))return;
    e.preventDefault();
    if(ev==='drop')[...e.dataTransfer.files].filter(f=>f.type.startsWith('image/')).forEach(omniAddImage);
    bar.classList.toggle('dropping',ev==='dragover');
  }));
  bar.addEventListener('dragleave',()=>bar.classList.remove('dropping'));
  $('#omni-mic').onmousedown=e=>{e.preventDefault();jarvisMode(true)};
  $('#omni-chat').onmousedown=e=>{e.preventDefault();openApp('chat');if(OMNI.cid)openConv(OMNI.cid)};
  const fold=$('#omni-fold');
  if(fold){fold.onmousedown=e=>e.preventDefault();fold.onclick=()=>devChatToggle()}
  // pressing on the bar opens the Devices scene's panel; only a press or typing does, so a caret
  // the page puts there by itself never moves the board
  bar.addEventListener('pointerdown',e=>{if(!e.target.closest('button')&&typeof devChatOpen==='function')devChatOpen()});
  // clicking anywhere on the bar puts the caret in it
  bar.addEventListener('mousedown',e=>{if(!e.target.closest('button')&&e.target!==inp){e.preventDefault();omniFocus()}});
  // typing opens the launcher; clearing it collapses back to the bare bar
  inp.addEventListener('input',()=>{if(inp.value&&typeof devChatOpen==='function')devChatOpen();
    if(inp.value.trim())omniPop(true);else if(OMNI.pop)omniRender('')});
  inp.addEventListener('keydown',e=>{
    if(e.key==='ArrowDown'){e.preventDefault();OMNI.idx=Math.min(OMNI.idx+1,OMNI.matches.length-1);omniPaint();return}
    if(e.key==='ArrowUp'){e.preventDefault();OMNI.idx=Math.max(OMNI.idx-1,0);omniPaint();return}
    if(e.key==='Tab'&&OMNI.matches.length){e.preventDefault();omniRun();return}
    if(e.key==='Enter'){e.preventDefault();
      if(e.shiftKey){omniAsk(inp.value);return}         // ⇧⏎ always asks the agent
      if(OMNI.matches.length)omniRun();else omniAsk(inp.value);
      return}
    if(e.key==='Escape'){e.preventDefault();const was=inp.value;inp.value='';omniPop(false);omniSummon(false);inp.blur();
      if(!was&&typeof devChatFold==='function')devChatFold()}
  });
  // clicking away collapses the launcher (the bar itself stays, always)
  document.addEventListener('mousedown',e=>{
    if(e.target.closest('#omnibar')||e.target.closest('#omnilist')||e.target.closest('#omnicards'))return;
    if(OMNI.pop)omniPop(false);
    if(!$('#omnicards').children.length)omniSummon(false);        // back behind the windows
  });
  /* Double-tap Ctrl summons the bar — hands stay on the keyboard, no chord to learn. */
  let lastCtrl=0;
  document.addEventListener('keyup',e=>{
    if(e.key!=='Control')return;
    const now=Date.now();
    if(now-lastCtrl<450&&!OMNI.pop){lastCtrl=0;omniFocus();return}
    lastCtrl=now;
  });
  document.addEventListener('keydown',e=>{if(e.key!=='Control')lastCtrl=0});   // a chord is not a double-tap
  /* Alt+1…9 — always "launch the Nth thing in front of me": a result row when
     the launcher is open, otherwise the Nth app in the dock. */
  document.addEventListener('keydown',e=>{
    if(!e.altKey||e.ctrlKey||e.metaKey||e.shiftKey)return;
    const m=/^Digit([1-9])$/.exec(e.code||'')||/^([1-9])$/.exec(e.key||'');
    if(!m)return;
    e.preventDefault();
    const n=+m[1]-1;
    if(OMNI.pop&&OMNI.matches[n])return omniRun(n);
    const id=(typeof DOCK!=='undefined'&&DOCK[n])||null;
    if(id&&APPS[id]){openApp(id);toast('▸ '+APPS[id].title)}
  });
  // type-anywhere: printable keys with no text field focused land in the bar
  document.addEventListener('keydown',e=>{
    if(e.ctrlKey||e.metaKey||e.altKey)return;
    if(e.key.length!==1)return;                                   // printable only
    const t=document.activeElement;
    if(t&&(/^(input|textarea|select)$/i.test(t.tagName)||t.isContentEditable))return;
    // a terminal and a live window (the shared browser, a projected app) take their own keys
    if(e.target.closest&&(e.target.closest('.xterm')||e.target.closest('.sv')||e.target.closest('#setup-wiz')))return;
    // setup covers the bar: a key pressed before the first field has the caret goes into that field, not into
    // the bar behind it, where a name somebody typed at once ended up. A dialog keeps its keys the same way
    const over=document.querySelector('#ob-wiz')||[...document.querySelectorAll('.dlg-scrim')].pop();
    if(over){const f=[...over.querySelectorAll('input:not([type=checkbox]):not([type=radio]):not([type=file]),textarea')].find(x=>!x.value&&!x.disabled&&x.offsetParent);if(f)f.focus();return}
    // with Chat in front, what you type is for the chat you are looking at, not for the bar over it
    const cw=document.querySelector('.win.active .chatwrap #input');
    if(cw&&cw.offsetParent&&!document.body.classList.contains('deck-full'))return cw.focus();
    omniSummon(true);
    inp.focus();                                                  // the keypress lands in the bar
  });
  omniPresence();
  setInterval(omniPresence,4000);
})();
