/* ================= What a goal runs, in its own chat ==========================================================
   goalsession.py writes a message in the goal's conversation when a mission goes out, comes back, fails or asks, so the work is
   part of the session. Asked for as "whatever is getting executed by the goal it should be also shown on the chat". This draws
   those messages the same way in the panel beside the goal (04a), in Chat (10) and in anything else that shows the thread.
   A mission that is out stays live: who is on it and what they are doing, read every few seconds while it is on screen.

   Built from the kit, text nodes only: a mission's words may be a web page's. GUI, phone and SUI: this. TUI: `bento goals show`. */
var GSAID={at:0,IC:{out:['zap','#6d5bd0'],back:['check','#15803d'],failed:['k_alert','#b45309'],showed:['sparkles','#1d4ed8'],ask:['bell','#b45309'],said:['k_chat','#64748b']},t:0,busy:false};
function goalRan(msg){
  const w=(msg.meta||{}).goal_work;if(!w)return null;
  const [ic,tint]=GSAID.IC[w.kind]||GSAID.IC.said,open=w.mission?e=>missionOpen(w.mission,!!(e&&e.currentTarget&&goalRoot()&&goalRoot().contains(e.currentTarget))):()=>goalOpen(w.goal);
  let el;
  if(w.kind==='out')el=kCard({eyebrow:'Sent out',title:w.title,sub:w.why||'',on:open,label:'Open this mission',mark:{icon:ic,tint}},kText('Starting…'));
  else if(w.kind==='back')el=kCard({eyebrow:w.whole<0?'Back, not finished':'Back',title:w.title,sub:String(w.said||'').replace(/\*\*|`/g,''),mark:{icon:ic,tint}},
    kBar({},...(w.files||[]).slice(0,4).map(f=>kBtn(f.kind==='report'?'Read it':f.name,()=>goalFileOpen({...f,ext:(f.path.split('.').pop()||'').toLowerCase()}),{size:'sm',icon:(GOAL_FILE_IC[f.kind]||GOAL_FILE_IC.data)[0]})),kBtn('See the mission',open,{size:'sm',kind:'quiet'})));
  else if(w.kind==='failed')el=kCard({eyebrow:'Not finished',title:w.title,sub:w.why?w.why.replace(/\.$/,'')+'.':'',mark:{icon:ic,tint}},kBar({},kBtn('See what it did',open,{size:'sm',kind:'quiet'})));
  else if(w.kind==='ask')el=goalRanAsk(w,w.now);
  else if(w.twin)return null;                                             // the card above says it already
  else el=kText(w.words||msg.content);
  const r=kInline(el);r.dataset.goalWork=w.kind;r.dataset.said=msg.id||'';
  if(w.kind==='out'){r.dataset.live=w.mission;goalRanSoon(300)}
  if(w.kind==='ask'){r.dataset.goalAsk=w.ask;r._w=w;if(!w.now)goalRanAsks(40);else if(w.now.over)r.dataset.over='1'}
  return r;
}
/* something it asked. While it waits it is answered right here; what needs its whole page (before it starts, how it would be done, a
   change of direction) goes there. Answered from anywhere, it says so and asks nothing: reported as "the ones that are already
   answered are still shown there", because the message was written when it was asked. */
function goalRanAsk(w,now){
  if(now&&now.over)return kCard({eyebrow:now.words.startsWith('You ')?'Answered':'Closed',title:w.title,sub:now.words,mark:{icon:now.words.startsWith('You ')?'check':'k_info',tint:now.words.startsWith('You ')?'#15803d':'#64748b'}});
  const a=now&&now.view,big=!a||a.first||a.kind==='brief'||a.kind==='turn',mark={icon:'bell',tint:'#b45309'};
  if(big)return kCard({eyebrow:'Waits for you',title:w.title,sub:w.body||'',mark},kBar({},kBtn('Answer it on the goal',()=>goalOpen(w.goal),{size:'sm',kind:'primary'})));
  return kCard({eyebrow:'Waits for you',title:w.title,sub:w.body||'',mark},pursuitAnswer(a));
}
/* the cards on screen that still wait, read again: after an answer anywhere, and whenever this goal's news arrives */
function goalRanAsks(ms){
  if(GSAID.at)return;GSAID.at=setTimeout(async()=>{
    GSAID.at=0;const open=[...document.querySelectorAll('[data-goal-ask]:not([data-over])')];if(!open.length)return;
    let d;try{d=(await apiJSON('/api/goal-asks?ids='+[...new Set(open.map(e=>e.dataset.goalAsk))].slice(0,40).join(','))).asked}catch(e){return}
    open.forEach(e=>{const n=d[e.dataset.goalAsk];if(!n||!e.isConnected)return;
      const was=JSON.stringify([(e._w.now||{}).over,((e._w.now||{}).view||{}).id]);e._w.now=n;if(was===JSON.stringify([n.over,(n.view||{}).id]))return;
      if(!n.over&&e.contains(document.activeElement)&&document.activeElement.value)return;           // not under somebody typing the answer
      e.replaceChildren(goalRanAsk(e._w,n));if(n.over)e.dataset.over='1'})
  },ms||300);
}
/* a new line while the chat is open: once, wherever that thread is on screen */
function goalRanLive(ev){
  const w=(ev.message.meta||{}).goal_work||{};if(w.kind==='said')goalRanAsks(60);chatGoalNews(200);
  const add=box=>{if(!box||box.querySelector('[data-said="'+CSS.escape(ev.message.id)+'"]'))return;const last=box.lastElementChild;if(w.kind==='said'&&w.ask&&last&&last.dataset.goalAsk===w.ask)return;       // its card is right above and is about to say it
    const el=goalRan(ev.message);if(!el)return;
    const first=box.querySelector('.cp-empty,.empty');if(first)first.remove();box.append(el);stickDown(box)};
  document.querySelectorAll('.cp-feed').forEach(f=>{const p=f._panel;if(p&&(p._pinned||p.dataset.thread)===ev.conversation_id)add(f)});
  if(typeof feed!=='undefined'&&feed&&currentConv===ev.conversation_id)add(feed);
}
function goalRanSoon(ms){clearTimeout(GSAID.t);GSAID.t=setTimeout(goalRanTick,ms)}
/* what each mission that is out is doing this minute, for the ones somebody can see */
async function goalRanTick(){
  const live=[...document.querySelectorAll('[data-live]')].filter(e=>e.dataset.goalWork==='out');if(!live.length)return;
  if(document.hidden)return goalRanSoon(4000);
  const seen=live.filter(e=>e.offsetParent);
  for(const id of new Set(seen.map(e=>e.dataset.live))){
    let d;try{d=await goalApi('/api/goals/missions/'+encodeURIComponent(id))}catch(e){d=null}
    seen.filter(e=>e.dataset.live===id).forEach(e=>{
      const c=e.querySelector('.k-card');if(!c)return;c.querySelectorAll('[data-now]').forEach(x=>x.remove());[...c.querySelectorAll('.k-p')].filter(x=>x.textContent==='Starting…').forEach(x=>x.remove());
      if(!d){delete e.dataset.live;return}
      const last=d.rows[d.rows.length-1],now=kStack(d.open?(last?kTrail(d.rows.slice(-3).map(r=>({who:r.who==='Bento'?'':r.who,what:r.what,detail:r.detail,took:r.took,since:r.going?r.at:0,state:r.going?(r.asks?'wait':'going'):r.ok?'ok':'bad'})),{keep:3}):kText('It has just gone out.')):kText(d.standing.words+'.'));
      now.dataset.now='1';c.append(now);if(!d.open)delete e.dataset.live})}
  goalRanSoon(4000);
}
