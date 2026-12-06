// Service worker: makes the app installable, keeps static files on the phone, shows an offline page
// and Web Push notifications. Pages and chat answers always come from the network (they can be
// personal or stale), so only static files and the offline page are cached.
const CACHE = "helpdesk-static-v11";
const OFFLINE = "/offline";
const STATIC = [
  "/static/style.css",
  "/static/app.js",
  "/static/fonts/schibsted-grotesk-latin-wght.woff2",
  "/static/icons/icon-192.png",
  OFFLINE,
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
    // Pages: network only; the offline page when there is no connection.
    event.respondWith(fetch(event.request).catch(() => caches.match(OFFLINE)));
  }
});

// Web Push: staff replied, a status changed or a deadline is near.
self.addEventListener("push", (event) => {
  let data = { title: "Helpdesk AI", body: "", url: "/" };
  try { data = Object.assign(data, event.data ? event.data.json() : {}); } catch (e) { /* plain text */ }
  event.waitUntil(self.registration.showNotification(data.title, {
    body: data.body, icon: "/static/icons/icon-192.png", badge: "/static/icons/favicon-32.png",
    data: { url: data.url || "/" }, tag: data.url || "helpdesk",
  }));
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  const target = new URL(event.notification.data && event.notification.data.url || "/", self.location.origin).href;
  event.waitUntil(clients.matchAll({ type: "window", includeUncontrolled: true }).then((list) => {
    for (const c of list) { if (c.url === target && "focus" in c) return c.focus(); }
    return clients.openWindow(target);
  }));
});
