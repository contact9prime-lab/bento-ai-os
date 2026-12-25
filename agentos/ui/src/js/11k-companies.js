/* ---------------- Settings → Companies ----------------
   Asked for as "where is the place in the settings where I can define companies and attach
   folders, management of the companies? I need it in the settings". The companies lived only
   in the Office's ▦ Company panel, which is where departments are DESIGNED. This tab is where
   the companies themselves are managed: every company you keep (open or parked), its name,
   line and objective, a new one, the folders it works in, its departments at a glance, and
   whether it is in your Brief.

   Nothing new is decided here. Each control is a route the panel or the CLI already uses:
   /api/companies (list, create, open, remove), /api/companies/one (one company, open or parked,
   and its name, line and objective), /api/company/folders (company.set_folders, the same checks
   the panel gets), /api/brief/schedule (the Brief's per-company switch).

   The tab is split into sub-sections by the cards' titles (SETSUBS in 11l-setsubs.js), so the
   cards are drawn as children of `.set-subroot`. Everything is text nodes or esc()'d: a company's
   name is the person's words. TUI: `bento company companies|new|open|drop|folders`. SUI: the
   same page. A Zero has no companies of its own (ZERO_TABS_HIDDEN). */
var COSET={list:[],sel:'',d:null,brief:[],err:'',ferr:'',busy:false};

/* One picker at the top decides what the sections below are about: the Default company
   (every agent, and everything outside a company) or one of your companies. Asked for as
   "the settings for the company need to be more intuitive" and "everywhere is the default
   company, just to make it clear". '@default' is the Default company; '' is an open company
   that has no id yet (a single company is given one when it first needs it). */
var CO_DEFAULT='@default';
async function coSetPaint(){
  const box=document.getElementById('co-set');if(!box)return;
  try{
    const [l,b]=await Promise.all([apiJSON('/api/companies'),apiJSON('/api/brief').catch(()=>({}))]);
    COSET.worlds=l.worlds||[];      // names only, from the companies route: the World's routes are the scene's
    COSET.list=l.companies||[];COSET.max=l.max||8;COSET.brief=b.companies||[];
    COSET.briefOn=!(b.schedule&&b.schedule.on===false);
    if(COSET.sel!==CO_DEFAULT){
      const want=COSET.list.find(c=>c.id&&c.id===COSET.sel)||COSET.list.find(c=>c.active)||COSET.list[0];
      COSET.sel=want?want.id:CO_DEFAULT;
    }
    COSET.d=COSET.sel===CO_DEFAULT?null:await apiJSON('/api/companies/one?id='+encodeURIComponent(COSET.sel));
    COSET.ppl=COSET.d?await apiJSON('/api/companies/people').catch(()=>null):null;
    COSET.err='';
  }catch(e){COSET.err=e.message||String(e)}
  coSetDraw();
}

function coSetTop(){
  const L=COSET.list,full=L.length>=(COSET.max||8);
  return `<div class="co-top" data-f="company default company pick choose switch manage">
    <label class="co-top-pick"><span>Settings for</span><select id="co-pick" aria-label="Which company these settings are for">
      <option value="${CO_DEFAULT}"${COSET.sel===CO_DEFAULT?' selected':''}>Default company · every agent</option>
      ${L.map(c=>`<option value="${esc(c.id)}"${c.id===COSET.sel?' selected':''}>${esc(c.name)}${c.active?' (open)':''}</option>`).join('')}
    </select></label>
    <button class="endbtn" id="co-add"${full?' disabled title="You keep as many companies as you can here. Remove one first."':''}>＋ New company</button>
    <button class="endbtn" onclick="spcoGet()" title="Companies other people shared on the Bento Registry">Get one</button></div>`;
}

