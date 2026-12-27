/* ================= The town's look: surfaces, water, weather and small life =================
   24t-island.js decides what stands where and what moves because of work. This file is only how
   it looks: what a roof, a wall, grass and stone are made of, how the sea moves, the weather,
   and the scenery that makes a place feel lived in. Asked for as "the town is getting boring, do
   something to make it more realistic".

   - **Surfaces are worked out in the shader, not painted.** Every vertex carries a kind
     (ISL_K): grass, tiles, plaster, leaves, stone. The one shared material draws the detail from
     the kind and the place, so there are no image files and still one mesh.
   - **Weather is the person's choice, or left to the day** (localStorage `island.weather`, per
     browser, beside the time of day). Left alone it is fair, cloudy or misty by the date, never
     rain or snow: a storm nobody chose would read as news.
   - **What means something still does.** Smoke comes out of a district's chimneys while somebody
     in it is at work, and the engine steams while it carries work. Gulls, clouds, boats, wind in
     the trees and the fountain are scenery, like the water. No person walks for the look of it.

   Cost: software drawing and small screens (OF3.hq false) get flat surfaces, the simple water, and
   no weather (its choice isn't shown there), gulls or reflections. Every moving thing here is moved in a vertex shader or
   is under thirty objects, and runs at the Office's own rest pace.
   GUI and SUI: this. TUI: nothing to draw; `bento office` prints the plan. */
var ISL_K={plain:0,ground:1,tile:2,plaster:3,leaf:4,stone:5,wood:6,crop:7,sand:8};
var ISL_WX={auto:'Weather by itself',clear:'Clear',cloudy:'Cloudy',mist:'Mist',rain:'Rain',snow:'Snow'};
var ISL_FX={u:null,wx:null,now:{cloud:.35,rain:0,snow:0,mist:0,wind:.5},gulls:null,drops:null,flakes:null,smoke:null,chims:[],puffs:[],spray:null,env:null,sprites:[]};

/* ---------------- the weather ---------------- */
function islWeather(){
  let w='auto';try{w=localStorage.getItem('island.weather')||'auto'}catch(e){}
  if(!ISL_WX[w])w='auto';
  if(w!=='auto')return w;
  const own=typeof grOwn==='function'?grOwn('weather'):undefined;if(own)return own;
  const d=new Date(),h=islHour(),r=islHash(d.getFullYear()*372+d.getMonth()*31+d.getDate(),Math.floor(h/4));
  return r<.12&&h>4.5&&h<9.5?'mist':r>.68?'cloudy':'clear';
}
function islWeatherSet(w){
  try{if(!w||w==='auto')localStorage.removeItem('island.weather');else localStorage.setItem('island.weather',w)}catch(e){}
  islControlsPaint();ISL.hourShown=-1;if(OF3.island&&OF3.scene)islLight();OF3.dirty=true;if(typeof officeKick==='function')officeKick();
}
/* what each weather asks for: cloud cover, rain, snow, mist, wind, all 0 to 1 */
function islWeatherWants(w){
  return {clear:{cloud:.28,rain:0,snow:0,mist:0,wind:.45},cloudy:{cloud:.75,rain:0,snow:0,mist:.08,wind:.6},
    mist:{cloud:.5,rain:0,snow:0,mist:.75,wind:.15},rain:{cloud:1,rain:1,snow:0,mist:.3,wind:.9},snow:{cloud:.8,rain:0,snow:1,mist:.3,wind:.3}}[w];
}

/* ---------------- shared by every shader here ---------------- */
var ISL_GLSL=`
uniform sampler2D uNz;
float iH(vec2 p){p=fract(p*vec2(.1031,.1030));p+=dot(p,p.yx+33.33);return fract((p.x+p.y)*p.x*37.1);}
float iN(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return texture2D(uNz,(i+f+.5)/256.).r;}
float iF(vec2 p){return iN(p)*.55+iN(p*2.13+7.3)*.29+iN(p*4.7+1.9)*.16;}
float iCloud(vec2 w,float t,float cover){float n=iF(w*.075+vec2(t*.011,t*.006));return smoothstep(.78-cover*.42,.95-cover*.3,n);}
`;
function islUniforms(){
  const T=OF3.T;
  // the noise everything reads, as one small texture: one lookup where a hash took four
  const n=256,d=new Uint16Array(n*n);let q=7;for(let i=0;i<d.length;i++){q=(q+0x6D2B79F5)|0;let r=Math.imul(q^(q>>>15),1|q);r=(r+Math.imul(r^(r>>>7),61|r))^r;d[i]=T.DataUtils.toHalfFloat(((r^(r>>>14))>>>0)/4294967296)}
  const nz=new T.DataTexture(d,n,n,T.RedFormat,T.HalfFloatType);nz.wrapS=nz.wrapT=T.RepeatWrapping;nz.magFilter=nz.minFilter=T.LinearFilter;nz.needsUpdate=true;
  if(ISL_FX.nz)ISL_FX.nz.dispose();ISL_FX.nz=nz;
  return ISL_FX.u={uNz:{value:nz},uT:{value:0},uCover:{value:.3},uSnow:{value:0},uSea:{value:0},uWet:{value:0},uDay:{value:1},uWind:{value:.5},uMist:{value:0},uMistCol:{value:new T.Color('#cfe0ea')}};
}
/* ---------------- what things are made of ----------------
   Works on object positions, so a roof that lifts keeps its tiles. */
