"use strict";
// Dispositivos, Laboratorio e Imágenes con IA. Lo que falta conectar ya tiene su lugar y se prende solo (ver laboratorio.py).

const WEB_TIMAI = "https://timaitec.com";
function botonAvisame(x) {
  const b = el("button", { type: "button", className: "btn chico" });
  const pintar = () => { b.replaceChildren(icono(x.avisame ? "tilde" : "bandera", 15), el("span", { textContent: x.avisame ? "Te avisamos" : "Avisame" })); b.setAttribute("aria-pressed", String(!!x.avisame)); };
  b.onclick = () => intentar(async () => { b.disabled = true; try { await post("/api/ecosistema/avisame", { id: x.id, activo: !x.avisame }); x.avisame = !x.avisame; pintar(); if (x.avisame) aviso(`Te avisamos por email cuando esté ${x.nombre}.`, "ok"); } finally { b.disabled = false; } });
  pintar();
  return b;
}

Vistas.dispositivos = {
  montar(raiz) {
    const grilla = el("div", { className: "grilla fotos" });
    raiz.append(cabecera("Dispositivos", "La familia Timai Tec. Todos están en desarrollo: cuando salgan, se conectan desde acá."), grilla);
    intentar(async () => {
      const { dispositivos } = await api("/api/ecosistema");
      grilla.append(...dispositivos.map((d) => el("article", { className: "tarjeta foto" }, el("img", { src: `img/${d.id}.webp`, alt: d.nombre, loading: "lazy" }),
        el("div", {}, el("h3", { textContent: d.nombre }), el("p", { className: "tenue", textContent: d.que }), el("div", { className: "fila" }, botonAvisame(d), el("a", { className: "btn chico", href: WEB_TIMAI + d.web, target: "_blank", rel: "noopener", textContent: "Conocerlo" }))))));
    });
    return {};
  },
};

Vistas.lab = {
  montar(raiz) {
    const cuerpo = el("div");
    raiz.append(cabecera("Laboratorio", "Lo que estamos construyendo. Cada cosa ya tiene su lugar en la app y se prende sola cuando esté conectada.",
      boton("Actualizar", () => cargar(true), { ico: "rehacer" })), cuerpo);
    const cargar = (refrescar) => intentar(async () => {
      const { funciones } = await api(`/api/ecosistema${refrescar ? "?refrescar=true" : ""}`);
      const tarjeta = (f) => el("article", { className: "tarjeta lab" }, el("div", { className: "tarjeta-cab" }, icono(f.icono, 24), el("span", { className: "etiqueta" + (f.conectada || f.estado === "beta" ? " viva" : ""), textContent: f.conectada && f.estado !== "beta" ? "Conectada" : f.estado === "beta" ? "Beta: ya se usa" : "En el laboratorio" })),
        el("h3", { textContent: f.nombre }), el("p", { textContent: f.que }), f.falta && !f.conectada ? el("p", { className: "tenue falta", textContent: `Falta: ${f.falta[0].toLowerCase()}${f.falta.slice(1)}` }) : null,
        el("div", { className: "fila" }, f.abrir ? el("a", { className: "btn chico" + (f.estado === "beta" || f.conectada ? " primario" : ""), href: f.abrir === "chat" ? "#/" : `#/${f.abrir}`, textContent: f.boton || (f.estado === "beta" || f.conectada ? "Abrir" : "Ver cómo va a ser") }) : null, f.estado === "beta" || f.conectada ? null : botonAvisame(f)));
      const listas = funciones.filter((f) => f.estado === "beta" || f.conectada), faltan = funciones.filter((f) => !listas.includes(f));
      cuerpo.replaceChildren(el("h2", { textContent: "Ya se pueden usar" }), el("div", { className: "grilla" }, listas.map(tarjeta)), el("h2", { textContent: "Todavía en el laboratorio" }), el("div", { className: "grilla" }, faltan.map(tarjeta)));
    });
    cargar(false);
    return { alEvento(tipo) { if (tipo === "funciones") cargar(false); } };
  },
};

