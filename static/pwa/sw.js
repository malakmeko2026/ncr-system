const CACHE = 'ncr-pwa-v2';
const STATIC_ASSETS = [
    '/static/pwa/manifest.json',
    '/static/pwa/icon-192.png',
    '/static/pwa/icon-512.png',
];

self.addEventListener('install', (e) => {
    self.skipWaiting();
    e.waitUntil(
        caches.open(CACHE).then((cache) => cache.addAll(STATIC_ASSETS))
    );
});

self.addEventListener('fetch', (e) => {
    const isPage = e.request.mode === 'navigate';
    e.respondWith(
        caches.match(e.request).then((cached) => {
            if (isPage) {
                return fetch(e.request)
                    .then((response) => {
                        if (response && response.status === 200) {
                            const clone = response.clone();
                            caches.open(CACHE).then((cache) => cache.put(e.request, clone));
                        }
                        return response;
                    })
                    .catch(() => cached || new Response('Offline', { status: 503 }));
            }
            const fetchPromise = fetch(e.request).then((response) => {
                if (response && response.status === 200) {
                    const clone = response.clone();
                    caches.open(CACHE).then((cache) => cache.put(e.request, clone));
                }
                return response;
            }).catch(() => cached);
            return cached || fetchPromise;
        })
    );
});

self.addEventListener('activate', (e) => {
    e.waitUntil(
        Promise.all([
            self.clients.claim(),
            caches.keys().then((keys) => Promise.all(
                keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))
            ))
        ])
    );
});
