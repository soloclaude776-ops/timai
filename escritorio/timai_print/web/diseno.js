"use strict";
// Diseño: un editor visual (SVG) con plantillas, capas y «Diseñá con Timai». El documento es el mismo de diseno.py.

const NS = "http://www.w3.org/2000/svg";
const s = (tag, atributos = {}, ...hijos) => {
  const n = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(atributos)) if (v != null && v !== false) n.setAttribute(k, v);
  n.append(...hijos.filter((h) => h != null));
  return n;
};
const FUENTES = ["Segoe UI", "Georgia", "Impact", "Arial Black", "Trebuchet MS", "Verdana", "Consolas", "Comic Sans MS"];
const TAMANOS = [["Publicación cuadrada", 1080, 1080], ["Historia o estado", 1080, 1920], ["Afiche", 1240, 1754], ["Presentación", 1920, 1080], ["Miniatura de video", 1280, 720], ["Logo", 800, 800], ["Tarjeta", 1050, 600]];
const COLORES = ["#0f766e", "#5eead4", "#051a18", "#1c1f22", "#f4f3ef", "#ffffff", "#000000", "#e4572e", "#f2b134", "#3a6ea5", "#7a5195", "#8a8f94"];
const NOMBRES = { texto: "Texto", rect: "Rectángulo", elipse: "Círculo", linea: "Línea", triangulo: "Triángulo", estrella: "Estrella", imagen: "Foto", carita: "Carita de Timai" };

// ------------------------------------------------------------------ dibujar
const lapiz = document.createElement("canvas").getContext("2d");
function renglones(e) {
  lapiz.font = `${e.cursiva ? "italic " : ""}${e.peso || 600} ${e.tam}px "${e.fuente || "Segoe UI"}"`;
  if ("letterSpacing" in lapiz) lapiz.letterSpacing = `${e.espacio || 0}px`;
  const mide = (t) => lapiz.measureText(t).width, salida = [];
  for (const parrafo of String(e.texto || "").split("\n")) {
    let linea = "";
    for (let palabra of parrafo.split(" ")) {
      const junto = linea ? `${linea} ${palabra}` : palabra;
      if (mide(junto) <= e.w + 0.5 || !linea && mide(palabra) <= e.w) { linea = junto; continue; }
      if (linea) { salida.push(linea); linea = ""; }
      while (palabra.length > 1 && mide(palabra) > e.w) {
        let n = palabra.length - 1;
        while (n > 1 && mide(palabra.slice(0, n)) > e.w) n--;
        salida.push(palabra.slice(0, n)); palabra = palabra.slice(n);
      }
      linea = palabra;
    }
    salida.push(linea);
  }
  return salida;
}
const altoLinea = (e) => e.tam * (e.alto_linea || 1.15);

function dibujarElemento(e) {
  const pinta = { fill: e.color || "#0f766e" };
  if (e.borde && e.color_borde && e.color_borde !== "none") Object.assign(pinta, { stroke: e.color_borde, "stroke-width": e.borde });
  let forma;
  if (e.tipo === "rect") forma = s("rect", { x: e.x, y: e.y, width: e.w, height: e.h, rx: Math.min(e.radio || 0, e.w / 2, e.h / 2), ...pinta });
  else if (e.tipo === "elipse") forma = s("ellipse", { cx: e.x + e.w / 2, cy: e.y + e.h / 2, rx: e.w / 2, ry: e.h / 2, ...pinta });
  else if (e.tipo === "linea") forma = s("rect", { x: e.x, y: e.y, width: e.w, height: Math.max(1, e.h), rx: Math.min(e.w, e.h) / 2, fill: e.color });
  else if (e.tipo === "triangulo") forma = s("polygon", { points: `${e.x + e.w / 2},${e.y} ${e.x + e.w},${e.y + e.h} ${e.x},${e.y + e.h}`, "stroke-linejoin": "round", ...pinta });
  else if (e.tipo === "estrella") {
    const p = Array.from({ length: 10 }, (_, i) => { const a = -Math.PI / 2 + (i * Math.PI) / 5, r = i % 2 ? 0.42 : 1; return `${e.x + e.w / 2 + (Math.cos(a) * r * e.w) / 2},${e.y + e.h / 2 + (Math.sin(a) * r * e.h) / 2}`; });
    forma = s("polygon", { points: p.join(" "), "stroke-linejoin": "round", ...pinta });
  } else if (e.tipo === "carita") {
    const v = s("svg", { x: e.x, y: e.y, width: e.w, height: e.h, viewBox: "10 10 492 492", preserveAspectRatio: "xMidYMid meet" });
    v.append(s("rect", { x: 10, y: 10, width: 492, height: 492, rx: 150, fill: "#0f766e" }), s("rect", { x: 61, y: 92, width: 390, height: 288, rx: 82, fill: "#051a18" }),
      s("rect", { x: 160, y: 174, width: 60, height: 124, rx: 30, fill: "#5eead4" }), s("rect", { x: 292, y: 174, width: 60, height: 124, rx: 30, fill: "#5eead4" }));
    forma = v;
  } else if (e.tipo === "imagen") {
    if (e.src) {
      const id = `r${e.id}`;
      forma = s("g", {}, s("clipPath", { id }, s("rect", { x: e.x, y: e.y, width: e.w, height: e.h, rx: Math.min(e.radio || 0, e.w / 2, e.h / 2) })),
        s("image", { href: e.src, x: e.x, y: e.y, width: e.w, height: e.h, preserveAspectRatio: "xMidYMid slice", "clip-path": `url(#${id})` }));
    } else forma = s("rect", { x: e.x, y: e.y, width: e.w, height: e.h, rx: e.radio || 0, fill: "#8a8f94", "fill-opacity": 0.35 });
  } else {
    const L = renglones(e), alto = altoLinea(e);
    e.h = Math.round(L.length * alto * 100) / 100;
    const ancla = { center: "middle", right: "end" }[e.alin] || "start", x = e.x + (e.alin === "center" ? e.w / 2 : e.alin === "right" ? e.w : 0);
    const t = s("text", { "font-family": `"${e.fuente || "Segoe UI"}", sans-serif`, "font-size": e.tam, "font-weight": e.peso || 600, "font-style": e.cursiva ? "italic" : null, "letter-spacing": e.espacio || null, "text-anchor": ancla, ...pinta });
    if (pinta.stroke) t.setAttribute("paint-order", "stroke");
    L.forEach((l, i) => { const r = s("tspan", { x, y: e.y + i * alto + alto / 2 + e.tam * 0.35 }); r.textContent = l || "\u200b"; t.append(r); });
    forma = s("g", {}, s("rect", { x: e.x, y: e.y, width: e.w, height: e.h, fill: "transparent" }), t);
  }
  return s("g", { "data-id": e.id, opacity: e.op ?? 1, transform: e.rot ? `rotate(${e.rot} ${e.x + e.w / 2} ${e.y + e.h / 2})` : null }, forma);
}
function dibujarDocumento(d) {
  const v = s("svg", { xmlns: NS, viewBox: `0 0 ${d.ancho} ${d.alto}`, width: d.ancho, height: d.alto });
  if (d.fondo !== "none") v.append(s("rect", { class: "lienzo-fondo", width: d.ancho, height: d.alto, fill: d.fondo }));
  v.append(...d.elementos.map(dibujarElemento));
  return v;
}
async function aImagen(d, ancho, tipo = "image/png", calidad) {
  const url = URL.createObjectURL(new Blob([new XMLSerializer().serializeToString(dibujarDocumento(d))], { type: "image/svg+xml" }));
  try {
    const img = new Image();
    img.src = url;
    await img.decode();
    const c = el("canvas", { width: Math.round(ancho), height: Math.round((ancho * d.alto) / d.ancho) }), x = c.getContext("2d");
    if (tipo === "image/jpeg") { x.fillStyle = "#fff"; x.fillRect(0, 0, c.width, c.height); }
    x.drawImage(img, 0, 0, c.width, c.height);
    return c.toDataURL(tipo, calidad);
  } finally { URL.revokeObjectURL(url); }
}

