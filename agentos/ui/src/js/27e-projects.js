/* ================= Projects: an app, its GitHub repository, Netlify and Supabase =================
   The page of agentos/projects.py. Three views over one answer (/api/projects):
   the list (your connections, then your projects), a new project (a template, a name, where it
   goes, what may run on its own, and the plan in words before anything is made), and one
   project (its addresses, what is waiting on GitHub, preview / release / migrations, its team
   and its missions).

   Nothing here decides anything: the plan is the server's (/api/projects/plan, the same function
   the make runs), and every tap is a route that writes a ledger row. Text nodes only: a commit
   message, a branch and a pull request title are other people's words.

   GUI: this. TUI: `bento project` (the same store, with the server down for everything but a
   build). SUI: this page; nothing here touches the compositor. */

var PROJ={view:'list',d:null,one:null,name:'',busy:'',err:'',steps:{},said:'',form:null,plan:null,planErr:'',
  repos:null,sb:null,device:null,seq:0};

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
function projOpen(name){PROJ.view='one';PROJ.name=name;PROJ.one=null;PROJ.said='';projLoad()}
function projBack(){PROJ.view='list';PROJ.name='';PROJ.said='';projPaint()}

function projPaint(){
  const body=projBody();if(!body)return;
  const box=body.querySelector('.pj');if(!box)return;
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
  const d=PROJ.d;
  const top=pe('div','pj-top');
  const h=pe('div','pj-h');h.append(pe('h2','','Projects'),pe('p','pj-sub','Apps you build with your agents, from a GitHub repository to a live address.'));
  top.append(h);
  const mk=pbtn('＋ New project',()=>projStartNew(),'pact');
  if(!d.connections.github.connected){mk.disabled=true;mk.title='Connect GitHub first'}
  top.append(mk);
  box.append(top,projConnections());
  const rows=d.projects||[];
  const sec=pe('section','pj-sec');
  sec.append(pe('h3','','Your projects'));
  if(!rows.length){
    sec.append(pe('p','mut','No projects yet. Pick a starting point:'));
    sec.append(projTemplates(id=>projStartNew(id)));
  }else{
    const list=pe('div','pj-cards');
    rows.forEach(p=>list.append(projCard(p)));
    sec.append(list);
  }
  box.append(sec);
}

function projCard(p){
  const c=pe('button','pj-card');c.type='button';c.onclick=()=>projOpen(p.name);
  const t=pe('div','pj-card-t');t.append(pe('b','',p.title||p.name),pe('span','pj-tag',p.template_label||p.template));
  c.append(t);
  c.append(pe('div','pj-card-l',p.repo||'no repository yet'));
  const live=(p.netlify||{}).url, prev=((p.last||{}).preview||{}).url;
  c.append(pe('div','pj-card-l',live?('Live: '+live):(p.netlify&&p.netlify.site?'Not shipped yet':'No web address')));
  if(prev)c.append(pe('div','pj-card-l mut','Last preview: '+prev));
  if(p.broken)c.append(pe('div','pj-warn','Stopped while being made: '+p.broken));
  return c;
}

