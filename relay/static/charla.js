"use strict";
// Conversaciones: el cuadro para escribir, los mensajes, la respuesta que llega de a poco y la vista previa al costado.

const enCurso = new Map();   // charla -> Flujo: una respuesta sigue aunque cambies de sección

// ------------------------------------------------------------------ respuesta que va llegando
// Manda un pedido y entrega la respuesta de a pedacitos. En el celular la reemplaza local.js, que guarda las charlas ahí mismo.
async function* pedirCharla(cuerpo) {
  const r = await fetch("/api/charla", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(cuerpo) });
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).error || "Timai no contestó.");
  yield* porRenglon(r);
}
async function* porRenglon(r) {
  const lector = r.body.pipeThrough(new TextDecoderStream()).getReader();
  let b = "";
  for (;;) {
    const { value, done } = await lector.read();
    if (done) break;
    b += value;
    for (let i = b.indexOf("\n"); i >= 0; i = b.indexOf("\n")) {
      const l = b.slice(0, i);
      b = b.slice(i + 1);
      if (l.trim()) yield JSON.parse(l);
    }
  }
}

class Flujo {
  constructor(cuerpo) { this.cuerpo = cuerpo; this.texto = cuerpo.previo || ""; delete cuerpo.previo; this.oyente = null; this.final = null; this.cid = cuerpo.charla || null; }
  async correr() {
    try {
      for await (const x of pedirCharla(this.cuerpo)) this.llegar(x);
      if (!this.final) throw new Error("Se cortó la respuesta.");
    } catch (e) {
      if (!this.final) this.llegar({ t: "error", texto: /failed to fetch|networkerror|load failed/i.test(e.message) ? (app.celular ? "No hay internet." : "No llego a Timai Desktop.") : e.message });
    } finally { enCurso.delete(this.cid); }
    return this.final;
  }
  llegar(x) {
    if (x.t === "inicio") { this.cid = x.charla.id; this.charla = x.charla; this.mensaje = x.mensaje; this.hermanos = x.hermanos; if (x.texto) this.texto = x.texto; enCurso.set(this.cid, this); }
    else if (x.t === "texto") { this.texto += x.v; this.voz?.sigue(this.texto); }
    else if (x.t === "leidos") this.leidos = x.archivos;
    else if (x.t === "fin" || x.t === "error") this.final = x;
    if (this.oyente) this.oyente.llega(this, x);
    else if (x.t === "fin") { aviso(`Timai terminó de responder en «${this.charla?.titulo || "tu charla"}».`, "ok", true); }
    if (x.t === "inicio" || x.t === "fin") document.dispatchEvent(new CustomEvent("charlas"));
  }
  frenar() { if (this.cid) post(`/api/charla/${this.cid}/frenar`).catch(() => {}); }
}

// ------------------------------------------------------------------ adjuntos
const TEXTO_MAX = 100000, CON_LECTOR = /\.(pdf|docx|xlsx|pptx|odt)$/i;
async function leerAdjunto(f) {
  if (f.type.startsWith("image/") && f.type !== "image/svg+xml") {
    if (!app.ia.imagenes) aviso(app.celular ? "Todavía no puedo mirar fotos desde el celular. Sí achicarlas, sacarles el fondo o pasarlas a PDF: pedímelo." : "La IA de Timai todavía no puede mirar fotos, pero sí las achico o las paso a PDF si me lo pedís. Con una clave gratis de Gemini sí: Ajustes → IA.", "alerta");
    // La original queda a mano sin viajar con el mensaje, por si pide «pasalas a PDF».
    return Object.defineProperty({ nombre: f.name || "imagen.png", imagen: await achicarImagen(f, 1280) }, "original", { value: f });
  }
  if (f.size > 15_000_000) throw new Error(`«${f.name}» es muy grande. Puedo leer archivos de hasta 15 MB.`);
  if (CON_LECTOR.test(f.name)) {
    const { texto, nota } = await api(`/api/leer?nombre=${encodeURIComponent(f.name)}`, { method: "POST", headers: { "Content-Type": "application/octet-stream" }, body: f });
    if (nota) aviso(nota, "alerta");
    return { nombre: f.name, texto };
  }
  const t = await f.text();
  if (t.slice(0, 4000).includes("\0")) throw new Error(`«${f.name}» no lo puedo leer. Leo fotos, PDF, Word, Excel, PowerPoint, textos y código.`);
  if (t.length > TEXTO_MAX) aviso(`«${f.name}» es largo: uso la primera parte.`, "alerta");
  return { nombre: f.name, texto: t.slice(0, TEXTO_MAX) };
}
async function achicarImagen(f, lado, tipo = "image/jpeg") {
  const img = await createImageBitmap(f).catch(() => { throw new Error("No pude abrir esa imagen."); });
  const k = Math.min(1, lado / Math.max(img.width, img.height));
  const c = el("canvas", { width: Math.max(1, Math.round(img.width * k)), height: Math.max(1, Math.round(img.height * k)) });
  const x = c.getContext("2d");
  if (tipo === "image/jpeg") { x.fillStyle = "#fff"; x.fillRect(0, 0, c.width, c.height); }
  x.drawImage(img, 0, 0, c.width, c.height);
  // «auto»: con partes transparentes queda en PNG; si no tiene, JPG pesa mucho menos.
  if (tipo === "auto") { const d = x.getImageData(0, 0, c.width, c.height).data; tipo = "image/jpeg"; for (let i = 3; i < d.length; i += 4) if (d[i] < 250) { tipo = "image/png"; break; } }
  const url = c.toDataURL(tipo, 0.86);
  return url.length > 7_000_000 && lado > 500 ? achicarImagen(f, Math.round(Math.max(c.width, c.height) * 0.7), tipo) : url;
}

