/* ================= the ever-present agent: turn client + copilot panels =================
   One shared machinery for every embedded agent surface:
   - agentTurn(): send a turn on any conversation, with per-surface context and a sink
   - miniFeed(): a compact live renderer (text, thinking, tool cards, approvals)
   - copilot panels: a ✦ conversation inside every app window, scoped to that app
   The Chat window remains the full-history surface; these are the in-place hands. */

let PENDING_SINKS=[];
var ERRED={};           // conversations whose current turn hit an error (09-websocket.js reads it)
function claimConversation(ev){
  // Returns true when this new conversation belongs to an embedded surface
  // (omnibar/copilot) — the Chat window must not adopt it as currentConv.
  const i=PENDING_SINKS.findIndex(p=>p.origin===ev.origin);
  if(i>=0){
    const p=PENDING_SINKS.splice(i,1)[0];
    sinkOn(ev.id,p.sink);
    if(p.onCid)p.onCid(ev.id);
    return true;
  }
  return !!(ev.origin&&ev.origin!=='user');
}
/* The Office's chat and the Chat window are one conversation (initCopilot, shared).
   `var` because 09-websocket.js and 10-chat.js call these before or after this file
   runs, and a `let` here would be in its dead zone for them. */
var OFFICE_CHAT={cid:null,follow:null,mirror:null,retitle:null};
function officeChatFollow(){try{if(OFFICE_CHAT.follow)OFFICE_CHAT.follow()}catch(e){}}
function officeChatMirror(cid,text){try{if(OFFICE_CHAT.mirror)OFFICE_CHAT.mirror(cid,text)}catch(e){}}
// A new conversation started from the Office is the person's chat: Chat opens on it.
function officeChatAdopt(id){
  currentConv=id;OFFICE_CHAT.cid=id;
  try{if(OFFICE_CHAT.retitle)OFFICE_CHAT.retitle(id)}catch(e){}
  if(typeof feed!=='undefined'&&feed&&typeof openConv==='function')openConv(id);
  else if(typeof loadConvs==='function')loadConvs();
}
function chatMirrorUser(cid,text,imgs){
  if(typeof feed==='undefined'||!feed||currentConv!==cid||typeof userBubble!=='function')return;
  if(RUNNING.has(cid))return;                   // queued behind a turn: the queue strip shows it
  userBubble(text,imgs||[]);showWorking();setRunning(true);scrollDown(true);
}
function officeChatContext(){
  return `The person is writing to you from the Office, where they watch their team work. `
    +`This is their ordinary chat with you as the lead: decide who does the work, as you would anywhere.`;
}
/* One turn at a time per conversation is a server rule, so a second ask while
   the agent is busy gets QUEUED (and says so) instead of being dropped. */
const TURN_QUEUE=[];
function agentQueueFlush(cid){
  const i=TURN_QUEUE.findIndex(o=>o.cid===cid);
  if(i<0)return;
  const o=TURN_QUEUE.splice(i,1)[0];
  setTimeout(()=>agentTurn(o),150);
}
function agentTurn(o){
  // o: {text, cid?, origin, title?, context?, sink, onCid?, automation?: {name, run}}
  if(!ws||ws.readyState!==1){toast('not connected to the server');return false}
  if(o.cid&&RUNNING.has(o.cid)){
    TURN_QUEUE.push(o);
    if(o.sink){
      if(o.sink.start)o.sink.start();
      // Queued, and it has to SAY queued. The row is marked so the shared ticker
      // leaves it alone: the activity record belongs to the turn that is
      // running, so painting it here made a waiting card claim the other turn's
      // step — two cards showing "reading a file · 30s" while one of them had
      // not started at all.
      if(o.sink.queued)o.sink.queued(`waiting for the turn in front of it to finish`);
      else if(o.sink.status)o.sink.status({message:`queued — ${agentName()} is finishing something`});
    }
    // never a dead end: the caller can offer "stop what's running and send this now"
    if(o.onQueued)o.onQueued(()=>{
      try{ws.send(JSON.stringify({type:'abort',conversation_id:o.cid}))}catch(e){}
    });
    return true;
  }
  if(o.cid)sinkOn(o.cid,o.sink);
  else PENDING_SINKS.push({origin:o.origin,sink:o.sink,onCid:o.onCid});
  // Acknowledge the send HERE, not when the server says turn_start. Creating a
  // conversation, loading its history and waking the model take seconds, and
  // for all of them the panel used to look exactly like a message that never
  // left — the Chat window has always shown its working row on send, and this
  // is the same promise for every embedded surface.
  if(o.sink&&o.sink.start)o.sink.start({conversation_id:o.cid||''});
  ws.send(JSON.stringify({type:'chat',text:o.text,conversation_id:o.cid||null,
    images:o.images||[],model:'',surface:'gui',origin:o.origin||'user',title:o.title||'',
    context:o.context||'',...(o.stageAt?{stage_at:o.stageAt}:{}),...(o.automation?{automation:o.automation.name,automation_run:o.automation.run||''}:{}),
    ...(o.extra&&o.extra.merge?{merge:1}:{})}));
  return true;
}

