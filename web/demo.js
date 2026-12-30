"use strict";
// /demo: el modo Empresa de Timai Desktop, para probarlo sin instalar nada. Todo queda en esta página: no se guarda ni se manda.
// Con /demo#n=Panadería%20Sol&r=panaderia aparece con el nombre del negocio (lo que va después del # no llega al servidor).
(function () {
  const raiz = document.getElementById("demo");
  if (!raiz) return;
  const $ = (s) => raiz.querySelector(s), el = (t, p, ...h) => { const e = Object.assign(document.createElement(t), p || {}); e.append(...h.filter((x) => x != null)); return e; };
  const plata = (n) => (n < 0 ? "−$ " : "$ ") + Math.abs(Math.round(n)).toLocaleString("es-UY"), llano = (t) => t.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
  const RUBROS = {
    panaderia: { t: "Panadería o cocina", p: [["Alfajor", 60], ["Torta de chocolate", 890], ["Bizcochos (kilo)", 420]], f: ["vendí 6 alfajores", "gasté 900 en harina", "le vendí una torta de chocolate a Ana, fiado", "pedido de Bruno: 12 alfajores para el viernes"], c: ["Rosario", "2 tortas de chocolate"] },
    peluqueria: { t: "Peluquería o estética", p: [["Corte", 450], ["Color", 1600], ["Barba", 300]], f: ["cobré 3 cortes", "turno de Carla mañana a las 10", "gasté 1200 en tinta", "le hice un color a Lucía, fiado"], c: ["Marta", "un color"] },
    ferreteria: { t: "Ferretería", p: [["Candado", 380], ["Lata de pintura", 1450], ["Caja de tornillos", 120]], f: ["vendí 5 cajas de tornillos", "vendí 2 latas de pintura", "gasté 3500 en mercadería", "le vendí un candado a Jorge, fiado"], c: ["Raúl", "3 latas de pintura"] },
    ropa: { t: "Tienda de ropa", p: [["Remera", 690], ["Jean", 1890], ["Medias", 180]], f: ["vendí 2 remeras", "vendí un jean a Sofía, fiado", "gasté 800 en bolsas", "pedido de Inés: 4 medias para el lunes"], c: ["Paula", "2 jeans"] },
    taller: { t: "Taller o servicios", p: [["Cambio de aceite", 1800], ["Frenos", 4200], ["Revisión", 900]], f: ["cobré una revisión", "turno de Diego el jueves a las 9", "gasté 2600 en repuestos", "le hice los frenos a Martín, fiado"], c: ["Andrés", "un cambio de aceite"] },
  };
  const q = new URLSearchParams(location.hash.slice(1)), nombre = (q.get("n") || "").replace(/[<>]/g, "").trim().slice(0, 40);
  let R = Object.keys(RUBROS).includes(q.get("r")) ? q.get("r") : "panaderia", E;
  const vacio = () => ({ ventas: 0, gastos: 0, cobrar: {}, agenda: [], cuenta: 0, dias: [0.45, 0.7, 0.55, 0.9, 0.62, 1].map((k) => k * RUBROS[R].p[1][1] * 3) });

  const NUM = { un: 1, una: 1, unos: 2, unas: 2, los: 1, las: 1, dos: 2, tres: 3, cuatro: 4, cinco: 5, seis: 6, media: 6, diez: 10, doce: 12, docena: 12 };
  function producto(t) {
    const p = llano(t).replace(/\bmedia docena( de)?\b/g, "6").replace(/\b(una )?docena( de)?\b/g, "12").replace(/\b(\d+) docenas( de)?\b/g, (_, n) => n * 12); let m = null;
    for (const [n, precio] of RUBROS[R].p) { const base = llano(n).replace(/\(.*/, "").trim(), clave = base.split(" ")[0].replace(/(?:es|s)$/, ""), x = p.match(new RegExp(`(?:(\\d+)|\\b(${Object.keys(NUM).join("|")}))?\\s*(?:cajas? de |latas? de |kilos? de )?\\b${clave}\\w*`)); if (x && (!m || x[0].length > m.l)) m = { n: n.replace(/ \(.*/, ""), precio, k: x[1] ? Number(x[1]) : NUM[x[2]] || 1, l: x[0].length }; }
    return m;
  }
  const persona = (t) => { const m = t.match(/\b(?:a|de)\s+([A-ZÁÉÍÓÚÑ][a-záéíóúñ]+(?:\s[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+)?)/); return m ? m[1] : ""; };
  const cuando = (t) => { const m = llano(t).match(/\b(hoy|manana|pasado manana|(?:el |para el )?(?:lunes|martes|miercoles|jueves|viernes|sabado|domingo))\b/), h = llano(t).match(/\ba las? (\d{1,2})(?::(\d\d))?/); return ((m ? m[1].replace("manana", "mañana").replace("miercoles", "miércoles").replace("sabado", "sábado").replace(/^para /, "") : "") + (h ? ` a las ${h[1]}${h[2] ? ":" + h[2] : ""}` : "")).trim(); };
  // Entiende las frases comunes, como la app (que entiende muchas más). Devuelve lo que contesta Timai.
  function entender(t) {
    const p = llano(t), pr = producto(t), quien = persona(t), monto = Number((p.replace(/\./g, "").match(/\d+/) || [])[0]) || 0;
    if (/\bturno\b/.test(p)) { const c = cuando(t); if (!c) return ["¿Para cuándo? Decime el día y la hora: «turno de Carla mañana a las 10»."]; E.agenda.push([`Turno${quien ? " de " + quien : ""}`, c]); return [`Agendado: ${quien || "turno"}, ${c}. Te aviso antes.`]; }
    if (/\bpedido\b/.test(p)) { const c = cuando(t); E.agenda.push([`${quien || "Pedido"}: ${pr ? pr.k + " × " + pr.n : t.split(":").pop().trim().slice(0, 40)}`, c || "sin fecha"]); return [`Pedido anotado${quien ? " para " + quien : ""}${c ? ", " + c : ""}${pr ? `. Son ${plata(pr.k * pr.precio)}` : ""}.`]; }
    if (/\b(?:gaste|pague|compre)\b/.test(p)) { if (!monto) return ["¿Cuánto gastaste? Por ejemplo: «gasté 900 en harina»."]; E.gastos += monto; const en = t.match(/\ben (.{2,30})$/i); return [`Anoté el gasto de ${plata(monto)}${en ? " en " + en[1] : ""}.`]; }
    if (/\bme debe[n]?\b|\bquien me debe\b/.test(p) && !monto) { const d = Object.entries(E.cobrar); return [d.length ? d.map(([a, b]) => `${a} te debe ${plata(b)}`).join(". ") + "." : "Nadie te debe nada."]; }
    if (/\bme pago\b|\bpago\b/.test(p)) { const k = Object.keys(E.cobrar).find((x) => p.includes(llano(x))); if (k) { const v = Math.min(monto || E.cobrar[k], E.cobrar[k]); E.cobrar[k] -= v; if (!E.cobrar[k]) delete E.cobrar[k]; E.ventas += v; return [`Listo: ${k} pagó ${plata(v)}${E.cobrar[k] ? `. Le quedan ${plata(E.cobrar[k])}` : " y quedó al día"}.`]; } }
    if (/\bcuanto\b|\bcomo vengo\b|\bgane\b/.test(p)) return [`Hoy vendiste ${plata(E.ventas)}, gastaste ${plata(E.gastos)} y te quedan ${plata(E.ventas - E.gastos)}.`];
    if (/\bvend|\bcobr|\bhice\b/.test(p) || pr) {
      if (!pr && !monto) return ["No conozco ese producto todavía. Probá con uno de tu lista de precios, o decime el monto: «vendí 500»."];
      const v = pr ? pr.k * pr.precio : monto, que = pr ? `${pr.k} × ${pr.n}` : "la venta"; E.cuenta++;
      if (/\bfiad|\bdebe\b|\bme queda debiendo\b/.test(p)) { const n = quien || "Cliente"; E.cobrar[n] = (E.cobrar[n] || 0) + v; return [`Anoté ${que}: ${n} te debe ${plata(E.cobrar[n])}. ¿Le escribo el recordatorio?`]; }
      E.ventas += v; return [`Anoté ${que}: ${plata(v)}.`];
    }
    return ["Acá entiendo ventas, gastos, fiado, pedidos y turnos. En la app también podés pedirme textos, posts, presupuestos y tu página."];
  }
  const contar = (b, a) => { const de = b._v || 0; b._v = a; if (matchMedia("(prefers-reduced-motion: reduce)").matches || de === a) { b.textContent = plata(a); return; } const t0 = performance.now(); (function paso(t) { if (b._v !== a) return; const k = Math.min(1, (t - t0) / 500); b.textContent = plata(de + (a - de) * (1 - (1 - k) ** 3)); if (k < 1) requestAnimationFrame(paso); })(t0); };
  function pintar() {
    contar($(".d-ventas"), E.ventas); contar($(".d-gastos"), E.gastos); contar($(".d-queda"), E.ventas - E.gastos);
    const D = Object.entries(E.cobrar); contar($(".d-deben"), D.reduce((s, [, v]) => s + v, 0));
    const top = Math.max(...E.dias, E.ventas, 1); $(".d-barras").replaceChildren(...[...E.dias, E.ventas].map((v, i) => { const b = el("i", { className: i === 6 ? "hoy" : "" }); b.style.height = Math.max(3, (v / top) * 100) + "%"; return b; }));
    $(".d-agenda").replaceChildren(...(E.agenda.length || D.length ? [...E.agenda.map(([a, b]) => el("li", {}, el("span", { textContent: a }), el("small", { textContent: b }))), ...D.map(([a, b]) => el("li", {}, el("span", { textContent: `${a} te debe` }), el("small", { textContent: plata(b) })))] : [el("li", { className: "tenue", textContent: "Los pedidos, los turnos y lo que te deben aparecen acá." })]));
  }
  const hilo = $(".d-hilo"), decir = (t, mio) => { const b = el("p", { className: mio ? "mio" : "", textContent: t }); hilo.append(b); while (hilo.children.length > 14) hilo.firstChild.remove(); hilo.scrollTop = hilo.scrollHeight; return b; };
  let ocupado = 0;
  function mandar(t) { t = t.trim(); if (!t) return; decir(t, true); const n = ++ocupado, r = decir("…"); setTimeout(() => { r.textContent = entender(t)[0]; hilo.scrollTop = hilo.scrollHeight; pintar(); if (n === ocupado) sugerir(); }, 380); }
  let usadas = new Set();
  function sugerir() { const F = [...RUBROS[R].f, "¿cuánto gané hoy?"]; $(".d-frases").replaceChildren(...F.filter((f) => !usadas.has(f)).slice(0, 3).map((f) => el("button", { type: "button", textContent: f, onclick: () => { usadas.add(f); mandar(f); } }))); }
  function empezar() {
    E = vacio(); usadas = new Set(); hilo.replaceChildren(); ocupado++;
    raiz.querySelectorAll(".d-rubros button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.r === R)));
    $(".d-precios").replaceChildren(...RUBROS[R].p.map(([n, p]) => el("span", {}, n + " ", el("b", { textContent: plata(p) }))));
    decir(nombre ? `Hola, soy Timai. Así te llevaría las cuentas de ${nombre}. Tocá una frase o escribí como hablás.` : "Hola, soy Timai. Contame qué vendiste, como se lo dirías a una persona.");
    sugerir(); pintar();
  }
  if (nombre) { document.querySelector(".demo-titulo").textContent = `${nombre}, con Timai`; $(".d-nombre").textContent = nombre; }
  $(".d-rubros").append(...Object.entries(RUBROS).map(([k, v]) => { const b = el("button", { type: "button", textContent: v.t, onclick: () => { R = k; empezar(); } }); b.dataset.r = k; return b; }));
  $("form").onsubmit = (e) => { e.preventDefault(); const c = $("form input"); mandar(c.value); c.value = ""; };
  empezar();
})();
