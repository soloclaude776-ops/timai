"use strict";
// Modo Empresa: un menú corto para llevar un negocio. Las cuentas las guarda y las suma negocio.py, en esta PC.

const MENU_EMPRESA = [["negocio", "Mi negocio", "inicio"], ["negocio/caja", "Caja", "grafico"], ["negocio/personas", "Clientes", "persona"], ["negocio/productos", "Productos", "capas"], ["negocio/notas", "Anotaciones", "lapiz"], ["negocio/crear", "Crear", "chispa"], ["chat", "Chat", "chat"]];
// Ejemplos del cuadro de arriba: cada vez uno, para que se vea todo lo que entiende.
const DECIR = ["Haceme un carrusel de mis productos", "Ana paga 2000 por mes el 5", "¿Quién no me pagó este mes?", "Hice 3 cortes", "Anotale 2 panes a Marta", "¿Llego a fin de mes?", "Ana cumple el 5 de marzo", "¿Quién cumple este mes?", "Vendí 250 gramos de queso a 480 el kilo", "Le corté el pelo a Marta 600", "Lucía dejó 1000 de seña por un vestido de 5000", "¿Qué señas tengo?", "¿Cuántas tortas tengo que vender para ganar 5000?", "¿Cuántas tortas puedo hacer con 3 kilos de harina?", "Si subo la torta a 1000, ¿cuánto gano?", "Vendí 3 tortas a 450", "Trabajé 4 horas a 500", "Haceme un recibo para Ana", "La harina ahora sale 90", "Pedro me prestó 10000", "Gasté 900 en harina", "Ana me debe 890 y me paga el viernes", "Le vendí a Ana una torta en 3 cuotas", "Turno de María mañana a las 15", "El alquiler son 12000 por mes, el 10", "Le vendí a Ana 2 tortas por 900, me pagó 500", "Presupuesto para Ana: 2 tortas y 3 budines", "¿Cuánto vendí el sábado?", "¿Cuánto entró por transferencia?", "Pedido de Ana: 2 tortas para el sábado", "Vendí 2 tortas con 10% de descuento", "¿Cuánto vendí en noviembre?", "¿Qué es lo que más vendo?", "Subí todos los precios 10%", "¿Cuánto gasté en harina?", "Ya entregué el pedido de Ana", "Saqué 1000 para mí", "¿Cómo vengo este mes?", "Mi meta es vender 50000", "Ana me devolvió 1 torta", "¿Quién hace mucho que no compra?", "¿Cuál fue mi mejor mes?", "Vendí 2 tortas y me pagaron con 2000", "¿Cuánto es 3 tortas y 6 alfajores?", "¿En qué gasto más?", "¿Vendí más que el mes pasado?", "¿Qué producto no se vende?"];
const MONEDAS_NEG = [["$", "Pesos ($)"], ["US$", "Dólares (US$)"], ["€", "Euros (€)"], ["R$", "Reales (R$)"], ["₲", "Guaraníes (₲)"], ["S/", "Soles (S/)"], ["Bs", "Bolivianos (Bs)"]];
// Lo que se puede pedir para el negocio. Queda escrito en el chat para cambiarlo antes de mandar; Timai ya sabe el nombre, qué hacés y los productos.
const PEDIDO_PAGINA = "Haceme la página de mi negocio, con lo que vendo, los precios y un botón para escribirme.";
const CREAR = [
  ["Para vender", [
    ["imagen", "Imagen para redes", "placa"],
    ["seguir", "Video para redes", "video"],
    ["capas", "Carrusel para redes", "carrusel"],
    ["estrella", "Saludo para una fecha", "saludo"],
    ["idea", "Qué publico esta semana", "semana"],
    ["celular", "Un post", "Escribime 3 posts para Instagram de mi negocio, bien distintos entre sí. Con texto corto, qué mostrar en la foto y pocos hashtags."],
    ["texto", "Guion para grabar un video", "Haceme el guion de un video de 20 segundos para mostrar mi negocio: qué se ve, qué digo y qué dice el texto en pantalla."],
    ["estrella", "Armar una promo", "promo"],
    ["bandera", "Un sorteo", "sorteo"],
    ["persona", "Traelos de vuelta", "volver"],
    ["idea", "Ideas de promos", "Inventame 3 promos originales con mis productos. Contame qué lleva cada una y por qué va a gustar."],
    ["chat", "Un mensaje a clientes", "Escribime un mensaje de WhatsApp corto y amable para contarles a mis clientes que "]]],
  ["Tu marca", [
    ["bandera", "Un nombre", "Proponeme 10 nombres para mi negocio, de estilos distintos, con una línea de por qué. Yo hago "],
    ["texto", "Un eslogan", "Escribime 8 eslóganes cortos para mi negocio: unos serios, otros simpáticos."],
    ["paleta", "Un logo", "#/diseno"],
    ["persona", "Mi historia", "Haceme preguntas de a una para contar la historia de mi negocio, y al final escribila en dos párrafos."]]],
  ["Para mostrar", [
    ["globo", "Una página", "pagina"],
    ["tabla", "Lista de precios", "lista"],
    ["bandera", "Cartel para el local", "cartel"],
    ["celular", "Cartel con código QR", "qr"],
    ["archivo", "Etiquetas y tarjetas", "etiquetas"],
    ["imagen", "Un afiche", "#/diseno"],
    ["archivo", "Un presupuesto", "presupuesto"],
    ["tilde", "Un recibo", "recibo"]]],
  ["Para pensar", [
    ["foco", "Vender más", "Mirá mis números y mis productos y dame 5 ideas concretas para vender más este mes, de la más fácil a la más difícil."],
    ["mas", "Algo nuevo", "Inventame 5 productos o servicios nuevos que peguen con lo que ya hago. Que uno sea bien raro."],
    ["grafico", "Poner un precio", "precio"],
    ["emoji", "Un cliente difícil", "Ayudame a contestarle bien a un cliente. Me dijo: "]]],
];
// Una por día, sin gastar IA: [idea, pedido para hacerla con Timai]
const IDEAS_NEG = [
  ["Mostrá cómo se hace lo que vendés. A la gente le encanta ver el detrás de escena.", "Quiero mostrar cómo hago lo que vendo. Armame el paso a paso de un video corto."],
  ["Preguntales a tus clientes cuál de dos cosas prefieren, y hacé la que gane.", "Armame una encuesta divertida entre dos opciones para mis clientes."],
  ["Ponele nombre propio a lo que más vendés. Un nombre se recuerda y se pide.", "Proponeme nombres originales para mi producto más vendido."],
  ["Armá un combo con dos cosas que casi nadie compra juntas.", "Inventame 5 combos raros pero ricos o útiles con mis productos."],
  ["Escribile a alguien que hace tiempo no te compra, sin venderle nada.", "Escribime un mensaje simpático para un cliente que hace mucho no veo, sin que parezca una venta."],
  ["Contá un error que cometiste y qué aprendiste. Da confianza.", "Ayudame a contar en un post un error de mi negocio y lo que aprendí."],
  ["Hacé una versión mini de lo que vendés, para probar.", "¿Cómo sería una versión mini de mis productos y a cuánto la vendería?"],
  ["Sumá una sorpresa chiquita en cada pedido: una nota a mano alcanza.", "Escribime 10 notitas cortas y distintas para poner en los pedidos."],
  ["Juntate con otro negocio del barrio y recomiéndense.", "¿Con qué otros negocios me podría juntar y qué haríamos? Escribime el primer mensaje."],
  ["Inventá un día fijo para algo: que la gente lo espere.", "Proponeme un día especial de la semana para mi negocio, con nombre y qué pasa ese día."],
  ["Sacale una foto a tu producto en un lugar donde nadie lo espera.", "Dame 10 lugares inesperados para fotografiar mis productos y cómo sacar la foto con el celular."],
  ["Pedile a un cliente contento que cuente qué le gustó.", "Escribime un mensaje para pedirle una opinión a un cliente, corto y sin apurarlo."],
  ["Mirá qué fecha especial viene y prepará algo dos semanas antes.", "¿Qué fechas especiales vienen y qué puedo preparar para cada una?"],
  ["Contestá en un post la pregunta que más te hacen.", "Ayudame a convertir las preguntas que más me hacen en posts."],
];
const plataNeg = (c, m = "$") => { const n = Math.abs(Math.round(c)), r = n % 100; return `${c < 0 ? "−" : ""}${m}${m === "$" ? "" : " "}${String(Math.floor(n / 100)).replace(/\B(?=(\d{3})+$)/g, ".")}${r ? "," + String(r).padStart(2, "0") : ""}`; };
const montoCampo = (c) => (c ? plataNeg(c, "").trim() : "");
const cuantoNeg = (n) => (n == null ? "" : String(Math.round(n * 1000) / 1000).replace(".", ","));
const diaNeg = (f, hoy) => f === hoy ? "Hoy" : f === new Date(Date.parse(hoy) - 864e5).toISOString().slice(0, 10) ? "Ayer" : new Date(`${f}T12:00`).toLocaleDateString("es-UY", { weekday: "short", day: "numeric", month: "short" });
// Para cuándo es una anotación: [cómo se dice, si ya se pasó].
const paraNeg = (f, hoy) => { const n = Math.round((Date.parse(f) - Date.parse(hoy)) / 864e5), t = new Date(`${f}T12:00`).toLocaleDateString("es-UY", { weekday: "short", day: "numeric", month: "short" }); return n < 0 ? [`Era para el ${t}`, true] : [n === 0 ? "Para hoy" : n === 1 ? "Para mañana" : `Para el ${t}`, false]; };
const mesNeg = (m) => { const t = new Date(`${m}-15T12:00`).toLocaleDateString("es-UY", { month: "long", year: "numeric" }); return t[0].toUpperCase() + t.slice(1); };
const alChat = (texto) => { app.paraChat = { texto, modo: "" }; ir("#/"); };