// ------------------------------------------------------------------ cuadro para escribir
// Modos: cambian cómo trabaja la IA en ese pedido. Se eligen en el «+» o escribiendo «/».
const MODOS = {
  pagina: { ico: "globo", texto: "Página o app", ejemplo: "Contame qué página, juego o app querés…" },
  estudiar: { ico: "libro", texto: "Estudiar", ejemplo: "¿Qué tema tenés que estudiar?" },
  internet: { ico: "lupa", texto: "Buscar en internet", ejemplo: "¿Qué querés averiguar?" },
  navegar: { ico: "senalar", texto: "Navegar por vos", ejemplo: "¿Qué hago en internet por vos?" },
  hablada: { ico: "mic", texto: "Hablando", ejemplo: "" },
};
// Un conector también es un modo: «c:notion».
const comoEs = (m) => MODOS[m] || comoConector(app.conectores?.find((c) => `c:${c.id}` === m));
const comoConector = (c) => ({ ico: "enchufe", logo: c?.logo, texto: c?.nombre || "Conector", ejemplo: "Decime qué buscar o qué hacer ahí…" });
const dibujoDe = (x, lado) => (x.logo ? logoDe(x.logo, lado + 2) : icono(x.ico, lado));
// opciones: modos (cuáles ofrece), mas (otras opciones del «+»), borrador (clave para no perder lo escrito)
function redactor({ ejemplo = "Escribile a Timai…", alEnviar, alFrenar, alHablada, extras = [], pensar = true, compacto = false, modos = [], mas = [], borrador = "" }) {
  const texto = el("textarea", { rows: 1, placeholder: ejemplo, "aria-label": ejemplo });
  const lista = el("div", { className: "adjuntos" });
  const archivos = el("input", { type: "file", multiple: true, hidden: true });
  const bPensar = el("button", { type: "button", className: "ficha", title: "Tarda más y razona mejor", "aria-pressed": "false" }, icono("cerebro", 16), el("span", { textContent: "Pensar más" }));
  bPensar.onclick = () => bPensar.setAttribute("aria-pressed", String(bPensar.getAttribute("aria-pressed") !== "true"));
  const bModo = el("button", { type: "button", className: "ficha modo", hidden: true, onclick: () => poner("") });
  const bMic = botonIcono("mic", "Hablarle a Timai", () => hablar());
  const bEnviar = el("button", { type: "submit", className: "enviar", title: "Enviar (Enter)", "aria-label": "Enviar" }, icono("enviar", 20));
  const arriba = el("div", { className: "redactor-arriba" });
  const bMas = modos.length || mas.length ? botonIcono("mas", "Agregar", () => abrirMas()) : botonIcono("clip", "Agregar fotos o archivos", () => archivos.click());
  const forma = el("form", { className: "redactor" + (compacto ? " compacto" : "") }, arriba, lista, texto,
    el("div", { className: "redactor-pie" }, bMas, bModo, pensar ? bPensar : null, extras, el("span", { className: "espacio" }), bMic, alHablada && Voz.disponible ? botonIcono("onda", "Charlar hablando", alHablada) : null, bEnviar), archivos);
  let adjuntos = [], ocupado = false, modo = "", clave = borrador;

  function abrirMas() {
    menu(bMas, [
      { ico: "clip", texto: "Fotos o archivos", hacer: () => archivos.click() },
      ...modos.filter((m) => m !== "internet" || app.funciones?.buscar).map((m) => ({ ico: MODOS[m].ico, texto: MODOS[m].texto, elegido: m === modo, hacer: () => poner(m === modo ? "" : m) })), ...mas,
      modos.length && !app.celular ? { ico: "enchufe", texto: "Conectores", elegido: modo.startsWith("c:"), hacer: conectores } : null,
    ]);
  }
  function conectores() {
    const l = app.conectores || [];
    menu(bMas, [...l.filter((c) => c.cuenta), ...l.filter((c) => !c.cuenta)].slice(0, 14).map((c) => ({ ico: "enchufe", logo: c.logo, texto: c.nombre, elegido: modo === `c:${c.id}`, hacer: () => poner(modo === `c:${c.id}` ? "" : `c:${c.id}`) })).concat({ ico: "mas", texto: "Conectar otro servicio", hacer: () => ir("#/conectores") }));
  }
  function poner(m) {
    modo = m;
    bModo.hidden = !m;
    if (m) { const x = comoEs(m); bModo.replaceChildren(dibujoDe(x, 16), el("span", { textContent: x.texto }), icono("cerrar", 13)); bModo.title = `Sacar «${x.texto}»`; }
    texto.placeholder = m ? comoEs(m).ejemplo : ejemplo;
    texto.focus();
  }
  const pintar = () => {
    lista.replaceChildren(...adjuntos.map((a, i) => el("span", { className: "adjunto" },
      a.imagen ? el("img", { src: a.imagen, alt: "" }) : icono("archivo", 16), el("span", { textContent: a.nombre }),
      botonIcono("cerrar", `Sacar ${a.nombre}`, () => { adjuntos.splice(i, 1); pintar(); }))));
    estado();
  };
  const estado = () => {
    bEnviar.disabled = !ocupado && !texto.value.trim() && !adjuntos.length;
    bEnviar.replaceChildren(icono(ocupado ? "frenar" : "enviar", 20));
    bEnviar.title = ocupado ? "Frenar (Esc)" : "Enviar (Enter)";
    bEnviar.setAttribute("aria-label", ocupado ? "Frenar la respuesta" : "Enviar");
    bEnviar.classList.toggle("frenar", ocupado);
  };
  const guardar = () => { if (clave) try { texto.value ? sessionStorage.setItem(`borrador:${clave}`, texto.value) : sessionStorage.removeItem(`borrador:${clave}`); } catch (e) {} };
  const sumar = async (fs) => {
    for (const f of fs) {
      if (adjuntos.length >= 8) { aviso("Hasta 8 archivos por mensaje.", "alerta"); break; }
      try { adjuntos.push(await leerAdjunto(f)); } catch (e) { aviso(e.message, "error"); }
    }
    pintar(); texto.focus();
  };
  archivos.onchange = () => { sumar([...archivos.files]); archivos.value = ""; };
  // Excel y Word copian el texto y además una foto: ahí vale el texto.
  texto.addEventListener("paste", (e) => { const fs = [...e.clipboardData.files]; if (fs.length && !e.clipboardData.getData("text/plain").trim()) { e.preventDefault(); sumar(fs); } });
  forma.addEventListener("dragover", (e) => { e.preventDefault(); forma.classList.add("encima"); });
  forma.addEventListener("dragleave", () => forma.classList.remove("encima"));
  forma.addEventListener("drop", (e) => {
    e.preventDefault(); forma.classList.remove("encima");
    const fs = [...e.dataTransfer.files], t = e.dataTransfer.getData("text/plain");
    if (fs.length) sumar(fs); else if (t) { texto.setRangeText(t, texto.selectionStart, texto.selectionEnd, "end"); texto.oninput(); }
  });
  texto.oninput = () => {
    if (texto.value === "/" && (modos.length || mas.length)) { texto.value = ""; abrirMas(); }
    crecer(texto); estado(); guardar();
  };
  texto.onkeydown = (e) => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing && !app.celular) { e.preventDefault(); if (!ocupado) forma.requestSubmit(); } };
  // En el celular, sacarle el foco al texto hace volver la barra de abajo: el botón se corría justo al tocarlo y el toque se perdía.
  if (app.celular) forma.addEventListener("mousedown", (e) => { if (e.target.closest("button")) e.preventDefault(); });
  forma.onsubmit = (e) => {
    e.preventDefault();
    if (ocupado) return alFrenar?.();
    const t = texto.value.trim();
    if (!t && !adjuntos.length) return;
    if (app.celular) texto.blur();
    const mandar = adjuntos, elegido = modo;
    texto.value = ""; adjuntos = []; guardar(); pintar(); crecer(texto);
    if (modo) poner("");
    alEnviar(t, { adjuntos: mandar, pensar: bPensar.getAttribute("aria-pressed") === "true", modo: elegido });
  };
  // Hablando se ve lo que entendió antes de mandarlo, para poder corregirlo.
  async function hablar() {
    bMic.classList.add("escuchando");
    try {
      const t = await Voz.escuchar();
      if (!t) aviso("No escuché nada.", "alerta");
      else { texto.setRangeText((texto.value && !/\s$/.test(texto.value) ? " " : "") + t, texto.value.length, texto.value.length, "end"); texto.oninput(); texto.focus(); }
    } catch (e) { aviso(e.message, "error"); } finally { bMic.classList.remove("escuchando"); }
  }
  try { if (clave) texto.value = sessionStorage.getItem(`borrador:${clave}`) || ""; } catch (e) {}
  if (texto.value) requestAnimationFrame(() => crecer(texto));
  estado();
  return {
    nodo: forma, sumar,
    ocupado(v) { ocupado = v; estado(); },
    arriba(...n) { arriba.replaceChildren(...n.filter(Boolean)); },
    foco() { if (!app.celular) texto.focus(); },
    poner(t, m = "") { texto.value = t; if (m || modo) poner(m); crecer(texto); estado(); guardar(); texto.focus(); texto.setSelectionRange(t.length, t.length); },
    borrador(c) { clave = c; },
  };
}

