"use strict";
// Mi negocio, para quien recién llega y para el que atiende con gente adelante: elegir el rubro, poner los precios y vender tocando.

// Solo nombres, para no arrancar de una hoja en blanco: los precios los pone cada uno.
const RUBROS_NEG = [
  ["Tortas y dulces", ["Torta", "Alfajor", "Budín", "Cupcake", "Postre", "Bombón"]],
  ["Panadería", ["Pan", "Bizcochos", "Torta frita", "Alfajor", "Sándwich", "Ojito"]],
  ["Comida", ["Hamburguesa", "Pizza", "Milanesa al pan", "Empanada", "Papas fritas", "Refresco"]],
  ["Almacén o quiosco", ["Pan", "Leche", "Refresco", "Agua", "Yerba", "Golosina"]],
  ["Peluquería o barbería", ["Corte", "Barba", "Color", "Brushing", "Alisado", "Peinado"]],
  ["Uñas y estética", ["Semipermanente", "Esculpidas", "Pedicura", "Depilación", "Pestañas", "Limpieza de cutis"]],
  ["Ropa", ["Remera", "Pantalón", "Vestido", "Buzo", "Medias", "Campera"]],
  ["Artesanías y regalos", ["Vela", "Taza", "Llavero", "Cuadro", "Cartera", "Agenda"]],
  ["Arreglos y oficios", ["Visita", "Hora de trabajo", "Instalación", "Reparación", "Mantenimiento", "Pintura"]],
  ["Taller", ["Cambio de aceite", "Frenos", "Revisión", "Gomería", "Lavado", "Hora de trabajo"]],
  ["Clases", ["Clase", "Clase grupal", "Mes de clases", "Taller", "Material", "Inscripción"]],
  ["Mascotas y campo", ["Ración", "Baño", "Corte de pelo", "Paseo", "Huevos", "Plantín"]],
];
const saltoArranque = (v) => { try { if (v) localStorage.setItem("neg-arranque", "no"); return localStorage.getItem("neg-arranque") === "no"; } catch { return false; } };
const pideArranque = (d) => !d.hay_algo && !d.productos.length && !saltoArranque();
let rubroNeg = null;   // en qué paso quedó, por si se redibuja

/** Dos pasos: a qué te dedicás y a cuánto lo vendés. Después ya se vende tocando. */
function arranqueNeg(d, recargar) {
  const caja = el("section", { className: "tarjeta arranque" });
  const saltar = boton("Prefiero escribir yo", () => { saltoArranque(true); recargar(); }, { clase: "btn sin-borde" });
  const paso = (n, titulo, texto, ...h) => caja.replaceChildren(el("small", { className: "tenue", textContent: `Paso ${n} de 2` }), el("h2", { textContent: titulo }), el("p", { className: "tenue", textContent: texto }), ...h);
  const elegir = () => {
    rubroNeg = null;
    paso(1, "¿A qué te dedicás?", "En un minuto tenés tu caja andando. Queda en esta PC, no se manda a ningún lado.",
      el("div", { className: "arr-rubros" }, RUBROS_NEG.map((r) => boton(r[0], () => precios(r))), boton("Otra cosa", () => precios(["", ["", "", ""]]), { ico: "mas" })), el("div", { className: "fila final" }, saltar));
  };
  const precios = (r) => {
    rubroNeg = r;
    const filas = el("div", { className: "arr-precios" }), nombre = el("input", { value: d.config.nombre || "", placeholder: "Opcional", maxLength: 60, autocomplete: "off" });
    const fila = (n, foco) => {
      const a = el("input", { value: n, placeholder: "Qué vendés", "aria-label": "Producto o servicio", maxLength: 80, autocomplete: "off" }), b = el("input", { inputMode: "decimal", placeholder: "Precio", "aria-label": `Precio de ${n || "este producto"}`, autocomplete: "off", maxLength: 12 });
      filas.append(el("div", {}, a, el("label", {}, el("span", { textContent: d.config.moneda }), b))); if (foco) a.focus();
    };
    r[1].forEach((n) => fila(n));
    const listo = () => intentar(async () => {
      const l = [...filas.children].map((f) => { const [a, b] = f.querySelectorAll("input"); return { nombre: a.value.trim(), precio: b.value.trim() }; }).filter((x) => x.nombre && x.precio);
      if (!l.length) { aviso("Poné por lo menos un precio. El resto lo sumás después.", "alerta"); return $("input[inputmode]", filas)?.focus(); }
      await post("/api/negocio/precios", { lista: l });
      tomarFoto(await post("/api/config", { negocio: { ...(nombre.value.trim() ? { nombre: nombre.value.trim().slice(0, 60) } : {}), ...(r[0] && !d.config.rubro ? { rubro: r[0] } : {}) } }));
      rubroNeg = null; recienNeg = true; recargar();
    });
    paso(2, "¿A cuánto lo vendés?", "Cambiá los nombres por los tuyos y poné los precios que sepas. Lo que dejes sin precio no se guarda.",
      filas, boton("Otro producto", () => fila("", true), { ico: "mas", clase: "btn chico" }), el("label", { className: "campo" }, el("span", { textContent: "¿Cómo se llama tu negocio?" }), nombre),
      el("div", { className: "fila final" }, boton("Volver", elegir), saltar, boton("Listo, abrir mi caja", listo, { clase: "btn primario" })));
    caja.onkeydown = (e) => { if (e.key !== "Enter" || e.target.tagName !== "INPUT") return; e.preventDefault(); const l = [...caja.querySelectorAll("input")], i = l.indexOf(e.target); l[i + 1] ? l[i + 1].focus() : listo(); };
    $("input[inputmode]", filas)?.focus();
  };
  rubroNeg ? precios(rubroNeg) : elegir();
  return caja;
}

