"use strict";
// Imágenes para redes con lo que vende el negocio. Se dibujan acá, en la PC: no gastan IA ni mandan nada a ningún lado.

// [nombre, fondo, letra, detalle, letra sobre el detalle]
const COLORES_PLACA = [
  ["Bosque", "#0f4c43", "#fdf8ec", "#f3c969", "#2b2208"], ["Crema", "#f6efe3", "#2a211a", "#b8452a", "#fff8ef"], ["Noche", "#14181b", "#ffffff", "#2dd4bf", "#062420"],
  ["Rosa", "#f8dde0", "#55182a", "#b3264a", "#fff5f6"], ["Cielo", "#dceaf5", "#12324d", "#12324d", "#ffffff"], ["Sol", "#f6c445", "#1d1a12", "#1d1a12", "#f6c445"],
];
const FORMAS_PLACA = [["sello", "Sello"], ["marco", "Marco"], ["corte", "Corte"]];
const SIN_FOTO = ["lista", "qr"];
const TAMANOS_PLACA = { post: [1080, 1350], historia: [1080, 1920] };
const LETRA_PLACA = '"Segoe UI Variable Display", "Segoe UI", system-ui, sans-serif';

/** Parte el texto en renglones y busca la letra más grande que entra. Si ni la más chica entra, corta con «…». */
const encajados = new Map();   // en un video se pide lo mismo en cada cuadro
function encajarTexto(x, ...pide) {
  const clave = pide.join("|");
  if (encajados.size > 400) encajados.clear();
  if (!encajados.has(clave)) encajados.set(clave, encajarDeVerdad(x, ...pide));
  const e = encajados.get(clave);
  x.font = `${e.peso} ${e.t}px ${LETRA_PLACA}`;   // quien llama después mide con esta letra
  return e;
}
function encajarDeVerdad(x, texto, ancho, alto, max, min, peso = 700, aire = 1.12) {
  const partir = (t) => {
    x.font = `${peso} ${t}px ${LETRA_PLACA}`;
    const l = []; let entra = true;
    for (const parrafo of texto.split("\n")) {
      let r = "";
      for (const p of parrafo.split(/[ \t]+/).filter(Boolean)) {
        const s = r ? `${r} ${p}` : p;
        if (x.measureText(s).width <= ancho) { r = s; continue; }
        if (r) l.push(r);
        r = p;
        if (x.measureText(p).width > ancho) entra = false;
      }
      l.push(r);
    }
    return { l, entra: entra && l.length * t * aire <= alto };
  };
  let t = max, r = partir(t);
  while (!r.entra && t > min) { t = Math.max(min, Math.floor(t * 0.94)); r = partir(t); }
  const caben = Math.max(1, Math.floor(alto / (t * aire)));
  const cortar = (s, puntos) => { let c = [...s]; if (!puntos && x.measureText(s).width <= ancho) return s; while (c.length > 1 && x.measureText(`${c.join("")}…`).width > ancho) c.pop(); return `${c.join("").trimEnd()}…`; };
  const l = r.l.slice(0, caben).map((s, i) => cortar(s, i === caben - 1 && r.l.length > caben));
  return { l, t, paso: t * aire, alto: l.length * t * aire, peso };
}
function escribirPlaca(x, e, izq, arriba, color, lado = "left", capa = null, nombre = "") {
  x.font = `${e.peso} ${e.t}px ${LETRA_PLACA}`; x.fillStyle = color; x.textAlign = lado; x.textBaseline = "middle";
  e.l.forEach((s, i) => { const y = arriba + e.paso * (i + 0.5), poner = () => x.fillText(s, izq, y); if (capa) capa(nombre, i, izq, y, poner); else poner(); });
}

// «de maicena» va junto: una palabrita sola en un renglón queda fea.
const juntarChicas = (t) => t.replace(/(^|[ \t])(de|del|con|y|e|o|a|al|la|el|los|las|en|un|una|por|sin|su|mi)[ \t]+(?=\S)/gi, "$1$2\u00a0");