/** Solo cifras y con país, como lo pide WhatsApp. «099 123 456» se toma de Uruguay. Vacío si no es un teléfono. */
function telefonoWa(t) {
  let n = String(t || "").replace(/\D/g, "").replace(/^00/, "");
  if (/^0?9\d{7}$/.test(n)) n = `598${n.replace(/^0/, "")}`;
  return /^[1-9]\d{9,14}$/.test(n) ? n : "";
}
async function datosNegocio() {
  const c = app.config?.negocio || {};
  const r = await dialogo({ titulo: "Tu negocio", texto: "Con esto las ideas salen a tu medida. Podés dejarlo vacío y completarlo después.", aceptar: "Guardar", cancelar: "Después", campos: [
    { id: "nombre", etiqueta: "¿Cómo se llama?", valor: c.nombre, ejemplo: "Todavía no tiene nombre" },
    { id: "rubro", etiqueta: "¿Qué hacés o vendés?", valor: c.rubro, ejemplo: "Tortas y postres por encargo" },
    { id: "whatsapp", etiqueta: "WhatsApp del negocio", valor: c.whatsapp, ejemplo: "099 123 456", ayuda: "Opcional. Sale en tu página, en la lista de precios y en los presupuestos. A la IA no se lo pasamos: Timai lo pone al final." },
    { id: "moneda", etiqueta: "Moneda", tipo: "elegir", valor: c.moneda || "$", opciones: MONEDAS_NEG, ayuda: "Tus cuentas quedan en esta PC. Si usás el chat en este modo, la IA recibe el nombre, qué hacés y los productos; los costos y los totales, solo si preguntás por tus números. La lista de clientes, nunca." },
    { id: "avisar", etiqueta: "Avisarme lo que hay que entregar", tipo: "elegir", valor: c.avisar ?? "9", opciones: [["", "No avisar"], ...["7", "8", "9", "10", "11"].map((h) => [h, `A las ${h} de la mañana`])], ayuda: "Solo los días que tengas algo anotado con fecha. Lo que tiene hora te lo avisa también media hora antes. Timai tiene que estar abierto." }] });
  if (r && r.whatsapp && !telefonoWa(r.whatsapp)) { aviso("Ese WhatsApp no parece completo, así que no lo guardé. Si no es de Uruguay, ponelo con el código del país.", "alerta"); r.whatsapp = c.whatsapp || ""; }
  if (r) await intentar(async () => { tomarFoto(await post("/api/config", { negocio: { nombre: r.nombre.slice(0, 60), rubro: r.rubro.slice(0, 160), whatsapp: r.whatsapp.slice(0, 30), moneda: r.moneda, avisar: r.avisar } })); });
  return !!r;
}

// ------------------------------------------------------------------ cambiar entre Personal y Empresa
async function cambiarModo(modo) {
  if (modo === app.modo) return ir(modo === "empresa" ? "#/negocio" : "#/");
  await intentar(async () => {
    tomarFoto(await post("/api/config", { negocio: { modo } }));
    ir(modo === "empresa" ? "#/negocio" : "#/");
  });
}
function selectorModo() {
  return el("div", { className: "opciones modo", role: "group", "aria-label": "Modo" }, [["personal", "Personal", "persona"], ["empresa", "Empresa", "proyectos"]].map(([id, t, i]) =>
    el("button", { type: "button", title: `Modo ${t}`, "aria-pressed": String(app.modo === id), onclick: () => cambiarModo(id) }, icono(i, 15), el("span", { textContent: t }))));
}

// ------------------------------------------------------------------ formularios
const marcoNeg = (...h) => el("form", { onsubmit: (e) => e.preventDefault() }, ...h);
const listaDe = (l) => l.map((x) => x.nombre);
const MEDIOS_NEG = [["", "Sin anotar"], ["efectivo", "Efectivo"], ["transferencia", "Transferencia"], ["tarjeta", "Tarjeta"], ["mercado pago", "Mercado Pago"], ["otro", "De otra forma"]];
async function formMovimiento(d, tipo, m = {}, recargar) {
  const titulos = { venta: "Venta", gasto: "Gasto", cobro: "Me pagaron", pago: "Le pagué a alguien", retiro: "Saqué plata", aporte: "Puse plata", devolucion: "Devolución" }, presto = !!m.fiado && (tipo === "retiro" || tipo === "aporte"), mia = !presto && (tipo === "retiro" || tipo === "aporte"), fiable = tipo === "venta" || tipo === "gasto";
  const r = await dialogo({ titulo: presto ? "Cambiar el préstamo" : m.id ? `Cambiar: ${titulos[tipo].toLowerCase()}` : titulos[tipo], aceptar: "Guardar", campos: [
    { id: "monto", etiqueta: "¿Cuánta plata?", tipo: "numero", valor: montoCampo(m.monto), ejemplo: "1.350" },
    { id: "detalle", etiqueta: tipo === "venta" ? "¿Qué vendiste?" : tipo === "gasto" ? "¿En qué?" : "Detalle", valor: m.cantidad ? `${cuantoNeg(m.cantidad)} ${m.que}`.trim() : m.que, ejemplo: tipo === "venta" ? "3 tortas" : "Opcional", lista: tipo === "venta" ? listaDe(d.productos) : null },
    !mia && { id: "contacto", etiqueta: tipo === "venta" || tipo === "cobro" || tipo === "devolucion" || tipo === "aporte" ? "¿Quién?" : "¿A quién?", valor: m.contacto, ejemplo: fiable || tipo === "devolucion" ? "Opcional" : "Nombre", lista: listaDe(d.contactos) },
    fiable && { id: "fiado", etiqueta: "¿Ya se pagó?", tipo: "elegir", valor: m.fiado ? "1" : "", opciones: [["", "Sí"], ["1", tipo === "venta" ? "No, me lo debe" : "No, lo debo"], ...(tipo === "venta" ? [["cuotas", "En cuotas"]] : [])] },
    !mia && !presto && tipo !== "devolucion" && { id: "medio", etiqueta: "¿Cómo se pagó?", tipo: "elegir", valor: m.medio || "", opciones: MEDIOS_NEG },
    { id: "fecha", etiqueta: "Fecha", tipo: "fecha", valor: m.fecha || d.hoy }].filter(Boolean) });
  if (!r) return;
  const enCuotas = r.fiado === "cuotas";
  if (enCuotas && !r.contacto) return aviso("Para venderlo en cuotas, poné a quién.", "alerta");
  const q = enCuotas && await dialogo({ titulo: `Cuotas de ${r.contacto}`, aceptar: "Guardar", campos: [{ id: "n", etiqueta: "¿Cuántas cuotas?", tipo: "numero", valor: "3" }, { id: "cada", etiqueta: "¿Cada cuánto paga?", tipo: "elegir", valor: "mes", opciones: [["mes", "Una por mes"], ["quincena", "Cada 15 días"], ["semana", "Una por semana"]] },
    { id: "ya", etiqueta: "¿Ya pagó la primera?", tipo: "elegir", valor: "", opciones: [["", "No"], ["1", "Sí"]] }, { id: "desde", etiqueta: "¿Qué día vence la primera?", tipo: "fecha", valor: "", ayuda: "Si lo dejás vacío, la primera vence un mes después de la venta (o a los 15 días, o a la semana)." }] });
  if (enCuotas && !q) return;
  if (enCuotas && !(/^\d{1,2}$/.test(q.n) && +q.n >= 2)) return aviso("Las cuotas van de 2 a 99.", "alerta");
  await intentar(async () => {
    const hecho = await post(`/api/negocio/${m.id ? "cambiar" : "anotar"}`, { ...(m.id ? { id: m.id } : { tipo }), monto: r.monto, detalle: r.detalle, contacto: r.contacto || "", fiado: r.fiado ? 1 : 0, fecha: r.fecha, medio: r.medio || "" });
    if (q) await post("/api/negocio/cuotas", { id: m.id || hecho.id, n: +q.n, cada: q.cada, desde: q.ya ? "" : q.desde, ya: !!q.ya });
    aviso("Anotado.", "ok"); recargar();
  });
}
async function formPersona(c, recargar) {
  const r = await dialogo({ titulo: c.id ? c.nombre : "Persona nueva", aceptar: "Guardar", campos: [{ id: "nombre", etiqueta: "Nombre", valor: c.nombre }, { id: "telefono", etiqueta: "Teléfono", valor: c.telefono, ejemplo: "Opcional, con el código del país: +598 99 123 456" }, { id: "nota", etiqueta: "Nota", tipo: "largo", filas: 2, valor: c.nota, ejemplo: "Qué le gusta, dirección…" }, { id: "cumple", etiqueta: "Cumpleaños", valor: c.cumple ? `${+c.cumple.slice(3)}/${+c.cumple.slice(0, 2)}` : "", ejemplo: "5/3", ayuda: "Opcional, día y mes. Ese día Timai te avisa y te deja el saludo listo." }, c.me_debe > 0 && { id: "cobrar", etiqueta: "¿Cuándo te paga?", tipo: "fecha", valor: c.cobrar_dicho, ayuda: (c.cuotas || []).length ? "Vacío, Timai te avisa el día de cada cuota." : "Ese día Timai te avisa. Vacío, no avisa." }].filter(Boolean) });
  if (r) await intentar(async () => { await post("/api/negocio/contacto", { ...(c.id ? { id: c.id } : {}), ...r }); recargar(); });
}
const PRECIO_POR = { kg: " el kilo", l: " el litro", m: " el metro" }, precioDe = (p, M) => plataNeg(p.precio, M) + (PRECIO_POR[p.unidad] || "");
/** «3 por $250» o «2x1», si el producto tiene promo. */
function promoDe(p, M) { const k = p.precio ? p.promo_precio / p.precio : 0; return p.promo_n && p.promo_precio && !p.unidad ? (k && Number.isInteger(k) ? `${p.promo_n}x${k}` : `${p.promo_n} por ${plataNeg(p.promo_precio, M)}`) : ""; }
const precioLista = (p, M) => precioDe(p, M) + (promoDe(p, M) ? ` · ${promoDe(p, M)}` : "") + (p.antes ? ` · ${hastaOferta(p).toLowerCase()}` : "");
/** «Solo por hoy» o «Hasta el viernes 1/1», si está en oferta por unos días. */
function hastaOferta(p) { const f = new Date(`${p.hasta}T12:00`); return !p.antes ? "" : f.toDateString() === new Date().toDateString() ? "Solo por hoy" : `Hasta el ${["domingo", "lunes", "martes", "miércoles", "jueves", "viernes", "sábado"][f.getDay()]} ${f.getDate()}/${f.getMonth() + 1}`; }
/** La oferta programada que todavía no empezó: { precio, dias: "Del sábado 2/1 al domingo 3/1" }, o null. */
function proximaOferta(p) {
  const [d, h, v] = (p.prox || "").split("/"), dia = (x) => { const f = new Date(`${x}T12:00`); return `${["domingo", "lunes", "martes", "miércoles", "jueves", "viernes", "sábado"][f.getDay()]} ${f.getDate()}/${f.getMonth() + 1}`; };
  return !v || new Date(`${d}T00:00`) <= new Date() ? null : { precio: +v, dias: d === h ? `Solo el ${dia(d)}` : `Del ${dia(d)} al ${dia(h)}` };
}
async function formProducto(p, recargar) {
  const r = await dialogo({ titulo: p.id ? p.nombre : "Producto o servicio", aceptar: "Guardar", campos: [{ id: "nombre", etiqueta: "Nombre", valor: p.nombre, ejemplo: "Torta de chocolate" }, { id: "precio", etiqueta: "Precio", tipo: "numero", valor: montoCampo(p.precio) }, { id: "unidad", etiqueta: "Ese precio es por…", tipo: "elegir", valor: p.unidad || "", opciones: [["", "Cada uno"], ["kg", "Kilo"], ["l", "Litro"], ["m", "Metro"]] }, { id: "promo", etiqueta: "Promo por cantidad", valor: promoDe(p, "$").replace("$", ""), ejemplo: "Opcional: 3 por 250, o 2x1" }, ...(p.receta ? [] : [{ id: "costo", etiqueta: "¿Cuánto te cuesta?", tipo: "numero", valor: montoCampo(p.costo), ejemplo: "Opcional", ayuda: "Materiales y gastos de cada uno. Así sabés cuánto te deja. Si no lo sabés, sacá la cuenta en los puntitos: «Qué lleva»." }]),
    { id: "stock", etiqueta: "¿Cuántas te quedan?", tipo: "numero", valor: cuantoNeg(p.stock), ejemplo: "Vacío: no llevar la cuenta", ayuda: "Baja sola cada vez que anotás una venta." }, { id: "minimo", etiqueta: "Avisame cuando queden", tipo: "numero", valor: cuantoNeg(p.minimo), ejemplo: "Opcional" }] });
  if (r) await intentar(async () => { await post("/api/negocio/producto", { ...(p.id ? { id: p.id } : {}), ...r }); recargar(); });
}
async function borrarNeg(titulo, texto, ruta, id, recargar) {
  if (await confirmar(titulo, texto, "Borrar", true)) await intentar(async () => { await post(`/api/negocio/${ruta}`, { id }); recargar(); });
}

