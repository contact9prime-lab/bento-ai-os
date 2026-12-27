/* ================= Play the town, and edit it =================
   Two modes over the same place and the same saved town (town.py):
   - **Play**: the rules of 24tc. People gather, you build with what they bring, the town grows
     from a camp to a city, raiders come unless you switch them off.
   - **Edit**: the same pieces, free. Place, drag, turn, copy, remove; paint paths, raise land,
     dig water, clear trees; drag a whole district somewhere else.
   Whatever you leave it at IS the Town: `tgLeave` saves and the place is drawn at rest from it.
   "Put it back" is the town from before you started.

   The office carries on underneath: agents work, buildings open, approvals and messages show over
   the game. A window over the town pauses it. Nothing here starts or answers any work.

   Faces: GUI the Town scene and the Office window's town, a laptop or a phone. SUI the same page.
   TUI: `bento office town` says what stands and can put the last one back; there is nothing to
   play in a terminal. No game without 3D graphics: the buttons aren't drawn there. */
var TGU={el:null,say:[],keys:{},ptr:{},tool:null,sel:null,undo:[],redo:[],sound:null,last:0,acc:0,bar:'home',fl:[],hud:'',thumbs:{},cam:null,busy:false};
var TG_SAVE_S=20;

/* ---------------- the two buttons on the Town ---------------- */
function tgCanPlay(){return !!(OF3.island&&OF3.r&&OFFICE.view&&OFFICE.view.town_table&&!document.body.classList.contains('kiosk'))}
function tgButtons(){
  const t=OF3.ui&&OF3.ui.querySelector('.isl-time');if(!t||t.querySelector('.tg-go')||!tgCanPlay())return;
  const b=(k,label,title)=>{const e=document.createElement('button');e.className='isl-tb tg-go';e.dataset.tg=k;e.textContent=label;e.title=title;e.onclick=ev=>{ev.stopPropagation();if(k==='towns')twOpen('towns');else if(k==='tour')ttOpen();else if(k==='walk')wkOpenTown();else tgEnter(k)};return e};
  const row=document.createElement('div');row.className='tg-gos';
  row.append(b('play','▶ Play','Play the town: gather, build and grow it. What you leave is the town.'),b('walk','Walk','Go down to the street and walk about: arrow keys, or a tap'),b('edit','✎ Edit','Edit the town: move, build and shape it freely.'),b('towns','Towns','Ready-made towns, your own ones, and how this one looks'),b('tour','Tour','Walk the town and hear what everybody is doing right now'));
  t.insertBefore(row,t.firstChild);
}
/* From anywhere (the prompt bar, the Office's Design panel): bring the Town up, then start. */
async function tgOpen(mode){if(!TG.on&&await tgBring('play'))tgEnter(mode)}
/* Bring the Town up, wherever the person is; true once it stands there drawn. */
async function tgBring(why){
  if(OFFICE.w&&!OFFICE.w.scene&&OF3.island)return true;
  if(!(typeof immersiveSceneNow==='function'&&immersiveSceneNow()==='island')){
    if(typeof liteScreen==='function'&&liteScreen()){toast('This is a small machine, so its own screen has no 3D Town. Open Bento from a laptop or a phone to '+(why||'see it')+'.',{kind:'warn'});return false}
    if(typeof setImmersiveScene==='function')setImmersiveScene('island')}
  if(typeof minimiseAll==='function'&&document.body.classList.contains('has-win'))minimiseAll();
  for(let i=0;i<60&&!tgCanPlay();i++)await new Promise(r=>setTimeout(r,150));
  if(!tgCanPlay()){toast(OF3.why||'The Town needs 3D graphics, and this screen has none.',{kind:'warn'});return false}
  return true;
}
/* ---------------- in and out ---------------- */
function tgEnter(mode){
  if(TG.on||!tgCanPlay())return;
  const v=OFFICE.view,saved=JSON.parse(JSON.stringify(v.town||{}));TG_T=v.town_table;
  const town={items:saved.items||[],land:saved.land||[],paths:saved.paths||[],clear:saved.clear||[],rooms:saved.rooms||{},game:saved.game||null};
  Object.assign(TG,{on:true,mode,town,rev:saved.rev||0,cid:saved.company||'',before:JSON.stringify(town),was:tgHasTown(town),started:false,dirty:false,seen:null,speed:1,paused:false});
  // the trees and rocks come from this: a town already edited keeps the ones it has (24td tgNodes)
  TG.seed=(town.game&&town.game.seed)||(TG.was||mode==='edit'?7:1+Math.floor(Math.random()*2e9));
  Object.assign(TGU,{undo:[],redo:[],tool:null,sel:null,say:[],bar:mode==='edit'?'pretty':'home',last:performance.now(),acc:0,savedAt:performance.now(),static:OFFICE.static,peopleOpen:innerWidth>760,buildOpen:innerWidth>760});
  OFFICE.static=false;document.body.classList.add('tg-on');OF3.yaw=OF3.tilt=0;of3Focus(null);OF3.follow='';OF3.userMoved=true;
  tgHud();
  TG.G=null;tgRebuild(true);          // the land comes first: pieces are placed on it
  const pieces=(TG.build?TG.build.items:[]).map(i=>Object.assign({},i));
  const G=TG.G=tgStart(town.game,pieces);G.seed=TG.seed;G.nodes=TG.W.nodes;if(!town.game&&TG.was)G.age=1;TG.build.items=G.items;
  if(mode==='play'&&!tgHall(G)){const at=tgHallSpot(G);tgItem(G,{t:'hall',x:at.x,z:at.z,r:Math.PI/4,a:1})}
  if(mode==='play')tgPeople(G,town.game&&town.game.folk||{idle:4},town.game&&town.game.guards||0);
  TGU.had=G.items.length;tgRebuild(true);
  tgCamera(700);tgHudPaint(true);
  if(mode==='play')tgSay(G.fresh?'A camp by the '+(ISL.set==='forest'?'trees':'water')+'. Tap a tree to send somebody.':'Welcome back. It is day '+G.day+'.');
  else tgSay('Tap a piece to move it, or pick something below to place.');
  addEventListener('keydown',tgKey,true);addEventListener('keyup',tgKeyUp,true);addEventListener('beforeunload',tgLast);
  officeKick();
}
function tgHallSpot(G){const o={x:TG.o[0],z:TG.o[1]};
  for(let i=0;i<200;i++){const a=i*2.4,r=i*.03,x=o.x+Math.cos(a)*r,z=o.z+Math.sin(a)*r;if(!tgFits(G,TG.W,'hall',x,z,Math.PI/4))return {x,z}}return o}
/* Leave: keep it (or not) and draw the place at rest from what was left. */
async function tgLeave(keep){
  if(!TG.on)return;
  // a look at the game that built nothing leaves nothing: one press of Play had put a second island on the desktop for good
  if(TG.mode==='play'&&TG.G&&TG.G.fresh&&!JSON.parse(TG.before).game&&TG.G.items.length<=TGU.had&&TG.G.t<120)keep=false;
  const town=keep===false?JSON.parse(TG.before):tgPack(),changed=JSON.stringify(town)!==TG.before,wrote=TG.started;
  removeEventListener('keydown',tgKey,true);removeEventListener('keyup',tgKeyUp,true);removeEventListener('beforeunload',tgLast);
  document.body.classList.remove('tg-on');OFFICE.static=TGU.static;
  if(TGU.el)TGU.el.remove();TGU.el=null;TGU.keys={};TGU.ptr={};tgSoundOff();
  OFFICE.view.town=Object.assign({},town,{rev:TG.rev,company:TG.cid});
  Object.assign(TG,{on:false,G:null,live:null,item:{},units:null,ghost:null,ring:null});
  OF3.userMoved=false;tgRebuild(true);of3Fit();officeKick();
  if(keep===false?wrote:changed||wrote){
    const ok=await tgPut(town,{final:true,force:true});
    if(ok)toast(keep===false?'The town is as it was':'The town is as you left it',{kind:'ok'})}
}
/* The picture is going away under us (another scene, the Office window, the graphics card): keep
   what was built and stop, with nothing left to redraw. */
