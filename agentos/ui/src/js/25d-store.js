/* ================= The Store, on the kit =================
   One place to get things, in five tabs: Browse (the Bento Registry, 25b), Connectors (services your
   agent can use: the ones Bento knows, and a search over everything published), Skills, Starter apps,
   and Add your own (an app from a repository, an address or a file). It was seven: Discover was a second
   search for the same connectors, and Build with AI is App Studio's start page.

   Installing itself is elsewhere and unchanged: the consent screen (storeImportStage, 25-files-store),
   the connector's own set-up (mcpPreset, 16), the registry's checked download (regGet, 25b).

   Faces. GUI and SUI: this window. Phone: the same page in one column. TUI: `bento registry`, `bento mcp`,
   `bento studio samples`. `var`: other files set STORE_TAB before this one has run. */
var STORE_TAB=(typeof STORE_TAB==='string'&&STORE_TAB)||'registry';
var STORE_DISC={q:'',results:[],seq:0,ctl:null,said:''};
var STORE_TABS=[['registry','Browse'],['extensions','Connectors'],['skills','Skills'],['apps','Starter apps'],['import','Add your own']];
var STORE_ALIAS={discover:'extensions'};
function storeSetTab(id){STORE_TAB=id;refreshApp('store')}

async function renderStore(body){
  STORE_TAB=STORE_ALIAS[STORE_TAB]||STORE_TAB;
  if(STORE_TAB==='build'){STORE_TAB='registry';openApp('studio');if(typeof studioGoHome==='function')studioGoHome()}
  const tab=STORE_TAB,keep=kKeep(body),old=body.querySelector('[data-store]'),top=old&&old.dataset.store===tab?old.scrollTop:0;
  const draw=(...kids)=>{const r=kRoot(kPage({},kTabs(STORE_TABS.map(([id,label])=>({id,label})),tab,storeSetTab),kids));
    r.dataset.store=tab;body.replaceChildren(r);r.scrollTop=top;if(keep)keep(body)};
  if(tab==='registry'){const box=kEl('div');
    draw(kHead({say:true,title:'Made by people, ready for you',sub:'Apps, agents and whole companies on the Bento Registry. Each one is checked again on this machine before it runs.'}),box);return renderStoreRegistry(box)}
  if(!old||old.dataset.store!==tab)draw(kText('Loading…'));
  try{const kids=await ({extensions:storeConnectors,skills:storeSkills,apps:storeStarters,import:storeOwn}[tab])();
    if(STORE_TAB===tab&&body.isConnected){draw(kids);if(tab==='import')storeFedSearch('');if(tab==='extensions')storeDiscoverPaint()}}
  catch(e){if(STORE_TAB===tab)draw(kEmpty({icon:'bag',title:'The Store couldn’t be read',body:String(e.message||e),action:kBtn('Try again',()=>refreshApp('store'))}))}
}
/* A thing on offer: its name, one line, what it needs, and one button at the foot. */
function storeCard(o){
  const go=o.have?kChip(o.haveWord||'Added','ok'):kBtn(o.button,async()=>{go.disabled=true;try{await o.on()}finally{go.disabled=false}},{size:'sm'});
  return kCard({title:o.title,pic:o.pic,mark:o.icon?{icon:o.icon,tint:o.tint,size:'sm'}:null,body:o.body,foot:[...(o.needs?[kChip(o.needs)]:[]),...(o.more||[]),go]});
}

/* ---- Starter apps ---- */
async function storeStarters(){
  const [d,m]=await Promise.all([apiJSON('/api/store/templates'),apiJSON('/api/store/samples')]);
  return [kHead({say:true,title:'Start with one that works',sub:'Made by Bento. Open one now and change it in App Studio whenever you like.',
      actions:[kBtn('Build one with '+agentName(),()=>{openApp('studio');if(typeof studioGoHome==='function')studioGoHome()},{kind:'primary',icon:'sparkles'})]}),
    kGrid(290,m.samples.map(a=>storeCard({title:a.name,body:a.desc,pic:kAppPic({name:a.name,src:'/assets/apps/'+a.slug+'.webp'}),have:a.installed,button:'Get',
      on:async()=>{const p=await apiJSON('/api/store/samples/'+a.slug);await storeImportStage({package:p.package})}}))),
    kSec({title:'Small ones',sub:'One thing each, open right away.'},kGrid(210,d.templates.map(t=>storeCard({title:t.name,body:t.desc,
      pic:kAppPic({name:t.name,src:'/assets/apps/starter-'+t.id+'.webp'}),have:t.installed,button:'Get',on:()=>storeInstall(t.id)}))))];
}
async function storeInstall(id){
  const r=await fetch('/api/store/install',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id})});
  const d=await r.json();
  if(d.ok)toast(d.name+' is on your desktop',{label:'Open',go:()=>openApp('ua_'+d.id)});else toast(d.error||'It couldn’t be added',{kind:'err'});
  refreshApp('store');
}

