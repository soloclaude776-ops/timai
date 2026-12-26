"use strict";
// Hojas A4 para imprimir y cortar: etiquetas de precio, tarjetas, notitas y tarjetas de sellos. Se arman acá, en la PC: no gastan IA ni mandan nada.

// [columnas, filas, ancho y alto de cada una en milímetros]
const HOJAS_ETI = { precio: [3, 7, 64, 39], tarjeta: [2, 5, 90, 54], gracias: [2, 4, 94, 68], sellos: [2, 5, 90, 54] };
const TIPOS_ETI = [["precio", "Precios"], ["tarjeta", "Tarjetas"], ["gracias", "Notitas"], ["sellos", "Sellos"]];
const NOTITAS = ["¡Gracias por tu compra!\nOjalá te guste tanto como a nosotros hacerlo.", "Esto salió de nuestras manos a las tuyas.\n¡Que lo disfrutes!", "Si te gustó, contale a alguien.\nSi no, contanos a nosotros.", "Hoy nos alegraste el día.\n¡Gracias por elegirnos!"];

/** El código QR en vectores: impreso sale nítido a cualquier tamaño. */
function qrSVG(enlace) {
  const m = enlace ? codigoQR(enlace) : null;
  if (!m) return "";
  const n = m.length + 8;
  return `<svg class="qr" viewBox="0 0 ${n} ${n}" shape-rendering="crispEdges"><path fill="#fff" d="M0 0h${n}v${n}H0z"/><path d="${m.map((f, i) => f.map((x, j) => (x ? `M${j + 4} ${i + 4}h1v1h-1z` : "")).join("")).join("")}"/></svg>`;
}
/** Letra en milímetros para que el texto entre en `ancho`, en uno o más renglones. */
const letraEti = (t, ancho, max, min, renglones = 1) => {
  const largas = Math.max(...String(t).split(/\s+/).map((p) => [...p].length), 1), todo = [...String(t)].length;
  return Math.max(min, Math.min(max, ancho / (largas * 0.6), (ancho * renglones * 0.86) / (Math.max(todo, 1) * 0.56))).toFixed(2);
};

/** p: {tipo, color, nombre, rubro, tel, enlace, productos: [[nombre, precio]], copias, texto, sellos, premio} → {estilo, cuerpo, hojas, porHoja} */
function hojasEtiquetas(p) {
  const e = escaparNeg, [cols, filas, w, h] = HOJAS_ETI[p.tipo], porHoja = cols * filas, [, fondo, tinta, detalle, sobre] = COLORES_PLACA[p.color], qr = qrSVG(p.enlace);
  let caras;
  if (p.tipo === "precio") {
    const una = ([nombre, precio]) => `<div class="c precio"><b style="font-size:${letraEti(nombre, w - 10, 5, 3.2, 2)}mm">${e(nombre)}</b><strong style="font-size:${letraEti(precio, w - 16, 10, 5)}mm">${e(precio)}</strong>${p.nombre ? `<small>${e(p.nombre)}</small>` : ""}</div>`;
    caras = p.productos.flatMap((x) => Array(p.copias).fill(una(x)));
  } else if (p.tipo === "tarjeta") {
    const lado = qr ? w - 38 : w - 14;
    caras = Array(porHoja).fill(`<div class="c tarjeta"><div><b style="font-size:${letraEti(p.nombre, lado, 8, 4, 2)}mm">${e(p.nombre)}</b>${p.rubro ? `<span style="font-size:${letraEti(p.rubro, lado, 3.8, 2.8, 2)}mm">${e(p.rubro)}</span>` : ""}<i></i>${p.tel ? `<small>${e(p.tel)}</small>` : ""}${p.texto ? `<small>${e(p.texto)}</small>` : ""}</div>${qr}</div>`);
  } else if (p.tipo === "gracias") {
    const [t, ...resto] = p.texto.split("\n");
    caras = Array(porHoja).fill(`<div class="c gracias"><b style="font-size:${letraEti(t, w - 16, 8.5, 4.2, 2)}mm">${e(t)}</b><span>${e(resto.join(" "))}</span><div class="pie"><small>${e([p.nombre, p.tel].filter(Boolean).join(" · "))}</small>${qr}</div></div>`);
  } else {
    const n = p.sellos, enFila = Math.ceil(n / 2), d = Math.min(13, (w - 12 - (enFila - 1) * 2) / enFila, 14);
    caras = Array(porHoja).fill(`<div class="c sellos"><b style="font-size:${letraEti(p.nombre || "Tarjeta de sellos", w - 12, 6, 3.6)}mm">${e(p.nombre || "Tarjeta de sellos")}</b><div class="s" style="grid-template-columns:repeat(${enFila},${d.toFixed(2)}mm)">${Array.from({ length: n }, (_, i) => `<i style="height:${d.toFixed(2)}mm"${i === n - 1 ? ' class="u"' : ""}>${i === n - 1 ? "★" : i + 1}</i>`).join("")}</div><small>${e(p.premio)}</small></div>`);
  }
  const hojas = []; for (let i = 0; i < caras.length; i += porHoja) hojas.push(`<section>${caras.slice(i, i + porHoja).join("")}</section>`);
  const estilo = `@page{size:A4;margin:0}*{box-sizing:border-box}html,body{margin:0;padding:0;background:#fff;-webkit-print-color-adjust:exact;print-color-adjust:exact}
section{width:210mm;height:296mm;display:grid;grid-template-columns:repeat(${cols},${w}mm);grid-auto-rows:${h}mm;justify-content:center;align-content:center;break-after:page;overflow:hidden}section:last-child{break-after:auto}${p.tipo === "precio" ? "section{align-content:start;padding-top:11mm}" : ""}
.c{overflow:hidden;outline:.2mm dashed #b5b5b5;outline-offset:-.1mm;background:${fondo};color:${tinta};padding:5mm;line-height:1.12;overflow-wrap:anywhere}
.c b{font-weight:700;display:block}.c small{font-size:3mm;color:inherit;opacity:.85;display:block;line-height:1.35}.qr{display:block;flex:none}
.precio{display:flex;flex-direction:column;justify-content:space-between;align-items:flex-start}.precio strong{background:${detalle};color:${sobre};border-radius:2mm;padding:.6mm 2.6mm;line-height:1.15;white-space:nowrap}.precio b{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.tarjeta{display:flex;align-items:center;gap:4mm;padding:6mm 7mm}.tarjeta>div{flex:1;min-width:0}.tarjeta span{display:block;margin-top:1.4mm;line-height:1.25}.tarjeta i{display:block;width:12mm;height:1.1mm;background:${detalle};margin:3mm 0}.tarjeta .qr{width:24mm}
.gracias{display:flex;flex-direction:column;padding:8mm}.gracias span{font-size:4mm;line-height:1.35;margin-top:2.5mm}.gracias .pie{margin-top:auto;display:flex;align-items:end;justify-content:space-between;gap:4mm;border-top:.8mm solid ${detalle};padding-top:3mm}.gracias .qr{width:19mm}
.sellos{display:flex;flex-direction:column;justify-content:space-between;padding:5mm 6mm}.sellos .s{display:grid;gap:2mm}.sellos i{border:.5mm solid ${detalle};border-radius:50%;display:grid;place-items:center;font-style:normal;font-size:3.4mm;opacity:.9}.sellos .u{background:${detalle};color:${sobre};font-size:5mm;opacity:1}`;
  return { estilo, cuerpo: hojas.join(""), hojas: hojas.length, porHoja };
}

