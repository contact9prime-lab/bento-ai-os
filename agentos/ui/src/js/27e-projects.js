/* ================= Projects: something you want to make, with a team, knowledge, git and extensions ======
   The page of agentos/projects.py. Three views over one answer (/api/projects):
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
  repos:null,device:null,seq:0,briefDirty:false};
var PROJ_GLYPH={app:'◧',web:'◎',phone:'▯',server:'▤',camera:'◉',megaphone:'◢',spark:'✦'};

function projWin(){return (winsOf('projects')||[])[0]}
function projBody(){const w=projWin();return w&&w.el.querySelector('.wbody')}
function pe(t,c,x){const e=document.createElement(t);if(c)e.className=c;if(x!==undefined&&x!==null)e.textContent=String(x);return e}
function pbtn(label,fn,cls){const b=pe('button',cls||'endbtn',label);b.type='button';b.onclick=fn;return b}
function plink(label,href){const a=pe('a','pj-link',label);a.href=href;a.target='_blank';a.rel='noopener noreferrer';return a}
async function projApi(path,method,body){
  const o={method:method||'GET'};
  if(body!==undefined){o.headers={'Content-Type':'application/json'};o.body=JSON.stringify(body)}
  return apiJSON(path,o);
}
function projKind(id){return ((PROJ.d&&PROJ.d.kinds)||[]).find(k=>k.id===id)||{}}
function projMark(icon,tint,big){
  const m=pe('span','pj-mark'+(big?' big':''),PROJ_GLYPH[icon]||'◆');m.style.setProperty('--pj-c',tint||'var(--acc)');
  m.setAttribute('aria-hidden','true');return m;
}

async function renderProjects(body,w){
  stopWinTicks(w);
  body.style.cssText='padding:0;height:100%';
  if(!body.querySelector('.pj'))body.replaceChildren(pe('div','pj',''));
  await projLoad();
}
async function projLoad(){
  const seq=++PROJ.seq;
  try{
    const d=await projApi('/api/projects');
    if(seq!==PROJ.seq)return;
    PROJ.d=d;PROJ.err='';
    if(PROJ.view==='one'&&PROJ.name){
      PROJ.one=await projApi('/api/projects/'+encodeURIComponent(PROJ.name)).catch(e=>({error:e.message}));
    }
  }catch(e){PROJ.err=e.message}
  projPaint();
}
function projOpen(name,tab){PROJ.view='one';PROJ.name=name;PROJ.one=null;PROJ.tab=tab||'overview';PROJ.briefDirty=false;projLoad()}
function projBack(){PROJ.view='list';PROJ.name='';PROJ.briefDirty=false;projPaint()}

function projPaint(){
  const body=projBody();if(!body)return;
  const box=body.querySelector('.pj');if(!box)return;
  if(PROJ.briefDirty&&PROJ.view==='one'&&box.contains(document.activeElement))return;   // never repaint under somebody typing a brief
  const sc=box.scrollTop;
  box.replaceChildren();
  if(PROJ.err){box.append(pe('p','pj-err',PROJ.err));return}
  if(!PROJ.d){box.append(pe('p','mut pj-pad','loading…'));return}
  if(PROJ.view==='new')projNew(box);
  else if(PROJ.view==='one')projOne(box);
  else projList(box);
  box.scrollTop=sc;
}

/* ---- the list ---------------------------------------------------------------------------- */
function projList(box){
  const d=PROJ.d,rows=d.projects||[];
  const hero=pe('header','pj-hero');
  const h=pe('div','pj-h');
  h.append(pe('h2','','Projects'),pe('p','pj-sub','What you want to make, with a team that works on it, its own knowledge, a repository and the extensions it needs.'));
  hero.append(h,pbtn('＋ New project',()=>projStartNew(),'pact pj-new'));
  box.append(hero);
  if(!rows.length){
    const sec=pe('section','pj-sec');
    sec.append(pe('h3','','Start from what you want to make'));
    sec.append(projKinds(id=>projStartNew(id)));
    box.append(sec);
  }else{
    const sec=pe('section','pj-sec');sec.append(pe('h3','','Your projects'));
    const list=pe('div','pj-cards');rows.forEach(p=>list.append(projCard(p)));sec.append(list);
    box.append(sec);
  }
  box.append(projGitHub());
}

