/* ================= Permissions: the pages, on the kit =================
   Somebody comes here to ask two things: what may my agents do, and what did they do? So the first page
   answers both in words, from the same records the gate reads: how much they ask, what waits for you, what you
   said yes to (each one tap from being taken back), what was asked or refused lately, and who has rules.
   Everything else is a tab. What only a few people need (how a request is decided, word patterns) is still
   here, and is not what the page opens on.

   Every name, path and reason here may be a stranger's words (an app's publisher, a page, a linked team), so
   all of it is drawn with the kit's text nodes. State and buttons: 20-permissions.js.
   GUI and SUI: this. Phone: one column. TUI: `bento grants`, `bento audit`. */
var PERM_TABS=[['home','Overview'],['rules','Rules'],['review','Apps'],['quarantine','Quarantine'],['ledger','What happened'],['flow','How it’s decided']];
/* four ways to read the rules, and the page that writes one, all under the Rules tab */
var PERM_RULES=[['map','By name'],['approvals','What you said yes to'],['grants','Every rule'],['rules','Word patterns']];
/* every name a door may ask for (permGo, APP_FOLD, places), and what draws it */
var PERM_VIEWS={home:()=>permHome(),map:()=>permMap(),approvals:()=>permApprovals(),grants:()=>permGrantsView(),rules:()=>permPatterns(),attach:()=>permAttachView(),
  review:()=>permReview(),quarantine:()=>permQuarantine(),ledger:()=>audView(),flow:()=>permFlow()};

function permBox(sel){const w=typeof winsOf==='function'?winsOf('permissions')[0]:null,b=w&&w.el.querySelector('.wbody');return b?(sel?b.querySelector(sel):b):null}
function permTab(t){PERM.tab=t;refreshApp('permissions')}
/* the tab row says which of its six a view belongs to */
function permTabOf(t){return ['map','approvals','grants','rules','attach'].includes(t)?'rules':t}

async function renderPermissions(body,w){
  PERM.w=w||PERM.w;
  if(!PERM_VIEWS[PERM.tab])PERM.tab='home';
  if(!body.querySelector('[data-perm]'))body.replaceChildren(kRoot(kPage({},kText('Reading what your agents may do…'))));
  const day=Math.floor(Date.now()/1000-864e2),get=(u,d)=>apiJSON(u).catch(()=>d);
  const [g,o,a,ap,q,sum,ask,deny]=await Promise.all([get('/api/grants'+(PERM.showRevoked?'?all=1':''),null),get('/api/policy/options',null),get('/api/apps',null),get('/api/approvals',null),
    get('/api/quarantine?history=1',null),get('/api/audit/summary?since='+day,null),get('/api/audit?effect=ask&limit=40',{entries:[]}),get('/api/audit?effect=deny&limit=40',{entries:[]}),loadConfig()]);
  PERM.failed=!g;
  if(g)PERM.grants=g.grants||[];if(o)PERM.opts=o;if(a)PERM.apps=a.apps||[];
  PERM.appr=ap||{remembered:[],asked:[]};PERM.held=(q&&q.held)||[];PERM.qhistory=((q&&q.history)||[]).filter(r=>r.released_at);PERM.sum=sum;
  PERM.lately=[...(ask.entries||[]),...(deny.entries||[])].filter(r=>!String(r.action||'').startsWith('grant.')).sort((x,y)=>(y.ts||0)-(x.ts||0));
  if(PERM.tab==='ledger')await audLoad();
  if(PERM.tab==='flow')await pfLoad();
  permPaint();
  // what happened grows while you read it: look again every ten seconds, and draw only when there is more
  if(PERM.w)winTick(PERM.w,audTick,10000,{key:'audit',now:false});
}
function permBody(){permPaint()}
function permPaint(){
  const body=permBox();if(!body)return;
  if(PERM.qTab!==PERM.tab){PERM.q='';PERM.qTab=PERM.tab}        // what you searched for on one page isn't what you want on the next
  const old=body.querySelector('[data-perm]'),same=old&&old.dataset.perm===PERM.tab,keep=same?kKeep(body):null,top=same?old.scrollTop:0;
  const wait=PERM.apps.filter(a=>(a.manifest_status||'none')==='proposed').length,n={review:wait,quarantine:PERM.held.length};
  const tabs=kTabs(PERM_TABS.map(([id,label])=>({id,label,n:n[id]||null})),permTabOf(PERM.tab),t=>permTab(t==='rules'?'map':t));
  let kids;
  if(PERM.failed&&!PERM.grants.length)kids=[kEmpty({icon:'shield',title:'The rules couldn’t be read',body:'Bento didn’t answer.',action:kBtn('Try again',()=>refreshApp('permissions'))})];
  else kids=PERM_VIEWS[PERM.tab]();
  const r=kRoot(kPage({},tabs,kids));r.dataset.perm=PERM.tab;
  body.replaceChildren(r);r.scrollTop=top;if(keep)keep(body);
}
/* the four ways to read the rules, and the door to writing one */
function permRulesBar(){
  return kBar({},kSeg(PERM_RULES.map(([value,label])=>({value,label})),PERM.tab,permTab),kBtn('Add a rule',()=>permTab('attach'),{icon:'plus'}));
}
function permFind(placeholder){return kSearch(placeholder,PERM.q,v=>{PERM.q=v;clearTimeout(PERM._t);PERM._t=setTimeout(permPaint,160)})}
function permHit(...words){const q=PERM.q.trim().toLowerCase();return !q||words.some(x=>String(x||'').toLowerCase().includes(q))}

