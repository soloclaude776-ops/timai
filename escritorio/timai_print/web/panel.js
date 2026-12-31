"use strict";
// Vista previa: la página que hace Timai se ve funcionando al costado mientras la escribe, con versiones, tamaños y «señalar».

// La página corre aislada y sin internet: lo que haga la IA adentro no sale de ahí.
const AISLAR = `<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline' 'unsafe-eval'; style-src 'unsafe-inline'; img-src data: blob:; font-src data:; media-src data: blob:; form-action 'none'; base-uri 'none'">`;
let VIGIA = "";
const vigiaLista = fetch("vigia.js?v=6").then((r) => r.text()).then((t) => { VIGIA = `<script>${t.replace(/\r?\n\s*/g, " ")}</` + "script>"; }).catch(() => {});
const esSVG = (codigo, lengua) => /^svg$/i.test(lengua || "") || /^\s*(<\?xml[^>]*>\s*)?<svg/i.test(codigo);
function paraVer(codigo, lengua, vigilar = true) {
  const html = esSVG(codigo, lengua) ? `<body style="margin:0;display:grid;place-items:center;min-height:100vh;background:#fff"><style>svg{max-width:90vw;max-height:90vh}</style>${codigo}</body>` : codigo;
  return "<!doctype html>" + AISLAR + (vigilar ? VIGIA : "") + html.replace(/^\s*<!doctype[^>]*>/i, "");
}
// Un renglón de muestra dentro de una explicación no es una página para abrir.
const esPagina = (codigo) => codigo.length > 400 || /<(!doctype|html|body|style|script|svg)\b/i.test(codigo);

// Las páginas se guardan con marcas cortas (data-foto, data-icono). Para mostrarlas o bajarlas se les ponen las fotos, los íconos y las letras.
const VESTIDAS = new Map(), TRATADAS = new Set();
function vestida(codigo) {
  if (!/\bdata-(foto|icono)="|--titulo\s*:/.test(codigo)) return Promise.resolve(remendar(codigo));
  if (!VESTIDAS.has(codigo)) {
    if (VESTIDAS.size > 30) VESTIDAS.delete(VESTIDAS.keys().next().value);
    const p = post("/api/vestir", { codigo }).then((r) => remendar(r.codigo)).catch(() => { VESTIDAS.delete(codigo); return remendar(codigo); });
    VESTIDAS.set(codigo, p);
  }
  return Promise.race([VESTIDAS.get(codigo), new Promise((ok) => setTimeout(() => ok(remendar(codigo)), 12000))]);
}
const PAGINA = /```(html|svg)[^\n]*\n([\s\S]*?)(\n```|$)/gi;
function ultimaPagina(texto) {
  const m = [...(texto || "").matchAll(PAGINA)].filter((x) => esPagina(x[2])).pop();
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
    if (e.isIntersecting && !f.isConnected) { caja.append(f); vestida(codigo).then((c) => { f.srcdoc = paraVer(c, lengua, false); }); }
    else if (!e.isIntersecting && corre && f.isConnected) f.remove();
  }, { rootMargin: "120px" });
  ver.observe(caja);
  return caja;
}
function fichaPagina(codigo, lengua, { alVer, corre } = {}) {
  const titulo = tituloPagina(codigo, lengua), svg = esSVG(codigo, lengua);
  return el("button", { type: "button", className: "ficha-pagina", onclick: () => alVer?.(codigo, lengua), "aria-label": `Abrir ${titulo}` },
    miniatura(codigo, lengua, { corre, ...(svg ? { ancho: 620, alto: 388 } : {}) }),
    el("span", { className: "ficha-pagina-pie" }, icono(svg ? "imagen" : "globo", 18), el("span", {}, el("b", { textContent: titulo }), el("small", { textContent: `${svg ? "Dibujo" : "Funciona acá mismo"} · ${((n) => `${n} rengl${n === 1 ? "ón" : "ones"}`)(codigo.split("\n").length)}` })), el("em", { textContent: "Abrir" })));
}
// Mientras la escribe: qué está haciendo y cuánto lleva.
const ETAPAS = [[/<script/i, "Haciendo que funcione"], [/<body/i, "Armando la página"], [/<style/i, "Eligiendo colores y formas"], [/./, "Empezando"]];
function fichaHaciendo(codigo, lengua) {
  const etapa = ETAPAS.find(([re]) => re.test(codigo))?.[1] || "Empezando";
  return el("div", { className: "ficha-haciendo", role: "status" }, icono(lengua === "svg" ? "imagen" : "globo", 18), el("div", {}, el("b", { textContent: tituloPagina(codigo, lengua) }), el("small", { textContent: `${etapa}… ${((n) => `${n} rengl${n === 1 ? "ón" : "ones"}`)(codigo.split("\n").length)}` })), el("i", {}));
}

