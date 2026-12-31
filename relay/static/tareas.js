"use strict";
// Tareas programadas (corren en el servidor de Timai, con la PC apagada) y recordatorios de esta PC.

const DIAS_T = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"];
const ZONA = Intl.DateTimeFormat().resolvedOptions().timeZone || "America/Montevideo";
const TIPOS_TAREA = {
  recordatorio: { nombre: "Recordatorio", ico: "reloj", que: "Te avisa en el celular y en la PC." },
  clima: { nombre: "Clima", ico: "nube", que: "Cómo va a estar el día en tu ciudad." },
  web: { nombre: "Vigilar una página", ico: "globo", que: "Te avisa si se cae, si cambia o si aparece algo." },
  noticias: { nombre: "Noticias", ico: "archivo", que: "Los títulos de un diario o blog (dirección RSS)." },
  ia: { nombre: "Pedirle algo a Timai", ico: "chispa", que: "Lo hace la IA de Timai, a la hora que elijas." },
};
const SUGERIDAS = [
  { nombre: "El clima, cada mañana", tipo: "clima", cuando: { tipo: "dias", dias: [0, 1, 2, 3, 4, 5, 6], hora: "07:30" } },
  { nombre: "Avisame si mi página se cae", tipo: "web", datos: { modo: "caida" }, cuando: { tipo: "cada", horas: 1 } },
  { nombre: "Noticias del día", tipo: "noticias", datos: { url: "https://feeds.bbci.co.uk/mundo/rss.xml" }, cuando: { tipo: "dias", dias: [0, 1, 2, 3, 4], hora: "08:00" } },
  { nombre: "Plan de estudio del domingo", tipo: "ia", datos: { pedido: "Armame un plan de estudio para la semana, con bloques de 40 minutos por día y descansos." }, cuando: { tipo: "dias", dias: [6], hora: "18:00" } },
];
function cuandoTexto(c) {
  if (c.tipo === "agenda" && c.texto) return c.texto[0].toUpperCase() + c.texto.slice(1);
  if (c.tipo === "cada") return c.horas === 1 ? "Cada hora" : c.horas % 24 === 0 ? (c.horas === 24 ? "Una vez por día" : `Cada ${c.horas / 24} días`) : `Cada ${c.horas} horas`;
  if (c.tipo === "una") return `Una vez, el ${new Date(`${c.fecha}T${c.hora}`).toLocaleDateString("es-UY", { day: "numeric", month: "long" })} a las ${c.hora}`;
  const d = c.dias.join("");
  return `${d === "0123456" ? "Todos los días" : d === "01234" ? "De lunes a viernes" : d === "56" ? "Sábados y domingos" : c.dias.map((x) => DIAS_T[x]).join(", ")} a las ${c.hora}`;
}
const fechaCorta = (t) => new Date(t * 1000).toLocaleString("es-UY", { weekday: "short", day: "numeric", hour: "2-digit", minute: "2-digit", hour12: false });