// ------------------------------------------------------------------ vender tocando
let recienNeg = false;
const cuentaNeg = new Map();   // lo tocado y todavía no cobrado: { id → cantidad }. Sobrevive a que la pantalla se redibuje
let buscaNeg = "";
const sinTildes = (t) => t.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
/** Lo que vale esa cantidad, con la promo si tiene. La cuenta que se guarda la hace precios.py. */
const valeNeg = (p, n) => { const k = p.promo_n && p.promo_precio && !p.unidad && Number.isInteger(n) ? Math.floor(n / p.promo_n) : 0; return Math.round(k * p.promo_precio + (n - k * (p.promo_n || 0)) * p.precio); };
/** Con qué billetes se paga: los que alcanzan, sin repetir. */
const billetesPara = (total) => [...new Set([...BILLETES.slice().reverse().map((b) => b * 100), ...[100000, 200000].map((b) => Math.ceil(total / b) * b)])].filter((b) => b > total).sort((a, b) => a - b).slice(0, 4);

// «Turno de Ana: corte», y Ana ya vino: queda armado para cobrar, a su nombre.
let turnoNeg = null;   // { id, quien }: el turno que se está cobrando
const quienTurno = (n) => n.texto.match(/^\S+ (?:de|con|para|a) (\p{Lu}[\p{L}'’]*(?: \p{Lu}[\p{L}'’]*)*)/u)?.[1] || "";
const seCobra = (n, d) => !n.hecha && n.para && n.para <= d.hoy && /^(turno|cita|visita|sesi[oó]n|clase)\b/i.test(n.texto) && d.productos.some((p) => p.precio);
/** Lo que dice el turno que se hace: «corte y barba» son dos. Del nombre más largo al más corto, sin contar dos veces lo mismo. */
function delTurno(texto, productos) {
  let t = ` ${sinTildes(texto).replace(/[^a-z0-9ñ]+/g, " ")} `;
  return productos.filter((p) => p.precio).sort((a, b) => b.nombre.length - a.nombre.length).filter((p) => { const k = ` ${sinTildes(p.nombre).replace(/[^a-z0-9ñ]+/g, " ").trim()} `; if (k.length < 5 || !t.includes(k)) return false; t = t.replace(k, "  "); return true; });
}
function cobrarTurno(n, d, recargar) {
  const quien = quienTurno(n);
  cuentaNeg.clear(); hechoNeg = null; buscaNeg = ""; turnoNeg = { id: n.id, quien };
  for (const p of delTurno(n.texto.replace(/^\S+/, " ").replace(quien, " "), d.productos)) cuentaNeg.set(p.id, 1);
  if (location.hash === "#/negocio") recargar(); else location.hash = "#/negocio";
  setTimeout(() => $(".mostrador")?.scrollIntoView({ behavior: "smooth", block: "start" }), 350);
}