/* the company as the Companies app shows it (12c), with the two doors this page is asked for most */
function coSetBand(box,d){
  const at=box.querySelector('[data-co-band]');if(!at||!d)return;
  const c=((COSET.ppl||{}).companies||[]).find(x=>(x.id||'')===(d.id||''));
  at.replaceChildren(kInline(kHead({pic:kRooms(coRooms({departments_list:(c&&c.departments_list)||[]})),eyebrow:d.active?'Open now':'Kept as you left it',title:d.name,sub:d.about||'',
    actions:[kBtn('Its people',()=>{COPG.sel=d.id||d.name;openApp('spaces');refreshApp('spaces')},{kind:'primary'}),kBtn('New agent',()=>agentEdit(''),{icon:'plus'}),
      kBtn('Share it',()=>regPublishFrom('company',d.id||''),{kind:'quiet',title:'Put its people, look and work on the Bento Registry. Memories and keys never go.'})]})));
}
function coSetDraw(){
  const box=document.getElementById('co-set');if(!box)return;
  box.classList.add('set-subroot');
  if(COSET.err){box.innerHTML=`<div class="pgroup"><h3>About</h3><p class="co-bad">${esc(COSET.err)}</p></div>`;return}
  const L=COSET.list,d=COSET.d,def=COSET.sel===CO_DEFAULT,full=L.length>=(COSET.max||8);
  const n=(k,w)=>k+' '+w+(k===1?'':'s');
  const people=k=>n(k,'person').replace('persons','people');
  const briefOn=name=>{const b=COSET.brief.find(x=>x.name===name);return !b||b.on};
  const sw=(attr,on,label,dis)=>`<label class="psw"><input type="checkbox" ${attr}${on?' checked':''}${dis?' disabled':''} aria-label="${esc(label)}"><i></i></label>`;
  // About: the Default company says what it is and lists your companies; a company is its line,
  // objective and whether it is open
  const about=def?`<div class="pgroup" data-f="default company about every agent companies list"><h3>About the Default company</h3>
      <div class="ghint">Every agent, and everything that isn't in one of your companies: agents in no department, and chats in the Default company. Its rules apply everywhere unless a company sets its own.</div>
      ${L.length?L.map(c=>`<div class="prow co-set-row"><div class="pl"><div class="co-set-name"><b>${esc(c.name)}</b>${c.active?' <span class="co-set-tag">open now</span>':''}</div>
          <div class="pdesc">${c.about?esc(c.about)+' · ':''}${n(c.departments,'department')} · ${people(c.people)} · ${n(c.missions||0,'mission')}</div></div>
          <div class="pc co-set-acts"><button class="endbtn" data-co-sel="${esc(c.id)}">Settings</button></div></div>`).join('')
        :'<p class="mut co-set-empty">You don’t keep a company yet. Every agent works for the Default company.</p>'}</div>`
    :d?`
      <div class="pgroup" data-f="company about name line objective goal open remove"><h3>About ${esc(d.name)}</h3>
      <div class="ghint">${d.active?'Open now: the Office, Chat and new missions belong to it.':'Kept as it is. Open it to work in it.'} ${people((d.departments||[]).reduce((s,x)=>s+(x.people||0),0))} in ${n((d.departments||[]).length,'department')}.</div>
      <div data-co-band data-f="company people agents share export registry"></div>
      ${pRow('Name',`<input id="co-s-name" maxlength="48" value="${esc(d.name)}" aria-label="Company name">`,{desc:'What it is called everywhere.',f:'company name rename'})}
      ${pRow('What it does',`<input id="co-s-about" maxlength="200" value="${esc(d.about||'')}" placeholder="One line, e.g. a kids learning YouTube channel" aria-label="What it does">`,
        {desc:'Your agent reads it to tell this business from your others.',f:'company line about what it does'})}
      ${pRow('Goal',`<textarea id="co-s-goal" rows="2" maxlength="400" placeholder="What should it achieve?" aria-label="Goal">${esc(d.objective||'')}</textarea>`,
        {desc:'What the company is for. Its departments and missions work towards it.',stack:true,f:'company objective goal'})}
      ${pRow('Principles',`<textarea id="co-s-principles" rows="4" maxlength="3000" placeholder="One a line, e.g.&#10;Original work only, never copy an artist&#10;Say where every number came from" aria-label="Principles">${esc((d.principles||[]).join('\n'))}</textarea>`,
        {desc:'How its work is done. Its agents hear these with their soul.',stack:true,f:'company principles values rules soul culture',
         more:'The lead, each mission’s orchestrator and the people in its departments work by these, and the bosses and the auditor check finished work against them. They never give anyone more permissions. Up to 12 lines.'})}
      <div class="co-set-go">${d.active?'':`<button class="endbtn" data-co-open="${esc(d.id)}">Open it</button>`}
        ${d.active||!d.id?'':`<button class="endbtn co-set-del" data-co-del="${esc(d.id)}" data-co-name="${esc(d.name)}">Remove…</button>`}</div>
      ${COSET.cerr?`<div class="co-bad" role="alert">${esc(COSET.cerr)}</div>`:''}</div>`:'';
  // Working together: who may ask whom here, painted by coTalkPaint
  const talk=`<div class="pgroup" data-f="working together talk message ask each other swarm matrix who may ask whom limits"><h3>Working together</h3>
      <div class="ghint">${def?'How agents ask each other for help, everywhere a company doesn’t say otherwise.'
        :`How agents ask each other while working in ${esc(d?d.name:'this company')}. An empty cell follows the Default company.`}</div>
      <div id="co-talk"><p class="mut">loading…</p></div>
      ${def?pRow('Limits','<div id="s-team-limits" class="team-limits mut">loading…</div>',
        {stack:true,desc:'How far agents can go when they ask each other.',more:'Limits count per task and apply from the next question.',
         f:'team limits hops budget clarify ask back huddle rounds agents swarm'}):''}</div>`;
  const hand=`<div class="pgroup" data-f="handing work over hand off handover delegate route routing lead department firm advise learned"><h3>Handing work over</h3>
      <div class="ghint">When you ask for something, Bento works out which department or agent does it and tells your agent first. Hand-overs that come back well teach it who does what.</div>
      <div id="co-hand"><p class="mut">loading…</p></div></div>`;
  const ways=`<div class="pgroup" data-f="how you want things done ways native extension tool server mcp skill remember choice prefer"><h3>How you want things done</h3>
      <div class="ghint">When your agent could do a job itself or with an extension, it asks you once and keeps your answer here.</div>
      <div id="co-ways"><p class="mut">loading…</p></div></div>`;
  const depts=d?`<div class="pgroup" data-f="company departments people heads design office"><h3>Departments</h3>
      <div class="ghint">Who works in each department. Add or move people under Its people. You design the rooms in the Office.</div>
      ${d.departments.length?d.departments.map(x=>`<div class="prow"><div class="pl"><b>${esc(x.name)}</b>
        <div class="pdesc">${x.head?'Head '+esc(x.head)+' · ':''}${people(x.people)}${x.about?' · '+esc(x.about):''}</div></div></div>`).join('')
        :`<p class="mut">${esc(d.name)} has no departments yet.</p>`}
      <div class="co-set-go"><button class="endbtn" id="co-d-go">${d.active?'Design departments in the Office':'Open '+esc(d.name)+' and design its departments'}</button></div></div>`:'';
  // Its desktop: the scene behind the windows and the theme, when this company is open
  const scenes=typeof IMMERSIVE_SCENES!=='undefined'?IMMERSIVE_SCENES:[];
  let themes={};try{themes=allThemes()}catch(e){}
  const opt=(v,t,cur)=>`<option value="${esc(v)}"${v===cur?' selected':''}>${esc(t)}</option>`;
  const left=d&&!d.scene?Object.keys(d.scenes||{}).sort().map(n=>(IMMERSIVE_NAMES[d.scenes[n]]||d.scenes[n])+' on desktop '+n).join(', '):'';
  const coWorld=d?(d.world||((COSET.list||[]).find(c=>c.id===d.id)||{}).world||''):'';
  const desk=d?`<div class="pgroup" data-f="company desktop scene theme look town mind office world appearance per company"><h3>Its desktop</h3>
      <div class="ghint">What the desktop shows while ${esc(d.name)} is open, on every screen of yours.</div>
      ${pRow('Scene',`<select id="co-s-scene" aria-label="Scene for ${esc(d.name)}">${opt('',left?'As you left it':'Whatever the desktop shows',d.scene||'')}${left?opt('desktop','Whatever this browser uses',''):''}${scenes.map(k=>opt(k,IMMERSIVE_NAMES[k]||k,d.scene||'')).join('')}</select>`,
        {desc:d.scene?'It opens on this scene, on every desktop.':left?left+'.':'It has no scene of its own.',more:'With two or more companies, a scene or theme you pick while one is open is kept for it. '+'You can also set it from the desktop: open the company, press the scene button beside the desktop numbers and tick Keep this scene.',f:'company scene town mind office world aurora'})}
      ${d.scene==='world'&&(COSET.worlds||[]).length?pRow('World',`<select id="co-s-world" aria-label="World for ${esc(d.name)}">${opt('','Whichever this browser last opened',coWorld)}${COSET.worlds.map(w=>opt(w.id,w.name+(w.builtin?'':' (yours)'),coWorld)).join('')}</select>`,
        {desc:coWorld?'It opens this world.':'It opens the world this browser showed last.',more:'A world you built, or a scene you got from the registry, shows here once it is in the World’s list.',f:'company world scene registry lantern canal'}):''}
      ${pRow('Theme',`<select id="co-s-theme" aria-label="Theme for ${esc(d.name)}">${opt('','Whatever this browser uses',d.theme||'')}${Object.keys(themes).map(k=>opt(k,themes[k].label||themes[k].name||k,d.theme||'')).join('')}${d.theme&&!themes[d.theme]?opt(d.theme,d.theme+' (not on this browser)',d.theme):''}</select>`,
        {desc:d.theme?'It opens in this theme.':'It has no theme of its own.',f:'company theme colours nova porcelain dark light'})}</div>`:'';
  const folders=d?`<div class="pgroup" data-f="company folders files read write access attach"><h3>Folders</h3>
      <div class="ghint">The folders ${esc(d.name)}’s departments and missions may read and write. Your own agent keeps your account’s folders.</div>
      ${companyFoldersHTML(d.folders,COSET.ferr,false)}</div>`:'';
  const brief=`<div class="pgroup" data-f="company brief morning briefing in the brief on off"><h3>In your Brief</h3>
      <div class="ghint">The Brief is what your missions leave for you, sent at the times you set in the Brief app.</div>
      ${pRow('Send me the Brief',sw('id="co-brief-all"',COSET.briefOn,'Send me the Brief'),
        {desc:COSET.briefOn?'It comes at its times, with every company switched on below.':'Off. Nothing is sent; the Brief app still has every item.',
         f:'brief on off send me the brief morning'})}
      ${(def?L:L.filter(c=>c.id===COSET.sel)).map(c=>pRow(c.name,sw(`data-co-brief="${esc(c.name)}"`,briefOn(c.name),c.name+' in your Brief',!COSET.briefOn),
        {desc:briefOn(c.name)?'Its items are in the Brief you are sent.':'Left out of the Brief you are sent. Its items stay in the Brief app.',f:'brief '+c.name})).join('')}
      <div class="co-set-go"><button class="endbtn" id="co-brief-open">Set its times in the Brief app</button></div></div>`;
  // what a pack just made stays in view after the repaint its install causes
  const indDone=typeof INDUSTRY!=='undefined'&&INDUSTRY.at.set&&INDUSTRY.at.set.done;
  const add=(COSET.adding||!L.length||indDone)?`<div class="pgroup" data-f="new company create start another business industry pack template solar clinic restaurant shop real estate agency manufacturer software"><h3>A new company</h3>
      <div class="ghint">It gets its own office, people, memory and folders, and opens straight away. The one you have now is kept as it is.</div>
      <div class="co-ind-h">Start from an industry</div>
      <div class="co-ind" data-ind-host="set"></div>
      <div class="co-ind-h">Or start an empty one</div>
      ${pRow('Name',`<input id="co-n-name" maxlength="48" placeholder="e.g. Homes" aria-label="New company's name">`,{f:'new company name'})}
      ${pRow('What it does',`<input id="co-n-about" maxlength="200" placeholder="e.g. three rented apartments" aria-label="What it does">`,{f:'new company about'})}
      ${pRow('Goal',`<input id="co-n-goal" maxlength="400" placeholder="optional" aria-label="Goal">`,{f:'new company objective goal'})}
      <div class="co-set-go"><button class="endbtn" id="co-n-go"${full?' disabled':''}>Start it</button></div></div>`:'';
  box.innerHTML=coSetTop()+about+desk+talk+hand+ways+depts+folders+brief+add;
  coSetBand(box,d);
  coSetWire(box);
  coHandPaint();
  coWaysPaint();
  if(typeof industryMount==='function')industryMount(box.querySelector('[data-ind-host="set"]'),'set',()=>coSetPaint());
  coTalkPaint();
  if(def&&typeof paintTeamLimits==='function')paintTeamLimits();
}