// ------------------------------------------------------------------ copias de seguridad
async function copiasNeg(recargar) {
  const r = await intentar(() => api("/api/negocio/copias"));
  if (!r) return;
  const caja = el("dialog", { className: "cuadro" }), cerrar = () => { caja.close(); caja.remove(); }, elegir = el("input", { type: "file", accept: ".json,application/json", hidden: true });
  const cuando = (f) => new Date(`${f}T12:00`).toLocaleDateString("es-UY", { day: "numeric", month: "long" });
  const estado = el("p", { textContent: r.error || (r.copias.length ? `La última es del ${cuando(r.copias[0])}.` : "Todavía no hay ninguna.") });
  elegir.onchange = () => intentar(async () => {
    const f = elegir.files[0]; elegir.value = "";
    if (!f) return;
    if (f.size > 60e6) throw new Error("Ese archivo es demasiado grande para ser una copia del negocio.");
    if (!await confirmar("¿Recupero esta copia?", `Lo que tenés ahora en el negocio se cambia por lo de «${f.name}». Antes guardo lo actual en la misma carpeta, por si te arrepentís.`, "Recuperar")) return;
    await post("/api/negocio/recuperar", { texto: await f.text() });
    tomarFoto(await api("/api/estado")); aviso("Listo, recuperé la copia.", "ok"); cerrar(); recargar();
  });
  caja.append(marcoNeg(el("h2", { textContent: "Copias de seguridad" }), el("p", { className: "tenue", textContent: "Timai guarda una copia por día, sola, cuando anotás algo. Quedan las últimas 30." }), estado, el("p", { className: "ruta tenue", textContent: r.carpeta }),
    el("p", { className: "tenue", textContent: "Están en esta misma PC: si se rompe, se pierden. Cada tanto llevate la última a un pendrive o a tu nube. Adentro están los nombres y teléfonos de tus clientes." }), elegir,
    el("div", { className: "fila final" }, boton("Cerrar", cerrar), boton("Recuperar una…", () => elegir.click(), { ico: "deshacer" }), boton("Guardar ahora", () => intentar(async () => { const x = await post("/api/negocio/copiar"); if (x.error) throw new Error(x.error); estado.textContent = "Listo: la copia de hoy quedó guardada."; }), { ico: "bajar", clase: "btn primario" }))));
  caja.addEventListener("cancel", (e) => { e.preventDefault(); cerrar(); });
  document.body.append(caja); caja.showModal();
}

// ------------------------------------------------------------------ para imprimir: una hoja que solo ve la impresora (o el PDF)
const escaparNeg = (t) => el("i", { textContent: t }).innerHTML;
function imprimirHoja(titulo, estilo, cuerpo) {
  const m = el("iframe", { className: "neg-imprimir", title: titulo });
  m.srcdoc = `<!doctype html><html lang="es"><meta charset="utf-8"><title>${escaparNeg(titulo)}</title><style>body{font:15px/1.5 "Segoe UI",sans-serif;color:#1c1f22;margin:40px}h1{margin:0;font-size:26px}p{margin:4px 0}small{color:#555}${estilo}</style>${cuerpo}</html>`;
  m.onload = () => { m.contentWindow.focus(); m.contentWindow.print(); setTimeout(() => m.remove(), 60000); };
  $$(".neg-imprimir").forEach((x) => x.remove()); document.body.append(m);
}

// ------------------------------------------------------------------ lista de precios. Se arma acá: nunca lleva los costos ni gasta IA
function listaPrecios(d) {
  const M = d.config.moneda, hay = d.productos.filter((x) => x.precio), propio = d.config.nombre || "", quien = propio || "Lista de precios";
  if (!hay.length) return aviso("Primero cargá tus productos con su precio, en Productos.", "alerta");
  const elegidos = new Set(hay.map((x) => x.id)), nota = el("input", { placeholder: "Ejemplo: pedidos con un día de anticipación", maxLength: 160 });
  const lista = () => { const l = hay.filter((x) => elegidos.has(x.id)); if (!l.length) aviso("Elegí por lo menos un producto.", "alerta"); return l.length ? l : null; };
  const pedir = d.config.whatsapp ? `Pedidos por WhatsApp: ${d.config.whatsapp}` : "";
  const texto = (l) => [`*${quien}*${propio ? "\nLista de precios" : ""}`, l.map((x) => `• ${x.nombre}: ${precioLista(x, M)}`).join("\n"), [nota.value.trim(), pedir].filter(Boolean).join("\n")].filter(Boolean).join("\n\n");
  const imprimir = (l) => {
    const chica = l.length > 22;
    imprimirHoja(`Precios ${propio}`.trim(), `body{margin:${chica ? 30 : 56}px;font-size:${chica ? 14 : 18}px}h1{font-size:${chica ? 30 : 44}px;line-height:1.1}h1+p{color:#0f766e;font-weight:600;margin:6px 0 ${chica ? 18 : 34}px}ul{list-style:none;margin:0;padding:0}li{display:flex;align-items:baseline;gap:10px;padding:${chica ? 4 : 11}px 0;break-inside:avoid}li i{flex:1;border-bottom:2px dotted #b9bfc4}li span{max-width:70%}li b{white-space:nowrap}.n{margin-top:${chica ? 16 : 34}px}.f{margin-top:10px}`,
      `<h1>${escaparNeg(quien)}</h1><p>${propio ? "Lista de precios" : ""}</p><ul>${l.map((x) => `<li><span>${escaparNeg(x.nombre)}</span><i></i><b>${escaparNeg(precioLista(x, M))}</b></li>`).join("")}</ul><p class="n">${escaparNeg(nota.value.trim())}</p><p><b>${escaparNeg(pedir)}</b></p><p class="f"><small>Precios al ${new Date().toLocaleDateString("es-UY")}</small></p>`);
  };
  const caja = el("dialog", { className: "cuadro ancho" }), cerrar = () => { caja.close(); caja.remove(); }, con = (f) => () => { const l = lista(); if (l) f(l); };
  caja.append(marcoNeg(el("h2", { textContent: "Lista de precios" }),
    el("div", { className: "placa-prod" }, hay.map((x) => { const c = el("input", { type: "checkbox", checked: true, onchange: () => elegidos[c.checked ? "add" : "delete"](x.id) }); return el("label", {}, c, el("span", { textContent: `${x.nombre} · ${precioLista(x, M)}` })); })),
    el("label", { className: "campo" }, el("span", { textContent: "Aclaración" }), nota),
    el("div", { className: "fila final" }, boton("Cerrar", cerrar), boton("Hacer una imagen", con((l) => { cerrar(); placaRedes({ ...d, productos: l }, { tipo: "lista" }); }), { ico: "imagen" }), boton("Imprimir o PDF", con(imprimir), { ico: "archivo" }), boton("Copiar para WhatsApp", con((l) => copiar(texto(l))), { ico: "copiar", clase: "btn primario" }))));
  caja.addEventListener("cancel", (e) => { e.preventDefault(); cerrar(); });
  document.body.append(caja); caja.showModal();
}

