/* ================= missions: what this machine does for you =================
   Three surfaces over one API (/api/jobs): the last beat of the first-run wizard,
   the onboarding arc's schedule step, and the standing Missions app. They share
   `jobPersonaBar`/`jobCards`/`jobForm` on purpose — the screen that gets somebody
   their first mission and the screen that gets them their fourth should not drift
   apart, because the second one is the habit and the first one is only the
   introduction.

   The first question is WHO IS ASKING. A founder, a coder and a consultant want
   different things from a machine that works while they do not, and a catalogue
   that opens with disk space is a catalogue a founder closes. The persona is a
   filter over ONE catalogue (theirs first, then everybody's, then the rest) —
   never a subset, because a consultant who also writes code must be able to
   reach the coder's missions.

   The app is also the VALUE surface: not "what is scheduled" but what each
   mission did this week, what it last said, and what it holds. Activity is not
   value; the last outcome, in words, is the closest a list can get.

   Everything user-facing here obeys the honesty rule: a delivery this machine
   cannot do is shown greyed with the sentence that would fix it, never hidden,
   and the folder or the addresses a mission will read are printed before it
   exists. Faces — GUI: this. SUI: identical. TUI: `bento job`.

   `var`, not `let` — this file is concatenated into one script and 14-docs-setup
   calls jobStep() from wizFinish. See CLAUDE.md on the TDZ trap. */
var JOBS={recipes:[],personas:[],persona:'',deliveries:[],installed:[],summary:null,ready:null,accounts:{},pick:'',busy:false,tab:'run',hist:null,histShow:'all',view:''};
var JOB_TABS=['run','history','build','routines'];
/* Run = the value view (what is running for you, what it did); History = every run that
   happened on its own, schedules included (14c-history.js); Build = the flows editor that used to be the Workflows app
   (13-fabric.js). One object underneath (a mission is a flow with a recipe), so the
   Build tab is where a mission a recipe made is edited, and where one is written from
   scratch. `openApp('fabric')` lands here on Build — see APP_ALIAS in 04-wm.js. */
/* What each tab is, in one line under the tabs. Asked as "what is routine for? also flows,
   it's getting a bit confusing". */
var JOB_TAB_WORDS={
  run:'Everything that runs on its own: a mission with a team, or your agent on a schedule. Tap Details to see how one runs and what it may use.',
  history:'Every time something ran without you.',
  build:'Every mission in detail: who works on it, what it may use, when it starts, and how it went.',
  routines:'Shortcuts on this desktop: a named list of actions you run with one click or a hot corner. Nothing here runs on its own.'};
/* A tab stored before Schedule was folded into Missions (2026-12) opens Missions. */
if(typeof JOBS!=='undefined'&&JOBS.tab==='schedule')JOBS.tab='run';
function jobTabs(){
  return `<div class="job-tabs">${segTabs('job-tabs',['Missions','History','Edit','Shortcuts'],Math.max(0,JOB_TABS.indexOf(JOBS.tab)),'jobSetTab')}</div>`
    +`<p class="job-tabsay">${esc(JOB_TAB_WORDS[JOBS.tab]||'')}</p>`;
}
function jobSetTab(i){JOBS.tab=JOB_TABS[i]||'run';if(typeof watchNote==='function')watchNote('view','jobs',JOBS.tab);refreshApp('jobs')}

async function jobsLoad(){
  try{const d=await (await fetch('/api/jobs')).json();
    JOBS.recipes=d.recipes||[];JOBS.personas=d.personas||[];JOBS.persona=d.persona||'';
    JOBS.deliveries=d.deliveries||[];JOBS.installed=d.installed||[];JOBS.summary=d.summary||null;JOBS.ready=d.ready||null;JOBS.accounts=d.accounts||{};
  }catch(e){JOBS.recipes=[];}
  return JOBS;
}

/* Can a mission run here at all? A flow runs on the built-in loop with a provider
   model, never through an executor — the only loop whose every step the PDP sees.
   A machine whose brain is Claude Code and has no provider set can chat and
   cannot run a mission, and the honest surface says so HERE, not in a failed row. */
function jobReadyLine(){
  const r=JOBS.ready;if(!r)return '';
  if(r.ok)return `<p class="mut job-ready">${esc(r.note)}</p>`;
  return `<div class="job-notready"><b>Missions cannot run here yet.</b> ${esc(r.note)} <em>${esc(r.fix)}</em>
    <button class="endbtn" onclick="SETTAB='providers';localStorage.setItem('settab','providers');openApp('settings')">Open AI providers</button></div>`;
}

/* Who is asking. One row of chips; the choice is saved per person (`persona` is
   a USER_KEY) and the server re-orders the catalogue. `onPick` redraws the cards. */
function jobPersonaBar(){
  return `<div class="job-who" role="radiogroup" aria-label="Who are you?">
    ${JOBS.personas.map(p=>`<button class="job-p${p.id===JOBS.persona?' on':''}" data-persona="${esc(p.id)}"
        role="radio" aria-checked="${p.id===JOBS.persona}" title="${esc(p.blurb)}">
        <span class="job-p-ic">${esc(p.icon||'○')}</span>${esc(p.label)}</button>`).join('')}
  </div>`;
}
function jobWirePersona(root,onPick){
  root.querySelectorAll('.job-p').forEach(b=>b.onclick=async()=>{
    const id=b.dataset.persona;
    if(JOBS.busy)return;JOBS.busy=true;
    try{
      const d=await (await fetch('/api/jobs/persona',{method:'PUT',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({persona:id===JOBS.persona?'':id})})).json();
      if(d.error){toast(d.error);return}
      JOBS.persona=d.persona||'';JOBS.recipes=d.recipes||JOBS.recipes;JOBS.pick='';
      if(typeof cfg!=='undefined'&&cfg)cfg.persona=JOBS.persona;
      if(typeof homeRender==='function')homeRender();
      root.querySelectorAll('.job-p').forEach(x=>{const on=x.dataset.persona===JOBS.persona;x.classList.toggle('on',on);x.setAttribute('aria-checked',on)});
      onPick&&onPick();
    }catch(e){toast('could not save that')}
    finally{JOBS.busy=false}
  });
}

/* The cards. With a persona chosen they come in two groups — theirs, then the
   rest — so the first three on screen are the ones written for them. `sel` is
   the id currently expanded, '' for none. */
