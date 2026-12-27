/* ================= The Town's game: what is on the screen while you play =================
   Stores and the age across the top, what to do next on the left, who does what on the right, the
   pieces along the bottom, a small map in the corner. On a phone the last two fold behind a
   button each. Everything is text nodes; the pictures on the pieces are photographs of the pieces
   themselves, taken once with the Town's own renderer. */
var TG_SVG={
  food:['#e5535b','M12 7c-1.5-2-6-2.4-7.4 1.2C3 12.6 6.6 20 9.4 20c1 0 1.6-.6 2.6-.6s1.6.6 2.6.6c2.8 0 6.4-7.4 4.8-11.8C18 4.600 13.500 5 12 7zM12.200 6.500c0-2 .8-3.700 2.800-4.500'],
  wood:['#c08a4e','M3 15.500a3 3 0 1 0 6 0 3 3 0 1 0-6 0M6 12.500h12a3 3 0 0 1 0 6H6M9 9.500a3 3 0 1 1 3-4h6a3 3 0 0 1 0 5'],
  stone:['#a3abb8','M4 18l2-8 5-4 6 2 3 6-2 4zM6 10l5 3 6-5M11 13l-1 5'],
  gold:['#e9b93a','M12 4a8 8 0 1 0 0 16 8 8 0 0 0 0-16zM12 8v8M9.500 10.200C9.500 9 10.600 8.500 12 8.500s2.500.6 2.500 1.700c0 2.600-5 1.200-5 3.700 0 1 1.100 1.700 2.500 1.700s2.500-.6 2.500-1.700'],
  folk:['#cfe0ff','M12 4a3.500 3.500 0 1 0 0 7 3.500 3.500 0 0 0 0-7zM5 20c0-4 3-6.500 7-6.500s7 2.500 7 6.500'],
  idle:['#e7c38a','M12 4a3.500 3.500 0 1 0 0 7 3.500 3.500 0 0 0 0-7zM5 20c0-4 3-6.500 7-6.500s7 2.500 7 6.500'],
  shield:['#8fb8ff','M12 3l7 2.500V11c0 5-3 8-7 10-4-2-7-5-7-10V5.500z']};
var TG_WORD={food:'Food',wood:'Wood',stone:'Stone',gold:'Gold',idle:'Free'};
function tgE(tag,cls,kids,o){const e=document.createElement(tag);if(cls)e.className=cls;(Array.isArray(kids)?kids:kids===undefined||kids===null?[]:[kids]).forEach(k=>{if(k!==null&&k!==undefined&&k!==false)e.append(k)});
  Object.entries(o||{}).forEach(([k,v])=>{if(k.startsWith('on'))e[k]=v;else if(v!==undefined&&v!==false&&v!==null)e.setAttribute(k,v===true?'':v)});return e}
function tgI(k){const [c,d]=TG_SVG[k]||TG_SVG.idle,N='http://www.w3.org/2000/svg',s=document.createElementNS(N,'svg'),p=document.createElementNS(N,'path');
  s.setAttribute('viewBox','0 0 24 24');s.setAttribute('class','tg-i');s.setAttribute('aria-hidden','true');p.setAttribute('d',d);p.setAttribute('stroke',c);p.setAttribute('fill',c+'33');s.append(p);return s}
function tgCostRow(c,G){return tgE('span','tg-cost',Object.keys(c||{}).map(k=>tgE('span','tg-c'+(G&&(G.stock[k]||0)<c[k]?' no':''),[tgI(k),String(c[k])],{title:c[k]+' '+k})))}
/* Put new parts in a panel. The stores change several times a second, and a button replaced between
   press and release loses the press: nothing is redrawn while one is held (tgHold), and whatever had
   the keyboard keeps it. */