/* ---- the first page ---- */
var PERM_MODE={paranoid:['Your agents ask before changing anything.','They read on their own. Everything else waits for your yes.'],
  balanced:['Your agents ask before anything risky.','They read and do small things on their own. A command, a message or a payment waits for your yes.'],
  full:['Your agents get on with it.','They ask only when a step has to be yours, like after reading a page from outside.']};
function permHome(){
  const paused=typeof OVERSIGHT!=='undefined'&&OVERSIGHT.paused,m=PERM_MODE[(cfg&&cfg.autonomy)||'balanced']||PERM_MODE.balanced;
  const e=(PERM.sum&&PERM.sum.effects)||{},all=permPrincipals(),out=[];
  const day=(e.allow||0)+(e.ask||0)+(e.deny||0),did=day?'In the last day they went ahead '+kCount(e.allow||0,'time','times')+', asked you '+(e.ask?kCount(e.ask,'time','times'):'nothing')+' and '+(e.deny?'were refused '+kCount(e.deny,'time','times'):'nothing was refused')+'.':'They did nothing in the last day.';
  out.push(kHead({title:paused?'Every agent is paused.':m[0],sub:paused?'Nothing runs until somebody resumes them.':m[1],
    actions:[paused?kBtn('Resume them',()=>ovResume(),{kind:'primary'}):kBtn('Change how much they ask',()=>placeSettings('permissions')())]}));
  // what only you can settle
  const wait=PERM.apps.filter(a=>(a.manifest_status||'none')==='proposed'),full=all.filter(p=>p.kind!=='user'&&p.grants.some(g=>g.action==='*'&&(g.resource||'*')==='*'&&g.effect!=='deny'));
  const asks=PERM.held.slice(0,3).map(q=>kAsk({title:permHeldTitle(q),sub:permHeldWhy(q)},[kBtn('Decide',()=>permTab('quarantine'))]));
  if(wait.length)asks.push(kAsk({title:wait.length===1?wait[0].name+' is waiting for your yes.':wait.length+' apps are waiting for your yes.',sub:wait.length===1?'It has said what it needs.':wait.slice(0,4).map(a=>a.name).join(', ')+(wait.length>4?' and '+(wait.length-4)+' more':'')+' have said what they need.'},
    [kBtn(wait.length===1?'Read it':'Read them',()=>wait.length===1?reviewManifest(wait[0].id):permTab('review'))]));
  if(full.length)asks.push(kAsk({title:full.map(p=>pmWhoLabel(p)).join(', ')+' can do anything.',sub:'A rule gives full access to everything here.'},[kBtn('See the rule',()=>{PERM.sel='who:'+full[0].kind+':'+full[0].id;permTab('map')})]));
  if(asks.length)out.push(kStack(asks));
  // what you said yes to
  const yes=(PERM.appr.remembered||[]).filter(g=>!g.expired&&g.effect!=='deny'),L=5;
  out.push(kSec({title:yes.length?'You said yes to '+(yes.length===1?'one thing':yes.length+' things'):'You haven’t said yes to anything for good',
      sub:yes.length?'They do '+(yes.length===1?'it':'these')+' without asking you again. Take one back and they ask.':'When a card asks you something, pick Remember and it’s listed here, to take back whenever you like.',
      actions:yes.length>L?[kBtn('All '+yes.length,()=>permTab('approvals'),{size:'sm'})]:null},
    yes.length?kList(yes.slice(0,L).map(g=>pmRuleRow(g,true,true))):null));
  // what was asked and refused
  const late=permLately();
  out.push(kSec({title:'Asked and refused lately',sub:did,actions:[kBtn('Everything that happened',()=>permTab('ledger'),{size:'sm'})]},
    late.length?kList(late.slice(0,7).map(permLateRow)):kText('Nothing had to be asked, and nothing was refused.')));
  // who has rules, most to say first
  const only=p=>p.grants.every(g=>g.action==='agent.message'),who=all.filter(p=>p.grants.length&&!only(p)),talk=all.filter(p=>p.grants.length&&only(p)),none=all.filter(p=>!p.grants.length);
  const rank={user:0,app:1,flow:2};who.sort((a,b)=>(rank[a.kind]??3)-(rank[b.kind]??3)||b.grants.length-a.grants.length);
  if(who.length)out.push(kSec({title:'Who has rules of their own',sub:[talk.length?kCount(talk.length,'specialist may','specialists may')+' only ask a colleague':'',none.length?kCount(none.length,'other has','others have')+' no rules, so '+(none.length===1?'it asks':'they ask')+' you':''].filter(Boolean).join('. ')+(talk.length||none.length?'.':''),
      actions:[kBtn('All of them',()=>permTab('map'),{size:'sm'})]},
    kGrid(300,who.slice(0,6).map(permWhoCard))));
  return out;
}
function permWhoCard(p){
  const yes=p.grants.filter(g=>g.effect!=='deny'&&g.action!=='agent.message'),no=p.grants.filter(g=>g.effect==='deny'),say=(gs,n)=>{const x=[...new Set(gs.map(pmDoes))];return x.slice(0,n).join(', ')+(x.length>n?' and '+(x.length-n)+' more':'')};
  return kCard({mark:pmFace(p.kind,p.id,1),title:pmWhoLabel(p),sub:PM_KIND[p.kind]||p.kind,body:[yes.length?'May '+say(yes,3)+'.':'',no.length?'May not '+say(no,2)+'.':''].filter(Boolean).join(' '),
    on:()=>{PERM.sel='who:'+p.kind+':'+p.id;permTab('map')}});
}
/* the same thing asked five times is one line that says so */
function permLately(){
  const seen=new Map();
  PERM.lately.forEach(r=>{const k=[r.effect,r.principal_kind,r.principal_id,r.action,r.resource].join('|');const o=seen.get(k);if(o)o.n++;else seen.set(k,{r,n:1})});
  return [...seen.values()];
}
function permLateRow({r,n}){
  const [word,tone]=permEnded(r),chat=r.said&&r.said.chat,why=(r.said&&r.said.reason)||r.reason||'';
  return kRow({lead:pmFace(r.principal_kind,String(r.principal_id||'').replace(/-master$/,'')),title:pmWho(r.principal_kind,r.principal_id)+' wanted to '+pmDoes(r),
    sub:[why.length>150?why.slice(0,150).replace(/\s+\S*$/,'')+'…':why,pmWhen(r.ts||0)+(n>1?', '+n+' times':'')+(chat?', in '+chat.title:'')].filter(Boolean).join(' · '),
    meta:[kChip(word,tone)],on:()=>audPath(r)});
}
/* how a question or a refusal ended, in the words of whoever was asked */
function permEnded(r){
  if(r.effect==='deny')return ['Refused','err'];
  if(r.effect==='allow')return r.outcome==='error'?['Tried, and failed','warn']:['Went ahead','ok'];
  const o=String(r.outcome||'');
  return o==='ok'?['You said yes','ok']:o==='error'?['You said yes, it failed','warn']:o==='parked'?['Waiting in your Brief','warn']:o?['Didn’t happen','']:Date.now()/1000-(r.ts||0)<3600?['Waiting for you','warn']:['No answer',''];
}

