(orden => {
  // Las manos de Timai: corre en un «mundo aparte» de la página (la página no lo ve ni lo cambia).
  // orden.hacer: "ver" → qué hay en pantalla; "preparar" → dónde está la pieza n y si hay que preguntar; "elegir" → una opción de una lista.
  const QUE = "a[href],button,input,textarea,select,summary,[contenteditable=''],[contenteditable=true],[role=button],[role=link],[role=tab],[role=checkbox],[role=radio],[role=menuitem],[role=option],[role=combobox],[role=textbox],[role=searchbox],[role=switch]";
  const llano = t => (t || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/\s+/g, " ").trim();
  const corto = (t, n) => (t || "").replace(/\s+/g, " ").trim().slice(0, n);
  const alto = innerHeight, caja = e => e.getBoundingClientRect();
  const seVe = e => { const b = caja(e); if (b.width < 3 || b.height < 3) return false; const s = getComputedStyle(e); return s.visibility !== "hidden" && s.display !== "none" && +s.opacity > 0.05 && !e.disabled; };
  const etiqueta = e => corto(e.getAttribute("aria-label") || (e.labels && [...e.labels].map(l => l.innerText).join(" ")) || (/^(INPUT|TEXTAREA|SELECT)$/.test(e.tagName) ? e.placeholder || (/^(submit|button|reset)$/.test(e.type) ? e.value : "") || e.title || e.name : e.innerText || e.title || e.querySelector("img[alt]")?.alt) || "", 90);
  const escribible = e => e.isContentEditable || e.tagName === "TEXTAREA" || (e.tagName === "INPUT" && !/^(button|submit|reset|checkbox|radio|file|image|range|color|hidden)$/.test(e.type)) || /^(textbox|searchbox)$/.test(e.getAttribute("role") || "");
  const tipo = e => e.tagName === "SELECT" ? "lista" : escribible(e) ? "casilla" : /^(checkbox|radio)$/.test(e.type || e.getAttribute("role")) ? "marca" : e.tagName === "A" && e.href ? "enlace" : "boton";
  const todas = [...document.querySelectorAll(QUE)].filter(seVe);
  const buscador = e => { const f = e.closest("form,[role=search]"), t = llano([e.type, e.name, e.id, e.getAttribute("role"), e.placeholder, e.getAttribute("aria-label")].join(" ")); return /search|busc|\bq\b|query/.test(t) || f?.getAttribute("role") === "search"; };

  // Lo que nunca se escribe: claves, tarjetas y documentos. Lo pone la persona.
  const privado = e => {
    const t = llano([e.type, e.name, e.id, e.autocomplete, e.placeholder, etiqueta(e)].join(" "));
    return e.type === "password" || e.type === "file" || /\bcc-|password|one-time-code|contrasena|\bclave\b|passwd|\bpin\b|\botp\b|\bcvv?\b|\bcvc\b|card.?n|tarjeta|\biban\b|cuenta bancaria|cedula|\bdni\b|pasaporte|passport|documento de identidad|codigo de (verificacion|seguridad)/.test(t);
  };
  // Lo que cambia algo de verdad: se pregunta antes.
  const SERIO = /\b(enviar|envia|send|submit|publicar|publish|post|postear|comentar|responder|reply|comprar|buy|pagar|pay|checkout|finalizar|confirmar|confirm|contratar|suscrib\w*|subscribe|reservar|book|donar|donate|transferir|borrar|eliminar|delete|remove|cancelar|aceptar|acepto|accept|agree|allow|permitir|autorizar|authorize|registr\w*|sign ?up|crear cuenta|iniciar sesion|ingresar|log ?in|sign ?in|cerrar sesion|log ?out|sign ?out|descargar|download|instalar|install|guardar|save|seguir|follow|me gusta|like|agregar al carrito|add to cart|carrito|votar|vote|firmar|sign|llamar|call|apply|postular\w*)\b/;
  const pregunta = e => {
    const t = llano(etiqueta(e)), f = e.closest("form"), k = tipo(e);
    if (k === "enlace") { const h = llano(e.href); if (!/^https?:/.test(e.href) || e.hasAttribute("download")) return true; return SERIO.test(t.slice(0, 40)) && t.length < 40 || /[?&/](logout|signout|unsubscribe|delete|remove|download)\b/.test(h); }
    if (k === "marca" || k === "casilla" || k === "lista") return false;
    if (SERIO.test(t) || !t) return true;
    if (f && !f.querySelector("input[type=search]") && f.getAttribute("role") !== "search") {
      const campos = [...f.querySelectorAll("input,textarea,select")].filter(x => x.type !== "hidden" && seVe(x));
      if ((e.type || "submit") === "submit" && !(campos.length === 1 && buscador(campos[0])) && f.method === "post") return true;
    }
    return /\/(checkout|cart|carrito|pago|payment|compra)/i.test(location.pathname);
  };
  const huella = e => e.tagName + "|" + etiqueta(e);

  if (orden.hacer === "ver") {
    const piezas = [];
    todas.forEach((e, n) => {
      const b = caja(e);
      if (piezas.length >= 60 || b.bottom < 0 || b.top > alto || b.right < 0 || b.left > innerWidth) return;
      const x = { n, tipo: tipo(e), texto: etiqueta(e), huella: huella(e) };
      if (x.tipo === "enlace") { x.a = e.href.slice(0, 160); if (!x.texto) return; }
      if (x.tipo === "casilla") { if (privado(e)) x.privada = true; else x.valor = corto(e.isContentEditable ? e.innerText : e.value, 60); }
      if (x.tipo === "lista") { x.valor = corto(e.selectedOptions[0]?.text, 60); x.opciones = [...e.options].slice(0, 25).map(o => corto(o.text, 40)); }
      if (x.tipo === "marca") x.valor = e.checked || e.getAttribute("aria-checked") === "true" ? "sí" : "no";
      piezas.push(x);
    });
    const trozos = []; let largo = 0;
    const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT), r = document.createRange();
    for (let i = 0; i < 6000 && largo < 3600 && w.nextNode(); i++) {
      const t = corto(w.currentNode.data, 500), p = w.currentNode.parentElement;
      if (!t || /^(SCRIPT|STYLE|NOSCRIPT|TEXTAREA)$/.test(p.tagName)) continue;
      r.selectNodeContents(w.currentNode); const b = r.getBoundingClientRect();
      if (b.width < 3 || b.height < 3 || b.bottom < 0 || b.top > alto || !seVe(p)) continue;
      trozos.push(t); largo += t.length + 1;
    }
    const robots = [...document.querySelectorAll("iframe")].some(f => /recaptcha\/(api2|enterprise)\/(anchor|bframe)|hcaptcha|challenges\.cloudflare|arkoselabs/.test(f.src) && seVe(f) && caja(f).height > 40);
    const h = document.documentElement;
    return { url: location.href, titulo: document.title.slice(0, 120), texto: trozos.join("\n").slice(0, 3600), piezas, robots, arriba: scrollY < 5, abajo: scrollY + alto >= h.scrollHeight - 5 };
  }
  if (orden.hacer === "encontrar") {
    // Como Ctrl+F: los renglones de toda la página que nombran eso, y deja a la vista el primero.
    const claves = llano(orden.texto).split(" ").filter(x => x.length > 2), halladas = [];
    if (claves.length) for (const n of document.querySelectorAll("p,li,tr,dd,dt,h1,h2,h3,h4,td,th,figcaption,blockquote,summary,span,div")) {
      if (halladas.length >= 60 || n.childElementCount > 40 || !seVe(n)) continue;
      const t = corto(n.innerText, 1200), l = llano(t); if (!t || t.length > 1100) continue;
      const puntos = claves.filter(c => l.includes(c)).length;
      if (puntos && !halladas.some(h => h.n.contains(n))) halladas.push({ n, t, puntos });
    }
    halladas.sort((a, b) => b.puntos - a.puntos);
    halladas[0]?.n.scrollIntoView({ block: "center", behavior: "instant" });
    return { ok: true, textos: halladas.slice(0, 5).map(h => { const i = Math.max(0, llano(h.t).indexOf(claves.find(c => llano(h.t).includes(c))) - 120); return h.t.slice(i, i + 380); }) };
  }
  if (orden.hacer === "mover") { const y = scrollY; scrollBy({ top: orden.cuanto * alto * 0.85, behavior: "instant" }); return { ok: true, igual: Math.abs(scrollY - y) < 4 }; }

  const e = todas[orden.n];
  if (!e || huella(e) !== orden.huella) return { error: "cambio" };
  e.scrollIntoView({ block: "center", inline: "center", behavior: "instant" });
  const k = tipo(e), b = caja(e), x = b.left + b.width / 2, y = b.top + Math.min(b.height / 2, 300);
  if (privado(e)) return { error: "privado", texto: etiqueta(e) };
  if (orden.hacer === "elegir") {
    const o = k === "lista" && [...e.options].find(o => llano(o.text) === llano(orden.texto));
    if (!o) return { error: "opcion" };
    e.value = o.value; e.dispatchEvent(new Event("input", { bubbles: true })); e.dispatchEvent(new Event("change", { bubbles: true }));
    return { ok: true };
  }
  if (orden.para === "escribir" && k !== "casilla") return { error: "casilla" };
  const encima = document.elementFromPoint(x, y);
  if (!encima || !(e.contains(encima) || encima.contains(e) || [...(e.labels || [])].some(l => l.contains(encima)))) return { error: "tapada" };
  if (orden.para === "escribir") { e.focus(); if (e.select) e.select(); else getSelection().selectAllChildren(e); }
  const pide = orden.para === "escribir" ? orden.enter && !buscador(e) : pregunta(e);
  if (pide && !orden.si) return { pide: true, texto: etiqueta(e) };
  const m = document.createElement("div");
  m.style.cssText = `all:initial;position:fixed;pointer-events:none;z-index:2147483647;border:3px solid #0f766e;background:#0f766e22;border-radius:8px;box-sizing:border-box;left:${b.left - 4}px;top:${b.top - 4}px;width:${b.width + 8}px;height:${b.height + 8}px`;
  document.documentElement.append(m); setTimeout(() => m.remove(), 900);
  return { ok: true, x, y };
})
