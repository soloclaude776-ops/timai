"use strict";
// Piezas 3D: se le pide a Timai o se elige una hecha, se cambian las medidas, se revisa y se imprime. El motor está en pieza3d.js y el dibujo en visor3d.js.

const CAMA = 256;   // la Bambu Lab A1: 256 × 256 × 256 mm

// ------------------------------------------------------------------ el hilo que arma las mallas: la ventana no se traba nunca
function obrero() {
  let w = null, n = 0, corre = null, espera = null, desde = 0;
  const nuevo = () => {
    w = new Worker($("script[src^='pieza3d.js']").src);
    w.onmessage = ({ data }) => { if (corre?.n !== data.n) return; const c = corre; corre = null; clearTimeout(c.reloj); data.error ? c.mal(new Error(data.error)) : c.bien(data); seguir(); };
    w.onerror = (e) => { e.preventDefault(); const c = corre; corre = null; w.terminate(); nuevo(); clearTimeout(c?.reloj); c?.mal(new Error("No pude armar la pieza.")); seguir(); };
  };
  const seguir = () => { if (corre || !espera) return; corre = espera; espera = null; desde = performance.now(); corre.reloj = setTimeout(() => { const c = corre; corre = null; w.terminate(); nuevo(); c.mal(new Error("La pieza es demasiado complicada: tardó más de un minuto y la frené.")); seguir(); }, 60000); w.postMessage({ n: corre.n, ...corre.que }); };
  nuevo();
  return {
    // Con `ultima`, si viene otra antes de terminar, gana la nueva (al mover una medida).
    hacer(que, ultima = false) {
      return new Promise((bien, mal) => {
        espera?.mal(Object.assign(new Error("vieja"), { vieja: true }));
        espera = { n: ++n, que, bien, mal, ultima };
        if (corre?.ultima && performance.now() - desde > 1500) { const c = corre; corre = null; clearTimeout(c.reloj); w.terminate(); nuevo(); c.mal(Object.assign(new Error("vieja"), { vieja: true })); }
        seguir();
      });
    },
    cerrar() { clearTimeout(corre?.reloj); corre = espera = null; w.terminate(); },
  };
}
const enMm = (v) => `${(Math.abs(v - Math.round(v)) <= 0.11 ? Math.round(v) : Math.round(v * 10) / 10).toLocaleString("es-UY")}`;
const nombreDeArchivo = (d) => nombreArchivo(d.nombre || "Pieza");

// ------------------------------------------------------------------ la revisión: lo que conviene saber antes de imprimir
function revisarPieza(cuerpos) {
  const A = [], poner = (nivel, texto, para) => A.push({ nivel, texto, para: para || texto }), varios = cuerpos.length > 1;
  for (const { nombre, info: i } of cuerpos) {
    const de = varios ? `${nombre}: ` : "";
    if (Math.max(i.tam[0], i.tam[1]) > CAMA || i.tam[2] > CAMA) poner("mal", `${de}no entra en la cama de ${CAMA} mm. Achicala o partila en dos.`);
    if (i.abiertos) poner("mal", `${de}la superficie quedó abierta en algún lado.`, `La malla de «${nombre}» no cierra`);
    if (i.flotan) poner("mal", `${de}hay una parte en el aire, sin tocar el resto.`, `En «${nombre}» hay ${i.flotan} parte(s) flotando sin tocar el resto: tienen que meterse en lo demás`);
    else if (i.pedazos > 1) poner("ojo", `${de}son ${i.pedazos} pedazos separados.`, `«${nombre}» quedó en ${i.pedazos} pedazos separados que no se tocan`);
    if (i.pared < 0.78) poner("ojo", `${de}hay paredes de ${(Math.round(i.pared * 10) / 10).toLocaleString("es-UY")} mm. Conviene 0,8 o más.`);
    if (i.apoyo < 30) poner("ojo", `${de}apoya muy poco en la cama.`); else if (!i.firme) poner("ojo", `${de}parada así se puede volcar.`);
    if (i.colgando > Math.max(90, i.area * 0.025)) poner("dato", `${de}lleva soportes: tiene partes que cuelgan.`);
  }
  if (varios) { const c = cuerpos.reduce((a, { info: { caja: b } }) => a.map((v, k) => (k < 3 ? Math.min : Math.max)(v, b[k])), [1e9, 1e9, 1e9, -1e9, -1e9, -1e9]); if (Math.max(c[3] - c[0], c[4] - c[1]) > CAMA && !A.some((x) => x.nivel === "mal")) poner("dato", "Las partes no entran juntas en la cama: van en dos tandas."); }
  return A;
}
// Con 15 % de relleno y dos paredes, que es lo común. Es una cuenta aproximada: el dato justo lo da el laminador.
const gramos = (cuerpos) => cuerpos.reduce((s, { info: i }) => { const cascara = Math.min(i.volumen, i.area * 0.84); return s + ((cascara + (i.volumen - cascara) * 0.15) * 1.24) / 1000; }, 0);
const tamDe = (cuerpos) => { const t = [0, 1, 2].map((k) => Math.max(...cuerpos.map((c) => c.info.tam[k]))); return cuerpos.length > 1 ? cuerpos.map((c) => c.info.tam.map(enMm).join(" × ")) : [t.map(enMm).join(" × ")]; };

