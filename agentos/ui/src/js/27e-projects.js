/* ================= Projects: something you want to make, with a team, knowledge, git and extensions ======
   The page of agentos/projects.py, built from the kit (00l-kit.js, docs/design/guidelines.md) and
   nothing else: no stylesheet of its own, no class but the kit's (tests/test_design_kit.py).
   Three views over one answer (/api/projects):
   - the list: your projects as cards, or (with none) the kinds to start from;
   - a new project: what you want to make, its name and goal, who works on it (a company made for
     it, or one you have), where its files live, what may go ahead on its own, and the plan in the
     server's words before anything is made;
   - one project: a header in its colour with Chat about it, then tabs: Overview (the brief you
     can edit, the page it built, the numbers), Team, Knowledge, Extensions, Missions, Code.

   Nothing here decides anything: the plan is the server's (/api/projects/plan, the function the
   make runs), and every change is a route that writes a ledger row. Text nodes only: a commit
   message, a brief and a memory are words, never markup. The built page is shown in a sandboxed
   frame served with the app sandbox's own CSP (/api/projects/{name}/site/).

   GUI: this. TUI: `bento project` (the same store, with the server down). SUI: this page; nothing
   here touches the compositor. */

var PROJ={view:'list',d:null,one:null,name:'',tab:'overview',busy:'',err:'',steps:{},form:null,plan:null,planErr:'',
  repos:null,device:null,seq:0,briefDirty:false,ghOpen:''};
var PROJ_ICON={app:'k_layout',web:'k_target',phone:'k_phone',server:'k_server',camera:'k_camera',megaphone:'k_megaphone',spark:'sparkles'};

function projWin(){return (winsOf('projects')||[])[0]}
function projBody(){const w=projWin();return w&&w.el.querySelector('.wbody')}
async function projApi(path,method,body){
  const o={method:method||'GET'};
  if(body!==undefined){o.headers={'Content-Type':'application/json'};o.body=JSON.stringify(body)}
  return apiJSON(path,o);
}
function projKind(id){return ((PROJ.d&&PROJ.d.kinds)||[]).find(k=>k.id===id)||{}}
function projIcon(icon){return PROJ_ICON[icon]||'sparkles'}
function projUrl(name,rest){return '/api/projects/'+encodeURIComponent(name)+(rest||'')}

async function renderProjects(body,w){
  stopWinTicks(w);
  body.style.cssText='padding:0;height:100%';
  if(!body.querySelector(':scope > .k'))body.replaceChildren(kRoot());
  await projLoad();
}
async function projLoad(){
  const seq=++PROJ.seq;
  try{
    const d=await projApi('/api/projects');
    if(seq!==PROJ.seq)return;
    PROJ.d=d;PROJ.err='';
    if(PROJ.view==='one'&&PROJ.name){
      PROJ.one=await projApi(projUrl(PROJ.name)).catch(e=>({error:e.message}));
    }
  }catch(e){PROJ.err=e.message}
  projPaint();
}
function projOpen(name,tab){PROJ.view='one';PROJ.name=name;PROJ.one=null;PROJ.tab=tab||'overview';PROJ.briefDirty=false;projLoad()}
function projBack(){PROJ.view='list';PROJ.name='';PROJ.briefDirty=false;projPaint()}

function projPaint(){
  const body=projBody();if(!body)return;
  const root=body.querySelector(':scope > .k');if(!root)return;
  if(PROJ.briefDirty&&PROJ.view==='one'&&root.contains(document.activeElement))return;   // never repaint under somebody typing a brief
  const sc=root.scrollTop;
  const page=kPage();
  if(PROJ.err)page.append(kNote(PROJ.err,'err'));
  else if(!PROJ.d)page.append(kText('loading…'));
  else if(PROJ.view==='new')projNew(page);
  else if(PROJ.view==='one')projOne(page);
  else projList(page);
  root.replaceChildren(page);
  root.scrollTop=sc;
  if(PROJ.view==='new')projPaintPlan();
}