// ------------------------------------------------------------------ acciones que piden confirmar
async function ejecutarConConfirmacion(accion, args, preguntar) {
  let r = await post(`/api/accion/${accion}`, args);
  for (let i = 0; i < 2 && !r.ok; i++) {
    if (r.texto.startsWith("PIEZA_EN_CAMA")) {
      if (!(await preguntar("Parece que la pieza anterior sigue en la cama. ¿Ya la sacaste?"))) return { ok: false, texto: "Ok, no imprimo." };
      args = { ...args, forzar: true };
    } else if (r.texto.startsWith("FILAMENTO")) {
      if (!(await preguntar(`${r.texto.replace(/^FILAMENTO: /, "")} ¿Imprimo igual?`))) return { ok: false, texto: "Ok, no imprimo." };
      args = { ...args, forzar_filamento: true };
    } else break;
    r = await post(`/api/accion/${accion}`, args);
  }
  return r;
}

// En modo código la respuesta trae los archivos enteros: mientras llega se muestra solo el texto y qué está escribiendo.
function resumirCodigo(crudo) {
  const archivos = [];
  let texto = crudo.replace(/<(archivo|cambio)\s+ruta="([^"\n]+)"\s*>([\s\S]*?)(<\/\1>|$)/g, (_, tipo, ruta, cuerpo, cierre) => {
    archivos.push({ ruta, renglones: cuerpo.trim() ? cuerpo.trim().split("\n").length : 0, listo: !!cierre, tipo });
    return "";
  });
  texto = texto.replace(/<(a|ar|arc|arch|archi|archiv|archivo|c|ca|cam|camb|cambi|cambio)(\s[^>]*)?$/, "").replace(/\n{3,}/g, "\n\n").trim();
  return { texto, archivos };
}

// ------------------------------------------------------------------ hilo de mensajes
class Hilo {
  // opciones: tipo, proyecto, redactor(opciones), alCambiar(charla), alFin(x, nodo), extra() → campos para el pedido, bienvenida
  constructor(opciones) {
    this.o = { tipo: "chat", ...opciones };
    this.charla = null;
    this.lista = el("div", { className: "hilo-lista", role: "log", "aria-live": "off" });
    this.caja = el("div", { className: "hilo" }, this.lista);
    this.red = redactor({ ...this.o.redactor, alEnviar: (t, x) => this.enviar(t, x), alFrenar: () => this.flujo?.frenar(), alHablada: this.o.tipo === "chat" && typeof Hablada !== "undefined" ? () => Hablada.abrir(this) : null });
    this.pegado = true;
    this.lista.addEventListener("correr", (e) => { this.enviar(e.detail); });
    this.caja.addEventListener("scroll", () => { this.pegado = this.caja.scrollHeight - this.caja.scrollTop - this.caja.clientHeight < 90; });
  }
  get vacio() { return !this.lista.childElementCount; }
  bajar(forzar) { if (forzar || this.pegado) this.caja.scrollTop = this.caja.scrollHeight; }

