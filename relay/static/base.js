"use strict";
// Herramientas comunes de la ventana: pedidos, avisos, diálogos, íconos, Markdown, colores de código y diferencias.

const $ = (s, raiz = document) => raiz.querySelector(s);
const $$ = (s, raiz = document) => [...raiz.querySelectorAll(s)];
const el = (tag, props = {}, ...hijos) => {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k === "data") Object.assign(n.dataset, v);
    else if (k.startsWith("aria-") || k === "role") n.setAttribute(k, v);
    else if (k === "style" && typeof v === "object") for (const [a, b] of Object.entries(v)) a.startsWith("--") ? n.style.setProperty(a, b) : (n.style[a] = b);
    else n[k] = v;
  }
  for (const h of hijos.flat()) if (h != null && h !== false) n.append(h);
  return n;
};

// Cada sección se registra acá: Vistas.nombre = { montar(raiz, partes) → { alEvento, salir, … } }. Ver app.js.
const Vistas = {};
let vistaActual = null;

const app = { estado: null, config: null, plugins: [], ia: { lista: false, nombre: "Sin IA" }, vista: "", hayImpresora: false };

// ------------------------------------------------------------------ íconos (trazo simple, un solo color)
const TRAZOS = {
  inicio: "M3 11 12 4l9 7M5 10v10h5v-6h4v6h5V10", chat: "M4 5h16v11H9l-5 4z", proyectos: "M3 6h6l2 2h10v11H3z",
  codigo: "m8 7-5 5 5 5M16 7l5 5-5 5M14 4l-4 16", diseno: "M4 20l4-1L19 8l-3-3L5 16zM14 7l3 3", reloj: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18ZM12 7v5l3 2",
  impresora: "M4 4h16v16H4zM8 4v5h8V4M12 9v3M7 17h10", dispositivos: "M4 6h10v9H4zM2 19h12M17 9h4v10h-4z", lab: "M9 3h6M10 3v6l-5 9a2 2 0 0 0 2 3h10a2 2 0 0 0 2-3l-5-9V3M7.5 15h9",
  ajustes: "M4 7h10M18 7h2M4 17h2M10 17h10M16 5v4M8 15v4", mas: "M12 5v14M5 12h14", lupa: "M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14ZM16 16l5 5",
  enlace: "M10 14a4 4 0 0 0 6 .4l3-3a4 4 0 0 0-5.700-5.700L12 7M14 10a4 4 0 0 0-6-.4l-3 3a4 4 0 0 0 5.700 5.700L12 17", plegar: "M4 5h16v14H4zM9 5v14", enviar: "M12 19V5M6 11l6-6 6 6", frenar: "M7 7h10v10H7z", onda: "M4 10v4M8 6.5v11M12 3.5v17M16 7.5v9M20 10v4", mic: "M12 3a3 3 0 0 1 3 3v5a3 3 0 0 1-6 0V6a3 3 0 0 1 3-3ZM5 11a7 7 0 0 0 14 0M12 18v3",
  clip: "m20 11-8 8a5 5 0 0 1-7-7l9-9a3.5 3.5 0 0 1 5 5l-9 9a2 2 0 0 1-3-3l8-8", copiar: "M9 9h11v11H9zM5 15H4V4h11v1", rehacer: "M20 11a8 8 0 1 0-2 6M20 5v6h-6",
  parlante: "M4 10v4h4l5 4V6l-5 4zM16 9a4 4 0 0 1 0 6M18.500 6.500a8 8 0 0 1 0 11", bandera: "M5 21V4h12l-2 4 2 4H5", lapiz: "M4 20l4-1L19 8l-3-3L5 16z", tacho: "M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v5M14 11v5",
  puntos: "M5.6 12a.6.6 0 1 1-1.2 0 .6.6 0 0 1 1.2 0ZM12.6 12a.6.6 0 1 1-1.2 0 .6.6 0 0 1 1.2 0ZM19.6 12a.6.6 0 1 1-1.2 0 .6.6 0 0 1 1.2 0Z", cerrar: "M6 6l12 12M18 6 6 18", ojo: "M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12ZM12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6Z",
  bajar: "M12 4v11M7 11l5 5 5-5M5 20h14", archivo: "M6 3h8l5 5v13H6zM14 3v5h5", carpeta: "M3 6h6l2 2h10v11H3z", deshacer: "M9 7 4 12l5 5M4 12h11a5 5 0 0 1 0 10h-2", rehacer2: "m15 7 5 5-5 5M20 12H9a5 5 0 0 0 0 10h2",
  tilde: "m5 12 5 5 9-10", chispa: "M12 3l2 6 6 2-6 2-2 6-2-6-6-2 6-2z", cerebro: "M9 4a3 3 0 0 0-3 3 3 3 0 0 0-2 5 3 3 0 0 0 2 5 3 3 0 0 0 6 1V6a2 2 0 0 0-3-2ZM15 4a3 3 0 0 1 3 3 3 3 0 0 1 2 5 3 3 0 0 1-2 5 3 3 0 0 1-6 1",
  imagen: "M4 5h16v14H4zM4 16l5-5 4 4 3-3 4 4M15 9h.01", enchufe: "M9 3v5M15 3v5M6 8h12v3a6 6 0 0 1-12 0zM12 17v4", terminal: "M3 5h18v14H3zM7 9l3 3-3 3M12 15h5", globo: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18ZM3 12h18M12 3c3 3 3 15 0 18-3-3-3-15 0-18Z",
  cubo: "M12 3l8 4.500v9L12 21l-8-4.500v-9zM4 7.500l8 4.500 8-4.500M12 12v9", girar: "M20 12a8 8 0 1 1-2.500-5.800M20 4v5h-5", regla: "M3 8h18v8H3zM7 8v3M11 8v4M15 8v3M19 8v4", celular: "M7 3h10v18H7zM11 18h2", robot: "M5 9h14v10H5zM12 5v4M9 13v2M15 13v2M2 13v3M22 13v3", monitor: "M3 5h18v12H3zM9 21h6M12 17v4", pausa: "M8 5v14M16 5v14", seguir: "M7 4v16l12-8z",
  nube: "M7 18a4 4 0 0 1 0-8 5 5 0 0 1 10-1 4 4 0 0 1 0 9z", pin: "M9 4h6l-1 6 3 3H7l3-3zM12 13v7", texto: "M5 6V4h14v2M12 4v16M9 20h6", rect: "M4 6h16v12H4z", elipse: "M12 20a8 8 0 1 0 0-16 8 8 0 0 0 0 16Z",
  linea: "M4 19 20 5", triangulo: "M12 5l9 15H3z", estrella: "m12 3 2.700 6 6.300.600-4.800 4.300 1.500 6.300L12 17l-5.700 3.200 1.500-6.300L3 9.600 9.300 9z", capas: "m12 4 9 5-9 5-9-5zM3 14l9 5 9-5", arriba: "m6 14 6-6 6 6", abajo: "m6 10 6 6 6-6",
  adelante: "M9 5l7 7-7 7", tablet: "M5 3h14v18H5zM11 18h2", agrandar: "M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5", senalar: "M4 4l6.500 16 2.300-6.700L19.500 11z", tabla: "M4 5h16v14H4zM4 10h16M4 14.500h16M10 5v14", menos: "M6 12h12",
  paleta: "M12 21a9 9 0 1 1 9-9c0 2.500-2 3.500-4 3.500h-1.500a1.800 1.800 0 0 0-1 3.300c.8.700.3 2.200-2.500 2.200ZM7.500 12h.01M10 7.500h.01M15 8h.01", juego: "M7 8h10a4 4 0 0 1 4 4.500l-.6 3.500a2.300 2.300 0 0 1-4 1L15 15H9l-1.400 2a2.300 2.300 0 0 1-4-1L3 12.500A4 4 0 0 1 7 8ZM8 10.500v3M6.500 12h3M16 12h.01", musica: "M9 18V6l10-2v12M9 18a2.500 2.500 0 1 1-5 0 2.500 2.500 0 0 1 5 0ZM19 16a2.500 2.500 0 1 1-5 0 2.500 2.500 0 0 1 5 0Z", libro: "M12 6c-2-1.500-5-2-8-2v14c3 0 6 .5 8 2 2-1.500 5-2 8-2V4c-3 0-6 .5-8 2ZM12 6v14", idea: "M9 18h6M10 21h4M8 14.500a6 6 0 1 1 8 0c-.7.700-1 1.500-1 2.500H9c0-1-.3-1.800-1-2.500Z",
  corazon: "M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.600-7 10-7 10Z", emoji: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18ZM8.500 14.500c2 2.200 5 2.200 7 0M9 9.500h.01M15 9.500h.01",
  foco: "M9 18h6M10 21h4M12 3a6 6 0 0 0-4 10.500c1 1 1 1.500 1 2.500h6c0-1 0-1.500 1-2.500A6 6 0 0 0 12 3Z", grafico: "M4 20h16M7 20v-7M12 20V5M17 20v-10",
  candado: "M6 11h12v9H6zM9 11V8a3 3 0 0 1 6 0v3", volver: "M15 5l-7 7 7 7", persona: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8ZM4 21a8 8 0 0 1 16 0",
};
function icono(nombre, tam = 18) {
  const NS = "http://www.w3.org/2000/svg";
  const s = document.createElementNS(NS, "svg");
  s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("width", tam); s.setAttribute("height", tam);
  s.setAttribute("class", "ico"); s.setAttribute("aria-hidden", "true");
  const p = document.createElementNS(NS, "path");
  p.setAttribute("d", TRAZOS[nombre] || TRAZOS.puntos);
  s.append(p);
  return s;
}
const boton = (texto, alTocar, { ico, clase = "btn", titulo } = {}) =>
  el("button", { type: "button", className: clase, onclick: alTocar, title: titulo || "", "aria-label": titulo || texto || "" },
    ico ? icono(ico) : null, texto ? el("span", { textContent: texto }) : null);
