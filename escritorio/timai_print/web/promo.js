"use strict";
// Armar una promo: las cuentas las hace esto, no la IA.

/** lista: [{nombre, precio, costo, n}] en centésimos; precio: lo que se cobra por todo. */
function cuentaPromo(lista, precio) {
  const suma = (k) => lista.reduce((s, x) => s + Math.round((x[k] || 0) * x.n), 0), sinPrecio = lista.filter((x) => !x.precio).map((x) => x.nombre), sinCosto = lista.filter((x) => !x.costo).map((x) => x.nombre);
  const suelto = suma("precio"), costo = suma("costo");
  return { suelto, costo, sinPrecio, sinCosto, ahorra: suelto - precio, porciento: suelto && !sinPrecio.length ? Math.round((suelto - precio) * 100 / suelto) : null, gana: sinCosto.length ? null : precio - costo };
}
/** Descuento redondeado a 10 pesos para abajo, así queda un precio lindo de decir. */
const precioConDescuento = (suelto, por) => { const p = suelto * (100 - por) / 100; return p >= 10000 ? Math.floor(p / 1000) * 1000 : Math.round(p); };
const nombrePromo = (lista) => lista.map((x) => (x.n === 1 ? x.nombre : `${cuantoNeg(x.n)} × ${x.nombre}`)).join(" + ");

function armarPromo(d) {
  const M = d.config.moneda, S = (c) => plataNeg(c, M), buenos = d.productos.filter((p) => p.precio);
  if (!buenos.length) { aviso("Primero cargá tus productos con su precio.", "alerta"); return ir("#/negocio/productos"); }
  const filas = el("div", { className: "neg-items" }), precio = el("input", { inputMode: "decimal", placeholder: "Precio de la promo", "aria-label": "Precio de la promo" }), cuenta = el("div", { className: "promo-cuenta", "aria-live": "polite" });
  const num = (t) => { const x = t.trim(); return /^\d{1,3}([.,]\d{3})+$/.test(x) ? +x.replace(/[.,]/g, "") : +(x.replace(/\.(?=\d{3}(\D|$))/g, "").replace(",", ".")) || 0; };
  const leer = () => { const m = new Map(); for (const f of filas.children) { const p = buenos.find((x) => String(x.id) === $("select", f).value), n = num($("input", f).value); if (p && n > 0) m.set(p.id, { nombre: p.nombre, precio: p.precio, costo: p.costo, n: (m.get(p.id)?.n || 0) + n }); } return [...m.values()]; };
  const cobra = () => Math.round(num(precio.value) * 100);
  const renglon = (t, v, clase = "") => el("div", { className: clase }, el("span", { textContent: t }), el("strong", { textContent: v }));
  const pintar = () => {
    const l = leer(), c = cobra(), r = cuentaPromo(l, c), nombres = r.sinCosto.map((x) => `«${x}»`).join(", ");
    if (!l.length) return cuenta.replaceChildren(el("p", { className: "tenue", textContent: "Elegí qué lleva la promo." }));
    cuenta.replaceChildren(...[renglon("Por separado", S(r.suelto)),
      c ? renglon(r.ahorra >= 0 ? "Tu cliente ahorra" : "Sale más caro que por separado", `${S(Math.abs(r.ahorra))}${r.ahorra > 0 ? ` (${r.porciento}%)` : ""}`, r.ahorra <= 0 ? "mal" : "") : null,
      r.sinCosto.length ? null : renglon("Te cuesta", S(r.costo)), c && r.gana != null ? renglon(r.gana > 0 ? "Te queda" : r.gana ? "Perdés" : "No te queda nada", S(Math.abs(r.gana)), r.gana > 0 ? "bien" : "mal") : null,
      r.sinCosto.length ? el("p", { className: "tenue", textContent: `Para saber si te conviene, cargá en Productos cuánto te cuesta ${nombres}.` }) : null].filter(Boolean));
  };
  const agregar = (id) => {
    const s = el("select", { "aria-label": "Producto" }, buenos.map((p) => el("option", { value: p.id, textContent: `${p.nombre} (${S(p.precio)})` }))), n = el("input", { value: "1", inputMode: "decimal", "aria-label": "Cantidad" });
    if (id) s.value = id;
    const f = el("div", { className: "neg-item promo-item", oninput: pintar, onchange: pintar }, s, n, botonIcono("cerrar", "Sacar", () => { f.remove(); pintar(); }));
    filas.append(f); pintar(); return s;
  };
  const poner = (c) => { precio.value = montoCampo(c); pintar(); };
  const rapido = (t, f) => el("button", { type: "button", className: "ficha", textContent: t, onclick: () => { const l = leer(); if (!l.length) return aviso("Elegí qué lleva la promo.", "alerta"); f(l); } });
  const llevaPaga = (lleva, paga) => (l) => { if (l.length !== 1) return aviso(`El ${lleva}x${paga} es con un solo producto.`, "alerta"); filas.replaceChildren(); const p = buenos.find((x) => x.nombre === l[0].nombre); agregar(p.id); $("input", filas).value = lleva; poner(p.precio * paga); };
  const menos = (por) => (l) => poner(precioConDescuento(cuentaPromo(l, 0).suelto, por));
  precio.oninput = pintar;
  const lista = () => { const l = leer(); if (!l.length || !cobra()) { aviso(l.length ? "Ponele un precio a la promo." : "Elegí qué lleva la promo.", "alerta"); return null; } return l; };
  const caja = el("dialog", { className: "cuadro ancho" }), cerrar = () => { caja.close(); caja.remove(); }, ahorro = (l) => { const a = cuentaPromo(l, cobra()).ahorra; return a > 0 ? `Por separado sale ${S(a + cobra())}` : ""; };
  caja.append(marcoNeg(el("h2", { textContent: "Armar una promo" }), filas, el("div", { className: "fila" }, boton("Otra cosa", () => agregar().focus(), { ico: "mas", clase: "btn chico" })), el("div", { className: "ideas izquierda" }, rapido("2x1", llevaPaga(2, 1)), rapido("3x2", llevaPaga(3, 2)), rapido("10% menos", menos(10)), rapido("20% menos", menos(20))),
    el("label", { className: "campo" }, el("span", { textContent: "¿A cuánto la vendés?" }), precio), cuenta,
    el("div", { className: "fila final" }, boton("Cerrar", cerrar), boton("Escribir el post", () => { const l = lista(); if (l) { cerrar(); alChat(`Escribime un post corto y con gracia para esta promo: ${nombrePromo(l)} a ${S(cobra())}. ${ahorro(l) ? `${ahorro(l)}. ` : ""}No cambies los números.`); } }, { ico: "chispa" }),
      boton("Hacer la imagen", () => { const l = lista(); if (l) { cerrar(); placaRedes(d, { titulo: nombrePromo(l), precio: S(cobra()), bajada: ahorro(l) }); } }, { ico: "imagen", clase: "btn primario" }))));
  caja.addEventListener("cancel", (e) => { e.preventDefault(); cerrar(); });
  document.body.append(caja); agregar(); caja.showModal();
}