  async cargar(cid, todo = false) {
    const d = await api(`/api/charla/${encodeURIComponent(cid)}${todo ? "?todo=1" : ""}`);
    this.charla = d.charla;
    this.lista.replaceChildren(...d.mensajes.map((m, i) => this.pintar(m, i === d.mensajes.length - 1)));
    if (d.antes) this.lista.prepend(boton("Ver los mensajes de antes", () => intentar(async () => {
      const abajo = this.caja.scrollHeight - this.caja.scrollTop;   // lo que se estaba leyendo queda en el mismo lugar
      await this.cargar(cid, true);
      requestAnimationFrame(() => { this.caja.scrollTop = this.caja.scrollHeight - abajo; });
    }), { clase: "btn ver-antes" }));
    const f = enCurso.get(cid);
    if (f) this.engancharse(f);
    else if (d.mensajes.length && d.mensajes.at(-1).rol === "yo") this.lista.append(this.nodoError({ texto: "Este mensaje quedó sin respuesta." }, d.mensajes.at(-1)));
    this.bajar(true);
    requestAnimationFrame(() => this.bajar(true));
    // Se llegó desde la búsqueda: va derecho al mensaje encontrado, aunque sea de hace mucho.
    const busca = app.irA; app.irA = null;
    if (busca?.charla !== cid || !busca.mensaje) return;
    if (d.antes && !d.mensajes.some((m) => m.id === busca.mensaje)) { app.irA = busca; return this.cargar(cid, true); }
    const nodo = [...this.lista.children].find((n) => n.m?.id === busca.mensaje);
    if (!nodo) return;
    this.pegado = false;
    nodo.classList.add("hallado"); setTimeout(() => nodo.classList.remove("hallado"), 2600);
    const mostrar = () => nodo.scrollIntoView({ block: nodo.offsetHeight > this.caja.clientHeight * .7 ? "start" : "center" });
    setTimeout(mostrar, 60); setTimeout(mostrar, 500);   // otra vez cuando los dibujos y las páginas ya tomaron su alto
  }
  soltar() { if (this.flujo) this.flujo.oyente = null; }
  // «‹ 2/3 ›»: ver otra versión de un mensaje, con lo que siguió después.
  async version(id) {
    if (this.flujo) return aviso("Esperá a que termine de responder.", "alerta");
    const alto = this.caja.scrollTop;
    await intentar(async () => { await post(`/api/charla/${this.charla.id}`, { version: id }); await this.cargar(this.charla.id); });
    this.caja.scrollTop = alto;
    this.o.alVersion?.();
  }
  versiones(m) {
    const h = m.hermanos || [], i = h.indexOf(m.id);
    if (h.length < 2 || i < 0) return null;
    const atras = botonIcono("volver", "Versión anterior", () => this.version(h[i - 1])), sig = botonIcono("adelante", "Versión siguiente", () => this.version(h[i + 1]));
    atras.disabled = !i; sig.disabled = i === h.length - 1;
    return el("span", { className: "msj-versiones" }, atras, el("small", { textContent: `${i + 1}/${h.length}` }), sig);
  }

