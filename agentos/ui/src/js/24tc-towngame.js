/* ================= The Town's game: the rules =================
   Asked for as "enter the game mode with it just to have fun … whatever you leave it at becomes
   the shape of the town". This file is only the rules: people gather, build and grow a town
   through four ages, raiders come, things happen. It draws nothing, reads no page and knows no
   office, so Node runs it (tests/test_town_game.py plays a whole town to its last age).
   24td-townplay.js is what you see and touch; town.py is the table of pieces (TG_T, sent with
   the office) and the only thing that may be saved.

   - **A game, and it means nothing else.** Townsfolk are not agents. No event here reaches the
     server but the save, and no work, permission or message depends on any of it.
   - **You can't lose your town.** Raiders break what you built out here, never a district, and
     the hall can't fall: they take a share of the stores and go. Raids can be switched off.
   - Everything runs in fixed steps from a seed, so a town plays the same way twice.
   `W` is the world the page (or a test) hands in: dist(x,z) under 0 on land, blocked(x,z) for
   what already stands, nodes to gather from, box {x0,x1,z0,z1}, edge(i) where raiders land. */
var TG_T=null;                       // town.py's table(): types, ages, cats, kinds, max
var TG_STEP=.1, TG_CELL=.3;
var TG_R={speed:.95,carry:8,rate:{food:.75,wood:.8,stone:.66,gold:.55},feed:.62,day:240,
  person:{food:25},personSecs:5,guard:{food:40,gold:15},guardSecs:7,
  hp:{v:26,g:70,r:42},hit:{g:11,r:4},reach:.34,towerRange:3.1,towerHit:11,towerEvery:.9,
  raidFirst:200,raidEvery:230,raidStay:80};
/* What to do next, in order: a line, how far along, and a small present for doing it. */
var TG_GOALS=[
  {id:'wood',text:'Send somebody to cut wood',how:'Press + beside Wood, or tap a tree.',n:1,at:G=>tgJobs(G).wood,give:{food:15}},
  {id:'homes',text:'Build 2 houses',how:'Homes, House, then tap open ground.',n:2,at:G=>tgHas(G,'house'),give:{wood:30}},
  {id:'farm',text:'Build a farm',how:'It never runs out of food.',n:1,at:G=>tgHas(G,'farm'),give:{food:30}},
  {id:'folk',text:'Grow to 8 people',how:'Press New person. Each needs a place to live.',n:8,at:G=>tgFolk(G),give:{wood:30}},
  {id:'village',text:'Become a Village',how:'The button at the top says what it takes.',n:1,at:G=>G.age,give:{stone:40}},
  {id:'market',text:'Build a market',how:'Swap what you have for what you need.',n:1,at:G=>tgHas(G,'market'),give:{gold:20}},
  {id:'watch',text:'Build a watchtower',how:'It shoots raiders by itself.',n:1,at:G=>tgHas(G,'tower'),give:{gold:20}},
  {id:'raid',text:'Hold off a raid',how:'Towers and guards do it.',n:1,at:G=>G.peace?1:G.raids,give:{gold:30}},
  {id:'town',text:'Become a Town',how:'More houses, then the button at the top.',n:2,at:G=>G.age,give:{stone:60}},
  {id:'school',text:'Build a school',how:'Everyone works faster after it.',n:1,at:G=>tgHas(G,'school'),give:{gold:30}},
  {id:'city',text:'Become a City',how:'The land grows once more.',n:3,at:G=>G.age,give:{gold:60}},
  {id:'monument',text:'Build the Great monument',how:'The last thing a city builds.',n:1,at:G=>tgHas(G,'monument'),give:{}}];

function tgRnd(G){G.rs=(G.rs*16807)%2147483647||7;return (G.rs-1)/2147483646}
function tgType(t){return TG_T.types[t]}
function tgDone(it){return it.p===undefined||it.p>=1}
function tgHas(G,t){return G.items.filter(i=>i.t===t&&tgDone(i)).length}
function tgFolk(G){return G.units.filter(u=>u.k==='v').length}
function tgGuards(G){return G.units.filter(u=>u.k==='g').length}
function tgJobs(G){const o={idle:0,food:0,wood:0,stone:0,gold:0,build:0};
  G.units.forEach(u=>{if(u.k==='v')o[u.site?'build':u.job||'idle']++});return o}
function tgCap(G){return Math.min(TG_T.max.folk+TG_T.max.guards,G.items.reduce((n,i)=>n+(tgDone(i)?tgType(i.t).room||0:0),0))}
function tgEv(G,k,o){G.ev.push(Object.assign({k},o||{}));if(G.ev.length>80)G.ev.shift()}

