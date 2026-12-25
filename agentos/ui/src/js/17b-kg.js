/* ================= Profile → Graph: how the things you work with connect ======================
   Built from the kit (00l-kit.js, docs/design/guidelines.md) and nothing else (tests/test_design_kit.py).
   Reported as "the knowledge graph doesn't look good, I can't search anything in it, and it isn't
   populated or used much". The page is one answer, /api/kg/view (agentos/kgview.py):

   - a search that asks the server and keeps each match's neighbours, so a name shows what it joins;
   - the graph drawn on a canvas (laid out once, then drawn only when something changes: a pan, a
     zoom, a hover, a resize), beside a side panel that says the same thing in words;
   - a list of every fact with where it came from and a way to take it back;
   - "Show your setup": your companies, departments, people and projects said as facts, read from
     them now and never stored in the graph (drawn hollow, so they never pass for something learned);
   - how it fills: auto-learn, and "Fill from memory" for what is remembered but not in the graph yet.

   Nothing here decides anything; every change is a route. Text nodes only: a name and a relation are
   words somebody (or a model) wrote, never markup.
   GUI: this. TUI: `bento kg`. SUI: this page; nothing here touches the compositor. */

var KG={q:'',view:'graph',setup:false,sel:'',d:null,seq:0,cam:null,pos:null,hover:'',t:0,busy:false};
var KG_TYPES={person:['#6d5bd0','People'],org:['#0284c7','Organisations'],project:['#d97706','Projects'],
  tool:['#16a34a','Tools'],place:['#db2777','Places'],concept:['#64748b','Ideas'],'':['#8a94a6','Other']};

function kgBody(w){return w&&w._kgBody&&w._kgBody.isConnected?w._kgBody:null}
async function renderKG(body,w){
  w=w||{};
  const root=kRoot(),page=kPage({wide:true});root.append(page);
  body.replaceChildren(root);
  const add=kBtn('Add a fact',kgAddSheet,{kind:'primary',icon:'plus'});
  KG.head=kStack();
  page.append(KG.head);
  const search=kSearch('Search names and how they connect',KG.q,v=>{KG.q=v;clearTimeout(KG.t);KG.t=setTimeout(()=>kgLoad(w),250)});
  const bar=kBar({},search,
    kSeg([{value:'graph',label:'Graph'},{value:'list',label:'List'}],KG.view,v=>{KG.view=v;kgPaint(w)}),
    kCheck('Show your setup',KG.setup,v=>{KG.setup=v;kgLoad(w)}));
  const holder=kStack();
  page.append(bar,holder);
  w._kgBody=holder;
  await kgLoad(w);
}
async function kgLoad(w){
  const seq=++KG.seq;
  let d;
  try{d=await apiJSON('/api/kg/view?q='+encodeURIComponent(KG.q||'')+(KG.setup?'&setup=1':''))}
  catch(e){d={error:e.message}}
  if(seq!==KG.seq)return;
  KG.d=d;KG.pos=null;KG.cam=null;
  if(KG.sel&&!(d.nodes||[]).some(n=>n.id===KG.sel))KG.sel='';
  kgPaint(w);
}
function kgPaint(w){
  const holder=kgBody(w);if(!holder)return;
  const d=KG.d||{};
  const kids=[];
  if(KG.head&&KG.head.isConnected){
    const c=d.counts||{};
    KG.head.replaceChildren(kHead({say:true,title:c.things?kSpell(c.things).replace(/^./,x=>x.toUpperCase())+(c.things===1?' thing':' things')+', and how they connect.':'Nothing connected yet.',
      sub:'People, companies, projects and tools you talk about. Every agent hears the facts about what it is asked.',
      actions:[kBtn('Add a fact',kgAddSheet,{kind:'primary',icon:'plus'})].concat(d.unmined?[kBtn('Fill from memory ('+d.unmined+')',kgFill)]:[]),
      facts:[kCount(c.facts||0,'connection','connections'),(c.learned||0)+' learned on its own',
        d.unmined?kChip(kCount(d.unmined,'memory','memories')+' not in it yet','warn'):kChip('Everything remembered is in it','ok')]}));
  }
  if(d.error){holder.replaceChildren(kNote(d.error,'err'));return}
  if(d.kept_on)kids.push(kNote('This machine\'s graph is kept on its hub, '+d.kept_on+'. Change it there.'));
  if(!(d.facts||[]).length){
    kids.push(d.q?kEmpty({icon:'search',title:'Nothing matches “'+d.q+'”',body:'Try one word, or a name.'})
      :kEmpty({icon:'k_graph',title:'Nothing in the graph yet',
        body:d.unmined?'You have '+kCount(d.unmined,'memory','memories')+' it hasn\'t read yet. Fill it from them, or tell your agent about the people and things you work with.'
          :'It fills as you chat: tell your agent about the people, companies and tools you work with. Or turn on Show your setup.',
        action:d.unmined?kBtn('Fill from memory',kgFill,{kind:'primary'}):null}));
    kids.push(kgHowItFills(d));
    holder.replaceChildren(...kids);
    return;
  }
  if(d.total>d.shown)kids.push(kNote('Showing '+d.shown+' of '+d.total+'. Search to narrow it down.'));
  if(KG.view==='list'){
    kids.push(kSec({title:d.q?kCount(d.matched,'fact matches','facts match')+(d.total>d.matched?', and what they join':''):'Every fact',sub:'Newest first. Take back one that is wrong.'},kgFactList(d.facts,200)));
  }else{
    const box=kgGraphBox(KG,560,()=>kgPaint(w));
    kids.push(kSplit('320px',box,kgSide(w)));
    holder.replaceChildren(...kids,kgHowItFills(d));
    return;
  }
  kids.push(kgHowItFills(d));
  holder.replaceChildren(...kids);
}