/* ---- what you said yes to ---- */
function permApprovals(){
  const a=PERM.appr,rem=(a.remembered||[]).filter(g=>permHit(pmLine(g),g.action,g.resource,g.note,pmWho(g.principal_kind,g.principal_id)));
  const live=rem.filter(g=>!g.expired),gone=rem.filter(g=>g.expired),n=(a.remembered||[]).filter(g=>!g.expired).length,ask=permLately().filter(x=>x.r.effect==='ask'&&permHit(pmDoes(x.r),x.r.resource,x.r.reason,pmWho(x.r.principal_kind,x.r.principal_id)));
  return [kHead({title:n?'You said yes to '+(n===1?'one thing.':n+' things.'):'Nothing is remembered yet.',sub:n?'From a card here or on your phone. They do these without asking again.':'When a card asks you something and you pick Remember, it’s listed here.'}),permRulesBar(),
    n>6||PERM.q?permFind('Find one of them'):null,
    live.length?kList(live.map(g=>pmRuleRow(g,true,true))):n?kText('Nothing matches that.'):null,
    gone.length?kFold('Ended ('+gone.length+')',{},kList(gone.map(g=>pmRuleRow(g,true)))):null,
    ask.length?kSec({title:'What they asked you'},kList(ask.slice(0,30).map(permLateRow))):null];
}

