"use strict";
// Interfaz de Timai Desktop (escritorio). Habla con el servidor local por /api y /ws.

const $ = (s) => document.querySelector(s);
const el = (tag, props = {}, ...hijos) => {
  const n = Object.assign(document.createElement(tag), props);
  for (const h of hijos) if (h != null) n.append(h);
  return n;
};

const app = { estado: null, config: null, plugins: [], archivoDatos: null, archivoNombre: "", analisis: null, camaraOn: false };

async function api(ruta, opciones = {}) {
  const r = await fetch(ruta, opciones);
  const tipo = r.headers.get("content-type") || "";
  const datos = tipo.includes("json") ? await r.json() : await r.text();
  if (!r.ok) throw new Error(datos.error || datos.detail || r.statusText);
  return datos;
}
const post = (ruta, cuerpo) => api(ruta, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(cuerpo || {}) });

// ------------------------------------------------------------------ avisos
function aviso(texto, nivel = "info", notificar = false) {
  const n = el("div", { className: `aviso ${nivel}`, textContent: texto });
  $("#avisos").append(n);
  setTimeout(() => n.remove(), nivel === "error" || nivel === "alerta" ? 12000 : 6000);
  if (notificar && "Notification" in window && Notification.permission === "granted" && document.hidden) {
    new Notification("Timai Desktop", { body: texto, icon: "icono.svg?v=5" });
  }
}

// ------------------------------------------------------------------ websocket
function conectarWS() {
  const ws = new WebSocket(`ws://${location.host}/ws`);
  ws.onmessage = (ev) => {
    const { tipo, datos } = JSON.parse(ev.data);
    if (tipo === "hola") {
      app.config = datos.config; app.plugins = datos.plugins;
      Voz.config(datos.config.voz);
      $("#cerebro-nombre").textContent = datos.cerebro;
      pintarEstado(datos.estado); pintarRetiro(datos.pregunta_retiro); pintarCuenta(datos.cuenta);
      app.hayImpresora = datos.hay_impresora; pintarRecordatorios(datos.recordatorios); pintarEstado(datos.estado);
      if (!app.vozIniciada) {
        app.vozIniciada = true;
        let recordar = false;
        try { recordar = localStorage.getItem("manosLibres") === "1"; } catch (e) {}
        if (location.hash === "#voz" || recordar) Voz.manosLibres(true);
        if (location.hash === "#voz") Voz.hablar("Hola, te escucho. Decime Timai y lo que necesites.");
      }
    } else if (tipo === "estado") pintarEstado(datos);
    else if (tipo === "pregunta_retiro") { pintarRetiro(datos); preguntarRetiroPorVoz(datos); }
    else if (tipo === "cuenta") pintarCuenta(datos);
    else if (tipo === "recordatorios") pintarRecordatorios(datos);
    else if (tipo === "aviso") { aviso(datos.texto, datos.nivel, true); hablarAviso(datos.texto, datos.nivel); }
    else if (tipo === "subida") {
      $("#subida").hidden = false;
      $("#subida-barra").style.width = `${Math.round((100 * datos.enviados) / datos.total)}%`;
    }
  };
  ws.onclose = () => {
    pintarPildora(false, "Sin conexión con Timai Desktop (reintentando)…");
    setTimeout(conectarWS, 2000);
  };
  setInterval(() => ws.readyState === 1 && ws.send("ping"), 25000);
}

// ------------------------------------------------------------------ estado
function pintarPildora(ok, texto) {
  const p = $("#pildora");
  p.className = `pildora ${ok ? "ok" : "apagada"}`;
  p.querySelector("span").textContent = texto;
  p.title = texto;
}

const grados = (a, b) => (a == null ? "—" : `${Math.round(a)}°` + (b ? ` / ${Math.round(b)}°` : ""));

