"use strict";
// Timai en el celular (se instala desde el navegador). El chat, las tareas y la vista previa son los mismos archivos que usa la PC:
// ver herramientas/compartir.py. Acá va lo propio del teléfono: entrar, moverse, avisos y conexión.

app.celular = true;
app.config = { asistente: { ciudad: recordado.get("ciudad") || "" }, voz: {} };
const ABAJO = [["chat", "Chat", "chat"], ["creaciones", "Creaciones", "chispa"], ["tareas", "Tareas", "reloj"], ["mas", "Más", "puntos"]];

// Entrar por timaitec.com (con Google, o con la sesión que ya tengas ahí). Se va con la huella de un secreto y vuelve con un código de un
// solo uso: la llave de la cuenta nunca viaja en un enlace.
let opcionesEntrar = { google: "", web: "https://timaitec.com" };
async function irALaWeb(google) {
  const azar = (n) => btoa(String.fromCharCode(...crypto.getRandomValues(new Uint8Array(n)))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  const p = { secreto: azar(32), estado: azar(16), hasta: Date.now() + 600000 }, h = new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(p.secreto)));
  recordado.set("entrando", JSON.stringify(p));
  location.assign(`${opcionesEntrar.web}/cuenta#celular=1&reto=${btoa(String.fromCharCode(...h)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "")}&estado=${p.estado}${google ? "&google=1" : ""}`);
}
async function volverDeLaWeb() {
  const q = new URLSearchParams(location.search), codigo = q.get("codigo"), estado = q.get("estado");
  if (!codigo) return;
  history.replaceState(null, "", "/");
  const p = JSON.parse(recordado.get("entrando") || "null");
  recordado.set("entrando", null);
  if (!p || p.estado !== estado || Date.now() > p.hasta) { if (sesion.token) return; throw new Error("Esa entrada ya venció. Probá de nuevo."); }
  const r = await post("/api/celular/canje", { secreto: p.secreto, codigo });
  sesion.token = r.token; recordado.set("token", r.token);
}

