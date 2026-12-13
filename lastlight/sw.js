const cacheName='saanjh-outlook-19';
const files=['./','./index.html','./app.webmanifest','./punjab.webp','./icon-192.png','./icon-512.png',
  './app.mjs','./model.mjs','./weather.mjs','./outlook.mjs','./feedback.mjs',
  './city.css','./city.mjs','./sunset-in-delhi.html','./sunset-in-mumbai.html','./sunset-in-patiala.html'];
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
  caches.delete('saanjh-glow-18'),
])));
self.addEventListener('fetch',e=>{
 const url = new URL(e.request.url);
 if (e.request.mode === 'navigate' && url.searchParams.has('city')) url.search = '';
 if(e.request.method==='GET' && files.some(f=>new URL(f,self.registration.scope).href===url.href))
   e.respondWith(caches.open(cacheName).then(c=>c.match(url.href)).then(r=>r||fetch(e.request)));
});