function projCard(p){
  const c=pe('button','pj-card');c.type='button';c.onclick=()=>projOpen(p.name);
  c.style.setProperty('--pj-c',p.tint||'var(--acc)');
  const t=pe('div','pj-card-t');t.append(projMark(p.kind_icon,p.tint));
  const nm=pe('div','pj-card-n');nm.append(pe('b','',p.title||p.name),pe('span','pj-card-k',p.kind_label||''));
  t.append(nm);c.append(t);
  const goal=(p.brief||{}).goal;
  c.append(pe('p','pj-card-g',goal||p.line||''));
  const ex=p.extensions||[],ready=ex.filter(e=>e.added&&e.status!=='error').length,on=(p.missions||[]).filter(m=>m.enabled).length;
  const facts=pe('div','pj-card-f');
  facts.append(pe('span','',pjCount((p.team||[]).length||(p.people||[]).length,'person','people')),
    pe('span','',(p.company||{}).name||'no company'),
    pe('span','',ex.length?(ready+'/'+ex.length+' extensions'):'no extensions'),
    pe('span','',on+' of '+(p.missions||[]).length+' missions on'));
  c.append(facts);
  if(p.broken)c.append(pe('p','pj-warn','Stopped while being made: '+p.broken));
  return c;
}

function projGitHub(){
  const d=PROJ.d,c=d.connections.github,wrap=pe('section','pj-sec pj-conn');
  wrap.append(pe('h3','','GitHub'));
  const gh=pe('div','pj-cc');
  if(c.connected){
    gh.append(pe('p','pj-ok','Connected as '+c.login+(c.how==='token'?' (a token in your vault)':'')));
    gh.append(pe('p','mut','New projects get a repository on GitHub, and the team opens pull requests there.'));
    gh.append(pbtn('Disconnect',async()=>{if(!await osConfirm('Disconnect GitHub?','The token is taken out of your vault. Your repositories are left as they are.'))return;
      await projDo('github-off',()=>projApi('/api/projects/github','DELETE'))}));
  }else if(PROJ.device){
    gh.append(pe('p','','Open GitHub and type this code:'));
    gh.append(pe('code','pj-code',PROJ.device.user_code));
    gh.append(plink('Open github.com/login/device',PROJ.device.verification_uri));
    gh.append(pe('p','mut','Waiting for you…'));
    gh.append(pbtn('Cancel',()=>{PROJ.device=null;projPaint()}));
  }else{
    gh.append(pe('p','mut','Without GitHub a project\'s repository stays on this computer. Connect it to push branches and open pull requests.'));
    const row=pe('div','pj-row');
    if(c.can_sign_in)row.append(pbtn('Sign in with GitHub',projSignIn,'pact'));
    row.append(pbtn('Paste a token',()=>projTokenBox(gh,c.token_page)));
    gh.append(row);
    if(!c.can_sign_in&&d.is_admin)gh.append(pbtn('Set up Sign in with GitHub for this machine',()=>projAppBox(gh),'pj-quiet'));
  }
  wrap.append(gh);
  return wrap;
}