function projConnections(){
  const d=PROJ.d,c=d.connections,wrap=pe('section','pj-sec pj-conn');
  wrap.append(pe('h3','','Connections'));
  const grid=pe('div','pj-conn-g');
  /* GitHub */
  const gh=pe('div','pj-cc');gh.append(pe('b','','GitHub'));
  if(c.github.connected){
    gh.append(pe('p','pj-ok','Connected as '+c.github.login+(c.github.how==='token'?' (a token)':'')));
    gh.append(pbtn('Disconnect',async()=>{if(!await osConfirm('Disconnect GitHub?','The token is taken out of your vault. Your repositories are left as they are.'))return;
      await projDo('github-off',()=>projApi('/api/projects/github','DELETE'))}));
  }else if(PROJ.device){
    gh.append(pe('p','','Open GitHub and type this code:'));
    gh.append(pe('code','pj-code',PROJ.device.user_code));
    gh.append(plink('Open github.com/login/device',PROJ.device.verification_uri));
    gh.append(pe('p','mut','Waiting for you…'));
    gh.append(pbtn('Cancel',()=>{PROJ.device=null;projPaint()}));
  }else{
    gh.append(pe('p','mut','Your agents push branches and open pull requests here.'));
    const row=pe('div','pj-row');
    if(c.github.can_sign_in)row.append(pbtn('Sign in with GitHub',projSignIn,'pact'));
    row.append(pbtn('Paste a token',()=>projTokenBox(gh,'github',c.github.token_page)));
    gh.append(row);
    if(!c.github.can_sign_in&&d.is_admin){
      const a=pbtn('Set up Sign in with GitHub',()=>projAppBox(gh),'pj-quiet');gh.append(a);
    }
  }
  grid.append(gh);
  for(const svc of ['netlify','supabase']){
    const x=c[svc],b=pe('div','pj-cc');b.append(pe('b','',svc==='netlify'?'Netlify':'Supabase'));
    b.append(pe('p',x.connected?'pj-ok':'mut',x.connected?'Connected':(svc==='netlify'?'Where your web apps go live, with a preview address for each change.':'Your app\'s database, sign-in and edge functions.')));
    if(x.connected)b.append(pbtn('Disconnect',async()=>{await projDo('off-'+svc,()=>projApi('/api/projects/connect/'+svc,'DELETE'))}));
    else b.append(pbtn('Paste a token',()=>projTokenBox(b,svc,x.page)));
    grid.append(b);
  }
  wrap.append(grid);
  return wrap;
}

function projTokenBox(card,svc,page){
  if(card.querySelector('.pj-tok'))return;
  const f=pe('div','pj-tok');
  const dots=typeof CSS!=='undefined'&&CSS.supports&&CSS.supports('-webkit-text-security','disc');
  const inp=pe('input',dots?'secret-in':'');inp.type=dots?'text':'password';inp.autocomplete='new-password';
  inp.placeholder='Paste the token';inp.spellcheck=false;inp.setAttribute('data-1p-ignore','');inp.setAttribute('data-lpignore','true');
  const how=pe('p','mut','Make one on ');how.append(plink(svc==='github'?'GitHub':(svc==='netlify'?'Netlify':'Supabase'),page),document.createTextNode('. It goes into your vault and nothing shows it again.'));
  const go=pbtn('Save',async()=>{
    const v=inp.value.trim();if(!v)return;
    const path=svc==='github'?'/api/projects/github/token':'/api/projects/connect';
    await projDo('tok-'+svc,()=>projApi(path,'POST',svc==='github'?{token:v}:{service:svc,token:v}));
  },'pact');
  f.append(how,inp,go);card.append(f);inp.focus();
}

function projAppBox(card){
  if(card.querySelector('.pj-tok'))return;
  const f=pe('div','pj-tok');
  f.append(pe('p','mut','Register a GitHub OAuth app once for this machine (Settings → Developer settings → OAuth Apps on GitHub), tick "Enable Device Flow", and paste its client ID here. The ID is public; no secret is needed.'));
  const inp=pe('input','');inp.placeholder='Client ID (starts Ov23)';inp.spellcheck=false;
  f.append(inp,pbtn('Save',async()=>{await projDo('app',()=>projApi('/api/projects/github/app','PUT',{client_id:inp.value.trim()}))},'pact'));
  card.append(f);inp.focus();
}

async function projSignIn(){
  try{PROJ.device=await projApi('/api/projects/github/start','POST',{})}catch(e){toast(e.message);return}
  projPaint();
  const tick=async()=>{
    if(!PROJ.device)return;
    let r;try{r=await projApi('/api/projects/github/poll','POST',{})}catch(e){r={state:'error',words:e.message}}
    if(r.state==='waiting'){setTimeout(tick,(PROJ.device.interval||5)*1000);return}
    PROJ.device=null;
    if(r.state==='done')toast('✓ Connected to GitHub as '+r.login);else toast(r.words||'Sign in with GitHub stopped');
    projLoad();
  };
  setTimeout(tick,(PROJ.device.interval||5)*1000);
}

