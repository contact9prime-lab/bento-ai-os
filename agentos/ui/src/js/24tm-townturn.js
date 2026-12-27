/* Turning the Town: walk round it, look down on it, come closer, and never wait for it.

   Asked for as "I am not able to rotate on the town and the experience of the town is a bit slow … I
   don't want the town to change". So nothing here changes what stands: it is where you look from, and
   when a picture is drawn.

   - **Drag turns it** while the whole of it is in view: left and right walks round the town, up and down looks
     from lower or higher. A trackpad or a wheel comes closer to what is under the pointer, and from there a drag
     moves you over the town, the ground staying under your hand. Shift swaps the two. The arrow keys move you
     over it as well. On a touch screen two fingers come closer and turn. Walk is 24tn. ⟲ and ⟳ do it for a keyboard and
     a screen reader, Q and E while playing or editing. ⤢ is the way back to the front.
   - **The town stays in the picture.** It is not round, so a turn asks for the frame that fits it at each
     side (tuFit) and glides between them. Closer in, it turns round what you are looking at.
   - **Going inside a room comes round to the front**, because rooms are open on that side.
   - **Every picture that is drawn is worth drawing** (tuEvery, tuShadow). Sixty a second while something
     is handled or walking, thirty for the water, and the shadows only when something that throws one
     moved: they were a third of every frame. A graphics card that can't keep up gets a softer picture
     while it is turned and the sharp one back as it stops, never a changed town.

   What is asked of islBuild and the thumbnails is the front (of3Basis(h, true)), or a turn would lay the
   houses out again. GUI and SUI. TUI: a terminal has no picture to turn. */
