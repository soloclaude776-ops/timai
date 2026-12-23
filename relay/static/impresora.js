"use strict";
// Impresora 3D desde el celular: se habla con la PC, que es la que está al lado de la impresora.

const maquina = { equipos: [], elegida: null, estados: {}, camara: false, pendientes: new Map(), ws: null };
const equipoActual = () => maquina.equipos.find((e) => e.id === maquina.elegida);
const estadoActual = () => (equipoActual()?.conectado ? maquina.estados[maquina.elegida] : null);
const tieneImpresora = (e) => !!e && (e.hay_impresora ?? e.conectada ?? false);
const imprimiendo = (e) => !!e && e.conectada && ["RUNNING", "PAUSE", "PREPARE"].includes(e.estado);
const falta = (min) => (min >= 60 ? `${Math.floor(min / 60)} h ${min % 60} min` : `${min} min`);

function comando(accion, args = {}) {
  return new Promise((ok) => {
    const ws = maquina.ws, eq = equipoActual();
    if (!eq) return ok({ ok: false, texto: "Para eso hace falta Timai Desktop en tu PC, con esta misma cuenta." });
    if (!eq.conectado) return ok({ ok: false, texto: `${eq.nombre} está apagada. Prendela, abrí Timai y probá de nuevo.` });
    if (ws?.readyState !== 1) return ok({ ok: false, texto: "Se cortó la conexión. Probá en unos segundos." });
    const id = Math.random().toString(36).slice(2), reloj = setTimeout(() => fin({ ok: false, texto: "Tu PC no contestó." }), 130000);
    const fin = (r) => { clearTimeout(reloj); maquina.pendientes.delete(id); ok(r); };
    maquina.pendientes.set(id, fin);
    ws.send(JSON.stringify({ tipo: "comando", equipo: eq.id, id, accion, args }));
  });
}
async function accion(nombre, args) {
  const r = await comando(nombre, args);
  aviso(r.texto || (r.ok ? "Listo." : "No se pudo."), r.ok ? "ok" : "error");
  return r;
}
function elegirEquipos(lista) {
  maquina.equipos = lista;
  for (const e of lista) if (e.estado) maquina.estados[e.id] = e.estado;
  const sirve = lista.find((e) => e.id === maquina.elegida);
  if (!sirve?.conectado) maquina.elegida = (lista.find((e) => e.conectado && tieneImpresora(maquina.estados[e.id])) || lista.find((e) => e.conectado) || sirve || lista[0])?.id ?? null;
  pintarTira(); pintarRetiro();
}
function alternarCamara(si) {
  maquina.camara = si;
  if (maquina.ws?.readyState === 1 && maquina.elegida) maquina.ws.send(JSON.stringify({ tipo: "camara", equipo: maquina.elegida, activa: si }));
}
document.addEventListener("visibilitychange", () => { if (document.hidden && maquina.camara) { alternarCamara(false); vistaActual?.alEvento?.("camara"); } });

// Mientras imprime, una tira finita arriba de todo. Si no, la impresora no aparece.
function pintarTira() {
  const e = estadoActual(), t = $("#tira");
  t.hidden = !imprimiendo(e) || app.vista === "impresora";
  if (t.hidden) return;
  t.replaceChildren(icono("impresora", 17), el("span", { textContent: `${e.estado === "PAUSE" ? "En pausa" : "Imprimiendo"} · ${e.progreso}%${e.minutos_restantes ? ` · faltan ${falta(e.minutos_restantes)}` : ""}` }), el("i", { style: { width: `${e.progreso}%` } }));
}
function pintarRetiro() {
  const p = estadoActual()?.pregunta_retiro, c = $("#retiro");
  c.hidden = !p;
  if (!p) return;
  const minutos = el("input", { type: "number", min: 1, max: 1440, value: 10, inputMode: "numeric", "aria-label": "Minutos" });
  c.replaceChildren(el("div", {}, el("strong", { textContent: p.texto || "Terminó la pieza. ¿La saco?" }), p.programado_para ? el("small", { textContent: `Programado para las ${new Date(p.programado_para * 1000).toLocaleTimeString("es-UY", { hour: "2-digit", minute: "2-digit" })}` }) : null),
    el("div", { className: "retiro-botones" }, boton("Sí, sacala", () => responderRetiro("si"), { clase: "btn primario" }), boton("No", () => responderRetiro("no")),
      el("span", { className: "en-min" }, "en ", minutos, " min ", boton("Programar", () => responderRetiro("luego", +minutos.value || 10)))));
}
async function responderRetiro(respuesta, minutos = 10) {
  const r = await accion("retiro", { respuesta, minutos }), e = estadoActual();
  if (r.ok && e) { e.pregunta_retiro = null; pintarRetiro(); }
}

