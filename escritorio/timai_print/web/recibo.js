"use strict";
// El recibo de un pago, como imagen, y la cuenta de un cliente. Se arman en la PC y los manda la persona. No reemplazan una factura.

const NO_FACTURA = "Comprobante simple. No es una factura.";
const fechaRecibo = (iso) => iso.split("-").reverse().join("/");
/** «1.350», «1350,50» o «$ 900» → centésimos. 0 si no es un monto. */
function centesimosDe(t) {
  const x = String(t || "").replace(/[^\d.,]/g, "");
  if (!x) return 0;
  const n = /^\d{1,3}([.,]\d{3})+$/.test(x) ? +x.replace(/[.,]/g, "") : +x.replace(/\.(?=\d{3}(\D|$))/g, "").replace(",", ".");
  return Number.isFinite(n) ? Math.round(n * 100) : 0;
}

/** p: {negocio, contacto, monto, concepto, medio, fecha, saldo, tel, color}. Los montos ya vienen escritos. */
function dibujarRecibo(lienzo, p) {
  const w = 1080, h = 1220, M = 84, A = w - 2 * M, x = lienzo.getContext("2d"), [, fondo, tinta, detalle, sobre] = COLORES_PLACA[p.color];
  lienzo.width = w; lienzo.height = h;
  x.fillStyle = fondo; x.fillRect(0, 0, w, h); x.fillStyle = detalle; x.fillRect(0, 0, w, 20);
  const poner = (texto, y, alto, max, min, peso = 500, color = tinta) => { const e = encajarTexto(x, texto, A, alto, max, min, peso, 1.2); escribirPlaca(x, e, M, y, color); return y + e.alto; };
  let y = 84;
  if (p.negocio) y = poner(p.negocio, y, 130, 58, 34, 700) + 6;
  y = poner(`Recibo · ${p.fecha}`, y, 50, 36, 30, 500) + 44;
  const e = encajarTexto(x, p.monto, A - 90, 150, 118, 44, 800), aw = x.measureText(e.l[0]).width + 90;
  x.fillStyle = detalle; x.beginPath(); x.roundRect(M, y, aw, e.alto + 44, 26); x.fill(); escribirPlaca(x, e, M + aw / 2, y + 22, sobre, "center");
  y += e.alto + 44 + 52;
  for (const [titulo, valor] of [["Recibí de", p.contacto], ["Por", p.concepto], ["Cómo pagó", p.medio], ["Queda pendiente", p.saldo]]) {
    if (!valor) continue;
    x.globalAlpha = 0.72; y = poner(titulo, y, 42, 30, 26); x.globalAlpha = 1;
    y = poner(valor, y, 112, 46, 30, 650) + 26;
  }
  x.fillStyle = detalle; x.fillRect(M, h - 158, A, 4);
  if (p.tel) poner(p.tel, h - 138, 46, 34, 26, 600);
  x.globalAlpha = 0.72; poner(NO_FACTURA, h - 84, 40, 27, 22); x.globalAlpha = 1;
}

