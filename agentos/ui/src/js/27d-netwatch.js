/* Oversight → Connections: what the programs Bento started connect to (agentos/netwatch.py).
   Each row is one place a program went: who, where, and what the watcher did. A program that
   asks (code an agent ran, an MCP program, an agent's terminal) can be given a rule here, for
   one address, its confirmed domain, or anywhere. "Ask AI what it means" explains; it never
   decides, and the answer is drawn with text nodes because it is a model's words. */
OV_IC.connections='<path d="M4 12h4l2-5 4 10 2-5h4"/>';
var NW_STATE={asking:['warn','Waiting for you'],allowed:['ok','Allowed'],blocked:['bad','Ended'],
  unapproved:['warn','Nobody allowed it'],shown:['note','Shown, not paused'],gone:['note','Closed before an answer']};
var NW={ex:{},open:{}};

function nwChip(st){const [k,w]=NW_STATE[st]||['unknown','Seen'];return `<span class="ov-st ov-st-${k}">${ovIc(k)}<b>${w}</b></span>`}
function nwPort(p,proto){
  const k={443:'HTTPS',80:'plain HTTP',22:'SSH',53:'name lookups',25:'mail',587:'mail',465:'mail',993:'mail',
    5432:'PostgreSQL',3306:'MySQL',6379:'Redis',27017:'MongoDB',9418:'Git',21:'FTP',123:'time'}[p|0];
  return 'port '+(p|0)+(k?' · '+k:'')+(proto==='udp'?' · UDP':'');
}

/* the button both the approval card and a row use */
function netExplainButton(id){
  const wrap=document.createElement('div');wrap.className='nw-ex';
  const b=document.createElement('button');b.type='button';b.className='endbtn nw-exbtn';b.textContent='Ask AI what it means';
  const out=document.createElement('div');out.className='nw-exout';out.hidden=true;
  b.onclick=async e=>{e.stopPropagation();await netExplain(id,out,b)};
  wrap.append(b,out);
  if(NW.ex[id])netExplainShow(out,NW.ex[id]);
  return wrap;
}
async function netExplain(id,out,b){
  if(b){b.disabled=true;b.textContent='Asking…'}
  try{
    const r=await apiJSON('/api/oversight/connections/explain',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id})});
    NW.ex[id]=r;netExplainShow(out,r);
    if(b){b.textContent='Ask again'}
  }catch(e){
    out.hidden=false;out.textContent='';const p=document.createElement('p');p.className='nw-exerr';
    p.textContent=(e.message||String(e));out.appendChild(p);
    if(b)b.textContent='Ask AI what it means';
  }finally{if(b)b.disabled=false}
}
function netExplainShow(out,r){
  out.hidden=false;out.textContent='';
  const p=document.createElement('p');p.textContent=r.text||'No answer came back.';
  const s=document.createElement('span');s.className='mut';
  s.textContent=(r.who?r.who+"'s reading. ":'The AI\'s reading. ')+'It explains, and decides nothing.';
  out.append(p,s);
}

