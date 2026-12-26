/* ---------------- An ordinary answer on the Stage, made of real things ----------------
   storyroom.py says what is in a scene and where to stand in it; the drawing is assets/stage/story.js in the Stage's
   locked frame. Asked for as "the stage isn't showing the new look on basic chats like show me the best cafés in
   Bangalore". Three ways, one scene: live where there is a graphics card, finished pictures where there isn't, and the
   same thing on a plain card (24l's own drawing) from the first moment until one of them is there.
   The picture's layer is kept through a repaint of the Stage and from scene to scene, so nothing starts again.
   Text nodes only; the frame can only say it is ready and how fast it draws.
   Faces: GUI, phone and SUI. TUI: `bento stage` prints the words. */
var STORY={th:null,pics:null,id:'',shot:'all',by:{},frame:null,key:'',asked:'',slow:false,walk:0};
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
function storyDrop(){clearTimeout(STORY.walk);if(STORY.frame)STORY.frame.remove();Object.assign(STORY,{th:null,pics:null,id:'',shot:'all',frame:null,key:''})}
/* one scene, called by stageNow. False when it isn't drawn this way. */
function storyScene(th,cur,box){
  if(!storyOf(cur))return false;
  if(STORY.th!==th){storyDrop();STORY.th=th;STORY.pics=sEl('div','sy-pics');th.prepend(STORY.pics)}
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
}
function storyGo(shot){
  const cur=STAGE.scenes[STAGE.at];if(!storyOf(cur)||!STORY.th)return;const r=STORY.th.querySelector('.sy-places'),x=r?r.scrollLeft:0;
  STORY.shot=shot;storyWords(null,cur);const q=STORY.th.querySelector('.sy-places');if(q){q.scrollLeft=x;const on=q.querySelector('.on');if(on&&(on.offsetLeft<q.scrollLeft||on.offsetLeft+on.offsetWidth>q.scrollLeft+q.clientWidth))q.scrollLeft=on.offsetLeft-40}
  storyPicture();storyPost();
}
async function storyLoad(id){
  let d;try{d=await apiJSON('/api/stage/room/'+encodeURIComponent(id)+'?shape='+storyShape()+'&night='+storyNight())}catch(e){return}
  if(STORY.id!==id||!STORY.th)return;const had=STORY.by[id];STORY.by[id]=d;storyDress(d);
  // a list of the places says more than a dot on a country, while their streets are being drawn
  const art=STORY.th.querySelector('.stg-art'),cur=STAGE.scenes[STAGE.at];if(d.look==='city'&&art&&!art._list&&!STORY.th.classList.contains('on')){art._list=true;art.textContent='';stageSteps(art,{ordered:false,items:cur.scene.points.map(p=>({title:p.label||'',text:p.note||''}))})}
  if(!had||had.shots.length!==d.shots.length||had.credit!==d.credit||had.cant!==d.cant)storyWords(null,STAGE.scenes[STAGE.at]);storyPicture();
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
    const i=sEl('img','sy-pic');i.alt='';i.src=src;const th=STORY.th;i.onload=()=>{i.classList.add('in');if(STORY.th===th&&STORY.key===src)th.classList.add('on');[...host.children].forEach(x=>{if(x!==i)setTimeout(()=>x.remove(),900)})};host.append(i);return}
  const ask=d.sig+storyShape()+night;
  if(!d.cant&&STORY.asked!==ask){STORY.asked=ask;apiJSON('/api/stage/room/'+encodeURIComponent(STORY.id)+'/draw',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({shape:storyShape(),night})}).catch(()=>{})}
}
function storySlow(){STORY.slow=true;if(STORY.frame){STORY.frame.remove();STORY.frame=null}STORY.key='';if(STORY.th)STORY.th.classList.remove('on');storyLoad(STORY.id)}
addEventListener('message',e=>{                                  // only from the frame it made, and only two things
  const f=STORY.frame;if(!f||e.source!==f.contentWindow)return;const m=e.data||{};
  if(m.ready){f._ok=true;clearTimeout(f._t);if((m.errors||[]).length)return storySlow();f.classList.add('in');if(STORY.th)STORY.th.classList.add('on');[...STORY.pics.children].forEach(x=>{if(x!==f)setTimeout(()=>x.remove(),900)});storyPost()}
  if(typeof m.pace==='number'&&m.pace>120)storySlow();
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
