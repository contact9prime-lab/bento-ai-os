/* ---------------- recordings: do it once in the Web window, replay it with no AI ----------------
   agentos/recordings.py. A thing done in the shared browser (by you, by your agent, or by
   both) is kept as named steps and replayed in a second or two: nothing is read or decided
   along the way, each step is found on the page and done. This file is the Web window's
   Record button, the list, the card that names a new one, the offer in a chat after your
   agent worked in the browser, and the quick matching that lets a spoken or typed name
   start one without a model in between.

   State lives here (`RCD`), created once: the palette and the voice ask for the list before
   the Web window was ever opened.

   Faces: GUI and SUI are this. A phone gets the same panel as a sheet over the page. TUI:
   `bento recordings` lists, shows, replays and removes; recording itself needs the picture. */
var RCD={list:[],at:0,loading:null,draft:null,can:true,panel:{},steps:'',into:null};
function rcdLoad(force){
  if(!force&&RCD.at&&Date.now()-RCD.at<20000)return Promise.resolve(RCD.list);
  if(RCD.loading)return RCD.loading;
  RCD.loading=apiJSON('/api/recordings').then(r=>{RCD.list=r.recordings||[];RCD.can=r.can!==false;RCD.at=Date.now();return RCD.list})
    .catch(()=>RCD.list).finally(()=>{RCD.loading=null});
  return RCD.loading;
}
function rcdTook(ms){ms=ms|0;return ms>=1000?(ms/1000).toFixed(1)+' s':ms+' ms'}
function rcdBrowserWin(){const ws=typeof winsOf==='function'?winsOf('browser'):[];return ws[0]||null}

