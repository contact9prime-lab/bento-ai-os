/* ================= hot corners =================
   Four corners, four gestures, no clicking. Every corner ships bound to
   something useful — an unbound corner teaches you nothing, so the defaults are
   the four things you reach for most:

     top-left      Overview      every window on this desktop, laid out
     top-right     Control Centre  sound, brightness, network, battery
     bottom-left   App deck      the launcher
     bottom-right  Show desktop  everything out of the way, and back again

   Any corner can be rebound to a desktop action, an app, or one of your
   automations — which is the point: a corner is the fastest trigger a saved
   routine can have. Config is per-machine (localStorage), like the deck. */

/* Apps bottom left and widgets bottom right: the corners are where both faces of the
   wall come from now that the desktop's scroll gesture is off by default (06a-deck.js). */
const HC_DEFAULTS={tl:'expose',tr:'control',bl:'deck.all',br:'deck.widgets'};
const HC_CORNERS=[['tl','Top left'],['tr','Top right'],['bl','Bottom left'],['br','Bottom right']];
const HC_SIZE=10;        // px of the square trigger zone in the very corner
let HOTCORNERS={...HC_DEFAULTS,enabled:true,delay:180};
function hcLoad(){
  try{HOTCORNERS={...HOTCORNERS,...(JSON.parse(localStorage.getItem('hotcorners')||'{}'))}}catch(e){}
}
function hcSave(){localStorage.setItem('hotcorners',JSON.stringify(HOTCORNERS))}
hcLoad();

/* What a corner can be bound to. Desktop actions come from the SAME table the
   keyboard uses, so a corner can never do something a shortcut cannot. */
const HC_ACTIONS=[
  ['','— nothing —'],
  ['expose','Overview — all windows'],
  ['showdesktop','Show desktop'],
  ['deck','App deck'],
  ['deck.all','All apps — the app wall'],
  ['deck.widgets','Widgets — the wall\'s other face'],
  ['launcher','Launcher (start menu)'],
  ['control','Control Centre'],
  ['notifications','Notifications'],
  ['omnibar.focus','Prompt bar — ask the agent'],
  ['chat.open','Open Chat'],
  ['chat.new','New chat'],
  ['terminal','Terminal'],
  ['windows.arrange','Tile the windows'],
  ['voice','Voice mode'],
  ['fullscreen','Full screen'],
  ['settings','Settings'],
  ['lock','Lock the screen'],
];
function hcLabel(v){
  if(!v)return '— nothing —';
  if(v.startsWith('automation:')){
    const a=(AUTOMATIONS||[]).find(x=>x.id===v.slice(11));
    return a?('Automation — '+a.name):'Automation (deleted)';
  }
  if(v.startsWith('app:'))return 'Open '+((APPS[v.slice(4)]&&APPS[v.slice(4)].title)||v.slice(4));
  const hit=HC_ACTIONS.find(a=>a[0]===v);
  return hit?hit[1]:v;
}
function hcFire(corner){
  const v=HOTCORNERS[corner];
  if(!v)return;
  if(v.startsWith('automation:'))return runAutomation(v.slice(11));
  if(v.startsWith('app:'))return openApp(v.slice(4));
  if(v==='showdesktop')return toggleShowDesktop();
  if(v==='launcher')return toggleStart();
  if(v==='control')return toggleControlCenter();
  if(v==='notifications')return openNotifPanel();
  if(v==='lock')return powerDo('lock','Lock the screen?');
  if((v==='deck.all'||v==='deck.widgets')&&typeof deckFull==='function'){
    const tab=v==='deck.all'?'apps':'widgets';
    return (DECKFULL&&DECKTAB===tab)?deckFull(false):deckFull(true,tab,{quick:true});
  }
  scRun(v);
}

/* ---- show desktop: get everything out of the way, then put it back ----
   One implementation, minimiseAll in 04-wm.js, shared with the keyboard, the
   menus and the prompt bar, so a corner and Ctrl+Shift+H can never disagree. */
function toggleShowDesktop(){return minimiseAll()}
/* A double-click on the desktop itself (the wallpaper, the scene, the empty space between
   icons) puts this desktop's windows away so the scene behind them shows: the Town, the
   Office, whatever this desktop wears. Another double-click brings them back. Asked for as
   "if I double click on the desktop everything minimises and I see the town". Only bare
   ground counts, the same rule the Town's tap uses (24k-office3d.js): a window, an icon, a
   widget, the dock, a card or anything that can be pressed keeps its own double-click. */