/* Who may ask whom, for the company the picker names. The Default company's mode is
   team.talk and its grid is every agent (the cells with no company); a company has a mode of
   its own or the Default company's, and cells for its own people that fall back to the Default
   company's when empty (fabric.matrix(company=), policy.PDP._talk_here). */
async function coTalkPaint(){
  const box=document.getElementById('co-talk');if(!box)return;
  const def=COSET.sel===CO_DEFAULT,d=COSET.d;
  let m={};
  try{m=await apiJSON('/api/team/matrix'+(def?'':'?company='+encodeURIComponent((d&&(d.id||d.name))||'')))}
  catch(e){box.innerHTML=`<p class="co-bad">${esc(e.message||String(e))}</p>`;return}
  const words={matrix:'Ask me first',swarm:'Swarm: they work together freely',off:'Off'};
  const deflt=(cfg.team&&cfg.team.talk)||'matrix';
  const mode=def?(m.talk||'matrix'):(m.own_talk||'');
  const opts=def?Object.entries(words):[['','Default company’s: '+(words[deflt]||deflt).split(':')[0]],...Object.entries(words)];
  const names=m.agents||[],cells=m.cells||{},base=m.base||{},eff=m.talk||'matrix';
  const head=pRow('Agents message each other',`<select id="co-talk-mode" aria-label="How agents message each other">${opts.map(([v,l])=>
      `<option value="${esc(v)}"${v===mode?' selected':''}>${esc(l)}</option>`).join('')}</select>`,
    {desc:'Let an agent ask a colleague for help in the middle of a task.',
     more:'Ask me first: you are asked the first time, and Allow & remember fills the cell. Swarm: every cell you haven’t blocked is open, and your lead hands your specialists work without asking. A colleague answers with its own model and permissions.',
     f:'talk mode swarm matrix off ask me first'});
  let grid='';
  // the open company may decide it per department instead (company.dept_matrix): colleagues in
  // one department may ask each other, and department cells decide between departments
  let dm=null;
  if(!def&&d&&d.active&&(d.departments||[]).length>=2){try{dm=(await apiJSON('/api/team/matrix')).departments||null}catch(e){}}
  const level=dm?`<div class="tm-legend"><button class="co-link tm-level co-lv" data-mode="${dm.mode==='department'?'agent':'department'}">${dm.mode==='department'?'Decide it per agent instead':'Decide it per department instead'}</button></div>`:'';
  if(eff!=='off'&&dm&&dm.mode==='department'){
    box.innerHTML=head+'<div class="team-matrix co-grid" id="co-dgrid"></div>';
    paintDeptMatrix(box.querySelector('#co-dgrid'),dm,eff);
    coTalkWire(box,def,d,words);
    return;
  }
  if(eff==='off')grid=`<p class="mut co-talk-off">Off${def?'':' in '+esc(d.name)}. Agents can’t message each other here.</p>`;
  else if(names.length<2)grid=`<p class="mut">${def?'You need at least two agents':'This company needs at least two people'} before they can message each other.</p>`;
  else{
    const dflt=v=>v==='allow'?'allow':v==='deny'?'block':eff==='swarm'?'swarm':'ask';
    grid=`<div class="team-matrix co-grid"><table><tr><th></th>${names.map(x=>`<th>${avatarImg(x,'')}${esc(x)}</th>`).join('')}</tr>
      ${names.map(a=>`<tr><th class="tm-row">${avatarImg(a,'')}${esc(a)}</th>${names.map(b=>{
        if(a===b)return '<td><div class="tm-self" aria-hidden="true"></div></td>';
        const own=cells[a+'>'+b]||'',inh=def?'':(base[a+'>'+b]||'');
        const v=own||inh,cls=(v==='allow'?'allow':v==='deny'?'deny':eff==='swarm'?'swarm':'')+(own||def?'':' inherited');
        const said=own?dflt(own):def?dflt(''):'as Default: '+dflt(inh);
        return `<td><button class="tm-cell ${cls}" data-a="${esc(a)}" data-b="${esc(b)}" data-v="${own}" title="${esc(a)} → ${esc(b)}: ${esc(said)}" aria-label="${esc(a)} may ask ${esc(b)}: ${esc(said)}">${esc(own||def?dflt(own):dflt(inh))}</button></td>`}).join('')}</tr>`).join('')}</table></div>
      <div class="tm-legend">Rows ask, columns answer. Tap a cell to switch between ${def?'ask':'the Default company’s'}, allow and block.${def?'':' A faded cell follows the Default company.'}</div>`;
  }
  box.innerHTML=head+grid+level;
  coTalkWire(box,def,d,words);
}
function coTalkWire(box,def,d,words){
  box.querySelector('.co-lv')?.addEventListener('click',e=>teamMatrixLevel(e.target.dataset.mode));
  const sel=box.querySelector('#co-talk-mode');
  if(sel)sel.onchange=async()=>{
    try{
      if(def){const r=await fetch('/api/config',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({team:{talk:sel.value}})});
        if(!r.ok)throw new Error('could not save');cfg.team={...(cfg.team||{}),talk:sel.value}}
      else{const j=await apiJSON('/api/companies/talk',{method:'PUT',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({company:(d&&(d.id||d.name))||'',talk:sel.value})});if(j&&j.error)throw new Error(j.error)}
      toast('✓ '+(sel.value?words[sel.value].split(':')[0]:'Follows the Default company'));
    }catch(e){toast(e.message||String(e),{kind:'err'})}
    if(!def&&!COSET.sel)await coSetPaint();else coTalkPaint();
  };
  box.querySelectorAll('.co-grid:not(#co-dgrid) .tm-cell').forEach(btn=>btn.onclick=async()=>{
    const next={'':'allow',allow:'deny',deny:'ask'}[btn.dataset.v]||'ask';
    const r=await fetch('/api/team/matrix',{method:'PUT',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({from:btn.dataset.a,to:btn.dataset.b,effect:next,...(def?{}:{company:(d&&(d.id||d.name))||''})})})
      .then(r=>r.json()).catch(()=>({error:'the server did not answer'}));
    if(r.error){toast(r.error,{kind:'err'});return}
    coTalkPaint();
  });
}

