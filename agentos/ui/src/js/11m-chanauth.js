/* ================= Settings → Channels → Authorization =================
   Every person and group that reached Telegram or WhatsApp, in one list, waiting first,
   with Allow and Block on each. Asked for as "we need a separate section of Authorization
   for all the channels, so it's easier": requests were spread over the Telegram app's two
   tables and the WhatsApp card, and a group that wrote in sat where nobody looked.
   The list is chanauth.rows on the server, the same one `bento channels who` prints, and
   a decision goes through each bridge's own door, so the person is told they are in.
   Every name is somebody else's words: each cell goes through esc().
   GUI and SUI draw this; the TUI is `bento channels who`, the phones `/allow` and `/block`. */
var CHAN_AUTH={filter:'waiting'};
var CHAN_AUTH_H=['Who','Where','Status','Decided','Messages','Last wrote',''];
async function chanAuthPaint(){
  const box=document.getElementById('chan-auth');if(!box)return;
  let d=null;
  try{d=await apiJSON('/api/channels/authorization')}catch(e){box.innerHTML=`<p class="mut">${esc(String(e.message||e))}</p>`;return}
  const s=d.summary||{},items=d.items||[];
  const f=CHAN_AUTH.filter==='waiting'&&!s.waiting?'all':CHAN_AUTH.filter;
  const shown=f==='all'?items:items.filter(r=>r.state===f);
  const seg=[['waiting','Waiting',s.waiting||0],['allowed','Let in',s.allowed||0],['blocked','Blocked',s.blocked||0],['all','All',items.length]]
    .map(([k,l,n])=>`<button class="${k===f?'on':''}" onclick="chanAuthShow('${jsq(k)}')">${esc(l)} <span class="mut">${n}</span></button>`).join('');
  const rows=shown.map(r=>{
    const where=(r.channel==='telegram'?'Telegram':'WhatsApp')+(r.kind==='group'?' group':'');
    const badge=r.state==='waiting'?'<span class="badge warn">waiting for you</span>'
      :chanBadge(r.state==='allowed',r.state==='allowed'?'let in':'blocked');
    const acts=(r.state!=='allowed'?`<button class="endbtn" onclick="chanAuthDecide('${jsq(r.ref)}',1)">Allow</button>`:'')
      +(r.state!=='blocked'?`<button class="endbtn" onclick="chanAuthDecide('${jsq(r.ref)}',0)">Block</button>`:'');
    return `<tr>${chanCells(CHAN_AUTH_H,[
      `<b>${esc(r.name)}</b>${r.handle?` <span class="mut">${esc(r.handle)}</span>`:''}${r.members?`<small>${esc(r.members)} ${r.members==1?'person':'people'} wrote there</small>`:''}`,
      esc(where),badge,r.decided_at?chanDecided(r):'<span class="mut">not yet</span>',
      esc(r.messages||0),esc(chanWhen(r.last_seen)),`<span class="ct-act">${acts}</span>`])}</tr>`;
  });
  const empty=f==='waiting'?'Nobody is waiting.':'Nobody here yet. When somebody or a group writes to your Telegram bot or WhatsApp, they show up here.';
  const notes=[];
  if(d.telegram_group_link)notes.push(`<div class="wa-line"><b>Telegram groups.</b> ${d.telegram_groups?'':'None has shown up yet. '}A group appears here when you add the bot to it or make it an admin there.
    <a class="endbtn" href="${esc(d.telegram_group_link)}" target="_blank" rel="noopener">Add the bot to a group</a> ${pInfo('A group the bot was already in only shows up once you make the bot an admin there.')}</div>`);
  if(d.telegram_privacy)notes.push(`<div class="wa-line warn"><b>Telegram groups.</b> ${esc(d.telegram_privacy)}</div>`);
  if(d.whatsapp_mode==='cloud')notes.push(`<div class="wa-line ghint mut">WhatsApp groups need the QR-code link. ${pInfo('The Business (Cloud) API does not deliver group messages.')}</div>`);
  box.innerHTML=`<div class="ghint">Who may talk to your agent on Telegram and WhatsApp. New people and groups wait here until you decide. ${pInfo('You get the same question on your Telegram and WhatsApp, and can answer there.')}</div>
    ${notes.join('')}
    <div class="seg" style="margin:8px 16px">${seg}</div>
    ${chanTable(CHAN_AUTH_H,rows,empty)}`;
}
async function chanAuthDecide(ref,allow){
  let d={};
  try{
    const r=await fetch('/api/channels/authorization',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({ref,allow:!!allow})});
    d=await r.json().catch(()=>({}));
    if(!r.ok||d.ok===false){toast('Could not change that: '+(d.message||r.status));return}
  }catch(e){toast('could not reach the server');return}
  toast(allow?'Let in. They’ve been told.':'Blocked.');
  chanAuthPaint();
}
function chanAuthShow(k){CHAN_AUTH.filter=k;chanAuthPaint()}

/* ---- Settings → Channels → What Bento tells you ----
   Every kind of notification down the side and each phone channel across, with a switch in each cell: what goes
   where, for one account (agentos/goalnews.py, with approvals from the server's own setting). Asked for as
   "we should be in the control of, for every account, what notifications we can enable for what channels and
   what users". Whoever may manage other accounts picks one at the top; they see that person's switches, never
   what their goals are called. Each switch saves at once. Security and alarms have no switch here: they always come.
   GUI and SUI draw this; the TUI is `bento channels news`, the phones /news, /mute and /unmute. */
