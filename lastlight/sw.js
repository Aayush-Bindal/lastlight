const cacheName='saanjh-feedback-24';
const files=['./','./index.html','./app.webmanifest','./punjab.webp','./icon-192.png','./icon-512.png',
  './app.mjs','./model.mjs','./weather.mjs','./outlook.mjs','./feedback.mjs',
  './experimental.mjs','./experimental-data.mjs',
  './sunset-in-delhi.html','./sunset-in-mumbai.html','./sunset-in-bengaluru.html'];
self.addEventListener('install',e=>e.waitUntil(caches.open(cacheName).then(c=>c.addAll(files))));
self.addEventListener('activate',e=>e.waitUntil((async()=>{
  const old = (await caches.keys()).filter(name =>
    name !== cacheName && /^(lastlight|saanjh)-[a-z-]+-\d+$/.test(name));
  await Promise.all(old.map(name=>caches.delete(name)));
  await self.clients.claim();
})()));
self.addEventListener('fetch',e=>{
 const url = new URL(e.request.url);
 if (e.request.mode === 'navigate' && url.searchParams.has('city')) url.search = '';
 if(e.request.method==='GET' && files.some(f=>new URL(f,self.registration.scope).href===url.href))
   e.respondWith(caches.open(cacheName).then(c=>c.match(url.href)).then(r=>r||fetch(e.request)));
});