function islSurface(mat){
  const u=ISL_FX.u,hq=!!OF3.hq;
  if(!hq)return mat;            // drawn in software this detail cost more than the whole town did: 112 to 273 ms a frame
  mat.onBeforeCompile=s=>{
    Object.assign(s.uniforms,u);
    s.vertexShader='attribute float aK;varying float vK;varying vec3 vP,vNo,vWo;uniform float uT,uWind;\n'+s.vertexShader
      .replace('#include <begin_vertex>',`#include <begin_vertex>
        vK=aK;vP=position;vNo=normal;
        if(aK>3.5&&aK<4.5){float sw=uT*(1.1+uWind)+position.x*1.9+position.z*1.3;
          transformed.xz+=vec2(sin(sw),cos(sw*.8))*.03*uWind*clamp((position.y-.25)*1.6,0.,1.);}
        vWo=(modelMatrix*vec4(transformed,1.)).xyz;`);
    s.fragmentShader='varying float vK;varying vec3 vP,vNo,vWo;uniform float uT,uCover,uSnow,uSea,uWet,uDay,uMist;uniform vec3 uMistCol;\n'+ISL_GLSL+s.fragmentShader
      .replace('#include <color_fragment>',`#include <color_fragment>
        float bh=0.,rgh=0.,k=floor(vK+.5);vec3 N0=normalize(vNo);vec3 cc=diffuseColor.rgb;
        vec2 tn=normalize(vec2(-N0.z,N0.x)+1e-4);float al=dot(vP.xz,tn);
        if(k==1.){
          float up=smoothstep(.55,.8,N0.y),gr=smoothstep(.0,.045,cc.g-cc.r);
          float n1=iF(vP.xz*1.1),n2=iF(vP.xz*6.5);
          vec3 grass=cc*(.66+.62*n2);grass=mix(grass,grass*vec3(1.22,1.1,.62),smoothstep(.45,.75,n1)*.55);grass=mix(grass,grass*vec3(.62,.82,.62),smoothstep(.5,.25,n1)*.5);
          vec3 pave=cc*(.86+.24*n2);vec3 rock=cc;
          ${hq?`float bl=iN(vec2(vP.x*34.+vP.z*9.,vP.z*21.));grass*=.8+.4*bl;bh+=gr*up*(bl*.5+n2)*.03;
          vec2 fc=floor(vP.xz*13.);float fh=iH(fc);vec2 fp=fract(vP.xz*13.)-.5;
          if(fh>.972&&n1>.42)grass=mix(grass,fh>.988?vec3(.95,.9,.86):fh>.98?vec3(.93,.72,.2):vec3(.75,.42,.62),smoothstep(.34,.16,length(fp))*.9);
          // laid stones: each its own size and tone, a dark line between
          vec2 g=vP.xz*3.4,gi=floor(g),gf=fract(g);float d1=9.,d2=9.,id=0.;
          for(int j=-1;j<=1;j++)for(int i=-1;i<=1;i++){vec2 b=vec2(float(i),float(j));vec2 o=vec2(iH(gi+b),iH(gi+b+19.7))*.72+.14;float d=length(b+o-gf);if(d<d1){d2=d1;d1=d;id=iH(gi+b+3.1);}else if(d<d2)d2=d;}
          float joint=smoothstep(.02,.13,d2-d1);pave=cc*(.78+.34*id)*(.62+.42*joint)*(.9+.2*n2);bh+=(1.-gr)*up*joint*.018;
          `:''}
          float st=iF(vec2(al*1.6,vP.y*7.+al*.35)),cr=iF(vec2(al*4.6,vP.y*3.2));
          rock=cc*(.62+.68*st);rock=mix(rock,rock*.55,smoothstep(.56,.72,cr));rock=mix(rock,vec3(.2,.27,.11),smoothstep(-.16,.12,vP.y-uSea)*smoothstep(1.3,.3,vP.y-uSea)*smoothstep(.5,.66,cr)*.55);
          rock*=mix(.5,1.,smoothstep(-.3,-.02,vP.y-uSea));bh+=(1.-up)*(st*.05+cr*.03);
          cc=mix(rock,mix(pave,grass,gr),up);rgh=up*(1.-gr)*-.08;
        }else if(k==2.){
          float sl=vP.y/max(.25,sqrt(1.-N0.y*N0.y));
          if(N0.y>.97||N0.y<.12){cc*=.86+.22*iF(vP.xz*5.+vP.y*3.);}
          else{float r=sl*9.5,ri=floor(r),rf=fract(r),c=al*8.5+mod(ri,2.)*.5,ci=floor(c),cf=fract(c);
            float tone=iH(vec2(ci,ri));cc*=.74+.46*tone;cc=mix(cc,cc*vec3(.62,.72,.66),smoothstep(.6,.85,iF(vP.xz*2.2+4.))*.55);
            cc*=.66+.34*smoothstep(0.,.32,rf);cc*=.86+.14*smoothstep(0.,.14,min(cf,1.-cf));
            bh+=(sin(cf*3.14159)*.55+rf*.7)*.022;rgh=-.08;}
        }else if(k==3.){
          float s1=iF(vec2(al*3.,vP.y*3.)+N0.xz*7.),s2=iN(vec2(al*15.,vP.y*1.6));
          cc*=.84+.26*s1;cc*=1.-.13*smoothstep(.55,.9,s2)*smoothstep(1.2,.1,vP.y);cc=mix(cc,cc*vec3(.72,.7,.62),smoothstep(.24,.02,vP.y)*.6);
          bh+=iN(vec2(al*26.,vP.y*26.))*.006;
        }else if(k==4.){
          vec3 q=vP*6.5;float l1=iN(q.xy+q.z*1.7),l2=iN(q.zy*1.9+q.x*2.3+5.);float lf=l1*.55+l2*.45;
          cc*=.48+1.02*lf;cc=mix(cc,cc*vec3(1.4,1.25,.65),smoothstep(.6,.85,lf)*.5*smoothstep(-.1,.7,N0.y));bh+=lf*.12;rgh=.1;
        }else if(k==5.){
          float r=vP.y*7.5,ri=floor(r),rf=fract(r),c=al*4.2+iH(vec2(ri,2.))*.9,ci=floor(c),cf=fract(c);
          if(abs(N0.y)>.7){r=vP.z*4.;ri=floor(r);rf=fract(r);c=vP.x*4.+iH(vec2(ri,5.));ci=floor(c);cf=fract(c);}
          float jo=smoothstep(0.,.13,min(rf,1.-rf))*smoothstep(0.,.07,min(cf,1.-cf));
          float cm=step(1.,-uSea);cc*=mix(.74+.4*iH(vec2(ci,ri)),.88+.2*iH(vec2(ci,ri)),cm)*(mix(.6,.8,cm)+mix(.42,.21,cm)*jo)*(.86+.26*iF(vec2(al,vP.y)*6.));bh+=jo*.016;
        }else if(k==6.){
          float g=iN(vec2(al*2.+vP.y*30.,vP.y*4.+al*1.2));cc*=.72+.5*g;bh+=g*.006;
        }else if(k==7.){cc*=.6+.75*iN(vP.xz*17.);bh+=iN(vP.xz*17.)*.05;}
        else if(k==8.){float w1=iF(vP.xz*.9),rp=sin((vP.x*.8+vP.z)*17.+w1*13.)*.5+.5;cc*=.84+.26*iF(vP.xz*4.)+.05*rp;cc=mix(cc,cc*vec3(1.08,.96,.84),smoothstep(.4,.7,w1)*.5);bh+=rp*.012*smoothstep(.35,.6,w1);}
        else{cc*=.92+.14*iN(vP.xz*9.+vP.y*7.);}
        // rain darkens and shines, snow lies on whatever faces up
        cc*=1.-.3*uWet;float sn=uSnow*smoothstep(.42,.74,N0.y+.22*iF(vWo.xz*3.1)-.1)*step(-.18,vP.y-uSea);if(k==1.)sn*=mix(.34,1.,max(smoothstep(-.07,.06,diffuseColor.g-diffuseColor.r),step(1.,-uSea)*(1.-smoothstep(-.05,.1,vP.y))));cc=mix(cc,vec3(.86,.9,.96),sn*(k==2.||k==6.?.66:.94));bh*=1.-sn*.8;
        diffuseColor.rgb=cc;`)
      .replace('#include <roughnessmap_fragment>',`#include <roughnessmap_fragment>
        roughnessFactor=clamp(roughnessFactor+rgh-uWet*.42*smoothstep(.2,.9,N0.y)*(1.-sn)+sn*.1,.12,1.);`)
      .replace('#include <normal_fragment_maps>',hq?`#include <normal_fragment_maps>
        {vec3 sx=dFdx(-vViewPosition),sy=dFdy(-vViewPosition);vec3 r1=cross(sy,normal),r2=cross(normal,sx);float det=dot(sx,r1);
         vec2 dh=vec2(dFdx(bh),dFdy(bh));vec3 gd=sign(det)*(dh.x*r1+dh.y*r2);normal=normalize(abs(det)*normal-gd*1.6);}`:'#include <normal_fragment_maps>')
      .replace('#include <opaque_fragment>',`#include <opaque_fragment>
        float cl=iCloud(vWo.xz-vWo.y*.6,uT,uCover)*uDay;gl_FragColor.rgb*=mix(vec3(1.),vec3(.56,.63,.74),cl*.85);
        gl_FragColor.rgb=mix(gl_FragColor.rgb,uMistCol,uMist*(.2+.42*iF(vWo.xz*.16+uT*.03)));`);
  };
  mat.customProgramCacheKey=()=>'isl-surface-'+(hq?1:0);
  return mat;
}
/* the shared materials, made new for each build so none keeps an old scene's uniforms */
function islMat(key,o){
  const m=ISL_FX.mats||(ISL_FX.mats={});
  return m[key]||(m[key]=islSurface(new OF3.T.MeshStandardMaterial(Object.assign({vertexColors:true,roughness:.86,metalness:0},o))));
}

