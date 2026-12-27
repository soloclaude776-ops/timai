"use strict";
// Un carrusel para Instagram: una portada, una imagen por producto o por paso y un cierre. Se dibuja acá, en la PC, con las placas de placas.js.

const TOPE_CARRUSEL = 8;   // con la portada y el cierre son diez, que es lo que deja subir Instagram desde la PC
const PASOS_CARRUSEL = "Elegí: mirá los precios y decidí qué querés\nEscribime: contame qué es y para qué día\nListo: coordinamos la entrega";

/** «Título: detalle», uno por renglón. Si viene numerado o con viñetas, se las saca. */
function pasosDe(texto) {
  return String(texto || "").split("\n").map((r) => r.replace(/^\s*(?:[-•*]|\d{1,2}[.)-])\s+/, "").replace(/\s+/g, " ").trim()).filter(Boolean).slice(0, TOPE_CARRUSEL).map((r) => {
    const m = /^(.{2,60}?): (.+)$/.exec(r);
    return m ? { titulo: m[1], bajada: m[2][0].toUpperCase() + m[2].slice(1, 180) } : { titulo: r.slice(0, 120), bajada: "" };
  });
}

/** Todas las imágenes, en orden. e: {tema, titulo, cierre, contacto, nombre, productos, pasos, fotos: Map} */
function hojasCarrusel(e, M) {
  const medio = e.tema === "productos" ? e.productos.slice(0, TOPE_CARRUSEL).map((x) => ({ clave: `p${x.id}`, tipo: "producto", titulo: x.nombre, precio: x.precio ? precioLista(x, M) : "" }))
    : pasosDe(e.pasos).map((x, i) => ({ clave: `n${i}`, tipo: "producto", numero: i + 1, ...x }));
  return [{ clave: "portada", tipo: "frase", titulo: e.titulo, bajada: "", pie: e.nombre }, ...medio, { clave: "cierre", tipo: "frase", titulo: e.cierre, bajada: e.contacto, pie: e.nombre }].map((h) => ({ bajada: "", precio: "", pie: "", lista: [], ...h, foto: e.fotos.get(h.clave) || null }));
}

/** Un paso sin foto: el número bien grande y abajo lo que hay que hacer. */
function dibujarPaso(lienzo, p) {
  const [w, h] = TAMANOS_PLACA.post, [, fondo, tinta, detalle] = COLORES_PLACA[p.color], x = lienzo.getContext("2d"), M = 90, marco = p.forma === "marco", lado = marco ? "center" : "left", X = marco ? w / 2 : M, A = w - 2 * M - (marco ? 40 : 0);
  lienzo.width = w; lienzo.height = h; x.fillStyle = fondo; x.fillRect(0, 0, w, h);
  if (marco) { x.strokeStyle = detalle; x.lineWidth = 8; x.strokeRect(40, 40, w - 80, h - 80); }
  if (p.forma === "corte") { x.fillStyle = detalle; x.beginPath(); x.moveTo(0, 0); x.lineTo(w, 0); x.lineTo(w, 70); x.lineTo(0, 180); x.fill(); }
  const n = encajarTexto(x, String(p.numero), A, 360, 330, 200, 800, 1), b = p.bajada ? encajarTexto(x, p.bajada, A, 300, 58, 34, 450, 1.3) : null, lugar = h - (p.forma === "corte" ? 340 : 260) - n.alto - 30 - (b ? b.alto + 32 : 0);
  const t = encajarTexto(x, juntarChicas(p.titulo), A, lugar, 124, 40, 750, 1.08), alto = n.alto + 30 + t.alto + (b ? b.alto + 32 : 0);
  let y = Math.max(p.forma === "corte" ? 210 : 130, Math.min(330, (h - alto) / 2));   // a la misma altura en todas, para que el número no salte al deslizar
  escribirPlaca(x, n, X, y, p.forma === "corte" || detalle !== tinta ? detalle : tinta, lado); y += n.alto + 30;
  escribirPlaca(x, t, X, y, tinta, lado); y += t.alto + 32;
  if (b) escribirPlaca(x, b, X, y, tinta, lado);
}

