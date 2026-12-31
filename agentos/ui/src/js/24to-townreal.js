/* ================= The Town, drawn the way a photograph is taken =================
   A town whose view says `real` (GV.peak in 24tl) goes through this file: a hill town in winter, at the
   blue hour, seen through a long lens. Asked for with a list of ten techniques and "the town must go
   through these renders to make it look real".

    1 Wave function collapse  trCollapse   which house stands beside which on the hill
    2 Domain warping          trRidge      the mountains' ridges, and the layers in their rock
    3 Slope-based snow        TR_LAND_F    lies where a face looks up, slides off where it is steep
    4 Flow map                trFlow       the river goes round its rocks, and carries its foam along
    5 Verlet cloth            trCloth      the flags, in your departments' colours
    6 Atmospheric scattering  trSky        the sky is worked out from the sun's height; so is the haze
    7 Volumetric clouds       TR_CLOUD_F   marched through, lit from above, cut by what stands in them
    8 Blue hour               trLight      sky light only; the warm light is the windows' own
    9 Telephoto               GV.peak.fov  a long lens far back: the mountains stand close behind
   10 Alpenglow               TR_LAND_F    the last sun on what is higher than the earth's shadow

   The picture is drawn once into a buffer with its depth (trRender), then finished: how much sky each
   point sees (a height map of the town, so every wall has a soft shadow at its foot), the light that
   falls out of the windows, the air in between, the clouds, a little bloom.

   What means something still does: departments open because somebody works, the flags are their
   colours. The hill's houses, the bridge, the river and the mountains are scenery.
   Cost: needs a graphics card (OF3.hq); without one the same town is drawn by 24tj's plain path.
   GUI and SUI: this. TUI: nothing to draw. */
var TR={box:null,rt:null,u:null,cloth:null,river:null,el:0,sky:null,lost:0};
function trOn(){return !!(OF3.hq&&OF3.island&&typeof GR==='object'&&GR.view&&GR.view.real&&ISL.SET&&ISL.SET.grand)}
function trUF(x,z){return [x*TG_RT[0]+z*TG_RT[1],x*TG_F[0]+z*TG_F[1]]}
function trXZ(u,f){return [TG_RT[0]*u+TG_F[0]*f,TG_RT[1]*u+TG_F[1]*f]}
var TR_FBM=(x,y,n)=>{let a=.5,s=0,t=0;for(let i=0;i<n;i++){s+=a*islNoise(x,y);t+=a;a*=.5;const q=x*1.6-y*1.2+7.1;y=x*1.2+y*1.6+3.7;x=q}return s/t};

/* ---------------- the land ---------------- */
var TR_STEP=.62;
/* The hill the houses climb: an oval, in steps, with a level top for the great hall. */
var TR_TOP=-3.4;                       // the summit is left of the middle; a lower shoulder stands to the right
function trHillE(c,u,f){const n=(TR_FBM(u*.19+4,f*.19,3)-.5)*.42;return [Math.hypot((u-TR_TOP)/(c.a*.86),(f-c.q)/c.b)+n*.6,Math.hypot((u-9.5)/(c.a*.62),(f-c.q-1.2)/(c.b*.8))+n]}
function trHillRaw(sh,u,f){const c=sh.crag,e=trHillE(c,u,f),k=(x,p)=>Math.pow(Math.max(0,Math.min(1,(1.05-x)/.86)),p);return Math.max(c.rise*k(e[0],1.22),c.rise*.56*k(e[1],.95))}
function trHillStep(sh,u,f){const h=trHillRaw(sh,u,f)/TR_STEP,k=Math.floor(h);return (k+islSmooth(.72,1,h-k))*TR_STEP}
function trHillDist(sh,x,z){const [u,f]=trUF(x,z),c=sh.crag,e=trHillE(c,u,f);return (Math.min(...e)-1.02)*c.b}
/* ridges that were bent before they were cut: noise moved by noise, moved by noise */
function trRidge(u,f){
  const wx=(TR_FBM(u*.013+3,f*.013,3)-.5)*46,wy=(TR_FBM(u*.013+31,f*.013+17,3)-.5)*46,x=(u+wx)*.0135,y=(f+wy)*.0135;
  let a=1,s=0,w=1,px=x,py=y,t=0;for(let i=0;i<6;i++){let r=1-Math.abs(islNoise(px+i*9.7,py-i*4.3)*2-1);r=r*r*w;w=Math.min(1,Math.max(0,r*1.7));s+=r*a;t+=a;a*=.5;const q=px*1.7-py*1.1;py=px*1.1+py*1.7;px=q}
  return s/t;
}
function trRiverF(u){return TR.f0+Math.sin(u*.085+.6)*1.7+Math.sin(u*.031)*2.4}
/* the height of everything that isn't the town's own ground */
function trLand(u,f){
  const sea=ISL.sea,rf=trRiverF(u),d=Math.abs(f-rf),n=TR_FBM(u*.16,f*.16,4)-.5,bank=islSmooth(TR.rw-.8,TR.rw+2.6,d+n*2.2);
  let y=sea-1.1+bank*(1.55+n*1.5);
  const near=Math.max(0,f-rf-TR.rw);y+=islSmooth(1,16,near)*(1.2+n*3);
  const back=Math.max(0,rf-TR.rw-f),side=islSmooth(17,58,Math.abs(u)+n*14);y+=side*islSmooth(2,40,back)*(9+n*14);
  if(TR.pier){const q=TR.pier,e=islSmooth(3.4,1.1,Math.hypot(u-q[0],f-q[1]));y+=(Math.max(y,q[2])-y)*e}
  const m=islSmooth(26,105,back+Math.abs(u)*.24);if(m>0){const r=trRidge(u,f),v=1-.55*Math.exp(-Math.pow((u-8)/30,2));y+=m*(3+r*GR.view.peak*v*(.72+.5*islNoise(u*.011+9,f*.011)))}
  return y;
}
function trTerrain(S,sh){
  const T=OF3.T,A=300,R=250,f1=TR.f0+34,pos=new Float32Array((A+1)*(R+1)*3),idx=new Uint32Array(A*R*6);
  for(let j=0,k=0;j<=R;j++){const t=j/R,f=f1-t*62-Math.pow(t,3.2)*250,wd=40+Math.max(0,f1-f)*.52;
    for(let i=0;i<=A;i++){const s=i/A*2-1,u=wd*(s*.55+s*s*s*.45)*1.25,p=trXZ(u,f);let y=trLand(u,f);
      const dd=islDist(sh,p[0],p[1]);if(dd<.6)y=Math.min(y,ISL.sea+.2)-3.4*(1-islSmooth(-.4,.6,dd));pos[k++]=p[0];pos[k++]=y;pos[k++]=p[1]}}
  for(let j=0,k=0;j<R;j++)for(let i=0;i<A;i++){const p=j*(A+1)+i,q=p+A+1;idx[k++]=p;idx[k++]=p+1;idx[k++]=q;idx[k++]=q;idx[k++]=p+1;idx[k++]=q+1}
  const g=new T.BufferGeometry();g.setAttribute('position',new T.BufferAttribute(pos,3));g.setIndex(new T.BufferAttribute(idx,1));g.computeVertexNormals();
  if(g.attributes.normal.getY(Math.floor(A/2))<0){for(let i=0;i<idx.length;i+=3){const t=idx[i];idx[i]=idx[i+1];idx[i+1]=t}g.computeVertexNormals()}
  const m=new T.Mesh(g,new T.ShaderMaterial({uniforms:TR.u,vertexShader:'varying vec3 vP,vN;void main(){vP=position;vN=normal;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',fragmentShader:TR_LAND_F}));
  m.frustumCulled=false;m.userData.keep=1;S.add(m);GR.farH=(x,z)=>{const q=trUF(x,z);return trLand(q[0],q[1])};
}
var TR_NOISE=`uniform sampler2D uNz;
  // read by hand: a card's own blending has 256 steps between two texels, and a slope taken from that is stripes
  float nT(ivec2 i){return texelFetch(uNz,i&255,0).r;}
  float nN(vec2 p){vec2 b=floor(p),f=p-b;ivec2 i=ivec2(b);f=f*f*f*(f*(f*6.-15.)+10.);return mix(mix(nT(i),nT(i+ivec2(1,0)),f.x),mix(nT(i+ivec2(0,1)),nT(i+ivec2(1,1)),f.x),f.y);}
  float nF(vec2 p){float a=.5,s=0.;for(int i=0;i<5;i++){s+=a*nN(p);a*=.5;p=mat2(1.6,1.2,-1.2,1.6)*p+vec2(7.1,3.7);}return s/.97;}
`;
var TR_LAND_F=TR_NOISE+`varying vec3 vP,vN;uniform vec3 uAmbS,uAmbG,uSunD,uSunC,uAlpC,uKeyD,uKeyC;uniform float uShadow,uSea,uAlp;
  float h3(vec3 p){p=fract(p*.1031);p+=dot(p,p.zyx+31.32);return fract((p.x+p.y)*p.z);}
  // noise in the rock itself, with its slope: a cliff is not a map pulled down its side
  vec4 nD(vec3 x){vec3 i=floor(x),w=fract(x),u=w*w*w*(w*(w*6.-15.)+10.),du=30.*w*w*(w*(w-2.)+1.);
    float a=h3(i),b=h3(i+vec3(1,0,0)),c=h3(i+vec3(0,1,0)),d=h3(i+vec3(1,1,0)),e=h3(i+vec3(0,0,1)),f=h3(i+vec3(1,0,1)),g=h3(i+vec3(0,1,1)),h=h3(i+vec3(1,1,1));
    float k1=b-a,k2=c-a,k3=e-a,k4=a-b-c+d,k5=a-c-e+g,k6=a-b-e+f,k7=-a+b+c-d+e-f-g+h;
    return vec4(a+k1*u.x+k2*u.y+k3*u.z+k4*u.x*u.y+k5*u.y*u.z+k6*u.z*u.x+k7*u.x*u.y*u.z,du*vec3(k1+k4*u.y+k6*u.z+k7*u.y*u.z,k2+k5*u.z+k4*u.x+k7*u.z*u.x,k3+k6*u.x+k5*u.y+k7*u.x*u.y));}
  void main(){
    vec3 N=normalize(vN);float far=smoothstep(30.,130.,length(vP.xz));vec2 q=vP.xz;float px=clamp(length(fwidth(vP)),0.,4.);if(!(px>=0.))px=1.;
    float sc=mix(1.3,.17,far),a=.5,cr=0.,t=0.;vec3 g=vec3(0.),x=vP*vec3(1.,.8,1.)*sc;x+=(nD(x*.37).yzw)*.35;
    for(int i=0;i<6;i++){float fade=smoothstep(.9,.35,px*sc*pow(2.03,float(i)));if(i==0)fade=1.;if(fade<=0.)break;vec4 n=nD(x);float r=n.x*2.-1.,rg=1.-abs(r);if(i>0&&i<4){cr+=a*mix(n.x,rg*rg,.55)*fade+a*.42*(1.-fade);g+=a*fade*mix(n.yzw,-sign(r)*2.*rg*n.yzw,.4);}else{cr+=a*n.x*fade+a*.5*(1.-fade);g+=a*n.yzw*fade;}t+=a;a*=.52;x=x*2.03+vec3(7.1,3.7,1.3);}
    cr/=t;g/=t;vec3 gt=g-N*dot(g,N);vec3 M=normalize(N-gt*mix(.42,1.05,far)*(1.3-N.y*.75));
    float h0=cr,st=nN(vec2(vP.y*mix(1.6,.34,far)+nF(q*.06)*5.,nF(q*.03)*3.));
    vec3 rock=mix(vec3(.052,.056,.066),vec3(.17,.165,.165),st*.35+cr*.75);
    vec3 low=mix(vec3(.07,.085,.055),vec3(.15,.13,.085),nF(q*1.1));rock=mix(low,rock,smoothstep(.93,.72,N.y)*(1.-far)+far);
    rock=mix(vec3(.13,.125,.12)*(.7+.6*cr),rock,smoothstep(uSea+.05,uSea+.7,vP.y));
    // snow: on what looks up; the wind takes it off the ridges; none where water reaches
    float sl=M.y+(cr-.5)*.5+smoothstep(6.,46.,vP.y)*.1,sn=smoothstep(mix(.7,.55,far),mix(.84,.7,far),sl)*smoothstep(uSea+.1,uSea+.55,vP.y+(cr-.5)*.5);
    vec3 al=mix(rock,vec3(.82,.86,.93),sn);
    // sky light, what is left of the sun, and the last of it on the heights
    float up=M.y*.5+.5,cav=smoothstep(.1,.75,h0);
    vec3 c=al*(mix(uAmbG,uAmbS,up*up)*(.62+.5*cav));
    c+=al*uSunC*max(dot(M,uSunD),0.)*smoothstep(-2.,3.,vP.y);c+=al*uKeyC*max(dot(M,uKeyD),0.);
    float lit=smoothstep(uShadow-7.,uShadow+9.,vP.y+(cr-.5)*4.)*far;
    c+=al*uAlpC*uAlp*lit*pow(max(dot(M,normalize(uSunD+vec3(0.,.12,0.))),0.),.8)*(.35+.65*sn);
    gl_FragColor=vec4(c,1.);
  }`;

