/* ---------------- /goals, /missions and /projects in Chat ----------------
   The same answers a phone gets (slash.py), drawn here as a card in the chat: what you have, one of them, and the
   buttons that act on it. Each button is another command, so nothing on the card goes stale. A door opens the app
   it belongs to. The card isn't part of the conversation: no agent reads it and it isn't saved.
   Text nodes only, kit parts only. Faces: GUI, phone and SUI. TUI: the same words in `bento chat`. */
var CSLASH={n:0};
var CHAT_SLASH_THINGS=['goals','goal','missions','mission','projects','project'];
/* one line of the answer: **bold** is a heading or a name, the rest is said as it is */
function cslLine(t){
  const p=kEl('p','k-say'+(/^\s{2,}/.test(t)?' in':''));
  t.trim().split(/(\*\*[^*]+\*\*)/).filter(Boolean).forEach(x=>p.append(/^\*\*/.test(x)?kEl('b','',x.slice(2,-2)):document.createTextNode(x)));
  return p;
}
function cslDoor(o){
  if(!o||!o.app)return null;
  const go={goals:()=>o.id?goalOpen(o.id):openApp('goals'),projects:()=>{openApp('projects');if(o.id)projOpen(o.id)},
    missions:()=>o.mission?missionOpen(o.mission):o.id?pursuitOpen(o.id):o.flow?msOpen({kind:'mission',name:o.flow}):openApp('jobs')}[o.app];
  return go?kBtn('Open in '+{goals:'Goals',missions:'Missions',projects:'Projects'}[o.app],go,{kind:'quiet',icon:'external'}):null;
}
async function chatSlashThing(text,into){
  const box=into||kEl('div','k-inchat');
  if(!into&&feed){const hero=feed.querySelector('.chero');if(hero)hero.remove();box.append(kRoot(kCard({},kText('Looking\u2026'))));feed.appendChild(box);if(typeof scrollDown==='function')scrollDown(true)}
  let r;
  try{r=await apiJSON('/api/slash',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text})})}
  catch(e){box.replaceChildren(kRoot(kNote(String(e.message||e),'err')));return}
  if(r.cid&&!r.say){box.remove();return openConv(r.cid)}
  if(r.picture){box.remove();return typeof lookOpen==='function'?lookOpen(r.picture):(r.open&&cslDoor(r.open).click())}
  if(r.say){box.remove();if(r.cid)await openConv(r.cid);input.value=r.say;return send()}
  const again=b=>async()=>{
    if(b.brief){try{await apiJSON('/api/brief/'+encodeURIComponent(b.brief[0])+'/act',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:b.brief[1],choice:b.brief[2]})});toast('\u2713 '+b.label);
        return chatSlashThing(text,box)}catch(e){return toast(String(e.message||e),{kind:'err'})}}
    chatSlashThing(b.cmd,box)};
  // a list: each thing is a row you press, never its name twice
  const bs=(r.buttons||[]).slice(),body=[],ls=r.text.split('\n');let row=null;
  ls.forEach(l=>{
    const m=/^(\d+)\. \*\*([^*]+)\*\*(.*)$/.exec(l),b=m&&bs.find(x=>x.cmd&&x.label.startsWith(m[1]+'. '));
    if(b){bs.splice(bs.indexOf(b),1);row={title:m[2]+(m[3]||''),sub:'',on:again(b)};if(Array.isArray(body[body.length-1]))body[body.length-1].push(row);else body.push([row])}
    else if(row&&/^\s{2,}\S/.test(l))row.sub+=(row.sub?' \u00b7 ':'')+l.trim();
    else if(row&&!l.trim())return;
    else{row=null;body.push(l.trim()?cslLine(l):kEl('div','k-gap'))}
  });
  box.replaceChildren(kRoot(kCard({},...body.map(x=>Array.isArray(x)?kList(x):x),kBar({},...bs.map((b,i)=>kBtn(b.label,again(b),{size:'sm',kind:b.brief&&!i?'primary':''})),cslDoor(r.open)))));
  if(!into&&typeof scrollDown==='function')scrollDown();
}
