/* ================= Bento knows itself: Suggested, and How I'm doing =================
   Two tabs in the Brief (the place for "what needs me"), over four server modules:
   selfmodel.py (what it can do here), gaps.py (where it fell short), selfcheck.py (the
   nightly check) and suggest.py (what it proposes).

   Suggested: a card per proposal with why, what a yes would touch, and three answers. A yes
   is this tap and nothing else: no agent can press it, and the server reads the action back
   from its own row, never from this page.
   How I'm doing: what the agent can do on this machine, what isn't working, the answers that
   fell short in the last two weeks, the weekly reading, and the self-check with its switches.

   Faces. GUI and SUI: these tabs. Phone: the same tabs, buttons at --tap. TUI: `bento self`,
   `bento suggest`. Telegram and WhatsApp: not built; a self-check that finds something broken
   is a Brief item, which the delivered Brief already carries.
   `var`, and every repaint finds its box again after an await: a decision broadcasts, and the
   Brief repaints while the request is still in flight. */
var SELFLOOP=(typeof SELFLOOP==='object'&&SELFLOOP)||{n:0,busy:false,told:{}};

function selfTabs(cur){
  const n=SELFLOOP.n||0;
  return `<div class="seg sl-tabs" role="tablist">`+[['today','Today'],['suggested','Suggested'],['self','How I’m doing']]
    .map(([k,l])=>`<button class="${k===cur?'on':''}" role="tab" aria-selected="${k===cur}" ${doAttrs('selfTab',k)}>${l}${k==='suggested'?`<span class="sl-n"${n?'':' hidden'}>${n}</span>`:''}</button>`).join('')+`</div>`;
}
function selfTab(k){if(typeof BRIEF!=='object'||!BRIEF)return;BRIEF.tab=k;refreshApp('brief')}
function selfBox(body,tab){
  const b=body&&body.isConnected?body.querySelector('.sl-body'):null;
  return b&&BRIEF.tab===tab?b:null;
}
/* the number on the Suggested tab, kept current without repainting the Brief */
async function selfCount(){
  try{
    const v=await (await fetch('/api/self/suggestions')).json();
    SELFLOOP.n=(v.open||[]).length;
    document.querySelectorAll('.sl-tabs .sl-n').forEach(e=>{e.textContent=SELFLOOP.n;e.hidden=!SELFLOOP.n});
  }catch(e){}
}
async function selfApi(path,method,body){
  const r=await fetch(path,{method:method||'GET',headers:body?{'Content-Type':'application/json'}:undefined,body:body?JSON.stringify(body):undefined});
  let j={};try{j=await r.json()}catch(e){}
  if(!r.ok&&!j.error)j.error='Bento didn’t answer ('+r.status+').';
  return j;
}

async function selfRender(body){
  const tab=BRIEF.tab;
  body.innerHTML=`<div class="pad br-app sl-app">${selfTabs(tab)}<div class="sl-body"><p class="mut">Reading…</p></div></div>`;
  if(tab==='suggested')return sugPaint(body,true);
  return selfPaint(body);
}

/* ---- doors a card or a row opens ---- */
function selfGo(door,recipe){
  door=String(door||'');
  if(door==='app:brief:self'){selfTab('self');return true}
  if(door==='app:brief'){selfTab('today');return true}
  if(door==='app:web'){openApp('web');return true}
  if(door==='app:studio'){openApp('studio');return true}
  if(door==='app:profile'){openApp('profile');return true}
  if(door==='settings:voice'&&typeof placeSettings==='function'){placeSettings('voice')();return true}
  if(door==='app:mission'&&recipe&&typeof JOBS!=='undefined'){JOBS.tab='run';JOBS.pick=recipe;openApp('jobs');refreshApp('jobs');return true}
  if(typeof ovGo==='function'&&ovGo(door))return true;
  toast('That place couldn’t be opened from here.',{kind:'warn'});return false;
}
function selfChat(cid,text){
  openApp('chat');
  setTimeout(()=>{
    if(cid&&typeof openConv==='function')openConv(cid);else if(typeof newChat==='function')newChat();
    setTimeout(()=>{const i=document.querySelector('#input');if(i){i.value=text||'';i.focus();i.dispatchEvent(new Event('input',{bubbles:true}))}},450);
  },350);
}

