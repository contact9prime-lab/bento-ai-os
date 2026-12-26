/* ================= users: several people on one machine =================
   Three screens in one app, and which you get depends on who you are:

     - a machine with nobody added   → the offer, and what it will cost you
     - an admin                      → the roster, roles, and sign-out
     - an executor                   → their own account, and sign-out

   The offer screen is the important one. Turning multi-user on is the single
   most consequential switch in this OS — it ends loopback trust, so from that
   moment the person at the keyboard has to sign in — and it is irreversible in
   the sense that matters: everything already on the machine becomes the first
   account's. So it says all of that, in sentences, before the button.

   Sharing lives here too rather than in the Store, because it is the only place
   data crosses between people and it should be read next to the isolation it is
   the exception to.

   `var`, not `let`: one concatenated bundle, and the menu bar reads USERS at
   boot before this file's line is reached. See CLAUDE.md on the TDZ trap. */
var USERS={me:null,list:[],roles:['admin','executor'],shared:[],folders:null,busy:false,
           lock:''};   /* what this machine is locked BY: accounts, passphrase, or nothing */

async function usersLoad(){
  try{
    const [u,s]=await Promise.all([
      fetch('/api/users').then(r=>r.ok?r.json():{users:[],me:{}}),
      fetch('/api/shared').then(r=>r.ok?r.json():{shared:[]}),
    ]);
    await usersLoadFolders();
    USERS.me=u.me||{};USERS.list=u.users||[];USERS.roles=u.roles||USERS.roles;
    USERS.tenants=u.tenants||[];
    USERS.shared=s.shared||[];
  }catch(e){}
  return USERS;
}

/* Who you are, in the power menu. Nothing at all on a single-user machine: a
   label saying who you are is noise when there is only one answer, and a "sign
   out" button there would lock somebody out of their own laptop with no account
   to sign back in as. */
async function usersBoot(){
  try{
    const d=await (await fetch('/api/users/who')).json();
    USERS.me=d||{};
    // Before the multiuser early-return on purpose: a machine with no accounts can
    // still have a key (a remote passphrase), and so can still be locked.
    USERS.lock=(d&&d.lock)||'';
    const lk=document.getElementById('pm-lock');
    // Offered where the host's own screen lock cannot answer — a tab, a window, a
    // phone. In SUI the compositor's lock is stronger and covers the native windows
    // this one cannot, so there we leave the menu as it was.
    if(lk)lk.hidden=!USERS.lock||suiActive();
    if(!d||!d.multiuser)return;
    const who=document.getElementById('pm-user'),
          out=document.getElementById('pm-signout'),
          hr=document.getElementById('pm-userhr');
    if(who){who.textContent=(d.display||d.name)+(d.admin?' · admin':'');who.hidden=false}
    if(out)out.hidden=false;
    if(hr)hr.hidden=false;
    // the computer's own switches are an admin's: a button that only says no isn't offered
    document.querySelectorAll('#powermenu .pm-mach').forEach(b=>{b.hidden=!d.admin});
    if(!d.admin){try{buildDeck();buildDock();rebuildLaunchers()}catch(e){}}
    // And on the bar itself: an initial disc plus the name, so whose desktop this
    // is reads at a glance next to which brain is answering. Only here on a
    // multi-user machine — the early return above keeps it off a single-user one.
    const chip=document.getElementById('mb-user');
    if(chip){
      const nm=String(d.display||d.name||'').trim();
      const ini=(nm[0]||'?').toUpperCase();
      chip.innerHTML='<span class="ini">'+esc(ini)+'</span><span class="nm">'+esc(nm)+'</span>'
        +(d.admin&&d.others?'<span class="badge">admin</span>':'');   // alone, there is nobody to be admin of
      chip.hidden=false;
    }
  }catch(e){}
}

async function renderUsers(body,w){
  const pb=panelShell(body,{title:'Users',sub:'Who can use this machine'});
  pb.innerHTML='<div class="dim">…</div>';
  await usersLoad();
  const me=USERS.me||{};
  pb.innerHTML=(me.multiuser?usersRoster():usersOffer())+usersShareBox()+usersFolderBox();
  usersWire(pb,w);
}

