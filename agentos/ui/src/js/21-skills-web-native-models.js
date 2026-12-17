/* ================= skills app ================= */
/* Curated open-source skills — every entry is MIT or Apache-2.0 licensed.
   src is either a git repo (pack — installs every SKILL.md) or a raw SKILL.md URL (single skill). */
const SK_RAW='https://raw.githubusercontent.com/anthropics/skills/main/skills/';
const SKILLS_CATALOG=[
  {k:'superpowers',n:'Superpowers (pack)',d:'TDD, systematic debugging, brainstorming, planning, code review — battle-tested engineering skills',lic:'MIT',src:'https://github.com/obra/superpowers.git'},
  {k:'react-best-practices',n:'React Best Practices',d:'Vercel’s official React & Next.js performance rules',lic:'MIT',src:'https://raw.githubusercontent.com/vercel-labs/agent-skills/main/skills/react-best-practices/SKILL.md'},
  {k:'skill-creator',n:'Skill Creator',d:'Teaches the agent to write new high-quality skills',lic:'Apache-2.0',src:SK_RAW+'skill-creator/SKILL.md'},
  {k:'mcp-builder',n:'MCP Builder',d:'Build new MCP servers (Python/Node) the right way',lic:'Apache-2.0',src:SK_RAW+'mcp-builder/SKILL.md'},
  {k:'webapp-testing',n:'Webapp Testing',d:'Test local web apps with Playwright: screenshots, logs, flows',lic:'Apache-2.0',src:SK_RAW+'webapp-testing/SKILL.md'},
  {k:'frontend-design',n:'Frontend Design',d:'Production-grade, distinctive web interfaces',lic:'Apache-2.0',src:SK_RAW+'frontend-design/SKILL.md'},
  {k:'canvas-design',n:'Canvas Design',d:'Visual art, posters & static designs on HTML canvas',lic:'Apache-2.0',src:SK_RAW+'canvas-design/SKILL.md'},
  {k:'algorithmic-art',n:'Algorithmic Art',d:'Generative art: flow fields, particles, fractals',lic:'Apache-2.0',src:SK_RAW+'algorithmic-art/SKILL.md'},
  {k:'brand-guidelines',n:'Brand Guidelines',d:'Apply consistent brand styling to everything produced',lic:'Apache-2.0',src:SK_RAW+'brand-guidelines/SKILL.md'},
  {k:'theme-factory',n:'Theme Factory',d:'Ready-made visual themes for slides, docs & pages',lic:'Apache-2.0',src:SK_RAW+'theme-factory/SKILL.md'},
  {k:'internal-comms',n:'Internal Comms',d:'Status reports, newsletters & FAQs that inform fast',lic:'Apache-2.0',src:SK_RAW+'internal-comms/SKILL.md'},
];
function skillsCatalogHTML(installed){
  const have=e=>installed.some(x=>(x.source||'')===e.src);
  return `<div data-fgroup><div class="sect">Catalog — open-source skills (MIT / Apache-2.0), one click to install</div>
    <div class="cat">${SKILLS_CATALOG.map(e=>`
      <button class="catcard${have(e)?' inst':''}" data-f="${esc(e.n+' '+e.d)}" onclick="installSkillFrom('${jsq(e.src)}','${jsq(e.n)}')">
        <span class="cn">${esc(e.n)}</span><span class="cd">${esc(e.d)}</span>
        <span class="ck" style="color:var(--ok)">${e.lic}</span>
      </button>`).join('')}
    </div></div>`;
}
async function installSkillFrom(src,label){
  toast('installing '+label+'…');
  const r=await fetch('/api/skills/install',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({source:src})});
  const d=await r.json();toast(d.ok?`installed ${d.count} skill(s) from ${label}`:d.error);
  refreshApp('skills');refreshApp('store');
}
async function renderSkills(body){
  const r=await fetch('/api/skills');const d=await r.json();
  const items=d.skills.map(s=>`<div class="item" data-f="${esc(s.name+' '+(s.description||''))}">
      <div class="grow"><b>${esc(s.name)}</b><div class="sub">${esc(s.description||'')}</div></div>
      <button title="edit" onclick="editSkill('${jsq(s.id)}')">✎</button>
      <button onclick="delSkill('${jsq(s.id)}')">✕</button></div>`).join('');
  const pb=panelShell(body,{
    title:'Skills',
    sub:`${d.skills.length} installed — procedures the agent loads when relevant`,
    search:{id:'sk-q',placeholder:'Search skills & catalog…'},
  });
  pb.innerHTML=`
    <div data-fgroup><div class="sect">Installed</div>
    ${items||emptyBox('No skills yet','A skill is a reusable procedure the agent can pull in when relevant — house rules, runbooks, how-tos. The agent sees the list and loads one with <code>use_skill</code>.','','skills','Write a starter skill from how I like to work.')}
    </div>
    ${skillsCatalogHTML(d.skills)}
    <div data-fgroup>
    <div class="sect" data-f="install from git or url">Install from git or URL</div>
    <div class="row">
      <input id="sk-src" placeholder="https://github.com/user/repo.git  ·  or a raw .md URL">
      <button class="pact" style="flex:0 0 90px" onclick="installSkill()">Install</button>
    </div>
    <p class="mut" style="margin:8px 0 0">Git repos are scanned for <code>SKILL.md</code> files (falling back to all <code>*.md</code>); YAML frontmatter or the first heading names the skill.</p>
    </div>
    <div data-fgroup>
    <div class="sect" data-f="write a skill">Write a skill</div>
    <input id="sk-name" placeholder="name, e.g. deploy-checklist">
    <input id="sk-desc" placeholder="one-line description (the agent reads this to decide relevance)" style="margin-top:8px">
    <textarea id="sk-content" rows="7" placeholder="The procedure, in markdown…" style="margin-top:8px"></textarea>
    <button class="save" onclick="saveSkill()">Save skill</button>
    </div>`;
}
async function saveSkill(){
  const name=$('#sk-name').value.trim(),desc=$('#sk-desc').value.trim(),content=$('#sk-content').value;
  if(!name||!content.trim())return toast('name and content required');
  await fetch('/api/skills',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({name,description:desc,content})});
  toast('skill saved');refreshApp('skills');
}
async function editSkill(id){
  const r=await fetch('/api/skills');const d=await r.json();
  const s=d.skills.find(x=>x.id===id);if(!s)return;
  $('#sk-name').value=s.name;$('#sk-desc').value=s.description||'';$('#sk-content').value=s.content||'';
  $('#sk-content').focus();
}
async function delSkill(id){await fetch('/api/skills/'+id,{method:'DELETE'});refreshApp('skills')}
async function installSkill(){
  const src=$('#sk-src').value.trim();if(!src)return toast('enter a git or raw URL');
  toast('⏳ installing…');
  const r=await fetch('/api/skills/install',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({source:src})});
  const d=await r.json();toast(d.ok?`installed ${d.count} skill(s)`:d.error);
  refreshApp('skills');
}

