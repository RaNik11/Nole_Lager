const CACHE_NAME = "nole-lager-static-v2";

const CORE_ASSETS = [
    "/static/manifest.webmanifest",
    "/static/icons/nole-lager-192.png",
    "/static/icons/nole-lager-512.png",
];

self.addEventListener("install", (event) => {
    event.waitUntil(
        caches
            .open(CACHE_NAME)
            .then((cache) => cache.addAll(CORE_ASSETS))
    );

    self.skipWaiting();
});

self.addEventListener("activate", (event) => {
    event.waitUntil(
        caches.keys().then((names) =>
            Promise.all(
                names
                    .filter(
                        (name) =>
                            name.startsWith("nole-lager-")
                            && name !== CACHE_NAME
                    )
                    .map((name) => caches.delete(name))
            )
        )
    );

    self.clients.claim();
});

self.addEventListener("fetch", (event) => {
    const request = event.request;
    const url = new URL(request.url);

    if (
        request.method !== "GET"
        || url.origin !== self.location.origin
        || !url.pathname.startsWith("/static/")
    ) {
        return;
    }

    event.respondWith(
        fetch(request)
            .then((networkResponse) => {
                if (networkResponse.ok) {
                    const responseCopy =
                        networkResponse.clone();

                    caches
                        .open(CACHE_NAME)
                        .then((cache) => {
                            cache.put(
                                request,
                                responseCopy
                            );
                        });
                }

                return networkResponse;
            })
            .catch(() => caches.match(request))
    );
});