/* ---------------- 1: wave function collapse ----------------
   Every plot on the hill starts as everything it could be. The plot with the least left to choose from
   is settled first, and what it rules out for its neighbours is ruled out for theirs. */
var TR_TILE=(()=>{const t=[];[1,2,3].forEach(h=>{t.push({r:'g',h,w:[2.2,3.4,1.6][h-1]});t.push({r:'t',h,w:[1.8,3,1.8][h-1]});t.push({r:'f',h,w:[1.6,2.2,1.2][h-1]})});
  t.push({r:'h',h:4,w:.5},{r:'s',h:0,w:1.5},{r:'y',h:0,w:1.1});return t})();
/* may b stand after a? d 0: beside it along the terrace, 1: on the terrace below it */
function trFits(a,b,d){
  if(!d){
    if(a.r==='s'&&b.r==='s')return false;                          // one stair wide
    if(a.r==='y'&&b.r==='y')return false;
    if(a.r==='g'&&b.r==='g')return a.h===b.h;                      // a row under one ridge
    if(a.r==='t'&&b.r==='t')return a.h!==b.h;                      // two gables never share a gutter
    if((a.r==='g'&&b.r==='t')||(a.r==='t'&&b.r==='g'))return a.h!==b.h;
    return !(a.r==='h'&&b.r==='h');
  }
  if(a.r==='s'||b.r==='s'){const o=a.r==='s'?b:a;return o.r==='s'||o.r==='y'||o.r==='f'}      // a stair leads somewhere
  if(a.r==='h'||b.r==='h')return a.h!==b.h||a.r!==b.r;
  return !(a.r==='y'&&b.r==='y');
}
function trCollapse(cells,rnd){
  const N=TR_TILE.length,ok=[0,1].map(d=>TR_TILE.map(a=>TR_TILE.map(b=>trFits(a,b,d)))),at=new Map(cells.map((c,i)=>[c.i+','+c.j,i])),
    nb=cells.map(c=>[[1,0,0,0],[-1,0,0,1],[0,1,1,0],[0,-1,1,1]].map(k=>[at.get((c.i+k[0])+','+(c.j+k[1])),k[2],k[3]]).filter(k=>k[0]!==undefined));
  for(let go=0;go<40;go++){
    const can=cells.map(c=>TR_TILE.map(t=>!c.no||!c.no(t)));let bad=false;
    const spread=s=>{const q=[s];while(q.length&&!bad){const i=q.pop();nb[i].forEach(([k,d,back])=>{let ch=false;
      for(let b=0;b<N;b++)if(can[k][b]){let any=false;for(let a=0;a<N&&!any;a++)any=can[i][a]&&(back?ok[d][b][a]:ok[d][a][b]);if(!any){can[k][b]=false;ch=true}}
      if(ch){if(!can[k].some(Boolean))bad=true;q.push(k)}})}};
    for(;;){let best=-1,low=1e9;can.forEach((c,i)=>{const n=c.reduce((x,y)=>x+y,0);if(n>1){const e=n+rnd()*.5;if(e<low){low=e;best=i}}});
      if(best<0||bad)break;
      let w=0;can[best].forEach((y,k)=>{if(y)w+=TR_TILE[k].w});let r=rnd()*w,pick=0;for(let k=0;k<N;k++)if(can[best][k]){pick=k;r-=TR_TILE[k].w;if(r<=0)break}
      can[best]=can[best].map((_,k)=>k===pick);spread(best)}
    if(!bad)return can.map(c=>TR_TILE[c.indexOf(true)]);
  }
  return cells.map(()=>TR_TILE[3]);
}

