/* Oversight, Connections: what the programs Bento started connect to (agentos/netwatch.py).
   Each row is one place a program went: who, where, and what the watcher did. A program that
   asks (code an agent ran, an MCP program, an agent's terminal) can be given a rule here, for
   one address, its confirmed domain, or anywhere. "Ask AI what it means" explains; it never
   decides, and the answer is drawn with text nodes because it is a model's words. */
var NW_STATE={asking:['warn','Waiting for you'],allowed:['ok','Allowed'],blocked:['err','Ended'],
  unapproved:['warn','Nobody allowed it'],shown:['','Shown, not paused'],gone:['','Closed before an answer']};
var NW={ex:{}};

function nwPort(p,proto){
  const k={443:'HTTPS',80:'plain HTTP',22:'SSH',53:'name lookups',25:'mail',587:'mail',465:'mail',993:'mail',
    5432:'PostgreSQL',3306:'MySQL',6379:'Redis',27017:'MongoDB',9418:'Git',21:'FTP',123:'time'}[p|0];
  return 'port '+(p|0)+(k?' ('+k+(proto==='udp'?', UDP':'')+')':proto==='udp'?' (UDP)':'');
}

/* the button both the approval card and a row use: a root of its own, because the card isn't on the kit */
function netExplainButton(id){
  const out=kStack(),b=kBtn('Ask AI what it means',async e=>{e.stopPropagation();await netExplain(id,out,b)},{size:'sm'});
  if(NW.ex[id])netExplainShow(out,NW.ex[id]);
  return kInline(kBar({},b),out);
}
async function netExplain(id,out,b){
  b.disabled=true;b.textContent='Asking…';
  try{
    NW.ex[id]=await apiJSON('/api/oversight/connections/explain',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id})});
    netExplainShow(out,NW.ex[id]);b.textContent='Ask again';
  }catch(e){out.replaceChildren(kNote(e.message||String(e),'err'));b.textContent='Ask AI what it means'}
  finally{b.disabled=false}
}
function netExplainShow(out,r){
  out.replaceChildren(kNote(r.text||'No answer came back.'),kText((r.who?r.who+'’s reading. ':'The AI’s reading. ')+'It explains, and decides nothing.'));
}

function ovConnections(d){
  const v=d.connections||{},rows=v.connections||[],can=d.can_machine||d.machine,places=new Set(rows.map(c=>c.name||c.ip)).size,bad=rows.filter(c=>c.state==='blocked'||c.state==='unapproved').length;
  return [kHead({title:v.waiting?kCount(v.waiting|0,'connection is','connections are')+' waiting for you.':v.watching===false||v.mode==='off'?'Connections aren’t watched now.':rows.length?'Programs here connected to '+kCount(places,'place','places')+(bad?', '+bad+' not allowed.':'.'):'No program has connected anywhere.',
      sub:v.waiting?'The program is paused until you answer the card.':'Code your agents run, tool servers and an agent’s terminal.'}),
    kSec({title:'When a program connects somewhere new'},kCard({body:v.watching===false?'The watcher runs with bento serve. This server was started another way, so nothing is watched here.':v.words||''},
      can?kSeg((v.modes||[]).map(m=>({value:m.id,label:{ask:'Ask me',watch:'Watch only',off:'Off'}[m.id]||m.id})),v.mode,nwMode):kText('An admin chooses this for the machine. It’s set to '+({ask:'ask first',watch:'watch only',off:'off'}[v.mode]||v.mode||'ask first')+'.'),
      kFold('What it can and can’t see',{},kText('It asks about '+(v.asks||[]).join(', ').toLowerCase()+'. Agent apps and the shared browser are only shown: their own tools are fenced, and the browser is decided site by site. Bento’s own connections, such as your AI provider, are checked when they are made.'),kText(v.limits||'')))),
    rows.length?kSec({title:'Where they went',sub:'Press one to allow it, refuse it, or ask what it is.'},kList(rows.map(nwRow))):null,
    ...(v.counted||[]).map(c=>kText(c.words+': '+ovN(c.n,'connection')+', decided site by site.'))];
}
function nwRow(c){
  const [tone,word]=NW_STATE[c.state]||['','Seen'];
  const r=kRow({title:c.name||c.ip,sub:[c.who,nwPort(c.port,c.proto),c.where].filter(Boolean).join(', ')+'. '+(c.open?'Open now':'Closed')+', first '+ovAgo(c.first)+(c.times>1?', '+(c.times|0)+' times':'')+'.'+(c.state==='shown'?' '+nwShownWhy(c):''),
    meta:[kChip(word,tone)],on:()=>nwMore(c)});
  r.dataset.conn=c.id;return r;
}
/* Why a row was only shown. Asked over a CLI's web lookup that read "Ask me" on this tab while
   nothing asked: an agent app's own tools are fenced by its own rules, so its connections are
   listed here and never paused. */
function nwShownWhy(c){
  return c.kind==='cli'?'An agent app connected on its own. Its connections are listed here, not paused.'
    :c.kind==='person'?'Your own terminal. Bento lists it and never pauses it.'
    :'Listed here, not paused.';
}
function nwMore(c){
  const scopes=(c.scopes||[]).map(s=>({value:s.id,label:s.label}));let scope=(scopes[0]||{}).value||'address';
  const rule=effect=>async()=>{if(await ovDo('nw-rule',async()=>{await ovApi('/api/oversight/connections/rule','POST',{id:c.id,scope,effect});
    toast(effect==='deny'?'Refused from now on. You can take it back in Permissions → Rules.':'Allowed from now on. You can take it back in Permissions → Rules.',{kind:'ok'})}))sh.close()};
  const sh=kSheet({title:c.name||c.ip,sub:[c.name&&c.name!==c.ip?c.ip:'',nwPort(c.port,c.proto)].filter(Boolean).join(', '),
      actions:scopes.length?[kBtn('Refuse',rule('deny'),{kind:'danger'}),kBtn('Allow',rule('allow'),{kind:'primary'})]:[]},
    kText((c.who||'A program')+' connected here'+(c.where?', '+c.where:'')+'.'+(c.state==='shown'?' '+nwShownWhy(c):'')),
    scopes.length?kField('From now on, for '+(c.for||'it'),kSelect(scopes,scope,v=>{scope=v})):null,
    netExplainButton(c.id),
    kFold('The program',{},kCode((c.program||'')+(c.comm?'\nprocess '+c.comm:'')+(c.pid?'\npid '+(c.pid|0):'')+(c.rule?'\nrule '+c.rule:''))));
}
function nwMode(mode){
  return ovDo('nw-mode',async()=>{
    const r=await ovApi('/api/oversight/connections/mode','PUT',{mode});
    if(OVERSIGHT.d)OVERSIGHT.d.connections=r;
    toast({ask:'Bento will pause a program and ask you when it connects somewhere new.',watch:'New connections will be written down and flagged, and nothing is paused.',off:'Connections are not watched now.'}[mode]||'Saved',{kind:mode==='off'?'warn':'ok'})});
}