/* ---- the side panel: the selected thing in words, or the key ---------------------------- */
function kgSide(w){
  const d=KG.d||{},n=(d.nodes||[]).find(x=>x.id===KG.sel);
  if(!n){
    const used=new Set((d.nodes||[]).map(x=>x.type||''));
    return kSec({title:'What the colours mean',sub:'Tap a thing to see what it connects to.'},
      kList(Object.keys(KG_TYPES).filter(t=>used.has(t)).map(t=>kRow({lead:kMark('k_graph',KG_TYPES[t][0],'sm'),title:KG_TYPES[t][1],
        sub:kCount((d.nodes||[]).filter(x=>(x.type||'')===t).length,'thing','things')}))
        .concat(KG.setup?[kRow({lead:kMark('k_layout','#8a94a6','sm'),title:'Your setup',sub:'Drawn hollow: read from your companies and projects, not learned'})]:[])));
  }
  const facts=(d.facts||[]).filter(f=>f.s.toLowerCase()===n.id||f.o.toLowerCase()===n.id);
  return kSec({title:n.name,sub:(KG_TYPES[n.type||'']||KG_TYPES[''])[1].replace(/s$/,'')+' · '+kCount(n.degree,'connection','connections'),
      actions:[kBtn('Close',()=>{KG.sel='';kgPaint(w)},{size:'sm',kind:'quiet',icon:'x'})]},
    kgFactList(facts,40),
    kBar({},kBtn('Ask your agent about it',()=>kgAsk(n.name),{size:'sm',icon:'k_chat'}),
      kBtn('Search for it',()=>{KG.q=n.name;KG.sel='';kgSetSearch(n.name);kgLoad(w)},{size:'sm',kind:'quiet',icon:'search'})));
}
function kgSetSearch(v){const b=document.querySelector('.k .k-search input');if(b)b.value=v}
function kgFactList(facts,max){
  const rows=facts.slice(0,max).map(f=>kRow({lead:kMark('k_graph',(KG_TYPES[f.st]||KG_TYPES[''])[0],'sm'),
    title:f.s+'  '+f.r+'  '+f.o,sub:f.from||'',
    meta:f.id?[kBtn('Take back',()=>kgForget(f),{size:'sm',kind:'quiet',icon:'x',title:'Take this fact back'})]:[kChip('setup')]}));
  if(facts.length>max)rows.push(kRow({title:'and '+(facts.length-max)+' more',sub:'Search to narrow it down.'}));
  return kList(rows);
}