Vistas.imagenes = {
  montar(raiz) {
    const pedido = el("textarea", { rows: 3, placeholder: "Un robot turquesa regando plantas, estilo dibujo animado…", "aria-label": "Qué querés dibujar" });
    const forma = el("select", { "aria-label": "Forma" }, [["cuadrada", "Cuadrada"], ["vertical", "Vertical"], ["horizontal", "Horizontal"]].map(([v, t]) => el("option", { value: v, textContent: t })));
    const crear = el("button", { className: "btn primario", textContent: "Dibujar", disabled: true }), salida = el("div", { className: "grilla fotos" }), estado = el("div");
    const f = el("form", { className: "redactor diseno-pedir" }, pedido, el("div", { className: "redactor-pie" }, forma, el("span", { className: "espacio" }), crear));
    f.onsubmit = (e) => {
      e.preventDefault();
      if (crear.disabled || !pedido.value.trim()) return;
      crear.disabled = true; crear.textContent = "Dibujando…";
      intentar(async () => {
        const { imagen } = await post("/api/imagenes", { pedido: pedido.value.trim(), forma: forma.value });
        salida.prepend(el("article", { className: "tarjeta foto" }, el("img", { src: imagen, alt: pedido.value }), el("div", { className: "fila" }, boton("Descargar", async () => descargar("timai.png", await (await fetch(imagen)).blob()), { ico: "bajar", clase: "btn chico" }),
          boton("Usar en Diseño", () => intentar(async () => { const i = new Image(); i.src = imagen; await i.decode(); await guardarDisenoNuevo({ ancho: i.width, alto: i.height, fondo: "#ffffff", elementos: [{ tipo: "imagen", x: 0, y: 0, w: i.width, h: i.height, src: imagen }] }, "Imagen", null); }), { ico: "diseno", clase: "btn chico" }))));
      }).finally(() => { crear.disabled = false; crear.textContent = "Dibujar"; });
    };
    raiz.append(cabecera("Imágenes con IA", "Describí lo que imaginás y usalo en Diseño."), estado, f, salida);
    const mirar = () => intentar(async () => {
      const x = (await api("/api/ecosistema")).funciones.find((y) => y.id === "imagenes");
      crear.disabled = !x.conectada;
      const mia = app.cuenta?.vinculado;
      estado.replaceChildren(x.conectada ? "" : el("div", { className: "conectar-ia" }, el("div", {}, el("b", { textContent: mia ? "Ahora no se puede dibujar" : "Dibujar viene con tu cuenta" }), el("p", { textContent: mia ? "Probá en un rato. Mientras tanto, en Diseño podés usar tus fotos." : "Entrá con tu cuenta de Timai y lo tenés acá, gratis. Mientras tanto, en Diseño podés usar tus fotos." })), mia ? null : boton("Entrar", () => entrarCuenta(), { clase: "btn primario" })));
    });
    mirar();
    return { alEvento(tipo) { if (tipo === "funciones" || tipo === "cuenta") mirar(); } };
  },
};

// ------------------------------------------------------------------ el modelo propio: su lugar, su charla y cómo va aprendiendo
Vistas.modelo = {
  montar(raiz) {
    const cuerpo = el("div", { className: "modelo-propio" }), hilo = el("div", { className: "modelo-hilo", role: "log" }), mensajes = [];
    const campo = el("input", { placeholder: "Decile algo simple: «hola, ¿cómo estás?»", "aria-label": "Mensaje para tu modelo" }), mandar = el("button", { className: "btn primario", textContent: "Mandar" });
    const globo = (rol, texto) => { const n = el("p", { className: rol, textContent: texto }); hilo.append(n); hilo.scrollTop = hilo.scrollHeight; return n; };
    const form = el("form", { className: "fila clave" }, campo, mandar);
    form.onsubmit = (e) => {
      e.preventDefault();
      const t = campo.value.trim();
      if (!t || mandar.disabled) return;
      campo.value = ""; mandar.disabled = true;
      globo("yo", t); mensajes.push({ rol: "yo", texto: t });
      const n = globo("timai pensando-letras", "Está pensando letra por letra…");
      post("/api/modelo/charla", { mensajes }).then(({ texto }) => { n.textContent = texto; n.className = "timai"; mensajes.push({ rol: "timai", texto }); })
        .catch((x) => { n.textContent = x.message; n.className = "timai mal"; mensajes.pop(); }).finally(() => { mandar.disabled = false; campo.focus(); });
    };
    raiz.append(el("a", { className: "volver", href: "#/lab" }, icono("volver", 15), "Laboratorio"), cabecera("Mi modelo Timai", "Una IA hecha desde cero, sin copiar a nadie. Todavía está aprendiendo, por eso vive acá y no en el chat."), cuerpo);
    const cargar = () => intentar(async () => {
      const d = await api("/api/modelo");
      const dato = (n, t) => el("div", {}, el("b", { textContent: n }), el("small", { textContent: t }));
      const prender = boton("Prenderlo", () => intentar(async () => {
        prender.disabled = true; prender.replaceChildren("Prendiendo…");
        await post("/api/modelo/prender");
        for (let i = 0; i < 25 && raiz.isConnected; i++) { await new Promise((r) => setTimeout(r, 1200)); if ((await api("/api/modelo")).responde) return cargar(); }
        prender.disabled = false; prender.replaceChildren("Prenderlo"); aviso("No llegó a prender. Probá de nuevo en un rato.", "alerta");
      }), { clase: "btn primario" });
      cuerpo.replaceChildren(
        d.curva.length ? el("section", { className: "tarjeta" }, el("div", { className: "modelo-datos" }, dato(d.horas.toLocaleString("es-UY") + " h", "estudiando"), dato(`${Math.round(d.textos / 1e6).toLocaleString("es-UY")} M`, "pedacitos de texto leídos"), dato(d.etapa, "así escribe hoy")),
          Visual.pintar(JSON.stringify({ tipo: "grafico", forma: "lineas", titulo: "Errores al escribir, por hora de estudio (menos es mejor)", x: d.curva.map(([h]) => `${h} h`), series: [{ nombre: "Error", y: d.curva.map(([, e]) => e) }] }))) : "",
        el("section", { className: "tarjeta" }, el("h2", { textContent: "Charlá con él" }), el("p", { className: "tenue", textContent: "Va a decir cosas raras: es un bebé. Para ayuda de verdad, usá el chat." }),
          d.responde ? [hilo, form] : el("div", { className: "fila" }, d.aca ? prender : el("p", { textContent: "Por ahora aprende en la compu de Timai Tec. Cuando esté listo, llega solo con una actualización." }))));
      if (d.responde) campo.focus();
    });
    cargar();
    return {};
  },
};
