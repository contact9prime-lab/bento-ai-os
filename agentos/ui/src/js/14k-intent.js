/* Start from what you want: one sentence, up to three questions, one card, one yes (intents.py).
   On the kit. The card is the server's reading (/api/intents/preview), and Set it up sends the words and
   the answers back, never the card: the server works it out again (/api/intents/start).
   GUI: setup's first question and Settings, Companies. TUI: `bento intent`. SUI: the same page. */
var INTENT={seq:0};
function intentApi(path,body){return apiJSON(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})}
/* Does a ready setup fit this sentence? The plan, or null. Never throws: a sentence that fits nothing is ordinary. */
async function intentPeek(text){
  if(String(text||'').trim().length<8)return null;
  try{const d=await intentApi('/api/intents/preview',{text});return d&&d.plan||null}catch(e){return null}
}
function intentFaces(ps){return (ps||[]).map(p=>({src:avatarRecipeSrc(p.look||{})}))}
/* One part of Bento and what it does here: its mark, its name, one line on what it is for, and what this setup puts in it. */
function intentPart(icon,tint,name,what,count,...kids){
  return kCard({mark:{icon,tint},title:name,sub:what,side:count?kChip(count):null},...kids);
}
function intentCard(p,st,redo){
  const qs=(p.questions||[]).map(q=>kStack(kText(q.ask,true),kChoices(q.options.map(o=>({value:o[0],title:o[1]})),st.answers[q.id]||p.answers[q.id],v=>{st.answers[q.id]=v;redo()},150),
    q.heard&&!(q.id in st.touched)?kText('Chosen from what you said. Tap another to change it.'):null));
  const g=p.goal,rooms=(p.departments||[]).map(d=>({name:d.name,tint:d.hex,people:intentFaces(d.people),note:(d.people||[]).map(x=>x.title).join(', ')}));
  const ms=(p.missions||[]).map(m=>({title:m.title,sub:[m.department,m.when].filter(Boolean).join(' \u00b7 '),meta:[kChip('Off')]}));
  const sv=(p.services||[]).map(s=>({lead:kLogo(s.id,s.name,'sm'),title:s.name,sub:s.why+((s.who||[]).length?' \u00b7 for '+s.who.join(', '):''),meta:[s.ready?kChip('Ready','ok'):kChip('Not connected yet')]}));
  const apps=p.apps||[];
  if(st.build===undefined)st.build=apps.length?{[apps[0].name]:true}:{};          // the first one is built unless they untick it
  const nb=apps.filter(a=>st.build[a.name]).length;
  /* What to make first is asked, never assumed: a tick is a message to Bento in Chat after the yes. */
  const first=[p.site?{value:'site',title:p.site.title,body:p.site.what}:null,...apps.map(a=>({value:'app:'+a.name,title:a.name+' (an app)',body:a.what}))].filter(Boolean);
  const want=first.filter(f=>f.value==='site'?st.site:st.build[f.value.slice(4)]).map(f=>f.value);
  const pick=kStack(...first.map(f=>kCard({},kCheck(f.title,want.includes(f.value),v=>{if(f.value==='site')st.site=v;else st.build[f.value.slice(4)]=v;redo(true)}),kText(f.body))));
  return kStack(
    kSec({title:'Here\u2019s what Bento will set up',sub:(p.drafted?'Worked out for you'+(p.template.label&&p.template.label!=='Worked out for you'?': '+p.template.label:''):p.template.label)+' \u00b7 \u201c'+p.text+'\u201d'},
      kGrid(120,kStat('1','goal'),kStat(String(p.people),'people'),kStat(String(ms.length),'missions, off'),kStat(String(apps.length),apps.length===1?'app':'apps'),kStat(String(sv.length),'services named'))),
    qs.length?kSec({title:'A few things first',sub:'Your answers change the plan below.'},...qs):null,
    first.length?kSec({title:'What should Bento make first?',sub:'Tick what you want started right after your yes. You can ask for the rest any time.'},pick):null,
    kSec({title:'The plan, part by part'},
      intentPart('k_flag','#0f766e','Goals','What you\u2019re after. Bento brings you today\u2019s step and does its own.','1 goal',
        kText(g.title,true),kText('Done when: '+g.target),kTodo(g.steps.map(s=>({what:s.title+(s.by==='you'?'':' \u00b7 '+s.by),who:s.by==='you'?'you':''})))),
      intentPart('team','#b45309','Company','The people who do the work, in departments you can ask by name.',kCount(p.people,'person','people'),
        kText(p.company.name,true),kRooms(rooms)),
      intentPart('zap','#6d5bd0','Missions','Work that repeats on a schedule. Each one is off until you switch it on.',ms.length+' off',kList(ms)),
      apps.length?intentPart('grid','#0369a1','App Studio','Small apps made for this work. A ticked one is built right after your yes.',nb?nb+' to build':'none yet',
        kList(apps.map(a=>({title:a.name,sub:a.what,meta:[st.build[a.name]?kChip('Built after your yes','ok'):kChip('When you ask')]}))),
        kNote('Building is a message to Bento in Chat, in your name. The app asks what it may use when it first opens.')):null,
      (p.projects||[]).length||p.site?intentPart('k_layout','#7c3aed','Projects','Bigger things to build, with a team and versions of their own.',st.site?'1 to start':'when you ask',
        p.site?kList([{title:p.site.title,sub:p.site.what,meta:[st.site?kChip('Started after your yes','ok'):kChip('When you ask')]}]):null,
        kLines(p.projects||[]),kNote('A project is asked for in Chat. Bento shows its plan and its people on a card before it makes it.')):null,
      sv.length?intentPart('k_puzzle','#0e7490','Connectors','The services this work runs on. None is connected by this. You connect each one when you want it.',sv.length+' named',kList(sv)):null,
      (p.rules||[]).length?intentPart('shield','#475569','Rules','What everybody in this company works by.',kCount(p.rules.length,'rule','rules'),kLines(p.rules)):null),
    kNote('First result: '+p.first,'ok'),
    kNote(p.lands),
    ...(p.notes||[]).map(n=>kNote(n,p.fits?'':'warn')));
}
/* Draw the questions and the card into `box`. o.back goes back to the sentence; o.done(made) runs after a yes. */
async function intentDraw(box,text,o){
  o=o||{};
  const st={answers:{},touched:{},plan:o.plan||null,busy:false};
  const load=async()=>{
    const seq=++INTENT.seq;let d;
    try{d=await intentApi('/api/intents/preview',{text,template:o.template||'',answers:st.answers})}
    catch(e){if(seq===INTENT.seq)box.replaceChildren(kInline(kNote(e.message,'err'),kBar({},kBtn('Back',o.back,{kind:'quiet'}))));return}
    if(seq!==INTENT.seq)return;
    st.plan=d.plan;st.close=d.close||[];st.kinds=d.templates||st.kinds||[];paint();
  };
  /* Nothing ready fits: the AI works it out. It says what it understood and asks what it has to check; the
     answers go back and it drafts the whole setup. With no AI answering, the ready setups are offered to pick from. */
  const work=async()=>{
    box.replaceChildren(kInline(kNote('Bento is working out what this needs\u2026')));
    const seq=++INTENT.seq;let c;
    try{c=await intentApi('/api/intents/check',{text})}catch(e){c={check:null}}
    if(seq!==INTENT.seq)return;
    if(!c.check){st.noAI=true;return paint()}
    st.chk=c;st.said={};(c.questions||[]).forEach(q=>{st.said[q.id]=q.default});
    if(!(c.questions||[]).length)return draft();
    asks();
  };
  const asks=()=>{
    const c=st.chk,more={};
    box.replaceChildren(kInline(
      kSec({title:'A few things to check',sub:c.understood||('\u201c'+text+'\u201d')},
        ...c.questions.map(q=>kStack(kText(q.ask,true),
          kChoices(q.options.map(o=>({value:o[0],title:o[0]===q.default?o[1]+' (suggested)':o[1]})),st.said[q.id],v=>{st.said[q.id]=v;asks()},150),
          kInput({placeholder:'Or say it your way',max:80,value:more[q.id]||'',on:v=>{more[q.id]=v;if(v.trim())st.said[q.id]=v.trim()}})))),
      kBar({stay:true},kBtn('Make the plan',draft,{kind:'primary',icon:'sparkles'}),o.back?kBtn('Back',o.back,{kind:'quiet'}):null)));
  };
  const draft=async()=>{
    box.replaceChildren(kInline(kNote('Bento is drafting the setup: the people, the goal, the missions and what to build. This can take a minute.')));
    const seq=++INTENT.seq;let d;
    try{d=await intentApi('/api/intents/draft',{text,check:st.chk&&st.chk.check,answers:st.said||{}})}
    catch(e){if(seq===INTENT.seq)box.replaceChildren(kInline(kNote(e.message,'err'),kBar({},kBtn('Try again',draft,{}),o.back?kBtn('Back',o.back,{kind:'quiet'}):null)));return}
    if(seq!==INTENT.seq)return;
    if(!d.plan){st.noAI=true;return paint()}
    st.plan=d.plan;paint();
  };
  const redo=only=>{if(only)return paint();Object.keys(st.answers).forEach(k=>{st.touched[k]=1});load()};
  const go=async b=>{
    if(st.busy)return;st.busy=true;b.disabled=true;let made;
    try{made=st.plan.draft?await intentApi('/api/intents/made',{draft:st.plan.draft,surface:'gui'})
      :await intentApi('/api/intents/start',{text,template:st.plan.template.id,answers:{...st.plan.answers,...st.answers},surface:'gui'})}
    catch(e){st.busy=false;b.disabled=false;return toast(e.message,{kind:'err'})}
    made.build=(st.plan.apps||[]).filter(a=>st.build&&st.build[a.name]);
    made.site_now=st.site&&st.plan.site||null;
    if(o.done)o.done(made);
  };
  const paint=()=>{
    const p=st.plan;
    if(!p&&!st.noAI&&!o.template)return work();   // nothing ready fits: the AI works it out
    if(!p){                                   // no AI answered: the ready setups, to pick from
      const kinds=(st.close&&st.close.length?st.close:st.kinds||[]).map(t=>({value:t.id,title:t.label,body:t.line}));
      box.replaceChildren(kInline(
        kNote('Bento\u2019s AI didn\u2019t answer just now, so here are the ready setups.','warn'),
        kSec({title:'What kind of work is this?',sub:'Pick the closest to \u201c'+text+'\u201d and Bento asks the rest.'},
          kChoices(kinds,'',v=>{o.template=v;st.noAI=false;box.replaceChildren(kInline(kNote('Reading what you said\u2026')));load()},210)),
        kBar({stay:true},o.other?kBtn('None of these. Draft a company from my words',o.other,{}):null,o.back?kBtn('Back',o.back,{kind:'quiet'}):null)));
      return}
    const yes=kBtn('Set it up',()=>go(yes),{kind:'primary',icon:'check'});
    const again=p.draft?kBtn('Ask me again',work,{}):null;
    if(!p.fits)yes.disabled=true;
    const keep=box.scrollTop,par=box.closest('.ob-pane,.k-page')||box,at=par.scrollTop;
    box.replaceChildren(kInline(intentCard(p,st,redo),kBar({stay:true},yes,again,o.back?kBtn('Back',o.back,{kind:'quiet'}):null)));
    box.scrollTop=keep;par.scrollTop=at;
  };
  if(st.plan)paint();else{box.replaceChildren(kInline(kNote('Reading what you said\u2026')));await load()}
}
/* After a yes: each ticked app is asked for in Chat, as the person's own message (their tick and their yes), and
   the goal that was made opens on its first step. */
function intentLanded(made){
  const apps=made.build||[];
  toast((made.company&&made.company.name||'Your company')+' is set up. Its missions are off until you switch them on.'+(apps.length?' Bento is building '+apps.map(a=>a.name).join(' and ')+'.':'')+(made.site_now?' The website is asked for in Chat.':''),{kind:'ok'});
  if(typeof ws!=='undefined'&&ws&&ws.readyState===1)apps.forEach(a=>{
    ws.send(JSON.stringify({type:'chat',text:'Build the '+a.name+' app: '+a.what,conversation_id:null,images:[],model:'',surface:'gui',origin:'user',title:a.name}))});
  if(made.site_now&&typeof ws!=='undefined'&&ws&&ws.readyState===1)
    ws.send(JSON.stringify({type:'chat',text:made.site_now.say,conversation_id:null,images:[],model:'',surface:'gui',origin:'user',title:made.site_now.title}));
  if(made.goal&&made.goal.id&&typeof goalOpen==='function')setTimeout(()=>goalOpen(made.goal.id),350);
}