function coSetWire(box){
  box.querySelectorAll('[data-co-sel]').forEach(b=>b.onclick=()=>{COSET.sel=b.dataset.coSel;COSET.ferr='';coSetPaint()});
  const pick=box.querySelector('#co-pick');if(pick)pick.onchange=()=>{COSET.sel=pick.value;COSET.ferr='';COSET.adding=false;coSetPaint()};
  const addb=box.querySelector('#co-add');if(addb)addb.onclick=()=>{COSET.adding=true;coSetDraw();
    if(typeof setSubShow==='function')setSubShow('New company');const f=document.getElementById('co-n-name');if(f)f.focus()};
  box.querySelectorAll('[data-co-open]').forEach(b=>b.onclick=()=>coSetOpen(b.dataset.coOpen,b));
  box.querySelectorAll('[data-co-del]').forEach(b=>b.onclick=()=>coSetRemove(b.dataset.coDel,b.dataset.coName,b));
  const ed=(id,key)=>{const e=box.querySelector('#'+id);if(e)e.onchange=()=>coSetEdit({[key]:e.value},e)};
  ed('co-s-name','name');ed('co-s-about','about');ed('co-s-goal','objective');ed('co-s-principles','principles');
  const look=(id,key)=>{const e=box.querySelector('#'+id);if(e)e.onchange=()=>coSetDesktop({[key]:e.value},e)};
  look('co-s-scene','scene');look('co-s-theme','theme');look('co-s-world','world');
  const go=box.querySelector('#co-n-go');if(go)go.onclick=()=>coSetCreate(go);
  const dg=box.querySelector('#co-d-go');if(dg)dg.onclick=()=>coSetDesign(dg);
  box.querySelectorAll('[data-co-brief]').forEach(c=>c.onchange=()=>coSetBrief(c.dataset.coBrief,c.checked,c));
  const ball=box.querySelector('#co-brief-all');if(ball)ball.onchange=()=>coSetBriefAll(ball.checked,ball);
  const bopen=box.querySelector('#co-brief-open');if(bopen)bopen.onclick=()=>openApp('brief');
  const fsec=box.querySelector('.pgroup[data-f^="company folders"]');
  if(fsec&&COSET.d)companyFoldersWire(fsec,COSET.d.folders,coSetFolders);
}

