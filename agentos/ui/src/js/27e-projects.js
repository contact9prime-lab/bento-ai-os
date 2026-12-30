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
  repos:null,device:null,vers:null,keep:null,keepOpen:false,ghT:0,seq:0,briefDirty:false,gh:null,add:null,kg:null,chatEl:null,chatCid:''};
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
function projOpen(name,tab){PROJ.view='one';PROJ.name=name;PROJ.one=null;PROJ.vers=null;PROJ.tab=tab||'overview';PROJ.briefDirty=false;projLoad()}
function projBack(){PROJ.view='list';PROJ.name='';PROJ.briefDirty=false;projPaint()}

function projPaint(){
  const body=projBody();if(!body)return;
  const root=body.querySelector(':scope > .k');if(!root)return;
  if(PROJ.briefDirty&&PROJ.view==='one'&&root.contains(document.activeElement))return;   // never repaint under somebody typing a brief
  if(PROJ.view==='one'&&kChatBusy(PROJ.chatEl,projPaint))return;  // nor under somebody typing to the team
  const cursor=kChatCursor(PROJ.chatEl),sc=root.scrollTop;
  const page=kPage(PROJ.view==='one'?{wide:true}:{});
  if(PROJ.err)page.append(kNote(PROJ.err,'err'));
  else if(!PROJ.d)page.append(kText('loading…'));
  else if(PROJ.view==='new')projNew(page);
  else if(PROJ.view==='one')projOne(page);
  else projList(page);
  kShow(root,page,PROJ.view+((PROJ.one||{}).name||''));cursor();
  root.scrollTop=sc;
  if(PROJ.view==='new')projPaintPlan();
}

/* ---- the list ---------------------------------------------------------------------------- */
function projList(page){
  const d=PROJ.d,see=coScope('projects',d.projects||[],p=>(p.company||{}).name||'',null,projPaint),rows=see.rows;
  const make=kBtn('New project',()=>projStartNew(),{kind:rows.length?'':'primary',icon:'plus'}),top=rows[0];
  if(top)page.append(kHead({say:true,eyebrow:rows.length===1?'Projects':'Projects \u00b7 newest: '+(top.title||top.name),title:rows.length===1?projStands(top):kNumWord(rows.length)+' things in the making.',
    sub:rows.length===1?(top.brief||{}).goal||top.line||'':'Each has its own team, knowledge and files.',pic:projPic(top),
    actions:[kBtn('Carry on with '+(top.title||top.name),()=>projOpen(top.name),{kind:'primary'}),make]}));
  else page.append(kHead({say:true,eyebrow:'Projects',title:'What do you want to make?',sub:'It gets a team that works on it, a place for its files and a memory of its own.'}));
  if(see.bar)page.append(see.bar);
  if(!rows.length){
    page.append(kSec({title:'Pick one to start from',sub:'You can change everything before anything is made.'},projKinds(id=>projStartNew(id))));
  }else if(rows.length>1){
    page.append(kSec({title:'Your projects'},kGrid(300,...rows.map(projCard))));
  }
  /* GitHub is one line until somebody asks for it: a project works without it */
  const gh=d.connections.github;
  page.append(gh.connected||PROJ.gh?projGitHub():kSec({title:'Where the files live'},kList([kRow({lead:kMark('k_git','#24292f','sm'),title:'On this computer',
    sub:'Every change is kept as a version here. Connect GitHub and they\'re kept there too, with your files and memory if you like.',
    meta:[kBtn('Connect GitHub',()=>{PROJ.gh={};projPaint()},{size:'sm'})]})])));
}
/* The thing itself: its page when there is one, else its team, department by department */
function projPic(p,small){
  if(p.site&&p.site_url)return kPeek({page:p.site_url});
  const by=new Map();(p.team||[]).forEach(t=>{const k=t.department||'Its team';by.has(k)||by.set(k,[]);by.get(k).push({src:avatarSrc(t.name)})});
  return by.size?kRooms([...by].map(([name,people],i)=>({name,people,tint:JOB_ROOM_TINTS[i%6]})),small):null;
}
/* How it stands, in one line made of what is there */
function projStands(p){
  const t=p.title||p.name,on=(p.missions||[]).filter(m=>m.enabled).length,n=(p.team||[]).length;
  if(p.broken)return t+' stopped while it was being made.';
  if((p.pulls||[]).length)return kNumWord(p.pulls.length)+(p.pulls.length===1?' change waits':' changes wait')+' for you to read.';
  if(p.site)return t+' has a page to look at.';
  if(on)return t+' has '+kCount(on,'mission','missions')+' running for it.';
  return n?t+' has a team, ready to start.':t+' needs a team.';
}

function projCard(p){
  const ex=p.extensions||[],ready=ex.filter(e=>e.added&&e.status!=='error').length,on=(p.missions||[]).filter(m=>m.enabled).length;
  const foot=[kCount((p.team||[]).length||(p.people||[]).length,'person','people'),(p.company||{}).name||'No company',
    ex.length?(ready+' of '+ex.length+' extensions'):'No extensions',on+' of '+(p.missions||[]).length+' missions on'];
  const c=kCard({on:()=>projOpen(p.name),pic:projPic(p,true),title:p.title||p.name,sub:p.kind_label||'',
    body:(p.brief||{}).goal||p.line||'',foot,label:'Open '+(p.title||p.name)});
  if(p.broken)c.append(kNote('Stopped while being made: '+p.broken,'warn'));
  return c;
}

/* GitHub is one button. It opens GitHub's own pages in a tab: make this computer's app (once), say who you are, choose the
   repositories Bento may use. This page follows by itself. With Bento's own app it is a short code instead. A token is the way
   out for somebody who wants one, folded away. */
