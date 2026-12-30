"use strict";
// Ajustes: cuenta, IA, voz, memoria, impresora y generales. Cada sección se guarda por separado.

const SECCIONES_AJUSTES = [["cuenta", "Cuenta", "persona"], ["ia", "IA", "chispa"], ["voz", "Voz", "mic"], ["memoria", "Memoria", "pin"], ["impresora", "Impresora 3D", "impresora"], ["general", "General", "ajustes"]];
async function guardarConfig(cambios, texto = "Guardado.") {
  const r = await post("/api/config", cambios);
  tomarFoto(r);
  if (texto) aviso(texto, "ok");
  return r;
}
const campoAjuste = (titulo, nodo, ayuda) => el("label", { className: "campo" }, el("span", { textContent: titulo }), nodo, ayuda ? el("small", { textContent: ayuda }) : null);
const llave = (titulo, valor, alCambiar, ayuda) => { const c = el("input", { type: "checkbox", checked: valor, role: "switch", onchange: () => intentar(() => alCambiar(c.checked)) }); return el("label", { className: "llave" }, el("div", {}, el("b", { textContent: titulo }), ayuda ? el("small", { className: "tenue", textContent: ayuda }) : null), c); };
const formAjuste = (alGuardar, ...hijos) => { const b = el("button", { className: "btn primario", textContent: "Guardar" }); return el("form", { className: "tarjeta form-ajuste", onsubmit: (e) => { e.preventDefault(); b.disabled = true; intentar(alGuardar).finally(() => (b.disabled = false)); } }, ...hijos, el("div", { className: "fila final" }, b)); };

Vistas.ajustes = {
  montar(raiz, [cual]) {
    const actual = SECCIONES_AJUSTES.some(([id]) => id === cual) ? cual : "cuenta";
    const cuerpo = el("div", { className: "ajustes-cuerpo" });
    raiz.append(cabecera("Ajustes", ""), el("div", { className: "ajustes" }, el("nav", { "aria-label": "Secciones de ajustes" }, SECCIONES_AJUSTES.map(([id, t, i]) => el("a", { href: `#/ajustes/${id}`, "aria-current": String(id === actual) }, icono(i, 17), el("span", { textContent: t })))), cuerpo));
    const pintar = () => { if (app.config) AJUSTES[actual](cuerpo); };
    pintar();
    return { alEvento(tipo) { if ((tipo === "hola" && !cuerpo.childElementCount) || (tipo === "cuenta" && actual === "cuenta")) { cuerpo.replaceChildren(); pintar(); } } };
  },
};

