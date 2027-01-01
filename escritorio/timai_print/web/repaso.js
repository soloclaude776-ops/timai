"use strict";
// Repaso: tarjetas para estudiar. Se las pedís a Timai, las pegás o las escribís; cada una vuelve justo antes de que te la olvides (ver repaso.py).

const HACE_FALTA = (n) => `${n} ${n === 1 ? "tarjeta" : "tarjetas"}`;
const diaRepaso = (iso) => { const [a, m, d] = iso.split("-").map(Number), f = new Date(a, m - 1, d), hoy = new Date(); hoy.setHours(0, 0, 0, 0); const n = Math.round((f - hoy) / 864e5); return n <= 0 ? "hoy" : n === 1 ? "mañana" : n < 7 ? `el ${f.toLocaleDateString("es-UY", { weekday: "long" })}` : `el ${f.toLocaleDateString("es-UY", { day: "numeric", month: "long" })}`; };
const mezclarRepaso = (l) => { const r = [...l]; for (let i = r.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [r[i], r[j]] = [r[j], r[i]]; } return r; };
/** Para comparar lo que escribiste: sin tildes, mayúsculas, signos ni artículo adelante. */
const llanoRepaso = (t) => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^\p{L}\d]+/gu, " ").trim().replace(/^(?:el|la|los|las|un|una|the|to|a|an) (?=.)/, "");
/** Tres respuestas de otras tarjetas, para dar a elegir. */
const otrasRepaso = (m, t) => mezclarRepaso([...new Map(m.tarjetas.filter((x) => llanoRepaso(x.r) !== llanoRepaso(t.r)).map((x) => [llanoRepaso(x.r), x.r])).values()]).slice(0, 3);
/** Letras de diferencia entre dos palabras, para perdonar un error de tipeo. */
function letrasMal(a, b) {
  let v = Array.from({ length: b.length + 1 }, (_, i) => i);
  for (let i = 1; i <= a.length; i++) { const n = [i]; for (let j = 1; j <= b.length; j++) n[j] = Math.min(v[j] + 1, n[j - 1] + 1, v[j - 1] + (a[i - 1] !== b[j - 1])); v = n; }
  return v[b.length];
}
/** "bien", "casi" (un error de tipeo) o "mal". Con números no se perdona nada. */
function compararRepaso(puse, era) {
  const a = llanoRepaso(puse), todas = [era, era.replace(/\([^)]*\)/g, " "), ...era.split(/\s*(?:\/|,| o )\s*/)].map(llanoRepaso).filter(Boolean);
  if (!a) return "mal";
  if (todas.includes(a)) return "bien";
  return todas.some((b) => b.length > 4 && !/\d/.test(b + a) && letrasMal(a, b) <= (b.length > 9 ? 2 : 1)) ? "casi" : "mal";
}
/** «quiero repasar», «repasemos historia» → el tema (o "") si pide repasar sus tarjetas; null si no. */
function pideRepasar(texto) {
  const m = /^(?:(?:quiero|quisiera|vamos a|voy a|necesito|dale,?|a) )?(?:repasar|repasemos|repaso)(?: (?:hoy|ya|ahora))?(?: (?:con )?(?:mis|las) tarjetas)?(?: (?:de|del|sobre) )?(.*?)[.!?]*$/i.exec(texto.trim().replace(/\s+/g, " "));
  return m && texto.length < 70 ? m[1].trim() : null;
}
const mazoDeRepaso = (mazos, t) => t && mazos.find((x) => llanoRepaso(x.nombre) === t) || t && mazos.find((x) => ` ${llanoRepaso(x.nombre)} `.includes(` ${t} `));
const fechaDeEscrito = (iso) => { const [a, m, d] = iso.split("-").map(Number); return new Date(a, m - 1, d).toLocaleDateString("es-UY", { weekday: "long", day: "numeric", month: "long" }).replace(",", ""); };
const faltanRepaso = (iso) => { const [a, m, d] = iso.split("-").map(Number), h = new Date(); return Math.round((new Date(a, m - 1, d) - new Date(h.getFullYear(), h.getMonth(), h.getDate())) / 864e5); };
/** «Tengo escrito de historia el viernes»: marca el día en esas tarjetas, o abre Repaso para hacerlas. */
async function avisaEscrito(texto) {
  if (texto.length > 140 || !/\b(?:escrito|examen|prueba|parcial|oral)\b/i.test(texto) || !/\b(?:tengo|tenemos|hay|voy a tener|me toca)\b/i.test(texto)) return false;
  const { escrito: e } = await post("/api/mazos/escrito", { texto }); if (!e || faltanRepaso(e.dia) < 1) return false;
  const { mazos } = await api("/api/mazos"), m = mazoDeRepaso(mazos, llanoRepaso(e.tema));
  if (m) { await post(`/api/mazos/${m.id}/escrito`, { dia: e.dia }); aviso(`Anotado: ${fechaDeEscrito(e.dia)}. Te repartí las tarjetas hasta ese día.`, "ok"); ir(`#/repaso/${m.id}`); return true; }
  app.escritoPara = e; ir("#/repaso/nuevo"); return true;
}
async function abrirRepaso(tema) {
  const { mazos } = await api("/api/mazos"), t = llanoRepaso(tema), m = mazoDeRepaso(mazos, t);
  if (t ? !m : !mazos.length) return false;
  ir(m ? `#/repaso/${m.id}/estudiar` : mazos.some((x) => x.hoy) ? "#/repaso/hoy" : "#/repaso");
  return true;
}
/** Las tarjetas que te pasaron con un enlace de timaitec.com, o null si el texto no es eso. */
async function tarjetasDeEnlace(texto) {
  if (!/^https:\/\/(?:www\.)?timaitec\.com\/tarjetas-para-estudiar#t=\S+$/.test(texto.trim())) return null;
  const d = await EnlaceTarjetas.abrir(texto).catch(() => null);
  if (!d) throw new Error("Ese enlace llegó cortado. Pedí que te lo manden de nuevo.");
  return { id: "", nombre: d.nombre, tarjetas: d.T.map(([p, r]) => ({ p, r })), llego: true };
}
/** Desde el chat: las tarjetas o el cuestionario que hizo Timai pasan a Repaso. */
async function guardarParaRepasar(nombre, tarjetas, b) {
  b.disabled = true;
  try { const { id } = await post("/api/mazos", { nombre, tarjetas }); b.replaceChildren(icono("tilde", 15), el("span", { textContent: "Guardadas: ir a Repaso" })); b.onclick = () => ir(`#/repaso/${id}`); }
  catch (e) { aviso(e.message, "error"); }
  b.disabled = false;
}

Vistas.repaso = {
  montar(raiz, [cual = "", que = ""]) {
    let alTeclado = null, alSoltar = null, vivo = true, para = null, deWeb = null;   // para: el escrito que acaba de contar en el chat
    const tecla = (e) => { if (!e.ctrlKey && !e.altKey && !e.metaKey && !$("dialog[open]")) alTeclado?.(e); };
    addEventListener("keydown", tecla);
    const poner = (...h) => { alTeclado = alSoltar = null; raiz.replaceChildren(...h.filter(Boolean)); raiz.parentElement.scrollTop = 0; };
    const volver = (a, texto) => el("a", { className: "rep-volver", href: a }, icono("volver", 15), el("span", { textContent: texto }));
    const traer = async (ruta, sigue) => { try { const d = await api(ruta); if (vivo) sigue(d); } catch (e) { if (vivo) { aviso(e.message, "alerta"); ir("#/repaso"); } } };

    // ---- todos los mazos
    function portada({ mazos }) {
      const nuevo = () => boton("Tarjetas nuevas", () => ir("#/repaso/nuevo"), { ico: "mas", clase: "btn primario" });
      if (!mazos.length) return poner(cabecera("Repaso", "Tarjetas para estudiar: pregunta de un lado, respuesta del otro."),
        vacio("libro", "Estudiá sin pasarte la noche leyendo", "Decile a Timai qué tenés que estudiar y te arma las tarjetas. Las que te cuestan vuelven enseguida; las que ya sabés, cada vez más tarde.", boton("Hacer mis primeras tarjetas", () => ir("#/repaso/nuevo"), { clase: "btn primario" })));
      const hoy = mazos.reduce((s, m) => s + m.hoy, 0), sabidas = mazos.reduce((s, m) => s + m.sabidas, 0), proxima = mazos.map((m) => m.proxima).filter(Boolean).sort()[0];
      poner(cabecera("Repaso", "Cada tarjeta vuelve justo antes de que te la olvides.", nuevo()),
        el("section", { className: "rep-hoy" }, el("div", {}, el("b", { textContent: hoy ? `Hoy te tocan ${HACE_FALTA(hoy)}` : "Por hoy estás al día" }), el("p", { textContent: hoy ? `${hoy < 8 ? "Es un minuto" : `Son unos ${Math.round(hoy / 5)} minutos`}.${sabidas ? ` Ya aprendiste ${sabidas}.` : ""}` : proxima ? `Las próximas vuelven ${diaRepaso(proxima)}.` : "" })),
          hoy ? boton("Empezar", () => ir("#/repaso/hoy"), { clase: "btn primario" }) : boton("Que me avise cada día", () => { app.paraChat = { texto: "Avisame todos los días a las 19 que repase las tarjetas", modo: "" }; ir("#/"); }, { ico: "reloj" })),
        el("div", { className: "rep-mazos" }, mazos.map((m) => el("a", { className: "tarjeta enlace", href: `#/repaso/${m.id}` }, el("b", { textContent: m.nombre }), el("small", { className: "tenue", textContent: `${HACE_FALTA(m.total)}${m.sabidas ? ` · ${m.sabidas} aprendidas` : ""}` }),
          el("div", { className: "rep-barra", role: "img", "aria-label": `${Math.round(100 * m.sabidas / m.total)} % aprendido` }, el("i", { style: { width: `${100 * m.sabidas / m.total}%` } })), m.escrito ? el("small", { textContent: faltanRepaso(m.escrito) < 1 ? "El escrito es hoy" : faltanRepaso(m.escrito) === 1 ? "El escrito es mañana" : `El escrito es en ${faltanRepaso(m.escrito)} días` }) : null, el("small", { className: m.hoy ? "rep-toca" : "tenue", textContent: m.hoy ? `${m.hoy} para hoy` : `Vuelve ${diaRepaso(m.proxima)}` })))));
    }

    // ---- hacer tarjetas
    function nuevo() {
      const FORMAS = [["ia", "Que las haga Timai"], ["pegar", "Pegar una lista"], ["mano", "Escribirlas"]], zona = el("div", { className: "tarjeta" }), fichas = el("div", { className: "opciones", role: "group", "aria-label": "Cómo las querés hacer" });
      const elegir = (f) => {
        alSoltar = null;
        fichas.replaceChildren(...FORMAS.map(([id, t]) => el("button", { type: "button", textContent: t, "aria-pressed": String(id === f), onclick: () => elegir(id) })));
        if (f === "mano") return editor({ id: "", nombre: "", tarjetas: [] }, fichas);
        if (f === "pegar") {
          const t = el("textarea", { rows: 9, placeholder: "perro = dog\ngato = cat\n1811: Batalla de Las Piedras\n¿Quién escribió Ariel? José Enrique Rodó" });
          zona.replaceChildren(el("label", { className: "campo" }, el("span", { textContent: "Una por renglón: la pregunta, un signo y la respuesta" }), t, el("small", { textContent: "Sirve con =, :, – o dos columnas copiadas de una planilla. También con la respuesta en el renglón de abajo, o pegando el enlace que te pasaron." })),
            boton("Armar las tarjetas", () => intentar(async () => { const e = await tarjetasDeEnlace(t.value); if (e) return editor(e); const d = await post("/api/mazos/leer", { texto: t.value }); if (!d.tarjetas.length) return aviso("No encontré preguntas con respuesta. Probá así: perro = dog", "alerta"); if (d.sueltos.length) aviso(`Dejé afuera ${d.sueltos.length === 1 ? "un renglón" : `${d.sueltos.length} renglones`} sin respuesta: «${d.sueltos[0].slice(0, 60)}»`, "alerta"); editor({ id: "", nombre: "", tarjetas: d.tarjetas }); }), { clase: "btn primario" }));
          t.focus();
        } else {
          const tema = el("input", { placeholder: "La Revolución Oriental, para un escrito de tercero", maxLength: 300, value: para?.tema ? `${para.tema[0].toUpperCase()}${para.tema.slice(1)}, para un escrito` : "" }), apuntes = el("textarea", { rows: 6, placeholder: "Pegalos, o soltá acá un PDF, un Word o una presentación: las tarjetas salen de ahí. Si no, busca los datos en internet." }), n = el("select", {}, [8, 12, 20, 30].map((x) => el("option", { value: x, textContent: HACE_FALTA(x), selected: x === 12 })));
          const b = boton("Hacer las tarjetas", hacer, { ico: "chispa", clase: "btn primario" }), estado = el("div", { className: "tenue", role: "status" });
          async function hacer() {
            if (!tema.value.trim() && !apuntes.value.trim()) { tema.focus(); return aviso("Decime de qué tema las querés, o pegá tus apuntes.", "alerta"); }
            if (!app.ia.lista) return estado.replaceChildren(tarjetaSinIA());
            b.disabled = true; estado.textContent = apuntes.value.trim() ? "Leyendo tus apuntes…" : "Buscando los datos y armando las tarjetas…";
            try { const d = await post("/api/mazos/pedir", { tema: tema.value, apuntes: apuntes.value, cuantas: Number(n.value) }); if (vivo) editor({ id: "", nombre: d.nombre || tema.value.slice(0, 60), tarjetas: d.tarjetas, deIA: true, deMemoria: !apuntes.value.trim(), fuentes: d.fuentes || [] }); }
            catch (e) { estado.textContent = e.message; }
            b.disabled = false;
          }
          tema.onkeydown = (e) => { if (e.key === "Enter") hacer(); };
          const elegido = el("input", { type: "file", multiple: true, hidden: true, accept: ".pdf,.docx,.pptx,.odt,.xlsx,.txt,.md" });
          const traerApuntes = async (fs) => {
            for (const f of fs) {
              if (f.type.startsWith("image/")) { aviso("De una foto no puedo sacar los apuntes acá. Mandámela en el chat y pedile las tarjetas ahí.", "alerta"); continue; }
              estado.textContent = `Leyendo «${f.name}»…`;
              try {
                const { texto } = await leerAdjunto(f); if (!vivo) return;
                apuntes.value = [apuntes.value.trim(), texto.trim()].filter(Boolean).join("\n\n");
                if (!tema.value.trim()) tema.value = f.name.replace(/\.\w+$/, "").replace(/[_-]+/g, " ").trim();
                estado.textContent = `Listo «${f.name}». Podés sacar lo que no entre en el escrito.`;
              } catch (e) { estado.textContent = ""; aviso(e.message, "error"); }
            }
          };
          elegido.onchange = () => { const fs = [...elegido.files]; elegido.value = ""; traerApuntes(fs); }; alSoltar = traerApuntes;
          zona.replaceChildren(el("label", { className: "campo" }, el("span", { textContent: "¿Qué tenés que estudiar?" }), tema), el("label", { className: "campo" }, el("span", { textContent: "Tus apuntes" }), apuntes), el("div", { className: "fila" }, n, boton("Usar un archivo", () => elegido.click(), { ico: "archivo" }), b), estado, elegido);
          n.setAttribute("aria-label", "Cuántas"); tema.focus();
          if (deWeb) { tema.value = deWeb.titulo; apuntes.value = deWeb.texto; estado.textContent = "Este es el texto de la página. Sacá lo que no entre y tocá «Hacer las tarjetas»."; deWeb = null; }
        }
      };
      poner(volver("#/repaso", "Repaso"), cabecera("Tarjetas nuevas", para ? `Para el escrito del ${fechaDeEscrito(para.dia)}. Hacé las tarjetas y te las reparto hasta ese día.` : ""), fichas, zona);
      elegir("ia");
    }

    // ---- un mazo: ver, cambiar y guardar
    function editor(m, arriba = null) {
      const nombre = el("input", { value: m.nombre, placeholder: "Historia: la Revolución Oriental", maxLength: 60 }), filas = el("div", { className: "rep-filas" });
      let cambio = !m.id;
      const toco = () => { cambio = true; bGuardar.hidden = false; };
      const fila = (t = {}) => {
        const p = el("textarea", { rows: 1, value: t.p || "", placeholder: "Pregunta", maxLength: 300, "aria-label": "Pregunta" }), r = el("textarea", { rows: 1, value: t.r || "", placeholder: "Respuesta", maxLength: 600, "aria-label": "Respuesta" });
        const f = el("div", { className: "rep-fila" }, p, r, botonIcono("tacho", "Sacar esta tarjeta", () => { f.remove(); toco(); }));
        f.dato = () => ({ id: t.id, p: p.value.trim(), r: r.value.trim() });
        for (const c of [p, r]) { c.oninput = () => { crecer(c, 160); toco(); }; c.onkeydown = (e) => { if (e.key !== "Enter" || e.shiftKey) return; e.preventDefault(); if (c === p) return r.focus(); if (f === filas.lastElementChild) sumar(); else $("textarea", f.nextElementSibling).focus(); }; }
        return f;
      };
      const sumar = () => { const f = fila(); filas.append(f); $("textarea", f).focus(); };
      const guardar = () => intentar(async () => {
        const T = [...filas.children].map((f) => f.dato()), medias = T.filter((t) => !t.p !== !t.r).length;
        if (medias) return aviso(medias === 1 ? "Hay una tarjeta a la que le falta un lado." : `Hay ${medias} tarjetas a las que les falta un lado.`, "alerta");
        const { id } = await post("/api/mazos", { id: m.id, nombre: nombre.value.trim() || m.nombre, tarjetas: T.filter((t) => t.p) });
        if (!m.id && para) { await post(`/api/mazos/${id}/escrito`, { dia: para.dia }); para = null; }
        cambio = false; aviso("Guardado.", "ok"); if (m.id) enrutar(); else ir(`#/repaso/${id}`);
      });
      const bMas = boton("Que Timai sume más", () => intentar(async () => {
        if (!app.ia.lista) return aviso("Para eso hace falta la IA, que viene gratis con tu cuenta.", "alerta");
        const r = await dialogo({ titulo: "Sumar tarjetas", aceptar: "Hacerlas", campos: [{ id: "tema", etiqueta: "¿De qué?", valor: nombre.value.trim(), ejemplo: "Las causas de la Revolución Oriental" }, { id: "apuntes", etiqueta: "Tus apuntes (opcional)", tipo: "largo", filas: 4 }] });
        if (!r || !r.tema && !r.apuntes) return;
        const ya = [...filas.children].map((f) => f.dato().p).filter(Boolean); bMas.disabled = true; $("span", bMas).textContent = "Haciéndolas…";
        try {
          const d = await post("/api/mazos/pedir", { tema: r.tema || "", apuntes: r.apuntes || "", cuantas: 8, ya }); if (!vivo || !filas.isConnected) return;
          [...filas.children].forEach((f) => { const t = f.dato(); if (!t.p && !t.r) f.remove(); });
          const nuevas = d.tarjetas.map(fila); filas.append(...nuevas); nuevas.forEach((f) => { f.classList.add("recien"); $$("textarea", f).forEach((t) => crecer(t, 160)); }); toco();
          nuevas[0].scrollIntoView({ block: "center" }); aviso(`${nuevas.length === 1 ? "Sumé una" : `Sumé ${nuevas.length}`}. Miralas y guardá.`, "ok");
        } finally { bMas.disabled = false; $("span", bMas).textContent = "Que Timai sume más"; }
      }), { ico: "chispa" });
      const bGuardar = boton("Guardar", guardar, { clase: "btn primario" }); bGuardar.hidden = !cambio;
      nombre.oninput = toco;
      const primero = async (hacer) => { if (cambio) { aviso("Primero guardá los cambios.", "alerta"); return bGuardar.focus(); } hacer(); };
      filas.append(...m.tarjetas.map(fila)); if (!m.tarjetas.length) filas.append(fila(), fila());
      poner(volver("#/repaso", "Repaso"), m.id ? cabecera(m.nombre, `${HACE_FALTA(m.total)}, ${m.sabidas} aprendidas. ${m.hoy ? `${m.hoy === 1 ? "Una toca" : `${m.hoy} tocan`} hoy.` : `Vuelven ${diaRepaso(m.proxima)}.`}`,
        boton(m.hoy ? "Repasar" : "Repasar igual", () => primero(() => ir(`#/repaso/${m.id}/estudiar`)), { clase: "btn primario" }), boton("Ponerme a prueba", () => primero(() => ir(`#/repaso/${m.id}/prueba`))),
        botonIcono("puntos", "Más", (e) => menu(e.currentTarget, [{ ico: "volver", texto: "Repasar al revés", hacer: () => primero(() => ir(`#/repaso/${m.id}/reves`)) }, { ico: "archivo", texto: "Imprimir para recortar", hacer: () => imprimirTarjetas(m) }, { ico: "archivo", texto: "Imprimir como escrito", hacer: () => imprimirEscrito(m) }, { ico: "enlace", texto: "Compartir con un enlace", hacer: () => compartir(m) }, { ico: "copiar", texto: "Copiar la lista", hacer: () => copiar(m.tarjetas.map((t) => `${t.p}\t${t.r}`).join("\n")) },
          { ico: "tacho", texto: "Borrar", peligro: true, hacer: async () => { if (await confirmar(`¿Borrar «${m.nombre}»?`, "Se borran las tarjetas y lo que llevabas aprendido.", "Borrar", true)) intentar(async () => { await post(`/api/mazos/${m.id}/borrar`); ir("#/repaso"); }); } }]))) : cabecera("Tarjetas nuevas"), arriba,
        m.llego ? el("p", { className: "tenue", textContent: "Te las compartieron. Miralas y guardalas para empezar a repasar." }) : m.fuentes?.length ? el("p", { className: "tenue" }, "Los datos salieron de ", m.fuentes.flatMap((f, i) => [i ? (i === m.fuentes.length - 1 ? " y " : ", ") : "", el("a", { href: f.url, target: "_blank", rel: "noreferrer", textContent: f.titulo })]), ". Comparalas con lo que dieron en clase antes de guardar.")
          : m.deIA ? el("p", { className: "tenue", textContent: m.deMemoria ? "Las hizo de memoria y puede errarle a una fecha o un nombre. Comparalas con tu material antes de guardar." : "Salieron de tus apuntes. Miralas antes de guardar: podés cambiarlas o sacar las que no van." }) : null,
        m.id ? escrito(m, primero) : null,
        el("label", { className: "campo" }, el("span", { textContent: "Nombre" }), nombre), filas, el("div", { className: "fila rep-pie" }, boton("Sumar una", sumar, { ico: "mas" }), bMas, bGuardar));
      requestAnimationFrame(() => $$("textarea", filas).forEach((t) => crecer(t, 160)));
      if (!m.id && !m.nombre) nombre.focus();
    }
    /** El día del escrito: con eso se reparten las tarjetas nuevas y ninguna vuelve cuando ya pasó. */
    function escrito(m, primero) {
      const dia = (n) => { const d = new Date(); d.setDate(d.getDate() + n); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; };
      const poner = (v) => primero(() => intentar(async () => { await post(`/api/mazos/${m.id}/escrito`, { dia: v }); aviso(v ? "Listo: te repartí las tarjetas hasta ese día." : "Saqué la fecha.", "ok"); enrutar(); }));
      const caja = el("section", { className: "rep-escrito" }), elegir = () => {
        const c = el("input", { type: "date", min: dia(1), max: dia(365), value: m.escrito || "", onchange: () => { if (c.value && c.value !== m.escrito && c.validity.valid) poner(c.value); } });
        caja.replaceChildren(icono("reloj", 19), el("label", {}, el("span", { textContent: "¿Cuándo es el escrito?" }), c), el("small", { className: "tenue", textContent: "Te reparto las tarjetas para llegar bien." })); return c;
      };
      if (!m.escrito) { elegir(); return caja; }
      const n = faltanRepaso(m.escrito);
      caja.append(icono("reloj", 19), el("div", {}, el("b", { textContent: n < 1 ? "El escrito es hoy. ¡Suerte!" : `Escrito el ${fechaDeEscrito(m.escrito)}` }), el("small", { className: "tenue", textContent: n < 1 ? "Dales una última mirada." : `${n === 1 ? "Falta un día" : `Faltan ${n} días`}. ${m.nuevas ? `${m.nuevas === 1 ? "Te queda una" : `Te quedan ${m.nuevas}`} sin ver, repartidas hasta entonces.` : "Ya las viste todas: vuelven antes del escrito."}` })),
        boton("Cambiar", () => elegir().focus(), { clase: "btn chico" }), boton("Sacar", () => poner(""), { clase: "btn chico" }));
      return caja;
    }
    /** Un escrito en papel, con las respuestas en otra hoja. */
    function imprimirEscrito(m) {
      const e = (t) => el("i", { textContent: t }).innerHTML, T = mezclarRepaso(m.tarjetas).slice(0, 20);
      const P = T.map((t, i) => { const ops = otrasRepaso(m, t), elige = ops.length === 3 && !(i % 3 === 2 && t.r.length <= 30) && t.r.length <= 120, l = elige ? mezclarRepaso([t.r, ...ops]) : null; return { t, l, bien: l ? `${"abcd"[l.indexOf(t.r)]}) ` : "" }; });
      imprimirHoja(`Escrito de ${m.nombre}`, "@page{size:A4;margin:16mm}body{margin:0;font-size:14.5px}h1{font-size:21px;margin:0 0 10px}header{display:flex;gap:24px;margin-bottom:18px}header span{flex:1;border-bottom:1px solid #888;padding-bottom:3px}header span+span{flex:0 0 130px}ol{padding-left:24px;margin:0}li{margin-bottom:15px;break-inside:avoid;overflow-wrap:anywhere}li b{font-weight:600}.o{display:grid;grid-template-columns:1fr 1fr;gap:3px 22px;margin-top:5px}.r{border-bottom:1px solid #999;height:25px}.hoja{break-before:page}.hoja li{margin-bottom:6px}",
        `<h1>${e(m.nombre)}</h1><header><span>Nombre:</span><span>Fecha:</span></header><ol>${P.map(({ t, l }) => `<li><b>${e(t.p)}</b>${l ? `<div class="o">${l.map((o, k) => `<div>${"abcd"[k]}) ${e(o)}</div>`).join("")}</div>` : `<div class="r"></div>${t.r.length > 45 ? '<div class="r"></div><div class="r"></div>' : ""}`}</li>`).join("")}</ol><section class="hoja"><h1>Respuestas</h1><ol>${P.map(({ t, bien }) => `<li>${bien}${e(t.r)}</li>`).join("")}</ol></section>`);
    }
    const compartir = (m) => intentar(async () => {
      if (m.total > EnlaceTarjetas.TOPE) return aviso(`En un enlace entran hasta ${EnlaceTarjetas.TOPE} tarjetas. Separalas en dos mazos.`, "alerta");
      const u = EnlaceTarjetas.PAGINA + await EnlaceTarjetas.armar(m.nombre, m.tarjetas.map((t) => [t.p, t.r]));
      if (u.length > EnlaceTarjetas.LARGO) return aviso("Son demasiado largas para un enlace. Separalas en dos mazos.", "alerta");
      await navigator.clipboard.writeText(u); aviso("Enlace copiado. Quien lo abra ve estas tarjetas, sin instalar nada.", "ok");
    });
    function imprimirTarjetas(m) {
      const e = (t) => el("i", { textContent: t }).innerHTML;
      imprimirHoja(m.nombre, "@page{size:A4;margin:10mm}body{margin:0}h1{font-size:15px;margin:0 0 6px}.t{display:grid;grid-template-columns:1fr 1fr;border:1px dashed #999;margin-bottom:-1px;min-height:44mm;break-inside:avoid}.t div{display:grid;place-items:center;text-align:center;padding:12px;white-space:pre-wrap;overflow-wrap:anywhere}.t div:first-child{border-right:1px dotted #bbb;font-weight:650;font-size:17px}",
        `<h1>${e(m.nombre)} — cortá por la raya y doblá al medio</h1>${m.tarjetas.map((t) => `<div class="t"><div>${e(t.p)}</div><div>${e(t.r)}</div></div>`).join("")}`);
    }

    // ---- repasar
    function estudiar(T, titulo, atras) {
      let cola = mezclarRepaso(T), hechas = 0; const total = cola.length, cuenta = [0, 0, 0], falladas = new Map(), barra = el("i"), zona = el("div", { className: "rep-sesion" });
      poner(el("div", { className: "rep-arriba" }, volver(atras, titulo), el("div", { className: "rep-barra" }, barra), el("small", { className: "tenue", role: "status" })), zona);
      const dice = $("small[role=status]", raiz);
      const final = () => {
        alTeclado = null; barra.style.width = "100%"; dice.textContent = "";
        const bien = total - falladas.size;
        zona.replaceChildren(el("div", { className: "rep-final" }, el("h1", { textContent: bien === total ? "¡Las sabías todas!" : `Sabías ${bien} de ${total}` }), el("p", { className: "tenue", textContent: falladas.size ? "Las que te costaron vuelven mañana. Mirá cuáles fueron:" : "Van a volver más adelante, para que no se te vayan." }),
          falladas.size ? el("dl", { className: "rep-falladas" }, [...falladas.values()].map((t) => el("div", {}, el("dt", { textContent: t.p }), el("dd", { textContent: t.r })))) : null, el("div", { className: "fila" }, falladas.size ? boton("Practicar esas", () => estudiar([...falladas.values()].map((t) => ({ ...t, practica: true })), titulo, atras)) : null, boton("Listo", () => ir(atras), { clase: "btn primario" }))));
        $(".btn.primario", zona).focus();
      };
      const mostrar = () => {
        if (!cola.length) return final();
        const t = cola[0]; let vista = false;
        barra.style.width = `${100 * hechas / total}%`; dice.textContent = `${hechas + 1} de ${total}`;
        const notas = el("div", { className: "rep-notas" }), carta = el("button", { type: "button", className: "carta", "aria-live": "polite", onclick: ver }, el("span", { className: "carta-hoja" }, el("div", { className: "cara" }, el("b", { textContent: t.p }), el("small", { textContent: "Pensá la respuesta y tocá para verla" })), el("div", { className: "cara dorso", "aria-hidden": "true" }, el("small", { textContent: t.p }), el("p", { className: t.r.length < 40 ? "corta" : "", textContent: t.r }))));
        function ver() { if (vista) return; vista = true; carta.classList.add("vuelta"); $(".dorso", carta).removeAttribute("aria-hidden"); notas.replaceChildren(...[["No la sabía", "1"], ["Más o menos", "2"], ["La sabía", "3"]].map(([x, k], i) => el("button", { type: "button", className: `btn rep-n${i}`, onclick: () => nota(i) }, el("span", { textContent: x }), el("kbd", { textContent: k })))); }
        let puso = false;
        async function nota(i) {
          if (puso) return; puso = true;
          if (!t.practica && !t.otra) { try { await post(`/api/mazos/${t.mazo}/respuesta`, { tarjeta: t.id, nota: i }); } catch (e) { puso = false; return aviso(e.message, "error"); } }
          if (!vivo) return;
          if (!t.otra) cuenta[i]++;
          cola.shift();
          if (i === 0) { falladas.set(t.id, t); cola.splice(Math.min(cola.length, 3), 0, { ...t, otra: true }); } else hechas++;   // la que no sabías vuelve en un ratito, sin contar dos veces
          mostrar();
        }
        zona.replaceChildren(carta, notas); notas.append(boton("Ver la respuesta", ver, { clase: "btn primario" })); carta.focus({ preventScroll: true });
        alTeclado = (e) => { if ((e.key === " " || e.key === "Enter") && !vista) { e.preventDefault(); ver(); } else if (vista && /^[123]$/.test(e.key)) { e.preventDefault(); nota(Number(e.key) - 1); } };
      };
      mostrar();
    }

    // ---- ponerse a prueba: elegir o escribir, sin tocar cuándo vuelven
    function prueba(m) {
      const T = mezclarRepaso(m.tarjetas).slice(0, 15), otras = (t) => otrasRepaso(m, t), R = [];
      const barra = el("div", { className: "quiz-avance" }, T.map(() => el("i"))), zona = el("div", { className: "quiz rep-prueba" });
      poner(el("div", { className: "rep-arriba" }, volver(`#/repaso/${m.id}`, m.nombre)), barra, zona);
      const sigue = (t, bien, puse) => { R.push({ t, bien, puse }); barra.children[R.length - 1].className = bien ? "ok" : "no"; };
      const pregunta = () => {
        alTeclado = null; const i = R.length; if (i === T.length) return final();
        const t = T[i], malas = otras(t), pie = el("div", { className: "quiz-pie" }), escribir = malas.length < 3 || (i % 3 === 2 && t.r.length <= 30), cab = [el("small", { className: "tenue", textContent: `Pregunta ${i + 1} de ${T.length}` }), el("h2", { textContent: t.p })];
        const siguiente = () => { const b = boton(i + 1 < T.length ? "Siguiente" : "Ver cómo me fue", pregunta, { clase: "btn primario" }); pie.append(b); b.focus({ preventScroll: true }); };
        if (escribir) {
          const c = el("input", { placeholder: "Escribí la respuesta", autocomplete: "off", spellcheck: false, "aria-label": "Tu respuesta" }), b = el("button", { className: "btn primario", textContent: "Revisar" });
          const f = el("form", { className: "fila rep-escribir", onsubmit: (e) => {
            e.preventDefault(); if (c.disabled) return; const r = compararRepaso(c.value, t.r), bien = r !== "mal"; c.disabled = true; b.remove(); sigue(t, bien, c.value.trim());
            const dice = el("p", {}, el("b", { textContent: r === "bien" ? "¡Bien! " : r === "casi" ? "Bien, con un error al escribir. " : "Era: " }), r === "bien" ? "" : t.r); pie.append(dice);
            if (!bien && c.value.trim()) pie.append(boton("La tenía bien", (ev) => { R.at(-1).bien = true; barra.children[i].className = "ok"; ev.currentTarget.remove(); $(".btn.primario", pie).focus(); }, { clase: "btn chico" }));
            siguiente();
          } }, c, b);
          zona.replaceChildren(...cab, f, pie); c.focus();
        } else {
          const ops = mezclarRepaso([t.r, ...malas]).map((o, k) => { const x = el("button", { type: "button", className: "quiz-op", onclick: () => { B.forEach((y) => { y.disabled = true; if (y.opcion === t.r) { y.classList.add("ok"); y.append(icono("tilde", 17)); } else if (y === x) { y.classList.add("no"); y.append(icono("cerrar", 17)); } }); sigue(t, o === t.r, o); pie.append(el("p", {}, el("b", { textContent: o === t.r ? "¡Bien!" : "No era esa." }))); alTeclado = null; siguiente(); } }, el("em", { textContent: "ABCD"[k] }), el("span", { textContent: o })); x.opcion = o; return x; }), B = ops;
          zona.replaceChildren(...cab, el("div", { className: "quiz-ops" }, ops), pie);
          alTeclado = (e) => { const k = "abcd".indexOf(e.key.toLowerCase()), j = k >= 0 ? k : Number(e.key) - 1; if (ops[j]) { e.preventDefault(); ops[j].click(); } };
        }
      };
      const final = () => {
        const bien = R.filter((x) => x.bien).length, mal = R.filter((x) => !x.bien);
        zona.replaceChildren(el("div", { className: "rep-final" }, el("h1", { textContent: `${bien} de ${T.length}` }), el("p", { className: "tenue", textContent: !mal.length ? "¡Perfecto! Estás para dar el escrito." : bien / T.length >= 0.6 ? "Vas muy bien. Dale una vuelta a estas:" : "Todavía falta un poco. Repasá estas y probá de nuevo:" }),
          mal.length ? el("dl", { className: "rep-falladas" }, mal.map(({ t }) => el("div", {}, el("dt", { textContent: t.p }), el("dd", { textContent: t.r })))) : null, el("div", { className: "fila" }, boton("Otra prueba", () => prueba(m)), mal.length ? boton("Practicar esas", () => estudiar(mal.map(({ t }) => ({ ...t, practica: true })), m.nombre, `#/repaso/${m.id}`)) : null, boton("Listo", () => ir(`#/repaso/${m.id}`), { clase: "btn primario" }))));
      };
      pregunta();
    }

    if (cual === "llego" && app.mazoLlego) { const m = app.mazoLlego; app.mazoLlego = null; editor(m); }
    else if (!cual || cual === "llego") traer("/api/mazos", portada);
    else if (cual === "nuevo") { para = app.escritoPara || null; app.escritoPara = null; nuevo(); }
    // Viene del navegador. La dirección cambia enseguida: si después llega otra página, también se abre.
    else if (cual === "web") post("/api/navegador/estudiar", { tomar: true }).catch(() => ({})).then((d) => { if (!vivo) return; history.replaceState(null, "", "#/repaso/nuevo"); deWeb = d.texto ? d : null; nuevo(); });
    else if (cual === "hoy") traer("/api/mazos", async ({ mazos }) => {
      const con = mazos.filter((m) => m.hoy); if (!con.length) return ir("#/repaso");
      const todos = await Promise.all(con.map((m) => api(`/api/mazos/${m.id}`).catch(() => null))), hoy = fechaLocalRepaso();
      const T = todos.filter(Boolean).flatMap((m) => m.tarjetas.filter((t) => t.toca <= hoy).map((t) => ({ ...t, mazo: m.id }))); if (!vivo) return;
      estudiar(mezclarRepaso(T).sort((a, b) => !a.toca - !b.toca).slice(0, 40), "Repaso", "#/repaso");   // de a 40, y primero las que ya venías estudiando
    });
    else traer(`/api/mazos/${encodeURIComponent(cual)}`, (m) => {
      if (que === "prueba") return prueba(m);
      if (que === "reves") return estudiar(m.tarjetas.map((t) => ({ ...t, p: t.r, r: t.p, practica: true })), `${m.nombre}, al revés`, `#/repaso/${m.id}`);   // de práctica: no cambia cuándo vuelven
      if (que !== "estudiar") return editor(m);
      const hoy = fechaLocalRepaso(), T = m.tarjetas.map((t) => ({ ...t, mazo: m.id })), tocan = T.filter((t) => t.toca <= hoy);
      estudiar(tocan.length ? tocan : T, m.nombre, `#/repaso/${m.id}`);
    });
    return { soltar: (fs) => alSoltar?.(fs), salir() { vivo = false; removeEventListener("keydown", tecla); } };
  },
};
const fechaLocalRepaso = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; };