/** m: un cobro o una venta ya anotados, o nada para hacerlo a mano. */
function recibo(d, m = {}) {
  const M = d.config.moneda, deuda = (n) => d.contactos.find((c) => llanoNeg(c.nombre) === llanoNeg(n))?.me_debe || 0;
  const concepto = m.que ? `${m.cantidad ? cuantoNeg(m.cantidad) + " " : ""}${m.que}` : m.tipo === "cobro" ? (deuda(m.contacto) > 0 ? "Pago a cuenta" : "Pago de lo que debía") : "";
  const p = { color: 1, fecha: m.fecha || d.hoy }, lienzo = el("canvas", { className: "placa-vista", role: "img", "aria-label": "Así queda el recibo" });
  const campo = (titulo, extra) => { const i = el("input", { oninput: () => pintar(), autocomplete: "off", ...extra }); return [el("label", { className: "campo" }, el("span", { textContent: titulo }), i), i]; };
  const [cMonto, monto] = campo("¿Cuánta plata?", { value: m.monto ? montoCampo(m.monto) : "", inputMode: "decimal", placeholder: "1.350" }), [cQuien, quien] = campo("¿Quién pagó?", { value: m.contacto || "", placeholder: "Nombre", maxLength: 60 }), [cPor, por] = campo("¿Por qué?", { value: concepto, placeholder: "2 tortas", maxLength: 90 }), [cFecha, fecha] = campo("Fecha", { type: "date", value: p.fecha });
  const medio = el("select", { onchange: () => pintar() }, MEDIOS_NEG.map(([k, t]) => el("option", { value: k, textContent: k ? t : "No decirlo", selected: k === (m.medio || "") })));
  const saldo = el("input", { type: "checkbox", checked: m.tipo === "cobro", onchange: () => pintar() }), cSaldo = el("label", { className: "eti-tilde" }, saldo, el("span", { textContent: "Decir cuánto le queda por pagar" }));
  const partes = () => ({ ...p, negocio: d.config.nombre || "", monto: plataNeg(centesimosDe(monto.value), M), contacto: quien.value.trim(), concepto: por.value.trim(), medio: medio.value ? MEDIOS_NEG.find(([k]) => k === medio.value)[1] : "", fecha: fechaRecibo(fecha.value || d.hoy), saldo: saldo.checked && deuda(quien.value) > 0 ? plataNeg(deuda(quien.value), M) : "", tel: d.config.whatsapp || "" });
  const pintar = () => { cSaldo.hidden = !(deuda(quien.value) > 0); dibujarRecibo(lienzo, partes()); };
  const colores = el("div", { className: "placa-colores" }, COLORES_PLACA.map(([n, f, , det], i) => { const b = el("button", { type: "button", title: n, onclick: () => { p.color = i; marcar(); pintar(); } }); b.setAttribute("aria-label", n); b.style.background = `linear-gradient(135deg, ${f} 55%, ${det} 55%)`; return b; }));
  const marcar = () => [...colores.children].forEach((b, i) => b.setAttribute("aria-pressed", String(i === p.color)));
  const listo = () => { if (centesimosDe(monto.value) > 0) return true; aviso("Poné cuánta plata te dieron.", "alerta"); monto.focus(); return false; };
  const png = () => new Promise((ok, mal) => lienzo.toBlob((b) => (b ? ok(b) : mal(new Error("No pude armar la imagen."))), "image/png"));
  const caja = el("dialog", { className: "cuadro ancho placa" }), cerrar = () => { caja.close(); caja.remove(); };
  caja.append(marcoNeg(el("h2", { textContent: "Recibo" }), el("div", { className: "placa-partes" }, el("div", { className: "placa-controles" }, el("div", { className: "placa-datos" }, cMonto, cQuien, cPor, el("label", { className: "campo" }, el("span", { textContent: "¿Cómo pagó?" }), medio), cFecha, cSaldo), colores, el("p", { className: "tenue", textContent: "Hacer el recibo no anota nada en la Caja. No reemplaza una factura." })), lienzo),
    el("div", { className: "fila final" }, boton("Cerrar", cerrar), boton("Imprimir", () => { if (listo()) imprimirHoja("Recibo", "body{margin:0}img{display:block;width:120mm;margin:12mm auto}", `<img src="${lienzo.toDataURL("image/png")}" alt="">`); }, { ico: "archivo" }),
      boton("Copiar", () => listo() && intentar(async () => { await navigator.clipboard.write([new ClipboardItem({ "image/png": await png() })]); aviso("Copiado. Pegalo en el chat de tu cliente.", "ok"); }), { ico: "copiar" }), boton("Bajar imagen", () => listo() && intentar(async () => descargar(`recibo-${(fecha.value || d.hoy)}.png`, await png())), { ico: "bajar", clase: "btn primario" }))));
  caja.addEventListener("cancel", (e) => { e.preventDefault(); cerrar(); });
  document.body.append(caja); marcar(); pintar(); caja.showModal(); if (!m.monto) monto.focus();
}

/** Lo que hizo que hoy deba lo que debe: desde la última vez que quedó en cero. `l` viene de lo más nuevo a lo más viejo. */
function cuentaCliente(l, tope = 25) {
  const filas = []; let saldo = 0;
  for (const m of [...l].reverse()) {
    const suma = (m.tipo === "venta" || m.tipo === "retiro") && m.fiado ? m.monto : m.tipo === "cobro" || (m.tipo === "devolucion" && m.fiado) ? -m.monto : 0;
    if (!suma) continue;
    if (saldo === 0) filas.length = 0;
    saldo += suma;
    const cosa = `${m.cantidad ? cuantoNeg(m.cantidad) + " " : ""}${m.que || ""}`.trim();
    filas.push({ fecha: m.fecha, que: m.tipo === "cobro" ? "Pago" : m.tipo === "devolucion" ? (m.que === "Deuda perdonada" ? "Te lo perdoné" : `Devolución${cosa ? `: ${cosa}` : ""}`) : m.tipo === "retiro" ? "Préstamo" : cosa || "Compra", monto: suma, saldo });
  }
  if (filas.length > tope) { const antes = filas.splice(0, filas.length - tope + 1).at(-1); filas.unshift({ fecha: antes.fecha, que: "Lo que venía de antes", monto: antes.saldo, saldo: antes.saldo }); }
  return { filas, saldo };
}
const montoConSigno = (v, M) => `${v < 0 ? "−" : ""}${plataNeg(Math.abs(v), M)}`;