async function projDo(label,fn){
  if(PROJ.busy)return;PROJ.busy=label;
  try{const r=await fn();PROJ.busy='';await projLoad();return r}
  catch(e){PROJ.busy='';toast(e.message);projPaint()}
}

function projTemplates(pick,chosen){
  const g=pe('div','pj-tpls');
  (PROJ.d.templates||[]).forEach(t=>{
    const b=pe('button','pj-tpl'+(chosen===t.id?' on':''));b.type='button';b.onclick=()=>pick(t.id);
    b.setAttribute('aria-pressed',chosen===t.id?'true':'false');
    b.append(pe('b','',t.label),pe('span','',t.line),pe('small','mut','Team: '+t.team.join(', ')));
    g.append(b);
  });
  return g;
}

/* ---- a new project --------------------------------------------------------------------- */
function projStartNew(tid){
  PROJ.view='new';PROJ.plan=null;PROJ.planErr='';PROJ.steps={};
  PROJ.form={template:tid||'saas',name:'',title:'',repoMode:'new',repo:'',private:true,netlify:true,supabase:true,
    sbMode:'new',sbRef:'',region:'us-east-1',autonomy:'previews',making:false};
  projPaint();
}
var PROJ_PLAN_T=0;
function projPlanSoon(){clearTimeout(PROJ_PLAN_T);PROJ_PLAN_T=setTimeout(projPlan,350)}
function projSpec(){
  const f=PROJ.form,t=(PROJ.d.templates||[]).find(x=>x.id===f.template)||{targets:[]};
  return {name:f.name,title:f.title,template:f.template,repo:f.repoMode==='existing'?f.repo:'',private:f.private,
    targets:t.targets.filter(x=>f[x]),supabase_ref:f.sbMode==='existing'?f.sbRef:'',region:f.region,autonomy:f.autonomy};
}
async function projPlan(){
  if(!PROJ.form||!PROJ.form.name){PROJ.plan=null;PROJ.planErr='';projPaintPlan();return}
  try{PROJ.plan=await projApi('/api/projects/plan','POST',projSpec());PROJ.planErr=''}
  catch(e){PROJ.plan=null;PROJ.planErr=e.message}
  projPaintPlan();
}
function projPaintPlan(){
  const box=document.querySelector('.pj-plan');if(!box)return;
  box.replaceChildren(pe('h4','','What happens when you press Make it'));
  if(PROJ.planErr){box.append(pe('p','pj-err',PROJ.planErr));return}
  if(!PROJ.plan){box.append(pe('p','mut','Give it a name to see the plan.'));return}
  const ul=pe('ul','');PROJ.plan.steps.forEach(s=>ul.append(pe('li','',s)));box.append(ul);
}
function projNew(box){
  /* the form on the left; what pressing Make it does, and the button, on the right (below it on a narrow screen) */
  const f=PROJ.form,d=PROJ.d,t=(d.templates||[]).find(x=>x.id===f.template)||{targets:[]};
  const top=pe('div','pj-top');
  top.append(pbtn('‹ Projects',projBack,'pj-quiet'),pe('h2','','New project'));
  box.append(top);
  if(f.making){projMaking(box);return}
  const s1=pe('section','pj-sec');s1.append(pe('h3','','1. What are you building?'));
  s1.append(projTemplates(id=>{f.template=id;projPaint();projPlanSoon()},f.template));box.append(s1);

  const cols=pe('div','pj-cols'),left=pe('div','pj-left'),right=pe('div','pj-right');cols.append(left,right);box.append(cols);
  box=left;
  const s2=pe('section','pj-sec pj-form');s2.append(pe('h3','','2. Its name and repository'));
  const nm=projField('Name','notes-app',f.name,v=>{f.name=v;projPlanSoon()},'Letters, digits and dashes. Also the repository\'s name.');
  const ti=projField('Title on screen','Notes',f.title,v=>{f.title=v;projPlanSoon()});
  s2.append(nm,ti);
  const rm=pe('div','seg pj-seg');
  [['new','A new repository'],['existing','One I have']].forEach(([k,l])=>{const b=pbtn(l,()=>{f.repoMode=k;projPaint();projPlanSoon();if(k==='existing')projRepos()},f.repoMode===k?'on':'');rm.append(b)});
  s2.append(rm);
  if(f.repoMode==='new'){
    s2.append(projCheck('Private',f.private,v=>{f.private=v;projPlanSoon()}));
  }else{
    const sel=pe('select','');sel.append(new Option(PROJ.repos?'Choose a repository':'loading…',''));
    (PROJ.repos||[]).forEach(r=>sel.append(new Option(r.full+(r.private?' (private)':''),r.full)));
    sel.value=f.repo;sel.onchange=()=>{f.repo=sel.value;projPlanSoon()};s2.append(projWrap('Repository',sel));
  }
  box.append(s2);

  const s3=pe('section','pj-sec pj-form');s3.append(pe('h3','','3. Where it goes'));
  if(t.targets.includes('netlify'))s3.append(projCheck('Netlify: a web address, and a preview address for every change',f.netlify,v=>{f.netlify=v;projPlanSoon()},!d.connections.netlify.connected&&'Connect Netlify first'));
  if(t.targets.includes('supabase')){
    s3.append(projCheck('Supabase: the database and sign-in',f.supabase,v=>{f.supabase=v;projPaint();projPlanSoon()},!d.connections.supabase.connected&&'Connect Supabase first'));
    if(f.supabase&&d.connections.supabase.connected){
      const sm=pe('div','seg pj-seg');
      [['new','A new Supabase project'],['existing','One I have']].forEach(([k,l])=>sm.append(pbtn(l,()=>{f.sbMode=k;projPaint();projPlanSoon();if(k==='existing')projSb()},f.sbMode===k?'on':'')));
      s3.append(sm);
      if(f.sbMode==='new'){
        const rg=pe('select','');(d.regions||[]).forEach(r=>rg.append(new Option(r,r)));rg.value=f.region;rg.onchange=()=>{f.region=rg.value;projPlanSoon()};
        s3.append(projWrap('Region',rg));
      }else{
        const sel=pe('select','');sel.append(new Option(PROJ.sb?'Choose a project':'loading…',''));
        ((PROJ.sb||{}).projects||[]).forEach(p=>sel.append(new Option(p.name+' ('+p.ref+')',p.ref)));
        sel.value=f.sbRef;sel.onchange=()=>{f.sbRef=sel.value;projPlanSoon()};s3.append(projWrap('Supabase project',sel));
      }
    }
  }
  box.append(s3);

  const s4=pe('section','pj-sec pj-form');s4.append(pe('h3','','4. What may run on its own'));
  (d.autonomy||[]).forEach(a=>{
    const l=pe('label','pj-radio');const r=pe('input','');r.type='radio';r.name='pj-aut';r.checked=f.autonomy===a.id;
    r.onchange=()=>{f.autonomy=a.id;projPlanSoon()};l.append(r,pe('span','',a.words));s4.append(l);
  });
  box.append(s4);

  const plan=pe('section','pj-sec pj-plan');right.append(plan);
  const go=pbtn('Make it',projMake,'pact pj-make');right.append(go);
  projPaintPlan();
}
function projField(label,ph,val,on,hint){
  const inp=pe('input','');inp.placeholder=ph;inp.value=val||'';inp.oninput=()=>on(inp.value);inp.spellcheck=false;
  const w=projWrap(label,inp);if(hint)w.append(pe('small','mut',hint));return w;
}
function projWrap(label,ctl){const w=pe('label','pj-fld');w.append(pe('span','',label),ctl);return w}
function projCheck(label,on,set,why){
  const l=pe('label','pj-check');const c=pe('input','');c.type='checkbox';c.checked=!!on&&!why;c.disabled=!!why;
  c.onchange=()=>set(c.checked);l.append(c,pe('span','',label));if(why)l.append(pe('small','pj-warn',why));return l;
}
async function projRepos(){if(PROJ.repos)return;try{PROJ.repos=(await projApi('/api/projects/github/repos')).repos}catch(e){PROJ.repos=[];toast(e.message)}projPaint()}
async function projSb(){if(PROJ.sb)return;try{PROJ.sb=await projApi('/api/projects/supabase')}catch(e){PROJ.sb={projects:[]};toast(e.message)}projPaint()}

