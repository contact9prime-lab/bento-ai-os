/* ================= Permissions: a rule in words, and who may do what =================
   One rule is one sentence wherever it is shown. pmSay is the exact one the consent screen reads out (it
   keeps a tool's own name). pmLine is the plainer one these pages use: "may open a web page", "may change
   files in the notes folder". The exact action and resource are always one tap away, on the rule's sheet.
   The map: on the left who has rules, on the right what they reach, a line for each pair. It reads the
   grants the other pages read (permPrincipals), never a copy.
   GUI and SUI: this. Phone: the same two lists with no lines between. TUI: `bento grants list`. */
var PM_AREAS=[
  ['Everything','sparkles',a=>a==='*'],
  ['Tools','sliders',a=>a==='tool.use'||a==='legacy policy'||a.startsWith('code.')||a.startsWith('script.')||a==='net.connect'],
  ['Files','folder',a=>a.startsWith('fs.')||a==='file.send'],
  ['Web','globe',a=>a.startsWith('net.')||a.startsWith('browser.')||a.startsWith('recording.')],
  ['Agents','team',a=>a.startsWith('agent.')||a.startsWith('team.')||a.startsWith('pool.')],
  ['Memory','k_book',a=>a.startsWith('memory.')||a.startsWith('kg.')],
  ['Connected services','k_puzzle',a=>a.startsWith('mcp.')||a.startsWith('skill.')||a.startsWith('plugin.')],
  ['Mail and calendar','accounts',a=>a.startsWith('mail.')||a.startsWith('calendar.')],
  ['AI models','zap',a=>a.startsWith('model.')||a.startsWith('speech.')],
  ['Missions and projects','k_target',a=>/^(flow|project|company|schedule|goal|bento|space|mission)\./.test(a)],
  ['Devices','k_server',a=>a.startsWith('device.')],
  ['An app’s own data','grid',a=>a.startsWith('app.')],
];
function pmArea(action){const a=PM_AREAS.find(x=>x[2](action||''));return a?a[0]:'Other'}
var PM_GROUPS=[['user','Your agent'],['app','Apps'],['flow','Missions'],['subagent','Specialists'],['team','Linked teams']];
var PM_KIND={user:'Your agent',subagent:'Specialist',flow:'Mission',app:'App',team:'Linked team',client:'Connected AI app',peer:'Shared key',pool:'Community'};