/* The strip under the address bar: what is being recorded, or what is replaying. */
function rcdPaint(w,m){
  const body=w.el.querySelector('.wbody');if(!body)return;
  const bar=body.querySelector('.bw-recbar'),btn=body.querySelector('.bw-rec');if(!bar)return;
  const rec=m.rec,rp=m.replay;
  if(btn){btn.classList.toggle('on',!!rec);btn.setAttribute('aria-pressed',rec?'true':'false');
    btn.title=rec?'Stop recording':'Record what you do here'}
  bar.hidden=!(rec||rp);
  bar.className='bw-recbar'+(rp?' replay':'');
  if(rp){
    bar.innerHTML=`<span class="rcd-dot play" aria-hidden="true">▶</span><div class="rcd-say"><b></b><span></span></div>
      <button class="endbtn rcd-stop">Stop</button>`;
    bar.querySelector('b').textContent=`Replaying “${rp.name||''}”`;
    bar.querySelector('.rcd-say span').textContent=`Step ${(rp.i|0)+1} of ${rp.n|0}${rp.words?': '+rp.words:''}`;
    bar.querySelector('.rcd-stop').onclick=()=>fetch('/api/recordings/stop',{method:'POST'});
  }else if(rec){
    bar.innerHTML=`<span class="rcd-dot" aria-hidden="true"></span><div class="rcd-say"><b></b><span></span></div>
      <button class="pact rcd-keep">Stop and keep</button><button class="endbtn rcd-drop">Discard</button>`;
    bar.querySelector('b').textContent=(RCD.into?'Recording into “'+RCD.into.name+'” · ':'Recording · ')+`${rec.count|0} step${rec.count===1?'':'s'}`;
    bar.querySelector('.rcd-say span').textContent=rec.last||'Do the task in the page. Passwords and codes are never kept.';
    bar.querySelector('.rcd-keep').onclick=()=>rcdStop(w,true);
    bar.querySelector('.rcd-drop').onclick=()=>rcdStop(w,false);
  }
}
async function rcdStart(w){
  try{await apiJSON('/api/recordings/record',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({on:true})});
    rcdPanel(w,null)}
  catch(e){toast('Could not start recording: '+e.message,{kind:'err'})}
}
async function rcdStop(w,keep){
  let r;
  try{r=await apiJSON('/api/recordings/record',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({on:false})})}
  catch(e){return toast('Could not stop recording: '+e.message,{kind:'err'})}
  const into=RCD.into;RCD.into=null;
  if(!keep){if(r.draft)fetch('/api/recordings/draft/'+encodeURIComponent(r.draft)+'/discard',{method:'POST'});return}
  if(r.empty||!r.draft)return toast('Nothing was recorded. Press, type or open something in the page first.',{kind:'warn'});
  if(into){
    // "Record browser steps here": the steps go into that flow at that place, by the draft the
    // server holds (never a list from this page)
    try{const got=await apiJSON('/api/recordings/'+encodeURIComponent(into.id)+'/steps',{method:'POST',
        headers:{'Content-Type':'application/json'},body:JSON.stringify({draft:r.draft,at:into.at})});
      RCD.steps=into.id;
      toast('✓ Added '+got.added+' browser step'+(got.added===1?'':'s')+' to “'+into.name+'”',{kind:'ok',label:'Open Missions',go:()=>openApp('jobs')})}
    catch(e){toast('Could not add them: '+e.message,{kind:'err'})}
    return;
  }
  rcdPanel(w,'save',r);
}
/* The panel over the page: the list, or the card that names a new recording. */
function rcdPanel(w,mode,data){
  const body=w.el.querySelector('.wbody'),pn=body&&body.querySelector('.bw-panel');if(!pn)return;
  RCD.panel[w.id]=mode||'';
  if(!mode){pn.hidden=true;pn.innerHTML='';return}
  pn.hidden=false;
  if(mode==='save')return rcdSaveCard(w,pn,data);
  pn.innerHTML=`<div class="rcd-h"><b>Recordings</b><button class="bw-b rcd-x" aria-label="Close">✕</button></div>
    <div class="rcd-scroll"><p class="rcd-p">Do something here once and replay it in a second or two, with no AI in between.</p>
    <button class="pact rcd-new"><i class="rcd-ic" aria-hidden="true"></i> Record what I do</button>
    <div class="job-flow-new"><input class="rcd-newname" maxlength="60" placeholder="Or name a flow and build it step by step" aria-label="New flow's name"><button class="endbtn rcd-make">＋ New flow</button></div>
    <div class="rcd-list" role="list"></div></div>`;
  pn.querySelector('.rcd-x').onclick=()=>rcdPanel(w,null);
  pn.querySelector('.rcd-new').onclick=()=>rcdStart(w);
  pn.querySelector('.rcd-make').onclick=async()=>{const i=pn.querySelector('.rcd-newname');if(await rcdNew(i.value))rcdPanel(w,'list')};
  const paint=list=>{
    const box=pn.querySelector('.rcd-list');if(!box)return;
    if(!list.length){box.innerHTML=`<div class="rcd-none">Nothing kept yet. Press Record, do the task in the page, then Stop and keep.</div>`;return}
    box.innerHTML='';list.forEach(r=>box.appendChild(rcdRow(w,r)));
  };
  paint(RCD.list);rcdLoad(true).then(l=>{if(RCD.panel[w.id]==='list')paint(l)});
}
function rcdRow(w,r){
  const el=document.createElement('div');el.className='rcd-row';el.setAttribute('role','listitem');
  const last=r.last&&r.last.at?(r.last.ok?`last run ${rcdTook(r.last.ms)}`:'last run stopped'):'not run yet';
  el.innerHTML=`<div class="rcd-top"><div class="rcd-nm"><b></b><span></span></div><button class="pact rcd-go">▶ Replay</button></div>
    <div class="rcd-vals"></div><div class="rcd-more" hidden></div>
    <div class="rcd-acts"><button class="endbtn rcd-steps">Steps</button><button class="endbtn rcd-sched">Schedule…</button><button class="endbtn rcd-xray" title="What runs where, on the Stage">⌖ X-ray</button><button class="endbtn rcd-del">Remove</button></div>`;
  el.querySelector('b').textContent=r.name;
  el.querySelector('.rcd-nm span').textContent=[`${r.count} step${r.count===1?'':'s'}`,(r.sites||[]).slice(0,2).join(', '),last,
    r.secret?'stops for you to type':'' ].filter(Boolean).join(' · ');
  // the missions that play it, each a door to that mission in the Mission Studio
  if((r.missions||[]).length&&typeof jobStudio==='function'){
    const by=document.createElement('div');by.className='rcd-by';by.append('Played by ');
    r.missions.forEach((m,i)=>{if(i)by.append(', ');const b=document.createElement('button');b.className='linkbtn';
      b.textContent=m;b.onclick=()=>{JOBS.tab='run';openApp('jobs');setTimeout(()=>jobStudio(m),200)};by.append(b)});
    el.querySelector('.rcd-nm').appendChild(by)}
  const vals=el.querySelector('.rcd-vals');
  Object.keys(r.values||{}).forEach(k=>{const lab=document.createElement('label');lab.textContent=k+' ';
    const inp=document.createElement('input');inp.dataset.v=k;inp.placeholder=r.values[k]||k;inp.setAttribute('aria-label',k);
    lab.appendChild(inp);vals.appendChild(lab)});
  if(!r.count){const g=el.querySelector('.rcd-go');g.disabled=true;g.title='Add a step first'}
  el.querySelector('.rcd-go').onclick=()=>{const v={};vals.querySelectorAll('input').forEach(i=>{if(i.value.trim())v[i.dataset.v]=i.value});rcdRun(r.id,v)};
  el.querySelector('.rcd-steps').onclick=()=>{const m=el.querySelector('.rcd-more');m.hidden=!m.hidden;
    if(!m.hidden){m.innerHTML='';const ol=document.createElement('ol');(r.steps||[]).forEach((s,i)=>{const li=document.createElement('li');
        const t=document.createElement('span');t.textContent=s;li.appendChild(t);
        // a step a person added (code, ask, app, send) can be taken out again
        if((r.work||[]).includes(i))li.className='rcd-work';
        {const x=document.createElement('button');x.className='endbtn rcd-x';x.textContent='Take out';
          x.setAttribute('aria-label','Take out step '+(i+1));x.onclick=()=>rcdDropStep(r,i);li.appendChild(x)}
        ol.appendChild(li)});m.appendChild(ol);
      m.appendChild(rcdAddStep(r));
      m.appendChild(rcdPlanBox(r));
      if((r.commits||[]).length){const lab=document.createElement('label');lab.className='rcd-trust';const cb=document.createElement('input');cb.type='checkbox';cb.checked=!!r.trusted;
        cb.onchange=()=>apiJSON('/api/recordings/'+encodeURIComponent(r.id),{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({trusted:cb.checked})}).catch(e=>toast(e.message,{kind:'err'}));
        lab.appendChild(cb);lab.appendChild(document.createTextNode(' Don’t ask before it presses '+r.commits.join(', ')));m.appendChild(lab)}
      (r.secrets||[]).forEach(x=>m.appendChild(rcdSecretRow(r,x)))}
    RCD.steps=m.hidden?'':r.id};
  if(RCD.steps===r.id)setTimeout(()=>{const m=el.querySelector('.rcd-more');if(m&&m.hidden)el.querySelector('.rcd-steps').click()},0);
  el.querySelector('.rcd-sched').onclick=()=>rcdSchedule(r);
  // what runs where, step by step, drawn from the flow itself (xray.recording)
  el.querySelector('.rcd-xray').onclick=()=>stageXray({recording:r.id},'X-ray · '+r.name);
  el.querySelector('.rcd-del').onclick=async()=>{
    if(!await osDialog({title:'Remove “'+r.name+'”?',message:'The recording goes. Nothing it did is undone.',confirmText:'Remove',danger:true}))return;
    try{await apiJSON('/api/recordings/'+encodeURIComponent(r.id),{method:'DELETE'})}catch(e){toast(e.message,{kind:'err'})}};
  return el;
}
/* A flow's work steps (recordings.WORK_KINDS): code, a question for one of your agents, an
   action of one of your apps, a message to your phone. Added by a person here, between the
   recorded browser steps; each runs through the gate as the agent replaying it. {last} in a
   step is the answer of the step before it. Text nodes and form fields only. */