/** p: {tipo, titulo, bajada, precio, pie, lista: [[nombre, precio]], foto, color, forma, medida}. En un video (video.js), `capa` decide cómo entra cada parte. */
function dibujarPlaca(lienzo, p) {
  const [w, h] = TAMANOS_PLACA[p.medida], [, fondo, tinta, detalle, sobre] = COLORES_PLACA[p.color], x = lienzo.getContext("2d");
  if (lienzo.width !== w || lienzo.height !== h) { lienzo.width = w; lienzo.height = h; }
  const capa = p.capa || ((n, i, cx, cy, dibujar) => dibujar());
  const M = 90, historia = p.medida === "historia", arriba = historia ? 230 : M, abajo = h - (historia ? 250 : M);   // en las historias, arriba y abajo los tapan los botones
  const marco = p.forma === "marco", lado = marco ? "center" : "left", X = marco ? w / 2 : M, A = w - 2 * M - (marco ? 40 : 0);
  x.fillStyle = fondo; x.fillRect(0, 0, w, h);
  let y = arriba, fin = abajo;
  if (p.foto && !SIN_FOTO.includes(p.tipo)) {
    const alto = Math.round(h * 0.52), f = p.foto, k = Math.max(w / f.width, alto / f.height) * (p.zoom || 1), aw = w / k, ah = alto / k;
    capa("foto", 0, w / 2, alto / 2, () => {
      x.save();
      if (p.forma === "corte") { x.beginPath(); x.moveTo(0, 0); x.lineTo(w, 0); x.lineTo(w, alto - 110); x.lineTo(0, alto); x.clip(); }
      x.drawImage(f, (f.width - aw) / 2, (f.height - ah) / 2, aw, ah, 0, 0, w, alto);
      x.restore();
    }); y = alto + 50;
  } else if (p.forma === "corte") {
    capa("forma", 0, w / 2, 0, () => { x.fillStyle = detalle; x.beginPath(); x.moveTo(0, 0); x.lineTo(w, 0); x.lineTo(w, 70); x.lineTo(0, 180); x.fill(); });
    y = Math.max(y, 230);
  } else if (p.forma === "sello" && p.tipo === "frase" && !p.adorno) {
    const raya = y; capa("bajada", 0, M, y, () => { x.fillStyle = detalle; x.fillRect(M, raya, 130, 16); }); y += 60;
  }
  if (p.adorno && p.tipo === "frase" && !p.foto) {
    const alto = h * (historia ? 0.24 : 0.27); dibujarAdorno(x, p.adorno, M, y, w - 2 * M, alto, detalle, capa); y += alto + 40;
  }
  if (marco) { x.strokeStyle = detalle; x.lineWidth = 8; x.strokeRect(40, 40, w - 80, h - 80); }
  if (marco) fin -= 20;
  if (p.pie) { const e = encajarTexto(x, p.pie, A, 60, 40, 26, 600); fin -= e.alto; escribirPlaca(x, e, X, fin, tinta, lado, capa, "pie"); fin -= 34; }

  if (p.tipo === "lista") {
    const t = encajarTexto(x, p.titulo || "Precios", A, 230, 104, 48); escribirPlaca(x, t, X, y, tinta, lado, capa, "titulo"); y += t.alto + 46;
    const l = p.lista, paso = Math.min(118, (fin - y) / Math.max(l.length, 1)), letra = Math.min(50, paso * 0.52);
    l.forEach(([nombre, precio], i) => capa("fila", i, w / 2, y + paso * (i + 0.5), () => {
      const m = y + paso * (i + 0.5), der = w - M;
      x.font = `700 ${letra}px ${LETRA_PLACA}`; const ap = x.measureText(precio).width;
      const n = encajarTexto(x, nombre, w - 2 * M - ap - 60, letra * 1.3, letra, Math.min(letra, 24), 500, 1.2); escribirPlaca(x, n, M, m - n.alto / 2, tinta);
      x.font = `700 ${letra}px ${LETRA_PLACA}`; x.fillStyle = tinta; x.textAlign = "right"; x.fillText(precio, der, m);
      x.fillStyle = detalle; x.fillRect(M, y + paso * (i + 1) - 3, w - 2 * M, 3);
    }));
    return;
  }
  if (p.tipo === "qr") {
    let caja = Math.min(A, historia ? 760 : 700); const b = p.bajada ? encajarTexto(x, p.bajada, A, 120, 46, 30, 500, 1.25) : null;
    if (b) { fin -= b.alto; escribirPlaca(x, b, X, fin, tinta, lado); fin -= 34; }
    const titular = () => encajarTexto(x, juntarChicas(p.titulo || ""), A, fin - y - caja - 44, 120, 40, 750, 1.08); let t = titular();
    if (t.t < 60) { caja = 560; t = titular(); }   // un título largo le saca lugar al código, que igual se lee bien
    const q = p.enlace ? codigoQR(p.enlace) : null, iz = marco ? (w - caja) / 2 : M, sobraQ = Math.max(0, (fin - y - caja - 44 - t.alto) / 2);
    y += historia || marco ? sobraQ : 0; escribirPlaca(x, t, X, y, tinta, lado); y += t.alto + 44;
    if (q) return dibujarQR(x, q, iz, y, caja);
    x.fillStyle = "#fff"; x.fillRect(iz, y, caja, caja); escribirPlaca(x, encajarTexto(x, "Acá va el código", caja - 80, 120, 46, 30, 500), iz + caja / 2, y + caja / 2 - 30, "#666", "center");
    return;
  }
  // El precio va en su propio lugar, abajo, y lo demás se acomoda arriba.
  if (p.precio) {
    const e = encajarTexto(x, p.precio, A - 100, 170, p.foto ? 104 : 140, 44, 800), aw = Math.max(...e.l.map((s) => x.measureText(s).width)) + 100, ah = e.alto + 44, iz = marco ? (w - aw) / 2 : M;
    fin -= ah; const de = fin;
    capa("precio", 0, iz + aw / 2, de + ah / 2, () => { x.fillStyle = detalle; x.beginPath(); x.roundRect(iz, de, aw, ah, p.forma === "sello" ? ah / 2 : p.forma === "marco" ? 14 : 0); x.fill(); escribirPlaca(x, e, iz + aw / 2, de + 24, sobre, "center"); }); fin -= 44;
  }
  const lugar = fin - y, b = p.bajada ? encajarTexto(x, p.bajada, A, lugar * 0.38, 56, 36, 450, 1.3) : null, sobra = lugar - (b ? b.alto + 28 : 0);
  const t = encajarTexto(x, juntarChicas(p.titulo || ""), A, sobra, p.tipo === "frase" ? 150 : 170, 40, 750, 1.08), junto = t.alto + (b ? b.alto + 28 : 0);
  if (marco || (historia && !p.foto)) y += Math.max(0, (lugar - junto) / 2);   // una historia es muy alta: arriba de todo queda vacía
  escribirPlaca(x, t, X, y, tinta, lado, capa, "titulo");
  if (b) escribirPlaca(x, b, X, y + t.alto + 28, tinta, lado, capa, "bajada");
}

