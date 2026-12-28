"use strict";
// La semana del negocio, día por día: turnos, entregas, quién quedó en pagar y qué vence. Se arma con lo que ya está anotado en la PC.

const diaISO = (f) => `${f.getFullYear()}-${String(f.getMonth() + 1).padStart(2, "0")}-${String(f.getDate()).padStart(2, "0")}`;
const sumarDias = (iso, n) => { const [a, m, d] = iso.split("-").map(Number); return diaISO(new Date(a, m - 1, d + n)); };
const lunesDe = (iso) => { const [a, m, d] = iso.split("-").map(Number); return sumarDias(iso, -((new Date(a, m - 1, d).getDay() + 6) % 7)); };

/** ¿Cumple ese día? El 29 de febrero se festeja el 28 si ese año no tiene 29. */
const esCumple = (c, dia) => !!c.cumple && (c.cumple === dia.slice(5) || (c.cumple === "02-29" && dia.slice(5) === "02-28" && new Date(+dia.slice(0, 4), 2, 0).getDate() === 28));

/** d: lo de /api/negocio. Devuelve {dias: [{dia, cosas}], antes}: cada cosa es {clase, texto, hora, tarde, nota|contacto|fijo}. */
function agendaDe(d, lunes) {
  const M = d.config.moneda, dias = Array.from({ length: 7 }, (_, i) => ({ dia: sumarDias(lunes, i), cosas: [] })), antes = [], fin = dias[6].dia, esta = lunes <= d.hoy && d.hoy <= fin;
  const poner = (dia, cosa) => {
    cosa.tarde = !cosa.hecha && dia < d.hoy;
    const lugar = dias.find((x) => x.dia === dia);
    if (lugar) lugar.cosas.push(cosa); else if (esta && dia < lunes && !cosa.hecha) antes.push({ ...cosa, dia });
  };
  for (const n of d.notas) if (n.para) poner(n.para, { clase: "nota", texto: n.texto.replace(/:\n• /g, ": ").replace(/\n• /g, ", ").replace(/\n+/g, " "), hora: n.hora || "", hecha: !!n.hecha, nota: n });
  for (const c of d.contactos) for (const x of c.cobrar_dicho ? [] : c.cuotas || []) poner(x.fecha, { clase: "cobrar", texto: `${c.nombre} te paga ${plataNeg(x.monto, M)} (cuota ${x.n} de ${x.de})`, hora: "", contacto: c });
  for (const c of d.contactos) if (c.cobrar && c.me_debe > 0 && (c.cobrar_dicho || !(c.cuotas || []).length)) poner(c.cobrar, { clase: "cobrar", texto: `${c.nombre} te paga ${plataNeg(c.me_debe, M)}`, hora: "", contacto: c });
  for (const x of dias) for (const c of d.contactos) if (esCumple(c, x.dia)) x.cosas.push({ clase: "cumple", texto: `Cumple años ${c.nombre}`, hora: "", contacto: c });
  const cuenta = (t) => t.slice(0, 4) * 12 + +t.slice(5, 7), toca = (f, mes) => {   // las compras en cuotas terminan: en qué meses que vienen todavía hay una
    const k = cuenta(mes) - Math.max(cuenta(d.hoy), f.desde ? cuenta(f.desde) - 1 : 0);
    return k > 0 && k <= f.cuotas - f.pagas - (!f.pagado && !f.espera ? 1 : 0);
  };
  for (const { dia } of dias) {
    const [a, m, n] = dia.split("-").map(Number), ultimo = new Date(a, m, 0).getDate(), mes = dia.slice(0, 7), este = d.hoy.slice(0, 7);
    if (mes < este) continue;   // de los meses que pasaron no se sabe si se pagó
    for (const f of d.fijos) if (f.dia && Math.min(f.dia, ultimo) === n && (mes > este ? !f.cuotas || toca(f, mes) : f.pagado || f.vence)) poner(dia, { clase: "vence", texto: `Vence ${f.que}: ${plataNeg(f.monto, M)}`, hora: "", hecha: mes === este && f.pagado, fijo: f });
  }
  const orden = (x, y) => (x.hora || "99").localeCompare(y.hora || "99");
  dias.forEach((x) => x.cosas.sort(orden));
  return { dias, antes: antes.sort((x, y) => x.dia.localeCompare(y.dia)) };
}

const fechaLarga = (iso, forma) => { const [a, m, d] = iso.split("-").map(Number); return new Date(a, m - 1, d).toLocaleDateString("es-UY", forma); };
const tituloSemana = (lunes) => { const fin = sumarDias(lunes, 6), igual = lunes.slice(0, 7) === fin.slice(0, 7); return `${fechaLarga(lunes, igual ? { day: "numeric" } : { day: "numeric", month: "long" })} al ${fechaLarga(fin, { day: "numeric", month: "long" })}`; };