async function coSetCall(url,method,body,ctl){
  if(ctl)ctl.disabled=true;
  try{const j=await apiJSON(url,{method,headers:{'Content-Type':'application/json'},body:body?JSON.stringify(body):undefined});
    if(j&&j.error)throw new Error(j.error);return j}
  finally{if(ctl)ctl.disabled=false}
}
async function coSetEdit(fields,ctl){
  try{const j=await coSetCall('/api/companies/one','PUT',{id:COSET.sel,...fields},ctl);
    COSET.cerr='';toast('✓ Saved');if(typeof setSavedMark==='function')setSavedMark(true);
    if(fields.name)await coSetPaint()}
  catch(e){COSET.cerr=e.message||String(e);toast('could not save: '+COSET.cerr,{kind:'err'});coSetDraw()}
}
/* A company's own scene or theme. The open company's shows at once (companyLookSet). */
async function coSetDesktop(fields,ctl){
  try{const j=await coSetCall('/api/companies/desktop','PUT',{id:COSET.sel,...fields},ctl);
    toast('✓ Saved');if(typeof setSavedMark==='function')setSavedMark(true);
    const open=(j.companies||[]).find(c=>c.active);
    if(open&&typeof companyLookSet==='function')companyLookSet(open);
    await coSetPaint()}
  catch(e){toast('could not save: '+(e.message||e),{kind:'err'});coSetDraw()}
}
async function coSetOpen(id,ctl){
  try{const j=await coSetCall('/api/companies/active','PUT',{id},ctl);
    COSET.sel=id;
    if(typeof officeLoad==='function')officeLoad();await coSetPaint()}
  catch(e){toast('could not open it: '+(e.message||e),{kind:'err'})}
}
async function coSetRemove(id,name,ctl){
  if(!await osConfirm(`Remove ${name}?`,'Its desks and missions are switched off. Its agents, missions and memory are kept, so nothing is lost.'))return;
  try{const j=await coSetCall('/api/companies/'+encodeURIComponent(id),'DELETE',null,ctl);
    toast(`${name} is off your list`+(j.switched_off&&j.switched_off.length?`; ${j.switched_off.length} missions switched off`:''));
    if(COSET.sel===id)COSET.sel='';await coSetPaint()}
  catch(e){toast('could not remove it: '+(e.message||e),{kind:'err'})}
}
async function coSetCreate(ctl){
  const v=id=>((document.getElementById(id)||{}).value||'').trim();
  const name=v('co-n-name');if(!name){const e=document.getElementById('co-n-name');if(e)e.focus();return}
  try{const j=await coSetCall('/api/companies','POST',{name,about:v('co-n-about'),objective:v('co-n-goal')},ctl);
    toast(`✓ ${j.company.name} is started and open`);COSET.sel=j.company.id||'';COSET.adding=false;
    if(typeof officeLoad==='function')officeLoad();await coSetPaint();
    if(typeof setSubShow==='function')setSubShow('About')}
  catch(e){toast('could not start it: '+(e.message||e),{kind:'err'})}
}
async function coSetFolders(body,ctl){
  try{const j=await coSetCall('/api/company/folders','PUT',{company:(COSET.d&&COSET.d.folders&&COSET.d.folders.id)||COSET.sel||'',...body},ctl);
    COSET.ferr='';COSET.d.folders=j;
    toast(j.inherit?`${j.company} uses your account's folders`
      :`${j.company} works in ${j.folders.length} ${j.folders.length===1?'folder':'folders'}`)}
  catch(e){COSET.ferr=e.message||String(e);toast(COSET.ferr,{kind:'err'})}
  coSetDraw();
}
async function coSetBrief(name,on,ctl){
  try{await coSetCall('/api/brief/schedule','PUT',{companies:{[name]:on}},ctl);
    toast(on?`${name} is in your Brief`:`${name} is left out of your Brief`);
    const b=COSET.brief.find(x=>x.name===name);if(b)b.on=on}
  catch(e){toast('could not save: '+(e.message||e),{kind:'err'});if(ctl)ctl.checked=!on}
}
/* The account's own switch (brief.on): off keeps the times and the items, and sends nothing. */
async function coSetBriefAll(on,ctl){
  try{await coSetCall('/api/brief/schedule','PUT',{on},ctl);COSET.briefOn=on;
    toast(on?'Your Brief is on':'Your Brief is off. Nothing is sent until you switch it on')}
  catch(e){toast('could not save: '+(e.message||e),{kind:'err'});if(ctl)ctl.checked=!on}
  coSetDraw();
}
async function coSetDesign(ctl){
  const d=COSET.d;if(!d)return;
  if(!d.active){try{await coSetCall('/api/companies/active','PUT',{id:d.id},ctl);if(typeof officeLoad==='function')await officeLoad()}
    catch(e){toast('could not open it: '+(e.message||e),{kind:'err'});return}}
  openApp('office');setTimeout(()=>{if(typeof officeCompany==='function')officeCompany(true)},500);
}

