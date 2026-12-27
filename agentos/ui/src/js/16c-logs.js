/* ================= Logs: what happened here, in words, on the kit =================
   The diary keeps one row per step. Shown as a table of those rows it was a wall of names and JSON, so the
   page reads them back: steps one after another by the same agent are one line ("Bento read three files and
   opened a web page"), what you asked is said as what you asked, and the row as it was written is under it.

   The title is how today went, from the errors of both diaries, whatever the list is filtered to. Filtering
   or searching shows every row by itself, so a search for a tool's own name finds that step.

   Faces. GUI and SUI: this window. Phone: the same page in one column. TUI: tab 6 and `bento logs`.
   State is on the window (w.kind, w.q, w.src): a routine opens Logs on a kind by setting w.kind. */
var LOG_KINDS=[['','Everything'],['turn','What you asked'],['tool','Steps'],['policy','Permissions'],['mcp','Connected services'],['telegram','Telegram'],['whatsapp','WhatsApp'],
  ['task','Schedules'],['memory','Memory'],['browser','Browser'],['device','Devices'],['provision','Setting machines up'],['screen','This screen'],['system','Bento itself'],['page','Pages that broke'],['error','Went wrong']];
/* a tool as [to do it, did it, one of them, several, the argument that names it] */
var LOG_DID={
  fetch_url:['open','opened','a web page','web pages','url'],browser_open:['open','opened','a page in the browser','pages in the browser','url'],browser_read:['read','read','the page'],browser_click:['click','clicked','in the browser'],browser_type:['type','typed','in the browser'],
  read_file:['read','read','a file','files','path'],read_handle:['read','read','what a colleague handed over'],list_dir:['look','looked','in a folder','folders'],search_files:['search','searched','your files'],write_file:['write','wrote','a file','files','path'],edit_file:['change','changed','a file','files','path'],
  run_command:['run','ran','a command','commands'],run_python:['run','ran','some Python','pieces of Python'],run_script:['run','ran','a script','scripts','name'],save_script:['keep','kept','a script','scripts','name'],recall:['look','looked','through what it remembers'],remember:['remember','remembered','something','things'],forget:['forget','forgot','something','things'],kg_query:['check','checked','how things connect'],kg_add:['note','noted','how two things connect'],
  delegate:['hand','handed','work to a colleague','pieces of work to colleagues','subagent'],ask_agent:['ask','asked','a colleague','questions of colleagues','agent'],huddle:['call','called','the team together'],department_task:['hand','handed','work to a department','pieces of work to departments','department'],
  show_scene:['show','showed','something on the Stage','things on the Stage'],show_big:['make','made','a scene on the Stage'],scene_try:['try','tried','a drawing','drawings'],scene_ask:['ask','asked','for pictures and maps'],scene_done:['finish','finished','a scene'],
  save_report:['write','wrote','a report','reports'],make_document:['make','made','a document','documents','title'],make_deck:['make','made','a deck','decks','title'],make_sheet:['make','made','a spreadsheet','spreadsheets','title'],make_page:['make','made','a page','pages','title'],
  schedule_task:['set up','set up','a schedule','schedules'],create_app:['build','built','an app','apps','name'],create_flow:['draft','drafted','a mission','missions','name'],run_flow:['start','started','a mission','missions','name'],create_subagent:['add','added','an agent to the team','agents to the team','name'],
  brief_item:['put','put','something on your Brief','things on your Brief'],notify:['send','sent','a notice','notices'],telegram_send:['send','sent','a message on Telegram','messages on Telegram'],mail_search:['look','looked','through your mail'],mail_read:['read','read','a message','messages'],mail_send:['send','sent','an email','emails'],calendar_events:['check','checked','your calendar'],
  find_tools:['look','looked','for the right tool'],goal_status:['check','checked','your goals'],mission_status:['check','checked','your missions'],mission_tell:['pass','passed','on what you said to a mission','on things you said to missions'],goal_save:['keep','kept','a goal','goals','title'],finish:['finish','finished','and handed it back'],note:['leave','left','a note','notes'],request_capability:['ask','asked','for an ability it lacks'],
  mission_db_query:['read','read','the mission\u2019s own records'],mission_db_run:['add','added','to the mission\u2019s own records'],llm_generate:['ask','asked','the AI'],appChat:['ask','asked','the AI'],appAgent:['ask','asked','your agent for something','things of your agent'],search_docs:['read','read','the manual'],
};

