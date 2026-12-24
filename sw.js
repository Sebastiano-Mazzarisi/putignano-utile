// Service worker di Putignano Utile
// Strategia: rete prima (dati sempre freschi), copia in cache come riserva offline.
// Si tengono in cache SOLO i file del sito (cartella putignano-utile) senza "?…" nell'indirizzo:
// le richieste con "?t=…" (dati sempre nuovi, es. il testo dei menu letto dalle foto) e quelle di altre
// cartelle (es. /Menu/) vanno solo in rete. Prima ogni ricerca salvava una copia nuova: la memoria del
// telefono si riempiva e alcune ricerche (es. nei menu) potevano non funzionare.
const CACHE = "putignano-utile-v152";
const FILE_BASE = ["./", "index.html", "manifest.json", "icona-pu-192.png", "icona-pu-512.png", "apple-touch-icon-pu.png", "favicon-pu-32.png", "qr-sito.png", "veterinari.json", "defibrillatori.json", "medici.json", "elettrico.json", "icona-pdf.png", "titolo-pu.woff2", "logo-marchio.png"];
const CARTELLA = new URL("./", self.location).pathname;   // es. /putignano-utile/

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
  if (url.origin !== self.location.origin) return;      // meteo e link esterni: nessuna cache
  if (!url.pathname.startsWith(CARTELLA)) return;       // altre app dello stesso sito (es. Menu): nessuna cache
  const daTenere = !url.search || url.pathname.endsWith("dati.json");
  const chiave = url.pathname.endsWith("dati.json") ? "dati.json" : (daTenere ? req : null);

  // La pagina e i programmi si chiedono sempre al sito ("no-cache": se non sono cambiati risponde solo "uguale"). Senza, GitHub
  // autorizza il telefono a tenere la copia vecchia per 10 minuti e una versione nuova non si vede nemmeno ricaricando.
  const fresca = req.mode === "navigate" || /(\/|\.html|\.js|\.json)$/.test(url.pathname);

  e.respondWith(
    (fresca ? fetch(req.url, { cache: "no-cache", credentials: "same-origin" }) : fetch(req))
      .then((res) => {
        if (res.ok && chiave) {
          const copia = res.clone();
          caches.open(CACHE).then((c) => c.put(chiave, copia)).catch(() => {});
        }
        return res;
      })
      .catch(() =>
        caches.match(chiave || req, { ignoreSearch: !chiave })
          .then((r) => r || caches.match("index.html"))
      )
  );
});