/* ---- Connectors: the ones Bento knows, and a search over everything published ---- */
var STORE_GROUP=['Work right away','Web and search','For developers','Apps you already use'];
async function storeConnectors(){
  const [md,cur,reg]=await Promise.all([apiJSON('/api/mcp'),apiJSON('/api/mcp/catalog').catch(()=>({})),apiJSON('/api/mcp/registry').catch(()=>({}))]);
  MCPCFG={};   // keep the full current config so adding one doesn't wipe the rest
  md.servers.forEach(s=>{MCPCFG[s.name]=mcpSnap(s)});
  const manual={};(reg.registry||[]).forEach(x=>{manual[x.name]=x.doc_file});
  const have=new Set(md.servers.map(s=>s.name)),find=kSearch('What do you want to connect? Weather, GitHub, a calendar…',STORE_DISC.q,storeDiscoverSoon);
  find.querySelector('input').id='disc-q';
  const box=kStack();box.dataset.found='1';box.hidden=!STORE_DISC.q;
  const signin=cur.catalog||[],known=kStack(
    storeYours(md,manual),
    signin.length?kSec({title:'Sign in and it works',sub:'Nothing to copy or paste. Each opens its own sign-in page.'},kGrid(240,signin.map(e=>storeCard({title:e.title,body:e.description,
      have:e.installed,haveWord:'Added',button:'Sign in',on:()=>mcpConnectCurated(e.registry_name)})))):null,
    ...[3,0,1,2].filter(gi=>MCP_GROUPS[gi]).map(gi=>kSec({title:STORE_GROUP[gi]||MCP_GROUPS[gi]},kGrid(240,MCP_CATALOG.filter(e=>e.g===gi).map(e=>storeCard({
      title:e.n,body:e.d,needs:storeNeeds(e),have:have.has(e.k),haveWord:'Connected',button:'Connect',on:async()=>{await mcpPreset(e.k);refreshApp('store')}}))))),
    storeClaude(),storeByHand());
  known.dataset.known='1';known.hidden=!!STORE_DISC.q;
  return [storeConnHead(md),find,box,known];
}
/* what a catalogue entry wants before it works, in plain words (its own note is developer shorthand) */
function storeNeeds(e){return e.oauth?'Asks you to sign in':e.opt?'A key helps':e.env||e.bearer?'Needs a key':''}
function storeDiscoverSoon(v){clearTimeout(STORE_DISC.wait);STORE_DISC.wait=setTimeout(()=>storeDiscover(v.trim()),350)}
function storeFound(c,i){
  const key=[...(c.env||[]),...(c.remote_headers||[])].some(e=>e.required),home=/^https:\/\//i.test(c.homepage||'');
  return storeCard({title:c.registry_name.split(/[/:]/).pop(),body:c.description||'No description was given.',have:c.installed,haveWord:'Connected',
    needs:key?'Needs a key':'',more:[kChip(c.origin_source==='github'?'From GitHub':c.origin_source==='npm'?'From npm':c.remote_url?'Runs online':'Runs here'),home?kLink('Its page',c.homepage):null].filter(Boolean),
    button:c.agentic?'Set up with '+agentName():'Connect',on:()=>c.agentic?storeAgentSetup(i):storeDiscoverInstall(i)});
}
function storeDiscoverPaint(status){
  if(status!==undefined)STORE_DISC.said=status;
  const w=winsOf('store')[0],box=w&&w.el.querySelector('[data-found]');if(!box)return;
  const known=w.el.querySelector('[data-known]');if(known)known.hidden=!!STORE_DISC.q;
  box.hidden=!STORE_DISC.q;
  if(!STORE_DISC.q)return box.replaceChildren();
  // the same cards are left alone: a search that is still filling must not blink
  const sig=STORE_DISC.results.map(c=>c.registry_name+(c.installed?'+':'')).join('|')+'|'+STORE_DISC.said;
  if(box.dataset.sig===sig)return;box.dataset.sig=sig;
  box.replaceChildren(kText(STORE_DISC.said),STORE_DISC.results.length?kGrid(260,STORE_DISC.results.map(storeFound))
    :/^Searching/.test(STORE_DISC.said)?'':kEmpty({icon:'search',title:'Nothing found',body:'Try a broader word, or ask '+agentName()+' to look for it.'}));
}
async function storeDiscover(q){
  STORE_DISC.q=q;
  const seq=++STORE_DISC.seq;               // newer keystrokes win…
  if(STORE_DISC.ctl)STORE_DISC.ctl.abort(); // …and stale requests are cancelled
  clearTimeout(STORE_DISC.poll);
  if(!q){STORE_DISC.results=[];storeDiscoverPaint('');return}
  const ctl=new AbortController();STORE_DISC.ctl=ctl;
  // a repeat of the same search (the index is still arriving) keeps what is on screen
  if(!STORE_DISC.results.length||STORE_DISC.shown!==q)storeDiscoverPaint('Searching…');
  const count=()=>STORE_DISC.results.length+(STORE_DISC.results.length===1?' result':' results');
  try{
    // searches hit the locally-synced index, so they are instant; while the background sync is
    // still pulling the catalogue down, results keep growing and we ask again on a timer
    const r=await fetch('/api/store/mcp/search?q='+encodeURIComponent(q)+'&limit=30',{signal:ctl.signal});
    const d=await r.json();
    if(!r.ok)throw new Error(d.error||'search failed');
    if(seq!==STORE_DISC.seq)return;
    STORE_DISC.results=d.candidates||[];STORE_DISC.shown=q;
    const ix=d.index||{},more=ix.syncing?' so far. The list is still being fetched.':'.';
    if(ix.syncing)STORE_DISC.poll=setTimeout(()=>{if(seq===STORE_DISC.seq)storeDiscover(q)},4000);
    // the registry isn't always enough: when results are sparse the search widens to npm and
    // GitHub, fetched once per query
    if(STORE_DISC.results.length<6){
      let extras=(STORE_DISC.deep&&STORE_DISC.deep.q===q)?STORE_DISC.deep.extras:null;
      if(!extras){
        storeDiscoverPaint('Searching npm and GitHub too…');
        const rd=await fetch('/api/store/mcp/discover_more?q='+encodeURIComponent(q),{signal:ctl.signal});
        const dd=await rd.json();
        if(seq!==STORE_DISC.seq)return;
        extras=rd.ok?(dd.candidates||[]):[];
        STORE_DISC.deep={q,extras};
      }
      const seen=new Set(STORE_DISC.results.map(c=>c.registry_name));
      STORE_DISC.results.push(...extras.filter(c=>!seen.has(c.registry_name)));
    }
    storeDiscoverPaint(count()+more);
  }catch(e){
    if(e.name==='AbortError')return;
    if(seq===STORE_DISC.seq)storeDiscoverPaint('The search didn’t work: '+(e.message||e));
  }
}
function storeAgentSetup(i){
  const c=STORE_DISC.results[i];if(!c)return;
  // no published package to run: the agent reads the README, derives the config, asks for keys
  // and connects it (approval-gated end to end)
  openApp('chat');
  setTimeout(()=>{
    if(!input)return;
    input.value='Set up the MCP server from '+c.homepage+' — fetch the README, work out how to '
      +'run it (npx / uvx / docker) and which API keys or config it needs, ask me for anything '
      +'required, then connect it with add_mcp_server and confirm its tools appear. '
      +'I was searching the store for: "'+STORE_DISC.q+'".';
    input.dispatchEvent(new Event('input'));send();
  },350);
  toast(agentName()+' is reading how to set it up, and will ask you for anything it needs');
}