/* ---------------- a house of plaster, timber and slate ---------------- */
var TR_WALL=['#d8cdbb','#cfc0a8','#c9b39a','#ded6c8','#c4ab90','#d3c3ae'],TR_WOOD='#3a281f',TR_SLATE=['#3d434e','#474a52','#39404a','#4b4a50'];
var TR_LIT=['#ffffff','#ffe4cc','#ffd2a6','#fff0dc','#ffc08c'];
function trWin(bag,m,x,y,z,ry,w,h,k){
  if(TR.pane)return TR.pane(x,y+h/2,z+(ry?0:.02),ry,1.1);      // a department's own house: its windows light while its people work
  const q=grAt(m,x,y,z,ry),r=islHash(q.elements[12]*9.1+y,q.elements[14]*7.7+x);
  islBox(bag,w+.055,h+.05,.03,0,h/2,-.004,TR_WOOD,q,0,ISL_K.wood);islBox(bag,w+.13,.034,.07,0,h+.036,.012,TR_WOOD,q,0,ISL_K.wood);islBox(bag,w+.1,.024,.06,0,-.03,.014,'#8c8378',q,0,ISL_K.stone);
  const lit=r<(k===undefined?.44:k);GR.panes.push({m:q.clone().multiply(new OF3.T.Matrix4().makeTranslation(0,0,.013)),w,h,c:lit?islShade(TR_LIT[Math.floor(r*61)%5],.45+.55*islHash(r*77,3)):'#070b14',lit});
}
function trGable(bag,m,x,y,z,ry,w,d,pitch,col,wall,over){
  const T=OF3.T,q=grAt(m,x,y,z,ry),rise=w/2*Math.tan(pitch),o=over===undefined?.13:over,len=(w/2+o)/Math.cos(pitch);
  [-1,1].forEach(s=>{const g=new T.BoxGeometry(len,.055,d+o*2,1,1,1);g.translate(s*len/2,0,0);g.rotateZ(-s*pitch);g.translate(0,rise+.03,0);islAdd(bag,g,q,col,0,ISL_K.tile);
    [-1,1].forEach(e=>{const b=new T.BoxGeometry(len,.07,.03);b.translate(s*len/2,-.05,0);b.rotateZ(-s*pitch);b.translate(0,rise+.03,e*(d/2+o-.02));islAdd(bag,b,q,TR_WOOD,0,ISL_K.wood)})});
  const t=new T.Shape();t.moveTo(-w/2,0);t.lineTo(w/2,0);t.lineTo(0,rise);t.lineTo(-w/2,0);const g=new T.ExtrudeGeometry(t,{depth:d-.02,bevelEnabled:false});g.translate(0,0,-d/2+.01);islAdd(bag,g,q,wall,0,ISL_K.plaster);
  islBox(bag,.07,.05,d+o*2+.02,0,rise+.055,0,islShade(col,.8),q,0,ISL_K.stone);
  return rise;
}
/* `t`: a tile. The ground is y=0 of `m`; +z looks at you. */
function trHouse(bag,rnd,m,t,w,d,down,o){
  o=o||{};TR.pane=o.pane||null;const fh=TR_STEP,h=t.h*fh+(t.r==='f'?.02:.1),wall=o.wall||islShade(TR_WALL[Math.floor(rnd()*6)],.86+rnd()*.2),slate=o.roof||TR_SLATE[Math.floor(rnd()*4)];
  islBox(bag,w,h+down,d,0,(h-down)/2,0,wall,m,true,ISL_K.plaster);islBox(bag,w+.05,.17+down,d+.05,0,(.17-down)/2,0,'#7d756c',m,true,ISL_K.stone);
  for(let f=1;f<t.h;f++)islBox(bag,w+.035,.04,d+.035,0,f*fh,0,TR_WOOD,m,0,ISL_K.wood);
  const door=rnd()<.6?(rnd()<.5?-.26:.26)*w:9,nx=Math.max(2,Math.round(w/.36)),nz=Math.max(1,Math.round(d/.46));
  for(let f=0;f<t.h;f++){const y=f*fh+.2,wh=.25+(f===t.h-1&&t.h>1?.03:0);
    for(let k=0;k<nx;k++){const x=-w/2+(k+.5)*w/nx;if(!f&&Math.abs(x-door)<.16)continue;if(rnd()<.9)trWin(bag,m,x,y,d/2+.012,0,.155,wh,o.lit);if(rnd()<.3)trWin(bag,m,x,y,-d/2-.012,Math.PI,.155,wh,.35)}
    [-1,1].forEach(s=>{for(let k=0;k<nz;k++)if(rnd()<.62)trWin(bag,m,s*(w/2+.012),y,-d/2+(k+.5)*d/nz,s*Math.PI/2,.15,wh,o.lit)})}
  if(door<9){islBox(bag,.25,.42,.05,door,.21,d/2+.015,TR_WOOD,m,0,ISL_K.wood);islBox(bag,.18,.36,.02,door,.18,d/2+.045,['#5b2f24','#2f4a4c','#4a3a24'][Math.floor(rnd()*3)],m,0,ISL_K.wood);islBox(bag,.36,.03,.2,door,.45,d/2+.1,slate,m,0,ISL_K.tile);
    if(rnd()<.6)grGlow(m,door+.17,.42,d/2+.1,.5,'#ff9a40')}
  if(t.h>1&&rnd()<.42){const y=(t.h-1)*fh+.07,bw=w*.82;islBox(bag,bw,.035,.2,0,y,d/2+.1,TR_WOOD,m,0,ISL_K.wood);islBox(bag,bw,.024,.024,0,y+.17,d/2+.19,TR_WOOD,m,0,ISL_K.wood);for(let k=0;k<=8;k++)islBox(bag,.016,.16,.016,-bw/2+k*bw/8,y+.09,d/2+.19,TR_WOOD,m,0,ISL_K.wood);[-1,1].forEach(s=>islBox(bag,.03,.03,.2,s*bw*.42,y-.05,d/2+.09,TR_WOOD,m,0,ISL_K.wood))}
  if(t.r==='g')trGable(bag,m,0,h,0,Math.PI/2,d,w,.5+rnd()*.06,slate,wall,.1);
  else if(t.r==='t'){const rise=trGable(bag,m,0,h,0,0,w,d,.56+rnd()*.1,slate,wall,.14);if(rise>.24)trWin(bag,m,0,h+.03,d/2+.004,0,.12,.17,.7)}
  else if(t.r==='h'){const g=islHip(w+.34,d+.34,.62);g.translate(0,h,0);islAdd(bag,g,m,slate,0,ISL_K.tile);islBox(bag,w+.3,.05,d+.3,0,h,0,TR_WOOD,m,0,ISL_K.wood);gvBall(bag,m,0,h+.68,0,.045,GR_GOLD)}
  else{islBox(bag,w+.1,.06,d+.1,0,h,0,TR_WOOD,m,0,ISL_K.wood);[[0,1,w],[0,-1,w],[1,0,d],[-1,0,d]].forEach(s=>islBox(bag,s[0]?.07:s[2]+.02,.17,s[0]?s[2]+.02:.07,s[0]*(w/2),h+.1,s[1]*(d/2),islShade(wall,.94),m,0,ISL_K.plaster));
    if(rnd()<.5){const x=(rnd()-.5)*w*.4;islBox(bag,.34,.3,.34,x,h+.18,-d*.16,wall,m,0,ISL_K.plaster);islBox(bag,.42,.04,.42,x,h+.35,-d*.16,slate,m,0,ISL_K.tile);trWin(bag,m,x,h+.1,-d*.16+.18,0,.11,.17)}}
  if(t.r!=='f'&&t.r!=='h'&&rnd()<.6){const x=(rnd()<.5?-1:1)*w*.24;islBox(bag,.13,.5,.13,x,h+.36,-d*.12,'#7d756c',m,0,ISL_K.stone);islBox(bag,.18,.035,.18,x,h+.62,-d*.12,'#6b645c',m,0,ISL_K.stone);if(o.chim)o.chim(x,h+.68,-d*.12)}
  TR.pane=null;
}
/* The hill: plots along its steps, settled by trCollapse, then built. */
function trHill(S,bag,sh,top){
  const c=sh.crag,rnd=of3Rand(411),cw=1.14,cd=1.12,cells=[],I=Math.ceil(c.a/cw),J=Math.ceil(c.b/cd);
  for(let j=-J;j<=J;j++)for(let i=-I;i<=I;i++){const u=i*cw+(j&1?cw*.5:0),f=c.q+j*cd,e=Math.min(...trHillE(c,u,f)),y=trHillRaw(sh,u,f);
    if(e>.97||y<TR_STEP*.5||Math.hypot((u-TR_TOP)/3.6,(f-c.q)/2.7)<1)continue;const p=trXZ(u,f);
    // rock too steep to build on, and the trees that hold it
    if(TR_FBM(u*.3+9,f*.34+2,2)>.66-.16*islSmooth(.55,1,e)){if(rnd()<.55)trFir(bag,rnd,p[0]+(rnd()-.5)*.5,top+y-.15,p[1]+(rnd()-.5)*.5,.7+rnd()*.55);if(rnd()<.8){const q=.35+rnd()*.5,g=islLump(q,2,.95,rnd()*30);g.scale(1.1,.9,1);g.translate(p[0]+(rnd()-.5),top+y-.2-q*.3,p[1]+(rnd()-.5));islAdd(bag,g,null,'#66615f',0,ISL_K.stone)}continue}if(islSeg(p[0],p[1],0,0,c.x,c.z)<.5&&f>c.q+c.b*.55)continue;
    const lv=Math.floor(y/TR_STEP)*TR_STEP;cells.push({i,j,u,f,lv,edge:e>.86,no:e>.9?t=>t.h>2:e<.34?t=>t.h>2&&t.r!=='s':null})}
  // every plot is settled, and as many are built as the company has departments: the next one adds houses and moves none
  const got=trCollapse(cells,rnd),n=sh.rooms.filter(q=>q.r.kind==='dept').length,share=Math.min(1,.34+.115*n);TR.plots={cells,got,share};
  cells.forEach((q,k)=>{const t=got[k],p=trXZ(q.u,q.f),near=Math.hypot(q.u-TR_TOP,q.f-c.q)/c.a;
    if(islNoise(q.u*.34+40,q.f*.34+3)*.62+islHash(q.i*3+q.j,q.j*7)*.26+near*.16>share*1.02){if(rnd()<.62)trFir(bag,of3Rand(k*7+3),p[0],top+q.lv-.1,p[1],.75+islHash(k,5)*.7);return}
    const y=top+q.lv-.03,m=islM(p[0],y,p[1],Math.PI/4+(rnd()-.5)*.2);
    if(t.r==='s'){for(let s=0;s<7;s++)islBox(bag,.52,.5,.2,0,-.2+(6-s)*TR_STEP/7*.94,-cd/2+(s+.5)*cd/7,'#8f877c',m,0,ISL_K.stone);[-.32,.32].forEach(x=>islBox(bag,.09,.62,cd,x,.05,0,'#847b70',m,0,ISL_K.stone));if(rnd()<.8){islBox(bag,.03,.6,.03,.34,.6,cd*.3,GR_IRON,m);grGlow(m,.34,.92,cd*.3,1.2,'#ff9a40')}return}
    if(t.r==='y'){islBox(bag,cw,.5,cd,0,-.22,0,'#847b70',m,0,ISL_K.stone);[[0,1],[1,0],[-1,0]].forEach(s=>islBox(bag,s[0]?.08:cw,.2,s[0]?cd:.08,s[0]*cw*.48,.1,s[1]*cd*.48,'#8f877c',m,0,ISL_K.stone));const v=new OF3.T.Vector3(0,.02,0).applyMatrix4(m);trFir(bag,rnd,v.x,v.y,v.z,.6+rnd()*.3);return}
    trHouse(bag,rnd,m,t,cw*(t.r==='g'?1.01:.84+rnd()*.1),cd*(.8+rnd()*.12),1.5)});
  {const p=trXZ(TR_TOP,c.q),q=trXZ(9.6,c.q+.4);trHall(bag,rnd,islM(p[0],top+trHillRaw(sh,TR_TOP,c.q)-.1,p[1],Math.PI/4),top);trBell(bag,rnd,islM(q[0],top+trHillRaw(sh,9.6,c.q+.4)-.3,q[1],Math.PI/4+.12))}
}
/* The great hall on the top: long and white, steep slate over it, a wing in front and one square tower. */
function trHall(bag,rnd,m,top){
  const wall='#d2c5b0',slate='#3a404b',band=(w,h,d,x,y,z)=>islBox(bag,w,h,d,x,y,z,TR_WOOD,m,0,ISL_K.wood),
    block=(x,z,w,h,d,rows,lit)=>{islBox(bag,w,h+1.2,d,x,(h-1.2)/2,z,wall,m,true,ISL_K.plaster);islBox(bag,w+.1,.5,d+.1,x,.1,z,'#80776d',m,0,ISL_K.stone);for(let r=1;r<rows;r++)band(w+.04,.05,d+.04,x,r*h/rows,z);
      [[0,1,w,0],[1,0,d,Math.PI/2],[-1,0,d,-Math.PI/2],[0,-1,w,Math.PI]].forEach(q=>{const n=Math.max(2,Math.round(q[2]/.52));for(let r=0;r<rows;r++)for(let k=0;k<n;k++){const u=-q[2]/2+(k+.5)*q[2]/n;trWin(bag,m,x+(q[0]?q[0]*(w/2+.012):u),r*h/rows+.36,z+(q[0]?u:q[1]*(d/2+.012)),q[3],.19,h/rows*.46,lit)}})};
  islBox(bag,7.2,1.9,4.9,0,-1.15,.2,'#7d756b',m,true,ISL_K.stone);[-1,1].forEach(s=>islBox(bag,.12,.34,4.9,s*3.55,0,.2,'#8f867a',m,0,ISL_K.stone));islBox(bag,7.2,.34,.12,0,0,2.6,'#8f867a',m,0,ISL_K.stone);
  block(.5,-.4,4.7,2.5,2.4,3,.6);trGable(bag,m,.5,2.5,-.4,Math.PI/2,2.4,4.7,.92,slate,wall,.24);
  block(1.2,1.1,1.5,2.1,1.3,2,.75);trGable(bag,m,1.2,2.1,1,0,1.5,1.6,.95,slate,wall,.2);trWin(bag,m,1.2,2.3,1.76,0,.26,.42,1);
  for(let k=-2;k<=2;k++){if(k===1)continue;const q=grAt(m,.5+k*.85,2.72,.62,0);islBox(bag,.3,.36,.4,0,.18,-.1,wall,q,0,ISL_K.plaster);trGable(bag,q,0,.36,-.08,0,.3,.5,.8,slate,wall,.07);trWin(bag,q,0,.08,.112,0,.13,.2,.8)}
  block(-2.5,-.2,1.35,5.2,1.35,6,.5);band(1.62,.09,1.62,-2.5,5.2,-.2);[-1,1].forEach(a=>[-1,1].forEach(b=>islBox(bag,.16,.8,.16,-2.5+a*.55,5.6,-.2+b*.55,wall,m,0,ISL_K.plaster)));band(1.5,.08,1.5,-2.5,6,-.2);
  const g=islHip(1.75,1.75,2);g.translate(-2.5,6.02,-.2);islAdd(bag,g,m,slate,0,ISL_K.tile);gvCyl(bag,m,-2.5,8,-.2,.02,.035,.7,GR_GOLD,0,6);gvBall(bag,m,-2.5,8.05,-.2,.09,GR_GOLD);
  const l=new OF3.T.BoxGeometry(.5,.5,.5);l.translate(-2.5,5.6,-.2);islAdd(GR.lit,l,m,'#ffae58');grGlow(m,-2.5,5.6,-.2,3.4,'#ff9a40');grGlow(m,1.2,1,2,1.2,'#ff9a40');
  [-3.4,-1.2,3.4].forEach(x=>{islBox(bag,.05,.7,.05,x,.45,2.5,GR_IRON,m);grGlow(m,x,.86,2.5,1.1,'#ff9a40')});
  const v=new OF3.T.Vector3(-2.5,5.3,.5).applyMatrix4(m);TR.hall=[v.x,v.y,v.z];ISL.fitPts.push([v.x,v.y+4.6,v.z]);
}
/* the bell on the shoulder */
function trBell(bag,rnd,m){
  const wall='#cbbda6';islBox(bag,2.6,1.6,2.2,0,-.7,0,'#7d756b',m,true,ISL_K.stone);islBox(bag,2.1,1.5,1.5,.2,.75,-.1,wall,m,true,ISL_K.plaster);trGable(bag,m,.2,1.5,-.1,Math.PI/2,1.5,2.1,.8,'#3f4550',wall,.18);for(let k=0;k<4;k++)trWin(bag,m,-.55+k*.48,.5,.662,0,.17,.5,.8);
  islBox(bag,.85,3.1,.85,-1,1.55,.1,wall,m,true,ISL_K.plaster);[1,2,2.9].forEach(y=>islBox(bag,.92,.05,.92,-1,y,.1,TR_WOOD,m,0,ISL_K.wood));for(let r=0;r<2;r++)trWin(bag,m,-1,.6+r,.54,0,.17,.34,.7);
  const g=islHip(1.15,1.15,1.2);g.translate(-1,3.1,.1);islAdd(bag,g,m,'#3f4550',0,ISL_K.tile);const l=new OF3.T.BoxGeometry(.3,.34,.02);l.translate(-1,2.6,.535);islAdd(GR.lit,l,m,'#ffae58');grGlow(m,-1,2.6,.7,1.6,'#ff9a40');
}
/* A fir: whorls of boughs that hang, darker towards the trunk, with what snow has stayed on their ends. */
function trFirGeo(rnd,rows,per,frost,both){
  const p=[],n=[],c=[],dark=[.014,.030,.030],mid=[.040,.076,.064],snow=[.70,.76,.86],mix=q=>mid.map((x,j)=>x+(snow[j]-x)*q);
  for(let i=0;i<rows;i++){const t=(i+rnd()*.4)/rows,y=.12+t*1.72,r=(.50*Math.pow(1-t,.92)+.02)*(.86+rnd()*.24),m=Math.max(4,Math.round(per*(1-t*.55)));
    for(let k=0;k<m;k++){const a=(k+rnd()*.8)/m*6.283+i*2.4,ca=Math.cos(a),sa=Math.sin(a),L=r*(.72+rnd()*.45),dr=(.05+.62*L)*(1.1-t*.5),w=.035+L*.21,ux=-sa,uz=ca,sn=(rnd()<.8?.3+rnd()*.65:.08)*(frost||1),y0=y+.06,
        A=[ca*.015,y0,sa*.015],B=[ca*L*.55+ux*w,y0-dr*.52,sa*L*.55+uz*w],C=[ca*L*.55-ux*w,y0-dr*.52,sa*L*.55-uz*w],D=[ca*L,y0-dr*.94,sa*L],E=[ca*L*.55,y0-dr*.3,sa*L*.55],N=[ca*.62,.5,sa*.62];
      [[A,E,B],[A,C,E],[E,D,B],[E,C,D]].forEach((f,j)=>{const cc=[j<2?dark:mix(sn),j<2?(j?mix(sn*.2):mix(sn*.8)):mix(sn*.7),j===1?mix(sn*.8):mix(sn*.2)];f.forEach((v,x)=>{p.push(...v);n.push(...N);c.push(...cc[x])})})}}
  // in a bag of one-sided walls a bough needs its other side drawn, or the tree is half a tree
  if(both)[p,n,c].forEach(a=>{for(let i=0,e=a.length;i<e;i+=9)a.push(a[i],a[i+1],a[i+2],a[i+6],a[i+7],a[i+8],a[i+3],a[i+4],a[i+5])});
  const g=new OF3.T.BufferGeometry();g.setAttribute('position',new OF3.T.Float32BufferAttribute(p,3));g.setAttribute('normal',new OF3.T.Float32BufferAttribute(n,3));g.userData.c=c;return g;
}
/* A tree on the town's own land goes into TR.tree: boughs are seen from both sides, walls are not. One drawn for
   something else (a piece of the game, a thumbnail) stays in the bag it was asked for: they once all grew out of the Brain. */
