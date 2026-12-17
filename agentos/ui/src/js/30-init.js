/* ================= logo ================= */
// Bento's mark: a bento box from above, the dot is the agent (agentos/brand.py GLYPH, kept equal by tests/test_brand.py).
var LOGO_GLYPH=`<svg viewBox="8 8 48 48" width="76%" height="76%" style="display:block" aria-hidden="true"><g fill="#fff"><rect x="10" y="10" width="20" height="20" rx="7"/><rect x="34" y="10" width="20" height="20" rx="7"/><path d="M16 35h32a2 2 0 0 1 2 2c0 8-8 14-18 14S14 45 14 37a2 2 0 0 1 2-2Z"/></g><path d="M15 23.5q5-7 10 0M39 23.5q5-7 10 0" fill="none" stroke="#16151d" stroke-width="3.4" stroke-linecap="round"/><path d="M24 41q8 6 16 0" fill="none" style="stroke:var(--acc,#5135d9)" stroke-width="3" stroke-linecap="round"/></svg>`;
/* The mark is YOUR agent's face: the one you chose in setup, the one that answers in
   Chat and sits in the Office. A generic triangle in the corner of every screen was
   the one place the machine did not look like the agent you had just met ("it makes
   it easier to connect"). The box is kept for the boot screen, before faces have
   loaded, and for anybody who switched faces off in Appearance. One door for the
   face, as everywhere (avatarImg); `data-av` means a new look repaints it in place. */
function brandMarkHTML(){
  return (typeof AVATARS!=='undefined'&&AVATARS.loaded&&!AVATARS.off&&AVATARS.by['@agent']
          &&typeof avatarImg==='function')?avatarImg('@agent','av-mark'):LOGO_GLYPH;
}
function paintLogo(){
  const html=brandMarkHTML(),face=html!==LOGO_GLYPH;
  document.querySelectorAll('.mark,.ob-mark,.wiz-mark').forEach(m=>{
    if(m.closest('#boot'))return;                      // the page is not there yet
    if(face&&m.querySelector('img.av-mark'))return;    // already the face; repaint updates it
    m.innerHTML=html;m.classList.toggle('mark-face',face);
  });
}

/* ================= init ================= */
paintLogo();
if(typeof avatarsLoad==='function')avatarsLoad().then(paintLogo);
buildDesktop();
buildPager();
buildDock();
deckLoad();buildDeck();
if(typeof phoneApply==='function')phoneApply();   // a phone's own Home, app space and tab bar (06c-phone.js)
if(typeof phoneOpenParam==='function')setTimeout(phoneOpenParam,600);   // a home-screen shortcut: Chat, Brief or Apps
paintSpaceChip();
/* the tray opens Control Center as a popover (macOS-style), not an app window */
$('#tray-ctl').onclick=e=>{e.stopPropagation();toggleControlCenter()};
$('#tray-net').onclick=e=>{e.stopPropagation();toggleTrayNet()};
trayNetLoad(false);
$('#tray-voice').onclick=()=>jarvisMode(!JARVIS.on);
$('#tray-voice').innerHTML=svgMic(14);
/* power & session menu — AgentOS as the desktop environment carries real session
   controls in its menu bar (the boot-to-AgentOS direction) */
function powerMenuOpen(force){
  const m=$('#powermenu');if(!m)return false;
  const on=force!==undefined?!!force:!m.classList.contains('show');
  if(on)popOpen(m,{anchor:$('#tray-power')});else popClose(m);
  if(on){
    // Ctrl+Alt+Delete is reached for when something is already covering the
    // screen, so the desktop has to come forward with the menu or the menu is
    // behind whatever the problem is.
    if(typeof raiseShell==='function')raiseShell(true);
    popIn(m,{origin:'top right'});
  }
  return true;
}
$('#tray-power').onclick=e=>{e.stopPropagation();powerMenuOpen()};
async function powerDo(action,confirmMsg){
  popClose($('#powermenu'));
  const danger=['logout','restart','poweroff'].includes(action);
  if(confirmMsg&&!await osConfirm(confirmMsg,danger?'Anything unsaved in other apps will be lost.':'',
    {confirmText:{lock:'Lock',suspend:'Suspend',logout:'Log out',restart:'Restart',poweroff:'Power off','agentos-restart':'Restart'}[action]||'OK',danger}))return;
  try{
    const r=await fetch('/api/power',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action})});
    const d=await r.json();
    if(!r.ok)return toast(d.error||action+' failed');
    if(action==='agentos-restart')toast('AgentOS is restarting — the desktop reconnects automatically');
    else toast('✓ '+action);
  }catch(e){toast(action+': '+e)}
}
$('#j-mic').innerHTML=svgMic(22);
$('#j-mic').onclick=()=>{if(JARVIS.phase==='listening'){try{JARVIS.rec.stop()}catch(e){}}else jarvisListen()};
$('#j-close').onclick=()=>jarvisMode(false);
$('#j-size').onclick=()=>jarvisBig(!jarvisIsBig());
$('#tray-bell').onclick=e=>{e.stopPropagation();openNotifPanel()};
updateTray();setInterval(updateTray,15000);
// Polling is the fallback; the first compositor 'wm' event switches the
// taskbar to event-driven updates (see the WebSocket handler).
updateNativeWindows();startNativePoll();
tickClock();setInterval(tickClock,5000);
loadWallpaper();
loadThemes();
loadAutomations();   // the palette and the hot-corner picker both read this list
loadToolNames();     // tool + MCP names for automation steps
loadUserApps().then(loadWidgets);
loadNativeApps();
setTimeout(()=>{if(typeof sealBoot==='function')sealBoot()},2500);   // sealed secrets after a restart (11o-seal.js)
usersBoot();         // who is signed in — nothing at all unless this machine has accounts
APPS_READY=true;
// If this page is the Linux session's desktop, tell the compositor how much
// room our chrome needs so no application window can cover it.
if(typeof suiInit==='function')suiInit();
if(EXPERIENCE==='jarvis')buildJarvisShell();   // APPS now defined — populate the shell if a theme selected it early
connect();
/* the splash leaves when the desktop is actually ready (config + platform +
   setup state loaded), not on a timer; 8s is the give-up cap so a wedged
   endpoint can never trap the user behind the splash */
