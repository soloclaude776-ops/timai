"use strict";
// Acomodar una página a mano: se toca una parte y se mueve, se repite, se saca o se le cambia el enlace. Todo sobre el código, sin gastar IA: el resto queda igual, letra por letra.

const SIN_CIERRE = new Set("area base br col embed hr img input link meta param source track wbr".split(" "));
const DE_UNA_PIEZA = new Set("svg picture select video audio object canvas iframe math textarea".split(" "));   // adentro no se elige nada
const VA_ADENTRO = new Set("b i em strong small span mark u s br wbr code sup sub time abbr label option optgroup thead tbody tfoot tr td th source".split(" "));   // si se toca una de estas, vale la que la contiene
const CORTA_PARRAFO = new Set("address article aside blockquote details div dl fieldset figcaption figure footer form h1 h2 h3 h4 h5 h6 header hr main menu nav ol p pre section table ul".split(" "));
const SE_CIERRAN = { li: ["li", "ul ol menu"], dt: ["dt dd", "dl"], dd: ["dt dd", "dl"], option: ["option", "select"], tr: ["tr td th", "table thead tbody tfoot"], td: ["td th", "tr table"], th: ["td th", "tr table"], tbody: ["thead tbody tfoot tr td th", "table"], tfoot: ["thead tbody tfoot tr td th", "table"] };