/* ---- every rule, by who it's for ---- */
var PERM_SRC=[['all','From anywhere'],['remembered','Said yes on a card'],['user','Written by you'],['definition','From a mission'],['matrix','Who may ask whom'],['manifest','Approved with an app'],['other','Anything else']];
function permSrcKey(g){const ref=String(g.source_ref||'');
  if(ref.startsWith('conv:')||ref==='card'||g.source==='remembered'||/^allowed (for|until)/.test(g.note||''))return 'remembered';
  return ['user','definition','matrix','manifest'].includes(g.source||'user')?(g.source||'user'):'other'}
function permGrantsView(){
  const f=PERM.gf=PERM.gf||{eff:'all',src:'all'},q=PERM.q.trim();
  const dead=PERM.showRevoked?PERM.grants.filter(g=>g.revoked_at):[],counts={all:0};
  const ps=permPrincipals();ps.forEach(p=>p.grants.forEach(g=>{counts.all++;const k=permSrcKey(g);counts[k]=(counts[k]||0)+1}));
  if(!counts[f.src])f.src='all';
  const keep=(g,p)=>(f.eff==='all'||(f.eff==='deny')===(g.effect==='deny'))&&(f.src==='all'||permSrcKey(g)===f.src)&&permHit(pmLine(g),g.action,g.resource,g.note,pmFrom(g),pmWhoLabel(p));
  const groups=ps.map(p=>({p,gs:[...p.grants,...dead.filter(g=>g.principal_kind===p.kind&&(g.principal_id||'')===(p.id||''))].filter(g=>keep(g,p))})).filter(x=>x.gs.length);
  const total=groups.reduce((n,x)=>n+x.gs.length,0),narrow=q||f.src!=='all'||f.eff!=='all';
  return [kHead({title:counts.all?kCount(counts.all,'rule','rules')+' in all.':'No rules yet.',sub:'Press one to change it, limit where it counts, or take it back.'}),permRulesBar(),
    kCard({sunk:true},kBar({},permFind('Find a rule, an agent or an app'),kSeg([{value:'all',label:'All'},{value:'allow',label:'May'},{value:'deny',label:'May not'}],f.eff,v=>{f.eff=v;permPaint()}),
      kSelect(PERM_SRC.filter(([k])=>k==='all'||counts[k]).map(([value,l])=>({value,label:l+' ('+(counts[value]||0)+')'})),f.src,v=>{f.src=v;permPaint()}),
      kCheck('Show what I took back',PERM.showRevoked,on=>{PERM.showRevoked=on;refreshApp('permissions')}))),
    groups.length?null:kText('Nothing matches that.'),
    groups.map(({p,gs},i)=>{const list=kList(gs.slice(0,60).map(g=>pmRuleRow(g))),label=pmWhoLabel(p)+', '+(PM_KIND[p.kind]||p.kind).toLowerCase()+': '+kCount(gs.length,'rule','rules');
      return kFold(label,{open:!!narrow&&total<80||i===0||groups.length<4},list,gs.length>60?kText('And '+(gs.length-60)+' more. Search to find one.'):null)})];
}