function pintarEstado(e) {
  app.estado = e;
  $("#pildora").hidden = !app.hayImpresora;
  $("#sin-impresora").hidden = app.hayImpresora;
  pintarPildora(e.conectada, e.conectada ? `A1 conectada · ${e.ip}` : e.detalle_conexion);
  const ocupada = ["RUNNING", "PAUSE", "PREPARE"].includes(e.estado);
  $("#est-texto").textContent = e.estado_texto;
  $("#est-archivo").textContent = e.archivo || (e.conectada ? "Sin impresión" : "—");
  $("#est-etapa").textContent = e.etapa || "";
  $("#est-barra").style.width = `${e.progreso}%`;
  $("#est-pct").textContent = `${e.progreso}%`;
  $("#est-capa").textContent = e.capas_total ? `Capa ${e.capa} / ${e.capas_total}` : "";
  const h = Math.floor(e.minutos_restantes / 60), m = e.minutos_restantes % 60;
  $("#est-resta").textContent = ocupada && e.minutos_restantes ? `Faltan ${h ? h + " h " : ""}${m} min` : "";
  $("#t-boq").textContent = grados(e.boquilla, e.boquilla_objetivo);
  $("#t-cama").textContent = grados(e.cama, e.cama_objetivo);
  $("#t-vel").textContent = e.velocidad || "—";
  $("#btn-pausar").disabled = !(e.conectada && ["RUNNING", "PREPARE"].includes(e.estado));
  $("#btn-reanudar").disabled = !(e.conectada && e.estado === "PAUSE");
  $("#btn-cancelar").disabled = !(e.conectada && ocupada);
  $("#btn-luz").disabled = !e.conectada;
  $("#btn-luz").textContent = e.luz === "on" ? "Apagar luz" : "Prender luz";
  const fw = $("#firmware");
  fw.className = "firmware" + (e.firmware_nuevo ? " nuevo" : "");
  fw.textContent = e.firmware_nuevo
    ? `Firmware nuevo disponible: ${e.firmware_nuevo} (tenés ${e.firmware || "?"}). Actualizalo desde la impresora cuando no esté imprimiendo.`
    : e.firmware ? `Firmware ${e.firmware}` : "";
  pintarAMS(e.ams);
}

function pintarAMS(bandejas) {
  const c = $("#ams");
  c.replaceChildren();
  if (!bandejas || !bandejas.length) {
    c.append(el("p", { className: "tenue", textContent: app.estado?.conectada ? "No hay datos del AMS todavía." : "Esperando datos de la impresora…" }));
    return;
  }
  for (const b of bandejas) {
    const muestra = el("span", { className: "muestra" + (b.vacia ? " vacia" : "") });
    if (b.color && !b.vacia) muestra.style.background = b.color;
    const info = el("div", {},
      el("b", { textContent: b.vacia ? "Vacía" : `${b.tipo}` }),
      el("small", { textContent: b.nombre + (b.restante != null && !b.vacia ? ` · ${b.restante}%` : "") }));
    c.append(el("div", { className: "bandeja" + (b.en_uso ? " en-uso" : ""), title: b.marca || "" }, muestra, info));
  }
}