/* ---- Skills ---- */
async function storeSkills(){
  const d=await apiJSON('/api/skills'),have=e=>d.skills.some(x=>(x.source||'')===e.src);
  const src=kInput({placeholder:'https://github.com/someone/a-skill.git, or a link to a .md file',label:'Where the skill is',enter:()=>storeInstallSkill(src)});
  const n=d.skills.length;
  return [kHead({say:true,title:n?agentName()+' knows '+kNumWord(n).toLowerCase()+(n===1?' way':' ways')+' of working.':'Teach '+agentName()+' a way of working',sub:'A skill is know-how it follows when the job calls for it.',
      actions:[kBtn('Write one',()=>skillSheet(null),{icon:'k_edit'})]}),
    n?kSec({title:'What it knows'},kList(d.skills.map(s=>({title:s.name,sub:s.description||'',on:()=>skillSheet(s)})))):null,
    kSec({title:'Add one',sub:'Free to use, from people who share them.'},kGrid(260,SKILLS_CATALOG.map(e=>storeCard({title:e.n,body:e.d,needs:e.lic,have:have(e),button:'Add',on:()=>installSkillFrom(e.src,e.n)})))),
    kSec({title:'From somewhere else',sub:'You see what it says before your agent uses it.'},kCard({},kField('A repository or a link',src),kBar({end:true},kBtn('Add it',()=>storeInstallSkill(src)))))];
}
async function storeInstallSkill(field){
  const src=field.value.trim();if(!src)return field.focus();
  toast('Fetching it…');
  const r=await fetch('/api/skills/install',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({source:src})});
  const d=await r.json();
  if(d.ok){kUsed(field);toast(d.count===1?'Added one skill':'Added '+d.count+' skills')}else toast(d.error||'It couldn’t be added',{kind:'err'});
  refreshApp('store');
}