/* ---- apps: what each one asked for ---- */
function permReview(){
  const apps=PERM.apps.filter(a=>permHit(a.name,a.description)),st=a=>a.manifest_status||'none';
  const live=a=>PERM.grants.filter(g=>!g.revoked_at&&g.principal_kind==='app'&&g.principal_id===a.id);
  const has=a=>{const gs=live(a),x=[...new Set(gs.map(pmDoes))];return gs.some(g=>g.action==='*'&&g.effect!=='deny')?'May do anything. This is an old full access rule.':x.length?'May '+x.slice(0,3).join(', ')+(x.length>3?' and '+(x.length-3)+' more':'')+'.':''};
  const wants=a=>{let m={};try{m=JSON.parse(a.manifest||'{}')}catch(e){}const x=[...new Set((m.permissions||[]).map(p=>pmDoes({action:p.action,resource:p.resource})))];
    return x.length?'Asks to '+x.slice(0,3).join(', ')+(x.length>3?' and '+(x.length-3)+' more':'')+'.':m.database?'Asks for a database of its own.':''};
  const more=a=>{let sh;const go=fn=>()=>{sh.close();fn()},gs=live(a);
    sh=kSheet({title:a.name,sub:a.description||''},kText(has(a)||(st(a)==='proposed'?wants(a)+' You haven’t answered yet.':'It has no rules, so it asks you first for nearly everything.')),
      kText('Reading it again looks through the app and drafts what it needs. Nothing is allowed until you say so.'),
      kBar({},gs.length?kBtn('Its rules',go(()=>{PERM.sel='who:app:'+a.id;permTab('map')})):null,kBtn('Read it again',go(()=>permRescan(a.id))),kBtn('Export it',null,{href:'/api/apps/'+encodeURIComponent(a.id)+'/export',icon:'download'})))};
  const row=a=>kRow({lead:kAppMark(a.icon,a.name,a.id),title:a.name,sub:st(a)==='proposed'?wants(a)||'Asks for nothing special.':has(a)||a.description||'It asks you first for nearly everything.',
    meta:[st(a)==='proposed'?kBtn('Answer it',()=>reviewManifest(a.id),{size:'sm'}):live(a).length?kBtn('Its rules',()=>{PERM.sel='who:app:'+a.id;permTab('map')},{size:'sm'}):kBtn('Work out what it needs',()=>permRescan(a.id),{size:'sm'}),
      kBtn('More',()=>more(a),{size:'sm',kind:'quiet'})]});
  const wait=apps.filter(a=>st(a)==='proposed'),ok=apps.filter(a=>st(a)==='approved'),none=apps.filter(a=>!['proposed','approved'].includes(st(a))),n=PERM.apps.filter(a=>st(a)==='proposed').length;
  if(!PERM.apps.length)return [kEmpty({icon:'grid',title:'No apps yet',body:'An app you build or add shows up here with what it asks for.',action:kBtn('Open the Store',()=>openApp('store'))})];
  return [kHead({title:n?(n===1?'One app is':n+' apps are')+' waiting for your yes.':'Every app has had its answer.',sub:'An app says what it needs once. You approve it, and it can do that and nothing more.'}),
    PERM.apps.length>7?permFind('Find an app'):null,
    wait.length?kSec({title:'Waiting for you'},kList(wait.map(row))):null,ok.length?kSec({title:'Approved'},kList(ok.map(row))):null,
    none.length?kFold('Never said what '+(none.length===1?'it needs':'they need')+' ('+none.length+')',{open:!wait.length&&!ok.length||!!PERM.q},kText('They ask you first for nearly everything.'),kList(none.map(row))):null,
    apps.length?null:kText('Nothing matches that.')];
}