/* ---- how it fills, and tidying ----------------------------------------------------------- */
function kgHowItFills(d){
  const rows=[kRow({lead:kMark('sparkles',d.auto_learn?'#16a34a':'#8a94a6','sm'),title:d.auto_learn?'Auto-learn is on':'Auto-learn is off',
    sub:d.auto_learn?'After each chat it keeps the facts you told it. A chat that read a web page or ran a command learns only from your own words.'
      :'Nothing is learned from your chats until you turn it on.',
    meta:[kBtn(d.auto_learn?'Turn off':'Turn on',async()=>{await setAutoLearn(!d.auto_learn);refreshApp('profile')},{size:'sm'})]}),
    kRow({lead:kMark('k_book','#6d5bd0','sm'),title:'Fill from memory',
      sub:d.unmined?kCount(d.unmined,'memory isn\'t','memories aren\'t')+' in the graph yet. It reads them in batches of 30, one model call each.':'Everything it remembers has been read into the graph.',
      meta:[kBtn('Fill now',kgFill,{size:'sm',disabled:!d.unmined||KG.busy})]}),
    kRow({lead:kMark('refresh','#0284c7','sm'),title:'Tidy',sub:'Merges the same thing written two ways, and rolls finished chats into memory.',
      meta:[kBtn('Tidy now',()=>tidyKnowledge(),{size:'sm'})]}),
    kRow({lead:kMark('k_trash','#dc2626','sm'),title:'Clear the graph',sub:'Every fact goes. Your memories stay, so you can fill it again.',
      meta:[kBtn('Clear',kgClear,{size:'sm',kind:'danger'})]})];
  return kSec({title:'How it fills'},kList(rows));
}
async function kgFill(){
  if(KG.busy)return;KG.busy=true;toast('Reading your memories into the graph…');
  let r;try{r=await apiJSON('/api/kg/fill',{method:'POST'})}catch(e){KG.busy=false;toast(e.message,{kind:'err'});return}
  KG.busy=false;
  toast(r.why?r.why:'✓ '+kCount(r.facts||0,'fact','facts')+' from '+kCount(r.read||0,'memory','memories')+(r.left?'. More to read: press Fill again.':''),{kind:r.why?'warn':'ok'});
  refreshApp('profile');refreshApp('projects');
}
async function kgForget(f){
  try{await apiJSON('/api/kg/edges/'+encodeURIComponent(f.id),{method:'DELETE'})}catch(e){toast(e.message,{kind:'err'});return}
  toast('✓ Taken back: '+f.s+' '+f.r+' '+f.o);refreshApp('profile');refreshApp('projects');
}
async function kgClear(){
  if(!await osConfirm('Clear the whole knowledge graph?','Every fact goes. Your memories stay, so you can fill it again.',{danger:true,confirmText:'Clear'}))return;
  try{await apiJSON('/api/kg',{method:'DELETE'})}catch(e){toast(e.message,{kind:'err'});return}
  refreshApp('profile');
}
function kgAddSheet(){
  const v={subject:'',relation:'',object:'',subject_type:'',object_type:''};
  const types=[{value:'',label:'Kind of thing (optional)'}].concat(Object.keys(KG_TYPES).filter(Boolean).map(t=>({value:t,label:KG_TYPES[t][1].replace(/s$/,'')})));
  const save=kBtn('Add it',async()=>{
    if(!v.subject.trim()||!v.relation.trim()||!v.object.trim()){toast('Fill in the three parts');return}
    try{await apiJSON('/api/kg',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(v)})}catch(e){toast(e.message,{kind:'err'});return}
    sh.close();toast('✓ Added: '+v.subject+' '+v.relation+' '+v.object);refreshApp('profile');
  },{kind:'primary'});
  const sh=kSheet({title:'Add a fact',sub:'One thing, how it relates, another thing. Like: Ada · works at · Northwind.',
    actions:[kBtn('Cancel',()=>sh.close(),{kind:'quiet'}),save]},
    kField('A thing',kInput({placeholder:'Ada',max:120,on:x=>{v.subject=x}})),kSelect(types,'',x=>{v.subject_type=x}),
    kField('How it relates',kInput({placeholder:'works at',max:60,on:x=>{v.relation=x}})),
    kField('Another thing',kInput({placeholder:'Northwind',max:120,on:x=>{v.object=x}})),kSelect(types,'',x=>{v.object_type=x}));
}
function kgAsk(name){
  openApp('chat');
  setTimeout(()=>{const i=document.getElementById('input');if(i){i.value='What do you know about '+name+', and how does it connect to my work?';i.dispatchEvent(new Event('input'));i.focus()}},250);
}

