"use strict";
// Código: los archivos del proyecto, un editor, la vista previa y Timai programando al lado (cada cambio se revisa antes).

const LENGUA = (ruta) => (ruta.split(".").pop() || "").toLowerCase();
const SE_VE = (ruta) => /\.(html?|svg)$/i.test(ruta);

Vistas.codigo = {
  montar(raiz, [pid, cid]) { return pid ? taller(raiz, pid, cid) : elegirProyecto(raiz); },
};

function elegirProyecto(raiz) {
  const nuevo = async () => { const p = await crearProyecto(); if (p) ir(`#/codigo/${p.id}`); };
  const grilla = el("div", { className: "grilla" });
  raiz.append(cabecera("Código", "Timai escribe y cambia archivos de una carpeta tuya. Vos revisás cada cambio y lo probás al lado.", boton("Proyecto nuevo", nuevo, { ico: "mas", clase: "btn primario" })), grilla,
    el("section", { className: "inicio-abajo" }, el("header", {}, el("h2", { textContent: "Empezá de uno que ya anda" })), el("p", { className: "tenue", textContent: "Se copia en una carpeta tuya, con el código para mirar, tocar y aprender." }),
      el("div", { className: "galeria" }, EJEMPLOS.map(([id, t, d]) => el("button", { type: "button", className: "obra", onclick: (e) => { const b = e.currentTarget; b.disabled = true; intentar(async () => { const { proyecto } = await post("/api/proyectos", { ejemplo: id }); ir(`#/codigo/${proyecto.id}`); }).finally(() => (b.disabled = false)); } },
        el("img", { src: `ejemplos/${id}.webp`, alt: "", loading: "lazy" }), el("span", {}, el("b", { textContent: t }), el("small", { textContent: d })))))));
  intentar(async () => {
    const { proyectos } = await api("/api/proyectos");
    if (!proyectos.length) return grilla.remove();
    grilla.append(...proyectos.map((p) => el("a", { className: "tarjeta enlace", href: `#/codigo/${p.id}` }, icono("codigo", 22), el("h3", { textContent: p.nombre }), el("p", { className: "tenue dos ruta", textContent: p.carpeta }), el("small", { className: "tenue", textContent: hace(p.tocado) }))));
  });
}

// ------------------------------------------------------------------ editor con colores y números de renglón
class Editor {
  constructor(alCambiar) {
    this.texto = el("textarea", { spellcheck: false, wrap: "off", "aria-label": "Código" });
    this.pintado = el("code");
    this.numeros = el("div", { className: "numeros", "aria-hidden": "true" });
    this.nodo = el("div", { className: "editor" }, this.numeros, el("div", { className: "editor-zona" }, el("pre", { "aria-hidden": "true" }, this.pintado), this.texto));
    const pre = $("pre", this.nodo);
    this.texto.addEventListener("scroll", () => { pre.style.transform = `translate(${-this.texto.scrollLeft}px, ${-this.texto.scrollTop}px)`; this.numeros.style.transform = `translateY(${-this.texto.scrollTop}px)`; });
    this.texto.oninput = () => { this.pintar(); alCambiar(this.texto.value); };
    this.texto.onkeydown = (e) => {
      if (e.key === "Tab" && !e.ctrlKey) { e.preventDefault(); this.sangrar(e.shiftKey); }
      else if (e.key === "Enter" && !e.ctrlKey) {
        const v = this.texto.value, i = this.texto.selectionStart, s = v.slice(v.lastIndexOf("\n", i - 1) + 1, i).match(/^[ \t]*/)[0];
        if (s) { e.preventDefault(); document.execCommand("insertText", false, "\n" + s); }
      }
    };
  }
  sangrar(atras) {
    const t = this.texto, v = t.value, a = t.selectionStart, b = t.selectionEnd;
    if (a === b && !atras) return document.execCommand("insertText", false, "  ");
    const ini = v.lastIndexOf("\n", a - 1) + 1;
    const nuevo = v.slice(ini, b).split("\n").map((l) => (atras ? l.replace(/^( {1,2}|\t)/, "") : "  " + l)).join("\n");
    t.setSelectionRange(ini, b);
    document.execCommand("insertText", false, nuevo);
    t.setSelectionRange(ini, ini + nuevo.length);
  }
  poner(contenido, lengua) {
    this.lengua = lengua;
    this.texto.value = contenido;
    this.texto.scrollTop = this.texto.scrollLeft = 0;
    this.pintar();
  }
  pintar() {
    const v = this.texto.value;
    if (v.length < 150000) pintarCodigo(this.pintado, v + "\n", this.lengua); else this.pintado.textContent = v + "\n";
    const n = v.split("\n").length;
    if (n !== this.n) { this.n = n; this.numeros.textContent = Array.from({ length: n }, (_, i) => i + 1).join("\n"); }
  }
}