/* ---- before anybody has been added ---------------------------------------- */

function usersOffer(){
  return `<div class="usr-offer">
    <div class="usr-mark">◱</div>
    <b>This machine has one user: you.</b>
    <p>Everything — memory, agents, flows, channels, credentials, the gallery —
      lives in one home directory, and anyone at this keyboard is you.</p>
    <p>Adding people gives each of them their own home: their own database, their
      own channels, their own MCP servers and credentials, their own permissions.
      Two files cannot leak into each other, so the isolation is not a query
      somebody has to remember to write.</p>
    <div class="usr-note">
      <b>Three things happen the moment you add the first account.</b>
      <ul>
        <li>Everything already on this machine becomes <em>that</em> account's —
          your agents, your conversations, your linked phone. Nothing is lost and
          nothing is copied to anybody else.</li>
        <li>This desktop starts asking who you are. Being at the keyboard stops
          being an identity, because there is now more than one identity.</li>
        <li>The first account is an admin, whatever you pick — a machine whose only
          account cannot administer it is a machine nobody can administer.</li>
      </ul>
    </div>
    <p class="dim">By default everyone shares this machine's LLM keys and keeps their own data
      (the Shared Tenant). Later you can give somebody an Isolated Tenant of their own, with its
      own admin, people and keys.</p>
    ${usersForm('Create the first account',true)}
  </div>`;
}

/* ---- the roster ----------------------------------------------------------- */

/* Who may change an account: the machine's admin anyone; an Isolated Tenant's admin the people
   in their own tenant (the roster only lists those). users.can_manage is the real rule. */
function usersManages(){const me=USERS.me||{};return !!(me.admin||(me.tenant_admin&&me.scope==='isolated'))}
function usersTenantName(tid){
  if(!tid)return "this computer's AI";
  const t=(USERS.tenants||[]).find(x=>x.id===tid);return t?t.name:'Isolated Tenant';
}
/* The machine's admin moves an account between tenants (users.set_scope). */
function usersScopeSelect(u){
  const opts=[['shared|',"Uses this computer's AI"],['isolated|','A new group of its own']]
    .concat((USERS.tenants||[]).map(t=>['isolated|'+t.id,t.name]));
  const cur=u.tenant?('isolated|'+u.tenant):'shared|';
  return `<select class="usr-scope" data-uid="${esc(u.id)}" aria-label="Scope of ${esc(u.name)}">${opts.map(([v,t])=>
    `<option value="${esc(v)}"${v===cur?' selected':''}>${esc(t)}</option>`).join('')}</select>`;
}

function usersRoster(){
  const me=USERS.me||{};
  const manage=usersManages();
  const rows=USERS.list.map(u=>{
    const isMe=u.id===me.id;
    return `<div class="usr-row${isMe?' me':''}" data-f="${esc(u.name+' '+u.role)}">
      <span class="usr-av">${esc((u.display||u.name||'?').slice(0,1).toUpperCase())}</span>
      <span class="usr-who"><b>${esc(u.display||u.name)}</b>
        <em>${esc(u.name)}${isMe?' · this is you':''}${me.admin?' · '+esc(usersTenantName(u.tenant)):''}</em></span>
      ${me.admin&&!isMe?usersScopeSelect(u):''}
      ${manage&&!isMe
        ? `<select class="usr-role" data-uid="${esc(u.id)}">${USERS.roles.map(r=>
            `<option value="${esc(r)}"${r===u.role?' selected':''}>${esc(usersRoleName(r))}</option>`).join('')}</select>`
        : `<span class="usr-tag ${u.role==='admin'?'adm':''}">${esc(usersRoleName(u.role))}</span>`}
      ${isMe||manage?`<button class="usr-pw" data-uid="${esc(u.id)}" data-me="${isMe?1:''}">${isMe?'Change my password…':'Reset password…'}</button>`:''}
      ${isMe||manage?`<button class="usr-end" data-uid="${esc(u.id)}" data-me="${isMe?1:''}">Sign out everywhere</button>`:''}
      ${manage&&!isMe?`<button class="usr-del danger" data-uid="${esc(u.id)}"
        data-name="${esc(u.name)}">Remove</button>`:''}
    </div>`;
  }).join('');
  return `<div class="usr-roster">
    <div class="usr-head">
      <span><b>${USERS.list.length}</b> ${USERS.list.length===1?'account':'accounts'}${
        me.scope==='isolated'?' in your Isolated Tenant':''}</span>
      <span class="sp"></span>
      <button class="usr-out" id="usr-signout">Sign out</button>
    </div>
    ${rows}
    <p class="usr-priv"><b>Everybody's things are their own.</b> Nobody here can open somebody else's chats, files, memory,
      apps or reminders in Bento, and no agent can either. An admin sees who is here and how much AI they use, never
      what was said.${pInfo('Things you share on purpose are listed below. Somebody who has full control of the computer itself could still reach files on its disk. Saved passwords and website sign-ins are locked with each person\'s own password.')}</p>
    ${me.scope==='isolated'?`<p class="dim usr-foot">Your tenant uses its own LLM keys (Settings → AI
      providers${me.tenant_admin?', set up by you':', set up by its admin'}). Nobody outside it sees its people,
      keys or data.</p>`:''}
    ${manage?`<details class="usr-add"><summary>Add somebody</summary>
      ${usersForm('Add the account',false)}</details>`
      :`<p class="dim usr-foot">Only an admin can add or remove accounts, or reset somebody else’s
        password. Your own password, and everything inside your home, is yours.</p>`}
  </div>`;
}