// ------------------------------------------------------------------ moverse
function cabecera(titulo, bajada, ...acciones) {
  return el("header", { className: "vista-titulo" }, el("div", {}, el("h1", { textContent: titulo }), bajada ? el("p", { className: "tenue", textContent: bajada }) : null), acciones.length ? el("div", { className: "fila" }, acciones) : null);
}
function ir(hash) { if (location.hash === hash) enrutar(); else location.hash = hash; }
function enrutar() {
  if ($("#movil").hidden) return;
  let [nombre, ...resto] = location.hash.replace(/^#\/?/, "").split("/").map((x) => { try { return decodeURIComponent(x); } catch { return x; } });
  if (nombre === "ajustes") { nombre = "mas"; if (resto[0] !== "memoria") resto = []; }
  if (!Object.hasOwn(Vistas, nombre)) { nombre = "chat"; resto = []; }
  $$(".menu").forEach((m) => m.remove());
  try { vistaActual?.salir?.(); } catch (e) { console.error(e); }
  app.vista = nombre;
  const raiz = el("div", { className: `vista v-${nombre}` });
  $("#vista").replaceChildren(raiz);
  $("#vista").scrollTop = 0;
  vistaActual = Vistas[nombre].montar(raiz, resto) || {};
  marcarNav(); pintarTira();
}
addEventListener("hashchange", enrutar);
function marcarNav() {
  const en = ["impresora", "charlas"].includes(app.vista) ? { impresora: "mas", charlas: "chat" }[app.vista] : app.vista;
  $$("#abajo a").forEach((a) => a.setAttribute("aria-current", String(a.dataset.id === en)));
}
function marcarTareas(n) { const m = $("#abajo a[data-id=tareas] b"); if (m) { m.hidden = !n; m.textContent = n; } }
const mirarTareas = () => api("/api/tareas").then((d) => marcarTareas(d.resultados.filter((r) => !r.leido && !r.pendiente).length)).catch(() => {});
$("#abajo").append(...ABAJO.map(([id, t, i]) => el("a", { href: id === "chat" ? "#/" : `#/${id}`, data: { id } }, icono(i, 22), el("span", { textContent: t }), id === "tareas" ? el("b", { hidden: true }) : null)));
$("#tope-botones").append(botonIcono("lupa", "Tus charlas", () => ir("#/charlas")), botonIcono("mas", "Charla nueva", () => ir("#/")));
// La página abierta ocupa toda la pantalla: «atrás» la cierra en vez de salir de la charla.
const alAbrirPanel = PanelVista.prototype.abrir, alCerrarPanel = PanelVista.prototype.cerrar;
PanelVista.prototype.abrir = function (...a) { alAbrirPanel.apply(this, a); if (!history.state?.panel) history.pushState({ panel: true }, "", location.hash); };
PanelVista.prototype.cerrar = function () { alCerrarPanel.call(this); if (history.state?.panel) history.back(); };
addEventListener("popstate", () => { if (!history.state?.panel) vistaActual?.cerrarPanel?.(); });

// ------------------------------------------------------------------ tus charlas
Vistas.charlas = {
  montar(raiz) {
    const campo = el("input", { type: "search", placeholder: "Buscar en tus charlas", "aria-label": "Buscar", oninput: () => { clearTimeout(luego); luego = setTimeout(pintar, 180); } }), lista = el("div", { className: "charlas" });
    let luego, turno = 0;
    raiz.append(cabecera("Tus charlas"), campo, lista);
    async function pintar() {
      const q = campo.value.trim(), n = ++turno, cs = q ? await Local.buscar(q) : await Local.charlas();
      if (n !== turno) return;
      lista.replaceChildren(...cs.map((c) => { const mas = botonIcono("puntos", `Opciones de ${c.titulo}`, () => menuCharla(mas, c, pintar)); return el("div", { className: "charla-fila" }, el("a", { href: `#/chat/${c.id}`, onclick: () => { app.irA = q ? { charla: c.id, mensaje: c.mensaje } : null; } }, c.fijada ? icono("pin", 15) : null, el("span", {}, el("b", { textContent: c.titulo }), el("small", { textContent: c.pedazo || hace(c.tocado) }))), mas); }));
      if (!cs.length) lista.append(q ? el("p", { className: "tenue", textContent: "No encontré nada con eso." }) : vacio("chat", "Todavía no hay charlas", "Quedan guardadas acá, en este celular.", boton("Empezar una", () => ir("#/"), { clase: "btn primario" })));
    }
    pintar();
  },
};

// ------------------------------------------------------------------ creaciones: las páginas, los juegos y los dibujos que hiciste
Vistas.creaciones = {
  montar(raiz) {
    const lista = el("div", { className: "galeria" });
    raiz.append(cabecera("Creaciones", "Lo que hiciste con Timai. Tocá una para abrirla o seguir cambiándola."), lista);
    api("/api/paginas?limite=60").then(({ paginas }) => {
      if (!paginas.length) return lista.replaceWith(vacio("chispa", "Acá va a aparecer lo que hagas", "Pedí una página, un juego o un dibujo. O abrí una ya hecha y cambiala.", boton("Crear algo", () => ir("#/"), { clase: "btn primario" })));
      lista.append(...paginas.map((p) => el("a", { className: "obra", href: `#/chat/${p.charla}/ver` }, miniatura(p.codigo, p.lengua, esSVG(p.codigo, p.lengua) ? { ancho: 620, alto: 388 } : { ancho: 780, alto: 488 }), el("span", {}, el("b", { textContent: tituloPagina(p.codigo, p.lengua) }), el("small", { textContent: hace(p.creado) })))));
    }).catch((e) => lista.replaceWith(vacio("chispa", "No pude leer tus creaciones", e.message)));
  },
};

// ------------------------------------------------------------------ más
const esIOS = () => /iphone|ipad|ipod/i.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
const instalada = () => matchMedia("(display-mode: standalone)").matches || navigator.standalone;
let instalador = null;
addEventListener("beforeinstallprompt", (e) => { e.preventDefault(); instalador = e; vistaActual?.alEvento?.("instalar"); });
Vistas.mas = {
  montar(raiz, [seccion]) {
    if (seccion === "memoria") return masMemoria(raiz);
    if (seccion === "sobre-vos") return masSobreVos(raiz);
    if (seccion === "copia") return masCopia(raiz);
    const lista = el("div", { className: "opciones-mas" });
    const fila = (ico, titulo, nota, hacer) => el(typeof hacer === "string" ? "a" : "button", typeof hacer === "string" ? { href: hacer, ...(/^http/.test(hacer) ? { target: "_blank", rel: "noopener" } : {}) } : { type: "button", onclick: hacer }, icono(ico, 21), el("span", {}, el("b", { textContent: titulo }), nota ? el("small", { textContent: nota }) : null), icono("adelante", 16));
    const grupo = (titulo, ...filas) => el("section", {}, el("h2", { textContent: titulo }), el("div", { className: "grupo-mas" }, filas));
    function pintar() {
      const c = app.cuenta?.cuenta || {}, avisos = "Notification" in window && Notification.permission === "granted" && recordado.get("avisos"), eq = equipoActual();
      const temas = { auto: "Como el celular", claro: "Claro", oscuro: "Oscuro" };
      lista.replaceChildren(...[
        grupo("Timai", fila("foco", "Ayuda", "Qué le podés pedir, con ejemplos", "#/ayuda"), fila("imagen", "Fotos", "Achicarlas, sacarles el fondo o juntarlas en un PDF", "#/fotos"), fila("archivo", "Currículum", "Lo completás y lo bajás en PDF", "#/curriculum"), fila("libro", "Tarjetas para estudiar", "Pegás tu lista y te toma la lección", "https://timaitec.com/tarjetas-para-estudiar"), fila("persona", "Sobre vos", Local.sobreVos ? "Timai lo tiene en cuenta" : "Contale quién sos y cómo querés que te hable", "#/mas/sobre-vos"), fila("pin", "Lo que recuerda", Local.conMemoria ? "Mirá y borrá lo que anotó" : "Apagado", "#/mas/memoria"),
          fila("paleta", "Colores de la app", temas[Tema.elegido], () => { const k = Object.keys(temas); Tema.elegir(k[(k.indexOf(Tema.elegido) + 1) % 3]); colorDeBarra(); pintar(); })),
        grupo("Este celular", fila("bajar", "Copia de tus charlas", "Para no perderlas si cambiás de teléfono", "#/mas/copia"), fila("bandera", avisos ? "Avisos prendidos" : "Prender los avisos", avisos ? "Tocá para mandarte uno de prueba" : "Para enterarte cuando termina una tarea", avisos ? probarAvisos : () => activarAvisos().then(pintar)),
          instalada() ? null : fila("celular", "Instalar Timai", esIOS() ? "Compartir → «Agregar a inicio»" : "Queda con su ícono, como una app", instalar)),
        grupo("Tu PC", fila("monitor", eq ? eq.nombre : "Timai Desktop", eq ? (eq.conectado ? "Conectada" : "Apagada") : "Más lugar para diseñar y programar", "https://timaitec.com"), fila("impresora", "Impresora 3D", tieneImpresora(estadoActual()) ? estadoActual().estado_texto || "" : "Timai Print: opcional", "#/impresora")),
        grupo("Cuenta", fila("persona", c.email || "Mi cuenta", "Datos, contraseña y borrar la cuenta", "https://timaitec.com/cuenta.html"), c.es_admin ? fila("candado", "Panel de administrador", "", `${location.origin}/admin`) : null, fila("archivo", "Privacidad", "", "https://timaitec.com/privacidad.html"), fila("volver", "Cerrar sesión", "", cerrarSesion)),
      ]);
      $$(".grupo-mas", lista).forEach((g) => g.childElementCount || g.parentElement.remove());
    }
    raiz.append(cabecera("Más"), lista);
    pintar();
    return { alEvento(t) { if (["instalar", "equipos", "cuenta", "estado"].includes(t)) pintar(); } };
  },
};
const volverAMas = () => el("a", { className: "volver", href: "#/mas" }, icono("volver", 17), "Más");
function masSobreVos(raiz) {
  const t = el("textarea", { rows: 6, maxLength: 600, "aria-label": "Sobre vos", value: Local.sobreVos, placeholder: "Por ejemplo: tengo un taller de motos, me gustan las respuestas directas." });
  raiz.append(volverAMas(), cabecera("Sobre vos", "Timai lo lee en cada charla para contestarte mejor. Queda en este celular."), t, el("div", { className: "fila final" }, boton("Guardar", () => { Local.sobreVos = t.value.trim(); aviso("Guardado.", "ok"); ir("#/mas"); }, { clase: "btn primario" })));
}
function masMemoria(raiz) {
  const lista = el("ul", { className: "lista" }), llave = el("input", { type: "checkbox", checked: Local.conMemoria, onchange: () => { Local.conMemoria = llave.checked; } });
  const pintar = ({ memoria }) => lista.replaceChildren(...(memoria.length ? memoria.map((m) => el("li", {}, icono("pin", 16), el("span", { textContent: m.texto }), botonIcono("tacho", "Olvidar", () => intentar(async () => pintar(await post("/api/memoria", { olvidar: m.id })))))) : [el("li", { className: "tenue", textContent: "Todavía no anotó nada." })]));
  raiz.append(volverAMas(), cabecera("Lo que recuerda", "Cosas que le contaste y le sirven para otras charlas."), el("label", { className: "llave" }, el("span", {}, el("b", { textContent: "Recordar cosas de mis charlas" }), el("small", { className: "tenue", textContent: "Si la apagás, no anota ni usa nada." })), llave), lista);
  api("/api/memoria").then(pintar);
}
async function instalar() {
  if (instalador) { instalador.prompt(); await instalador.userChoice; instalador = null; vistaActual?.alEvento?.("instalar"); return; }
  dialogo({ titulo: "Instalar Timai", texto: esIOS() ? "En Safari, tocá el botón Compartir (el cuadrado con la flecha) y elegí «Agregar a inicio»." : "Abrí el menú del navegador (los tres puntos) y elegí «Instalar app» o «Agregar a la pantalla de inicio».", aceptar: "Entendido", cancelar: "" });
}
const colorDeBarra = () => $("meta[name=theme-color]").setAttribute("content", getComputedStyle(document.body).getPropertyValue("--fondo").trim());

// ------------------------------------------------------------------ avisos (notificaciones)
const aBytes = (b64) => Uint8Array.from(atob((b64 + "===".slice((b64.length + 3) % 4)).replace(/-/g, "+").replace(/_/g, "/")), (c) => c.charCodeAt(0));
async function activarAvisos(callado = false) {
  try {
    if (!("serviceWorker" in navigator) || !("PushManager" in window)) {
      if (!callado) aviso(esIOS() ? "En iPhone, primero instalá Timai: Compartir → «Agregar a inicio». Después abrila desde ahí." : "Este navegador no puede mostrar avisos.", "alerta");
      return false;
    }
    if ((callado ? Notification.permission : await Notification.requestPermission()) !== "granted") { if (!callado) aviso("No diste permiso. Se cambia en los ajustes del navegador.", "alerta"); return false; }
    const reg = await navigator.serviceWorker.ready, sub = (await reg.pushManager.getSubscription()) || (await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: aBytes(app.cuenta.vapid) }));
    await post("/api/push/suscribir", sub.toJSON());
    recordado.set("avisos", "1");
    if (!callado) aviso("Listo, los avisos llegan a este celular.", "ok");
    return true;
  } catch (e) { if (!callado) aviso(`No pude prender los avisos: ${e.message}`, "error"); return false; }
}
const probarAvisos = () => intentar(async () => { const r = await post("/api/push/probar"); aviso(r.ok ? "Mandado. Tiene que aparecer en unos segundos." : "No salió ninguno. Apagá y prendé los avisos.", r.ok ? "ok" : "alerta"); });
async function soltarAvisos() {
  const sub = await (await navigator.serviceWorker?.getRegistration())?.pushManager?.getSubscription();
  recordado.set("avisos", null);
  if (!sub) return;
  await post("/api/push/desuscribir", { endpoint: sub.endpoint }).catch(() => {});
  await sub.unsubscribe();
}