/** Las partes de una página, con el lugar exacto de cada una en el código: [{tag, desde, abre, hasta, padre, cerrada, mal}]. Se comparan con lo que entiende el navegador: la que no coincide queda marcada y no se toca. */
function partesDePagina(codigo) {
  const P = [], pila = [], TODO = /<!--[\s\S]*?-->|<(script|style|title|noscript|template|textarea)\b(?:"[^"]*"|'[^']*'|[^'">])*>[\s\S]*?<\/\1\s*>|<(\/?)([a-zA-Z][\w-]*)(?:"[^"]*"|'[^']*'|[^'">])*>/gi;
  const cerrar = (hasta, donde) => { while (pila.length > hasta) { const p = P[pila.pop()]; p.hasta = donde; } };
  const cuerpo = /<body\b(?:"[^"]*"|'[^']*'|[^'">])*>/i.exec(codigo), cabeza = /<\/head\s*>/i.exec(codigo);
  TODO.lastIndex = cuerpo ? cuerpo.index + cuerpo[0].length : cabeza ? cabeza.index + cabeza[0].length : 0;
  let m, dentro = null;
  while ((m = TODO.exec(codigo))) {
    const fin = m.index + m[0].length, tag = (m[1] || m[3] || "").toLowerCase();
    if (!tag || (m[1] && tag !== "textarea")) continue;
    if (dentro) {   // de una pieza: se busca su cierre y nada más
      if (tag === dentro.tag) dentro.hondo += m[2] ? -1 : /\/>$/.test(m[0]) ? 0 : 1;
      if (!dentro.hondo) { const p = P[pila.pop()]; p.hasta = fin; p.cerrada = true; dentro = null; }
      continue;
    }
    if (/^(html|head|body)$/.test(tag)) { if (m[2] && tag !== "head") cerrar(0, m.index); continue; }
    if (m[2]) {
      const i = pila.findLastIndex((n) => P[n].tag === tag);
      if (i >= 0) { cerrar(i + 1, m.index); const p = P[pila.pop()]; p.hasta = fin; p.cerrada = true; }
      continue;
    }
    if (CORTA_PARRAFO.has(tag) && pila.length && P[pila.at(-1)].tag === "p") cerrar(pila.length - 1, m.index);
    if (SE_CIERRAN[tag]) {
      const [estos, tope] = SE_CIERRAN[tag].map((x) => x.split(" "));
      let hasta = -1;
      for (let i = pila.length - 1; i >= 0 && !tope.includes(P[pila[i]].tag); i--) if (estos.includes(P[pila[i]].tag)) hasta = i;
      if (hasta >= 0) cerrar(hasta, m.index);
    }
    if (/^(link|meta|base)$/.test(tag)) continue;
    const p = { tag, desde: m.index, abre: m[1] ? codigo.indexOf(">", m.index) + 1 : fin, hasta: fin, padre: pila.length ? pila.at(-1) : -1, cerrada: true, mal: false };
    P.push(p);
    if (m[1] || SIN_CIERRE.has(tag)) continue;
    const solo = /\/>$/.test(m[0]);
    if (DE_UNA_PIEZA.has(tag)) { if (solo && /^(svg|math)$/.test(tag)) continue; dentro = { tag, hondo: 1 }; }
    p.cerrada = false; pila.push(P.length - 1);
  }
  cerrar(0, codigo.length);
  const d = new DOMParser().parseFromString(`<!doctype html>${marcarPartes(codigo, P)}`, "text/html"), orden = [...d.querySelectorAll("[data-tp]")].map((x) => +x.dataset.tp);
  P.forEach((p, n) => {
    const x = d.querySelectorAll(`[data-tp="${n}"]`), arriba = x[0]?.parentElement?.closest("[data-tp]");
    p.mal = x.length !== 1 || x[0].localName !== p.tag || (arriba ? +arriba.dataset.tp : -1) !== p.padre || orden[n] !== n;
  });
  return P;
}
/** La misma página con un número en cada parte: así se sabe cuál se tocó. Es solo para la vista; nunca se guarda. */
function marcarPartes(codigo, P) {
  let c = "", i = 0;
  P.forEach((p, n) => { const en = p.desde + 1 + p.tag.length; c += `${codigo.slice(i, en)} data-tp="${n}"`; i = en; });
  return c + codigo.slice(i);
}
/** Muchas páginas dejan renglones y párrafos sin cerrar, y al sacar lo que sigue se tragan otra cosa: antes de tocar nada se cierran donde ya terminaban. */
function conCierres(codigo) {
  let c = codigo;
  partesDePagina(codigo).map((p, n) => ({ ...p, n })).filter((p) => !p.cerrada && !p.mal).sort((a, b) => b.hasta - a.hasta || a.n - b.n).forEach((p) => { c = `${c.slice(0, p.hasta)}</${p.tag}>${c.slice(p.hasta)}`; });
  return c;
}
const hermanasDe = (P, n) => P.map((_, i) => i).filter((i) => P[i].padre === P[n].padre && !P[i].mal && P[i].tag !== "br");
const vecinaDe = (P, n, paso) => { const h = hermanasDe(P, n), i = h.indexOf(n), v = h[i + paso]; return i < 0 || v === undefined ? -1 : v; };
const entera = (codigo, p) => codigo.slice(p.desde, p.hasta) + (p.cerrada ? "" : `</${p.tag}>`);
// Cada una devuelve [código nuevo, dónde quedó la parte], o null si no se puede.
function moverParte(codigo, P, n, paso) {
  const v = vecinaDe(P, n, paso);
  if (v < 0) return null;
  const [a, b] = paso < 0 ? [P[v], P[n]] : [P[n], P[v]], A = entera(codigo, a), B = entera(codigo, b), medio = codigo.slice(a.hasta, b.desde);
  return [codigo.slice(0, a.desde) + B + medio + A + codigo.slice(b.hasta), paso < 0 ? a.desde : a.desde + B.length + medio.length];
}
function repetirParte(codigo, P, n) {
  const p = P[n];
  if (p.mal) return null;
  const aire = /\s*$/.exec(codigo.slice(0, p.desde))[0];
  // Dos cosas con el mismo id confunden a la página: la copia va sin él, salvo que los colores dependan de ese nombre.
  const copia = entera(codigo, p).replace(/<[a-zA-Z](?:"[^"]*"|'[^']*'|[^'">])*>/g, (t) => t.replace(/\sid\s*=\s*(?:"([^"]*)"|'([^']*)')/i, (x, a, b) => (codigo.includes(`#${a ?? b}`) && new RegExp(`#${(a ?? b).replace(/[^\w-]/g, "\\$&")}(?![\\w-])[^"'\`;{}]*\\{`).test(codigo) ? x : "")));
  const antes = codigo.slice(0, p.desde) + entera(codigo, p) + aire;
  return [antes + copia + codigo.slice(p.hasta), antes.length];
}
function sacarParte(codigo, P, n) { return P[n].mal ? null : [codigo.slice(0, P[n].desde).replace(/[ \t]+$/, "") + codigo.slice(P[n].hasta), -1]; }

