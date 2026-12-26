"use strict";
// Qué publico esta semana: tres publicaciones con los productos del negocio, sin IA. Lo que Timai no sabe queda entre corchetes: no inventa.
// p: un producto, q: otro, P: su precio, n: el negocio, f: la fecha que viene, c: cuándo cae.
const PUBLICAR = [
  { t: "Cómo se hace", pide: "p", ver: "Un video de 15 segundos haciéndolo, sin hablar. Arrancá por la parte más linda, no por el principio.", texto: "{p}, desde cero.\n\n¿Qué parte te quedarías mirando?" },
  { t: "¿De qué bando sos?", pide: "q", ver: "Una foto de cada uno, con el mismo fondo y la misma luz.", texto: "Hay dos bandos: {p} o {q}.\n\n¿Cuál es el tuyo? No vale decir los dos." },
  { t: "El precio, sin vueltas", pide: "P", placa: true, ver: "Una imagen con el precio bien grande. La hacés con el botón de abajo.", texto: "{p}: {P}.\n\nSí, el precio está acá. No hace falta preguntar por privado." },
  { t: "Me lo preguntan siempre", ver: "Escribí la pregunta a mano en un papel y sacale una foto.", texto: "Me lo preguntan siempre: [la pregunta].\n\nLa respuesta corta: [tu respuesta]." },
  { t: "De esto a esto", ver: "Dos fotos desde el mismo lugar: antes de empezar y cuando terminaste.", texto: "De esto… a esto.\n\nEn el medio hubo [cuánto tiempo] y bastante mate." },
  { t: "El que salió mal", ver: "La foto del intento que no salió. No la arregles.", texto: "No todo sale a la primera. Este no salió: [qué pasó].\n\nLo cuento porque el siguiente salió mejor justo por esto." },
  { t: "¿Qué es esto?", ver: "Una foto tan de cerca que no se entienda qué es.", texto: "¿Qué es esto? Una pista: sale de acá.\n\nMañana pongo la foto entera." },
  { t: "La mesa como está", ver: "Tu lugar de trabajo ahora mismo, sin ordenar.", texto: "Así está la mesa hoy.\n\nIba a ordenarla para la foto, pero entonces no era la mesa." },
  { t: "El pedido más raro", ver: "Vos contándolo a la cámara en 20 segundos, sin nombrar a nadie.", texto: "El pedido más raro que me hicieron: [cuál].\n\n¿Alguien lo supera?" },
  { t: "Quién está atrás", ver: "Una foto tuya trabajando. Si no querés salir, tus manos alcanzan.", texto: "Atrás de {n} hay alguien: hola, soy [tu nombre].\n\nEmpecé con esto porque [por qué]." },
  { t: "Tres cosas", pide: "p", ver: "Tres fotos, una por cada cosa. La más rara, última.", texto: "{p}: tres cosas que casi nadie sabe.\n\n1. [una]\n2. [otra]\n3. [la más rara]" },
  { t: "Etiquetá a alguien", pide: "p", ver: "Una foto simple, con luz de ventana y nada atrás.", texto: "{p}.\n\nEtiquetá a quien te lo tendría que regalar. Yo no digo nada." },
  { t: "Cómo viene la semana", pide: "p", ver: "Una foto de tu agenda o tu cuaderno, con los nombres tapados.", texto: "Para esta semana me queda lugar para [cuántos] más.\n\nSi venías pensando en {p}, escribime hoy." },
  { t: "Lo que no hago", ver: "Una foto tuya, seria, con los brazos cruzados.", texto: "Tres cosas que en {n} no vas a encontrar:\n\n1. [una]\n2. [otra]\n3. [otra]\n\nLo que sí: [lo que mejor hacés]." },
];
const FECHA_CERCA = { t: "Se viene {f}", pide: "p", ver: "Tu producto con algo que recuerde a la fecha: un color, un papel, una luz.", texto: "{f} cae {c}.\n\nSi me vas a pedir {p} para ese día, avisame antes así te anoto." };