function projTokenBox(card,page){
  if(card.querySelector('.pj-tok'))return;
  const f=pe('div','pj-tok');
  const dots=typeof CSS!=='undefined'&&CSS.supports&&CSS.supports('-webkit-text-security','disc');
  const inp=pe('input',dots?'secret-in':'');inp.type=dots?'text':'password';inp.autocomplete='new-password';
  inp.placeholder='Paste the token';inp.spellcheck=false;inp.setAttribute('data-1p-ignore','');inp.setAttribute('data-lpignore','true');
  const how=pe('p','mut','Make a fine-grained token on ');how.append(plink('GitHub',page),document.createTextNode('. It goes into your vault and nothing shows it again.'));
  f.append(how,inp,pbtn('Save',async()=>{const v=inp.value.trim();if(!v)return;
    await projDo('tok',()=>projApi('/api/projects/github/token','POST',{token:v}))},'pact'));
  card.append(f);inp.focus();
}
function projAppBox(card){
  if(card.querySelector('.pj-tok'))return;
  const f=pe('div','pj-tok');
  f.append(pe('p','mut','Register a GitHub OAuth app once for this machine (GitHub → Settings → Developer settings → OAuth Apps), tick Enable Device Flow, and paste its client ID. It is kept in the machine\'s vault and every account here signs in through it.'));
  const inp=pe('input','');inp.placeholder='Client ID (starts Ov23)';inp.spellcheck=false;
  f.append(inp,pbtn('Save',async()=>{await projDo('app',()=>projApi('/api/projects/github/app','PUT',{client_id:inp.value.trim()}))},'pact'));
  card.append(f);inp.focus();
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
  const g=pe('div','pj-kinds');
  (PROJ.d.kinds||[]).forEach(k=>{
    const b=pe('button','pj-kind'+(chosen===k.id?' on':''));b.type='button';b.onclick=()=>pick(k.id);
    b.style.setProperty('--pj-c',k.tint);b.setAttribute('aria-pressed',chosen===k.id?'true':'false');
    const top=pe('div','pj-kind-t');top.append(projMark(k.icon,k.tint),pe('b','',k.label));b.append(top);
    b.append(pe('span','pj-kind-l',k.line));
    const ul=pe('ul','');(k.uses||[]).forEach(u=>ul.append(pe('li','',u)));b.append(ul);
    if((k.extensions||[]).length)b.append(pe('small','mut','Uses '+k.extensions.map(e=>e.name).join(', ')));
    g.append(b);
  });
  return g;
}

