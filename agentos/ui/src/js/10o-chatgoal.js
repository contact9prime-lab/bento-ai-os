/* ================= The goal a chat is about ====================================================================
   chatgoal.py decides which goal a chat is about and what waits there. This draws it under the answer: how the goal stands, and a
   button for each thing it waits for (a question, a permission on hold, a step it wants a yes for), so "where is the holdup?" is answered
   by the thing that ends it. Reported as "the chat should be intuitive enough to ask for the permissions if missing".

   The message keeps only the goal's id. What the card says is read when it is drawn and again when anything changes, so something you
   answered on another screen stops asking here. Only the newest card about a goal is drawn: five answers about one goal
   are not five copies of the same question. The buttons are a goal's own (14h pursuitAnswer).

   Built from the kit, text nodes only: a question may be in a web page's words. GUI, phone and SUI: this, in Chat, in every side
   panel and in the prompt bar's card. TUI: `bento goals show` and `bento brief` ask the same questions. */
var CGOAL={t:0};
function chatGoalKeep(m){return m&&m.meta&&m.meta.goal||null}
function chatGoalKey(k){return k.holds?'holds':k.id}
/* the row under an answer: empty until it is read, and gone when there is nothing to say */
function chatGoalRow(cid,keep){
  const r=kInline();r.hidden=true;r.dataset.chatGoal=chatGoalKey(keep);r.dataset.cid=cid;r._keep=keep;chatGoalRead(r);return r;
}
/* put it under `host`, taking the older card about the same goal away */
function chatGoalPut(box,host,cid,keep){
  if(!box||!host||!keep||!cid)return null;
  box.querySelectorAll('[data-chat-goal="'+CSS.escape(chatGoalKey(keep))+'"]').forEach(x=>x.remove());
  const r=chatGoalRow(cid,keep);
  const after=host===box?null:[...host.children].find(e=>e.matches('.mused,.mbar,.xray-btn'));
  if(after)after.before(r);else host.append(r);
  return r;
}
async function chatGoalRead(r){
  const k=r._keep,q=new URLSearchParams({cid:r.dataset.cid});if(k.holds)q.set('holds',k.holds.join(','));else{q.set('id',k.id);if(k.twin)q.set('twin','true')}
  let d;try{d=await apiJSON('/api/chat/goal?'+q)}catch(e){return}
  if(!r.isConnected&&r._sig)return;
  const sig=JSON.stringify(d);if(sig===r._sig)return;
  if(r._sig&&r.contains(document.activeElement)&&document.activeElement.value)return;              // not under somebody typing the answer
  r._sig=sig;chatGoalAbout(r.dataset.cid,d.about);
  const kids=k.holds?(d.holds||[]).map(h=>chatGoalHold(r,h)):d.goal?[d.twin?chatGoalTwin(r,d.goal):chatGoalCard(d.goal)]:[];
  const waits=k.holds?kids.length:d.goal&&!d.twin?d.goal.waits.length:0;
  r.replaceChildren(...kids);r.hidden=!kids.length;if(waits)r.dataset.waits=waits;else delete r.dataset.waits;
  const box=r.closest('.feed,.cp-feed,#feed');if(box&&typeof stickDown==='function')stickDown(box);
}
/* read every one on screen again, once however many said so */
function chatGoalNews(ms){
  if(CGOAL.t)return;CGOAL.t=setTimeout(()=>{CGOAL.t=0;document.querySelectorAll('[data-chat-goal]').forEach(chatGoalRead)},ms||400);
}