// ------------------------------------------------------------------ cuenta y cobro
function pintarCuenta(r) {
  if (!r) return;
  app.cuenta = r;
  const c = r.cuenta;
  // Estado en Configuración
  $("#cu-estado").textContent = r.vinculado
    ? `Cuenta: ${r.email} · ${r.detalle}` + (c ? ` · ${{ beta: "Beta gratis", activo: `Pago al día hasta ${c.pagado_hasta}`, vencido: "Pago vencido" }[c.estado] || c.estado}` : "")
    : (r.url ? "Esta PC no tiene cuenta vinculada." : "Todavía no hay servidor configurado: la app funciona solo en esta PC.");
  $("#cu-form").hidden = r.vinculado;
  $("#cu-vinculada").hidden = !r.vinculado;
  if (r.url) { $("#cu-url").value ||= r.url; $("#cu-abrir-web").href = r.url; }
  // Banner a 3 días del vencimiento
  const b = $("#banner-cuenta");
  b.hidden = !(c && c.por_vencer);
  if (c?.por_vencer) {
    b.replaceChildren(`Tu suscripción vence en ${c.dias_restantes} día${c.dias_restantes === 1 ? "" : "s"} (${c.pagado_hasta}). `);
    if (c.pago?.whatsapp_url) b.append(el("a", { href: c.pago.whatsapp_url, target: "_blank", rel: "noopener", textContent: "Renovar por WhatsApp" }));
  }
  // Bloqueo: sin cuenta (cuando hay servidor) o pago vencido
  const sinCuenta = r.url && !r.vinculado;
  const vencido = c && !c.puede_usar;
  $("#bloqueo").hidden = !(sinCuenta || vencido);
  if (sinCuenta) {
    $("#bl-titulo").textContent = "Iniciá sesión";
    $("#bl-texto").textContent = "Entrá con tu cuenta de Timai para usar la app y controlar la impresora desde el celular.";
    $("#bl-datos").hidden = $("#bl-whatsapp").hidden = true;
    $("#bl-config").hidden = false;
  } else if (vencido) {
    const p = c.pago || {};
    $("#bl-titulo").textContent = "Renová tu suscripción";
    $("#bl-texto").textContent = `Timai cuesta ${p.moneda || "USD"} ${p.precio || "20"} por mes. Transferí y mandá el comprobante; se activa sola cuando lo confirmemos.`;
    $("#bl-datos").hidden = !p.datos_bancarios; $("#bl-datos").textContent = p.datos_bancarios || "";
    $("#bl-whatsapp").hidden = !p.whatsapp_url; if (p.whatsapp_url) $("#bl-whatsapp").href = p.whatsapp_url;
    $("#bl-config").hidden = true;
  }
}
$("#bl-config").onclick = () => abrirConfig();
async function vincularCuenta(crear) {
  const datos = { url: $("#cu-url").value.trim(), email: $("#cu-email").value.trim(), clave: $("#cu-clave").value,
                  nombre: $("#cu-nombre").value.trim() || "Mi impresora", crear };
  $("#cu-estado").textContent = "Conectando con el servidor (si estaba dormido puede tardar ~1 minuto)…";
  try {
    const r = await post("/api/cuenta/vincular", datos);
    $("#cu-clave").value = "";
    pintarCuenta(r.cuenta);
    aviso("Listo: esta PC quedó conectada a tu cuenta. Ya podés usarla desde el celular.", "ok");
  } catch (e) { $("#cu-estado").textContent = e.message; aviso(e.message, "error"); }
}
$("#cu-entrar").onclick = () => vincularCuenta("auto");
$("#cu-clave").addEventListener("keydown", (e) => { if (e.key === "Enter") vincularCuenta("auto"); });
$("#cu-salir").onclick = async () => {
  if (!confirm("¿Cerrar la sesión en esta PC? Vas a tener que volver a entrar para usarla.")) return;
  const r = await post("/api/cuenta/desvincular");
  pintarCuenta(r.cuenta);
};

// ------------------------------------------------------------------ ¿la saco?
function pintarRetiro(p) {
  app.pregunta = p;
  $("#retiro").hidden = !p;
  if (!p) return;
  $("#retiro-texto").textContent = p.texto || `Terminó «${p.nombre}». ¿La saco?`;
  $("#retiro-sub").textContent = p.programado_para
    ? `Programado para las ${new Date(p.programado_para * 1000).toLocaleTimeString("es-AR", { hour: "2-digit", minute: "2-digit" })}`
    : "";
}
document.querySelectorAll("[data-retiro]").forEach((b) => b.addEventListener("click", async () => {
  const respuesta = b.dataset.retiro;
  const r = await post("/api/accion/retiro", { respuesta, minutos: Number($("#retiro-min").value) || 10 });
  aviso(r.texto, r.ok ? "ok" : "error");
}));

// ------------------------------------------------------------------ controles
async function accion(nombre, args) {
  try {
    const r = await post(`/api/accion/${nombre}`, args);
    aviso(r.texto, r.ok ? "ok" : "error");
    return r;
  } catch (e) { aviso(e.message, "error"); }
}
$("#btn-pausar").onclick = () => accion("pausar");
$("#btn-reanudar").onclick = () => accion("reanudar");
$("#btn-cancelar").onclick = () => confirm("¿Cancelar la impresión? No se puede deshacer.") && accion("cancelar");
$("#btn-luz").onclick = () => accion("luz", { prender: app.estado?.luz !== "on" });

