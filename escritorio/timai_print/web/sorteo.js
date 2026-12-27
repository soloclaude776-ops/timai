"use strict";
// Un sorteo de verdad: se anuncia, se elige al azar acá en la PC y se muestra quién ganó. La lista no sale de la PC.

const TOPE_SORTEO = 20000;
/** Uno por renglón, o separados por comas. «Ana x3» tiene tres chances; «1 al 100» son cien números. → {lista: [{nombre, veces}], repetidos, chances} */
function participantesDe(texto, unaVez = true) {
  const vistos = new Map(); let repetidos = 0, chances = 0;
  const sumar = (nombre, veces) => {
    const k = nombre.toLowerCase().replace(/^@/, "").normalize("NFD").replace(/[\u0300-\u036f]/g, "");
    if (!k || chances >= TOPE_SORTEO) return;
    const ya = vistos.get(k); veces = Math.min(veces, TOPE_SORTEO - chances);
    if (ya) { repetidos++; if (!unaVez) { ya.veces += veces; chances += veces; } return; }
    vistos.set(k, { nombre, veces }); chances += veces;
  };
  for (const renglon of String(texto || "").split(/[\n,;]+/)) {
    const t = renglon.replace(/\s+/g, " ").trim().replace(/^(?:[-•*]|\d{1,4}[.)])\s+/, "");
    if (!t) continue;
    const r = /^(?:del )?(\d{1,5}) ?(?:al?|-|hasta) ?(?:el )?(\d{1,5})$/i.exec(t);
    if (r && +r[1] < +r[2]) { for (let i = +r[1]; i <= +r[2] && chances < TOPE_SORTEO; i++) sumar(String(i), 1); continue; }
    if (/^@\S+(?: @\S+)+$/.test(t)) { t.split(" ").forEach((x) => sumar(x, 1)); continue; }
    const v = /^(.+?) ?[x×] ?(\d{1,3})$/i.exec(t), veces = v && /[^\d\s]$/.test(v[1]) && / [x×]|[x×] ?\d+$/i.test(t) && (/\s[x×] ?\d+$/i.test(t) || t.includes("×")) ? +v[2] : 0;
    sumar((veces ? v[1] : t).slice(0, 60), veces || 1);
  }
  return { lista: [...vistos.values()], repetidos, chances };
}
/** Un número entero parejo entre 0 y tope-1, con el azar del sistema (sin el sesgo de «resto»). */
function numeroAlAzar(tope) {
  const b = new Uint32Array(1), limite = Math.floor(2 ** 32 / tope) * tope;
  do crypto.getRandomValues(b); while (b[0] >= limite);
  return b[0] % tope;
}
/** Elige `cuantos` distintos; quien tiene más chances, más probabilidad. */
function sortearDe(lista, cuantos, azar = numeroAlAzar) {
  const quedan = lista.map((x) => ({ ...x })), salen = [];
  while (salen.length < cuantos && quedan.length) {
    let n = azar(quedan.reduce((s, x) => s + x.veces, 0)), i = 0;
    while (n >= quedan[i].veces) n -= quedan[i++].veces;
    salen.push(quedan.splice(i, 1)[0].nombre);
  }
  return salen;
}
/** Para mostrar en público: «Ana Pérez» va como «Ana P.»; los usuarios y los números, enteros. */
const enPublico = (n) => { const p = n.split(" "); return n[0] === "@" || p.length < 2 || /\d/.test(n) ? (/^\d+$/.test(n) ? `el ${n}` : n) : `${p[0]}\u00a0${p.at(-1)[0].toUpperCase()}.`; };
const enLista = (l) => (l.length < 2 ? l[0] || "" : `${l.slice(0, -1).join(", ")} y ${l.at(-1)}`);