function tgFill(el,...kids){
  const a=document.activeElement,i=a&&el.contains(a)?[...el.querySelectorAll('button,select,input')].indexOf(a):-1;
  if(i>=0&&a.tagName==='SELECT')return;            // a picker that is open
  el.replaceChildren(...kids);if(i>=0){const b=el.querySelectorAll('button,select,input')[i];if(b)b.focus({preventScroll:true})}
}
function tgHold(el){
  el.addEventListener('pointerdown',e=>{if(!e.target.closest('.tg-pad,.tg-map'))TGU.held=true},true);
  const free=()=>{if(TGU.held)setTimeout(()=>{TGU.held=false;if(TGU.el)tgHudPaint(true),tgSelPaint()},0)};
  el.addEventListener('pointerup',free,true);el.addEventListener('pointercancel',free,true);el.addEventListener('pointerleave',free);
}
function tgHud(){
  const host=of3HQ()?document.body:OF3.cv.parentElement,ed=TG.mode==='edit',btn=(cls,kids,fn,o)=>tgE('button','tg-b '+cls,kids,Object.assign({type:'button',onclick:e=>{e.stopPropagation();fn(e)}},o||{}));
  const pad=tgE('div','tg-pad',null,{tabindex:0,role:'application','aria-label':ed?'The town. Drag to look around, tap a piece to choose it.':'The town. Drag to look around, tap a tree or a rock to send somebody.'});
  const el=TGU.el=tgE('div','tg'+(of3HQ()?' full':'')+(ed?' edit':''),[pad,tgE('div','tg-over',null,{'aria-hidden':'true'}),
    tgE('div','tg-top',[ed?tgE('div','tg-title',[tgE('b','','Edit the town'),tgE('span','','Everything here is free')]):tgE('div','tg-stores',null,{role:'status','aria-label':'Stores'}),
      ed?tgE('div','tg-edtop',null):tgE('div','tg-age'),
      tgE('div','tg-ctl',[!ed&&btn('ic tg-pause','❚❚',()=>tgPause(),{title:'Pause (space)','aria-label':'Pause'}),!ed&&btn('ic tg-speed','1×',()=>{TG.speed=TG.speed===1?2:TG.speed===2?3:1;tgHudPaint(true)},{title:'How fast time goes','aria-label':'Speed'}),
        btn('ic tg-more','☰',()=>tgMenu(!TGU.menu),{title:'Menu','aria-label':'Menu','aria-expanded':'false'}),btn('pri tg-done','Done',()=>tgLeave(),{title:'Keep the town as it stands and go back'})])]),
    !ed&&tgE('div','tg-left',[tgE('div','tg-goal'),tgE('div','tg-offer',null,{hidden:true})]),
    !ed&&tgE('div','tg-folk',null,{role:'group','aria-label':'Who does what'}),
    tgE('div','tg-say',null,{role:'status','aria-live':'polite'}),tgE('div','tg-why',null,{hidden:true}),
    tgE('div','tg-bottom',[tgE('div','tg-sel',null,{hidden:true}),tgE('div','tg-bar')]),
    tgE('canvas','tg-map',null,{width:168,height:120,'aria-label':'Map of the town',role:'img'}),tgE('div','tg-menu',null,{hidden:true,role:'dialog','aria-label':'Menu'})].filter(Boolean));
  host.appendChild(el);tgInput(pad);TGU.held=false;tgHold(el);
  const map=el.querySelector('.tg-map'),go=e=>{const b=TGU.mapBox;if(!b)return;const r=map.getBoundingClientRect(),sx=(e.clientX-r.left)/r.width,sy=(e.clientY-r.top)/r.height,p=b.at(sx*map.width,sy*map.height);tgLook(p.x,p.z,OF3.view.h)};
  map.onpointerdown=e=>{e.stopPropagation();map.setPointerCapture(e.pointerId);go(e)};map.onpointermove=e=>{if(e.buttons)go(e)};
  setTimeout(()=>{if(TG.on)pad.focus({preventScroll:true})},50);
  setTimeout(tgThumbs,400);
}
function tgHudPaint(force){
  const el=TGU.el,G=TG.G;if(!el||!G||TGU.held)return;
  el.classList.toggle('covered',!!TGU.cover);tgMapPaint();
  el.classList.toggle('people',!!TGU.peopleOpen);el.classList.toggle('build',!!TGU.buildOpen);
  if(TG.mode==='edit'){const n=G.items.length,t=el.querySelector('.tg-edtop');const s=n+' of '+TG_T.max.items+' pieces';if(t.textContent!==s)t.textContent=s;if(force)tgBarPaint();return}
  const j=tgJobs(G),cap=tgCap(G),all=tgFolk(G)+tgGuards(G),n=tgAgeNext(G),g=tgGoal(G),o=G.offer;
  const sig=JSON.stringify([G.stock,j,cap,all,G.queue.length,G.queue[0]?Math.floor(G.queue[0].t/G.queue[0].secs*10):0,n&&n.why,G.age,G.day,Math.floor(G.clock),g&&[g.id,Math.min(g.n,g.at(G))],o&&[o.give,o.get,Math.ceil(o.t/5)],TG.paused,TG.speed,G.items.length,tgHas(G,'barracks'),tgHas(G,'market'),TGU.bar,TGU.peopleOpen,TGU.buildOpen,G.peace,!!TGU.cover,TGU.swap]);
  if(sig===TGU.hud&&!force)return;TGU.hud=sig;
  const chip=(k,v,title)=>tgE('span','tg-chip '+k,[tgI(k),tgE('b','',v)],{title});
  el.querySelector('.tg-stores').replaceChildren(...TG_T.kinds.filter(k=>k!=='gold'||G.age>0||G.stock.gold).map(k=>chip(k,String(G.stock[k]),TG_WORD[k])),chip('folk',all+'/'+cap,'People, and places to live'));
  const age=el.querySelector('.tg-age');
  tgFill(age,tgE('div','tg-agel',[tgE('b','',TG_T.ages[G.age].label),tgE('span','','Day '+G.day+(G.raid?' · raid!':''))]),...(n?[tgE('button','tg-b pri tg-up',[tgE('span','','Become '+tgA(n.label).replace(/ (.)/,(m,c)=>' '+c.toUpperCase())),n.why?tgE('small','',n.why):null],
    {type:'button','aria-disabled':String(!!n.why),title:n.why?'It takes '+n.why:'More land, and more to build',onclick:()=>{const q=tgAgeNext(TG.G);if(q&&q.why){tgSay('To become '+tgA(q.label)+': '+q.why+'.','bad');tgSound('no')}else if(tgAgeUp(TG.G))tgHudPaint(true)}})]:[]));
  const pz=el.querySelector('.tg-pause');pz.textContent=TG.paused?'▶':'❚❚';pz.title=TG.paused?'Carry on (space)':'Pause (space)';pz.setAttribute('aria-label',TG.paused?'Carry on':'Pause');el.querySelector('.tg-speed').textContent=TG.speed+'×';
  el.classList.toggle('paused',!!TG.paused);
  const q=el.querySelector('.tg-goal');
  if(g){const at=Math.min(g.n,g.at(G)||0);q.replaceChildren(tgE('small','','Next'),tgE('b','',g.text+(g.n>1&&g.id!=='town'&&g.id!=='city'?' ('+at+' of '+g.n+')':'')),tgE('span','',g.how),...(Object.keys(g.give).length?[tgE('div','tg-gift',['For that: ',tgCostRow(g.give)])]:[]))}
  else q.replaceChildren(tgE('small','','Everything on the list is done'),tgE('b','',G.won?'Your city stands':'Build as you like'),tgE('span','','Keep building, or press Done and it stays as your Town.'));
  const of=el.querySelector('.tg-offer');of.hidden=!o;
  if(o)tgFill(of,tgE('small','','A trader is here · '+Math.ceil(o.t/5)*5+'s'),tgE('div','tg-deal',['Gives ',tgCostRow({[o.get.k]:o.get.n}),' for ',tgCostRow({[o.give.k]:o.give.n},G)]),tgE('div','tg-row',[tgE('button','tg-b pri','Trade',{type:'button',onclick:()=>{const w=tgTakeOffer(TG.G);if(w){tgSay(w,'bad');tgSound('no')}else tgSound('coin');tgHudPaint(true)}}),tgE('button','tg-b','No thanks',{type:'button',onclick:()=>{TG.G.offer=null;tgHudPaint(true)}})]));
  // who does what
  const row=(k)=>tgE('div','tg-job',[tgI(k),tgE('span','',TG_WORD[k]),tgE('button','tg-b ic','−',{type:'button','aria-label':'One fewer on '+k,disabled:!j[k],onclick:()=>{tgAssign(TG.G,k,-1);tgHudPaint(true)}}),tgE('b','',String(j[k])),tgE('button','tg-b ic','+',{type:'button','aria-label':'One more on '+k,onclick:()=>{if(!tgAssign(TG.G,k,1)){tgSay('Everyone is busy with something nobody else can do.');tgSound('no')}else tgSound('born');tgHudPaint(true)}})]);
  const free=j.idle,wait=G.queue[0],guards=tgGuards(G);
  // redrawn when something IN it changed, not each time a store does
  const fsig=JSON.stringify([j,guards,G.queue.length,wait&&wait.k,wait&&Math.floor(wait.t/wait.secs*10),G.age>0,tgCanPay(G,TG_R.person),tgCanPay(G,TG_R.guard),tgHas(G,'barracks'),tgHas(G,'market'),TGU.swap,force?Math.random():0]);
  if(fsig!==TGU.fsig){TGU.fsig=fsig;tgFill(el.querySelector('.tg-folk'),tgE('div','tg-fh',[tgE('b','','People'),tgE('span',free?'tg-free':'',free?free+' with nothing to do':j.build?j.build+' building':'all at work')]),
    ...TG_T.kinds.filter(k=>k!=='gold'||G.age>0).map(row),
    tgE('button','tg-b wide',[tgE('span','',wait&&wait.k==='v'?'On the way…'+(G.queue.length>1?' ('+G.queue.length+')':''):'New person'),tgCostRow(TG_R.person,G)],{type:'button',style:wait&&wait.k==='v'?'--p:'+Math.round(wait.t/wait.secs*100)+'%':'',onclick:()=>tgAsk('v')}),
    ...(tgHas(G,'barracks')?[tgE('div','tg-job',[tgI('shield'),tgE('span','','Guards'),tgE('b','',String(guards)),tgE('button','tg-b',"Move",{type:'button',disabled:!guards,title:'Choose where they gather',onclick:()=>{tgTool({rally:1});tgSay('Tap where the guards should gather.')}})]),tgE('button','tg-b wide',[tgE('span','','Train a guard'),tgCostRow(TG_R.guard,G)],{type:'button',onclick:()=>tgAsk('g')})]:[]),
    ...(tgHas(G,'market')?[tgSwapBox(G)]:[]))}
  if(force||TGU.barSig!==JSON.stringify([G.age,TGU.bar,TG_T.kinds.map(k=>G.stock[k]>>2),G.items.length]))tgBarPaint();
  if(TGU.sel&&TGU.sel.unit)tgSelPaint();
}
function tgAsk(k){const w=tgTrain(TG.G,k);if(w){tgSay(w,'bad');tgSound('no')}else tgSound('born');tgHudPaint(true)}
function tgSwapBox(G){
  const s=TGU.swap=TGU.swap||{from:'wood',to:'stone'},n=20,pick=(key,l)=>tgE('select','tg-pick',TG_T.kinds.map(k=>tgE('option','',TG_WORD[k],{value:k,selected:s[key]===k})),{'aria-label':l,onchange:e=>{s[key]=e.target.value;e.target.blur();tgHudPaint(true)}});
  return tgE('div','tg-swap',[tgE('small','','Market'),tgE('div','tg-row',[pick('from','Give'),'→',pick('to','Get')]),tgE('button','tg-b wide',n+' '+s.from+' for '+Math.round(n*tgSwapRate(G))+' '+s.to,{type:'button',onclick:()=>{const w=tgSwap(TG.G,s.from,s.to,n);if(w){tgSay(w,'bad');tgSound('no')}else tgSound('coin');tgHudPaint(true)}})]);
}
/* ---------------- the pieces, and Edit's tools ---------------- */
var TG_BRUSH=[['path','Path','Paint a path'],['land','Land','Raise land out of the water'],['water','Water','Dig a pond or a channel'],['clear','Clear','Take away trees, bushes and rocks'],['erase','Remove','Take away pieces and paths']];
function tgBarPaint(){
  const el=TGU.el,G=TG.G;if(!el||!G||TGU.held)return;const bar=el.querySelector('.tg-bar'),ed=TG.mode==='edit',q=TGU.tool;
  TGU.barSig=JSON.stringify([G.age,TGU.bar,TG_T.kinds.map(k=>G.stock[k]>>2),G.items.length]);
  const keep=bar.querySelector('.tg-pieces'),sx=keep?keep.scrollLeft:0,tab=(k,l)=>tgE('button','tg-b tab'+(TGU.bar===k?' on':''),l,{type:'button','aria-pressed':String(TGU.bar===k),onclick:()=>{TGU.bar=k;if(q)tgTool(null);tgBarPaint();const p=el.querySelector('.tg-pieces');if(p)p.scrollLeft=0}});
  const tabs=[...(ed?[tab('tools','Shape')]:[]),...Object.entries(TG_T.cats).map(([k,l])=>tab(k,l))];
  const piece=t=>{const T=TG_T.types[t],why=ed?'':tgMay(G,t),lock=!ed&&T.age>G.age;return tgE('button','tg-b piece'+(q&&q.t===t?' on':'')+(why?' no':'')+(lock?' lock':''),[tgE('span','tg-th',TGU.thumbs[t]?tgE('img','',null,{src:TGU.thumbs[t],alt:''}):null),tgE('b','',T.label),lock?tgE('small','',TG_T.ages[T.age].label):ed?null:tgCostRow(T.cost,G)],
    {type:'button',title:T.blurb+(why?' '+why:''),'aria-label':T.label+'. '+T.blurb+(why?' '+why:''),'data-piece':t,onclick:()=>{if(q&&q.t===t)return tgTool(null);if(why){tgSay(why,'bad');tgSound('no');return}tgTool({t,line:!!T.grid});if(innerWidth<=760)TGU.peopleOpen=false}})};
  const tools=()=>[...TG_BRUSH.map(b=>tgE('button','tg-b piece brush'+(q&&q.brush===b[0]?' on':''),[tgE('span','tg-th g '+b[0]),tgE('b','',b[1])],{type:'button',title:b[2],'aria-label':b[2],'data-tool':b[0],onclick:()=>{if(q&&q.brush===b[0])return tgTool(null);tgTool({brush:b[0],r:TGU.size||(b[0]==='path'?.35:.7)})}})),
    tgE('div','tg-size',[tgE('small','','Size'),tgE('input','',null,{type:'range',min:'0.25',max:'1.6',step:'0.05',value:String(q&&q.r||TGU.size||.7),'aria-label':'Brush size',oninput:e=>{TGU.size=+e.target.value;if(TGU.tool&&TGU.tool.brush)TGU.tool.r=TGU.size}})]),
    tgE('div','tg-setting',[tgE('small','','Place'),tgE('select','tg-pick',Object.entries(OFFICE.view.settings||{}).map(([k])=>tgE('option','',(ISL_SETS[k]||{}).label||k,{value:k,selected:ISL.set===k})),{'aria-label':'Where the town stands',onchange:e=>tgSetting(e.target.value)})])];
  const list=TGU.bar==='tools'?tools():Object.keys(TG_T.types).filter(t=>TG_T.types[t].cat===TGU.bar&&(ed||t!=='hall')).map(piece);
  const head=tgE('div','tg-tabs',[...(ed?[]:[tgE('button','tg-b fold',TGU.buildOpen?'Build ▾':'Build ▴',{type:'button','aria-expanded':String(!!TGU.buildOpen),onclick:()=>{TGU.buildOpen=!TGU.buildOpen;if(TGU.buildOpen)TGU.peopleOpen=false;tgHudPaint(true)}}),
      tgE('button','tg-b fold',TGU.peopleOpen?'People ▾':'People ▴',{type:'button','aria-expanded':String(!!TGU.peopleOpen),onclick:()=>{TGU.peopleOpen=!TGU.peopleOpen;if(TGU.peopleOpen)TGU.buildOpen=false;tgHudPaint(true)}})]),...tabs,
    ...(ed?[tgE('button','tg-b',['↶ Undo'],{type:'button',disabled:!TGU.undo.length,title:'Undo (Ctrl+Z)',onclick:()=>tgBack()}),tgE('button','tg-b',['↷'],{type:'button',disabled:!TGU.redo.length,title:'Do it again','aria-label':'Redo',onclick:()=>tgBack(true)})]:[]),
    ...(q&&q.t&&!tgType(q.t).grid?[tgE('button','tg-b',['⟳ Turn'],{type:'button',title:'Turn it (R)',onclick:()=>tgTurn()})]:[]),...(q?[tgE('button','tg-b','✕ Put away',{type:'button',title:'Put it away (Esc)',onclick:()=>tgTool(null)})]:[])]);
  tgFill(bar,head,tgE('div','tg-pieces',list,{role:'group','aria-label':'What to build'}));bar.querySelector('.tg-pieces').scrollLeft=sx;
}
async function tgSetting(s){
  const isl=Object.assign({},OFFICE.view.office.island,{setting:s});TG.town=Object.assign({},TG.town,tgPack());
  try{const r=await fetch('/api/office',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({island:isl})}),d=await r.json();if(!r.ok)throw Error(d.error||r.status);
    OFFICE.view.office.island=isl;TG.seen=null;tgRebuild(true);tgCamera(500);tgHudPaint(true)}catch(e){toast('Could not move the town: '+(e.message||e),{kind:'err'})}
}
/* What is chosen, and what can be done with it. */
function tgSelPaint(){
  const box=TGU.el&&TGU.el.querySelector('.tg-sel');if(!box||TGU.held)return;const s=TGU.sel,G=TG.G,ed=TG.mode==='edit';
  if(!s||TGU.tool){box.hidden=true;box.replaceChildren();return}
  const b=(t,fn,o)=>tgE('button','tg-b',t,Object.assign({type:'button',onclick:fn},o||{})),x=b('✕',()=>tgSelect(null),{'aria-label':'Close',class:'tg-b ic x'});let kids=[];
  if(s.item){const i=s.item,T=tgType(i.t),done=tgDone(i),on=G.units.filter(u=>u.node===i.id||u.site===i.id).length;
    kids=[tgE('div','tg-sh',[tgE('b','',T.label),x]),tgE('span','',T.blurb),...(ed?[]:[tgE('small','',done?(i.hp<T.hp?'Damaged. ':'')+(T.feeds?on+' of 2 people on it':''):'Being built: '+Math.round((i.p||0)*100)+'%, '+on+(on===1?' person':' people')+' on it')]),
      tgE('div','tg-row',[ed&&tgE('small','','Drag it to move it.'),!T.grid&&b('⟳ Turn',()=>tgTurn(),{title:'Turn it (R)'}),ed&&!T.one&&b('⧉ Another',()=>tgTool({t:i.t,line:!!T.grid,turn:i.r,turned:true})),
        !ed&&T.feeds&&done&&b('Send somebody',()=>{tgSend(G,i);tgSelPaint()}),!ed&&i.t==='barracks'&&done&&b('Train a guard',()=>tgAsk('g')),!ed&&done&&i.hp<T.hp&&b('Repair',()=>tgMend(i)),(ed||i.t!=='hall')&&b(ed?'Remove':'Take down',()=>tgRemoveSel(),{title:ed?'Remove it (Delete)':'Half of what it cost comes back'})])]}
  else if(s.unit){const u=s.unit,w=u.k==='g'?'Guard':'Townsperson',st=u.k==='g'?'Keeps watch':u.site?'Building':u.st==='flee'?'Running for the hall':u.job?({food:'Gathering food',wood:'Cutting wood',stone:'Digging stone',gold:'Digging gold'}[u.job]):'Nothing to do';
    kids=[tgE('div','tg-sh',[tgE('b','',w),x]),tgE('span','',st+(u.n>=1?' · carrying '+Math.floor(u.n)+' '+u.ck:'')),...(u.k==='v'?[tgE('small','','Tap a tree, a rock, a farm or a building site to send them there.')]:[])]}
  else if(s.room){const r=s.room,isl=OFFICE.view.office.island||{},n=r.kind==='dept'?officeHouses(isl,r):null;
    kids=[tgE('div','tg-sh',[tgE('b','',r.name),x]),tgE('span','','Drag it to move the whole district. Its people come along.'),...(n===null?[]:[tgE('div','tg-row',[tgE('span','','Houses'),b('−',()=>tgHouses(r,n-1),{'aria-label':'One house fewer',disabled:n<=0}),tgE('b','',String(n)),b('+',()=>tgHouses(r,n+1),{'aria-label':'One house more',disabled:n>=(OFFICE.view.max_houses||12)})])]),
      ...(Object.keys(TG.town.rooms||{}).length?[tgE('div','tg-row',[b('Back to the ring',()=>{tgMark();TG.town.rooms={};TG.dirty=true;tgSelect(null);tgRebuild(true)},{title:'Put every district back round the plaza'})])]:[])]}
  box.hidden=false;tgFill(box,...kids);
}
function tgMend(i){const T=tgType(i.t),c={wood:Math.ceil((1-i.hp/T.hp)*15)},w=tgNeedWords(TG.G,c);if(w){tgSay('You need '+w+'.','bad');return}tgPay(TG.G,c,-1);i.hp=T.hp;tgItemDraw(i,true);tgSound('built');tgSelPaint()}
async function tgHouses(r,n){const isl=JSON.parse(JSON.stringify(OFFICE.view.office.island||{}));isl.houses=isl.houses||{};isl.houses[r.name]=n;
  try{const q=await fetch('/api/office',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({island:isl})});if(!q.ok)throw Error(q.status);OFFICE.view.office.island=isl;tgRebuild(true);const w=OFFICE.L.rooms.find(z=>z.name===r.name&&z.kind===r.kind);if(w)tgSelect({room:w})}catch(e){toast('Could not change the houses: '+(e.message||e),{kind:'err'})}}