/* ---- the list ---------------------------------------------------------------------------- */
function projList(page){
  const d=PROJ.d,rows=d.projects||[];
  page.append(kHead({title:'Projects',sub:'What you want to make, with a team that works on it, its own knowledge, a repository and the extensions it needs.',
    actions:[kBtn('New project',()=>projStartNew(),{kind:'primary',icon:'plus'})]}));
  if(!rows.length){
    page.append(kSec({title:'Start from what you want to make',sub:'Pick one. You can change everything before anything is made.'},projKinds(id=>projStartNew(id))));
  }else{
    page.append(kSec({title:'Your projects'},kGrid(300,...rows.map(projCard))));
  }
  page.append(projGitHub());
}

function projCard(p){
  const ex=p.extensions||[],ready=ex.filter(e=>e.added&&e.status!=='error').length,on=(p.missions||[]).filter(m=>m.enabled).length;
  const foot=[kCount((p.team||[]).length||(p.people||[]).length,'person','people'),(p.company||{}).name||'No company',
    ex.length?(ready+' of '+ex.length+' extensions'):'No extensions',on+' of '+(p.missions||[]).length+' missions on'];
  const c=kCard({on:()=>projOpen(p.name),tint:p.tint,mark:{icon:projIcon(p.kind_icon),tint:p.tint},title:p.title||p.name,sub:p.kind_label||'',
    body:(p.brief||{}).goal||p.line||'',foot,label:'Open '+(p.title||p.name)});
  if(p.broken)c.append(kNote('Stopped while being made: '+p.broken,'warn'));
  return c;
}

function projGitHub(inWizard){
  const d=PROJ.d,c=d.connections.github;
  if(c.connected){
    return kSec({title:'GitHub'},kList([kRow({lead:kMark('k_git','#24292f','sm'),title:'Connected as '+c.login,
      sub:c.how==='token'?'A token in your vault. New projects get a repository there.':'New projects get a repository there, and the team opens pull requests.',
      meta:[kBtn('Disconnect',async()=>{if(!await osConfirm('Disconnect GitHub?','The token is taken out of your vault. Your repositories are left as they are.'))return;
        await projDo('github-off',()=>projApi('/api/projects/github','DELETE'))},{size:'sm'})]})]));
  }
  const card=kCard({mark:{icon:'k_git',tint:'#24292f'},title:'Connect GitHub',sub:'Without it a project\'s repository stays on this computer.'});
  if(PROJ.device){
    card.append(kText('Open GitHub and type this code:'),kCode(PROJ.device.user_code,true),
      kBar({},kBtn('Open github.com/login/device',null,{href:PROJ.device.verification_uri,kind:'primary',out:true}),kBtn('Cancel',()=>{PROJ.device=null;projPaint()})),
      kText('Waiting for you…'));
  }else if(PROJ.ghOpen==='token'){
    const inp=kSecret('Paste the token');
    card.append(kText('Make a fine-grained token on GitHub. It goes into your vault and nothing shows it again.'),kField('Token',inp),
      kBar({},kBtn('Save',async()=>{const v=inp.value.trim();if(!v)return;PROJ.ghOpen='';
        await projDo('tok',()=>projApi('/api/projects/github/token','POST',{token:v}))},{kind:'primary'}),kBtn('Get a token',null,{href:c.token_page,out:true}),
        kBtn('Cancel',()=>{PROJ.ghOpen='';projPaint()},{kind:'quiet'})));
    setTimeout(()=>inp.focus(),0);
  }else if(PROJ.ghOpen==='app'){
    const inp=kInput({placeholder:'Client ID (starts Ov23)'});inp.spellcheck=false;
    card.append(kText('Register a GitHub OAuth app once for this machine (GitHub, Settings, Developer settings, OAuth Apps), tick Enable Device Flow, and paste its client ID. It goes into the machine\'s vault and every account here signs in through it.'),
      kField('Client ID',inp),kBar({},kBtn('Save',async()=>{PROJ.ghOpen='';await projDo('app',()=>projApi('/api/projects/github/app','PUT',{client_id:inp.value.trim()}))},{kind:'primary'}),
        kBtn('Cancel',()=>{PROJ.ghOpen='';projPaint()},{kind:'quiet'})));
    setTimeout(()=>inp.focus(),0);
  }else{
    const bar=kBar({});
    if(c.can_sign_in)bar.append(kBtn('Sign in with GitHub',projSignIn,{kind:inWizard?'':'primary'}));
    bar.append(kBtn('Paste a token',()=>{PROJ.ghOpen='token';projPaint()}));
    if(!c.can_sign_in&&d.is_admin)bar.append(kBtn('Set up Sign in with GitHub for this machine',()=>{PROJ.ghOpen='app';projPaint()},{kind:'quiet'}));
    card.append(bar);
  }
  return kSec({title:'GitHub'},card);
}
async function projSignIn(){
  try{PROJ.device=await projApi('/api/projects/github/start','POST',{})}catch(e){toast(e.message,{kind:'err'});return}
  projPaint();
  const tick=async()=>{
    if(!PROJ.device)return;
    let r;try{r=await projApi('/api/projects/github/poll','POST',{})}catch(e){r={state:'error',words:e.message}}
    if(r.state==='waiting'){setTimeout(tick,(PROJ.device.interval||5)*1000);return}
    PROJ.device=null;
    if(r.state==='done')toast('✓ Connected to GitHub as '+r.login);else toast(r.words||'Sign in with GitHub stopped',{kind:'err'});
    projLoad();
  };
  setTimeout(tick,(PROJ.device.interval||5)*1000);
}
async function projDo(label,fn){
  if(PROJ.busy)return;PROJ.busy=label;
  try{const r=await fn();PROJ.busy='';await projLoad();return r}
  catch(e){PROJ.busy='';toast(e.message,{kind:'err'});projPaint()}
}