// ------------------------------------------------------------------ presupuesto para mandar o imprimir
function presupuesto(d, ya = null) {
  const M = d.config.moneda, filas = el("div", { className: "neg-items" }), total = el("strong"), cliente = el("input", { placeholder: "Nombre", "aria-label": "Para quién" }), nota = el("input", { placeholder: "Ejemplo: vale por 15 días, seña del 50%", "aria-label": "Aclaración" });
  const num = (t) => { const x = t.trim(); return /^\d{1,3}([.,]\d{3})+$/.test(x) ? +x.replace(/[.,]/g, "") : +(x.replace(/\.(?=\d{3}(\D|$))/g, "").replace(",", ".")) || 0; };
  const leer = () => [...filas.children].map((f) => { const [q, c, p] = $$("input", f).map((x) => x.value); return { que: q.trim(), n: num(c), precio: Math.round(num(p) * 100) }; }).filter((x) => x.que && x.n > 0);
  const suma = () => leer().reduce((s, x) => s + Math.round(x.n * x.precio), 0), pintar = () => { total.textContent = `Total: ${plataNeg(suma(), M)}`; };
  const renglon = (x = null) => {
    const q = el("input", { placeholder: "Qué", "aria-label": "Qué", value: x?.que || "" }), c = el("input", { value: x ? String(x.n).replace(".", ",") : "1", inputMode: "decimal", "aria-label": "Cantidad" }), p = el("input", { value: x?.precio ? montoCampo(x.precio) : "", placeholder: "Precio", inputMode: "decimal", "aria-label": "Precio de cada uno" });
    q.setAttribute("list", "neg-prod");
    q.onchange = () => { const x = d.productos.find((y) => y.nombre === q.value); if (x?.precio && !p.value) p.value = montoCampo(x.precio); pintar(); };
    const f = el("div", { className: "neg-item", oninput: pintar }, q, c, p, botonIcono("cerrar", "Sacar", () => { f.remove(); pintar(); }));
    filas.append(f); return q;
  };
  const listo = () => { const l = leer(); if (!l.length) aviso("Agregá por lo menos una cosa.", "alerta"); else if (cliente.value.trim()) post("/api/negocio/presupuesto", { para: cliente.value.trim(), items: l }).catch(() => {}); return l.length ? l : null; };
  const quien = d.config.nombre || "Presupuesto", hoy = new Date().toLocaleDateString("es-UY");
  const texto = (l) => [`*${quien}*`, `Presupuesto${cliente.value.trim() ? ` para ${cliente.value.trim()}` : ""} (${hoy})`, "", ...l.map((x) => `• ${cuantoNeg(x.n)} × ${x.que}: ${plataNeg(Math.round(x.n * x.precio), M)}`), "", `*Total: ${plataNeg(suma(), M)}*`, nota.value.trim()].join("\n").trim();
  const imprimir = (l) => {
    const e = escaparNeg;
    imprimirHoja("Presupuesto", `table{width:100%;border-collapse:collapse;margin:28px 0 14px}th,td{padding:9px 6px;border-bottom:1px solid #ccc;text-align:left}th:nth-child(n+2),td:nth-child(n+2){text-align:right;white-space:nowrap}.t{text-align:right;font-size:20px;font-weight:700}`, `<h1>${e(quien)}</h1><p>Presupuesto${cliente.value.trim() ? ` para ${e(cliente.value.trim())}` : ""}</p><p><small>${hoy}</small></p><table><tr><th>Detalle</th><th>Cantidad</th><th>Precio</th><th>Subtotal</th></tr>${l.map((x) => `<tr><td>${e(x.que)}</td><td>${cuantoNeg(x.n)}</td><td>${plataNeg(x.precio, M)}</td><td>${plataNeg(Math.round(x.n * x.precio), M)}</td></tr>`).join("")}</table><p class="t">Total: ${plataNeg(suma(), M)}</p><p>${e(nota.value.trim())}</p>${d.config.whatsapp ? `<p>WhatsApp: ${e(d.config.whatsapp)}</p>` : ""}<p><small>Este presupuesto no es una factura.</small></p>`);
  };
  const dl = el("datalist", { id: "neg-prod" }, d.productos.map((p) => el("option", { value: p.nombre })));
  const caja = el("dialog", { className: "cuadro ancho" }), cerrar = () => { caja.close(); caja.remove(); };
  const etiqueta = (t, n) => el("label", { className: "campo" }, el("span", { textContent: t }), n);
  caja.append(marcoNeg(el("h2", { textContent: "Presupuesto" }), etiqueta("¿Para quién?", cliente), dl, filas, el("div", { className: "fila" }, boton("Otra cosa", () => renglon().focus(), { ico: "mas", clase: "btn chico" }), el("span", { className: "espacio" }), total), etiqueta("Aclaración", nota),
    el("div", { className: "fila final" }, boton("Cerrar", cerrar), boton("Imprimir o PDF", () => { const l = listo(); if (l) imprimir(l); }, { ico: "archivo" }), boton("Copiar para WhatsApp", () => { const l = listo(); if (l) copiar(texto(l)); }, { ico: "copiar", clase: "btn primario" }))));
  caja.addEventListener("cancel", (e) => { e.preventDefault(); cerrar(); });
  document.body.append(caja); cliente.value = ya?.para || ""; if (ya?.items.length) ya.items.forEach(renglon); else renglon(); pintar(); caja.showModal(); cliente.focus();
}

