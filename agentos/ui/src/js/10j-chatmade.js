/* ================= what a chat made, at the end of its answer =================
   Asked for as "when an application or a mission gets created in the chat, ask the user with a
   click to approve the executor, as the app doesn't work; and the app link and the artifact link
   should be clicked to open it, in the final result, to make it easier for people to see".

   The server works out what a turn made from its own records (chatmade.py: app versions saved in
   this chat, the missions it wrote or switched on, the files it wrote) and keeps the list on the
   answer as meta.made; the live turn gets a `made` event. Under the answer each thing gets a card:
   Open, and where something waits for the person, the step that makes it work:
   - an app whose permissions are proposed: "Allow and open" opens the same consent screen as
     App Studio and Permissions (showConsent), and the yes goes to /manifest/approve;
   - a mission that is switched off: "Review and turn on" lists what it would be allowed to do, in
     words, and Turn it on is the same enable as Missions (enableFlow).
   How each stands is asked again when it is drawn (/api/chat/made), so a reopened chat never offers
   to approve what was already approved. Drawn with text nodes: names are a model's words.

   Faces: GUI and SUI (this page). The TUI and the phones get the reply's words; their own doors to
   apps and missions are `bento studio` and `bento job`. `var`, not `let`: the bundle is one script. */
var MADE={busy:false};

function madeEl(t,c,x){const e=document.createElement(t);if(c)e.className=c;if(x!==undefined&&x!==null)e.textContent=String(x);return e}
function madeBtn(label,cls,fn){const b=madeEl('button',cls||'endbtn',label);b.type='button';b.onclick=fn;return b}

async function madeState(items){
  try{const r=await fetch('/api/chat/made',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({items})});
    if(!r.ok)return items;return (await r.json()).items||items}
  catch(e){return items}
}
/* Something it made was approved, switched on or deleted somewhere else: the cards on screen are asked again.
   "asks for 4 permissions before it can work" stood under an app that was open and working. */