/** Lo que escribió la persona → una dirección que anda, o "" si no se entiende. */
function direccionDe(tipo, texto) {
  const t = texto.trim(), n = t.replace(/\D/g, "");
  if (tipo === "correo") return /^[^\s@<>"']+@[^\s@<>"']+\.[^\s@<>"'.]+$/.test(t) ? `mailto:${t}` : "";
  if (tipo === "telefono") return n.length >= 6 && n.length <= 15 && !/[a-z]/i.test(t) ? `tel:${/^\s*\+/.test(t) ? "+" : ""}${n}` : "";
  if (tipo === "whatsapp") {
    const yaEs = /(?:wa\.me\/|phone=)\+?(\d{8,15})/.exec(t);
    if (yaEs) return `https://wa.me/${yaEs[1]}`;
    const l = /^09\d{7}$/.test(n) ? `598${n.slice(1)}` : n.replace(/^00/, "");
    return l.length >= 10 && l.length <= 15 && !/^0/.test(l) && !/[a-z]/i.test(t) ? `https://wa.me/${l}` : "";
  }
  if (/^@[\w.]{2,30}$/.test(t)) return `https://www.instagram.com/${t.slice(1)}/`;
  if (!t || /\s/.test(t)) return "";
  try {
    const u = new URL(/^[a-z][a-z\d+.-]*:(?!\d)/i.test(t) ? t : `https://${t}`);
    return /^https?:$/.test(u.protocol) && /\.[a-z\d-]{2,}$/i.test(u.hostname) ? u.href : "";
  } catch { return ""; }
}
const sinAtributos = (abre, cuales) => abre.replace(new RegExp(`("[^"]*"|'[^']*')|\\s(?:${cuales})\\s*=\\s*(?:"[^"]*"|'[^']*'|[^\\s>]+)`, "gi"), (x, texto) => texto || "");
const atributoDe = (abre, cual) => { const d = new DOMParser().parseFromString(abre, "text/html").body.firstElementChild; return d?.getAttribute(cual) || ""; };
function enlazarParte(codigo, P, n, url) {
  const p = P[n];
  if (p.mal || !/^(a|button)$/.test(p.tag) || !url) return null;
  const e = url.replace(/['\\]/g, (c) => `%${c.charCodeAt(0).toString(16)}`).replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;").replace(/>/g, "&gt;"), afuera = /^https?:/.test(url);
  let abre = codigo.slice(p.desde, p.abre);
  if (p.tag === "a") {
    if (/preventDefault|return\s+false/.test(atributoDe(abre, "onclick"))) abre = sinAtributos(abre, "onclick");
    abre = `<a href="${e}"${afuera ? ' target="_blank" rel="noopener"' : ""}${sinAtributos(abre, "href|target|rel").slice(2)}`;
  } else abre = `<button onclick="${afuera ? `window.open('${e}','_blank')` : `location.href='${e}'`}"${sinAtributos(abre, "onclick").slice(7)}`;
  return [codigo.slice(0, p.desde) + abre + codigo.slice(p.abre), p.desde];
}
const destinoDe = (abre) => atributoDe(abre, "href") || /(?:open\(|href\s*=\s*)'([^']+)'/.exec(atributoDe(abre, "onclick"))?.[1] || "";

const NOMBRES_PARTE = { section: "Sección", article: "Tarjeta", header: "Encabezado", footer: "Pie de página", nav: "Menú", main: "Contenido", aside: "Costado", img: "Foto", picture: "Foto", svg: "Dibujo", a: "Enlace", button: "Botón", p: "Texto", li: "Renglón", ul: "Lista", ol: "Lista", form: "Formulario", table: "Tabla", figure: "Foto", video: "Video", hr: "Línea" };
const nombreParte = (tag, texto) => { const t = NOMBRES_PARTE[tag] || (/^h\d$/.test(tag) ? "Título" : "Parte"); return texto ? `${t}: ${texto}` : t; };

Object.assign(PanelVista.prototype, {
  mover() {
    if (!$("iframe", this.marco) || !this.listo) return;
    this.senalar(false); this.turno++; this.nota.hidden = true; this.error.hidden = true;
    const tira = el("div", { className: "panel-looks panel-escribir panel-mover", role: "status" });
    const m = (this.moviendo = { codigo: this.codigo, antes: [], P: [], sel: -1, chica: -1, tira, info: null, vuelta: 0, falla: null });
    m.oir = (ev) => this.oirMover(ev); addEventListener("message", m.oir);
    $$("header button:not(:last-child), .panel-barra button", this.nodo).forEach((b) => { b.disabled = true; });
    this.cuerpo.before(tira); this.pintarMover();
    return this.ponerMovida(conCierres(this.codigo), -1);
  },
  dejarDeMover() {
    const m = this.moviendo;
    if (!m) return;
    this.moviendo = null; removeEventListener("message", m.oir); m.tira.remove(); m.nuevo?.remove();
    $$("header button, .panel-barra button", this.nodo).forEach((b) => { b.disabled = false; }); this.pintarCabecera();
  },
  // Pone la página con el cambio. La de antes queda a la vista hasta que la nueva está lista en el mismo lugar: así no parpadea.
  async ponerMovida(codigo, desde, antes) {
    const m = this.moviendo, vuelta = ++m.vuelta, P = partesDePagina(codigo), lista = await vestida(marcarPartes(codigo, P)), viva = () => this.moviendo === m && m.vuelta === vuelta;
    if (!viva()) return;
    const viejo = $("iframe", this.marco), f = marco({ srcdoc: paraVer(lista, "html") });
    m.nuevo?.remove(); m.nuevo = f; m.fallo = "";
    Object.assign(f.style, { position: "absolute", inset: "0", visibility: "hidden" });
    const cargada = new Promise((ok) => { f.onload = ok; setTimeout(ok, 6000); });
    this.marco.style.position = "relative"; this.marco.append(f);
    await cargada; await new Promise((ok) => setTimeout(ok, 30));
    if (!viva()) return f.remove();
    m.falla ??= !!m.fallo;   // si ya fallaba antes de tocarla, no es culpa del cambio
    if (m.fallo && !m.falla && antes) {
      f.remove(); m.nuevo = null; m.antes.pop();
      aviso("Esa parte la usa la página para funcionar: si la cambio, deja de andar. La dejé como estaba.", "alerta");
      return this.pintarMover();
    }
    Object.assign(m, { codigo, P, nuevo: null, info: null, chica: -1, sel: desde < 0 ? -1 : P.findIndex((p) => p.desde === desde) });
    viejo.remove(); f.style.cssText = ""; this.acomodar(); f.focus();   // así las flechas y Suprimir siguen andando
    if (!f.contentWindow) return;   // cambió de sección justo ahora
    f.contentWindow.postMessage({ timai: "mover", n: m.sel, y: m.y || 0 }, "*"); this.pintarMover();
  },
  oirMover(ev) {
    const m = this.moviendo, x = ev.data, f = $("iframe", this.marco);
    if (!m || !x) return;
    if (m.nuevo && ev.source === m.nuevo.contentWindow) { if (x.timai === "error") m.fallo ||= String(x.texto); return; }
    if (!f || ev.source !== f.contentWindow) return;
    if (x.timai === "lugar") m.y = Number(x.y) || 0;
    else if (x.timai === "tocada") this.elegirParte(Number(x.n));
    else if (x.timai === "parte" && Number(x.n) === m.sel) { m.info = { texto: String(x.texto || "").slice(0, 40), fila: !!x.fila }; this.pintarMover(); }
    else if (x.timai === "teclamover") {
      const t = String(x.tecla);
      if (t === "Escape") { if (m.sel >= 0) this.elegirParte(-1); else if (!m.antes.length) this.cargar(); }
      else if (t === "Deshacer") this.deshacerMover();
      else if (m.sel >= 0 && /^Arrow(Up|Left)$/.test(t)) this.cambiarParte(moverParte, -1);
      else if (m.sel >= 0 && /^Arrow(Down|Right)$/.test(t)) this.cambiarParte(moverParte, 1);
      else if (m.sel >= 0 && t === "Delete") this.cambiarParte(sacarParte);
    }
  },
  elegirParte(n, justa) {
    const m = this.moviendo, P = m.P;
    if (!(n >= 0 && n < P.length)) n = -1;
    if (n >= 0 && !justa) {
      while (P[n].padre >= 0 && (VA_ADENTRO.has(P[n].tag) || P[n].mal)) n = P[n].padre;
      if (n === m.chica) n = P[m.sel].padre >= 0 ? P[m.sel].padre : n;   // tocar de nuevo el mismo lugar agarra lo que lo contiene
      else m.chica = n;
    }
    if (n >= 0 && P[n].mal) { n = -1; aviso("Esa parte está armada de una forma que no puedo mover. Señalala y pedíselo a Timai.", "alerta"); }
    if (n < 0) m.chica = -1;
    m.sel = n; m.info = null; this.pintarMover();
    const f = $("iframe", this.marco); f?.focus(); f?.contentWindow?.postMessage({ timai: "parte", n }, "*");
  },
  cambiarParte(hacer, ...datos) {
    const m = this.moviendo;
    if (!m || m.nuevo || m.ocupada || m.sel < 0) return;
    const r = hacer(m.codigo, m.P, m.sel, ...datos);
    if (!r || r[0] === m.codigo) return;
    m.antes.push([m.codigo, m.P[m.sel].desde]); m.ocupada = true;
    return intentar(() => this.ponerMovida(r[0], r[1], true)).finally(() => { m.ocupada = false; if (this.moviendo === m) this.pintarMover(); });
  },
  deshacerMover() {
    const m = this.moviendo;
    if (!m.antes.length || m.ocupada) return;
    const [codigo, desde] = m.antes.pop(); m.ocupada = true;
    return intentar(() => this.ponerMovida(codigo, desde)).finally(() => { m.ocupada = false; if (this.moviendo === m) this.pintarMover(); });
  },
  async enlazar() {
    const m = this.moviendo, p = m.P[m.sel], ahora = destinoDe(m.codigo.slice(p.desde, p.abre));
    const tipo = /wa\.me|whatsapp/i.test(ahora) || !ahora || /^#/.test(ahora) ? "whatsapp" : /^tel:/i.test(ahora) ? "telefono" : /^mailto:/i.test(ahora) ? "correo" : "web";
    const r = await dialogo({ titulo: "¿A dónde lleva?", aceptar: "Ponerlo", campos: [
      { id: "tipo", etiqueta: "Al tocarlo", tipo: "elegir", valor: tipo, opciones: [["whatsapp", "Escribir por WhatsApp"], ["web", "Abrir una página o red social"], ["telefono", "Llamar por teléfono"], ["correo", "Mandar un correo"]] },
      { id: "donde", etiqueta: "Número o dirección", valor: ahora.replace(/^(tel:|mailto:|https:\/\/wa\.me\/|#.*)/i, ""), ejemplo: "099 123 456, @minegocio o miweb.com" }] });
    if (!r || this.moviendo !== m) return;
    const url = direccionDe(r.tipo, r.donde);
    if (!url) return aviso({ whatsapp: "Ese número no me cierra. Escribilo con el código del país, por ejemplo +598 99 123 456.", telefono: "Ese número no me cierra. Fijate que esté completo.", correo: "Ese correo no me cierra. Fijate que esté completo.", web: "Esa dirección no me cierra. Tiene que ser como miweb.com o @minegocio." }[r.tipo], "alerta");
    return this.cambiarParte(enlazarParte, url);
  },
  pintarMover() {
    const m = this.moviendo, hay = m.antes.length, p = m.P[m.sel], fila = m.info?.fila;
    const b = (ico, texto, hacer, si = true) => el("button", { type: "button", className: "btn chico", disabled: !si, title: texto, onclick: hacer }, icono(ico, 16), el("span", { textContent: texto }));
    const partes = p ? [
      b(fila ? "volver" : "arriba", fila ? "Izquierda" : "Subir", () => this.cambiarParte(moverParte, -1), vecinaDe(m.P, m.sel, -1) >= 0),
      b(fila ? "adelante" : "abajo", fila ? "Derecha" : "Bajar", () => this.cambiarParte(moverParte, 1), vecinaDe(m.P, m.sel, 1) >= 0),
      b("copiar", "Repetir", () => this.cambiarParte(repetirParte)), b("tacho", "Sacar", () => this.cambiarParte(sacarParte)),
      /^(a|button)$/.test(p.tag) ? b("enlace", "Enlace", () => this.enlazar()) : null,
      p.padre >= 0 && !m.P[p.padre].mal ? b("agrandar", "Más grande", () => this.elegirParte(p.padre, true)) : null,
    ].filter(Boolean) : [];
    m.tira.replaceChildren(icono("capas", 17), el("span", { textContent: p ? nombreParte(p.tag, m.info?.texto) : hay ? (hay === 1 ? "Hiciste un cambio. Tocá otra parte o guardá." : `Hiciste ${hay} cambios. Tocá otra parte o guardá.`) : "Tocá la parte que quieras mover, repetir o sacar." }),
      ...(partes.length ? [el("div", { className: "mover-que" }, partes)] : []),
      el("div", { className: "mover-fin" }, hay ? b("deshacer", "Deshacer", () => this.deshacerMover()) : null, boton("Cancelar", () => this.cargar(), { clase: "btn chico" }),
        hay ? boton("Guardar", () => this.guardarMovida(m.codigo, this.codigo, hay), { clase: "btn chico primario" }) : null));
  },
  guardarMovida(nuevo, viejo, cuantos) {
    if (nuevo === viejo) return this.abierto && this.cargar();
    return intentar(() => this.o.alCambiar(nuevo, cuantos === 1 ? "Acomodé una parte de la página a mano." : `Acomodé la página a mano: ${cuantos} cambios.`));
  },
  // Imprimir o guardar en PDF. Imprime la página misma, desde adentro de su marco aislado.
  async imprimir() {
    if (this.modo !== "vista") { this.modo = "vista"; await this.cargar(); }
    for (let i = 0; i < 40 && !this.listo; i++) await new Promise((ok) => setTimeout(ok, 100));
    if (!this.listo) return aviso("La página todavía no cargó. Probá de nuevo.", "alerta");
    const f = $("iframe", this.marco); if (!f?.contentWindow) return; f.contentWindow.focus(); f.contentWindow.postMessage({ timai: "imprimir" }, "*");
  },
});