// ------------------------------------------------------------------ la mesa de trabajo
function taller(raiz, pid, cid) {
  raiz.classList.add("vista-codigo");
  const abiertos = new Map();      // ruta -> { disco, texto }
  let actual = "", vista = "", archivos = [], modo = "codigo", cerradas = new Set(), servido = "";
  const base = `/api/codigo/${encodeURIComponent(pid)}`;

  const arbol = el("div", { className: "arbol", role: "tree", "aria-label": "Archivos" });
  const nombre = el("a", { className: "volver", href: `#/proyectos/${pid}` }, icono("volver", 15), el("span", { textContent: "Proyecto" }));
  const fichas = el("div", { className: "fichas", role: "tablist" });
  const editor = new Editor((v) => { const a = abiertos.get(actual); if (a) { a.texto = v; pintarFichas(); } });
  const prueba = marco({});
  let senalado = null;
  const senalar = (x) => { senalado = x; hilo.red.arriba(x ? el("span", { className: "adjunto senalado" }, icono("senalar", 15), el("span", { textContent: x.nombre }), botonIcono("cerrar", "Soltar", () => senalar(null))) : null); if (x) hilo.red.foco(); };
  const bSenalar = el("button", { type: "button", className: "btn chico", hidden: true, "aria-pressed": "false", title: "Tocá una parte de la página y decile a Timai qué cambiar", onclick: () => { const si = bSenalar.getAttribute("aria-pressed") !== "true"; bSenalar.setAttribute("aria-pressed", String(si)); prueba.contentWindow?.postMessage({ timai: "senalar", si }, "*"); } }, icono("senalar", 16), el("span", { textContent: "Señalar" }));
  const quejas = el("div", { className: "panel-error", hidden: true });
  const nada = vacio("codigo", "Elegí un archivo", "O pedile algo a Timai a la derecha: arma los archivos y vos los aceptás.");
  const dif = el("div", { className: "dif-caja", hidden: true });
  const zona = el("div", { className: "zona-codigo" }, nada, editor.nodo, prueba, dif);
  const bCodigo = el("button", { type: "button", textContent: "Código", onclick: () => ponerModo("codigo") });
  const bVista = el("button", { type: "button", textContent: "Probar", onclick: () => ponerModo("vista") });
  const bGuardar = boton("Guardar", () => intentar(() => guardar(actual)), { ico: "tilde", clase: "btn chico", titulo: "Guardar (Ctrl+S)" });
  const bGrande = botonIcono("globo", "Verla en el navegador", () => servido && abrirNavegador(servido));
  const deshechos = new Set(), bRehacer = botonIcono("rehacer2", "Rehacer lo que deshiciste", () => intentar(async () => { const r = actual; await post(`${base}/rehacer`, { ruta: r }); deshechos.delete(r); await releer(r); await leerArbol(); pintarFichas(); probar(); }));
  const bDeshacer = botonIcono("deshacer", "Volver a la versión anterior de este archivo", () => deshacer(actual));

  const panelArchivos = el("aside", { className: "archivos" }, el("header", {}, nombre, el("span", { className: "espacio" }),
    botonIcono("mas", "Archivo nuevo", () => archivoNuevo()), botonIcono("carpeta", "Abrir la carpeta en Windows", () => intentar(() => post(`${base}/mostrar`)))), arbol);
  const centro = el("section", { className: "mesa" }, el("header", {}, fichas, el("span", { className: "espacio" }), bSenalar, bGrande, bDeshacer, bRehacer, bGuardar, el("div", { className: "opciones" }, bCodigo, bVista)), quejas, zona);

  // --- charla con Timai
  let preguntar = false;
  const bModo = el("button", { type: "button", className: "ficha", "aria-pressed": "false", title: "Prendido: Timai solo contesta o planea, sin proponer cambios" }, icono("chat", 16), el("span", { textContent: "Solo preguntar" }));
  bModo.onclick = () => { preguntar = !preguntar; bModo.setAttribute("aria-pressed", String(preguntar)); };
  const alCambiar = (c, nueva) => { cid = c.id; if (nueva) history.replaceState(null, "", `#/codigo/${pid}/${c.id}`); titulo.replaceChildren(el("span", { textContent: c.titulo }), icono("abajo", 15)); };
  const hilo = new Hilo({
    tipo: "codigo", proyecto: pid, alCambiar, pintarCambios, antes: guardarTodo,
    extra: () => { const d = { abierto: actual, modo: preguntar ? "preguntar" : "cambiar", senalado: senalado?.html }; senalar(null); return d; }, alEmpezar: () => { bienvenida.hidden = true; },
    redactor: { ejemplo: "Pedile un cambio a Timai…", extras: [bModo], compacto: true },
  });
  const titulo = el("button", { type: "button", className: "titulo-charla", onclick: () => menuCharlas() }, el("span", { textContent: "Charla nueva" }), icono("abajo", 15));
  const bienvenida = el("div", { className: "bienvenida" }, el("p", { className: "tenue", textContent: "Contame qué querés construir. Te muestro cada cambio antes de tocar un archivo." }),
    ["Mejorá cómo se ve en el celular", "Explicame cómo funciona este proyecto", "Buscá errores y arreglalos"].map((t) => boton(t, () => hilo.enviar(t), { clase: "ficha" })));
  const charla = el("aside", { className: "charla-codigo" }, el("header", {}, titulo, el("span", { className: "espacio" }), botonIcono("mas", "Charla nueva", () => ir(`#/codigo/${pid}`))), bienvenida, hilo.caja, hilo.red.nodo);
  raiz.append(panelArchivos, centro, charla);

  async function menuCharlas() {
    const { charlas } = await api(`/api/charlas?tipo=codigo&proyecto=${encodeURIComponent(pid)}`);
    menu(titulo, [...charlas.slice(0, 12).map((c) => ({ ico: "chat", texto: c.titulo, hacer: () => ir(`#/codigo/${pid}/${c.id}`) })),
      hilo.charla ? { ico: "tacho", texto: "Borrar esta charla", peligro: true, hacer: async () => { if (await confirmar("¿Borrar esta charla?", "Los archivos quedan como están.", "Borrar", true)) intentar(async () => { await post(`/api/charla/${hilo.charla.id}`, { borrar: true }); ir(`#/codigo/${pid}`); }); } } : null,
      charlas.length ? null : { ico: "chat", texto: "Todavía no hay otras charlas", hacer() {} }]);
  }

  // --- archivos
  async function leerArbol() {
    const d = await api(`${base}/arbol`);
    archivos = d.archivos; vista = d.vista;
    pintarArbol();
    if (d.cortado) arbol.append(el("p", { className: "tenue", textContent: "Hay más archivos de los que puedo mostrar." }));
  }
  function pintarArbol() {
    arbol.replaceChildren(...archivos.filter((a) => ![...cerradas].some((c) => a.ruta.startsWith(c + "/"))).map((a) => {
      const partes = a.ruta.split("/");
      const b = el("button", { type: "button", role: "treeitem", className: "rama" + (a.ruta === actual ? " actual" : ""), title: a.ruta, style: { paddingLeft: `${10 + (partes.length - 1) * 14}px` } },
        icono(a.carpeta ? "carpeta" : "archivo", 15), el("span", { textContent: partes.at(-1) }));
      if (a.carpeta) b.setAttribute("aria-expanded", String(!cerradas.has(a.ruta)));
      b.onclick = () => { if (a.carpeta) { cerradas.has(a.ruta) ? cerradas.delete(a.ruta) : cerradas.add(a.ruta); pintarArbol(); } else intentar(() => abrir(a.ruta)); };
      b.oncontextmenu = (e) => { e.preventDefault(); menu(b, [
        { ico: "lapiz", texto: "Cambiar nombre", hacer: async () => { const r = await dialogo({ titulo: "Cambiar nombre", aceptar: "Guardar", campos: [{ id: "n", etiqueta: "Nombre (con su carpeta)", valor: a.ruta }] }); if (r?.n && r.n !== a.ruta) intentar(async () => { await guardarTodo(); await post(`${base}/renombrar`, { ruta: a.ruta, nueva: r.n }); cerrarDe(a.ruta); await leerArbol(); if (!a.carpeta) await abrir(r.n); }); } },
        { ico: "tacho", texto: "Mandar a la Papelera", peligro: true, hacer: async () => { if (await confirmar(`¿Borrar «${a.ruta}»?`, "Va a la Papelera de Windows.", "Borrar", true)) intentar(async () => { await post(`${base}/borrar`, { ruta: a.ruta }); cerrarDe(a.ruta); await leerArbol(); }); } }]); };
      return b;
    }));
    if (!archivos.length) arbol.append(el("p", { className: "tenue", textContent: "La carpeta está vacía." }));
  }
  function cerrarDe(ruta) { for (const r of [...abiertos.keys()]) if (r === ruta || r.startsWith(ruta + "/")) abiertos.delete(r); if (!abiertos.has(actual)) mostrar([...abiertos.keys()][0] || ""); }
  async function archivoNuevo() {
    const r = await dialogo({ titulo: "Archivo nuevo", aceptar: "Crear", campos: [{ id: "n", etiqueta: "Nombre", ejemplo: "index.html", ayuda: "Podés ponerle carpeta: imagenes/notas.txt" }] });
    if (r?.n) intentar(async () => { await post(`${base}/guardar`, { ruta: r.n, contenido: "", nuevo: true }); await leerArbol(); await abrir(r.n); });
  }
  async function abrir(ruta) {
    if (!abiertos.has(ruta)) { const { contenido } = await api(`${base}/leer?ruta=${encodeURIComponent(ruta)}`); const t = contenido.replace(/\r\n/g, "\n"); const mio = localStorage.getItem(resguardo(ruta)); abiertos.set(ruta, { disco: t, texto: mio ?? t }); if (mio != null && mio !== t) aviso("Recuperé lo que habías escrito y no se había guardado.", "ok"); }
    mostrar(ruta);
    if (!SE_VE(ruta) && modo === "vista") ponerModo("codigo");
  }
  function mostrar(ruta) {
    actual = ruta;
    cerrarDif();
    const a = abiertos.get(ruta);
    if (a) editor.poner(a.texto, LENGUA(ruta));
    pintarFichas(); pintarArbol(); ponerModo(modo);
  }
  function pintarFichas() {
    fichas.replaceChildren(...[...abiertos].map(([ruta, a]) => el("span", { className: "ficha-archivo" + (ruta === actual ? " actual" : ""), title: ruta },
      el("button", { type: "button", role: "tab", "aria-selected": String(ruta === actual), textContent: ruta.split("/").at(-1) + (a.texto !== a.disco ? " •" : ""), onclick: () => mostrar(ruta) }),
      botonIcono("cerrar", `Cerrar ${ruta}`, () => intentar(async () => { await guardar(ruta); abiertos.delete(ruta); mostrar(ruta === actual ? [...abiertos.keys()].at(-1) || "" : actual); })))));
    $(".actual", fichas)?.scrollIntoView({ block: "nearest", inline: "nearest" });
    const a = abiertos.get(actual);
    bGuardar.disabled = !a || a.texto === a.disco;
    bDeshacer.disabled = !a; bRehacer.hidden = !deshechos.has(actual);
  }
  async function guardar(ruta) {
    const a = abiertos.get(ruta);
    if (!a || a.texto === a.disco) return;
    const texto = a.texto;
    await post(`${base}/guardar`, { ruta, contenido: texto, esperado: a.disco });
    a.disco = texto; deshechos.delete(ruta); localStorage.removeItem(resguardo(ruta));
    pintarFichas(); probar();
  }
  async function guardarTodo() { for (const r of abiertos.keys()) await guardar(r); }
  // Si al salir no se pudo guardar, lo escrito queda en esta PC y vuelve a aparecer al abrir el archivo.
  const resguardo = (ruta) => `sin-guardar:${pid}:${ruta}`;
  async function guardarAlSalir() {
    for (const [r, a] of abiertos) try { await guardar(r); } catch (e) { try { localStorage.setItem(resguardo(r), a.texto); aviso(`No pude guardar «${r}», pero lo que escribiste no se perdió: abrilo de nuevo y va a estar.`, "alerta"); } catch { aviso(e.message, "error"); } }
  }
  async function releer(ruta) {
    if (!abiertos.has(ruta)) return;
    try { const t = (await api(`${base}/leer?ruta=${encodeURIComponent(ruta)}`)).contenido.replace(/\r\n/g, "\n"); abiertos.set(ruta, { disco: t, texto: t }); if (ruta === actual) editor.poner(t, LENGUA(ruta)); } catch { cerrarDe(ruta); }
  }
  async function deshacer(ruta) {
    await intentar(async () => { await guardar(ruta); await post(`${base}/deshacer`, { ruta }); deshechos.add(ruta); await releer(ruta); await leerArbol(); pintarFichas(); probar(); aviso(`«${ruta}» volvió a su versión anterior.`, "ok"); });
  }

  // --- probar
  const paginaDePrueba = () => (SE_VE(actual) ? actual : archivos.find((a) => a.ruta === "index.html")?.ruta || archivos.find((a) => /\.html?$/i.test(a.ruta))?.ruta || "");
  // Un .js suelto corre encerrado (correr.js). Si falla, Timai lo arregla en la charla de al lado.
  function correrArchivo() {
    $(".consola", centro)?.remove();
    const c = Correr.consola(abiertos.get(actual)?.texto ?? editor.valor, (t) => hilo.enviar(t));
    centro.append(c);
  }
  function ponerModo(m) {
    if (m === "vista" && !paginaDePrueba()) {
      if (modo !== "vista") { if (Correr.sabe((actual || "").split(".").pop())) correrArchivo(); else aviso("Para probar hace falta una página .html en el proyecto, o abrí un archivo .js.", "alerta"); }
      m = "codigo";
    }
    modo = m;
    bCodigo.setAttribute("aria-pressed", String(m === "codigo")); bVista.setAttribute("aria-pressed", String(m === "vista"));
    nada.hidden = m === "vista" || !!actual || !dif.hidden; editor.nodo.hidden = m === "vista" || !actual || !dif.hidden; prueba.hidden = m !== "vista" || !dif.hidden;
    bSenalar.hidden = bGrande.hidden = m !== "vista";
    if (m === "vista") probar(); else { prueba.removeAttribute("src"); servido = ""; quejas.hidden = true; }
  }
  let relojPrueba = 0;
  function probar() {
    if (modo !== "vista") return;
    const p = paginaDePrueba();
    if (!p) return ponerModo("codigo");
    quejas.hidden = true;
    servido = vista + p.split("/").map(encodeURIComponent).join("/");
    clearTimeout(relojPrueba);   // al abrir un proyecto llegan dos pedidos seguidos: se carga una sola vez
    relojPrueba = setTimeout(() => { if (modo === "vista") prueba.src = `${servido}?t=${Date.now()}`; }, 150);
  }
  const oir = (ev) => {
    if (ev.source !== prueba.contentWindow) return;
    if (ev.data?.timai === "elegido") { bSenalar.setAttribute("aria-pressed", "false"); if (ev.data.html) senalar({ html: String(ev.data.html).slice(0, 700), nombre: String(ev.data.nombre).slice(0, 40) }); return; }
    if (ev.data?.timai !== "error") return;
    const t = String(ev.data.texto).slice(0, 300);
    quejas.replaceChildren(el("span", { textContent: `La página dio un error: ${t}` }), boton("Que Timai lo arregle", () => { quejas.hidden = true; hilo.enviar(`Al probar ${paginaDePrueba()} aparece este error: ${t}. Arreglalo.`); }, { clase: "btn chico" }));
    quejas.hidden = false;
  };
  addEventListener("message", oir);

  // --- cambios propuestos
  function verDif(c) {
    const { caja } = verDiferencias(c.antes, c.despues);
    dif.replaceChildren(el("header", {}, el("b", { textContent: c.ruta }), el("span", { className: "espacio" }), botonIcono("cerrar", "Cerrar", () => { cerrarDif(); ponerModo(modo); })), caja);
    dif.hidden = false; ponerModo("codigo");
  }
  function cerrarDif() { dif.hidden = true; dif.replaceChildren(); }
  function pintarCambios(cuerpo, cambios, ultimo) {
    const estados = new Map();
    const filas = cambios.map((c) => {
      const d = verDiferencias(c.antes, c.despues);
      const fila = el("div", { className: "cambio" });
      const pintar = (e) => {
        estados.set(c.ruta, e);
        fila.dataset.estado = e;
        fila.replaceChildren(el("button", { type: "button", className: "cambio-nombre", title: "Ver qué cambia", onclick: () => verDif(c) }, el("b", { textContent: c.ruta }),
          el("small", {}, el("i", { className: "suma", textContent: `+${d.mas}` }), " ", el("i", { className: "resta", textContent: `−${d.menos}` }))),
          ...[e === "pendiente" ? [boton("Descartar", () => { pintar("descartado"); resumen(); }, { clase: "btn chico" }), boton("Aceptar", () => aceptar(c), { clase: "btn chico primario" })]
            : e === "aceptado" ? [el("small", { className: "bien", textContent: "Aplicado" }), boton("Deshacer", () => intentar(async () => { await deshacer(c.ruta); pintar("pendiente"); resumen(); }), { clase: "btn chico" })]
            : el("small", { className: "tenue", textContent: e === "descartado" ? "Descartado" : "" })].flat());
      };
      fila.pintar = pintar;
      return { c, fila };
    });
    const pie = el("div", { className: "fila final" });
    const resumen = () => { const n = [...estados.values()].filter((e) => e === "pendiente").length; pie.hidden = n < 2; pie.replaceChildren(boton(`Aceptar los ${n}`, async () => { for (const { c, fila } of filas) if (fila.dataset.estado === "pendiente" && !(await aceptar(c))) break; }, { clase: "btn primario" })); };
    const aceptar = (c) => intentar(async () => {
      if (abiertos.has(c.ruta)) await guardar(c.ruta);
      await post(`${base}/guardar`, { ruta: c.ruta, contenido: c.despues, esperado: c.antes });
      deshechos.delete(c.ruta);
      filas.find((f) => f.c === c).fila.pintar("aceptado");
      resumen(); cerrarDif();
      await leerArbol();
      if (abiertos.has(c.ruta)) await releer(c.ruta); else await abrir(c.ruta);
      if (SE_VE(c.ruta) || modo === "vista") ponerModo("vista"); else ponerModo(modo);
      pintarFichas();
      return true;
    });
    filas.forEach(({ fila }) => fila.pintar(ultimo ? "pendiente" : "viejo"));
    resumen();
    if (ultimo) filas.forEach(({ c, fila }) => api(`${base}/leer?ruta=${encodeURIComponent(c.ruta)}`).then((r) => { if (r.contenido.replace(/\r\n/g, "\n") === c.despues) { fila.pintar("aceptado"); resumen(); } }).catch(() => {}));
    cuerpo.append(el("div", { className: "cambios" }, filas.map((f) => f.fila)), pie);
  }

  intentar(async () => {
    const { proyecto } = await api(`/api/proyectos/${encodeURIComponent(pid)}`).catch((e) => { ir("#/codigo"); throw e; });
    $("span", nombre).textContent = proyecto.nombre;
    await leerArbol();
    const primero = archivos.find((a) => a.ruta === "index.html") || archivos.find((a) => !a.carpeta && /\.(html?|js|py|css|md|txt)$/i.test(a.ruta));
    if (primero) { await abrir(primero.ruta); if (SE_VE(primero.ruta)) ponerModo("vista"); } else ponerModo("codigo");
    if (cid) { bienvenida.hidden = true; await hilo.cargar(cid); alCambiar(hilo.charla); } else hilo.red.foco();
  });
  pintarFichas(); ponerModo("codigo");
  return {
    hilo,
    tecla(e) { if (e.ctrlKey && e.key.toLowerCase() === "s") { e.preventDefault(); intentar(() => guardar(actual)); return true; } },
    tituloNuevo(c) { if (hilo.charla?.id === c.id) $("span", titulo).textContent = c.titulo; },
    salir() { hilo.soltar(); removeEventListener("message", oir); guardarAlSalir(); },
  };
}
