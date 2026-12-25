function openFile(rel,ext){
  // open the real file in the HOST OS default app (browser for html/pdf, viewer for images, etc.)
  openHost({path:rel});
}

/* ================= store ================= */
async function storeDiscoverInstall(i){
  const c=STORE_DISC.results[i];if(!c)return;
  const short=c.registry_name.split('/').pop();
  // discovery never installs silently — this is the user's yes/no gate
  if(!await osConfirm(`Connect ${short}?`,c.description||'',{confirmText:'Connect'}))return;
  const env={};
  const wants=[...c.env.map(e=>({n:e.name,req:e.required,d:e.description})),
               ...(c.remote_headers||[]).flatMap(h=>((h.value||'').match(/\{([\w.-]+)\}/g)||[]).map(v=>({n:v.slice(1,-1),req:h.required,d:h.description})))];
  for(const w of wants){
    const v=await osPrompt(w.n,{message:(w.d?w.d+' — ':'')+(w.req?'required — leave it empty to fill in later under Store → Connectors':'optional')});
    if(v===null)return;
    if(v.trim())env[w.n]=v.trim();
  }
  toast('⏳ installing '+short+'…');
  const r=await fetch('/api/store/mcp/install',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({registry_name:c.registry_name,env})});
  const d=await r.json();
  if(!r.ok)return toast(d.error||'install failed');
  c.installed=true;
  storeDiscoverPaint();  // signature changed (installed flag) — one clean repaint
  toast(`✓ ${d.name} added to the MCP Registry — manual in Docs`+(d.missing_env&&d.missing_env.length?` · disabled until you set: ${d.missing_env.join(', ')}`:''));
  // a server that wants a sign-in: offered as a tap, the gesture a new tab needs in Safari
  if(d.signin)toast('Sign in to '+d.name+' so its tools work',{kind:'warn',label:'Sign in',go:()=>mcpSignIn(d.name)});
  setTimeout(async()=>{
    if(await osConfirm(`Build a desktop app around "${d.name}"?`,`${agentName()} will design an AI-native app that uses its tools (permissions are declared for your consent).`,{confirmText:'Build'})){
      openApp('studio');
      const p=`Build a COMPACT single-screen app (aim for under ~150 lines total — a focused MVP, `+
        `not a suite; big apps take minutes on local models) around the newly installed MCP server "${d.name}". `+
        `Its tools are available as appTool('mcp_${d.name}_<tool>', args) — check GET /api/tools for the exact names `+
        `and build around the 1-2 most useful tools only. Purpose: ${c.description||short}. `+
        `Add ONE small AI touch via appLLM on the returned data. Compose the UI purely from the pre-injected design-system classes (.card/.row/.cols/.kpi/.empty) — no custom CSS. `+
        `Declare permissions: [{"action":"mcp.use","resource":"mcp:${d.name}/*","reason":"uses the ${d.name} integration","required":true}].`;
      setTimeout(()=>{if($('#st-prompt')){$('#st-prompt').value=p;studioBuild()}},300);
    }
  },400);
}
/* opts.into: an update of an app that is here (appupdates.py). It goes into that app by
   its name here, so its data stays, and the overwrite question isn't asked: replacing it
   is what Update means. The consent screen is still shown. */
