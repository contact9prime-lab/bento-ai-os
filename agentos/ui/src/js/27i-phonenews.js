/* What a goal or a mission tells the person on their phone (agentos/goalnews.py), set from its own page.
   Asked for as "anything to do with the mission goals are also triggered via the channels … and a setting to
   mute that", then "for different goals we should be able to assign different groups on the channels to avoid
   flooding the place". The bell says where it talks and opens the two choices: whether it messages you, and in
   which chat on each phone channel. `tells` comes with the page's own data and is missing when no phone is
   connected, so there is never a button that changes nothing. Everything else about it is Settings, Channels,
   What Bento tells you. GUI and SUI draw this; the phone has /mute and /here; the TUI is `bento channels news`. */
var PHONE_NEWS_WHERE={telegram:'Telegram',whatsapp:'WhatsApp'};
async function phoneNewsPut(patch){
  const r=await fetch('/api/channels/news',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(patch)});
  const d=await r.json().catch(()=>({}));
  if(!r.ok)throw new Error(d.message||'That couldn\u2019t be changed.');
  return d;
}
function phoneNewsBtn(t,title,after){
  if(!t)return null;
  const to=t.to.join(' and '),own=Object.values(t.places||{}),away=own.map(p=>p.name).filter(Boolean).join(', ');
  const b=kBtn(t.muted?'Muted':away,()=>phoneNewsSheet(t,title,after),{icon:t.muted?'bell_off':'bell',kind:'quiet',size:'sm',
    title:t.muted?'Doesn\u2019t message you on '+to+'. Press to change':away?'Tells its news in '+away+'. Press to change':'Messages you on '+to+'. Press to mute it or give it a chat of its own'});
  b.setAttribute('aria-label',(t.muted?'Muted: ':'Where it tells you: ')+'\u201c'+title+'\u201d on your phone');
  b.dataset.news=t.muted?'muted':away?'placed':'on';
  return b;
}
/* Whether it messages you, and in which chat on each channel. A chat is one of your own: a group your bot answers,
   or a person you let in. The list is read when the sheet opens, and the server looks the chat up again. */
async function phoneNewsSheet(t,title,after){
  let d=null;
  try{d=await apiJSON('/api/channels/news')}catch(e){toast(String(e.message||e),{kind:'err'});return}
  const chats=d.chats||[],done=()=>{if(after)after()};
  const mute=kCheck('Message me about this',!t.muted,async on=>{
    try{const r=await phoneNewsPut({ref:t.ref,title,tell:on});t.muted=!on;toast(r.said);done()}catch(e){toast(String(e.message||e),{kind:'err'})}});
  mute.dataset.news='tell';
  const rows=(t.channels||[]).map(ch=>{
    const mine=chats.filter(c=>c.channel===ch&&c.kind!=='you'),p=(t.places||{})[ch],from=p&&!p.own;
    const opts=[{value:'',label:'Your own '+PHONE_NEWS_WHERE[ch]+' chat'+(from?' (it follows its goal: '+p.name+')':'')},
      ...mine.map(c=>({value:c.chat,label:c.name+(c.kind==='group'?' (group)':'')+(c.ready?'':' \u00b7 can\u2019t be written to now')}))];
    const sel=kSelect(opts,p&&p.own?p.chat:'',async chat=>{
      sel.disabled=true;
      try{
        const r=await phoneNewsPut({ref:t.ref,title,channel:ch,chat});
        t.places={...(t.places||{})};
        if(chat)t.places[ch]={chat,name:(mine.find(c=>c.chat===chat)||{}).name||'',own:true};else delete t.places[ch];
        toast(r.said);done();
      }catch(e){toast(String(e.message||e),{kind:'err'});sel.value=p&&p.own?p.chat:''}
      sel.disabled=false;
    });
    sel.dataset.news=ch;sel.setAttribute('aria-label','Where it tells you on '+PHONE_NEWS_WHERE[ch]);
    return kField('On '+PHONE_NEWS_WHERE[ch],sel,mine.length?'':'No other chat yet. Add your bot to a group and allow it under Settings, Channels.');
  });
  const none=!chats.some(c=>c.kind!=='you');
  let sh=null;
  sh=kSheet({title:'Where \u201c'+title+'\u201d tells you',sub:'A goal can have a chat of its own, so your goals don\u2019t all talk in one place.',
    actions:[none?kBtn('Open Channels',()=>{sh.close();if(typeof placeSettings==='function')placeSettings('channels')()},{kind:'quiet'}):null].filter(Boolean)},
    mute,...rows,kText('Everyone in that chat reads it. Only you can answer.'));
}