// Formulario para crear o editar. Devuelve los datos de la tarea o null.
function formularioTarea(t) {
  return new Promise((ok) => {
    const d = el("dialog", { className: "cuadro ancho" }), datos = { ...(t.datos || {}) }, c = t.cuando || { tipo: "dias", dias: [0, 1, 2, 3, 4], hora: "08:00" };
    let tipo = t.tipo || "recordatorio", forma = c.tipo, dias = new Set(c.dias || [0, 1, 2, 3, 4]);
    const nombre = el("input", { value: t.nombre || "", placeholder: "Se completa solo si lo dejás vacío" });
    const zonaTipo = el("div"), zonaCuando = el("div"), error = el("p", { className: "error-form", role: "alert", hidden: true });
    const campo = (titulo, nodo, ayuda) => el("label", { className: "campo" }, el("span", { textContent: titulo }), nodo, ayuda ? el("small", { textContent: ayuda }) : null);
    const atado = (tag, clave, props) => { const n = el(tag, { value: datos[clave] || "", ...props }); n.oninput = () => (datos[clave] = n.value); return n; };
    const tipos = el("div", { className: "tipos-tarea", role: "radiogroup", "aria-label": "Qué hace" });
    const pintarTipo = () => {
      tipos.replaceChildren(...Object.entries(TIPOS_TAREA).map(([k, v]) => el("button", { type: "button", role: "radio", "aria-checked": String(k === tipo), title: v.que, onclick: () => { tipo = k; pintarTipo(); } }, icono(v.ico, 18), el("span", { textContent: v.nombre }))));
      const f = [el("p", { className: "tenue", textContent: TIPOS_TAREA[tipo].que })];
      if (tipo === "recordatorio") f.push(campo("Qué te recuerdo", atado("input", "texto", { placeholder: "Sacar al perro" })));
      if (tipo === "clima") f.push(campo("Ciudad", atado("input", "ciudad", { placeholder: app.config?.asistente?.ciudad || "Montevideo" })));
      if (tipo === "noticias") f.push(campo("Dirección RSS", atado("input", "url", { placeholder: "https://…/rss.xml" })));
      if (tipo === "ia") f.push(campo("Qué tiene que hacer", atado("textarea", "pedido", { rows: 4, placeholder: "Contame un dato curioso de ciencia en tres renglones." }), "Si hace falta, busca en internet: podés pedirle noticias, precios o resultados. No ve lo que tenés guardado en la compu."));
      if (tipo === "web") {
        datos.modo ||= "caida";
        const que = el("select", { onchange: () => { datos.modo = que.value; pintarTipo(); } }, [["caida", "Se cae o vuelve"], ["cambia", "Cambia algo"], ["contiene", "Aparece un texto"]].map(([v, n]) => el("option", { value: v, textContent: n, selected: v === datos.modo })));
        f.push(campo("Página", atado("input", "url", { placeholder: "timaitec.com" })), campo("Avisame cuando", que));
        if (datos.modo === "contiene") f.push(campo("Texto a buscar", atado("input", "texto", { placeholder: "Entradas disponibles" })));
      }
      zonaTipo.replaceChildren(...f);
    };
    const hora = el("input", { type: "time", value: c.hora || "08:00" }), hoy = new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10);
    const fecha = el("input", { type: "date", value: c.fecha || hoy, min: hoy }), horas = el("select", {}, [1, 2, 3, 6, 12, 24, 48, 168].map((h) => el("option", { value: h, textContent: cuandoTexto({ tipo: "cada", horas: h }), selected: h === (c.horas || 6) })));
    const pintarCuando = () => zonaCuando.replaceChildren(
      el("div", { className: "opciones" }, [["dias", "Días y hora"], ["una", "Una sola vez"], ["cada", "Cada tanto"], ...(c.tipo === "agenda" ? [["agenda", "Como está"]] : [])].map(([v, n]) => el("button", { type: "button", textContent: n, "aria-pressed": String(v === forma), onclick: () => { forma = v; pintarCuando(); } }))),
      forma === "agenda" ? el("p", { textContent: cuandoTexto(c) }) : forma === "cada" ? campo("Cada cuánto", horas) : el("div", { className: "fila" },
        forma === "una" ? campo("Fecha", fecha) : el("div", { className: "dias", role: "group", "aria-label": "Días" }, DIAS_T.map((n, i) => el("button", { type: "button", textContent: n, "aria-pressed": String(dias.has(i)), onclick: () => { dias.has(i) ? dias.delete(i) : dias.add(i); pintarCuando(); } }))), campo("Hora", hora)));
    const guardar = el("button", { className: "btn primario", textContent: t.id ? "Guardar" : "Programar" });
    const fin = (v) => { d.close(); d.remove(); ok(v); };
    d.append(el("form", { onsubmit: async (ev) => {
      ev.preventDefault();
      guardar.disabled = true; error.hidden = true;
      const cuando = forma === "agenda" ? { tipo: forma, repite: c.repite } : forma === "cada" ? { tipo: forma, horas: +horas.value } : forma === "una" ? { tipo: forma, fecha: fecha.value, hora: hora.value } : { tipo: forma, dias: [...dias].sort(), hora: hora.value };
      if (tipo === "clima" && !datos.ciudad) datos.ciudad = app.config?.asistente?.ciudad || "Montevideo";
      const solo = (datos.texto || datos.pedido || datos.ciudad || datos.url || "").replace(/^https?:\/\//, "").slice(0, 60);
      try { fin(await post("/api/tareas", { id: t.id, nombre: nombre.value.trim() || (tipo === "recordatorio" || tipo === "ia" ? solo : `${TIPOS_TAREA[tipo].nombre}: ${solo}`), tipo, datos, cuando, zona: ZONA })); }
      catch (e) { error.textContent = e.message; error.hidden = false; guardar.disabled = false; }
    } }, el("h2", { textContent: t.id ? "Editar tarea" : "Tarea nueva" }), tipos, zonaTipo, el("div", { className: "campo" }, el("span", { textContent: "Cuándo" }), zonaCuando), campo("Nombre", nombre), error,
      el("div", { className: "fila final" }, boton("Cancelar", () => fin(null)), guardar)));
    pintarTipo(); pintarCuando();
    d.addEventListener("cancel", (e) => { e.preventDefault(); fin(null); });
    document.body.append(d); d.showModal();
  });
}