var RCD_STEP_KINDS=[['code','Run code'],['ask','Ask an agent'],['app','Ask an app'],['send','Send a message']];
function rcdAddStep(r){
  const box=document.createElement('div');box.className='rcd-add';
  const head=document.createElement('div');head.className='rcd-addh';
  const kind=document.createElement('select');kind.setAttribute('aria-label','What kind of step');
  RCD_STEP_KINDS.forEach(([v,t])=>{const o=document.createElement('option');o.value=v;o.textContent=t;kind.appendChild(o)});
  const at=document.createElement('select');at.setAttribute('aria-label','Where it goes');
  for(let i=0;i<=(r.count||0);i++){const o=document.createElement('option');o.value=String(i);o.textContent=i===(r.count||0)?'at the end':'before step '+(i+1);at.appendChild(o)}
  at.value=String(r.count||0);
  const lab=document.createElement('b');lab.textContent='Add a step ';
  head.append(lab,kind,at);box.appendChild(head);
  const fields=document.createElement('div');fields.className='rcd-addf';box.appendChild(fields);
  const field=(name,ph,big)=>{const e=document.createElement(big?'textarea':'input');e.dataset.k=name;e.placeholder=ph;e.setAttribute('aria-label',ph);if(big)e.rows=big;fields.appendChild(e);return e};
  const draw=()=>{fields.innerHTML='';const k=kind.value;
    if(k==='code')field('code','Python to run, in the sandbox',4);
    if(k==='ask'){field('agent','Which agent, like analyst');field('task','What to ask. {last} is the step before’s answer',3)}
    if(k==='app'){field('app','Which app, like My Day');field('service','Its action, like summary (optional)');field('input','What to give it. {last} works here too',2)}
    if(k==='send'){const to=document.createElement('select');to.dataset.k='to';to.setAttribute('aria-label','Where to send');
      [['telegram','Your Telegram'],['whatsapp','Your WhatsApp'],['notify','This screen']].forEach(([v,t])=>{const o=document.createElement('option');o.value=v;o.textContent=t;to.appendChild(o)});
      fields.appendChild(to);field('text','What to send. {last} is the step before’s answer',2)}};
  kind.onchange=draw;draw();
  const go=document.createElement('button');go.className='pact';go.textContent='Add it';
  go.onclick=async()=>{const step={kind:kind.value};fields.querySelectorAll('[data-k]').forEach(e=>{step[e.dataset.k]=e.value});
    go.disabled=true;
    try{await apiJSON('/api/recordings/'+encodeURIComponent(r.id)+'/steps',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({at:+at.value,step})});toast('✓ Added. A mission that replays it needs saving again.',{kind:'ok'});RCD.steps=r.id}
    catch(e){toast(e.message,{kind:'err'});go.disabled=false}};
  box.appendChild(go);
  // or record what you do in the Web window, put in at the place chosen above
  const rec=document.createElement('button');rec.className='endbtn rcd-here';
  {const ic=document.createElement('i');ic.className='rcd-ic';ic.setAttribute('aria-hidden','true');
    rec.append(ic,document.createTextNode(' Record browser steps here'))}
  rec.title='Opens the Web window. What you do there goes into this flow at the place chosen above.';
  rec.onclick=()=>rcdRecordInto(r,+at.value);
  box.appendChild(rec);
  return box;
}
async function rcdDropStep(r,i){
  try{await apiJSON('/api/recordings/'+encodeURIComponent(r.id)+'/steps/'+i,{method:'DELETE'});RCD.steps=r.id}
  catch(e){toast(e.message,{kind:'err'})}
}
/* One password or code step: kept in your vault and typed for you on a replay, or typed by
   you each time. The value goes from this field to the vault and nowhere else; the box is
   text drawn as dots (secretField), never a password field, or the browser's own password
   manager offers to fill and save it. */
