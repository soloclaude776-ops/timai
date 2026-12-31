"use strict";
// Inicio del chat: la carita, el cuadro para pedir, y una galería para ver y tocar cosas antes de escribir nada.

const PEDIDOS = [
  ["globo", "Una página", "Haceme una página para "], ["juego", "Un juego", "Haceme un juego de "], ["libro", "Estudiar", "Ayudame a estudiar con un cuestionario y tarjetas sobre "],
  ["grafico", "Un gráfico", "Haceme un gráfico con estos datos: "], ["texto", "Un texto", "Escribime un texto para "], ["diseno", "Un diseño", null], ["chispa", "Sorprendeme", "*"],
];
const PEDIDO_DISENO = "Haceme el diseño de un afiche, como imagen, para ";   // el celular no tiene el editor de Diseño
// Páginas que ya vienen hechas: abren al instante, sin gastar un pedido de IA, y se pueden cambiar hablando.
const EJEMPLOS = [["sistema-solar", "Sistema solar", "Tocá un planeta"], ["viborita", "Viborita", "Juego con récord"], ["cumple", "Invitación", "Con confeti y cuenta regresiva"], ["mandala", "Mandala mágico", "Dibujá y se repite"], ["cafe", "Página de un café", "Con carta y filtros"], ["piano", "Piano de colores", "Suena de verdad"]];
const saludo = () => { const h = new Date().getHours(); return h < 6 ? "¿Qué hacemos?" : h < 13 ? "Buen día. ¿Qué hacemos?" : h < 20 ? "Buenas tardes. ¿Qué hacemos?" : "Buenas noches. ¿Qué hacemos?"; };

function armarInicio(hilo, col) {
  const cara = el("img", { src: "icono.svg?v=5", alt: "", className: "inicio-cara" });
  const titulo = el("h1", { textContent: saludo() }), nota = el("p", { className: "tenue", hidden: true, textContent: "No se guarda en ningún lado y Timai no va a recordar nada de lo que hablen." });
  const arriba = el("div", { className: "inicio" }, cara, titulo, nota);
  const pedidos = el("div", { className: "pedidos" }, PEDIDOS.map(([i, t, p]) => el("button", { type: "button", onclick: () => (p === "*" ? sorprender() : p ? hilo.red.poner(p) : app.celular ? hilo.red.poner(PEDIDO_DISENO) : ir("#/diseno")) }, icono(i, 19), el("span", { textContent: t }))));
  const falta = el("div"), mias = el("section", { hidden: true }), abajo = el("div", { className: "inicio-abajo" }, pedidos, falta, mias,
    el("section", {}, el("header", {}, el("h2", { textContent: "Ya hechas: tocá una y pedile cambios" })), el("div", { className: "galeria" }, EJEMPLOS.map(([id, t, d]) => el("button", { type: "button", className: "obra", onclick: (e) => abrirEjemplo(e.currentTarget, id) },
      el("img", { src: `ejemplos/${id}.webp`, alt: "", loading: "lazy" }), el("span", {}, el("b", { textContent: t }), el("small", { textContent: d })))))));
  function sorprender() {
    let ultimas = [];
    try { ultimas = JSON.parse(localStorage.getItem("sorpresas") || "[]"); } catch (e) {}
    const { cosa, texto } = sorpresa(ultimas);
    try { localStorage.setItem("sorpresas", JSON.stringify([cosa, ...ultimas].slice(0, 16))); } catch (e) {}
    hilo.enviar(texto);
  }
  hilo.caja.before(arriba);
  hilo.red.nodo.after(abajo);
  TimaiOjos.agregar(cara);
  col.scrollTop = 0;
  async function abrirEjemplo(b, id) {
    b.disabled = true;
    await intentar(async () => { const { charla } = await post(`/api/ejemplos/${id}`); document.dispatchEvent(new CustomEvent("charlas")); ir(`#/chat/${charla}`); });
    b.disabled = false;
  }
  const toca = el("div"); falta.after(toca);
  const tocaRepasar = () => api("/api/mazos").then(({ mazos }) => { const n = mazos.reduce((s, m) => s + m.hoy, 0); toca.replaceChildren(...(n ? [el("a", { className: "conectar-ia toca-repasar", href: "#/repaso/hoy" }, icono("libro", 20), el("b", { textContent: n === 1 ? "Te toca repasar una tarjeta" : `Te toca repasar ${n} tarjetas` }), icono("adelante", 16))] : [])); }).catch(() => {});
  const yo = {
    actualizar() { if (app.modo !== "empresa" && !app.celular) tocaRepasar(); falta.replaceChildren(app.config && !app.ia.lista ? tarjetaSinIA() : ""); },
    remove() { arriba.remove(); abajo.remove(); },
    temporal(si) { titulo.textContent = si ? "Charla temporal" : saludo(); nota.hidden = !si; abajo.hidden = si; },
  };
  yo.actualizar();
  api("/api/paginas").then(({ paginas }) => {
    if (!paginas.length || !abajo.isConnected) return;
    mias.hidden = false;
    mias.append(el("header", {}, el("h2", { textContent: "Tus páginas" })), el("div", { className: "galeria" }, paginas.map((p) => el("a", { className: "obra", href: `#/chat/${p.charla}${app.celular ? "/ver" : ""}` }, miniatura(p.codigo, p.lengua, esSVG(p.codigo, p.lengua) ? { ancho: 620, alto: 388 } : {}), el("span", {}, el("b", { textContent: tituloPagina(p.codigo, p.lengua) }), el("small", { textContent: hace(p.creado) }))))));
  }).catch(() => {});
  return yo;
}
