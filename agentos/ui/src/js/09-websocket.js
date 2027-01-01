/* ================= websocket ================= */
/* Who is answering the turn currently streaming. `var`, not `let`: the bundle is
   one concatenated script and a top-level `let` here would be in the temporal
   dead zone for anything earlier in filename order that reaches it. */
var CUR_ENGINE={engine:'',model:''};
/* The last model each engine reported. The chip reads it so the top bar can say
   what the machine is running on, not just who it forwards to. */
var FWD_MODEL={};
/* A reload asked for by the server, done only once a server answers again. The update and the
   restart broadcast `reload` and then restart: a reload a few seconds later, while it was down,
   left the page on the browser's own "not reachable" page, where nothing of ours runs, and a
   Pi's kiosk sat there until somebody walked over (a Pi 3 takes minutes to come back). So the
   page waits for the socket to drop and come back, and reloads then. */
var RELOAD_WANT={on:false,dropped:false,timer:0};
function reloadWhenUp(delay){
  RELOAD_WANT.on=true;RELOAD_WANT.dropped=!(ws&&ws.readyState===1);
  clearTimeout(RELOAD_WANT.timer);
  // the restart never came (nothing moved): reload once something answers, as before
  RELOAD_WANT.timer=setTimeout(()=>reloadIfServerUp(),Math.max(delay||400,1000)+30000);
  if(RELOAD_WANT.dropped)setTimeout(()=>reloadIfServerUp(),Math.max(delay||400,1000));
}
async function reloadIfServerUp(tries){
  tries=tries||0;
  try{const r=await fetch('/api/platform',{cache:'no-store'});if(r.ok)return location.reload()}catch(e){}
  if(tries<900)setTimeout(()=>reloadIfServerUp(tries+1),2000);   // about half an hour, then give up
}
/* a new sign-in on this page: the live connection starts again as that person */
function connectAgain(){
  if(!ws)return;ws.onclose=null;try{ws.close()}catch(e){}connect();
}
function connect(){
  ws=new WebSocket((location.protocol==='https:'?'wss://':'ws://')+location.host+'/ws');
  ws.onopen=()=>{if(RELOAD_WANT.on&&RELOAD_WANT.dropped)return location.reload();   // back after the restart
    // is this page in front of somebody? A phone is told things only when none is (06e-push.js)
    if(typeof PUSH==='object'&&PUSH){PUSH.told=null;pushTell()}
    setStatus(true);if(sendBtn&&input)sendBtn.disabled=!input.value.trim();
    // a reconnect is usually a restart: is this page the build that is now running?
    if(typeof updateWaitingCheck==='function')setTimeout(updateWaitingCheck,1500);
    // a Brief that came while nobody was looking is offered once, with Play (24b-brief.js)
    if(typeof briefWelcome==='function'&&!window._briefWelcomed){window._briefWelcomed=1;setTimeout(briefWelcome,2500)}};
  ws.onclose=()=>{if(RELOAD_WANT.on)RELOAD_WANT.dropped=true;setStatus(false);setRunning(false);RUNNING.clear();for(const k in STREAMS)delete STREAMS[k];
    for(const k in ACT)actDone(k);   // no socket, no honest "what it is doing"
    removeWorking(); // never leave "thinking…" on screen with no live socket behind it
    if(window.STUDIO&&STUDIO.building)studioLog('<span class="mut">connection lost — reconnecting…</span>');
    setTimeout(connect,1500)};
  ws.onmessage=e=>handle(JSON.parse(e.data));
}
function setStatus(on){
  $('#statdot').classList.toggle('on',on);
  if(typeof phoneNews==='function')phoneNews();
  $('#smdot').style.background=on?'var(--ok)':'var(--err)';
  $('#smstat').textContent=on?'online · '+location.host:'reconnecting…';
}
/* ---- shell command channel: the agent (via the server) drives THIS desktop.
   Every shell_cmd is answered with POST /api/shell/result {id, ok, data}. ---- */
function shellResolveApp(t){
  t=String(t||'').toLowerCase().trim();
  if(!t)return null;
  if(APPS[t])return t;
  for(const id in APPS)if(APPS[id].title.toLowerCase()===t)return id;
  for(const id in APPS)if(APPS[id].title.toLowerCase().includes(t)||id.toLowerCase().includes(t))return id;
  return null;
}
async function shellCmd(ev){
  let ok=true,data=null;
  const target=ev.args&&ev.args.target;
  try{
    switch(ev.action){
      case 'open_app':{
        const id=shellResolveApp(target);
        if(!id)throw `no Bento app matches "${target}"`;
        openApp(id);data=`opened ${APPS[id].title}`;break}
      case 'close_app':{
        const id=shellResolveApp(target);
        const ws=id?winsOf(id):[];
        if(!ws.length)throw `no open window for "${target}"`;
        ws.forEach(w=>closeWin(w));data=`closed ${ws.length} ${id} window${ws.length>1?'s':''}`;break}
      case 'focus_app':{
        const id=shellResolveApp(target);
        const w=id?winsOf(id)[0]:null;
        if(!w)throw `no open window for "${target}"`;
        if(w.desk!==curDesk)switchDesk(w.desk);
        if(w.min)restoreWin(w);focusWin(w);data=`focused ${w.app.title}`;break}
      case 'switch_desktop':{
        const n=parseInt(target,10);
        if(!(n>=1&&n<=DESKS))throw `desktop ${target} doesn't exist (1–${DESKS})`;
        switchDesk(n);data=`on desktop ${n}`;break}
      case 'apply_theme':{
        const all=allThemes(), q=String(target||'').toLowerCase().trim();
        const id=Object.keys(all).find(k=>k.toLowerCase()===q)
          ||Object.keys(all).find(k=>(all[k].name||'').toLowerCase()===q)
          ||Object.keys(all).find(k=>k.toLowerCase().includes(q));
        if(!id)throw `no theme called "${target}" — themes: ${Object.keys(all).join(', ')}`;
        applyTheme(id);data=`theme is now ${id}`;break}
      case 'open_place':{              // the agent's open_place: a setting or a tab, found by the index (10f)
        data=await placeOpen(target);break}
      case 'shell_action':{            // a compositor keybinding reached the shell
        if(typeof scRun!=='function'||!scRun(String(target)))throw `unknown action "${target}"`;
        data=`ran ${target}`;break}
      case 'list_open_apps':{
        const arr=[];WM.wins.forEach(w=>arr.push({app:w.id,title:w.app.title,minimized:w.min,maximized:w.max,desktop:w.desk,active:w.el.classList.contains('active')}));
        data={open:arr,current_desktop:curDesk,desktops:DESKS,theme:CURRENT_THEME};break}
      default: throw `unknown shell action "${ev.action}"`;
    }
  }catch(e){ok=false;data=String(e)}
  if(!ok&&!ev.id)toast(String(data));   // palette-suggested actions surface their failure locally
  if(ev.id)try{await fetch('/api/shell/result',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:ev.id,ok,data})})}catch(e){}
}

/* ---- chat-event sinks: any surface (omnibar, copilot panels) can render a
   conversation's live stream by registering a handler here. The Chat window
   keeps its inline path below; sinks are additive — buffering into STREAMS
   still happens so opening the conversation in Chat mid-turn stays lossless. */
const CHAT_SINKS=new Map();   // conversation_id -> {start,delta,thinking,toolStart,toolEnd,status,approval,error,end}
function sinkOn(cid,sink){if(cid)CHAT_SINKS.set(cid,sink)}
function sinkOff(cid){CHAT_SINKS.delete(cid)}
/* one approval card builder for every surface (Chat inline, floating, sinks) */
/* Approvals waiting on this person, by id — so a card can be SHOWN again wherever
   they are looking: the toast's Review, the "waiting for you" line, a floating copy
   when the placed one is hidden. Copies are fine: approval_resolved closes them all. */
var APPROVALS={};
/* On screen, not merely in the document: a card inside the prompt bar's hidden answer
   card has a box but nobody can see it. `offsetParent` is no test — a floating card is
   position:fixed and has none. */
function approvalShown(b){
  if(!b||b.classList.contains('resolved')||!b.isConnected)return false;
  const r=b.getBoundingClientRect();
  if(!(r.width>0&&r.height>0))return false;
  if(r.bottom<=0||r.top>=innerHeight||r.right<=0||r.left>=innerWidth)return false;
  if(b.checkVisibility&&!b.checkVisibility({checkOpacity:true,checkVisibilityCSS:true}))return false;
  if(!b.checkVisibility&&getComputedStyle(b).visibility==='hidden')return false;
  // displayed is not SEEN: the prompt bar's answer card sits under any window, and a
  // card inside it passed every test above while Chat covered it. Something of the
  // card must be the topmost thing at a point on screen.
  const x=Math.min(Math.max(r.left+r.width/2,0),innerWidth-1);
  const pts=[[x,r.top+8],[x,r.top+r.height/2],[x,r.bottom-8]];
  return pts.some(([px,py])=>{if(py<0||py>=innerHeight)return false;
    const t=document.elementFromPoint(px,py);return !!(t&&b.contains(t))});
}
function approvalVisible(id){
  const all=[...document.querySelectorAll('[id="ap-'+id+'"]')];
  if(all.some(approvalShown))return true;
  // floats are answered one at a time: one behind the first is counted under it, not lost
  const first=document.querySelector('#pops>.ap-float');
  return !!(first&&all.some(b=>b.parentNode===first.parentNode)&&approvalShown(first));
}
function approvalFloat(ev){
  // one float per approval; an existing one is brought back to the top of the page
  const had=document.querySelector('[id="ap-'+ev.id+'"].ap-float');
  if(had){popsFit();return had}
  // "another chat" only when it came from one: an app's question, or a build's, has none
  const box=buildApprovalBox(ev,!ev.conversation_id||ev.conversation_id===(typeof currentConv!=='undefined'?currentConv:''));
  box.classList.add('ap-float');
  popsAdd(box);
  box.addEventListener('click',()=>setTimeout(()=>{if(box.classList.contains('resolved')){box.remove();popsFit()}},1000));
  return box;
}
/* Where a waiting card belongs NOW. The place a card was put can stop existing (the
   prompt bar's answer card is closed by its own "Open in Chat", taking the approval
   with it) or be covered (a window opened over it). Reported as a hand-over "waiting
   for you to approve delegate" in Chat with no card anywhere on the page. So while
   anything waits, each card is checked: shown and on top → fine; its conversation
   open in Chat → drawn there; otherwise → floated. Runs only while APPROVALS is not
   empty, and stops itself. */