function deskBare(t){
  if(!t||t.nodeType!==1)return false;
  if(['desktop','wall','home','icons','widgets'].includes(t.id))return true;
  if(t.classList.contains('of3-ui'))return true;
  return t.tagName==='CANVAS'&&!!t.parentElement&&['wall','desktop'].includes(t.parentElement.id);
}
document.addEventListener('dblclick',e=>{
  if(!deskBare(e.target)||document.body.classList.contains('phone')||document.body.classList.contains('kiosk'))return;
  const st=minimiseAllState(),nat=(typeof NATWINS!=='undefined'?NATWINS:[]).filter(w=>!w.minimized);
  if(!st.up.length&&!st.restore.length&&!nat.length)return;      // nothing to put away or bring back
  try{getSelection().removeAllRanges()}catch(x){}
  minimiseAll();
});

/* ---- the trigger: arrive, rest a moment (or push), fire once ----
   Reported as "really weird, very slow". Measured in Chromium at 1440x900:
   resting in a corner with a trackpad's jitter fired it 32 times in two seconds
   (it re-armed after every firing, so Overview and the Control Centre flickered
   open and shut); a pointer flying into a corner and off the page towards the
   tab strip still fired, because leaving the page sent no move to cancel it;
   every move anywhere rewrote the hint's class, a style recalculation per move;
   and the face showed ~550-700 ms after arrival (a 240 ms dwell, then a 180 ms
   fade over a full-screen blur). So:
   - one arrival fires once. A corner that fired, or was clicked in, is SPENT
     until the pointer leaves it; any corner is quiet for HC_QUIET after a firing.
   - leaving the page cancels (mouseout with no relatedTarget, blur).
   - the move handler only stores numbers; the zone is worked out once a frame,
     and the DOM is touched only when the pointer enters or leaves a corner.
   - pushing into the corner fires sooner: what the pointer travels INTO the
     edges after it arrived (it is clamped there when the corner is the screen's)
     counts, and HC_PUSH px of it fires after HC_MIN ms. The arriving move itself
     never counts, so a fling that carries on off the page is not a push.
   - the wall opens with a short fade (deckFull's `quick`), because the arc has
     already shown the gesture coming. */
const HC_PUSH=40, HC_MIN=60, HC_QUIET=350, HC_OLD_DELAY=240, HC_DELAY=180;
if(HOTCORNERS.delay===HC_OLD_DELAY||!(HOTCORNERS.delay>0))HOTCORNERS.delay=HC_DELAY;  // the old default was slow
var HC={x:-1,y:-1,dx:0,dy:0,zone:null,spent:null,push:0,t:0,timer:null,raf:0,quiet:0,hint:null,w:innerWidth,h:innerHeight};
addEventListener('resize',()=>{HC.w=innerWidth;HC.h=innerHeight},{passive:true});
function hcZone(x,y){
  const w=HC.w,h=HC.h;
  if(x<=HC_SIZE&&y<=HC_SIZE)return 'tl';
  if(x>=w-HC_SIZE&&y<=HC_SIZE)return 'tr';
  if(x<=HC_SIZE&&y>=h-HC_SIZE)return 'bl';
  if(x>=w-HC_SIZE&&y>=h-HC_SIZE)return 'br';
  return null;
}
function hcHintOff(){if(HC.hint&&HC.hint.classList.contains('on'))HC.hint.classList.remove('on')}
function hcDisarm(){clearTimeout(HC.timer);HC.timer=null;HC.push=0;hcHintOff()}
/* forget the pointer altogether: it left the page, a window is being dragged, focus went */
function hcCancel(){hcDisarm();HC.zone=null;HC.spent=null;HC.dx=HC.dy=0}
function hcActive(){
  if(!HOTCORNERS.enabled)return false;
  if(typeof isMobile==='function'&&isMobile())return false;    // no pointer to rest
  if(document.querySelector('.win.dragging'))return false;      // mid-drag, not a gesture
  if(typeof AUTO_RUNNING!=='undefined'&&AUTO_RUNNING)return false;
  return true;
}
function hcGo(){
  const z=HC.zone;hcDisarm();
  if(!z)return;
  HC.spent=z;HC.quiet=performance.now()+HC_QUIET;
  hcFire(z);
}
function hcArm(z){
  HC.t=performance.now();HC.push=0;
  if(!HC.hint){HC.hint=document.createElement('div');HC.hint.className='hc-hint';document.body.appendChild(HC.hint)}
  HC.hint.className='hc-hint hc-'+z;
  HC.hint.style.setProperty('--hc-ms',HOTCORNERS.delay+'ms');
  void HC.hint.offsetWidth;            // start the arc from empty, in this frame
  HC.hint.classList.add('on');
  HC.timer=setTimeout(hcGo,HOTCORNERS.delay);
}
function hcStep(){
  HC.raf=0;
  const dx=HC.dx,dy=HC.dy;HC.dx=HC.dy=0;
  const z=hcZone(HC.x,HC.y);
  if(z!==HC.zone){
    if(HC.zone)hcDisarm();
    if(z!==HC.spent)HC.spent=null;     // left the corner that fired: it may fire again next time
    HC.zone=z;
    if(z&&z!==HC.spent&&HOTCORNERS[z]&&performance.now()>=HC.quiet&&hcActive())hcArm(z);
    return;                            // the arriving move is never a push
  }
  if(!z||!HC.timer)return;
  // travel into the two edges that make this corner
  HC.push+=(z[1]==='l'?Math.max(0,-dx):Math.max(0,dx))+(z[0]==='t'?Math.max(0,-dy):Math.max(0,dy));
  if(HC.push>=HC_PUSH&&performance.now()-HC.t>=HC_MIN)hcGo();
}
addEventListener('pointermove',e=>{
  if(e.pointerType==='touch')return;
  HC.x=e.clientX;HC.y=e.clientY;HC.dx+=e.movementX||0;HC.dy+=e.movementY||0;
  if(!HC.raf)HC.raf=requestAnimationFrame(hcStep);
},{passive:true});
// a click in a corner is aimed at something there (the menu bar's first button), not a gesture
addEventListener('pointerdown',e=>{hcDisarm();HC.spent=hcZone(e.clientX,e.clientY)||HC.spent},{passive:true});
// leaving the page: the pointer is in the tab strip or on another screen, not resting here
// (only at the page's edge: moving onto an app's frame is a mouseout with no relatedTarget too)
document.addEventListener('mouseout',e=>{
  if(!e.relatedTarget&&(e.clientX<=0||e.clientY<=0||e.clientX>=HC.w-1||e.clientY>=HC.h-1))hcCancel();
},{passive:true});
addEventListener('blur',hcCancel);

