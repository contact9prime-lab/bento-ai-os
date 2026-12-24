/* The live Stage: where everything stands, the camera, and where the labels go.

   Pure arithmetic: no page, no three.js, no drawing. flat.js (Light) and space.js (Full, Cinematic) both
   draw THIS, so a machine that can't afford the glass still sees every part in the same place, and the
   tests run it in Node (tests/test_live_stage.py).

   The object for a mission. The goal is a vessel in the middle, filled to the number. Round it runs a river of
   light, and that is TIME: it rises at the back left where the mission started, comes round the front, and
   today is front right. How high it runs is the count itself. What is left climbs on, thinner, at the pace it
   was expected to keep, to a star at the height of the goal. Each step floats over the day it was taken,
   beliefs hang on the left, what it studied and learned on the right, and still water under it all.
   x is right, y is up, z is towards you. Angles are degrees seen from above: 0 right, 90 towards you, 180 left. */
export const G={core:1.62,coreY:2.5,rise:4.3,low:.35,water:-.62,step:.5,ask:3.5,gauge:[2.3,2.66,3.02],start:234,today:43,end:-66,sx:1.2,sz:.94,r:5.1};
const D=Math.PI/180;
export const at=(deg,r,y)=>[Math.cos(deg*D)*r,y||0,Math.sin(deg*D)*r];
/* a point of the river: which moment, how high, and how far to its outer side */
export const way=(deg,y,out,tall)=>{const r=G.r+(out||0)+.22*Math.sin(deg*D*2.1+.6);return [Math.cos(deg*D)*r*(tall?.74:G.sx),(y||0)+G.low,Math.sin(deg*D)*r*(tall?1.02:G.sz)]};
/* always the same little unevenness for the same part, so nothing stands in a row and nothing jumps */
export const uneven=(id,k)=>{let h=2166136261^(k||0)*7919;for(const c of String(id))h=Math.imul(h^c.charCodeAt(0),16777619);return ((h>>>0)%2000)/1000-1};
export const clamp=(x,a,b)=>Math.max(a,Math.min(b,x));
export const lerp=(a,b,k)=>a+(b-a)*k;

/* a moment as an angle. Before today and after it have scales of their own, so a mission in its first week
   isn't a crush of steps in one corner; the dates are written on the dial. */
export function angleOf(d,t){
  const now=d.at,start=Math.min(d.start||now,now-3600),end=d.end&&d.end>now+3600?d.end:now+Math.max(86400,(now-start)*.5);
  if(t<=now)return lerp(G.start,G.today,clamp((t-start)/(now-start),0,1));
  return lerp(G.today,G.end,clamp((t-now)/(end-now),0,1));
}
/* how high the count's line stands for a number */
export function riseOf(d,n){
  if(n==null||d.to==null||d.from==null||d.to===d.from)return 0;
  return clamp((n-d.from)/(d.to-d.from),0,1.08)*G.rise;
}
/* n things pushed apart along the dial, each as near its own moment as it can be */
export function spread(want,lo,hi,gap){
  const n=want.length;if(!n)return [];
  const g=Math.min(gap,n>1?(hi-lo)/(n-1):gap),out=want.map(x=>clamp(x,lo,hi));      // want runs from hi down to lo
  for(let i=1;i<n;i++)if(out[i]>out[i-1]-g)out[i]=out[i-1]-g;
  if(out[n-1]<lo){out[n-1]=lo;for(let i=n-2;i>=0;i--)if(out[i]<out[i+1]+g)out[i]=out[i+1]+g}
  return out;
}
/* the left of the river turns away from you, so the same step along it covers less of the screen: there the
   angles are given more room. warp() is an angle in even steps, unwarp() the way back */