// ------------------------------------------------------------------ cámara
$("#btn-camara").onclick = () => {
  app.camaraOn = !app.camaraOn;
  const img = $("#camara-img");
  if (app.camaraOn) {
    img.src = `/api/camara.mjpg?t=${Date.now()}`;
    img.hidden = false; $("#camara-vacia").hidden = true;
    $("#camara-vacia").textContent = "Conectando con la cámara…";
    $("#btn-camara").textContent = "Apagar cámara";
  } else {
    img.removeAttribute("src"); img.hidden = true; $("#camara-vacia").hidden = false;
    $("#camara-vacia").innerHTML = "La cámara está apagada para no gastar red.<br>Tocá «Ver en vivo».";
    $("#btn-camara").textContent = "Ver en vivo";
  }
};
$("#camara-img").onerror = async () => {
  if (!app.camaraOn) return;
  const { error } = await api("/api/camara/error").catch(() => ({}));
  $("#camara-img").hidden = true; $("#camara-vacia").hidden = false;
  $("#camara-vacia").textContent = (error || "No llega imagen de la cámara.") + " Reintento en 5 s…";
  setTimeout(() => { if (app.camaraOn) { $("#camara-img").src = `/api/camara.mjpg?t=${Date.now()}`; $("#camara-img").hidden = false; } }, 5000);
};
$("#camara-img").onload = () => { $("#camara-vacia").hidden = true; };

// ------------------------------------------------------------------ imprimir
const zona = $("#zona");
["dragenter", "dragover"].forEach((t) => zona.addEventListener(t, (e) => { e.preventDefault(); zona.classList.add("encima"); }));
["dragleave", "drop"].forEach((t) => zona.addEventListener(t, (e) => { e.preventDefault(); zona.classList.remove("encima"); }));
zona.addEventListener("drop", (e) => e.dataTransfer.files[0] && elegirArchivo(e.dataTransfer.files[0]));
$("#archivo").onchange = (e) => e.target.files[0] && elegirArchivo(e.target.files[0]);

async function elegirArchivo(f) {
  app.archivoNombre = f.name;
  app.archivoDatos = await f.arrayBuffer();
  $("#analisis").hidden = true;
  try {
    const a = await api("/api/analizar", { method: "POST", body: app.archivoDatos });
    app.analisis = a;
    $("#an-nombre").textContent = f.name;
    $("#an-placa").replaceChildren(...a.placas.map((p) => el("option", { value: p, textContent: `Placa ${p}` })));
    pintarMapeo();
    $("#analisis").hidden = false; $("#subida").hidden = true;
  } catch (e) { aviso(e.message, "error"); }
}
function pintarMapeo() {
  const placa = $("#an-placa").value;
  const m = app.analisis?.mapeos?.[placa];
  const c = $("#an-mapeo");
  c.replaceChildren();
  if (!$("#an-ams").checked) { c.append(el("span", { className: "tenue", textContent: "Va a usar la bobina externa." })); return; }
  if (!m || !m.detalle.length) { c.append(el("span", { className: "tenue", textContent: "Sin datos de filamentos: usa la bandeja 1 del AMS." })); return; }
  for (const d of m.detalle) {
    const a = el("span", { className: "muestra" }); a.style.background = d.filamento.color;
    const b = el("span", { className: "muestra" }); b.style.background = d.color_bandeja || "transparent";
    c.append(el("div", {}, a, ` ${d.filamento.tipo} → `, b, ` ${d.bandeja} (${d.tipo_bandeja})`));
  }
}
$("#an-placa").onchange = pintarMapeo;
$("#an-ams").onchange = pintarMapeo;

async function subir(soloSubir, forzar = false) {
  if (!app.archivoDatos) return;
  const q = new URLSearchParams({ nombre: app.archivoNombre, placa: $("#an-placa").value, usar_ams: $("#an-ams").checked, forzar, solo_subir: soloSubir });
  $("#btn-imprimir").disabled = $("#btn-solo-subir").disabled = true;
  $("#subida").hidden = false; $("#subida-barra").style.width = "0";
  try {
    const r = await api(`/api/subir?${q}`, { method: "POST", body: app.archivoDatos });
    if (!r.ok && r.texto.startsWith("PIEZA_EN_CAMA")) {
      if (confirm("Parece que la pieza anterior sigue en la cama. ¿Ya la sacaste?")) return subir(soloSubir, true);
      return;
    }
    aviso(r.texto, r.ok ? "ok" : "error");
  } catch (e) { aviso(e.message, "error"); }
  finally { $("#btn-imprimir").disabled = $("#btn-solo-subir").disabled = false; }
}
$("#btn-imprimir").onclick = () => subir(false);
$("#btn-solo-subir").onclick = () => subir(true);