/* ---------------- the menu ---------------- */
function tgMenu(open){
  const m=TGU.el&&TGU.el.querySelector('.tg-menu');if(!m)return;TGU.menu=open;m.hidden=!open;TGU.el.querySelector('.tg-more').setAttribute('aria-expanded',String(!!open));if(!open)return;
  const G=TG.G,ed=TG.mode==='edit',b=(t,fn,sub)=>tgE('button','tg-b wide',[tgE('span','',t),sub?tgE('small','',sub):null],{type:'button',onclick:()=>{fn();if(TGU.el)tgMenu(false)}});
  m.replaceChildren(tgE('b','',ed?'Edit the town':'The game'),
    b(ed?'Play this town':'Edit this town freely',async()=>{const to=ed?'play':'edit';await tgLeave();setTimeout(()=>tgEnter(to),60)},ed?'Gather and grow from what stands':'Move and place anything, no cost'),
    ...(ed?[]:[b(G.peace?'Raids are off':'Raids are on',()=>{G.peace=!G.peace;if(G.peace&&G.raid)G.raid.leave=1;tgHudPaint(true)},G.peace?'Tap to let raiders come':'Tap for a peaceful town')]),
    b(tgMuted()?'Sound is off':'Sound is on',()=>{const on=tgMuted();try{localStorage.setItem('town.sound',on?'1':'0')}catch(e){}if(on)tgSound('good')}),
    b('Put it back',async()=>{if(await osConfirm('Put the town back as it was?','Everything since you pressed '+(ed?'Edit':'Play')+' goes.',{confirmText:'Put it back',danger:true}))tgLeave(false)},'As it was before you started'),
    b('Done',()=>tgLeave(),'Keep it. This is the Town from now on'),
    tgE('div','tg-keys',matchMedia('(pointer:coarse)').matches?'Drag to look around, pinch to zoom.':ed?'Drag to look around, scroll to zoom. R turns a piece, Delete removes it, Ctrl+Z undoes.':'Drag to look around, scroll to zoom. Space pauses, R turns a piece, Esc puts it away.'));
  const f=m.querySelector('button');if(f)f.focus();
}
function tgSay(t,kind,ms){const s=TGU.el&&TGU.el.querySelector('.tg-say');if(!s)return;s.className='tg-say on'+(kind?' '+kind:'');s.textContent=t;clearTimeout(TGU.sayT);TGU.sayT=setTimeout(()=>s.classList.remove('on'),ms||Math.max(2800,t.length*65))}
function tgWhyPaint(w){const e=TGU.el&&TGU.el.querySelector('.tg-why');if(!e)return;e.hidden=!w;if(w&&e.textContent!==w)e.textContent=w;if(w&&TGU.at){const b=TGU.el.getBoundingClientRect();e.style.transform='translate('+Math.round(Math.min(b.width-190,TGU.at.x-b.left+16))+'px,'+Math.round(TGU.at.y-b.top+18)+'px)'}}
/* ---------------- a picture of every piece, taken once ---------------- */
function tgThumbs(){
  if(!TG.on||!OF3.r)return;const T=OF3.T,todo=Object.keys(TG_T.types).filter(t=>!TGU.thumbs[t+'@'+tgPicKey()]);
  if(!todo.length){Object.keys(TG_T.types).forEach(t=>TGU.thumbs[t]=TGU.thumbs[t+'@'+tgPicKey()]);return tgBarPaint()}
  const N=112,rt=new T.WebGLRenderTarget(N,N,{samples:OF3.hq?4:0}),sc=new T.Scene(),cam=new T.OrthographicCamera(-1,1,1,-1,.1,50),px=new Uint8Array(N*N*4),cv=document.createElement('canvas');cv.width=cv.height=N;const cx=cv.getContext('2d');
  sc.add(new T.HemisphereLight(0xffffff,0x9a8f7a,2.1));const sun=new T.DirectionalLight(0xfff2d6,2.6);sun.position.set(-1.5,4,2.5);sc.add(sun);
  const b=of3Basis(undefined,true),was=OF3.r.shadowMap.enabled,bg=OF3.r.getClearAlpha();
  todo.slice(0,6).forEach(t=>{
    const D=tgType(t),g=tgItemMesh({t,x:0,z:0,r:0,v:1,age:Math.max(D.age,tgAge())});g.position.set(0,0,0);g.rotation.y=.35;sc.add(g);const h=Math.max(tgTall(t)*.62+.05,Math.hypot(D.w,D.d)*.46+.06);
    cam.left=cam.bottom=-h;cam.right=cam.top=h;cam.position.copy(b.d).multiplyScalar(20);cam.position.y+=tgTall(t)*.42;cam.lookAt(0,tgTall(t)*.42,0);cam.updateProjectionMatrix();
    OF3.r.shadowMap.enabled=false;OF3.r.setRenderTarget(rt);OF3.r.setClearColor(0,0);OF3.r.clear();OF3.r.render(sc,cam);OF3.r.readRenderTargetPixels(rt,0,0,N,N,px);OF3.r.setRenderTarget(null);
    const im=cx.createImageData(N,N),gam=v=>Math.round(255*Math.pow(Math.min(1,v/255),1/2.2));for(let y=0;y<N;y++)for(let x=0;x<N;x++){const s=((N-1-y)*N+x)*4,d=(y*N+x)*4,a=px[s+3];im.data[d]=gam(px[s]);im.data[d+1]=gam(px[s+1]);im.data[d+2]=gam(px[s+2]);im.data[d+3]=a}
    cx.putImageData(im,0,0);TGU.thumbs[t]=TGU.thumbs[t+'@'+tgPicKey()]=cv.toDataURL();sc.remove(g);g.traverse(o=>{if(o.geometry)o.geometry.dispose()})});
  OF3.r.shadowMap.enabled=was;OF3.r.setClearColor(0,bg);rt.dispose();tgBarPaint();setTimeout(tgThumbs,40);
}
function tgPicKey(){return ISL.set+JSON.stringify(((OFFICE.view.office||{}).island||{}).look||0)+tgAge()}
/* ---------------- the small map ---------------- */
function tgMapPaint(){
  const cv=TGU.el.querySelector('.tg-map'),w=TG.wild,G=TG.G;if(!cv||!w||!cv.offsetParent&&!of3HQ())return;const x=cv.getContext('2d'),W=cv.width,H=cv.height;
  const far=w.q0+w.b*2+1,k=Math.min(W/(Math.max(w.a,9)*2+4),H/((far+7)*.62)),b={of:(wx,wz)=>({x:W/2+(wx*TG_RT[0]+wz*TG_RT[1])*k,y:7*.62*k+(wx*TG_F[0]+wz*TG_F[1])*.62*k}),at:(sx,sy)=>{const p=(sx-W/2)/k,q=(sy-7*.62*k)/(.62*k);return {x:p*TG_RT[0]+q*TG_F[0],z:p*TG_RT[1]+q*TG_F[1]}}};TGU.mapBox=b;
  if(TGU.mapVer!==TG.ver||!TGU.mapBg){TGU.mapVer=TG.ver;const c=TGU.mapBg=document.createElement('canvas');c.width=W;c.height=H;const g=c.getContext('2d'),im=g.createImageData(W,H),S=islSet(),hex=h=>[1,3,5].map(i=>parseInt(h.slice(i,i+2),16)),land=hex(S.grass[0]),sea=hex(S.deep);
    for(let j=0;j<H;j++)for(let i=0;i<W;i++){const p=b.at(i,j),d=TG.W.dist(p.x,p.z),q=(j*W+i)*4,c2=d<0?land:sea;im.data[q]=c2[0];im.data[q+1]=c2[1];im.data[q+2]=c2[2];im.data[q+3]=255}g.putImageData(im,0,0);
    g.fillStyle='rgba(245,239,226,.9)';OFFICE.L.rooms.forEach(r=>{const p=b.of(r.cx/OF3_U,r.cy/OF3_U);g.fillRect(p.x-1.5*k,p.y-k*.9,3*k,1.8*k)})}
  x.drawImage(TGU.mapBg,0,0);const dot=(o,c,r)=>{const p=b.of(o.x,o.z);x.fillStyle=c;x.fillRect(p.x-r,p.y-r,r*2,r*2)};
  G.nodes.forEach(n=>dot(n,{wood:'#2f6b3a',stone:'#8b93a1',gold:'#f0c43a',food:'#c93a4b',chest:'#ffffff'}[n.k],n.k==='chest'?2.5:1));G.items.forEach(i=>dot(i,'#fff7e6',Math.max(1,tgType(i.t).w*k*.5)));
  G.units.forEach(u=>dot(u,u.k==='r'?'#ff3b3b':u.k==='g'?'#6ea0ff':'#1d2333',u.k==='r'?2:1.2));
  if(TGU.mark&&performance.now()<TGU.mark.until){const p=b.of(TGU.mark.x,TGU.mark.z);x.strokeStyle='#ff3b3b';x.lineWidth=2;x.beginPath();x.arc(p.x,p.y,5+3*Math.abs(Math.sin(performance.now()/260)),0,6.3);x.stroke()}
  const v=OF3.view;if(v){const p=b.of(v.x,v.z),h=v.h*k,wd=h*OF3.cw/Math.max(1,OF3.ch);x.strokeStyle='#ffffff';x.lineWidth=1.5;if(!OF3.yaw)x.strokeRect(p.x-wd,p.y-h,wd*2,h*2);
    else{const c=Math.cos(OF3.yaw),s=Math.sin(OF3.yaw);x.beginPath();[[-wd,-h],[wd,-h],[wd,h],[-wd,h]].forEach(([a,q])=>x.lineTo(p.x+a*c-q*s,p.y+a*s+q*c));x.closePath();x.stroke()}}
}
