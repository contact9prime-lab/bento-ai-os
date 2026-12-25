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
async function installSkillFrom(src,label){
  toast('installing '+label+'…');
  const r=await fetch('/api/skills/install',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({source:src})});
  const d=await r.json();toast(d.ok?`installed ${d.count} skill(s) from ${label}`:d.error);
  refreshApp('skills');refreshApp('store');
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
        manager. Nothing is downloaded by Bento, and you see the command first.</p>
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