$("#btn-archivos").onclick = async () => {
  const lista = $("#lista-archivos");
  if (!lista.hidden) { lista.hidden = true; return; }
  lista.replaceChildren(el("li", { className: "tenue", textContent: "Leyendo la tarjeta…" }));
  lista.hidden = false;
  const r = await post("/api/accion/listar_archivos");
  lista.replaceChildren();
  if (!r.ok) { lista.append(el("li", { className: "tenue", textContent: r.texto })); return; }
  if (!r.datos.archivos.length) lista.append(el("li", { className: "tenue", textContent: "No hay archivos .3mf en la tarjeta." }));
  for (const nombre of r.datos.archivos) {
    const b = el("button", { className: "btn chico", textContent: "Imprimir" });
    b.onclick = async () => {
      if (!confirm(`¿Imprimir «${nombre}»?`)) return;
      b.disabled = true;
      const r2 = await ejecutarConConfirmacion("imprimir_archivo", { nombre }, async (pregunta) => confirm(pregunta));
      b.disabled = false;
      aviso(r2.texto, r2.ok ? "ok" : "error");
    };
    lista.append(el("li", {}, el("span", { textContent: nombre }), b));
  }
};

// ------------------------------------------------------------------ chat
function mensaje(quien, texto) {
  const m = el("div", { className: `msj ${quien}`, textContent: texto });
  $("#chat").append(m);
  $("#chat").scrollTop = $("#chat").scrollHeight;
  return m;
}
// Ejecuta una acción; si el núcleo pide confirmar (pieza en la cama, filamento distinto) pregunta y reintenta.
async function ejecutarConConfirmacion(accion, args, preguntar) {
  let r = await post(`/api/accion/${accion}`, args);
  for (let i = 0; i < 2 && !r.ok; i++) {
    if (r.texto.startsWith("PIEZA_EN_CAMA")) {
      if (!(await preguntar("Parece que la pieza anterior sigue en la cama. ¿Ya la sacaste?"))) return { ok: false, texto: "Ok, no imprimo." };
      args = { ...args, forzar: true };
    } else if (r.texto.startsWith("FILAMENTO")) {
      const motivo = r.texto.replace(/^FILAMENTO: /, "");
      if (!(await preguntar(`${motivo} ¿Imprimo igual?`))) return { ok: false, texto: "Ok, no imprimo." };
      args = { ...args, forzar_filamento: true };
    } else break;
    r = await post(`/api/accion/${accion}`, args);
  }
  return r;
}

// Pregunta sí/no en el chat (botones) y, si vino por voz, también hablando.
function preguntarEnChat(pregunta, porVoz) {
  return new Promise(async (ok) => {
    const m = mensaje("timai", pregunta);
    const si = el("button", { className: "btn chico primario", textContent: "Sí" });
    const no = el("button", { className: "btn chico", textContent: "No" });
    let listo = false;
    const fin = (v) => { if (listo) return; listo = true; si.disabled = no.disabled = true; ok(v); };
    si.onclick = () => fin(true);
    no.onclick = () => fin(false);
    m.append(el("div", { className: "fila" }, si, no));
    if (porVoz) {
      await Voz.hablar(pregunta);
      if (listo) return;
      const t = await Voz.escuchar().catch(() => "");
      if (t) mensaje("yo", t);
      if (Voz.esSi(t)) fin(true); else if (Voz.esNo(t) || t) fin(false);
    }
  });
}