async function projMake(){
  const spec=projSpec();
  try{const r=await projApi('/api/projects','POST',spec);PROJ.form.making=r.started;PROJ.steps[r.started]=[]}
  catch(e){PROJ.planErr=e.message;projPaintPlan();return}
  projPaint();
}
function projMaking(box){
  const n=PROJ.form.making,steps=PROJ.steps[n]||[];
  const s=pe('section','pj-sec');s.append(pe('h3','','Making '+n));
  const ul=pe('ol','pj-steps');steps.forEach((w,i)=>ul.append(pe('li',i===steps.length-1&&w!=='Done'?'now':'',w)));
  if(!steps.length)ul.append(pe('li','now','Starting…'));
  s.append(ul);box.append(s);
}
/* the server's step events (09-websocket.js calls this) */
function projEvent(ev){
  if(ev.type==='project_step'){(PROJ.steps[ev.name]=PROJ.steps[ev.name]||[]).push(ev.words);if(PROJ.view==='new')projPaint();return}
  if(ev.type==='project_done'){
    if(ev.ok){toast('✓ '+ev.name+' is ready');PROJ.view='one';PROJ.name=ev.name;PROJ.form=null}
    else{toast('Making '+ev.name+' stopped: '+ev.error,{kind:'err'});PROJ.view='one';PROJ.name=ev.name;PROJ.form=null}
    if(projWin())projLoad();
  }
}

