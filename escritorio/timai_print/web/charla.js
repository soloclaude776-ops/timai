"use strict";
// Conversaciones: el cuadro para escribir, los mensajes, la respuesta que llega de a poco y la vista previa al costado.

const enCurso = new Map();   // charla -> Flujo: una respuesta sigue aunque cambies de sección

// ------------------------------------------------------------------ respuesta que va llegando
class Flujo {
  constructor(cuerpo) { this.cuerpo = cuerpo; this.texto = ""; this.oyente = null; this.final = null; this.cid = cuerpo.charla || null; }
  async correr() {
    try {
      const r = await fetch("/api/charla", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(this.cuerpo) });
      if (!r.ok) throw new Error((await r.json().catch(() => ({}))).error || "Timai no contestó.");
      const lector = r.body.pipeThrough(new TextDecoderStream()).getReader();
      let b = "";
      for (;;) {
        const { value, done } = await lector.read();
        if (done) break;
        b += value;
        for (let i = b.indexOf("\n"); i >= 0; i = b.indexOf("\n")) {
          const l = b.slice(0, i);
          b = b.slice(i + 1);
          if (l.trim()) this.llegar(JSON.parse(l));
        }
      }
      if (!this.final) throw new Error("Se cortó la respuesta.");
    } catch (e) {
      if (!this.final) this.llegar({ t: "error", texto: e.message === "Failed to fetch" ? "No llego a Timai Desktop." : e.message });
    } finally { enCurso.delete(this.cid); }
    return this.final;
  }
  llegar(x) {
    if (x.t === "inicio") { this.cid = x.charla.id; this.charla = x.charla; this.mensaje = x.mensaje; enCurso.set(this.cid, this); }
    else if (x.t === "texto") this.texto += x.v;
    else if (x.t === "leidos") this.leidos = x.archivos;
    else if (x.t === "fin" || x.t === "error") this.final = x;
    if (this.oyente) this.oyente.llega(this, x);
    else if (x.t === "fin") { aviso(`Timai terminó de responder en «${this.charla?.titulo || "tu charla"}».`, "ok", true); }
    if (x.t === "inicio" || x.t === "fin") document.dispatchEvent(new CustomEvent("charlas"));
  }
  frenar() { if (this.cid) post(`/api/charla/${this.cid}/frenar`).catch(() => {}); }
}

// ------------------------------------------------------------------ adjuntos
const TEXTO_MAX = 100000;
async function leerAdjunto(f) {
  if (f.type.startsWith("image/") && f.type !== "image/svg+xml") return { nombre: f.name || "imagen.png", imagen: await achicarImagen(f, 1280) };
  if (f.size > 2_000_000) throw new Error(`«${f.name}» es muy grande. Puedo leer textos de hasta 2 MB.`);
  const t = await f.text();
  if (t.slice(0, 4000).includes("\0")) throw new Error(`«${f.name}» no es de texto. Por ahora leo fotos, textos y código.`);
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
  return c.toDataURL(tipo, 0.86);
}

