/* ================= Timeline: what was finished, made and started, day by day, on the kit =================
   Milestones and never every message: a run that ended, a file or a picture made, a space started
   (memory.timeline_add writes them). Each says what kind of thing it was with its mark, a run says what it was
   asked, a picture is shown, and a line opens to the door to it. Logs is every step; this is what came of them.

   Faces. GUI and SUI: this window. Phone: the same page in one column. TUI: `bento log` has the steps; the
   milestones are not drawn there. */
var TIMELINE={since:168,kind:'',sig:'',open:new Set()};
var TL_RANGE=[[24,'Today',' today'],[168,'This week',' this week'],[720,'This month',' this month'],[0,'All','']];
/* each kind: [the filter's word, its icon, its colour] */
var TL_KIND={run:['Finished','k_flag','#6d5bd0'],asset:['Made','image','#0284c7'],memory:['Learned','k_book','#16a34a'],app_version:['Apps','grid','#d97706'],
  conversation:['Chats','k_chat','#0f766e'],task:['Schedules','clock','#d97706'],space:['Spaces','layers','#db2777']};

async function renderTimeline(body,w){
  const top=kStack(),bar=kStack(),list=kStack();
  if(!w)w={};w.tlAt={top,bar,list};
  TIMELINE.sig='';
  if(!body.querySelector('[data-timeline]'))list.append(kText('Reading\u2026'));else list.append(...body.querySelectorAll('[data-timeline] .k-days'));
  const r=kRoot(kPage({},top,bar,list));r.dataset.timeline='';body.replaceChildren(r);
  await tlLoad(w);
  if(w.el)winTick(w,()=>tlLoad(w),15000,{key:'timeline',now:false});
}
/* the first moment of the range, on this clock: today means since midnight */
function tlFrom(){const d=new Date();d.setHours(0,0,0,0);return TIMELINE.since?Math.floor(d/1000)-(TIMELINE.since/24-1)*86400:0}
function tlSet(o){Object.assign(TIMELINE,o);refreshApp('timeline')}
async function tlLoad(w){
  const at=w.tlAt;if(!at||!at.list.isConnected)return;
  const q=new URLSearchParams({limit:'1000'}),sp=activeSpace(),from=tlFrom();
  if(sp)q.set('space',sp);if(from)q.set('since',String(from));
  let ev;try{ev=(await apiJSON('/api/timeline?'+q)).events||[]}catch(e){if(!TIMELINE.sig)at.list.replaceChildren(kNote('The timeline couldn\u2019t be read. '+(e.message||''),'err'));return}
  const sig=[sp,TIMELINE.since,TIMELINE.kind,ev.length,(ev[0]||{}).id].join('|');
  if(sig===TIMELINE.sig||!at.list.isConnected)return;TIMELINE.sig=sig;
  const kinds=[...new Set(ev.map(e=>e.kind))].filter(k=>TL_KIND[k]),shown=TIMELINE.kind?ev.filter(e=>e.kind===TIMELINE.kind):ev;
  at.top.replaceChildren(kHead({title:tlTitle(ev),sub:sp?'In '+spaceName(sp)+', and what belongs to every company. Press one to see more of it.':'Newest first. Press one to see more of it.'}));
  at.bar.replaceChildren(kBar({},kSeg(TL_RANGE.map(([v,label])=>({value:v,label})),TIMELINE.since,v=>tlSet({since:v})),
      kinds.length>1||TIMELINE.kind?kSeg([{value:'',label:'Everything'}].concat(kinds.concat(TIMELINE.kind&&!kinds.includes(TIMELINE.kind)?[TIMELINE.kind]:[]).map(k=>({value:k,label:TL_KIND[k][0]}))),TIMELINE.kind,v=>tlSet({kind:v})):null));
  if(!shown.length)return at.list.replaceChildren(kEmpty({icon:'clock',title:'Nothing here'+(TL_RANGE.find(r=>r[0]===TIMELINE.since)||['','',''])[2]+' yet',
    body:'When an agent finishes something, or a file or a picture is made, it stands here.',action:TIMELINE.since?kBtn('Show all of it',()=>tlSet({since:0,kind:''})):null}));
  const days=[];shown.forEach(e=>{const t=kDayName(e.ts);let g=days[days.length-1];if(!g||g.t!==t)days.push(g={t,ev:[]});g.ev.push(e)});
  at.list.replaceChildren(kDays(days.map(g=>({title:g.t,sub:kCount(g.ev.length,'thing','things'),kids:[kLog(g.ev.map(tlRow))]}))));
}
function tlMeta(e){try{return JSON.parse(e.meta||'{}')||{}}catch(x){return {}}}
/* the page's point: what was finished and what was made in the range */
function tlTitle(ev){
  const when=(TL_RANGE.find(r=>r[0]===TIMELINE.since)||TL_RANGE[3])[2],n=k=>ev.filter(e=>e.kind===k&&(k!=='run'||tlMeta(e).status==='ok')).length,run=n('run'),made=n('asset');
  const say=[run?'finished '+kSpell(run)+(run===1?' piece of work':' pieces of work'):'',made?'made '+kSpell(made)+(made===1?' thing':' things'):''].filter(Boolean).join(' and ');
  return say?'Your agents '+say+when+'.':ev.length?kSpell(ev.length).replace(/^./,c=>c.toUpperCase())+(ev.length===1?' thing':' things')+' happened'+when+'.':'Nothing was finished'+when+' yet.';
}
var TL_HOW={ok:'finished',partial:'finished part of its work',error:'couldn\u2019t finish',timeout:'ran out of time',cancelled:'was stopped',interrupted:'was cut short',skipped:'was skipped',budget:'ran out of budget'};
function tlRow(e){
  const m=tlMeta(e),k=TL_KIND[e.kind]||['','zap','#64748b'],row={when:logClock(e.ts),open:TIMELINE.open.has(e.id),onOpen:o=>{if(o)TIMELINE.open.add(e.id);else TIMELINE.open.delete(e.id)}};
  let icon=k[1];
  if(e.kind==='run'){
    const ref=String(e.title||'').replace(/ \u2014 [\w ]*$/,''),x=ref.match(/^(.*) \((\w+)\)$/)||['',ref,''],how=TL_HOW[m.status]||'ended',about=String(e.about||'').replace(/\s+/g,' ').trim(),short=about.length>130?about.slice(0,130).replace(/\s+\S*$/,'')+'\u2026':about;
    const flow=x[2]==='flow',who=flow?'The mission \u201c'+x[1].replace(/-/g,' ')+'\u201d':x[2]==='freetalk'?'A free talk':x[1].replace(/^./,c=>c.toUpperCase());
    row.text=who+' '+(m.status==='ok'&&x[2]==='audit'?'checked the work':m.status==='ok'&&x[2]==='review'?'looked the work over':how)+(short&&!/^(audit|review)$/.test(x[2])?': '+short:'')+(/[.!?\u2026]$/.test(short)&&short?'':'.');
    if(!flow&&x[2]!=='freetalk'&&!AVATARS.off)row.lead=kFace(avatarSrc(x[1]));
    row.more=()=>[about.length>130?kWords(e.about,true):null,m.steps?kCount(m.steps,'step','steps'):null,kBar({},kBtn('Open the run',()=>fgWatch(e.ref_id),{size:'sm'}))].filter(Boolean);
  }else if(e.kind==='asset'){
    const made={image:'a picture',video:'a video',audio:'a sound',doc:'a document'}[m.kind]||'a file';icon=m.kind==='image'?'image':m.kind==='audio'?'volume':m.kind==='video'?'camera':'k_book';
    row.text='Made '+made+': '+(e.title||'no title')+'.';
    if(m.kind==='image'&&e.ref_id)row.pic=kPhoto('/api/assets/'+encodeURIComponent(e.ref_id)+'/file',e.title);
    row.more=()=>[kBar({},kBtn('Open in the gallery',()=>{openApp('gallery');setTimeout(()=>{if(typeof galOpen==='function')galOpen(e.ref_id)},250)},{size:'sm'}))];
  }else if(e.kind==='space'){
    row.text='Started the space '+String(e.title||'').replace(/^Space '(.*)' created$/,'\u201c$1\u201d')+'.';
    row.more=()=>[kBar({},kBtn('Open Companies',()=>openApp('spaces'),{size:'sm'}))];
  }else row.text=String(e.title||k[0]||e.kind);
  if(!row.lead)row.lead=kMark(icon,k[2],'sm');
  return row;
}
