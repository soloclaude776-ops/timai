"use strict";
// Contar la plata de la caja: por billetes o directo el total, y si no da lo dice.

const BILLETES = [2000, 1000, 500, 200, 100, 50, 20];
const sumaBilletes = (cuantos, monedas = 0) => BILLETES.reduce((s, b, i) => s + b * 100 * (Math.floor(+cuantos[i]) > 0 ? Math.floor(+cuantos[i]) : 0), 0) + monedas;

function contarCaja(d, recargar) {
  const M = d.config.moneda, e = d.efectivo, S = (n) => plataNeg(n, M);
  const total = el("input", { inputMode: "decimal", autocomplete: "off", placeholder: "5400", oninput: () => ver() });
  const monedas = el("input", { inputMode: "decimal", autocomplete: "off", placeholder: "0", oninput: () => sumar() }), filas = BILLETES.map(() => el("input", { type: "number", min: 0, max: 9999, step: 1, placeholder: "0", oninput: () => sumar() }));
  const sumar = () => { const n = sumaBilletes(filas.map((f) => f.value), Math.max(centesimosDe(monedas.value), 0)); total.value = n ? String(n / 100).replace(".", ",") : ""; ver(); };
  const dice = el("p", { className: "tenue", "aria-live": "polite" }), ajuste = el("input", { type: "checkbox" }), textoAjuste = el("span"), bloque = el("label", { className: "eti-tilde", hidden: true }, ajuste, textoAjuste);
  const monto = () => (/^\s*\$?\s*0+([.,]0+)?\s*$/.test(total.value) ? 0 : centesimosDe(total.value) || null);
  const ver = () => {
    const n = monto(), falta = e && n !== null ? e.hay - n : 0;
    dice.textContent = !e ? "Es la primera vez. Desde acá Timai lleva la cuenta con lo que anotes en efectivo." : `${n === null ? "Según lo anotado" : falta > 0 ? `Faltan ${S(falta)}. Según lo anotado` : falta < 0 ? `Sobran ${S(-falta)}. Según lo anotado` : "Da justo. Según lo anotado"} tendría que haber ${S(e.hay)}.`;
    bloque.hidden = !falta; textoAjuste.textContent = falta > 0 ? `Anotar los ${S(falta)} que faltan como gasto` : `Anotar los ${S(-falta)} que sobran como venta`;
  };
  const caja = el("dialog", { className: "cuadro" }), cerrar = () => { caja.close(); caja.remove(); };
  const guardar = () => intentar(async () => {
    const n = monto(); if (n === null) { aviso("Poné cuánta plata contaste.", "alerta"); return total.focus(); }
    const r = await post("/api/negocio/contar-caja", { monto: n / 100, ajustar: ajuste.checked && !bloque.hidden }); cerrar(); aviso(r.texto, "ok"); recargar?.();
  });
  caja.append(marcoNeg(el("h2", { textContent: "Contar la caja" }), el("label", { className: "campo" }, el("span", { textContent: "¿Cuánta plata hay?" }), total), dice, bloque,
    el("details", { className: "caja-billetes" }, el("summary", { textContent: "Contar por billetes" }), el("div", { className: "caja-filas" }, BILLETES.map((b, i) => el("label", {}, el("span", { textContent: S(b * 100) }), filas[i])), el("label", {}, el("span", { textContent: "Monedas, en total" }), monedas))),
    el("div", { className: "fila final" }, boton("Cancelar", cerrar), boton("Guardar", guardar, { clase: "btn primario" }))));
  caja.addEventListener("cancel", (x) => { x.preventDefault(); cerrar(); }); caja.addEventListener("keydown", (x) => { if (x.key === "Enter" && x.target.tagName === "INPUT") { x.preventDefault(); guardar(); } });
  document.body.append(caja); ver(); caja.showModal(); total.focus();
}
const diaCaja = (dia, hoy) => (dia === hoy ? "hoy" : `el ${+dia.slice(8)}/${+dia.slice(5, 7)}`);
const cifraCaja = (d) => cifra("En la caja", plataNeg(d.efectivo.hay, d.config.moneda), `Contada ${diaCaja(d.efectivo.dia, d.hoy)}, más lo anotado en efectivo`, d.efectivo.hay < 0 ? "mal" : "");