function sorteo(d) {
  const campo = (t, n, ayuda) => el("label", { className: "campo" }, el("span", { textContent: t }), n, ayuda ? el("small", { textContent: ayuda }) : null);
  const premio = el("input", { maxLength: 80, placeholder: d.productos[0]?.nombre || "Una torta de chocolate", autocomplete: "off" }), dia = el("input", { type: "date" });
  const gente = el("textarea", { rows: 7, placeholder: "@ana\n@bruno\nCarla Pérez", oninput: () => contar() }), cuenta = el("p", { className: "tenue", "aria-live": "polite" });
  const una = el("input", { type: "checkbox", checked: true, onchange: () => contar() });
  const numero = (de, a, v) => el("select", {}, Array.from({ length: a - de + 1 }, (_, i) => el("option", { value: de + i, textContent: de + i, selected: de + i === v })));
  const ganan = numero(1, 10, 1), suplentes = numero(0, 5, 1), sale = el("div", { className: "sorteo-sale", hidden: true, "aria-live": "polite" });
  let corriendo = 0, ganaron = [], premios = 1;
  const contar = () => { const p = participantesDe(gente.value, una.checked), n = p.lista.length; cuenta.textContent = n ? `${n === 1 ? "Participa 1" : `Participan ${n}`}${p.chances > n ? `, con ${p.chances} chances en total` : ""}.${p.repetidos && una.checked ? ` Saqué ${p.repetidos} ${p.repetidos === 1 ? "repetido" : "repetidos"}.` : ""}${p.chances >= TOPE_SORTEO ? ` Llegaste al tope de ${TOPE_SORTEO}.` : ""}` : "Uno por renglón. También sirve «1 al 100» para una rifa, o «Ana x3» si tiene tres chances."; return p; };
  const sumar = (l, nada) => { if (!l.length) return aviso(nada, "alerta"); const ya = new Set(participantesDe(gente.value).lista.map((x) => x.nombre)); gente.value = [gente.value.trim(), ...l.filter((x) => !ya.has(x))].filter(Boolean).join("\n"); contar(); };
  const mes = d.hoy ? d.hoy.slice(0, 7) : new Date().toLocaleDateString("sv").slice(0, 7);
  const compraron = () => [...new Set(d.movimientos.filter((m) => m.tipo === "venta" && m.contacto && m.fecha.startsWith(mes)).map((m) => m.contacto))];
  const quePremio = () => premio.value.trim();
  const falta = () => { if (quePremio()) return false; aviso("¿Qué sorteás?", "alerta"); premio.focus(); return true; };
  const cuando = () => (dia.value ? new Date(`${dia.value}T12:00`).toLocaleDateString("es-UY", { weekday: "long", day: "numeric", month: "long" }).replace(",", "") : "");
  const anuncio = () => `¡Sorteo! 🎁\nPremio: ${quePremio()}.\n\nPara participar:\n1. Seguinos.\n2. Dale me gusta a esta publicación.\n3. Comentá nombrando a alguien a quien le gustaría.\n\n${cuando() ? `Sorteamos el ${cuando()}` : "En unos días sorteamos"} y avisamos por acá quién ganó. ¡Suerte!${d.config.nombre ? `\n${d.config.nombre}` : ""}`;
  const resultado = () => { const g = ganaron.slice(0, premios).map(enPublico); return `¡Tenemos ${g.length > 1 ? "ganadores" : "resultado"}! 🎉\n${quePremio() ? `${quePremio()}: ` : ""}${g.length > 1 ? "ganaron" : "ganó"} ${enLista(g)}\nEscribinos para coordinar la entrega. ¡Gracias a todos por participar!`; };
  const mostrar = (p) => {
    const g = ganaron.slice(0, premios), s = ganaron.slice(premios);
    sale.replaceChildren(el("small", { textContent: g.length > 1 ? "Ganaron" : "Ganó" }), ...g.map((n) => el("strong", { textContent: n })), s.length ? el("p", { className: "tenue", textContent: `Por si no contesta: ${enLista(s)}.` }) : "",
      el("div", { className: "fila" },
        boton("Hacer la imagen", () => placaRedes(d, { titulo: `¡Ganó ${enLista(g.map(enPublico))}!`.replace("¡Ganó", g.length > 1 ? "¡Ganaron" : "¡Ganó"), precio: quePremio(), bajada: `Gracias a ${p.lista.length === 1 ? "quien participó" : `los ${p.lista.length} que participaron`}.`, color: 5 }), { ico: "imagen", clase: "btn chico" }),
        boton("Copiar el texto", () => copiar(resultado()), { ico: "copiar", clase: "btn chico" }),
        boton("Guardar en Anotaciones", (e) => intentar(async () => { const b = e.currentTarget; b.disabled = true; await post("/api/negocio/nota", { texto: `Sorteo${quePremio() ? ` (${quePremio()})` : ""}, ${p.lista.length} participantes. ${g.length > 1 ? "Ganaron" : "Ganó"}: ${enLista(g)}.${s.length ? ` Suplentes: ${enLista(s)}.` : ""}` }); aviso("Guardado en Anotaciones.", "ok"); }), { ico: "lapiz", clase: "btn chico" })));
  };
  const sortear = () => {
    const p = contar(), n = +ganan.value; if (corriendo) return;
    if (p.lista.length < 2) { aviso("Poné por lo menos dos participantes.", "alerta"); return gente.focus(); }
    if (p.lista.length <= n) return aviso("Hay más premios que participantes.", "alerta");
    premios = n; ganaron = sortearDe(p.lista, n + +suplentes.value);   // ya está decidido: lo que sigue es para mirar
    const nombre = el("strong", { "aria-hidden": "true" }); sale.hidden = false; sale.replaceChildren(el("small", { textContent: "Sorteando…" }), nombre); sale.scrollIntoView({ block: "nearest" });
    boton1.lastChild.textContent = "Volver a sortear"; boton1.setAttribute("aria-label", "Volver a sortear");
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) return mostrar(p);
    let espera = 50; const girar = () => { if (!caja.isConnected) return; if (espera > 330) { corriendo = 0; return mostrar(p), sale.scrollIntoView({ block: "nearest" }); } nombre.textContent = p.lista[numeroAlAzar(p.lista.length)].nombre; espera *= 1.11; corriendo = setTimeout(girar, espera); }; girar();
  };
  const boton1 = boton("Sortear", sortear, { ico: "estrella", clase: "btn primario" });
  const caja = el("dialog", { className: "cuadro ancho" }), cerrar = () => { clearTimeout(corriendo); caja.close(); caja.remove(); };
  caja.append(marcoNeg(el("h2", { textContent: "Un sorteo" }), el("div", { className: "precio-campos" }, campo("¿Qué sorteás?", premio), campo("¿Qué día?", dia)),
    el("div", { className: "fila" }, boton("Imagen para anunciarlo", () => { if (!falta()) placaRedes(d, { titulo: `Sorteamos: ${quePremio()}`, precio: "¡Participá!", bajada: `Seguinos, dale me gusta y comentá nombrando a alguien.${cuando() ? ` Sorteamos el ${cuando()}.` : ""}`, color: 5 }); }, { ico: "imagen", clase: "btn chico" }), boton("Copiar el anuncio", () => { if (!falta()) copiar(anuncio()); }, { ico: "copiar", clase: "btn chico" })),
    campo("¿Quiénes participan?", gente), cuenta,
    el("div", { className: "fila" }, boton("Mis clientes", () => sumar(d.contactos.map((c) => c.nombre), "Todavía no tenés clientes cargados."), { ico: "persona", clase: "btn chico" }), boton("Los que compraron este mes", () => sumar(compraron(), "Este mes no hay ventas a nombre de alguien."), { ico: "persona", clase: "btn chico" })),
    el("label", { className: "eti-tilde" }, una, el("span", { textContent: "Cada uno participa una sola vez" })),
    el("div", { className: "precio-campos" }, campo("¿Cuántos ganan?", ganan), campo("Suplentes", suplentes)), sale,
    el("p", { className: "tenue", textContent: "Se elige al azar en tu PC y la lista no se manda a ningún lado." }),
    el("div", { className: "fila final" }, boton("Cerrar", cerrar), boton1)));
  caja.addEventListener("cancel", (e) => { e.preventDefault(); cerrar(); });
  document.body.append(caja); contar(); caja.showModal(); premio.focus();
}