/* ---- stopping: any turn, from anywhere, at any moment ---- */
function stopAgent(cid){
  if(!ws||ws.readyState!==1)return false;
  ws.send(JSON.stringify({type:'abort',conversation_id:cid||null}));   // no id = stop everything
  return true;
}
function stopAllAgents(){
  const n=RUNNING.size+((window.STUDIO&&STUDIO.building)?1:0);
  // drop anything queued behind it too, or the next turn starts the moment this one dies
  if(typeof TURN_QUEUE!=='undefined')TURN_QUEUE.length=0;
  if(!stopAgent(null))return toast('not connected to the server');
  toast(n?`stopping ${n} running turn${n>1?'s':''}…`:'nothing is running right now');
}

/* Every mini-feed's waiting line, repainted from the shared activity record —
   the same sentence and the same clock the Chat window shows. Called once a
   second from actTick(); a panel whose turn has ended has no record and falls
   back to whatever the last status said. */
function mfPaint(){
  document.querySelectorAll('.mf-working').forEach(el=>{
    const cid=el.dataset.cid;
    const t=el.querySelector('.mft'), c=el.querySelector('.mfc');
    // A queued row is not this conversation's live turn — the record belongs to
    // the one running ahead of it, so borrowing its sentence is a lie with a
    // clock on it. Its own wait is still timed, from its own t0.
    const q=el.dataset.queued==='1';
    if(t&&!q&&typeof actText==='function'&&ACT[cid])t.textContent=actText(cid);
    // Before turn_start there is no record yet, so the row keeps its own clock:
    // the seconds between pressing send and the server answering are the ones
    // that felt like nothing had happened.
    if(c)c.textContent=(!q&&typeof actClock==='function'&&ACT[cid])?actClock(cid)
      :(el.dataset.t0?actDur(Date.now()-(+el.dataset.t0)):'');
    if(q)return;
    // While a tool card is open right above it, the card IS the live line — two
    // copies of "running npm test · 12s" in a 300px panel is noise, not progress.
    el.classList.toggle('quiet',!!(ACT[cid]&&ACT[cid].phase==='tool'));
  });
}
/* ---- miniFeed: renders one conversation's live events into a container ---- */
/* Who is answering, at the top of each reply in a small feed: the same face and name
   Chat puts on its messages. The Office's own chat panel and the prompt bar's card had
   none, live or from history. */