// Que los recordatorios de la PC lleguen al celular cuando está apagada. Viene apagado: así sus textos no salen de la PC.
function alCelular() {
  const c = el("input", { type: "checkbox", role: "switch", checked: !!app.config?.asistente?.al_celular }), nota = el("p", { className: "tenue", role: "status", hidden: true });
  const decir = (r) => { nota.textContent = r?.prendido && !r.celulares ? "Falta un paso: entrá a Timai en el celular con tu misma cuenta y prendé los avisos." : ""; nota.hidden = !nota.textContent; };
  c.onchange = async () => {
    c.disabled = true;
    try { const r = await post("/api/recordatorios/celular", { prender: c.checked }); if (app.config?.asistente) app.config.asistente.al_celular = r.prendido; decir(r); if (!r.prendido || r.celulares) aviso(r.prendido ? "Listo. Con la PC apagada, te aviso en el celular." : "Listo. Ya no quedan en el servidor.", "ok"); }
    catch (e) { c.checked = !c.checked; aviso(e.message, "error"); }
    c.disabled = false;
  };
  return el("section", { className: "tarjeta" }, el("label", { className: "llave" }, el("div", {}, el("b", { textContent: "Avisarme en el celular si la PC está apagada" }), el("small", { className: "tenue", textContent: "Los de los próximos 7 días se guardan en el servidor de Timai hasta que suenan. Los de «cada dos horas» suenan solo en la PC." })), c), nota);
}