async function enviarChat(texto, porVoz = false) {
  mensaje("yo", texto);
  const pensando = mensaje("timai", "…");
  try {
    const r = await post("/api/chat", { texto });
    pensando.textContent = r.texto || "Listo.";
    if (r.confirmar) {
      pensando.remove();
      const quiere = await preguntarEnChat(r.texto, porVoz);
      const x = quiere
        ? await ejecutarConConfirmacion(r.confirmar.accion, r.confirmar.args, (p) => preguntarEnChat(p, porVoz))
        : { ok: true, texto: "Ok, no hago nada." };
      mensaje("timai", x.texto);
      if (porVoz && Voz.cfg.responder_hablando) await Voz.hablar(x.texto);
      return;
    }
    if (porVoz && Voz.cfg.responder_hablando) Voz.hablar(r.datos?.makerworld ? r.texto.split("\n").pop() : r.texto);
    for (const a of r.datos?.archivos_pc || []) {
      const b = el("button", { className: "btn chico archivo-pc", textContent: `Abrir ${a.nombre}`, title: a.ruta });
      b.onclick = () => accion("abrir_archivo", { ruta: a.ruta });
      pensando.append(b);
    }
    const mw = r.datos?.makerworld;
    if (mw) {
      const grilla = el("div", { className: "modelos" });
      for (const mo of mw.modelos) {
        grilla.append(el("a", { className: "modelo", href: mo.enlace, target: "_blank", rel: "noopener" },
          el("img", { src: mo.imagen, alt: "", loading: "lazy" }),
          el("span", { textContent: mo.titulo })));
      }
      if (mw.modelos.length) pensando.append(grilla);
      pensando.append(el("div", { className: "fila" }, el("a", { href: mw.enlace, target: "_blank", rel: "noopener", textContent: "Ver la búsqueda en MakerWorld →" })));
    }
  } catch (e) { pensando.textContent = `Error: ${e.message}`; }
  $("#chat").scrollTop = $("#chat").scrollHeight;
}
$("#chat-form").onsubmit = (ev) => {
  ev.preventDefault();
  const texto = $("#chat-texto").value.trim();
  if (!texto) return;
  $("#chat-texto").value = "";
  enviarChat(texto, false);
};
mensaje("timai", "¡Hola! Soy Timai. Te abro programas, te hago acordar cosas, busco en internet o en tus archivos y te digo el clima. Si tenés una impresora 3D, también la manejo. Escribí «ayuda» para ver todo.");
for (const t of ["¿Qué clima hace?", "Abrí la calculadora", "Recordame en 10 minutos tomar agua", "Ayuda"]) {
  const b = el("button", { className: "btn chico", textContent: t });
  b.onclick = () => enviarChat(t);
  $("#sugerencias").append(b);
}

// ------------------------------------------------------------------ secciones y recordatorios
function verVista(v) {
  $(".tablero").dataset.vista = v;
  document.querySelectorAll(".pestanas button").forEach((b) => b.setAttribute("aria-current", String(b.dataset.vista === v)));
  try { localStorage.setItem("vista", v); } catch (e) {}
}
document.querySelectorAll(".pestanas button").forEach((b) => { b.onclick = () => verVista(b.dataset.vista); });
let vistaGuardada = "timai";
try { vistaGuardada = localStorage.getItem("vista") === "impresora" ? "impresora" : "timai"; } catch (e) {}
verVista(vistaGuardada);

function pintarRecordatorios(lista) {
  const c = $("#recordatorios");
  c.replaceChildren(...(lista || []).map((r) => {
    const x = el("button", { className: "btn chico", textContent: "Borrar" });
    x.onclick = () => post("/api/accion/borrar_recordatorio", { id: r.id }).catch((e) => aviso(e.message, "error"));
    return el("li", {}, el("div", {}, el("b", { textContent: r.texto || (r.tipo === "alarma" ? "Alarma" : "Recordatorio") }),
      el("small", { textContent: r.momento })), x);
  }));
  if (!lista?.length) c.append(el("li", { className: "tenue", textContent: "No hay ninguno. Probá: «recordame a las 18:30 sacar al perro»." }));
}

