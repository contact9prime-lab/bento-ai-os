/* ================= chat app ================= */
const PLACEHOLDER_IDLE=innerWidth<560?'Ask anything':'Ask or tell it anything. @name a teammate to ask them';
const PLACEHOLDER_BUSY='Say what comes next. It joins this run or waits its turn';
/* The conversation list is open beside the chat by default and ☰ hides it; the choice is kept per
   browser (chat.side). Asked for as "the left panel should be open by default in the chat but can be
   hidden". A phone or a narrow window has no room for it beside the chat, so there it stays the
   drawer ☰ opens over the chat, and picking a conversation closes it again. */
/* The right side (10m-chatside.js draws it): what this chat is about, with its controls. Beside the chat where there is room
   for both, over it where there isn't, and a sheet on a phone. Closed or open is remembered in this browser. */
var CHAT_RIGHT_MIN=1040;
function chatRightWanted(){try{return localStorage.getItem('chat.right')!=='0'}catch(e){return true}}
function chatRightShown(){const w=CSIDE.el&&CSIDE.el.closest('.chatwrap');return !!w&&(w.classList.contains('right')&&!w.classList.contains('previewing')||w.classList.contains('rdrawer'))}
function chatRightFit(w){
  const wide=w.clientWidth>=CHAT_RIGHT_MIN,was=chatRightShown();w.classList.toggle('right',wide&&chatRightWanted());if(wide)w.classList.remove('rdrawer');
  const b=w.querySelector('#cr-toggle');if(b)b.setAttribute('aria-pressed',String(chatRightShown()));
  if(chatRightShown()&&!was)csdLoad(currentConv||null);
}
function chatRightToggle(btn){
  const w=btn.closest('.chatwrap');if(!w)return;
  if(w.clientWidth>=CHAT_RIGHT_MIN){try{localStorage.setItem('chat.right',w.classList.contains('right')?'0':'1')}catch(e){}chatRightFit(w);return}
  w.classList.remove('drawer');w.classList.toggle('rdrawer');btn.setAttribute('aria-pressed',String(w.classList.contains('rdrawer')));
  if(w.classList.contains('rdrawer')){csdLoad(currentConv||null);const x=w.querySelector('.cr-x');if(x)x.focus()}
}
function chatRightInit(body){
  const w=body.querySelector('.chatwrap'),a=w.querySelector('.cright-in');CSIDE.el=a;CSIDE.cid=undefined;
  w.querySelector('.cr-x').onclick=()=>chatRightToggle(w.querySelector('#cr-toggle'));
  new ResizeObserver(()=>{if(w.isConnected)chatRightFit(w)}).observe(w);chatRightFit(w);
}
function chatSideWanted(){try{return localStorage.getItem('chat.side')!=='0'}catch(e){return true}}
function chatSideNarrow(w){return document.body.classList.contains('dev-mobile')||w.clientWidth<CHAT_SIDE_MIN}
var CHAT_SIDE_MIN=640;
function chatSideToggle(btn){
  const w=btn.closest('.chatwrap');if(!w)return;
  if(chatSideNarrow(w)){w.classList.toggle('drawer');return}
  w.classList.remove('drawer');
  const on=w.classList.toggle('side');
  try{localStorage.setItem('chat.side',on?'1':'0')}catch(e){}
}
function renderChat(body){
  body.innerHTML=`<div class="chatwrap${chatSideWanted()?' side':''}">
    <div class="cside">
      <button id="newchat"><span data-ic="plus">＋</span> New chat</button>
      <input id="conv-q" type="search" placeholder="Search chats" aria-label="Search chats">
      <div id="ctabs" class="ctabs" role="tablist" aria-label="Which chats"></div>
      <div id="convs"></div>
    </div>
    <div class="cmain">
      <div id="topbar">
        ${/* Immersive: the conversation list is a drawer, and this opens it.
              Rendered always, shown only by that look (CSS) — the standard
              desktop keeps its permanent sidebar. */''}
        <button id="cs-toggle" class="endbtn" data-ic="layers" title="Conversations"
          onclick="chatSideToggle(this)">☰</button>
        <div id="ctitle" class="ctitle"><b></b><span></span></div>
        <button id="ethchip" class="endbtn ethchip" hidden title="This conversation's ethics score" onclick="ethChipOpen()"></button>
        <div class="tb-menu" role="group" aria-label="More for this chat">
          <button id="ttsbtn" class="endbtn" title="Speak replies aloud"></button>
          <button id="pathsbtn" class="endbtn" title="Every way this chat took, as a tree. Go back to any answer, take another way, compare two" onclick="chatPathsOpen(currentConv,feed)">The ways of this chat</button>
          <button id="phonebtn" class="endbtn" title="Carry this chat on in Telegram or WhatsApp, or send its last answer or its story there" onclick="phoneSend()">Send to my phone</button>
          <button id="tracebtn" class="endbtn" title="Everything this chat did as one JSON file: messages, every run, the gate's decisions, who had which tools (secrets masked). Give it to an AI to find what went wrong." onclick="chatTrace()">Download the record</button>
          <button id="clearses" class="endbtn" title="Wipe this conversation's messages and start fresh">Clear this chat</button>
        </div>
        ${/* what is used now and then is behind one button on every screen: seven controls in a row was the header */''}
        <button id="pathbtn" class="endbtn" hidden onclick="chatPathsOpen(currentConv,feed)"></button>
        <button id="cr-toggle" class="endbtn" data-ic="k_layout" title="What this chat is about, and its controls" aria-label="What this chat is about, and its controls" aria-pressed="false" onclick="chatRightToggle(this)">▤</button>
        <button id="tb-more" class="endbtn" data-ic="more" title="More" onclick="chatHeadMenu(this)">⋯</button>
      </div>
      <div id="chat"><div class="inner" id="feed"></div></div>
      <div id="composer">
        <div id="queue"></div>
        <div id="attach" class="att-strip"></div>
        <div id="combox">
          <textarea id="input" rows="1" placeholder="${PLACEHOLDER_IDLE}"></textarea>
          <div class="cfoot">
            <button id="attach-btn" class="cp-attach" data-ic="plus" title="Add files, connect a tool, and more (or type /)" aria-haspopup="menu">＋</button>
            ${/* Two selects, coupled: WHO answers, then WHAT it runs on. One select holding both could show
                  Claude Code chosen and a Gemini model selected underneath it. The second list belongs to the
                  first. They sit where the question is typed; a phone keeps them behind ⋯ (chatPickPlace). */''}
            <div class="cpick">
              <select id="execchip" class="modelchip" title="Which brain answers here"
                onchange="chatPickExecutor(this.value)"><option>…</option></select>
              <select id="modelchip" class="modelchip" title="Which model it runs on"
                onchange="chatPickModel(this.value)"><option>…</option></select>
              <select id="modesel" class="modechip" title="How much this chat asks you" onchange="chatModeSet(this.value)">
                <option value="">Auto (my usual)</option>
                <option value="ask">Ask</option>
                <option value="auto">Auto</option>
                <option value="dont">Don't ask</option>
              </select>
              <button id="incogbtn" type="button" class="incogbtn" aria-pressed="false" onclick="incogToggle()">Incognito</button>
            </div>
            <button id="mic" title="dictate (mic)"></button>
            <button id="send" data-ic="send" disabled>➤</button>
          </div>
        </div>
      </div>
    </div>
    <aside class="cright" aria-label="What this chat is about"><button type="button" class="endbtn cr-x" data-ic="x" title="Close" aria-label="Close">×</button><div class="cright-in"></div></aside>
  </div>`;
  feed=$('#feed');chatEl=$('#chat');input=$('#input');sendBtn=$('#send');
  chatPickPlace();chatTitle();
  sendBtn.onclick=send;
  // Enter sends. While a turn runs, Ctrl+Enter (⌘ on a Mac) sends it INTO the run: whoever is working reads it at their next step
  input.addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();if(running&&(e.ctrlKey||e.metaKey))sendNow();else send()}});
  input.addEventListener('input',()=>{input.style.height='auto';input.style.height=Math.min(input.scrollHeight,160)+'px';syncSend();
    draftSave(currentConv,input.value)});   // a half-typed message is work too
  // paste, drop, or the ▣ button — the same three doors every agent surface has
  // ＋ is a menu now (10i-chatmore.js): photos and any file, a tool to connect, and more
  CHAT_ATT=imageAttach({input,zone:$('#composer'),strip:$('#attach'),
    onChange:syncSend});
  if(typeof chatMoreInit==='function')chatMoreInit(body);
  $('#newchat').onclick=()=>{body.querySelector('.chatwrap').classList.remove('drawer');newChat()};
  // the drawer (immersive) closes once a conversation is picked — it is a menu, not a pane
  body.querySelector('#convs').addEventListener('click',e=>{if(e.target.closest('.conv'))body.querySelector('.chatwrap').classList.remove('drawer')});
  $('#clearses').onclick=clearSession;
  $('#mic').onclick=micToggle;$('#mic').innerHTML=svgMic(14);
  const tb=$('#ttsbtn');
  const setTts=()=>{tb.textContent=VOICE.tts?'Voice on':'Voice off'};
  setTts();
  tb.onclick=()=>{VOICE.tts=!VOICE.tts;saveVoice();setTts();if(!VOICE.tts)(typeof speechStop==='function'?speechStop():speechSynthesis?.cancel())};
  /* The brain is the machine's, not this window's. A per-chat picker meant the
     same machine answered as a different agent depending on which window you
     happened to be in, and background work (tasks, Telegram, the API) could
     never see that choice at all — so "what is this machine running on" had no
     single answer. These two selects change it for everything, everywhere. */
  loadModels();loadBrains();loadConfig();loadConvs();
  restoreDraft();
  chatRightInit(body);
  if(currentConv)openConv(currentConv);else showWelcome();
  setRunning(RUNNING.has(currentConv));
  renderQueue();
}
/* The three pickers stand in the composer, where the question is; a phone's composer is one row, so there they open under ⋯ */
function chatPickPlace(){
  const p=document.querySelector('.cpick'),phone=document.body.classList.contains('phone')||document.body.classList.contains('dev-mobile');if(!p)return;
  const home=document.querySelector(phone?'#topbar .tb-menu':'#combox .cfoot');
  if(home&&p.parentNode!==home)home.insertBefore(p,phone?home.firstChild:home.querySelector('#mic'));
}
window.addEventListener('resize',()=>{if(document.querySelector('.cpick'))chatPickPlace()});
/* ⋯ opens over the talk and closes with the next tap anywhere else */
function chatHeadMenu(btn){
  const bar=btn.parentNode,on=bar.classList.toggle('more');btn.setAttribute('aria-expanded',on);
  if(!on)return;
  const off=e=>{if(bar.isConnected&&bar.contains(e.target)&&!e.target.closest('.tb-menu .endbtn'))return;bar.classList.remove('more');btn.setAttribute('aria-expanded',false);document.removeEventListener('click',off,true)};
  setTimeout(()=>document.addEventListener('click',off,true),0);
}
/* what this chat is about, and on a phone who answers in it */
function chatTitle(t){
  const e=$('#ctitle');if(!e)return;
  if(t!==undefined)e.dataset.t=t||'';
  e.firstChild.textContent=e.dataset.t||(currentConv?'':'New chat');e.title=e.dataset.t||'';
  const x=curExecutor(),m=((x&&x.models)||[]).find(k=>k.id===(BRAINS.current||{}).model);
  e.lastChild.textContent=x?x.name+(m&&m.name&&m.name!==x.name?' · '+m.name:''):'';
}
/* The composer's unsent text, per conversation. Restored when the window opens
   and when you switch back to a thread you were mid-sentence in. */
