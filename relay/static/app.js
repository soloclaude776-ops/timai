"use strict";
// App del celular de Timai Print (PWA). Habla con el relay por /api y /ws/app.

const $ = (s) => document.querySelector(s);
const el = (tag, props = {}, ...hijos) => {
  const n = Object.assign(document.createElement(tag), props);
  for (const h of hijos) if (h != null) n.append(h);
  return n;
};
const guardado = {
  get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
  set(k, v) { try { v == null ? localStorage.removeItem(k) : localStorage.setItem(k, v); } catch (e) {} },
};

// Viene de «Mi cuenta» en timaitec.com con la sesión ya abierta: #token=…
(function () {
  const m = location.hash.match(/(?:^#|&)token=([A-Za-z0-9_\-]+)/);
  if (m) { guardado.set("token", m[1]); history.replaceState(null, "", location.pathname + location.search); }
})();

const st = { token: guardado.get("token"), cuenta: null, equipos: [], equipo: null, estados: {}, ws: null,
             pendientes: {}, camara: false, pregunta: {}, vapid: null };

// ------------------------------------------------------------------ API
async function api(ruta, opciones = {}) {
  const h = { ...(opciones.headers || {}) };
  if (st.token) h.Authorization = `Bearer ${st.token}`;
  const r = await fetch(ruta, { ...opciones, headers: h });
  const j = await r.json().catch(() => ({}));
  if (r.status === 401 && st.token) { salir(); throw new Error("Tu sesión venció."); }
  if (!r.ok) throw new Error(j.detail || j.texto || r.statusText);
  return j;
}
const post = (ruta, cuerpo) => api(ruta, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(cuerpo || {}) });

function aviso(texto, nivel = "info") {
  const n = el("div", { className: `aviso ${nivel}`, textContent: texto });
  $("#avisos").append(n);
  setTimeout(() => n.remove(), nivel === "error" ? 9000 : 5000);
}

function mostrar(vista) {
  for (const v of ["login", "pago", "app"]) $(`#v-${v}`).hidden = v !== vista;
}

// ------------------------------------------------------------------ login
$("#f-login").onsubmit = async (ev) => {
  ev.preventDefault();
  $("#l-error").textContent = "";
  try {
    const r = await post("/api/entrar", { email: $("#l-email").value, clave: $("#l-clave").value });
    st.token = r.token; guardado.set("token", r.token);
    $("#l-clave").value = "";
    iniciar();
  } catch (e) { $("#l-error").textContent = e.message; }
};
function salir() {
  if (st.token) fetch("/api/logout", { method: "POST", headers: { Authorization: `Bearer ${st.token}` } }).catch(() => {});
  st.token = null; guardado.set("token", null);
  if (st.ws) { st.ws.onclose = null; st.ws.close(); }
  mostrar("login");
}
document.querySelectorAll("[data-salir]").forEach((b) => (b.onclick = salir));

// ------------------------------------------------------------------ cuenta / pago
function pintarCuenta(c) {
  st.cuenta = c;
  $("#m-admin").hidden = !c.es_admin;
  if (!c.puede_usar) {
    const p = c.pago || {};
    $("#p-precio").textContent = `${p.moneda || "USD"} ${p.precio || "20"}`;
    $("#p-datos").textContent = p.datos_bancarios || "Pedile los datos de pago al administrador.";
    $("#p-whatsapp").hidden = !p.whatsapp_url;
    if (p.whatsapp_url) $("#p-whatsapp").href = p.whatsapp_url;
    $("#p-cuenta").textContent = `Tu cuenta: ${c.email}.`;
    mostrar("pago");
    return false;
  }
  const b = $("#banner-vence");
  b.hidden = !c.por_vencer;
  if (c.por_vencer) {
    b.replaceChildren(`Tu suscripción vence en ${c.dias_restantes} día${c.dias_restantes === 1 ? "" : "s"} (${c.pagado_hasta}). `);
    if (c.pago?.whatsapp_url) b.append(el("a", { href: c.pago.whatsapp_url, target: "_blank", rel: "noopener", textContent: "Renovar por WhatsApp" }));
  }
  mostrar("app");
  return true;
}
$("#p-actualizar").onclick = () => iniciar();

// ------------------------------------------------------------------ websocket
function conectar() {
  const proto = location.protocol === "https:" ? "wss" : "ws";
  const ws = new WebSocket(`${proto}://${location.host}/ws/app?token=${encodeURIComponent(st.token)}`);
  st.ws = ws;
  ws.onmessage = (ev) => {
    const m = JSON.parse(ev.data);
    if (m.tipo === "hola") { pintarCuenta(m.cuenta); pintarEquipos(m.equipos); procesarUrl(); }
    else if (m.tipo === "equipos") pintarEquipos(m.equipos);
    else if (m.tipo === "cuenta") pintarCuenta(m.cuenta);
    else if (m.tipo === "estado") { st.estados[m.equipo] = m.datos; if (m.equipo === st.equipo) pintarEstado(m.datos); }
    else if (m.tipo === "cuadro" && m.equipo === st.equipo && st.camara) {
      $("#cam").src = `data:image/jpeg;base64,${m.jpeg}`; $("#cam").hidden = false; $("#cam-vacia").hidden = true;
    } else if (m.tipo === "respuesta") { st.pendientes[m.id]?.(m.resultado); delete st.pendientes[m.id]; }
    else if (m.tipo === "evento") alEvento(m.equipo, m.evento, m.datos);
    else if (m.tipo === "error") { aviso(m.texto, "error"); if (/Sesi/.test(m.texto)) salir(); }
  };
  ws.onclose = () => { pintarPildora(false, "Reconectando…"); setTimeout(() => st.token && conectar(), 2500); };
}
setInterval(() => st.ws?.readyState === 1 && st.ws.send(JSON.stringify({ tipo: "ping" })), 25000);

function comando(accion, args = {}) {
  return new Promise((ok) => {
    if (!st.ws || st.ws.readyState !== 1 || !st.equipo) return ok({ ok: false, texto: "Sin conexión." });
    const id = Math.random().toString(36).slice(2);
    st.pendientes[id] = ok;
    st.ws.send(JSON.stringify({ tipo: "comando", equipo: st.equipo, id, accion, args }));
    setTimeout(() => { if (st.pendientes[id]) { delete st.pendientes[id]; ok({ ok: false, texto: "No hubo respuesta." }); } }, 130000);
  });
}

// ------------------------------------------------------------------ equipos
function pintarEquipos(lista) {
  st.equipos = lista;
  const sel = $("#sel-equipo");
  sel.replaceChildren(...lista.map((e) => el("option", { value: e.id, textContent: e.nombre + (e.conectado ? "" : " (apagada)") })));
  $("#sin-equipos").hidden = lista.length > 0;
  if (!lista.find((e) => e.id === st.equipo)) st.equipo = lista.find((e) => e.conectado)?.id || lista[0]?.id || null;
  if (st.equipo) sel.value = st.equipo;
  for (const e of lista) if (e.estado) st.estados[e.id] = e.estado;
  elegirEquipo(st.equipo);
}
$("#sel-equipo").onchange = (e) => elegirEquipo(Number(e.target.value));
function elegirEquipo(id) {
  if (st.camara) alternarCamara(false);
  st.equipo = id;
  const eq = st.equipos.find((e) => e.id === id);
  if (!eq) { pintarPildora(false, "Sin impresora"); return; }
  pintarEstado(st.estados[id] || null, eq.conectado);
}

// ------------------------------------------------------------------ estado
function pintarPildora(ok, texto) {
  $("#pildora").className = `pildora ${ok ? "ok" : ""}`;
  $("#pildora span").textContent = texto;
}
const grados = (a, b) => (a == null ? "—" : `${Math.round(a)}°` + (b ? `/${Math.round(b)}°` : ""));
function pintarEstado(e, pcConectada = true) {
  const eq = st.equipos.find((x) => x.id === st.equipo);
  const online = eq?.conectado && pcConectada;
  if (!online) pintarPildora(false, "PC apagada");
  else pintarPildora(!!e?.conectada, e?.conectada ? "En línea" : "Impresora desconectada");
  if (!e) { $("#e-archivo").textContent = online ? "Esperando datos…" : "La PC con Timai Print está apagada"; return; }
  const ocupada = ["RUNNING", "PAUSE", "PREPARE"].includes(e.estado);
  $("#e-archivo").textContent = e.archivo && ocupada ? e.archivo.replace(/\.gcode(\.3mf)?$/, "") : (eq?.nombre || "Impresora");
  $("#e-texto").textContent = e.estado_texto;
  $("#e-etapa").textContent = e.etapa || "";
  $("#e-barra").style.width = `${e.progreso}%`;
  $("#e-pct").textContent = `${e.progreso}%`;
  $("#e-capa").textContent = e.capas_total ? `Capa ${e.capa}/${e.capas_total}` : "";
  const h = Math.floor(e.minutos_restantes / 60), m = e.minutos_restantes % 60;
  $("#e-resta").textContent = ocupada && e.minutos_restantes ? `Faltan ${h ? h + " h " : ""}${m} min` : "";
  $("#e-boq").textContent = grados(e.boquilla, e.boquilla_objetivo);
  $("#e-cama").textContent = grados(e.cama, e.cama_objetivo);
  $("#b-luz").textContent = e.luz === "on" ? "Apagar" : "Prender";
  $("#b-pausar").disabled = !["RUNNING", "PREPARE"].includes(e.estado);
  $("#b-reanudar").disabled = e.estado !== "PAUSE";
  $("#b-cancelar").disabled = !ocupada;
  pintarAMS(e.ams || []);
  if ("pregunta_retiro" in e) pintarRetiro(e.pregunta_retiro);
}
function pintarAMS(bandejas) {
  const c = $("#ams");
  c.replaceChildren();
  if (!bandejas.length) { c.append(el("p", { className: "tenue", textContent: "Sin datos del AMS." })); return; }
  for (const b of bandejas) {
    const mu = el("span", { className: "muestra" + (b.vacia ? " vacia" : "") });
    if (b.color && !b.vacia) mu.style.background = b.color;
    c.append(el("div", { className: "bandeja" + (b.en_uso ? " en-uso" : "") }, mu,
      el("div", {}, el("b", { textContent: b.vacia ? "Vacía" : b.tipo }), el("small", { textContent: b.nombre }))));
  }
}

// ------------------------------------------------------------------ controles
async function hacer(accion, args) {
  const r = await comando(accion, args);
  aviso(r.texto || (r.ok ? "Listo." : "No se pudo."), r.ok ? "ok" : "error");
  return r;
}
$("#b-pausar").onclick = () => hacer("pausar");
$("#b-reanudar").onclick = () => hacer("reanudar");
$("#b-cancelar").onclick = () => confirm("¿Cancelar la impresión? No se puede deshacer.") && hacer("cancelar");
$("#b-luz").onclick = () => hacer("luz", { prender: st.estados[st.equipo]?.luz !== "on" });

// ------------------------------------------------------------------ cámara
function alternarCamara(activar = !st.camara) {
  st.camara = activar;
  st.ws?.readyState === 1 && st.equipo && st.ws.send(JSON.stringify({ tipo: "camara", equipo: st.equipo, activa: activar }));
  $("#b-camara").textContent = activar ? "Apagar" : "Ver en vivo";
  if (!activar) { $("#cam").hidden = true; $("#cam-vacia").hidden = false; $("#cam-vacia").textContent = "Tocá «Ver en vivo»."; }
  else $("#cam-vacia").textContent = "Conectando con la cámara…";
}
$("#b-camara").onclick = () => alternarCamara();
document.addEventListener("visibilitychange", () => { if (document.hidden && st.camara) alternarCamara(false); });

// ------------------------------------------------------------------ ¿la saco?
function pintarRetiro(p) {
  st.pregunta[st.equipo] = p;
  $("#retiro").hidden = !p;
  if (!p) return;
  $("#retiro-texto").textContent = p.texto || "Terminó la pieza. ¿La saco?";
  $("#retiro-sub").textContent = p.programado_para
    ? `Programado para las ${new Date(p.programado_para * 1000).toLocaleTimeString("es-AR", { hour: "2-digit", minute: "2-digit" })}` : "";
}
document.querySelectorAll("[data-retiro]").forEach((b) => b.addEventListener("click", (ev) => {
  if (ev.target.tagName === "INPUT") return;
  responderRetiro(b.dataset.retiro);
}));
async function responderRetiro(respuesta) {
  const r = await hacer("retiro", { respuesta, minutos: Number($("#retiro-min").value) || 10 });
  if (r.ok) pintarRetiro(null);
}
function alEvento(eid, evento, datos) {
  if (evento === "pregunta_retiro" && eid === st.equipo) {
    pintarRetiro(datos);
    if (datos && Voz.activo) Voz.hablar(datos.texto);
  } else if (evento === "aviso" && eid === st.equipo) aviso(datos.texto, datos.nivel);
  else if (evento === "impresion_fin" && eid === st.equipo && Voz.activo) Voz.hablar(`Terminó ${datos.nombre}`);
}

// Al abrir desde una notificación: ?equipo=3&retiro=1&accion=si
function procesarUrl() {
  const q = new URLSearchParams(location.search);
  const eid = Number(q.get("equipo"));
  if (eid && st.equipos.find((e) => e.id === eid)) { st.equipo = eid; $("#sel-equipo").value = eid; elegirEquipo(eid); }
  const accion = q.get("accion");
  if (q.get("retiro") && ["si", "no", "luego"].includes(accion)) responderRetiro(accion);
  if (q.toString()) history.replaceState(null, "", "/");
}

// ------------------------------------------------------------------ imprimir
async function confirmarYReintentar(primera, reintentar) {
  let r = await primera();
  for (let i = 0; i < 2 && !r.ok; i++) {
    if (r.texto?.startsWith("PIEZA_EN_CAMA")) {
      if (!confirm("Parece que la pieza anterior sigue en la cama. ¿Ya la sacaste?")) return { ok: false, texto: "No imprimo." };
      r = await reintentar({ forzar: true });
    } else if (r.texto?.startsWith("FILAMENTO")) {
      if (!confirm(r.texto.replace(/^FILAMENTO: /, "") + " ¿Imprimo igual?")) return { ok: false, texto: "No imprimo." };
      r = await reintentar({ forzar_filamento: true });
    } else break;
  }
  return r;
}
$("#archivo").onchange = async (ev) => {
  const f = ev.target.files[0];
  ev.target.value = "";
  if (!f || !st.equipo) return;
  if (!confirm(`¿Mandar a imprimir «${f.name}»?`)) return;
  const datos = await f.arrayBuffer();
  const subir = (extra = {}) => {
    $("#subiendo").hidden = false; $("#subiendo").textContent = `Subiendo «${f.name}»…`;
    const q = new URLSearchParams({ nombre: f.name, ...extra });
    return api(`/api/equipos/${st.equipo}/archivo?${q}`, { method: "POST", body: datos }).catch((e) => ({ ok: false, texto: e.message }));
  };
  const r = await confirmarYReintentar(() => subir(), subir);
  $("#subiendo").hidden = true;
  aviso(r.texto, r.ok ? "ok" : "error");
};
$("#b-archivos").onclick = async () => {
  const l = $("#lista-archivos");
  if (!l.hidden) { l.hidden = true; return; }
  l.hidden = false; l.replaceChildren(el("li", { className: "tenue", textContent: "Leyendo la tarjeta…" }));
  const r = await comando("listar_archivos");
  l.replaceChildren();
  if (!r.ok) { l.append(el("li", { className: "tenue", textContent: r.texto })); return; }
  for (const nombre of r.datos.archivos) {
    const b = el("button", { className: "btn chico", textContent: "Imprimir" });
    b.onclick = async () => {
      if (!confirm(`¿Imprimir «${nombre}»?`)) return;
      b.disabled = true;
      const r2 = await confirmarYReintentar(() => comando("imprimir_archivo", { nombre }),
                                            (extra) => comando("imprimir_archivo", { nombre, ...extra }));
      b.disabled = false;
      aviso(r2.texto, r2.ok ? "ok" : "error");
    };
    l.append(el("li", {}, el("span", { textContent: nombre.replace(/\.gcode\.3mf$/, "") }), b));
  }
};

// ------------------------------------------------------------------ chat + voz
function mensaje(quien, texto) {
  const m = el("div", { className: `msj ${quien}`, textContent: texto });
  $("#chat").append(m); $("#chat").scrollTop = $("#chat").scrollHeight;
  return m;
}
async function enviarChat(texto, porVoz) {
  mensaje("yo", texto);
  const p = mensaje("timai", "…");
  const r = await comando("chat", { texto });
  p.textContent = r.texto || "Listo.";
  if (r.confirmar) {
    let si;
    if (porVoz) {
      await Voz.hablar(r.texto);
      const t = await Voz.escuchar().catch(() => "");
      if (t) mensaje("yo", t);
      si = Voz.esSi(t);
    } else si = confirm(r.texto);
    const x = si ? await confirmarYReintentar(() => comando(r.confirmar.accion, r.confirmar.args),
                                              (extra) => comando(r.confirmar.accion, { ...r.confirmar.args, ...extra }))
                 : { texto: "Ok, no hago nada." };
    mensaje("timai", x.texto);
    if (porVoz) Voz.hablar(x.texto);
    return;
  }
  if (porVoz) Voz.hablar(r.datos?.makerworld ? r.texto.split("\n").pop() : r.texto);
  const mw = r.datos?.makerworld;
  if (mw) {
    const g = el("div", { className: "modelos" });
    for (const mo of mw.modelos.slice(0, 8)) g.append(el("a", { className: "modelo", href: mo.enlace, target: "_blank", rel: "noopener" },
      el("img", { src: mo.imagen, alt: "", loading: "lazy" }), el("span", { textContent: mo.titulo })));
    if (mw.modelos.length) p.append(g);
    p.append(el("div", { className: "fila" }, el("a", { href: mw.enlace, target: "_blank", rel: "noopener", textContent: "Ver en MakerWorld →" })));
  }
}
$("#f-chat").onsubmit = (ev) => {
  ev.preventDefault();
  const t = $("#chat-texto").value.trim();
  if (!t) return;
  $("#chat-texto").value = "";
  enviarChat(t, false);
};
Voz.alEstado((e) => $("#b-mic").classList.toggle("escuchando", e === "escuchando"));
$("#b-mic").onclick = async () => {
  try {
    Voz.activarHabla();
    const t = await Voz.escuchar();
    if (t) enviarChat(t, true); else aviso("No escuché nada.", "alerta");
  } catch (e) { aviso(e.message, "error"); }
};
mensaje("timai", "¡Hola! Tocá el micrófono y decime «¿cómo va?», «pausá» o «buscá un soporte para auriculares».");

// ------------------------------------------------------------------ menú, notificaciones, instalar
$("#b-menu").onclick = (e) => { e.stopPropagation(); $("#menu").hidden = !$("#menu").hidden; };
document.addEventListener("click", (e) => { if (!$("#menu").contains(e.target)) $("#menu").hidden = true; });

function b64aBytes(b64) {
  const s = atob((b64 + "===".slice((b64.length + 3) % 4)).replace(/-/g, "+").replace(/_/g, "/"));
  return Uint8Array.from(s, (c) => c.charCodeAt(0));
}
async function activarNotificaciones(silencioso = false) {
  try {
    if (!("serviceWorker" in navigator) || !("PushManager" in window)) {
      if (!silencioso) aviso(esIOS() ? "En iPhone primero agregá Timai Print a la pantalla de inicio y abrilo desde ahí." : "Este navegador no soporta notificaciones.", "alerta");
      return;
    }
    const permiso = silencioso ? Notification.permission : await Notification.requestPermission();
    if (permiso !== "granted") { if (!silencioso) aviso("No se activaron las notificaciones.", "alerta"); return; }
    const reg = await navigator.serviceWorker.ready;
    let sub = await reg.pushManager.getSubscription();
    if (!sub) sub = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: b64aBytes(st.vapid) });
    await post("/api/push/suscribir", sub.toJSON());
    if (!silencioso) aviso("Notificaciones activadas.", "ok");
    $("#m-notif").textContent = "Notificaciones activadas ✓";
  } catch (e) { if (!silencioso) aviso(`No pude activar las notificaciones: ${e.message}`, "error"); }
}
$("#m-notif").onclick = () => activarNotificaciones(false);
$("#m-probar").onclick = async () => { const r = await post("/api/push/probar"); aviso(r.ok ? "Notificación enviada." : "No hay celulares suscriptos: activá las notificaciones.", r.ok ? "ok" : "alerta"); };

