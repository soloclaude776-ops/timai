"use strict";
// Armazón de la ventana: menú, secciones, conexión en vivo, cuenta, voz y búsqueda rápida.

const MENU = [["chat", "Chat nuevo", "mas"], ["proyectos", "Proyectos", "proyectos"], ["codigo", "Código", "codigo"], ["diseno", "Diseño", "diseno"], ["fotos", "Fotos", "imagen"], ["curriculum", "Currículum", "archivo"], ["repaso", "Repaso", "libro"], ["piezas", "Piezas 3D", "cubo"], ["navegador", "Navegador", "globo"], ["tareas", "Tareas", "reloj"], ["conectores", "Conectores", "enchufe"], ["impresora", "Impresora 3D", "impresora"], ["dispositivos", "Dispositivos", "dispositivos"], ["lab", "Laboratorio", "lab"]];

function cabecera(titulo, bajada, ...acciones) {
  return el("header", { className: "vista-titulo" }, el("div", {}, el("h1", { textContent: titulo }), bajada ? el("p", { className: "tenue", textContent: bajada }) : null), acciones.length ? el("div", { className: "fila" }, acciones) : null);
}

// ------------------------------------------------------------------ secciones
function ir(hash) { if (location.hash === hash) enrutar(); else location.hash = hash; }
function enrutar() {
  let [nombre, ...resto] = location.hash.replace(/^#\/?/, "").split("/").map((x) => { try { return decodeURIComponent(x); } catch { return x; } });
  if (!Object.hasOwn(Vistas, nombre)) { nombre = "chat"; resto = []; }
  $$(".menu").forEach((m) => m.remove());
  try { vistaActual?.salir?.(); } catch (e) { console.error(e); }
  app.vista = nombre;
  const raiz = el("div", { className: `vista v-${nombre}` });
  $("#vista").replaceChildren(raiz);
  vistaActual = Vistas[nombre].montar(raiz, resto) || {};
  plegar();
  document.title = `${[...MENU, ...MENU_EMPRESA].find(([id]) => id === nombre)?.[1].replace(" nuevo", "") || (nombre === "ayuda" ? "Ayuda" : "Ajustes")} · Timai`;
  marcarNav();
}
addEventListener("hashchange", enrutar);
// El menú queda como lo dejaste; en Código y Diseño se angosta solo si la ventana no da para más.
function plegar() {
  let guardado = null;
  try { guardado = localStorage.getItem("plegado"); } catch (e) {}
  $("#app").classList.toggle("plegado", guardado === "1" || (innerWidth < 1400 && /^#\/(codigo|diseno|piezas)\/./.test(location.hash)));
}

function marcarNav() {
  const chat = location.hash.match(/^#\/chat\/(\w+)/)?.[1];
  $$("#nav a").forEach((a) => a.setAttribute("aria-current", String(a.dataset.id === (app.vista === "negocio" ? location.hash.replace(/^#\//, "") : app.vista) && !(app.vista === "chat" && chat))));
  $$("#recientes .reciente").forEach((r) => $("a", r).setAttribute("aria-current", String(r.dataset.id === chat)));
  $("#btn-cuenta").setAttribute("aria-current", String(app.vista === "ajustes"));
  $("#btn-ayuda").setAttribute("aria-current", String(app.vista === "ayuda"));
}
function marcarTareas(n) { const m = $("#nav a[data-id=tareas] .cuenta-n"); if (m) { m.hidden = !n; m.textContent = n; } }

function armarMenu() {
  $("#btn-plegar").append(icono("plegar"));
  $("#btn-plegar").onclick = () => { const p = $("#app").classList.toggle("plegado"); try { localStorage.setItem("plegado", p ? "1" : "0"); } catch (e) {} };
  $("#btn-ayuda").append(icono("foco"), el("span", { textContent: "Ayuda" }));
  $("#btn-manos").append(icono("mic"), el("span", { textContent: "Manos libres" }));
  pintarNav();
  pintarPie();
}
// Personal muestra todo; Empresa, solo lo del negocio (ver negocio.js).
const MENU_MAS = ["fotos", "curriculum", "navegador", "conectores", "impresora", "dispositivos", "lab"];
function pintarNav() {
  const empresa = app.modo === "empresa";
  const link = ([id, texto, ico]) => el("a", { className: "lado-item", href: id === "chat" ? "#/" : `#/${id}`, title: texto, data: { id } }, icono(ico), el("span", { textContent: texto }), id === "tareas" ? el("b", { className: "cuenta-n", hidden: true }) : null);
  const buscar = el("button", { type: "button", className: "lado-item", title: "Buscar (Ctrl+K)", onclick: abrirBusqueda }, icono("lupa"), el("span", { textContent: "Buscar" }), el("kbd", { textContent: "Ctrl K" }));
  $("#nav").replaceChildren(selectorModo(), ...(empresa ? [...MENU_EMPRESA.map(link), buscar] : [link(MENU[0]), buscar, ...MENU.slice(1).filter(([id]) => !MENU_MAS.includes(id)).map(link), masDelMenu(link)]));
  $(".lado .marca").href = empresa ? "#/negocio" : "#/";
  $("#nav a[data-id=chat]").onclick = (e) => { if (app.vista === "chat" && (location.hash === "#/" || !location.hash)) { e.preventDefault(); vistaActual.hilo?.red.foco(); } };
  $("#nav a[data-id=navegador]")?.addEventListener("click", () => { if (navActivo()) abrirNavegador(); });
  marcarNav();
}
function masDelMenu(link) {
  let abierto = false; try { abierto = localStorage.getItem("menu_mas") === "1"; } catch (e) {}
  const grupo = el("div", { className: "nav-mas", id: "nav-mas" }, MENU.filter(([id]) => MENU_MAS.includes(id)).map(link)), texto = el("span"), b = el("button", { type: "button", className: "lado-item", "aria-controls": "nav-mas" }, icono("puntos"), texto);
  const pintar = () => { grupo.classList.toggle("abierto", abierto); b.setAttribute("aria-expanded", String(abierto)); texto.textContent = abierto ? "Menos" : "Más"; b.title = abierto ? "Menos secciones" : "Más secciones"; b.setAttribute("aria-label", b.title); };
  b.onclick = () => { abierto = !abierto; try { localStorage.setItem("menu_mas", abierto ? "1" : "0"); } catch (e) {} pintar(); };
  pintar();
  return el("div", { className: "nav-resto" }, grupo, b);
}
function ponerModo(modo) {
  if (modo === app.modo) return;
  app.modo = modo;
  try { localStorage.setItem("modo", modo); } catch (e) {}
  pintarNav(); mirarTareas();
}
function pintarPie() {
  const r = app.cuenta;
  $("#btn-cuenta").setAttribute("aria-label", "Ajustes"); $("#btn-cuenta").replaceChildren(icono("ajustes"), el("span", {}, el("b", { textContent: "Ajustes" }), el("small", { textContent: r?.vinculado ? r.email : "Sin cuenta" })));
}
// Las charlas, juntas por fecha. Muestra 50 y las demás se piden.
let cuantasCharlas = 50;
function cuando(c) {
  if (c.fijada) return "Fijadas";
  const hoy = new Date().setHours(0, 0, 0, 0) / 1000;
  return c.tocado >= hoy ? "Hoy" : c.tocado >= hoy - 86400 ? "Ayer" : c.tocado >= hoy - 7 * 86400 ? "Esta semana" : "Antes";
}
async function leerRecientes() {
  const { charlas } = await api(`/api/charlas?limite=${cuantasCharlas + 1}`).catch(() => ({ charlas: [] }));
  let grupo = "";
  const filas = [];
  for (const c of charlas.slice(0, cuantasCharlas)) {
    if (cuando(c) !== grupo) filas.push(el("h2", { textContent: (grupo = cuando(c)) }));
    const mas = botonIcono("puntos", `Opciones de ${c.titulo}`, () => menuCharla(mas, c));
    filas.push(el("div", { className: "reciente", data: { id: c.id } }, el("a", { className: "lado-item", href: `#/chat/${c.id}`, title: c.titulo }, c.fijada ? icono("pin", 14) : null, el("span", { textContent: c.titulo })), mas));
  }
  if (charlas.length > cuantasCharlas) filas.push(el("button", { type: "button", className: "lado-item ver-mas", textContent: "Ver más charlas", onclick: () => { cuantasCharlas += 150; leerRecientes(); } }));
  $("#recientes").replaceChildren(...filas);
  marcarNav();
}
let recientesLuego = null;
document.addEventListener("charlas", () => { clearTimeout(recientesLuego); recientesLuego = setTimeout(leerRecientes, 150); });

// ------------------------------------------------------------------ búsqueda rápida (Ctrl+K)
function abrirBusqueda() {
  if ($("dialog.busqueda")) return;
  const campo = el("input", { placeholder: "Buscar charlas, proyectos y diseños, o ir a una sección", "aria-label": "Buscar" }), lista = el("div", { className: "busqueda-lista" });
  const d = el("dialog", { className: "cuadro busqueda" }, el("div", { className: "busqueda-campo" }, icono("lupa"), campo), lista);
  const cerrar = () => { d.close(); d.remove(); };
  let turno = 0;
  const fila = (ico, texto, hash, pedazo, irA) => el("button", { type: "button", onclick: () => { cerrar(); app.irA = irA || null; if (irA && location.hash === hash) dispatchEvent(new HashChangeEvent("hashchange")); else ir(hash); } }, icono(ico, 17), el("span", {}, texto, pedazo ? el("small", { textContent: pedazo }) : null));
  const pintar = async () => {
    const t = campo.value.trim(), n = ++turno, limpio = (x) => x.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
    const secciones = [...(app.modo === "empresa" ? MENU_EMPRESA.slice(0, -1) : []), ...MENU, ...SECCIONES_AJUSTES.map(([id, x, i]) => [`ajustes/${id}`, `Ajustes: ${x}`, i]), ["imagenes", "Imágenes con IA", "imagen"], ["ayuda", "Ayuda", "foco"]].filter(([, x]) => !t || limpio(x).includes(limpio(t)));
    const r = t ? await api(`/api/buscar?q=${encodeURIComponent(t)}`).catch(() => ({ charlas: [], proyectos: [], disenos: [] })) : { charlas: [], proyectos: [], disenos: [] };
    if (n !== turno) return;
    lista.replaceChildren(...r.charlas.map((c) => fila("chat", c.titulo, `#/chat/${c.id}`, c.pedazo, { charla: c.id, mensaje: c.mensaje })), ...r.proyectos.map((p) => fila("proyectos", p.nombre, `#/proyectos/${p.id}`)), ...r.disenos.map((x) => fila("diseno", x.nombre, `#/diseno/${x.id}`)), ...secciones.slice(0, t ? 6 : 8).map(([id, x, i]) => fila(i, x, id === "chat" ? "#/" : `#/${id}`)));
    if (!lista.childElementCount) lista.append(el("p", { className: "tenue", textContent: "No encontré nada con eso." }));
    $("button", lista)?.classList.add("actual");
  };
  d.onkeydown = (e) => {
    const f = $$("button", lista), i = f.findIndex((b) => b.classList.contains("actual"));
    if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); if (!f.length) return; f[i]?.classList.remove("actual"); const s2 = f[(i + (e.key === "ArrowDown" ? 1 : -1) + f.length) % f.length]; s2.classList.add("actual"); s2.scrollIntoView({ block: "nearest" }); }
    else if (e.key === "Enter" && document.activeElement === campo) { e.preventDefault(); f[i]?.click(); }
  };
  d.addEventListener("cancel", (e) => { e.preventDefault(); cerrar(); });
  d.addEventListener("click", (e) => { if (e.target === d) cerrar(); });
  campo.oninput = pintar;
  document.body.append(d); d.showModal(); pintar();
}
addEventListener("keydown", (e) => {
  if (!$("#bloqueo").hidden) return;
  if (e.ctrlKey && !e.shiftKey && e.key.toLowerCase() === "k") { e.preventDefault(); abrirBusqueda(); }
  else if (e.ctrlKey && e.shiftKey && e.key.toLowerCase() === "o") { e.preventDefault(); ir("#/"); }
  else if (e.ctrlKey && e.key === ",") { e.preventDefault(); ir("#/ajustes"); }
  else vistaActual?.tecla?.(e);
});

// Soltar un archivo en cualquier parte de la ventana lo suma a lo que tengas abierto (y nunca saca de Timai).
const conArchivos = (e) => e.dataTransfer?.types.includes("Files");
let arrastre = 0;
addEventListener("dragenter", (e) => { if (conArchivos(e) && vistaActual?.soltar && $("#bloqueo").hidden && !arrastre++) document.body.classList.add("arrastrando"); });
addEventListener("dragleave", (e) => { if (conArchivos(e) && arrastre && !--arrastre) document.body.classList.remove("arrastrando"); });
addEventListener("dragover", (e) => { if (conArchivos(e)) e.preventDefault(); });
addEventListener("drop", (e) => {
  arrastre = 0; document.body.classList.remove("arrastrando");
  if (!conArchivos(e) || e.defaultPrevented) return;
  e.preventDefault();
  if ($("#bloqueo").hidden && !$("dialog[open]")) vistaActual?.soltar?.([...e.dataTransfer.files]);
});

// ------------------------------------------------------------------ conexión en vivo
function tomarFoto(d) {
  Object.assign(app, { version: d.version, config: d.config, plugins: d.plugins, estado: d.estado, hayImpresora: d.hay_impresora, ia: d.ia, funciones: d.funciones, recordatorios: d.recordatorios, conectores: d.conectores });
  if (d.roto && !app.roto) { app.roto = true; aviso(`Un archivo de Timai estaba dañado. Empecé uno nuevo y guardé el viejo como «${d.roto}», por si hay que rescatar algo.`, "alerta"); }
  Voz.config({ ...d.config.voz, servidor: !!d.funciones?.voz });
  ponerModo(d.config.negocio?.modo || "personal");
}
function pintarVersion(v) {
  const b = $("#btn-version");
  b.hidden = !v;
  if (v) { b.title = `Hay una versión nueva: ${v}. Se baja de timaitec.com y se instala encima; no perdés nada.`; b.replaceChildren(icono("bajar", 18), el("span", { textContent: `Bajar la ${v}` })); }
}
function repartir(tipo, datos) { try { vistaActual?.alEvento?.(tipo, datos); } catch (e) { console.error(e); } }
let primeraVez = true;
function conectarWS() {
  const ws = new WebSocket(`ws://${location.host}/ws?app=1`);
  let latido;
  ws.onopen = () => { $("#banner-conexion").hidden = true; latido = setInterval(() => ws.send("ping"), 25000); };
  ws.onmessage = (ev) => {
    const { tipo, datos } = JSON.parse(ev.data);
    if (tipo === "hola") {
      alCostado(!!datos.costado);
      tomarFoto(datos); pintarVersion(datos.version_nueva); pintarCuenta(datos.cuenta); pintarRetiro(datos.pregunta_retiro);
      if (primeraVez) { primeraVez = false; iniciarVoz(); if (datos.cuenta?.vinculado) mirarTareas(); }
    } else if (tipo === "estado") app.estado = datos;
    else if (tipo === "pregunta_retiro") { pintarRetiro(datos); preguntarRetiroPorVoz(datos); }
    else if (tipo === "cuenta") pintarCuenta(datos);
    else if (tipo === "version_nueva") pintarVersion(datos);
    else if (tipo === "recordatorios") app.recordatorios = datos;
    else if (tipo === "funciones") { app.funciones = datos; Voz.config({ servidor: !!datos.voz }); }
    else if (tipo === "conectores" && datos.usables) app.conectores = datos.usables;
    else if (tipo === "tarea") { if (app.vista !== "tareas") mirarTareas(); }
    else if (tipo === "charlas") document.dispatchEvent(new CustomEvent("charlas"));
    else if (tipo === "costado") alCostado(datos.abierto);
    else if (tipo === "pedir_app") atenderPaleta(datos);
    else if (tipo === "aviso") { aviso(datos.texto, datos.nivel, true); if (!datos.solo_pc) hablarAviso(datos.texto, datos.nivel); }
    repartir(tipo, datos);
  };
  ws.onclose = () => { clearInterval(latido); if (app.cerrando) return; $("#banner-conexion").hidden = false; setTimeout(conectarWS, 2000); };
}
const mirarTareas = () => api("/api/tareas").then((d) => marcarTareas(d.resultados.filter((r) => !r.leido && !r.pendiente).length)).catch(() => {});

// ------------------------------------------------------------------ cuenta y bloqueo
// Sin cuenta se puede usar todo lo que corre en la PC. La pantalla de entrar aparece la primera vez y cuando la pedís.
const sinCuenta = (v) => { try { if (v === undefined) return !!localStorage.getItem("sin_cuenta"); v ? localStorage.setItem("sin_cuenta", "1") : localStorage.removeItem("sin_cuenta"); } catch (e) { return false; } };
function entrarCuenta() { sinCuenta(false); pintarCuenta(app.cuenta); $("#bl-email").focus(); }
$("#bl-sin").onclick = () => { sinCuenta(true); pintarCuenta(app.cuenta); vistaActual?.hilo?.red.foco(); };
$("#bl-olvide").onclick = () => olvideClave(!$("#bl-google").hidden);
let hayGoogle = null;
function pintarEntrada(sin) {
  $("#bl-entrar").hidden = !sin;
  if (!sin) { $("#bl-google").hidden = $("#bl-codigo").hidden = true; hayGoogle = null; return; }
  if (hayGoogle !== null) return;
  hayGoogle = false;
  api("/api/cuenta/opciones").then((o) => { hayGoogle = o.google; $("#bl-google").hidden = !o.google || $("#bl-entrar").hidden; $("#bl-google").replaceChildren(botonGoogle(conGoogle)); }).catch(() => {});
}
// Google se abre en el navegador de siempre. Si no vuelve solo, queda el código para escribirlo acá.
function conGoogle() {
  intentar(async () => {
    const { enlace } = await post("/api/cuenta/navegador"), z = $("#bl-codigo"), codigo = el("input", { inputMode: "numeric", autocomplete: "one-time-code", maxLength: 7, placeholder: "123 456", "aria-label": "Código" });
    z.hidden = false;
    z.replaceChildren(el("p", { className: "tenue" }, "Seguí en el navegador. ¿No se abrió? ", el("button", { type: "button", className: "enlace", textContent: "Copiar el enlace", onclick: () => copiar(enlace) })),
      el("form", { className: "fila clave", onsubmit: (e) => { e.preventDefault(); intentar(async () => { const r = await post("/api/cuenta/codigo", { codigo: codigo.value }); pintarCuenta(r.cuenta); }); } }, codigo, el("button", { className: "btn", textContent: "Usar código" })),
      el("small", { className: "tenue", textContent: "Escribí el código solo acá. No se lo pases a nadie." }));
  });
}
let teniaCuenta = null;
function pintarCuenta(r) {
  if (!r) return;
  app.cuenta = r;
  pintarPie();
  const c = r.cuenta, b = $("#banner-cuenta"), sin = r.url && !r.vinculado && !sinCuenta(), vencido = c && !c.puede_usar, p = c?.pago || {};
  b.hidden = !c?.por_vencer;
  if (c?.por_vencer) b.replaceChildren(`Tu suscripción vence en ${c.dias_restantes} día${c.dias_restantes === 1 ? "" : "s"} (${c.pagado_hasta}). `, p.whatsapp_url ? el("a", { href: p.whatsapp_url, target: "_blank", rel: "noopener", textContent: "Renovar por WhatsApp" }) : "");
  $("#bloqueo").hidden = !(sin || vencido);
  $("#app").inert = !!(sin || vencido);
  pintarEntrada(sin);
  if (teniaCuenta === false && r.vinculado) { sinCuenta(false); mirarTareas(); aviso("Listo, ya entraste. Timai también anda en tu celular con esta cuenta.", "ok"); }
  teniaCuenta = !!r.vinculado;
  $("#bl-datos").hidden = !vencido || !p.datos_bancarios; $("#bl-whatsapp").hidden = !vencido || !(p.mercadopago || p.whatsapp_url);
  if (sin) { $("#bl-titulo").textContent = "Entrá a Timai"; $("#bl-texto").textContent = "Con una cuenta gratis tenés la IA incluida, las tareas programadas y Timai en el celular."; }
  else if (vencido) {
    $("#bl-titulo").textContent = "Renová tu suscripción";
    $("#bl-texto").textContent = `Timai cuesta ${p.moneda || "USD"} ${p.precio || "20"} por mes. ${p.mercadopago ? "Entrá con tu cuenta en la página que se abre y pagás un mes. No es débito automático." : "Transferí y mandá el comprobante; se activa sola cuando lo confirmemos."} Si sos menor, que lo haga un adulto.`;
    $("#bl-datos").textContent = p.datos_bancarios || ""; $("#bl-whatsapp").textContent = p.mercadopago ? "Pagar con Mercado Pago" : "Enviar comprobante por WhatsApp"; $("#bl-whatsapp").href = p.mercadopago ? r.url : p.whatsapp_url || "";
  }
}
$("#bl-entrar").onsubmit = async (e) => {
  e.preventDefault();
  const b = $("#bl-boton"), error = $("#bl-error");
  b.disabled = true; b.textContent = "Entrando…"; error.hidden = true;
  try {
    const email = $("#bl-email").value.trim();
    const r = await entrarOCrear(email, (crear) => post("/api/cuenta/vincular", { url: app.cuenta.url, email, clave: $("#bl-clave").value, crear: crear ? "auto" : "preguntar" }));
    if (r) { $("#bl-clave").value = ""; pintarCuenta(r.cuenta); }
  } catch (x) { error.textContent = x.message; error.hidden = false; } finally { b.disabled = false; b.textContent = "Entrar"; }
};

// ------------------------------------------------------------------ ¿la saco?
function pintarRetiro(p) {
  app.pregunta = p;
  $("#retiro").hidden = !p;
  if (!p) return;
  $("#retiro-texto").textContent = p.texto || `Terminó «${p.nombre}». ¿La saco?`;
  $("#retiro-sub").textContent = p.programado_para ? `Programado para las ${new Date(p.programado_para * 1000).toLocaleTimeString("es-UY", { hour: "2-digit", minute: "2-digit" })}` : "";
}
$$("[data-retiro]").forEach((b) => { b.onclick = () => accion("retiro", { respuesta: b.dataset.retiro, minutos: Number($("#retiro-min").value) || 10 }); });

// ------------------------------------------------------------------ voz
const ESTADOS_VOZ = { apagado: "Manos libres", esperando: "Decí «Timai…»", siguiendo: "¿Algo más?", escuchando: "Te escucho…", pensando: "Pensando…", hablando: "Hablando…" };
Voz.alEstado((e) => { const b = $("#btn-manos"); $("span", b).textContent = ESTADOS_VOZ[e] || e; b.classList.toggle("activo", e !== "apagado"); });
Voz.alError((t) => aviso(t, "error"));
// El navegador está abierto adentro de la ventana, a la derecha: se le deja el lugar y el menú queda angosto.
function alCostado(si) {
  if (document.body.classList.contains("con-nav") === si) return;
  document.body.classList.toggle("con-nav", si);
  let plegado = si;
  try { plegado = plegado || localStorage.getItem("plegado") === "1"; } catch (e) {}
  $("#app").classList.toggle("plegado", plegado);
}
// La paleta de la pantalla le pasa a la ventana lo que necesita lugar: una charla para seguir o algo para crear.
async function atenderPaleta(d) {
  if (d.ir) { if (location.hash === d.ir) enrutar(); else ir(d.ir); }
  if (d.pedir) { ir("#/"); await new Promise((ok) => setTimeout(ok, 120)); vistaActual?.hilo?.enviar(d.pedir); }
}
async function pedirPorVoz(texto) {
  if (!vistaActual?.hilo || app.vista === "codigo") ir("#/");
  await new Promise((ok) => setTimeout(ok, 50));
  const h = vistaActual.hilo, x = await h.enviar(texto, { voz: true });
  if (!x?.confirmar) return;
  await Voz.hablar(x.texto.split("\n\n").pop());
  const t = await Voz.escuchar().catch(() => ""), fila = $$(".msj .fila", h.lista).find((f) => f.responder && !$("button", f).disabled);
  if (fila && (Voz.esSi(t) || Voz.esNo(t))) await fila.responder(Voz.esSi(t));
}
Voz.alOrden(async (resto) => {
  let orden = resto;
  if (!orden) { await Voz.hablar("¿Sí?"); orden = await Voz.escuchar().catch((e) => { aviso(e.message, "error"); return ""; }); }
  if (orden) await pedirPorVoz(orden);
});
$("#btn-manos").onclick = async () => {
  if (!Voz.activo) try { (await navigator.mediaDevices.getUserMedia({ audio: true })).getTracks().forEach((t) => t.stop()); } catch (e) { return aviso(e.name === "NotAllowedError" ? "No tengo permiso para usar el micrófono. Permitilo en el candado de arriba." : "No encuentro un micrófono conectado.", "error"); }
  const on = Voz.manosLibres(!Voz.activo);
  if (on) Voz.hablar("Te escucho. Decime Timai y lo que necesites.");
  try { localStorage.setItem("manosLibres", on ? "1" : "0"); } catch (e) {}
};
function iniciarVoz() {
  let recordar = false;
  try { recordar = localStorage.getItem("manosLibres") === "1"; } catch (e) {}
  if (app.porVoz || recordar) Voz.manosLibres(true);
  if (app.porVoz) Voz.hablar("Hola, te escucho. Decime Timai y lo que necesites.");
}
async function hablarAviso(texto, nivel) { if (Voz.activo && Voz.cfg.responder_hablando && ["ok", "alerta", "error"].includes(nivel)) await Voz.hablar(texto); }
async function preguntarRetiroPorVoz(p) {
  if (!Voz.activo || !p || p.programado_para) return;
  const id = p.id;
  await Voz.hablar(`${p.texto} Decime sí, no, o en cuántos minutos.`);
  const t = await Voz.escuchar().catch(() => "");
  if (t && app.pregunta?.id === id) await pedirPorVoz(t);
}

app.porVoz = location.hash === "#voz";
try { app.modo = localStorage.getItem("modo") === "empresa" ? "empresa" : "personal"; } catch (e) { app.modo = "personal"; }
if (app.modo === "empresa" && !location.hash) history.replaceState(null, "", "#/negocio");
armarMenu();
enrutar();
leerRecientes();
conectarWS();