/* A town to play, from what was saved (items already in world places) or a new camp. */
function tgStart(saved,items){
  const s=saved||{},G={age:s.age||0,day:s.day||1,clock:s.clock===undefined?9:s.clock,seed:s.seed||(1+Math.floor(Math.random()*2e9)),
    raids:s.raids||0,raidIn:s.raid_in===undefined?TG_R.raidFirst:s.raid_in,peace:!!s.peace,won:!!s.won,done:(s.done||[]).slice(),
    stock:Object.assign({food:70,wood:110,stone:20,gold:0},s.stock||{}),units:[],items:[],nodes:[],ev:[],shots:[],queue:[],
    t:0,nextId:1,eventIn:70,offer:null,boon:0,raid:null,grid:null,gridAt:-1,ver:1,rally:null};
  G.fresh=!saved;G.rs=(G.seed+G.day*7919+Math.round(G.clock*10))%2147483646+1;      // the map keeps its seed, the luck moves on
  (items||[]).forEach(i=>tgItem(G,i));
  return G;
}
function tgItem(G,i){
  const T=tgType(i.t);if(!T)return null;
  const it=Object.assign({r:0,a:1},i,{id:'i'+(G.nextId++)});
  if(it.hp===undefined)it.hp=T.hp;
  G.items.push(it);G.ver++;return it;
}
function tgHall(G){return G.items.find(i=>i.t==='hall')||null}
/* The people who live here, round the hall: asked for once the hall is standing. */
function tgPeople(G,folk,guards){
  const h=tgHall(G)||{x:0,z:0},put=(k,job)=>{const a=tgRnd(G)*6.283,r=1.05+tgRnd(G)*.6;
    return tgUnit(G,k,h.x+Math.cos(a)*r,h.z+Math.sin(a)*r,job)};
  const f=folk||{idle:4};Object.keys(f).forEach(j=>{for(let i=0;i<f[j];i++)put('v',j==='idle'?'':j)});
  for(let i=0;i<(guards||0);i++)put('g','');
}
function tgUnit(G,k,x,z,job){const u={id:'u'+(G.nextId++),k,x,z,job:job||'',hp:TG_R.hp[k],n:0,ck:'',path:null,cool:0,ph:tgRnd(G)*6.283,st:'idle',yaw:0};G.units.push(u);return u}

/* ---------------- may this stand here, can we pay ---------------- */
function tgPay(G,cost,sign){for(const k in cost)G.stock[k]=Math.max(0,Math.min(TG_T.max.stock,(G.stock[k]||0)+sign*cost[k]))}
function tgCanPay(G,cost){return Object.keys(cost||{}).filter(k=>(G.stock[k]||0)<cost[k])}
function tgNeedWords(G,cost){return tgCanPay(G,cost).map(k=>(cost[k]-(G.stock[k]||0))+' more '+k).join(', ')}
function tgMay(G,t){
  const T=tgType(t);if(!T)return 'There is no such thing to build.';
  if(T.age>G.age)return 'Comes with the '+TG_T.ages[T.age].label+'.';
  if(T.one&&G.items.some(i=>i.t===t))return 'A town has one of these.';
  if(G.items.length>=TG_T.max.items)return 'The town is full. Take something down first.';
  const n=tgNeedWords(G,T.cost);return n?'You need '+n+'.':'';
}
/* The four corners and the middle of a piece, turned the way it stands. */
function tgFoot(t,x,z,r,grow){
  const T=tgType(t),c=Math.cos(r||0),s=Math.sin(r||0),w=T.w/2+(grow||0),d=T.d/2+(grow||0);
  return [[0,0],[-w,-d],[w,-d],[-w,d],[w,d],[0,-d],[0,d],[-w,0],[w,0]].map(p=>[x+p[0]*c+p[1]*s,z-p[0]*s+p[1]*c]);
}
function tgIn(it,x,z,grow){const T=tgType(it.t),c=Math.cos(it.r||0),s=Math.sin(it.r||0),dx=x-it.x,dz=z-it.z,
  lx=dx*c-dz*s,lz=dx*s+dz*c;return Math.abs(lx)<=T.w/2+(grow||0)&&Math.abs(lz)<=T.d/2+(grow||0)}
