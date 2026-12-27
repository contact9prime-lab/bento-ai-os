/* Walking in the Town: down to the street, and wherever you like.

   Asked for as "I am not able to move in the city like free move". From above you can turn it and move over
   it (24tm). Here you stand in it: at the height of the people who live there, between the houses, in and out
   of the rooms.

   - **Arrow keys or W A S D walk**, a drag looks round, a tap walks to that spot. Q and E turn. Shift walks
     faster. The wheel, or Up and Down, lifts you over the roofs. On a touch screen a stick stands under the
     left thumb. Esc or Done puts you back where you were looking from.
   - **Walls stop you and you slide along them** (wkGrid): one coarse plan of what stands at body height,
     worked out from the drawn town when you arrive, so an archway is open and a new building needs no row
     here. Water stops you, and a bridge carries you over it.
   - **A building opens when you step up to it** (islShellWant), and you can go in.
   - It is a way of looking. Nothing it does starts work, moves an agent or is saved.

   Approvals and messages lie above it, as they do over the game. GUI and SUI, a laptop or a phone.
   TUI: a terminal has no street to stand in. */
var WK={on:false,x:0,z:0,a:0,p:0,up:0,lift:0,eye:0,keys:{},ptr:{},stick:null,to:null,grid:null,room:'',el:null,was:null,moving:false,in:0,back:null,sky:null,side:1,air:false};
var WK_BIN=.055;                               // how finely heights are told apart, 32 of them round the level of the street
var WK_EYE=.6,WK_R=.11,WK_CELL=.12,WK_FAR=13,WK_FOV=58;
function wkCan(){return typeof tgCanPlay==='function'&&tgCanPlay()&&!!ISL.height}

/* ---------------- what stands in the way ---------------- */
/* Which cells of the town are taken at body height, and how high each one reaches. Everything that is drawn is asked,
   but for what you see through, what lies flat, the sky, and the walls that open for you. */