function projKinds(pick,chosen){
  return kChoices((PROJ.d.kinds||[]).map(k=>({value:k.id,title:k.label,icon:projIcon(k.icon),tint:k.tint,body:k.line,
    foot:(k.extensions||[]).map(e=>e.name)})),chosen,pick,250);
}

/* ---- a new project --------------------------------------------------------------------- */
function projStartNew(kid){
  const d=PROJ.d,cos=d.companies||[],gh=d.connections.github.connected;
  PROJ.view='new';PROJ.plan=null;PROJ.planErr='';PROJ.steps={};
  PROJ.form={kind:kid||'saas',name:'',title:'',goal:(projKind(kid||'saas').goal||''),audience:'',
    team:'new',company:(cos.find(c=>c.active)||cos[0]||{}).id||'',addPeople:true,
    files:gh?'new':'local',repo:'',private:true,autonomy:'previews',making:false,step:kid?1:0};
  projPaint();
}
var PROJ_PLAN_T=0;
function projPlanSoon(){clearTimeout(PROJ_PLAN_T);PROJ_PLAN_T=setTimeout(projPlan,300)}
function projSpec(){
  const f=PROJ.form;
  return {name:f.name,title:f.title,kind:f.kind,brief:{goal:f.goal,audience:f.audience},
    team:f.team==='new'?{mode:'new'}:{mode:'existing',company:f.company,add_people:f.addPeople},
    github:f.files==='local'?'none':f.files,repo:f.files==='existing'?f.repo:'',private:f.private,autonomy:f.autonomy};
}
function projSlug(t){return String(t||'').toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/^-+|-+$/g,'').slice(0,40)}
async function projPlan(){
  if(!PROJ.form||!PROJ.form.name){PROJ.plan=null;PROJ.planErr='';projPaintPlan();return}
  try{PROJ.plan=await projApi('/api/projects/plan','POST',projSpec());PROJ.planErr=''}
  catch(e){PROJ.plan=null;PROJ.planErr=e.message}
  projPaintPlan();
}
/* the plan card and the Make it button are found again by their data names after every await:
   a repaint may have replaced them while the plan was asked for */
