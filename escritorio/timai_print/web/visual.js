"use strict";
// Bloques visuales de las respuestas: gráficos, cuestionarios, tarjetas, pasos, líneas de tiempo, comparaciones y mapas de ideas.
// La IA manda solo los datos (JSON); el dibujo es siempre de Timai, con un solo color de acento. Nunca entra HTML de la IA.

const Visual = (() => {
  const txt = (v, n = 200) => String(v ?? "").replace(/\*\*|`/g, "").trim().slice(0, n);
  const lista = (v, n) => (Array.isArray(v) ? v : []).slice(0, n);
  const NS = "http://www.w3.org/2000/svg";
  const sv = (tag, at = {}, ...hijos) => { const n = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(at)) n.setAttribute(k, v); n.append(...hijos.filter((h) => h != null)); return n; };
  const caja = (clase, titulo, ...hijos) => el("section", { className: `visual ${clase}` }, titulo ? el("header", {}, el("b", { textContent: titulo })) : null, hijos);

  // ---------------------------------------------------------------- gráficos
  const formato = (unidad) => (v) => { const n = Number(v).toLocaleString("es-UY", { maximumFractionDigits: 2 }); return !unidad ? n : /^([$€£¥]|US\$|USD|UYU|\$U)/.test(unidad) ? `${unidad} ${n}` : unidad === "%" ? `${n} %` : `${n} ${unidad}`; };
  function escala(min, max) {
    if (min === max) max = min + 1;
    const bruto = (max - min) / 4, p = 10 ** Math.floor(Math.log10(bruto)), paso = [1, 2, 2.5, 5, 10].map((k) => k * p).find((x) => x >= bruto), r = [];
    for (let v = Math.floor(min / paso) * paso; v <= max + paso * 0.999; v += paso) r.push(Number(v.toFixed(10)));
    return r;
  }
  function globo(raiz) {
    const g = el("div", { className: "globo", hidden: true });
    raiz.append(g);
    return { ver(x, y, titulo, filas) { g.replaceChildren(el("b", { textContent: titulo }), ...filas.map(([n, v, c]) => el("span", {}, n ? el("i", { className: `s${c}` }) : null, n ? `${n}: ` : "", el("strong", { textContent: v })))); g.hidden = false; const w = g.offsetWidth; g.style.left = `${Math.max(4, Math.min(x - w / 2, raiz.clientWidth - w - 4))}px`; g.style.top = `${Math.max(0, y - g.offsetHeight - 10)}px`; }, tapar() { g.hidden = true; } };
  }
  const tabla = (x, series, f) => el("div", { className: "tabla" }, el("table", {}, el("thead", {}, el("tr", {}, el("th"), series.map((s) => el("th", { textContent: s.nombre || "Valor" })))), el("tbody", {}, x.map((e, i) => el("tr", {}, el("td", { textContent: e }), series.map((s) => el("td", { textContent: s.y[i] == null ? "–" : f(s.y[i]) })))))));

  function grafico(d) {
    const num = (v) => { const n = typeof v === "string" ? parseFloat(v.replace(/[^\d.,-]/g, "").replace(",", ".")) : Number(v); return Number.isFinite(n) ? n : null; };
    let x = lista(d.x, 40).map((e) => txt(e, 40));
    let series = (Array.isArray(d.series) ? d.series : [{ y: d.y }]).slice(0, 3).map((s) => ({ nombre: txt(s.nombre, 40), y: lista(s.y, 40).map(num) }));
    series = series.filter((s) => s.y.some((v) => v != null));
    if (!x.length || !series.length) throw new Error("sin datos");
    const f = formato(txt(d.unidad, 12)), forma = d.forma === "partes" && series.length === 1 && series[0].y.every((v) => v == null || v >= 0) ? "partes" : d.forma === "lineas" && x.length > 2 ? "lineas" : "barras";
    const dibujo = el("div", { className: "grafico" }), deTabla = tabla(x, series, f);
    deTabla.hidden = true;
    const bTabla = el("button", { type: "button", className: "btn-icono", title: "Ver los números en una tabla", "aria-label": "Ver los números en una tabla", "aria-pressed": "false", onclick: () => { const t = deTabla.hidden; deTabla.hidden = !t; dibujo.hidden = t; bTabla.setAttribute("aria-pressed", String(t)); } }, icono("tabla", 17));
    const leyenda = series.length > 1 ? el("div", { className: "leyenda" }, series.map((s, i) => el("span", {}, el("i", { className: `s${i}` }), s.nombre || `Serie ${i + 1}`))) : null;
    const n = el("section", { className: "visual" }, el("header", {}, el("b", { textContent: txt(d.titulo, 90) || "Gráfico" }), el("span", { className: "espacio" }), bTabla), leyenda, dibujo, deTabla);
    if (forma === "partes") partes(dibujo, x, series[0].y, f);
    else if (forma === "barras" && (series.length === 1 && (x.length > 14 || x.some((e) => e.length > 9)))) acostadas(dibujo, x, series[0].y, f);
    else {
      let ultimo = 0;
      new ResizeObserver(([e]) => { const w = Math.round(e.contentRect.width); if (w && w !== ultimo) { ultimo = w; ejes(dibujo, w, forma, x, series, f); } }).observe(dibujo);
    }
    return n;
  }
  function acostadas(raiz, x, y, f) {
    const max = Math.max(...y.map((v) => Math.abs(v || 0))) || 1;
    raiz.append(el("div", { className: "acostadas" }, x.map((e, i) => el("div", { title: `${e}: ${y[i] == null ? "sin dato" : f(y[i])}` }, el("span", { textContent: e }), el("div", {}, el("i", { style: { width: `${Math.max(0.5, (Math.abs(y[i] || 0) / max) * 100)}%` } })), el("b", { textContent: y[i] == null ? "–" : f(y[i]) })))));
  }
  function partes(raiz, x, y, f) {
    let d = x.map((e, i) => [e, y[i] || 0]).filter(([, v]) => v > 0).sort((a, b) => b[1] - a[1]);
    if (d.length > 6) d = [...d.slice(0, 5), ["Otros", d.slice(5).reduce((a, [, v]) => a + v, 0)]];
    const total = d.reduce((a, [, v]) => a + v, 0) || 1, R = 70, C = 2 * Math.PI * R, centro = el("div", { className: "dona-centro" }), arcos = [];
    let ini = 0;
    const svg = sv("svg", { viewBox: "0 0 180 180", role: "img", "aria-label": d.map(([e, v]) => `${e}: ${f(v)}`).join(", ") });
    const marcar = (i) => { const [e, v] = d[i ?? 0]; arcos.forEach((a, k) => a.classList.toggle("bajo", i != null && k !== i)); centro.replaceChildren(el("b", { textContent: `${Math.round((v / total) * 100)} %` }), el("small", { textContent: e })); };
    d.forEach(([e, v], i) => {
      const largo = (v / total) * C, a = sv("circle", { cx: 90, cy: 90, r: R, class: `arco p${i}`, "stroke-dasharray": `${Math.max(1, largo - 3)} ${C}`, "stroke-dashoffset": -ini, transform: "rotate(-90 90 90)" });
      a.onpointerenter = () => marcar(i); a.onpointerleave = () => marcar(null);
      arcos.push(a); svg.append(a); ini += largo;
    });
    marcar(null);
    raiz.append(el("div", { className: "dona" }, el("div", { className: "dona-aro" }, svg, centro), el("ul", {}, d.map(([e, v], i) => el("li", { onpointerenter: () => marcar(i), onpointerleave: () => marcar(null) }, el("i", { className: `p${i}` }), el("span", { textContent: e }), el("b", { textContent: `${f(v)} · ${Math.round((v / total) * 100)} %` }))))));
  }
  function ejes(raiz, W, forma, x, series, f) {
    const H = 250, todos = series.flatMap((s) => s.y.filter((v) => v != null)), min = Math.min(...todos), max = Math.max(...todos);
    const T = escala(forma === "barras" || min >= 0 && min < max * 0.6 ? Math.min(0, min) : min, Math.max(0, max)), y0 = T[0], y1 = T.at(-1);
    const izq = 12 + Math.max(...T.map((t) => f(t).length)) * 6.6, der = 14, arr = 14, aba = 30, ancho = W - izq - der, alto = H - arr - aba;
    const Y = (v) => arr + alto - ((v - y0) / (y1 - y0)) * alto, paso = ancho / (forma === "barras" ? x.length : Math.max(1, x.length - 1)), X = (i) => izq + (forma === "barras" ? paso * (i + 0.5) : paso * i);
    const svg = sv("svg", { width: W, height: H, role: "img", "aria-label": series.map((s) => `${s.nombre} ${x.map((e, i) => `${e}: ${s.y[i]}`).join(", ")}`).join(". ") });
    for (const t of T) { svg.append(sv("line", { x1: izq, x2: W - der, y1: Y(t), y2: Y(t), class: t === 0 ? "cero" : "reja" })); const e = sv("text", { x: izq - 8, y: Y(t) + 4, "text-anchor": "end" }); e.textContent = f(t); svg.append(e); }
    const cada = Math.ceil((Math.max(...x.map((e) => e.length)) * 7 + 10) / paso);
    x.forEach((e, i) => { if (i % cada) return; const t = sv("text", { x: X(i), y: H - 9, "text-anchor": forma === "lineas" && i === 0 ? "start" : forma === "lineas" && i === x.length - 1 ? "end" : "middle" }); t.textContent = e; svg.append(t); });
    if (forma === "barras") {
      const g = Math.min(56, (paso * 0.7) / series.length);
      series.forEach((s, k) => s.y.forEach((v, i) => {
        if (v == null || i >= x.length) return;
        const cx = X(i) - (g * series.length) / 2 + g * k, a = Y(Math.max(0, v)), h = Math.max(1, Math.abs(Y(v) - Y(0))), r = Math.min(4, h, g / 2), w = g - 2;
        const camino = v >= 0 ? `M${cx} ${a + h}V${a + r}q0 ${-r} ${r} ${-r}h${w - 2 * r}q${r} 0 ${r} ${r}V${a + h}z` : `M${cx} ${a}V${a + h - r}q0 ${r} ${r} ${r}h${w - 2 * r}q${r} 0 ${r} ${-r}V${a}z`;
        svg.append(sv("path", { d: camino, class: `barra s${k}`, style: `animation-delay:${i * 35}ms` }));
        if (series.length === 1 && x.length <= 10) { const t = sv("text", { x: cx + w / 2, y: v >= 0 ? a - 5 : a + h + 13, "text-anchor": "middle", class: "valor" }); t.textContent = f(v); svg.append(t); }
      }));
    } else {
      series.forEach((s, k) => {
        const pts = s.y.slice(0, x.length).map((v, i) => (v == null ? null : [X(i), Y(v)])).filter(Boolean), d = pts.map(([a, b], i) => `${i ? "L" : "M"}${a.toFixed(1)} ${b.toFixed(1)}`).join("");
        if (series.length === 1) svg.append(sv("path", { d: `${d}L${pts.at(-1)[0]} ${Y(Math.max(y0, 0))}L${pts[0][0]} ${Y(Math.max(y0, 0))}z`, class: "area" }));
        svg.append(sv("path", { d, class: `linea s${k}`, pathLength: 1 }), sv("circle", { cx: pts.at(-1)[0], cy: pts.at(-1)[1], r: 4.5, class: `punto s${k}` }));
      });
    }
    raiz.replaceChildren(svg);
    const g = globo(raiz), guia = sv("line", { y1: arr, y2: arr + alto, class: "guia-x", visibility: "hidden" });
    svg.prepend(guia);
    svg.onpointermove = (e) => {
      const r = svg.getBoundingClientRect(), i = Math.max(0, Math.min(x.length - 1, forma === "barras" ? Math.floor((e.clientX - r.left - izq) / paso) : Math.round((e.clientX - r.left - izq) / paso)));
      guia.setAttribute("x1", X(i)); guia.setAttribute("x2", X(i)); guia.setAttribute("visibility", forma === "lineas" ? "visible" : "hidden");
      g.ver(X(i), Math.min(...series.map((s) => (s.y[i] == null ? H : Y(s.y[i])))), x[i], series.map((s, k) => [series.length > 1 ? s.nombre : "", s.y[i] == null ? "sin dato" : f(s.y[i]), k]));
    };
    svg.onpointerleave = () => { g.tapar(); guia.setAttribute("visibility", "hidden"); };
  }

  // ---------------------------------------------------------------- estudiar
  // La correcta viene aparte, escrita («bien»), y acá se mezcla con las otras: con un número la IA a veces marcaba la que no era.
  const AL_FINAL = /^(tod[ao]s|ningun[ao]|amb[ao]s)\b/i;
  function opciones(q) {
    const viejas = lista(q.opciones, 6).map((o) => txt(o, 160)), limpia = (t) => t.trim().toLowerCase();
    const bien = q.bien != null ? txt(q.bien, 160) : typeof q.ok === "string" && !/^\d$/.test(q.ok) ? viejas.find((o) => limpia(o) === limpia(q.ok)) || "" : null;
    if (bien === null) return { o: viejas, ok: Number(q.ok) || 0 };
    if (!bien.trim()) return { o: [], ok: 0 };
    const mal = (q.mal != null ? (Array.isArray(q.mal) ? lista(q.mal, 5) : [q.mal]).map((o) => txt(o, 160)) : viejas).filter((o, i, t) => o.trim() && limpia(o) !== limpia(bien) && t.findIndex((x) => limpia(x) === limpia(o)) === i);
    const peso = (t) => { let h = 7; for (const c of txt(q.p, 300) + t) h = (h * 31 + c.charCodeAt(0)) % 9973; return h + (AL_FINAL.test(t) ? 1e5 : 0); };   // siempre el mismo orden para la misma pregunta
    const o = [bien, ...mal].sort((a, b) => peso(a) - peso(b));
    return { o, ok: o.indexOf(bien) };
  }
  // Repaso está solo en la PC (repaso.js): en el celular no se ofrece.
  const alRepaso = (titulo, T) => { if (typeof guardarParaRepasar === "undefined") return null; const b = boton("Guardar para repasar", () => guardarParaRepasar(txt(titulo, 60), T, b), { ico: "libro", clase: "btn chico" }); return el("div", { className: "a-repaso" }, b); };
  function quiz(d) {
    const P = lista(d.preguntas, 20).map((q) => ({ p: txt(q.p, 300), ...opciones(q), porque: txt(q.porque, 300) })).filter((q) => q.p && q.o.length > 1 && q.ok < q.o.length);
    if (!P.length) throw new Error("sin preguntas");
    const cuerpo = el("div", { className: "quiz" }), barra = el("div", { className: "quiz-avance" }, P.map(() => el("i")));
    let i = 0, bien = 0;
    const pregunta = () => {
      const q = P[i], pie = el("div", { className: "quiz-pie" });
      const ops = q.o.map((o, k) => el("button", { type: "button", className: "quiz-op", onclick: () => {
        ops.forEach((b, j) => { b.disabled = true; if (j === q.ok) { b.classList.add("ok"); b.append(icono("tilde", 17)); } else if (j === k) { b.classList.add("no"); b.append(icono("cerrar", 17)); } });
        const acerto = k === q.ok;
        bien += acerto; barra.children[i].className = acerto ? "ok" : "no";
        pie.append(el("p", {}, el("b", { textContent: acerto ? "¡Bien! " : "Casi. " }), q.porque), boton(i + 1 < P.length ? "Siguiente" : "Ver cómo me fue", () => { i++; i < P.length ? pregunta() : final(); }, { clase: "btn primario" }));
        $("button", pie).focus({ preventScroll: true });
      } }, el("em", { textContent: "ABCDEF"[k] }), el("span", { textContent: o })));
      cuerpo.replaceChildren(el("small", { className: "tenue", textContent: `Pregunta ${i + 1} de ${P.length}` }), el("h4", { textContent: q.p }), el("div", { className: "quiz-ops" }, ops), pie);
    };
    const final = () => {
      const k = bien / P.length, C = 2 * Math.PI * 42;
      cuerpo.replaceChildren(el("div", { className: "quiz-final" }, sv("svg", { viewBox: "0 0 100 100" }, sv("circle", { cx: 50, cy: 50, r: 42, class: "aro" }), sv("circle", { cx: 50, cy: 50, r: 42, class: "aro lleno", "stroke-dasharray": `${k * C} ${C}`, transform: "rotate(-90 50 50)" })),
        el("div", {}, el("h4", { textContent: `${bien} de ${P.length}` }), el("p", { className: "tenue", textContent: k === 1 ? "¡Perfecto! Lo tenés dominado." : k >= 0.6 ? "Muy bien. Una vuelta más y lo tenés." : "Repasalo y probá otra vez: de eso se trata." }), boton("Otra vez", () => { i = bien = 0; [...barra.children].forEach((b) => (b.className = "")); pregunta(); }, { ico: "rehacer", clase: "btn chico" }))));
    };
    pregunta();
    return caja("v-quiz", txt(d.titulo, 90) || "Ponete a prueba", barra, cuerpo, alRepaso(d.titulo, P.map((q) => [q.p, q.o[q.ok]])));
  }
  function tarjetas(d) {
    const T = lista(d.tarjetas, 40).map((t) => (Array.isArray(t) ? [txt(t[0]), txt(t[1], 400)] : [txt(t?.frente ?? t?.p), txt(t?.dorso ?? t?.r, 400)])).filter(([a, b]) => a && b);
    if (!T.length) throw new Error("sin tarjetas");
    let i = 0;
    const frente = el("div", { className: "cara" }), dorso = el("div", { className: "cara dorso" }), cual = el("small", { className: "tenue" });
    const carta = el("button", { type: "button", className: "carta", onclick: () => carta.classList.toggle("vuelta"), onkeydown: (e) => { if (e.key === "ArrowRight") ir(1); else if (e.key === "ArrowLeft") ir(-1); } }, el("span", { className: "carta-hoja" }, frente, dorso));
    const poner = () => { frente.replaceChildren(el("b", { textContent: T[i][0] }), el("small", { textContent: "Tocá para ver la respuesta" })); dorso.replaceChildren(el("p", { textContent: T[i][1] })); cual.textContent = `${i + 1} de ${T.length}`; };
    const ir = (p) => { carta.classList.remove("vuelta"); i = (i + p + T.length) % T.length; setTimeout(poner, 140); };
    poner();
    return caja("v-tarjetas", txt(d.titulo, 90) || "Tarjetas para estudiar", carta, el("div", { className: "carta-pie" }, botonIcono("volver", "Anterior", () => ir(-1)), cual, botonIcono("adelante", "Siguiente", () => ir(1))), alRepaso(d.titulo, T));
  }

  // ---------------------------------------------------------------- explicar
  const par = (p) => (Array.isArray(p) ? [txt(p[0], 90), txt(p[1], 400)] : typeof p === "string" ? [txt(p), ""] : [txt(p?.titulo ?? p?.fecha, 90), txt(p?.detalle ?? p?.texto, 400)]);
  function pasos(d) {
    const P = lista(d.pasos, 20).map(par).filter(([a]) => a);
    if (!P.length) throw new Error("sin pasos");
    return caja("v-pasos", txt(d.titulo, 90), el("ol", { className: "pasos" }, P.map(([a, b], i) => { const li = el("li", {}, el("button", { type: "button", title: "Marcar como hecho", "aria-pressed": "false", onclick: (e) => { const s = li.classList.toggle("hecho"); e.currentTarget.setAttribute("aria-pressed", String(s)); } }, el("i", { textContent: i + 1 }), icono("tilde", 15)), el("div", {}, el("b", { textContent: a }), b ? el("p", { textContent: b }) : null)); return li; })));
  }
  function linea(d) {
    const H = lista(d.hitos || d.pasos, 24).map(par).filter(([a]) => a);
    if (!H.length) throw new Error("sin fechas");
    return caja("v-linea", txt(d.titulo, 90), el("ol", { className: "linea-tiempo" }, H.map(([a, b]) => el("li", {}, el("b", { textContent: a }), el("p", { textContent: b })))));
  }
  function comparar(d) {
    const O = lista(d.opciones, 4).map((o) => ({ n: txt(o?.nombre || o?.name || o?.titulo || o?.opcion, 60), b: lista(o?.bien, 8).map((t) => txt(t)), m: lista(o?.mal, 8).map((t) => txt(t)) })).filter((o) => o.n);
    if (!O.length) throw new Error("sin opciones");
    const l = (t, ico, c) => el("li", { className: c }, icono(ico, 16), el("span", { textContent: t }));
    return caja("v-comparar", txt(d.titulo, 90), el("div", { className: "comparar" }, O.map((o) => el("article", {}, el("h4", { textContent: o.n }), el("ul", {}, o.b.map((t) => l(t, "tilde", "a-favor")), o.m.map((t) => l(t, "menos", "en-contra")))))));
  }
  function mapa(d) {
    const R = lista(d.ramas, 8).map((r) => (Array.isArray(r) ? [txt(r[0], 60), lista(r[1], 6).map((t) => txt(t, 80))] : [txt(r?.nombre, 60), lista(r?.ideas, 6).map((t) => txt(t, 80))])).filter(([a]) => a);
    if (!R.length) throw new Error("sin ramas");
    const hilos = sv("svg", { class: "mapa-hilos", "aria-hidden": "true" }), centro = el("div", { className: "mapa-centro", textContent: txt(d.centro, 60) || "Idea" }), ramas = [];
    const lado = (c, rs) => el("div", { className: `mapa-lado ${c}` }, rs.map(([a, ideas]) => { const t = el("b", { textContent: a }); ramas.push([t, c]); return el("div", { className: "mapa-rama" }, t, ideas.length ? el("ul", {}, ideas.map((x) => el("li", { textContent: x }))) : null); }));
    const m = Math.ceil(R.length / 2), raiz = el("div", { className: "mapa" }, hilos, lado("izq", R.slice(m)), centro, lado("der", R.slice(0, m)));
    new ResizeObserver(() => {
      const r = raiz.getBoundingClientRect(), c = centro.getBoundingClientRect();
      if (!r.width) return;
      hilos.setAttribute("viewBox", `0 0 ${r.width} ${r.height}`);
      hilos.replaceChildren(...ramas.map(([t, l]) => { const b = t.getBoundingClientRect(), izq = l === "izq", x1 = (izq ? c.left : c.right) - r.left, y1 = c.top + c.height / 2 - r.top, x2 = (izq ? b.right : b.left) - r.left, y2 = b.top + b.height / 2 - r.top, mx = (x1 + x2) / 2; return Math.abs(x2 - x1) < 6 || (izq ? x2 > x1 : x2 < x1) ? sv("path", {}) : sv("path", { d: `M${x1} ${y1}C${mx} ${y1} ${mx} ${y2} ${x2} ${y2}` }); }));
    }).observe(raiz);
    return caja("v-mapa", txt(d.titulo, 90), raiz);
  }

  // Una lámina: la IA dice qué partes hay y qué pasa en cada una; dónde va cada cosa lo decide Timai, así nunca se pisan.
  const FIGURAS = { sol: "☀️", luna: "🌙", tierra: "🌍", estrella: "⭐", nube: "☁️", lluvia: "🌧️", nieve: "❄️", viento: "🌬️", rayo: "⚡", fuego: "🔥", gota: "💧", vapor: "♨️", hielo: "🧊", mar: "🌊", montaña: "⛰️", volcan: "🌋", rio: "🏞️", arbol: "🌳", planta: "🌱", flor: "🌸", hoja: "🍃", otoño: "🍂", semilla: "🌰", fruta: "🍎", trigo: "🌾", hongo: "🍄", vaca: "🐄", pez: "🐟", pajaro: "🐦", abeja: "🐝", mariposa: "🦋", oruga: "🐛", huevo: "🥚", rana: "🐸", conejo: "🐇", leon: "🦁", persona: "🧑", bebe: "👶", familia: "👪", corazon: "🫀", cerebro: "🧠", pulmon: "🫁", hueso: "🦴", ojo: "👁️", sangre: "🩸", diente: "🦷", celula: "🦠", adn: "🧬", atomo: "⚛️", iman: "🧲", pila: "🔋", lampara: "💡", enchufe: "🔌", engranaje: "⚙️", auto: "🚗", avion: "✈️", cohete: "🚀", barco: "⛵", camion: "🚚", fabrica: "🏭", casa: "🏠", ciudad: "🏙️", escuela: "🏫", tienda: "🏪", dinero: "💵", paquete: "📦", carta: "✉️", celular: "📱", computadora: "💻", servidor: "🗄️", antena: "📡", internet: "🌐", candado: "🔒", llave: "🔑", libro: "📖", lapiz: "✏️", reloj: "⏰", calendario: "📅", corona: "👑", espada: "⚔️", bandera: "🚩", voto: "🗳️", ley: "⚖️", comida: "🍽️", pan: "🍞", leche: "🥛", basura: "🗑️", reciclar: "♻️", aire: "💨", burbujas: "🫧", calor: "🌡️", musica: "🎵", pelota: "⚽", lupa: "🔍" };
  const figura = (v) => FIGURAS[txt(v, 20).toLowerCase().normalize("NFD").replace(/[\u0300\u0301]/g, "").normalize("NFC")] || "";
  function lamina(d) {
    const P = lista(d.partes, 6).map((p) => ({ f: figura(p?.icono), n: txt(p?.nombre, 40).replace(/^./, (c) => c.toUpperCase()), t: txt(p?.detalle, 220) })).filter((p) => p.n);
    if (P.length < 2) throw new Error("sin partes");
    const forma = ["ciclo", "camino", "partes"].includes(d.forma) ? d.forma : "partes", N = P.length, recto = forma === "camino", id = `fl${Math.random().toString(36).slice(2, 8)}`;
    const letra = (x, y, t, at = {}) => { const e = sv("text", { x, y, "text-anchor": "middle", ...at }); e.textContent = t; return e; };
    // El nombre, en uno o dos renglones; `arriba` crece para arriba
    const rotulo = (x, y, t, arriba, clase = "nombre") => { const r = [""]; for (const w of t.split(" ")) { if (r[0] && (r.at(-1) + " " + w).length > 15 && r.length < 2) r.push(w); else r[r.length - 1] = (r.at(-1) + " " + w).trim(); } return r.map((l, i) => letra(x, y + (arriba ? i - r.length + 1 : i) * 17, l, { class: clase })); };
    const nudo = (x, y, r, p, i) => [sv("circle", { cx: x, cy: y, r, class: "nudo" }), p.f ? letra(x, y + r * 0.36, p.f, { class: "figura", "font-size": r }) : letra(x, y + r * 0.27, String(i + 1), { class: "numero", "font-size": r * 0.8 }), p.f && i != null ? sv("circle", { cx: x - r * 0.74, cy: y - r * 0.74, r: 10, class: "chapa" }) : null, p.f && i != null ? letra(x - r * 0.74, y - r * 0.74 + 4.5, String(i + 1), { class: "en-chapa" }) : null].filter(Boolean);
    const punta = sv("defs", {}, sv("marker", { id, viewBox: "0 0 10 10", refX: 7, refY: 5, markerWidth: 5, markerHeight: 5, orient: "auto-start-reverse" }, sv("path", { d: "M0 0L10 5L0 10z", class: "punta" })));
    let svg;
    if (recto) {
      const fila = N > 3 ? Math.ceil(N / 2) : N, W = 400, paso = W / fila, alto = 138, H = alto * Math.ceil(N / fila) - 8, X = (i) => { const c = i % fila; return paso * ((i < fila ? c : fila - 1 - c) + 0.5); }, Y = (i) => 48 + alto * Math.floor(i / fila);   // la segunda fila vuelve, como un camino
      svg = sv("svg", { viewBox: `0 0 ${W} ${H}` }, punta);
      for (let i = 0; i + 1 < N; i++) { const a = X(i), b = X(i + 1), y = Y(i), s = Math.sign(b - a); svg.append(sv("path", { d: s ? `M${a + s * 42} ${y}H${b - s * 42}` : `M${a} ${y + 80}V${Y(i + 1) - 42}`, class: "flecha", "marker-end": `url(#${id})` })); }
      P.forEach((p, i) => svg.append(...nudo(X(i), Y(i), 34, p, i), ...rotulo(X(i), Y(i) + 54, p.n)));
    } else {
      const cx = 200, cy = 200, rx = 138, ry = 132, ang = (i) => -Math.PI / 2 + (i * 2 * Math.PI) / N, en = (a, k = 1) => [cx + Math.cos(a) * rx * k, cy + Math.sin(a) * ry * k].map((v) => v.toFixed(1)).join(" ");
      svg = sv("svg", { viewBox: "0 0 400 404" }, punta);
      const c = { f: figura(d.centro?.icono), n: txt(d.centro?.nombre, 40) }, hay = c.f || c.n;
      for (let i = 0; i < N; i++) {
        const a = ang(i), m = Math.PI / N, l = N > 5 ? 0.3 : N > 4 ? 0.3 : 0.4, k = N > 5 ? 0.79 : N > 4 ? 0.9 : 1;   // con muchas, las flechas van por adentro y no pisan los nombres
        svg.append(forma === "ciclo" ? sv("path", { d: `M${en(a + m - m * l, k)}A${rx * k} ${ry * k} 0 0 1 ${en(a + m + m * l, k)}`, class: "flecha", "marker-end": `url(#${id})` }) : sv("path", { d: `M${en(a, hay ? 0.3 : 0)}L${en(a, 0.7)}`, class: "rayo" }));
      }
      if (hay) svg.append(...(c.f ? nudo(cx, cy - 8, 32, c, null) : []), ...rotulo(cx, c.f ? cy + 42 : cy + 4, c.n, false, "nombre centro"));
      P.forEach((p, i) => { const s = Math.sin(ang(i)), x = cx + Math.cos(ang(i)) * rx, y = cy + s * ry; svg.append(...nudo(x, y, 32, p, i), ...(s < 0.01 ? rotulo(x, y - 42, p.n, true) : rotulo(x, y + 51, p.n))); });
    }
    svg.setAttribute("role", "img"); svg.setAttribute("aria-label", `${txt(d.titulo, 90)}. ${P.map((p, i) => `${i + 1}: ${p.n}`).join(", ")}`);
    return caja("v-lamina", txt(d.titulo, 90) || "Lámina", el("div", { className: "dib" }, svg, P.some((p) => p.t) ? el("ol", {}, P.map((p) => el("li", {}, el("b", { textContent: p.n }), p.t ? el("p", { textContent: p.t }) : null))) : null));
  }

  const TIPOS = { pieza: (d) => tarjetaPieza(d), lamina, grafico, quiz, tarjetas, pasos, linea, comparar, mapa };
  return {
    // Devuelve el bloque dibujado, o null si los datos no sirven (se muestra como código).
    pintar(crudo) {
      const r = [];
      const trozos = crudo.trim().startsWith("{") && !/\}\s*\n\s*\{/.test(crudo) ? [crudo] : crudo.trim().split(/\n(?=\s*\{\s*"tipo")/);
      for (const t of trozos) try { const d = JSON.parse(t.trim().replace(/,\s*([}\]])/g, "$1")); r.push(TIPOS[d.tipo](d)); } catch (e) { return null; }
      return r.length ? el("div", { className: "visuales" }, r) : null;
    },
    es: (codigo) => /^\s*\[?\s*\{\s*"tipo"\s*:\s*"(?:grafico|quiz|tarjetas|pasos|linea|comparar|mapa|lamina|pieza)"/.test(codigo),   // a veces la IA le pone «json» en vez de «visual»
    haciendo: () => el("div", { className: "visual haciendo", role: "status" }, el("i"), el("i"), el("i"), el("small", { textContent: "Dibujando…" })),
  };
})();