async function sacarPieza(o, doc, como, alBambu) {
  const { archivo } = await o.hacer({ doc: conTextos(doc), fino: true, como, nombre: doc.nombre });
  if (!alBambu) { descargar(`${nombreDeArchivo(doc)}.${como}`, new Blob([archivo], { type: como === "stl" ? "model/stl" : "model/3mf" })); aviso("Listo, quedó en Descargas.", "ok"); return; }
  const r = await api(`/api/piezas/abrir?nombre=${encodeURIComponent(nombreDeArchivo(doc))}`, { method: "POST", headers: { "Content-Type": "application/octet-stream" }, body: archivo });
  aviso(r.texto, r.abierto ? "ok" : "alerta");
}

const piezaVacia = () => ({ nombre: "Pieza nueva", color: "#0f766e", medidas: [{ id: "ancho", nombre: "Ancho", valor: 40, min: 10, max: 200 }, { id: "alto", nombre: "Alto", valor: 20, min: 2, max: 200 }], cuerpos: [{ nombre: "Pieza", pasos: [{ op: "sumar", forma: "caja", ancho: "ancho", fondo: "ancho", alto: "alto", redondeo: 3, pos: [0, 0, 0], base: 0 }] }] });

// Las fotos de las que vienen se sacan una sola vez, de a una.
const fotosPiezas = new Map();
async function fotosDeEjemplo(poner) {
  const faltan = PIEZAS.filter((p) => !fotosPiezas.has(p.nombre));
  PIEZAS.forEach((p) => fotosPiezas.has(p.nombre) && poner(p.nombre, fotosPiezas.get(p.nombre)));
  if (!faltan.length) return () => {};
  let vivo = true; const o = obrero();
  let v = null;
  (async () => { try { v = new Visor3D(document.createElement("canvas"), { quieto: true }); for (const p of faltan) { if (!vivo) break; const { cuerpos } = await o.hacer({ doc: conTextos(p) }); if (!vivo) break; v.poner(cuerpos, false); const f = v.foto(); fotosPiezas.set(p.nombre, f); poner(p.nombre, f); } } catch (e) { if (vivo) console.error(e); } finally { o.cerrar(); v?.cerrar(); } })();
  return () => { vivo = false; o.cerrar(); };
}

const guardarPiezaNueva = async (datos, miniatura = "", despues) => { const { id } = await post("/api/piezas", { datos, miniatura }); if (despues) app.pedidoPieza = despues; ir(`#/piezas/${id}`); };

// ------------------------------------------------------------------ la portada
Vistas.piezas = { montar(raiz, [pid]) { return pid ? editorPieza(raiz, pid) : inicioPiezas(raiz); } };