function restoreDraft(cid){
  if(!input)return;
  const d=draftLoad(cid===undefined?currentConv:cid);
  if(!d)  {input.value='';syncSend();return}
  input.value=d;
  input.style.height='auto';input.style.height=Math.min(input.scrollHeight,160)+'px';
  syncSend();
}
function setRunning(r){running=r;
  $('#spin').classList.toggle('on',r);
  if(r)jarvisOn();else jarvisOff();
  if(!sendBtn)return;
  input.placeholder=!r?(incogOn()?INCOG_ASK:PLACEHOLDER_IDLE):(currentConv&&currentConv===BUILD_CONV)?'An app is being built here. What you send now runs when it ends':PLACEHOLDER_BUSY;
  syncSend();
}
/* One button, two jobs while a turn runs: with something typed it QUEUES that
   message (the running turn gets to decide whether it changes what it's doing);
   empty, it is the stop button it has always been. */
function syncSend(){
  if(!sendBtn||!input)return;
  const has=!!input.value.trim()||!!(CHAT_ATT&&CHAT_ATT.imgs.length);
  const stop=running&&!has;
  sendBtn.classList.toggle('stop',stop);
  sendBtn.dataset.ic=stop?'stop':'send';
  sendBtn.textContent=stop?'◼':'➤';
  sendBtn.title=stop?'Stop the agent':(running?'Send it. It joins this run or waits its turn. '+(/Mac|iP/.test(navigator.platform||'')?'⌘':'Ctrl')+'+Enter sends it into the run now, to whoever is working':'Send');
  sendBtn.disabled=!(has||stop);
}
/* the queue strip above the composer: this conversation's visible to-do list */
function renderQueue(){
  const box=$('#queue'); if(!box)return;
  const q=(currentConv&&QUEUES[currentConv])||[];
  box.classList.toggle('on',q.length>0);
  box.innerHTML='';
  if(!q.length)return;
  const h=document.createElement('div');h.className='qhead';
  h.textContent='Up next · '+q.length;box.appendChild(h);
  q.forEach(i=>{
    const sending=i.status==='sending';
    const el=document.createElement('div');el.className='qitem'+(i.status==='deferred'?' deferred':'')+(sending?' sending':'');
    // Send now: into the run, for whoever is working (the lead, and the people it handed work to).
    // Only while a turn runs and the message has words; a picture waits for its own turn.
    el.innerHTML='<span class="qt"></span><span class="qs"></span>'+(running&&!sending&&i.text?'<button class="qnow" title="Send it into the run now. Whoever is working on this chat reads it at their next step.">Send now</button>':'')+'<button class="qx" title="remove" aria-label="Remove">✕</button>';
    el.querySelector('.qt').textContent=i.text||'(image)';
    el.querySelector('.qs').textContent=sending?'going in at the next step':i.status==='deferred'?'after this turn':'queued';
    if(i.reason)el.title=i.reason;
    const nb=el.querySelector('.qnow');
    if(nb)nb.onclick=()=>{
      if(ws&&ws.readyState===1)ws.send(JSON.stringify({type:'queue_now',conversation_id:currentConv,id:i.id}));
      nb.disabled=true;
    };
    el.querySelector('.qx').onclick=()=>{
      if(ws&&ws.readyState===1)ws.send(JSON.stringify({type:'queue_remove',conversation_id:currentConv,id:i.id}));
    };
    box.appendChild(el);
  });
}
function bubbleImgs(el,urls){
  if(!urls||!urls.length)return;
  const g=document.createElement('div');g.className='bimgs';
  urls.forEach(u=>{const im=document.createElement('img');im.src=u;g.appendChild(im)});
  el.appendChild(g);
}
/* The pending images live in the shared attachment helper (04a-copilot.js);
   these names stay for the callers that still use them. */
