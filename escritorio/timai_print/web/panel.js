"use strict";
// Vista previa: la página que hace Timai se ve funcionando al costado mientras la escribe, con versiones, tamaños y «señalar».

// La página corre aislada y sin internet: lo que haga la IA adentro no sale de ahí.
const AISLAR = `<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline' 'unsafe-eval'; style-src 'unsafe-inline'; img-src data: blob:; font-src data:; media-src data: blob:">`;
let VIGIA = "";
const vigiaLista = fetch("vigia.js?v=1").then((r) => r.text()).then((t) => { VIGIA = `<script>${t.replace(/\r?\n\s*/g, " ")}</` + "script>"; }).catch(() => {});
const esSVG = (codigo, lengua) => /^svg$/i.test(lengua || "") || /^\s*(<\?xml[^>]*>\s*)?<svg/i.test(codigo);
function paraVer(codigo, lengua, vigilar = true) {
  const html = esSVG(codigo, lengua) ? `<body style="margin:0;display:grid;place-items:center;min-height:100vh;background:#fff"><style>svg{max-width:90vw;max-height:90vh}</style>${codigo}</body>` : codigo;
  return "<!doctype html>" + AISLAR + (vigilar ? VIGIA : "") + html.replace(/^\s*<!doctype[^>]*>/i, "");
}
const PAGINA = /```(html|svg)[^\n]*\n([\s\S]*?)(\n```|$)/gi;
function ultimaPagina(texto) {
  const m = [...(texto || "").matchAll(PAGINA)].pop();
  return m ? { codigo: m[2], lengua: m[1].toLowerCase(), cerrada: !!m[3] } : null;
}
function tituloPagina(codigo, lengua) {
  const m = codigo.match(/<title[^>]*>([^<]+)<\/title>/i) || codigo.match(/<h1[^>]*>([^<]+)</i);
  if (!m) return esSVG(codigo, lengua) ? "Dibujo" : "Página";
  const t = document.createElement("textarea"); t.innerHTML = m[1];
  return t.value.trim().slice(0, 60) || "Página";
}

// Miniatura: la página en grande, achicada. Las viejas no corren su código, para no gastar la compu.
function miniatura(codigo, lengua, { corre = false, ancho = 1180, alto = 740 } = {}) {
  const caja = el("div", { className: "miniatura", inert: true, "aria-hidden": "true" });
  const f = el("iframe", { tabIndex: -1, title: "" });
  f.setAttribute("sandbox", corre ? "allow-scripts" : "");
  Object.assign(f.style, { width: `${ancho}px`, height: `${alto}px` });
  new ResizeObserver(([e]) => { f.style.transform = `scale(${e.contentRect.width / ancho})`; }).observe(caja);
  const ver = new IntersectionObserver(([e]) => {
    if (e.isIntersecting && !f.isConnected) { f.srcdoc = paraVer(codigo, lengua, false); caja.append(f); }
    else if (!e.isIntersecting && corre && f.isConnected) f.remove();
  }, { rootMargin: "120px" });
  ver.observe(caja);
  return caja;
}
function fichaPagina(codigo, lengua, { alVer, corre } = {}) {
  const titulo = tituloPagina(codigo, lengua), svg = esSVG(codigo, lengua);
  return el("button", { type: "button", className: "ficha-pagina", onclick: () => alVer?.(codigo, lengua), "aria-label": `Abrir ${titulo}` },
    miniatura(codigo, lengua, { corre, ...(svg ? { ancho: 620, alto: 388 } : {}) }),
    el("span", { className: "ficha-pagina-pie" }, icono(svg ? "imagen" : "globo", 18), el("span", {}, el("b", { textContent: titulo }), el("small", { textContent: `${svg ? "Dibujo" : "Funciona acá mismo"} · ${codigo.split("\n").length} renglones` })), el("em", { textContent: "Abrir" })));
}
// Mientras la escribe: qué está haciendo y cuánto lleva.
const ETAPAS = [[/<script/i, "Haciendo que funcione"], [/<body/i, "Armando la página"], [/<style/i, "Eligiendo colores y formas"], [/./, "Empezando"]];
function fichaHaciendo(codigo, lengua) {
  const etapa = ETAPAS.find(([re]) => re.test(codigo))?.[1] || "Empezando";
  return el("div", { className: "ficha-haciendo", role: "status" }, icono(lengua === "svg" ? "imagen" : "globo", 18), el("div", {}, el("b", { textContent: tituloPagina(codigo, lengua) }), el("small", { textContent: `${etapa}… ${codigo.split("\n").length} renglones` })), el("i", {}));
}

