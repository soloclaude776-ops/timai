// Deja a Timai abrir sin internet y recibe los avisos.
const VERSION = "8d6bb9ab", CACHE = `timai-${VERSION}`;
const BASE = ["/", "/estilo.css?v=8d6bb9ab", "/visual.css?v=8d6bb9ab", "/celular.css?v=8d6bb9ab", "/tema.js?v=8d6bb9ab", "/ojos.js?v=8d6bb9ab", "/voz.js?v=8d6bb9ab", "/entrada.js?v=8d6bb9ab", "/mate.js?v=8d6bb9ab", "/base.js?v=8d6bb9ab", "/exportar.js?v=8d6bb9ab", "/correr.js?v=8d6bb9ab", "/hablada.js?v=8d6bb9ab", "/visual.js?v=8d6bb9ab", "/revisar.js?v=8d6bb9ab", "/botones.js?v=8d6bb9ab", "/panel.js?v=8d6bb9ab","/partes.js?v=8d6bb9ab",
  "/charla.js?v=8d6bb9ab", "/inicio.js?v=8d6bb9ab", "/tareas.js?v=8d6bb9ab", "/fotos.js?v=8d6bb9ab", "/curriculum.js?v=8d6bb9ab", "/curriculum.css?v=8d6bb9ab", "/ayuda.js?v=8d6bb9ab", "/local.js?v=8d6bb9ab", "/copia.js?v=8d6bb9ab", "/impresora.js?v=8d6bb9ab", "/app.js?v=8d6bb9ab", "/vigia.js?v=8d6bb9ab", "/icono.svg?v=5", "/icono-192.png", "/manifest.webmanifest", "/ejemplos/lista.json"];

self.addEventListener("install", (e) => { e.waitUntil(caches.open(CACHE).then((c) => c.addAll(BASE)).then(() => self.skipWaiting())); });
self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim()));
});
// «Compartir con Timai» desde otra app: queda en el celular hasta que la app lo toma (app.js).
async function guardarCompartido(pedido) {
  try {
    const d = await pedido.formData(), c = await caches.open(CACHE), fs = d.getAll("archivos").filter((f) => f.size).slice(0, 8);
    const texto = [...new Set(["titulo", "texto", "enlace"].map((k) => String(d.get(k) || "").trim()).filter(Boolean))].filter((t, i, l) => !l.some((x, j) => j !== i && x.includes(t))).join("\n").slice(0, 8000);
    await c.put("/compartido/datos", new Response(JSON.stringify({ texto, archivos: fs.map((f) => f.name || "archivo") })));
    await Promise.all(fs.map((f, i) => c.put(`/compartido/${i}`, new Response(f, { headers: { "Content-Type": f.type || "application/octet-stream" } }))));
  } catch (_) {}
  return Response.redirect("/?compartido=1", 303);
}
// Primero la red, para tener siempre lo último; si no hay, lo guardado.
self.addEventListener("fetch", (e) => {
  const u = new URL(e.request.url);
  if (e.request.method === "POST" && u.origin === location.origin && u.pathname === "/compartir") return e.respondWith(guardarCompartido(e.request));
  if (e.request.method !== "GET" || u.origin !== location.origin || /^\/(api|ws|admin)/.test(u.pathname)) return;
  e.respondWith(fetch(e.request).then((r) => {
    if (r.ok && !u.search.includes("token")) { const copia = r.clone(); caches.open(CACHE).then((c) => c.put(e.request.mode === "navigate" ? "/" : e.request, copia)); }
    return r;
  }).catch(async () => (await caches.match(e.request)) || (e.request.mode === "navigate" ? caches.match("/") : Response.error())));
});

self.addEventListener("push", (e) => {
  let d = {};
  try { d = e.data.json(); } catch (_) { d = { cuerpo: e.data ? e.data.text() : "" }; }
  e.waitUntil(self.registration.showNotification(d.titulo || "Timai", {
    body: d.cuerpo || "", icon: "/icono-192.png", badge: "/icono-192.png", tag: d.etiqueta || undefined, renotify: !!d.etiqueta,
    requireInteraction: (d.acciones || []).length > 0, actions: d.acciones || [], data: { url: d.url || "/" }, vibrate: [120, 60, 120],
  }));
});
self.addEventListener("notificationclick", (e) => {
  e.notification.close();
  const u = new URL(e.notification.data?.url || "/", location.origin);
  if (e.action) u.searchParams.set("accion", e.action);
  e.waitUntil(self.clients.matchAll({ type: "window", includeUncontrolled: true }).then((cs) => {
    for (const c of cs) if ("focus" in c && !new URL(c.url).pathname.startsWith("/admin")) return c.navigate(u.href).then((x) => (x || c).focus());
    return self.clients.openWindow(u.href);
  }));
});