// ------------------------------------------------------------------ entrar y salir
function mostrarEntrada(texto) {
  maquina.ws && ((maquina.ws.onclose = null), maquina.ws.close(), (maquina.ws = null));
  $("#movil").hidden = true; $("#entrada").hidden = false; $("#en-forma").hidden = false; $("#en-pago").hidden = true;
  fetch("/api/entrar/opciones").then((r) => r.json()).then((o) => { opcionesEntrar = o; $("#en-google").hidden = !o.google || $("#en-forma").hidden; }).catch(() => {});
  $("#en-titulo").textContent = "Timai"; $("#en-texto").textContent = texto || "Pedí una idea y miralo hecho.";
}
function sesionVencida() { sesion.token = null; recordado.set("token", null); mostrarEntrada("Tu sesión venció. Entrá de nuevo: tus charlas siguen acá."); }
async function cerrarSesion() {
  if (!(await confirmar("¿Cerrar sesión?", "Las charlas y creaciones están guardadas solo en este celular, y se borran al salir. Para no perderlas, antes guardá una copia en Más.", "Salir y borrar", true))) return;
  await soltarAvisos().catch(() => {});
  await api("/api/logout", { method: "POST" }).catch(() => {});
  sesion.token = null; recordado.set("token", null); recordado.set("email", null);
  await Local.vaciar();
  vistaActual?.salir?.(); vistaActual = null; $("#vista").replaceChildren();
  Object.assign(maquina, { equipos: [], elegida: null, estados: {} });
  history.replaceState(null, "", "/");
  mostrarEntrada();
}
// Antes de pedirle el email a alguien, que pueda tocar algo hecho con Timai. Si la quiere cambiar, entra y se la encuentra abierta.
const porAbrir = (id) => { try { if (id === undefined) { const v = sessionStorage.getItem("probar"); sessionStorage.removeItem("probar"); return EJEMPLOS.some((e) => e[0] === v) ? v : null; } sessionStorage.setItem("probar", id); } catch (e) { return null; } };
function probarSinCuenta([id, titulo], desde) {
  const cerrar = () => { caja.remove(); removeEventListener("popstate", cerrar); removeEventListener("keydown", tecla); }, tecla = (e) => { if (e.key === "Escape") history.back(); };
  const x = botonIcono("cerrar", "Cerrar", () => { history.back(); desde.focus({ preventScroll: true }); });
  const caja = el("section", { className: "probando", role: "dialog", "aria-modal": "true", "aria-label": titulo }, el("div", {}, el("b", { textContent: titulo }), x), marco({ src: `ejemplos/${id}.html`, title: titulo }),
    el("div", {}, boton("Cambiarla a mi gusto", () => { porAbrir(id); history.back(); $("#en-texto").textContent = "Entrá, es gratis, y le pedís los cambios hablando."; $("#entrada").scrollTo({ top: 0 }); $("#en-email").focus(); }, { clase: "btn primario" })));
  history.pushState(null, "", location.href); addEventListener("popstate", cerrar); addEventListener("keydown", tecla);   // «atrás» del celular cierra la prueba, no Timai
  document.body.append(caja); x.focus();
}
$("#en-probar .galeria").append(...EJEMPLOS.slice(0, 4).map((e) => el("button", { type: "button", className: "obra", onclick: (ev) => probarSinCuenta(e, ev.currentTarget) }, el("img", { src: `ejemplos/${e[0]}.webp`, alt: "", loading: "lazy" }), el("span", {}, el("b", { textContent: e[1] }), el("small", { textContent: e[2] })))));
$("#en-google").append(botonGoogle(() => irALaWeb(true)));
$("#en-olvide").onclick = () => olvideClave(!$("#en-google").hidden);
$("#en-ver").onchange = (e) => { $("#en-clave").type = e.target.checked ? "text" : "password"; };
$("#en-forma").onsubmit = async (ev) => {
  ev.preventDefault();
  const b = $("#en-boton"), error = $("#en-error");
  b.disabled = true; b.textContent = "Entrando…"; error.hidden = true;
  try {
    const email = $("#en-email").value.trim();
    const r = await entrarOCrear(email, (crear) => post("/api/entrar", { email, clave: $("#en-clave").value, preguntar: !crear }));
    if (!r) return;
    sesion.token = r.token; recordado.set("token", r.token);
    $("#en-clave").value = "";
    await arrancar();
  } catch (e) { error.textContent = e.message; error.hidden = false; } finally { b.disabled = false; b.textContent = "Entrar"; }
};
function pintarCuenta(r) {
  app.cuenta = { ...app.cuenta, ...r };
  const c = app.cuenta.cuenta, p = c.pago || {}, b = $("#por-vencer");
  b.hidden = !c.por_vencer;
  if (c.por_vencer) b.replaceChildren(`Tu suscripción vence en ${c.dias_restantes} día${c.dias_restantes === 1 ? "" : "s"}. `, p.whatsapp_url ? el("a", { href: p.whatsapp_url, target: "_blank", rel: "noopener", textContent: "Renovar" }) : "");
  $("#entrada").hidden = c.puede_usar; $("#movil").hidden = !c.puede_usar;
  if (!c.puede_usar) {
    $("#en-forma").hidden = $("#en-google").hidden = true; $("#en-pago").hidden = false;
    $("#en-titulo").textContent = "Renová tu suscripción"; $("#en-texto").textContent = `Timai cuesta ${p.moneda || "USD"} ${p.precio || "20"} por mes. ${p.mercadopago ? "Pagás un mes y se activa solo. No es débito automático." : "Transferí y mandá el comprobante; se activa cuando lo confirmemos."} Si sos menor, que lo haga un adulto.`;
    $("#en-pago").replaceChildren(p.mercadopago ? boton("Pagar con Mercado Pago", () => intentar(async () => { location.href = (await post("/api/cobros/pagar")).url; }), { clase: "btn primario ancho" }) : "", p.mercadopago && !p.datos_bancarios ? "" : el("pre", { className: "datos-pago", textContent: p.datos_bancarios || "Pedile los datos de pago al administrador." }), p.whatsapp_url ? el("a", { className: "btn primario ancho", href: p.whatsapp_url, target: "_blank", rel: "noopener", textContent: "Enviar comprobante por WhatsApp" }) : "",
      boton("Ya me lo activaron", () => intentar(arrancar), { clase: "btn ancho" }), boton("Cerrar sesión", cerrarSesion, { clase: "btn ancho" }));
  }
  return c.puede_usar;
}

