/* ================= The town somebody built =================
   What the Town's Play and Edit modes leave behind (town.py) and how it is drawn: the land in
   front of the town, trees and rocks to gather, and one painter per piece in the setting's own
   style. 24t-island.js calls in here while it builds the place; 24te-townplay.js is the playing.

   - **A town nobody built on is drawn exactly as before**: every hook returns at once.
   - **The place holds still.** The ring of rooms follows the window's shape, so a town built on
     a laptop would come apart on a phone. Once something is built the ring keeps one shape on
     every screen (TG_SHAPE), and what stands on the new land is kept against that land, so a
     department added later moves the town and its new quarter together.
   - **At rest it is one mesh**: pieces are baked with the land. While somebody plays each piece
     is a mesh of its own, so it can rise, fall and move.
   - Your houses never smoke and nobody walks here at rest: smoke is work, and townsfolk are a
     game's. They are drawn only while somebody plays. */
var TG={on:false,mode:'',G:null,W:null,o:null,ver:1,town:null,rev:0,node:{},item:{},live:null,wild:null};
var TG_SHAPE={wide:1.4,tall:1.32};      // the ring's shape once there is something built
var TG_F=[.7071,.7071], TG_RT=[.7071,-.7071];   // on the ground: towards you, and to your right
var TG_LAND=[[5.4,3.5],[6.5,4.1],[7.7,4.7],[9,5.4]];   // half-width and half-depth of the new land, by age

function tgTown(){return TG.on?TG.town:(OFFICE.view&&OFFICE.view.town)||null}
function tgHasTown(t){return !!(t&&((t.items||[]).length||(t.land||[]).length||(t.paths||[]).length||(t.clear||[]).length||Object.keys(t.rooms||{}).length||t.game))}
/* Is there a built town to draw? Read by the layout, the land and the redraw signature. */
function tgActive(){return TG.on||tgHasTown(tgTown())}
function tgSig(){return TG.on?'live'+TG.ver:tgHasTown(tgTown())?'rev'+(tgTown().rev||0):0}
function tgAge(){const g=(tgTown()||{}).game;return TG.on&&TG.mode==='play'&&TG.G?TG.G.age:g?g.age:1}
/* The ring for of3Layout: one shape, and the districts somebody moved. */
function tgLayout(wide,tall){
  if(typeof islWanted!=='function'||!islWanted()||!tgActive())return {wide,tall,rooms:{}};
  return {wide:TG_SHAPE.wide,tall:TG_SHAPE.tall,rooms:(tgTown()||{}).rooms||{}};
}
/* ---------------- the land in front ---------------- */
/* Where the new land starts: just past everything that stands there already. */
function tgWildAt(sh,set,line,age){
  const f=(x,z)=>x*TG_F[0]+z*TG_F[1],r=(x,z)=>Math.abs(x*TG_RT[0]+z*TG_RT[1]),[a,b]=TG_LAND[Math.max(0,Math.min(3,age))];
  let near=0;const see=(x,z,m)=>{if(r(x,z)<TG_LAND[3][0]+.6)near=Math.max(near,f(x,z)+m)};
  sh.rooms.forEach(q=>{see(q.dx,q.dz,q.dr);[[-1,-1],[1,-1],[-1,1],[1,1]].forEach(c=>see(q.cx+c[0]*q.hx,q.cz+c[1]*q.hz,.5))});
  see(sh.lh.x,sh.lh.z,1);
  if(set==='island'||set==='islands')line.forEach(p=>see(p[0],p[1],.5));
  if(set==='canals')near=Math.max(near,sh.rmax+1.4);
  if((set==='castle'||set==='citadel')&&sh.wallR)near=Math.max(near,islWallAt(sh,Math.PI/4)+.4);
  const gap={island:-.5,islands:1.25,canals:-.8,castle:1.25,citadel:1.6,forest:.4}[sh.walled?'citadel':set]||0,q0=near+gap;
  return {q0,a,b,o:[TG_F[0]*(q0+TG_LAND[0][1]),TG_F[1]*(q0+TG_LAND[0][1])]};
}
function tgWildDist(w,x,z){
  const p=Math.abs(x*TG_RT[0]+z*TG_RT[1])-(w.a-2.2),q=Math.abs(x*TG_F[0]+z*TG_F[1]-(w.q0+w.b))-(w.b-2.2);
  return Math.hypot(Math.max(p,0),Math.max(q,0))+Math.min(Math.max(p,q),0)-2.2;
}
/* The town's distance, with the new land and whatever somebody raised or dug. */
function tgDist(sh,x,z,d){
  const w=sh.wild,n=w?(islNoise(x*.45+9,z*.45)-.5)*.5+(islNoise(x*1.4,z*1.4)-.5)*.12:0;
  if(w){d=Math.min(d,tgWildDist(w,x,z)+n);
    // the island's new land is one with the old: a broad neck, not two shores that touch
    if(sh.walled||sh.grand&&sh.set==='forest')d=Math.min(d,islSeg(x,z,TG_F[0]*2,TG_F[1]*2,TG_F[0]*(w.q0+1.5),TG_F[1]*(w.q0+1.5))-1.5+n);
    if(sh.set==='island')d=Math.min(d,islSeg(x,z,0,0,TG_F[0]*(w.q0+1.5),TG_F[1]*(w.q0+1.5))-2.2+n)}
  if(sh.dabs)for(const b of sh.dabs){const e=Math.hypot(x-b[0],z-b[1])-b[2];
    if(b[4]>0)d=Math.min(d,e+n*.25);else if(e<.4)d=Math.max(d,Math.min(-e,islCore(sh,x,z)-.45))}
  return d;
}
function tgPlaceOf(it,o){return it.a?[it.x+o[0],it.z+o[1]]:[it.x,it.z]}
/* Has somebody cleared this spot, or built on it? Trees and bushes there are left out. */
function tgCleared(x,z,r){
  const t=TG.build;if(!t)return false;
  return t.clear.some(c=>Math.hypot(c[0]-x,c[1]-z)<c[2]+(r||0)*.4)||t.items.some(i=>i.t!=='flowers'&&tgIn(i,x,z,(r||0)+.04))
    ||t.paths.some(p=>Math.hypot(p[0]-x,p[1]-z)<p[2]);
}
function tgOnPath(x,z){const t=TG.build;return !!t&&t.paths.some(p=>Math.hypot(p[0]-x,p[1]-z)<p[2])}
/* Called by islWorld before anything is put on the ground: the town in world places. */
function tgBegin(sh,set,line){
  TG.build=null;TG.wild=null;TG_T=(OFFICE.view&&OFFICE.view.town_table)||TG_T;
  if(!TG_T||!tgActive())return false;
  const t=tgTown()||{},w=tgWildAt(sh,set,line,tgAge()),at=d=>d[3]?[d[0]+w.o[0],d[1]+w.o[1],d[2],1,d[4]]:[d[0],d[1],d[2],0,d[4]];
  const was=TG.o;TG.o=w.o;
  // while playing, the pieces are already in world places: they move only if the land did
  if(TG.on&&TG.G){
    if(was&&(was[0]!==w.o[0]||was[1]!==w.o[1])){const dx=w.o[0]-was[0],dz=w.o[1]-was[1];
      TG.G.items.forEach(i=>{if(i.a){i.x+=dx;i.z+=dz}});TG.G.units.forEach(u=>{u.x+=dx;u.z+=dz;u.path=null;u.last=null;if(u.hx!==undefined){u.hx+=dx;u.hz+=dz}});
      if(TG.G.rally){TG.G.rally.x+=dx;TG.G.rally.z+=dz}TG.G.ver++}
  }
  TG.build={items:TG.on&&TG.G?TG.G.items:(t.items||[]).filter(i=>TG_T.types[i.t]).map(i=>{const p=tgPlaceOf(i,w.o);return Object.assign({},i,{x:p[0],z:p[1]})}),
    clear:(t.clear||[]).map(at),paths:(t.paths||[]).map(at),land:(t.land||[]).map(at)};
  TG.wild=w;return true;
}
/* The land itself joins in only once the old town's scenery stands, so that scenery never moves. */
function tgLandNow(sh){if(!TG.build)return;sh.wild=TG.wild;sh.dabs=TG.build.land}
/* What the camera frames at rest, beyond the rooms and districts. */
function tgFitPts(){
  if(!TG.build||!TG.wild)return [];
  const pts=TG.build.items.map(i=>[i.x,tgTall(i.t),i.z]),w=TG.wild;
  if(pts.length)[[-1,.35],[1,.35],[0,1.6]].forEach(c=>{const p=c[0]*w.a*.6,q=w.q0+w.b*c[1];pts.push([TG_RT[0]*p+TG_F[0]*q,.2,TG_RT[1]*p+TG_F[1]*q])});
  return pts;
}
function tgTall(t){return {hall:1.6,house:1.2,tower:1.5,monument:2.8,mill:1.5,barracks:1.2,school:1.3,inn:1.3,market:.8,store:.9,smithy:1,flag:1.1,tree:.9,statue:.9,fountain:.6}[t]||.4}

