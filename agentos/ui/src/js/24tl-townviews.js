/* ================= Views: a place to stand for every town =================
   Emberwick (24tj) was the first town drawn as a place: seen from in front, under its own sky, with
   something to look at behind it. Asked for next as "redo the other six towns in this look". So what
   was Emberwick's alone is now a row here, and a town names the one it wants (`look.view`,
   office.py LOOK_PARTS): the hour and weather of its own, the sky, the far shore, and the big thing
   on the hill behind. Any view goes with any setting and any houses.

   - **A town with no view is drawn as it always was.** Nobody's own town changes under them.
   - **Every house style has its own kit** (GV_KIT): what the walls are made of, how a window is
     shaped, which roofs its departments get. A department's building still opens because somebody in
     it works (islShells); the hill, the balloons, the lanterns and the far shore are scenery.
   - **Same cost rules as 24tj**: one mesh for the land, instanced windows, one set of points for
     lamps, and fewer of everything where OF3.hq is false.
   GUI and SUI: this. TUI: `bento office island look view bay`, and `bento office towns use lantern-bay`. */
var GV={
  ember:{pale:'#e3cabd',snow:1,bridge:1,warm:'#ff9a4c',r:5.9,rise:2.7,aurora:1,fog:1,wreath:['#ff5a48','#ffd27a'],bulbs:['#ffd890','#ff8a70','#ffe9b8','#a8ecd8'],
    far:{hill:1.9,mtn:1,low:'#3c5a5c',rock:'#5d5674',cap:'#c9d2ea',capAt:[.52,.86],tree:'fir',trees:1,cols:['#365a58','#5f8286','#a9bccb'],lights:34,lanterns:34}},
  bay:{hour:19.1,weather:'clear',pale:'#fff4e0',wall:'#f4efe4',roof:'#2f8a8c',leaves:'#5f8f5a',warm:'#ffa552',r:5.6,rise:1.7,aurora:0,fog:.85,bulbs:['#ffd890','#ffb870','#ffe9b8','#ff9a6a'],
    keys:{5:['#23305f','#d98a78','#e8c0b0',1.2,1,.7],18.4:['#3a4f94','#ffb27a','#ffc08a',1.9,.95,.42],20:['#1b2a63','#e0787a','#e8b8b0',1.25,.75,.86]},
    far:{hill:1.5,mtn:.34,low:'#4d7a62',rock:'#7d7f78',cap:'#93a678',capAt:[.8,1],tree:'round',trees:.6,cols:['#4f7d58','#5f8f5c','#7aa066'],lights:90,lanterns:46,float:70}},
  rose:{hour:7,weather:'clear',pale:'#fbe3d8',wall:'#e2b0a4',roof:'#4a6488',leaves:'#6f9a5c',warm:'#ffb070',r:6.1,rise:2.5,bridge:1,aurora:0,fog:.8,petals:['#ffd0dc','#f7a8bf'],wreath:['#ff8fb0','#ffe0ea'],bulbs:['#ffd8e0','#ffb0c4','#fff0d8','#ffe0a8'],
    keys:{5:['#4a4f94','#f3a08e','#ffc0a8',1.4,1,.62],7.5:['#86a4e2','#ffc6b8','#ffd8b8',2.2,1,.22]},
    far:{hill:2.6,mtn:.72,low:'#6f9a68',rock:'#8d84a0',cap:'#d8cfe0',capAt:[.7,.98],tree:'round',trees:.9,cols:['#5f8f58','#79a865','#e6a9b8'],lights:14,lanterns:0}},
  vale:{hour:10,weather:'clear',pale:'#fff2dc',wall:'#f3ead9',roof:'#7d5a68',leaves:'#efa9bd',warm:'#ffb870',r:6.2,rise:2.0,aurora:0,fog:.72,petals:['#ffd3df','#ffb3c8'],bulbs:['#ffe0a8','#ffc4d4','#fff0d8','#d8f0c0'],
    keys:{7.5:['#7fb0e8','#ffd9c4','#ffe2c4',2.1,1,.12],12:['#5aa0e6','#d6ecf6','#fff2dc',2.6,1.12,0]},
    far:{hill:3.4,mtn:.5,low:'#86b56a',rock:'#8a9a8c',cap:'#b8cfa0',capAt:[.78,1],tree:'round',trees:1.15,cols:['#eea6bb','#7fae5e','#f6c6d3'],lights:10,lanterns:0}},
  sands:{hour:17.3,weather:'clear',pale:'#f6deb2',wall:'#e4b988',roof:'#c7683f',leaves:'#7f9a4c',warm:'#ffa04a',r:6.2,rise:1.8,aurora:0,fog:.8,bulbs:['#ffd890','#ffb060','#ffe9b8','#8fe0d0'],
    keys:{16:['#5f8fcf','#ffdfae','#ffd49a',2.4,1,.03],18.4:['#4a4a92','#ff9f62','#ffb070',1.9,.9,.5],20:['#1a1f58','#a85a6e','#d8b8d0',1.25,.75,.92]},
    far:{hill:2.2,mtn:.3,dune:1,low:'#dcae72',rock:'#b9703f',cap:'#efcf98',capAt:[.86,1],tree:'palm',trees:.1,cols:['#7f9a4c','#92a856','#6f8a44'],lights:16,lanterns:14}},
  frost:{hour:21,weather:'snow',pale:'#d8c3a4',wall:'#8a5a3a',roof:'#a8413a',leaves:'#4f7a6c',warm:'#ff9a4c',snow:1,r:5.8,rise:2.1,aurora:1.9,fog:.9,bulbs:['#ffd27a','#ff6a5a','#9fe8d8','#fff0c8'],wreath:['#ff5a48','#ffd27a'],
    keys:{18.4:['#23346e','#c98aa8','#e8c8e0',1.4,.9,.75],20:['#0b1a48','#3f6a94','#b8d0ff',1.25,.85,.97],24:['#081236','#2c5478','#a8c4ff',1.2,1,1],0:['#081236','#2c5478','#a8c4ff',1.2,1,1]},
    sand:'#c3d0e2',
    far:{hill:2.4,mtn:.62,low:'#4a6a74',rock:'#56607c',cap:'#d5e0f2',capAt:[.42,.8],tree:'fir',trees:1.2,cols:['#2c4f52','#5a7f88','#c4d6e2'],lights:18,lanterns:0}},
  copper:{hour:18.2,weather:'clear',pale:'#f7ead2',wall:'#e6cfae',roof:'#5f9d8c',leaves:'#5f7f56',warm:'#ffa85a',r:6.0,rise:.7,aurora:0,fog:.85,bulbs:['#ffd890','#ffc090','#fff0c8','#a8e0d0'],
    keys:{16:['#6f94c8','#ffe0b8','#ffd8a4',2.3,1,.05],18.4:['#4f5a9a','#ffb48a','#ffc090',1.8,.92,.46],20:['#1f2a62','#c07488','#dcb8c8',1.25,.75,.9]},
    far:{hill:.7,mtn:.42,low:'#7f9a72',rock:'#8a8494',cap:'#a8b48c',capAt:[.8,1],tree:'round',trees:.35,cols:['#5f7f56','#6f8f5c','#86a06a'],lights:70,lanterns:10,city:1}},
  // the hill town at the blue hour (24to): a long lens, its own sky, a picture finished like a photograph
  peak:{hour:17.62,weather:'clear',real:1,near:62,fov:19,low:.33,sky:.80,exp:1.35,peak:47,rise:12.4,pale:'#a79c8d',wall:'#cbbda6',roof:'#3f454f',leaves:'#33504a',warm:'#ffa552',snow:1,bridge:0,r:8,aurora:0,fog:1,bulbs:['#ffd890'],sand:'#8d877e',
    table:[[0,'#0b1230','#26345e','#b9bcff',1,1,1],[6.4,'#0f1a40','#3a4a78','#b9bcff',1,1,1],[7.4,'#5f7fc0','#ffd2bc','#ffe0c8',1.6,1,.25],[8.6,'#6f9ad8','#dfe8f4','#fff0dc',2,1,0],[16,'#6f94cc','#ffe2c4','#ffd9a8',2,1,0],[17,'#4a5f9c','#f0b8a0','#ffc090',1.4,1,.35],[17.6,'#22356e','#9a8fb4','#cfc6ff',1.1,1,.86],[18.4,'#101a44','#3a4a80','#b9bcff',1,1,1],[24,'#0b1230','#26345e','#b9bcff',1,1,1]],
    far:{hill:1.9,mtn:1,low:'#3c5a5c',rock:'#5d5674',cap:'#c9d2ea',capAt:[.52,.86],tree:'fir',trees:1,cols:['#365a58','#5f8286','#a9bccb'],lights:0,lanterns:0}},
};
var GV_BIG=1.32;                       // how much larger than life the thing on the hill is
/* What each house style is made of. `k` is ISL_K's number (3 plaster, 5 stone, 6 wood). */
var GV_KIT={
  gothic:{k:5,pier:1,pin:1,turret:1,arch:'point',forms:['nave','spires','observatory','belfry'],lead:'keep',meet:'round'},
  timber:{k:5,pier:1,turret:1,frame:1,arch:'point',forms:['nave','spires','belfry','gallery'],lead:'keep',meet:'round'},
  cottage:{k:3,shut:1,quoin:1,arch:'round',forms:['nave','gallery','belfry','dome'],lead:'gallery',meet:'round'},
  cube:{k:3,arch:'round',forms:['terrace','dome','bell','steps'],lead:'steps',meet:'dome'},
  venetian:{k:3,quoin:1,arcade:1,arch:'point',forms:['palazzo','dome','bell','gallery'],lead:'dome',meet:'dome'},
  slate:{k:3,beams:1,arch:'flat',forms:['slate'],lead:'slate',meet:'slate'},
  cabin:{k:6,logs:1,arch:'flat',forms:['nave','stave','gallery','nave'],lead:'stave',meet:'stave'},
};
function gvOf(S){return GV[S&&S.view]||GV.ember}
function gvKit(st){if(GR.view&&GR.view.real)return GV_KIT.slate;return GV_KIT[st||islSet().house]||GV_KIT.cottage}
/* The hours of a view: the winter evening's own rows, with the ones it names laid over them. */
function gvKeys(P){return P.table||(P.table=GR_KEYS.map(r=>P.keys&&P.keys[r[0]]?[r[0],...P.keys[r[0]]]:P.hour!==undefined&&!(r[0]%24)?[r[0],'#0e1a44','#3a4676','#b0c0ff',1.2,1,1]:r))}
/* Lays a view over a setting's row (islSetOf). Colours somebody chose win over the view's. */
function gvLay(o,name,own){
  const P=Object.prototype.hasOwnProperty.call(GV,name)&&GV[name];if(!P||name==='ember')return o;
  o.view=name;o.grand=1;o.own={hour:P.hour,weather:P.weather};['wall','roof','leaves'].forEach(k=>{if(!own[k])o[k]=P[k]});if(P.sand)o.sand=P.sand;
  return o;
}