// ------------------------------------------------------------------ pedazos de pantalla
function cuadroAnotar(recargar) {
  const campo = el("input", { placeholder: DECIR[Math.floor(Math.random() * DECIR.length)], "aria-label": "Anotar una venta, un gasto o lo que quieras", autocomplete: "off", maxLength: 6000 }), dicho = el("div", { className: "neg-dicho", "aria-live": "polite" });
  const contestar = (texto, ...mas) => dicho.replaceChildren(el("p", { textContent: texto }), ...mas);
  let pegado = "";   // un pedido de WhatsApp tiene renglones y esta casilla es de uno solo: se guarda como vino
  campo.onpaste = (e) => { const t = e.clipboardData?.getData("text") || ""; if (/\n/.test(t.trim())) { e.preventDefault(); pegado = t.slice(0, 6000); campo.value = plano(pegado); } };
  const plano = (t) => t.replace(/\s*\n\s*/g, " ").trim();
  const mandar = () => {
    const texto = pegado && plano(pegado) === campo.value.trim() ? pegado : campo.value.trim();
    if (!texto) return campo.focus();
    if (/^¿?\s*qu[eé] (publico|posteo|subo|puedo publicar|puedo subir)( (hoy|esta semana|en (las )?redes|en instagram|a instagram))*\s*\??$/i.test(texto)) { campo.value = ""; return intentar(async () => semanaPosts(await api("/api/negocio"), recargar)); }
    if (/^(?:hac[eé](?:me|r)?|arm[aá](?:me|r)?|quiero|necesito)?\s*(?:un |el |mi )?(?:(?:cartel|afiche|imagen) con )?(?:c[oó]digo )?qr(?: (?:para|de|con) (?:mi |el )?(?:whatsapp|negocio|local|instagram|p[aá]gina|men[uú]))?\s*$/i.test(texto)) { campo.value = ""; return intentar(async () => placaRedes(await api("/api/negocio"), null, "qr")); }
    const saluda = pideSaludo(texto); if (saluda) { campo.value = ""; return intentar(async () => abrirSaludo(await api("/api/negocio"), saluda)); }
    const pideC = pideCartel(texto); if (pideC) { campo.value = ""; return intentar(async () => cartel(await api("/api/negocio"), pideC)); }
    if (pideCarrusel(texto)) { campo.value = ""; return intentar(async () => carrusel(await api("/api/negocio"), /\b(?:pasos?|consejos?|tips?)\b/i.test(texto) ? "pasos" : /\bproductos?|precios?\b/i.test(texto) ? "productos" : "")); }
    if (pideVideo(texto)) { campo.value = ""; return intentar(async () => { const d = await api("/api/negocio"); placaRedes(...deQueVideo(texto, d)); }); }
    if (/^(?:(?:hac[eé](?:me|r)?|hagamos|arm[aá](?:me|r)?|quiero(?: hacer)?|necesito)\s+)?(?:un |una |el |la )?(?:sorteo|rifa|sortear)(?: (?:para|entre|con|de) (?:mi negocio|mis clientes|instagram))?\s*[.!]?\s*$/i.test(texto)) { campo.value = ""; return intentar(async () => sorteo(await api("/api/negocio"))); }
    if (/^(?:(?:quiero|voy a) )?(?:(?:cerr[aá]r?|contar|cont[aá]|abrir|abr[ií]) (?:la )?caja|(?:hacer (?:el |un )?)?(?:cierre|arqueo)(?: de (?:la )?caja)?)\s*[.!]?\s*$/i.test(texto)) { campo.value = ""; return intentar(async () => contarCaja(await api("/api/negocio"), recargar)); }
    const eti = /^(?:(?:hac[eé]|arm[aá]|imprim[ií])(?:me|r)?|quiero|necesito)?\s*(?:unas? |las? |mis? )?(etiquetas?(?: de precios?)?|tarjetas?(?: personal(?:es)?| de presentaci[oó]n| del? (?:mi )?negocio)?|notitas?(?: de agradecimiento)?|tarjetas? de sellos)(?: (?:para|de|con) (?:mi negocio|mis productos|los pedidos))?\s*$/i.exec(texto);
    if (/^(?:mostrame|ver|abr[ií](?:me)?|quiero ver) (?:la |mi )?(?:semana|agenda)(?: de la semana)?[.!]?\s*$/i.test(texto)) { campo.value = ""; try { localStorage.setItem("neg-notas", "semana"); } catch { /* sin guardar */ } return ir("#/negocio/notas"); }
    if (eti) { campo.value = ""; return intentar(async () => etiquetas(await api("/api/negocio"), /sellos/i.test(eti[1]) ? "sellos" : /^nota|^notita/i.test(eti[1]) ? "gracias" : /^tarj/i.test(eti[1]) ? "tarjeta" : "precio")); }
    const h = pideHacer(texto);
    return intentar(async () => {
      if (h && abrirHacer(h, await api("/api/negocio"))) { campo.value = ""; return; }
      if (/\b(?:recibo|cuenta)\b/i.test(texto) && !/[?¿\d]/.test(texto)) {
        const d = await api("/api/negocio"), x = pedidoRecibo(texto, d.contactos);
        if (x) {
          campo.value = "";
          if (x.que === "cuenta") return cuentaDe(d, x.contacto);
          const ultimo = x.contacto && (await api(`/api/negocio/persona/${x.contacto.id}`)).movimientos.find((m) => m.tipo === "cobro" || (m.tipo === "venta" && !m.fiado));
          return recibo(d, ultimo || { contacto: x.contacto?.nombre || x.nombre });
        }
      }
      const r = await post("/api/negocio/escribir", { texto });
      if (r.chat) return alChat(r.chat);
      if (!r.falta || r.pide) campo.value = "";
      campo.placeholder = r.pide || (r.falta ? campo.placeholder : DECIR[Math.floor(Math.random() * DECIR.length)]);
      const deshacer = async () => { await intentar(async () => { if (r.nota) { await post("/api/negocio/borrar-nota", { id: r.nota }); if (r.ids) for (const id of r.ids) await post("/api/negocio/borrar", { id }); } else if (r.fijo) { await post("/api/negocio/borrar-fijo", { id: r.fijo }); for (const id of r.ids || []) await post("/api/negocio/borrar", { id }); } else for (const id of r.ids || [r.id]) await post("/api/negocio/borrar", { id }); campo.value = plano(texto); contestar("Listo, lo saqué."); recargar(); }); };
      const quien = async () => { const x = await dialogo({ titulo: "El pedido", aceptar: "Guardar", campos: [{ id: "contacto", etiqueta: "¿De quién es?", valor: r.pedido.contacto }, { id: "para", etiqueta: "¿Para cuándo?", tipo: "fecha", valor: r.pedido.para }] }); if (x) await intentar(async () => { await post("/api/negocio/completar-pedido", { id: r.nota, contacto: x.contacto || "", para: x.para || "" }); r.pedido = { contacto: x.contacto || "", para: x.para || "" }; aviso("Guardado.", "ok"); recargar(); }); };
      contestar(r.texto, r.pedido ? boton("De quién y para cuándo", quien, { ico: "persona", clase: "btn chico" }) : "", r.pedido ? boton("Contestarle", () => contestarPedido(r.nota), { ico: "enviar", clase: "btn chico" }) : "", r.volver ? boton("Escribirles", () => intentar(async () => traerlos(await api("/api/negocio"))), { ico: "enviar", clase: "btn chico" }) : "", r.id && / te pagó /.test(r.texto) ? boton("Hacer el recibo", () => intentar(async () => { const d = await api("/api/negocio"); recibo(d, d.movimientos.find((m) => m.id === r.id)); }), { ico: "archivo", clase: "btn chico" }) : "", r.id || r.ids || r.nota || r.fijo ? boton("Deshacer", deshacer, { ico: "deshacer", clase: "btn chico" }) : r.vuelta ? boton("Deshacer", () => { campo.value = "deshacer"; return mandar(); }, { ico: "deshacer", clase: "btn chico" }) : "");
      if (r.opciones) dicho.firstElementChild.after(...r.opciones.map((x) => boton(x.texto, () => intentar(async () => { if (x.insumos) { const c = (await post("/api/negocio/insumos", { lista: x.insumos })).cambios; contestar(["Listo, actualicé tus costos.", ...c.map((t) => `• ${t}`)].join("\n")); return recargar(); } if (r.nota) await post("/api/negocio/borrar-nota", { id: r.nota }); campo.value = x.frase; await mandar(); }), { clase: "btn chico" })));
      if (r.sacar) dicho.append(boton("Sacarlo", () => intentar(async () => { await post("/api/negocio/borrar-producto", { id: r.sacar }); campo.value = ""; contestar("Listo, lo saqué de Productos."); recargar(); }), { clase: "btn chico" }));
      recargar();
      if (r.recibo) return recibo(await api("/api/negocio"), r.recibo);
      if (r.presupuesto) return presupuesto(await api("/api/negocio"), r.presupuesto);
      if (r.mensaje) return mensajePara(`Mensaje para ${r.mensaje.para}`, r.mensaje.telefono, { "": r.mensaje.texto });
      campo.focus();
    });
  };
  const mic = botonIcono("mic", "Decirlo hablando", async () => {
    mic.classList.add("escuchando");
    try { const t = await Voz.escuchar(); if (t) { campo.value = t; await mandar(); } } catch (e) { aviso(e.message, "error"); } finally { mic.classList.remove("escuchando"); }
  });
  return el("section", { className: "neg-anotar" }, el("form", { onsubmit: (e) => { e.preventDefault(); mandar(); } }, campo, mic, el("button", { className: "btn primario", textContent: "Anotar" })), dicho);
}
const cifra = (titulo, valor, sub, clase = "", ruta) => el(ruta ? "a" : "div", { className: "neg-cifra", ...(ruta ? { href: ruta } : {}) }, el("span", { textContent: titulo }), el("strong", { textContent: valor, className: clase }), sub ? el("small", { textContent: sub }) : null);
// Cómo viene el mes: la meta, lo que dicen los números y a quién escribirle. Las frases las arma negocio.py, sin IA.
async function ponerMeta(d, recargar) {
  const r = await dialogo({ titulo: "Tu meta del mes", texto: "Cuánto querés vender por mes. Timai te dice cuánto te falta y cuánto es por día.", aceptar: "Guardar", campos: [{ id: "monto", etiqueta: "¿Cuánta plata?", tipo: "numero", valor: montoCampo(d.config.meta), ejemplo: "50.000", ayuda: "Dejalo vacío para sacarla." }] });
  if (r) await intentar(async () => { aviso((await post("/api/negocio/meta", { monto: r.monto })).texto, "ok"); recargar(); });
}
function barraMeta(d, recargar) {
  const m = d.analisis.meta; if (!m) return null;
  const n = Math.min(100, Math.max(0, Math.round((m.va / m.meta) * 100)));
  return el("div", { className: "neg-meta" }, el("div", {}, el("b", { textContent: `Meta: ${plataNeg(m.meta, d.config.moneda)}` }), el("span", { className: "tenue", textContent: `${n}%` }), botonIcono("lapiz", "Cambiar la meta", () => ponerMeta(d, recargar))), el("div", { className: "neg-meta-barra", role: "progressbar", "aria-label": "Meta del mes", "aria-valuenow": n, "aria-valuemin": 0, "aria-valuemax": 100 }, el("i", { style: { width: `${n}%` } })), el("p", { className: "tenue", textContent: m.texto }));
}
function comoVenis(d, recargar) {
  const a = d.analisis, actual = d.mes === d.hoy.slice(0, 7), sinMeta = actual && !a.meta && d.total_mes.ventas > 0;
  if (!a.dice.length && !a.meta && !a.quietos.length && !sinMeta) return null;
  return el("section", { className: "tarjeta neg-vengo" }, el("div", { className: "tarjeta-cab" }, el("h2", { textContent: actual ? "Cómo venís" : "Cómo te fue" }), sinMeta ? boton("Poner una meta", () => ponerMeta(d, recargar), { ico: "bandera", clase: "btn chico" }) : null), barraMeta(d, recargar),
    a.dice.length ? el("ul", {}, a.dice.map(([i, t]) => el("li", {}, icono(i, 18), el("span", { textContent: t })))) : null,
    a.quietos.length ? el("div", {}, el("h3", { textContent: "Hace rato que no te compran" }), el("ul", {}, a.quietos.map((q) => el("li", {}, icono("persona", 18), el("span", { textContent: `${q.nombre}, hace ${q.dias < 60 ? `${q.dias} días` : `${Math.round(q.dias / 30)} meses`}` }), boton("Escribirle", () => volverA(q), { clase: "btn chico" }))))) : null);
}
// Ventas de los últimos 14 días. Una sola serie: el título dice qué es y al pasar por un día se lee el valor.
function barrasNeg(d) {
  const M = d.config.moneda, tope = Math.max(...d.dias.map(([, v]) => v), 1), dia = (f) => new Date(`${f}T12:00`).toLocaleDateString("es-UY", { weekday: "short", day: "numeric", month: "numeric" });
  const total = d.dias.reduce((s, [, v]) => s + v, 0), lee = el("span", { className: "tenue" }), normal = () => { lee.textContent = `${plataNeg(total, M)} en total`; };
  const barras = el("div", { className: "neg-barras", role: "img", "aria-label": `Ventas de los últimos 14 días: ${d.dias.filter(([, v]) => v).map(([f, v]) => `${dia(f)}, ${plataNeg(v, M)}`).join("; ")}`, onmouseleave: normal },
    d.dias.map(([f, v]) => el("div", { onmouseenter: () => { lee.textContent = `${dia(f)}: ${plataNeg(v, M)}`; } }, el("i", { className: v ? "" : "cero", style: { height: v ? `${Math.max(4, (v / tope) * 100)}%` : "2px" } }), el("small", { textContent: String(+f.slice(8)) }))));
  normal();
  return el("section", { className: "tarjeta" }, el("div", { className: "tarjeta-cab" }, el("h2", { textContent: "Ventas de 14 días" }), lee), barras);
}
const SALE = ["gasto", "pago", "retiro", "devolucion"];
function filaMov(m, d, recargar) {
  const sale = SALE.includes(m.tipo), presto = m.fiado && (m.tipo === "retiro" || m.tipo === "aporte"), nombre = presto ? (sale ? "Prestaste" : "Te prestaron") : { venta: "Venta", gasto: "Gasto", cobro: "Cobro", pago: "Pago", retiro: "Retiro", aporte: "Plata que pusiste", devolucion: "Devolución" }[m.tipo];
  const sub = [diaNeg(m.fecha, d.hoy), m.que ? nombre : "", m.contacto, m.medio ? MEDIOS_NEG.find(([k]) => k === m.medio)?.[1] : ""].filter(Boolean).join(" · ");
  const mas = botonIcono("puntos", "Opciones", () => menu(mas, [m.tipo === "cobro" || (m.tipo === "venta" && !m.fiado) ? { ico: "archivo", texto: "Hacer un recibo", hacer: () => recibo(d, m) } : null, { ico: "lapiz", texto: "Cambiar", hacer: () => formMovimiento(d, m.tipo, m, recargar) }, { ico: "tacho", texto: "Borrar", peligro: true, hacer: () => borrarNeg("¿Borro esta cuenta?", `${nombre} de ${plataNeg(m.monto, d.config.moneda)}${m.que ? ` (${m.que})` : ""}. No se puede deshacer.`, "borrar", m.id, recargar) }]));
  return el("li", {}, el("div", {}, el("b", { textContent: m.que ? `${m.cantidad ? cuantoNeg(m.cantidad) + " " : ""}${m.que}` : nombre }), el("small", { className: "tenue", textContent: sub })), m.fiado ? el("em", { className: "etiqueta", textContent: presto ? "Préstamo" : "Fiado" }) : null, el("strong", { className: sale ? "" : "bien", textContent: `${sale ? "−" : "+"}${plataNeg(m.monto, d.config.moneda)}` }), mas);
}
const listaMov = (l, d, recargar) => el("ul", { className: "lista neg-lista" }, l.map((m) => filaMov(m, d, recargar)));
// «Turno de María para corte»: a quién escribirle para que no se olvide.
function recordarTurno(n, hoy, contactos) {
  const nombre = quienTurno(n), dias = Math.round((Date.parse(n.para) - Date.parse(hoy)) / 864e5);
  const c = contactos.find((x) => x.nombre.toLowerCase() === nombre.toLowerCase()) || contactos.find((x) => nombre && x.nombre.toLowerCase().startsWith(`${nombre.toLowerCase()} `));
  const dia = dias === 0 ? "de hoy" : dias === 1 ? "de mañana" : `del ${new Date(`${n.para}T12:00`).toLocaleDateString("es-UY", { weekday: "long", day: "numeric", month: "long" }).replace(",", "")}`, tu = /^(reuni|cita|visita|clase)/i.test(n.texto) ? n.texto.split(" ")[0].toLowerCase() : "turno";
  mensajePara(nombre ? `Recordarle a ${nombre}` : "Recordarle el turno", c?.telefono, { "": `¡Hola${nombre ? ` ${nombre.split(" ")[0]}` : ""}! Te recuerdo ${tu === "turno" ? "tu turno" : `la ${tu}`} ${dia}${n.hora ? ` a las ${n.hora}` : ""}. Si no podés, avisame y lo cambiamos.` });
}
const editarNota = async (n, recargar) => { const r = await dialogo({ titulo: "Anotación", aceptar: "Guardar", campos: [{ id: "texto", etiqueta: "Texto", tipo: "largo", filas: 5, valor: n.texto }, { id: "para", etiqueta: "¿Para cuándo?", tipo: "fecha", valor: n.para || "" }, { id: "hora", etiqueta: "¿A qué hora?", tipo: "hora", valor: n.hora || "", ayuda: "Opcional. Timai te avisa media hora antes." }] }); if (r) await intentar(async () => { await post("/api/negocio/nota", { id: n.id, texto: r.texto, para: r.para || "", hora: r.hora || "" }); recargar(); }); };
const repiteDicho = (n) => { const [, paso, , ultima] = n.repite.split("|"); return paso === "1" ? "todos los días" : paso === "15" ? "cada 15 días" : paso[0] === "m" ? `los ${paso.slice(1)} de cada mes` : `cada ${new Date(`${ultima}T12:00`).toLocaleDateString("es-UY", { weekday: "long" })}`; };
/** Los ejemplos, con lo que vende cada uno: a quien corta el pelo no se le habla de tortas. */
const ejemploNeg = (d) => { const p = d.productos.filter((x) => x.precio && !x.unidad).sort((a, b) => a.id - b.id)[0] || { nombre: "torta" }; return p.nombre.toLowerCase(); };
const conTurnos = (d) => /peluquer|barber|u[ñn]as|est[eé]tica|oficios|taller|clases|mascotas|masaj|consult/i.test(d.config.rubro || "");
function filaNota(n, recargar, d) {
  const hoy = d.hoy, contactos = d.contactos;
  const [cuando, tarde] = n.para ? paraNeg(n.para, hoy) : [];
  const c = el("input", { type: "checkbox", checked: !!n.hecha, "aria-label": "Hecha", onchange: () => intentar(async () => { await post("/api/negocio/nota", { id: n.id, hecha: c.checked }); recargar(); }) });
  const editar = () => editarNota(n, recargar);
  const vender = () => intentar(async () => {
    const v = await post("/api/negocio/mirar-pedido", { id: n.id });
    const r = await dialogo({ titulo: "Anotar la venta", aceptar: "Anotar", cuerpo: el("p", { className: "tenue neg-renglones", textContent: v.texto }), campos: [{ id: "contacto", etiqueta: "Cliente", valor: v.contacto }, { id: "pago", etiqueta: "¿Cómo quedó?", tipo: "elegir", valor: "", opciones: v.sena ? [["", "Ya me pagó lo que faltaba"], ["fiado", "Me debe lo que falta"]] : [["", "Ya lo cobré"], ["fiado", "Me lo debe"]] }] });
    if (r) { aviso((await post("/api/negocio/vender-pedido", { id: n.id, contacto: r.contacto || "", fiado: r.pago ? 1 : 0 })).texto, "ok"); recargar(); }
  });
  const mas = botonIcono("puntos", "Opciones", () => menu(mas, [n.para >= hoy && !n.hecha && /^(turno|cita|visita|reuni[oó]n|clase)\b/i.test(n.texto) ? { ico: "enviar", texto: "Recordarle el turno", hacer: () => recordarTurno(n, hoy, contactos) } : null, /^\s*(pedido|encargo)s?\b/i.test(n.texto) && !n.texto.includes("Venta anotada.") ? { ico: "tilde", texto: "Anotar la venta", hacer: vender } : null, /^\s*(pedido|encargo)s?\b/i.test(n.texto) ? { ico: "enviar", texto: "Contestarle al cliente", hacer: () => contestarPedido(n.id) } : null, n.repite && !n.hecha ? { ico: "cerrar", texto: "No repetir más", hacer: () => intentar(async () => { await post("/api/negocio/no-repetir", { id: n.id }); aviso("Listo, no se repite más.", "ok"); recargar(); }) } : null, { ico: "lapiz", texto: "Cambiar", hacer: editar }, { ico: "chispa", texto: "Pensarlo con Timai", hacer: () => alChat(`Ayudame con esto de mi negocio: ${n.texto}`) }, { ico: "tacho", texto: "Borrar", peligro: true, hacer: () => borrarNeg("¿Borro la anotación?", n.texto.slice(0, 200), "borrar-nota", n.id, recargar) }].filter(Boolean)));
  return el("li", { className: n.hecha ? "hecha" : "" }, el("label", {}, c, el("span", { textContent: n.texto })), cuando && !n.hecha ? el("em", { className: `etiqueta${tarde ? " mal" : ""}`, textContent: `${cuando}${n.hora ? `, ${n.hora}` : ""}${n.repite ? ` · ${repiteDicho(n)}` : ""}` }) : null, seCobra(n, d) ? boton("Cobrar", () => cobrarTurno(n, d, recargar), { clase: "btn chico" }) : null, mas);
}
function recordarle(c, d) {
  mensajePara(`Recordarle a ${c.nombre}`, c.telefono, { "": `Hola ${c.nombre.split(" ")[0]}, ¿cómo estás? Te recuerdo que ${(c.cuotas || []).length && c.toca < c.me_debe ? `${c.cobrar < d.hoy ? "quedó pendiente" : "se viene"} la cuota de ${plataNeg(c.toca, d.config.moneda)}` : `quedó pendiente ${plataNeg(c.me_debe, d.config.moneda)}`}. Cuando puedas, avisame. ¡Gracias!` });
}
const contestarPedido = (id) => intentar(async () => {
  const v = await post("/api/negocio/mirar-pedido", { id });
  mensajePara(v.contacto ? `Contestarle a ${v.contacto}` : "Contestarle", v.telefono, { "Tomé el pedido": v.respuestas.tomado, "Ya está listo": v.respuestas.listo });
});
// Un mensaje para un cliente: se puede cambiar, y lo manda la persona. Sin su número, WhatsApp pregunta a quién.
function mensajePara(titulo, telefono, textos) {
  const tel = telefonoWa(telefono), clases = Object.keys(textos), elegir = el("div", { className: "opciones" });
  const campo = el("textarea", { rows: Math.min(11, Math.max(4, ...Object.values(textos).map((t) => t.split("\n").length + 1))), value: textos[clases[0]], "aria-label": "Mensaje" }), caja = el("dialog", { className: "cuadro" }), cerrar = () => { caja.close(); caja.remove(); };
  caja.append(marcoNeg(el("h2", { textContent: titulo }), el("p", { className: "tenue", textContent: "Timai no manda nada solo: lo mandás vos." }), clases.length > 1 ? elegir : null, campo, el("div", { className: "fila final" }, boton("Cerrar", cerrar), boton("Copiar", () => { copiar(campo.value); cerrar(); }, { ico: "copiar" }),
    el("a", { className: "btn primario", target: "_blank", rel: "noopener", href: "#", textContent: "Abrir WhatsApp", onclick: (e) => { e.currentTarget.href = `https://wa.me/${tel}?text=${encodeURIComponent(campo.value)}`; setTimeout(cerrar); } }))));
  clases.forEach((k, i) => { const b = el("button", { type: "button", textContent: k, onclick: () => { campo.value = textos[k]; [...elegir.children].forEach((x) => x.setAttribute("aria-pressed", String(x === b))); } }); b.setAttribute("aria-pressed", String(!i)); elegir.append(b); });
  caja.addEventListener("cancel", (e) => { e.preventDefault(); cerrar(); });
  document.body.append(caja); caja.showModal();
}

