/* ================= fabric app — subagents, flows, workflows, observability =================
   `var`, not `let`: the bundle is one concatenated script in filename order, and a
   top-level `let` here is in the temporal dead zone for anything earlier that reaches
   it (09-websocket.js calls fgApply on every fabric event). */
/* This is the BUILD tab of the Missions app (14a-jobs.js): flows, the agents on their
   rosters, and every run. It used to be its own app called Workflows; a mission IS a
   flow with a recipe behind it, so two apps over one table was one too many. Three
   sub-tabs, not five: "Executions" and "Observability" were both answering "what
   happened". The code underneath says `flows` throughout — see CLAUDE.md. */
var fabTab='flows';
var FAB_TABS=['flows','agents','runs'];
async function renderFabric(body,w){
  if(fabTab==='agents')return renderFabAgents(body);
  if(fabTab==='runs')return renderFabRuns(body);
  return renderFabFlows(body,w);
}
function fabTabs(){
  return `<div style="margin-bottom:12px">${segTabs('fab-tabs',['Missions','Agents','Runs'],
    Math.max(0,FAB_TABS.indexOf(fabTab)),'fabSetTab')}</div>`;
}
function fabSetTab(i){fabTab=FAB_TABS[i]||'flows';refreshApp('jobs')}
async function renderFabAgents(body){
  // the roster asks /api/avatars too: that is what gives a specialist made a moment
  // ago its face, the same one it will wear on the stage and beside its messages
  const [sa]=await Promise.all([fetch('/api/subagents').then(r=>r.json()),avatarsLoad()]);
  window.__subagents=Object.fromEntries(sa.subagents.map(s=>[s.name,s]));
  const cards=sa.subagents.map(s=>`<div class="teamcard" onclick="openSAW('${jsq(s.name)}')">
      ${avatarImg(s.name,'av-card')||`<div class="tile">${esc((s.name||'?')[0].toUpperCase())}</div>`}
      <div class="grow">
        <div class="n">${esc(s.name)}${s.builtin?'<span class="badge">built-in</span>':''}</div>
        <div class="meta">${s.brain?brainChip(s.brain.model,s.brain.provider_name):esc(s.model||'inherits OS model')}${s.brain&&s.brain.note?` <span class="mut" title="pinned to ${esc(s.brain.pinned)}">· ${esc(s.brain.note)}</span>`:''} · ${s.tools.length?s.tools.length+' tools':'safe read-only set'}${(s.skills||[]).length?' · '+s.skills.length+' skills':''} · autonomy ≤ ${esc(s.autonomy_cap)} · ${s.max_steps} steps / ${s.max_seconds}s</div>
        <div class="persona">${esc((s.soul||'').slice(0,120))}</div>
      </div>
      ${AVATARS.off?'':`<button title="change how ${esc(s.name)} looks — everywhere it appears" onclick="event.stopPropagation();avatarEdit('${jsq(s.name)}')">Look</button>`}
      <button title="try it in chat: @${esc(s.name)}" onclick="event.stopPropagation();testSubagent('${jsq(s.name)}')">Test in chat</button>
      ${(typeof USERS!=='undefined'&&(USERS.me||{}).multiuser)?`<button title="share a copy with everybody on this machine" onclick="event.stopPropagation();usersShare('agent','${jsq(s.name)}')">Share</button>`:''}
      <button title="delete" onclick="event.stopPropagation();delSubagent('${jsq(s.id)}')">✕</button></div>`).join('')
    ||'<p class="mut">No specialists yet — press ＋ New agent and describe the first one in a sentence.</p>';
  body.innerHTML=`<div class="pad">${fabTabs()}
    <button class="save" style="margin:0 0 12px" onclick="openSAW()">＋ New agent</button>
    ${cards}
    <p class="mut" style="margin-top:10px">Address any of them directly from Agent Chat (or Telegram / TUI) with
    <code>@name your task</code> — the run streams into the chat and is tracked under Runs.
    Click a card to edit. <i>inherit</i> follows the OS model; pin one to mix (e.g. generation local, validation on Claude).</p></div>`;
}
async function delSubagent(id){if(!await osConfirm('Delete this agent?','',{danger:true,confirmText:'Delete'}))return;await fetch('/api/subagents/'+id,{method:'DELETE'});refreshApp('fabric');}

/* --- subagent wizard: pick from what exists (tools, skills, models), don't type it --- */
var SAW=null;   // `var`: the flow editor borrows this wizard, so it is reached from more
                // than one place in the bundle (see the header note on the TDZ)
const SAW_PRESETS={
  'Read-only':['fetch_url','read_file','list_dir','recall','kg_query','system_info'],
  'Research':['fetch_url','read_file','list_dir','recall','kg_query','save_report'],
  'Files & shell':['run_command','read_file','write_file','list_dir','system_info'],
  'Builder':['create_app','read_file','list_dir','fetch_url','system_info'],
};
var SAW_MODELS=null;   // the Brain list from the last open: shown at once next time
/* The agent CLIs installed here, as brains an agent can be pinned to ("antigravity-cli/…",
   "codex/…", "claude-code/…"). That pin is how Claude Code, Antigravity CLI and Codex work
   on one team: the agent answers on its CLI through the run bridge, with this OS's
   tools and gate (fabric.agent_brain). Read from /api/brains, which says which CLIs
   are installed and can be driven; each offers its own documented models. */
async function cliBrainChoices(){
  let d;try{d=await apiJSON('/api/brains')}catch(e){return []}
  const out=[];
  (d.executors||[]).filter(e=>e.kind==='agent'&&e.available).forEach(e=>(e.models||[]).forEach(m=>
    out.push({id:e.id+'/'+(m.id||'default'),name:e.name+' · '+(m.id||'its own setting')})));
  return out;
}
async function brainChoices(){
  const [m,c]=await Promise.all([fetch('/api/models').then(r=>r.json()).catch(()=>null),cliBrainChoices()]);
  return m?{models:[...(m.models||[]),...c]}:(c.length?{models:c}:null);
}
async function openSAW(name,opts){
  // Tools and skills are this machine's own lists and answer in milliseconds. The
  // MODELS ask every provider, and the editor used to wait for them before drawing:
  // "the agent UI takes a lot of time to open". It opens now, and the Brain list is
  // filled in when it arrives (sawModelsArrive), without touching what was typed.
  const modelsP=brainChoices();
  const [tools,skills]=await Promise.all([
    fetch('/api/tools').then(r=>r.json()).catch(()=>({tools:[]})),
    fetch('/api/skills').then(r=>r.json()).catch(()=>({skills:[]}))]);
  const models={models:SAW_MODELS||[]};
  const ex=name?(window.__subagents||{})[name]:null;
  // onSaved/onCancel let another editor borrow this wizard: creating the specialist and
  // the flow that needs it is one thought, and making someone leave, create three
  // subagents and come back to re-pick them is how a good idea becomes a chore.
  SAW={step:1,exists:!!ex,tools:tools.tools||[],skills:skills.skills||[],models:models.models||[],q:'',
    onSaved:(opts||{}).onSaved||null,onCancel:(opts||{}).onCancel||null,
    // what "Draft it" brought besides the definition, all of it shown and editable
    // before Save: a look (a patch of the closed set + the whole face to preview) and
    // skills it proposes to CREATE (each ticked, each editable, none written until Save)
    look:null,lookRec:null,lookAbout:'',lookNote:'',useLook:true,newSkills:[],drafted:false,
    d:ex?{...ex,tools:[...(ex.tools||[])],skills:[...(ex.skills||[])]}
        :{name:(opts||{}).name||'',soul:(opts||{}).soul||'',model:'',
          tools:[...((opts||{}).tools||[])],skills:[],autonomy_cap:'balanced',
          max_steps:12,max_seconds:300,builtin:0,target:'local'}};
  drawSAW();
  const mine=SAW;
  modelsP.then(m=>{if(m&&m.models){SAW_MODELS=m.models;if(SAW===mine)sawModelsArrive(m.models)}});
}
/* The Brain list arrived after the editor opened: refill the one select, keep the
   choice, and leave every field somebody may be typing in alone. */
function sawModelsArrive(list){
  SAW.models=list;
  const sel=document.getElementById('sw-model');if(!sel)return;
  const keep=sel.value||SAW.d.model||'';
  sel.innerHTML=['<option value="">this machine\'s brain (the default)</option>']
    .concat(list.map(m=>`<option value="${esc(m.id)}">${esc(m.name&&m.name!==m.id?m.name:m.id)}</option>`)).join('');
  if(keep&&!list.some(m=>m.id===keep))sel.insertAdjacentHTML('beforeend',`<option value="${esc(keep)}">${esc(keep)} (not offered now)</option>`);
  sel.value=keep;
}
function sawClose(){const cb=SAW&&SAW.onCancel;SAW=null;drawSAW();if(cb)cb()}
/* Draft a specialist, or revise the one on screen. Same call either way — "make it also
   read files" and "make me one that reads files" are one question from two starting points. */
async function sawAi(){
  const ask=$('#sw-ai'),st=$('#sw-ai-status');
  const req=(ask&&ask.value||'').trim();
  if(!req)return toast('say what it should do');
  sawCollect();
  SAW.ask=req;
  if(st)st.innerHTML='thinking…';
  let r;
  try{
    r=await apiJSON('/api/subagents/compose',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({request:req,name:SAW.exists?SAW.d.name:''})});
  }catch(e){if(st)st.innerHTML='<span style="color:var(--err,#f87171)">'+esc(e.message||String(e))+'</span>';return}
  const dr=r.draft||{};
  const was={tools:[...(SAW.d.tools||[])],soul:SAW.d.soul||''};
  if(dr.look&&Object.keys(dr.look).length){
    SAW.look=dr.look;SAW.lookRec=dr.look_recipe||null;SAW.lookAbout=dr.look_about||'';
    SAW.lookNote=dr.look_note||'';SAW.useLook=true}
  const newSk=(dr.new_skills||[]).map(x=>({name:x.name,description:x.description||'',content:x.content||'',on:true}));
  if(newSk.length||!SAW.exists)SAW.newSkills=newSk;
  SAW.drafted=true;
  SAW.d=Object.assign(SAW.d,{
    name:SAW.exists?SAW.d.name:(dr.name||SAW.d.name),
    soul:dr.soul||SAW.d.soul,tools:dr.tools||[],skills:dr.skills||[],
    autonomy_cap:dr.autonomy_cap||SAW.d.autonomy_cap,
    max_steps:dr.max_steps||SAW.d.max_steps,max_seconds:dr.max_seconds||SAW.d.max_seconds});
  drawSAW();
  const s2=$('#sw-ai-status');
  const added=(SAW.d.tools||[]).filter(t=>!was.tools.includes(t));
  const gone=was.tools.filter(t=>!(SAW.d.tools||[]).includes(t));
  if(s2)s2.innerHTML=esc(
    (was.soul!==(SAW.d.soul||'')?'persona rewritten. ':'')
    +(SAW.look?'a look drafted. ':'')
    +(SAW.newSkills.length?SAW.newSkills.length+' new skill'+(SAW.newSkills.length>1?'s':'')+' proposed (step 2). ':'')
    +(added.length?'+'+added.join(', ')+' ':'')+(gone.length?'−'+gone.join(', ')+' ':'')
    +((dr.warnings||[]).join(' · ')))
    +' <span class="mut">not saved yet</span>';
}
/* The agent editor. Reported as "the UI for the agent needs to be better": three dots
   nobody could read as steps, a describe box and fields half as wide as the dialog,
   "subagent" on every line, and a Save only at the end of a drafted agent's third page.
   Now: the agent's face and name at the top, the three steps as named tabs you can jump
   between, describing it FIRST and at full width, trust as three plain choices rather
   than a select, and Save on every step once it has a name — a drafted agent is often
   ready as it arrives. One editor for Missions → Build and Settings → Agents. */
var SAW_STEPS=[['Who it is','Who'],['What it can use','Tools'],['Limits & trust','Limits']];
var SAW_CAPS=[['paranoid','Asks first','Anything but reading waits for you.'],
  ['balanced','Careful','Safe steps run; risky ones ask you, and are refused when nobody is watching.'],
  ['full','Trusted','Acts freely, within what it is granted. Never above this machine\'s own level.']];
function sawFace(d){
  // the drafted look first — it is what Save will give it — then the face it already has
  if(SAW.lookRec&&SAW.useLook&&typeof avatarRecipeImg==='function')
    return avatarRecipeImg(SAW.lookRec,'saw-face',SAW.lookAbout)||'';
  const img=d.name&&typeof avatarImg==='function'&&SAW.exists?avatarImg(d.name,'saw-face'):'';
  return img||`<div class="saw-face saw-tile" aria-hidden="true">${esc((d.name||'?')[0].toUpperCase())}</div>`;
}
/* Design (or redesign) the look before the agent exists: /api/avatars/preview writes
   nothing, and the patch is saved with the agent. The one designer, the closed set. */
