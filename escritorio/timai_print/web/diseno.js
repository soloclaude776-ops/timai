"use strict";
// Diseño: un editor visual (SVG) con plantillas, capas y «Diseñá con Timai». El documento es el mismo de diseno.py.

const NS = "http://www.w3.org/2000/svg";
const s = (tag, atributos = {}, ...hijos) => {
  const n = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(atributos)) if (v != null && v !== false) n.setAttribute(k, v);
  n.append(...hijos.filter((h) => h != null));
  return n;
};
const FUENTES = ["Segoe UI", "Georgia", "Impact", "Arial Black", "Bahnschrift", "Trebuchet MS", "Palatino Linotype", "Constantia", "Candara", "Verdana", "Segoe Print", "Ink Free", "Consolas", "Comic Sans MS", "Segoe UI Emoji"];
const COLORES = ["#0f766e", "#5eead4", "#051a18", "#1c1f22", "#f4f3ef", "#ffffff", "#000000", "#e4572e", "#f2b134", "#3a6ea5", "#7a5195", "#8a8f94"];
const NOMBRES = { texto: "Texto", rect: "Rectángulo", elipse: "Círculo", linea: "Línea", triangulo: "Triángulo", estrella: "Estrella", imagen: "Foto", carita: "Carita de Timai", forma: "Forma" };
// Figuras: cada una da su trazo para un ancho y un alto.
const circulito = (x, y, r) => `M${x - r} ${y}a${r} ${r} 0 1 0 ${2 * r} 0a${r} ${r} 0 1 0 ${-2 * r} 0Z`;
const estirar = (trazo) => (w, h) => { let x = true; return trazo.replace(/-?\d+(\.\d+)?/g, (n) => { const v = (n * (x ? w : h)) / 100; x = !x; return Math.round(v * 100) / 100; }); };
const poligono = (n, giro = 0) => (w, h) => "M" + Array.from({ length: n }, (_, i) => { const a = giro + (i * 2 * Math.PI) / n; return `${w / 2 + (Math.cos(a) * w) / 2} ${h / 2 + (Math.sin(a) * h) / 2}`; }).join("L") + "Z";
const FIGURAS = {
  arco: ["Arco", (w, h) => { const r = Math.min(w / 2, h); return `M0 ${h}V${r}A${w / 2} ${r} 0 0 1 ${w} ${r}V${h}Z`; }], medio: ["Medio círculo", (w, h) => `M0 ${h}A${w / 2} ${h} 0 0 1 ${w} ${h}Z`], cuarto: ["Cuarto de círculo", (w, h) => `M0 0H${w}A${w} ${h} 0 0 1 0 ${h}Z`], hoja: ["Hoja", (w, h) => `M0 0H${w / 2}A${w / 2} ${h / 2} 0 0 1 ${w} ${h / 2}V${h}H${w / 2}A${w / 2} ${h / 2} 0 0 1 0 ${h / 2}Z`],
  rombo: ["Rombo", poligono(4)], hexagono: ["Hexágono", poligono(6, Math.PI / 6)], flor: ["Flor", (w, h) => { const n = 10, p = (i, k) => { const a = (i * Math.PI) / n; return `${w / 2 + (Math.cos(a) * w * k) / 2} ${h / 2 + (Math.sin(a) * h * k) / 2}`; }; let d = `M${p(0, 0.9)}`; for (let i = 0; i < n; i++) d += `Q${p(2 * i + 1, 1.12)} ${p(2 * i + 2, 0.9)}`; return d + "Z"; }],
  estrella4: ["Destello", estirar("M50 0C54 34 66 46 100 50C66 54 54 66 50 100C46 66 34 54 0 50C34 46 46 34 50 0Z")], corazon: ["Corazón", estirar("M50 96C12 66 0 46 0 27C0 11 12 2 26 2C37 2 46 8 50 18C54 8 63 2 74 2C88 2 100 11 100 27C100 46 88 66 50 96Z")], mancha: ["Mancha", estirar("M48 2C66 0 86 10 94 30C102 50 98 72 82 86C66 100 38 101 20 88C4 76 -2 52 4 34C10 16 30 4 48 2Z")], gota: ["Gota", estirar("M50 0C62 22 88 40 88 64C88 84 71 100 50 100C29 100 12 84 12 64C12 40 38 22 50 0Z")], rayo: ["Rayo", estirar("M62 0L14 56L46 56L34 100L86 40L54 40L62 0Z")], escudo: ["Escudo", estirar("M50 0C66 10 82 14 96 14C98 56 84 84 50 100C16 84 2 56 4 14C18 14 34 10 50 0Z")], nube: ["Nube", estirar("M24 90C8 90 0 78 0 66C0 54 8 45 20 43C22 22 36 10 54 10C70 10 82 21 85 37C95 40 100 51 100 63C100 78 91 90 76 90Z")], globo: ["Globo de diálogo", estirar("M14 0L86 0C94 0 100 6 100 16L100 60C100 70 94 76 86 76L42 76L20 100L22 76L14 76C6 76 0 70 0 60L0 16C0 6 6 0 14 0Z")], flecha: ["Flecha", estirar("M0 34L60 34L60 8L100 50L60 92L60 66L0 66Z")],
  rayos: ["Rayos de sol", (w, h) => Array.from({ length: 18 }, (_, i) => { const p = (a) => `${w / 2 + (Math.cos(a) * w) / 2} ${h / 2 + (Math.sin(a) * h) / 2}`, a = (i * Math.PI) / 9; return `M${w / 2} ${h / 2}L${p(a)}L${p(a + Math.PI / 18)}Z`; }).join("")], anillos: ["Anillos", (w, h) => { const r = Math.min(w, h) / 2; return [1, 0.86, 0.72, 0.58, 0.44, 0.3].map((k) => circulito(w / 2, h / 2, r * k)).join(""); }], puntos: ["Puntos", (w, h) => { const p = Math.min(w, h) / 6, d = []; for (let y = p / 2; y < h; y += p) for (let x = p / 2; x < w; x += p) d.push(circulito(x, y, p * 0.23)); return d.join(""); }],
  rayas: ["Rayas", (w, h) => Array.from({ length: 5 }, (_, i) => `M0 ${(i * h) / 5}H${w}V${((i + 0.5) * h) / 5}H0Z`).join("")], ola: ["Ola", (w, h) => { const g = h * 0.34, n = 4, p = w / n; let d = `M0 ${h / 2}`; for (let i = 0; i < n; i++) d += `Q${p * (i + 0.5)} ${i % 2 ? h * 1.1 : -h * 0.1} ${p * (i + 1)} ${h / 2}`; d += `V${h / 2 + g}`; for (let i = n - 1; i >= 0; i--) d += `Q${p * (i + 0.5)} ${(i % 2 ? h * 1.1 : -h * 0.1) + g} ${p * i} ${h / 2 + g}`; return d + "Z"; }], zigzag: ["Zigzag", (w, h) => { const n = 8, g = h * 0.4; const y = (i) => (i % 2 ? h - g : 0); let d = "M"; for (let i = 0; i <= n; i++) d += `${i ? "L" : ""}${(w * i) / n} ${y(i)}`; for (let i = n; i >= 0; i--) d += `L${(w * i) / n} ${y(i) + g}`; return d + "Z"; }],
  boleto: ["Entrada", (w, h) => { const r = Math.min(w, h) * 0.05, y = h * 0.62, q = r * 0.9; return `M${q} 0H${w - q}Q${w} 0 ${w} ${q}V${y - r}A${r} ${r} 0 0 0 ${w} ${y + r}V${h - q}Q${w} ${h} ${w - q} ${h}H${q}Q0 ${h} 0 ${h - q}V${y + r}A${r} ${r} 0 0 0 0 ${y - r}V${q}Q0 0 ${q} 0Z`; }], boletov: ["Entrada acostada", (w, h) => { const r = Math.min(w, h) * 0.055, x = w * 0.68, q = r * 0.9; return `M${q} 0H${x - r}A${r} ${r} 0 0 0 ${x + r} 0H${w - q}Q${w} 0 ${w} ${q}V${h - q}Q${w} ${h} ${w - q} ${h}H${x + r}A${r} ${r} 0 0 0 ${x - r} ${h}H${q}Q0 ${h} 0 ${h - q}V${q}Q0 0 ${q} 0Z`; }],
};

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