/* ---- a new project --------------------------------------------------------------------- */
function projStartNew(kid){
  const d=PROJ.d,cos=d.companies||[],gh=d.connections.github.connected;
  PROJ.view='new';PROJ.plan=null;PROJ.planErr='';PROJ.steps={};
  PROJ.form={kind:kid||'saas',name:'',title:'',goal:(projKind(kid||'saas').goal||''),audience:'',
    team:'new',company:(cos.find(c=>c.active)||cos[0]||{}).id||'',addPeople:true,
    files:gh?'new':'local',repo:'',private:true,autonomy:'previews',making:false};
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
function projPaintPlan(){
  const box=document.querySelector('.pj-plan');if(!box)return;
  box.replaceChildren(pe('h4','','What happens when you press Make it'));
  const go=document.querySelector('.pj-make');
  if(go)go.disabled=!PROJ.plan;
  if(PROJ.planErr){box.append(pe('p','pj-err',PROJ.planErr));return}
  if(!PROJ.plan){box.append(pe('p','mut','Give it a name to see the plan.'));return}
  const ul=pe('ul','');PROJ.plan.steps.forEach(s=>ul.append(pe('li','',s)));box.append(ul);
}
function projNew(box){
  const f=PROJ.form,d=PROJ.d,k=projKind(f.kind);
  const top=pe('div','pj-top');
  top.append(pbtn('‹ Projects',projBack,'pj-quiet'),pe('h2','','New project'));
  box.append(top);
  if(f.making){projMaking(box);return}
  const s1=pe('section','pj-sec');s1.append(pe('h3','','1. What do you want to make?'));
  s1.append(projKinds(id=>{f.kind=id;if(!f.goal||(PROJ.d.kinds||[]).some(x=>x.goal===f.goal))f.goal=projKind(id).goal||'';projPaint();projPlanSoon()},f.kind));
  box.append(s1);

  const cols=pe('div','pj-cols'),left=pe('div','pj-left'),right=pe('div','pj-right');cols.append(left,right);box.append(cols);

  const s2=pe('section','pj-sec pj-form');s2.append(pe('h3','','2. Its name and what it\'s for'));
  const slug=pe('small','mut',f.name?('Folder and repository: '+f.name):'');
  const nameIn=projField('Name','Notes App',f.title||f.name,v=>{f.title=v;f.name=projSlug(v);slug.textContent=f.name?('Folder and repository: '+f.name):'';projPlanSoon()});
  nameIn.append(slug);
  s2.append(nameIn);
  s2.append(projArea('Goal','What should it achieve?',f.goal,v=>{f.goal=v;projPlanSoon()}));
  s2.append(projField('Who it\'s for','Small teams who lose track of notes',f.audience,v=>{f.audience=v}));
  left.append(s2);

  const s3=pe('section','pj-sec pj-form');s3.append(pe('h3','','3. Who works on it'));
  const cos=d.companies||[];
  const tm=pe('div','seg pj-seg');
  [['new','A new company for it'],['existing','A company I have']].forEach(([key,l])=>{
    const b=pbtn(l,()=>{f.team=key;projPaint();projPlanSoon()},f.team===key?'on':'');
    if(key==='existing'&&!cos.length){b.disabled=true;b.title='You have no company yet'}
    tm.append(b)});
  s3.append(tm);
  if(f.team==='existing'&&cos.length){
    const sel=pe('select','');cos.forEach(c=>sel.append(new Option(c.name+' ('+c.people+' people)',c.id)));
    sel.value=f.company;sel.onchange=()=>{f.company=sel.value;projPlanSoon()};s3.append(projWrap('Company',sel));
    s3.append(projCheck('Add the '+(k.label||'project')+' team to it',f.addPeople,v=>{f.addPeople=v;projPaint();projPlanSoon()}));
    if(!f.addPeople)s3.append(pe('p','mut pj-note','Its own people work on the project with the tools they have.'));
  }
  if(f.team==='new'||f.addPeople)s3.append(projTeamPreview(k));
  left.append(s3);

  const s4=pe('section','pj-sec pj-form');s4.append(pe('h3','','4. Where its files live'));
  const gh=d.connections.github.connected;
  const fm=pe('div','seg pj-seg');
  [['new','A new GitHub repository'],['existing','A GitHub repository I have'],['local','This computer only']].forEach(([key,l])=>{
    const b=pbtn(l,()=>{f.files=key;projPaint();projPlanSoon();if(key==='existing')projRepos()},f.files===key?'on':'');
    if(key!=='local'&&!gh){b.disabled=true;b.title='Connect GitHub first (below the list of projects)'}
    fm.append(b)});
  s4.append(fm);
  if(f.files==='new')s4.append(projCheck('Private',f.private,v=>{f.private=v;projPlanSoon()}));
  if(f.files==='existing'){
    const sel=pe('select','');sel.append(new Option(PROJ.repos?'Choose a repository':'loading…',''));
    (PROJ.repos||[]).forEach(r=>sel.append(new Option(r.full+(r.private?' (private)':''),r.full)));
    sel.value=f.repo;sel.onchange=()=>{f.repo=sel.value;projPlanSoon()};s4.append(projWrap('Repository',sel));
  }
  if(f.files==='local')s4.append(pe('p','mut pj-note','It is still a git repository, so every change is a commit you can read. Connect GitHub any time.'));
  left.append(s4);

  const s5=pe('section','pj-sec pj-form');s5.append(pe('h3','','5. What may go ahead on its own'));
  (d.autonomy||[]).forEach(a=>{
    const l=pe('label','pj-radio');const r=pe('input','');r.type='radio';r.name='pj-aut';r.checked=f.autonomy===a.id;
    r.onchange=()=>{f.autonomy=a.id;projPlanSoon()};l.append(r,pe('span','',a.words));s5.append(l);
  });
  left.append(s5);

  if((k.extensions||[]).length){
    const ex=pe('section','pj-sec pj-exts-n');ex.append(pe('h4','','Extensions it works with'));
    k.extensions.forEach(e=>{const r=pe('div','pj-ext-n');r.append(pe('b','',e.name),pe('span','mut',e.why));ex.append(r)});
    ex.append(pe('p','mut pj-small','Each is an MCP server you set up on the project page. Your agents ask before anything that deploys, posts or spends.'));
    right.append(ex);
  }
  const plan=pe('section','pj-sec pj-plan');right.append(plan);
  const go=pbtn('Make it',projMake,'pact pj-make');go.disabled=!PROJ.plan;right.append(go);
  projPaintPlan();
}
function projTeamPreview(k){
  const w=pe('div','pj-teamp');
  (k.departments||[]).forEach(dp=>{
    const r=pe('div','pj-teamp-d');r.append(pe('b','',dp.name));
    const ppl=pe('div','pj-teamp-p');dp.people.forEach(x=>{const c=pe('span','pj-person');
      const im=pe('img','av');im.alt='';im.src=avatarSrc(x.name);im.onerror=()=>im.remove();c.append(im,pe('span','',x.title));ppl.append(c)});
    r.append(ppl);w.append(r);
  });
  return w;
}
function projField(label,ph,val,on,hint){
  const inp=pe('input','');inp.placeholder=ph;inp.value=val||'';inp.oninput=()=>on(inp.value);inp.spellcheck=false;
  const w=projWrap(label,inp);if(hint)w.append(pe('small','mut',hint));return w;
}
function projArea(label,ph,val,on){
  const t=pe('textarea','');t.rows=2;t.placeholder=ph;t.value=val||'';t.oninput=()=>on(t.value);return projWrap(label,t);
}
function projWrap(label,ctl){const w=pe('label','pj-fld');w.append(pe('span','',label),ctl);return w}
function projCheck(label,on,set){
  const l=pe('label','pj-check');const c=pe('input','');c.type='checkbox';c.checked=!!on;
  c.onchange=()=>set(c.checked);l.append(c,pe('span','',label));return l;
}
async function projRepos(){if(PROJ.repos)return;try{PROJ.repos=(await projApi('/api/projects/github/repos')).repos}catch(e){PROJ.repos=[];toast(e.message,{kind:'err'})}projPaint()}

async function projMake(){
  const spec=projSpec();
  try{const r=await projApi('/api/projects','POST',spec);PROJ.form.making=r.started;PROJ.steps[r.started]=PROJ.steps[r.started]||[]}
  catch(e){PROJ.planErr=e.message;projPaintPlan();return}
  projPaint();
}
function projMaking(box){
  const n=PROJ.form.making,steps=PROJ.steps[n]||[];
  const s=pe('section','pj-sec pj-making');s.append(pe('h3','','Making '+n));
  const ul=pe('ol','pj-steps');steps.forEach((w,i)=>ul.append(pe('li',i===steps.length-1&&w!=='Done'?'now':'done',w)));
  if(!steps.length)ul.append(pe('li','now','Starting…'));
  s.append(ul);box.append(s);
}
/* the server's step events (09-websocket.js calls this) */
function projEvent(ev){
  if(ev.type==='project_step'){(PROJ.steps[ev.name]=PROJ.steps[ev.name]||[]).push(ev.words);if(PROJ.view==='new')projPaint();return}
  if(ev.type==='project_done'){
    if(ev.ok)toast('✓ '+ev.name+' is ready');else toast('Making '+ev.name+' stopped: '+ev.error,{kind:'err'});
    if(PROJ.form&&PROJ.form.making===ev.name){PROJ.view='one';PROJ.name=ev.name;PROJ.tab='overview';PROJ.form=null}
    if(projWin())projLoad();
  }
}

/* ---- one project ------------------------------------------------------------------------ */
var PROJ_TABS=[['overview','Overview'],['team','Team'],['knowledge','Knowledge'],['extensions','Extensions'],['missions','Missions'],['code','Code']];
function projOne(box){
  const p=PROJ.one;
  if(!p){box.append(pbtn('‹ Projects',projBack,'pj-quiet'),pe('p','mut pj-pad','loading…'));return}
  if(p.error){box.append(pbtn('‹ Projects',projBack,'pj-quiet'),pe('p','pj-err',p.error));return}
  const head=pe('header','pj-head');head.style.setProperty('--pj-c',p.tint||'var(--acc)');
  head.append(pbtn('‹ Projects',projBack,'pj-quiet pj-back'));
  const row=pe('div','pj-head-r');
  row.append(projMark(p.kind_icon,p.tint,true));
  const h=pe('div','pj-h');
  h.append(pe('span','pj-kindchip',p.kind_label),pe('h2','',p.title||p.name),
    pe('p','pj-sub',(p.brief||{}).goal||p.line||''));
  row.append(h);
  const acts=pe('div','pj-head-a');
  acts.append(pbtn('Chat about it',()=>projChat(p.name,''),'pact'));
  if(p.repo_url)acts.append(plink('GitHub ↗',p.repo_url));
  row.append(acts);head.append(row);
  const meta=pe('div','pj-head-m');
  meta.append(pe('span','',(p.company||{}).name?((p.company.made?'Its own company: ':'In ')+p.company.name):'No company'),
    pe('span','',pjCount((p.team||[]).length,'person','people')),
    pe('span','',pjCount((p.knowledge||{}).memories||0,'thing it knows','things it knows')),
    pe('span','',p.repo?p.repo:'Repository on this computer'));
  head.append(meta);
  box.append(head);
  if(p.broken)box.append(pe('p','pj-warn pj-pad','Stopped while being made: '+p.broken+'. What was made is kept.'));

  const tabs=pe('div','seg pj-tabs');tabs.setAttribute('role','tablist');
  PROJ_TABS.forEach(([id,l])=>{const b=pbtn(l,()=>{PROJ.tab=id;PROJ.briefDirty=false;projPaint()},PROJ.tab===id?'on':'');
    b.setAttribute('role','tab');b.setAttribute('aria-selected',PROJ.tab===id?'true':'false');tabs.append(b)});
  box.append(tabs);
  const pane=pe('div','pj-pane');box.append(pane);
  ({overview:projOverview,team:projTeam,knowledge:projKnowledge,extensions:projExtensions,missions:projMissions,code:projCode}[PROJ.tab]||projOverview)(pane,p);
}

function projOverview(pane,p){
  const grid=pe('div','pj-ov');pane.append(grid);
  /* the brief: the person's words, heard by every agent working in the project's space */
  const b=p.brief||{},brief=pe('section','pj-panel pj-brief');
  brief.append(pe('h3','','The brief'),pe('p','mut pj-small','Every agent working on this project hears it.'));
  const val={goal:b.goal||'',audience:b.audience||'',notes:b.notes||''};
  const save=pbtn('Save the brief',async()=>{PROJ.briefDirty=false;await projDo('brief',()=>projApi('/api/projects/'+encodeURIComponent(p.name)+'/brief','PUT',val));toast('✓ Saved. The team hears it from their next step.')},'pact');
  save.disabled=true;
  const dirty=()=>{PROJ.briefDirty=true;save.disabled=false};
  brief.append(projArea('Goal','What should it achieve?',val.goal,v=>{val.goal=v;dirty()}),
    projField('Who it\'s for','',val.audience,v=>{val.audience=v;dirty()}));
  const notes=projArea('Notes for the team','Decisions, links, what to avoid…',val.notes,v=>{val.notes=v;dirty()});
  notes.querySelector('textarea').rows=4;brief.append(notes,save);
  grid.append(brief);

  /* what it built, to look at here */
  const look=pe('section','pj-panel pj-look');
  if(p.site){
    const bar=pe('div','pj-look-bar');bar.append(pe('span','pj-dots',''),pe('span','pj-look-u',p.preview_path+'/index.html'),
      plink('Open ↗','/api/projects/'+encodeURIComponent(p.name)+'/site/'));
    const fr=pe('iframe','pj-frame');fr.setAttribute('sandbox','allow-scripts allow-forms');fr.title='The page this project built';
    fr.src='/api/projects/'+encodeURIComponent(p.name)+'/site/';fr.loading='lazy';
    look.append(bar,fr);
  }else if(p.code){
    look.append(pe('h3','','Its page'),pe('p','mut',p.preview_path?'Nothing built to look at yet.':'This kind has no page to look at here.'));
    if(p.build)look.append(pe('p','mut pj-small','Built with: '+p.build));
    look.append(pbtn('Ask the team to build it',()=>projChat(p.name,'Build the project and tell me when the page is ready to look at.'),'endbtn'));
  }else{
    look.append(pe('h3','','Its work'),pe('p','mut','Plans, drafts and reports are files in its repository, one commit each.'));
    look.append(pbtn('See the files',()=>{PROJ.tab='code';projPaint()},'endbtn'));
  }
  grid.append(look);

  const tiles=pe('div','pj-tiles');
  const ex=p.extensions||[],on=(p.missions||[]).filter(m=>m.enabled).length;
  [[String((p.team||[]).length),'people','team'],[ex.filter(e=>e.added).length+'/'+ex.length,'extensions set up','extensions'],
   [String((p.knowledge||{}).memories||0),'things it knows','knowledge'],[on+'/'+(p.missions||[]).length,'missions on','missions']]
    .forEach(([n,l,tab])=>{const t=pe('button','pj-tile');t.type='button';t.onclick=()=>{PROJ.tab=tab;projPaint()};
      t.append(pe('b','',n),pe('span','',l));tiles.append(t)});
  pane.append(tiles);
}

function projTeam(pane,p){
  const s=pe('section','pj-panel');
  const co=p.company||{};
  s.append(pe('h3','',co.name?(co.made?'Its own company, '+co.name:'Working in '+co.name):'Its team'));
  s.append(pe('p','mut pj-small','Ordinary agents in an ordinary company: tap one to change its brain, tools or soul. Its work goes through the gate like any agent\'s.'));
  const g=pe('div','pj-people');
  (p.team||[]).forEach(t=>{const c=pe('button','pj-pcard');c.type='button';
    c.onclick=()=>{if(typeof agentEdit==='function')agentEdit(t.name)};
    const im=pe('img','av');im.alt='';im.src=avatarSrc(t.name);im.onerror=()=>im.remove();
    const w=pe('div','');w.append(pe('b','','@'+t.name),pe('span','',[t.title,t.department].filter(Boolean).join(' · ')||'agent'));
    c.append(im,w);g.append(c)});
  if(!(p.team||[]).length)g.append(pe('p','mut','Nobody is on it yet.'));
  s.append(g);
  s.append(pbtn('Open the Office',()=>openApp('office'),'pj-quiet'));
  pane.append(s);
}

function projKnowledge(pane,p){
  const s=pe('section','pj-panel'),k=p.knowledge||{};
  s.append(pe('h3','','What it knows'));
  s.append(pe('p','mut pj-small','This project\'s own memory: what its agents learn here, and what you add. It stays out of your other work.'));
  const tiles=pe('div','pj-tiles small');
  [[k.memories||0,'memories'],[k.facts||0,'facts in its graph']].forEach(([n,l])=>{const t=pe('div','pj-tile');t.append(pe('b','',n),pe('span','',l));tiles.append(t)});
  s.append(tiles);
  const add=pe('div','pj-add');const t=pe('textarea','');t.rows=2;t.placeholder='Something the team should know (a decision, a fact, a link)';
  add.append(t,pbtn('Add it',async()=>{const v=t.value.trim();if(!v)return;
    await projDo('know',()=>projApi('/api/projects/'+encodeURIComponent(p.name)+'/knowledge','POST',{text:v}));toast('✓ Added to what it knows')},'pact'));
  s.append(add);
  const list=pe('ul','pj-mem');(k.recent||[]).forEach(m=>list.append(pe('li','',m.text)));
  if(!(k.recent||[]).length)list.append(pe('li','mut','Nothing yet. Chat about it, or add something above.'));
  s.append(list);
  pane.append(s);
}

function projExtensions(pane,p){
  const s=pe('section','pj-panel');
  s.append(pe('h3','','Extensions'));
  s.append(pe('p','mut pj-small','MCP servers the team works with. Bento never installs one for you: set each up with your own account. Every call goes through the gate, and anything that deploys, posts or spends asks you.'));
  const g=pe('div','pj-exts');
  (p.extensions||[]).forEach(e=>{const c=pe('div','pj-ext'+(e.added?' ok':''));
    const w=pe('div','');w.append(pe('b','',e.name),pe('span','',e.why));c.append(w);
    if(e.added&&e.status==='error'){const x=pe('div','pj-ext-s');x.append(pe('span','pj-err','Set up, not answering'),pe('small','mut',e.error||''));
      x.append(pbtn('Open',()=>openApp('mcp'),'pj-quiet'));c.append(x)}
    else if(e.added)c.append(pe('span','pj-ok','✓ '+(e.status==='connected'?'Connected':'Set up')+(e.tools?' · '+e.tools+' tools':'')+(e.server&&e.server!==e.id?' as '+e.server:'')));
    else c.append(pbtn('Set up',()=>{if(typeof companyKitSetUp==='function')companyKitSetUp(e.preset||'',e.search||e.name,e.curated||'')},'endbtn'));
    g.append(c)});
  if(!(p.extensions||[]).length)g.append(pe('p','mut','This kind of project needs none. Your agents can still find one when the work calls for it.'));
  s.append(g);
  pane.append(s);
}

function projMissions(pane,p){
  const s=pe('section','pj-panel');
  s.append(pe('h3','','Missions'));
  s.append(pe('p','mut pj-small','Its standing work, in its own space. Each starts off: turning one on is what lets it run.'));
  (p.missions||[]).forEach(m=>{const r=pe('div','pj-pr');r.append(pe('span','',m.title),pe('span',m.enabled?'pj-ok':'mut',m.enabled?'on':'off'));
    r.append(pbtn('Open',()=>{openApp('mission');setTimeout(()=>{if(typeof jobStudio==='function')jobStudio(m.name)},60)}));s.append(r)});
  if(!(p.missions||[]).length)s.append(pe('p','mut','No missions.'));
  pane.append(s);
}

function projCode(pane,p){
  const s=pe('section','pj-panel');
  s.append(pe('h3','','Repository'));
  s.append(pe('p','mut pj-small','Folder on this computer: '+p.folder+(p.here?'':' (not here)')));
  const lc=p.local||{};
  if(lc.branch)s.append(pe('p','','Checked out: '+lc.branch));
  const log=pe('ul','pj-log');(lc.log||[]).forEach(x=>{const li=pe('li','');li.append(pe('code','',x[0]||''),pe('span','',x[2]||''),pe('small','mut',x[1]||''));log.append(li)});
  if((lc.log||[]).length)s.append(log);
  if(p.repo){
    s.append(pe('h4','','On GitHub'));
    if(p.github_error)s.append(pe('p','pj-err',p.github_error));
    const prs=p.pulls||[];
    if(!prs.length)s.append(pe('p','mut','No open pull requests.'));
    prs.forEach(pr=>{const r=pe('div','pj-pr');r.append(pe('span','','#'+pr.number+' '+pr.title+' ('+pr.head+')'));if(pr.url)r.append(plink('Open',pr.url));s.append(r)});
  }
  pane.append(s);
  const au=pe('section','pj-panel');au.append(pe('h3','','What may go ahead on its own'));
  const sg=pe('div','seg pj-seg');
  (PROJ.d.autonomy||[]).forEach(a=>sg.append(pbtn(a.id==='previews'?'Branches and pull requests':'Everything asks',()=>projDo('aut',()=>projApi('/api/projects/'+encodeURIComponent(p.name)+'/autonomy','PUT',{autonomy:a.id})),p.autonomy===a.id?'on':'')));
  au.append(sg,pe('p','mut pj-small',p.autonomy_words));
  pane.append(au);
  const fg=pe('section','pj-panel');fg.append(pbtn('Forget this project here',async()=>{
    if(!await osConfirm('Forget '+p.name+' here?','Its missions and settings here go. Its files, repository, company, people and knowledge are kept.',{danger:true,confirmText:'Forget it'}))return;
    await projDo('forget',()=>projApi('/api/projects/'+encodeURIComponent(p.name),'DELETE'));projBack();
  },'pj-quiet pj-danger'));
  pane.append(fg);
}

/* a conversation in the project's space: its brief and knowledge come with every turn */
async function projChat(name,text){
  let r;try{r=await projApi('/api/projects/'+encodeURIComponent(name)+'/chat','POST',{})}catch(e){toast(e.message,{kind:'err'});return}
  openApp('chat');
  setTimeout(async()=>{
    if(typeof openConv==='function')await openConv(r.conversation_id);
    const i=document.getElementById('input');if(i&&text){i.value=text;i.dispatchEvent(new Event('input'))}
    if(i)i.focus();
  },250);
}

function pjCount(n,one,many){return n+' '+(n===1?one:many)}