function usersRoleName(r){
  return r==='admin'?'Admin':'Member';
}

/* One form, both places. Two roles and one sentence each — this is the entire
   permission model, and a grid of checkboxes would imply one that does not
   exist. Grants already answer "what may this principal do" in far more detail
   than a role could, and they are per user because the table is. */
function usersForm(cta,first){
  return `<form class="usr-form" id="usr-form" autocomplete="off">
    <label><span>Username</span>
      <input id="usr-name" placeholder="ada" autocapitalize="none" spellcheck="false"></label>
    <label><span>Display name</span>
      <input id="usr-display" placeholder="Ada Lovelace"></label>
    <label><span>Password</span>
      <input id="usr-pass" type="password" placeholder="at least 8 characters"
        autocomplete="new-password"></label>
    ${first?'':`<div class="usr-roles">
      <label class="usr-pick"><input type="radio" name="usr-role" value="executor" checked>
        <b>Member</b><em>Their own Bento: chats, files, apps, reminders and agents.</em></label>
      <label class="usr-pick"><input type="radio" name="usr-role" value="admin">
        <b>Admin</b><em>${(USERS.me||{}).admin?`The same, and they look after this computer: people, AI services, updates.`:`The same, and they look after your group's people and AI keys.`}</em></label></div>`}
    ${first||!(USERS.me||{}).admin?'':`<details class="usr-more"><summary>Which AI they use: this computer's</summary><div class="usr-roles">
      <label class="usr-pick"><input type="radio" name="usr-scope" value="shared" checked>
        <b>This computer's</b><em>They use the AI set up here. Nothing for them to do, and their chats and files stay theirs.</em></label>
      <label class="usr-pick"><input type="radio" name="usr-scope" value="isolated">
        <b>Their own</b><em>A separate group with its own admin, people and AI keys (an Isolated Tenant). For another
          household or business on this computer.</em></label></div></details>`}
    <div class="usr-go"><button class="wiz-next" id="usr-save">${esc(cta)}</button>
      <span class="usr-msg" id="usr-msg"></span></div>
  </form>`;
}

/* ---- sharing: the one place data crosses ---------------------------------- */