function rcdSecretRow(r,x){
  const el=document.createElement('div');el.className='rcd-sec';
  const say=document.createElement('div');say.className='rcd-secsay';
  const b=document.createElement('b');b.textContent=`Step ${x.step+1}: ${x.field||'a password or a code'}`;
  const sm=document.createElement('small');
  sm.textContent=x.kept?'Your vault keeps it and a replay types it for you.':'A replay stops here for you to type it.';
  say.append(b,sm);el.appendChild(say);
  const acts=document.createElement('div');acts.className='rcd-secacts';
  const url='/api/recordings/'+encodeURIComponent(r.id)+'/secret';
  if(x.kept){
    const f=document.createElement('button');f.className='endbtn';f.textContent='Forget it';
    f.onclick=async()=>{f.disabled=true;
      try{await apiJSON(url+'/'+x.step,{method:'DELETE'});toast('Forgotten. A replay asks you again.')}
      catch(e){toast(e.message,{kind:'err'});f.disabled=false}};
    acts.appendChild(f);
  }else{
    const id='rcd-sec-'+r.id+'-'+x.step;
    acts.innerHTML=secretField(id,'Type it once to keep it','rcd-secin');
    const inp=acts.querySelector('input');inp.setAttribute('aria-label','What goes into '+(x.field||'this step'));
    const k=document.createElement('button');k.className='pact';k.textContent='Keep in my vault';
    k.onclick=async()=>{
      if(!inp.value){inp.focus();return}
      k.disabled=true;
      try{await apiJSON(url,{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({step:x.step,value:inp.value})});
        inp.value='';toast('✓ Kept in your vault. A replay types it for you.',{kind:'ok'})}
      catch(e){toast(e.message,{kind:'err'});k.disabled=false}};
    inp.onkeydown=e=>{if(e.key==='Enter')k.click()};
    acts.appendChild(k);
  }
  el.appendChild(acts);
  return el;
}
/* A recording as a mission: Missions opens on the recipe that replays one on a schedule,
   with this recording chosen (jobPickable reads JOBS.want). The consent there lists the
   recording's steps, the sites and who presses what it posts; nothing is saved here. */