/* ---------------- small pieces ---------------- */
function gvCyl(bag,m,x,y,z,a,b,h,c,k,n,ao){const g=new OF3.T.CylinderGeometry(a,b,h,n||(OF3.hq?20:10));g.translate(x,y+h/2,z);islAdd(bag,g,m,c,ao||0,k===undefined?ISL_K.plaster:k)}
function gvBall(bag,m,x,y,z,r,c,k){const g=r<.06?new OF3.T.IcosahedronGeometry(r,0):new OF3.T.SphereGeometry(r,OF3.hq?12:8,OF3.hq?8:6);g.translate(x,y,z);islAdd(bag,g,m,c,0,k)}
/* A dome on its drum: ribs, a lit lantern at the top, a gold tip. `onion` swells before it closes. */
function gvDome(bag,pl,m,x,y,z,R,dh,o){
  o=o||{};const T=OF3.T,n=OF3.hq?30:16,wall=o.wall||islSet().wall,col=o.col||islSet().roof,H=R*(o.tall||1.05),p=[],q=OF3.hq?14:8;
  gvCyl(bag,m,x,y,z,R,R*1.02,dh,wall,o.k===undefined?ISL_K.plaster:o.k,n,true);gvCyl(bag,m,x,y+dh-.03,z,R*1.09,R*1.05,.09,GR_PALE,ISL_K.plaster,n);
  if(dh>.3){const w=Math.min(.26,R*.28),nw=o.n||Math.max(6,Math.round(R*9)),hh=Math.min(dh*.66,w*2.4);for(let i=0;i<nw;i++){const a=i/nw*6.283;grWindow(bag,pl,m,x+Math.sin(a)*(R+.01),y+dh*.16,z+Math.cos(a)*(R+.01),a,w,hh,'#fff0d0')}}
  for(let i=0;i<=q;i++){const t=i/q,a=t*Math.PI/2,r=o.onion?R*(Math.cos(a)*(1+.55*Math.sin(a*2)*(1-t*.4))):R*Math.cos(a);p.push(new T.Vector2(Math.max(.004,r),H*Math.sin(a)*(o.onion?1.25:1)))}
  const g=new T.LatheGeometry(p,n);g.translate(x,y+dh+.05,z);islAdd(bag,g,m,col,0,o.tile?ISL_K.tile:ISL_K.plain);
  if(OF3.hq&&!o.onion)for(let k=0;k<8;k++){const e=new T.TorusGeometry(R*1.005,Math.max(.012,R*.018),5,14,1.571);e.scale(1,H/R,1);e.rotateY(k*Math.PI/4);e.translate(x,y+dh+.05,z);islAdd(bag,e,m,o.rib||islMix(col,'#ffffff',.3))}
  const ty=y+dh+H*(o.onion?1.25:1);
  if(o.lamp&&R>.4){const r=R*.17;gvCyl(GR.lit,m,x,ty,z,r*.8,r*.8,r*2.1,'#ffd890',0,10);for(let k=0;k<6;k++){const a=k/6*6.283;gvCyl(bag,m,x+Math.cos(a)*r,ty,z+Math.sin(a)*r,r*.16,r*.16,r*2.1,GR_PALE,3,5)}
    grSpire(bag,m,x,ty+r*2.1,z,r*1.05,r*2.6,col);grGlow(m,x,ty+r,z,R*2.4,'#ffbe70',.05)}
  else{gvCyl(bag,m,x,ty-.02,z,.014,.02,R*.42,GR_GOLD,0,6);gvBall(bag,m,x,ty+R*.42,z,Math.max(.03,R*.09),GR_GOLD)}
}
/* A block: walls, plinth, cornice and rows of windows on the sides you can see. */
function gvBlock(bag,pl,m,x,y,z,ry,w,h,d,o){
  o=o||{};const q=grAt(m,x,y,z,ry),K=gvKit(),wall=o.wall||islSet().wall,rows=o.rows===undefined?Math.max(1,Math.round(h/.8)):o.rows,ww=o.w||.2;
  islBox(bag,w,h,d,0,h/2,0,wall,q,true,o.k||K.k);islBox(bag,w+.1,.12,d+.1,0,.06,0,islShade(GR_PALE,.92),q,0,ISL_K.stone);islBox(bag,w+.12,.08,d+.12,0,h-.02,0,GR_PALE,q,0,ISL_K.plaster);
  for(let f=0;f<rows;f++){const fy=.16+f*(h-.2)/rows,wh=Math.min((h-.2)/rows*.62,ww*2.5);
    [[0,1,w,0],[1,0,d,Math.PI/2],[-1,0,d,-Math.PI/2]].forEach(s=>{const n=Math.max(1,Math.round(s[2]/(o.bay||ww*2.6)));for(let i=0;i<n;i++){const u=-s[2]/2+(i+.5)*s[2]/n;
      if(o.door&&!f&&s[1]&&Math.abs(u)<.3)continue;grWindow(bag,pl,q,s[0]?s[0]*(w/2+.012):u,fy,s[0]?u:d/2+.012,s[3],ww,wh)}})
    if(f)islBox(bag,w+.05,.035,d+.05,0,fy-.09,0,GR_PALE,q,0,ISL_K.plaster)}
  if(o.door)islAdd(bag,grArch(o.door,o.door*1.9,.04),q.clone().multiply(islM(0,0,d/2+.02,0)),'#5a3422',0,ISL_K.wood);
  return q;
}
/* A square tower: the bell tower, the wind tower, the clock tower. `top` is what closes it. */
function gvSquare(bag,pl,m,x,y,z,w,h,o){
  o=o||{};const wall=o.wall||islSet().wall,roof=o.roof||islSet().roof,q=grAt(m,x,y,z,o.ry||0),K=gvKit(),T=OF3.T,bh=w*1.15;
  islBox(bag,w,h,w,0,h/2,0,wall,q,true,o.k||K.k);[-1,1].forEach(a=>[-1,1].forEach(b=>islBox(bag,w*.16,h,w*.16,a*w*.46,h/2,b*w*.46,islMix(wall,GR_PALE,.6),q,0,ISL_K.plaster)));
  islBox(bag,w*1.18,w*.13,w*1.18,0,h,0,GR_PALE,q,0,ISL_K.plaster);
  const n=Math.max(1,Math.floor(h/1.1));for(let f=0;f<n;f++)[0,1,3].forEach(k=>grWindow(bag,pl,q.clone().multiply(islM(0,0,0,k*Math.PI/2)),0,.35+f*1.1,w/2+.01,0,w*.2,w*.55));
  if(o.bell!==0){[-1,1].forEach(a=>[-1,1].forEach(b=>islBox(bag,w*.2,bh,w*.2,a*w*.4,h+bh/2,b*w*.4,wall,q,0,ISL_K.plaster)));islBox(bag,w*1.14,w*.12,w*1.14,0,h+bh,0,GR_PALE,q,0,ISL_K.plaster);
    const b=new T.CylinderGeometry(w*.1,w*.24,w*.44,12);b.translate(0,h+bh*.5,0);islAdd(bag,b,q,GR_GOLD);grGlow(q,0,h+bh*.5,0,w*2.4,'#ffb45e',.06)}
  const t=h+(o.bell===0?w*.06:bh+w*.06);
  if(o.top==='dome')gvDome(bag,pl,q,0,t,0,w*.44,.1,{col:roof});else if(o.top!=='flat'){const s=islHip(w*1.12,w*1.12,w*(o.rise||1.9));s.translate(0,t,0);islAdd(bag,s,q,roof,0,ISL_K.tile);gvBall(bag,q,0,t+w*(o.rise||1.9)+.03,0,w*.08,GR_GOLD)}
  else for(let k=0;k<4;k++)islBox(bag,w*.22,w*.2,w*.22,(k%2?1:-1)*w*.42,t+w*.1,(k>1?1:-1)*w*.42,wall,q,0,ISL_K.plaster);
}
/* Columns in a line under a beam, along x. */
function gvColumns(bag,m,x,y,z,ry,n,step,h){const q=grAt(m,x,y,z,ry);for(let i=0;i<n;i++){const u=(i-(n-1)/2)*step;gvCyl(bag,q,u,.06,0,.055,.07,h-.12,GR_PALE,3,12);islBox(bag,.19,.07,.19,u,.035,0,GR_PALE,q);islBox(bag,.19,.06,.19,u,h-.05,0,GR_PALE,q)}islBox(bag,n*step+.1,.14,.26,0,h+.05,0,GR_PALE,q,0,ISL_K.plaster)}
/* A palm: a leaning ringed trunk and leaves that hang. */
function gvPalm(bag,rnd,x,y,z,s){
  const T=OF3.T,h=(1.15+rnd()*.5)*s,la=rnd()*6.283,l=.22*s,at=t=>new T.Vector3(x+Math.cos(la)*l*t*t,y+h*t,z+Math.sin(la)*l*t*t),n=OF3.hq?6:3;
  for(let i=0;i<n;i++){const a=at(i/n),b=at((i+1)/n),g=new T.CylinderGeometry(.034*s,.05*s,a.distanceTo(b)*1.04,7);g.applyQuaternion(new T.Quaternion().setFromUnitVectors(new T.Vector3(0,1,0),b.clone().sub(a).normalize()));g.translate((a.x+b.x)/2,(a.y+b.y)/2,(a.z+b.z)/2);islAdd(bag,g,null,i%2?'#8a6a48':'#7a5c3e',0,ISL_K.wood)}
  const e=at(1),leaf=islShade(islSet().leaves||'#7f9a4c',.86+rnd()*.3),L=OF3.hq?11:7;
  for(let i=0;i<L;i++){const a=i/L*6.283+rnd()*.3,up=i%2?.3:.12,len=(.55+rnd()*.14)*s,pos=[],seg=4;
    for(let k=0;k<seg;k++){const P=u=>{const r=len*u,yy=(up*Math.sin(u*2.2)-.62*u*u)*s;return [e.x+Math.cos(a)*r,e.y+yy,e.z+Math.sin(a)*r]},w=u=>.085*s*Math.sin(Math.PI*Math.min(1,.12+u*.88)),p=P(k/seg),q=P((k+1)/seg),nx=-Math.sin(a),nz=Math.cos(a);
      [-1,1].forEach(d=>{const A=[p[0]+nx*w(k/seg)*d,p[1]-.05*s,p[2]+nz*w(k/seg)*d],B=[q[0]+nx*w((k+1)/seg)*d,q[1]-.05*s,q[2]+nz*w((k+1)/seg)*d];const f=d>0?[p,A,q,q,A,B]:[p,q,A,q,B,A];f.forEach(v=>pos.push(...v));f.slice().reverse().forEach(v=>pos.push(...v))})}
    const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(pos,3));g.computeVertexNormals();islAdd(bag,g,null,islShade(leaf,i%2?1:.86),0,ISL_K.leaf)}
  for(let i=0;i<4;i++)gvBall(bag,null,e.x+Math.cos(i*1.6)*.06*s,e.y-.05*s,e.z+Math.sin(i*1.6)*.06*s,.035*s,'#8a5a30');
}
/* A tree with a trunk that forks and a crown made of clouds of leaves. `r` across, `h` to the crown. */
function gvGreatTree(bag,rnd,m,x,y,z,h,r,hex){
  const T=OF3.T,hq=OF3.hq,limb=(a,b,c,ra,rb)=>{const cv=new T.QuadraticBezierCurve3(a,b,c),n=hq?7:4;for(let i=0;i<n;i++){const p=cv.getPoint(i/n),q=cv.getPoint((i+1)/n),f=i/n,g=new T.CylinderGeometry(ra+(rb-ra)*(f+1/n),ra+(rb-ra)*f,p.distanceTo(q)*1.08,hq?9:6);
    g.applyQuaternion(new T.Quaternion().setFromUnitVectors(new T.Vector3(0,1,0),q.clone().sub(p).normalize()));g.translate((p.x+q.x)/2,(p.y+q.y)/2,(p.z+q.z)/2);islAdd(bag,g,m,'#6a4a3c',0,ISL_K.wood)}};
  const V=(a,b,c)=>new T.Vector3(x+a,y+b,z+c),fork=V(.1*r,h*.42,0),tips=[];
  limb(V(0,-.2,0),V(-.12*r,h*.2,.05*r),fork,.15*r,.1*r);for(let i=0;i<6;i++){const a=i/6*6.283;limb(V(Math.cos(a)*.3*r,-.12,Math.sin(a)*.3*r),V(Math.cos(a)*.12*r,.05*h,Math.sin(a)*.12*r),V(0,h*.16,0),.05*r,.07*r)}
  for(let i=0;i<7;i++){const a=i/7*6.283+.3,k=.5+rnd()*.22,tip=V(Math.cos(a)*r*k,h*(.78+rnd()*.2),Math.sin(a)*r*k);limb(fork,V(Math.cos(a)*r*k*.6,h*.55,Math.sin(a)*r*k*.6),tip,.07*r,.025*r);tips.push(tip)}
  const n=hq?58:26;for(let i=0;i<n;i++){const u=i/n,a=i*2.399,q=Math.sqrt(1-Math.pow(u*1.25-.25,2)),rr=r*(.92*q)*(.72+rnd()*.3),yy=h*(.78+.62*u)+(rnd()-.5)*.2,s=r*(.2+rnd()*.13)*(hq?1:1.5),g=islLump(s,2,.55,rnd()*20);
    g.scale(1.12,.78,1.12);g.translate(x+Math.cos(a)*rr,y+yy,z+Math.sin(a)*rr);islAdd(bag,g,m,islShade(islMix(hex,'#ffffff',u*.28),.86+rnd()*.24),'leaf')}
  return tips;
}

