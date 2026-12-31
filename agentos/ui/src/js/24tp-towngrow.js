/* ================= The Town grows with the company =================
   Asked for as "we need to add more objects to the towns, so more departments get added". A department
   used to bring its building and some houses, all alike. Now it brings what its work is about, and the
   town itself gets something for everybody as departments are added.

   - **What a department brings is read from its name**, on the server (office.py `brings`), so the page, the
     terminal and the design panel say the same thing: Research has an observatory, Sales a market. More
     people, more things. This file only finds a spot and draws.
   - **What the town gets is a list in order** (office.py GROWS): the third department brings a market
     square, the fourth a clock tower. Taking a department away takes its things away.
   - **Nothing that stood there moves.** Spots are picked after the houses, from dice of their own, by the
     same rules: never on a street, never in front of people at work.
   - Pieces are the town game's own (TG_DRAW) in the town's style, and the ones below.
   They are scenery: a tap finds nobody, and they stand for no work. GUI and SUI: this. TUI: `bento office`
   lists what each department brought. */
var GW_SIZE={bench:.32,flag:.3,well:.42,lamp:.25,tree:.4,flowers:.2,statue:.45,fountain:.62,garden:.72,sculptures:.78,stand:.74,dome:.72,post:.72,bank:.8,crane:.82,clock:.55,market:.85,store:.72,inn:.8,school:.82,mill:.62,smithy:.7,farm:1,monument:1};
/* The pieces the game doesn't have. `P` is its pen (tgPen), `c` its style. */
var GW_DRAW={
  dome:(P,c)=>{const w=tgStyle(c.SET).wall||'#ecdfc9';P.cyl(.36,.4,.5,0,.25,0,w,22,ISL_K.plaster,true);P.cyl(.41,.41,.05,0,.51,0,'#e8dfd0',22,ISL_K.stone);const g=new OF3.T.SphereGeometry(.36,22,10,0,6.284,0,1.571);g.translate(0,.53,0);P.raw(g,islMix('#5c7f8c',c.SET.roof||'#5c7f8c',.35));
    for(let i=0;i<6;i++){const t=new OF3.T.TorusGeometry(.363,.009,4,14,1.571);t.rotateY(i*1.047);t.translate(0,.53,0);P.raw(t,'#d9c08a')}P.beam(.06,.72,.1,.34,1.06,.42,.055,'#d9b45a');P.beam(.32,1.04,.4,.38,1.1,.46,.07,'#e9c96c');P.box(.16,.28,.03,0,.14,.39,'#5a3422',ISL_K.wood);[-.7,.7,2.4,-2.4].forEach(a=>P.glow(.035,Math.sin(a)*.385,.3,Math.cos(a)*.385))},
  sculptures:(P,c)=>{P.box(1.05,.05,.8,0,.025,0,'#d5cbbb',ISL_K.stone);[[-.32,-.14],[.02,.16],[.34,-.1]].forEach((q,i)=>{P.box(.2,.16,.2,q[0],.13,q[1],'#c2b7a5',ISL_K.stone,true);
      if(!i){const t=new OF3.T.TorusGeometry(.13,.035,8,20);t.rotateY(.6);t.translate(q[0],.36,q[1]);P.raw(t,c.accent)}else if(i===1){P.ball(.09,q[0],.3,q[1],'#e9e2d6');P.ball(.065,q[0]+.02,.44,q[1],'#e9e2d6');P.ball(.045,q[0],.54,q[1],'#e9e2d6')}else{for(let k=0;k<5;k++){const b=new OF3.T.BoxGeometry(.13-k*.014,.05,.13-k*.014);b.rotateY(k*.32);b.translate(q[0],.235+k*.05,q[1]);P.raw(b,islMix('#c98a4a',c.accent,k*.12))}}})
    P.beam(-.02,0,-.3,-.1,.5,-.34,.014,'#7a5a3c');P.beam(.14,0,-.3,.1,.5,-.34,.014,'#7a5a3c');P.box(.26,.2,.015,.03,.36,-.315,'#f3ecdf');P.glow(.03,.46,.3,.32);P.cyl(.012,.016,.28,.46,.14,.32,'#3a3f4a',6)},
  stand:(P,c)=>{P.cyl(.46,.5,.13,0,.065,0,'#cbbfae',8,ISL_K.stone);for(let i=0;i<8;i++){const a=i/8*6.283+.39;P.cyl(.018,.022,.52,Math.cos(a)*.4,.39,Math.sin(a)*.4,'#efe7da',8)}P.cone(.54,.3,0,.8,0,islMix('#7a4438',c.accent,.5),8);P.cyl(.47,.47,.03,0,.65,0,'#efe7da',8);P.ball(.035,0,.98,0,'#e8c35a');P.flag(0,.95,0,.2,c.accent);for(let i=0;i<8;i++){const a=i/8*6.283;P.glow(.026,Math.cos(a)*.44,.6,Math.sin(a)*.44)}[-.14,.02,.16].forEach((x,i)=>{P.box(.05,.09,.05,x,.17,.1-i*.06,'#6b4a34',ISL_K.wood);P.beam(x,.13,.02,x,.3,.02,.006,'#3a3f4a');P.box(.09,.06,.008,x,.31,.025,'#f6f1e6')})},
  post:(P,c)=>{tgBlock(P,c.SET,.74,.5,.52,0,-.06,{door:1,pitched:1,rise:.3});P.box(.4,.1,.03,0,.47,.225,c.accent);P.cyl(.05,.055,.24,.43,.12,.2,'#b8402f',12);P.ball(.05,.43,.24,.2,'#b8402f');P.box(.05,.008,.01,.43,.2,.253,'#2b1a16');[-.3,-.2].forEach((x,i)=>P.box(.12,.09,.1,x,.045+i*.0,.32+i*.05,'#b98a5a',ISL_K.wood));P.glow(.03,.22,.4,.24)},
  bank:(P,c)=>{P.box(1.02,.1,.8,0,.05,0,'#cfc4b2',ISL_K.stone);P.box(.92,.06,.74,0,.13,0,'#d9cfbe',ISL_K.stone);P.box(.78,.5,.5,0,.41,-.07,'#e6dccb',ISL_K.stone,true);for(let i=0;i<5;i++)P.cyl(.034,.04,.48,-.36+i*.18,.4,.27,'#f1eadc',12,ISL_K.plaster);P.box(.92,.07,.72,0,.67,0,'#e2d8c6',ISL_K.stone);const s=new OF3.T.Shape();s.moveTo(-.47,0);s.lineTo(.47,0);s.lineTo(0,.22);s.lineTo(-.47,0);const g=new OF3.T.ExtrudeGeometry(s,{depth:.7,bevelEnabled:false});g.translate(0,.705,-.35);P.raw(g,islMix(tgStyle(c.SET).roof||'#8a7f78','#d9cfbe',.35),ISL_K.tile);P.cyl(.06,.06,.02,0,.79,.36,'#e8c35a',16);P.box(.15,.32,.02,0,.33,.19,'#4a3226',ISL_K.wood);[-.28,.28].forEach(x=>P.glow(.03,x,.45,.3))},
  crane:(P,c)=>{P.box(.3,.06,.3,-.24,.03,-.1,'#7a7268',ISL_K.stone);[[-.32,-.18],[-.16,-.18],[-.32,-.02],[-.16,-.02]].forEach(q=>P.beam(q[0],.05,q[1],-.24+(q[0]+.24)*.5,1.05,-.1+(q[1]+.1)*.5,.018,'#8a5f3c'));[.3,.6,.9].forEach(y=>P.box(.16,.02,.16,-.24,y,-.1,'#8a5f3c',ISL_K.wood));P.beam(-.5,1.0,-.16,.42,1.3,.16,.026,'#8a5f3c');P.box(.13,.13,.13,-.5,.96,-.16,'#6f675f',ISL_K.stone);P.beam(.4,1.28,.15,.4,.62,.15,.006,'#2b211b');P.box(.2,.17,.2,.4,.53,.15,'#b0804e',ISL_K.wood);
    [[.1,.3,.2,0],[.32,.38,.17,0],[.14,.31,.15,.2],[-.06,.36,.14,0]].forEach((q,i)=>P.box(q[2],q[2],q[2],q[0],q[2]/2+q[3],q[1],i%2?'#a87a4c':'#c09058',ISL_K.wood));P.box(.17,.02,.17,.32,.18,.38,c.accent)},
  clock:(P,c)=>{const w=tgStyle(c.SET).wall||'#ecdfc9',k=ISL_K[tgStyle(c.SET).k||'plaster'];P.box(.46,.12,.46,0,.06,0,'#b9ad9b',ISL_K.stone);P.box(.36,1.35,.36,0,.75,0,w,k,true);[.55,1.05,1.4].forEach(y=>P.box(.4,.035,.4,0,y,0,'#e6dccb',ISL_K.stone));P.box(.4,.4,.4,0,1.6,0,islShade(w,.96),k);P.hip(.52,.52,.52,0,1.8,0,tgStyle(c.SET).roof||'#7a4438');P.ball(.03,0,2.36,0,'#e8c35a');
    [0,1,2,3].forEach(i=>{const a=i*1.571,s=Math.sin(a),q=Math.cos(a),f=new OF3.T.CylinderGeometry(.14,.14,.02,22);f.rotateX(1.571);f.rotateY(a);f.translate(s*.205,1.61,q*.205);P.raw(f,'#fff6df');[[.1,.4],[.065,2.2]].forEach(h=>{const b=new OF3.T.BoxGeometry(.014,h[0],.008);b.translate(0,h[0]/2,0);b.rotateZ(h[1]);b.rotateY(a);b.translate(s*.22,1.61,q*.22);P.raw(b,'#2a2220')})});P.glow(.05,0,1.25,.2)},
};
if(typeof TG_DRAW==='object')Object.keys(GW_DRAW).forEach(k=>{if(!TG_DRAW[k])TG_DRAW[k]=GW_DRAW[k]});
/* Called by islWorld after the houses. `x`: what it knows about the ground. */
function gwTown(S,x){
  const {bag,sh,free,lowAt,spots,obst,top,height,SET,onPath,offRail}=x,U=islBag(),done={dept:{},town:[]},depts=sh.rooms.filter(q=>q.r.kind==='dept');ISL.grown=done;
  if(typeof tgActive==='function'&&TG.on)return;
  // in step with the town: what fills a small square would be lost on a large one
  const big=Math.max(1.1,Math.min(1.8,.5+sh.hub*.115)),size=t=>(GW_SIZE[t]||.3)*(/^(tree|flowers|lamp|bench)$/.test(t)?1.05:big);
  const stand=(t,rnd,px,pz,k,i)=>{const y=height(px,pz)-.02,m=islM(px,y,pz,Math.PI/4+(rnd()-.5)*.5).multiply(new OF3.T.Matrix4().makeScale(k*size(t)/(GW_SIZE[t]||.3),k*size(t)/(GW_SIZE[t]||.3),k*size(t)/(GW_SIZE[t]||.3)));
    tgPaint(bag,U,{t,x:px,z:pz,v:i,age:2},SET,m,[px,y,pz]);spots.push({x:px,z:pz});obst.push({x:px,z:pz,r:size(t)*k*.45})};
  const put=(t,rnd,cx,cz,r0,r1)=>{const g=size(t),tall=g>.5&&t!=='garden'&&t!=='farm'&&t!=='market';
    for(const k of [1,.86,.72])for(let i=0;i<90;i++){const a=rnd()*6.283,r=r0+rnd()*(r1-r0),px=cx+Math.cos(a)*r,pz=cz+Math.sin(a)*r;if(!free(px,pz,.3+g*k*.62))continue;if([0,1.571,3.142,4.712].some(b=>!free(px+Math.cos(b)*g*k*.4,pz+Math.sin(b)*g*k*.4,.3)))continue;const lo=lowAt(px,pz);if(lo===null||(lo&&tall&&(t==='clock'||t==='crane'||t==='mill')))continue;
      stand(t,rnd,px,pz,k,i);return true}
    return false};
  // the green between two streets, inside the ring of rooms: it was an empty lawn that grew with every department
  const lawn=(x,z,g)=>{const r=Math.hypot(x,z);if(r<sh.plaza+g*.6+.15||r>sh.hub+.5||onPath(x,z)||height(x,z)<top-.01)return false;
    return !sh.rooms.some(o=>Math.abs(x-o.cx)<o.hx+.3+g*.5&&Math.abs(z-o.cz)<o.hz+.3+g*.5||islSeg(x,z,0,0,o.cx,o.cz)<.46+g*.5)&&Math.abs(r-OF3_RING/OF3_U)>.34+g*.5&&!spots.some(s=>Math.hypot(s.x-x,s.z-z)<.34+g*.62)&&!(sh.canal&&!x_off(x,z,g))};
  const x_off=(x,z,g)=>typeof offRail!=='function'||offRail(x,z,.4+g*.4);
  const near=(t,rnd,q)=>{const g=size(t);for(const k of [1,.86])for(let i=0;i<70;i++){const d=.42+rnd()*.42,side=(rnd()<.5?-1:1)*(.5+g*.5+rnd()*1.7),l=Math.hypot(q.cx,q.cz)||1,px=q.cx*d-q.cz/l*side,pz=q.cz*d+q.cx/l*side;
      if(!lawn(px,pz,g*k)||Math.min(...sh.rooms.filter(o=>o!==q).map(o=>Math.hypot(o.cx-px,o.cz-pz)))<Math.hypot(q.cx-px,q.cz-pz)*.86)continue;const lo=lowAt(px,pz);if(lo===null&&g>.35&&t!=='garden'&&t!=='farm'&&t!=='sculptures')continue;stand(t,rnd,px,pz,k,i,1);return true}return false};
  const mid=(t,rnd)=>{const g=size(t);for(const k of [1,.86])for(let i=0;i<120;i++){const a=rnd()*6.283,r=sh.plaza+rnd()*(sh.hub-sh.plaza),px=Math.cos(a)*r,pz=Math.sin(a)*r;if(!lawn(px,pz,g*k))continue;const lo=lowAt(px,pz);if(lo===null&&t!=='garden')continue;stand(t,rnd,px,pz,k,i);return true}return false};
  depts.forEach(q=>{let h=7;for(const c of q.r.name)h=(h*33+c.charCodeAt(0))%99991;const rnd=of3Rand(h),got=[];(q.r.brings||[]).forEach((t,i)=>{if(i%2?put(t,rnd,q.dx,q.dz,.1,q.dr+(sh.walled?3.4:1.5))||near(t,rnd,q):near(t,rnd,q)||put(t,rnd,q.dx,q.dz,.1,q.dr+(sh.walled?3.4:1.5)))got.push(t)});done.dept[q.r.name]=got});
  // and for each person a tree, a bed of flowers, a bench or a lamp beside their street
  depts.forEach(q=>{const rnd=of3Rand(q.r.name.length*71+9);(q.r.members||[]).slice(0,8).forEach((m,i)=>['tree','flowers','bench','lamp'].forEach((t,k)=>{if((i+k)%4<2)near(t,rnd,q)}))});
  ((OFFICE.view&&OFFICE.view.grows)||[]).forEach((g,i)=>{if((mid(g,of3Rand(300+i*13))||put(g,of3Rand(500+i*17),0,0,sh.hub*.8,sh.rmax+(sh.walled?1.8:.5))))done.town.push(g)});
  if(U.pos.length){const m=islMesh(U,ISL.shellPane);m.userData.keep=1;S.add(m)}
}
