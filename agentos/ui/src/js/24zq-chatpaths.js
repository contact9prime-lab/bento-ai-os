/* ================= The paths of a chat ==========================================================================
   Asked for as "the X-ray tree can allow to move back to another version and do something else from the previous version, and you
   can compare apples to oranges, like the GitHub branch but in the chat". An X-ray takes one answer apart; this is the same look
   one level up: the whole chat, every way it took, drawn as a tree you can stand anywhere on.

   Three things to do, and each says what it does in a word: Go from here (what you ask next is another way; what came after is kept),
   Carry on here (that way again, where it ended), Compare (two of them side by side, with the app as it was on each). The app
   follows: chatpaths.py puts it back to the version it had there.

   It stands where an X-ray stands: beside the chat, in the Stage's window, or full on a phone (24lb). It decides nothing: the tree,
   the names and what may be combined are chatpaths.view and compare. Text nodes only, every word in it is somebody's message.
   TUI: `bento paths`. */
var CPATHS={cid:'',d:null,sel:'',cmp:null,c:null,say:'',seq:0,me:Math.random().toString(36).slice(2,10)};
var CPATH_HUES=[275,160,40,335,215,100,300,60];
function cpUrl(cid,x){return '/api/conversations/'+encodeURIComponent(cid)+'/paths'+(x||'')}
function cpColor(lane){return 'oklch(62% .15 '+CPATH_HUES[lane%CPATH_HUES.length]+')'}
function cpShown(){return !!(typeof STAGE!=='undefined'&&STAGE.cur&&STAGE.cur.paths&&STAGE.tab==='now'&&stageBody())}
function cpWays(n){return n===1?'one way':kSpell(n)+' ways'}
function cpCap(s){return s.charAt(0).toUpperCase()+s.slice(1)}

/* open it for a chat, beside that chat when there is room. `sel` is the turn to have open */
async function chatPathsOpen(cid,from,sel){
  cid=cid||currentConv;if(!cid)return toast('Say something first. Every answer is then a place you can come back to.');
  let d;try{d=await apiJSON(cpUrl(cid))}catch(e){return toast(e.message||String(e),{kind:'err'})}
  if(!d.turns.length)return toast('Say something first. Every answer is then a place you can come back to.');
  Object.assign(CPATHS,{cid,d,sel:sel||'',cmp:null,c:null,say:''});
  STAGE.cur={cid,answer_to:'paths:'+cid,question:d.title||'',parent:null,deeper:{},versions:[],xray:{conversation:cid},paths:true};
  STAGE.scenes=[{id:'paths',seq:1,scene:{kind:'paths'}}];STAGE.at=0;STAGE.tab='now';STAGE.held=Date.now()+600000;STAGE.playing=false;
  if(stageBeside(from||feed))return stagePaint();
  const w=WM.wins.get('stage');if(w){focusWin(w);stagePaint()}else openApp('stage');
}
async function chatPathsRead(){
  const cid=CPATHS.cid,seq=++CPATHS.seq;let d;try{d=await apiJSON(cpUrl(cid))}catch(e){return}
  if(seq!==CPATHS.seq||cid!==CPATHS.cid)return;
  CPATHS.d=d;if(CPATHS.cmp)return cpCompare(CPATHS.cmp[0],CPATHS.cmp[1],true);
  if(cpShown())stagePaint();
}
/* the chat moved, on this screen or another, or an answer came */
function chatPathsNews(ev){
  if(ev.conversation_id===CPATHS.cid&&cpShown())chatPathsRead();
  if(ev.type==='chat_paths'&&ev.by!==CPATHS.me&&ev.do!=='name'&&ev.conversation_id===currentConv&&feed&&!running)openConv(currentConv);
  else if(ev.conversation_id===currentConv)chatPathsBar(currentConv);
}

