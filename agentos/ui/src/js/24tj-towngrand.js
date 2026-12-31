/* ================= The grand town: a castle school on a lake, on a winter evening =================
   Asked for after the first towns as "it needs to look good like the one you built … this is just
   still the same". The older settings are small houses on a flat plan, looked at from above. This is
   the setting `citadel` (ISL_SETS, office.py SETTINGS) and what makes it a place:

   - **You stand in front of it.** A real perspective camera, low over the lake while the whole town is
     in the picture, rising to the Office's usual view as you go into a room (grDir, grFrame, grFit).
     Playing and editing keep the usual view, so a tap still lands where it looks like it does.
   - **Stone, spires and lit windows.** One small kit (grTower, grHall, grWindow) builds the rooms, the
     houses, the walls, the bridge and the old castle behind. Every department has its own building
     (GR_FORMS), with its colour on the banners and in the roof.
   - **A sky, a lake and mountains.** A sky dome by the hour (stars, moon, northern lights), fog that
     the far shore stands in, water that carries the lamps.
   - **Its own evening.** Nobody picked an hour, so it is a snowy dusk here; the clock says it isn't the
     real time, and the person's own hour or weather wins (islHour, islWeather).

   What means something still does: a building opens because somebody in it works, a district's
   windows light while its people are at work by day, the train runs because work was handed over. The
   castle on the crag, the lanterns, the bridge and the far shore are scenery.

   Cost: walls and roofs join the town's one mesh; every lamp is one set of points; windows are
   instanced. Drawn in software or on a small screen (OF3.hq false) the snow is in the colours, there
   are fewer firs and no light on the ground. GUI and SUI: this. TUI: `bento office setting citadel`. */
var GR_NEAR=33;                                // how far out the eye may stand where there are hills
var GR={view:null,arch:'point',turn:[],drift:[],beam:null,glow:[],pools:[],panes:[],sky:null,pts:null,win:null,pool:null,tex:{},fog:null};
var GR_FOV=44,GR_LOW=.45,GR_SKY=.3;             // how wide the picture is, and how low you stand (OF3_DIR's middle number)
var GR_PALE='#e3cabd',GR_GOLD='#e9b04a',GR_IRON='#2b2533';
/* The hour here: dusk is rose over violet, night never goes black (same columns as ISL_KEYS). */
var GR_KEYS=[[0,'#0f1440','#3b3270','#b9bcff',1.2,1.0,1],[5,'#1b2050','#a06a86','#d8b8e8',1.2,1.0,.8],
  [7.5,'#6f86d0','#ffd2bc','#ffe0c8',1.9,.95,.12],[12,'#5f95dc','#dbe8f8','#fff3e0',2.4,1.1,0],
  [16,'#6d7cc4','#ffcaa6','#ffcf9a',2.1,.95,.12],[18.4,'#2b2768','#e2908a','#ffc6bc',1.5,.8,.78],
  [20,'#0f1240','#8a4f86','#c3b8ff',1.2,.6,.96],[24,'#0f1440','#3b3270','#b9bcff',1.2,1.0,1]];
function grOn(){return !!(OF3.island&&ISL.SET&&ISL.SET.grand)}
/* The hour and weather the place has of its own, when nobody chose one. */
function grOwn(k){
  if(!OF3.island||!OFFICE.view||typeof islSetName!=='function')return undefined;
  const S=islSetOf((OFFICE.view.office||{}).island);return S&&S.own?S.own[k]:undefined;
}

/* ---------------- the camera ---------------- */
function grDir(h){
  if(!grOn()||(typeof TG==='object'&&TG&&TG.on)){GR.low=0;return OF3_DIR}
  const full=OF3.fit?OF3.fit.h:10,x=h===undefined?(OF3.view?OF3.view.h:full):h,k=GR.fitting?1:islSmooth(full*.36,full*.86,x);
  GR.low=k;
  return [1,OF3_DIR[1]+((GR.view&&GR.view.low||GR_LOW)-OF3_DIR[1])*k,1];
}
function grFrame(t,h,asp,b){
  const T=OF3.T,lens=GR.view&&GR.view.fov||GR_FOV;let D=h/Math.tan(lens*Math.PI/360),fov=lens;
  // from the side and the back the hills stand where the eye would be, so it comes in front of them and sees wider
  const s=typeof tuSide==='function'?tuSide():0,close=GR.view&&GR.view.near||GR_NEAR;if(s&&D>close){D+=(close-D)*s;fov=2*Math.atan(h/D)*180/Math.PI}
  if(!OF3.cam||!OF3.cam.isPerspectiveCamera)OF3.cam=new T.PerspectiveCamera(GR_FOV,asp,.5,900);
  const c=OF3.cam;c.fov=fov;c.aspect=asp;c.near=Math.max(.4,D*.05);c.far=D+600;
  c.position.copy(t).addScaledVector(b.d,D);if(s&&GR.farH)c.position.y=Math.max(c.position.y,GR.farH(c.position.x,c.position.z)+2.2);c.lookAt(t);
  // the picture's window is moved up, not tilted: walls stay upright and there is a sky over them
  if(GR.low>.001)c.setViewOffset(OF3.cw,OF3.ch,0,-OF3.ch/2*(GR.view&&GR.view.sky||GR_SKY)*GR.low,OF3.cw,OF3.ch);else if(c.view)c.clearViewOffset();
  if(GR.pts)GR.pts.uS.value=OF3.ch*OF3.r.getPixelRatio()/(2*Math.tan(fov*Math.PI/360));
  if(GR.sky)GR.sky.position.copy(c.position);
  // the far shore stays in the mist however far back a tall phone has to stand
  if(OF3.scene&&OF3.scene.fog){OF3.scene.fog.density=trOn()?0:.0098*(GR.view?GR.view.fog:1)*Math.min(1,30/D);if(GR.fog)GR.fog.uFogD.value=OF3.scene.fog.density}
}
/* Everything in the picture, found by looking: what is near is larger, so it is tried and corrected. */
function grFit(pts,pad){
  const T=OF3.T,cw=Math.max(1,OF3.cw),ch=Math.max(1,OF3.ch),was=OF3.view,p=new T.Vector3(),q=1/Math.SQRT2;
  // the bar and what waits sit over the sky at the side: they don't push a whole town aside, a sheet does
  const slim=cw<=640,side=typeof TW==='object'&&TW&&TW.el?pad.r:Math.min(pad.r,cw*.05);
  const L=-1+2*(pad.l+cw*.012)/cw,R=1-2*(side+cw*.012)/cw,U=1-2*((slim?Math.min(pad.t,ch*.3):pad.t)+ch*.07)/ch,B=-1+2*(pad.b+6)/ch;
  // u goes right along the picture, w goes away from you, s is the size
  const at=v=>({x:(v[0]-v[1])*q,z:(-v[0]-v[1])*q,h:Math.exp(v[2])});
  const miss=v=>{of3Frame(at(v));let x0=1e9,x1=-1e9,y0=1e9,y1=-1e9;
    pts.forEach(o=>{p.set(o[0],o[1],o[2]).project(OF3.cam);x0=Math.min(x0,p.x);x1=Math.max(x1,p.x);y0=Math.min(y0,p.y);y1=Math.max(y1,p.y)});
    return [(x0+x1-L-R)/2,(y0+y1-U-B)/2,Math.log(Math.max((x1-x0)/Math.max(.3,R-L)/(slim?1.18:1),(y1-y0)/Math.max(.3,U-B)))]};
  let v=[0,4,Math.log(20)];GR.fitting=1;
  try{for(let i=0;i<16;i++){
    const m=miss(v);if(Math.max(...m.map(Math.abs))<.002)break;
    const e=[.05,.05,.01],J=e.map((d,k)=>{const n=v.slice();n[k]+=d;return miss(n).map((x,j)=>(x-m[j])/d)});
    const det=(a,b,c)=>a[0]*(b[1]*c[2]-b[2]*c[1])-b[0]*(a[1]*c[2]-a[2]*c[1])+c[0]*(a[1]*b[2]-a[2]*b[1]),D=det(J[0],J[1],J[2]);
    if(Math.abs(D)<1e-9)break;
    const s=[det(m,J[1],J[2])/D,det(J[0],m,J[2])/D,det(J[0],J[1],m)/D],k=Math.min(1,6/Math.max(1e-6,Math.abs(s[0]),Math.abs(s[1])),.35/Math.max(1e-6,Math.abs(s[2])));
    v=v.map((x,j)=>x-s[j]*k);v[2]=Math.max(Math.log(4),Math.min(Math.log(70),v[2]));
  }}finally{GR.fitting=0}
  OF3.view=was;if(was)of3Frame(was);
  return at(v);
}