function jobCards(sel){
  const p=JOBS.persona,who=JOBS.personas.find(x=>x.id===p);
  // an account it cannot run without: the card stays, greyed, with the sentence
  // that would fix it and the door — hidden reads as "this OS cannot do that"
  const missing=r=>(r.wants||[]).filter(a=>!((JOBS.accounts||{})[a]||{}).ready);
  const card=r=>{const miss=missing(r);
    return `<button class="job-card${r.id===sel?' on':''}${miss.length?' needs':''}" data-job="${esc(r.id)}" ${miss.length?`data-needs="${esc(miss.join(','))}"`:''}>
      <span class="job-mark">${esc(r.icon||'◇')}</span>
      <b>${esc(r.title)}</b>
      <span class="job-blurb">${esc(r.blurb)}</span>
      ${r.worth?`<span class="job-worth">${esc(r.worth)}</span>`:''}
      ${miss.length?`<span class="job-needs">${esc(miss.map(a=>((JOBS.accounts||{})[a]||{}).detail||('needs a '+a+' account')).join(' '))}</span>`:`<span class="job-eg">${esc(r.example)}</span>`}
    </button>`};
  if(!p||!who||p==='everyone')return `<div class="job-cards">${JOBS.recipes.map(card).join('')}</div>`;
  const mine=JOBS.recipes.filter(r=>(r.for||[]).includes(p)),rest=JOBS.recipes.filter(r=>!(r.for||[]).includes(p));
  return `<div class="job-grp">For a ${esc(who.label.toLowerCase())}</div>
    <div class="job-cards">${mine.map(card).join('')}</div>
    <div class="job-grp">And for anyone</div>
    <div class="job-cards">${rest.map(card).join('')}</div>`;
}

/* the two or three questions a recipe asks, plus the delivery picker */
function jobForm(r){
  const field=n=>{
    if(n.key==='deliver')return jobDeliver(n);
    const id='jf-'+n.key;
    if(n.kind==='folder')return `<label class="job-q"><span>${esc(n.label)}</span>
      <input id="${id}" value="${esc(n.default||'')}" spellcheck="false" autocomplete="off">
      ${n.help?`<em>${esc(n.help)}</em>`:''}</label>`;
    if(n.kind==='time')return `<label class="job-q"><span>${esc(n.label)}</span>
      <input id="${id}" type="time" value="${esc(n.default||'08:00')}"></label>`;
    if(n.kind==='day')return `<label class="job-q"><span>${esc(n.label)}</span>
      <select id="${id}">${WEEKDAY_NAMES.map(d=>`<option value="${d.toLowerCase()}" ${d.toLowerCase()===(n.default||'friday')?'selected':''}>${d}</option>`).join('')}</select></label>`;
    if(n.kind==='minutes')return `<label class="job-q"><span>${esc(n.label)}</span>
      <span class="job-mins"><input id="${id}" type="number" min="5" step="5" value="${esc(n.default||'60')}"> minutes</span>
      ${n.help?`<em>${esc(n.help)}</em>`:''}</label>`;
    if(n.kind==='choice'&&(n.choices||[]).length)return `<label class="job-q"><span>${esc(n.label)}</span>
      <select id="${id}">${n.choices.map(c=>`<option value="${esc(c[0])}" ${c[0]===(n.default||'')?'selected':''}>${esc(c[1])}</option>`).join('')}</select>
      ${n.help?`<em>${esc(n.help)}</em>`:''}</label>`;
    if(n.kind==='lines')return `<label class="job-q"><span>${esc(n.label)}</span>
      <textarea id="${id}" rows="3" placeholder="${esc(n.placeholder||'')}" spellcheck="false" autocomplete="off">${esc(n.default||'')}</textarea>
      ${n.help?`<em>${esc(n.help)}</em>`:''}</label>`;
    return `<label class="job-q"><span>${esc(n.label)}</span>
      <input id="${id}" value="${esc(n.default||'')}" placeholder="${esc(n.placeholder||'')}" spellcheck="false" autocomplete="off">
      ${n.help?`<em>${esc(n.help)}</em>`:''}</label>`;
  };
  return `<div class="job-form">${r.needs.map(field).join('')}
    <div class="job-consent" id="jf-consent"></div>
    <div class="job-go"><button class="wiz-next" id="jf-save">Set it up</button></div></div>`;
}

/* Delivery: every option, always — a way out that is not configured is shown
   with the sentence that would fix it rather than left out. Absent reads as
   "this OS cannot do that"; greyed reads as "not yet, and here is how". */
function jobDeliver(n){
  return `<div class="job-q"><span>${esc(n.label)}</span>
    <div class="job-ways">${JOBS.deliveries.map(d=>`
      <label class="job-way${d.ready?'':' off'}">
        <input type="radio" name="jf-deliver" value="${esc(d.id)}" ${d.ready?'':'disabled'}
          ${d.id==='report'?'checked':''}>
        <b>${esc(d.label)}</b><em>${esc(d.detail)}</em>
      </label>`).join('')}</div></div>`;
}

function jobAnswers(r){
  const a={};
  r.needs.forEach(n=>{
    if(n.key==='deliver'){a.deliver=(document.querySelector('input[name=jf-deliver]:checked')||{}).value||'report';return}
    const el=document.getElementById('jf-'+n.key);
    if(el)a[n.key]=el.value.trim();
  });
  return a;
}

/* Ask the server what saving this would grant, and print it. Debounced by the
   caller; a failure is silent because it is an aid, not the decision — the save
   itself refuses with the same message if the answers are bad. */