/* ---- the settings card, rendered inside the Automations app ---- */
function hcCardHTML(){
  const opts=v=>{
    const auto=(AUTOMATIONS||[]).map(a=>[`automation:${a.id}`,'Automation — '+a.name]);
    const apps=Object.keys(APPS).map(k=>[`app:${k}`,'Open '+APPS[k].title]);
    return [...HC_ACTIONS,...auto,...apps]
      .map(([val,lbl])=>`<option value="${esc(val)}"${val===v?' selected':''}>${esc(lbl)}</option>`).join('');
  };
  return `<div class="provbox hc-box">
    <div class="ptitle">Hot corners
      <label class="hc-on"><input type="checkbox" id="hc-en"${HOTCORNERS.enabled?' checked':''}> enabled</label>
    </div>
    <p class="mut" style="margin:6px 0 12px">Rest the pointer in a corner. Every corner starts bound to something —
      rebind any of them to a desktop action, an app, or one of your automations.</p>
    <div class="hc-grid">
      ${HC_CORNERS.map(([c,lbl])=>`<label class="hc-cell hc-cell-${c}">
        <span class="hc-lbl">${lbl}</span>
        <select data-hc="${c}">${opts(HOTCORNERS[c]||'')}</select>
      </label>`).join('')}
      <div class="hc-screen"><span>screen</span></div>
    </div>
    <div class="row" style="margin-top:12px;align-items:center;gap:10px">
      <span class="mut" style="flex:0 0 auto">Dwell before it fires</span>
      <input type="range" id="hc-delay" min="80" max="800" step="20" value="${HOTCORNERS.delay}" style="flex:1">
      <span class="mut" id="hc-delayn" style="flex:0 0 54px;text-align:right">${HOTCORNERS.delay}ms</span>
      <button class="endbtn" onclick="hcReset()">Reset</button>
    </div>
    <label class="hc-on" style="margin-top:12px;display:flex;gap:8px;align-items:center;min-height:var(--tap,32px)">
      <input type="checkbox" id="hc-scroll"${typeof deckScrollOn==='function'&&deckScrollOn()?' checked':''}>
      <span>Scrolling on the empty desktop also opens apps (up) and widgets (down)</span></label>
  </div>`;
}
function hcBind(root){
  root.querySelectorAll('[data-hc]').forEach(s=>s.onchange=()=>{
    HOTCORNERS[s.dataset.hc]=s.value;hcSave();toast(HC_CORNERS.find(c=>c[0]===s.dataset.hc)[1]+' → '+hcLabel(s.value));
  });
  const en=root.querySelector('#hc-en');
  if(en)en.onchange=()=>{HOTCORNERS.enabled=en.checked;hcSave();hcCancel()};
  const sc=root.querySelector('#hc-scroll');
  if(sc)sc.onchange=()=>{try{localStorage.setItem('deck.scroll',sc.checked?'1':'0')}catch(e){}
    toast(sc.checked?'Scrolling the desktop opens apps and widgets':'Apps and widgets open from the hot corners')};
  const d=root.querySelector('#hc-delay');
  if(d)d.oninput=()=>{HOTCORNERS.delay=+d.value;root.querySelector('#hc-delayn').textContent=d.value+'ms';hcSave()};
}
function hcReset(){HOTCORNERS={...HOTCORNERS,...HC_DEFAULTS};hcSave();hcRender()}
function hcRender(){refreshApp('automations')}
