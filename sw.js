/* Service worker: lets phones install the site as an app and open it offline.
   Pages are fetched fresh from the internet first (so updates show at once);
   the saved copy is used only when there is no connection.
   Teacher audio is kept separately by the page itself (cache "tajweed-audio-v1")
   and is NEVER deleted here, so an update does not wipe downloaded clips. */
const CACHE="tajweed-v4";
const CORE=["./","./index.html","./manifest.webmanifest","./icons/icon-192.png","./icons/icon-512.png","./icons/apple-touch-icon.png","./icons/madrasah-logo.png","./audio/manifest.js",
 "./img/bg.jpg","./img/bg-g.jpg","./img/o-arch.png","./img/o-corner.png","./img/o-star8.png","./img/o-moon.png","./img/o-book.png","./img/o-fleur.png","./img/o-mandala.png","./img/o-swirl.png","./img/o-cal1.png","./img/o-plaque.png"];
self.addEventListener("install",e=>{e.waitUntil(caches.open(CACHE).then(c=>Promise.all(CORE.map(u=>c.add(u).catch(()=>{})))));self.skipWaiting()});
self.addEventListener("activate",e=>{e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>/^tajweed-v\d+$/.test(k)&&k!==CACHE).map(k=>caches.delete(k)))));self.clients.claim()});
self.addEventListener("fetch",e=>{
  const r=e.request,u=new URL(r.url);
  if(r.method!=="GET"||u.origin!==location.origin||/\.(mp3|m4a|ogg|wav)$/i.test(u.pathname))return;   /* audio & other sites: handled by the page */
  e.respondWith(fetch(r).then(res=>{if(res.ok){const cp=res.clone();caches.open(CACHE).then(c=>c.put(r,cp))}return res}).catch(()=>caches.match(r,{ignoreSearch:true}).then(m=>m||caches.match("./index.html"))));
});
