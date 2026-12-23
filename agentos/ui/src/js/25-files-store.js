/* ================= file manager app ================= */
async function renderFiles(body,w){
  w.path=w.path||'';w.place=w.place||'';
  const FCOLORS={html:'#38BDF8',htm:'#38BDF8',md:'#a5b4fc',txt:'#8a94a6',json:'#fbbf24',csv:'#4ade80',
    log:'#8a94a6',pdf:'#f87171',sh:'#94a3b8',py:'#60a5fa'};
  const IMG_EXT=new Set(['png','jpg','jpeg','gif','webp','svg']);
  const icon=e=>{
    const s='width:17px;height:17px;display:block';
    if(e.dir)return `<svg viewBox="0 0 24 24" style="${s}"><path d="M3.5 7c0-.9.7-1.6 1.5-1.6h4.2l2 2.4h7.8c.8 0 1.5.7 1.5 1.6v8c0 .9-.7 1.6-1.5 1.6H5c-.8 0-1.5-.7-1.5-1.6Z" fill="#5EA3F7"/></svg>`;
    if(IMG_EXT.has(e.ext))return `<svg viewBox="0 0 24 24" fill="none" stroke="#2DD4BF" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" style="${s}"><rect x="4" y="5" width="16" height="14" rx="2"/><circle cx="9" cy="10" r="1.5"/><path d="M4.4 16.4l4.3-3.8 3.4 2.9 3-2.5 4.5 3.6"/></svg>`;
    const c=FCOLORS[e.ext]||'#8a94a6';
    return `<svg viewBox="0 0 24 24" fill="none" stroke="${c}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" style="${s}"><path d="M6.5 4h7l4 4v12h-11Z"/><path d="M13.5 4v4h4"/></svg>`;
  };
  const fmt=n=>n<1024?n+' B':n<1e6?(n/1024).toFixed(0)+' KB':(n/1e6).toFixed(1)+' MB';
  const q='/api/files?path='+encodeURIComponent(w.path)+(w.place?'&root='+encodeURIComponent(w.place):'');
  let d;try{
    const r=await fetch(q);d=await r.json();
    /* a share that was removed while this window was open: back to the workspace */
    if(!r.ok&&w.place){w.place='';w.path='';return renderFiles(body,w)}
  }catch(e){body.innerHTML='<p class="mut" style="padding:16px">could not read files</p>';return}
  w.path=d.path;
  /* Shared folders (Users → Shared folders) are places of their own, beside the
     workspace. A select and not tabs: it stays one control on a phone however many
     folders are shared. */
  const places=d.places||[];
  const here=places.find(p=>p.root===w.place)||{label:'Workspace',mode:'rw'};
  const picker=places.length>1?`<select class="f-place" title="Shared folders">${places.map(p=>
    `<option value="${esc(p.root)}"${p.root===w.place?' selected':''}>${esc(p.label)}</option>`).join('')}</select>`:'';
  const crumbs=[`<span class="fcrumb" data-p="">${esc(w.place?here.label:'workspace')}</span>`];
  let acc='';d.path.split('/').filter(Boolean).forEach(seg=>{acc=acc?acc+'/'+seg:seg;crumbs.push('<span class="fsep">/</span><span class="fcrumb" data-p="'+esc(acc)+'">'+esc(seg)+'</span>')});
  body.innerHTML=`<div class="apptop">
      ${picker}
      ${w.path?'<button class="endbtn f-up">Up</button>':''}
      <div style="flex:1;font-size:var(--fs-sm)" class="f-crumbs">${crumbs.join('')}${here.mode==='ro'?'<span class="dim"> · read only</span>':''}</div>
      <span class="psearch" style="flex:0 0 220px">${SVG_SEARCH}<input class="f-search" placeholder="Search by meaning…" autocomplete="off"></span>
      <button class="endbtn" onclick="refreshApp('files')">⟳</button>
    </div>
    <div class="f-list" style="flex:1;overflow-y:auto;padding:6px 8px;user-select:text">
      ${d.error?`<p class="mut" style="padding:14px">${esc(d.error)}</p>`:''}
      ${d.entries.length?d.entries.map(e=>`<div class="fitem" data-rel="${esc(e.rel)}" data-full="${esc(e.full||'')}" data-dir="${e.dir?1:0}" data-ext="${esc(e.ext)}">
        <span class="fi">${icon(e)}</span><span class="fn">${esc(e.name)}</span>
        <span class="fmeta">${e.dir?'':fmt(e.size)+' · '+new Date(e.mtime*1000).toLocaleDateString()}</span>
      </div>`).join(''):'<p class="mut" style="padding:14px">empty folder</p>'}
    </div>`;
  // scoped lookups — Files is multi-instance, so no bare $('#…') in here
  body.querySelector('.f-crumbs').querySelectorAll('.fcrumb').forEach(c=>c.onclick=()=>{w.path=c.dataset.p;renderFiles(body,w)});
  const up=body.querySelector('.f-up');if(up)up.onclick=()=>{w.path=w.path.split('/').slice(0,-1).join('/');renderFiles(body,w)};
  const pick=body.querySelector('.f-place');if(pick)pick.onchange=()=>{w.place=pick.value;w.path='';renderFiles(body,w)};
  const wire=()=>body.querySelectorAll('.fitem').forEach(it=>it.onclick=()=>{
    const rel=it.dataset.rel;
    if(it.dataset.dir==='1'){w.path=rel;renderFiles(body,w)}
    /* a shared folder's file goes by its full path, through the same door as a
       chat's file chip (shown here on a phone, opened on the host at the machine) */
    else if(w.place&&it.dataset.full)fileOpen(it.dataset.full,it.dataset.ext);
    else openFile(rel,it.dataset.ext);
  });
  wire();
  // semantic search: meaning-ranked over the workspace + docs, substring fallback server-side
  const si=body.querySelector('.f-search');let st;
  si.oninput=()=>{
    clearTimeout(st);
    const q=si.value.trim();
    const list=body.querySelector('.f-list');
    if(!q){renderFiles(body,w);return}
    st=setTimeout(async()=>{
      list.innerHTML='<p class="mut" style="padding:14px">searching…</p>';
      let d2;try{d2=await (await fetch('/api/search?q='+encodeURIComponent(q))).json()}catch(e){d2={results:[]}}
      const res=d2.results||[];
      list.innerHTML=res.length?res.map(r=>`<div class="fitem fhit" data-path="${esc(r.path)}">
          <span class="fi">${icon({ext:(r.path.split('.').pop()||'').toLowerCase()})}</span>
          <span class="fn">${esc(r.path.split('/').pop())}<div class="fsnip">${esc(r.snippet)}</div></span>
          <span class="fmeta">${r.kind}</span>
        </div>`).join(''):'<p class="mut" style="padding:14px">nothing matched — the index may still be warming up</p>';
      list.querySelectorAll('.fhit').forEach(h=>h.onclick=()=>openHost({path:h.dataset.path}));
    },300);
  };
}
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
    const v=await osPrompt(w.n,{message:(w.d?w.d+' — ':'')+(w.req?'required — leave empty to fill later in the MCP app':'optional')});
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
    ...(d.missing.mcp_servers||[]).map(m=>({label:m.words||('MCP server "'+m.name+'": added off; set it up in MCP Servers'),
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