/* what Bento's own work failing means, for the errors it writes about itself */
var LOG_BROKE=[[/^knowledge extraction (failed|could not)/,'It couldn\u2019t learn from a chat'],[/^(session rollup|kg dedup|embedding backfill|filling the graph from memory|suggestion pass) failed/,'Tidying what it remembers didn\u2019t work'],[/^notification triage failed/,'It couldn\u2019t sort your notices'],
  [/^login briefing failed|^brief: /,'The Brief couldn\u2019t be put together'],[/^whatsapp link resume/,'WhatsApp couldn\u2019t be linked again'],[/^mcp index sync failed/,'The list of connectors couldn\u2019t be fetched'],[/^mission \w+: /,'A mission stopped on a problem'],[/^parked runs/,'Work that was waiting for you couldn\u2019t be picked up'],
  [/^(retention sweep|search index refresh) failed/,'A tidy-up of Bento\u2019s own files didn\u2019t work'],[/^IO gate blocked/,'Something was stopped: it isn\u2019t allowed from there']];

function renderLogs(body,w){
  w.kind=w.kind||'';w.q=w.q||'';w.src=w.src||'';w.logSig='';w.logOpen=w.logOpen||new Set();
  const keep=kKeep(body),head=kStack(),list=kStack(),more=kStack();
  let deb;const find=kSearch('Search what happened',w.q,v=>{clearTimeout(deb);deb=setTimeout(()=>{w.q=v.trim();logsLoad(w)},300)});
  const views=kStack(),r=kRoot(kPage({},head,kBar({},find,views),more,list));r.dataset.logs='';w.logAt={head,list,more,views};
  body.replaceChildren(r);if(keep)keep(body);
  stopWinTicks(w);
  winTick(w,()=>logsLoad(w),5000,{key:'poll'});
}
function logsSet(w,o){
  // what the server printed has no kinds: choosing one leaves the other
  if(o.src==='service')o.kind='';else if(o.kind&&w.src==='service')o.src='';
  Object.assign(w,o);
  if('kind' in o&&typeof watchNote==='function')watchNote('view','logs',w.kind);
  logsLoad(w);
}
/* the bar and its fold: which of two views, and, for somebody looking for one thing, which diary and which kind */
function logsBar(w,d,wrong){
  const at=w.logAt,srcs=d.sources||[],sig=JSON.stringify([w.kind,w.src,srcs,wrong,!!w.logMore]);
  if(at.sig===sig)return;at.sig=sig;
  const seg=kSeg([{value:'',label:'Everything'},{value:'error',label:'Went wrong'+(wrong?', '+wrong+' today':'')}],w.kind==='error'?'error':w.kind?'other':'',v=>logsSet(w,{kind:v}));
  const kind=kSelect(LOG_KINDS.map(([value,label])=>({value,label})),w.kind,v=>logsSet(w,{kind:v}));kind.setAttribute('aria-label','What kind of thing');
  // the diaries this person may read: their own, the machine's (devices, links, setting machines up), and what
  // the server printed. One is no choice, so it shows only for two or more
  const src=srcs.length>1?kSelect([{value:'',label:srcs.filter(x=>x.id!=='service').length>1?'Yours and this computer\u2019s':'Bento\u2019s diary'}].concat(srcs.map(x=>({value:x.id,label:x.name}))),w.src,v=>logsSet(w,{src:v})):null;
  if(src)src.setAttribute('aria-label','Which diary');
  const f=kFold('Look closer',{open:w.logMore||!!(w.src||(w.kind&&w.kind!=='error'))},kGrid(220,kField('Kind',kind),src?kField('Where from',src):null),
    w.src==='service'?null:kBar({},kBtn('Clear the diary',()=>logsClear(),{size:'sm',kind:'danger',icon:'k_trash'})));
  f.ontoggle=()=>{w.logMore=f.open};
  at.views.replaceChildren(seg);at.more.replaceChildren(f);
}
async function logsLoad(w){
  const at=w.logAt;if(!at||!at.list.isConnected)return;
  const get=(k,q,src,n)=>apiJSON('/api/logs?limit='+(n||300)+'&kind='+encodeURIComponent(k)+'&q='+encodeURIComponent(q)+'&source='+encodeURIComponent(src));
  let d;try{d=await get(w.kind==='error'?'error':w.kind,w.q,w.src,w.logN)}catch(e){if(!w.logSig)at.list.replaceChildren(kNote('The diary couldn\u2019t be read. '+(e.message||''),'err'));return}
  const top=(d.logs[0]||{}).id||'',sig=[w.kind,w.q,w.src,w.logN,top,d.logs.length].join('|');
  if(sig===w.logSig&&!(w.src==='service'))return;          // nothing new: what somebody is reading stays as it is
  w.logSig=sig;
  // how today went is asked for by itself: a filter or a search must not change it
  let bad=[];try{bad=(await Promise.all(['error','page'].map(k=>get(k,'','',200)))).flatMap(x=>x.logs)}catch(e){}
  if(sig!==w.logSig||!at.list.isConnected)return;
  const today=new Date().setHours(0,0,0,0)/1000,now=new Map(bad.filter(l=>l.created_at>=today).map(l=>[logSay(l).text,l]));
  logsBar(w,d,now.size);
  const newest=[...now.values()].sort((a,b)=>b.created_at-a.created_at)[0];
  at.head.replaceChildren(kHead({title:now.size?(now.size===1?'One thing':kSpell(now.size).replace(/^./,c=>c.toUpperCase())+' things')+' went wrong today.':'Nothing went wrong today.',
    sub:newest?'The last was '+homeAgo(newest.created_at)+': '+logSay(newest).text.replace(/\.$/,'')+'.':'Everything '+agentName()+' and your agents did, newest first.'}));
  const logs=w.kind==='error'&&!w.q&&w.src!=='service'?bad.filter(l=>!w.src||l.where===w.src).sort((a,b)=>b.created_at-a.created_at):d.logs;
  const rows=w.kind||w.q||w.src==='service'?logs.map(l=>({at:l.created_at,id:l.id,rows:[l]})):logsTogether(logs);
  if(!rows.length)return at.list.replaceChildren(kEmpty({icon:w.kind==='error'?'check':'search',title:w.kind==='error'?'Nothing has gone wrong':w.q?'Nothing matches \u201c'+w.q+'\u201d':'Nothing here yet',
    body:w.q?'Try one word, or a tool\u2019s own name.':w.src==='service'?'This server isn\u2019t keeping its own output. It does when it runs as a service.':'What your agents do is written down here as it happens.'}));
  const days=[];rows.forEach(r=>{const t=kDayName(r.at);let g=days[days.length-1];if(!g||g.t!==t)days.push(g={t,rows:[]});g.rows.push(r)});
  at.list.replaceChildren(kDays(days.map(g=>({title:g.t,sub:kCount(g.rows.length,'thing','things'),kids:[w.src==='service'?kCode(g.rows.map(r=>logClock(r.at)+'  '+r.rows[0].message).join('\n')):kLog(g.rows.map(r=>logRow(w,r)))]}))),
    ...(d.logs.length>=(w.logN||300)&&!w.logN?[kBar({},kBtn('Show earlier',()=>{w.logN=1000;logsLoad(w)}))]:[]));
}
async function logsClear(){
  if(!await osConfirm('Clear the diary?','Every line in Logs goes. What your agents may do, and the ledger of it, stay as they are.',{danger:true,confirmText:'Clear'}))return;
  await fetch('/api/logs',{method:'DELETE'});refreshApp('logs');
}

