"use strict";
// Qué lleva cada producto y cuánto cuesta hacerlo. Al cambiar lo que sale un ingrediente, se recalculan todos los que lo usan. No sale de la PC.

// unidad → [cómo se lee, clase, cuánto vale en la más chica de su clase]. Igual que UNIDADES en negocio.py.
const UNIDADES_NEG = { g: ["g", "peso", 1], kg: ["kg", "peso", 1000], ml: ["ml", "liquido", 1], l: ["litros", "liquido", 1000], u: ["unidades", "unidad", 1], docena: ["docenas", "unidad", 12], cm: ["cm", "largo", 1], m: ["metros", "largo", 100] };
/** «0,5», «0,500», «1.500» o «2» → número. 0 si no se entiende. */
function cantidadDe(t) {
  const x = String(t ?? "").trim();
  if (/^0[.,]\d+$/.test(x)) return +x.replace(",", ".");
  if (/^\d{1,3}([.,]\d{3})+$/.test(x)) return +x.replace(/[.,]/g, "");
  return /^\d+([.,]\d+)?$/.test(x) ? +x.replace(",", ".") : /^\d{1,3}(\.\d{3})+,\d+$/.test(x) ? +x.replace(/\./g, "").replace(",", ".") : 0;
}
/** partes: [{usa, unidad, precio (centésimos), trae, unidad_trae}] → {costo, precio, falta}. Las que no están completas no suman. */
function cuentaReceta({ partes, salen, horas = 0, hora = 0, otros = 0, por = 50 }) {
  let total = horas * hora + otros;
  const cada = partes.map((x) => {
    const a = UNIDADES_NEG[x.unidad], b = UNIDADES_NEG[x.unidad_trae];
    const v = x.usa > 0 && x.trae > 0 && a[1] === b[1] ? (x.precio * x.usa * a[2]) / (x.trae * b[2]) : 0;
    total += v; return Math.round(v);
  });
  const costo = salen > 0 ? Math.round(total / salen) : 0, justo = Math.round((costo * (100 + por)) / 100);
  return { cada, costo, precio: justo >= 10000 ? Math.ceil(justo / 1000) * 1000 : Math.ceil(justo / 100) * 100 };
}
const elegirUnidad = (valor, clase, titulo, alCambiar) => { const s = el("select", { "aria-label": titulo, onchange: alCambiar }, Object.entries(UNIDADES_NEG).filter(([, u]) => !clase || u[1] === clase).map(([k, u]) => el("option", { value: k, textContent: u[0], selected: k === valor }))); return s; };
const contarCambios = (l) => l.length && dialogo({ titulo: "Así quedaron tus productos", aceptar: "Entendido", cancelar: "", cuerpo: el("ul", {}, l.map((t) => el("li", { textContent: t }))) });