function imprimirSemana(d, lunes) {
  const e = escaparNeg, s = agendaDe(d, lunes);
  imprimirHoja("Semana", `h1{font-size:22px;margin:0 0 2px}p{margin:0 0 16px;color:#555}section{display:flex;gap:18px;border-top:1px solid #bbb;padding:10px 0;min-height:84px;break-inside:avoid}h2{font-size:15px;margin:0;width:110px;flex:none}h2 small{display:block;font-weight:400;color:#555}ul{list-style:none;margin:0;padding:0;flex:1}li{padding:2px 0}li b{display:inline-block;min-width:48px}.h{text-decoration:line-through;color:#777}`,
    `<h1>${e(d.config.nombre || "Mi semana")}</h1><p>Semana del ${e(tituloSemana(lunes))}</p>${s.dias.map((x) => `<section><h2>${e(fechaLarga(x.dia, { weekday: "long" }))}<small>${e(fechaLarga(x.dia, { day: "numeric", month: "long" }))}</small></h2><ul>${x.cosas.map((c) => `<li${c.hecha ? ' class="h"' : ""}>${c.hora ? `<b>${e(c.hora)}</b>` : ""}${e(c.texto)}</li>`).join("")}</ul></section>`).join("")}`);
}

function vistaSemana(d, recargar, estado) {
  const lunes = estado.lunes ||= lunesDe(d.hoy), s = agendaDe(d, lunes), esta = lunes === lunesDe(d.hoy);
  const mover = (n) => { estado.lunes = n ? sumarDias(lunes, 7 * n) : ""; recargar(); };
  const pasarA = (n, dia) => intentar(async () => { await post("/api/negocio/nota", { id: n.id, texto: n.texto, para: dia, hora: n.hora || "" }); recargar(); });
  const cosa = (c) => {
    const tarde = c.tarde ? " mal" : "", clase = `sem-cosa ${c.clase}${c.hecha ? " hecha" : ""}${tarde}`;
    if (c.nota) {
      const n = c.nota, tilde = el("input", { type: "checkbox", checked: !!n.hecha, onchange: () => intentar(async () => { await post("/api/negocio/nota", { id: n.id, hecha: tilde.checked }); recargar(); }) });
      tilde.setAttribute("aria-label", `Hecha: ${c.texto}`);
      const li = el("li", { className: clase, draggable: true, title: "Arrastrala para cambiarla de día" }, tilde, el("button", { type: "button", onclick: () => editarNota(n, recargar) }, c.hora ? el("b", { textContent: c.hora }) : null, el("span", { textContent: c.dia ? `${c.texto} (${fechaLarga(c.dia, { day: "numeric", month: "short" })})` : c.texto })));
      li.addEventListener("dragstart", (ev) => { ev.dataTransfer.setData("text/x-nota", String(n.id)); ev.dataTransfer.effectAllowed = "move"; });
      return li;
    }
    const texto = c.dia ? `${c.contacto.nombre} te iba a pagar ${plataNeg(c.contacto.me_debe, d.config.moneda)}` : c.texto;
    const dot = icono(c.hecha ? "tilde" : c.clase === "cumple" ? "corazon" : c.contacto ? "persona" : "grafico");
    return el("li", { className: clase }, dot, el("button", { type: "button", onclick: () => ir(c.contacto ? "#/negocio/personas" : "#/negocio/caja") }, el("span", { textContent: texto + (c.fijo && c.hecha ? " (pago)" : "") })));
  };
  const agregar = (dia) => intentar(async () => {
    const r = await dialogo({ titulo: `Para el ${fechaLarga(dia, { weekday: "long", day: "numeric" })}`, aceptar: "Guardar", campos: [{ id: "texto", etiqueta: "¿Qué tenés?", valor: "", ejemplo: "Turno de Ana" }, { id: "hora", etiqueta: "¿A qué hora?", tipo: "hora", valor: "", ayuda: "Opcional. Timai te avisa media hora antes." }] });
    if (r && r.texto.trim()) { await post("/api/negocio/nota", { texto: r.texto, para: dia, hora: r.hora || "" }); recargar(); }
  });
  const dia = ({ dia: cual, cosas }) => {
    const mas = botonIcono("mas", `Agregar el ${fechaLarga(cual, { weekday: "long" })}`, () => agregar(cual));
    const fila = el("section", { className: `sem-dia${cual === d.hoy ? " hoy" : ""}${cual < d.hoy ? " paso" : ""}` }, el("h3", {}, el("b", { textContent: fechaLarga(cual, { weekday: "long" }) }), el("small", { textContent: cual === d.hoy ? "Hoy" : fechaLarga(cual, { day: "numeric", month: "short" }) })), el("ul", {}, cosas.map(cosa)), mas);
    fila.addEventListener("dragover", (ev) => { if ([...ev.dataTransfer.types].includes("text/x-nota")) { ev.preventDefault(); fila.classList.add("cae"); } });
    fila.addEventListener("dragleave", (ev) => { if (!fila.contains(ev.relatedTarget)) fila.classList.remove("cae"); });
    fila.addEventListener("drop", (ev) => { ev.preventDefault(); fila.classList.remove("cae"); const n = d.notas.find((x) => String(x.id) === ev.dataTransfer.getData("text/x-nota")); if (n && n.para !== cual) pasarA(n, cual); });
    return fila;
  };
  return el("div", { className: "sem" }, el("div", { className: "neg-mes" }, botonIcono("volver", "Semana anterior", () => mover(-1)), el("h2", { textContent: tituloSemana(lunes) }), botonIcono("adelante", "Semana siguiente", () => mover(1)), esta ? null : boton("Esta semana", () => mover(0), { clase: "btn chico" }), boton("Imprimir", () => imprimirSemana(d, lunes), { ico: "archivo", clase: "btn chico" })),
    s.antes.length ? el("section", { className: "sem-dia antes" }, el("h3", {}, el("b", { textContent: "Quedó de antes" })), el("ul", {}, s.antes.map(cosa))) : null, s.dias.map(dia));
}
