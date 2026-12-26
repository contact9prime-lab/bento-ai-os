/* ================= Files and Gallery, on the kit =================
   Asked for as "everything else is looking bland". Files opened on a bare list of folders. It opens now on what was made
   lately, each one showing what is inside it (kPeek), with the folders under them. The Gallery is a wall of the things
   themselves. Nothing new is read: /api/files/recent, /api/files, /api/search and /api/assets, and a file opens through
   fileOpen, the same door as a chat's file chip. TUI: `bento files`. Phone: the same page in one column. */
var FILE_TEXT=/^(md|txt|csv|json|log|py|js|ts|css|sh|yaml|yml|toml|ini|html|htm|xml|sql)$/,FILE_IMG=/^(png|jpe?g|gif|webp)$/,FILE_MADE=/^(docx|pptx|xlsx|pdf)$/;
var FILE_PEEKS={};
function fileKB(n){return n<1024?n+' B':n<1e6?Math.round(n/1024)+' KB':(n/1e6).toFixed(1)+' MB'}
function fileWhen(ts){const d=new Date(ts*1000),s=(Date.now()-d)/1000;return s<90?'Just now':s<5400?Math.round(s/60)+' min ago':s<86400&&d.getDate()===new Date().getDate()?'Today':s<172800?'Yesterday':d.toLocaleDateString(undefined,{day:'numeric',month:'short'})}
/* what is inside, put on the card once it is known; asked for once per version of a file */
function filePeek(f){
  const ext=String(f.ext||'').toLowerCase(),url='/api/files/get?path='+encodeURIComponent(f.path),k=f.path+'|'+f.mtime;
  if(FILE_IMG.test(ext))return kPeek({src:url});
  const p=kPeek({kind:ext}),put=o=>{if(o){FILE_PEEKS[k]=o;p.replaceWith(kPeek(o))}};
  if(FILE_PEEKS[k])return kPeek(FILE_PEEKS[k]);
  if(FILE_TEXT.test(ext)&&(f.size||0)<400000)fetch(url).then(r=>r.ok?r.text():'').then(t=>put(t.trim()?{text:t.replace(/^---[\s\S]*?\n---\n/,'').trim().slice(0,700)}:null)).catch(()=>{});
  else if(FILE_MADE.test(ext))fetch('/api/files/pages?info=1&path='+encodeURIComponent(f.path)).then(r=>r.ok?put({page:madePagesURL(f.path,true,f.mtime)}):0).catch(()=>{});
  return p;
}
function fileCard(f){return kCard({pic:filePeek(f),title:f.name,sub:[fileWhen(f.mtime),fileKB(f.size||0)].join(' \u00b7 '),on:()=>fileOpen(f.path,f.ext),label:'Open '+f.name})}
function fileRow(e,w,body){
  const go=()=>{if(e.dir){w.path=e.rel;return renderFiles(body,w)}
    if(w.place&&e.full)fileOpen(e.full,e.ext);else openFile(e.rel,e.ext)};
  return {lead:kMark(e.dir?'folder':'k_book','','sm'),title:e.name,sub:e.dir?'':[fileWhen(e.mtime),fileKB(e.size)].join(' \u00b7 '),on:go};
}
async function renderFiles(body,w){
  w.path=w.path||'';w.place=w.place||'';
  const keep=kKeep(body),old=body.querySelector('[data-files]'),top=old&&old.dataset.files===w.place+'/'+w.path?old.scrollTop:0,home=!w.path&&!w.place;
  let d,lately=[],all=[],kept=[];
  try{
    const [r,l,sc]=await Promise.all([fetch('/api/files?path='+encodeURIComponent(w.path)+(w.place?'&root='+encodeURIComponent(w.place):'')),home?apiJSON('/api/files/recent?limit=100').catch(()=>({})):{},home?apiJSON('/api/scripts').catch(()=>({})):{}]);
    d=await r.json();all=l.files||[];kept=sc.scripts||[];lately=all.slice(0,8);
    if(!r.ok&&w.place){w.place='';w.path='';return renderFiles(body,w)}      // a share taken away while this window was open
  }catch(e){return body.replaceChildren(kRoot(kPage({},kEmpty({icon:'folder',title:'Your files couldn\u2019t be read',body:'The server didn\u2019t answer.',action:kBtn('Try again',()=>renderFiles(body,w))}))))}
  w.path=d.path||'';
  const again=(path,place)=>{w.path=path;if(place!==undefined)w.place=place;renderFiles(body,w)};
  const places=d.places||[],here=places.find(p=>p.root===w.place)||{label:'Workspace',mode:'rw'},segs=w.path.split('/').filter(Boolean);
  const week=all.filter(f=>Date.now()/1000-f.mtime<7*86400).length,hits=kStack(),rest=kStack();hits.hidden=true;
  const find=kSearch('Find a file by what it\u2019s about',w.q||'',v=>{w.q=v;clearTimeout(w.qt);w.qt=setTimeout(()=>fileFind(w,hits,rest),300)});
  const where=segs.length||w.place?kLinks('',[[here.label,''],...segs.map((s,i)=>[s,segs.slice(0,i+1).join('/')])].map(([t,p])=>kInLink(t,()=>again(p)))):null;
  const list=d.error?kNote(d.error,'warn'):d.entries.length?kList(d.entries.map(e=>fileRow(e,w,body))):kEmpty({icon:'folder',title:'Nothing in here yet',body:'What you or '+agentName()+' save in this folder shows here.'});
  const pick=places.length>1?kTabs(places.map(p=>({id:p.root||'-',label:p.label})),w.place||'-',id=>again('',id==='-'?'':id)):null;
  rest.append(...[home&&lately.length?kSec({title:'Lately'},kGrid(230,lately.map(fileCard))):null,home?scriptsSec(kept):null,
    kSec({title:home?'Folders':segs[segs.length-1]||here.label,sub:here.mode==='ro'?'You can read these. Changing them is off.':''},where,list)].filter(Boolean));
  const root=kRoot(kPage({},home?kHead({say:true,title:lately.length?(week>99?'A hundred files or more made or changed this week.':week?kNumWord(week)+(week===1?' file':' files')+' made or changed this week.':'Everything you\u2019ve kept.'):'Your files will be here.',
      sub:'Your workspace, and what '+agentName()+' and your agents make in it.'}):null,pick,find,hits,rest));
  root.dataset.files=w.place+'/'+w.path;body.replaceChildren(root);root.scrollTop=top;if(keep)keep(body);if(w.q)fileFind(w,hits,rest);
}
async function fileFind(w,hits,rest){
  const q=(w.q||'').trim();hits.hidden=!q;rest.hidden=!!q;if(!q)return hits.replaceChildren();
  if(!hits.childNodes.length)hits.append(kText('Looking\u2026'));
  let r=[];try{r=(await apiJSON('/api/files/find?q='+encodeURIComponent(q))).files||[]}catch(e){}
  if((w.q||'').trim()!==q)return;
  hits.replaceChildren(r.length?kList(r.map(x=>({lead:kMark('k_book','','sm'),title:x.name,sub:x.snippet||'Changed '+homeAgo(x.mtime),on:()=>fileOpen(x.path,x.ext)}))):kEmpty({icon:'search',title:'Nothing like that',body:'Try another word. New files take a moment to be readable here.'}));
}