/* ---- Add your own: a repository, an address or a file ---- */
async function storeOwn(){
  const at=kInput({placeholder:'owner/repo, or https://…/app.agentapp.json',label:'Where the app is',enter:()=>get()});
  const get=()=>{const source=at.value.trim();if(!source)return at.focus();return storeImportStage({source})};
  const file=kInput({type:'file',label:'An app package'});file.accept='.json,.agentapp.json';
  const q=kSearch('Search apps in their authors’ own repositories','',v=>{clearTimeout(STORE_DISC.fedWait);STORE_DISC.fedWait=setTimeout(()=>storeFedSearch(v.trim()),400)});
  const fed=kStack(kText('Looking…'));fed.dataset.fed='1';
  return [kHead({say:true,title:'Add an app of your own',sub:'An app somebody sent you, or one from their repository. You see what it may do before it runs.'}),
    kSplit('1fr',
      kCard({title:'From a repository or an address'},kField('Address',at,'Add @ and a commit to keep exactly that version.'),kBar({end:true},kBtn('Look at it',get,{kind:'primary'}))),
      kCard({title:'From a file'},kField('Package',file,'A changed package is refused, and secrets are never inside one.'),kBar({end:true},kBtn('Look at it',()=>storeImportFile(file))))),
    kSec({title:'Shared by their authors',sub:'Apps people keep in their own GitHub repositories.'},q,fed)];
}
async function storeFedSearch(q){
  const box=()=>{const w=winsOf('store')[0];return w&&w.el.querySelector('[data-fed]')};
  const r=await fetch('/api/store/federated?q='+encodeURIComponent(q||'')).catch(()=>null),d=r?await r.json().catch(()=>({})):{},b=box();
  if(!b)return;
  if(!r||!r.ok)return b.replaceChildren(kNote(d.error||'GitHub couldn’t be reached.','warn'));
  if(!(d.apps||[]).length)return b.replaceChildren(kEmpty({icon:'k_git',title:q?'No app matches that':'Nobody has shared one yet',body:'Give a repository the topic '+d.topic+' and its app shows here for everyone.'}));
  b.replaceChildren(kGrid(260,d.apps.map(a=>storeCard({title:a.source,body:a.description||'',needs:a.stars?'★ '+a.stars:'',button:'Look at it',on:()=>storeImportStage({source:a.source})}))));
}
async function storeImportFile(field){
  const f=field.files[0];if(!f)return field.click();
  let pkg;try{pkg=JSON.parse(await f.text())}catch(e){return toast('That isn’t an app package',{kind:'err'})}
  await storeImportStage({package:pkg});
}