let cuentaDegrade = 0;
/** Degradé de `a` hacia `b` («none» = se va haciendo transparente). Ángulo 0: de abajo hacia arriba. */
function degrade(a, b, angulo = 0) {
  const id = `dg${++cuentaDegrade}`, r = (angulo * Math.PI) / 180, x = Math.sin(r) / 2, y = -Math.cos(r) / 2;
  return [id, s("linearGradient", { id, x1: 0.5 - x, y1: 0.5 - y, x2: 0.5 + x, y2: 0.5 + y }, s("stop", { offset: 0, "stop-color": a }), s("stop", { offset: 1, "stop-color": b === "none" ? a : b, "stop-opacity": b === "none" ? 0 : 1 }))];
}
function dibujarElemento(e) {
  const pinta = { fill: e.color || "#0f766e" };
  let dg = null;
  if (e.color2 && /^(rect|elipse|triangulo|forma)$/.test(e.tipo) && e.color !== "none") { const [id, n] = degrade(e.color, e.color2, e.angulo); dg = n; pinta.fill = `url(#${id})`; }
  if (e.borde && e.color_borde && e.color_borde !== "none") Object.assign(pinta, { stroke: e.color_borde, "stroke-width": e.borde });
  let forma;
  if (e.tipo === "rect") forma = s("rect", { x: e.x, y: e.y, width: e.w, height: e.h, rx: Math.min(e.radio || 0, e.w / 2, e.h / 2), ...pinta });
  else if (e.tipo === "elipse") forma = s("ellipse", { cx: e.x + e.w / 2, cy: e.y + e.h / 2, rx: e.w / 2, ry: e.h / 2, ...pinta });
  else if (e.tipo === "forma") forma = s("path", { d: (FIGURAS[e.figura] || FIGURAS.rombo)[1](e.w, e.h), transform: `translate(${e.x} ${e.y})`, "fill-rule": "evenodd", "stroke-linejoin": "round", ...pinta });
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
      forma = s("g", {}, s("clipPath", { id }, FIGURAS[e.figura] ? s("path", { d: FIGURAS[e.figura][1](e.w, e.h), transform: `translate(${e.x} ${e.y})` }) : s("rect", { x: e.x, y: e.y, width: e.w, height: e.h, rx: Math.min(e.radio || 0, e.w / 2, e.h / 2) })),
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
  return s("g", { "data-id": e.id, opacity: e.op ?? 1, transform: e.rot ? `rotate(${e.rot} ${e.x + e.w / 2} ${e.y + e.h / 2})` : null }, dg, forma);
}
function dibujarDocumento(d) {
  const v = s("svg", { xmlns: NS, viewBox: `0 0 ${d.ancho} ${d.alto}`, width: d.ancho, height: d.alto });
  if (d.fondo !== "none") {
    const [id, n] = d.fondo2 ? degrade(d.fondo, d.fondo2, d.angulo) : [];
    v.append(...(n ? [n] : []), s("rect", { class: "lienzo-fondo", width: d.ancho, height: d.alto, fill: n ? `url(#${id})` : d.fondo }));
  }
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
const FORMATOS = [["Publicación", 1080, 1080], ["Historia", 1080, 1920], ["Afiche", 1240, 1754], ["Presentación", 1920, 1080], ["Miniatura", 1280, 720], ["Tarjeta", 1050, 600], ["Logo", 800, 800]];
const DIBUJOS = "✨ 🎂 🎈 🎉 🎁 🎄 🔬 🧪 🚀 🌍 ⚽ 🏀 🏆 🎮 🎸 🎤 🎧 🎬 🎨 📷 📚 ✏️ 🎓 💡 🤖 💻 📱 🐶 🐱 🦊 🐼 🦋 🌱 🌻 🌵 🌊 🏖️ ☀️ 🌙 ⭐ 🔥 ❤️ 💍 🍕 🍔 🍰 ☕ 🧉 🍎 🛍️ 💸 🚗 🚲 ✈️ 🏠 👟 👕 💪 🧘 🍼 🥟".split(" ");
// Muestras de la portada de Diseño: el mismo generador, con contenido de ejemplo.
const MUESTRAS = [
  ["Afiche", { titulo: "Feria de ciencias", bajada: "Experimentos, robots y volcanes que explotan de verdad.", detalles: ["[día y hora]", "[lugar]"], dibujo: "🌋" }, "rayos", "Sol", "Segoe UI", 3], ["Publicación", { arriba: "Taller gratis", titulo: "Aprendé a programar tu primer juego", detalles: ["[día y hora]"], boton: "Anotate", dibujo: "🎮" }, "gigante", "Noche", "Bahnschrift", 5],
  ["Historia", { arriba: "Estás invitado", titulo: "Mi cumple", bajada: "Torta, música fuerte y guerra de globos de agua.", detalles: ["[día y hora]", "[lugar]"], dibujo: "🎂" }, "manchas", "Rosa", "Trebuchet MS", 7], ["Presentación", { arriba: "[tu nombre] · [materia]", titulo: "El océano que no conocemos", bajada: "Solo exploramos una parte chiquita del fondo del mar.", dibujo: "🐙" }, "mosaico", "Mar", "Georgia", 12],
  ["Afiche", { arriba: "Una noche de", titulo: "Cine al aire libre", bajada: "Traé tu manta y algo para picar.", detalles: ["[día y hora]", "[lugar]"], dibujo: "🎬" }, "ventana", "Bosque", "Georgia", 9], ["Miniatura", { titulo: "Lo probé 30 días", dibujo: "🔥" }, "cinta", "Neón", "Impact", 4],
  ["Publicación", { arriba: "Nos casamos", titulo: "Ana y Juan", bajada: "Queremos festejarlo con vos.", detalles: ["[día y hora]", "[lugar]"], dibujo: "💍" }, "marco", "Papel", "Palatino Linotype", 2], ["Afiche", { arriba: "Escuela abierta", titulo: "Torneo de ajedrez", detalles: ["[día y hora]", "[lugar]"], boton: "Inscribite", dibujo: "♟️" }, "entrada", "Tomate", "Segoe UI", 8],
  ["Logo", { titulo: "Huella", bajada: "Paseo de perros", dibujo: "🐾" }, "sello", "Menta", "Segoe UI", 21], ["Presentación", { titulo: "Plan de ahorro", bajada: "Cómo juntar para lo que querés, mes a mes.", detalles: ["[tu nombre]"], dibujo: "💸" }, "aurora", "Uva", "Segoe UI", 6],
];
const formatoDe = (t) => [[/\b(?:afiches?|carteles?|cartel|p[oó]sters?|flyers?|volantes?|folletos?)\b/i, "Afiche"], [/\b(?:historias? (?:de|para|del) (?:instagram|ig|whatsapp|facebook)|stor(?:y|ies)|estados? de whatsapp)\b/i, "Historia"], [/\b(?:presentaci[oó]n|diapositivas?|portada para una presentaci[oó]n)\b/i, "Presentación"], [/\bminiaturas?\b|\bthumbnail/i, "Miniatura"], [/\btarjetas? (?:personal(?:es)?|de presentaci[oó]n|de visita|de contacto)\b/i, "Tarjeta"]].map(([r, f], i) => [t.search(r), i, f]).filter((x) => x[0] >= 0).sort((a, b) => a[0] - b[0])[0]?.[2] || "Publicación";
const buscarFormato = (n) => FORMATOS.find((f) => f[0] === n) || FORMATOS[0];
const dibujoSuelto = (d) => { const v = dibujarDocumento(d); v.removeAttribute("width"); v.removeAttribute("height"); return v; };
const lamina = (d, texto, hacer) => el("button", { type: "button", className: "lamina", style: { aspectRatio: `${d.ancho} / ${d.alto}`, "--r": d.ancho / d.alto }, title: texto, "aria-label": texto, onclick: hacer }, dibujoSuelto(d));
const figuraFormato = ([, a, b]) => { const k = 20 / Math.max(a, b); return el("i", { className: "formato", style: { width: `${a * k}px`, height: `${b * k}px` } }); };

function inicioDiseno(raiz, proyecto) {
  let formato = FORMATOS[0], foto = null, elegido = false;
  const pedido = el("textarea", { rows: 2, placeholder: "Un afiche para la feria de ciencias, alegre, con volcanes…", "aria-label": "Qué querés diseñar" });
  const crear = el("button", { className: "btn primario", textContent: "Diseñar" }), archivo = el("input", { type: "file", accept: "image/*", hidden: true });
  const formatos = el("div", { className: "formatos", role: "group", "aria-label": "Tamaño" }), chipFoto = el("span");
  const pintarFormatos = () => formatos.replaceChildren(...FORMATOS.map((f) => el("button", { type: "button", "aria-pressed": String(f === formato), title: `${f[1]} × ${f[2]}`, onclick: () => { formato = f; elegido = true; pintarFormatos(); } }, figuraFormato(f), f[0])));
  const pintarFoto = () => chipFoto.replaceChildren(foto ? el("span", { className: "adjunto senalado" }, el("img", { src: foto, alt: "", className: "foto-chica" }), "Tu foto", botonIcono("cerrar", "Sacar la foto", () => { foto = null; pintarFoto(); })) : "");
  archivo.onchange = () => { const f = archivo.files[0]; archivo.value = ""; if (f) intentar(async () => { foto = await achicarImagen(f, 1600, "auto"); pintarFoto(); }); };
  const forma = el("form", { className: "redactor diseno-pedir" }, chipFoto, pedido, el("div", { className: "redactor-pie" }, botonIcono("imagen", "Usar una foto tuya", () => archivo.click()), archivo, el("span", { className: "espacio" }),
    boton("En blanco", () => intentar(() => guardarDisenoNuevo({ ancho: formato[1], alto: formato[2], fondo: "#ffffff", elementos: [] }, formato[0], proyecto))), crear));
  pedido.onkeydown = (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); forma.requestSubmit(); } };
  forma.onsubmit = (e) => {
    e.preventDefault();
    const texto = pedido.value.trim();
    if (!texto) return pedido.focus();
    if (/\blogo(tipo)?\b/i.test(texto)) formato = buscarFormato("Logo");
    else if (!elegido) formato = buscarFormato(formatoDe(texto));   // «un afiche para…» sale con forma de afiche sin tocar nada
    crear.disabled = true; crear.textContent = "Pensando…";
    const listo = (contenido) => opcionesDiseno(raiz, { contenido, formato, foto, proyecto });
    (app.ia.lista ? post("/api/disenos/contenido", { pedido: texto, formato: formato[0] }).then((r) => listo(r.contenido), (x) => { aviso(`${x.message} Te armé opciones igual: cambiá los textos a mano.`, "alerta"); listo(contenidoDe(texto)); }) : Promise.resolve(listo(contenidoDe(texto))))
      .finally(() => { crear.disabled = false; crear.textContent = "Diseñar"; });
  };
  pintarFormatos();
  const mios = el("div", { className: "minis" });
  raiz.append(cabecera("Diseño", "Decí qué necesitás y elegí entre varias opciones. Después cambiás lo que quieras."), forma, formatos,
    el("h2", { textContent: "Empezá de una de estas" }), el("div", { className: "laminas" }, MUESTRAS.map(([f, c, l, p, le, sem]) => {
      const F1 = buscarFormato(f), primero = { lamina: l, paleta: PALETAS.find((x) => x.nombre === p), letra: LETRAS.find((x) => x.fuente === le), semilla: sem };
      return lamina(armarLamina(primero, F1[1], F1[2], c), `${f}: ${c.titulo}`, () => opcionesDiseno(raiz, { contenido: c, formato: F1, foto, proyecto, primero }));
    })), el("h2", { textContent: "Tus diseños" }), mios);
  intentar(async () => {
    const { disenos } = await api("/api/disenos");
    if (disenos.length) mios.append(...disenos.map(miniDiseno)); else mios.replaceWith(el("p", { className: "tenue", textContent: "Lo que hagas se guarda solo y aparece acá." }));
  });
  return {};
}