/* '' when it fits, else the reason in words. `W.why(x,z)` is the page's: a street, a railway. */
function tgFits(G,W,t,x,z,r,skip){
  const T=tgType(t),pts=tgFoot(t,x,z,r);
  if(T.shore){
    // one end on land, the other over water
    const ds=pts.map(p=>W.dist(p[0],p[1]));
    if(!(Math.min(...ds)<-.05&&Math.max(...ds)>.12))return 'A dock stands at the shore, half on the water.';
  }else if(T.water){if(!pts.some(p=>W.dist(p[0],p[1])>.02))return 'A footbridge goes over water.'}
  else if(pts.some(p=>W.dist(p[0],p[1])>-.16))return 'That is too close to the water.';
  if(!T.water)for(const p of pts){const w=W.why?W.why(p[0],p[1],t):'';if(w)return w}
  const gap=T.grid?0:.05;
  for(const i of G.items){if(i===skip||(skip&&skip.has&&skip.has(i)))continue;
    if(Math.hypot(i.x-x,i.z-z)>(T.w+T.d+tgType(i.t).w+tgType(i.t).d)/2+.2)continue;
    if(T.grid&&tgType(i.t).grid){if(Math.hypot(i.x-x,i.z-z)<.4)return 'Something stands there.';continue}
    if(pts.some(p=>tgIn(i,p[0],p[1],gap-.02))||tgFoot(i.t,i.x,i.z,i.r).some(p=>tgIn({t,x,z,r},p[0],p[1],gap-.02)))return 'Something stands there.'}
  return '';
}
/* Pay, mark the ground out and send people to build it. */
function tgPlace(G,W,t,x,z,r,free){
  const why=(free?'':tgMay(G,t))||tgFits(G,W,t,x,z,r);if(why)return {why};
  const T=tgType(t);if(!free)tgPay(G,T.cost,-1);
  const it=tgItem(G,{t,x,z,r:r||0,p:free?1:0,hp:free?T.hp:Math.ceil(T.hp*.25)});
  if(!free)tgSendBuilders(G,it,t==='wall'?1:3);
  tgEv(G,free?'built':'placed',{item:it,free:!!free});return {item:it};
}
function tgSendBuilders(G,it,n){
  const near=(a,b)=>Math.hypot(a.x-it.x,a.z-it.z)-Math.hypot(b.x-it.x,b.z-it.z);
  const free=G.units.filter(u=>u.k==='v'&&!u.site),idle=free.filter(u=>!u.job).sort(near),rest=free.filter(u=>u.job).sort(near);
  idle.concat(rest.slice(0,Math.max(0,(it.t==='wall'?1:2)-idle.length))).slice(0,n).forEach(u=>{u.site=it.id;u.path=null;u.st='go'});
}
/* Take a piece down. Half of what it cost comes back while playing. */
function tgRaze(G,it,refund){
  const T=tgType(it.t);if(refund)for(const k in T.cost)tgPay(G,{[k]:Math.floor(T.cost[k]*(tgDone(it)?.5:1))},1);
  G.items=G.items.filter(i=>i!==it);G.ver++;
  G.units.forEach(u=>{if(u.site===it.id)u.site='';if(u.node===it.id){u.node='';u.path=null}});
}
/* ---------------- who does what ---------------- */
function tgAssign(G,kind,by){
  const v=G.units.filter(u=>u.k==='v');
  if(by<0){const u=v.filter(q=>q.job===kind).pop();if(!u)return false;u.job='';u.node='';u.path=null;return true}
  let u=v.find(q=>!q.job&&!q.site)||v.find(q=>!q.job);
  if(!u){const j=tgJobs(G);let big='',n=1;for(const k of TG_T.kinds)if(k!==kind&&j[k]>n){big=k;n=j[k]}
    u=big&&v.find(q=>q.job===big&&!q.site)}
  if(!u)return false;
  u.job=kind;u.node='';u.path=null;return true;
}
/* Send the nearest free person (or the one chosen) to a tree, a rock, a farm, a site. */
function tgSend(G,at,who){
  const k=at.k||(tgType(at.t||'')||{}).feeds&&'food',pick=who||G.units.filter(u=>u.k==='v'&&!u.site)
    .sort((a,b)=>((a.job?6:0)+Math.hypot(a.x-at.x,a.z-at.z))-((b.job?6:0)+Math.hypot(b.x-at.x,b.z-at.z)))[0];
  if(!pick||pick.k!=='v')return null;
  if(at.t&&!tgDone(at)){pick.site=at.id;pick.path=null;return pick}
  if(!k)return null;
  pick.job=k;pick.node=at.id;pick.site='';pick.path=null;return pick;
}
function tgTrain(G,k){
  const cost=k==='g'?TG_R.guard:TG_R.person,busy=G.queue.length;
  if(k==='g'&&!tgHas(G,'barracks'))return 'Guards train at a barracks.';
  if(busy>=5)return 'Five are already on their way.';
  if(tgFolk(G)+tgGuards(G)+busy>=tgCap(G))return 'Nobody else has a place to live. Build a house.';
  if(k==='v'&&tgFolk(G)+busy>=TG_T.max.folk)return 'This town is as big as it gets.';
  if(k==='g'&&tgGuards(G)>=TG_T.max.guards)return 'That is all the guards a town can feed.';
  const n=tgNeedWords(G,cost);if(n)return 'You need '+n+'.';
  tgPay(G,cost,-1);G.queue.push({k,t:0,secs:k==='g'?TG_R.guardSecs:TG_R.personSecs});return '';
}
function tgAgeNext(G){
  const a=TG_T.ages[G.age+1];if(!a)return null;
  const homes=tgHas(G,'house'),why=homes<a.homes?(a.homes-homes)+' more '+(a.homes-homes===1?'house':'houses'):'',pay=tgNeedWords(G,a.cost);
  return {label:a.label,cost:a.cost,homes:a.homes,have:homes,why:[why,pay].filter(Boolean).join(', ')};
}
function tgAgeUp(G){const n=tgAgeNext(G);if(!n||n.why)return false;tgPay(G,n.cost,-1);G.age++;tgEv(G,'age',{age:G.age});return true}
/* The market: three of what you have for two of what you need, a little better with an inn. */
function tgSwapRate(G){return tgHas(G,'inn')?.75:.62}
function tgSwap(G,from,to,n){
  if(!tgHas(G,'market'))return 'Build a market first.';
  if(from===to||!(G.stock[from]>=n))return 'You need '+n+' '+from+'.';
  tgPay(G,{[from]:n},-1);tgPay(G,{[to]:Math.round(n*tgSwapRate(G))},1);return '';
}
/* ---------------- finding the way ---------------- */
function tgGrid(G,W){
  if(G.grid&&G.gridAt===G.ver)return G.grid;
  const b=W.box,nx=Math.ceil((b.x1-b.x0)/TG_CELL),nz=Math.ceil((b.z1-b.z0)/TG_CELL);
  if(!W.base){W.base=new Uint8Array(nx*nz);for(let j=0;j<nz;j++)for(let i=0;i<nx;i++){const x=b.x0+(i+.5)*TG_CELL,z=b.z0+(j+.5)*TG_CELL;
    W.base[j*nx+i]=W.dist(x,z)<-.1&&!W.blocked(x,z)?1:0}}
  const c=W.base.slice();
  G.items.forEach(it=>{const T=tgType(it.t);if(T.flat&&!T.water||it.t==='flowers')return;
    const R=Math.hypot(T.w,T.d)/2+.1,v=T.water?1:it.t==='wall'?20:it.t==='gate'?3:0;
    for(let j=Math.max(0,Math.floor((it.z-R-b.z0)/TG_CELL));j<=Math.min(nz-1,Math.floor((it.z+R-b.z0)/TG_CELL));j++)
      for(let i=Math.max(0,Math.floor((it.x-R-b.x0)/TG_CELL));i<=Math.min(nx-1,Math.floor((it.x+R-b.x0)/TG_CELL));i++){
        const x=b.x0+(i+.5)*TG_CELL,z=b.z0+(j+.5)*TG_CELL;if(!tgIn(it,x,z,T.grid?.02:-.02))continue;
        const k=j*nx+i;if(T.water||c[k])c[k]=v}});
  G.gridAt=G.ver;return G.grid={x0:b.x0,z0:b.z0,nx,nz,c};
}
function tgCellAt(g,x,z){const i=Math.floor((x-g.x0)/TG_CELL),j=Math.floor((z-g.z0)/TG_CELL);return i<0||j<0||i>=g.nx||j>=g.nz?-1:j*g.nx+i}
/* A* over the grid to within `near` of (x,z). Points in the world, or null when there is no way. */
function tgPath(g,sx,sz,x,z,near){
  const s=tgCellAt(g,sx,sz),N=g.nx*g.nz;if(s<0)return null;
  const G1=tgPath.g&&tgPath.g.length===N?tgPath.g.fill(Infinity):(tgPath.g=new Float32Array(N).fill(Infinity)),
    from=tgPath.f&&tgPath.f.length===N?tgPath.f:(tgPath.f=new Int32Array(N)),shut=tgPath.s&&tgPath.s.length===N?tgPath.s.fill(0):(tgPath.s=new Uint8Array(N));
  const px=i=>g.x0+(i%g.nx+.5)*TG_CELL,pz=i=>g.z0+(Math.floor(i/g.nx)+.5)*TG_CELL,H=i=>Math.max(0,Math.hypot(px(i)-x,pz(i)-z)-near)/TG_CELL;
  const heap=[],up=n=>{let k=heap.push(n)-1;while(k){const p=(k-1)>>1;if(heap[p][0]<=heap[k][0])break;[heap[p],heap[k]]=[heap[k],heap[p]];k=p}},
    pop=()=>{const r=heap[0],l=heap.pop();if(heap.length){heap[0]=l;let k=0;for(;;){let m=k,a=2*k+1;if(a<heap.length&&heap[a][0]<heap[m][0])m=a;if(a+1<heap.length&&heap[a+1][0]<heap[m][0])m=a+1;if(m===k)break;[heap[m],heap[k]]=[heap[k],heap[m]];k=m}}return r};
  G1[s]=0;from[s]=-1;up([H(s),s]);let end=-1,best=s,bh=H(s);
  for(let n=0;heap.length&&n<9000;n++){
    const c=pop()[1];if(shut[c])continue;shut[c]=1;
    const h=H(c);if(h<bh){bh=h;best=c}
    if(h<=.01){end=c;break}
    const ci=c%g.nx,cj=(c-ci)/g.nx;
    for(let dj=-1;dj<=1;dj++)for(let di=-1;di<=1;di++){if(!di&&!dj)continue;
      const i=ci+di,j=cj+dj;if(i<0||j<0||i>=g.nx||j>=g.nz)continue;const k=j*g.nx+i;if(shut[k]||!g.c[k])continue;
      if(di&&dj&&(!g.c[cj*g.nx+i]||!g.c[j*g.nx+ci]))continue;      // never through a corner
      const d=G1[c]+(di&&dj?1.414:1)*g.c[k];if(d<G1[k]){G1[k]=d;from[k]=c;up([d+H(k),k])}}
  }
  const reached=end>=0;if(!reached)end=best;
  const pts=[];for(let c=end;c>=0&&c!==s;c=from[c])pts.push([px(c),pz(c)]);
  pts.reverse();
  // pull the string: walk straight wherever the ground between is open
  const out=[];let at=[sx,sz];
  for(let i=0;i<pts.length;){let j=pts.length-1;while(j>i&&!tgClear(g,at,pts[j]))j--;out.push(pts[j]);at=pts[j];i=j+1}
  out.reached=reached;return out;
}
function tgClear(g,a,b){const l=Math.hypot(b[0]-a[0],b[1]-a[1]),n=Math.ceil(l/(TG_CELL*.45));
  for(let k=1;k<n;k++){const c=tgCellAt(g,a[0]+(b[0]-a[0])*k/n,a[1]+(b[1]-a[1])*k/n);if(c<0||g.c[c]!==1)return false}return true}