function trFir(bag,rnd,x,y,z,s,rows,per,frost){const b=TR.tree&&bag===TR.land?TR.tree:bag,g=trFirGeo(rnd,rows||17,per||9,frost,b!==TR.tree),c=g.userData.c,m=new OF3.T.Matrix4().makeRotationY(rnd()*6.28).scale(new OF3.T.Vector3(s,s*(1+rnd()*.25),s)).setPosition(x,y,z);islAdd(b,g,m,'#ffffff',0,0);b.col[b.col.length-1].set(c);
  const t=new OF3.T.CylinderGeometry(.03*s,.05*s,.4*s,5);t.translate(x,y+.12*s,z);islAdd(b,t,null,'#2c1f18',0,ISL_K.wood)}
function trTreeMat(){const m=ISL_FX.mats||(ISL_FX.mats={});return m.boughs||(m.boughs=islSurface(new OF3.T.MeshStandardMaterial({vertexColors:true,roughness:.95,side:OF3.T.DoubleSide})))}
/* a wall that holds the town up over the river, and the lamps on it */
function trWall(bag,sh,top){
  const M=sh.wallR.length,pt=i=>{const a=i/M*Math.PI*2,r=sh.wallR[((i%M)+M)%M];return [Math.cos(a)*r,Math.sin(a)*r,a]},gate=Math.PI/4,back=Math.PI*1.25,off=(a,b)=>Math.abs(((a-b+Math.PI*3)%(Math.PI*2))-Math.PI);
  for(let i=0;i<M;i++){const p=pt(i),q=pt(i+1),mid=(p[2]+q[2])/2;if(off(mid,back)<.5)continue;const open=off(mid,gate)<.1,len=Math.hypot(q[0]-p[0],q[1]-p[1])+.06,m=islM((p[0]+q[0])/2,top,(p[1]+q[1])/2,Math.atan2(q[0]-p[0],q[1]-p[1]));
    islBox(bag,.5,3.4,len,0,-1.72,0,'#8b8175',m,true,ISL_K.stone);if(!open){islBox(bag,.2,.42,len,.08,.18,0,'#8f867a',m,0,ISL_K.stone);islBox(bag,.27,.05,len,.08,.41,0,'#a09789',m,0,ISL_K.stone)}
    if(i%4===0&&!open){islBox(bag,.24,.62,.24,.08,.3,0,'#978d80',m,0,ISL_K.stone);islBox(bag,.12,.16,.12,.08,.7,0,GR_IRON,m);grGlow(m,.08,.72,0,1.3,'#ff9a40')}
    ISL.fitPts.push([m.elements[12],.4,m.elements[14]])}
}

/* ---------------- 4: the river, and which way it goes ---------------- */
function trRocks(){const r=[],R=of3Rand(77);for(let i=0;i<34;i++){const u=-34+i*2.05+(R()-.5)*1.6,rf=trRiverF(u),f=rf+(R()-.5)*2*(TR.rw-.35);r.push([u,f,.24+R()*R()*.75])}return r}
/* The current at a point: along the bed, quick in the middle, round every rock (a cylinder in a stream). */
function trFlow(u,f,rocks){
  const e=.4,rf=trRiverF(u),sl=(trRiverF(u+e)-trRiverF(u-e))/(2*e),q=(f-rf)/TR.rw,sp=Math.max(0,1-q*q),l=Math.hypot(1,sl);let vx=sp/l,vy=sp*sl/l,wake=0;
  for(const k of rocks){const x=u-k[0],y=f-k[1],d2=x*x+y*y,a=k[2]*1.25;if(d2>16)continue;const d=Math.max(d2,a*a*.5),r2=a*a/d;vx-=sp*r2*(x*x-y*y)/d;vy-=sp*r2*2*x*y/d;
    if(x>-a*.4){wake=Math.max(wake,Math.exp(-y*y/(a*a*(.6+x*.22)))*Math.exp(-Math.max(0,x)/(1.4+a*4))*sp)}wake=Math.max(wake,islSmooth(a*1.5,a*.95,Math.sqrt(d2))*.9)}
  return [vx,vy,wake];
}
function trRiver(S){
  const T=OF3.T,rocks=trRocks(),N=384,K=96,d=new Uint16Array(N*K*4),h=T.DataUtils.toHalfFloat,B=[-52,TR.f0-8,104,17];
  for(let j=0;j<K;j++)for(let i=0;i<N;i++){const u=B[0]+(i+.5)/N*B[2],f=B[1]+(j+.5)/K*B[3],v=trFlow(u,f,rocks),k=(j*N+i)*4;d[k]=h(v[0]);d[k+1]=h(v[1]);d[k+2]=h(v[2]);d[k+3]=h(ISL.sea-trLand(u,f))}
  const tx=new T.DataTexture(d,N,K,T.RGBAFormat,T.HalfFloatType);tx.magFilter=tx.minFilter=T.LinearFilter;tx.needsUpdate=true;TR.u.uFlow.value=tx;TR.u.uFB.value.set(B[0],B[1],B[2],B[3]);
  const g=new T.PlaneGeometry(B[2],B[3]);g.rotateX(-Math.PI/2);const m=new T.Mesh(g,new T.ShaderMaterial({uniforms:TR.u,vertexShader:'varying vec3 vP;void main(){vec4 w=modelMatrix*vec4(position,1.);vP=w.xyz;gl_Position=projectionMatrix*viewMatrix*w;}',fragmentShader:TR_RIVER_F}));
  const c=trXZ(B[0]+B[2]/2,B[1]+B[3]/2);m.position.set(c[0],ISL.sea,c[1]);m.rotation.y=Math.PI/4;m.frustumCulled=false;m.userData.keep=1;S.add(m);
  const bag=islBag(),rnd=of3Rand(5);rocks.forEach(k=>{const p=trXZ(k[0],k[1]),r=islLump(k[2]*1.15,2,.9,rnd()*30);r.scale(1,.72,1);r.rotateY(rnd()*6);r.translate(p[0],ISL.sea+k[2]*.12,p[1]);islAdd(bag,r,null,rnd()<.5?'#6f6a68':'#5f5c60',0,ISL_K.stone)});
  for(let i=0;i<90;i++){const u=-40+rnd()*80,side=rnd()<.6?1:-1,rf=trRiverF(u),f=rf+side*(TR.rw+rnd()*1.4),s=.14+rnd()*rnd()*.6,p=trXZ(u,f);if(islDist(ISL.sh,p[0],p[1])<.4)continue;const r=islLump(s,2,.9,rnd()*30);r.scale(1.1,.66,1);r.rotateY(rnd()*6);r.translate(p[0],trLand(u,f)+s*.15,p[1]);islAdd(bag,r,null,'#69645f',0,ISL_K.stone)}
  const rm=islMesh(bag,islMat('land'));rm.userData.keep=1;rm.receiveShadow=true;S.add(rm);
}
var TR_SKYF=`uniform sampler2D uSky;uniform vec3 uSunA;
  vec3 skyAt(vec3 d){float e=d.y,a=acos(clamp(dot(normalize(d.xz+1e-5),uSunA.xz),-1.,1.))/3.14159265;float v=e>=0.?.5+.5*sqrt(clamp(e,0.,1.)):.5;return texture2D(uSky,vec2(a*.96+.02,v)).rgb;}
`;
var TR_RIVER_F=TR_NOISE+TR_SKYF+`varying vec3 vP;uniform sampler2D uFlow,uWarm;uniform vec4 uFB,uBox;uniform vec3 uAmbS,uWarmC;uniform float uT;uniform vec2 uRt,uFw;
  void main(){
    vec2 q=vec2(dot(vP.xz,uRt),dot(vP.xz,uFw)),uv=(q-uFB.xy)/uFB.zw;if(uv.x<0.||uv.x>1.||uv.y<0.||uv.y>1.)discard;
    vec4 F=texture2D(uFlow,uv);if(F.a<-.03)discard;
    vec2 v=F.xy*1.5;float sp=length(v);vec2 dir=sp>.001?v/sp:vec2(1.,0.);
    // two copies of the surface, each carried by the current and faded out before it has stretched
    float ph=fract(uT*.32),p2=fract(ph+.5),bl=abs(ph*2.-1.);mat2 R=mat2(dir.x,-dir.y,dir.y,dir.x);
    #define SF(o) (nF((R*(q-v*(o)*2.6))*vec2(.5,2.1))*.62+nF((R*(q-v*(o)*2.6))*vec2(1.5,5.2)+5.)*.38)
    float e=.05;
    #define HT(P) mix(SF0(P,ph),SF0(P+13.7,p2),bl)
    #define SF0(P,o) (nF((R*((P)-v*(o)*2.6))*vec2(.5,2.1))*.62+nF((R*((P)-v*(o)*2.6))*vec2(1.5,5.2)+5.)*.38)
    float h=HT(q),hx=HT(q+vec2(e,0.)),hy=HT(q+vec2(0.,e));vec2 g=vec2(hx-h,hy-h)/e*(.035+.10*sp);
    vec3 N=normalize(vec3(-(g.x*uRt.x+g.y*uFw.x),1.,-(g.x*uRt.y+g.y*uFw.y))),V=normalize(cameraPosition-vP),L=reflect(-V,N);L.y=abs(L.y);
    float fr=.03+.97*pow(1.-max(dot(N,V),0.),5.);
    vec3 bed=mix(vec3(.05,.085,.09),vec3(.012,.05,.062),smoothstep(0.,1.1,F.a))*uAmbS*2.2;
    vec3 c=mix(bed,skyAt(normalize(L+vec3(0.,.06,0.))),fr*.85);
    // the town's lamps in it: what the mirrored ray passes over
    vec2 r=normalize(L.xz);float w=0.;for(int i=1;i<9;i++){vec2 s=vP.xz+r*float(i)*1.3;w+=texture2D(uWarm,(s-uBox.xy)/uBox.zw).r*(1.-float(i)/10.);}c+=uWarmC*min(w,2.4)*.13*(.35+fr*3.)*(.35+h*1.1);
    // foam: where it breaks on rock and where it is quick, torn along the current
    float fo=smoothstep(.56,.8,h+F.b*.42-.14)*smoothstep(.22,.8,F.b+sp*.2)+smoothstep(.13,.02,F.a)*.6*smoothstep(.42,.66,h);
    c=mix(c,vec3(.75,.82,.9)*uAmbS*1.7,clamp(fo,0.,.92));
    gl_FragColor=vec4(c,1.);
  }`;

/* ---------------- 5: verlet cloth ----------------
   A point remembers where it was, so where it goes next needs no speed; then every thread is pulled back
   to its length a few times. The ropes are the same thing in a line. */
