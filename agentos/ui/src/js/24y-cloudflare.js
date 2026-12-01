/* The Cloudflare connection (agentos/cfrelay.py): Settings → Network & Teams → Cloudflare connection.

   A relay in the person's own Cloudflare account carries linked teams to and from this machine with
   no port open. Set up is three steps on one card: deploy the relay on Cloudflare's own page (Bento
   never signs in to Cloudflare), paste its address, and claim it. Then the card says whether this
   machine is connected, how much of today's free allowance went through it, and the address another
   Bento uses. Admin only, because it makes the machine reachable from the internet; everyone else
   reads a sentence. Terminal: `bento cloudflare`. SUI: this page, nothing touches the compositor. */
var CF = CF || {busy: false};

async function cfPaint(){
  const box = document.getElementById('s-cf'); if(!box) return;
  let d; try{ d = await apiJSON('/api/cloudflare') }catch(e){ box.innerHTML = `<p class="mut">${esc(String(e.message||e))}</p>`; return }
  if(!d.admin){
    box.innerHTML = `<p class="mut">${d.ready ? 'This machine is reachable through its Cloudflare relay. Only an admin can change it.'
      : 'Only an admin can set up the Cloudflare connection.'}</p>`; return }
  if(!d.ready){
    box.innerHTML = `<p class="ghint">Reach linked teams anywhere without opening a port, through a small relay in your own free Cloudflare account. ${pInfo('Each Bento keeps an outbound connection to its relay. What goes through it is your link’s own encrypted connection, so Cloudflare can’t read it; it sees which Bentos connect, when and how much. Cloudflare’s terms apply to your account.')}</p>
      <div class="cf-steps">
        <div class="cf-step"><b>1</b><span>Deploy the relay into your Cloudflare account. You sign in on Cloudflare’s page.</span>
          <a class="endbtn" href="${esc(d.deploy_url)}" target="_blank" rel="noopener">Deploy to Cloudflare</a></div>
        <div class="cf-step"><b>2</b><span>Paste the address it gives you, then take it as this machine’s.</span>
          <div class="cf-claim"><input id="cf-url" placeholder="https://bento-relay.you.workers.dev" autocomplete="off" spellcheck="false">
          <button class="pact" id="cf-go"${CF.busy?' disabled':''}>${CF.busy?'Checking…':'Use this relay'}</button></div></div>
      </div>`;
    const go = box.querySelector('#cf-go'), inp = box.querySelector('#cf-url');
    go.onclick = cfClaim; inp.onkeydown = e => { if(e.key==='Enter') cfClaim() };
    return;
  }
  const u = d.usage || {};
  const state = d.links ? (d.connected ? ['ok','Connected']
    : ['warn', d.error ? 'Not connected: '+d.error : 'Connecting…']) : ['off','Off'];
  box.innerHTML = `
    <div class="cf-head"><span class="cf-dot ${state[0]}"></span><b>${esc(state[1])}</b>
      <span class="mut cf-url">${esc(d.url)}</span></div>
    ${pRow('Carry linked teams', `<label class="psw"><input type="checkbox" id="cf-links"${d.links?' checked':''} aria-label="Carry linked teams"><i></i></label>`,
      {desc:'Other Bentos can link with this one through the relay, with no port open here.', f:'cloudflare links carry'})}
    ${d.links ? pRow('Your relay address', `<div class="cf-addr"><input readonly value="${esc(d.address)}"><button class="endbtn" id="cf-copy">Copy</button></div>`,
      {stack:true, desc:'Invites made through Cloudflare carry it. Share it only with people you link with.',
       more:'It includes a door code that keeps strangers from using your free allowance. A new code stops the old address working; linked teams get the new one by themselves.', f:'cloudflare address'}) : ''}
    ${u.ok ? `<p class="mut cf-use">Today: ${Number(u.opened_today||0)} connection${u.opened_today==1?'':'s'} through the relay · ${Number(u.streams||0)} open now ${pInfo('The free plan allows about 100,000 requests a day. A connection is one, and its messages count one for every 20.')}</p>` : ''}
    <div class="cf-acts"><button class="endbtn" id="cf-door">New door code</button><button class="endbtn" id="cf-stop">Stop using it</button></div>`;
  box.querySelector('#cf-links').onchange = async e => { await cfApi('/api/cloudflare','PUT',{links:e.target.checked}); cfPaint(); if(typeof paintTeamLinks==='function') paintTeamLinks() };
  const cp = box.querySelector('#cf-copy'); if(cp) cp.onclick = () => { navigator.clipboard && navigator.clipboard.writeText(d.address); toast('copied') };
  box.querySelector('#cf-door').onclick = async () => {
    if(!await osConfirm('A new door code?','The old address stops working. Linked teams this machine can reach get the new one within a minute; anyone you gave the old one to needs the new one.',{confirmText:'New code'})) return;
    const r = await cfApi('/api/cloudflare/door','POST'); if(r){ toast('new door code'); cfPaint() } };
  box.querySelector('#cf-stop').onclick = async () => {
    if(!await osConfirm('Stop using the relay?','Linked teams that reach this machine through it can’t any more, and are told within a minute. The Worker stays in your Cloudflare account until you delete it there.',{danger:true,confirmText:'Stop using it'})) return;
    const r = await cfApi('/api/cloudflare','DELETE'); if(r){ toast(r.note||'stopped'); cfPaint(); if(typeof paintTeamLinks==='function') paintTeamLinks() } };
}

async function cfClaim(){
  const inp = document.getElementById('cf-url'); const url = (inp && inp.value || '').trim();
  if(!url) return toast('paste the relay’s address first');
  CF.busy = true; cfPaint();
  const r = await cfApi('/api/cloudflare/claim','POST',{url});
  CF.busy = false;
  if(r) toast('✓ the relay is this machine’s now');
  await cfPaint(); if(typeof paintTeamLinks==='function') paintTeamLinks();
}

async function cfApi(path, method, body){
  try{
    const r = await fetch(path, {method, headers:{'Content-Type':'application/json'}, body: body ? JSON.stringify(body) : undefined});
    const d = await r.json().catch(() => ({}));
    if(!r.ok){ toast(d.error || 'that didn’t work'); return null }
    return d;
  }catch(e){ toast('could not reach Bento'); return null }
}