function rcdSchedule(r){
  JOBS.want={recipe:'replay-recording',answers:{recording:r.name}};JOBS.tab='run';JOBS.pick='';
  openApp('jobs');refreshApp('jobs');
}
function rcdSaveCard(w,pn,d){
  pn.innerHTML=`<div class="rcd-h"><b>Keep these steps?</b><button class="bw-b rcd-x" aria-label="Close">✕</button></div>
    <div class="rcd-scroll"><label class="rcd-f">Name<input class="rcd-name" maxlength="80" placeholder="What you’d call it, like “Download the invoices”"></label>
    <ol class="rcd-items"></ol>
    <p class="rcd-p rcd-warn" hidden></p>
    <p class="rcd-p">Passwords and codes are never kept: a replay stops there for you to type them.</p></div>
    <div class="rcd-btns"><button class="pact rcd-save">Keep</button><button class="endbtn rcd-cancel">Discard</button></div>`;
  const ol=pn.querySelector('.rcd-items');
  (d.items||[]).forEach((it,i)=>{
    const li=document.createElement('li');
    const lab=document.createElement('label');const cb=document.createElement('input');cb.type='checkbox';cb.checked=true;cb.dataset.i=i;cb.className='rcd-keepstep';
    lab.appendChild(cb);lab.appendChild(document.createTextNode(' '+it.words));li.appendChild(lab);
    if(it.can_ask){const a=document.createElement('label');a.className='rcd-ask';const ac=document.createElement('input');ac.type='checkbox';ac.dataset.ask=i;
      const nm=document.createElement('input');nm.placeholder='what to call it';nm.hidden=true;nm.maxLength=24;nm.dataset.askname=i;nm.setAttribute('aria-label','what to call this value');
      ac.onchange=()=>{nm.hidden=!ac.checked;if(ac.checked)nm.focus()};
      a.appendChild(ac);a.appendChild(document.createTextNode(' ask me each time '));a.appendChild(nm);li.appendChild(a)}
    ol.appendChild(li)});
  const warn=pn.querySelector('.rcd-warn');
  if((d.commits||[]).length){warn.hidden=false;warn.textContent='It presses '+d.commits.join(', ')+', which may post, send, pay or delete as you. A replay asks you first.'}
  const done=()=>{RCD.draft=null;rcdPanel(w,'list')};
  pn.querySelector('.rcd-x').onclick=pn.querySelector('.rcd-cancel').onclick=()=>{
    fetch('/api/recordings/draft/'+encodeURIComponent(d.draft)+'/discard',{method:'POST'});RCD.draft=null;rcdPanel(w,null)};
  pn.querySelector('.rcd-save').onclick=async()=>{
    const name=pn.querySelector('.rcd-name').value.trim();
    if(!name){pn.querySelector('.rcd-name').focus();return toast('Give it a name first')}
    const drop=[],ask={};
    pn.querySelectorAll('.rcd-keepstep').forEach(c=>{if(!c.checked)drop.push(+c.dataset.i)});
    pn.querySelectorAll('[data-ask]').forEach(c=>{if(c.checked){const n=pn.querySelector(`[data-askname="${c.dataset.ask}"]`);ask[c.dataset.ask]=(n&&n.value.trim())||'value'}});
    try{const r=await apiJSON('/api/recordings',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({draft:d.draft,name,drop,ask})});
      toast(`Kept “${r.recording.name}”. Replay it from here, the prompt bar, or by saying its name.`,{kind:'ok'});done()}
    catch(e){toast(e.message,{kind:'err'})}
  };
  setTimeout(()=>{const n=pn.querySelector('.rcd-name');n&&n.focus()},60);
}
/* Replay one. Opens the Web window so the replay is seen; a recording that posts or sends
   asks first unless you said it needn't. */
