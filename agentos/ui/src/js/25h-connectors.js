/* ================= Connectors: the services your agent can use =================
   Asked for as "the connectors look very simple, it needs to look professional with their logos, superb in looks and what it does",
   and "I should have an option of signing out". The tab opens with what you have, each with its own icon and how it stands, then
   everything there is, by what it is for. Pressing one opens its page: what to ask it, what it can look up and what it can change,
   what it was used for, and the ways out (sign out, switch off, remove) in plain view. Which services there are and how each stands
   is connectors.py's one answer; adding one by a key or a program is still mcpPreset (16). Text nodes and the kit only.
   TUI: bento mcp list, connect, signout. */
var CONN={open:'',cat:'all',d:null,all:false};
var CONN_CATS=[['all','All'],['finance','Money'],['media','Pictures and video'],['work','Work'],['marketing','Marketing'],['web','Web and search'],['dev','For developers'],['here','On this computer']];
var CONN_OWN={filesystem:'folder',fetch:'globe',memory:'k_book',"sequential-thinking":'k_list',git:'k_git',time:'clock',sqlite:'k_server',everything:'k_puzzle'};
var CONN_TONE={connected:'ok',signin:'warn',waiting:'warn',asking:'warn',connecting:'acc',trouble:'err',ended:'err'};

/* everything that can be connected, once each: a service you sign in to is better than its key or its program */
function connAll(){
  const D=CONN.d,own=new Set(D.signin.map(e=>e.key)),names=new Set(D.yours.map(y=>y.name)),cat=c=>({productivity:'work'}[c]||c);
  return [...D.signin.map(e=>({key:e.key,title:e.title,by:e.by,about:e.about,cat:cat(e.cat),how:'You sign in',have:e.have,checked:true,page:e.page,asks:e.asks,go:()=>mcpConnectCurated(e.registry_name),word:'Connect'})),
    ...MCP_CATALOG.filter(e=>!own.has(e.k)).map(e=>({key:e.k,title:e.n,by:'',about:e.d+'.',cat:['here','web','dev','work'][e.g]||'work',how:storeNeeds(e)||'Free, no account',have:names.has(e.k),icon:CONN_OWN[e.k]||'',asks:[],
      go:async()=>{await mcpPreset(e.k);refreshApp('store')},word:'Connect'}))];
}
/* ---------- found by typing ----------
   Asked for as "when I type higgsfield it doesn't show me that". Every connector is a row of the one index (placesAll), so Chat's
   list, the prompt bar, the app wall and the agent's open_place all find it: yours with how it stands, the rest as something to connect. */
var CONNIDX={rows:[],at:0,busy:false};
function connPlaces(){
  if(!CONNIDX.busy&&Date.now()-CONNIDX.at>60000&&!(typeof zeroScreen==='function'&&zeroScreen())){
    CONNIDX.busy=true;fetch('/api/connectors').then(r=>r.ok?r.json():null).then(d=>{if(d)connIndex(d)}).catch(()=>{}).finally(()=>{CONNIDX.busy=false;CONNIDX.at=Date.now()});
  }
  return CONNIDX.rows;
}
function connIndex(d){
  const was=CONN.d;CONN.d=d;const say={finance:'bank broker stocks shares trading portfolio',media:'video image picture design audio',work:'notes documents tickets',marketing:'ads campaigns social analytics',web:'search',dev:'code',here:''};
  const row=(id,title,hint,words)=>({label:title,app:'store',hint,logo:id,tab:'',adm:false,words:['connect '+title.toLowerCase(),...words.map(w=>String(w||'').toLowerCase()).filter(Boolean)],go:()=>{STORE_TAB='extensions';CONN.open=id;openApp('store');refreshApp('store')}});
  const mine=d.yours.map(y=>row(y.name,y.title,y.words==='Sign in'?'Yours, sign in to use it':'Yours, '+y.words.charAt(0).toLowerCase()+y.words.slice(1),[y.name,y.key,y.by,'connector'])),had=new Set(d.yours.map(y=>y.key||y.name));
  CONNIDX.rows=[...mine,...connAll().filter(x=>!x.have&&!had.has(x.key)).map(x=>row(x.key,x.title,'Connect it',[x.key,x.by,...(say[x.cat]||'').split(' ')]))];
  if(was)CONN.d=was;
}
function connLogo(y,size){return kLogo(y.key||y.name,y.title,size,y.icon||(!y.site&&CONN_OWN[y.name])||'')}
function connAsk(text){homeSay('',text)}
function connOpen(id){CONN.open=id;CONN.all=false;refreshApp('store')}