/* ---- Suggested ---- */
function sugCardHTML(r,state){
  const a=r.action||{},open=state==='open';
  const grants=(r.grants||[]).length&&typeof jobGrantWords==='function'
    ?`<details class="sg-more" open><summary>What it would be allowed</summary><ul>${r.grants.map(g=>`<li>${esc(jobGrantWords(g))}</li>`).join('')}</ul></details>`:'';
  const skill=a.type==='skill'?`<details class="sg-more"><summary>The skill, in full</summary><pre>${esc(a.text||'')}</pre></details>`:'';
  const sched=a.type==='schedule'?`<div class="sg-what">“${esc(a.prompt||'')}” · every day at ${esc(a.at||'')}</div>`:'';
  /* one line of the soul: what is there now and what it would say, and the reason when the
     soul has changed since and the line can no longer be made as proposed */
  const sp=r.soul,soul=a.type==='soul'&&sp?`<div class="sg-soul">
      ${sp.before?`<div class="sg-was"><span>Now</span><q>${esc(sp.before)}</q></div>`:''}
      <div class="sg-new"><span>${sp.before?'After':'New line'}</span><q>${esc(sp.after)}</q></div>
      ${sp.problem&&open?`<div class="sg-prob">This can’t be made as proposed: ${esc(sp.problem)}.</div>`:''}</div>`:'';
  let hands;
  if(open)hands=`<button class="pact" ${doAttrs('sugAct',r.key,'approve')}>${esc(r.button||'Yes')}</button>
      <button class="endbtn" ${doAttrs('sugAct',r.key,'later')}>Not now</button>
      <button class="endbtn" ${doAttrs('sugAct',r.key,'never')} title="Don’t suggest this again">Never</button>`;
  else hands=`<span class="br-state">${state==='later'?'sleeping':state==='approved'?'you said yes':'you said never'}</span>
      ${r.can_undo?`<button class="endbtn" ${doAttrs('sugAct',r.key,'undo')} title="Put the soul back as it was before this line">Undo</button>`
        :a.type==='soul'&&state==='approved'?'':`<button class="endbtn" ${doAttrs('sugAct',r.key,'reopen')}>${state==='approved'?'Show again':'Bring it back'}</button>`}`;
  return `<div class="sg-card s-${esc(state)}" data-key="${esc(r.key)}">
    <div class="sg-kind">${esc(r.kind_words||'')}${r.from_model?` <span class="sg-ai" title="A model proposed this from your chats. It is its reading, and nothing happens unless you say yes.">proposed by the AI</span>`:''}</div>
    <b class="sg-title">${esc(r.title)}</b>
    <div class="sg-why"><span>Why</span> ${esc(r.why||'')}</div>
    <div class="sg-why"><span>A yes would</span> ${esc(r.touches||'')}</div>
    ${sched}${soul}${grants}${skill}
    <div class="br-hands">${hands}</div></div>`;
}
async function sugPaint(body,look){
  const v=await selfApi('/api/self/suggestions'+(look?'?look=1':''));
  const box=selfBox(body,'suggested');if(!box)return;
  if(v.error){box.innerHTML=`<p class="mut">${esc(v.error)}</p>`;return}
  SELFLOOP.n=(v.open||[]).length;
  document.querySelectorAll('.sl-tabs .sl-n').forEach(e=>{e.textContent=SELFLOOP.n;e.hidden=!SELFLOOP.n});
  const s=v.settings||{};
  const quiet=(v.quiet||[]).map(q=>`<div class="sg-quiet">Not suggesting ${esc(q.words)} any more, because you said never twice.
    <button class="linkbtn" ${doAttrs('sugAgain',q.kind)}>Suggest these again</button></div>`).join('');
  box.innerHTML=`<div class="sl-lead">
      <p>Things I think you’d want. Nothing here happens until you say yes.${pInfoB('I notice these from what this machine already knows: what is connected, what you keep asking, what was left open. At most '+(s.per_day||3)+' new ones a day.')}</p>
      <label class="tlk-chk"><input type="checkbox" class="sg-on" ${s.on?'checked':''}> Suggest things to me</label></div>
    ${(v.open||[]).length?`<div class="sg-list">${v.open.map(r=>sugCardHTML(r,'open')).join('')}</div>`
      :`<p class="mut br-empty">${s.on?'Nothing to suggest right now. I’ll put it here when I notice something.':'Suggestions are off.'}</p>`}
    ${quiet}
    ${(v.later||[]).length?`<details class="br-done"><summary>${v.later.length} sleeping</summary><div class="sg-list">${v.later.map(r=>sugCardHTML(r,'later')).join('')}</div></details>`:''}
    ${(v.decided||[]).length?`<details class="br-done"><summary>${v.decided.length} answered</summary><div class="sg-list">${v.decided.map(r=>sugCardHTML(r,r.state)).join('')}</div></details>`:''}`;
  const on=box.querySelector('.sg-on');
  if(on)on.onchange=async()=>{const j=await selfApi('/api/self/settings','PUT',{suggest:{on:on.checked}});
    if(j.error)toast(j.error,{kind:'err'});else toast(on.checked?'I’ll suggest things again.':'I won’t suggest anything new.');
    const b=(winsOf('brief')[0]||{}).el;if(b)sugPaint(b.querySelector('.wbody'))};
}
async function sugAct(key,choice){
  if(SELFLOOP.busy)return;SELFLOOP.busy=true;
  const el=document.querySelector(`.sg-card[data-key="${CSS.escape(key)}"]`);if(el)el.classList.add('busy');
  try{
    const j=await selfApi('/api/self/suggestions/'+encodeURIComponent(key)+'/act','POST',{choice});
    if(j.error){toast(j.error,{kind:'err'});return}
    const a=j.action;
    if(choice==='approve'&&a){
      if(a.type==='open')selfGo(a.door,a.recipe);
      else if(a.type==='chat')selfChat(a.conversation_id,a.text);
      else if(j.done)toast(j.done);
    }else if(choice==='undo')toast(j.done||'The soul is back as it was.');
    else if(choice==='never')toast('I won’t suggest that again.');
    else if(choice==='later')toast('I’ll bring it back in a week if it still holds.');
  }finally{
    SELFLOOP.busy=false;
    const w=winsOf('brief')[0];
    if(w&&BRIEF.tab==='suggested')sugPaint(w.el.querySelector('.wbody'));else selfCount();
  }
}
async function sugAgain(kind){
  const j=await selfApi('/api/self/suggestions/again','POST',{kind});
  if(j.error){toast(j.error,{kind:'err'});return}
  const w=winsOf('brief')[0];if(w)sugPaint(w.el.querySelector('.wbody'),true);
}