const enFrase = (t) => t[0].toLowerCase() + t.slice(1);
/** La publicación con los datos puestos, o null si le falta algo del negocio. `k` elige el producto. */
function armarPublicacion(m, d, k, fecha) {
  const l = m.pide === "P" ? d.productos.filter((x) => x.precio) : d.productos, p = l[k % (l.length || 1)], q = l.length > 1 ? l[(k + 1) % l.length] : null;
  if ((m.pide && !p) || (m.pide === "q" && !q)) return null;
  const poner = (t) => t.replace(/\{(\w)\}/g, (_, c, i) => { const v = { p: p?.nombre, q: q?.nombre, P: p?.precio ? plataNeg(p.precio, d.config.moneda) : "", n: d.config.nombre || "este negocio", f: fecha?.[0], c: fecha ? new Date(`${fecha[1]}T12:00`).toLocaleDateString("es-UY", { weekday: "long", day: "numeric", month: "long" }).replace(",", "") : "" }[c] || ""; return (c === "p" || c === "q") && i > 0 && !/[.\n]\s*$/.test(t.slice(0, i)) ? enFrase(v) : v; });
  return { titulo: poner(m.t), ver: poner(m.ver), texto: poner(m.texto).replace(/\bcae (?=[a-z])/, "cae el "), producto: m.pide ? p : null, placa: !!m.placa };
}
/** Tres para esta semana. Cambian solas cada semana; `corrido` da las siguientes. */
function semanaDe(d, corrido = 0) {
  const semana = Math.floor(Date.parse(d.hoy) / 6048e5), l = [], fecha = (d.fechas || []).find(([, f]) => { const n = (Date.parse(f) - Date.parse(d.hoy)) / 864e5; return n >= 2 && n <= 14; });
  if (fecha && !corrido) { const x = armarPublicacion(FECHA_CERCA, d, semana, fecha); if (x) l.push(x); }
  for (let i = 0; l.length < 3 && i < PUBLICAR.length; i++) { const n = semana * 3 + corrido + i, x = armarPublicacion(PUBLICAR[(n * 5) % PUBLICAR.length], d, n); if (x) l.push(x); }
  return l;
}

function semanaPosts(d, recargar) {
  const dias = [1, 3, 5].map((n) => new Date(Date.parse(d.hoy) + n * 864e5).toISOString().slice(0, 10)), l = semanaDe(d);
  let corrido = 3;
  const caja = el("dialog", { className: "cuadro ancho" }), cerrar = () => { caja.close(); caja.remove(); }, lista = el("div", { className: "sem-lista" });
  const pintar = () => lista.replaceChildren(...l.map((x, i) => {
    const texto = el("textarea", { rows: 5, value: x.texto, "aria-label": `Texto de «${x.titulo}»`, oninput: () => { x.texto = texto.value; } }), dia = new Date(`${dias[i]}T12:00`).toLocaleDateString("es-UY", { weekday: "long", day: "numeric" }).replace(",", "");
    return el("section", { className: "sem-una" }, el("div", { className: "tarjeta-cab" }, el("h3", { textContent: x.titulo }), el("em", { className: "etiqueta", textContent: dia[0].toUpperCase() + dia.slice(1) })), el("p", { className: "tenue", textContent: x.ver }), texto,
      el("div", { className: "fila" }, boton("Otra idea", () => { const otra = semanaDe(d, corrido++).find((y) => !l.some((z) => z.titulo === y.titulo)); if (otra) { l[i] = otra; pintar(); } }, { ico: "chispa", clase: "btn chico" }), boton("Copiar", () => (/\[[^\]]+\]/.test(texto.value) ? aviso("Primero completá lo que está entre corchetes.", "alerta") : copiar(texto.value)), { ico: "copiar", clase: "btn chico" }),
        x.placa ? boton("Hacer la imagen", () => { cerrar(); placaRedes(d, { titulo: x.producto.nombre, precio: plataNeg(x.producto.precio, d.config.moneda) }); }, { ico: "imagen", clase: "btn chico" }) : null,
        boton("Mejorarlo con Timai", () => { cerrar(); alChat(`Mejorame este texto para una publicación de mi negocio, sin hacerlo más largo. Es sobre: ${x.titulo}.\n\n${texto.value}`); }, { ico: "chat", clase: "btn chico" })));
  }));
  const anotar = () => intentar(async () => {
    for (const [i, x] of l.entries()) await post("/api/negocio/nota", { texto: `Publicar: ${x.titulo}\n${x.ver}\n\n${x.texto}`, para: dias[i], hora: "19:00" });
    cerrar(); aviso(`Quedaron en Anotaciones, a las 19:00.${d.config.avisar ? " Te aviso media hora antes." : ""}`, "ok"); recargar?.();
  });
  pintar();
  caja.append(marcoNeg(el("h2", { textContent: "Qué publico esta semana" }), el("p", { className: "tenue", textContent: "Tres ideas con lo tuyo. Lo que está entre corchetes lo completás vos." }), lista, el("div", { className: "fila final" }, boton("Cerrar", cerrar), boton("Anotar las tres", anotar, { clase: "btn primario" }))));
  caja.addEventListener("cancel", (e) => { e.preventDefault(); cerrar(); });
  document.body.append(caja); caja.showModal();
}
