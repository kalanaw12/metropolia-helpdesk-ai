// Minimal service worker: makes the app installable and keeps the static files on the phone.
// Pages and chat answers always come from the network (never cached: they can be personal or stale).
const CACHE = "helpdesk-static-v1";
const STATIC = [
  "/static/style.css",
  "/static/app.js",
  "/static/fonts/schibsted-grotesk-latin-wght.woff2",
  "/static/icons/icon-192.png",
];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE).then((c) => c.addAll(STATIC)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  if (event.request.method !== "GET" || url.origin !== location.origin) return;
  if (url.pathname.startsWith("/static/")) {
    // Static files: cache first, refresh in the background.
    event.respondWith(
      caches.open(CACHE).then((cache) =>
        cache.match(event.request).then((hit) => {
          const fresh = fetch(event.request).then((res) => { if (res.ok) cache.put(event.request, res.clone()); return res; });
          return hit || fresh;
        })
      )
    );
    return;
  }
  if (event.request.mode === "navigate") {
    // Pages: network only, with a short offline message when there is no connection.
    event.respondWith(
      fetch(event.request).catch(() => new Response(
        "<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>" +
        "<title>Offline</title><body style='font-family:system-ui;padding:24px;color:#363e3c'>" +
        "<h1>You are offline</h1><p>Helpdesk AI needs a connection. Try again when you are back online.</p>",
        { headers: { "Content-Type": "text/html; charset=utf-8" } }))
    );
  }
});