async function sawLook(){
  const inp=$('#sw-look'),st=$('#sw-look-status');
  const desc=(inp&&inp.value||'').trim();if(!desc)return toast('say how it looks — a few words');
  sawCollect();
  if(st)st.textContent='designing…';
  let r;
  try{r=await apiJSON('/api/avatars/preview',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({description:desc,name:SAW.d.name||'',base:SAW.lookRec||undefined})})}
  catch(e){const s2=$('#sw-look-status');if(s2)s2.textContent=e.message||String(e);return}
  if(!SAW)return;
  SAW.look={...(SAW.look||{}),...r.patch};SAW.lookRec=r.recipe;SAW.lookAbout=r.about;
  SAW.lookNote=r.note||r.said||'';SAW.useLook=true;
  drawSAW();
}
function drawSAW(){
  let ov=$('#saw-ov');
  if(!SAW){ov&&ov.remove();return}
  if(!ov){ov=document.createElement('div');ov.id='saw-ov';ov.className='saw-ov';
    ov.onclick=e=>{if(e.target===ov)sawClose()};document.body.appendChild(ov);}
  const d=SAW.d,st=SAW.step;
  let inner='';
  if(st===1){
    const opts=['<option value="">this machine\'s brain (the default)</option>']
      .concat(SAW.models.map(m=>`<option value="${esc(m.id)}" ${d.model===m.id?'selected':''}>${esc(m.name&&m.name!==m.id?m.name:m.id)}</option>`))
      // its own pin, even before the list has arrived — or Next would unpin it
      .concat(d.model&&!SAW.models.some(m=>m.id===d.model)?[`<option value="${esc(d.model)}" selected>${esc(d.model)}</option>`]:[]).join('');
    inner=`<div class="saw-ai">
        <label for="sw-ai">✦ ${SAW.exists?'Ask for a change':'Describe it'}</label>
        <div class="sub">${SAW.exists
          ?'It rewrites the persona and tools below. Nothing is saved until you press Save.'
          :'Say what you need in a sentence, and it fills in all three steps. You can edit anything after.'}</div>
        <textarea id="sw-ai" rows="3" placeholder="${SAW.exists
          ?'let it read files too · make it stricter about sources'
          :'someone who watches my disk space and tells me when it is filling up'}">${esc(SAW.ask||'')}</textarea>
        <div class="saw-ai-go"><button class="save" onclick="sawAi()">✦ ${SAW.exists?'Apply':'Draft it'}</button>
          <span id="sw-ai-status" class="sub" aria-live="polite"></span></div>
      </div>
      <div class="saw-or"><span>${SAW.exists?'or edit it yourself':'or fill it in yourself'}</span></div>
      <label for="sw-name">Name</label>
      <div class="saw-at"><span>@</span><input id="sw-name" value="${esc(d.name)}" placeholder="researcher" autocomplete="off" ${SAW.exists?'disabled':''}></div>
      <div class="sub saw-hint">${SAW.exists?'The name is how it is addressed and granted, so it cannot change.':'Lower-case, one word. In chat you address it as <code>@name</code>.'}</div>
      <label for="sw-soul">Persona — its soul: who it is, and how it works</label>
      <textarea id="sw-soul" class="${SAW.drafted?'saw-drafted':''}" rows="${SAW.drafted?8:5}" placeholder="You research. Gather real information, verify it, return a dense sourced summary.">${esc(d.soul||'')}</textarea>
      <div class="sub saw-hint">${SAW.drafted?'Drafted from your description — read it, and change anything. This is what it is told every time it works.':'Written as “You …”. It is what the agent is told every time it works.'}</div>
      <label for="sw-look">Look</label>
      <div class="saw-look">
        ${sawFace(d)}
        <div class="grow">
          <div class="saw-look-about">${SAW.lookRec?esc(SAW.lookAbout)+(SAW.lookNote?` <span class="mut">— ${esc(SAW.lookNote)}</span>`:''):SAW.exists?'Its current look.':'A face is made for it when it is saved — or describe one.'}</div>
          <div class="saw-look-go"><input id="sw-look" placeholder="grey bun, glasses, a green hoodie" autocomplete="off">
            <button onclick="sawLook()">✦ ${SAW.lookRec?'Redesign':'Design'}</button></div>
          ${SAW.lookRec?`<label class="saw-use"><input type="checkbox" ${SAW.useLook?'checked':''} onchange="SAW.useLook=this.checked;sawCollect();drawSAW()"> Give it this look when I save</label>`:''}
          <span id="sw-look-status" class="sub" aria-live="polite"></span>
        </div></div>
      <label for="sw-model">Brain</label><select id="sw-model">${opts}</select>
      <div class="sub saw-hint">A pinned model is used when Settings → Agents lets agents use their own; otherwise it answers on this machine's brain.</div>`;
  }else if(st===2){
    const chips=Object.keys(SAW_PRESETS).map(p=>`<button class="sawchip" onclick="sawPreset('${jsq(p)}')">${p}</button>`).join('')
      +`<button class="sawchip" onclick="SAW.d.tools=[];sawRefreshList()">Clear all</button>`;
    const skl=SAW.skills.map(s=>`<label class="sawrow ${d.skills.includes(s.name)?'on':''}"><input type="checkbox" ${d.skills.includes(s.name)?'checked':''} onchange="sawSkill('${jsq(s.name)}',this.checked);this.closest('.sawrow').classList.toggle('on',this.checked)">
        <div class="grow"><div class="n">${esc(s.name)}</div><div class="d">${esc((s.description||'').slice(0,110))}</div></div></label>`).join('')
      ||'<p class="mut">No skills installed yet — add some in the Skills app.</p>';
    inner=`<div class="sawsub">Pick from what is already on this machine — its tools, connected MCP servers and installed skills. Nothing to type.</div>
      <div class="saw-chips">${chips}</div>
      <input id="sw-q" class="saw-q" placeholder="Search ${SAW.tools.length} tools by name or what they do…" value="${esc(SAW.q)}">
      <div id="sw-list" class="saw-list"></div>
      <div id="sw-count" class="sawsub saw-count"></div>
      ${SAW.newSkills.length?`<div class="sawgrp">New skills it would bring</div>
      <div class="sawsub">Drafted for this job. Read and edit them; each ticked one is created when you save, and a skill that already exists is never replaced.</div>
      ${SAW.newSkills.map((k,i)=>`<div class="saw-newsk ${k.on?'on':''}">
        <label class="saw-use"><input type="checkbox" ${k.on?'checked':''} onchange="SAW.newSkills[${i}].on=this.checked;this.closest('.saw-newsk').classList.toggle('on',this.checked)"> Create this skill</label>
        <label for="sw-nk-n${i}">Name</label><input id="sw-nk-n${i}" value="${esc(k.name)}" oninput="SAW.newSkills[${i}].name=this.value">
        <label for="sw-nk-d${i}">What it is for</label><input id="sw-nk-d${i}" value="${esc(k.description)}" oninput="SAW.newSkills[${i}].description=this.value">
        <label for="sw-nk-c${i}">What it says</label><textarea id="sw-nk-c${i}" rows="7" oninput="SAW.newSkills[${i}].content=this.value">${esc(k.content)}</textarea>
      </div>`).join('')}`:''}
      <div class="sawgrp">Skills it should follow</div>
      <div class="saw-skills">${skl}</div>
      <p class="mut saw-hint">Memory and skills (<code>use_skill</code>, <code>recall</code>, <code>kg_query</code>, <code>remember</code>) are always included. What it may actually DO with a tool is still decided in Permissions.</p>`;
  }else{
    const caps=SAW_CAPS.map(([v,t,x])=>`<label class="saw-cap ${d.autonomy_cap===v?'on':''}">
        <input type="radio" name="sw-cap" value="${v}" ${d.autonomy_cap===v?'checked':''}
          onchange="document.querySelectorAll('.saw-cap').forEach(e=>e.classList.toggle('on',e.contains(this)))">
        <div><div class="n">${t}</div><div class="d">${x}</div></div></label>`).join('');
    inner=`<div class="sawsub">How independent is it, and how much may one run take?</div>
      <div class="saw-caps" role="radiogroup" aria-label="How much it may do on its own">${caps}</div>
      <div class="saw-lims">
        <div><label for="sw-steps">Most steps in one run</label><input id="sw-steps" type="number" min="1" value="${d.max_steps}"></div>
        <div><label for="sw-secs">Most seconds in one run</label><input id="sw-secs" type="number" min="10" value="${d.max_seconds}"></div>
      </div>
      <div class="saw-sum">
        ${sawFace(d)}
        <div class="grow"><div class="n">@${esc(d.name||'name')}</div>
          <div class="d">${esc(d.model||'this machine\'s brain')} · ${d.tools.length?d.tools.length+' tools':'the safe read-only set'}${d.skills.length?' · '+d.skills.length+' skills':''}${SAW.newSkills.filter(k=>k.on).length?' · '+SAW.newSkills.filter(k=>k.on).length+' new skill'+(SAW.newSkills.filter(k=>k.on).length>1?'s':''):''}</div>
          <div class="persona">${esc((d.soul||'').slice(0,180))||'<span class="mut">no persona yet</span>'}</div>
          <div class="d">In chat: <code>@${esc(d.name||'name')} your task</code></div></div></div>`;
  }
  const tabs=SAW_STEPS.map((t,i)=>`<button role="tab" aria-selected="${i+1===st}" class="${i+1===st?'on':''}${i+1<st?' done':''}" onclick="sawGo(${i+1})"><b>${i+1}</b><span class="l">${t[0]}</span><span class="s">${t[1]}</span></button>`).join('');
  ov.innerHTML=`<div class="saw-box" role="dialog" aria-modal="true" aria-label="${SAW.exists?'Edit':'New'} agent" onclick="event.stopPropagation()">
    <div class="saw-head">${sawFace(d)}
      <div class="grow"><div class="sawh">${SAW.exists?'Edit @'+esc(d.name):'New agent'}</div>
        <div class="sawsub">${SAW.exists?'A specialist on your team.':'A specialist on your team: its own persona, tools and limits.'}</div></div>
      <button class="saw-x" title="Close" aria-label="Close" onclick="sawClose()">✕</button></div>
    <div class="saw-tabs" role="tablist">${tabs}</div>
    <div class="saw-body">${inner}</div>
    <div class="saw-foot">
      <button onclick="sawClose()">Cancel</button><span class="saw-sp"></span>
      ${st>1?`<button onclick="sawStep(-1)">← Back</button>`:''}
      ${st<3?`<button onclick="sawStep(1)">Next →</button>`:''}
      <button class="save" onclick="sawSave()" ${d.name||st===1?'':'disabled'}>Save</button>
    </div></div>`;
  if(st===1){const n=$('#sw-name');if(n)n.oninput=()=>{const f=$('#saw-ov .saw-head .saw-tile');if(f)f.textContent=(n.value||'?')[0].toUpperCase()}}
  if(st===2){ // search filters the list in place — the field never loses focus
    const q=$('#sw-q');
    q.oninput=()=>{SAW.q=q.value;sawRefreshList()};
    sawRefreshList();
  }
}
function sawRefreshList(){
  const box=$('#sw-list'),d=SAW.d,q=SAW.q.toLowerCase().trim();
  if(!box)return;
  const hit=t=>!q||t.name.toLowerCase().includes(q)||(t.description||'').toLowerCase().includes(q);
  // group: OS tools first, then one group per connected MCP server (mcp_<server>_<tool>)
  const groups={};
  SAW.tools.filter(hit).forEach(t=>{
    const g=t.name.startsWith('mcp_')?('MCP · '+(t.name.split('_')[1]||'server')):'OS tools';
    (groups[g]=groups[g]||[]).push(t);
  });
  const row=t=>{const on=d.tools.includes(t.name);
    return `<label class="sawrow ${on?'on':''}"><input type="checkbox" ${on?'checked':''}
      onchange="sawTool('${jsq(t.name)}',this.checked);this.closest('.sawrow').classList.toggle('on',this.checked)">
      <div class="grow"><div class="n">${esc(t.name)}</div><div class="d">${esc((t.description||'').slice(0,130))}</div></div></label>`};
  box.innerHTML=Object.entries(groups).map(([g,ts])=>
    `<div class="sawgrp">${esc(g)} · ${ts.length}</div>`+ts.slice(0,80).map(row).join('')).join('')
    ||'<p class="mut" style="padding:8px 2px">Nothing matches — try a different word (search also looks at descriptions).</p>';
  const c=$('#sw-count');
  if(c)c.innerHTML=d.tools.length
    ?`Selected <b style="color:var(--txt)">${d.tools.length}</b>: ${d.tools.slice(0,10).map(esc).join(', ')}${d.tools.length>10?' …':''}`
    :'Nothing selected — it gets the safe read-only set.';
}
function sawCollect(){
  const d=SAW.d;
  if(SAW.step===1){if($('#sw-name'))d.name=$('#sw-name').value.trim();d.soul=$('#sw-soul').value;d.model=$('#sw-model').value;}
  if(SAW.step===3){const c=document.querySelector('input[name="sw-cap"]:checked');if(c)d.autonomy_cap=c.value;d.max_steps=+$('#sw-steps').value||12;d.max_seconds=+$('#sw-secs').value||300;}
}
function sawStep(delta){sawGo(SAW.step+delta)}
function sawGo(n){sawCollect();n=Math.min(3,Math.max(1,n));
  if(SAW.step===1&&n>1&&!SAW.d.name){toast('give it a name first');const i=$('#sw-name');if(i)i.focus();return}
  SAW.step=n;drawSAW()}
function sawTool(name,on){const t=SAW.d.tools;if(on&&!t.includes(name))t.push(name);if(!on)SAW.d.tools=t.filter(x=>x!==name);
  const c=$('#sw-count');if(c)sawRefreshCount();}
function sawRefreshCount(){const d=SAW.d,c=$('#sw-count');
  if(c)c.innerHTML=d.tools.length
    ?`Selected <b style="color:var(--txt)">${d.tools.length}</b>: ${d.tools.slice(0,10).map(esc).join(', ')}${d.tools.length>10?' …':''}`
    :'Nothing selected — it gets the safe read-only set.';}
function sawSkill(name,on){const s=SAW.d.skills;if(on&&!s.includes(name))s.push(name);if(!on)SAW.d.skills=s.filter(x=>x!==name)}
function sawPreset(p){SAW.d.tools=[...SAW_PRESETS[p]];sawRefreshList()}
async function sawSave(){
  sawCollect();
  const d=SAW.d;if(!d.name){toast('give it a name first');const i=$('#sw-name');if(i)i.focus();return}
  const cb=SAW.onSaved;
  // a refusal is said, and the editor stays open with everything typed in it
  const newSk=SAW.newSkills.filter(k=>k.on&&k.name.trim()&&k.content.trim())
    .map(k=>({name:k.name.trim(),description:k.description,content:k.content}));
  const body={...d,...(newSk.length?{new_skills:newSk}:{}),...(SAW.look&&SAW.useLook?{look:SAW.look}:{})};
  let rep;
  try{rep=await apiJSON('/api/subagents',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})}
  catch(e){toast('could not save @'+d.name+': '+(e.message||e),{kind:'err'});return}
  // what came with it, said — and what did not
  if(rep&&(rep.skills_created||[]).length)toast('new skill'+(rep.skills_created.length>1?'s':'')+' created: '+rep.skills_created.join(', '));
  if(rep&&(rep.skills_kept||[]).length)toast('kept your existing '+rep.skills_kept.join(', ')+' — not replaced',{kind:'info'});
  if(rep&&rep.look_error)toast(rep.look_error,{kind:'warn'});
  SAW=null;drawSAW();
  if(cb){cb(d.name);return}          // an editor borrowed the wizard; it owns what happens next
  toast('saved — address it in chat with @'+d.name,{label:'Try it',go:()=>testSubagent(d.name)});refreshApp('fabric');
}
function testSubagent(name){
  // test runs live in the chat: open it with the mention prefilled
  openApp('chat');
  setTimeout(()=>{const i=$('#input');if(i){i.value='@'+name+' ';i.focus();i.dispatchEvent(new Event('input'))}},250);
  toast('type the task after @'+name+' — the run streams right here and lands under Missions → Build → Runs');
}

/* The static-DAG "workflow" engine, its tool and its API are gone (2026-09). A flow
   does the same job and decides at run time, and one word meaning two things on one
   screen was the trap CLAUDE.md warned about. */


async function fabPlaneStats(){
  const o=await fetch('/api/fabric/observability').then(r=>r.json());
  const runs=(await fetch('/api/fabric/runs?limit=40').then(r=>r.json()));
  const dur=r=>r.finished_at?`${Math.round(r.finished_at-r.started_at)}s`:'…';
  const badge=s=>`<b style="color:${s==='ok'?'var(--ok,#34d399)':s==='running'?'var(--acc,#5eead4)':'var(--err,#f87171)'}">${esc(s)}</b>`;
  const live=runs.live.map(i=>`<div class="item"><div class="grow"><b>${esc(i.ref)}</b> <span class="sub">beat ${Math.round(Date.now()/1000-i.last_beat)}s ago${i.stale?' · <b style="color:var(--err,#f87171)">STALE</b>':''}</span></div>
      <button onclick="cancelRun('${jsq(i.run_id)}')">⏹</button></div>`).join('');
  const planes=Object.entries(o.per_plane).map(([k,p])=>`<tr><td>${esc(k)}</td><td>${p.runs}</td><td>${p.ok}</td>
      <td>${p.faults?`<b style="color:var(--err,#f87171)">${p.faults}</b>`:0}</td>
      <td>${p.runs?Math.round(p.secs/p.runs):0}s</td><td>${p.tokens_in+p.tokens_out}</td></tr>`).join('');
  const rows=runs.runs.map(r=>`<div class="item" style="cursor:pointer" onclick="showRun('${jsq(r.id)}')">
      <div class="grow"><span class="lbadge" style="margin-right:4px">${r.kind==='workflow'?'flow':'agent'}</span><b>${esc(r.ref)}</b> ${badge(r.status)}
        <div class="sub">${new Date(r.started_at*1000).toLocaleString()} · ${dur(r)} · ${(r.tokens_in||0)+(r.tokens_out||0)} tok · model ${esc(r.model||'—')}${r.fault?' · <span style="color:var(--err,#f87171)">'+esc(r.fault.slice(0,80))+'</span>':''}</div></div>
      ${r.status==='running'?`<button onclick="event.stopPropagation();cancelRun('${jsq(r.id)}')">⏹</button>`:''}</div>`).join('')
    ||'<p class="mut">No fabric runs yet — delegate a task or run a workflow.</p>';
  body.innerHTML=`<div class="pad">${fabTabs()}
    ${live?`<div class="ptitle">Live data planes</div>${live}`:''}
    <div class="ptitle">Data planes — faults · performance · usage</div>
    <table style="width:100%;font-size:12px;border-collapse:collapse">
      <tr class="mut"><th style="text-align:left">plane</th><th>runs</th><th>ok</th><th>faults</th><th>avg</th><th>tokens</th></tr>
      <tr><td>main agent (L0 — this OS)</td><td>${o.main_agent.runs}</td><td>—</td>
        <td>${o.main_agent.faults?`<b style="color:var(--err,#f87171)">${o.main_agent.faults}</b>`:0}</td><td>—</td><td>${o.main_agent.tokens_in+o.main_agent.tokens_out}</td></tr>
      ${planes}</table>
    <div class="ptitle" style="margin-top:12px">Runs</div><div id="fab-run-detail"></div>${rows}</div>`;
}
async function cancelRun(id){await fetch('/api/fabric/runs/'+id+'/cancel',{method:'POST'});toast('⏹ cancel sent');}
async function showRun(id){
  const d=await fetch('/api/fabric/runs/'+id).then(r=>r.json());
  const ev=d.events.filter(e=>e.type!=='heartbeat').map(e=>`<div class="sub">${new Date(e.ts*1000).toLocaleTimeString()} · ${esc(e.type)} ${esc(JSON.stringify(e.payload).slice(0,140))}</div>`).join('');
  const steps=(d.steps||[]).map(s=>`<div class="sub">↳ step <b>${esc(s.ref)}</b> ${esc(s.status)} · ${(s.tokens_in||0)+(s.tokens_out||0)} tok · model ${esc(s.model||'—')}</div>`).join('');
  $('#fab-run-detail').innerHTML=`<div class="provbox"><div class="ptitle">${esc(d.run.ref)} · ${esc(d.run.status)}</div>
    ${steps}${d.run.output?`<pre style="white-space:pre-wrap;font-size:11.5px;max-height:160px;overflow:auto">${esc(d.run.output.slice(0,2500))}</pre>`:''}
    <details><summary class="mut">events (${d.events.length})</summary>${ev}</details></div>`;
}
var fabRefreshT=0;
function fabricLiveRefresh(){
  // The flow graph updates itself from the event stream; a full re-render would restart
  // the SVG mid-animation and throw away the log's scroll position.
  if(fabTab==='flow'&&FG.run&&!FG.ended)return;
  const now=Date.now();
  if(now-fabRefreshT<800)return;
  fabRefreshT=now;
  if(WM.wins.get('fabric'))refreshApp('fabric');
}

/* ================= the control plane: a flow run, drawn while it happens =============
   Two strictly separated halves:
     fgApply(ev)  — pure state, never touches the DOM. Events that arrive while the Team
                    window is closed still build a correct graph, so opening it paints the
                    truth once instead of replaying what was missed.
     fgPaint()    — idempotent, driven only by winTick. */