function wkGrid(){
  const T=OF3.T,n=Math.ceil(WK_FAR*2/WK_CELL),N=n*n,wall=new Uint8Array(N),top=new Float32Array(N),floor=new Float32Array(N),land=new Float32Array(N),bits=new Uint32Array(N),low=Math.max(ISL.sea,ISL.top-.75)-.05;
  for(let j=0;j<n;j++)for(let i=0;i<n;i++)land[j*n+i]=top[j*n+i]=ISL.height((i+.5)*WK_CELL-WK_FAR,(j+.5)*WK_CELL-WK_FAR);
  const skip=new Set();(ISL.shells||[]).forEach(s=>[s.wg,s.rm].forEach(g=>g&&g.traverse(o=>skip.add(o))));
  const a=new T.Vector3(),b=new T.Vector3(),c=new T.Vector3(),M2=new T.Matrix4(),mark=(x,y,z)=>{const i=Math.floor((x+WK_FAR)/WK_CELL),j=Math.floor((z+WK_FAR)/WK_CELL);if(i<0||j<0||i>=n||j>=n)return;const k=j*n+i;if(y>top[k])top[k]=y;const q=Math.floor((y-low)/WK_BIN);if(q>=0&&q<32)bits[k]|=1<<q};
  OF3.scene.updateMatrixWorld();
  OF3.scene.traverseVisible(o=>{
    const m=o.material,g=o.geometry;if(!o.isMesh||skip.has(o)||!g||!g.attributes.position||Array.isArray(m)||m.transparent||m.isShaderMaterial||o===GR.sky)return;
    if(!g.boundingBox)g.computeBoundingBox();if(!g.boundingSphere)g.computeBoundingSphere();
    // a tree is a trunk: something planted many times over stands in one spot
    if(o.isInstancedMesh){const h=g.boundingBox.max.y;if(h<=0)return;for(let i=0;i<o.count;i++){o.getMatrixAt(i,M2);a.setFromMatrixPosition(M2);b.setFromMatrixScale(M2);if(h*b.y<.55||Math.hypot(a.x,a.z)>WK_FAR)continue;for(let y=0;y<.8;y+=WK_BIN)mark(a.x,a.y+y,a.z)}return}
    if(g.boundingSphere.radius>60)return;
    const p=g.attributes.position,ix=g.index,cnt=(ix?ix.count:p.count)/3,M=o.matrixWorld,at=(v,i)=>v.fromBufferAttribute(p,ix?ix.getX(i):i).applyMatrix4(M);
    for(let t=0;t<cnt;t++){
      at(a,t*3);at(b,t*3+1);at(c,t*3+2);const lo=Math.min(a.y,b.y,c.y),hi=Math.max(a.y,b.y,c.y);if(hi<low||lo>ISL.top+9)continue;
      if(Math.min(Math.abs(a.x),Math.abs(b.x),Math.abs(c.x))>WK_FAR||Math.min(Math.abs(a.z),Math.abs(b.z),Math.abs(c.z))>WK_FAR)continue;
      const L=Math.max(a.distanceTo(b),b.distanceTo(c),c.distanceTo(a)),s=Math.max(1,Math.min(60,Math.ceil(L/(WK_CELL*.8))));
      for(let u=0;u<=s;u++)for(let v=0;v<=s-u;v++){const f=u/s,q=v/s,w=1-f-q;mark(a.x*w+b.x*f+c.x*q,a.y*w+b.y*f+c.y*q,a.z*w+b.z*f+c.z*q)}
    }});
  // a bench or a hedge is stepped over; the floor of each cell is the ground, or over the water the deck of a bridge. Nothing to stand on is as good as a wall.
  for(let k=0;k<N;k++){
    let y=land[k];if(y<ISL.sea+.06){y=-1e9;for(let q=Math.min(31,Math.floor((ISL.top+.3-low)/WK_BIN));q>1;q--)if(bits[k]>>>q&1){y=low+(q+1)*WK_BIN;break}}
    if(y<-1e8){wall[k]=1;floor[k]=ISL.sea+.03;continue}
    floor[k]=y;for(let q=0;q<32;q++)if(bits[k]>>>q&1){const h=low+(q+.5)*WK_BIN-y;if(h>.27&&h<.7){wall[k]=1;break}}
  }
  return {n,wall,top,floor};
}
/* what you stand on at a point: the ground, or a bridge */
function wkLand(x,z){const k=wkCell(x,z),h=ISL.height(x,z);return h>ISL.sea+.06||k<0?Math.max(h,ISL.sea+.03):WK.grid.floor[k]}
function wkCell(x,z){const g=WK.grid,i=Math.floor((x+WK_FAR)/WK_CELL),j=Math.floor((z+WK_FAR)/WK_CELL);return !g||i<0||j<0||i>=g.n||j>=g.n?-1:j*g.n+i}
function wkShut(x,z){
  if(Math.hypot(x,z)>WK_FAR-.8)return true;if(WK.lift>.45)return false;if(Math.hypot(x,z)<1.2)return true;   // the fountain
  for(const[dx,dz]of[[WK_R,0],[-WK_R,0],[0,WK_R],[0,-WK_R]]){const k=wkCell(x+dx,z+dz);if(k>=0&&WK.grid.wall[k])return true}
  return false;
}
/* the nearest place to a point where somebody can stand */
function wkOpen(x,z,land){for(let i=0;i<900;i++){const a=i*2.4,r=.09*Math.sqrt(i),X=x+Math.cos(a)*r,Z=z+Math.sin(a)*r;if(!wkShut(X,Z)&&(!land||ISL.height(X,Z)>ISL.top-.3))return {x:X,z:Z}}return {x,z}}
/* a step, sliding along what is in the way. False when there was no way at all. */
function wkStep(dx,dz){
  const stuck=wkShut(WK.x,WK.z),ok=(x,z)=>!wkShut(x,z)||stuck&&Math.hypot(x,z)<WK_FAR-.8;
  if(ok(WK.x+dx,WK.z+dz)){WK.x+=dx;WK.z+=dz;return true}
  // round it, on the side you were already going
  for(const g of[WK.side||1,-(WK.side||1)])for(const t of[.35,.7,1.05,1.35,1.57,1.85]){const c=Math.cos(t*g),n=Math.sin(t*g),x=(dx*c-dz*n)*(.35+.65*Math.max(0,c)),z=(dx*n+dz*c)*(.35+.65*Math.max(0,c));if(ok(WK.x+x,WK.z+z)){WK.x+=x;WK.z+=z;WK.side=g;return true}}
  return false;
}