/* Walk towards (x,z) until within `near`; true when there. */
function tgGo(G,W,u,x,z,near,dt,fast){
  const d=Math.hypot(u.x-x,u.z-z);if(d<=near){u.path=null;u.move=0;return true}
  if(!u.path||u.px!==x||u.pz!==z||u.pv!==G.ver){u.px=x;u.pz=z;u.pv=G.ver;u.pi=0;u.path=tgPath(tgGrid(G,W),u.x,u.z,x,z,near)||[[x,z]];
    u.lost=u.path.reached===false}
  let left=TG_R.speed*(fast||1)*dt;u.move=1;
  while(left>0&&u.pi<u.path.length){const p=u.path[u.pi],dx=p[0]-u.x,dz=p[1]-u.z,l=Math.hypot(dx,dz);
    if(l>.001)u.yaw=Math.atan2(dx,dz);
    if(l<=left){u.x=p[0];u.z=p[1];left-=l;u.pi++}else{u.x+=dx/l*left;u.z+=dz/l*left;left=0}}
  if(u.pi>=u.path.length){u.move=0;const e=Math.hypot(u.x-x,u.z-z);if(e<=near+.3||u.lost)return true;u.path=null}
  return false;
}
/* ---------------- one step ---------------- */
function tgTick(G,W,dt){
  G.t+=dt;G.clock+=dt*24/TG_R.day;if(G.clock>=24){G.clock-=24;G.day++;tgEv(G,'day',{day:G.day})}
  G.boon=Math.max(0,G.boon-dt);
  if(G.offer&&(G.offer.t-=dt)<=0){G.offer=null;tgEv(G,'offer')}
  tgQueue(G,dt);
  const by={};G.nodes.forEach(n=>by[n.id]=n);G.items.forEach(i=>by[i.id]=i);G.by=by;
  const load={};G.units.forEach(u=>{if(u.k==='v'&&u.node)load[u.node]=(load[u.node]||0)+1});G.load=load;
  const bad=G.units.filter(u=>u.k==='r');
  G.sites=G.items.filter(i=>!tgDone(i));
  G.units.slice().forEach(u=>{if(u.hp<=0)return;u.cool=Math.max(0,u.cool-dt);
    u.k==='v'?tgVillager(G,W,u,dt,bad):u.k==='g'?tgGuard(G,W,u,dt,bad):tgRaider(G,W,u,dt)});
  tgTowers(G,dt,bad);tgRaid(G,W,dt);tgHappen(G,W,dt);
  const gone=G.units.filter(u=>u.hp<=0);
  if(gone.length){G.units=G.units.filter(u=>u.hp>0);gone.forEach(u=>tgEv(G,'gone',{unit:u}))}
  tgGoals(G);
}
function tgQueue(G,dt){
  const q=G.queue[0];if(!q)return;q.t+=dt;if(q.t<q.secs)return;
  G.queue.shift();const at=(q.k==='g'&&G.items.find(i=>i.t==='barracks'&&tgDone(i)))||tgHall(G)||{x:0,z:0};
  const a=tgRnd(G)*6.283,u=tgUnit(G,q.k,at.x+Math.cos(a)*1.0,at.z+Math.sin(a)*1.0,'');tgEv(G,'born',{unit:u});
}
function tgPick(G,u){
  let best=null,bd=1e9;const from=u.last||u;
  const see=(n,d)=>{if(d<bd){bd=d;best=n}};
  G.nodes.forEach(n=>{if(n.k===u.job&&n.n>0&&(G.load[n.id]||0)<4)see(n,Math.hypot(n.x-from.x,n.z-from.z)+(G.load[n.id]||0)*.25)});
  if(u.job==='food')G.items.forEach(i=>{if(tgType(i.t).feeds&&tgDone(i)&&(G.load[i.id]||0)<2)see(i,Math.hypot(i.x-from.x,i.z-from.z)*.7)});
  return best;
}
function tgDrop(G,u){
  let best=null,bd=1e9;G.items.forEach(i=>{if(!tgDone(i)||!(i.t==='hall'||(tgType(i.t).drop||[]).includes(u.ck)))return;
    const d=Math.hypot(i.x-u.x,i.z-u.z);if(d<bd){bd=d;best=i}});return best}
