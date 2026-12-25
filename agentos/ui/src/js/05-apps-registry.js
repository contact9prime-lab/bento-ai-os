/* ================= apps ================= */
const APPS={
  chat:{id:'chat',title:'Agent Chat',icon:'',w:920,h:620,desc:'Talk to your machine',
    render:renderChat,
    onClose(w){
      if(running){minimizeWin(w);toast('agent is still working — window minimized');return false}
      feed=chatEl=input=sendBtn=null;curBody=null;curThink=null;curText='';
      return true;
    }},
  taskmgr:{id:'taskmgr',title:'Task Manager',icon:'',w:660,h:560,desc:'CPU, memory, processes',
    render:renderTaskMgr},
  terminal:{id:'terminal',title:'Terminal',icon:'',w:860,h:520,desc:'A real shell on this machine',multi:true,
    render:renderTerminal,onClose(w){try{w.ro?.disconnect();w.tws?.close();w.term?.dispose()}catch(e){}return true},
    menus:w=>[['Edit',[
      {label:'Clear the screen',fn:()=>{try{w.term.clear()}catch(e){}}},
      {label:'Copy the selection',fn:()=>{try{navigator.clipboard.writeText(w.term.getSelection()||'')}catch(e){}}},
    ]],['Sessions',[
      {label:'Switch session or start one…',fn:async()=>{const it=await terminalSessionsMenu(w);
        const r=w.el.getBoundingClientRect();showCtxItems({clientX:r.left+40,clientY:r.top+48},it)}},
      {label:'New session',fn:()=>terminalAttach(w,'new')},
      {label:'End this session',fn:async()=>{if(!w._session)return;
        await fetch('/api/terminal/sessions/'+encodeURIComponent(w._session),{method:'DELETE'});toast('Session ended')}},
    ]]]},
  browser:{id:'browser',title:'Web',icon:'',w:1100,h:760,desc:'A real browser you and your agent share; sign-ins stay',render:renderBrowser,
    onClose(w){try{w.sv&&w.sv.destroy();winNeedsYou('browser',false)}catch(e){}return true}},
  appwindow:{id:'appwindow',title:'App',icon:'',w:900,h:620,desc:'A native app on this machine, drawn in a window you and your agent can both use',
    multi:true,hidden:true,render:renderAppWindow,
    onClose(w){try{w.sv&&w.sv.destroy();if(w._sid)fetch('/api/appstreams/'+encodeURIComponent(w._sid),{method:'DELETE'})}catch(e){}return true}},
  files:{id:'files',title:'Files',icon:'',w:720,h:560,desc:'Your workspace files & reports',multi:true,render:renderFiles,
    menus:w=>[['File',[
      {label:'Go to workspace root',fn:()=>{w.path='';renderFiles(w.el.querySelector('.wbody'),w)}},
      {label:'Go up one folder',fn:()=>{w.path=(w.path||'').split('/').slice(0,-1).join('/');renderFiles(w.el.querySelector('.wbody'),w)}},
      {label:'Copy this path',fn:()=>{navigator.clipboard.writeText(w.path||'.').then(()=>toast('path copied'))}},
    ]]]},
  apps:{id:'apps',title:'Applications',icon:'',w:760,h:600,desc:'All your installed desktop apps',render:renderNativeApps},
  hostscreen:{id:'hostscreen',title:'Host Screen',icon:'',w:900,h:620,desc:'See the machine’s real display — native apps included',
    render:renderHostScreen,onClose(){hsStop();return true}},
  remotedesk:{id:'remotedesk',title:'Remote Desktop',icon:'',w:1000,h:700,
    desc:'Use the real screen from here — or from your phone, in a browser',render:renderRemoteDesk},
  control:{id:'control',title:'Quick Settings',icon:'',w:520,h:560,desc:'Sound, brightness, network, battery',render:renderControl},
  syssettings:{id:'syssettings',title:'System Settings',icon:'⚙',w:760,h:640,desc:'Network, bluetooth, displays, sound, power, session',render:renderSysSettings},
  models:{id:'models',title:'Model Manager',icon:'',w:620,h:560,desc:'Manage local AI models & GPU',render:renderModels},
  profile:{id:'profile',title:'Profile',icon:'',w:760,h:640,desc:'Everything the agent knows about you: memory, the knowledge graph and its soul',render:renderProfile,
    onClose(w){profileStopGraph(w);return true}},
  spaces:{id:'spaces',title:'Companies & spaces',icon:'▣',w:880,h:680,desc:'Your companies, their people, and what you work on',render:renderSpaces},
  timeline:{id:'timeline',title:'Timeline',icon:'⌇',w:700,h:620,desc:'What happened — runs, assets, memory, apps',render:renderTimeline},
  gallery:{id:'gallery',title:'Gallery',icon:'◧',w:860,h:640,desc:'Everything the agent made or was handed',render:renderGallery},
  office:{id:'office',title:'Office',icon:'',w:1180,h:720,desc:'Watch your agents at work — a comic office where they get work, walk over to ask each other and huddle',
    render:renderOffice,onClose:officeClose},
  timetravel:{id:'timetravel',title:'Time travel',icon:'',w:1100,h:330,desc:'Rewind what an agent changed, step by step, or fork from a step on another brain',
    render:renderTimeTravel},
  arena:{id:'arena',title:'Arena',icon:'',w:1200,h:760,desc:'The same task to two or four brains at once, side by side, with a live HUD',
    render:renderArena},
  shortcuts:{id:'shortcuts',title:'Shortcuts',icon:'',w:860,h:660,desc:'Every keyboard shortcut, as a Mac, Windows or Linux computer types it',
    render:renderShortcuts},
  drama:{id:'drama',title:'Drama reel',icon:'',w:760,h:720,desc:'Your crew’s latest drama as a 15 second clip or a 4-panel strip',
    render:renderDrama},
  teamchat:{id:'teamchat',title:'Team Chat',icon:'',w:780,h:600,desc:'Write to the people on your linked teams',render:renderTeamChat},
  task:{id:'task',title:'Task',icon:'▸',w:640,h:600,desc:'One running task, on a desktop of its own',multi:true,hidden:true,render:renderTaskWin},
  publish:{id:'publish',title:'Publish to the registry',icon:'⇪',w:860,h:780,desc:'Share an app, an agent, a company, a skill, a soul or a tool on the Bento Registry',hidden:true,render:renderRegPublish},
  stage:{id:'stage',title:'Stage',icon:'▶',w:1180,h:820,desc:'Your answers, shown: maps, charts, numbers and the story in between',render:renderStage},
  brief:{id:'brief',title:'Brief',icon:'▲',w:720,h:680,desc:'What your missions found — as things to act on',render:renderBrief},
  jobs:{id:'jobs',title:'Missions',icon:'◷',w:960,h:720,desc:'What this machine does for you every day, what it did — and, under Build, the flows, agents and runs behind it',render:renderJobs},
  flowrun:{id:'flowrun',title:'Run Inspector',icon:'',w:880,h:680,desc:'A flow run as it happens — graph, control-plane log, every tool call',render:renderFlowRun},
  docs:{id:'docs',title:'Docs',icon:'',w:900,h:640,desc:'The full Bento Box AI manual, right here',render:renderDocs},
  mcp:{id:'mcp',title:'MCP Servers',icon:'',w:680,h:600,desc:'External tools via Model Context Protocol',render:renderMCP},
  telegram:{id:'telegram',title:'Telegram',icon:'',w:560,h:560,desc:'Chat with your machine from anywhere',render:renderTelegram},
  logs:{id:'logs',title:'Logs',icon:'',w:760,h:560,desc:'Everything the system did',
    render:renderLogs},
  skills:{id:'skills',title:'Skills',icon:'',w:700,h:600,desc:'Reusable procedures — install from git or URL',render:renderSkills},
  permissions:{id:'permissions',title:'Permissions',icon:'',w:940,h:680,desc:'What your agents may do and what they did: grants, rules, quarantine and the ledger',render:renderPermissions},
  store:{id:'store',title:'Store',icon:'',w:760,h:620,desc:'Install apps, extensions & skills — or build with AI',render:renderStore},
  studio:{id:'studio',title:'App Studio',icon:'',w:1280,h:780,desc:'Build & edit apps: write the code, or ask the agent to',render:renderStudio},
  themes:{id:'themes',title:'Themes',icon:'',w:720,h:600,desc:'Switch, build & AI-design desktop themes',render:renderThemes},
  personalize:{id:'personalize',title:'Personalize',icon:'',w:620,h:560,desc:'AI wallpapers & gallery',render:renderPersonalize},
  snapshots:{id:'snapshots',title:'Snapshots',icon:'',w:560,h:500,desc:'Restore points — roll the OS back in time',render:renderSnapshots},
  tokens:{id:'tokens',title:'Token Analytics',icon:'',w:640,h:600,desc:'Tokens and money by LLM and account, and daily quotas',render:renderTokens},
  oversight:{id:'oversight',title:'Oversight',icon:'',w:1120,h:740,desc:'What is working, who can reach what, and what needs you',render:renderOversight},
  work:{id:'work',title:'In progress',icon:'',w:1120,h:760,desc:'Something being made: its parts, what it looks like so far, and what happens now',multi:true,hidden:true,render:renderWork},
  goals:{id:'goals',title:'Goals',icon:'',w:1180,h:780,desc:'What you want to reach, the plan, and today\'s step',render:renderGoals},
  projects:{id:'projects',title:'Projects',icon:'',w:1120,h:760,desc:'Apps you build: a GitHub repository, Netlify and Supabase, a team and its missions',render:renderProjects},
  train:{id:'train',title:'Train',icon:'',w:1100,h:720,desc:'Make a small language model of your own: examples, a fine-tune, a check',render:renderTrain},
  mission:{id:'mission',title:'Mission Control',icon:'◎',w:860,h:600,desc:'The whole lifecycle: Train · Test · Operate · Build · Ship · Manage',
    render:renderMission},
  evals:{id:'evals',title:'Evals',icon:'🧪',w:820,h:620,desc:'Behavioural evals — does the agent still behave after a change?',
    render:renderEvals,onClose(w){if(w._onEval)EVAL_LISTENERS.delete(w._onEval);return true}},
  settings:{id:'settings',title:'Settings',icon:'',w:900,h:660,desc:'Providers, voice, autonomy',render:renderSettings},
  devices:{id:'devices',title:'Devices',icon:'',w:900,h:700,desc:'The machines on your network: switches, install and remove Bento',render:renderDevices},
  users:{id:'users',title:'Users',icon:'◱',w:720,h:640,desc:'Who can use this machine — accounts, roles, shared agents & apps',render:renderUsers},
  setup:{id:'setup',title:'Setup',icon:'▲',w:1000,h:680,
    desc:'Set this machine up, or open the arc to see what each step does',
    render:renderSetup,
    // The window and the first-run overlay share one arc, so leaving the window
    // has to hand the arc back — otherwise the next `obShow()` renders into a
    // host that is no longer on screen.
    onClose(w){
      try{w._obRO&&w._obRO.disconnect()}catch(e){}
      if(OB&&OB.host&&OB.host.classList&&OB.host.classList.contains('ob-inwin'))OB.host=null;
      return true;
    }},
  about:{id:'about',title:'About Bento Box AI',icon:'▲',w:520,h:620,desc:'Version, what is new, and system information',render:renderAbout},
};