/* ---- what was stopped, and why: the numbers behind it, and three ways out ---- */
function permHeldTitle(q){
  if(q.principal_kind==='permission')return 'One permission is on hold: '+(q.label||q.principal_id);
  return (q.label||pmWho(q.principal_kind,q.principal_id))+' is stopped.';
}
function permHeldWhy(q){
  const ev=q.evidence||{},r=String(q.reason||'');
  if(ev.count)return 'It made '+ev.count+' '+(ev['class']==='llm'?'calls to your AI':'calls')+' in '+Math.round(ev.window)+' seconds. The limit is '+ev.allowed+'.';
  return r?r.charAt(0).toUpperCase()+r.slice(1)+(/[.!?]$/.test(r)?'':'.'):'It was stopped until you decide.';
}
function permQuarantine(){
  const held=PERM.held,kind={app:'App',subagent:'Specialist',flow:'Mission',permission:'One permission'};
  const card=q=>{
    const ev=q.evidence||{},one=q.principal_kind==='permission',since=(kind[q.principal_kind]||PM_KIND[q.principal_kind]||q.principal_kind)+', stopped '+pmWhen(q.created_at);
    // one permission held on its own (policy._perm_hold): the rest of its block keeps working
    if(one)return kCard({mark:{icon:'lock'},title:q.label||q.principal_id,sub:since,body:'It was '+(q.reason||'asked for again and again')+'. Only this permission waits. Everything else keeps working, and nothing asks you about it until you decide.'},
      kBar({},kBtn('Let it ask again',()=>permRelease(q.id,'once'),{title:'It may ask you again, and waits again if it keeps asking'}),kBtn('Never hold it',()=>permRelease(q.id,'forever'),{title:'Never hold this permission for being asked often. Recorded as your decision'})));
    return kCard({mark:pmFace(q.principal_kind,q.principal_id,1),title:q.label||pmWho(q.principal_kind,q.principal_id),sub:since,body:permHeldWhy(q)+' Nothing it asks for runs until you decide.'},
      ev.tool?kFold('More about it',{},kText(String(q.reason||'')),kText('It was calling '+String(ev.tool).split('→').pop().trim()+'.')):null,
      kBar({},kBtn('Let it run again',()=>permRelease(q.id,'once'),{title:'It can be stopped again if it does this once more'}),kBtn('Allow it for good',()=>permRelease(q.id,'forever'),{title:'Never stop it for going too fast again. Recorded as your decision'}),
        kBtn('Delete it',()=>permRelease(q.id,'deleted'),{kind:'danger'})));
  };
  const past=PERM.qhistory.map(q=>({when:pmWhen(q.created_at),text:(q.label||pmWho(q.principal_kind,q.principal_id))+': '+({once:'you let it run again',forever:'you allowed it for good',deleted:'you deleted it'}[q.release_mode]||'it was let go')+'.',
    more:[q.reason?'Why it was stopped: '+q.reason:'',q.released_at?'Decided '+pmWhen(q.released_at)+' by '+(q.released_by==='user'||!q.released_by?'you':q.released_by):''].filter(Boolean)}));
  return [kHead({title:held.length?(held.length===1?permHeldTitle(held[0]).replace(/([^.])$/,'$1.'):held.length+' things are stopped.'):'Nothing is stopped.',
      sub:'When an app, an agent or a mission calls in a loop, Bento stops it here and says why, so it can’t run all night.'}),
    held.length?kStack(held.map(card)):null,past.length?kSec({title:'What you decided before',sub:'Something allowed for good stays on this list.'},kLog(past)):null];
}