const botonIcono = (ico, titulo, alTocar, clase = "btn-icono") => boton("", alTocar, { ico, titulo, clase });

// ------------------------------------------------------------------ pedidos
async function api(ruta, opciones = {}) {
  const r = await fetch(ruta, opciones);
  const tipo = r.headers.get("content-type") || "";
  const datos = tipo.includes("json") ? await r.json() : await r.text();
  if (!r.ok) throw new Error(datos.error || datos.detail || r.statusText);
  return datos;
}
const post = (ruta, cuerpo) => api(ruta, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(cuerpo || {}) });
// Hace algo y, si falla, muestra el motivo en vez de romperse en silencio.
async function intentar(fn) { try { return await fn(); } catch (e) {
  // Una falla nuestra no se cuenta en inglés: queda en la consola y acá va algo que se entienda.
  const nuestra = e instanceof TypeError || e instanceof ReferenceError || e instanceof SyntaxError; if (nuestra) console.error(e);
  aviso(nuestra ? "Algo no anduvo. Probá de nuevo." : e.message, "error");
} }

function aviso(texto, nivel = "info", notificar = false) {
  const n = el("div", { className: `aviso ${nivel}`, textContent: texto, onclick: () => n.remove() });
  const c = $("#avisos");
  for (const x of [...c.children]) if (x.textContent === texto) x.remove();   // el mismo aviso no se apila
  if (nivel === "ok") c.querySelectorAll(".alerta").forEach((x) => x.remove());   // si ya salió bien, lo que faltaba sobra
  while (c.children.length > 2) c.firstElementChild.remove();
  n.desde = Date.now();
  c.append(n);
  setTimeout(() => n.remove(), nivel === "error" || nivel === "alerta" ? 12000 : 5000);
  if (notificar && "Notification" in window && Notification.permission === "granted" && document.hidden)
    new Notification("Timai Desktop", { body: texto, icon: "icono.svg?v=5" });
}