const PARECIDAS = [[/celular|tel[eé]fono|\bcelu\b/i, "Soporte para celular"], [/llavero/i, "Llavero con nombre"], [/maceta/i, "Maceta con plato"], [/gancho|perchero/i, "Gancho en S"], [/lapicer|l[aá]pi(?:z|ces)|portal[aá]p/i, "Lapicero"], [/escuadra|repisa/i, "Escuadra para estante"], [/\bcables?\b/i, "Organizador de cables"], [/posa ?vasos?/i, "Posavasos"], [/cartel|letrero/i, "Cartel de escritorio"], [/engranaje/i, "Par de engranajes"], [/separador|\bbuje/i, "Separador para tornillo"], [/\bcaj(?:a|ita)\b/i, "Caja con tapa"]];
const piezaParecida = (t) => { const n = PARECIDAS.find(([r]) => r.test(t))?.[1]; return PIEZAS.find((p) => p.nombre === n); };
function inicioPiezas(raiz) {
  const pedido = el("textarea", { rows: 2, placeholder: "Un soporte para dos joysticks, de 12 cm de ancho, que no se vuelque…", "aria-label": "Qué pieza necesitás" }), crear = el("button", { className: "btn primario", textContent: "Armar" });
  const f = el("form", { className: "redactor diseno-pedir" }, pedido, el("div", { className: "redactor-pie" }, el("small", { className: "tenue", textContent: "Si sabés las medidas, decilas: sale mejor." }), el("span", { className: "espacio" }), boton("Empezar de cero", () => intentar(() => guardarPiezaNueva(piezaVacia())), { clase: "btn" }), crear));
  pedido.onkeydown = (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); f.requestSubmit(); } };
  f.onsubmit = (e) => {
    e.preventDefault();
    const t = pedido.value.trim();
    if (!t || crear.disabled) return;
    const hecha = piezaHecha(t, PIEZAS);   // «un llavero que diga Ana» no necesita IA
    if (hecha) return intentar(async () => { await guardarPiezaNueva(hecha.doc); aviso(`Lista. ${hecha.dicho ? `${hecha.dicho}. ` : ""}Podés cambiarle las medidas o pedirme otra cosa.`, "ok"); });
    if (!app.ia.lista) {   // sin IA, lo que ya viene hecho se abre igual
      const lista = piezaParecida(t);
      if (!lista) return sinIA.replaceChildren(tarjetaSinIA());
      aviso("Esa ya viene hecha: cambiale las medidas.", "ok");
      return intentar(() => guardarPiezaNueva(lista, fotosPiezas.get(lista.nombre) || ""));
    }
    crear.disabled = pedido.disabled = true; crear.textContent = "Pensando la pieza…";
    intentar(async () => { const { datos } = await post("/api/piezas/pedir", { pedido: t }); if (raiz.isConnected) await guardarPiezaNueva(datos, "", t); }).finally(() => { crear.disabled = pedido.disabled = false; crear.textContent = "Armar"; });
  };
  const sinIA = el("div"), tuyas = el("section"), hechas = el("div", { className: "grilla piezas" }), marcos = {};
  const tarjeta = (nombre, foto, hacer, ...mas) => { const m = el("span", { className: "pieza-foto" }, foto ? el("img", { src: foto, alt: "" }) : icono("cubo", 34)); return [el("article", { className: "pieza-tarjeta" }, el("button", { type: "button", onclick: hacer }, m, el("b", { textContent: nombre })), mas), m]; };
  for (const p of PIEZAS) { const [t, m] = tarjeta(p.nombre, null, () => intentar(() => guardarPiezaNueva(p, fotosPiezas.get(p.nombre) || ""))); marcos[p.nombre] = m; hechas.append(t); }
  const leer = () => intentar(async () => {
    const { piezas } = await api("/api/piezas");
    tuyas.hidden = !piezas.length;
    tuyas.replaceChildren(el("h2", { textContent: "Tus piezas" }), el("div", { className: "grilla piezas" }, piezas.map((p) => { const b = botonIcono("puntos", `Opciones de ${p.nombre}`, () => menu(b, [{ ico: "tacho", texto: "Borrar", peligro: true, hacer: async () => { if (await confirmar(`¿Borrar «${p.nombre}»?`, "No se puede recuperar.", "Borrar", true)) intentar(async () => { await post(`/api/piezas/${p.id}/borrar`); leer(); }); } }])); return tarjeta(p.nombre, p.miniatura, () => ir(`#/piezas/${p.id}`), b)[0]; })));
  });
  raiz.append(cabecera("Piezas 3D", "Decí qué necesitás y Timai te la arma. Después la girás, le cambiás las medidas y la imprimís."), f, sinIA, tuyas, el("h2", { textContent: "Ya hechas, para cambiarles las medidas" }), hechas);
  leer();
  let parar = () => {};
  fotosDeEjemplo((n, src) => marcos[n].replaceChildren(el("img", { src, alt: "" }))).then((p) => { parar = p; if (!raiz.isConnected) p(); });
  return { salir: () => parar() };
}

// ------------------------------------------------------------------ el editor
const OPS3D = { sumar: "Sumar", restar: "Restar", cortar: "Dejar solo adentro", vaciar: "Vaciar" };
const FORMAS3D = { caja: ["Caja", { ancho: 20, fondo: 20, alto: 20 }], cilindro: ["Cilindro", { d: 20, alto: 20 }], esfera: ["Esfera", { d: 20 }], prisma: ["Prisma", { lados: 6, d: 20, alto: 20 }], engranaje: ["Engranaje", { dientes: 20, d: 44, alto: 6 }], toro: ["Aro", { d: 30, grosor: 5 }], texto: ["Texto", { texto: "Hola", tam: 12, alto: 2 }], perfil: ["Contorno", { alto: 10, puntos: [[-15, -10], [15, -10], [0, 15]] }], revolucion: ["Torneado", { puntos: [[0, 0], [15, 0], [10, 25], [0, 25]] }], barra: ["Barra", { d: 5, puntos: [[0, 0, 2.5], [30, 0, 2.5]] }] };
const CAMPOS3D = { ancho: "Ancho", fondo: "Fondo", alto: "Alto", d: "Diámetro", d2: "Diámetro de arriba", lados: "Lados", dientes: "Dientes", modulo: "Módulo", grosor: "Grosor", tam: "Tamaño de letra", redondeo: "Esquinas redondas", canto: "Bordes redondos", chaflan: "Bisel", suave: "Fundir", pared: "Pared", base: "Altura donde empieza" };
const DE_FORMA = { caja: ["ancho", "fondo", "alto", "redondeo", "canto"], cilindro: ["d", "d2", "alto", "canto"], esfera: ["d"], prisma: ["lados", "d", "alto", "redondeo"], engranaje: ["dientes", "d", "alto"], toro: ["d", "grosor"], texto: ["tam", "alto", "ancho"], perfil: ["alto", "redondeo", "canto"], revolucion: [], barra: ["d"] };