/* ---------------- the water ---------------- */
var ISL_WATER_V='varying vec3 vW;void main(){vec4 w=modelMatrix*vec4(position,1.0);vW=w.xyz;gl_Position=projectionMatrix*viewMatrix*w;}';
function islWaterF(){return `uniform sampler2D uField;uniform vec4 uBox;uniform float uTime,uNight,uFoam,uCover,uDay,uWind,uRain,uMist,uFogD;uniform vec3 uDeep,uShallow,uSky,uSun,uSunCol,uMistCol,uSand,uFogC;varying vec3 vW;
  ${ISL_GLSL}
  float wv(vec2 p,float t){float a=0.;
    a+=iN(p*.62+vec2(t*.21,t*.13))*.9;a+=iN(p*1.35+vec2(-t*.24,t*.19))*.5;a+=iN(p*2.9+vec2(t*.4,-t*.27))*.26;a+=iN(p*6.1-vec2(t*.5,t*.42))*.13;
    // long low waves going somewhere: without them the surface only simmered, and read as still
    float b=iN(p*.31+vec2(t*.05,-t*.04))*6.;a+=(sin(p.x*1.15+p.y*.72-t*1.05+b)*.5+sin(p.x*-.55+p.y*1.7-t*1.3+b*1.4)*.32)*.2;return a;}
  void main(){
    vec2 uv=(vW.xz-uBox.xy)/uBox.zw+.5;
    float inside=step(0.,uv.x)*step(uv.x,1.)*step(0.,uv.y)*step(uv.y,1.);
    float d=mix(4.6,(128.-texture2D(uField,uv).r*255.)/28.,inside);
    vec2 p=vW.xz;float t=uTime*(1.15+uWind*.8),e=.09,h0=wv(p,t);
    vec2 gr=vec2(wv(p+vec2(e,0.),t)-h0,wv(p+vec2(0.,e),t)-h0)/e;
    vec3 N=normalize(vec3(-gr.x*(.09+uWind*.12),1.,-gr.y*(.09+uWind*.12)));
    vec3 V=normalize(cameraPosition-vW),L=normalize(uSun);
    float fres=.03+.97*pow(1.-max(dot(V,N),0.),4.);
    // depth: sand shows through, then turquoise, then the deep
    float dd=max(0.,d+(iF(p*.55)-.5)*.9);
    vec3 c=mix(uSand,uShallow,1.-exp(-dd*2.6));c=mix(c,uDeep,1.-exp(-dd*.62));
    c*=.8+.42*iF(p*.13+3.);c*=mix(1.,.74+.42*h0,.75);
    // light dancing on the bottom, where it's shallow
    float ca=1.-abs(2.*iN(p*3.1+gr*.35+vec2(t*.3,-t*.2))-1.),cb=1.-abs(2.*iN(p*3.7-gr*.3-vec2(t*.25,t*.3))-1.);
    c+=uSunCol*pow(ca*cb,5.)*exp(-dd*1.5)*.5*uDay;
    // the sky in it, clouds and all
    float cl=iCloud(p,uTime,uCover);
    vec3 sky=mix(uSky,vec3(1.),iF(p*.09+gr*.12+vec2(uTime*.012))*uCover*.6*uDay);
    c=mix(c,sky,clamp(fres*1.25+max(0.,-gr.y+gr.x)*.055,0.,.6));
    c*=mix(vec3(1.),vec3(.6,.68,.78),cl*.8*uDay);
    // the sun on the water
    vec3 H=normalize(L+V);float sp=pow(max(dot(N,H),0.),190.),sp2=pow(max(dot(normalize(N+vec3(gr.x,0.,gr.y)*.1),H),0.),42.);
    c+=uSunCol*(sp*1.5+sp2*.1)*(1.-uCover*.55)*(1.-cl*uDay)*mix(1.,.5,uNight);
    // and where a wave turns it into your eye
    float gl=iN(p*7.3+vec2(t*.9,t*.5))*iN(p*8.9-vec2(t*.7,-t*.8));c+=mix(uSunCol,vec3(1.),.35)*smoothstep(.62,.8,gl)*smoothstep(1.05,1.5,h0)*(.16+.3*fres)*(1.-uCover*.5)*mix(1.,.55,uNight);
    // at night the long waves carry the light of the sky towards you: dark water hid that they were moving at all
    float lw=iN(p*.31+vec2(t*.05,-t*.04))*6.,ro=sin(p.x*1.15+p.y*.72-t*1.05+lw)*.6+sin(p.x*-.55+p.y*1.7-t*1.3+lw*1.4)*.4;
    c+=mix(uSky,uSunCol,.45)*smoothstep(.25,.95,ro)*(.35+.65*iN(p*vec2(3.1,5.3)+t*.5))*uNight*.16*smoothstep(.3,1.6,d);
    // waves that reach the shore, broken up, and the wet line they leave
    float br=iF(p*2.4+vec2(t*.12,0.)),ph=d*2.7+uTime*.5+br*1.1,li=fract(ph);
    float lap=smoothstep(.0,.1,li)*smoothstep(.36,.1,li)*smoothstep(1.25,.18,d)*smoothstep(.02,.12,d);
    float edge=smoothstep(.3,.06,d+(br-.5)*.24)*step(-.6,d);
    vec2 pw=vec2(p.x*.8+p.y*.6,-p.x*.6+p.y*.8);float caps=smoothstep(1.2,1.32,h0+(uWind-.45)*.3)*smoothstep(.52,.75,iN(vec2(pw.x*3.,pw.y*13.)+t))*smoothstep(1.2,2.6,d);
    float foam=clamp((lap*smoothstep(.32,.62,br)+edge*.8)*uFoam+caps*mix(.06,.36,uDay)*(1.-uRain*.5),0.,1.);
    c=mix(c,vec3(.93,.97,1.)*mix(1.,.42,uNight),foam*.9);
    // drops falling on it
    if(uRain>.01){vec2 g=p*2.6,gi=floor(g),gf=fract(g)-.5;float s=iH(gi),a=fract(uTime*.9+s*7.);float r=length(gf-(vec2(iH(gi+3.),iH(gi+9.))-.5)*.5);
      c+=vec3(.75,.85,.95)*smoothstep(.035,.0,abs(r-a*.32))*(1.-a)*.4*uRain*step(.35,s);}
    c=mix(c,uMistCol,uMist*(.3+.45*iF(p*.16+uTime*.03)));
    float fg=uFogD*length(cameraPosition-vW);c=mix(c,uFogC,1.-exp(-fg*fg));
    gl_FragColor=vec4(c,1.);
    #include <colorspace_fragment>
  }`}