/* ---- write a rule by picking: who, what, on what ---- */
var PM_CAN={'tool.use':'Use a tool','mcp.use':'Use a connected service','skill.use':'Use a skill','model.use':'Use an AI model','net.fetch':'Open web addresses','fs.read':'Read files','fs.write':'Change files','memory.read':'Look things up in memory','memory.write':'Remember things',
  'kg.read':'Read the knowledge graph','kg.write':'Add to the knowledge graph','agent.invoke':'Start an agent','flow.read':'Read missions','flow.write':'Make or change missions','app.data.read':'Read an app’s data','app.data.write':'Change an app’s data','*':'Anything at all'};
function permAttachView(){
  const o=PERM.opts,att=PERM.att=PERM.att||{};
  att.action=att.action||'tool.use';att.effect=att.effect||'allow';att.res=att.res||new Set();att.surf=att.surf||new Set();
  const ps=[{kind:'user',id:'',label:agentName()},...(o.principals||[])],who=ps.find(p=>p.kind+':'+p.id===att.who)||null;
  const list=(o.resources&&o.resources[att.action])||[],q=(att.q||'').toLowerCase(),shown=list.filter(r=>att.res.has(r.value)||!q||(r.label+' '+r.value+' '+pmDoes({action:att.action,resource:r.value})).toLowerCase().includes(q));
  const all=[...att.res];if((att.custom||'').trim())all.push(att.custom.trim());
  const says=()=>who&&all.length?pmWho(who.kind,who.id)+' '+(att.effect==='deny'?'may not ':'may ')+all.slice(0,3).map(r=>pmDoes({action:att.action,resource:r})).join(', ')+(all.length>3?' and '+(all.length-3)+' more':'')+'.':who?'Pick what the rule is about.':'Pick who it’s for.';
  const line=kText(says(),true),go=kBtn('Add the rule',permAttachGo,{kind:'primary',disabled:!who||!all.length});
  const custom=kInput({value:att.custom||'',placeholder:'tool:run_command git *',label:'A pattern of your own',on:v=>{att.custom=v;all.length=0;all.push(...att.res);if(v.trim())all.push(v.trim());line.textContent=says();go.disabled=!who||!all.length}});
  const pick=r=>kCheck(att.action==='*'?'Everything, with no limit':att.action==='tool.use'?pmToolPick(r.label):r.label,att.res.has(r.value),on=>{on?att.res.add(r.value):att.res.delete(r.value);permPaint()});
  const box=shown.slice(0,60).map(r=>{const c=pick(r);c.title=r.value;return c});
  return [kHead({back:{label:'Rules',on:()=>permTab('map')},title:'What should the rule say?',sub:'A “may” runs without asking. A “may not” is refused, whatever else allows it.'}),
    kCard({},kField('Who it’s for',kSelect([{value:'',label:'Pick somebody'},...ps.map(p=>({value:p.kind+':'+p.id,label:(p.label||p.id)+', '+(PM_KIND[p.kind]||p.kind).toLowerCase()}))],att.who||'',v=>{att.who=v;permPaint()})),
      kField('',kSeg([{value:'allow',label:'May'},{value:'deny',label:'May not'}],att.effect,v=>{att.effect=v;permPaint()})),
      kField('Do what',kSelect((o.actions||[]).map(a=>({value:a,label:PM_CAN[a]||a})),att.action,v=>{att.action=v;att.res=new Set();att.q='';permPaint()}))),
    kSec({title:'On what'},list.length>12?kSearch('Find it',att.q||'',v=>{att.q=v;clearTimeout(PERM._t);PERM._t=setTimeout(permPaint,160)}):null,
      kCard({},list.length?box.length?kGrid(260,box):kText('Nothing matches that.'):kText('Nothing here to pick from yet. Connect a service or add a skill first, or write a pattern below.'),shown.length>60?kText('And '+(shown.length-60)+' more. Search to find one.'):null),
      kFold('Write a pattern instead',{open:!!att.custom},kField('A pattern of your own',custom,'A star stands for anything. The word before the colon is the kind of thing.')),
      kFold('Only from some places'+(att.surf.size?' ('+att.surf.size+')':''),{open:!!att.surf.size},kText('Leave them all empty and the rule counts everywhere.'),kBar({},PERM_SURFACES.map(s=>kCheck(PERM_SURF_WORDS[s],att.surf.has(s),on=>{on?att.surf.add(s):att.surf.delete(s)}))))),
    kCard({sunk:true},line,kBar({},go))];
}
async function permAttachGo(){
  const att=PERM.att||{},i=String(att.who||'').indexOf(':');
  if(i<0)return toast('Pick who it’s for first.');
  const kind=att.who.slice(0,i),id=att.who.slice(i+1),resources=[...(att.res||[])];if((att.custom||'').trim())resources.push(att.custom.trim());
  if(!resources.length)return toast('Pick what the rule is about.');
  const surfaces=att.surf&&att.surf.size?[...att.surf].join(','):'*';
  try{for(const r of resources)await apiJSON('/api/grants',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({principal_kind:kind,principal_id:id,action:att.action,resource:r,effect:att.effect,surfaces,note:'written in Permissions'})})}
  catch(e){return toast(e.message||String(e),{kind:'err'})}
  toast('✓ '+(resources.length===1?'The rule counts from now on.':resources.length+' rules count from now on.'));
  PERM.att={who:att.who};PERM.sel='who:'+kind+':'+id;permTab('map');
}

