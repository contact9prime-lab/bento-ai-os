/* ================= Permissions: what happened (the ledger) =================
   Logs answer "what happened on this machine". This answers "who was allowed to do what, arriving which
   way, and under which rule". Every decision the gate makes is one row (memory.audit_add), and each row
   here is that row in words: names for ids, where it came from, the chat that asked (ledgerwords.py).
   The ids, the rule and the exact resource are under each line. Counts and list always use one filter.
   Drawn inside Permissions (20a-permviews.js). TUI: `bento audit`. `var`: see 25a-gallery.js. */
var audFilter={effect:'',action:'',principal_kind:'',surface:'',q:'',since:24,here:false};
var AUD={rows:[],sum:{},sig:'',show:60,t:null,checked:''};
var AUD_KINDS=['user','app','subagent','flow','team','peer','client','council','system'];
var AUD_WAYS=[['gui','The desktop'],['tui','The terminal'],['telegram','Telegram'],['whatsapp','WhatsApp'],['api','An app'],['task','A schedule'],['webhook','A webhook'],['team','A linked team'],['netwatch','The connection watcher']];

/* The ledger is hash-chained (memory.audit_verify); this asks the server to walk it.
   Admin-only on a machine with accounts, and the refusal says so. */
async function audVerify(btn){
  if(btn)btn.disabled=true;
  try{
    const v=await apiJSON('/api/audit/verify');
    if(v.ok){AUD.checked='Checked just now: all '+(v.checked||0).toLocaleString()+' rows are as they were written.';permPaint()}
    else ledgerFixOpen('');   // what changed, and the way back when there is one (19b-ledgerfix.js)
  }catch(e){toast('The ledger couldn’t be checked. '+(e.message||e),{kind:'err'})}
  finally{if(btn)btn.disabled=false}
}
async function audLoad(){
  const qs=new URLSearchParams({limit:'400'});
  Object.entries(audFilter).forEach(([k,v])=>{if(v&&k!=='here')qs.set(k,k==='since'?String(Math.floor(Date.now()/1000-v*3600)):v)});
  // Every space unless you narrow it to the one you're in, and the counts above use the same
  // filter as the list (they did not, and "2 denied" sat over an empty list).
  const sp=audFilter.here&&typeof activeSpace==='function'?activeSpace():'';
  if(sp)qs.set('space',sp);
  const since=audFilter.since?Math.floor(Date.now()/1000-audFilter.since*3600):0;
  const [d,sum]=await Promise.all([apiJSON('/api/audit?'+qs).catch(e=>({entries:[],error:e.message||String(e)})),
    apiJSON('/api/audit/summary?since='+since+(sp?'&space='+encodeURIComponent(sp):'')).catch(()=>({effects:{}})),pfStages()]);
  // "refused" or "asked" means decisions: a rule written as a refusal is a change, not one of them
  AUD.rows=(d.entries||[]).filter(a=>!audFilter.effect||!audChange(a));AUD.sum=sum||{};AUD.error=d.error||'';
  const sig=AUD.rows.length+'|'+((AUD.rows[0]||{}).id||'')+'|'+((AUD.rows[0]||{}).outcome||'')+JSON.stringify(AUD.sum.effects||{});
  const news=sig!==AUD.sig;AUD.sig=sig;return news;
}
async function audTick(){if(PERM.tab==='ledger'&&!AUD.busy){AUD.busy=true;try{if(await audLoad()&&PERM.tab==='ledger')permPaint()}finally{AUD.busy=false}}}
async function audSet(k,v){audFilter[k]=v;AUD.show=60;await audLoad();permPaint()}
function audRange(h){return audSet('since',h)}
function audSearch(v){clearTimeout(AUD.t);audFilter.q=v;AUD.t=setTimeout(()=>audSet('q',v),220)}
function audChange(a){return String(a.action||'').startsWith('grant.')}