const PANTALLAS = [["pc", "monitor", "Cómo se ve en una compu", 1280], ["tablet", "tablet", "Cómo se ve en una tablet", 820], ["celular", "celular", "Cómo se ve en un celular", 390]];
const REVISADAS = {};   // código → lo que se vio al revisarla
let LOOKS = null;
class PanelVista {
  // opciones: alArreglar(error), alSenalar({html, nombre} | null), alPedir(texto), alCambiar(codigo, dije), versiones() → [{codigo, lengua}]
  constructor(o = {}) {
    this.o = o;
    this.modo = "vista"; this.tam = ""; this.codigo = ""; this.lengua = "html"; this.enVivo = false;
    const modo = (id, texto) => el("button", { type: "button", textContent: texto, data: { modo: id }, onclick: () => this.poner(id) });
    this.modos = el("div", { className: "opciones", role: "group", "aria-label": "Qué mostrar" }, modo("vista", "Vista"), modo("codigo", "Código"));
    this.titulo = el("b", { className: "panel-titulo" });
    this.tams = el("div", { className: "opciones iconos", role: "group", "aria-label": "Tamaño" }, PANTALLAS.map(([id, ico, t]) => el("button", { type: "button", title: t, "aria-label": t, data: { tam: id }, onclick: () => { this.tam = this.tam === id ? "" : id; this.acomodar(); } }, icono(ico, 17))));
    this.antes = botonIcono("volver", "Versión anterior", () => this.version(-1)); this.despues = botonIcono("adelante", "Versión siguiente", () => this.version(1));
    this.cual = el("small"); this.versiones = el("div", { className: "panel-versiones", hidden: true }, this.antes, this.cual, this.despues);
    this.bSenalar = el("button", { type: "button", className: "btn chico", title: "Tocá una parte de la página y decime qué cambiar", "aria-pressed": "false", onclick: () => this.senalar(this.bSenalar.getAttribute("aria-pressed") !== "true") }, icono("senalar", 16), el("span", { textContent: "Señalar" }));
    this.bEscribir = el("button", { type: "button", className: "btn chico", title: "Tocá un texto de la página y escribí otro", onclick: () => this.escribir() }, icono("lapiz", 16), el("span", { textContent: "Escribir" }));
    this.bMover = el("button", { type: "button", className: "btn chico", title: "Mover, repetir o sacar una parte, o cambiar a dónde lleva un botón", onclick: () => this.mover() }, icono("capas", 16), el("span", { textContent: "Mover" }));
    this.bVariar = el("button", { type: "button", className: "btn chico", title: "Llevar la idea para otro lado", onclick: () => this.variar() }, icono("chispa", 16), el("span", { textContent: "Variar" }));
    const mas = botonIcono("puntos", "Más opciones", () => menu(mas, [
      { ico: "copiar", texto: "Copiar el código", hacer: async () => copiar(await vestida(this.codigo)) },
      typeof verEnNavegador === "function" ? { ico: "globo", texto: "Verla en el navegador", hacer: async () => verEnNavegador(await vestida(this.codigo)) } : null,
      this.lengua === "svg" ? null : { ico: "nube", texto: "Publicarla en internet", hacer: () => this.publicar() },
      { ico: "bajar", texto: app.celular ? "Guardar en el celular" : "Guardar en la PC", hacer: () => this.bajar() },
      app.celular ? null : { ico: "impresora", texto: "Imprimirla o guardarla en PDF", hacer: () => this.imprimir() },
      app.celular || esSVG(this.codigo, this.lengua) ? null : { ico: "codigo", texto: "Seguirla en Código", hacer: () => this.aProyecto() },
    ]));
    this.error = el("div", { className: "panel-error", hidden: true }); this.nota = el("div", { className: "panel-nota", hidden: true });
    this.marco = el("div", { className: "panel-marco" });
    this.espera = el("div", { className: "panel-espera", hidden: true }, el("img", { src: "icono.svg?v=5", alt: "" }), (this.esperaTexto = el("p", { textContent: "La estoy haciendo…" })));
    this.cuerpo = el("div", { className: "panel-cuerpo" }, this.marco, this.espera);
    this.nodo = el("aside", { className: "panel", hidden: true, "aria-label": "Vista previa" },
      el("header", {}, this.titulo, el("span", { className: "espacio" }), this.versiones, botonIcono("rehacer", "Volver a empezar la página", () => this.cargar()), botonIcono("agrandar", "Pantalla completa", () => this.marco.requestFullscreen?.()), mas, botonIcono("cerrar", "Cerrar", () => { this.cerradoPorVos = true; const e = this.escribiendo, m = this.moviendo, c = this.codigo; this.cerrar(); if (e) this.guardarEscrito(e, c); if (m?.antes.length) this.guardarMovida(m.codigo, c, m.antes.length); })),
      el("div", { className: "panel-barra" }, this.modos, this.tams, el("span", { className: "espacio" }), this.bVariar, this.bEscribir, this.bMover, this.bSenalar), this.error, this.nota, this.cuerpo);
    this.medida = new ResizeObserver(() => this.acomodar()); this.medida.observe(this.cuerpo);
    this.oir = (ev) => {
      const f = $("iframe", this.marco), x = ev.data;
      if (!f || ev.source !== f.contentWindow || !x || this.moviendo) return;
      if (x.timai === "listo") { this.listo = true; if (this.enVivo) this.mandarVivo(); }
      else if (x.timai === "pintado") this.espera.hidden = true;
      else if (x.timai === "elegido") { this.bSenalar.setAttribute("aria-pressed", "false"); this.marco.classList.remove("senalando"); if (x.html) this.o.alSenalar?.({ html: String(x.html).slice(0, 700), nombre: String(x.nombre).slice(0, 40) }); }
      else if (x.timai === "escrito" && this.escribiendo) { this.escribiendo.cambios = Array.isArray(x.cambios) ? x.cambios.map(([k, n, t]) => [String(k), Number(n), String(t)]) : []; this.pintarEscribir(); }
      else if (x.timai === "nosepuede" && this.escribiendo) aviso(`${x.foto ? "Esa foto la pone" : "Ese texto lo arma"} la página sola. Para ${x.foto ? "cambiarla, señalala" : "cambiarlo, señalalo"} y pedíselo a Timai.`, "alerta");
      else if (x.timai === "foto" && this.escribiendo) this.elegirFoto(String(x.clave), Number(x.n));
      else if (x.timai === "salirescribir" && this.escribiendo && !this.cuantos()) this.cargar();
      else if (x.timai === "error" && !this.enVivo) {
        const t = String(x.texto).slice(0, 300);
        if (!this.error.hidden) return;   // con el primero alcanza: si se repite sin parar, el botón tiene que quedarse quieto
        this.error.replaceChildren(icono("bandera", 16), el("span", { textContent: `La página tiene un error: ${t}` }), boton("Que Timai lo arregle", () => { this.error.hidden = true; this.o.alArreglar?.(t); }, { clase: "btn chico" }));
        this.error.hidden = false;
      }
    };
    addEventListener("message", this.oir);
  }
  get abierto() { return !this.nodo.hidden; }