function tgHalt(){
  if(!TG.on)return;const town=tgPack(),save=TG.started||JSON.stringify(town)!==TG.before;
  if(save)tgLast();
  removeEventListener('keydown',tgKey,true);removeEventListener('keyup',tgKeyUp,true);removeEventListener('beforeunload',tgLast);document.body.classList.remove('tg-on');
  if(TGU.el)TGU.el.remove();TGU.el=null;TGU.keys={};TGU.ptr={};tgSoundOff();OFFICE.static=TGU.static;
  if(OFFICE.view)OFFICE.view.town=Object.assign({},town,{rev:TG.rev+1,company:TG.cid});
  Object.assign(TG,{on:false,G:null,live:null,item:{},units:null,ghost:null,ring:null});
}
/* What stands now, the way town.py keeps it: against the new land, or against the plaza. */
function tgPack(){
  const G=TG.G,o=TG.o,r2=v=>Math.round(v*100)/100,t=TG.town;
  const items=(G?G.items:[]).map(i=>{const a=i.a===undefined?tgAnchor(i.x,i.z):i.a,q={t:i.t,x:r2(i.x-(a?o[0]:0)),z:r2(i.z-(a?o[1]:0)),r:r2(i.r||0),a};
    if(i.hp<tgType(i.t).hp)q.hp=Math.max(1,Math.round(i.hp));if(!tgDone(i))q.p=Math.max(.01,r2(i.p));return q});
  return {items,land:t.land,paths:t.paths,clear:t.clear,rooms:t.rooms,game:TG.mode==='play'&&G?tgSaved(G):t.game};
}
function tgAnchor(x,z){return TG.wild&&tgWildDist(TG.wild,x,z)<.8?1:0}
async function tgPut(town,o){
  if(TGU.busy&&!(o&&o.final))return false;TGU.busy=true;
  try{
    const r=await fetch('/api/office/town',{method:'PUT',headers:{'Content-Type':'application/json'},
      body:JSON.stringify(Object.assign({town,base:TG.rev,start:!TG.started,company:TG.cid},o||{}))}),d=await r.json().catch(()=>({}));
    if(r.status===409){tgMoved();return false}
    if(!r.ok){toast('Could not keep the town: '+(d.error||r.status),{kind:'err'});return false}
    TG.rev=d.rev;TG.started=true;if(OFFICE.view&&OFFICE.view.town&&!TG.on)OFFICE.view.town.rev=d.rev;return true;
  }catch(e){if(o&&o.final)toast('Could not reach Bento to keep the town. It is still here in this window.',{kind:'err'});return false}
  finally{TGU.busy=false}
}
/* Two windows on one town: say so once, and let the person choose. */
async function tgMoved(){
  if(TGU.asked)return;TGU.asked=true;TG.paused=true;
  const mine=await osDialog({title:'This town was changed in another window',message:'Keep the one you have here, or take the other one?',confirmText:'Keep this one',cancelText:'Take the other'});
  TGU.asked=false;TG.paused=false;if(!TG.on)return;      // they left meanwhile, and leaving kept it
  if(mine)tgPut(tgPack(),{force:true});else{TG.before=JSON.stringify(tgPack());await tgQuiet()}
}
async function tgQuiet(){const w=TG.started;TG.started=false;await tgLeave(false);TG.started=w;officeReload()}
function tgLast(){if(!TG.on||(TG.mode==='edit'&&!TG.dirty))return;
  try{fetch('/api/office/town',{method:'PUT',keepalive:true,headers:{'Content-Type':'application/json'},body:JSON.stringify({town:tgPack(),start:!TG.started,force:true,final:true,company:TG.cid})})}catch(e){}}