var FG={run:'',flow:'',nodes:new Map(),edges:[],art:new Map(),logs:[],dirty:false,ended:false,
        sel:'',detail:new Map(),story:[],kids:{},meta:{}};

function fgReset(runId,flow){
  FG={run:runId||'',flow:flow||'',nodes:new Map(),edges:[],art:new Map(),logs:[],
      dirty:true,ended:false,sel:'',detail:new Map(),think:null,
      // the Run Inspector's story: what happened, in order, said as a person would say it
      story:[],kids:{},meta:{started:0,finished:0,origin:'',input:'',tokens:0}};
}
/* One line of the story. Several tool calls in a row by the same agent are one line
   ("researcher used fetch_url, read_file"), or a busy run is a wall of tool names. */
function fgStory(e){
  const st=FG.story,last=st[st.length-1];
  if(e.kind==='tool'&&last&&last.kind==='tool'&&last.who===e.who&&e.t-last.t<120000){
    last.tools.push(e.tools[0]);return}
  st.push(e);if(st.length>400)st.splice(0,st.length-400);
}
/* The agent's reasoning as ONE self-replacing line, never 300 log rows.
   Thinking arrives as a stream of small deltas; pushed through fgLog it would evict
   every real control-plane event from the 300-row buffer within seconds, which is a
   worse panel than the empty one this fixes. The tail is what is useful live — where
   the agent is NOW — so keep the end, not the beginning. */
function fgThink(agent,text){
  if(!FG.think||FG.think.agent!==agent)FG.think={agent:agent||'',text:'',t:Date.now()};
  FG.think.text=(FG.think.text+(text||'')).slice(-600);
  FG.think.t=Date.now();
}
function fgLog(level,text){
  FG.logs.push({t:Date.now(),level:level||'info',text:text||''});
  if(FG.logs.length>300)FG.logs.splice(0,FG.logs.length-300);
}
function fgApply(ev){
  if(!ev||!ev.event)return;
  const graphish={flow_start:1,node_add:1,node_status:1,artifact:1,approval:1,log:1,flow_end:1,thinking:1,
                  talk:1,status:1,step:1,parked:1,resumed:1,audit:1};
  if(!graphish[ev.event])return;
  const t=ev._ts||Date.now();
  // The specialists run in runs of their own. Their tool calls reach the story through
  // the run → agent map, learned from each child's "running" status event.
  if(ev.event==='status'||ev.event==='step'){
    if(!FG.run)return;
    if(ev.event==='status'){
      if(ev.status==='running'&&(ev.parent_run===FG.run||FG.kids[ev.parent_run])){FG.kids[ev.run_id]=ev.ref||'agent';FG.dirty=true}
      return}
    const who=FG.kids[ev.run_id];if(!who)return;
    if(ev.status==='start')fgStory({t,kind:'tool',who,tools:[{name:ev.tool,ok:true}]});
    else if(ev.ok===false){const row=[...FG.story].reverse().find(x=>x.kind==='tool'&&x.who===who);
      const tl=row&&[...row.tools].reverse().find(x=>x.name===ev.tool);if(tl)tl.ok=false}
    FG.dirty=true;return;
  }
  if(ev.event!=='flow_start'&&ev.run_id&&FG.run&&ev.run_id!==FG.run)return; // another run
  switch(ev.event){
    case 'flow_start':{
      fgReset(ev.run_id,ev.flow);
      FG.nodes.set(ev.run_id,{id:ev.run_id,agent:'master',label:ev.flow||'flow',
        status:'running',depth:0,t:Date.now()});
      fgLog('info','flow '+(ev.flow||'')+' started · '+((ev.origin||{}).surface||'manual')
            +(ev.tainted?' · payload from outside this machine':''));
      FG.meta.started=t;FG.meta.origin=(ev.origin||{}).surface||'';
      fgStory({t,kind:'start',text:ev.tainted?'It was started from outside this machine, so risky steps wait for you.':''});
      break;}
    case 'node_add':{
      if(FG.nodes.has(ev.node_id))break;
      // The master may be missing if flow_start was applied before this client knew the
      // run id (the id is handed to the caller the moment the row exists, which is a
      // beat before the event goes out). A delegation with nothing to hang off is worse
      // than one hanging off a placeholder.
      if(!FG.nodes.has(FG.run))FG.nodes.set(FG.run,{id:FG.run,agent:'master',
        label:FG.flow||'flow',status:'running',depth:0,t:Date.now()});
      FG.nodes.set(ev.node_id,{id:ev.node_id,agent:ev.agent,label:ev.agent,task:ev.task||'',
        status:'running',depth:1,seq:ev.seq||0,t:Date.now()});
      FG.edges.push({from:ev.parent||FG.run,to:ev.node_id,kind:'call'});
      (ev.deps||[]).forEach(h=>FG.edges.push({from:'h:'+h,to:ev.node_id,kind:'data'}));
      fgLog('info','→ '+ev.agent+': '+String(ev.task||'').slice(0,90));
      fgStory({t,kind:'ask',who:'',to:ev.agent,text:ev.task||'',node:ev.node_id});
      break;}
    case 'node_status':{
      const n=FG.nodes.get(ev.node_id);if(!n)break;
      n.status=ev.status;n.tokens=ev.tokens;n.fault=ev.fault;n.handle=ev.handle;
      n.child_run=ev.child_run;n.model=ev.model;n.approval='';
      FG.think=null;   // it has acted; the reasoning that led here is now history
      fgLog(ev.status==='ok'?'info':'error',
            n.label+' · '+ev.status+(ev.fault?' · '+ev.fault:'')+(ev.handle?' → '+ev.handle:''));
      if(ev.child_run)FG.kids[ev.child_run]=n.label;
      fgStory({t,kind:'done',who:n.label,ok:ev.status==='ok',status:ev.status,fault:ev.fault||'',
        handle:ev.handle||'',node:ev.node_id,tokens:ev.tokens});
      break;}
    case 'talk':
      fgStory({t,kind:'talk',phase:ev.phase,who:ev.from,to:ev.to,text:ev.text||'',provider:ev.provider||''});
      break;
    case 'artifact':
      FG.art.set(ev.handle,ev);break;
    case 'thinking':
      fgThink(ev.agent||'',ev.text||'');break;
    case 'approval':{
      const n=FG.nodes.get(ev.node_id);if(n)n.approval=ev.state;
      fgLog(ev.state==='asked'?'warn':(ev.state==='allowed'?'info':'error'),
            '⏸ '+ev.tool+' — '+ev.state+(ev.via?' ('+ev.via+')':'')
            +(ev.state==='asked'&&ev.reason?' · '+ev.reason:''));
      fgStory({t,kind:'wait',who:(n&&n.depth===1?n.label:ev.ref)||'',state:ev.state,tool:ev.tool||'',text:ev.reason||''});
      break;}
    case 'parked':{
      /* Nobody answered, so the run stopped where it was and waits on the Brief. It has
         not ended: no flow_end until it carries on and finishes. */
      const n=FG.nodes.get(FG.run);if(n)n.status='parked';
      FG.think=null;
      fgLog('warn','⏸ waiting for you in the Brief: '+(ev.who||'')+' → '+(ev.tool||''));
      fgStory({t,kind:'wait',who:ev.who||'',state:'parked',tool:ev.tool||'',text:''});
      break;}
    case 'resumed':{
      const n=FG.nodes.get(FG.run);if(n)n.status='running';
      fgLog('info','carried on: you said '+(ev.decision==='allow'?'allow':'deny'));
      fgStory({t,kind:'wait',who:'',state:ev.decision==='allow'?'allowed':'denied',tool:'',text:'',resumed:1});
      break;}
    case 'audit':{
      /* The independent auditor, started by the control plane once the work is done
         (company.py): not a delegation, so it is its own line in the story. */
      if(ev.phase==='start'){fgStory({t,kind:'audit',who:ev.auditor||'auditor',phase:'start',dept:ev.department||''});break}
      // the "checking" line gives way to the verdict, told when it came: after the
      // auditor's own reads, so the story keeps the order things happened in
      const at=FG.story.map(x=>x.kind==='audit'&&x.phase==='start').lastIndexOf(true);
      if(at>=0)FG.story.splice(at,1);
      fgStory({t,kind:'audit',who:ev.auditor||'auditor',phase:'done',verdict:ev.verdict,findings:ev.findings||[],why:ev.why||'',line:ev.line||''});
      fgLog(ev.verdict==='pass'?'info':'warn','auditor · '+(ev.line||ev.verdict||''));
      break;}
    case 'log':
      fgLog(ev.level,ev.text);
      if(ev.level==='error'||ev.level==='warn')fgStory({t,kind:'note',level:ev.level,text:ev.text||''});
      break;
    case 'flow_end':{
      const n=FG.nodes.get(FG.run);if(n){n.status=ev.status;n.tokens=ev.tokens}
      FG.ended=true;FG.think=null;FG.meta.finished=t;if(n&&n.tokens)FG.meta.tokens=(n.tokens.in||0)+(n.tokens.out||0);
      fgStory({t,kind:'end',ok:ev.status==='ok',status:ev.status,fault:ev.fault||'',delivered:ev.delivered||[]});
      if(!ev._ts)setTimeout(fgRuns,600);      // this run joins the dots
      fgLog(ev.status==='ok'?'info':'error','flow '+ev.status
        +(ev.delivered&&ev.delivered.length?' · delivered: '+ev.delivered.join(', '):'')
        +(ev.fault?' · '+ev.fault:''));
      break;}
  }
  FG.dirty=true;
}
async function fgLoad(runId){
  /* Rebuild from the stored stream. The persisted events are the SAME vocabulary the
     websocket pushes, so there is one way to build the graph and not two. */
  try{
    const d=await fetch('/api/fabric/runs/'+runId).then(r=>r.json());
    fgReset(runId,(d.run||{}).flow||(d.run||{}).ref||'');
    (d.events||[]).forEach(e=>fgApply(Object.assign({event:e.type,run_id:runId},e.payload||{},{_ts:(e.ts||0)*1000})));
    const r=d.run||{};
    // a free talk is a session, not a mission: no Run again, no editor, and messages
    FG.kind=r.kind||'';if(FG.kind==='freetalk')FG.flow='Free talk';
    FG.meta=Object.assign(FG.meta||{},{started:(r.started_at||0)*1000||FG.meta.started,
      finished:(r.finished_at||0)*1000||FG.meta.finished,origin:r.origin_surface||FG.meta.origin||'',
      input:r.input||'',tokens:(r.tokens_in||0)+(r.tokens_out||0)||FG.meta.tokens||0});
    // what each specialist did, from its own run: a replay tells the same story as live
    (d.steps||[]).forEach(c=>{if(c.id)FG.kids[c.id]=c.ref||'agent'});
    fgLoadKids((d.steps||[]).slice(0,10),runId);
    if(!FG.nodes.size)FG.nodes.set(runId,{id:runId,agent:'master',label:(d.run||{}).ref||'flow',
      status:(d.run||{}).status||'running',depth:0,t:Date.now()});
    // a run waiting for a person in the Brief has not ended: it carries on when answered
    const rs=(d.run||{}).status;
    if(rs==='parked'){const n=FG.nodes.get(FG.run);if(n)n.status='parked'}
    else if(rs&&rs!=='running')FG.ended=true;
    FG.dirty=true;
  }catch(e){}
}
async function fgLoadKids(kids,runId){
  for(const c of kids){
    try{const d=await fetch('/api/fabric/runs/'+c.id).then(r=>r.json());
      if(FG.run!==runId)return;
      (d.events||[]).filter(e=>e.type==='step').forEach(e=>
        fgApply(Object.assign({event:'step',run_id:c.id},e.payload||{},{_ts:(e.ts||0)*1000})));
    }catch(e){}
  }
  FG.story.sort((a,b)=>a.t-b.t);FG.dirty=true;fgPaint();
}
function fgCol(st){
  return st==='ok'?'var(--ok,#34d399)'
    :st==='running'?'var(--acc,#5eead4)'
    :(st==='paused'||st==='parked')?'var(--warn,#f59e0b)'
    :(st==='error'||st==='timeout'||st==='cancelled')?'var(--err,#f87171)'
    :st==='partial'?'var(--warn,#f59e0b)':'var(--line,#333)';
}
function fgSvgInner(){
  /* The depth cap is 2 — the master, and the agents it starts — so the layout is two
     columns and needs no solver. */
  const kids=[...FG.nodes.values()].filter(n=>n.depth===1).sort((a,b)=>(a.seq||0)-(b.seq||0));
  const master=FG.nodes.get(FG.run);
  const BW=190,BH=50,GY=64,MX=16,KX=250;
  const H=Math.max(BH+28,kids.length*GY+22),W=KX+BW+16;
  const my=Math.max(14,(H-BH)/2);
  const pos={};
  if(master)pos[master.id]={x:MX,y:my,n:master};
  kids.forEach((n,i)=>pos[n.id]={x:KX,y:14+i*GY,n:n});
  const hnode={};FG.art.forEach((a,h)=>{hnode[h]=a.node_id});
  let lines='';
  FG.edges.forEach(e=>{
    let from=e.from;
    if(e.kind==='data'){const h=from.slice(2);from=hnode[h];if(!from||from===e.to)return}
    const a=pos[from],b=pos[e.to];if(!a||!b)return;
    const y1=a.y+BH/2,y2=b.y+BH/2;
    lines+=`<path d="M${a.x+BW} ${y1} C ${a.x+BW+30} ${y1}, ${b.x-30} ${y2}, ${b.x} ${y2}"
      fill="none" stroke="${e.kind==='data'?'var(--acc,#5eead4)':'rgba(138,148,166,.5)'}"
      stroke-width="1.5" ${e.kind==='data'?'stroke-dasharray="4 3" stroke-opacity=".55"':''}
      marker-end="url(#fgarr)"/>`;
  });
  let boxes='';
  Object.values(pos).forEach(({x,y,n})=>{
    const st=n.approval==='asked'?'paused':(n.status||'');
    const tok=n.tokens?((n.tokens.in||0)+(n.tokens.out||0)):0;
    const sub=n.depth===0
      ?`${FG.nodes.size-1} delegation${FG.nodes.size===2?'':'s'}${tok?' · '+tok+' tok':''}`
      :`${st}${tok?' · '+tok+' tok':''}${n.handle?' · '+n.handle:''}`;
    boxes+=`<g style="cursor:pointer" onclick="fgSelect('${jsq(n.id)}')">
      <rect x="${x}" y="${y}" rx="10" width="${BW}" height="${BH}"
        fill="${FG.sel===n.id?'rgba(94,234,212,.10)':'rgba(255,255,255,.04)'}"
        stroke="${fgCol(st)}" stroke-width="${FG.sel===n.id?2.6:1.6}">${st==='running'||st==='paused'?
        '<animate attributeName="stroke-opacity" values="1;.3;1" dur="1.2s" repeatCount="indefinite"/>':''}</rect>
      <text x="${x+11}" y="${y+20}" fill="var(--txt,#e6ebf2)" font-size="12" font-weight="600">${
        esc(n.depth===0?('▲ '+n.label):n.label)}${st==='paused'?' ⏸':''}</text>
      <text x="${x+11}" y="${y+37}" fill="var(--dim,#8a94a6)" font-size="10">${esc(sub)}</text></g>`;
  });
  return `<svg viewBox="0 0 ${W} ${H}" style="width:100%;max-height:${H+10}px">
    <defs><marker id="fgarr" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto">
      <path d="M0,0 L7,3.5 L0,7 z" fill="rgba(138,148,166,.7)"/></marker></defs>${lines}${boxes}</svg>`;
}
/* The flow before it has ever run: master, and everyone it MAY call. Drawn ghosted in the
   same visual language as a live run, because "what will this do" and "what did this do"
   are the same picture at two moments — and you should be able to see the first one while
   you are still writing it. */
function fgPredictSvg(def){
  const roster=(def.roster||[]).map(r=>r.subagent||r);
  const BW=190,BH=50,GY=64,MX=16,KX=250;
  const H=Math.max(BH+28,Math.max(1,roster.length)*GY+22),W=KX+BW+16;
  const my=Math.max(14,(H-BH)/2);
  const ghost='stroke-dasharray="5 4" stroke-opacity=".55"';
  let out='',lines='';
  roster.forEach((nm,i)=>{
    const y=14+i*GY;
    lines+=`<path d="M${MX+BW} ${my+BH/2} C ${MX+BW+30} ${my+BH/2}, ${KX-30} ${y+BH/2}, ${KX} ${y+BH/2}"
      fill="none" stroke="rgba(138,148,166,.45)" stroke-width="1.5" ${ghost} marker-end="url(#fgarr)"/>`;
    out+=`<g><rect x="${KX}" y="${y}" rx="10" width="${BW}" height="${BH}"
        fill="rgba(255,255,255,.03)" stroke="var(--line,#333)" stroke-width="1.4" ${ghost}/>
      <text x="${KX+11}" y="${y+20}" fill="var(--dim,#8a94a6)" font-size="12" font-weight="600">${esc(nm)}</text>
      <text x="${KX+11}" y="${y+37}" fill="var(--dim2,#5b6474)" font-size="10">${
        esc(((def.roster||[]).find(r=>(r.subagent||r)===nm)||{}).why||'may be called')}</text></g>`;
  });
  if(!roster.length)out=`<text x="${KX}" y="${my+30}" fill="var(--dim,#8a94a6)" font-size="12">no roster yet</text>`;
  return `<svg viewBox="0 0 ${W} ${H}" style="width:100%;max-height:${H+10}px">
    <defs><marker id="fgarr" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto">
      <path d="M0,0 L7,3.5 L0,7 z" fill="rgba(138,148,166,.55)"/></marker></defs>${lines}
    <g><rect x="${MX}" y="${my}" rx="10" width="${BW}" height="${BH}" fill="rgba(255,255,255,.04)"
        stroke="var(--acc,#5eead4)" stroke-width="1.6" ${ghost}/>
      <text x="${MX+11}" y="${my+20}" fill="var(--txt,#e6ebf2)" font-size="12" font-weight="600">▲ ${esc(def.name||'this flow')}</text>
      <text x="${MX+11}" y="${my+37}" fill="var(--dim,#8a94a6)" font-size="10">picks from ${roster.length} agent${roster.length===1?'':'s'} at run time</text></g>
    ${out}</svg>`;
}
/* The live reasoning line under the log. Dim and italic because it is not a record of
   anything — it is replaced continuously and cleared the moment the agent acts. A flow
   that thinks for a minute before its first tool call used to show an empty panel, which
   reads exactly like a hang; this is the difference between "working" and "stuck". */
