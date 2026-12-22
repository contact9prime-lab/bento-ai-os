/* ================= automations =================
   A named, repeatable sequence of desktop steps. You set one up once, give it a
   name, and from then on it does exactly that — whether you fire it from the
   prompt bar, a hot corner, the Automations app, a schedule, or by asking the
   agent for it by name.

   The runner lives here, in the browser, because the steps ARE the desktop:
   open this app, switch to that theme, put the agent on this prompt. The server
   only stores them and broadcasts `automation.run`, so every entry point ends up
   in this one function and they can never drift apart. */

let AUTOMATIONS=[];
/* Every tool a `tool` step can call — the agent's own plus whatever the user's
   connected MCP servers expose, so the picker grows with the machine. */
let TOOLNAMES=[], TOOLDESCS={};
async function loadToolNames(){
  try{
    const d=await (await fetch('/api/tools')).json();
    TOOLNAMES=(d.tools||[]).map(t=>t.name).sort();
    TOOLDESCS={};(d.tools||[]).forEach(t=>TOOLDESCS[t.name]=t.description||'');
  }catch(e){TOOLNAMES=[]}
  return TOOLNAMES;
}
async function loadAutomations(){
  try{AUTOMATIONS=(await (await fetch('/api/automations')).json()).automations||[]}catch(e){AUTOMATIONS=[]}
  return AUTOMATIONS;
}
function automationByName(n){
  n=String(n||'').toLowerCase().trim();
  return AUTOMATIONS.find(a=>a.name.toLowerCase()===n)||null;
}

/* ---- the vocabulary a step can speak ----
   Deliberately small: every kind maps to something the desktop already does, so
   an automation composes existing behaviour instead of introducing a second way
   to do it. `action` reaches the same SC_ACTIONS table the keyboard uses. */
const AUTO_ACTIONS=['deck','expose','showdesktop','launcher','control','notifications',
                    'windows.arrange','chat.new','chat.open','terminal','settings',
                    'voice','fullscreen','copilot','agent.stop','help'];
function automationStepLabel(s){
  switch(s.kind){
    case 'app':return 'Open '+((APPS[s.app]&&APPS[s.app].title)||s.app)+(s.view?' · '+s.view:'');
    case 'place':return 'Go to '+s.place;
    // reuse the hot-corner vocabulary's wording so the same action reads the
    // same everywhere ("Show desktop", not "showdesktop")
    case 'action':{const hit=HC_ACTIONS.find(a=>a[0]===s.action);return hit?hit[1]:'Do '+s.action}
    case 'theme':return 'Theme → '+((allThemes()[s.theme]||{}).label||s.theme);
    case 'wallpaper':return 'Wallpaper → '+s.wallpaper;
    case 'desktop':return 'Go to desktop '+s.desk;
    case 'wait':return 'Wait '+s.ms+'ms';
    case 'agent':return 'Ask: '+String(s.prompt||'').slice(0,70);
    case 'tool':return 'Call '+s.tool+(s.args&&s.args!=='{}'?' '+String(s.args).slice(0,40):'');
    case 'python':return 'Python: '+String(s.code||'').replace(/\s+/g,' ').slice(0,60);
  }
  return s.kind;
}

/* `a` is the routine and `run` the server's ticket when an agent started it: what that agent's
   turn had read goes along with each step (tools.automation_ticket). Pressing Run has none. */
async function runAutomationStep(s,a,run){
  switch(s.kind){
    case 'app':      if(APPS[s.app]){openApp(s.app);if(s.view)automationView(s.app,s.view)} else toast('shortcut: no app "'+s.app+'"'); break;
    case 'place':    {const p=(typeof placesAll==='function'?placesAll():[]).find(x=>x.label===s.place);
                      if(p)p.go(); else toast('shortcut: no place "'+s.place+'"'); break}
    case 'action':   if(!scRun(s.action))toast('shortcut: unknown action "'+s.action+'"'); break;
    case 'theme':    if(allThemes()[s.theme])applyTheme(s.theme); else toast('shortcut: no theme "'+s.theme+'"'); break;
    case 'wallpaper':await setBuiltinWallpaper(s.wallpaper); break;
    case 'desktop':  switchDesk(Math.max(1,Math.min(DESKS,+s.desk||1))); break;
    case 'wait':     await new Promise(r=>setTimeout(r,Math.min(60000,+s.ms||0))); break;
    case 'agent':    palAsk(s.prompt,{name:(a&&a.name)||'a shortcut',run:run||''}); break;
    // tool and python go to the server, where the permission gate lives — an
    // automation gets no more reach than the agent does, it just skips the model
    case 'tool':     await runAutomationTool(s.tool,s.args,run); break;
    case 'python':   await runAutomationTool('run_python',JSON.stringify({code:s.code}),run); break;
  }
}
/* An app opened at a view: a Settings tab, a Missions tab, a Logs filter. The three a
   Routine recorded by Watch me once can carry (00i-watch.js). */