var CHAT_ATT=null;
function addPastedImage(file){if(CHAT_ATT)CHAT_ATT.add(file)}
function renderAttach(){if(CHAT_ATT)CHAT_ATT.render()}
function rmAttach(i){if(CHAT_ATT){CHAT_ATT.imgs.splice(i,1);CHAT_ATT.render()}}
function userBubble(text,imgs,files){
  $('#welcome')?.remove();
  const m=document.createElement('div');m.className='msg user';
  m.innerHTML='<div class="who">'+chatWho('@me','you')+'</div><div class="bubble"></div>';
  m.querySelector('.bubble').textContent=text;
  bubbleImgs(m.querySelector('.bubble'),imgs);
  if(files&&files.length&&typeof chatFilesSent==='function')chatFilesSent(m.querySelector('.bubble'),files);
  feed.appendChild(m);
  return m;
}
/* A build from App Studio is running in this chat: an empty box's button stops the build, and
   a message (words, pictures or both) is sent and waits for the build in the queue strip, then
   runs when it ends (the server's chat branch and run_build's terminal()). It used to be refused
   with a toast: "if the chat is going on and I send another image, it is not queuing". */
function chatBuildHere(){
  if(!(running&&currentConv&&currentConv===BUILD_CONV))return false;
  const pics=CHAT_ATT?CHAT_ATT.imgs.length:0;
  if(!input.value.trim()&&!pics){if(ws)ws.send(JSON.stringify({type:'build_abort'}));return true}
  return false;
}
/* Send it INTO the run (Ctrl+Enter while a turn works): whoever is working reads it at their next step. */
var SEND_NOW=false;
function sendNow(){SEND_NOW=true;try{send()}finally{SEND_NOW=false}}
function send(){
  if(chatBuildHere())return;
  const text=input.value.trim();
  if(typeof chatSlashRun==='function'&&chatSlashRun(text))return;   // /connect, /retry … (10i-chatmore.js)
  const imgs=CHAT_ATT?CHAT_ATT.take():[];
  // files attached and the brain picked for this one turn (Try again on …)
  const more=typeof chatMoreTake==='function'?chatMoreTake():{files:[],model:''};
  // nothing typed while a turn runs → the button is the stop button
  if(running&&!text&&!imgs.length&&!more.files.length){ws.send(JSON.stringify({type:'abort',conversation_id:currentConv}));return}
  if((!text&&!imgs.length&&!more.files.length)||!ws||ws.readyState!==1)return;
  const wasRunning=running;
  // A turn is already running: the server queues this instead of refusing it. The
  // agent triages it at its next step boundary — folded into the live run, or kept
  // as the next turn. Either way the queue strip is the receipt, so no bubble yet.
  if(!wasRunning)userBubble(text,imgs,more.files);
  ws.send(JSON.stringify({type:'chat',text,images:imgs,files:more.files.map(f=>f.path),conversation_id:currentConv,
    model:more.model||'',incognito:incogTake(),now:!!(SEND_NOW&&wasRunning)}));
  setTimeout(loadConvs,400);   // the server lists it at once; turn_start can be minutes away (a price card, a long history)
  if(!wasRunning)officeChatMirror(currentConv,text);   // the Office shows this conversation too
  draftClear(currentConv);
  input.value='';input.style.height='auto';renderAttach();
  if(wasRunning){syncSend();scrollDown(true);return}
  showWorking();scrollDown(true);setRunning(true);
}
let WORK_T0=0, WORK_MSG='';
function showWorking(){
  if(!feed)return;
  if(!$('#working')){
    const w=document.createElement('div');w.className='working';w.id='working';
    w.innerHTML=`<div class="orb"></div><div class="wcol"><div class="wtxt"></div><div class="wsub"></div></div><div class="dots"><i></i><i></i><i></i></div>`;
    feed.appendChild(w);
  }
  WORK_T0=WORK_T0||Date.now();
  // Start the shared per-second ticker NOW, on send — not when the server's first
  // event arrives. A Claude Code turn cold-starts silently for a minute or more,
  // and without this the row painted once and froze at "0s" until that first event;
  // actSync counts #working as live, so the clock counts up from send. (Paints at
  // once too: a row that says nothing for a second is a flicker.)
  if(typeof actSync==='function')actSync(); else tickWorking();
}
/* The waiting row. Driven by the shared activity record (08b-activity.js) so
   the sentence here, in the copilot panels and on the presence bubble is the
   same sentence — and it is a sentence, not "working": what the step is, how
   long THIS step has taken, and how long the whole turn has. The ticker that
   calls this lives in actTick(); it stops itself when nothing is running. */
function tickWorking(){
  const w=$('#working'); if(!w)return;
  const cid=currentConv;
  const txt=w.querySelector('.wtxt'), sub=w.querySelector('.wsub');
  // While a tool card sits directly above with its own live timer, THAT is the
  // sentence — repeating it here just says the same thing twice. The row keeps
  // the orb (the turn is alive) and the turn-level clock the card cannot show.
  const inTool=!!(cid&&ACT[cid]&&ACT[cid].phase==='tool');
  const phrase=(!inTool&&typeof actText==='function'&&cid)?actText(cid):'';
  if(txt)txt.textContent=phrase?phrase.charAt(0).toUpperCase()+phrase.slice(1)
                               :(WORK_MSG||agentName()+' is working');
  if(sub)sub.textContent=(typeof actClock==='function'&&cid&&ACT[cid])
    ? actClock(cid)
    : (WORK_T0?actDur(Date.now()-WORK_T0):'');
  // a visible per-second mutation forces the compositor to repaint — this is what
  // switching tabs was doing manually on macOS to make streamed text appear
  const s=Math.round((Date.now()-WORK_T0)/1000);
  w.style.opacity=(0.999+(s%2)*0.001);
  scrollDown();
}
function removeWorking(){
  $('#working')?.remove();
  WORK_T0=0;WORK_MSG='';
  // …and let the ticker stop itself now that this row is gone.
  if(typeof actSync==='function')actSync();
}
/* The list is in tabs (chattabs.py decides each conversation's): Desktop, Missions, Channels,
   Devices, Huddles, App builder. Asked for as "the huddle must be recorded in the chat as a separate
   section, and the chat must have tabs and searches". A huddle is listed under Huddles AND the
   tab it happened in. Search reads titles and every message. */
var CONVTAB=(()=>{try{return localStorage.getItem('chat.tab')||'desktop'}catch(e){return 'desktop'}})();
var CONVQ='';
// Missions: one row per schedule, opened to list its runs (chattabs.missions groups them)
var CONV_OPEN=(()=>{try{return new Set(JSON.parse(localStorage.getItem('chat.missions.open')||'[]'))}catch(e){return new Set()}})();
function convMisToggle(k){CONV_OPEN.has(k)?CONV_OPEN.delete(k):CONV_OPEN.add(k);
  try{localStorage.setItem('chat.missions.open',JSON.stringify([...CONV_OPEN]))}catch(e){}loadConvs()}