/* ---------------- pictures drawn once: a leaded window ---------------- */
function grWinTex(){
  if(GR.tex.win)return GR.tex.win;
  const c=document.createElement('canvas');c.width=64;c.height=128;const g=c.getContext('2d'),q=g.createLinearGradient(0,0,0,128);
  q.addColorStop(0,'#f08a3c');q.addColorStop(.55,'#ffbf66');q.addColorStop(1,'#ffe6a8');g.fillStyle=q;g.fillRect(0,0,64,128);
  g.strokeStyle='#5a2c18';g.lineWidth=2;for(let i=-5;i<9;i++){g.beginPath();g.moveTo(i*16,0);g.lineTo(i*16+64,128);g.moveTo(i*16+64,0);g.lineTo(i*16,128);g.stroke()}
  g.lineWidth=4;g.strokeStyle='#4a2418';g.beginPath();g.moveTo(32,0);g.lineTo(32,128);g.moveTo(0,70);g.lineTo(64,70);g.stroke();
  const t=new OF3.T.CanvasTexture(c);t.colorSpace=OF3.T.SRGBColorSpace;t.userData.shared=1;return GR.tex.win=t;
}
/* a pointed arch, w by h, standing on y=0; `d` deep, or flat with its own picture coordinates */
function grArchShape(w,h){const s=new OF3.T.Shape();s.moveTo(-w/2,0);
  if(GR.arch==='round'){s.lineTo(-w/2,h-w/2);s.absarc(0,h-w/2,w/2,Math.PI,0,true);s.lineTo(w/2,0);s.lineTo(-w/2,0);return s}
  if(GR.arch==='flat'){s.lineTo(-w/2,h*.94);s.quadraticCurveTo(0,h*1.05,w/2,h*.94);s.lineTo(w/2,0);s.lineTo(-w/2,0);return s}
  const k=Math.max(h-w*.95,h*.35);s.lineTo(-w/2,k);s.quadraticCurveTo(-w*.47,h-w*.28,0,h);s.quadraticCurveTo(w*.47,h-w*.28,w/2,k);s.lineTo(w/2,0);s.lineTo(-w/2,0);return s}
function grArch(w,h,d){const g=new OF3.T.ExtrudeGeometry(grArchShape(w,h),{depth:d,bevelEnabled:false,curveSegments:4});g.translate(0,0,-d/2);return g}
function grPaneGeo(){const g=new OF3.T.ShapeGeometry(grArchShape(1,2.2),5),p=g.attributes.position,u=g.attributes.uv;
  for(let i=0;i<p.count;i++){u.setXY(i,p.getX(i)+.5,p.getY(i)/2.2);p.setY(i,p.getY(i)/2.2)}return g}
/* a list of windows as one instanced mesh; {m,w,h,c} */
function grPanes(list){
  const T=OF3.T,im=new T.InstancedMesh(grPaneGeo(),GR.win,Math.max(1,list.length)),c=new T.Color();
  list.forEach((p,i)=>{im.setMatrixAt(i,p.m.clone().multiply(new T.Matrix4().makeScale(p.w,p.h,1)));im.setColorAt(i,c.set(p.c||'#ffffff'))});
  im.count=list.length;im.userData.keep=1;im.frustumCulled=false;return im;
}
function grAt(m,x,y,z,ry){const q=islM(x,y,z,ry||0);return m?m.clone().multiply(q):q}
function grGlow(m,x,y,z,s,c,f,rise){const v=new OF3.T.Vector3(x,y,z);if(m)v.applyMatrix4(m);GR.glow.push([v.x,v.y,v.z,s,new OF3.T.Color(c||'#ffb060'),f===undefined?.12:f,rise||0])}
function grPool(x,y,z,r,k){GR.pools.push([x,y,z,r,k||1])}

/* ---------------- the kit ---------------- */
var GR_WARM=['#ffffff','#ffeccc','#ffdcae','#ffffff','#ffcf98','#6d5058'];
function grWindow(bag,pl,m,x,y,z,ry,w,h,c){
  const q=grAt(m,x,y,z,ry);
  islAdd(bag,grArch(w+w*.42,h+w*.34,.05),q.clone().multiply(islM(0,-.02,0,0)),GR_PALE,0,ISL_K.plaster);
  islBox(bag,w*1.75,.035,.1,0,-.03,.02,GR_PALE,q);
  pl.push({m:q.clone().multiply(new OF3.T.Matrix4().makeTranslation(0,0,.033)),w,h,c:c||GR_WARM[Math.floor(islHash(x*7.3+y,z*5.1+ry)*GR_WARM.length)]});
}
/* A spire that flares at the eaves, with its gold tip. */
function grSpire(bag,m,x,y,z,r,h,col){
  const T=OF3.T,p=[],n=OF3.hq?14:7;for(let i=0;i<=n;i++){const t=i/n,k=1-t;p.push(new T.Vector2(Math.max(.004,r*1.24*(.5*k+.5*k*k*k+.34*Math.sin(Math.PI*t)*k*k)),h*t))}
  const g=new T.LatheGeometry(p,OF3.hq?18:9);g.translate(x,y,z);islAdd(bag,g,m,col,0,ISL_K.tile);
  const b=new T.SphereGeometry(Math.max(.022,r*.1),8,6);b.translate(x,y+h,z);islAdd(bag,b,m,GR_GOLD);
  const s=new T.ConeGeometry(Math.max(.01,r*.045),h*.2,5);s.translate(x,y+h*1.1,z);islAdd(bag,s,m,GR_GOLD);
}
function grTower(bag,pl,m,x,y,z,r,h,rh,o){
  o=o||{};const T=OF3.T,n=OF3.hq?20:10,cyl=(a,b,hh,yy,c,k)=>{const g=new T.CylinderGeometry(a,b,hh,n);g.translate(x,yy,z);islAdd(bag,g,m,c,0,k===undefined?ISL_K.stone:k)};
  cyl(r,r*1.07,h,y+h/2,o.wall||islSet().wall);cyl(r*1.09,r*1.09,r*.14,y+h*.58,GR_PALE,ISL_K.plaster);
  cyl(r*1.2,r,r*.34,y+h,GR_PALE,ISL_K.plaster);
  if(rh)grSpire(bag,m,x,y+h+r*.16,z,r,rh,o.roof||islSet().roof);
  else for(let k=0;k<10;k++){const a=k/10*6.283,g=new T.BoxGeometry(r*.3,r*.34,r*.2);g.rotateY(-a+1.571);g.translate(x+Math.cos(a)*r*1.1,y+h+r*.32,z+Math.sin(a)*r*1.1);islAdd(bag,g,m,GR_PALE,0,ISL_K.stone)}
  const w=o.w||Math.max(.07,r*.3),wh=w*2.4,step=o.step||Math.max(wh*1.9,.62),nw=o.n===undefined?(OF3.hq?5:3):o.n;
  for(let f=o.from||wh*.9;nw&&f<h-wh*1.2;f+=step)for(let i=0;i<nw;i++){const a=i/nw*6.283+f*1.3+(o.a||0);grWindow(bag,pl,m,x+Math.sin(a)*r*1.03,y+f,z+Math.cos(a)*r*1.03,a,w,wh)}
}
/* A steep roof whose slopes curve out at the eaves, its ridge along z; and the stone gable under it. */
function grRoof(bag,m,x,y,z,ry,w,d,rise,col,over){
  const T=OF3.T,o=over===undefined?.1:over,s=new T.Shape(),q=grAt(m,x,y,z,ry);
  // two slopes with a thickness, so a gable under the eaves is seen; what is inside is closed a little way in
  const b=Math.min(.07,w*.09),out=()=>{s.moveTo(-w/2-o,-.03);s.quadraticCurveTo(-w*.2,rise*.42,0,rise);s.quadraticCurveTo(w*.2,rise*.42,w/2+o,-.03)},cs=OF3.hq?6:3;
  out();s.lineTo(w/2+o-b*1.3,-.03);s.quadraticCurveTo(w*.2-b*.8,rise*.42-b*.5,0,rise-b*1.6);s.quadraticCurveTo(-w*.2+b*.8,rise*.42-b*.5,-w/2-o+b*1.3,-.03);s.lineTo(-w/2-o,-.03);
  const g=new T.ExtrudeGeometry(s,{depth:d,bevelEnabled:false,curveSegments:cs});g.translate(0,0,-d/2);islAdd(bag,g,q,col,0,ISL_K.tile);
  const t=new T.Shape(),dd=Math.max(.04,d-.4);t.moveTo(-w/2,-.02);t.quadraticCurveTo(-w*.2,rise*.4,0,rise-b);t.quadraticCurveTo(w*.2,rise*.4,w/2,-.02);t.lineTo(-w/2,-.02);
  const c=new T.ExtrudeGeometry(t,{depth:dd,bevelEnabled:false,curveSegments:3});c.translate(0,0,-dd/2);islAdd(bag,c,q,islShade(col,.8),0,ISL_K.plaster);
  if(w>1.15||!GR.view||GR.view===GV.ember)islBox(bag,.045,.05,d+.03,0,rise+.01,0,GR_GOLD,q);else islBox(bag,.05,.035,d+.02,0,rise,0,islShade(col,.72),q);
}
function grGableWall(bag,m,x,y,z,ry,w,rise,col){
  const T=OF3.T,s=new T.Shape(),q=grAt(m,x,y,z,ry);s.moveTo(-w/2,0);s.quadraticCurveTo(-w*.2,rise*.44,0,rise+.1);s.quadraticCurveTo(w*.2,rise*.44,w/2,0);s.lineTo(-w/2,0);
  const g=new T.ExtrudeGeometry(s,{depth:.1,bevelEnabled:false,curveSegments:5});g.translate(0,0,-.05);islAdd(bag,g,q,col,0,ISL_K.stone);
}
/* A round window, spokes of stone over the light. */
function grRose(bag,pl,m,x,y,z,ry,r,c){
  const T=OF3.T,q=grAt(m,x,y,z,ry),g=new T.TorusGeometry(r,r*.16,6,24);islAdd(bag,g,q,GR_PALE,0,ISL_K.plaster);
  const disc=new T.CircleGeometry(r,24);islAdd(GR.lit,disc,q.clone().multiply(islM(0,0,.012,0)),c||'#ffc070');
  for(let i=0;i<4;i++){const b=new T.BoxGeometry(r*.09,r*2,.02);b.rotateZ(i*Math.PI/4);b.translate(0,0,.022);islAdd(bag,b,q,GR_PALE,0,ISL_K.plaster)}
}
/* A hall: walls, buttresses with their pinnacles, tall windows, a steep roof, a rose at each end. */
function grHall(bag,pl,m,x,y,z,ry,w,h,d,rise,o){
  o=o||{};const q=grAt(m,x,y,z,ry),wall=o.wall||islSet().wall,roof=o.roof||islSet().roof,n=Math.max(2,Math.round(d/(o.bay||.62))),bay=d/n;
  islBox(bag,w,h,d,0,h/2,0,wall,q,true,ISL_K.stone);islBox(bag,w+.1,.12,d+.1,0,.06,0,GR_PALE,q,0,ISL_K.stone);islBox(bag,w+.1,.07,d+.1,0,h-.02,0,GR_PALE,q,0,ISL_K.plaster);
  const wh=Math.min(h*.66,o.wh||1.2),ww=Math.min(bay*.5,wh*.42);
  for(const s of [-1,1])for(let i=0;i<=n;i++){const zz=-d/2+i*bay;
    islBox(bag,.12,h*.92,.13,s*(w/2+.05),h*.46,zz,GR_PALE,q,0,ISL_K.stone);
    if(OF3.hq){const c=new OF3.T.ConeGeometry(.075,.26,4);c.rotateY(.785);c.translate(s*(w/2+.05),h*.92+.13,zz);islAdd(bag,c,q,GR_PALE,0,ISL_K.stone)}
    if(i<n)grWindow(bag,pl,q,s*(w/2+.012),h*.2,zz+bay/2,s*Math.PI/2,ww,wh,'#ffffff')}
  grRoof(bag,q,0,h,0,0,w,d-.04,rise,roof,.1);
  for(const s of [-1,1]){grGableWall(bag,q,0,h,s*(d/2-.02),0,w,rise,wall);grRose(bag,pl,q,0,h+rise*.3,s*(d/2+.04),s>0?0:Math.PI,Math.min(w*.17,rise*.2));
    [-1,0,1].forEach(k=>{if(k||s<0||!o.door)grWindow(bag,pl,q,k*w*.3,h*.2,s*(d/2+.012),s>0?0:Math.PI,Math.min(.24,w*.14),Math.min(h*.62,wh),'#fff2d8')})}
}