function projPaintPlan(){
  const body=projBody();if(!body)return;
  const box=body.querySelector('[data-pj="plan"]');if(!box)return;
  const go=body.querySelector('[data-pj="make"]');if(go)go.disabled=!PROJ.plan;
  let inner;
  if(PROJ.planErr)inner=kNote(PROJ.planErr,'err');
  else if(!PROJ.plan)inner=kText('Give it a name to see the plan.');
  else inner=kSteps(PROJ.plan.steps.map(s=>({label:s})));
  box.replaceChildren(inner);
}
/* A wizard: one question a screen, Back and Next, and the made project opens in Chat. Picking a
   kind is the first answer and moves on by itself. The plan is asked of the server on the last
   step, so what Make it does is what the person read. */
var PROJ_STEPS=['What','Name and goal','Who works on it','Its files','Make it'];
function projStep(n){PROJ.form.step=Math.max(0,Math.min(PROJ_STEPS.length-1,n));projPaint();if(PROJ.form.step===4)projPlan()}
function projNew(page){
  const f=PROJ.form,d=PROJ.d,k=projKind(f.kind);
  page.append(kHead({back:{label:'Projects',on:projBack},title:f.making?'Making '+(f.title||f.name):'New project',
    sub:f.making?'Each step is a ledger row. When it is ready it opens in Chat.':'One question at a time. Nothing is made until the last step.'}));
  if(f.making){projMaking(page);return}
  page.append(kStepper(PROJ_STEPS,f.step,projStep));
  const next=kBtn('Next',()=>projStep(f.step+1),{kind:'primary'});
  const back=kBtn('Back',()=>projStep(f.step-1),{kind:'quiet',icon:'arrowLeft'});
  const nav=kBar({end:true},back,next);
  if(f.step===0){
    page.append(kSec({title:'What do you want to make?',sub:'Pick one. Its team, starting files and extensions come with it.'},
      projKinds(id=>{f.kind=id;if(!f.goal||(PROJ.d.kinds||[]).some(x=>x.goal===f.goal))f.goal=projKind(id).goal||'';projStep(1)},f.kind)));
    return;
  }
  if(f.step===1){
    const nameIn=kInput({placeholder:k.id==='social'?'Buzz':k.id==='ads'?'Spring sale':'Notes App',value:f.title||f.name,label:'Name',
      enter:()=>{if(f.name)projStep(2)}});nameIn.spellcheck=false;
    const nameHint=n=>n?('Folder and repository: '+n):'The folder and repository are named from it.';
    const nameField=kField('Name',nameIn,nameHint(f.name));
    nameIn.addEventListener('input',()=>{f.title=nameIn.value;f.name=projSlug(nameIn.value);nameField.lastChild.textContent=nameHint(f.name);next.disabled=!f.name});
    next.disabled=!f.name;
    page.append(kSec({title:'Its name and what it\'s for',sub:'Every agent on it hears the goal and who it\'s for.'},kCard({tint:k.tint,mark:{icon:projIcon(k.icon),tint:k.tint},title:k.label,sub:k.line},
      nameField,
      kField('Goal',kInput({rows:2,placeholder:'What should it achieve?',value:f.goal,on:v=>{f.goal=v}})),
      kField('Who it\'s for',kInput({placeholder:'Small teams who lose track of notes',value:f.audience,on:v=>{f.audience=v}})))),nav);
    setTimeout(()=>nameIn.focus(),0);
    return;
  }
  if(f.step===2){
    const cos=d.companies||[];
    const team=kCard({});
    team.append(kSeg([{value:'new',label:'A new company for it'}].concat(cos.length?[{value:'existing',label:'A company I have'}]:[]),f.team,v=>{f.team=v;projPaint()}));
    if(f.team==='existing'&&cos.length){
      team.append(kField('Company',kSelect(cos.map(c=>({value:c.id,label:c.name+' ('+kCount(c.people,'person','people')+')'})),f.company,v=>{f.company=v})),
        kCheck('Add the '+(k.label||'project')+' team to it',f.addPeople,v=>{f.addPeople=v;projPaint()}));
      if(!f.addPeople)team.append(kText('Its own people work on the project with the tools they have.'));
    }
    if(f.team==='new'||f.addPeople)team.append(projTeamPreview(k));
    page.append(kSec({title:'Who works on it',sub:cos.length?'Its own company, or people added to one you have.':'You have no company yet, so it gets one of its own.'},team),nav);
    return;
  }
  if(f.step===3){
    const gh=d.connections.github.connected;
    if(gh&&f.ghAsked&&f.files==='local'){f.files='new';f.ghAsked=false}
    const files=kCard({});
    const opts=[{value:'local',label:'This computer'}];
    if(gh)opts.unshift({value:'new',label:'A new GitHub repository'},{value:'existing',label:'One I have'});
    files.append(kSeg(opts,f.files,v=>{f.files=v;projPaint();if(v==='existing')projRepos()}));
    if(f.files==='new')files.append(kCheck('Private',f.private,v=>{f.private=v}));
    if(f.files==='existing')files.append(kField('Repository',kSelect([{value:'',label:PROJ.repos?'Choose a repository':'loading…'}]
      .concat((PROJ.repos||[]).map(r=>({value:r.full,label:r.full+(r.private?' (private)':'')}))),f.repo,v=>{f.repo=v;next.disabled=!v})));
    if(f.files==='existing')next.disabled=!f.repo;
    if(f.files==='local')files.append(kText('It is still a git repository, so every change is a commit you can read.'));
    page.append(kSec({title:'Where its files live',sub:gh?'':'Connect GitHub below to put it in a repository there; or keep it on this computer and connect later.'},files));
    /* GitHub is connected right here, without leaving the wizard: the same card as the Projects
       list. Once it answers, the choices above gain the GitHub ones and a new repository is picked. */
    if(!gh){f.ghAsked=true;page.append(projGitHub(true))}
    page.append(nav);
    return;
  }
  /* the last step: what may go ahead, what it works with, and the plan in the server's words */
  const left=kStack(),right=kStack();
  left.append(kSec({title:'What may go ahead on its own'},kChoices((d.autonomy||[]).map(a=>({value:a.id,
    title:a.id==='previews'?'Branches and pull requests':'Everything asks',body:a.words})),f.autonomy,v=>{f.autonomy=v;projPaint();projPlanSoon()},220)));
  if((k.extensions||[]).length){
    left.append(kSec({title:'Extensions it works with',sub:'MCP servers you set up on the project page. Your agents ask before anything that deploys, posts or spends.'},
      kList(k.extensions.map(e=>kRow({lead:kMark('k_puzzle',k.tint,'sm'),title:e.name,sub:e.why})))));
  }
  const plan=kCard({sunk:true});plan.dataset.pj='plan';
  right.append(kSec({title:'What happens when you make it',sub:'Then it opens in Chat, in the Projects tab.'},plan));
  page.append(kSplit('1fr',left,right));
  const go=kBtn('Make it and open the chat',projMake,{kind:'primary'});go.dataset.pj='make';go.disabled=!PROJ.plan;
  page.append(kBar({end:true},back,go));
}
function projTeamPreview(k){
  const rows=[];
  (k.departments||[]).forEach(dp=>dp.people.forEach(x=>rows.push(kRow({lead:kFace(avatarSrc(x.name)),title:x.title,sub:dp.name}))));
  return kList(rows);
}
async function projRepos(){if(PROJ.repos)return;try{PROJ.repos=(await projApi('/api/projects/github/repos')).repos}catch(e){PROJ.repos=[];toast(e.message,{kind:'err'})}projPaint()}

