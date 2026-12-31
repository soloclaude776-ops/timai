"use strict";
// «Probalo acá»: el mismo motor de Piezas 3D de Timai Desktop, en la portada. Todo pasa en el navegador de quien mira; no se manda nada.
(function () {
  const raiz = document.getElementById("probar3d");
  if (!raiz || !window.Worker) return;
  const el = (t, p, ...h) => { const e = Object.assign(document.createElement(t), p || {}); e.append(...h.filter((x) => x != null)); return e; };
  const NOMBRES = raiz.dataset.piezas ? raiz.dataset.piezas.split("|") : ["Llavero con nombre", "Caja con tapa", "Maceta con plato", "Soporte para celular"];
  const marco = raiz.querySelector(".p3-marco"), panel = raiz.querySelector(".p3-panel"), estado = raiz.querySelector(".p3-estado"), base = document.querySelector("script[src*='probar3d.js']").src;
  let doc = null, visor = null, w = null, n = 0, ocupado = false, pendiente = null, primera = true, reloj = 0, tocado = false, pide = 0;
  const cargar = (s) => new Promise((ok, mal) => document.body.append(el("script", { src: new URL(s, base).href, onload: ok, onerror: mal })));

  const mandar = (m) => { if (ocupado) { if (!pendiente || !pendiente.como) pendiente = m; return; } ocupado = true; w.postMessage({ n: ++n, doc: conTextos(doc), nombre: doc.nombre, ...m }); };
  const armar = () => { clearTimeout(reloj); reloj = setTimeout(() => mandar({}), 50); };
  function llego({ data }) {
    ocupado = false;
    if (data.error) estado.textContent = "Así no se puede armar. Probá con otra medida.";
    else if (data.archivo) {
      const u = URL.createObjectURL(new Blob([data.archivo], { type: "model/3mf" }));
      el("a", { href: u, download: `${doc.nombre} - Timai.3mf` }).click(); setTimeout(() => URL.revokeObjectURL(u), 5000);
      estado.textContent = "Listo. Abrilo con Bambu Studio, Orca o Cura.";
    } else {
      visor.poner(data.cuerpos, primera); primera = false; marco.classList.remove("cargando");
      estado.textContent = data.cuerpos.map((c) => c.info.tam.map((v) => Math.round(v)).join(" × ")).join("  +  ") + " mm";
    }
    if (pendiente) { const p = pendiente; pendiente = null; mandar(p); }
  }
  function elegir(nombre) {
    doc = structuredClone(PIEZAS.find((p) => p.nombre === nombre)); primera = true;
    const F = [];
    for (const t of doc.textos || []) { const c = el("input", { value: t.valor, maxLength: 14, spellcheck: false }); c.oninput = () => { t.valor = c.value; armar(); }; F.push(el("label", { className: "p3-campo" }, el("span", { textContent: t.nombre === "Nombre" ? "Escribí tu nombre" : t.nombre }), c)); }
    for (const m of doc.medidas.slice(0, doc.textos ? 3 : 4)) { const v = el("b", { textContent: m.valor.toLocaleString("es-UY") }), r = el("input", { type: "range", min: m.min, max: m.max, step: m.paso || (m.max - m.min > 40 ? 1 : 0.1), value: m.valor }); r.oninput = () => { m.valor = Number(r.value); v.textContent = m.valor.toLocaleString("es-UY"); armar(); }; F.push(el("label", { className: "p3-campo" }, el("span", {}, m.nombre, v), r)); }
    panel.replaceChildren(...F);
    raiz.querySelectorAll(".p3-elegir button").forEach((b) => b.setAttribute("aria-pressed", String(b.textContent === nombre)));
    armar();
  }
  // Mientras nadie la toca, la pieza acompaña al mouse apenas.
  function mirar(e) { if (tocado || !visor || e.pointerType === "touch") return; const r = marco.getBoundingClientRect(); if (r.bottom < 0 || r.top > innerHeight) return; const a = -0.62 - ((e.clientX / innerWidth) - 0.5) * 0.9, b = 0.46 + ((e.clientY / innerHeight) - 0.5) * 0.35; if (!pide) pide = requestAnimationFrame(() => { pide = 0; visor.giro = a; visor.alto = b; visor.pintar(); }); }
  async function empezar() {
    try {
      await cargar("pieza3d.js"); await Promise.all([cargar("visor3d.js"), cargar("piezas-listas.js")]);
      const c = marco.querySelector("canvas"); visor = new Visor3D(c, { suelto: true }); visor.linea = "#5b646b"; c.setAttribute("aria-label", "Pieza en 3D para girar"); c.addEventListener("pointerdown", () => { tocado = true; });
      w = new Worker(new URL("pieza3d.js", base)); w.onmessage = llego; w.onerror = () => { ocupado = false; estado.textContent = "No se pudo armar la pieza en este navegador."; };
      raiz.querySelector(".p3-elegir").replaceChildren(...NOMBRES.map((t) => el("button", { type: "button", textContent: t, onclick: () => elegir(t) })));
      raiz.querySelector(".p3-bajar").onclick = () => { estado.textContent = "Preparando el archivo…"; mandar({ fino: true, como: "3mf" }); };
      addEventListener("pointermove", mirar, { passive: true }); elegir(NOMBRES[0]); raiz.classList.add("lista");
    } catch (e) { raiz.hidden = true; }   // sin 3D en el navegador, la portada queda como siempre
  }
  if (!("IntersectionObserver" in window)) return empezar();
  const o = new IntersectionObserver(([e]) => { if (e.isIntersecting) { o.disconnect(); empezar(); } }, { rootMargin: "500px" });
  o.observe(raiz);
})();