function tgHalf(it){const T=tgType(it.t);return Math.min(T.w,T.d)/2+TG_R.reach}
function tgVillager(G,W,u,dt,bad){
  // raiders close by: run for the hall, and stay by it until they are gone
  const foe=bad.length&&bad.some(r=>Math.hypot(r.x-u.x,r.z-u.z)<(u.st==='flee'?3.4:1.9)),hall=tgHall(G);
  if(foe&&hall){u.st='flee';tgGo(G,W,u,hall.x,hall.z,1.3,dt,1.35);return}
  const pace=tgHas1(G,'school')?1.25:1;
  if(u.site){const s=G.by[u.site];
    if(!s||tgDone(s)){u.site='';u.st='idle'}
    else{if(tgGo(G,W,u,s.x,s.z,tgHalf(s)+.1,dt,pace)){u.st='build';u.yaw=Math.atan2(s.x-u.x,s.z-u.z);
        const T=tgType(s.t),was=s.p;s.p=Math.min(1,s.p+dt/T.secs*.5*pace);s.hp=Math.min(T.hp,s.hp+T.hp*.75*(s.p-was));
        if(s.p>=1){delete s.p;s.hp=T.hp;G.ver++;tgEv(G,'built',{item:s});
          // whoever built a farm or a dock with nothing else to do stays and works it
          if(T.feeds&&!u.job){u.job='food';u.node=s.id}}
      }else u.st='go';return}}
  if(!u.job){
    // something half built and nobody at it: an idle person goes
    const s=(G.sites||[]).find(i=>!G.units.some(q=>q.site===i.id));if(s){u.site=s.id;return}
    u.st='idle';u.move=0;return}
  if(u.n>=TG_R.carry||(u.n>0&&u.ck!==u.job)){const d=tgDrop(G,u);if(!d){u.st='idle';u.move=0;return}
    if(tgGo(G,W,u,d.x,d.z,tgHalf(d)+.12,dt,pace)){tgPay(G,{[u.ck]:Math.round(u.n)},1);tgEv(G,'gain',{x:u.x,z:u.z,kind:u.ck,n:Math.round(u.n)});u.n=0;u.ck=''}
    u.st='haul';return}
  let n=u.node&&G.by[u.node];
  if(!n||(n.k&&n.n<=0)){n=tgPick(G,u);
    if(!n){u.job='';u.node='';u.st='idle';u.move=0;if(!G.dry||G.t-G.dry>12){G.dry=G.t;tgEv(G,'dry',{unit:u})}return}
    u.node=n.id;G.load[n.id]=(G.load[n.id]||0)+1;u.path=null}
  const feeds=!n.k,near=feeds?(n.t==='farm'?.32:tgHalf(n)):.36;
  if(!tgGo(G,W,u,n.x,n.z,near,dt,pace)){u.st='go';return}
  u.st='work';u.last={x:n.x,z:n.z};if(!feeds)u.yaw=Math.atan2(n.x-u.x,n.z-u.z);
  const kind=n.k||'food',rate=(feeds?TG_R.feed*(n.t==='farm'&&tgHas1(G,'mill')?1.3:1)*(G.boon>0?2:1):TG_R.rate[kind])*pace;
  let got=rate*dt;if(n.k){got=Math.min(got,n.n);n.n-=got;if(n.n<=.001){n.n=0;G.nodes=G.nodes.filter(q=>q!==n);tgEv(G,'spent',{node:n});u.node=''}}
  u.ck=kind;u.n+=got;
}
function tgHas1(G,t){return G.items.some(i=>i.t===t&&tgDone(i))}
/* ---------------- raiders, guards, towers ---------------- */
function tgStrike(G,u,foe,hit,dt){u.st='fight';u.move=0;u.yaw=Math.atan2(foe.x-u.x,foe.z-u.z);foe.hp-=hit*dt;foe.hurt=G.t}
function tgGuard(G,W,u,dt,bad){
  let foe=null,bd=1e9;bad.forEach(r=>{const d=Math.hypot(r.x-u.x,r.z-u.z);if(r.hp>0&&d<bd){bd=d;foe=r}});
  if(foe){if(bd<.42)return tgStrike(G,u,foe,TG_R.hit.g*(tgHas1(G,'smithy')?1.4:1),dt);
    if(G.t-(u.repath||0)>.8){u.repath=G.t;u.fx=foe.x;u.fz=foe.z}
    u.st='go';tgGo(G,W,u,u.fx,u.fz,.3,dt,1.3);return}
  u.hp=Math.min(TG_R.hp.g,u.hp+dt*2);
  const b=G.rally||G.items.find(i=>i.t==='barracks')||tgHall(G);if(!b)return;
  const i=G.units.filter(q=>q.k==='g').indexOf(u),x=b.x+((i%5)-2)*.3,z=b.z+(G.rally?0:.95)+Math.floor(i/5)*.3;
  u.st=tgGo(G,W,u,x,z,.12,dt)?'idle':'go';
}
function tgRaider(G,W,u,dt){
  const R=G.raid;if(!R||R.leave){u.st='go';if(tgGo(G,W,u,u.hx,u.hz,.5,dt,1.3)){u.hp=0;u.left=1;if(R)R.gone++}return}
  const foe=G.units.find(q=>q.k!=='r'&&q.hp>0&&Math.hypot(q.x-u.x,q.z-u.z)<.44);
  if(foe)return tgStrike(G,u,foe,TG_R.hit.r*(foe.k==='v'?1.3:2),dt);
  if(!u.goal||!G.by[u.goal]||G.t-(u.chose||0)>7){u.chose=G.t;let bd=1e9;u.goal='';
    G.items.forEach(i=>{const T=tgType(i.t);if(T.hp<50)return;const d=Math.hypot(i.x-u.x,i.z-u.z)*(T.cat==='pretty'?1.6:i.t==='wall'?2.2:i.t==='hall'?1.3:1);if(d<bd){bd=d;u.goal=i.id}})}
  const t=G.by[u.goal];if(!t){R.leave=1;return}
  // a wall in the way is broken first
  const g=tgGrid(G,W);if(u.path&&u.pi<u.path.length&&!u.wall){const p=u.path[u.pi],l=Math.hypot(p[0]-u.x,p[1]-u.z)||1,k=.34,
      w=G.items.find(i=>(i.t==='wall'||i.t==='gate')&&tgIn(i,u.x+(p[0]-u.x)/l*k,u.z+(p[1]-u.z)/l*k,.06));if(w)u.wall=w.id}
  const wall=u.wall&&G.by[u.wall];if(!wall)u.wall='';
  const at=wall||t;
  if(wall||tgGo(G,W,u,t.x,t.z,tgHalf(t)+.08,dt,.8)){u.st='fight';u.move=0;u.yaw=Math.atan2(at.x-u.x,at.z-u.z);at.hp-=TG_R.hit.r*dt;at.hurt=G.t;
    if(at.hp<=0)tgFall(G,at)}else u.st='go';
}
/* A building raiders brought down. The hall never falls: they take a share and go. */
function tgFall(G,it){
  if(!G.items.includes(it))return;
  if(it.t==='hall'){it.hp=Math.round(tgType('hall').hp*.4);const took=[];TG_T.kinds.forEach(k=>{const n=Math.floor(G.stock[k]*.35);if(n){G.stock[k]-=n;took.push(n+' '+k)}});
    if(G.raid)G.raid.leave=1;tgEv(G,'robbed',{took:took.join(', ')});return}
  tgRaze(G,it,false);if(G.raid)G.raid.broke++;tgEv(G,'lost',{item:it});
}
function tgTowers(G,dt,bad){
  G.shots=G.shots.filter(s=>(s.t+=dt)<.28);if(!bad.length)return;
  G.items.forEach(i=>{if((i.t!=='tower'&&i.t!=='hall')||!tgDone(i))return;i.cool=Math.max(0,(i.cool||0)-dt);if(i.cool)return;
    const f=bad.find(r=>r.hp>0&&Math.hypot(r.x-i.x,r.z-i.z)<TG_R.towerRange*(i.t==='hall'?.7:1));if(!f)return;
    i.cool=TG_R.towerEvery;f.hp-=TG_R.towerHit*(i.t==='hall'?.5:1)*(tgHas1(G,'smithy')?1.4:1);f.hurt=G.t;G.shots.push({x0:i.x,z0:i.z,x1:f.x,z1:f.z,t:0})});
}
function tgRaid(G,W,dt){
  const R=G.raid;
  if(R){R.t+=dt;if(R.t>TG_R.raidStay)R.leave=1;
    if(!G.units.some(u=>u.k==='r'&&u.hp>0)){G.raid=null;const won=R.n>R.gone;G.raids++;
      const gold=won?12+6*(R.n-R.gone):0;if(gold)tgPay(G,{gold},1);tgEv(G,'raidover',{won,gold,broke:R.broke})}
    return}
  if(G.peace||G.age<1){G.warned=0;return}
  const was=G.raidIn;G.raidIn-=dt;
  if(!G.warned&&G.raidIn<=22){G.warned=1;G.land=W.edge(Math.floor(tgRnd(G)*97));tgEv(G,'warn',{x:G.land.x,z:G.land.z})}
  if(G.raidIn>0||was<=0&&!G.land)return;
  const n=Math.min(18,2+Math.floor(G.raids*.9)+(G.age-1)*2),at=G.land||W.edge(1);
  for(let i=0;i<n;i++){const u=tgUnit(G,'r',at.x+(tgRnd(G)-.5)*.9,at.z+(tgRnd(G)-.5)*.9,'');u.hp=TG_R.hp.r*(1+.12*(G.age-1));u.hx=at.x;u.hz=at.z}
  G.raid={t:0,n,gone:0,broke:0,leave:0};G.raidIn=TG_R.raidEvery;G.warned=0;G.land=null;tgEv(G,'raid',{n,x:at.x,z:at.z});
}
/* ---------------- things that happen ---------------- */
function tgHappen(G,W,dt){
  if(G.raid)return;G.eventIn-=dt*(tgHas1(G,'inn')?1.5:1);if(G.eventIn>0)return;
  G.eventIn=75+tgRnd(G)*60;const r=tgRnd(G),room=tgCap(G)-tgFolk(G)-tgGuards(G)-G.queue.length;
  if(r<.34&&room>0){const n=Math.min(room,1+Math.floor(tgRnd(G)*2)),h=tgHall(G)||{x:0,z:0};
    for(let i=0;i<n;i++)tgUnit(G,'v',h.x+1+tgRnd(G)*.4,h.z+1+tgRnd(G)*.4,'');if(tgHas1(G,'inn'))tgPay(G,{gold:8},1);tgEv(G,'travellers',{n})}
  else if(r<.62){const ks=TG_T.kinds.slice(0,G.age?4:3),give=ks[Math.floor(tgRnd(G)*ks.length)],get=ks.filter(k=>k!==give)[Math.floor(tgRnd(G)*(ks.length-1))],n=20+10*Math.floor(tgRnd(G)*4)*(G.age?1:.5);
    G.offer={give:{k:give,n:Math.round(n)},get:{k:get,n:Math.round(n*(1.1+tgRnd(G)*.6))},t:45};tgEv(G,'offer')}
  else if(r<.82){const s=W.spot&&W.spot(()=>tgRnd(G));if(s){const n={id:'chest'+G.nextId++,k:'chest',x:s.x,z:s.z,n:1};G.nodes.push(n);tgEv(G,'chest',{node:n})}}
  else if(tgHas1(G,'farm')){G.boon=45;tgEv(G,'harvest')}
}
function tgTakeOffer(G){const o=G.offer;if(!o)return '';if(G.stock[o.give.k]<o.give.n)return 'You need '+(o.give.n-G.stock[o.give.k])+' more '+o.give.k+'.';
  tgPay(G,{[o.give.k]:o.give.n},-1);tgPay(G,{[o.get.k]:o.get.n},1);G.offer=null;return ''}