function usersShareBox(){
  const me=USERS.me||{};
  if(!me.multiuser)return '';
  const items=USERS.shared.length?USERS.shared.map(s=>`
    <div class="usr-share" data-f="${esc(s.name+' '+s.kind)}">
      <span class="usr-kind">${s.kind==='app'?'▤':'◇'}</span>
      <span class="usr-who"><b>${esc(s.name)}</b><em>${esc(s.kind)} · shared by ${esc(s.by||'somebody')}</em></span>
      <button class="usr-take" data-kind="${esc(s.kind)}" data-slug="${esc(s.slug)}">Install a copy</button>
      <button class="usr-unshare" data-kind="${esc(s.kind)}" data-slug="${esc(s.slug)}">Remove</button>
    </div>`).join('')
    :`<p class="dim">Nothing yet. Share an app from App Studio, or an agent from Settings, Agents.</p>`;
  return `<div class="usr-shared">
    <div class="usr-head"><span><b>Shared with everybody</b></span></div>
    <p class="dim">Apps and agents people here have shared. Everybody who takes one gets their own copy,
      with their own data in it.</p>
    ${items}</div>`;
}


/* ---- shared folders ---------------------------------------------------------
   This lives HERE and not in Settings → Sandbox for the same reason the shared
   library does: a folder shared with somebody is the same kind of fact as an
   agent shared with somebody, and both belong next to the isolation they are the
   exception to. Settings decides whether there is a jail at all; who may reach
   through it is a question about people, and people are answered in this app.

   The caution is the point of the redesign. A path typed into a text box gives
   no hint that `/etc` read-write is a different act from `/data/reports`
   read-write, and the moment to say so is while the choice is being made — not
   in `doctor`, days later, when the agent has already had the access. */
function usersFolderBox(){
  const F=USERS.folders||{folders:[],problems:[],users:[],admin:true};
  const accounts=F.users||[];
  /* a share stores account ids; show the names people know each other by */
  const nameOf=u=>{const a=accounts.find(x=>x.id===u||x.name===u);return a?a.display:u};
  const who=s=>(s.users&&s.users.length)
    ? s.users.map(u=>esc(nameOf(u))).join(', ')
    : '<em>everyone</em>';
  const rows=(F.folders||[]).map((s,i)=>`
    <div class="usr-share${s.risk?' warn':''}" data-f="${esc(s.path)}">
      <span class="usr-kind">${s.mode==='ro'?'◔':'◉'}</span>
      <span class="usr-who"><b>${esc(s.path)}</b>
        <em>${s.mode==='ro'?'read only':'read &amp; write'} · ${who(s)}</em>
        ${s.risk?`<em class="usr-warn">⚠ ${esc(s.risk)}</em>`:''}</span>
      ${F.admin?`<button class="usr-fdel" data-i="${i}">Remove</button>`:''}
    </div>`).join('');
  const bad=(F.problems||[]).map(p=>`
    <div class="usr-share warn"><span class="usr-kind">!</span>
      <span class="usr-who"><b>${esc(p.entry)}</b><em class="usr-warn">not in use — ${esc(p.why)}</em></span>
    </div>`).join('');
  /* Checkboxes and not a text field: the accounts are a known list, and typing a
     username that does not exist produces a share that silently reaches nobody. */
  const picker=accounts.length?accounts.map(u=>
    `<label class="usr-chk"><input type="checkbox" class="usr-fu" value="${esc(u.id)}">
       ${esc(u.display)}</label>`).join('')
    :'<span class="dim">everyone on this machine</span>';
  const form=F.admin?`
    <form id="usr-fform" class="usr-fform">
      <input id="usr-fpath" placeholder="/data/reports" autocomplete="off" spellcheck="false">
      <select id="usr-fmode">
        <option value="ro">Read only</option>
        <option value="rw">Read &amp; write</option>
      </select>
      <button type="submit">Share it</button>
      <div class="usr-fwho"><span class="dim">with</span> ${picker}
        <span class="dim">Tick nobody to share it with everyone.</span></div>
      <div id="usr-frisk" class="usr-warn" hidden></div>
    </form>`:'';
  return `<div class="usr-shared usr-folders">
    <div class="usr-head"><span><b>Shared folders</b></span></div>
    <p class="dim">Folders agents may use besides their own. ${pInfo('This covers their file tools and the Terminal. Everything else stays read-only, and a folder that holds another account is refused.')}</p>
    ${rows||'<p class="dim">Nothing shared. Agents work in their own folder only.</p>'}
    ${bad}${form}</div>`;
}

/* Said while the choice is being made. `Read only` is the default in the select
   above for the same reason: the safe answer should be the one you get by not
   thinking about it. */