/* ---- copilot context: one line about what each app is showing RIGHT NOW.
   Sync + cheap by design (globals/DOM only) — it's a hint for the embedded
   agent, which can always call tools for authoritative data. ---- */
const APP_CTX={
  office:()=>officeContext(),
  chat:()=>`the full chat window; current conversation ${currentConv||'(none)'}${RUNNING.size?', a turn is running':''}`,
  files:w=>`browsing "${w.path||'workspace root'}"${document.querySelectorAll('.fitem').length?` (${document.querySelectorAll('.fitem').length} entries visible)`:''}`,
  terminal:()=>'a live shell on this machine (the user may have a command or error on screen)',
  browser:()=>'the web launcher (opens URLs in the host browser)',
  apps:()=>`the installed native applications grid (${(typeof NATIVEAPPS!=='undefined'&&NATIVEAPPS.length)||0} apps)`,
  hostscreen:()=>`a live still of the host machine's physical screen (native app windows are visible here and nowhere else)`,
  remotedesk:()=>'the interactive Remote Desktop — the real screen, clickable, relayed through Bento',
  control:()=>'Quick Settings: volume, brightness, network, battery, DND',
  syssettings:()=>`System Settings, "${(typeof SYS_TABS!=='undefined'&&SYS_TABS[SYS.tab])||'Network'}" tab open`,
  setup:()=>(typeof OB!=='undefined'&&OB.state)
    ?`the setup arc, ${OB.state.done} of ${OB.state.total} steps done, "${
      ((OB.state.steps||[]).find(s=>s.id===OB.open)||{}).title||'?'}" open`
    :'the setup arc',
  users:()=>(typeof USERS!=='undefined'&&(USERS.me||{}).multiuser)
    ?`the account list (${USERS.list.length} accounts, signed in as ${(USERS.me.name||'?')})`
    :'the accounts screen — this machine has one user and has not turned accounts on',
  models:()=>'the local/cloud model manager (Ollama models, GPU/VRAM)',
  profile:()=>`the profile, "${typeof PROFILE_TAB!=='undefined'?PROFILE_TAB:'overview'}" tab: everything the agent knows about the user (memory, knowledge graph, soul)`,
  jobs:()=>`the Missions app, "${typeof JOBS!=='undefined'?(JOB_TAB_NAMES[JOBS.tab]||'Missions'):'Missions'}" tab${
    typeof JOBS!=='undefined'&&JOBS.tab==='run'&&JOBS.view==='studio'&&MSTUDIO.sel?', mission "'+MSTUDIO.sel+'" open':''}`,
  flowrun:()=>`the Run Inspector, watching flow run ${typeof FG!=='undefined'&&FG.run?FG.run.slice(0,8):'(none)'}`,
  docs:()=>'the Bento manual',
  mcp:()=>'MCP server management (connections, tools, env)',
  telegram:()=>'the Telegram bridge (chats, channels, permissions)',
  logs:()=>'the system log viewer',
  taskmgr:()=>{const c=$('#tm-cpu'),m=$('#tm-mem');return `Task Manager${c?` — CPU ${c.textContent}, RAM ${m?m.textContent:'?'}`:''}`},
  skills:()=>'the skills library (reusable procedures)',
  permissions:()=>`the policy console, "${typeof PERM!=='undefined'?PERM.tab:'home'}" page: what each agent may do, what the person said yes to, what was asked or refused, quarantine, the audit ledger`,
  store:()=>'the Store: app templates, MCP discovery, build-with-AI',
  studio:()=>`App Studio${typeof STUDIO!=='undefined'&&STUDIO.sel?`, editing app "${STUDIO.sel}"`:''}${typeof STUDIO!=='undefined'&&STUDIO.building?' (a build is RUNNING)':''}`,
  themes:()=>`the theme gallery (current theme: ${typeof CURRENT_THEME!=='undefined'?CURRENT_THEME:'agentos'})`,
  personalize:()=>'AI wallpaper generation + gallery',
  snapshots:()=>'OS restore points',
  tokens:()=>'token usage analytics',
  oversight:()=>`Oversight, "${typeof OVERSIGHT!=='undefined'?OVERSIGHT.tab:'overview'}" tab: what is working, who can reach what, findings, holds, the pause on every agent, kept reports`,
  goals:()=>`Goals${typeof GOALS!=='undefined'&&GOALS&&GOALS.view==='one'&&GOALS.one&&GOALS.one.title?`, goal "${GOALS.one.title}"`:''}: what the person wants to reach, with its plan; use goal_status, goal_update and goal_save`,
  projects:()=>`Projects${typeof PROJ!=='undefined'&&PROJ.name?`, project "${PROJ.name}"`:''}: the person's coding projects (GitHub repository, Netlify site, Supabase project); use project_list and project_status`,
  train:()=>'Train: datasets, fine-tuning runs and the small models trained on this machine',
  mission:()=>'Mission Control: the Train/Test/Operate/Build/Ship/Manage lifecycle dashboard',
  evals:()=>'Evals: behavioural test cases for the agent itself (memory, tool choice, injection resistance, honesty)',
  settings:()=>'core settings: providers, API keys, autonomy, voice',
  about:()=>'system information',
};
Object.keys(APP_CTX).forEach(id=>{if(APPS[id])APPS[id].context=APP_CTX[id]});