// Los gastos de todos los meses: se anotan una vez y después se pagan con un toque.
function formFijo(f, recargar) {
  return intentar(async () => {
    const r = await dialogo({ titulo: f ? "Gasto fijo" : "Nuevo gasto fijo", aceptar: "Guardar", campos: [{ id: "que", etiqueta: "¿Qué pagás?", valor: f?.que || "", ejemplo: "Alquiler" }, { id: "monto", etiqueta: "¿Cuánto por mes?", tipo: "numero", valor: montoCampo(f?.monto) }, { id: "dia", etiqueta: "¿Qué día vence?", tipo: "numero", valor: f?.dia || "", ejemplo: "10", ayuda: "Opcional. Timai te avisa ese día." }, { id: "cuotas", etiqueta: "¿Es una compra en cuotas? ¿Cuántas son?", tipo: "numero", valor: f?.cuotas || "", ejemplo: "12", ayuda: "Opcional. Al pagar la última, sale sola de la lista." }, { id: "van", etiqueta: "¿Cuántas habías pagado antes de anotarla acá?", tipo: "numero", valor: f?.van || "", ejemplo: "0" }] });
    if (r) { await post("/api/negocio/fijo", { ...(f ? { id: f.id } : {}), que: r.que, monto: r.monto, dia: r.dia || 0, cuotas: r.cuotas || 0, van: r.van || 0, desde: f?.desde || "" }); recargar(); }
  });
}
function gastosFijos(d, recargar) {
  const M = d.config.moneda, suma = (l) => plataNeg(l.reduce((s, f) => s + f.monto, 0), M), faltan = d.fijos.filter((f) => !f.pagado && !f.espera);
  const fila = (f) => {
    const mas = botonIcono("puntos", "Opciones", () => menu(mas, [{ ico: "lapiz", texto: "Cambiar", hacer: () => formFijo(f, recargar) }, { ico: "tacho", texto: "Sacar de la lista", peligro: true, hacer: () => intentar(async () => { if (await dialogo({ titulo: `¿Sacar «${f.que}»?`, texto: "Lo que ya pagaste queda anotado.", aceptar: "Sacar", peligro: true })) { await post("/api/negocio/borrar-fijo", { id: f.id }); recargar(); } }) }]));
    const tarde = !f.pagado && f.vence && f.vence < d.hoy, cuando = f.pagado ? "Pago" : f.espera ? `Empieza el ${+f.desde.slice(8)}/${+f.desde.slice(5, 7)}` : f.vence === d.hoy ? "Vence hoy" : tarde ? `Venció el ${f.dia}` : f.dia ? `El ${f.dia}` : "";
    return el("li", {}, el("div", {}, el("b", { textContent: f.que }), el("small", { textContent: `${plataNeg(f.monto, M)} por mes${f.cuotas ? ` · ${f.pagas} de ${f.cuotas} cuotas` : ""}` })), cuando ? el("em", { className: `etiqueta${tarde ? " mal" : ""}`, textContent: cuando }) : null,
      f.pagado ? null : boton("Ya lo pagué", () => intentar(async () => { aviso((await post("/api/negocio/pagar-fijo", { id: f.id })).texto, "ok"); recargar(); }), { ico: "tilde", clase: "btn chico" }), mas);
  };
  return el("section", { className: "tarjeta neg-fijos" }, el("div", { className: "tarjeta-cab" }, el("h2", { textContent: "Gastos fijos" }), boton("Agregar", () => formFijo(null, recargar), { ico: "mas", clase: "btn chico" })),
    el("p", { className: "tenue", textContent: !d.fijos.length ? "Alquiler, luz, internet o algo que compraste en cuotas: anotalos una vez y Timai te los recuerda cada mes." : `${suma(d.fijos)} por mes. ${faltan.length ? `Te falta pagar ${suma(faltan)}.` : d.fijos.some((f) => f.espera) ? "Este mes no te queda nada por pagar." : "Este mes ya pagaste todo."}` }), d.fijos.length ? el("ul", { className: "lista neg-lista" }, d.fijos.map(fila)) : null);
}