function fgThinkRow(){
  const t=FG.think;if(!t||!t.text)return '';
  return `<div style="margin-top:6px;padding-top:6px;border-top:1px solid var(--ln,#2a3040);
    color:var(--dim,#8a94a6);font-style:italic;opacity:.85;white-space:pre-wrap">`
    +`<span style="opacity:.7">${esc(t.agent||'agent')} is thinking · </span>${esc(t.text)}</div>`;
}
function fgLogRow(l){
  const c=l.level==='error'?'var(--err,#f87171)':l.level==='warn'?'var(--warn,#f59e0b)':'var(--dim,#8a94a6)';
  return `<div style="color:${c}"><span style="opacity:.6">${new Date(l.t).toLocaleTimeString()}</span> ${esc(l.text)}</div>`;
}
/* Painted into every open view of this run — the Flows tab's inline panel and the run
   inspector are two windows onto one piece of state, so they are found by CLASS, not id. */
function fgPaint(){
  if(!FG.dirty)return;
  FG.dirty=false;
  const all=s=>[...document.querySelectorAll(s)];
  all('.fg-svg').forEach(svg=>{svg.innerHTML=FG.nodes.size?fgSvgInner()
    :'<p class="mut" style="padding:14px 2px">waiting for the first delegation…</p>'});
  const rows=[...FG.art.values()];
  all('.fg-board').forEach(bd=>{
    bd.innerHTML=rows.length?rows.map(a=>`<div class="item" style="cursor:pointer;padding:5px 0"
        onclick="fgOpenHandle('${jsq(a.handle)}')">
        <div class="grow"><b>${esc(a.handle)}</b> <span class="sub">${esc(a.agent||a.kind)} · ${esc(a.status||'')}
        · ${a.bytes||0} B${a.tainted?' · <span style="color:var(--warn,#f59e0b)">tainted</span>':''}</span>
        <div class="sub">${esc((a.preview||'').slice(0,120))}</div></div></div>`).join('')
      :'<p class="mut">nothing on the board yet</p>';
  });
  all('.fg-log').forEach(log=>{
    const atBottom=log.scrollHeight-log.scrollTop-log.clientHeight<24;
    log.innerHTML=(FG.logs.map(fgLogRow).join('')||'<div class="mut">no control-plane events yet</div>')
      +fgThinkRow();
    if(atBottom)log.scrollTop=log.scrollHeight;
  });
  all('.fg-story').forEach(fgPaintStory);
  fgClock();
  if(FG.run){
    const m=FG.nodes.get(FG.run)||{};
    const kids=[...FG.nodes.values()].filter(n=>n.depth===1);
    const tok=m.tokens?((m.tokens.in||0)+(m.tokens.out||0)):0;
    all('.fg-head').forEach(hd=>{
      hd.innerHTML=`<b>${esc(FG.flow||'')}</b> <span class="sub">run ${esc(FG.run.slice(0,8))} · `
        +`<b style="color:${fgCol(m.status)}">${esc(m.status||'…')}</b>`
        +` · ${kids.length} delegation${kids.length===1?'':'s'}${tok?' · '+tok+' tok':''}</span>`
        +(FG.ended?'':` <button style="float:right" onclick="cancelRun('${jsq(FG.run)}')">⏹ Stop</button>`);
    });
  }
  fgPaintDetail();
}
/* The debug pane: what one agent was asked, every tool it called, and what came back. */
function fgPaintDetail(){
  const box=$('#fr-detail');
  if(!box)return;
  const n=FG.sel&&FG.nodes.get(FG.sel);
  if(!n){
    box.innerHTML='<p class="mut">Click an agent in the graph to see what it was asked, '
      +'every tool it called, and what came back.</p>';
    return;
  }
  const d=FG.detail.get(FG.sel);
  const tools=(d&&d.steps||[]).map(s=>`<div class="item" style="padding:4px 0">
      <div class="grow"><b>${esc(s.tool||'?')}</b>
      <span class="sub" style="color:${s.ok===false?'var(--err,#f87171)':'var(--dim,#8a94a6)'}">
        ${esc(s.status||'')}${s.ok===false?' · failed':''}</span></div></div>`).join('')
    ||'<p class="mut">'+(d?'it called no tools':'loading…')+'</p>';
  box.innerHTML=`<div class="ptitle" style="margin-top:0">${esc(n.label||'')}
      <span class="sub">${esc(n.status||'')}${n.model?' · '+esc(n.model.split('/').pop()):''}
      ${n.handle?' · → '+esc(n.handle):''}</span>
      ${n.child_run?`<button style="float:right" onclick="showRunInAudit('${jsq(n.child_run)}')">full run</button>`:''}</div>
    ${n.task?`<div class="sub" style="margin-bottom:6px"><b>asked:</b> ${esc(n.task)}</div>`:''}
    ${n.fault?`<div class="sub" style="color:var(--err,#f87171)"><b>fault:</b> ${esc(n.fault)}</div>`:''}
    ${n.approval&&n.approval!=='allowed'?`<div class="sub" style="color:var(--warn,#f59e0b)">⏸ approval ${esc(n.approval)}</div>`:''}
    <div class="sawgrp" style="margin-top:6px">Tool calls</div>${tools}
    ${d&&d.output?`<div class="sawgrp">What it returned</div>
      <pre style="white-space:pre-wrap;font-size:11.5px;max-height:180px;overflow:auto">${esc(d.output.slice(0,4000))}</pre>`:''}`;
}
function fgSelect(nodeId){
  FG.sel=nodeId;FG.dirty=true;
  const n=FG.nodes.get(nodeId);
  if(n&&n.child_run&&!FG.detail.has(nodeId))fgLoadDetail(nodeId,n.child_run);
  openRunInspector(FG.run);      // clicking a node is asking to debug it
  fgPaint();
}
async function fgLoadDetail(nodeId,childRun){
  try{
    const d=await fetch('/api/fabric/runs/'+childRun).then(r=>r.json());
    const steps=[];
    (d.events||[]).filter(e=>e.type==='step').forEach(e=>{
      const p=e.payload||{};
      if(p.status==='start')steps.push({tool:p.tool,status:'ran'});
      else if(steps.length){const last=steps.filter(s=>s.tool===p.tool).pop();
        if(last){last.ok=p.ok!==false;last.status=p.ok===false?'error':'ok'}}
    });
    FG.detail.set(nodeId,{steps,output:(d.run||{}).output||'',fault:(d.run||{}).fault||''});
    FG.dirty=true;fgPaint();
  }catch(e){}
}
function showRunInAudit(rid){fabTab='runs';refreshApp('fabric');setTimeout(()=>showRun(rid),150)}
async function fgOpenHandle(h){
  if(!FG.run)return;
  const box=$('#fg-artifact');if(!box)return;
  try{
    const d=await fetch('/api/flows/runs/'+FG.run+'/artifacts/'+encodeURIComponent(h)).then(r=>r.json());
    const a=d.artifact||{};
    box.innerHTML=`<div class="provbox"><div class="ptitle">${esc(h)} · ${esc(a.agent||a.kind||'')}
      <button style="float:right" onclick="$('#fg-artifact').innerHTML=''">✕</button></div>
      ${a.task?`<div class="sub">asked for: ${esc(a.task)}</div>`:''}
      ${(a.deps||[]).length?`<div class="sub">built from: ${esc((a.deps||[]).join(', '))}</div>`:''}
      <pre style="white-space:pre-wrap;font-size:11.5px;max-height:300px;overflow:auto">${
        esc((a.content||'(empty)').slice(0,20000))}</pre></div>`;
  }catch(e){toast('could not open '+h)}
}

/* --- the Flows tab: definitions on the left, the live run on the right ------------- */
var FLOWS_CACHE=[];
var FLOW_SEL='';    // the flow shown in the detail pane
async function renderFabFlows(body,w){
  const [fl,runs]=await Promise.all([
    fetch('/api/flows').then(r=>r.json()).catch(()=>({flows:[]})),
    fetch('/api/fabric/runs?limit=40').then(r=>r.json()).catch(()=>({runs:[],live:[]}))]);
  FLOWS_CACHE=fl.flows||[];
  const flowRuns=(runs.runs||[]).filter(r=>r.kind==='flow');
  const latest={};flowRuns.forEach(r=>{if(!latest[r.flow||r.ref])latest[r.flow||r.ref]=r});
  if(FLOW_FOCUS)FLOW_SEL=FLOW_FOCUS;FLOW_FOCUS='';
  if(!FLOWS_CACHE.some(f=>f.name===FLOW_SEL))FLOW_SEL=(FLOWS_CACHE[0]||{}).name||'';
  const sel=FLOWS_CACHE.find(f=>f.name===FLOW_SEL);

  /* Left: every flow, one line each, readable at a glance. The detail lives on the right,
     so adding a tenth flow costs one row instead of another screenful. */
  const list=FLOWS_CACHE.map(f=>{
    const run=latest[f.name];
    const dot=f.enabled?'var(--ok,#34d399)':(f.draft&&f.draft.model?'var(--acc,#5eead4)':'var(--dim2,#5b6474)');
    return `<div class="item" style="cursor:pointer;padding:7px 8px;border-radius:8px;
        background:${f.name===FLOW_SEL?'rgba(94,234,212,.08)':'transparent'}"
        onclick="flowSelect('${jsq(f.name)}')">
      <span style="color:${dot};font-size:9px;margin-right:6px">●</span>
      <div class="grow"><b>${esc(f.name)}</b>
        <div class="sub">${f.enabled?'live':(f.draft&&f.draft.model?'drafted':'off')}${
          run?' · last '+esc(run.status):''}${f.company?' · '+esc(f.company.name):''}</div></div></div>`;
  }).join('')||'<p class="mut" style="padding:6px">nothing yet</p>';

  /* `.two-pane`: list beside detail on a desktop; on a phone one at a time — the
     list, then the detail pushed over it with a way back. This was the desktop
     layout squeezed into 390px: a 300px column of wrapped prose, and "Starts /
     Granted (10)" wrapping word by word. Settings turned its rail sideways for
     the same reason; this is the same rule for list/detail apps. */
  const detailView=FLOW_VIEW==='detail'&&!!sel;
  body.innerHTML=`<div class="pad">${fabTabs()}
    <div class="row two-pane${detailView?' detail':''}" style="align-items:flex-start;gap:14px">
      <div class="tp-list" style="flex:0 0 210px;min-width:180px">
        <textarea id="flw-ask" rows="3" placeholder="Every morning check my disk and tell me on Telegram if it is filling up"></textarea>
        <button class="save" style="margin:6px 0 0" onclick="composeFlow()">✦ Draft a mission</button>
        <button style="width:100%;margin-top:4px" onclick="openFLW()">＋ Build one by hand</button>
        <div id="flw-ask-status" class="sub" style="margin:4px 0"></div>
        <div class="sawgrp">Missions</div>
        ${list}
      </div>
      <div class="tp-detail" style="flex:1;min-width:0" id="flow-detail">
        <button class="tp-back" onclick="flowBack()">‹ Missions</button>
        ${sel?flowDetail(sel,latest[sel.name]):
        `<p class="mut">No missions yet. A mission is standing work: what you want, who may work on it,
         what it may touch, and what starts it. The orchestrator picks the agents and the order while it runs.</p>`}</div>
    </div></div>`;
}
var FLOW_VIEW='list';   // phone only: which pane is on screen
function flowSelect(name){FLOW_SEL=name;FLOW_VIEW='detail';refreshApp('fabric')}
function flowBack(){FLOW_VIEW='list';refreshApp('fabric')}
function trigLabel(t){
  const c=t.config||{};
  if(t.kind==='cron')return c.type==='daily'?('cron '+(c.at||'08:00'))
    :c.type==='weekly'?('every '+WEEKDAY_NAMES[+c.day||0]+' '+(c.at||'08:00'))
    :c.type==='interval'?('every '+(c.minutes||60)+' min'):'once';
  if(t.kind==='message')return 'message "'+(c.pattern||'')+'"';
  if(t.kind==='os_event')return 'on '+(c.event||'event');
  if(t.kind==='flow_done')return 'after '+(c.flow||'another flow')+(c.status&&c.status!=='any'?' ('+c.status+')':'');
  if(t.kind==='device')return devTrigWords(c);
  return 'webhook';
}
/* One flow, in full. Everything that used to be crammed into a card, with room to read it. */
function flowDetail(f,run){
  const drafted=f.draft&&f.draft.model&&!f.enabled;
  const trigs=(f.triggers||[]).map(t=>`<span class="lbadge" title="${esc(t.kind)}${
    t.dropped?' · '+t.dropped+' fires dropped by the cooldown':''}">${esc(trigLabel(t))}${
    f.enabled?'':' (not armed)'}</span>`).join(' ')
    ||'<span class="mut">no triggers — runs when you say so</span>';
  const hook=f.enabled&&(f.triggers||[]).find(t=>t.kind==='webhook');
  const gr=f.enabled?(f.grants||[]):(f.would_grant||[]);
  const allow=gr.filter(g=>g.effect!=='deny');
  return `<div class="ptitle" style="margin-top:0">${esc(f.name)}
      ${drafted?'<span class="lbadge" title="drafted by '+esc(f.draft.model)+'">✦ drafted</span>':''}
      <span class="sub">· ${f.enabled?'live':'not enabled'}${f.company?' · a mission of '+esc(f.company.name)
        +(f.company.active?'':', run by its people while another company is open'):''}</span>
      <span style="float:right">
        <button class="save" style="margin:0;display:inline-block;width:auto;padding:4px 12px"
          onclick="enableFlow('${jsq(f.name)}',${f.enabled?'false':'true'})">${f.enabled?'Turn off':'Enable'}</button>
        <button onclick="openFLW('${jsq(f.name)}')">✎ Edit</button>
        <button title="${drafted?'discard this draft':'delete'}"
          onclick="${drafted?`discardFlow('${jsq(f.name)}')`:`delFlow('${jsq(f.name)}')`}">✕</button></span></div>
    <div class="sub" style="margin:2px 0 8px">${esc(f.mission||'')}</div>
    <div style="border:1px solid var(--line,#232a35);border-radius:10px;padding:6px;overflow-x:auto">${fgPredictSvg(f)}</div>
    <div class="row" style="margin-top:8px;gap:10px;align-items:flex-start">
      <div style="flex:1;min-width:0">
        <div class="sawgrp" style="margin-top:0">Starts</div><div class="sub">${trigs}</div>
        <div class="sawgrp">Answers to</div>
        <div class="sub">${esc((f.sinks||[]).map(s=>s.kind).join(', ')||'wherever it was triggered from')}</div>
      </div>
      <div style="flex:1;min-width:0">
        <div class="sawgrp" style="margin-top:0">${f.enabled?'Granted':'Would grant'} (${gr.length})</div>
        <div class="sub">${allow.length?esc(allow.slice(0,6).map(g=>g.resource
          .replace(/^tool:|^agent:subagent\//,'')).join(', '))+(allow.length>6?' …':''):'nothing'}</div>
        ${f.enabled?'':'<div class="sub" style="color:var(--warn,#f59e0b);margin-top:3px">holds none of it until you Enable</div>'}
      </div>
    </div>
    ${drafted&&f.draft.notes?`<div class="sub" style="margin-top:6px">✦ assumed: ${esc(f.draft.notes)}</div>`:''}
    ${drafted&&(f.draft.agents_created||[]).length?`<div class="sub">✦ created for it: ${esc(f.draft.agents_created.join(', '))}</div>`:''}
    ${drafted?(f.draft.warnings||[]).map(w=>`<div class="sub" style="color:var(--warn,#f59e0b)">⚠ ${esc(w)}</div>`).join(''):''}
    ${hook?`<div class="sub" style="margin-top:6px">hook: <code style="font-size:11px">${esc(hook.url||'')}</code>
      <button onclick="navigator.clipboard.writeText('${jsq(hook.url||'')}');toast('hook URL copied')">copy</button></div>`:''}
    <div class="row" style="margin-top:10px"><input id="fl-in-${esc(f.name)}" placeholder="input for this run (optional)…">
      <button class="save" style="margin:0;flex:0 0 ${f.enabled?'80':'110'}px"
        title="${f.enabled?'run it now':'try it with you watching — it holds no permissions, so every risky step asks you'}"
        onclick="runFlow('${jsq(f.name)}')">${f.enabled?'Run':'Test run'}</button></div>
    <div class="sub" style="margin-top:4px">${f.enabled
      ?'Opens the Run Inspector — the graph, the log and every tool call.'
      :'A test run works with you watching: every risky step stops and asks. Nothing fires on its own until you Enable.'}</div>
    ${run?`<div class="sub" style="margin-top:8px;cursor:pointer" onclick="fgWatch('${jsq(run.id)}')">
      last run: ${esc(run.status)} · ${new Date(run.started_at*1000).toLocaleString()}${
      run.fault?' · <span style="color:var(--err,#f87171)">'+esc(run.fault.slice(0,70))+'</span>':''} → open</div>`:''}`;
}
/* Say what actually went wrong. A blanket "could not reach the model" is worse than no
   message: it sent someone looking at Ollama when the real answer was that the server was
   running code older than the page it had just served. */