async function projMake(){
  const spec=projSpec();
  try{const r=await projApi('/api/projects','POST',spec);PROJ.form.making=r.started;PROJ.steps[r.started]=PROJ.steps[r.started]||[]}
  catch(e){PROJ.planErr=e.message;projPaintPlan();return}
  projPaint();
}
function projMaking(page){
  const n=PROJ.form.making,steps=PROJ.steps[n]||[];
  const list=steps.length?steps.map((w,i)=>({label:w,state:i===steps.length-1&&w!=='Done'?'now':'done'})):[{label:'Starting…',state:'now'}];
  page.append(kCard({},kSteps(list)));
}
/* the server's step events (09-websocket.js calls this) */
function projEvent(ev){
  if(ev.type==='project_step'){(PROJ.steps[ev.name]=PROJ.steps[ev.name]||[]).push(ev.words);if(PROJ.view==='new')projPaint();return}
  if(ev.type==='project_done'){
    if(ev.ok)toast('✓ '+ev.name+' is ready');else toast('Making '+ev.name+' stopped: '+ev.error,{kind:'err'});
    const mine=PROJ.form&&PROJ.form.making===ev.name;
    if(mine){const f=PROJ.form;PROJ.view='one';PROJ.name=ev.name;PROJ.tab='overview';PROJ.form=null;
      if(ev.ok)projChat(ev.name,'')}
    if(projWin())projLoad();
  }
}