const AJUSTES = {
  cuenta(c) {
    const r = app.cuenta || {}, q = r.cuenta;
    const estado = r.vinculado ? `${r.detalle || ""}${q ? ` · ${{ beta: "Beta gratis", activo: `Pago al día hasta ${q.pagado_hasta}`, vencido: "Pago vencido" }[q.estado] || q.estado}` : ""}` : "Podés usar Timai sin cuenta. Con una gratis tenés la IA incluida, las tareas programadas y Timai en el celular.";
    c.replaceChildren(el("section", { className: "tarjeta" }, el("h2", { textContent: r.email || "Tu cuenta" }), el("p", { className: "tenue", textContent: estado }),
      r.vinculado ? el("div", { className: "fila" }, el("a", { className: "btn", href: "https://timaitec.com/cuenta", target: "_blank", rel: "noopener" }, icono("persona"), el("span", { textContent: "Contraseña y datos" })), r.url ? el("a", { className: "btn", href: r.url, target: "_blank", rel: "noopener" }, icono("celular"), el("span", { textContent: "Abrir la app del celular" })) : null,
        boton("Cerrar sesión en esta PC", async () => { if (await confirmar("¿Cerrar la sesión en esta PC?", "Tus charlas y proyectos quedan en esta PC. Para la IA incluida y las tareas hay que volver a entrar.", "Cerrar sesión", true)) intentar(async () => { const x = await post("/api/cuenta/desvincular"); pintarCuenta(x.cuenta); }); }, { clase: "btn peligro" })) : el("div", { className: "fila" }, boton("Entrar o crear cuenta", entrarCuenta, { clase: "btn primario" }))));
  },

  ia(c) {
    const k = app.config, tipo = k.cerebro.tipo, abierto = !!$(".ia-mas[open]", c);
    const elegir = (t) => guardarConfig({ cerebro: { tipo: t } }, "").then(() => AJUSTES.ia(c));
    const prueba = el("p", { role: "status", className: "tenue" });
    const probar = () => intentar(async () => { prueba.textContent = "Probando…"; prueba.className = "tenue"; const r = await post("/api/ia/probar"); prueba.textContent = r.texto; prueba.className = r.ok ? "bien" : "mal"; });
    const deClave = (id, titulo, desde, pasos, tiene, guardar) => {
      const clave = el("input", { type: "password", autocomplete: "off", placeholder: tiene ? "Ya hay una guardada. Pegá otra para cambiarla." : "Pegá la clave acá" });
      return el("section", { className: "tarjeta ia" + (tipo === id ? " elegida" : "") }, el("div", { className: "tarjeta-cab" }, el("h2", { textContent: titulo }), tipo === id ? el("span", { className: "etiqueta viva", textContent: "En uso" }) : tiene ? boton("Usar esta", () => intentar(() => elegir(id)), { clase: "btn chico" }) : null),
        el("p", { className: "tenue", textContent: pasos }), el("form", { className: "fila clave", onsubmit: (e) => { e.preventDefault(); if (!clave.value.trim()) return clave.focus(); intentar(async () => { await guardar(clave.value.trim()); if (!/^(auto|nube)$/.test(tipo)) await guardarConfig({ cerebro: { tipo: id } }, ""); AJUSTES.ia(c); const p = $(".prueba-ia", c); p.click(); }); } },
          clave, el("button", { className: "btn primario", textContent: "Conectar" }), el("a", { className: "btn", href: desde, target: "_blank", rel: "noopener", textContent: "Conseguir la clave" })));
    };
    const url = el("input", { value: k.ia.otra_url || "", placeholder: "http://127.0.0.1:11434/v1" }), modelo = el("input", { value: k.ia.otra_modelo || "", placeholder: "Se elige solo si lo dejás vacío" }), clave = el("input", { type: "password", autocomplete: "off", placeholder: k.ia.tiene_otra ? "Ya hay una guardada" : "Si hace falta" });
    const simple = (id, titulo, texto, extra) => el("section", { className: "tarjeta ia" + (tipo === id ? " elegida" : "") }, el("div", { className: "tarjeta-cab" }, el("h2", { textContent: titulo }), tipo === id ? el("span", { className: "etiqueta viva", textContent: "En uso" }) : boton("Usar esta", () => intentar(() => elegir(id)), { clase: "btn chico" })), el("p", { className: "tenue", textContent: texto }), extra);
    const avanzado = el("details", { className: "tarjeta" }, el("summary", { textContent: "Modelos de Groq y Gemini" }));
    const mChat = el("input", { value: k.groq.modelo_chat || "" }), mVoz = el("input", { value: k.groq.modelo_voz || "" }), mGem = el("input", { value: k.ia.gemini_modelo || "", placeholder: "El más nuevo" });
    avanzado.append(campoAjuste("Groq: chat", mChat, "Si deja de existir, Timai elige otro solo."), campoAjuste("Groq: voz", mVoz), campoAjuste("Gemini", mGem), el("div", { className: "fila final" }, boton("Guardar", () => intentar(() => guardarConfig({ groq: { modelo_chat: mChat.value.trim() || "openai/gpt-oss-120b", modelo_voz: mVoz.value.trim() || "whisper-large-v3-turbo" }, ia: { gemini_modelo: mGem.value.trim() } })), { clase: "btn primario" })));
    const auto = el("section", { className: "tarjeta ia" + (tipo === "auto" || tipo === "nube" ? " elegida" : "") }, el("div", { className: "tarjeta-cab" }, el("h2", { textContent: "Automática" }), tipo === "auto" || tipo === "nube" ? el("span", { className: "etiqueta viva", textContent: "En uso" }) : boton("Usar esta", () => intentar(() => elegir("auto")), { clase: "btn chico primario" })),
      el("p", { className: "tenue", textContent: app.ia.nube ? "Viene con tu cuenta, sin claves. Si se llena, sigue con la clave tuya que tengas abajo. Para que mire fotos, sumale una clave gratis de Gemini." : "Usa la IA de Timai apenas esté prendida. Mientras tanto, la clave tuya que tengas abajo." }),
      app.ia.admin ? el("div", { className: "fila" }, el("a", { className: "btn", href: `${app.cuenta?.url || ""}/admin`, target: "_blank", rel: "noopener" }, icono("candado", 16), el("span", { textContent: "Panel de administrador" })), el("small", { className: "tenue", textContent: "Acá ponés la clave que usan todos." })) : null);
    c.replaceChildren(
      el("div", { className: "fila" }, el("p", { textContent: app.ia.lista ? `Timai está usando ${app.ia.nombre}.` : "Timai todavía no tiene una IA conectada: solo entiende órdenes fijas." }), el("span", { className: "espacio" }), boton("Probar", probar, { clase: "btn chico prueba-ia" })), prueba,
      auto,
      el("details", { className: "ia-mas", open: abierto || !/^(auto|nube)$/.test(tipo) }, el("summary", { textContent: "Usar una clave tuya" }),
      deClave("groq", "Groq (gratis)", "https://console.groq.com/keys", "Muy rápida para charlar y programar. También entiende mejor tu voz. No mira fotos. Si sos menor, que la saque un adulto.", k.groq.tiene_clave, (v) => guardarConfig({ groq: { clave: v } }, "")),
      deClave("gemini", "Google Gemini (gratis)", "https://aistudio.google.com/apikey", "Además mira fotos. Si sos menor de edad, pedile a un adulto de tu familia que saque la clave.", k.ia.tiene_gemini, (v) => guardarConfig({ ia: { gemini_clave: v } }, "")),
      el("details", { className: "tarjeta ia" + (tipo === "otra" ? " elegida" : ""), open: tipo === "otra" }, el("summary", { textContent: "Otra IA (Ollama, LM Studio, OpenRouter…)" }), campoAjuste("Dirección", url, "Tiene que ser compatible con OpenAI."), campoAjuste("Clave", clave), campoAjuste("Modelo", modelo),
        el("div", { className: "fila final" }, boton("Usar esta", () => intentar(async () => { if (!url.value.trim()) throw new Error("Falta la dirección."); await guardarConfig({ ia: { otra_url: url.value.trim(), otra_clave: clave.value.trim(), otra_modelo: modelo.value.trim() }, cerebro: { tipo: "otra" } }, ""); AJUSTES.ia(c); $(".prueba-ia", c).click(); }), { clase: "btn primario" }))),
      avanzado, simple("comandos", "Sin IA", "Solo órdenes fijas: abrir programas, recordatorios, clima, cuentas y la impresora."),
      el("p", { className: "tenue", textContent: "Tus claves se guardan cifradas en esta PC. Con la automática, lo que escribís pasa por el servidor de Timai hacia el servicio de IA que lo contesta (cuáles son, en timaitec.com/privacidad); con una clave tuya va directo a esa IA." })));
  },

  voz(c) {
    const v = app.config.voz, motor = el("select", {}, [["auto", "La de Timai (recomendada)"], ["navegador", "La del navegador"], ["groq", "Groq, con tu propia clave"]].map(([x, t]) => el("option", { value: x, textContent: t, selected: x === (v.motor || "auto") }))), palabra = el("input", { value: v.palabra_clave || "timai" });
    // Primero las naturales. El nombre que da Windows («Microsoft Elena Online (Natural) - Spanish (Argentina)») queda en «Elena, de Argentina».
    const natural = (x) => /natural|online/i.test(x.name), pais = (x) => { try { return new Intl.DisplayNames("es", { type: "region" }).of(x.lang.split("-")[1]); } catch (e) { return x.lang; } };
    const cual = el("select", {}), ritmo = el("select", {}, [["0.88", "Tranquila"], ["1", "Normal"], ["1.15", "Rápida"]].map(([x, t]) => el("option", { value: x, textContent: t, selected: +x === [0.88, 1, 1.15].reduce((a, b) => (Math.abs(b - (v.velocidad ?? 1)) < Math.abs(a - (v.velocidad ?? 1)) ? b : a)) })));
    const llenar = () => {
      const cerca = ["es-UY", "es-AR", "es-CL", "es-MX", "es-ES"], orden = (x) => (natural(x) ? 0 : 100) + (cerca.indexOf(x.lang) + 1 || 50), usada = app.config.voz.nombre || "";
      cual.replaceChildren(el("option", { value: "", textContent: "La recomendada" }), ...[...Voz.voces].sort((a, b) => orden(a) - orden(b)).map((x) => el("option", { value: x.name, textContent: `${x.name.replace(/^Microsoft |Google /, "").split(/ Online| - | \(/)[0]}, de ${pais(x)}${natural(x) ? "" : " (robótica)"}`, selected: x.name === usada })));
    };
    const probar = () => { const cfg = { nombre: cual.value, velocidad: +ritmo.value }; app.config.voz = { ...app.config.voz, ...cfg }; Voz.config(cfg); Voz.hablar("Hola, soy Timai. Así sueno cuando charlamos. ¿Te gusta?"); return intentar(() => guardarConfig({ voz: cfg }, "")); };
    llenar(); speechSynthesis?.addEventListener?.("voiceschanged", llenar);
    cual.onchange = ritmo.onchange = probar;
    c.replaceChildren(el("section", { className: "tarjeta" }, el("h2", { textContent: "Cómo suena Timai" }), el("p", { className: "tenue", textContent: "Elegí una y la escuchás. Es la misma acá y en la paleta de la pantalla." }), campoAjuste("Voz", cual), campoAjuste("Ritmo", ritmo), boton("Escuchar", probar, { ico: "parlante", clase: "btn chico" })),
      formAjuste(() => guardarConfig({ voz: { motor: motor.value, palabra_clave: palabra.value.trim() || "timai" } }), campoAjuste("Cómo te escucha", motor), campoAjuste("Palabra para llamarlo", palabra, "Con manos libres prendido, decí esta palabra y después la orden.")),
      el("section", { className: "tarjeta" }, llave("Contestar hablando", v.responder_hablando ?? true, (x) => guardarConfig({ voz: { responder_hablando: x } }, ""), "Solo cuando le hablaste vos.")));
  },

  memoria(c) {
    const p = app.config.perfil || {}, vos = el("textarea", { rows: 3, maxLength: 600, value: p.sobre_vos || "", placeholder: "Por ejemplo: estoy en segundo de liceo y prefiero respuestas cortas, con ejemplos" });
    const lista = el("ul", { className: "lista" }), nuevo = el("input", { placeholder: "Por ejemplo: prefiero respuestas cortas", "aria-label": "Algo para recordar" });
    const pintar = (l) => lista.replaceChildren(...(l.length ? l.map((m) => el("li", {}, el("span", { textContent: m.texto }), botonIcono("tacho", "Olvidar", () => intentar(async () => pintar((await post("/api/memoria", { olvidar: m.id })).memoria))))) : [el("li", { className: "tenue", textContent: "Todavía no guardó nada." })]));
    c.replaceChildren(
      formAjuste(() => guardarConfig({ perfil: { sobre_vos: vos.value.trim() } }), campoAjuste("Sobre vos y cómo querés que te conteste", vos, "Timai lo tiene en cuenta siempre. No pongas claves ni datos privados.")),
      el("section", { className: "tarjeta" }, llave("Recordar cosas entre charlas", p.memoria ?? true, (x) => guardarConfig({ perfil: { memoria: x } }, ""), "Apagado, no usa ni guarda nada de la lista de abajo.")),
      el("section", { className: "tarjeta" }, el("h2", { textContent: "Lo que Timai sabe de vos" }), el("p", { className: "tenue", textContent: "Lo tiene en cuenta en todas las charlas. Se guarda en esta PC. También podés decirle «acordate de que…» en el chat." }),
      el("form", { className: "fila clave", onsubmit: (e) => { e.preventDefault(); const t = nuevo.value.trim(); if (t) intentar(async () => { pintar((await post("/api/memoria", { texto: t })).memoria); nuevo.value = ""; }); } }, nuevo, el("button", { className: "btn primario", textContent: "Agregar" })), lista),
      el("section", { className: "tarjeta" }, el("h2", { textContent: "Tus charlas" }), el("div", { className: "fila" },
        boton("Bajar una copia", () => intentar(async () => descargar("Mis charlas de Timai.json", JSON.stringify(await api("/api/mis-cosas"), null, 1), "application/json")), { ico: "bajar" }),
        boton("Borrar todas", async () => { if (await confirmar("¿Borrar todas las charlas y la memoria?", "No se pueden recuperar. Tus proyectos y diseños quedan.", "Borrar todo", true)) intentar(async () => { await post("/api/mis-cosas/borrar"); pintar([]); leerRecientes(); aviso("Listo, se borró todo.", "ok"); }); }, { clase: "btn peligro" }))));
    intentar(async () => pintar((await api("/api/memoria")).memoria));
  },

  impresora(c) {
    const i = app.config.impresora, ip = el("input", { value: i.ip || "", placeholder: "192.168.1.50" }), serie = el("input", { value: i.serie || "", placeholder: "Se completa solo al conectar" }), codigo = el("input", { type: "password", autocomplete: "off", placeholder: i.tiene_codigo ? "Ya hay uno guardado" : "8 caracteres" });
    const encontradas = el("ul", { className: "lista" }), estado = el("p", { className: "tenue", role: "status" });
    const buscar = () => intentar(async () => {
      estado.textContent = "Buscando (unos 10 segundos)…"; encontradas.replaceChildren();
      const { impresoras } = await api("/api/descubrir");
      estado.textContent = impresoras.length ? "Tocá una para usarla:" : "No encontré ninguna. ¿Está prendida y en la misma red Wi-Fi?";
      encontradas.append(...impresoras.map((x) => el("li", {}, boton(`${x.nombre || x.modelo} — ${x.ip}${x.modo ? ` (${x.modo})` : ""}`, () => { ip.value = x.ip; serie.value = x.serie || ""; codigo.focus(); }))));
    });
    c.replaceChildren(formAjuste(() => guardarConfig({ impresora: { ip: ip.value.trim(), serie: serie.value.trim(), codigo_acceso: codigo.value.trim() } }, "Guardado. Conectando con la impresora…").then(() => { codigo.value = ""; }),
      el("h2", { textContent: "Bambu Lab A1" }), el("p", { className: "tenue", textContent: "En la impresora, Ajustes → WLAN muestra la IP y el código de acceso. Activá «LAN Only» y «LAN Mode Liveview» y, si aparece, «Developer Mode»." }),
      el("div", { className: "fila" }, boton("Buscar en la red", buscar, { ico: "lupa" })), estado, encontradas, campoAjuste("IP de la impresora", ip), campoAjuste("Número de serie", serie), campoAjuste("Código de acceso", codigo, "Se guarda cifrado en esta PC.")),
      el("section", { className: "tarjeta" }, llave("Preguntar «¿la saco?» cuando termina una pieza", app.config.retiro.preguntar_al_terminar, (x) => guardarConfig({ retiro: { preguntar_al_terminar: x } }, ""))));
  },

  general(c) {
    const ciudad = el("input", { value: app.config.asistente?.ciudad || "", placeholder: "Montevideo" });
    const tema = el("div", { className: "opciones" }), pintarTema = () => tema.replaceChildren(...[["auto", "Como Windows"], ["claro", "Claro"], ["oscuro", "Oscuro"]].map(([v, t]) => el("button", { type: "button", textContent: t, "aria-pressed": String(Tema.elegido === v), onclick: () => { Tema.elegir(v); pintarTema(); } })));
    pintarTema();
    const f = app.config.flotante || {}, forma = el("select", {}, [["paleta", "Paleta de vidrio"], ["barra", "Barra simple"], ["mascota", "Robotito animado"]].map(([v, t]) => el("option", { value: v, textContent: t, selected: v === (f.estilo || "paleta") })));
    forma.onchange = () => intentar(() => guardarConfig({ flotante: { estilo: forma.value } }, "Guardado. Se ve la próxima vez que abras Timai."));
    const plugins = app.plugins.map((p) => el("div", {}, llave(p.nombre, p.activo, async (x) => { const h = new Set(app.plugins.filter((y) => y.activo).map((y) => y.id)); x ? h.add(p.id) : h.delete(p.id); await guardarConfig({ plugins: { habilitados: [...h] } }, ""); AJUSTES.general(c); }, p.descripcion),
      p.activo && Object.entries(p.opciones || {}).map(([k, o]) => { const n = el("input", { value: app.config.plugins.opciones?.[p.id]?.[k] ?? o.defecto ?? "", onchange: () => intentar(() => guardarConfig({ plugins: { opciones: { [p.id]: { [k]: n.value.trim() } } } })) }); return campoAjuste(o.etiqueta, n); })));
    c.replaceChildren(el("section", { className: "tarjeta" }, el("div", { className: "campo" }, el("span", { textContent: "Colores" }), tema)),
      formAjuste(() => guardarConfig({ asistente: { ciudad: ciudad.value.trim() || "Montevideo" } }), campoAjuste("Tu ciudad", ciudad, "Para el clima.")),
      el("section", { className: "tarjeta" }, llave("Timai flotante", f.visible ?? true, (x) => guardarConfig({ flotante: { visible: x } }, "Guardado. Se ve la próxima vez que abras Timai."), "Siempre arriba de las otras ventanas. Con Ctrl+Alt+T le escribís desde cualquier programa. Te avisa los recordatorios."), llave("Aparecer cuando digo «Timai»", !!app.config.voz?.llamar, (x) => guardarConfig({ voz: { llamar: x } }, ""), "Solo con la paleta de vidrio. Espera la palabra en tu PC; el audio sale recién cuando la nombrás. Con auriculares Bluetooth, la música puede escucharse peor mientras está prendido."), campoAjuste("Cómo se ve", forma)),
      el("section", { className: "tarjeta" }, el("h2", { textContent: "Avisos" }), el("p", { className: "tenue", textContent: "Timai te avisa cuando termina algo aunque la ventana esté tapada." }), boton("Permitir avisos de Windows", async () => { const p = "Notification" in window ? await Notification.requestPermission() : "denied"; aviso(p === "granted" ? "Avisos activados." : "No se activaron los avisos.", p === "granted" ? "ok" : "alerta"); })),
      plugins.length ? el("section", { className: "tarjeta" }, el("h2", { textContent: "Plugins" }), plugins) : "",
      el("section", { className: "tarjeta" }, el("h2", { textContent: `Timai Desktop ${app.version || ""}` }), el("p", { className: "tenue", textContent: "Tus charlas, proyectos y diseños viven en esta PC." }), el("div", { className: "fila" }, el("a", { className: "btn chico", href: `${WEB_TIMAI}/privacidad`, target: "_blank", rel: "noopener", textContent: "Privacidad" }), el("a", { className: "btn chico", href: `${WEB_TIMAI}/ideas`, target: "_blank", rel: "noopener", textContent: "Mandar una idea" }),
        boton("Cerrar Timai del todo", async () => { if (!(await confirmar("¿Cerrar Timai Desktop?", "Deja de sonar, de vigilar la impresora y de contestar al celular hasta que lo vuelvas a abrir.", "Cerrar", true))) return; app.cerrando = true; await post("/api/salir").catch(() => {}); document.body.replaceChildren(el("p", { className: "chau", textContent: "Timai Desktop se cerró. Podés cerrar esta ventana." })); }, { clase: "btn chico peligro" }))));
  },
};
