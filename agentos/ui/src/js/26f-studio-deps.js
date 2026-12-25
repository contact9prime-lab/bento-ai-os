/* ================= what an app is still waiting on =================
   Asked for as "show it as a pending dependency in the app builder", after a trading app said
   "connect and test INDmoney" while nothing said what was missing. The server's one answer
   (appmcp.pending, on /api/apps/{id}/release): each MCP server the app needs, whether it is
   added here, switched on, signed in and answering, and whether the app may use it. Drawn at
   the top of App Studio's Permissions tab, as a line in the app's window (05d-appver.js) and
   said once after an import. Each row's button is the fix: sign in, open MCP Servers on it,
   or review the app's permissions. Nothing here connects or grants by itself.

   TUI: `bento studio needs APP`. SUI: identical, a page. */

function studioDepFix(aid, p){
  if(p.state === 'signin' && typeof mcpSignIn === 'function') return ['Sign in', ()=>mcpSignIn(p.name, typeof mcpSignInTab==='function'?mcpSignInTab():null)];
  if(p.state !== 'ok') return [p.state==='missing'?'Find it':'Open Connectors', ()=>studioDepFind(p.name)];
  if(!p.granted) return ['Review permissions', ()=>studioDepGrant(aid)];
  return null;
}

/* MCP Servers, with its list filtered to the server's name, or its search when it isn't added. */
function studioDepFind(name){
  openApp('mcp');
  let n = 0;
  const t = ()=>{
    const w = winsOf('store')[0], i = w && w.el.querySelector('input[type=search],.psearch input,input[placeholder*="earch"]');
    if(!i){ if(++n < 20) setTimeout(t, 150); return }
    i.value = name; i.dispatchEvent(new Event('input', {bubbles:true})); i.focus();
  };
  t();
}

function studioDepGrant(aid){
  STUDIO.sel = aid; STUDIO.tab = 'perms'; openApp('studio'); refreshApp('studio');
  setTimeout(()=>{ if(typeof studioReviewPerms==='function') studioReviewPerms() }, 600);
}

async function studioDepsPaint(box){
  const aid = STUDIO.sel; let d = null;
  try{ const r = await fetch('/api/apps/'+aid+'/release'); if(r.ok) d = await r.json() }catch(e){}
  if(!d || STUDIO.sel !== aid || STUDIO.tab !== 'perms' || !box.isConnected) return;
  const rows = d.pending || [];
  box.querySelector('.st-deps')?.remove();
  if(!rows.length) return;
  const sec = document.createElement('div'); sec.className = 'st-deps';
  const waiting = rows.filter(p=>p.state!=='ok' || !p.granted);
  const h = document.createElement('div'); h.className = 'st-deps-h';
  const b = document.createElement('b');
  b.textContent = waiting.length ? `Waiting on ${waiting.length} service${waiting.length>1?'s':''}` : 'Services it uses';
  h.appendChild(b); sec.appendChild(h);
  rows.forEach(p=>{
    const row = document.createElement('div'); row.className = 'st-dep st-dep-'+(p.state==='ok'&&p.granted?'ok':'wait');
    const ic = document.createElement('span'); ic.className = 'st-dep-ic'; ic.textContent = p.state==='ok'&&p.granted ? '✓' : '○';
    const t = document.createElement('div'); t.className = 'st-dep-t';
    const n = document.createElement('div'); n.className = 'mono'; n.textContent = p.name; t.appendChild(n);
    const w = document.createElement('div'); w.className = 'mut'; w.textContent = p.words + (p.tools&&p.tools.length?` · uses ${p.tools.slice(0,4).join(', ')}${p.tools.length>4?'…':''}`:'');
    t.appendChild(w);
    row.append(ic, t);
    const fix = studioDepFix(aid, p);
    if(fix){ const x = document.createElement('button'); x.className = 'endbtn'; x.textContent = fix[0]; x.onclick = fix[1]; row.appendChild(x) }
    sec.appendChild(row);
  });
  box.insertBefore(sec, box.children[1] || null);
}

/* After an import: once, with the door to the list. */
function studioDepsToast(aid, name, pend){
  const names = (pend||[]).map(p=>p.name);
  if(!names.length) return;
  toast(`${name} is waiting on ${names.join(', ')}`, {label:'See what it needs', ms:12000, go:()=>{
    STUDIO.sel = aid; STUDIO.tab = 'perms'; openApp('studio'); refreshApp('studio') }});
}