/* ---- one project ------------------------------------------------------------------------ */
var PROJ_TABS=[['overview','Overview'],['team','Team'],['knowledge','Knowledge'],['extensions','Extensions'],['missions','Missions'],['code','Code']];
function projOne(page){
  const p=PROJ.one;
  if(!p||p.error){page.append(kHead({back:{label:'Projects',on:projBack},title:PROJ.name}),p?kNote(p.error,'err'):kText('loading…'));return}
  const co=p.company||{};
  const acts=[kBtn('Chat about it',()=>projChat(p.name,''),{kind:'primary',icon:'k_chat'})];
  if(p.repo_url)acts.push(kBtn('GitHub',null,{href:p.repo_url,out:true}));
  page.append(kHead({back:{label:'Projects',on:projBack},tint:p.tint,mark:{icon:projIcon(p.kind_icon)},eyebrow:p.kind_label,
    title:p.title||p.name,sub:(p.brief||{}).goal||p.line||'',actions:acts,
    facts:[co.name?((co.made?'Its own company: ':'In ')+co.name):'No company',kCount((p.team||[]).length,'person','people'),
      kCount((p.knowledge||{}).memories||0,'thing it knows','things it knows'),p.repo?p.repo:'Repository on this computer']}));
  if(p.broken)page.append(kNote('Stopped while being made: '+p.broken+'. What was made is kept.','warn'));
  const n={team:(p.team||[]).length,extensions:(p.extensions||[]).length,missions:(p.missions||[]).length};
  page.append(kTabs(PROJ_TABS.map(([id,l])=>({id,label:l,n:n[id]})),PROJ.tab,id=>{PROJ.tab=id;PROJ.briefDirty=false;projPaint()}));
  ({overview:projOverview,team:projTeam,knowledge:projKnowledge,extensions:projExtensions,missions:projMissions,code:projCode}[PROJ.tab]||projOverview)(page,p);
}