/* ---- moving ---- */
async function cpDo(cid,body){
  try{return await apiJSON(cpUrl(cid),{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...body,by:CPATHS.me})})}
  catch(e){toast(e.message||String(e),{kind:'err'});return null}
}
/* what the move did to the app, said once */
function chatPathApp(cid,a){
  if(!a)return;
  if(a.stays)toast(a.name+' was changed somewhere else since, so it stays as it is.',{label:'Put it back anyway',ms:12000,go:async()=>{const d=await cpDo(cid,{do:'app',id:a.id});if(d)toast('\u2713 '+a.name+' is as it was there')}});
  else toast('\u2713 '+a.name+' is as it was there, version '+a.version);
}
async function cpMove(cid,what,turn){
  if(cid===currentConv&&chatBusy())return;
  const d=await cpDo(cid,{do:what,turn});if(!d)return;
  CPATHS.sel='';CPATHS.cmp=null;CPATHS.c=null;
  if(!feed||!stageIsBeside()&&cpShown())openApp('chat');
  await openConv(cid);chatPathApp(cid,d.app);
  if(CPATHS.cid===cid&&cpShown())await chatPathsRead();
  if(what==='go'&&input&&!document.body.classList.contains('dev-mobile'))input.focus();
}
/* the button under an answer in the chat */
async function chatPathGo(mid){
  if(!mid)return toast('Wait a moment, this answer is still being saved.');
  await cpMove(currentConv,'go',mid);
}

/* ---- in the chat: which way it is on ---- */
async function chatPathsBar(cid,d){
  const btn=$('#pathbtn'),box=$('#composer');if(!btn||!box)return;
  const none=()=>{btn.hidden=true;const b=$('#pathband');if(b)b.remove()};
  if(!cid)return none();
  if(d&&!Object.keys(d.versions||{}).length)return none();
  let v;try{v=await apiJSON(cpUrl(cid))}catch(e){return none()}
  if(cid!==currentConv||!btn.isConnected)return;
  const kept=v.paths.filter(p=>!p.new),here=v.paths.find(p=>p.new);
  if(v.many<2)return none();
  btn.hidden=false;btn.replaceChildren(kIc('k_git',14),sEl('b','',String(kept.length+(here?1:0))),sEl('span','w','ways'));
  const on=v.paths.find(p=>p.on);btn.title=(here?'You are starting another way':on?'You\u2019re on \u201c'+on.name+'\u201d':'The ways this chat took')+'. See them all';btn.setAttribute('aria-label',btn.title);
  let b=$('#pathband');if(b)b.remove();
  if(!here)return;
  const last=kept.filter(p=>p.end!==here.end).pop();
  b=kInline(kText('What you ask next starts another way from here. What came after is kept.'),kBar({},
    last?kBtn('Go back to \u201c'+last.name+'\u201d',()=>cpMove(cid,'switch',last.end),{size:'sm',kind:'quiet'}):null,kBtn('See the ways',()=>chatPathsOpen(cid,feed),{size:'sm'})));
  b.id='pathband';box.insertBefore(b,$('#combox'));
}

/* ---- the drawing ---- */
function chatPathsPaint(main){
  const d=CPATHS.d,cid=CPATHS.cid,old=main._sc||0,r=sEl('div','cpt');main.append(r);r.dataset.paths=cid;
  if(CPATHS.cmp)return cpComparePaint(r);
  const kept=d.paths.filter(p=>!p.new),here=d.paths.find(p=>p.new),on=here||d.paths.find(p=>p.on);
  const root=kRoot(kPage({},
    kHead({say:true,eyebrow:d.title||'This chat',title:kept.length<2&&!here?'One way so far.':cpCap(cpWays(kept.length))+(here&&kept.length<2?' so far, and a new one starts here.':' through this chat.'),
      sub:kept.length<2&&!here?'Press any answer to go back to it and try something else. What you have now is kept.':here?'What you ask next in the chat is another way. Nothing is lost.':on?'You\u2019re on \u201c'+on.name+'\u201d.':''}),
    kept.length>1||here?cpGrid(kept.map(p=>cpCard(p,cid,!here&&p.on))):null,cpTree(d,cid)));
  r.append(root);
}
function cpGrid(cards){const g=sEl('div','cpt-ways');g.append(...cards);return g}
function cpPic(a){const f=sEl('div','cpt-shot');f.append(kAppPic({id:a.id,name:a.name,icon:(APPS['ua_'+a.id]||{}).icon,version:a.version}));return f}
function cpCard(p,cid,on){
  const pic=p.app?kAppPic({id:p.app.id,name:p.app.name,icon:(APPS['ua_'+p.app.id]||{}).icon,version:p.app.version}):null;
  const edit=kBtn('',()=>cpRename(p,cid),{size:'sm',kind:'quiet',icon:'k_edit',title:'Give it another name'});edit.setAttribute('aria-label',edit.title);
  const c=kCard({pic,title:p.name,sub:[kCount(p.turns,'question','questions'),p.app?p.app.name+' v'+p.app.version:''].filter(Boolean).join(' \u00b7 '),mark:pic?null:{icon:'k_git',tint:cpColor(p.lane)},side:edit},
    kBar({},...(on?[kChip('You\u2019re here','acc')]:[kBtn('Carry on here',()=>cpMove(cid,'switch',p.end),{size:'sm'}),kBtn('Compare',()=>cpWith(p.end),{size:'sm',kind:'quiet'})])));
  c.classList.add('cpt-way');c.dataset.way=p.key;c.style.setProperty('--lane',cpColor(p.lane));return c;
}
function cpRename(p,cid){
  const i=kInput({value:p.name,label:'What to call it'});
  const s=kSheet({title:'Name this way',actions:[kBtn('Save',async()=>{const v=i.value.trim();const d=await cpDo(cid,{do:'name',key:p.key,name:v});if(d){s.close();chatPathsRead();chatPathsBar(currentConv)}},{kind:'primary'})]},kField('Name',i));
  i.focus();i.select();
}
/* where the chat stands: the last turn that is on */
function cpStand(){const t=CPATHS.d.turns.filter(x=>x.on);return t.length?t[t.length-1].id:''}
/* hold this one against where you are; standing on it, against the other way */
function cpWith(id){
  const me=cpStand(),t=CPATHS.d.paths.filter(p=>!p.new);
  const other=id!==me?me:(t.filter(p=>p.end!==id).pop()||{}).end;
  if(!other||other===id)return toast('There is only this way so far. Go back to an answer and try another.');
  cpCompare(id===me?other:id,me);
}