  // --- mandar
  async enviar(texto, { adjuntos = [], pensar = false, voz = false, desde = null, modo = "" } = {}) {
    if (this.flujo) { aviso("Esperá a que termine de responder, o frenalo.", "alerta"); return null; }
    if (modo === "navegar") { navegarPorVos(texto); return null; }
    if (typeof tarjetasDeEnlace !== "undefined" && !modo && !adjuntos.length && !desde) try { const m = await tarjetasDeEnlace(texto); if (m) { app.mazoLlego = m; ir("#/repaso/llego"); return null; } } catch (e) { aviso(e.message, "alerta"); return null; }
    if (typeof pideRepasar !== "undefined" && !modo && !adjuntos.length && !desde && pideRepasar(texto) !== null && await abrirRepaso(pideRepasar(texto)).catch(() => false)) return null;
    if (typeof pideFotos !== "undefined" && !modo && !desde) { const m = pideFotos(texto, adjuntos, !this.charla?.id); if (m) { app.fotosLlegan = m; ir("#/fotos"); return null; } }
    if (typeof Curriculum !== "undefined" && !modo && !adjuntos.length && !desde && !this.charla?.id) { const m = Curriculum.pide(texto); if (m) { app.cvLlega = m; ir("#/curriculum"); return null; } }
    if (typeof avisaEscrito !== "undefined" && !modo && !adjuntos.length && !desde && await avisaEscrito(texto).catch(() => false)) return null;
    if (this.o.antes) await this.o.antes();
    $$(".seguir-corte", this.lista).forEach((n) => n.remove());
    const propio = { rol: "yo", texto, extra: { ...(adjuntos.length ? { adjuntos } : {}), ...(modo ? { modo } : {}) } };
    this.lista.append(this.pintar(propio));
    const f = new Flujo({ charla: this.charla?.id, proyecto: this.o.proyecto, tipo: this.o.tipo, texto, adjuntos, pensar, desde, modo: modo.startsWith("c:") ? undefined : modo || undefined, conector: modo.startsWith("c:") ? modo.slice(2) : undefined, temporal: this.temporal || undefined, ...(this.o.extra?.() || {}) });
    f.propio = propio;
    if (voz && Voz.cfg.responder_hablando) f.voz = Voz.enVivo();
    this.engancharse(f);
    this.bajar(true);
    this.o.alEmpezar?.();
    let x = await f.correr();
    for (let i = 0; i < 2 && x?.cortado && x.mensaje && ultimaPagina(x.texto)?.cerrada === false; i++) x = await this.seguir(x.mensaje);   // una página a medias no sirve: la termina sola
    this.o.alTerminar?.();
    if (f.voz && x?.texto && (f.voz.empezo || !x.confirmar)) await (f.voz.empezo ? f.voz.fin(x.confirmar ? "" : x.texto) : Voz.hablar(x.datos?.makerworld ? x.texto.split("\n").pop() : x.texto));
    return x;
  }
  // Un cambio hecho sin IA (tus datos, otros colores) queda como una versión más de la página.
  ponerPagina(codigo, dije) {
    if (this.flujo) return aviso("Esperá a que termine de responder.", "alerta");
    return intentar(async () => { await post(`/api/charla/${this.charla.id}`, { pagina: codigo, dije }); await this.cargar(this.charla.id); this.o.alVersion?.(); });
  }
  // Sigue una respuesta que se cortó por larga, en el mismo mensaje.
  async seguir(id) {
    const n = $$(".msj.timai", this.lista).find((x) => x.m?.id === id);
    if (this.flujo || !n) return null;
    const f = new Flujo({ charla: this.charla.id, seguir: id, previo: n.m.texto });
    n.remove();
    this.engancharse(f);
    return f.correr();
  }
  get paginas() { return $$(".msj.timai", this.lista).map((n) => n.m && ultimaPagina(n.m.texto)).filter((p) => p?.cerrada); }
  engancharse(f) {
    this.flujo = f;
    f.oyente = this;
    this.red.ocupado(true);
    this.vivo = this.armarNodo();
    this.vivo.cuerpo.append(el("div", { className: "pensando", role: "status" }, el("i"), el("i"), el("i"), el("span", { textContent: "Pensando…" })));
    this.lista.append(this.vivo.nodo);
    if (f.texto) this.pintarVivo();
  }
  llega(f, x) {
    if (x.t === "inicio") {
      if (f.propio) {
        Object.assign(f.propio, { id: x.mensaje, hermanos: x.hermanos });
        if (x.hermanos?.length > 1) $$(".msj.yo", this.lista).find((n) => n.m === f.propio)?.replaceWith(this.pintar(f.propio));
      }
      const nueva = !this.charla;
      this.charla = x.charla;
      this.o.alCambiar?.(x.charla, nueva);
    } else if (x.t === "texto") {
      this.pendiente ||= setTimeout(() => { this.pendiente = null; if (this.flujo === f) this.pintarVivo(); }, 60);
    } else if (x.t === "estado") {
      this.vivo.cuerpo.append(el("div", { className: "pensando", role: "status" }, el("i"), el("i"), el("i"), el("span", { textContent: x.texto })));
      this.bajar();
    } else if (x.t === "leidos" && x.archivos.length) {
      const s = $(".pensando span", this.vivo.nodo);
      if (s) s.textContent = `Leyendo ${x.archivos.slice(0, 3).join(", ")}${x.archivos.length > 3 ? ` y ${x.archivos.length - 3} más` : ""}…`;
    } else if (x.t === "fin" || x.t === "error") {
      clearTimeout(this.pendiente); this.pendiente = null;
      this.flujo = null;
      this.red.ocupado(false);
      let nodo;
      if (x.t === "error" && (x.volver || f.cuerpo.seguir)) {   // rehacer o seguir falló: queda la respuesta que ya estaba
        this.cargar(this.charla.id).then(() => { this.lista.append(this.nodoError(x, null)); this.bajar(true); });
        return;
      }
      if (x.t === "error") {
        nodo = this.nodoError(x, f.propio || { id: f.mensaje, texto: f.cuerpo.texto, extra: { adjuntos: f.cuerpo.adjuntos } });
        if (f.texto) { this.pintarVivo(f); this.vivo.nodo.after(nodo); } else this.vivo.nodo.replaceWith(nodo);
      } else {
        nodo = this.pintar({ id: x.mensaje, rol: "timai", texto: x.texto, extra: x, confirmar: x.confirmar, hermanos: x.hermanos }, true);
        this.vivo.nodo.replaceWith(nodo);
        avisarLector(x.texto);
        this.o.alFin?.(x, nodo);
      }
      this.bajar();
    }
  }
  pintarVivo(f = this.flujo) {
    const cuerpo = this.vivo.cuerpo;
    if (this.o.tipo === "codigo") {
      const { texto, archivos } = resumirCodigo(f.texto);
      cuerpo.replaceChildren(markdown(texto), ...archivos.map((a) => el("div", { className: "escribiendo" + (a.listo ? " listo" : "") }, icono(a.listo ? "tilde" : "lapiz", 16),
        el("b", { textContent: a.ruta }), el("small", { textContent: a.tipo === "cambio" ? "cambio" : `${a.renglones} rengl${a.renglones === 1 ? "ón" : "ones"}` }))));
    } else {
      cuerpo.replaceChildren(markdown(f.texto, { fichas: !!this.o.alVer, vivo: true, alVer: this.o.alVer }));
      const p = ultimaPagina(f.texto);
      if (p) this.o.alHacer?.(p);
    }
    cuerpo.classList.add("llegando");
    this.bajar();
  }