async function apiJSON(path,opts){
  let res;
  try{ res=await fetch(path,opts); }
  catch(e){ throw new Error('could not reach AgentOS itself ('+(e.message||'network error')+')') }
  let data=null;
  try{ data=await res.json() }catch(e){}
  if(res.status===404||res.status===405)
    throw new Error('this AgentOS server does not have '+path+' — it is running older code '
      +'than this page. Restart it to pick up the change.');
  if(!res.ok)
    throw new Error(((data&&(data.error||data.detail))||('HTTP '+res.status+' from '+path))
      +((data&&(data.warnings||[]).length)?' — '+data.warnings.join(' · '):''));
  if(!data)throw new Error(path+' answered with something that was not JSON');
  return data;
}
async function composeFlow(){
  const box=$('#flw-ask'),st=$('#flw-ask-status');
  const req=(box&&box.value||'').trim();
  if(!req)return toast('say what you want to happen');
  if(st)st.innerHTML='thinking… (a local model can take a minute)';
  try{
    // The draft lands in the list as a disabled card, not in a modal you have to answer.
    // Disabled means it holds no permissions and no armed trigger, so it is inert until
    // you read it and press Enable — which is what makes creating it without asking safe.
    const r=await apiJSON('/api/flows/draft',{method:'POST',
      headers:{'Content-Type':'application/json'},body:JSON.stringify({request:req})});
    if(box)box.value='';
    if(st)st.innerHTML='';
    FLOW_FOCUS=r.flow.name;
    toast('drafted “'+r.flow.name+'” — read it, then Enable');
    refreshApp('fabric');
  }catch(e){
    if(st)st.innerHTML='<span style="color:var(--err,#f87171)">'+esc(e.message||String(e))+'</span>';
  }
}
var FLOW_FOCUS='';   // the card to highlight after a draft lands
async function enableFlow(name,on){
  const r=await fetch('/api/flows/'+encodeURIComponent(name)+'/enable',
    {method:'POST',headers:{'Content-Type':'application/json'},
     body:JSON.stringify({enabled:on})}).then(r=>r.json());
  if(r.error)return toast(r.error);
  const g=r.report.grants;
  toast(on?`“${name}” is live · ${g.added} permission${g.added===1?'':'s'} granted`
          :`“${name}” is off · ${g.revoked} permission${g.revoked===1?'':'s'} taken back`);
  flwLinkedToast(r.linked);
  refreshApp('fabric');
}
/* A mission naming an agent on a linked team is recorded on THAT team too (the server
   tells it on save / enable / delete). What they answered is said here, once: recorded,
   refused an agent their side has not let you ask, stopped by them, or unreachable (it
   will be recorded on the mission's first question instead). */
function flwLinkedToast(linked){
  const parts=Object.entries(linked||{}).map(([lab,v])=>!v.ok?lab+': '+(v.error||'not reached')+' — recorded there on its first question'
    :v.stopped?lab+' has STOPPED this mission on their side'
    :(v.not_allowed||[]).length?lab+' has not let your team ask '+v.not_allowed.join(', ')
    :'recorded on '+lab+'’s side — they can see and stop it');
  if(parts.length)setTimeout(()=>toast(parts.join(' · ')),1600);
}
async function discardFlow(name){
  if(!await osConfirm('Discard the draft “'+name+'”?',
     'It holds no permissions, so nothing is revoked. Agents it created are removed too, '
     +'unless another flow is using them.',{danger:true,confirmText:'Discard'}))return;
  const r=await fetch('/api/flows/'+encodeURIComponent(name)+'/discard',{method:'POST'})
    .then(r=>r.json());
  toast((r.agents_removed||[]).length?'discarded · also removed '+r.agents_removed.join(', ')
                                     :'discarded');
  refreshApp('fabric');
}
async function fgWatch(runId){await fgLoad(runId);openRunInspector(runId);fgPaint()}

/* ---- Executions: what has actually been running on this machine -------------------- */
var EXEC_FILTER='';
async function renderFabRuns(body){
  /* One "what happened" view. Executions and Observability were the same question asked of
     two endpoints; the per-plane numbers are a strip at the top of the history rather than
     a tab of their own. */
  const [d,o,all]=await Promise.all([
    fetch('/api/flows/runs'+(EXEC_FILTER?'?flow='+encodeURIComponent(EXEC_FILTER):''))
      .then(r=>r.json()).catch(()=>({runs:[],flows:[],live:[]})),
    fetch('/api/fabric/observability').then(r=>r.json()).catch(()=>({per_plane:{},main_agent:{},recent_faults:[]})),
    fetch('/api/fabric/runs?limit=40').then(r=>r.json()).catch(()=>({runs:[]}))]);
  const badge=s=>`<b style="color:${s==='ok'?'var(--ok,#34d399)':s==='running'?'var(--acc,#5eead4)'
    :s==='partial'?'var(--warn,#f59e0b)':'var(--err,#f87171)'}">${esc(s)}</b>`;
  const chips=['<button class="sawchip'+(EXEC_FILTER?'':' on')+'" onclick="execFilter(\'\')">all flows</button>']
    .concat((d.flows||[]).map(f=>`<button class="sawchip${EXEC_FILTER===f?' on':''}"
      onclick="execFilter('${jsq(f)}')">${esc(f)}</button>`)).join(' ');
  const rows=(d.runs||[]).map(r=>{
    const when=new Date(r.started_at*1000);
    return `<div class="item" style="cursor:pointer" onclick="fgWatch('${jsq(r.id)}')">
      <div class="grow">
        <b>${esc(r.flow||r.ref)}</b> ${badge(r.status)}
        <span class="sub">· ${r.delegations} delegation${r.delegations===1?'':'s'}
          · ${r.seconds}s · ${(r.tokens_in||0)+(r.tokens_out||0)} tok · via ${esc(r.origin_surface||'manual')}</span>
        <div class="sub">${when.toLocaleString()}${r.agents.length?' · '+esc(r.agents.join(', ')):''}${
          r.failed_steps.length?' · <span style="color:var(--err,#f87171)">failed: '
            +esc(r.failed_steps.join(', '))+'</span>':''}</div>
        ${r.fault?`<div class="sub" style="color:var(--err,#f87171)">${esc(r.fault.slice(0,140))}</div>`:''}
        ${r.output?`<div class="sub">${esc(r.output.slice(0,150))}</div>`:''}
      </div>
      ${r.status==='running'?`<button onclick="event.stopPropagation();cancelRun('${jsq(r.id)}')">⏹</button>`:''}
      </div>`;
  }).join('')||`<p class="mut">Nothing has run yet${EXEC_FILTER?' for “'+esc(EXEC_FILTER)+'”':''}.
    Runs started by a trigger, from chat, from Telegram or by hand all land here.</p>`;
  const live=(d.live||[]).map(i=>`<div class="item"><div class="grow"><b>${esc(i.ref)}</b>
      <span class="sub">${esc(i.state||'running')} · beat ${Math.round(Date.now()/1000-i.last_beat)}s ago
      ${i.stale?'· <b style="color:var(--err,#f87171)">STALE</b>':''}</span></div>
      <button onclick="fgWatch('${jsq(i.run_id)}')">watch</button></div>`).join('');
  const m=o.main_agent||{};
  const planes=Object.entries(o.per_plane||{}).map(([k,p])=>`<tr><td>${esc(k)}</td><td>${p.runs}</td>
      <td>${p.faults?`<b style="color:var(--err,#f87171)">${p.faults}</b>`:0}</td>
      <td>${p.runs?Math.round(p.secs/p.runs):0}s</td><td>${p.tokens_in+p.tokens_out}</td></tr>`).join('');
  const other=(all.runs||[]).filter(r=>r.kind!=='flow').slice(0,12).map(r=>
    `<div class="sub" style="cursor:pointer" onclick="showRun('${jsq(r.id)}')">${esc(r.kind)} ·
      <b>${esc(r.ref)}</b> ${esc(r.status)} · ${new Date(r.started_at*1000).toLocaleString()}</div>`).join('');
  body.innerHTML=`<div class="pad">${fabTabs()}
    ${live?`<div class="ptitle" style="margin-top:0">Running now</div>${live}`:''}
    <div class="row" style="gap:6px;flex-wrap:wrap;margin:${live?'10px':'0'} 0 8px">${chips}</div>
    ${rows}
    <details style="margin-top:14px"><summary class="mut">Per-agent totals &amp; other runs</summary>
      <table style="width:100%;font-size:12px;border-collapse:collapse;margin-top:6px">
        <tr class="mut"><th style="text-align:left">agent</th><th>runs</th><th>faults</th><th>avg</th><th>tokens</th></tr>
        <tr><td>main agent (this OS)</td><td>${m.runs||0}</td>
          <td>${m.faults?`<b style="color:var(--err,#f87171)">${m.faults}</b>`:0}</td><td>—</td>
          <td>${(m.tokens_in||0)+(m.tokens_out||0)}</td></tr>
        ${planes}</table>
      ${(o.recent_faults||[]).slice(0,5).map(f=>`<div class="sub" style="color:var(--err,#f87171)">
        fault · ${esc(f.ref)}: ${esc(String(f.fault||'').slice(0,90))}</div>`).join('')}
      ${other?`<div class="sawgrp">Delegations &amp; static workflows</div>${other}`:''}
      <div id="fab-run-detail"></div>
    </details>
    <p class="mut" style="margin-top:10px">Click an execution to replay it in the Run Inspector —
      the graph, the control-plane log and every tool call, exactly as it happened.</p></div>`;
}
function execFilter(f){EXEC_FILTER=f;refreshApp('fabric')}

/* ---- the run inspector: what a manual run is actually doing ----------------------
   Triggering a flow by hand is nearly always debugging, so the log comes to you rather
   than being somewhere to go and look for. */
function openRunInspector(runId){
  if(!runId)return;
  const w=openApp('flowrun');
  if(w&&!FG.ended)winTick(w,fgPaint,250,{key:'graph'});
  return w;
}
/* The Run Inspector reads as a story, top to bottom: when it ran and for how long, what
   started it, the runs before it, and then what happened in order, with faces. Who was
   asked what, what they used, what they said to each other and what came back. The
   graph, the raw log and the editor are still here, one column over, for debugging. */
function renderFlowRun(body,w){
  if(!FG.run){
    body.innerHTML=`<div class="pad fr-empty"><div class="fr-glyph big">▲</div>
      <p><b>No run open.</b></p><p class="mut">Run a mission, or click one of its past runs to replay it here.</p>
      <button class="save" onclick="openApp('fabric');fabSetTab(1)">Open Missions</button></div>`;
    return;
  }
  body.innerHTML=`<div class="fr">
    <div class="fr-hero">
      <div class="fr-top"><span class="fr-glyph big">▲</span>
        <div class="fr-name"><b>${esc(FG.flow||'mission')}</b><div class="fr-meta fg-meta"></div></div>
        <span class="fr-pill fg-pill"></span></div>
      <div class="fr-facts fg-facts"></div>
      <div class="fr-acts">
        ${FG.ended?'':`<button class="endbtn" onclick="${FG.kind==='freetalk'?'freeTalkStop(FG.run)':'cancelRun(FG.run)'}">⏹ Stop</button>`}
        ${FG.kind==='freetalk'?'':`<button class="endbtn" onclick="fgRerun()">↻ Run again</button>
        <button class="endbtn" onclick="openFLW&&openFLW(FG.flow)">✎ Edit mission</button>`}
        <button class="endbtn" onclick="stageXray({run:FG.run},'X-ray · '+(FG.flow||'run'))" title="Take this run apart on the Stage">⌖ X-ray</button>
        <button class="endbtn" onclick="fgOpenBoardRaw()">Raw events</button></div>
      <div class="fr-runs fg-runs"></div>
    </div>
    <div class="fr-cols">
      <div class="fr-main"><div class="fr-h">What happened</div>
        <div class="fg-story fr-story" aria-live="polite"></div>
        <div id="fr-raw"></div></div>
      <div class="fr-side">
        <div class="fr-h">Who took part</div>
        <div class="fg-svg fr-graph"></div>
        <div id="fr-detail"></div>
        <div id="fg-artifact"></div>
        <div class="fr-h">Results</div><div class="fg-board"></div>
        ${FG.kind==='freetalk'?'':`<div class="fr-h">Change it for next time</div>
        <textarea id="fr-ai" rows="2" placeholder="give the researcher fetch_url too · tell the writer to be shorter"></textarea>
        <div class="row" style="gap:6px"><button class="save" style="margin:0;flex:0 0 150px"
          onclick="frAiEdit()">✦ Open with this</button>${pInfo('The run that is going now keeps going. Your change applies from the next run.')}</div>`}
        <details class="fr-log"><summary>Control-plane log</summary><div class="fg-log"></div></details>
      </div>
    </div></div>`;
  if(w)winTick(w,fgPaint,250,{key:'graph'});
  if(w)winTick(w,fgClock,1000,{key:'clock'});
  fgRuns();
  FG.dirty=true;fgPaint();
}
/* How long, since when, started by what. Ticks every second while it runs. */
function fgWhen(ms){
  const s=Math.max(0,Math.round(ms/1000));
  return s<60?s+'s':s<3600?Math.floor(s/60)+'m '+String(s%60).padStart(2,'0')+'s':Math.floor(s/3600)+'h '+Math.floor(s%3600/60)+'m';
}
function fgAgo(t){
  const s=Math.round((Date.now()-t)/1000);
  return s<45?'just now':s<3600?Math.round(s/60)+' min ago':s<86400?Math.round(s/3600)+' h ago':Math.round(s/86400)+' d ago';
}
var FG_ORIGIN={task:'on its schedule',cron:'on its schedule',gui:'by you',tui:'by you from a terminal',api:'by you',
  webhook:'by a webhook',telegram:'from Telegram',whatsapp:'from WhatsApp',flow:'after another mission',
  os_event:'by something on this machine',message:'by a message',device:'by a device'};
function fgClock(){
  if(!FG.run)return;
  const m=FG.meta||{},node=FG.nodes.get(FG.run)||{},st=node.status||(FG.ended?'done':'running');
  const took=m.started?((m.finished||(FG.ended?m.started:Date.now()))-m.started):0;
  const pill=FG.ended?(st==='ok'?['ok','Finished']:st==='cancelled'?['warn','Stopped']:['err',st==='partial'?'Partly done':'Failed'])
    :st==='parked'?['warn','Waiting for you in the Brief']
    :((FG.story.filter(x=>x.kind==='wait').pop()||{}).state==='asked'?['warn','Waiting for you']:['run','Running']);
  document.querySelectorAll('.fg-pill').forEach(el=>{el.className='fr-pill fg-pill '+pill[0];
    el.textContent=pill[1]+(took?' · '+fgWhen(took):'')});
  const when=m.started?new Date(m.started):null;
  const meta=when?`Started ${when.toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'})} · ${fgAgo(m.started)}`
    +(m.origin?' · '+(FG_ORIGIN[m.origin]||'by '+m.origin):''):'Starting…';
  document.querySelectorAll('.fg-meta').forEach(el=>{if(el.textContent!==meta)el.textContent=meta});
  const who=new Set(FG.story.filter(x=>x.who||x.to).flatMap(x=>[x.who,x.to]).filter(Boolean));
  const tok=m.tokens||[...FG.nodes.values()].reduce((a,n)=>a+(n.tokens?(n.tokens.in||0)+(n.tokens.out||0):0),0);
  const talks=FG.story.filter(x=>x.kind==='talk'&&(x.phase==='ask'||x.phase==='say')).length;
  const tools=FG.story.filter(x=>x.kind==='tool').reduce((a,x)=>a+x.tools.length,0);
  const facts=[[who.size,'agent','agents'],[tools,'tool call','tool calls'],[talks,FG.kind==='freetalk'?'message':'question between agents',FG.kind==='freetalk'?'messages':'questions between agents']]
    .filter(f=>f[0]).map(f=>`<span><b>${f[0]}</b> ${f[0]===1?f[1]:f[2]}</span>`)
    .concat(tok?[`<span><b>${tok>=1000?(tok/1000).toFixed(1)+'k':tok}</b> tokens</span>`]:[]).join('');
  document.querySelectorAll('.fg-facts').forEach(el=>{if(el.innerHTML!==facts)el.innerHTML=facts});
}
/* The card that is waiting, wherever it is: approvalReveal brings it into view. */
function fgReview(){
  const id=typeof APPROVALS!=='undefined'&&Object.keys(APPROVALS).pop();
  if(id&&typeof approvalReveal==='function')approvalReveal(id);else toast('nothing is waiting for you now');
}
/* The runs before this one, as dots you can step through: "did it work yesterday?" */
async function fgRuns(){
  if(!FG.flow)return;
  const d=await fetch('/api/fabric/runs?limit=200').then(r=>r.json()).catch(()=>({runs:[]}));
  const runs=(d.runs||[]).filter(r=>r.kind==='flow'&&(r.flow||r.ref)===FG.flow).slice(0,14);
  const col=st=>st==='ok'?'ok':st==='running'?'run':(st==='partial'||st==='cancelled'||st==='parked')?'warn':'err';
  const html=runs.length>1?`<span class="fr-runs-l">Recent runs</span>`+runs.slice().reverse().map(r=>{
      const t=new Date((r.started_at||0)*1000),took=r.finished_at?fgWhen((r.finished_at-r.started_at)*1000):'running';
      return `<button class="fr-run ${col(r.status)}${r.id===FG.run?' on':''}" onclick="fgWatch('${jsq(r.id)}')"
        title="${esc(t.toLocaleString([],{weekday:'short',hour:'2-digit',minute:'2-digit'})+' · '+(r.status||'')+' · '+took)}"
        aria-label="${esc('run at '+t.toLocaleString()+', '+(r.status||''))}"></button>`}).join(''):'';
  document.querySelectorAll('.fg-runs').forEach(el=>el.innerHTML=html);
}
/* The story. Faces for agents (the mission itself is not a person, so it gets its mark),
   one line per thing that happened, the time at the right. */