/* ---- one project ------------------------------------------------------------------------ */
function projOne(box){
  const p=PROJ.one;
  const top=pe('div','pj-top');top.append(pbtn('‹ Projects',projBack,'pj-quiet'));
  if(!p){box.append(top,pe('p','mut pj-pad','loading…'));return}
  if(p.error){box.append(top,pe('p','pj-err',p.error));return}
  const h=pe('div','pj-h');h.append(pe('h2','',p.title||p.name),pe('p','pj-sub',p.template_label+(p.repo?' · '+p.repo:'')));
  top.append(h);box.append(top);
  if(p.broken)box.append(pe('p','pj-warn pj-pad','Stopped while being made: '+p.broken));

  const links=pe('section','pj-sec');links.append(pe('h3','','Where it is'));
  const lr=pe('div','pj-links');
  if(p.repo_url)lr.append(plink('Repository',p.repo_url));
  const nl=p.netlify||{},sb=p.supabase||{},last=p.last||{};
  if(nl.url)lr.append(plink('Live site',nl.url));
  if(last.preview&&last.preview.url)lr.append(plink('Last preview ('+last.preview.branch+')',last.preview.url));
  if(nl.admin)lr.append(plink('Netlify',nl.admin));
  if(sb.ref)lr.append(plink('Supabase','https://supabase.com/dashboard/project/'+sb.ref));
  links.append(lr);
  links.append(pe('p','mut','Folder on this machine: '+p.folder+(p.here?'':' (not here)')));
  box.append(links);

  const act=pe('section','pj-sec');act.append(pe('h3','','Do it now'));
  const row=pe('div','pj-row');
  if(nl.site)row.append(pbtn('Deploy a preview',()=>projAct('preview',''),'pact'));
  row.append(pbtn(nl.site?'Ship to production':'Ship the edge functions',async()=>{
    if(!await osConfirm('Ship '+p.name+'?',nl.site?'The main branch is built and goes live for everyone at '+nl.url+'.':'The edge functions on the main branch go live.',{confirmText:'Ship it'}))return;
    projAct('ship')}));
  if(sb.ref)row.append(pbtn('Run new migrations',async()=>{
    if(!await osConfirm('Run '+p.name+'\'s new migrations?','They change the live database. Each runs once, in name order, and a failed one leaves nothing half done.',{confirmText:'Run them'}))return;
    projAct('migrate')}));
  act.append(row);
  if(PROJ.busy)act.append(pe('p','mut','Working on it…'));
  if(PROJ.said){
    const line=pe('p',PROJ.said.startsWith('[')?'pj-err':'pj-ok'),m=PROJ.said.match(/https?:\/\/[^\s)]+/);
    if(m){const at=PROJ.said.indexOf(m[0]);line.append(document.createTextNode(PROJ.said.slice(0,at)),plink(m[0],m[0]),document.createTextNode(PROJ.said.slice(at+m[0].length)))}
    else line.textContent=PROJ.said;
    act.append(line);
  }
  box.append(act);

  const gh=pe('section','pj-sec');gh.append(pe('h3','','On GitHub'));
  if(p.github_error)gh.append(pe('p','pj-err',p.github_error));
  const hd=p.head||{};
  if(hd.sha)gh.append(pe('p','','Newest on '+p.branch+': '+hd.sha.slice(0,7)+' "'+(hd.message||'')+'" by '+(hd.author||'someone')));
  const prs=p.pulls||[];
  if(!prs.length)gh.append(pe('p','mut','No open pull requests.'));
  prs.forEach(pr=>{const r=pe('div','pj-pr');r.append(pe('span','','#'+pr.number+' '+pr.title+' ('+pr.head+')'));
    if(nl.site)r.append(pbtn('Preview it',()=>projAct('preview',pr.head)));if(pr.url)r.append(plink('Open',pr.url));gh.append(r)});
  box.append(gh);

  const au=pe('section','pj-sec');au.append(pe('h3','','What may run on its own'));
  const sg=pe('div','seg pj-seg');
  (PROJ.d.autonomy||[]).forEach(a=>sg.append(pbtn(a.id==='previews'?'Previews run on their own':'Everything asks',()=>projDo('aut',()=>projApi('/api/projects/'+encodeURIComponent(p.name)+'/autonomy','PUT',{autonomy:a.id})),p.autonomy===a.id?'on':'')));
  au.append(sg,pe('p','mut',p.autonomy_words));box.append(au);

  const tm=pe('section','pj-sec');tm.append(pe('h3','','Team and missions'));
  const team=pe('div','pj-row');(p.team||[]).forEach(n=>team.append(pbtn('@'+n,()=>{if(typeof agentEdit==='function')agentEdit(n)},'pj-chip')));tm.append(team);
  (p.missions||[]).forEach(m=>{const r=pe('div','pj-pr');r.append(pe('span','',m.name),pe('span',m.on?'pj-ok':'mut',m.on?'on':(m.exists?'off':'gone')));
    if(m.exists)r.append(pbtn('Open',()=>{openApp('mission');setTimeout(()=>{if(typeof jobStudio==='function')jobStudio(m.name)},60)}));tm.append(r)});
  tm.append(pe('p','mut','Missions start off. Turning one on is what lets it run on a push, a pull request or a release.'));
  box.append(tm);

  const fg=pe('section','pj-sec');fg.append(pbtn('Forget this project here',async()=>{
    if(!await osConfirm('Forget '+p.name+' here?','Its missions and its settings here go. The repository, the site and the database are left as they are.',{danger:true,confirmText:'Forget it'}))return;
    await projDo('forget',()=>projApi('/api/projects/'+encodeURIComponent(p.name),'DELETE'));projBack();
  },'pj-quiet pj-danger'));box.append(fg);
}
async function projAct(what,branch){
  if(PROJ.busy)return;PROJ.busy=what;PROJ.said='';projPaint();
  try{const r=await projApi('/api/projects/'+encodeURIComponent(PROJ.name)+'/do/'+what,'POST',{branch:branch||''});PROJ.said=r.said||''}
  catch(e){PROJ.said='[error] '+e.message}
  PROJ.busy='';projLoad();
}