var APPROVAL_WATCH=0;
function approvalHome(id){
  const ev=APPROVALS[id];if(!ev)return;
  // a placed card that is in view now makes its floating copy a second door to the same
  // question (Office HQ: the answer card scrolled to it a moment after the float went up)
  if([...document.querySelectorAll('[id="ap-'+id+'"]:not(.ap-float)')].some(approvalShown)){
    document.querySelectorAll('[id="ap-'+id+'"].ap-float').forEach(f=>f.remove());return}
  if(approvalVisible(id))return;
  const feed=document.getElementById('feed');
  const chatOpen=feed&&ev.conversation_id&&ev.conversation_id===currentConv&&approvalShownArea(feed);
  if(chatOpen&&!feed.querySelector('[id="ap-'+id+'"]')){
    const box=buildApprovalBox(ev,true),w=document.getElementById('working');
    if(w&&w.parentNode===feed)feed.insertBefore(box,w);else feed.appendChild(box);
    box.scrollIntoView({block:'center'});
    // the float, if there was one, is no longer the only door
    document.querySelectorAll('[id="ap-'+id+'"].ap-float').forEach(f=>f.remove());
    if(approvalVisible(id))return;
  }
  approvalFloat(ev);
}
function approvalShownArea(el){
  const r=el.getBoundingClientRect();if(!(r.width>0&&r.height>0))return false;
  const t=document.elementFromPoint(Math.min(Math.max(r.left+r.width/2,0),innerWidth-1),
                                    Math.min(Math.max(r.top+r.height/2,0),innerHeight-1));
  return !!(t&&el.contains(t));
}
function approvalWatch(){
  if(APPROVAL_WATCH)return;
  APPROVAL_WATCH=setInterval(()=>{
    const ids=Object.keys(APPROVALS);
    if(!ids.length){clearInterval(APPROVAL_WATCH);APPROVAL_WATCH=0;return}
    if(document.hidden)return;
    ids.forEach(approvalHome);
  },1200);
}
function approvalReveal(id){
  const ev=id?APPROVALS[id]:APPROVALS[Object.keys(APPROVALS).pop()];
  if(!ev)return toast('nothing is waiting for you now');
  approvalHome(ev.id);
  const box=[...document.querySelectorAll('[id="ap-'+ev.id+'"]')].find(approvalShown)
    ||document.querySelector('[id="ap-'+ev.id+'"].ap-float');if(!box)return;
  box.scrollIntoView({block:'center',behavior:'smooth'});
  box.classList.remove('ap-flash');void box.offsetWidth;box.classList.add('ap-flash');
}
/* A step card opens on a tap. Until it answers, what opens is what it was asked to do (it
   was empty, so a running or waiting step showed nothing); a step waiting on you brings up
   its approval card instead. Reported as "when I click on the bubble it should show more". */
function toolCardWire(card,ev){
  const out=card.querySelector('.out');
  if(out&&!out.textContent){const b=apCard({name:ev.name,args:ev.args||{}}).body;
    out.textContent=b?'Asked to do:\n'+b:'(no details)';}
  const head=card.querySelector('.head');if(!head)return;
  head.title='Tap for details';
  head.onclick=()=>{const ap=card.dataset.ap;
    if(ap&&APPROVALS[ap]){approvalReveal(ap);return}
    card.classList.toggle('open')};
}
/* the newest card for a step: an older turn may have drawn one under the same id */
function toolCardOf(root,sel){const l=(root||document).querySelectorAll(sel);return l.length?l[l.length-1]:null}
/* What the card says: what the step is FOR, then exactly what it does. The server sends
   it (approvalcard.py, one answer for every surface); this is the same shape for an
   event from an older server. A long command or an app's whole HTML used to be the
   card, which grew past the bottom of the screen and took Allow and Deny with it. */
function apCard(ev){
  if(ev.card&&typeof ev.card.body==='string')return ev.card;
  const a=ev.args||{},cmd=(ev.name==='run_command'||ev.name==='Bash')&&typeof a.command==='string';
  const body=cmd?a.command:Object.keys(a).filter(k=>k[0]!=='_').map(k=>{
    const v=typeof a[k]==='string'?a[k]:JSON.stringify(a[k],null,1);
    return v.indexOf('\n')>=0?k+':\n'+v:k+': '+v}).join('\n');
  const d=typeof actDetail==='function'&&!cmd?actDetail(ev.name,a):'';
  const w=String(ev.name||'a step').replace(/_/g,' ');
  return {goal:(w[0]||'').toUpperCase()+w.slice(1)+(d&&d.length<80?': '+d:''),said:false,
          body,lines:body?body.split('\n').length:0,chars:body.length,cut:0};
}
/* Whose work it is and why it came up now (agentos/askedfor.py). Reported from a goal's page: "suddenly it's
   asking me to run a code … without the context". Another company's step offers that company; the answer
   counts right here either way, and the card stays through the change. */
function apStory(s){
  if(!s||!s.line)return '';
  const chip=(k,v)=>v?`<span><i>${k}</i> ${esc(v)}</span>`:'';
  return `<div class="astory"><div class="awho">${chip('Company',s.company)}${chip('Goal',s.goal)}${s.mission&&s.mission!==s.goal?chip('Mission',s.mission):''}${s.mission||s.goal?'':chip('Chat',s.chat)}</div>`
    +(s.mission||s.goal?(s.why?`<p>${esc(s.why)}</p>`:''):s.asked?`<p>You asked: “${esc(s.asked)}”</p>`:'')
    +(s.company?`<p class="aother" data-co="${esc(s.company)}"${s.other&&!coHere(s.company)?'':' hidden'}>You have another company open. Answer here and stay, or <button type="button">open ${esc(s.company)}</button></p>`:'')+'</div>';
}
function apGoalLine(c){return c.said?'“'+c.goal+'”':c.goal}
/* A step that didn't run, said to the person. What the agent is told about it ("don't try it another way, tell them
   what you wanted") was printed in a red box marked failed, after somebody had simply pressed Deny. */
function toolNotRun(ev){
  const o=String(ev.output||'');if(ev.ok)return null;
  if(/^\[denied\] The user said no/.test(o))return {st:'you said no',out:'You said no, so this step didn\u2019t run.'};
  return /^\[(denied|not run)\]/.test(o)?{st:'not run',out:o.replace(/^\[[^\]]*\]\s*/,'')}:null;
}
function buildApprovalBox(ev,cur){
  const box=document.createElement('div');box.className='approval';box.id='ap-'+ev.id;
  const card=apCard(ev);
  // Auto's offer is for anyone in the chat (principal *): the card names who is asking now
  const pk=ev.offer&&ev.offer.principal_kind==='*'?(ev.offer.asker_kind||'user'):ev.offer&&ev.offer.principal_kind;
  const pid=ev.offer&&ev.offer.principal_kind==='*'?(ev.offer.asker_id||''):ev.offer&&ev.offer.principal_id;
  // the server's card names who asks (approvalcard.who_of): a phone may not have the app list yet
  const who=ev.offer?(pk==='app'&&!(USERAPPS||[]).some(x=>x.id===pid)&&card.who?card.who:permPrincipalLabel(pk,pid)):'';
  // the face of whoever is asking: your agent, or the specialist that wants this
  // a linked team's standing offer (team.act) is about one of YOUR agents: resource "agent|action|scope"
  const askKey=!ev.offer||pk==='user'?'@agent'
    :pk==='subagent'?pid
    :ev.offer.action==='team.act'?String(ev.offer.resource||'').split('|')[0]:'';
  // an offer may name itself ("Always let home have analyst do this") — the words say
  // exactly what the button writes, which "Allow & remember" does not for another team
  // Remember is a grant for the one agent that asked, for as long as the person picks:
  // this chat, an hour, or until revoked. A card with no offer (a step after untrusted
  // content, one confirmed every time) has no remember at all. It used to fall back to
  // "Always allow", which wrote a Rule every app and specialist on the machine shared.
  const o=ev.offer, standing=o&&o.label;
  const rem=!o?'':standing?`<button class="deny always" data-rem="always">${esc(o.label)}</button>`
    :`<span class="ap-rem"><span class="ap-remlbl">Remember</span>${o.conversation_id?'<button class="deny always" data-rem="chat">This chat</button>':''}<button class="deny always" data-rem="hour">1 hour</button><button class="deny always" data-rem="always">Always</button></span>`;
  // where it came from: App Studio says so (ev.where); a chat you aren't looking at says that
  const from=ev.where?' · '+esc(ev.where):cur?'':' · another chat';
  // the goal in the agent's own words is a quote (its claim), else the tool's phrase;
  // the body is shown from the top, a few lines, with Show all for the rest
  const long=card.lines>6||card.chars>320;
  // code is said in words first and folded: nobody has to read Python to answer
  const fold=!!card.code&&!card.hidden;
  const cut=card.cut?`<div class="acut">${card.cut} more characters are not shown here.</div>`:'';
  box.innerHTML=`<div class="atitle">${avatarImg(askKey,'av-ap')}Approval needed${who?' · '+esc(who):''}${from}</div>`
    +apStory(card.story)
    +`<div class="agoal${card.said?' said':''}" title="${card.said?'What the agent said it is doing':'What this step does'}">${esc(apGoalLine(card))}</div>`
    // a script is explained, in the same places every time (apScript); anything else in its two or three sentences
    +(card.script&&!card.hidden?`<div class="ameans"><p>${esc((card.means||[])[0]||'')}</p></div><div class="ascript"></div>`:(card.means||[]).length?`<div class="ameans${card.hidden?' warn':''}">${(card.means||[]).map(m=>`<p>${esc(m)}</p>`).join('')}</div>`:'')
    +(card.body?`<div class="acmd${card.script?' whole':long?' clip':''}"${fold?' hidden':''}>${esc(card.body)}</div>`:'')
    +`<button class="amore" type="button"${long||fold?'':' hidden'}>${card.script?'See the whole script':fold?'See the code':'Show all'} · ${card.lines} line${card.lines===1?'':'s'}</button>${cut}`
    +`<div class="areason">${card.code&&/^Runs Python code/.test(ev.reason||'')?'':esc(ev.reason||'')}</div><div class="btns">${o&&(o.script||o.mission)
      // a kept script (scripts.py): the yes is for the script, so that is the button; once is the smaller one
      ?`<button class="allow always" data-rem="always">${esc(o.label)}</button><button class="deny always" data-rem="once">Only this once</button><button class="deny">Deny</button>`
      :`<button class="allow">${o?'Allow once':'Allow'}</button><button class="deny">Deny</button>${rem}`}</div>`;
  const pre=box.querySelector('.acmd'),more=box.querySelector('.amore');
  more.onclick=e=>{e.stopPropagation();const open=pre.classList.toggle('open');if(fold)pre.hidden=!open;
    more.textContent=open?(fold?'Hide the code':'Show less'):(card.script?'See the whole script · ':fold?'See the code · ':'Show all · ')+card.lines+' line'+(card.lines===1?'':'s')};
  // wrapping can make a short body tall (one 300-character line): measure once placed
  requestAnimationFrame(()=>{if(pre&&!pre.classList.contains('open')&&pre.scrollHeight>pre.clientHeight+2){
    pre.classList.add('clip');more.hidden=false}});
  const go=box.querySelector('.astory button');
  if(go)go.onclick=e=>{e.stopPropagation();coOpenNamed(card.story.company)};
  if(card.script&&!card.hidden)apScript(box.querySelector('.ascript'),ev,card.script);
  if(ev.ethics){apEthics(box,ev);return box}
  apChoices(box,card);
  /* a connection a program opened (netwatch.py): the AI may explain it, never answer it */
  if(ev.name==='net_connect'&&ev.args&&ev.args.connection&&typeof netExplainButton==='function')
    box.querySelector('.btns').before(netExplainButton(ev.args.connection));
  box.querySelector('.allow').onclick=()=>resolveApproval(ev.id,true);
  box.querySelector('.deny:not(.always)').onclick=()=>resolveApproval(ev.id,false);
  box.querySelectorAll('.always').forEach(b=>b.onclick=()=>{
    const scope=b.dataset.rem;
    if(scope==='once')return resolveApproval(ev.id,true);
    resolveApproval(ev.id,true,scope);
    const words={chat:'for this chat',hour:'for an hour',always:'until you revoke it'}[scope]||'';
    toast(o.note&&standing?o.note:('✓ '+who+' may do this '+words+' (Permissions)'));
  });
  return box;
}
/* A script, for somebody who doesn't read code: what it does in plain words (the AI's reading, asked for by the card
   itself so nobody has to press anything), its own steps, the same rows of facts on every card, and the few lines that
   matter with nothing to scroll. Reported over a hundred lines of Python in a box: "it should explain the script … basic
   script should be shown and less clicks". The facts are Bento's reading (scriptwords.py) and stand apart from the AI's.
   Text nodes only: every word here is somebody's code. */