function mfWho(speaker){
  return `<div class="mf-who">${chatWho(speaker?speaker:'@agent',
    esc(speaker?'@'+speaker.replace(/^@/,''):agentName()))}</div>`;
}
function miniFeed(box,opts){
  opts=opts||{};
  let body=null,text='',think=null,working=null,hud=null,who=null;
  const scroll=()=>stickDown(opts.scrollEl||box);   // follows only while you're at the end (00-core.js)
  const clearWorking=()=>{if(working){working.remove();working=null}};
  const ensureBody=()=>{
    if(!body){body=document.createElement('div');body.className='mf-body body';box.appendChild(body)}};
  // Which conversation this feed is watching. Known from the first event that
  // carries it — a brand-new thread has no id until the server names it.
  const bind=ev=>{if(working&&ev&&ev.conversation_id)working.dataset.cid=ev.conversation_id;
    // the play strip (24e) for this conversation goes just above the live row — every
    // app's agent panel and the prompt bar's card; the Office has its own canvas
    if(ev&&ev.conversation_id&&!opts.noStrip&&typeof playHost==='function')
      playHost(ev.conversation_id,()=>({parent:box,before:working&&working.isConnected?working:null}))};
  return {
    // Called twice on purpose: once locally the instant the message is sent,
    // then again on the server's turn_start. The second call must not wipe the
    // row and restart its clock — it only learns the conversation id.
    start(ev){
      if(working&&working.isConnected){
        bind(ev);
        // the server says who answers (`@researcher …` is the researcher)
        if(ev&&ev.speaker&&who&&who.isConnected){const h=document.createElement('div');
          h.innerHTML=mfWho(ev.speaker);const nw=h.firstElementChild;who.replaceWith(nw);who=nw}
        // `ev` means the send really happened — a row that had been marked
        // queued stops saying so here, or it would still read "queued" while
        // the answer streamed underneath it.
        if(ev&&working.dataset.queued==='1'){
          working.dataset.queued='';working.classList.remove('queued');
          working.dataset.t0=Date.now();
          working.querySelector('.mft').textContent='sent — waking the agent';
        }
        mfPaint();return}
      text='';body=null;think=null;clearWorking();
      if(opts.onStart)opts.onStart();
      if(opts.who!==false){const h=document.createElement('div');h.innerHTML=mfWho(ev&&ev.speaker);
        who=h.firstElementChild;box.appendChild(who)}
      working=document.createElement('div');working.className='mf-working';
      working.dataset.t0=Date.now();
      working.innerHTML='<span class="mfo"></span><span class="mft">sent — waking the agent</span><span class="mfc"></span>';
      box.appendChild(working);bind(ev);scroll();
      actSync();          // the row has its own clock now — start the ticker for it
    },
    status(ev){bind(ev);
      if(working&&ev.message){working.dataset.queued='';working.querySelector('.mft').textContent=ev.message}},
    /* A turn that has not started yet. Its own line, its own clock, and out of
       the shared ticker's reach until the server actually starts it. */
    queued(msg){
      if(!working)return;
      working.dataset.queued='1';
      working.classList.add('queued');
      working.querySelector('.mft').textContent='queued — '+msg;
    },
    thinking(t){
      // answer surfaces (cards) stay clean: the reasoning trace only says "thinking…"
      if(opts.showThinking===false){
        if(working)working.querySelector('.mft').textContent='thinking';
        return;
      }
      if(!think){think=document.createElement('div');think.className='think mf-think';box.insertBefore(think,working)}
      think.textContent+=t;think.scrollTop=think.scrollHeight;
    },
    delta(t){
      clearWorking();ensureBody();
      text+=t;body.innerHTML=md(text);scroll();
    },
    toolStart(ev,argStr){
      body=null;text='';think=null;bind(ev);
      const card=document.createElement('div');card.className='tool';card.dataset.mf=ev.call_id;
      // data-t0: actPaintTimers ages it once a second, so a long call is visibly long
      const arg=ev.detail||actDetail(ev.name,ev.args)||argStr;   // words, not JSON
      card.innerHTML=`<div class="head">${actStepHTML(ev.name)}<span class="targ" title="${esc(argStr)}">${esc(arg)}</span><span class="tstat run"${ev.pending_approval?'':` data-t0="${Date.now()}"`}>${ev.pending_approval?'awaiting approval':'running'}</span></div><div class="out"></div>`;
      toolCardWire(card,ev);
      box.insertBefore(card,working);scroll();mfPaint();
    },
    toolEnd(ev){
      const card=toolCardOf(box,`.tool[data-mf="${CSS.escape(ev.call_id)}"]`);
      if(card){delete card.dataset.ap;const st=card.querySelector('.tstat');
        const t0=+st.dataset.t0||0;st.removeAttribute('data-t0');
        const no=toolNotRun(ev);
        st.className='tstat '+(ev.ok?'ok':no?'':'fail');
        st.textContent=(ev.ok?'done':no?no.st:'failed')+(t0&&!no?' · '+actDur(Date.now()-t0):'');
        card.querySelector('.out').textContent=no?no.out:ev.output||'(no output)';
        if(!ev.ok&&!no)card.classList.add('open')}
      mfPaint();
      if(opts.onTool)opts.onTool(ev);
    },
    approval(apBox){box.insertBefore(apBox,working);scroll();return true},
    /* A huddle's turn (or its closing vote), the same card Chat draws (10b-huddle.js).
       Found by starting a huddle from the Office's own chat: the agents met at the
       table, and the panel said nothing but "replied". */
    say(ev){
      bind(ev);body=null;text='';
      if(typeof huddleCard!=='function')return;
      if(!hud||!hud.isConnected){
        const h=document.createElement('div');h.innerHTML=huddleCard([],[],false,'huddle');
        hud=h.firstElementChild;const m=hud.querySelector('.mut');if(m)m.remove();
        box.insertBefore(hud,working&&working.isConnected?working:null);
      }
      hud.insertAdjacentHTML('beforeend',huddleRow(ev));
      const who=[...new Set([...hud.querySelectorAll('.hud-row')].map(r=>r.dataset.sp))].filter(Boolean);
      const hd=hud.querySelector('.hud-head');
      if(hd)hd.innerHTML=who.map(n=>avatarImg(n,'av-tool')).join('')+`<span>huddle · ${esc(who.join(', '))}</span>`;
      scroll();
    },
    /* Built something? The door to it, right here — a card on the desktop is
       often the only place the turn is visible at all. */
    handoff(h){
      if(typeof handoffChip!=='function')return;
      const chip=handoffChip(h);
      if(working&&working.isConnected)box.insertBefore(chip,working);else box.appendChild(chip);
      scroll();
    },
    error(ev){
      clearWorking();
      box.appendChild(errBox(ev));scroll();
    },
    goalCard(ev,cid){clearWorking();chatGoalMini(box,cid,ev.card);scroll()},
    end(ev){clearWorking();actSync();hud=null;if(body&&typeof fileChips==='function')fileChips(body);body=null;think=null;if(opts.onEnd)opts.onEnd(text);text=''},
  };
}

/* ---- visible hands: when a tool touches an app, that surface glows ---- */
function agentHands(ev){
  let appId=null;
  if(ev.name==='control_desktop'&&ev.args){
    const t=ev.args.target;
    appId=typeof shellResolveApp==='function'?shellResolveApp(t):null;
    if(ev.args.action==='apply_theme')appId=null;
  }
  else if(ev.name==='set_wallpaper'||ev.name==='generate_wallpaper')appId='personalize';
  else if(ev.name==='create_app'||ev.name==='develop_agentos')appId='studio';
  if(!appId)return;
  const w=(typeof winsOf==='function'?winsOf(appId):[])[0];
  const els=[w&&w.el,document.querySelector(`#dock .dockb[data-app="${CSS.escape(appId)}"]`)].filter(Boolean);
  if(w&&typeof playWindowBurst==='function')playWindowBurst(w,ev.name);   // the Office's word, on the window
  els.forEach(el=>{
    el.classList.add('agent-touch');
    clearTimeout(el._ht);el._ht=setTimeout(()=>el.classList.remove('agent-touch'),2600);
  });
}

