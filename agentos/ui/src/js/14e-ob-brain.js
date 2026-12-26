/* Setup's "Give it a brain", for somebody who has never set up an AI (agentos/brainsetup.py).

   Asked for as "for a new noob person who doesn't understand how to set up an LLM it's very
   difficult", then "a lot easier for people who don't have an LLM: sign up in a cloud service which
   offers free tiers". The step used to ask for a provider, an API key and a model id, offered
   Ollama by name and printed install commands. Now it is plain choices:
   - Free, in the cloud (recommended when nothing else is here): Gemini, Groq or OpenRouter's free
     models, each a sign-in and a key with no card. The key starts on the model with the most room
     in the free allowance, and a second free key can be kept as a backup: when one allowance runs
     out for the day, fallback.py hands the turn to the other.
   - An AI service: pick one (Gemini says it's free to start), follow its numbered steps to the
     page where the key is, paste it. The key is CHECKED before it is saved, the model is the
     catalogue's, and a key pasted under the wrong service is moved there, said in words.
   - Free, on this computer: the server says whether it fits and which model, from the machine's
     own memory and disk. One button installs Ollama and downloads that model; it becomes the
     brain when it arrives (`use` on /api/models/pull), even if this page has gone.
   - An AI app already here (Claude Code and the rest): shown only when one is installed. A
     beginner never sees an install command; those are in Settings → AI providers.
   State lives in OB_BRAIN, because the wizard repaints its pane after every save.
   TUI: `bento setup` asks the same (brainsetup.py). SUI: this page, nothing more. */
var OB_BRAIN=OB_BRAIN||{way:'',prov:'google',more:false,res:null,busy:false,pull:null,d:null,backup:false};

async function obBrainWire(){
  const box=$('#ob-model-box');if(!box)return;
  let d=null;
  try{d=await apiJSON('/api/setup/brain')}catch(e){box.innerHTML=`<p class="mut">${esc(String(e.message||e))}</p>`;return}
  try{await loadBrains()}catch(e){}
  OB_BRAIN.d=d;
  const apps=(BRAINS.executors||[]).filter(e=>e.kind==='agent'&&e.available);
  OB_BRAIN.apps=apps;
  if(!OB_BRAIN.way)OB_BRAIN.way=apps.length?'app':(d.ollama.models||[]).length?'local':'free';
  obBrainPaint();
}

function obBrainPaint(){
  const box=$('#ob-model-box'),d=OB_BRAIN.d;if(!box||!d)return;
  const apps=OB_BRAIN.apps||[],L=d.local||{},have=(d.ollama&&d.ollama.models)||[];
  const rec=apps.length?'app':have.length?'local':'free';
  const now=d.default_model?`<p class="obb-now">✓ ${esc(agentName())} thinks with <b>${esc(obBrainName(d.default_model))}</b> now. Pick another way below to change it.</p>`:'';
  const card=(way,mark,title,blurb,off)=>`<button class="job-card${OB_BRAIN.way===way?' on':''}${off?' needs':''}" data-way="${way}">
      ${rec===way?'<span class="obb-rec">Recommended</span>':''}<span class="job-mark">${uiIcon(mark,20)}</span><b>${title}</b>
      <span class="job-blurb">${blurb}</span></button>`;
  // what Bento recommends is the first thing read: on a phone it was the last of four, with its button under the screen
  const ways=[['free','sparkles','Free, in the cloud','No AI yet? Sign in to Gemini, Groq or OpenRouter and paste the key they give you. No card needed.'],
    ['service','zap','A paid AI service','The smartest answers. Add a little credit with Claude, GPT or others and paste the key.'],
    ['local','home','Free, on this computer',have.length?`Already here: ${esc(have.slice(0,2).join(', '))}.`
      :L.fits?'Private and free, no account. Slower than a service, and it downloads once.':esc(L.why||''),!have.length&&!L.fits],
    ...(apps.length?[['app','terminal','An AI app you already have',`${esc(apps.map(a=>a.name).join(', '))} ${apps.length>1?'are':'is'} on this computer. Bento uses it, signed in as you.`]]:[])]
    .sort((x,y)=>(y[0]===rec)-(x[0]===rec)).map(x=>card(...x));
  box.innerHTML=`${now}
    <div class="job-cards obb-ways obb-n${apps.length?4:3}">
      ${ways.join('')}
    </div>
    <div id="obb-detail" class="obb">${obBrainDetail()}</div>`;
  box.querySelectorAll('.obb-ways .job-card').forEach(c=>c.onclick=()=>{OB_BRAIN.way=c.dataset.way;OB_BRAIN.res=null;OB_BRAIN.backup=false;obBrainPaint()});
  obBrainBind();
}