/* When the last message was sent, short enough for the list: 14:05 today, Yesterday, Tue, 12 Nov. */
function convWhen(ts,long){
  if(!ts)return '';const d=new Date(ts*1000),now=new Date(),s=(now-d)/1000;
  const hm=d.toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'});
  if(s<60)return 'now';
  const day=x=>new Date(x.getFullYear(),x.getMonth(),x.getDate()).getTime();
  const days=Math.round((day(now)-day(d))/864e5);
  if(days===0)return long?'Today '+hm:(s<3600?Math.floor(s/60)+'m':hm);
  if(days===1)return 'Yesterday'+(long?' '+hm:'');
  if(days<7)return d.toLocaleDateString([],{weekday:'short'})+(long?' '+hm:'');
  return d.toLocaleDateString([],{day:'numeric',month:'short'})+(long?' '+hm:'');
}
var CONVALL=false;
function convTab(t){CONVTAB=t;try{localStorage.setItem('chat.tab',t)}catch(e){}loadConvs()}
async function loadConvs(){
  const box=$('#convs'); if(!box)return;
  const qe=$('#conv-q');
  if(qe&&!qe.dataset.wired){qe.dataset.wired=1;qe.value=CONVQ;let deb;
    qe.oninput=()=>{clearTimeout(deb);deb=setTimeout(()=>{CONVQ=qe.value.trim();loadConvs()},250)}}
  const r=await fetch('/api/conversations'+(CONVQ?'?q='+encodeURIComponent(CONVQ):''));const d=await r.json();
  if(!$('#convs'))return;
  const all=d.conversations||[],tabs=d.tabs||[],me=all.find(c=>c.id===currentConv);if(me)chatTitle(me.title);
  const tb=$('#ctabs');
  // the kinds you have chats in; the empty ones are one tap away (seven chips wrapped over three rows)
  const many=t=>d.counts?d.counts[t.id]:all.filter(c=>(c.tabs||[c.tab]).includes(t.id)).length;
  const shown=CONVALL?tabs:tabs.filter((t,i)=>!i||many(t)||t.id===CONVTAB),more=tabs.length-shown.length;
  if(tb){tb.innerHTML=shown.map(t=>{const n=many(t);
      return `<button role="tab" class="ctab${CONVTAB===t.id?' on':''}" aria-selected="${CONVTAB===t.id}" data-tab="${esc(t.id)}">${esc(t.name)}${n?` <small>${n}</small>`:''}</button>`}).join('')
      +(more>0||CONVALL?`<button class="ctab ctab-more" aria-expanded="${CONVALL}" title="${CONVALL?'Show only the kinds with chats':'Show every kind of chat'}">${CONVALL?'Fewer':'More'}</button>`:'');
    tb.querySelectorAll('.ctab[data-tab]').forEach(b=>b.onclick=()=>convTab(b.dataset.tab));
    const mb=tb.querySelector('.ctab-more');if(mb)mb.onclick=()=>{CONVALL=!CONVALL;loadConvs()}}
  box.innerHTML='';
  const items=all.filter(c=>(c.tabs||[c.tab]).includes(CONVTAB));
  const row=c=>{
    const el=document.createElement('div');el.className='conv'+(c.id===currentConv?' active':'');
    el.innerHTML=`<span class="t"></span><span class="when"></span><button class="del">✕</button>`;
    const wh=el.querySelector('.when');wh.textContent=convWhen(c.updated_at);
    if(c.updated_at)wh.title='Last message '+new Date(c.updated_at*1000).toLocaleString();
    // a phone chat's session is named for the session: its chat is the group's heading
    const ph=CONVTAB==='channels'&&c.phone;
    const run=CONVTAB==='missions'&&c.mission;
    el.querySelector('.t').textContent=(RUNNING.has(c.id)?'● ':'')+(ph?(c.phone.label||c.title||'untitled')
      :run?convWhen(c.created_at||c.updated_at,true):(c.title||'untitled'));
    if(run){el.classList.add('convrun');el.title=c.title||''}
    if(c.incognito){const o=document.createElement('span');o.className='incogt';o.textContent='incognito';o.title=INCOG_WORDS;el.insertBefore(o,el.querySelector('.del'))}
    if(ph&&c.phone.open){const o=document.createElement('span');o.className='onphone';o.textContent='on the phone';
      o.title='The session that chat is in now';el.insertBefore(o,el.querySelector('.del'))}
    if(chatFromMachine(c))el.classList.add('conv-machine',c.origin==='zero'?'zero':'team');
    if(RUNNING.has(c.id))el.querySelector('.t').style.color='var(--acc,#5eead4)';
    el.onclick=e=>{if(!e.target.classList.contains('del'))openConv(c.id)};
    el.querySelector('.del').onclick=async e=>{e.stopPropagation();
      if(RUNNING.has(c.id))return toast('that chat has a turn running — stop it first');
      await fetch('/api/conversations/'+c.id,{method:'DELETE'});
      if(currentConv===c.id)newChat(); else loadConvs();};
    return el;
  };
  // inside a tab, the threads that came from one place stay together
  const groups=CONVTAB==='desktop'?[['From the prompt bar',c=>c.origin==='omni'],
      ['Copilots',c=>(c.origin||'').startsWith('copilot:')],
      [items.some(c=>c.origin==='omni'||(c.origin||'').startsWith('copilot:'))?'Chats':'',
        c=>c.origin!=='omni'&&!(c.origin||'').startsWith('copilot:')]]
    :CONVTAB==='huddles'?[['Your agents talking',c=>c.origin==='freetalk'],['Huddles in a chat',c=>c.origin!=='freetalk']]
    :CONVTAB==='devices'?[['Zeros',c=>c.origin==='zero'],['Linked teams',c=>c.origin!=='zero']]
    :[['',()=>true]];
  if(CONVTAB==='huddles'){const nb=document.createElement('button');nb.className='endbtn conv-new-huddle';
    nb.textContent='＋ New huddle';nb.onclick=chatNewHuddle;box.appendChild(nb)}
  // Channels: every session of one phone chat under that chat, with a way to start another here
  if(CONVTAB==='channels'){
    const seen=new Map();
    items.forEach(c=>{const k=c.phone?c.phone.channel+':'+c.phone.to:'';if(!seen.has(k))seen.set(k,[]);seen.get(k).push(c)});
    seen.forEach((its,k)=>{
      if(k){const p=its[0].phone,h=document.createElement('div');h.className='convgrp phone';
        const s=document.createElement('span');s.textContent=(p.channel==='telegram'?'Telegram':'WhatsApp')+' · '+p.chat+(its.length>1?' · '+its.length+' sessions':'');
        const nb=document.createElement('button');nb.textContent='＋';nb.title='Start another session for this chat';nb.setAttribute('aria-label','New session for '+p.chat);
        nb.onclick=()=>phoneNewSession(p.channel,p.to);h.append(s,nb);box.appendChild(h)}
      else if(seen.size>1){const h=document.createElement('div');h.className='convgrp';h.textContent='Other';box.appendChild(h)}
      its.forEach(c=>box.appendChild(row(c)))});
  }
  // Projects: each project's chats under it (projects.chat records them), with its page and a new chat
  else if(CONVTAB==='projects'){
    const by=new Map();
    items.forEach(c=>{const k=c.project?c.project.name:'';if(!by.has(k))by.set(k,[]);by.get(k).push(c)});
    by.forEach((its,k)=>{
      const pr=its[0].project||{title:'Other'},h=document.createElement('div');h.className='convgrp proj';
      if(pr.tint)h.style.setProperty('--proj',pr.tint);
      const s=document.createElement('span');s.textContent=pr.title+(pr.kind?' · '+pr.kind:'');
      h.appendChild(s);
      if(k){const op=document.createElement('button');op.textContent='Open';op.title='Open '+pr.title+' in Projects';
        op.onclick=()=>{openApp('projects');setTimeout(()=>{if(typeof projOpen==='function')projOpen(k)},80)};
        const nb=document.createElement('button');nb.textContent='＋';nb.title='Start another chat in '+pr.title;nb.setAttribute('aria-label','New chat in '+pr.title);
        nb.onclick=async()=>{try{const r=await apiJSON('/api/projects/'+encodeURIComponent(k)+'/chat',{method:'POST',
          headers:{'Content-Type':'application/json'},body:JSON.stringify({new:true})});await openConv(r.conversation_id);loadConvs()}catch(e){toast(e.message,{kind:'err'})}};
        h.append(op,nb)}
      box.appendChild(h);
      its.forEach(c=>box.appendChild(row(c)));
    });
  }
  // Goals: each goal's own chat, the same thread as beside its page, with how far the goal is and the way to it
  else if(CONVTAB==='goals'){
    items.forEach(c=>{const g=c.goal||{},h=document.createElement('div');h.className='convgrp proj';h.dataset.goalChat=g.id||'';
      const s=document.createElement('span');s.textContent=[g.far,g.words].filter(Boolean).join(' \u00b7 ')||'Goal';
      const op=document.createElement('button');op.textContent='Open';op.title='Open '+(g.title||'this goal')+' in Goals';op.setAttribute('aria-label','Open the goal '+(g.title||''));
      op.onclick=()=>{if(typeof goalOpen==='function'&&g.id)goalOpen(g.id)};h.append(s,op);
      box.appendChild(h);box.appendChild(row(c))});
  }
  else if(CONVTAB==='missions'){
    const by=new Map();
    items.forEach(c=>{const k=c.mission?c.mission.key:'';if(!by.has(k))by.set(k,[]);by.get(k).push(c)});
    by.forEach((its,k)=>{
      const m=its[0].mission||{name:'Other'},open=CONV_OPEN.has(k)||its.some(c=>c.id===currentConv)||!!CONVQ;
      const n=(d.mission_runs||{})[k]||its.length,live=its.some(c=>RUNNING.has(c.id));
      const h=document.createElement('button');h.className='conv convmis'+(open?' open':'');
      h.setAttribute('aria-expanded',open);
      h.innerHTML='<span class="car"></span><span class="t"></span><span class="n"></span><span class="when"></span>';
      h.querySelector('.car').textContent=open?'▾':'▸';
      h.querySelector('.t').textContent=(live?'● ':'')+m.name;
      h.querySelector('.n').textContent=n+(n===1?' run':' runs');
      h.querySelector('.when').textContent=convWhen(its[0].updated_at);
      h.title=m.name+': '+n+(n===1?' run':' runs')+(its.length<n?', the newest '+its.length+' listed. Missions → History has every one.':'');
      h.onclick=()=>convMisToggle(k);box.appendChild(h);
      if(open)its.forEach(c=>box.appendChild(row(c)));
    });
  }
  else groups.forEach(([label,test])=>{
    const its=items.filter(test);
    if(!its.length)return;
    if(label){const h=document.createElement('div');h.className='convgrp';h.textContent=label;box.appendChild(h)}
    its.forEach(c=>box.appendChild(row(c)));
  });
  if(!items.length){const p=document.createElement('p');p.className='mut conv-none';
    p.textContent=CONVQ?'Nothing here says that.':({goals:'Each goal\'s own chat shows here. Open a goal and say something, and it is this chat.',projects:'Each project\'s chats show here. Start one in Projects, or Chat about it on a project.',missions:'Runs of your scheduled prompts and the Brief show here.',channels:'Telegram and WhatsApp chats show here.',
      devices:'Chats from your Zeros and linked teams show here.',huddles:'When your agents huddle, it shows here.',
      apps:'Chats that built an app show here.'}[CONVTAB]||'No chats yet.');box.appendChild(p)}
}
/* A huddle starts with two or more names (fabric.parse_huddle): a new chat with them typed. */
async function chatNewHuddle(){
  let names=[];try{names=((await apiJSON('/api/subagents')).subagents||[]).map(x=>x.name).slice(0,3)}catch(e){}
  newChat();
  if(input){input.value=(names.length>=2?names.slice(0,2).map(n=>'@'+n).join(' ')+' ':'@')+'';input.focus()}
  toast(names.length>=2?'Name two to four agents, then the question.':'A huddle needs two agents: make one in Settings → Agents.');
}
/* Everything this chat did, as one JSON file (agentos/trace.py), to read or hand to an AI.
   Asked for as "for every execution I should be able to get the json file to see what
   happened, what was the office and what executed". */
