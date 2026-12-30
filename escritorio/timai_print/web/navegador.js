"use strict";
// El navegador de Timai se abre al costado, adentro de la ventana, o aparte (navegador.py). Acá: activarlo, abrirlo y lo que guardaste como inspiración.

const navActivo = () => !!app.config?.navegador?.activado;
async function activarNavegador() {
  if (navActivo()) return true;
  if (!(await dialogo({
    titulo: "Activar el navegador", aceptar: "Activar", cancelar: "Ahora no",
    cuerpo: el("ul", { className: "permisos" }, el("li", {}, icono("globo", 17), el("span", { textContent: "Podés entrar a cualquier página, y puede haber cosas que no son para tu edad." })),
      el("li", {}, icono("candado", 17), el("span", { textContent: "La búsqueda (DuckDuckGo) sale siempre en modo seguro. Las páginas no pueden usar tu cámara, micrófono ni ubicación." })),
      el("li", {}, icono("ojo", 17), el("span", { textContent: "Timai lee o maneja una página solo si se lo pedís. Ahí el texto va a la IA para contestarte." }))),
  }))) return false;
  const d = await post("/api/config", { navegador: { activado: true } });
  app.config = d.config;
  return true;
}
function abrirNavegador(url = "") {
  return intentar(async () => { if (await activarNavegador()) await post("/api/navegador/abrir", { url, tema: document.documentElement.dataset.tema }); });
}

// «Navegar por vos»: el pedido se hace en la ventana del navegador, donde se ve cada paso.
let navegarPorVos = (pedido) => intentar(async () => {
  if (!(await activarNavegador())) return;
  await post("/api/navegador/abrir", { pedido, tema: document.documentElement.dataset.tema });
  aviso("Lo hago en el navegador. Podés mirar y frenarme cuando quieras.");
});

// Una página hecha en Timai, en grande: la ventana del navegador la muestra aislada, igual que acá.
const verEnNavegador = (codigo) => intentar(async () => { if (await activarNavegador()) await abrirNavegador((await post("/api/navegador/vista", { codigo })).url); });

// Lo que se le pide a Timai para hacer una página «con este aire»: colores y letras, nunca el código ni los textos de otro.
const pedidoEstilo = (e) => `Con un estilo como el de ${new URL(e.url).hostname.replace(/^www\./, "")}: colores ${[...new Set([...e.fondos, ...e.textos])].slice(0, 6).join(", ")}${e.letras.length ? `; letras ${[...new Set(e.letras.map((l) => l.split("|")[0]))].slice(0, 3).join(", ")}` : ""}. Que los textos, los dibujos y el armado sean propios.\n\nHaceme una página para `;
const muestras = (colores) => el("div", { className: "muestras" }, colores.map((c) => el("button", { type: "button", title: `Copiar ${c}`, "aria-label": `Copiar ${c}`, style: { background: c }, onclick: () => copiar(c) })));

// o: abrir(e), usar(texto) → qué hacer al tocarla y al pedir una con ese estilo
function tarjetaInspiracion(e, o) {
  const mas = botonIcono("puntos", "Opciones", () => menu(mas, [{ ico: "chispa", texto: "Hacé una mía con este estilo", hacer: () => o.usar(pedidoEstilo(e)) }, { ico: "tacho", texto: "Sacar", peligro: true, hacer: () => intentar(async () => { await post("/api/navegador/inspiracion", { sacar: e.id }); nodo.remove(); }) }]));
  const nodo = el("article", { className: "tarjeta inspira" }, el("button", { type: "button", className: "inspira-foto", title: `Abrir ${e.url}`, onclick: () => o.abrir(e) }, e.foto ? el("img", { src: e.foto, alt: "" }) : icono("globo", 28)),
    el("div", { className: "tarjeta-cab" }, el("h3", { textContent: e.titulo }), mas), muestras(e.fondos.concat(e.textos).filter((c, i, l) => l.indexOf(c) === i).slice(0, 7)));
  return nodo;
}

Vistas.navegador = {
  montar(raiz) {
    const cuerpo = el("div", {});
    raiz.append(cabecera("Navegador", "Entrá a cualquier página con Timai al lado: la resume, te dice qué colores y letras usa y te ayuda a hacer la tuya.", boton("Abrir el navegador", () => abrirNavegador(), { ico: "globo", clase: "btn primario" })), cuerpo);
    const usar = (texto) => { app.paraChat = { texto, modo: "pagina" }; ir("#/"); };
    const pintar = () => intentar(async () => {
      const { guardadas } = await api("/api/navegador/inspiracion"), enlaces = el("input", { type: "checkbox", checked: !!app.config?.navegador?.enlaces, onchange: () => intentar(async () => { if (enlaces.checked && !(await activarNavegador())) { enlaces.checked = false; return; } app.config = (await post("/api/config", { navegador: { enlaces: enlaces.checked } })).config; }) });
      cuerpo.replaceChildren(el("label", { className: "interruptor" }, enlaces, el("span", { textContent: "Abrir acá los enlaces de las charlas" })), el("h2", { textContent: "Inspiración guardada" }),
        guardadas.length ? el("div", { className: "grilla" }, guardadas.map((e) => tarjetaInspiracion(e, { abrir: (x) => abrirNavegador(x.url), usar }))) : el("p", { className: "tenue", textContent: "Cuando veas una página que te guste, tocá «Guardar» en el navegador y queda acá con sus colores y sus letras." }));
    });
    pintar();
    return { alEvento(tipo) { if (tipo === "inspiracion") pintar(); } };
  },
};

// Los enlaces de las charlas se abren acá si lo elegiste.
addEventListener("click", (e) => {
  const a = e.target.closest?.("a[target=_blank]");
  if (!a || !/^https?:$/.test(a.protocol) || !a.closest(".msj") || !navActivo() || !app.config.navegador.enlaces || document.body.classList.contains("col-nav")) return;
  e.preventDefault();
  abrirNavegador(a.href);
});