// ------------------------------------------------------------------ cuadro para escribir
function redactor({ ejemplo = "Escribile a Timai…", alEnviar, alFrenar, extras = [], pensar = true, compacto = false }) {
  const texto = el("textarea", { rows: 1, placeholder: ejemplo, "aria-label": ejemplo });
  const lista = el("div", { className: "adjuntos" });
  const archivos = el("input", { type: "file", multiple: true, hidden: true });
  const bPensar = el("button", { type: "button", className: "ficha", title: "Tarda más y razona mejor", "aria-pressed": "false" }, icono("cerebro", 16), el("span", { textContent: "Pensar más" }));
  bPensar.onclick = () => bPensar.setAttribute("aria-pressed", String(bPensar.getAttribute("aria-pressed") !== "true"));
  const bMic = botonIcono("mic", "Hablarle a Timai", () => hablar());
  const bEnviar = el("button", { type: "submit", className: "enviar", title: "Enviar (Enter)", "aria-label": "Enviar" }, icono("enviar", 20));
  const forma = el("form", { className: "redactor" + (compacto ? " compacto" : "") }, lista, texto,
    el("div", { className: "redactor-pie" }, botonIcono("clip", "Agregar fotos o archivos", () => archivos.click()), pensar ? bPensar : null, extras,
      el("span", { className: "espacio" }), bMic, bEnviar), archivos);
  let adjuntos = [], ocupado = false;

  const pintar = () => {
    lista.replaceChildren(...adjuntos.map((a, i) => el("span", { className: "adjunto" },
      a.imagen ? el("img", { src: a.imagen, alt: "" }) : icono("archivo", 16), el("span", { textContent: a.nombre }),
      botonIcono("cerrar", `Sacar ${a.nombre}`, () => { adjuntos.splice(i, 1); pintar(); }))));
    estado();
  };
  const estado = () => {
    bEnviar.disabled = !ocupado && !texto.value.trim() && !adjuntos.length;
    bEnviar.replaceChildren(icono(ocupado ? "frenar" : "enviar", 20));
    bEnviar.title = ocupado ? "Frenar" : "Enviar (Enter)";
    bEnviar.setAttribute("aria-label", ocupado ? "Frenar la respuesta" : "Enviar");
    bEnviar.classList.toggle("frenar", ocupado);
  };
  const sumar = async (fs) => {
    for (const f of fs) {
      if (adjuntos.length >= 8) { aviso("Hasta 8 archivos por mensaje.", "alerta"); break; }
      try { adjuntos.push(await leerAdjunto(f)); } catch (e) { aviso(e.message, "error"); }
    }
    pintar(); texto.focus();
  };
  archivos.onchange = () => { sumar([...archivos.files]); archivos.value = ""; };
  texto.addEventListener("paste", (e) => { const fs = [...e.clipboardData.files]; if (fs.length) { e.preventDefault(); sumar(fs); } });
  forma.addEventListener("dragover", (e) => { e.preventDefault(); forma.classList.add("encima"); });
  forma.addEventListener("dragleave", () => forma.classList.remove("encima"));
  forma.addEventListener("drop", (e) => { e.preventDefault(); forma.classList.remove("encima"); sumar([...e.dataTransfer.files]); });
  texto.oninput = () => { crecer(texto); estado(); };
  texto.onkeydown = (e) => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); if (!ocupado) forma.requestSubmit(); } };
  forma.onsubmit = (e) => {
    e.preventDefault();
    if (ocupado) return alFrenar?.();
    const t = texto.value.trim();
    if (!t && !adjuntos.length) return;
    const mandar = adjuntos;
    texto.value = ""; adjuntos = []; pintar(); crecer(texto);
    alEnviar(t, { adjuntos: mandar, pensar: bPensar.getAttribute("aria-pressed") === "true" });
  };
  async function hablar() {
    bMic.classList.add("escuchando");
    try {
      const t = await Voz.escuchar();
      if (t) alEnviar(t, { voz: true }); else aviso("No escuché nada.", "alerta");
    } catch (e) { aviso(e.message, "error"); } finally { bMic.classList.remove("escuchando"); }
  }
  estado();
  return {
    nodo: forma,
    ocupado(v) { ocupado = v; estado(); },
    foco() { texto.focus(); },
    poner(t) { texto.value = t; crecer(texto); estado(); texto.focus(); texto.setSelectionRange(t.length, t.length); },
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
    this.lista = el("div", { className: "hilo-lista" });
    this.caja = el("div", { className: "hilo" }, this.lista);
    this.red = redactor({ ...this.o.redactor, alEnviar: (t, x) => this.enviar(t, x), alFrenar: () => this.flujo?.frenar() });
    this.pegado = true;
    this.caja.addEventListener("scroll", () => { this.pegado = this.caja.scrollHeight - this.caja.scrollTop - this.caja.clientHeight < 90; });
  }
  get vacio() { return !this.lista.childElementCount; }
  bajar(forzar) { if (forzar || this.pegado) this.caja.scrollTop = this.caja.scrollHeight; }

  async cargar(cid) {
    const d = await api(`/api/charla/${encodeURIComponent(cid)}`);
    this.charla = d.charla;
    this.lista.replaceChildren(...d.mensajes.map((m, i) => this.pintar(m, i === d.mensajes.length - 1)));
    const f = enCurso.get(cid);
    if (f) this.engancharse(f);
    else if (d.mensajes.length && d.mensajes.at(-1).rol === "yo") this.lista.append(this.nodoError({ texto: "Este mensaje quedó sin respuesta." }, d.mensajes.at(-1)));
    this.bajar(true);
    requestAnimationFrame(() => this.bajar(true));
  }
  soltar() { if (this.flujo) this.flujo.oyente = null; }

  // --- mandar
  async enviar(texto, { adjuntos = [], pensar = false, voz = false, desde = null } = {}) {
    if (this.flujo) { aviso("Esperá a que termine de responder, o frenalo.", "alerta"); return null; }
    if (this.o.antes) await this.o.antes();
    const propio = { rol: "yo", texto, extra: adjuntos.length ? { adjuntos } : {} };
    this.lista.append(this.pintar(propio));
    const f = new Flujo({ charla: this.charla?.id, proyecto: this.o.proyecto, tipo: this.o.tipo, texto, adjuntos, pensar, desde, ...(this.o.extra?.() || {}) });
    f.propio = propio;
    this.engancharse(f);
    this.bajar(true);
    this.o.alEmpezar?.();
    const x = await f.correr();
    if (voz && x?.texto && Voz.cfg.responder_hablando && !x.confirmar) await Voz.hablar(x.datos?.makerworld ? x.texto.split("\n").pop() : x.texto);
    return x;
  }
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
      if (f.propio) f.propio.id = x.mensaje;
      const nueva = !this.charla;
      this.charla = x.charla;
      this.o.alCambiar?.(x.charla, nueva);
    } else if (x.t === "texto") {
      this.pendiente ||= setTimeout(() => { this.pendiente = null; if (this.flujo === f) this.pintarVivo(); }, 60);
    } else if (x.t === "leidos" && x.archivos.length) {
      const s = $(".pensando span", this.vivo.nodo);
      if (s) s.textContent = `Leyendo ${x.archivos.slice(0, 3).join(", ")}${x.archivos.length > 3 ? ` y ${x.archivos.length - 3} más` : ""}…`;
    } else if (x.t === "fin" || x.t === "error") {
      clearTimeout(this.pendiente); this.pendiente = null;
      this.flujo = null;
      this.red.ocupado(false);
      let nodo;
      if (x.t === "error") {
        nodo = this.nodoError(x, f.propio || { id: f.mensaje, texto: f.cuerpo.texto, extra: { adjuntos: f.cuerpo.adjuntos } });
        if (f.texto) { this.pintarVivo(f); this.vivo.nodo.after(nodo); } else this.vivo.nodo.replaceWith(nodo);
      } else {
        nodo = this.pintar({ id: x.mensaje, rol: "timai", texto: x.texto, extra: x, confirmar: x.confirmar }, true);
        this.vivo.nodo.replaceWith(nodo);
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
        el("b", { textContent: a.ruta }), el("small", { textContent: a.tipo === "cambio" ? "cambio" : `${a.renglones} renglones` }))));
    } else cuerpo.replaceChildren(markdown(f.texto));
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
    const nodo = el("article", { className: "msj yo" }, adj.length ? el("div", { className: "adjuntos" }, adj) : null, texto,
      el("div", { className: "msj-acciones" }, botonIcono("copiar", "Copiar", () => copiar(m.texto)), botonIcono("lapiz", "Editar y volver a mandar", () => this.editar(m, nodo))));
    nodo.m = m;
    return nodo;
  }
  pintarTimai(m, ultimo) {
    const { nodo, cuerpo } = this.armarNodo();
    const x = m.extra || {};
    nodo.m = m;
    cuerpo.append(markdown(m.texto || "", { alVer: this.o.alVer }));
    if (x.memoria) cuerpo.append(el("div", { className: "nota-memoria" }, icono("pin", 15), el("span", { textContent: `Lo voy a recordar: ${x.memoria}` }), el("a", { href: "#/ajustes/memoria", textContent: "Ver" })));
    if (x.sin_ia) cuerpo.append(tarjetaSinIA());
    this.pintarDatos(cuerpo, x.datos);
    if (m.confirmar) cuerpo.append(this.botonesConfirmar(m.confirmar));
    if (x.cambios?.length) this.o.pintarCambios?.(cuerpo, x.cambios, ultimo);
    const leer = botonIcono("parlante", "Leer en voz alta", () => {
      if (speechSynthesis.speaking) speechSynthesis.cancel(); else Voz.hablar(m.texto);
    });
    cuerpo.append(el("div", { className: "msj-acciones" }, botonIcono("copiar", "Copiar", () => copiar(m.texto)), leer,
      botonIcono("rehacer", "Rehacer la respuesta", () => this.rehacer(nodo)),
      x.ia ? botonIcono("bandera", "Avisar que esta respuesta está mal", () => reportar(m.texto)) : null,
      x.ia ? el("small", { className: "tenue", textContent: `${x.ia} · puede equivocarse` }) : null));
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
      fila.replaceWith(el("p", { className: x.ok ? "tenue" : "mal", textContent: x.texto }));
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
      x.ia ? el("a", { className: "btn chico", href: "#/ajustes/ia", textContent: "Ajustes de IA" }) : null));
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
    this.enviar(texto, { adjuntos: m.extra?.adjuntos || [], desde: m.id || null });
  }
  editar(m, nodo) {
    const t = el("textarea", { value: m.texto, rows: 2 });
    const caja = el("div", { className: "editar" }, t, el("div", { className: "fila final" }, boton("Cancelar", () => caja.replaceWith(nodo)),
      boton("Mandar", () => { const v = t.value.trim(); if (!v) return; caja.replaceWith(nodo); this.repetir(m, v); }, { clase: "btn primario" })));
    nodo.replaceWith(caja);
    crecer(t, 400); t.oninput = () => crecer(t, 400); t.focus();
  }
}