function mostrador(d, recargar) {
  const M = d.config.moneda, S = (n) => plataNeg(n, M), con = d.productos.filter((p) => p.precio), veces = {};
  if (!con.length) return null;
  for (const id of cuentaNeg.keys()) if (!con.some((p) => p.id === id)) cuentaNeg.delete(id);
  for (const m of d.movimientos) if (m.tipo === "venta" && m.producto_id) veces[m.producto_id] = (veces[m.producto_id] || 0) + 1;
  con.sort((a, b) => (veces[b.id] || 0) - (veces[a.id] || 0) || a.id - b.id);
  const fichas = el("div", { className: "mos-fichas" }), cuenta = el("div", { className: "mos-cuenta", "aria-live": "polite" });
  if (turnoNeg && !d.notas.some((n) => n.id === turnoNeg.id && !n.hecha)) turnoNeg = null;
  let paga = 0;
  const poner = (id, n) => { n > 0 ? cuentaNeg.set(id, Math.min(9999, Math.round(n * 1000) / 1000)) : cuentaNeg.delete(id); paga = 0; pintar(); };
  const cobrar = (como) => intentar(async () => {
    const lista = [...cuentaNeg].map(([id, n]) => ({ id, n }));
    let quien = turnoNeg?.quien || "";
    if (como === "fiado") {
      const r = await dialogo({ titulo: "¿A quién se lo fiás?", aceptar: "Anotar", campos: [{ id: "quien", etiqueta: "Nombre", valor: quien, ejemplo: "Ana", lista: d.contactos.map((c) => c.nombre) }] });
      if (!r) return;
      if (!(quien = r.quien.trim())) return aviso("Poné el nombre, así Timai te lo recuerda.", "alerta");
    }
    const r = await post("/api/negocio/vender", { lista, medio: como === "fiado" ? "" : como, contacto: quien, fiado: como === "fiado" });
    const turno = turnoNeg?.id;
    turnoNeg = null;
    if (turno) await post("/api/negocio/nota", { id: turno, hecha: true });
    cuentaNeg.clear(); buscaNeg = ""; paga = 0; recienNeg = false; hechoNeg = { texto: r.texto, ids: r.ids, turno, recibo: { l: lista.map(({ id, n }) => { const p = con.find((x) => x.id === id); return `${cuantoNeg(n)} ${p.nombre}`; }), monto: r.total, contacto: quien, medio: como === "fiado" ? "" : como, fiado: como === "fiado" }, hasta: Date.now() + 12000 };
    recargar();
  });
  const pintar = () => {
    const q = sinTildes(buscaNeg.trim()), ven = con.filter((p) => !q || sinTildes(p.nombre).includes(q));
    fichas.replaceChildren(...ven.slice(0, q ? 24 : 12).map((p) => {
      const n = cuentaNeg.get(p.id) || 0;
      return el("button", { type: "button", className: `mos-ficha${n ? " puesta" : ""}`, "aria-label": `Sumar ${p.nombre}, ${precioDe(p, M)}${n ? `. Van ${cuantoNeg(n)}` : ""}`, onclick: () => { poner(p.id, n + 1); fichas.children[ven.indexOf(p)]?.focus({ preventScroll: true }); } },
        el("b", { textContent: p.nombre }), el("span", { textContent: precioDe(p, M) }), n ? el("i", { textContent: cuantoNeg(n) }) : null, p.stock != null && p.stock <= (p.minimo || 0) ? el("small", { textContent: p.stock > 0 ? `Quedan ${cuantoNeg(p.stock)}` : "No queda" }) : null);
    }), ...(ven.length ? [] : [el("p", { className: "tenue", textContent: "No hay ninguno con ese nombre." })]));
    const l = [...cuentaNeg].map(([id, n]) => [con.find((p) => p.id === id), n]), total = l.reduce((s, [p, n]) => s + valeNeg(p, n), 0);
    if (!l.length) {
      if (hechoNeg && Date.now() < hechoNeg.hasta) {
        const h = hechoNeg;
        return cuenta.replaceChildren(el("p", { className: "mos-hecho" }, icono("tilde", 18), el("span", { textContent: h.texto })), h.recibo && !h.recibo.fiado ? boton("Mandar recibo", () => recibo(d, { tipo: "venta", id: h.ids[0], que: h.recibo.l.join(", "), monto: h.recibo.monto, contacto: h.recibo.contacto, medio: h.recibo.medio, fecha: d.hoy }), { ico: "enviar", clase: "btn chico" }) : "", boton("Deshacer", () => intentar(async () => { for (const id of h.ids) await post("/api/negocio/borrar", { id }); if (h.turno) await post("/api/negocio/nota", { id: h.turno, hecha: false }); hechoNeg = null; aviso("Listo, la saqué.", "ok"); recargar(); }), { ico: "deshacer", clase: "btn chico" }));
      }
      if (turnoNeg) return cuenta.replaceChildren(el("p", { className: "mos-turno" }, el("span", { textContent: turnoNeg.quien ? `¿Qué se hizo ${turnoNeg.quien}? Tocalo y cobrá.` : "¿Qué se hizo? Tocalo y cobrá." }), boton("Dejarlo", () => { turnoNeg = null; pintar(); }, { clase: "btn chico" })));
      return cuenta.replaceChildren(el("p", { className: "tenue", textContent: recienNeg && !d.movimientos.length ? "¡Ya está tu caja! Probá: tocá algo que hayas vendido hoy." : "Tocá lo que vendiste y cobrá." }));
    }
    const billetes = M === "$" ? billetesPara(total) : [];
    cuenta.replaceChildren(turnoNeg?.quien ? el("p", { className: "tenue", textContent: `Para ${turnoNeg.quien}` }) : "", el("ul", {}, l.map(([p, n]) => el("li", {}, el("span", { textContent: p.nombre }), botonIcono("menos", `Sacar un ${p.nombre}`, () => poner(p.id, n - 1)),
      el("input", { value: cuantoNeg(n), inputMode: "decimal", "aria-label": `Cuántos ${p.nombre}`, onchange: (e) => { const v = +e.target.value.replace(",", "."); v >= 0 ? poner(p.id, v) : pintar(); } }), botonIcono("mas", `Sumar un ${p.nombre}`, () => poner(p.id, n + 1)), el("b", { textContent: S(valeNeg(p, n)) })))),
    el("div", { className: "mos-total" }, el("span", { textContent: "Total" }), el("strong", { textContent: S(total) }), boton("Vaciar", () => { cuentaNeg.clear(); turnoNeg = null; pintar(); }, { clase: "btn chico" })),
    billetes.length ? el("div", { className: "mos-vuelto" }, el("span", { className: "tenue", textContent: paga ? "Paga con" : "¿Con cuánto paga?" }), ...billetes.map((b) => el("button", { type: "button", className: "ficha", textContent: S(b), "aria-pressed": String(paga === b), onclick: () => { paga = paga === b ? 0 : b; pintar(); } })), paga ? el("b", { textContent: `Vuelto: ${S(paga - total)}` }) : null) : "",
    el("div", { className: "mos-cobrar" }, boton("Efectivo", () => cobrar("efectivo"), { clase: "btn primario" }), boton("Transferencia", () => cobrar("transferencia")), boton("Tarjeta", () => cobrar("tarjeta")), boton("Mercado Pago", () => cobrar("mercado pago")), boton("Fiado", () => cobrar("fiado"))));
  };
  const buscar = con.length > 12 ? el("input", { className: "mos-buscar", type: "search", value: buscaNeg, placeholder: `Buscar en ${con.length} productos`, "aria-label": "Buscar un producto", oninput: (e) => { buscaNeg = e.target.value; pintar(); } }) : null;
  pintar();
  return el("section", { className: "tarjeta mostrador" }, el("div", { className: "mos-cabeza" }, el("h2", { textContent: "Vender" }), buscar, el("a", { className: "btn chico", href: "#/negocio/productos", textContent: "Cambiar precios" })), fichas, cuenta);
}
let hechoNeg = null;

// El número grande sube hasta el nuevo cuando entra una venta: se ve que quedó anotada.
let hoyNeg = null;
function subirNeg(caja, valor, M) {
  const b = $("strong", caja), de = hoyNeg; hoyNeg = valor;
  if (de == null || valor <= de || matchMedia("(prefers-reduced-motion: reduce)").matches) return caja;
  const t0 = performance.now(), paso = (t) => { const k = Math.min(1, (t - t0) / 600); b.textContent = plataNeg(k < 1 ? Math.round((de + (valor - de) * (1 - (1 - k) ** 3)) / 100) * 100 : valor, M); if (k < 1) requestAnimationFrame(paso); };
  requestAnimationFrame(paso); caja.classList.add("subio");
  return caja;
}
