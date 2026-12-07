// Service worker di Putignano Utile
// Strategia: rete prima (dati sempre freschi), copia in cache come riserva offline.
const CACHE = "putignano-utile-v91";
const FILE_BASE = ["./", "index.html", "manifest.json", "icona-pu-192.png", "icona-pu-512.png", "apple-touch-icon-pu.png", "favicon-pu-32.png", "qr-sito.png", "veterinari.json", "medici.json", "elettrico.json", "icona-pdf.png", "titolo-pu.woff2", "logo-marchio.png", "icona-statistiche.png"];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(FILE_BASE)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys()
      .then((chiavi) => Promise.all(chiavi.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (e) => {
  const req = e.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return; // meteo e link esterni: nessuna cache

  e.respondWith(
    fetch(req)
      .then((res) => {
        if (res.ok) {
          const copia = res.clone();
          const chiave = url.pathname.endsWith("dati.json") ? "dati.json" : req;
          caches.open(CACHE).then((c) => c.put(chiave, copia));
        }
        return res;
      })
      .catch(() =>
        caches.match(url.pathname.endsWith("dati.json") ? "dati.json" : req)
          .then((r) => r || caches.match("index.html"))
      )
  );
});