/* ---------------- a room's building ----------------
   The same three things as islShell (walls that drop, windows on them, a roof that lifts) and the same
   record in ISL.shells, so when it opens is decided exactly as in every other town. */
function grForm(q,i,K){if(GR.view&&GR.view.real)return 'slate';return q.r.kind==='lead'?K.lead:q.r.kind==='lounge'?'glass':q.r.kind==='meeting'?K.meet:K.forms[i%K.forms.length]}
function grShell(S,q,i,col){
  const T=OF3.T,U=OF3_U,r=q.r,W=r.w/U,D=r.h/U,cx=(r.x+r.w/2)/U,cz=(r.y+r.h/2)/U,H=1.42,SET=islSet(),K=gvKit(SET.house),form=grForm(q,i,K),
    wall=islMix(SET.wall,col,.1),roof=islMix(SET.roof,col,GR.view.real?.2:.27),wb=islBag(),rb=islBag(),wp=[],rp=[],t=.12,litWas=GR.lit;
  GR.lit=islBag();
  const faces=[[0,1,'z',1],[0,-1,'z',-1],[1,0,'x',1],[-1,0,'x',-1]],door=faces.reduce((b,f)=>(f[0]*-cx+f[1]*-cz)>(b[0]*-cx+b[1]*-cz)?f:b,faces[0]);
  faces.forEach(f=>{
    const zf=f[2]==='z',along=zf?W:D,ry=zf?(f[3]>0?0:Math.PI):f[3]*Math.PI/2,m=islM(zf?0:f[3]*(W/2-t/2),0,zf?f[3]*(D/2-t/2):0,ry),n=Math.round(along/.62),bay=along/n;
    islBox(wb,along,H,t,0,H/2,0,wall,m,true,K.k);islBox(wb,along+.06,.14,t+.08,0,.07,0,GR_PALE,m,0,ISL_K.stone);
    islBox(wb,along+.08,.08,t+.1,0,H-.03,0,GR_PALE,m,0,ISL_K.plaster);islBox(wb,along,.035,t+.05,0,H*.8,0,GR_PALE,m,0,ISL_K.plaster);
    gvWallDress(K,wb,m,along,H,t,n,bay,wall,col,f===door?Math.floor(n/2):-1);
    if(K.pier)for(let k=1;k<n;k++){islBox(wb,.11,H*.88,.1,-along/2+k*bay,H*.44,t/2+.03,GR_PALE,m,0,ISL_K.stone);
      if(OF3.hq&&K.pin){const c=new T.ConeGeometry(.07,.24,4);c.rotateY(.785);c.translate(-along/2+k*bay,H*.88+.12,t/2+.03);islAdd(wb,c,m,GR_PALE,0,ISL_K.stone)}}
    for(let k=0;k<n;k++){const x=-along/2+(k+.5)*bay;
      if(f===door&&k===Math.floor(n/2)){islAdd(wb,grArch(.44,.74,.16),islM(0,0,0,0).premultiply(m).multiply(islM(x,0,t/2,0)),GR_PALE,0,ISL_K.plaster);
        islAdd(wb,grArch(.29,.58,.02),m.clone().multiply(islM(x,0,t/2+.085,0)),'#5a3422',0,ISL_K.wood);
        const g=m.clone();g.premultiply(islM(cx,OF3_SLAB,cz,0));[-.32,.32].forEach(s=>grGlow(g,x+s,.62,t/2+.16,.55,'#ffb45e'));grPool(new T.Vector3(x,0,.6).applyMatrix4(g).x,0,new T.Vector3(x,0,.6).applyMatrix4(g).z,1.5,1)}
      else grWindow(wb,wp,m,x,.3,t/2+.01,0,.24,.72,'#ffffff')}
    // its colour hangs beside the door, and on the side you look at
    if(f===door||zf&&f[3]>0||!zf&&f[3]>0)[-1,1].forEach(s=>{const x=s*(along/2-.2);islBox(wb,.17,.6,.02,x,H*.52,t/2+.05,col,m);
      const p=new T.ConeGeometry(.085,.13,4);p.rotateY(.785);p.rotateX(Math.PI);p.scale(1,1,.16);p.translate(x,H*.52-.36,t/2+.05);islAdd(wb,p,m,col);islBox(wb,.21,.025,.035,x,H*.52+.31,t/2+.05,GR_GOLD,m)});
  });
  const corners=[[-1,-1],[1,-1],[1,1],[-1,1]],long=W>=D,LW=long?D:W,LD=long?W:D,turn=long?Math.PI/2:0,big=form==='spires'||form==='keep';
  if(!K.turret)corners.forEach(c=>{const x=c[0]*(W/2-.03),z=c[1]*(D/2-.03);if(K.logs){islBox(wb,.17,H+.06,.17,x,H/2,z,islShade(wall,.72),null,0,ISL_K.wood);return}
    islBox(wb,.2,H,.2,x,H/2,z,K.quoin?GR_PALE:wall,null,0,K.k);if(K.quoin)for(let y=.1;y<H-.1;y+=.22)islBox(wb,.24,.1,.24,x,y+.05,z,islShade(GR_PALE,.94),null,0,ISL_K.plaster)});
  else corners.forEach((c,k)=>{const x=c[0]*(W/2-.02),z=c[1]*(D/2-.02),rr=big?.27:.17,th=big?.62:.28,g=new T.CylinderGeometry(rr,rr*1.08,H,OF3.hq?16:8);g.translate(x,H/2,z);islAdd(wb,g,null,wall,true,ISL_K.stone);
    grTower(rb,rp,null,x,-.02,z,rr,th,big?1.05:.72,{roof,wall,n:big?4:0,from:.12,w:.09,step:9})});
  const nave=(rise,rose)=>{grRoof(rb,null,0,0,0,turn,LW,LD-.06,rise,roof,.1);
    [-1,1].forEach(s=>{const zz=s*(LD/2-.06),m=islM(0,0,0,turn);grGableWall(rb,m,0,0,zz,0,LW,rise,wall);if(rose)grRose(rb,rp,m,0,rise*.34,s*(LD/2+.01),s>0?0:Math.PI,.27)});
    // dormers
    [-1,1].forEach(s=>[-.27,.27].forEach(k=>{const m=islM(0,0,0,turn).multiply(islM(s*LW*.29,rise*.2,k*LD,s*Math.PI/2));islBox(rb,.3,.36,.34,0,.18,0,wall,m,0,ISL_K.stone);grRoof(rb,m,0,.36,.02,0,.32,.42,.3,roof,.05);grWindow(rb,rp,m,0,.06,.18,0,.13,.26,'#fff0d0')}))};
  if(form==='nave'||form==='belfry')nave(1.35,1);
  if(form==='nave')grTower(rb,rp,null,0,1.2,0,.15,.42,.85,{roof,wall,n:4,from:.1,w:.07,step:9});
  if(GV_FORM[form])GV_FORM[form]({rb,rp,W,D,LW,LD,turn,roof,wall,col,k:K.k,st:SET.house,lead:q.r.kind==='lead'});
  if(form==='belfry'){const x=-W/2+.42,z=-D/2+.42;islBox(rb,.74,1.9,.74,x,.95,z,wall,null,true,ISL_K.stone);islBox(rb,.86,.1,.86,x,1.9,z,GR_PALE,null,0,ISL_K.plaster);
    corners.forEach(c=>islBox(rb,.13,.6,.13,x+c[0]*.29,2.24,z+c[1]*.29,GR_PALE,null,0,ISL_K.stone));islBox(rb,.86,.09,.86,x,2.56,z,GR_PALE,null,0,ISL_K.plaster);
    const bell=new T.CylinderGeometry(.07,.17,.3,12);bell.translate(x,2.26,z);islAdd(rb,bell,null,GR_GOLD);grGlow(null,cx+x,OF3_SLAB+H+2.26,cz+z,1.3,'#ffb45e');
    const sp=new T.ConeGeometry(.56,1.5,4);sp.rotateY(.785);sp.translate(x,3.33,z);islAdd(rb,sp,null,roof,0,ISL_K.tile);
    [0,1,2,3].forEach(k=>grWindow(rb,rp,islM(x,0,z,k*Math.PI/2),0,1.05,.375,0,.17,.5,'#fff0d0'))}
  if(big){const g=islHip(W+.1,D+.1,1.1);islAdd(rb,g,null,roof,0,ISL_K.tile);const lead=form==='keep';grTower(rb,rp,null,0,.35,0,lead?.5:.34,lead?1.75:1.05,lead?1.75:1.25,{roof,wall,n:6,from:.55,w:.13,step:.7})}
  if(form==='observatory'||form==='round'){const R=Math.min(W,D)*.36,round=form==='round';const g=islHip(W+.12,D+.12,.75);islAdd(rb,g,null,roof,0,ISL_K.tile);
    const dr=new T.CylinderGeometry(R,R*1.04,.72,OF3.hq?28:14);dr.translate(0,.52,0);islAdd(rb,dr,null,wall,0,ISL_K.stone);
    const ri=new T.CylinderGeometry(R*1.08,R*1.08,.09,OF3.hq?28:14);ri.translate(0,.9,0);islAdd(rb,ri,null,GR_PALE,0,ISL_K.plaster);
    for(let k=0;k<9;k++){const a=k/9*6.283;grWindow(rb,rp,null,Math.sin(a)*(R+.01),.4,Math.cos(a)*(R+.01),a,.16,.4,'#fff0d0')}
    if(round)grSpire(rb,null,0,.94,0,R,1.5,roof);
    else{const dm=new T.SphereGeometry(R,OF3.hq?30:16,12,0,6.284,0,1.571);dm.translate(0,.94,0);islAdd(rb,dm,null,islMix('#b98a4a',col,.22));
      for(let k=0;k<8;k++){const e=new T.TorusGeometry(R*1.01,.018,5,16,1.571);e.rotateY(k*Math.PI/4);e.translate(0,.94,0);islAdd(rb,e,null,GR_GOLD)}
      const tube=new T.CylinderGeometry(.09,.13,1.15,12);tube.rotateZ(-.8);tube.translate(R*.5,.94+R*.75,0);tube.rotateY(-.785);islAdd(rb,tube,null,GR_GOLD);
      const eye=new T.CylinderGeometry(.095,.095,.02,12);eye.translate(0,.585,0);eye.rotateZ(-.8);eye.translate(R*.5,.94+R*.75,0);eye.rotateY(-.785);islAdd(GR.lit,eye,null,'#bfe8ff')}}
  if(form==='glass'){const rise=1.05,sl=Math.hypot(LW/2,rise),tilt=Math.atan2(rise,LW/2),m0=islM(0,0,0,turn),n=6;
    [-1,1].forEach(s=>{for(let k=0;k<n;k++)for(let j=0;j<2;j++){const m=m0.clone().multiply(islM(0,rise,0,s>0?0:Math.PI)).multiply(new T.Matrix4().makeRotationZ(-tilt)),g=new T.PlaneGeometry(sl/2-.05,LD/n-.05);g.rotateX(-Math.PI/2);g.translate(sl*(j+.5)/2,0,-LD/2+(k+.5)*LD/n);
        islAdd(GR.lit,g,m,['#d9ffd0','#c8f6c0','#f4ffc8','#b4eec8'][(k+j*3)%4])}
      for(let k=0;k<=n;k++){const m=m0.clone().multiply(islM(0,rise,0,s>0?0:Math.PI)).multiply(new T.Matrix4().makeRotationZ(-tilt));islBox(rb,sl+.08,.05,.05,sl/2,0,-LD/2+k*LD/n,'#f2ead8',m)}});
    [-1,1].forEach(s=>{const sh=new T.Shape();sh.moveTo(-LW/2,0);sh.lineTo(LW/2,0);sh.lineTo(0,rise);const g=new T.ShapeGeometry(sh);if(s<0)g.rotateY(Math.PI);g.translate(0,0,s*(LD/2-.02));islAdd(GR.lit,g,m0,'#dcffd2')});
    grTower(rb,rp,null,0,rise-.12,0,.13,.26,.5,{roof,wall:'#f2ead8',n:0});grGlow(null,cx,OF3_SLAB+H+.6,cz,4.2,'#a8e890',.04)}
  const g=new T.Group();g.position.set(cx,OF3_SLAB,cz);const wg=new T.Group();g.add(wg);
  const wm=islMesh(wb,islMat('shell'));wm.userData.keep=1;if(OF3.hq){wm.castShadow=true;wm.receiveShadow=true}wg.add(wm);wg.add(grPanes(wp));
  const rmat=islSurface(new T.MeshStandardMaterial({vertexColors:true,roughness:.8,transparent:true})),rm=islMesh(rb,rmat);rm.position.y=H;rm.userData.keep=1;if(OF3.hq){rm.castShadow=true;rm.receiveShadow=true}
  if(rp.length)rm.add(grPanes(rp));if(GR.lit.pos.length)rm.add(grLitMesh(GR.lit));g.add(rm);
  GR.lit=litWas;g.userData.keep=1;S.add(g);
  ISL.shells.push({key:r.kind+':'+r.name,name:r.name,g,wg,rm,rmat,H,t:0,last:-1e9});
  faces.forEach(f=>grPool(cx+f[0]*(W/2+.45),0,cz+f[1]*(D/2+.45),2.7,.4));
}
/* what gives light of its own and isn't a window: roses, a glass roof, a lens */
function grLitMesh(bag){const m=islMesh(bag,GR.litM);m.userData.keep=1;return m}