function usersFolderRisk(pb){
  const path=(pb.querySelector('#usr-fpath')||{}).value||'';
  const mode=(pb.querySelector('#usr-fmode')||{}).value||'ro';
  const box=pb.querySelector('#usr-frisk');
  if(!box)return;
  fetch('/api/folders/risk?path='+encodeURIComponent(path)+'&mode='+mode)
    .then(r=>r.json()).then(d=>{
      box.textContent=d.risk?('⚠ '+d.risk):'';
      box.hidden=!d.risk;
    }).catch(()=>{});
}

async function usersFolderSave(pb,w,folders){
  const r=await fetch('/api/folders',{method:'PUT',
    headers:{'Content-Type':'application/json'},body:JSON.stringify({folders})});
  const d=await r.json().catch(()=>({}));
  if(d.error){toast(d.error);return}
  (d.refused||[]).forEach(x=>toast(`${x.entry}: ${x.why}`));
  await usersLoadFolders();
  renderUsers(w?w.el.querySelector('.wbody'):pb.closest('.wbody')||pb,w);
}

async function usersLoadFolders(){
  try{USERS.folders=await (await fetch('/api/folders')).json();}catch(e){}
}

/* ---- wiring --------------------------------------------------------------- */

function usersWire(pb,w){
  const form=pb.querySelector('#usr-form');
  if(form)form.onsubmit=e=>{e.preventDefault();usersCreate(pb,w)};
  const out=pb.querySelector('#usr-signout');
  if(out)out.onclick=()=>usersSignOut();
  document.querySelectorAll('.usr-end').forEach(b=>b.onclick=()=>usersEndEverywhere(b.dataset.uid,!!b.dataset.me));

  /* shared folders */
  const ff=pb.querySelector('#usr-fform');
  if(ff){
    const path=pb.querySelector('#usr-fpath'),mode=pb.querySelector('#usr-fmode');
    let t;
    const probe=()=>{clearTimeout(t);t=setTimeout(()=>usersFolderRisk(pb),250)};
    if(path)path.oninput=probe;
    if(mode)mode.onchange=probe;
    ff.onsubmit=e=>{
      e.preventDefault();
      const p=(path.value||'').trim();
      if(!p)return;
      const users=[...pb.querySelectorAll('.usr-fu:checked')].map(c=>c.value);
      const cur=((USERS.folders||{}).folders||[]).map(s2=>
        ({path:s2.path,mode:s2.mode,users:s2.users}));
      usersFolderSave(pb,w,cur.concat([{path:p,mode:mode.value,users}]));
    };
  }
  pb.querySelectorAll('.usr-fdel').forEach(b=>{
    b.onclick=()=>{
      const cur=((USERS.folders||{}).folders||[]).map(s2=>
        ({path:s2.path,mode:s2.mode,users:s2.users}));
      cur.splice(+b.dataset.i,1);
      usersFolderSave(pb,w,cur);
    };
  });

  pb.querySelectorAll('.usr-role').forEach(sel=>{
    sel.onchange=async()=>{
      const r=await usersPut(sel.dataset.uid,{role:sel.value});
      if(r.error){toast(r.error);}
      else toast('✓ role changed');
      renderUsers(w?w.el.querySelector('.wbody'):pb.closest('.wbody')||pb,w);
    };
  });
  pb.querySelectorAll('.usr-scope').forEach(sel=>{
    sel.onchange=async()=>{
      const [scope,tenant]=sel.value.split('|');
      let r=await usersPut(sel.dataset.uid,{scope,tenant});
      if(r.confirm){
        if(!await osConfirm('Remove '+(r.drops||'that tenant')+'?',
          'Nobody would be left in it, so its own LLM keys are removed too.',
          {confirmText:'Move and remove it',danger:true})){renderUsers(w?w.el.querySelector('.wbody'):pb,w);return}
        r=await usersPut(sel.dataset.uid,{scope,tenant,confirm:true});
      }
      toast(r.error||'✓ moved. They sign in again to pick it up');
      renderUsers(w?w.el.querySelector('.wbody'):pb,w);
    };
  });
  pb.querySelectorAll('.usr-pw').forEach(b=>{
    b.onclick=async()=>{
      // your own: the one you have now first. Somebody else's (an admin resetting it): only the new one.
      let current='';
      if(b.dataset.me){current=await osPrompt('Your current password',{placeholder:'••••••••',password:true,confirmText:'Next'});
        if(!current)return}
      const pw=await osPrompt('New password',{message:'At least 8 characters.',
        placeholder:'••••••••',password:true,confirmText:'Next'});
      if(!pw)return;
      const again=await osPrompt('The new password again',{placeholder:'••••••••',password:true,confirmText:'Change it'});
      if(again===null)return;
      if(again!==pw)return toast('Those two are different. Nothing was changed.',{kind:'warn'});
      USERS.pwAt=Date.now();          // the notice about it is for other screens: this one knows
      const r=await usersPut(b.dataset.uid,current?{password:pw,current}:{password:pw});
      toast(r.error||'✓ password changed');
    };
  });
  pb.querySelectorAll('.usr-del').forEach(b=>{
    b.onclick=async()=>{
      // Two decisions, asked as two: removing somebody's access and destroying
      // what they made are not the same thing, and one mis-click must not make
      // them one.
      if(!await osConfirm(`Remove ${b.dataset.name}?`,
        'Their home directory is kept — their agents, memory and files stay on this '+
        'machine and can be handed back by recreating the account.',
        {confirmText:'Remove the account',danger:true}))return;
      const r=await (await fetch('/api/users/'+encodeURIComponent(b.dataset.uid),
        {method:'DELETE'})).json();
      toast(r.error||'✓ account removed — their files are still on this machine');
      renderUsers(w?w.el.querySelector('.wbody'):pb,w);
    };
  });
  pb.querySelectorAll('.usr-take').forEach(b=>{
    b.onclick=async()=>{
      const r=await (await fetch('/api/shared/take',{method:'POST',
        headers:{'Content-Type':'application/json'},
        body:JSON.stringify({kind:b.dataset.kind,slug:b.dataset.slug})})).json();
      toast(r.error||`✓ installed as "${r.installed}" — it is yours now, editing it changes only your copy`);
    };
  });
  pb.querySelectorAll('.usr-unshare').forEach(b=>{
    b.onclick=async()=>{
      const r=await (await fetch(`/api/shared/${encodeURIComponent(b.dataset.kind)}/${encodeURIComponent(b.dataset.slug)}`,
        {method:'DELETE'})).json();
      if(r.error)return toast(r.error);
      renderUsers(w?w.el.querySelector('.wbody'):pb,w);
    };
  });
}