function editorPieza(raiz, pid) {
  raiz.classList.add("vista-diseno", "vista-pieza");
  let doc = null, visor = null, cuerpos = [], abierto = "0.0", porGuardar = null, porArmar = null, borrado = false, primera = true, pedidoViejo = "", vuelta = 0, fuera = false;
  const o = obrero(), sacador = obrero(), historia = [], futuro = [];
  const lienzo = el("canvas", { className: "lienzo-3d" }), props = el("aside", { className: "propiedades" }), datos = el("div", { className: "pieza-datos" }), estado = el("small", { className: "tenue", role: "status" }), nombre = el("input", { className: "nombre-diseno", "aria-label": "Nombre de la pieza" }), marco = el("div", { className: "marco-3d" }, lienzo, datos);
  const foto = () => JSON.stringify(doc);
  let ultimaFoto = "";
  const recordar = () => { if (ultimaFoto && ultimaFoto !== historia.at(-1)) { historia.push(ultimaFoto); if (historia.length > 80) historia.shift(); } futuro.length = 0; botones(); };
  const viajar = (de, a) => { if (!de.length) return; a.push(foto()); doc = JSON.parse(de.pop()); ultimaFoto = foto(); nombre.value = doc.nombre; armar(); pintarProps(); guardarLuego(); botones(); };
  const cambio = (props = true) => { arrastra = false; recordar(); ultimaFoto = foto(); clearTimeout(porArmar); porArmar = setTimeout(armar, 60); if (props) pintarProps(); guardarLuego(); };
  const guardarLuego = () => { clearTimeout(porGuardar); porGuardar = setTimeout(guardar, 900); };
  async function guardar() {
    clearTimeout(porGuardar); porGuardar = null;
    if (!doc || borrado) return;
    let mini = "";
    try { if (visor && cuerpos.length && !visor.muerto) mini = visor.foto(); } catch (e) { console.error(e); }
    try { await post("/api/piezas", { id: pid, datos: doc, miniatura: mini }); if (!fuera) estado.textContent = "Guardada"; } catch (e) { estado.textContent = "No se pudo guardar"; }
  }
  let mostrada = 0, arrastra = false;
  async function armar() {
    porArmar = 0; const boceto = arrastra;
    if (!doc || fuera) return;
    const yo = ++vuelta, reloj = setTimeout(() => marco.classList.add("armando"), 350);
    try {
      const r = await o.hacer({ doc: conTextos(doc), fino: boceto && "boceto" }, true);
      if (fuera || yo < mostrada) return;   // mientras se arrastra, cada una que termina se ve: así la pieza cambia bajo la mano
      mostrada = yo; cuerpos = r.cuerpos; visor.poner(cuerpos, primera); primera = false;
      ponerCorte(); pintarDatos(boceto ? null : revisarPieza(cuerpos));
      return { bien: true };
    } catch (e) {
      if (e.vieja || fuera || yo !== vuelta) return;
      datos.replaceChildren(el("p", { className: "pieza-aviso mal" }, icono("cerrar", 15), el("span", { textContent: e.message })));
      return { error: e.message };
    } finally { clearTimeout(reloj); if (yo === vuelta) marco.classList.remove("armando"); }
  }
  function pintarDatos(A) {
    const t = tamDe(cuerpos), ico = { mal: "cerrar", ojo: "ojo", dato: "foco" };
    datos.replaceChildren(el("p", { className: "pieza-tam" }, icono("regla", 16), el("b", { textContent: t.length > 1 ? cuerpos.map((c, i) => `${c.nombre}: ${t[i]}`).join(" · ") + " mm" : `${t[0]} mm` }), el("span", { className: "tenue", title: "Aproximado, con 15 % de relleno. El dato justo lo da Bambu Studio.", textContent: `≈ ${Math.max(1, Math.round(gramos(cuerpos)))} g` })),
      ...(!A ? [] : A.length ? A.map((a) => el("p", { className: `pieza-aviso ${a.nivel}` }, icono(ico[a.nivel], 15), el("span", { textContent: a.texto[0].toUpperCase() + a.texto.slice(1) }))) : [el("p", { className: "pieza-aviso ok" }, icono("tilde", 15), el("span", { textContent: "La revisé y no le encontré problemas para imprimir." }))]));
  }
  // --- cortar para ver adentro
  const corte = el("input", { type: "range", min: 0, max: 100, step: 0.5, value: 100, "aria-label": "Cortar para ver adentro", title: "Bajalo para ver adentro" });
  const ponerCorte = () => { if (!visor?.cuerpos.length) return; const b = visor.caja, v = Number(corte.value); visor.corte = v >= 100 ? null : b[2] + ((b[5] - b[2]) * v) / 100; visor.pintar(); };
  corte.oninput = ponerCorte;
  const vistas = el("div", { className: "vistas-3d" }, [["Normal", "normal"], ["Frente", "frente"], ["Costado", "costado"], ["Arriba", "arriba"]].map(([t, v]) => el("button", { type: "button", className: "btn chico", textContent: t, onclick: () => visor?.vista(v) })), el("label", {}, icono("ojo", 16), el("span", { textContent: "Ver adentro" }), corte));

  // --- panel
  function campoMedida(m) {
    const n = el("input", { type: "number", min: m.min, max: m.max, step: m.paso || 0.1, value: m.valor, "aria-label": m.nombre }), r = el("input", { type: "range", min: m.min, max: m.max, step: m.paso || (m.max - m.min > 40 ? 1 : 0.1), value: m.valor, "aria-label": `${m.nombre}, deslizar` });
    const poner = (v) => { if (!Number.isFinite(v)) return; m.valor = v; porArmar ||= setTimeout(armar, 30); };
    r.oninput = () => { arrastra = true; n.value = r.value; poner(Number(r.value)); }; r.onchange = () => { arrastra = false; cambio(false); };
    n.onchange = () => { const v = Number(n.value.replace(",", ".")); if (!(v > -2000 && v < 2000) || n.value === "") { n.value = m.valor; return; } m.min = Math.min(m.min, v); m.max = Math.max(m.max, v); r.min = m.min; r.max = m.max; r.value = v; poner(v); cambio(false); };
    return el("div", { className: "medida" }, el("span", { textContent: m.nombre }), n, r);
  }
  const cuenta = (titulo, valor, poner, vacio) => { const c = el("input", { value: valor ?? "", placeholder: vacio || "0", "aria-label": titulo, spellcheck: false }); c.onchange = () => { const t = c.value.trim().replace(/(\d),(\d)/g, "$1.$2"); try { if (t) Pieza3D.cuenta(/^-?[\d.]+$/.test(t) ? Number(t) : t, Pieza3D.valores(doc)); c.classList.remove("mal"); } catch (e) { c.classList.add("mal"); return aviso(e.message, "alerta"); } poner(t === "" ? undefined : /^-?[\d.]+$/.test(t) ? Number(t) : t); cambio(false); }; return el("label", { className: "prop corto" }, el("span", { textContent: titulo }), c); };
  const elegir = (titulo, valor, opciones, poner) => { const s2 = el("select", { "aria-label": titulo }, opciones.map(([v, t]) => el("option", { value: v, textContent: t, selected: v === valor }))); s2.onchange = () => { poner(s2.value); cambio(); }; return el("label", { className: "prop corto" }, el("span", { textContent: titulo }), s2); };
  function detallePaso(p) {
    const F = [], pon = (k) => (v) => { if (v === undefined) delete p[k]; else p[k] = v; };
    if (p.op === "vaciar") F.push(el("div", { className: "prop-fila" }, cuenta("Pared", p.pared, (v) => (p.pared = v ?? 2)), elegir("Abierta", p.abierto, [["arriba", "Arriba"], ["abajo", "Abajo"], ["frente", "Adelante"], ["atras", "Atrás"], ["izquierda", "A la izquierda"], ["derecha", "A la derecha"], ["no", "Cerrada"]], (v) => (p.abierto = v))));
    else {
      F.push(elegir("Qué hace", p.op, Object.entries(OPS3D).filter(([k]) => k !== "vaciar"), (v) => (p.op = v)));
      if (p.forma === "texto") { const t = el("input", { value: p.texto, "aria-label": "Texto", maxLength: 60 }); t.onchange = () => { if (t.value.trim()) { p.texto = t.value; cambio(false); } }; F.push(el("label", { className: "prop" }, el("span", { textContent: "Texto" }), t)); }
      F.push(el("div", { className: "prop-fila" }, DE_FORMA[p.forma].filter((k) => k in p || !["d2", "canto"].includes(k) || true).map((k) => cuenta(CAMPOS3D[k], p[k], (v) => { if (v === undefined && FORMAS3D[p.forma][1][k] != null) p[k] = FORMAS3D[p.forma][1][k]; else pon(k)(v); }, k === "d2" ? "igual" : "0"))));
      F.push(el("div", { className: "prop-fila tres" }, ["X", "Y", "Z"].map((t, i) => cuenta(t, i === 2 && p.base != null ? p.base : p.pos[i], (v) => { if (i === 2 && p.base != null) p.base = v ?? 0; else p.pos[i] = v ?? 0; }))));
      F.push(el("div", { className: "prop-fila tres" }, ["Giro X", "Giro Y", "Giro Z"].map((t, i) => cuenta(t, p.giro?.[i] ?? 0, (v) => { p.giro ||= [0, 0, 0]; p.giro[i] = v ?? 0; }))));
      F.push(el("div", { className: "prop-fila" }, elegir("Acostada", p.eje || "z", [["z", "No"], ["x", "De costado"], ["y", "Hacia atrás"]], (v) => { if (v === "z") delete p.eje; else p.eje = v; }), elegir("Repetir del otro lado", p.espejo || "", [["", "No"], ["x", "Izq. y der."], ["y", "Ad. y atrás"], ["xy", "Las cuatro"]], (v) => { if (v) p.espejo = v; else delete p.espejo; })));
    }
    return el("div", { className: "paso-detalle" }, F);
  }
  function pintarProps() {
    if (!doc) return;
    const arriba = props.scrollTop, P = [];
    if (doc.textos?.length) P.push(el("h2", { textContent: "Texto" }), ...doc.textos.map((t) => { const c = el("input", { value: t.valor, maxLength: 60, "aria-label": t.nombre }); c.oninput = () => { t.valor = c.value; clearTimeout(porArmar); porArmar = setTimeout(armar, 200); }; c.onchange = () => cambio(false); return el("label", { className: "prop" }, el("span", { textContent: t.nombre }), c); }));
    if (doc.medidas.length) P.push(el("h2", { textContent: "Medidas (mm)" }), ...doc.medidas.map(campoMedida));
    P.push(el("h2", { textContent: "Pasos" }));
    doc.cuerpos.forEach((c, ci) => {
      const color = el("input", { type: "color", value: c.color || doc.color, title: "Color", "aria-label": `Color de ${c.nombre}` });
      color.oninput = () => { c.color = color.value; const v = visor?.cuerpos.find((x) => x.id === c.id); if (v) { v.color = color.value; visor.pintar(); } };
      color.onchange = () => cambio(false);
      const mas = botonIcono("mas", `Agregar a ${c.nombre}`, () => menu(mas, [...Object.entries(FORMAS3D).map(([k, [t, d]]) => ({ ico: k === "texto" ? "texto" : k === "esfera" ? "elipse" : "cubo", texto: t, hacer: () => sumar(ci, { op: "sumar", forma: k, ...structuredClone(d), pos: [0, 0, 0], ...(["perfil", "revolucion", "barra"].includes(k) ? {} : { base: 0 }) }) })), { ico: "capas", texto: "Vaciarla por dentro", hacer: () => sumar(ci, { op: "vaciar", pared: 2, abierto: "arriba" }) }]));
      P.push(el("div", { className: "cuerpo-cab" }, color, el("b", { textContent: c.nombre }), el("span", { className: "espacio" }), doc.cuerpos.length > 1 ? botonIcono("tacho", `Borrar ${c.nombre}`, () => { doc.cuerpos.splice(ci, 1); cambio(); }) : null, mas),
        el("ol", { className: "pasos-3d" }, c.pasos.map((p, i) => {
          const id = `${ci}.${i}`, si = id === abierto, t = p.nombre || (p.op === "vaciar" ? "Vaciar" : FORMAS3D[p.forma][0]);
          return el("li", { className: si ? "abierto" : "" }, el("div", { className: "paso-cab" }, el("button", { type: "button", className: "paso-nombre", "aria-expanded": String(si), onclick: () => { abierto = si ? "" : id; if (visor) { visor.elegido = si ? null : c.id; visor.pintar(); } pintarProps(); } }, el("i", { className: p.op, title: OPS3D[p.op] }, icono({ sumar: "mas", restar: "menos", cortar: "tilde", vaciar: "elipse" }[p.op], 13)), el("span", { textContent: t })),
            si ? [botonIcono("arriba", "Subir", () => mover(c, i, -1, ci)), botonIcono("abajo", "Bajar", () => mover(c, i, 1, ci)), botonIcono("copiar", "Duplicar", () => { c.pasos.splice(i + 1, 0, structuredClone(p)); abierto = `${ci}.${i + 1}`; cambio(); }), botonIcono("tacho", "Quitar", () => { if (c.pasos.filter((x) => x.op === "sumar").length === 1 && p.op === "sumar") return aviso("Es lo único que tiene la pieza. Sumale otra forma antes.", "alerta"); c.pasos.splice(i, 1); abierto = ""; cambio(); })] : null), si ? detallePaso(p) : null);
        })));
    });
    props.replaceChildren(...P); props.scrollTop = arriba;
  }
  const sumar = (ci, p) => { doc.cuerpos[ci].pasos.push(p); abierto = `${ci}.${doc.cuerpos[ci].pasos.length - 1}`; cambio(); };
  const mover = (c, i, d, ci) => { const j = i + d; if (j < 0 || j >= c.pasos.length) return; [c.pasos[i], c.pasos[j]] = [c.pasos[j], c.pasos[i]]; abierto = `${ci}.${j}`; cambio(); };

  // --- arriba y abajo
  const bAtras = botonIcono("deshacer", "Deshacer (Ctrl+Z)", () => viajar(historia, futuro)), bAdelante = botonIcono("rehacer2", "Rehacer (Ctrl+Y)", () => viajar(futuro, historia));
  const botones = () => { bAtras.disabled = !historia.length; bAdelante.disabled = !futuro.length; };
  let sacando = false;
  const sacar = (como, bambu) => { if (sacando || !doc) return; sacando = true; bajar.disabled = imprimir.disabled = true; estado.textContent = "Preparando el archivo…"; intentar(() => sacarPieza(sacador, doc, como, bambu)).finally(() => { sacando = false; bajar.disabled = imprimir.disabled = false; estado.textContent = ""; }); };
  const bajar = boton("Descargar", () => menu(bajar, [{ ico: "cubo", texto: "3MF (el mejor para imprimir)", hacer: () => sacar("3mf") }, { ico: "archivo", texto: "STL (anda en cualquier programa)", hacer: () => sacar("stl") }, { ico: "imagen", texto: "Foto de la pieza", hacer: () => intentar(async () => descargar(`${nombreDeArchivo(doc)}.png`, await (await fetch(visor.foto(1600, 1200, "image/png"))).blob())) }]), { ico: "bajar" });
  const imprimir = boton("Abrir en Bambu Studio", () => sacar("3mf", true), { ico: "impresora", clase: "btn primario" });
  const mas = botonIcono("puntos", "Más opciones", () => menu(mas, [{ ico: "copiar", texto: "Hacer una copia", hacer: () => intentar(async () => { await guardar(); await guardarPiezaNueva({ ...doc, nombre: `${doc.nombre} (copia)`.slice(0, 60) }, visor.foto()); }) }, { ico: "tacho", texto: "Borrar la pieza", peligro: true, hacer: async () => { if (await confirmar("¿Borrar esta pieza?", "No se puede recuperar.", "Borrar", true)) intentar(async () => { borrado = true; clearTimeout(porGuardar); await post(`/api/piezas/${pid}/borrar`); ir("#/piezas"); }); } }]));
  nombre.onchange = () => { doc.nombre = nombre.value.trim() || "Pieza"; nombre.value = doc.nombre; cambio(false); };
  const pedir = el("input", { placeholder: "Pedile un cambio: «12 cm de ancho», «más alta», «agregale dos agujeros»…", "aria-label": "Pedile un cambio a Timai" }), bPedir = el("button", { className: "btn primario", textContent: "Cambiar" }), forma = el("form", { className: "pedir-diseno" }, icono("chispa", 18), pedir, bPedir);
  const pensando = (si) => { pedir.disabled = bPedir.disabled = si; bPedir.textContent = si ? "Pensando…" : "Cambiar"; marco.classList.toggle("armando", si); };
  // Si lo que armó la IA no cierra o tiene partes sueltas, se lo digo una vez y lo arregla sola.
  async function poner(datosNuevos, pedido) {
    recordar(); doc = { ...datosNuevos, color: datosNuevos.color || doc.color }; ultimaFoto = foto(); nombre.value = doc.nombre; abierto = ""; primera = true; pintarProps(); guardarLuego(); botones();
    await corregir(pedido);
  }
  async function corregir(pedido) {
    const r = await armar();
    if (!r || !app.ia.lista) return;
    const problema = r.error || revisarPieza(cuerpos).filter((a) => a.nivel === "mal" || /pedazos/.test(a.para)).map((a) => a.para).join(". ");
    if (!problema) return;
    estado.textContent = "Le encontré un problema y lo estoy arreglando…";
    try {
      const { datos: d } = await post("/api/piezas/pedir", { pedido, datos: doc, problema }), prueba = await sacador.hacer({ doc: conTextos(d) });
      if (fuera || (!r.error && revisarPieza(prueba.cuerpos).filter((a) => a.nivel === "mal").length > revisarPieza(cuerpos).filter((a) => a.nivel === "mal").length)) return;
      recordar(); doc = d; ultimaFoto = foto(); nombre.value = doc.nombre; primera = true; await armar(); pintarProps(); guardarLuego();
    } catch (e) { /* queda la primera, con el aviso a la vista */ } finally { if (!fuera) estado.textContent = ""; }
  }
  // Lo que se entiende sin IA se hace ahí mismo. Si con esas medidas la pieza no se puede armar, vuelve a como estaba.
  async function directo(t) {
    if (/^(?:deshace(?:r|lo)?|deshacé(?:lo)?|volv[eé] atr[aá]s|como estaba)[.! ]*$/i.test(t)) { if (!historia.length) return false; viajar(historia, futuro); return true; }
    const r = cambioDePieza(t, doc);
    if (!r) return false;
    clearTimeout(porArmar); arrastra = false;
    const antes = foto();
    recordar(); doc = r.doc; ultimaFoto = foto(); botones();
    const a = await armar();
    if (fuera) return true;
    if (a?.error) { doc = JSON.parse(antes); ultimaFoto = foto(); historia.pop(); botones(); pintarProps(); await armar(); aviso(`Con esa medida la pieza no se puede armar, así que la dejé como estaba. (${r.dicho})`, "alerta"); return true; }
    pintarProps(); guardarLuego(); aviso(`${r.dicho}.`, "ok");
    return true;
  }
  forma.onsubmit = async (ev) => {
    ev.preventDefault();
    const t = pedir.value.trim();
    if (!t || !doc || pedir.disabled) return;
    pedir.disabled = bPedir.disabled = true;
    try { if (await directo(t)) { pedir.value = ""; return; } } finally { pedir.disabled = bPedir.disabled = false; if (!fuera) pedir.focus(); }
    if (!app.ia.lista) return aviso("Para ese cambio hace falta la IA, que viene gratis con tu cuenta. Sin ella entiendo cosas como «más alta», «12 cm de ancho» o «de color rojo».", "alerta");
    pensando(true);
    intentar(async () => { const { datos: d } = await post("/api/piezas/pedir", { pedido: t, datos: doc }); if (fuera) return; pedir.value = ""; pensando(false); await poner(d, t); }).finally(() => pensando(false));
  };
  raiz.append(el("header", { className: "vista-cab" }, el("a", { className: "btn-icono", href: "#/piezas", title: "Volver a Piezas 3D", "aria-label": "Volver a Piezas 3D" }, icono("volver")), nombre, estado, el("span", { className: "espacio" }), bAtras, bAdelante, mas, bajar, imprimir),
    el("div", { className: "mesa-diseno mesa-pieza" }, el("div", { className: "centro-diseno" }, marco, vistas, forma), props));
  const tema = new MutationObserver(() => { visor.linea = colorDe("--tenue"); visor.pintar(); }), colorDe = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
  botones();
  intentar(async () => {
    const d = await api(`/api/piezas/${encodeURIComponent(pid)}`).catch((e) => { ir("#/piezas"); throw e; });
    if (fuera) return;
    doc = d.datos; ultimaFoto = foto(); nombre.value = doc.nombre;
    visor = new Visor3D(lienzo, { cama: CAMA }); visor.linea = colorDe("--tenue"); lienzo.setAttribute("aria-label", "La pieza en 3D. Con las flechas la girás."); tema.observe(document.documentElement, { attributes: true, attributeFilter: ["data-tema"] });
    pintarProps(); pedidoViejo = app.pedidoPieza || ""; app.pedidoPieza = null;
    if (pedidoViejo) await corregir(pedidoViejo); else await armar();
    if (!d.miniatura) guardarLuego();
  });
  return {
    tecla(ev) { if (!doc || /INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName) || $("dialog[open]")) return; const k = ev.key.toLowerCase(); if (ev.ctrlKey && k === "z") ev.shiftKey ? viajar(futuro, historia) : viajar(historia, futuro); else if (ev.ctrlKey && k === "y") viajar(futuro, historia); else return; ev.preventDefault(); return true; },
    salir() { if (porGuardar && !borrado) guardar(); fuera = true; clearTimeout(porArmar); tema.disconnect(); o.cerrar(); sacador.cerrar(); visor?.cerrar(); },
    prueba: { get doc() { return doc; }, get cuerpos() { return cuerpos; }, get visor() { return visor; } },
  };
}