function chatTrace(){
  if(typeof currentConv==='undefined'||!currentConv){toast('Open a chat first.');return}
  const a=document.createElement('a');a.href='/api/trace/conversation/'+encodeURIComponent(currentConv);
  a.download='';document.body.append(a);a.click();a.remove();
}
async function openConv(cid){
  if(typeof taskDeskLeaving==='function')taskDeskLeaving(cid);   // a running task keeps its own desktop
  if(input&&currentConv!==cid)draftSave(currentConv,input.value);   // park the one you were typing
  if(stageIsBeside()&&SBESIDE.cid!==cid)stageBesideClose();          // what stood beside the other chat was its own
  currentConv=cid;
  officeChatFollow();document.querySelectorAll('.chatwrap.rdrawer').forEach(w=>w.classList.remove('rdrawer'));       // picked from the sheet: the chat is what they want to see now
  if(chatRightShown())csdLoad(cid);
  restoreDraft(cid);
  if(typeof ethChipLoad==='function')ethChipLoad(cid);
  if(typeof chatModeLoad==='function')chatModeLoad(cid);
  const r=await fetch('/api/conversations/'+cid);const d=await r.json();
  if(!feed)return;
  chatTitle((d.conversation||d).title||'');incogHere(d.incognito);
  curBody=null;curThink=null;curText='';
  feed.innerHTML='';
  const mach=chatMachineOf(d.messages);
  if(mach)feed.insertAdjacentHTML('beforeend',chatMachineBanner(mach,d.messages));
  if(d.goal)feed.appendChild(chatGoalBanner(d.goal));
  d.messages.forEach((msg,pos)=>{
    // a free talk is one card that grows message by message (24f-freetalk.js)
    if(msg.meta&&msg.meta.freetalk&&typeof freeTalkRender==='function'&&freeTalkRender(msg))return;
    if((msg.meta||{}).goal_work){const x=goalRan(msg);if(x)feed.appendChild(x);return}   // what its goal ran (14j-goalran.js)
    const m=document.createElement('div');m.className='msg '+msg.role;
    // every message knows itself, for Copy, Edit, Try again and the versions (10i-chatmore.js)
    m.dataset.mid=msg.id||'';m.dataset.pos=pos;m._msg=msg;
    if(msg.role==='user'&&chatMachineMsg(msg)){const x=chatMachineMsg(msg);m.dataset.mid=msg.id||'';m.classList.add('from-machine',x.kind);
      m.innerHTML='<div class="who">'+chatMachineWho(x)+'</div><div class="bubble"></div>';m.querySelector('.bubble').textContent=x.text;}
    else if(msg.role==='user'&&(msg.meta||{}).by==='bento'){m.dataset.mid=msg.id||'';m.classList.add('own-start');m.innerHTML='<span></span>';m.firstChild.textContent=msg.content}
    else if(msg.role==='user'){m.dataset.mid=msg.id||'';m.innerHTML='<div class="who">'+chatWho('@me','you')+'</div><div class="bubble"></div>';const bb=m.querySelector('.bubble');bb.textContent=msg.content;bubbleImgs(bb,msg.meta?.images);}
    else{const sp=msg.meta&&msg.meta.speaker,dp=msg.meta&&msg.meta.department;
      // a specialist's reply is stored with a first line naming it and its model;
      // with its face in the header that line would say the same thing twice
      let body=msg.content||'', spModel='';
      if(sp){const h=body.match(/^@[\w-]+ · ([^\n]*)\n\n/);if(h){spModel=h[1];body=body.slice(h[0].length)}}
      const hud=msg.meta&&msg.meta.huddle;
      if(dp){const h=body.match(/^▦ [^\n]* · [^\n]*\n\n/);if(h)body=body.slice(h[0].length)}
      m.innerHTML='<div class="who">'+(hud?huddleWho(hud):dp?chatWho(sp||'@agent','▦ '+esc(dp)+(sp?' · @'+esc(sp):'')):sp?chatWho(sp,'@'+esc(sp)+(spModel?' '+brainChip(spModel):'')):chatWho('@agent',msgWho(msg.meta)))+'</div>';
      if(hud){m.insertAdjacentHTML('beforeend',huddleCard(huddleParse(body),hud,true));feed.appendChild(m);return}
      (msg.meta?.steps||[]).forEach(s=>{
        if(s.type==='tool'){const card=document.createElement('div');card.className='tool';
          // a reopened conversation reads the same way a live one did
          const argStr=actDetail(s.name,s.args)
            ||(s.name==='run_command'?(s.args.command||''):JSON.stringify(s.args));
          // a delegation is a PERSON being handed the work: their face is on the card
          card.innerHTML=`<div class="head">${s.name==='delegate'?avatarImg((s.args||{}).subagent,'av-tool'):''}${actStepHTML(s.name)}<span class="targ">${esc(argStr)}</span><span class="tstat ${s.ok?'ok':'fail'}">${s.ok?'done':'failed'}</span></div><div class="out"></div>`;
          card.querySelector('.out').textContent=s.output||'';
          card.querySelector('.head').onclick=()=>card.classList.toggle('open');
          m.appendChild(card);
          // the agents' conversation, as it looked live: each turn in its own face
          if(s.name==='huddle'&&s.ok)m.insertAdjacentHTML('beforeend',huddleCard(huddleParse(s.output||'')));}
        else if(s.type==='steer'){   // something you said mid-run, taken into it
          const d=document.createElement('div');d.className='steer';
          d.textContent='took in: '+(s.text||'');d.title=s.reason||'';m.appendChild(d);}
      });
      // the answer first: what was said between steps is there to read, folded above it
      const at=(msg.meta||{}).answer_at||0;let ans=body;
      if(at&&body===msg.content){ans=body.slice(at);
        const n=document.createElement('details');n.className='amid';const s=document.createElement('summary');s.textContent='What it said while working';
        const t=document.createElement('div');t.className='amid-t';t.innerHTML=md(body.slice(0,at));n.append(s,t);m.appendChild(n)}
      const b=document.createElement('div');b.className='body';b.innerHTML=md(ans);m.appendChild(b);}
    feed.appendChild(m);
  });
  if(typeof chatMoreDecorate==='function')chatMoreDecorate(feed,d);   // Copy, Edit, Try again, versions, what it used
  if(typeof needsRestore==='function')needsRestore(cid,d.messages);   // "which service do you use" buttons
  if(typeof madeRestore==='function')madeRestore();   // what each answer made: Open, approve (10j)
  if(typeof chatGoalRestore==='function')chatGoalRestore(cid);   // the goal it is about: how it stands and what waits (10o)
  // a turn is live in this conversation: replay its buffered stream and keep streaming
  if(RUNNING.has(cid)){
    startAssistant();
    const s=STREAMS[cid];
    if(s&&curBody){
      if(s.html){const holder=document.createElement('div');holder.innerHTML=s.html;
        [...holder.children].forEach(el=>{
          const h=el.querySelector?.('.head');
          if(h)h.onclick=()=>el.classList.toggle('open');
          curBody.parentNode.insertBefore(el,curBody)});}
      curText=s.text;curBody.innerHTML=md(curText);
    }
    // a department's card is put back on its run; one that began before this page asks
    if(curBody&&typeof deptCardRestore==='function'){deptCardRestore(feed);
      deptCardCatchUp(cid,curBody.parentNode,curBody)}
    showWorking();
  }
  if(typeof fileChips==='function')fileChips(feed);
  if(typeof bigAttach==='function')bigAttach(cid);       // what was offered or made BIG
  if(typeof stageAttach==='function')stageAttach(cid);   // each answer's story, after its reply
  if(typeof xrayAttach==='function')xrayAttach(cid);     // each answer, taken apart from the records
  if(typeof chatPathsBar==='function')chatPathsBar(cid,d);      // which of its ways it is on (24zq)
  setRunning(RUNNING.has(cid));
  renderQueue();
  loadConvs();scrollDown(true);   // a conversation opens at its end
}
function newChat(){
  if(typeof taskDeskLeaving==='function')taskDeskLeaving(null);
  currentConv=null;curBody=null;curThink=null;curText='';if(stageIsBeside())stageBesideClose();INCOG.next=INCOG.here=false;
  officeChatFollow();if(chatRightShown())csdLoad(null);chatPathsBar(null);
  if(feed){feed.innerHTML='';showWelcome()}
  setRunning(false);
  renderQueue();
  loadConvs();
}
async function clearSession(){
  if(RUNNING.has(currentConv))return toast('a turn is running in this chat — stop it first');
  if(currentConv)await fetch('/api/conversations/'+currentConv+'/clear',{method:'POST'});
  curBody=null;curText='';
  if(feed){feed.innerHTML='';showWelcome()}
  toast('session cleared');loadConvs();
}
/* The empty chat's openers and today's step: about your goals, then things worth asking for. */
function goalWelcome(w){
  w=w||(feed&&feed.querySelector('#welcome'));if(!w)return;
  const chips=w.querySelector('.chips');if(!chips)return;
  chips.replaceChildren(...homeOpeners(3).map(t=>{const b=document.createElement('button');b.className='chip';b.type='button';b.textContent=t;
    b.onclick=()=>{input.value=t;input.dispatchEvent(new Event('input'));input.focus()};return b}));
  const box=w.querySelector('.wl-goal');
  if(!box.contains(document.activeElement)){const h=chatHero();box.replaceChildren(...(h?[kInline(h)]:[]));w.classList.toggle('has-goal',!!h)}
  if(typeof goalsList==='function'&&typeof GOALS!=='undefined'&&GOALS&&!w._goals){w._goals=true;goalsList().then(d=>{if(d&&w.isConnected)goalWelcome(w)})}
}
/* An empty chat opens on today: the step a goal wants done, beside the goal as it stands in the box (gbPic).
   With nothing due it is only the greeting. */