function ovConnections(d){
  const v=d.connections||{},rows=v.connections||[],can=d.can_machine||d.machine;
  let h=`<h1 class="ov-title">Connections</h1>`;
  h+=`<section class="ov-card nw-mode">
    <div class="nw-mhead"><b>When a program Bento started connects somewhere new</b>
      <span class="mut">${esc(v.watching===false?'The watcher runs with bento serve. This server was started another way, so nothing is watched here.':(v.words||''))}</span></div>
    <div class="seg nw-seg" role="radiogroup" aria-label="Connection watcher">${(v.modes||[]).map(m=>`<button role="radio" aria-checked="${v.mode===m.id}" class="${v.mode===m.id?'on':''}" data-ov="nw-mode" data-m="${m.id}" title="${esc(m.words)}" ${can&&!OVERSIGHT.busy?'':'disabled'}>${{ask:'Ask me',watch:'Watch only',off:'Off'}[m.id]||m.id}</button>`).join('')}</div>
    ${can?'':'<span class="mut">An admin chooses this for the machine.</span>'}
    <details class="nw-limits"><summary>What it can and can't see</summary>
      <p>It asks about ${esc((v.asks||[]).join(', ').toLowerCase())}. Agent CLIs and the shared browser are only shown: their own tools are fenced, and the browser is decided site by site. Bento's own connections, such as your AI provider, are checked when they are made.</p>
      <p>${esc(v.limits||'')}</p></details></section>`;
  if(v.waiting)h+=`<div class="ov-warnline">${ovIc('warn')}<span>${ovN(v.waiting,'connection is','connections are')} waiting for you. The program is paused until you answer the card.</span></div>`;
  h+=`<h2 class="ov-sec">Seen ${rows.length?`<span class="mut">${rows.length}</span>`:''}</h2>`;
  if(!rows.length)h+=`<p class="mut nw-empty">No program Bento started has connected anywhere yet.</p>`;
  else h+=`<div class="ov-list nw-list">${rows.map(nwRow).join('')}</div>`;
  for(const c of v.counted||[])h+=`<p class="mut nw-count">${esc(c.words)}: ${ovN(c.n,'connection')}, decided site by site.</p>`;
  return h;
}
function nwRow(c){
  const asks=(c.scopes||[]).length>0,open=NW.open[c.id];
  const to=c.name||c.ip;
  return `<div class="ov-sys nw-row${open?' open':''}" data-id="${esc(c.id)}">
    <span class="ov-stc">${nwChip(c.state)}</span>
    <div class="grow"><b>${esc(to)}${c.name&&c.name!==c.ip?` <span class="mut">${esc(c.ip)}</span>`:''}</b>
      <span>${esc(c.who||'')} · ${esc(nwPort(c.port,c.proto))} · ${esc(c.where||'')}</span>
      ${c.state==='shown'?`<span class="mut nw-why">${esc(nwShownWhy(c))}</span>`:''}
      <span class="mut">${c.open?'<i class="nw-live" aria-hidden="true"></i>Open now':'Closed'} · first ${esc(ovAgo(c.first))}${c.times>1?` · ${c.times|0} times`:''}${c.rule?` · rule ${esc(c.rule)}`:''}</span>
      ${open?nwMore(c,asks):''}</div>
    <button class="endbtn nw-tog" data-ov="nw-open" data-id="${esc(c.id)}" aria-expanded="${open?'true':'false'}">${open?'Less':'More'}</button></div>`;
}
/* Why a row was only shown. Asked over a CLI's web lookup that read "Ask me" on this tab while
   nothing asked: an agent app's own tools are fenced by its own rules, so its connections are
   listed here and never paused. */
function nwShownWhy(c){
  return c.kind==='cli'?'An agent app connected on its own. Its connections are listed here, not paused.'
    :c.kind==='person'?'Your own terminal. Bento lists it and never pauses it.'
    :'Listed here, not paused.';
}
function nwMore(c,asks){
  const sel=(c.scopes||[]).map(s=>`<option value="${esc(s.id)}">${esc(s.label)}</option>`).join('');
  return `<div class="nw-more">
    <span class="mut">${esc(c.program||'')}${c.comm?' · process '+esc(c.comm):''}${c.pid?' · pid '+(c.pid|0):''}</span>
    ${asks?`<div class="ov-row nw-rule"><label class="nw-lbl">From now on, for ${esc(c.for||'it')}:
      <select id="nw-sc-${esc(c.id)}" data-keep>${sel}</select></label>
      <button class="pact" data-ov="nw-rule" data-e="allow" data-id="${esc(c.id)}" ${OVERSIGHT.busy?'disabled':''}>Allow</button>
      <button class="endbtn" data-ov="nw-rule" data-e="deny" data-id="${esc(c.id)}" ${OVERSIGHT.busy?'disabled':''}>Refuse</button></div>`:''}
    <div class="nw-exslot" data-id="${esc(c.id)}"></div></div>`;
}
/* after every paint: the explain buttons are elements, so their answers survive a repaint */
function nwAfterPaint(box){
  box.querySelectorAll('.nw-exslot').forEach(s=>{if(!s.firstChild)s.appendChild(netExplainButton(s.dataset.id))});
}
async function nwClick(b){
  const act=b.dataset.ov;
  if(act==='nw-open'){NW.open[b.dataset.id]=!NW.open[b.dataset.id];return ovPaint()}
  if(act==='nw-mode')return ovDo('nw-mode',async()=>{
    const r=await ovApi('/api/oversight/connections/mode','PUT',{mode:b.dataset.m});
    if(OVERSIGHT.d)OVERSIGHT.d.connections=r;
    toast({ask:'Bento will pause a program and ask you when it connects somewhere new.',watch:'New connections will be written down and flagged, and nothing is paused.',off:'Connections are not watched now.'}[b.dataset.m]||'Saved',{kind:b.dataset.m==='off'?'warn':'ok'})});
  if(act==='nw-rule'){
    const id=b.dataset.id,sel=document.getElementById('nw-sc-'+id),scope=sel?sel.value:'address';
    return ovDo('nw-rule',async()=>{
      const r=await ovApi('/api/oversight/connections/rule','POST',{id,scope,effect:b.dataset.e});
      toast(b.dataset.e==='deny'?'Refused from now on. You can remove it in Permissions → Rules.':'Allowed from now on. You can remove it in Permissions → Rules.',{kind:'ok'});
      return r})}
}