/* ---------------- a house, and your agent's tower ---------------- */
function grHouse(bag,panes,rnd,m,w,d,floors,wall,roof,pane,chim){
  const T=OF3.T,W=w*.92,D=d*.95,fh=.46,h=floors*fh+.16,stone=islSet().wall,rise=Math.min(W,D)*1.15;
  islBox(bag,W,fh+.05,D,0,(fh+.05)/2,0,stone,m,true,ISL_K.stone);
  if(h>fh+.1){islBox(bag,W+.07,h-fh,D+.07,0,fh+(h-fh)/2,0,islMix(wall,'#f3e4d0',.5),m,0,ISL_K.plaster);
    if(OF3.hq){[-1,1].forEach(s=>{[-.5,-.17,.17,.5].forEach(k=>islBox(bag,.03,h-fh,.02,k*W,fh+(h-fh)/2,s*(D/2+.04),'#5a3826',m,0,ISL_K.wood))});[fh+.02,h-.03].forEach(y=>islBox(bag,W+.11,.04,D+.11,0,y,0,'#5a3826',m,0,ISL_K.wood))}}
  grRoof(bag,m,0,h,0,0,W+.04,D+.2,rise,roof,.08);
  [-1,1].forEach(s=>grGableWall(bag,m,0,h,s*(D/2-.01),0,W,rise*.95,islMix(wall,'#f3e4d0',.4)));
  if(rnd()<.4)grTower(bag,GR.panes,m,W/2,0,D/2,.13,h+.28,.62,{roof,n:0});
  const cx=W*.26,ch=rise*.95;islBox(bag,.12,ch,.12,cx,h+ch/2,-D*.22,'#8d7a78',m,0,ISL_K.stone);islBox(bag,.15,.04,.15,cx,h+ch,-D*.22,GR_PALE,m);chim(cx,h+ch+.05,-D*.22);
  for(let f=0;f<floors;f++)[-1,1].forEach(s=>{pane(s*W*.25,.26+f*fh,D/2+.055,0,1.15);pane(s*W*.25,.26+f*fh,-D/2-.055,Math.PI,1.15);pane(s*(W/2+.05),.26+f*fh,0,s*Math.PI/2,1.15)});
  pane(0,h+rise*.28,D/2+.055,0,.95);
  islAdd(bag,grArch(.17,.33,.03),m.clone().multiply(islM(0,0,D/2+.03,0)),'#5a3422',0,ISL_K.wood);
}
/* The Ember tower: the light at the top is ISL.lamp, as every setting's landmark has one. */
function grEmber(S,bag,x,y0,z,k,own){
  const T=OF3.T,SET=islSet(),H=4.1*k,r=.5*k;
  grTower(bag,GR.panes,null,x,y0,z,r,H,0,{n:5,w:.13*k,step:.72*k,from:.4*k});
  const ring=(a,b,h,y,c)=>{const g=new T.CylinderGeometry(a*k,b*k,h*k,OF3.hq?24:12);g.translate(x,y0+H+y*k,z);islAdd(bag,g,null,c,0,ISL_K.plaster)};
  ring(.78,.52,.26,.02,GR_PALE);ring(.8,.8,.07,.18,SET.wall);
  for(let i=0;i<8;i++){const a=i/8*6.283,g=new T.CylinderGeometry(.04*k,.05*k,.72*k,8);g.translate(x+Math.cos(a)*.52*k,y0+H+.56*k,z+Math.sin(a)*.52*k);islAdd(bag,g,null,GR_PALE,0,ISL_K.plaster)}
  ring(.62,.62,.08,.95,GR_PALE);grSpire(bag,null,x,y0+H+.98*k,z,.56*k,1.7*k,SET.roof);
  const m=new T.Mesh(new T.IcosahedronGeometry(.2*k,1),new T.MeshStandardMaterial({color:'#fff0c0',emissive:'#ff9a3c',emissiveIntensity:1,roughness:.4}));
  m.position.set(x,y0+H+.56*k,z);m.userData.keep=1;S.add(m);if(own)ISL.lamp=m;else GR.ember=m;
  grGlow(null,x,y0+H+.56*k,z,7*k,'#ff8a3a',.1);grGlow(null,x,y0+H+.56*k,z,2.6*k,'#ffd080',.1);
  return y0+H+3*k;
}