  // --- mostrar
  armarNodo() {
    const cuerpo = el("div", { className: "msj-cuerpo" });
    return { cuerpo, nodo: el("article", { className: "msj timai" }, el("img", { className: "msj-cara", src: "icono.svg?v=5", alt: "Timai" }), cuerpo) };
  }
  pintar(m, ultimo = false) {
    return m.rol === "yo" ? this.pintarMio(m) : this.pintarTimai(m, ultimo);
  }
  pintarMio(m) {
    const adj = (m.extra?.adjuntos || []).map((a) => a.imagen ? el("img", { className: "msj-foto", src: a.imagen, alt: a.nombre }) : el("span", { className: "adjunto" }, icono("archivo", 16), el("span", { textContent: a.nombre })));
    const texto = m.texto ? el("div", { className: "msj-texto", textContent: m.texto }) : null;
    const nodo = el("article", { className: "msj yo" }, adj.length ? el("div", { className: "adjuntos" }, adj) : null, texto, m.extra?.modo ? el("small", { className: "tenue msj-modo" }, dibujoDe(comoEs(m.extra.modo), 13), comoEs(m.extra.modo).texto) : null,
      el("div", { className: "msj-acciones" }, this.versiones(m), botonIcono("copiar", "Copiar", () => copiar(m.texto)), botonIcono("lapiz", "Editar y volver a mandar", () => this.editar(m, nodo))));
    nodo.m = m;
    return nodo;
  }
  pintarTimai(m, ultimo) {
    const { nodo, cuerpo } = this.armarNodo();
    const x = m.extra || {};
    nodo.m = m;
    const md = markdown(m.texto || "", { alVer: this.o.alVer, fichas: !!this.o.alVer, corre: ultimo });
    cuerpo.append(md);
    if (x.fuentes?.length) { citar(md, x.fuentes); cuerpo.append(listaFuentes(x.fuentes)); }
    if (x.memoria) cuerpo.append(el("div", { className: "nota-memoria" }, icono("pin", 15), el("span", { textContent: `Lo voy a recordar: ${x.memoria}` }), el("a", { href: "#/ajustes/memoria", textContent: "Ver" })));
    if (x.sin_ia) cuerpo.append(tarjetaSinIA());
    this.pintarDatos(cuerpo, x.datos);
    if (m.confirmar) cuerpo.append(this.botonesConfirmar(m.confirmar));
    if (x.cambios?.length) this.o.pintarCambios?.(cuerpo, x.cambios, ultimo);
    const leer = botonIcono("parlante", "Leer en voz alta", () => { if (Voz.hablando) Voz.callar(); else Voz.hablar(m.texto, true); });
    const guardar = botonIcono("bajar", "Guardar o compartir", () => menuGuardar(guardar, tituloDe(m.texto, this.charla?.titulo), [md]));
    cuerpo.append(el("div", { className: "msj-acciones" }, this.versiones(m), botonIcono("copiar", "Copiar", () => copiarConFormato(m.texto, md)), leer, m.texto ? guardar : null,
      m.id ? botonIcono("rehacer", "Hacer otra versión", () => this.rehacer(nodo)) : null,
      x.ia ? botonIcono("bandera", "Avisar que esta respuesta está mal", () => reportar(m.texto)) : null,
      x.ia ? el("small", { className: "tenue", textContent: `${x.ia} · puede equivocarse${x.restan != null && x.restan <= 5 ? ` · ${x.restan ? `te quedan ${x.restan}` : "era la última"} de hoy` : ""}` }) : null));
    if (x.cortado && ultimo) cuerpo.append(el("div", { className: "seguir-corte" }, el("span", { className: "tenue", textContent: "Quedó cortada por larga." }), boton("Seguir", () => this.seguir(m.id), { ico: "seguir", clase: "btn chico" })));
    return nodo;
  }
  pintarDatos(cuerpo, datos) {
    for (const a of datos?.archivos_pc || []) cuerpo.append(boton(`Abrir ${a.nombre}`, () => accion("abrir_archivo", { ruta: a.ruta }), { ico: "archivo", clase: "btn chico cortado", titulo: a.ruta }));
    const mw = datos?.makerworld;
    if (!mw) return;
    if (mw.modelos.length) cuerpo.append(el("div", { className: "modelos" }, mw.modelos.map((mo) => el("a", { className: "modelo", href: mo.enlace, target: "_blank", rel: "noopener" },
      el("img", { src: mo.imagen, alt: "", loading: "lazy" }), el("span", { textContent: mo.titulo })))));
    cuerpo.append(el("p", {}, el("a", { href: mw.enlace, target: "_blank", rel: "noopener", textContent: "Ver la búsqueda en MakerWorld" })));
  }
  botonesConfirmar(c) {
    const fila = el("div", { className: "fila" });
    const responder = async (si) => {
      $$("button", fila).forEach((b) => (b.disabled = true));
      const x = si ? await ejecutarConConfirmacion(c.accion, c.args, (p) => confirmar(p, "")).catch((e) => ({ ok: false, texto: e.message })) : { ok: true, texto: "Ok, no hago nada." };
      const n = markdown(x.texto); n.classList.add(x.ok ? "tenue" : "mal"); fila.replaceWith(n);
    };
    fila.append(boton("Sí, hacelo", () => responder(true), { clase: "btn primario" }), boton("No", () => responder(false)));
    fila.responder = responder;
    return fila;
  }
  nodoError(x, m) {
    const { nodo, cuerpo } = this.armarNodo();
    nodo.classList.add("error");
    cuerpo.append(el("p", { textContent: x.texto }), el("div", { className: "fila" },
      m ? boton("Reintentar", () => this.repetir(m, m.texto), { ico: "rehacer", clase: "btn chico" }) : null,
      x.ia && !app.celular ? el("a", { className: "btn chico", href: "#/ajustes/ia", textContent: "Ajustes de IA" }) : null));
    return nodo;
  }

  // --- rehacer y editar
  rehacer(nodo) {
    let n = nodo.previousElementSibling;
    while (n && !n.classList.contains("yo")) n = n.previousElementSibling;
    if (n) this.repetir(n.m, n.m.texto);
  }
  repetir(m, texto) {
    if (this.flujo) return aviso("Esperá a que termine de responder.", "alerta");
    const n = $$(".msj.yo", this.lista).find((y) => y.m === m || (m.id && y.m.id === m.id));
    if (n) { while (n.nextSibling) n.nextSibling.remove(); n.remove(); }
    this.enviar(texto, { adjuntos: m.extra?.adjuntos || [], desde: m.id || null, modo: m.extra?.modo || "" });
  }
  editar(m, nodo) {
    const t = el("textarea", { value: m.texto, rows: 2 });
    const caja = el("div", { className: "editar" }, t, el("div", { className: "fila final" }, boton("Cancelar", () => caja.replaceWith(nodo)),
      boton("Mandar", () => { const v = t.value.trim(); if (!v) return; caja.replaceWith(nodo); this.repetir(m, v); }, { clase: "btn primario" })));
    nodo.replaceWith(caja);
    crecer(t, 400); t.oninput = () => crecer(t, 400); t.focus();
  }
}

