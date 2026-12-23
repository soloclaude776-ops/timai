"use strict";
// Conectores: los servicios que Timai puede mirar y usar por vos (Notion, Trello, Dropbox…). Se conectan en tu navegador de siempre.

const SIGLAS = (n) => n.replace(/[^\p{L}\p{N} ]/gu, "").split(" ").filter(Boolean).slice(0, 2).map((x) => x[0].toUpperCase()).join("") || "?";
const marca = (c, lado = 38) => (c.logo ? logoDe(c.logo, lado) : el("span", { className: "sigla", "aria-hidden": "true", textContent: SIGLAS(c.nombre) }));
const usarConector = (c, texto = "") => { app.paraChat = { texto, modo: `c:${c.id}` }; ir("#/"); };

Vistas.conectores = {
  montar(raiz) {
    const cuerpo = el("div", { className: "conectores" }), campo = el("input", { type: "search", placeholder: "Buscar un servicio", "aria-label": "Buscar un servicio" });
    let mapa = null, todos = false, esperando = null;
    raiz.append(cabecera("Conectores", "Dejá que Timai mire y use tus otros servicios. Para cambiar algo, siempre te muestra qué va a hacer y te pregunta.",
      boton("Agregar otro", () => agregar(), { ico: "mas" })), cuerpo);

    const cargar = () => intentar(async () => { mapa = await api("/api/conectores"); if (esperando && [...mapa.cuentas, ...mapa.propios].some((c) => c.id === esperando.id && c.conectado)) esperando = null; pintar(); });
    async function conectar(c) {
      const si = await dialogo({
        titulo: `Conectar ${c.nombre}`, aceptar: "Abrir el navegador",
        cuerpo: el("ul", { className: "permisos" }, el("li", { className: "permisos-logo" }, marca(c, 46)), el("li", {}, icono("ojo", 17), el("span", { textContent: `Puede leer: ${c.lee || "lo que vos elijas"}.` })),
          c.escribe ? el("li", {}, icono("lapiz", 17), el("span", { textContent: `Puede escribir: ${c.escribe}. Antes te pregunta, siempre.` })) : null,
          el("li", {}, icono("candado", 17), el("span", { textContent: `Entrás en la página de ${c.nombre}: Timai nunca ve tu contraseña. El permiso queda guardado en esta PC.` })),
          el("li", {}, icono("chispa", 17), el("span", { textContent: "Lo que Timai encuentre se lo pasa a la IA para poder contestarte." })),
          c.gasta ? el("li", {}, icono("bandera", 17), el("span", { textContent: "Usarlo puede gastar créditos de tu cuenta ahí." })) : null,
          el("li", {}, icono("persona", 17), el("span", { textContent: "Si sos menor de 18, hacelo con un adulto." }))),
      });
      if (!si) return;
      await intentar(async () => { const { enlace, codigo } = await post(`/api/conectores/${c.id}/conectar`); esperando = { id: c.id, nombre: c.nombre, enlace, codigo }; pintar(); });
    }
    async function soltar(c) {
      if (!(await confirmar(`¿Desconectar ${c.nombre}?`, "Timai borra el permiso de esta PC y deja de poder entrar.", "Desconectar", true))) return;
      await intentar(async () => {
        const r = await post(`/api/conectores/${c.id}/desconectar`);
        aviso(r.anulado ? `${c.nombre} quedó desconectado.` : `Lo borré de esta PC. Para terminar, sacá a Timai de las apps conectadas en ${c.nombre}.`, r.anulado ? "ok" : "alerta");
        await cargar();
      });
    }
    async function agregar() {
      const r = await dialogo({ titulo: "Agregar otro servicio", texto: "Muchos servicios tienen una dirección para conectarse con asistentes (la llaman «MCP»). Pegala acá. Usá solo direcciones de servicios en los que confiás.", aceptar: "Agregar",
        campos: [{ id: "url", etiqueta: "Dirección", ejemplo: "https://mcp.ejemplo.com/mcp" }, { id: "nombre", etiqueta: "Nombre (opcional)", ejemplo: "Mi servicio" }] });
      if (r?.url) await intentar(async () => { const x = await post("/api/conectores/nuevo/agregar", r); aviso(x.entra ? "Seguí en el navegador para darle permiso." : "Listo, ya lo podés usar.", "ok"); await cargar(); });
    }
    const tarjeta = (c) => {
      const mas = c.conectado && c.clase !== "libre" ? botonIcono("puntos", `Opciones de ${c.nombre}`, () => menu(mas, [{ ico: "globo", texto: "Abrir su página", hacer: () => open(c.web, "_blank", "noopener") }, { ico: "tacho", texto: "Desconectar", peligro: true, hacer: () => soltar(c) }])) : null;
      return el("article", { className: "tarjeta conector" }, el("div", { className: "tarjeta-cab" }, marca(c), el("h3", { textContent: c.nombre }), mas),
        el("p", { className: "tenue", textContent: c.que }),
        c.pausa ? el("p", { className: "tenue", textContent: "En pausa por un problema. Probá más tarde." })
          : c.conectado ? el("div", { className: "ejemplos" }, (c.ejemplos || []).slice(0, 1).map((t) => el("button", { type: "button", className: "ficha", title: "Probarlo", onclick: () => usarConector(c, t) }, el("span", { textContent: t }))))
          : null,
        c.conectado && c.instalar ? boton("Elegir qué proyectos ve", () => open(c.instalar, "_blank", "noopener"), { ico: "carpeta", clase: "btn chico" }) : null,
        c.pausa ? null : c.conectado ? boton("Usar en el chat", () => usarConector(c), { ico: "chat", clase: "btn chico" })
          : mapa.cuentas_aca || c.clase === "propio" ? boton("Conectar", () => conectar(c), { ico: "enchufe", clase: "btn chico primario" }) : null);
    };
    const grupo = (titulo, nota, ...n) => el("section", {}, el("h2", { textContent: titulo }), nota ? el("p", { className: "tenue", textContent: nota }) : null, ...n);
    function pintar() {
      const limpio = (x) => x.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase(), q = limpio(campo.value.trim());
      const pasa = (c) => !q || limpio(`${c.nombre} ${c.que}`).includes(q), mios = [...mapa.cuentas.filter((c) => c.conectado), ...mapa.propios].filter(pasa), faltan = mapa.cuentas.filter((c) => !c.conectado && pasa(c));
      const seVen = todos || q ? faltan : faltan.slice(0, 9), libres = mapa.libres.filter(pasa), foco = document.activeElement === campo;
      cuerpo.replaceChildren(
        ...(esperando ? [el("div", { className: "conectar-ia" }, el("div", {}, el("b", { textContent: `Seguí en el navegador para conectar ${esperando.nombre}` }), el("p", { textContent: esperando.codigo ? "Escribí este código en la página que se abrió. Cuando aceptes, esto se actualiza solo." : "Cuando aceptes, esto se actualiza solo." }),
          esperando.codigo ? el("p", { className: "codigo-entrar", textContent: esperando.codigo }) : null), esperando.codigo ? boton("Copiar el código", () => copiar(esperando.codigo), { clase: "btn primario" }) : null, boton("Copiar el enlace", () => copiar(esperando.enlace), { clase: "btn" }))] : []),
        ...(mapa.cuentas_aca ? [] : [el("div", { className: "conectar-ia" }, el("p", { textContent: "Otro programa está usando el lugar de Timai en esta PC, así que ahora no se pueden conectar cuentas. Reiniciá la compu y probá de nuevo." }))]),
        ...(mios.length ? [grupo("Tus servicios", "", el("div", { className: "grilla" }, mios.map(tarjeta)))] : []),
        grupo("Conectá tu cuenta", "", campo, seVen.length ? el("div", { className: "grilla" }, seVen.map(tarjeta)) : el("p", { className: "tenue", textContent: q ? "No está en la lista. Si tiene dirección para asistentes, sumalo con «Agregar otro»." : "Ya conectaste todos." }),
          faltan.length > seVen.length ? boton(`Ver los ${faltan.length}`, () => { todos = true; pintar(); }, { clase: "btn" }) : null),
        ...(libres.length ? [grupo("Ya vienen incluidos", "No piden cuenta. Elegilos con el «+» del chat.", el("div", { className: "grilla" }, libres.map(tarjeta)))] : []),
        ...(mapa.pronto.length && !q ? [grupo("Pronto", "", el("ul", { className: "lista" }, mapa.pronto.map((c) => el("li", {}, marca(c, 30), el("div", {}, el("b", { textContent: c.nombre }), el("small", { className: "tenue", textContent: c.que }))))))] : []),
        ...(mapa.historial.length && !q ? [el("details", { className: "historial" }, el("summary", { textContent: "Qué hizo Timai con tus servicios" }), el("ul", { className: "lista" }, mapa.historial.slice(0, 40).map((h) => el("li", {}, icono(h.clase === "leer" ? "ojo" : "lapiz", 16), el("div", {}, el("b", { textContent: `${h.conector}: ${h.que}` }), h.con ? el("small", { className: "tenue", textContent: h.con }) : null), el("small", { className: "tenue", textContent: hace(h.cuando) })))))] : []));
      if (foco) campo.focus();
    }
    campo.oninput = pintar;
    cargar();
    return { alEvento(tipo, d) { if (tipo === "conectores") { if (d.conectado) aviso("Listo, quedó conectado.", "ok"); if (d.error) { esperando = null; aviso(d.error, "error"); } cargar(); } } };
  },
};

// «Mandar a Notion»: primero muestra el texto exacto, y recién con el sí lo guarda allá.
function mandarA(c, titulo, texto) {
  return intentar(async () => {
    const r = await post(`/api/conectores/${c.id}/enviar`, { titulo, texto });
    if (!(await dialogo({ titulo: `Mandar a ${r.nombre}`, aceptar: "Mandarlo", cuerpo: el("div", { className: "vista-envio" }, markdown(r.texto.replace(/\n\n¿Lo hago\?$/, ""))) }))) return;
    const x = await ejecutarConConfirmacion("conector", { ficha: r.ficha }, (p) => confirmar(p, ""));
    aviso(x.texto.replace(/ ?\[([^\]]+)\]\([^)]+\)/g, ""), x.ok ? "ok" : "error");
  });
}