async function storeConnectors(){
  const [d,md,reg]=await Promise.all([apiJSON('/api/connectors'),apiJSON('/api/mcp'),apiJSON('/api/mcp/registry').catch(()=>({}))]);
  connIndex(d);CONN.d=d;CONN.live={};MCPCFG={};md.servers.forEach(s=>{MCPCFG[s.name]=mcpSnap(s);CONN.live[s.name]=s});CONN.doc={};(reg.registry||[]).forEach(x=>{CONN.doc[x.name]=x.doc_file});
  const all=connAll();
  if(CONN.open){const y=d.yours.find(x=>x.name===CONN.open||x.key&&x.key===CONN.open),c=all.find(x=>x.key===CONN.open);if(y)return connPage(y);if(c)return connOffer(c);CONN.open=''}
  const find=kSearch('Search for more: a calendar, a bank…',STORE_DISC.q,storeDiscoverSoon);find.querySelector('input').id='disc-q';
  const box=kStack();box.dataset.found='1';box.hidden=!STORE_DISC.q;
  const known=kStack(connYours(d),connList(all),storeClaude(),storeByHand());known.dataset.known='1';known.hidden=!!STORE_DISC.q;
  return [connHead(d,all),d.available===false?kNote('Connectors need one more part of Bento: run uv add mcp, then restart.','err'):null,find,box,known].filter(Boolean);
}
function connHead(d,all){
  const on=d.yours.filter(y=>y.stands==='connected'),ask=d.yours.find(y=>['signin','waiting','asking'].includes(y.stands)),bad=d.yours.find(y=>['trouble','ended'].includes(y.stands));
  const say=ask?ask.title+(ask.stands==='asking'?' is waiting for your answer.':' wants you to sign in.'):bad?bad.title+' isn\u2019t answering.':on.length?kNumWord(on.length)+(on.length===1?' service is':' services are')+' connected.':'Connect what you already use.';
  const show=d.yours.length?d.yours:all.filter(x=>x.checked);
  return kHead({say:true,short:true,title:say,sub:agentName()+' can use what you connect in every chat. You stay signed in with the service, and you can sign out here.',pic:kLogos(show.map(x=>({key:x.site||x.checked||!x.name?x.key||x.name:'',name:x.title,icon:!x.site&&CONN_OWN[x.name]||''})))});
}
function connYours(d){
  if(!d.yours.length)return null;
  return kSec({title:'Yours'},kGrid(260,d.yours.map(y=>{
    const go=['signin','signed_out','waiting'].includes(y.stands)?kBtn('Sign in',()=>mcpSignIn(y.name),{size:'sm',kind:'primary'}):y.stands==='asking'||y.stands==='ended'?kBtn('Review',()=>ovGo('oversight:connections'),{size:'sm',kind:'primary'})
      :y.stands==='off'?kBtn('Switch on',()=>connSwitch(y,true),{size:'sm'}):null;
    const c=kConn({logo:connLogo(y),title:y.title,by:y.by?'By '+y.by:y.online?'Added by you':'Runs on this computer',tone:CONN_TONE[y.stands]==='err'?'err':CONN_TONE[y.stands]==='warn'?'warn':'',
      body:y.why||(y.used.n?`Used ${kCount(y.used.n,'time','times')} in the last ${d.days} days, last ${connWhen(y.used.last)}.`:y.stands==='connected'?'Ready, and not used yet.':y.stands==='off'?'It rests until you switch it on.':y.stands==='signed_out'?'Bento has forgotten its sign-in.':'')||y.about,
      on:()=>connOpen(y.name),foot:[kChip(y.words,CONN_TONE[y.stands]||'',true),go].filter(Boolean)});
    c.dataset.mcp=y.name;return c})));
}
function connWhen(at){const s=Date.now()/1000-at;return s<90?'just now':s<5400?kCount(Math.round(s/60),'minute','minutes')+' ago':s<129600?kCount(Math.round(s/3600),'hour','hours')+' ago':kCount(Math.round(s/86400),'day','days')+' ago'}
function connList(all){
  const cats=CONN_CATS.filter(([id])=>id==='all'||all.some(x=>x.cat===id)),L=all.filter(x=>!x.have&&(CONN.cat==='all'||x.cat===CONN.cat));
  const seg=kSeg(cats.map(([value,label])=>({value,label})),CONN.cat,v=>{CONN.cat=v;refreshApp('store')});seg.setAttribute('aria-label','What it is for');
  return kSec({title:'Everything you can connect',sub:'Each one asks you first. Nothing is connected until you say so.'},seg,L.length?kGrid(260,L.map(x=>{
    const c=kConn({logo:connLogo(x),title:x.title,by:x.by?'By '+x.by:x.cat==='here'?'Runs on this computer':x.how==='Free, no account'?'':'Runs on this computer',body:x.about,on:()=>connOpen(x.key),foot:[kChip(x.how),connGo(x,'sm')]});
    c.dataset.conn=x.key;return c})):kText('You have all of these.'));
}
function connGo(x,size){const b=kBtn(x.word,async()=>{b.disabled=true;try{await x.go()}finally{b.disabled=false}},{size,kind:size?'':'primary'});return b}
function connBack(){return {label:'All connectors',on:()=>connOpen('')}}

