const prefix='ibov-radar-', cacheName=prefix+'BUILD_ID';
const root=self.registration.scope;
const data=new URL('data/ibov_data.json',root).href;
const assets=['','index.html','manifest.webmanifest','icon-180.png','icon-192.png','icon-512.png','tailwind.js','chart.js','lucide.js'].map(p=>new URL(p,root).href);
self.addEventListener('install',e=>e.waitUntil((async()=>{
  const cache=await caches.open(cacheName);
  await cache.addAll([...assets,data].map(url=>new Request(url,{cache:'reload'})));
  await self.skipWaiting();
})()));
self.addEventListener('activate',e=>e.waitUntil((async()=>{
  for(const k of await caches.keys()) if(k.startsWith(prefix)&&k!==cacheName) await caches.delete(k);
  await self.clients.claim();
})()));
async function serve(request,key){
  const cache=await caches.open(cacheName);
  if(key===data){
    try{
      const response=await fetch(request,{cache:'no-store',signal:AbortSignal.timeout(12000)});
      if(!response.ok || !Object.keys((await response.clone().json()).stocks).length) throw Error();
      await cache.put(key,response.clone());
      return response;
    }catch{
      const local=await cache.match(key);
      if(!local) return Response.error();
      return new Response(local.body,{headers:{'Content-Type':'application/json','X-IBOV-Local':'1'}});
    }
  }
  if(key===root || key===root+'index.html'){
    try{
      const page=await fetch(request,{cache:'no-cache',signal:AbortSignal.timeout(6000)});
      if(page.ok) return page;
    }catch{}
  }
  return (await cache.match(key)) || fetch(request);
}
self.addEventListener('fetch',e=>{
  const key=e.request.url.split('?')[0];
  if(e.request.method==='GET' && (assets.includes(key)||key===data)) e.respondWith(serve(e.request,key));
});