function receta(d, p, recargar) {
  const M = d.config.moneda, S = (c) => plataNeg(c, M), r = p.receta ? JSON.parse(p.receta) : null, porId = new Map(d.insumos.map((x) => [x.id, x]));
  const filas = el("div", { className: "receta" }), cuenta = el("div", { className: "promo-cuenta", "aria-live": "polite" });
  const caja0 = (t, ayuda, valor = "", ancho = "") => el("input", { inputMode: "decimal", placeholder: ayuda, value: valor, "aria-label": t, className: ancho, oninput: () => pintar() });
  const fila = (x = null, uso = null) => {
    const q = el("input", { placeholder: "Harina", "aria-label": "Qué lleva", value: x?.nombre || "", maxLength: 60, autocomplete: "off" }), usa = caja0("Cuánto usás", "500", uso ? cuantoNeg(uso[1]) : ""), sale = caja0("Cuánto te sale", "60", x ? montoCampo(x.precio) : ""), trae = caja0("Cuánto trae", "1", x ? cuantoNeg(x.trae) : "1");
    q.setAttribute("list", "neg-insumos");
    const uTrae = el("select", { "aria-label": "Medida de lo que comprás", onchange: () => pintar() }), u = elegirUnidad(uso ? uso[2] : "g", "", "Medida de lo que usás", () => { clases(); pintar(); }), vale = el("strong", {});
    const clases = (elegida) => { const c = UNIDADES_NEG[u.value][1], antes = elegida || uTrae.value, l = Object.entries(UNIDADES_NEG).filter(([, z]) => z[1] === c); uTrae.replaceChildren(...l.map(([k, z]) => el("option", { value: k, textContent: z[0] }))); uTrae.value = l.some(([k]) => k === antes) ? antes : c === "unidad" ? "u" : l.at(-1)[0]; };
    clases(x?.unidad);
    q.onchange = () => { const y = d.insumos.find((z) => llanoNeg(z.nombre) === llanoNeg(q.value)); if (y) { if (UNIDADES_NEG[u.value][1] !== UNIDADES_NEG[y.unidad][1]) u.value = { peso: "g", liquido: "ml", unidad: "u", largo: "cm" }[UNIDADES_NEG[y.unidad][1]]; clases(y.unidad); sale.value = montoCampo(y.precio); trae.value = cuantoNeg(y.trae); } pintar(); };
    const f = el("div", { className: "receta-fila" }, el("div", { className: "receta-que" }, q, vale, botonIcono("cerrar", "Sacar", () => { f.remove(); pintar(); })), el("div", { className: "receta-medidas" }, el("span", {}, "Usás ", usa, u), el("span", {}, "Comprás ", trae, uTrae, " a ", sale)));
    f.leer = () => ({ nombre: q.value.trim(), usa: cantidadDe(usa.value), unidad: u.value, precio: centesimosDe(sale.value), trae: cantidadDe(trae.value), unidad_trae: uTrae.value }); f.vale = vale; f.primero = q; f.usa = usa; f.sale = sale;
    filas.append(f); return f;
  };
  const campo = (t, n) => el("label", { className: "campo" }, el("span", { textContent: t }), n);
  const salen = caja0("¿Cuántas salen con todo eso?", "1", r ? cuantoNeg(r.salen) : "1"), horas = caja0("Horas que te lleva", "Opcional", r?.horas ? cuantoNeg(r.horas) : ""), hora = caja0("¿Cuánto vale tu hora?", "Opcional", r ? montoCampo(r.hora) : ""), otros = caja0("Otros gastos", "Envase, luz", r ? montoCampo(r.otros) : ""), por = caja0("Ganancia que querés (%)", "50", "50");
  const poner = el("input", { type: "checkbox", checked: !p.precio, onchange: () => pintar() }), ponerTexto = el("span"), ponerFila = el("label", { className: "eti-tilde" }, poner, ponerTexto);
  const datos = () => ({ partes: [...filas.children].map((f) => f.leer()), salen: cantidadDe(salen.value), horas: cantidadDe(horas.value), hora: centesimosDe(hora.value), otros: centesimosDe(otros.value), por: cantidadDe(por.value) });
  const pintar = () => {
    const x = datos(), c = cuentaReceta(x), linea = (t, v, k = "") => el("div", { className: k }, el("span", { textContent: t }), el("strong", { textContent: v }));
    [...filas.children].forEach((f, i) => { f.vale.textContent = c.cada[i] ? S(c.cada[i]) : ""; });
    const queda = poner.checked ? c.precio : p.precio;
    cuenta.replaceChildren(...(!c.costo ? [el("p", { className: "tenue", textContent: x.salen > 0 ? "Poné qué lleva y acá aparece el costo." : "Poné cuántas salen." })] : [linea("Cada una te cuesta", S(c.costo)), linea(`Con ${cuantoNeg(x.por)}% de ganancia`, S(c.precio)), queda ? linea(`Vendiéndola a ${S(queda)} te deja`, S(queda - c.costo), queda > c.costo ? "bien" : "mal") : ""]));
    ponerFila.hidden = !c.costo || c.precio === p.precio; ponerTexto.textContent = p.precio ? `Cambiar el precio: de ${S(p.precio)} a ${S(c.precio)}` : `Ponerle ${S(c.precio)} de precio`;
  };
  const caja = el("dialog", { className: "cuadro ancho" }), cerrar = () => { caja.close(); caja.remove(); };
  const guardar = () => {
    const x = datos(), l = [...filas.children].filter((f) => { const y = f.leer(); return y.nombre || y.usa || y.precio; });
    const mal = l.find((f) => { const y = f.leer(); return !y.nombre || !y.usa || !y.trae; });
    if (mal) { const y = mal.leer(); aviso(!y.nombre ? "¿Cómo se llama eso que lleva?" : !y.usa ? `¿Cuánto usás de «${y.nombre}»?` : `¿Cuánto trae lo que comprás de «${y.nombre}»?`, "alerta"); return (y.nombre ? mal.usa : mal.primero).focus(); }
    return intentar(async () => {
      const c = cuentaReceta(x), partes = l.map((f) => { const y = f.leer(); return { ...y, precio: y.precio / 100 }; });
      const t = await post("/api/negocio/receta", { producto: p.id, partes, salen: x.salen, horas: x.horas, hora: x.hora / 100, otros: x.otros / 100, ...(poner.checked && !ponerFila.hidden ? { precio: c.precio / 100 } : {}) });
      cerrar(); aviso("Guardado.", "ok"); recargar(); const otras = t.cambios.filter((q) => !q.startsWith(`${p.nombre}:`)); if (otras.length) contarCambios(otras);
    });
  };
  caja.append(marcoNeg(el("h2", { textContent: `Qué lleva: ${p.nombre}` }), el("datalist", { id: "neg-insumos" }, d.insumos.map((x) => el("option", { value: x.nombre }))), filas,
    el("div", { className: "fila" }, boton("Otra cosa", () => { fila().primero.focus(); pintar(); }, { ico: "mas", clase: "btn chico" })),
    el("div", { className: "precio-campos" }, campo("¿Cuántas salen con todo eso?", salen), campo("Horas que te lleva", horas), campo("¿Cuánto vale tu hora?", hora), campo("Otros gastos", otros), campo("Ganancia que querés (%)", por)), cuenta, ponerFila,
    el("div", { className: "fila final" }, boton("Cerrar", cerrar), boton("Guardar", guardar, { ico: "tilde", clase: "btn primario" }))));
  caja.addEventListener("cancel", (e) => { e.preventDefault(); cerrar(); });
  document.body.append(caja); if (r?.partes.length) r.partes.forEach((u) => fila(porId.get(u[0]), u)); else fila(); pintar(); caja.showModal(); if (!r) filas.firstElementChild.primero.focus();
}