function projGitHub(inWizard){
  const d=PROJ.d,c=d.connections.github;
  if(c.connected)return projGhOn(c,d,inWizard);
  const g=PROJ.gh=PROJ.gh||{},prim=inWizard?'':'primary',blocked=c.way==='make'&&!d.is_admin;
  const card=kCard({mark:{icon:'k_git',tint:'#24292f'},title:g.waiting?'Finish on GitHub\'s page':'Keep every version on GitHub',
    sub:g.waiting?'It opened in another tab. This page follows by itself.':'You choose the repositories, on GitHub\'s own page. Nothing to copy.'});
  if(c.stopped)card.append(kNote(c.stopped,'warn'));
  if(PROJ.device)card.append(kText('Type this code on GitHub\'s page.'),kCode(PROJ.device.user_code,true),
    kBar({},kBtn('Open GitHub',null,{href:PROJ.device.verification_uri,kind:prim,out:true}),kBtn('Stop',()=>{PROJ.device=null;projPaint()},{kind:'quiet'})));
  else if(g.waiting)card.append(kSteps((c.way==='make'?[{label:'Press Create GitHub App. Once for this computer.',state:'now'}]:[]).concat([{label:'Press Authorize, so GitHub knows it\'s you.',state:c.way==='make'?'':'now'},{label:'Choose the repositories, then Install.'}])),
    kBar({},kBtn('Open GitHub again',projConnect,{}),kBtn('Stop waiting',()=>{g.waiting=false;projPaint()},{kind:'quiet'})));
  else if(blocked)card.append(kText('Whoever looks after this computer connects GitHub first. After that it\'s one press for you.'));
  else{const b=kBtn('Connect GitHub',projConnect,{kind:prim,icon:'k_git'});b.dataset.pj='github';card.append(kBar({},b))}
  if(!g.waiting&&!PROJ.device)card.append(projGhToken(c,d));
  return kSec({title:'GitHub'},card);
}
function projGhToken(c,d){
  const inp=kSecret('Paste the token'),kids=[
    kText('Make a fine-grained token on GitHub. Give it the repositories, with Contents and Pull requests set to Read and write.'),
    kBar({},kBtn('Open the page on GitHub',null,{href:c.token_page,out:true,size:'sm'})),kField('Token',inp),
    kBar({},kBtn('Check and save',async()=>{const v=inp.value.trim();if(!v)return;
      const r=await projDo('tok',()=>projApi('/api/projects/github/token','POST',{token:v}));if(r)projGhDone(r.login)},{size:'sm'}))];
  if(d.is_admin&&c.way!=='web'){
    const id=kInput({placeholder:'Client ID (starts with Iv)',label:'Client ID'});id.spellcheck=false;
    kids.push(kField('Or the client ID of a GitHub app you already have, with Device Flow on',id),
      kBar({},kBtn('Use this app',async()=>{const v=id.value.trim();if(v)await projDo('app',()=>projApi('/api/projects/github/app','PUT',{client_id:v}))},{size:'sm'})));
  }
  return kFold('Use a token instead',{},...kids);
}
/* the tab is opened at the tap, or the browser calls it a pop-up */
function projConnect(){
  const c=PROJ.d.connections.github;PROJ.gh=PROJ.gh||{};
  if(c.way==='code'){const t=window.open('about:blank','_blank');return projSignIn(t)}
  window.open('/api/projects/github/go','_blank');PROJ.gh.waiting=true;projPaint();projGhWatch(Date.now()+15*60000);
}
/* a tab on another screen, or a lost message: ask now and then as well */
function projGhWatch(until){
  clearTimeout(PROJ.ghT);
  PROJ.ghT=setTimeout(async()=>{
    if(!PROJ.gh||!PROJ.gh.waiting||Date.now()>until||!projBody())return;
    await projLoad();const c=((PROJ.d||{}).connections||{}).github||{};
    if(c.connected&&!c.pick)projGhDone(c.login);else projGhWatch(until);
  },4000);
}
async function projGhHeard(){
  const was=(((PROJ.d||{}).connections||{}).github||{}).connected;
  if(!projBody())return;
  await projLoad();if(PROJ.vers&&PROJ.view==='one')projVersLoad();
  const c=((PROJ.d||{}).connections||{}).github||{};if(c.connected&&!was&&!c.pick)projGhDone(c.login);
}
function projGhOn(c,d,inWizard){
  const acc=c.accounts||[],rows=[
    kRow({lead:kMark('k_git','#24292f','sm'),title:'Connected as '+c.login,
      sub:c.how==='app'?'It renews by itself. Bento reaches only the repositories you chose.':c.how==='token'?'With a token, kept in your vault.':'New projects get a repository there.',
      meta:[kBtn('Disconnect',async()=>{if(!await osConfirm('Disconnect GitHub?','Bento forgets the sign-in. Your repositories are left as they are.'))return;
        await projDo('github-off',()=>projApi('/api/projects/github','DELETE'))},{size:'sm'})]})];
  if(c.how==='app')rows.push(kRow({lead:kMark('folder','#6d5bd0','sm'),title:c.pick?'Choose the repositories Bento may use':'Repositories',
    sub:c.pick?'One step is left, on GitHub\'s page.':acc.map(a=>(a.all?'Every one of ':'The ones you chose of ')+a.login+'\'s').join(', ')+'.',
    meta:[kBtn(c.pick?'Choose repositories':'Change',null,{href:c.pick||acc.length!==1?'/api/projects/github/go?more=1':acc[0].url,out:true,size:'sm',kind:c.pick?'primary':''})]}));
  if(!inWizard)rows.push(kRow({lead:kMark('k_puzzle',c.mcp?'#16a34a':'#24292f','sm'),title:'GitHub\'s own tools for your agents',sub:'Issues, reviews and actions, with this sign-in.',
    meta:[c.mcp?kChip('Set up','ok'):kBtn('Add them',projGhMcp,{size:'sm'})]}));
  return kSec({title:'GitHub'},kList(rows),inWizard||c.pick?null:projKeep(d.keep||{},c));
}
/* Files and memory in a private repository of theirs: off until they choose it */
function projKeep(k,c){
  const f=PROJ.keep=PROJ.keep||{files:true,memory:true,name:'my-bento',repo:''},open=PROJ.keepOpen;
  const gone=kFold('Bring files and memory to this computer',{},kText('From the repository another Bento of yours kept them in. What is here already stays as it is.'),(()=>{
    const i=kInput({placeholder:c.login+'/my-bento',value:k.repo||'',label:'Repository'});
    return kStack(kField('Repository',i),kBar({},kBtn('Bring them here',async()=>{const v=i.value.trim();if(!v)return;const r=await projDo('back',()=>projApi('/api/github/keep/back','POST',{repo:v}));
      if(r)toast('\u2713 '+kCount(r.files,'file','files')+', '+kCount(r.memories,'memory','memories')+' and '+kCount(r.facts,'fact','facts')+' came back.')},{size:'sm'})))})());
  if(k.on&&!open){
    const what=[k.files?'your files':'',k.memory?'what it remembers':''].filter(Boolean).join(' and ');
    const left=k.left_out||[];
    return kCard({mark:{icon:'shield',tint:'#16a34a'},title:'Your files and memory are kept',sub:'Bento keeps '+what+' in '+k.repo+(k.at?', last saved '+jobAgo(k.at):'')+'.'},
      k.error?kNote(k.error,'err'):null,
      left.length?kFold(kCount(left.length,'file is','files are')+' left out',{},kList(left.map(x=>({title:x.file,sub:x.why})))):null,
      kBar({},kBtn('Save now',async()=>{const r=await projDo('keep',()=>projApi('/api/github/keep/save','POST',{}));if(r)toast(r.files||r.memory||r.removed?'\u2713 Saved on GitHub':'\u2713 Everything is there already')},{size:'sm'}),
        kBtn('See every version',null,{href:k.versions_url,out:true,size:'sm'}),kBtn('Change',()=>{PROJ.keepOpen=true;PROJ.keep={files:k.files,memory:k.memory,name:'my-bento',repo:k.repo};projPaint()},{size:'sm',kind:'quiet'}),
        kBtn('Stop',async()=>{if(await osConfirm('Stop keeping them on GitHub?','What is in the repository stays there.'))projDo('keep',()=>projApi('/api/github/keep','PUT',{on:false}))},{size:'sm',kind:'quiet'})));
  }
  const name=kInput({value:f.name,label:'Name of the repository',on:v=>{f.name=v}});
  const b=kBtn(k.on?'Save':'Start keeping them',async()=>{
    const r=await projDo('keep',()=>projApi('/api/github/keep','PUT',{on:true,files:f.files,memory:f.memory,repo:f.repo,new:f.repo?'':f.name.trim()}));
    if(r){PROJ.keepOpen=false;toast('\u2713 Saving them now. Every change is a version there.');projLoad()}},{kind:'primary'});b.dataset.pj='keep';
  const mine=(PROJ.repos||[]).filter(r=>r.private);
  return kCard({mark:{icon:'shield',tint:'#6d5bd0'},title:'Keep your files and memory there too',sub:'In a private repository of yours, as files you can read. Every change is a version you can go back to.'},
    kCheck('My files (the workspace)',f.files,v=>{f.files=v}),kCheck('What Bento remembers',f.memory,v=>{f.memory=v}),
    kField('Where',kSelect([{value:'',label:'A new private repository'},...mine.map(r=>({value:r.full,label:r.full}))].concat(f.repo&&!mine.some(r=>r.full===f.repo)?[{value:f.repo,label:f.repo}]:[]),f.repo,v=>{f.repo=v;projPaint()})),
    f.repo?null:kField('Its name',name),
    kText('GitHub can read what is in a private repository. Chats, passwords and settings never go.'),
    kBar({},b,open?kBtn('Cancel',()=>{PROJ.keepOpen=false;projPaint()},{kind:'quiet'}):null),k.on?null:gone);
}
function projGhDone(login){PROJ.gh=null;PROJ.device=null;PROJ.repos=null;toast('\u2713 Connected to GitHub'+(login?' as '+login:''));projPaint();projRepos()}
async function projGhMcp(){
  const r=await projDo('ghmcp',()=>projApi('/api/projects/github/mcp','POST',{}));
  if(r)toast('\u2713 Your agents have GitHub\'s tools ('+r.name+'). Each call still goes through your permissions.');
}
async function projSignIn(tab){
  try{PROJ.device=await projApi('/api/projects/github/start','POST',{});if(tab)tab.location=PROJ.device.verification_uri}catch(e){if(tab)tab.close();toast(e.message,{kind:'err'});return}
  projPaint();
  const tick=async()=>{
    if(!PROJ.device)return;
    let r;try{r=await projApi('/api/projects/github/poll','POST',{})}catch(e){r={state:'error',words:e.message}}
    if(r.state==='waiting'){setTimeout(tick,(PROJ.device.interval||5)*1000);return}
    PROJ.device=null;
    if(r.state==='done'){if(r.pick){PROJ.gh=null;toast('Signed in. Now choose the repositories.')}else projGhDone(r.login)}else toast(r.words||'Signing in to GitHub stopped',{kind:'err'});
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
    files:gh?'new':'local',repo:'',private:true,autonomy:'previews',making:false,step:kid?1:0,leaveOut:[],extra:[]};
  PROJ.add=null;
  projPaint();
}
var PROJ_PLAN_T=0;
function projPlanSoon(){clearTimeout(PROJ_PLAN_T);PROJ_PLAN_T=setTimeout(projPlan,300)}
function projSpec(){
  const f=PROJ.form;
  return {name:f.name,title:f.title,kind:f.kind,brief:{goal:f.goal,audience:f.audience},for_goal:f.goalId||'',
    team:f.team==='new'?{mode:'new',leave_out:f.leaveOut,extra:f.extra}
      :{mode:'existing',company:f.company,add_people:f.addPeople,leave_out:f.leaveOut,extra:f.extra},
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
      kField('Who it\'s for',kInput({placeholder:'Small teams who lose track of notes',value:f.audience,on:v=>{f.audience=v}})),
      (d.goals||[]).length?kField('Which goal is it for?',projGoalPick(f.goalId,v=>{f.goalId=v}),'Its page and the goal\'s then show each other.'):null)),nav);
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
    if(f.extra.length)team.append(kList(f.extra.map((x,i)=>kRow({lead:projExtraFace(x),title:projExtraTitle(x),sub:projExtraSub(x),
      meta:[kBtn('Remove',()=>{f.extra.splice(i,1);projPaint()},{size:'sm',kind:'quiet',icon:'x'})]}))));
    const kept=(k.departments||[]).reduce((n,dp)=>n+dp.people.filter(x=>!f.leaveOut.includes(x.name)).length,0);
    next.disabled=f.team==='new'&&!kept&&!f.extra.length;
    const add=projAddForm((k.departments||[]).map(dp=>dp.name),[],spec=>{f.extra.push(spec);PROJ.add=null;projPaint()});
    page.append(kSec({title:'Who works on it',sub:cos.length?'Its own company, or people added to one you have. Leave anyone out, or add someone.':'You have no company yet, so it gets one of its own. Leave anyone out, or add someone.'},team),
      kSec({title:'Add someone',sub:'A role Bento knows, one you describe, or one of your agents.'},add));
    if(next.disabled)page.append(kNote('Keep at least one person on the team, or add one.','warn'));
    page.append(nav);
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
    title:a.id==='previews'?'Its own files, branches and pull requests':'Everything asks',body:a.words})),f.autonomy,v=>{f.autonomy=v;projPaint();projPlanSoon()},220)));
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
  const f=PROJ.form,rows=[];
  (k.departments||[]).forEach(dp=>dp.people.forEach(x=>{
    const out=f.leaveOut.includes(x.name);
    rows.push(kRow({lead:kFace(avatarSrc(x.name)),title:x.title,sub:out?'Left out':dp.name,
      meta:[out?kBtn('Put back',()=>{f.leaveOut=f.leaveOut.filter(n=>n!==x.name);projPaint()},{size:'sm'})
        :kBtn('Leave out',()=>{f.leaveOut.push(x.name);projPaint()},{size:'sm',kind:'quiet',icon:'x'})]}));
  }));
  return kList(rows);
}
function projRole(id){return ((PROJ.d&&PROJ.d.roles)||[]).find(r=>r.role===id)||{}}
function projExtraFace(x){return kFace(avatarSrc(x.agent||x.role||x.title||'teammate'))}
function projExtraTitle(x){return x.agent?'@'+x.agent:x.role?projRole(x.role).title||x.role:x.title}
function projExtraSub(x){
  const first=((projKind((PROJ.form||{}).kind).departments||[])[0]||{}).name;
  const where=x.department||(x.role?projRole(x.role).department:'')||first||'its first department';
  return (x.agent?'Yours':x.role?'A role from '+(projRole(x.role).kind||'Bento'):'A role you described')+' · '+where;
}
/* add someone: a role Bento knows, one you describe, or one of your agents. `onAdd(spec)` gets
   {role}|{title,about}|{agent} with a department; the form's state is PROJ.add, kept across repaints */