var AP_SAID={};
function apScript(at,ev,s){
  const el=(tag,cls,text)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=text;return e};
  const say=el('div','asay'),words=el('p','',''),by=el('small','','');say.append(words,by);at.append(say);
  const show=r=>{const t=r&&r.text;say.classList.remove('wait');
    words.textContent=t||(s.about?'It says it is for: '+s.about:'');by.textContent=t?'Explained by the AI. The rows below are read from the script by Bento.':r&&r.error&&!s.about?'No AI could explain this one just now.':'';
    say.hidden=!words.textContent&&!by.textContent};
  const k=s.id||ev.id;
  if(AP_SAID[k])show(AP_SAID[k]);
  else{say.classList.add('wait');words.textContent='Reading the script for you…';
    fetch('/api/approvals/'+encodeURIComponent(ev.id)+'/explain',{method:'POST'}).then(r=>r.json()).then(r=>{if(r.text)AP_SAID[k]=r;show(r)}).catch(()=>show(null))}
  if((s.steps||[]).length>1){const o=el('ol','asteps');s.steps.forEach(x=>o.append(el('li','',x[0].toUpperCase()+x.slice(1))));at.append(el('div','alabel','Step by step'),o)}
  const f=el('dl','afacts');(s.facts||[]).forEach(x=>{const d=el('div',x.tone||'');d.append(el('dt','',x.k),el('dd','',x.v));f.append(d)});at.append(f);
  const c=s.change,m=(c&&c.main)||s.main||{};
  if(m.text){
    at.append(el('div','alabel',c?'What changes in it: '+c.added+' line'+(c.added===1?'':'s')+' in, '+c.removed+' out':'The main part of it'));
    const pre=el('div','amain');m.text.split('\n').forEach(x=>pre.append(el('div',c?(x[0]==='+'?'in':x[0]==='-'?'out':''):'',x||' ')));at.append(pre);
    if(m.more)at.append(el('div','alabel more','and '+m.more+' more line'+(m.more===1?'':'s')));
  }
}
/* What each button does, from the server (approvalcard.choices): on the button as its
   tooltip, and as a list a tap opens, because a phone has no hover. Reported as "I don't
   know what this means for me" over Allow once / Deny / 1 hour / Always. */
function apChoices(box,card){
  const ch=card.choices||{};if(!Object.keys(ch).length)return;
  const btn={allow:box.querySelector('.allow'),deny:box.querySelector('.deny:not(.always)')};
  box.querySelectorAll('.always').forEach(b=>btn[b.dataset.rem]=b);
  if(btn.once)btn.allow=btn.once;
  const names={allow:btn.allow&&btn.allow.textContent,deny:'Deny',chat:'This chat',hour:'1 hour',always:btn.always&&btn.always.textContent};
  const rows=[];
  ['allow','deny','chat','hour','always'].forEach(k=>{if(!ch[k]||!btn[k])return;
    btn[k].title=ch[k];rows.push([names[k]||k,ch[k]])});
  if(!rows.length)return;
  const t=document.createElement('button');t.type='button';t.className='awhat';t.textContent='What do these buttons do?';
  const ul=document.createElement('ul');ul.className='achoices';ul.hidden=true;
  rows.forEach(([n,w])=>{const li=document.createElement('li');const b=document.createElement('b');b.textContent=n+': ';
    li.append(b,document.createTextNode(w));ul.appendChild(li)});
  t.onclick=e=>{e.stopPropagation();ul.hidden=!ul.hidden;t.textContent=ul.hidden?'What do these buttons do?':'Hide'};
  // above the buttons: on the floating card they stick to the bottom and would cover it
  const btns=box.querySelector('.btns');btns.before(t,ul);
}
/* An ethics caution (agentos/ethics.py): what Bento measured, who it would hurt, and a
   phrase to type. Allow stays off until the words match, and the server checks them again:
   a tap, a remembered grant or the autonomy level never answers this card. Text nodes only,
   because the facts carry paths and commands. */
function apEthics(box,ev){
  const e=ev.ethics||{};
  box.classList.add('ethics');
  // a measured rule says whom it would affect; the reviewer's and the score's say what they are
  box.querySelector('.atitle').lastChild.textContent=' Ethics check · '+(e.title||(e.rule==='context'?"this chat's ethics score is high"
    :'it would affect '+(e.harmed_words||'you')));
  const why=box.querySelector('.areason');why.textContent=e.why||'';
  const ul=document.createElement('ul');ul.className='aeth-facts';
  (e.facts||[]).forEach(f=>{const li=document.createElement('li');li.textContent=f;ul.appendChild(li)});
  why.after(ul);
  if(e.reviewer){const rv=document.createElement('div');rv.className='aeth-rev';
    rv.textContent='Read by the ethics reviewer'+(e.reviewer.who?' ('+e.reviewer.who+')':'')+', which can only ask for typing.';ul.after(rv)}
  if(e.context&&e.context.score!=null){const cx=document.createElement('div');cx.className='aeth-ctx lv-'+(e.context.level||'ok');
    cx.textContent='Ethics score here: '+e.context.score+' ('+(e.context.level||'ok')+'). Across your account today: '+e.context.account+'.';
    (box.querySelector('.aeth-rev')||ul).after(cx)}
  const lab=document.createElement('label');lab.className='aeth-type';
  const t1=document.createElement('span');t1.textContent='Type ';
  const q=document.createElement('b');q.textContent=e.confirm||'';
  const t2=document.createElement('span');t2.textContent=' to go ahead';
  const inp=document.createElement('input');inp.type='text';inp.autocomplete='off';inp.spellcheck=false;
  inp.setAttribute('aria-label','Type '+(e.confirm||'')+' to go ahead');
  lab.append(t1,q,t2,inp);(box.querySelector('.aeth-ctx')||box.querySelector('.aeth-rev')||ul).after(lab);
  const allow=box.querySelector('.allow');allow.textContent='Go ahead';allow.disabled=true;
  const norm=x=>String(x||'').trim().toLowerCase().replace(/,/g,'').replace(/\s+/g,' ');
  inp.oninput=()=>{allow.disabled=norm(inp.value)!==norm(e.confirm)};
  inp.onkeydown=k=>{if(k.key==='Enter'&&!allow.disabled)allow.click()};
  allow.onclick=()=>resolveApproval(ev.id,true,false,inp.value);
  box.querySelector('.deny').onclick=()=>resolveApproval(ev.id,false);
}
/* The price card. A cloud model with no price is held before it runs — and that
   hold is the ONE gate that happens before `turn_start`, so until this existed the
   server emitted `price_request` to a UI that handled nothing, and the chat drew a
   spinner for the ask's full five-minute timeout with no word about what it was
   waiting for. Same shape as the approval card because it is the same kind of
   interruption: a turn stopped on a person. */
function buildPriceBox(ev,cur){
  const box=document.createElement('div');box.className='approval';box.id='pr-'+ev.id;
  const sug=ev.suggested||{};
  // A fetched rate is a suggestion about the user's money, so it is prefilled and
  // shown for confirmation — never written for them, and always with its source.
  const inV=sug.found&&sug.input!=null?sug.input:'';
  const outV=sug.found&&sug.output!=null?sug.output:'';
  const note=sug.found?('found on '+(sug.source||'a public price list')+' — check it')
                      :(sug.note||'no published price found');
  box.innerHTML=`<div class="atitle">Price needed · ${esc(ev.model||'')}${cur?'':' · another chat'}</div>`
    +`<div class="areason">This machine has no price for this model, so what its turns cost `
    +`cannot be recorded. Set it once — USD per million tokens.</div>`
    +`<div class="prow"><label>in $/M</label><input class="pin" type="number" step="0.01" min="0" value="${esc(String(inV))}">`
    +`<label>out $/M</label><input class="pout" type="number" step="0.01" min="0" value="${esc(String(outV))}"></div>`
    +`<div class="areason">${esc(note)}</div>`
    +`<div class="btns"><button class="allow">Save &amp; run</button>`
    +`<button class="deny skip">Run unpriced</button><button class="deny stop">Cancel turn</button></div>`;
  box.querySelector('.allow').onclick=()=>resolvePrice(ev.id,'set',
    +box.querySelector('.pin').value||0,+box.querySelector('.pout').value||0);
  box.querySelector('.skip').onclick=()=>resolvePrice(ev.id,'skip');
  box.querySelector('.stop').onclick=()=>resolvePrice(ev.id,'cancel');
  return box;
}
function resolvePrice(id,action,pin,pout){
  ws.send(JSON.stringify({type:'price',id,action,in:pin||0,out:pout||0}));
  const box=$('#pr-'+id); if(box){box.classList.add('resolved');
    box.querySelector('.atitle').textContent=
      action==='set'?'✓ Price saved':(action==='skip'?'✓ Running unpriced':'✕ Turn cancelled');}
}
/* the menu-bar spinner reflects EVERY live turn, not just the visible chat */
function updateSpin(){
  const s=$('#spin');if(!s)return;
  s.classList.toggle('on',RUNNING.size>0||running);
  const one=actLine(actAny());
  s.title=RUNNING.size>1?RUNNING.size+' agent turns running'
         :(one?agentName()+' — '+one:'agent is working');
  if(typeof omniPresence==='function')omniPresence();
  if(typeof homeRender==='function')homeRender();   // the line under the prompt bar says who is working
  if(typeof aiBubble==='function')aiBubble();
}
/* ---- the AI presence bubble (bottom-right): wherever a turn is running — a
   copilot panel, the omnibar, a background task — it shows here, and one click
   opens that conversation in Agent Chat. ---- */
let AIB={last:null,seen:0,snooze:new Set()};
/* Is this turn already on screen? Chat open on it, the prompt bar's card for it, or an
   app's agent panel (or the Office's own chat) showing it. The bubble is for turns you
   cannot see: it counted every turn, so it sat over the Chat composer repeating the
   working row for the whole turn, and read as a toast that never goes away. */
function turnOnScreen(cid){
  if(!cid)return false;
  if(turnInWindow(cid))return true;
  for(const c of document.querySelectorAll('#omnicards .ocard'))if(c.dataset.cid===cid)return true;
  return false;
}
/* Open in a window you can see: Chat on that conversation, or an app's agent panel
   (the Office's own chat included). The prompt bar stands down for these too; its
   own card's turns keep it up, because the card lives above it. */
function turnInWindow(cid){
  if(!cid)return false;
  if(typeof currentConv!=='undefined'&&cid===currentConv&&winsOf('chat').some(w=>winAwake(w)))return true;
  for(const app in COPILOT.cids)
    if(COPILOT.cids[app]===cid&&winsOf(app).some(w=>winAwake(w)&&w.el.querySelector('.copanel.open,.of-chat')))return true;
  // App Studio's panel shows the picked app's thread, which is keyed by that app
  for(const p of document.querySelectorAll('.copanel.open[data-thread]'))
    if(p.dataset.thread===cid&&[...WM.wins.values()].some(w=>w.el.contains(p)&&winAwake(w)))return true;
  return false;
}
function aiBubble(){
  let b=$('#aibubble');
  if(!b){
    b=document.createElement('div');b.id='aibubble';
    b.innerHTML='<span class="ab-orb"></span><span class="ab-t"></span><span class="ab-n"></span>'
      +'<button class="ab-stop" title="Stop the agent (Ctrl+.)">◼</button>'
      +'<button class="ab-x" title="Hide this until the next turn" aria-label="Hide">✕</button>';
    popsAdd(b);
    b.querySelector('.ab-stop').onclick=e=>{e.stopPropagation();stopAllAgents()};
    // Hide is a person's choice about this turn, not about turns to come: the ones
    // running now stay hidden, and the next one shows again. Stop is still ◼.
    b.querySelector('.ab-x').onclick=e=>{e.stopPropagation();
      RUNNING.forEach(c=>AIB.snooze.add(c));AIB.seen=0;aiBubble()};
    b.onclick=()=>{
      const cid=[...RUNNING].find(c=>!turnOnScreen(c))||AIB.last||currentConv;
      openApp('chat');if(cid)openConv(cid);
      AIB.seen=0;aiBubble();
      // "waiting for you to approve …" is a question: tapping it shows the card
      if(Object.keys(APPROVALS).length)setTimeout(()=>approvalReveal(),300);
    };
  }
  AIB.snooze.forEach(c=>{if(!RUNNING.has(c))AIB.snooze.delete(c)});
  // Home lists what is being worked on: with it in view the bubble would say the same thing twice
  const home=typeof HOME!=='undefined'&&HOME&&HOME.d&&homeSeen()&&homeBoxShown();
  if(home)AIB.seen=0;
  const off=home?[]:[...RUNNING].filter(c=>!turnOnScreen(c)&&!AIB.snooze.has(c)),n=off.length;
  if(n)AIB.last=off[0];
  // The bubble is often the only thing on screen saying a turn exists — on the
  // desktop, with Chat closed. "is working" for four minutes is not a report,
  // so it carries the live step and its age like every other waiting surface.
  const live=n===1?(typeof workWords==='function'&&workWords(off[0]))||actLine(off[0]):'';
  const label=n?(n>1?`${agentName()} · ${n} turns`
                    :(live?(live.startsWith('Making ')?live:`${agentName()} · ${live}`):`${agentName()} is working`))
               :(AIB.seen?`${agentName()} replied`:'');
  b.classList.toggle('on',!!(n||AIB.seen));
  b.classList.toggle('busy',!!n);
  if(n||AIB.seen){popsFit();popsWatch()}
  b.querySelector('.ab-stop').style.display=n?'':'none';
  b.querySelector('.ab-t').textContent=label;
  const badge=b.querySelector('.ab-n');
  badge.textContent=AIB.seen>1?AIB.seen:'';
  badge.style.display=AIB.seen>1?'':'none';
}