function cuentaDe(d, c) {
  return intentar(async () => {
    const { filas, saldo } = cuentaCliente((await api(`/api/negocio/persona/${c.id}`)).movimientos), M = d.config.moneda, corta = (f) => fechaRecibo(f).slice(0, 5);
    if (saldo <= 0) return aviso(`${c.nombre} no te debe nada.`, "ok");
    const texto = [`¡Hola ${c.nombre.split(" ")[0]}! Te paso tu cuenta:`, "", ...filas.map((f) => `• ${corta(f.fecha)} ${f.que}: ${montoConSigno(f.monto, M)}`), "", `*Queda pendiente: ${plataNeg(saldo, M)}*`, "Cualquier cosa, avisame."].join("\n");
    const tabla = (e) => `<table><tr><th>Fecha</th><th>Detalle</th><th>Monto</th><th>Queda</th></tr>${filas.map((f) => `<tr><td>${fechaRecibo(f.fecha)}</td><td>${e(f.que)}</td><td>${montoConSigno(f.monto, M)}</td><td>${montoConSigno(f.saldo, M)}</td></tr>`).join("")}</table>`;
    const caja = el("dialog", { className: "cuadro ancho" }), cerrar = () => { caja.close(); caja.remove(); }, celda = (t, clase = "") => el("td", { textContent: t, className: clase });
    caja.append(marcoNeg(el("h2", { textContent: `Cuenta de ${c.nombre}` }), el("table", { className: "cuenta" }, el("thead", {}, el("tr", {}, ["Fecha", "Detalle", "Monto", "Queda"].map((t) => el("th", { textContent: t })))), el("tbody", {}, filas.map((f) => el("tr", {}, celda(corta(f.fecha)), celda(f.que), celda(montoConSigno(f.monto, M)), celda(montoConSigno(f.saldo, M)))))), el("p", { className: "cuenta-total" }, "Queda pendiente: ", el("strong", { textContent: plataNeg(saldo, M) })),
      el("div", { className: "fila final" }, boton("Cerrar", cerrar), boton("Imprimir o PDF", () => imprimirHoja("Cuenta", "table{width:100%;border-collapse:collapse;margin:24px 0 14px}th,td{padding:8px 6px;border-bottom:1px solid #ccc;text-align:left}th:nth-child(n+3),td:nth-child(n+3){text-align:right;white-space:nowrap}.t{text-align:right;font-size:20px;font-weight:700}", `<h1>${escaparNeg(d.config.nombre || "Cuenta")}</h1><p>Cuenta de ${escaparNeg(c.nombre)}</p><p><small>${fechaRecibo(d.hoy)}</small></p>${tabla(escaparNeg)}<p class="t">Queda pendiente: ${plataNeg(saldo, M)}</p><p><small>${NO_FACTURA}</small></p>`), { ico: "archivo" }),
        boton("Mandársela", () => { cerrar(); mensajePara(`Mandarle la cuenta a ${c.nombre}`, c.telefono, { "": texto }); }, { ico: "enviar", clase: "btn primario" }))));
    caja.addEventListener("cancel", (e) => { e.preventDefault(); cerrar(); });
    document.body.append(caja); caja.showModal();
  });
}

const llanoNeg = (t) => String(t || "").trim().toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
/** «Haceme un recibo para Ana», «mandale la cuenta a Ana». Devuelve qué abrir, o null si no es eso. */
function pedidoRecibo(texto, contactos) {
  const t = llanoNeg(texto).replace(/[.!¡]+/g, "").trim(), busca = (n) => { const l = contactos.filter((c) => llanoNeg(c.nombre) === n); if (l.length) return l[0]; const p = contactos.filter((c) => llanoNeg(c.nombre).startsWith(`${n} `)); return p.length === 1 ? p[0] : null; };
  let m = /^(?:(?:hace|arma|da|quiero|necesito)(?:me|le|r)? )?(?:un |el )?recibo(?: (?:a|de|para) ([^\d]{2,40}))?$/.exec(t);
  if (m) return { que: "recibo", contacto: m[1] ? busca(m[1]) : null, nombre: m[1] ? texto.trim().replace(/[.!]+$/, "").slice(-m[1].length) : "" };
  m = /^(?:(?:manda|pasa|mostra|arma|hace|ver)(?:me|le)? )?(?:la |su |el )?(?:cuenta|resumen de cuenta|estado de cuenta) (?:a|de|para) ([^\d]{2,40})$/.exec(t);
  const c = m && busca(m[1]);
  return c ? { que: "cuenta", contacto: c } : null;
}