/* Draw the whole place again: the land grew, a district moved, a pond was dug. */
function tgRebuild(now){
  TG.ver++;OF3.now=now?1:0;
  try{if(TG.on)OFFICE.view.town=Object.assign({},TG.town,{items:TG.G?[]:TG.town.items,rev:TG.rev});officeLayout()}finally{OF3.now=0}
}
function tgCamera(ms){
  const w=TG.wild;if(!w)return;const phone=OF3.cw<=760,q=w.q0+w.b*(phone?.9:.75);
  of3Go({x:TG_F[0]*q,z:TG_F[1]*q,h:Math.max(3.2,w.b*(phone?1.35:1.12)+(TG.mode==='edit'?1.2:0))},ms||0);OF3.userMoved=true;
}
/* ---------------- every frame, from the Town's own tick ---------------- */
function tgFrame(now){
  if(!TG.on||!TG.G||!TG.live)return;
  let dt=Math.min(.25,(now-TGU.last)/1000);TGU.last=now;
  const cover=tgCovered();if(cover!==TGU.cover){TGU.cover=cover;tgHudPaint(true)}
  tgPan(dt);
  const G=TG.G;
  if(TG.mode==='play'&&!TG.paused&&!cover){
    TGU.acc+=dt*TG.speed;let n=0;while(TGU.acc>=TG_STEP&&n++<14){tgTick(G,TG.W,TG_STEP);TGU.acc-=TG_STEP}
    if(TGU.acc>1)TGU.acc=0;
    if(now-TGU.savedAt>TG_SAVE_S*1000){TGU.savedAt=now;tgPut(tgPack())}
  }
  tgEvents();tgUnitsDraw(now,dt);tgItemsTick(now);tgOverlay(now);
  if(now-(TGU.hudAt||0)>220){TGU.hudAt=now;tgHudPaint()}
  OF3.dirty=true;
}
/* Something is over the town: a window, the app wall, a hidden tab. The game waits. */
function tgCovered(){const b=document.body.classList;if(document.hidden||b.contains('deck-full'))return true;return of3HQ()&&b.contains('has-win')}
function tgItemsTick(now){
  Object.values(TG.item).forEach(e=>{
    if(!tgDone(e.it))tgItemRise(e);
    else if(e.s){tgItemDraw(e.it,true);return}
    if(e.pop){const k=Math.min(1,(now-e.pop)/420),s=1+Math.sin(k*3.1416)*.12*(1-k*.4);e.g.scale.set(s,tgDone(e.it)?s:e.g.scale.y,s);if(k>=1)e.pop=0}
    const hurt=e.it.hurt!==undefined&&TG.G.t-e.it.hurt<.25;if(hurt)e.g.position.x=e.it.x+Math.sin(now/22)*.012;else if(e.shook){e.g.position.x=e.it.x}e.shook=hurt});
}
/* What the rules said happened, as something to see and hear. */
function tgEvents(){
  const G=TG.G;if(!G.ev.length)return;
  G.ev.splice(0).forEach(e=>{
    switch(e.k){
      case 'placed':tgClearUnder(e.item);tgItemDraw(e.item,true);tgWallsAround(e.item);tgSound('place');break;
      case 'built':if(e.free)tgClearUnder(e.item);tgItemDraw(e.item,true);tgWallsAround(e.item);if(!e.free){tgFloat(e.item.x,tgTall(e.item.t),e.item.z,tgType(e.item.t).label+' done');tgSound('built')}break;
      case 'lost':{const l=TG.item[e.item.id];tgItemOff(e.item);tgWallsAround(e.item);tgPoof(e.item.x,e.item.z,6);tgSay('They brought down '+tgA(tgType(e.item.t).label)+'.','bad');tgSound('lost');break}
      case 'robbed':tgSay('They reached the hall and took '+(e.took||'nothing')+'.','bad');tgSound('lost');break;
      case 'gain':tgFloat(e.x,.45,e.z,'+'+e.n,e.kind);tgSound('gain');break;
      case 'spent':{const q=TG.node[e.node.id];if(q)tgNodeAt(q.m,q.i,q.n,0);tgForget(e.node);if(e.node.k==='wood')tgPoof(e.node.x,e.node.z,2);break}
      case 'dry':tgSay('Nothing left nearby to '+({wood:'cut',stone:'dig',gold:'dig',food:'pick'}[e.unit.ck]||'gather')+'. Give them something else to do.');break;
      case 'born':tgPoof(e.unit.x,e.unit.z,1);tgSound('born');break;
      case 'gone':tgPoof(e.unit.x,e.unit.z,3);if(TGU.sel&&TGU.sel.unit===e.unit)tgSelect(null);break;
      case 'age':tgAged(e.age);break;
      case 'day':if(e.day%5===0)tgSay('Day '+e.day+' in your '+TG_T.ages[G.age].label.toLowerCase()+'.');break;
      case 'warn':TGU.mark={x:e.x,z:e.z,until:performance.now()+24000};tgSay('Raiders are landing at the red ring in about 20 seconds.','bad',7000);tgSound('horn');break;
      case 'raid':TGU.mark={x:e.x,z:e.z,until:performance.now()+9000};tgSay(e.n+' raiders are ashore.','bad');tgSound('horn');break;
      case 'raidover':tgSay(e.won?'You held them off'+(e.gold?' and found '+e.gold+' gold':'')+'.':'They have gone. Time to rebuild.',e.won?'good':'');tgSound(e.won?'good':'place');tgPut(tgPack());break;
      case 'travellers':tgSay(e.n===1?'A traveller has settled here.':e.n+' travellers have settled here.','good');tgSound('good');break;
      case 'offer':if(G.offer)tgSound('coin');tgHudPaint(true);break;
      case 'chest':tgChest(e.node);tgSay('Something washed up. Tap the chest to open it.','good');break;
      case 'opened':tgFloat(e.node.x,.5,e.node.z,'+ '+e.text);tgSound('coin');if(TGU.chest){TG.live.remove(TGU.chest);TGU.chest=null}break;
      case 'harvest':tgSay('A good harvest: farms give double for a while.','good');break;
      case 'goal':tgSay('✓ '+e.goal.text+(Object.keys(e.goal.give).length?'. '+tgCostWords(e.goal.give)+' for that.':'. This is a city people will talk about.'),'good');tgSound('good');if(e.goal.id==='monument')tgFireworks();break;
    }
  });
}
function tgA(w){return (/^[aeiou]/i.test(w)?'an ':'a ')+w.toLowerCase()}
function tgCostWords(c){return Object.keys(c).map(k=>c[k]+' '+k).join(', ')}
function tgForget(n){const a=tgAnchor(n.x,n.z),o=a?TG.o:[0,0];if(TG.town.clear.length<TG_T.max.clear)TG.town.clear.push([Math.round((n.x-o[0])*100)/100,Math.round((n.z-o[1])*100)/100,.08,a])}
/* Trees, bushes and rocks where something is going up. */
function tgClearUnder(it){
  tgHideScenery(it.x,it.z,0,it);const G=TG.G;
  G.nodes=G.nodes.filter(n=>{if(!tgIn(it,n.x,n.z,.1))return true;const q=TG.node[n.id];if(q)tgNodeAt(q.m,q.i,q.n,0);return false});
}
function tgWallsAround(it){if(it.t!=='wall'&&it.t!=='gate')return;TG.G.items.forEach(i=>{if(i!==it&&(i.t==='wall'||i.t==='gate')&&Math.hypot(i.x-it.x,i.z-it.z)<.76)tgItemDraw(i)})}
function tgAged(age){
  const a=TG_T.ages[age];tgSay('Your town is now '+tgA(a.label)+'. There is more land, and more to build.','good',6500);tgSound('age');tgFireworks();
  tgRebuild(true);Object.values(TG.item).forEach((e,i)=>e.pop=performance.now()+(i%12)*30);tgHudPaint(true);setTimeout(tgThumbs,900);tgPut(tgPack());
}
/* ---------------- people, drawn ----------------
   Small townsfolk as a few instanced boxes: legs that step, a tunic in the colour of the job, a
   hat, what they carry. They are the game's, not your agents, and only here while you play. */
var TG_COL={'':'#d8cbb4',food:'#7fae4f',wood:'#b5793f',stone:'#8d95a3',gold:'#e0b13a',build:'#d98a4a',g:'#3f6fc0',r:'#8f2f36'};
var TG_SKIN=['#f0c8a4','#d9a57c','#b97e55','#8a5a3c','#6b4430'];
function tgAttach(S){
  const T=OF3.T,N=TG_T.max.folk+TG_T.max.guards+24,U=TG.units={n:N};
  const inst=(bag)=>{const m=new T.InstancedMesh(islMesh(bag,new T.MeshStandardMaterial({vertexColors:true,roughness:.8})).geometry,new T.MeshStandardMaterial({vertexColors:true,roughness:.8}),N);
    m.instanceColor=new T.InstancedBufferAttribute(new Float32Array(N*3).fill(1),3);m.count=0;m.frustumCulled=false;m.userData.keep=1;if(OF3.hq)m.castShadow=true;TG.live.add(m);return m};
  const B=f=>{const b=islBag();f(b);return b};
  U.legs=inst(B(b=>islBox(b,.045,.12,.05,0,-.06,0,'#ffffff')));
  U.body=inst(B(b=>{const g=new T.CylinderGeometry(.045,.075,.15,10);g.translate(0,.075,0);islAdd(b,g,null,'#ffffff')}));
  U.arm=inst(B(b=>islBox(b,.03,.12,.035,0,-.055,0,'#ffffff')));
  U.head=inst(B(b=>{const g=new T.SphereGeometry(.052,12,9);islAdd(b,g,null,'#ffffff')}));
  U.hat=inst(B(b=>{const g=new T.ConeGeometry(.068,.075,12);g.translate(0,.055,0);islAdd(b,g,null,'#ffffff');const r=new T.CylinderGeometry(.08,.08,.012,14);r.translate(0,.02,0);islAdd(b,r,null,'#e8e8e8')}));
  U.pack=inst(B(b=>{const g=islRound(.09,.08,.075,.015);islAdd(b,g,null,'#ffffff')}));
  U.tool=inst(B(b=>{islBox(b,.012,.17,.012,0,-.04,0,'#8a6442');islBox(b,.07,.028,.02,.015,-.12,0,'#c9ced8')}));
  const ring=(r,c)=>{const m=new T.Mesh(new T.RingGeometry(r*.86,r,40),new T.MeshBasicMaterial({color:c,transparent:true,opacity:.95,depthWrite:false,side:T.DoubleSide}));m.rotation.x=-Math.PI/2;m.visible=false;m.renderOrder=3;TG.live.add(m);return m};
  TG.ring=ring(1,'#ffffff');TG.markRing=ring(.8,'#ef4444');TG.brush=ring(1,'#7dd3fc');TG.rallyRing=ring(.22,'#7fb0ff');
  TG.shots=[];for(let i=0;i<14;i++){const m=new T.Mesh(new T.CylinderGeometry(.009,.009,.26,5),new T.MeshBasicMaterial({color:'#4a3a2c'}));m.visible=false;TG.live.add(m);TG.shots.push(m)}
  TG.ghost=null;if(TGU.tool&&TGU.tool.t)tgGhost();TGU.chest=null;
  const c=TG.G&&TG.G.nodes.find(n=>n.k==='chest');if(c)tgChest(c);
}
function tgChest(n){const T=OF3.T,b=islBag();islBox(b,.2,.1,.14,0,.05,0,'#8a5a34',null,0,ISL_K.wood);const g=new T.CylinderGeometry(.07,.07,.2,12,1,false,0,Math.PI);g.rotateZ(Math.PI/2);g.translate(0,.1,0);islAdd(b,g,null,'#9a673c');islBox(b,.03,.06,.02,0,.1,.075,'#f0c94a');
  const m=islMesh(b,new T.MeshStandardMaterial({vertexColors:true,roughness:.6}));m.position.set(n.x,ISL.top,n.z);m.rotation.y=.6;if(TGU.chest)TG.live.remove(TGU.chest);TGU.chest=m;TG.live.add(m)}