/* ================= web launcher (opens in the HOST browser) ================= */
async function openHost(opts){
  try{
    const r=await fetch('/api/open',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(opts)});
    const d=await r.json();
    if(d.ok)toast('↗ opened in your browser'); else toast('open failed: '+(d.error||''));
  }catch(e){toast('open failed')}
}
function openInBrowser(url){openHost({url})}
/* The system-browser launcher: what Web was before the shared browser, and what it
   falls back to on a machine with no Chromium (renderBrowser in 04f-streams.js says why). */
function renderWebLauncher(body,w,why){
  const links=[['DuckDuckGo','https://duckduckgo.com'],['Hacker News','https://news.ycombinator.com'],
    ['GitHub','https://github.com'],['Finance','https://finance.yahoo.com'],['Google','https://google.com']];
  body.innerHTML=`<div class="pad" style="display:flex;flex-direction:column;gap:14px">
    <div style="text-align:center;padding-top:6px">
      <div style="font-size:15px;font-weight:700">Web</div>
      <p class="mut" style="margin-top:4px">Opens pages in your real system browser (Chrome/Firefox): full sites, logins, extensions.</p>
      ${why?`<p class="mut" style="margin-top:6px">The shared browser, which your agent can use with you, is not available here. ${esc(why)}</p>`:''}
    </div>
    ${why?'<div class="ownb-box ownb-web"><span class="mut">…</span></div>':''}
    <div class="apptop" style="border:none;padding:0">
      <input id="wb-url" placeholder="Search or type a URL, then Enter…" style="flex:1">
      <button class="save" style="margin:0;flex:0 0 90px" id="wb-go">Open ↗</button>
    </div>
    <label>Quick links</label>
    <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:8px">
      ${links.map(([n,u])=>`<button class="catcard" data-u="${esc(u)}"><span class="cn">${esc(n)}</span><span class="cd">${esc(u.replace(/^https?:\/\//,''))}</span></button>`).join('')}
    </div>
  </div>`;
  if(why)ownbLoad().then(ownbPaintAll);   // Bento can fetch a browser of its own (04i-ownbrowser.js)
  const norm=u=>{u=u.trim();if(!u)return'';
    if(/^https?:\/\//i.test(u))return u;
    if(/^[\w-]+(\.[\w-]+)+(\/|$|:)/.test(u))return'https://'+u;
    return'https://duckduckgo.com/?q='+encodeURIComponent(u);};
  const go=()=>{const u=norm($('#wb-url').value);if(u)openHost({url:u})};
  $('#wb-go').onclick=go;
  $('#wb-url').addEventListener('keydown',e=>{if(e.key==='Enter')go()});
  body.querySelectorAll('.catcard').forEach(b=>b.onclick=()=>openHost({url:b.dataset.u}));
  if(w._pending){openHost({url:w._pending});w._pending=null}
}

/* ================= native applications launcher ================= */
async function renderNativeApps(body,w){
  const st=await appStreamStatus();
  body.innerHTML=`<div class="apptop">
      <input id="na-q" placeholder="Search installed apps…" style="flex:1">
      ${st.ok&&!nativeRunsElsewhere()?`<label class="na-inwin" title="Draw the app inside a Bento window that your agent can use with you"><input type="checkbox" id="na-inwin" ${NATIVE_IN_WINDOW?'checked':''}> In a window</label>`
        :!st.ok&&st.why?`<span class="mut na-inwin" title="${esc(st.why)}">In a window: not set up ⓘ</span>`:''}
      <button class="endbtn" id="na-get">＋ Get apps…</button>
      <span class="mut" id="na-n"></span></div>
    <div id="na-store" style="display:none"></div>
    <div id="na-grid" style="flex:1;overflow-y:auto;padding:12px;display:grid;grid-template-columns:repeat(auto-fill,minmax(96px,1fr));gap:6px;align-content:start"></div>`;
  let apps=[];try{apps=(await (await fetch('/api/native/apps')).json()).apps||[]}catch(e){}
  const grid=$('#na-grid');
  const draw=q=>{
    const list=apps.filter(a=>!q||a.name.toLowerCase().includes(q)||(a.comment||'').toLowerCase().includes(q));
    $('#na-n').textContent=list.length+' apps';
    grid.innerHTML=list.map(a=>`<button class="naicon" data-id="${esc(a.id)}" title="${esc(a.comment||a.name)}">
      ${a.has_icon?`<img src="/api/native/icon/${encodeURIComponent(a.id)}" loading="lazy">`:`<span class="nafallback">${esc(a.name[0]||'?')}</span>`}
      <span class="nalbl">${esc(a.name)}</span></button>`).join('')||'<p class="mut">no apps found</p>';
    grid.querySelectorAll('.naicon').forEach(b=>b.onclick=()=>launchNative(b.dataset.id,b.title));
  };
  draw('');
  $('#na-q').addEventListener('input',e=>draw(e.target.value.trim().toLowerCase()));
  $('#na-get').onclick=()=>naStore();
  const iw=$('#na-inwin');if(iw)iw.onchange=()=>{NATIVE_IN_WINDOW=iw.checked};
}
var NATIVE_IN_WINDOW=false;

/* ---- getting a NEW app ----------------------------------------------------
   A desktop you cannot install software on is a demo. This asks the machine's
   own package manager (appstream / flatpak / apt) — AgentOS ships and mirrors
   nothing — and shows exactly which command will run before it runs. */
async function naStore(open){
  const box=$('#na-store');if(!box)return;
  const showing=box.style.display!=='none';
  if(open===undefined&&showing){box.style.display='none';return}
  box.style.display='';
  box.innerHTML=`<div class="provbox" style="margin:12px 12px 0">
      <div class="ptitle">Get applications</div>
      <p class="mut" style="margin-top:6px">Installs with this machine's own package
        manager. Nothing is downloaded by AgentOS, and you see the command first.</p>
      <div class="row" style="margin-top:8px">
        <input id="nas-q" placeholder="e.g. gimp, inkscape, vlc, libreoffice" style="flex:1">
        <button class="pact" style="flex:0 0 90px" id="nas-go">Search</button></div>
      <div id="nas-res" style="margin-top:10px"></div>
      <p class="mut" id="nas-back" style="margin-top:8px"></p>
    </div>`;
  const go=async()=>{
    const q=$('#nas-q').value.trim();
    const res=$('#nas-res');
    if(q.length<2){res.innerHTML='<p class="mut">type at least two characters</p>';return}
    res.innerHTML='<p class="mut">searching the catalogue…</p>';
    let d={};
    try{d=await (await fetch('/api/native/store?q='+encodeURIComponent(q))).json()}
    catch(e){res.innerHTML='<p class="mut">search failed</p>';return}
    const b=d.backends||{};
    $('#nas-back').textContent='available here: '+
      (['appstream','flatpak','apt','dnf','pacman'].filter(k=>b[k]).join(', ')||'no package manager');
    const rows=d.results||[];
    if(!rows.length){res.innerHTML=`<p class="mut">${esc(d.message||'nothing matched')}</p>`;return}
    res.innerHTML=rows.map(r=>`<div class="item">
        <div class="grow"><b>${esc(r.name)}</b>
          <span class="mut" style="font-size:11px">· ${esc(r.backend)}${r.installed?' · installed':''}</span>
          <div class="sub">${esc((r.summary||'').slice(0,140))}</div></div>
        ${r.installed
          ? `<button class="endbtn" data-act="remove" data-id="${esc(r.id)}" data-b="${esc(r.backend)}">Remove</button>`
          : `<button class="pact" style="flex:0 0 84px" data-act="install" data-id="${esc(r.id)}" data-b="${esc(r.backend)}">Install</button>`}
      </div>`).join('');
    res.querySelectorAll('[data-act]').forEach(btn=>btn.onclick=()=>naStoreAct(btn,go));
  };
  $('#nas-go').onclick=go;
  $('#nas-q').addEventListener('keydown',e=>{if(e.key==='Enter')go()});
  $('#nas-q').focus();
}
async function naStoreAct(btn,refresh){
  const act=btn.dataset.act, id=btn.dataset.id, backend=btn.dataset.b;
  const verb=act==='install'?'Install':'Remove';
  // flatpak --user needs no password; everything else changes the whole machine,
  // so say so before asking for it.
  const note=backend==='flatpak'
    ? 'Installs into your home directory only — no password needed.'
    : 'This changes software for every user on the machine, so it needs administrator access.';
  if(!await osConfirm(`${verb} ${id}?`,note,{confirmText:verb,danger:act==='remove'}))return;
  btn.disabled=true;btn.textContent=act==='install'?'installing…':'removing…';
  let d={};
  try{
    d=await (await fetch('/api/native/store',{method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({action:act,id,backend})})).json();
  }catch(e){d={ok:false,message:String(e)}}
  btn.disabled=false;btn.textContent=verb;
  if(d.ok){toast('✓ '+(d.message||id));refreshApp('apps');if(refresh)refresh();return}
  if(d.needs_terminal&&d.command){
    // No silent failure and no dead end: hand over the exact line.
    await osConfirm('Administrator access needed',
      (d.message||'')+'\n\n'+d.command,{confirmText:'Copy command'});
    try{await navigator.clipboard.writeText(d.command);toast('command copied')}catch(e){}
    return;
  }
  toast(d.message||'could not '+act);
}
/* Launching a host app is not instant — in session mode the server waits for the
   window to actually map before answering, because "launched" used to be true
   while nothing was on screen. So say "starting…" up front, and replace it with
   the truth when the answer comes.

   And when the browser is somewhere else, say WHERE it opened. A native app is a
   window the compositor draws on the host's physical display; it is not part of
   this page and never travels over HTTP. From a phone, launching one used to
   look broken — a taskbar entry and no app — when in fact it had started
   perfectly well, in another room. */
function remoteClient(){return typeof PLATFORM!=='undefined'&&!!PLATFORM.remote_client}
function hostName(){return (typeof PLATFORM!=='undefined'&&PLATFORM.hostname)||'the host'}
function nativeRunsElsewhere(){return remoteClient()&&PLATFORM.mode!=='hosted'}

async function launchNative(id,name){
  const label=name||id;
  // From another room a native window is pixels nobody here can see: draw the app in a
  // Bento window instead, when this machine can (appstream.py). At the machine it opens
  // on the real screen, as it always did; "In a window" in the launcher asks for it there.
  if(nativeRunsElsewhere()||NATIVE_IN_WINDOW){
    const st=await appStreamStatus();
    if(st.ok)return openAppWindow(id,label);
  }
  toast('↗ starting '+label+'…');
  // The launch now WAITS for the window to map instead of returning instantly and
  // lying, so a heavy app leaves a real gap. Mark the tile as busy for that gap —
  // an app that takes four seconds should look like it is coming, not like the
  // click missed.
  const tiles=[...document.querySelectorAll(`[data-nat="${CSS.escape(id)}"]`)];
  tiles.forEach(t=>t.classList.add('launching'));
  try{
    const r=await fetch('/api/native/launch',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id})});
    const d=await r.json();
    if(d.ok){
      if(typeof updateNativeWindows==='function')updateNativeWindows();
      if(nativeRunsElsewhere())hostAppOpenedCard(label);
      else toast('✓ '+label);
    }else{
      // a failure here means the app never opened a window — that is worth more
      // than a toast the user cannot read twice
      osAlert(label+' did not start', String(d.message||'No window appeared.'));
    }
    return d;
  }catch(e){toast(label+': '+e.message)}
  finally{tiles.forEach(t=>t.classList.remove('launching'))}
}
/* The card a remote client gets instead of a lie. */
function hostAppOpenedCard(label){
  if(typeof omniCard!=='function')return toast(label+' opened on '+hostName());
  const c=omniCard(label+' — opened on '+hostName());
  c.feed.innerHTML=`<p style="margin:0 0 8px;line-height:1.55">
    It is running on that machine's screen. Native apps are drawn by the
    compositor on the host display — they are not part of this page, so they
    cannot appear here.</p>
    <button class="pact hs-open">View the host screen</button>`;
  // acting on the card dismisses it: on a phone the cards sit above the windows,
  // so leaving it up would cover the very screen it just offered to show
  c.feed.querySelector('.hs-open').onclick=()=>{c.close();openApp('hostscreen')};
}

/* ================= model manager ================= */
const MODEL_SUGGEST=['llama3.2','qwen2.5:7b','qwen2.5:14b','gemma2:9b','phi3.5','mistral','llava','nomic-embed-text'];
/* curated local-model catalog — the "extensions" of the model world */
const MODEL_CATALOG=[
  {n:'qwen2.5:14b',d:'Strong tool-calling all-rounder — the best local choice for app builds',s:'9 GB'},
  {n:'qwen2.5:7b',d:'Fast tool-capable daily driver',s:'4.7 GB'},
  {n:'qwen2.5-coder:14b',d:'Code generation specialist — great for App Studio',s:'9 GB'},
  {n:'llama3.1:8b',d:'Solid general model with tool support',s:'4.9 GB'},
  {n:'llama3.2',d:'Light and quick for simple chat',s:'2 GB'},
  {n:'deepseek-r1:14b',d:'Reasoning / chain-of-thought specialist',s:'9 GB'},
  {n:'phi4',d:'Compact Microsoft reasoning model',s:'9.1 GB'},
  {n:'mistral',d:'Classic fast 7B',s:'4.1 GB'},
  {n:'gemma2:9b',d:'Good chat quality (weak at tool calls — avoid for builds)',s:'5.4 GB'},
  {n:'llava',d:'Vision — understands screenshots and images',s:'4.7 GB'},
  {n:'qwen2.5:32b',d:'Highest local quality if you have 20+ GB VRAM',s:'20 GB'},
  {n:'nomic-embed-text',d:'Embeddings for search and memory indexing',s:'274 MB'},
];
async function renderModels(body){
  const [d,d2]=await Promise.all([
    fetch('/api/models/manage').then(r=>r.json()),
    fetch('/api/models').then(r=>r.json()).catch(()=>({models:[],default:''}))]);
  const fmtB=n=>n>=1e9?(n/1e9).toFixed(1)+' GB':(n/1e6).toFixed(0)+' MB';
  const running=new Set((d.running||[]).map(m=>m.name));
  const installed=new Set((d.models||[]).map(m=>m.name));
  const gpu=(d.gpu||[]).map(g=>`<div class="stat"><div class="lbl">${esc(g.name)}</div>
    <div class="val">${(g.mem_used_mb/1024).toFixed(1)}<small> / ${(g.mem_total_mb/1024).toFixed(0)} GB · ${g.util}%</small></div>
    <div class="bar"><i style="width:${100*g.mem_used_mb/g.mem_total_mb}%" class="${g.mem_used_mb/g.mem_total_mb>.85?'hot':''}"></i></div></div>`).join('');
  const all=d2.models||[],dft=d2.default||'';
  const provBadge=p=>p==='ollama'?'<span class="badge">local</span>':`<span class="badge" style="color:var(--acc2)">${esc(p)}</span>`;
  // "Set default" was the wrong word for the only control that does anything:
  // there is no per-chat override for it to be the default OF — this model IS
  // what answers. It read as a preference you could skip, so people changed a
  // provider's model list and wondered why nothing happened. Now the whole row
  // is the control and it says what it does.
  const configured=all.map(m=>`<div class="item${m.id===dft?' on':''}" data-f="${esc(m.id+' '+m.provider)}"
      style="cursor:pointer" ${doAttrs('modelSetDefault',m.id)}
      title="${m.id===dft?'This is what answers every turn':'Answer with '+esc(m.id)}">
      <div class="grow"><b>${esc(m.name)}</b> ${provBadge(m.provider)} ${m.id===dft?'<span class="badge ok">✓ answering</span>':''}
        <div class="sub">${esc(m.id)}</div></div>
      ${m.id===dft?'':`<button class="endbtn" style="border-color:var(--line);color:var(--dim)">Use this</button>`}
    </div>`).join('');
  const pb=panelShell(body,{
    title:'Model Manager',
    sub:`${all.length} configured · ${(d.models||[]).length} local · ${(d.running||[]).length} loaded`,
    search:{id:'mdl-q',placeholder:'Search models & catalog…'},
  });
  // Engines are the other thing that can answer a turn, so they belong in the
  // Model Manager next to the models — same list the chat picker builds from.
  // An engine that is enabled but unreachable says why instead of looking ready.
  const engines=(d2.engines||[]);
  const fwd=d2.engine&&d2.engine!=='aria'?d2.engine:'';
  const engineList=engines.map(e=>`<div class="item" data-f="${esc(e.id+' '+e.name+' engine executor')}">
      <div class="grow"><b>${esc(e.name)}</b>
        ${e.available?'<span class="badge" style="color:var(--acc2)">engine</span>'
                     :'<span class="badge" style="color:var(--err)">unavailable</span>'}
        ${fwd===e.id?'<span class="badge ok">✓ this machine forwards to it</span>':''}
        <div class="sub">${esc(e.available?(e.envelope||e.detail||'ready'):e.reason)}</div></div>
      <button class="endbtn" style="border-color:var(--line);color:var(--dim)"
        onclick="openApp('settings');SETTAB='executors';localStorage.setItem('settab','executors')">Configure</button>
    </div>`).join('');

  pb.innerHTML=`
    ${gpu?`<div class="sect">GPU</div><div class="tmgrid" style="grid-template-columns:1fr">${gpu}</div>`:'<p class="mut">No NVIDIA GPU detected (models run on CPU).</p>'}
    <div data-fgroup><div class="sect">Engines — other agents on this machine that can answer instead of a model</div>
    ${engineList||emptyBox('No engines enabled','Turn one on in Settings → Executors to hand work to another agent already installed here.','','settings')}</div>
    <div data-fgroup><div class="sect">Configured models — chat, builds and scheduled tasks use the default</div>
    ${configured||emptyBox('No models configured','Start Ollama for local models, or add a cloud API key in Settings.','','models','Help me set up a model that fits this machine.')}
    <p class="mut" style="margin:6px 0 0">Cloud providers (Anthropic, OpenAI, OpenRouter…) appear here once their API key is set in <a href="#" onclick="openApp('settings');return false" style="color:var(--acc2)">Settings</a>. Tool-capable models (qwen, claude, gpt) make builds far more reliable.</p></div>
    <div data-fgroup><div class="sect">Local models on disk (Ollama)</div>
    <div id="mdl-list">${(d.models||[]).map(m=>`<div class="item" data-f="${esc(m.name+' '+(m.family||'')+' '+(m.params||''))}">
      <div class="grow"><b>${esc(m.name)}</b> ${running.has(m.name)?'<span class="badge ok">● loaded</span>':''}
        <div class="sub">${fmtB(m.size)}${m.params?' · '+esc(m.params):''}${m.family?' · '+esc(m.family):''}</div></div>
      <button ${doAttrs('modelDelete',m.name)} title="delete">✕</button></div>`).join('')||emptyBox('No local models yet','Pull one from the catalog below — downloads run in the background and show progress here.')}</div>
    <div id="mdl-prog" class="mut" style="margin:8px 0"></div></div>
    <div data-fgroup><div class="sect">Get more models</div>
    <div class="cat">${MODEL_CATALOG.map(e=>`
      <div class="catcard${installed.has(e.n)?' inst':''}" data-f="${esc(e.n+' '+e.d)}">
        <span class="cn">${esc(e.n)}</span><span class="cd">${esc(e.d)}</span>
        <span class="ck" style="color:var(--dim2)">${esc(e.s)}</span>
        <button class="save" style="margin-top:8px;padding:6px" ${installed.has(e.n)?'disabled':''} onclick="modelPull('${jsq(e.n)}')">${installed.has(e.n)?'✓ Installed':'Pull'}</button>
      </div>`).join('')}</div>
    <div class="row" style="margin-top:8px"><input id="mdl-name" placeholder="any model from ollama.com/library — e.g. qwen3:8b" list="mdl-sug">
      <datalist id="mdl-sug">${MODEL_SUGGEST.map(s=>`<option value="${s}">`).join('')}</datalist>
      <button class="pact" style="flex:0 0 90px" onclick="modelPull()">Pull</button></div>
    <p class="mut" style="margin-top:10px">Downloads run in the background. Pick sizes your GPU can hold — a ~14B model needs roughly 9–10 GB of VRAM.</p></div>`;
  $('#mdl-name').addEventListener('keydown',e=>{if(e.key==='Enter')modelPull()});
}
async function modelSetDefault(id){
  await fetch('/api/config',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({default_model:id})});
  // Update the in-memory cfg too. Every surface reads the model from `cfg`, and
  // waiting for the config broadcast to come back meant the chip still named the
  // old model for a moment — which is exactly what "it didn't change" looks like.
  if(typeof cfg!=='undefined'&&cfg)cfg.default_model=id;
  toast('answering with '+id);
  loadModels();
  if(typeof paintModelChip==='function')paintModelChip();
  if(typeof paintModelPicker==='function')paintModelPicker();
  refreshApp('models');
}
async function modelPull(name){
  name=(name||$('#mdl-name')?.value||'').trim();if(!name)return toast('enter a model name');
  await fetch('/api/models/pull',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name})});
  toast('downloading '+name);
}
async function modelDelete(name){
  if(!await osConfirm('Delete model '+name+'?','',{danger:true,confirmText:'Delete'}))return;
  await fetch('/api/models/'+encodeURIComponent(name),{method:'DELETE'});
  toast('removed '+name);refreshApp('models');loadModels();
}