// ------------------------------------------------------------------ las seis pantallas
const leerVista = () => { try { return localStorage.getItem("neg-notas") === "semana" ? "semana" : "lista"; } catch { return "lista"; } };
const HOJAS_NEG = {
  inicio(d, recargar) {
    const M = d.config.moneda, t = d.total_mes, h = d.total_hoy, bajo = d.productos.filter((p) => p.stock != null && p.stock <= (p.minimo || 0)), vienen = d.notas.filter((n) => seCobra(n, d)).slice(0, 12), notas = d.notas.filter((n) => !n.hecha && !vienen.includes(n)).slice(0, 5), pagan = d.contactos.filter((c) => c.me_debe > 0 && c.cobrar && c.cobrar <= d.hoy), vencen = d.fijos.filter((f) => !f.pagado && f.vence && Date.parse(f.vence) - Date.parse(d.hoy) <= 2 * 864e5);
    const [idea, pedido] = IDEAS_NEG[Math.floor(Date.parse(d.hoy) / 864e5) % IDEAS_NEG.length];
    const caja = el("section", { className: "tarjeta neg-idea" }, el("h2", {}, icono("foco", 19), el("span", { textContent: "Una idea para hoy" })), el("p", { textContent: idea }), boton("Hacerla con Timai", () => alChat(pedido), { ico: "chispa" }));
    const crear = el("section", {}, el("h2", { textContent: "Crear" }), el("div", { className: "neg-crear" }, [CREAR[0][1][0], CREAR[0][1][1], CREAR[0][1][2], CREAR[0][1][3], CREAR[2][1][0], CREAR[2][1][5]].map((x) => botonCrear(x, d)), el("a", { className: "btn", href: "#/negocio/crear", textContent: "Ver todo" })));
    if (pideArranque(d)) return [arranqueNeg(d, recargar)];
    const vender = mostrador(d, recargar);
    if (!d.hay_algo && vender) return [vender, caja, crear];
    if (!d.hay_algo) return [el("section", { className: "tarjeta neg-empezar" }, el("h2", { textContent: "Anotá como hablás" }), el("p", { className: "tenue", textContent: "Escribilo arriba o decilo con el micrófono. Timai hace las cuentas." }),
      el("div", { className: "ideas izquierda" }, ["Vendí 3 tortas a 450", "Gasté 800 en harina", "Le vendí a Ana 2 tortas por 900, fiado", "Ana me pagó 500", "Pedido de Ana: 2 tortas para el sábado"].map((x) => el("button", { type: "button", className: "ficha", textContent: x, onclick: () => { const c = $(".neg-anotar input"); c.value = x; c.focus(); } })))), caja, crear];
    return [vender, vienen.length ? el("section", { className: "tarjeta neg-turnos" }, el("h2", { textContent: vienen.every((n) => n.para === d.hoy) ? "Turnos de hoy" : "Turnos" }), el("ul", { className: "lista neg-notas" }, vienen.map((n) => filaNota(n, recargar, d)))) : null, el("div", { className: "neg-cifras" }, subirNeg(cifra("Vendiste hoy", plataNeg(h.ventas, M), h.gastos ? `Gastaste ${plataNeg(h.gastos, M)}` : "", "", "#/negocio/caja"), h.ventas, M), cifra("Vendiste este mes", plataNeg(t.ventas, M), `Gastaste ${plataNeg(t.gastos, M)}`, "", "#/negocio/caja"),
      cifra(t.queda < 0 ? "Vas abajo este mes" : "Te queda este mes", plataNeg(t.queda, M), "Ventas menos gastos", t.queda < 0 ? "mal" : "bien", "#/negocio/caja"), cifra("Te deben", plataNeg(d.me_deben, M), d.debo ? `Debés ${plataNeg(d.debo, M)}` : d.senas ? `Tenés ${plataNeg(d.senas, M)} en señas` : "", "", "#/negocio/personas")),
      d.analisis.meta ? el("section", { className: "tarjeta" }, barraMeta(d, recargar)) : null,
      ...cumplesInicio(d),
      pagan.length ? el("a", { className: "neg-ojo", href: "#/negocio/personas" }, icono("persona", 17), el("span", { textContent: `Para cobrar: ${pagan.slice(0, 4).map((c) => `${c.nombre} ${plataNeg(c.toca, M)}`).join(", ")}${pagan.length > 4 ? "…" : ""}` })) : null,
      vencen.length ? el("a", { className: "neg-ojo", href: "#/negocio/caja" }, icono("reloj", 17), el("span", { textContent: `Para pagar: ${vencen.slice(0, 4).map((f) => `${f.que} ${plataNeg(f.monto, M)}`).join(", ")}${vencen.length > 4 ? "…" : ""}` })) : null,
      bajo.length ? el("a", { className: "neg-ojo", href: "#/negocio/productos" }, icono("capas", 17), el("span", { textContent: `Te falta reponer: ${bajo.slice(0, 4).map((p) => p.nombre).join(", ")}${bajo.length > 4 ? "…" : ""}` })) : null,
      el("div", { className: "dos-columnas" }, el("div", {}, barrasNeg(d), el("section", {}, el("h2", { textContent: "Lo último" }), d.movimientos.length ? listaMov(d.movimientos.slice(0, 6), d, recargar) : el("p", { className: "tenue", textContent: "Este mes todavía no anotaste nada." }))),
        el("div", {}, caja, notas.length ? el("section", { className: "tarjeta" }, el("h2", { textContent: "Para hacer" }), el("ul", { className: "lista neg-notas" }, notas.map((n) => filaNota(n, recargar, d)))) : null)), crear];
  },
  caja(d, recargar, estado) {
    const M = d.config.moneda, t = d.total_mes, mover = (n) => { const [a, m] = d.mes.split("-").map(Number), x = new Date(a, m - 1 + n, 15); estado.mes = `${x.getFullYear()}-${String(x.getMonth() + 1).padStart(2, "0")}`; recargar(); };
    const filtro = estado.filtro || "", l = d.movimientos.filter((m) => !filtro || (filtro === "fiado" ? m.fiado && (m.tipo === "venta" || m.tipo === "gasto") : (filtro === "sale") === SALE.includes(m.tipo)));
    const sig = botonIcono("adelante", "Mes siguiente", () => mover(1)); sig.disabled = d.mes >= d.hoy.slice(0, 7);
    return [el("div", { className: "fila" }, boton("Venta", () => formMovimiento(d, "venta", {}, recargar), { ico: "mas", clase: "btn primario" }), boton("Gasto", () => formMovimiento(d, "gasto", {}, recargar), { ico: "menos" }), boton("Me pagaron", () => formMovimiento(d, "cobro", {}, recargar)), boton("Pagué una deuda", () => formMovimiento(d, "pago", {}, recargar)), boton("Saqué plata", () => formMovimiento(d, "retiro", {}, recargar)), boton("Contar la caja", () => contarCaja(d, recargar)), el("span", { className: "espacio" }),
      boton("Bajar para Excel", () => intentar(async () => descargar(`cuentas-${d.hoy}.csv`, await api("/api/negocio/planilla"), "text/csv;charset=utf-8")), { ico: "bajar" })),
    el("div", { className: "neg-mes" }, botonIcono("volver", "Mes anterior", () => mover(-1)), el("h2", { textContent: mesNeg(d.mes) }), sig),
    el("div", { className: "neg-cifras" }, cifra("Vendiste", plataNeg(t.ventas, M)), cifra("Gastaste", plataNeg(t.gastos, M)), cifra(t.queda < 0 ? "Vas abajo" : "Te queda", plataNeg(t.queda, M), "Ventas menos gastos", t.queda < 0 ? "mal" : "bien"), cifra("Plata que se movió", plataNeg(t.entro - t.salio, M), `Entró ${plataNeg(t.entro, M)}, salió ${plataNeg(t.salio, M)}${t.retiros > 0 ? `. Para vos: ${plataNeg(t.retiros, M)}` : ""}`), d.efectivo && d.mes === d.hoy.slice(0, 7) ? cifraCaja(d) : null),
    comoVenis(d, recargar), d.mes === d.hoy.slice(0, 7) ? gastosFijos(d, recargar) : null,
    el("div", { className: "opciones" }, [["", "Todo"], ["entra", "Entra"], ["sale", "Sale"], ["fiado", "Fiado"]].map(([v, x]) => el("button", { type: "button", textContent: x, "aria-pressed": String(filtro === v), onclick: () => { estado.filtro = v; recargar(); } }))),
    l.length ? listaMov(l, d, recargar) : vacio("grafico", "Nada por acá", "Lo que anotes aparece en esta lista."),
    el("p", { className: "tenue neg-pie", textContent: "Lo fiado cuenta como venta, pero recién suma en «Plata que se movió» cuando te pagan. Lo que sacás para vos sale de la caja, pero no es un gasto del negocio. Los préstamos tampoco son venta ni gasto. Estas cuentas son tuyas: no reemplazan la factura ni al contador." })];
  },
  personas(d, recargar) {
    const M = d.config.moneda;
    const ver = (c) => intentar(async () => {
      const { movimientos } = await api(`/api/negocio/persona/${c.id}`), caja = el("dialog", { className: "cuadro ancho" }), cerrar = () => { caja.close(); caja.remove(); }, luego = () => { cerrar(); recargar(); };
      caja.append(marcoNeg(el("h2", { textContent: c.nombre }), el("p", { className: "tenue", textContent: [c.telefono, c.cumple ? `Cumple el ${diaCumple(c.cumple)}` : "", d.mensuales?.[c.id], c.nota].filter(Boolean).join(" · ") }), (c.cuotas || []).length ? el("div", { className: "neg-cuotas" }, el("b", { textContent: c.cuotas.length === 1 ? "Le queda 1 cuota" : `Le quedan ${c.cuotas.length} cuotas` }), el("ul", {}, c.cuotas.slice(0, 12).map((x) => el("li", { className: x.fecha < d.hoy ? "vencida" : "" }, el("span", { textContent: `${x.n} de ${x.de}` }), el("span", { textContent: `${x.fecha < d.hoy ? "Vencida: " : ""}${x.fecha.split("-").reverse().join("/")}` }), el("b", { textContent: plataNeg(x.monto, M) }))))) : null, movimientos.length ? listaMov(movimientos, d, luego) : el("p", { className: "tenue", textContent: "Todavía no hay cuentas con esta persona." }), el("div", { className: "fila final" }, boton("Cambiar datos", () => { cerrar(); formPersona(c, recargar); }, { ico: "lapiz" }), boton("Cerrar", cerrar, { clase: "btn primario" }))));
      caja.addEventListener("cancel", (e) => { e.preventDefault(); cerrar(); }); document.body.append(caja); caja.showModal();
    });
    const fila = (c) => {
      const mas = botonIcono("puntos", `Opciones de ${c.nombre}`, () => menu(mas, [{ ico: "ojo", texto: "Ver sus cuentas", hacer: () => ver(c) }, c.me_debe > 0 && { ico: "enviar", texto: "Mandarle su cuenta", hacer: () => cuentaDe(d, c) }, /falta|no le toca/.test(d.mensuales?.[c.id]) && { ico: "tilde", texto: "Me pagó el mes", hacer: () => intentar(async () => { aviso((await post("/api/negocio/escribir", { texto: `${c.nombre} me pagó el mes` })).texto); recargar(); }) }, c.cumple && { ico: "corazon", texto: "Saludo de cumpleaños", hacer: () => saludarCumple(c, d) }, c.cumple && { ico: "imagen", texto: "Tarjeta de cumpleaños", hacer: () => tarjetaCumple(c, d) }, { ico: "lapiz", texto: "Cambiar datos", hacer: () => formPersona(c, recargar) }, c.le_debo > 0 && { ico: "tilde", texto: "Le pagué", hacer: () => formMovimiento(d, "pago", { contacto: c.nombre, monto: c.le_debo }, recargar) },
        { ico: "tacho", texto: "Borrar", peligro: true, hacer: () => borrarNeg(`¿Borro a ${c.nombre}?`, "Sus ventas quedan en la caja, sin el nombre.", "borrar-contacto", c.id, recargar) }]));
      const debe = c.me_debe > 0;
      return el("li", {}, el("button", { type: "button", className: "neg-persona", onclick: () => ver(c) }, el("b", { textContent: c.nombre }), el("small", { className: "tenue", textContent: [debe && c.cobrar ? (c.cobrar < d.hoy ? `Te iba a pagar: ${diaNeg(c.cobrar, d.hoy).toLowerCase()}` : `Te paga ${paraNeg(c.cobrar, d.hoy)[0].replace(/^Para /, "")}`) : "", (c.cuotas || []).length ? (c.cuotas.length === 1 ? "Queda 1 cuota" : `Quedan ${c.cuotas.length} cuotas`) : "", d.mensuales?.[c.id], c.telefono, c.ultima ? `Última vez: ${diaNeg(c.ultima, d.hoy).toLowerCase()}` : ""].filter(Boolean).join(" · ") || "Sin cuentas" })),
        el("strong", { className: debe || c.le_debo > 0 ? "" : "tenue", textContent: debe ? `Te debe ${plataNeg(c.me_debe, M)}` : c.le_debo > 0 ? `Le debés ${plataNeg(c.le_debo, M)}` : c.me_debe < 0 ? `${plataNeg(-c.me_debe, M)} a favor` : d.mensuales?.[c.id]?.includes("falta") ? "Falta el mes" : "Al día" }),
        debe ? boton("Me pagó", () => formMovimiento(d, "cobro", { contacto: c.nombre, monto: c.toca }, recargar), { clase: "btn chico" }) : null, debe ? boton("Recordarle", () => recordarle(c, d), { clase: "btn chico" }) : null, mas);
    };
    const l = [...d.contactos].sort((a, b) => (b.me_debe > 0 ? b.me_debe : 0) - (a.me_debe > 0 ? a.me_debe : 0));
    return [el("div", { className: "fila" }, boton("Agregar", () => formPersona({}, recargar), { ico: "mas", clase: "btn primario" }), el("span", { className: "espacio" }), d.me_deben ? el("strong", { textContent: `Te deben ${plataNeg(d.me_deben, M)}` }) : null, d.debo ? el("span", { className: "tenue", textContent: `Debés ${plataNeg(d.debo, M)}` }) : null),
      l.length ? el("ul", { className: "lista neg-lista" }, l.map(fila)) : vacio("persona", "Todavía no hay nadie", `Se agregan solos cuando anotás «${conTurnos(d) ? "le cobré a Ana" : "le vendí a Ana"} 1 ${ejemploNeg(d)}, fiado».`)];
  },
  productos(d, recargar) {
    const M = d.config.moneda;
    return [el("div", { className: "fila" }, boton("Agregar", () => formProducto({}, recargar), { ico: "mas", clase: "btn primario" }), d.productos.length ? boton("Hacer la lista de precios", () => listaPrecios(d), { ico: "archivo" }) : null),
      d.productos.length ? el("ul", { className: "lista neg-lista" }, d.productos.map((p) => {
        const falta = p.stock != null && p.stock <= (p.minimo || 0), mas = botonIcono("puntos", `Opciones de ${p.nombre}`, () => menu(mas, [{ ico: "lapiz", texto: "Cambiar", hacer: () => formProducto(p, recargar) }, { ico: "capas", texto: "Qué lleva", hacer: () => receta(d, p, recargar) }, { ico: "chispa", texto: "Hacerle un post", hacer: () => alChat(`Escribime un post para vender «${p.nombre}», corto y con gracia. Decime también qué foto sacar.`) }, { ico: "tacho", texto: "Borrar", peligro: true, hacer: () => borrarNeg(`¿Borro «${p.nombre}»?`, "Las ventas que ya anotaste quedan.", "borrar-producto", p.id, recargar) }]));
        return el("li", {}, el("button", { type: "button", className: "neg-persona", onclick: () => formProducto(p, recargar) }, el("b", { textContent: p.nombre }), el("small", { className: falta ? "mal" : "tenue", textContent: p.stock == null ? "Sin llevar la cantidad" : `Quedan ${cuantoNeg(p.stock)}${p.unidad ? { kg: " kilos", l: " litros", m: " metros" }[p.unidad] : ""}${falta ? ": hay que reponer" : ""}` }), promoDe(p, M) ? el("small", { className: "tenue", textContent: `Promo: ${promoDe(p, M)}` }) : null, p.antes ? el("small", { className: "tenue", textContent: `En oferta. ${hastaOferta(p)}; después, ${plataNeg(p.antes, M)}` }) : null, proximaOferta(p) ? el("small", { className: "tenue", textContent: `Oferta programada: ${plataNeg(proximaOferta(p).precio, M)}. ${proximaOferta(p).dias}` }) : null, p.costo && p.precio ? el("small", { className: p.costo >= p.precio ? "mal" : "tenue", textContent: p.costo > p.precio ? `Perdés ${plataNeg(p.costo - p.precio, M)} en cada venta` : p.costo === p.precio ? "No te deja nada" : `Te deja ${plataNeg(p.precio - p.costo, M)} por venta` }) : null), el("strong", { textContent: p.precio ? precioDe(p, M) : "Sin precio" }), mas);
      })) : vacio("capas", "Cargá lo que vendés", "Con el precio puesto alcanza con decir «vendí 1» y el nombre, y Timai saca la cuenta."), listaInsumos(d, recargar)];
  },
  notas(d, recargar, estado) {
    const campo = el("textarea", { rows: 2, placeholder: conTurnos(d) ? `Turno de Ana: ${ejemploNeg(d)}, el sábado a las 15` : `Pedido de Ana: 1 ${ejemploNeg(d)} para el sábado`, "aria-label": "Anotación nueva" });
    const guardar = () => campo.value.trim() ? intentar(async () => { const r = await post("/api/negocio/nota", { texto: campo.value, pedido: 1 }); if (r.texto) aviso(r.texto, "ok"); campo.value = ""; recargar(); }) : campo.focus();
    campo.onkeydown = (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); guardar(); } };
    estado.vista ||= leerVista();
    const vistas = el("div", { className: "opciones" }, [["lista", "Lista"], ["semana", "Semana"]].map(([k, t]) => { const b = el("button", { type: "button", textContent: t, onclick: () => { estado.vista = k; try { localStorage.setItem("neg-notas", k); } catch { /* sin guardar */ } recargar(); } }); b.setAttribute("aria-pressed", String(k === estado.vista)); return b; }));
    if (estado.vista === "semana") return [vistas, vistaSemana(d, recargar, estado)];
    return [vistas, el("div", { className: "neg-nueva" }, campo, boton("Guardar", guardar, { clase: "btn primario" })), d.notas.length ? el("ul", { className: "lista neg-notas" }, d.notas.map((n) => filaNota(n, recargar, d))) : vacio("lapiz", "Sin anotaciones", "Escribí lo que no te querés olvidar, o pegá un pedido que te llegó por WhatsApp. Si decís para qué día es, Timai lo ordena por fecha.")];
  },
  crear(d) { return CREAR.map(([titulo, l]) => el("section", {}, el("h2", { textContent: titulo }), el("div", { className: "neg-crear" }, l.map((x) => botonCrear(x, d))))); },
};
const botonCrear = ([ico, nombre, que], d) => boton(nombre, () => (que === "placa" ? placaRedes(d) : que === "video" ? placaRedes(d, null, "", true) : que === "qr" ? placaRedes(d, null, "qr") : que === "carrusel" ? carrusel(d) : que === "cartel" ? cartel(d) : que === "etiquetas" ? etiquetas(d) : que === "recibo" ? recibo(d) : que === "promo" ? armarPromo(d) : que === "sorteo" ? sorteo(d) : que === "saludo" ? abrirSaludo(d) : que === "volver" ? traerlos(d) : que === "semana" ? semanaPosts(d) : que === "precio" ? ponerPrecio(d) : que === "presupuesto" ? presupuesto(d) : que === "lista" ? listaPrecios(d) : que === "pagina" ? paginaDe(d) : que[0] === "#" ? ir(que) : alChat(que)), { ico });
const TITULOS_NEG = { caja: ["Caja", "Todo lo que entra y lo que sale."], personas: ["Clientes", "Quién te compra, quién te debe y a quién le debés."], productos: ["Productos", "Lo que vendés, a cuánto y cuánto te queda."], notas: ["Anotaciones", "Turnos, pedidos, ideas y pendientes."], crear: ["Crear", "Imágenes, precios y textos para tu negocio. Los textos quedan escritos en el chat, para que los cambies antes de mandarlos."] };