function fgFace(name){
  if(!name)return '<span class="fr-glyph">▲</span>';
  const n=String(name).replace(/^@/,'');
  return (typeof avatarImg==='function'&&!/-master$/.test(n))?avatarImg(n,'fr-av'):'<span class="fr-glyph">▲</span>';
}
function fgWho(name){const n=String(name||'').replace(/-master$/,'');return n?esc(n):esc(FG.flow||'the mission')}
function fgPaintStory(box){
  const rows=FG.story.map(e=>{
    const tm=`<time>${new Date(e.t).toLocaleTimeString([],{hour:'2-digit',minute:'2-digit',second:'2-digit'})}</time>`;
    const q=x=>x?`<div class="fr-say">${esc(String(x).slice(0,600))}</div>`:'';
    switch(e.kind){
      case 'start':return `<div class="fr-ev sys">${fgFace('')}<div><div class="fr-line">${tm}<b>${fgWho('')}</b> started ${FG_ORIGIN[FG.meta.origin]||''}</div>
        ${FG.meta.input?q(FG.meta.input):''}${e.text?`<div class="fr-note">${esc(e.text)}</div>`:''}</div></div>`;
      case 'ask':return `<div class="fr-ev">${fgFace('')}<div><div class="fr-line">${tm}<b>${fgWho('')}</b> handed <b>${esc(e.to)}</b> a task</div>${q(e.text)}</div>${fgFace(e.to)}</div>`;
      case 'tool':return `<div class="fr-ev tl">${fgFace(e.who)}<div><div class="fr-line">${tm}<b>${esc(e.who)}</b> used ${
        e.tools.map(x=>`<code class="${x.ok===false?'bad':''}">${esc(x.name)}${x.ok===false?' ✗':''}</code>`).join(' ')}</div></div></div>`;
      case 'talk':return `<div class="fr-ev talk ${e.phase==='reply'?'reply':''}">${fgFace(e.who)}<div><div class="fr-line">${tm}<b>${fgWho(e.who)}</b> ${
        e.phase==='reply'?'answered':e.phase==='say'?(e.to?'said to':'said'):'asked'} ${e.to?`<b>${fgWho(e.to)}</b>`:''}${e.provider?` <span class="mut">· ${esc(e.provider)}</span>`:''}</div>
        <div class="fr-bubble">${esc(String(e.text||'').slice(0,e.phase==='say'?3000:700))}</div></div></div>`;
      case 'done':return `<div class="fr-ev ${e.ok?'ok':'err'}">${fgFace(e.who)}<div><div class="fr-line">${tm}<b>${esc(e.who)}</b> ${
        e.ok?'finished':'stopped ('+esc(e.status||'error')+')'}</div>${e.fault?`<div class="fr-note err">${esc(e.fault)}</div>`:''}
        ${e.handle?`<button class="fr-link" onclick="fgOpenHandle('${jsq(e.handle)}')">See what came back</button>`:''}
        ${e.node?`<button class="fr-link" onclick="fgSelect('${jsq(e.node)}')">Every step</button>`:''}</div></div>`;
      case 'wait':if(e.resumed)return `<div class="fr-ev sys ${e.state==='allowed'?'ok':'warn'}">${fgFace('')}<div class="fr-line">${tm}<b>Carried on</b> · you said ${e.state==='allowed'?'allow':'deny'}</div></div>`;
        if(e.state==='parked')return `<div class="fr-ev warn">${fgFace(e.who)}<div><div class="fr-line">${tm}<b>${esc(e.who||'an agent')}</b> is waiting for you to allow <code>${esc(e.tool)}</code></div>
        <div class="fr-note">Nobody answered, so the mission is paused here. Answer in the Brief and it carries on.</div>
        <button class="fr-link" onclick="openApp('brief')">Open the Brief</button></div></div>`;
        return `<div class="fr-ev ${e.state==='asked'?'warn':e.state==='allowed'?'ok':'err'}">${fgFace(e.who)}<div><div class="fr-line">${tm}<b>${esc(e.who||'an agent')}</b> ${
        e.state==='asked'?'is waiting for you to allow':e.state==='allowed'?'was allowed':'was refused'} <code>${esc(e.tool)}</code></div>
        ${e.state==='asked'&&e.text?`<div class="fr-note">${esc(e.text)}</div>`:''}
        ${e.state==='asked'&&!FG.ended?`<button class="fr-link" onclick="fgReview()">Review</button>`:''}</div></div>`;
      case 'audit':{
        if(e.phase==='start')return `<div class="fr-ev">${fgFace(e.who)}<div class="fr-line">${tm}<b>${esc(e.who)}</b> is checking the work${e.dept?' for '+esc(e.dept):''}. Nobody who did it chose to be checked.</div></div>`;
        const cls=e.verdict==='pass'?'ok':e.verdict==='fail'?'err':'warn';
        return `<div class="fr-ev ${cls}">${fgFace(e.who)}<div><div class="fr-line">${tm}<b>${esc(e.who)}</b> ${
          e.verdict==='pass'?'found nothing wrong':e.verdict==='concerns'?'has concerns':e.verdict==='fail'?'failed the work':'could not check it'}</div>
          ${(e.findings||[]).length?`<div class="fr-say">${(e.findings||[]).map(f=>esc(f)).join('<br>')}</div>`:e.why?`<div class="fr-note">${esc(e.why)}</div>`:''}</div></div>`;}
      case 'note':return `<div class="fr-ev ${e.level==='error'?'err':'warn'} sys"><span class="fr-glyph">!</span><div class="fr-line">${tm}${esc(e.text)}</div></div>`;
      case 'end':return `<div class="fr-ev sys ${e.ok?'ok':'err'}">${fgFace('')}<div><div class="fr-line">${tm}<b>${e.ok?'Done':'It stopped'}</b>${
        e.delivered&&e.delivered.length?' · delivered to '+esc(e.delivered.join(', ')):''}</div>${e.fault?`<div class="fr-note err">${esc(e.fault)}</div>`:''}</div></div>`;
    }
    return '';
  }).join('');
  const think=FG.think&&FG.think.text?`<div class="fr-ev think">${fgFace(FG.think.agent)}<div class="fr-line"><i>${esc(FG.think.agent||'agent')} is thinking…</i> <span class="mut">${esc(FG.think.text.slice(-160))}</span></div></div>`:'';
  const html=(rows||(FG.ended?'<p class="mut">Nothing was recorded for this run.</p>':'<p class="mut">Getting started…</p>'))+think;
  if(box.dataset.h===html)return;
  // a run in progress opens on its latest line; after that it follows only while you
  // are already at the bottom, so reading back up is never yanked away
  const first=!box.dataset.h,atBottom=first||box.scrollHeight-box.scrollTop-box.clientHeight<40;
  box.dataset.h=html;box.innerHTML=html;
  if(atBottom&&!FG.ended){box.scrollTop=box.scrollHeight;
    // the window may be what scrolls, not the story: bring the newest line into view there too
    if(first&&box.lastElementChild)box.lastElementChild.scrollIntoView({block:'nearest'})}
}
async function fgRerun(){
  if(!FG.flow)return;
  const d=await fetch('/api/fabric/runs/'+FG.run).then(r=>r.json()).catch(()=>({}));
  const input=((d.run||{}).input)||'';
  const r=await fetch('/api/flows/'+encodeURIComponent(FG.flow)+'/run',{method:'POST',
    headers:{'Content-Type':'application/json'},
    body:JSON.stringify({input,surface:'gui'})}).then(r=>r.json()).catch(()=>({error:'could not start it'}));
  if(r.error)return toast(r.error);
  fgReset(r.run_id,FG.flow);fgPaint();
  toast('running again');
}
/* From the inspector into the editor, carrying the change you just typed. The run keeps
   going: a definition edit is for the next run, and pretending otherwise — mutating a flow
   mid-flight — would make a run's own record of itself a lie. */
async function frAiEdit(){
  if(!FG.flow)return;
  const ask=($('#fr-ai')||{}).value||'';
  const fl=await fetch('/api/flows').then(r=>r.json()).catch(()=>({flows:[]}));
  FLOWS_CACHE=fl.flows||[];
  if(!FLOWS_CACHE.some(f=>f.name===FG.flow))return toast('that flow no longer exists');
  await openFLW(FG.flow);
  const box=$('#flw-ai');
  if(box&&ask.trim()){box.value=ask.trim();flwAiApply()}
  else if(box)box.focus();
}
async function fgOpenBoardRaw(){
  const box=$('#fr-raw');if(!box)return;
  if(box.innerHTML){box.innerHTML='';return}
  const d=await fetch('/api/fabric/runs/'+FG.run).then(r=>r.json()).catch(()=>({events:[]}));
  box.innerHTML=`<div class="provbox"><div class="ptitle" style="margin-top:0">Raw events
      (${(d.events||[]).length})</div>
    <pre style="white-space:pre-wrap;font-size:11px;max-height:240px;overflow:auto">${
      esc((d.events||[]).filter(e=>e.type!=='heartbeat')
        .map(e=>new Date(e.ts*1000).toLocaleTimeString()+'  '+e.type+'  '
          +JSON.stringify(e.payload)).join('\n'))}</pre></div>`;
}
async function runFlow(name){
  const i=$('#fl-in-'+name);
  let r;
  try{
    r=await apiJSON('/api/flows/'+encodeURIComponent(name)+'/run',{method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({input:(i&&i.value||'').trim(),surface:'gui'})});
  }catch(e){return toast(e.message||String(e))}
  // Only reset if flow_start has not already landed: the server hands back the run id the
  // moment the row exists, which is a beat BEFORE it broadcasts flow_start — so a reset
  // here can arrive second and wipe the master node the event just created.
  if(FG.run!==r.run_id)fgReset(r.run_id,name);
  openRunInspector(r.run_id);   // running by hand is debugging: bring the log to them
  fgPaint();
}
async function delFlow(name){
  if(!await osConfirm('Delete the flow “'+name+'”?',
     'Its triggers stop and the permissions it was granted are revoked. Anything you granted by hand stays.',
     {danger:true,confirmText:'Delete'}))return;
  await fetch('/api/flows/'+encodeURIComponent(name),{method:'DELETE'});
  refreshApp('fabric');
}

/* --- the flow editor: permissions and triggers are part of the DEFINITION ---------- */
var FLW=null;
/* A device trigger in words (devtrig.words): "when zone-cold: Cold room B temperature is above -15 for 2 min". */
var DEV_WHEN_WORDS={on:'turns on',off:'turns off',above:'is above',below:'is below',changes:'changes',
  offline:'stops answering',online:'answers again'};
function devTrigWords(c){
  const m=c.machine||'a machine',w=c.when||'';
  const what=(w==='offline'||w==='online')?m:m+': '+String(c.item||'a thing').replace(/^esp\.[^.]+\.[^.]+\./,'').replace(/_/g,' ');
  const sec=+c.for||0;
  return 'when '+what+' '+(DEV_WHEN_WORDS[w]||w)+((w==='above'||w==='below')?' '+(c.value??''):'')
    +(sec?' for '+(sec<60?sec+' s':Math.round(sec/60)+' min'):'');
}
async function openFLW(name,draft){
  const [subs,tools,skills,models,links,devs,recs]=await Promise.all([
    fetch('/api/subagents').then(r=>r.json()).catch(()=>({subagents:[]})),
    fetch('/api/tools').then(r=>r.json()).catch(()=>({tools:[]})),
    fetch('/api/skills').then(r=>r.json()).catch(()=>({skills:[]})),
    fetch('/api/models').then(r=>r.json()).catch(()=>({models:[]})),
    fetch('/api/team/links').then(r=>r.json()).catch(()=>({links:[]})),
    fetch('/api/devices/things').then(r=>r.json()).catch(()=>({machines:[]})),
    fetch('/api/recordings').then(r=>r.json()).catch(()=>({recordings:[]}))]);
  const ex=name?FLOWS_CACHE.find(f=>f.name===name):null;
  FLW={exists:!!ex,subs:subs.subagents||[],tools:tools.tools||[],skills:skills.skills||[],
    links:(links.links||[]).map(l=>l.label),devices:(devs&&devs.machines)||[],
    recNames:((recs&&recs.recordings)||[]).map(r=>r.name).filter(Boolean),
    models:models.models||[],q:'',draft:(draft||null),
    d:ex?JSON.parse(JSON.stringify(ex))
       :Object.assign({name:'',description:'',mission:'',roster:[],model:'',
         permissions:{tools:[],mcp:[],skills:[],net:[],fs_read:[],fs_write:[],memory:'read-space'},
         sinks:[{kind:'origin'}],triggers:[],autonomy_cap:'balanced',max_delegations:12,
         max_steps:24,max_seconds:1800,enabled:1},draft||{})};
  const p=FLW.d.permissions=FLW.d.permissions||{};
  ['tools','mcp','skills','net','fs_read','fs_write'].forEach(k=>p[k]=p[k]||[]);
  p.memory=p.memory||'read-space';
  // Agents the draft proposes but that do not exist yet. They are created on Save, never
  // before: a draft you closed without saving must not leave three subagents behind.
  FLW.d.new_agents=FLW.d.new_agents||[];
  drawFLW();
}
function flwNewAgent(spec){
  // The wizard is opened OVER the flow editor (appended later, so it stacks above) and the
  // flow's half-filled form is saved into FLW.d first — nothing typed is lost either way.
  flwCollect();
  openSAW(null,{name:(spec||{}).name||'',soul:(spec||{}).soul||'',tools:(spec||{}).tools||[],
    onSaved:async nm=>{
      const sa=await fetch('/api/subagents').then(r=>r.json()).catch(()=>({subagents:[]}));
      FLW.subs=sa.subagents||[];
      FLW.d.new_agents=(FLW.d.new_agents||[]).filter(a=>a.name!==nm);  // it exists now
      flwRoster(nm,true);
      drawFLW();
      toast('“'+nm+'” created and added to the roster');
    },
    onCancel:()=>drawFLW()});
}
function flwDropNewAgent(nm){
  FLW.d.new_agents=(FLW.d.new_agents||[]).filter(a=>a.name!==nm);
  FLW.d.roster=(FLW.d.roster||[]).filter(r=>r.subagent!==nm);
  flwCollect();drawFLW();
}
/* A mission's own tables, as the lines a person types: `songs: day date, title text`. */
function flwDbLines(db){
  if(typeof db==='string')return db;
  const t=(db&&db.tables)||{};
  return Object.keys(t).map(n=>n+': '+Object.keys(t[n]).map(c=>c+' '+t[n][c]).join(', ')).join('\n');
}
function flwToggle(list,v,on){const a=FLW.d.permissions[list];
  if(on&&!a.includes(v))a.push(v);if(!on)FLW.d.permissions[list]=a.filter(x=>x!==v);flwPreview()}
function flwRoster(nm,on){
  const r=FLW.d.roster;
  if(on&&!r.some(x=>x.subagent===nm))r.push({subagent:nm,why:''});
  if(!on)FLW.d.roster=r.filter(x=>x.subagent!==nm);
  flwPreview();
}
/* An agent on a LINKED team (analyst@office) can be on a mission's roster. The task
   crosses the link as a question; what it does there is that team's decision — their
   gate, their standing permissions — and its answer lands here untrusted. Who you may
   ask is theirs to say, so "Who?" asks them live rather than guessing a name. */