/* Handing work over (dispatch.py): how firmly, how it has gone, a dry run, and what was learned.
   Every line is a row the server counted; nothing here is worked out by the page. */
const CO_HAND_MODES=[['firm','Firm'],['advise','Advise'],['off','Off']];
const CO_HAND_SAY={firm:'When someone on your team does that kind of work, your agent hands it over. Its own shell, files and web are off for it.',
  advise:'Your agent is told who owns each request and decides. It keeps all its tools.',
  off:'Your agent decides on its own, as it did before.'};
const CO_HAND_DID={handed:'handed to',built:'built',kept:'kept it',answered:'answered',looked:'looked'};
async function coHandPaint(){
  const box=document.getElementById('co-hand');if(!box)return;
  let h;
  try{h=await apiJSON('/api/company/handoffs')}
  catch(e){box.innerHTML=`<p class="co-bad">${esc(e.message||String(e))}</p>`;return}
  const sm=h.summary||{};
  const rows=(h.recent||[]).filter(r=>r.kind==='work').slice(0,8);
  const learned=(h.routes||[]).slice(0,16);
  box.innerHTML=`${pRow('How firmly',`<select id="co-hand-mode" aria-label="How firmly work is handed over">${CO_HAND_MODES.map(([v,l])=>
      `<option value="${v}"${h.mode===v?' selected':''}>${l}</option>`).join('')}</select>`,
      {desc:CO_HAND_SAY[h.mode]||'',more:'A hand-over still passes your permissions like any other step, and ethics read it as before. Firm only takes tools away from your agent for that one request; nobody gets more. Say “do it yourself” in a request to keep it with your agent.',
       f:'hand over firm advise off how firmly'})}
    <div class="co-hand-sum">${sm.work?`In the last ${esc(String(sm.days))} days, ${esc(String(sm.handed))} of ${esc(String(sm.work))} requests that were work went to the team, and ${esc(String(sm.came_back))} came back.${sm.kept_when_clear?` Your agent kept ${esc(String(sm.kept_when_clear))} that a department clearly owned.`:''}`
      :'Nothing handed over yet. Each request that is work is counted here.'}</div>
    <div class="co-hand-try"><input id="co-hand-q" maxlength="400" placeholder="Try a request, e.g. draft a launch post" aria-label="A request to check"
      value="${esc(COSET.handQ||'')}"><button class="endbtn" id="co-hand-go">Who does it?</button></div>
    ${COSET.handA?`<div class="co-hand-ans"><b>${esc(COSET.handA.says)}</b>${COSET.handA.firm?'<span class="mut">Your agent’s own work tools would be off for it.</span>':''}</div>`:''}
    ${rows.length?`<div class="co-hand-sec">Lately</div><ul class="co-hand-list">${rows.map(r=>`<li><span class="co-hand-did co-hand-${esc(r.did)}">${esc(CO_HAND_DID[r.did]||r.did)}${r.handed_to?' '+esc(r.handed_to):''}</span>
      <span class="co-hand-req">${esc(r.request||'')}</span>${r.decided&&r.decided!==r.handed_to?`<span class="mut">Bento said ${esc(r.decided)}</span>`:''}</li>`).join('')}</ul>`:''}
    ${learned.length?`<div class="co-hand-sec">Learned <button class="pact co-hand-forget" data-all="1">Forget all</button></div>
      <div class="co-hand-routes">${learned.map(r=>`<span class="co-hand-route" title="${esc(String(r.uses))} times">${esc(r.said||r.word)} → ${esc(r.owner)}
        <button aria-label="Forget ${esc(r.said||r.word)} for ${esc(r.owner)}" data-owner="${esc(r.owner)}" data-word="${esc(r.word)}">×</button></span>`).join('')}</div>`:''}`;
  const sel=box.querySelector('#co-hand-mode');
  if(sel)sel.onchange=async()=>{
    try{await coSetCall('/api/company/handoff','PUT',{mode:sel.value},sel);toast('✓ Hand-over is '+sel.value.toLowerCase())}
    catch(e){toast('could not save: '+(e.message||e),{kind:'err'})}
    coHandPaint();
  };
  const q=box.querySelector('#co-hand-q'),go=box.querySelector('#co-hand-go');
  const check=async()=>{
    COSET.handQ=q.value.trim();if(!COSET.handQ)return;
    try{COSET.handA=await coSetCall('/api/company/handoffs/check','POST',{text:COSET.handQ},go)}
    catch(e){toast(e.message||String(e),{kind:'err'});return}
    coHandPaint();
  };
  if(go)go.onclick=check;
  if(q)q.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();check()}};
  box.querySelectorAll('.co-hand-routes button, .co-hand-forget').forEach(b=>b.onclick=async()=>{
    if(b.dataset.all&&!await osConfirm('Forget everything learned?','Bento goes back to reading requests against each department’s job alone.'))return;
    const qs=b.dataset.all?'':`?owner=${encodeURIComponent(b.dataset.owner)}&word=${encodeURIComponent(b.dataset.word)}`;
    try{await coSetCall('/api/company/routes'+qs,'DELETE',null,b)}catch(e){toast(e.message||String(e),{kind:'err'})}
    coHandPaint();
  });
}