function trCloth(S,lines,cols){
  const T=OF3.T,F=[],pos=[],col=[],idx=[],W=5,H=5,c=new T.Color();
  lines.forEach((l,li)=>{const n=l.n,P=[],a=new T.Vector3(...l.a),b=new T.Vector3(...l.b),len=a.distanceTo(b)*(1+(l.sag||.03));
    for(let i=0;i<=n;i++){const p=a.clone().lerp(b,i/n);p.y-=Math.sin(i/n*Math.PI)*len*.09;P.push(p)}
    const fl=[];for(let i=1;i<n-1;i+=2){const g=[],hue=cols[(i>>1)%cols.length];for(let y=0;y<H;y++)for(let x=0;x<W;x++){const p=P[i].clone().lerp(P[i+1],x/(W-1));p.y-=y*l.s/(H-1);g.push({p,q:p.clone()})}
      const at=pos.length/3;c.set(hue);g.forEach(k=>{pos.push(k.p.x,k.p.y,k.p.z);col.push(c.r,c.g,c.b)});for(let y=0;y<H-1;y++)for(let x=0;x<W-1;x++){const k=at+y*W+x;idx.push(k,k+W,k+1,k+1,k+W,k+W+1)}
      fl.push({g,i,at,dx:P[i].distanceTo(P[i+1])/(W-1),dy:l.s/(H-1),k:li*3.1+i})}
    F.push({P:P.map(p=>({p,q:p.clone()})),fl,seg:len/n})});
  const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(pos,3));g.setAttribute('color',new T.Float32BufferAttribute(col,3));g.setIndex(idx);
  const m=new T.Mesh(g,new T.MeshStandardMaterial({vertexColors:true,side:T.DoubleSide,roughness:.95}));m.frustumCulled=false;m.castShadow=true;m.userData.keep=1;S.add(m);
  const rn=F.reduce((s,f)=>s+f.P.length-1,0),rg=new T.BufferGeometry();rg.setAttribute('position',new T.BufferAttribute(new Float32Array(rn*6),3));const rope=new T.LineSegments(rg,new T.LineBasicMaterial({color:'#1a1410'}));rope.frustumCulled=false;rope.userData.keep=1;S.add(rope);
  TR.cloth={F,g,rg,W,H,t:0};for(let i=0;i<140;i++)trClothStep(1/50);trClothPut();
}
function trClothStep(dt){
  const C=TR.cloth;if(!C)return;C.t+=dt;const t=C.t,wind=(p,k)=>{const g=.55+.45*Math.sin(t*.5+k*.11)+.5*(islNoise(p.x*.5+t*1.3,p.z*.5+k)-.35);return [g*2.6,(islNoise(t*2.1+k,p.y*2)-.5)*1.4,g*(1.1+Math.sin(t*2.3+k+p.y*5)*1.3)]};
  const move=(n,k,m)=>{const w=wind(n.p,k),vx=(n.p.x-n.q.x)*.982,vy=(n.p.y-n.q.y)*.982,vz=(n.p.z-n.q.z)*.982;n.q.copy(n.p);n.p.x+=vx+w[0]*m*dt*dt;n.p.y+=vy+(w[1]*m-9.8*.5)*dt*dt;n.p.z+=vz+w[2]*m*dt*dt};
  const pull=(a,b,l,ka,kb)=>{const x=b.p.x-a.p.x,y=b.p.y-a.p.y,z=b.p.z-a.p.z,d=Math.hypot(x,y,z)||1e-6,k=(d-l)/d;a.p.x+=x*k*ka;a.p.y+=y*k*ka;a.p.z+=z*k*ka;b.p.x-=x*k*kb;b.p.y-=y*k*kb;b.p.z-=z*k*kb};
  const {W,H}=C;C.F.forEach((f,fi)=>{const P=f.P,n=P.length-1;for(let i=1;i<n;i++)move(P[i],fi*7+i,.5);for(let s=0;s<14;s++)for(let i=0;i<n;i++)pull(P[i],P[i+1],f.seg,i?.5:0,i===n-1?0:.5);
    f.fl.forEach(q=>{const g=q.g;for(let i=W;i<g.length;i++)move(g[i],q.k,1.5);for(let x=0;x<W;x++)g[x].p.lerpVectors(P[q.i].p,P[q.i+1].p,x/(W-1));
      for(let s=0;s<4;s++)for(let y=0;y<H;y++)for(let x=0;x<W;x++){const a=g[y*W+x];if(x<W-1&&y)pull(a,g[y*W+x+1],q.dx,.5,.5);if(y<H-1)pull(a,g[(y+1)*W+x],q.dy,y?.5:0,y?.5:1)}})});
}
function trClothPut(){
  const C=TR.cloth;if(!C)return;const p=C.g.attributes.position,r=C.rg.attributes.position;let k=0;
  C.F.forEach(f=>{f.fl.forEach(q=>q.g.forEach((n,i)=>p.setXYZ(q.at+i,n.p.x,n.p.y,n.p.z)));for(let i=0;i<f.P.length-1;i++){const a=f.P[i].p,b=f.P[i+1].p;r.setXYZ(k++,a.x,a.y,a.z);r.setXYZ(k++,b.x,b.y,b.z)}});
  p.needsUpdate=r.needsUpdate=true;C.g.computeVertexNormals();
}

/* ---------------- the bridge, the woods ---------------- */
function trBridge(S,bag,sh,top){
  const T=OF3.T,fT=islWallAt(sh,Math.PI/4),uN=-13.5,rf=trRiverF(uN),fN=rf+TR.rw+2,yN=top-.55,n=52,ang=Math.PI/4+Math.atan2(uN,fN-fT),len=Math.hypot(uN,fN-fT),sd=[Math.cos(ang),-Math.sin(ang)],aw=[Math.sin(ang),Math.cos(ang)],off=(s,f)=>[sd[0]*s+aw[0]*f,sd[1]*s+aw[1]*f],at=t=>{const p=trXZ(uN*t,fT+(fN-fT)*t);return [p[0],top+(yN-top)*t-Math.sin(t*Math.PI)*.8,p[1]]};
  for(let i=0;i<n;i++){const a=at((i+.5)/n),m=islM(a[0],a[1],a[2],ang);islBox(bag,.74,.035,len/n*.8,0,0,0,i%3?'#6b5140':'#5b4436',m,0,ISL_K.wood)}
  const rail=[];[-.4,.4].forEach(s=>{for(let i=0;i<n;i++){const a=at(i/n),b=at((i+1)/n),o=off(s,0);rail.push(a[0]+o[0],a[1]+.42,a[2]+o[1],b[0]+o[0],b[1]+.42,b[2]+o[1]);rail.push(a[0]+o[0],a[1],a[2]+o[1],b[0]+o[0],b[1],b[2]+o[1]);if(i%2)rail.push(a[0]+o[0],a[1],a[2]+o[1],a[0]+o[0],a[1]+.42,a[2]+o[1])}});
  const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(rail,3));const l=new T.LineSegments(g,new T.LineBasicMaterial({color:'#1c1512'}));l.userData.keep=1;S.add(l);
  const e=at(1),q=[e[0]+aw[0]*.8,e[2]+aw[1]*.8];TR.pier=[uN,fN+1,yN-.12];islBox(bag,1.3,2,1,0,yN-1.02,-.35,'#6f675f',islM(q[0],0,q[1],ang),true,ISL_K.stone);
  const posts=[];[[0,.12],[1,-.02]].forEach(k=>[-.52,.52].forEach(s=>{const a=at(k[0]),o=off(s,k[1]),m=islM(a[0]+o[0],a[1],a[2]+o[1],ang);islBox(bag,.2,1.5,.2,0,.6,0,'#8f867a',m,0,ISL_K.stone);islBox(bag,.28,.06,.28,0,1.36,0,'#a09789',m,0,ISL_K.stone);islBox(bag,.14,.18,.14,0,1.5,0,GR_IRON,m);grGlow(m,0,1.5,0,1.7,'#ff9a40');posts.push([a[0]+o[0],a[1]+1.36,a[2]+o[1]])}));
  ISL.fitPts.push([e[0],e[1],e[2]]);return posts;
}
function trWoods(S,sh){
  const T=OF3.T,rnd=of3Rand(91),geo=[[19,10,.42],[18,10,.55],[9,6,.9],[8,6,.8],[9,5,1]].map((k,i)=>{const b=islBag();trFir(b,of3Rand(20+i),0,0,0,1,k[0],k[1],k[2]);return islMesh(b,null).geometry}),put=geo.map(()=>[]),m=new T.Matrix4(),q=new T.Quaternion(),Y=new T.Vector3(0,1,0);
  for(let i=0,n=0,far=0;i<60000&&n<3400;i++){const near=i<14000,f=near?TR.f0+30-rnd()*46:TR.f0-12-Math.pow(rnd(),.7)*120,u=(rnd()*2-1)*(near?42:28+(TR.f0-f)*.44),rf=trRiverF(u);if(near&&n>1100)continue;if(Math.abs(f-rf)<TR.rw+1.2)continue;
    if(f>rf&&(Math.abs(u)<4+Math.max(0,f-rf-6)*.4||rnd()<.45+.5*Math.exp(-Math.pow(u/15,2))))continue;
    const p=trXZ(u,f),d=islDist(sh,p[0],p[1]);if(d<1)continue;const w=TR_FBM(u*.075+5,f*.075,2),y=trLand(u,f);if(y<ISL.sea+.5||y>30)continue;if(w<(near?.44:.40+Math.max(0,y-6)*.013))continue;
    if(Math.abs(trLand(u+.6,f)-trLand(u-.6,f))+Math.abs(trLand(u,f+.6)-trLand(u,f-.6))>2.7)continue;
    const s=(near?.85:.8)+Math.pow(rnd(),1.7)*(near?1.35:.95),k=near&&TR.f0-f<18?i%2:2+i%3;put[k].push(m.clone().compose(new T.Vector3(p[0],y-.14,p[1]),q.setFromAxisAngle(Y,rnd()*6.28),new T.Vector3(s,s*(1+rnd()*.35),s)));n++}
  put.forEach((l,i)=>{if(!l.length)return;const im=new T.InstancedMesh(geo[i],trTreeMat(),l.length);l.forEach((x,k)=>im.setMatrixAt(k,x));im.frustumCulled=false;im.userData.keep=1;S.add(im)});
  if(TR.tree.pos.length){const t=islMesh(TR.tree,trTreeMat());t.castShadow=true;t.userData.keep=1;S.add(t)}
}

/* ---------------- 6: the sky, worked out ----------------
   Light from the sun is scattered by air, dust and what ozone takes out of it. `el`: the sun's height in
   degrees. Kept as a small table: how far round from the sun, how high up. */
var TR_BR=[5.8e-6,13.5e-6,33.1e-6],TR_BM=[1.3e-6,1.3e-6,1.3e-6],TR_BO=[.65e-6,1.881e-6,.085e-6],TR_RG=6360e3,TR_RT=6440e3;
function trDepth(x,y,sx,sy,out){      // the air between a point and the sun; false when the earth is in the way
  const b=x*sx+y*sy,c0=x*x+y*y,g=b*b-(c0-TR_RG*TR_RG);if(b<0&&g>0)return false;const L=-b+Math.sqrt(Math.max(0,b*b-(c0-TR_RT*TR_RT))),n=10,d=L/n;let r=0,m=0,o=0;
  for(let i=0;i<n;i++){const t=(i+.5)*d,h=Math.max(0,Math.hypot(x+sx*t,y+sy*t)-TR_RG);r+=Math.exp(-h/8000)*d;m+=Math.exp(-h/1200)*d;o+=Math.max(0,1-Math.abs(h-25e3)/15e3)*d}
  out[0]=r;out[1]=m;out[2]=o;return true}