/* ---- Gallery ---- */
var GAL_KINDS=[['','All'],['image','Pictures'],['video','Videos'],['audio','Sound'],['doc','Documents']];
async function renderGallery(body,w){
  const qs=new URLSearchParams(),keep=kKeep(body),old=body.querySelector('[data-gallery]'),top=old?old.scrollTop:0;
  if(galKind)qs.set('kind',galKind);if(galQ)qs.set('q',galQ);
  if(typeof activeSpace==='function'&&activeSpace())qs.set('space',activeSpace());
  const d=await apiJSON('/api/assets?'+qs).catch(()=>({assets:[]})),items=d.assets||[];galCap=d.capability||{};
  if(!body.isConnected)return;
  const all=!galKind&&!galQ,ask=kBtn('Ask '+agentName()+' for one',()=>copilotAsk('gallery','Generate an image of something and put it in my gallery.'),{kind:'primary',icon:'sparkles'});
  const pics=items.filter(a=>a.kind==='image').length;
  const root=kRoot(kPage({},kHead({say:true,title:items.length||!all?(pics?kNumWord(pics)+(pics===1?' picture':' pictures')+(items.length>pics?' and '+(items.length-pics)+' more.':' to look at.'):items.length?kCount(items.length,'thing','things')+' to look at.':'Nothing matches that.'):'A wall for what you make.',
      sub:'Pictures, videos and sounds '+agentName()+' makes, and the ones you add.',actions:[kBtn('Add your own',galPick,{icon:'plus'})]}),
    items.length||!all?kSeg(GAL_KINDS.map(([value,label])=>({value,label})),galKind,v=>{galKind=v;refreshApp('gallery')}):null,
    items.length||!all?kSearch('Find by name or by what was asked for',galQ,v=>{clearTimeout(galT);galT=setTimeout(()=>{galQ=v;refreshApp('gallery')},250)}):null,
    items.length?kGrid(220,items.map(galCard)):all?kEmpty({icon:'k_camera',title:'Nothing on it yet',body:'Ask for a picture, or add some of your own.',action:ask}):null,
    galCap.ffmpeg?null:kNote('Videos and sounds play, but have no preview here. '+(galCap.why||''))));
  root.dataset.gallery='1';body.replaceChildren(root);root.scrollTop=top;if(keep)keep(body);
  if(w)winTick(w,()=>refreshApp('gallery'),8000,{key:'gallery',now:false});
}
var galT=0;
function galCard(a){
  const src=a.thumb_url||(a.kind==='image'?a.url:'');
  return kCard({pic:src?kPhoto(src,''):kPeek({kind:a.kind==='doc'?(a.mime||'').split('/').pop():a.kind}),title:a.title||a.kind,sub:[a.duration?galDur(a.duration):'',a.created_at?fileWhen(a.created_at):''].filter(Boolean).join(' \u00b7 '),on:()=>galOpen(a),label:'Open '+(a.title||a.kind)});
}
function galOpen(a){
  const facts=[a.width?a.width+' \u00d7 '+a.height:'',a.duration?galDur(a.duration):'',fileKB(a.bytes||0),a.source?'From '+a.source:''].filter(Boolean);
  const s=kSheet({title:a.title||a.kind,sub:a.created_at?new Date(a.created_at*1000).toLocaleString():'',actions:[kBtn('Delete',async()=>{s.close();galDelete(a.id)},{kind:'quiet'}),kBtn('Open it',()=>window.open(a.url,'_blank','noopener'),{kind:'primary'})]},
    a.kind==='doc'?kText('It opens in its own page.'):kPlayer(a.kind,a.url),kBar({},facts.map(f=>kChip(f))),a.prompt?kField('What was asked for',kText(a.prompt)):null);
}