function tgOpenChest(G,n){const gold=15+Math.floor(tgRnd(G)*25)+G.age*10;G.nodes=G.nodes.filter(q=>q!==n);tgPay(G,G.age?{gold}:{wood:gold,food:gold},1);
  tgEv(G,'opened',{node:n,text:G.age?gold+' gold':gold+' wood and '+gold+' food'})}
function tgGoal(G){return TG_GOALS.find(g=>!G.done.includes(g.id))||null}
function tgGoals(G){const g=tgGoal(G);if(!g||g.at(G)<g.n)return;G.done.push(g.id);tgPay(G,g.give,1);
  if(g.id==='monument')G.won=true;tgEv(G,'goal',{goal:g})}
/* What is kept: town.py's `game`. Whoever is out gathering keeps the job they had. */
function tgSaved(G){
  const j=tgJobs(G),folk={idle:0,food:0,wood:0,stone:0,gold:0};G.units.forEach(u=>{if(u.k==='v')folk[u.job||'idle']++});
  return {age:G.age,day:G.day,clock:Math.round(G.clock*10)/10,seed:G.seed,raids:G.raids,raid_in:Math.max(30,Math.round(G.raid?TG_R.raidEvery:G.raidIn)),
    peace:G.peace,won:G.won,stock:Object.assign({},G.stock),folk,guards:tgGuards(G),done:G.done.slice()};
}