async function rcdRun(id,values,confirm){
  const r=(RCD.list||[]).find(x=>x.id===id);
  const need=r?Object.keys(r.values||{}).filter(k=>!(values||{})[k]):[];
  if(need.length){openApp('browser');const w=rcdBrowserWin();if(w)setTimeout(()=>rcdPanel(w,'list'),150);
    return toast('“'+r.name+'” needs '+need.join(', ')+'. Fill it in and press Replay.',{kind:'warn'})}
  let res;
  try{res=await fetch('/api/recordings/'+encodeURIComponent(id)+'/run',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({values:values||{},confirm:!!confirm})});}
  catch(e){return toast('Could not start the replay: '+e.message,{kind:'err'})}
  let j={};try{j=await res.json()}catch(e){}
  if(res.status===409&&j.confirm){
    if(await osDialog({title:'Replay “'+j.confirm.name+'”?',message:'It presses '+j.confirm.presses.join(', ')+', which may post, send, pay or delete as you.',confirmText:'Replay'}))
      return rcdRun(id,values,true);
    return;
  }
  if(!res.ok)return toast(j.error||'The replay could not start',{kind:'err'});
  if(!rcdBrowserWin())openApp('browser');
}
/* What the socket says: the list changed, a replay moved on or ended, the agent's steps are on offer. */
function rcdEvent(ev){
  if(ev.type==='recordings'){
    rcdLoad(true).then(()=>{(typeof winsOf==='function'?winsOf('browser'):[]).forEach(w=>{if(RCD.panel[w.id]==='list')rcdPanel(w,'list')});
      document.querySelectorAll('.job-flows').forEach(b=>{if(!b.contains(document.activeElement))jobFlows(b)})});
  }else if(ev.type==='recording_run'&&ev.phase==='end'){
    toast(ev.words||'The replay ended',ev.ok?{kind:'ok'}:{kind:'warn',label:'Show',go:()=>openApp('browser')});
  }else if(ev.type==='recording_offer'){
    RCD.draft=ev;
    const n=(ev.items||[]).length,what=`Keep those ${n} browser steps?`;
    const note='Next time they replay in a second or two, with no AI.';
    const here=typeof currentConv!=='undefined'&&ev.conversation_id&&currentConv===ev.conversation_id&&typeof feed!=='undefined'&&feed;
    if(here){
      const el=document.createElement('div');el.className='handoff rcd-offer';
      el.innerHTML=`<span class="ho-what"></span><span class="ho-note"></span><button class="ho-go">Keep as a recording</button>`;
      el.querySelector('.ho-what').textContent=what;el.querySelector('.ho-note').textContent=note;
      el.querySelector('.ho-go').onclick=()=>rcdOfferOpen(ev);
      feed.appendChild(el);
      // under the answer and in view: the feed's own follow only moves for a message
      // the chat's own follow (its scroller is not the feed), and never scrollIntoView,
      // which moves every ancestor: it shifted the whole window
      if(typeof scrollDown==='function'){scrollDown();setTimeout(scrollDown,80)}
    }else toast(what+' '+note,{label:'Keep',go:()=>rcdOfferOpen(ev)});
  }
}
function rcdOfferOpen(ev){
  openApp('browser');
  let n=0;const go=()=>{const w=rcdBrowserWin();if(w&&w.el.querySelector('.bw-panel'))rcdPanel(w,'save',ev);else if(n++<30)setTimeout(go,100)};
  go();
}

/* ---------------- quick actions: a name that is said or typed starts the thing, no model ----------------
   Asked for as "live audio transcription and quick actions … the response has to be super
   quick". A turn through a model is seconds. So before words go to the agent they are
   matched HERE, against what this desktop can already do by name: your recordings, the apps
   and places the prompt bar opens, and a few window actions. Whole names only, as the
   prompt bar's launcher: half a name starts nothing. Anything else goes to the agent as
   before. Jarvis calls this on the words as they arrive, so a match acts when the name has
   been said, without waiting for the pause that ends a sentence. */
var QUICK_OPEN=/^(?:please )?(?:open|show|go to|launch|bring up) (?:the |my )?(.+?)(?: app| settings| please)?$/;
var QUICK_ACTS=/^(minimi[sz]e all windows|bring the windows back|new chat|toggle voice)$/i;
function quickNorm(s){
  let t=String(s||'').toLowerCase();
  try{t=t.replace(/[^\p{L}\p{N}\s]/gu,' ')}catch(e){t=t.replace(/[^\w\s]/g,' ')}
  return t.replace(/\s+/g,' ').trim();
}
function quickFind(text){
  const said=quickNorm(text);
  if(!said||said.split(' ').length>9)return null;
  let bare=said;
  for(let i=0;i<2;i++)bare=bare.replace(/^(please )?(replay|run|do|start|play) (the |my )?/,'').replace(/ (recording|again|please|now)$/,'').trim();
  for(const r of (RCD.list||[])){
    const names=[r.name].concat(r.say||[]).map(quickNorm).filter(Boolean);
    if(names.includes(said)||names.includes(bare))return {kind:'recording',label:'Replay “'+r.name+'”',run:()=>rcdRun(r.id)};
  }
  const items=typeof palActions==='function'?palActions():[];
  const named=(it,want)=>quickNorm(it.label)===want||(it.words||[]).some(x=>quickNorm(x)===want);
  const m=said.match(QUICK_OPEN);
  if(m){const it=items.find(it=>!it.nat&&(it.id||it.place)&&named(it,m[1]));if(it)return {kind:'open',label:'Open '+it.label,run:it.run}}
  const act=items.find(it=>!it.nat&&!it.id&&!it.place&&QUICK_ACTS.test(it.label)&&named(it,said));
  if(act)return {kind:'action',label:act.label,run:act.run};
  return null;
}
/* Jarvis's ear: act on a name the moment it has been said and has stopped changing. */
var QUICK={t:0,last:'',hold:320};
function quickHear(text,isFinal,onAct){
  const hit=quickFind(text);
  clearTimeout(QUICK.t);
  if(!hit)return false;
  const fire=()=>{QUICK.last=quickNorm(text);try{hit.run()}catch(e){};onAct&&onAct(hit)};
  if(isFinal){fire();return true}
  QUICK.t=setTimeout(fire,QUICK.hold);
  return false;
}
/* Open the Web window and record into a flow at a place: what is kept goes there, not into a
   new recording (rcdStop). */