// ------------------------------------------------------------------ voz
const ESTADOS_VOZ = { apagado: "Manos libres", esperando: "Decí «Timai…»", escuchando: "Te escucho…", pensando: "Pensando…", hablando: "Hablando…" };
Voz.alEstado((e) => {
  const b = $("#btn-manos");
  b.textContent = ESTADOS_VOZ[e] || e;
  b.classList.toggle("activo", e !== "apagado");
  $("#btn-mic").classList.toggle("escuchando", e === "escuchando");
});
Voz.alError((t) => { aviso(t, "error"); mensaje("timai", t); });
Voz.alOrden(async (resto) => {
  let orden = resto;
  if (!orden) {
    await Voz.hablar("¿Sí?");
    orden = await Voz.escuchar().catch((e) => { aviso(e.message, "error"); return ""; });
  }
  if (orden) await enviarChat(orden, true);
});
$("#btn-mic").onclick = async () => {
  try {
    const t = await Voz.escuchar();
    if (t) await enviarChat(t, true);
    else aviso("No escuché nada.", "alerta");
  } catch (e) { aviso(e.message, "error"); }
};
$("#btn-manos").onclick = () => {
  const on = Voz.manosLibres(!Voz.activo);
  if (on) Voz.hablar("Te escucho. Decime Timai y lo que necesites.");
  try { localStorage.setItem("manosLibres", on ? "1" : "0"); } catch (e) {}
};
// Al terminar una pieza o con avisos importantes, Timai habla si la voz está activa.
async function hablarAviso(texto, nivel) {
  if (Voz.activo && Voz.cfg.responder_hablando && ["ok", "alerta", "error"].includes(nivel)) await Voz.hablar(texto);
}
async function preguntarRetiroPorVoz(p) {
  if (!Voz.activo || !p || p.programado_para) return;
  const t0 = p.id;
  await Voz.hablar(`${p.texto} Decime sí, no, o en cuántos minutos.`);
  const t = await Voz.escuchar().catch(() => "");
  if (t && app.pregunta?.id === t0) await enviarChat(t, true);
}

// ------------------------------------------------------------------ configuración
function abrirConfig() {
  const c = app.config;
  if (!c) return;
  $("#cf-ip").value = c.impresora.ip || "";
  $("#cf-serie").value = c.impresora.serie || "";
  $("#cf-codigo").value = "";
  $("#cf-codigo-nota").textContent = c.impresora.tiene_codigo ? "Ya hay un código guardado (cifrado). Dejalo vacío para no cambiarlo." : "";
  document.querySelectorAll("input[name=cerebro]").forEach((r) => (r.checked = r.value === c.cerebro.tipo));
  $("#cf-url").value = c.cerebro.url || "";
  document.querySelectorAll("input[name=motor-voz]").forEach((r) => (r.checked = r.value === (c.voz?.motor || "navegador")));
  $("#cf-hablar").checked = c.voz?.responder_hablando ?? true;
  $("#cf-palabra").value = c.voz?.palabra_clave || "timai";
  $("#cf-groq-clave").value = "";
  $("#cf-groq-nota").textContent = c.groq?.tiene_clave ? "Ya hay una clave guardada (cifrada). Dejalo vacío para no cambiarla." : "";
  $("#cf-groq-modelo").value = c.groq?.modelo_chat || "";
  $("#cf-groq-voz").value = c.groq?.modelo_voz || "";
  $("#cf-ciudad").value = c.asistente?.ciudad || "";
  $("#cf-preguntar").checked = c.retiro.preguntar_al_terminar;
  const p = $("#plugins");
  p.replaceChildren();
  if (!app.plugins.length) p.append(el("p", { className: "tenue", textContent: "No hay plugins instalados." }));
  for (const pl of app.plugins) {
    const caja = el("input", { type: "checkbox", checked: pl.activo });
    caja.dataset.plugin = pl.id;
    const texto = el("div", {}, el("b", { textContent: pl.nombre }), el("small", { textContent: pl.descripcion }));
    for (const [clave, op] of Object.entries(pl.opciones || {})) {
      const inp = el("input", { type: "text", placeholder: op.etiqueta, value: c.plugins.opciones?.[pl.id]?.[clave] ?? op.defecto ?? "" });
      inp.dataset.plugin = pl.id; inp.dataset.clave = clave;
      texto.append(inp);
    }
    p.append(el("label", { className: "plugin" }, caja, texto));
  }
  if (!$("#config").open) $("#config").showModal();
}
$("#btn-config").onclick = $("#btn-conectar").onclick = abrirConfig;

