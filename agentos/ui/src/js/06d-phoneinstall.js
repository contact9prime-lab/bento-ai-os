/* ================= Bento on a phone's home screen =================
   The "stub": Bento installs from the browser as a web app, on iOS and Android, with no
   store and no second program to keep up to date. Installed, it opens full screen from
   its own icon, and when the machine can't be reached it shows a screen that says so
   and keeps trying (ui/sw.js, ui/offline.html).

   What a phone allows depends on the address, and the card says which case this is:
   - a secure address (HTTPS, or the machine itself): the full install, and the worker;
   - plain HTTP on a home network: Add to Home Screen still works on both, as a
     shortcut that opens full screen on iOS. No worker, so no offline screen. Said in
     one sentence, never hidden: an Install button that does nothing is a dead control.
   Nothing here installs by itself. Android's prompt is the browser's own, shown only
   when the person presses Install. */
var PHINST={evt:null,installed:false,how:false};

function phoneStandalone(){
  try{return matchMedia('(display-mode: standalone)').matches||navigator.standalone===true}catch(e){return false}
}
function phoneIOS(){
  const ua=navigator.userAgent||'';
  return /iphone|ipad|ipod/i.test(ua)||(navigator.platform==='MacIntel'&&navigator.maxTouchPoints>1);
}
function phoneInstallDismissed(){try{return localStorage.getItem('phone.install')==='no'}catch(e){return false}}
function phoneInstallRepaint(){
  ['ph-home','ph-more'].forEach(id=>{const el=document.getElementById(id);if(el)el.dataset.h=''});
  if(typeof phoneReady==='function'&&phoneReady()){
    if(PHONE.tab==='home')phoneHomePaint();else if(PHONE.tab==='more')phoneMorePaint();
  }
}
/* The card. On Home it can be put away; in More (`always`) it stays, and says so once
   Bento is installed. */
function phoneInstallCard(always){
  if(phoneStandalone()||PHINST.installed)
    return always?`<div class="ph-inst done">${uiIcon('check',18)}<span><b>Installed on this phone</b><em>Bento opens from its own icon.</em></span></div>`:'';
  if(!always&&phoneInstallDismissed())return '';
  const secure=!!window.isSecureContext;
  let body,btn;
  if(PHINST.evt){
    body='It opens full screen from its own icon, like any app.';
    btn='<button type="button" class="pact" data-i="install">Install</button>';
  }else if(phoneIOS()){
    body=PHINST.how?'Tap the Share button in Safari, then <b>Add to Home Screen</b>, and open Bento from its icon.':'It opens full screen from its own icon, and it can send you notifications.';
    btn=PHINST.how?'':'<button type="button" class="pact" data-i="how">Show me how</button>';
  }else{
    body=PHINST.how?'Open the browser\'s menu (⋮), then <b>Add to Home screen</b> or <b>Install app</b>.':'It opens full screen from its own icon, like any app.';
    btn=PHINST.how?'':'<button type="button" class="pact" data-i="how">Show me how</button>';
  }
  const note=secure?'':`<p class="ph-inst-note">This address isn't secure (plain HTTP), so the phone adds Bento as a shortcut. A secure address, such as Tailscale's, gives the full install.</p>`;
  return `<div class="ph-inst">
      <span class="ph-inst-ic">${uiIcon('download',22)}</span>
      <span class="ph-inst-t"><b>Put Bento on your home screen</b><em>${body}</em></span>
      <span class="ph-inst-b">${btn}${always?'':'<button type="button" class="endbtn" data-i="no">Not now</button>'}</span>
      ${note}
    </div>`;
}
function phoneInstallWire(box){
  box.querySelectorAll('.ph-inst [data-i]').forEach(b=>b.onclick=async()=>{
    const a=b.dataset.i;
    if(a==='no'){try{localStorage.setItem('phone.install','no')}catch(e){}}
    else if(a==='how')PHINST.how=true;
    else if(a==='install'&&PHINST.evt){
      const ev=PHINST.evt;PHINST.evt=null;
      try{ev.prompt();const r=await ev.userChoice;if(r&&r.outcome==='accepted')PHINST.installed=true}catch(e){}
    }
    phoneInstallRepaint();
  });
}
addEventListener('beforeinstallprompt',e=>{e.preventDefault();PHINST.evt=e;phoneInstallRepaint()});
addEventListener('appinstalled',()=>{PHINST.installed=true;PHINST.evt=null;phoneInstallRepaint()});

/* The worker: only where the browser allows one, and never on the machine's own screens
   (SUI, the kiosk), which have no "can't reach" to show. */
function phoneWorker(){
  if(!('serviceWorker' in navigator)||!window.isSecureContext)return;
  if(typeof suiActive==='function'&&suiActive())return;
  if(document.body.classList.contains('kiosk'))return;
  try{navigator.serviceWorker.register('/sw.js',{scope:'/'}).catch(()=>{})}catch(e){}
}
addEventListener('load',()=>setTimeout(phoneWorker,1500));

/* A shortcut on the installed icon (Chat, Brief, Apps) opens there. A closed list: the
   address bar is something anybody can type into. */
function phoneOpenParam(){
  let want='';
  try{want=new URLSearchParams(location.search).get('open')||''}catch(e){return}
  if(!want)return;
  try{history.replaceState(history.state,'',location.pathname+location.hash)}catch(e){}
  if(['chat','brief'].indexOf(want)>=0){if(typeof openApp==='function')openApp(want)}
  else if(want==='apps'&&typeof phoneOn==='function'&&phoneOn())phoneTab('apps');
}
