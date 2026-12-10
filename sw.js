// Cache de l'appli : la page s'ouvre même hors connexion, les prix restent toujours en direct.
const CACHE = 'carburants-v1';
const SHELL = ['./', 'index.html', 'manifest.webmanifest', 'icon-192.png', 'icon-512.png', 'icon-180.png'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});

self.addEventListener('fetch', e => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET') return;
  // Prix en direct, cartes et services de localisation : toujours le réseau.
  if (/economie\.gouv\.fr|geo\.api\.gouv\.fr|tile\.openstreetmap\.org|etat\.json/.test(url.href)) return;
  // Page, historique et bibliothèques : réseau d'abord, cache si hors ligne.
  e.respondWith(
    fetch(e.request).then(res => {
      if (res.ok && (url.origin === location.origin || /cdnjs|fonts\.g|githubusercontent/.test(url.host))) {
        const copy = res.clone();
        caches.open(CACHE).then(c => c.put(e.request, copy));
      }
      return res;
    }).catch(() => caches.match(e.request))
  );
});