function madeFresh(){
  clearTimeout(MADE.t);
  MADE.t=setTimeout(()=>document.querySelectorAll('.made-row').forEach(r=>{if(r._items&&r.querySelector('.made-card.wait'))madePut(r.parentElement,r._items)}),400);
}
/* One row under one answer. `msgEl` is the answer; the row is drawn again in place after a step. */
async function madePut(msgEl,items){
  if(!msgEl||!items||!items.length)return;
  const now=await madeState(items);
  if(!msgEl.isConnected)return;
  msgEl.querySelectorAll('.made-row').forEach(r=>r.remove());
  const row=madeEl('div','made-row');row._items=items;
  row.append(madeEl('div','made-h',now.length===1?'Made in this answer':'Made in this answer: '+now.length));
  const list=madeEl('div','made-list');
  const stem=it=>String(it.path||'').replace(/\.[^.\/]*$/,'');
  now.forEach((it,i)=>{if(it.made&&now.slice(0,i).some(x=>x.made&&stem(x)===stem(it)))it.again=true;   // the PDF of a deck shown above it
    list.append(madeCard(it,msgEl,items))});
  row.append(list);
  msgEl.querySelectorAll('.making').forEach(x=>x.remove());document.querySelectorAll('#feed>.making').forEach(x=>x.remove());
  // right under the words: what was asked for comes before how long it took, Copy and the X-ray
  const after=[...msgEl.children].find(e=>e.matches('.mused,.mbar,.xray-btn'));
  if(after)msgEl.insertBefore(row,after);else msgEl.append(row);
  // "File: /home/…/Invoice.pdf" on a line of its own says again what the card under it says
  const last=[...msgEl.querySelectorAll('.body p')].pop(),only=last&&last.querySelector('code');
  if(only&&now.some(it=>it.path&&(only.textContent===it.path||only.textContent===it.name))&&/^\s*(\w+ ){0,3}\w*:?\s*\.?\s*$/.test(last.textContent.replace(only.textContent,'')))last.hidden=true;
  if(typeof stickDown==='function'&&typeof chatEl!=='undefined'&&chatEl&&chatEl.contains(msgEl))stickDown(chatEl);
  // the same file named in the reply had a chip; the card says it once, with its pages
  msgEl.querySelectorAll('.fc[data-path]').forEach(f=>{if(row.querySelector(`.made-card[data-path="${CSS.escape(f.dataset.path)}"]`)){
    const box=f.parentElement;f.remove();if(box&&!box.children.length)box.remove()}});
}
/* "Making this as a reel, on the Stage", from the first second of the turn. The card of what was made takes its place. */
function makingLine(ev,cid,sink,inChat){
  if(!inChat){if(sink&&sink.status)sink.status({message:ev.message});return}
  if(typeof feed==='undefined'||!feed)return;
  feed.querySelectorAll('.making').forEach(x=>x.remove());
  const d=madeEl('div','making'),reel=ev.kind==='reel',ic=madeEl('span','making-ic',madeIcon(ev.kind));ic.setAttribute('aria-hidden','true');
  const t=String(ev.message||'');d.append(ic,madeEl('span','making-t',t.charAt(0).toUpperCase()+t.slice(1)),
    madeBtn(reel?'Open the Stage':'Open App Studio','endbtn making-go',()=>{if(reel&&typeof STAGE!=='undefined')STAGE.tab='reels';openApp(reel?'stage':'studio')}));
  const at=typeof curBody!=='undefined'&&curBody&&curBody.isConnected?curBody:null;
  if(at)at.parentNode.insertBefore(d,at);else feed.append(d);
}
function madeIcon(kind,ext){
  return kind==='app'?'▦':kind==='reel'?'▶':kind==='mission'?'◷':kind==='goal'?'⚑':kind==='project'?'◆':'▤';
}
function madeCard(it,msgEl,items){
  const c=madeEl('div','made-card made-'+it.kind+(it.waiting?' wait':'')+(it.gone?' gone':''));
  const ic=madeEl('span','made-ic',madeIcon(it.kind,it.ext));ic.setAttribute('aria-hidden','true');
  const tx=madeEl('div','made-tx');
  const kind=it.kind==='app'?'App in App Studio':it.kind==='reel'?'Reel on the Stage':it.kind==='mission'?'Mission':it.kind==='goal'?'Goal':it.kind==='project'?'Project':({document:'Document',deck:'Slides',sheet:'Spreadsheet',page:'Design'})[it.made]||'File';
  tx.append(madeEl('span','made-k',kind));
  tx.append(madeEl('b','made-n',it.kind==='mission'||it.kind==='project'?(it.title||it.name):(it.name||it.path||'')));
  if(it.path)c.dataset.path=it.path;
  let say='';
  if(it.gone)say=it.kind==='file'?'not there any more':'deleted since';
  else if(it.kind==='app')say=it.waiting?`asks for ${it.asks} permission${it.asks===1?'':'s'} before it can work`
    :it.status==='approved'?'ready, its permissions approved':'ready';
  else if(it.kind==='reel')say=!it.shots?'being written':it.films?'its video is ready':it.busy?'plays now, its video is being made':'plays now, make its video on the Stage';
  else if(it.kind==='mission')say=it.enabled?'switched on':`switched off: it does nothing until you turn it on`;
  else if(it.kind==='project')say=(it.sub||'')+(it.sub?', ':'')+'this chat is its chat';
  else if(it.kind==='goal')say=it.next?'Next: '+it.next+(it.when?', '+it.when:''):(it.state||'kept');
  else if(it.size!==undefined&&typeof fileChipSize==='function')say=fileChipSize(it.size);
  if(say)tx.append(madeEl('small','made-s',say));
  c.append(ic,tx);
  if(it.gone)return c;
  const acts=madeEl('div','made-acts');
  if(it.kind==='reel'){
    acts.append(madeBtn('Play it','pact made-go',()=>madeOpenReel(it)));madeReelPic(it,ic);
  }else if(it.kind==='app'){
    if(it.waiting)acts.append(madeBtn('Allow and open','pact made-go',()=>madeApprove(it,msgEl,items)));
    if(!it.waiting)acts.append(madeBtn('Open','pact made-go',()=>madeOpenApp(it)));
    acts.append(madeBtn('Change it','endbtn made-open',()=>madeStudio(it)));
  }else if(it.kind==='mission'){
    if(it.waiting)acts.append(madeBtn('Review and turn on','pact made-go',()=>madeReview(it,c,msgEl,items)));
    acts.append(madeBtn('Open','endbtn made-open',()=>madeOpenMission(it)));
  }else if(it.kind==='project'){
    acts.append(madeBtn('Open the project','pact made-go',()=>{openApp('projects');if(typeof projOpen==='function')projOpen(it.name)}));
  }else if(it.kind==='goal'){
    acts.append(madeBtn('Open the goal','pact made-go',()=>{if(typeof goalOpen==='function')goalOpen(it.id)}));
  }else{
    acts.append(madeBtn('Open',it.made&&!it.again?'pact made-go':'endbtn made-open',()=>{if(typeof fileOpen==='function')fileOpen(it.path,it.ext)}));
    if(it.made)acts.append(madeBtn('Download','endbtn made-open',()=>fileDownload(it.path)));
  }
  c.append(acts);
  if(it.made&&!it.again&&typeof madePeek==='function')c.append(madePeek(it));
  return c;
}
/* The reel's own frame where its icon would be: drawn by the reel's engine, still, and moving while pointed at. */
async function madeReelPic(it,box){
  if(!it.shots||typeof reelPlayer!=='function'||(typeof liteScreen==='function'&&liteScreen()))return;
  try{const r=(await apiJSON('/api/reels/'+encodeURIComponent(it.id))).reel;await reelInfo();if(!box.isConnected)return;
    const cv=document.createElement('canvas');box.textContent='';box.classList.add('made-reelpic');box.append(cv);
    const P=reelPlayer(cv,r,{small:true,loop:true});await P.load();if(!P.R)return;P.t=Math.min(2.4,P.R.dur/3);P.draw();
    const c=box.closest('.made-card');c.onmouseenter=()=>P.play();c.onmouseleave=()=>P.pause()}catch(e){box.textContent='▶'}
}
function madeOpenReel(it){if(typeof reelOpen==='function'){REELS.tab=it.films?'videos':'lines';reelOpen(it.id).catch(()=>toast('That reel is not here any more.'))}}
/* a reel's video was finished somewhere: the card under the answer says so */
function madeReels(id){document.querySelectorAll('.made-row').forEach(r=>{if((r._items||[]).some(x=>x.kind==='reel'&&x.id===id))madePut(r.parentElement,r._items)})}
function madeStudio(it){openApp('studio');if(typeof studioSelect==='function')studioSelect(it.id)}
async function madeOpenApp(it){
  if(typeof loadUserApps==='function'){try{await loadUserApps()}catch(e){}}
  if(typeof APPS!=='undefined'&&APPS['ua_'+it.id])openApp('ua_'+it.id);
  else toast('That app is not on this desktop any more.');
}
function madeOpenMission(it){
  if(typeof jobStudio==='function')return jobStudio(it.name);
  openApp('jobs');
}
/* The app's consent screen, the one App Studio and Permissions use. */
async function madeApprove(it,msgEl,items){
  let r;try{r=await apiJSON('/api/apps/'+encodeURIComponent(it.id)+'/manifest')}catch(e){return toast(String(e.message||e))}
  if(typeof showConsent!=='function')return toast('Open it in App Studio to approve it.');
  showConsent(r.manifest,[],async granted=>{
    const x=await fetch('/api/apps/'+encodeURIComponent(it.id)+'/manifest/approve',{method:'POST',
      headers:{'Content-Type':'application/json'},body:JSON.stringify({granted})});
    if(!x.ok)return toast('could not approve it',{kind:'err'});
    toast(`${it.name} can use what you approved`);
    madePut(msgEl,items);madeOpenApp(it);
  });
}
/* What a mission would be allowed to do, in words, before it is switched on. */
async function madeReview(it,card,msgEl,items){
  const old=card.querySelector('.made-rev');if(old){old.remove();return}
  const box=madeEl('div','made-rev');box.append(madeEl('p','made-s','Reading…'));card.append(box);
  let d;try{d=await apiJSON('/api/missions/'+encodeURIComponent(it.name)+'/detail')}
  catch(e){box.textContent=String(e.message||e);return}
  box.textContent='';
  if(d.summary)box.append(madeEl('p','made-sum',d.summary));
  const g=(d.grants||[]).filter(x=>x.effect!=='deny');
  box.append(madeEl('b','made-sub',g.length?'Turning it on allows:':'It asks for no permissions.'));
  if(g.length){const ul=madeEl('ul','made-gl');g.slice(0,12).forEach(x=>ul.append(madeEl('li','',x.say||(x.action+' on '+x.resource))));
    if(g.length>12)ul.append(madeEl('li','made-s','and '+(g.length-12)+' more, listed in Missions'));box.append(ul)}
  box.append(madeEl('p','made-s','Anything else it needs, it asks you first. You can turn it off any time in Missions.'));
  const go=madeBtn('Turn it on','pact made-go',async()=>{go.disabled=true;
    if(typeof enableFlow==='function')await enableFlow(it.name,true);
    madePut(msgEl,items)});
  box.append(go);
}
/* Live: the answer being drawn is the last one. */
function madeLive(ev,cid,inChat){
  if(!inChat||typeof feed==='undefined'||!feed||!(ev.items||[]).length)return;
  const msgs=feed.querySelectorAll('.msg.assistant');
  const m=(ev.message_id&&feed.querySelector(`.msg.assistant[data-mid="${CSS.escape(ev.message_id)}"]`))||msgs[msgs.length-1];
  madePut(m,ev.items);
}
/* A reopened chat: every answer that made something keeps its row. */
function madeRestore(){
  if(typeof feed==='undefined'||!feed)return;
  feed.querySelectorAll('.msg.assistant').forEach(m=>{
    const made=m._msg&&m._msg.meta&&m._msg.meta.made;
    if(made&&made.length)madePut(m,made)});
}
