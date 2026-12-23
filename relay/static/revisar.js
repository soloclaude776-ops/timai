"use strict";
// Mejora las páginas que hace Timai sin gastar IA: las revisa en tamaño celular, arregla lo obvio, les cambia el look y completa los datos.
// Usa AISLAR (panel.js). Nada de esto manda pedidos: solo pedirArreglo() arma el texto, y lo envía la persona si toca el botón.

const GENERICO = /^(document|documento|mi (primera )?p[aá]gina( web)?|p[aá]gina( web)?|untitled|sin t[ií]tulo|t[ií]tulo|html|index|juego|app)$/i;
const RELLENO = /lorem ipsum|texto de (ejemplo|relleno|prueba)|(tu|el) (texto|t[ií]tulo|contenido|descripci[oó]n) (va )?aqu[ií]|nombre del (producto|negocio)|descripci[oó]n (breve )?del producto|(producto|servicio|caracter[ií]stica) [123]\b|insert[aá] (tu|un)|xxxx/i;

/** Corre DENTRO de la página aislada, antes que ella. Avisa con {timai:"control", fallas:[…], faltan:["[tu teléfono]"]}. */
function medirAdentro() {
  const oyen = new WeakSet(), errores = [], oir = EventTarget.prototype.addEventListener;
  EventTarget.prototype.addEventListener = function (tipo, ...r) {
    if (/^(click|submit|change|input|pointer(down|up)|mouse(down|up)|touch(start|end))$/.test(tipo)) oyen.add(this);
    return oir.call(this, tipo, ...r);
  };
  oir.call(window, "error", (e) => { if (e.message) errores.push(e.message); }, true);
  oir.call(window, "unhandledrejection", (e) => errores.push(String(e.reason)));
  let ANCHO = 390;
  const todos = (q) => [...document.querySelectorAll(q)];
  const seVe = (n) => { const r = n.getBoundingClientRect(), s = getComputedStyle(n); return r.width > 1 && r.height > 1 && s.visibility === "visible" && s.display !== "none"; };
  const texto = (n) => (n.innerText || n.getAttribute("aria-label") || n.textContent || "").replace(/\s+/g, " ").trim();
  const nombre = (n) => { const t = texto(n).slice(0, 32); return t ? `«${t}»` : `<${n.tagName.toLowerCase()}${n.id ? "#" + n.id : n.classList[0] ? "." + n.classList[0] : ""}>`; };
  const color = (c) => { const m = c.match(/^rgba?\(([\d.]+)[, ]+([\d.]+)[, ]+([\d.]+)(?:[,/ ]+([\d.]+%?))?\)$/); return m ? [+m[1], +m[2], +m[3], m[4] === undefined ? 1 : m[4].endsWith("%") ? parseFloat(m[4]) / 100 : +m[4]] : null; };
  const luz = (c) => { const [r, g, b] = c.map((v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
  const contraste = (a, b) => { const x = luz(a.slice(0, 3)), y = luz(b.slice(0, 3)); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
  const encima = (a, b) => a.slice(0, 3).map((v, i) => v * a[3] + b[i] * (1 - a[3]));
  const hex = (c) => "#" + c.slice(0, 3).map((v) => Math.round(v).toString(16).padStart(2, "0")).join("");

  /* El color que hay de verdad detrás de un texto, o null si es una foto, un degradé o un dibujo (ahí no se puede asegurar nada). */
  const fondoDe = (n, x, y) => {
    const capas = [];
    for (const e of document.elementsFromPoint(x, y)) {
      if (n.contains(e) && e !== n) continue;
      const s = getComputedStyle(e);
      if (/^(svg|canvas|img|video|path|circle|rect|g|use|ellipse|polygon|line)$/i.test(e.tagName) || s.backgroundImage !== "none" || s.mixBlendMode !== "normal" || +s.opacity < 0.95) return null;
      const c = color(s.backgroundColor);
      if (!c) return null;
      if (c[3] > 0) capas.push(c);
      if (c[3] >= 0.99) break;
    }
    return capas.reverse().reduce((abajo, c) => encima(c, abajo), [255, 255, 255]);
  };
  const medir = () => {
    ANCHO = innerWidth || 390;
    const f = [], bien = (g) => { try { g(); } catch (e) { /* un control que falla no molesta a los demás */ } };
    if (errores.length) f.push(`Da este error: ${errores[0].slice(0, 160)}`);
    const cuerpo = document.body ? document.body.innerText : "";
    if (cuerpo.trim().length < 3 && !todos("svg,canvas,img").some(seVe)) f.push("La página sale vacía.");
    bien(() => {
      const ancho = document.documentElement.scrollWidth;
      if (ancho <= ANCHO + 2) return;
      const corta = (n) => { for (let p = n.parentElement; p && p !== document.body; p = p.parentElement) if (getComputedStyle(p).overflowX !== "visible") return true; return false; };
      /* si la página recorta lo que sobra, un adorno afuera está bien; un texto o un botón, no */
      const recorta = [document.body, document.documentElement].some((n) => /hidden|clip/.test(getComputedStyle(n).overflowX));
      const fuera = todos(recorta ? "h1,h2,h3,p,li,label,button,a,input,select,textarea" : "body *").filter((n) => seVe(n) && n.getBoundingClientRect().right + scrollX > ANCHO + 2 && !corta(n));
      if (recorta && !fuera.length) return;
      const culpable = fuera.find((n) => !fuera.some((o) => o !== n && n.contains(o))) || fuera[0];
      f.push(`En un celular de ${ANCHO} px la página se va de costado (${ancho} px)${culpable ? `: se sale ${nombre(culpable)}` : ""}.`);
    });
    bien(() => {
      const manda = (n) => { for (let p = n; p; p = p.parentElement) if (oyen.has(p) || p.onclick || p.onpointerdown || p.onmousedown || p.ontouchstart || (p.tagName === "FORM" && p.onsubmit)) return true; return oyen.has(document) || oyen.has(window) || !!document.onclick; };
      const muertos = todos("button,[role=button],a").filter((n) => {
        if (!seVe(n) || n.disabled || n.closest("summary,label") || n.hasAttribute("popovertarget") || n.hasAttribute("commandfor")) return false;
        const h = n.getAttribute("href");
        if (n.tagName === "A" && h && h !== "#") return h[0] === "#" && !document.getElementById(decodeURIComponent(h.slice(1))) && !manda(n);
        return !manda(n);
      });
      if (muertos.length) f.push(`${muertos.length > 1 ? "Estos botones no hacen" : "Este botón no hace"} nada: ${muertos.slice(0, 3).map(nombre).join(", ")}.`);
    });
    bien(() => {
      const rotas = todos("img").filter((i) => i.complete && !i.naturalWidth);
      if (rotas.length) f.push(`No ${rotas.length > 1 ? "cargan " + rotas.length + " imágenes" : "carga una imagen"} (acá no hay internet): dibujala con SVG o CSS.`);
    });
    bien(() => {
      const malos = new Map(), nodos = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
      let n, vistos = 0, chico = "";
      while ((n = nodos.nextNode()) && vistos < 160) {
        const e = n.parentElement;
        if (n.data.trim().length < 2 || !e || e.closest("script,style,noscript,svg,option,[aria-hidden=true]") || !seVe(e)) continue;
        const s = getComputedStyle(e), tinta = color(s.color), tam = parseFloat(s.fontSize);
        let opaco = 1; for (let p = e; p; p = p.parentElement) opaco *= +getComputedStyle(p).opacity;
        if (!tinta || opaco < 0.95 || s.backgroundClip === "text" || tinta[3] < 0.05) continue;
        vistos++;
        if (tam < 12 && n.data.trim().length > 12 && !chico) chico = nombre(e);
        e.scrollIntoView({ block: "center", inline: "nearest", behavior: "instant" });
        const m = document.createRange(); m.selectNodeContents(n);
        const r = m.getClientRects()[0]; if (!r || r.width < 2) continue;
        const x = Math.min(Math.max(r.left + Math.min(r.width / 2, 20), 1), ANCHO - 1), y = r.top + r.height / 2;
        if (!document.elementsFromPoint(x, y).some((o) => o === e || e.contains(o))) continue;   /* tapado */
        const fondo = fondoDe(e, x, y); if (!fondo) continue;
        const v = contraste(encima(tinta, fondo), fondo), pide = tam >= 24 || (tam >= 18.6 && +s.fontWeight >= 700) ? 3 : 4.5;
        if (v < pide - 0.1) { const k = hex(tinta) + hex(fondo); if (!malos.has(k)) malos.set(k, `${nombre(e)} ${v < 3 ? "casi no se lee" : "se lee con esfuerzo"}: ${hex(tinta)} sobre ${hex(fondo)} da ${v.toFixed(1)} y hace falta ${pide}`); }
      }
      scrollTo(0, 0);
      if (malos.size) f.push([...malos.values()].slice(0, 2).join("; ") + ".");
      if (chico) f.push(`Hay letra muy chica para un celular en ${chico}: 16 px o más.`);
    });
    bien(() => {
      const cortado = todos("button,h1,h2,h3,label,th").find((n) => seVe(n) && n.scrollWidth > n.clientWidth + 4 && getComputedStyle(n).overflowX !== "visible");
      if (cortado) f.push(`El texto de ${nombre(cortado)} no entra y se corta.`);
      const finitos = todos("button,[role=button],select,input:not([type=hidden],[type=checkbox],[type=radio],[type=range],[type=color],[type=file])").filter((n) => { const r = n.getBoundingClientRect(); return seVe(n) && (r.height < 30 || (r.width < 24 && r.height < 44)); });
      if (finitos.length) f.push(`${finitos.length > 1 ? "Hay " + finitos.length + " botones muy chicos" : "Hay un botón muy chico"} para el dedo (${nombre(finitos[0])}): 44 px de alto.`);
    });
    const relleno = cuerpo.match(RELLENO_), faltan = [...new Set(cuerpo.match(/\[[^\[\]\n]{2,40}\]/g) || [])].filter((x) => /[a-záéíóúñ]{2}/i.test(x)).slice(0, 8);
    if (relleno) f.push(`Quedó texto de relleno («${relleno[0]}»): poné algo real del tema.`);
    parent.postMessage({ timai: "control", fallas: f, faltan }, "*");
  };
  oir.call(window, "load", () => setTimeout(medir, 1100));
}

/** Abre la página escondida, como en un celular, y devuelve {fallas, faltan}. Tarda más o menos un segundo y medio. */
function revisarPagina(codigo, espera = 5000) {
  return new Promise((listo) => {
    const f = document.createElement("iframe");
    f.setAttribute("sandbox", "allow-scripts");
    Object.assign(f, { tabIndex: -1, inert: true, title: "" });
    f.style.cssText = "position:fixed;left:0;top:0;width:390px;height:844px;border:0;opacity:0;pointer-events:none;z-index:-1";
    const fin = (r) => { removeEventListener("message", oir); clearTimeout(reloj); f.remove(); listo(r); };
    const oir = (e) => { if (e.source === f.contentWindow && e.data?.timai === "control") fin({ fallas: e.data.fallas, faltan: e.data.faltan }); };
    const reloj = setTimeout(() => fin({ fallas: ["La página se tranca: algo se repite sin parar."], faltan: [] }), espera);
    addEventListener("message", oir);
    const medir = medirAdentro.toString().replace("RELLENO_", RELLENO.toString());
    f.srcdoc = `<!doctype html>${AISLAR}<script>(${medir})()</` + `script>${codigo.replace(/^\s*<!doctype[^>]*>/i, "")}`;
    document.body.append(f);
  });
}

/** Lo que se manda a la IA si la persona toca «Arreglar N detalles». */
const pedirArreglo = (fallas) => `Revisé la página en un celular y hay que corregir esto:\n${fallas.slice(0, 4).map((x, i) => `${i + 1}. ${x}`).join("\n")}\nTocá solo eso, sin cambiar el diseño ni los textos.`;

/** Lo que se puede arreglar solo: idioma, tamaño de celular, título de la pestaña y respetar a quien pide menos movimiento. */
function arreglarGratis(codigo) {
  if (/^\s*(<\?xml[^>]*>\s*)?<svg/i.test(codigo)) return codigo;
  let c = /<html[\s>]/i.test(codigo) ? codigo : `<!doctype html>\n<html lang="es">\n${codigo.replace(/^\s*<!doctype[^>]*>\s*/i, "")}\n</html>`;
  if (!/<html[^>]*\slang=/i.test(c)) c = c.replace(/<html/i, '<html lang="es"');
  const suma = [], titulo = (c.match(/<title[^>]*>([^<]*)</i)?.[1] || "").trim(), h1 = (c.match(/<h1[^>]*>([\s\S]*?)<\/h1>/i)?.[1] || "").replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim().slice(0, 70);
  if (!/<meta[^>]+charset/i.test(c)) suma.push('<meta charset="utf-8">');
  if (!/<meta[^>]+viewport/i.test(c)) suma.push('<meta name="viewport" content="width=device-width,initial-scale=1">');
  if (h1 && !titulo) suma.push(`<title>${h1}</title>`);
  else if (h1 && GENERICO.test(titulo)) c = c.replace(/(<title[^>]*>)[^<]*/i, (_, a) => a + h1);
  if (/animation|transition|scroll-behavior/i.test(c) && !/prefers-reduced-motion/i.test(c)) suma.push("<style>@media (prefers-reduced-motion:reduce){*,*::before,*::after{animation-duration:.01ms!important;animation-iteration-count:1!important;transition-duration:.01ms!important;scroll-behavior:auto!important}}</style>");
  if (!suma.length) return c;
  const nuevo = suma.join("\n");
  return /<head[^>]*>/i.test(c) ? c.replace(/<head[^>]*>/i, (m) => `${m}\n${nuevo}`) : c.replace(/<html[^>]*>/i, (m) => `${m}\n<head>\n${nuevo}\n</head>`);
}

/** Cambia colores y letras sin IA. Anda porque la receta usa siempre las mismas variables. `v` sale de creativo.variables(). Devuelve null si la página no las tiene. */
function vestir(codigo, v) {
  let cambios = 0;
  const nuevo = codigo.replace(/:root\s*\{[^}]*\}/, (raiz) => raiz.replace(/(--[\w-]+)(\s*:\s*)([^;}]+)/g, (todo, k, dos) => (k in v ? (cambios++, k + dos + v[k]) : todo)));
  return cambios >= 5 ? nuevo : null;
}

/** Pone los datos de la persona donde la IA dejó [corchetes]. `datos` es {"[tu teléfono]": "099 123 456"}. */
function completarDatos(codigo, datos) {
  const seguro = (t) => t.replace(/[&<>"'`\\$]/g, (x) => `&#${x.charCodeAt(0)};`);
  return Object.entries(datos).reduce((c, [k, v]) => (v.trim() ? c.split(k).join(seguro(v.trim())) : c), codigo);
}