async function reportar(texto) {
  const r = await dialogo({
    titulo: "¿Qué estuvo mal?", aceptar: "Mandar", texto: "Se manda a Timai Tec esta respuesta y lo que escribas acá. Nada más de tu charla.",
    campos: [{ id: "motivo", etiqueta: "Motivo", tipo: "elegir", opciones: ["Es falsa o inventada", "Es ofensiva o peligrosa", "No hizo lo que pedí", "Otra cosa"].map((t) => [t, t]) }, { id: "mas", etiqueta: "Contanos más (opcional)", tipo: "largo", filas: 3 }],
  });
  if (r) intentar(async () => { await post("/api/reportar", { motivo: r.motivo + (r.mas ? `. ${r.mas}` : ""), texto }); aviso("Gracias, lo vamos a mirar.", "ok"); });
}

function tarjetaSinIA() {
  return el("div", { className: "conectar-ia" }, el("div", {}, el("b", { textContent: "Conectá una IA gratis" }),
    el("p", { textContent: "Con una clave gratis de Groq o de Google Gemini, Timai charla de cualquier tema, programa y diseña. Se hace una sola vez y tarda dos minutos." })),
    el("a", { className: "btn primario", href: "#/ajustes/ia", textContent: "Conectar" }));
}

// ------------------------------------------------------------------ vista previa al costado
// La página corre aislada y sin internet: lo que haga la IA adentro no sale de ahí.
const AISLAR = `<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline' 'unsafe-eval'; style-src 'unsafe-inline'; img-src data: blob:; font-src data:; media-src data: blob:">`;
const VIGIA = `<script>addEventListener("error",e=>parent.postMessage({timai:"error",texto:e.message+(e.lineno?" (renglón "+e.lineno+")":"")},"*"));addEventListener("unhandledrejection",e=>parent.postMessage({timai:"error",texto:String(e.reason)},"*"))</` + "script>";
function paraVer(codigo, lengua) {
  const html = /^svg$/i.test(lengua) || /^\s*<svg/i.test(codigo) ? `<body style="margin:0;display:grid;place-items:center;min-height:100vh">${codigo}</body>` : codigo;
  return "<!doctype html>" + AISLAR + VIGIA + html.replace(/^\s*<!doctype[^>]*>/i, "");
}
class PanelVista {
  constructor(alArreglar) {
    this.alArreglar = alArreglar;
    this.cuerpo = el("div", { className: "panel-cuerpo" });
    this.modo = "vista";
    const bVista = el("button", { type: "button", textContent: "Vista", onclick: () => this.poner("vista") });
    const bCodigo = el("button", { type: "button", textContent: "Código", onclick: () => this.poner("codigo") });
    this.modos = { vista: bVista, codigo: bCodigo };
    this.error = el("div", { className: "panel-error", hidden: true });
    this.nodo = el("aside", { className: "panel", hidden: true, "aria-label": "Vista previa" },
      el("header", {}, el("div", { className: "opciones" }, bVista, bCodigo), el("span", { className: "espacio" }),
        botonIcono("rehacer", "Volver a cargar", () => this.poner("vista")), botonIcono("copiar", "Copiar el código", () => copiar(this.codigo)),
        botonIcono("bajar", "Descargar", () => descargar(/^svg$/i.test(this.lengua) ? "timai.svg" : "timai.html", this.codigo, /^svg$/i.test(this.lengua) ? "image/svg+xml" : "text/html")),
        botonIcono("cerrar", "Cerrar", () => this.cerrar())), this.error, this.cuerpo);
    this.oir = (ev) => {
      if (ev.data?.timai !== "error" || ev.source !== $("iframe", this.cuerpo)?.contentWindow) return;
      const t = String(ev.data.texto).slice(0, 300);
      this.error.replaceChildren(el("span", { textContent: `La página dio un error: ${t}` }), boton("Que Timai lo arregle", () => { this.error.hidden = true; this.alArreglar?.(t); }, { clase: "btn chico" }));
      this.error.hidden = false;
    };
    addEventListener("message", this.oir);
  }
  abrir(codigo, lengua = "html") { this.codigo = codigo; this.lengua = lengua; this.nodo.hidden = false; this.poner("vista"); }
  poner(modo) {
    this.modo = modo;
    this.error.hidden = true;
    for (const [k, b] of Object.entries(this.modos)) b.setAttribute("aria-pressed", String(k === modo));
    if (modo === "vista") this.cuerpo.replaceChildren(marco({ srcdoc: paraVer(this.codigo, this.lengua) }));
    else { const c = el("code"); pintarCodigo(c, this.codigo, this.lengua); this.cuerpo.replaceChildren(el("pre", {}, c)); }
  }
  cerrar() { this.nodo.hidden = true; this.cuerpo.replaceChildren(); }
  soltar() { removeEventListener("message", this.oir); }
}
const ultimoHTML = (texto) => { const m = [...texto.matchAll(/```(html|svg)\s*\n([\s\S]*?)```/gi)].pop(); return m ? { codigo: m[2], lengua: m[1] } : null; };

