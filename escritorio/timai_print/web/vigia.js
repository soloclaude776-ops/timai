/* Corre adentro de la página de prueba, que está aislada: avisa errores, deja señalar un elemento y va pintando la página mientras la IA la escribe. Se inserta en un solo renglón: usar comentarios como este y terminar todo con punto y coma. */
/* ---- lo que el marco aislado no deja hacer y las páginas usan igual: guardar y copiar */
try { localStorage.getItem("x"); } catch (e) {
  const nuevo = () => { const d = new Map(); return { getItem: (k) => (d.has(String(k)) ? d.get(String(k)) : null), setItem: (k, v) => { d.set(String(k), String(v)); }, removeItem: (k) => { d.delete(String(k)); }, clear: () => d.clear(), key: (i) => [...d.keys()][i] ?? null, get length() { return d.size; } }; };
  for (const n of ["localStorage", "sessionStorage"]) Object.defineProperty(window, n, { configurable: true, value: nuevo() });
}
try {
  Object.defineProperty(navigator, "clipboard", { configurable: true, value: { writeText: (t) => new Promise((si, no) => {
    const a = document.createElement("textarea"); a.value = String(t); a.style.cssText = "position:fixed;top:0;opacity:0"; document.body.append(a); a.select();
    const bien = document.execCommand("copy"); a.remove(); if (bien) si(); else no(new Error("No se pudo copiar"));
  }) } });
} catch (e) { /* queda como estaba */ }
(() => {
  const decir = (x) => parent.postMessage(x, "*");
  const corto = (u) => String(u || "").split("/").pop().split("?")[0];
  addEventListener("error", (e) => {
    if (e.message) { const f = corto(e.filename); decir({ timai: "error", texto: e.message + (e.lineno ? " (" + (/\.\w+$/.test(f) ? f + ", " : "") + "renglón " + e.lineno + ")" : "") }); }
    else if (e.target && e.target !== window) decir({ timai: "error", texto: "No se pudo cargar " + (corto(e.target.src || e.target.href) || "un archivo") });
  }, true);
  addEventListener("unhandledrejection", (e) => decir({ timai: "error", texto: String(e.reason) }));

  /* ---- señalar */
  let cuadro = null;
  const apagar = () => { if (!cuadro) return; cuadro.remove(); cuadro = null; for (const [t, f] of OIDOS) removeEventListener(t, f, true); };
  const mover = (e) => {
    const n = e.target;
    if (!n || n.nodeType !== 1 || !cuadro) return;
    const r = n.getBoundingClientRect();
    Object.assign(cuadro.style, { left: r.left + "px", top: r.top + "px", width: r.width + "px", height: r.height + "px", opacity: 1 });
  };
  const tocar = (e) => {
    e.preventDefault(); e.stopImmediatePropagation();
    if (e.type !== "click") return;
    const n = e.target, copia = n.cloneNode(true);
    if (copia.innerHTML.length > 400) copia.innerHTML = copia.innerHTML.slice(0, 400);
    const texto = (n.innerText || n.getAttribute("aria-label") || n.getAttribute("alt") || "").trim().replace(/\s+/g, " ");
    decir({ timai: "elegido", html: copia.outerHTML.slice(0, 650), nombre: texto.slice(0, 40) || "<" + n.tagName.toLowerCase() + ">" });
    apagar();
  };
  const salir = (e) => { if (e.key === "Escape") { apagar(); decir({ timai: "elegido" }); } };
  const OIDOS = [["mousemove", mover], ["pointerdown", tocar], ["mousedown", tocar], ["click", tocar], ["keydown", salir]];

  /* ---- escribir encima: se toca un texto y se cambia ahí mismo. `sabidos` dice cuántas veces está cada texto en el código: lo que no está no se puede guardar */
  let sabidos = null, fotos = null, caja = null, campo = null, marca = null, mio = null;
  const de = new WeakMap(), cambios = new Map(), veces = new Map();
  const clave = (t) => t.replace(/\s+/g, " ").trim();
  const sirve = (n) => n && n.nodeType === 3 && clave(n.data) && n.parentElement && !n.parentElement.closest("script,style,noscript,textarea,title,template");
  const textosDe = (n) => { const w = document.createTreeWalker(n, NodeFilter.SHOW_TEXT), l = []; while (w.nextNode()) if (sirve(w.currentNode)) l.push(w.currentNode); return l; };
  const cajaDe = (t) => { const r = document.createRange(); r.selectNodeContents(t); return r.getBoundingClientRect(); };
  const cual = (e) => {
    const n = e.target;
    if (!n || n.nodeType !== 1) return null;
    const c = document.caretRangeFromPoint && document.caretRangeFromPoint(e.clientX, e.clientY), t = c && c.startContainer;
    if (sirve(t) && n.contains(t)) { const r = cajaDe(t); if (e.clientX > r.left - 6 && e.clientX < r.right + 6 && e.clientY > r.top - 6 && e.clientY < r.bottom + 6) return t; }
    const suyos = [...n.childNodes].filter(sirve), todos = suyos.length ? suyos : textosDe(n);
    return todos.length === 1 ? todos[0] : null;
  };
  const anotar = (t) => { if (!de.has(t)) { const k = clave(t.data), i = veces.get(k) || 0; veces.set(k, i + 1); de.set(t, { k, i, antes: t.data }); } return de.get(t); };
  const lugar = (t) => { const d = anotar(t), hay = sabidos.get(d.k); if (!hay) return -1; return hay === 1 ? 0 : hay === veces.get(d.k) ? d.i : -1; };
  const claveFoto = (n) => n.getAttribute("data-foto") || n.getAttribute("src") || "";
  const anotarFoto = (n) => { if (!de.has(n)) { const k = claveFoto(n), v = "foto " + k, i = veces.get(v) || 0; veces.set(v, i + 1); de.set(n, { k, i }); } return de.get(n); };
  const lugarFoto = (n) => { const d = anotarFoto(n), hay = fotos.get(d.k); if (!hay || n.closest("picture")) return -1; return hay === 1 ? 0 : hay === veces.get("foto " + d.k) ? d.i : -1; };
  const fotoDe = (e) => (fotos ? document.elementsFromPoint(e.clientX, e.clientY).find((n) => n.tagName === "IMG") : null);
  const cerrarCaja = () => { if (caja) caja.remove(); caja = campo = mio = null; };
  const enCaja = (e) => caja && e.target === caja;
  const marcar = (t) => { const r = t.nodeType === 1 ? t.getBoundingClientRect() : cajaDe(t); Object.assign(marca.style, { left: r.left - 4 + "px", top: r.top - 3 + "px", width: r.width + 8 + "px", height: r.height + 6 + "px", opacity: 1 }); };
  const ubicar = () => {
    if (!mio) return;
    if (!mio.isConnected) { cerrarCaja(); marca.style.opacity = 0; return; }
    marcar(mio);
    const r = cajaDe(mio), alto = caja.offsetHeight, abajo = r.bottom + 10;
    caja.style.setProperty("left", Math.max(8, Math.min(innerWidth - caja.offsetWidth - 8, r.left)) + "px", "important");
    caja.style.setProperty("top", Math.max(8, abajo + alto < innerHeight - 8 ? abajo : r.top - alto - 10 > 8 ? r.top - alto - 10 : innerHeight - alto - 8) + "px", "important");
  };
  const escribio = () => {
    const d = de.get(mio), n = clave(campo.value), i = lugar(mio), id = i + "|" + d.k;
    mio.data = (/^\s*/.exec(d.antes)[0]) + n + (/\s*$/.exec(d.antes)[0]);
    if (n === d.k) cambios.delete(id); else cambios.set(id, [d.k, i, n]);
    decir({ timai: "escrito", cambios: [...cambios.values()] }); ubicar();
  };
  const abrirCaja = (t) => {
    cerrarCaja(); mio = t;
    caja = document.createElement("div"); caja.style.cssText = "all:initial!important;position:fixed!important;z-index:2147483647!important;display:block!important;left:0;top:0";
    const s = caja.attachShadow({ mode: "open" }), e = document.createElement("style");
    e.textContent = "div{display:flex;gap:6px;align-items:flex-end;padding:8px;border-radius:12px;background:#fff;box-shadow:0 0 0 1px rgba(0,0,0,.12),0 12px 34px rgba(0,0,0,.28)}textarea{font:16px/1.4 'Segoe UI',system-ui,sans-serif;color:#1c1f22;background:#f4f4f1;border:0;border-radius:8px;padding:8px 10px;width:min(300px,calc(100vw - 110px));resize:none;outline:2px solid #0f766e;field-sizing:content;max-height:150px;min-height:23px}button{font:600 14px 'Segoe UI',system-ui,sans-serif;color:#fff;background:#0f766e;border:0;border-radius:8px;min-height:40px;padding:0 13px;cursor:pointer}";
    const f = document.createElement("div"), b = document.createElement("button"); campo = document.createElement("textarea"); campo.rows = 1; campo.maxLength = 2000; campo.value = clave(t.data); campo.setAttribute("aria-label", "Tu texto"); b.type = "button"; b.textContent = "Listo";
    campo.addEventListener("input", escribio); b.addEventListener("click", cerrarCaja); f.append(campo, b); s.append(e, f); document.documentElement.append(caja); ubicar(); campo.focus({ preventScroll: true }); campo.select();
  };
  const rozar = (e) => { if (mio || enCaja(e)) return; const t = cual(e), f = t ? null : fotoDe(e); if (t || f) marcar(t || f); else marca.style.opacity = 0; document.documentElement.style.cursor = t ? "text" : f ? "pointer" : ""; };
  const elegir = (e) => {
    if (enCaja(e)) return;
    e.preventDefault(); e.stopImmediatePropagation();
    if (e.type !== "click") return;
    const t = cual(e), f = t ? null : fotoDe(e);
    if (f) { cerrarCaja(); marcar(f); const n = lugarFoto(f); if (n < 0) decir({ timai: "nosepuede", foto: true }); else decir({ timai: "foto", clave: de.get(f).k, n }); }
    else if (!t) { cerrarCaja(); marca.style.opacity = 0; }
    else if (lugar(t) < 0) { cerrarCaja(); marcar(t); decir({ timai: "nosepuede" }); }
    else abrirCaja(t);
  };
  const teclas = (e) => {
    if (e.key === "Escape" || (enCaja(e) && e.key === "Enter")) { e.preventDefault(); if (caja) cerrarCaja(); else if (e.type === "keydown") decir({ timai: "salirescribir" }); }
    e.stopImmediatePropagation();
  };
  const ATENTOS = [["mousemove", rozar], ["pointerdown", elegir], ["mousedown", elegir], ["click", elegir], ["submit", elegir], ["scroll", ubicar], ["resize", ubicar]];
  const escribir = (lista, conFotos) => {
    if (marca) return;
    apagar(); sabidos = new Map(lista); fotos = conFotos ? new Map(conFotos) : null; textosDe(document.body).forEach(anotar); if (fotos) [...document.images].forEach(anotarFoto);
    marca = document.createElement("div"); marca.style.cssText = "position:fixed;z-index:2147483646;pointer-events:none;opacity:0;border:2px solid #14b8a6;border-radius:6px";
    document.documentElement.append(marca);
    for (const [t, f] of ATENTOS) addEventListener(t, f, true);
    addEventListener("keydown", teclas, true);
  };

  /* ---- mover partes: acá se elige y se marca; los cambios los hace la app sobre el código. Cada parte trae su número en data-tp */
  let elegida = null, marcaMover = null, roce = null;
  const cuadroEn = (c, n) => { if (!n || !n.isConnected) { c.style.opacity = 0; return; } const r = n.getBoundingClientRect(); Object.assign(c.style, { left: r.left - 3 + "px", top: r.top - 3 + "px", width: r.width + 6 + "px", height: r.height + 6 + "px", opacity: 1 }); };
  const conNumero = (n) => (n && n.nodeType === 1 ? n.closest("[data-tp]") : null);
  const alLado = (n) => { const r = n.getBoundingClientRect(); return [n.previousElementSibling, n.nextElementSibling].some((v) => { if (!v || !v.hasAttribute("data-tp")) return false; const q = v.getBoundingClientRect(); return q.width > 0 && Math.min(q.bottom, r.bottom) - Math.max(q.top, r.top) > Math.min(q.height, r.height) / 2 && (q.left >= r.right - 2 || q.right <= r.left + 2); }); };
  const elegirParte = (n) => {
    elegida = n < 0 ? null : document.querySelector('[data-tp="' + n + '"]'); roce.style.opacity = 0;
    if (elegida) { const r = elegida.getBoundingClientRect(); if (r.bottom < 40 || r.top > innerHeight - 40) elegida.scrollIntoView({ block: "center", behavior: "instant" }); }
    cuadroEn(marcaMover, elegida);
    if (elegida) decir({ timai: "parte", n, fila: alLado(elegida), texto: (elegida.innerText || elegida.getAttribute("alt") || elegida.getAttribute("aria-label") || "").trim().replace(/\s+/g, " ").slice(0, 40) });
  };
  const tocarParte = (e) => { e.preventDefault(); e.stopImmediatePropagation(); if (e.type !== "click") return; const n = conNumero(e.target); decir({ timai: "tocada", n: n ? Number(n.dataset.tp) : -1 }); };
  const alCorrer = () => { cuadroEn(marcaMover, elegida); roce.style.opacity = 0; decir({ timai: "lugar", y: scrollY }); };
  const teclaMover = (e) => { const t = (e.ctrlKey || e.metaKey) && /^z$/i.test(e.key) ? "Deshacer" : e.key; e.stopImmediatePropagation(); if (/^(Escape|Delete|Deshacer)$/.test(t) || (elegida && /^Arrow/.test(t))) { e.preventDefault(); if (e.type === "keydown") decir({ timai: "teclamover", tecla: t }); } };
  const moverPartes = (n, y) => {
    if (!marcaMover) {
      [marcaMover, roce] = ["3px solid #14b8a6", "2px dashed #14b8a6"].map((b) => { const c = document.createElement("div"); c.style.cssText = "position:fixed;z-index:2147483646;pointer-events:none;opacity:0;border-radius:6px;box-sizing:border-box;border:" + b; document.documentElement.append(c); return c; });
      for (const t of ["pointerdown", "mousedown", "click", "submit"]) addEventListener(t, tocarParte, true);
      addEventListener("mousemove", (e) => { const m = conNumero(e.target); cuadroEn(roce, m === elegida ? null : m); }, true);
      for (const t of ["scroll", "resize"]) addEventListener(t, alCorrer, true);
      addEventListener("keydown", teclaMover, true);
      new ResizeObserver(() => cuadroEn(marcaMover, elegida)).observe(document.body);
    }
    scrollTo({ top: y, behavior: "instant" }); elegirParte(n);
  };

  /* ---- imprimir: con sus colores, y pasando antes por toda la página para que aparezca lo que se muestra recién al bajar */
  const imprimir = async () => {
    const s = document.createElement("style"), y = scrollY, alto = document.documentElement.scrollHeight, paso = Math.max(innerHeight * 0.8, alto / 40);
    s.textContent = "@media print{*{print-color-adjust:exact!important;-webkit-print-color-adjust:exact!important}section,article,li,figure,img{break-inside:avoid}}"; document.head.append(s);
    for (let h = 0; h < alto; h += paso) { scrollTo({ top: h, behavior: "instant" }); await new Promise((ok) => setTimeout(ok, 40)); }
    scrollTo({ top: y, behavior: "instant" }); await new Promise((ok) => setTimeout(ok, 500)); print(); s.remove();
  };

  /* ---- la página mientras se escribe: se compara con lo que ya está y se cambia solo lo nuevo */
  const quieto = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const entrar = (n) => { if (!quieto && n.nodeType === 1 && n.animate) n.animate([{ opacity: 0, transform: "translateY(10px)" }, { opacity: 1, transform: "none" }], { duration: 380, easing: "ease-out" }); };
  const atributos = (v, n) => {
    for (const a of [...v.attributes]) if (!n.hasAttribute(a.name)) v.removeAttribute(a.name);
    for (const a of n.attributes) if (v.getAttribute(a.name) !== a.value && !/^on/i.test(a.name)) { try { v.setAttribute(a.name, a.value); } catch (e) { continue; } }
  };
  const igualar = (viejo, nuevo) => {
    const a = [...viejo.childNodes], b = [...nuevo.childNodes];
    b.forEach((x, i) => {
      const y = a[i];
      if (!y) { const c = document.importNode(x, true); viejo.append(c); entrar(c); }
      else if (y.nodeType !== x.nodeType || y.nodeName !== x.nodeName) y.replaceWith(document.importNode(x, true));
      else if (x.nodeType === 3) { if (y.data !== x.data) y.data = x.data; }
      else if (x.nodeType === 1) { atributos(y, x); igualar(y, x); }
    });
    a.slice(b.length).forEach((y) => y.remove());
  };
  const estilos = [];
  /* Acompaña lo que se va escribiendo, salvo que la persona se haya puesto a mirar otra parte. */
  let acompaña = true;
  ["wheel", "touchmove", "keydown", "pointerdown"].forEach((t) => addEventListener(t, () => { acompaña = false; setTimeout(() => { acompaña = innerHeight + scrollY > document.documentElement.scrollHeight - 80; }, 400); }, { passive: true }));
  const vivo = (html) => {
    const d = new DOMParser().parseFromString(html, "text/html");
    d.querySelectorAll("script,meta,base,link,title,noscript").forEach((n) => n.remove());
    d.querySelectorAll("style").forEach((s, i) => {
      if (!estilos[i]) { estilos[i] = document.createElement("style"); document.head.append(estilos[i]); }
      if (estilos[i].textContent !== s.textContent) estilos[i].textContent = s.textContent;
      s.remove();
    });
    atributos(document.documentElement, d.documentElement);
    atributos(document.body, d.body);
    igualar(document.body, d.body);
    if (document.body.childElementCount) { decir({ timai: "pintado" }); if (acompaña) scrollTo({ top: document.documentElement.scrollHeight, behavior: "smooth" }); }
  };

  addEventListener("message", (e) => {
    const x = e.data;
    if (e.source !== parent || !x) return;
    if (x.timai === "vivo") vivo(String(x.html));
    else if (x.timai === "escribir") escribir(x.textos, x.fotos);
    else if (x.timai === "mover") moverPartes(Number(x.n), Number(x.y) || 0);
    else if (x.timai === "parte" && marcaMover) elegirParte(Number(x.n));
    else if (x.timai === "imprimir") imprimir();
    else if (x.timai === "ponerfoto") { for (const n of document.images) if (de.has(n) && de.get(n).k === x.clave && (lugarFoto(n) === x.n)) { n.removeAttribute("srcset"); n.addEventListener("load", () => { if (marca) marcar(n); }, { once: true }); n.src = x.src; } }
    else if (x.timai === "senalar") {
      apagar();
      if (!x.si) return;
      cuadro = document.createElement("div");
      cuadro.style.cssText = "position:fixed;z-index:2147483647;pointer-events:none;opacity:0;border:2px solid #14b8a6;background:rgba(20,184,166,.14);border-radius:6px;transition:all .08s";
      document.documentElement.append(cuadro);
      for (const [t, f] of OIDOS) addEventListener(t, f, true);
    }
  });
  decir({ timai: "listo" });
})();