async function jobConsent(r){
  const box=document.getElementById('jf-consent');if(!box)return;
  try{
    const d=await (await fetch('/api/jobs/preview',{method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({recipe:r.id,answers:jobAnswers(r)})})).json();
    if(d.error){box.innerHTML=`<span class="job-warn">${esc(d.error)}</span>`;return}
    const reads=(d.reads||[]).map(p=>`<li>reads <code>${esc(p)}</code> — and nothing else</li>`).join('');
    const net=(d.net||[]);
    const reach=!net.length?'':net[0]==='*'?'<li>may read the open web (it is research)</li>'
      :`<li>may fetch ${net.length===1?'one address':net.length+' addresses'}: ${net.slice(0,3).map(u=>`<code>${esc(u)}</code>`).join(', ')}${net.length>3?' …':''} — and nothing else</li>`;
    const when=(d.triggers||[]).map(t=>{
      const c=t.config||{};
      if(t.kind==='cron'&&c.type==='daily')return `<li>runs every day at ${esc(c.at)}</li>`;
      if(t.kind==='cron'&&c.type==='weekly')return `<li>runs every ${esc(WEEKDAY_NAMES[+c.day||0])} at ${esc(c.at)}</li>`;
      if(t.kind==='cron'&&c.type==='interval')return `<li>runs every ${esc(c.minutes)} minutes</li>`;
      if(t.kind==='os_event')return `<li>runs when something changes in that folder</li>`;
      return '';
    }).join('');
    // signed-in sites: what it may do there, the site's own warning, and whether you are
    // signed in yet (Sign in opens it in the Web window, the same door as Settings → Websites)
    const sites=(d.sites||[]).map(s=>`<li>${esc(s.words)}${s.signed_in?' · <span class="job-ok">signed in</span>'
      :` · <span class="job-warn">not signed in yet</span> <button class="endbtn job-signin" data-site="${esc(s.site)}">Sign in</button>`}
      ${s.warn?`<div class="job-warn">${esc(s.warn)}</div>`:''}</li>`).join('');
    // a recording it replays: what it may press, where, and whether you are signed in there
    const recs=(d.recordings||[]).map(r=>{const out=Object.keys(r.signed_in||{}).filter(h=>!r.signed_in[h]);
      return `<li>${esc(r.words)}${out.map(h=>` · <span class="job-warn">not signed in on ${esc(h)} yet</span> <button class="endbtn job-signin" data-site="${esc(h)}">Sign in</button>`).join('')}
      ${r.warn?`<div class="job-warn">${esc(r.warn)}</div>`:''}</li>`}).join('');
    box.innerHTML=`<b>What you are agreeing to</b><ul>${when}${reads}${reach}${sites}${recs}
      <li>delivers by: ${esc((d.delivery||{}).label||'report')}</li>
      <li>${d.grants.length} permission${d.grants.length===1?'':'s'}, all revocable in Permissions</li></ul>`;
    box.querySelectorAll('.job-signin').forEach(b=>b.onclick=e=>{e.preventDefault();sitesSignIn(b.dataset.site)});
  }catch(e){}
}

/* Wire a rendered form: live consent, and the save. `after(res)` is what the
   surface does with the finished mission — the wizard shows a "run it now" beat,
   the app refreshes its list. */
function jobWire(root,r,after){
  root.querySelectorAll('.job-form input,.job-form textarea,.job-form select').forEach(el=>{
    let t=null;
    const go=()=>{clearTimeout(t);t=setTimeout(()=>jobConsent(r),260)};
    el.oninput=go;el.onchange=go;
  });
  jobConsent(r);
  const btn=root.querySelector('#jf-save');
  btn.onclick=async()=>{
    if(JOBS.busy)return;JOBS.busy=true;btn.disabled=true;const was=btn.textContent;btn.textContent='Setting it up…';
    try{
      const res=await (await fetch('/api/jobs',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({recipe:r.id,answers:jobAnswers(r)})})).json();
      if(res.error){
        const c=document.getElementById('jf-consent');
        if(c)c.innerHTML=`<span class="job-warn">${esc(res.error)}</span>`;
        return;
      }
      await jobsLoad();
      after(res);
    }finally{JOBS.busy=false;btn.disabled=false;btn.textContent=was}
  };
}

/* One place that wires "cards → form → saved" for any container. */
function jobPickable(box,after){
  box.querySelectorAll('.job-card').forEach(b=>b.onclick=()=>{
    const r=JOBS.recipes.find(x=>x.id===b.dataset.job);if(!r)return;
    if(b.dataset.needs){SETTAB='accounts';localStorage.setItem('settab','accounts');openApp('settings');return}
    JOBS.pick=r.id;
    box.querySelectorAll('.job-card').forEach(x=>x.classList.toggle('on',x===b));
    const slot=box.querySelector('.job-slot');
    slot.innerHTML=jobForm(r);
    if(typeof Motion!=='undefined')Motion.run(slot,[{opacity:0,transform:'translateY(10px)'},{opacity:1,transform:'none'}],
      {duration:220,easing:EASE.out});
    jobWire(slot,r,res=>after(slot,res));
    slot.scrollIntoView({block:'nearest',behavior:'smooth'});
  });
  // somebody came here to set one up with an answer already given (a recording's Schedule
  // button: rcdSchedule in 04h-recordings.js): open that recipe with it filled in, once
  // Kept for a few seconds, never used once and dropped: opening Missions paints it twice
  // (the window opening, then its refresh), and the second paint emptied the form the
  // first had just opened. Found by the live run: Schedule… landed on a bare catalogue.
  if(JOBS.want&&JOBS.want.at&&Date.now()-JOBS.want.at>4000)JOBS.want=null;
  if(JOBS.want){const wnt=JOBS.want,b=box.querySelector('.job-card[data-job="'+wnt.recipe+'"]');
    if(b&&!b.dataset.needs){wnt.at=wnt.at||Date.now();b.click();
      Object.keys(wnt.answers||{}).forEach(k=>{const el=document.getElementById('jf-'+k);
        if(el){el.value=wnt.answers[k];el.dispatchEvent(new Event('change'))}})}}
}
function jobRedrawCards(box){
  const cards=box.querySelector('.job-catalogue');if(!cards)return;
  cards.innerHTML=jobCards(JOBS.pick);
  const slot=box.querySelector('.job-slot');if(slot)slot.innerHTML='';
  jobPickable(box,box._jobAfter||(()=>{}));
}

/* ---------- the wizard's last beat ---------- */
/* Called by wizFinish once the setup report is on screen. The offer is real but
   never compulsory: "Not now" is a first-class button, because a first-run flow
   that will not let you past it is a first-run flow people learn to click through
   without reading. */