function projOverview(page,p){
  /* the brief: the person's words, heard by every agent working in the project's space */
  const b=p.brief||{},val={goal:b.goal||'',audience:b.audience||'',notes:b.notes||''};
  const save=kBtn('Save the brief',async()=>{PROJ.briefDirty=false;await projDo('brief',()=>projApi(projUrl(p.name,'/brief'),'PUT',val));toast('✓ Saved. The team hears it from their next step.')},{kind:'primary'});
  save.disabled=true;
  const dirty=()=>{PROJ.briefDirty=true;save.disabled=false};
  const brief=kSec({title:'The brief',sub:'Every agent working on this project hears it.'},kCard({},
    kField('Goal',kInput({rows:2,placeholder:'What should it achieve?',value:val.goal,on:v=>{val.goal=v;dirty()}})),
    kField('Who it\'s for',kInput({value:val.audience,on:v=>{val.audience=v;dirty()}})),
    kField('Notes for the team',kInput({rows:4,placeholder:'Decisions, links, what to avoid…',value:val.notes,on:v=>{val.notes=v;dirty()}})),
    kBar({},save)));

  /* what it built, to look at here */
  let look;
  if(p.site){
    look=kSec({title:'Its page',sub:'The team starts from this and builds yours from your answers in the chat.'},kFrame(p.site_url||projUrl(p.name,'/site/'),p.preview_path+'/index.html',{open:p.site_url||projUrl(p.name,'/site/'),title:'The page this project built',height:520}));
  }else if(p.code){
    look=kSec({title:'What it built'},kEmpty({icon:'k_layout',title:'Nothing built to look at yet',
      body:p.preview_path?('When the team builds it, the page shows here.'+(p.build?' Built with: '+p.build+'.':'')):'This kind has no page to look at here.',
      action:kBtn('Ask the team to build it',()=>projChat(p.name,'Build the project and tell me when the page is ready to look at.'),{kind:'primary'})}));
  }else{
    look=kSec({title:'Its work'},kEmpty({icon:'k_book',title:'Plans, drafts and reports',body:'They are files in its repository, one commit each.',
      action:kBtn('See the files',()=>{PROJ.tab='code';projPaint()})}));
  }
  page.append(kSplit('1.15fr',brief,look));

  const ex=p.extensions||[],on=(p.missions||[]).filter(m=>m.enabled).length;
  page.append(kGrid(170,
    kStat(String((p.team||[]).length),'people on it',()=>{PROJ.tab='team';projPaint()}),
    kStat(ex.filter(e=>e.added).length+' of '+ex.length,'extensions set up',()=>{PROJ.tab='extensions';projPaint()}),
    kStat(String((p.knowledge||{}).memories||0),'things it knows',()=>{PROJ.tab='knowledge';projPaint()}),
    kStat(on+' of '+(p.missions||[]).length,'missions on',()=>{PROJ.tab='missions';projPaint()})));
}

function projTeam(page,p){
  const co=p.company||{};
  const rows=(p.team||[]).map(t=>kRow({lead:kFace(avatarSrc(t.name),true),title:'@'+t.name,sub:[t.title,t.department].filter(Boolean).join(' · ')||'agent',
    on:()=>{if(typeof agentEdit==='function')agentEdit(t.name)}}));
  page.append(kSec({title:co.name?(co.made?'Its own company, '+co.name:'Working in '+co.name):'Its team',
    sub:'Ordinary agents in an ordinary company. Tap one to change its brain, tools or soul.',actions:[kBtn('Open the Office',()=>openApp('office'),{size:'sm'})]},
    rows.length?kList(rows):kEmpty({icon:'team',title:'Nobody is on it yet',body:'Add people to its company in the Office.'})));
}

function projKnowledge(page,p){
  const k=p.knowledge||{};
  const t=kInput({rows:3,placeholder:'Something the team should know: a decision, a fact, a link'});
  page.append(kSec({title:'What it knows',sub:'This project\'s own memory: what its agents learn here, and what you add. It stays out of your other work.'},
    kGrid(170,kStat(String(k.memories||0),'memories'),kStat(String(k.facts||0),'facts in its graph')),
    kCard({},kField('Add something',t),kBar({},kBtn('Add it',async()=>{const v=t.value.trim();if(!v)return;
      await projDo('know',()=>projApi(projUrl(p.name,'/knowledge'),'POST',{text:v}));toast('✓ Added to what it knows')},{kind:'primary'}))),
    (k.recent||[]).length?kList((k.recent||[]).map(m=>kRow({lead:kMark('k_book',p.tint,'sm'),title:m.text}))):
      kEmpty({icon:'k_book',title:'Nothing yet',body:'Chat about it, or add something above.'})));
}

