/* ================= What you have connected and what your agent knows =================
   MCP Servers and Skills were apps of their own, each a second catalogue of what the Store already showed. They are the
   Store's Connectors and Skills tabs now (APP_FOLD in 04-wm.js), so openApp('mcp') and openApp('skills') still land
   there. Everything they managed is here: a server's tools, sign-in, on and off, its manual and removing it; the
   connectors you set up in Claude; one added by hand; a skill read, changed and written. The actions are 16's and the
   routes'. TUI: `bento mcp`, `bento skills`. */
function storeConnHead(md){
  const s=md.servers||[],on=s.filter(x=>x.status==='connected'),ask=s.filter(x=>x.status==='asking'||(x.auth==='oauth'&&!x.authorized&&x.enabled)),bad=s.filter(x=>x.enabled&&!on.includes(x)&&!ask.includes(x)&&!['connecting','authorizing'].includes(x.status));
  const say=ask.length?ask[0].name+(ask[0].status==='asking'?' is waiting for your answer.':' wants you to sign in.'):bad.length?bad[0].name+' isn\u2019t answering.'
    :on.length?kNumWord(on.length)+(on.length===1?' service is':' services are')+' connected.':'Connect what you already use';
  return kHead({say:true,title:say,sub:'Once it\u2019s connected, '+agentName()+' can use it in every chat.'});
}
function storeYours(md,manual){
  const list=md.servers||[],off=md.available===false?kNote('Connectors need one more part of Bento: run uv add mcp, then restart.','err'):null;
  if(!list.length)return off;
  return kSec({title:'Yours'},off,kList(list.map(s=>{
    const [w,tone]=mcpState(s),n=(s.tools||[]).length,wants=s.auth==='oauth'&&!s.authorized&&s.enabled,held=s.held||s.status==='asking';
    const r=kRow({lead:kMark('k_puzzle',tone==='err'?'#b91c1c':'','sm'),title:s.name,sub:s.error||(n?kCount(n,'thing it can do','things it can do'):s.enabled?'':'Switched off'),
      meta:[kChip(w.charAt(0).toUpperCase()+w.slice(1),tone),wants?kBtn('Sign in',()=>mcpSignIn(s.name),{size:'sm',kind:'primary'}):held?kBtn('Review',()=>ovGo('oversight:connections'),{size:'sm',kind:'primary'}):null,
        kBtn('Open',()=>storeServer(s,manual[s.name]),{size:'sm'})].filter(Boolean)});
    r.dataset.mcp=s.name;return r})));
}
/* one service: what each tool does, whether it only reads, and everything you can do to it */
function storeServer(s,doc){
  const tools=(s.tools||[]).map(t=>typeof t==='string'?{name:t}:t),shut=fn=>()=>{sh.close();fn()};
  const acts=[kBtn('Remove',shut(()=>mcpDel(s.name)),{kind:'quiet',icon:'k_trash'}),
    s.auth==='oauth'&&s.authorized?kBtn('Sign out',shut(()=>mcpSignOut(s.name))):null,
    doc?kBtn('Read its manual',shut(()=>{docsCur=doc;openApp('docs');refreshApp('docs')})):null,
    kBtn(s.enabled?'Switch off':'Switch on',shut(()=>mcpToggle(s.name)),{kind:s.enabled?'':'primary'})].filter(Boolean);
  const sh=kSheet({title:s.name,sub:s.transport==='http'?'Online, at '+s.url:'Runs here: '+(s.command+' '+(s.args||'')).trim(),actions:acts},
    s.error?kNote(s.error,s.status==='asking'?'warn':'err'):null,
    s.instructions?kText(s.instructions.slice(0,600)+(s.instructions.length>600?'\u2026':'')):null,
    tools.length?kSec({title:kCount(tools.length,'thing it can do','things it can do'),sub:'One that only reads isn\u2019t stopped for a yes after your agent has read something from outside.'},
      kList(tools.map(t=>({title:t.name,sub:String(t.description||'Its server didn\u2019t say what this does.').split('\n')[0].slice(0,180),meta:[mcpReadsPick(s.name,t)].filter(Boolean)})))):kText('Its tools show here once it\u2019s connected.'));
  sh.el.dataset.server=s.name;
}
/* the connectors set up in Claude: names and addresses only, each signed in to again here (claudeconn.py) */
function storeClaude(box){
  const C=MCPCLAUDE,b=box||kStack(),ready=(C.items||[]).filter(i=>i.state==='ready');b.dataset.claude='1';
  const inside=C.busy?kText('Asking Claude Code. It checks each one, so this takes a few seconds.')
    :!C.items?kCard({},kText('Connectors you added in Claude work only inside Claude. Bring them here and '+agentName()+' can use them, under your own rules.'),kBar({},kBtn('Look at my Claude connectors',mcpClaudeLook)))
    :C.items.length?kList(C.items.map(i=>({title:i.name,sub:i.why||i.shown,meta:[i.state==='ready'?kBtn('Bring it in',()=>mcpClaudeBring([i.key]),{size:'sm'}):i.state==='in-bento'?kChip('Here','ok'):null].filter(Boolean)}))):kText('Claude Code has no connectors to bring.');
  b.replaceChildren(kSec({title:'From your Claude',actions:ready.length>1&&!C.busy?[kBtn('Bring in all '+ready.length,()=>mcpClaudeBring(null),{size:'sm'})]:null},inside,C.msg?kNote(C.msg,'warn'):null));
  return b;
}
function storeByHand(){
  const f={name:'',how:'http',at:''},n=kInput({placeholder:'weather',on:v=>{f.name=v}}),at=kInput({placeholder:'https://example.com/mcp',on:v=>{f.at=v}});
  const how=kSelect([{value:'http',label:'An address on the web'},{value:'stdio',label:'A command on this computer'}],'http',v=>{f.how=v;at.placeholder=v==='http'?'https://example.com/mcp':'npx -y @playwright/mcp@latest'});
  return kFold('Add one by its address or command',{},kField('Its name',n),kField('What it is',how),kField('Where it is',at,'It asks before it does anything, unless it only reads.'),kBar({end:true},kBtn('Connect it',()=>{
    const name=f.name.trim().replace(/\s+/g,'-'),v=f.at.trim();if(!name||!v)return toast('It needs a name and an address or command',{kind:'warn'});
    const w=v.split(/\s+/);MCPCFG[name]=f.how==='http'?{transport:'http',url:v,enabled:true}:{transport:'stdio',command:w[0],args:w.slice(1).join(' '),enabled:true};kUsed(n);kUsed(at);mcpSave()},{kind:'primary'})));
}
/* a skill: read it, change it, or write a new one */
function skillSheet(s){
  const f={name:s?s.name:'',description:s?s.description||'':'',content:s?s.content||'':''};
  const sh=kSheet({title:s?s.name:'Write a skill',sub:'What it says is what your agent follows.',actions:[
    s?kBtn('Remove',async()=>{if(!await osConfirm('Remove '+s.name+'?','Your agent stops following it.',{danger:true,confirmText:'Remove'}))return;await fetch('/api/skills/'+encodeURIComponent(s.id),{method:'DELETE'});sh.close();refreshApp('store')},{kind:'quiet',icon:'k_trash'}):kBtn('Cancel',()=>sh.close(),{kind:'quiet'}),
    kBtn('Save',async()=>{
      if(!f.name.trim()||!f.content.trim())return toast('It needs a name and something to follow',{kind:'warn'});
      try{await apiJSON('/api/skills',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(f)});sh.close();refreshApp('store')}catch(e){toast(e.message,{kind:'err'})}},{kind:'primary'})]},
    kField('Name',kInput({value:f.name,placeholder:'deploy-checklist',on:v=>{f.name=v}})),
    kField('When to use it',kInput({value:f.description,placeholder:'Before anything goes live',on:v=>{f.description=v}}),'One line. Your agent reads this to decide.'),
    kField('What to do',kInput({rows:12,value:f.content,placeholder:'Step by step, in your own words',on:v=>{f.content=v}})));
}
