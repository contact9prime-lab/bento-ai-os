/* ---------------- An ordinary answer on the Stage, made of real things ----------------
   storyroom.py says what is in a scene and where to stand in it; the drawing is assets/stage/story.js in the Stage's
   locked frame. Asked for as "the stage isn't showing the new look on basic chats like show me the best cafés in
   Bangalore". Three ways, one scene: live where there is a graphics card, finished pictures where there isn't, and the
   same thing on a plain card (24l's own drawing) from the first moment until one of them is there.
   The picture's layer is kept through a repaint of the Stage and from scene to scene, so nothing starts again.
   Text nodes only; the frame can only say it is ready and how fast it draws.
   Faces: GUI, phone and SUI. TUI: `bento stage` prints the words. */
var STORY={th:null,pics:null,id:'',shot:'all',by:{},frame:null,key:'',asked:'',slow:false,walk:0,ro:null,shape:'',fitT:0};
var STORY_KINDS=['map','numbers','chart','steps','timeline','table','image'];
var STORY_READ=['steps','timeline','table'];                    // on a phone these stay words to read, in front of their place
function storyRoom(sc){return !!sc&&STORY_KINDS.includes(sc.kind)}
function storyOf(cur){return cur&&cur.id&&storyRoom(cur.scene)?cur:null}
function storyNight(){const h=new Date().getHours();return h>=20||h<6}
/* three shapes of picture, so none is cut to fit: a window beside the chat is nearly square */
function storyShape(){const t=STORY.th,k=t?t.clientWidth/Math.max(1,t.clientHeight):1.6;const sc=(STAGE.scenes[STAGE.at]||{}).scene||{};return k<.8?STORY_READ.includes(sc.kind)?'back':'tall':k<1.48?'mid':'wide'}
function storyLive(){return !STORY.slow&&typeof gbLive==='function'&&gbLive()&&!['tall','back'].includes(storyShape())}
/* the room to paint into again, when the Stage repaints while a picture stands in it */
function storyKeep(body){return STAGE.tab==='now'&&STORY.th&&STORY.th.isConnected&&body.contains(STORY.th)&&storyOf(STAGE.scenes[STAGE.at])?STORY.th:null}
/* the world it stands in decides the colours of everything round the picture. A studio by day is a light room. */
function storyDress(d){const c=STORY.th&&STORY.th.classList;if(!c)return;[...c].filter(x=>/^sy-[wt]/.test(x)||x==='lt').forEach(x=>c.remove(x));if(!d||!d.look)return;c.add('sy-w-'+d.look,'sy-t'+d.tint);c.toggle('lt',d.look==='studio'&&!storyNight())}
function storyDrop(){clearTimeout(STORY.walk);clearTimeout(STORY.fitT);if(STORY.ro)STORY.ro.disconnect();if(STORY.frame)STORY.frame.remove();Object.assign(STORY,{th:null,pics:null,id:'',shot:'all',frame:null,key:'',ro:null,shape:''})}
/* The room changed size: the chat was opened beside it, the window was made wider. A finished picture is fitted again at
   once, and when the room is another SHAPE now the picture for that shape is asked for. Reported with a chart drawn for a
   narrow Stage left on a wide one: blown up to fill it, its top cut off and soft, its labels one word a line. */
function storyRoomChanged(){
  if(!STORY.th||!STORY.th.isConnected)return;
  storyFit();const sh=storyShape();
  if(STORY.shape&&sh!==STORY.shape){STORY.shape=sh;STORY.key='';if(STORY.id)storyLoad(STORY.id);return}
  STORY.shape=sh;const f=STORY.frame;if(f&&f._ok)f.contentWindow.postMessage({pad:storyPad()},'*');      // a live one makes room for the words itself
}
/* A finished picture, placed by its numbers and never by `cover`: it was drawn for one shape of room with its top and bottom
   left clear for the words (storyroom.frame_of). Where filling the room would put what it shows under the words or cut its
   sides, it is shown whole in the space the words leave, over a soft copy of itself. */
