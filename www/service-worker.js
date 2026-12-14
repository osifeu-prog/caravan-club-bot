const CACHE_NAME = 'caravan-club-v2';
const urlsToCache = ['/webapp/', '/webapp/index.html', '/webapp/manifest.json', '/webapp/icon-192.png', '/webapp/icon-512.png'];
self.addEventListener('install', event => {
  event.waitUntil(caches.open(CACHE_NAME).then(cache => cache.addAll(urlsToCache)));
});
self.addEventListener('fetch', event => {
  event.respondWith(caches.match(event.request).then(r => r || fetch(event.request)));
});
