/* What a goal or a mission tells the person on their phone (agentos/goalnews.py), muted from its own page.
   Asked for as "anything to do with the mission goals are also triggered via the channels … and a setting to
   mute that". `tells` comes with the page's own data and is missing when no phone is connected, so there is
   never a button that changes nothing. Everything else about it is Settings, Channels, What Bento tells you.
   GUI and SUI draw this; the phone has /mute; the TUI is `bento channels news`. */
function phoneNewsBtn(t,title,after){
  if(!t)return null;
  const to=t.to.join(' and '),b=kBtn(t.muted?'Muted':'',async()=>{
    b.disabled=true;
    try{
      const r=await fetch('/api/channels/news',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({ref:t.ref,title,tell:t.muted})});
      const d=await r.json().catch(()=>({}));
      if(!r.ok)throw new Error(d.message||'That couldn\u2019t be changed.');
      t.muted=!t.muted;toast(d.said);
    }catch(e){toast(String(e.message||e),{kind:'err'})}
    if(after)after();
  },{icon:t.muted?'bell_off':'bell',kind:'quiet',size:'sm',title:t.muted?'Doesn\u2019t message you on '+to+'. Press to unmute':'Messages you on '+to+'. Press to mute'});
  b.setAttribute('aria-label',(t.muted?'Unmute \u201c':'Mute \u201c')+title+'\u201d on your phone');
  b.dataset.news=t.muted?'muted':'on';
  return b;
}
