/* ================= Permissions: how a request is decided =================
   The gate (policy.PDP._decide) takes the same steps every time and stops at the first one that answers. This
   page draws them in order, so somebody can see WHERE a thing was allowed, asked or refused:
   - the steps, each with how many of the last day's decisions it made
   - Try a request: a pretend one, traced through the steps (/api/policy/trace, nothing runs or is recorded)
   - the latest decisions, each one tap from its own path.
   The steps and their words come from the server (policy.STAGES), never a second list on the page.
   TUI: `bento grants why <who> <tool> [detail]`. SUI: the same page. `var` state: the bundle's TDZ rule. */
var PF={stages:null,recent:[],counts:{},trace:null,pick:null,
  who:'user:',tool:'run_command',detail:'',surface:'gui',web:false,busy:false};

async function pfStages(){if(!PF.stages)try{PF.stages=(await apiJSON('/api/policy/stages')).stages||null}catch(e){}}
async function pfLoad(){
  const since=Math.floor(Date.now()/1000-24*3600);
  const [au]=await Promise.all([apiJSON('/api/audit?limit=400&since='+since).catch(()=>({entries:[]})),pfStages()]);
  const rows=(au.entries||[]).filter(a=>a.stage);
  PF.recent=rows.slice(0,8);
  if(PF.pick&&!PF.recent.some(x=>x.id===PF.pick.id))PF.recent.unshift(PF.pick);
  PF.counts={};rows.forEach(a=>{PF.counts[a.stage]=(PF.counts[a.stage]||0)+1});
}
function pfStage(k){return ((PF.stages||[]).find(s=>s.key===k)||{}).label||k}
function pfWord(e){return {allow:'Allowed',ask:'Asks you',deny:'Refused'}[e]||e}
function pfTone(e){return e==='deny'?'err':e==='ask'?'warn':'ok'}

function permFlow(){
  if(!(PF.stages||[]).length)return [kHead({title:'How a request is decided.'}),kText('The steps couldn’t be read. Bento may be starting up.'),kBar({},kBtn('Try again',()=>refreshApp('permissions')))];
  const path=PF.trace||PF.pick,at=path?PF.stages.findIndex(s=>s.key===path.stage):-1;
  const steps=kGate(PF.stages.map((s,i)=>({title:s.label,sub:s.about,state:at<0?'':i<at?'done':i===at?'now':'off',tone:i===at?pfTone(path.effect):'',
    side:i===at?pfWord(path.effect):at<0&&PF.counts[s.key]?String(PF.counts[s.key]):'',hint:i===at?'':'Decided here in the last day'})));
  const side=kStack(path?pfWhy():null,pfTry(),
    kSec({title:'The latest decisions',sub:'Press one to see its path.'},PF.recent.length?kList(PF.recent.map(a=>kRow({title:pmWho(a.principal_kind,a.principal_id)+': '+pmDoes(a),sub:pfWord(a.effect)+' at “'+pfStage(a.stage)+'”, '+pmWhen(a.ts||0),
      noChev:true,on:()=>{PF.trace=null;PF.pick=PF.pick&&PF.pick.id===a.id?null:a;permPaint();pfShow()}}))):kText('Nothing was decided in the last day.')));
  return [kHead({title:'How a request is decided.',sub:'Every request goes down these steps, in this order, and stops at the first one that has an answer.'}),kAside(steps,side,440)];
}
/* the answer may be above what was pressed, or under the steps on a narrow page: bring it into view */
function pfShow(){const d=permBox('[data-pf-why]');if(d)d.scrollIntoView({block:d.closest('.k').clientWidth<1000?'center':'nearest'})}

function pfTry(){
  const ps=[{kind:'user',id:'',label:agentName()},...(PERM.opts.principals||[])];
  const tools=((PERM.opts.resources||{})['tool.use']||[]).map(r=>r.label);
  if(tools.length&&!tools.includes(PF.tool))PF.tool=tools[0];
  const say=t=>pmToolPick(t)+(pmToolPick(t).toLowerCase()===t.replace(/_/g,' ')?'':' ('+t+')');
  const opts=tools.map(t=>({value:t,label:say(t)})).sort((a,b)=>a.label.localeCompare(b.label));
  return kCard({title:'Try a request',sub:'Nothing runs and nothing is written down.'},
    kField('Who',kSelect(ps.map(p=>({value:p.kind+':'+p.id,label:(p.label||p.id)+', '+(PM_KIND[p.kind]||p.kind).toLowerCase()})),PF.who,v=>{PF.who=v})),
    kField('Wants to',kSelect(opts,PF.tool,v=>{PF.tool=v})),
    kField('On what',kInput({value:PF.detail,placeholder:'A command, a file or an address',on:v=>{PF.detail=v},enter:pfTrace})),
    kField('Coming from',kSelect(PERM_SURFACES.map(s=>({value:s,label:PERM_SURF_WORDS[s]})),PF.surface,v=>{PF.surface=v})),
    kCheck('It has just read a page from outside',PF.web,on=>{PF.web=on}),
    kBar({},kBtn('See what happens',pfTrace,{kind:'primary',disabled:PF.busy})));
}