function automationView(app,view){
  if(app==='settings'&&typeof settingsGo==='function')return setTimeout(()=>settingsGo(view),80);
  if(app==='jobs'&&typeof JOB_TABS!=='undefined'&&JOB_TABS.indexOf(view)>=0){JOBS.tab=view;return refreshApp('jobs')}
  if(app==='logs'){const w=winsOf('logs')[0];if(w){w.kind=view;w.app.render(w.el.querySelector('.wbody'),w)}}
}
async function runAutomationTool(name,args,run){
  let parsed={};
  try{parsed=args?JSON.parse(args):{}}catch(e){return toast('shortcut: '+name+' args are not valid JSON')}
  try{
    const r=await fetch('/api/tool',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({name,args:parsed,...(run?{automation_run:run}:{})})});
    const d=await r.json();
    // /api/tool answers {output} on success and {error} when the permission gate
    // says no (403) — an automation must surface the refusal, not swallow it
    const out=String(d.output??d.error??'');
    if(!r.ok||d.error||out.startsWith('[error]')||out.startsWith('[denied]'))
      toast(name+': '+out.slice(0,140));
    else if(out.trim())automationOutput(name,out);
    return out;
  }catch(e){toast(name+' failed: '+e.message)}
}
/* Tool and Python steps produce real output; it surfaces as an omnibar card so
   a routine that computes something actually shows you what it found. */
function automationOutput(name,out){
  if(typeof omniCard!=='function')return toast(name+': '+out.slice(0,120));
  const c=omniCard(name);
  c.feed.innerHTML='<pre style="white-space:pre-wrap;margin:0;font-family:var(--mono);font-size:var(--fs-sm)">'
    +esc(out.slice(0,4000))+'</pre>';
}
let AUTO_RUNNING=false;
async function runAutomation(a,run){
  if(typeof a==='string')a=automationByName(a)||AUTOMATIONS.find(x=>x.id===a);
  if(!a)return toast('no such shortcut');
  if(AUTO_RUNNING)return toast('a shortcut is already running');
  AUTO_RUNNING=true;
  document.body.classList.add('auto-running');
  toast('▶ '+a.name);
  try{
    for(const s of (a.steps||[])){
      await runAutomationStep(s,a,run);
      // a beat between steps: windows animate in, and a theme swap runs a view
      // transition — firing the next step mid-flight looks (and feels) broken
      if(s.kind!=='wait')await new Promise(r=>setTimeout(r,160));
    }
  }catch(e){toast('shortcut "'+a.name+'" failed: '+e.message)}
  AUTO_RUNNING=false;
  document.body.classList.remove('auto-running');
}
/* Fired by the server (a schedule, the agent's run_automation tool, another window). It
   names an automation, and the steps come from this account's own list, re-read here so a
   stale list still runs the current steps. Steps in the event are ignored: a page must run
   nothing it did not read from its own account. */
async function onAutomationBroadcast(ev){
  await loadAutomations();
  const a=AUTOMATIONS.find(x=>x.id===(ev&&ev.id));
  if(a)runAutomation(a,ev.run);
}

async function saveAutomation(name,steps,icon){
  const r=await fetch('/api/automations',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({name,steps,icon:icon||''})});
  const d=await r.json();
  if(!r.ok)return toast(d.error||'could not save');
  await loadAutomations();
  toast('✓ saved "'+name+'"');
  return d;
}
async function deleteAutomation(id){
  if(!await osConfirm('Delete this shortcut?','Anything bound to it — a hot corner, a schedule — stops firing.',{confirmText:'Delete',danger:true}))return;
  await fetch('/api/automations/'+encodeURIComponent(id),{method:'DELETE'});
  await loadAutomations();refreshApp('automations');
  if(typeof hcRender==='function')hcRender();
}

/* ================= the Automations app ================= */
let AUTO_DRAFT=null;   // {name, icon, steps:[]} while the builder is open
function autoNewDraft(){return{name:'',icon:'',steps:[]}}
function autoEdit(id){
  if(!TOOLNAMES.length)loadToolNames().then(()=>{if(AUTO_DRAFT)refreshApp('automations')});
  const a=id?AUTOMATIONS.find(x=>x.id===id):null;
  AUTO_DRAFT=a?{id:a.id,name:a.name,icon:a.icon||'',steps:JSON.parse(JSON.stringify(a.steps))}:autoNewDraft();
  refreshApp('automations');
}
async function autoSaveDraft(){
  if(!AUTO_DRAFT.name.trim())return toast('give it a name — that is how you will run it');
  if(!AUTO_DRAFT.steps.length)return toast('add at least one step');
  await saveAutomation(AUTO_DRAFT.name.trim(),AUTO_DRAFT.steps,AUTO_DRAFT.icon);
  AUTO_DRAFT=null;refreshApp('automations');
  if(typeof hcRender==='function')hcRender();
}