/* An old command pattern ("run_command git *", "mcp_memory_*") as words. */
function pmPattern(m){
  m=String(m||'').trim();const sp=m.indexOf(' ');
  const tool=sp<0?m:m.slice(0,sp),rest=sp<0?'':m.slice(sp+1).trim();
  const tidy=x=>x.replace(/\s+\*$/,' …').replace(/\*$/,'…');
  if(tool==='run_command')return rest&&rest!=='*'?'run '+tidy(rest):'run any command';
  return 'use '+tidy(tool)+(rest&&rest!=='*'?' with '+tidy(rest):'');
}
/* a mission's own words for its name, when Missions has been read */
function pmMission(n){const p=((typeof PERM!=='undefined'&&PERM.names)||{})[n];return p||n.replace(/-/g,' ')}
/* One rule in a sentence, as the consent screen says it: "may run git status…", "may not write files in /etc". */
function pmSay(g){
  const a=g.action||'',r=String(g.resource||''),v=r.replace(/^(tool|fs|net|agent|mcp|skill|model|memory|kg|app|mail|calendar|site):/,'');
  const glob=x=>x.replace(/\*$/,'…')||'anything';
  const tool=v.replace(/\*$/,'');
  const what=
    a==='*'?'do anything'
    :a==='legacy policy'?pmPattern(r)
    :a==='tool.use'?(tool.startsWith('run_command ')?'run '+glob(tool.slice(12)+(v.endsWith('*')?'*':''))
      :tool==='run_command'?'run any command':tool==='llm_generate'?'use your AI':tool?(/^\w+$/.test(tool)?pmTool(tool):'use '+tool):'use any tool')
    :a==='fs.read'?'read files in '+glob(v)
    :a==='fs.write'?'write files in '+glob(v)
    :a==='net.fetch'?(v==='*'?'fetch any web address':'fetch '+glob(v.replace(/^https?:\/\//,'')))
    :a==='agent.invoke'?(v==='main'?'ask your agent to do things':'hand work to '+glob(v.replace(/^subagent\//,'')))
    :a==='agent.message'?'ask '+glob(v.replace(/^subagent\//,''))
    :a==='memory.read'?'read memory':a==='memory.write'?'write memory'
    :a==='kg.read'?'read the knowledge graph':a==='kg.write'?'write the knowledge graph'
    :a==='mcp.use'?(v.endsWith('/*')?'use every tool of '+v.slice(0,-2):'use '+v)
    :a==='skill.use'?'use the skill '+glob(v)
    :a==='model.use'?'use the model '+glob(v)
    :a==='script.run'?(m=>'run the script '+(m?m[1]:'')+(m&&m[2]?', as you approved it and with those inputs':', as you approved it'))(String(r).match(/^script:([\w-]+)@\w+(#\w+)?/))
    :a==='script.write'?'keep the script '+String(r).replace(/^script:/,'')
    :a==='mission.free'?'run its calculations without asking in the mission '+pmMission(r.replace(/^flow:|#open$/g,''))
    :a==='code.sealed'?'run code in the sealed sandbox in that '+(r.startsWith('flow:')?'mission':'chat')+', with no network'
    :a.startsWith('app.db')?'keep its own database'
    :a.startsWith('app.data')?(a.endsWith('read')?'read':a.endsWith('write')?'write':'read and write')+' its own data'
    :a==='bento.read'?'read your '+r.replace(/^part:/,''):a==='bento.change'?'ask to change your '+r.replace(/^part:/,'')
    :a==='mail.read'?'read your mail':a==='calendar.read'?'read your calendar'
    :a==='file.send'?(r==='files:made'?'get back the files made for their tasks'
      :r.startsWith('team:')?'send files to '+r.slice(5)+' with a hand-over':'send files')
    :a+' '+r;
  return (g.effect==='deny'?'may not ':'may ')+what;
}

/* the tools people meet most, in words. The rest are the phrases an approval card uses (PERM.opts.words) */
var PM_TOOLS={run_command:'run any command',read_file:'read files',list_dir:'look through folders',search_files:'search your files',recall:'look things up in memory',remember:'remember things',forget:'forget things',
  notify:'send you a notice',llm_generate:'use your AI',telegram_send:'message you on Telegram',whatsapp_send:'message you on WhatsApp',generate_image:'make a picture',save_report:'save a report',
  kg_query:'look things up in the knowledge graph',kg_add:'add to the knowledge graph',brief_item:'put something in your Brief',fetch_url:'open web pages',read_app_data:'read an app’s data',update_app_data:'change an app’s data'};
var PM_ACTS={'memory.read':'look things up in memory','memory.write':'remember things','kg.read':'read the knowledge graph','kg.write':'add to the knowledge graph','mail.read':'read your mail','calendar.read':'read your calendar',
  'flow.read':'read your missions','flow.write':'make or change missions','flow.enable':'switch a mission on','agent.huddle':'call the team together','agent.write':'change an agent','agent.read':'read who your agents are','company.read':'read your company',
  'company.write':'change your company','company.people':'add people to your company','project.read':'read your projects','project.create':'start a project','project.write':'change a project','schedule.write':'change a schedule','goal.write':'change your goals',
  'mcp.install':'connect a new service','skill.install':'install a skill','plugin.install':'install a plugin','plugin.enable':'switch a plugin on','capability.grant':'give an agent a new ability','media.read':'look at your pictures','media.generate':'make pictures and videos','space.write':'change your spaces','avatar.write':'change how an agent looks',
  'model.train':'train a model','recording.write':'keep browser steps as a recording','flow.run':'run a mission'};
function pmTool(name){
  if(PM_TOOLS[name])return PM_TOOLS[name];
  const w=((typeof PERM!=='undefined'&&PERM.opts&&PERM.opts.words)||{})[name];
  return w?w.charAt(0).toLowerCase()+w.slice(1):'use the tool “'+name.replace(/_/g,' ')+'”';
}
/* a tool as a choice in a list: its phrase, or its plain name when nobody has written one */
function pmToolPick(name){const w=pmTool(name),t=w.startsWith('use the tool “')?name.replace(/_/g,' '):w;return t.charAt(0).toUpperCase()+t.slice(1)}
/* a path as somebody would say it: what is in their own workspace needs no path at all */
function pmFiles(v,any){
  const ws=String((typeof cfg!=='undefined'&&cfg&&cfg.workspace)||'').replace(/\/+$/,'');
  if(!v||v==='*')return any?'files anywhere it can reach':'any file';
  const glob=v.endsWith('*'),p=v.replace(/\*$/,'').replace(/\/+$/,'');
  const mine=ws&&(p===ws||p.startsWith(ws+'/'))?p.slice(ws.length+1):p.startsWith('/')||p.startsWith('~')?null:p;
  if(mine===null)return glob?'files in '+p:p;
  if(!mine)return 'files in your workspace';
  return glob?'files in the '+mine+' folder':mine;
}
/* the plain half of a rule: what it's about, with no "may" in front */
/* what a piece of code is, from its first comment; the code itself is one tap away in the row's details */
function pmCode(x){
  let code=x;try{code=JSON.parse(x).code||x}catch(e){const m=x.match(/"code":\s*"([\s\S]*)/);if(m)code=m[1].replace(/\\n/g,'\n')}
  const say=(code.match(/^\s*#\s*(\S.*)$/m)||[])[1],n=code.trim().split('\n').length;
  return say?'run a calculation: '+say.slice(0,90):'run '+n+' line'+(n===1?'':'s')+' of Python';
}
function pmDoes(g){
  const a=g.action||'',r=String(g.resource||''),v=r.replace(/^(tool|fs|net|agent|mcp|skill|model|memory|kg|app|mail|calendar|site|browser|device|project|recording|conn|flow|company):/,'');
  const all=!v||v==='*',at=v.replace(/\*$/,'').replace(/\/$/,'');
  const agent=x=>x==='main'||x==='lead'?'your agent':x.startsWith('flow/')?'the mission '+x.slice(5):x.replace(/^subagent\//,'')||'anybody';
  if(a==='*')return all?'do anything':'do anything with '+at;
  if(a==='tool.use'){
    const i=v.search(/\s/),name=(i<0?v:v.slice(0,i)).replace(/\*$/,''),rest=i<0?'':v.slice(i+1).trim();
    if(!name)return 'use any tool';
    if(name==='run_python'&&rest)return pmCode(rest);
    if(name==='run_command')return rest&&rest!=='*'?'run '+rest.replace(/\*$/,'…'):'run any command';
    return pmTool(name)+(rest&&rest!=='*'?': '+rest.replace(/\*$/,'…'):'');
  }
  if(a==='fs.read')return 'read '+pmFiles(v,1);
  if(a==='fs.write')return 'change '+pmFiles(v,1);
  if(a==='net.fetch')return all?'open any web address':'open '+at.replace(/^https?:\/\//,'').replace(/\/$/,'');
  if(a==='net.connect')return 'connect to '+(all?'anywhere':v.replace(/^\*\./,'').replace(/:\*?$/,''));
  if(a==='agent.invoke')return at==='main'?'ask your agent to do things':at.startsWith('flow/')?'start '+agent(at):'hand work to '+agent(at);
  if(a==='agent.message')return 'ask '+agent(at);
  if(a==='mcp.use'){const [s,...t]=v.split('/'),n=t.join('/').replace(/\*$/,'');return !n?'use everything in '+(s||'any connected service'):n.replace(/_/g,' ')+' in '+s}
  if(a==='skill.use')return all?'use any skill':'use the skill '+at;
  if(a==='model.use')return all?'use any AI model':'use the model '+at;
  if(a==='mail.send')return all?'send mail':'send mail to '+at;
  if(a==='browser.read')return 'read '+(all?'any site':at)+' in your browser';
  if(a==='browser.act')return 'click and type on '+(all?'any site':at);
  if(a==='browser.commit')return 'press a button that sends or posts on '+(all?'any site':at);
  if(a==='project.preview')return 'open pull requests for '+(all?'any project':at);
  if(a==='recording.replay')return 'replay '+(all?'any recording':'a recording');
  if(a==='device.get')return 'read '+(all?'any device':at);
  if(a==='device.set')return 'switch '+(all?'any device':at);
  if(PM_ACTS[a])return PM_ACTS[a];
  const said=pmSay({...g,effect:'allow'}).slice(4);
  return said===a+' '+r?a.replace(/[._]/g,' ')+(all?'':' ('+at+')'):said;
}
function pmLine(g){return (g.effect==='deny'?'may not ':'may ')+pmDoes(g)}
/* where a rule came from, as the line under it */
function pmFrom(g){
  const s=g.source||'user',ref=String(g.source_ref||''),deny=g.effect==='deny';
  const how=ref.startsWith('conv:')?'You said '+(deny?'no':'yes')+' in a chat':ref==='card'||/^allowed (for|until)/.test(g.note||'')?'You said '+(deny?'no':'yes')+' on a card'
    :s==='definition'&&ref.startsWith('flow:')?'From the mission '+ref.slice(5)
    :({user:deny?'You wrote this':'You allowed it',manifest:'You approved it with the app',matrix:'Who may ask whom',legacy:'From before apps had to ask',definition:'From its definition',pass:'A guest pass',project:'From a project','Rules tab':'A word pattern'})[s]||'From '+s;
  return how+(g.created_at?', '+pmWhen(g.created_at):'');
}
function pmWhoLabel(p){return pmWho(p.kind,p.id)}
/* anybody the gate knows, by the name you know them by */
function pmWho(kind,id){
  id=String(id||'');
  if(kind==='user'||!kind)return typeof agentName==='function'?agentName():'Your agent';
  if(kind==='app'){const a=((typeof PERM!=='undefined'&&PERM.apps)||[]).find(x=>x.id===id);return a?a.name:id||'an app'}
  if(kind==='*'||(id==='*'&&kind!=='app'))return 'Any of your agents';
  if(kind==='subagent')return id||'a specialist';
  if(kind==='flow')return id.replace(/-master$/,'')||'a mission';
  if(kind==='team')return id.replace(/\/\*$/,'')||'a linked team';
  if(kind==='system')return 'Bento';
  const t=typeof permPrincipalLabel==='function'?permPrincipalLabel(kind,id):id;
  return t.charAt(0).toUpperCase()+t.slice(1);
}
function pmFace(kind,id,big){
  const off=typeof AVATARS!=='undefined'&&AVATARS.off;
  if((kind==='user'||!kind)&&!off)return kFace(avatarSrc('@agent'),big);
  if(kind==='subagent'&&id&&!off)return kFace(avatarSrc(id),big);
  if(kind==='app'){const a=(PERM.apps||[]).find(x=>x.id===id);if(a)return kAppMark(a.icon,a.name,a.id,big?44:30)}
  return kMark({flow:'k_target',team:'team',app:'grid',system:'shield'}[kind]||'agent',null,big?'':'sm');
}
/* "today 20:41", "yesterday 09:12", "18 Oct", "3 Mar 2025" */
function pmWhen(ts){
  const t=new Date(ts*1000),now=new Date();
  const hm=t.toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'});
  if(t.toDateString()===now.toDateString())return 'today '+hm;
  if(new Date(now-864e5).toDateString()===t.toDateString())return 'yesterday '+hm;
  return t.toLocaleDateString([],t.getFullYear()===now.getFullYear()?{day:'numeric',month:'short'}:{day:'numeric',month:'short',year:'numeric'});
}

/* ---- who may do what ---- */
function pmTone(gs){const d=gs.filter(g=>g.effect==='deny').length;return d===gs.length?'deny':d?'both':'allow'}
var PM_CAP=12;
function permMap(){
  const all=permPrincipals(),ruled=all.filter(p=>p.grants.length),idle=all.filter(p=>!p.grants.length);
  const rank=p=>PM_GROUPS.findIndex(g=>g[0]===p.kind);
  // people whose only rules are "may ask a colleague" come last: on a machine with a company they are most of the list
  const only=p=>p.grants.every(g=>g.action==='agent.message')?1:0;
  ruled.sort((a,b)=>only(a)-only(b)||(rank(a)<0?9:rank(a))-(rank(b)<0?9:rank(b)));
  const key=p=>'who:'+p.kind+':'+p.id,pick=x=>{PERM.sel=x;PERM.pmAll=false;permPaint();const d=permBox('[data-perm-detail]');if(d&&d.closest('.k').clientWidth<1000)d.scrollIntoView({block:'start'})};
  if(!ruled.length)return [kHead({title:'Nobody has a rule yet.',sub:'So everybody asks you first. Say yes on an approval card and pick Remember, and the rule is listed here.'}),permRulesBar()];
  const areas={},links=[];
  ruled.forEach(p=>{const by={};p.grants.forEach(g=>{const a=pmArea(g.action);(by[a]=by[a]||[]).push(g);(areas[a]=areas[a]||[]).push([p,g])});
    Object.entries(by).forEach(([a,gs])=>links.push({a:key(p),b:'area:'+a,tone:pmTone(gs),n:gs.length,title:pmWhoLabel(p)+', '+a+': '+kCount(gs.length,'rule','rules')}))});
  if(!ruled.some(p=>key(p)===PERM.sel)&&!areas[String(PERM.sel||'').replace(/^area:/,'')])PERM.sel=key(ruled[0]);
  const at=ruled.findIndex(p=>key(p)===PERM.sel),show=PERM.pmMore||at>=PM_CAP?ruled:ruled.slice(0,PM_CAP);
  const order=[...PM_AREAS.map(a=>a[0]),'Other'].filter(a=>areas[a]);
  const reach=kReach({label:'Who may do what',value:PERM.sel,on:pick,
    left:show.map(p=>({id:key(p),label:pmWhoLabel(p),lead:pmFace(p.kind,p.id),n:p.grants.length})),
    right:order.map(a=>({id:'area:'+a,label:a,icon:(PM_AREAS.find(x=>x[0]===a)||[0,'more'])[1],n:areas[a].length})),
    links:links.filter(l=>show.some(p=>key(p)===l.a))});
  const main=kStack(reach,ruled.length>show.length?kBar({},kBtn('Show all '+ruled.length,()=>{PERM.pmMore=true;permPaint()},{size:'sm'})):null,
    idle.length?kText(kCount(idle.length,'other has','others have')+' no rules at all, so '+(idle.length===1?'it asks':'they ask')+' you first: '+idle.slice(0,12).map(pmWhoLabel).join(', ')+(idle.length>12?' and more':'')+'.'):null);
  const d=pmDetail(ruled,areas,key);d.dataset.permDetail='1';
  return [kHead({title:kCount(ruled.length,'agent or app has a rule of its own.','agents and apps have rules of their own.'),sub:'Pick somebody, or a kind of thing, to read what they may do.'}),permRulesBar(),kAside(main,d,420)];
}
/* the one you picked, in words */
function pmDetail(ruled,areas,key){
  const cap=30,rows=(gs,named)=>{const more=gs.length>cap&&!PERM.pmAll;
    return kStack(kList((more?gs.slice(0,cap):gs).map(g=>pmRuleRow(g,named))),more?kBar({},kBtn('Show all '+gs.length,()=>{PERM.pmAll=true;permPaint()},{size:'sm'})):null)};
  const p=ruled.find(x=>key(x)===PERM.sel);
  if(!p){const a=PERM.sel.slice(5);
    return kStack(kSec({title:a,sub:kCount(areas[a].length,'rule','rules')+' about this'}),rows(areas[a].map(x=>x[1]),true))}
  const talk=p.grants.filter(g=>g.action==='agent.message'),rest=p.grants.filter(g=>g.action!=='agent.message');
  const no=rest.filter(g=>g.effect==='deny'),yes=rest.filter(g=>g.effect!=='deny');
  const add=p.kind!=='flow'&&p.kind!=='team'?kBtn('Add a rule',()=>pmAdd(p),{size:'sm',icon:'plus'}):null;
  const tryIt=['user','subagent','app'].includes(p.kind)?kBtn('Try a request',()=>pmTrace(p),{size:'sm',kind:'quiet'}):null;
  return kStack(kCard({mark:pmFace(p.kind,p.id,1),title:pmWhoLabel(p),sub:PM_KIND[p.kind]||p.kind,
      body:p.kind==='app'?'It asks you first for nearly everything else.':'Anything else goes by how much your agents ask you.'},add||tryIt?kBar({},add,tryIt):null),
    yes.length?kSec({title:'May, without asking'},rows(yes)):null,no.length?kSec({title:'May not'},rows(no)):null,
    talk.length?kFold(talk.some(g=>g.effect!=='deny')?'Colleagues it may ask ('+talk.length+')':'Colleagues it may not ask ('+talk.length+')',{open:!rest.length},rows(talk)):null);
}
/* which ways in a limited rule counts from, said the shorter way round */
function pmWays(surfaces){
  const on=surfaces.split(','),say=l=>l.map(s=>(PERM_SURF_WORDS[s]||s).replace(/^(The|Apps|Schedules|Webhooks)/,w=>w.toLowerCase())).join(', '),off=PERM_SURFACES.filter(s=>!on.includes(s));
  return off.length&&off.length<on.length?'Not from '+say(off):'Only from '+say(on);
}
/* One rule: a sentence and where it came from. Pressing it opens the rule, with everything there is to know
   about it and what can be changed. `take` puts Take back on the row itself. */
function pmRuleRow(g,named,take){
  const ro=g.readonly||String(g.id||'').startsWith('legacy:'),dead=!!g.revoked_at,line=pmLine(g),last=permLasts(g);
  const say=named?pmWho(g.principal_kind,g.principal_id)+' '+line:line.charAt(0).toUpperCase()+line.slice(1);
  const meta=[last&&!dead?kChip(last):null,dead?kChip('Taken back '+pmWhen(g.revoked_at)):null,g.surfaces&&g.surfaces!=='*'&&!dead?kChip(pmWays(g.surfaces)):null,
    take&&!ro&&!dead?kBtn('Take back',()=>permRevoke(g.id),{size:'sm'}):null,
    take&&!dead?kBtn('More',()=>pmRuleSheet(g),{size:'sm',kind:'quiet'}):null].filter(Boolean);
  const r=kRow({lead:named?pmFace(g.principal_kind,g.principal_id):null,title:say,sub:pmFrom(g),meta,on:take?null:()=>pmRuleSheet(g)});
  r.dataset.rule=g.id||'';return r;
}
function pmRuleSheet(g){
  const ro=g.readonly||String(g.id||'').startsWith('legacy:'),dead=!!g.revoked_at,deny=g.effect==='deny',line=pmLine(g),last=permLasts(g);
  let sh;const go=fn=>()=>{sh.close();fn()};
  const exact=kFold('Exactly what the rule says',{},kCode((g.effect||'allow')+'  '+(g.action||'')+'\n'+(g.resource||'*')),g.note?kText(g.note):null);
  const kids=[kText(pmFrom(g)+'.'+(last?' '+(last==='In one chat'?'It counts in one chat only.':last==='Ended'?'It has ended.':'It lasts '+last.toLowerCase()+'.'):dead?'':' It lasts until you take it back.'))];
  if(dead)kids.push(kNote('You took this back '+pmWhen(g.revoked_at)+'.'));
  if(ro)kids.push(kText('This is one of your word patterns. Change it there.'));
  if(!ro&&!dead){
    const cur=!g.surfaces||g.surfaces==='*'?new Set(PERM_SURFACES):new Set(g.surfaces.split(',')),save=kBtn('Save where it counts',go(()=>permSurfaces(g.id,PERM_SURFACES.every(x=>cur.has(x))?'*':[...cur].join(','))),{size:'sm'});
    save.disabled=true;
    kids.push(kFold('Where the request may come from',{open:cur.size!==PERM_SURFACES.length},kText('Coming from anywhere else, the same step is refused and written down.'),
      kBar({},PERM_SURFACES.map(s=>kCheck(PERM_SURF_WORDS[s],cur.has(s),on=>{on?cur.add(s):cur.delete(s);save.disabled=!cur.size}))),kBar({},save)));
  }
  kids.push(exact);
  const acts=ro?[kBtn('Open the word patterns',go(()=>permTab('rules')))]:dead?[]:[!last||last==='Ended'||!/^(conv:|card$)/.test(String(g.source_ref||''))?null:kBtn('Keep for good',go(()=>permKeep(g.id))),
    kBtn(deny?'Allow it instead':'Refuse it instead',go(()=>permToggle(g.id,deny?'allow':'deny'))),kBtn('Take it back',go(()=>permRevoke(g.id)),{kind:'danger'})];
  sh=kSheet({title:pmWho(g.principal_kind,g.principal_id)+' '+line,actions:acts.filter(Boolean)},kids);
}
function pmTrace(p){PF.who=p.kind+':'+(p.kind==='user'?'':p.id);PF.trace=null;PF.pick=null;permTab('flow')}
function pmAdd(p){PERM.att={who:p.kind+':'+p.id};permTab('attach')}