// Al cambiar de pantalla se van los avisos de la anterior; el que salió recién, que suele venir con el cambio, queda.
addEventListener("hashchange", () => document.querySelectorAll("#avisos .aviso:not(.error)").forEach((n) => { if (Date.now() - n.desde > 1500) n.remove(); }));

// ------------------------------------------------------------------ diálogos
// campos: [{id, etiqueta, tipo: "texto"|"largo"|"clave"|"elegir", valor, ayuda, opciones: [[valor, texto]]}]
function dialogo({ titulo, texto, campos = [], aceptar = "Aceptar", cancelar = "Cancelar", peligro = false, cuerpo = null }) {
  return new Promise((ok) => {
    const entradas = {};
    const filas = campos.map((c) => {
      const e = c.tipo === "largo" ? el("textarea", { rows: c.filas || 4, value: c.valor || "" })
        : c.tipo === "elegir" ? el("select", {}, c.opciones.map(([v, t]) => el("option", { value: v, textContent: t, selected: v === c.valor })))
        : el("input", { type: { clave: "password", fecha: "date", hora: "time" }[c.tipo] || "text", value: c.valor || "", autocomplete: "off", inputMode: c.tipo === "numero" ? "decimal" : "" });
      e.placeholder = c.ejemplo || "";
      if (c.lista?.length) e.setAttribute("list", `lista-${c.id}`);
      entradas[c.id] = e;
      return el("label", { className: "campo" }, el("span", { textContent: c.etiqueta }), e, c.lista?.length ? el("datalist", { id: `lista-${c.id}` }, c.lista.map((v) => el("option", { value: v }))) : null, c.ayuda ? el("small", { textContent: c.ayuda }) : null);
    });
    const d = el("dialog", { className: "cuadro" });
    const fin = (v) => { d.close(); d.remove(); ok(v); };
    const form = el("form", { onsubmit: (ev) => { ev.preventDefault(); fin(campos.length ? Object.fromEntries(Object.entries(entradas).map(([k, e]) => [k, e.value.trim()])) : true); } },
      el("h2", { textContent: titulo }), texto ? el("p", { className: "tenue", textContent: texto }) : null, cuerpo, filas,
      el("div", { className: "fila final" }, cancelar ? boton(cancelar, () => fin(null), { clase: "btn" }) : null,
        el("button", { className: "btn " + (peligro ? "peligro-lleno" : "primario"), textContent: aceptar })));
    d.append(form);
    d.addEventListener("cancel", (ev) => { ev.preventDefault(); fin(null); });
    document.body.append(d);
    d.showModal();
    (Object.values(entradas)[0] || $(".btn.primario, .btn.peligro-lleno", d)).focus();
  });
}
const confirmar = (titulo, texto, aceptar = "Sí", peligro = false) => dialogo({ titulo, texto, aceptar, cancelar: "No", peligro });