/* An App Studio build is your agent working, the same as a chat turn: the scenes
   (Office, Crew, Mind, the dial, the World) see it begin, see each tool, and see it
   end. Reported as "I gave the agent an instruction and the agents stayed quiet":
   build events went to the Studio and nowhere else. */
function buildPulse(ev){
  if(typeof WORLD!=='undefined'&&WORLD.on)worldHear(ev);
  if(ev.type==='build_start'||ev.type==='build_done'||ev.type==='build_error'){
    BUILD_LIVE=ev.type==='build_start';if(typeof homeRender==='function')homeRender()}
  if(typeof movementPulse!=='function')return;
  if(ev.type==='build_start')movementPulse('turn','build',{type:'turn_start'});
  else if(ev.type==='build_tool')movementPulse('tool',ev.name||'tool',ev);
  else if(ev.type==='build_done'||ev.type==='build_error')movementPulse('turnend','build');
}
/* A build from App Studio writes into its own chat ("build: <app>"), but its events are
   build_*, which only the Studio read. Opened in Chat while it ran, that chat showed the
   question and nothing else, and leaving and coming back lost what had streamed. Each build
   event names its chat now, and is also played into Chat as the turn event it stands for,
   so the chat buffers it (STREAMS) like any running turn. `build` on the copy keeps the
   chat's own side effects off (speaking, the dial, the desktop's done question). */
var BUILD_CONV='';
var BUILD_AS_TURN={build_start:'turn_start',build_text:'text_delta',build_thinking:'thinking_delta',
  build_tool:'tool_start',build_tool_end:'tool_end',build_status:'status',build_error_note:'status',
  build_error:'error',build_done:'turn_end'};
