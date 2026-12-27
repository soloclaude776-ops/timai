"use strict";
// Carteles para el local, en tamaño A4: cerrado por vacaciones, horarios, ofertas, wifi… Se dibujan acá: no gastan IA ni mandan nada a ningún lado.

const COLORES_CARTEL = [["Blanco, gasta menos tinta", "#ffffff", "#14181b", "#0f766e", "#ffffff"], ...COLORES_PLACA];
const TIPOS_CARTEL = [["vacaciones", "Vacaciones"], ["vuelvo", "Ya vuelvo"], ["horario", "Horarios"], ["oferta", "Oferta"], ["pagos", "Formas de pago"], ["wifi", "Wifi"], ["hoy", "Hoy hay"], ["busco", "Se busca"], ["libre", "Escribir otro"]];
const TEXTOS_CARTEL = {
  vacaciones: ["Cerrado por vacaciones", "Nos tomamos un descanso.\n¡Gracias por esperarnos!"], vuelvo: ["Ya vuelvo", "En 10 minutos estoy."], horario: ["Abierto", "Lunes a viernes: 9 a 18\nSábados: 9 a 13\nDomingos: cerrado"],
  oferta: ["Oferta", ""], pagos: ["Acá podés pagar con", "Efectivo\nTransferencia\nDébito y crédito"], wifi: ["Wifi para clientes", ""], hoy: ["Hoy hay", ""], busco: ["Se busca ayudante", "Preguntá adentro."], libre: ["", ""],
};
const diaCartel = (iso) => { const [a, m, d] = iso.split("-").map(Number); return new Date(a, m - 1, d).toLocaleDateString("es-UY", { weekday: "long", day: "numeric", month: "long" }).replace(",", ""); };
/** Lo que lee el celular para conectarse solo. */
const enlaceWifi = (red, clave) => { const s = (t) => t.replace(/([\\;,:"])/g, "\\$1"); return red ? `WIFI:T:${clave ? "WPA" : "nopass"};S:${s(red)};${clave ? `P:${s(clave)};` : ""};` : ""; };

/** p: {titulo, bajada, precio, antes, enlace, pie, color, acostado} */
function dibujarCartel(lienzo, p) {
  const [w, h] = p.acostado ? [1754, 1240] : [1240, 1754], [, fondo, tinta, detalle, sobre] = COLORES_CARTEL[p.color], x = lienzo.getContext("2d"), M = 130, A = w - 2 * M, X = w / 2;
  if (lienzo.width !== w || lienzo.height !== h) { lienzo.width = w; lienzo.height = h; }
  x.fillStyle = fondo; x.fillRect(0, 0, w, h); x.strokeStyle = detalle; x.lineWidth = 14; x.strokeRect(52, 52, w - 104, h - 104);
  const arriba = M + 10; let fin = h - M - 10;
  if (p.pie) { const e = encajarTexto(x, p.pie, A, 70, 48, 26, 600); fin -= e.alto; escribirPlaca(x, e, X, fin, tinta, "center"); fin -= 40; }
  const q = p.enlace ? codigoQR(p.enlace) : null, qr = q ? (p.acostado ? 400 : 620) : 0, hueco = 44;
  const a = p.antes ? encajarTexto(x, `Antes ${p.antes}`, A, 80, 60, 30, 500) : null, c = p.precio ? encajarTexto(x, p.precio, A - 140, p.acostado ? 220 : 290, 240, 70, 800) : null, altoC = c ? c.alto + 50 : 0;
  const fijo = (qr ? qr + hueco : 0) + (a ? a.alto + hueco : 0) + (c ? altoC + hueco : 0), lugar = fin - arriba - fijo;
  x.font = `500 100px ${LETRA_PLACA}`; const justo = Math.floor(99 * A / Math.max(1, ...p.bajada.split("\n").map((s) => x.measureText(s).width)));   // la letra con la que ningún renglón se parte
  const b = p.bajada ? encajarTexto(x, p.bajada, A, lugar * 0.5, justo >= 54 ? Math.min(96, justo) : 96, 34, 500, 1.3) : null, t = encajarTexto(x, juntarChicas(p.titulo || ""), A, lugar - (b ? b.alto + hueco : 0), 250, 50, 800, 1.06);
  let y = arriba + Math.max(0, (lugar - t.alto - (b ? b.alto + hueco : 0)) / 2);
  escribirPlaca(x, t, X, y, tinta, "center"); y += t.alto + hueco;
  if (b) { escribirPlaca(x, b, X, y, tinta, "center"); y += b.alto + hueco; }
  if (a) {
    escribirPlaca(x, a, X, y, tinta, "center"); const an = x.measureText(a.l[0]).width;
    x.fillStyle = detalle; x.fillRect(X - an / 2 - 10, y + a.alto / 2 - 3, an + 20, 7); y += a.alto + hueco;
  }
  if (c) {
    encajarTexto(x, p.precio, A - 140, p.acostado ? 220 : 290, 240, 70, 800); const an = Math.max(...c.l.map((s) => x.measureText(s).width)) + 130;
    x.fillStyle = detalle; x.beginPath(); x.roundRect(X - an / 2, y, an, altoC, 40); x.fill(); escribirPlaca(x, c, X, y + 25, sobre, "center"); y += altoC + hueco;
  }
  if (q) dibujarQR(x, q, X - qr / 2, y, qr);
}

/** «Haceme un cartel de cerrado por vacaciones hasta el 10 de enero» → qué cartel es y qué dice. null si no pide un cartel. */
function pideCartel(texto) {
  const t = texto.trim().replace(/\s+/g, " ").replace(/[.!]+$/, ""), m = /^(?:por favor,? )?(?:(?:hac[eé](?:me|r)?|hagamos|arm[aá](?:me|r)?|cre[aá](?:me|r)?|imprim[ií](?:me|r)?|quiero(?: hacer| imprimir)?|necesito)\s+)?(?:un |el |mi )?(?:cartel(?:ito)?|letrero)(?![\p{L}\d])\s*(.*)$/iu.exec(t);
  if (!m || t.length > 200 || /\bqr\b/i.test(t)) return null;
  const mayus = (s) => s.charAt(0).toUpperCase() + s.slice(1);
  let r = m[1].trim(); const dice = /^(?:que (?:diga|dice|ponga)|con (?:el texto|la frase)|diciendo)\s*:?\s*(.+)$|^:\s*(.+)$/i.exec(r);
  if (dice) return { tipo: "libre", titulo: mayus((dice[1] || dice[2]).replace(/^["«“]|["»”]$/g, "")) };
  r = r.replace(/^(?:para (?:la puerta|la vidriera|el local|mi local|el negocio|mi negocio)|en a4)\s*/i, "").replace(/\s*(?:para|en) (?:la puerta|la vidriera|el local|mi local|el negocio|mi negocio)$/i, "").replace(/^(?:de|del|para|con|por)\s+(?:(?:la|el|los|las|mis|un|una)\s+)?/i, "").trim();
  if (!r) return { tipo: "vacaciones" };
  if (/\bvacaciones\b/i.test(r)) {
    const v = /\b(hasta|(?:volvemos|abrimos|vuelvo|abro)) (?:el )?(.+)$/i.exec(r);
    return { tipo: "vacaciones", ...(v ? { bajada: /^hasta/i.test(v[1]) ? `Hasta el ${v[2]}.\n¡Gracias por esperarnos!` : `Volvemos el ${v[2]}.` } : {}) };
  }
  if (/^(?:ya )?(?:vuelvo|volvemos|vengo)\b/i.test(r)) { const v = /\ben (.+)$/i.exec(r); return { tipo: "vuelvo", ...(v ? { bajada: `En ${v[1]} estoy.` } : {}) }; }
  if (/\bwi-?fi\b|^internet$/i.test(r)) return { tipo: "wifi" };
  if (/^(?:horarios?|abierto)(?: de atenci[oó]n)?$/i.test(r)) return { tipo: "horario" };
  if (/^(?:formas?|medios?) de pago$|^pagos?$|^(?:aceptamos |acepto )?(?:transferencias?|tarjetas?|efectivo|mercado ?pago)\b/i.test(r)) return { tipo: "pagos" };
  const o = /^(?:oferta|promo(?:ci[oó]n)?|descuento)s?(?: (?:de|del|en) (?:la |el |los |las )?(.+))?$/i.exec(r); if (o) return { tipo: "oferta", producto: o[1] || "" };
  if (/^(?:se )?busc(?:a|o|amos)\b|^(?:ayudante|emplead[oa]|vendedora?)$/i.test(r)) { const b = /busc(?:a|o|amos) (.+)$/i.exec(r); return { tipo: "busco", ...(b ? { titulo: `Se busca ${b[1]}` } : /^se|^busc/i.test(r) ? {} : { titulo: `Se busca ${r}` }) }; }
  if (/^(?:hoy hay|(?:lo que hay|men[uú]) (?:hoy|del d[ií]a))$/i.test(r)) return { tipo: "hoy" };
  return { tipo: "libre", titulo: mayus(r) };
}

function cartel(d, pide = {}) {
  const M = d.config.moneda, hay = d.productos.filter((x) => x.precio), nombre = d.config.nombre || "";
  const p = { tipo: "", titulo: "", bajada: "", precio: "", antes: "", enlace: "", pie: nombre, color: 0, acostado: false }, w = { red: "", clave: "" };
  const lienzo = el("canvas", { className: "placa-vista" }); lienzo.setAttribute("role", "img");
  const pintar = () => { dibujarCartel(lienzo, p); lienzo.setAttribute("aria-label", `Así queda el cartel: ${[p.titulo, p.bajada, p.precio].filter(Boolean).join(". ")}`); };
  const campo = (t, clave, extra = {}) => { const { largo, de = p, luego, ...mas } = extra, c = el(largo ? "textarea" : "input", { value: de[clave], maxLength: largo ? 300 : 70, autocomplete: "off", oninput: () => { de[clave] = c.value; luego?.(); pintar(); }, ...mas }); if (largo) c.rows = largo; const l = el("label", { className: "campo" }, el("span", { textContent: t }), c); l.campo = c; return l; };
  const datos = el("div", { className: "placa-datos" });
  const armar = (inicial = {}) => {
    const [titulo, bajada] = TEXTOS_CARTEL[p.tipo]; Object.assign(p, { titulo: inicial.titulo || titulo, bajada: inicial.bajada || bajada, precio: "", antes: "", enlace: "" });
    const arriba = campo("Arriba, en grande", "titulo", p.tipo === "libre" ? { placeholder: "Ejemplo: No tocar timbre", maxLength: 120 } : {}), abajo = campo("Abajo", "bajada", { largo: 3 }), l = [arriba, abajo];
    if (p.tipo === "vacaciones") l.push(campo("¿Qué día volvés?", "dia", { type: "date", de: w, value: "", luego: () => { if (w.dia) abajo.campo.value = p.bajada = `Volvemos el ${diaCartel(w.dia)}.\n¡Gracias por esperarnos!`; } }));
    if (p.tipo === "oferta") {
      const precio = campo("Precio de oferta", "precio", { maxLength: 20, placeholder: `${M}500` }), antes = campo("Precio de antes, si querés mostrarlo", "antes", { maxLength: 20 });
      const poner = (x) => { p.bajada = abajo.campo.value = x?.nombre || ""; p.antes = antes.campo.value = x ? precioDe(x, M) : ""; };
      if (hay.length) { const s = el("select", { onchange: () => { poner(hay[s.value]); pintar(); } }, el("option", { value: "", textContent: "Elegí uno" }), hay.map((x, i) => el("option", { value: i, textContent: x.nombre }))); l.splice(1, 0, el("label", { className: "campo" }, el("span", { textContent: "Producto" }), s));
        const raiz = (t) => t.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/s\b/g, ""), b = raiz(inicial.producto || ""), i = b ? hay.findIndex((x) => raiz(x.nombre).includes(b)) : -1; if (i >= 0) { s.value = i; poner(hay[i]); } }
      if (inicial.producto && !p.bajada) p.bajada = abajo.campo.value = inicial.producto.charAt(0).toUpperCase() + inicial.producto.slice(1);
      l.push(precio, antes);
    }
    if (p.tipo === "wifi") {
      const luego = () => { p.bajada = [w.red && `Red: ${w.red}`, w.clave && `Clave: ${w.clave}`].filter(Boolean).join("\n"); p.enlace = enlaceWifi(w.red.trim(), w.clave); }; luego();
      l[1] = campo("Nombre de la red", "red", { de: w, luego, maxLength: 32 }); l.push(campo("Clave", "clave", { de: w, luego, maxLength: 63 }), el("p", { className: "tenue", textContent: "Con el código QR, el celular se conecta solo. La clave no se guarda." }));
    }
    if (p.tipo === "hoy") p.bajada = abajo.campo.value = hay.filter((x) => x.stock == null || x.stock > 0).slice(0, 8).map((x) => `${x.nombre}: ${precioLista(x, M)}`).join("\n");
    datos.replaceChildren(...l, campo("Tu negocio", "pie", { maxLength: 60 })); pintar();
  };
  const elegir = (ops, vale, poner) => { const c = el("div", { className: "opciones" }, ops.map(([v, t]) => el("button", { type: "button", textContent: t, onclick: () => { poner(v); c.marcar(); } }))); c.marcar = () => ops.forEach(([v], k) => c.children[k].setAttribute("aria-pressed", String(v === vale()))); return c; };
  const cual = el("select", { onchange: () => { p.tipo = cual.value; armar(); } }, TIPOS_CARTEL.map(([v, t]) => el("option", { value: v, textContent: t }))), tipos = el("label", { className: "campo" }, el("span", { textContent: "¿Qué cartel?" }), cual), lados = elegir([[false, "Parado"], [true, "Acostado"]], () => p.acostado, (v) => { p.acostado = v; pintar(); });
  const colores = el("div", { className: "placa-colores" }, COLORES_CARTEL.map(([n, f, , det], k) => { const b = el("button", { type: "button", title: n, onclick: () => { p.color = k; marcar(); pintar(); } }); b.setAttribute("aria-label", n); b.style.background = `linear-gradient(135deg, ${f} 55%, ${det} 55%)`; return b; })), marcar = () => [...colores.children].forEach((b, k) => b.setAttribute("aria-pressed", String(k === p.color)));
  const caja = el("dialog", { className: "cuadro ancho placa" }), cerrar = () => { caja.close(); caja.remove(); }, lleno = () => p.titulo.trim() || p.bajada.trim() || (aviso("Escribí qué dice el cartel.", "alerta"), false);
  caja.append(marcoNeg(el("h2", { textContent: "Cartel para el local" }), el("div", { className: "placa-partes" }, el("div", { className: "placa-controles" }, tipos, datos, colores, lados), lienzo),
    el("div", { className: "fila final" }, boton("Cerrar", cerrar), boton("Bajar imagen", () => intentar(async () => { if (!lleno()) return; const b = await new Promise((ok) => lienzo.toBlob(ok, "image/png")); if (!b) throw new Error("No pude armar la imagen."); descargar(`cartel-${p.tipo}.png`, b); }), { ico: "bajar" }),
      boton("Imprimir o guardar en PDF", () => { if (lleno()) imprimirHoja("Cartel", `@page{size:A4 ${p.acostado ? "landscape" : "portrait"};margin:0}body{margin:0}img{display:block;width:100vw;height:99.5vh;object-fit:contain}`, `<img src="${lienzo.toDataURL("image/png")}" alt="">`); }, { ico: "archivo", clase: "btn primario" }))));
  caja.addEventListener("cancel", (ev) => { ev.preventDefault(); cerrar(); });
  p.tipo = TEXTOS_CARTEL[pide.tipo] ? pide.tipo : "vacaciones"; document.body.append(caja); marcar(); cual.value = p.tipo; lados.marcar(); armar(pide); caja.showModal();
}