/* the tree: a row for every question, and the lines drawn over what the rows turned out to be */
function cpTree(d,cid){
  const box=sEl('div','cpt-tree'),svg=document.createElementNS('http://www.w3.org/2000/svg','svg');svg.setAttribute('class','cpt-lines');svg.setAttribute('aria-hidden','true');
  const lanes=Math.min(d.lanes,10);box.style.setProperty('--lanes',lanes);box.append(svg);
  const me=cpStand(),rows={},wide=lanes>6?11:16;
  d.turns.forEach(t=>{const r=cpRow(t,d,cid,me);rows[t.id]=r;box.append(r)});
  const draw=()=>{
    if(!box.isConnected)return;
    svg.replaceChildren();svg.setAttribute('height',box.scrollHeight);svg.setAttribute('width',lanes*wide+16);
    const x=l=>12+Math.min(l,9)*wide,y=id=>rows[id].offsetTop+20,put=(tag,a)=>{const e=document.createElementNS('http://www.w3.org/2000/svg',tag);Object.entries(a).forEach(([k,v])=>e.setAttribute(k,v));svg.append(e);return e};
    const by=Object.fromEntries(d.turns.map(t=>[t.id,t]));
    [...d.turns].sort((a,b)=>a.on-b.on).forEach(t=>{const u=by[t.before];if(!u)return;
      const x0=x(u.lane),y0=y(u.id),x1=x(t.lane),y1=y(t.id);
      put('path',{d:x0===x1?`M${x0} ${y0}V${y1}`:`M${x0} ${y0}C${x0} ${y0+22} ${x1} ${y0+10} ${x1} ${y0+34}V${y1}`,fill:'none',stroke:cpColor(t.lane),'stroke-width':t.on?3:1.75,'stroke-linecap':'round',opacity:t.on?1:.5})});
    d.turns.forEach(t=>{const c=cpColor(t.lane),here=t.id===me;
      if(here)put('circle',{cx:x(t.lane),cy:y(t.id),r:10,fill:'none',stroke:c,'stroke-width':2,opacity:.55});
      put('circle',{cx:x(t.lane),cy:y(t.id),r:t.made?6:5,fill:t.on?c:'var(--bg)',stroke:c,'stroke-width':2})});
  };
  requestAnimationFrame(draw);const ro=new ResizeObserver(()=>{if(!box.isConnected)ro.disconnect();else draw()});ro.observe(box);
  return box;
}
function cpRow(t,d,cid,me){
  const open=CPATHS.sel===t.id,r=sEl('div','cpt-row'+(t.on?' on':'')+(open?' open':''));r.dataset.turn=t.id;r.style.setProperty('--lane',cpColor(t.lane));
  const b=sEl('button','cpt-q');b.type='button';b.setAttribute('aria-expanded',String(open));
  const end=d.paths.find(p=>p.end===t.id&&!p.new);
  b.append(sEl('b','',t.q||'\u2026'));if(t.a&&!open)b.append(sEl('span','cpt-a',t.a));
  b.onclick=()=>{CPATHS.sel=open?'':t.id;stagePaint()};r.append(b);
  const tags=[t.id===me?kChip('You\u2019re here','acc'):null,t.made&&t.app?kChip(t.app.name+' v'+t.app.version):null,...t.files.slice(0,2).map(f=>kChip(f)),end&&d.many>1&&t.id!==me?kChip('End of \u201c'+end.name+'\u201d'):null].filter(Boolean);
  if(tags.length){const g=sEl('div','cpt-tags k');g.append(...tags);r.append(g)}
  if(open){
    const pic=t.app?cpPic(t.app):null,body=sEl('div','cpt-more k');
    if(t.more)body.append(kWords(t.more));
    if(pic){body.append(pic,kText(t.app.name+' as it was here, version '+t.app.version+'.'))}
    body.append(kBar({},t.id===me?null:end?kBtn('Carry on here',()=>cpMove(cid,'switch',t.id),{size:'sm',kind:'primary',icon:'k_git'}):kBtn('Go from here',()=>cpMove(cid,'go',t.id),{size:'sm',kind:'primary',icon:'k_git',title:'What you ask next is another way. What came after is kept.'}),
      kBtn('Compare',()=>cpWith(t.id),{size:'sm'}),t.on&&!t.by_bento?kBtn('X-ray',()=>stageXray({conversation:cid,answer_to:t.id},'X-ray \u00b7 '+t.q),{size:'sm',kind:'quiet',title:'Take this answer apart'}):null));
    r.append(body);
  }
  return r;
}