const PANTALLAS = [["pc", "monitor", "Compu", ""], ["tablet", "tablet", "Tablet", "820px"], ["celular", "celular", "Celular", "390px"]];
class PanelVista {
  // opciones: alArreglar(error), alSenalar({html, nombre} | null), versiones() → [{codigo, lengua}]
  constructor(o = {}) {
    this.o = o;
    this.modo = "vista"; this.tam = "pc"; this.codigo = ""; this.lengua = "html"; this.enVivo = false;
    const modo = (id, texto) => el("button", { type: "button", textContent: texto, data: { modo: id }, onclick: () => this.poner(id) });
    this.modos = el("div", { className: "opciones", role: "group", "aria-label": "Qué mostrar" }, modo("vista", "Vista"), modo("codigo", "Código"));
    this.titulo = el("b", { className: "panel-titulo" });
    this.tams = el("div", { className: "opciones iconos", role: "group", "aria-label": "Tamaño" }, PANTALLAS.map(([id, ico, t]) => el("button", { type: "button", title: t, "aria-label": t, data: { tam: id }, onclick: () => { this.tam = id; this.acomodar(); } }, icono(ico, 17))));
    this.antes = botonIcono("volver", "Versión anterior", () => this.version(-1)); this.despues = botonIcono("adelante", "Versión siguiente", () => this.version(1));
    this.cual = el("small"); this.versiones = el("div", { className: "panel-versiones", hidden: true }, this.antes, this.cual, this.despues);
    this.bSenalar = el("button", { type: "button", className: "btn chico", title: "Tocá una parte de la página y decime qué cambiar", "aria-pressed": "false", onclick: () => this.senalar(this.bSenalar.getAttribute("aria-pressed") !== "true") }, icono("senalar", 16), el("span", { textContent: "Señalar" }));
    const mas = botonIcono("puntos", "Más opciones", () => menu(mas, [
      { ico: "copiar", texto: "Copiar el código", hacer: () => copiar(this.codigo) },
      { ico: "bajar", texto: "Guardar en la PC", hacer: () => this.bajar() },
      esSVG(this.codigo, this.lengua) ? null : { ico: "codigo", texto: "Seguirla en Código", hacer: () => this.aProyecto() },
    ]));
    this.error = el("div", { className: "panel-error", hidden: true });
    this.marco = el("div", { className: "panel-marco" });
    this.espera = el("div", { className: "panel-espera", hidden: true }, el("img", { src: "icono.svg?v=5", alt: "" }), el("p", { textContent: "La estoy haciendo…" }));
    this.cuerpo = el("div", { className: "panel-cuerpo" }, this.marco, this.espera);
    this.nodo = el("aside", { className: "panel", hidden: true, "aria-label": "Vista previa" },
      el("header", {}, this.titulo, el("span", { className: "espacio" }), this.versiones, botonIcono("rehacer", "Volver a empezar la página", () => this.cargar()), botonIcono("agrandar", "Pantalla completa", () => this.marco.requestFullscreen?.()), mas, botonIcono("cerrar", "Cerrar", () => { this.cerradoPorVos = true; this.cerrar(); })),
      el("div", { className: "panel-barra" }, this.modos, this.tams, el("span", { className: "espacio" }), this.bSenalar), this.error, this.cuerpo);
    this.oir = (ev) => {
      const f = $("iframe", this.marco), x = ev.data;
      if (!f || ev.source !== f.contentWindow || !x) return;
      if (x.timai === "listo") { this.listo = true; if (this.enVivo) this.mandarVivo(); }
      else if (x.timai === "pintado") this.espera.hidden = true;
      else if (x.timai === "elegido") { this.bSenalar.setAttribute("aria-pressed", "false"); this.marco.classList.remove("senalando"); if (x.html) this.o.alSenalar?.({ html: String(x.html).slice(0, 700), nombre: String(x.nombre).slice(0, 40) }); }
      else if (x.timai === "error" && !this.enVivo) {
        const t = String(x.texto).slice(0, 300);
        this.error.replaceChildren(icono("bandera", 16), el("span", { textContent: `La página tiene un error: ${t}` }), boton("Que Timai lo arregle", () => { this.error.hidden = true; this.o.alArreglar?.(t); }, { clase: "btn chico" }));
        this.error.hidden = false;
      }
    };
    addEventListener("message", this.oir);
  }
  get abierto() { return !this.nodo.hidden; }