function audView(){
  const f=audFilter,s=AUD.sum,e=s.effects||{},n=(e.allow||0)+(e.ask||0)+(e.deny||0),when={1:'in the last hour',24:'in the last day',168:'in the last week',720:'in the last 30 days',0:'since the start'}[f.since];
  const other=[f.principal_kind,f.surface].filter(Boolean).length,space=typeof activeSpace==='function'&&activeSpace();
  const seg=(v,l,c)=>({value:v,label:l+(c?' '+c.toLocaleString():'')});
  const kids=[kHead({title:n?kCount(n,'decision ','decisions ').replace(/^\d+/,x=>(+x).toLocaleString())+when+', '+(e.deny?(e.deny===1?'one':e.deny.toLocaleString())+' refused.':'none refused.'):'Nothing was decided '+when+'.',
      sub:'Every step an agent, an app or a mission takes is written down here as it’s decided.',actions:[kBtn('Check nothing was changed',ev=>audVerify(ev.currentTarget),{title:'Each row is tied to the one before it, so an edited or deleted row shows'})]}),
    AUD.checked?kNote(AUD.checked,'ok'):null,AUD.error?kNote('The list couldn’t be read. '+AUD.error,'warn'):null,
    kCard({sunk:true},kBar({},kSearch('Find a name, a file or a reason',f.q,v=>{if(v!==audFilter.q)audSearch(v)}),
        kSeg([[1,'Hour'],[24,'Day'],[168,'Week'],[720,'Month'],[0,'All']].map(([value,label])=>({value,label})),f.since,audRange),
        kSeg([seg('','All'),seg('allow','Allowed',e.allow),seg('ask','Asked',e.ask),seg('deny','Refused',e.deny)],f.effect,v=>audSet('effect',v))),
      kFold('Narrow it more'+(other||f.here?' ('+(other+(f.here?1:0))+')':''),{open:!!other||f.here},kBar({},
        kField('Who',kSelect([{value:'',label:'Anybody'},...AUD_KINDS.map(k=>({value:k,label:{council:'The council',system:'Bento itself',peer:'A shared key',pool:'The community'}[k]||PM_KIND[k]||k}))],f.principal_kind,v=>audSet('principal_kind',v))),
        kField('Came from',kSelect([{value:'',label:'Anywhere'},...AUD_WAYS.map(([value,label])=>({value,label}))],f.surface,v=>audSet('surface',v)))),
        space?kCheck('Only what happened in '+spaceName(space),f.here,on=>audSet('here',on)):null))];
  const top=(s.top_denied||[]).slice(0,5);
  if(top.length&&!f.effect&&!f.q)kids.push(kFold('Refused most',{},kList(top.map(t=>kRow({title:audDoes(t).replace(/^./,c=>c.toUpperCase()),sub:t.resource,meta:[kChip(kCount(t.n,'time','times'))]})))));
  if(!AUD.rows.length)kids.push(kEmpty({icon:'shield',title:f.q||f.effect||other?'Nothing matches that':'Nothing yet',body:f.q||f.effect||other?'Try a longer time, or clear what you typed.':'The first thing an agent does is the first line here.'}));
  // a day at a time, newest first
  let day='',box=null;
  let i=0,drawn=0;
  for(;i<AUD.rows.length&&drawn<AUD.show;i++,drawn++){
    const a=AUD.rows[i],d=audDay(a.ts);if(d!==day){day=d;box=[];kids.push([d,box])}
    // switching a mission on or setting up a company writes a whole run of rules: one line, with each of them under it
    let j=i;while(!f.q&&j<AUD.rows.length&&audChange(AUD.rows[j])&&audDay(AUD.rows[j].ts)===d)j++;
    if(j-i>3){const run=AUD.rows.slice(i,j).map(audRow);box.push({when:run[0].when,text:(j-i)+' rules changed.',more:run.map(r=>r.text)});i=j-1}else box.push(audRow(a));
  }
  const out=kids.map(k=>Array.isArray(k)?kSec({title:k[0]},kLog(k[1])):k);
  if(i<AUD.rows.length)out.push(kBar({},kBtn('Show more',()=>{AUD.show+=120;permPaint()})));
  return out;
}
function audDay(ts){const t=new Date((ts||0)*1000),now=new Date();return t.toDateString()===now.toDateString()?'Today':t.toDateString()===new Date(now-864e5).toDateString()?'Yesterday':t.toLocaleDateString([],{weekday:'long',day:'numeric',month:'long'})}
function audDoes(a){const said=a.said||{};return pmDoes({action:a.action,resource:a.action==='tool.use'||String(a.action||'').startsWith('fs.')?a.resource:said.resource||a.resource})}
/* one row in words. A rule that was written or taken back is a change ('changed'), never an answer */
function audRow(a){
  const sd=a.said||{},who=a.principal_kind==='user'?(a.rule==='person'||audChange(a)?'You':pmWho('user')):a.principal_kind==='app'||!sd.who?pmWho(a.principal_kind,a.principal_id):sd.who.replace(/ \((app|specialist|mission)\)$/,'');
  let text,tone='';
  if(audChange(a)){
    const m=/^([a-z]+):(\S*)\s+(\S+)\s*(.*)$/.exec(String(a.resource||''));
    const line=m?pmWho(m[1],m[2].replace(/^\*$/,''))+' '+pmLine({action:m[3],resource:m[4],effect:a.effect}):sd.resource||a.resource||'';
    text=(a.action==='grant.revoke'?'A rule was taken back: ':'A rule changed: ')+line+'.';
  }else{
    const does=audDoes(a);
    text=a.rule==='person'&&a.principal_kind==='user'?'You: '+does+'.':a.effect==='deny'?who+' was not allowed to '+does+'.':a.effect==='ask'?who+' asked to '+does+'. '+permEnded(a)[0]+'.':who+' was allowed to '+does+(a.outcome==='error'?', and it failed.':'.');
    tone=a.effect==='deny'?'err':a.effect==='ask'?'warn':'';
  }
  const reason=sd.reason||a.reason||'',chat=sd.chat;
  const more=[reason?reason.charAt(0).toUpperCase()+reason.slice(1):'',chat?'In the chat “'+chat.title+'”'+(chat.asked?', after you wrote: “'+chat.asked+'”':'')+'.':'',
    'Came from '+(sd.where||a.surface||'Bento itself')+(sd.for?', '+sd.for:'')+(a.stage?'. Decided at “'+pfStage(a.stage)+'”':'')+(a.duration_ms?', took '+(a.duration_ms<1000?a.duration_ms+' ms':(a.duration_ms/1000).toFixed(1)+' s'):'')+'.',
    a.machine?'A program the machine started, not an account.':'',!audFilter.here&&a.space_id&&typeof spaceName==='function'?'In '+spaceName(a.space_id)+'.':'',a.detail?String(a.detail).slice(0,300):''].filter(Boolean);
  more.push(kEl('div','k-hint',(a.action||'')+'  '+(a.resource||'')+(a.rule?'  rule '+a.rule:'')));
  return {when:new Date((a.ts||0)*1000).toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'}),text,tone,more,act:kBar({},chat?kBtn('Open the chat',()=>audChat(chat.id),{size:'sm'}):null,a.stage?kBtn('See how it was decided',()=>audPath(a),{size:'sm'}):null)};
}
function audChat(cid){openApp('chat');setTimeout(()=>{if(typeof openConv==='function')openConv(cid)},200)}
/* the steps, with this row's path lit (20b-permflow.js) */
function audPath(a){PF.trace=null;PF.pick=a;PERM.tab='flow';const had=typeof winsOf==='function'&&winsOf('permissions').length;openApp('permissions');if(had)refreshApp('permissions')}