/* ---------------- the land: a crag for the old castle, behind the town ---------------- */
function grLand(sh){
  const a=Math.PI*1.25,P=GR.view;let w=sh.walled?islWallAt(sh,a):sh.rmax+4;           // straight behind, as the camera looks
  if(!sh.walled)while(w>sh.hub&&islDist0(sh,Math.cos(a)*w,Math.sin(a)*w)>0)w-=.1;
  if(P.real&&sh.walled)return trCrag(sh);
  const R=P.r*(ISL.SET.view?GV_BIG:1);
  sh.crag={r:R,q:-(w+R+.5),rise:P.rise};sh.crag.x=TG_F[0]*sh.crag.q;sh.crag.z=TG_F[1]*sh.crag.q;
}
/* The hill joins the town by a neck of land; walls and cliffs only where the town has a wall. */
function grHill(sh,x,z,n){const c=sh.crag;if(c.a)return Math.min(trHillDist(sh,x,z),islSeg(x,z,0,0,c.x,c.z)-10.5);return Math.min(Math.hypot(x-c.x,z-c.z)-c.r+n*(sh.walled?3.2:1.6),islSeg(x,z,0,0,c.x,c.z)-2.1+n)}
function grDist(sh,x,z,n){
  const d=Math.hypot(x,z)-(islWallAt(sh,Math.atan2(z,x))+1.05)+n*1.6;
  return sh.crag?Math.min(d,grHill(sh,x,z,n)):d;
}
function grHeight(sh,x,z,d,top){
  const c=sh.crag,r=c?Math.hypot(x-c.x,z-c.z):99;
  if(c&&c.a){const p=trUF(x,z),y=top+trHillStep(sh,p[0],p[1]);return y-(y+4.4)*Math.pow(islSmooth(-.05,1.15,d),.62)}
  if(!sh.walled){const y=top+c.rise*(1-islSmooth(c.r*.66,c.r*.99,r));return y-(y+1.5)*Math.pow(islSmooth(-.05,.55,d),.8)}
  const n=islNoise(x*1.7,z*1.7)-.5,k=islSmooth(-.05,1.15,d+n*.5);let y=top;
  if(c)y+=c.rise*(1-islSmooth(c.r*.72,c.r*.98,r));
  return y-(y+4.4)*Math.pow(k,.62);
}
function grCastle(S,bag,sh,top){
  const c=sh.crag,y=top+c.rise-.05,M=islM(c.x,y,c.z,Math.PI/4),P=GR.panes,SET=islSet(),dark=islShade(SET.roof,.86),W=SET.wall,W2=islShade(W,.9);
  // the keep and its four towers
  islBox(bag,3.5,2.7,2.7,0,1.35,-.5,W,M,true,ISL_K.stone);islBox(bag,3.7,.12,2.9,0,2.7,-.5,GR_PALE,M,0,ISL_K.plaster);
  grRoof(bag,M,0,2.72,-.5,Math.PI/2,2.7,3.5,1.7,SET.roof,.12);
  for(let f=0;f<2;f++)for(let i=0;i<6;i++)if(f||i<2||i>3)grWindow(bag,P,M,-1.4+i*.56,.45+f*1.15,.865,0,.24,.78,'#ffffff');
  for(let i=0;i<3;i++){const m=M.clone().multiply(islM(-1.05+i*1.05,2.9,.55,0));islBox(bag,.42,.6,.5,0,.25,0,W,m,0,ISL_K.stone);grRoof(bag,m,0,.55,0,0,.44,.6,.46,dark,.06);grWindow(bag,P,m,0,.1,.26,0,.17,.38)}
  [[-1.85,.9,.4,3.9,1.75],[1.85,.9,.4,3.4,1.6],[-1.9,-1.9,.46,5.1,2],[1.9,-1.9,.42,4.5,1.9]].forEach(t=>grTower(bag,P,M,t[0],0,t[1],t[2],t[3],t[4],{n:5,w:.12}));
  // the way in
  islBox(bag,1.3,1.5,.5,0,.75,1.05,GR_PALE,M,0,ISL_K.stone);grRoof(bag,M,0,1.5,1.05,0,1.3,.6,.8,SET.roof,.06);islAdd(bag,grArch(.62,1.1,.05),M.clone().multiply(islM(0,0,1.32,0)),'#5a3422',0,ISL_K.wood);
  [-.5,.5].forEach(s=>grGlow(M,s,.95,1.45,1.1));
  // the Ember tower, over everything
  const e=new OF3.T.Vector3(-.35,0,-1.9).applyMatrix4(M);grEmber(S,bag,e.x,y,e.z,1.62,false);
  // the feast hall on the left, the long gallery on the right, the glass garden in front of it
  grHall(bag,P,M,-3.6,0,.95,.32,1.75,1.7,3.4,1.75,{wh:1.15,roof:SET.roof});
  grHall(bag,P,M,3.5,0,-.9,-.55,1.35,1.45,2.7,1.35,{wh:.95,roof:dark});
  grTower(bag,P,M,-4.75,-.4,-1.1,.4,3.6,1.6,{n:4,w:.11});grTower(bag,P,M,-2.75,0,-1.2,.34,4.4,1.5,{n:4,w:.1,wall:W2});
  grTower(bag,P,M,4.75,-.5,-2,.38,3.4,1.5,{n:4,w:.11,wall:W2});grTower(bag,P,M,2.95,0,-2.6,.36,5,1.7,{n:4,w:.1});
  {const m=M.clone().multiply(islM(3.75,0,1.55,0)),T=OF3.T,g=new T.CylinderGeometry(1,1.05,.55,24);g.translate(0,.27,0);islAdd(bag,g,m,W,true,ISL_K.stone);
   const dm=new T.SphereGeometry(.98,24,10,0,6.284,0,1.571);dm.translate(0,.55,0);islAdd(GR.lit,dm,m,'#d4ffcc');
   for(let k=0;k<6;k++){const t=new T.TorusGeometry(1,.028,5,24,Math.PI);t.rotateY(k*Math.PI/6);t.translate(0,.55,0);islAdd(bag,t,m,'#f2ead8')}
   grSpire(bag,m,0,1.5,0,.16,.5,SET.roof);grGlow(m,0,.9,0,4.4,'#a8e890',.04);for(let k=0;k<8;k++){const a=k/8*6.283;grWindow(bag,P,m,Math.sin(a)*1.03,.1,Math.cos(a)*1.03,a,.18,.36,'#e8ffd8')}}
  // a low wall along the edge of the crag, its small towers, and the stair down to the town
  for(let i=0;i<9;i++){const a=.42+i*.285,b=a+.285,R=c.r*.74,p=[Math.cos(a)*R,Math.sin(a)*R],q=[Math.cos(b)*R,Math.sin(b)*R];if(Math.abs((a+b)/2-1.571)<.2)continue;
    const len=Math.hypot(q[0]-p[0],q[1]-p[1]),m=M.clone().multiply(islM((p[0]+q[0])/2,-.55,(p[1]+q[1])/2,Math.atan2(q[0]-p[0],q[1]-p[1])));islBox(bag,.18,1.1,len+.05,0,.55,0,W2,m,true,ISL_K.stone);
    for(let k=0;k<4;k++)islBox(bag,.2,.12,.14,0,1.15,-len/2+(k+.5)*len/4,GR_PALE,m,0,ISL_K.stone);if(i%3===0)grTower(bag,P,M,p[0],-1,p[1],.27,1.9,.9,{n:3,w:.09,from:.9})}
  for(let k=0;k<17;k++){const h=c.rise-.1-k*.155;islBox(bag,1.05,h,.18,0,-c.rise+h/2,c.r*.72+k*.165,GR_PALE,M,0,ISL_K.stone)}
  [0,1,2,3].forEach(k=>[-.6,.6].forEach(s=>grGlow(M,s,.3-k*.75,c.r*.72+k*.8,.8)));
  [[0,2.6,3.4],[-3.2,3,2.6],[2.6,3,2.6]].forEach(p=>{const v=new OF3.T.Vector3(p[0],0,p[1]).applyMatrix4(M);grPool(v.x,c.rise+.03,v.z,p[2],.8)});
  // the picture is framed to hold it
  [[0,10.6,-1.9],[-4.9,5.2,0],[4.9,5,0]].forEach(p=>{const v=new OF3.T.Vector3(p[0],p[1],p[2]).applyMatrix4(M);ISL.fitPts.push([v.x,v.y,v.z])});
}
/* The long bridge from the crag to the far shore, and the town's own wall. */
function grBridge(bag,sh,top){
  const T=OF3.T,c=sh.crag,W=islSet().wall,y=top+.5,bay=1.75,n=17,m=islM(c.x,0,c.z,Math.PI/4+Math.PI).multiply(islM(0,0,0,-Math.PI/2+.22));
  // along +z of `m`: away to the left of the picture, a little back
  const span=(()=>{const s=new T.Shape(),h=y-ISL.sea+1;s.moveTo(-bay/2,0);s.lineTo(-bay*.33,0);s.lineTo(-bay*.33,h-1.5);s.quadraticCurveTo(-bay*.3,h-.45,0,h-.42);s.quadraticCurveTo(bay*.3,h-.45,bay*.33,h-1.5);s.lineTo(bay*.33,0);s.lineTo(bay/2,0);s.lineTo(bay/2,h);s.lineTo(-bay/2,h);s.lineTo(-bay/2,0);return s})();
  for(let k=0;k<n;k++){const z=c.r*.78+(k+.5)*bay,g=new T.ExtrudeGeometry(span,{depth:.7,bevelEnabled:false,curveSegments:5});g.translate(0,ISL.sea-1,-.35);g.rotateY(Math.PI/2);g.translate(0,0,z);islAdd(bag,g,m,k%2?W:islShade(W,.95),0,ISL_K.stone);
    [-.36,.36].forEach(x=>islBox(bag,.07,.2,bay,x,y+.08,z,GR_PALE,m,0,ISL_K.stone));
    if(k%2){[-.36,.36].forEach(x=>{islBox(bag,.035,.5,.035,x,y+.35,z,GR_IRON,m);grGlow(m,x,y+.66,z,.95,'#ffb45e')});
      if(OF3.hq)grGlow(m,.36,ISL.sea+.1,z+.1,1.5,'#c86a34',.4)}}
}
function grWall(bag,sh,top){
  const M=sh.wallR.length,W=islShade(islSet().wall,.94),gate=Math.PI/4,back=Math.PI*1.25,off=(a,b)=>Math.abs(((a-b+Math.PI*3)%(Math.PI*2))-Math.PI),
    pt=i=>{const a=i/M*Math.PI*2,r=sh.wallR[((i%M)+M)%M];return [Math.cos(a)*r,Math.sin(a)*r,a]},H=1;
  for(let i=0;i<M;i++){const p=pt(i),q=pt(i+1),mid=(p[2]+q[2])/2;if(off(mid,gate)<.13||off(mid,back)<.14)continue;
    const len=Math.hypot(q[0]-p[0],q[1]-p[1])+.05,m=islM((p[0]+q[0])/2,top-.5,(p[1]+q[1])/2,Math.atan2(q[0]-p[0],q[1]-p[1]));
    islBox(bag,.26,H+.5,len,0,(H+.5)/2,0,W,m,true,ISL_K.stone);islBox(bag,.32,.06,len,0,H+.42,0,GR_PALE,m,0,ISL_K.plaster);
    const n=Math.max(2,Math.round(len/.26));for(let k=0;k<n;k++)islBox(bag,.3,.15,len/n*.55,0,H+.55,-len/2+(k+.5)*len/n,GR_PALE,m,0,ISL_K.stone);
    if(i%3===0)grGlow(m,off(mid,back)<1.57?-.0:0,H+.8,0,.62,'#ffa860');ISL.fitPts.push([m.elements[12],H,m.elements[14]])}
  for(let k=0;k<12;k++){const p=pt(Math.round((k+.5)*M/12)),t=k%3;if(off(p[2],gate)<.2||off(p[2],back)<.2)continue;grTower(bag,GR.panes,null,p[0],top-.7,p[1],[.36,.42,.33][t],[2.1,2.5,1.9][t],[1,1.25,.95][t],{n:4,w:.1,from:1.15,step:.6})}
  // the two gates: one to the lake in front, one to the castle's stair
  ISL.fitPts.push([TG_F[0]*(islWallAt(sh,gate)+.5),-.75,TG_F[1]*(islWallAt(sh,gate)+.8)]);
  [[gate,1],[back,.9]].forEach(g=>{const r=islWallAt(sh,g[0]),x=Math.cos(g[0])*r,z=Math.sin(g[0])*r,m=islM(x,top-.45,z,Math.PI/2-g[0]);
    [-.78,.78].forEach(s=>grTower(bag,GR.panes,m,s,0,0,.38,2.4*g[1],1.25,{n:4,w:.11,from:1}));
    const s=new OF3.T.Shape();s.moveTo(-.5,0);s.lineTo(-.34,0);s.lineTo(-.34,1);s.quadraticCurveTo(-.3,1.45,0,1.52);s.quadraticCurveTo(.3,1.45,.34,1);s.lineTo(.34,0);s.lineTo(.5,0);s.lineTo(.5,2);s.lineTo(-.5,2);s.lineTo(-.5,0);
    const w=new OF3.T.ExtrudeGeometry(s,{depth:.5,bevelEnabled:false,curveSegments:6});w.translate(0,0,-.25);islAdd(bag,w,m,islSet().wall,0,ISL_K.stone);
    for(let k=0;k<4;k++)islBox(bag,.15,.17,.52,-.38+k*.25,2.08,0,GR_PALE,m,0,ISL_K.stone);
    // a wreath over it
    const wr=new OF3.T.TorusGeometry(.17,.05,6,18);wr.translate(0,1.74,.3);islAdd(bag,wr,m,'#2a6b4c',0,ISL_K.leaf);for(let k=0;k<7;k++){const a=k/7*6.283;grGlow(m,Math.cos(a)*.17,1.74+Math.sin(a)*.17,.36,.17,GR.view.wreath?GR.view.wreath[k%2]:k%2?'#ff5a48':'#ffd27a',.4)}
    [-.5,.5].forEach(q=>grGlow(m,q,1.1,.42,.9));grPool(x,0,z,2.6,1)});
}
/* A fir: boughs in tiers, each with the snow lying on it. */
function grFir(bag,rnd,x,y,z,s){
  if(trOn()&&TR.u)return trFir(bag,rnd,x,y,z,s*.95);
  const T=OF3.T,n=OF3.hq?9:6,tiers=OF3.hq?5:3,sh=.9+rnd()*.2,g0=islShade(islSet().leaves,.8+rnd()*.35),
    cone=(r,h,yy,c,k,a)=>{const g=new T.ConeGeometry(r,h,n,1,true),p=g.attributes.position;
      for(let i=0;i<p.count;i++)if(p.getY(i)<0){const q=i%2?.84:1.08;p.setX(i,p.getX(i)*q);p.setZ(i,p.getZ(i)*q);p.setY(i,p.getY(i)-(i%2?-.02:.03)*s)}
      g.computeVertexNormals();g.rotateY(a);g.translate(x,yy,z);islAdd(bag,g,null,c,0,k)};
  const t=new T.CylinderGeometry(.045*s,.06*s,.3*s,6);t.translate(x,y+.12*s,z);islAdd(bag,t,null,'#4a3226',0,ISL_K.wood);
  for(let i=0;i<tiers;i++){const f=i/tiers,r=(.4-.31*f)*s*sh,h=(.42-.12*f)*s,yy=y+(.36+f*1.0)*s,a=rnd()*6.283;
    cone(r,h,yy,g0,ISL_K.leaf,a);cone(r*.74,h*.72,yy+h*.15,!GR.view||GR.view.snow?'#dfe6f4':islMix(g0,'#d8e8a8',.22),GR.view&&!GR.view.snow?ISL_K.leaf:ISL_K.plain,a)}
}
/* Fir trees with bulbs on them, between the buildings. */
function grFirs(bag,rnd,free,top,obst,spots,scr){
  let k=0;for(let i=0;i<700&&k<(OF3.hq?6:3);i++){const a=rnd()*6.283,r=2.6+rnd()*7,x=Math.cos(a)*r,z=Math.sin(a)*r;if(!free(x,z,.95)||scr(x,z)===null)continue;
    const s=1.35+rnd()*.5;islTree(bag,'pine',rnd,x,top,z,s);obst.push({x,z,r:.3});spots.push({x,z});k++;
    for(let j=0;j<26;j++){const t=j/26,b=j*2.4,q=(.4-.33*t)*s;grGlow(null,x+Math.cos(b)*q,top+(.28+t*.9)*s,z+Math.sin(b)*q,.15,['#ffd27a','#ff6a5a','#9fe8d8','#fff0c8'][j%4],.5)}
    grGlow(null,x,top+1.3*s,z,.9,'#ffe08a');grPool(x,0,z,1.7,.7)}
}
/* Bulbs on wires between the plaza's lamps. */
function grBulbs(S,at,top){
  const T=OF3.T,n=at.length,per=9,im=new T.InstancedMesh(new T.SphereGeometry(.022,6,5),new T.MeshBasicMaterial({color:'#ffffff',toneMapped:false}),n*per),c=new T.Color();let k=0;
  at.forEach((p,i)=>{const q=at[(i+1)%n];for(let j=0;j<per;j++){const t=(j+.5)/per,x=p[0]+(q[0]-p[0])*t,z=p[1]+(q[1]-p[1])*t,y=top+.98-Math.sin(t*Math.PI)*.2;
    im.setMatrixAt(k,new T.Matrix4().makeTranslation(x,y,z));im.setColorAt(k,c.set(GR.view.bulbs[(i+j)%4]));k++;if(j%2===0)grGlow(null,x,y,z,.2,'#ffc070',.3)}});
  im.userData.keep=1;S.add(im);
}