// ------------------------------------------------------------------ opciones: el mismo contenido en muchas láminas, que cambian mientras escribís
function opcionesDiseno(raiz, { contenido, formato, foto = null, proyecto = null, primero = null }) {
  const c = { arriba: "", titulo: "", bajada: "", detalles: [], boton: "", dibujo: "✨", animo: "alegre", ...contenido };
  let semilla = Math.floor(Math.random() * 1e9), paleta = null, espera = null, lista = [];
  const logo = () => formato[0] === "Logo", hojas = el("div", { className: "laminas grandes" });
  const combinarYa = () => { lista = combinar({ animo: c.animo, semilla, paleta, foto, logo: logo(), cuantas: 30 }); if (primero && !paleta) lista.unshift(primero); };
  // De la lista larga, las primeras que quedan bien con estos textos (sin repetir composición de entrada).
  const buenas = () => { const salen = [], hay = logo() || Math.abs(formato[1] / formato[2] - 0.95) < 0.3 ? 9 : 8; for (const o of lista) { const d = armarLamina(o, formato[1], formato[2], c, foto); if (d && (logo() || quedoBien(d))) salen.push(d); if (salen.length === hay) break; } return salen; };
  const pintar = () => { hojas.style.setProperty("--min", formato[1] / formato[2] > 1.25 ? "330px" : formato[1] / formato[2] < 0.7 ? "168px" : "226px"); hojas.replaceChildren(...buenas().map((d) => { return lamina(d, "Usar esta", (e) => { hojas.classList.add("eligiendo"); e.currentTarget.classList.add("elegida"); intentar(() => guardarDisenoNuevo(d, c.titulo.slice(0, 60) || formato[0], proyecto)).finally(() => hojas.classList.remove("eligiendo")); }); })); };
  const rehacer = () => { raiz.classList.toggle("es-logo", logo()); combinarYa(); pintar(); }, luego = () => { clearTimeout(espera); espera = setTimeout(pintar, 120); };
  const campo = (id, etiqueta, ejemplo, filas) => { const i = el(filas ? "textarea" : "input", { value: id === "detalles" ? c.detalles.join("\n") : c[id], placeholder: ejemplo, ...(filas ? { rows: filas } : {}) }); i.oninput = () => { c[id] = id === "detalles" ? i.value.split("\n").slice(0, 5) : i.value; luego(); }; return el("label", { className: "prop" + (/arriba|detalles|boton/.test(id) ? " no-logo" : "") }, el("span", { textContent: etiqueta }), i); };
  const dibujos = el("div", { className: "dibujos" }), colores = el("div", { className: "paletas" }), formatos = el("div", { className: "formatos" }), archivo = el("input", { type: "file", accept: "image/*", hidden: true }), bFoto = el("div", { className: "fila" });
  const pintarDibujos = () => dibujos.replaceChildren(...[...new Set([c.dibujo, ...DIBUJOS])].map((d) => el("button", { type: "button", textContent: d, "aria-pressed": String(d === c.dibujo), "aria-label": `Dibujo ${d}`, onclick: () => { c.dibujo = d; $$("button", dibujos).forEach((b) => b.setAttribute("aria-pressed", String(b.textContent === d))); pintar(); } })));
  const pintarColores = () => colores.replaceChildren(el("button", { type: "button", className: "variados", "aria-pressed": String(!paleta), textContent: "Variados", onclick: () => { paleta = null; pintarColores(); rehacer(); } }), ...PALETAS.map((p) => el("button", { type: "button", title: p.nombre, "aria-label": `Colores ${p.nombre}`, "aria-pressed": String(paleta === p), onclick: () => { paleta = p; pintarColores(); rehacer(); } }, [p.fondo, p.fuerte, p.tinta].map((x) => el("i", { style: { background: x } })))));
  const pintarFormatos = () => formatos.replaceChildren(...FORMATOS.map((f) => el("button", { type: "button", "aria-pressed": String(f === formato), onclick: () => { const antes = logo(); formato = f; primero = null; pintarFormatos(); antes !== logo() ? rehacer() : pintar(); } }, figuraFormato(f), f[0])));
  const pintarFoto = () => bFoto.replaceChildren(boton(foto ? "Cambiar la foto" : "Usar una foto", () => archivo.click(), { ico: "imagen", clase: "btn chico" }), foto ? boton("Sacarla", () => { foto = null; pintarFoto(); rehacer(); }, { clase: "btn chico" }) : "", archivo);
  archivo.onchange = () => { const f = archivo.files[0]; archivo.value = ""; if (f) intentar(async () => { foto = await achicarImagen(f, 1600, "auto"); primero = null; pintarFoto(); rehacer(); }); };
  pintarDibujos(); pintarColores(); pintarFormatos(); pintarFoto(); rehacer();
  raiz.replaceChildren(el("a", { className: "volver", href: "#/diseno", onclick: (e) => { e.preventDefault(); raiz.classList.remove("vista-ancha", "es-logo"); raiz.replaceChildren(); inicioDiseno(raiz, proyecto); } }, icono("volver", 15), "Diseño"),
    el("div", { className: "opciones-diseno" }, el("aside", { className: "tarjeta" }, campo("titulo", "Título", "Lo más importante", 2), campo("arriba", "Arriba del título", "Opcional"), campo("bajada", "Una frase", "Opcional", 2), campo("detalles", "Datos, uno por renglón", "Día, hora, lugar", 3), campo("boton", "Botón", "Opcional"), el("div", { className: "prop" }, el("span", { textContent: "Dibujo" }), dibujos), bFoto),
      el("section", {}, el("div", { className: "opciones-cab" }, el("div", {}, el("h1", { textContent: "Elegí la que más te guste" }), el("p", { className: "tenue", textContent: "Cambiá los textos y mirá cómo quedan todas. Al tocar una, la terminás de editar." })), boton("Más opciones", () => { semilla++; primero = null; rehacer(); scrollTo({ top: 0 }); }, { ico: "rehacer", clase: "btn primario" })), formatos, colores, hojas)));
  raiz.classList.add("vista-ancha"); raiz.scrollTop = 0; raiz.closest("main")?.scrollTo(0, 0);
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
  // «recordar» guarda cómo estaba; recién cuenta como un paso si después cambió algo (tocar una casilla no borra lo rehecho).
  let antesDe = null;
  const recordar = () => { asentar(); antesDe = foto(); };
  const igualQue = (a, b) => a.elementos.length === b.elementos.length && Object.keys({ ...a, ...b }).every((k) => k === "elementos" || a[k] === b[k]) && a.elementos.every((e, i) => Object.keys({ ...e, ...b.elementos[i] }).every((k) => e[k] === b.elementos[i][k]));
  function asentar() { if (!antesDe || igualQue(antesDe, doc)) return; historia.push(antesDe); if (historia.length > 80) historia.shift(); futuro = []; antesDe = null; }
  // Si cambiás un texto acá, «Ver otras opciones» arranca del tuyo.
  const mismo = (a, b) => (a || "").replace(/\s+/g, " ").trim().toLowerCase() === (b || "").replace(/\s+/g, " ").trim().toLowerCase();
  function escribirEn(e, texto) {
    const c = doc.contenido, antes = e.texto; e.texto = texto;
    if (!c || !antes.trim()) return;
    const k = ["titulo", "arriba", "bajada", "boton"].find((x) => mismo(c[x], antes));
    if (k) doc.contenido = { ...c, [k]: texto };
    else for (const u of ["\n", "  ·  "]) if (c.detalles?.length && mismo(c.detalles.join(u), antes)) { doc.contenido = { ...c, detalles: texto.split(u === "\n" ? u : /\s+·\s+/).slice(0, 5) }; break; }
  }
  const cambio = () => { pintar(); guardarLuego(); };
  const guardarLuego = () => { estado.textContent = "Guardando…"; clearTimeout(porGuardar); porGuardar = setTimeout(guardar, 900); };
  async function guardar() {
    clearTimeout(porGuardar); porGuardar = null;
    try {
      await post("/api/disenos", { id: did, nombre: nombre.value.trim() || "Diseño", datos: doc, proyecto: meta.proyecto_id, miniatura: await aImagen(doc, 320, "image/jpeg", 0.8).catch(() => "") });
      estado.textContent = "Guardado";
    } catch (e) { estado.textContent = "Sin guardar"; aviso(e.message, "error"); }
  }
  const viajar = (de, a) => { asentar(); antesDe = null; if (!de.length) return; a.push(foto()); doc = de.pop(); sel = new Set([...sel].filter((i) => doc.elementos.some((e) => e.id === i))); cambio(); };

  // --- pintar
  function pintar(sinPaneles) {
    asentar();
    const v = dibujarDocumento(doc), hoja = s("g", { "clip-path": "url(#corte-lienzo)" }, ...v.childNodes);   // lo que se sale de la hoja no se ve
    v.append(s("clipPath", { id: "corte-lienzo" }, s("rect", { width: doc.ancho, height: doc.alto })), hoja);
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
    const juntos = e.grupo ? doc.elementos.filter((x) => x.grupo === e.grupo).map((x) => x.id) : [id], estaba = sel.has(id);   // el botón es fondo y texto: se mueven juntos
    if (!estaba) { sel = new Set(juntos); pintar(); }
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
    }, () => { if (estaba && sel.size > 1) { sel = new Set([id]); pintar(); } });   // otro toque: solo esa parte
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
    cuadro.oninput = () => { escribirEn(e, cuadro.value); pintar(true); };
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
    ["corazon", "Formas", () => elegirAlgo("Formas", Object.entries(FIGURAS).map(([k, [n]]) => [n, dibujoSuelto({ ancho: 100, alto: 100, fondo: "none", elementos: [{ id: k, tipo: "forma", figura: k, x: 12, y: 12, w: 76, h: 76, color: "currentColor" }] }), () => agregar({ tipo: "forma", figura: k })]))],
    ["emoji", "Dibujos", () => elegirAlgo("Dibujos", DIBUJOS.map((d) => [d, d, () => { const t = Math.round(m() * 0.28); agregar({ tipo: "texto", texto: d, tam: t, fuente: "Segoe UI Emoji", peso: 400, alin: "center", w: Math.round(t * 1.5), h: t, color: "#1c1f22" }); }]))],
    ["imagen", "Foto", () => fotos.click()], ["robot", "Carita de Timai", () => agregar({ tipo: "carita" })],
  ];
  function elegirAlgo(titulo, cosas) {
    const d = el("dialog", { className: "cuadro ancho elegir-algo", onclose: () => d.remove(), onclick: (e) => { if (e.target === d) d.close(); } });
    d.append(el("header", {}, el("h2", { textContent: titulo }), botonIcono("cerrar", "Cerrar", () => d.close())), el("div", {}, cosas.map(([n, que, hacer]) => el("button", { type: "button", title: n, "aria-label": n, onclick: () => { d.close(); hacer(); } }, que))));
    document.body.append(d); d.showModal();
  }
  // --- colores de todo el diseño: cambiar uno lo cambia en todas partes
  const CAMPOS_COLOR = ["color", "color2", "color_borde"];
  function coloresUsados() {
    const n = new Map(), suma = (x) => /^#/.test(x || "") && n.set(x, (n.get(x) || 0) + 1);
    suma(doc.fondo); suma(doc.fondo2); for (const e of doc.elementos) if (e.fuente !== "Segoe UI Emoji" && e.tipo !== "imagen" && e.tipo !== "carita") for (const k of CAMPOS_COLOR) if (k !== "color_borde" || e.borde) suma(e[k]);
    return [...n].sort((a, b) => b[1] - a[1]).map(([x]) => x).slice(0, 8);
  }
  function cambiarColores(mapa) {
    const v = (x) => mapa[x] || x;
    doc.fondo = v(doc.fondo); if (doc.fondo2) doc.fondo2 = v(doc.fondo2);
    for (const e of doc.elementos) for (const k of CAMPOS_COLOR) if (e[k]) e[k] = v(e[k]);
    if (doc.paleta) doc.paleta = doc.paleta.map(v);
  }
  /** Después de cambiar colores: el texto que quedó sin contraste con lo que tiene atrás pasa a uno que se lea. */
  function queSeLea(p) {
    doc.elementos.forEach((e, i) => {
      if (e.tipo !== "texto" || e.fuente === "Segoe UI Emoji" || !/^#/.test(e.color)) return;
      const x = e.x + e.w / 2, y = e.y + e.h / 2, atras = doc.elementos.slice(0, i).reverse().find((q) => ["rect", "elipse", "forma"].includes(q.tipo) && q.color !== "none" && q.color2 !== "none" && (q.op ?? 1) > 0.5 && !["rayos", "puntos", "anillos", "rayas"].includes(q.figura) && x > q.x && x < q.x + q.w && y > q.y && y < q.y + q.h)?.color || doc.fondo;
      if (/^#/.test(atras) && contraste(e.color, atras) < 3) e.color = seLee(atras, p.tinta, p.fondo, "#ffffff", "#14171a");
    });
  }
  function panelColores() {
    const usados = coloresUsados(), P = [el("h2", { textContent: "Colores del diseño" }), el("div", { className: "colores-diseno" }, usados.map((x) => { let de = x; const i = el("input", { type: "color", value: x, title: "Cambiarlo en todo el diseño", "aria-label": `Color ${x}` }); i.onfocus = recordar; i.oninput = () => { cambiarColores({ [de]: i.value }); de = i.value; pintar(true); guardarLuego(); }; return i; }))];
    if (doc.paleta?.length === 4) P.push(el("div", { className: "paletas" }, PALETAS.map((p) => el("button", { type: "button", title: p.nombre, "aria-label": `Colores ${p.nombre}`, onclick: () => {
      const [f, , a] = doc.paleta, nuevo = [p.fondo, p.tinta, p.fuerte, p.suave]; recordar();
      cambiarColores(Object.fromEntries(usados.map((x) => { const n = doc.paleta.indexOf(x); return [x, n >= 0 ? nuevo[n] : x === mezclar(a, f, 0.45) ? mezclar(p.fuerte, p.fondo, 0.45) : x === mezclar(f, a, 0.62) ? mezclar(p.fondo, p.fuerte, 0.62) : x]; })));
      doc.paleta = nuevo; queSeLea(p); cambio();
    } }, [p.fondo, p.fuerte, p.tinta].map((x) => el("i", { style: { background: x } }))))));
    if (doc.contenido?.titulo) P.push(boton("Ver otras opciones", () => intentar(async () => { await guardar(); aviso("Tu diseño quedó guardado. Si elegís otra, se guarda aparte."); const f = FORMATOS.find((x) => x[1] === doc.ancho && x[2] === doc.alto) || ["A medida", doc.ancho, doc.alto], n = el("div", { className: "vista vista-opciones" }); const foto = doc.elementos.find((e) => e.tipo === "imagen" && e.src)?.src || null, k = doc.contenido, pr = meta.proyecto_id; doc = null; raiz.classList.remove("vista-diseno"); raiz.replaceChildren(); opcionesDiseno(raiz, { contenido: k, formato: f, foto, proyecto: pr }); }), { ico: "rehacer", clase: "btn chico" }));
    return P;
  }
  fotos.onchange = () => { const f = fotos.files[0]; fotos.value = ""; if (f) sumarFoto(f); };
  const sumarFoto = (f) => intentar(async () => {
    const src = await achicarImagen(f, 1600, "auto"), img = new Image();
    img.src = src; await img.decode();
    const k = Math.min((doc.ancho * 0.6) / img.width, (doc.alto * 0.6) / img.height);
    agregar({ tipo: "imagen", src, w: Math.round(img.width * k), h: Math.round(img.height * k), radio: 0 });
  });
  const borrar = () => { if (!sel.size) return; recordar(); doc.elementos = doc.elementos.filter((e) => !sel.has(e.id)); sel.clear(); cambio(); };
  const pegar = (lista, corrido = 24) => { if (!lista.length) return; recordar(); const g = {}, n = lista.map((e) => ({ ...e, id: idNuevo(), ...(e.grupo ? { grupo: (g[e.grupo] ||= idNuevo()) } : {}), x: e.x + corrido, y: e.y + corrido, fijo: undefined })); doc.elementos.push(...n); sel = new Set(n.map((e) => e.id)); cambio(); };
  const capa = (donde) => { recordar(); const L = doc.elementos, van = L.filter((e) => sel.has(e.id)); if (donde === "frente") doc.elementos = [...L.filter((e) => !sel.has(e.id)), ...van]; else if (donde === "fondo") doc.elementos = [...van, ...L.filter((e) => !sel.has(e.id))]; else { const i = L.indexOf(van[0]), j = i + donde; if (j >= 0 && j < L.length) [L[i], L[j]] = [L[j], L[i]]; } cambio(); };
  const alinear = (eje, donde) => {   // varios juntos se mueven como uno, así no se enciman
    recordar();
    const L = elegidos(), t = eje === "x" ? "w" : "h", a = Math.min(...L.map((e) => e[eje])), b = Math.max(...L.map((e) => e[eje] + e[t])), hoja = eje === "x" ? doc.ancho : doc.alto, d = Math.round((hoja - (b - a)) * donde - a);
    L.forEach((e) => { e[eje] += d; }); cambio();
  };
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
      P.push(el("h2", { textContent: "Lienzo" }), campoColor("Fondo", doc.fondo, (v) => (doc.fondo = v), true), el("div", { className: "prop-fila" }, campoNumero("Ancho", doc.ancho, (v) => { doc.ancho = Math.round(v); }, { min: 16, max: 6000 }), campoNumero("Alto", doc.alto, (v) => { doc.alto = Math.round(v); }, { min: 16, max: 6000 })), ...panelColores());
    } else {
      P.push(el("h2", { textContent: e ? (e.tipo === "forma" ? FIGURAS[e.figura]?.[0] : e.fuente === "Segoe UI Emoji" ? "Dibujo" : NOMBRES[e.tipo]) : `${varios.length} elementos` }),
        grupo(botonIcono("copiar", "Duplicar (Ctrl+D)", () => pegar(varios)), botonIcono("arriba", "Traer adelante", () => capa("frente")), botonIcono("abajo", "Mandar atrás", () => capa("fondo")),
          botonIcono("candado", varios[0].fijo ? "Soltar" : "Fijar en su lugar", () => { recordar(); const f = !varios[0].fijo; varios.forEach((x) => { if (f) x.fijo = true; else delete x.fijo; }); cambio(); }, "btn-icono" + (varios[0].fijo ? " activo" : "")), botonIcono("tacho", "Borrar (Supr)", borrar)));
      if (e?.tipo === "texto") {
        const t = el("textarea", { rows: 3, value: e.texto, "aria-label": "Texto" });
        t.onfocus = recordar; t.oninput = () => { escribirEn(e, t.value); pintar(true); guardarLuego(); };
        const f = el("select", { "aria-label": "Letra", onchange: () => { recordar(); e.fuente = f.value; cambio(); } }, FUENTES.map((x) => el("option", { value: x, textContent: x, selected: x === e.fuente, style: { fontFamily: x } })));
        const boton3 = (texto, activo, hacer, titulo) => el("button", { type: "button", className: "btn chico", textContent: texto, title: titulo, "aria-pressed": String(activo), onclick: () => { recordar(); hacer(); cambio(); } });
        P.push(t, el("label", { className: "prop" }, el("span", { textContent: "Letra" }), f), el("div", { className: "prop-fila" }, campoNumero("Tamaño", e.tam, pon("tam"), { min: 6, max: 1200 }), campoNumero("Renglones", e.alto_linea || 1.15, pon("alto_linea"), { min: 0.7, max: 3, paso: 0.05 }), campoNumero("Espacio", e.espacio || 0, pon("espacio"), { min: -20, max: 100 })),
          grupo(boton3("Negrita", e.peso >= 700, () => (e.peso = e.peso >= 700 ? 400 : 800)), boton3("Cursiva", e.cursiva, () => (e.cursiva = !e.cursiva))),
          grupo(...[["left", "Izquierda"], ["center", "Centro"], ["right", "Derecha"]].map(([v, n]) => boton3(n, (e.alin || "left") === v, () => (e.alin = v)))));
      }
      if (e && !["imagen", "carita"].includes(e.tipo)) P.push(campoColor("Color", e.color, pon("color"), ["rect", "elipse", "triangulo", "estrella", "forma"].includes(e.tipo)));
      if (e && ["rect", "elipse", "triangulo", "estrella", "texto", "forma"].includes(e.tipo)) { P.push(campoNumero("Borde", e.borde || 0, (v) => { e.borde = v; e.color_borde ||= "#1c1f22"; }, { max: Math.round(m() * 0.05), barra: true })); if (e.borde) P.push(campoColor("Color del borde", e.color_borde, pon("color_borde"))); }
      if (e && ["rect", "elipse", "triangulo", "forma"].includes(e.tipo) && e.color !== "none") {
        P.push(grupo(el("button", { type: "button", className: "btn chico", textContent: "Degradé", "aria-pressed": String(!!e.color2), onclick: () => { recordar(); if (e.color2) { delete e.color2; delete e.angulo; } else Object.assign(e, { color2: mezclar(e.color, clarito(e.color) ? "#000000" : "#ffffff", 0.45), angulo: 0 }); cambio(); } })));
        if (e.color2) P.push(campoColor("Hasta", e.color2, pon("color2"), true), campoNumero("Dirección", e.angulo || 0, pon("angulo"), { min: 0, max: 360, barra: true, paso: 5 }));
      }
      if (e && ["rect", "imagen"].includes(e.tipo)) P.push(campoNumero("Puntas redondeadas", e.radio || 0, pon("radio"), { max: Math.round(Math.min(e.w, e.h) / 2), barra: true }));
      P.push(campoNumero("Transparencia", 1 - (varios[0].op ?? 1), (v) => varios.forEach((x) => (x.op = Math.round((1 - v) * 100) / 100)), { max: 0.95, paso: 0.05, barra: true }));
      if (e) P.push(el("div", { className: "prop-fila" }, campoNumero("X", e.x, pon("x"), { min: -4000, max: 8000 }), campoNumero("Y", e.y, pon("y"), { min: -4000, max: 8000 }), campoNumero("Giro", e.rot || 0, pon("rot"), { min: -360, max: 360 })));
      P.push(el("div", { className: "prop" }, el("span", { textContent: "Alinear en el lienzo" }), grupo(
        ...[["Izq.", "x", 0], ["Centro", "x", 0.5], ["Der.", "x", 1], ["Arriba", "y", 0], ["Medio", "y", 0.5], ["Abajo", "y", 1]].map(([t, eje, donde]) => el("button", { type: "button", className: "btn chico", textContent: t, onclick: () => alinear(eje, donde) })))));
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
  const bajarComo = boton("Descargar", () => doc && menu(bajarComo, [
    { ico: "imagen", texto: "Imagen PNG", hacer: () => exportar(1) }, { ico: "imagen", texto: "Imagen PNG, el doble de grande", hacer: () => exportar(2) },
    { ico: "diseno", texto: "SVG (para imprimir o editar)", hacer: () => completo(() => descargar(`${archivo()}.svg`, new XMLSerializer().serializeToString(dibujarDocumento(doc)), "image/svg+xml")) },
    { ico: "impresora", texto: "Imprimir o guardar en PDF", hacer: () => completo(() => imprimirDiseno(doc, archivo())) },
    enLaHoja(doc).cols * enLaHoja(doc).filas > 1 ? { ico: "impresora", texto: `Imprimir ${enLaHoja(doc).cols * enLaHoja(doc).filas} en una hoja, para recortar`, hacer: () => completo(() => imprimirDiseno(doc, archivo(), true)) } : null,
    { ico: "copiar", texto: "Copiar como imagen", hacer: () => completo(async () => { const b = await (await fetch(await aImagen(doc, doc.ancho))).blob(); await navigator.clipboard.write([new ClipboardItem({ "image/png": b })]); aviso("Copiada. Pegala donde quieras con Ctrl+V.", "ok"); }) },
  ]), { ico: "bajar", clase: "btn primario" });
  const archivo = () => (nombre.value.trim() || "diseño").replace(/[\\/:*?"<>|]/g, "");
  const completo = async (hacer) => {
    const faltan = [...new Set(doc.elementos.flatMap((e) => (e.tipo === "texto" ? e.texto.match(/\[[^\]\n]{2,40}\]/g) || [] : [])))];
    if (!faltan.length || (await confirmar("Falta completar", `Quedó sin escribir: ${faltan.join(", ")}.`, "Descargar igual"))) return intentar(async () => hacer());
  };
  const exportar = (k) => completo(async () => descargar(`${archivo()}.png`, await (await fetch(await aImagen(doc, doc.ancho * k))).blob()));
  // El que tenés queda como está: el otro tamaño es una copia.
  const enTamano = async ([n, w, h]) => { await guardar(); await guardarDisenoNuevo(aOtroTamano(doc, w, h), `${nombre.value.replace(/ \((?:publicación|historia|afiche|presentación|miniatura|tarjeta)\)$/, "")} (${n.toLowerCase()})`, meta.proyecto_id); aviso(`Listo: una copia para ${n.toLowerCase()}. La otra quedó guardada como estaba.`, "ok"); };
  const mas = botonIcono("puntos", "Más opciones", () => menu(mas, [
    { ico: "diseno", texto: "Pasarlo a otro tamaño…", hacer: () => menu(mas, FORMATOS.filter((f) => f[0] !== "Logo" && Math.abs(f[1] / f[2] - doc.ancho / doc.alto) > 0.02).map((f) => ({ ico: "diseno", texto: `${f[0]} (${f[1]} × ${f[2]})`, hacer: () => intentar(() => enTamano(f)) }))) },
    { ico: "copiar", texto: "Hacer una copia", hacer: () => intentar(async () => { await guardar(); await guardarDisenoNuevo(foto(), `${nombre.value} (copia)`, meta.proyecto_id); }) },
    { ico: "tacho", texto: "Borrar el diseño", peligro: true, hacer: async () => { if (await confirmar("¿Borrar este diseño?", "No se puede recuperar.", "Borrar", true)) intentar(async () => { clearTimeout(porGuardar); porGuardar = null; borrado = true; await post(`/api/disenos/${did}/borrar`); ir("#/diseno"); }); } }]));
  let borrado = false;
  nombre.onchange = guardarLuego;
  const pedir = el("input", { placeholder: "Pedile un cambio a Timai: «más oscuro», «pasalo a historia»…", "aria-label": "Pedile un cambio a Timai" }), bPedir = el("button", { className: "btn primario", textContent: "Cambiar" });
  const forma = el("form", { className: "pedir-diseno" }, icono("chispa", 18), pedir, bPedir);
  forma.onsubmit = (ev) => {
    ev.preventDefault();
    const pedido = pedir.value.trim();
    if (!pedido) return;
    const otro = tamanoPedido(pedido);   // «pasalo a historia» no necesita IA
    if (otro && Math.abs(otro[1] / otro[2] - doc.ancho / doc.alto) > 0.02) { pedir.value = ""; return intentar(() => enTamano(otro)); }
    if (!app.ia.lista) return aviso("Para pedirle cambios hace falta la IA, que viene gratis con tu cuenta. Igual podés tocar cada cosa y cambiarla.", "alerta");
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

  const pegarFoto = (ev) => { if (!doc || /INPUT|TEXTAREA/.test(document.activeElement.tagName)) return; const f = [...ev.clipboardData.files].find((x) => x.type.startsWith("image/")); if (f) { ev.preventDefault(); sumarFoto(f); } else if (copiado.length) pegar(copiado); };
  document.addEventListener("paste", pegarFoto);
  const quieto = [...raiz.children]; quieto.forEach((x) => (x.inert = true));   // hasta que cargue el diseño no hay nada para tocar
  intentar(async () => {
    const d = await api(`/api/disenos/${encodeURIComponent(did)}`).catch((e) => { ir("#/diseno"); throw e; });
    meta = d; doc = conIds(d.datos); nombre.value = d.nombre; quieto.forEach((x) => (x.inert = false));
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
