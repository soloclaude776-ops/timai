// Service worker de Timai Print: funciona sin conexión (pantalla base) y recibe notificaciones push.
const CACHE = "timai-v6";
const BASE = ["/", "/index.html", "/estilo.css?v=1", "/app.js?v=1", "/voz.js?v=1", "/icono.svg", "/icono-192.png", "/manifest.webmanifest"];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(BASE)).then(() => self.skipWaiting()));
});
self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
    .then(() => self.clients.claim()));
});
// Red primero (para tener siempre la última versión); si no hay red, lo guardado.
self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.pathname.startsWith("/api/") || url.pathname.startsWith("/ws/")) return;
  e.respondWith(fetch(e.request).then((r) => {
    if (r.ok && url.origin === location.origin) { const copia = r.clone(); caches.open(CACHE).then((c) => c.put(e.request, copia)); }
    return r;
  }).catch(() => caches.match(e.request).then((r) => r || caches.match("/"))));
});

self.addEventListener("push", (e) => {
  let d = {};
  try { d = e.data.json(); } catch (_) { d = { titulo: "Timai Print", cuerpo: e.data ? e.data.text() : "" }; }
  e.waitUntil(self.registration.showNotification(d.titulo || "Timai Print", {
    body: d.cuerpo || "",
    icon: "/icono-192.png",
    badge: "/icono-192.png",
    tag: d.etiqueta || undefined,
    renotify: !!d.etiqueta,
    requireInteraction: (d.acciones || []).length > 0,
    actions: d.acciones || [],
    data: { url: d.url || "/" },
    vibrate: [120, 60, 120],
  }));
});

self.addEventListener("notificationclick", (e) => {
  e.notification.close();
  let url = e.notification.data?.url || "/";
  if (e.action) url += (url.includes("?") ? "&" : "?") + "accion=" + encodeURIComponent(e.action);
  e.waitUntil(self.clients.matchAll({ type: "window", includeUncontrolled: true }).then((cs) => {
    for (const c of cs) if ("focus" in c) { c.navigate(url); return c.focus(); }
    return self.clients.openWindow(url);
  }));
});