/* ================= desktop icons / start menu / ctx menu ================= */
const DESKTOP_APPS=['chat','goals','office','mission','apps','browser','files','terminal','control','devices','syssettings','store','taskmgr','models','profile','skills','studio','projects','train','mcp','telegram','permissions','oversight','logs','tokens','themes','personalize','snapshots','docs','settings','about'];
let USERAPPS=[];
async function loadUserApps(){
  // a failed read keeps what was known: emptying the list here closed every open app window
  try{const r=await fetch('/api/apps');if(!r.ok)return;const d=await r.json();if(!Array.isArray(d.apps))return;USERAPPS=d.apps}catch(e){return}
  Object.keys(APPS).filter(k=>k.startsWith('ua_')).forEach(k=>{
    if(!USERAPPS.find(a=>'ua_'+a.id===k)){const w=WM.wins.get(k);if(w)closeWin(w);delete APPS[k]}
  });
  USERAPPS.forEach(a=>{
    APPS['ua_'+a.id]={id:'ua_'+a.id,title:a.name,icon:a.icon||'',w:640,h:520,desc:a.description||'user app',
      render(body,w){body.innerHTML=`<iframe src="/api/apps/${a.id}/page" style="flex:1;border:none;background:#0e1116" sandbox="allow-scripts allow-forms"></iframe>`;
        if(typeof appVerMount==='function')appVerMount(body,w)}};
  });
  rebuildLaunchers();
  renderWidgets();
}
function launcherIds(){return [...DESKTOP_APPS,...USERAPPS.map(a=>'ua_'+a.id)].filter(id=>typeof zeroAllows!=='function'||zeroAllows(id))}
/* user-app management: rename anywhere (desktop right-click, App Studio ✏️) */
function uaCtxMenu(e,aid){
  const a=USERAPPS.find(x=>x.id===aid);
  const m=$('#ctxmenu');
  m.innerHTML=`<button data-a="open">Open</button>
    <button data-a="ren">✏️ Rename…</button>
    <button data-a="studio">Edit in App Studio</button>
    <button data-a="pub">Publish to the Bento Registry…</button><hr>
    <button data-a="del" style="color:var(--err,#f87171)">Delete app</button>`;
  m.querySelector('[data-a=open]').onclick=()=>{m.classList.remove('show');openApp('ua_'+aid)};
  m.querySelector('[data-a=ren]').onclick=()=>{m.classList.remove('show');renameUserApp(aid)};
  m.querySelector('[data-a=studio]').onclick=()=>{m.classList.remove('show');STUDIO.sel=aid;openApp('studio');refreshApp('studio')};
  m.querySelector('[data-a=pub]').onclick=()=>{m.classList.remove('show');regPublishFrom('app',aid)};
  m.querySelector('[data-a=del]').onclick=async()=>{m.classList.remove('show');
    if(!await osConfirm('Delete "'+(a?a.name:aid)+'"?','Its data, versions and grants go with it.',{confirmText:'Delete',danger:true}))return;
    await fetch('/api/apps/'+aid,{method:'DELETE'});
    toast('deleted');loadUserApps()};
  ctxShow(e,m);
}
async function renameUserApp(aid,from){
  const a=USERAPPS.find(x=>x.id===aid)||((typeof STUDIO!=='undefined'&&STUDIO.apps)||[]).find(x=>x.id===aid);
  const cur=a?a.name:'';
  const v=await osPrompt('New name for "'+cur+'"',{value:cur,confirmText:'Rename'});
  if(v===null||!v.trim()||v.trim()===cur)return;
  const r=await fetch('/api/apps/'+aid,{method:'PUT',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({name:v.trim()})});
  const d=await r.json().catch(()=>({}));
  if(!r.ok)return toast(d.error||'rename failed');
  toast('renamed to "'+v.trim()+'"');
  loadUserApps();
  if(from==='studio')refreshApp('studio');
}
/* native (system) apps installed on the host — shown in the start menu & command palette */
let NATIVEAPPS=[];
async function loadNativeApps(){
  try{const d=await (await fetch('/api/native/apps')).json();NATIVEAPPS=d.apps||[]}catch(e){NATIVEAPPS=[]}
  rebuildLaunchers();
  // the deck carries a System apps group built from this list — it loads after
  // the first paint, so the deck has to be told the shelf just grew
  if(typeof buildDeck==='function'&&typeof DECK!=='undefined'&&DECK)buildDeck();
  // real icons and names arrive with this list; the taskbar drew placeholders
  if(typeof paintNativeTiles==='function')paintNativeTiles();
}
function nativeIcon(a,px){
  px=px||44;
  return a.has_icon?`<img class="na" src="/api/native/icon/${encodeURIComponent(a.id)}" loading="lazy" alt="" style="width:${px}px;height:${px}px;object-fit:contain">`
    :`<span class="nafallback" style="width:${px}px;height:${px}px;font-size:${Math.round(px*.43)}px">${esc(a.name.charAt(0)||'?')}</span>`;
}
let ICONPOS=JSON.parse(localStorage.getItem('iconpos')||'{}');
function saveIconPos(){localStorage.setItem('iconpos',JSON.stringify(ICONPOS))}
// give each app a distinct, pleasant tile color (like a real app grid) derived from its id
function tileBg(id){
  let h=0;for(const c of id)h=(h*33+c.charCodeAt(0))%360;
  const h2=(h+34)%360;
  return `linear-gradient(150deg,hsl(${h} 46% 40%),hsl(${h2} 52% 26%))`;
}
function rebuildLaunchers(){
  const box=$('#icons');box.innerHTML='';
  launcherIds().forEach((id,i)=>{
    const a=APPS[id];if(!a)return;
    const d=document.createElement('div');d.className='dicon';d.tabIndex=0;d.dataset.id=id;
    d.innerHTML=`${appIcon(id,54)}<div class="dlbl">${esc(a.title)}</div>`;
    // position: saved, else a default column-major grid down the left edge
    if(!ICONPOS[id])ICONPOS[id]={x:GRID.ox+Math.floor(i/8)*GRID.cx,y:GRID.oy+(i%8)*GRID.cy};
    d.style.left=ICONPOS[id].x+'px';d.style.top=ICONPOS[id].y+'px';
    d.onkeydown=e=>{if(e.key==='Enter')openApp(id)};
    if(id.startsWith('ua_'))  // user-built apps get their own menu: rename & delete
      d.oncontextmenu=e=>{e.preventDefault();e.stopPropagation();uaCtxMenu(e,id.slice(3))};
    iconDrag(d,id);
    box.appendChild(d);
  });
  renderBento();
  ensureMarquee();
  smRender(($('#smq')?.value||'').trim().toLowerCase());
}
function smRender(q){
  const sm=$('#smapps');sm.innerHTML='';
  const hit=t=>!q||t.toLowerCase().includes(q);
  const sect=t=>{const d=document.createElement('div');d.className='smsect';d.textContent=t;sm.appendChild(d)};
  const own=launcherIds().filter(id=>APPS[id]&&hit(APPS[id].title+' '+(APPS[id].desc||'')));
  if(own.length){
    sect('Apps');
    own.forEach(id=>{
      const a=APPS[id];
      const b=document.createElement('button');b.className='smapp';b.title=a.desc||'';
      b.innerHTML=`${appIcon(id,48)}<span class="n">${esc(a.title)}</span>`;
      b.onclick=()=>{toggleStart(false);openApp(id)};
      sm.appendChild(b);
    });
  }
  const nat=NATIVEAPPS.filter(a=>hit(a.name+' '+(a.comment||'')));
  if(nat.length){
    sect('System apps');
    nat.forEach(a=>{
      const b=document.createElement('button');b.className='smapp';b.title=a.comment||a.name;
      b.innerHTML=`${nativeIcon(a,44)}<span class="n">${esc(a.name)}</span>`;
      b.onclick=()=>{toggleStart(false);launchNative(a.id,a.name)};
      sm.appendChild(b);
    });
  }
  if(!own.length&&!nat.length)sm.innerHTML='<p class="mut" style="grid-column:1/-1;padding:14px 6px">nothing matches</p>';
}