async function usersPut(uid,patch){
  try{
    return await (await fetch('/api/users/'+encodeURIComponent(uid),{method:'PUT',
      headers:{'Content-Type':'application/json'},body:JSON.stringify(patch)})).json();
  }catch(e){return {error:String(e)}}
}

async function usersCreate(pb,w){
  if(USERS.busy)return;
  const msg=pb.querySelector('#usr-msg'),btn=pb.querySelector('#usr-save');
  const body={name:(pb.querySelector('#usr-name')||{}).value||'',
              display:(pb.querySelector('#usr-display')||{}).value||'',
              password:(pb.querySelector('#usr-pass')||{}).value||'',
              role:(pb.querySelector('input[name=usr-role]:checked')||{}).value||'executor',
              scope:(pb.querySelector('input[name=usr-scope]:checked')||{}).value||'shared'};
  const first=!(USERS.me||{}).multiuser;
  if(first&&!await osConfirm('Turn on accounts for this machine?',
      'Everything already here becomes your account. From now on this desktop asks '+
      'who you are, at the keyboard as well as from a phone — so do not forget this '+
      'password.',{confirmText:'Create the account'}))return;
  USERS.busy=true;btn.disabled=true;msg.textContent='';
  try{
    const r=await fetch('/api/users',{method:'POST',
      headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    const d=await r.json().catch(()=>({}));
    if(!r.ok){msg.textContent=d.error||'could not create the account';msg.className='usr-msg warn';return}
    if(d.signed_in)toast('✓ You are signed in as '+body.name);
    else await usersHowTo(body);
    if(d.recovery_code&&typeof sealShowCode==='function')await sealShowCode(d.recovery_code,
      'Your saved passwords and website sign-ins are now locked with your password. Nobody else can open them, not even an admin. If you forget your password, this code is the only way back in.');
    usersBoot();   // the power menu now has a name to show and a way out
    renderUsers(w?w.el.querySelector('.wbody'):pb,w);
  }catch(e){msg.textContent=String(e);msg.className='usr-msg warn';}
  finally{USERS.busy=false;btn.disabled=false}
}

/* "ben can sign in now" left out how. On this computer, and from his own phone when it can be reached. */
async function usersHowTo(b){
  let at='';try{const r=await apiJSON('/api/remote');at=r.enabled?((r.addresses||[])[0]||''):''}catch(e){}
  const who=b.display||b.name;
  await osDialog({title:who+' can sign in now',icon:'✓',confirmText:'Got it',cancelText:null,message:'On this computer: click your name at the top, then Sign out. '+who+' signs in with the username '
    +b.name+' and the password you set.\n\n'+(at?'On their own phone or computer, on the same network: open '+(at.url||at)+' and sign in the same way.'
      :'To let them in from their own phone or computer, turn on Settings, Remote access first.')
    +'\n\n'+who+' won\'t see your chats, files or apps, and you won\'t see theirs.'});
}

/* Lock the desktop. One fetch, then the page goes to the sign-in door, which
   recognises a locked session and asks for one password instead of a username and
   a password (see ui/login.html).

   Not a curtain drawn in the page: the server puts the lock inside the SIGNED
   session cookie, so a reload, a second tab and a server restart all still find it
   locked, and the API and every WebSocket refuse until it is opened. Which is also
   why there is nothing to undo here if the navigation is interrupted.

   TUI: there is nothing to lock. The lock is a property of a browser session and
   the terminal client has no cookie — a headless machine's lock is the one on the
   shell you reached it through. */
async function lockDesktop(){
  document.getElementById('powermenu').classList.remove('show');
  try{
    const r=await fetch('/api/session/lock',{method:'POST'});
    const d=await r.json().catch(()=>({}));
    if(!r.ok)return toast(d.error||'could not lock the desktop');
    location.replace('/login');
  }catch(e){toast('could not lock the desktop: '+e)}
}

async function usersEndEverywhere(uid,mine){
  if(!await osConfirm('Sign out everywhere?',mine?'Every browser and phone signed in as you has to sign in again, this one too.'
      :'Every browser and phone signed in as this person has to sign in again.',{confirmText:'Sign out everywhere',danger:true}))return;
  const r=await fetch('/api/session/everywhere',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({uid})});
  const d=await r.json().catch(()=>({}));
  if(!r.ok)return toast(d.error||'could not sign them out');
  if(mine)return location.reload();
  toast('✓ signed out everywhere');
}
async function usersSignOut(){
  if(!await osConfirm('Sign out?','Anything running keeps running — it belongs to '+
    'your account, not to this window.',{confirmText:'Sign out'}))return;
  if(typeof pushForget==='function')await pushForget();   // this browser stops hearing for the account it leaves
  try{await fetch('/api/users/logout',{method:'POST'})}catch(e){}
  location.replace('/login');
}

/* Share something of mine. Called from Missions (an agent) and App Studio (an
   app), so the sentence about what sharing means is written once, here. */
async function usersShare(kind,name){
  if(!(USERS.me||{}).multiuser){
    toast('sharing needs more than one account — add somebody in Users first');
    return false;
  }
  if(!await osConfirm(`Share "${name}" with everybody on this machine?`,
    'They get a COPY. Changing yours afterwards does not change theirs, and '+
    'nothing else of yours becomes visible.',{confirmText:'Share a copy'}))return false;
  const r=await (await fetch('/api/shared',{method:'POST',
    headers:{'Content-Type':'application/json'},
    body:JSON.stringify({kind,name})})).json();
  toast(r.error||`✓ "${name}" is in the shared library`);
  return !r.error;
}