(async()=>{
  const t0=performance.now();
  try{
    await Promise.race([
      Promise.allSettled([loadPlatform(),loadConfig(),loadBrains(),checkSetup()]),
      new Promise(r=>setTimeout(r,8000)),
    ]);
  }catch(e){}
  const wait=Math.max(0,650-(performance.now()-t0));   // let the mark breathe — no sub-frame flash
  setTimeout(()=>{
    const b=$('#boot');if(b){b.classList.add('off');setTimeout(()=>b.remove(),500)}
    if($('#setup-wiz'))return;      // a first run has no desktop to bring back
    // the kiosk face (24h-kiosk.js): this machine's own screen as the Office, listening
    try{if(typeof zeroApply==='function')zeroApply()}catch(e){}
    try{if(typeof kioskApply==='function')kioskApply()}catch(e){}
    try{if(typeof provWaitCheck==='function')provWaitCheck()}catch(e){}
    // Bring back the desktop this page had before it reloaded. After the splash,
    // so eight windows do not animate in behind it, and never during setup.
    try{if(typeof sessionRestore==='function')sessionRestore()}catch(e){}
    // the prompt bar owns the caret from the first frame — the OS is ready to be told what to do
    const oi=$('#omni-in');if(oi)setTimeout(()=>oi.focus(),60);
  },wait);
})();
/* An update that landed on disk but is not running yet. The server keeps serving the
   page that matches its own code (server.index), so nothing is half-new — and this
   says why the new things are not here yet, with the one button that fixes it. A
   remote browser is told to restart it from the machine: restarting replaces the
   code that enforces every permission, so it is loopback-only like installing. */
/* The build this page came with: noted the first time it asks, then compared on every
   reconnect. Reported as "my Bento has been updated but the UI doesn't have it": the
   server restarted into new code and the open page kept the old one, saying nothing. */
var PAGE_BUILD='',PAGE_STALE_SAID='',PAGE_PENDING_SAID='';
async function updateWaitingCheck(){
  try{
    const d=await (await fetch('/api/update')).json();
    if(!PAGE_BUILD)PAGE_BUILD=d.build||'';
    else if(d.build&&d.build!==PAGE_BUILD&&PAGE_STALE_SAID!==d.build){
      PAGE_STALE_SAID=d.build;
      // a kiosk has nobody to tap Refresh: it takes the new page itself
      if(typeof KIOSK!=='undefined'&&KIOSK&&KIOSK.on)return location.reload();
      toast(`Bento was updated${d.current?' to '+d.current:''}. Refresh this page to use it.`,
        {kind:'warn',ms:600000,label:'Refresh',go:()=>location.reload()});
      return;
    }
    // asked at load and again when the socket opens: say it once per waiting build, or a
    // fresh page stacked the same toast twice
    if(!d.pending_restart||PAGE_PENDING_SAID===d.pending_restart)return;
    PAGE_PENDING_SAID=d.pending_restart;
    toast(`An update (build ${d.pending_restart}) is installed but not running yet — this is still build ${d.build}.`,
      {kind:'warn',ms:15000,label:'Restart now',go:async()=>{
        const r=await fetch('/api/update/restart',{method:'POST'});
        const j=await r.json().catch(()=>({}));
        toast(r.ok?'restarting into the update — this page reloads by itself':(j.error||'could not restart'),r.ok?{}:{kind:'err'});
      }});
  }catch(e){}
}
setTimeout(updateWaitingCheck,2500);