async function jobStep(container,onDone){
  await jobsLoad();
  if(!JOBS.recipes.length){onDone();return}
  const box=document.createElement('div');box.className='wiz-jobs';
  const name=(typeof WIZ!=='undefined'&&WIZ.agent_name)||'your agent';
  box.innerHTML=`<div class="wiz-jobs-head">
      <b>Last thing — what should I do for you every day?</b>
      <span>Say who you are and pick a mission. I'll do it from now on, without being asked, inside exactly the permissions it prints. You can change or stop it any time.</span>
    </div>
    ${jobReadyLine()}
    ${jobPersonaBar()}
    <div class="job-catalogue">${jobCards('')}</div>
    <div class="job-slot"></div>
    <button class="wiz-back" id="jf-skip">Not now — take me in →</button>`;
  container.appendChild(box);
  Motion.run(box,[{opacity:0,transform:'translateY(14px)'},{opacity:1,transform:'none'}],
    {duration:280,easing:EASE.out});
  container.scrollTop=container.scrollHeight;
  box.querySelector('#jf-skip').onclick=onDone;
  box._jobAfter=(slot,res)=>jobDone(slot,res,onDone,name);
  jobPickable(box,box._jobAfter);
  jobWirePersona(box,()=>jobRedrawCards(box));
}

/* The payoff screen. "Run it now" is the important button: a schedule nobody has
   seen fire is a promise, and a new user has no reason to believe one. */
function jobDone(slot,res,onDone,name){
  const reads=(res.reads||[]).map(p=>`<div class="sub">· reads ${esc(p)}</div>`).join('');
  slot.innerHTML=`<div class="job-done">
    <b>✓ ${esc(res.flow.name)}</b>
    <div class="sub">· runs ${esc(res.next||'when you say so')}</div>
    <div class="sub">· delivers: ${esc((res.delivery||{}).label||'to Reports')}</div>
    ${reads}
    ${res.substituted?`<div class="sub job-warn">· ${esc(res.substituted)}</div>`:''}
    <div class="job-go">
      <button class="wiz-next" id="jf-run">Run it now, so I can see it work</button>
      <button class="wiz-back" id="jf-enter">Take me in →</button></div></div>`;
  Motion.run(slot.firstElementChild,[{opacity:0,transform:'scale(.98)'},{opacity:1,transform:'none'}],
    {duration:260,easing:EASE.spring});
  slot.querySelector('#jf-enter').onclick=onDone;
  slot.querySelector('#jf-run').onclick=async()=>{
    const b=slot.querySelector('#jf-run');b.disabled=true;b.textContent=`${name} is on it…`;
    try{
      const d=await (await fetch(`/api/jobs/${encodeURIComponent(res.flow.name)}/run`,
        {method:'POST'})).json();
      if(d.error){b.textContent=d.error;b.disabled=false;return}
      onDone();
      // the run is live: show it, rather than describing it
      if(typeof fgWatch==='function')fgWatch(d.run_id); else openApp('fabric');
    }catch(e){b.textContent='could not start it';b.disabled=false}
  };
}

/* ---------- the standing app: what it does, and what it did ---------- */
function jobAgo(ts){
  if(!ts)return '';
  const s=Math.max(0,Date.now()/1000-ts);
  if(s<90)return 'just now';
  if(s<5400)return Math.round(s/60)+' min ago';
  if(s<129600)return Math.round(s/3600)+' h ago';
  return Math.round(s/86400)+' d ago';
}
function jobSummaryLine(s){
  if(!s||!s.missions)return '';
  const n=(v,w)=>`${v} ${w}${v===1?'':'s'}`;
  return `<div class="job-sum" title="What your missions did in the last seven days. Tokens are counted here; what they cost is priced per model in Usage.">
    <b>${n(s.missions,'mission')}</b>
    <span>this week: ${n(s.runs_7d,'run')}, ${s.ok_7d} delivered${s.failed_7d?`, <i class="job-bad">${s.failed_7d} failed</i>`:''}</span>
    <span>${(s.tokens_7d||0).toLocaleString()} tokens</span>
    <span>${n(s.grants,'permission')} held</span>
  </div>`;
}
function jobRow(j){
  const last=j.last||{};
  const st=last.status||'';
  const cls=st==='ok'?'ok':st==='parked'?'':st?'bad':'';
  const lastLine=!st?'<span class="job-last mut">has not run yet</span>'
    :`<span class="job-last ${cls}"><b>${esc(st==='parked'?'waiting for you':st)}</b> · ${esc(jobAgo(last.at))}${last.said?` · <q>${esc(last.said)}</q>`:''}</span>`;
  const kind=j.kind==='desk'?'<span class="job-kind">a department\u2019s desk</span>'
    :j.kind==='flow'?'<span class="job-kind">your own</span>'
    :j.kind==='builtin'?'<span class="job-kind">comes with Bento</span>':'';
  return `<div class="item job-row${j.enabled?'':' off'}${j.running?' live':''}">
    <div class="grow">
      <b>${esc(j.title||j.name)}</b> <span class="job-name">${esc(j.name)}</span>${kind}${j.running?'<span class="job-live">running</span>':''}${j.waiting?`<button class="job-live job-wait" onclick="openApp('brief')" title="It stopped to ask you something. Answer in the Brief and it carries on.">answer in the Brief</button>`:''}
      <div class="sub">${lastLine}</div>
      <div class="sub">${j.enabled?'next: '+esc(j.next):'switched off'} · this week: ${j.runs_7d} run${j.runs_7d===1?'':'s'}, ${j.ok_7d} ok · ${(j.tokens_7d||0).toLocaleString()} tokens · holds ${j.grants} permission${j.grants===1?'':'s'}</div>
    </div>
    <button class="endbtn" onclick="jobDetail(this,'${jsq(j.name)}')" aria-expanded="false">Details</button>
    ${j.kind==='desk'?'':`<button class="endbtn" onclick="jobRunNow('${jsq(j.name)}')">Run now</button>`}
    ${last.run_id?`<button class="endbtn" onclick="jobHistoryFor({mission:'${jsq(j.name)}'})">Runs</button>`:''}
    <button class="endbtn" onclick="jobEdit('${jsq(j.name)}')">Edit</button>
  </div>`;
}
/* Every flow is a mission, so the Missions tab is the one list. Grouped by the company each
   belongs to (company.of_flow), the open company first, then the others, then no company. */