function chatHero(){
  if(typeof GOALS==='undefined'||!GOALS||!GOALS.d)return null;
  const g=(GOALS.d.due||[]).find(x=>x.next&&x.next.due_now&&x.next.kind!=='work');
  if(!g)return (c=>c?c[0]:null)(goalToday(1));
  return kHead({pic:gbPic('goal:'+g.id),say:true,eyebrow:chatHello()+' '+g.title+(g.left?', '+g.left:'')+'.',title:g.next.title.replace(/[.?!]*$/,m=>m||'.'),
    actions:[...goalStepCard(g,true).querySelectorAll('button')]});
}
function chatHello(){return dayHello(new Date().getHours())+'.'}
function showWelcome(){
  if(!feed)return;
  const w=document.createElement('div');w.id='welcome';
  w.innerHTML=`<h1></h1><p>What do you want to get done?</p><div class="wl-goal"></div><div class="chips"></div>`;
  w.firstChild.textContent=chatHello();chatTitle('');
  goalWelcome(w);
  setTimeout(incogPaint,0);
  // The empty chat is where somebody types their first message. If nothing can
  // answer it, say so HERE, before they do — not as a red exception afterwards.
  if(typeof curExecutor==='function'&&BRAINS.executors&&!curExecutor())
    w.insertBefore(errBox({message:agentName()+' needs an AI to think with before it can answer. There are free ones.',action:'brain'}),w.querySelector('.chips'));
  feed.appendChild(w);
}
async function loadModels(){
  /* Nothing to choose here any more — this reports what Settings decided, so the
     answer to "what is this running on" is the same in every window and for
     background work too. */
  try{
    const d=await (await fetch('/api/models')).json();
    MODELS_STATE=d;
    paintBrainChips();
  }catch(e){}
}
/* The old name, kept because four other files repaint "the model chip" after
   changing something. It is the same paint; there are just two selects now. */
