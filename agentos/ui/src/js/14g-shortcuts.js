/* ================= Missions, Shortcuts =================
   A named list of actions you start yourself: one click, a hot corner, or by asking for it. The store
   and the runner are 15a-automations.js (the steps are the desktop, so they run in the page), the
   corners are 15b-hotcorners.js; this is how both are shown and changed. A shortcut being edited is
   AUTO_DRAFT, kept outside the page so a repaint never eats what was typed.
   Built from the kit. Faces. GUI and SUI: this. TUI: none, a shortcut opens windows. */
var SHORTCUT={kind:'app',val:'',args:'{}'};

async function renderJobShortcuts(body){
  const seq=++JOBS.seq;
  if(!body.querySelector(':scope > .k'))jobPaint(body,jobTop(),kText('Reading\u2026'));
  await loadAutomations();
  if(seq!==JOBS.seq||JOBS.tab!=='routines')return;
  if(AUTO_DRAFT){if(!TOOLNAMES.length)loadToolNames();return shortcutEdit(body,AUTO_DRAFT)}
  jobPaint(body,jobTop(kBtn('New shortcut',()=>autoEdit(null),{kind:'primary',icon:'plus'})),
    AUTOMATIONS.length?kGrid(300,...AUTOMATIONS.map(shortcutCard))
      :kEmpty({icon:'zap',title:'No shortcuts yet',body:'Open chat, go to a desktop, put on some music: a few steps under one name. Or tell '+agentName()+' what you do whenever you start work.',action:kBtn('Make the first one',()=>autoEdit(null))}),
    shortcutCorners());
}
function shortcutCard(a){
  const c=kCard({mark:{icon:'zap',tint:'#7c3aed'},title:a.name,sub:a.last_run?'Last run '+jobHistWhen(a.last_run)+(a.runs?', '+kCount(a.runs,'time','times')+' in all':''):'Not run yet'},
    kSteps(a.steps.map(s=>({label:automationStepLabel(s)}))),
    kBar({},kBtn('Run',()=>runAutomation(a.id),{size:'sm'}),kBtn('Edit',()=>autoEdit(a.id),{size:'sm'}),kBtn('Delete',()=>deleteAutomation(a.id),{size:'sm',kind:'quiet'})));
  return c;
}