  // Página terminada: corre de verdad.
  abrir(codigo, lengua = "html") {
    $(".panel-looks", this.nodo)?.remove();
    const cambio = this.codigo !== codigo || this.enVivo;
    Object.assign(this, { codigo, lengua, enVivo: false, cerradoPorVos: false });
    this.nodo.hidden = false; this.nodo.classList.remove("en-vivo");
    this.pintarCabecera();
    if (this.modo === "codigo") this.pintarCodigo(); else if (cambio || !$("iframe", this.marco)) this.cargar();
  }
  // Página a medio escribir: se va armando sola delante tuyo.
  vivo(codigo, lengua = "html") {
    if (this.cerradoPorVos) return;
    this.dejarDeEscribir();
    Object.assign(this, { codigo, lengua });
    if (!this.enVivo) {
      this.enVivo = true; this.listo = false; this.nota.hidden = true; this.esperaTexto.textContent = "La estoy haciendo…"; this.nodo.hidden = false; this.nodo.classList.add("en-vivo");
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
    this.dejarDeEscribir(); this.modo = "vista"; this.error.hidden = true; this.espera.hidden = !this.enVivo;
    this.senalar(false); this.pintarCabecera();
    const turno = (this.turno = (this.turno || 0) + 1), codigo = this.codigo;
    await vigiaLista;
    let lista = "";
    if (!this.enVivo) {
      const tarda = setTimeout(() => { if (turno === this.turno) { this.esperaTexto.textContent = "Poniéndole fotos y letras…"; this.espera.hidden = false; } }, 350);
      lista = await vestida(codigo);
      clearTimeout(tarda);
      if (turno !== this.turno || this.nodo.hidden) return;
      this.espera.hidden = true;
    }
    this.listo = false;
    this.marco.replaceChildren(marco({ srcdoc: this.enVivo ? paraVer("<body></body>", "html") : paraVer(lista, this.lengua) }));
    this.acomodar();
    if (!this.enVivo) this.revisar(codigo, lista, turno);
  }
  poner(modo) { this.modo = modo; if (modo === "vista") this.cargar(); else { this.error.hidden = true; this.espera.hidden = true; this.pintarCodigo(this.enVivo); } this.pintarCabecera(); }
  pintarCodigo(abajo) {
    const c = el("code"), pre = el("pre", {}, c);
    pintarCodigo(c, this.codigo, this.lengua);
    this.turno = (this.turno || 0) + 1; this.nota.hidden = true;
    this.marco.replaceChildren(pre); this.acomodar();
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
    this.bEscribir.hidden = this.modo !== "vista" || this.enVivo || !this.o.alCambiar;
    this.bMover.hidden = this.bEscribir.hidden || esSVG(this.codigo, this.lengua);
    this.bVariar.hidden = this.enVivo || !this.o.alPedir;
    this.tams.hidden = this.modo !== "vista";
    this.acomodar();
  }
  acomodar() {
    $$("button", this.tams).forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.tam === this.tam)));
    const f = $("iframe", this.marco), ancho = (this.modo === "vista" && PANTALLAS.find(([id]) => id === this.tam)?.[3]) || 0, hay = this.cuerpo.clientWidth, k = ancho > hay && hay ? hay / ancho : 1;
    this.marco.style.maxWidth = ancho && k === 1 ? `${ancho}px` : "";
    this.cuerpo.classList.toggle("chico", !!ancho && k === 1); this.nodo.classList.toggle("justo", this.nodo.clientWidth < 700);
    // Más grande que el lugar que hay: se ve entera, achicada.
    if (f) Object.assign(f.style, k < 1 ? { width: `${ancho}px`, height: `${this.cuerpo.clientHeight / k}px`, flex: "none", transform: `scale(${k})`, transformOrigin: "0 0" } : { width: "", height: "", flex: "", transform: "", transformOrigin: "" });
  }
  version(paso) {
    const v = this.o.versiones?.() || [], i = v.findLastIndex((x) => x.codigo === this.codigo), n = v[i + paso];
    if (n) this.abrir(n.codigo, n.lengua);
  }
  senalar(si) {
    this.bSenalar.setAttribute("aria-pressed", String(si)); this.marco.classList.toggle("senalando", si);
    $("iframe", this.marco)?.contentWindow?.postMessage({ timai: "senalar", si }, "*");
  }
  // Escribir encima: se toca un texto y se cambia ahí mismo, sin IA. Se guarda todo junto, como una versión nueva.
  escribir() {
    const veces = new Map(); const T = textosDePagina(this.codigo), vf = new Map(), cuenta = (en, { clave }) => en.set(clave, (en.get(clave) || 0) + 1);
    T.forEach((x) => cuenta(veces, x)); if (!app.celular) T.fotos.forEach((x) => cuenta(vf, x));   // en el celular la página vive en el servidor: las fotos propias son solo de la PC
    const f = $("iframe", this.marco); if (!f || !this.listo) return;
    this.senalar(false); this.turno++; this.nota.hidden = true; this.error.hidden = true;
    const tira = el("div", { className: "panel-looks panel-escribir", role: "status" });
    this.escribiendo = { cambios: [], fotos: [], hayFotos: vf.size > 0, tira };
    $$("header button:not(:last-child), .panel-barra button", this.nodo).forEach((b) => { b.disabled = true; });
    this.cuerpo.before(tira); this.pintarEscribir();
    f.contentWindow.postMessage({ timai: "escribir", textos: [...veces], fotos: vf.size ? [...vf] : null }, "*");
  }
  pintarEscribir() {
    const { cambios, fotos, hayFotos, tira } = this.escribiendo, n = this.cuantos(), que = [cambios.length ? (cambios.length === 1 ? "un texto" : `${cambios.length} textos`) : "", fotos.length ? (fotos.length === 1 ? "una foto" : `${fotos.length} fotos`) : ""].filter(Boolean).join(" y ");
    tira.replaceChildren(icono("lapiz", 17), el("span", { textContent: n ? `Cambiaste ${que}.` : hayFotos ? "Tocá un texto para escribir el tuyo, o una foto para poner la tuya." : "Tocá un texto y escribí lo que quieras." }), boton("Cancelar", () => this.cargar(), { clase: "btn chico" }),
      ...(n ? [boton("Guardar", async (ev) => { const b = ev.currentTarget; b.disabled = true; await this.guardarEscrito(this.escribiendo, this.codigo); b.disabled = false; }, { clase: "btn chico primario" })] : []));
  }
  cuantos() { return this.escribiendo.cambios.length + this.escribiendo.fotos.length; }
  // La foto elegida se ve en el momento; recién al guardar queda en la PC. En la página va solo una marca: a la IA la foto no le llega.
  elegirFoto(clave, n) {
    const e = this.escribiendo, f = el("input", { type: "file", accept: "image/*" });
    f.onchange = () => intentar(async () => {
      if (!f.files[0]) return;
      const src = await achicarImagen(f.files[0], 1600, "auto");
      if (this.escribiendo !== e) return;
      e.fotos = [...e.fotos.filter((x) => x.clave !== clave || x.n !== n), { clave, n, src }];
      $("iframe", this.marco)?.contentWindow?.postMessage({ timai: "ponerfoto", clave, n, src }, "*"); this.pintarEscribir();
    });
    f.click();
  }
  guardarEscrito({ cambios, fotos }, codigo) {
    return intentar(async () => {
      const marcas = []; for (const { clave, n, src } of fotos) marcas.push([clave, n, (await post("/api/fotos", { foto: src })).marca]);
      const nuevo = cambiarTextos(codigo, cambios, marcas), t = cambios.length, k = fotos.length;
      if (nuevo === codigo) return this.abierto && this.cargar();
      await this.o.alCambiar(nuevo, t === 1 && !k ? `Cambié un texto a mano: «${(cambios[0][2] || cambios[0][0]).slice(0, 60)}».` : `Cambié ${[t ? (t === 1 ? "un texto" : `${t} textos`) : "", k ? (k === 1 ? "una foto" : `${k} fotos`) : ""].filter(Boolean).join(" y ")} a mano.`);
    });
  }
  dejarDeEscribir() {
    this.dejarDeMover();
    if (!this.escribiendo) return;
    this.escribiendo.tira.remove(); this.escribiendo = null;
    $$("header button, .panel-barra button", this.nodo).forEach((b) => { b.disabled = false; }); this.pintarCabecera();
  }
  // Mira la página terminada como si fuera un celular, sin gastar IA, y ofrece arreglar lo que esté mal o completar tus datos.
  async revisar(codigo, lista, turno) {
    this.nota.hidden = true;
    if (esSVG(codigo, this.lengua) || !this.o.alPedir) return;
    REVISADAS[codigo] ||= await revisarPagina(lista);
    if (turno !== this.turno || this.nodo.hidden || this.enVivo) return;
    const { fallas, faltan } = REVISADAS[codigo], v = this.o.versiones?.() || [];
    if (v.length && v.at(-1).codigo !== codigo) return;
    const ver = (ico, texto, ...b) => { this.nota.replaceChildren(icono(ico, 16), el("span", { textContent: texto }), ...b, botonIcono("cerrar", "Cerrar", () => { this.nota.hidden = true; REVISADAS[codigo] = { fallas: [], faltan: [] }; })); this.nota.hidden = false; };
    // Salió rota: la arregla sola, la prueba y recién ahí la cambia. Hasta tres vueltas: un error suele tapar a otro.
    if (fallas.some((x) => NO_ANDA.test(x)) && !TRATADAS.has(codigo)) {
      TRATADAS.add(codigo);
      ver("ojo", "Salió con un error. Lo estoy arreglando…");
      let c = codigo, mal = fallas;
      for (let i = 0; i < 3 && mal.length; i++) {
        const r = await post("/api/reparar", { codigo: c, fallas: mal.filter((x) => NO_ANDA.test(x)).join("\n") }).catch(() => null);
        if (!r?.codigo) break;
        c = r.codigo; mal = (await revisarPagina(await vestida(c))).fallas.filter((x) => NO_ANDA.test(x));
      }
      if (turno !== this.turno || this.nodo.hidden || this.codigo !== codigo) return;
      if (!mal.length && c !== codigo) { this.nota.hidden = true; TRATADAS.add(c); return this.o.alCambiar(c, "Arreglo automático: había salido con un error."); }
    }
    if (faltan.length && !fallas.some((x) => NO_ANDA.test(x))) ver("lapiz", `Faltan tus datos: ${faltan.slice(0, 3).join(", ")}${faltan.length > 3 ? "…" : ""}`, boton("Completar", () => this.completar(faltan), { clase: "btn chico" }));
    else if (fallas.some((x) => NO_ANDA.test(x))) ver("ojo", "Me salió con un error y no anda bien.", boton("Arreglar", () => { this.nota.hidden = true; this.o.alPedir(pedirArreglo(fallas)); }, { clase: "btn chico primario" }));
    else if (fallas.length && this.error.hidden) ver("ojo", `Vi ${fallas.length === 1 ? "un detalle" : `${fallas.length} detalles`} para mejorar.`, boton("Ver", () => dialogo({ titulo: "Lo que vi", cancelar: "", aceptar: "Cerrar", cuerpo: el("ul", { className: "detalles" }, fallas.map((f) => el("li", { textContent: f }))) }), { clase: "btn chico" }), boton("Arreglar", () => { this.nota.hidden = true; this.o.alPedir(pedirArreglo(fallas)); }, { clase: "btn chico" }));
  }
  async completar(faltan) {
    const r = await dialogo({ titulo: "Completá tus datos", texto: "Dejá vacío lo que no quieras cambiar.", aceptar: "Ponerlos", campos: faltan.map((f, i) => ({ id: `d${i}`, etiqueta: f.slice(1, -1).replace(/^./, (x) => x.toUpperCase()) })) });
    if (!r) return;
    const nuevo = completarDatos(this.codigo, Object.fromEntries(faltan.map((f, i) => [f, r[`d${i}`]])));
    if (nuevo !== this.codigo) this.o.alCambiar(nuevo, "Completé mis datos en la página.");
  }
  variar() {
    const pedir = (b) => ({ ico: b.ico, texto: b.texto, hacer: () => this.o.alPedir(b.pide) });
    menu(this.bVariar, [this.lengua === "html" && vestir(this.codigo, { "--fondo": "", "--panel": "", "--tinta": "", "--acento": "", "--sobre-acento": "", "--apoyo": "", "--titulo": "", "--letra": "" }) ? { ico: "paleta", texto: "Cambiar colores y letras", hacer: () => this.looks() } : null, ...Object.values(BOTONES).map(pedir)]);
  }
  // Otros colores y letras al instante, sin gastar un mensaje de IA.
  looks() {
    intentar(async () => {
      LOOKS ||= (await api("/api/looks")).looks;
      const original = this.codigo;
      let elegido = null;
      const probar = async (l, b) => {
        elegido = l; $$("button", grilla).forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
        const turno = ++this.turno, lista = await vestida(vestir(original, l.v));
        if (turno === this.turno && !this.nodo.hidden) { this.nota.hidden = true; this.marco.replaceChildren(marco({ srcdoc: paraVer(lista, "html") })); this.acomodar(); }
      };
      const grilla = el("div", { className: "looks" }, LOOKS.map((l) => { const b = el("button", { type: "button", "aria-pressed": "false", title: l.nombre, style: { background: l.v["--fondo"], color: l.v["--tinta"], fontFamily: l.v["--titulo"] }, onclick: () => probar(l, b) }, el("b", { textContent: "Aa" }), el("i", { style: { background: l.v["--acento"] } }), el("i", { style: { background: l.v["--apoyo"] } }), el("small", { textContent: l.nombre })); return b; }));
      const tira = el("div", { className: "panel-looks" }, grilla, el("div", { className: "fila final" }, boton("Cancelar", () => { tira.remove(); this.cargar(); }, { clase: "btn chico" }), boton("Usar este", () => { tira.remove(); if (elegido) this.o.alCambiar(vestir(original, elegido.v), `Le cambié los colores y las letras: ${elegido.nombre}.`); }, { clase: "btn chico primario" })));
      $(".panel-looks", this.nodo)?.remove();
      this.cuerpo.before(tira);
    });
  }
  // La página lista para llevar: con sus fotos adentro y los detalles que se arreglan solos.
  async terminada() { return arreglarGratis(await vestida(this.codigo)); }
  async publicar() {
    const r = await dialogo({ titulo: "Publicarla en internet", aceptar: "Bajarla y abrir la página", cuerpo: el("ol", { className: "detalles" }, ["Se baja el archivo de tu página.", "Se abre Netlify Drop, un servicio gratis para publicar.", "Arrastrá el archivo ahí y te da un enlace para compartir."].map((t) => el("li", { textContent: t }))), texto: "Lo que publiques lo puede ver cualquiera: no pongas tu dirección, tu teléfono ni datos de otras personas. Si sos menor, mostrásela antes a un adulto." });
    if (!r) return;
    descargar("index.html", await this.terminada(), "text/html");
    open("https://app.netlify.com/drop", "_blank", "noopener");
  }
  async bajar() {
    const svg = esSVG(this.codigo, this.lengua), nombre = tituloPagina(this.codigo, this.lengua).replace(/[\\/:*?"<>|]+/g, "").trim() || "timai";
    descargar(`${nombre}.${svg ? "svg" : "html"}`, svg ? this.codigo : await this.terminada(), svg ? "image/svg+xml" : "text/html");
  }
  aProyecto() {
    intentar(async () => {
      const r = await dialogo({ titulo: "Seguirla en Código", texto: "Se guarda en una carpeta de tu PC y la podés editar, con archivos y todo.", aceptar: "Crear proyecto", campos: [{ id: "nombre", etiqueta: "Nombre", valor: tituloPagina(this.codigo, this.lengua) }] });
      if (!r?.nombre) return;
      const { proyecto } = await post("/api/proyectos", { nombre: r.nombre });
      await post(`/api/codigo/${proyecto.id}/guardar`, { ruta: "index.html", contenido: await this.terminada(), nuevo: true });
      ir(`#/codigo/${proyecto.id}`);
    });
  }
  cerrar() { this.dejarDeEscribir(); this.turno = (this.turno || 0) + 1; $(".panel-looks", this.nodo)?.remove(); this.enVivo = false; this.nodo.hidden = true; this.marco.replaceChildren(); }
  soltar() { this.turno = -1; this.medida.disconnect(); removeEventListener("message", this.oir); clearTimeout(this.relojVivo); }
}
