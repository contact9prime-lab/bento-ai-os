/* Bento's service worker. One job: when this machine can't be reached, an installed
   Bento opens on a screen that says so and keeps trying, in place of the browser's
   own error page (where nothing of ours runs, so nothing could retry).

   It caches NOTHING of yours: no page, no API answer, no file. The page is behind the
   sign-in, changes with every update, and a cached copy of it would be an old page
   talking to a new server. Only the offline screen and the icon on it are kept.

   Push notifications will be handled here when they are built; today there are none. */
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
