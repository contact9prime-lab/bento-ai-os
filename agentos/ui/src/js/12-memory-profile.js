/* ================= Profile: what your agent knows about you, on the kit =================
   The one app for it: Memory, the knowledge graph and the soul are its tabs (APP_FOLD in 04-wm.js), so "what
   it remembers", "how things connect" and "who it is" are one place. Overview reads like a page about the
   person: the two of you, what it knows as sentences you can put right where they stand, the graph drawn,
   and who the agent is in its own words. Memory is all of them, found, pinned, changed and forgotten.

   Text nodes only: a memory is words somebody (or a model) wrote.
   Faces. GUI and SUI: this window. Phone: one column. TUI: the terminal app's Memory tab, `bento kg`. On a Zero these pages
   read the hub (zeromind.py) and say so. `var`: 04-wm.js reads PROFILE_TAB before this file has run. */
var PROFILE_TAB='overview';
var PROFILE_TABS=[['overview','Overview'],['memory','Memory'],['graph','Graph'],['soul','Soul']];
/* tab: about you or from chats; edit: the memory being changed and the words so far; kg: Overview's own graph */
var MEM={tab:'user',q:'',edit:'',draft:'',all:null,kg:{d:null,sel:'',hover:'',pos:null,cam:null},kgSig:''};

function profileSetTab(i){PROFILE_TAB=(PROFILE_TABS[i]||PROFILE_TABS[0])[0];refreshApp('profile')}
function profileStopGraph(w){
  // the graph watches its size; leaving its tab must stop that
  if(!w)return;cancelAnimationFrame(w.raf);w.raf=0;try{w._kgro&&w._kgro.disconnect()}catch(e){}
  try{MEM.kg.ro&&MEM.kg.ro.disconnect()}catch(e){}
}
function profileTabs(){return kTabs(PROFILE_TABS.map(([id,label])=>({id,label})),PROFILE_TAB,id=>profileSetTab(PROFILE_TABS.findIndex(t=>t[0]===id)))}
/* one tab's page: the tabs, then what it holds. What somebody is typing stays */
function profilePage(body,...kids){
  const keep=kKeep(body),r=kRoot(kPage({wide:true},profileTabs(),...kids));r.dataset.profile=PROFILE_TAB;
  body.replaceChildren(r);if(keep)keep(body);return r;
}
async function renderProfile(body,w){
  if(PROFILE_TAB!=='graph')profileStopGraph(w);
  const tab=PROFILE_TAB,shown=body.querySelector('[data-profile]');
  if(tab!=='graph'&&(!shown||shown.dataset.profile!==tab))profilePage(body,kText('Reading\u2026'));
  const done=({memory:renderMemory,graph:renderKG,soul:renderSoul}[tab]||profileOverview)(body,w||{});
  // the graph makes a page of its own (17b-kg.js): the tabs go on top of it
  if(tab==='graph'){const p=body.querySelector('.k-page');if(p)p.prepend(profileTabs())}
  await done;
}
function profileFail(body,e,title){profilePage(body,kEmpty({icon:'k_book',title,body:String((e&&e.message)||e||''),action:kBtn('Try again',()=>refreshApp('profile'))}))}