// El logo de un servicio, siempre sobre blanco: así se ven también los que son negros.
const logoDe = (src, lado = 24) => el("span", { className: "logo-de", "aria-hidden": "true", style: { width: `${lado}px`, height: `${lado}px` } }, el("img", { src, alt: "" }));
function menu(ancla, opciones) {
  $$(".menu").forEach((m) => m.remove());
  const m = el("div", { className: "menu", role: "menu" });
  const cerrar = (ev) => { if (!ev || !m.contains(ev.target)) { m.remove(); removeEventListener("pointerdown", cerrar, true); removeEventListener("keydown", tecla, true); } };
  const tecla = (ev) => { if (ev.key === "Escape") { ev.stopPropagation(); cerrar(); ancla.focus(); } };
  for (const o of opciones) if (o) m.append(el("button", { type: "button", role: "menuitem", className: o.peligro ? "peligro" : "", onclick: () => { cerrar(); o.hacer(); } }, o.logo ? logoDe(o.logo, 18) : icono(o.ico || "puntos", 16), el("span", { textContent: o.texto }), o.elegido ? icono("tilde", 15) : null));
  m.onkeydown = (ev) => {
    const paso = { ArrowDown: 1, ArrowUp: -1 }[ev.key], f = $$("button", m);
    if (paso) { ev.preventDefault(); f[(f.indexOf(document.activeElement) + paso + f.length) % f.length].focus(); }
  };
  (ancla.closest("dialog") || document.body).append(m);   // sobre una ventana abierta, si no va adentro queda tapado
  const c = ancla.getBoundingClientRect();
  m.style.left = `${Math.max(8, Math.min(c.right - m.offsetWidth, innerWidth - m.offsetWidth - 8))}px`;
  m.style.top = `${c.bottom + m.offsetHeight + 8 > innerHeight ? c.top - m.offsetHeight - 4 : c.bottom + 4}px`;
  setTimeout(() => { addEventListener("pointerdown", cerrar, true); addEventListener("keydown", tecla, true); });
  $("button", m)?.focus();
}