// ------------------------------------------------------------------ plantillas
const T = (x, y, w, texto, tam, mas = {}) => ({ tipo: "texto", x, y, w, h: tam * 1.2, texto, tam, peso: 700, color: "#ffffff", alin: "left", fuente: "Segoe UI", ...mas });
const R = (x, y, w, h, color, mas = {}) => ({ tipo: "rect", x, y, w, h, color, ...mas });
const PLANTILLAS = [
  ["Anuncio", { ancho: 1080, alto: 1080, fondo: "#0f766e", elementos: [{ tipo: "elipse", x: 620, y: -220, w: 760, h: 760, color: "#0b5c56" }, T(90, 120, 700, "NUEVO", 34, { espacio: 8, color: "#5eead4" }), T(90, 420, 900, "Tu idea en una frase grande", 128, { peso: 800, alto_linea: 1 }), T(90, 850, 700, "Una línea que cuente por qué importa.", 40, { peso: 400 }), R(90, 960, 120, 10, "#5eead4", { radio: 5 })] }],
  ["Historia", { ancho: 1080, alto: 1920, fondo: "#1c1f22", elementos: [R(90, 260, 900, 900, "#2dd4bf", { radio: 60 }), { tipo: "carita", x: 340, y: 510, w: 400, h: 400 }, T(90, 1260, 900, "Mirá esto", 150, { peso: 800, color: "#f4f3ef", alin: "center" }), T(140, 1470, 800, "Contá acá la novedad en dos renglones.", 48, { peso: 400, color: "#c9ccce", alin: "center" })] }],
  ["Invitación", { ancho: 1080, alto: 1350, fondo: "#f4f3ef", elementos: [R(60, 60, 960, 1230, "none", { borde: 6, color_borde: "#1c1f22", radio: 40 }), T(140, 210, 800, "Estás invitado", 54, { color: "#1c1f22", alin: "center", peso: 400, fuente: "Georgia", cursiva: true }), T(100, 440, 880, "Mi cumple", 140, { color: "#e4572e", alin: "center", fuente: "Georgia" }), R(440, 680, 200, 8, "#1c1f22"), T(140, 790, 800, "[día y hora]\n[lugar]", 60, { color: "#1c1f22", alin: "center", peso: 600, alto_linea: 1.4 }), T(140, 1130, 800, "Confirmame antes del [fecha]", 34, { color: "#62686d", alin: "center", peso: 400 })] }],
  ["Afiche", { ancho: 1240, alto: 1754, fondo: "#f2b134", elementos: [{ tipo: "elipse", x: 170, y: 520, w: 900, h: 900, color: "#e4572e" }, T(90, 110, 1060, "FERIA DE CIENCIAS", 190, { peso: 900, color: "#1c1f22", fuente: "Arial Black", alto_linea: 0.95 }), { tipo: "estrella", x: 470, y: 820, w: 300, h: 300, color: "#f4f3ef" }, T(90, 1520, 1060, "[fecha] · [lugar]", 60, { color: "#1c1f22" })] }],
  ["Portada", { ancho: 1920, alto: 1080, fondo: "#1c1f22", elementos: [R(0, 0, 40, 1080, "#2dd4bf"), T(160, 360, 1500, "Título del trabajo", 150, { peso: 800, color: "#f4f3ef" }), T(165, 570, 1300, "De qué se trata, en una línea", 52, { peso: 400, color: "#9a9fa3" }), T(165, 900, 1300, "[tu nombre] · [materia]", 36, { peso: 600, color: "#2dd4bf" })] }],
  ["Miniatura", { ancho: 1280, alto: 720, fondo: "#051a18", elementos: [{ tipo: "elipse", x: 760, y: 90, w: 620, h: 620, color: "#0f766e" }, { tipo: "carita", x: 860, y: 200, w: 330, h: 330 }, T(70, 150, 720, "LO PROBÉ Y PASÓ ESTO", 130, { peso: 900, fuente: "Impact", alto_linea: 1.05, espacio: 2 }), R(70, 590, 330, 14, "#5eead4", { radio: 7 })] }],
  ["Logo", { ancho: 800, alto: 800, fondo: "#ffffff", elementos: [{ tipo: "elipse", x: 250, y: 150, w: 300, h: 300, color: "#0f766e" }, { tipo: "triangulo", x: 330, y: 215, w: 140, h: 140, color: "#5eead4", rot: 90 }, T(80, 520, 640, "marca", 130, { color: "#1c1f22", alin: "center", peso: 800, espacio: -4 })] }],
  ["Frase", { ancho: 1080, alto: 1080, fondo: "#f4f3ef", elementos: [T(110, 90, 300, "“", 420, { color: "#2dd4bf", fuente: "Georgia", alto_linea: 0.9 }), T(120, 380, 840, "Escribí acá esa frase que te gusta.", 92, { color: "#1c1f22", fuente: "Georgia", peso: 600, alto_linea: 1.15 }), T(120, 900, 840, "— Quién la dijo", 40, { color: "#62686d", peso: 400 })] }],
];
const conIds = (d) => ({ ...d, elementos: d.elementos.map((e) => ({ rot: 0, op: 1, ...e, id: e.id || idNuevo() })) });
const idNuevo = () => "e" + Math.random().toString(36).slice(2, 9);
const miniDiseno = (d) => el("a", { className: "mini", href: `#/diseno/${d.id}` }, d.miniatura ? el("img", { src: d.miniatura, alt: "" }) : el("span", { className: "mini-vacia" }, icono("diseno", 26)), el("span", { textContent: d.nombre }));