/* ---- copilot panels: the agent inside every app window ---- */
const COPILOT={cids:{}};                 // appId -> conversation id (session cache)
function copilotStarters(appId){
  const S={
    files:['What is in this folder?','Find duplicates here','Organize these files by type'],
    memory:['What do you remember about me?','Clean up outdated memories','Pin the important ones'],
    tasks:['Set up a morning briefing','Why did my last task fail?','What runs today?'],
    taskmgr:['What is eating my RAM?','Anything unusual running?','Free up some memory'],
    syssettings:['Fix my wifi','Pair my headphones','Dim the screen at night'],
    store:['Find me a weather MCP','Build a notes app with AI','What is worth installing?'],
    studio:['Improve this app','Why does the build fail?','Add an AI feature to it'],
    kg:['What do you know about my projects?','Merge duplicate entities','Show contradictions'],
    logs:['Any errors today?','Summarize what happened','Why did that fail?'],
    themes:['Design me a calm dark theme','Make it feel like a terminal','Match my wallpaper'],
    personalize:['Paint a quiet harbor at dusk','Something minimal and dark','Surprise me'],
    telegram:['Summarize unread chats','Who wrote me today?','Set up channel alerts'],
    permissions:['What can apps do right now?','Anything risky granted?','Tighten the defaults'],
    tokens:['Where do my tokens go?','Cheaper model for background work?','Usage this week'],
    office:['Design my office as a space station','Put my specialists in departments','Get the team to huddle on a question'],
    fabric:['Build me a research team','Why did the last run stall?','Add a validator step'],
    snapshots:['Snapshot before I experiment','What changed since yesterday?'],
    mission:['How healthy is the system?','What needs my attention?'],
    terminal:['Explain the last error','Write the command for me'],
  };
  return S[appId]||['What can you do in here?','Fix what looks wrong','Explain this app'];
}
async function copilotThread(appId,title){
  if(COPILOT.cids[appId])return COPILOT.cids[appId];
  try{
    const d=await (await fetch('/api/conversations')).json();
    const hit=(d.conversations||[]).find(c=>c.origin==='copilot:'+appId);
    if(hit){COPILOT.cids[appId]=hit.id;return hit.id}
  }catch(e){}
  return null;   // created lazily on the first turn (origin routes it back to us)
}
/* Which thread a window's panel is on. App Studio's panel follows the app picked in it:
   each user app has ONE thread, `copilot:ua_<id>`, the same one its own window's panel
   uses, and the server checks out the app that thread is bound to. Reported as "when I
   change the app from the panel the chat doesn't see it and does something else": every
   app shared one "copilot:studio" thread, the server checked out the first app that
   thread had touched, and the panel still said "App Studio". */
function copilotKey(w){
  if(w&&w.id==='studio'&&typeof STUDIO!=='undefined'&&STUDIO.sel)return 'ua_'+STUDIO.sel;
  return w.id;
}
function copilotAbout(w){
  const k=copilotKey(w);
  if(k!==w.id){const a=((typeof STUDIO!=='undefined'&&STUDIO.apps)||[]).find(x=>'ua_'+x.id===k);
    return a?a.name:'this app'}
  return w.app.title;
}
/* the header names a picked app, so the box stays short enough for a narrow panel */
function copilotPlaceholder(w){
  return copilotKey(w)!==w.id?'Ask about this app…':'Ask about '+w.app.title.toLowerCase()+'…';
}
/* App Studio picked another app: the open panel moves to that app's thread. */
function copilotFollow(w){
  const p=w&&w.el&&w.el.querySelector('.copanel');
  if(p&&p._rebind)p._rebind();
}
function copilotContext(w){
  const app=w.app;
  let state='';
  try{state=app.context?String(app.context(w)||''):''}catch(e){}
  const others=[];WM.wins.forEach(o=>{if(o.id!==w.id&&!o.min)others.push(o.app.title)});
  return [
    `You are ${agentName()}, embedded as the copilot panel INSIDE the "${app.title}" app of Bento.`,
    `The user sees the app right beside your panel. Prefer ACTING through your tools over explaining;`,
    `keep replies short (a sentence or two unless asked). The app refreshes automatically after your tools run.`,
    `App: ${app.title} — ${app.desc||''}.`,
    state?`Live app state: ${state}`:'',
    others.length?`Also open: ${others.join(', ')}.`:'',
    copilotKey(w)!==w.id?`This chat is about the app "${copilotAbout(w)}", picked in App Studio. A change asked for here is a change to that app.`:'',
    `Desktop control is available via control_desktop/desktop_state; files via search_files/read_file/write_file.`,
  ].filter(Boolean).join('\n');
}
function toggleCopilot(w){
  const panel=w.el.querySelector('.copanel');
  const btn=w.el.querySelector('.cp-btn');
  const open=!panel.classList.contains('open');
  panel.classList.toggle('open',open);
  btn.classList.toggle('on',open);
  localStorage.setItem('copilot:'+w.id,open?'1':'');
  if(open&&!panel.dataset.ready)initCopilot(w,panel);
  if(open)setTimeout(()=>{const i=panel.querySelector('.cp-in');if(i)i.focus()},250);
}
/* A turn in a pinned panel's conversation that the panel didn't start: Bento answering an answer given on the
   goal's page, a look it took by itself. "Bento replied" was said and the chat right there stayed as it was. */