/* making or changing one: its name, its steps in order, and adding a step */
function shortcutEdit(body,d){
  const again=()=>refreshApp('jobs');
  const move=(i,by)=>{const s=d.steps,j=i+by;if(j<0||j>=s.length)return;[s[i],s[j]]=[s[j],s[i]];again()};
  jobPaint(body,kHead({back:{label:'All shortcuts',on:()=>{AUTO_DRAFT=null;again()}},title:d.id?'Edit shortcut':'New shortcut',mark:{icon:'zap',tint:'#7c3aed'},tint:'#7c3aed',
      sub:'It does these steps, in this order, every time.',actions:[kBtn('Save shortcut',autoSaveDraft,{kind:'primary',icon:'check'}),kBtn('Try it',()=>runAutomation({name:d.name||'draft',steps:d.steps}))]}),
    kSplit('1fr',
      kStack(kField('Name',kInput({value:d.name,max:60,placeholder:'Start work',on:v=>{d.name=v}})),
        kSec({title:'Its steps'},d.steps.length?kFlow(d.steps.map((s,i)=>({title:automationStepLabel(s),side:kBar({},
          kBtn('Up',()=>move(i,-1),{size:'sm',kind:'quiet',disabled:!i}),kBtn('Down',()=>move(i,1),{size:'sm',kind:'quiet',disabled:i===d.steps.length-1}),
          kBtn('Take out',()=>{d.steps.splice(i,1);again()},{size:'sm',kind:'quiet'}))}))):kText('No steps yet. Add the first one.'))),
      shortcutAdd(d,again)));
}
function shortcutAdd(d,again){
  const S=SHORTCUT,opts=(list,first)=>{if(!list.some(o=>o.value===S.val))S.val=(list[0]||{}).value||'';return kSelect(list,S.val,v=>{S.val=v})};
  const say=(rows,ph)=>kInput({rows,value:S.val,placeholder:ph,on:v=>{S.val=v}});
  const field={
    app:()=>kField('App',opts(Object.keys(APPS).map(k=>({value:k,label:APPS[k].title})))),
    action:()=>kField('Action',opts(AUTO_ACTIONS.map(a=>({value:a,label:automationStepLabel({kind:'action',action:a})})))),
    theme:()=>kField('Theme',opts(Object.entries(allThemes()).map(([k,t])=>({value:k,label:t.label||k})))),
    wallpaper:()=>kField('Wallpaper',opts((BUILTIN_WALLS||[]).map(w=>({value:w,label:w})))),
    desktop:()=>kField('Desktop',opts([1,2,3,4,5,6].map(n=>({value:String(n),label:'Desktop '+n})))),
    agent:()=>kField('What to ask your agent',say(3,'Summarise my unread notifications')),
    tool:()=>[kField('Tool',opts((TOOLNAMES||[]).map(t=>({value:t,label:t})))),kField('What to give it',kInput({value:S.args,on:v=>{S.args=v}}),'As JSON, like {"path": "notes.md"}.')],
    python:()=>kField('Python',say(5,"print('hello')")),
    wait:()=>kField('Milliseconds',kInput({type:'number',value:S.val||'500',on:v=>{S.val=v}}))};
  const kinds=[['app','Open an app'],['action','Do something on the desktop'],['theme','Put on a theme'],['wallpaper','Set a wallpaper'],['desktop','Go to a desktop'],
    ['agent','Ask your agent'],['tool','Use a tool'],['python','Run Python'],['wait','Wait']];
  return kSec({title:'Add a step'},kCard({},
    kField('What it does',kSelect(kinds.map(([value,label])=>({value,label})),S.kind,v=>{S.kind=v;S.val='';S.args='{}';again()})),
    field[S.kind](),
    kBar({},kBtn('Add the step',()=>{const s=shortcutStep(S);if(!s)return;d.steps.push(s);S.val='';S.args='{}';again()},{icon:'plus'}))));
}
function shortcutStep(S){
  const v=S.val,k=S.kind,no=w=>{toast(w,{kind:'warn'});return null};
  if(k==='app')return {kind:k,app:v};
  if(k==='action')return {kind:k,action:v};
  if(k==='theme')return {kind:k,theme:v};
  if(k==='wallpaper')return {kind:k,wallpaper:v};
  if(k==='desktop')return {kind:k,desk:+v||1};
  if(k==='wait')return {kind:k,ms:+v||500};
  if(k==='agent')return v.trim()?{kind:k,prompt:v}:no('Say what your agent should do');
  if(k==='python')return v.trim()?{kind:k,code:v}:no('Write some Python first');
  if(!v)return no('Pick a tool');
  try{JSON.parse(S.args||'{}')}catch(e){return no('What you give the tool has to be JSON')}
  return {kind:'tool',tool:v,args:S.args||'{}'};
}

/* the four corners of the screen (15b-hotcorners.js) */
function shortcutCorners(){
  const list=[...HC_ACTIONS,...(AUTOMATIONS||[]).map(a=>['automation:'+a.id,'Shortcut: '+a.name]),...Object.keys(APPS).map(k=>['app:'+k,'Open '+APPS[k].title])].map(([value,label])=>({value,label}));
  const ms=kInput({type:'number',value:HOTCORNERS.delay,label:'Milliseconds before a corner fires',on:v=>{const n=Math.max(80,Math.min(800,+v||0));if(+v>=80){HOTCORNERS.delay=n;hcSave()}}});
  return kSec({title:'Hot corners',sub:'Rest the pointer in a corner of the screen.',actions:[kBtn('Put them back',hcReset,{size:'sm',kind:'quiet'})]},kCard({},
    kCheck('Corners are on',HOTCORNERS.enabled,v=>{HOTCORNERS.enabled=v;hcSave();hcCancel()}),
    kGrid(240,...HC_CORNERS.map(([c,label])=>kField(label.charAt(0).toUpperCase()+label.slice(1).toLowerCase(),kSelect(list,HOTCORNERS[c]||'',v=>{HOTCORNERS[c]=v;hcSave();toast(label+': '+hcLabel(v))}))),
      kField('Wait before it fires (ms)',ms)),
    kCheck('Scrolling on the empty desktop also opens apps (up) and widgets (down)',typeof deckScrollOn==='function'&&deckScrollOn(),v=>{try{localStorage.setItem('deck.scroll',v?'1':'0')}catch(e){}})));
}