$("#btn-buscar").onclick = async () => {
  $("#buscar-estado").textContent = "Buscando (unos 10 segundos)…";
  $("#encontradas").replaceChildren();
  try {
    const { impresoras } = await api("/api/descubrir");
    $("#buscar-estado").textContent = impresoras.length ? "Tocá una para usarla:" : "No encontré ninguna. ¿Está prendida y en la misma red Wi-Fi?";
    for (const imp of impresoras) {
      const b = el("button", { type: "button", className: "btn", textContent: `${imp.nombre || imp.modelo} — ${imp.ip}${imp.modo ? " (" + imp.modo + ")" : ""}` });
      b.onclick = () => { $("#cf-ip").value = imp.ip; $("#cf-serie").value = imp.serie || ""; $("#cf-codigo").focus(); };
      $("#encontradas").append(el("li", {}, b));
    }
  } catch (e) { $("#buscar-estado").textContent = e.message; }
};

$("#btn-probar-cerebro").onclick = async () => {
  await guardar(false);
  const r = await api("/api/cerebro");
  $("#cerebro-prueba").textContent = r.texto;
};

async function guardar(cerrar = true) {
  const habilitados = [...document.querySelectorAll("#plugins input[type=checkbox]")].filter((x) => x.checked).map((x) => x.dataset.plugin);
  const opciones = {};
  document.querySelectorAll("#plugins input[type=text]").forEach((x) => { (opciones[x.dataset.plugin] ||= {})[x.dataset.clave] = x.value.trim(); });
  // Si recién cargás la clave de Groq y el chat seguía con comandos fijos, pasarlo a Groq.
  const nuevaClaveGroq = $("#cf-groq-clave").value.trim();
  if (nuevaClaveGroq && !app.config.groq?.tiene_clave && document.querySelector("input[name=cerebro]:checked")?.value === "comandos")
    document.querySelector("input[name=cerebro][value=groq]").checked = true;
  const cambios = {
    cerebro: { tipo: document.querySelector("input[name=cerebro]:checked")?.value || "comandos", url: $("#cf-url").value.trim() || "http://127.0.0.1:11435" },
    asistente: { ciudad: $("#cf-ciudad").value.trim() || "Montevideo" },
    retiro: { preguntar_al_terminar: $("#cf-preguntar").checked },
    plugins: { habilitados, opciones },
    voz: {
      motor: document.querySelector("input[name=motor-voz]:checked")?.value || "navegador",
      responder_hablando: $("#cf-hablar").checked,
      palabra_clave: $("#cf-palabra").value.trim() || "timai",
    },
    groq: {
      clave: $("#cf-groq-clave").value.trim(),
      modelo_chat: $("#cf-groq-modelo").value.trim() || "openai/gpt-oss-120b",
      modelo_voz: $("#cf-groq-voz").value.trim() || "whisper-large-v3-turbo",
    },
  };
  const imp = { ip: $("#cf-ip").value.trim(), serie: $("#cf-serie").value.trim(), codigo_acceso: $("#cf-codigo").value.trim() };
  const ipCambio = imp.ip !== app.config.impresora.ip || imp.serie !== app.config.impresora.serie || imp.codigo_acceso;
  if (cerrar && ipCambio) cambios.impresora = imp;
  const r = await post("/api/config", cambios);
  app.config = r.config; app.plugins = r.plugins;
  app.hayImpresora = r.hay_impresora; pintarEstado(r.estado);
  Voz.config(r.config.voz);
  $("#cf-groq-clave").value = "";
  $("#cerebro-nombre").textContent = r.cerebro;
  if (cerrar) { $("#config").close(); aviso(ipCambio ? "Guardado. Conectando con la impresora…" : "Guardado.", "ok"); }
}
$("#btn-guardar").onclick = () => guardar(true).catch((e) => aviso(e.message, "error"));

$("#btn-notif").onclick = async () => {
  if (!("Notification" in window)) return aviso("Este navegador no soporta notificaciones.", "alerta");
  const p = await Notification.requestPermission();
  aviso(p === "granted" ? "Notificaciones activadas." : "No se activaron las notificaciones.", p === "granted" ? "ok" : "alerta");
};

$("#btn-salir").onclick = async () => {
  if (!confirm("¿Cerrar Timai Desktop? Dejará de vigilar la impresora hasta que lo vuelvas a abrir.")) return;
  await post("/api/salir");
  document.body.replaceChildren(el("p", { style: "padding:40px;text-align:center", textContent: "Timai Desktop se cerró. Podés cerrar esta ventana." }));
};

conectarWS();