async function rcdRecordInto(r,at){
  RCD.into={id:r.id,at:at|0,name:r.name};
  let w=rcdBrowserWin();
  if(!w){openApp('browser');for(let i=0;i<40&&!(w=rcdBrowserWin());i++)await new Promise(f=>setTimeout(f,150))}
  if(!w){RCD.into=null;return toast('The Web window did not open',{kind:'err'})}
  if(typeof focusWin==='function')try{focusWin(w)}catch(e){}
  await rcdStart(w);
  toast('Recording into “'+r.name+'”. Do the steps in the page, then Stop and keep.',{kind:'info'});
}
/* A flow made here, not in the browser (POST /api/recordings/new): a name, then its steps. The
   Missions tab's Flows section and the Web window's list both offer it. */
async function rcdNew(name){
  name=String(name||'').trim();
  if(!name)return toast('Give the flow a name first',{kind:'warn'}),null;
  try{const got=await apiJSON('/api/recordings/new',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name})});
    RCD.steps=got.recording.id;await rcdLoad(true);
    toast('✓ Made “'+got.recording.name+'”. Add its first step.',{kind:'ok'});return got.recording}
  catch(e){toast(e.message,{kind:'err'});return null}
}
/* Missions → Flows: every flow, with ＋ New flow. The rows are the Web window's (rcdRow). What a
   flow is said once, by the tab (JOB_TAB_WORDS.flows). */
async function jobFlows(box){
  if(!box)return;
  box.innerHTML=`<div class="job-flow-new"><input class="job-flow-name" maxlength="60" placeholder="Name a new flow, like Morning orders" aria-label="New flow's name">
      <button class="pact job-flow-go">＋ New flow</button></div>
    <div class="rcd-list job-flow-list" role="list"></div>`;
  const inp=box.querySelector('.job-flow-name'),go=box.querySelector('.job-flow-go');
  const make=async()=>{go.disabled=true;const got=await rcdNew(inp.value);go.disabled=false;if(got){inp.value='';jobFlows(box)}};
  go.onclick=make;inp.onkeydown=e=>{if(e.key==='Enter')make()};
  const list=await rcdLoad(true),l=box.querySelector('.job-flow-list');if(!l)return;
  if(!list.length){l.innerHTML='<div class="rcd-none">No flows yet. Name one above and add its steps, or record one in the Web window.</div>';return}
  l.innerHTML='';list.forEach(r=>l.appendChild(rcdRow(null,r)));
}
/* ✦ Draft the steps: the AI proposes steps from the person's words (POST /api/recordings/{id}/plan,
   recordings.read_plan), and nothing is saved until the person adds each one. A part in a web page
   comes back as words, never as clicks: "Do it in the browser" hands it to their agent in Chat as
   their own message, the agent works in the shared browser, stops at a sign-in for them
   (browser_wait_for_person), and adds what it did to this flow on a card (flow_add_browser_steps).
   The state is RCD.plan[id]: the list repaints on every change, so a draft must outlive it. */