function storyFit(){
  const t=STORY.th,host=STORY.pics;if(!t||!host)return;const i=[...host.querySelectorAll('img.sy-pic')].pop();if(!i||!i.naturalWidth)return;
  const f=i._frame||{},W=i.naturalWidth,H=i.naturalHeight,rw=t.clientWidth,rh=t.clientHeight;if(!rw||!rh)return;
  const [pt,,pb]=storyPad(),kt=(f.top||0)/(f.h||1),kb=(f.bottom||0)/(f.h||1),safe=H*(1-kt-kb),free=Math.max(60,rh-pt-pb),cover=Math.max(rw/W,rh/H);
  // filling the room is right only when nothing it shows is lost: its sides stay in, and its middle stays clear of the words
  const whole=W*cover>rw*1.1||safe*cover>free*1.05||rh-H*kb*cover>rh-pb+12&&H*cover-rh<1;
  const s=whole?Math.min(free/safe,rw*.96/W):cover,w=W*s,h=H*s,x=(rw-w)/2,y=whole?pt+(free-safe*s)/2-H*kt*s:Math.min(0,Math.max(rh-h,Math.min(pt-H*kt*s,rh-pb-H*(1-kb)*s)));
  Object.assign(i.style,{inset:'auto',left:x+'px',top:y+'px',width:w+'px',height:h+'px'});i.classList.toggle('whole',whole);
  let soft=host.querySelector('img.sy-soft');
  if(whole){if(!soft){soft=sEl('img','sy-soft');soft.alt='';host.prepend(soft)}if(soft.getAttribute('src')!==i.getAttribute('src'))soft.src=i.getAttribute('src')}else if(soft)soft.remove();
  t.classList.toggle('whole',whole);
}
/* one scene, called by stageNow. False when it isn't drawn this way. */
function storyScene(th,cur,box){
  if(!storyOf(cur))return false;
  if(STORY.th!==th){storyDrop();STORY.th=th;STORY.pics=sEl('div','sy-pics');th.prepend(STORY.pics);
    if(typeof ResizeObserver==='function'){STORY.ro=new ResizeObserver(()=>{clearTimeout(STORY.fitT);STORY.fitT=setTimeout(storyRoomChanged,160)});STORY.ro.observe(th)}}
  STORY.shape=STORY.shape||storyShape();
  if(STORY.id!==cur.id){STORY.id=cur.id;STORY.shot='all';th.classList.toggle('on',false)}
  th.classList.add('room');th.classList.toggle('back',storyShape()==='back');
  const words=sEl('div','sy-words');box.append(words);storyWords(words,cur);
  if(cur.scene.kind==='timeline'&&th.classList.contains('back')){const art=box.querySelector('.stg-art');art.textContent='';stageSteps(art,{ordered:false,items:cur.scene.events.map(e=>({title:[e.when,e.label].filter(Boolean).join(' · '),text:e.note||''}))})}
  storyDress(STORY.by[cur.id]);storyLoad(cur.id);return true;
}
function storyWords(el,cur){
  const sc=cur.scene,d=STORY.by[cur.id],s=d&&d.shots.find(x=>x.shot===STORY.shot)||{shot:'all',title:sc.title,text:sc.caption};
  el=el||STORY.th.querySelector('.sy-words');if(!el)return;el.textContent='';
  const n=STAGE.scenes.length;if(n>1)el.append(sEl('div','sy-eye',(STAGE.at+1)+' of '+n));
  if(d&&!d.cant)el.append(sEl('div','sy-wait','Drawing it…'));
  el.append(sEl('div','stg-title',s.title||STAGE_KIND[sc.kind]));if(s.text)el.append(sEl('p','sy-line',s.text));
  const f=sEl('div','sy-src');if(sc.illustrative)f.append(sEl('span','st-illus','Illustrative, not data'));else if(sc.source)f.append(stageSource(sc.source));
  if(d&&d.credit)f.append(sEl('span','',d.credit));if(f.childElementCount)el.append(f);
  if(d&&d.shots.length>2){const r=sEl('div','sy-places');r.setAttribute('role','tablist');
    d.shots.forEach(x=>{const b=sEl('button',x.shot===STORY.shot?'on':'',x.name);b.type='button';b.setAttribute('role','tab');b.setAttribute('aria-selected',String(x.shot===STORY.shot));b.onclick=()=>{clearTimeout(STORY.walk);STORY.walk=0;storyGo(x.shot)};r.append(b)});el.append(r)}
  if(d&&d.ways)storyWays(el,d);
}
/* The way there, in the person's own map app (stageplace.links): Directions and the place's page on Google Maps. Plain
   links, so nothing about where you are passes through Bento: the map app knows its own start. */