/* ---- two of them side by side ---- */
async function cpCompare(a,b,soft){
  let c;try{c=await apiJSON(cpUrl(CPATHS.cid,'/compare?'+new URLSearchParams({a,b})))}catch(e){CPATHS.cmp=null;CPATHS.c=null;stagePaint();return soft?null:toast(e.message||String(e),{kind:'err'})}
  if(!CPATHS.cmp||CPATHS.cmp[0]!==a||CPATHS.cmp[1]!==b)CPATHS.say='';
  CPATHS.cmp=[a,b];CPATHS.c=c;if(cpShown())stagePaint();
}
function cpName(s){return s.end&&s.path?s.path:s.turn.q.slice(0,60)||s.path}
function cpComparePaint(r){
  const c=CPATHS.c,cid=CPATHS.cid,me=cpStand(),S=[c.a,c.b];
  const pick=i=>{const opts=[...CPATHS.d.paths.filter(p=>!p.new).map(p=>({value:p.end,label:p.name}))];if(!opts.some(o=>o.value===S[i].turn.id))opts.unshift({value:S[i].turn.id,label:cpName(S[i])});
    const s=kSelect(opts,S[i].turn.id,v=>{const n=[...CPATHS.cmp];n[i]=v;if(n[0]===n[1])n[1-i]=S[i].turn.id;cpCompare(n[0],n[1])});s.setAttribute('aria-label',i?'The other one':'One of the two');return s};
  const sides=sEl('div','cpt-two');
  S.forEach((s,i)=>{const col=sEl('div','cpt-side'),here=s.turn.id===me;col.dataset.side=i?'b':'a';col.style.setProperty('--lane',cpColor(s.turn.lane));
    col.append(pick(i));
    if(s.app)col.append(cpApp(s));
    const w=kWords(s.answer||'No answer here.');w.classList.add('cpt-answer');if(!s.app)w.classList.add('tall');col.append(w);
    if((s.answer||'').length>(s.app?200:650)){w.classList.add('cut');const m=kBtn('Read it all',()=>{const all=!w.classList.toggle('cut');m.firstChild.textContent=all?'Less':'Read it all'},{size:'sm',kind:'quiet'});col.append(m)}
    col.append(kBar({},here?kChip('You\u2019re here','acc'):kBtn(s.end?'Carry on here':'Go from here',()=>cpMove(cid,s.end?'switch':'go',s.turn.id),{size:'sm',kind:'primary',icon:'k_git'})));
    sides.append(col)});
  const secs=n=>n>=60?Math.floor(n/60)+' min '+Math.round(n%60)+' s':n?(n<10?n.toFixed(1):Math.round(n))+' s':'\u2013',tok=s=>s.read+s.wrote?(s.read+s.wrote).toLocaleString():'\u2013';
  const facts=[['Asked since they parted',s=>s.asked.length?s.asked.join('\n'):'Nothing more'],['Lines of the app changed',s=>s.changed===null||s.changed===undefined?'':s.changed],['Size of the app',s=>s.size?Math.max(1,Math.round(s.size/1024))+' KB':''],
    ['Files made',s=>s.files.join(', ')],['Time it took',s=>secs(s.took)],['Tokens',tok],['Cost',s=>s.cost?'$'+s.cost.toFixed(s.cost<.1?3:2):'']];
  const t=sEl('table','cpt-facts'),tb=document.createElement('tbody');
  facts.forEach(([n,f])=>{const v=S.map(f);if(!v.some(x=>x!==''&&x!=='\u2013'))return;const tr=document.createElement('tr'),h=sEl('th','',n);h.scope='row';tr.append(h,...v.map(x=>sEl('td','',String(x===''?'\u2013':x))));tb.append(tr)});
  t.append(tb);
  const other=S.find(s=>s.turn.id!==me),mine=S.find(s=>s.turn.id===me);
  const say=CPATHS.say&&CPATHS.say!=='\u2026'?kStack(kNote(CPATHS.say),kText('Written by your AI from both of them.')):kBar({},kBtn(CPATHS.say?'Reading both\u2026':'What sets them apart?',cpSay,{size:'sm',disabled:!!CPATHS.say}));
  const join=c.can_combine&&other&&mine?kCard({mark:{icon:'k_git'},title:'Or have both',sub:'Brings what \u201c'+cpName(other)+'\u201d changed into '+other.app.name+' where you are now. Saved as a new version, so you can go back.'},
    kBar({},kBtn('Bring it in',e=>cpCombine(other),{size:'sm'}))):null;
  r.append(kRoot(kPage({},kHead({say:true,back:{label:'All the ways',on:()=>{CPATHS.cmp=null;CPATHS.c=null;stagePaint()}},eyebrow:c.fork?'They parted after \u201c'+c.fork.q+'\u201d':'Two answers',title:'Side by side.'}),sides,say,t,join)));
}
/* the app as it was there: its picture, and a press runs that very version */
function cpApp(s){
  const h=sEl('div','cpt-app'),v=s.app.version;
  const still=()=>{h.replaceChildren(cpPic(s.app),kBar({},kChip(s.app.name+' v'+v),kBtn('Try it',live,{size:'sm',title:'Runs this version here, with the app\u2019s real data'})))};
  const live=()=>{const f=kFrame('/api/apps/'+encodeURIComponent(s.app.id)+'/page?version='+v,s.app.name+' v'+v,{height:360,title:s.app.name+' version '+v});
    h.replaceChildren(f,kBar({},kText('It uses the app\u2019s real data.'),kBtn('Close it',still,{size:'sm',kind:'quiet'})))};
  still();return h;
}
async function cpSay(){
  if(CPATHS.say)return;const [a,b]=CPATHS.cmp;CPATHS.say='\u2026';stagePaint();
  let d=null,why='';try{d=await apiJSON(cpUrl(CPATHS.cid,'/say'),{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({a,b})})}catch(e){why=e.message||String(e)}
  if(!CPATHS.cmp||CPATHS.cmp[0]!==a||CPATHS.cmp[1]!==b)return;
  CPATHS.say=d?d.text:'';if(why)toast(why,{kind:'err'});if(cpShown())stagePaint();
}
async function cpCombine(other){
  const cid=CPATHS.cid;if(cid===currentConv&&chatBusy())return;
  const d=await cpDo(cid,{do:'combine',turn:other.turn.id});if(!d)return;
  CPATHS.cmp=null;CPATHS.c=null;
  if(!stageIsBeside())openApp('chat');
  await openConv(cid);
  if(d.clashes){                       // both changed the same lines: the agent in this chat puts them together, from both files
    toast('Both changed the same lines, so Bento puts them together.');
    CMORE.files=[{...d.file,busy:false}];CMORE.verbatim=true;input.value=d.ask;send();
  }else toast('\u2713 '+d.app.name+' has both now, version '+d.version,{label:'Open it',go:()=>openApp('ua_'+d.app.id)});
  if(cpShown())chatPathsRead();
}