Vistas.negocio = {
  montar(raiz, [hoja]) {
    if (!Object.hasOwn(HOJAS_NEG, hoja || "")) hoja = "inicio";
    const estado = {}, titulo = el("div"), cuerpo = el("div", { className: "neg-cuerpo" });
    let vivo = true, turno = 0, luego = null;
    const recargar = async () => {
      const n = ++turno, d = await intentar(() => api(`/api/negocio?mes=${estado.mes || ""}`));
      if (!vivo || n !== turno || !d) return;
      const [t, b] = TITULOS_NEG[hoja] || [d.config.nombre || "Mi negocio", d.config.rubro || "Tus cuentas y tus ideas, en un solo lugar."];
      const borrador = $("textarea", cuerpo)?.value;   // si llega un cambio de otro lado, no se pierde lo que estaba escribiendo
      titulo.replaceChildren(cabecera(t, b, ...(hoja === "inicio" && !pideArranque(d) ? [boton("Celular", () => celularNeg(d, recargar), { ico: "celular", titulo: "Pasar tus precios al celular y traer lo que vendiste" }), boton("Copias", () => copiasNeg(recargar), { ico: "archivo", titulo: "Copias de seguridad" }), boton("Datos del negocio", async () => { if (await datosNegocio()) recargar(); }, { ico: "ajustes" })] : [])));
      cuerpo.replaceChildren(...HOJAS_NEG[hoja](d, recargar, estado).filter(Boolean));
      if (borrador && $("textarea", cuerpo)) $("textarea", cuerpo).value = borrador;
    };
    raiz.append(titulo, hoja === "inicio" || hoja === "caja" ? cuadroAnotar(recargar) : "", cuerpo);
    recargar();
    return { alEvento(tipo) { if (tipo === "negocio") { clearTimeout(luego); luego = setTimeout(recargar, 120); } }, salir() { vivo = false; clearTimeout(luego); } };
  },
};