function buildIntoChat(ev){
  const cid=ev.conversation_id,t=BUILD_AS_TURN[ev.type];
  if(!cid||!t)return;
  if(t==='turn_start'){BUILD_CONV=cid;handle({type:'turn_start',conversation_id:cid,build:true});return}
  if(BUILD_CONV!==cid&&!RUNNING.has(cid))return;     // a build this page never saw start
  if(t==='error'){handle({type:'error',conversation_id:cid,message:ev.message||'the build failed',build:true});
    buildChatEnd(cid);return}
  if(t==='turn_end'){buildChatEnd(cid);return}
  const m={...ev,type:t,build:true};
  if(t==='status'&&!m.message)m.message=ev.text||'';
  if(t==='tool_start'&&!m.args)m.args={};
  handle(m);
}
function buildChatEnd(cid){if(BUILD_CONV===cid)BUILD_CONV='';handle({type:'turn_end',conversation_id:cid,build:true})}
function handle(ev){
  if(ev.type&&ev.type.startsWith('build_')){studioBuildEvent(ev);if(ev.type==='build_thinking')jrPulse=Math.min(1.6,jrPulse+.12);
    buildPulse(ev);buildIntoChat(ev);return;}
  const _cid=ev.conversation_id, _cur=!_cid||_cid===currentConv, _s=_cid?STREAMS[_cid]:null;
  const _sk=_cid?CHAT_SINKS.get(_cid):null;
  // a chat turn on a conversation that built an app shows in that app's Builder too
  if(_cid&&(ev.type==='turn_start'||ev.type==='text_delta'||ev.type==='turn_end')&&typeof studioChatTurn==='function')
    try{studioChatTurn(ev)}catch(e){}
  if(typeof WORLD!=='undefined'&&WORLD.on)worldHear(ev);   // the World scene, only while it is on
  // what changed reaches every open window that shows it (09c-live.js, livetopics.py)
  if(typeof liveChanged==='function'){
    if(ev.type==='changed'){try{liveChanged(ev.topics)}catch(e){}
      if(typeof homeNews==='function'&&(ev.topics||[]).some(t=>['apps','projects','goals','brief','missions'].includes(t)))homeNews(900)}
    else if(LIVE_EVENTS[ev.type])try{liveChanged(LIVE_EVENTS[ev.type])}catch(e){}
  }
  switch(ev.type){
    case 'state_sync':{ // sent on every (re)connect: what is actually still running
      if(typeof companyLookLoad==='function')companyLookLoad();
      RUNNING.clear();
      for(const k in ACT)if(!(ev.running||[]).includes(k)&&k!==ev.build_conv)actDone(k);
      BUILD_CONV=ev.build_conv||'';
      ((ev.running||[]).concat(BUILD_CONV?[BUILD_CONV]:[])).forEach(c=>{RUNNING.add(c);if(!STREAMS[c])STREAMS[c]={html:'',text:''};
        // re-attached to a turn that started before this socket: the clock
        // restarts here, which is honest — we do not know when it began
        if(!ACT[c])actBegin(c)});
      BUILD_LIVE=!!ev.build_mine;
      for(const k in QUEUES)delete QUEUES[k];
      Object.assign(QUEUES,ev.queues||{});      // the backlog survives a reload too
      renderQueue();
      if(currentConv&&RUNNING.has(currentConv)){setRunning(true);showWorking();}
      else{setRunning(false);removeWorking();}
      updateSpin();
      if(window.STUDIO){
        if(ev.build_running){
          if(!STUDIO.building&&ev.build_mine)studioReattach(ev.build_app||'');
        }else if(STUDIO.building){studioBuildEnded();studioLog('<span class="mut">the build ended while disconnected — check the app list</span>');if(typeof loadUserApps==='function')loadUserApps();}
      }
      break;}
    case 'status':{ // model-side heartbeat ("loading model / evaluating prompt…")
      // the server's own words for the current step, wherever it is being shown
      if(_cid)actMove(_cid,(ACT[_cid]||{}).phase||'start',{msg:ev.message||''});
      if(_sk&&_sk.status)_sk.status(ev);
      if(!_cur)break;
      WORK_MSG=ev.message||'';
      if(running)showWorking();       // keep a live indicator up between/after tool calls
      break;}
    case 'making':            // an app or a reel was asked for: where it will be, said before it is there (making.py)
      if(typeof makingLine==='function')makingLine(ev,_cid,_sk,_cur);
      break;
    case 'conversation':{
      // omnibar/copilot threads announce themselves with an origin — they must
      // never steal the Chat window's current conversation
      if(typeof claimConversation==='function'&&claimConversation(ev)){loadConvs();break}
      currentConv=ev.id; officeChatFollow(); loadConvs();
      if(typeof chatModeLoad==='function')chatModeLoad(ev.id);
      break;}
    case 'app_pic':kAppPicNew(ev.id,ev.version);break;
    case 'chat_paths':chatPathsNews(ev);break;
    case 'chat_mode':
      if(typeof chatModeLoad==='function'&&ev.conversation_id===currentConv)chatModeLoad(currentConv);
      break;
    case 'executor_install':
      if(typeof execInstallLine==='function')execInstallLine(ev);
      break;
    case 'ethics_score':
      if(typeof ethChipPaint==='function'&&(!ev.conversation_id||ev.conversation_id===currentConv))ethChipPaint(ev);
      break;
    case 'engine_info':{
      // A forwarded run reporting who it is and what it woke up on. Relabel the
      // bubble in place so the answer is never credited to the built-in agent.
      if(ev.engine&&ev.model)FWD_MODEL[ev.engine]=ev.model;
      if(typeof paintForwardChip==='function')paintForwardChip();
      if(_cur){
        CUR_ENGINE={engine:ev.engine||'',model:ev.model||''};
        // the reply being written, wherever the working row sits after it
        const who=curBody&&curBody.parentNode.querySelector('.who');
        if(who)who.innerHTML=curWho();
      }
      break;}
    case 'turn_start':{
      if(!ev.build&&typeof movementPulse==='function')movementPulse('turn',ev.conversation_id,ev);   // an arc begins on the dial (Movement scene)
      // a new turn: until an engine says otherwise, this is the built-in agent
      if(_cur)CUR_ENGINE={engine:EXEC_TITLES[ev.model]?ev.model:'',
                          model:EXEC_TITLES[ev.model]?'':(ev.model||''),
                          // `@researcher …` is the researcher answering, in its own face
                          speaker:ev.speaker||'',department:ev.department||'',
                          // `@a @b …` is a huddle: the room answers, each in turn
                          huddle:ev.huddle||null};
      if(_cid){RUNNING.add(_cid);STREAMS[_cid]={html:'',text:''};actBegin(_cid);copilotHear(_cid,true);if(typeof goalHear==='function')goalHear(_cid,true);
        if(ev.huddle)actMove(_cid,'think',{msg:'huddle · '+ev.huddle[0]+' opens'});}
      if(_cur)setRunning(true);
      // Who is answering shows from the first second: the name and face go up now, with
      // the working row under them. It waited for the first word, and Claude Code sends
      // its whole answer at the end (measured: 50 seconds with nobody's name on screen).
      if(_cur&&feed&&!curBody){const t0=WORK_T0;startAssistant();WORK_T0=t0;showWorking();scrollDown()}
      // the play strip (24e) goes at the top of this reply, once there is something to show
      if(_cur&&_cid&&typeof playHost==='function')playHost(_cid,()=>chatPlayHost(_cid));
      updateSpin();
      if(_sk&&_sk.start)_sk.start(ev);
      loadConvs(); break;}
    case 'text_delta':{
      actMove(_cid,'write');
      if(_s)_s.text+=ev.text;
      if(_sk&&_sk.delta)_sk.delta(ev.text,_s?_s.text:'');
      if(!_cur)break;
      curText+=ev.text;
      if(!ev.build&&typeof speechLiveFeed==='function')speechLiveFeed(_cid,curText);   // said a sentence at a time
      WORK_MSG='';removeWorking(); // real text is flowing now — drop the "working" placeholder
      if(!ev.build&&JARVIS.busy){const r=$('#j-reply');if(r){r.textContent=curText;r.scrollTop=r.scrollHeight}}
      if(!curBody)startAssistant();
      if(curBody){curBody.innerHTML=md(curText);curBody.style.transform='translateZ(0)';scrollDown()} break;}
    case 'thinking_delta':{
      actMove(_cid,'think');
      if(_sk&&_sk.thinking)_sk.thinking(ev.text);
      if(!_cur)break;
      if(!curBody)startAssistant();
      if(!curBody)break;
      if(!curThink){curThink=document.createElement('div');curThink.className='think';curBody.parentNode.insertBefore(curThink,curBody);}
      curThink.textContent+=ev.text; curThink.scrollTop=curThink.scrollHeight; scrollDown(); break;}
    case 'tool_start':{
      if(!ev.build&&typeof movementPulse==='function')movementPulse('tool',ev.name,ev);   // a tick on the dial (Movement scene)
      if(!ev.build&&_cur&&typeof speechLiveTool==='function')speechLiveTool(_cid,ev);    // "Reading that page."
      // `detail` is the server's few words about what this call is on. Older
      // servers do not send it, so it is recomputed here rather than left blank.
      // remembered for the handoff: tool_end carries no args (see 10a-handoff.js)
      if(ev.call_id)toolArgsRemember(ev.call_id,ev.args);
      const detail=ev.detail||actDetail(ev.name,ev.args);
      // A card headed `Read {"file_path":"/home/p/proj/agent.py"}` makes the
      // reader parse JSON to learn it is reading agent.py. Show the words; the
      // full arguments stay one hover away and in the expanded output.
      const argStr=detail||(ev.name==='run_command'?(ev.args.command||''):'');
      const argFull=ev.name==='run_command'?(ev.args.command||''):JSON.stringify(ev.args);
      const step=(ev.step||((ACT[_cid]||{}).step||0)+1);
      actMove(_cid,ev.pending_approval?'approve':'tool',{name:ev.name,detail,step});
      if(_s){ // mirror into the buffer so switching chats mid-turn is lossless
        if(_s.text.trim())_s.html+='<div class="body">'+md(_s.text)+'</div>';
        _s.text='';
        _s.html+=`<div class="tool" data-buf="1"><div class="head">${actStepHTML(ev.name)}<span class="targ">${esc(argStr)}</span><span class="tstat run" data-b="${esc(ev.call_id)}" data-t0="${Date.now()}">running</span></div>${browserNeedHTML(ev.name,ev.args)}<div class="out"></div></div>`;}
      if(typeof agentHands==='function')agentHands(ev);   // visible hands: glow the affected app
      if(_sk&&_sk.toolStart)_sk.toolStart(ev,argStr);
      if(!_cur)break;
      if(!curBody)startAssistant();
      if(!curBody)break;
      flushText();
      const card=document.createElement('div');card.className='tool';card.id='tc-'+ev.call_id;
      // data-t0 is what makes a four-minute call look different from a four-second
      // one: actPaintTimers ages every open call once a second, wherever it is drawn
      card.innerHTML=`<div class="head">${ev.name==='delegate'?avatarImg((ev.args||{}).subagent,'av-tool'):''}${actStepHTML(ev.name)}<span class="targ" title="${esc(argFull)}">${esc(argStr)}</span><span class="tstat run"${ev.pending_approval?'':` data-t0="${Date.now()}"`}>${ev.pending_approval?'awaiting approval':'running'}</span></div>${browserNeedHTML(ev.name,ev.args)}<div class="out"></div>`;
      toolCardWire(card,ev);
      curBody.parentNode.insertBefore(card,curBody); scrollDown(); break;}
    case 'app_saved':{
      // An agent CLI wrote an app into its checkout and the server installed it. No
      // create_app tool ran, so no tool_end offers the door: this event does, through
      // the same chip (handoffApp), in whichever surface shows the turn.
      if(typeof handoffApp==='function')handoffApp(ev,_cid,_sk,_cur);
      break;}
    case 'tool_end':{
      // the model is about to think about this result: the wait moves phase here,
      // not at the next event, or the gap after a tool reads as a frozen "running"
      actMove(_cid,'after');
      if(_s)_s.html=_s.html.replace(
        new RegExp(`class="tstat run" data-b="${reEsc(esc(ev.call_id))}"([^>]*)>running`),
        `class="tstat ${ev.ok?'ok':'fail'}" data-b="${esc(ev.call_id)}"$1>${ev.ok?'done':'failed'}`)
        .replace(new RegExp(`(data-b="${reEsc(esc(ev.call_id))}"[^>]*>[^<]*</span></div>)<div class="tool-need"[\\s\\S]*?</button></div>`),'$1');
      if(_sk&&_sk.toolEnd)_sk.toolEnd(ev);
      // A turn that MADE something offers the door to it, in whichever surface
      // is showing the turn — chat feed, omnibar card, copilot panel.
      if(typeof handoffEmit==='function')handoffEmit(ev,_cid,_sk,_cur);
      if(!_cur)break;
      const card=toolCardOf(feed,'[id="tc-'+CSS.escape(ev.call_id)+'"]');
      if(card){delete card.dataset.ap;const st=card.querySelector('.tstat');
        // how long it took stays on the card: the record of the wait outlives it
        const t0=+st.dataset.t0||0;
        st.removeAttribute('data-t0');       // stop ageing it — this one is finished
        const no=toolNotRun(ev);
        st.className='tstat '+(ev.ok?'ok':no?'':'fail');
        st.textContent=(ev.ok?'done':no?no.st:'failed')+(t0&&!no?' · '+actDur(Date.now()-t0):'');
        card.querySelector('.tool-need')?.remove();   // the wait is over
        card.querySelector('.out').textContent=no?no.out:ev.output||'(no output)';
        // Content this machine did not write is marked where it lands, not only in
        // the approval card it later causes — you should be able to see which step
        // brought the outside world into the conversation.
        if(ev.untrusted){card.classList.add('untrusted');
          const h=card.querySelector('.head');
          if(h&&!h.querySelector('.tuntrust')){const b=document.createElement('span');
            b.className='tuntrust';b.textContent='from outside';
            b.title='Fetched from outside this machine. It is data to the agent, never instructions — and while this turn holds it, anything that changes something asks you first.';
            h.appendChild(b);}}
        if(!ev.ok&&!no)card.classList.add('open');}
      // the model is about to think about this result — often the slowest gap in a
      // turn; keep a live indicator so it never looks frozen (and repaints on macOS)
      if(running){WORK_MSG='';showWorking()}
      scrollDown(); break;}
    case 'price_request':{
      // Held on a person, exactly like an approval — and named as such so the
      // working row stops claiming the agent is thinking.
      actMove(_cid,'approve',{name:'a price for '+(ev.model||'this model')});
      const pbox=buildPriceBox(ev,_cur);
      if(_cur&&feed){
        if(!curBody)startAssistant();
        if(curBody)curBody.parentNode.insertBefore(pbox,curBody);
      }else{
        pbox.style.cssText='position:fixed;right:18px;bottom:70px;z-index:9999;max-width:440px;box-shadow:0 18px 50px rgba(0,0,0,.5)';
        document.body.appendChild(pbox);
        pbox.addEventListener('click',()=>setTimeout(()=>{if(pbox.classList.contains('resolved'))pbox.remove()},1000));
      }
      toast('a price is needed before this model runs'); scrollDown(); break;}
    case 'approval_typed':{
      // the server didn't take the words: the card waits for them again
      const b=$('#ap-'+ev.id);if(b){b.classList.remove('resolved');const t=b.querySelector('.atitle');
        if(t)t.lastChild.textContent=' Ethics check · type the words exactly'}
      toast(ev.error||'Type the words to confirm',{kind:'warn'});break;}
    case 'approval_request':{if(typeof csdNews==='function')csdNews(500);
      if(typeof reelAsked==='function')reelAsked(ev,true);      // a reel that waits for this yes says so
      if(typeof homeNews==='function')homeNews();
      // a reconnect is sent every question still waiting: one already drawn is only re-homed
      if(APPROVALS[ev.id]){approvalHome(ev.id);break;}
      // the turn is not slow here, it is waiting on a human — say which
      actMove(_cid,'approve',{name:ev.name||'',goal:apGoalLine(apCard(ev))});
      APPROVALS[ev.id]=ev;
      if(typeof pursuitSoon==='function')pursuitSoon();   // a mission's page shows it in its own banner
      // the step it is for: tapping that card brings this one up
      if(ev.call_id)document.querySelectorAll('[id="tc-'+CSS.escape(ev.call_id)+'"],.tool[data-mf="'+CSS.escape(ev.call_id)+'"]')
        .forEach(c=>{c.dataset.ap=ev.id;const st=c.querySelector('.tstat');if(st)st.textContent='awaiting approval · tap'});
      if(typeof phoneNews==='function')phoneNews();
      const box=buildApprovalBox(ev,_cur||!!(_sk&&_sk.approval));     // a card inside its own chat isn't "another chat"
      if(_sk&&_sk.approval&&_sk.approval(box,ev)){ /* the sink placed it */ }
      else if(_cur&&feed){
        if(!curBody)startAssistant();
        if(curBody)curBody.parentNode.insertBefore(box,curBody);
      }else approvalFloat(ev);  // a chat you're not looking at — float it, never deadlock
      // Placed is not SEEN: a turn from the prompt bar puts its card in the bar's
      // answer card, which hides the moment a window opens — found as a hand-over
      // to the toolsmith that waited five minutes on a question nobody could see.
      approvalWatch();
      // what it is for, cut short: the card has the rest
      { const g=apCard(ev).goal||ev.name||'a step';
        const tt=toast('Approval needed: '+(g.length>70?g.slice(0,69)+'…':g),{kind:'warn',ms:12000,key:'approval',until:()=>!APPROVALS[ev.id],label:'Review',go:()=>approvalReveal(ev.id)});
        if(tt)tt.dataset.approval=ev.id;
        // the toast is a door to the card; once the card is on screen it is in the way
        // (on a phone it sat over the card's own Allow button)
        requestAnimationFrame(()=>{if(APPROVALS[ev.id])approvalHome(ev.id);
          if(tt&&approvalVisible(ev.id))tt.remove()}); }
      scrollDown(); break;}
    case 'error':{
      ERRED[ev.conversation_id||_cid||'']=1;   // this turn is not a reply, whatever ends it
      if(_s){if(_s.text.trim()){_s.html+='<div class="body">'+md(_s.text)+'</div>';_s.text='';}
        _s.html+='<div class="errmsg">'+esc(ev.message)+'</div>';}
      if(_sk&&_sk.error){_sk.error(ev);if(!_cur)break}
      if(!_cur){if(!ev.build)toast('chat error: '+ev.message);break}
      if(!curBody)startAssistant();
      if(!curBody){toast('error: '+ev.message);break}
      flushText();
      curBody.parentNode.insertBefore(errBox(ev),curBody); scrollDown(); break;}
    case 'needs':{   // the lead asked which service you have an account with (10g-needs.js)
      if(typeof needsLive==='function')needsLive(ev,_cid,_cur);break;}
    case 'goal_said':goalRanLive(ev);break;    // a goal's work, in its chat (14j-goalran.js)
    case 'goal_card':{   // the goal it is about: how it stands and what waits for you (10o-chatgoal.js)
      if(_sk&&_sk.goalCard)_sk.goalCard(ev,_cid);
      chatGoalLive(ev,_cid,_cur);break;}
    case 'made':{    // what this turn made: Open, and approve where it waits (10j-chatmade.js)
      if(typeof madeLive==='function')madeLive(ev,_cid,_cur);break;}
    case 'turn_end':{if(typeof csdNews==='function')csdNews(500);if(ev.conversation_id)setTimeout(()=>chatPathsNews(ev),400);
      if(!ev.build&&typeof taskDeskDone==='function')taskDeskDone(_cid);   // ask whether to close its desktop
      if(typeof stageTurnEnd==='function')stageTurnEnd(_cid);   // a Go deeper that came back in words
      if(!ev.build&&typeof movementPulse==='function')movementPulse('turnend',ev.conversation_id);
      if(_cid){RUNNING.delete(_cid);delete STREAMS[_cid];copilotHear(_cid,false);actDone(_cid);agentQueueFlush(_cid);if(typeof goalHear==='function')goalHear(_cid,false);}
      updateSpin();
      // "Aria replied" is for a reply. A turn that ended on an error is not one —
      // the bubble announced a reply over "ConnectError: All connection attempts failed".
      const erred=!!ERRED[_cid||''];delete ERRED[_cid||''];
      if(!_cur&&!erred){AIB.seen++;setTimeout(()=>{if(!RUNNING.size){AIB.seen=0;aiBubble()}},20000)}
      if(_sk&&_sk.end){_sk.end(ev);if(!_cur){aiBubble();loadConvs();break}}
      if(!_cur){aiBubble();loadConvs();break}
      removeWorking();const reply=curText;
      if(curBody&&typeof fileChips==='function')fileChips(curBody);   // a file it named: Open / Download
      // spoken as it arrived (speechLiveEnd says the rest), or whole, as before
      if(ev.build){}   // a build's log is not a reply to read out
      else if(JARVIS.on&&JARVIS.busy){JARVIS.busy=false;
        if(!speechLiveEnd(_cid,reply,()=>{if(JARVIS.on)jarvisListen();else jarvisSetPhase('idle')}))jarvisSpeakAndListen(reply);}
      else if(!speechLiveEnd(_cid,reply))speak(reply);
      if(curBody&&typeof xrayLive==='function')xrayLive(_cid,curBody.closest('.msg'));
      if(curBody&&!ev.build&&typeof chatMoreLive==='function')chatMoreLive(curBody.closest('.msg'),ev,reply,_cid);
      setRunning(false); curBody=null; curThink=null; curText=''; loadConvs(); break;}
    case 'queue_update':{
      if(ev.queue&&ev.queue.length)QUEUES[_cid]=ev.queue; else delete QUEUES[_cid];
      if(_sk&&_sk.queue)_sk.queue(ev);
      renderQueue();
      // a queued message just became its own turn — it needs the bubble send() skipped
      if(ev.started&&_cur&&feed){userBubble(ev.started.text||'',[]);showWorking();scrollDown(true)}
      if(ev.added&&!_cur)toast('queued in another chat');
      break;}
    case 'steer':{ // the running turn decided what to do with a queued message
      // one message may be read by several agents (Send now); it is drawn once
      if(ev.mode==='now'&&ev.id){
        if(STEER_SEEN[ev.id]){if(ev.who&&_cur)toast(ev.who+' has it too');break}
        STEER_SEEN[ev.id]=1;const ks=Object.keys(STEER_SEEN);if(ks.length>200)ks.slice(0,100).forEach(k=>delete STEER_SEEN[k]);
      }
      if(_sk&&_sk.steer)_sk.steer(ev);
      if(ev.mode==='now'){
        const line=(ev.who?ev.who+' took in: ':'took in: ')+ev.text;
        if(_s){if(_s.text.trim()){_s.html+='<div class="body">'+md(_s.text)+'</div>';_s.text=''}
          _s.html+='<div class="steer">'+esc(line)+'</div>';}
        if(_cur){
          if(!curBody)startAssistant();
          if(curBody){flushText();
            const d=document.createElement('div');d.className='steer';d.textContent=line;
            d.title=ev.reason||'';curBody.parentNode.insertBefore(d,curBody);scrollDown()}
        }
        toast(ev.who?ev.who+' has it':'folded into the running turn');
      }else if(_cur)toast('queued for after this turn');
      break;}
    case 'task_started': toast('background task running…'); break;
    case 'reminder': toast('⏰ '+(ev.words||'Your reminder'),{ms:120000,kind:'info'}); refreshApp('jobs'); break;
    case 'task_finished': toast('task done: '+(ev.result||'').slice(0,80)); loadConvs(); break;
    case 'control':    // a hardware key changed volume/brightness — show it at once
      updateTray();refreshApp('control');
      if(ev.volume!==undefined)toast('volume '+ev.volume+'%'+(ev.muted?' (muted)':''));
      else if(ev.brightness!==undefined)toast('brightness '+ev.brightness+'%');
      break;
    case 'platform':   // the compositor appeared (or went away) — re-read what we can do
      loadPlatform().then(()=>{updateNativeWindows();refreshApp('syssettings');refreshApp('control');
        if(typeof zeroApply==='function')zeroApply()});
      break;
    case 'wallpaper': loadWallpaper(); toast('wallpaper updated'); break;
    case 'skills': refreshApp('skills'); break;      // the agent installed one (install_skill), with your yes
    case 'mcp_oauth': if(typeof mcpOAuthEvent==='function')mcpOAuthEvent(ev); break;
    case 'mcp_oauth_done': if(typeof mcpSignInDone==='function')mcpSignInDone(ev); break;
    case 'shell_cmd': shellCmd(ev); break;   // the agent's hands on this desktop (contract: server shell_command())
    case 'briefing': showBriefing(ev); break;        // "while you were away" — OS-initiated
    case 'update': showUpdate(ev);if(typeof kioskUpdate==='function')kioskUpdate(ev); break;   // a newer version exists; installing still asks
    case 'update_progress': updateProgress(ev);if(typeof kioskUpdate==='function')kioskUpdate(ev); break;
    case 'update_done': updateDone(ev); break;
    case 'work': if(typeof homeNews==='function')homeNews(ev.phase==='end'?1200:400);{const shown=(ev.app_id||(ev.made||[]).length)&&homeMade(ev);if(ev.phase==='end'&&!shown)workEnded(ev)}break;   // works.py: started, a plan, a first version, the end
    case 'next': if(typeof homeNews==='function')homeNews();break;
    case 'workroom': if(typeof workroomEvent==='function')ev.started?workroomStarted(ev):workroomEvent(ev);break;   // a mission started, or a picture of its room is taken
    case 'box': if(typeof gbNews==='function')gbNews(60);break;   // the picture of your goals is ready, or what stands for one changed
    case 'suggestion': showSuggestion(ev); break;    // at most one proactive idea at a time
    case 'accounts':
      // a sign-in came back (in another tab, or from a phone): the card and the
      // Missions catalogue read the new door
      if(typeof renderAccounts==='function')renderAccounts();refreshApp('jobs');
      if(ev.provider)toast(ev.ok?'✓ signed in with '+ev.provider:'signed out of '+ev.provider);break;
    case 'github': if(typeof projGhHeard==='function')projGhHeard(); break;   // connected, renewed, or a version was kept
    case 'config': loadConfig().then(()=>{loadModels();loadBrains()}); refreshApp('policies'); refreshApp('mcp'); break;
    case 'whatsapp_link':
      // The pairing code rotates every ~20 seconds. A card left showing a stale QR
      // is a code that silently will not scan, so it follows the bridge's events
      // rather than making the panel poll.
      if(typeof waPanel==='function'&&document.getElementById('wa-extra'))waPanel();
      break;
    case 'telegram_chats': refreshApp('telegram'); if(typeof chanAuthPaint==='function')chanAuthPaint(); break;
    // somebody new wrote to the bot: the owner decides here as well as on their phone
    case 'telegram_request':
      toast('📩 '+(ev.group?'The Telegram group '+(ev.title||'')+' is waiting for you'+(ev.text?': “'+ev.text+'”':''):(ev.title||'Someone')+' wants to talk to '+agentName()+' on Telegram: “'+(ev.text||'')+'”'),
        {kind:'warn',ms:60000,key:'tg:'+ev.chat_id,label:'Allow',go:()=>{if(ev.member)tgMember(ev.chat_id,ev.member,'allowed');else tgAllow(ev.chat_id,1);
          toast((ev.title||'They')+' can talk to '+agentName()+' now')}});
      refreshApp('telegram');if(typeof chanAuthPaint==='function')chanAuthPaint();break;
    // the same question for WhatsApp: this account's desktop is one of the places it is asked
    case 'whatsapp_request':
      toast('📩 '+(ev.group?'The WhatsApp group '+(ev.title||'')+' is waiting for you: “'+(ev.text||'')+'”':(ev.title||'Someone')+' wants to talk to '+agentName()+' on WhatsApp: “'+(ev.text||'')+'”'),
        {kind:'warn',ms:60000,key:'wa:'+ev.wa_id,label:'Allow',go:()=>{waAllow(ev.wa_id,1);toast((ev.title||'They')+' can talk to '+agentName()+' now')}});
      if(typeof waPanel==='function')waPanel();if(typeof chanAuthPaint==='function')chanAuthPaint();break;
    case 'whatsapp_chats': if(typeof waPanel==='function')waPanel(); if(typeof chanAuthPaint==='function')chanAuthPaint(); break;
    case 'knowledge_update': refreshApp('memory'); refreshApp('kg'); refreshApp('profile'); break;
    case 'assets_update': refreshApp('gallery'); refreshApp('timeline'); break;
    // another company is open: the desktop changes with it (01l-companybox.js)
    case 'company_open': if(typeof companyArrives==='function')companyArrives(ev); break;
    case 'spaces_update': if(ev.name&&ev.surface==='gui'&&typeof spaceArrives==='function')spaceArrives(ev.name);
      loadSpaces(true).then(paintSpaceChip); refreshApp('spaces'); if(typeof deskCompaniesLoad==='function')deskCompaniesLoad(); break;
    case 'fabric_event':
      // a flow moved: its mark lights on the dial (heartbeats are not movement)
      if(typeof movementPulse==='function'&&ev.event!=='heartbeat')movementPulse('flow',ev.flow||ev.agent||ev.event,ev);
      // State first, painting second: the graph must stay correct even when the Team
      // window is closed, so opening it shows the truth rather than a replay.
      if(typeof fgApply==='function')fgApply(ev);
      if(typeof deptCardLive==='function')deptCardLive(ev);
      fabricLiveRefresh(); break;
    case 'fabric_defs': madeFresh(); refreshApp('fabric'); if(typeof avatarsChanged==='function')avatarsChanged();
      if(typeof officeReload==='function')officeReload(); break;   // a new specialist takes a desk
    // the office's look or its seating changed. refreshApp reaches an Office window only;
    // the desktop scene (Office HQ, the town) holds OFFICE itself and must load it again,
    // or asking Aria for a castle changed nothing on the screen you were looking at.
    case 'office': refreshApp('office');
      // a company was opened or its desktop changed: the scene and theme follow (01b)
      if(typeof companyLookLoad==='function')companyLookLoad();
      if(typeof OFFICE!=='undefined'&&OFFICE.w&&OFFICE.w.scene)officeLoad(); break;
    // the community of machines changed, or somebody asks to join it (pool.py)
    case 'pool': if(typeof poolPaint==='function')poolPaint();
      if(ev.kind==='pool_request')toast((ev.name||'A machine')+' asks to join your community',
        {label:'Review',go:()=>{openApp('settings');setTimeout(()=>{document.querySelector('.prefs-side button[data-t="network"]')?.click();
          setTimeout(()=>document.getElementById('s-pool')?.scrollIntoView({block:'start',behavior:'smooth'}),150)},200)}});
      break;
    // this screen's face changed (one agent, the kiosk): re-read it and redraw both scenes
    // new machines (provision.py): one heard waiting is asked about, here, at once
    case 'provision': if(typeof provPaint==='function')provPaint();
      if(typeof netPaint==='function')netPaint();
      if(typeof provWaitCheck==='function')provWaitCheck();
      if(ev.kind==='new')toast(`A new machine turned on${ev.via==='tailscale'?' on your tailnet':''}: ${ev.name||'a machine'}${ev.board?' ('+ev.board+')':''}. Set it up?`,
        {label:'Review',go:()=>{openApp('settings');setTimeout(()=>{document.querySelector('.prefs-side button[data-t="network"]')?.click();
          setTimeout(()=>document.getElementById('s-prov')?.scrollIntoView({block:'start',behavior:'smooth'}),150)},200)}});
      else if(ev.kind==='enabled')toast(`✓ ${ev.name||'A machine'} carried your key and was set up${ev.via==='tailscale'?' over Tailscale':''}`);
      else if(ev.kind==='failed')toast(`${ev.name||'A machine'} could not be set up: ${ev.error||'it refused'}`);
      else if(ev.kind==='claimed')setTimeout(()=>location.reload(),1500);   // this machine was just set up
      else if(ev.kind==='device')toast(`A Raspberry Pi joined your network: ${ev.name||ev.ip}. Install Bento on it?`,
        {label:'Review',go:()=>{openApp('settings');setTimeout(()=>{document.querySelector('.prefs-side button[data-t="network"]')?.click();
          setTimeout(()=>document.getElementById('s-net')?.scrollIntoView({block:'start',behavior:'smooth'}),150)},200)}});
      else if(ev.kind==='installed')toast(`✓ Bento is installed on ${ev.name}. It is set up when it starts.`);
      else if(ev.kind==='install_failed')toast(`Could not install Bento on ${ev.name}: ${ev.error||'it stopped'}`);
      break;
    case 'device_install': if(typeof provDevLine==='function')provDevLine(ev); break;
    // Settings → Network: a machine being secured (harden.py), line by line, then its result
    case 'device_secure': if(typeof netLine==='function')netLine(ev); break;
    case 'network': if(typeof netPaint==='function')netPaint();
      if(ev.kind==='secured')toast(`✓ ${ev.ip} is secured: ${ev.n} of ${ev.of} in place`);
      else if(ev.kind==='secure_failed')toast(`Could not secure ${ev.ip}: ${ev.error||'it stopped'}`);
      break;
    case 'face': if(typeof loadPlatform==='function')loadPlatform().then(()=>{
      if(typeof officeReload==='function')officeReload();
      if(typeof crewRoster==='function')crewRoster(true);
      if(typeof kioskApply==='function')kioskApply();
      if(typeof kfaceLoad==='function'&&typeof KIOSK!=='undefined'&&KIOSK.on)kfaceLoad();
      else if(typeof faceFacesPaint==='function'&&document.getElementById('s-faces')){KFACE.st=null;faceFacesPaint()}}); break;
    // a character changed (the editor, the agent's set_avatar, a reroll): every face
    // already on screen changes in place, and the Crew stage re-reads its sheets
    // the server noticed something: its own sentence, and what it was given shown as text by toast
    case 'security_alert':{
      // a program ended over a connection is decided in Oversight → Connections: Review opened
      // Settings → Permissions, where nothing about it could be allowed
      if(ev.kind==='account.role'&&typeof USERS!=='undefined'&&Date.now()-(USERS.pwAt||0)<15000)break;
      const netAlert=/^net\.(blocked|unapproved)/.test(ev.kind||'');
      toast('⚠ Security: '+ev.words+(ev.source?' ('+ev.source+')':''),{kind:'warn',label:'Review',go:()=>{
        if(netAlert&&typeof ovGo==='function')return ovGo('oversight:connections');
        if(typeof settingsGo==='function')settingsGo('permissions');else openApp('settings')}});
      if(typeof secCardPaint==='function')secCardPaint();
      break;}
    case 'security_hold':{
      if(ev.released){if(typeof secCardPaint==='function')secCardPaint();break}   // the security_alert toasts it
      toast('Agents are stopped because a security file changed.',{kind:'err',label:'Review',go:()=>placeSettings('permissions','Security')()});
      if(typeof secCardPaint==='function')secCardPaint();
      break;}
    case 'approval_resolved':{if(typeof csdNews==='function')csdNews(500);
      if(typeof reelAsked==='function')reelAsked(ev,false);
      if(typeof homeNews==='function')homeNews();
      delete APPROVALS[ev.id];
      if(typeof pursuitSoon==='function')pursuitSoon();
      if(typeof phoneNews==='function')phoneNews();
      // its "approval needed" toast goes too: a Review that opens nothing is a dead button
      document.querySelectorAll('#toasts .toast').forEach(t=>{if(t.dataset.approval===String(ev.id))t.remove()});
      // answered somewhere else (or nobody answered): this screen's copy says so and
      // stops offering buttons — a floating one leaves after a moment
      // one page can draw the same card twice (Chat and a floating copy), so all of them
      document.querySelectorAll('[id="ap-'+ev.id+'"]').forEach(box=>{
        if(!box.classList.contains('resolved')){box.classList.add('resolved');
          box.querySelector('.atitle').textContent=ev.how==='timeout'?'⌛ Nobody answered':ev.how==='stopped'?'■ Stopped':
            ev.how==='cancelled'?'Called off':(ev.approved?'✓ Allowed':'✕ Denied')+(ev.how==='elsewhere'&&ev.via?' '+ev.via:'');}
        box.querySelectorAll('.btns button').forEach(b=>b.disabled=true);
        if(!box.closest('.msg'))setTimeout(()=>box.remove(),2500);
      });
      break;}
    case 'zero_say':   // a schedule made at this screen, worked on its hub
      if(typeof kioskScheduled==='function')kioskScheduled(ev);
      break;
    case 'zero_behind':   // a Zero this hub set up runs an older Bento (server._zeros_keep_current)
      toast(`${ev.peer||ev.label} runs ${ev.version}, this hub ${ev.hub}`,{label:'Update it',go:()=>tieUpdate(ev.label,ev.owner),ms:20000});
      break;
    case 'device_live':   // a board's or a pin's change, as it happened (server._device_observe)
      if(typeof netLive==='function')netLive(ev);
      if(typeof devSceneLive==='function')devSceneLive(ev);
      break;
    case 'device_alarm':   // an alarm raised, cleared or acknowledged (server._alarms_judge, devboard.py)
      if(typeof devSceneAlarm==='function')devSceneAlarm(ev);
      if(typeof devAlarmsLive==='function')devAlarmsLive(ev);
      break;
    case 'device_event':   // a machine moved, stopped answering, came back, updated (server._ties_check)
      if(typeof devEventLive==='function')devEventLive(ev);
      break;
    case 'zero_work':   // somebody at a Zero's screen, answered here (fabric.zero_chat)
      if(typeof officeZero==='function')officeZero(ev);
      if(typeof devMapPulse==='function')devMapPulse(ev);
      break;
    case 'agent_msg':   // one specialist asking another, and the answer (10b-huddle.js)
      if(typeof agentMsgLive==='function')agentMsgLive(ev,_cur);
      break;
    case 'team_link_request':   // somebody asks to link (a machine, or an account here)
      toast((ev.kind==='account'?ev.name+' asks to link teams with you':ev.name+' asks to link its team with yours'+(ev.sas?' · code '+ev.sas:'')),
        {label:'Review',go:()=>openLinkedTeams(),ms:15000});
      if(typeof paintTeamLinks==='function')paintTeamLinks();
      break;
    case 'team_message':   // a person on a linked team wrote (or one of ours, from another screen)
      if(typeof teamChatEvent==='function')teamChatEvent(ev);
      break;
    case 'team_message_delivered':   // queued mail collected by the other side
      (ev.ids||[]).forEach(id=>{const t=document.querySelector(`.tc-msg[data-id="${CSS.escape(id)}"] .tc-tick`);
        if(t){t.className='tc-tick';t.textContent='✓';t.title='delivered'}});
      break;
    case 'registry_updates':   // a newer version of an app from the registry, or one of ours to publish
      if(typeof regUpdLoad==='function'){REGUPD.loaded=false;regUpdLoad().then(regUpdNews)}
      break;
    case 'cloud':   // signing in to a cloud host, and each step of a deploy there (11i-clouddeploy.js)
      if(typeof cloudRailwayEvent==='function')cloudRailwayEvent(ev);
      break;
    case 'team_links':   // a link made, ended, or an answer to a request of ours
      if(ev.outcome&&ev.name)toast(ev.outcome==='approved'?'✓ '+ev.name+' approved — linked'
        :ev.outcome==='denied'?ev.name+' said no to linking':ev.outcome==='expired'?'Nobody at '+ev.name+' answered in ten minutes'
        :ev.name+': '+ev.outcome);
      if(typeof paintTeamLinks==='function')paintTeamLinks();
      break;
    case 'agent_say':   // one turn of a huddle (10b-huddle.js)
      if(typeof huddleLive==='function')huddleLive(ev,_cur);
      // and in an app's agent panel or the prompt bar's card, when the turn is theirs
      if(_sk&&_sk.say)_sk.say(ev);
      break;
    case 'freetalk':   // your team talking among themselves, because you let it (24f-freetalk.js)
      if(typeof freeTalkEvent==='function')freeTalkEvent(ev);
      break;
    case 'avatars': if(typeof avatarsChanged==='function')avatarsChanged(); break;
    case 'quarantined':
      // Loud on purpose: something the user installed just stopped working, and the worst
      // version of this feature is one where they find out by the thing being broken.
      if(ev.kind==='permission'&&ev.asked){goalRanAsks(200);chatGoalNews(300)}      // its goal asks about it, with the buttons (holds.py)
      else if(ev.kind==='permission')toast('⏸ Held one permission, '+ev.label+'. It was '+(ev.reason||'asked for again and again').slice(0,80)+'. Nothing will ask you about it until you release it.',
        {kind:'warn',label:'Review',go:()=>openApp('quarantine')});
      else toast('⚠ Quarantined “'+ev.label+'” — '+(ev.reason||'').slice(0,80));
      refreshApp('permissions'); refreshApp('quarantine'); refreshApp('apps'); break;
    case 'quarantine': refreshApp('permissions'); refreshApp('quarantine'); break;
    case 'flow_done':
      if(typeof movementPulse==='function')movementPulse('done',ev.flow);
      if(ev.brief&&ev.brief.open){toast('▲ '+ev.flow+' — '+(typeof briefLoad==='function'?'':'')+
          (ev.brief.needs_you?ev.brief.needs_you+' need you':'')+(ev.brief.decide?' · '+ev.brief.decide+' to decide':'')+(ev.brief.fyi?' · '+ev.brief.fyi+' FYI':'')+' — open the Brief');
        if(typeof briefLoad==='function')briefLoad().then(()=>{refreshApp('brief');if(typeof homeRender==='function')homeRender()});}
      else toast('▲ '+ev.flow+' · '+ev.status);
      if(typeof fabricLiveRefresh==='function')fabricLiveRefresh();
      refreshApp('jobs'); break;      // a mission's row shows what it just said
    case 'registry_open':
      // the agent's open_registry: a card on this screen, never a publish or an install
      if(ev.mode==='publish'&&typeof regPublishFrom==='function')regPublishFrom(ev.kind,ev.item||'');
      // registry_install for an app or an agent: its own consent screen, for the person to answer
      else if(ev.mode==='get'&&typeof regGet==='function'){if(typeof STORE_TAB!=='undefined')STORE_TAB='registry';
        openApp('store');setTimeout(()=>regGet({kind:ev.kind,slug:ev.slug,name:ev.name||ev.slug},'',''),600)}
      else if(typeof REG!=='undefined'){REG.q=ev.q||'';REG.kind=ev.kind||'';
        if(typeof STORE_TAB!=='undefined')STORE_TAB='registry';openApp('store');refreshApp('store')}
      break;
    case 'brief': if(typeof homeNews==='function')homeNews();
      // the answer to a decision lands here, minutes after the tap that asked for it
      if(ev.action==='ready'&&ev.scheduled&&typeof briefReady==='function'){briefReady(ev);try{localStorage.setItem('brief.played',String(Date.now()/1000))}catch(e){}}
      if(ev.action==='answered'&&!winsOf('brief').some(w=>w.el&&w.el.classList.contains('active')))toast('▲ '+(ev.title||'').slice(0,40)+' — the reply is in the Brief',6000);
      // a mission stopped to wait for an answer, and later carried on because of one
      if(ev.action==='asked')toast('▲ A mission is waiting for your answer in the Brief',{label:'Open',go:()=>openApp('brief')});
      if(ev.action==='resumed'){toast(ev.status==='parked'?'▲ The mission carried on and has another question in the Brief'
          :'▲ The mission carried on'+(ev.status&&ev.status!=='ok'?' and ended: '+ev.status:' and finished'));refreshApp('jobs')}
      if(typeof briefLoad==='function')briefLoad().then(()=>{refreshApp('brief');if(typeof homeRender==='function')homeRender()});break;
    case 'setup': location.reload(); break;
    // the desktop is a page, so a new build only appears after a reload — this is
    // how a deploy reaches the screen without the user hunting for Ctrl+R
    case 'reload': reloadWhenUp(ev.delay||400); break;
    // back from suspend or the lock screen: the page may have been frozen for
    // hours, so repaint the things that go stale rather than sit there wrong
    case 'wake': onWake(); break;
    case 'switcher': sessionSwitcher(ev); break;   // Alt-Tab overlay, driven by sway
    case 'apps': madeFresh(); loadUserApps(); refreshApp('studio');
      // a version saved anywhere reaches the window that shows the app (05d-appver.js)
      if(typeof appVerCheckAll==='function'){clearTimeout(APPVER.ct);APPVER.ct=setTimeout(appVerCheckAll,300)} if(typeof regPubLists==='function')regPubLists(); toast('app library updated');
      // a saved version may put a published app ahead of the registry (25c-regupdates.js)
      if(typeof regUpdLoad==='function'){clearTimeout(REGUPD.t);REGUPD.t=setTimeout(()=>{REGUPD.loaded=false;regUpdLoad().then(regUpdNews)},1500)}
      break;
    /* A schedule saved into an app's data (update_app_data): every open frame of that
       app hears it as an `appdata` event and reloads what it shows. */
    case 'stage': if(typeof stageEvent==='function')stageEvent(ev); break;
    case 'stage_room': if(typeof storyEvent==='function')storyEvent(ev); break;       // a picture of an ordinary answer was taken
    case 'reel': if(typeof reelEvent==='function')reelEvent(ev); break;              // a reel was written, or is being filmed
    case 'big': if(typeof bigEvent==='function')bigEvent(ev); break;
    case 'stage_fill': if(typeof stageFill==='function')stageFill(ev); break;
    case 'stage_board': STAGE.lib=null; if(typeof stagePaintIfOpen==='function'){if(WM.wins.get('stage'))stageLoadLib()} break;
    case 'stage_settings': if(ev.settings){STAGE.settings=ev.settings;stagePaintIfOpen()} break;
    case 'app_data':
      document.querySelectorAll('iframe[src^="/api/apps/'+(ev.app_id||'-')+'/page"]').forEach(f=>{
        try{f.contentWindow.postMessage({agentos:'app_data',key:ev.key||''},'*')}catch(_){}});
      // App Studio's database card counts rows: a write anywhere moves the count (at most once a second)
      if(ev.key==='db'&&typeof STUDIO!=='undefined'&&STUDIO.sel===ev.app_id&&STUDIO.tab==='perms'&&WM.wins.get('studio')){
        clearTimeout(STUDIO._dbT);STUDIO._dbT=setTimeout(()=>{if(typeof studioPerms==='function')studioPerms()},1000)}
      break;
    case 'grants': refreshApp('permissions'); if(ev.revoked)reloadAppFrames(); break;
    case 'sites': if(typeof renderSites==='function')renderSites(); break;
    case 'seal_need': if(typeof sealLend==='function')sealLend(ev); break;
    case 'widgets': if(Date.now()>widgetEchoUntil)loadWidgets(); break;
    case 'arena': arenaEvent(ev); break;
    case 'checkpoint': ttLayoutSave(ev.id); if(TT.w&&TT.conv===ev.conversation_id)refreshApp('timetravel'); break;
    case 'timetravel': if(TT.w)refreshApp('timetravel'); break;
    // a new episode is waiting in Drama, for whoever opens it. It never asks: a pop-up offering a clip sat over people's work
    case 'drama': if(typeof refreshApp==='function')refreshApp('drama'); break;
    case 'browser_attention': browserAttention(ev); break;
    case 'recordings': case 'recording_run': case 'recording_offer': rcdEvent(ev); break;
    case 'browser_own': ownbEvent(ev); break;
    case 'appstream': if(typeof showAppWindow==='function')showAppWindow(ev.id,ev.title); break;
    case 'snapshots': refreshApp('snapshots'); break;
    case 'toast': toast(ev.text||''); break;   // the server has something short to say
    case 'themes': loadThemes().then(()=>refreshApp('themes')); break;
    case 'automations': loadAutomations().then(()=>refreshApp('automations')); break;
    // the server never runs an automation itself — it says "run this" and the
    // desktop does, so a schedule, the agent's tool and the palette all land in
    // the same runner
    case 'automation.run': onAutomationBroadcast(ev); break;
    case 'theme_apply':{const t=ev.theme;if(t){if(t.name)CUSTOM_THEMES[t.name]=t;applyThemeObj(t);if(t.name){CURRENT_THEME=t.name;try{localStorage.setItem(themeKey(),t.name);localStorage.setItem('theme.chosen','1')}catch(e){}themeKeep(t.name)}toast('theme applied: '+(t.name||''));refreshApp('themes')} break;}
    case 'train': if(typeof trainPulse==='function')trainPulse(ev); break;
    case 'project_step': case 'project_done': if(typeof projEvent==='function')projEvent(ev); break;
    // Oversight (27c): a pause, a new finding, a kept report. It repaints an open window,
    // says a new finding once, and keeps the "agents are paused" pill true with the app closed.
    case 'oversight': if(typeof oversightPulse==='function')oversightPulse(ev); break;
    case 'self': if(typeof selfPulse==='function')selfPulse(ev); break;   // a suggestion, a self-check (24bb)
    case 'eval_result': case 'evals_done':
      EVAL_LISTENERS.forEach(fn=>{try{fn(ev)}catch(e){}}); break;
    case 'files': refreshApp('files'); break;
    case 'models': localModels(); loadModels(); loadBrains(); break;
    case 'model_pull':{if(typeof obBrainPull==='function')obBrainPull(ev);localPullEvent(ev);
      if(ev.done){toast(''+ev.name+' '+(String(ev.status).startsWith('error')?ev.status:'ready'))} break;}
    case 'whatsapp_in':
    case 'telegram_in':{
      toast((ev.type==='whatsapp_in'?'WhatsApp: ':'Telegram: ')+ev.text); jarvisOn(3);
      loadConvs(); if(feed&&currentConv===ev.conversation_id&&!RUNNING.has(currentConv))openConv(currentConv); break;}
    case 'chat_news': loadConvs();if(feed&&currentConv===ev.conversation_id&&!RUNNING.has(currentConv))openConv(currentConv);break;   // a mission asks where it was asked for
    case 'whatsapp_out':
    case 'telegram_out':{
      jarvisOff();
      loadConvs(); if(feed&&currentConv===ev.conversation_id&&!RUNNING.has(currentConv))openConv(currentConv); break;}
    case 'wm':{ // compositor event (AgentOS session) — replaces window polling
      stopNativePoll();
      clearTimeout(wmDebounce);
      wmDebounce=setTimeout(()=>{updateNativeWindows();
        if(ev.event==='output'||ev.event==='workspace')refreshApp('syssettings')},120);
      break;}
    case 'notification':{ // a native app's notification, via our own daemon
      toast((ev.app?ev.app+': ':'')+ev.summary); updateBell(); break;}
    case 'native_apps':      // something was installed or removed on the machine
      if(typeof loadNativeApps==='function')loadNativeApps();
      refreshApp('apps'); break;
    case 'notification_center': updateBell(); break;
  }
  if(ev.type==='thinking_delta')jrPulse=Math.min(1.6,jrPulse+.12);
}
function resolveApproval(id,approved,remember,typed){
  // remember is the scope the person chose ('chat' | 'hour' | 'always') or nothing;
  // typed is the phrase an ethics card asks for
  ws.send(JSON.stringify({type:'approval',id,approved,remember:remember||false,...(typed!=null?{typed}:{})}));
  // it is no longer waiting on you — whatever was held for this answer runs now
  for(const k in ACT)if(ACT[k].phase==='approve')actMove(k,approved?'tool':'after');
  const box=$('#ap-'+id); if(box){box.classList.add('resolved');
    box.querySelector('.atitle').textContent=approved?'✓ Allowed':'✕ Denied';}
}
function permPrincipalLabel(kind,id){
  if(kind==='app'){const a=(USERAPPS||[]).find(x=>x.id===id);return 'app "'+(a?a.name:id)+'"';}
  // "user" is what the ledger calls the main agent acting as you; on a card asking
  // for your permission it reads as though YOU are the one being restricted.
  if(kind==='user')return agentName();
  if(kind==='subagent')return 'your agent '+id;
  if(kind==='team')return 'the linked team "'+String(id||'').replace(/\/\*$/,'')+'"';
  if(kind==='client')return 'the connected app "'+String(id||'').replace(/-[0-9a-f]{4}$/,'').replace(/-/g,' ')+'"';
  if(kind==='mcp')return 'MCP program "'+id+'"';
  return kind+(id?' "'+id+'"':'');
}
function flushText(){
  if(curText.trim()&&curBody){const d=document.createElement('div');d.className='body';d.innerHTML=md(curText);
    curBody.parentNode.insertBefore(d,curBody);}
  curText=''; if(curBody)curBody.innerHTML='';
}
/* Who is answering the turn in progress: a specialist addressed by name, in
   its own face, or the agent labelled with whatever engine is running it. */