/* ---------------- a house, in the style of its town ---------------- */
function gvHouse(st,bag,rnd,m,w,d,floors,wall,roof,pane,chim){
  const T=OF3.T,hq=OF3.hq,W=w*.94,D=d*.95,box=(a,b,c,x,y,z,col,k)=>islBox(bag,a,b,c,x,y,z,col,m,0,k),shut=islMix(roof,'#2f3a44',.18),pick=islHash(m.elements[12]*7.13+3,m.elements[14]*3.31);
  const door=(x,z,c)=>{islAdd(bag,grArch(.24,.4,.035),grAt(m,x,0,z,0),GR_PALE,0,ISL_K.plaster);islAdd(bag,grArch(.16,.33,.05),grAt(m,x,0,z+.006,0),c||'#5a3422',0,ISL_K.wood);box(.3,.03,.12,x,.015,z+.07,'#b8ad9c',ISL_K.stone)};
  const box2=(x,y,z,ry)=>{if(!hq)return;const q=grAt(m,x,y,z,ry);islBox(bag,.17,.045,.06,0,-.15,.035,'#8a5a3a',q,0,ISL_K.wood);for(let i=0;i<4;i++)gvBall(bag,q,-.06+i*.04,-.115,.05,.024,['#e0607e','#f2c14e','#f7f1ea','#d0486a'][(i+floors)%4],ISL_K.leaf)};
  if(st==='cabin'){
    const h=.44*floors+.1,dark=islShade(wall,.76),rise=Math.min(W,D)*1.02;islBox(bag,W+.06,.12,D+.06,0,.05,0,'#8f8a86',m,0,ISL_K.stone);islBox(bag,W,h,D,0,h/2,0,wall,m,true,ISL_K.wood);
    for(let y=.13;y<h;y+=.085)box(W+.035,.05,D+.035,0,y,0,(y*100|0)%2?wall:dark,ISL_K.wood);[-1,1].forEach(a=>[-1,1].forEach(b=>box(.085,h,.085,a*W/2,h/2,b*D/2,dark,ISL_K.wood)));
    grRoof(bag,m,0,h,0,0,W+.12,D+.34,rise,roof,.14);[-1,1].forEach(s=>grGableWall(bag,m,0,h,s*(D/2-.02),0,W,rise*.94,islMix(wall,'#c98f5c',.3)));
    [-1,1].forEach(s=>{const g=new T.BoxGeometry(.035,rise*1.2,.03);g.rotateZ(s*.5);g.translate(s*W*.27,h+rise*.52,D/2+.17);islAdd(bag,g,m,'#e8dcc8',0,ISL_K.wood)});
    box(.17,rise+.3,.17,W*.27,h+rise*.46,-D*.2,'#8f8a86',ISL_K.stone);chim(W*.27,h+rise+.18,-D*.2);[-.24,.24].forEach(x=>pane(x*W*1.1,.3,D/2+.045,0));pane(0,h+rise*.34,D/2+.055,0);[-1,1].forEach(s=>pane(s*(W/2+.045),.3,0,s*Math.PI/2));
    door(0,D/2+.03);box(W*.9,.03,.26,0,.02,D/2+.14,'#7a5233',ISL_K.wood);for(let i=0;i<(hq?6:0);i++){const g=new T.CylinderGeometry(.032,.032,.16,6);g.rotateX(1.571);g.translate(-W/2-.06,.05+Math.floor(i/3)*.06,-.12+(i%3)*.07);islAdd(bag,g,m,'#a87a4c',0,ISL_K.wood)}
    grGlow(m,W*.22,.46,D/2+.18,.6,'#ffb45e');return;
  }
  if(st==='cube'){
    const fh=.46,top=(w1,d1,x,y,z,h)=>{const g=islRound(w1,h,d1,.045);g.translate(x,y+h/2,z);islAdd(bag,g,m,wall,true,ISL_K.plaster);[[0,1,w1],[0,-1,w1],[1,0,d1],[-1,0,d1]].forEach(s=>box(s[0]?.05:w1+.02,.09,s[0]?d1+.02:.05,x+s[0]*(w1/2-.01),y+h+.04,z+s[1]*(d1/2-.01),islMix(wall,'#ffffff',.22),ISL_K.plaster))};
    top(W+.06,D+.06,0,0,0,fh*floors);const h=fh*floors;if(hq)for(let i=0;i<5;i++)box(.035,.035,.1,-W/2+(i+.5)*W/5,h-.09,D/2+.06,'#7a5233',ISL_K.wood);
    const r=pick;if(r<.4){top(W*.56,D*.6,-W*.2,h,-D*.16,.36);pane(-W*.2,h+.2,D*.14+.02,0)}else if(r<.75)gvDome(bag,GR.panes,m,W*.12,h+.02,-D*.08,Math.min(W,D)*.34,.1,{col:roof});else{gvSquare(bag,GR.panes,m,-W*.24,h,-D*.2,.2,.42,{top:'flat',bell:0});}
    for(let i=0;i<(hq?5:0);i++)box(.16,.085*(i+1),.1,W/2+.1,.0425*(i+1),D/2-.1-i*.1,islMix(wall,'#ffffff',.15),ISL_K.plaster);
    for(let f=0;f<floors;f++)[-1,1].forEach(s=>{pane(s*W*.28,.27+f*fh,D/2+.05,0);pane(s*(W/2+.05),.27+f*fh,-D*.1,s*Math.PI/2)});door(0,D/2+.035,islMix(roof,'#2f6f86',.55));
    const g=new T.BoxGeometry(W*.42,.015,.24);g.rotateX(.4);g.translate(0,.48,D/2+.13);islAdd(bag,g,m,['#f0e4cc',roof,'#3f8f8a'][Math.floor(pick*29)%3]);return;
  }
  if(st==='venetian'){
    const fh=.46,h=fh*floors+.12,nx=Math.max(2,Math.round(W/.24));islBox(bag,W,h,D,0,h/2,0,wall,m,true,ISL_K.plaster);box(W+.05,.14,D+.05,0,.07,0,GR_PALE,ISL_K.stone);
    [-1,1].forEach(a=>[-1,1].forEach(b=>box(.07,h,.07,a*(W/2-.01),h/2,b*(D/2-.01),GR_PALE,ISL_K.plaster)));for(let f=1;f<=floors;f++)box(W+.06,.04,D+.06,0,f*fh+.06,0,GR_PALE,ISL_K.plaster);box(W+.16,.06,D+.16,0,h,0,GR_PALE,ISL_K.plaster);
    const g=islHip(W+.2,D+.2,.36);g.translate(0,h+.03,0);islAdd(bag,g,m,roof,0,ISL_K.tile);
    if(pick<.3){box(.3,.02,.26,0,h+.42,0,'#8a6442',ISL_K.wood);[-.13,.13].forEach(x=>[-.1,.1].forEach(z=>box(.02,.24,.02,x,h+.32,z,'#8a6442',ISL_K.wood)));box(.3,.02,.02,0,h+.52,.12,'#8a6442')}
    else{gvCyl(bag,m,W*.25,h+.1,D*.1,.045,.04,.3,'#c9a487',3,8);gvCyl(bag,m,W*.25,h+.36,D*.1,.075,.04,.1,'#c9a487',3,8);chim(W*.25,h+.5,D*.1)}
    for(let f=0;f<floors;f++){for(let k=0;k<nx;k++){const x=-W/2+(k+.5)*W/nx;if(f||Math.abs(x)>.14){pane(x,.27+f*fh,D/2+.04,0,1.15);if(!hq)continue;if(f)islBox(bag,.035,.27,.02,x-.1,.27+f*fh,D/2+.02,shut,m)}}[-1,1].forEach(s=>pane(s*(W/2+.04),.27+f*fh,0,s*Math.PI/2,1.15))}
    if(floors>1){box(.36,.03,.14,0,fh+.1,D/2+.07,GR_PALE,ISL_K.stone);box(.36,.02,.015,0,fh+.24,D/2+.135,GR_PALE);for(let i=0;i<5;i++)box(.016,.13,.016,-.16+i*.08,fh+.17,D/2+.135,GR_PALE)}
    door(0,D/2+.03,'#4a3a34');return;
  }
  // cottages: plaster over a stone foot, a flared tiled roof, shutters, a dormer, flowers under the windows
  const fh=.48,h=floors*fh+.1,rise=Math.min(W,D)*1.02;
  islBox(bag,W,h,D,0,h/2,0,wall,m,true,ISL_K.plaster);box(W+.06,.16,D+.06,0,.08,0,'#b9ab98',ISL_K.stone);box(W+.05,.04,D+.05,0,h-.02,0,GR_PALE,ISL_K.plaster);
  grRoof(bag,m,0,h,0,0,W+.06,D+.26,rise,roof,.11);[-1,1].forEach(s=>grGableWall(bag,m,0,h,s*(D/2-.02),0,W,rise*.95,wall));
  if(floors>1||pick<.5)[-1,1].forEach(s=>{const q=grAt(m,s*W*.27,h+rise*.12,0,s*Math.PI/2);islBox(bag,.26,.28,.24,0,.14,.02,wall,q,0,ISL_K.plaster);grRoof(bag,q,0,.28,.04,0,.28,.32,.24,roof,.05);grWindow(bag,GR.panes,q,0,.05,.15,0,.11,.2)});
  box(.13,rise*.9+.1,.13,W*.24,h+rise*.45,-D*.24,'#a98672',ISL_K.stone);box(.17,.04,.17,W*.24,h+rise*.92,-D*.24,GR_PALE);chim(W*.24,h+rise*.98,-D*.24);
  for(let f=0;f<floors;f++)[-1,1].forEach(s=>{const y=.29+f*fh,x=s*W*.29;pane(x,y,D/2+.05,0,1.1);pane(x,y,-D/2-.05,Math.PI,1.1);pane(s*(W/2+.05),y,0,s*Math.PI/2,1.1);
    if(hq)[-1,1].forEach(k=>box(.045,.26,.02,x+k*.12,y,D/2+.035,shut,ISL_K.wood));box2(x,y,D/2+.01,0)});
  pane(0,h+rise*.3,D/2+.05,0);door(0,D/2+.03,shut);
  if(hq){const g=islGable(.36,.2,.12);g.translate(0,.46,D/2+.1);islAdd(bag,g,m,roof,0,ISL_K.tile)}
}