const esIOS = () => /iphone|ipad|ipod/i.test(navigator.userAgent);
const instalada = () => matchMedia("(display-mode: standalone)").matches || navigator.standalone;
let promptInstalar = null;
window.addEventListener("beforeinstallprompt", (e) => { e.preventDefault(); promptInstalar = e; mostrarBannerInstalar(); });
function mostrarBannerInstalar() {
  if (instalada()) return;
  const b = $("#banner-instalar");
  b.hidden = false;
  b.textContent = esIOS()
    ? "Para instalarla: tocá Compartir ⬆️ y después «Agregar a inicio». Así también te llegan las notificaciones."
    : "Instalá Timai Print en tu celular: menú → «Instalar en el celular».";
}
$("#m-instalar").onclick = async () => {
  if (promptInstalar) { promptInstalar.prompt(); await promptInstalar.userChoice; promptInstalar = null; $("#banner-instalar").hidden = true; }
  else mostrarBannerInstalar();
};

// ------------------------------------------------------------------ arranque
async function iniciar() {
  if (!st.token) { mostrar("login"); return; }
  try {
    const r = await api("/api/cuenta");
    st.vapid = r.vapid;
    if (!pintarCuenta(r.cuenta)) return;
    pintarEquipos(r.equipos);
    if (!st.ws || st.ws.readyState > 1) conectar();
    if ("Notification" in window && Notification.permission === "granted") activarNotificaciones(true);
    else if (!instalada() && esIOS()) mostrarBannerInstalar();
  } catch (e) {
    if (st.token) aviso(e.message, "error");
  }
}
if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => {});
iniciar();