/* what decided it, why, and the door to change it */
function pfWhy(){
  const t=PF.trace,a=PF.pick,x=t||a,eff=x.effect,stage=x.stage,said=(a&&a.said)||{};
  const who=t?pmWho(PF.who.split(':')[0],PF.who.split(':').slice(1).join(':')):pmWho(a.principal_kind,a.principal_id);
  const reason=(t?t.reason:said.reason||a.reason)||{allow:'Nothing stopped it.',ask:'You’re asked first.',deny:'It was refused.'}[eff]||'';
  const gid=t?(t.grant&&t.grant.id):(/^[0-9a-f]{12}$/.test(a.rule||'')?a.rule:''),g=(t&&t.grant)||PERM.grants.find(r=>r.id===gid);
  const door=(label,on)=>kBtn(label,on,{size:'sm'});
  const acts=gid?[g&&g.action?door('Open the rule',()=>pmRuleSheet(PERM.grants.find(r=>r.id===gid)||g)):null,door('Take the rule back',()=>permRevoke(gid))]
    :({default:()=>[door('Always allow it',()=>pfAttach('allow')),door('Always refuse it',()=>pfAttach('deny'))],
      reach:()=>[door('Change what it can reach',()=>placeSettings('executors')())],
      folders:()=>[door('The company’s folders',()=>{openApp('office');setTimeout(()=>officeCompany(true),300)})],
      ethics:()=>[door('Ethics settings',()=>placeSettings('permissions','Ethics')())],
      channel:()=>[door('Channel settings',()=>placeSettings('channels')())],
      rate:()=>[door('See what’s in quarantine',()=>permTab('quarantine'))],
      paused:()=>[door('Open Oversight',()=>openApp('oversight'))],
      team:()=>[door('Who may ask whom',()=>placeSettings('agent')())]}[stage]||(()=>[]))();
  const c=kCard({title:pfWord(eff)+' at “'+pfStage(stage)+'”',sub:who+' wanted to '+pmDoes(t?{action:t.action,resource:t.resource}:a)+(a?', '+pmWhen(a.ts||0):''),
      side:kChip(pfWord(eff),pfTone(eff)),body:reason.charAt(0).toUpperCase()+reason.slice(1)},
    g&&g.action?kText('The rule: '+pmLine(g)+'. '+pmFrom(g)+'.'):null,stage==='ethics'?kText('No rule and no setting for how much they ask reaches past this step.'):null,
    kBar({},acts),
    kFold('Exactly what was asked',{},kCode((x.action||'')+'\n'+(x.resource||'')),kText(t?'Risk: '+t.risk+(t.autonomy?', asks: '+t.autonomy:''):'Came from '+(said.where||a.surface||'Bento itself')+(a.rule?', rule '+a.rule:'')+'.')));
  c.dataset.pfWhy='1';return c;
}

async function pfTrace(){
  if(PF.busy)return;PF.busy=true;
  const [kind,...rest]=PF.who.split(':');
  try{
    PF.trace=await apiJSON('/api/policy/trace',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({principal_kind:kind,principal_id:rest.join(':'),tool:PF.tool,
        detail:PF.detail,surface:PF.surface,after_web:PF.web})});
    PF.pick=null;
  }catch(e){toast(e.message||String(e),{kind:'err'})}
  PF.busy=false;permPaint();pfShow();
}

/* Always allow or refuse it: for your own agent the rule is written here; for anybody else the page that
   writes a rule opens, filled in, because a rule for one of them is worth reading first */
async function pfAttach(effect){
  const t=PF.trace,a=PF.pick;
  const kind=t?PF.who.split(':')[0]:a.principal_kind,id=t?PF.who.split(':').slice(1).join(':'):(a.principal_id||'');
  const action=t?t.action:a.action,res=t?t.resource:a.resource;
  if(kind==='user'&&!id){
    if(!await osConfirm((effect==='deny'?'Always refuse this?':'Always allow this?'),agentName()+' '+pmLine({action,resource:res,effect})+'.',{confirmText:effect==='deny'?'Always refuse':'Always allow'}))return;
    PF.trace=null;PF.pick=null;
    return permSend('/api/grants','POST',{principal_kind:'user',principal_id:'',action,resource:res,effect,note:'written from how a request is decided'},effect==='deny'?'Refused from now on':'✓ Allowed from now on');
  }
  PERM.att={who:kind+':'+id,action,effect,custom:res};permTab('attach');
}