/** Lo que une una imagen con la que sigue: un círculo partido por el borde, la flecha y los puntitos. */
function unirCarrusel(x, i, total, color) {
  const [w, h] = TAMANOS_PLACA.post, [, fondo, tinta, detalle, sobre] = COLORES_PLACA[color], y = Math.round(h * 0.52), R = 66;
  const bola = (cx) => { x.fillStyle = detalle; x.beginPath(); x.arc(cx, y, R, 0, Math.PI * 2); x.fill(); };
  if (i) bola(0);
  if (i < total - 1) { bola(w); x.strokeStyle = sobre; x.lineWidth = 7; x.lineCap = x.lineJoin = "round"; x.beginPath(); x.moveTo(w - 46, y); x.lineTo(w - 14, y); x.moveTo(w - 28, y - 15); x.lineTo(w - 13, y); x.lineTo(w - 28, y + 15); x.stroke(); }
  const paso = 30, desde = w / 2 - (paso * (total - 1)) / 2, py = h - 64;
  for (let k = 0; k < total; k++) { x.globalAlpha = k === i ? 1 : 0.3; x.fillStyle = tinta; x.beginPath(); x.arc(desde + k * paso, py, k === i ? 9 : 7, 0, Math.PI * 2); x.fill(); }
  x.globalAlpha = 1;
}
function dibujarHoja(lienzo, hojas, i, color, forma) {
  const h = { ...hojas[i], color, forma, medida: "post" };
  if (h.numero && !h.foto) dibujarPaso(lienzo, h); else dibujarPlaca(lienzo, h.numero ? { ...h, titulo: `${h.numero}.\u00a0${h.titulo}` } : h);
  unirCarrusel(lienzo.getContext("2d"), i, hojas.length, color);
}
/** El texto para pegar debajo de la publicación. */
const textoCarrusel = (hojas) => {
  const [a, ...l] = hojas, z = l.pop();
  return [a.titulo, l.map((h) => (h.numero ? `${h.numero}. ${h.titulo}${h.bajada ? `: ${h.bajada}` : ""}` : `• ${h.titulo}${h.precio ? `: ${h.precio}` : ""}`)).join("\n"), [z.titulo, z.bajada].filter(Boolean).join("\n")].filter(Boolean).join("\n\n");
};

const pideCarrusel = (t) => /^(?:por favor,? )?(?:(?:hac[eé](?:me|r)?|hagamos|arm[aá](?:me|r)?|cre[aá](?:me|r)?|quiero(?: hacer)?|necesito)\s+)?(?:un |el |mi )?carr?usel(?![\p{L}\d])(?!.*\d)/iu.test(t) && t.length < 90;

