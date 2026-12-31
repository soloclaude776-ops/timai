"use strict";
// Tarjetas para estudiar (timaitec.com/tarjetas-para-estudiar). Todo pasa en el navegador. La lista se lee igual que en Repaso, la sección de Timai Desktop.
(function () {
  const raiz = document.querySelector("[data-tarjetas]");
  if (!raiz) return;
  const el = (t, p, ...h) => { const e = Object.assign(document.createElement(t), p || {}); e.append(...h.filter((x) => x != null)); return e; };
  const $ = (s) => raiz.querySelector(s), aviso = (t) => { $(".g-aviso").textContent = t; }, TOPE = 200;
  const boton = (texto, hacer, principal) => el("button", { type: "button", className: `boton${principal ? " principal" : ""}`, textContent: texto, onclick: hacer });
  const mezclar = (l) => { const r = [...l]; for (let i = r.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [r[i], r[j]] = [r[j], r[i]]; } return r; };

  // ---- leer la lista
  const VINETA = /^\s*(?:[-•*·]|\(?\d{1,3}[.)](?=\s))\s*/, PREGUNTA = /^\s*(?:p|preg(?:unta)?|q|frente)\s*(?:\d+\s*)?[:.)]\s*/i, RESPUESTA = /^\s*(?:r|resp(?:uesta)?|a|dorso)\s*(?:\d+\s*)?[:.)]\s*/i;
  const PARTES = [/^(.+?)\s*\t+\s*(.+)$/, /^(.+?)\s*(?:=>|->|→|⇒)\s*(.+)$/, /^(.+?\?)\s*[-–—:]?\s*(\S.*)$/, /^(.+?)\s+=\s+(.+)$/, /^(.+?)\s*;\s*(.+)$/, /^(.+?)\s+[-–—]\s+(.+)$/, /^(.+?):\s+(.+)$/, /^(.+?)\s*=\s*(.+)$/];
  function leer(texto) {
    const L = String(texto).slice(0, 60000).split(/\r?\n/).map((x) => x.slice(0, 1000).trim()), T = [], sueltos = [];
    const sumar = (p, r) => { p = p.trim().slice(0, 300); r = r.trim().slice(0, 600); if (p && r && T.length < TOPE && !T.some((t) => t[0] === p && t[1] === r)) T.push([p, r]); };
    if (L.some((x) => RESPUESTA.test(x)) && L.some((x) => PREGUNTA.test(x))) {
      let p = "", r = "";
      for (const x of [...L, "P: "]) {
        if (PREGUNTA.test(x)) { if (p && r) sumar(p, r); else if (p) sueltos.push(p); p = x.replace(PREGUNTA, ""); r = ""; }
        else if (RESPUESTA.test(x) && p) r = `${r} ${x.replace(RESPUESTA, "")}`.trim();
        else if (x && r) r += ` ${x}`;
        else if (x && p) p += ` ${x}`;
      }
      return { T, sueltos };
    }
    let espera = "";
    for (let x of L) {
      if (!x) continue;
      x = x.replace(VINETA, "") || x;
      if (espera) { sumar(espera, x); espera = ""; continue; }
      if (x.endsWith("?")) { espera = x; continue; }
      const m = PARTES.map((c) => c.exec(x)).find((y) => y && y[1].trim() && y[2].trim());
      if (m) sumar(m[1], m[2]); else sueltos.push(x);
    }
    if (espera) sueltos.push(espera);
    return { T, sueltos };
  }
  const llano = (t) => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^\p{L}\d]+/gu, " ").trim();

  // ---- el enlace para compartir: las tarjetas van adentro, después del #, y esa parte no se le manda al servidor
  const pasar = async (bytes, por) => new Uint8Array(await new Response(new Blob([bytes]).stream().pipeThrough(por)).arrayBuffer());
  const aTexto = (b) => btoa(Array.from(b, (x) => String.fromCharCode(x)).join("")).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  const aBytes = (t) => Uint8Array.from(atob(t.replace(/-/g, "+").replace(/_/g, "/")), (c) => c.charCodeAt(0));
  const renglones = (T) => T.map(([p, r]) => `${p}\t${r}`.replace(/\n/g, " ")).join("\n");
  async function guardarEnlace(nombre, T) {
    const b = new TextEncoder().encode(`${nombre}\n${renglones(T)}`);
    return typeof CompressionStream === "undefined" ? `#t=0${aTexto(b)}` : `#t=1${aTexto(await pasar(b, new CompressionStream("deflate-raw")))}`;
  }
  async function abrirEnlace(h) {
    const m = /^#t=([01])([\w-]{1,16000})$/.exec(h); if (!m) return null;
    let b = aBytes(m[2]);
    if (m[1] === "1") {   // se lee de a poco: un enlace tramposo no puede inflarse sin límite
      const l = new Blob([b]).stream().pipeThrough(new DecompressionStream("deflate-raw")).getReader(), partes = []; let n = 0;
      for (;;) { const { done, value } = await l.read(); if (done) break; n += value.length; if (n > 200000) { l.cancel(); throw new Error("grande"); } partes.push(value); }
      b = new Uint8Array(await new Blob(partes).arrayBuffer());
    }
    const [nombre, ...resto] = new TextDecoder().decode(b).split("\n"), T = [];
    for (const x of resto.slice(0, TOPE)) { const [p, r] = x.split("\t"); if (p?.trim() && r?.trim()) T.push([p.slice(0, 300), r.slice(0, 600)]); }
    return T.length ? { nombre: nombre.slice(0, 60), T } : null;
  }

  // ---- escribir
  const tablas = [6, 7, 8, 9].flatMap((a) => [2, 3, 4, 5, 6, 7, 8, 9].map((b) => `${a} × ${b} = ${a * b}`)).join("\n");
  const EJEMPLOS = [["Inglés", "Inglés: la cocina", "cuchara = spoon\ntenedor = fork\ncuchillo = knife\nplato = plate\nolla = pot\nhorno = oven\nheladera = fridge\nvaso = glass"],
    ["Tablas", "Tablas del 6 al 9", tablas],
    ["Capitales", "Capitales de América del Sur", "Uruguay: Montevideo\nArgentina: Buenos Aires\nBrasil: Brasilia\nParaguay: Asunción\nChile: Santiago\nPerú: Lima\nEcuador: Quito\nColombia: Bogotá\nVenezuela: Caracas\nGuyana: Georgetown\nSurinam: Paramaribo"]];
  const LLAVE = "timai_tarjetas", nombre = el("input", { maxLength: 60, placeholder: "Historia, para el jueves", autocomplete: "off" }), texto = el("textarea", { rows: 11, spellcheck: false, placeholder: "perro = dog\n1811: Batalla de Las Piedras\n¿Quién escribió Ariel? José Enrique Rodó" });
  const cuenta = el("p", { className: "nota", role: "status" }), escena = $(".t-escena"); let T = [];
  const guardar = () => { try { texto.value.trim() ? localStorage.setItem(LLAVE, JSON.stringify([nombre.value, texto.value])) : localStorage.removeItem(LLAVE); } catch (e) {} };
  const pintar = () => {
    const r = leer(texto.value); T = r.T; aviso("");
    cuenta.textContent = `${T.length === 1 ? "1 tarjeta" : `${T.length} tarjetas`}${r.sueltos.length ? `. Sin respuesta: «${r.sueltos[0].slice(0, 50)}»${r.sueltos.length > 1 ? ` y ${r.sueltos.length - 1} más` : ""}` : ""}${T.length === TOPE ? ". Hasta acá entran" : ""}.`;
    portada();
  };
  const poner = (n, t) => { nombre.value = n; texto.value = t; pintar(); };
  const campo = (t, c, ayuda) => el("label", { className: "g-campo" }, el("span", { textContent: t }), c, ayuda ? el("small", { textContent: ayuda }) : null);
  nombre.oninput = guardar; texto.oninput = () => { pintar(); guardar(); };
  $(".g-elegir").append(...EJEMPLOS.map(([b, n, t]) => el("button", { type: "button", textContent: b, onclick: () => { if (texto.value.trim() && !EJEMPLOS.some((x) => x[2] === texto.value) && !confirm("¿Cambiar tu lista por el ejemplo?")) return; poner(n, t); } })), el("button", { type: "button", textContent: "Vacío", onclick: () => { if (texto.value.trim() && !EJEMPLOS.some((x) => x[2] === texto.value) && !confirm("¿Borrar tu lista?")) return; poner("", ""); guardar(); texto.focus(); } }));
  $(".g-datos").append(campo("Tema", nombre), campo("Una por renglón: la pregunta, un signo y la respuesta", texto, "Sirve con =, :, – o dos columnas copiadas de una planilla."), cuenta);

  // ---- la tarjeta de la derecha
  let tecla = null;
  addEventListener("keydown", (e) => { if (tecla && !e.ctrlKey && !e.altKey && !e.metaKey && !/^(?:INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName)) tecla(e); });
  const cara = (chico, grande) => el("div", { className: "t-cara" }, el("small", { textContent: chico }), el("b", { textContent: grande }));
  const mostrar = (...h) => { tecla = null; escena.replaceChildren(...h.filter(Boolean)); };
  const avance = (i, n) => { const b = el("i"); b.style.width = `${100 * i / n}%`; return el("div", { className: "t-avance" }, b); };
  function portada() {
    if (!T.length) return mostrar(cara("", "Escribí o pegá tu lista"));
    const p = boton("Ponerme a prueba", () => prueba()); p.disabled = T.length < 2;
    mostrar(cara(`${T.length} ${T.length === 1 ? "tarjeta" : "tarjetas"}`, nombre.value || T[0][0]), el("div", { className: "acciones" }, boton("Repasar", () => repasar(T), true), p));
  }
  function repasar(lista) {
    const cola = mezclar(lista).map((t) => ({ t })), total = cola.length, mal = new Map(); let hechas = 0;
    const sigue = () => {
      if (!cola.length) return final(`Sabías ${total - mal.size} de ${total}`, [...mal.values()], () => repasar(lista));
      const { t, otra } = cola[0], c = el("button", { type: "button", className: "t-carta" }, cara("Pensala y tocá para ver", t[0])), pie = el("div", { className: "acciones" });
      const ver = () => {
        c.replaceChildren(cara(t[0], t[1])); c.classList.add("vista"); c.onclick = null;
        const nota = (sabia) => { cola.shift(); if (sabia) hechas++; else { mal.set(t[0] + t[1], t); cola.splice(Math.min(3, cola.length), 0, { t, otra: true }); } sigue(); };
        const si = boton("La sabía", () => nota(true), true); pie.replaceChildren(boton("No la sabía", () => nota(false)), si);
        tecla = (e) => { if (e.key === "1") nota(false); else if (e.key === "2") nota(true); };
      };
      c.onclick = ver; mostrar(avance(hechas, total), c, pie); pie.append(boton("Ver la respuesta", ver, true)); c.focus({ preventScroll: true });
      if (otra) $(".t-cara small").textContent = "Otra vez: ¿ahora te acordás?";
    };
    sigue();
  }
  function prueba() {
    const Q = mezclar(T).slice(0, 15), mal = []; let i = 0, bien = 0;
    const sigue = () => {
      if (i === Q.length) return final(`${bien} de ${Q.length}`, mal, prueba);
      const t = Q[i], distintas = [...new Map(T.filter((x) => llano(x[1]) !== llano(t[1])).map((x) => [llano(x[1]), x[1]])).values()], ops = mezclar([t[1], ...mezclar(distintas).slice(0, 3)]), pie = el("div", { className: "acciones" });
      const B = ops.map((o) => el("button", { type: "button", className: "t-op", textContent: o, onclick: () => {
        const si = o === t[1]; if (si) bien++; else mal.push(t); i++; tecla = null;
        B.forEach((b, k) => { b.disabled = true; if (ops[k] === t[1]) b.classList.add("bien"); else if (ops[k] === o) b.classList.add("mal"); });
        const s = boton(i < Q.length ? "Siguiente" : "Ver cómo me fue", sigue, true); pie.append(el("p", { textContent: si ? "¡Bien!" : "No era esa." }), s); s.focus({ preventScroll: true });
      } }));
      mostrar(avance(i, Q.length), cara(`Pregunta ${i + 1} de ${Q.length}`, t[0]), el("div", { className: "t-ops" }, ...B), pie);
      tecla = (e) => { const k = Number(e.key) - 1; if (B[k]) { e.preventDefault(); B[k].click(); } };
    };
    sigue();
  }
  function final(titulo, mal, otra) {
    mostrar(cara(mal.length ? "Dales una vuelta a estas" : "¡Las sabías todas!", titulo), mal.length ? el("dl", { className: "t-mal" }, ...mal.map(([p, r]) => el("div", {}, el("dt", { textContent: p }), el("dd", { textContent: r })))) : null,
      el("div", { className: "acciones" }, mal.length ? boton("Practicar esas", () => repasar(mal), true) : null, boton("De nuevo", otra), boton("Volver", portada)));
  }

  // ---- imprimir y compartir
  $(".g-imprimir").onclick = () => {
    if (!T.length) return aviso("Primero escribí tu lista.");
    document.getElementById("g-hoja")?.remove();
    const m = el("iframe", { id: "g-hoja", title: "Hoja para imprimir" }); m.style.cssText = "position:fixed;left:-9999px;top:0;width:794px;height:1123px;border:0"; document.body.append(m);
    const d = m.contentDocument; d.head.append(Object.assign(d.createElement("style"), { textContent: "@page{size:A4;margin:10mm}body{margin:0;font:16px/1.4 sans-serif;color:#000}p{margin:0 0 6px;font-size:12px}.t{display:grid;grid-template-columns:1fr 1fr;border:1px dashed #888;margin-bottom:-1px;min-height:42mm;break-inside:avoid}.t div{display:grid;place-items:center;text-align:center;padding:10px;overflow-wrap:anywhere}.t div:first-child{border-right:1px dotted #aaa;font-weight:700}" }));
    d.body.append(el("p", { textContent: `${nombre.value ? `${nombre.value}. ` : ""}Cortá por la raya y doblá al medio. Hecho gratis en timaitec.com` }), ...T.map(([p, r]) => el("div", { className: "t" }, el("div", { textContent: p }), el("div", { textContent: r }))));
    setTimeout(() => { m.contentWindow.focus(); m.contentWindow.print(); }, 60);
  };
  $(".t-compartir").onclick = async () => {
    if (!T.length) return aviso("Primero escribí tu lista.");
    const u = location.origin + location.pathname + await guardarEnlace(nombre.value.replace(/\n/g, " "), T);
    if (u.length > 7500) return aviso("Son demasiadas para un enlace. Compartí menos tarjetas o imprimilas.");
    if (navigator.share && matchMedia("(pointer: coarse)").matches) { try { await navigator.share({ title: nombre.value || "Tarjetas para estudiar", url: u }); return; } catch (e) { if (e.name === "AbortError") return; } }
    try { await navigator.clipboard.writeText(u); aviso("Enlace copiado. Quien lo abra ve estas tarjetas."); } catch (e) { const c = el("input", { value: u, readOnly: true, className: "t-enlace" }); $(".g-aviso").replaceChildren("Copiá este enlace: ", c); c.select(); }
  };

  const empezar = () => { let v = null; try { v = JSON.parse(localStorage.getItem(LLAVE)); } catch (e) {} if (Array.isArray(v) && typeof v[1] === "string" && v[1]) poner(String(v[0] || ""), v[1]); else poner(EJEMPLOS[0][1], EJEMPLOS[0][2]); };
  // Las que llegan por enlace no pisan la lista propia: se guardan recién si las cambiás.
  const llegar = async () => {
    let d = null; try { d = await abrirEnlace(location.hash); } catch (e) {}
    if (d) { raiz.classList.add("t-llego"); poner(d.nombre, d.T.map(([p, r]) => `${p}\t${r}`).join("\n")); aviso("Te compartieron estas tarjetas."); } else { empezar(); if (location.hash.startsWith("#t=")) aviso("Ese enlace llegó cortado. Pedí que te lo manden de nuevo."); }
  };
  addEventListener("hashchange", () => { if (location.hash.startsWith("#t=")) llegar(); });
  raiz.leerLista = leer;
  llegar();
})();