// Las citas [1] que pone la IA llevan a la fuente.
function citar(raiz, fuentes) {
  const pasos = document.createTreeWalker(raiz, NodeFilter.SHOW_TEXT), nodos = [];
  while (pasos.nextNode()) if (/\[\d{1,2}\]/.test(pasos.currentNode.data) && !pasos.currentNode.parentElement.closest("pre, code, a")) nodos.push(pasos.currentNode);
  for (const n of nodos) n.replaceWith(...n.data.split(/(\[\d{1,2}\])/).map((s) => {
    const f = /^\[\d{1,2}\]$/.test(s) && fuentes[parseInt(s.slice(1), 10) - 1];
    return f ? el("a", { className: "cita", href: f.url, target: "_blank", rel: "noopener noreferrer", title: f.titulo, textContent: s.slice(1, -1) }) : s;
  }));
}
const listaFuentes = (fuentes) => el("details", { className: "fuentes" }, el("summary", {}, icono("globo", 15), el("span", { textContent: `${fuentes.length} fuente${fuentes.length === 1 ? "" : "s"}` })),
  el("ol", {}, fuentes.map((f) => el("li", {}, el("a", { href: f.url, target: "_blank", rel: "noopener noreferrer", textContent: f.titulo }), el("small", { textContent: ` ${new URL(f.url).hostname.replace(/^www\./, "")}` })))));