/* ---------------- beyond the town: far shore, mountains, sky ---------------- */
function grFar(S,sh){
  const T=OF3.T,hq=OF3.hq,A=hq?190:90,R=hq?46:24,span=Math.PI*1.3,a0=Math.PI*1.25-span/2,pos=[],idx=[],col=[],c=new T.Color(),F=GR.view.far,snow=new T.Color(F.cap),rock=new T.Color(F.rock),wood=new T.Color(F.low);
  const hh=(x,z)=>{const r=Math.hypot(x,z),a=Math.atan2(z,x),coast=33+islNoise(a*5+9,2)*7,up=islSmooth(coast,coast+9,r),n=islNoise(x*.055,z*.055),n2=islNoise(x*.13+5,z*.13),ridge=1-Math.abs(islNoise(x*.036+3,z*.036+8)*2-1),rd2=1-Math.abs(islNoise(x*.1+31,z*.1)*2-1);
    const m=islSmooth(56,98,r)*(1-islSmooth(135,175,r)*.5);
    const dune=F.dune?up*(1-Math.abs(Math.sin(x*.075+z*.11+islNoise(x*.04,z*.04)*7)))*3.6:0;
    return ISL.sea-1.2+up*(F.hill+(n*3.4+n2*1.2)*Math.min(1,F.hill/1.9))+dune+m*F.mtn*(2+ridge*ridge*13+rd2*3.4*ridge)};
  GR.farH=hh;
  for(let j=0;j<=R;j++)for(let i=0;i<=A;i++){const a=a0+span*i/A,r=30+150*Math.pow(j/R,1.25),x=Math.cos(a)*r,z=Math.sin(a)*r;pos.push(x,hh(x,z),z)}
  for(let j=0;j<R;j++)for(let i=0;i<A;i++){const p=j*(A+1)+i,q=p+A+1;idx.push(p,p+1,q,q,p+1,q+1)}
  const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(pos,3));g.setIndex(idx);g.computeVertexNormals();
  const nr=g.attributes.normal,flip=nr.getY(0)<0;if(flip){for(let i=0;i<idx.length;i+=3){const t=idx[i];idx[i]=idx[i+1];idx[i+1]=t}g.setIndex(idx);g.computeVertexNormals()}
  for(let i=0;i<pos.length/3;i++){const y=pos[i*3+1],up=g.attributes.normal.getY(i),n=islNoise(pos[i*3]*.13,pos[i*3+2]*.13);c.copy(y<6?wood:rock).lerp(snow,islSmooth(F.capAt[0],F.capAt[1],up+(n-.5)*.35));if(y<ISL.sea+.25)c.copy(rock);col.push(c.r,c.g,c.b)}
  g.setAttribute('color',new T.Float32BufferAttribute(col,3));
  const land=new T.Mesh(g,new T.MeshStandardMaterial({vertexColors:true,roughness:1}));land.userData.keep=1;S.add(land);
  // the woods along the far shore
  if(F.city)gvCity(S,hh);
  const n=Math.round((hq?2600:520)*F.trees),cg=(()=>{const b=islBag();
    if(F.tree==='palm'){const t=new T.CylinderGeometry(.05,.08,1.6,5);t.translate(0,.8,0);islAdd(b,t,null,'#8a6a48');for(let i=0;i<6;i++){const q=new T.ConeGeometry(.16,.9,3);q.rotateX(1.95);q.translate(0,1.55,.42);q.rotateY(i*1.047);islAdd(b,q,null,F.cols[i%3])}return islMesh(b,null).geometry}
    if(F.tree==='round'){[[.5,.42,0,0],[.36,.62,.3,.12],[.33,.5,-.32,-.12]].forEach((k,i)=>{const q=new T.IcosahedronGeometry(k[0],1);q.scale(1,.86,1);q.translate(k[2],k[1],k[3]);islAdd(b,q,null,i?'#ffffff':'#dcdcdc','leaf')});return islMesh(b,null).geometry}[[.5,1,.55],[.38,.85,1.1],[.24,.7,1.6]].forEach((k,i)=>{const q=new T.ConeGeometry(k[0],k[1],6);q.translate(0,k[2],0);islAdd(b,q,null,F.cols[i])});return islMesh(b,null).geometry})();
  const im=new T.InstancedMesh(cg,new T.MeshStandardMaterial({vertexColors:true,roughness:1}),n);let k=0;
  for(let i=0;i<n*7&&k<n;i++){const a=a0+span*islHash(i,41),r=34+islHash(i,43)*islHash(i,47)*(F.tree==='round'?26:44),x=Math.cos(a)*r,z=Math.sin(a)*r,y=hh(x,z);if(y<ISL.sea+.35||y>(F.tree==='round'?6.5:9)||F.tree==='round'&&islNoise(x*.17+3,z*.17)<.47)continue;
    const s=(F.tree==='round'?.8:.62)+islHash(i,53)*.7;if(F.tree==='round')im.setColorAt(k,c.set(F.cols[Math.floor(islHash(i,61)*3)]).multiplyScalar(.85+islHash(i,67)*.3));
    im.setMatrixAt(k++,new T.Matrix4().compose(new T.Vector3(x,y-(F.tree==='fir'?.1:.25),z),new T.Quaternion(),new T.Vector3(s,s*(F.tree==='round'?1.08+islHash(i,59)*.3:1.05+islHash(i,59)*.5),s)))}
  im.count=k;im.userData.keep=1;im.frustumCulled=false;S.add(im);
  // a village over there, and the lanterns somebody let go
  for(let i=0;i<F.lights;i++){const a=Math.PI*1.25+(islHash(i,3)<.5?-1:1)*(.5+islHash(i,5)*.42),r=39+islHash(i,7)*5,x=Math.cos(a)*r,z=Math.sin(a)*r;grGlow(null,x,Math.max(ISL.sea,hh(x,z))+.5+islHash(i,9),z,1.5,'#ffb060',.2)}
  for(let i=0;i<(hq?F.lanterns:F.lanterns*.4);i++){const a=Math.PI*1.25+(islHash(i,13)-.5)*2.2,r=9+islHash(i,17)*30;grGlow(null,Math.cos(a)*r,islHash(i,19)*26,Math.sin(a)*r,.85+islHash(i,23)*.7,i%4?'#ffa04c':'#ffc878',.12,.16+islHash(i,29)*.14)}
  // lanterns set on the water
  for(let i=0,k=0;i<900&&k<(F.float||0)*(hq?1:.5);i++){const a=islHash(i,83)*6.283,r=5+islHash(i,89)*24,x=Math.cos(a)*r,z=Math.sin(a)*r,d=islDist(sh,x,z);if(d<.5||d>8)continue;k++;grGlow(null,x,ISL.sea+.12,z,.62,k%3?'#ffb060':'#ff8f5a',.25);if(hq)grGlow(null,x+.12,ISL.sea+.04,z+.12,1.1,'#a8562c',.4)}
}
function grSky(S){
  const T=OF3.T,u={uTop:{value:new T.Color('#171a4e')},uHor:{value:new T.Color('#e2908a')},uN:{value:.8},uT:ISL_FX.u.uT,uM:{value:new T.Vector3(-.905,.2,-.425).normalize()},uA:{value:GR.view.aurora},uS:{value:new T.Vector3(-.7,.1,-.7)},uSc:{value:new T.Color('#ffd0a0')},uG:{value:0},uK:{value:.5}};
  const m=new T.Mesh(new T.SphereGeometry(420,40,24),new T.ShaderMaterial({side:T.BackSide,depthWrite:false,depthTest:false,uniforms:u,
    vertexShader:'varying vec3 d;void main(){d=normalize(position);gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
    fragmentShader:`varying vec3 d;uniform vec3 uTop,uHor,uM,uS,uSc;uniform float uN,uT,uA,uG,uK;
      float h(vec3 p){return fract(sin(dot(p,vec3(12.9,78.2,45.1)))*43758.5);}
      float n(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h(vec3(i,1.)),h(vec3(i+vec2(1.,0.),1.)),f.x),mix(h(vec3(i+vec2(0.,1.),1.)),h(vec3(i+vec2(1.,1.),1.)),f.x),f.y);}
      void main(){vec3 v=normalize(d);float y=max(v.y,0.);
        vec3 c=mix(uHor,mix(uHor,uTop,.6),smoothstep(0.,.085,y));c=mix(c,uTop,smoothstep(.05,.2,y));
        float a=atan(v.x+v.z,v.x-v.z);
        float cl=n(vec2(a*7.,y*26.))*.6+n(vec2(a*17.+3.,y*60.))*.4;c=mix(c,uHor*1.12+.05,smoothstep(.52,.86,cl)*smoothstep(.16,.02,y)*.45);
        vec3 g=v*170.;float s=h(floor(g));vec3 f=fract(g)-.5;c+=uN*step(.9955,s)*smoothstep(.45,0.,length(f))*(.65+.35*sin(uT*2.+s*9e3))*smoothstep(.05,.13,y)*1.5;
        for(int i=0;i<3;i++){float k=float(i),w=(uA>1.5?.1:.125)+k*.045+.04*sin(a*3.+uT*.1+k*2.)+.02*sin(a*8.-uT*.16+k);float b=smoothstep(w-.01,w+.015,y)*exp(-max(0.,y-w)*13.);
          c+=uA*uN*b*(.72+.28*sin(a*19.+sin(a*6.+uT*.3)*3.))*mix(vec3(.1,.62,.5),vec3(.62,.26,.62),clamp((y-w)*6.,0.,1.))*.34;}
        // by day: the sun low over the far shore, and banks of cloud lit from its side
        float sd=max(dot(v,uS),0.);c+=uG*uSc*(pow(sd,9.)*.3+pow(sd,60.)*.34);
        vec2 cp=vec2(a*2.6+uT*.004,y*9.+a*.4);float fb=n(cp)*.5+n(cp*2.3+7.)*.27+n(cp*5.1+3.)*.15+n(cp*11.)*.08,cv=smoothstep(.5,.72,fb+uK*.14)*smoothstep(.015,.07,y)*smoothstep(.62,.2,y);
        float li=smoothstep(.04,-.05,n(cp+vec2(0.,.16))*.5+n(cp*2.3+vec2(7.,7.36))*.27-n(cp)*.5-n(cp*2.3+7.)*.27);c=mix(c,mix(mix(uHor,uTop,.38),mix(uSc,vec3(1.),.45),.35+.6*li),cv*uG*.72);
        c=mix(c,mix(uSc,vec3(1.,.97,.88),.7),smoothstep(.99962,.99978,sd)*min(1.,uG*1.6)*(1.-cv*.7));
        float md=dot(v,uM);c+=uN*(vec3(1.,.94,.86)*smoothstep(.99935,.99955,md)*(1.-.16*h(floor(v*150.)))+vec3(.62,.46,.56)*pow(max(md,0.),90.)*.5);
        gl_FragColor=vec4(c,1.);
        #include <colorspace_fragment>
      }`}));
  m.frustumCulled=false;m.renderOrder=-10;m.userData.keep=1;S.add(m);GR.sky=m;
}
/* Every lamp, candle, bulb and lantern: one set of soft points, bright at night and faint by day. */
function grLamps(S){
  const T=OF3.T,G=GR.glow,P=[],C=[],D=[];G.forEach((g,i)=>{P.push(g[0],g[1],g[2]);C.push(g[4].r,g[4].g,g[4].b);D.push(g[3],g[5],islHash(i,7)*6.28,g[6])});
  const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(P,3));g.setAttribute('col',new T.Float32BufferAttribute(C,3));g.setAttribute('d',new T.Float32BufferAttribute(D,4));
  const uS={value:900},uN={value:1},m=new T.Points(g,new T.ShaderMaterial({transparent:true,depthWrite:false,blending:T.AdditiveBlending,uniforms:{uT:ISL_FX.u.uT,uS,uN},
    vertexShader:`uniform float uT,uS,uN;attribute vec3 col;attribute vec4 d;varying vec3 c;void main(){vec3 p=position;float f=1.-d.y*.5+d.y*.5*sin(uT*(3.+d.z)+d.z*9.)*sin(uT*1.7+d.z*3.);
      if(d.w>0.){p.y=mod(p.y+uT*d.w,28.);p.x+=sin(uT*.2+d.z)*1.2;f*=smoothstep(0.,3.,p.y)*(1.-smoothstep(20.,28.,p.y));}
      vec4 v=modelViewMatrix*vec4(p,1.);v.xyz*=1.-.12/max(1.,-v.z);c=col*f*uN;gl_Position=projectionMatrix*v;gl_PointSize=min(420.,max(1.5,uS*d.x/max(.6,-v.z)));}`,
    fragmentShader:'varying vec3 c;void main(){float r=length(gl_PointCoord-.5)*2.;float a=pow(max(0.,1.-r),2.6)*.7+pow(max(0.,1.-r*3.2),2.)*.7;gl_FragColor=vec4(c*a,1.);}'}));
  m.frustumCulled=false;m.renderOrder=5;m.userData.keep=1;S.add(m);GR.pts={uS,uN};
}
/* Warm light lying on the snow under lamps and windows. */
function grPools(S,top){
  if(!OF3.hq||!GR.pools.length)return;const T=OF3.T,g=new T.PlaneGeometry(1,1);g.rotateX(-Math.PI/2);
  const im=new T.InstancedMesh(g,new T.MeshBasicMaterial({map:of3Glow(),color:GR.view.warm,transparent:true,blending:T.AdditiveBlending,depthWrite:false,opacity:.5}),GR.pools.length),c=new T.Color();
  GR.pools.forEach((p,i)=>{im.setMatrixAt(i,new T.Matrix4().compose(new T.Vector3(p[0],top+.03+p[1]+i*.0004,p[2]),new T.Quaternion(),new T.Vector3(p[3],1,p[3])));im.setColorAt(i,c.setScalar(p[4]))});
  im.frustumCulled=false;im.renderOrder=3;im.userData.keep=1;S.add(im);GR.pool=im;
}