/* ---------------- a department's roof ----------------
   Called by grShell (24tj) for the forms Emberwick doesn't have. `c`: the bags and measures it made. */
var GV_FORM={
  // plaster and slate: one wide roof on dark eaves, a smaller one standing on it; your agent's has a tower
  slate(c){const n=c.lead?3:2;let w=c.LW,d=c.LD,y=0;const m=islM(0,0,0,c.turn);for(let i=0;i<n;i++){const last=i===n-1,h=.62;
      if(last){trGable(c.rb,m,0,y,0,0,w,d,.52,c.roof,c.wall,.26);[-1,1].forEach(s=>{for(const k of [-.11,.11])grWindow(c.rb,c.rp,m,k*w,y+.07,s*(d/2+.004),s>0?0:Math.PI,.14,.2)});break}
      const g=islHip(w+.72,d+.72,.5);g.translate(0,y,0);islAdd(c.rb,g,m,c.roof,0,ISL_K.tile);islBox(c.rb,w+.66,.09,d+.66,0,y,0,islMix(c.col,'#2a2220',.35),m,0,6);w*=.62;d*=.66;y+=.2;
      islBox(c.rb,w,h,d,0,y+h/2,0,c.wall,m,true,3);islBox(c.rb,w+.05,.05,d+.05,0,y+h-.05,0,TR_WOOD,m,0,6);[[0,1,w,0],[0,-1,w,Math.PI],[1,0,d,Math.PI/2],[-1,0,d,-Math.PI/2]].forEach(q=>{const k=Math.max(2,Math.round(q[2]/.42));for(let j=0;j<k;j++){const u=-q[2]/2+(j+.5)*q[2]/k;grWindow(c.rb,c.rp,m,q[0]?q[0]*(w/2+.01):u,y+.18,q[0]?u:q[1]*(d/2+.01),q[3],.16,.3)}});y+=h}},
  // a hipped roof, a lit lantern tower through the middle, dormers all round
  gallery(c){const g=islHip(c.W+.16,c.D+.16,.95);islAdd(c.rb,g,null,c.roof,0,ISL_K.tile);const big=c.lead?1.35:1;
    gvSquare(c.rb,c.rp,null,0,.3,0,.62*big,.75*big,{wall:c.wall,roof:c.roof,rise:1.5});
    [[0,1,c.D,c.W],[1,0,c.W,c.D],[-1,0,c.W,c.D]].forEach(s=>[-.27,.27].forEach(k=>{const m=islM(0,0,0,s[1]?0:s[0]*Math.PI/2).multiply(islM(k*s[3],.12,s[2]*.35,0));islBox(c.rb,.26,.3,.3,0,.15,0,c.wall,m,0,c.k);grRoof(c.rb,m,0,.3,.02,0,.28,.36,.24,c.roof,.05);grWindow(c.rb,c.rp,m,0,.05,.16,0,.12,.21)}))},
  dome(c){gvParapet(c);gvDome(c.rb,c.rp,null,0,.06,0,Math.min(c.W,c.D)*(c.lead?.4:.35),.5,{wall:c.wall,col:c.roof,lamp:1,k:c.k});
    [[-1,-1],[1,-1],[1,1],[-1,1]].forEach(k=>gvDome(c.rb,c.rp,null,k[0]*(c.W/2-.3),.06,k[1]*(c.D/2-.3),.2,.26,{wall:c.wall,col:c.roof,k:c.k}))},
  terrace(c){gvParapet(c);const w=c.W*.52,d=c.D*.56;islBox(c.rb,w,.7,d,-c.W*.18,.35,-c.D*.14,c.wall,null,true,c.k);[0,1,3].forEach(k=>[-.25,.25].forEach(u=>{const L=k?d:w,o=k?w:d;grWindow(c.rb,c.rp,islM(-c.W*.18,0,-c.D*.14,k*Math.PI/2),u*L,.16,o/2+.012,0,.15,.36)}));
    islBox(c.rb,w+.08,.07,d+.08,-c.W*.18,.72,-c.D*.14,GR_PALE,null,0,3);gvDome(c.rb,c.rp,null,-c.W*.18,.74,-c.D*.14,Math.min(w,d)*.36,.18,{wall:c.wall,col:c.roof,k:c.k});
    // a shaded roof garden beside it
    const x=c.W*.27,z=c.D*.22;for(const a of [-.34,.34])for(const b of [-.3,.3])islBox(c.rb,.04,.5,.04,x+a,.25,z+b,'#7a5233',null,0,6);for(let i=0;i<7;i++)islBox(c.rb,.78,.025,.05,x,.51,z-.33+i*.11,i%2?'#f6ead0':c.col);[-.3,0,.3].forEach((a,i)=>{gvCyl(c.rb,null,c.W*.27+a,.04,c.D*.41,.07,.05,.12,'#b5654e',3,8);gvBall(c.rb,null,c.W*.27+a,.24,c.D*.41,.09,islSet().leaves||'#7f9a4c',4)})},
  steps(c){gvParapet(c);const n=c.lead?3:2;let w=c.W*.74,d=c.D*.74,y=0;for(let i=0;i<n;i++){const h=.62;islBox(c.rb,w,h,d,0,y+h/2,0,c.wall,null,true,c.k);islBox(c.rb,w+.08,.07,d+.08,0,y+h,0,GR_PALE,null,0,3);
      [0,1,3].forEach(k=>{const L=k?d:w,o=k?w:d,m=Math.max(2,Math.round(L/.42));for(let j=0;j<m;j++)grWindow(c.rb,c.rp,islM(0,0,0,k*Math.PI/2),-L/2+(j+.5)*L/m,y+.13,o/2+.012,0,.13,.32)});y+=h;w*=.68;d*=.68}
    gvDome(c.rb,c.rp,null,0,y,0,Math.min(w,d)*.62,.26,{wall:c.wall,col:c.lead?GR_GOLD:c.roof,lamp:1,k:c.k});gvSquare(c.rb,c.rp,null,-c.W/2+.32,0,-c.D/2+.32,.38,1.5,{top:'dome',wall:c.wall,roof:c.roof,k:c.k})},
  bell(c){if(c.st==='venetian'){const g=islHip(c.W+.2,c.D+.2,.55);islAdd(c.rb,g,null,c.roof,0,ISL_K.tile)}else{gvParapet(c);gvDome(c.rb,c.rp,null,c.W*.16,.06,c.D*.08,Math.min(c.W,c.D)*.26,.3,{wall:c.wall,col:c.roof,k:c.k})}
    gvSquare(c.rb,c.rp,null,-c.W/2+.4,0,-c.D/2+.4,.62,1.7,{wall:c.wall,roof:c.roof,k:c.k,top:c.st==='cube'?'dome':'hip',rise:1.8})},
  palazzo(c){const g=islHip(c.W+.2,c.D+.2,.7);islAdd(c.rb,g,null,c.roof,0,ISL_K.tile);
    // a raised hall in the middle with a pediment, obelisks along the edge
    const m=islM(0,0,0,c.turn);islBox(c.rb,c.LW*.46,.9,c.LD*.6,0,.45,0,c.wall,m,true,c.k);islBox(c.rb,c.LW*.5,.07,c.LD*.64,0,.9,0,GR_PALE,m,0,3);grRoof(c.rb,m,0,.93,0,0,c.LW*.46,c.LD*.64,.42,c.roof,.08);[-1,1].forEach(s=>{grGableWall(c.rb,m,0,.93,s*c.LD*.3,0,c.LW*.46,.38,c.wall);[-.28,0,.28].forEach(u=>grWindow(c.rb,c.rp,m,u*c.LW*.5,.4,s*(c.LD*.3+.02),s>0?0:Math.PI,.15,.36))});
    for(let i=0;i<4;i++){const x=(i%2?1:-1)*(c.W/2-.04),z=(i>1?1:-1)*(c.D/2-.04);islBox(c.rb,.14,.16,.14,x,.08,z,GR_PALE);const o=new OF3.T.ConeGeometry(.07,.46,4);o.rotateY(.785);o.translate(x,.38,z);islAdd(c.rb,o,null,GR_PALE,0,3)}},
  // the stave hall: steep roofs, one standing on the other, with carved ends
  stave(c){let w=c.LW+.1,d=c.LD+.02,y=0;const m=islM(0,0,0,c.turn),n=c.lead?4:3;
    for(let i=0;i<n;i++){const last=i===n-1,rise=last?w*1.1:w*.42;
      if(last){grRoof(c.rb,m,0,y,0,0,w,d,rise,c.roof,.12);[-1,1].forEach(s=>{grGableWall(c.rb,m,0,y,s*(d/2-.08),0,w*.96,rise*.94,c.wall);grWindow(c.rb,c.rp,m,0,y+rise*.16,s*(d/2-.02),s>0?0:Math.PI,.17,.34);
          const g=new OF3.T.TorusGeometry(.13,.03,5,10,3.6);g.rotateZ(.4);g.rotateY(Math.PI/2);g.translate(0,y+rise+.1,s*(d/2+.06));islAdd(c.rb,g,m,'#e0b060',0,6)})}
      else{const g=islHip(w+.28,d+.28,rise*1.5);g.translate(0,y,0);islAdd(c.rb,g,m,c.roof,0,ISL_K.tile)}
      y+=rise*.62;w*=.66;d*=.7;
      if(!last){islBox(c.rb,w,.42,d,0,y+.18,0,c.wall,m,true,6);[-1,1].forEach(s=>{for(let j=0;j<3;j++)grWindow(c.rb,c.rp,m,s*(w/2+.012),y+.08,-d/2+(j+.5)*d/3,s*Math.PI/2,.13,.22);grWindow(c.rb,c.rp,m,0,y+.08,s*(d/2+.012),s>0?0:Math.PI,.13,.22)});y+=.38}}},
};
function gvParapet(c){islBox(c.rb,c.W+.04,.08,c.D+.04,0,.03,0,islMix(c.wall,'#ffffff',.18),null,0,c.k);[[0,1],[0,-1],[1,0],[-1,0]].forEach(s=>{const L=s[0]?c.D:c.W;islBox(c.rb,s[0]?.09:L+.1,.2,s[0]?L+.1:.09,s[0]*(c.W/2),.13,s[1]*(c.D/2),c.wall,null,0,c.k);
  const n=Math.round(L/.42);for(let i=0;i<=n;i++)islBox(c.rb,.13,.13,.13,s[0]?s[0]*c.W/2:-L/2+i*L/n,.27,s[0]?-L/2+i*L/n:s[1]*c.D/2,GR_PALE,null,0,3)})}