async function formInsumo(x, recargar) {
  const r = await dialogo({ titulo: x.nombre, texto: "Si cambia lo que sale, Timai recalcula todo lo que lo lleva.", aceptar: "Guardar", campos: [{ id: "precio", etiqueta: "¿Cuánto te sale?", tipo: "numero", valor: montoCampo(x.precio) }, { id: "trae", etiqueta: "¿Cuánto trae?", tipo: "numero", valor: cuantoNeg(x.trae) }, { id: "unidad", etiqueta: "Medida", tipo: "elegir", valor: x.unidad, opciones: Object.entries(UNIDADES_NEG).filter(([, u]) => u[1] === UNIDADES_NEG[x.unidad][1]).map(([k, u]) => [k, u[0]]) }] });
  if (r) await intentar(async () => { const t = await post("/api/negocio/insumo", { id: x.id, nombre: x.nombre, precio: centesimosDe(r.precio) / 100, trae: cantidadDe(r.trae), unidad: r.unidad }); recargar(); if (t.cambios.length) await contarCambios(t.cambios); else aviso("Guardado.", "ok"); });
}
const medidaCorta = (x) => `${cuantoNeg(x.trae)} ${x.trae === 1 ? { l: "litro", u: "unidad", docena: "docena", m: "metro" }[x.unidad] || UNIDADES_NEG[x.unidad][0] : UNIDADES_NEG[x.unidad][0]}`;
function listaInsumos(d, recargar) {
  if (!d.insumos.length) return null;
  const cuantos = (id) => d.productos.filter((p) => p.receta && JSON.parse(p.receta).partes.some((u) => u[0] === id)).length;
  return el("section", { className: "tarjeta" }, el("div", { className: "tarjeta-cab" }, el("h2", { textContent: "Lo que comprás para hacerlos" })), el("ul", { className: "lista neg-lista" }, d.insumos.map((x) => {
    const n = cuantos(x.id);
    return el("li", {}, el("button", { type: "button", className: "neg-persona", onclick: () => formInsumo(x, recargar) }, el("b", { textContent: x.nombre }), el("small", { className: "tenue", textContent: n ? `Lo lleva${n === 1 ? " 1 producto" : `n ${n} productos`}` : "No lo lleva ningún producto" })), el("strong", { textContent: `${x.precio ? plataNeg(x.precio, d.config.moneda) : "Sin precio"} · ${medidaCorta(x)}` }), n ? null : botonIcono("tacho", `Borrar ${x.nombre}`, () => borrarNeg(`¿Borro «${x.nombre}»?`, "", "borrar-insumo", x.id, recargar)));
  })));
}
