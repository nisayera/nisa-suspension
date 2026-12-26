// Offline-Fähigkeit: erst das Netz versuchen (damit Updates ankommen), sonst den Zwischenspeicher nehmen. Im WLAN des Loggers gibt es
// kein Internet, Anfragen laufen dort lange ins Leere. Deshalb nach 2 s ohne Antwort die gespeicherte Seite zeigen.
const V = 'nisa-suspension-v21';
const FILES = [
  './', 'index.html', 'app.js', 'core.js', 'manifest.webmanifest',
  'icons/icon.svg', 'icons/icon-192.png', 'icons/icon-512.png', 'icons/apple-touch-icon.png',
  'fonts/barlow-latin-400-normal.woff2', 'fonts/barlow-latin-500-normal.woff2', 'fonts/barlow-latin-600-normal.woff2',
  'fonts/barlow-condensed-latin-600-normal.woff2', 'fonts/barlow-condensed-latin-700-normal.woff2'
];
self.addEventListener('install', e => e.waitUntil(caches.open(V).then(c => c.addAll(FILES)).then(() => self.skipWaiting())));
self.addEventListener('activate', e => e.waitUntil(
  caches.keys().then(ks => Promise.all(ks.filter(k => k !== V).map(k => caches.delete(k)))).then(() => self.clients.claim())));
let lahmBis = 0;                                         // eben kam nichts an: die nächsten Anfragen warten nicht noch einmal
self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET' || new URL(req.url).origin !== location.origin) return;
  const da = () => caches.match(req, { ignoreSearch: true });
  const netz = fetch(req).then(res => {
    if (res.ok) { const copy = res.clone(); caches.open(V).then(c => c.put(req, copy)); }
    return res;
  });
  e.waitUntil(netz.catch(() => {}));
  e.respondWith(new Promise((gut, schlecht) => {
    const uhr = setTimeout(() => { lahmBis = Date.now() + 20000; da().then(m => m && gut(m)); }, Date.now() < lahmBis ? 100 : 2000);
    netz.then(r => { clearTimeout(uhr); lahmBis = 0; gut(r); }, err => { clearTimeout(uhr); da().then(m => m || (req.mode === 'navigate' ? caches.match('index.html') : null)).then(m => m ? gut(m) : schlecht(err)); });
  }));
});
