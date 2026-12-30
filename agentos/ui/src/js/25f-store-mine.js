/* ================= What you have connected and what your agent knows =================
   MCP Servers and Skills were apps of their own, each a second catalogue of what the Store already showed. They are the
   Store's Connectors and Skills tabs now (APP_FOLD in 04-wm.js), so openApp('mcp') and openApp('skills') still land
   there. A connector and its page are 25h-connectors.js; here are the ones you set up in Claude, one added by hand, and a
   skill read, changed and written. The actions are 16's and the
   routes'. TUI: `bento mcp`, `bento skills`. */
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