/* ---- rows into lines ---- */
function logClock(ts){return new Date(ts*1000).toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'})}
function logMeta(l){if(!l._m)try{l._m=JSON.parse(l.meta||'{}')||{}}catch(e){l._m={}}return l._m}
function logTool(l){return String(l.message||'').replace(/^app\u2192/,'').replace(/\.stream$/,'').replace(/^appLLM$/,'llm_generate')}
/* steps by the same one, close together, are one stretch of work even when another agent's fall between them */
function logsTogether(logs){
  const out=[],open={};
  logs.forEach(l=>{
    const m=logMeta(l),who=(l.kind==='tool'||l.kind==='policy')&&m.principal,day=kDayName(l.created_at);
    if(l.kind==='mcp'&&m.args)return;                       // the same call is there as the agent's own step
    if(!who){
      // the same thing done to several, one after another, is one line: "Saved three missions: …"
      const s=logSay(l),g=out[out.length-1];
      if(s.each&&g&&g.each===s.each&&g.day===day&&g.last-l.created_at<600){g.rows.push(l);g.last=l.created_at;g.id=l.id;return}
      return out.push({at:l.created_at,id:l.id,last:l.created_at,day,each:s.each,rows:[l]});
    }
    const g=open[who];
    if(g&&g.day===day&&g.last-l.created_at<600){g.rows.push(l);g.last=l.created_at;g.id=l.id}
    else out.push(open[who]={at:l.created_at,id:l.id,last:l.created_at,day,who,rows:[l]});
  });
  return out;
}
function logWho(p){
  const i=String(p||'').indexOf(':'),k=i<0?p:p.slice(0,i),id=i<0?'':p.slice(i+1);
  if(k==='user')return agentName();
  if(k==='subagent')return id;
  if(k==='flow')return 'The mission \u201c'+id.replace(/-/g,' ')+'\u201d';
  if(k==='app'){const a=(USERAPPS||[]).find(x=>x.id===id);return a?a.name:'An app'}
  return typeof permPrincipalLabel==='function'?permPrincipalLabel(k,id):p;
}
function logName(v){v=String(v||'').trim();if(/^https?:/i.test(v)){try{return new URL(v).hostname.replace(/^www\./,'')}catch(e){}}return v.replace(/^file:\/\//,'').replace(/\/+$/,'').split('/').pop().slice(0,60)}
/* one tool, done n times, in words. `inf` says it as something to do */
function logDid(tool,rows,inf){
  const n=rows.length,t=LOG_DID[tool];
  if(!t){
    const mcp=tool.match(/^mcp_([^_]+)_(.+)$/),what=mcp?mcp[1]+(n>1?'':' to '+mcp[2].replace(/_/g,' ')):tool.replace(/_/g,' ');
    return (inf?'use ':'used ')+what+(n>1?' '+(n===2?'twice':kSpell(n)+' times'):'');
  }
  const a=(logMeta(rows[0]).args||{}),name=n===1&&t[4]&&logName(a[t[4]]),verb=t[inf?0:1];
  if(name)return tool==='delegate'||tool==='department_task'?verb+' work to '+name:verb+' '+name;
  return n>1&&t[3]?(tool==='list_dir'?verb+' in ':verb+' ')+kSpell(n)+' '+t[3]:verb+' '+t[2];
}
function logJoin(a){return a.length<2?a.join(''):a.slice(0,-1).join(', ')+' and '+a[a.length-1]}
/* a stretch of work as one sentence: what was done most first, never more than four things named */
function logWork(rows){
  const steps=rows.filter(l=>l.kind==='tool'),by=new Map(),asks=rows.filter(l=>l.kind==='policy');
  steps.forEach(l=>{const t=logTool(l),m=t.match(/^mcp_([^_]+)_/),k=m?'mcp '+m[1]:t;if(!by.has(k))by.set(k,{t,rows:[]});by.get(k).rows.push(l)});
  const parts=[...by.values()].sort((a,b)=>b.rows.length-a.rows.length),said=parts.slice(0,parts.length>4?3:4).map(p=>logDid(p.t,p.rows)),left=parts.slice(said.length).reduce((n,p)=>n+p.rows.length,0);
  if(left)said.push('did '+kSpell(left)+' more '+(left===1?'thing':'things'));
  const no=asks.filter(l=>logMeta(l).effect==='deny').length,q=asks.length-no;
  if(!said.length&&asks.length===1)return logAsk(asks[0]);
  if(q)said.push('asked you '+(q===1?'once':q===2?'twice':kSpell(q)+' times'));
  if(no)said.push('was told no '+(no===1?'once':no===2?'twice':kSpell(no)+' times'));
  const bad=steps.filter(l=>logMeta(l).ok===false).length;
  return logWho(logMeta(rows[0]).principal)+' '+logJoin(said)+'.'+(bad?bad===steps.length?steps.length===1?' It didn\u2019t work.':' None of it worked.':' '+kSpell(bad).replace(/^./,c=>c.toUpperCase())+' of those didn\u2019t work.':'');
}
function logAsk(l){
  const m=logMeta(l),tool=String(m.tool||''),known=LOG_DID[tool]||/^mcp_/.test(tool)||m.action==='tool.use';
  const what=known?logDid(tool,[{_m:{args:{}}}],true):typeof pmSay==='function'?pmSay({action:m.action,resource:m.resource,effect:'allow'}).replace(/^may /,''):tool;
  return m.effect==='deny'?logWho(m.principal)+' wasn\u2019t allowed to '+what+'.':logWho(m.principal)+' asked before it could '+what+(m.approved===true?', and the answer was yes.':m.approved===false?', and the answer was no.':'.');
}
/* one row by itself: {text, icon, tint, face, chat} */
function logSay(l){
  const m=logMeta(l),raw=String(l.message||'').replace(/AgentOS/g,'Bento').trim(),up=s=>s.replace(/^./,c=>c.toUpperCase());
  const key=String(m.principal||''),face=avatarKeyOf(key);
  if(l.kind==='tool'||(l.kind==='policy'&&m.principal&&m.effect))return {text:logWork([l]),face,icon:key.startsWith('app:')?'grid':'k_flag'};
  if(l.kind==='turn'){
    const step=raw.match(/^Bento started its own step: ([\s\S]*)/),plain=/ wasn't available|not carried on|carried on after|isn't available right now/.test(raw)||!m.conversation_id;
    if(step)return {text:agentName()+' started on its own: '+step[1],face:'@agent'};
    return plain?{text:up(raw),face:'@agent'}:{text:(m.origin&&m.origin!=='user'?'Asked by itself: ':'You asked: ')+'\u201c'+raw.replace(/\s+/g,' ')+(raw.length>=179?'\u2026':'')+'\u201d',face:'@me',chat:m.conversation_id};
  }
  if(l.kind==='mcp'&&m.args){const s=raw.split('/');return {text:'Used '+s[0]+' to '+(s[1]||'').replace(/_/g,' ')+(m.ok===false?'. It didn\u2019t work.':'.'),icon:'k_puzzle',tint:'#0284c7'}}
  const look={error:['k_alert','var(--err)'],page:['k_alert','var(--err)'],telegram:['send','#0284c7'],whatsapp:['message','#16a34a'],mcp:['k_puzzle','#0284c7'],memory:['k_book','#6d5bd0'],task:['clock','#d97706'],device:['k_phone','#0f766e'],provision:['k_phone','#0f766e'],
    browser:['globe','#0284c7'],policy:['shield','#64748b'],security:['shield','#64748b'],vault:['lock','#64748b'],fabric:['k_flag','#d97706'],screen:['k_layout','#64748b'],team:['team','#6d5bd0'],test:['check','#16a34a']}[l.kind]||['zap','#64748b'];
  let t=raw.replace(/^([^:]{4,40}): (?=\1\b)/,''),x,each='',one='';   // a title said again by the sentence after it
const q=s=>'\u201c'+String(s).replace(/-/g,' ')+'\u201d';
  if((x=raw.match(/^flow '([^']+)' saved: (\d+) grants? added/))){t='Saved the mission '+q(x[1])+(+x[2]?', with '+kCount(+x[2],'permission','permissions'):'');each='Saved # missions: ';one=x[1].replace(/-/g,' ')}
  else if((x=raw.match(/^flow '([^']+)' (enabled|disabled)\b/)))t='Switched '+(x[2]==='enabled'?'on':'off')+' the mission '+q(x[1]);
  else if(raw==='soul updated via UI')t='You changed the soul';
  else if((x=raw.match(/^made ([^,]+\.\w+)/))){t='Made '+x[1];each='Made # files: ';one=x[1]}
  else if((x=raw.match(/^flow '([^']+)': delivery to (\w+) failed: ([\s\S]*)/)))t='The mission '+q(x[1])+' couldn\u2019t send its result to '+x[2].replace(/^(telegram|whatsapp)$/,s=>s==='telegram'?'Telegram':'WhatsApp')+': '+x[3].slice(0,140);
  else if((x=raw.match(/^flow '([^']+)': ([\s\S]*)/)))t='The mission '+q(x[1])+' had a problem: '+x[2].slice(0,160);
  else if((x=raw.match(/^task \w+ names flow '([^']+)', which is gone or disabled/)))t='A schedule had nothing to start: the mission '+q(x[1])+' is gone or switched off';
  else if((x=raw.match(/^(\w+) '([^']+)' was quarantined: ([\s\S]*)/)))t='Stopped '+q(x[2])+' and is holding it: '+x[3].slice(0,140);
  else if(l.kind==='error'&&LOG_BROKE.some(([r,s])=>r.test(raw)&&(x=s)))t=x;
  else if((x=raw.match(/^mission '([^']+)' created from/)))t='Set up the mission \u201c'+x[1].replace(/-/g,' ')+'\u201d';
  else if((x=raw.match(/^flows: seeded the built-in '([^']+)'/)))t='Added the built-in mission \u201c'+x[1].replace(/-/g,' ')+'\u201d, switched off';
  else if((x=raw.match(/^fabric: seeded built-in subagents \(([^)]*)\)/)))t='Added the first agents: '+x[1];
  else if(/^permissions framework: manifests drafted/.test(raw))t='Wrote down what each of your apps may do';
  else if((x=raw.match(/^auto-extracted: (.*)/))){let n=0,f=0;x[1].split(',').forEach(p=>{const q=p.trim().split(' ');if(/fact/.test(q[1]))f+=+q[0];else n+=+q[0]});
    t='Learned '+[n?kCount(n,'thing','things'):'',f?kCount(f,'connection','connections'):''].filter(Boolean).join(' and ')+' from a chat'}
  else if((x=raw.match(/^filled the graph from memory: (\d+) facts from (\d+)/)))t='Found '+kCount(+x[1],'connection','connections')+' in what it remembers';
  else if((x=raw.match(/^MCP '([^']+)' connected \((\d+) tools?\)/)))t='Connected to '+x[1]+', which can do '+kCount(+x[2],'thing','things');
  else if((x=raw.match(/^profile: (\w+)/)))t='Running at the \u201c'+x[1]+'\u201d setting for this computer';
  else if((x=raw.match(/^\u2192 (?:sent: )?([\s\S]*)/)))t='Sent: '+x[1];
  else if((x=raw.match(/^\u2190 ([^(]+?)(?: \([^)]*\))?: ([\s\S]*)/)))t=x[1]+' wrote: '+x[2];
  else if(l.kind==='error'||l.kind==='page')t=raw.split(/:\s*(?=\w*(?:Error|Exception|Timeout|Refused)\b)/)[0].slice(0,200);
  else t=raw.split(/ \u2014 /)[0].replace(/^(\w+): (?=[a-z])/,'$1: ');
  t=up(t.trim());if(!/[.!?\u2026]\u201d?$/.test(t))t+='.';
  return {text:t,each,one,icon:look[0],tint:look[1],chat:m.conversation_id};
}
function logRow(w,r){
  const one=r.rows[0],many=r.rows.length>1,first=many&&r.each&&logSay(one),s=first?{...first,text:r.each.replace('#',kSpell(r.rows.length))+logJoin([...new Set(r.rows.map(l=>logSay(l).one))].slice(0,6))+(r.rows.length>6?' and more':'')+'.'}:many?{text:logWork(r.rows),face:avatarKeyOf(logMeta(one).principal),icon:'grid',chat:(r.rows.find(l=>l.conversation_id)||{}).conversation_id}:logSay(one),id=r.id;
  const chat=(one.conversation_id||s.chat);
  return {when:logClock(r.at),text:s.text.replace(/^./,c=>c.toUpperCase()),lead:s.face&&!AVATARS.off?kFace(avatarSrc(s.face)):kMark(s.icon||'zap',s.tint||'#64748b','sm'),
    open:w.logOpen.has(id),onOpen:o=>{if(o)w.logOpen.add(id);else w.logOpen.delete(id)},more:()=>logUnder(r.rows,chat)};
}
/* what is under a line: the steps one by one, the door back to the chat, and the rows as they were written */
function logUnder(rows,chat){
  const steps=rows.length>1?rows.map(l=>{const m=logMeta(l),a=m.args||{},t=LOG_DID[logTool(l)],on=t&&t[4]&&a[t[4]]||a.query||a.command||'';
    return new Date(l.created_at*1000).toLocaleTimeString()+'  '+(!logMeta(l).principal?logSay(l).text:l.kind==='policy'?logAsk(l):logDid(logTool(l),[l]).replace(/^./,c=>c.toUpperCase())+(m.ok===false?', which didn\u2019t work':''))+(on&&l.kind==='tool'&&String(on).length<140&&!logDid(logTool(l),[l]).includes(on)?' ('+on+')':'')}):[];
  const said=rows.length===1&&rows[0].message?rows[0].message:'',why=rows.length===1&&logMeta(rows[0]).reason;
  const f=kFold('As it was written',{});
  f.ontoggle=()=>{if(f.open&&!f.fill){f.fill=1;f.lastChild.append(kCode(rows.slice(0,60).map(l=>new Date(l.created_at*1000).toLocaleString()+'  '+l.kind+(l.where?'  '+l.where:'')+'\n'+l.message+(Object.keys(logMeta(l)).length?'\n'+JSON.stringify(logMeta(l),null,2):'')).join('\n\n')))}};
  return [...steps,said&&said.length>12?kWords(said,true):null,why||null,chat?kBar({},kBtn('Open the chat',()=>{openApp('chat');setTimeout(()=>openConv(chat),200)},{size:'sm'})):null,f].filter(Boolean);
}
