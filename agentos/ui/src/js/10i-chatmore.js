/* ---------------- Chat, the parts around a message ----------------
   Asked for as "how can we make the chat more intuitive so it beats Claude … it needs to also
   search MCP and order this", then "build these features on the chat and improve the whole
   chat interface".

   - Copy on every message, and a Copy button on every code block.
   - Edit your message, or Try again (on the same brain, or another one for this one turn).
     What it replaces is KEPT as a version: ‹ 1/2 › under the question switches between them
     (memory.rewind / switch_version). A CLI's session is cleared by both, so the next turn is
     told the thread as it now reads.
   - ＋ in the composer: photos and any file (saved in the workspace, uploads/<day>/, and named
     to the brain: chatfiles.py), a tool to connect, a huddle, a mission.
   - Connect a tool: a search ranked the way the agent's own find_services ranks
     (mcprank.py): connected, set up, checked by Bento, the service's own, others', programs,
     GitHub, each row saying why. Connecting goes through the MCP Store's own doors.
   - / opens the commands. ↑ in an empty box edits your last message.
   - Under each answer, one line of what it used: tools, pages read, who it asked, how long.
   - Open on a file an answer names shows it beside the chat when there's room.

   Faces: GUI and SUI (one page). TUI: `bento mcp find` is the connector search; Edit, Try again
   and files are not in the terminal chat, and `bento chat` says so in its help. */
var CMORE={files:[],model:'',reload:false,pop:null,slash:null,find:{q:'',t:0,rows:[],looked:[]}};
var CHAT_SLASH=[
  {c:'connect',a:'service',d:'Find a tool to connect, best first'},
  {c:'files',d:'Attach photos or files'},
  {c:'retry',d:'Ask your last question again'},
  {c:'paths',d:'Every way this chat took: go back, take another, compare'},
  {c:'edit',d:'Edit your last message'},
  {c:'new',d:'Start a new chat'},
  {c:'incognito',d:'A chat that ignores what Bento knows about you'},
  {c:'clear',d:'Wipe this chat'},
  {c:'mode',a:'ask, auto or dont',d:'How much this chat asks you'},
  {c:'story',a:'question',d:'Answer it as a story on the Stage'},
  {c:'huddle',d:'Ask a few agents together'},
  {c:'goals',a:'number or name',d:'Your goals, and today\'s step'},
  {c:'missions',a:'number or name',d:'What Bento works on by itself'},
  {c:'projects',a:'number or name',d:'What you\'re making'},
  {c:'phone',d:'Carry this chat on in Telegram or WhatsApp'},
  {c:'export',d:'Download this chat as JSON'},
  {c:'help',d:'What you can type here'},
];