function trSunAt(alt,el){const o=[0,0,0],a=el*Math.PI/180;return trDepth(0,TR_RG+alt,Math.cos(a),Math.sin(a),o)?[0,1,2].map(i=>Math.exp(-(TR_BR[i]*o[0]+TR_BM[i]*1.1*o[1]+TR_BO[i]*o[2]))):[0,0,0]}
function trSky(el){
  const W=40,H=40,out=new Float32Array(W*H*3),a=el*Math.PI/180,o=[0,0,0];let mean=[0,0,0];
  for(let pass=0;pass<2;pass++){const res=new Float32Array(W*H*3);
    for(let j=0;j<H;j++)for(let i=0;i<W;i++){const az=(i+.5)/W*Math.PI,ev=Math.max(.004,Math.pow((j+.5)/H,2)),ce=Math.sqrt(1-ev*ev),vx=ce*Math.cos(az),vz=ce*Math.sin(az),mu=vx*Math.cos(a)+ev*Math.sin(a);
      const R0=TR_RG+900,b=R0*ev,L=-b+Math.sqrt(b*b-(R0*R0-TR_RT*TR_RT)),n=18;let r=0,m=0,oz=0,pt=0;const s=[0,0,0],pr=.0597*(1+mu*mu),g=.76,pm=.1194*(1-g*g)*(1+mu*mu)/((2+g*g)*Math.pow(1+g*g-2*g*mu,1.5));
      for(let k=0;k<n;k++){const t1=L*Math.pow((k+1)/n,2.2),d=t1-pt,t=(t1+pt)/2;pt=t1;const px=vx*t,py=R0+ev*t,pz=vz*t,rr=Math.hypot(px,py,pz),h=Math.max(0,rr-TR_RG),dr=Math.exp(-h/8000)*d,dm=Math.exp(-h/1200)*d;r+=dr;m+=dm;oz+=Math.max(0,1-Math.abs(h-25e3)/15e3)*d;
        // the sun in the plane of this point and the earth's middle
        const up=(px*Math.cos(a)+py*Math.sin(a))/rr,on=!pass&&trDepth(0,rr,Math.sqrt(Math.max(0,1-up*up)),up,o);
        for(let q=0;q<3;q++){const T=Math.exp(-(TR_BR[q]*r+TR_BM[q]*1.1*m+TR_BO[q]*oz));
          if(pass)s[q]+=T*(TR_BR[q]*dr+TR_BM[q]*dm)*mean[q];else if(on)s[q]+=T*Math.exp(-(TR_BR[q]*o[0]+TR_BM[q]*1.1*o[1]+TR_BO[q]*o[2]))*(TR_BR[q]*dr*pr+TR_BM[q]*dm*pm)}}
      for(let q=0;q<3;q++)res[(j*W+i)*3+q]=s[q]*(pass?1:22)}
    if(!pass){for(let j=0;j<H;j++)for(let i=0;i<W;i++)for(let q=0;q<3;q++)mean[q]+=res[(j*W+i)*3+q]*2*(j+.5)/H/(W*H)*1.4}
    for(let k=0;k<out.length;k++)out[k]+=res[k]}
  return {d:out,W,H,mean};
}
/* the sun's height for an hour of a short winter day */
function trEl(h){return h>=7.2&&h<=17.2?40*Math.sin((h-7.2)/10*Math.PI):h>17.2?-(h-17.2)*11:-(7.2-h)*11}
/* 8: everything the hour decides. Called by grLight, before the weather has its say. */
function trLight(night){
  const T=OF3.T,u=TR.u;if(!u)return;const h=islHour(),el=Math.max(-14,trEl(h)),L=trSky(el),lum=c=>c[0]*.25+c[1]*.65+c[2]*.1,dark=islSmooth(-6,-13,el);
  // the eye opens as it gets dark, and never all the way
  const key=.29*(1-.5*islSmooth(2,-5,el))*(1-.45*dark),ex=key/Math.max(1e-5,lum(L.mean));TR.el=el;
  const tw=islSmooth(1.5,-3.6,el),wb=[1-.62*tw,1-.17*tw,1+.36*tw];for(let k=0;k<L.d.length;k++)L.d[k]*=wb[k%3];L.mean=L.mean.map((x,q)=>x*wb[q]);
  const W=L.W,H=L.H*2,d=new Uint16Array(W*H*4),hf=T.DataUtils.toHalfFloat,floor=[.010,.017,.042].map(x=>x*islSmooth(-2,-9,el)*2.2),amb=[0,0,0];
  for(let j=0;j<H;j++)for(let i=0;i<W;i++){const s=Math.max(0,j-L.H),k=(j*W+i)*4;for(let q=0;q<3;q++)d[k+q]=hf(L.d[(s*W+i)*3+q]*ex+floor[q]);d[k+3]=hf(1)}
  if(u.uSky.value)u.uSky.value.dispose();const tx=new T.DataTexture(d,W,H,T.RGBAFormat,T.HalfFloatType);tx.magFilter=tx.minFilter=T.LinearFilter;tx.needsUpdate=true;u.uSky.value=tx;
  for(let q=0;q<3;q++)amb[q]=L.mean[q]*ex+floor[q];
  // which way the sun is: behind you, to the left, so the mountains get the last of it
  const az=trXZ(-.72,.69),ce=Math.cos(el*Math.PI/180),se=Math.sin(el*Math.PI/180);u.uSunA.value.set(az[0],0,az[1]).normalize();u.uSunD.value.set(az[0]*ce,Math.max(.02,se),az[1]*ce).normalize();
  const sun=trSunAt(300,el),day=islSmooth(-.3,3,el),sm=Math.max(1e-6,...sun);u.uSunC.value.setRGB(...sun.map(x=>x/sm*day*1.5));
  const hi=trSunAt(3600,Math.max(el,-1.1)),hm=Math.max(1e-6,...hi);u.uAlpC.value.setRGB(hi[0]/hm,Math.max(.36,hi[1]/hm),Math.max(.30,hi[2]/hm));
  u.uAlp.value=islSmooth(-7.5,-3.2,el)*islSmooth(9,.5,el)*1.25;u.uShadow.value=el>0?-6:-6-el*7.8;
  const B=new T.Color(...amb);u.uAmbS.value.setRGB(amb[0]*1.25,amb[1]*1.25,amb[2]*1.25);u.uAmbG.value.copy(u.uAmbS.value).multiplyScalar(.36);
  const kd=trXZ(-.8,.35);u.uKeyD.value.set(kd[0],.75,kd[1]).normalize();u.uKeyC.value.copy(B).lerp(new T.Color(B.b*.8,B.b*.84,B.b),.3).multiplyScalar(.55*(1-day));
  u.uWarmK.value=islSmooth(3,-2.5,el);u.uStar.value=islSmooth(-5,-11,el);
  // the same light for what three.js lights: walls, roofs, people
  const m=Math.max(...amb),b=ISL.base,Lg=ISL.lights;b.sun=day*3.6+(1-day)*m*1.7;b.hemi=m*Math.PI*1.12;Lg.hemi.color.setRGB(amb[0]/m,amb[1]/m,amb[2]/m);Lg.hemi.groundColor.setRGB(amb[0]/m*.34,amb[1]/m*.33,amb[2]/m*.36);
  Lg.sun.color.copy(day>.02?u.uSunC.value.clone().multiplyScalar(1/Math.max(.01,day*1.5)):new T.Color(.52,.73,1));const s=Lg.span,D=day>.02?u.uSunD.value:u.uKeyD.value;Lg.sun.position.set(D.x*s*1.6,Math.max(.34,D.y)*s*1.6,D.z*s*1.6);
  OF3.scene.environment=null;GR.win.color.setScalar(.2+1.5*u.uWarmK.value);GR.litM.color.setScalar(.4+1.6*u.uWarmK.value);GR.pts.uN.value=.04+.62*u.uWarmK.value;if(ISL.heads)ISL.heads.material.color.set('#ffb45e').multiplyScalar(.5+3*u.uWarmK.value);if(GR.pool)GR.pool.material.opacity=0;
}

/* ---------------- what the finishing pass needs to know about the town ---------------- */
/* Seen from straight above: how high everything stands. Drawn once, when the town is built. */
function trHeights(S){
  const T=OF3.T,B=TR.box,N=1024,rt=new T.WebGLRenderTarget(N,N,{type:T.HalfFloatType,format:T.RGBAFormat,minFilter:T.LinearFilter,magFilter:T.LinearFilter,generateMipmaps:false}),
    cam=new T.OrthographicCamera(-B[2]/2,B[2]/2,B[3]/2,-B[3]/2,1,200),m=new T.ShaderMaterial({side:T.DoubleSide,vertexShader:`varying float y;void main(){vec4 p=vec4(position,1.);
      #ifdef USE_INSTANCING
      p=instanceMatrix*p;
      #endif
      p=modelMatrix*p;y=p.y;gl_Position=projectionMatrix*viewMatrix*p;}`,fragmentShader:'varying float y;void main(){gl_FragColor=vec4(y,0.,0.,1.);}'});
  cam.up.set(0,0,1);cam.position.set(B[0]+B[2]/2,90,B[1]+B[3]/2);cam.lookAt(cam.position.x,0,cam.position.z);cam.updateMatrixWorld();
  const hid=[];S.traverse(o=>{if(o.visible&&(o.isSprite||o.isPoints||o.isLine||o.isMesh&&(!o.userData.keep||o.material.transparent&&o.material.blending!==T.NormalBlending))){hid.push(o);o.visible=false}});
  const r=OF3.r,was=r.getRenderTarget(),bg=S.background,sh=r.shadowMap.enabled;S.background=null;S.overrideMaterial=m;r.shadowMap.enabled=false;r.setRenderTarget(rt);const cc=new T.Color();r.getClearColor(cc);const ca=r.getClearAlpha();r.setClearColor(0,0);r.clear();r.render(S,cam);r.setRenderTarget(was);r.setClearColor(cc,ca);S.overrideMaterial=null;S.background=bg;r.shadowMap.enabled=sh;hid.forEach(o=>o.visible=true);m.dispose();
  if(TR.hrt)TR.hrt.dispose();TR.hrt=rt;TR.u.uHgt.value=rt.texture;TR.u.uHM.value.copy(cam.projectionMatrix).multiply(cam.matrixWorldInverse);
}
/* The light that falls out of lit windows and lamps: how much, and how high up. */
function trWarmth(){
  const T=OF3.T,B=TR.box,N=512,a=new Float32Array(N*N*2),v=new T.Vector3(),put=(x,y,z,r,k)=>{const cx=(x-B[0])/B[2]*N,cy=(z-B[1])/B[3]*N,R=r/B[2]*N,e=Math.ceil(R*2.2);for(let j=Math.max(0,Math.floor(cy-e));j<=Math.min(N-1,cy+e);j++)for(let i=Math.max(0,Math.floor(cx-e));i<=Math.min(N-1,cx+e);i++){const d=((i+.5-cx)**2+(j+.5-cy)**2)/(R*R),w=k*Math.exp(-d*1.5);if(w>.002){a[(j*N+i)*2]+=w;a[(j*N+i)*2+1]+=w*y}}};
  GR.panes.forEach(p=>{if(p.lit===false)return;v.set(0,p.h*.4,.32).applyMatrix4(p.m);put(v.x,v.y,v.z,.42,.2)});(ISL.panes||[]).forEach(p=>{v.set(0,0,.3).applyMatrix4(p.m);put(v.x,v.y,v.z,.5,.24)});
  GR.glow.forEach(g=>{if(!g[6]&&g[3]<3)put(g[0],g[1]-.1,g[2],.55+g[3]*.55,.42*Math.min(1.6,g[3]))});
  ISL.shells.forEach(s=>{const p=s.g.position;s.wg.children.forEach(c=>{if(!c.isInstancedMesh)return;const M=new T.Matrix4();for(let i=0;i<c.count;i++){c.getMatrixAt(i,M);v.set(0,.4,.4).applyMatrix4(M).add(p);put(v.x,v.y,v.z,.6,.2)}})});
  if(ISL.heads){const M=new T.Matrix4();for(let i=0;i<ISL.heads.count;i++){ISL.heads.getMatrixAt(i,M);const e=M.elements;put(e[12],.25,e[14],.85,.32)}}
  const d=new Uint16Array(N*N*4),h=T.DataUtils.toHalfFloat;for(let i=0;i<N*N;i++){d[i*4]=h(a[i*2]);d[i*4+1]=h(a[i*2+1]);d[i*4+3]=h(1)}
  const t=new T.DataTexture(d,N,N,T.RGBAFormat,T.HalfFloatType);t.magFilter=t.minFilter=T.LinearFilter;t.needsUpdate=true;TR.u.uWarm.value=t;
}
/* noise in three directions that meets itself at the edges, for the clouds */
function trNoise3(){
  if(TR.n3)return TR.n3;const T=OF3.T,N=48,d=new Uint8Array(N*N*N),oct=[4,8,16,32],rnd=of3Rand(12),lat=oct.map(k=>{const a=new Float32Array(k*k*k);for(let i=0;i<a.length;i++)a[i]=rnd();return a});
  for(let z=0,p=0;z<N;z++)for(let y=0;y<N;y++)for(let x=0;x<N;x++){let s=0,a=.52,w=0;oct.forEach((k,o)=>{const L=lat[o],fx=x/N*k,fy=y/N*k,fz=z/N*k,i=Math.floor(fx),j=Math.floor(fy),l=Math.floor(fz);let u=fx-i,v=fy-j,t=fz-l;u=u*u*(3-2*u);v=v*v*(3-2*v);t=t*t*(3-2*t);
      const g=(q,r,c)=>L[((c%k)*k+(r%k))*k+(q%k)],m=(A,B,f)=>A+(B-A)*f;s+=a*m(m(m(g(i,j,l),g(i+1,j,l),u),m(g(i,j+1,l),g(i+1,j+1,l),u),v),m(m(g(i,j,l+1),g(i+1,j,l+1),u),m(g(i,j+1,l+1),g(i+1,j+1,l+1),u),v),t);w+=a;a*=.52});d[p++]=s/w*255}
  const t=new T.Data3DTexture(d,N,N,N);t.format=T.RedFormat;t.minFilter=t.magFilter=T.LinearFilter;t.wrapS=t.wrapT=t.wrapR=T.RepeatWrapping;t.unpackAlignment=1;t.needsUpdate=true;t.userData={shared:1};return TR.n3=t;
}