const grados = (a, b) => (a == null ? "—" : `${Math.round(a)}°${b ? ` / ${Math.round(b)}°` : ""}`);
Vistas.impresora = {
  montar(raiz) {
    const img = el("img", { alt: "Cámara de la impresora", hidden: true }), nada = el("span", { className: "camara-vacia", textContent: "La cámara está apagada." });
    const bCam = boton("Ver en vivo", () => { alternarCamara(!maquina.camara); pintarCamara(); }, { clase: "btn chico" });
    const cuerpo = el("div", { className: "columna" }), sube = el("p", { className: "tenue", hidden: true });
    const archivo = el("input", { type: "file", accept: ".3mf", onchange: () => { const f = archivo.files[0]; archivo.value = ""; if (f) mandar(f); } });
    const lista = el("ul", { className: "lista", hidden: true });
    const camara = el("section", { className: "tarjeta" }, el("div", { className: "tarjeta-cab" }, el("h2", { textContent: "Cámara" }), bCam), el("div", { className: "camara" }, img, nada));
    const imprimir = el("section", { className: "tarjeta" }, el("div", { className: "tarjeta-cab" }, el("h2", { textContent: "Imprimir" }), boton("Lo que hay en la tarjeta", () => verTarjeta(), { clase: "btn chico" })),
      el("label", { className: "zona" }, archivo, el("span", {}, el("b", { textContent: "Elegí un .gcode.3mf" }), el("br"), el("small", { textContent: "Laminado en Bambu Studio" }))), sube, lista);
    raiz.append(cabecera("Impresora 3D"), cuerpo, camara, imprimir);

    function pintarCamara() {
      bCam.lastChild.textContent = maquina.camara ? "Apagar" : "Ver en vivo";
      if (!maquina.camara) { img.hidden = true; nada.hidden = false; nada.textContent = "La cámara está apagada."; } else if (img.hidden) nada.textContent = "Conectando con la cámara…";
    }
    function pintar() {
      const eq = equipoActual(), e = estadoActual(), hay = tieneImpresora(e);
      camara.hidden = imprimir.hidden = !(hay && e.conectada);
      const elegir = maquina.equipos.length > 1 ? el("label", { className: "campo" }, el("span", { textContent: "PC" }), el("select", { onchange: (ev) => { if (maquina.camara) alternarCamara(false); maquina.elegida = +ev.target.value; pintar(); pintarCamara(); pintarTira(); pintarRetiro(); } }, maquina.equipos.map((x) => el("option", { value: x.id, textContent: x.nombre + (x.conectado ? "" : " (apagada)"), selected: x.id === maquina.elegida })))) : null;
      if (!eq) return cuerpo.replaceChildren(vacio("monitor", "Se conecta desde la PC", "Instalá Timai Desktop en la PC que está en la misma red que la impresora y entrá con esta misma cuenta. En Ajustes → Impresora 3D la conectás, y aparece acá.", el("a", { className: "btn primario", href: "https://timaitec.com", target: "_blank", rel: "noopener", textContent: "Ir a timaitec.com" })));
      if (!eq.conectado) return cuerpo.replaceChildren(elegir || "", vacio("monitor", `${eq.nombre} está apagada`, "Cuando la prendas y abras Timai Desktop, la impresora vuelve sola."));
      if (!hay) return cuerpo.replaceChildren(elegir || "", vacio("impresora", "Todavía no hay impresora", `En ${eq.nombre}, abrí Timai Desktop y andá a Ajustes → Impresora 3D.`));
      if (!e.conectada) return cuerpo.replaceChildren(elegir || "", vacio("impresora", "La impresora no contesta", "Fijate que esté prendida y en la misma red que la PC."));
      const ocupada = imprimiendo(e), b = (t, fn, listo, clase = "btn") => { const n = boton(t, fn, { clase }); n.disabled = !listo; return n; };
      cuerpo.replaceChildren(elegir || "", el("section", { className: "tarjeta" },
        el("div", { className: "tarjeta-cab" }, el("h2", { textContent: ocupada && e.archivo ? e.archivo.replace(/\.gcode(\.3mf)?$/, "") : "Impresora" }), el("span", { className: "etiqueta", textContent: e.estado_texto || "" })),
        e.etapa ? el("p", { className: "tenue", textContent: e.etapa }) : null,
        ocupada ? el("div", { className: "progreso" }, el("div", { style: { width: `${e.progreso}%` } })) : null,
        ocupada ? el("div", { className: "progreso-datos" }, el("b", { textContent: `${e.progreso}%` }), el("span", { textContent: e.capas_total ? `Capa ${e.capa} / ${e.capas_total}` : "" }), el("span", { textContent: e.minutos_restantes ? `Faltan ${falta(e.minutos_restantes)}` : "" })) : null,
        el("div", { className: "temps" }, el("div", {}, el("small", { textContent: "Boquilla" }), el("b", { textContent: grados(e.boquilla, e.boquilla_objetivo) })), el("div", {}, el("small", { textContent: "Cama" }), el("b", { textContent: grados(e.cama, e.cama_objetivo) })),
          el("div", {}, el("small", { textContent: "Luz" }), boton(e.luz === "on" ? "Apagar" : "Prender", () => accion("luz", { prender: e.luz !== "on" }), { clase: "btn chico" }))),
        ocupada ? el("div", { className: "fila" }, e.estado === "PAUSE" ? b("Reanudar", () => accion("reanudar"), true, "btn primario") : b("Pausar", () => accion("pausar"), true),
          b("Cancelar", async () => (await confirmar("¿Cancelar la impresión?", "No se puede deshacer.", "Cancelar impresión", true)) && accion("cancelar"), true, "btn peligro")) : null),
      e.ams?.length ? el("section", { className: "tarjeta" }, el("h2", { textContent: "Filamentos" }), el("div", { className: "ams" }, e.ams.map((x) => el("div", { className: "bandeja" + (x.en_uso ? " en-uso" : "") }, el("span", { className: "muestra" + (x.vacia ? " vacia" : ""), style: { background: x.vacia ? "" : x.color || "" } }), el("div", {}, el("b", { textContent: x.vacia ? "Vacía" : x.tipo }), el("small", { textContent: x.nombre })))))) : "");
    }
    async function mandar(f) {
      if (!(await confirmar(`¿Imprimir «${f.name}»?`, "Se manda a la impresora y empieza.", "Imprimir"))) return;
      let extra = {}, r;
      sube.hidden = false; sube.textContent = `Subiendo «${f.name}»…`;
      for (let i = 0; i < 3; i++) {
        r = await api(`/api/equipos/${maquina.elegida}/archivo?${new URLSearchParams({ nombre: f.name, ...extra })}`, { method: "POST", body: f }).catch((e) => ({ ok: false, texto: e.message }));
        const p = r.ok ? null : r.texto?.startsWith("PIEZA_EN_CAMA") ? ["Parece que la pieza anterior sigue en la cama. ¿Ya la sacaste?", "forzar"] : r.texto?.startsWith("FILAMENTO") ? [`${r.texto.replace(/^FILAMENTO: /, "")} ¿Imprimo igual?`, "forzar_filamento"] : null;
        if (!p) break;
        if (!(await confirmar(p[0], ""))) { r = { ok: true, texto: "Ok, no imprimo." }; break; }
        extra[p[1]] = true;
      }
      sube.hidden = true; aviso(r.texto, r.ok ? "ok" : "error");
    }
    async function verTarjeta() {
      if (!lista.hidden) return (lista.hidden = true);
      lista.hidden = false; lista.replaceChildren(el("li", { className: "tenue", textContent: "Leyendo la tarjeta…" }));
      const r = await comando("listar_archivos"), fs = r.datos?.archivos || [];
      lista.replaceChildren(...(fs.length ? fs.map((n) => el("li", {}, el("span", { textContent: n.replace(/\.gcode\.3mf$/, "") }), boton("Imprimir", async () => {
        if (!(await confirmar(`¿Imprimir «${n}»?`, ""))) return;
        const x = await ejecutarConConfirmacion("imprimir_archivo", { nombre: n }, (t) => confirmar(t, ""));
        aviso(x.texto, x.ok ? "ok" : "error");
      }, { clase: "btn chico" }))) : [el("li", { className: "tenue", textContent: r.ok ? "No hay archivos .3mf en la tarjeta." : r.texto })]));
    }
    pintar();
    return {
      alEvento(tipo, d) {
        if (tipo === "cuadro") { img.src = `data:image/jpeg;base64,${d}`; img.hidden = false; nada.hidden = true; } else if (tipo === "camara") pintarCamara();
        else if (tipo === "estado" || tipo === "equipos") { pintar(); pintarCamara(); }
      },
      salir() { if (maquina.camara) alternarCamara(false); },
    };
  },
};