/* The walls of a department, what a style adds to them (called for every side, by grShell). */
function gvWallDress(K,wb,m,along,H,t,n,bay,wall,col,doorAt){
  const hq=OF3.hq,shut=islMix(col,'#3a3f4a',.2);
  if(K.logs)for(let y=.16;y<H-.08;y+=.105)islBox(wb,along+.03,.06,t+.045,0,y,0,(y*100|0)%2?wall:islShade(wall,.78),m,0,6);
  if(K.beams)[.72,H*.62,H-.1].forEach(y=>islBox(wb,along+.05,.05,t+.06,0,y,0,TR_WOOD,m,0,6));
  if(K.frame){islBox(wb,along+.02,H*.46,t+.03,0,H*.73,0,'#f3e4d6',m,0,3);[H*.5,H*.95].forEach(y=>islBox(wb,along+.04,.05,t+.06,0,y,0,'#5a3f36',m,0,6));for(let k=0;k<=n;k++)islBox(wb,.05,H*.46,t+.05,-along/2+k*bay,H*.73,0,'#5a3f36',m,0,6)}
  for(let k=0;k<n;k++){const x=-along/2+(k+.5)*bay;if(k===doorAt)continue;
    if(K.shut&&hq)[-1,1].forEach(s=>islBox(wb,.075,.52,.025,x+s*.185,.62,t/2+.03,shut,m,0,6));
    if((K.shut||K.arcade)&&hq){islBox(wb,.32,.07,.1,x,.25,t/2+.06,'#8a5a3a',m,0,6);for(let i=0;i<6;i++)gvBall(wb,m,x-.13+i*.052,.31,t/2+.08,.035,['#e0607e','#f2c14e','#f7f1ea'][(i+k)%3],4)}
    if(K.arcade)islBox(wb,bay*.8,.03,.12,x,H*.78,t/2+.05,GR_PALE,m,0,3)}
}

/* ---------------- what stands on the hill behind the town ----------------
   M is the hill's middle, turned so that +z looks at you and +x is to your right. */
