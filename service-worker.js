const CACHE_NAME = 'caravan-club-v3';
const urlsToCache = ['/', '/index.html', '/manifest.json', '/webapp/icon-192.png', '/webapp/icon-512.png'];
self.addEventListener('install', e => { e.waitUntil(caches.open(CACHE_NAME).then(c => c.addAll(urlsToCache))); });
self.addEventListener('fetch', e => { e.respondWith(caches.match(e.request).then(r => r || fetch(e.request))); });