function obBrainName(m){
  const [p,...rest]=String(m||'').split('/');const id=rest.join('/');
  const g=((OB_BRAIN.d||{}).guide||[]).find(x=>x.id===p);
  if(p==='ollama')return id+' on this computer';
  return g?`${g.name} (${id})`:m;
}

function obBrainDetail(){
  const d=OB_BRAIN.d,w=OB_BRAIN.way;
  if(w==='service'||w==='free'){
    const free=w==='free',fl=d.free||[];
    // the paid way puts the paid services first; the free ones are the free way's, so no "free" tag here
    const list=(d.guide||[]).filter(g=>free?fl.includes(g.id):(g.short||OB_BRAIN.more||g.id===OB_BRAIN.prov))
      .sort((a,b)=>free?0:(a.free?1:0)-(b.free?1:0));
    const rest=(d.guide||[]).filter(g=>!g.short).map(g=>g.name).join(', ');
    if(!list.some(x=>x.id===OB_BRAIN.prov))OB_BRAIN.prov=(list[0]||d.guide[0]).id;
    const g=list.find(x=>x.id===OB_BRAIN.prov)||list[0];
    const r=OB_BRAIN.res;
    const tag=x=>free?'free, no card':esc(x.maker===x.name?'':x.maker);
    if(free&&r&&r.ok&&r.saved)return obBrainFreeDone(g,r);
    return `${OB_BRAIN.backup?`<p class="obb-why">A backup takes over when today's free allowance on the first one runs out. Pick a different service.</p>`:''}
      <div class="obb-provs" role="radiogroup" aria-label="Which service">${list.map(x=>
        `<button class="obb-prov${x.id===g.id?' on':''}" data-prov="${esc(x.id)}" role="radio" aria-checked="${x.id===g.id}">
          <b>${esc(x.name)}</b><small>${tag(x)}</small></button>`).join('')}
        ${free||OB_BRAIN.more?'':`<button class="obb-prov obb-more" data-more="1"><b>More…</b><small>${esc(rest)}</small></button>`}</div>
      ${d.admin?`<ol class="obb-steps">
        <li><span>Open ${esc(g.site)}.</span> <a class="endbtn" href="${esc(g.key_url)}" target="_blank" rel="noopener">Open ${esc(g.site.replace(/^the /,''))} ↗</a></li>
        ${g.steps.map(s=>`<li><span>${esc(s)}</span></li>`).join('')}
      </ol>
      <div class="obb-key">${secretField('obb-key','Paste the key here','')}
        <button class="wiz-next" id="obb-check"${OB_BRAIN.busy?' disabled':''}>${OB_BRAIN.busy?'Checking…':'Check and use it'}</button></div>
      <div id="obb-res" class="obb-res ${r?(r.ok?'ok':'bad'):''}" role="status">${r?(r.ok
        ?`✓ The key works. ${esc(agentName())} will think with <b>${esc(g.name)}</b> (${esc(r.model)}).${r.moved?' '+esc(r.moved):''}`
        :esc(r.error||'')):''}</div>
      <p class="mut obb-cost">${esc(free&&g.allowance?g.allowance:g.cost)} ${pInfo(d.subscription)}</p>`
      :`<p class="ghint">Only an admin can add a key on this machine. Ask them to, or choose another way.</p>`}`;
  }
  if(w==='local'){
    const have=(d.ollama&&d.ollama.models)||[],L=d.local||{},p=OB_BRAIN.pull;
    if(have.length)return `<div class="job-ways">${have.map((m,i)=>`<label class="job-way"><input type="radio" name="obb-local" value="${esc(m)}"${i?'':' checked'}>
        <b>${esc(m)}</b><em>on this computer, private and free</em></label>`).join('')}</div>
      <div class="job-go"><button class="wiz-next" id="obb-local-use">Use this one</button></div>`;
    if(!L.fits)return `<p class="ghint">${esc(L.why)}</p>`;
    if(!d.can_install)return `<p class="ghint">${esc(L.why)} Setting it up needs somebody at this computer, signed in as its admin.</p>`;
    return `<p class="obb-why">${esc(L.why)}</p>
      <div class="job-go"><button class="wiz-next" id="obb-local-go"${p&&!p.done?' disabled':''}>${p&&!p.done?'Setting it up…':'Set it up for me'}</button></div>
      <div id="obb-pull" class="obb-res ${p?(p.err?'bad':p.done?'ok':''):''}" role="status">${p?esc(p.text):''}</div>
      ${p&&!p.done?`<div class="obb-bar"><i style="width:${p.pct||2}%"></i></div>`:''}
      <p class="mut obb-cost">It uses Ollama (MIT licence) to run the model. Nothing leaves this computer.</p>`;
  }
  const apps=OB_BRAIN.apps||[];
  return `<div class="job-ways">${apps.map((a,i)=>`<label class="job-way"><input type="radio" name="obb-app" value="${esc(a.id)}"${i?'':' checked'}>
      <b>${esc(a.name)}</b><em>installed${a.detail?' · '+esc(a.detail):''}. It uses its own sign-in and model.</em></label>`).join('')}</div>
    <div class="job-go"><button class="wiz-next" id="obb-app-use">Use it</button></div>`;
}

/* After a free key works: what its allowance is, and the offer of a second one as a backup. The
   wizard waits here for Continue, rather than moving on by itself, so the offer can be read. */
function obBrainFreeDone(g,r){
  const d=OB_BRAIN.d,fl=d.free||[];
  const used=new Set([...(d.backups||[]),d.default_model||'',r.provider+'/'+r.model].map(m=>String(m).split('/')[0]));
  // one backup is enough to offer: with one kept, a third would be asked for in Settings
  const left=r.backup||(d.backups||[]).length?[]:fl.filter(id=>!used.has(id));
  const name=x=>((d.guide||[]).find(y=>y.id===x)||{}).name||x;
  return `<div class="obb-res ok" role="status">✓ The key works. ${r.backup
      ?`<b>${esc(g.name)}</b> is kept as a backup: it answers when the free allowance on the first one runs out for the day.`
      :`${esc(agentName())} will think with <b>${esc(g.name)}</b> (${esc(r.model)}).`}${r.moved?' '+esc(r.moved):''}</div>
    <p class="mut obb-cost">${esc(r.allowance||g.allowance||'')}</p>
    ${left.length?`<p class="obb-offer">Free allowances run out, usually late in a busy day. A second free key, from ${esc(left.map(name).join(' or '))}, takes over when that happens.</p>`:''}
    <div class="job-go obb-done"><button class="wiz-next" id="obb-continue">Continue</button>
      ${left.length?`<button class="endbtn" id="obb-backup">Add a backup free key</button>`:''}</div>`;
}

function obBrainBind(){
  const det=$('#obb-detail');if(!det)return;
  det.querySelectorAll('[data-prov]').forEach(b=>b.onclick=()=>{OB_BRAIN.prov=b.dataset.prov;OB_BRAIN.res=null;obBrainPaint()});
  const more=det.querySelector('[data-more]');if(more)more.onclick=()=>{OB_BRAIN.more=true;obBrainPaint()};
  const key=$('#obb-key'),chk=$('#obb-check');
  if(key){key.onpaste=()=>setTimeout(obBrainCheck,30);key.onkeydown=e=>{if(e.key==='Enter')obBrainCheck()}}
  if(chk)chk.onclick=obBrainCheck;
  const cont=$('#obb-continue');if(cont)cont.onclick=()=>{OB_BRAIN.res=null;OB_BRAIN.backup=false;obRefresh(true)};
  const bk=$('#obb-backup');if(bk)bk.onclick=async()=>{
    try{OB_BRAIN.d=await apiJSON('/api/setup/brain')}catch(e){}
    const d=OB_BRAIN.d,used=new Set([...(d.backups||[]),d.default_model||''].map(m=>String(m).split('/')[0]));
    OB_BRAIN.prov=(d.free||[]).find(id=>!used.has(id))||OB_BRAIN.prov;
    OB_BRAIN.backup=true;OB_BRAIN.res=null;obBrainPaint()};
  const lg=$('#obb-local-go');if(lg)lg.onclick=obBrainLocal;
  const lu=$('#obb-local-use');if(lu)lu.onclick=async()=>{
    const m=(det.querySelector('input[name=obb-local]:checked')||{}).value;if(!m)return;
    await fetch('/api/setup',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({default_model:'ollama/'+m})});
    await obBrainDone()};
  const au=$('#obb-app-use');if(au)au.onclick=async()=>{
    const eid=(det.querySelector('input[name=obb-app]:checked')||{}).value;if(!eid)return;
    const known=(BRAINS.executors||[]).find(x=>x.id===eid);
    const jd=await (await fetch('/api/brain',{method:'PUT',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({executor:eid,model:known?known.model:''})})).json().catch(()=>({}));
    if(jd.error)return obMsg(jd.error,'warn');
    await obBrainDone()};
}

async function obBrainCheck(){
  const key=(($('#obb-key')||{}).value||'').trim();
  if(!key){OB_BRAIN.res={ok:false,error:'Paste the key first.'};return obBrainPaint()}
  OB_BRAIN.busy=true;OB_BRAIN.res=null;obBrainPaint();
  const keep=key;
  let r=null;
  try{r=await (await fetch('/api/setup/check-key',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({provider:OB_BRAIN.prov,key:keep,save:true,free:OB_BRAIN.way==='free',backup:OB_BRAIN.backup})})).json()}catch(e){r={ok:false,error:'Couldn’t reach Bento. Is it still running?'}}
  OB_BRAIN.busy=false;
  if(r&&r.provider)OB_BRAIN.prov=r.provider;
  OB_BRAIN.res=r;
  obBrainPaint();
  const k=$('#obb-key');if(k&&!(r&&r.ok))k.value=keep;    // a refused key stays, to fix; a saved one is gone
  if(r&&r.ok&&r.saved){
    try{await loadConfig();await loadModels();await loadBrains()}catch(e){}
    // the free way waits for Continue (obBrainFreeDone); the rail is redrawn, the step kept
    if(OB_BRAIN.way==='free')return obRefresh(false);
    setTimeout(()=>{if(OB_BRAIN.res&&OB_BRAIN.res.ok)obRefresh(true)},1600);
  }
}

async function obBrainLocal(){
  const d=OB_BRAIN.d,L=d.local;
  OB_BRAIN.pull={text:'Getting ready…',pct:2,done:false};obBrainPaint();
  if(!d.ollama.installed){
    OB_BRAIN.pull.text='Installing Ollama, which runs the model…';obBrainPaint();
    let r=null;
    try{r=await (await fetch('/api/components/install',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({id:'ollama'})})).json()}catch(e){}
    if(!r||!r.ok){OB_BRAIN.pull={text:(r&&r.message)||'Ollama could not be installed.',err:true,done:true};return obBrainPaint()}
  }
  OB_BRAIN.pull={text:`Downloading ${L.model} (about ${L.size_gb} GB)…`,pct:3,done:false,model:L.model};obBrainPaint();
  const r=await (await fetch('/api/models/pull',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({name:L.model,use:true})})).json().catch(()=>({error:'Couldn’t reach Bento.'}));
  if(r.error){OB_BRAIN.pull={text:r.error,err:true,done:true};obBrainPaint()}
}

/* Called by the socket for every model_pull event (09-websocket.js). */
function obBrainPull(ev){
  const p=OB_BRAIN.pull;if(!p||p.done||ev.name!==p.model)return;
  if(ev.done){
    const bad=String(ev.status||'').startsWith('error');
    OB_BRAIN.pull={text:bad?'The download stopped: '+String(ev.status).slice(7):`✓ ${p.model} is ready. ${agentName()} will think with it.`,
      err:bad,done:true,model:p.model};
    obBrainPaint();
    if(!bad&&ev.used)setTimeout(obBrainDone,1400);
    return;
  }
  const m=/(\d+)%/.exec(ev.status||'');
  OB_BRAIN.pull={...p,pct:m?Math.max(3,+m[1]):p.pct,text:`Downloading ${p.model}… ${m?m[1]+'%':''}`};
  const bar=document.querySelector('#obb-detail .obb-bar i'),t=$('#obb-pull');
  if(bar)bar.style.width=OB_BRAIN.pull.pct+'%';
  if(t)t.textContent=OB_BRAIN.pull.text;
}

async function obBrainDone(){
  try{await loadConfig();await loadModels();await loadBrains()}catch(e){}
  obMsg('saved','ok');obRefresh(true);
}
