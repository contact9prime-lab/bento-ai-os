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

/* ---- Settings → Channels → Approvals ----
   Where this account's approvals are asked besides its screens. Asked for as "the approvals
   should be done in Telegram, whatever concerns the account, and on WhatsApp too; the
   channels should be defined, and consistent". Every approval goes through one door on the
   server (request_approval): the desktop and each phone switched on here get the same card,
   the first answer counts, and the others close. A chat that came from a phone is always
   asked there. GUI and SUI draw this; the TUI is `bento channels approvals`. */
async function chanApprovalsPaint(){
  const box=document.getElementById('chan-approvals');if(!box)return;
  let d=null;
  try{d=await apiJSON('/api/channels/approvals')}catch(e){box.innerHTML=`<p class="mut">${esc(String(e.message||e))}</p>`;return}
  const rows=(d.channels||[]).map(c=>pRow('Ask on '+c.title,
    c.connected?pSwitch('ap-ch-'+c.id,c.on):`<span class="mut">${esc(c.why||'not connected')}</span>`,
    {desc:c.connected?(c.on?'Every approval is also sent to your '+c.title+'.':'Only approvals asked from a '+c.title+' chat go there.'):'',
     f:'approvals '+c.id})).join('');
  box.innerHTML=`<div class="ghint">Every approval shows on your screens. Switch on the phones that should get it too. The first answer counts and the other cards close. ${pInfo('A chat that started on Telegram or WhatsApp is always asked there as well.')}</div>${rows}`;
  (d.channels||[]).forEach(c=>{const el=document.getElementById('ap-ch-'+c.id);
    if(el)el.onchange=()=>chanApprovalsSet(c.id,el.checked)});
}
async function chanApprovalsSet(ch,on){
  try{
    const r=await fetch('/api/channels/approvals',{method:'PUT',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({channel:ch,on:!!on})});
    const d=await r.json().catch(()=>({}));
    if(!r.ok||d.ok===false){toast('Could not change that: '+(d.message||r.status));return}
  }catch(e){toast('could not reach the server');return}
  toast(on?'Approvals will also come to your '+(ch==='telegram'?'Telegram':'WhatsApp')+'.':'Approvals stay off '+(ch==='telegram'?'Telegram':'WhatsApp')+' unless a chat there asked.');
  chanApprovalsPaint();
}

/* ---- Settings → Channels → Goals and missions ----
   What the person's goals and missions tell them on their phones (agentos/goalnews.py). On by default, for
   everything, on every connected phone channel. Each switch saves at once. */
async function chanNewsPaint(){
  const box=document.getElementById('chan-news');if(!box)return;
  let d=null;
  try{d=await apiJSON('/api/channels/news')}catch(e){box.innerHTML=`<p class="mut">${esc(String(e.message||e))}</p>`;return}
  const any=d.channels.some(c=>c.connected);
  const row=(id,t,on,desc)=>pRow(t,pSwitch(id,on),{desc,f:'goals missions news mute phone '+t.toLowerCase()});
  box.innerHTML=`<div class="ghint">${any?'Your goals and missions message you on your phone, and you can answer there.':'Connect Telegram or WhatsApp below, and your goals and missions message you there.'} ${pInfo('What can wait never comes at night, and what one of them did is put together in one message. A phone understands /mute, /unmute and /news too. Approval cards have their own switch above.')}</div>`
    +row('nw-on','Message me about goals and missions',d.on,'')
    +(d.until?pRow('Quiet until '+d.until_words,'<button class="endbtn" id="nw-until">End it now</button>',{desc:'What waits comes after that.',f:'quiet mute'}):'')
    +(d.on?d.channels.map(c=>c.connected?row('nw-c-'+c.id,'On '+c.title,c.on,''):pRow('On '+c.title,`<span class="mut">${esc(c.why||'not connected')}</span>`,{f:'goals missions '+c.id})).join('')
      +d.kinds.map(k=>row('nw-k-'+k.id,k.title,k.on,'')).join('')
      +d.muted.map((m,i)=>pRow(m.title||m.ref,`<button class="endbtn" id="nw-m-${i}">Unmute</button>`,{desc:(m.ref.startsWith('goal:')?'This goal':'This mission')+' doesn\u2019t message you.',f:'muted goal mission'})).join(''):'');
  const on=(id,ev,fn)=>{const el=document.getElementById(id);if(el)el[ev]=()=>fn(el)};
  on('nw-on','onchange',el=>chanNewsSet({on:el.checked}));
  on('nw-until','onclick',()=>chanNewsSet({until:''}));
  d.channels.forEach(c=>on('nw-c-'+c.id,'onchange',el=>chanNewsSet({channel:c.id,tell:el.checked})));
  d.kinds.forEach(k=>on('nw-k-'+k.id,'onchange',el=>chanNewsSet({kind:k.id,tell:el.checked})));
  d.muted.forEach((m,i)=>on('nw-m-'+i,'onclick',()=>chanNewsSet({ref:m.ref,title:m.title,tell:true})));
}
async function chanNewsSet(patch){
  try{
    const r=await fetch('/api/channels/news',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(patch)});
    const d=await r.json().catch(()=>({}));
    toast(r.ok?d.said:'Could not change that: '+(d.message||r.status),r.ok?{}:{kind:'err'});
  }catch(e){toast('could not reach the server')}
  chanNewsPaint();
}