// ------------------------------------------------------------------ conexión en vivo
function repartir(tipo, datos) { try { vistaActual?.alEvento?.(tipo, datos); } catch (e) { console.error(e); } }
function conectar() {
  if (maquina.ws && maquina.ws.readyState < 2) return;
  const ws = (maquina.ws = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws/app?token=${encodeURIComponent(sesion.token)}`));
  ws.onmessage = (ev) => {
    const m = JSON.parse(ev.data);
    if (m.tipo === "hola" || m.tipo === "equipos") { if (m.cuenta) pintarCuenta({ cuenta: m.cuenta }); elegirEquipos(m.equipos); repartir("equipos"); if (m.tipo === "hola") desdeAviso(); }
    else if (m.tipo === "cuenta") { pintarCuenta({ cuenta: m.cuenta }); repartir("cuenta"); }
    else if (m.tipo === "estado") { maquina.estados[m.equipo] = m.datos; if (m.equipo === maquina.elegida) { pintarTira(); pintarRetiro(); repartir("estado"); } }
    else if (m.tipo === "cuadro") { if (m.equipo === maquina.elegida && maquina.camara) repartir("cuadro", m.jpeg); }
    else if (m.tipo === "respuesta") maquina.pendientes.get(m.id)?.(m.resultado);
    else if (m.tipo === "evento") { if (m.evento === "aviso") aviso(m.datos.texto, m.datos.nivel); else if (m.evento === "pregunta_retiro" && maquina.estados[m.equipo]) { maquina.estados[m.equipo].pregunta_retiro = m.datos; pintarRetiro(); } }
    else if (m.tipo === "tarea") { if (app.vista !== "tareas") mirarTareas(); repartir("tarea", m.resultado); }
    else if (m.tipo === "error") { if (/sesi/i.test(m.texto)) sesionVencida(); else aviso(m.texto, "error"); }
  };
  ws.onclose = () => { if (maquina.ws === ws) setTimeout(() => sesion.token && maquina.ws === ws && conectar(), document.hidden ? 15000 : 2500); };
}
setInterval(() => maquina.ws?.readyState === 1 && maquina.ws.send(JSON.stringify({ tipo: "ping" })), 25000);
const red = () => { $("#sin-red").hidden = navigator.onLine; };
addEventListener("online", red); addEventListener("offline", red); red();

// Al abrir desde un aviso: /?equipo=3&retiro=1&accion=si
function desdeAviso() {
  const q = new URLSearchParams(location.search), eid = +q.get("equipo"), que = q.get("accion");
  if (!q.toString()) return;
  history.replaceState(null, "", location.pathname + location.hash);
  if (maquina.equipos.some((e) => e.id === eid)) { maquina.elegida = eid; pintarTira(); pintarRetiro(); }
  if (q.get("retiro")) { ir("#/impresora"); if (["si", "no", "luego"].includes(que)) responderRetiro(que); }
}

// ------------------------------------------------------------------ lo que mandaron desde otra app, y el atajo para hablar
async function alEntrar() {
  const q = new URLSearchParams(location.search);
  if (!q.has("compartido") && !q.has("hablar")) return;
  history.replaceState(null, "", "/#/"); enrutar();
  if (q.has("hablar")) return confirmar("¿Charlamos?", "Te escucho y te contesto en voz alta, sin tocar nada.", "Empezar").then((si) => si && Hablada.abrir(vistaActual.hilo));
  const cs = (await caches.keys()).filter((k) => k.startsWith("timai-")), tomar = async (n) => { for (const k of cs) { const c = await caches.open(k), r = await c.match(`/compartido/${n}`); if (r) { await c.delete(`/compartido/${n}`); return r; } } };
  const d = await (await tomar("datos"))?.json();
  if (!d) return;
  const fs = [];
  for (const [i, nombre] of d.archivos.entries()) { const r = await tomar(i); if (r) fs.push(new File([await r.blob()], nombre, { type: r.headers.get("Content-Type") })); }
  if (d.texto) vistaActual.hilo.red.poner(d.texto);
  if (fs.length) { await funcionesListas; vistaActual.hilo.red.sumar(fs); }
}

// ------------------------------------------------------------------ arranque
let funcionesListas = Promise.resolve();
async function leerFunciones() {
  app.funciones = await api("/api/funciones");
  Voz.config({ servidor: !!app.funciones.voz });
  app.ia = { lista: !!app.funciones.ia_nube, nombre: "IA de Timai", imagenes: !!app.funciones.mira_fotos, admin: !!app.funciones.admin, nube: true };
  repartir("funciones");
}
async function arrancar() {
  await volverDeLaWeb();
  if (!sesion.token) {
    if (location.hash === "#entrar=1") { history.replaceState(null, "", "/"); await fetch("/api/entrar/opciones").then((r) => r.json()).then((o) => { opcionesEntrar = o; }).catch(() => {}); return irALaWeb(false); }
    return mostrarEntrada();
  }
  let r;
  try { r = await api("/api/cuenta"); recordado.set("email", r.cuenta.email); }
  catch (e) {
    if (!sesion.token) return;
    if (e.codigo || !recordado.get("email")) throw e;
    r = { cuenta: { email: recordado.get("email"), puede_usar: true }, equipos: [] };   // sin internet: se ven las charlas guardadas
  }
  app.cuenta = r;
  await Local.abrir(r.cuenta.email);
  if (!pintarCuenta(r)) return;
  app.ia = { lista: true, nombre: "IA de Timai", imagenes: false, admin: false };
  elegirEquipos(r.equipos); colorDeBarra(); enrutar(); conectar();
  funcionesListas = leerFunciones().catch(() => {}); mirarTareas();
  alEntrar().catch(() => {});
  const probada = porAbrir(); if (probada) intentar(async () => { const { charla } = await post(`/api/ejemplos/${probada}`); document.dispatchEvent(new CustomEvent("charlas")); ir(`#/chat/${charla}`); });
  if (recordado.get("avisos")) activarAvisos(true);
}
if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => {});
arrancar().catch((e) => { mostrarEntrada(e.message); });