const WARP=[];{let u=0;for(let a=-120;a<=260;a++){WARP.push(u);u+=1-.62*Math.pow(Math.max(0,-Math.cos((a+8)*D)),1.5)}}
export const warp=a=>{const x=clamp(a+120,0,WARP.length-1.001),i=Math.floor(x);return lerp(WARP[i],WARP[i+1],x-i)};
export const unwarp=u=>{let i=1;while(i<WARP.length-1&&WARP[i]<u)i++;return i-1-120+(u-WARP[i-1])/(WARP[i]-WARP[i-1])};
/* things hung in the air round the vessel, in loose rows, between two angles of the screen */
function hang(list,a0,a1,r,sx,sy,row){
  const out=[],n=list.length,per=Math.max(1,row);
  for(let i=0;i<n;i++){
    const k=Math.floor(i/per),m=Math.min(per,n-k*per),j=i%per,id=list[i].id||i,a=(m===1?(a0+a1)/2:lerp(a0,a1,j/(m-1)))+(k%2?(a1-a0)/(2*Math.max(1,m)):0)+uneven(id,1)*4;
    const rr=r+k*1.3+uneven(id,2)*.22;
    out.push([Math.cos(a*D)*rr*sx,G.coreY+Math.sin(a*D)*rr*sy,(j%2?-.7:.5)-k*.5+uneven(id,3)*.3]);
  }
  return out;
}