/* ---------------- the eye ---------------- */
/* From above, a plain town shows only sea and land behind it. From the street there is a sky, so it gets one: the
   colours are the hour's own (islLight), with a few clouds going by. A town with a far shore has its own (grSky). */
function wkSky(){
  if(GR.sky||!OF3.scene||!ISL.air)return;const T=OF3.T;
  if(!WK.sky||WK.sky.parent!==OF3.scene){
    WK.sky=new T.Mesh(new T.SphereGeometry(420,24,14),new T.ShaderMaterial({side:T.BackSide,depthWrite:false,depthTest:false,fog:false,uniforms:{uTop:{value:new T.Color()},uHor:{value:new T.Color()},uN:{value:0},uT:ISL_FX.u.uT,uC:ISL_FX.u.uCover},
      vertexShader:'varying vec3 d;void main(){d=normalize(position);gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
      fragmentShader:`varying vec3 d;uniform vec3 uTop,uHor;uniform float uN,uT,uC;
        float h(vec2 p){return fract(sin(dot(p,vec2(12.9,78.2)))*43758.5);}
        float n(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h(i),h(i+vec2(1.,0.)),f.x),mix(h(i+vec2(0.,1.)),h(i+vec2(1.,1.)),f.x),f.y);}
        void main(){vec3 v=normalize(d);float y=max(v.y,0.);vec3 c=mix(uHor,uTop,smoothstep(0.,.42,y));
          vec2 p=v.xz/(y+.16)*1.5+vec2(uT*.006,0.);float f=n(p)*.5+n(p*2.1+5.)*.28+n(p*4.6+9.)*.14+n(p*9.7)*.08,k=smoothstep(.52-uC*.3,.78-uC*.2,f)*smoothstep(.02,.16,y);
          c=mix(c,mix(vec3(1.),uTop*1.5+.05,uN),k*mix(.8,.35,uN));
          vec2 s=v.xz/(y+.4)*60.;c+=uN*(1.-k)*step(.992,h(floor(s)))*smoothstep(.4,0.,length(fract(s)-.5))*smoothstep(.05,.2,y);
          gl_FragColor=vec4(c,1.);
          #include <colorspace_fragment>
        }`}));
    WK.sky.frustumCulled=false;WK.sky.renderOrder=-10;WK.sky.userData.keep=1;OF3.scene.add(WK.sky)}
  const u=WK.sky.material.uniforms;u.uTop.value.copy(ISL.air.top);u.uHor.value.copy(ISL.air.hor);u.uN.value=islSmooth(.4,.95,ISL.night||0);WK.sky.position.copy(OF3.cam.position);
}
function wkSkyOff(){if(!WK.sky)return;if(WK.sky.parent)WK.sky.parent.remove(WK.sky);WK.sky.geometry.dispose();WK.sky.material.dispose();WK.sky=null}
function wkFrame(){
  const T=OF3.T;if(!OF3.cam||!OF3.cam.isPerspectiveCamera)OF3.cam=new T.PerspectiveCamera(WK_FOV,1,.04,900);
  const c=OF3.cam,k=1-Math.pow(1-Math.min(1,WK.in),3),pitch=WK.p-(1-k)*.62-Math.min(.5,WK.lift*.13),y=WK.eye+(1-k)*5.4,back=(1-k)*6,cp=Math.cos(pitch);
  c.fov=OF3.cw<OF3.ch?WK_FOV+14:WK_FOV;c.aspect=OF3.cw/Math.max(1,OF3.ch);c.near=.04;c.far=900;if(c.view)c.clearViewOffset();
  c.position.set(WK.x+Math.sin(WK.a)*back,y,WK.z+Math.cos(WK.a)*back);
  c.lookAt(c.position.x-Math.sin(WK.a)*cp,c.position.y+Math.sin(pitch),c.position.z-Math.cos(WK.a)*cp);
  if(GR.pts)GR.pts.uS.value=OF3.ch*OF3.r.getPixelRatio()/(2*Math.tan(c.fov*Math.PI/360));if(GR.sky)GR.sky.position.copy(c.position);wkSky();
  if(OF3.scene&&OF3.scene.fog){OF3.scene.fog.density=.0098*(GR.view?GR.view.fog:1);if(GR.fog)GR.fog.uFogD.value=OF3.scene.fog.density}
  c.updateProjectionMatrix();c.updateMatrixWorld();OF3.view={x:WK.x,z:WK.z,h:2.4};OF3.dirty=true;
}
function wkBusy(){return WK.on&&(WK.moving||WK.in<1||!!Object.keys(WK.ptr).length)}
/* every frame, from tuTick */
function wkTick(dt){
  if(!WK.on)return;const k=WK.keys,was=WK.x+WK.z*7+WK.a*13+WK.p*17+WK.eye*19;
  if(WK.in<1)WK.in=OFFICE.static?1:Math.min(1,WK.in+dt/1.25);
  let f=(k.f?1:0)-(k.b?1:0),s=(k.r?1:0)-(k.l?1:0);const st=WK.stick;if(st){f-=st.y;s+=st.x}
  const turn=(k.tl?1:0)-(k.tr?1:0);if(turn)WK.a+=turn*dt*1.7;
  if(f||s)WK.to=null;
  if(WK.to){const dx=WK.to.x-WK.x,dz=WK.to.z-WK.z,d=Math.hypot(dx,dz);
    if(d<.08)WK.to=null;else{const v=Math.min(d,1.9*dt),at=WK.x+WK.z;if(!wkStep(dx/d*v,dz/d*v)||Math.abs(WK.x+WK.z-at)<v*.04&&(WK.to.n=(WK.to.n||0)+1)>12)WK.to=null}}
  const m=Math.hypot(f,s);
  if(m>.05){const v=(k.fast?3.4:1.7)*(1+WK.lift*.5)*Math.min(1,m)*dt/m,sn=Math.sin(WK.a),cs=Math.cos(WK.a);wkStep((-sn*f+cs*s)*v,(-cs*f-sn*s)*v)}
  const lift=(k.up?1:0)-(k.dn?1:0);if(lift)WK.up=Math.max(0,Math.min(6,WK.up+lift*dt*2.6));
  WK.lift+=(WK.up-WK.lift)*(1-Math.exp(-dt*7));if(Math.abs(WK.up-WK.lift)<.002)WK.lift=WK.up;
  // coming down on a roof or over the water sets you beside it
  if(WK.lift<.46&&WK.air&&wkShut(WK.x,WK.z)){const o=wkOpen(WK.x,WK.z);WK.x=o.x;WK.z=o.z}WK.air=WK.lift>=.46;
  // the ground, or the roof when you are over one
  const c=wkCell(WK.x,WK.z),g=wkLand(WK.x,WK.z)+WK_EYE+WK.lift,y=WK.lift>.45&&c>=0?Math.max(g,WK.grid.top[c]+.25):g;
  WK.eye=WK.eye?WK.eye+(y-WK.eye)*(1-Math.exp(-dt*10)):y;if(Math.abs(y-WK.eye)<.001)WK.eye=y;
  WK.moving=Math.abs(WK.x+WK.z*7+WK.a*13+WK.p*17+WK.eye*19-was)>1e-5;
  // the building you stand at opens
  const U=OF3_U,L=OFFICE.L.rooms||[];let best='',bd=.62;L.forEach(r=>{const dx=Math.max(r.x/U-WK.x,0,WK.x-(r.x+r.w)/U),dz=Math.max(r.y/U-WK.z,0,WK.z-(r.y+r.h)/U),d=Math.hypot(dx,dz);if(d<bd){bd=d;best=r.kind+':'+r.name}});
  if(best!==WK.room){WK.room=best;const r=L.find(q=>q.kind+':'+q.name===best),w=WK.el&&WK.el.querySelector('.twk-at');if(w){w.textContent=r?r.label||r.name:'';w.hidden=!r}}
  wkFrame();
}