function carrusel(d, tema = "") {
  const M = d.config.moneda, nombre = d.config.nombre || "", con = d.productos.filter((x) => x.precio), elegidos = new Set((con.length ? con : d.productos).slice(0, 5).map((x) => x.id));
  const e = { tema: tema || (d.productos.length > 1 ? "productos" : "pasos"), titulo: "", cierre: "", contacto: d.config.whatsapp ? `Escribinos por WhatsApp: ${d.config.whatsapp}` : "Escribinos por mensaje", nombre, productos: [], pasos: PASOS_CARRUSEL, fotos: new Map() };
  let i = 0, color = 0, forma = "sello", hojas = [], bajando = false;
  const lienzo = el("canvas", { className: "placa-vista" }); lienzo.setAttribute("role", "img");
  const cuenta = el("b", { "aria-live": "polite" }), antes = boton("Anterior", () => mover(-1), { clase: "btn chico" }), sigue = boton("Siguiente", () => mover(1), { clase: "btn chico" });
  const archivo = el("input", { type: "file", accept: "image/*", multiple: true, hidden: true }), bFoto = boton("Poner foto", () => { const k = hojas[i].clave; if (e.fotos.has(k)) { e.fotos.delete(k); pintar(); } else archivo.click(); }, { ico: "imagen", clase: "btn chico" });
  const nombrar = (b, t) => { b.lastChild.textContent = t; b.setAttribute("aria-label", t); };
  const pintar = () => {
    e.productos = d.productos.filter((x) => elegidos.has(x.id)); hojas = hojasCarrusel(e, M); i = Math.min(i, hojas.length - 1);
    dibujarHoja(lienzo, hojas, i, color, forma);
    lienzo.setAttribute("aria-label", `Imagen ${i + 1} de ${hojas.length}: ${[hojas[i].titulo, hojas[i].precio].filter(Boolean).join(", ")}`);
    cuenta.textContent = `${i + 1} de ${hojas.length}`; antes.disabled = !i; sigue.disabled = i === hojas.length - 1;
    nombrar(bFoto, e.fotos.has(hojas[i].clave) ? "Sacar esta foto" : "Poner foto en esta"); if (!bajando) nombrar(bBajar, `Bajar las ${hojas.length}`);
  };
  const mover = (n) => { i = Math.min(hojas.length - 1, Math.max(0, i + n)); pintar(); };
  archivo.onchange = () => intentar(async () => {
    const l = [...archivo.files].slice(0, 10); archivo.value = ""; let k = i, mal = 0;
    for (const f of l) {   // varias juntas: van en esta y en las que siguen
      let foto; try { foto = await createImageBitmap(f); } catch { mal++; continue; }
      if (k < hojas.length) e.fotos.set(hojas[k++].clave, foto);
    }
    pintar(); if (mal) aviso("Alguna foto no se pudo abrir. Probá con un JPG o un PNG.", "alerta");
  });
  const campo = (t, k, max, renglones, donde) => { const c = el(renglones ? "textarea" : "input", { maxLength: max, value: e[k], oninput: () => { e[k] = renglones ? c.value : c.value.trim(); if (donde) i = donde(); pintar(); } }); if (renglones) c.rows = renglones; return el("label", { className: "campo" }, el("span", { textContent: t }), c); };
  const datos = el("div", { className: "placa-datos" }), ultima = () => 99;
  const armar = () => {
    const prod = e.tema === "productos"; i = 0;
    e.titulo = prod ? (nombre ? `Lo que hacemos en ${nombre}` : "Mirá lo que hacemos") : "Cómo hacer tu pedido"; e.cierre = prod ? "¿Cuál te llevás?" : "¿Arrancamos?";
    datos.replaceChildren(campo("Portada", "titulo", 80, 0, () => 0), prod
      ? d.productos.length ? el("div", { className: "placa-prod" }, d.productos.map((x) => { const c = el("input", { type: "checkbox", checked: elegidos.has(x.id), onchange: () => { if (c.checked && elegidos.size >= TOPE_CARRUSEL) { c.checked = false; return aviso(`Entran ${TOPE_CARRUSEL} por carrusel.`, "alerta"); } elegidos[c.checked ? "add" : "delete"](x.id); pintar(); } }); return el("label", {}, c, el("span", { textContent: x.nombre })); })) : el("p", { className: "tenue", textContent: "Primero cargá lo que vendés, en Productos." })
      : campo("Una imagen por renglón. Lo que va después de los dos puntos sale más chico.", "pasos", 1600, 5), campo("La última", "cierre", 80, 0, ultima), campo("Cómo te encuentran", "contacto", 120, 0, ultima));
    pintar();
  };
  const opciones = (ops, vale, poner) => { const c = el("div", { className: "opciones" }, ops.map(([v, t]) => el("button", { type: "button", textContent: t, onclick: () => { poner(v); c.marcar(); } }))); c.marcar = () => ops.forEach(([v], k) => c.children[k].setAttribute("aria-pressed", String(v === vale()))); c.marcar(); return c; };
  const temas = opciones([["productos", "Mis productos"], ["pasos", "Pasos o consejos"]], () => e.tema, (v) => { e.tema = v; armar(); }), formas = opciones(FORMAS_PLACA, () => forma, (v) => { forma = v; pintar(); });
  const colores = el("div", { className: "placa-colores" }, COLORES_PLACA.map(([n, f, , det], k) => { const b = el("button", { type: "button", title: n, onclick: () => { color = k; marcar(); pintar(); } }); b.setAttribute("aria-label", n); b.style.background = `linear-gradient(135deg, ${f} 55%, ${det} 55%)`; return b; })), marcar = () => [...colores.children].forEach((b, k) => b.setAttribute("aria-pressed", String(k === color)));
  const png = (k) => new Promise((ok, mal) => { const c = document.createElement("canvas"); dibujarHoja(c, hojas, k, color, forma); c.toBlob((b) => (b ? ok(b) : mal(new Error("No pude armar la imagen."))), "image/png"); });
  const bBajar = boton("Bajar todas", () => intentar(async () => {
    if (bajando) return; if (hojas.length < 3) return aviso("Sumá por lo menos un producto o un renglón.", "alerta");
    bajando = true; bBajar.disabled = true; aviso("Si la ventana pregunta por varias descargas, tocá Permitir.");
    try {
      for (let k = 0; k < hojas.length && lienzo.isConnected; k++) { nombrar(bBajar, `Bajando ${k + 1} de ${hojas.length}`); descargar(`carrusel-${String(k + 1).padStart(2, "0")}.png`, await png(k)); await new Promise((ok) => setTimeout(ok, 450)); }
      aviso("Listo. En Instagram elegí todas juntas, en orden.", "ok");
    } finally { bajando = false; bBajar.disabled = false; pintar(); }
  }), { ico: "bajar", clase: "btn primario" });
  const caja = el("dialog", { className: "cuadro ancho placa" }), cerrar = () => { caja.close(); caja.remove(); };
  caja.append(marcoNeg(el("h2", { textContent: "Carrusel para Instagram" }), el("div", { className: "placa-partes" }, el("div", { className: "placa-controles" }, temas, datos, colores, formas),
    el("div", { className: "carr-lado" }, lienzo, el("div", { className: "carr-mover" }, antes, cuenta, sigue), el("div", { className: "fila" }, bFoto, archivo, boton("Bajar solo esta", () => intentar(async () => descargar(`carrusel-${String(i + 1).padStart(2, "0")}.png`, await png(i))), { ico: "bajar", clase: "btn chico" })))),
    el("div", { className: "fila final" }, boton("Cerrar", cerrar), boton("Copiar el texto", () => copiar(textoCarrusel(hojas)), { ico: "copiar" }), bBajar)));
  caja.addEventListener("cancel", (ev) => { ev.preventDefault(); cerrar(); });
  caja.addEventListener("keydown", (ev) => { if (/^(?:INPUT|TEXTAREA)$/.test(ev.target.tagName) || !/^Arrow(?:Left|Right)$/.test(ev.key)) return; ev.preventDefault(); mover(ev.key === "ArrowRight" ? 1 : -1); });
  document.body.append(caja); marcar(); armar(); caja.showModal();
}