/* Every part with its place. `tall` is a phone held upright. */
export function place(sc,tall){
  const by=g=>sc.parts.filter(p=>p.group===g),goal=by('goal')[0],d=(goal&&goal.dial)||{at:sc.at,points:[],band:[]},items=[];
  const add=(p,kind,pos,more)=>items.push({id:p.id,group:p.group,kind,pos,anchor:more&&more.anchor||pos,part:p,scale:1,...(more||{})});
  if(goal)add(goal,'core',[0,G.coreY,0],{anchor:[0,G.coreY+G.core*.2,G.core*.9]});
  const line=(d.points||[]).filter(x=>x.at>=d.start-86400).map(x=>({at:x.at,n:x.n,deg:angleOf(d,x.at),y:riseOf(d,x.n)}));
  if(!line.length||line[0].deg<G.start-1)line.unshift({at:d.start,n:d.from,deg:G.start,y:riseOf(d,d.from)});
  line.push({at:sc.at,n:d.now,deg:G.today,y:d.now==null?line[line.length-1].y:riseOf(d,d.now),now:true});
  const band=(d.band||[]).map(b=>({deg:angleOf(d,b.at),low:riseOf(d,b.low),high:riseOf(d,b.high)}));
  // the river's own height at an angle: the count so far, and after today the middle of the pace it should keep
  const mid=band.length?band.map(b=>({deg:b.deg,y:(b.low+b.high)/2})):[{deg:G.today,y:.9},{deg:G.end,y:G.rise}],now=line[line.length-1].y,pace=a=>{for(let i=1;i<mid.length;i++)if(a>=mid[i].deg){const p=mid[i-1],q=mid[i];return lerp(p.y,q.y,p.deg===q.deg?1:(p.deg-a)/(p.deg-q.deg))}return mid[mid.length-1].y};
  const run=a=>{if(a<=G.today){const k=clamp((G.today-a)/(G.today-G.end),0,1);return lerp(now,pace(a),k*k*(3-2*k)*.2+.8*Math.min(1,k*3)*(k>0?1:0))}
    for(let i=1;i<line.length;i++)if(a>=line[i].deg){const p=line[i-1],q=line[i],k=p.deg===q.deg?1:(p.deg-a)/(p.deg-q.deg),e=k*k*(3-2*k);return lerp(p.y,q.y,e)}return now};
  const on=(a,y,out)=>way(a,y,out,tall);
  const steps=by('step'),next=by('next')[0],doing=steps.filter(p=>p.state==='doing'),past=steps.filter(p=>p.state!=='doing');
  const lo=G.today+(doing.length?17:8),w0=warp(lo),w1=warp(G.start-5),room=w1-w0,gap=clamp(room/Math.max(1,past.length),9,30),as=spread(past.map(p=>warp(angleOf(d,p.at||sc.at))),w0,w1,gap).map(unwarp);
  const size=clamp((past.length>1?room/(past.length-1):gap)/11,.42,1);
  const float=(p,kind,a,s,truly)=>{const u=uneven(p.id,4),q=on(a,run(a)+.86*s+u*.17,.16+uneven(p.id,5)*.2);add(p,kind,q,{scale:s,deg:a,anchor:[q[0],q[1]+.66*s,q[2]],foot:on(truly,run(truly),0),true:truly})};
  past.forEach((p,i)=>float(p,'drop',as[i],size*(p.alert?1.1:1),angleOf(d,p.at||sc.at)));
  doing.forEach((p,i)=>float(p,'drop',G.today-i*15,1.12,G.today));
  if(next)float(next,'next',Math.min(G.today-17-(doing.length>1?15:0),next.at?angleOf(d,next.at):G.today),1,next.at?angleOf(d,next.at):G.today-17);
  by('ask').forEach((p,i)=>{const a=57+i*19,q=at(a,G.ask+.35+(i%2?.4:0),run(Math.max(G.today,a))+.75);if(tall)q[0]*=.8;add(p,'ask',q,{anchor:[q[0],q[1]+.45,q[2]],deg:a})});
  const sx=tall?1.02:1.42,sy=tall?1.14:.82,bs=by('belief'),bp=tall?hang(bs,160,74,3.4,sx,sy,3):hang(bs,166,120,3.35,sx,sy,3);
  bs.forEach((p,i)=>add(p,'seed',bp[i]));
  const ls=by('lesson'),none={id:'none:lesson',group:'lesson',name:'What it learned',empty:true,facts:[],words:[]},lp=hang(ls.length?ls:[none],tall?60:98,tall?60:84,3.05,sx,sy,3);
  if(ls.length)ls.forEach((p,i)=>add(p,'seed',lp[i]));else add(none,'hollow',lp[0]);
  const qs=by('study'),q0=tall?[2.75,5.6,-.6]:[6.1,4.35,-1];
  qs.forEach((p,i)=>{const a=i*137.5+uneven(p.id,6)*16,r=.36+.34*Math.sqrt(i);add(p,'spark',[q0[0]+Math.cos(a*D)*r*1.2,q0[1]+Math.sin(a*D)*r,q0[2]+uneven(p.id,7)*.4],{cluster:q0})});
  by('limit').forEach((p,i)=>{const g=i<3;add(p,g?'gauge':'plain',g?at(150,G.gauge[i],G.water+.02):at(150+(i-2)*9,G.gauge[2]+.4,G.water+.02),{ring:G.gauge[Math.min(i,2)]})});
  const river=[];for(let a=G.start;a>=G.end-.01;a-=2)river.push({deg:a,p:on(a,run(a),0),past:a>=G.today});
  return {items,dial:d,line:line.map(x=>({...x,p:on(x.deg,x.y,0)})),band:fine(band).map(b=>({deg:b.deg,lo:on(b.deg,b.low,0),hi:on(b.deg,b.high,0)})),river,star:on(G.end,G.rise,0),tall:!!tall,weeks:weeks(d).map(w=>({...w,p:on(w.deg,run(w.deg),.62)})),
    box:tall?{x:4.9,lo:-1.1,hi:7.1}:{x:7.3,lo:-1.0,hi:5.5}};
}
/* the same edges, marked every couple of degrees, so they bend and don't break */
function fine(b){
  const out=[];for(let i=1;i<b.length;i++){const p=b[i-1],q=b[i],n=Math.max(1,Math.ceil((p.deg-q.deg)/2.5));for(let k=i===1?0:1;k<=n;k++)out.push({deg:lerp(p.deg,q.deg,k/n),low:lerp(p.low,q.low,k/n),high:lerp(p.high,q.high,k/n)})}
  return out;
}
/* a mark for every week, and which side of today it is on */
export function weeks(d){
  const out=[];if(!d.start)return out;
  const end=d.end||d.at,step=Math.max(1,Math.ceil((end-d.start)/(7*86400)/26))*7*86400;
  for(let t=d.start;t<=end+1&&out.length<60;t+=step)out.push({deg:angleOf(d,t),past:t<=d.at});
  return out;
}