function tgUnitsDraw(now,dt){
  const U=TG.units,T=OF3.T,G=TG.G;if(!U)return;
  const c=new T.Color(),M=new T.Matrix4(),R=new T.Matrix4(),base=new T.Matrix4(),q=new T.Quaternion(),one=new T.Vector3(1,1,1),up=new T.Vector3(0,1,0);let n=0,arms=0,legs=0,packs=0,tools=0;
  const set=(m,i,x,y,z,rx,col)=>{R.makeRotationX(rx||0);R.setPosition(x,y,z);M.multiplyMatrices(base,R);m.setMatrixAt(i,M);if(col)m.setColorAt(i,c.set(col))};
  G.units.forEach(u=>{
    if(n>=U.n)return;
    // smoothed between the rules' steps, and turned the short way round
    const f=u.dx===undefined?1:Math.min(1,dt*14);u.dx=u.dx===undefined?u.x:u.dx+(u.x-u.dx)*f;u.dz=u.dz===undefined?u.z:u.dz+(u.z-u.dz)*f;u.dy=u.dy===undefined?u.yaw:of3Turn(u.dy,u.yaw,dt*10);
    const walk=u.move&&(u.st!=='work'),t=now/1000*(TG.paused?0:TG.speed),sw=walk?Math.sin(t*11+u.ph):0,hit=u.st==='work'||u.st==='build'||u.st==='fight',sg=hit?Math.sin(t*8+u.ph):0;
    const bob=walk?Math.abs(sw)*.014:0,big=u.k==='v'?1:1.12;
    base.compose(new T.Vector3(u.dx,ISL.top+bob,u.dz),q.setFromAxisAngle(up,u.dy),one.set(big,big,big));
    const col=u.k==='g'?TG_COL.g:u.k==='r'?TG_COL.r:u.site?TG_COL.build:TG_COL[u.job||''],skin=TG_SKIN[Math.floor(u.ph*7)%5],hurt=u.hurt!==undefined&&G.t-u.hurt<.12;
    set(U.legs,legs++,-.03,.12,0,sw*.6,u.k==='r'?'#3a2a2c':'#5a4a3c');set(U.legs,legs++,.03,.12,0,-sw*.6,u.k==='r'?'#3a2a2c':'#5a4a3c');
    set(U.body,n,0,.11,0,hit?.12+sg*.1:walk?.06:0,hurt?'#ffffff':col);
    set(U.arm,arms++,-.075,.245,0,hit?-1.1+sg*.7:-sw*.6,col);set(U.arm,arms++,.075,.245,0,hit?-1.1+sg*.7:sw*.6,col);
    set(U.head,n,0,.31,hit?.02:0,0,skin);set(U.hat,n,0,.325,hit?.02:0,0,u.k==='g'?'#c9ced8':u.k==='r'?'#5c1f26':['#c9a45c','#a8804a','#d8bd7c'][Math.floor(u.ph*5)%3]);
    if(u.n>1&&u.ck&&u.k==='v')set(U.pack,packs++,0,.2,-.085,0,TG_COL[u.ck]);
    if(hit)set(U.tool,tools++,.075,.17,.1,-1.1+sg*.7,'#ffffff');
    n++;
  });
  [[U.body,n],[U.head,n],[U.hat,n],[U.legs,legs],[U.arm,arms],[U.pack,packs],[U.tool,tools]].forEach(p=>{p[0].count=p[1];p[0].instanceMatrix.needsUpdate=true;if(p[0].instanceColor)p[0].instanceColor.needsUpdate=true});
  // trees shake where somebody is cutting
  TGU.shake=TGU.shake||{};const on={};G.units.forEach(u=>{if(u.st==='work'&&u.node&&TG.node[u.node]&&TG.node[u.node].n.k==='wood')on[u.node]=1});
  Object.keys(on).forEach(k=>{const e=TG.node[k];tgNodeAt(e.m,e.i,e.n,1,TG.paused?0:Math.sin(now/60)*.03);TGU.shake[k]=1});
  Object.keys(TGU.shake).forEach(k=>{if(!on[k]){const e=TG.node[k];if(e&&G.nodes.includes(e.n))tgNodeAt(e.m,e.i,e.n,1);delete TGU.shake[k]}});
  // arrows
  TG.shots.forEach((m,i)=>{const s=G.shots[i];m.visible=!!s;if(!s)return;const k=s.t/.28,y=1.2+(.25-1.2)*k;m.position.set(s.x0+(s.x1-s.x0)*k,y,s.z0+(s.z1-s.z0)*k);
    m.quaternion.setFromUnitVectors(up,new T.Vector3(s.x1-s.x0,-.95,s.z1-s.z0).normalize())});
  // rings: what is chosen, where they land, where guards gather
  const sel=TGU.sel,y=ISL.top+.03,R0=TG.ring;R0.visible=!!sel&&!TGU.tool;
  if(sel&&R0.visible){const o=sel.unit||sel.item||sel.room;const r=sel.unit?.17:sel.item?Math.hypot(tgType(sel.item.t).w,tgType(sel.item.t).d)/2+.08:2.35;R0.position.set(sel.unit?sel.unit.dx:sel.room?sel.room.cx/OF3_U:o.x,y,sel.unit?sel.unit.dz:sel.room?sel.room.cy/OF3_U:o.z);R0.scale.setScalar(r)}
  const mk=TGU.mark,on2=mk&&now<mk.until;TG.markRing.visible=!!on2;if(on2){TG.markRing.position.set(mk.x,y,mk.z);TG.markRing.scale.setScalar(.8+.35*Math.abs(Math.sin(now/260)))}
  const ra=G.rally;TG.rallyRing.visible=!!ra;if(ra)TG.rallyRing.position.set(ra.x,y,ra.z);
}
function tgPoof(x,z,n){for(let i=0;i<n;i++)islPuff(x+(Math.random()-.5)*.4,ISL.top+.15+Math.random()*.2,z+(Math.random()-.5)*.4,.22,.9,true)}
function tgFireworks(){TGU.fire=performance.now()+4200;TGU.fireN=0}
/* ---------------- words over the picture ---------------- */
function tgFloat(x,y,z,text,kind){TGU.fl.push({x,y:ISL.top+y,z,text,kind,at:performance.now()});if(TGU.fl.length>14)TGU.fl.shift()}
function tgOverlay(now){
  const lay=TGU.el&&TGU.el.querySelector('.tg-over');if(!lay)return;
  const T=OF3.T,G=TG.G,want=[];
  if(TGU.fire&&now<TGU.fire&&now-(TGU.fireAt||0)>330){TGU.fireAt=now;const w=TG.wild,p=(Math.random()*2-1)*w.a*.8,q=w.q0+w.b*(.3+Math.random()*1.2);TGU.fl.push({x:TG_RT[0]*p+TG_F[0]*q,y:1.8+Math.random()*1.4,z:TG_RT[1]*p+TG_F[1]*q,boom:1+Math.floor(Math.random()*5),at:now})}
  TGU.fl=TGU.fl.filter(f=>now-f.at<(f.boom?900:1300));
  TGU.fl.forEach(f=>{const k=(now-f.at)/(f.boom?900:1300);want.push({c:f.boom?'tg-boom b'+f.boom:'tg-fl'+(f.kind?' '+f.kind:''),t:f.text||'',p:[f.x,f.y+(f.boom?0:k*.5),f.z],o:1-k*k,s:f.boom?.3+k*1.5:1})});
  G.items.forEach(i=>{const D=tgType(i.t);if(!tgDone(i))want.push({c:'tg-barl build',w:i.p,p:[i.x,ISL.top+.35+tgTall(i.t)*.6,i.z],o:1});
    else if(i.hp<D.hp&&i.hurt!==undefined&&G.t-i.hurt<6)want.push({c:'tg-barl hurt',w:i.hp/D.hp,p:[i.x,ISL.top+.3+tgTall(i.t),i.z],o:1})});
  G.units.forEach(u=>{if(u.hurt!==undefined&&G.t-u.hurt<3)want.push({c:'tg-barl '+(u.k==='r'?'hurt':'build')+' sm',w:Math.max(0,u.hp/(TG_R.hp[u.k]*(u.k==='r'?1+.12*Math.max(0,G.age-1):1))),p:[u.dx,ISL.top+.5,u.dz],o:1})});
  const off=OF3.off||{x:0,y:0,sx:1,sy:1};
  while(lay.children.length<want.length)lay.appendChild(document.createElement('div'));
  [...lay.children].forEach((e,i)=>{const w=want[i];if(!w){if(e.style.display!=='none')e.style.display='none';return}
    const s=of3Project(new T.Vector3(w.p[0],w.p[1],w.p[2]));e.style.display='';if(e.className!==w.c)e.className=w.c;const txt=w.t||'';if(e.textContent!==txt)e.textContent=txt;
    if(w.w!==undefined)e.style.setProperty('--w',Math.round(Math.min(1,w.w)*100)+'%');e.style.opacity=w.o;
    e.style.transform='translate('+Math.round(TGU.ox+s.x*(off.sx||1))+'px,'+Math.round(TGU.oy+s.y*(off.sy||1))+'px) translate(-50%,-50%)'+(w.s&&w.s!==1?' scale('+w.s.toFixed(2)+')':'')});
  const a=OF3.cv.getBoundingClientRect(),b=TGU.el.getBoundingClientRect();TGU.ox=a.left-b.left;TGU.oy=a.top-b.top;
}
/* ---------------- sound: a few short notes, no files ---------------- */
function tgMuted(){try{return localStorage.getItem('town.sound')==='0'}catch(e){return false}}
function tgSound(k){
  if(tgMuted()||!TG.on)return;const now=performance.now();TGU.sn=TGU.sn||{};if(now-(TGU.sn[k]||0)<(k==='gain'?700:120))return;TGU.sn[k]=now;
  try{
    const A=TGU.sound||(TGU.sound=new (window.AudioContext||window.webkitAudioContext)());if(A.state==='suspended')A.resume();
    const N={gain:[[880,.05,.03]],place:[[196,.07,.09],[147,.09,.08,.05]],built:[[523,.1,.06],[659,.12,.06,.09],[784,.18,.06,.18]],born:[[587,.08,.05],[880,.1,.04,.07]],coin:[[1175,.07,.05],[1568,.14,.05,.07]],good:[[523,.12,.06],[659,.12,.06,.1],[784,.12,.06,.2],[1047,.26,.06,.3]],
      age:[[392,.16,.07],[523,.16,.07,.15],[659,.16,.07,.3],[784,.4,.08,.45],[523,.4,.05,.45]],horn:[[147,.45,.09],[220,.7,.09,.4]],lost:[[165,.2,.09],[123,.35,.09,.15]],no:[[185,.09,.06],[165,.12,.06,.08]]}[k]||[];
    N.forEach(n=>{const o=A.createOscillator(),g=A.createGain(),t=A.currentTime+(n[3]||0);o.type=k==='horn'?'sawtooth':k==='place'||k==='lost'?'triangle':'sine';o.frequency.value=n[0];g.gain.setValueAtTime(0,t);g.gain.linearRampToValueAtTime(n[2],t+.012);g.gain.exponentialRampToValueAtTime(.0001,t+n[1]+.08);o.connect(g).connect(A.destination);o.start(t);o.stop(t+n[1]+.1)});
  }catch(e){}
}
function tgSoundOff(){try{TGU.sound&&TGU.sound.close()}catch(e){}TGU.sound=null}
/* ---------------- pointing at things ---------------- */
function tgGroundAt(cx,cy){
  const T=OF3.T,r=OF3.cv.getBoundingClientRect(),v=new T.Vector2((cx-r.left)/r.width*2-1,-(cy-r.top)/r.height*2+1),ray=TGU.ray||(TGU.ray=new T.Raycaster());
  ray.setFromCamera(v,OF3.cam);const p=new T.Vector3();return ray.ray.intersectPlane(new T.Plane(new T.Vector3(0,1,0),-ISL.top),p)?{x:p.x,z:p.z}:null;
}
function tgScreen(x,y,z){const r=OF3.cv.getBoundingClientRect(),s=of3Project(new OF3.T.Vector3(x,y,z));return {x:r.left+s.x*r.width/OF3.cw,y:r.top+s.y*r.height/OF3.ch}}
/* What is under the pointer: a chest, a person, a building, a tree, a department, or the ground. */
function tgAt(cx,cy,touch){
  const G=TG.G,g=tgGroundAt(cx,cy),px=OF3.ch/2/OF3.view.h*(OF3.cv.getBoundingClientRect().height/OF3.ch),pad=touch?12:4;let best=null,bd=1e9;
  const see=(o,x,y,z,r)=>{const s=tgScreen(x,y,z),d=Math.hypot(s.x-cx,s.y-cy)/(r*px+pad);if(d<1&&d<bd){bd=d;best=o}};
  G.nodes.forEach(n=>{if(n.k==='chest')see({node:n},n.x,ISL.top+.08,n.z,.3)});if(best)return best;
  G.units.forEach(u=>see({unit:u},u.dx===undefined?u.x:u.dx,ISL.top+.2,u.dz===undefined?u.z:u.dz,.17));if(best)return best;
  const hit=G.items.filter(i=>g&&tgIn(i,g.x,g.z,.04));if(hit.length)return {item:hit.sort((a,b)=>tgType(a.t).w-tgType(b.t).w)[0]};
  G.items.forEach(i=>{const h=tgTall(i.t);see({item:i},i.x,ISL.top+h*.5,i.z,Math.max(tgType(i.t).w*.5,h*.4))});if(best)return best;
  G.nodes.forEach(n=>see({node:n},n.x,ISL.top+(n.k==='wood'?.4:.1),n.z,n.k==='wood'?.3:.22));if(best)return best;
  if(g&&TG.mode==='edit'){const r=OFFICE.L.rooms.find(q=>Math.abs(g.x*OF3_U-q.cx)<q.w/2&&Math.abs(g.z*OF3_U-q.cy)<q.h/2);if(r)return {room:r}}
  return g?{ground:g}:null;
}
function tgPan(dt){
  const k=TGU.keys,x=(k.right?1:0)-(k.left?1:0),y=(k.up?1:0)-(k.down?1:0);if(!x&&!y||!OF3.view)return;
  const s=OF3.view.h*1.1*dt,g=of3Ground(x*s,y*s);tgLook(OF3.view.x+g.x,OF3.view.z+g.z,OF3.view.h);
}
function tgLook(x,z,h){const m=30;OF3.anim=null;OF3.userMoved=true;of3Frame({x:Math.max(-m,Math.min(m,x)),z:Math.max(-m,Math.min(m,z)),h:Math.max(1.6,Math.min(16,h))})}
function tgZoom(f,cx,cy){const a=cx===undefined?null:tgGroundAt(cx,cy),v=OF3.view;tgLook(v.x,v.z,v.h*f);if(!a)return;const b=tgGroundAt(cx,cy);if(b)tgLook(OF3.view.x+a.x-b.x,OF3.view.z+a.z-b.z,OF3.view.h)}
function tgInput(pad){
  const P=TGU.ptr;
  pad.addEventListener('contextmenu',e=>{e.preventDefault()});
  pad.addEventListener('wheel',e=>{e.preventDefault();e.stopPropagation();tgZoom(e.deltaY>0?1.1:1/1.1,e.clientX,e.clientY)},{passive:false});
  pad.addEventListener('pointerdown',e=>{
    try{pad.setPointerCapture(e.pointerId)}catch(x){}pad.focus({preventScroll:true});
    if(TGU.menu)tgMenu(false);
    P[e.pointerId]={x:e.clientX,y:e.clientY,x0:e.clientX,y0:e.clientY,t:performance.now()};TGU.moved=false;const ids=Object.keys(P);
    if(ids.length===2){const[a,b]=ids.map(i=>P[i]);TGU.pinch={d:Math.hypot(a.x-b.x,a.y-b.y)||1,h:OF3.view.h,a:Math.atan2(b.y-a.y,b.x-a.x)};TGU.drag=null;tgStrokeEnd(true);return}
    const right=e.button===2||e.button===1,tool=TGU.tool;
    if(!right&&tool&&(tool.brush||tool.line)){tgStroke(e.clientX,e.clientY,true);TGU.drag='tool';return}
    if(!right&&!tool&&TG.mode==='edit'){const at=tgAt(e.clientX,e.clientY,e.pointerType==='touch'),s=TGU.sel;
      if(at&&s&&((at.item&&at.item===s.item)||(at.room&&s.room&&at.room.name===s.room.name&&at.room.kind===s.room.kind))){const g=tgGroundAt(e.clientX,e.clientY),o=s.item||{x:s.room.cx/OF3_U,z:s.room.cy/OF3_U};TGU.carry={x:o.x-g.x,z:o.z-g.z,ox:o.x,oz:o.z};TGU.drag='carry';return}}
    TGU.drag='pan';TGU.right=right;
  });
  pad.addEventListener('pointermove',e=>{
    const p=P[e.pointerId];TGU.at={x:e.clientX,y:e.clientY};
    if(!p){tgHover(e.clientX,e.clientY);return}
    const dx=e.clientX-p.x,dy=e.clientY-p.y;p.x=e.clientX;p.y=e.clientY;
    if(Math.hypot(p.x-p.x0,p.y-p.y0)>(e.pointerType==='touch'?9:5))TGU.moved=true;
    const ids=Object.keys(P),k=2*OF3.view.h/OF3.cv.getBoundingClientRect().height;
    if(ids.length===2&&TGU.pinch){const[a,b]=ids.map(i=>P[i]),d=Math.hypot(a.x-b.x,a.y-b.y)||1,g=of3Ground(-dx*k/2,dy*k/2),w=Math.atan2(b.y-a.y,b.x-a.x),tw=w-TGU.pinch.a;TGU.moved=true;TGU.pinch.a=w;tuYaw(Math.atan2(Math.sin(tw),Math.cos(tw)),tuMiddle());tgLook(OF3.view.x+g.x,OF3.view.z+g.z,TGU.pinch.h*TGU.pinch.d/d);return}
    if(TGU.drag==='tool'){tgStroke(e.clientX,e.clientY);return}
    if(TGU.drag==='carry'){if(TGU.moved)tgCarry(e.clientX,e.clientY);return}
    if(TGU.drag==='pan'&&TGU.moved){const g=of3Ground(-dx*k,dy*k);tgLook(OF3.view.x+g.x,OF3.view.z+g.z,OF3.view.h)}
  });
  const up=e=>{const p=P[e.pointerId];delete P[e.pointerId];if(!p)return;
    if(TGU.pinch){if(!Object.keys(P).length)TGU.pinch=null;TGU.drag=null;return}
    const d=TGU.drag;TGU.drag=null;
    if(d==='tool'){tgStrokeEnd();return}
    if(d==='carry'){tgCarryEnd();return}
    if(e.type==='pointerup'&&!TGU.moved){if(TGU.right){if(TGU.tool)tgTool(null);else tgSelect(null)}else tgTap(e.clientX,e.clientY,e.pointerType==='touch')}
    TGU.right=false};
  pad.addEventListener('pointerup',up);pad.addEventListener('pointercancel',up);
}
function tgHover(cx,cy){
  if(TGU.tool)return tgGhostAt(cx,cy);
  if(performance.now()-(TGU.hv||0)<90)return;TGU.hv=performance.now();
  const a=tgAt(cx,cy),pad=TGU.el&&TGU.el.querySelector('.tg-pad');if(pad)pad.style.cursor=a&&!a.ground?'pointer':'grab';
}
function tgTap(cx,cy,touch){
  const G=TG.G;
  if(TGU.tool&&TGU.tool.t){tgGhostAt(cx,cy);return tgPut1(touch)}
  if(TGU.tool&&TGU.tool.rally){const g=tgGroundAt(cx,cy);if(g&&TG.W.dist(g.x,g.z)<-.2){G.rally=g;tgSay('Guards gather there.');tgSound('place')}tgTool(null);return}
  const a=tgAt(cx,cy,touch);if(!a)return tgSelect(null);
  if(a.node&&a.node.k==='chest'){tgOpenChest(G,a.node);return}
  if(TG.mode==='play'){
    const who=TGU.sel&&TGU.sel.unit&&TGU.sel.unit.k==='v'&&TGU.sel.unit.hp>0?TGU.sel.unit:null;
    if(a.node||(a.item&&(tgType(a.item.t).feeds||!tgDone(a.item))&&who)){const u=tgSend(G,a.node||a.item,who);
      if(u){TGU.fl.push({x:(a.node||a.item).x,y:ISL.top+.6,z:(a.node||a.item).z,text:({wood:'Cut here',stone:'Dig here',gold:'Dig here',food:'Gather here'}[u.job]||'Build here'),at:performance.now()});tgSound('born');if(!who)tgSelect({unit:u})}else tgSay('Everyone is busy. Press New person to grow.');return}
  }
  tgSelect(a.unit||a.item||a.room?a:null);
}
function tgSelect(s){TGU.sel=s;tgSelPaint()}
/* ---------------- the piece in your hand ---------------- */
function tgTool(t){
  TGU.tool=t;if(t)TGU.sel=null;if(TG.ghost){TG.live&&TG.live.remove(TG.ghost);TG.ghost=null}
  if(TG.brush)TG.brush.visible=false;if(t&&t.t){tgGhost();if(TGU.at)tgGhostAt(TGU.at.x,TGU.at.y)}
  tgSelPaint();tgBarPaint();
}
function tgGhost(){
  const T=OF3.T,t=TGU.tool.t,g=tgItemMesh({t,x:0,z:0,r:0,v:1,age:tgAge()});
  g.traverse(o=>{if(o.isMesh){o.castShadow=false;o.material=new T.MeshBasicMaterial({vertexColors:true,transparent:true,opacity:.72,depthWrite:false})}});
  const D=tgType(t),b=new T.Mesh(new T.PlaneGeometry(D.w+.1,D.d+.1),new T.MeshBasicMaterial({color:'#4ade80',transparent:true,opacity:.45,depthWrite:false,side:T.DoubleSide}));b.rotation.x=-Math.PI/2;b.position.y=.02;g.add(b);g.base=b;
  if(TG.ghost)TG.live.remove(TG.ghost);g.visible=false;TG.ghost=g;TG.live.add(g);
}
function tgSnap(t,x,z){if(!tgType(t).grid)return [x,z];const o=TG.o;return [Math.round((x-o[0])/.5)*.5+o[0],Math.round((z-o[1])/.5)*.5+o[1]]}
function tgGhostAt(cx,cy){
  const q=TGU.tool,g=tgGroundAt(cx,cy);if(!q||!g)return;
  if(q.brush){const b=TG.brush;b.visible=true;b.position.set(g.x,ISL.top+.05,g.z);b.scale.setScalar(q.r);return}
  if(!q.t||!TG.ghost)return;
  const p=tgSnap(q.t,g.x,g.z);if(q.turn===undefined)q.turn=tgType(q.t).grid?0:Math.PI/4;
  let r=q.turn;if(tgType(q.t).shore||tgType(q.t).water)r=q.turned?q.turn:tgShoreTurn(p[0],p[1],q.turn);
  q.x=p[0];q.z=p[1];q.r2=r;q.why=(TG.mode==='play'?tgMay(TG.G,q.t):TG.G.items.length>=TG_T.max.items?'The town is full.':tgType(q.t).one&&TG.G.items.some(i=>i.t===q.t)?'A town has one of these.':'')||tgFits(TG.G,TG.W,q.t,q.x,q.z,r);
  TG.ghost.visible=true;TG.ghost.position.set(q.x,ISL.top,q.z);TG.ghost.rotation.y=r;TG.ghost.base.material.color.set(q.why?'#f87171':'#4ade80');tgWhyPaint(q.why);
}
/* A dock and a bridge turn themselves across the shore. */
function tgShoreTurn(x,z,d){const e=.25,gx=TG.W.dist(x+e,z)-TG.W.dist(x-e,z),gz=TG.W.dist(x,z+e)-TG.W.dist(x,z-e);return Math.hypot(gx,gz)<.02?d:Math.atan2(gx,gz)}
function tgPut1(touch){
  const q=TGU.tool;if(!q||q.x===undefined)return;
  if(q.why){tgSay(q.why,'bad');tgSound('no');return}
  if(TG.mode==='edit')tgMark();
  const got=tgPlace(TG.G,TG.W,q.t,q.x,q.z,q.r2||0,TG.mode==='edit');
  if(got.why){tgSay(got.why,'bad');tgSound('no');return}
  got.item.a=tgAnchor(q.x,q.z);TG.dirty=true;tgSound('place');
  // one of a kind, or no more to pay with: put it down
  if(TG.mode==='play'&&tgMay(TG.G,q.t)||tgType(q.t).one)tgTool(null);else if(touch&&TG.ghost)TG.ghost.visible=false;
}
/* Lines of wall, and brushes: drawn while the finger is down, made real when it lifts. */
function tgStroke(cx,cy,first){
  const q=TGU.tool,g=tgGroundAt(cx,cy);if(!g)return;
  if(q.line){tgGhostAt(cx,cy);if(first){TGU.line=null;if(TG.mode==='edit')tgMark()}
    const a=TGU.line||[q.x,q.z],n=Math.max(1,Math.round(Math.max(Math.abs(q.x-a[0]),Math.abs(q.z-a[1]))/.5));
    for(let i=TGU.line?1:0;i<=(TGU.line?n:0);i++){const p=tgSnap(q.t,a[0]+(q.x-a[0])*i/n,a[1]+(q.z-a[1])*i/n);if(!tgFits(TG.G,TG.W,q.t,p[0],p[1],0)){const r=tgPlace(TG.G,TG.W,q.t,p[0],p[1],0,TG.mode==='edit');if(r.item){r.item.a=tgAnchor(p[0],p[1]);TG.dirty=true}else if(r.why&&first)tgSay(r.why,'bad')}else if(first&&q.why){tgSay(q.why,'bad');tgSound('no')}}
    TGU.line=[q.x,q.z];return}
  if(first){tgMark();TGU.strokeN=0}
  tgGhostAt(cx,cy);const l=TGU.lastDab;if(!first&&l&&Math.hypot(l.x-g.x,l.z-g.z)<q.r*.55)return;TGU.lastDab=g;
  const a=tgAnchor(g.x,g.z),o=a?TG.o:[0,0],r2=v=>Math.round(v*100)/100,row=[r2(g.x-o[0]),r2(g.z-o[1]),q.r,a],t=TG.town,m=TG_T.max;
  if(q.brush==='path'){if(t.paths.length>=m.paths)return tgSay('That is all the path a town can have.','bad');if(TG.W.dist(g.x,g.z)>-.1)return;t.paths.push(row);tgDabShow(g,q.r,'#d9cbb0')}
  else if(q.brush==='clear'){if(t.clear.length<m.clear)t.clear.push(row);tgHideScenery(g.x,g.z,q.r);TG.G.nodes=TG.G.nodes.filter(n=>{if(Math.hypot(n.x-g.x,n.z-g.z)>q.r)return true;const e=TG.node[n.id];if(e)tgNodeAt(e.m,e.i,e.n,0);return false})}
  else if(q.brush==='erase'){TG.G.items.filter(i=>Math.hypot(i.x-g.x,i.z-g.z)<q.r&&i.t!=='hall').forEach(i=>{tgRaze(TG.G,i);tgItemOff(i);tgWallsAround(i);tgPoof(i.x,i.z,1)});
    t.paths=t.paths.filter(p=>{const w=p[3]?TG.o:[0,0],hit=Math.hypot(p[0]+w[0]-g.x,p[1]+w[1]-g.z)<q.r;if(hit)TGU.redraw=1;return !hit})}
  else{const up=q.brush==='land';if(t.land.length>=m.land)return tgSay('That is as much as the land can be changed.','bad');
    if(!up){const w=tgNoDig(g.x,g.z,q.r);if(w){if(first)tgSay(w,'bad');return}}
    t.land.push(row.concat(up?1:-1));tgDabShow(g,q.r,up?'#8fbf6a':'#4fa7c4')}
  TG.dirty=true;TGU.strokeN=(TGU.strokeN||0)+1;
}
function tgNoDig(x,z,r){
  if(TG.G.items.some(i=>Math.hypot(i.x-x,i.z-z)<r+tgType(i.t).w*.6&&!tgType(i.t).water))return 'Something stands there. Move it first.';
  if(TG.W.obst.some(o=>!o.tree&&!o.flat&&!o.rect&&Math.hypot(o.x-x,o.z-z)<r+o.r+.15))return 'A house stands there.';return '';
}
function tgDabShow(g,r,c){const T=OF3.T,m=new T.Mesh(new T.CircleGeometry(r,28),new T.MeshBasicMaterial({color:c,transparent:true,opacity:.75,depthWrite:false}));m.rotation.x=-Math.PI/2;m.position.set(g.x,ISL.top+.012,g.z);TG.live.add(m)}
function tgStrokeEnd(cancel){
  const q=TGU.tool;TGU.line=null;TGU.lastDab=null;if(cancel||!q||!q.brush)return;
  if((TGU.strokeN&&(q.brush==='path'||q.brush==='land'||q.brush==='water'))||TGU.redraw){TGU.redraw=0;tgRebuild(true)}TGU.strokeN=0;
}
/* Dragging something that already stands. */
function tgCarry(cx,cy){
  const s=TGU.sel,c=TGU.carry,g=tgGroundAt(cx,cy);if(!s||!g)return;
  if(s.item){const p=tgSnap(s.item.t,g.x+c.x,g.z+c.z),e=TG.item[s.item.id];c.nx=p[0];c.nz=p[1];c.why=tgFits(TG.G,TG.W,s.item.t,p[0],p[1],s.item.r||0,s.item);
    if(e)e.g.position.set(p[0],tgHeightAt(s.item)+.06,p[1]);TG.ring.material.color.set(c.why?'#f87171':'#4ade80');TG.ring.visible=true;tgWhyPaint(c.why);s.item._drag=1;TG.ring.position.set(p[0],ISL.top+.03,p[1])}
  else if(s.room){c.nx=g.x+c.x;c.nz=g.z+c.z;c.why=tgRoomWhy(s.room,c.nx,c.nz);if(!TG.hold){TG.hold=tgRoomGhost(s.room);TG.live.add(TG.hold)}TG.hold.position.set(c.nx,ISL.top+.04,c.nz);TG.hold.children[0].material.color.set(c.why?'#f87171':'#4ade80');tgWhyPaint(c.why)}
}
function tgRoomGhost(r){const T=OF3.T,g=new T.Group(),w=r.w/OF3_U,d=r.h/OF3_U,m=new T.Mesh(new T.BoxGeometry(w,1,d),new T.MeshBasicMaterial({color:'#4ade80',transparent:true,opacity:.5,depthWrite:false}));m.position.y=.5;g.add(m);return g}
/* May a department stand here? Clear of the plaza, of the others, and with a street to the middle. */
function tgRoomWhy(r,x,z){
  const X=x*OF3_U,Z=z*OF3_U,l=Math.hypot(X,Z);if(l<OF3_RING+Math.hypot(r.w,r.h)/2+30)return 'Too close to the plaza.';if(l>1500)return 'Too far from the plaza to walk.';
  for(const q of OFFICE.L.rooms){if(q.name===r.name&&q.kind===r.kind)continue;
    if(Math.abs(X-q.cx)<(r.w+q.w)/2+70&&Math.abs(Z-q.cy)<(r.h+q.h)/2+70)return q.name+' stands there.';
    const cut=(ax,az,b)=>{for(let k=.2;k<1;k+=.05)if(Math.abs(ax*k-b.x)<b.w/2+20&&Math.abs(az*k-b.z)<b.h/2+20)return true;return false};
    if(cut(X,Z,{x:q.cx,z:q.cy,w:q.w,h:q.h}))return 'Its street would run through '+q.name+'.';
    if(cut(q.cx,q.cy,{x:X,z:Z,w:r.w,h:r.h}))return 'It would block the street to '+q.name+'.'}
  return '';
}
function tgCarryEnd(){
  const s=TGU.sel,c=TGU.carry;TGU.carry=null;if(TG.hold){TG.live.remove(TG.hold);TG.hold=null}TG.ring.material.color.set('#ffffff');tgWhyPaint('');
  if(!s||!c||c.nx===undefined){return}
  if(c.why){tgSay(c.why,'bad');tgSound('no');if(s.item)tgItemDraw(s.item);return}
  tgMark();
  if(s.item){const i=s.item;i.x=c.nx;i.z=c.nz;i.a=tgAnchor(i.x,i.z);TG.G.ver++;tgClearUnder(i);tgItemDraw(i,true);if(i.t==='wall'||i.t==='gate')TG.G.items.forEach(q=>{if(q.t==='wall'||q.t==='gate')tgItemDraw(q)})}
  else{TG.town.rooms=Object.assign({},TG.town.rooms);
    // the first one moved pins them all where they are, or the ring would close up round the gap
    OFFICE.L.rooms.forEach(r=>{const k=r.kind+':'+r.name;if(!TG.town.rooms[k])TG.town.rooms[k]=[Math.round(r.cx),Math.round(r.cy)]});
    const k=s.room.kind+':'+s.room.name;TG.town.rooms[k]=[Math.round(c.nx*OF3_U),Math.round(c.nz*OF3_U)];tgRebuild(true);const r=OFFICE.L.rooms.find(q=>q.kind+':'+q.name===k);TGU.sel=r?{room:r}:null}
  TG.dirty=true;tgSound('place');tgSelPaint();
}
/* ---------------- undo ---------------- */
function tgMark(){TGU.undo.push(tgSnapshot());if(TGU.undo.length>40)TGU.undo.shift();TGU.redo=[];tgBarPaint()}
function tgSnapshot(){return JSON.stringify(tgPack())}
function tgBack(redo){
  const from=redo?TGU.redo:TGU.undo,to=redo?TGU.undo:TGU.redo;if(!from.length)return;
  to.push(tgSnapshot());const t=JSON.parse(from.pop());Object.assign(TG.town,{land:t.land,paths:t.paths,clear:t.clear,rooms:t.rooms});
  TGU.sel=null;const G=TG.G,o=TG.o;G.items=[];t.items.forEach(i=>tgItem(G,Object.assign({},i,{x:i.x+(i.a?o[0]:0),z:i.z+(i.a?o[1]:0)})));
  TG.seen=null;tgRebuild(true);TG.dirty=true;tgHudPaint(true);tgSelPaint();
}
/* ---------------- keys ---------------- */
var TG_KEYS={KeyW:'up',ArrowUp:'up',KeyS:'down',ArrowDown:'down',KeyA:'left',ArrowLeft:'left',KeyD:'right',ArrowRight:'right'};
function tgMine(e){const t=e.target;return TG.on&&!tgCovered()&&!(t&&t.closest&&t.closest('input,textarea,select,[contenteditable="true"],.dlg-scrim,.approval,.ap-float,#pops,.win'))}
function tgKey(e){
  if(!tgMine(e))return;const cm=e.ctrlKey||e.metaKey;
  if(cm&&e.code==='KeyZ'){e.preventDefault();e.stopPropagation();if(TG.mode==='edit')tgBack(e.shiftKey);return}
  if(cm||e.altKey)return;
  const d=TG_KEYS[e.code];let hit=true;
  if(d)TGU.keys[d]=true;
  else if(e.key==='Escape'){if(TGU.tool)tgTool(null);else if(TGU.menu)tgMenu(false);else if(TGU.sel)tgSelect(null);else tgMenu(true)}
  else if(e.code==='KeyR')tgTurn();
  else if(e.code==='KeyQ'||e.code==='KeyE')tuStep(e.code==='KeyQ'?1:-1);
  else if(e.code==='Space'&&TG.mode==='play'&&!(e.target.closest&&e.target.closest('button')))tgPause();
  else if((e.key==='Delete'||e.key==='Backspace')&&TGU.sel&&TGU.sel.item)tgRemoveSel();
  else if(e.key==='+'||e.key==='=')tgZoom(1/1.2);else if(e.key==='-')tgZoom(1.2);
  else hit=e.key.length===1;            // no stray letter lands in the prompt bar
  if(hit){e.stopPropagation();if(e.code!=='Space'||!(e.target.closest&&e.target.closest('button')))e.preventDefault()}
}
function tgKeyUp(e){const d=TG_KEYS[e.code];if(d)TGU.keys[d]=false}
function tgTurn(){
  const q=TGU.tool;if(q&&q.t){q.turn=(q.r2===undefined?Math.PI/4:q.r2)+Math.PI/4;q.turned=true;if(TGU.at)tgGhostAt(TGU.at.x,TGU.at.y);return}
  const s=TGU.sel;if(!s||!s.item||tgType(s.item.t).grid)return;
  for(let k=1;k<8;k++){const r=(s.item.r||0)+k*Math.PI/4;if(!tgFits(TG.G,TG.W,s.item.t,s.item.x,s.item.z,r,s.item)){if(TG.mode==='edit')tgMark();s.item.r=r%(Math.PI*2);TG.G.ver++;TG.dirty=true;tgItemDraw(s.item,true);return}}
  tgSay('There is no room to turn it.','bad');
}
function tgRemoveSel(){
  const s=TGU.sel;if(!s||!s.item)return;const i=s.item;if(i.t==='hall'&&TG.mode==='play')return tgSay('The hall stays: everything is kept there.','bad');
  if(TG.mode==='edit')tgMark();tgRaze(TG.G,i,TG.mode==='play');tgItemOff(i);tgWallsAround(i);tgPoof(i.x,i.z,3);TG.dirty=true;tgSound('lost');tgSelect(null);
}
function tgPause(v){TG.paused=v===undefined?!TG.paused:v;tgHudPaint(true)}
