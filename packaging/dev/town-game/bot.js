/* A town played by a simple bot, with no page: what the balance numbers in 24tc really give.
     node packaging/dev/town-game/bot.js [seed] [peace]
   Prints when each age came and what was standing. tests/test_town_game.py runs it too. */
const fs=require('fs'),vm=require('vm'),path=require('path'),cp=require('child_process');
const ROOT=path.resolve(__dirname,'../../..');
const table=JSON.parse(cp.execFileSync(process.env.BENTO_PY||'python3',['-c','import json,agentos.town as t;print(json.dumps(t.table()))'],{cwd:ROOT}));
const c={console,Math,Object,Float32Array,Int32Array,Uint8Array,Infinity};vm.createContext(c);
vm.runInContext(fs.readFileSync(path.join(ROOT,'agentos/ui/src/js/24tc-towngame.js'),'utf8'),c);
c.TG_T=table;
function world(seed){
  let q=seed;const r=()=>{q=(q*16807)%2147483647;return (q-1)/2147483646};
  const W={A:6,B:4.4,box:{x0:-13,x1:13,z0:-9,z1:9},base:null,nodes:[],
    dist:(x,z)=>Math.max(Math.abs(x)-W.A,Math.abs(z)-W.B),blocked:()=>false,
    edge:i=>({x:(i%2?1:-1)*(W.A-.3),z:((i*7)%9-4)/4*W.B*.8}),spot:rr=>({x:(rr()-.5)*W.A,z:(rr()-.5)*W.B})};
  const cand=[];const put=(k,n,amt)=>{for(let i=0;i<n;i++)cand.push({k,n:amt,x:(r()-.5)*20,z:(r()-.5)*13,id:k+i})};
  put('wood',110,30);put('stone',14,130);put('gold',9,130);put('food',9,110);
  W.fill=G=>cand.forEach(n=>{if(!n.in&&W.dist(n.x,n.z)<-.3&&Math.hypot(n.x,n.z)>1.6){n.in=1;G.nodes.push(n)}});
  return W}
function play(seed,opt){
  opt=opt||{};const W=world(seed),G=c.tgStart({seed},[{t:'hall',x:0,z:0}]);G.peace=!!opt.peace;c.tgPeople(G,{idle:4});W.fill(G);
  const log=[],ev={};let think=0,spots=0;
  const place=t=>{if(c.tgMay(G,t))return false;for(let i=0;i<120;i++){const a=i*2.4,d=1.7+i*.05,x=Math.cos(a)*d,z=Math.sin(a)*d;if(!c.tgFits(G,W,t,x,z,0)){c.tgPlace(G,W,t,x,z,0);return true}}return false};
  const max=(opt.minutes||40)*60;let min=0;
  while(G.t<max){
    c.tgTick(G,W,.1);G.ev.forEach(e=>{ev[e.k]=(ev[e.k]||0)+1;if(e.k==='age'){log.push([table.ages[e.age].label,+(G.t/60).toFixed(1)]);W.A=6+e.age*1.2;W.B=4.4+e.age*.6;W.base=null;G.ver++;W.fill(G)}});G.ev.length=0;
    for(const u of G.units){if(!(u.x>W.box.x0&&u.x<W.box.x1&&u.z>W.box.z0&&u.z<W.box.z1)||u.x!==u.x)throw Error('somebody left the world')}
    for(const k in G.stock)if(!(G.stock[k]>=0))throw Error('a store went below nothing: '+k);
    if((think+=.1)<1)continue;think=0;
    if(G.offer&&G.stock[G.offer.give.k]>G.offer.give.n*2)c.tgTakeOffer(G);
    G.nodes.filter(n=>n.k==='chest').forEach(n=>c.tgOpenChest(G,n));
    const j=c.tgJobs(G),want=['food','wood','food','wood','stone','food','wood','gold','stone','food'],n=c.tgFolk(G);
    if(j.idle){const tally={};for(let i=0;i<n;i++){const k=want[i%want.length];if(k==='gold'&&!G.age)continue;tally[k]=(tally[k]||0)+1}
      const k=c.TG_T.kinds.slice().sort((a,b)=>((j[a]||0)-(tally[a]||0))-((j[b]||0)-(tally[b]||0)))[0];c.tgAssign(G,k,1)}
    const cap=c.tgCap(G),all=n+c.tgGuards(G)+G.queue.length,site=G.items.some(i=>!c.tgDone(i));
    if(!site){
      if(c.tgHas(G,'house')<table.ages[Math.min(3,G.age+1)].homes&&all>=cap-3){if(place('house'))continue}
      if(c.tgHas(G,'farm')<2+G.age*2&&place('farm'))continue;
      if(G.age>=1&&c.tgHas(G,'tower')<G.age+1&&place('tower'))continue;
      if(G.age>=1&&!c.tgHas(G,'market')&&place('market'))continue;
      if(G.age>=2&&!c.tgHas(G,'school')&&place('school'))continue;
      if(G.age>=3&&place('monument'))continue;
      if(c.tgHas(G,'house')<table.ages[Math.min(3,G.age+1)].homes&&place('house'))continue}
    if(n<10+G.age*7)c.tgTrain(G,'v');
    c.tgAgeUp(G);
    if(G.won&&!min){min=+(G.t/60).toFixed(1);if(opt.stop!==false)break}
  }
  return {seed,ages:log,won:min,people:c.tgFolk(G),raids:G.raids,ev,items:G.items.length,stock:G.stock,saved:c.tgSaved(G),done:G.done.length,minutes:+(G.t/60).toFixed(1)};
}
module.exports={c,world,play,table};
if(require.main===module){const s=+process.argv[2]||0;(s?[s]:[11,222,3333,44444]).forEach(q=>{const t0=Date.now(),o=play(q,{peace:process.argv[3]==='peace'});console.log(JSON.stringify({...o,ms:Date.now()-t0}))})}