/* ---------------- the build, in the order islWorld asks ---------------- */
/* Stone walls round the town, standing over the water: the citadel, and the castle seen from in front. */
function grWalled(){return !!(ISL.SET&&ISL.SET.grand&&(ISL.set==='citadel'||ISL.set==='castle'))}
function grBegin(){
  const T=OF3.T;if(TR.rt)trFree();Object.assign(GR,{view:ISL.SET.grand?gvOf(ISL.SET):null,turn:[],drift:[],beam:null,glow:[],pools:[],panes:[],sky:null,pts:null,pool:null,ember:null,fog:null,lit:islBag()});
  OF3.r.toneMappingExposure=ISL.SET.grand?1.16:1.05;ISL.sea=grWalled()?-2.1:-.22;ISL_FX.u.uSea.value=grWalled()?ISL.sea+.25:0;
  GR.arch=ISL.SET.grand?gvKit(ISL.SET.house).arch:'point';if(GR.view)GR_PALE=GR.view.pale;
  if(!ISL.SET.grand)return;
  if(trOn())trBegin();
  GR.win=new T.MeshBasicMaterial({map:GR.view.real?trWinTex():grWinTex(),side:T.DoubleSide,toneMapped:false});
  GR.litM=new T.MeshBasicMaterial({vertexColors:true,side:T.DoubleSide,toneMapped:false});
  OF3.scene.fog=new T.FogExp2('#8a5a86',.0098);
}
function grPlace(S,bag,sh,top){
  if(sh.crag&&sh.crag.a)return trPlace(S,bag,sh,top);
  const P=GR.view,c=sh.crag,y=top+c.rise-.05;if(sh.walled)grWall(bag,sh,top);
  const put=GV_PIECE[ISL.SET.view];if(put){put(S,bag,islM(c.x,y,c.z,Math.PI/4).multiply(new OF3.T.Matrix4().makeScale(GV_BIG,GV_BIG,GV_BIG)),GR.panes,islSet(),y,sh);[[0,3.4,3.2],[-3.2,2.8,2.6],[3.2,2.8,2.6]].forEach(p=>{const v=new OF3.T.Vector3(p[0],0,p[1]).applyMatrix4(islM(c.x,y,c.z,Math.PI/4));grPool(v.x,c.rise+.03,v.z,p[2],.7)})}
  else grCastle(S,bag,sh,top);
  if(P.bridge&&sh.walled)grBridge(bag,sh,top);
}
function grEnd(S,sh,top){
  if(trOn()&&TR.u)return trEnd(S,sh,top);
  S.add(grPanes(GR.panes));if(GR.lit.pos.length)S.add(grLitMesh(GR.lit));
  grSky(S);grFar(S,sh);gvPetals(S,GR.view);grLamps(S);grPools(S,top);
  if(OF3.hq){GR.warm=[[0,2.2,0,16],[sh.crag.x+TG_F[0]*3.4,3.6,sh.crag.z+TG_F[1]*3.4,22]].map(p=>{const l=new OF3.T.PointLight(GR.view.warm,0,13,1.7);l.position.set(p[0],p[1],p[2]);l.userData={full:p[3]};S.add(l);return l})}else GR.warm=[];
}
/* Snow that is in the colours, for a picture drawn without the surface shader. */
function grFrost(bag){
  if(OF3.hq||!ISL.SET||!ISL.SET.grand||!GR.view.snow||islWeather()!=='snow'&&!GR.view.real)return;
  bag.pos.forEach((p,i)=>{const n=bag.nrm[i],c=bag.col[i],k=bag.k[i];for(let j=0;j<k.length;j++){const up=n[j*3+1];if(up<.42||p[j*3+1]<-.15&&k[j]===1)continue;
    let s=islSmooth(.42,.72,up)*(k[j]===2?.7:.92);if(k[j]===1&&c[j*3+1]-c[j*3]<.02)s*=.3;
    c[j*3]+=(.8-c[j*3])*s;c[j*3+1]+=(.85-c[j*3+1])*s;c[j*3+2]+=(.95-c[j*3+2])*s}});
}
/* The hour, for everything this file drew. */
function grLight(night,top,hor){
  if(!grOn()||!GR.sky)return;const T=OF3.T,u=GR.sky.material.uniforms,on=islSmooth(.1,.6,night);
  u.uTop.value.copy(top);u.uHor.value.copy(hor);u.uN.value=islSmooth(.35,.9,night);
  {const L=ISL.lights,sx=L?(L.sun.position.x-(L.off?L.off[0]:0)-(L.sun.position.z-(L.off?L.off[1]:0)))/1.4142/L.span:0,el=Math.max(0,Math.sin((islHour()-6)/12*Math.PI)),k=Math.max(-.42,Math.min(.42,sx*.42));
   u.uS.value.set(-.7071+k*.7071,.05+.34*el,-.7071-k*.7071).normalize();if(L)u.uSc.value.copy(L.sun.color);u.uG.value=1-islSmooth(.3,.92,night)}
  const fog=hor.clone().lerp(top,.5);OF3.scene.fog.color.copy(fog);if(GR.fog)GR.fog.uFogC.value.copy(fog);
  GR.win.color.set('#5b6c8c').lerp(new T.Color('#ffffff'),on);GR.litM.color.set('#a9b8b4').lerp(new T.Color('#ffffff'),on);
  GR.pts.uN.value=.1+on*.9;if(GR.pool)GR.pool.material.opacity=on*.62;if(GR.ember)GR.ember.material.emissiveIntensity=.5+on*2.6;
  GR.warm.forEach(l=>l.intensity=l.userData.full*on);
  if(trOn()&&TR.u)trLight(night);
}