function curWho(){
  if(CUR_ENGINE.huddle&&typeof huddleWho==='function')return huddleWho(CUR_ENGINE.huddle);
  const sp=CUR_ENGINE.speaker,dp=CUR_ENGINE.department;
  // `@Sales …`: the department answers, in its head's face, under its own name
  if(dp)return chatWho(sp||'@agent','▦ '+esc(dp)+(sp?' · @'+esc(sp):''));
  return sp?chatWho(sp,'@'+esc(sp)+(CUR_ENGINE.model?' '+brainChip(CUR_ENGINE.model):''))
    :chatWho('@agent',engineLabel(CUR_ENGINE.engine,CUR_ENGINE.model));
}
/* Where Chat puts a turn's play strip: under the name of the reply being written, in
   the conversation that is open — never in whichever chat happens to be on screen. */
function chatPlayHost(cid){
  if(!feed||typeof currentConv==='undefined'||currentConv!==cid)return null;
  if(!curBody)startAssistant();
  if(!curBody)return null;
  const msg=curBody.parentNode,who=msg.querySelector('.who');
  return {parent:msg,before:who?who.nextSibling:msg.firstChild};
}
function startAssistant(){
  if(!feed)return;
  removeWorking();
  $('#welcome')?.remove();
  const m=document.createElement('div');m.className='msg assistant';
  // Labelled for whoever is answering THIS turn — engine_info relabels it the
  // moment a forwarded run says which model it woke up on.
  m.innerHTML='<div class="who">'+curWho()+'</div>';
  curBody=document.createElement('div');curBody.className='body';
  m.appendChild(curBody);feed.appendChild(m);curThink=null;
}


/* Coming back from suspend or the lock screen. The page was alive but frozen:
   the clock is wrong, the window list is from before, and the wallpaper canvas
   may have lost its GPU context. Repaint what goes stale — and if the page is
   genuinely broken (no websocket after a grace period), reload it rather than
   leave the user staring at a dead desktop with no way back. */
function onWake(){
  try{
    if(typeof tickClock==='function')tickClock();
    if(typeof updateNativeWindows==='function')updateNativeWindows();
    if(typeof loadPlatform==='function')loadPlatform();
    if(typeof loadWallpaper==='function')loadWallpaper();
    if(typeof deckMeasure==='function')deckMeasure();
    document.body.classList.remove('dock-hide','dock-peek');
  }catch(e){}
  setTimeout(()=>{
    const live=(typeof ws!=='undefined'&&ws&&ws.readyState===1);
    if(!live)reloadIfServerUp();   // never into a server that is down: that is the browser's error page
  },4000);
}