/* how the goal stands, in one line, and what it waits for */
function chatGoalCard(g){
  const n=g.waits.length+g.more,open=()=>goalOpen(g.id);
  const c=kCard({mark:{icon:'k_flag',tint:goalTint(g)},eyebrow:n?(n===1?'Your goal waits for you':'Your goal waits for you on '+n+' things'):'Your goal',title:g.title,sub:[g.far,g.left].filter(Boolean).join(' \u00b7 ')},
    n?null:kText(g.line?g.now+'. '+g.line:g.now+'.'),...g.waits.map(w=>chatGoalWait(w,g)),
    kBar({},g.more?kBtn(g.more===1?'And 1 more':'And '+g.more+' more',open,{size:'sm'}):null,kBtn('Open the goal',open,{size:'sm',kind:'quiet'})));
  return c;
}
function chatGoalWait(w,g){
  if(w.brief){const b=w.brief,o=b.options||[];
    const a=kAsk({title:b.title},o.slice().reverse().map((x,i)=>kBtn(x,async()=>{await briefAct(b.id,'decide',x);chatGoalNews(60)},i===o.length-1?{kind:'primary'}:{})));a.dataset.ask=b.id;return a}
  const a=w.ask;
  // what needs its whole page (before it starts, how it would be done, a change of direction) is answered there
  if(a.first||a.kind==='brief'||a.kind==='turn'){const k=kAsk({title:a.title,sub:a.first?'It asks this before it starts.':''},[kBtn('Read it and answer',()=>goalOpen(g.id),{kind:'primary'})]);k.dataset.ask=a.id;return k}
  return pursuitWaiting(a);
}
/* a permission of this chat's own that is on hold: a yes lets it go, and the agent is told to carry on */
function chatGoalHold(r,h){
  const say=async yes=>{
    try{await apiJSON('/api/chat/hold',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({cid:r.dataset.cid,id:h.id,yes})})}
    catch(e){toast(e.message||String(e),{kind:'err'});return chatGoalRead(r)}
    if(yes){r.remove();toast('\u2713 Let go. It carries on.');chatGoalSay(r.dataset.cid,'You may do that now. Carry on.')}else{r.replaceChildren(kText('It stays on hold. You can let it go any time in Permissions.'));r._sig='no'}};
  const a=kAsk({title:h.title,sub:h.body},[kBtn('Keep it on hold',()=>say(false)),kBtn('Yes, carry on',()=>say(true),{kind:'primary'})]);a.dataset.ask=h.id;return a;
}
/* what they want is a goal they keep already: that one, or a new one */
function chatGoalTwin(r,g){
  const go=async()=>{
    try{await apiJSON('/api/chat/goal',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({cid:r.dataset.cid,do:'tie',id:g.id})})}catch(e){return toast(e.message||String(e),{kind:'err'})}
    r._keep={id:g.id};r._sig='';chatGoalRead(r);chatGoalSay(r.dataset.cid,'Carry on with that one.')};
  const c=kCard({mark:{icon:'k_flag',tint:goalTint(g)},eyebrow:'You already have this goal',title:g.title,sub:[g.state==='active'?'':g.now,g.far,g.left].filter(Boolean).join(' \u00b7 ')},
    kBar({},kBtn('Look at it',()=>goalOpen(g.id),{kind:'quiet'}),kBtn('It\u2019s a different goal',()=>{r.remove();chatGoalSay(r.dataset.cid,'It\'s a different goal. Keep it as a new one.')}),kBtn('Carry on with this one',go,{kind:'primary'})));
  c.dataset.twin=g.id;return c;
}
/* the answer goes into the chat it was asked in, as the person's own message */
function chatGoalSay(cid,text){
  if(typeof currentConv!=='undefined'&&currentConv===cid&&$('#input')){
    if(typeof running!=='undefined'&&running)return toast('It is still answering. Say it again in a moment.');
    $('#input').value=text;send();return}
  if(typeof ws!=='undefined'&&ws&&ws.readyState===1)ws.send(JSON.stringify({type:'chat',conversation_id:cid,text,surface:'gui'}));
}

/* ---- the line over the chat ---- */
/* the chat now is, or no longer is, about a goal: the line over it says so without the chat being opened again */
function chatGoalAbout(cid,about){
  if(typeof feed==='undefined'||!feed||typeof currentConv==='undefined'||currentConv!==cid)return;
  const old=feed.querySelector('[data-goal-banner]'),sig=JSON.stringify(about||null);
  if(old&&old._sig===sig)return;
  if(!about){if(old&&old._tied)old.remove();return}
  const b=chatGoalBanner(about);b._sig=sig;if(old)old.replaceWith(b);else feed.prepend(b);
  if(typeof csdNews==='function')csdNews(60);
}
async function chatGoalUntie(cid){
  try{const d=await apiJSON('/api/chat/goal',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({cid,do:'untie'})});chatGoalAbout(cid,d.about);
    toast('This chat isn\u2019t about that goal any more.');if(typeof csdNews==='function')csdNews(60)}catch(e){toast(e.message||String(e),{kind:'err'})}
}
/* a reopened chat: the newest answer about each goal gets its card */
function chatGoalRestore(cid){
  if(typeof feed==='undefined'||!feed)return;
  feed.querySelectorAll('.msg.assistant').forEach(m=>{const k=chatGoalKeep(m._msg);if(k)chatGoalPut(feed,m,cid,k)});
}
/* live: the answer being drawn is the last one */
function chatGoalLive(ev,cid,inChat){
  if(!inChat||typeof feed==='undefined'||!feed)return;
  const msgs=feed.querySelectorAll('.msg.assistant'),m=(ev.message_id&&feed.querySelector('.msg.assistant[data-mid="'+CSS.escape(ev.message_id)+'"]'))||msgs[msgs.length-1];
  chatGoalPut(feed,m,cid,ev.card);
}
/* in a side panel or the prompt bar's card. A goal's own page has all of it beside its chat */
function chatGoalMini(box,cid,keep,host){
  if(!box||(typeof goalRoot==='function'&&goalRoot()&&goalRoot().contains(box)))return;
  chatGoalPut(box,host||box,cid,keep);
}