var GV_PIECE={
  // Lantern Bay: the great light, a chapel, white terraces down to the harbour, ships at anchor
  bay(S,bag,M,P,SET,y,sh){
    const T=OF3.T,teal=SET.roof,W=SET.wall,rnd=of3Rand(91),L=M.clone().multiply(islM(2.5,0,-1.5,0));
    for(let i=0;i<7;i++){const a=1.02-i*.085,b=1.02-(i+1)*.085;gvCyl(bag,L,0,.5+i*1.05,0,b,a,1.06,i%2?teal:W,3,OF3.hq?30:14)}gvCyl(bag,L,0,0,0,1.25,1.4,.6,GR_PALE,5,24);
    for(let f=0;f<6;f++)[0,1.2,-1.2].forEach(a=>grWindow(bag,P,L,Math.sin(a)*(1-.081*(f+.6)),.95+f*1.05,Math.cos(a)*(1-.081*(f+.6)),a,.2,.44));
    gvCyl(bag,L,0,7.85,0,.78,.5,.16,GR_PALE,3,24);for(let i=0;i<14;i++){const a=i/14*6.283;gvCyl(bag,L,Math.cos(a)*.72,8,Math.sin(a)*.72,.018,.018,.28,GR_PALE,3,5)}
    gvCyl(GR.lit,L,0,8.02,0,.34,.34,.72,'#fff0b8',0,18);for(let i=0;i<8;i++){const a=i/8*6.283;gvCyl(bag,L,Math.cos(a)*.38,8.02,Math.sin(a)*.38,.022,.022,.74,GR_IRON,0,5)}
    const dm=new T.SphereGeometry(.5,24,10,0,6.284,0,1.571);dm.translate(0,8.74,0);islAdd(bag,dm,L,teal);gvBall(bag,L,0,9.34,0,.08,GR_GOLD);gvCyl(bag,L,0,9.2,0,.02,.02,.5,GR_GOLD,0,5);grGlow(L,0,8.4,0,7.5,'#ffd890',.04);grGlow(L,0,8.4,0,2.6,'#fff0c8',.04);
    if(OF3.hq||OF3.live){const g=new T.ConeGeometry(1.7,17,20,8,true);g.translate(0,-8.5,0);g.rotateZ(Math.PI/2);const cc=new Float32Array(g.attributes.position.count*3),lit=new T.Color('#ffe2a0');for(let i=0;i<cc.length/3;i++){const f=Math.pow(Math.max(0,1-Math.abs(g.attributes.position.getX(i))/17),1.5);cc.set([lit.r*f,lit.g*f,lit.b*f],i*3)}g.setAttribute('color',new T.BufferAttribute(cc,3));
      const mt=new T.MeshBasicMaterial({vertexColors:true,transparent:true,opacity:.2,blending:T.AdditiveBlending,depthWrite:false,side:T.DoubleSide});
      const b=new T.Group();[0,Math.PI].forEach(r=>{const k=new T.Mesh(g,mt);k.rotation.y=r;k.userData.keep=1;b.add(k)});const v=new T.Vector3(0,8.4,0).applyMatrix4(L);b.position.copy(v);b.userData.keep=1;S.add(b);GR.beam=b}
    // the chapel at the top of the terraces
    const C=M.clone().multiply(islM(-2.3,.9,-1.7,0));gvBlock(bag,P,C,0,-1,0,0,1.9,2.6,2.2,{rows:1,w:.26});gvDome(bag,P,C,0,1.6,0,.86,.62,{col:teal,lamp:1});gvSquare(bag,P,C,-1.35,-1,.5,.62,3.6,{roof:teal,top:'dome'});
    // the terraces
    [[0,2.75,1.2,3.0,8],[1.1,1.6,.55,2.0,6]].forEach((r,i)=>{for(let k=0;k<r[4];k++){const u=(k+.5)/r[4]-.5,x=u*(i?6.2:8.6)-(i?.9:.3),z=r[1]-Math.abs(u)*2.2;if(i&&x>1.1)continue;
      islBox(bag,1.15,r[2]+.5,1.1,x,(r[2]-.5)/2-.25,z-.1,GR_PALE,M,true,5);gvHouseAt(bag,rnd,M,x,r[2]*.5+(i?.25:-.35),z,-u*.9,.9,.8,1+Math.floor(rnd()*2.4),W,teal)}});
    for(let k=0;k<26;k++){const t=k/25,a=[-2.3,3.6,-1.7],b=[2.5,7.8,-1.5];grGlow(M,a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t-Math.sin(t*Math.PI)*1.1,a[2]+(b[2]-a[2])*t+.4,.5,k%3?'#ffc070':'#ff9a5a',.2)}
    [[-7.4,3.2,.5,1.25],[7.2,3.6,-.6,1.4],[-10.5,-.5,.2,1.1]].forEach(s=>gvShip(bag,M.clone().multiply(islM(s[0],(ISL.sea-y)/GV_BIG,s[1],s[2])),s[3]));
    [[0,9.6,-1.5],[-5.4,3.2,0],[5.4,3,0]].forEach(p=>gvFit(M,p));
  },
  // Rosewall: a palace of slim towers over terraces of roses
  rose(S,bag,M,P,SET){
    const W=SET.wall,R=SET.roof,W2=islMix(W,'#ffffff',.25),T=OF3.T,tw=(x,z,r,h,rh,o)=>grTower(bag,P,M,x,0,z,r,h,rh,Object.assign({n:OF3.hq?5:3,w:.11,wall:W2,roof:R},o));
    gvBlock(bag,P,M,0,0,-.6,0,4.4,2.5,2.4,{rows:3,w:.24,wall:W,k:5});grRoof(bag,M,0,2.5,-.6,Math.PI/2,2.4,4.4,1.7,R,.12);
    gvBlock(bag,P,M,0,0,.75,0,1.7,2.9,.8,{rows:2,w:.26,wall:W2,door:.7,k:5});grRoof(bag,M,0,2.9,.75,0,1.7,.9,1.5,R,.08);grGableWall(bag,M,0,2.9,1.13,0,1.7,1.4,W2);grRose(bag,P,M,0,3.35,1.2,0,.3,'#ffc0a0');
    tw(0,-1.1,.62,6.6,3.0,{w:.16,n:6});[-1,1].forEach(s=>{tw(s*.62,-.9,.26,7.2,1.5,{from:3.6});tw(s*1.05,1.05,.27,4,1.7);tw(s*2.25,.5,.44,4.3,2.2);tw(s*2.3,-1.8,.4,5.6,2.3);tw(s*3.35,-.7,.36,3.6,1.9);tw(s*4.35,.35,.42,2.9,1.7);tw(s*1.5,-1.9,.3,6.2,2);
      gvBlock(bag,P,M,s*3.4,0,.2,s*-.12,1.9,1.6,1.3,{rows:2,w:.18,wall:W,k:5});grRoof(bag,M,s*3.4,1.6,.2,Math.PI/2+s*-.12,1.3,1.9,1,R,.1)});
    // terraces of roses, the stair between them
    for(let k=0;k<3;k++)[-1,1].forEach(s=>{const y=-k*.62-.02,z=2.0+k*.72,w=3.1+k*.25;islBox(bag,w,.75,.62,s*(.75+w/2),y-.35,z,W2,M,true,5);islBox(bag,w+.05,.05,.7,s*(.75+w/2),y+.03,z,GR_PALE,M,0,3);
      const n=OF3.hq?13:6;for(let i=0;i<n;i++){const x=s*(.95+(i+.5)*(w-.4)/n);const g=islLump(.17,1,.5,i+k*9);g.translate(x,y+.16,z);islAdd(bag,g,M,'#5f8a50','leaf');for(let j=0;j<(OF3.hq?6:3);j++)gvBall(bag,M,x+(islHash(i,j)-.5)*.26,y+.2+islHash(j,i+k)*.14,z+.06+islHash(i+j,k)*.12,.045,['#f27a9a','#ffd0dc','#e2486e'][(i+j)%3],4)}});
    for(let k=0;k<17;k++){const h=2.4-k*.15;islBox(bag,1.35,h,.19,0,-2.45+h/2,1.55+k*.17,GR_PALE,M,0,5)}[0,1,2,3].forEach(k=>[-.72,.72].forEach(s=>grGlow(M,s,.25-k*.6,1.9+k*.7,.7)));
    // three balloons, taking the morning slowly
    [[-9,8.6,-3,1.25,'#e2708c','#fff0e0'],[8.4,10,-7,1.05,'#4a6488','#ffd8c0'],[-4.6,12.4,-12,.9,'#e9b04a','#fff4e0']].forEach(b=>GR.drift.push(gvBalloon(S,M,b)));
    [[0,9.9,-1.1],[-5,3.5,0],[5,3.5,0]].forEach(p=>gvFit(M,p));
  },
  // Blossom Vale: the old tree, lanterns in it, a round house of columns under it, mills beside it
  vale(S,bag,M,P,SET){
    const T=OF3.T,rnd=of3Rand(47),pink=SET.leaves,tips=gvGreatTree(bag,rnd,M,0,0,-.6,4.4,3.5,pink);
    tips.concat(tips.map(t=>t.clone().multiplyScalar(.6))).forEach((t,i)=>{const y=2.05+islHash(i,3)*.9;const g=new T.CylinderGeometry(.09,.07,.2,8);g.translate(t.x*.9,y,t.z*.9+.1);islAdd(GR.lit,g,M,i%2?'#ffd08a':'#ffc0a8');islBox(bag,.008,1.1,.008,t.x*.9,y+.6,t.z*.9+.1,'#6a4a3c',M);grGlow(M,t.x*.9,y,t.z*.9+.1,.9)});
    const Q=M.clone().multiply(islM(2.35,0,1.7,0));gvCyl(bag,Q,0,-.3,0,1.0,1.12,.42,GR_PALE,5,28);for(let i=0;i<8;i++){const a=i/8*6.283;gvCyl(bag,Q,Math.cos(a)*.78,.1,Math.sin(a)*.78,.06,.075,1.1,GR_PALE,3,12)}gvCyl(bag,Q,0,1.2,0,.94,.94,.13,GR_PALE,3,28);grSpire(bag,Q,0,1.3,0,.84,1.05,SET.roof);grGlow(Q,0,.8,0,1.8);
    gvMill(S,bag,P,M.clone().multiply(islM(-4.2,-.55,.8,.25)),1.25,SET);gvMill(S,bag,P,M.clone().multiply(islM(4.75,-.7,-1.6,-.3)),1.0,SET);
    // the orchard, in rows down the hill
    for(let r=0;r<3;r++)for(let i=0;i<9;i++){const a=.35+i*.305,R=3.9+r*.85,x=Math.cos(a)*R,z=Math.sin(a)*R;if(Math.abs(x)<.8||Math.hypot(x-2.35,z-1.7)<1.4)continue;const v=new T.Vector3(x,0,z).applyMatrix4(M),h=ISL.height(v.x,v.z);if(h<.1)continue;islTree(bag,'round',rnd,v.x,h,v.z,1.05+rnd()*.3)}
    for(let k=0;k<16;k++){const v=new T.Vector3(0,0,2.1+k*.24).applyMatrix4(M);islBox(bag,.95,.14,.26,0,(ISL.height(v.x,v.z)+.02-M.elements[13])/GV_BIG,2.1+k*.24,GR_PALE,M,0,5)}
    [[0,8.2,-.6],[-5.2,4,0],[5.2,3.6,0]].forEach(p=>gvFit(M,p));
  },
  // Sunstone Wells: a stepped citadel of clay with a gold dome, water falling through it, palms
  sands(S,bag,M,P,SET){
    const T=OF3.T,rnd=of3Rand(63),W=SET.wall,W2=islMix(W,'#ffffff',.18),R=SET.roof;
    [[0,-.6,8.4,1.7,5.2,0],[0,-1.0,6.0,1.6,3.8,1.7],[0,-1.3,3.7,1.5,2.7,3.3]].forEach((b,i)=>{gvBlock(bag,P,M,b[0],b[5],b[1],0,b[2],b[3],b[4],{rows:i?1:1,w:i?.26:.3,bay:.66,wall:i%2?W2:W,k:3,door:i?0:.9});
      const n=Math.round(b[2]/.5);for(let k=0;k<n;k++){const x=-b[2]/2+(k+.5)*b[2]/n;const g=new T.ConeGeometry(.17,.34,4);g.rotateY(.785);g.translate(x,b[5]+b[3]+.17,b[1]+b[4]/2);islAdd(bag,g,M,W2,0,3)}});
    gvDome(bag,P,M,0,4.8,-1.3,1.12,.7,{col:GR_GOLD,lamp:1,tall:1.12,rib:'#fff0b8'});[-1,1].forEach(s=>{gvDome(bag,P,M,s*2.35,3.3,-.6,.55,.36,{col:R});gvDome(bag,P,M,s*3.5,1.7,.9,.6,.4,{col:'#2f9a92'});gvDome(bag,P,M,s*1.5,4.8,-.7,.3,.2,{col:R})});
    gvSquare(bag,P,M,-4.7,-.2,-.6,.86,5.4,{top:'dome',roof:GR_GOLD,wall:W2});gvSquare(bag,P,M,4.7,-.2,-1.7,.74,4.3,{top:'dome',roof:R,wall:W2});gvSquare(bag,P,M,3.1,1.6,-1.9,.6,2.2,{top:'flat',bell:0,wall:W});
    // the water: from terrace to terrace into the pool
    [[0,3.3,.36,1.65],[0,1.7,.94,1.7]].forEach(f=>{for(let k=0;k<9;k++){const g=new T.BoxGeometry(.062,f[3],.04+.03*islHash(k,5));g.translate(f[0]-.24+k*.06,f[1]-f[3]/2+.05,f[2]+1.06);islAdd(bag,g,M,['#e8fbf8','#9fdcd8','#c8f0ec','#7fcac8'][Math.floor(islHash(k,f[3]*9)*4)])}});[[1.35,1.72,1.3,.55],[3.0,.06,2.2,1.05]].forEach(p=>{islBox(bag,p[2]+.2,.16,p[3]+.2,0,p[1],p[0],GR_PALE,M,0,5);islBox(GR.lit,p[2],.04,p[3],0,p[1]+.08,p[0],'#58c4bc',M)});
    [[-1.7,3.1],[1.7,3.1],[-2.6,3.6],[2.7,3.7],[-3.7,2.9],[3.9,2.8],[-4.9,1.7],[5.0,1.2]].forEach(p=>{const v=new T.Vector3(p[0],0,p[1]).applyMatrix4(M);gvPalm(bag,rnd,v.x,ISL.height(v.x,v.z)-.02,v.z,1.5+rnd()*.5)});
    // red rocks standing out of the sand on both sides
    [[-9.5,-4,2.6,4.6],[-12.4,-6,2,3.4],[10.2,-5,2.8,5.2],[13.4,-3,1.8,3]].forEach((r,i)=>{const g=new T.SphereGeometry(r[2],OF3.hq?26:12,OF3.hq?16:8),p=g.attributes.position;g.scale(1,r[3]/r[2]*.86,1);for(let k=0;k<p.count;k++){const yy=p.getY(k)/r[3],n=(1.12-.2*Math.round((yy+1)*2.5)/2.5)*(.72+islNoise(p.getX(k)*1.1+i*9,p.getZ(k)*1.1+yy*2)*.62)*(yy>0?1+yy*.5:1);p.setX(k,p.getX(k)*n);p.setZ(k,p.getZ(k)*n)}g.computeVertexNormals();g.translate(r[0],r[3]*.2-1,r[1]);islAdd(bag,g,M,i%2?'#b8683c':'#c47848',0,ISL_K.ground)});
    [[0,7.4,-1.3],[-5.4,5.6,0],[5.4,4.6,0]].forEach(p=>gvFit(M,p));
  },
  // Frostlight: a stave hall as high as the firs, longhouses, and the tree everybody helped to light
  frost(S,bag,M,P,SET){
    const T=OF3.T,rnd=of3Rand(29),W=SET.wall,R=SET.roof,H=M.clone().multiply(islM(-.9,0,-.9,0));
    islBox(bag,4.6,.5,4.2,0,-.1,0,'#8f8a92',H,0,5);let w=3.9,d=3.6,y=.15;
    for(let i=0;i<4;i++){const h=i?.75:1.25;islBox(bag,w,h,d,0,y+h/2,0,W,H,true,6);for(let k=.1;k<h;k+=.12)islBox(bag,w+.04,.06,d+.04,0,y+k,0,(k*100|0)%2?W:islShade(W,.8),H,0,6);
      const n=Math.max(2,Math.round(w/.62));for(let k=0;k<n;k++){const u=-w/2+(k+.5)*w/n;if(i||Math.abs(u)>.4)grWindow(bag,P,H,u,y+.18,w?d/2+.03:0,0,.24,h*.62);[-1,1].forEach(s=>grWindow(bag,P,H,s*(w/2+.03),y+.18,u*d/w,s*Math.PI/2,.24,h*.62))}
      y+=h;if(i<3){const g=islHip(w+.8,d+.8,w*.62);g.translate(0,y-.02,0);islAdd(bag,g,H,R,0,2);y+=w*.62*.32;w*=.66;d*=.66}else{const q=w*1.7;grRoof(bag,H,0,y,0,0,w+.1,d+.3,q,R,.16);[-1,1].forEach(s=>{grGableWall(bag,H,0,y,s*(d/2-.02),0,w,q*.94,W);const g=new T.TorusGeometry(.2,.045,6,12,3.7);g.rotateZ(.4);g.rotateY(Math.PI/2);g.translate(0,y+q+.16,s*(d/2+.15));islAdd(bag,g,H,'#e0b060',0,6)});grSpire(bag,H,0,y+q*.72,0,.2,1.9,R);y+=q}}
    // its porch
    grRoof(bag,H,0,1.35,2.25,0,1.3,1.1,1.15,R,.12);[-1,1].forEach(s=>gvCyl(bag,H,s*.55,.1,2.65,.07,.08,1.3,'#7a4a2c',6,8));islAdd(bag,grArch(.7,1.1,.05),H.clone().multiply(islM(0,.15,1.84,0)),'#5a3422',0,6);[-.55,.55].forEach(s=>grGlow(H,s,1.15,2.8,1.2));
    // longhouses, their chimneys, and the way up
    [[-4.4,1.0,.45,2.3],[-3.9,-2.4,-.3,2],[4.6,-1.7,-.5,2.4]].forEach(b=>{const q=M.clone().multiply(islM(b[0],-.25,b[1],b[2]));gvHouseAt(bag,rnd,q,0,0,0,0,1.5,b[3],2,W,R)});
    const X=new T.Vector3(3.15,0,1.35).applyMatrix4(M);gvFirBig(bag,rnd,X.x,X.y-.1,X.z,3.6);for(let j=0;j<(OF3.hq?170:70);j++){const t=j/(OF3.hq?170:70),a=j*2.4,q=(.42-.37*t)*3.6;grGlow(null,X.x+Math.cos(a)*q,X.y+(.3+t*1.12)*3.6,X.z+Math.sin(a)*q,.3,['#ffd27a','#ff6a5a','#9fe8d8','#fff0c8'][j%4],.5)}
    grGlow(null,X.x,X.y+5.35,X.z,3.4,'#ffe08a',.1);gvBall(GR.lit,null,X.x,X.y+5.35,X.z,.15,'#fff0b0');grPool(X.x,2.1,X.z,5,1);
    for(let k=0;k<12;k++)[-.8,.8].forEach(s=>{const v=new T.Vector3(s-.4,0,2.6+k*.32).applyMatrix4(M),h=ISL.height(v.x,v.z);if(k%3===0){grGlow(null,v.x,h+.42,v.z,.85);gvCyl(bag,null,v.x,h,v.z,.02,.025,.4,'#4a3226',6,5)}});
    [[-.9,8.8,-.9],[-5.4,3,0],[5.2,4.4,0]].forEach(p=>gvFit(M,p));
  },
  // Copper Reach: a great copper dome behind its columns, the bell tower, arcades along the water
  copper(S,bag,M,P,SET){
    const T=OF3.T,W=SET.wall,W2=islMix(W,'#ffffff',.28),R=SET.roof;
    gvBlock(bag,P,M,0,0,-1.1,0,4.3,2.3,3.7,{rows:2,w:.26,bay:.7,wall:W});gvDome(bag,P,M,0,2.3,-1.3,1.62,1.15,{col:R,lamp:1,tall:1.12,n:16,wall:W2});[[-1.75,.35],[1.75,.35],[-1.75,-2.6],[1.75,-2.6]].forEach(p=>gvDome(bag,P,M,p[0],2.3,p[1],.5,.55,{col:R,wall:W2,lamp:1}));
    // the front: steps, six columns, a pediment
    for(let k=0;k<5;k++)islBox(bag,3.3+k*.24,.1,.9+k*.3,0,-.03-k*.1,1.5+k*.05,GR_PALE,M,0,5);gvColumns(bag,M,0,.02,1.7,0,6,.52,1.75);islBox(bag,3.2,.1,1.05,0,1.9,1.35,GR_PALE,M);grRoof(bag,M,0,1.94,1.35,0,3.1,1.05,.72,R,.05);grGableWall(bag,M,0,1.94,1.82,0,3.0,.66,W2);islAdd(bag,grArch(.8,1.4,.05),M.clone().multiply(islM(0,.02,.78,0)),'#4a3226',0,6);[-1.3,-.26,.26,1.3].forEach(x=>grGlow(M,x,1.2,1.5,1));
    // the bell tower, over everything
    gvSquare(bag,P,M,3.7,-.1,.2,1.0,6.1,{wall:'#c98a68',roof:R,rise:2.1});
    // arcades on both sides, a small dome at each end
    [[-3.75,.75,.3,2.9],[3.5,-2.3,-.2,2.4]].forEach(b=>{const q=M.clone().multiply(islM(b[0],-.05,b[1],b[2]));gvBlock(bag,P,q,0,.95,-.2,0,b[3],.95,1.3,{rows:1,w:.2,wall:W});islBox(bag,b[3],.95,.75,0,.48,-.45,islShade(W,.8),q,0,3);gvColumns(bag,q,0,0,.35,0,6,b[3]/6,.86);const g=islHip(b[3]+.2,1.5,.55);g.translate(0,1.92,-.2);islAdd(bag,g,q,R,0,2);for(let i=0;i<5;i++)grGlow(q,-b[3]/2+(i+.5)*b[3]/5,.55,.1,.75)});
    gvDome(bag,P,M,-5.3,-.1,.2,.62,1.5,{col:R,wall:W2,lamp:1});
    [[-6.6,3.4,.9],[6.6,2.8,-.7]].forEach(s=>gvShip(bag,M.clone().multiply(islM(s[0],(ISL.sea-M.elements[13])/GV_BIG,s[1],s[2])),1.05));
    [[0,7.2,-1.3],[3.7,8.8,.2],[-5.6,3,0],[5.4,3,0]].forEach(p=>gvFit(M,p));
  },
};
function gvFit(M,p){const v=new OF3.T.Vector3(p[0],p[1],p[2]).applyMatrix4(M);ISL.fitPts.push([v.x,v.y,v.z])}
function gvFirBig(bag,rnd,x,y,z,s){grFir(bag,rnd,x,y,z,s)}
/* A house that isn't anybody's: its windows are always lit, and it has no chimney that says who works. */
function gvHouseAt(bag,rnd,M,x,y,z,ry,w,d,floors,wall,roof){
  const m=M.clone().multiply(islM(x,y,z,ry)),st=islSet().house,T=OF3.T,pane=(px,py,pz,face,big)=>grWindow(bag,GR.panes,m,px,py-.13,pz-(face===0?.035:0),face,.12,.23*(big||1));
  if(st==='gothic'||st==='timber')grHouse(bag,null,rnd,m,w,d,floors,wall,roof,pane,()=>{});else gvHouse(st,bag,rnd,m,w,d,floors,wall,roof,pane,()=>{});
}
function gvMill(S,bag,P,M,k,SET){
  const T=OF3.T;gvCyl(bag,M,0,0,0,.62*k,.92*k,2.7*k,SET.wall,3,OF3.hq?22:12,true);gvCyl(bag,M,0,.95*k,0,1.2*k,1.1*k,.08*k,'#8a6442',6,22);for(let i=0;i<14;i++){const a=i/14*6.283;gvCyl(bag,M,Math.cos(a)*1.14*k,1.0*k,Math.sin(a)*1.14*k,.018,.018,.26*k,'#8a6442',6,5)}
  [.3,1.25,1.95].forEach((y,i)=>[0,1.3,-1.3].forEach(a=>{const r=(.92-.3*y/2.7)*k;grWindow(bag,P,M,Math.sin(a)*r,y*k,Math.cos(a)*r,a,.17*k,.36*k)}));grSpire(bag,M,0,2.7*k,0,.62*k,.95*k,SET.roof);
  const b=islBag();for(let i=0;i<4;i++){const a=i*Math.PI/2+.4,arm=new T.BoxGeometry(.06,1.95*k,.05);arm.translate(0,1*k,0);arm.rotateZ(a);islAdd(b,arm,null,'#6b4a34',0,6);const s=new T.BoxGeometry(.4*k,1.5*k,.02);s.translate(.2*k,1.15*k,0);s.rotateZ(a);islAdd(b,s,null,'#fff6e6');for(let j=0;j<4;j++){const r=new T.BoxGeometry(.42*k,.03,.04);r.translate(.2*k,(.5+j*.42)*k,0);r.rotateZ(a);islAdd(b,r,null,'#8a6442',0,6)}}
  const hub=new T.SphereGeometry(.13*k,10,8);islAdd(b,hub,null,GR_GOLD);const g=islMesh(b,of3Mat('isl-land',{vertexColors:true,roughness:.8})),o=new T.Group();g.userData.keep=1;o.userData.keep=1;o.add(g);M.clone().multiply(islM(0,2.75*k,.86*k,0)).decompose(o.position,o.quaternion,o.scale);S.add(o);GR.turn.push(g);
}
function gvBalloon(S,M,b){
  const T=OF3.T,bag=islBag(),n=16,r=b[3];for(let i=0;i<n;i++){const g=new T.SphereGeometry(r,3,16,i/n*6.2832,6.2832/n),p=g.attributes.position;for(let k=0;k<p.count;k++){const y=p.getY(k);if(y<0){const q=1-.5*Math.pow(-y/r,2);p.setX(k,p.getX(k)*q);p.setZ(k,p.getZ(k)*q);p.setY(k,y*1.25)}}g.computeVertexNormals();islAdd(bag,g,null,i%2?b[4]:b[5])}
  islBox(bag,.34*r,.26*r,.34*r,0,-1.95*r,0,'#8a6442',null,0,6);[-1,1].forEach(a=>[-1,1].forEach(c=>{const g=new T.CylinderGeometry(.008,.008,.75*r,4);g.translate(a*.15*r,-1.5*r,c*.15*r);islAdd(bag,g,null,'#6b4a34')}));
  const m=islMesh(bag,of3Mat('isl-land',{vertexColors:true,roughness:.8})),v=new T.Vector3(b[0],b[1],b[2]).applyMatrix4(M);m.position.copy(v);m.userData={keep:1,y:v.y,x:v.x};S.add(m);return m;
}
/* A ship at anchor: hull, two masts, sails half taken in, a lantern at each end. */
function gvShip(bag,m,k){
  const T=OF3.T,s=new T.Shape();s.moveTo(-1.5*k,.5*k);s.quadraticCurveTo(-1.2*k,-.12*k,-.7*k,-.14*k);s.lineTo(.8*k,-.14*k);s.quadraticCurveTo(1.4*k,0,1.8*k,.62*k);s.quadraticCurveTo(.4*k,.3*k,-1.5*k,.5*k);
  const g=new T.ExtrudeGeometry(s,{depth:.5*k,bevelEnabled:true,bevelSize:.08*k,bevelThickness:.1*k,bevelSegments:2,curveSegments:6});g.translate(0,0,-.25*k);islAdd(bag,g,m,'#6a4632',0,6);islBox(bag,.6*k,.3*k,.52*k,-1.1*k,.56*k,0,'#8a5a3a',m,0,6);
  [[-.45,2.5],[.55,2.8]].forEach(a=>{gvCyl(bag,m,a[0]*k,.2*k,0,.025*k,.04*k,a[1]*k,'#5a3f2c',6,6);[.45,.72].forEach((f,i)=>{const y=(.2+a[1]*f)*k,w=(1.0-i*.25)*k;islBox(bag,.03*k,.03*k,w,a[0]*k,y+.32*k,0,'#5a3f2c',m,0,6);const q=new T.CylinderGeometry(.42*k,.42*k,w*.94,8,1,true,.25,1.1);q.rotateX(Math.PI/2);q.translate((a[0]-.3)*k,y+.02*k,0);islAdd(bag,q,m,'#fff1da')})});
  const b=new T.CylinderGeometry(.014*k,.025*k,1*k,5);b.rotateZ(-1.15);b.translate(2.15*k,.78*k,0);islAdd(bag,b,m,'#5a3f2c',0,6);[[-1.4,.95],[1.7,.8]].forEach(p=>grGlow(m,p[0]*k,p[1]*k,.1,1.1));
}