function projAddForm(depts,taken,onAdd){
  const a=PROJ.add=PROJ.add||{how:'role',role:'',title:'',about:'',agent:'',department:''};
  const c=kCard({});
  c.append(kSeg([{value:'role',label:'A role'},{value:'new',label:'Describe one'},{value:'agent',label:'One of your agents'}],a.how,v=>{a.how=v;projPaint()}));
  const go=kBtn('Add to the team',()=>{
    const spec={department:a.department};
    if(a.how==='role')spec.role=a.role;else if(a.how==='new'){spec.title=a.title.trim();spec.about=a.about.trim()}else spec.agent=a.agent;
    onAdd(spec);
  },{kind:'primary',icon:'plus'});
  const ready=()=>{go.disabled=!(a.how==='role'?a.role:a.how==='new'?a.title.trim():a.agent)};
  if(a.how==='role'){
    const roles=(PROJ.d.roles||[]);
    c.append(kField('Role',kSelect([{value:'',label:'Choose a role'}].concat(roles.map(r=>({value:r.role,label:r.title+' · '+r.kind}))),a.role,v=>{a.role=v;projPaint()}),a.role?projRole(a.role).about:''));
  }else if(a.how==='new'){
    c.append(kField('What they are',kInput({placeholder:'Copywriter',value:a.title,max:60,on:v=>{a.title=v;ready()}})),
      kField('What they do',kInput({rows:2,placeholder:'You write every caption and headline, short and in our voice.',value:a.about,max:400,on:v=>{a.about=v}}),
        'This becomes their soul. You can change it later in Agents.'));
  }else{
    const mine=(PROJ.d.agents||[]).filter(x=>!taken.map(t=>t.toLowerCase()).includes(x.name.toLowerCase()));
    c.append(kField('Agent',kSelect([{value:'',label:mine.length?'Choose one of your agents':'You have no agents of your own yet'}].concat(mine.map(x=>({value:x.name,
      label:'@'+x.name+(x.company?' (in '+x.company+(x.department?', '+x.department:'')+')':'')}))),a.agent,v=>{a.agent=v;projPaint()}),
      a.agent&&(mine.find(x=>x.name===a.agent)||{}).company?'They move into this project\'s company.':''));
  }
  const usual=a.how==='role'&&a.role?projRole(a.role).department:'';
  c.append(kField('Department',kSelect([{value:'',label:usual?'Their usual one ('+usual+')':'The first one'+(depts[0]?' ('+depts[0]+')':'')}]
    .concat(depts.map(n=>({value:n,label:n}))),a.department,v=>{a.department=v})));
  c.append(kBar({end:true},go));
  ready();
  return c;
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
var PROJ_TABS=[['overview','Overview'],['team','Team'],['knowledge','Knowledge'],['extensions','Extensions'],['missions','Missions'],['code','Versions']];
function projOne(page){
  const p=PROJ.one;
  if(!p||p.error){page.append(kHead({back:{label:'Projects',on:projBack},title:PROJ.name}),p?kNote(p.error,'err'):kText('loading…'));return}
  const co=p.company||{};
  const acts=[p.site?kBtn('Open its page',null,{href:p.site_url||projUrl(p.name,'/site/'),kind:'primary',out:true}):null,kBtn('Open in Chat',()=>projChat(p.name,''),{icon:'k_chat'}),
    kBtn('Edit',()=>projEditSheet(p),{icon:'k_edit'}),kBtn('Delete',()=>projDeleteSheet(p),{kind:'quiet',icon:'k_trash'})].filter(Boolean);
  const head=kHead({back:{label:'Projects',on:projBack},say:true,pic:projPic(p),eyebrow:(p.title||p.name)+' \u00b7 '+p.kind_label,
    title:projStands(p),sub:(p.brief||{}).goal||p.line||'',actions:acts,
    facts:[p.goal?kBtn(p.goal.title,()=>goalOpen(p.goal.id),{size:'sm',icon:'k_flag'}):null,co.name?((co.made?'Its own company: ':'In ')+co.name):'No company',kCount((p.team||[]).length,'person','people'),
      (p.knowledge||{}).memories?kCount(p.knowledge.memories,'thing it knows','things it knows'):null,p.repo?p.repo:'Repository on this computer'].filter(Boolean)}),broken=p.broken?kNote('Stopped while being made: '+p.broken+'. What was made is kept.','warn'):null;
  const n={team:(p.team||[]).length,extensions:(p.extensions||[]).length,missions:(p.missions||[]).length};
  /* its chat, right here: the same conversation as Chat's Projects tab. Beside every tab on a wide
     window, its own tab on a narrow one. The panel is made once per conversation and moved into
     each repaint, because making it again replays the whole thread. */
  const body=projBody(),wide=!!body&&body.clientWidth>=1000;
  const tabs=(wide?[]:[['chat','Chat']]).concat(PROJ_TABS);
  if(wide&&PROJ.tab==='chat')PROJ.tab='overview';
  const main=kStack();
  // beside a chat the heading is part of the page's own column, which scrolls by itself
  (wide?main:page).append(...[head,broken].filter(Boolean));
  main.append(kTabs(tabs.map(([id,l])=>({id,label:l,n:n[id]})),PROJ.tab,id=>{PROJ.tab=id;PROJ.briefDirty=false;projPaint()}));
  if(PROJ.tab==='chat')main.append(projChatBox(p,560));
  else ({overview:projOverview,team:projTeam,knowledge:projKnowledge,extensions:projExtensions,missions:projMissions,code:projCode}[PROJ.tab]||projOverview)(main,p);
  page.append(wide?kBeside(main,projChatBox(p,680),projPaint):main);
}
function projChatBox(p,height){
  if(!p.chat)return kCard({mark:{icon:'k_chat',tint:p.tint},title:'Talk to the team here',sub:'The same chat as Chat\'s Projects tab. Its first message asks what the team needs to know.'},
    kBar({},kBtn('Start the chat',async()=>{await projDo('chat',()=>projApi(projUrl(p.name,'/chat'),'POST',{}))},{kind:'primary',icon:'k_chat'})));
  if(!PROJ.chatEl||PROJ.chatCid!==p.chat){
    PROJ.chatEl=kChat(projWin(),p.chat,p.title||p.name,height,'Talk to the team…');PROJ.chatCid=p.chat;
  }
  PROJ.chatEl.style.setProperty('--h',height+'px');
  kChatBack(PROJ.chatEl);return PROJ.chatEl;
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
  if(p.site)look=null;            // it is at the top of this page already, with a button that opens it
  else if(p.code){
    look=kSec({title:'What it built'},kEmpty({icon:'k_layout',title:'Nothing built to look at yet',
      body:p.preview_path?('When the team builds it, the page shows here.'+(p.build?' Built with: '+p.build+'.':'')):'This kind has no page to look at here.',
      action:kBtn('Ask the team to build it',()=>projChat(p.name,'Build the project and tell me when the page is ready to look at.'),{kind:'primary'})}));
  }else{
    look=kSec({title:'Its work'},kEmpty({icon:'k_book',title:'Plans, drafts and reports',body:'They are files in its repository, one commit each.',
      action:kBtn('See the files',()=>{PROJ.tab='code';projPaint()})}));
  }
  if(look)page.append(kSplit('1.15fr',brief,look));

  const ex=p.extensions||[],on=(p.missions||[]).filter(m=>m.enabled).length;
  /* the goal it works towards, and what was made for it wherever it was asked for */
  const goals=(PROJ.d||{}).goals||[],has=belongsRows({apps:p.apps,missions:p.missions,schedules:p.schedules},{tint:p.tint,
    off:a=>projDo('app-off',()=>projApi(projUrl(p.name,'/link'),'PUT',{drop_app:a.id}))});
  const mine=new Set((p.apps||[]).map(a=>a.id)),apps=((PROJ.d||{}).apps||[]).filter(a=>!mine.has(a.id));
  const goal=kSec({title:'The goal it works towards'},p.goal?kList([kRow({lead:kMark('k_flag',p.tint,'sm'),title:p.goal.title,sub:p.goal.due?'By '+(p.goal.due_words||p.goal.due):'',on:()=>goalOpen(p.goal.id)})]):null,
      goals.length?kField(p.goal?'Work towards another':'Pick one of your goals',projGoalPick(p.goal?p.goal.id:'',v=>projDo('goal',()=>projApi(projUrl(p.name,'/link'),'PUT',{goal:v})))):kText('You keep no goals yet. Say what you want to reach in Goals, and link it here.')),
      made=kSec({title:'What was made for it',sub:has.length?'Apps, missions and schedules, wherever you asked for them.':''},
      has.length?kList(has):kText('Ask in its chat for a tool or a daily check. What gets made shows here.'),
      apps.length?kBar({},kSelect([{value:'',label:'Add an app you have'},...apps.map(a=>({value:a.id,label:a.name}))],'',v=>{if(v)projDo('app-on',()=>projApi(projUrl(p.name,'/link'),'PUT',{add_app:v}))})):null);
  page.append(look?kSplit('1fr',goal,made):kSplit('1.15fr',brief,kStack(goal,made)));
  page.append(kGrid(170,
    kStat(String((p.team||[]).length),'people on it',()=>{PROJ.tab='team';projPaint()}),
    kStat(ex.filter(e=>e.added).length+' of '+ex.length,'extensions set up',()=>{PROJ.tab='extensions';projPaint()}),
    kStat(String((p.knowledge||{}).memories||0),'things it knows',()=>{PROJ.tab='knowledge';projPaint()}),
    kStat(on+' of '+(p.missions||[]).length,'missions on',()=>{PROJ.tab='missions';projPaint()})));
}

function projTeam(page,p){
  const co=p.company||{};
  const rows=(p.team||[]).map(t=>kRow({lead:kFace(avatarSrc(t.name),true),title:'@'+t.name,
    sub:[t.title,t.department,t.made?'made for it':''].filter(Boolean).join(' · ')||'agent',
    meta:[kBtn('Open',()=>{if(typeof agentEdit==='function')agentEdit(t.name)},{size:'sm',kind:'quiet'}),
      kBtn('Take off',async()=>{
        if(!await osConfirm('Take @'+t.name+' off '+(p.title||p.name)+'?',co.made?'They leave its company too, and stay one of your agents.':'They stay one of your agents and in '+(co.name||'their company')+'.',{confirmText:'Take off'}))return;
        const r=await projDo('off',()=>projApi(projUrl(p.name,'/team/'+encodeURIComponent(t.name)),'DELETE'));if(r)toast(r.words);
      },{size:'sm',kind:'quiet',icon:'x'})]}));
  page.append(kSec({title:co.name?(co.made?'Its own company, '+co.name:'Working in '+co.name):'Its team',
    sub:'Ordinary agents in an ordinary company. Open one to change its brain, tools or soul.',actions:[kBtn('Open the Office',()=>openApp('office'),{size:'sm'})]},
    rows.length?kList(rows):kEmpty({icon:'team',title:'Nobody is on it yet',body:'Add someone below.'})));
  if(!co.name){page.append(kNote('It has no company yet, so there\'s nowhere to seat anybody.','warn'));return}
  page.append(kSec({title:'Add someone',sub:'They sit in '+co.name+' and hear the project\'s brief.'},
    projAddForm(p.departments||[],(p.team||[]).map(t=>t.name),spec=>projTeamAdd(p,spec,false))));
}
async function projTeamAdd(p,spec,move){
  let r;
  try{r=await projApi(projUrl(p.name,'/team'),'POST',{...spec,move})}
  catch(e){
    const m=/works in (.+?)\. Move them/.exec(e.message||'');
    if(m&&!move&&await osConfirm('Move @'+spec.agent+' from '+m[1]+'?','They leave '+m[1]+' and work on '+(p.title||p.name)+'.',{confirmText:'Move them'}))return projTeamAdd(p,spec,true);
    if(!m)toast(e.message,{kind:'err'});
    return;
  }
  PROJ.add=null;toast('✓ @'+r.agent+' is on the team, in '+r.department);projLoad();
}

function projKnowledge(page,p){
  const k=p.knowledge||{};
  const t=kInput({rows:3,placeholder:'Something the team should know: a decision, a fact, a link'});
  page.append(kSec({title:'What it knows',sub:'This project\'s own memory: what its agents learn here, and what you add. It stays out of your other work.'},
    kGrid(170,kStat(String(k.memories||0),'memories'),kStat(String(k.facts||0),'facts in its graph',()=>openApp('profile'))),
    kCard({},kField('Add something',t),kBar({},kBtn('Add it',async()=>{const v=t.value.trim();if(!v)return;
      await projDo('know',()=>projApi(projUrl(p.name,'/knowledge'),'POST',{text:v}));toast('✓ Added to what it knows')},{kind:'primary'})))));
  /* its graph: the facts filed in its space, drawn by the Graph page's own drawing (17b-kg.js) */
  const g=PROJ.kg&&PROJ.kg.name===p.name?PROJ.kg:(PROJ.kg={name:p.name,d:null,sel:''});
  if(g.d&&g.n!==(k.facts||0))g.d=null;           // the facts changed since it was drawn
  g.n=k.facts||0;
  const holder=kStack();
  page.append(kSec({title:'How it connects',sub:'The people, tools and things this project\'s facts name. Tap one to see what it joins.',
    actions:[kBtn('All of it in Profile',()=>{openApp('profile');setTimeout(()=>{if(typeof profileSetTab==='function')profileSetTab(2)},80)},{size:'sm'})]},holder));
  const paint=()=>{
    const d=g.d;
    if(!d){holder.replaceChildren(kText('loading…'));return}
    if(d.error){holder.replaceChildren(kNote(d.error,'err'));return}
    if(!(d.facts||[]).length){holder.replaceChildren(kEmpty({icon:'k_graph',title:'No facts yet',
      body:'They come as the team works and as you chat about it. What you add above is read into the graph too.',
      action:kBtn('Fill from memory',async()=>{await kgFill();g.d=null;projPaint()},{kind:'primary'})}));return}
    const sel=(d.nodes||[]).find(n=>n.id===g.sel);
    const facts=sel?(d.facts||[]).filter(f=>f.s.toLowerCase()===sel.id||f.o.toLowerCase()===sel.id):(d.facts||[]);
    holder.replaceChildren(kgGraphBox(g,420,()=>paint()),
      kSec({title:sel?sel.name:'Its facts',sub:sel?kCount(sel.degree,'connection','connections'):'Newest first.'},kgFactList(facts,sel?40:20)));
  };
  paint();
  if(!g.d)projApi('/api/kg/view?project='+encodeURIComponent(p.name)).then(d=>{g.d=d;g.pos=null;g.cam=null;if(PROJ.tab==='knowledge')paint()},
    e=>{g.d={error:e.message};paint()});
  (k.recent||[]).length&&page.append(kSec({title:'Its memories',sub:'Newest first.'},
    kList((k.recent||[]).map(m=>kRow({lead:kMark('k_book',p.tint,'sm'),title:m.text})))));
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
  const sch=belongsRows({schedules:p.schedules},{tint:p.tint});
  if(sch.length)page.append(kSec({title:'Schedules',sub:'Asked for in its chat. Each run hears the brief.'},kList(sch)));
}
/* Which of your goals this is for; none is an answer. */
function projGoalPick(id,on){return kSelect([{value:'',label:'No goal'},...((PROJ.d||{}).goals||[]).map(g=>({value:g.id,label:g.title}))],id||'',on)}
/* A new project for one goal: the wizard, with the goal already chosen. */
async function projStartFor(g){
  openApp('projects');await projLoad();projStartNew();
  PROJ.form.goalId=g.id;projPaint();
}

/* Every change its team made, newest first: what was asked for, who did it, what changed, and one press to go back */
async function projVersLoad(){
  const n=PROJ.name;try{const v=await projApi(projUrl(n,'/versions'));if(PROJ.name!==n)return;PROJ.vers={name:n,...v}}catch(e){PROJ.vers={name:n,versions:[],error:e.message}}
  projPaint();
}
async function projVers(what,extra,said){const r=await projDo('vers',()=>projApi(projUrl(PROJ.name,'/versions'),'POST',{do:what,...extra}));if(r){if(said)toast(typeof said==='function'?said(r):said);await projVersLoad()}return r}
async function projVersShow(v){
  const box=kStack(kText('loading\u2026')),sh=kSheet({title:v.asked||v.title,sub:jobAgo(v.at)+(v.who?' \u00b7 '+v.who:''),wide:true,actions:[kBtn('Go back to this',()=>{sh.close();projVersBack(v)},{kind:'primary'})]},box);
  try{const d=await projApi(projUrl(PROJ.name,'/versions/'+v.id));
    box.replaceChildren(kList(d.files.map(f=>({title:f.file,sub:f.added==null?'A picture or another file without lines':'+'+f.added+' \u2212'+f.removed}))),d.diff?kFold('The lines',{},kCode(d.diff+(d.more?'\n\u2026':''))):kText('No lines to show.'))
  }catch(e){box.replaceChildren(kNote(e.message,'err'))}
}
async function projVersBack(v){
  if(await osConfirm('Go back to this version?','The files become what they were then. What is here now is kept as a version first, so you can come back to it.',{confirmText:'Go back'}))projVers('back',{id:v.id},r=>'\u2713 '+r.words);
}
function projCode(page,p){
  const V=PROJ.vers&&PROJ.vers.name===p.name?PROJ.vers:null,gh=PROJ.d.connections.github;
  if(!V){projVersLoad();page.append(kText('loading\u2026'));return}
  const rows=(V.versions||[]).map((v,i)=>kRow({lead:kMark(i?'k_git':'check',i?p.tint:'#16a34a','sm'),title:v.asked||v.title,
    sub:[v.asked?v.title:'',v.who,jobAgo(v.at),i?'':'What is here now'].filter(Boolean).join(' \u00b7 '),
    meta:[p.repo?kChip(v.sent?'On GitHub':'Here only',v.sent?'ok':''):null,kBtn('See',()=>projVersShow(v),{size:'sm'}),i?kBtn('Go back',()=>projVersBack(v),{size:'sm',kind:'quiet'}):null].filter(Boolean)}));
  const left=V.left_out||[];
  page.append(kSec({title:'Every version',sub:p.versions_off?'Bento keeps one when you press Keep a version.':'Bento keeps one a moment after the files change, whoever changed them.',
      actions:[V.waiting?kBtn('Keep a version',()=>projVers('keep',{},'\u2713 Kept'),{size:'sm'}):null,p.repo&&V.behind?kBtn('Get the latest',()=>projVers('latest',{},r=>'\u2713 '+kCount(r.changes,'change','changes')+' came in from GitHub'),{size:'sm'}):null].filter(Boolean)},
    V.waiting?kNote(kCount(V.waiting,'file has','files have')+' changed since the last version.'):null,
    left.length?kNote('Left out: '+left.slice(0,3).map(x=>x.file+' ('+x.why+')').join(', ')+(left.length>3?' and '+(left.length-3)+' more':'')+'.','warn'):null,
    rows.length?kList(rows):kEmpty({icon:'k_git',title:'No versions yet'}),
    kCheck('Keep a version after each change',!p.versions_off,v=>projVers('auto',{on:v}))));
  if(p.repo){
    const prs=p.pulls||[],kids=[];
    if(p.github_error)kids.push(kNote(p.github_error,'err'));
    if(V.send_error)kids.push(kNote('Not sent to GitHub: '+V.send_error,'warn'));
    kids.push(prs.length?kList(prs.map(pr=>kRow({lead:kMark('k_git','#24292f','sm'),title:'#'+pr.number+' '+pr.title,sub:pr.head,
      meta:pr.url?[kBtn('Open',null,{href:pr.url,size:'sm',out:true})]:[]}))):kText('No open pull requests. Versions go on the branch '+(V.branch||'')+', and '+(V.main||'main')+' changes when you merge.'));
    page.append(kSec({title:'On GitHub',sub:p.repo,actions:[kBtn('Open',null,{href:p.repo_url,out:true,size:'sm'}),kBtn('Get the latest',()=>projVers('latest',{},r=>r.changes?'\u2713 '+kCount(r.changes,'change','changes')+' came in':'\u2713 You have the latest'),{size:'sm'}),
      (V.versions||[]).some(v=>!v.sent)?kBtn('Send to GitHub',()=>projVers('send',{},'\u2713 On GitHub'),{size:'sm'}):null].filter(Boolean)},...kids));
  }else page.append(gh.connected?kSec({title:'On this computer only',sub:p.github_note||'Put it in a private repository on GitHub, with every version so far.'},
      kBar({},kBtn('Put it on GitHub',()=>projVers('github',{},r=>'\u2713 It\u2019s at '+r.repo),{kind:'primary',icon:'k_git'}))):projGitHub(true));
  page.append(kSec({title:'What may go ahead on its own',sub:p.autonomy_words},
    kSeg((PROJ.d.autonomy||[]).map(a=>({value:a.id,label:a.id==='previews'?'Its own files, branches and pull requests':'Everything asks'})),p.autonomy,
      v=>projDo('aut',()=>projApi(projUrl(p.name,'/autonomy'),'PUT',{autonomy:v})))),kFold('Where its files are',{},kText(p.folder)));
}

/* change what it's called on screen and its brief; the folder and the repository keep the name */
function projEditSheet(p){
  const b=p.brief||{},v={title:p.title||'',goal:b.goal||'',audience:b.audience||'',notes:b.notes||''};
  const save=kBtn('Save',async()=>{sh.close();await projDo('edit',()=>projApi(projUrl(p.name),'PUT',v));toast('✓ Saved. The team hears it from their next step.')},{kind:'primary'});
  const sh=kSheet({title:'Edit '+(p.title||p.name),sub:'Its folder and repository stay '+p.name+'.',
    actions:[kBtn('Cancel',()=>sh.close(),{kind:'quiet'}),save]},
    kField('Name',kInput({value:v.title,max:60,on:x=>{v.title=x}})),
    kField('Goal',kInput({rows:2,value:v.goal,max:300,on:x=>{v.goal=x}})),
    kField('Who it\'s for',kInput({value:v.audience,max:300,on:x=>{v.audience=x}})),
    kField('Notes for the team',kInput({rows:4,value:v.notes,max:2000,on:x=>{v.notes=x}})));
}
/* delete: what always goes, what the person may tick, and what is never touched, before the button */
function projDeleteSheet(p){
  const r=p.removable||{},t={people:false,folder:false,knowledge:false};
  const kids=[kNote('Its missions, settings and permissions go.'+(r.repo?' The GitHub repository '+r.repo+' is never touched.':''),'')];
  if((r.people||[]).length||r.company){
    const words=r.people.length?('Also remove the '+kCount(r.people.length,'person','people')+' made for it'+(r.company?' and its company, '+r.company:'')):('Also remove its company, '+r.company);
    kids.push(kCheck(words,false,x=>{t.people=x}));
    if(r.company_open)kids.push(kText(r.company+' is the company open now, so it stays: open another first to remove it.'));
  }
  kids.push(kCheck('Also delete its folder on this computer',false,x=>{t.folder=x}));
  if(r.folder)kids.push(kText(r.folder));
  if(r.knowledge)kids.push(kCheck(r.knowledge_shared?'Also forget what it knows (only once its company is removed too)':'Also forget what it knows',false,x=>{t.knowledge=x}));
  const go=kBtn('Delete '+(p.title||p.name),async()=>{
    sh.close();
    const q='?people='+(t.people?1:0)+'&folder='+(t.folder?1:0)+'&knowledge='+(t.knowledge?1:0);
    const res=await projDo('del',()=>projApi(projUrl(p.name,q),'DELETE'));
    if(res){toast('✓ Deleted '+(p.title||p.name)+(res.left&&res.left.length?'. Kept: '+res.left.join(', '):''));projBack()}
  },{kind:'danger',icon:'k_trash'});
  const sh=kSheet({title:'Delete '+(p.title||p.name)+'?',sub:'Choose what goes with it.',actions:[kBtn('Cancel',()=>sh.close(),{kind:'quiet'}),go]},...kids);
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