function paintModelChip(){paintBrainChips()}
var MODELS_STATE={};
/* ---- the brain: one executor, one of ITS models ----------------------------
   `/api/brains` is the single answer to "what can answer here" — local
   providers, cloud providers and other installed agents in one list, each
   owning the models it can wake up. Every surface paints from this: these two
   selects, the menu-bar chip, Settings → AI providers, the wizard. Kept in a
   `var` because the bundle is one script and 09- reaches it. */
var BRAINS={executors:[],current:{executor:'',model:''}};
async function loadBrains(){
  try{
    const d=await (await fetch('/api/brains')).json();
    if(d&&d.executors)BRAINS=d;
  }catch(e){}
  paintBrainChips();paintForwardChip();
}
function curExecutor(){
  return (BRAINS.executors||[]).find(e=>e.id===(BRAINS.current||{}).executor)||null;
}
function paintBrainChips(){
  chatTitle();
  const ex=$('#execchip'),md=$('#modelchip');
  const cur=BRAINS.current||{},list=BRAINS.executors||[];
  if(ex){
    /* Two groups because they are two kinds of brain: a provider answers
       through Aria's own loop, an agent replaces it. One that is not installed
       stays in the list, disabled, carrying the reason — hidden reads as "this
       OS cannot", and it can, once the thing is there. */
    const grp=(label,kind)=>{
      const items=list.filter(e=>e.kind===kind);
      if(!items.length)return '';
      return `<optgroup label="${esc(label)}">`+items.map(e=>
        `<option value="${esc(e.id)}"${e.id===cur.executor?' selected':''}${e.available?'':' disabled'}>`
        +esc(e.name)+(e.available?'':' — '+esc(e.reason||'not available'))
        +`</option>`).join('')+`</optgroup>`;
    };
    /* Nothing chosen yet is its own state and has to be visible: without a
       placeholder the browser shows the first option, which reads as a machine
       already set to something it is not. */
    const none=cur.executor?'':'<option value="" selected>Choose a brain…</option>';
    ex.innerHTML=none+grp('Models — answered by '+agentName(),'provider')
                +grp('Agents — they answer instead','agent');
    const sel=curExecutor();
    ex.classList.toggle('engine',!!(sel&&sel.kind==='agent'));
    ex.title=sel?(sel.what||sel.name):'nothing can answer here yet';
  }
  if(md){
    const sel=curExecutor();
    const mods=(sel&&sel.models)||[];
    md.innerHTML=mods.length
      ? mods.map(m=>`<option value="${esc(m.id)}"${m.id===cur.model?' selected':''}>${esc(m.name||m.id)}</option>`).join('')
      : `<option value="">— no model —</option>`;
    /* A model that is set but no longer offered stays visible and selected, or
       the bar would quietly show something else answering. */
    if(cur.model&&!mods.some(m=>m.id===cur.model))
      md.insertAdjacentHTML('beforeend',
        `<option value="${esc(cur.model)}" selected>${esc(cur.model)} (not currently offered)</option>`);
    md.disabled=!mods.length;md.hidden=!mods.length&&!cur.model;   // no AI yet: the button that gives it one is enough
    md.title=(sel&&sel.kind==='agent')
      ?'Which model to ask '+(sel.name||'it')+' for. It brings its own account.'
      :(cur.model||'no model set');
  }
}
/* One write for both, because they are one decision — see executors.set_brain. */
async function setBrain(executor,model){
  const r=await fetch('/api/brain',{method:'PUT',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({executor:executor,model:model||''})});
  const d=await r.json().catch(()=>({}));
  if(!r.ok||d.error){toast(d.error||'could not change the brain');await loadBrains();return false}
  BRAINS={executors:d.executors||[],current:d.current||{},engine:d.engine};
  delete FWD_MODEL[executor];          // what the last answer ran on isn't what the next one will
  await loadConfig();await loadModels();
  paintBrainChips();
  toast('✓ '+(d.message||'brain changed'));
  return true;
}
async function chatPickExecutor(v){
  if(!v)return;
  const ex=(BRAINS.executors||[]).find(e=>e.id===v);
  // its own remembered model, not the one the previous executor was on
  await setBrain(v,ex?ex.model:'');
}
async function chatPickModel(v){
  const cur=(BRAINS.current||{}).executor;
  if(!cur)return;
  await setBrain(cur,v);
}
/* One place to change it, and the chip goes there rather than describing where. */
/* The brain chip opens the main agent, whose brain it names: reported as "when I click the model
   on the top it is opening the executor, but it should open the main agent". */
function openModelSettings(){placeSettings('agent','Lead agent')()}
async function loadConfig(){
  const r=await fetch('/api/config');cfg=await r.json();
  if(typeof themeAccount==='function')themeAccount(cfg);      // the theme is this account's
  if(typeof chatModeAccount==='function')chatModeAccount(cfg.autonomy);
  // wallpaper presets live in config, so the wallpaper may only be resolvable now
  if(cfg&&cfg.desktop&&cfg.desktop.wallpaper_preset&&!$('#wall').classList.contains('has'))loadWallpaper();
  if(typeof scLoad==='function')scLoad();   // custom keybindings take effect immediately
  if(typeof homeRender==='function')homeRender();   // the home chips follow cfg.persona
  if(typeof omniPresence==='function')omniPresence(true);   // "Ask <your agent's name>" 
  paintForwardChip();
  paintModelChip();
}
/* The top bar states the brain — executor and model — because that is the one
   fact that changes what every reply on this machine is. It used to appear only
   when the machine forwarded to another agent, which meant the common case (a
   provider and a model) had no answer on screen at all, and a reply that wasn't
   from your own agent looked exactly like one that was. */