/* ---------------- finishing the picture ---------------- */
var TR_POS=`uniform sampler2D tC,tD;uniform mat4 uInv;uniform vec3 uEye;varying vec2 vUv;
  vec3 posAt(vec2 uv,float z){vec4 p=uInv*vec4(uv*2.-1.,z*2.-1.,1.);return p.xyz/p.w;}
`;
var TR_AIR_F=TR_POS+TR_NOISE+TR_SKYF+`uniform sampler2D uHgt,uWarm;uniform mat4 uHM;uniform vec4 uBox;uniform vec3 uAmbS,uWarmC;uniform float uWarmK,uT,uStar,uD0,uMistK,uSea;uniform vec2 uPx,uRt,uFw;
  float hAt(vec2 p){vec4 q=uHM*vec4(p.x,0.,p.y,1.);vec2 u=q.xy*.5+.5;return (u.x<0.||u.x>1.||u.y<0.||u.y>1.)?-99.:texture2D(uHgt,u).r;}
  float hash(vec3 p){return fract(sin(dot(p,vec3(12.9898,78.233,45.164)))*43758.5453);}
  void main(){
    float z=texture2D(tD,vUv).r;vec3 far=posAt(vUv,.99999),rd=normalize(far-uEye);
    if(z>=.99999){vec3 s=skyAt(rd);vec3 g=floor(rd*230.);float h=hash(g);s+=uStar*step(.9972,h)*smoothstep(.5,.1,length(fract(rd*230.)-.5))*(.2+.8*hash(g+3.))*vec3(.8,.9,1.);gl_FragColor=vec4(s,1.);return;}
    vec3 c=texture2D(tC,vUv).rgb,P=posAt(vUv,z);float d=distance(P,uEye);
    vec2 zx=vec2(texture2D(tD,vUv+vec2(uPx.x,0.)).r,texture2D(tD,vUv-vec2(uPx.x,0.)).r),zy=vec2(texture2D(tD,vUv+vec2(0.,uPx.y)).r,texture2D(tD,vUv-vec2(0.,uPx.y)).r);
    vec3 dx=abs(zx.x-z)<abs(zx.y-z)?posAt(vUv+vec2(uPx.x,0.),zx.x)-P:P-posAt(vUv-vec2(uPx.x,0.),zx.y),dy=abs(zy.x-z)<abs(zy.y-z)?posAt(vUv+vec2(0.,uPx.y),zy.x)-P:P-posAt(vUv-vec2(0.,uPx.y),zy.y);
    vec3 N=normalize(cross(dx,dy));if(dot(N,uEye-P)<0.)N=-N;
    // how much sky this point sees: the highest thing in each direction, over the town's height map
    float inBox=step(uBox.x,P.x)*step(P.x,uBox.x+uBox.z)*step(uBox.y,P.z)*step(P.z,uBox.y+uBox.w);float ao=1.;
    if(inBox>.5){vec3 Q=P+N*.09;float s=0.,w=0.,j=hash(vec3(gl_FragCoord.xy,1.))*6.283;
      for(int i=0;i<10;i++){float a=(float(i)+.5)*.6283+j*.1;vec2 di=vec2(cos(a),sin(a));float t=0.;for(int k=0;k<5;k++){float r=.13*pow(1.95,float(k))*(1.+.35*fract(j+float(i)*.37));t=max(t,(hAt(Q.xz+di*r)-Q.y)/r*smoothstep(5.,2.,r));}
        float k=max(0.,.35+.65*dot(N,normalize(vec3(di.x,.55,di.y))));s+=k*(1.-t/sqrt(1.+t*t));w+=k;}
      ao=mix(.13,1.,pow(clamp(s/max(w,.01),0.,1.),1.15));}
    float glow=max(c.r,max(c.g,c.b));float em=smoothstep(.55,1.3,glow);vec3 base=c*mix(ao,1.,em);
    // what falls out of the windows: light on whatever is near, at their height
    if(inBox>.5&&uWarmK>0.){vec2 q=(P.xz+N.xz*.12-uBox.xy)/uBox.zw;vec4 w=texture2D(uWarm,q);float y=w.g/max(w.r,1e-3),dyh=P.y-y;float k=w.r*exp(-dyh*dyh*(dyh>0.?2.4:.8));k=k/(1.+k*.32);
      vec3 alb=clamp(c/max(uAmbS*.62,vec3(.01)),0.,1.);base+=alb*uWarmC*k*uWarmK*(1.-em)*(.4+.6*ao)*(.72+.28*N.y);}
    // the air: thin over the town, deep towards the mountains; blue goes first, and comes back as the sky
    float t=max(0.,d-uD0);vec3 T=exp(-t*vec3(.0021,.0030,.0047)*exp(-max(0.,P.y-8.)*.012));vec3 hz=skyAt(normalize(vec3(rd.x,max(rd.y,0.)+.05,rd.z)));
    base=base*T+hz*(1.-T)*.92;
    // mist lying in the valley behind the hill
    float my=smoothstep(9.,-1.5,P.y+(nF(P.xz*.045+uT*.012)-.5)*9.)*smoothstep(16.,70.,t)*uMistK;base=mix(base,hz*1.02,my*.8);
    gl_FragColor=vec4(base,1.);
  }`;
/* 7: clouds, half the size, walked through in steps */
var TR_CLOUD_F=TR_POS+TR_SKYF+`precision highp sampler3D;uniform sampler3D uN3;uniform vec3 uAmbS,uAlpC,uSunC;uniform float uT,uAlp,uShadow,uD0,uCovC;uniform vec2 uFw,uRt;
  float den(vec3 p){float f=dot(p.xz,uFw),u=dot(p.xz,uRt);float back=smoothstep(-26.,-52.,f);if(back<=0.)return 0.;
    float mid=11.+5.*sin(u*.035+1.)+(-f-60.)*.085,th=6.5+3.5*sin(u*.05+f*.03);float e=1.-smoothstep(.35,1.,abs(p.y-mid)/th);if(e<=0.&&p.y>9.)return 0.;
    float low=smoothstep(5.,2.,abs(p.y-2.6-sin(u*.09)*1.6))*smoothstep(-24.,-34.,f)*smoothstep(-75.,-50.,f);e=max(e,low*.93);
    vec3 q=vec3(u,p.y*1.9,f)*.0165+vec3(uT*.0022,0.,uT*.0008);float b=texture(uN3,q).r*.64+texture(uN3,q*2.9+vec3(.3,uT*.002,0.)).r*.25+texture(uN3,q*7.7+vec3(uT*.004,.1,0.)).r*.11;
    return max(0.,b*e*back-(.60-uCovC*.24))*4.2;}
  void main(){
    float z=texture2D(tD,vUv).r;vec3 far=posAt(vUv,min(z,.99999)),rd=normalize(far-uEye);float L=z>=.99999?420.:distance(far,uEye);
    float t0=uD0+22.,n=46.,t1=min(L,uD0+250.);if(t1<=t0){gl_FragColor=vec4(0.,0.,0.,1.);return;}
    float ds=(t1-t0)/n,j=fract(52.9829*fract(dot(gl_FragCoord.xy,vec2(.06711,.00584))));float T=1.;vec3 S=vec3(0.);vec3 amb=skyAt(vec3(rd.x,.5,rd.z)),hz=skyAt(normalize(vec3(rd.x,.05,rd.z)));
    for(float i=0.;i<n;i++){float t=t0+(i+j)*ds;vec3 p=uEye+rd*t;float d=den(p);if(d>.002){
        float up=den(p+vec3(0.,1.6,0.))+den(p+vec3(0.,3.6,0.))*1.3,sd=den(p+vec3(uSunA.x*2.4,.8,uSunA.z*2.4))+den(p+vec3(uSunA.x*5.,1.6,uSunA.z*5.));
        float li=smoothstep(uShadow-9.,uShadow+9.,p.y);
        vec3 c=mix(hz,amb,.4)*(.42+.85*exp(-up*1.5))+(uAlpC*uAlp*li*.75+uSunC*.7)*exp(-sd*1.4);
        float a=1.-exp(-d*ds*.34);float ae=exp(-(t-uD0)*.0024);S+=T*a*mix(hz,c,ae);T*=1.-a;if(T<.02)break;}}
    gl_FragColor=vec4(S,T);
  }`;
var TR_DOWN_F=`uniform sampler2D tC;uniform vec2 uPx;uniform float uFirst;varying vec2 vUv;void main(){vec3 s=vec3(0.);float w=0.;for(int i=-2;i<=2;i++)for(int j=-2;j<=2;j++){float k=exp(-float(i*i+j*j)*.35);vec3 c=texture2D(tC,vUv+vec2(float(i),float(j))*uPx).rgb;if(uFirst>.5){float l=max(c.r,max(c.g,c.b));c*=smoothstep(.7,1.9,l);c=min(c,vec3(6.));}s+=c*k;w+=k;}gl_FragColor=vec4(s/w,1.);}`;
var TR_OUT_F=`uniform sampler2D tC,tCl,tB0,tB1,tB2,tB3;uniform float uT,uExp;uniform vec2 uPx,uHalf;varying vec2 vUv;
  vec3 aces(vec3 x){return clamp((x*(2.51*x+.03))/(x*(2.43*x+.59)+.14),0.,1.);}
  void main(){
    vec4 cl=vec4(0.);float w=0.;for(int i=-1;i<=1;i++)for(int j=-1;j<=1;j++){float k=(i==0?2.:1.)*(j==0?2.:1.);cl+=texture2D(tCl,vUv+vec2(float(i),float(j))*uHalf)*k;w+=k;}cl/=w;
    vec3 c=texture2D(tC,vUv).rgb*cl.a+cl.rgb;
    c+=texture2D(tB0,vUv).rgb*.10+texture2D(tB1,vUv).rgb*.10+texture2D(tB2,vUv).rgb*.09+texture2D(tB3,vUv).rgb*.07;
    c*=uExp;vec2 q=vUv-.5;c*=1.-dot(q,q)*.42;c=aces(c);
    float l=dot(c,vec3(.3,.59,.11));c=mix(vec3(l),c,1.06);
    c=mix(c*12.92,1.055*pow(max(c,0.),vec3(1./2.4))-.055,step(.0031308,c));
    c+=(fract(sin(dot(gl_FragCoord.xy+fract(uT),vec2(12.9898,78.233)))*43758.5453)-.5)*.014;
    gl_FragColor=vec4(c,1.);
  }`;