/* ---------- one you could connect ---------- */
function connOffer(x){
  return [kHead({back:connBack(),mark:connLogo(x,'lg'),title:x.title,sub:x.about,facts:[x.by?'By '+x.by:null,x.checked?kChip('Checked by Bento','ok'):null,x.how].filter(Boolean),actions:[connGo(x,''),x.page?kLink('Its own page',x.page):null].filter(Boolean)}),
    x.asks.length?connAsks(x.asks,'What you could ask'):null,
    kSec({title:'What happens when you connect it'},kList([
      x.checked?{lead:kMark('lock','','sm'),title:'You sign in on '+x.title+'\u2019s own page',sub:'Bento never sees your password.'}:x.how==='Free, no account'?{lead:kMark('power','','sm'),title:'It starts',sub:'There is no account to make.'}:{lead:kMark('keys','','sm'),title:'You give it a key',sub:'It is kept in your vault, and nobody can read it back.'},
      {lead:kMark('shield','','sm'),title:agentName()+' sees what it can do',sub:'Looking things up just happens. Anything that changes something asks you first.'},
      {lead:kMark('k_out','','sm'),title:'You can sign out any time',sub:'On this page, in one press.'}]))].filter(Boolean);
}
function connAsks(asks,title){return kSec({title},kList(asks.map(a=>({lead:kMark('k_chat','','sm'),title:a,on:()=>connAsk(a)}))))}

