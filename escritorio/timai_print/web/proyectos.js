"use strict";
// Proyectos: juntan charlas, instrucciones, una carpeta de la PC y diseños.

// Para no arrancar de una hoja en blanco: cada una ya trae escrito qué tiene que saber Timai.
const PLANTILLAS = [
  ["libro", "Estudiar para una prueba", "Te explica, te toma y te arma tarjetas.", { nombre: "Prueba de ", instrucciones: "Estoy estudiando para una prueba. Explicame corto y con ejemplos, después haceme preguntas de a una y corregime. Cuando ayude, usá cuestionarios, tarjetas o gráficos." }],
  ["grafico", "Feria de ciencias", "La idea, el experimento, el afiche.", { nombre: "Feria de ciencias", instrucciones: "Es un proyecto para la feria de ciencias. Ayudame con la pregunta, la hipótesis, los materiales, los pasos seguros y cómo contarlo. No inventes resultados: los mido yo." }],
  ["globo", "Mi página web", "Pantallas, textos y colores juntos.", { nombre: "Mi página", instrucciones: "Estoy haciendo una página web. Mantené siempre los mismos colores, letras y tono. Que se vea bien en el celular." }],
  ["juego", "Un videojuego", "Reglas, niveles y personajes.", { nombre: "Mi juego", instrucciones: "Estoy haciendo un juego para jugar en el navegador. Acordate de las reglas y los personajes que vamos definiendo. Un cambio por vez, así lo pruebo." }],
  ["impresora", "Algo para imprimir en 3D", "Medidas, ideas y ajustes.", { nombre: "Pieza 3D", instrucciones: "Estoy diseñando una pieza para imprimir en 3D. Preguntame las medidas que falten, pensá en las tolerancias y avisame si algo va a necesitar soportes." }],
  ["corazon", "Un cumpleaños", "Invitación, lista y presupuesto.", { nombre: "Cumpleaños", instrucciones: "Estoy organizando un cumpleaños. Ayudame con la invitación, la lista de cosas, los horarios y el presupuesto. Preguntame cuántos somos antes de calcular." }],
];

async function crearProyecto(base = {}) {
  let carpeta = "";
  const donde = el("small", { textContent: "Se crea una carpeta nueva en Documentos\\Timai." });
  const cuerpo = el("div", { className: "campo" }, el("span", { textContent: "Carpeta" }), donde,
    boton("Usar una carpeta que ya tengo", () => intentar(async () => {
      const r = await post("/api/carpeta/elegir");
      if (r.carpeta) { carpeta = r.carpeta; donde.textContent = r.carpeta; }
    }), { ico: "carpeta", clase: "btn chico" }));
  const r = await dialogo({ titulo: "Proyecto nuevo", aceptar: "Crear", cuerpo, campos: [
    { id: "nombre", etiqueta: "Nombre", valor: base.nombre, ejemplo: "Feria de ciencias" },
    { id: "instrucciones", etiqueta: "¿Qué tiene que saber Timai de este proyecto? (opcional)", tipo: "largo", filas: base.instrucciones ? 5 : 3, valor: base.instrucciones, ejemplo: "Es para 2° de liceo. Respondé corto y con ejemplos." }] });
  if (!r) return null;
  if (!r.nombre) { aviso("Ponele un nombre al proyecto.", "alerta"); return null; }
  return intentar(async () => (await post("/api/proyectos", { ...r, carpeta })).proyecto);
}

async function borrarProyecto(p) {
  if (!(await confirmar("¿Sacar este proyecto de Timai?", `Se borran las charlas de «${p.nombre}». Los archivos de la carpeta quedan donde están.`, "Sacar", true))) return;
  await intentar(async () => { await post(`/api/proyectos/${p.id}`, { borrar: true }); document.dispatchEvent(new CustomEvent("charlas")); ir("#/proyectos"); });
}

Vistas.proyectos = {
  montar(raiz, [pid]) { return pid ? unProyecto(raiz, pid) : listaProyectos(raiz); },
};