/* ---- Overview ---- */
async function profileOverview(body){
  let ms,kg,soul,st;
  try{[ms,kg,soul,st]=await Promise.all([apiJSON('/api/memories'),apiJSON('/api/kg/view'),apiJSON('/api/soul'),apiJSON('/api/knowledge/status').catch(()=>({})),AVATARS.loaded?0:avatarsLoad(),loadSpaces()])}
  catch(e){return profileFail(body,e,'What it knows couldn\u2019t be read')}
  if(PROFILE_TAB!=='overview')return;
  profilePaint(body,ms,kg,soul,st);
}
function profilePaint(body,ms,kg,soul,st){
  const again=()=>profilePaint(body,ms,kg,soul,st),user=memMine(ms.memories),facts=kg.facts||[],name=agentName(),n=user.length;
  const newest=user.reduce((a,m)=>!a||m.created_at>a.created_at?m:a,null);
  const head=kHead({pic:AVATARS.off?null:kFigures([{src:avatarSrc('@me',{crop:''}),name:'You'},{src:avatarSrc('@agent',{crop:''}),name}]),
    eyebrow:'You and '+name,title:n?'I know '+kSpell(n)+(n===1?' thing':' things')+' about you.':'We\u2019ve only just met.',
    sub:n?'The newest is from '+homeAgo(newest.created_at).replace('just now','a moment ago')+'. Press anything that\u2019s wrong and put it right.':'Tell me about yourself, or just start a chat. I keep what matters.',
    actions:[n?kBtn('Tell me something',()=>{MEM.tab='user';profileSetTab(1);setTimeout(()=>{const i=document.querySelector('[data-memadd] input');if(i)i.focus()},500)},{icon:'plus'})
      :kBtn('Interview me',()=>memAsk('What should you remember about me? Interview me briefly.'),{kind:'primary',icon:'k_chat'})]});
  const know=n?kSec({title:'About you',actions:n>7?[kBtn('All '+n,()=>{MEM.tab='user';profileSetTab(1)},{size:'sm',kind:'quiet'})]:[]},kList(user.slice(0,7).map(m=>memRow(m,again)))):null;
  let graph=null;
  if(facts.length){
    // laid out once for one answer, so a repaint doesn't throw the picture about
    const sig=facts.map(f=>f.id).join();if(sig!==MEM.kgSig){MEM.kgSig=sig;Object.assign(MEM.kg,{d:kg,pos:null,cam:null,sel:'',hover:''})}
    const box=kgGraphBox(MEM.kg,Math.min(460,Math.max(300,60*Math.min(n||7,7)+20)),id=>{if(!id)return;KG.sel=id;KG.q='';profileSetTab(2)});
    graph=kSec({title:'How it connects',sub:kCount(facts.length,'connection','connections')+' between '+kCount((kg.nodes||[]).length,'thing','things')+'.',actions:[kBtn('Open the graph',()=>profileSetTab(2),{size:'sm',kind:'quiet'})]},box,
      kFold('In words',{},kLines(facts.slice(0,30).map(f=>f.s+' '+f.r+' '+f.o+'.'))));
  }
  const s=soulParts(soul.content),who=kSec({title:'Who '+name+' is',actions:[kBtn('Read all',()=>profileSetTab(3),{size:'sm',kind:'quiet'})]},
    kCard({},kDoc((s.first?s.first+'\n\n':'')+s.rest.split(/\n(?=##? )/).slice(0,s.first?1:2).join('\n'))));
  profilePage(body,ms.kept_on?mindKeptOn(ms):null,head,know&&graph?kSplit('1fr',know,graph):know||graph,who,memHow(st));
}
/* how it remembers, in plain words: the switch, the tidy, and what finds things by meaning */
function memHow(st,open){
  const on=st.auto_extract!==false,wrap=l=>open?kSec({title:'How it remembers'},l):kFold('How it remembers',{},l);
  return wrap(kList([
    kRow({lead:kMark('sparkles',on?'#16a34a':'#64748b','sm'),title:on?'It learns from your chats':'It doesn\u2019t learn from your chats',sub:on?'After each one it keeps what matters: things about you, and what that chat decided.':'Only what you add, or ask it to remember, is kept.',
      meta:[kBtn(on?'Turn off':'Turn on',async()=>{await setAutoLearn(!on);refreshApp('profile')},{size:'sm'})]}),
    kRow({lead:kMark('refresh','#0284c7','sm'),title:'Tidy',sub:'Puts doubles together and turns finished chats into a few things worth keeping. It does this by itself now and then.',meta:[kBtn('Tidy now',()=>tidyKnowledge(),{size:'sm'})]}),
    kRow({lead:kMark('search','#6d5bd0','sm'),title:st.embed_model?'It finds things by what they mean':'It finds things by their words',
      sub:st.embed_model?'With '+st.embed_model+', on this computer.'+(st.unembedded?' '+kCount(st.unembedded,'memory is','memories are')+' still to be read.':''):'A small model on this computer would let it find them by meaning too. Get nomic-embed-text in Settings, under AI providers.',
      meta:st.embed_model?[]:[kBtn('Open local models',()=>openApp('models'),{size:'sm'})]})]));
}
function memAsk(text){openApp('chat');setTimeout(()=>{const i=document.getElementById('input');if(i){i.value=text;i.dispatchEvent(new Event('input'));i.focus()}},300)}

/* ---- one memory: a line you can press to put right ---- */
function memMine(all){return all.filter(m=>(m.scope||'user')==='user').sort((a,b)=>(b.pinned?1:0)-(a.pinned?1:0)||b.created_at-a.created_at)}
function memFrom(m){
  const sp=m.space_id&&!m.zero&&spaceById(m.space_id);
  return ({auto:'Learned from a chat',ui:'You added it',agent:agentName()+' noted it'}[m.source]||'Kept')+' '+homeAgo(m.created_at)+(sp?', for '+sp.name:'');
}
/* `again` draws the page this row stands on: opening one to change it asks the server nothing new */
function memRow(m,again){
  if(MEM.edit!==m.id){
    const r=kRow({title:m.content,sub:memFrom(m),on:()=>{MEM.edit=m.id;MEM.draft=m.content;again();const t=document.querySelector('[data-memory] textarea');if(t){t.focus();t.setSelectionRange(t.value.length,t.value.length);t.closest('[data-memory]').scrollIntoView({block:'nearest'})}},
      meta:[m.zero?kChip('Zero · '+m.zero):null,m.pinned?kChip('Always in mind','acc'):null].filter(Boolean),noChev:true});
    r.title='Change it';r.dataset.mem=m.id;return r;
  }
  const t=kInput({rows:3,value:MEM.draft,label:'What it should remember',on:v=>{MEM.draft=v}}),done=()=>{MEM.edit='';MEM.draft=''};
  t.addEventListener('keydown',e=>{if(e.key==='Escape'){e.stopPropagation();done();again()}else if(e.key==='Enter'&&(e.metaKey||e.ctrlKey)){e.preventDefault();save()}});
  const save=async()=>{const v=MEM.draft.trim();if(!v||v===m.content){done();return again()}
    if(await memPut(m.id,{content:v})){done();toast('\u2713 Put right');refreshApp('profile')}};
  const c=kCard({sunk:true},t,kBar({},kBtn('Save',save,{kind:'primary',size:'sm'}),kBtn('Cancel',()=>{done();again()},{size:'sm'}),
    m.scope==='session'?kBtn('Keep for good',async()=>{if(await memPut(m.id,{scope:'user'})){done();toast('\u2713 Kept for every chat');refreshApp('profile')}},{size:'sm',kind:'quiet',icon:'pin',title:'Use it in every chat, and not only in this one'})
      :kBtn(m.pinned?'Unpin':'Always keep in mind',async()=>{if(await memPut(m.id,{pinned:m.pinned?0:1})){done();refreshApp('profile')}},{size:'sm',kind:'quiet',icon:'pin',title:'It hears this one first, in every chat'}),
    kBtn('Forget it',()=>memForget(m,done),{size:'sm',kind:'danger',icon:'k_trash'})));
  c.dataset.memory=m.id;return c;
}
async function memPut(id,b){try{await apiJSON('/api/memories/'+encodeURIComponent(id),{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)});return true}catch(e){toast(e.message||'That couldn\u2019t be saved.',{kind:'err'});return false}}
async function memForget(m,done){
  try{await apiJSON('/api/memories/'+encodeURIComponent(m.id),{method:'DELETE'})}catch(e){return toast(e.message||'That couldn\u2019t be done.',{kind:'err'})}
  done();refreshApp('profile');
  toast('Forgotten: '+m.content.slice(0,60),{label:'Undo',go:async()=>{await apiJSON('/api/memories',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({content:m.content,scope:m.scope||'user',conversation_id:m.conversation_id||'',pinned:!!m.pinned})});refreshApp('profile')}});
}

/* ---- Memory: all of them ---- */
async function renderMemory(body){
  let d,st;try{[d,st]=await Promise.all([apiJSON('/api/memories'),apiJSON('/api/knowledge/status').catch(()=>({})),loadSpaces()])}catch(e){return profileFail(body,e,'What it remembers couldn\u2019t be read')}
  if(PROFILE_TAB!=='memory')return;
  memPaint(body,d,st);
}
function memPaint(body,d,st){
  const user=memMine(d.memories),chats=d.memories.filter(m=>m.scope==='session'),mine=MEM.tab==='user',again=()=>memPaint(body,d,st),list=kStack();
  const draw=()=>{
    const w=MEM.q.toLowerCase().split(/\s+/).filter(Boolean),hit=m=>w.every(x=>(m.content+' '+(m.conversation_title||'')).toLowerCase().includes(x));
    const rows=(mine?user:chats).filter(hit);
    if(!rows.length)return list.replaceChildren(w.length?kEmpty({icon:'search',title:'Nothing matches \u201c'+MEM.q.trim()+'\u201d',body:'Try one word.'})
      :mine?kEmpty({icon:'k_book',title:'Nothing yet',body:'It keeps things as you chat, or when you add one here.',action:kBtn('Interview me',()=>memAsk('What should you remember about me? Interview me briefly.'))})
      :kEmpty({icon:'k_chat',title:'Nothing from your chats yet',body:'What a chat decided is kept with that chat, and used only there.'}));
    if(mine)return list.replaceChildren(kList(rows.map(m=>memRow(m,again))));
    // the chat that's open stands first: it's the one somebody means by "this chat"
    const by=new Map();rows.forEach(m=>{const k=m.conversation_id||'';if(!by.has(k))by.set(k,[]);by.get(k).push(m)});
    const cur=typeof currentConv!=='undefined'&&currentConv,keys=[...by.keys()].sort((a,b)=>(b===cur)-(a===cur));
    list.replaceChildren(...keys.map(k=>kSec({title:by.get(k)[0].conversation_title||'A chat that was deleted',sub:k&&k===cur?'The chat you have open':'',
      actions:by.get(k)[0].conversation_title?[kBtn('Open the chat',()=>{openApp('chat');setTimeout(()=>openConv(k),200)},{size:'sm',kind:'quiet'})]:[]},kList(by.get(k).map(m=>memRow(m,again))))));
  };
  const field=kInput({placeholder:mine?'I work from home on Fridays':'We decided on the small box',label:mine?'Something to remember about you':'Something to remember in the open chat',enter:()=>add()});
  const add=async()=>{const v=field.value.trim();if(!v)return field.focus();
    if(!mine&&!currentConv)return toast('Open the chat it belongs to first.',{kind:'warn'});
    try{await apiJSON('/api/memories',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({content:v,scope:MEM.tab,...(mine?{}:{conversation_id:currentConv})})})}catch(e){return toast(e.message||'That couldn\u2019t be saved.',{kind:'err'})}
    kUsed(field);field.value='';toast('\u2713 I\u2019ll remember that');refreshApp('profile')};
  const bar=kBar({fill:true},field,kBtn('Remember it',add,{kind:'primary'}));bar.dataset.memadd='';
  const n=user.length,pin=user.filter(m=>m.pinned).length;
  profilePage(body,d.kept_on?mindKeptOn(d):null,
    kHead({title:mine?(n?kSpell(n).replace(/^./,c=>c.toUpperCase())+(n===1?' thing':' things')+' I keep in mind.':'Nothing to keep in mind yet.'):(chats.length?'What your chats decided.':'Nothing from your chats yet.'),
      sub:mine?'Used in every chat'+(pin?', the '+(pin===1?'one':kSpell(pin))+' marked first of all':'')+'. Press one to change it.':'Each is used only in its own chat. Press one to change it, or to keep it for good.'}),
    kAside(kStack(bar,kBar({},kSeg([{value:'user',label:'About you '+n},{value:'session',label:'From chats '+chats.length}],MEM.tab,v=>{MEM.tab=v;MEM.edit='';again()}),kSearch('Search what it remembers',MEM.q,v=>{MEM.q=v;draw()})),list),memHow(st,true),360));
  draw();
}
async function setAutoLearn(on){
  await fetch('/api/config',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({memory:{auto_extract:!!on}})});
  toast(on?'\u2713 It learns from your chats now':'It stopped learning from your chats');}
async function tidyKnowledge(){
  await fetch('/api/knowledge/maintain',{method:'POST'});
  toast('Tidying in the background');}