function storyWays(el,d){
  const w=d.ways,i=STORY.shot==='all'?-1:+STORY.shot.slice(1),p=w.places[i],one=w.places.length===1;if(i<0&&!w.all&&!one)return;
  const at=p||(one?w.places[0]:null),go=at?at.go:w.all,modes=Object.entries(w.modes).filter(([k])=>at||k!=='transit');if(!go)return;
  let how='driving';try{how=localStorage.getItem('maps.way')||how}catch(e){}if(!modes.some(m=>m[0]===how))how='driving';
  const r=sEl('div','sy-ways'),link=(cls,ic,t,href,title)=>{const a=sEl('a',cls);a.href=href;a.target='_blank';a.rel='noopener noreferrer';a.title=title;a.append(storyIcon(ic));[].concat(t).forEach((x,i,l)=>a.append(sEl('span',l.length>1?i?'stg-short':'stg-long':'',x)));return a};
  const nm=at?(d.shots.find(x=>x.shot===STORY.shot)||{}).name||'':'',main=link('sy-go','route',at?'Directions':'One trip to all '+w.places.length,go+how,at?'The way to '+nm+' from where you are, in Google Maps':'A route past all '+w.places.length+' places, in Google Maps');
  const sel=document.createElement('select');sel.className='sy-how';sel.setAttribute('aria-label','How you travel');modes.forEach(([k,t])=>{const o=document.createElement('option');o.value=k;o.textContent=t;sel.append(o)});sel.value=how;
  sel.onchange=()=>{main.href=go+sel.value;try{localStorage.setItem('maps.way',sel.value)}catch(e){}};
  const g=sEl('span','sy-gogo');g.append(main,sel);r.append(g);if(at)r.append(link('sy-map','pin',['Open in Google Maps','Maps'],at.map,nm+' on Google Maps: opening hours, photos and reviews'));el.append(r);
}
function storyIcon(n){const s=document.createElementNS('http://www.w3.org/2000/svg','svg');s.setAttribute('viewBox','0 0 24 24');s.setAttribute('class','sy-ic');s.setAttribute('aria-hidden','true');({route:['M6 20a2.4 2.4 0 1 0 0-4.8A2.4 2.4 0 0 0 6 20ZM18 8.8A2.4 2.4 0 1 0 18 4a2.4 2.4 0 0 0 0 4.8Z','M8.4 17.6H16a3 3 0 0 0 0-6H8a3 3 0 0 1 0-6h7.6'],pin:['M12 21s-6.5-6-6.5-11a6.5 6.5 0 0 1 13 0C18.5 15 12 21 12 21Z','M12 12.4a2.4 2.4 0 1 0 0-4.8 2.4 2.4 0 0 0 0 4.8Z']}[n]||[]).forEach(q=>{const e=document.createElementNS('http://www.w3.org/2000/svg','path');e.setAttribute('d',q);s.append(e)});return s}
/* the places of a map one after the other: how many there are, and one step along them. False when there is no step. */
function storyStops(){const cur=STAGE.scenes[STAGE.at],d=cur&&STORY.by[cur.id];return cur&&cur.scene.kind==='map'?d?d.shots.length-1:((cur.scene.points||[]).length+(cur.scene.regions||[]).length):0}
function storyStep(by,ask){const d=STORY.by[STORY.id];if(!d||STAGE.playing||storyStops()<2)return false;const i=d.shots.findIndex(x=>x.shot===STORY.shot)+by;if(i<0||i>=d.shots.length)return false;if(!ask){clearTimeout(STORY.walk);STORY.walk=0;storyGo(d.shots[i].shot)}return true}
function storyGo(shot){
  const cur=STAGE.scenes[STAGE.at];if(!storyOf(cur)||!STORY.th)return;const r=STORY.th.querySelector('.sy-places'),x=r?r.scrollLeft:0;
  STORY.shot=shot;storyWords(null,cur);const q=STORY.th.querySelector('.sy-places');if(q){q.scrollLeft=x;const on=q.querySelector('.on');if(on&&(on.offsetLeft<q.scrollLeft||on.offsetLeft+on.offsetWidth>q.scrollLeft+q.clientWidth))q.scrollLeft=on.offsetLeft-40}
  const n=STAGE.scenes.length,at=STAGE.at,set=(k,off)=>{const b=STORY.th.querySelector(k);if(b)b.disabled=off};set('.stg-prev',at===0&&!storyStep(-1,true));set('.stg-next',at>=n-1&&!storyStep(1,true));
  storyPicture();storyPost();
}
async function storyLoad(id){
  let d;try{d=await apiJSON('/api/stage/room/'+encodeURIComponent(id)+'?shape='+storyShape()+'&night='+storyNight())}catch(e){return}
  if(STORY.id!==id||!STORY.th)return;const had=STORY.by[id];STORY.by[id]=d;storyDress(d);
  // a list of the places says more than a dot on a country, while their streets are being drawn
  const art=STORY.th.querySelector('.stg-art'),cur=STAGE.scenes[STAGE.at];if(d.look==='city'&&art&&!art._list&&!STORY.th.classList.contains('on')){art._list=true;art.textContent='';stageSteps(art,{ordered:false,items:cur.scene.points.map(p=>({title:p.label||'',text:p.note||''}))})}
  if(!had||had.shots.length!==d.shots.length||had.credit!==d.credit||had.cant!==d.cant||JSON.stringify(had.ways)!==JSON.stringify(d.ways)){storyWords(null,STAGE.scenes[STAGE.at]);const q=STORY.th.querySelector('.stg-next');if(q&&storyStep(1,true))q.disabled=false}storyPicture();
}
function storyPad(){                                             // the picture stands clear of what lies over it
  const t=STORY.th,h=t.clientHeight,w=t.querySelector('.sy-words'),hd=t.querySelector('.stg-head'),r=t.getBoundingClientRect().top,k=t.getBoundingClientRect().height/Math.max(1,h)||1;
  return [hd?Math.round((hd.getBoundingClientRect().bottom-r)/k)+8:50,0,w?Math.round(h-(w.getBoundingClientRect().top-r)/k)+6:200,0].map(x=>Math.max(0,Math.min(h*.55,x))).map(Math.round);
}
function storyPicture(){
  const d=STORY.by[STORY.id],host=STORY.pics;if(!d||!host||!d.sig)return;const night=storyNight();
  if(storyLive()){
    const key=d.sig+night;if(STORY.key===key)return;STORY.key=key;
    const old=STORY.frame,f=STORY.frame=document.createElement('iframe');f.className='sy-frame';f.setAttribute('sandbox','allow-scripts');f.referrerPolicy='no-referrer';f.title='The picture';f.tabIndex=-1;
    f.src='/api/stage/room/'+encodeURIComponent(STORY.id)+'/page?night='+night+'&level='+bigLevel()+'&pad='+storyPad().join(',');host.append(f);f._old=old;f._t=setTimeout(()=>{if(!f._ok)storySlow()},30000);return}
  if((d.taken||[]).includes(STORY.shot)){
    const src='/api/stage/room/still/'+d.sig+'/'+storyShape()+'/'+(night?'night':'day')+'/'+STORY.shot;if(STORY.key===src)return;STORY.key=src;
    const i=sEl('img','sy-pic');i.alt='';i._frame=d.frame||null;i.src=src;const th=STORY.th;
    i.onload=()=>{if(STORY.th!==th)return;storyFit();i.classList.add('in');if(STORY.key===src)th.classList.add('on');if(STORY.frame){STORY.frame=null}
      [...host.children].forEach(x=>{if(x!==i&&!x.classList.contains('sy-soft'))setTimeout(()=>{x.remove();storyFit()},900)})};host.append(i);return}
  storyFit();                                                    // the one for this shape isn't taken yet: what is there is at least shown whole
  const ask=d.sig+storyShape()+night;
  if(!d.cant&&STORY.asked!==ask){STORY.asked=ask;apiJSON('/api/stage/room/'+encodeURIComponent(STORY.id)+'/draw',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({shape:storyShape(),night})}).catch(()=>{})}
}
function storySlow(){STORY.slow=true;if(STORY.frame){STORY.frame.remove();STORY.frame=null}STORY.key='';if(STORY.th)STORY.th.classList.remove('on');storyLoad(STORY.id)}
addEventListener('message',e=>{                                  // only from the frame it made, and only what is named here
  const f=STORY.frame;if(!f||e.source!==f.contentWindow)return;const m=e.data||{};
  if(m.ready){f._ok=true;clearTimeout(f._t);if((m.errors||[]).length)return storySlow();f.classList.add('in');if(STORY.th)STORY.th.classList.add('on');[...STORY.pics.children].forEach(x=>{if(x!==f)setTimeout(()=>x.remove(),900)});storyPost()}
  if(typeof m.pace==='number'&&m.pace>120)storySlow();
  // a name in the picture was tapped: go to that place, when it is one of this scene's
  const d=STORY.by[STORY.id],x=typeof m.tap==='string'&&d&&d.shots.find(q=>q.shot!=='all'&&q.name===m.tap);if(x){clearTimeout(STORY.walk);STORY.walk=0;storyGo(STORY.shot===x.shot?'all':x.shot)}
});
function storyPost(){const f=STORY.frame;if(f&&f._ok)f.contentWindow.postMessage({shot:STORY.shot},'*')}
/* a picture was taken: the server says so to every screen of this person */
function storyEvent(ev){const d=STORY.by[STORY.id];if(STORY.th&&STORY.th.isConnected&&d&&(!ev.sig||ev.sig===d.sig))storyLoad(STORY.id)}
/* while the story plays, a map is walked: each place in turn, then on. How long that takes, for stagePlay. */
function storyWalk(cur){
  clearTimeout(STORY.walk);const d=storyOf(cur)&&STORY.by[cur.id],L=d?d.shots.slice(1,8):[];if(!L.length||d.shots.length<3)return 0;
  let i=0;const next=()=>{if(!STAGE.playing||STORY.id!==cur.id)return;storyGo(L[i].shot);if(++i<L.length)STORY.walk=setTimeout(next,4600)};STORY.walk=setTimeout(next,4200);return 4600*L.length;
}
/* the same question drawn by an AI, as a place of its own (big.py): asked for here, never started by itself */
function storyBigBtn(){
  const c=STAGE.cur;if(!c||!c.cid||c.xray||STAGE.scenes.some(s=>s.scene.kind==='big'))return null;
  const b=sEl('button','stg-b','✦');b.append(sEl('span','stg-long',' Make it BIG'),sEl('span','stg-short',' BIG'));b.type='button';b.title='Bento draws a place made for this one question. It takes several minutes and more AI.';
  b.onclick=async()=>{b.disabled=true;try{const d=await apiJSON('/api/stage/big',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({conversation:c.cid,answer_to:c.answer_to})});bigNews(d.big);toast('Bento is drawing it. It takes several minutes, and says when it’s ready.')}catch(e){b.disabled=false;toast('That didn’t work: '+(e.message||e))}};
  return b;
}
