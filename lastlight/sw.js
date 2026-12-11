const cacheName='lastlight-sample-02';
const files=['./','./index.html','./app.webmanifest','./punjab.webp','./icon-192.png','./icon-512.png'];
self.addEventListener('install',e=>e.waitUntil(caches.open(cacheName).then(c=>c.addAll(files))));
self.addEventListener('activate',e=>e.waitUntil(self.clients.claim()));
self.addEventListener('fetch',e=>{
 if(e.request.method==='GET' && files.some(f=>new URL(f,self.registration.scope).href===e.request.url))
   e.respondWith(caches.open(cacheName).then(c=>c.match(e.request)).then(r=>r||fetch(e.request)));
});
