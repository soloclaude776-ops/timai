"use strict";
// Las herramientas gratis de timaitec.com: cartel del wifi, carteles, cuánto cobrar, IVA y aguinaldo. Todo se hace en el navegador: lo que se escribe no se manda a ningún lado.
(function () {
  const raiz = document.querySelector("[data-gratis]");
  if (!raiz) return;
  const base = document.querySelector("script[src*='gratis.js']").src, tipo = raiz.dataset.gratis;
  const el = (t, p, ...h) => { const e = Object.assign(document.createElement(t), p || {}); e.append(...h.filter((x) => x != null)); return e; };
  const cargar = (s) => new Promise((ok, mal) => document.body.append(el("script", { src: new URL(s, base).href, onload: ok, onerror: mal })));
  const $ = (s) => raiz.querySelector(s), aviso = (t) => { $(".g-aviso").textContent = t; };
  const campo = (texto, control, ayuda) => el("label", { className: "g-campo" }, el("span", { textContent: texto }), control, ayuda ? el("small", { textContent: ayuda }) : null);

  // ---- carteles (con el mismo dibujo que usa Timai Desktop)
  async function carteles() {
    await cargar("placas.js"); await cargar("qr.js"); await cargar("cartel.js");
    const wifi = tipo === "wifi", lienzo = $("canvas"), datos = $(".g-datos");
    const p = { tipo: wifi ? "wifi" : "vacaciones", titulo: "", bajada: "", precio: "", antes: "", enlace: "", pie: "", color: 0, acostado: false }, w = { red: "", clave: "", marca: true, mostrar: true };
    const pintar = () => {
      aviso("");
      if (wifi) {
        p.enlace = enlaceWifi(w.red || "Tu red", w.red ? w.clave : "");
        p.bajada = w.red ? `Apuntá con la cámara y listo.${w.mostrar ? `\nRed: ${w.red}${w.clave ? `\nClave: ${w.clave}` : ""}` : ""}` : "Escribí tu red y tu clave\ny acá aparece el código.";
        if (!codigoQR(p.enlace)) { p.enlace = ""; aviso("Ese nombre o esa clave son demasiado largos para el código."); }
      }
      dibujarCartel(lienzo, p);
      if (w.marca) { const x = lienzo.getContext("2d"); x.font = `500 21px ${LETRA_PLACA}`; x.textAlign = "center"; x.textBaseline = "middle"; x.fillStyle = COLORES_CARTEL[p.color][2]; x.fillText("Hecho gratis en timaitec.com", lienzo.width / 2, lienzo.height - 25); }
      lienzo.setAttribute("aria-label", `Así queda el cartel: ${[p.titulo, p.bajada, p.precio].filter(Boolean).join(". ")}`);
      const falta = wifi && !w.red; $(".g-imprimir").disabled = $(".g-bajar").disabled = falta;
    };
    const texto = (t, donde, clave, extra = {}, ayuda = "") => { const { largo, ...mas } = extra, c = el(largo ? "textarea" : "input", { value: donde[clave], maxLength: largo ? 300 : 70, autocomplete: "off", spellcheck: false, ...mas }); if (largo) c.rows = largo; c.oninput = () => { donde[clave] = c.value; pintar(); }; return campo(t, c, ayuda); };
    const tilde = (t, clave) => { const c = el("input", { type: "checkbox", checked: w[clave] }); c.onchange = () => { w[clave] = c.checked; pintar(); }; return el("label", { className: "g-tilde" }, c, el("span", { textContent: t })); };
    const armar = () => {
      const [titulo, bajada] = TEXTOS_CARTEL[p.tipo]; Object.assign(p, { titulo, bajada, precio: "", antes: "", enlace: "" });
      const l = [];
      if (wifi) l.push(texto("Nombre de la red", w, "red", { maxLength: 32 }, "Tal cual aparece en el celular, con mayúsculas y espacios."), texto("Clave", w, "clave", { maxLength: 63 }, "Si no tiene clave, dejalo vacío."), texto("Arriba, en grande", p, "titulo"), tilde("Mostrar también la red y la clave escritas", "mostrar"));
      else {
        l.push(texto("Arriba, en grande", p, "titulo", { maxLength: 120, placeholder: "Ejemplo: No tocar timbre" }), texto("Abajo", p, "bajada", { largo: 3 }));
        if (p.tipo === "vacaciones") { const c = el("input", { type: "date" }); c.onchange = () => { if (!c.value) return; p.bajada = `Volvemos el ${diaCartel(c.value)}.\n¡Gracias por esperarnos!`; datos.querySelector("textarea").value = p.bajada; pintar(); }; l.push(campo("¿Qué día volvés?", c)); }
        if (p.tipo === "oferta") l.push(texto("Precio de oferta", p, "precio", { maxLength: 20, placeholder: "$ 500" }), texto("Precio de antes, si querés mostrarlo", p, "antes", { maxLength: 20 }));
      }
      l.push(texto("Nombre del local, si querés", p, "pie"));
      const color = el("select"); COLORES_CARTEL.forEach(([n], i) => color.append(el("option", { value: i, textContent: n }))); color.value = p.color; color.onchange = () => { p.color = Number(color.value); pintar(); };
      const forma = el("select", {}, el("option", { value: "", textContent: "Parado" }), el("option", { value: "1", textContent: "Acostado" })); forma.value = p.acostado ? "1" : ""; forma.onchange = () => { p.acostado = !!forma.value; pintar(); };
      l.push(el("div", { className: "g-dos" }, campo("Color", color), campo("Hoja A4", forma)), tilde("Dejar «Hecho gratis en timaitec.com» chiquito abajo", "marca"));
      datos.replaceChildren(...l); pintar();
    };
    if (!wifi) $(".g-elegir").replaceChildren(...TIPOS_CARTEL.filter(([t]) => t !== "wifi").map(([t, n]) => { const b = el("button", { type: "button", textContent: n }); b.setAttribute("aria-pressed", String(t === p.tipo)); b.onclick = () => { p.tipo = t; raiz.querySelectorAll(".g-elegir button").forEach((o) => o.setAttribute("aria-pressed", String(o === b))); armar(); }; return b; }));
    const nombre = () => (wifi ? "Cartel del wifi" : p.titulo || "Cartel").replace(/[\\/:*?"<>|\n]+/g, " ").trim().slice(0, 50);
    $(".g-bajar").onclick = () => lienzo.toBlob((b) => { const u = URL.createObjectURL(b); el("a", { href: u, download: `${nombre()}.png` }).click(); setTimeout(() => URL.revokeObjectURL(u), 5000); aviso("Listo: es una imagen en tamaño A4."); }, "image/png");
    $(".g-imprimir").onclick = () => {
      document.getElementById("g-hoja")?.remove();
      const m = el("iframe", { id: "g-hoja", title: "Hoja para imprimir" }), i = el("img", { alt: "" }); m.style.cssText = "position:fixed;left:-9999px;top:0;width:794px;height:1123px;border:0"; document.body.append(m);
      const d = m.contentDocument; d.head.append(Object.assign(d.createElement("style"), { textContent: `@page{size:A4 ${p.acostado ? "landscape" : "portrait"};margin:0}html,body{margin:0}img{display:block;width:100%;max-height:100vh;object-fit:contain}` }));
      i.onload = () => { m.contentWindow.focus(); m.contentWindow.print(); }; d.body.append(i); i.src = lienzo.toDataURL("image/png");
    };
    armar();
  }

  // ---- cuánto cobrar
  const numero = (t) => { let s = String(t).replace(/[^\d.,]/g, ""); if (s.includes(",")) s = s.replace(/\./g, "").replace(",", "."); else if (/^\d{1,3}(\.\d{3})+$/.test(s)) s = s.replace(/\./g, ""); const n = parseFloat(s); return Number.isFinite(n) ? n : 0; };
  const plata = (n) => `$ ${n.toLocaleString("es-UY", { minimumFractionDigits: n % 1 && n < 100 ? 2 : 0, maximumFractionDigits: n < 100 ? 2 : 0 })}`;
  /** Lo que cuesta y lo que hay que cobrar. La comisión se saca del precio, no del costo. */
  function cuenta({ cosas, horas, valor, otros, unidades, ganancia, comision }) {
    const materiales = cosas.reduce((s, c) => s + (c.traia > 0 ? c.pague * c.use / c.traia : 0), 0), trabajo = horas * valor, total = materiales + trabajo + otros;
    if (!(unidades > 0) || !(total > 0) || comision >= 100) return null;
    const costo = total / unidades, justo = costo * (1 + ganancia / 100) / (1 - comision / 100), paso = justo < 100 ? 1 : justo < 1000 ? 5 : justo < 10000 ? 10 : 100, precio = Math.ceil(justo / paso - 1e-9) * paso;
    const queda = precio * (1 - comision / 100) - costo;
    return { materiales, trabajo, otros, total, costo, precio, queda, tanda: queda * unidades };
  }
  function precio() {
    const filas = $(".g-filas"), v = {};
    const caja = (valor, extra) => { const c = el("input", { value: valor, inputMode: "decimal", autocomplete: "off", ...extra }); c.oninput = pintar; return c; };
    const fila = (n = "", pague = "", traia = "", use = "") => {
      const quitar = el("button", { type: "button", className: "g-quitar", textContent: "×", title: "Sacar" }), f = el("div", { className: "g-fila" }, campo("Qué", caja(n, { inputMode: "text", maxLength: 40, className: "g-n" })), campo("Pagaste $", caja(pague, { className: "g-p" })), campo("Traía", caja(traia, { className: "g-t" })), campo("Usaste", caja(use, { className: "g-u" })), quitar);
      quitar.setAttribute("aria-label", `Sacar ${n || "este renglón"}`); quitar.onclick = () => { f.remove(); pintar(); }; return f;
    };
    let ultima = null;
    function pintar() {
      const cosas = [...filas.children].map((f) => ({ n: f.querySelector(".g-n").value.trim(), pague: numero(f.querySelector(".g-p").value), traia: numero(f.querySelector(".g-t").value), use: numero(f.querySelector(".g-u").value) }));
      const d = { cosas }; for (const k in v) d[k] = numero(v[k].value);
      const r = ultima = cuenta(d); aviso("");
      $(".g-precio").textContent = r ? plata(r.precio) : "—";
      $(".g-detalle").replaceChildren(...(r ? [["Te cuesta hacer cada uno", r.costo], ["Te queda por cada uno", r.queda], [`Te queda si vendés ${d.unidades === 1 ? "eso" : `los ${d.unidades.toLocaleString("es-UY")}`}`, r.tanda], ["Materiales", r.materiales], ["Tu trabajo", r.trabajo], ["Otros gastos", r.otros]].map(([t, n]) => el("div", {}, el("dt", { textContent: t }), el("dd", { textContent: plata(n) }))) : [el("p", { className: "nota", textContent: d.comision >= 100 ? "La comisión tiene que ser menor a 100 %." : "Poné cuánto gastaste y cuántas unidades salieron." })]));
      const sin = cosas.filter((c) => c.pague > 0 && !(c.traia > 0)); if (sin.length) aviso(`Falta decir cuánto traía ${sin[0].n || "un renglón"}: por ahora no lo cuento.`);
      $(".g-copiar").disabled = !r;
    }
    const numeros = [["unidades", "¿Cuántos salen?", "24"], ["horas", "Horas de trabajo", "2"], ["valor", "Tu hora vale $", "200"], ["otros", "Otros gastos $", "80", "Bolsitas, gas, envío…"], ["ganancia", "Ganancia en %", "40", "Sobre lo que te cuesta."], ["comision", "Comisión en %", "0", "De la app o la tarjeta."]];
    $(".g-numeros").replaceChildren(...numeros.map(([k, t, n, a]) => { v[k] = caja(n); return campo(t, v[k], a); }));
    filas.replaceChildren(fila("Maicena", "95", "1.000", "300"), fila("Dulce de leche", "210", "1.000", "500"), fila("Manteca", "130", "200", "200"));
    $(".g-sumar").onclick = () => { const f = fila(); filas.append(f); f.querySelector("input").focus(); pintar(); };
    $(".g-vaciar").onclick = () => { filas.replaceChildren(fila()); for (const k in v) v[k].value = ""; filas.querySelector("input").focus(); pintar(); };
    $(".g-copiar").onclick = async () => { const r = ultima, t = `Precio: ${plata(r.precio)}\nMe cuesta: ${plata(r.costo)}\nMe queda: ${plata(r.queda)} por cada uno`; try { await navigator.clipboard.writeText(t); aviso("Copiado."); } catch (e) { aviso(t.replace(/\n/g, " · ")); } };
    pintar();
  }

  // ---- IVA y aguinaldo: con centavos solo si hacen falta
  const redondo = (n) => Math.round((n + Number.EPSILON) * 100) / 100;
  const pesos = (n) => { const r = redondo(n); return `$ ${r.toLocaleString("es-UY", { minimumFractionDigits: r % 1 ? 2 : 0, maximumFractionDigits: 2 })}`; };
  const detalle = (filas) => $(".g-detalle").replaceChildren(...filas.map(([t, n]) => el("div", {}, el("dt", { textContent: t }), el("dd", { textContent: typeof n === "number" ? pesos(n) : n }))));
  const elegir = (caja, opciones, valor, al) => { const l = opciones.map(([v, t]) => el("button", { type: "button", textContent: t, onclick: () => { marcar(v); al(v); } })), marcar = (v) => l.forEach((b, i) => b.setAttribute("aria-pressed", opciones[i][0] === v)); caja.replaceChildren(...l); marcar(valor); };
  const copiar = (texto) => { $(".g-copiar").onclick = async () => { try { await navigator.clipboard.writeText(texto()); aviso("Copiado."); } catch (e) { aviso(texto().replace(/\n/g, " · ")); } }; };
  /** El IVA se redondea y la otra parte sale por resta: así las dos suman siempre el total. */
  function cuentaIva(monto, tasa, incluido) {
    if (!(monto > 0)) return null;
    const m = redondo(monto); if (!incluido) { const iva = redondo(m * tasa / 100); return { sin: m, iva, total: redondo(m + iva) }; }
    const sin = redondo(m / (1 + tasa / 100)); return { sin, iva: redondo(m - sin), total: m };
  }
  function iva() {
    let tasa = 22, incluido = true, r = null;
    const monto = el("input", { value: "1.220", inputMode: "decimal", autocomplete: "off", maxLength: 18, oninput: pintar });
    $(".g-datos").replaceChildren(campo("Precio $", monto));
    function pintar() {
      r = cuentaIva(numero(monto.value), tasa, incluido); aviso(""); $(".g-copiar").disabled = !r;
      $(".g-que").textContent = incluido ? "Sin IVA queda en" : "Con IVA queda en"; $(".g-precio").textContent = r ? pesos(incluido ? r.sin : r.total) : "—";
      detalle(r ? [["Precio sin IVA", r.sin], [`IVA (${tasa} %)`, r.iva], ["Precio con IVA", r.total]] : [["Poné un precio para ver la cuenta", ""]]);
    }
    elegir($(".g-modo"), [[true, "Ya tiene IVA"], [false, "Es sin IVA"]], incluido, (v) => { incluido = v; pintar(); });
    elegir($(".g-tasa"), [[22, "22 % (básica)"], [10, "10 % (mínima)"]], tasa, (v) => { tasa = v; pintar(); });
    copiar(() => `Sin IVA: ${pesos(r.sin)}\nIVA ${tasa} %: ${pesos(r.iva)}\nCon IVA: ${pesos(r.total)}`); pintar();
  }
  const MESES = { junio: ["Diciembre", "Enero", "Febrero", "Marzo", "Abril", "Mayo"], diciembre: ["Junio", "Julio", "Agosto", "Setiembre", "Octubre", "Noviembre"] };
  function aguinaldo() {
    let cual = [11, 0, 1, 2, 3, 4].includes(new Date().getMonth()) ? "junio" : "diciembre", total = 0;
    const meses = [], igual = el("input", { value: "40.000", inputMode: "decimal", autocomplete: "off", maxLength: 14, oninput: () => { meses.forEach((m) => { m.value = igual.value; }); pintar(); } });
    $(".g-datos").replaceChildren(campo("Sueldo de cada mes, sin descuentos $", igual, "Es el nominal: el número más alto del recibo."));
    function armar() {
      const antes = meses.map((m) => m.value); meses.length = 0;
      $(".g-numeros").replaceChildren(...MESES[cual].map((m, i) => { const c = el("input", { value: antes[i] ?? igual.value, inputMode: "decimal", autocomplete: "off", maxLength: 14, oninput: pintar }); meses.push(c); return campo(m, c); })); pintar();
    }
    function pintar() {
      total = redondo(meses.reduce((s, m) => s + numero(m.value), 0)); aviso(""); $(".g-copiar").disabled = !total;
      $(".g-que").textContent = `Aguinaldo de ${cual}`; $(".g-precio").textContent = total ? pesos(total / 12) : "—";
      detalle(total ? [["Lo que cobraste en esos meses", total], ["Dividido entre", "12"], ["Aguinaldo, antes de los descuentos", total / 12]] : [["Poné cuánto cobraste para ver la cuenta", ""]]);
    }
    elegir($(".g-cual"), [["junio", "El de junio"], ["diciembre", "El de diciembre"]], cual, (v) => { cual = v; armar(); });
    copiar(() => `Aguinaldo de ${cual}: ${pesos(total / 12)} (antes de los descuentos)\nCobrado en el semestre: ${pesos(total)}`); armar();
  }

  // ---- repartir gastos: quién le paga a quién, con pocos pagos. La misma cuenta que repartir.py, en centésimos.
  function repartos(gente) {
    const total = gente.reduce((s, g) => s + g.puso, 0), n = gente.length, cada = Math.floor(total / n), resto = total % n, pagos = [];
    const saldo = gente.map((g, i) => ({ i, v: g.puso })).sort((a, b) => b.v - a.v).map((x, i) => ({ i: x.i, v: x.v - cada - (i < resto ? 1 : 0) }));
    for (;;) {
      const debe = saldo.reduce((a, b) => (b.v < a.v ? b : a)), mas = saldo.reduce((a, b) => (b.v > a.v ? b : a));
      if (debe.v >= 0 || mas.v <= 0) return { total, cada: total / n, pagos };
      const justo = saldo.find((x) => x.v === -debe.v) || mas, v = Math.min(-debe.v, justo.v); debe.v += v; justo.v -= v; pagos.push([debe.i, justo.i, v]);
    }
  }
  function repartir() {
    const filas = $(".g-filas"); let r = null, gente = [];
    const caja = (valor, extra) => el("input", { value: valor, autocomplete: "off", oninput: pintar, ...extra });
    const fila = (n = "", puso = "") => {
      const quitar = el("button", { type: "button", className: "g-quitar", textContent: "×", title: "Sacar" }), f = el("div", { className: "g-fila g-dosc" }, campo("Quién", caja(n, { maxLength: 30, className: "g-n" })), campo("Puso $", caja(puso, { inputMode: "decimal", maxLength: 12, className: "g-p" })), quitar);
      quitar.setAttribute("aria-label", "Sacar a esta persona"); quitar.onclick = () => { f.remove(); pintar(); }; return f;
    };
    function pintar() {
      gente = [...filas.children].map((f, i) => ({ n: f.querySelector(".g-n").value.trim() || `Persona ${i + 1}`, puso: Math.round(numero(f.querySelector(".g-p").value) * 100) }));
      r = gente.length > 1 && gente.some((g) => g.puso > 0) && gente.every((g) => g.puso >= 0 && g.puso < 1e12) ? repartos(gente) : null; aviso(""); $(".g-copiar").disabled = !r;
      $(".g-que").textContent = "Cada uno pone"; $(".g-precio").textContent = r ? pesos(r.cada / 100) : "—";
      detalle(r ? [["Gastaron en total", r.total / 100], ...(r.pagos.length ? r.pagos.map(([a, b, v]) => [`${gente[a].n} le paga a ${gente[b].n}`, v / 100]) : [["Ya están a mano", ""]])] : [[gente.length < 2 ? "Agregá por lo menos dos personas" : "Poné cuánto puso cada uno", ""]]);
    }
    filas.replaceChildren(fila("Ana", "1.200"), fila("Juan", "800"), fila("Pedro", "0"));
    $(".g-sumar").onclick = () => { if (filas.children.length >= 60) return; const f = fila("", "0"); filas.append(f); f.querySelector("input").focus(); pintar(); };
    $(".g-vaciar").onclick = () => { filas.replaceChildren(fila(), fila()); filas.querySelector("input").focus(); pintar(); };
    copiar(() => `Gastamos ${pesos(r.total / 100)} entre ${gente.length}: ${pesos(r.cada / 100)} cada uno.\n${r.pagos.map(([a, b, v]) => `${gente[a].n} le paga ${pesos(v / 100)} a ${gente[b].n}`).join("\n") || "Ya estamos a mano."}\n\nHecho en timaitec.com/dividir-gastos`); pintar();
  }

  if (tipo === "precio") precio();
  else if (tipo === "repartir") repartir();
  else if (tipo === "iva") iva();
  else if (tipo === "aguinaldo") aguinaldo();
  else carteles().catch(() => aviso("No se pudo abrir. Recargá la página para probar de nuevo."));
})();