/* software drawing and small screens: the first town's water, two noise reads a pixel */
function islWaterLite(){return `uniform sampler2D uField;uniform vec4 uBox;uniform float uTime,uNight,uFoam,uFogD;uniform vec3 uDeep,uShallow,uSky,uSun,uSunCol,uFogC;varying vec3 vW;
        float h(vec2 p){return fract(sin(dot(p,vec2(12.9898,78.233)))*43758.5453);}
        float n(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.0-2.0*f);return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+vec2(1,1)),f.x),f.y);}
        void main(){
          vec2 uv=(vW.xz-uBox.xy)/uBox.zw+0.5;
          float inside=step(0.0,uv.x)*step(uv.x,1.0)*step(0.0,uv.y)*step(uv.y,1.0);
          float d=mix(4.6,(128.0-texture2D(uField,uv).r*255.0)/28.0,inside);
          float shore=1.0-smoothstep(0.0,2.2,d);
          vec2 q=vW.xz*1.1;
          float w1=n(q+vec2(uTime*.42,uTime*.3)),w2=n(q*2.3-vec2(uTime*.5,-uTime*.34)),w3=n(q*5.1+vec2(uTime*.8,uTime*.56));
          float roll=sin(q.x*1.05+q.y*.66-uTime*1.5+w1*4.);
          vec3 nrm=normalize(vec3((w1-.5)*.35+(w2-.5)*.18+(w3-.5)*.08,1.0,(w2-.5)*.35+(w3-.5)*.08));
          vec3 V=normalize(cameraPosition-vW);
          float fres=pow(1.0-max(dot(V,nrm),0.0),3.0);
          vec3 c=mix(uDeep,uShallow,shore);
          c*=.97+.06*roll+.07*(w2-.5);c=mix(c,uSky,clamp(fres*.5+max(0.,roll)*.05,0.,.6));
          float glint=pow(max(dot(reflect(-normalize(uSun),nrm),V),0.0),110.0);
          c+=uSunCol*glint*(1.0-uNight)*1.3;
          float foam=smoothstep(.55,.2,d)*(1.0-smoothstep(.2,.05,d));
          foam*=.6+.4*sin(uTime*1.6+d*28.0);
          c=mix(c,vec3(1.0),foam*uFoam);
          float fg=uFogD*length(cameraPosition-vW);c=mix(c,uFogC,1.-exp(-fg*fg));gl_FragColor=vec4(c,1.0);
          #include <colorspace_fragment>
        }`}

