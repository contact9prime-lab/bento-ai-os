/* The live Stage, drawn with a graphics card: Full and Cinematic. layout.js says where everything stands and
   flat.js draws the same places for a machine without one. Loaded only when the live Stage opens.

   `make(T, L, canvas, opts)` takes three.js and layout.js and hands back {set, see, draw, resize, bench, skip,
   stop}. It owns pixels and nothing else: the camera, the labels, the clock and every word belong to the page
   (24zl-livestage.js), so a change here can never change a fact.

   The look: soft things that float. A river of fine strands for time, drops of glass for steps, glowing seeds
   on swaying threads for beliefs, a vessel of lit liquid for the goal, and still water under it. No plates,
   posts or cards: the first version had them and it read as stiff.

   What a level adds. Full: glass, glow, ripples and the water's mirror. Cinematic: glass that bends what is
   behind it, a finer mirror, deeper liquid, twice the strands, depth of field and dust. Both draw every part.

   What moves, and why: parts arrive when the scene is new, a value moves when it changed, light runs down the
   river and sparks circle a step while agents work on it, and what waits for you breathes. The slow drift of
   the liquid, the threads and the drops is scenery and means nothing. Under reduced motion none of it moves. */

const NOISE=`
float h31(vec3 p){p=fract(p*.1031);p+=dot(p,p.zyx+31.32);return fract((p.x+p.y)*p.z);}
float n3(vec3 p){vec3 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);
 return mix(mix(mix(h31(i),h31(i+vec3(1,0,0)),f.x),mix(h31(i+vec3(0,1,0)),h31(i+vec3(1,1,0)),f.x),f.y),
            mix(mix(h31(i+vec3(0,0,1)),h31(i+vec3(1,0,1)),f.x),mix(h31(i+vec3(0,1,1)),h31(i+vec3(1,1,1)),f.x),f.y),f.z);}
float fbm(vec3 p){float a=.5,s=0.;for(int i=0;i<5;i++){s+=a*n3(p);p=p*2.03+7.1;a*=.5;}return s;}
float fb3(vec3 p){return n3(p)*.55+n3(p*2.1+5.)*.29+n3(p*4.3+11.)*.16;}`;
const FONT='"Geist","Inter",system-ui,sans-serif';