function flwLinkedHTML(d){
  const on=(d.roster||[]).filter(x=>String(x.subagent).includes('@'));
  const rows=on.map(x=>`<label class="sawrow on"><input type="checkbox" checked
      onchange="flwRoster('${jsq(x.subagent)}',this.checked);this.closest('.sawrow').classList.toggle('on',this.checked)">
      <div class="grow"><div class="n">${esc(x.subagent)} <span class="lbadge">linked team</span></div>
        <div class="d">works on ${esc(String(x.subagent).split('@')[1])}’s machine under their permissions; its answer is untrusted here</div></div></label>`).join('');
  if(!(FLW.links||[]).length)return rows+(rows?'':'<p class="mut flw-linked-why">Agents on another machine or account can join a mission once you link with them (Settings → Network & Teams).</p>');
  return rows+`<div class="flw-linked"><input id="flw-la" placeholder="their agent, e.g. analyst" autocomplete="off" autocapitalize="off" spellcheck="false">
      <span>@</span><select id="flw-ll">${FLW.links.map(l=>`<option>${esc(l)}</option>`).join('')}</select>
      <button class="sawchip" onclick="flwLinkedWho()">Who?</button><button class="sawchip" onclick="flwAddLinked()">Add</button></div>
    <div class="mut flw-linked-why" id="flw-lwho"></div>`;
}
function flwAddLinked(name){
  const a=(name||(document.getElementById('flw-la')||{}).value||'').trim(), l=(document.getElementById('flw-ll')||{}).value||'';
  if(!a||!l){toast('name one of their agents — Who? asks them');return}
  flwCollect();flwRoster(a+'@'+l,true);drawFLW();
}
async function flwLinkedWho(){
  const l=(document.getElementById('flw-ll')||{}).value||'', box=document.getElementById('flw-lwho');if(!box)return;
  box.textContent='asking '+l+'…';
  const r=await fetch('/api/team/links/'+encodeURIComponent(l)+'/roster').then(r=>r.json()).catch(()=>({error:'no answer'}));
  if(!document.body.contains(box))return;
  box.innerHTML=!r.ok?esc(r.error||'not reachable')
    :(r.agents||[]).length?'You may ask: '+r.agents.map(a=>`<button class="sawchip" onclick="flwAddLinked('${jsq(a.name)}')">${esc(a.name)}</button>`).join(' ')
    :esc(l)+' has not let your team ask any of their agents yet — that is their choice, on their side.';
}
function flwSink(kind,on){
  const s=FLW.d.sinks||[];
  if(on&&!s.some(x=>x.kind===kind))s.push({kind});
  FLW.d.sinks=on?s:s.filter(x=>x.kind!==kind);
}
function flwAddTrigger(kind){
  const c=kind==='cron'?{type:'daily',at:'08:00'}
    :kind==='message'?{pattern:'',mode:'prefix',surfaces:['telegram','gui']}
    :kind==='os_event'?{event:flwFirstOsEvent(),match:''}
    :kind==='flow_done'?{flow:'',status:'any'}
    :kind==='device'?{machine:((FLW.devices||[])[0]||{}).machine||'',item:'',when:'above',value:'',for:0}:{};
  FLW.d.triggers=(FLW.d.triggers||[]).concat([{kind,config:c,cooldown_secs:60,enabled:1}]);
  drawFLW();
}
/* The first OS event this machine can actually fire. A new trigger must not
   default to one that is greyed out on the box you are standing at. */
function flwFirstOsEvent(){
  const gone=(typeof PLATFORM!=='undefined'&&PLATFORM.os_events)||{};
  return ['notification','file_change','login','idle'].find(x=>!gone[x])||'file_change';
}
function flwDelTrigger(i){FLW.d.triggers.splice(i,1);drawFLW()}
function flwTrigSet(i,key,val){
  const t=FLW.d.triggers[i];if(!t)return;
  if(key==='cooldown_secs')t.cooldown_secs=+val||0;
  else if(t.kind==='device'&&(key==='value'||key==='for'))t.config[key]=val===''?'':+val;
  else t.config[key]=val;
}
/* ＋ device: a machine (this hub's own boards, or one it set up), one of its things, and what it
   does. Only what Bento can read is offered, and never a text sensor: a rule judges numbers. */
function flwDeviceFields(t,i){
  const c=t.config||{},ms=FLW.devices||[];
  if(!ms.length)return `<span class="sub">No machine has hardware here yet. Add boards or set up a Pi in Devices.</span>`;
  const m=ms.find(x=>x.machine===c.machine)||{things:[]};
  const th=(m.things||[]).find(x=>x.id===c.item);
  const machineOnly=c.when==='offline'||c.when==='online';
  const whens=machineOnly||!th?['on','off','changes','above','below','offline','online']
    :th.onoff?['on','off','changes','offline','online']:['above','below','offline','online'];
  const sel=(k,opts)=>`<select data-trig="${i}" data-key="${k}" style="width:auto;max-width:220px" onchange="flwCollect();drawFLW()">${opts}</select>`;
  return sel('machine',`<option value="">— a machine —</option>`+ms.map(x=>`<option value="${esc(x.machine)}" ${x.machine===c.machine?'selected':''}>${esc(x.machine)}${x.here?' (this hub)':''}</option>`).join(''))
    +(machineOnly?'':sel('item',`<option value="">— a thing —</option>`+(m.things||[]).map(x=>`<option value="${esc(x.id)}" ${x.id===c.item?'selected':''}>${esc(x.name)}${x.unit?' ('+esc(x.unit)+')':''}</option>`).join('')))
    +sel('when',whens.map(w=>`<option value="${w}" ${c.when===w?'selected':''}>${DEV_WHEN_WORDS[w]}</option>`).join(''))
    +((c.when==='above'||c.when==='below')?`<input data-trig="${i}" data-key="value" type="number" step="any" value="${esc(String(c.value??''))}" placeholder="value" style="width:80px">`:'')
    +(machineOnly?'':`<span class="sub">for</span><input data-trig="${i}" data-key="for" type="number" min="0" max="3600" value="${+c.for||0}" title="seconds it must hold first" style="width:70px"><span class="sub">s</span>`)
    +(c.machine?`<div class="sub flw-trig-note" style="flex-basis:100%">${esc(devTrigWords(c))}${m.live?' · heard as it happens':' · heard each minute until it runs this version'}</div>`:'');
}
/* Devices → a thing → When…: a new mission that starts on it. */
async function devWhen(machine,item){
  await openFLW(null);
  if(!FLW)return;
  const m=(FLW.devices||[]).find(x=>x.machine===machine)||{things:[]};
  const th=(m.things||[]).find(x=>x.id===item)||{};
  FLW.d.triggers=[{kind:'device',config:{machine,item,when:th.onoff?'on':'above',value:'',for:0},cooldown_secs:60,enabled:1}];
  FLW.d.permissions.devices={read:[machine+'/*'],set:[]};
  ['device_get','device_set'].forEach(t=>{if(!FLW.d.permissions.tools.includes(t))FLW.d.permissions.tools.push(t)});
  FLW.d.mission='When this happens, find out what is going on and tell me. If something should be switched, ask me first.';
  drawFLW();
}
var FLW_VERB={'browser.read':'read ','browser.act':'click and type on ','browser.commit':'post on ',
  'recording.replay':'replay ','agent.invoke':'call ','tool.use':'use ','memory.write':'remember in ',
  'memory.read':'recall from ','fs.read':'read ','fs.write':'write ','net.fetch':'fetch ','app.call':'ask '};