// ------------------------------------------------------------------ en el chat: la pieza que mandó la IA, para girar ahí mismo
function tarjetaPieza(d) {
  if (!Array.isArray(d.cuerpos) || !d.cuerpos.length) throw new Error("sin cuerpos");
  const doc = { nombre: String(d.nombre || "Pieza").slice(0, 60), color: d.color, medidas: Array.isArray(d.medidas) ? d.medidas : [], textos: d.textos, cuerpos: d.cuerpos.map((c, i) => ({ ...c, id: `c${i + 1}`, color: c.color || d.color })) };
  const lienzo = el("canvas", { className: "lienzo-3d", "aria-label": `${doc.nombre} en 3D` }), marco = el("div", { className: "marco-3d chico armando" }, lienzo), datos = el("small", { className: "tenue" });
  const abrir = boton("Cambiar medidas e imprimir", () => intentar(async () => { abrir.disabled = true; try { await guardarPiezaNueva(doc, visor?.foto() || ""); } finally { abrir.disabled = false; } }), { ico: "cubo", clase: "btn primario chico" });
  let visor = null;
  const caja = el("section", { className: "visual v-pieza" }, el("header", {}, el("b", { textContent: doc.nombre }), datos), marco, el("div", { className: "fila" }, abrir));
  // Se arma recién cuando se ve, y suelta la placa de video cuando se va de la pantalla: el navegador deja pocas abiertas a la vez.
  let mallas = null, falla = null, cargando = false;
  const mirar = new IntersectionObserver(async ([e]) => {
    if (!e.isIntersecting) { if (visor) { visor.cerrar(); visor = null; const n = lienzo.isConnected ? lienzo : $("canvas", marco), otro = n.cloneNode(); n.replaceWith(otro); } return; }
    if (visor || cargando || falla) return;
    cargando = true;
    const o = mallas ? null : obrero();
    try { mallas ||= (await o.hacer({ doc: conTextos(doc) })).cuerpos; const c = $("canvas", marco); if (!c.isConnected) return; visor = new Visor3D(c); visor.poner(mallas); datos.textContent = `${tamDe(mallas).join(" · ")} mm`; }
    catch (x) { falla = x; marco.replaceChildren(el("p", { className: "tenue", textContent: `No la pude armar: ${x.message} Pedímela de nuevo, con las medidas.` })); abrir.hidden = true; }
    finally { cargando = false; marco.classList.remove("armando"); o?.cerrar(); }
  });
  mirar.observe(marco);
  return caja;
}