/* ---------------- in and out ---------------- */
async function wkOpenTown(){
  if(WK.on||TG.on||TT.on)return;if(!await tgBring('walk in it'))return;if(TW.el)twClose();
  if(!wkCan()){toast('The Town needs 3D graphics, and this screen has none.',{kind:'warn'});return}
  WK.was={view:{...OF3.view},yaw:OF3.yaw||0,tilt:OF3.tilt||0,free:TU.free,focus:OF3.focus,mine:OF3.userMoved};WK.back=document.activeElement;
  WK.grid=wkGrid();
  // you come down on the side you were looking from, facing past the fountain
  const w0=!!OF3.focus,d=of3Basis(OF3.view.h).d,m=TU.free||OF3.focus?{x:OF3.view.x,z:OF3.view.z}:{x:0,z:0},q=Math.hypot(d.x,d.z)||1,r=TU.free||OF3.focus?1.1:2.6,at=wkOpen(m.x+d.x/q*r,m.z+d.z/q*r,true);
  Object.assign(WK,{on:true,x:at.x,z:at.z,a:Math.atan2(d.x,d.z)-(TU.free||w0?0:.4),p:.02,up:0,lift:0,eye:0,keys:{},ptr:{},stick:null,to:null,room:'',in:OFFICE.static?1:0});
  if(OF3.focus)of3Focus(null);OF3.anim=null;OF3.follow='';OF3.userMoved=true;OF3.yaw=0;OF3.tilt=0;TU.v=0;TU.want=null;
  document.body.classList.add('twk-on');wkHud();addEventListener('keydown',wkKey,true);addEventListener('keyup',wkKeyUp,true);addEventListener('blur',wkLet);officeKick();
}
function wkClose(quiet){
  if(!WK.on)return;const w=WK.was||{};WK.on=false;WK.grid=null;WK.room='';wkSkyOff();
  removeEventListener('keydown',wkKey,true);removeEventListener('keyup',wkKeyUp,true);removeEventListener('blur',wkLet);
  if(WK.el)WK.el.remove();WK.el=null;document.body.classList.remove('twk-on');
  if(quiet||!OF3.scene)return;
  OF3.yaw=w.yaw||0;OF3.tilt=w.tilt||0;TU.free=!!w.free;OF3.userMoved=!!w.mine;OF3.anim=null;OF3.padSig=of3PadSig();OF3.fit=tuFront(of3FitView);of3Frame(w.free&&w.view?w.view:tuFit(OF3.yaw));officeKick();
  if(WK.back&&WK.back.isConnected&&WK.back.focus)WK.back.focus();
}
function wkLet(){WK.keys={};WK.ptr={};WK.stick=null}
var WK_KEYS={ArrowUp:'f',ArrowDown:'b',ArrowLeft:'l',ArrowRight:'r',KeyW:'f',KeyS:'b',KeyA:'l',KeyD:'r',KeyQ:'tl',KeyE:'tr',PageUp:'up',PageDown:'dn',KeyR:'up',KeyF:'dn'};
function wkKey(e){
  if(e.ctrlKey||e.metaKey||e.altKey||document.body.classList.contains('has-win')||e.target&&e.target.closest&&e.target.closest('input,textarea,select,[contenteditable],.dlg-scrim,.ap-float'))return;
  if(e.key==='Escape'){e.preventDefault();e.stopPropagation();return wkClose()}
  WK.keys.fast=e.shiftKey;const k=WK_KEYS[e.code];if(!k)return;e.preventDefault();e.stopPropagation();WK.keys[k]=true;officeKick();
}
function wkKeyUp(e){WK.keys.fast=e.shiftKey;const k=WK_KEYS[e.code];if(k)WK.keys[k]=false}
function wkHud(){
  const full=of3HQ(),touch=matchMedia('(pointer:coarse)').matches,host=full?document.body:OF3.ui.parentElement,e=WK.el=tgE('section','twk'+(full?' full':''),null,{'aria-label':'Walking in the town'});
  const pad=tgE('div','twk-pad'),head=tgE('div','twk-head'),bar=tgE('div','twk-bar');
  head.append(tgE('b','twk-at','',{hidden:''}),tgE('span','twk-tip',touch?'Drag to look. Tap a spot to walk there.':'Arrow keys walk, a drag looks round. Click a spot to walk there.'));
  const hold=(t,label,k)=>{const b=tgE('button','tw-b twk-b',t,{type:'button','aria-label':label,title:label}),set=v=>ev=>{ev.stopPropagation();WK.keys[k]=v;officeKick()};b.onpointerdown=ev=>{try{b.setPointerCapture(ev.pointerId)}catch(x){}set(true)(ev)};b.onpointerup=b.onpointercancel=b.onlostpointercapture=set(false);
    b.onkeydown=ev=>{if(ev.key==='Enter'||ev.key===' '){ev.preventDefault();set(true)(ev)}};b.onkeyup=set(false);return b};
  const done=tgE('button','tw-b pri twk-done','Done',{type:'button'});done.onclick=()=>wkClose();
  bar.append(hold('⟲','Turn left','tl'),hold('⟳','Turn right','tr'),hold('▲ Up','Go up over the roofs','up'),hold('▼ Down','Come back down','dn'),done);
  e.append(pad,head,bar);if(touch)e.append(wkStickEl());
  pad.onpointerdown=ev=>{if(ev.button>0)return;try{pad.setPointerCapture(ev.pointerId)}catch(x){}WK.ptr[ev.pointerId]={x:ev.clientX,y:ev.clientY,X:ev.clientX,Y:ev.clientY,on:false};officeKick()};
  pad.onpointermove=ev=>{const p=WK.ptr[ev.pointerId];if(!p)return;const dx=ev.clientX-p.x,dy=ev.clientY-p.y;if(!p.on&&Math.hypot(ev.clientX-p.X,ev.clientY-p.Y)<5)return;p.on=true;p.x=ev.clientX;p.y=ev.clientY;const k=WK_FOV*Math.PI/180/Math.max(1,innerHeight)*1.25;WK.a+=dx*k;WK.p=Math.max(-1.1,Math.min(1,WK.p+dy*k));officeKick()};
  pad.onpointerup=ev=>{const p=WK.ptr[ev.pointerId];delete WK.ptr[ev.pointerId];if(p&&!p.on)wkGoTo(ev.clientX,ev.clientY)};pad.onpointercancel=ev=>{delete WK.ptr[ev.pointerId]};
  pad.addEventListener('wheel',ev=>{ev.preventDefault();ev.stopPropagation();WK.up=Math.max(0,Math.min(6,WK.up+Math.max(-60,Math.min(60,ev.deltaY))*.006));officeKick()},{passive:false});
  host.append(e);
}
/* a tap on the ground is a place to walk to */
function wkGoTo(cx,cy){
  const T=OF3.T,r=OF3.cv.getBoundingClientRect(),ray=new T.Raycaster(),p=new T.Vector3();ray.setFromCamera(new T.Vector2((cx-r.left)/r.width*2-1,1-(cy-r.top)/r.height*2),OF3.cam);
  const far=6,hit=ray.ray.intersectPlane(new T.Plane(new T.Vector3(0,1,0),-wkLand(WK.x,WK.z)),p),d=hit?Math.hypot(p.x-WK.x,p.z-WK.z):1e9,v=ray.ray.direction,q=Math.hypot(v.x,v.z)||1;
  WK.to=d<far?{x:p.x,z:p.z}:{x:WK.x+v.x/q*far*.6,z:WK.z+v.z/q*far*.6};officeKick();
}
/* the stick under a thumb: how far it is pushed is how fast you go */
function wkStickEl(){
  const s=tgE('div','twk-stick',null,{role:'group','aria-label':'Walk'}),n=tgE('i');s.append(n);
  const mv=ev=>{const r=s.getBoundingClientRect(),R=r.width/2,x=(ev.clientX-r.left-R)/R,y=(ev.clientY-r.top-R)/R,d=Math.max(1,Math.hypot(x,y));WK.stick={x:x/d,y:y/d};n.style.transform=`translate(${x/d*R*.55}px,${y/d*R*.55}px)`;officeKick()},off=()=>{WK.stick=null;n.style.transform=''};
  s.onpointerdown=ev=>{ev.stopPropagation();try{s.setPointerCapture(ev.pointerId)}catch(x){}mv(ev)};s.onpointermove=ev=>{if(WK.stick)mv(ev)};s.onpointerup=s.onpointercancel=off;return s;
}
