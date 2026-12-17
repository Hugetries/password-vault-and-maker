const C='pwvault-v24',FILES=['./','index.html','app.js','vendor/qrcode.js','manifest.json','icon-192.png','icon-512.png','fonts/manrope-400.woff2','fonts/manrope-500.woff2','fonts/manrope-700.woff2','fonts/manrope-800.woff2','fonts/jetbrains-mono-500.woff2'];
self.addEventListener('install',e=>{e.waitUntil(caches.open(C).then(c=>c.addAll(FILES)));self.skipWaiting()});
self.addEventListener('activate',e=>{e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(x=>x!==C).map(x=>caches.delete(x)))));self.clients.claim()});
self.addEventListener('fetch',e=>{
  const u=new URL(e.request.url);
  const mine=u.origin===location.origin;
  if(e.request.method!=='GET'||!mine)return; // never touch GitHub API or anything else
  e.respondWith(fetch(e.request).then(r=>{const cp=r.clone();caches.open(C).then(c=>c.put(e.request,cp));return r}).catch(()=>caches.match(e.request,{ignoreSearch:true})));
});