// ------------------------------------------------------------------ varios
function hace(ts) {
  const s = Date.now() / 1000 - ts;
  if (s < 90) return "recién";
  if (s < 3600) return `hace ${Math.round(s / 60)} min`;
  if (s < 86400) return `hace ${Math.round(s / 3600)} h`;
  if (s < 172800) return "ayer";
  return new Date(ts * 1000).toLocaleDateString("es-UY", { day: "numeric", month: "short" });
}
async function copiar(texto) {
  try { await navigator.clipboard.writeText(texto); aviso("Copiado.", "ok"); } catch { aviso("No pude copiar. Seleccioná el texto y usá Ctrl+C.", "alerta"); }
}
function descargar(nombre, contenido, tipo = "text/plain") {
  const url = URL.createObjectURL(contenido instanceof Blob ? contenido : new Blob([contenido], { type: tipo }));
  el("a", { href: url, download: nombre }).click();
  setTimeout(() => URL.revokeObjectURL(url), 20000);
}
function crecer(t, max = 220) { t.style.height = "auto"; t.style.height = `${Math.min(t.scrollHeight, max)}px`; }
const vacio = (ico, titulo, texto, ...botones) => el("div", { className: "vacio" }, icono(ico, 30), el("h3", { textContent: titulo }), el("p", { textContent: texto }), botones.length ? el("div", { className: "fila centro" }, botones) : null);

// ------------------------------------------------------------------ colores de código (dos tonos y gris: nada de arcoíris)
const PALABRAS = /^(?:abstract|and|as|assert|async|await|break|case|catch|class|const|continue|def|default|del|delete|do|elif|else|except|export|extends|False|false|finally|for|from|function|global|if|implements|import|in|instanceof|interface|is|lambda|let|new|None|nonlocal|not|null|of|or|pass|print|private|public|raise|return|self|static|super|switch|this|throw|True|true|try|type|typeof|undefined|var|void|while|with|yield|SELECT|FROM|WHERE|INSERT|UPDATE|fn|mut|struct|enum|match|use|package|func|echo)$/;
function pintarCodigo(destino, codigo, lengua = "") {
  destino.replaceChildren();
  const l = lengua.toLowerCase();
  const almohadilla = /^(py|python|sh|bash|powershell|ps1|yaml|yml|toml|rb|ruby|txt|ini|r)$/.test(l);
  const marcado = /^(html|htm|xml|svg|vue)$/.test(l);
  const re = new RegExp([
    marcado ? "(<!--[\\s\\S]*?-->|\\/\\*[\\s\\S]*?\\*\\/)" : almohadilla ? "(#[^\\n]*|\"\"\"[\\s\\S]*?\"\"\")" : "(\\/\\*[\\s\\S]*?\\*\\/|(?<!:)\\/\\/[^\\n]*)",
    "(\"(?:\\\\.|[^\"\\\\\\n])*\"|'(?:\\\\.|[^'\\\\\\n])*'|`(?:\\\\.|[^`\\\\])*`)",
    "(<\\/?[A-Za-z][\\w-]*|\\/?>)", "(\\b\\d+(?:\\.\\d+)?\\b|#[0-9a-fA-F]{3,8}\\b)", "([A-Za-z_]\\w*)"].join("|"), "g");
  let i = 0;
  const suelto = document.createDocumentFragment();
  for (const m of codigo.matchAll(re)) {
    const clase = m[1] ? "c-com" : m[2] ? "c-tex" : m[3] ? (marcado || /^(jsx|tsx)$/.test(l) ? "c-pal" : "") : m[4] ? "c-num" : PALABRAS.test(m[5] || "") ? "c-pal" : "";
    if (!clase) continue;
    if (m.index > i) suelto.append(codigo.slice(i, m.index));
    suelto.append(el("span", { className: clase, textContent: m[0] }));
    i = m.index + m[0].length;
  }
  suelto.append(codigo.slice(i));
  destino.append(suelto);
}

