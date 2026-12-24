(o)=>{ // plays with the page's own rules and events; o={min, age, stop}
  const G=TG.G,W=()=>TG.W;let think=0;const T0=G.t,rnd=(i)=>i;
  const place=t=>{if(tgMay(G,t))return false;const h=tgHall(G);for(let i=0;i<260;i++){const a=i*2.4+(G.items.length%5),d=1.5+i*.035,x=h.x+Math.cos(a)*d,z=h.z+Math.sin(a)*d,r=[0,Math.PI/2,.4,-.5][i%4]+Math.PI/4;if(!tgFits(G,W(),t,x,z,r)){tgPlace(G,W(),t,x,z,r);return true}}return false};
  G.peace=!!o.peace;let ages=[];
  while(G.t-T0<o.min*60){
    tgTick(G,W(),TG_STEP);if(G.ev.some(e=>e.k==='age'))ages.push(+(G.t/60).toFixed(1));tgEvents();
    if(o.until&&eval(o.until))break;
    if((think+=TG_STEP)<1)continue;think=0;
    if(G.offer&&G.stock[G.offer.give.k]>G.offer.give.n*2)tgTakeOffer(G);
    G.nodes.filter(n=>n.k==='chest').forEach(n=>tgOpenChest(G,n));
    const j=tgJobs(G),want=['food','wood','food','wood','stone','food','wood','gold','stone','food'],n=tgFolk(G);
    if(j.idle){const tally={};for(let i=0;i<n;i++){const k=want[i%10];if(k==='gold'&&!G.age)continue;tally[k]=(tally[k]||0)+1}
      const k=TG_T.kinds.slice().sort((a,b)=>((j[a]||0)-(tally[a]||0))-((j[b]||0)-(tally[b]||0)))[0];tgAssign(G,k,1)}
    const cap=tgCap(G),all=n+tgGuards(G)+G.queue.length,site=G.items.some(i=>!tgDone(i)),need=TG_T.ages[Math.min(3,G.age+1)].homes;
    if(!site){if(tgHas(G,'house')<need&&all>=cap-3&&place('house'))continue;
      const extra=o.extra||[];let did=false;
      for(const [t,c] of [['farm',2+G.age*2],['well',1],['tower',G.age?G.age+1:0],['market',G.age?1:0],['mill',G.age>1?1:0],['school',G.age>1?1:0],['barracks',G.age>0?1:0],['inn',G.age>1?1:0],['smithy',G.age>1?1:0],['fountain',G.age>1?1:0],['statue',G.age>2?1:0],['monument',G.age>2?1:0]])if(TG_T.types[t]&&tgHas(G,t)<c&&place(t)){did=true;break}
      if(did)continue;if(tgHas(G,'house')<need&&place('house'))continue}
    if(n<10+G.age*7)tgTrain(G,'v');tgAgeUp(G);
  }
  tgHudPaint(true);return {t:+(G.t/60).toFixed(1),age:G.age,ages,items:G.items.map(i=>i.t).join(' '),stock:G.stock,people:tgFolk(G),raids:G.raids,won:G.won}
}
