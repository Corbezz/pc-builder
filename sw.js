// Fa funzionare l'app anche offline: la pagina viene salvata, i prezzi si scaricano freschi quando c'è rete.
const CACHE = "pcbuilder-v2";
const FILES = ["./", "./index.html", "./manifest.webmanifest", "./icone/icona-192.png", "./icone/icona-512.png"];
self.addEventListener("install", e => { e.waitUntil(caches.open(CACHE).then(c => c.addAll(FILES))); self.skipWaiting(); });
self.addEventListener("activate", e => {
  e.waitUntil(caches.keys().then(k => Promise.all(k.filter(x => x !== CACHE).map(x => caches.delete(x)))));
  self.clients.claim();
});
self.addEventListener("fetch", e => {
  const u = new URL(e.request.url);
  if (e.request.method !== "GET" || u.origin !== location.origin) return; // prezzi, Supabase, immagini: sempre dalla rete
  e.respondWith(fetch(e.request).then(r => {
    const copia = r.clone(); caches.open(CACHE).then(c => c.put(e.request, copia)); return r;
  }).catch(() => caches.match(e.request).then(r => r || caches.match("./index.html"))));
});