/* ---- the drawing: laid out once, drawn on demand ----------------------------------------- */
/* One drawing for every place a graph is shown (Profile → Graph, a project's Knowledge). Each has
   its own state `st` = {d (a /api/kg/view answer), sel, hover, pos, cam}; `onSel(id)` hears a tap. */
function kgGraphBox(st,height,onSel){
  const d=st.d||{};
  const box=kCanvas(height,'The knowledge graph: '+kCount((d.nodes||[]).length,'thing','things')+'. The same facts are in the list.');
  box.append(kBar({},kBtn('',()=>kgZoom(st,1.25),{size:'sm',icon:'plus',title:'Zoom in'}),
    kBtn('−',()=>kgZoom(st,0.8),{size:'sm',title:'Zoom out'}),kBtn('Fit',()=>{st.cam=null;kgDraw(st)},{size:'sm'})));
  kgCanvas(st,box.firstChild,onSel);
  return box;
}
function kgLayout(nodes,edges){
  const N=nodes.length,pos={};
  nodes.forEach((n,i)=>{const a=i*2.39996,r=18*Math.sqrt(i+1);pos[n.id]={x:Math.cos(a)*r,y:Math.sin(a)*r,vx:0,vy:0}});
  const it=N<60?320:N<160?180:N<300?110:70,L=N<40?90:70;
  for(let k=0;k<it;k++){
    const t=1-k/it;
    for(let i=0;i<N;i++){const a=pos[nodes[i].id];
      for(let j=i+1;j<N;j++){const b=pos[nodes[j].id];
        let dx=a.x-b.x,dy=a.y-b.y,d2=dx*dx+dy*dy+.01;if(d2>90000)continue;
        const f=2600/d2,d=Math.sqrt(d2);dx/=d;dy/=d;a.vx+=dx*f;a.vy+=dy*f;b.vx-=dx*f;b.vy-=dy*f}
      a.vx-=a.x*.006;a.vy-=a.y*.006}
    for(const e of edges){const a=pos[e.src],b=pos[e.dst];if(!a||!b||a===b)continue;
      let dx=b.x-a.x,dy=b.y-a.y,d=Math.sqrt(dx*dx+dy*dy)+.01;const f=(d-L)*.03;
      a.vx+=dx/d*f;a.vy+=dy/d*f;b.vx-=dx/d*f;b.vy-=dy/d*f}
    for(const n of nodes){const p=pos[n.id];const m=Math.hypot(p.vx,p.vy)||1,sp=Math.min(30*t+2,m);
      p.x+=p.vx/m*sp;p.y+=p.vy/m*sp;p.vx*=.5;p.vy*=.5}
  }
  return pos;
}
function kgRadius(n){return 5+Math.min(11,2.2*Math.sqrt(n.degree||1))}
function kgCanvas(st,cv,onSel){
  const d=st.d||{},nodes=d.nodes||[],edges=d.edges||[];
  if(!st.pos)st.pos=kgLayout(nodes,edges);
  st.cv=cv;
  if(st.ro)try{st.ro.disconnect()}catch(e){}
  st.ro=new ResizeObserver(()=>kgDraw(st));st.ro.observe(cv);
  let drag=null;
  const at=e=>{const r=cv.getBoundingClientRect();return{x:e.clientX-r.left,y:e.clientY-r.top}};
  const pick=p=>{const c=st.cam;if(!c)return null;let best=null,bd=1e9;
    for(const n of nodes){const q=st.pos[n.id];const sx=q.x*c.k+c.x,sy=q.y*c.k+c.y;const dd=Math.hypot(sx-p.x,sy-p.y);
      if(dd<Math.max(12,kgRadius(n)*c.k+4)&&dd<bd){bd=dd;best=n}}return best};
  cv.onpointerdown=e=>{cv.setPointerCapture(e.pointerId);drag={p:at(e),c:{...st.cam},moved:false}};
  cv.onpointermove=e=>{const p=at(e);
    if(drag){const dx=p.x-drag.p.x,dy=p.y-drag.p.y;if(Math.abs(dx)+Math.abs(dy)>3)drag.moved=true;
      if(drag.moved){st.cam={...drag.c,x:drag.c.x+dx,y:drag.c.y+dy};kgDraw(st)}return}
    const n=pick(p),id=n?n.id:'';if(id!==st.hover){st.hover=id;kgDraw(st)}};
  cv.onpointerup=e=>{const p=at(e);const was=drag;drag=null;
    if(was&&!was.moved){const n=pick(p);st.sel=n?n.id:'';if(onSel)onSel(st.sel);else kgDraw(st)}};
  cv.onpointerleave=()=>{if(st.hover){st.hover='';kgDraw(st)}};
  cv.onwheel=e=>{e.preventDefault();kgZoom(st,e.deltaY<0?1.12:0.89,at(e))};
}
function kgZoom(st,f,p){
  const cv=st.cv;if(!cv||!st.cam)return;
  p=p||{x:cv.clientWidth/2,y:cv.clientHeight/2};
  const c=st.cam,k=Math.max(.2,Math.min(4,c.k*f)),r=k/c.k;
  st.cam={k,x:p.x-(p.x-c.x)*r,y:p.y-(p.y-c.y)*r};kgDraw(st);
}
function kgDraw(st){
  const cv=st.cv;if(!cv||!cv.isConnected)return;
  const d=st.d||{},nodes=d.nodes||[],edges=d.edges||[],pos=st.pos||{};
  const W=cv.clientWidth,H=cv.clientHeight;if(!W||!H)return;
  const dpr=Math.min(2,devicePixelRatio||1);
  if(cv.width!==Math.round(W*dpr)||cv.height!==Math.round(H*dpr)){cv.width=Math.round(W*dpr);cv.height=Math.round(H*dpr)}
  if(!st.cam){
    let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
    for(const n of nodes){const p=pos[n.id];x0=Math.min(x0,p.x);y0=Math.min(y0,p.y);x1=Math.max(x1,p.x);y1=Math.max(y1,p.y)}
    if(!nodes.length){x0=y0=-1;x1=y1=1}
    const k=Math.min(2,Math.max(.25,Math.min((W-160)/Math.max(1,x1-x0),(H-80)/Math.max(1,y1-y0))));
    st.cam={k,x:W/2-(x0+x1)/2*k,y:H/2-(y0+y1)/2*k};
  }
  const c=st.cam,ctx=cv.getContext('2d');
  const cs=getComputedStyle(cv),ink=cs.getPropertyValue('--txt').trim()||'#222',bg=cs.getPropertyValue('--bg2').trim()||'#fff',acc=cs.getPropertyValue('--acc').trim()||'#6d5bd0';
  ctx.setTransform(dpr,0,0,dpr,0,0);ctx.clearRect(0,0,W,H);
  const focus=st.hover||st.sel,near=new Set();
  if(focus){near.add(focus);edges.forEach(e=>{if(e.src===focus)near.add(e.dst);if(e.dst===focus)near.add(e.src)})}
  const S=p=>({x:p.x*c.k+c.x,y:p.y*c.k+c.y});
  const placed=[];
  const fits=(x,y,w,h)=>{for(const r of placed)if(x<r.x+r.w&&x+w>r.x&&y<r.y+r.h&&y+h>r.y)return false;placed.push({x,y,w,h});return true};
  ctx.lineCap='round';
  // lines first
  for(const e of edges){const a=pos[e.src],b=pos[e.dst];if(!a||!b)continue;
    const on=focus&&(e.src===focus||e.dst===focus);
    const A=S(a),B=S(b);
    ctx.globalAlpha=focus?(on?.95:.1):.38;ctx.strokeStyle=on?acc:ink;ctx.lineWidth=on?1.8:1.1;
    ctx.setLineDash(e.setup?[4,4]:[]);
    ctx.beginPath();ctx.moveTo(A.x,A.y);ctx.lineTo(B.x,B.y);ctx.stroke();
  }
  ctx.setLineDash([]);
  // the dots, and room kept for each
  const many=nodes.length>70,R={};
  for(const n of nodes){const p=pos[n.id];if(!p)continue;const P=S(p);
    const col=(KG_TYPES[n.type||'']||KG_TYPES[''])[0],r=kgRadius(n)*Math.max(.7,Math.min(1.4,c.k));R[n.id]={P,r};
    const dim=focus&&!near.has(n.id);
    ctx.globalAlpha=dim?.22:1;
    if(n.id===st.sel||n.hit){ctx.beginPath();ctx.arc(P.x,P.y,r+5,0,6.283);ctx.fillStyle=acc;ctx.globalAlpha=dim?.15:.22;ctx.fill();ctx.globalAlpha=dim?.22:1}
    ctx.beginPath();ctx.arc(P.x,P.y,r,0,6.283);
    if(n.setup){ctx.fillStyle=bg;ctx.fill();ctx.lineWidth=2;ctx.strokeStyle=col;ctx.stroke()}
    else{ctx.fillStyle=col;ctx.fill();ctx.lineWidth=2;ctx.strokeStyle=bg;ctx.stroke()}
    placed.push({x:P.x-r,y:P.y-r,w:2*r,h:2*r});
  }
  // names, the most connected first; one that would cover another waits for a zoom
  const order=nodes.slice().sort((a,b)=>(b.id===focus)-(a.id===focus)||(near.has(b.id)-near.has(a.id))||b.degree-a.degree);
  for(const n of order){const o=R[n.id];if(!o)continue;
    const dim=focus&&!near.has(n.id);if(dim)continue;
    if(many&&!(n.degree>=3||n.hit||near.has(n.id)||c.k>1.3))continue;
    ctx.font=(n.degree>=3||n.id===focus?'650 12.5px':'500 12px')+' system-ui,sans-serif';
    const name=n.name.length>34?n.name.slice(0,33)+'…':n.name,tw=ctx.measureText(name).width;
    const x=o.P.x+o.r+5,y=o.P.y+4;
    if(!fits(x-2,y-12,tw+4,16)&&n.id!==focus)continue;
    ctx.globalAlpha=1;ctx.lineWidth=4;ctx.lineJoin='round';ctx.strokeStyle=bg;ctx.strokeText(name,x,y);ctx.fillStyle=ink;ctx.fillText(name,x,y);
  }
  // what joins them, as small labels on a pill, only where they fit
  const fewEdges=edges.length<=40;
  ctx.font='500 11px system-ui,sans-serif';
  for(const e of edges){const a=pos[e.src],b=pos[e.dst];if(!a||!b)continue;
    const on=focus&&(e.src===focus||e.dst===focus);
    if(!(on||(fewEdges&&!focus)||c.k>1.6))continue;
    const A=S(a),B=S(b),mx=(A.x+B.x)/2,my=(A.y+B.y)/2,tw=ctx.measureText(e.relation).width,w=tw+10,h=16;
    if(!fits(mx-w/2,my-h/2,w,h))continue;
    ctx.globalAlpha=on?1:.92;ctx.fillStyle=bg;ctx.strokeStyle=on?acc:ink;ctx.lineWidth=1;
    ctx.beginPath();if(ctx.roundRect)ctx.roundRect(mx-w/2,my-h/2,w,h,8);else ctx.rect(mx-w/2,my-h/2,w,h);ctx.fill();
    ctx.globalAlpha=on?.9:.18;ctx.stroke();
    ctx.globalAlpha=on?1:.8;ctx.fillStyle=on?acc:ink;ctx.fillText(e.relation,mx-tw/2,my+4);
  }
  ctx.globalAlpha=1;
}