function listaProyectos(raiz) {
  const nuevo = async (base) => { const p = await crearProyecto(base); if (p) ir(`#/proyectos/${p.id}`); };
  const grilla = el("div", { className: "grilla" });
  raiz.append(cabecera("Proyectos", "Todo lo de un tema en un solo lugar: charlas, archivos y diseños.", boton("Proyecto nuevo", () => nuevo(), { ico: "mas", clase: "btn primario" })), grilla,
    el("section", { className: "inicio-abajo" }, el("header", {}, el("h2", { textContent: "Empezá con uno ya pensado" })), el("div", { className: "ideas-grandes" }, PLANTILLAS.map(([i, t, d, b]) => el("button", { type: "button", onclick: () => nuevo(b) }, el("i", {}, icono(i, 21)), el("span", {}, el("b", { textContent: t }), el("small", { textContent: d })))))));
  intentar(async () => {
    const { proyectos } = await api("/api/proyectos");
    if (!proyectos.length) return grilla.remove();
    grilla.append(...proyectos.map((p) => el("a", { className: "tarjeta enlace", href: `#/proyectos/${p.id}` }, icono("proyectos", 22), el("h3", { textContent: p.nombre }),
      el("p", { className: "tenue dos", textContent: p.instrucciones || p.carpeta }),
      el("small", { className: "tenue", textContent: `${p.charlas} ${p.charlas === 1 ? "charla" : "charlas"} · ${p.disenos} ${p.disenos === 1 ? "diseño" : "diseños"} · ${hace(p.tocado)}` }))));
  });
}

function unProyecto(raiz, pid) {
  const cuerpo = el("div", { className: "dos-columnas" });
  raiz.append(cuerpo);
  intentar(async () => {
    const d = await api(`/api/proyectos/${encodeURIComponent(pid)}`).catch((e) => { ir("#/proyectos"); throw e; });
    let p = d.proyecto;
    const cambiar = async (c) => { p = (await post(`/api/proyectos/${pid}`, c)).proyecto; };
    const nombre = el("h1", { textContent: p.nombre });
    const opciones = botonIcono("puntos", "Opciones del proyecto", () => menu(opciones, [
      { ico: "lapiz", texto: "Cambiar nombre", hacer: async () => { const r = await dialogo({ titulo: "Nombre del proyecto", aceptar: "Guardar", campos: [{ id: "nombre", etiqueta: "Nombre", valor: p.nombre }] }); if (r?.nombre) intentar(async () => { await cambiar({ nombre: r.nombre }); nombre.textContent = p.nombre; }); } },
      { ico: "tacho", texto: "Sacar de Timai", peligro: true, hacer: () => borrarProyecto(p) }]));
    raiz.prepend(el("header", { className: "vista-titulo" }, el("div", {}, el("a", { className: "volver", href: "#/proyectos" }, icono("volver", 15), "Proyectos"), nombre),
      el("div", { className: "fila" }, el("a", { className: "btn primario", href: `#/codigo/${pid}` }, icono("codigo"), el("span", { textContent: "Abrir en Código" })), opciones)));

    const red = redactor({ ejemplo: `Preguntá algo sobre ${p.nombre}…`, alEnviar: async (texto, x) => {
      const f = new Flujo({ proyecto: pid, texto, adjuntos: x.adjuntos || [], pensar: x.pensar });
      f.oyente = { llega: (_, y) => { if (y.t === "inicio") { f.oyente = null; ir(`#/chat/${y.charla.id}`); } else if (y.t === "error") aviso(y.texto, "error"); } };
      f.correr();
    } });
    const charlas = el("ul", { className: "lista" });
    const pintarCharlas = (l) => charlas.replaceChildren(...(l.length ? l.map((c) => el("li", {}, icono("chat", 17), el("a", { href: `#/chat/${c.id}`, textContent: c.titulo }), el("small", { className: "tenue", textContent: hace(c.tocado) }))) : [el("li", { className: "tenue", textContent: "Todavía no charlaron de esto. Escribí arriba para empezar." })]));
    pintarCharlas(d.charlas);

    const inst = el("textarea", { "aria-label": "Instrucciones del proyecto", rows: 6, value: p.instrucciones || "", placeholder: "Lo que Timai tiene que tener en cuenta siempre en este proyecto." });
    const guardar = boton("Guardar", () => intentar(async () => { await cambiar({ instrucciones: inst.value }); guardar.disabled = true; aviso("Guardado.", "ok"); }), { clase: "btn chico primario" });
    guardar.disabled = true;
    inst.oninput = () => (guardar.disabled = inst.value === p.instrucciones);
    const carpeta = el("p", { className: "ruta", textContent: p.carpeta }), archivos = archivosDelProyecto(pid, d);
    cuerpo.append(
      el("div", {}, red.nodo, el("h2", { textContent: "Charlas" }), charlas),
      el("div", {},
        el("section", { className: "tarjeta" }, el("h2", { textContent: "Instrucciones" }), inst, el("div", { className: "fila final" }, guardar)),
        archivos.nodo,
        el("section", { className: "tarjeta" }, el("h2", { textContent: "Carpeta" }), el("p", { className: "tenue", textContent: "Los archivos están acá, en tu PC." }), carpeta,
          el("div", { className: "fila" }, boton("Abrir la carpeta", () => intentar(() => post(`/api/codigo/${pid}/mostrar`)), { ico: "carpeta", clase: "btn chico" }),
            boton("Cambiar", () => intentar(async () => { const r = await post("/api/carpeta/elegir"); if (r.carpeta) { await cambiar({ carpeta: r.carpeta }); carpeta.textContent = p.carpeta; archivos.mirar(); } }), { clase: "btn chico" }))),
        el("section", { className: "tarjeta" }, el("div", { className: "tarjeta-cab" }, el("h2", { textContent: "Diseños" }), el("a", { className: "btn chico", href: `#/diseno/nuevo/${pid}`, textContent: "Diseño nuevo" })),
          d.disenos.length ? el("div", { className: "minis" }, d.disenos.map(miniDiseno)) : el("p", { className: "tenue", textContent: "Todavía no hay ninguno." }))));
    red.foco();
  });
  return {};
}