function jobGroups(rows){
  const named=[...new Set(rows.map(j=>j.company||''))];
  if(named.length<2&&!named[0])return rows.map(jobRow).join('');
  const rank=c=>!c?2:(rows.find(j=>j.company===c&&j.company_open)?0:1);
  named.sort((a,b)=>rank(a)-rank(b)||a.localeCompare(b));
  return named.map(c=>{
    const mine=rows.filter(j=>(j.company||'')===c);
    const open=mine.some(j=>j.company_open);
    return `<div class="job-co"><h4>${c?esc(c):'Not in a company'}${c&&open?'<span class="job-co-open">open now</span>':''}</h4>${mine.map(jobRow).join('')}</div>`;
  }).join('');
}
/* Edit opens the editor for that mission. The editor reads the flows it knows, so a
   Missions tab opened first (Edit never shown) loads them before opening, or Edit
   opened an empty new mission. */
async function jobEdit(name){
  if(typeof FLOWS_CACHE!=='undefined'&&!FLOWS_CACHE.some(f=>f.name===name)){
    try{const fl=await apiJSON('/api/flows');FLOWS_CACHE=fl.flows||[]}catch(e){return toast(String(e.message||e))}
  }
  if(!FLOWS_CACHE.some(f=>f.name===name))return toast('that mission no longer exists');
  openFLW(name);
}
/* A mission taken apart, in the order it happens (missionview.py, GET
   /api/missions/{name}/detail; `bento job show` in a terminal). Asked as "I don't get the
   details, what the flow of the mission is, what are the things inside it". Built with
   text nodes: the brief, a step's words and a preview are model or page text. */