/* ---- the camera ---- */
export const FOV=34;
/* far enough to hold the whole object, in a window of this shape */
export function home(lay,w,h){
  const b=lay.box,asp=w/Math.max(1,h),pitch=(lay.tall?22:16.5)*D,half=Math.tan(FOV*D/2);
  return {yaw:-9*D,pitch,dist:Math.max((b.hi-b.lo)/2/half,b.x/(half*asp))+2.4,x:lay.tall?0:.15,y:(b.lo+b.hi)/2-.25,z:0};
}
/* close to one part, seen a little from its side, with the rest of the river running away behind it */
export function near(lay,it,w,h){
  const p=it.pos,asp=w/Math.max(1,h),wide=it.kind==='core'?2.75:it.kind==='drop'||it.kind==='next'?1.75:it.kind==='gauge'?2.6:1.9;
  const half=Math.tan(FOV*D/2),dist=Math.max(wide/half,wide*.86/(half*asp)),yaw=it.deg!=null?clamp((90-it.deg)*.34,-34,34)*D:clamp(p[0]*4,-22,22)*D;
  // the words sit on the right (below, on a phone), so the part stands a little to the left of the middle
  const off=asp>1.15?wide*.46:0;
  return {yaw,pitch:(it.kind==='gauge'?32:9)*D,dist,x:p[0]+Math.cos(yaw)*off,y:p[1]+(asp<=1.15?-wide*.42:.05),z:p[2]-Math.sin(yaw)*off};
}
export const eye=c=>[c.x+Math.sin(c.yaw)*Math.cos(c.pitch)*c.dist,c.y+Math.sin(c.pitch)*c.dist,c.z+Math.cos(c.yaw)*Math.cos(c.pitch)*c.dist];
/* a point of the object on the screen: [x, y, how far] */
export function project(c,w,h,p){
  const e=eye(c),cy=Math.cos(c.yaw),sy=Math.sin(c.yaw),cp=Math.cos(c.pitch),sp=Math.sin(c.pitch);
  const X=p[0]-e[0],Y=p[1]-e[1],Z=p[2]-e[2],x=cy*X-sy*Z,q=sy*X+cy*Z,y=cp*Y-sp*q,z=-(sp*Y+cp*q),f=h/2/Math.tan(FOV*D/2);
  return z<=.05?[-1e4,-1e4,z]:[w/2+x/z*f,h/2-y/z*f,z];
}
/* moves the camera towards where it is going; true while it still has a way to go */
export function ease(c,to,dt,quick){
  const k=quick?1:1-Math.exp(-dt*3.4);let left=0;
  for(const n of ['yaw','pitch','dist','x','y','z']){const d=to[n]-c[n];c[n]+=d*k;left+=Math.abs(d*(1-k))*(n==='yaw'||n==='pitch'?6:1)}
  if(left<.004){Object.assign(c,to);return false}
  return true;
}

/* ---- labels ---- */
const over=(a,b,m)=>a.x<b.x+b.w+m&&b.x<a.x+a.w+m&&a.y<b.y+b.h+m&&b.y<a.y+a.h+m;
/* Each label beside its part, the most important first, none on another and none off the edge. What finds
   no place is handed back, and the page lists it. `rows`: {id,x,y,w,h,prio,keep}; `keep` holds one where it
   was. `blocks` are boxes nothing may cover. */