function copilotHear(cid,on){
  if(!cid)return;
  document.querySelectorAll('.cp-pinned').forEach(p=>{if(p._pinned!==cid||CHAT_SINKS.has(cid))return;
    if(on)p._attach();else setTimeout(()=>{if(p.isConnected)p._replay()},500)});
}
async function initCopilot(w,panel){
  panel.dataset.ready='1';
  panel.innerHTML=`<div class="cp-head"><span class="cp-ava">✦</span><span class="cp-name">${esc(agentName())}</span>
      <span class="cp-app">${esc(copilotAbout(w))}</span><span style="flex:1"></span>
      <button class="cp-open" data-ic="expand" title="Open in Chat">⤢</button></div>
    <div class="cp-feed"></div>
    <div class="cp-starters"></div>
    <div class="cp-inbar"><div class="att-strip cp-att"></div>
      <textarea class="cp-in" rows="1" placeholder="${esc(copilotPlaceholder(w))}"></textarea>
      <button class="cp-attach cp-snap" data-ic="camera" title="Snap this app — attach a screenshot of the screen so it can see the problem">▣</button>
      <button class="cp-attach cp-pick" data-ic="image" title="Add an image — or paste one (Ctrl+V), or drop it here">＋</button>
      <button class="cp-send" data-ic="send">↑</button></div>`;
  const feedEl=panel.querySelector('.cp-feed');feedEl._panel=panel;
  const input=panel.querySelector('.cp-in');
  const sendBtn2=panel.querySelector('.cp-send');
  // Images, the same three doors as Chat and the prompt bar: paste, drop, pick.
  const att=imageAttach({input,zone:panel.querySelector('.cp-inbar'),button:panel.querySelector('.cp-pick'),
    strip:panel.querySelector('.cp-att')});
  // "Snap this app": a picture of the screen, attached, where this machine can
  // take one. Where it cannot, the button says so and names the way that works —
  // never a control that answers a click with nothing.
  panel.querySelector('.cp-snap').onclick=async e=>{
    e.preventDefault();
    const c=cap('screen.capture');
    if(!c.available){
      toast((c.reason||'This machine cannot capture its own screen here.')
        +' Paste a screenshot instead (Ctrl+V / Cmd+V), or drop one on this panel.');
      input.focus();return;
    }
    toast('capturing the screen…');
    try{
      const r=await fetch('/api/screenshot',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({area:'full',inline:true})});
      const d=await r.json();
      if(!r.ok||!d.data_url)return toast(d.error||'could not capture the screen');
      att.add(d.data_url);input.focus();
    }catch(err){toast('screenshot failed')}
  };
  const startersEl=panel.querySelector('.cp-starters');
  // starters: the panel invites action the moment it opens
  startersEl.innerHTML=copilotStarters(w.id).map(s=>`<button class="cp-chip">${esc(s)}</button>`).join('');
  startersEl.querySelectorAll('.cp-chip').forEach(b=>b.onclick=()=>{input.value=b.textContent;go()});
  // The Office's chat is not an app's copilot: it is where the person talks to the
  // team they are watching, so it IS their chat. Reported as "if I am typing in the
  // Office it is not appearing in the chat": it was a hidden "✦ Office" thread, filed
  // under Copilots, whose turns were framed as "the copilot inside the Office app".
  // Shared, it follows Chat's open conversation (`currentConv`) both ways.
  const shared=!!panel.closest('.of-chat');
  // A task window (24m-taskdesks.js) is pinned to ONE conversation: it shows that one,
  // follows its live turn and sends into it, whatever Chat has open.
  const pinned=panel.dataset.cid||'';
  if(pinned){input.placeholder='Keep talking to this task…';
    panel.querySelector('.cp-app').textContent=(panel.dataset.title||'task').slice(0,48)}
  if(shared){
    const head=panel.querySelector('.cp-head');
    const nb=document.createElement('button');nb.className='cp-new';nb.title='New chat';
    nb.dataset.ic='plus';nb.textContent='＋';head.insertBefore(nb,panel.querySelector('.cp-open'));
    nb.onclick=()=>{if(typeof newChat==='function')newChat(); else currentConv=null;officeChatFollow()};
    // one line in a narrow panel: the @-department hint is the tooltip
    input.placeholder='Ask '+agentName()+'…';input.title='Ask '+agentName()+', or start with @ and a department';
  }
  panel._key=copilotKey(w);
  panel.querySelector('.cp-open').onclick=()=>{
    const c=pinned||(shared?currentConv:COPILOT.cids[panel._key]);
    if(c){openApp('chat');openConv(c)}
    else{openApp('chat')}
  };
  // prior thread: a compact replay of the conversation this panel shows, the newest first and the earlier ones as you scroll
  // up. It used to stop at the last twelve, which read as a chat that can't be scrolled
  let thread=[],from=0;
  const draw=(box,msgs)=>{
    box.innerHTML=msgs.map(m=>m.role==='user'
      ?`<div class="${(m.meta||{}).by==='bento'?'mf-own':'mf-user'}">${esc(m.content)}</div>`
      :(m.meta||{}).goal_work?`<div data-goal-msg="${esc(m.id||'')}"></div>`
      :m.role==='assistant'?(/^\[huddle ·/.test(m.content||'')&&typeof huddleCard==='function'
        ?huddleCard(huddleParse(m.content),null,false,'huddle')
        :mfWho(((m.meta||{}).speaker)||'')+`<div class="mf-body body">${md(m.content||'')}</div>${chatGoalKeep(m)?`<div data-goal-card="${esc(m.id||'')}"></div>`:''}`):'').join('');
    box.querySelectorAll('[data-goal-card]').forEach(x=>{const m=msgs.find(y=>y.id===x.dataset.goalCard);x.removeAttribute('data-goal-card');if(m&&panel._cid)chatGoalMini(box,panel._cid,chatGoalKeep(m),x)});
    // what a goal ran is drawn, never read out as an answer (14j-goalran.js)
    box.querySelectorAll('[data-goal-msg]').forEach(x=>{const m=msgs.find(y=>y.id===x.dataset.goalMsg),el=m&&goalRan(m);if(el)x.replaceWith(el);else x.remove()});
    if(typeof fileChips==='function')fileChips(box);
  };
  const earlier=()=>{
    const b=feedEl.querySelector(':scope > .mf-earlier');if(!from||!b)return;
    const at=Math.max(0,from-20),t=document.createElement('div');draw(t,thread.slice(at,from));from=at;
    const h=feedEl.scrollHeight,top=feedEl.scrollTop;b.after(...t.childNodes);if(!from)b.remove();
    feedEl.scrollTop=top+feedEl.scrollHeight-h;                 // what you were reading stays where it was
  };
  feedEl.addEventListener('scroll',()=>{if(from&&feedEl.scrollTop<40)earlier()},{passive:true});
  // a panel that gets its height after its messages, or another height, stays at the newest one while you're there
  if(typeof ResizeObserver==='function')new ResizeObserver(()=>{if(STICK.has(feedEl)&&STICK.get(feedEl)!==false)stickDown(feedEl)}).observe(feedEl);
  async function replay(cid){
    feedEl.innerHTML='';thread=[];from=0;panel._cid=cid;
    if(shared&&OFFICE_CHAT.retitle)OFFICE_CHAT.retitle(cid);
    startersEl.style.display=cid?'none':'';
    if(!cid)return;
    try{
      const d=await (await fetch('/api/conversations/'+cid)).json();
      if(shared&&currentConv!==cid)return;      // the person moved on while it loaded
      // a panel that follows a tree (the Stage's chat) shows only the branch it is at
      let all=d.messages||[];if(panel._filter){try{all=panel._filter(all)}catch(e){}}
      thread=all;from=Math.max(0,all.length-12);draw(feedEl,all.slice(from));
      if(from){const b=document.createElement('button');b.type='button';b.className='mf-earlier';b.textContent='Earlier messages';b.onclick=earlier;feedEl.prepend(b)}
      stickDown(feedEl,true);
    }catch(e){}
    // re-attach to a live turn — and say so at once, rather than looking idle
    // until the next event happens to arrive. What it has done so far is in the
    // stream mirror Chat keeps (STREAMS): without it, the Office opened during a
    // department's task showed the question and "Aria" with nothing under it.
    if(RUNNING.has(cid)){
      live=null;const s=mkSink();sinkOn(cid,s);s.start({conversation_id:cid});
      const so=(typeof STREAMS!=='undefined'&&STREAMS[cid])||null;
      if(so&&(so.html||so.text)){const d=document.createElement('div');d.className='mf-so-far';
        d.innerHTML=(so.html||'')+(so.text?`<div class="mf-body body">${md(so.text)}</div>`:'');
        d.querySelectorAll('.tool .head').forEach(h=>h.onclick=()=>h.parentNode.classList.toggle('open'));
        const wk=[...feedEl.querySelectorAll('.mf-working')].pop();
        if(wk)feedEl.insertBefore(d,wk);else feedEl.appendChild(d)}
      // a department's card drawn again from that snapshot is put back on its run, and a
      // task that began before this panel was here is asked for (10a-handoff.js)
      if(typeof deptCardRestore==='function'){deptCardRestore(feedEl);
        deptCardCatchUp(cid,feedEl,[...feedEl.querySelectorAll('.mf-working')].pop())}
      // a question this turn is waiting on is drawn here too (approvalHome re-homes it)
      if(typeof APPROVALS!=='undefined'&&Object.keys(APPROVALS).length&&typeof approvalWatch==='function')approvalWatch();
      stickDown(feedEl,true)}
  }
  let live=null;
  const setBusy=on=>{
    sendBtn2.textContent=on?'◼':'↑';
    sendBtn2.classList.toggle('stop',on);
    sendBtn2.title=on?'Stop this agent':'Send';
  };
  if(shared){
    OFFICE_CHAT.follow=()=>{const c=currentConv||null;if(OFFICE_CHAT.cid===c)return;
      if(OFFICE_CHAT.cid)sinkOff(OFFICE_CHAT.cid);OFFICE_CHAT.cid=c;live=null;replay(c)};
    // a message sent from Chat into the conversation this panel shows
    OFFICE_CHAT.mirror=(cid,text)=>{if(!cid||cid!==OFFICE_CHAT.cid||!feedEl.isConnected)return;
      const b=document.createElement('div');b.className='mf-user';b.textContent=text;feedEl.appendChild(b);
      startersEl.style.display='none';live=null;const sk=mkSink();sinkOn(cid,sk);sk.start({conversation_id:cid})};
    // the header names the conversation, including one the panel has just started
    OFFICE_CHAT.retitle=async cid=>{const t=panel.querySelector('.cp-app');if(!t)return;
      if(!cid){t.textContent='new chat';return}
      // the conversation route carries messages only; the title is in the list
      try{const d=await (await fetch('/api/conversations')).json();
        const c=(d.conversations||[]).find(x=>x.id===cid);
        if(OFFICE_CHAT.cid===cid)t.textContent=((c&&c.title)||'').slice(0,40)}catch(e){}};
    OFFICE_CHAT.cid=currentConv||null;
    replay(OFFICE_CHAT.cid);
  }else if(pinned){
    panel._replay=()=>{if(!RUNNING.has(pinned))replay(pinned)};
    panel._pinned=pinned;panel._attach=()=>replay(pinned);panel.classList.add('cp-pinned');
    replay(pinned);
  }else{
    const k0=panel._key;
    const c0=await copilotThread(k0,copilotAbout(w));
    if(panel._key===k0){panel.dataset.thread=c0||'';replay(c0)}
    // App Studio picked another app: this panel goes to that app's own thread, and says so
    panel._rebind=async()=>{
      const k=copilotKey(w);if(k===panel._key)return;
      const was=COPILOT.cids[panel._key];
      if(was&&live&&CHAT_SINKS.get(was)===live)sinkOff(was);   // the old turn no longer draws here
      panel._key=k;live=null;setBusy(false);
      const about=copilotAbout(w);
      panel.querySelector('.cp-app').textContent=about;
      input.placeholder=copilotPlaceholder(w);
      feedEl.innerHTML='';startersEl.style.display='';
      const c=await copilotThread(k,about);
      if(panel._key!==k)return;          // picked again while it loaded
      panel.dataset.thread=c||'';
      await replay(c);
      if(c&&RUNNING.has(c))setBusy(true);
    };
  }
  function mkSink(){
    if(live)return live;
    live=miniFeed(feedEl,{scrollEl:feedEl,noStrip:!!panel.closest('.of-chat'),
      onStart:()=>setBusy(true),
      onTool:()=>{clearTimeout(panel._rt);panel._rt=setTimeout(()=>refreshApp(w.id),450)},
      onEnd:()=>{live=null;setBusy(false);startersEl.style.display='none'}});
    return live;
  }
  function go(){
    const text=input.value.trim();
    const imgs=att.take();
    if(!text&&!imgs.length)return;
    input.value='';
    const bubble=document.createElement('div');bubble.className='mf-user';
    bubble.textContent=text||'What do you see here?';
    attachThumbs(bubble,imgs);
    feedEl.appendChild(bubble);
    // the starters were an invitation; leaving them under a question in flight
    // is the panel still offering to begin something it has already begun
    startersEl.style.display='none';
    stickDown(feedEl,true);
    const sink=mkSink();
    if(pinned){
      // a panel beside something (the Stage's chat) says what the person is looking at
      let ctx='',at=null;try{ctx=(panel._context&&panel._context())||'';at=(panel._at&&panel._at())||null}catch(e){}
      agentTurn({text:text||'What do you see here?',images:imgs,cid:pinned,origin:'user',title:'',
        context:ctx,stageAt:at,sink});
      if(typeof chatMirrorUser==='function')chatMirrorUser(pinned,text,imgs);
      return;
    }
    if(shared){
      const cid=currentConv||null;
      agentTurn({text:text||'What do you see here?',images:imgs,cid,origin:'user',title:'',
        context:officeChatContext(),sink,onCid:id=>officeChatAdopt(id)});
      // Chat showing this conversation draws the message too, as if typed there
      if(cid)chatMirrorUser(cid,text,imgs);
      return;
    }
    const key=panel._key||w.id;
    // a request the page made for the person (Merge now): what the server needs to know about it
    const extra=panel._extra||null;panel._extra=null;
    agentTurn({text:text||'What do you see here?',images:imgs,extra,cid:COPILOT.cids[key]||null,origin:'copilot:'+key,
      title:'✦ '+copilotAbout(w),context:copilotContext(w)+'\n'+copilotVisionNote(),sink,
      onCid:id=>{COPILOT.cids[key]=id;if(panel._key===key)panel.dataset.thread=id}});
  }
  sendBtn2.onclick=()=>{
    const cid=pinned||(shared?OFFICE_CHAT.cid:COPILOT.cids[panel._key||w.id]);
    if(cid&&RUNNING.has(cid)){stopAgent(cid);toast('stopping…');return}   // ◼ while it works
    go();
  };
  input.addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();go()}});
}