// ------------------------------------------------------------------ sección Chat (también es el inicio)
const IDEAS = [
  ["Explicame un tema", "Explicame como si tuviera que rendirlo mañana: "], ["Hacé un juego", "Haceme un juego simple en una página, para jugar con el teclado: "],
  ["Corregime un texto", "Corregime este texto y decime qué cambiaste:\n\n"], ["Recordame algo", "Recordame en 10 minutos "], ["¿Qué clima hace?", "¿Qué clima hace?"],
];
const saludo = () => { const h = new Date().getHours(); return h < 6 ? "¿Seguimos?" : h < 13 ? "Buen día. ¿Qué hacemos?" : h < 20 ? "Buenas tardes. ¿Qué hacemos?" : "Buenas noches. ¿Qué hacemos?"; };

Vistas.chat = {
  montar(raiz, [cid]) {
    const panel = new PanelVista((t) => hilo.enviar(`La página que hiciste da este error: ${t}. Arreglalo y mandame la página completa.`));
    const inicio = el("div", { className: "inicio" });
    const titulo = el("button", { type: "button", className: "titulo-charla", title: "Opciones de esta charla", onclick: () => menuCharla(titulo, hilo.charla) });
    const cab = el("header", { className: "vista-cab", hidden: true }, titulo);
    const alCambiar = (charla) => {
      history.replaceState(null, "", `#/chat/${charla.id}`);
      titulo.replaceChildren(el("span", { textContent: charla.titulo }), icono("abajo", 15));
      cab.hidden = false;
      marcarNav();
    };
    const hilo = new Hilo({
      redactor: { ejemplo: "Pedime lo que quieras…" }, alCambiar, alVer: (c, l) => panel.abrir(c, l),
      alEmpezar: () => { raiz.classList.remove("vacia"); inicio.remove(); },
      alFin: (x) => { const h = ultimoHTML(x.texto || ""); if (h) panel.abrir(h.codigo, h.lengua); },
    });
    const col = el("div", { className: "chat-col" }, cab, hilo.caja, el("div", { className: "chat-pie" }, hilo.red.nodo));
    raiz.append(col, panel.nodo);
    raiz.classList.add("vista-chat");
    if (cid) {
      hilo.cargar(cid).then(() => alCambiar(hilo.charla)).catch((e) => { aviso(e.message, "alerta"); ir("#/"); });
    } else {
      raiz.classList.add("vacia");
      const cara = el("img", { src: "icono.svg?v=5", alt: "", className: "inicio-cara" });
      inicio.append(cara, el("h1", { textContent: saludo() }));
      hilo.caja.before(inicio);
      TimaiOjos.agregar(cara);
      const abajo = el("div", { className: "inicio-abajo" });
      hilo.red.nodo.after(abajo);
      const ponerAbajo = () => abajo.replaceChildren(el("div", { className: "ideas" }, IDEAS.map(([t, p]) => boton(t, () => (p.endsWith("?") ? hilo.enviar(p) : hilo.red.poner(p)), { clase: "ficha" }))),
        app.config && !app.ia.lista ? tarjetaSinIA() : "");
      ponerAbajo();
      inicio.actualizar = ponerAbajo;
      hilo.red.foco();
    }
    return {
      hilo,
      alEvento(tipo) { if (tipo === "hola" || tipo === "ia") inicio.isConnected && inicio.actualizar?.(); },
      tituloNuevo(c) { if (hilo.charla?.id === c.id) { hilo.charla = c; $("span", titulo).textContent = c.titulo; } },
      salir() { hilo.soltar(); panel.soltar(); },
    };
  },
};