export function labels(rows,w,h,blocks,opt){
  const o={edge:10,gap:7,...(opt||{})},done=(blocks||[]).map(b=>({...b})),out=[],left=[];
  const inside=r=>r.x>=o.edge&&r.y>=o.edge&&r.x+r.w<=w-o.edge&&r.y+r.h<=h-o.edge,free=r=>inside(r)&&!done.some(b=>over(r,b,o.gap));
  for(const l of [...rows].sort((a,b)=>b.prio-a.prio)){
    if(l.x<-40||l.x>w+40||l.y<-40||l.y>h+40){left.push(l.id);continue}
    const side=l.x<w/2?-1:1,tries=[];
    if(l.keep)tries.push([l.keep[0],l.keep[1]]);
    for(const r of [20,38,62,92,128,170])for(const [dx,dy] of l.up?[[0,-1],[side,-.8],[-side,-.8],[side,-.2],[-side,-.2]]:[[side,-.35],[side,.25],[side,-.9],[0,-1],[side,.8],[-side,-.6],[0,1],[-side,.3]])
      tries.push([dx>0?r*Math.min(1,dx+.2):dx<0?-r-l.w:-l.w/2,dy*r-l.h/2+(dy<-.6?-l.h/2:dy>.6?l.h/2:0)]);
    const t=tries.find(([x,y])=>free({x:l.x+x,y:l.y+y,w:l.w,h:l.h}));
    if(!t){left.push(l.id);continue}
    const r={id:l.id,x:l.x+t[0],y:l.y+t[1],w:l.w,h:l.h,dx:t[0],dy:t[1]};done.push(r);out.push(r);
  }
  return {placed:out,left};
}

/* ---- how it puts itself together: what needs you first, then the dial, the goal, the steps in order ---- */
export function assembly(lay,first){
  const t={dial:.1},f=new Set(first||[]);let i=0;
  for(const it of lay.items)t[it.id]=f.has(it.id)?.05:it.kind==='core'?.55:it.kind==='drop'||it.kind==='next'?1.0+.13*i++:it.kind==='gauge'?1.5:it.kind==='seed'?1.5+.1*i++:1.9+.05*i++;
  t.end=Math.min(4.6,Math.max(...Object.values(t))+1.1);return t;
}
export const out3=k=>1-Math.pow(1-clamp(k,0,1),3);
export const back=k=>{k=clamp(k,0,1);const c=1.25;return 1+(c+1)*Math.pow(k-1,3)+c*Math.pow(k-1,2)};

/* ---- the look, and which machine gets which ---- */
export const HUE={measured:'#f0e9dc',told:'#f3c98b',estimated:'#8fd3e8',guessed:'#b9a6ff',unknown:'#8791a8',
  good:'#5fe0b0',bad:'#ff7d92',you:'#ffb347',line:'#c9b48a',deep:'#060912',glass:'#7f6bff'};
export function tint(p){
  if(p.alert==='you')return HUE.you;
  return {inside:HUE.good,above:HUE.good,below:HUE.bad,failed:HUE.bad,cut:HUE.bad,unclear:HUE.unknown,skipped:HUE.unknown,doing:'#a99bff',judging:HUE.estimated,
    wrong:'#5d6577',you:HUE.told,learned:HUE.told,done:HUE.estimated,none:HUE.unknown,todo:HUE.unknown,full:HUE.you}[p.state]||HUE[(p.facts[0]||{}).sure]||HUE.unknown;
}
/* Which level a device gets from its own timings, in milliseconds a frame. Asked once is `offer`. */
export function choose(t){
  if(!t||t.none||t.soft)return {level:'light',offer:false,px:1};
  if(t.full==null)return {level:'full',offer:false,px:1};
  if(t.full>34)return {level:'light',offer:false,px:1};
  return {level:'full',offer:t.cine!=null&&t.cine<=13&&t.full<=8,px:t.full>17?1:1.5};
}