// How the person wants kinds of work done (agentos/ways.py): what the agent asked once and keeps.
async function coWaysPaint(){
  const box=document.getElementById('co-ways');if(!box)return;
  let w;
  try{w=await apiJSON('/api/ways')}
  catch(e){box.innerHTML=`<p class="co-bad">${esc(e.message||String(e))}</p>`;return}
  const rows=w.ways||[];
  box.innerHTML=`${rows.length?`<ul class="co-ways-list">${rows.map(r=>`<li><span class="co-ways-t">${esc(r.topic)}</span>
      <span class="co-ways-c">${esc(r.label)}</span><span class="mut co-ways-w">${esc(r.where)}</span>
      <button class="endbtn co-ways-x" data-id="${esc(String(r.id))}" aria-label="Forget ${esc(r.topic)}">Forget</button></li>`).join('')}</ul>`
      :'<p class="mut">Nothing yet. Your agent asks the first time a job could go either way.</p>'}
    <div class="co-ways-add"><input id="co-ways-t" maxlength="80" placeholder="Kind of work, e.g. product videos" aria-label="Kind of work">
      <select id="co-ways-c" aria-label="How it is done">${(w.options||[]).map(o=>`<option value="${esc(o.choice)}">${esc(o.label)}</option>`).join('')}</select>
      <label class="co-ways-every"><input type="checkbox" id="co-ways-e"${w.here?'':' checked disabled'}> Every company</label>
      <button class="endbtn" id="co-ways-go">Keep it</button></div>
    ${w.here?`<div class="mut co-ways-note">Without Every company it holds in ${esc(w.here)}.</div>`:''}`;
  box.querySelectorAll('.co-ways-x').forEach(b=>b.onclick=async()=>{
    try{await coSetCall('/api/ways?id='+encodeURIComponent(b.dataset.id),'DELETE',null,b)}catch(e){toast(e.message||String(e),{kind:'err'})}
    coWaysPaint();
  });
  const go=box.querySelector('#co-ways-go'),t=box.querySelector('#co-ways-t');
  const keep=async()=>{
    const topic=t.value.trim();if(!topic){t.focus();return}
    try{await coSetCall('/api/ways','POST',{topic,choice:box.querySelector('#co-ways-c').value,
      everywhere:box.querySelector('#co-ways-e').checked},go);toast('✓ Kept: '+topic)}
    catch(e){toast(e.message||String(e),{kind:'err'});return}
    coWaysPaint();
  };
  if(go)go.onclick=keep;
  if(t)t.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();keep()}};
}