// Los archivos de la carpeta: se ven, se abren y se agregan soltándolos acá.
const LEE_TIMAI = /\.(pdf|docx|xlsx|pptx|odt|ods|odp|txt|md|csv|json|html?|css|js|py)$/i;
function archivosDelProyecto(pid, d) {
  const lista = el("ul", { className: "lista" }), mas = boton("", () => { todos = true; pintar(); }, { clase: "btn chico" });
  const elegir = el("input", { type: "file", multiple: true, hidden: true });
  let hay = d.archivos || [], cortado = d.cortado, falta = d.falta, todos = false;
  const pintar = () => {
    const van = todos ? hay : hay.slice(0, 8);
    lista.replaceChildren(...(van.length ? van.map((a) => el("li", {}, icono("archivo", 17),
      el("a", { href: "#", textContent: a.ruta, title: "Abrir", onclick: (e) => { e.preventDefault(); intentar(async () => { const r = await post(`/api/codigo/${pid}/abrir`, { ruta: a.ruta }); if (r.nota) aviso(r.nota); }); } }))) :
      [el("li", { className: "tenue", textContent: falta || "Todavía no hay ninguno. Soltá acá tus apuntes, un PDF o una planilla." })]));
    mas.hidden = todos || hay.length <= 8;
    mas.textContent = `Ver los ${hay.length}${cortado ? " primeros" : ""}`;
  };
  const mirar = () => intentar(async () => { ({ archivos: hay, cortado, falta } = await api(`/api/proyectos/${encodeURIComponent(pid)}`)); pintar(); });
  const sumar = (fs) => intentar(async () => {
    let bien = 0, iguales = 0, sinLeer = "";
    for (const f of fs) {
      try {
        const r = await api(`/api/proyectos/${encodeURIComponent(pid)}/sumar?nombre=${encodeURIComponent(f.name)}`, { method: "POST", headers: { "Content-Type": "application/octet-stream" }, body: f });
        if (r.nuevo) bien++; else iguales++;
        if (!LEE_TIMAI.test(f.name)) sinLeer = f.name;
      } catch (e) { aviso(e.message, "error"); }
    }
    if (bien) aviso(sinLeer ? `Listo, pero «${sinLeer}» no lo puedo leer: queda guardado ahí.` : bien === 1 ? "Listo, ya lo puedo leer." : `Listo, agregué ${bien} archivos.`, sinLeer ? "alerta" : "ok");
    else if (iguales) aviso("Ese ya estaba.", "ok");
    await mirar();
  });
  elegir.onchange = () => { const fs = [...elegir.files]; elegir.value = ""; if (fs.length) sumar(fs); };
  const nodo = el("section", { className: "tarjeta suelta-archivos" }, el("div", { className: "tarjeta-cab" }, el("h2", { textContent: "Archivos" }), boton("Agregar", () => elegir.click(), { ico: "mas", clase: "btn chico" })),
    el("p", { className: "tenue", textContent: "Preguntá por ellos en la charla: Timai lee PDF, Word, Excel, PowerPoint y textos, y le pasa a la IA solo las partes que hacen falta." }), lista, mas, elegir);
  nodo.addEventListener("dragover", (e) => { if (![...e.dataTransfer.types].includes("Files")) return; e.preventDefault(); nodo.classList.add("encima"); });
  nodo.addEventListener("dragleave", (e) => { if (!nodo.contains(e.relatedTarget)) nodo.classList.remove("encima"); });
  nodo.addEventListener("drop", (e) => { nodo.classList.remove("encima"); const fs = [...e.dataTransfer.files]; if (fs.length) { e.preventDefault(); e.stopPropagation(); sumar(fs); } });
  pintar();
  return { nodo, mirar };
}