// El hilo cambia con cada pedacito: a los lectores de pantalla se les cuenta la respuesta entera, una vez.
function avisarLector(texto) {
  let n = $("#lector");
  if (!n) document.body.append(n = el("div", { id: "lector", className: "solo-lector", "aria-live": "polite" }));
  n.textContent = "Timai: " + texto.replace(/```[\s\S]*?(```|$)/g, " (te dejé algo para ver) ").replace(/[*_#`|]/g, "").slice(0, 1500);
}
const tituloDe = (texto, otro) => (texto.match(/^#{1,3}\s+(.+)$/m)?.[1] || otro || "Timai").replace(/[*_`]/g, "").slice(0, 70);
const AQUI = () => (app.celular ? "este celular" : "esta PC");

async function reportar(texto) {
  const r = await dialogo({
    titulo: "¿Qué estuvo mal?", aceptar: "Mandar", texto: "Se manda a Timai Tec esta respuesta y lo que escribas acá. Nada más de tu charla.",
    campos: [{ id: "motivo", etiqueta: "Motivo", tipo: "elegir", opciones: ["Es falsa o inventada", "Es ofensiva o peligrosa", "No hizo lo que pedí", "Otra cosa"].map((t) => [t, t]) }, { id: "mas", etiqueta: "Contanos más (opcional)", tipo: "largo", filas: 3 }],
  });
  if (r) intentar(async () => { await post("/api/reportar", { motivo: r.motivo + (r.mas ? `. ${r.mas}` : ""), texto }); aviso("Gracias, lo vamos a mirar.", "ok"); });
}

function tarjetaSinIA() {
  if (!app.celular && !app.cuenta?.vinculado) return el("div", { className: "conectar-ia" }, el("div", {}, el("b", { textContent: "La IA viene incluida con tu cuenta" }), el("p", { textContent: "Es gratis. Sin cuenta podés abrir las páginas ya hechas, diseñar, armar piezas en 3D y repasar con tus tarjetas." })), boton("Entrar", () => entrarCuenta(), { clase: "btn primario" }));
  const jefe = app.ia.admin, url = `${app.cuenta?.url || ""}/admin`;
  return el("div", { className: "conectar-ia" }, el("div", {}, el("b", { textContent: jefe ? "Falta la clave de la IA" : "La IA de Timai todavía no está prendida" }),
    el("p", { textContent: jefe ? "Ponela una vez en el panel de administrador y les anda a todos. La de Groq es gratis." : app.celular ? "Estamos en eso. Mientras tanto podés abrir las páginas ya hechas." : "Mientras tanto podés usar una clave gratis tuya, de Groq o de Google Gemini. Se hace una sola vez." })),
    jefe ? el("a", { className: "btn primario", href: url, target: "_blank", rel: "noopener", textContent: "Abrir el panel" }) : app.celular ? null : el("a", { className: "btn primario", href: "#/ajustes/ia", textContent: "Conectar" }));
}

// ------------------------------------------------------------------ sección Chat (también es el inicio: ver inicio.js)
Vistas.chat = {
  montar(raiz, [cid, ver]) {
    let senalado = null;
    const senalar = (x) => {
      senalado = x;
      hilo.red.arriba(x ? el("span", { className: "adjunto senalado" }, icono("senalar", 15), el("span", { textContent: x.nombre }), botonIcono("cerrar", "Soltar", () => senalar(null))) : null);
      if (x) hilo.red.foco();
    };
    const panel = new PanelVista({
      alArreglar: (t) => { if (app.celular) panel.cerrar(); hilo.enviar(`La página da este error: ${t}. Arreglalo.`); },
      alSenalar: (x) => { if (app.celular) panel.cerrar(); senalar(x); }, versiones: () => hilo.paginas,
      alPedir: (t) => { if (app.celular) panel.cerrar(); hilo.enviar(t); }, alCambiar: (codigo, dije) => hilo.ponerPagina(codigo, dije),
    });
    const titulo = el("button", { type: "button", className: "titulo-charla", title: "Opciones de esta charla", onclick: () => menuCharla(titulo, hilo.charla) });
    const cab = el("header", { className: "vista-cab", hidden: true }, titulo);
    const alCambiar = (charla) => {
      history.replaceState(history.state, "", `#/chat/${charla.id}`);
      hilo.red.borrador(charla.id);
      titulo.replaceChildren(el("span", { textContent: charla.temporal ? "Charla temporal: no se guarda" : charla.titulo }), charla.temporal ? "" : icono("abajo", 15));
      cab.hidden = false;
      marcarNav();
    };
    const hilo = new Hilo({
      redactor: { ejemplo: "Pedime lo que quieras…", borrador: cid || "nueva", modos: ["pagina", "estudiar", "internet", ...(app.celular ? [] : ["navegar"])], mas: [{ ico: "diseno", texto: "Un diseño", hacer: () => ir("#/diseno") }].filter(() => !app.celular) }, alCambiar, alVer: (c, l) => panel.abrir(c, l),
      extra: () => { const d = { pagina: panel.abierto || (app.celular && hilo.paginas.length > 0), senalado: senalado?.html, mirando: panel.abierto && !panel.enVivo ? panel.codigo : undefined }; senalar(null); return d; },
      alVersion: () => { const p = hilo.paginas.at(-1); if (p && panel.abierto) panel.abrir(p.codigo, p.lengua); },
      alTerminar: () => { if (panel.enVivo) panel.cerrar(); },
      alEmpezar: () => { raiz.classList.remove("vacia"); inicio?.remove(); bTemporal.hidden = true; panel.cerradoPorVos = false; },
      // En el celular la vista previa ocupa toda la pantalla: se abre solo cuando tocás la tarjeta.
      alHacer: (p) => app.celular || (p.cerrada ? panel.codigo !== p.codigo && panel.vivo(p.codigo, p.lengua) : panel.vivo(p.codigo, p.lengua)),
      alFin: (x) => {
        const p = ultimaPagina(x.texto);
        if (p?.cerrada && !panel.cerradoPorVos && (!app.celular || panel.abierto)) panel.abrir(p.codigo, p.lengua);
        else if (panel.enVivo && !x.cortado) panel.cerrar();
      },
    });
    // Charla temporal: queda en la memoria de la app y se olvida al cerrarla.
    const bTemporal = el("button", { type: "button", className: "ficha temporal", title: "No se guarda, ni Timai recuerda nada de ella", "aria-pressed": "false", hidden: !!cid, onclick: () => {
      hilo.temporal = !hilo.temporal;
      bTemporal.setAttribute("aria-pressed", String(hilo.temporal));
      inicio?.temporal(hilo.temporal);
      hilo.red.foco();
    } }, icono("candado", 15), el("span", { textContent: "Charla temporal" }));
    const col = el("div", { className: "chat-col" }, cab, bTemporal, hilo.caja, el("div", { className: "chat-pie" }, hilo.red.nodo));
    raiz.append(col, panel.nodo);
    raiz.classList.add("vista-chat");
    let inicio = null;
    if (cid) {
      hilo.cargar(cid).then(() => {
        alCambiar(hilo.charla);
        const p = hilo.paginas.at(-1);
        if (p && (ver || innerWidth > 1100) && !hilo.flujo) panel.abrir(p.codigo, p.lengua);
      }).catch((e) => { aviso(e.message, "alerta"); ir("#/"); });
    } else {
      raiz.classList.add("vacia");
      inicio = armarInicio(hilo, col);
      hilo.red.foco();
      if (app.paraChat) { hilo.red.poner(app.paraChat.texto, app.paraChat.modo); app.paraChat = null; }
    }
    return {
      hilo,
      alEvento(tipo) { if (tipo === "hola" || tipo === "ia" || tipo === "funciones") inicio?.actualizar(); },
      soltar(archivos) { hilo.red.sumar(archivos); },
      cerrarPanel() { if (panel.abierto) panel.cerrar(); },
      tecla(e) { if (e.key === "Escape" && !$("dialog[open], .menu")) { if (Voz.hablando) Voz.callar(); else if (hilo.flujo) hilo.flujo.frenar(); else if (panel.abierto && innerWidth <= 1100) panel.cerrar(); } },
      tituloNuevo(c) { if (hilo.charla?.id === c.id) { hilo.charla = c; $("span", titulo).textContent = c.titulo; } },
      salir() { hilo.soltar(); panel.soltar(); },
    };
  },
};

function menuCharla(ancla, c, despues) {
  if (!c || c.temporal) return;
  const listo = (x) => { document.dispatchEvent(new CustomEvent("charlas")); if (x) vistaActual?.tituloNuevo?.(x); despues?.(); };
  menu(ancla, [
    { ico: "lapiz", texto: "Cambiar nombre", hacer: async () => { const r = await dialogo({ titulo: "Nombre de la charla", campos: [{ id: "titulo", etiqueta: "Nombre", valor: c.titulo }], aceptar: "Guardar" }); if (r?.titulo) intentar(async () => listo((await post(`/api/charla/${c.id}`, { titulo: r.titulo })).charla)); } },
    { ico: "pin", texto: c.fijada ? "Dejar de fijar" : "Fijar arriba", hacer: () => intentar(async () => listo((await post(`/api/charla/${c.id}`, { fijada: !c.fijada })).charla)) },
    { ico: "bajar", texto: "Guardar o compartir", hacer: () => intentar(async () => {
      const { mensajes } = await api(`/api/charla/${c.id}?todo=1`);
      const nodos = mensajes.map((m) => el("section", {}, el("h3", { textContent: m.rol === "yo" ? "Vos" : "Timai" }), markdown(m.texto || "")));
      menuGuardar(ancla, c.titulo, nodos, mensajes.map((m) => `**${m.rol === "yo" ? "Vos" : "Timai"}**\n\n${m.texto}`).join("\n\n---\n\n"));
    }) },
    app.celular ? null : { ico: "proyectos", texto: "Mover a un proyecto", hacer: () => intentar(async () => {
      const { proyectos } = await api("/api/proyectos");
      if (!proyectos.length) return aviso("Todavía no tenés proyectos.", "alerta");
      const r = await dialogo({ titulo: "Mover a un proyecto", aceptar: "Mover", campos: [{ id: "p", etiqueta: "Proyecto", tipo: "elegir", valor: c.proyecto_id || "", opciones: [["", "Ninguno"], ...proyectos.map((p) => [p.id, p.nombre])] }] });
      if (r) listo((await post(`/api/charla/${c.id}`, { proyecto: r.p })).charla);
    }) },
    { ico: "tacho", texto: "Borrar", peligro: true, hacer: async () => {
      if (!(await confirmar("¿Borrar esta charla?", `«${c.titulo}» se borra de ${AQUI()} y no se puede recuperar.`, "Borrar", true))) return;
      intentar(async () => { await post(`/api/charla/${c.id}`, { borrar: true }); listo(); if (location.hash === `#/chat/${c.id}`) ir("#/"); });
    } },
  ]);
}