// ------------------------------------------------------------------ inicio de Diseño
Vistas.diseno = {
  montar(raiz, [did, pid]) { return did && did !== "nuevo" ? editorDiseno(raiz, did) : inicioDiseno(raiz, pid || null); },
};

async function guardarDisenoNuevo(datos, nombre, proyecto) {
  const d = conIds(datos), miniatura = await aImagen(d, 320, "image/jpeg", 0.8).catch(() => "");
  const { id } = await post("/api/disenos", { nombre, datos: d, miniatura, proyecto });
  ir(`#/diseno/${id}`);
}
function inicioDiseno(raiz, proyecto) {
  const pedido = el("textarea", { rows: 2, placeholder: "Un afiche para la feria de ciencias, alegre, con mucho amarillo…", "aria-label": "Qué querés diseñar" });
  const tamano = el("select", { "aria-label": "Tamaño" }, TAMANOS.map(([n, a, b], i) => el("option", { value: i, textContent: `${n} (${a} × ${b})` })));
  const crear = el("button", { className: "btn primario", textContent: "Diseñar" });
  const forma = el("form", { className: "redactor diseno-pedir" }, pedido, el("div", { className: "redactor-pie" }, tamano, el("span", { className: "espacio" }),
    boton("En blanco", () => { const [n, a, b] = TAMANOS[tamano.value]; intentar(() => guardarDisenoNuevo({ ancho: a, alto: b, fondo: "#ffffff", elementos: [] }, n, proyecto)); }), crear));
  pedido.onkeydown = (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); forma.requestSubmit(); } };
  forma.onsubmit = (e) => {
    e.preventDefault();
    const texto = pedido.value.trim(), [, ancho, alto] = TAMANOS[tamano.value];
    if (!texto) return pedido.focus();
    crear.disabled = true; crear.textContent = "Diseñando…";
    intentar(async () => { const { datos } = await post("/api/disenos/pedir", { pedido: texto, datos: { ancho, alto, fondo: "#ffffff", elementos: [] } }); await guardarDisenoNuevo(datos, texto[0].toUpperCase() + texto.slice(1, 60), proyecto); })
      .finally(() => { crear.disabled = false; crear.textContent = "Diseñar"; });
  };
  const mios = el("div", { className: "minis" });
  raiz.append(cabecera("Diseño", "Pedilo con palabras o empezá de una plantilla. Después movés y cambiás todo a mano."), forma,
    app.config && !app.ia.lista ? tarjetaSinIA() : "",
    el("h2", { textContent: "Plantillas" }), el("div", { className: "minis" }, PLANTILLAS.map(([n, d]) => {
      const v = dibujarDocumento(conIds(structuredClone(d))); v.removeAttribute("width"); v.removeAttribute("height"); v.setAttribute("preserveAspectRatio", "xMidYMid meet");
      return el("button", { type: "button", className: "mini", onclick: () => intentar(() => guardarDisenoNuevo(structuredClone(d), n, proyecto)) }, el("span", { className: "mini-vacia" }, v), el("span", { textContent: n }));
    })), el("h2", { textContent: "Tus diseños" }), mios);
  intentar(async () => {
    const { disenos } = await api("/api/disenos");
    if (disenos.length) mios.append(...disenos.map(miniDiseno)); else mios.replaceWith(el("p", { className: "tenue", textContent: "Lo que hagas se guarda solo y aparece acá." }));
  });
  return {};
}