/* ---------------- what there is to gather ----------------
   Groves, berry bushes, rock and gold, from the town's own seed, always in the same places. */
function tgCandidates(seed){
  const r=of3Rand((seed||7)%99991+11),out=[],A=TG_LAND[3][0]-.6,Q0=-TG_LAND[0][1]+.7,Q1=TG_LAND[3][1]*2-TG_LAND[0][1]-.6;
  const at=(p,q)=>[TG_RT[0]*p+TG_F[0]*q,TG_RT[1]*p+TG_F[1]*q];
  const lump=(k,p,q,n,spread,amt,s)=>{for(let i=0;i<n;i++){const a=r()*6.283,d=Math.sqrt(r())*spread,w=at(p+Math.cos(a)*d*1.25,q+Math.sin(a)*d);
    out.push({k,x:w[0],z:w[1],n:amt,s:s*(.8+r()*.45),y:r()*6.283,v:Math.floor(r()*3)})}};
  // enough of everything close by to begin with
  const side=r()<.5?1:-1;
  lump('wood',side*3.3,-.6+r(),9,.95,28,1);lump('wood',-side*(3+r()),2.4,8,.9,28,1);
  lump('food',-side*2.2,-1.5,4,.45,110,1);lump('stone',side*1.6,2.6,3,.4,120,1);
  for(let i=0;i<9;i++)lump('wood',(r()*2-1)*A,Q0+r()*(Q1-Q0),6+Math.floor(r()*5),1,28,1);
  for(let i=0;i<4;i++)lump('stone',(r()*2-1)*A,Q0+r()*(Q1-Q0),3,.45,140,1);
  for(let i=0;i<4;i++)lump('gold',(r()*2-1)*A,1.4+r()*(Q1-1.4),2,.35,130,1);
  for(let i=0;i<4;i++)lump('food',(r()*2-1)*A,Q0+r()*(Q1-Q0),4,.45,110,1);
  out.forEach((n,i)=>n.id='n'+i);return out;
}
function tgNodes(ctx){
  const w=TG.wild,g=(tgTown()||{}).game,seed=TG.on&&TG.G?TG.seed:g?g.seed:7,out=[],had={};
  if(TG.on&&TG.G)TG.G.nodes.forEach(n=>had[n.id]=n);
  const first=!TG.on||!TG.seen;
  tgCandidates(seed).forEach(n=>{
    n.x+=w.o[0];n.z+=w.o[1];
    if(had[n.id]){const h=had[n.id];h.x=n.x;h.z=n.z;out.push(h);return}
    if(!first&&TG.seen[n.id])return;                       // used up this session
    if(ctx.dist(n.x,n.z)>-.32||Math.hypot(n.x-w.o[0],n.z-w.o[1])<1.35||ctx.blocked(n.x,n.z,.12)||tgCleared(n.x,n.z,.12))return;
    if(ctx.onPath(n.x,n.z)||!ctx.offRail(n.x,n.z,.42)||out.some(m=>Math.hypot(m.x-n.x,m.z-n.z)<(m.k===n.k?.3:.42)))return;
    out.push(n)});
  if(TG.on){TG.seen=TG.seen||{};out.forEach(n=>TG.seen[n.id]=1);
    TG.G&&TG.G.nodes.filter(n=>n.k==='chest').forEach(n=>out.push(n))}
  return out;
}
/* Trees, rocks and bushes as a few instanced meshes: one shape each, turned and sized. */
function tgNodeMeshes(S,nodes,SET){
  const T=OF3.T,top=ISL.top;TG.node={};
  const shapes={wood:3,stone:2,gold:2,food:2},group={};
  nodes.forEach(n=>{if(!shapes[n.k])return;const key=n.k+(n.v||0)%shapes[n.k];(group[key]=group[key]||[]).push(n)});
  Object.keys(group).forEach(key=>{
    const list=group[key],bag=islBag(),rnd=of3Rand(17+key.charCodeAt(0)*7+key.charCodeAt(key.length-1)*31);
    if(list[0].k==='wood')islTree(bag,SET.tree,rnd,0,0,0,.92);
    else tgNodeShape(bag,list[0].k,rnd);
    const one=islMesh(bag,islMat('land')),m=new T.InstancedMesh(one.geometry,one.material,list.length);
    list.forEach((n,i)=>{TG.node[n.id]={m,i,n};tgNodeAt(m,i,n,1)});
    m.userData.keep=1;if(OF3.hq){m.castShadow=true;m.receiveShadow=true}m.frustumCulled=false;S.add(m);
  });
}
function tgNodeAt(m,i,n,k,tilt){const T=OF3.T,s=Math.max(.0001,(n.s||1)*k);
  m.setMatrixAt(i,new T.Matrix4().compose(new T.Vector3(n.x,ISL.top,n.z),new T.Quaternion().setFromEuler(new T.Euler(tilt||0,n.y||0,0)),new T.Vector3(s,s,s)));m.instanceMatrix.needsUpdate=true}