function etiquetas(d, tipo = "precio") {
  const M = d.config.moneda, conPrecio = d.productos.filter((x) => x.precio), tel = telefonoWa(d.config.whatsapp), elegidos = new Set(conPrecio.map((x) => x.id));
  const p = { tipo: tipo === "precio" && !conPrecio.length ? "tarjeta" : tipo, color: tipo === "precio" ? 1 : 0, nombre: d.config.nombre || "", rubro: d.config.rubro || "", tel: d.config.whatsapp || "", enlace: "", productos: [], copias: 1, texto: "", sellos: 10, premio: "" };
  const datos = el("div", { className: "placa-datos" }), hoja = el("iframe", { className: "eti-hoja", title: "Así queda la hoja", tabIndex: -1 }), cuantas = el("p", { className: "tenue" });
  const armada = () => hojasEtiquetas({ ...p, productos: conPrecio.filter((x) => elegidos.has(x.id)).map((x) => [x.nombre, plataNeg(x.precio, M)]), enlace: p.conQR && tel && ["tarjeta", "gracias"].includes(p.tipo) ? `https://wa.me/${tel}` : "" });
  let espera;
  const pintar = () => { clearTimeout(espera); espera = setTimeout(() => {
    const a = armada(); hoja.srcdoc = `<!doctype html><meta charset="utf-8"><style>body{font-family:"Segoe UI",sans-serif}${a.estilo}html{overflow:hidden}</style>${a.cuerpo.split("</section>")[0]}</section>`;
    cuantas.textContent = !a.hojas ? "Elegí al menos un producto." : `${a.porHoja} por hoja${a.hojas > 1 ? `, ${a.hojas} hojas` : ""}. Tamaño A4. Al imprimir, dejá la escala en 100 %.`;
  }, 120); };
  const campo = (titulo, clave, extra = {}) => { const { largo, ...mas } = extra, i = el(largo ? "textarea" : "input", { value: p[clave], maxLength: 90, oninput: () => { p[clave] = i.value; pintar(); }, ...mas }); if (largo) i.rows = 3; return el("label", { className: "campo" }, el("span", { textContent: titulo }), i); };
  const tilde = (texto, si, hacer) => { const c = el("input", { type: "checkbox", checked: si, onchange: () => { hacer(c.checked, c); pintar(); } }); return el("label", { className: "eti-tilde" }, c, el("span", { textContent: texto })); };
  const conQR = () => tel ? tilde("Con un código QR para escribirte", p.conQR, (si) => { p.conQR = si; }) : el("p", { className: "tenue", textContent: "Con tu WhatsApp en Datos del negocio, le sumo un código QR." });
  const armar = () => {
    p.conQR = p.tipo === "tarjeta" && !!tel;
    if (p.tipo === "precio") {
      const n = el("select", { onchange: () => { p.copias = +n.value; pintar(); } }, [1, 2, 3, 5, 7, 21].map((x) => el("option", { value: x, textContent: x === 1 ? "Una" : String(x), selected: x === p.copias })));
      datos.replaceChildren(...(conPrecio.length ? [el("div", { className: "placa-prod" }, conPrecio.map((x) => tilde(`${x.nombre} · ${plataNeg(x.precio, M)}`, elegidos.has(x.id), (si) => elegidos[si ? "add" : "delete"](x.id)))), el("label", { className: "campo" }, el("span", { textContent: "¿Cuántas de cada una?" }), n), campo("Abajo", "nombre", { placeholder: "Tu negocio" })] : [el("p", { className: "tenue", textContent: "Primero cargá tus productos con su precio, en Productos." })]));
    } else if (p.tipo === "tarjeta") {
      p.texto = ""; datos.replaceChildren(campo("Nombre", "nombre", { maxLength: 50 }), campo("Qué hacés", "rubro"), campo("Teléfono", "tel", { maxLength: 30 }), campo("Algo más", "texto", { placeholder: "Instagram, dirección u horario", maxLength: 60 }), conQR());
    } else if (p.tipo === "gracias") {
      p.texto = NOTITAS[0];
      const caja = campo("Qué dice", "texto", { largo: true, maxLength: 150 });
      datos.replaceChildren(caja, boton("Otra frase", () => { p.texto = NOTITAS[(NOTITAS.indexOf(p.texto) + 1) % NOTITAS.length]; caja.lastChild.value = p.texto; pintar(); }, { ico: "rehacer", clase: "btn chico" }), campo("Firma", "nombre", { maxLength: 50 }), conQR());
    } else {
      p.premio ||= "Juntá 9 sellos y la próxima va de regalo.";
      const premio = campo("Qué se gana", "premio", { maxLength: 80 }), n = el("select", { onchange: () => { const antes = p.sellos - 1; p.sellos = +n.value; p.premio = p.premio.replace(new RegExp(`\\b${antes}\\b`), String(p.sellos - 1)); premio.lastChild.value = p.premio; pintar(); } }, [6, 8, 10, 12].map((x) => el("option", { value: x, textContent: `${x - 1} y un regalo`, selected: x === p.sellos })));
      datos.replaceChildren(campo("Nombre", "nombre", { maxLength: 40 }), el("label", { className: "campo" }, el("span", { textContent: "Sellos" }), n), premio);
    }
    pintar();
  };
  const tipos = el("div", { className: "opciones" }, TIPOS_ETI.map(([k, t]) => { const b = el("button", { type: "button", textContent: t, onclick: () => { p.tipo = k; marcar(); armar(); } }); b.dataset.k = k; return b; }));
  const marcar = () => [...tipos.children].forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.k === p.tipo)));
  const colores = el("div", { className: "placa-colores" }, COLORES_PLACA.map(([n, f, , det], i) => { const b = el("button", { type: "button", title: n, onclick: () => { p.color = i; pintarColor(); pintar(); } }); b.setAttribute("aria-label", n); b.style.background = `linear-gradient(135deg, ${f} 55%, ${det} 55%)`; return b; }));
  const pintarColor = () => [...colores.children].forEach((b, i) => b.setAttribute("aria-pressed", String(i === p.color)));
  const caja = el("dialog", { className: "cuadro ancho placa" }), cerrar = () => { clearTimeout(espera); caja.close(); caja.remove(); };
  caja.append(marcoNeg(el("h2", { textContent: "Etiquetas y tarjetas" }), el("div", { className: "placa-partes" }, el("div", { className: "placa-controles" }, tipos, datos, colores, cuantas), el("div", { className: "eti-marco" }, hoja)),
    el("div", { className: "fila final" }, boton("Cerrar", cerrar), boton("Imprimir o guardar en PDF", () => { const a = armada(); if (!a.hojas) return aviso("Elegí al menos un producto.", "alerta"); imprimirHoja("Etiquetas", a.estilo, a.cuerpo); }, { ico: "archivo", clase: "btn primario" }))));
  caja.addEventListener("cancel", (ev) => { ev.preventDefault(); cerrar(); });
  document.body.append(caja); marcar(); pintarColor(); armar(); caja.showModal();
}
