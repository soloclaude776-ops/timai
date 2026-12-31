"use strict";
// La caja del celular (timaitec.com/caja) y Mi negocio, juntas: los precios van por QR y las ventas vuelven en un archivo. Nada pasa por un servidor.

const CAJA_CEL = "https://timaitec.com/caja#p=";
/** Los precios en uno o más enlaces que entran en un QR. Lo que va después de # no se manda a ningún lado. */
function enlacesPrecios(productos, tope = 150) {
  const uno = (p) => `${encodeURIComponent(p.nombre.slice(0, 60).replace(/~/g, "-")).replace(/%20/g, "+")}~${p.precio / 100}`, salen = [];
  let va = "";
  for (const p of productos.filter((x) => x.precio > 0)) {
    const t = uno(p);
    if (CAJA_CEL.length + t.length > tope) continue;   // un nombre larguísimo no entra solo en un QR: va en el enlace completo
    if (va && CAJA_CEL.length + va.length + 1 + t.length > tope) { salen.push(CAJA_CEL + va); va = ""; }
    va += (va ? "~" : "") + t;
  }
  return va ? [...salen, CAJA_CEL + va] : salen;
}

function celularNeg(d, recargar) {
  const caja = el("dialog", { className: "cuadro" }), cerrar = () => { caja.close(); caja.remove(); }, elegir = el("input", { type: "file", accept: ".json,application/json", hidden: true });
  const con = d.productos.filter((p) => p.precio), qrs = enlacesPrecios(con), lienzo = el("canvas", { width: 520, height: 520, className: "cel-qr" }), cual = el("p", { className: "tenue" });
  let i = 0;
  const mostrar = () => {
    const m = qrs.length ? codigoQR(qrs[i]) : codigoQR("https://timaitec.com/caja");
    dibujarQR(lienzo.getContext("2d"), m, 0, 0, 520);
    lienzo.setAttribute("role", "img"); lienzo.setAttribute("aria-label", "Código QR para abrir la caja en el celular");
    cual.textContent = qrs.length > 1 ? `Código ${i + 1} de ${qrs.length}. Escanealos todos, uno por uno.` : "";
  };
  const estado = el("p", { role: "status" });
  elegir.onchange = () => intentar(async () => {
    const f = elegir.files[0]; elegir.value = "";
    if (!f) return;
    if (f.size > 30e6) throw new Error("Ese archivo es demasiado grande para ser la caja del celular.");
    const r = await post("/api/negocio/traer", { texto: await f.text() });
    tomarFoto(await api("/api/estado")); recargar();
    estado.replaceChildren(el("span", { textContent: `${r.texto} ` }), r.lote ? boton("Deshacer", () => intentar(async () => { await post("/api/negocio/destraer", { lote: r.lote }); estado.textContent = "Listo, saqué esas anotaciones."; recargar(); }), { ico: "deshacer", clase: "btn chico" }) : "");
  });
  mostrar();
  caja.append(marcoNeg(el("h2", { textContent: "Tu caja también en el celular" }),
    el("p", { className: "tenue", textContent: "Para vender en una feria, en el reparto o lejos de la PC. Anda sin internet." }),
    el("h3", { textContent: con.length ? "1. Llevate tus precios" : "1. Abrila en el celular" }), el("p", { textContent: "Apuntá con la cámara del celular." }), lienzo, cual,
    el("div", { className: "fila" }, qrs.length > 1 ? boton("El que sigue", () => { i = (i + 1) % qrs.length; mostrar(); }, { clase: "btn chico" }) : "", boton("Copiar el enlace", () => copiar(con.length ? enlacesPrecios(con, 1e6)[0] : "https://timaitec.com/caja"), { ico: "copiar", clase: "btn chico" })),
    el("h3", { textContent: "2. Traé lo que vendiste" }), el("p", { textContent: "En el celular tocá Opciones y «Pasar a la PC». Mandate ese archivo y elegilo acá. Podés traerlo todas las veces que quieras: lo repetido no se suma." }), elegir, estado,
    el("div", { className: "fila final" }, boton("Cerrar", cerrar), boton("Elegir el archivo", () => elegir.click(), { ico: "archivo", clase: "btn primario" }))));
  caja.addEventListener("cancel", (e) => { e.preventDefault(); cerrar(); });
  document.body.append(caja); caja.showModal();
}
