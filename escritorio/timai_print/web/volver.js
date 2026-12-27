"use strict";
// Clientes que hace rato no compran: qué llevaban y un mensaje para cada uno. No pasa por la IA: los nombres no salen de la PC.
const saludoVolver = (q) => `¡Hola ${q.nombre.split(" ")[0]}! ¿Cómo andás?`;
const enMinuscula = (t) => (/^\p{Lu}\p{Ll}/u.test(t) || /^\p{Lu} /u.test(t) ? t[0].toLowerCase() + t.slice(1) : t);
const deSiempre = (q) => enMinuscula(q.que || "");
const sinPunto = (t) => enMinuscula(t.trim().replace(/[.!\s]+$/, ""));
const TONOS_VOLVER = {
  "Saludar": (q) => `${saludoVolver(q)} Hace un tiempo que no te veo por acá.${q.que ? ` Todavía me acuerdo de lo que llevabas: ${deSiempre(q)}. Si querés, te preparo.` : " Cuando quieras, estoy a las órdenes."}`,
  "Contar algo nuevo": (q, dato) => `${saludoVolver(q)} ${dato ? `Tengo algo nuevo: ${sinPunto(dato)}.` : "Tengo cosas nuevas."} ${q.que ? `Como te gustaba lo de siempre (${deSiempre(q)}), pensé en vos.` : "Me acordé de vos."} ¿Te cuento?`,
  "Hacer un regalo": (q, dato) => `${saludoVolver(q)} Hace un tiempo que no te veo por acá. En tu próxima compra te regalo ${dato ? sinPunto(dato) : "una sorpresa"}. ¿Te preparo ${q.que ? `lo de siempre (${deSiempre(q)})` : "algo"}?`,
};
const mensajesVolver = (q, dato = "") => Object.fromEntries(Object.entries(TONOS_VOLVER).map(([k, f]) => [k, f(q, dato)]));
const volverA = (q) => mensajePara(`Escribirle a ${q.nombre}`, q.telefono, mensajesVolver(q));
const hacetiempo = (dias) => (dias < 60 ? `${dias} días` : `${Math.round(dias / 30)} meses`);

function traerlos(d) {
  return intentar(async () => {
    const { volver } = await api("/api/negocio/volver"), M = d.config.moneda;
    const caja = el("dialog", { className: "cuadro ancho" }), cerrar = () => { caja.close(); caja.remove(); };
    const tonos = el("div", { className: "opciones" }), dato = el("input", { type: "text", maxLength: 120, autocomplete: "off" }), nombreDato = el("span"), cajaDato = el("label", { className: "campo" }, nombreDato, dato);
    let tono = "Saludar";
    const elegir = (k) => {
      if (k !== tono) dato.value = "";
      tono = k; for (const b of tonos.children) b.setAttribute("aria-pressed", String(b.textContent === k));
      cajaDato.hidden = k === "Saludar"; nombreDato.textContent = k === "Hacer un regalo" ? "¿Qué les regalás?" : "¿Qué tenés de nuevo?"; dato.placeholder = k === "Hacer un regalo" ? "Un café" : "Budín de naranja";
    };
    Object.keys(TONOS_VOLVER).forEach((k) => tonos.append(el("button", { type: "button", textContent: k, onclick: () => elegir(k) })));
    elegir(tono);
    const fila = (q) => {
      const b = boton("Escribirle", () => { const t = mensajesVolver(q, dato.value.trim()); mensajePara(`Escribirle a ${q.nombre}`, q.telefono, { [tono]: t[tono] }); b.lastChild.textContent = "Escribirle otra vez"; }, { clase: "btn chico" });
      return el("li", {}, el("div", { className: "neg-persona" }, el("b", { textContent: q.nombre }), el("small", { className: "tenue", textContent: [`Hace ${hacetiempo(q.dias)}`, q.que ? `Llevaba ${deSiempre(q)}` : "", q.me_debe > 0 ? `Te debe ${plataNeg(q.me_debe, M)}` : "", q.telefono ? "" : "Sin teléfono"].filter(Boolean).join(" · ") })), b);
    };
    caja.append(marcoNeg(el("h2", { textContent: "Traelos de vuelta" }),
      volver.length ? el("p", { className: "tenue", textContent: `${volver.length === 1 ? "Esta persona te compró" : "Estas personas te compraron"} y hace un mes o más que no ${volver.length === 1 ? "vuelve" : "vuelven"}. Elegí qué decirles y Timai arma un mensaje para cada una.` }) : el("p", { className: "tenue", textContent: "Por ahora no hay nadie: hace falta anotar ventas a nombre de alguien y que pase un mes sin que vuelva. Por ejemplo: «le vendí 2 tortas a Ana»." }),
      volver.length ? [tonos, cajaDato, el("ul", { className: "lista neg-lista volver-lista" }, volver.map(fila))] : null,
      el("div", { className: "fila final" }, boton("Cerrar", cerrar, { clase: "btn primario" }))));
    caja.addEventListener("cancel", (e) => { e.preventDefault(); cerrar(); });
    document.body.append(caja); caja.showModal();
  });
}