function paintForwardChip(){
  const chip=$('#fwdchip');if(!chip)return;
  const ex=curExecutor(),cur=BRAINS.current||{};
  /* No brain is a state of the machine, and the menu bar is where the machine
     says what state it is in. Hidden, the chip left a desktop of 43 apps with
     nothing on it saying the one thing a new person needs to know. This is the
     door; the chip's usual click (AI providers) is the wrong room for it. */
  if(!ex){
    if(!BRAINS.executors){chip.hidden=true;return}   // not loaded yet: say nothing rather than the wrong thing
    chip.hidden=false;chip.classList.add('nobrain');chip.classList.remove('engine');
    chip.innerHTML='◌ No brain yet<span class="fwdmdl">give it one →</span>';
    chip.title='Nothing can answer yet. Click to choose a model on this machine, a cloud key, or another agent.';
    chip.onclick=()=>obBrainAsk();
    return;
  }
  chip.classList.remove('nobrain');chip.onclick=()=>openModelSettings();
  chip.hidden=false;
  const agent=ex.kind==='agent';
  // For an agent executor the model it actually woke up on is reported back by
  // the run itself (engine_info) — better than the alias we asked for, so it
  // wins once it is known.
  const model=(agent?(FWD_MODEL[ex.id]||cur.model||'default'):(cur.model||'no model'))
    .replace(/^(claude-|ollama\/|anthropic\/|openai\/|google\/|openrouter\/|custom\/)/,'');
  const name=ex.name.split('—')[0].trim();
  chip.innerHTML=(agent?'⇥ ':'▲ ')+esc(name)+'<span class="fwdmdl">'+esc(model)+'</span>';
  chip.title=(agent
      ?((cfg&&cfg.agent_name)||'Bento')+' answers through '+name+', and App Studio builds with it'
      :((cfg&&cfg.agent_name)||'Bento')+' answers, running on '+(cur.model||'no model yet'))
    +'. Click to change it.';
  chip.classList.toggle('engine',agent);
}


/* ---- who actually answered -------------------------------------------------
   A reply is labelled with the agent that produced it, not with the built-in
   one by default. When the machine forwards, Claude Code writes the
   text — calling that "Aria" is the kind of quiet mislabelling that makes a
   forwarding machine confusing, and the model is shown alongside so the answer
   to "what is this running on" is on screen rather than something you ask. */
/* the agents a turn can be forwarded to (executors.DRIVEN) — kept in step by
   tests/test_executors_more.py, since the label is the only place the page names them */
var EXEC_TITLES={'claude-code':'Claude Code','antigravity-cli':'Antigravity CLI','codex':'Codex'};
function engineLabel(engine,model){
  const mark=EXEC_TITLES[engine]?'◈':'▲';
  const name=EXEC_TITLES[engine]||agentName();
  const m=(model||'').trim();
  return `${mark} ${esc(name)}${m?`<span class="whomdl">${esc(m)}</span>`:''}`;
}
/* The label for a stored message: its own recorded engine/model, falling back to
   the executor step for turns saved before that was recorded. */
/* ---- conversations that came from another machine ----
   A Zero's screen (fabric.zero_chat: meta.zero) or a linked team (_lead_for_link: meta.team,
   "[who@team] question") worked here. Asked for as "we need to see the interaction between the
   machines visually in chats": the thread says where it came from, and each message wears the
   machine it came from and the route it took. */
function chatFromMachine(c){return c.origin==='zero'||(c.origin==='team'&&/^↔ /.test(c.title||''))}
function chatMachineMsg(msg){
  const mt=msg.meta||{};
  if(mt.zero)return {kind:'zero',label:mt.zero,who:'',text:msg.content||''};
  const m=String(msg.content||'').match(/^\[([\w.-]+)@([\w.-]+)\] ([\s\S]*)$/);
  if(mt.team||m)return {kind:'team',label:mt.team||(m&&m[2])||'',who:mt.from||(m&&m[1])||'',text:m?m[3]:(msg.content||'')};
  return null;
}
function chatMachineOf(msgs){for(const m of msgs||[]){if(m.role==='user'){const x=chatMachineMsg(m);if(x)return x}}return null}
function chatMachineFace(x){
  const t=((typeof NET!=='undefined'&&NET.v&&NET.v.ties)||[]).find(y=>y.label===x.label);
  if(t&&typeof tieFace==='function')return tieFace(t,'cm-face');
  return `<span class="cm-face cm-initial">${esc((x.who||x.label||'?').slice(0,1).toUpperCase())}</span>`;
}
function chatMachineWho(x){
  const here=(typeof agentName==='function'?agentName():'your agent');
  return `<span class="cm-who">${chatMachineFace(x)}<b>${esc(x.kind==='zero'?'At '+x.label+'’s screen':x.who+'@'+x.label)}</b>`
    +`<span class="cm-route ${x.kind}">${x.kind==='zero'?'◫ '+esc(x.label):'↔ '+esc(x.label)} → ${esc(here)}</span></span>`;
}
/* a goal's own chat, open in Chat: whose it is, how far the goal is, and the way to its page. The same thread as beside the goal */
function chatGoalBanner(g){
  const b=document.createElement('div'),t=document.createElement('div'),h=document.createElement('b'),s=document.createElement('span'),m=document.createElement('span'),o=document.createElement('button');
  const tied=g.own===false;b._tied=tied;b.className='cm-banner goal';b.dataset.goalBanner=g.id;h.textContent=(tied?'This chat is about your goal \u201c':'The chat of your goal \u201c')+g.title+'\u201d';
  // how far it is always shows; the sentence about what this chat is goes where there is room for it (a phone has none)
  m.className='cm-g-more';m.textContent=tied?'Whoever answers here knows its plan.':'What you say here is heard by the goal, and what it sends out shows here.';
  s.dataset.stands='1';s.textContent=chatGoalStands(g).join(' \u00b7 ');if(s.textContent)m.prepend(' \u00b7 ');s.append(m);
  o.className='endbtn';o.type='button';o.textContent='Open the goal';o.onclick=()=>{if(typeof goalOpen==='function')goalOpen(g.id)};
  t.append(h,s);b.append(t,o);
  if(tied){const n=document.createElement('button');n.type='button';n.className='endbtn cm-g-off';n.textContent='Not this goal';n.title='This chat goes on without it';n.onclick=()=>chatGoalUntie(currentConv);b.append(n)}
  return b;
}
/* how the goal stands, for the line over its chat: how far, what it is doing, what waits */
function chatGoalStands(g){return [g.far,g.words||g.now,g.waits?(g.waits===1?'1 thing waits for you':g.waits+' things wait for you'):''].filter(Boolean)}
function chatMachineBanner(x,msgs){
  // the brain that answered, only when the reply recorded one (a chip, never a guess)
  const last=[...(msgs||[])].reverse().find(m=>m.role==='assistant'),lm=(last&&last.meta)||{};
  const eng=(lm.engine||lm.model)?msgWho(lm):'';
  const here=(typeof agentName==='function'?agentName():'your agent');
  return `<div class="cm-banner ${x.kind}">${chatMachineFace(x)}<div><b>${x.kind==='zero'?'From '+esc(x.label)+', a Zero this machine set up':'From '+esc(x.label)+', a linked team'}</b>
    <span>${x.kind==='zero'?'Said at its screen and answered here':'Asked by '+esc(x.who)+' there and worked here'} by ${esc(here)}${eng?' on '+eng:''}. ${x.kind==='zero'?'Its copy is on its screen.':'The answer went back to them.'}</span></div></div>`;
}
function msgWho(meta){
  const engine=(meta&&meta.engine)
    ||((meta&&meta.steps||[]).find(s=>s&&s.type==='executor')||{}).name||'';
  const model=(meta&&(meta.engine_model||meta.model))||'';
  return engineLabel(engine,model);
}