function projExtensions(page,p){
  const ex=p.extensions||[];
  const rows=ex.map(e=>{
    let meta;
    if(e.added&&e.status==='error')meta=[kChip('Set up, not answering','err'),kBtn('Open',()=>openApp('mcp'),{size:'sm'})];
    else if(e.added)meta=[kChip((e.status==='connected'?'Connected':'Set up')+(e.tools?' · '+kCount(e.tools,'tool','tools'):''),'ok')];
    else meta=[kBtn('Set up',()=>{if(typeof companyKitSetUp==='function')companyKitSetUp(e.preset||'',e.search||e.name,e.curated||'')},{size:'sm'})];
    const sub=e.added&&e.status==='error'&&e.error?e.why+'. '+e.error:e.why+(e.server&&e.server!==e.id?' (as '+e.server+')':'');
    return kRow({lead:kMark('k_puzzle',e.added&&e.status!=='error'?'#16a34a':p.tint,'sm'),title:e.name,sub,meta});
  });
  page.append(kSec({title:'Extensions',sub:'MCP servers the team works with, each set up with your own account. Every call goes through the gate, and anything that deploys, posts or spends asks you.'},
    rows.length?kList(rows):kEmpty({icon:'k_puzzle',title:'None needed',body:'Your agents can still find one when the work calls for it.'})));
}

function projMissions(page,p){
  const rows=(p.missions||[]).map(m=>kRow({lead:kMark('k_flag',p.tint,'sm'),title:m.title,meta:[kChip(m.enabled?'On':'Off',m.enabled?'ok':'')],
    on:()=>{openApp('mission');setTimeout(()=>{if(typeof jobStudio==='function')jobStudio(m.name)},60)}}));
  page.append(kSec({title:'Missions',sub:'Its standing work, in its own space. Each starts off: turning one on is what lets it run.'},
    rows.length?kList(rows):kEmpty({icon:'k_flag',title:'No missions'})));
}

function projCode(page,p){
  const lc=p.local||{};
  const log=(lc.log||[]).map(x=>kRow({lead:kMark('k_git',p.tint,'sm'),title:x[2]||'',sub:(x[0]||'')+(x[1]?' · '+x[1]:'')}));
  page.append(kSec({title:'Repository',sub:'On this computer: '+p.folder+(p.here?'':' (not here)')+(lc.branch?'. Checked out: '+lc.branch:'')},
    log.length?kList(log):kEmpty({icon:'k_git',title:'No commits yet'})));
  if(p.repo){
    const prs=p.pulls||[];
    const kids=[];
    if(p.github_error)kids.push(kNote(p.github_error,'err'));
    kids.push(prs.length?kList(prs.map(pr=>kRow({lead:kMark('k_git','#24292f','sm'),title:'#'+pr.number+' '+pr.title,sub:pr.head,
      meta:pr.url?[kBtn('Open',null,{href:pr.url,size:'sm',out:true})]:[]}))):kEmpty({icon:'k_git',title:'No open pull requests'}));
    page.append(kSec({title:'Pull requests on GitHub',sub:p.repo},...kids));
  }
  page.append(kSec({title:'What may go ahead on its own',sub:p.autonomy_words},
    kSeg((PROJ.d.autonomy||[]).map(a=>({value:a.id,label:a.id==='previews'?'Branches and pull requests':'Everything asks'})),p.autonomy,
      v=>projDo('aut',()=>projApi(projUrl(p.name,'/autonomy'),'PUT',{autonomy:v})))));
  page.append(kSec({title:'Forget it here',sub:'Its missions and settings here go. Its files, repository, company, people and knowledge are kept.'},
    kBar({},kBtn('Forget this project here',async()=>{
      if(!await osConfirm('Forget '+p.name+' here?','Its missions and settings here go. Its files, repository, company, people and knowledge are kept.',{danger:true,confirmText:'Forget it'}))return;
      await projDo('forget',()=>projApi(projUrl(p.name),'DELETE'));projBack();
    },{kind:'danger'}))));
}

/* the project's conversation (one per project, made the first time), in Chat's Projects tab: its
   brief and knowledge come with every turn */
async function projChat(name,text){
  let r;try{r=await projApi(projUrl(name,'/chat'),'POST',{})}catch(e){toast(e.message,{kind:'err'});return}
  openApp('chat');
  setTimeout(async()=>{
    if(typeof convTab==='function')convTab('projects');
    if(typeof openConv==='function')await openConv(r.conversation_id);
    const i=document.getElementById('input');if(i&&text){i.value=text;i.dispatchEvent(new Event('input'))}
    if(i)i.focus();
  },250);
}