// ------------------------------------------------------------------ Markdown → elementos (nunca HTML crudo)
const EN_LINEA = /(`+)([\s\S]+?)\1|\*\*(.+?)\*\*|__(.+?)__|~~(.+?)~~|(?<![\w*])\*([^\s*](?:.*?[^\s*])?)\*(?![\w*])|(?<![\w])_([^\s_](?:.*?[^\s_])?)_(?![\w])|\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)|(https?:\/\/[^\s<>"')\]]*[^\s<>"')\].,;:!?])/;
function enLinea(texto) {
  const f = document.createDocumentFragment();
  const comun = (t) => t.split(/<br\s*\/?>/i).forEach((p, k) => { if (k) f.append(el("br")); f.append(p); });   // la IA a veces escribe <br>
  const re = new RegExp(EN_LINEA.source + "|" + Mate.RE, "g");
  let i = 0;
  for (const m of texto.matchAll(re)) {
    if (m.index > i) comun(texto.slice(i, m.index));
    const cuenta = m[11] || m[12] || m[13] || m[14];
    if (cuenta) f.append(m[14] && !Mate.cuenta(cuenta) ? m[0] : Mate.nodo(cuenta, !!(m[12] || m[13])));
    else if (m[1]) f.append(el("code", { textContent: m[2] }));
    else if (m[3] || m[4]) f.append(el("strong", {}, enLinea(m[3] || m[4])));
    else if (m[5]) f.append(el("s", {}, enLinea(m[5])));
    else if (m[6] || m[7]) f.append(el("em", {}, enLinea(m[6] || m[7])));
    else f.append(el("a", { href: m[9] || m[10], target: "_blank", rel: "noopener noreferrer", textContent: m[8] || m[10], title: m[9] || m[10] }));
    i = m.index + m[0].length;
  }
  comun(texto.slice(i));
  return f;
}
// opciones: alVer(codigo, lengua) abre una página; fichas: las páginas se muestran como miniatura; vivo: el texto todavía está llegando
function markdown(texto, op = {}) {
  const raiz = el("div", { className: "md" });
  const L = Mate.juntar(texto.replace(/\r/g, "")).split("\n");
  let i = 0;
  const esBloque = (x) => /^\s*(```|~~~|\\\[|\$\$|#{1,6}\s|>|[-*+]\s|\d+[.)]\s|\|.*\|)|^\s*(---+|\*\*\*+)\s*$/.test(x);
  const lista = (sangria) => {
    const ordenada = /^\s*\d+[.)]\s/.test(L[i]);
    const c = el(ordenada ? "ol" : "ul");
    if (ordenada) c.start = parseInt(L[i].trim(), 10) || 1;
    while (i < L.length) {
      const m = L[i].match(/^(\s*)([-*+]|\d+[.)])\s+(.*)$/);
      if (!m) {
        if (!L[i].trim() && /^(\s*)([-*+]|\d+[.)])\s/.test(L[i + 1] || "")) { i++; continue; }
        if (L[i].trim() && /^\s{2,}/.test(L[i]) && c.lastChild) { c.lastChild.append(" ", enLinea(L[i++].trim())); continue; }
        break;
      }
      const s = m[1].length;
      if (s < sangria) break;
      if (s > sangria + 1 && c.lastChild) { c.lastChild.append(lista(s)); continue; }
      if (/^\d/.test(m[2]) !== ordenada) break;
      i++;
      const t = m[3].match(/^\[([ xX])\]\s+(.*)$/);
      c.append(t ? el("li", { className: "hecho" }, el("input", { type: "checkbox", checked: t[1] !== " ", disabled: true }), " ", enLinea(t[2])) : el("li", {}, enLinea(m[3])));
    }
    return c;
  };
  // una fórmula sola, que puede ocupar varios renglones
  const formula = (m) => {
    const fin = m[1] === "$$" ? "$$" : "\\]", junto = [m[2]];
    let j = i;
    while (!junto.at(-1).includes(fin) && j + 1 < L.length && j - i < 40) junto.push(L[++j]);
    const [dentro, ...sigue] = junto.join("\n").split(fin);
    if (!sigue.length && !op.vivo) return null;
    i = j + 1;
    const n = el("div", { className: "formula" }, sigue.length ? Mate.nodo(dentro, true) : "…");
    if (sigue.join(fin).trim()) n.append(enLinea(sigue.join(fin)));
    return n;
  };
  while (i < L.length) {
    const x = L[i];
    let m, n;
    if (!x.trim()) { i++; continue; }
    if ((m = x.match(/^\s*(```+|~~~+)\s*([\w+#.-]*)/))) {
      const cuerpo = [];
      i++;
      while (i < L.length && !L[i].trim().startsWith(m[1])) cuerpo.push(L[i++]);
      const cerrado = i < L.length;
      i++;
      raiz.append(bloque(cuerpo.join("\n"), m[2], cerrado, op));
    } else if ((m = x.match(/^\s*(\\\[|\$\$)(.*)$/)) && (n = formula(m))) {
      raiz.append(n);
    } else if ((m = x.match(/^\s*(#{1,6})\s+(.*?)#*$/))) {
      raiz.append(el("h" + Math.min(6, m[1].length + 1), {}, enLinea(m[2]))); i++;
    } else if (/^\s*(---+|\*\*\*+|___+)\s*$/.test(x)) { raiz.append(el("hr")); i++; }
    else if (/^\s*>/.test(x)) {
      const q = [];
      while (i < L.length && /^\s*>/.test(L[i])) q.push(L[i++].replace(/^\s*>\s?/, ""));
      const b = el("blockquote"); b.append(...markdown(q.join("\n"), op).childNodes); raiz.append(b);
    } else if (/^\s*([-*+]|\d+[.)])\s/.test(x)) raiz.append(lista(x.match(/^\s*/)[0].length));
    else if (/^\s*\|.*\|/.test(x) && /^\s*\|?[\s:|-]+\|[\s:|-]*$/.test(L[i + 1] || "")) {
      const celdas = (r) => r.trim().replace(/^\||\|$/g, "").replace(new RegExp(Mate.RE, "g"), (f) => f.replace(/\|/g, "\u0001")).split(/(?<!\\)\|/).map((c) => c.trim().replace(/\\\|/g, "|").replace(/\u0001/g, "|"));
      const t = el("table", {}, el("thead", {}, el("tr", {}, celdas(x).map((c) => el("th", {}, enLinea(c))))));
      const b = el("tbody");
      i += 2;
      while (i < L.length && /\|/.test(L[i]) && L[i].trim()) b.append(el("tr", {}, celdas(L[i++]).map((c) => el("td", {}, enLinea(c)))));
      t.append(b); raiz.append(el("div", { className: "tabla" }, t), op.vivo ? "" : el("div", { className: "tabla-pie" }, boton("Bajar para Excel", () => bajarExcel(t), { ico: "bajar", clase: "btn chico" })));
    } else {
      const p = [x]; i++;
      while (i < L.length && L[i].trim() && !esBloque(L[i])) p.push(L[i++]);
      const n = el("p");
      p.forEach((r, k) => { if (k) n.append(el("br")); n.append(enLinea(r)); });
      raiz.append(n);
    }
  }
  return raiz;
}
function bloque(codigo, lengua, cerrado, op) {
  const l = lengua.toLowerCase();
  if (l === "visual" || ((!l || l === "json") && Visual.es(codigo))) return cerrado ? Visual.pintar(codigo) || bloqueCodigo(codigo, "json", true) : op.vivo ? Visual.haciendo() : bloqueCodigo(codigo, "json", true);
  if (l === "cambios" && op.vivo) return el("div", { className: "ficha-haciendo", role: "status" }, icono("lapiz", 18), el("div", {}, el("b", { textContent: "Cambiando la página" }), el("small", { textContent: "Solo toco lo que pediste…" })), el("i", {}));
  if (op.fichas && (l === "html" || l === "svg") && esPagina(codigo)) return op.vivo && !cerrado ? fichaHaciendo(codigo, l) : fichaPagina(codigo, l, { alVer: op.alVer, corre: op.corre });
  return bloqueCodigo(codigo, lengua, cerrado, op.alVer);
}
function bloqueCodigo(codigo, lengua, cerrado, alVer) {
  const c = el("code");
  pintarCodigo(c, codigo, lengua);
  const vista = cerrado && alVer && (/^(html|htm|svg)$/i.test(lengua) || (!lengua && /^\s*<(!doctype html|html|svg)/i.test(codigo)));
  const corre = cerrado && typeof Correr === "object" && Correr.sabe(lengua);
  const nodo = el("figure", { className: "codigo" },
    el("figcaption", {}, el("span", { textContent: lengua || "texto" }), el("span", { className: "espacio" }),
      vista ? boton("Ver", () => alVer(codigo, lengua), { ico: "ojo", clase: "btn chico" }) : null,
      corre ? boton("Correr", () => { $(".consola", nodo)?.remove(); nodo.append(Correr.consola(codigo)); }, { ico: "terminal", clase: "btn chico" }) : null,
      boton("Copiar", () => copiar(codigo), { ico: "copiar", clase: "btn chico" })),
    el("pre", {}, c));
  return nodo;
}

// ------------------------------------------------------------------ diferencias entre dos textos, renglón por renglón
function diferencias(antes, despues) {
  const a = antes ? antes.replace(/\n$/, "").split("\n") : [], b = despues ? despues.replace(/\n$/, "").split("\n") : [];
  let ini = 0, finA = a.length, finB = b.length;
  while (ini < finA && ini < finB && a[ini] === b[ini]) ini++;
  while (finA > ini && finB > ini && a[finA - 1] === b[finB - 1]) { finA--; finB--; }
  const A = a.slice(ini, finA), B = b.slice(ini, finB), medio = [];
  if (A.length * B.length > 4e6) { A.forEach((t) => medio.push(["-", t])); B.forEach((t) => medio.push(["+", t])); }
  else {
    const n = A.length, m = B.length, T = Array.from({ length: n + 1 }, () => new Uint16Array(m + 1));
    for (let i = n - 1; i >= 0; i--) for (let j = m - 1; j >= 0; j--) T[i][j] = A[i] === B[j] ? T[i + 1][j + 1] + 1 : Math.max(T[i + 1][j], T[i][j + 1]);
    let i = 0, j = 0;
    while (i < n || j < m) {
      if (i < n && j < m && A[i] === B[j]) { medio.push([" ", A[i]]); i++; j++; }
      else if (i < n && (j >= m || T[i + 1][j] >= T[i][j + 1])) medio.push(["-", A[i++]]);
      else medio.push(["+", B[j++]]);
    }
  }
  return [...a.slice(0, ini).map((t) => [" ", t]), ...medio, ...a.slice(finA).map((t) => [" ", t])];
}
function verDiferencias(antes, despues) {
  const d = diferencias(antes, despues), caja = el("div", { className: "dif" });
  const cerca = d.map((_, i) => d.slice(Math.max(0, i - 3), i + 4).some(([s]) => s !== " "));
  let na = 0, nb = 0, salto = false;
  d.forEach(([s, t], i) => {
    if (s !== "+") na++;
    if (s !== "-") nb++;
    if (!cerca[i]) { salto = true; return; }
    if (salto) { caja.append(el("div", { className: "dif-salto", textContent: "⋯" })); salto = false; }
    caja.append(el("div", { className: s === "+" ? "mas" : s === "-" ? "menos" : "" }, el("i", { textContent: s === "-" ? na : nb }), el("b", { textContent: s }), el("span", { textContent: t || " " })));
  });
  return { caja, mas: d.filter(([s]) => s === "+").length, menos: d.filter(([s]) => s === "-").length };
}

// Página de prueba aislada: no puede tocar la ventana ni la API de Timai.
const marco = (props) => {
  const f = el("iframe", { className: "marco", title: "Vista previa" });
  f.setAttribute("sandbox", "allow-scripts allow-modals allow-forms allow-pointer-lock");
  return Object.assign(f, props);
};