var CHAN_NEWS={user:''};
async function chanNewsPaint(d){
  const box=document.getElementById('chan-news');if(!box)return;
  if(!d)try{d=await apiJSON('/api/channels/news'+(CHAN_NEWS.user?'?user='+encodeURIComponent(CHAN_NEWS.user):''))}
  catch(e){CHAN_NEWS.user='';box.innerHTML=`<p class="mut">${esc(String(e.message||e))}</p>`;return}
  const on=d.on,any=d.channels.some(c=>c.connected),ch=d.channels;
  const who=d.theirs?(d.accounts.find(a=>a.id===d.account)||{}).name||'They':'';
  const cell=(k,c,v,t)=>`<td><label class="nwg-c" title="${esc(t+' on '+c.title)}"><span class="psw"><input type="checkbox" data-k="${esc(k)}" data-c="${esc(c.id)}" aria-label="${esc(t+' on '+c.title)}" ${v?'checked':''}><i></i></span></label></td>`;
  const line=(k,t,hint,cells,dim)=>`<tr class="${dim?'off':''}" data-f="notifications ${esc(t)} ${esc(hint)}"><th scope="row">${esc(t)}<small>${esc(hint)}</small></th>${cells}</tr>`;
  const rows=line('approval','Steps that need your yes','The first answer counts, and the other cards close.',ch.map(c=>cell('approval',c,d.approvals[c.id],'Steps that need your yes')).join(''))
    +d.kinds.map(k=>line(k.id,k.title,k.hint,ch.map(c=>cell(k.id,c,k.cells[c.id]&&c.on,k.title)).join(''),!on&&k.id!=='reminder')).join('')
    +line('security','Security and device alarms','Always sent, so nobody can be kept from hearing them.',ch.map(()=>'<td><span class="nwg-a">Always</span></td>').join(''));
  box.innerHTML=(d.accounts.length?pRow('Whose notifications',`<select id="nw-who">${d.accounts.map(a=>`<option value="${esc(a.id)}" ${a.id===d.account?'selected':''}>${esc(a.name)}${a.me?' (you)':''}</option>`).join('')}</select>`,{desc:'Each account has its own.',f:'account user notifications'}):'')
    +pRow(who?'Message '+who:'Message me on my phone',pSwitch('nw-on',on),{desc:on?'Nothing that can wait comes at night.':'Muted. Approvals, security and reminders still come.',more:on?'What waits for you is put together where it can be, and at most 12 messages an hour go to each phone. /mute on the phone does the same as here.':'',f:'mute notifications all'})
    +(on?pRow('With pictures',pSwitch('nw-pics',d.pics),{desc:'A mission\u2019s message shows its room as it stands now.',more:'Making one takes this computer a few seconds. The same picture is never sent twice.',f:'pictures photos images notifications'}):'')
    +(d.until?pRow('Quiet until '+d.until_words,'<button class="endbtn" id="nw-until">End it now</button>',{desc:'What waits comes after that.',f:'quiet mute'}):'')
    +`<table class="nwg"><thead><tr><th></th>${ch.map(c=>`<th scope="col">${esc(c.title)}${c.connected?'':'<small>not connected</small>'}</th>`).join('')}</tr></thead><tbody>${rows}</tbody></table>`
    +ch.filter(c=>!c.connected&&c.why).map(c=>`<div class="ghint mut">${esc(c.why)}${any?'':' What you choose here is kept.'}</div>`).join('')
    +(d.theirs?(d.muted_n?`<div class="ghint mut">${d.muted_n===1?'One thing is':esc(d.muted_n)+' things are'} muted by name. Only ${esc(who)} sees which.</div>`:'')
      :d.muted.map((m,i)=>pRow(m.title||m.ref,`<button class="endbtn" id="nw-m-${i}">Unmute</button>`,{desc:m.what+' doesn\u2019t message you.',f:'muted goal mission schedule app'})).join('')
       +(d.places||[]).map((p,i)=>pRow(p.title||p.ref,`<button class="endbtn" id="nw-p-${i}">Back to my chat</button>`,{desc:(p.ok?'Tells its news in \u201c'+(p.name||p.chat)+'\u201d on '+p.where+'.':p.why),
          more:'Everyone in that chat reads it. Only you can answer. Choose the chat from the bell on the goal\u2019s page, or say /here in the group.',f:'chat of its own group goal mission telegram whatsapp flooding'})).join(''))
    +(d.theirs&&d.places_n?`<div class="ghint mut">${d.places_n===1?'One thing has':esc(d.places_n)+' things have'} a chat of their own. Only ${esc(who)} sees which.</div>`:'');
  const at=(id,ev,fn)=>{const el=document.getElementById(id);if(el)el[ev]=()=>fn(el)};
  at('nw-who','onchange',el=>{CHAN_NEWS.user=el.value;chanNewsPaint()});
  at('nw-on','onchange',el=>chanNewsSet({on:el.checked}));
  at('nw-pics','onchange',el=>chanNewsSet({pics:el.checked}));
  at('nw-until','onclick',()=>chanNewsSet({until:''}));
  box.querySelectorAll('.nwg input').forEach(el=>el.onchange=()=>chanNewsSet({kind:el.dataset.k,channel:el.dataset.c,tell:el.checked}));
  d.muted.forEach((m,i)=>at('nw-m-'+i,'onclick',()=>chanNewsSet({ref:m.ref,title:m.title,tell:true})));
  (d.places||[]).forEach((p,i)=>at('nw-p-'+i,'onclick',()=>chanNewsSet({ref:p.ref,title:p.title,channel:p.channel,chat:''})));
}
async function chanNewsSet(patch){
  let d=null;
  try{
    const r=await fetch('/api/channels/news',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({...patch,user:CHAN_NEWS.user})});
    d=await r.json().catch(()=>({}));
    toast(r.ok?d.said:'Could not change that: '+(d.message||r.status),r.ok?{}:{kind:'err'});
    if(!r.ok)d=null;
  }catch(e){toast('could not reach the server')}
  chanNewsPaint(d);
}