var TU={keys:{},v:0,want:null,ptr:{},grab:null,pinch:null,free:false,fits:{},sig:'',at:0,slow:0,soft:1,shAt:0,shSig:'',shOn:false};
var TU_LOW=.3,TU_HIGH=2.4,TU_N=16;           // how low and high you may look from, and how many sides are measured
function tuOn(){return !!(OF3.island&&OF3.scene&&OF3.view&&OFFICE.L)}
function tuReset(){if(typeof wkClose==='function')wkClose(true);TU.keys={};Object.assign(TU,{v:0,want:null,ptr:{},grab:null,pinch:null,free:false,fits:{},sig:'',slow:0,soft:1,shSig:''});OF3.yaw=0;OF3.tilt=0}
function tuSpin(p,a){const c=Math.cos(a),s=Math.sin(a);return {x:p.x*c-p.z*s,z:p.x*s+p.z*c,h:p.h}}
/* how far round from the front you stand: 0 there, 1 from the side on. A town with a far shore is seen from a little higher there. */
function tuSide(){const y=Math.abs(Math.atan2(Math.sin(OF3.yaw||0),Math.cos(OF3.yaw||0)));return islSmooth(.45,1.15,y)}
/* the direction you look from, turned: called by of3Basis */
function tuDir(d){
  const y=OF3.yaw||0,t=OF3.tilt||0;if(!OF3.island||(!y&&!t))return d;
  const q=tuSpin({x:d[0],z:d[2]},y);const up=d[1]+(typeof grOn==='function'&&grOn()?tuSide()*.34:0);return [q.x,t?Math.max(TU_LOW,Math.min(TU_HIGH,up+t)):up,q.z];
}
/* something worked out as if you stood at the front */
function tuFront(fn){const y=OF3.yaw,t=OF3.tilt;OF3.yaw=0;OF3.tilt=0;try{return fn()}finally{OF3.yaw=y;OF3.tilt=t}}
/* The view that fits the whole town from this side. */
function tuFit(yaw){
  const sig=[OF3.sig.length,OF3.cw,OF3.ch,of3PadSig(),OF3.fit&&OF3.fit.h].join();if(sig!==TU.sig){TU.sig=sig;TU.fits={}}
  const step=Math.PI*2/TU_N,k=((yaw/step)%TU_N+TU_N)%TU_N,i=Math.floor(k),f=k-i;
  const at=n=>{n%=TU_N;if(TU.fits[n])return TU.fits[n];if(!n&&OF3.fit&&!OF3.yaw)return TU.fits[0]={...OF3.fit};
    const y=OF3.yaw,t=OF3.tilt;OF3.yaw=n*step;OF3.tilt=0;try{return TU.fits[n]=tuSpin(of3FitView(),-n*step)}finally{OF3.yaw=y;OF3.tilt=t}};
  const a=at(i),b=at(i+1),m=q=>a[q]+(b[q]-a[q])*f;
  return tuSpin({x:m('x'),z:m('z'),h:m('h')},yaw);
}
function tuWhole(){return !TU.free&&!OF3.focus&&!OF3.follow&&!(typeof TG==='object'&&TG.on)}
/* The ground under a point of the picture, in the picture's own pixels; null where there is only sky. */
function tuGround(px,py){
  const T=OF3.T,r=TU.ray||(TU.ray=new T.Raycaster()),p=new T.Vector3();
  r.setFromCamera(new T.Vector2(px/OF3.cw*2-1,1-py/OF3.ch*2),OF3.cam);
  return r.ray.intersectPlane(new T.Plane(new T.Vector3(0,1,0),-ISL.top),p)&&Math.hypot(p.x,p.z)<34?{x:p.x,z:p.z}:null;
}
function tuMiddle(){const p=of3Pads();return tuGround((p.l+OF3.cw-p.r)/2,(p.t+OF3.ch-p.b)/2)||{x:0,z:0}}
function tuYaw(a,round){
  const v=OF3.view;
  if(tuWhole()){OF3.yaw=(OF3.yaw||0)+a;const f=tuFit(OF3.yaw);return of3Frame(f)}
  const c=round||{x:0,z:0},q=tuSpin({x:v.x-c.x,z:v.z-c.z},a);OF3.yaw=(OF3.yaw||0)+a;of3Frame({x:c.x+q.x,z:c.z+q.z,h:v.h});
}
function tuTilt(a){
  const b=(typeof grDir==='function'?grDir(OF3.view.h):OF3_DIR)[1];
  OF3.tilt=Math.max(TU_LOW-b,Math.min(TU_HIGH-b,(OF3.tilt||0)+a));of3Frame(OF3.view);
}
function tuRound(){const r=OF3.focus&&OFFICE.L.rooms.find(q=>q.name===OF3.focus);return r?{x:r.cx/OF3_U,z:r.cy/OF3_U}:tuWhole()?null:tuMiddle()}
function tuMine(){OF3.anim=null;OF3.userMoved=true;OF3.follow=''}
/* ---------------- a hand on it ---------------- */
function tuDown(e){
  if(!tuOn()||e.button>0||(typeof TG==='object'&&TG.on))return false;
  TU.ptr[e.pointerId]={x:e.clientX,y:e.clientY};const ids=Object.keys(TU.ptr);TU.v=0;
  if(ids.length===2){const[a,b]=ids.map(i=>TU.ptr[i]);TU.grab=null;TU.pinch={d:Math.hypot(a.x-b.x,a.y-b.y)||1,a:Math.atan2(b.y-a.y,b.x-a.x)};OF3.dragged=true;return true}
  TU.grab={x:e.clientX,y:e.clientY,on:false,touch:e.pointerType==='touch',t:performance.now()};OF3.dragged=false;return true;
}
function tuMove(e){
  const p=TU.ptr[e.pointerId];if(!p||!tuOn())return;
  const dx=e.clientX-p.x,dy=e.clientY-p.y;p.x=e.clientX;p.y=e.clientY;
  if(TU.pinch){const v=Object.values(TU.ptr);if(v.length<2)return;const[a,b]=v,d=Math.hypot(a.x-b.x,a.y-b.y)||1,g=Math.atan2(b.y-a.y,b.x-a.x),w=TU.pinch;
    let turn=g-w.a;turn=Math.atan2(Math.sin(turn),Math.cos(turn));tuMine();TU.want=null;const r=OF3.cv.getBoundingClientRect();
    if(Math.abs(turn)>.002)tuYaw(turn,tuGround(((a.x+b.x)/2-r.left)*OF3.cw/r.width,((a.y+b.y)/2-r.top)*OF3.ch/r.height)||tuMiddle());
    tuZoom(w.d/d,(a.x+b.x)/2,(a.y+b.y)/2,true);w.d=d;w.a=g;return}
  const g=TU.grab;if(!g)return;
  if(!g.on){const X=e.clientX-g.x,Y=e.clientY-g.y;if(Math.hypot(X,Y)<5)return;
    if(g.touch&&of3HQ()&&tuWhole()&&Math.abs(Y)>Math.abs(X)){tuUp(e);return}         // up and down on a phone opens its other faces
    g.on=true;OF3.dragged=true;tuMine();TU.want=null;g.round=tuRound();document.body.classList.add('tu-on');try{getSelection().removeAllRanges()}catch(x){}}
  const now=performance.now(),k=2.4/Math.max(1,innerHeight);
  // the whole town in view turns; once you have come closer the ground stays under your hand. Shift is the other one
  if(g.pan!==e.shiftKey&&!g.held){g.pan=e.shiftKey?tuWhole():!tuWhole();g.held=true}
  if(g.pan){const r=OF3.cv.getBoundingClientRect(),at=(x,y)=>tuGround((x-r.left)*OF3.cw/r.width,(y-r.top)*OF3.ch/r.height),a=at(p.x-dx,p.y-dy),b=at(p.x,p.y),z=2*OF3.view.h/Math.max(1,r.height),q=a&&b&&Math.hypot(a.x-b.x,a.z-b.z)<OF3.view.h*.6?{x:a.x-b.x,z:a.z-b.z}:of3Ground(-dx*z,dy*z);
    TU.free=true;tuTo({x:OF3.view.x+q.x,z:OF3.view.z+q.z,h:OF3.view.h})}
  else{if(!g.touch||!of3HQ())tuTilt(dy*k*.7);tuYaw(dx*k,g.round);const s=dx*k/Math.max(.008,(now-g.t)/1000);TU.v=TU.v*.6+s*.4}
  g.t=now;officeKick();
}
function tuUp(e){
  if(!TU.ptr[e.pointerId])return;delete TU.ptr[e.pointerId];
  if(TU.pinch){if(!Object.keys(TU.ptr).length)TU.pinch=null;TU.v=0;return}
  const g=TU.grab;TU.grab=null;document.body.classList.remove('tu-on');if(g&&g.pan)TU.v=0;if(g&&g.on)TU.ate=performance.now();
  // let go while it is moving and it runs on a little; held still first, it stays
  if(!g||!g.on||OFFICE.static||performance.now()-g.t>70)TU.v=0;else{TU.v=Math.max(-3,Math.min(3,TU.v));TU.round=g.round}
  officeKick();
}
/* never so far away that the town is lost */
function tuTo(v){const m=13,l=Math.hypot(v.x,v.z),k=l>m&&v.h<(OF3.fit?OF3.fit.h:8)?m/l:1;of3Frame({x:v.x*k,z:v.z*k,h:v.h})}
/* Closer or further, keeping what is under the pointer there. The whole town in view is framed again. */
function tuZoom(f,cx,cy,now){
  const fit=tuFit(OF3.yaw||0),full=Math.max(OF3.fit?OF3.fit.h:8,fit.h),was=OF3.view,from=TU.want||was,h=Math.max(OF3_ZOOM_MIN,Math.min(full*1.6,from.h*f));tuMine();
  let to;
  // out as far as the whole town and it is framed again. Coming in, the first small step already counts.
  if(h>=full*.97&&f>=1&&!OF3.focus){TU.free=false;to={...fit,h:Math.max(h,fit.h)}}
  else{TU.free=true;const r=OF3.cv.getBoundingClientRect(),px=cx===undefined?null:[(cx-r.left)*OF3.cw/r.width,(cy-r.top)*OF3.ch/r.height],p=of3Pads(),q=px||[(p.l+OF3.cw-p.r)/2,(p.t+OF3.ch-p.b)/2];
    of3Frame(from);const a=tuGround(q[0],q[1]);of3Frame({x:from.x,z:from.z,h});const b=tuGround(q[0],q[1]);
    to={x:from.x+(a&&b?a.x-b.x:0),z:from.z+(a&&b?a.z-b.z:0),h};of3Frame(was)}
  if(now||OFFICE.static){TU.want=null;tuTo(to)}else TU.want=to;
  officeKick();
}
/* ⟲ ⟳: an eighth of the way round. */
function tuStep(d){
  if(!tuOn())return;const a=d*Math.PI/4,y0=OF3.yaw||0,c=tuRound(),v=OF3.view;TU.v=0;TU.want=null;tuMine();
  const q=c?tuSpin({x:v.x-c.x,z:v.z-c.z},a):null,to=c?{x:c.x+q.x,z:c.z+q.z,h:v.h}:tuFit(y0+a);
  if(OFFICE.static){OF3.yaw=y0+a;of3Frame(to);officeKick();return}
  OF3.anim={from:{...v},to,at:performance.now(),ms:420,yaw:[y0,y0+a],tilt:[OF3.tilt||0,OF3.tilt||0],c};officeKick();
}
/* A glide that also turns: the place you look at goes round with it, in place of cutting across. */
function tuGlide(a,e){
  const y=a.yaw[0]+(a.yaw[1]-a.yaw[0])*e,c=a.c||{x:0,z:0},rel=(v,w)=>tuSpin({x:v.x-c.x,z:v.z-c.z},-w),p=rel(a.from,a.yaw[0]),q=rel(a.to,a.yaw[1]);
  OF3.yaw=y;OF3.tilt=a.tilt[0]+(a.tilt[1]-a.tilt[0])*e;
  const r=tuSpin({x:p.x+(q.x-p.x)*e,z:p.z+(q.z-p.z)*e},y);of3Frame({x:c.x+r.x,z:c.z+r.z,h:a.from.h+(a.to.h-a.from.h)*e});
}
/* of3Go from wherever you stand to a view seen from the front */
function tuHome(){const y=OF3.yaw||0;OF3.yaw=Math.atan2(Math.sin(y),Math.cos(y));TU.v=0;TU.want=null;TU.free=false;return {yaw:[OF3.yaw,0],tilt:[OF3.tilt||0,0]}}
/* ---------------- every frame ---------------- */
function tuBusy(){return typeof WK==='object'&&WK.on?wkBusy():!!(Object.keys(TU.keys).length||TU.grab&&TU.grab.on||TU.pinch||TU.want||Math.abs(TU.v)>.02)}
function tuTick(now){
  const dt=Math.min(.06,(now-(TU.at||now))/1000);TU.at=now;if(!tuOn())return;
  if(typeof WK==='object'&&WK.on)return wkTick(dt);
  { const k=TU.keys,x=(k.ArrowRight?1:0)-(k.ArrowLeft?1:0),y=(k.ArrowDown?1:0)-(k.ArrowUp?1:0);if(x||y){tuMine();TU.want=null;const s=OF3.view.h*1.15*dt*(k.fast?2:1),q=of3Ground(x*s,-y*s);TU.free=true;tuTo({x:OF3.view.x+q.x,z:OF3.view.z+q.z,h:OF3.view.h})} }
  if(TU.want){const k=1-Math.exp(-dt*13),v=OF3.view,w=TU.want,n={x:v.x+(w.x-v.x)*k,z:v.z+(w.z-v.z)*k,h:v.h*Math.pow(w.h/v.h,k)};
    if(Math.abs(w.h/n.h-1)<.002&&Math.hypot(w.x-n.x,w.z-n.z)<.004){TU.want=null;tuTo(w)}else tuTo(n)}
  if(!(TU.grab&&TU.grab.on)&&TU.v&&!TU.pinch){if(Math.abs(TU.v)<=.02)TU.v=0;else{tuYaw(TU.v*dt,TU.round);TU.v*=Math.exp(-dt*4.4)}}
}
/* How long until the next picture. `base` is the Office's own answer. */
function tuEvery(base,work){
  if(!OF3.island||!OF3.hq&&!OF3.live)return base;
  if(tuBusy()||OF3.anim)return 1/75;
  return Math.min(base,OF3.live?1/24:work&&!TU.slow?1/50:1/30);
}
/* Shadows are a third of the drawing, and most pictures differ only by the water. */
function tuShadow(now){
  const R=OF3.r;if(!R.shadowMap.enabled)return;
  if(!OF3.island||(typeof TG==='object'&&TG.on)){R.shadowMap.autoUpdate=true;return}
  R.shadowMap.autoUpdate=false;
  const s=ISL.lights&&ISL.lights.sun.position,sig=[OF3.scene.id,s&&s.x.toFixed(2),s&&s.y.toFixed(2),s&&s.z.toFixed(2),(ISL.shells||[]).map(q=>q.e||0).join(),OF3.focus||''].join('|');
  const moving=officeMoving()||(typeof islStrolling==='function'&&islStrolling());
  const due=sig!==TU.shSig||moving&&now-TU.shAt>66||TU.shOn&&!moving;
  TU.shOn=moving;if(!due)return;
  TU.shSig=sig;TU.shAt=now;R.shadowMap.needsUpdate=true;
}
/* A card that can't keep up while the town is turned gets a softer picture until it is let go. */
function tuPace(dt){
  if(!OF3.hq||!OF3.island)return;
  const on=tuBusy()||!!OF3.anim;
  if(on){TU.n=(TU.n||0)+1;if(TU.n>4)TU.ms=TU.ms?TU.ms*.9+dt*100:dt*1000;
    if(TU.n>12&&TU.ms>26&&TU.soft>.55){TU.soft=Math.max(.5,TU.soft-.17);TU.n=4;TU.ms=0;TU.slow=1;of3Res()}
  }else if(TU.n){TU.n=0;TU.ms=0;TU.restAt=performance.now()}
  if(!on&&TU.soft<1&&performance.now()-(TU.restAt||0)>220){TU.soft=1;of3Res()}
}
function of3Res(){
  if(!OF3.r)return;const base=Math.min(devicePixelRatio||1,OF3.hq||OF3.live?1.5:1);
  OF3.r.setPixelRatio(base*(OF3.island?TU.soft:1));if(OF3.view)of3Frame(OF3.view);
}
/* ---------------- where the hand can reach it ---------------- */
function tuButtons(){
  const z=OF3.ui&&OF3.ui.querySelector('.of3-zoom');if(!z||z.querySelector('.tu-b'))return;
  [['⟲','Turn the town to the left',1],['⟳','Turn the town to the right',-1]].forEach(([t,label,d])=>{
    const b=document.createElement('button');b.type='button';b.className='of3-zb tu-b';b.textContent=t;b.title=label+' (or drag the town)';b.setAttribute('aria-label',label);
    b.onclick=e=>{e.stopPropagation();tuStep(d)};z.appendChild(b)});
}
function tuBare(t){return !!(t&&t.nodeType===1&&(['desktop','wall','home'].includes(t.id)||t.classList.contains('of3-ui')||t===OF3.cv))}
if(typeof document!=='undefined'&&document.addEventListener){
  // the Town scene is the wall: its canvas gets no pointer, so bare ground passes it on, as with the wheel and the tap
  document.addEventListener('pointerdown',e=>{
    if(!of3HQ()||!OF3.island||document.body.classList.contains('deck-full')||document.body.classList.contains('kiosk'))return;
    const card=e.target.closest&&e.target.closest('.of3-ui')&&!e.target.closest('.of3-zoom,.isl-time,.of3-roster,.isl-b,input,select');
    if(tuBare(e.target)||card||Object.keys(TU.ptr).length)tuDown(e);
  });
  // a drag that began on a name or a card was a drag: the click that ends it opens nothing
  addEventListener('click',e=>{if(TU.ate&&performance.now()-TU.ate<250&&e.target.closest&&e.target.closest('.of3-ui')){e.stopPropagation();e.preventDefault()}TU.ate=0},true);
  addEventListener('pointermove',e=>{if(TU.ptr[e.pointerId])tuMove(e)},{passive:true});
  addEventListener('pointerup',tuUp);addEventListener('pointercancel',tuUp);
  // the arrow keys, on the bare Town: in a field, a window, a menu or a dialog they are that thing's
  const bare=e=>of3HQ()&&OF3.island&&tuOn()&&!TG.on&&!TT.on&&!WK.on&&!(TW&&TW.el)&&!['has-win','deck-full','kiosk'].some(c=>document.body.classList.contains(c))&&(e.target===document.body||tuBare(e.target)||e.target===document);
  document.addEventListener('keydown',e=>{if(!/^Arrow/.test(e.key)||e.ctrlKey||e.metaKey||e.altKey||!bare(e))return;e.preventDefault();TU.keys[e.key]=1;TU.keys.fast=e.shiftKey;officeKick()});
  document.addEventListener('keyup',e=>{delete TU.keys[e.key];if(!Object.keys(TU.keys).some(k=>/^Arrow/.test(k)))TU.keys={}});
  addEventListener('blur',()=>{TU.keys={};TU.ptr={};TU.grab=null;TU.pinch=null;TU.v=0;document.body.classList.remove('tu-on')});
}