function tgNodeShape(bag,k,rnd){
  const T=OF3.T;
  if(k==='food'){const g=islLump(.2,1,.6,rnd()*9);g.scale(1.1,.85,1.1);g.translate(0,.13,0);islAdd(bag,g,null,'#4d7d3c','leaf');
    for(let i=0;i<16;i++){const a=rnd()*6.283,h=rnd(),b=new T.IcosahedronGeometry(.028,0);b.translate(Math.cos(a)*(.21-.08*h),.09+h*.2,Math.sin(a)*(.21-.08*h));islAdd(bag,b,null,'#d1344b')}return}
  const gold=k==='gold';[[0,0,.2],[.17,.06,.13],[-.13,.12,.12]].forEach(p=>islRock(bag,rnd,p[0],.05+p[2]*.2,p[1],p[2],gold?'#8f8069':'#a3a19d'));
  if(gold)for(let i=0;i<9;i++){const a=rnd()*6.283,b=new T.OctahedronGeometry(.035+rnd()*.02,0);b.translate(Math.cos(a)*.17,.07+rnd()*.13,Math.sin(a)*.15);islAdd(bag,b,null,'#f3c13a')}
}

/* ---------------- one painter per piece ----------------
   Every painter writes into `bag` at matrix `m`, in the setting's colours; windows go to `pb`,
   which lights up at night with the rooms' own. `age` is what the town has grown to. */
function tgPen(bag,pb,m){
  const T=OF3.T,add=(g,x,y,z,c,ao,k)=>{g.translate(x,y,z);islAdd(bag,g,m,c,ao,k)};
  const P={
    box:(w,h,d,x,y,z,c,k,ao)=>add(new T.BoxGeometry(w,h,d),x,y,z,c,ao,k),
    soft:(w,h,d,x,y,z,c,k,ao)=>add(islRound(w,h,d,Math.min(w,h,d)*.12),x,y,z,c,ao,k),
    cyl:(a,b,h,x,y,z,c,n,k,ao)=>add(new T.CylinderGeometry(a,b,h,n||16),x,y,z,c,ao,k),
    cone:(r,h,x,y,z,c,n,k)=>add(new T.ConeGeometry(r,h,n||16),x,y,z,c,0,k),
    ball:(r,x,y,z,c,k)=>add(new T.SphereGeometry(r,14,10),x,y,z,c,0,k),
    leafy:(r,x,y,z,c,seed)=>{const g=islLump(r,1,.6,seed||1);add(g,x,y,z,c||'#5f8f48','leaf')},
    gable:(w,d,h,x,y,z,c)=>add(islGable(w,d,h),x,y,z,c,0,ISL_K.tile),
    hip:(w,d,h,x,y,z,c)=>add(islHip(w,d,h),x,y,z,c,0,ISL_K.tile),
    beam:(x0,y0,z0,x1,y1,z1,r,c)=>{const a=new T.Vector3(x0,y0,z0),b=new T.Vector3(x1,y1,z1),l=a.distanceTo(b),g=new T.CylinderGeometry(r,r,l,6);
      g.applyMatrix4(new T.Matrix4().compose(a.add(b).multiplyScalar(.5),new T.Quaternion().setFromUnitVectors(new T.Vector3(0,1,0),b.clone().sub(new T.Vector3(x0,y0,z0)).normalize()),new T.Vector3(1,1,1)));islAdd(bag,g,m,c,0,ISL_K.wood)},
    win:(x,y,z,face,h)=>{const g=new T.BoxGeometry(.11,h||.16,.03),f=new T.BoxGeometry(.15,(h||.16)+.045,.02);[g,f].forEach(q=>{q.rotateY(face||0);q.translate(x,y,z)});islAdd(bag,f,m,'#f4eee4');
      const g2=m?g.applyMatrix4(m):g;islAdd(pb,g2,null,'#ffffff')},
    door:(x,z,face,c)=>{const g=islRound(.16,.28,.04,.012);g.rotateY(face||0);g.translate(x,.14,z);islAdd(bag,g,m,c||'#5a3a28',0,ISL_K.wood)},
    flag:(x,y,z,h,c)=>{P.cyl(.014,.018,h,x,y+h/2,z,'#4a3a2c',6,ISL_K.wood);P.box(.26,.15,.012,x+.13,y+h-.09,z,c)},
  };
  return P;
}
var TG_LOOK={cottage:{wall:'#ecdfc9',roof:'#b8573c',k:'plaster'},cube:{wall:'#f7f4ee',roof:'#3f78b5',k:'plaster'},venetian:{wall:'#e0a27f',roof:'#b8573c',k:'plaster'},
  timber:{wall:'#b1aaa0',roof:'#6a4f45',k:'stone'},cabin:{wall:'#8b5a33',roof:'#4b5a3a',k:'wood'},gothic:{wall:'#b98c8c',roof:'#2f7f86',k:'stone'}};