/* ---------------- natural shapes ---------------- */
/* a lump: an icosphere pushed in and out, the same for a crown, a bush and a rock */
function islLump(r,det,rough,seed){
  const g=new OF3.T.IcosahedronGeometry(r,det),p=g.attributes.position;
  for(let i=0;i<p.count;i++){const x=p.getX(i),y=p.getY(i),z=p.getZ(i),
    k=1+(islNoise(x/r*1.7+seed,y/r*1.7+z/r*1.3+seed*.7)-.5)*rough;p.setXYZ(i,x*k,y*k,z*k)}
  g.computeVertexNormals();
  // soft rather than faceted: the lump's own direction, half and half with the face's
  const n=g.attributes.normal;for(let i=0;i<p.count;i++){const l=Math.hypot(p.getX(i),p.getY(i),p.getZ(i))||1,
    a=n.getX(i)*.4+p.getX(i)/l*.6,b=n.getY(i)*.4+p.getY(i)/l*.6,c=n.getZ(i)*.4+p.getZ(i)/l*.6,m=Math.hypot(a,b,c)||1;n.setXYZ(i,a/m,b/m,c/m)}
  return g;
}
function islCrown(bag,rnd,x,y,z,s,hex){
  const n=OF3.hq?5:2;
  for(let i=0;i<n;i++){const a=i/n*6.283+rnd(),r=i?.17*s:0,k=(i?.2+rnd()*.07:.29)*s,g=islLump(k,OF3.hq?2:1,.5,rnd()*20);
    g.scale(1,.92,1);g.translate(x+Math.cos(a)*r,y+(i?.5+rnd()*.24:.68)*s,z+Math.sin(a)*r);islAdd(bag,g,null,islShade(hex,.86+rnd()*.3),'leaf')}
}
function islRock(bag,rnd,x,y,z,s,hex){const g=islLump(s,1,.8,rnd()*30);g.scale(1,.62,1);g.rotateY(rnd()*6);g.translate(x,y,z);islAdd(bag,g,null,hex||'#8d8578',0,ISL_K.stone)}

/* ---------------- what fills the empty ground: rocks, hedges, fields, a market ----------------
   `free(x,z,gap)` is 24t's own rule about where something may stand. */