/* ---- a failed turn, as a sentence with a door ----
   The server says WHAT went wrong in words (`message`) and, when there is one
   thing to do about it, names the door (`action`). The first message on a fresh
   install used to come back as "ConnectError: All connection attempts failed",
   in red, from the agent, with a toast saying it had replied: no model was set,
   the provider layer fell through to an Ollama that was not running, and the
   exception's class name was the whole explanation. Now the sentence says there
   is no brain and the button opens the step that gives it one. Used by Chat,
   the prompt-bar cards and every copilot panel, so one shape everywhere. */
function errBox(ev){
  const d=document.createElement('div');d.className='errmsg'+(ev.action==='brain'?' ask':'');   // nothing broke: it isn't set up yet
  const t=document.createElement('span');t.textContent=ev.message||'the turn failed';
  d.appendChild(t);
  const doors={
    brain:{label:'Give it a brain',go:()=>{if(ev.asked)OB.owed={cid:ev.conversation_id||'',text:ev.asked};obBrainAsk()}},
    providers:{label:'Open AI providers',go:()=>placeSettings('ai')()},
    models:{label:'Models on this computer',go:()=>openApp('models')},
  };
  const door=doors[ev.action];
  if(door){
    const b=document.createElement('button');b.className='err-door';b.textContent=door.label;
    b.onclick=e=>{e.stopPropagation();door.go()};
    d.appendChild(b);
  }
  return d;
}