var JOB_DETAIL={open:''};
async function jobDetail(btn,name){
  const row=btn.closest('.job-row');if(!row)return;
  const had=row.nextElementSibling&&row.nextElementSibling.classList.contains('job-flow');
  document.querySelectorAll('.job-flow').forEach(e=>e.remove());
  document.querySelectorAll('.job-row [aria-expanded="true"]').forEach(b=>b.setAttribute('aria-expanded','false'));
  if(had&&JOB_DETAIL.open===name){JOB_DETAIL.open='';return}
  JOB_DETAIL.open=name;btn.setAttribute('aria-expanded','true');
  const box=document.createElement('div');box.className='job-flow';box.textContent='Reading…';row.after(box);
  let d;try{d=await apiJSON('/api/missions/'+encodeURIComponent(name)+'/detail')}catch(e){box.textContent=String(e.message||e);return}
  if(!box.isConnected)return;
  box.textContent='';box.append(jobFlowNode(d));
}
function jobFlowNode(d){
  const mk=(t,c,x)=>{const e=document.createElement(t);if(c)e.className=c;if(x!==undefined)e.textContent=x;return e};
  const root=mk('ol','jf');
  /* the same mission drawn as a chart of what runs where, on the Stage (xray.mission) */
  const xr=mk('li','jf-xray');const xb=mk('button','endbtn','⌖ X-ray: what runs where');xb.type='button';
  xb.onclick=()=>stageXray({mission:d.name},'X-ray · '+(d.title||d.name));xr.append(xb);root.append(xr);
  const step=(n,title,fill)=>{const li=mk('li','jf-step');li.append(mk('span','jf-n',String(n)));
    const b=mk('div','jf-b');b.append(mk('b','jf-h',title));fill(b);li.append(b);root.append(li);return b};
  const list=(b,items)=>{if(!items.length)return;const u=mk('ul','jf-l');items.forEach(x=>{const li=mk('li');
    if(typeof x==='string')li.textContent=x;else li.append(x);u.append(li)});b.append(u)};
  step(1,'Starts',b=>list(b,(d.starts||[]).map(s=>s.words+(s.armed?'':' (not armed: the mission is off)'))));
  step(2,'What it is told',b=>{const p=mk('div','jf-told',d.told||'(nothing written)');b.append(p);
    if((d.told||'').length>420){p.classList.add('clip');const m=mk('button','jf-more','Show all');m.type='button';
      m.onclick=()=>{p.classList.toggle('clip');m.textContent=p.classList.contains('clip')?'Show all':'Show less'};b.append(m)}});
  step(3,'Who works on it',b=>{
    b.append(mk('p','jf-p',`${d.master.name} ${d.master.words}.`));
    list(b,(d.roster||[]).map(m=>{const f=mk('span','jf-who');
      if(typeof avatarImg==='function'&&!m.linked){const s=mk('span');s.innerHTML=avatarImg(m.name,'av-tool');f.append(s)}
      f.append(mk('b','',m.name));
      const bits=[m.missing?'not on this machine any more':(m.why||m.about||''),m.brain,
        (m.tools||[]).length?'can use '+m.tools.slice(0,8).join(', ')+((m.tools.length>8)?'…':''):''].filter(Boolean);
      if(bits.length)f.append(mk('small','',' · '+bits.join(' · ')));return f}));});
  step(4,'Its executor',b=>{
    /* Laid out as an app's and an agent's are: each permission in words with its switch, and what
       the ledger says it was used for. Its sites, recordings, own tools and run limit are added and
       taken out here (PUT …/executor/parts), not in the Edit form: "too crowded in the mission". */
    const lim=d.limits||{},u=d.usage||{by_key:{},refused:[],days:30},ago=t=>t?jobAgo(t):'';
    b.append(mk('p','jf-p jf-exec-say',`What this mission may use, and what it used in the last ${u.days||30} days. Turn any part off here.`));
    const g=(d.grants||[]);
    if(g.length){const ul=mk('ul','jf-l jf-exec');g.forEach(x=>{
      const li=mk('li',(x.effect==='deny'?'deny':'')+(x.on===false?' off':''));
      const tx=mk('div','jf-gt');const s=mk('span','',x.say||((x.effect==='deny'?'never: ':'')+x.action+' on '+x.resource));
      s.title=x.action+' on '+x.resource+(x.note?' · '+x.note:'');tx.append(s);
      const k=(u.by_key||{})[x.key]||{};
      if(x.effect!=='deny')tx.append(mk('small','jf-use',k.used?`used ${k.used} time${k.used===1?'':'s'}, last ${ago(k.last)}`
        +(k.refused?` · refused ${k.refused}`:''):(k.refused?`refused ${k.refused}`:'not used yet')));
      li.append(tx);
      if(x.effect!=='deny'){const sw=mk('button','endbtn jf-sw',x.on===false?'Turn on':'Turn off');sw.type='button';
        sw.setAttribute('aria-pressed',x.on===false?'false':'true');sw.onclick=()=>jobExecSet(d.name,x.key,x.on===false);li.append(sw)}
      ul.append(li)});b.append(ul)}
    else b.append(mk('p','jf-p','It holds no permissions yet.'));
    if((u.refused||[]).length){b.append(mk('b','jf-sub','Refused, not in its executor'));
      list(b,u.refused.map(r=>`${r.action} on ${r.resource} · ${r.times} time${r.times===1?'':'s'}, last ${ago(r.last)}`))}
    // what a person adds to it: sites, recordings, its own tools, a run limit
    const P=d.parts||{sites:[],recordings:[],tools:[],runs_per_day:0};
    const add=mk('details','jf-add');add.append(mk('summary','',' Add to it: a site, a recording, a tool, a run limit'));
    if(JOB_DETAIL.addOpen===d.name)add.open=true;add.ontoggle=()=>{JOB_DETAIL.addOpen=add.open?d.name:''};
    const chips=(items,label,del)=>{const w=mk('div','jf-chips');items.forEach((it,i)=>{const c=mk('span','jf-chip',label(it));
      const x=mk('button','jf-x','✕');x.type='button';x.setAttribute('aria-label','Take out '+label(it));x.onclick=()=>del(i);c.append(x);w.append(c)});return w};
    const row=(title,info)=>{const r=mk('div','jf-addrow');const h=mk('b','',title);r.append(h);if(info)r.append(mk('small','mut',info));add.append(r);return r};
    const MODE={read:'reads only',ask:'acts, asks before posting',auto:'acts and posts on its own'};
    let r1=row('Sites it works on','in your signed-in browser');
    r1.append(chips(P.sites,s=>s.site+' · '+MODE[s.mode||'ask'],i=>jobExecParts(d.name,{sites:P.sites.filter((_,j)=>j!==i)})));
    const f1=mk('div','jf-form');const si=mk('input');si.placeholder='suno.com';si.setAttribute('aria-label','Site');
    const sm=mk('select');Object.keys(MODE).forEach(k=>{const o=mk('option','',MODE[k]);o.value=k;if(k==='ask')o.selected=true;sm.append(o)});
    sm.setAttribute('aria-label','What it may do there');
    const sb=mk('button','endbtn','Add');sb.type='button';sb.onclick=()=>{const v=si.value.trim();if(!v)return;
      jobExecParts(d.name,{sites:[...P.sites,{site:v,mode:sm.value}]})};f1.append(si,sm,sb);r1.append(f1);
    let r2=row('Recordings it may replay','kept in the Web window');
    r2.append(chips(P.recordings,n=>n,i=>jobExecParts(d.name,{recordings:P.recordings.filter((_,j)=>j!==i)})));
    const f2=mk('div','jf-form');const rs=mk('select');rs.setAttribute('aria-label','Recording');rs.append(mk('option','','Pick one…'));
    const rb=mk('button','endbtn','Add');rb.type='button';rb.onclick=()=>{if(rs.value)jobExecParts(d.name,{recordings:[...P.recordings,rs.value]})};
    f2.append(rs,rb);r2.append(f2);
    apiJSON('/api/recordings').then(x=>{(x.recordings||[]).map(r=>r.name).filter(n=>n&&!P.recordings.includes(n)).forEach(n=>{const o=mk('option','',n);o.value=n;rs.append(o)})}).catch(()=>{});
    let r3=row('Tools it uses itself','without handing the step to an agent');
    r3.append(chips(P.tools,n=>n,i=>jobExecParts(d.name,{tools:P.tools.filter((_,j)=>j!==i)})));
    const f3=mk('div','jf-form');const ti=mk('input');ti.placeholder='run_python, notify or mcp:server';ti.setAttribute('aria-label','Tool');
    const tb=mk('button','endbtn','Add');tb.type='button';tb.onclick=()=>{const v=ti.value.split(/[\s,]+/).filter(Boolean);if(v.length)jobExecParts(d.name,{tools:[...P.tools,...v]})};
    f3.append(ti,tb);r3.append(f3);
    let r4=row('Runs a day at most','0 is no limit');
    const f4=mk('div','jf-form');const ni=mk('input');ni.type='number';ni.min=0;ni.max=96;ni.value=P.runs_per_day||0;ni.setAttribute('aria-label','Runs a day at most');
    const nb=mk('button','endbtn','Save');nb.type='button';nb.onclick=()=>jobExecParts(d.name,{runs_per_day:Math.max(0,+ni.value||0)});
    f4.append(ni,nb);r4.append(f4);
    b.append(add);
    const more=[];if(d.memory)more.push('Memory: '+d.memory);
    if(d.db)more.push('Its own database: '+(typeof d.db==='string'?d.db:(d.db.words||Object.keys(d.db.declared||{}).join(', '))));
    list(b,more);
    b.append(mk('p','jf-p',`At most ${lim.steps||'?'} steps, ${lim.hand_overs||'?'} hand-overs and ${Math.round((lim.seconds||0)/60)||'?'} minutes a run.`
      +((d.own||{}).runs_per_day?` Today: ${d.own.runs_today||0} of the ${d.own.runs_per_day} run${d.own.runs_per_day===1?'':'s'} it may have.`:'')));
  });
  step(5,'Delivers',b=>list(b,(d.delivers||[]).map(s=>s.words)));
  step(6,'Last run',b=>{const l=d.last;
    if(!l){b.append(mk('p','jf-p','It has not run yet.'));return}
    b.append(mk('p','jf-p',`${l.status||'?'} · ${jobAgo(l.started)} · ${(l.tokens||0).toLocaleString()} tokens`));
    const u=mk('ol','jf-run');(l.steps||[]).forEach(s=>{const li=mk('li','jf-'+s.kind);
      if(s.who)li.append(mk('b','',s.who+' '));li.append(document.createTextNode(s.text));u.append(li)});
    if((l.steps||[]).length)b.append(u);
    if(l.more)b.append(mk('p','jf-p',`…and ${l.more} more steps.`));
    const go=mk('button','endbtn','All of this run');go.type='button';
    go.onclick=()=>jobHistoryFor({mission:d.name});b.append(go)});
  return root;
}
/* Add to or take from a mission's executor (flows.set_parts), then draw its details again in place. */
async function jobExecParts(name,parts){
  const r=await fetch('/api/missions/'+encodeURIComponent(name)+'/executor/parts',{method:'PUT',
    headers:{'Content-Type':'application/json'},body:JSON.stringify(parts)});
  const d=await r.json().catch(()=>({}));
  if(!r.ok)return toast(d.error||'could not change it',{kind:'err'});
  toast('Its executor is updated');JOB_DETAIL.addOpen=name;
  const box=document.querySelector('.job-flow');
  if(box){try{const x=await apiJSON('/api/missions/'+encodeURIComponent(name)+'/detail');box.textContent='';box.append(jobFlowNode(x))}catch(e){}}
}
async function jobExecSet(name,key,on){
  const r=await fetch('/api/missions/'+encodeURIComponent(name)+'/executor',{method:'PUT',
    headers:{'Content-Type':'application/json'},body:JSON.stringify({key,on})});
  const d=await r.json().catch(()=>({}));
  if(!r.ok)return toast(d.error||'could not change it',{kind:'err'});
  toast(on?'Turned on for this mission':'Turned off for this mission');
  // the open details are drawn again from the server, in place
  const box=document.querySelector('.job-flow');
  if(box){try{const d=await apiJSON('/api/missions/'+encodeURIComponent(name)+'/detail');
    const open=box.querySelector('details.jf-g');box.textContent='';box.append(jobFlowNode(d));
    if(open){const n=box.querySelector('details.jf-g');if(n)n.open=true}}catch(e){}}
}
async function renderJobs(body,w){
  if(JOBS.tab==='history')return renderJobHistory(body);
  if(JOBS.tab==='schedule')JOBS.tab='run';
  if(JOBS.tab==='routines'){
    // Everything that runs without you is here: missions (Run), how they are built
    // (Build), plain scheduled prompts (Schedule, the old Scheduler app) and named
    // routines and hot corners (Routines, the old Automations app). APP_FOLD, 04-wm.js.
    body.innerHTML=`<div class="fold-tabs">${jobTabs()}</div><div class="fold-body"></div>`;
    await renderAutomations(body.querySelector('.fold-body'),w);
    return;
  }
  if(JOBS.tab==='build'){
    body.innerHTML='<div class="pad"><p class="mut">Reading…</p></div>';
    await renderFabric(body,w);
    const pad=body.querySelector('.pad');if(pad)pad.insertAdjacentHTML('afterbegin',jobTabs());
    return;
  }
  body.innerHTML='<div class="pad"><p class="mut">Reading…</p></div>';
  await jobsLoad();
  /* Two views, never one long page. Reported as "the mission page is completely scattered,
     why does it have things in the bottom; you can have existing missions and the new mission
     option". YOUR MISSIONS is what this machine already does (missions, your agent on a schedule,
     flows), Details opening under the row. NEW MISSION is how to add one: describe it, or pick
     from the catalogue for who you are. Somebody arriving to set one up (a recipe picked
     elsewhere, a draft, a recording's Schedule…) lands on New mission; nothing standing yet
     lands there too. */
  const arriving=!!(JOBS.pick||JOBS.aiDraft||JOBS.want);
  if(arriving)JOBS.view='new';
  else if(!JOBS.view)JOBS.view=JOBS.installed.length?'list':'new';
  if(JOBS.view==='new')return jobNewView(body);
  const rows=jobGroups(JOBS.installed);
  body.innerHTML=`<div class="pad job-app">
    ${jobTabs()}
    <div class="job-head"><h3>Your missions</h3>
      <button class="pact" id="job-new">＋ New mission</button></div>
    ${jobReadyLine()}
    ${jobSummaryLine(JOBS.summary)}
    ${rows||`<p class="mut job-none">No missions yet. <button class="linkbtn" id="job-new2">Add your first</button>.</p>`}
    <div class="job-sched" id="job-sched"></div>
    <div class="job-flows"></div></div>`;
  /* Your agent on a schedule is a mission too, with your agent as its whole team: one list,
     one word (docs/design/blocks.md). The old Schedule tab is this section. */
  const sch=body.querySelector('#job-sched');if(sch&&typeof renderTasks==='function')renderTasks(sch,{inline:true});
  // flows: steps that replay the same way, built here or recorded in the Web window (04h)
  jobFlows(body.querySelector('.job-flows'));
  const toNew=()=>{JOBS.view='new';renderJobs(body)};
  body.querySelector('#job-new').onclick=toNew;
  const n2=body.querySelector('#job-new2');if(n2)n2.onclick=toNew;
  /* a repaint (a switch flipped, a run ended) keeps the mission you had open, open */
  if(JOB_DETAIL.open){const b=[...body.querySelectorAll('.job-row button[aria-expanded]')]
    .find(x=>(x.getAttribute('onclick')||'').includes("'"+jsq(JOB_DETAIL.open)+"'"));
    if(b){const keep=JOB_DETAIL.open;JOB_DETAIL.open='';jobDetail(b,keep)}else JOB_DETAIL.open=''}
}
/* New mission: describe your own first (the brain drafts it, switched off, with what it may
   use), then the catalogue for who you are. Back goes to Your missions, and so does a mission
   that was just made. */