async function storeImportStage(body,onInstalled,opts){
  opts=opts||{};
  const r=await fetch('/api/apps/import',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  const d=await r.json();
  if(!r.ok)return toast(d.error||'import failed');
  if(opts.into) d.name_conflict=false;
  const missing=[
    ...(d.missing.mcp_servers||[]).map(m=>({label:m.words||('MCP server "'+m.name+'": added off; set it up in the Store, under Connectors'),
      run:async()=>{IMPORT_PREREQS.mcp.push(m.name)}})),
    ...(d.missing.skills||[]).map(s=>({label:'Skill "'+s.name+'" from '+(s.source||'?'),
      run:async()=>{IMPORT_PREREQS.skills.push(s.name)}})),
  ];
  IMPORT_PREREQS={mcp:[],skills:[]};
  // its own team (appteam.py): a company of its own, and a brain for each person, picked here
  let team=null;
  if(d.team){team=await appTeamPick(d.team);if(!team)return}
  if(d.name_conflict&&!await osConfirm('An app named "'+d.manifest.name+'" already exists','Importing will overwrite it. Continue?',{danger:true,confirmText:'Overwrite'}))return;
  showConsent(d.manifest,missing,async granted=>{
    const rr=await fetch('/api/apps/import/'+d.install_id+'/confirm',{method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({granted,install_mcp:IMPORT_PREREQS.mcp,install_skills:IMPORT_PREREQS.skills,
        ...(team&&team.take?{team:true,brains:team.brains}:{}),
        ...(opts.into?{name:opts.into}:{}),...(opts.merge?{merge:true,version:opts.version||''}:{})})});
    const dd=await rr.json();
    toast(rr.ok?((opts.into?'updated ':'installed ')+(opts.into||d.manifest.name)):(dd.error||'install failed'));
    if(rr.ok)((dd.installed||{}).signin||[]).forEach(appMcpSignin);
    // what it still waits on here is said once, with the door to App Studio's list (26f-studio-deps.js)
    if(rr.ok&&(dd.pending||[]).length&&typeof studioDepsToast==='function')studioDepsToast(dd.id,opts.into||d.manifest.name,dd.pending);
    if(rr.ok&&onInstalled)try{await onInstalled(dd)}catch(e){}
    refreshApp('store');refreshApp('permissions');
  },{status:d.signature_status,note:d.signature_note,security:d.security,
     drift:d.security_drift,pin:d.pin_status,pinNote:d.pin_note,
     author:d.author_kind,authorNote:d.author_note,registry:opts.registry});
}
let IMPORT_PREREQS={mcp:[],skills:[]};
/* An app that brings its own team: who they are, the company they land in (named for the app,
   apart from yours), and a brain for each from the ones this machine has (/api/brains). Resolves
   to {take, brains} or null when the person cancels the whole import. Text nodes only. */
async function appTeamPick(t){
  let brains=[];try{brains=(await apiJSON('/api/brains')).brains||[]}catch(e){}
  const opts=[['','This machine’s brain']];
  brains.filter(b=>b.available).forEach(b=>(b.models||[]).forEach(m=>{
    opts.push([b.kind==='provider'?m.id:(b.id+'/'+(m.id||'default')),b.name+' · '+(m.name||m.id||'its own model')])}));
  return new Promise(done=>{
    const scrim=document.createElement('div');scrim.className='dlg-scrim apt-scrim';
    const box=document.createElement('div');box.className='apt';box.setAttribute('role','dialog');box.setAttribute('aria-modal','true');
    const h=document.createElement('h3');h.textContent='It brings its own team';
    const p=document.createElement('p');p.className='mut';
    p.textContent=`${t.people.length} ${t.people.length===1?'person':'people'} in ${t.departments} department${t.departments===1?'':'s'}. They join as a company of their own, “${t.company.name}”, apart from yours, and work for this app. Pick a brain for each.`;
    box.append(h,p);
    const list=document.createElement('div');list.className='apt-list';const sels={};
    t.people.forEach(x=>{const row=document.createElement('label');row.className='apt-row';
      const who=document.createElement('span');who.className='apt-who';
      const b=document.createElement('b');b.textContent=x.name;const sm=document.createElement('small');sm.textContent=(x.title||'')+(x.department?' · '+x.department:'');
      who.append(b,sm);
      const sel=document.createElement('select');sel.setAttribute('aria-label','Brain for '+x.name);
      opts.forEach(([v,l])=>{const o=document.createElement('option');o.value=v;o.textContent=l;sel.appendChild(o)});
      sels[x.name]=sel;row.append(who,sel);list.appendChild(row)});
    box.appendChild(list);
    (t.notes||[]).forEach(n=>{const q=document.createElement('p');q.className='mut apt-note';q.textContent=n;box.appendChild(q)});
    const acts=document.createElement('div');acts.className='apt-acts';
    const close=v=>{scrim.remove();done(v)};
    const cancel=document.createElement('button');cancel.className='endbtn';cancel.textContent='Cancel';cancel.onclick=()=>close(null);
    const skip=document.createElement('button');skip.className='endbtn';skip.textContent='The app only';skip.onclick=()=>close({take:false,brains:{}});
    const take=document.createElement('button');take.className='pact';take.textContent='Bring the team';
    if(t.fits===false){take.disabled=true;take.title='This team can’t come here: see the note above'}
    take.onclick=()=>{const m={};Object.keys(sels).forEach(k=>{if(sels[k].value)m[k]=sels[k].value});close({take:true,brains:m})};
    acts.append(cancel,skip,take);box.appendChild(acts);
    scrim.appendChild(box);document.body.appendChild(scrim);take.focus();
  });
}
/* A sign-in server that came with an app (appmcp.plan): one toast, and the tap opens the
   vendor's sign-in page. The tap is the gesture a new window needs, and the person's yes. */
function appMcpSignin(name){
  toast('Sign in to '+name+' so the app can use it',{label:'Sign in',go:()=>mcpSignIn(name)});
}