Vistas.tareas = {
  montar(raiz) {
    const lista = el("div", { className: "tareas" }), bandeja = el("div"), locales = el("ul", { className: "lista" }), llaveCelu = el("div", { style: "margin-top:14px" }), ideas = el("div", { className: "ideas-grandes" });
    const nueva = async (t = {}) => { const d = await formularioTarea(t); if (d) { pintar(d); aviso(t.id ? "Tarea guardada." : "Listo, quedó programada.", "ok"); } };
    const hacer = (t, que) => intentar(async () => { pintar(await post(`/api/tareas/${t.id}/${que}`)); if (que === "correr") aviso("Haciéndola… el resultado aparece acá abajo.", "ok"); });
    raiz.append(cabecera("Tareas", "Corren en el servidor de Timai, aunque tengas todo apagado, y te avisan. También podés pedirlas en el chat: «todos los días a las 8 mandame las noticias».", boton("Tarea nueva", () => nueva(), { ico: "mas", clase: "btn primario" })),
      lista, bandeja, el("h2", { textContent: "Ideas para empezar" }), ideas);
    if (!app.celular) raiz.append(el("h2", { textContent: "Recordatorios de esta PC" }), locales, el("p", { className: "tenue", textContent: "Pedilos en el chat: «recordame a las 18:30 sacar al perro». Suenan mientras Timai esté abierto." }), llaveCelu);
    ideas.append(...SUGERIDAS.map((x) => el("button", { type: "button", onclick: () => nueva(structuredClone(x)) }, el("i", {}, icono(TIPOS_TAREA[x.tipo].ico, 21)), el("span", {}, el("b", { textContent: x.nombre }), el("small", { textContent: cuandoTexto(x.cuando) })))));

    function pintar(d) {
      const ultimos = new Map();
      for (const r of d.resultados) if (!ultimos.has(r.tarea_id)) ultimos.set(r.tarea_id, r);
      lista.replaceChildren(...d.tareas.map((t) => {
        const u = ultimos.get(t.id), mas = botonIcono("puntos", "Opciones", () => menu(mas, [
          { ico: "seguir", texto: "Hacerla ahora", hacer: () => hacer(t, "correr") }, { ico: "lapiz", texto: "Editar", hacer: () => nueva(t) },
          { ico: t.activa ? "pausa" : "seguir", texto: t.activa ? "Pausar" : "Volver a activar", hacer: () => hacer(t, t.activa ? "pausar" : "seguir") },
          { ico: "tacho", texto: "Borrar", peligro: true, hacer: async () => { if (await confirmar(`¿Borrar «${t.nombre}»?`, "Se borran también sus resultados.", "Borrar", true)) hacer(t, "borrar"); } }]));
        return el("article", { className: "tarea" + (t.activa ? "" : " pausada") }, icono(TIPOS_TAREA[t.tipo]?.ico || "reloj", 20), el("div", {}, el("b", { textContent: t.nombre }), el("small", { className: "tenue", textContent: cuandoTexto(t.cuando) + (t.activa && t.proxima ? ` · próxima: ${fechaCorta(t.proxima)}` : t.activa ? "" : t.cuando.tipo === "una" && u ? " · hecha" : " · en pausa") }),
          u ? el("small", { className: u.pendiente ? "tenue" : u.ok ? "" : "mal", textContent: u.texto.split("\n")[0] }) : null), mas);
      }));
      if (!d.tareas.length) lista.append(vacio("reloj", "Nada programado todavía", "Elegí una idea de abajo o creá la tuya."));
      const res = d.resultados;
      bandeja.replaceChildren(...(res.length ? [el("h2", { textContent: "Lo que fue haciendo" }), el("div", { className: "bandeja-tareas" }, res.slice(0, 20).map((r) => {
        const n = el("details", { className: r.leido || r.pendiente ? "" : "nuevo", data: { tarea: r.tarea_id } }, el("summary", {}, el("b", { textContent: r.nombre }), el("small", { className: "tenue", textContent: r.pendiente ? "esperando la PC" : hace(r.creado_en) })), markdown(r.texto || ""),
          el("div", { className: "fila" }, boton("Copiar", () => copiar(r.texto), { ico: "copiar", clase: "btn chico" })));
        n.ontoggle = () => { if (n.open && n.classList.contains("nuevo")) { $$(`[data-tarea="${r.tarea_id}"]`, bandeja).forEach((x) => x.classList.remove("nuevo")); post(`/api/tareas/${r.tarea_id}/leer`).catch(() => {}); marcarTareas($$(".nuevo", bandeja).length); } };
        return n;
      }))] : []));
      marcarTareas(res.filter((r) => !r.leido && !r.pendiente).length);
    }
    const cargar = () => api("/api/tareas").then(pintar).catch((e) => lista.replaceChildren(app.cuenta && !app.cuenta.vinculado && !app.celular ? vacio("reloj", "Las tareas van con tu cuenta", "Es gratis. Timai las hace a su hora aunque tengas la PC apagada, y te avisa.", boton("Entrar", () => entrarCuenta(), { clase: "btn primario" })) : vacio("nube", "No pude leer tus tareas", e.message, boton("Reintentar", cargar))));
    const pintarLocales = (l) => locales.replaceChildren(...(l?.length ? l.map((r) => el("li", {}, icono("reloj", 17), el("div", {}, el("b", { textContent: r.texto || (r.tipo === "alarma" ? "Alarma" : "Recordatorio") }), el("small", { className: "tenue", textContent: r.momento })), botonIcono("tacho", "Borrar", () => intentar(() => post("/api/accion/borrar_recordatorio", { id: r.id }))))) : [el("li", { className: "tenue", textContent: "No hay ninguno." })]));
    const pintarLlave = () => { if (!app.celular) llaveCelu.replaceChildren(app.config ? alCelular() : ""); };   // los ajustes pueden llegar después que la pantalla
    pintarLocales(app.recordatorios); pintarLlave();
    cargar();
    return { alEvento(tipo, datos) { if (tipo === "tarea") cargar(); if (tipo === "recordatorios" || tipo === "hola") pintarLocales(app.recordatorios); if (tipo === "hola") pintarLlave(); } };
  },
};