function menuCharla(ancla, c, despues) {
  if (!c) return;
  const listo = (x) => { document.dispatchEvent(new CustomEvent("charlas")); if (x) vistaActual?.tituloNuevo?.(x); despues?.(); };
  menu(ancla, [
    { ico: "lapiz", texto: "Cambiar nombre", hacer: async () => { const r = await dialogo({ titulo: "Nombre de la charla", campos: [{ id: "titulo", etiqueta: "Nombre", valor: c.titulo }], aceptar: "Guardar" }); if (r?.titulo) intentar(async () => listo((await post(`/api/charla/${c.id}`, { titulo: r.titulo })).charla)); } },
    { ico: "pin", texto: c.fijada ? "Dejar de fijar" : "Fijar arriba", hacer: () => intentar(async () => listo((await post(`/api/charla/${c.id}`, { fijada: !c.fijada })).charla)) },
    { ico: "proyectos", texto: "Mover a un proyecto", hacer: () => intentar(async () => {
      const { proyectos } = await api("/api/proyectos");
      if (!proyectos.length) return aviso("Todavía no tenés proyectos.", "alerta");
      const r = await dialogo({ titulo: "Mover a un proyecto", aceptar: "Mover", campos: [{ id: "p", etiqueta: "Proyecto", tipo: "elegir", valor: c.proyecto_id || "", opciones: [["", "Ninguno"], ...proyectos.map((p) => [p.id, p.nombre])] }] });
      if (r) listo((await post(`/api/charla/${c.id}`, { proyecto: r.p })).charla);
    }) },
    { ico: "tacho", texto: "Borrar", peligro: true, hacer: async () => {
      if (!(await confirmar("¿Borrar esta charla?", `«${c.titulo}» se borra de esta PC y no se puede recuperar.`, "Borrar", true))) return;
      intentar(async () => { await post(`/api/charla/${c.id}`, { borrar: true }); listo(); if (location.hash === `#/chat/${c.id}`) ir("#/"); });
    } },
  ]);
}