function trPass(f,u){return new OF3.T.ShaderMaterial({uniforms:u,vertexShader:'varying vec2 vUv;void main(){vUv=uv;gl_Position=vec4(position.xy,0.,1.);}',fragmentShader:f,depthTest:false,depthWrite:false,toneMapped:false})}
function trTargets(){
  const T=OF3.T,s=OF3.r.getDrawingBufferSize(new T.Vector2()),w=Math.max(4,s.x),h=Math.max(4,s.y);if(TR.rt&&TR.rt.w===w&&TR.rt.h===h&&TR.rt.r===OF3.r)return TR.rt;trFree();
  const mk=(a,b,o)=>new T.WebGLRenderTarget(Math.max(1,a),Math.max(1,b),Object.assign({type:T.HalfFloatType,minFilter:T.LinearFilter,magFilter:T.LinearFilter,depthBuffer:false},o)),half=[Math.ceil(w/2),Math.ceil(h/2)];
  const sc=mk(w,h,{samples:4,depthBuffer:true});sc.depthTexture=new T.DepthTexture(w,h,T.UnsignedIntType);
  const q=new T.Mesh(new T.PlaneGeometry(2,2));q.frustumCulled=false;const qs=new T.Scene();qs.add(q);
  return TR.rt={w,h,r:OF3.r,sc,air:mk(w,h),cl:mk(half[0],half[1]),b:[2,4,8,16].map(k=>mk(Math.ceil(w/k),Math.ceil(h/k))),half,q,qs,cam:new T.OrthographicCamera(-1,1,1,-1,0,1)};
}
function trFree(){const R=TR.rt;if(!R)return;[R.sc,R.air,R.cl,...R.b].forEach(t=>t.dispose());if(R.sc.depthTexture)R.sc.depthTexture.dispose();TR.rt=null}
function trRender(now){
  const T=OF3.T,r=OF3.r,u=TR.u,R=trTargets(),c=OF3.cam,V=(x)=>({value:x});
  const dt=Math.min(.05,(now-(TR.at||now))/1000);TR.at=now;if(dt>0&&!OFFICE.static){for(let k=0;k<2;k++)trClothStep(dt/2);trClothPut()}
  u.uT.value=now/1000%4096;u.uEye.value.copy(c.position);u.uInv.value.copy(c.projectionMatrix).multiply(c.matrixWorldInverse).invert();u.uPx.value.set(1/R.w,1/R.h);u.uD0.value=Math.max(8,c.position.length()+14);
  if(!TR.m)TR.m={air:trPass(TR_AIR_F,u),cl:trPass(TR_CLOUD_F,u),down:trPass(TR_DOWN_F,{tC:V(null),uPx:V(new T.Vector2()),uFirst:V(0)}),out:trPass(TR_OUT_F,{tC:V(null),tCl:V(null),tB0:V(null),tB1:V(null),tB2:V(null),tB3:V(null),uT:u.uT,uExp:u.uExp,uPx:u.uPx,uHalf:V(new T.Vector2())})};
  const go=(m,to)=>{R.q.material=m;r.setRenderTarget(to);r.render(R.qs,R.cam)},auto=r.shadowMap.autoUpdate;
  if(ISL_FX.u)ISL_FX.u.uSnow.value=Math.max(ISL_FX.u.uSnow.value,.92);
  r.setRenderTarget(R.sc);r.render(OF3.scene,c);r.shadowMap.autoUpdate=false;
  u.tC.value=R.sc.texture;u.tD.value=R.sc.depthTexture;go(TR.m.air,R.air);go(TR.m.cl,R.cl);
  let from=R.air;R.b.forEach((t,i)=>{const d=TR.m.down.uniforms;d.tC.value=from.texture;d.uPx.value.set(1/from.width,1/from.height);d.uFirst.value=i?0:1;go(TR.m.down,t);from=t});
  const o=TR.m.out.uniforms;o.tC.value=R.air.texture;o.tCl.value=R.cl.texture;R.b.forEach((t,i)=>o['tB'+i].value=t.texture);o.uHalf.value.set(1/R.half[0],1/R.half[1]);go(TR.m.out,null);r.shadowMap.autoUpdate=auto;
}

/* From low down the rooms stand one behind another, and so did their names. The one in front keeps its
   place; what it would cover is lifted clear, with a line down to its room. */
var TR_LIFT=130;
function trApart(){
  const show=(e,on)=>{if(!!e._off===on){e._off=!on;e.style.visibility=on?'':'hidden'}};
  if(typeof grOn!=='function'||!grOn()||!(GR.low>.4)||OF3.focus){Object.values(OF3.el||{}).forEach(e=>show(e,true));return}
  const L=[];Object.keys(OF3.el).forEach(k=>{if(!(k.startsWith('card:')||k==='brain'||k==='files'))return;const e=OF3.el[k],m=/translate\((-?\d+)px,(-?\d+)px\)/.exec(e._t||'');if(m&&e._seen&&e.offsetWidth)L.push({e,x:+m[1],y:+m[2],w:e.offsetWidth,h:e.offsetHeight})});
  // the stop the tour is at keeps its place, then who waits for you, then who works; the others go round them
  const here=typeof TT!=='undefined'&&TT.on&&TT.stops[TT.i],at=here&&here.room?OFFICE.L.rooms.findIndex(r=>r.name===here.room):-1,first=q=>at>=0&&q.e===OF3.el['card:'+at]?3:q.e.classList.contains('wait')?2:q.e.classList.contains('busy')?1:0;
  L.sort((a,b)=>first(b)-first(a)||b.y-a.y);const done=[];
  L.forEach(q=>{const y0=q.y;for(let n=0,o;n<9&&(o=done.find(p=>Math.abs(p.x-q.x)<(p.w+q.w)/2+4&&q.y>p.y-p.h-4&&q.y-q.h<p.y+4));n++)q.y=o.y-o.h-5;
    // a name pushed far from its house says nothing: from that far away it steps aside, and is back as you
    // come closer. Never one that waits for you, or the one the tour is at
    const off=y0-q.y>TR_LIFT&&first(q)<2;show(q.e,!off);if(off)return;done.push(q);
    const up=y0-q.y;if(up){const t=q.e._t.replace(/,-?\d+px\)/,','+q.y+'px)');q.e.style.transform=t;q.e._t=t}if(q.e._up!==up){q.e._up=up;q.e.style.setProperty('--up',up+'px')}});
}

/* ---------------- the build: called by 24tj where its own castle would stand ---------------- */
function trBegin(){
  const T=OF3.T,V=x=>({value:x}),C=()=>V(new T.Color()),D=()=>V(new T.Vector3(0,1,0));TR.m=null;TR.cloth=null;TR.pier=null;TR.tree=islBag();
  TR.u={uNz:ISL_FX.u.uNz,uT:V(0),uSea:V(ISL.sea),uAmbS:C(),uAmbG:C(),uSunD:D(),uSunA:D(),uSunC:C(),uAlpC:C(),uKeyD:D(),uKeyC:C(),uShadow:V(0),uAlp:V(0),uSky:V(null),uFlow:V(null),uFB:V(new T.Vector4()),uWarm:V(null),uWarmC:V(new T.Color(1,.50,.12).multiplyScalar(.98)),uWarmK:V(1),
    uBox:V(new T.Vector4()),uHgt:V(null),uHM:V(new T.Matrix4()),uStar:V(0),uD0:V(60),uMistK:V(.8),uCovC:V(.5),uN3:V(trNoise3()),uRt:V(new T.Vector2(TG_RT[0],TG_RT[1])),uFw:V(new T.Vector2(TG_F[0],TG_F[1])),tC:V(null),tD:V(null),uInv:V(new T.Matrix4()),uEye:V(new T.Vector3()),uPx:V(new T.Vector2()),uExp:V(GR.view.exp||1.3)};
}
function trCrag(sh){TR.tree=trOn()?TR.tree:null;TR.pane=null;const w=islWallAt(sh,Math.PI*1.25),b=10.8;sh.crag={a:17.5,b,r:b,rise:GR.view.rise,q:-(w+b-1.4)};sh.crag.x=TG_F[0]*sh.crag.q;sh.crag.z=TG_F[1]*sh.crag.q;
  TR.rw=4.1;TR.f0=islWallAt(sh,Math.PI/4)+TR.rw+.9}
function trPlace(S,bag,sh,top){
  trWall(bag,sh,top);trHill(S,bag,sh,top);if(!trOn())return;         // no far bank without the finished picture, so no bridge to it
  const posts=trBridge(S,bag,sh,top),h=TR.hall,cols=Object.values((OFFICE.view&&OFFICE.view.colors)||{}).slice(0,6),room=(ISL.sh.rooms||[]).filter(q=>q.r.kind==='dept').map(q=>OFFICE.view.colors[q.r.color]).filter(Boolean);
  TR.lines=[{a:posts[0],b:posts[2],n:44,s:.4},{a:posts[1],b:posts[3],n:44,s:.4}];
  const c=sh.crag,end=(u,f)=>{const p=trXZ(u,f);return [p[0],top+trHillRaw(sh,u,f)+1.9,p[1]]};
  [[-13,c.q+6.6],[8.5,c.q+2.4]].forEach(e=>TR.lines.push({a:h,b:end(e[0],e[1]),n:52,s:.5,sag:.015}));TR.cols=room.length?room:cols;
}
function trEnd(S,sh,top){
  S.add(grPanes(GR.panes));if(GR.lit.pos.length)S.add(grLitMesh(GR.lit));grSky(S);GR.sky.visible=false;GR.warm=[];
  trTerrain(S,sh);trRiver(S);trWoods(S,sh);trCloth(S,TR.lines,TR.cols);grLamps(S);
  TR.land=null;const c=sh.crag,m=trXZ(0,c.q/2),r=31;TR.box=[m[0]-r,m[1]-r,r*2,r*2];TR.u.uBox.value.set(...TR.box);TR.due=1;
}
/* after the sea, the windows and the lights are in: what only the finished town can say */
function trReady(S){if(!trOn()||!TR.due)return;TR.due=0;if(ISL.seaMesh)ISL.seaMesh.visible=false;trWarmth();trHeights(S);if(ISL_FX.gulls)ISL_FX.gulls.visible=false}
function trWinTex(){
  if(TR.wt)return TR.wt;const c=document.createElement('canvas');c.width=64;c.height=96;const g=c.getContext('2d'),q=g.createLinearGradient(0,0,0,96);q.addColorStop(0,'#a84c16');q.addColorStop(.45,'#e07f2c');q.addColorStop(1,'#f7a244');g.fillStyle=q;g.fillRect(0,0,64,96);
  g.fillStyle='rgba(255,240,200,.55)';g.beginPath();g.ellipse(24,60,20,24,0,0,7);g.fill();g.fillStyle='rgba(90,36,12,.5)';g.fillRect(0,0,11,96);g.fillRect(53,0,11,96);g.fillRect(36,64,16,32);
  g.fillStyle='#160d08';[31,0,61].forEach(x=>g.fillRect(x,0,3,96));[0,31,62,93].forEach(y=>g.fillRect(0,y,64,3));const t=new OF3.T.CanvasTexture(c);t.colorSpace=OF3.T.SRGBColorSpace;t.userData.shared=1;return TR.wt=t;
}