/* ---------------- things that move by themselves in a view ---------------- */
function gvTick(now){
  if(!GR.view)return;const t=now/1000;
  if(GR.beam){GR.beam.rotation.y=t*.22;GR.beam.children[0].material.opacity=.24*(1-Math.pow(Math.cos(t*.22+Math.PI/4),4))}       // seen end on it is only a disc
  GR.turn.forEach((g,i)=>{g.rotation.z=-t*(.42-.1*i)});
  GR.drift.forEach((b,i)=>{b.position.y=b.userData.y+Math.sin(t*.18+i*2)*.5;b.position.x=b.userData.x+Math.sin(t*.05+i)*1.6;b.rotation.y=t*.04+i});
}
/* Petals on the air: one set of points, only where the view asks. */
function gvPetals(S,P){
  if(!P.petals||!OF3.hq&&!OF3.live)return;const T=OF3.T,n=OF3.hq?420:140,p=new Float32Array(n*3),c=new Float32Array(n*3),q=P.petals.map(h=>new T.Color(h));
  for(let i=0;i<n;i++){p.set([(islHash(i,71)-.5)*46,islHash(i,73)*14,(islHash(i,79)-.5)*46],i*3);const k=q[i%q.length];c.set([k.r,k.g,k.b],i*3)}
  const g=new T.BufferGeometry();g.setAttribute('position',new T.BufferAttribute(p,3));g.setAttribute('col',new T.BufferAttribute(c,3));
  const m=new T.Points(g,new T.ShaderMaterial({transparent:true,depthWrite:false,uniforms:{uT:ISL_FX.u.uT},vertexShader:'attribute vec3 col;uniform float uT;varying vec3 c;varying float r;void main(){vec3 p=position;float s=fract(position.x*7.3+position.z*3.1);p.y=mod(p.y-uT*(.22+s*.25),14.);p.x+=sin(uT*.5+s*20.)*.8+mod(uT*.35,46.);p.x=mod(p.x+23.,46.)-23.;p.z+=cos(uT*.4+s*31.)*.7;c=col;r=uT*(1.+s)+s*9.;vec4 v=modelViewMatrix*vec4(p,1.);gl_Position=projectionMatrix*v;gl_PointSize=clamp(120./-v.z,2.,9.);}',
    fragmentShader:'varying vec3 c;varying float r;void main(){vec2 d=gl_PointCoord-.5;float s=sin(r),k=cos(r);d=vec2(d.x*k-d.y*s,(d.x*s+d.y*k)*1.9);if(dot(d,d)>.22)discard;gl_FragColor=vec4(c,.92);\n#include <colorspace_fragment>\n}'}));
  m.frustumCulled=false;m.userData.keep=1;S.add(m);
}
/* The far side of a lagoon: a low city, its domes and towers against the evening. */
function gvCity(S,hh){
  const T=OF3.T,b=islBag(),n=OF3.hq?150:70,cols=['#d8b48c','#c99a78','#e6cfae','#b98468'];
  for(let i=0;i<n;i++){const a=Math.PI*1.25+(islHash(i,101)-.5)*2.5,r=41+islHash(i,103)*9,x=Math.cos(a)*r,z=Math.sin(a)*r,y=Math.max(ISL.sea,hh(x,z))-.3,m=islM(x,y,z,-a+Math.PI/2),w=1.1+islHash(i,107)*1.5,h=1+islHash(i,109)*1.6,k=islHash(i,113);
    islBox(b,w,h+.6,1.2,0,h/2,0,cols[i%4],m,true,3);const g=islHip(w+.2,1.4,.4);g.translate(0,h+.3,0);islAdd(b,g,m,k<.5?'#6fa292':'#a8694c');
    if(k>.93){islBox(b,.6,5.2,.6,0,2.6,0,'#c98a68',m,0,3);const s=islHip(.7,.7,1.5);s.translate(0,5.2,0);islAdd(b,s,m,'#6fa292')}else if(k<.07){const d=new T.SphereGeometry(1.1,14,8,0,6.284,0,1.571);d.translate(0,h+.7,0);islAdd(b,d,m,'#6fa292');gvCyl(b,m,0,h-.1,0,1.05,1.05,.9,'#e6cfae',3,14)}
    if(i%2)grGlow(m,0,h*.5,.7,1.1,'#ffb464',.15)}
  const m=islMesh(b,new T.MeshStandardMaterial({vertexColors:true,roughness:1}));m.userData.keep=1;S.add(m);
}