/* ---- word patterns: the older rules for your own agent, matched on the tool and its words ---- */
function permPatterns(){
  const pol=(cfg&&cfg.policies)||[],at=PERM.pat=PERM.pat||{action:'allow'};
  const field=kInput({placeholder:'run_command git *',label:'A pattern',enter:()=>add()}),add=async()=>{const m=field.value.trim();if(!m)return field.focus();kUsed(field);await permPolicies(l=>[...l,{action:at.action,match:m}],'✓ Added')};
  return [kHead({title:pol.length?kCount(pol.length,'word pattern','word patterns')+' for '+agentName()+'.':'No word patterns.',sub:'An older kind of rule: words matched against a tool and what it was given. Most people never need one.'}),permRulesBar(),
    pol.length?kList(pol.map((p,i)=>kRow({title:(p.action==='deny'?'May not ':'May ')+pmPattern(p.match),sub:p.match,meta:[kBtn('Take back',()=>permPolicies(l=>l.filter(x=>x.match!==p.match||x.action!==p.action),'✓ Taken back'),{size:'sm'})]}))):null,
    kCard({title:'Add a pattern'},kBar({},kSeg([{value:'allow',label:'May'},{value:'deny',label:'May not'}],at.action,v=>{at.action=v;permPaint()})),kField('',field,'The tool’s name, then what it’s given. A star stands for anything: mcp_playwright_*'),kBar({},kBtn('Add it',add))),
    kText('A “may not” wins over a “may”. What Bento never allows, like wiping the disk, stays refused whatever is written here.')];
}
async function permPolicies(change,said){
  await loadConfig();const policies=change((cfg&&cfg.policies)||[]);      // whatever is there now, not what this page was drawn from
  try{await apiJSON('/api/config',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({policies})})}
  catch(e){return toast(e.message||String(e),{kind:'err'})}
  toast(said);refreshApp('permissions');
}