function tgStyle(SET){const L=TG_LOOK[SET.house]||TG_LOOK.cottage;return SET.wall||SET.roof?{wall:SET.wall||L.wall,roof:SET.roof||L.roof,k:L.k}:L}
/* A plain building in the setting's style: walls, its roof, windows on the sides asked for. */
function tgBlock(P,SET,w,h,d,x,z,o){
  o=o||{};const L=tgStyle(SET),wall=o.wall||L.wall,roof=o.roof||L.roof,rise=o.rise||Math.min(w,d)*.5;
  P.box(w,h,d,x,h/2,z,wall,ISL_K[o.k||L.k],true);P.box(w+.05,.08,d+.05,x,.04,z,islShade(wall,.72),ISL_K.stone);
  if(SET.house==='cube'&&!o.pitched){P.box(w+.06,.06,d+.06,x,h+.03,z,'#ffffff');if(o.dome){const g=new OF3.T.SphereGeometry(Math.min(w,d)*.3,18,10,0,6.284,0,1.571);g.translate(x,h+.05,z);P.raw(g,roof)}}
  else if(SET.house==='venetian'&&!o.pitched)P.hip(w+.14,d+.14,rise*.6,x,h,z,roof);
  else{const long=w>=d;if(long)P.gable(w+.14,d+.16,rise,x,h,z,roof);else{const g=islGable(d+.14,w+.16,rise);g.rotateY(Math.PI/2);g.translate(x,h,z);P.raw(g,roof,ISL_K.tile)}}
  const n=Math.max(1,Math.floor(w/.34));for(let f=0;f<(o.floors||1);f++)for(let k=0;k<n;k++){const px=x-w/2+(k+.5)*w/n;if(o.door&&!f&&k===Math.floor(n/2))continue;P.win(px,.27+f*.36,z+d/2+.01,0)}
  P.win(x+w/2+.01,.27,z,Math.PI/2);if((o.floors||1)>1)P.win(x+w/2+.01,.63,z,Math.PI/2);
  if(o.door)P.door(x-w/2+(Math.floor(n/2)+.5)*w/n,z+d/2+.015);
}
var TG_DRAW={
  hall:(P,c)=>{
    if(c.age===0){       // a camp: one big tent, crates, a fire
      P.cone(.62,.85,0,.42,-.05,'#e8d9b8',10);P.cone(.2,.26,0,.82,-.05,c.accent,10);for(let i=0;i<10;i++){const a=i/10*6.283;P.beam(Math.cos(a)*.6,.02,Math.sin(a)*.6-.05,Math.cos(a)*.03,.86,Math.sin(a)*.03-.05,.012,'#6b4a34')}
      P.box(.2,.3,.03,.42,.15,.36,'#4a3a2c');P.flag(.02,.86,-.05,.42,c.accent);
      [[-.62,.42,.2],[-.44,.5,.15],[.62,-.34,.2]].forEach(q=>P.box(q[2],q[2],q[2],q[0],q[2]/2,q[1],'#a87a4c',ISL_K.wood));
      for(let i=0;i<7;i++){const a=i/7*6.283;P.ball(.035,.2+Math.cos(a)*.12-.25,.02,.52+Math.sin(a)*.1,'#7f7a74')}P.cone(.05,.13,-.05,.07,.52,'#f08a3c',7);return}
    const h=[0,.62,.95,1.1][c.age],w=1.3,d=.85;
    tgBlock(P,c.SET,w,h,d,0,-.1,{floors:c.age>1?2:1,door:1,rise:.42,pitched:1,roof:c.accent2});
    P.box(w+.24,.06,.36,0,.03,.44,'#cfc4b0',ISL_K.stone);
    if(c.age>1)[-.5,-.17,.17,.5].forEach(x=>P.cyl(.035,.045,.62,x,.33,.46,'#efe8da',10,ISL_K.plaster)),P.box(w,.06,.24,0,.66,.42,'#efe8da');
    const th=[0,.4,.75,1.15][c.age];P.box(.32,th,.32,0,h+.2+th/2,-.1,islShade(tgStyle(c.SET).wall||'#ecdfc9',.94),ISL_K[tgStyle(c.SET).k||'plaster'],true);
    P.cyl(.1,.1,.03,0,h+.2+th-.16,.07,'#f7f3e8',16);P.box(.012,.07,.02,0,h+.2+th-.13,.09,'#2b2b33');P.box(.05,.012,.02,.02,h+.2+th-.16,.09,'#2b2b33');
    P.hip(.42,.42,c.age>2?.5:.3,0,h+.2+th,-.1,c.accent2);P.flag(0,h+.2+th+(c.age>2?.45:.26),-.1,.34,c.accent)},
  house:(P,c)=>{
    if(c.age===0){       // a tent, until there is a village
      const g=islGable(.62,.6,.46);P.raw(g,['#e8d9b8','#d8c49a','#e2cfae'][c.v%3]);P.box(.03,.3,.2,.33,.15,0,'#6b4a34');P.beam(-.34,0,0,-.34,.5,0,.014,'#6b4a34');P.beam(.34,0,0,.34,.5,0,.014,'#6b4a34');
      P.box(.14,.1,.14,.2,.05,.32,'#a87a4c',ISL_K.wood);return}
    const hi={cottage:3,cube:2,venetian:4,timber:3,cabin:1,gothic:3}[c.SET.house]||2,col=['#b8573c','#4f8fd0','#5aa878','#efb24a','#7a6fc0','#c8553d'][c.v%6];
    const wall=c.SET.wall?islShade(c.SET.wall,.94+(c.v%4)*.03):c.SET.house==='venetian'?ISL_PLASTER[c.v%ISL_PLASTER.length]:['#efe2cd','#e6d2b5','#f2ebdf','#dcc3a2'][c.v%4];
    const roof=c.SET.roof?islShade(c.SET.roof,.88+(c.v%5)*.06):c.SET.house==='timber'?islMix('#5b4a44',col,.35):c.SET.house==='cabin'?islMix('#3f5f3a',col,.25):col;
    islHouse(c.SET.house,P.bag,P.panes,c.rnd,0,0,0,0,.64+(c.v%3)*.05,.54+(c.v%2)*.06,Math.min(hi,Math.max(1,c.age===1?1:c.age===2?1+c.v%2:2+c.v%2)),wall,roof,null,P.m)},
  well:P=>{P.cyl(.17,.19,.17,0,.085,0,'#a09a90',14,ISL_K.stone);P.cyl(.13,.13,.02,0,.17,0,'#3f7fa0',14);[-.15,.15].forEach(x=>P.box(.03,.42,.03,x,.21,0,'#6b4a34',ISL_K.wood));P.gable(.4,.32,.14,0,.42,0,'#8f4a38');P.box(.3,.02,.02,0,.35,0,'#6b4a34');P.cyl(.035,.03,.06,.04,.24,.02,'#8a6442',8)},
  inn:(P,c)=>{tgBlock(P,c.SET,.86,.8,.62,0,-.05,{floors:2,door:1,pitched:1});P.box(.5,.03,.2,0,.42,.35,'#8a6442',ISL_K.wood);[-.22,.22].forEach(x=>P.box(.025,.42,.025,x,.21,.43,'#6b4a34'));
    P.box(.02,.02,.22,-.46,.62,.32,'#3a3f4a');P.box(.02,.16,.14,-.46,.5,.36,c.accent);[[.3,.38],[.42,.3]].forEach(q=>P.cyl(.06,.06,.15,q[0],.075,q[1],'#8a5a34',10,ISL_K.wood))},
  farm:P=>{P.box(1.2,.03,.9,0,.012,0,'#6f5138',ISL_K.crop);for(let j=0;j<7;j++)P.soft(1.06,.09,.07,0,.06,-.36+j*.12,j%3===2?'#7fa64a':j%2?'#c9a441':'#d8b85a',ISL_K.crop);
    [[0,-.49,1.28,0],[0,.49,1.28,0],[-.64,0,0,.98],[.64,0,0,.98]].forEach(f=>{P.box(f[2]||.018,.018,f[3]||.018,f[0],.13,f[1],'#8b6a48');for(let t=-.5;t<=.51;t+=.25)P.box(.026,.17,.026,f[0]+t*f[2],.08,f[1]+t*f[3],'#7a5a3c')});
    P.box(.02,.34,.02,.34,.17,.1,'#7a5a3c');P.box(.2,.02,.02,.34,.27,.1,'#7a5a3c');P.ball(.045,.34,.37,.1,'#e2c48a');P.cone(.07,.07,.34,.43,.1,'#b98a4a',8)},
  store:(P,c)=>{tgBlock(P,c.SET,.74,.44,.52,-.05,-.05,{door:1,pitched:1,wall:'#a87a4c',k:'wood',rise:.3});for(let i=0;i<6;i++)P.beam(.24+(i%3)*.075,.04+Math.floor(i/3)*.065,.18,.24+(i%3)*.075,.04+Math.floor(i/3)*.065,.36,.034,'#8b5a33');[[-.34,.29],[-.22,.3]].forEach(q=>P.box(.11,.11,.11,q[0],.055,q[1],'#9b958b',ISL_K.stone))},
  mill:(P,c)=>{P.cyl(.24,.32,.95,0,.475,0,tgStyle(c.SET).wall||'#ecdfc9',18,ISL_K[tgStyle(c.SET).k||'plaster'],true);P.cone(.29,.3,0,1.1,0,tgStyle(c.SET).roof||'#b8573c',18,ISL_K.tile);P.door(0,.31,0);P.win(0,.62,.255,0);
    for(let k=0;k<4;k++){const a=k*Math.PI/2+.4,s=Math.sin(a),q=Math.cos(a);P.beam(0,.95,.33,s*.52,.95+q*.52,.33,.012,'#6b4a34');const g=new OF3.T.BoxGeometry(.13,.4,.01);g.rotateZ(-a);g.translate(s*.32+q*.06,.95+q*.32-s*.06,.34);P.raw(g,'#fffaf0')}
    P.ball(.04,0,.95,.35,'#6b4a34');[[.33,.2],[.36,.06]].forEach(q=>P.ball(.07,q[0],.06,q[1],'#d9c08a'))},
  dock:P=>{P.box(.42,.04,1.16,0,.02,0,'#a87a52',ISL_K.wood);for(let k=0;k<5;k++)[-.2,.2].forEach(x=>P.cyl(.022,.022,.5,x,-.14,-.5+k*.25,'#6b4a34',6));P.box(.3,.26,.28,0,.17,-.4,'#8b5a33',ISL_K.wood);P.gable(.38,.36,.14,0,.3,-.4,'#7c5446');
    [[-.12,.2],[.1,.32]].forEach(q=>P.cyl(.06,.05,.1,q[0],.09,q[1],'#8a6442',9,ISL_K.wood));P.beam(.16,.04,.5,.3,.42,.72,.01,'#6b4a34');P.soft(.2,.09,.5,.36,-.09,.25,'#4f8fd0')},
  market:P=>{[['#c8553d',-.42],['#3f7cac',0],['#d9a441',.42]].forEach((s,i)=>{const x=s[1],z=i===1?-.16:.08;P.box(.34,.17,.2,x,.085,z,'#8a6442',ISL_K.wood);for(let j=0;j<5;j++){const g=new OF3.T.BoxGeometry(.076,.014,.34);g.rotateX(.3);g.translate(x-.152+j*.076,.45,z+.02);P.raw(g,j%2?'#f6efe2':s[0])}
    [-.17,.17].forEach(q=>{P.box(.018,.5,.018,x+q,.25,z-.13,'#5f4630');P.box(.018,.42,.018,x+q,.21,z+.16,'#5f4630')});for(let j=0;j<6;j++)P.ball(.03,x-.13+(j%3)*.13,.19,z+(j<3?-.05:.05),['#d9483b','#e8a33d','#7fae4f','#b25a86'][(j+i)%4])});P.box(1.2,.02,.84,0,.01,0,'#d3c7b0',ISL_K.stone)},
  school:(P,c)=>{tgBlock(P,c.SET,1.0,.5,.6,0,-.06,{door:1,pitched:1,rise:.34});P.box(.2,.3,.2,0,.86,-.06,'#f4eee4');P.hip(.28,.28,.2,0,1.01,-.06,c.accent2);P.ball(.045,0,.86,.06,'#e8c35a');P.box(.6,.03,.02,0,.44,.25,'#f4eee4');[-.42,.42].forEach(x=>P.leafy(.09,x,.08,.36,'#5f8f48',x*9))},
  barracks:(P,c)=>{tgBlock(P,c.SET,.82,.5,.6,-.14,-.08,{door:1,wall:'#aaa296',k:'stone',pitched:1,rise:.28,roof:'#5b4a55'});P.cyl(.16,.18,.86,.42,.43,-.1,'#a29a8e',14,ISL_K.stone);for(let i=0;i<6;i++){const a=i/6*6.283;P.box(.06,.08,.05,.42+Math.cos(a)*.14,.9,-.1+Math.sin(a)*.14,'#a29a8e',ISL_K.stone)}P.flag(.42,.86,-.1,.42,c.accent);
    [.1,.26].forEach(x=>{P.beam(x,.02,.36,x+.12,.36,.36,.01,'#6b4a34');P.beam(x+.12,.02,.36,x,.36,.36,.01,'#6b4a34')});P.cyl(.1,.1,.03,.46,.24,.34,'#d9483b',14)},
  tower:(P,c)=>{P.cyl(.17,.22,1.0,0,.5,0,'#a9a196',14,ISL_K.stone,true);P.cyl(.26,.22,.1,0,1.04,0,'#978f84',14,ISL_K.stone);for(let i=0;i<8;i++){const a=i/8*6.283;P.box(.07,.1,.06,Math.cos(a)*.21,1.14,Math.sin(a)*.21,'#a9a196',ISL_K.stone)}[-1,1].forEach(s=>P.box(.02,.32,.02,s*.13,1.24,0,'#5f4630'));P.cone(.27,.26,0,1.5,0,c.accent2,14,ISL_K.tile);P.win(0,.6,.2,0,.2)},
  wall:(P,c)=>{const n=c.near||[];P.box(.2,.42,.2,0,.21,0,'#a9a196',ISL_K.stone,true);P.box(.24,.05,.24,0,.44,0,'#978f84',ISL_K.stone);
    n.forEach(q=>{const l=Math.hypot(q[0],q[1])/2,g=new OF3.T.BoxGeometry(.13,.34,l+.02);g.translate(0,.17,l/2);g.rotateY(Math.atan2(q[0],q[1]));P.raw(g,'#a9a196',ISL_K.stone);const t=new OF3.T.BoxGeometry(.15,.08,.07);t.translate(0,.38,l*.62);t.rotateY(Math.atan2(q[0],q[1]));P.raw(t,'#978f84',ISL_K.stone)})},
  gate:(P,c)=>{const n=c.near||[],a=n.length?Math.atan2(n[0][0],n[0][1]):Math.PI/2,put=(g,col,k)=>{g.rotateY(a);P.raw(g,col,k)};[-.2,.2].forEach(z=>{const g=new OF3.T.BoxGeometry(.18,.56,.1);g.translate(0,.28,z);put(g,'#a9a196',ISL_K.stone)});
    const t=new OF3.T.BoxGeometry(.2,.12,.52);t.translate(0,.6,0);put(t,'#978f84',ISL_K.stone);const d=new OF3.T.BoxGeometry(.03,.42,.29);d.translate(.02,.24,0);put(d,'#7a5233',ISL_K.wood);
    n.forEach(q=>{const l=Math.hypot(q[0],q[1])/2,g=new OF3.T.BoxGeometry(.13,.34,Math.max(.02,l-.22));g.translate(0,.17,l/2+.12);g.rotateY(Math.atan2(q[0],q[1]));P.raw(g,'#a9a196',ISL_K.stone)})},
  smithy:(P,c)=>{tgBlock(P,c.SET,.6,.42,.5,-.14,-.08,{wall:'#8f877c',k:'stone',pitched:1,rise:.26,roof:'#4a4654'});P.box(.17,.72,.17,.24,.36,-.18,'#7f776c',ISL_K.stone,true);P.box(.12,.04,.12,.24,.74,-.18,'#3a3540');P.box(.36,.03,.44,.26,.42,.12,'#7c5446',ISL_K.wood);P.box(.025,.42,.025,.42,.21,.31,'#5f4630');
    P.box(.12,.1,.1,.24,.05,.18,'#5b4030');P.box(.17,.05,.07,.24,.13,.18,'#4a4f5a');P.box(.1,.1,.02,.24,.16,-.085,'#ff8a3c')},
  monument:(P,c)=>{P.cyl(.78,.84,.1,0,.05,0,'#d8cfbe',28,ISL_K.stone);P.cyl(.6,.64,.1,0,.15,0,'#e2dac9',28,ISL_K.stone);P.box(.42,.36,.42,0,.38,0,'#cfc4b0',ISL_K.stone,true);P.cyl(.1,.17,1.5,0,1.3,0,'#efe8da',8,ISL_K.stone);
    P.ball(.17,0,2.2,0,'#f0c94a');for(let i=0;i<8;i++){const a=i/8*6.283;P.beam(Math.cos(a)*.19,2.2+Math.sin(a)*.19,0,Math.cos(a)*.31,2.2+Math.sin(a)*.31,0,.014,'#f0c94a')}for(let i=0;i<6;i++){const a=i/6*6.283+.3;P.cyl(.05,.06,.5,Math.cos(a)*.66,.35,Math.sin(a)*.66,'#efe8da',10,ISL_K.stone);P.ball(.06,Math.cos(a)*.66,.63,Math.sin(a)*.66,c.accent)}},
  fountain:P=>{P.cyl(.36,.39,.13,0,.065,0,'#d8cfbe',24,ISL_K.stone);P.cyl(.31,.31,.02,0,.13,0,'#5fb6c4',24);P.cyl(.05,.08,.32,0,.25,0,'#e2dac9',12,ISL_K.stone);P.cyl(.17,.08,.06,0,.42,0,'#d8cfbe',16,ISL_K.stone);P.cyl(.13,.13,.02,0,.455,0,'#8fd3dd',16);P.cone(.04,.14,0,.52,0,'#dff4f8',8)},
  statue:(P,c)=>{P.box(.3,.22,.3,0,.11,0,'#cfc4b0',ISL_K.stone,true);P.box(.34,.04,.34,0,.23,0,'#ddd4c3',ISL_K.stone);const s='#7f9c8c';P.cyl(.05,.09,.3,0,.4,0,s,10);P.ball(.06,0,.6,0,s);P.beam(.04,.48,0,.17,.66,.04,.02,s);P.beam(-.04,.48,0,-.13,.36,.04,.02,s);P.ball(.035,.18,.69,.04,'#e8c35a')},
  garden:P=>{P.box(.8,.02,.6,0,.01,0,'#d9cbb0',ISL_K.stone);[[0,-.28,.8,.06],[0,.28,.8,.06],[-.37,0,.06,.6],[.37,0,.06,.6]].forEach(q=>P.soft(q[2],.11,q[3],q[0],.06,q[1],'#4f7d3f',ISL_K.crop));
    [[-.18,-.11,'#e0607e'],[.18,-.11,'#f2c14e'],[-.18,.12,'#8d78d6'],[.18,.12,'#f1efe8']].forEach((q,i)=>{for(let k=0;k<7;k++){const a=k*2.4,r=.03+k*.014;P.ball(.028,q[0]+Math.cos(a)*r*1.4,.06+((k*7+i)%3)*.012,q[1]+Math.sin(a)*r,k%3===2?'#5f8f48':q[2])}})},
  flowers:(P,c)=>{for(let k=0;k<9;k++){const a=k*2.4+c.v,r=.025+k*.012;P.ball(.024,Math.cos(a)*r,.045+(k%3)*.02,Math.sin(a)*r,['#e0607e','#f2c14e','#f1efe8','#8d78d6'][(k+c.v)%4])}P.leafy(.09,0,.02,0,'#5f8f48',c.v)},
  tree:(P,c)=>{islTree(P.bag,c.SET.tree,c.rnd,P.m?P.at[0]:0,P.m?P.at[1]:0,P.m?P.at[2]:0,.85+(c.v%3)*.1)},
  lamp:P=>{P.cyl(.016,.024,.62,0,.31,0,'#3a3f4a',8);P.box(.09,.02,.09,0,.68,0,'#3a3f4a');P.glow(.04,0,.64,0)},
  bench:P=>{P.box(.3,.02,.1,0,.1,0,'#9a6f47',ISL_K.wood);P.box(.3,.08,.015,0,.17,-.05,'#9a6f47',ISL_K.wood);[-.12,.12].forEach(x=>P.box(.02,.1,.08,x,.05,0,'#3f444c'))},
  flag:(P,c)=>{P.cyl(.05,.07,.05,0,.025,0,'#a09a90',10,ISL_K.stone);P.flag(0,.04,0,.95,c.accent)},
  bridge:P=>{for(let k=0;k<11;k++){const z=-.7+k*.14;P.box(.42,.035,.13,0,.04+.1*Math.cos(z/.75*1.571),z,k%2?'#a87a52':'#b58860',ISL_K.wood)}[-.2,.2].forEach(x=>{for(let k=0;k<6;k++){const z=-.68+k*.272;P.box(.025,.2,.025,x,.13+.1*Math.cos(z/.75*1.571),z,'#6b4a34')}for(let k=0;k<5;k++){const z=-.68+k*.272,y=q=>.22+.1*Math.cos(q/.75*1.571);P.beam(x,y(z),z,x,y(z+.272),z+.272,.012,'#7a5233')}})},
};
function tgPaint(bag,pb,it,SET,m,at){
  const v=Math.floor(islHash(it.x*3.1+(it.v||0),it.z*2.3)*997),panes=[],P=tgPen(bag,pb,m);
  P.bag=bag;P.panes=panes;P.m=m;P.at=at;P.raw=(g,c,k)=>islAdd(bag,g,m,c,0,k);
  P.glow=(r,x,y,z)=>{const g=new OF3.T.SphereGeometry(r,10,8);g.translate(x,y,z);islAdd(pb,g,m,'#ffffff');if(islSet().grand&&!GR.pts)grGlow(m,x,y,z,1.2)};
  const accent=(OFFICE.view.colors||{}).teal||'#14b8a6',age=it.age===undefined?tgAge():it.age;
  const draw=TG_DRAW[it.t];if(!draw)return;
  draw(P,{SET,age,v,rnd:of3Rand(v+3),accent,accent2:SET.roof?islMix(SET.roof,accent,.12):islMix('#7a4438',accent,.35),near:it.t==='wall'||it.t==='gate'?tgWallNear(it):null});
  // islHouse hands back where its windows go; here they are plain boxes that light with the rooms
  panes.forEach(p=>{const a=islSet().grand,f=a?grArch(.18,.31,.02):islRound(.18,.24,.016,.008),g=a?grArch(.12,.24,.03):islRound(.12,.17,.03,.008);if(a){f.translate(0,-.14,0);g.translate(0,-.115,0)}islAdd(bag,f,p.m.clone().multiply(new OF3.T.Matrix4().makeTranslation(0,0,-.006)),'#f6f1e8');islAdd(pb,g,p.m,'#ffffff')});
}
/* The neighbours a piece of wall joins: other wall and gates one step away. */
function tgWallNear(it){
  const all=(TG.build?TG.build.items:[]).filter(i=>i!==it&&(i.t==='wall'||i.t==='gate')&&Math.hypot(i.x-it.x,i.z-it.z)<.75).map(i=>[i.x-it.x,i.z-it.z]);
  const straight=all.filter(q=>Math.hypot(q[0],q[1])<.56);
  // a corner step only where no straight one already joins the two
  return straight.concat(all.filter(q=>Math.hypot(q[0],q[1])>=.56&&!straight.some(s=>(s[0]*q[0]+s[1]*q[1])>.2)));
}
/* ---------------- the pieces on the ground ---------------- */
function tgHeightAt(it){return it.t==='bridge'||it.t==='dock'?ISL.top-.02:ISL.top}
/* While playing: a mesh of its own for each piece, made again when it changes. */
function tgItemMesh(it){
  const T=OF3.T,SET=islSet(),bag=islBag(),pb=islBag(),g=new T.Group();
  tgPaint(bag,pb,Object.assign({},it),SET,null);
  if(bag.pos.length){const m=islMesh(bag,islMat('land'));if(OF3.hq){m.castShadow=true;m.receiveShadow=true}g.add(m)}
  if(pb.pos.length)g.add(islMesh(pb,ISL.shellPane));
  g.position.set(it.x,tgHeightAt(it),it.z);g.rotation.y=it.t==='wall'||it.t==='gate'?0:it.r||0;return g;
}
function tgItemDraw(it,pop){
  const L=TG.live;if(!L)return;tgItemOff(it);
  const g=tgItemMesh(it);g.userData.keep=1;L.add(g);const e=TG.item[it.id]={g,age:tgAge(),it};
  if(!tgDone(it)){const s=tgScaffold(it);L.add(s);e.s=s}
  if(pop)e.pop=performance.now();tgItemRise(e);return e;
}
function tgItemOff(it){const e=TG.item[it.id];if(!e)return;[e.g,e.s].forEach(q=>{if(!q)return;TG.live&&TG.live.remove(q);q.traverse(o=>{if(o.geometry)o.geometry.dispose()})});delete TG.item[it.id]}
function tgItemRise(e){const p=tgDone(e.it)?1:e.it.p;e.g.scale.y=.12+.88*p;e.g.visible=p>.02}
function tgScaffold(it){
  const T=OF3.T,D=tgType(it.t),b=islBag(),h=Math.min(1.1,tgTall(it.t)*.75),w=D.w/2,d=D.d/2;
  [[-w,-d],[w,-d],[-w,d],[w,d]].forEach(q=>islBox(b,.03,h,.03,q[0],h/2,q[1],'#c79a5e'));
  [.45,.95].forEach(f=>{islBox(b,D.w,.02,.02,0,h*f,d,'#d8b078');islBox(b,D.w,.02,.02,0,h*f,-d,'#d8b078');islBox(b,.02,.02,D.d,w,h*f,0,'#d8b078');islBox(b,.02,.02,D.d,-w,h*f,0,'#d8b078')});
  const m=islMesh(b,islMat('land'));m.position.set(it.x,ISL.top,it.z);m.rotation.y=it.r||0;m.userData.keep=1;return m;
}
/* Called by islWorld once the ground is drawn: put the town's own things on it. */
function tgWorld(S,ctx){
  if(!TG.build)return;
  const T=OF3.T,SET=islSet(),b=ctx.box;
  const solid=ctx.obst.filter(o=>!o.tree&&!o.flat),near=(o,x,z,m)=>o.rect?Math.abs(x-o.rect.cx)<o.rect.hx+m&&Math.abs(z-o.rect.cz)<o.rect.hz+m:Math.hypot(x-o.x,z-o.z)<o.r+m*.6;
  ctx.blocked=(x,z,m)=>solid.some(o=>near(o,x,z,m===undefined?.1:m));
  const nodes=tgNodes(ctx);tgNodeMeshes(S,nodes,SET);
  TG.W={dist:ctx.dist,blocked:(x,z)=>ctx.blocked(x,z,.08),box:{x0:b.x0,x1:b.x1,z0:b.z0,z1:b.z1},base:null,nodes,sh:ctx.sh,obst:ctx.obst,
    why:(x,z,t)=>tgWhy(ctx,x,z,t),edge:i=>tgEdge(ctx,i),spot:r=>tgSpot(ctx,r)};
  if(!TG.on){
    // at rest: one mesh for every piece, one for their windows
    const bag=islBag(),pb=islBag();
    TG.build.items.forEach(it=>{const y=tgHeightAt(it);tgPaint(bag,pb,it,SET,islM(it.x,y,it.z,it.t==='wall'||it.t==='gate'?0:it.r||0),[it.x,y,it.z])});
    if(bag.pos.length){const m=islMesh(bag,islMat('land'));m.userData.keep=1;if(OF3.hq){m.castShadow=true;m.receiveShadow=true}S.add(m)}
    if(pb.pos.length){const m=islMesh(pb,ISL.shellPane);m.userData.keep=1;S.add(m)}
    return;
  }
  TG.live=new T.Group();TG.live.userData.keep=1;S.add(TG.live);TG.item={};
  if(TG.G){TG.G.nodes=nodes;TG.G.grid=null;TG.G.ver++;TG.G.items.forEach(i=>tgItemDraw(i))}
  if(typeof tgAttach==='function')tgAttach(S);
}
/* Why a piece may not stand here, in words; '' when it may. */
function tgWhy(ctx,x,z,t){
  const sh=ctx.sh,T=tgType(t)||{},small=T.w<=.45;
  if(sh.rooms.some(q=>Math.abs(x-q.cx)<q.hx+.22&&Math.abs(z-q.cz)<q.hz+.22))return 'A department stands there.';
  if(ctx.onPath(x,z,true)&&!small)return 'That would close a street.';
  if(!ctx.offRail(x,z,.36))return sh.canal?'The canal runs there.':'The railway runs there.';
  if(ctx.blocked(x,z,.1))return 'A house or a wall stands there.';
  if(Math.hypot(x-sh.lh.x,z-sh.lh.z)<.9)return 'Your agent\'s landmark stands there.';
  if(!T.flat&&!small&&ctx.lowAt(x,z)===null)return 'That would hide the people working behind it.';
  return '';
}
/* Where raiders come ashore: round the new land, never from the town's side. */
function tgEdge(ctx,i){
  const w=TG.wild,cx=TG_F[0]*(w.q0+w.b),cz=TG_F[1]*(w.q0+w.b),a=Math.PI/4+((i*7%13)/12-.5)*Math.PI*1.15,dx=Math.cos(a),dz=Math.sin(a);
  let r=.5,ok=.5;while(r<14&&tgWildDist(w,cx+dx*r,cz+dz*r)<-.3){if(ctx.dist(cx+dx*r,cz+dz*r)<-.25)ok=r;r+=.15}
  return {x:cx+dx*ok,z:cz+dz*ok};
}
function tgSpot(ctx,r){const w=TG.wild;for(let i=0;i<60;i++){const p=(r()*2-1)*(w.a-1),q=w.q0+.8+r()*(w.b*2-1.6),x=TG_RT[0]*p+TG_F[0]*q,z=TG_RT[1]*p+TG_F[1]*q;
  if(ctx.dist(x,z)<-.4&&!ctx.blocked(x,z,.2)&&!(TG.G?TG.G.items:[]).some(it=>tgIn(it,x,z,.2)))return {x,z}}return null}
/* Is this spot no place for scenery any more: cleared, built on, or dug away? A rock of the old
   shore (`inland`) goes too, once there is land where the sea was. */
function tgGone(x,z,r,inland){
  if(!TG.build)return false;
  if(tgCleared(x,z,r))return true;
  const sh=ISL.sh,d=tgDist({set:sh.set,rooms:sh.rooms,lh:sh.lh,lead:sh.lead,hub:sh.hub,wild:TG.wild,dabs:TG.build.land},x,z,islDist0(sh,x,z));
  return inland?d<-.12:d>-.08;
}
/* Take scenery off the baked land while playing: its triangles shrink to nothing. */
function tgHideScenery(x,z,r,it){
  const g=ISL.land&&ISL.land.geometry;if(!g)return 0;let n=0;
  ISL.parts=ISL.parts.filter(p=>{if(!(it?tgIn(it,p.x,p.z,p.r):Math.hypot(p.x-x,p.z-z)<r+p.r*.4))return true;
    const a=g.attributes.position;a.array.fill(0,p.f0,p.f1);if(a.addUpdateRange)a.addUpdateRange(p.f0,p.f1-p.f0);a.needsUpdate=true;n++;return false});
  return n;
}