function flwVerb(a){return FLW_VERB[a]||''}
async function flwPreview(){
  const box=$('#flw-preview');if(!box)return;
  flwCollect();
  try{
    const r=await fetch('/api/flows/preview',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify(FLW.d)}).then(r=>r.json());
    if(r.error){box.innerHTML=`<span style="color:var(--warn,#f59e0b)">${esc(r.error)}</span>`;return}
    // a site the mission names and a recording that works on it both read it: say it once
    const seen=new Set(),g=(r.grants||[]).filter(x=>{const k=x.effect+x.action+x.resource;if(seen.has(k))return false;seen.add(k);return true});
    box.innerHTML=`Saving grants <b>${g.length}</b> permission${g.length===1?'':'s'}: `
      // the action's own word beside the resource: one site is read, acted on and replayed on,
      // and three bare "site:suno.com" said nothing about which was which
      +esc(g.slice(0,6).map(x=>(x.effect==='deny'?'✕ ':'✓ ')+flwVerb(x.action)+x.resource).join(' · '))
      +(g.length>6?` +${g.length-6} more`:'');
  }catch(e){}
}
/* A mission's sites as lines: "suno.com", "news.example read", "shop.example auto". */
function flwSitesLines(sites){
  return (sites||[]).map(s=>typeof s==='string'?s:(s.site+(!s.act?' read':s.publish==='auto'?' auto':''))).join('\n');
}
function flwSitesRead(text){
  const out=[];String(text||'').split('\n').forEach(l=>{const w=l.trim().split(/\s+/);if(!w[0])return;
    const how=(w[1]||'').toLowerCase();out.push({site:w[0],act:how!=='read',publish:how==='auto'?'auto':'ask'})});
  return out;
}
function flwCollect(){
  const d=FLW.d,g=id=>{const e=$(id);return e?e.value:''};
  if($('#flw-name'))d.name=g('#flw-name').trim();
  d.description=g('#flw-desc');d.mission=g('#flw-mission');d.model=g('#flw-model');
  d.autonomy_cap=g('#flw-cap')||'balanced';
  d.max_delegations=+g('#flw-deleg')||12;d.max_steps=+g('#flw-steps')||24;
  d.max_seconds=+g('#flw-secs')||1800;
  const lines=s=>String(s||'').split('\n').map(x=>x.trim()).filter(Boolean);
  d.permissions.net=lines(g('#flw-net'));
  d.permissions.fs_read=lines(g('#flw-fsr'));
  d.permissions.fs_write=lines(g('#flw-fsw'));
  // its own tables: sent as the lines typed (flows.clean_db reads them); empty means none
  if($('#flw-db')){const t=g('#flw-db').trim();if(t)d.permissions.db=t;else delete d.permissions.db}
  if($('#flw-devr'))d.permissions.devices={read:lines(g('#flw-devr')),set:lines(g('#flw-devs'))};
  // signed-in sites, recordings, its own tools and a run limit (flows.clean_sites / clean_recordings / clean_own)
  if($('#flw-sites'))d.permissions.sites=flwSitesRead(g('#flw-sites'));
  if($('#flw-recs')){const r=lines(g('#flw-recs'));const was=(d.permissions.recordings||[]);
    d.permissions.recordings=r.map(n=>{const o=was.find(x=>x&&typeof x==='object'&&String(x.name||'').toLowerCase()===n.toLowerCase());
      return o?{name:n,publish:o.publish||'ask'}:{name:n,publish:'ask'}});
    if(!d.permissions.recordings.length)delete d.permissions.recordings}
  if($('#flw-own')){const own={...(d.permissions.own||{}),tools:g('#flw-own').split(/[\s,]+/).map(x=>x.trim()).filter(Boolean),
      runs_per_day:Math.max(0,+g('#flw-runs')||0)};
    if(own.tools.length||own.runs_per_day)d.permissions.own=own;else delete d.permissions.own}
  d.permissions.memory=g('#flw-mem')||'read-space';
  {const t=document.querySelector('#flw-talk');if(t)d.permissions.talk=!!t.checked;}
  (d.triggers||[]).forEach((t,i)=>{
    document.querySelectorAll(`[data-trig="${i}"]`).forEach(el=>{
      flwTrigSet(i,el.getAttribute('data-key'),el.type==='number'?+el.value:el.value);
    });
  });
}
function drawFLW(){
  let ov=$('#flw-ov');
  if(!FLW){ov&&ov.remove();return}
  if(!ov){ov=document.createElement('div');ov.id='flw-ov';
    ov.style.cssText='position:fixed;inset:0;z-index:9998;background:rgba(5,7,9,.75);backdrop-filter:blur(4px);display:flex;align-items:center;justify-content:center';
    ov.onclick=e=>{if(e.target===ov){FLW=null;drawFLW()}};document.body.appendChild(ov);}
  const d=FLW.d,p=d.permissions;
  const pending=(d.new_agents||[]).map(a=>`<label class="sawrow on" style="border-style:dashed">
      <span style="width:16px;text-align:center">✦</span>
      <div class="grow"><div class="n">${esc(a.name)} <span class="lbadge">will be created on save</span></div>
        <div class="d">${esc((a.soul||'').slice(0,90))}${(a.tools||[]).length?' · '+esc((a.tools||[]).join(', ')):''}</div></div>
      <button onclick="event.preventDefault();flwNewAgent(${esc(JSON.stringify(a))})" title="edit and create it now">✎</button>
      <button onclick="event.preventDefault();flwDropNewAgent('${jsq(a.name)}')" title="drop it">✕</button></label>`).join('');
  const roster=pending+(FLW.subs.map(s=>{const on=(d.roster||[]).some(x=>x.subagent===s.name);
    return `<label class="sawrow ${on?'on':''}"><input type="checkbox" ${on?'checked':''}
      onchange="flwRoster('${jsq(s.name)}',this.checked);this.closest('.sawrow').classList.toggle('on',this.checked)">
      <div class="grow"><div class="n">${esc(s.name)}</div><div class="d">${esc((s.soul||'').slice(0,90))}</div></div></label>`;
  }).join('')||(pending?'':'<p class="mut">No subagents yet — create one below; the master orchestrates, it does not do the work itself.</p>'))
    +flwLinkedHTML(d);
  const q=(FLW.q||'').toLowerCase();
  const tl=FLW.tools.filter(t=>!q||t.name.toLowerCase().includes(q)||(t.description||'').toLowerCase().includes(q))
    .slice(0,60).map(t=>{const on=p.tools.includes(t.name);
      return `<label class="sawrow ${on?'on':''}"><input type="checkbox" ${on?'checked':''}
        onchange="flwToggle('tools','${jsq(t.name)}',this.checked);this.closest('.sawrow').classList.toggle('on',this.checked)">
        <div class="grow"><div class="n">${esc(t.name)}</div><div class="d">${esc((t.description||'').slice(0,100))}</div></div></label>`}).join('');
  const skl=FLW.skills.map(s=>{const on=p.skills.includes(s.name);
    return `<label class="sawrow ${on?'on':''}"><input type="checkbox" ${on?'checked':''}
      onchange="flwToggle('skills','${jsq(s.name)}',this.checked);this.closest('.sawrow').classList.toggle('on',this.checked)">
      <div class="grow"><div class="n">${esc(s.name)}</div></div></label>`}).join('')
    ||'<p class="mut">No skills installed.</p>';
  const sinkBox=['origin','telegram','gui','notify','report'].map(k=>{
    const on=(d.sinks||[]).some(x=>x.kind===k);
    return `<label class="sawchip ${on?'on':''}" style="cursor:pointer"><input type="checkbox" style="margin-right:5px"
      ${on?'checked':''} onchange="flwSink('${jsq(k)}',this.checked);this.closest('label').classList.toggle('on',this.checked)">${k}</label>`;
  }).join(' ');
  const trigs=(d.triggers||[]).map((t,i)=>{
    const c=t.config||{};
    let f='';
    if(t.kind==='cron')f=`<select data-trig="${i}" data-key="type" style="width:auto">
        ${['daily','weekly','interval','once'].map(x=>`<option ${c.type===x?'selected':''}>${x}</option>`).join('')}</select>
      <select data-trig="${i}" data-key="day" style="width:auto" title="weekly: which day">${WEEKDAY_NAMES.map((n,k)=>`<option value="${k}" ${+c.day===k?'selected':''}>${n}</option>`).join('')}</select>
      <input data-trig="${i}" data-key="at" value="${esc(c.at||'08:00')}" placeholder="HH:MM" style="width:80px">
      <input data-trig="${i}" data-key="minutes" type="number" value="${c.minutes||60}" placeholder="minutes" style="width:80px">`;
    else if(t.kind==='message')f=`<input data-trig="${i}" data-key="pattern" value="${esc(c.pattern||'')}" placeholder="pattern e.g. vendor:">
      <select data-trig="${i}" data-key="mode" style="width:auto">${['prefix','substring','regex'].map(x=>`<option ${c.mode===x?'selected':''}>${x}</option>`).join('')}</select>`;
    else if(t.kind==='os_event'){
      // Two of the four OS events need AgentOS to BE the Linux session (the
      // notification daemon claims org.freedesktop.Notifications only in DE mode;
      // the login hook runs only in DE/KIOSK). /api/platform says which can fire
      // here, so on a hosted or headless box they are disabled and say why —
      // offering them would be a control that saves, looks armed, and never fires.
      const gone=(typeof PLATFORM!=='undefined'&&PLATFORM.os_events)||{};
      f=`<select data-trig="${i}" data-key="event" style="width:auto">
        ${['notification','file_change','login','idle'].map(x=>`<option ${c.event===x?'selected':''} ${gone[x]?'disabled':''} title="${esc(gone[x]||'')}">${x}${gone[x]?' — not on this machine':''}</option>`).join('')}</select>
      <input data-trig="${i}" data-key="match" value="${esc(c.match||'')}" placeholder="match…" style="width:110px">
      <input data-trig="${i}" data-key="path" value="${esc(c.path||'')}" placeholder="path…" style="width:110px">`
        +(gone[c.event]?`<div class="sub" style="flex-basis:100%;color:var(--warn,#f0b429)">${esc(gone[c.event])}</div>`:'');
    }
    else if(t.kind==='flow_done'){
      // Chaining, expressed in the OS: this flow starts when another one ends. The
      // list is every OTHER flow — a flow that followed itself would be a loop with
      // no exit, which the save refuses anyway.
      const others=(FLOWS_CACHE||[]).map(x=>x.name).filter(n=>n&&n!==FLOW_SEL);
      f=`<span class="sub">after</span>
      <select data-trig="${i}" data-key="flow" style="width:auto">
        <option value="">— pick a flow —</option>
        ${others.map(n=>`<option ${c.flow===n?'selected':''}>${esc(n)}</option>`).join('')}</select>
      <select data-trig="${i}" data-key="status" style="width:auto">
        ${['any','ok','failed'].map(x=>`<option ${c.status===x?'selected':''}>${x}</option>`).join('')}</select>
      <span class="sub">its output becomes this flow's input</span>`;
    }
    else if(t.kind==='device')f=flwDeviceFields(t,i);
    else f=`<span class="sub">a URL with its own secret is minted on save${t.secret?' (already minted)':''}</span>`;
    return `<div class="row flw-trig" style="gap:5px;margin-bottom:5px;align-items:center">
      <span class="lbadge">${esc(t.kind)}</span>${f}
      <span class="sub">at most every</span><input data-trig="${i}" data-key="cooldown_secs" type="number" value="${t.cooldown_secs||60}" title="cooldown seconds" style="width:70px"><span class="sub">s</span>
      <button onclick="flwCollect();flwDelTrigger(${i})">✕</button></div>`;
  }).join('');
  const mopts=['<option value="">inherit from control plane (OS default)</option>']
    .concat(FLW.models.map(m=>`<option value="${m.id}" ${d.model===m.id?'selected':''}>${esc(m.id)}</option>`)).join('');

  ov.innerHTML=`<div class="flw-box" style="width:1060px;max-width:96vw;max-height:90vh;background:var(--bg2,#111419);
      border:1px solid var(--line,#232a35);border-radius:16px;padding:22px 24px;display:flex;gap:18px"
      onclick="event.stopPropagation()">
   <div class="flw-l" style="flex:1.35;min-width:0;overflow:auto;max-height:82vh;padding-right:4px">
    <div class="sawh">${FLW.exists?'Edit mission':(FLW.draft?'Review this draft':'New mission')}</div>
    <div class="sawsub">Work that runs on its own. Its lead picks who does each part while it runs.
      Saving writes what it may use and what starts it.</div>
    ${FLW.draft?`<div class="provbox" style="margin:8px 0">
      <div class="sub">✦ Drafted by <b>${esc((FLW.draft.model||'').split('/').pop()||'the model')}</b>.
        Nothing has been created yet — change anything, then Save.</div>
      ${FLW.draft.notes?`<div class="sub" style="margin-top:4px">assumed: ${esc(FLW.draft.notes)}</div>`:''}
      ${(FLW.draft.warnings||[]).map(w=>`<div class="sub" style="color:var(--warn,#f59e0b)">⚠ ${esc(w)}</div>`).join('')}
      ${(FLW.draft.suggested_mcp||[]).map(p=>`<div class="sub flw-part">✦ might help: <b>${esc(p.title)}</b> — ${esc(p.why||p.description)}
        ${p.connected?'<span class="mut">(connected — grant it under Permissions)</span>':`<button class="sawchip" onclick="openApp('mcp');toast('find ${jsq(p.title)} in the Store and Connect it — then grant it here')">Connect</button>`}</div>`).join('')}
      ${FLW.draft.request?`<button class="sawchip" style="margin-top:6px" onclick="flwDraftAgain()">✦ Draft again</button>`:''}
      </div>`:''}
    <label>Name</label><input id="flw-name" value="${esc(d.name)}" placeholder="e.g. vendor-digest" ${FLW.exists?'disabled':''}>
    <label>What it is for, in your own words</label>
    <textarea id="flw-mission" rows="3" placeholder="Summarise this week's vendor mentions and send me the top three.">${esc(d.mission||'')}</textarea>
    <label>Description (optional)</label><input id="flw-desc" value="${esc(d.description||'')}">
    <label>Orchestrator brain</label><select id="flw-model">${mopts}</select>

    <div class="sawgrp">Who may work on it</div>
    <div style="max-height:180px;overflow:auto">${roster}</div>
    <button class="sawchip" style="margin-top:6px" onclick="flwNewAgent()">＋ New agent</button>
    <button class="sawchip" style="margin-top:6px" onclick="flwAiOpen()">✦ Change it with AI</button>

    <div class="sawgrp">What the roster may do (granted on save)</div>
    <input id="flw-q" placeholder="Search tools…" oninput="FLW.q=this.value;drawFLW()" value="${esc(FLW.q||'')}">
    <div style="max-height:170px;overflow:auto;margin:6px 0">${tl}</div>
    <div class="row" style="gap:8px">
      <div style="flex:1"><label>Web addresses it may fetch (one per line)</label>
        <textarea id="flw-net" rows="2" placeholder="https://api.example.com/*">${esc((p.net||[]).join('\n'))}</textarea></div>
      <div style="flex:1"><label>Memory</label>
        <select id="flw-mem" onchange="flwPreview()">${['none','read','read-space','read-write'].map(x=>
          `<option value="${x}" ${p.memory===x?'selected':''}>${x}</option>`).join('')}</select></div>
    </div>
    <div class="row" style="gap:8px">
      <div style="flex:1"><label>Files it may read</label><textarea id="flw-fsr" rows="2" placeholder="~/Documents/launch/*">${esc((p.fs_read||[]).join('\n'))}</textarea></div>
      <div style="flex:1"><label>Files it may write</label><textarea id="flw-fsw" rows="2">${esc((p.fs_write||[]).join('\n'))}</textarea></div>
    </div>
    <div><label>Tables it keeps between runs ${pInfo('A database of the mission’s own, apart from Bento’s, so the next run carries on from what this one left. One table a line: name, then its columns with a type (text, integer, real, boolean, date, json). Every table has an id already.')}</label>
      <textarea id="flw-db" rows="2" onchange="flwPreview()" placeholder="songs: day date, title text, plays integer" spellcheck="false">${esc(flwDbLines(p.db))}</textarea></div>
    <div class="row" style="gap:8px">
      <div style="flex:1"><label>Sites it works on ${pInfo('One site a line, worked in your signed-in browser. Add “read” for reading only, or “auto” to let it post, send or pay there without asking you each time. Sign in once in Settings → Accounts → Websites.')}</label>
        <textarea id="flw-sites" rows="2" onchange="flwPreview()" placeholder="suno.com" spellcheck="false">${esc(flwSitesLines(p.sites))}</textarea></div>
      <div style="flex:1"><label>Recordings it may replay ${pInfo('One a line, by the name you kept it under in the Web window. Its agents replay it between their other steps. If you change a recording, save the mission again.')}</label>
        <textarea id="flw-recs" rows="2" onchange="flwPreview()" placeholder="${esc((FLW.recNames||[])[0]||'Make a Suno song')}" spellcheck="false">${esc((p.recordings||[]).map(r=>typeof r==='string'?r:(r.name||'')).filter(Boolean).join('\n'))}</textarea></div>
    </div>
    <div class="row" style="gap:8px;flex-wrap:wrap">
      <div style="flex:2;min-width:220px"><label>Tools it uses itself ${pInfo('Tools the mission’s orchestrator calls directly, without handing the step to an agent, e.g. run_python, notify, or mcp:server for every tool of a connected server. Each step still passes your permissions.')}</label>
        <input id="flw-own" onchange="flwPreview()" placeholder="run_python, notify" spellcheck="false" value="${esc(((p.own||{}).tools||[]).join(', '))}"></div>
      <div style="flex:1;min-width:150px"><label>Runs a day at most ${pInfo('0 means no limit. A run past it is skipped and says why.')}</label>
        <input id="flw-runs" type="number" min="0" max="96" onchange="flwPreview()" value="${(p.own||{}).runs_per_day||0}"></div>
    </div>
    ${(FLW.devices||[]).length||(p.devices&&((p.devices.read||[]).length||(p.devices.set||[]).length))?`<div class="row" style="gap:8px">
      <div style="flex:1"><label>Devices it may read ${pInfo('One per line, as machine/thing, or machine/* for everything that machine lets agents read. Its agents also need device_get in their tools.')}</label>
        <textarea id="flw-devr" rows="2" placeholder="zone-cold/*">${esc(((p.devices||{}).read||[]).join('\n'))}</textarea></div>
      <div style="flex:1"><label>Devices it may ask to set ${pInfo('One thing per line. You are asked before every switch, whatever this says.')}</label>
        <textarea id="flw-devs" rows="2" placeholder="zone-cold/esp.cold-2.switch.compressor">${esc(((p.devices||{}).set||[]).join('\n'))}</textarea></div>
    </div>`:''}
    <label class="flw-talk"><input type="checkbox" id="flw-talk" ${p.talk?'checked':''} onchange="flwPreview()">
      Specialists may consult each other — on this mission, the agents on its roster may ask one
      another mid-task (within the team's limits). Off: they only work through the orchestrator.</label>
    <label>Skills it may load</label><div style="max-height:110px;overflow:auto">${skl}</div>

    <div class="sawgrp">What starts it</div>
    ${trigs||'<p class="mut">Nothing yet — it runs when you press Run.</p>'}
    <div class="row" style="gap:6px;flex-wrap:wrap">
      ${['cron','message','webhook','os_event','flow_done','device'].map(k=>
        `<button class="sawchip" onclick="flwCollect();flwAddTrigger('${jsq(k)}')">＋ ${k}</button>`).join('')}
    </div>

    <div class="sawgrp">Where the answer goes</div>
    <div class="row" style="gap:6px;flex-wrap:wrap">${sinkBox}</div>
    <p class="mut" style="font-size:12px"><code>origin</code> answers wherever it was triggered from — a flow
      started from Telegram replies in that chat.</p>

    <div class="sawgrp">Limits &amp; trust</div>
    <div class="row" style="gap:8px">
      <div style="flex:1"><label>Autonomy cap</label><select id="flw-cap">
        ${['paranoid','balanced','full'].map(x=>`<option value="${x}" ${d.autonomy_cap===x?'selected':''}>${x}</option>`).join('')}</select></div>
      <div style="flex:1"><label>Max delegations</label><input id="flw-deleg" type="number" value="${d.max_delegations||12}"></div>
      <div style="flex:1"><label>Max steps</label><input id="flw-steps" type="number" value="${d.max_steps||24}"></div>
      <div style="flex:1"><label>Working seconds</label><input id="flw-secs" type="number" value="${d.max_seconds||1800}"></div>
    </div>
    <p class="mut" style="font-size:12px">Working seconds exclude time spent waiting for you to answer an approval.</p>
   </div>
   <div class="flw-r" style="flex:1;min-width:300px;display:flex;flex-direction:column;gap:8px;max-height:82vh">
    <div class="sawgrp" style="margin-top:0">How it runs</div>
    <div id="flw-chart" style="border:1px solid var(--line,#232a35);border-radius:10px;padding:6px;
      overflow-x:auto">${fgPredictSvg(d)}</div>
    <p class="mut" style="font-size:12px;margin:0">Its lead picks who to call while it runs.
      This is who it may call, and it changes as you tick people.</p>
    <div class="sawgrp">Change it with AI</div>
    <textarea id="flw-ai" rows="2" placeholder="also send the result to Telegram · drop the validator · run it hourly instead"></textarea>
    <div class="row" style="gap:6px">
      <button class="save" style="margin:0;flex:0 0 120px" onclick="flwAiApply()">✦ Apply</button>
      <div class="grow"><span id="flw-ai-status" class="sub"></span></div>
    </div>
    <div id="flw-ai-diff" class="sub" style="overflow:auto;max-height:150px"></div>
    <div class="provbox" style="margin-top:auto"><div id="flw-preview" class="sub">…</div></div>
    <div class="row">
      <div class="grow"></div>
      <button onclick="FLW=null;drawFLW()">Cancel</button>
      <button class="save" style="margin:0;flex:0 0 130px" onclick="flwSave()">Save mission</button>
    </div>
   </div></div>`;
  flwPreview();
}
async function flwDraftAgain(){
  const req=(FLW.draft||{}).request||'';
  if(!req)return;
  const box=$('#flw-preview');
  if(box)box.innerHTML='drafting again…';
  let r;
  try{
    r=await apiJSON('/api/flows/compose',{method:'POST',
      headers:{'Content-Type':'application/json'},body:JSON.stringify({request:req})});
  }catch(e){
    if(box)box.innerHTML='<span style="color:var(--err,#f87171)">'+esc(e.message||String(e))+'</span>';
    return;
  }
  FLW=null;drawFLW();openFLW(null,r.draft);
}
function flwAiOpen(){const a=$('#flw-ai');if(a){a.focus();a.scrollIntoView({block:'center'})}}
/* What changed, in the words of the thing that changed — so an AI edit is reviewable rather
   than a form that silently rearranged itself. */
function flwDiff(before,after){
  const out=[];
  const names=o=>(o.roster||[]).map(r=>r.subagent||r);
  const add=(label,was,now)=>{
    const a=JSON.stringify(was||[]),b=JSON.stringify(now||[]);
    if(a!==b)out.push(label+': '+(was&&was.length?was.join(', '):'—')+' → '+(now&&now.length?now.join(', '):'—'));
  };
  if((before.mission||'')!==(after.mission||''))out.push('mission rewritten');
  add('roster',names(before),names(after));
  add('tools',(before.permissions||{}).tools,(after.permissions||{}).tools);
  add('net',(before.permissions||{}).net,(after.permissions||{}).net);
  add('files read',(before.permissions||{}).fs_read,(after.permissions||{}).fs_read);
  add('files written',(before.permissions||{}).fs_write,(after.permissions||{}).fs_write);
  if(!!(before.permissions||{}).talk!==!!(after.permissions||{}).talk)
    out.push(((after.permissions||{}).talk?'+ ':'− ')+'specialists consult each other');
  if(((before.permissions||{}).memory)!==((after.permissions||{}).memory))
    out.push('memory: '+((before.permissions||{}).memory||'?')+' → '+((after.permissions||{}).memory||'?'));
  add('sinks',(before.sinks||[]).map(x=>x.kind),(after.sinks||[]).map(x=>x.kind));
  add('triggers',(before.triggers||[]).map(t=>t.kind),(after.triggers||[]).map(t=>t.kind));
  add('new agents',(before.new_agents||[]).map(a=>a.name),(after.new_agents||[]).map(a=>a.name));
  return out;
}
async function flwAiApply(){
  const ask=$('#flw-ai'),st=$('#flw-ai-status');
  const req=(ask&&ask.value||'').trim();
  if(!req)return toast('say what to change');
  flwCollect();
  const before=JSON.parse(JSON.stringify(FLW.d));
  if(st)st.innerHTML='thinking…';
  let r;
  try{
    r=await apiJSON('/api/flows/compose',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({request:req,current:FLW.d})});
  }catch(e){if(st)st.innerHTML='<span style="color:var(--err,#f87171)">'+esc(e.message||String(e))+'</span>';return}
  const dr=r.draft||{};
  // The name is yours, not the model's: an edit must never quietly fork into a new flow.
  const keepName=FLW.d.name;
  FLW.d=Object.assign(FLW.d,{...dr,name:keepName});
  FLW.d.permissions=Object.assign({tools:[],mcp:[],skills:[],net:[],fs_read:[],fs_write:[],
    memory:'read-space'},dr.permissions||{});
  FLW.d.new_agents=dr.new_agents||[];
  FLW.lastAsk=req;
  drawFLW();
  const changed=flwDiff(before,FLW.d);
  const box=$('#flw-ai-diff');
  if(box)box.innerHTML=(changed.length?'<b>changed:</b><br>'+changed.map(esc).join('<br>')
    :'<span class="mut">it did not change anything — try being more specific</span>')
    +((dr.warnings||[]).length?'<br><span style="color:var(--warn,#f59e0b)">⚠ '
      +esc(dr.warnings.join(' · '))+'</span>':'')
    +(dr.notes?'<br><span class="mut">'+esc(dr.notes)+'</span>':'');
  const st2=$('#flw-ai-status');
  if(st2)st2.innerHTML='<span class="mut">not saved yet. Review it, then Save mission</span>';
}
async function flwSave(){
  flwCollect();
  if(!FLW.d.name)return toast('give it a name');
  const r=await fetch('/api/flows',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify(FLW.d)}).then(r=>r.json());
  if(r.error)return toast(r.error);
  const g=r.report.grants,t=r.report.triggers,made=r.report.agents_created||[];
  FLW=null;drawFLW();
  toast((made.length?`created ${made.join(', ')} · `:'')
    +`flow saved · ${g.added} permissions granted, ${g.revoked} revoked · ${t.added+t.updated} triggers`);
  flwLinkedToast(r.linked);
  refreshApp('fabric');
}