/* An app asks for the desktop's theme once it loads (APP_RUNTIME posts 'theme?'), and every
   theme change after that is pushed to it (appThemePush, called by _applyThemeObj), so what
   the agent built follows the theme the person chose, light or dark, while it is open. It was
   asked once and sent three accent tokens, so a switch reached no open app and a light theme
   left every app dark. Only a frame this page drew and that asked gets a message, and only
   colours and the mode travel. The kit's names (APP_UI_CSS in server.py) are filled from the
   desktop's tokens here. */
var APP_THEME_ASKED=new WeakSet();   // app frames' windows that asked; a push reaches only them
var APP_THEME_PENDING=0;
function appThemeMsg(){
  const cs=getComputedStyle(document.body),v=k=>cs.getPropertyValue(k).trim(),vars={};
  [['--acc','--acc'],['--acc2','--acc2'],['--on-acc','--on-acc'],['--acc-grad','--acc-grad'],
   ['--bg','--bg'],['--bg2','--bg2'],['--s','--bg3'],['--s2','--bg4'],['--tx','--txt'],['--mut','--dim'],
   ['--ln','--hairline'],['--ln2','--hairline-strong'],['--errc','--err'],['--okc','--ok'],['--warnc','--warn']]
    .forEach(([kit,desk])=>{const x=v(desk);if(x)vars[kit]=x});
  const b4=v('--bg4'),tx=v('--txt');
  if(b4&&tx)vars['--r']='color-mix(in srgb,'+b4+' 84%,'+tx+')';
  return {agentos:'theme',vars,mode:document.documentElement.dataset.theme==='light'?'light':'dark'};
}
function appThemePush(){
  // 02 applies the first theme before this file has run; the Theme Builder's sliders call
  // this on every step, and one message a frame is plenty
  if(!APP_THEME_ASKED||APP_THEME_PENDING)return;
  APP_THEME_PENDING=requestAnimationFrame(()=>{
    APP_THEME_PENDING=0;
    const fr=[...document.querySelectorAll('iframe')].filter(f=>{try{return !!f.contentWindow&&APP_THEME_ASKED.has(f.contentWindow)}catch(_){return false}});
    if(!fr.length)return;
    const msg=appThemeMsg();
    fr.forEach(f=>{try{f.contentWindow.postMessage(msg,'*')}catch(_){}});
  });
}
window.addEventListener('message',e=>{
  const d=e.data;if(!d||d.agentos!=='theme?')return;
  const fr=[...document.querySelectorAll('iframe')].find(f=>f.contentWindow===e.source);if(!fr)return;
  APP_THEME_ASKED.add(e.source);
  try{e.source.postMessage(appThemeMsg(),'*')}catch(_){}
});