// ------------------------------------------------------------------ editor
function editorDiseno(raiz, did) {
  raiz.classList.add("vista-diseno");
  let doc = null, meta = { nombre: "Diseño", proyecto_id: null }, sel = new Set(), zoom = 1, escala = 0, historia = [], futuro = [], porGuardar = null, copiado = [], editando = null;
  const lienzo = el("div", { className: "lienzo" }), marcoLienzo = el("div", { className: "lienzo-marco" }, lienzo);
  const props = el("aside", { className: "propiedades", "aria-label": "Propiedades" });
  const nombre = el("input", { className: "nombre-diseno", "aria-label": "Nombre del diseño" });
  const estado = el("small", { className: "tenue", role: "status" });
  const fotos = el("input", { type: "file", accept: "image/*", hidden: true });
  const uno = () => (sel.size === 1 ? doc.elementos.find((e) => sel.has(e.id)) : null);
  const elegidos = () => doc.elementos.filter((e) => sel.has(e.id));
  const foto = () => ({ ...doc, elementos: doc.elementos.map((e) => ({ ...e })) });

  // --- guardar, deshacer
  const recordar = () => { historia.push(foto()); if (historia.length > 80) historia.shift(); futuro = []; };
  const cambio = () => { pintar(); guardarLuego(); };
  const guardarLuego = () => { estado.textContent = "Guardando…"; clearTimeout(porGuardar); porGuardar = setTimeout(guardar, 900); };
  async function guardar() {
    clearTimeout(porGuardar); porGuardar = null;
    try {
      await post("/api/disenos", { id: did, nombre: nombre.value.trim() || "Diseño", datos: doc, proyecto: meta.proyecto_id, miniatura: await aImagen(doc, 320, "image/jpeg", 0.8).catch(() => "") });
      estado.textContent = "Guardado";
    } catch (e) { estado.textContent = "Sin guardar"; aviso(e.message, "error"); }
  }
  const viajar = (de, a) => { if (!de.length) return; a.push(foto()); doc = de.pop(); sel = new Set([...sel].filter((i) => doc.elementos.some((e) => e.id === i))); cambio(); };

  // --- pintar
  function pintar(sinPaneles) {
    const v = dibujarDocumento(doc);
    v.setAttribute("width", doc.ancho * zoom); v.setAttribute("height", doc.alto * zoom);
    v.classList.add("lienzo-svg");
    if (doc.fondo === "none") v.classList.add("transparente");
    const k = 1 / zoom, ui = s("g", { class: "ui" });
    for (const e of elegidos()) {
      const g = s("g", { transform: `rotate(${e.rot || 0} ${e.x + e.w / 2} ${e.y + e.h / 2})` }, s("rect", { x: e.x, y: e.y, width: e.w, height: e.h, class: "marca-sel", "stroke-width": 1.5 * k }));
      if (sel.size === 1 && !e.fijo) {
        const puntos = e.tipo === "linea" ? [[0, 0.5], [1, 0.5]] : e.tipo === "texto" ? [[0, 0], [1, 0], [0, 1], [1, 1], [0, 0.5], [1, 0.5]] : [[0, 0], [0.5, 0], [1, 0], [0, 0.5], [1, 0.5], [0, 1], [0.5, 1], [1, 1]];
        const arriba = e.y - 26 * k;
        g.append(s("line", { x1: e.x + e.w / 2, y1: e.y, x2: e.x + e.w / 2, y2: arriba, class: "marca-sel", "stroke-width": 1.5 * k }), s("circle", { cx: e.x + e.w / 2, cy: arriba, r: 6 * k, class: "tirador girar", "stroke-width": 1.5 * k, "data-girar": 1 }),
          ...puntos.map(([a, b]) => s("rect", { x: e.x + a * e.w - 5 * k, y: e.y + b * e.h - 5 * k, width: 10 * k, height: 10 * k, rx: 2.5 * k, class: "tirador", "stroke-width": 1.5 * k, "data-ax": a, "data-ay": b })));
      }
      ui.append(g);
    }
    for (const g of guias) ui.append(g.x != null ? s("line", { x1: g.x, x2: g.x, y1: 0, y2: doc.alto, class: "guia", "stroke-width": k }) : s("line", { y1: g.y, y2: g.y, x1: 0, x2: doc.ancho, class: "guia", "stroke-width": k }));
    v.append(ui);
    const viejo = $(".lienzo-svg", lienzo);   // el cuadro de texto no se toca: perdería el cursor
    viejo ? viejo.replaceWith(v) : lienzo.prepend(v);
    if (editando) ponerCuadro();
    if (!sinPaneles) pintarProps();
    bAtras.disabled = !historia.length; bAdelante.disabled = !futuro.length;
  }
  function encuadrar() {
    if (!doc) return;
    zoom = escala || Math.min((marcoLienzo.clientWidth - 72) / doc.ancho, (marcoLienzo.clientHeight - 72) / doc.alto, 2);
    zoom = Math.max(0.04, zoom);
    bZoom.textContent = `${Math.round(zoom * 100)}%`;
    pintar(true);
  }
  const miraTamano = new ResizeObserver(() => { if (!escala) encuadrar(); });

  // --- mover, agrandar, girar
  let guias = [];
  const punto = (ev) => { const c = $("svg", lienzo).getBoundingClientRect(); return { x: (ev.clientX - c.left) / zoom, y: (ev.clientY - c.top) / zoom }; };
  function imanes() {
    const xs = [0, doc.ancho / 2, doc.ancho], ys = [0, doc.alto / 2, doc.alto];
    for (const e of doc.elementos) if (!sel.has(e.id) && !e.rot) { xs.push(e.x, e.x + e.w / 2, e.x + e.w); ys.push(e.y, e.y + e.h / 2, e.y + e.h); }
    return { xs, ys };
  }
  function arrastrar(ev, alMover, alSoltar) {
    let movio = false;
    const m = (e) => { if (!movio && Math.hypot(e.clientX - ev.clientX, e.clientY - ev.clientY) < 3) return; if (!movio) { movio = true; recordar(); } alMover(e); };
    const f = () => { removeEventListener("pointermove", m); removeEventListener("pointerup", f); guias = []; if (movio) cambio(); else alSoltar?.(); };
    addEventListener("pointermove", m); addEventListener("pointerup", f);
  }
  lienzo.addEventListener("pointerdown", (ev) => {
    if (ev.button || editando) return;
    marcoLienzo.focus({ preventScroll: true });
    const p0 = punto(ev), tirador = ev.target.closest(".tirador");
    if (tirador) return tirador.dataset.girar ? girar(ev) : agrandar(ev, +tirador.dataset.ax, +tirador.dataset.ay);
    const id = ev.target.closest("[data-id]")?.dataset.id, e = doc.elementos.find((x) => x.id === id);
    if (!e || e.fijo && !sel.has(id)) { if (!ev.shiftKey) sel.clear(); return pintar(); }
    if (ev.shiftKey) { sel.has(id) ? sel.delete(id) : sel.add(id); return pintar(); }
    if (!sel.has(id)) { sel = new Set([id]); pintar(); }
    if (e.fijo) return;
    const inicio = elegidos().filter((x) => !x.fijo).map((x) => ({ e: x, x: x.x, y: x.y }));
    const caja = { x: Math.min(...inicio.map((i) => i.x)), y: Math.min(...inicio.map((i) => i.y)), x2: Math.max(...inicio.map((i) => i.x + i.e.w)), y2: Math.max(...inicio.map((i) => i.y + i.e.h)) };
    const im = imanes();
    arrastrar(ev, (m) => {
      const p = punto(m);
      let dx = p.x - p0.x, dy = p.y - p0.y;
      if (m.shiftKey) { if (Math.abs(dx) > Math.abs(dy)) dy = 0; else dx = 0; }
      guias = [];
      if (!m.altKey) {
        const pegar = (lista, puntos) => { let mejor = null; for (const g of lista) for (const q of puntos) if (Math.abs(g - q) < 6 / zoom && (!mejor || Math.abs(g - q) < Math.abs(mejor.d))) mejor = { d: g - q, g }; return mejor; };
        const a = pegar(im.xs, [caja.x + dx, (caja.x + caja.x2) / 2 + dx, caja.x2 + dx]), b = pegar(im.ys, [caja.y + dy, (caja.y + caja.y2) / 2 + dy, caja.y2 + dy]);
        if (a) { dx += a.d; guias.push({ x: a.g }); }
        if (b) { dy += b.d; guias.push({ y: b.g }); }
      }
      for (const i of inicio) { i.e.x = Math.round(i.x + dx); i.e.y = Math.round(i.y + dy); }
      pintar(true);
    });
  });
  function agrandar(ev, ax, ay) {
    const e = uno(), o = { ...e }, a = ((e.rot || 0) * Math.PI) / 180, cos = Math.cos(a), sen = Math.sin(a);
    const cx = o.x + o.w / 2, cy = o.y + o.h / 2, fx = (0.5 - ax) * o.w, fy = (0.5 - ay) * o.h;          // la esquina de enfrente queda quieta
    const quieto = { x: cx + fx * cos - fy * sen, y: cy + fx * sen + fy * cos }, esquina = ax !== 0.5 && ay !== 0.5;
    arrastrar(ev, (m) => {
      const p = punto(m), vx = p.x - quieto.x, vy = p.y - quieto.y;
      let w = ax === 0.5 ? o.w : Math.max(4, (vx * cos + vy * sen) * (ax ? 1 : -1)), h = ay === 0.5 ? o.h : Math.max(4, (-vx * sen + vy * cos) * (ay ? 1 : -1));
      if (esquina && (m.shiftKey || ["texto", "imagen", "carita"].includes(o.tipo))) { const k = Math.max(w / o.w, h / o.h); w = o.w * k; h = o.h * k; if (o.tipo === "texto") e.tam = Math.max(6, Math.round(o.tam * k * 10) / 10); }
      e.w = Math.round(w); e.h = o.tipo === "linea" ? o.h : Math.round(h);
      if (o.tipo === "texto") e.h = renglones(e).length * altoLinea(e);
      const lx = ax === 0.5 ? 0 : (ax ? 1 : -1) * (e.w / 2), ly = ay === 0.5 ? (o.tipo === "texto" ? (e.h - o.h) / 2 : 0) : (ay ? 1 : -1) * (e.h / 2);
      e.x = Math.round(quieto.x + lx * cos - ly * sen - e.w / 2); e.y = Math.round(quieto.y + lx * sen + ly * cos - e.h / 2);
      pintar(true);
    });
  }
  function girar(ev) {
    const e = uno(), cx = e.x + e.w / 2, cy = e.y + e.h / 2;
    arrastrar(ev, (m) => {
      const p = punto(m);
      let r = (Math.atan2(p.y - cy, p.x - cx) * 180) / Math.PI + 90;
      const recto = Math.round(r / 45) * 45;
      r = m.shiftKey ? Math.round(r / 15) * 15 : Math.abs(r - recto) < 4 ? recto : Math.round(r);
      e.rot = ((r + 540) % 360) - 180;
      pintar(true);
    });
  }

  // --- escribir sobre el lienzo
  lienzo.addEventListener("dblclick", (ev) => { const e = doc.elementos.find((x) => x.id === ev.target.closest("[data-id]")?.dataset.id); if (e?.tipo === "texto" && !e.fijo) escribir(e); });
  let cuadro = null;
  function escribir(e) {
    recordar();
    sel = new Set([e.id]); editando = e;
    cuadro = el("textarea", { className: "cuadro-texto", value: e.texto, spellcheck: false });
    cuadro.oninput = () => { e.texto = cuadro.value; pintar(true); };
    const fin = () => { if (!editando) return; editando = null; cuadro.remove(); cuadro = null; if (!e.texto.trim()) { doc.elementos = doc.elementos.filter((x) => x !== e); sel.clear(); } cambio(); };
    cuadro.onblur = fin;
    cuadro.onkeydown = (ev) => { ev.stopPropagation(); if (ev.key === "Escape") cuadro.blur(); };
    pintar(); cuadro.focus(); cuadro.select();
  }
  function ponerCuadro() {
    const e = editando;
    Object.assign(cuadro.style, { left: `${e.x * zoom}px`, top: `${e.y * zoom}px`, width: `${e.w * zoom + 4}px`, height: `${e.h * zoom + 4}px`, font: `${e.cursiva ? "italic " : ""}${e.peso || 600} ${e.tam * zoom}px/${e.alto_linea || 1.15} "${e.fuente || "Segoe UI"}"`, letterSpacing: `${(e.espacio || 0) * zoom}px`, color: e.color, textAlign: e.alin || "left", transform: `rotate(${e.rot || 0}deg)` });
    if (!cuadro.isConnected) lienzo.append(cuadro);
    const g = $(`[data-id="${e.id}"] text`, lienzo);
    if (g) g.style.visibility = "hidden";
  }

  // --- acciones
  function agregar(e) {
    recordar();
    const m = Math.min(doc.ancho, doc.alto), base = { id: idNuevo(), rot: 0, op: 1, color: "#0f766e", w: Math.round(m * 0.35), h: Math.round(m * 0.35), ...e };
    base.x ??= Math.round((doc.ancho - base.w) / 2); base.y ??= Math.round((doc.alto - base.h) / 2);
    doc.elementos.push(base); sel = new Set([base.id]); cambio();
    return base;
  }
  const m = () => Math.min(doc.ancho, doc.alto);
  const SUMAR = [
    ["texto", "Texto", () => { const e = agregar({ tipo: "texto", texto: "Tu texto", tam: Math.round(m() * 0.09), peso: 700, fuente: "Segoe UI", alin: "center", w: Math.round(doc.ancho * 0.7), h: 60, color: clarito(doc.fondo) ? "#1c1f22" : "#ffffff" }); escribir(e); }],
    ["rect", "Rectángulo", () => agregar({ tipo: "rect", radio: Math.round(m() * 0.03) })], ["elipse", "Círculo", () => agregar({ tipo: "elipse" })], ["triangulo", "Triángulo", () => agregar({ tipo: "triangulo" })],
    ["estrella", "Estrella", () => agregar({ tipo: "estrella", color: "#f2b134" })], ["linea", "Línea", () => agregar({ tipo: "linea", w: Math.round(doc.ancho * 0.4), h: Math.max(4, Math.round(m() * 0.008)) })],
    ["imagen", "Foto", () => fotos.click()], ["robot", "Carita de Timai", () => agregar({ tipo: "carita" })],
  ];
  fotos.onchange = () => { const f = fotos.files[0]; fotos.value = ""; if (f) sumarFoto(f); };
  const sumarFoto = (f) => intentar(async () => {
    const src = await achicarImagen(f, 1600, /png|webp|gif/.test(f.type) ? "image/png" : "image/jpeg"), img = new Image();
    img.src = src; await img.decode();
    const k = Math.min((doc.ancho * 0.6) / img.width, (doc.alto * 0.6) / img.height);
    agregar({ tipo: "imagen", src, w: Math.round(img.width * k), h: Math.round(img.height * k), radio: 0 });
  });
  const borrar = () => { if (!sel.size) return; recordar(); doc.elementos = doc.elementos.filter((e) => !sel.has(e.id)); sel.clear(); cambio(); };
  const pegar = (lista, corrido = 24) => { if (!lista.length) return; recordar(); const n = lista.map((e) => ({ ...e, id: idNuevo(), x: e.x + corrido, y: e.y + corrido, fijo: undefined })); doc.elementos.push(...n); sel = new Set(n.map((e) => e.id)); cambio(); };
  const capa = (donde) => { recordar(); const L = doc.elementos, van = L.filter((e) => sel.has(e.id)); if (donde === "frente") doc.elementos = [...L.filter((e) => !sel.has(e.id)), ...van]; else if (donde === "fondo") doc.elementos = [...van, ...L.filter((e) => !sel.has(e.id))]; else { const i = L.indexOf(van[0]), j = i + donde; if (j >= 0 && j < L.length) [L[i], L[j]] = [L[j], L[i]]; } cambio(); };
  const alinear = (f) => { recordar(); elegidos().forEach(f); cambio(); };
  const clarito = (c) => { if (c === "none") return true; const n = parseInt(c.slice(1), 16); return ((n >> 16) * 299 + ((n >> 8) & 255) * 587 + (n & 255) * 114) / 1000 > 140; };

  // --- panel de propiedades
  function campoColor(titulo, valor, poner, vacio) {
    const real = /^#/.test(valor || "") ? valor : "#ffffff";
    const c = el("input", { type: "color", value: real, "aria-label": titulo });
    let empezo = false;
    c.oninput = () => { if (!empezo) { recordar(); empezo = true; } poner(c.value); pintar(true); };
    c.onchange = () => { empezo = false; cambio(); };
    return el("div", { className: "prop" }, el("span", { textContent: titulo }), el("div", { className: "colores" }, c, vacio ? el("button", { type: "button", className: "color nada", title: "Sin color", "aria-label": "Sin color", onclick: () => { recordar(); poner("none"); cambio(); } }) : null,
      COLORES.map((x) => el("button", { type: "button", className: "color", title: x, "aria-label": `Color ${x}`, "aria-pressed": String(x === valor), style: { background: x }, onclick: () => { recordar(); poner(x); cambio(); } }))));
  }
  function campoNumero(titulo, valor, poner, { min = 0, max = 2000, paso = 1, barra = false } = {}) {
    const c = el("input", { type: barra ? "range" : "number", min, max, step: paso, value: Math.round(valor * 100) / 100, "aria-label": titulo });
    let empezo = false;
    c.oninput = () => { const v = parseFloat(c.value); if (Number.isNaN(v)) return; if (!empezo) { recordar(); empezo = true; } poner(Math.min(max, Math.max(min, v))); pintar(true); };
    c.onchange = () => { empezo = false; cambio(); };
    return el("label", { className: "prop" + (barra ? "" : " corto") }, el("span", { textContent: titulo }), c);
  }
  const grupo = (...b) => el("div", { className: "botonera" }, b);
  function pintarProps() {
    if (props.contains(document.activeElement) && /^(number|range|color)$/.test(document.activeElement.type)) { const v = document.activeElement; if (v.type !== "range") return pintarCapas(); }
    const e = uno(), varios = elegidos(), P = [];
    const pon = (k) => (v) => { for (const x of elegidos()) x[k] = v; };
    if (!varios.length) {
      P.push(el("h2", { textContent: "Lienzo" }), campoColor("Fondo", doc.fondo, (v) => (doc.fondo = v), true), el("div", { className: "prop-fila" }, campoNumero("Ancho", doc.ancho, (v) => { doc.ancho = Math.round(v); }, { min: 16, max: 6000 }), campoNumero("Alto", doc.alto, (v) => { doc.alto = Math.round(v); }, { min: 16, max: 6000 })));
    } else {
      P.push(el("h2", { textContent: e ? NOMBRES[e.tipo] : `${varios.length} elementos` }),
        grupo(botonIcono("copiar", "Duplicar (Ctrl+D)", () => pegar(varios)), botonIcono("arriba", "Traer adelante", () => capa("frente")), botonIcono("abajo", "Mandar atrás", () => capa("fondo")),
          botonIcono("candado", varios[0].fijo ? "Soltar" : "Fijar en su lugar", () => { recordar(); const f = !varios[0].fijo; varios.forEach((x) => { if (f) x.fijo = true; else delete x.fijo; }); cambio(); }, "btn-icono" + (varios[0].fijo ? " activo" : "")), botonIcono("tacho", "Borrar (Supr)", borrar)));
      if (e?.tipo === "texto") {
        const t = el("textarea", { rows: 3, value: e.texto, "aria-label": "Texto" });
        t.onfocus = recordar; t.oninput = () => { e.texto = t.value; pintar(true); guardarLuego(); };
        const f = el("select", { "aria-label": "Letra", onchange: () => { recordar(); e.fuente = f.value; cambio(); } }, FUENTES.map((x) => el("option", { value: x, textContent: x, selected: x === e.fuente, style: { fontFamily: x } })));
        const boton3 = (texto, activo, hacer, titulo) => el("button", { type: "button", className: "btn chico", textContent: texto, title: titulo, "aria-pressed": String(activo), onclick: () => { recordar(); hacer(); cambio(); } });
        P.push(t, el("label", { className: "prop" }, el("span", { textContent: "Letra" }), f), el("div", { className: "prop-fila" }, campoNumero("Tamaño", e.tam, pon("tam"), { min: 6, max: 1200 }), campoNumero("Renglones", e.alto_linea || 1.15, pon("alto_linea"), { min: 0.7, max: 3, paso: 0.05 }), campoNumero("Espacio", e.espacio || 0, pon("espacio"), { min: -20, max: 100 })),
          grupo(boton3("Negrita", e.peso >= 700, () => (e.peso = e.peso >= 700 ? 400 : 800)), boton3("Cursiva", e.cursiva, () => (e.cursiva = !e.cursiva))),
          grupo(...[["left", "Izquierda"], ["center", "Centro"], ["right", "Derecha"]].map(([v, n]) => boton3(n, (e.alin || "left") === v, () => (e.alin = v)))));
      }
      if (e && !["imagen", "carita"].includes(e.tipo)) P.push(campoColor("Color", e.color, pon("color"), ["rect", "elipse", "triangulo", "estrella"].includes(e.tipo)));
      if (e && ["rect", "elipse", "triangulo", "estrella", "texto"].includes(e.tipo)) { P.push(campoNumero("Borde", e.borde || 0, (v) => { e.borde = v; e.color_borde ||= "#1c1f22"; }, { max: Math.round(m() * 0.05), barra: true })); if (e.borde) P.push(campoColor("Color del borde", e.color_borde, pon("color_borde"))); }
      if (e && ["rect", "imagen"].includes(e.tipo)) P.push(campoNumero("Puntas redondeadas", e.radio || 0, pon("radio"), { max: Math.round(Math.min(e.w, e.h) / 2), barra: true }));
      P.push(campoNumero("Transparencia", 1 - (varios[0].op ?? 1), (v) => varios.forEach((x) => (x.op = Math.round((1 - v) * 100) / 100)), { max: 0.95, paso: 0.05, barra: true }));
      if (e) P.push(el("div", { className: "prop-fila" }, campoNumero("X", e.x, pon("x"), { min: -4000, max: 8000 }), campoNumero("Y", e.y, pon("y"), { min: -4000, max: 8000 }), campoNumero("Giro", e.rot || 0, pon("rot"), { min: -360, max: 360 })));
      P.push(el("div", { className: "prop" }, el("span", { textContent: "Alinear en el lienzo" }), grupo(
        ...[["Izq.", (x) => (x.x = 0)], ["Centro", (x) => (x.x = Math.round((doc.ancho - x.w) / 2))], ["Der.", (x) => (x.x = doc.ancho - x.w)], ["Arriba", (x) => (x.y = 0)], ["Medio", (x) => (x.y = Math.round((doc.alto - x.h) / 2))], ["Abajo", (x) => (x.y = Math.round(doc.alto - x.h))]].map(([t, f]) => el("button", { type: "button", className: "btn chico", textContent: t, onclick: () => alinear(f) })))));
    }
    const capas = el("ul", { className: "capas" });
    props.replaceChildren(...P, el("h2", { textContent: "Capas" }), capas);
    pintarCapas();
  }
  function pintarCapas() {
    $(".capas", props)?.replaceChildren(...[...doc.elementos].reverse().map((e) => el("li", { className: sel.has(e.id) ? "actual" : "" },
      el("button", { type: "button", onclick: (ev) => { if (ev.shiftKey || ev.ctrlKey) sel.has(e.id) ? sel.delete(e.id) : sel.add(e.id); else sel = new Set([e.id]); pintar(); } }, el("i", { style: { background: ["imagen", "carita"].includes(e.tipo) ? "var(--borde)" : e.color } }), el("span", { textContent: e.tipo === "texto" ? e.texto.split("\n")[0] || "Texto" : NOMBRES[e.tipo] })), e.fijo ? icono("candado", 13) : null,
      sel.has(e.id) && sel.size === 1 ? [botonIcono("arriba", "Subir una capa", () => capa(1)), botonIcono("abajo", "Bajar una capa", () => capa(-1))] : null)));
  }

  // --- barra de arriba y pedido a Timai
  const bAtras = botonIcono("deshacer", "Deshacer (Ctrl+Z)", () => viajar(historia, futuro)), bAdelante = botonIcono("rehacer2", "Rehacer (Ctrl+Y)", () => viajar(futuro, historia));
  const bZoom = el("button", { type: "button", className: "btn chico", title: "Tamaño en pantalla" });
  bZoom.onclick = () => menu(bZoom, [["Entero", 0], ["50%", 0.5], ["100%", 1], ["200%", 2]].map(([t, z]) => ({ ico: "lupa", texto: t, hacer: () => { escala = z; encuadrar(); } })));
  const bajarComo = boton("Descargar", () => menu(bajarComo, [
    { ico: "imagen", texto: "Imagen PNG", hacer: () => exportar(1) }, { ico: "imagen", texto: "Imagen PNG, el doble de grande", hacer: () => exportar(2) },
    { ico: "diseno", texto: "SVG (para imprimir o editar)", hacer: () => descargar(`${archivo()}.svg`, new XMLSerializer().serializeToString(dibujarDocumento(doc)), "image/svg+xml") },
    { ico: "copiar", texto: "Copiar como imagen", hacer: () => intentar(async () => { const b = await (await fetch(await aImagen(doc, doc.ancho))).blob(); await navigator.clipboard.write([new ClipboardItem({ "image/png": b })]); aviso("Copiada. Pegala donde quieras con Ctrl+V.", "ok"); }) },
  ]), { ico: "bajar", clase: "btn primario" });
  const archivo = () => (nombre.value.trim() || "diseño").replace(/[\\/:*?"<>|]/g, "");
  const exportar = (k) => intentar(async () => descargar(`${archivo()}.png`, await (await fetch(await aImagen(doc, doc.ancho * k))).blob()));
  const mas = botonIcono("puntos", "Más opciones", () => menu(mas, [
    { ico: "copiar", texto: "Hacer una copia", hacer: () => intentar(async () => { await guardar(); await guardarDisenoNuevo(foto(), `${nombre.value} (copia)`, meta.proyecto_id); }) },
    { ico: "tacho", texto: "Borrar el diseño", peligro: true, hacer: async () => { if (await confirmar("¿Borrar este diseño?", "No se puede recuperar.", "Borrar", true)) intentar(async () => { clearTimeout(porGuardar); porGuardar = null; borrado = true; await post(`/api/disenos/${did}/borrar`); ir("#/diseno"); }); } }]));
  let borrado = false;
  nombre.onchange = guardarLuego;
  const pedir = el("input", { placeholder: "Pedile un cambio a Timai: «más oscuro», «agregá la fecha»…", "aria-label": "Pedile un cambio a Timai" }), bPedir = el("button", { className: "btn primario", textContent: "Cambiar" });
  const forma = el("form", { className: "pedir-diseno" }, icono("chispa", 18), pedir, bPedir);
  forma.onsubmit = (ev) => {
    ev.preventDefault();
    const pedido = pedir.value.trim();
    if (!pedido) return;
    if (!app.ia.lista) return aviso("Para pedirle cambios a Timai conectá una IA en Ajustes.", "alerta");
    pedir.disabled = bPedir.disabled = true; bPedir.textContent = "Pensando…"; marcoLienzo.classList.add("pensando-diseno");
    intentar(async () => { const { datos } = await post("/api/disenos/pedir", { pedido, datos: doc }); recordar(); doc = conIds(datos); sel.clear(); pedir.value = ""; escala = 0; encuadrar(); cambio(); })
      .finally(() => { pedir.disabled = bPedir.disabled = false; bPedir.textContent = "Cambiar"; marcoLienzo.classList.remove("pensando-diseno"); });
  };
  marcoLienzo.tabIndex = 0;
  marcoLienzo.addEventListener("pointerdown", (ev) => { if (ev.target === marcoLienzo && sel.size && !editando) { sel.clear(); pintar(); } });
  marcoLienzo.addEventListener("wheel", (ev) => { if (!ev.ctrlKey) return; ev.preventDefault(); escala = Math.min(4, Math.max(0.05, zoom * (ev.deltaY < 0 ? 1.1 : 0.9))); encuadrar(); }, { passive: false });
  marcoLienzo.addEventListener("dragover", (ev) => ev.preventDefault());
  marcoLienzo.addEventListener("drop", (ev) => { ev.preventDefault(); [...ev.dataTransfer.files].filter((f) => f.type.startsWith("image/")).forEach(sumarFoto); });
  raiz.append(el("header", { className: "vista-cab" }, el("a", { className: "btn-icono", href: "#/diseno", title: "Volver a Diseño", "aria-label": "Volver a Diseño" }, icono("volver")), nombre, estado, el("span", { className: "espacio" }), bAtras, bAdelante, bZoom, mas, bajarComo),
    el("div", { className: "mesa-diseno" }, el("nav", { className: "sumar", "aria-label": "Agregar" }, SUMAR.map(([i, t, f]) => el("button", { type: "button", title: `Agregar ${t.toLowerCase()}`, onclick: f }, icono(i, 20), el("span", { textContent: t.split(" ")[0] }))), fotos), el("div", { className: "centro-diseno" }, marcoLienzo, forma), props));

  const pegarFoto = (ev) => { if (/INPUT|TEXTAREA/.test(document.activeElement.tagName)) return; const f = [...ev.clipboardData.files].find((x) => x.type.startsWith("image/")); if (f) { ev.preventDefault(); sumarFoto(f); } else if (copiado.length) pegar(copiado); };
  document.addEventListener("paste", pegarFoto);
  intentar(async () => {
    const d = await api(`/api/disenos/${encodeURIComponent(did)}`).catch((e) => { ir("#/diseno"); throw e; });
    meta = d; doc = conIds(d.datos); nombre.value = d.nombre;
    miraTamano.observe(marcoLienzo); encuadrar(); pintarProps(); marcoLienzo.focus();
  });
  return {
    tecla(ev) {
      if (!doc || /INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName) || document.querySelector("dialog[open]")) return;
      const k = ev.key.toLowerCase(), c = ev.ctrlKey || ev.metaKey, paso = ev.shiftKey ? 10 : 1, F = { arrowleft: [-paso, 0], arrowright: [paso, 0], arrowup: [0, -paso], arrowdown: [0, paso] }[k];
      if (c && k === "z") ev.shiftKey ? viajar(futuro, historia) : viajar(historia, futuro);
      else if (c && k === "y") viajar(futuro, historia);
      else if (c && k === "d") pegar(elegidos());
      else if (c && k === "c") { copiado = elegidos().map((e) => ({ ...e })); if (!copiado.length) return; navigator.clipboard.writeText(" ").catch(() => {}); }
      else if (c && k === "a") { sel = new Set(doc.elementos.filter((e) => !e.fijo).map((e) => e.id)); pintar(); }
      else if (k === "delete" || k === "backspace") borrar();
      else if (k === "escape") { sel.clear(); pintar(); }
      else if (k === "enter" && uno()?.tipo === "texto") escribir(uno());
      else if (F && sel.size) { recordar(); elegidos().filter((e) => !e.fijo).forEach((e) => { e.x += F[0]; e.y += F[1]; }); cambio(); }
      else return;
      ev.preventDefault();
      return true;
    },
    salir() { miraTamano.disconnect(); document.removeEventListener("paste", pegarFoto); if (porGuardar && !borrado) guardar(); },
    prueba: { get doc() { return doc; }, get sel() { return sel; }, get zoom() { return zoom; } },
  };
}