function placaRedes(d, promo, tipo = "", movida = false, medida = "") {
  const M = d.config.moneda, conPrecio = d.productos.filter((x) => x.precio), negocio = [d.config.nombre, d.config.whatsapp].filter(Boolean).join(" · "), TOPE = 12;
  const p = { tipo: d.productos.length ? "producto" : "frase", titulo: "", bajada: "", precio: "", pie: negocio, lista: [], foto: null, color: 0, forma: "sello", medida: medida || (movida ? "historia" : "post"), modo: movida ? "video" : "quieta", negocio: { nombre: d.config.nombre || "", whatsapp: promo?.ventana ? "" : d.config.whatsapp || "" }, ...(promo ? { tipo: "producto", ...promo } : {}), ...(tipo ? { tipo } : {}) };
  const lienzo = el("canvas", { className: "placa-vista" }); lienzo.setAttribute("role", "img");
  const video = () => p.modo === "video" && p.tipo !== "qr", quieto = matchMedia("(prefers-reduced-motion: reduce)").matches;
  let reloj = 0, desde = 0, armando = false;
  const andar = (ahora) => { if (!lienzo.isConnected || !video()) { reloj = 0; return; } reloj = requestAnimationFrame(andar); if (!armando) dibujarMomento(lienzo, p, ((ahora - desde) / 1000) % (duracionVideo(p).todo + 0.6)); };
  const pintar = () => { if (video() && !quieto) { if (!reloj) { desde = performance.now(); reloj = requestAnimationFrame(andar); } } else dibujarPlaca(lienzo, p); lienzo.setAttribute("aria-label", `Vista de la placa: ${[p.titulo, p.precio].filter(Boolean).join(", ") || "vacía"}`); };
  const campo = (t, k, ayuda, largo) => { const i = el(largo ? "textarea" : "input", { placeholder: ayuda, maxLength: largo ? 160 : 80, value: p[k], oninput: () => { p[k] = i.value.trim(); pintar(); } }); if (largo) i.rows = 2; return el("label", { className: "campo" }, el("span", { textContent: t }), i); };
  const elegir = (ops, k, luego) => { const c = el("div", { className: "opciones" }, ops.map(([v, x]) => el("button", { type: "button", textContent: x, onclick: () => { p[k] = v; marcar(); (luego || pintar)(); } }))), marcar = () => ops.forEach(([v], i) => c.children[i].setAttribute("aria-pressed", String(p[k] === v))); marcar(); c.marcar = marcar; return c; };
  const datos = el("div", { className: "placa-datos" });
  const archivo = el("input", { type: "file", accept: "image/*", hidden: true });
  const armar = () => {
    if (p.tipo === "lista") {
      p.titulo = "Precios"; const elegidos = new Set(conPrecio.slice(0, TOPE).map((x) => x.id));
      const poner = () => { p.lista = conPrecio.filter((x) => elegidos.has(x.id)).map((x) => [x.nombre, precioLista(x, M)]); pintar(); };
      datos.replaceChildren(campo("Título", "titulo", "Precios"), conPrecio.length ? el("div", { className: "placa-prod" }, conPrecio.map((x) => { const c = el("input", { type: "checkbox", checked: elegidos.has(x.id), onchange: () => { if (c.checked && elegidos.size >= TOPE) { c.checked = false; return aviso(`Entran ${TOPE} por imagen. Hacé otra con el resto.`, "alerta"); } elegidos[c.checked ? "add" : "delete"](x.id); poner(); } }); return el("label", {}, c, el("span", { textContent: x.nombre })); }))
        : el("p", { className: "tenue", textContent: "Primero cargá tus productos con su precio, en Productos." }), campo("Abajo", "pie", "Tu negocio o cómo pedirte"));
      return poner();
    }
    p.lista = [];
    if (p.tipo === "qr") {
      const tel = telefonoWa(d.config.whatsapp), falta = el("p", { className: "tenue" });
      let destino = tel ? "wa" : "otro", mensaje = "Hola, quiero hacer un pedido.", otro = "";
      p.titulo = tel ? "Pedinos por WhatsApp" : "Encontranos acá"; p.precio = ""; p.bajada = "Escaneá el código con tu celular";
      const enlazar = () => {
        const limpio = otro.trim(), web = limpio && !/\s/.test(limpio) && /^(https?:\/\/)?[\w-]+(\.[\w-]+)+([/?#:].*)?$/i.test(limpio) ? (/^https?:/i.test(limpio) ? limpio : `https://${limpio}`) : "";
        p.enlace = destino === "wa" ? `https://wa.me/${tel}${mensaje.trim() ? `?text=${encodeURIComponent(mensaje.trim())}` : ""}` : web;
        if (p.enlace && !codigoQR(p.enlace)) { p.enlace = ""; falta.textContent = "Es muy largo para un código. Acortalo."; }
        else falta.textContent = p.enlace ? "Probalo con tu celular antes de imprimirlo." : limpio ? "Ese enlace no parece completo." : "Pegá el enlace de tu Instagram, tu menú o tu página.";
        pintar();
      };
      const donde = el("div"), armarDonde = () => {
        const i = el(destino === "wa" ? "textarea" : "input", { maxLength: destino === "wa" ? 100 : 200, value: destino === "wa" ? mensaje : otro, placeholder: destino === "wa" ? "Hola, quiero hacer un pedido." : "instagram.com/tunegocio", oninput: () => { if (destino === "wa") mensaje = i.value; else otro = i.value; enlazar(); } });
        if (destino === "wa") i.rows = 2;
        donde.replaceChildren(el("label", { className: "campo" }, el("span", { textContent: destino === "wa" ? "Lo que te va a escribir" : "Enlace" }), i));
      };
      const s = el("select", { onchange: () => { destino = s.value; if (destino === "wa" && !tel) { destino = s.value = "otro"; aviso("Primero poné tu WhatsApp en Datos del negocio.", "alerta"); } armarDonde(); enlazar(); } }, [["wa", "Mi WhatsApp"], ["otro", "Otro enlace"]].map(([v, t]) => el("option", { value: v, textContent: t, selected: v === destino })));
      datos.replaceChildren(el("label", { className: "campo" }, el("span", { textContent: "¿A dónde lleva?" }), s), donde, falta, campo("Título", "titulo", "Pedinos por WhatsApp"), campo("Más chico, abajo", "bajada", "Escaneá el código"), campo("Abajo de todo", "pie", "Tu negocio"));
      armarDonde(); return enlazar();
    }
    if (p.tipo === "frase") {
      if (!promo) { p.titulo = "Hoy abrimos hasta las 20"; p.precio = p.bajada = ""; }
      const fecha = p.saludo ? el("select", { onchange: () => { Object.assign(p, saludoDe(fecha.value, d.hoy, "", d.ano)); marcarColor(); armar(); } }, SALUDOS.map(([v, t]) => el("option", { value: v, textContent: t, selected: v === p.saludo }))) : null;
      datos.replaceChildren(fecha ? el("label", { className: "campo" }, el("span", { textContent: "¿Para qué fecha?" }), fecha) : "", campo("Qué dice", "titulo", "Hoy abrimos hasta las 20", true), campo("Más chico, abajo", "bajada", "Ejemplo: te esperamos", true), campo("Abajo de todo", "pie", "Tu negocio o cómo pedirte"));
      return pintar();
    }
    const poner = (x) => { p.titulo = x?.nombre || ""; const va = x && !x.antes ? proximaOferta(x) : null; p.precio = va ? precioDe({ ...x, precio: va.precio }, M) : x?.precio ? promoDe(x, M) || precioDe(x, M) : ""; if (x?.antes || va || p.dijoOferta) { p.bajada = p.dijoOferta = va ? `${va.dias}. Siempre ${plataNeg(x.precio, M)}.` : x?.antes ? `Antes ${plataNeg(x.antes, M)}. ${hastaOferta(x)}.` : ""; } };
    const mas = d.productos[0]; if (!promo && !d.productos.some((x) => x.nombre === p.titulo)) poner(mas);
    const campos = () => [campo("Nombre", "titulo", "Torta de chocolate"), campo("Precio o promo", "precio", "$600 o 2x1"), campo("Contá algo", "bajada", "Ejemplo: recién hecha, por encargo", true), campo("Abajo", "pie", "Tu negocio o cómo pedirte")];
    const s = el("select", { "aria-label": "Producto", onchange: () => { poner(d.productos.find((x) => String(x.id) === s.value)); datos.replaceChildren(cual, ...campos()); pintar(); } }, d.productos.map((x) => el("option", { value: x.id, textContent: x.nombre, selected: x.nombre === p.titulo }))), cual = d.productos.length && !promo ? el("label", { className: "campo" }, el("span", { textContent: "Producto" }), s) : "";
    datos.replaceChildren(cual, ...campos()); pintar();
  };
  const fotoBoton = boton("Poner una foto", () => { if (p.foto) { p.foto = null; ponerFoto("Poner una foto"); pintar(); } else archivo.click(); }, { ico: "imagen", clase: "btn chico" });
  const ponerFoto = (t) => { fotoBoton.lastChild.textContent = t; fotoBoton.setAttribute("aria-label", t); };
  archivo.onchange = () => intentar(async () => {
    const f = archivo.files[0]; archivo.value = ""; if (!f) return;
    let img; try { img = await createImageBitmap(f); } catch { throw new Error("No pude abrir esa foto. Probá con un JPG o un PNG."); }
    p.foto = img; ponerFoto("Sacar la foto"); pintar();
  });
  const colores = el("div", { className: "placa-colores" }, COLORES_PLACA.map(([n, f, , det], i) => { const b = el("button", { type: "button", title: n, onclick: () => { p.color = i; marcarColor(); pintar(); } }); b.setAttribute("aria-label", n); b.style.background = `linear-gradient(135deg, ${f} 55%, ${det} 55%)`; return b; }));
  const marcarColor = () => [...colores.children].forEach((b, i) => b.setAttribute("aria-pressed", String(i === p.color)));
  const formas = elegir(FORMAS_PLACA, "forma"), bloque = el("div", { className: "fila", hidden: SIN_FOTO.includes(p.tipo) }, fotoBoton, archivo);
  const tipos = elegir([["producto", "Producto"], ["lista", "Precios"], ["frase", "Aviso"], ["qr", "Código QR"]], "tipo", () => { bloque.hidden = SIN_FOTO.includes(p.tipo); promo = null; p.adorno = p.saludo = ""; armar(); botones(); });
  const png = () => new Promise((ok, mal) => lienzo.toBlob((b) => (b ? ok(b) : mal(new Error("No pude armar la imagen."))), "image/png"));
  const caja = el("dialog", { className: "cuadro ancho placa" }), cerrar = () => { caja.close(); caja.remove(); };
  const nombre = () => `${(p.titulo || "placa").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 40) || "placa"}`;
  const bCopiar = boton("Copiar", () => intentar(async () => { await navigator.clipboard.write([new ClipboardItem({ "image/png": await png() })]); aviso("Copiada. Pegala donde quieras.", "ok"); }), { ico: "copiar" });
  const bImprimir = boton("Imprimir", () => imprimirHoja(p.titulo || "Cartel", "body{margin:0}img{display:block;height:92vh;max-width:100%;margin:0 auto;object-fit:contain}", `<img src="${lienzo.toDataURL("image/png")}" alt="">`), { ico: "archivo" });
  const bBajar = boton("Bajar imagen", () => intentar(async () => {
    if (!video()) return descargar(`${nombre()}.png`, await png());
    if (armando) return;
    armando = true; bBajar.disabled = true;
    try {
      const v = await grabarVideo({ ...p, lista: [...p.lista] }, (k) => { bBajar.lastChild.textContent = `Armando… ${Math.round(k * 100)} %`; return lienzo.isConnected; });
      if (v) { descargar(`${nombre()}.mp4`, v); aviso("Listo, bajó el video. La música se la ponés al subirlo.", "ok"); }
    } finally { armando = false; bBajar.disabled = false; botones(); }
  }), { ico: "bajar", clase: "btn primario" });
  const modos = elegir([["quieta", "Imagen"], ["video", "Video"]], "modo", () => { botones(); pintar(); });
  const ventana = promo?.ventana, tituloCaja = el("h2");
  const botones = () => { const v = video(), t = v ? "Bajar video" : "Bajar imagen"; tituloCaja.textContent = ventana || (p.tipo === "qr" ? "Cartel con código QR" : v ? "Video para redes" : "Imagen para redes"); modos.hidden = p.tipo === "qr"; bCopiar.hidden = bImprimir.hidden = v; if (!armando) { bBajar.lastChild.textContent = t; bBajar.setAttribute("aria-label", t); } };
  caja.append(marcoNeg(tituloCaja, el("div", { className: "placa-partes" }, el("div", { className: "placa-controles" }, tipos, datos, bloque, colores, formas, el("div", { className: "fila" }, elegir([["post", "Publicación"], ["historia", "Historia"]], "medida"), modos)), lienzo),
    el("div", { className: "fila final" }, boton("Cerrar", cerrar), boton("Otra idea", () => { const c = p.color, f = p.forma; while (p.color === c && p.forma === f) { p.color = Math.floor(Math.random() * COLORES_PLACA.length); p.forma = FORMAS_PLACA[Math.floor(Math.random() * 3)][0]; } marcarColor(); formas.marcar(); pintar(); }, { ico: "rehacer" }),
      bCopiar, bImprimir, bBajar)));
  caja.addEventListener("cancel", (e) => { e.preventDefault(); cerrar(); });
  document.body.append(caja); marcarColor(); armar(); botones(); caja.showModal();
}