function islDress(o){
  const {bag,rnd,dist,height,free,obst,sh,set,top,onPath}=o,T=OF3.T,hq=!!OF3.hq;
  // rocks where land meets water
  const rocks=hq?(set==='canals'?0:set==='islands'?46:64):14;
  for(let i=0,k=0;i<rocks*40&&k<rocks;i++){
    const a=rnd()*6.283,r=sh.hub+rnd()*(sh.rmax+4),x=Math.cos(a)*r,z=Math.sin(a)*r,d=dist(x,z);
    if(d<.12||d>.62)continue;
    const s=.07+rnd()*rnd()*.2;islPart(bag,x,z,s,()=>islRock(bag,rnd,x,Math.max(-.27,height(x,z))+s*.1,z,s,rnd()<.5?'#9a9084':'#7f7a74'),true);k++;
  }
  // bushes at the foot of buildings and houses
  const bushes=hq?46:10;
  for(let i=0,k=0;i<bushes*30&&k<bushes;i++){
    const b=obst[Math.floor(rnd()*obst.length)];if(!b)break;let x,z;
    if(b.rect){const q=b.rect,s=rnd()<.5?-1:1;if(rnd()<.5){x=q.cx+(rnd()*2-1)*q.hx;z=q.cz+s*(q.hz+.17)}else{x=q.cx+s*(q.hx+.17);z=q.cz+(rnd()*2-1)*q.hz}}
    else{const a=rnd()*6.283;x=b.x+Math.cos(a)*(b.r+.1);z=b.z+Math.sin(a)*(b.r+.1)}
    if(dist(x,z)>-.2||onPath(x,z)||height(x,z)<top-.02)continue;
    const s=.07+rnd()*.08;islPart(bag,x,z,s,()=>{const g=islLump(s,1,.6,rnd()*9);g.scale(1,.8,1);g.translate(x,top+s*.45,z);
    islAdd(bag,g,null,islSet().leaves?islShade(islSet().leaves,.84+(k%3)*.08):['#4f7d3f','#5f8f48','#6c9450'][k%3],'leaf');k++;
    if(hq&&rnd()<.4)for(let j=0;j<5;j++){const f=new T.IcosahedronGeometry(.016,0),a=rnd()*6.283;f.translate(x+Math.cos(a)*s*.7,top+s*(.6+rnd()*.5),z+Math.sin(a)*s*.7);islAdd(bag,f,null,['#f3d9e3','#f2c14e','#ffffff','#d96f86'][j%4])}});
  }
  // fields behind the districts: rows of green and gold, a low fence round them
  if(set==='island'||set==='castle'||set==='forest'){
    const want=hq?5:2;
    for(let i=0,k=0;i<900&&k<want;i++){
      const a=rnd()*6.283,r=sh.hub+.8+rnd()*(sh.rmax-sh.hub),x=Math.cos(a)*r,z=Math.sin(a)*r,w=.95+rnd()*.5,d=.7+rnd()*.35;
      if(![[0,0],[-w/2,-d/2],[w/2,-d/2],[-w/2,d/2],[w/2,d/2],[0,d/2],[0,-d/2]].every(c=>free(x+c[0],z+c[1],.62)&&!onPath(x+c[0],z+c[1])))continue;
      if(obst.some(b=>!b.rect&&Math.hypot(b.x-x,b.z-z)<Math.max(w,d)*.62+b.r))continue;
      const stands=islPart(bag,x,z,Math.max(w,d)*.55,()=>{islBox(bag,w,.03,d,x,top+.012,z,'#6f5138',null,0,ISL_K.crop);
      const gold=k%2,rows=Math.floor(d/.11);
      for(let j=0;j<rows;j++){const zz=z-d/2+.07+j*.11,g=islRound(w-.1,.07+rnd()*.04,.065,.012);g.translate(x,top+.055,zz);islAdd(bag,g,null,gold?(j%2?'#c9a441':'#d8b85a'):(j%2?'#5f8f3c':'#79a64a'),0,ISL_K.crop)}
      const fx=w/2+.07,fz=d/2+.07;
      [[-1,'x'],[1,'x'],[-1,'z'],[1,'z']].forEach(f=>{const len=f[1]==='z'?fx*2:fz*2,cx=f[1]==='x'?x+f[0]*fx:x,cz=f[1]==='z'?z+f[0]*fz:z;
        islBox(bag,f[1]==='z'?len:.018,.016,f[1]==='z'?.018:len,cx,top+.11,cz,'#8b6a48');
        for(let t=-len/2;t<=len/2+.01;t+=len/5)islBox(bag,.024,.15,.024,f[1]==='z'?x+t:cx,top+.07,f[1]==='z'?cz:z+t,'#7a5a3c')})});
      if(stands)obst.push({x,z,r:Math.max(w,d)*.62,flat:1});k++;
    }
  }
  // a market on the plaza: striped awnings between the streets, and benches
  if(set!=='forest'){
    const dirs=sh.rooms.map(q=>Math.atan2(q.cz,q.cx)),away=a=>Math.min(...dirs.map(d=>Math.abs(((a-d+Math.PI*3)%(Math.PI*2))-Math.PI)));
    const cols=['#c8553d','#3f7cac','#d9a441','#5b8c5a'];
    for(let i=0,k=0;i<16&&k<(hq?4:2);i++){const a=i/16*Math.PI*2+.2;if(away(a)<.34)continue;
      const r=sh.plaza-.42,x=Math.cos(a)*r,z=Math.sin(a)*r,m=islM(x,top,z,-a+Math.PI/2),c=cols[k%4];
      islBox(bag,.42,.17,.2,0,.085,0,'#8a6442',m,0,ISL_K.wood);
      for(let j=0;j<6;j++){const g=new T.BoxGeometry(.078,.014,.3);g.rotateX(.3);g.translate(-.195+j*.078,.44,.02);islAdd(bag,g,m,j%2?'#f6efe2':c)}
      [[-.2,-.11],[.2,-.11],[-.2,.12],[.2,.12]].forEach(p=>islBox(bag,.016,.44,.016,p[0],.22,p[1],'#5f4630',m));
      for(let j=0;j<8;j++){const f=new T.IcosahedronGeometry(.026,1);f.translate(-.16+(j%4)*.107,.19,j<4?-.05:.04);islAdd(bag,f,m,['#d9483b','#e8a33d','#7fae4f','#b25a86'][(j+k)%4])}
      obst.push({x,z,r:.22});k++}
    for(let i=0,k=0;i<24&&k<6;i++){const a=i/24*Math.PI*2;if(away(a)<.24)continue;const r=1.42,m=islM(Math.cos(a)*r,top,Math.sin(a)*r,-a+Math.PI/2);
      islBox(bag,.3,.02,.09,0,.1,0,'#9a6f47',m,0,ISL_K.wood);islBox(bag,.3,.07,.015,0,.16,.045,'#9a6f47',m,0,ISL_K.wood);
      [-.12,.12].forEach(s=>islBox(bag,.02,.1,.07,s,.05,0,'#3f444c',m));k++;i+=2}
  }
}