  // Página terminada: corre de verdad.
  abrir(codigo, lengua = "html") {
    const cambio = this.codigo !== codigo || this.enVivo;
    Object.assign(this, { codigo, lengua, enVivo: false, cerradoPorVos: false });
    this.nodo.hidden = false; this.nodo.classList.remove("en-vivo");
    this.pintarCabecera();
    if (this.modo === "codigo") this.pintarCodigo(); else if (cambio || !$("iframe", this.marco)) this.cargar();
  }
  // Página a medio escribir: se va armando sola delante tuyo.
  vivo(codigo, lengua = "html") {
    if (this.cerradoPorVos) return;
    Object.assign(this, { codigo, lengua });
    if (!this.enVivo) {
      this.enVivo = true; this.listo = false; this.nodo.hidden = false; this.nodo.classList.add("en-vivo");
      this.error.hidden = true; this.espera.hidden = this.modo !== "vista";
      if (this.modo === "vista") this.poner("vista");
    }
    this.pintarCabecera();
    if (this.modo === "codigo") this.pintarCodigo(true); else if (this.listo) this.mandarVivo();
  }
  mandarVivo() {
    if (this.relojVivo) return;
    this.relojVivo = setTimeout(() => { this.relojVivo = null; if (this.enVivo) $("iframe", this.marco)?.contentWindow?.postMessage({ timai: "vivo", html: this.codigo }, "*"); }, 110);
  }
  async cargar() {
    this.modo = "vista"; this.error.hidden = true; this.espera.hidden = !this.enVivo;
    this.senalar(false); this.pintarCabecera();
    await vigiaLista;
    this.listo = false;
    this.marco.replaceChildren(marco({ srcdoc: this.enVivo ? paraVer("<body></body>", "html") : paraVer(this.codigo, this.lengua) }));
    this.acomodar();
  }
  poner(modo) { this.modo = modo; if (modo === "vista") this.cargar(); else { this.error.hidden = true; this.espera.hidden = true; this.pintarCodigo(this.enVivo); } this.pintarCabecera(); }
  pintarCodigo(abajo) {
    const c = el("code"), pre = el("pre", {}, c);
    pintarCodigo(c, this.codigo, this.lengua);
    this.marco.replaceChildren(pre); this.marco.style.maxWidth = "";
    if (abajo) this.cuerpo.scrollTop = this.cuerpo.scrollHeight;
  }
  pintarCabecera() {
    this.titulo.textContent = tituloPagina(this.codigo, this.lengua);
    $$("button", this.modos).forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.modo === this.modo)));
    const v = this.enVivo ? [] : this.o.versiones?.() || [], i = v.findLastIndex((x) => x.codigo === this.codigo);
    this.versiones.hidden = v.length < 2 || i < 0;
    this.cual.textContent = `${i + 1} de ${v.length}`;
    this.antes.disabled = i <= 0; this.despues.disabled = i >= v.length - 1;
    this.bSenalar.hidden = this.modo !== "vista" || this.enVivo || !this.o.alSenalar;
    this.tams.hidden = this.modo !== "vista";
    this.acomodar();
  }
  acomodar() {
    $$("button", this.tams).forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.tam === this.tam)));
    this.marco.style.maxWidth = this.modo === "vista" ? PANTALLAS.find(([id]) => id === this.tam)[3] : "";
    this.cuerpo.classList.toggle("chico", this.modo === "vista" && this.tam !== "pc");
  }
  version(paso) {
    const v = this.o.versiones?.() || [], i = v.findLastIndex((x) => x.codigo === this.codigo), n = v[i + paso];
    if (n) this.abrir(n.codigo, n.lengua);
  }
  senalar(si) {
    this.bSenalar.setAttribute("aria-pressed", String(si)); this.marco.classList.toggle("senalando", si);
    $("iframe", this.marco)?.contentWindow?.postMessage({ timai: "senalar", si }, "*");
  }
  bajar() {
    const svg = esSVG(this.codigo, this.lengua), nombre = tituloPagina(this.codigo, this.lengua).replace(/[\\/:*?"<>|]+/g, "").trim() || "timai";
    descargar(`${nombre}.${svg ? "svg" : "html"}`, this.codigo, svg ? "image/svg+xml" : "text/html");
  }
  aProyecto() {
    intentar(async () => {
      const r = await dialogo({ titulo: "Seguirla en Código", texto: "Se guarda en una carpeta de tu PC y la podés editar, con archivos y todo.", aceptar: "Crear proyecto", campos: [{ id: "nombre", etiqueta: "Nombre", valor: tituloPagina(this.codigo, this.lengua) }] });
      if (!r?.nombre) return;
      const { proyecto } = await post("/api/proyectos", { nombre: r.nombre });
      await post(`/api/codigo/${proyecto.id}/guardar`, { ruta: "index.html", contenido: this.codigo, nuevo: true });
      ir(`#/codigo/${proyecto.id}`);
    });
  }
  cerrar() { this.enVivo = false; this.nodo.hidden = true; this.marco.replaceChildren(); }
  soltar() { removeEventListener("message", this.oir); clearTimeout(this.relojVivo); }
}
