/* Bento's service worker. Two jobs. When this machine can't be reached, an installed
   Bento opens on a screen that says so and keeps trying, in place of the browser's
   own error page (where nothing of ours runs, so nothing could retry). And it shows the
   notices this machine sends to this one browser (agentos/webpush.py), and opens Bento
   where a tapped one says.

   It caches NOTHING of yours: no page, no API answer, no file. The page is behind the
   sign-in, changes with every update, and a cached copy of it would be an old page
   talking to a new server. Only the offline screen and the icon on it are kept.

   A notice is words only, already decided by the machine. Every push shows something: a
   browser takes the permission away from a site that wakes up and says nothing. A new one
   with the same tag replaces the last, so a phone never holds a pile of them. */
const KEEP='bento-offline-v1';
const FILES=['/offline.html','/assets/icon-192.png'];

self.addEventListener('install',e=>{
  e.waitUntil(caches.open(KEEP).then(c=>c.addAll(FILES)).then(()=>self.skipWaiting()));
});
self.addEventListener('activate',e=>{
  e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k!==KEEP).map(k=>caches.delete(k))))
    .then(()=>self.clients.claim()));
});
self.addEventListener('fetch',e=>{
  const r=e.request;
  // only a page being opened; every other request goes to the network untouched
  if(r.method!=='GET'||r.mode!=='navigate')return;
  e.respondWith(fetch(r).catch(()=>caches.match('/offline.html')
    .then(hit=>hit||new Response('Bento can\'t be reached.',{status:503,headers:{'Content-Type':'text/plain'}}))));
});

self.addEventListener('push',e=>{
  let n={};
  try{n=e.data?e.data.json():{}}catch(err){}
  const say=v=>typeof v==='string'?v.slice(0,300):'';
  e.waitUntil(self.registration.showNotification(say(n.title)||'Bento',{
    body:say(n.body)||'Something in Bento is waiting for you.',
    tag:say(n.tag)||'bento',renotify:!n.quiet,silent:!!n.quiet,
    icon:'/assets/icon-192.png',badge:'/assets/icon-192.png',
    data:{open:say(n.open)}}));
});
/* A tap opens Bento where the notice points, in the window that is already open when there
   is one. `open` is "kind:name" and the page checks it against its own closed list of places
   (pushGo): nothing here is an address. */
self.addEventListener('notificationclick',e=>{
  e.notification.close();
  const open=(e.notification.data&&e.notification.data.open)||'';
  e.waitUntil(self.clients.matchAll({type:'window',includeUncontrolled:true}).then(cs=>{
    const c=cs.find(x=>x.visibilityState==='visible')||cs[0];
    if(!c)return self.clients.openWindow('/'+(open?'?n='+encodeURIComponent(open):''));
    c.postMessage({type:'push-open',open});
    return c.focus();
  }));
});