/* ---------------- things in the air ---------------- */
function islAir(S,L,sh){
  const T=OF3.T,F=ISL_FX,u=F.u;F.gulls=null;F.drops=null;F.flakes=null;F.puffs=[];F.spray=null;F.sprites=[];
  // the fountain's water: drops on their arcs, moved by the shader
  {const n=OF3.hq?90:30,g=new T.BufferGeometry(),a=new Float32Array(n*3);for(let i=0;i<n;i++){a[i*3]=islHash(i,1)*6.283;a[i*3+1]=islHash(i,2);a[i*3+2]=.55+islHash(i,3)*.5}
   g.setAttribute('position',new T.BufferAttribute(a,3));
   const m=new T.ShaderMaterial({uniforms:{uT:u.uT,uDay:u.uDay},transparent:true,depthWrite:false,
     vertexShader:'uniform float uT;varying float vA;void main(){float t=fract(uT*.55+position.y);float r=t*.62*position.z;vec3 p=vec3(cos(position.x)*r,'+(ISL.top+.74).toFixed(3)+'+t*.62-t*t*1.12,sin(position.x)*r);vA=1.-t*.6;gl_Position=projectionMatrix*modelViewMatrix*vec4(p,1.);gl_PointSize='+(OF3.hq?'2.6':'1.6')+';}',
     fragmentShader:'uniform float uDay;varying float vA;void main(){vec2 d=gl_PointCoord-.5;if(dot(d,d)>.25)discard;gl_FragColor=vec4(mix(vec3(.55,.65,.85),vec3(.93,.98,1.),uDay),vA*.75);}'});
   const p=new T.Points(g,m);p.frustumCulled=false;p.userData.keep=1;S.add(p);F.spray=p}
  // smoke and steam: a small pool of soft puffs
  for(let i=0;i<(OF3.hq?26:10);i++){const s=new T.Sprite(new T.SpriteMaterial({map:of3Glow(),color:0xe9edf2,transparent:true,opacity:0,depthWrite:false}));
    s.visible=false;s.userData={keep:1,t:1};S.add(s);F.puffs.push(s)}
  if(!OF3.hq&&!OF3.live)return;
  // gulls: a flock that crosses the water, wings beating in the shader
  {const n=9,pos=[],bird=[],wing=[];
   for(let i=0;i<n;i++)[[0,0,.07, 0],[0,0,-.07, 0],[.15,0,-.03, 1],[0,0,.07, 0],[-.15,0,-.03, 1],[0,0,-.07, 0]].forEach(v=>{pos.push(v[0],v[1],v[2]);bird.push(i);wing.push(v[3])});
   const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(pos,3));g.setAttribute('aB',new T.Float32BufferAttribute(bird,1));g.setAttribute('aW',new T.Float32BufferAttribute(wing,1));
   const R=(L.R/OF3_U)*1.2;
   const m=new T.ShaderMaterial({uniforms:{uT:u.uT,uDay:u.uDay},side:T.DoubleSide,transparent:true,
     vertexShader:`attribute float aB,aW;uniform float uT;varying float vS;void main(){float s=aB*1.7,a=uT*(.055+fract(aB*.37)*.012)+aB*.16+(aB>5.?2.6:0.);
       float R=${R.toFixed(2)}*(1.+.12*sin(uT*.07+s));vec3 c=vec3(cos(a)*R,4.4+.5*sin(uT*.3+s),sin(a)*R*.92)+vec3(sin(s*3.)*.8,0.,cos(s*5.)*.8);
       float gl=smoothstep(-.2,.5,sin(uT*.23+s)),fl=sin(uT*7.5+s*2.)*.12*gl+.03;vec3 p=position;p.y+=aW*fl;
       float h=-a;p=vec3(p.x*cos(h)-p.z*sin(h),p.y,p.x*sin(h)+p.z*cos(h));vS=aW;gl_Position=projectionMatrix*modelViewMatrix*vec4(c+p,1.);}`,
     fragmentShader:'uniform float uDay;varying float vS;void main(){gl_FragColor=vec4(mix(vec3(.98),vec3(.55,.58,.63),smoothstep(.55,1.,vS)),uDay);}'});
   const b=new T.Mesh(g,m);b.frustumCulled=false;b.userData.keep=1;S.add(b);F.gulls=b}
  // rain and snow: only in the picture while it rains or snows
  const box=L.R/OF3_U*2.6+10;
  {const n=OF3.hq?1500:500,p=new Float32Array(n*6),e=new Float32Array(n*2);for(let i=0;i<n;i++){const x=(islHash(i,1)-.5)*box,y=islHash(i,2)*12,z=(islHash(i,3)-.5)*box;p.set([x,y,z,x,y,z],i*6);e[i*2+1]=1}
   const g=new T.BufferGeometry();g.setAttribute('position',new T.BufferAttribute(p,3));g.setAttribute('aE',new T.BufferAttribute(e,1));
   const m=new T.ShaderMaterial({uniforms:{uT:u.uT,uA:{value:0}},transparent:true,depthWrite:false,
     vertexShader:'attribute float aE;uniform float uT;void main(){vec3 p=position;p.y=mod(p.y-uT*9.,12.);p.y+=aE*.42;p.x+=p.y*.12;gl_Position=projectionMatrix*modelViewMatrix*vec4(p,1.);}',
     fragmentShader:'uniform float uA;void main(){gl_FragColor=vec4(.82,.89,.96,.34*uA);}'});
   const l=new T.LineSegments(g,m);l.frustumCulled=false;l.visible=false;l.userData.keep=1;S.add(l);F.drops=l}
  {const n=OF3.hq?1700:600,p=new Float32Array(n*3);for(let i=0;i<n;i++)p.set([(islHash(i,4)-.5)*box,islHash(i,5)*12,(islHash(i,6)-.5)*box],i*3);
   const g=new T.BufferGeometry();g.setAttribute('position',new T.BufferAttribute(p,3));
   const m=new T.ShaderMaterial({uniforms:{uT:u.uT,uA:{value:0}},transparent:true,depthWrite:false,
     vertexShader:'uniform float uT;varying float vS;void main(){vec3 p=position;float s=fract(position.x*7.3+position.z*3.1);p.y=mod(p.y-uT*(.5+s*.5),12.);p.x+=sin(uT*.8+s*20.)*.3;p.z+=cos(uT*.6+s*31.)*.3;vS=s;gl_Position=projectionMatrix*modelViewMatrix*vec4(p,1.);gl_PointSize=2.+s*3.;}',
     fragmentShader:'uniform float uA;void main(){float d=length(gl_PointCoord-.5);if(d>.5)discard;gl_FragColor=vec4(1.,1.,1.,smoothstep(.5,.15,d)*.85*uA);}'});
   const f=new T.Points(g,m);f.frustumCulled=false;f.visible=false;f.userData.keep=1;S.add(f);F.flakes=f}
}
/* one puff at (x,y,z): smoke from a chimney, steam from the engine */
function islPuff(x,y,z,size,life,white){
  const s=ISL_FX.puffs.find(p=>p.userData.t>=1);if(!s)return;
  Object.assign(s.userData,{t:0,life,size,x,y,z,dx:(Math.random()-.3)*.25});s.material.color.set(white?0xffffff:0xd5d9df);s.visible=true;
}
/* who is at work decides which chimneys smoke; the engine steams on its way */
function islAirTick(now,dt){
  const F=ISL_FX,u=F.u;if(!u)return;
  u.uT.value=(now/1000)%4096;
  const want=islWeatherWants(islWeather()),c=F.now,k=OFFICE.static?1:Math.min(1,dt*.7);let moved=0;
  for(const n in want){const d=want[n]-c[n];if(Math.abs(d)>.002)moved=1;c[n]=Math.abs(d)<.002?want[n]:c[n]+d*k}
  u.uCover.value=c.cloud;u.uSnow.value=c.snow;u.uWet.value=c.rain;u.uWind.value=c.wind;u.uMist.value=c.mist;
  if(ISL.water&&ISL.water.uRain)ISL.water.uRain.value=c.rain;
  if(F.drops){F.drops.visible=c.rain>.02;F.drops.material.uniforms.uA.value=c.rain}
  if(F.flakes){F.flakes.visible=c.snow>.02;F.flakes.material.uniforms.uA.value=c.snow}
  if(F.gulls)F.gulls.visible=c.rain<.4&&(ISL.night||0)<.7;
  if(moved)islLightWeather();
  if(!OFFICE.static&&F.puffs.length){
    F.next=(F.next||0)-dt;
    if(F.next<=0){F.next=.42;
      const busy={};Object.values(OFFICE.people||{}).forEach(p=>{if(p.busy&&p.room)busy[p.room.kind+':'+p.room.name]=1});
      const on=F.chims.filter(h=>h.room&&busy[h.room.kind+':'+h.room.name]);
      if(on.length){const h=on[Math.floor(Math.random()*on.length)];islPuff(h.x,h.y,h.z,.2,3.2)}}
    if(ISL.train&&ISL.train.to!==undefined&&ISL.carrier==='train'&&ISL.cars[0]){F.st=(F.st||0)-dt;if(F.st<=0){F.st=.1;const q=ISL.cars[0].position;islPuff(q.x,q.y+.55,q.z,.17,1.1,true)}}
    F.puffs.forEach(s=>{const d=s.userData;if(d.t>=1)return;d.t+=dt/d.life;if(d.t>=1){s.visible=false;s.material.opacity=0;return}
      const e=d.t;s.position.set(d.x+(d.dx+c.wind*.5)*e*d.life*.3,d.y+e*.85*Math.min(1.4,d.life*.45),d.z-c.wind*e*.2);const z=d.size*(1+e*2.6);s.scale.set(z,z,1);
      s.material.opacity=(1-e)*Math.min(1,e*7)*.62*(1-.6*(ISL.night||0))});
  }
}
/* ---------------- the light, bent by the weather ---------------- */
function islLightWeather(){
  const Lg=ISL.lights,b=ISL.base;if(!Lg||!b)return;
  const c=ISL_FX.now,T=OF3.T,dull=Math.max(0,c.cloud-.28)/.72;
  Lg.sun.intensity=b.sun*(1-dull*.55)*(1-c.mist*.35);
  Lg.hemi.intensity=b.hemi*(1+dull*.18+c.snow*.12);
  const grey=new T.Color('#b4c0ca').multiplyScalar(1-.75*(ISL.night||0)),sky=b.sky.clone().lerp(grey,Math.min(.8,dull*.6+c.mist*.4));
  if(ISL.water){ISL.water.uSky.value.copy(sky);ISL.water.uSunCol.value.copy(b.sunC).multiplyScalar(1-dull*.7)}
  ISL_FX.u.uMistCol.value.copy(b.sky.clone().lerp(new T.Color('#e4eaee').multiplyScalar(1-.8*(ISL.night||0)),.6));
}
/* what glass, water on the ground and wet roofs reflect: a small sky, made once an hour changes */
function islEnv(top,hor,ground){
  if(!OF3.hq||!OF3.T.PMREMGenerator)return;
  const T=OF3.T,F=ISL_FX;
  const s=new T.Scene(),m=new T.ShaderMaterial({side:T.BackSide,uniforms:{a:{value:top},b:{value:hor},c:{value:ground}},
    vertexShader:'varying vec3 v;void main(){v=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
    fragmentShader:'uniform vec3 a,b,c;varying vec3 v;void main(){float y=normalize(v).y;gl_FragColor=vec4(y>0.?mix(b,a,pow(y,.55)):mix(b*.8,c,min(1.,-y*3.)),1.);}'});
  const g=new T.SphereGeometry(5,24,12);s.add(new T.Mesh(g,m));
  try{const pm=new T.PMREMGenerator(OF3.r),rt=pm.fromScene(s,0,.1,20);if(F.env)F.env.dispose();F.env=rt;OF3.scene.environment=rt.texture;OF3.scene.environmentIntensity=.5;pm.dispose()}
  catch(e){}
  g.dispose();m.dispose();
}
