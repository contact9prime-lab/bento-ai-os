/* ================= Notifications on this phone or browser =================
   One card in two places: Settings → Channels → Notifications, and the phone's More tab.
   It says where this browser stands and why, in one sentence, because each road to a
   notice has a different thing in the way: a plain-http address, an iPhone that hasn't
   put Bento on its Home Screen, a browser that was told no. Below it are this account's
   devices, what each one hears about, and a test.

   The rest of the file is the page's half of agentos/webpush.py: it tells the machine when
   it is in front of somebody (a notice goes out only when no page is), and it opens the
   place a tapped notice points at, from a closed list.

   GUI and the phone: this. TUI: `bento notify`. SUI and the kiosk: they are the machine's own
   screen, which is always lit, so they have nothing to turn on, and they count as "in front of
   somebody" only while they are being used.

   Built from the kit: text nodes only, no class but the kit's. State is `var` (the bundle). */
var PUSH={st:null,me:'',busy:false,err:'',asked:false,used:Date.now(),told:null,open:{},wantOn:null};
var PUSH_BEAT_MS=30000, PUSH_IDLE_MS=5*60000;

/* ---- where this browser stands ---- */
function pushOwnScreen(){
  return (typeof suiActive==='function'&&suiActive())||document.body.classList.contains('kiosk');
}
/* 'own' | 'http' | 'home' | 'none' | 'blocked' | 'off' | 'on' */
function pushStand(){
  if(pushOwnScreen())return 'own';
  if(!window.isSecureContext)return 'http';
  // an iPhone's browser has no push until the page is opened from its own icon
  if(phoneIOS()&&!phoneStandalone())return 'home';
  if(!('serviceWorker' in navigator)||!('PushManager' in window)||!('Notification' in window))return 'none';
  if(Notification.permission==='denied')return 'blocked';
  return PUSH.me&&PUSH.st&&PUSH.st.devices.some(d=>d.id===PUSH.me)?'on':'off';
}
function pushDeviceName(){
  const ua=navigator.userAgent||'';
  const on=/iphone/i.test(ua)?'iPhone':/ipad/i.test(ua)||(phoneIOS()&&!/iphone|ipod/i.test(ua))?'iPad':/android/i.test(ua)?'Android phone'
    :/cros/i.test(ua)?'Chromebook':/mac/i.test(ua)?'Mac':/windows/i.test(ua)?'Windows computer':/linux/i.test(ua)?'Linux computer':'device';
  const by=/edg\//i.test(ua)?'Edge':/firefox|fxios/i.test(ua)?'Firefox':/samsungbrowser/i.test(ua)?'Samsung Internet':/chrome|crios/i.test(ua)?'Chrome':/safari/i.test(ua)?'Safari':'';
  const name=on.charAt(0).toUpperCase()+on.slice(1);
  return phoneStandalone()?name+', Bento app':by?name+', '+by:name;
}
function pushBytes(b64){
  const s=atob((b64+'='.repeat((4-b64.length%4)%4)).replace(/-/g,'+').replace(/_/g,'/'));
  return Uint8Array.from(s,c=>c.charCodeAt(0));
}
/* the id the server gives an endpoint, worked out here, so it never has to send one back */
async function pushId(endpoint){
  const h=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(endpoint));
  return [...new Uint8Array(h)].map(b=>b.toString(16).padStart(2,'0')).join('').slice(0,16);
}
async function pushSub(){
  if(!window.isSecureContext||!('serviceWorker' in navigator)||!('PushManager' in window))return null;
  const r=await navigator.serviceWorker.getRegistration('/');
  return r?r.pushManager.getSubscription():null;
}
async function pushSend(path,body,method){
  const r=await fetch('/api/push/'+path,{method:method||'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body||{})});
  const d=await r.json().catch(()=>({}));
  if(!r.ok)throw new Error(d.error||'Bento answered '+r.status+'.');
  return d;
}
async function pushLoad(){
  try{
    const sub=await pushSub().catch(()=>null);
    PUSH.me=sub?await pushId(sub.endpoint):'';
    PUSH.st=await apiJSON('/api/push/devices');
    PUSH.asked=true;
    // this browser still holds the permission and the machine lost the row (a restore, another
    // account signed in here): only when the person turned it on in this account's name
    if(sub&&Notification.permission==='granted'&&!PUSH.st.devices.some(d=>d.id===PUSH.me)&&pushWasOn())
      PUSH.st=await pushSend('subscribe',{subscription:sub.toJSON(),name:pushDeviceName()});
  }catch(e){PUSH.asked=true;PUSH.err=PUSH.st?'':String(e.message||e)}
  pushPaint();
}
function pushWho(){return (typeof USERS!=='undefined'&&USERS.me&&USERS.me.id)||'me'}
function pushWasOn(){try{return localStorage.getItem('push.on')===pushWho()}catch(e){return false}}
function pushKeep(on){try{if(on)localStorage.setItem('push.on',pushWho());else localStorage.removeItem('push.on')}catch(e){}}

/* ---- on and off ---- */
async function pushOn(){
  if(PUSH.busy)return;
  PUSH.busy=true;PUSH.err='';pushPaint();
  try{
    // asked first and straight from the tap: Safari drops the question after anything slow
    const p=await Notification.requestPermission();
    if(p==='granted'){
      await navigator.serviceWorker.register('/sw.js',{scope:'/'});
      const reg=await navigator.serviceWorker.ready,key=pushBytes((await apiJSON('/api/push/key')).key);
      let sub=await reg.pushManager.getSubscription();
      // made for another machine's key (this address served a different Bento once): made again
      const had=sub&&sub.options&&sub.options.applicationServerKey;
      if(had&&!pushSame(new Uint8Array(had),key)){await sub.unsubscribe();sub=null}
      sub=sub||await reg.pushManager.subscribe({userVisibleOnly:true,applicationServerKey:key});
      const d=await pushSend('subscribe',{subscription:sub.toJSON(),name:pushDeviceName()});
      PUSH.st=d;PUSH.me=d.id;pushKeep(true);PUSH.told=null;pushTell();
      toast('Notifications are on for this device.',{kind:'ok'});
    }else if(p==='default')PUSH.err='You closed the question, so nothing changed.';
  }catch(e){
    PUSH.err=e&&e.name==='AbortError'?'This browser couldn’t reach its own notification service. Some browsers keep it switched off in their settings.'
      :String((e&&e.message)||e);
  }
  PUSH.busy=false;pushPaint();
}
function pushSame(a,b){return a.length===b.length&&a.every((x,i)=>x===b[i])}
async function pushOff(id){
  try{
    if(id===PUSH.me){
      const sub=await pushSub().catch(()=>null);
      if(sub)await sub.unsubscribe().catch(()=>{});
      pushKeep(false);PUSH.me='';
    }
    PUSH.st=await pushSend('unsubscribe',{id});
  }catch(e){PUSH.err=String(e.message||e)}
  pushPaint();
}
/* Signing out on this browser (usersSignOut): its notices go too, or they would keep arriving on a
   phone somebody else is about to hold. Never holds the sign-out up. */
async function pushForget(){
  try{const sub=await pushSub();if(!sub)return;
    const id=await pushId(sub.endpoint);
    await Promise.race([pushSend('unsubscribe',{id}).then(()=>sub.unsubscribe()),new Promise(r=>setTimeout(r,2500))]);
    pushKeep(false)}catch(e){}
}
async function pushKind(id,kind,on){
  try{PUSH.st=await pushSend('kinds',{id,kinds:{[kind]:on}},'PUT')}catch(e){PUSH.err=String(e.message||e)}
  pushPaint();
}
async function pushTest(id,b){
  if(b)b.disabled=true;
  try{const d=await pushSend('test',{id});PUSH.st=d;
    toast(d.ok?'Sent. It should show in a moment.':d.error,{kind:d.ok?'ok':'err'})}
  catch(e){toast(String(e.message||e),{kind:'err'})}
  pushPaint();
}

/* ---- the card ---- */
function pushWhen(t){
  if(!t)return '';
  const s=Date.now()/1000-t;
  if(s<90)return 'just now';
  if(s<3600)return Math.round(s/60)+' minutes ago';
  if(s<86400){const h=Math.round(s/3600);return h===1?'an hour ago':h+' hours ago'}
  return new Date(t*1000).toLocaleDateString(undefined,{day:'numeric',month:'short'});
}
function pushTop(st,short){
  const card=(o,...kids)=>kCard({mark:{icon:'bell'},...o},...kids);
  if(st==='own')return card({title:'Turn these on from your phone',
    sub:'This is the machine’s own screen. Open Bento on your phone or another computer and turn notifications on there.'});
  if(st==='http'){
    const tail=typeof tailHttpPage==='function'&&tailHttpPage();
    return card({title:'Notifications need a secure address',
      sub:'This page came over plain http, and browsers only allow notifications over https. Tailscale, a Cloudflare tunnel or your own certificate gives you one.'},
      kBar({},tail?kBtn('Use the https address',e=>tailHttpsGo('/',e.currentTarget),{kind:'primary'})
        :kBtn('Open Remote access',()=>placeSys(1)(),{})));
  }
  if(st==='home'&&short)return;                       // the card above it says the same thing, with the button
  if(st==='home')return card({title:'Put Bento on your Home Screen first',
    sub:'An iPhone or iPad only lets an app on the Home Screen notify you. Tap Share, then Add to Home Screen, and open Bento from its icon. It needs iOS 16.4 or newer.'});
  if(st==='none')return card({title:'This browser can’t show them',
    sub:'It has no notification service. Chrome, Edge, Firefox and Safari do.'});
  if(st==='blocked')return card({title:'This browser is blocking them',
    sub:phoneStandalone()&&phoneIOS()?'Open the Settings app, then Notifications, then Bento, and allow them. Then come back here.'
      :'Open the site settings beside the address (the lock or the sliders), allow notifications, and load this page again.'});
  if(st==='on')return card({title:'On for this device',sub:'You hear from Bento when no page of it is open in front of you.',
    side:kChip('On','ok')},kBar({},kBtn('Send a test',e=>pushTest(PUSH.me,e.currentTarget)),
      short?kBtn('What it hears about',()=>placeSettings('channels','Notifications')(),{kind:'quiet'}):kBtn('Turn off',()=>pushOff(PUSH.me),{kind:'quiet'})));
  return card({title:'Hear from Bento when it’s closed',
    sub:'A step that needs your yes, today’s step, or long work that finished. The lock screen shows who asks, not the details.'},
    kBar({},kBtn(PUSH.busy?'Turning on…':'Turn on',pushOn,{kind:'primary',icon:'bell',disabled:PUSH.busy})));
}
function pushKindsOf(d){return PUSH.st.kinds.map(k=>kCheck(k.words,d.kinds[k.id],on=>pushKind(d.id,k.id,on)))}
function pushDevRow(d){
  const mine=d.id===PUSH.me;
  const sub=d.last_error||(d.last_sent?'Last notified '+pushWhen(d.last_sent):'Added '+pushWhen(d.added));
  const fold=kFold('What it hears about',{open:PUSH.open[d.id]!==undefined?PUSH.open[d.id]:mine},...pushKindsOf(d));
  fold.addEventListener('toggle',()=>{PUSH.open[d.id]=fold.open});
  return kCard({mark:{icon:/phone|pad|android/i.test(d.name)?'k_phone':'k_layout'},title:d.name,sub,
    side:mine?kChip('This device'):kBtn('Remove',()=>pushOff(d.id),{size:'sm',kind:'quiet'})},fold);
}
/* The card, in `host`. `short` is the phone's More tab: where this phone stands, with a door to the
   rest. A host is found again on every paint, because the page around it is drawn again. */
function pushCard(host,short){
  if(!host)return;
  short=short||host.getAttribute('data-push')==='short';
  host.setAttribute('data-push',short?'short':'');
  if(!PUSH.asked){host.replaceChildren(kInline(kText('Checking…')));pushLoad();return}
  // this one first: it is the one in your hand
  const st=pushStand(),devs=((PUSH.st&&PUSH.st.devices)||[]).slice().sort((a,b)=>(b.id===PUSH.me)-(a.id===PUSH.me));
  host.replaceChildren(kInline(pushTop(st,short),
    PUSH.err?kNote(PUSH.err,'warn'):null,
    short?null:devs.length?kSec({title:'Your devices',sub:'Each of these hears from Bento, about what you leave ticked.'},kStack(...devs.map(pushDevRow))):null));
}
function pushPaint(){document.querySelectorAll('[data-push]').forEach(h=>pushCard(h))}

/* ---- is anybody looking? ----
   Said over the socket when the page is shown or hidden, and every half minute while it is
   shown, so a closed laptop stops counting by itself. The machine's own screen is never hidden,
   so there it counts as looked at only for a few minutes after somebody touched it. */
function pushLooking(){
  if(document.visibilityState==='hidden')return false;
  return !pushOwnScreen()||Date.now()-PUSH.used<PUSH_IDLE_MS;
}
function pushTell(){
  if(typeof ws==='undefined'||!ws||ws.readyState!==1)return;
  const v=pushLooking();
  if(!v&&PUSH.told===false)return;              // hidden is said once
  PUSH.told=v;
  try{ws.send(JSON.stringify({type:'seen',visible:v,device:PUSH.me}))}catch(e){}
}
document.addEventListener('visibilitychange',()=>pushTell());
['pointerdown','keydown','touchstart'].forEach(t=>addEventListener(t,()=>{
  const was=Date.now()-PUSH.used;PUSH.used=Date.now();if(was>PUSH_IDLE_MS)pushTell()},{passive:true,capture:true}));
setInterval(()=>pushTell(),PUSH_BEAT_MS);

/* ---- a tapped notice opens its place ----
   `open` is "kind:name", from the worker or from the address. A closed list: anybody can type
   an address, and a name that isn't there opens its app and nothing else. */
var PUSH_GO={
  approval:id=>{let n=0;const go=()=>{if(APPROVALS[id])return approvalReveal(id);
    if(++n<12)return setTimeout(go,400);              // the socket brings the card a moment after the page
    const rest=Object.keys(APPROVALS);if(rest.length)approvalReveal(rest[0]);else toast('That one was already settled. Nothing is waiting for you.')};go()},
  brief:id=>{if(id&&typeof stageOpenRef==='function')stageOpenRef('brief:'+id);else openApp('brief')},
  goal:id=>{if(id&&typeof goalOpen==='function')goalOpen(id);else openApp('goals')},
  chat:id=>{openApp('chat');if(id)setTimeout(()=>openConv(id),250)},
  app:id=>{if(APPS['ua_'+id])openApp('ua_'+id);else openApp('studio')},
  studio:()=>openApp('studio'),
  project:n=>{openApp('projects');if(n)projOpen(n)},
  mission:n=>{if(n)jobStudio(n);else openApp('jobs')},
  security:()=>placeSettings('permissions','Security')()
};
function pushGo(open){
  open=String(open||'');
  const i=open.indexOf(':'),kind=i<0?'':open.slice(0,i),name=open.slice(i+1,i+121);
  if(!Object.prototype.hasOwnProperty.call(PUSH_GO,kind)||!/^[\p{L}\p{N}_ .,@&'()-]*$/u.test(name))return;
  try{PUSH_GO[kind](name)}catch(e){}
}
function pushOpenParam(){
  let n='';
  try{n=new URLSearchParams(location.search).get('n')||''}catch(e){return}
  if(!n)return;
  try{history.replaceState(history.state,'',location.pathname+location.hash)}catch(e){}
  setTimeout(()=>pushGo(n),900);
}
if('serviceWorker' in navigator&&navigator.serviceWorker)navigator.serviceWorker.addEventListener('message',e=>{
  if(e.data&&e.data.type==='push-open')pushGo(e.data.open)});
addEventListener('load',()=>{pushOpenParam();
  // which device this page is, so a notice is never repeated on the phone that just answered it
  setTimeout(()=>{pushSub().then(async s=>{if(s){PUSH.me=await pushId(s.endpoint);PUSH.told=null;pushTell();if(pushWasOn()&&!PUSH.asked)pushLoad()}}).catch(()=>{})},3000)});