export function make(T,L,canvas,opts){
  const o={level:'full',still:false,px:1.5,...(opts||{})},cine=o.level==='cinematic',G=L.G;
  const R=new T.WebGLRenderer({canvas,antialias:false,alpha:false,powerPreference:cine?'high-performance':'default',preserveDrawingBuffer:!!o.keep});
  R.outputColorSpace=T.LinearSRGBColorSpace;R.toneMapping=T.NoToneMapping;R.info.autoReset=false;
  const scene=new T.Scene(),cam=new T.PerspectiveCamera(L.FOV,1,.1,220),clean=[],keep=x=>(clean.push(x),x);
  const col=h=>new T.Color(h),V=(...a)=>new T.Vector3(...a);
  let W=2,H=2,DPR=1,lay=null,sc=null,parts=new Map(),group=null,time=0,tick=[],focus=null,end=0;
  const U={t:{value:0}};                                  // one clock for everything that drifts

  /* ---- the sky, once into a cube, and the studio the glass reflects ---- */
  const SKY=NOISE+`varying vec3 d;void main(){vec3 v=normalize(d);
    vec3 w=vec3(fbm(v*1.7+2.),fbm(v*1.7+9.),fbm(v*1.7+17.))-.5;float a=fbm(v*2.2+w*2.6),b=fbm(v*3.6+w*3.2+20.),c2=fbm(v*8.+w*4.+40.);
    vec3 c=mix(vec3(.0016,.0022,.0065),vec3(.0045,.006,.018),smoothstep(-.6,.8,v.y));
    float q=smoothstep(.44,.80,a),r=smoothstep(.47,.82,b),l=smoothstep(-.9,.5,-v.x+v.y*.3),k=smoothstep(-.1,.9,v.x-.15*v.y);
    c+=q*(.35+.9*c2)*mix(vec3(.018,.040,.095),vec3(.105,.030,.150),l)*1.5;c+=r*q*(.3+c2)*vec3(.20,.055,.12)*l;c+=r*(.3+c2)*vec3(.016,.075,.088)*k*1.1;
    c*=1.-.75*smoothstep(.50,.72,fbm(v*3.1-w*2.+60.));c+=pow(max(0.,dot(v,normalize(vec3(.1,.16,-1.)))),7.)*vec3(.055,.026,.085);c=mix(vec3(dot(c,vec3(.3,.5,.2))),c,.86)*vec3(.80,.95,1.12);gl_FragColor=vec4(c*.21,1.);}`;
  const ball=(fs)=>new T.Mesh(new T.SphereGeometry(50,48,32),new T.ShaderMaterial({side:T.BackSide,depthWrite:false,vertexShader:'varying vec3 d;void main(){d=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',fragmentShader:fs}));
  const cube=(n,s,mip)=>{const rt=keep(new T.WebGLCubeRenderTarget(n,{type:T.HalfFloatType,generateMipmaps:!!mip,minFilter:mip?T.LinearMipmapLinearFilter:T.LinearFilter}));new T.CubeCamera(.1,100,rt).update(R,s);s.traverse(m=>{if(m.isMesh){m.geometry.dispose();m.material.dispose()}});return rt.texture};
  {const s=new T.Scene();s.add(ball(SKY));scene.background=cube(cine?1024:512,s)}
  const studio=(()=>{
    const s=new T.Scene();s.add(ball(SKY));
    // soft windows with no hard edge, so a highlight on glass is a glow and not a square
    const soft=(x,y,z,w,h,c,k)=>{const m=new T.Mesh(new T.PlaneGeometry(w,h),new T.ShaderMaterial({transparent:true,blending:T.AdditiveBlending,depthWrite:false,side:T.DoubleSide,uniforms:{c:{value:col(c).multiplyScalar(k)}},vertexShader:'varying vec2 u;void main(){u=uv*2.-1.;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',fragmentShader:'uniform vec3 c;varying vec2 u;void main(){float a=smoothstep(1.,.25,length(u));gl_FragColor=vec4(c*a*a,1.);}'}));m.position.set(x,y,z);m.lookAt(0,0,0);s.add(m)};
    soft(-9,10,6,13,9,'#ffe3c2',5);soft(11,6,2,5,17,'#86b6ff',4.4);soft(-12,0,-3,4,16,'#c49bff',4.4);soft(2,-10,6,18,7,'#3a4fb8',1.5);soft(0,13,-6,18,4,'#ffffff',3.6);soft(7,2,-12,14,3,'#ffb7a0',3.4);
    const t=cube(cine?512:256,s,true);return t;
  })();
  {const pm=new T.PMREMGenerator(R),e=keep(pm.fromCubemap(studio));scene.environment=e.texture;scene.environmentIntensity=.9;pm.dispose()}

  /* ---- glass: bends and mirrors the studio, lit from inside in its own colour, never quite still ---- */
  const WOB='uniform float t,amp,seed;vec3 wob(vec3 n,out vec3 q){vec3 a=n*2.3+vec3(seed,seed*1.7,seed*2.3)+vec3(t*.42,-t*.31,t*.37),b=n.yzx*3.7-a*.6;float f=(sin(a.x)+sin(a.y)+sin(a.z))*.33+(sin(b.x)+sin(b.y))*.18;vec3 g=vec3(cos(a.x),cos(a.y),cos(a.z))*.76+vec3(cos(b.y),0.,cos(b.x))*.5;g-=n*dot(g,n);q=normalize(n-g*amp);return n*(1.+f*amp);}';
  const round=keep(new T.SphereGeometry(1,64,44)),small=keep(new T.SphereGeometry(1,20,14)),pane=keep(new T.PlaneGeometry(1,1));
  function glass(c,x){
    const m=new T.ShaderMaterial({transparent:true,depthWrite:true,uniforms:{t:U.t,env:{value:studio},c:{value:col(c)},lit:{value:x&&x.lit!=null?x.lit:.5},amp:{value:o.still?.05:x&&x.amp!=null?x.amp:.06},seed:{value:x&&x.seed||0},body:{value:x&&x.body!=null?x.body:.22},k:{value:1}},
      vertexShader:WOB+'varying vec3 n,w;void main(){vec3 q;vec3 p=wob(normalize(position),q);n=normalize(mat3(modelMatrix)*q);vec4 a=modelMatrix*vec4(p,1.);w=a.xyz;gl_Position=projectionMatrix*viewMatrix*a;}',
      fragmentShader:`uniform samplerCube env;uniform vec3 c;uniform float lit,body,k;varying vec3 n,w;void main(){vec3 N=normalize(n),v=normalize(w-cameraPosition);float d=max(0.,-dot(N,v)),f=.03+.97*pow(1.-d,3.6);
        vec3 r=textureLod(env,reflect(v,N),.6).rgb;vec3 a=refract(v,N,.72),b=refract(v,N,.70);vec3 s=vec3(textureLod(env,a,1.6).r,textureLod(env,(a+b)*.5,1.6).g,textureLod(env,b,1.6).b);
        vec3 e=s*mix(vec3(1.),c*1.5,.75)*.8+r*(f*1.5+.05)+c*(pow(1.-d,2.2)*.75+pow(d,3.)*lit);
        float up=smoothstep(-.9,.9,N.y);e+=c*(1.-up)*(1.-d)*.55;gl_FragColor=vec4(e*k,clamp(body+f*.95+lit*.12,0.,1.)*k);}`});
    return new T.Mesh(round,m);
  }
  const shine=(c,k,op,add)=>new T.MeshBasicMaterial({color:col(c).multiplyScalar(k==null?1:k),transparent:true,opacity:op==null?1:op,depthWrite:!add&&!(op<.3),blending:add?T.AdditiveBlending:T.NormalBlending,side:T.DoubleSide});
  // light with nothing solid in it: a soft round glow that always faces you
  function glow(c,size,k,ray){
    const m=new T.Mesh(pane,new T.ShaderMaterial({transparent:true,depthWrite:false,blending:T.AdditiveBlending,uniforms:{t:U.t,c:{value:col(c)},k:{value:k},s:{value:size}},
      vertexShader:'uniform float s;varying vec2 u;void main(){u=uv*2.-1.;vec4 a=modelMatrix*vec4(0.,0.,0.,1.);float z=length(modelMatrix[0].xyz);vec4 p=viewMatrix*a;p.xy+=position.xy*s*z;gl_Position=projectionMatrix*p;}',
      fragmentShader:(ray?NOISE:'')+`uniform vec3 c;uniform float k${ray?',t':''};varying vec2 u;void main(){float d=length(u),a=pow(max(0.,1.-d),2.6);${ray?'float g=atan(u.y,u.x);a*=.5+1.*fb3(vec3(cos(g)*2.6,sin(g)*2.6,d*1.5-t*.10));':''}gl_FragColor=vec4(c*a*k,1.);}`}));
    m.frustumCulled=false;return m;
  }

  /* ---- strands: a bundle of fine lines that sways round one course ---- */
  function strands(pts,x){
    const c={n:12,m:120,amp:.2,color:'#a99bff',to:null,op:.5,dash:0,duty:1,flow:0,ends:1,...x},curve=new T.CatmullRomCurve3(pts,false,'centripetal'),q=curve.getSpacedPoints(c.m-1),pos=[],nor=[],bin=[],dat=[],idx=[],len=curve.getLength();
    const up=V(0,1,0),fr=q.map((p,i)=>{const t=q[Math.min(q.length-1,i+1)].clone().sub(q[Math.max(0,i-1)]).normalize(),b=t.clone().cross(up).normalize(),n=b.clone().cross(t);return [n,b]});
    for(let s=0;s<c.n;s++){const a=c.n>1?s/(c.n-1):0,r=(s*.61803)%1;for(let i=0;i<c.m;i++){const p=q[i],[n,b]=fr[i];pos.push(p.x,p.y,p.z);nor.push(n.x,n.y,n.z);bin.push(b.x,b.y,b.z);dat.push(i/(c.m-1),a,r);if(i){const k=pos.length/3;idx.push(k-2,k-1)}}}
    const g=new T.BufferGeometry(),A=(n,v)=>g.setAttribute(n,new T.Float32BufferAttribute(v,3));A('position',pos);A('nr',nor);A('bn',bin);A('d',dat);g.setIndex(idx);
    const m=new T.LineSegments(g,new T.ShaderMaterial({transparent:true,depthWrite:false,blending:T.AdditiveBlending,uniforms:{t:U.t,amp:{value:c.amp},a:{value:col(c.color)},b:{value:col(c.to||c.color)},op:{value:c.op},len:{value:len},dash:{value:c.dash},duty:{value:c.duty},flow:{value:c.flow},go:{value:1},ends:{value:c.ends},k:{value:1}},
      vertexShader:`attribute vec3 nr,bn,d;uniform float t,amp,len,ends;varying vec3 q;varying float f;void main(){float u=d.x*len,s=d.y*6.283,r=d.z*6.283,e=mix(1.,smoothstep(0.,.10,d.x)*smoothstep(1.,.86,d.x),ends);
        float w=.35+.65*d.z,x=sin(u*.62+s+t*.23)*.62+sin(u*1.31-r-t*.17)*.38,y=sin(u*.47+r*1.7-t*.19)*.6+sin(u*1.13+s*2.1+t*.13)*.4;
        vec3 p=position+(nr*x*.62+bn*y)*amp*w*e;q=d;f=1.-abs(d.z-.5)*1.3;gl_Position=projectionMatrix*modelViewMatrix*vec4(p,1.);}`,
      fragmentShader:`uniform vec3 a,b;uniform float t,op,len,dash,duty,flow,go,k;varying vec3 q;varying float f;void main(){if(q.x>go)discard;if(dash>0.&&fract(q.x*len*dash+q.y*.0)>duty)discard;
        float s=.5+.5*sin(q.x*len*.9-t*.35+q.z*19.),run=flow>0.?pow(max(0.,sin(q.x*len*.75-t*2.4+q.z*2.)),14.)*flow:0.,tip=smoothstep(go-.05,go,q.x)*step(go,.999)*2.;
        gl_FragColor=vec4(mix(a,b,smoothstep(0.,1.,q.x))*(op*f*(.45+.75*s)+run+tip)*k,1.);}`}));
    m.frustumCulled=false;return m;
  }
  const HAND={measured:[0,1],told:[0,1],estimated:[3.4,.62],guessed:[7.5,.36],unknown:[7.5,.36]},hand=p=>HAND[(p.facts[0]||{}).sure]||HAND.unknown;
  /* a ring of light that faces you: all of it, or a share; whole, dashed or dotted, as sure as the fact is */
  function hoop(r,w,a0,a1,style,c,k,op){
    const pos=[],idx=[],unit=style==='dashed'?.26:style==='dotted'?.082:a1-a0,duty=style==='dashed'?.6:style==='dotted'?.42:1;
    for(let a=a0;a<a1-1e-4;a+=unit){const e=Math.min(a1,a+unit*duty),n=Math.max(1,Math.ceil((e-a)/.05));for(let i=0;i<=n;i++){const g=a+(e-a)*i/n,b=pos.length/3;for(const R1 of [r-w/2,r+w/2])pos.push(Math.sin(g)*R1,Math.cos(g)*R1,0);if(i)idx.push(b-2,b-1,b,b,b-1,b+1)}}
    const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(pos,3));g.setIndex(idx);return new T.Mesh(g,shine(c,k,op));
  }
  function inked(w,h,draw){const c=document.createElement('canvas');c.width=w;c.height=h;draw(c.getContext('2d'),w,h);const t=new T.CanvasTexture(c);t.anisotropy=8;t.minFilter=T.LinearMipmapLinearFilter;return t}
  function words(text,c,h,k,weight){
    const f=`${weight||600} 72px ${FONT}`,x=document.createElement('canvas').getContext('2d');x.font=f;const w=Math.ceil(x.measureText(text).width)+28;
    const m=new T.Mesh(new T.PlaneGeometry(h*w/96,h),new T.MeshBasicMaterial({map:inked(w,96,q=>{q.font=f;q.fillStyle=c;q.textBaseline='middle';q.fillText(text,14,50)}),transparent:true,alphaTest:.2,color:new T.Color(k||1,k||1,k||1)}));return m;
  }
  const lookAt=g=>tick.push((t,c)=>g.quaternion.copy(c.quaternion));
  // a slow bob of its own for each thing that floats
  const bob=(g,id,k)=>{const a=L.uneven(id,8)*9,y=g.position.y;tick.push(t=>{if(!o.still)g.userData.lift=Math.sin(t*.45+a)*.055*(k||1)})};

  /* ---- a step: a drop of glass with its result inside, and what it hoped for as a ring round it ---- */
  function drop(it){
    const p=it.part,g=new T.Group(),c=L.tint(p),s=it.scale,r=G.step,live=p.state==='doing',num=v=>v==null?'':(Math.round(v*100)/100).toLocaleString();
    const say=p.actual!=null?num(p.actual):'',mark=new T.Group();
    if(say){const w=words(say,'#fffaf0',say.length>3?.27:.46,1.5,700);mark.add(w)}
    else if(p.state==='held')for(const x of [-.09,.09]){const b=new T.Mesh(new T.CapsuleGeometry(.032,.2,6,12),shine('#fff4e0',2.2));b.position.x=x;mark.add(b)}
    else if(live){const h=hoop(.2,.03,0,4.4,'solid','#fff',2.4);mark.add(h);tick.push(t=>{h.rotation.z=-t*1.6})}
    else if(['failed','cut','skipped'].includes(p.state))for(const a of [.785,-.785]){const b=new T.Mesh(new T.CapsuleGeometry(.026,.28,6,12),shine('#ffe3e6',1.8));b.rotation.z=a;mark.add(b)}
    else mark.add(hoop(.17,.028,0,p.state==='judging'?3.6:6.283,p.state==='judging'?'solid':'dotted','#eef6ff',1.8));
    g.add(mark);lookAt(mark);
    const inner=glow(c,r*3.1,live?.95:.5);g.add(inner);
    const b=glass(c,{seed:L.uneven(it.id,9)*20,lit:live?.6:.30,amp:.075});b.scale.set(r*1.04,r*(.97+L.uneven(it.id,10)*.04),r*1.02);g.add(b);
    // the ring runs from nothing at the foot to a little over the most it hoped for; the mark is what came
    const lo=p.low==null?p.high:p.low,hi=p.high==null?p.low:p.high,vs=[lo,hi,p.actual].filter(v=>v!=null);
    if(vs.length){const q=new T.Group(),mx=Math.max(...vs,1)*1.18,mn=Math.min(0,...vs),a=v=>-2.5+5*(v-mn)/(mx-mn);q.add(hoop(r+.13,.008,-2.5,2.5,'solid','#cfd6ea',.6,.55));
      if(lo!=null)q.add(hoop(r+.13,.030,Math.min(a(lo),a(hi)-.12),a(hi),'dotted',L.HUE.guessed,1.5));
      if(p.actual!=null){const m=new T.Mesh(small,shine(c,2.6));m.scale.setScalar(.046);m.position.set(Math.sin(a(p.actual))*(r+.13),Math.cos(a(p.actual))*(r+.13),.02);q.add(m)}g.add(q);lookAt(q)}
    if(live){const n=Math.max(1,(sc.doing.who||[]).length);for(let k=0;k<n;k++){const e=glow('#e6dcff',.5,3.4),d=new T.Mesh(small,shine('#fff',3));d.scale.setScalar(.03);g.add(e,d);tick.push(t=>{const a=t*1.35+k*6.283/n;d.position.set(Math.cos(a)*.86,Math.sin(a*1.7)*.28,Math.sin(a)*.62);e.position.copy(d.position)})}}
    g.position.set(...it.pos);g.scale.setScalar(s);bob(g,it.id);root(it,c,it.part.state==='doing'?.9:.5);return g;
  }
  // the thread from a drop to its own moment on the river
  function root(it,c,op,style){const a=V(...it.foot),b=V(it.pos[0],it.pos[1]-G.step*it.scale,it.pos[2]),m=a.clone().lerp(b,.5);m.y-=.05;m.x+=L.uneven(it.id,11)*.18;const l=strands([a,m,b],{n:5,m:26,amp:.05,color:c,op,...(style||{})});l.userData.of=it.id;group.add(l)}
  function next(it){
    const g=new T.Group(),c=L.tint(it.part),w=words('Next',c,.2,1.5);g.add(w);lookAt(w);const b=glass(c,{seed:3,lit:.05,body:.04,amp:.07});b.scale.setScalar(G.step*.94);g.add(b);const h=hoop(G.step+.09,.016,0,6.283,'dashed',c,1.5);g.add(h);lookAt(h);
    g.position.set(...it.pos);bob(g,it.id);root(it,c,.45,{dash:4,duty:.55});return g;
  }
  /* ---- a belief: a seed of light, brighter and bigger the surer it is, held to the goal by threads ---- */
  function seed(it){
    const p=it.part,g=new T.Group(),c=L.tint(p),n=(p.facts[0]||{}).n,s=n==null?.5:n/100,off=p.state==='wrong',r=.25+.13*s;
    if(!off){g.add(glow(c,r*(3.4+2.6*s),.5+.9*s));const k=new T.Mesh(small,shine('#fff6e8',1.1+1.6*s));k.scale.setScalar(r*(.16+.16*s));g.add(k)}
    const b=glass(off?'#4a5268':c,{seed:L.uneven(it.id,9)*20,lit:off?0:.22+.4*s,amp:off?.16:.10,body:off?.5:.16});b.scale.set(r*.9,r*1.14,r*.9);g.add(b);
    const q=new T.Group();q.add(hoop(r+.17,.007,0,6.283,'solid',c,.8,.4),hoop(r+.17,.032,0,Math.max(.06,off?0:s*6.283),{measured:'solid',told:'solid',estimated:'dashed'}[(p.facts[0]||{}).sure]||'dotted',c,1.5));
    if(off){const x=new T.Mesh(new T.CapsuleGeometry(.012,(r+.17)*1.7,4,8),shine(L.HUE.bad,1.4));x.rotation.z=-.8;x.position.z=r;q.add(x)}
    if(p.alert)q.add(hoop(r+.26,.016,0,6.283,'dashed',L.HUE.you,2));g.add(q);lookAt(q);
    g.position.set(...it.pos);bob(g,it.id,1.4);
    const from=V(...it.pos),mid=V(0,G.coreY,0),dir=from.clone().sub(mid),to=mid.clone().add(dir.clone().setLength(G.core*.98)),h=hand(p),a=from.clone().sub(dir.clone().setLength(r)),m1=a.clone().lerp(to,.35),m2=a.clone().lerp(to,.72);m1.y-=.34+.1*L.uneven(it.id,12);m2.y-=.1;m1.z+=.35;
    const l=strands([a,m1,m2,to],{n:off?2:5+Math.round(s*(cine?11:7)),m:56,amp:.13+.05*s,color:c,to:'#b7a4ff',op:off?.16:.42,dash:h[0],duty:h[1]});l.userData.of=it.id;group.add(l);return g;
  }
  function spark(it){
    const p=it.part,g=new T.Group(),c=L.tint(p),lit=p.state==='done',q=new T.Group();if(lit){g.add(glow(c,.95,1.5));const k=new T.Mesh(small,shine('#f2fbff',2.2));k.scale.setScalar(.05);g.add(k)}
    else q.add(hoop(.085,.014,0,6.283,p.state==='doing'?'dashed':'dotted',c,1.3));q.add(hoop(.16,.006,0,6.283,'solid',c,.7,.4));g.add(q);lookAt(q);g.position.set(...it.pos);bob(g,it.id,1.2);return g;
  }
  function hollow(it){const g=new T.Group(),b=glass(L.HUE.unknown,{lit:0,body:.02,amp:.12,seed:5}),q=hoop(.42,.014,0,6.283,'dotted',L.HUE.unknown,1.2);b.scale.setScalar(.3);g.add(b,q);lookAt(q);g.position.set(...it.pos);bob(g,it.id,1.4);return g}
  /* ---- what waits for you: a lantern, the warmest thing here ---- */
  function ask(it){
    const g=new T.Group(),c=L.HUE.you,k=new T.Mesh(small,shine('#fff1cf',3.2));k.scale.set(.1,.15,.1);const h=glow(c,3.0,1.25,true),b=glass(c,{lit:.95,amp:.11,seed:8,body:.2});b.scale.set(.25,.34,.25);g.add(h,k,b);
    const beam=new T.Mesh(new T.CylinderGeometry(.34,.05,5.6,32,1,true),new T.ShaderMaterial({transparent:true,depthWrite:false,blending:T.AdditiveBlending,side:T.DoubleSide,uniforms:{t:U.t,c:{value:col(c)},k:{value:1}},
      vertexShader:'varying vec2 u;varying vec3 n,v,w;void main(){u=uv;n=normalize(normalMatrix*normal);w=position;vec4 p=modelViewMatrix*vec4(position,1.);v=normalize(-p.xyz);gl_Position=projectionMatrix*p;}',
      fragmentShader:NOISE+'uniform vec3 c;uniform float k,t;varying vec2 u;varying vec3 n,v,w;void main(){float a=pow(1.-u.y,2.)*pow(abs(dot(normalize(n),v)),2.4)*(.35+1.1*n3(vec3(w.x*3.,w.y*.8-t*.35,w.z*3.)));gl_FragColor=vec4(c*a*.5*k,1.);}'}));beam.position.y=2.9;g.add(beam);
    const q=hoop(.46,.018,0,6.283,'solid',c,1.7);g.add(q);lookAt(q);g.position.set(...it.pos);bob(g,it.id,1.3);
    tick.push(t=>{const a=o.still?1:.85+.15*Math.sin(t*1.9);h.material.uniforms.k.value=1.25*a*(g.userData.k==null?1:g.userData.k);beam.material.uniforms.k.value=a*(g.userData.k==null?1:g.userData.k);q.scale.setScalar(.96+.06*a)});return g;
  }
  /* ---- a limit: an arc of light on the water, as far round as it is used ---- */
  function gauge(it){
    const f=it.part.facts[0]||{},share=L.clamp((f.n||0)/(f.of||1),0,1),g=new T.Group(),full=it.part.alert,y=G.water+.03,a0=150,a1=32,c=full?L.HUE.you:'#e9e4d8',run=(a,b)=>{const q=[],n=Math.max(3,Math.ceil(Math.abs(a-b)/5));for(let i=0;i<=n;i++)q.push(V(...L.at(L.lerp(a,b,i/n),it.ring*(lay.tall?.82:1),y)));return new T.CatmullRomCurve3(q)};
    g.add(new T.Mesh(new T.TubeGeometry(run(a0,a1),70,.007,6),shine('#8f9bc4',.8,.6)),new T.Mesh(new T.TubeGeometry(run(a0,a0-Math.max(2.4,118*share)),60,.024,8),shine(c,full?2:1.5)));return g;
  }

  /* ---- the goal: a vessel of living glass, filled with light to the number ---- */
  const liq={top:{value:-1},cam:{value:V()},boost:{value:1}};let fill=0,fill0=0,shell=null;
  function core(it){
    const d=lay.dial,g=new T.Group(),r=G.core,q=r*.93;g.position.set(...it.pos);
    const halo=glow('#5b4bff',r*5.6,.13,true),warm=glow('#ff6fa0',r*3.6,.05);halo.position.z=warm.position.z=-.6;g.add(halo,warm);g.userData.halo=halo;
    if(cine){shell=new T.Mesh(round,new T.MeshPhysicalMaterial({color:'#ffffff',roughness:.02,transmission:1,thickness:1.1,ior:1.28,dispersion:5,attenuationColor:col('#c4bbff'),attenuationDistance:6,envMapIntensity:.5,depthWrite:false}));shell.scale.setScalar(r);g.add(shell)}
    // light in water: walked through along your line of sight, so it has depth
    const body=new T.Mesh(round,new T.ShaderMaterial({transparent:true,depthWrite:false,blending:T.CustomBlending,blendSrc:T.OneFactor,blendDst:T.OneMinusSrcAlphaFactor,uniforms:{...liq,t:U.t,R:{value:q},has:{value:d.frac==null?0:1}},
      vertexShader:`uniform float R;varying vec3 p;void main(){p=position*R;gl_Position=projectionMatrix*modelViewMatrix*vec4(p,1.);}`,
      fragmentShader:NOISE+`uniform float top,R,t,boost,has;uniform vec3 cam;varying vec3 p;
        float sea(vec2 q){return top+(sin(q.x*3.1+t*.9)*cos(q.y*2.7-t*.7)+.5*sin(q.x*5.7-q.y*4.9+t*1.3))*.030;}
        void main(){vec3 rd=normalize(p-cam);float b=dot(p,rd),far=-2.*b,st=far/${cine?'34.':'18.'},j=h31(vec3(gl_FragCoord.xy,3.))*st;vec3 c=vec3(0.);float a=0.,hit=0.;
          for(int i=0;i<${cine?34:18};i++){vec3 q=p+rd*(j+st*float(i));float y=sea(q.xz)-q.y;
            if(y>0.&&has>.5){float h=clamp((q.y+R)/max(.05,top+R),0.,1.);vec3 w=q*1.15+vec3(0.,-t*.07,t*.03);float e=fb3(w+2.2*vec3(n3(w*1.3+t*.05),n3(w*1.3+7.),n3(w*1.3+13.)));
              float s=pow(smoothstep(.36,.86,e),1.6);vec3 k=mix(vec3(.05,.13,.95),vec3(.38,.16,1.2),h);k=mix(k,vec3(1.5,.42,.85),smoothstep(.55,1.,h)*.8);k=mix(k,vec3(.10,.75,1.2),smoothstep(.58,.8,n3(w*.9+30.))*.55);
              float dens=(.10+2.6*s)*st;c+=(1.-a)*k*(.22+2.6*s)*dens*1.15;c+=(1.-a)*vec3(1.5,.75,1.2)*exp(-y*16.)*st*.42;a+=(1.-a)*dens*.75;}
            else{float e=n3(q*2.6+vec3(0.,-t*.12,0.));c+=(1.-a)*vec3(.16,.13,.42)*smoothstep(.55,.95,e)*st*.13*exp(y*1.4);}}
          // the surface itself, where your eye crosses it
          if(has>.5&&abs(rd.y)>1e-3){float s=(top-p.y)/rd.y;vec3 q=p+rd*s;if(s>0.&&s<far){float e=length(q.xz)/sqrt(max(.01,R*R-top*top)),l=.5+.5*sin(q.x*7.+t*.8+n3(q*3.+t*.2)*5.);c+=(vec3(.30,.20,.62)*(.10+.34*l*l)+vec3(1.4,.95,1.5)*pow(e,18.))*.55;a=max(a,.3);}}
          gl_FragColor=vec4(c*boost,clamp(a,0.,.93));}`}));g.add(body);
    // the skin of the glass, drawn last so its light lies over what is inside
    const skin=new T.Mesh(round,new T.ShaderMaterial({transparent:true,depthWrite:false,blending:T.AdditiveBlending,uniforms:{t:U.t,env:{value:studio},amp:{value:.016},seed:{value:2},k:{value:1}},
      vertexShader:WOB+'varying vec3 n,w;void main(){vec3 q;vec3 p=wob(normalize(position),q);n=normalize(mat3(modelMatrix)*q);vec4 a=modelMatrix*vec4(p,1.);w=a.xyz;gl_Position=projectionMatrix*viewMatrix*a;}',
      fragmentShader:`uniform samplerCube env;uniform float k;varying vec3 n,w;void main(){vec3 N=normalize(n),v=normalize(w-cameraPosition);float d=max(0.,-dot(N,v)),f=.035+.965*pow(1.-d,4.2);vec3 r=textureLod(env,reflect(v,N),.4).rgb;
        vec3 film=.5+.5*cos(6.283*(vec3(0.,.33,.67)+pow(1.-d,1.5)*1.25+N.y*.22));vec3 c=r*(f*1.7+.05)+mix(vec3(.55,.42,1.3),film*vec3(1.05,.85,1.25),.6)*pow(1.-d,3.1)*.8;gl_FragColor=vec4(c*k,1.);}`}));skin.scale.setScalar(r);g.add(skin);
    if(d.frac!=null){
      const share=n=>L.clamp((n-d.from)/((d.to-d.from)||1),0,1),belt=(n,k)=>{const y=-q+2*q*share(n),e=Math.sqrt(Math.max(.03,r*r-y*y))+.05,pt=[];for(let i=0;i<=48;i++)pt.push(V(Math.cos(i/48*6.283)*e,y,Math.sin(i/48*6.283)*e));const l=strands(pt,{n:cine?5:3,m:150,amp:.035,color:L.HUE.estimated,op:k,dash:2.6,duty:.6,ends:0});return l};
      // where it would be by now at an even pace: broken light, because that is an estimate
      if(d.low!=null)g.add(belt(d.low,.9),belt(d.high,.9));
      const scale=new T.Group(),num=n=>(Math.round(n*100)/100).toLocaleString();
      for(let i=0;i<=20;i++){const y=(-1+i/10)*q,big=i%5===0,a=Math.asin(L.clamp(y/(r+.16),-1,1)),m=new T.Mesh(small,shine('#f3dcae',big?1.7:.9));m.scale.setScalar(big?.026:.011);m.position.set(Math.cos(a)*(r+.16),Math.sin(a)*(r+.16),0);scale.add(m);
        if(i===0||i===20){const w=words(num(i?d.to:d.from),'#f3dcae',.27,1.35);w.position.set(Math.cos(a)*(r+.16)+.42,Math.sin(a)*(r+.16),0);scale.add(w)}}
      g.add(scale);lookAt(scale);fill=d.frac;
    }else fill=0;
    return g;
  }

  /* ---- the river: what has been, the pace it should keep, and the star it is going to ---- */
  let river=null,ahead=null;
  function stream(){
    const g=new T.Group(),d=lay.dial,past=lay.river.filter(x=>x.past).map(x=>V(...x.p)),fut=lay.river.filter(x=>x.deg<=G.today+.01).map(x=>V(...x.p)),busy=sc.doing.busy;
    river=strands(past,{n:cine?72:40,m:cine?240:170,amp:.40,color:'#3f49ff',to:'#ff8fbe',op:.30,flow:busy?1.2:.10});g.add(river);
    g.add(strands(past,{n:cine?9:6,m:170,amp:.07,color:'#c9d2ff',to:'#fff0d8',op:.95,flow:busy?1.5:.15}));          // the count itself, tight and bright
    ahead=strands(fut,{n:cine?26:15,m:130,amp:.42,color:'#ffb3d2',to:'#7fd4ff',op:.26,dash:3.2,duty:.56});g.add(ahead);
    if(lay.band.length>1){                                                                                              // the pace: a veil between its two edges
      const pos=[],uv=[],idx=[];lay.band.forEach((b,i)=>{pos.push(...b.lo,...b.hi);uv.push(i/(lay.band.length-1),0,i/(lay.band.length-1),1);if(i){const k=i*2;idx.push(k-2,k-1,k,k,k-1,k+1)}});
      const q=new T.BufferGeometry();q.setAttribute('position',new T.Float32BufferAttribute(pos,3));q.setAttribute('uv',new T.Float32BufferAttribute(uv,2));q.setIndex(idx);
      const veil=new T.Mesh(q,new T.ShaderMaterial({transparent:true,depthWrite:false,side:T.DoubleSide,blending:T.AdditiveBlending,uniforms:{t:U.t,c:{value:col(L.HUE.estimated)},go:{value:1},k:{value:1}},vertexShader:'varying vec2 u;void main(){u=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
        fragmentShader:NOISE+'uniform vec3 c;uniform float t,go,k;varying vec2 u;void main(){if(u.x>go)discard;float e=min(u.y,1.-u.y)*2.,s=fb3(vec3(u.x*16.-t*.06,u.y*2.6,t*.07));gl_FragColor=vec4(c*(.012+.075*s*s+.045*pow(1.-e,3.))*smoothstep(0.,.05,u.x)*k,1.);}'}));g.add(veil);g.userData.veil=veil;
      for(const e of ['lo','hi'])g.add(strands(lay.band.map(b=>V(...b[e])),{n:2,m:150,amp:.02,color:L.HUE.estimated,op:.55,dash:2.6,duty:.6,ends:0}));
    }
    const star=V(...lay.star);const s=new T.Group();s.position.copy(star);s.add(glow('#ffd79a',2.3,.62,true));const k=new T.Mesh(small,shine('#fff3da',3));k.scale.setScalar(.085);s.add(k);g.add(s);
    const day=t=>new Date(t*1000).toLocaleDateString(undefined,{day:'numeric',month:'short'});
    const tag=(t,p,h,c,k2)=>{const m=words(t,c,h,k2);m.position.copy(p);g.add(m);lookAt(m)};
    if(d.end)tag(day(d.end-1),star.clone().add(V(0,.5,0)),.3,'#ffe2b4',1.2);
    if(d.start){tag(day(d.start),past[0].clone().add(V(-.1,-.42,0)),.26,'#b9c3ea',.95);tag('Today',V(...lay.line[lay.line.length-1].p).add(V(.1,-.5,.35)),.27,'#fff1d6',1.2)}
    lay.weeks.forEach(w=>{const m=new T.Mesh(small,shine(w.past?'#d9cfff':'#7f8bb0',w.past?1.5:.8));m.scale.setScalar(.018);m.position.set(...w.p);g.add(m)});
    lay.line.forEach((x,i)=>{if(!x.now&&(!i||x.n===lay.line[i-1].n))return;const m=new T.Mesh(small,shine('#fff8ea',x.now?3:2));m.scale.setScalar(x.now?.075:.045);m.position.set(...x.p);g.add(m);if(x.now){const h=glow('#ffe9cf',1.5,1.1);h.position.copy(m.position);g.add(h)}});
    return g;
  }

  /* ---- still water: the scene drawn again from under it, broken by ripples ---- */
  const water=(()=>{
    const rt=keep(new T.WebGLRenderTarget(4,4,{type:T.HalfFloatType})),mc=new T.PerspectiveCamera(),mat=new T.Matrix4(),Y=G.water;
    const m=new T.Mesh(keep(new T.CircleGeometry(15,96)),keep(new T.ShaderMaterial({transparent:true,depthWrite:false,uniforms:{t:{value:rt.texture},m:{value:mat},tm:U.t,go:{value:1}},
      vertexShader:'uniform mat4 m;varying vec4 q;varying vec3 w;void main(){vec4 a=modelMatrix*vec4(position,1.);w=a.xyz;q=m*a;gl_Position=projectionMatrix*viewMatrix*a;}',
      fragmentShader:NOISE+`uniform sampler2D t;uniform float tm,go;varying vec4 q;varying vec3 w;
        float hgt(vec2 p){float r=length(p);return fb3(vec3(p*.75+vec2(tm*.06,-tm*.04),tm*.10))*.8+n3(vec3(p*2.6,tm*.3))*.05+sin(r*5.2-tm*.9)*.045*exp(-r*.22);}
        void main(){vec2 p=w.xz;float e=.05;vec2 g=vec2(hgt(p+vec2(e,0.))-hgt(p-vec2(e,0.)),hgt(p+vec2(0.,e))-hgt(p-vec2(0.,e)))/(2.*e);vec3 v=normalize(cameraPosition-w),n=normalize(vec3(-g.x*.30,1.,-g.y*.30));
          vec2 u=q.xy/q.w;vec3 c=vec3(0.);float s=0.;for(int i=0;i<${cine?6:4};i++){float k=float(i)/${cine?'6.':'4.'};vec2 o=g*vec2(.026,.060)*(.55+k*.9);c+=min(texture2D(t,u+o).rgb,vec3(5.));s+=1.;}c/=s;
          float f=.05+.95*pow(1.-max(0.,dot(n,v)),4.),r=length(p*vec2(.88,1.)),a=smoothstep(13.,5.,r)*go;vec3 l=vec3(.004,.006,.016)+c*(f*1.15+.17);l+=vec3(.55,.5,.95)*pow(max(0.,dot(n,normalize(v+vec3(-.4,.8,-.6)))),90.)*.25;
          gl_FragColor=vec4(l,a*.94);}`})));
    m.rotation.x=-Math.PI/2;m.position.y=Y;m.renderOrder=-1;scene.add(m);
    return {mesh:m,size(w,h){const k=cine?.6:.42;rt.setSize(Math.max(2,w*k|0),Math.max(2,h*k|0))},draw(){
      mc.copy(cam,false);mc.position.set(cam.position.x,2*Y-cam.position.y,cam.position.z);const l=V(0,0,-1).applyQuaternion(cam.quaternion);l.y*=-1;mc.up.set(0,1,0);mc.lookAt(mc.position.clone().add(l));mc.updateMatrixWorld();mc.projectionMatrix.copy(cam.projectionMatrix);
      // nothing under the water may be mirrored: the near plane is the water itself
      const p=new T.Plane(V(0,1,0),-Y+.0).applyMatrix4(mc.matrixWorldInverse),c4=new T.Vector4(p.normal.x,p.normal.y,p.normal.z,p.constant),e=mc.projectionMatrix.elements,z=new T.Vector4((Math.sign(c4.x)+e[8])/e[0],(Math.sign(c4.y)+e[9])/e[5],-1,(1+e[10])/e[14]);
      c4.multiplyScalar(2/c4.dot(z));e[2]=c4.x;e[6]=c4.y;e[10]=c4.z+1;e[14]=c4.w;
      mat.set(.5,0,0,.5,0,.5,0,.5,0,0,.5,.5,0,0,0,1).multiply(mc.projectionMatrix).multiply(mc.matrixWorldInverse);
      m.visible=false;if(shell)shell.visible=false;R.setRenderTarget(rt);R.clear();R.render(scene,mc);m.visible=true;if(shell)shell.visible=true;
    }};
  })();

  /* ---- far away: stars, and banks of lit mist that slide past each other as you move ---- */
  const dots=(n,seed0,at0,vs,fs)=>{const p=new Float32Array(n*3),s=new Float32Array(n);let q=seed0;const rnd=()=>(q=q*16807%2147483647)/2147483647;for(let i=0;i<n;i++){p.set(at0(rnd),i*3);s[i]=rnd()}const g=new T.BufferGeometry();g.setAttribute('position',new T.BufferAttribute(p,3));g.setAttribute('s',new T.BufferAttribute(s,1));
    const m=new T.Points(g,new T.ShaderMaterial({transparent:true,depthWrite:false,blending:T.AdditiveBlending,uniforms:{t:U.t,h:{value:900}},vertexShader:'attribute float s;uniform float t,h;varying float a,w;'+vs,fragmentShader:'varying float a,w;'+fs}));m.frustumCulled=false;scene.add(m);return m};
  const stars=dots(cine?3200:1900,11,r=>{const y=r()*2-1,a=r()*6.283,k=Math.sqrt(1-y*y);return [Math.cos(a)*k*90,y*90,Math.sin(a)*k*90]},'void main(){float z=pow(s,9.);gl_PointSize=max(1.4,h*(.0017+.0062*z));a=.13+1.7*z;w=fract(position.x*3.7);gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}','void main(){float d=length(gl_PointCoord-.5);gl_FragColor=vec4(mix(vec3(.62,.78,1.),vec3(1.,.80,.66),w)*a*smoothstep(.5,.05,d),1.);}');
  const dust=dots(cine?1500:420,7,r=>{const a=r()*6.283,q=2.6+Math.pow(r(),.75)*9;return [Math.cos(a)*q,-.4+r()*6.8,Math.sin(a)*q]},'void main(){vec3 p=position;p.x+=sin(t*.07+s*40.)*.6;p.y+=sin(t*.09+s*91.)*.45;vec4 v=modelViewMatrix*vec4(p,1.);gl_PointSize=clamp(h*(.010+.030*s*s)/-v.z,1.,16.);a=(.06+.42*s*s*s)*(.6+.4*sin(t*.6+s*50.));w=s;gl_Position=projectionMatrix*v;}','void main(){float d=length(gl_PointCoord-.5);gl_FragColor=vec4(mix(vec3(.75,.66,1.),vec3(1.,.82,.62),step(.6,fract(w*7.)))*a*smoothstep(.5,.0,d),1.);}');
  const mist=[[-7.5,1.2,-7,13,6.5,'#3344b8',.04],[7.5,3.4,-8.5,13,8,'#1a6a80',.042],[1,5.5,-11,17,8,'#5a2f80',.026],[-3,-.2,6.5,9,2.4,'#30309a',.03]].map(([x,y,z,w,h,c,k],i)=>{const m=new T.Mesh(pane,new T.ShaderMaterial({transparent:true,depthWrite:false,blending:T.AdditiveBlending,uniforms:{t:U.t,c:{value:col(c)},k:{value:k},i:{value:i*13.7}},vertexShader:'varying vec2 u;void main(){u=uv*2.-1.;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
    fragmentShader:NOISE+'uniform vec3 c;uniform float k,i,t;varying vec2 u;void main(){float d=length(u);if(d>1.)discard;vec3 p=vec3(u*vec2(2.2,1.6)+i,t*.018+i);float w=fb3(p*.8);float a=smoothstep(.30,.85,fb3(p*1.5+w*2.4))*pow(1.-d*d,1.6);gl_FragColor=vec4(c*a*k*3.2,1.);}'}));m.position.set(x,y,z);m.scale.set(w,h,1);scene.add(m);return m});

  /* ---- the picture after the picture: glow, depth of field, film ---- */
  const quad=new T.Mesh(new T.PlaneGeometry(2,2)),qs=new T.Scene(),qc=new T.OrthographicCamera(-1,1,1,-1,0,1);qs.add(quad);quad.frustumCulled=false;
  const VS='varying vec2 u;void main(){u=uv;gl_Position=vec4(position.xy,0.,1.);}',pass=(fs,un)=>keep(new T.ShaderMaterial({vertexShader:VS,fragmentShader:fs,uniforms:un,depthTest:false,depthWrite:false}));
  const run=(m,t)=>{quad.material=m;R.setRenderTarget(t);R.render(qs,qc)};
  const P={
    down:pass('uniform sampler2D t;uniform vec2 px;uniform float cut;varying vec2 u;void main(){vec3 s=texture2D(t,u).rgb*4.;s+=texture2D(t,u+px).rgb+texture2D(t,u-px).rgb+texture2D(t,u+vec2(px.x,-px.y)).rgb+texture2D(t,u+vec2(-px.x,px.y)).rgb;s/=8.;if(cut>0.){s=min(s,vec3(7.));float l=max(s.r,max(s.g,s.b));s*=smoothstep(cut*.35,cut*1.8,l);}gl_FragColor=vec4(s,1.);}',{t:{value:null},px:{value:new T.Vector2()},cut:{value:0}}),
    up:pass('uniform sampler2D t,b;uniform vec2 px;uniform float k;varying vec2 u;void main(){vec3 s=vec3(0.);s+=texture2D(t,u+vec2(-2.,0.)*px).rgb+texture2D(t,u+vec2(2.,0.)*px).rgb+texture2D(t,u+vec2(0.,2.)*px).rgb+texture2D(t,u+vec2(0.,-2.)*px).rgb;s+=2.*(texture2D(t,u+px).rgb+texture2D(t,u-px).rgb+texture2D(t,u+vec2(px.x,-px.y)).rgb+texture2D(t,u+vec2(-px.x,px.y)).rgb);gl_FragColor=vec4(texture2D(b,u).rgb+s/12.*k,1.);}',{t:{value:null},b:{value:null},px:{value:new T.Vector2()},k:{value:.92}}),
    dof:pass(`uniform sampler2D t,z;uniform vec2 px;uniform float n,f,at,near;varying vec2 u;
      float coc(vec2 q){float d=texture2D(z,q).r;d=n*f/(f-d*(f-n));return d>90.?0.:clamp((abs(d-at)-near)/(near*2.),0.,1.);}
      void main(){float c=coc(u),w=1.;vec3 s=texture2D(t,u).rgb;for(int i=1;i<34;i++){float a=float(i)*2.39996,r=sqrt(float(i)/34.);vec2 q=u+vec2(cos(a),sin(a))*r*px*8.;float k=smoothstep(r-.25,r+.05,coc(q))+.0001;s+=min(texture2D(t,q).rgb,vec3(7.))*k;w+=k;}gl_FragColor=vec4(s/w,c);}`,{t:{value:null},z:{value:null},px:{value:new T.Vector2()},n:{value:.1},f:{value:220},at:{value:16},near:{value:6}}),
    out:pass(`uniform sampler2D t,g,d;uniform float gk,dk,tm,gr;varying vec2 u;
      vec3 aces(vec3 x){return clamp((x*(2.51*x+.03))/(x*(2.43*x+.59)+.14),0.,1.);}float h(vec2 p){return fract(sin(dot(p,vec2(12.9898,78.233)))*43758.5453);}
      vec3 at(vec2 q){vec3 c=texture2D(t,q).rgb;if(dk>0.){vec4 b=texture2D(d,q);c=mix(c,b.rgb,smoothstep(.02,.35,b.a));}return c;}
      void main(){vec2 q=u-.5;float e=dot(q,q);vec3 c=at(u);${cine?'vec2 s=q*e*.010;c.r=at(u+s).r;c.b=at(u-s).b;':''}
        c+=texture2D(g,u).rgb*gk;c*=1.-e*.85;c=aces(c*1.18);c=pow(c,vec3(1./2.2));c=mix(vec3(dot(c,vec3(.3,.59,.11))),c,1.08);c+=(h(u*917.+tm)-.5)*gr;gl_FragColor=vec4(c,1.);}`,{t:{value:null},g:{value:null},d:{value:null},gk:{value:cine?.36:.34},dk:{value:cine?1:0},tm:{value:0},gr:{value:cine?.020:.012}}),
  };
  let RT=null;
  function targets(w,h){
    if(RT)RT.all.forEach(t=>t.dispose());
    const mk=(a,b,x)=>new T.WebGLRenderTarget(Math.max(2,a|0),Math.max(2,b|0),{type:T.HalfFloatType,depthBuffer:false,...(x||{})}),main=mk(w,h,{samples:4,depthBuffer:true});if(cine){main.depthTexture=new T.DepthTexture(w,h);main.depthTexture.type=T.UnsignedIntType}
    const down=[],up=[];for(let i=1;i<=6;i++){down.push(mk(w>>i,h>>i));if(i<6)up.push(mk(w>>i,h>>i))}
    const dof=cine?mk(w>>1,h>>1):null;RT={main,down,up,dof,all:[main,...down,...up,...(dof?[dof]:[])]};water.size(w,h);
  }
  function resize(w,h,ratio){W=w;H=h;DPR=Math.min(ratio||1,o.px);R.setPixelRatio(DPR);R.setSize(w,h,false);cam.aspect=w/h;cam.updateProjectionMatrix();const s=R.getDrawingBufferSize(new T.Vector2());targets(s.x,s.y);stars.material.uniforms.h.value=dust.material.uniforms.h.value=s.y}

  /* ---- a scene, and a change to one ---- */
  const kept=new Set([round,small,pane]);
  const wipe=g=>g&&g.traverse(m=>{if(m.isMesh||m.isLine||m.isPoints){if(m.geometry&&!kept.has(m.geometry))m.geometry.dispose();if(m.material){if(m.material.map)m.material.map.dispose();m.material.dispose()}}});
  function set(s,layout,isNew){
    const was=new Map([...parts].map(([k,v])=>[k,v.born])),f0=fill;
    if(group){scene.remove(group);wipe(group)}
    sc=s;lay=layout;tick=[];parts=new Map();group=new T.Group();scene.add(group);shell=null;
    const st=stream();group.add(st);parts.set('dial',{obj:st,born:was.get('dial')});
    const make1={core,drop,next,seed,spark,hollow,ask,gauge};
    for(const it of lay.items){const g=make1[it.kind]?make1[it.kind](it):null;if(!g)continue;group.add(g);parts.set(it.id,{obj:g,it,extra:group.children.filter(c=>c.userData.of===it.id),born:was.get(it.id),base:g.position.clone(),scale:g.scale.x})}
    const a=L.assembly(lay,sc.attention);for(const [id,p] of parts)p.born=isNew?time+(a[id]==null?.6:a[id]):p.born==null?time+.1:p.born;
    fill0=isNew?0:f0;end=isNew?time+a.end:Math.max(end,time+1.6);fillAt=isNew?(parts.get('goal')||{born:time}).born+.35:time;
  }
  let fillAt=0;
  /* one part looked at: the others step back into the dark, never away */
  function see(id){focus=id}
  function dim(g,k){g.userData.k=k;g.traverse(m=>{const x=m.material;if(!x)return;if(x.uniforms){if(x.uniforms.k){if(x.userData.k0==null)x.userData.k0=x.uniforms.k.value;x.uniforms.k.value=x.userData.k0*k}return}if(x.userData.op==null)x.userData.op=x.opacity;x.opacity=x.userData.op*k})}
  function draw(c,t){
    time=t;const quick=o.still;U.t.value=quick?3.7:t;
    const e=L.eye(c);cam.position.set(...e);cam.lookAt(c.x,c.y,c.z);cam.updateMatrixWorld();liq.cam.value.set(e[0],e[1]-G.coreY,e[2]);let going=false;
    for(const [id,p] of parts){
      const k=quick?1:L.clamp((t-p.born)/1.25,0,1),q=L.out3(k),it=p.it;p.obj.visible=k>0;
      if(!it){const go=quick?1:L.clamp((t-p.born)/2.6,0,1)*1.001;p.obj.traverse(m=>{if(m.material&&m.material.uniforms&&m.material.uniforms.go)m.material.uniforms.go.value=go});continue}
      (p.extra||[]).forEach(x=>{x.visible=k>.3;x.material.uniforms.go.value=quick?1:L.clamp((t-p.born-.35)/1.1,0,1)*1.001});
      p.obj.scale.setScalar(p.scale*(it.kind==='gauge'?1:Math.max(.001,L.back(k))));const lift=p.obj.userData.lift||0;
      if(it.kind==='seed'||it.kind==='spark'||it.kind==='hollow'){const f=1+(1-q)*.9;p.obj.position.set(p.base.x*f,G.coreY+(p.base.y-G.coreY)*f+lift,p.base.z-(1-q)*3)}
      else if(it.kind==='core')p.obj.position.y=p.base.y+(quick?0:Math.sin(t*.4)*.03);
      else if(it.kind!=='gauge')p.obj.position.y=p.base.y-(1-q)*1.2+lift;
      const want=!focus||focus===id?1:it.kind==='core'?.5:.22,h=p.dim==null?1:p.dim,n=quick?want:h+(want-h)*.1;if(Math.abs(n-h)>.002||p.dim==null){p.dim=n;dim(p.obj,n);(p.extra||[]).forEach(x=>dim(x,n));going=true}
    }
    {const k=quick?1:L.out3((t-fillAt)/2.2),f=L.lerp(fill0,fill,k),r=G.core*.93;liq.top.value=-r+2*r*L.clamp(f,.015,.985);liq.boost.value=focus&&focus!=='goal'?.55:1}
    water.mesh.material.uniforms.go.value=quick?1:L.clamp((t-(parts.get('dial')||{born:0}).born)/1.4,0,1);
    tick.forEach(f=>f(quick?3.7:t,cam));mist.forEach(m=>m.quaternion.copy(cam.quaternion));R.info.reset();
    water.draw();R.setRenderTarget(RT.main);R.clear();R.render(scene,cam);const calls=R.info.render.calls,tri=R.info.render.triangles;
    let src=RT.main.texture;P.down.uniforms.cut.value=.8;for(let i=0;i<6;i++){const z=i?RT.down[i-1]:RT.main;P.down.uniforms.t.value=src;P.down.uniforms.px.value.set(1/z.width,1/z.height);run(P.down,RT.down[i]);P.down.uniforms.cut.value=0;src=RT.down[i].texture}
    for(let i=4;i>=0;i--){P.up.uniforms.t.value=src;P.up.uniforms.b.value=RT.down[i].texture;P.up.uniforms.px.value.set(.5/RT.down[i+1].width,.5/RT.down[i+1].height);run(P.up,RT.up[i]);src=RT.up[i].texture}
    if(cine){const u=P.dof.uniforms;u.t.value=RT.main.texture;u.z.value=RT.main.depthTexture;u.px.value.set(1/RT.main.width,1/RT.main.height);u.at.value=c.dist;u.near.value=focus?3.6:7;run(P.dof,RT.dof);P.out.uniforms.d.value=RT.dof.texture}
    P.out.uniforms.t.value=RT.main.texture;P.out.uniforms.g.value=src;P.out.uniforms.tm.value=quick?0:t%7;run(P.out,null);stat={calls,triangles:tri};
    return t<end||going;
  }
  let stat={};
  /* what a frame of this really costs here: drawn in a row and waited for, so the screen's own rate doesn't hide it */
  function bench(c,n){
    const gl=R.getContext(),b=new Uint8Array(4),out=[],t0=time,wait=()=>gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,b);
    draw(c,t0);wait();draw(c,t0);wait();for(let i=0;i<(n||10);i++){const a=performance.now();draw(c,t0);wait();out.push(performance.now()-a);if(out.reduce((x,y)=>x+y,0)>900)break}
    out.sort((x,y)=>x-y);return out[out.length>>1];
  }
  const name=(()=>{try{const gl=R.getContext(),x=gl.getExtension('WEBGL_debug_renderer_info');return String(gl.getParameter(x?x.UNMASKED_RENDERER_WEBGL:gl.RENDERER)||'')}catch(e){return ''}})();
  let dead=false;canvas.addEventListener('webglcontextlost',e=>{e.preventDefault();dead=true;if(o.onLost)o.onLost()});
  return {level:o.level,name,soft:/swiftshader|llvmpipe|software|basic render/i.test(name),set,see,resize,bench,
    draw(c,t){return dead?false:draw(c,t)},skip(){for(const p of parts.values())p.born=-99;fillAt=-99;end=0},
    info:()=>({...stat,w:RT?RT.main.width:0,h:RT?RT.main.height:0}),
    stop(){dead=true;wipe(group);for(const x of [stars,dust,...mist])if(x){if(!kept.has(x.geometry))x.geometry.dispose();x.material.dispose()}clean.forEach(x=>x.dispose&&x.dispose());if(RT)RT.all.forEach(t=>t.dispose());R.dispose();R.forceContextLoss()}};
}