/* ---- images on every agent surface ----------------------------------------
   A screenshot is often the whole question ("fix this, it is not working"), and
   it must be attachable wherever the agent is asked: Chat, the prompt bar and
   the copilot panel inside every window — including the panels user-built apps
   mount. One implementation, three doors: paste (Ctrl+V), drop, and a button
   that opens the file picker (which on a phone is the camera and the photos).
   The same downscale everywhere, so a 4K screenshot costs the turn the same on
   each surface. TUI: not applicable — a terminal has no clipboard image. */
var IMG_MAX_PER_TURN=4;
function downscaleImage(file,done){
  if(!file||!String(file.type||'').startsWith('image/'))return;
  const img=new Image();
  img.onload=()=>{
    const MAX=1568,sc=Math.min(1,MAX/Math.max(img.width,img.height));
    const c=document.createElement('canvas');
    c.width=Math.round(img.width*sc);c.height=Math.round(img.height*sc);
    c.getContext('2d').drawImage(img,0,0,c.width,c.height);
    // large pastes (screenshots) are recompressed so history stays light
    done((sc<1||file.size>800000)?c.toDataURL('image/jpeg',.9):c.toDataURL('image/png'));
    URL.revokeObjectURL(img.src);
  };
  img.src=URL.createObjectURL(file);
}
function clipboardImages(e){
  return [...((e.clipboardData||{}).items||[])].filter(it=>it.type.startsWith('image/')).map(it=>it.getAsFile()).filter(Boolean);
}
function droppedImages(e){
  return [...((e.dataTransfer||{}).files||[])].filter(f=>f.type.startsWith('image/'));
}
/* Wire one composer: `input` takes the paste, `zone` takes the drop, `button`
   opens the picker, `strip` shows what is attached. Returns the attachment
   state; `take()` hands the images to the turn and clears the strip. */
