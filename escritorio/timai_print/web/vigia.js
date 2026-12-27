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
