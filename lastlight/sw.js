const cacheName='saanjh-glow-18';
const files=['./','./index.html','./app.webmanifest','./punjab.webp','./icon-192.png','./icon-512.png',
  './app.mjs','./model.mjs','./weather.mjs','./feedback.mjs'];
self.addEventListener('install',e=>e.waitUntil(caches.open(cacheName).then(c=>c.addAll(files))));
self.addEventListener('activate',e=>e.waitUntil(Promise.all([
  self.clients.claim(),
  caches.delete('lastlight-sample-02'), caches.delete('lastlight-live-02'), caches.delete('lastlight-history-03'),
  caches.delete('lastlight-history-04'), caches.delete('lastlight-location-05'),
  caches.delete('lastlight-location-06'), caches.delete('lastlight-location-07'),
  caches.delete('lastlight-location-08'), caches.delete('lastlight-location-09'),
  caches.delete('lastlight-location-10'), caches.delete('saanjh-feedback-11'),
  caches.delete('saanjh-favourites-14'), caches.delete('saanjh-search-12'), caches.delete('saanjh-heights-13'),
  caches.delete('saanjh-wide-15'),
  caches.delete('saanjh-rating-date-16'),
  caches.delete('saanjh-sharing-17'),
])));
self.addEventListener('fetch',e=>{
 if(e.request.method==='GET' && files.some(f=>new URL(f,self.registration.scope).href===e.request.url))
   e.respondWith(caches.open(cacheName).then(c=>c.match(e.request)).then(r=>r||fetch(e.request)));
});