function rcdPlanState(id){RCD.plan=RCD.plan||{};return RCD.plan[id]||(RCD.plan[id]={q:'',items:[],dropped:[],busy:false,by:''})}
function rcdPlanBox(r){
  const st=rcdPlanState(r.id);
  const box=document.createElement('div');box.className='rcd-add rcd-plan';
  const head=document.createElement('b');head.textContent='✦ Draft the steps with AI';box.appendChild(head);
  const q=document.createElement('textarea');q.rows=2;q.maxLength=2000;q.value=st.q;
  q.placeholder='What should this flow do? Like: every morning, get yesterday’s orders from the shop’s admin page and send me the total';
  q.setAttribute('aria-label','What the flow should do');q.oninput=()=>{st.q=q.value};box.appendChild(q);
  const go=document.createElement('button');go.className='pact';go.textContent=st.busy?'Drafting…':'Draft the steps';go.disabled=st.busy;
  go.onclick=()=>rcdPlanAsk(r,st);box.appendChild(go);
  if(st.items.length){
    const note=document.createElement('div');note.className='mut rcd-plan-note';
    note.textContent='Proposed'+(st.by?' by '+st.by:'')+'. Nothing is added until you add it.';box.appendChild(note);
    const ol=document.createElement('ol');ol.className='rcd-plan-list';
    st.items.forEach((it,i)=>{const li=document.createElement('li');
      const t=document.createElement('span');t.textContent=it.words||it.what||'';li.appendChild(t);
      const b=document.createElement('button');b.className='endbtn';
      if(it.done){b.textContent=it.done;b.disabled=true}
      else if(it.kind==='browse'){b.textContent='Do it in the browser';b.title='Your agent does this in the Web window and asks you to sign in where a page needs it. Then it adds its steps to this flow, on a card you answer.';b.onclick=()=>rcdPlanBrowse(r,st,i)}
      else{b.textContent='Add';b.onclick=()=>rcdPlanAdd(r,st,i)}
      li.appendChild(b);ol.appendChild(li)});
    box.appendChild(ol)}
  if(st.dropped.length){const d=document.createElement('div');d.className='mut rcd-plan-note';
    d.textContent='Left out: '+st.dropped.slice(0,4).join('; ');box.appendChild(d)}
  return box;
}
async function rcdPlanAsk(r,st){
  if(!st.q.trim())return toast('Say what the flow should do',{kind:'warn'});
  st.busy=true;st.items=[];st.dropped=[];RCD.steps=r.id;rcdPlanRepaint();
  try{const d=await apiJSON('/api/recordings/'+encodeURIComponent(r.id)+'/plan',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({request:st.q})});
    st.items=d.items||[];st.dropped=d.dropped||[];st.by=d.by||''}
  catch(e){toast(e.message,{kind:'err'})}
  st.busy=false;rcdPlanRepaint();
}
/* a proposed step goes in at its place in the proposal (never past the end), through the same
   route a person's typed step does */
async function rcdPlanAdd(r,st,i){
  const it=st.items[i];if(!it)return;
  const step={};Object.keys(it).forEach(k=>{if(k!=='words'&&k!=='done')step[k]=it[k]});
  const cur=(RCD.list||[]).find(x=>x.id===r.id)||r;
  try{await apiJSON('/api/recordings/'+encodeURIComponent(r.id)+'/steps',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({at:Math.min(i,cur.count||0),step})});
    it.done='✓ Added';RCD.steps=r.id;rcdPlanRepaint()}
  catch(e){toast(e.message,{kind:'err'})}
}
async function rcdPlanBrowse(r,st,i){
  const it=st.items[i];if(!it)return;
  const cur=(RCD.list||[]).find(x=>x.id===r.id)||r;
  let task='';
  try{task=(await apiJSON('/api/recordings/'+encodeURIComponent(r.id)+'/browse',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({what:it.what,at:Math.min(i,cur.count||0)})})).task}
  catch(e){return toast(e.message,{kind:'err'})}
  it.done='Handed to your agent';rcdPlanRepaint();
  rcdHandToAgent(task);
}
/* the person's own message in a new chat: their agent's turn, gated as theirs */
async function rcdHandToAgent(task){
  openApp('chat');
  let i=null;for(let k=0;k<40&&!(i=$('#input'));k++)await new Promise(f=>setTimeout(f,100));
  if(!i)return toast('Chat did not open',{kind:'err'});
  if(typeof newChat==='function')newChat();
  await new Promise(f=>setTimeout(f,120));
  i.value=task;i.dispatchEvent(new Event('input'));
  for(let k=0;k<30&&!(ws&&ws.readyState===1);k++)await new Promise(f=>setTimeout(f,100));
  if(typeof send==='function')send();
  toast('Your agent is doing it in the Web window. Sign in there when it asks.',{kind:'info'});
}
function rcdPlanRepaint(){
  document.querySelectorAll('.rcd-plan').forEach(b=>{const row=b.closest('.rcd-row');if(!row)return;
    const r=(RCD.list||[]).find(x=>x.id===RCD.steps);if(r&&row.querySelector('.rcd-more')&&!row.querySelector('.rcd-more').hidden)b.replaceWith(rcdPlanBox(r))});
}