function chatMoreInit(body){
  CMORE.files=[];CMORE.model='';CMORE.reload=false;chatPopClose();
  const b=$('#attach-btn');
  if(b)b.onclick=e=>{e.preventDefault();e.stopPropagation();chatPlus(b)};
  const att=$('#attach');
  if(att&&!$('#fattach')){const s=document.createElement('div');s.id='fattach';s.className='fatt-strip';att.after(s)}
  chatFilesPaint();
  const zone=$('#composer');
  // a dropped file that isn't a picture is uploaded; pictures stay pictures (imageAttach)
  if(zone)zone.addEventListener('drop',e=>{
    const fs=[...((e.dataTransfer&&e.dataTransfer.files)||[])].filter(f=>!/^image\//.test(f.type||''));
    if(fs.length){e.preventDefault();fs.forEach(chatUpload)}});
  // capture on the box, so the slash list sees Enter before the send handler does
  const box=$('#combox');
  if(box)box.addEventListener('keydown',chatMoreKey,true);
  if(input)input.addEventListener('input',chatSlashInput);
  if(feed)feed.addEventListener('click',chatMoreClick);
  // the header's less used buttons go behind ⋯ on every screen, not only phones
  const tb=$('#topbar');if(tb)tb.classList.add('tb-fold');
  if(!CMORE.bound){CMORE.bound=true;document.addEventListener('pointerdown',chatPopOutside,true)}
}
function chatPopOutside(e){
  if(!CMORE.pop)return;
  if(CMORE.pop.contains(e.target)||e.target.closest('#attach-btn,.mb-on'))return;
  chatPopClose();
}
function chatPopClose(){if(CMORE.pop){CMORE.pop.remove();CMORE.pop=null}CMORE.slash=null}
/* a small panel above the composer */
function chatPop(cls){
  chatPopClose();
  const box=$('#combox');if(!box)return null;
  const p=document.createElement('div');p.className='cm-pop '+(cls||'');p.setAttribute('role','menu');
  box.appendChild(p);CMORE.pop=p;return p;
}
/* one copy for every surface: the Clipboard API where the page is secure, a hidden field elsewhere */
async function chatClip(text){toast(await copyWords(text)?'Copied':'Copying is blocked here. Select the text instead.')}
async function copyWords(text){
  try{if(navigator.clipboard&&window.isSecureContext){await navigator.clipboard.writeText(text);return true}}catch(e){}
  const t=document.createElement('textarea');t.value=text;t.style.cssText='position:fixed;left:-9999px;top:0';
  document.body.appendChild(t);t.select();let ok=false;try{ok=document.execCommand('copy')}catch(e){}t.remove();
  return ok;
}

/* ---- ＋ ---- */
function chatPlus(btn){
  if(CMORE.pop&&CMORE.pop.classList.contains('cm-plus')){chatPopClose();return}
  const p=chatPop('cm-plus');if(!p)return;
  const items=[
    ['image','Photos and files','Pictures are seen; other files are saved in your workspace',()=>chatPickFiles()],
    ['zap','Connect a tool','Search connectors, the ones that fit best first',()=>chatConnect('')],
    ['sparkles','Answer as a story','Charts, maps and pictures on the Stage',()=>chatPrefix('Show it as a story: ')],
    ['team','Ask a few agents','A huddle in this chat',()=>{chatPopClose();if(typeof chatNewHuddle==='function')chatNewHuddle()}],
    ['clock','Make a mission','Something that runs on its own',()=>{chatPopClose();openApp('missions')}],
  ];
  items.forEach(([ic,t,s,go])=>{
    const r=document.createElement('button');r.type='button';r.className='cm-item';r.setAttribute('role','menuitem');
    const i=document.createElement('span');i.className='cm-ic';i.dataset.ic=ic;i.textContent='•';
    const w=document.createElement('span');w.className='cm-txt';
    const b=document.createElement('b');b.textContent=t;const sm=document.createElement('small');sm.textContent=s;
    w.append(b,sm);r.append(i,w);r.onclick=go;p.appendChild(r);
  });
  const hint=document.createElement('div');hint.className='cm-hint';hint.textContent='Type / for commands';p.appendChild(hint);
  const first=p.querySelector('button');if(first)first.focus();
}
function chatPrefix(words){
  chatPopClose();if(!input)return;
  if(!input.value.startsWith(words))input.value=words+input.value;
  input.dispatchEvent(new Event('input'));input.focus();
}
function chatPickFiles(){
  chatPopClose();
  const f=document.createElement('input');f.type='file';f.multiple=true;
  f.onchange=()=>{[...f.files].forEach(x=>{
    if(/^image\//.test(x.type||'')&&CHAT_ATT)CHAT_ATT.add(x);else chatUpload(x)});if(input)input.focus()};
  f.click();
}
var CHAT_FILE_MAX=25*1024*1024, CHAT_FILES_MAX=6;
async function chatUpload(file){
  if(CMORE.files.length>=CHAT_FILES_MAX)return toast('Up to '+CHAT_FILES_MAX+' files a message');
  if(file.size>CHAT_FILE_MAX)return toast(file.name+' is over 25 MB');
  if(!file.size)return toast(file.name+' is empty');
  const f={name:file.name,size:file.size,kind:'',path:'',busy:true};
  CMORE.files.push(f);chatFilesPaint();
  try{
    const r=await fetch('/api/chat/upload',{method:'POST',headers:{'X-File-Name':encodeURIComponent(file.name)},body:file});
    const d=await r.json().catch(()=>({}));
    if(!r.ok)throw new Error(d.error||'could not attach it');
    Object.assign(f,d,{busy:false});
  }catch(e){CMORE.files=CMORE.files.filter(x=>x!==f);toast(file.name+': '+e.message)}
  chatFilesPaint();
}
function chatSize(n){return n<1024?n+' B':n<1048576?Math.round(n/1024)+' KB':(n/1048576).toFixed(1)+' MB'}
function chatFilesPaint(){
  const s=$('#fattach');if(!s)return;
  s.textContent='';s.classList.toggle('on',CMORE.files.length>0);
  CMORE.files.forEach((f,i)=>{
    const c=document.createElement('div');c.className='fatt'+(f.busy?' busy':'');
    const n=document.createElement('span');n.className='fatt-n';n.textContent=f.name;n.title=f.path||f.name;
    const z=document.createElement('small');z.textContent=f.busy?'uploading…':(f.kind?f.kind+' · ':'')+chatSize(f.size);
    const x=document.createElement('button');x.type='button';x.textContent='×';x.title='Remove';x.setAttribute('aria-label','Remove '+f.name);
    x.onclick=()=>{CMORE.files.splice(i,1);chatFilesPaint()};
    c.append(n,z,x);s.appendChild(c);
  });
  if(typeof syncSend==='function')syncSend();
}
/* what send() takes with the message: the files that finished uploading, and a brain for one turn */
function chatMoreTake(){
  const files=CMORE.files.filter(f=>f.path&&!f.busy),model=CMORE.model;
  if(CMORE.files.some(f=>f.busy))toast('A file is still uploading, so it waits for your next message');
  CMORE.files=CMORE.files.filter(f=>f.busy);CMORE.model='';chatFilesPaint();
  return {files,model};
}
/* the files a sent message carried, under its words */
function chatFilesSent(el,files){
  if(!el||!files||!files.length)return;
  const g=document.createElement('div');g.className='fsent';
  files.forEach(f=>{const c=document.createElement('span');c.className='fatt sent';c.title=f.path||'';
    const n=document.createElement('span');n.className='fatt-n';n.textContent=f.name||String(f.path||'').split('/').pop();
    const z=document.createElement('small');z.textContent=(f.kind?f.kind+' · ':'')+(f.size?chatSize(f.size):'');
    c.append(n,z);g.appendChild(c)});
  el.appendChild(g);
}

/* ---- Connect a tool ---- */
function chatConnect(q){
  const p=chatPop('cm-conn');if(!p)return;
  const top=document.createElement('div');top.className='cm-ctop';
  const h=document.createElement('b');h.textContent='Connect a tool';
  const x=document.createElement('button');x.type='button';x.className='cm-x';x.textContent='×';x.title='Close';x.onclick=chatPopClose;
  top.append(h,x);
  const s=document.createElement('input');s.type='search';s.className='cm-q';s.placeholder='A service, like GitHub, Notion or Canva';
  s.setAttribute('aria-label','Search connectors');s.value=q||'';
  const list=document.createElement('div');list.className='cm-list';list.setAttribute('aria-live','polite');
  const foot=document.createElement('div');foot.className='cm-hint';
  p.append(top,s,list,foot);
  s.oninput=()=>{clearTimeout(CMORE.find.t);CMORE.find.t=setTimeout(()=>chatFind(s.value),260)};
  s.onkeydown=e=>{if(e.key==='Escape'){e.stopPropagation();chatPopClose();input&&input.focus()}};
  s.focus();chatFind(q||'');
}
async function chatFind(q){
  const p=CMORE.pop;if(!p||!p.classList.contains('cm-conn'))return;
  const list=p.querySelector('.cm-list'),foot=p.querySelector('.cm-hint');
  CMORE.find.q=q;list.textContent='';
  const wait=document.createElement('div');wait.className='cm-empty';wait.textContent=q?'Looking…':'Loading…';list.appendChild(wait);
  let d;
  try{d=await apiJSON('/api/mcp/find?q='+encodeURIComponent(q||''))}catch(e){wait.textContent=e.message||'could not search';return}
  if(!CMORE.pop||CMORE.find.q!==q)return;   // a newer search, or closed
  CMORE.find.rows=d.rows||[];list.textContent='';
  if(!CMORE.find.rows.length){const e=document.createElement('div');e.className='cm-empty';
    e.textContent=q?'Nothing found for “'+q+'”.':'Nothing to show.';list.appendChild(e)}
  let tier='';
  CMORE.find.rows.forEach((r,i)=>{
    if(r.tier!==tier){tier=r.tier;const g=document.createElement('div');g.className='cm-tier t-'+tier;
      g.textContent=((d.tiers||[]).find(t=>t.id===tier)||{}).words||tier;list.appendChild(g)}
    list.appendChild(chatFindRow(r,i));
  });
  foot.textContent=(d.looked&&d.looked.length?'Looked in: '+d.looked.join(', ')+'. ':'')+'Ranked the way '+agentName()+' ranks them.';
}
var CHAT_FIND_BTN={use:'Use',open:'Open',signin:'Sign in',connect:'Connect',read:'Read first'};
function chatFindRow(r,i){
  const row=document.createElement('div');row.className='cm-row t-'+r.tier;
  const w=document.createElement('div');w.className='cm-rt';
  const b=document.createElement('b');b.textContent=r.title;
  const n=document.createElement('small');n.className='cm-rn';n.textContent=r.registry_name&&r.registry_name!==r.title?r.registry_name:'';
  const says=document.createElement('div');says.className='cm-says';says.textContent=r.says||'';
  const why=document.createElement('div');why.className='cm-why';why.textContent=r.notes||'';   // the heading says the tier
  w.append(b,n,says,why);
  const go=document.createElement('button');go.type='button';go.className='pact cm-go';
  go.textContent=CHAT_FIND_BTN[r.action]||'Open';go.onclick=()=>chatFindGo(i,go);
  row.append(w,go);return row;
}
async function chatFindGo(i,btn){
  const r=CMORE.find.rows[i];if(!r)return;
  if(r.action==='use'){chatPopClose();if(input){input.value='Use '+r.title+' to ';input.dispatchEvent(new Event('input'));input.focus()}return}
  if(r.action==='open'){chatPopClose();openApp('mcp');return}
  if(r.action==='signin'){if(typeof mcpSignIn==='function')mcpSignIn(r.key);return}
  if(r.action==='read'){if(/^https:\/\//.test(r.homepage||''))window.open(r.homepage,'_blank','noopener');
    else toast('This one has no page to read.');return}
  // connect: a sign-in server opens its tab now, at the tap (Safari only allows that here)
  if(r.remote&&typeof mcpConnectCurated==='function'){await mcpConnectCurated(r.registry_name);chatFind(CMORE.find.q);return}
  btn.disabled=true;btn.textContent='Adding…';
  try{
    const res=await fetch('/api/store/mcp/install',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({registry_name:r.registry_name})});
    const d=await res.json().catch(()=>({}));
    if(!res.ok)throw new Error(d.error||'could not add it');
    if(d.signin)toast('Sign in to '+d.name+' so its tools work',{kind:'warn',label:'Sign in',go:()=>mcpSignIn(d.name)});
    else if(d.missing_env&&d.missing_env.length)toast(d.name+' is added and off until you set '+d.missing_env.join(', '),
      {label:'Open',go:()=>openApp('mcp')});
    else toast(d.name+' is added');
    if(typeof refreshApp==='function')refreshApp('mcp');
  }catch(e){toast(e.message)}
  chatFind(CMORE.find.q);
}

/* ---- / commands ---- */
function chatSlashInput(){
  const v=input?input.value:'';
  if(!/^\/[a-z]*$/i.test(v)){if(CMORE.slash)chatPopClose();return}
  const q=v.slice(1).toLowerCase();
  const hits=CHAT_SLASH.filter(c=>c.c.startsWith(q));
  if(!hits.length){chatPopClose();return}
  const keep=CMORE.slash?CMORE.slash.sel:0;
  const p=chatPop('cm-slash');if(!p)return;
  CMORE.slash={hits,sel:Math.min(keep,hits.length-1)};
  chatSlashPaint();
}
function chatSlashPaint(){
  const p=CMORE.pop,s=CMORE.slash;if(!p||!s)return;
  p.textContent='';
  s.hits.forEach((c,i)=>{
    const r=document.createElement('button');r.type='button';r.className='cm-item cm-sl'+(i===s.sel?' on':'');
    r.setAttribute('role','menuitem');r.setAttribute('aria-selected',String(i===s.sel));
    const k=document.createElement('code');k.textContent='/'+c.c+(c.a?' ':'');
    if(c.a){const a=document.createElement('i');a.textContent=c.a;k.appendChild(a)}
    const d=document.createElement('span');d.textContent=c.d;
    r.append(k,d);r.onmousedown=e=>e.preventDefault();r.onclick=()=>chatSlashPick(i);p.appendChild(r);
  });
}
function chatSlashPick(i){
  const s=CMORE.slash;if(!s)return;const c=s.hits[i];if(!c)return;
  chatPopClose();
  if(c.a&&!CHAT_SLASH_THINGS.includes(c.c)){input.value='/'+c.c+' ';input.dispatchEvent(new Event('input'));input.focus();return}
  chatSlashRun('/'+c.c);
}
/* Runs a whole command typed in the box, and says true; anything else is a message. */
function chatSlashRun(text){
  if(CMORE.verbatim){CMORE.verbatim=false;return false}   // an edited or retried message is the person's words, sent as they are
  const m=/^\/([a-z]+)(?:\s+([\s\S]*))?$/i.exec(String(text||'').trim());
  if(!m)return false;
  const c=m[1].toLowerCase(),arg=(m[2]||'').trim();
  if(!CHAT_SLASH.some(x=>x.c===c)&&!CHAT_SLASH_THINGS.includes(c))return false;
  const clear=()=>{input.value='';input.style.height='auto';input.dispatchEvent(new Event('input'))};
  clear();
  if(CHAT_SLASH_THINGS.includes(c))chatSlashThing('/'+c+(arg?' '+arg:''));
  else if(c==='connect')chatConnect(arg);
  else if(c==='files')chatPickFiles();
  else if(c==='retry')chatRetryLast();
  else if(c==='paths')chatPathsOpen(currentConv,feed);
  else if(c==='edit')chatEditLast();
  else if(c==='new')newChat();
  else if(c==='incognito'){if(!incogOn())incogToggle()}
  else if(c==='clear')clearSession();
  else if(c==='mode'){const v={ask:'ask',auto:'auto',dont:'dont',"don't":'dont',account:''}[arg.toLowerCase()];
    if(v===undefined)toast('Say /mode ask, /mode auto or /mode dont');else if(typeof chatModeSet==='function')chatModeSet(v)}
  else if(c==='story'){input.value='Show it as a story: '+arg;input.dispatchEvent(new Event('input'));if(arg)send();else input.focus()}
  else if(c==='huddle'){if(typeof chatNewHuddle==='function')chatNewHuddle()}
  else if(c==='phone'){if(typeof phoneSend==='function')phoneSend()}
  else if(c==='export'){if(currentConv)chatTrace();else toast('Nothing to export yet')}
  else if(c==='help')chatSlashHelp();
  return true;
}
function chatSlashHelp(){
  const p=chatPop('cm-slash cm-help');if(!p)return;
  const h=document.createElement('div');h.className='cm-tier';h.textContent='Commands';p.appendChild(h);
  CHAT_SLASH.forEach(c=>{const r=document.createElement('div');r.className='cm-item cm-sl';
    const k=document.createElement('code');k.textContent='/'+c.c+(c.a?' '+c.a:'');const d=document.createElement('span');d.textContent=c.d;
    r.append(k,d);p.appendChild(r)});
  const k=document.createElement('div');k.className='cm-hint';
  k.textContent='↑ in an empty box edits your last message. @name asks one agent. Ctrl+Enter while it works sends it in.';
  p.appendChild(k);
}
function chatMoreKey(e){
  if(e.target!==input)return;
  const s=CMORE.slash;
  if(s&&CMORE.pop){
    if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();e.stopImmediatePropagation();
      s.sel=(s.sel+(e.key==='ArrowDown'?1:-1)+s.hits.length)%s.hits.length;chatSlashPaint();return}
    if(e.key==='Enter'||e.key==='Tab'){e.preventDefault();e.stopImmediatePropagation();chatSlashPick(s.sel);return}
    if(e.key==='Escape'){e.preventDefault();e.stopImmediatePropagation();chatPopClose();return}
  }
  if(e.key==='Escape'&&CMORE.pop){e.preventDefault();chatPopClose();return}
  if(e.key==='ArrowUp'&&!input.value&&!running&&!e.shiftKey&&!e.altKey){
    if(chatEditLast()){e.preventDefault();e.stopImmediatePropagation()}
  }
}

/* ---- each message: Copy, Edit, Try again, versions, what it used ---- */
function chatMoreDecorate(root,d){
  const vers=(d&&d.versions)||{};
  root.querySelectorAll('.msg[data-pos]').forEach(m=>{
    const msg=m._msg;if(!msg||m.querySelector(':scope>.mbar'))return;
    if(msg.role==='user'){
      if(m.classList.contains('from-machine'))return;   // a Zero's or another team's words aren't yours to edit
      if(m.classList.contains('own-start')&&!vers[String(m.dataset.pos)])return;   // nor is a line Bento wrote about what it did
      const b=m.querySelector('.bubble');
      if(b&&msg.meta&&msg.meta.files)chatFilesSent(b,msg.meta.files);
      m._text=msg.content||'';
      chatBar(m,'user',vers[String(m.dataset.pos)]||[],(msg.meta||{}).version||0);
    }else if(msg.role==='assistant'){
      m._text=chatAnswerText(m,msg.content||'');
      chatUsed(m,(msg.meta||{}).steps||[],(msg.meta||{}).seconds);
      chatBar(m,'answer');
    }
  });
  chatCodeCopy(root);
  chatMarkLast(root);
}
/* the newest answer keeps its buttons in view, as Copy and Try again are what's wanted next */
function chatMarkLast(root){
  (root||document).querySelectorAll('.msg.mlast').forEach(m=>m.classList.remove('mlast'));
  const a=[...(root||document).querySelectorAll('.msg.assistant')].filter(m=>m.querySelector(':scope>.mbar')).pop();
  if(a)a.classList.add('mlast');
}
/* what Copy takes: the answer's words, without a specialist's or department's first line */
function chatAnswerText(m,raw){
  const at=((m&&m._msg&&m._msg.meta)||{}).answer_at||0;      // and without what it said while working
  let t=String(raw||'').slice(at);
  t=t.replace(/^@[\w-]+ · [^\n]*\n\n/,'').replace(/^▦ [^\n]* · [^\n]*\n\n/,'');
  return t;
}
function chatBar(m,kind,versions,cur){
  const bar=document.createElement('div');bar.className='mbar';
  const btn=(act,label,title,ic)=>{const b=document.createElement('button');b.type='button';b.dataset.act=act;
    b.className='mb mb-'+act;b.title=title;b.textContent=label;bar.appendChild(b);return b};
  if(kind==='user'){
    if(versions&&versions.length){
      const all=versions.map(v=>v.n).concat(cur||Math.max(...versions.map(v=>v.n))+1).sort((a,b)=>a-b);
      const me=cur||all[all.length-1],k=all.indexOf(me)+1;
      const prev=versions.filter(v=>v.n<me).sort((a,b)=>b.n-a.n)[0],next=versions.filter(v=>v.n>me).sort((a,b)=>a.n-b.n)[0];
      const sw=document.createElement('span');sw.className='mver';
      const pb=document.createElement('button');pb.type='button';pb.className='mb';pb.textContent='‹';pb.title='Earlier version';
      pb.disabled=!prev;if(prev)pb.dataset.ver=prev.id;pb.dataset.act='ver';
      const lab=document.createElement('span');lab.textContent=k+'/'+all.length;lab.title='Versions of this question and its answer';
      const nb=document.createElement('button');nb.type='button';nb.className='mb';nb.textContent='›';nb.title='Later version';
      nb.disabled=!next;if(next)nb.dataset.ver=next.id;nb.dataset.act='ver';
      sw.append(pb,lab,nb);bar.appendChild(sw);
    }
    btn('edit','Edit','Change it and ask again. The old one is kept as a version.','edit');
    btn('copy','Copy','Copy your message','copy');
  }else{
    btn('copy','Copy','Copy the answer','copy');
    btn('retry','Try again','Ask the same question again. This answer is kept as a version.','refresh');
    btn('retryon','▾','Try again on another brain, for this one answer');
    btn('go','Go from here','Back to this answer: what you ask next is another way. What came after is kept.');
  }
  m.appendChild(bar);
  const x=m.querySelector(':scope>.xray-btn');if(x)bar.append(x);
}
var CHAT_READS=/^(fetch_url|web_fetch|browser_open|read_url|open_url)$/;
/* one line of what an answer used, from the steps it recorded */
function chatUsed(m,steps,secs){
  const tools=(steps||[]).filter(s=>s&&s.type==='tool');
  const pages=[],asked=[],names={};
  tools.forEach(s=>{
    const a=s.args||{};names[s.name]=(names[s.name]||0)+1;
    if(CHAT_READS.test(s.name)&&/^https?:\/\//.test(a.url||''))pages.push(a.url);
    if(s.name==='web_search'&&a.query)pages.push('search: '+a.query);
    if(s.name==='delegate'&&a.subagent)asked.push('@'+a.subagent);
    if(s.name==='department_task'&&a.department)asked.push(a.department);
  });
  if(!tools.length&&!(secs>=1))return;
  const bits=[];
  if(tools.length)bits.push(tools.length===1?'1 step':tools.length+' steps');
  const real=pages.filter(p=>!p.startsWith('search: '));
  if(real.length)bits.push(real.length===1?'read 1 page':'read '+real.length+' pages');
  if(asked.length)bits.push('asked '+[...new Set(asked)].slice(0,3).join(', '));
  if(secs>=1)bits.push(secs<60?Math.round(secs)+' s':Math.floor(secs/60)+' min '+Math.round(secs%60)+' s');
  const u=document.createElement('details');u.className='mused';
  const s=document.createElement('summary');s.textContent=bits.join(' · ');u.appendChild(s);
  const box=document.createElement('div');box.className='mused-in';
  if(pages.length){const h=document.createElement('b');h.textContent='Sources';box.appendChild(h);
    [...new Set(pages)].slice(0,12).forEach(p=>{const r=document.createElement('div');
      if(/^https?:\/\//.test(p)){const a=document.createElement('a');a.href=p;a.target='_blank';a.rel='noopener noreferrer';
        a.textContent=p.replace(/^https?:\/\//,'').slice(0,90);r.appendChild(a)}else r.textContent=p;box.appendChild(r)})}
  const ks=Object.keys(names);
  if(ks.length){const h=document.createElement('b');h.textContent='Tools';box.appendChild(h);
    const r=document.createElement('div');r.textContent=ks.map(k=>k+(names[k]>1?' ×'+names[k]:'')).join(', ');box.appendChild(r)}
  u.appendChild(box);
  const body=m.querySelector(':scope>.body:last-of-type');
  if(body)body.after(u);else m.appendChild(u);
}
/* the answer that just streamed in: it gets its id and its buttons now */
function chatMoreLive(m,ev,reply,cid){
  if(!m||cid!==currentConv)return;
  if(ev.message_id){m.dataset.mid=ev.message_id;m._text=chatAnswerText(m,reply||'');
    const steps=[...m.querySelectorAll(':scope>.tool')].map(c=>{
      const n=((c.querySelector('.tname2')||{}).dataset||{}).tool||'',a=(c.querySelector('.targ')||{}).textContent||'';
      const url=(a.match(/https?:\/\/\S+/)||[''])[0];
      return {type:'tool',name:n,args:{url,query:n==='web_search'?a:'',subagent:n==='delegate'?a.split(/[ :]/)[0]:''}}});
    if(!m.querySelector(':scope>.mused'))chatUsed(m,steps,ev.seconds);
    if(!m.querySelector(':scope>.mbar'))chatBar(m,'answer');}
  // the question it answered gets its id too
  if(ev.user_message_id){let p=m.previousElementSibling;
    while(p&&!(p.classList.contains('msg')&&p.classList.contains('user')))p=p.previousElementSibling;
    if(p&&!p.dataset.mid){p.dataset.mid=ev.user_message_id;
      p._text=(p.querySelector('.bubble')||{}).firstChild?.textContent||'';
      if(!p.querySelector(':scope>.mbar'))chatBar(p,'user')}}
  chatCodeCopy(m);
  if(feed)chatMarkLast(feed);
  // an edit or a Try again: draw it again so ‹ 1/2 › shows
  if(CMORE.reload){CMORE.reload=false;setTimeout(()=>{if(currentConv===cid&&!running)openConv(cid)},120)}
}
function chatCodeCopy(root){
  (root||document).querySelectorAll('.msg .body pre:not([data-cc])').forEach(pre=>{
    pre.dataset.cc='1';
    const b=document.createElement('button');b.type='button';b.className='ccopy';b.textContent='Copy';b.title='Copy the code';
    b.onclick=e=>{e.stopPropagation();chatClip((pre.querySelector('code')||pre).textContent.replace(/\n$/,''))};
    pre.appendChild(b);
  });
}
function chatMoreClick(e){
  const b=e.target.closest('.mbar button');if(!b||b.disabled)return;
  const m=b.closest('.msg');if(!m)return;
  const act=b.dataset.act;
  if(act==='copy')chatClip(m._text||(m.querySelector('.bubble,.body')||{}).textContent||'');
  else if(act==='edit')chatEdit(m);
  else if(act==='retry')chatRetry(m.dataset.mid,'');
  else if(act==='retryon')chatRetryMenu(b,m.dataset.mid);
  else if(act==='ver')chatVersion(b.dataset.ver);
  else if(act==='go')chatPathGo(m.dataset.mid);
}
function chatBusy(){if(running){toast('This chat is still answering. Stop it first.');return true}return false}
async function chatRewind(mid){
  if(!currentConv||!mid){toast('Wait a moment, this message is still being saved.');return null}
  const r=await fetch('/api/conversations/'+currentConv+'/rewind',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({mid})});
  const d=await r.json().catch(()=>({}));
  if(!r.ok){toast(d.error||'could not take it back');return null}
  chatPathApp(currentConv,d.app);
  return d;
}
/* ask it again: the same words, pictures and files, on `model` for this one turn ('' for the usual brain) */
async function chatAskAgain(d,text,model){
  await openConv(currentConv);
  if(!input)return;
  input.value=text;
  (d.images||[]).forEach(u=>CHAT_ATT&&CHAT_ATT.add(u));
  CMORE.files=(d.files||[]).map(f=>({...f,busy:false}));CMORE.model=model||'';CMORE.reload=true;CMORE.verbatim=true;
  send();
}
async function chatRetry(mid,model){
  if(chatBusy())return;
  const d=await chatRewind(mid);if(!d)return;
  await chatAskAgain(d,d.text,model);
}
function chatRetryLast(){
  if(chatBusy())return;
  const a=[...(feed?feed.querySelectorAll('.msg.assistant[data-mid]'):[])].filter(m=>m.dataset.mid).pop();
  if(!a)return toast('No answer to try again yet');
  chatRetry(a.dataset.mid,'');
}
function chatRetryMenu(btn,mid){
  if(chatBusy())return;
  const p=chatPop('cm-brains');if(!p)return;
  btn.classList.add('mb-on');setTimeout(()=>btn.classList.remove('mb-on'),0);
  const h=document.createElement('div');h.className='cm-tier';h.textContent='Try again on';p.appendChild(h);
  const cur=(BRAINS&&BRAINS.current)||{};
  let n=0;
  (BRAINS.executors||[]).filter(e=>e.available).forEach(e=>{
    const opts=e.kind==='agent'?[{id:e.id,name:e.name}]:(e.models||[]).slice(0,6).map(m=>({id:m.id,name:(m.name||m.id)+' · '+e.name}));
    opts.forEach(o=>{if(n>=14)return;n++;
      const r=document.createElement('button');r.type='button';r.className='cm-item';r.setAttribute('role','menuitem');
      const same=e.kind==='agent'?cur.executor===e.id:cur.model===o.id;
      const b=document.createElement('b');b.textContent=o.name;r.appendChild(b);
      if(same){const s=document.createElement('small');s.textContent='what answers now';r.appendChild(s)}
      r.onclick=()=>{chatPopClose();chatRetry(mid,same?'':o.id)};p.appendChild(r)});
  });
  if(!n){const e=document.createElement('div');e.className='cm-empty';e.textContent='No other brain is set up here.';p.appendChild(e)}
}
function chatEditLast(){
  const u=[...(feed?feed.querySelectorAll('.msg.user[data-mid]'):[])].filter(m=>m.dataset.mid&&!m.classList.contains('from-machine')).pop();
  if(!u)return false;
  chatEdit(u);return true;
}
function chatEdit(m){
  if(chatBusy())return;
  const b=m.querySelector('.bubble');if(!b||m.classList.contains('editing'))return;
  m.classList.add('editing');
  const was=m._text||b.firstChild?.textContent||'';
  const ed=document.createElement('div');ed.className='medit';
  const t=document.createElement('textarea');t.value=was;t.rows=Math.min(10,Math.max(2,was.split('\n').length));
  t.setAttribute('aria-label','Edit your message');
  const row=document.createElement('div');row.className='medit-b';
  const cancel=document.createElement('button');cancel.type='button';cancel.className='endbtn';cancel.textContent='Cancel';
  const ok=document.createElement('button');ok.type='button';ok.className='pact';ok.textContent='Send';
  const note=document.createElement('small');note.textContent='The old one is kept. Switch back with ‹ ›.';
  row.append(note,cancel,ok);ed.append(t,row);
  b.hidden=true;const bar=m.querySelector(':scope>.mbar');if(bar)bar.hidden=true;
  b.after(ed);t.focus();t.setSelectionRange(t.value.length,t.value.length);
  const close=()=>{ed.remove();b.hidden=false;if(bar)bar.hidden=false;m.classList.remove('editing')};
  cancel.onclick=close;
  ok.onclick=async()=>{
    const text=t.value.trim();if(!text)return toast('Write something first');
    if(chatBusy())return;
    ok.disabled=true;
    const d=await chatRewind(m.dataset.mid);if(!d){ok.disabled=false;return}
    await chatAskAgain(d,text,'');
  };
  t.onkeydown=e=>{if(e.key==='Escape'){e.preventDefault();close()}
    else if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();ok.click()}};
}
async function chatVersion(vid){
  if(chatBusy()||!vid||!currentConv)return;
  const r=await fetch('/api/conversations/'+currentConv+'/versions/'+encodeURIComponent(vid),{method:'POST'});
  const d=await r.json().catch(()=>({}));
  if(!r.ok)return toast(d.error||'could not show that version');
  chatPathApp(currentConv,d.app);
  openConv(currentConv);
}

/* ---- a file an answer names, shown beside the chat ---- */
var CHAT_PREVIEW_MIN=980;
function chatPreview(path,ext,chip){
  const wrap=chip&&chip.closest('.chatwrap');
  if(!wrap||!chip.closest('#feed')||wrap.clientWidth<CHAT_PREVIEW_MIN||document.body.classList.contains('dev-mobile'))return false;
  if(typeof FILECHIP_INLINE==='undefined'||!FILECHIP_INLINE.test(ext||''))return false;
  if(stageIsBeside())stageBesideClose();          // the Stage stood there (24lb)
  let p=wrap.querySelector('.cprev');
  if(!p){p=document.createElement('aside');p.className='cprev';wrap.appendChild(p)}
  p.textContent='';wrap.classList.add('previewing');
  const top=document.createElement('div');top.className='cprev-top';
  const n=document.createElement('b');n.textContent=path.split('/').pop();n.title=path;
  const open=document.createElement('button');open.type='button';open.className='endbtn';open.textContent='Open in its app';
  open.onclick=()=>fileOpenHost(path);
  const dl=document.createElement('button');dl.type='button';dl.className='endbtn';dl.textContent='Download';dl.onclick=()=>fileDownload(path);
  const x=document.createElement('button');x.type='button';x.className='endbtn';x.textContent='×';x.title='Close';x.setAttribute('aria-label','Close the preview');
  x.onclick=()=>{p.remove();wrap.classList.remove('previewing')};
  top.append(n,open,dl,x);p.appendChild(top);
  const url=fileGetURL(path);
  let v;
  if(/^(png|jpe?g|gif|webp|svg)$/.test(ext)){v=document.createElement('img');v.src=url;v.alt=path.split('/').pop()}
  else{v=document.createElement('iframe');v.src=url;v.title='Preview of '+path.split('/').pop();
    // a page an agent wrote runs no script here
    if(/^html?$/.test(ext)||/^svg$/.test(ext))v.setAttribute('sandbox','')}
  v.className='cprev-view';p.appendChild(v);
  return true;
}