function imageAttach(o){
  const st={imgs:[]};
  const strip=o.strip;
  const render=()=>{
    if(o.onChange)try{o.onChange()}catch(e){}    // a picture came or went (App Studio's Queue/Cancel)
    if(!strip)return;
    strip.innerHTML=st.imgs.map((u,i)=>`<div class="att"><img src="${u}" alt="attached image ${i+1}"><button data-i="${i}" title="Remove">×</button></div>`).join('');
    strip.classList.toggle('on',st.imgs.length>0);
    strip.querySelectorAll('button').forEach(b=>b.onclick=e=>{e.stopPropagation();st.imgs.splice(+b.dataset.i,1);render()});
    if(o.onChange)o.onChange(st.imgs);
  };
  const add=file=>{
    if(typeof file==='string'){if(st.imgs.length>=IMG_MAX_PER_TURN)return toast(`up to ${IMG_MAX_PER_TURN} images per message`);st.imgs.push(file);render();return}
    if(st.imgs.length>=IMG_MAX_PER_TURN)return toast(`up to ${IMG_MAX_PER_TURN} images per message`);
    downscaleImage(file,u=>{if(st.imgs.length<IMG_MAX_PER_TURN){st.imgs.push(u);render()}});
  };
  if(o.input)o.input.addEventListener('paste',e=>{
    const files=clipboardImages(e);if(!files.length)return;
    e.preventDefault();files.forEach(add);
  });
  if(o.zone){
    ['dragover','drop'].forEach(ev=>o.zone.addEventListener(ev,e=>{
      if(!(e.dataTransfer&&[...(e.dataTransfer.types||[])].includes('Files')))return;
      e.preventDefault();
      if(ev==='drop'){droppedImages(e).forEach(add);o.zone.classList.remove('dropping')}
      else o.zone.classList.add('dropping');
    }));
    o.zone.addEventListener('dragleave',()=>o.zone.classList.remove('dropping'));
  }
  if(o.button){
    o.button.title=o.button.title||'Add an image — or paste one (Ctrl+V), or drop it here';
    o.button.onclick=e=>{
      e.preventDefault();
      const f=document.createElement('input');f.type='file';f.accept='image/*';f.multiple=true;
      f.onchange=()=>{[...f.files].forEach(add);if(o.input)o.input.focus()};
      f.click();
    };
  }
  return {add,render,get imgs(){return st.imgs},
    take(){const out=st.imgs.slice();st.imgs=[];render();return out}};
}
/* thumbnails under a sent message, on any surface */
function attachThumbs(el,imgs){
  if(!imgs||!imgs.length||!el)return;
  const g=document.createElement('div');g.className='att-sent';
  imgs.forEach(u=>{const im=document.createElement('img');im.src=u;im.alt='attached image';g.appendChild(im)});
  el.appendChild(g);
}

/* What the agent should know about SEEING this app. It has eyes only where the
   machine can capture its own screen; elsewhere the person's paste is the way,
   and the agent must ask for it rather than claim to have looked. */
function copilotVisionNote(){
  const c=(typeof cap==='function')?cap('screen.capture'):{available:false};
  return c.available
    ?'If the question is about how this app LOOKS (layout, a blank panel, an error on screen), call take_screenshot to see the screen before deciding — the app window is open in front of you.'
    :'You cannot capture the screen on this machine. If the question is about how this app looks and no image is attached, ask for a screenshot (they can paste one into this panel) instead of guessing.';
}
