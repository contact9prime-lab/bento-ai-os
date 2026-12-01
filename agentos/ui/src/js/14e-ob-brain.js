/* Setup's "Give it a brain", for somebody who has never set up an AI (agentos/brainsetup.py).

   Asked for as "for a new noob person who doesn't understand how to set up an LLM it's very
   difficult". The step used to ask for a provider, an API key and a model id, offered Ollama by
   name and printed install commands. Now it is three plain choices:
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
var OB_BRAIN=OB_BRAIN||{way:'',prov:'google',more:false,res:null,busy:false,pull:null,d:null};

async function obBrainWire(){
  const box=$('#ob-model-box');if(!box)return;
  let d=null;
  try{d=await apiJSON('/api/setup/brain')}catch(e){box.innerHTML=`<p class="mut">${esc(String(e.message||e))}</p>`;return}
  try{await loadBrains()}catch(e){}
  OB_BRAIN.d=d;
  const apps=(BRAINS.executors||[]).filter(e=>e.kind==='agent'&&e.available);
  OB_BRAIN.apps=apps;
  if(!OB_BRAIN.way)OB_BRAIN.way=apps.length?'app':(d.ollama.models||[]).length?'local':'service';
  obBrainPaint();
}

function obBrainPaint(){
  const box=$('#ob-model-box'),d=OB_BRAIN.d;if(!box||!d)return;
  const apps=OB_BRAIN.apps||[],L=d.local||{},have=(d.ollama&&d.ollama.models)||[];
  const rec=apps.length?'app':have.length?'local':'service';
  const now=d.default_model?`<p class="obb-now">✓ ${esc(agentName())} thinks with <b>${esc(obBrainName(d.default_model))}</b> now. Pick another way below to change it.</p>`:'';
  const card=(way,mark,title,blurb,off)=>`<button class="job-card${OB_BRAIN.way===way?' on':''}${off?' needs':''}" data-way="${way}">
      ${rec===way?'<span class="obb-rec">Recommended</span>':''}<span class="job-mark">${mark}</span><b>${title}</b>
      <span class="job-blurb">${blurb}</span></button>`;
  box.innerHTML=`${now}
    <div class="job-cards obb-ways obb-n${apps.length?3:2}">
      ${card('service','⚡','An AI service','The quickest start and the smartest answers. You paste a key from the company that makes it. Gemini is free to start.')}
      ${card('local','⌂','Free, on this computer', have.length?`Already here: ${esc(have.slice(0,2).join(', '))}.`
        :L.fits?'Private and free, no account. Slower than a service, and it downloads once.':esc(L.why||''), !have.length&&!L.fits)}
      ${apps.length?card('app','▣','An AI app you already have',`${esc(apps.map(a=>a.name).join(', '))} ${apps.length>1?'are':'is'} on this computer. Bento uses it, signed in as you.`):''}
    </div>
    <div id="obb-detail" class="obb">${obBrainDetail()}</div>`;
  box.querySelectorAll('.obb-ways .job-card').forEach(c=>c.onclick=()=>{OB_BRAIN.way=c.dataset.way;OB_BRAIN.res=null;obBrainPaint()});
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
  if(w==='service'){
    const list=(d.guide||[]).filter(g=>g.short||OB_BRAIN.more||g.id===OB_BRAIN.prov);
    const g=(d.guide||[]).find(x=>x.id===OB_BRAIN.prov)||d.guide[0];
    const r=OB_BRAIN.res;
    return `<div class="obb-provs" role="radiogroup" aria-label="Which service">${list.map(x=>
        `<button class="obb-prov${x.id===g.id?' on':''}" data-prov="${esc(x.id)}" role="radio" aria-checked="${x.id===g.id}">
          <b>${esc(x.name)}</b><small>${esc(x.maker===x.name?'':x.maker)}${x.free?(x.maker===x.name?'':' · ')+'free to start':''}</small></button>`).join('')}
        ${OB_BRAIN.more?'':'<button class="obb-prov obb-more" data-more="1"><b>More…</b><small>DeepSeek, Kimi</small></button>'}</div>
      ${d.admin?`<ol class="obb-steps">
        <li><span>Open ${esc(g.site)}.</span> <a class="endbtn" href="${esc(g.key_url)}" target="_blank" rel="noopener">Open ${esc(g.site.replace(/^the /,''))} ↗</a></li>
        ${g.steps.map(s=>`<li><span>${esc(s)}</span></li>`).join('')}
      </ol>
      <div class="obb-key">${secretField('obb-key','Paste the key here','')}
        <button class="wiz-next" id="obb-check"${OB_BRAIN.busy?' disabled':''}>${OB_BRAIN.busy?'Checking…':'Check and use it'}</button></div>
      <div id="obb-res" class="obb-res ${r?(r.ok?'ok':'bad'):''}" role="status">${r?(r.ok
        ?`✓ The key works. ${esc(agentName())} will think with <b>${esc(g.name)}</b> (${esc(r.model)}).${r.moved?' '+esc(r.moved):''}`
        :esc(r.error||'')):''}</div>
      <p class="mut obb-cost">${esc(g.cost)} ${pInfo(d.subscription)}</p>`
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

function obBrainBind(){
  const det=$('#obb-detail');if(!det)return;
  det.querySelectorAll('[data-prov]').forEach(b=>b.onclick=()=>{OB_BRAIN.prov=b.dataset.prov;OB_BRAIN.res=null;obBrainPaint()});
  const more=det.querySelector('[data-more]');if(more)more.onclick=()=>{OB_BRAIN.more=true;obBrainPaint()};
  const key=$('#obb-key'),chk=$('#obb-check');
  if(key){key.onpaste=()=>setTimeout(obBrainCheck,30);key.onkeydown=e=>{if(e.key==='Enter')obBrainCheck()}}
  if(chk)chk.onclick=obBrainCheck;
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
    body:JSON.stringify({provider:OB_BRAIN.prov,key:keep,save:true})})).json()}catch(e){r={ok:false,error:'Couldn’t reach Bento. Is it still running?'}}
  OB_BRAIN.busy=false;
  if(r&&r.provider)OB_BRAIN.prov=r.provider;
  OB_BRAIN.res=r;
  obBrainPaint();
  const k=$('#obb-key');if(k&&!(r&&r.ok))k.value=keep;    // a refused key stays, to fix; a saved one is gone
  if(r&&r.ok&&r.saved){
    try{await loadConfig();await loadModels();await loadBrains()}catch(e){}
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