function jobNewView(body){
  const who=JOBS.personas.find(x=>x.id===JOBS.persona);
  const any=JOBS.installed.length;
  body.innerHTML=`<div class="pad job-app job-new">
    ${jobTabs()}
    <div class="job-head">
      ${any?`<button class="endbtn" id="job-back">← Your missions</button>`:''}
      <h3>New mission</h3></div>
    ${jobReadyLine()}
    <div class="job-ai">
      <label for="job-ai-in">✦ Describe your own</label>
      <div class="job-ai-row"><textarea id="job-ai-in" rows="2" maxlength="2000"
        placeholder="Watch my Downloads folder and tell me on Telegram what lands there"></textarea>
        <button class="pact" id="job-ai-go">Draft it</button></div>
      <div class="job-ai-out" aria-live="polite">${JOBS.aiDraft?jobAIDraftHTML(JOBS.aiDraft):''}</div>
    </div>
    <h3 class="job-or">Or start from one that's ready</h3>
    <p class="mut job-whoq">${who?`Missions for a ${esc(who.label.toLowerCase())} first. Not you? Pick again.`:'Who are you? The list opens on your missions from then on.'}</p>
    ${jobPersonaBar()}
    <div class="job-catalogue">${jobCards(JOBS.pick)}</div>
    <div class="job-slot"></div></div>`;
  const back=body.querySelector('#job-back');
  if(back)back.onclick=()=>{JOBS.view='list';JOBS.pick='';JOBS.aiDraft=null;renderJobs(body)};
  body._jobAfter=(slot,res)=>{
    JOBS.pick='';JOBS.view='list';
    toast(`✓ ${res.flow.name} — runs ${res.next||'when you say so'}`);
    renderJobs(body);
  };
  jobPickable(body,body._jobAfter);
  jobWirePersona(body,()=>renderJobs(body));
  const go=body.querySelector('#job-ai-go'),inp=body.querySelector('#job-ai-in');
  go.onclick=()=>jobDraftAI(body);
  inp.onkeydown=e=>{if(e.key==='Enter'&&(e.metaKey||e.ctrlKey))jobDraftAI(body)};
  jobAIWire(body);
}
/* A mission from a sentence. The same draft as Build → Flows (POST /api/flows/draft,
   answered by this machine's brain — Claude Code included), shown HERE with what it
   would be allowed to do, because that list and the save are one computation
   (flows.declared_grants). It lands switched off: "Turn it on" is the grant, and it is
   the person's. Build shows it in full, with the editor. */