/* ---- How I'm doing ---- */
var SELF_DOT={ready:'ok',needs:'warn',off:'off',unknown:'off',ok:'ok',warn:'warn',bad:'bad',skip:'off'};
var SELF_STATE={ready:'working',needs:'needs a step',off:'not set up',unknown:'not checked',ok:'passed',warn:'look at it',bad:'not working',skip:'not checked'};
function selfRowHTML(r,door){
  const st=r.state;
  return `<div class="sl-row st-${esc(SELF_DOT[st]||'off')}">
    <span class="sl-dot" aria-hidden="true"></span>
    <div class="sl-rt"><b>${esc(r.name)}</b> <span class="sl-st">${esc(SELF_STATE[st]||st)}</span><div class="sl-ln">${esc(r.line||'')}</div></div>
    ${door&&r.place?`<button class="endbtn sl-go" ${doAttrs('selfGo',r.place)}>${st==='ready'||st==='ok'?'Open':st==='off'?'Set it up':'Fix it'}</button>`:''}</div>`;
}
function selfGapHTML(g,words){
  const when=new Date(g.at*1000).toLocaleDateString(undefined,{day:'numeric',month:'short'})+' '+new Date(g.at*1000).toLocaleTimeString([], {hour:'2-digit',minute:'2-digit'});
  return `<div class="sl-gap k-${esc(g.kind)}${g.dismissed?' off':''}">
    <div class="sl-gk"><b>${esc((words||{})[g.kind]||g.kind)}</b> · ${esc(when)}${g.brain?' · '+esc(g.brain):''}</div>
    ${g.asked?`<div class="sl-ga"><span>You asked</span> ${esc(g.asked)}</div>`:''}
    <div class="sl-ga"><span>What happened</span> ${esc(g.happened||'')}</div>
    <div class="br-hands">
      <button class="endbtn" onclick="openApp('chat');setTimeout(()=>openConv('${jsq(g.conversation_id)}'),500)">Open the chat</button>
      <button class="endbtn" ${doAttrs('selfGapDismiss',g.id,!g.dismissed)}>${g.dismissed?'Count it again':'Not a problem'}</button></div></div>`;
}
async function selfPaint(body){
  const [me,gp]=await Promise.all([selfApi('/api/self'),selfApi('/api/self/gaps')]);
  const box=selfBox(body,'self');if(!box)return;
  if(me.error){box.innerHTML=`<p class="mut">${esc(me.error)}</p>`;return}
  const lt=me.lately||{},ck=me.check,s=me.settings||{},sum=gp.summary||lt;
  const bad=(me.not_working||[]).filter(r=>r.state==='bad'),look=(me.not_working||[]).filter(r=>r.state!=='bad');
  const gaps=(gp.gaps||[]);
  const tiles=`<div class="sl-tiles">
    <div class="sl-tile"><b>${sum.turns||0}</b><span>answers in ${sum.days||14} days</span></div>
    <div class="sl-tile${sum.short?' warn':''}"><b>${sum.short||0}</b><span>fell short${sum.turns?' ('+(sum.rate||0)+'%)':''}</span></div>
    <div class="sl-tile${ck&&ck.bad?' bad':''}"><b>${ck?(ck.bad?ck.bad+' ✗':'✓'):'–'}</b><span>${ck?'last self-check':'no self-check yet'}</span></div></div>`;
  const rv=gp.review||me.review;
  const hist=(me.history||[]).slice().reverse().map(h=>`<i class="${h.bad?'bad':h.warn?'warn':'ok'}" title="${esc(new Date(h.at*1000).toLocaleString())}: ${h.bad} not working, ${h.warn} to look at"></i>`).join('');
  box.innerHTML=`${tiles}
    <h3>What I can do here</h3>
    <div class="sl-list caps">${(me.can||[]).map(r=>selfRowHTML(r,true)).join('')}</div>
    ${me.live?'':'<p class="mut">Bento’s server isn’t answering, so channels and tool servers weren’t checked.</p>'}
    ${bad.length?`<h3>Not working right now</h3><div class="sl-list">${bad.map(r=>selfRowHTML(r,true)).join('')}</div>`:''}
    ${look.length?`<h3>Worth a look</h3><div class="sl-list">${look.map(r=>selfRowHTML(r,true)).join('')}</div>`:''}
    <h3>Where I fell short <span class="br-count">${gaps.filter(g=>!g.dismissed).length}</span></h3>
    <p class="sl-note">${esc(sum.words||'')}${(sum.from_words||[]).length?' Corrections, repeats and “I can’t” are read from the words used, so a few may be miscounted.':''}</p>
    ${gaps.length?`<div class="sl-list">${gaps.slice(0,8).map(g=>selfGapHTML(g,gp.words)).join('')}</div>
      ${gaps.length>8?`<details class="br-done"><summary>${gaps.length-8} more</summary><div class="sl-list">${gaps.slice(8,60).map(g=>selfGapHTML(g,gp.words)).join('')}</div></details>`:''}`:''}
    <h3>The weekly reading</h3>
    ${rv&&rv.reading?`<div class="sl-read"><p>${esc(rv.reading)}</p>
        <div class="sl-by">${esc(new Date(rv.at*1000).toLocaleDateString())}${rv.by?' · read by '+esc(rv.by):''} · the AI’s reading of the list above, not a measurement${rv.proposals?' · '+rv.proposals+' proposal'+(rv.proposals===1?'':'s')+' under Suggested':''}</div></div>`
      :`<p class="sl-note">${rv&&rv.why?esc(rv.why):'Once a week, when a few answers fell short, the AI reads them and may propose something under Suggested.'}</p>`}
    <div class="br-hands"><button class="endbtn sl-review" ${gaps.filter(g=>!g.dismissed).length?'':'disabled'}>Read them now</button>${pInfoB('One AI call. It can only propose a way of working, a skill, a note or one line of my soul, and each waits for your yes.')}</div>
    <h3>Self-check</h3>
    <p class="sl-note">${ck?esc(ck.words):'I check myself once a night and file what isn’t working here in your Brief.'}</p>
    ${hist?`<div class="sl-hist" aria-label="The last self-checks">${hist}</div>`:''}
    ${ck?`<div class="sl-list">${(ck.results||[]).map(r=>selfRowHTML(r,r.state==='bad'||r.state==='warn')).join('')}</div>`:''}
    <div class="sl-set">
      <button class="pact sl-check"${me.running?' disabled':''}>${me.running?'Checking…':'Check now'}</button>
      <label class="tlk-chk"><input type="checkbox" class="sl-on" ${s.on?'checked':''}> Every night at <input class="sl-at" value="${esc(s.at||'03:30')}" size="5" aria-label="Time of the nightly self-check"></label>
      <label class="tlk-chk"><input type="checkbox" class="sl-ai" ${s.model?'checked':''}> Ask the AI too${pInfoB(me.cost||'')}</label>
      <label class="tlk-chk"><input type="checkbox" class="sl-rv" ${s.review?'checked':''}> Weekly reading</label>
    </div>`;
  const q=x=>box.querySelector(x),again=()=>{const w=winsOf('brief')[0];if(w&&BRIEF.tab==='self')selfPaint(w.el.querySelector('.wbody'))};
  const save=async patch=>{const j=await selfApi('/api/self/settings','PUT',{selfcheck:patch});
    if(j.error){toast(j.error,{kind:'err'});again()}else toast('Saved.')};
  q('.sl-on').onchange=e=>save({on:e.target.checked});
  q('.sl-ai').onchange=e=>save({model:e.target.checked});
  q('.sl-rv').onchange=e=>save({review:e.target.checked});
  q('.sl-at').onchange=e=>save({at:e.target.value.trim()});
  q('.sl-check').onclick=async e=>{e.target.disabled=true;e.target.textContent='Checking…';
    const j=await selfApi('/api/self/check','POST');
    if(j.error)toast(j.error,{kind:'err'});else toast(j.words||'Checked.',{kind:j.bad?'warn':'ok'});
    again()};
  q('.sl-review').onclick=async e=>{e.target.disabled=true;e.target.textContent='Reading…';
    const j=await selfApi('/api/self/review','POST');
    if(j.error)toast(j.error,{kind:'err'});else if(j.why)toast(j.why,{kind:'warn'});
    again();selfCount()};
}
async function selfGapDismiss(id,on){
  const j=await selfApi('/api/self/gaps/'+encodeURIComponent(id)+'/dismiss','POST',{on:!!on});
  if(j.error){toast(j.error,{kind:'err'});return}
  const w=winsOf('brief')[0];if(w&&BRIEF.tab==='self')selfPaint(w.el.querySelector('.wbody'));
}

/* the server's news: a new suggestion is said once, a finished self-check repaints */
function selfPulse(ev){
  const w=(typeof winsOf==='function'?winsOf('brief'):[])[0];
  if(ev.suggested&&ev.suggested.length){
    const fresh=ev.suggested.filter(s=>!SELFLOOP.told[s.key]);
    fresh.forEach(s=>SELFLOOP.told[s.key]=1);
    if(fresh.length)toast(fresh.length===1?'A suggestion: '+String(fresh[0].title||'').slice(0,80):fresh.length+' suggestions are waiting in your Brief',
      {label:'Look',go:()=>{if(typeof BRIEF==='object'&&BRIEF)BRIEF.tab='suggested';openApp('brief');refreshApp('brief')},ms:9000});
    selfCount();
    if(w&&BRIEF.tab==='suggested')sugPaint(w.el.querySelector('.wbody'));
  }
  if((ev.check||ev.review)&&w&&BRIEF.tab==='self'&&!w.el.querySelector('.sl-app :focus'))selfPaint(w.el.querySelector('.wbody'));
  if(ev.review)selfCount();
}
