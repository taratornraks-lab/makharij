/* Service worker
   · pages: fresh from the internet first, saved copy when offline (updates show at once)
   · teacher audio: served straight from the phone's storage (cache "tajweed-audio-v1"),
     cut into the byte ranges that iPhone's player asks for. The page never holds audio data,
     which is what used to freeze iPhones. Clips not saved yet come from the internet.
   · the audio cache is never deleted here, so updates do not wipe downloaded clips. */
const CACHE="tajweed-v5",ACACHE="tajweed-audio-v1";
const CORE=["./","./index.html","./manifest.webmanifest","./icons/icon-192.png","./icons/icon-512.png","./icons/apple-touch-icon.png","./icons/madrasah-logo.png","./audio/manifest.js",
 "./img/bg.jpg","./img/bg-g.jpg","./img/o-arch.png","./img/o-corner.png","./img/o-star8.png","./img/o-moon.png","./img/o-book.png","./img/o-fleur.png","./img/o-mandala.png","./img/o-swirl.png","./img/o-cal1.png","./img/o-plaque.png"];
self.addEventListener("install",e=>{e.waitUntil(caches.open(CACHE).then(c=>Promise.all(CORE.map(u=>c.add(u).catch(()=>{})))));self.skipWaiting()});
self.addEventListener("activate",e=>{e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>/^tajweed-v\d+$/.test(k)&&k!==CACHE).map(k=>caches.delete(k)))).then(()=>self.clients.claim()))});
async function audio(req){
  const hit=await caches.open(ACACHE).then(c=>c.match(req.url));
  if(!hit)return fetch(req);                                   /* not saved yet: internet */
  const range=req.headers.get("range");
  const blob=await hit.blob(),size=blob.size;
  const head={"Content-Type":"audio/mpeg","Accept-Ranges":"bytes"};
  if(!range)return new Response(blob,{status:200,headers:{...head,"Content-Length":String(size)}});
  const m=/bytes=(\d*)-(\d*)/.exec(range)||[];let a,b;
  if(m[1]===""&&m[2]){a=Math.max(0,size-+m[2]);b=size-1}else{a=+m[1]||0;b=m[2]?Math.min(+m[2],size-1):size-1}
  if(a>=size)return new Response(null,{status:416,headers:{"Content-Range":`bytes */${size}`}});
  return new Response(blob.slice(a,b+1),{status:206,headers:{...head,"Content-Range":`bytes ${a}-${b}/${size}`,"Content-Length":String(b-a+1)}});
}
self.addEventListener("fetch",e=>{
  const r=e.request,u=new URL(r.url);
  if(r.method!=="GET"||u.origin!==location.origin)return;     /* other sites: normal network */
  if(/\.(mp3|m4a|ogg|wav)$/i.test(u.pathname)){e.respondWith(audio(r).catch(()=>fetch(r)));return}
  e.respondWith(fetch(r).then(res=>{if(res.ok){const cp=res.clone();caches.open(CACHE).then(c=>c.put(r,cp))}return res}).catch(()=>caches.match(r,{ignoreSearch:true}).then(m=>m||caches.match("./index.html"))));
});
