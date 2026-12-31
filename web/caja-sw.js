"use strict";
// La caja abre aunque no haya internet. Solo se ocupa de sus propios archivos: primero la red y, si no hay, lo guardado.
const GUARDA = "timai-caja-3", BASE = ["/caja", "/caja.css?v=3", "/caja.js?v=3", "/caja.webmanifest", "/icono.svg?v=5", "/icono-192.png"];
self.addEventListener("install", (e) => { self.skipWaiting(); e.waitUntil(caches.open(GUARDA).then((c) => c.addAll(BASE))); });
self.addEventListener("activate", (e) => e.waitUntil(caches.keys().then((l) => Promise.all(l.filter((k) => k.startsWith("timai-caja-") && k !== GUARDA).map((k) => caches.delete(k)))).then(() => self.clients.claim())));
self.addEventListener("fetch", (e) => {
  const u = new URL(e.request.url), ruta = u.pathname + u.search;
  if (e.request.method !== "GET" || u.origin !== location.origin || !(BASE.includes(ruta) || u.pathname === "/caja")) return;
  const clave = u.pathname === "/caja" ? "/caja" : ruta;
  e.respondWith(fetch(e.request).then((r) => { if (r.ok) { const x = r.clone(); caches.open(GUARDA).then((c) => c.put(clave, x)); } return r; }).catch(() => caches.match(clave)));
});