/* ---------- one of yours ---------- */
function connPage(y){
  const s=CONN.live[y.name]||{},signin=['signin','signed_out','waiting'].includes(y.stands),can=y.how!=='open'&&y.stands!=='signed_out'&&!(y.how==='signin'&&!s.authorized);
  const acts=[signin?kBtn('Sign in',()=>mcpSignIn(y.name),{kind:'primary'}):y.stands==='off'?kBtn('Switch on',()=>connSwitch(y,true),{kind:'primary'}):['asking','ended'].includes(y.stands)?kBtn('Review',()=>ovGo('oversight:connections'),{kind:'primary'})
      :y.stands==='trouble'?kBtn('Try again',()=>connSwitch(y,true),{kind:'primary'}):kBtn('Ask '+agentName()+' about it',()=>connAsk(y.asks[0]||'What can you do for me with '+y.title+'?'),{kind:'primary',icon:'k_chat'}),
    can?kBtn('Sign out',()=>connSignOut(y)):null].filter(Boolean);
  const tools=(s.tools||[]).map(t=>typeof t==='string'?{name:t}:t),out=[
    kHead({back:connBack(),mark:connLogo(y,'lg'),title:y.title,sub:y.about||'',facts:[kChip(y.words,CONN_TONE[y.stands]||'',true),y.by?'By '+y.by:null,y.checked?'Checked by Bento':null].filter(Boolean),actions:acts}),
    y.why?kNote(y.why,y.stands==='asking'?'warn':'err'):null,
    y.stands==='connected'?kGrid(138,kStat(y.used.n,`times used, ${CONN.d.days} days`),kStat(y.used.n?connWhen(y.used.last):'Not yet','last used'),kStat(y.reads,'things it can look up'),kStat(y.acts,'things it can change')):null,
    y.asks.length&&y.stands==='connected'?connAsks(y.asks,'Try asking'):null,
    connTools(y,tools),connWho(y),connAccount(y,s,can)].filter(Boolean);
  out[0].dataset.server=y.name;return out;
}
/* a tool's own name in words, what its service says it does, how often it was used, and whether it asks */
function connTools(y,tools){
  if(!tools.length)return y.stands==='connected'?kText('It hasn\u2019t said what it can do.'):null;
  const say=n=>{const w=n.replace(/([a-z])([A-Z])/g,'$1 $2').replace(/[_-]+/g,' ').trim();return w.charAt(0).toUpperCase()+w.slice(1).toLowerCase()},n=t=>y.used.tools[t.name]||0;
  const part=(title,sub,L)=>{if(!L.length)return null;L.sort((a,b)=>n(b)-n(a));const few=CONN.all?L:L.slice(0,6);
    return kSec({title,sub},kList(few.map(t=>({title:say(t.name),sub:connFirst(t.description)+(n(t)?' Used '+kCount(n(t),'time','times')+'.':''),meta:[mcpReadsPick(y.name,t)].filter(Boolean)}))),L.length>few.length?kBar({},kBtn('Show all '+L.length,()=>{CONN.all=true;refreshApp('store')})):null)};
  return kStack(part('What it can look up','These don\u2019t change anything, so they just happen.',tools.filter(t=>t.reads)),part('What it can change',agentName()+' asks you before any of these.',tools.filter(t=>!t.reads)));
}
function connFirst(d){const t=String(d||'').split('\n')[0].trim(),m=t.match(/^.{20,170}?[.!?](?=\s|$)/);return m?m[0]:t.length>170?t.slice(0,167).replace(/\s+\S*$/,'')+'\u2026':t||'Its service didn\u2019t say what this does.'}
function connWho(y){
  const rows=[...y.needed.map(w=>({lead:kMark(w.kind==='mission'?'k_flag':'agent','','sm'),title:w.name,sub:w.kind==='mission'?'A mission that may use it':'An agent that was given it',on:w.kind==='mission'?()=>{openApp('jobs');if(typeof msOpen==='function')setTimeout(()=>msOpen(w.name),300)}:()=>placeSettings('agent')()})),
    ...y.used.who.filter(([n])=>!y.needed.some(w=>w.name===n)).map(([n,c])=>({lead:kMark(n?'agent':'user','','sm'),title:n||agentName(),sub:'Used it '+kCount(c,'time','times')+' in the last '+CONN.d.days+' days'}))];
  return rows.length?kSec({title:'Who uses it'},kList(rows)):null;
}
function connAccount(y,s,can){
  const doc=CONN.doc[y.name],row=(title,sub,b)=>({title,sub,meta:[b]});
  return kSec({title:'Your connection'},kList([
    y.how==='signin'?row(can?'Signed in':'Not signed in',can?(y.signed_at?'Last renewed '+connWhen(y.signed_at)+'. ':'')+'Signing out makes Bento forget it, and asks '+y.title+' to end it too.':'You sign in on '+y.title+'\u2019s own page.',can?kBtn('Sign out',()=>connSignOut(y),{size:'sm'}):kBtn('Sign in',()=>mcpSignIn(y.name),{size:'sm'}))
      :y.how==='key'?row('Let in by a key','It is in your vault. Signing out forgets it.',kBtn('Sign out',()=>connSignOut(y),{size:'sm'})):null,
    s.enabled!==false&&y.stands!=='signed_out'?row('Switched on','Off, it rests and keeps its sign-in.',kBtn('Switch off',()=>connSwitch(y,false),{size:'sm'})):null,
    doc?row('Its manual','What Bento wrote down about using it.',kBtn('Read it',()=>{docsCur=doc;openApp('docs');refreshApp('docs')},{size:'sm'})):null,
    row('Where it is',s.transport==='http'?s.url||'':'Runs here: '+((s.command||'')+' '+(s.args||'')).trim(),y.page?kLink('Its own page',y.page):null),
    row('Take it off','It leaves your list. Nothing is deleted at '+y.title+'.',kBtn('Remove',async()=>{CONN.open='';await mcpDel(y.name)},{size:'sm',kind:'danger'}))].filter(Boolean).map(r=>({...r,meta:r.meta.filter(Boolean)}))));
}
async function connSwitch(y,on){
  try{await apiJSON('/api/connectors/'+encodeURIComponent(y.name),{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({enabled:on})});toast(y.title+(on?' is starting':' is switched off'));refreshApp('store');if(on)setTimeout(()=>refreshApp('store'),2500)}catch(e){toast(e.message,{kind:'err'})}
}
async function connSignOut(y){
  if(!await osConfirm('Sign out of '+y.title+'?',agentName()+' stops using it'+(y.needed.length?', and so do '+y.needed.map(w=>w.name).slice(0,3).join(', '):'')+'. You can sign in again any time.',{confirmText:'Sign out'}))return;
  try{
    const key=y.how==='key',d=await apiJSON(key?'/api/connectors/'+encodeURIComponent(y.name)+'/key':'/api/mcp/oauth/'+encodeURIComponent(y.name),{method:'DELETE'});
    toast(key?'Signed out of '+y.title+'. Its key is gone.':d.told?'Signed out. '+y.title+' ended it too.':'Signed out. '+y.title+' may still list Bento in its own settings.',{ms:6500});refreshApp('store');
  }catch(e){toast(e.message,{kind:'err'})}
}