async function jobDraftAI(body){
  const inp=body.querySelector('#job-ai-in'),out=body.querySelector('.job-ai-out'),go=body.querySelector('#job-ai-go');
  const req=(inp.value||'').trim();if(!req)return toast('say what it should do');
  go.disabled=true;out.innerHTML='<p class="mut">drafting… (the brain designs it — this can take a minute)</p>';
  let r;
  try{r=await apiJSON('/api/flows/draft',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({request:req})})}
  catch(e){const o=body.querySelector('.job-ai-out'),g=body.querySelector('#job-ai-go');
    if(g)g.disabled=false;if(o)o.innerHTML='<p class="err">'+esc(e.message||String(e))+'</p>';return}
  // Kept in state, and the box looked up AGAIN: saving the draft broadcasts
  // `fabric_defs`, which re-renders this window while the request is still in flight —
  // the answer was written into the old, detached box and never seen.
  JOBS.aiDraft=r;
  const now=body.querySelector('.job-ai-out');
  if(now)now.innerHTML=jobAIDraftHTML(r);
  const g2=body.querySelector('#job-ai-go'),i2=body.querySelector('#job-ai-in');
  if(g2)g2.disabled=false;if(i2)i2.value='';
  jobAIWire(body);
}
function jobAIDraftHTML(r){
  const f=r.flow,grants=(r.would_grant||[]).filter(g=>g.effect!=='deny');
  const trig=(f.triggers||[]).map(t=>t.kind==='device'&&typeof devTrigWords==='function'?devTrigWords(t.config||{}):t.kind==='cron'?'on a schedule':t.kind==='os_event'?(t.config&&t.config.event==='file_change'?'when '+(t.config.path||'a folder')+' changes':'on '+(t.config&&t.config.event||'an event')):t.kind).join(', ');
  return `<div class="job-ai-card">
    <div class="job-ai-h"><b>${esc(f.name)}</b> <span class="brainchip">off until you turn it on</span>
      <span style="flex:1"></span><button class="endbtn" data-x aria-label="Dismiss">✕</button></div>
    <p>${esc(f.mission||f.description||'')}</p>
    <p class="mut">${esc(trig?'Starts '+trig+'.':'Starts when you run it.')} Team: ${esc((f.roster||[]).map(x=>x.subagent).join(', ')||'—')}</p>
    <details${grants.length<=6?' open':''}><summary>It would be allowed to (${grants.length})</summary>
      <ul>${grants.map(g=>`<li>${esc(jobGrantWords(g))}</li>`).join('')}</ul></details>
    <div class="job-ai-btns"><button class="pact" data-on>Turn it on</button>
      <button class="endbtn" data-build>Open in Build</button></div></div>`;
}
/* A declared grant in words: "use read_file", "read ~/Downloads". The row's note is the
   provenance ("granted by flow …") — true, and the same on every line, which told the
   person nothing about what they were agreeing to. */
function jobGrantWords(g){
  const r=String(g.resource||''),tail=r.replace(/^[a-z]+:(subagent\/)?/,'');
  const who=g.principal_kind==='subagent'?g.principal_id+' may ':'it may ';
  const verb={'tool.use':'use','fs.read':'read','fs.write':'write to','net.fetch':'fetch from',
    'agent.invoke':'hand work to','memory.read':'read memory','memory.write':'write memory',
    'mail.read':'read your mail','calendar.read':'read your calendar','skill.use':'use the skill',
    'agent.message':'ask','mcp.call':'call the MCP server','browser.read':'read pages, signed in as you, on',
    'browser.act':'click and type, as you, on','browser.commit':'post, send or submit on its own on'}[g.action];
  // a site's own warning rides on its read row (cdpbrowser.STRICT_SITES), said once
  if(g.action==='browser.read'&&/doesn't allow/.test(g.note||''))return who+verb+' '+tail+'. '+String(g.note).split('. ').slice(1).join('. ');
  if(!verb)return who+g.action+(tail?' '+tail:'');
  return who+verb+(tail&&!/memory|mail|calendar/.test(verb)?' '+tail:'');
}
function jobAIWire(body){
  const out=body.querySelector('.job-ai-out'),r=JOBS.aiDraft;if(!out||!r)return;
  const f=r.flow,q=s=>out.querySelector(s);
  if(q('[data-on]'))q('[data-on]').onclick=async()=>{JOBS.aiDraft=null;JOBS.view='list';await enableFlow(f.name,true);renderJobs(body)};
  if(q('[data-build]'))q('[data-build]').onclick=()=>{JOBS.aiDraft=null;FLOW_FOCUS=f.name;JOBS.tab='build';renderJobs(body)};
  if(q('[data-x]'))q('[data-x]').onclick=()=>{JOBS.aiDraft=null;out.innerHTML=''};
}

async function jobRunNow(name){
  try{
    const d=await (await fetch(`/api/jobs/${encodeURIComponent(name)}/run`,{method:'POST'})).json();
    if(d.error){toast(d.error);return}
    toast(`▶ ${name} started`);
    if(typeof fgWatch==='function')fgWatch(d.run_id);
  }catch(e){toast('could not start it')}
}
