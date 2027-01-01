"use strict";
// Currículum: se completa, se ve cómo queda y se baja en PDF con texto de verdad (se puede copiar y buscar). Todo en este aparato: no se manda nada.
// Lo usan Timai Desktop, el celular y timaitec.com/curriculum: por eso no depende de nada más.

const Curriculum = (() => {
  // ---- letras: Helvetica viene en todos los lectores de PDF. Anchos en milésimas, del espacio a la «~».
  const NORMAL = [278,278,355,556,556,889,667,191,333,333,389,584,278,333,278,278,556,556,556,556,556,556,556,556,556,556,278,278,584,584,584,556,1015,667,667,722,722,667,611,778,722,278,500,667,556,833,722,778,667,778,722,667,611,722,667,944,667,667,611,278,278,278,469,556,333,556,556,500,556,556,278,556,556,222,222,500,222,833,556,556,556,556,333,500,278,556,500,722,500,500,500,334,260,334,584];
  const NEGRITA = [278,333,474,556,556,889,722,238,333,333,389,584,278,333,278,278,556,556,556,556,556,556,556,556,556,556,333,333,584,584,584,611,975,722,722,722,722,667,611,778,722,278,556,722,611,833,722,778,667,778,722,667,611,722,667,944,667,667,611,333,278,333,584,556,333,556,611,556,611,556,333,611,611,278,278,556,278,889,611,611,611,611,389,556,333,611,556,778,556,556,500,389,280,389,584];
  const RAROS = { "–": [0x96, 556], "—": [0x97, 1000], "•": [0x95, 350], "“": [0x93, 333], "”": [0x94, 333], "‘": [0x91, 222], "’": [0x92, 222], "…": [0x85, 1000], "€": [0x80, 556], "·": [0xb7, 278], "«": [0xab, 556], "»": [0xbb, 556], "°": [0xb0, 400], "º": [0xba, 365], "ª": [0xaa, 370], "¿": [0xbf, 611], "¡": [0xa1, 333] };
  /** Lo que la letra del PDF no tiene (emojis, otros alfabetos) se saca; el resto queda igual. */
  const limpio = (t) => [...String(t ?? "").normalize("NFC").replace(/[\t\u00a0\u2000-\u200a\u202f]/g, " ")].filter((c) => { const n = c.codePointAt(0); return c === "\n" || (n >= 32 && n < 127) || (n >= 0xa1 && n <= 0xff) || RAROS[c]; }).join("");
  const ancho = (t, cuerpo, gruesa) => {
    const A = gruesa ? NEGRITA : NORMAL; let s = 0;
    for (const c of t) { const n = c.charCodeAt(0); s += n < 127 ? A[n - 32] || 0 : RAROS[c]?.[1] ?? A[c.normalize("NFD").charCodeAt(0) - 32] ?? 667; }
    return (s * cuerpo) / 1000;
  };
  /** En renglones que entran en `w`. Una palabra más larga que el renglón (un correo) se corta. */
  function renglones(t, w, cuerpo, gruesa) {
    const l = [];
    for (const parrafo of limpio(t).split("\n")) {
      let va = "";
      for (let p of parrafo.split(/ +/).filter(Boolean)) {
        if (va && ancho(`${va} ${p}`, cuerpo, gruesa) <= w) { va += ` ${p}`; continue; }
        if (va) l.push(va);
        while (ancho(p, cuerpo, gruesa) > w && p.length > 1) { let k = p.length - 1; while (k > 1 && ancho(p.slice(0, k), cuerpo, gruesa) > w) k--; l.push(p.slice(0, k)); p = p.slice(k); }
        va = p;
      }
      if (va) l.push(va);
    }
    return l;
  }

  const COLORES = [["Turquesa", "#0f766e"], ["Azul", "#1e4e8c"], ["Bordó", "#8a2540"], ["Verde", "#3f6b2f"], ["Gris", "#3c434a"]];
  const VACIO = { nombre: "", busca: "", tel: "", correo: "", zona: "", sobre: "", trabajos: [], estudios: [], sabe: [], idiomas: "", otros: "", foto: "", color: 0, forma: "costado" };
  const lleno = (d) => ({ ...VACIO, ...d, trabajos: (Array.isArray(d?.trabajos) ? d.trabajos : []).filter((x) => x && typeof x === "object").slice(0, 30), estudios: (Array.isArray(d?.estudios) ? d.estudios : []).filter((x) => x && typeof x === "object").slice(0, 30), sabe: (Array.isArray(d?.sabe) ? d.sabe : []).filter((x) => typeof x === "string").slice(0, 40), color: COLORES[d?.color] ? d.color : 0 });
  const W = 595, H = 842;   // A4 en puntos

  /** Dónde va cada cosa: una lista de hojas, cada una con textos, franjas y la foto. Con esto se dibuja la muestra y se arma el PDF, así son iguales. */
  function hojas(datos, foto = null) {
    const d = lleno(datos), color = COLORES[d.color][1], lado = d.forma === "costado", L = [[]], en = (n) => (L[n] ||= []);
    const M = 46, izq = lado ? 172 : 0;
    const columna = (x, w, y, tinta) => {
      const c = { n: 0, y, salto(alto) { if (c.y + alto > H - 44) { c.n++; c.y = 50; en(c.n); } },
        texto(t, cuerpo, { gruesa = 0, col = tinta, aire = 0, centro = 0, sangria = 0 } = {}) { for (const r of renglones(t, w - sangria, cuerpo, gruesa)) { c.salto(cuerpo * 1.36); c.y += cuerpo * 1.36; en(c.n).push({ t: r, x: centro ? x + (w - ancho(r, cuerpo, gruesa)) / 2 : x + sangria, y: c.y - cuerpo * 0.3, cuerpo, gruesa, col }); } c.y += aire; },
        titulo(t, col, raya) { c.salto(62); c.y += 10; c.texto(t.toUpperCase(), 10, { gruesa: 1, col }); if (raya) { en(c.n).push({ x, y: c.y + 2, w, h: 0.8, col: raya }); } c.y += 8; },
        punto(t, cuerpo) { c.salto(cuerpo * 1.4); en(c.n).push({ t: "•", x, y: c.y + cuerpo * 1.06, cuerpo, gruesa: 0, col: tinta }); c.texto(t, cuerpo, { sangria: 11, aire: 1.5 }); } };
      return c;
    };
    const contacto = [d.tel.replace(/^\s*(0?9\d)(\d{3})(\d{3})\s*$/, "$1 $2 $3"), d.correo, d.zona].map((x) => limpio(x).trim()).filter(Boolean), sabe = d.sabe.map((x) => limpio(x).trim()).filter(Boolean);
    const gris = "#5a6168", negro = "#1f2326", otros = limpio(d.otros).split("\n").map((x) => x.trim()).filter(Boolean), idiomas = limpio(d.idiomas).split(/\n|;/).map((x) => x.trim()).filter(Boolean);
    let c;
    if (lado) {
      const b = columna(24, izq - 48, 40, "#ffffff"), t = (x) => b.titulo(x, "#ffffff", "#ffffff66");
      if (foto) { en(0).push({ foto: 1, x: 36, y: 40, lado: 100 }); b.y = 154; }
      if (contacto.length) { t("Contacto"); contacto.forEach((x) => { let k = 9.5; if (!x.includes(" ")) while (k > 7.5 && ancho(x, k, 0) > izq - 48) k -= 0.25; b.texto(ancho(x, k, 0) > izq - 48 ? x.replace("@", "\n@") : x, k, { aire: 4 }); }); }
      if (sabe.length) { t("Lo que sé hacer"); sabe.forEach((x) => b.punto(x, 9.5)); }
      if (idiomas.length) { t("Idiomas"); idiomas.forEach((x) => b.texto(x, 9.5, { aire: 2 })); }
      c = columna(izq + 32, W - izq - 32 - 40, 40, negro);
      c.texto(d.nombre || "Tu nombre", 25, { gruesa: 1, col: color }); if (d.busca) c.texto(d.busca, 12, { col: gris, aire: 4 });
    } else {
      const conFoto = foto ? 104 : 0; c = columna(M, W - 2 * M - conFoto, 42, negro);
      if (foto) en(0).push({ foto: 1, x: W - M - 88, y: 44, lado: 88 });
      c.texto(d.nombre || "Tu nombre", 26, { gruesa: 1, col: color }); if (d.busca) c.texto(d.busca, 12.5, { col: gris }); c.y += 4;
      c.texto(contacto.join("  ·  "), 9.5, { col: gris, aire: 4 }); const y = Math.max(c.y, foto ? 140 : 0); c = columna(M, W - 2 * M, y, negro);
    }
    const seccion = (t) => c.titulo(t, color, "#d5d9dc");
    if (limpio(d.sobre).trim()) { seccion("Sobre mí"); c.texto(d.sobre, 10.5, { aire: 4 }); }
    const lista = (t, l) => {
      l = l.filter((x) => [x.que, x.donde, x.cuando, x.detalle].some((k) => limpio(k).trim())); if (!l.length) return;
      seccion(t);
      for (const x of l) {
        c.salto(44); if (limpio(x.que).trim()) c.texto(x.que, 11, { gruesa: 1 });
        const abajo = [x.donde, x.cuando].map((k) => limpio(k).trim()).filter(Boolean).join("  ·  "); if (abajo) c.texto(abajo, 9.5, { col: gris, aire: 1 });
        const r = limpio(x.detalle).split("\n").map((k) => k.replace(/^[\s•\-*]+/, "").trim()).filter(Boolean); if (r.length === 1) c.texto(r[0], 10); else r.forEach((k) => c.punto(k, 10)); c.y += 7;
      }
    };
    lista(d.nunca ? "Actividades y experiencia" : "Experiencia", d.trabajos); lista("Estudios y cursos", d.estudios);
    if (!lado && sabe.length) { seccion("Lo que sé hacer"); c.texto(sabe.join("  ·  "), 10.5, { aire: 4 }); }
    if (!lado && idiomas.length) { seccion("Idiomas"); c.texto(idiomas.join("  ·  "), 10.5, { aire: 4 }); }
    if (otros.length) { seccion("Otros datos"); otros.length === 1 ? c.texto(otros[0], 10.5) : otros.forEach((x) => c.punto(x, 10.5)); }
    if (lado) L.forEach((h) => h.unshift({ x: 0, y: 0, w: izq, h: H, col: color }));
    return L;
  }

  function dibujar(lienzo, hoja, foto, k = 1.6) {
    lienzo.width = Math.round(W * k); lienzo.height = Math.round(H * k);
    const x = lienzo.getContext("2d"); x.scale(k, k); x.fillStyle = "#fff"; x.fillRect(0, 0, W, H); x.textBaseline = "alphabetic";
    for (const o of hoja) {
      if (o.foto) { if (foto) x.drawImage(foto, o.x, o.y, o.lado, o.lado); continue; }
      x.fillStyle = o.col;
      if (o.t == null) x.fillRect(o.x, o.y, o.w, o.h); else { x.font = `${o.gruesa ? 700 : 400} ${o.cuerpo}px Helvetica, Arial, "Liberation Sans", sans-serif`; x.fillText(o.t, o.x, o.y, ancho(o.t, o.cuerpo, o.gruesa) + 0.5); }
    }
  }

  /** El PDF. `jpg` es la foto ya cuadrada: {bytes, lado}. */
  function pdf(L, titulo, jpg = null) {
    const partes = [], donde = [0], enc = new TextEncoder(); let largo = 0;
    const va = (x) => { const b = typeof x === "string" ? Uint8Array.from(x, (c) => c.charCodeAt(0) & 255) : x; partes.push(b); largo += b.length; };
    const objeto = (n, cab, cuerpo) => { donde[n] = largo; va(`${n} 0 obj\n`); if (cuerpo) { va(`<< ${cab} /Length ${cuerpo.length} >>\nstream\n`); va(cuerpo); va("\nendstream"); } else va(cab); va("\nendobj\n"); };
    const num = (n) => String(Math.round(n * 100) / 100), rgb = (c) => { const mezcla = c.length > 7 ? parseInt(c.slice(7), 16) / 255 : 1; return [1, 3, 5].map((i) => num((parseInt(c.slice(i, i + 2), 16) / 255) * mezcla + (mezcla < 1 ? (1 - mezcla) * 0.35 : 0))).join(" "); };
    const hexa = (t) => [...t].map((c) => (RAROS[c]?.[0] ?? c.charCodeAt(0)).toString(16).padStart(2, "0")).join("");
    va("%PDF-1.4\n%\xe2\xe3\xcf\xd3\n");
    const base = 6, hojasN = L.map((_, i) => base + i * 2);
    objeto(1, `<< /Type /Catalog /Pages 2 0 R /Lang (es-UY) >>`); objeto(2, `<< /Type /Pages /Kids [${hojasN.map((n) => `${n} 0 R`).join(" ")}] /Count ${L.length} >>`);
    objeto(3, "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"); objeto(4, "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>");
    objeto(5, `<< /Title <feff${[...titulo].map((c) => [...Array(c.length)].map((_, i) => c.charCodeAt(i).toString(16).padStart(4, "0")).join("")).join("")}> /Producer (Timai) >>`);
    const nFoto = base + L.length * 2;
    L.forEach((h, i) => {
      let s = "";
      for (const o of h) {
        if (o.foto) { if (jpg) s += `q ${num(o.lado)} 0 0 ${num(o.lado)} ${num(o.x)} ${num(H - o.y - o.lado)} cm /F Do Q\n`; }
        else if (o.t == null) s += `${rgb(o.col)} rg ${num(o.x)} ${num(H - o.y - o.h)} ${num(o.w)} ${num(o.h)} re f\n`;
        else s += `BT /${o.gruesa ? "N" : "L"} ${num(o.cuerpo)} Tf ${rgb(o.col)} rg ${num(o.x)} ${num(H - o.y)} Td <${hexa(o.t)}> Tj ET\n`;
      }
      objeto(hojasN[i], `<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${W} ${H}] /Resources << /Font << /L 3 0 R /N 4 0 R >>${jpg ? ` /XObject << /F ${nFoto} 0 R >>` : ""} >> /Contents ${hojasN[i] + 1} 0 R >>`); objeto(hojasN[i] + 1, "", enc.encode(s));
    });
    if (jpg) objeto(nFoto, `/Type /XObject /Subtype /Image /Width ${jpg.lado} /Height ${jpg.lado} /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode`, jpg.bytes);
    const inicio = largo; va(`xref\n0 ${donde.length}\n0000000000 65535 f \n${donde.slice(1).map((n) => `${String(n).padStart(10, "0")} 00000 n \n`).join("")}trailer\n<< /Size ${donde.length} /Root 1 0 R /Info 5 0 R >>\nstartxref\n${inicio}\n%%EOF\n`);
    return new Blob(partes, { type: "application/pdf" });
  }

  /** «Haceme un currículum», «ayudame a armar un cv, nunca trabajé»: null si no lo pide, o { nunca }. */
  function pide(texto) {
    const t = String(texto || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/\s+/g, " ").trim();
    if (!t || t.length > 140 || !/\b(cv|curriculum(s| vitae)?|curriculo)\b/.test(t)) return null;
    if (/\b(que es|que significa|por ?que|revis\w*|correg\w*|corrig\w*|mejor\w*|traduc\w*|traduz\w*|ingles|resum\w*|leel?e|lee|carta|mail|correo|correos|consejos?|pagina|web|html|app|codigo|recibi|entrevista|borr\w*|elimin\w*|abri\w*|busca\w*|no quiero)\b/.test(t)) return null;
    if (!/\b(hac\w*|hag\w*|arm\w*|cre\w*|escrib\w*|redact\w*|prepar\w*|gener\w*|quiero|quisiera|necesito|preciso|ayuda\w*|dame|completar|llenar)\b/.test(t) && !/^(mi |un |el )?(cv|curriculum( vitae)?)[.!]*$/.test(t)) return null;
    return { nunca: /\b(nunca (he )?trabaj\w*|sin experiencia|no tengo experiencia|primer (trabajo|empleo)|no trabaje nunca)\b/.test(t) };
  }

  // ---------------------------------------------------------------- la pantalla
  const IDEAS = ["Atención al público", "Manejo de caja", "Trabajo en equipo", "Puntualidad", "Word y Excel", "Redes sociales", "Cocina", "Limpieza", "Cuidado de niños", "Reparto", "Ventas", "Aprendo rápido"];
  const FRASES = ["Soy responsable y puntual. Me gusta trabajar con gente y aprendo rápido.", "Busco mi primer trabajo. Tengo ganas de aprender y disponibilidad para empezar enseguida.", "Tengo experiencia en atención al público y me manejo bien cuando hay mucho trabajo."];

  function montar(raiz, { clave = "timai-cv", nunca = null, compartir = false, descargar = null } = {}) {
    const el = (t, p = {}, ...h) => { const e = document.createElement(t); for (const [k, v] of Object.entries(p)) k.includes("-") || k === "role" ? e.setAttribute(k, v) : (e[k] = v); e.append(...h.flat().filter((x) => x != null && x !== "")); return e; };
    const leido = () => { try { const x = JSON.parse(localStorage.getItem(clave)); return x && typeof x === "object" ? x : null; } catch { return null; } };
    let d = lleno(leido() || {}), foto = null, turno = 0, reloj = 0; if (nunca && !d.trabajos.length) d.nunca = true;
    const estado = el("p", { className: "cv-aviso", role: "status" }), decir = (t) => { estado.textContent = t; };
    const muestra = el("div", { className: "cv-hojas" }), form = el("div", { className: "cv-datos" }), cuantas = el("p", { className: "cv-nota" });
    const guardar = () => { try { localStorage.setItem(clave, JSON.stringify(d)); } catch { /* sin lugar o en incógnito: igual se puede bajar */ } };
    const cambio = () => { clearTimeout(reloj); reloj = setTimeout(() => { guardar(); pintar(); }, 180); };
    const campo = (t, donde, k, extra = {}, ayuda = "") => { const { filas, ...mas } = extra, i = el(filas ? "textarea" : "input", { value: donde[k] || "", autocomplete: "off", maxLength: filas ? 4000 : 120, ...(filas ? { rows: filas } : {}), ...mas }); i.oninput = () => { donde[k] = i.value; cambio(); }; return el("label", { className: "cv-campo" }, el("span", { textContent: t }), i, ayuda ? el("small", { textContent: ayuda }) : null); };
    const btn = (t, f, c = "") => el("button", { type: "button", className: `cv-btn ${c}`, textContent: t, onclick: f });

    function pintar() {
      const yo = ++turno, L = hojas(d, foto); if (yo !== turno) return;
      muestra.replaceChildren(...L.map((h, i) => { const c = el("canvas", { role: "img", "aria-label": `Así queda la hoja ${i + 1} de tu currículum` }); dibujar(c, h, foto); return c; }));
      cuantas.textContent = L.length > 1 ? `Son ${L.length} hojas. Conviene que entre en una: acortá lo menos importante.` : "Entra en una hoja, que es lo ideal.";
    }
    async function ponerFoto(archivo) {
      try { const im = await createImageBitmap(archivo), n = Math.min(im.width, im.height), c = el("canvas", { width: 420, height: 420 }), x = c.getContext("2d"); x.fillStyle = "#fff"; x.fillRect(0, 0, 420, 420); x.imageSmoothingQuality = "high"; x.drawImage(im, (im.width - n) / 2, Math.max(0, (im.height - n) * 0.25), n, n, 0, 0, 420, 420); d.foto = c.toDataURL("image/jpeg", 0.88); foto = c; guardar(); armar(); }
      catch { decir("No pude abrir esa foto. Probá con un JPG o un PNG."); }
    }
    const lista = (l, textos, otro) => {
      const caja = el("div", { className: "cv-lista" });
      const pintarla = (foco) => { caja.replaceChildren(...l.map((x, i) => el("div", { className: "cv-uno" }, campo(textos[0][0], x, "que", { placeholder: textos[0][1] }), campo(textos[1][0], x, "donde", { placeholder: textos[1][1] }), campo("¿Cuándo?", x, "cuando", { placeholder: textos[2] }), textos[3] ? campo(textos[3][0], x, "detalle", { filas: 2, placeholder: textos[3][1] }) : null,
        el("div", { className: "cv-fila" }, i ? btn("Subir", () => { [l[i - 1], l[i]] = [l[i], l[i - 1]]; pintarla(); cambio(); }, "chico") : null, btn("Sacar", () => { l.splice(i, 1); pintarla(); cambio(); }, "chico")))), btn(otro, () => { l.push({}); pintarla(true); cambio(); })); if (foco) caja.children[l.length - 1].querySelector("input").focus(); };
      pintarla(); return caja;
    };
    function armar() {
      const archivo = el("input", { type: "file", accept: "image/*", hidden: true, "aria-label": "Elegir una foto" }); archivo.onchange = () => { if (archivo.files[0]) ponerFoto(archivo.files[0]); archivo.value = ""; };
      const sabe = el("div", { className: "cv-fichas" }), otra = el("input", { placeholder: "Otra cosa que sabés hacer", "aria-label": "Otra cosa que sabés hacer", maxLength: 60, autocomplete: "off" });
      const fichas = () => sabe.replaceChildren(...[...new Set([...IDEAS, ...d.sabe])].map((t) => { const b = btn(t, () => { d.sabe = d.sabe.includes(t) ? d.sabe.filter((x) => x !== t) : [...d.sabe, t]; fichas(); cambio(); }, "ficha"); b.setAttribute("aria-pressed", String(d.sabe.includes(t))); return b; })); fichas();
      const sumar = () => { const t = otra.value.trim(); if (!t) return otra.focus(); if (!d.sabe.includes(t)) d.sabe.push(t); otra.value = ""; fichas(); cambio(); }; otra.onkeydown = (e) => { if (e.key === "Enter") { e.preventDefault(); sumar(); } };
      const nuncaT = el("input", { type: "checkbox", checked: !!d.nunca }); nuncaT.onchange = () => { d.nunca = nuncaT.checked; armar(); cambio(); };
      const sobre = campo("Contá en dos renglones quién sos", d, "sobre", { filas: 3, maxLength: 600 });
      const formas = el("div", { className: "cv-fila", role: "group", "aria-label": "Diseño" }, [["costado", "Con franja"], ["simple", "Simple"]].map(([k, t]) => { const b = btn(t, () => { d.forma = k; armar(); cambio(); }, "ficha"); b.setAttribute("aria-pressed", String(d.forma === k)); return b; }));
      const colores = el("div", { className: "cv-fila", role: "group", "aria-label": "Color" }, COLORES.map(([n, c], i) => { const b = el("button", { type: "button", className: "cv-color", title: n, onclick: () => { d.color = i; armar(); cambio(); } }); b.style.background = c; b.setAttribute("aria-label", n); b.setAttribute("aria-pressed", String(d.color === i)); return b; }));
      form.replaceChildren(
        el("section", {}, el("h2", { textContent: "Tus datos" }), campo("Nombre y apellido", d, "nombre", { maxLength: 70 }), campo("¿Qué trabajo buscás?", d, "busca", { placeholder: "Cajero, reparto, administrativo…", maxLength: 90 }), campo("Teléfono", d, "tel", { inputMode: "tel", maxLength: 40 }), campo("Correo", d, "correo", { inputMode: "email", maxLength: 80 }), campo("Barrio o ciudad", d, "zona", { maxLength: 60 }, "Con el barrio alcanza: no pongas tu dirección ni tu cédula."),
          el("div", { className: "cv-fila" }, btn(d.foto ? "Cambiar la foto" : "Agregar una foto", () => archivo.click()), d.foto ? btn("Sacarla", () => { d.foto = ""; foto = null; guardar(); armar(); }) : null, archivo), el("p", { className: "cv-nota", textContent: "La foto es opcional. Si no te la piden, mejor sin foto." })),
        el("section", {}, el("h2", { textContent: "Sobre vos" }), sobre, el("div", { className: "cv-fichas" }, FRASES.map((f, i) => btn(["Responsable", "Primer trabajo", "Con experiencia"][i], () => { d.sobre = f; sobre.querySelector("textarea").value = f; cambio(); }, "chico"))), el("p", { className: "cv-nota", textContent: "Son ejemplos: dejá solo lo que sea cierto y cambialo con tus palabras." })),
        el("section", {}, el("h2", { textContent: d.nunca ? "Cosas que hiciste" : "Trabajos" }), el("label", { className: "cv-tilde" }, nuncaT, el("span", { textContent: "Nunca trabajé" })), d.nunca ? el("p", { className: "cv-nota", textContent: "También vale: ayudar en un negocio de la familia, cuidar niños, un proyecto del liceo, una rifa, un equipo, un voluntariado." }) : el("p", { className: "cv-nota", textContent: "Primero el más nuevo." }),
          lista(d.trabajos, d.nunca ? [["¿Qué hiciste?", "Ayudar en el almacén de mi familia"], ["¿Dónde?", "Almacén El Sol"], "Veranos de 2025 y 2026", ["Contalo un poco", "Atendía, cobraba y reponía"]] : [["Puesto", "Cajero"], ["¿Dónde?", "Autoservicio El Sol"], "Marzo 2024 – hoy", ["¿Qué hacías? Un renglón por tarea", "Cobro y cierre de caja\nReposición"]], d.nunca ? "Agregar algo que hice" : "Agregar un trabajo")),
        el("section", {}, el("h2", { textContent: "Estudios y cursos" }), lista(d.estudios, [["¿Qué estudiaste?", "Bachillerato"], ["¿Dónde?", "Liceo o UTU"], "2022 – 2025, o «cursando»", null], "Agregar un estudio")),
        el("section", {}, el("h2", { textContent: "Lo que sabés hacer" }), el("p", { className: "cv-nota", textContent: "Tocá las que sean ciertas." }), sabe, el("div", { className: "cv-fila" }, otra, btn("Agregar", sumar)), campo("Idiomas", d, "idiomas", { placeholder: "Inglés básico; portugués" }), campo("Otros datos", d, "otros", { filas: 2, placeholder: "Libreta de conducir A\nDisponibilidad de lunes a sábado" })),
        el("section", {}, el("h2", { textContent: "Cómo se ve" }), formas, colores));
      pintar();
    }
    let avisado = "";
    async function hacer() {
      if (!limpio(d.nombre).trim()) { decir("Falta tu nombre."); form.querySelector("input").focus(); return null; }
      if (!limpio(d.tel).trim() && !limpio(d.correo).trim()) { decir("Poné un teléfono o un correo, así te pueden llamar."); form.querySelectorAll("input")[2].focus(); return null; }
      const correo = limpio(d.correo).trim();
      if (correo && correo !== avisado && !/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(correo)) { avisado = correo; decir(`Mirá el correo: «${correo}» parece incompleto. Si está bien, tocá de nuevo.`); form.querySelectorAll("input")[3].focus(); return null; }
      const nombre = `CV ${limpio(d.nombre).replace(/[\\/:*?"<>|\n]+/g, " ").replace(/\s+/g, " ").trim()}`; let jpg = null;
      if (foto) jpg = { lado: 420, bytes: Uint8Array.from(atob(d.foto.split(",")[1]), (c) => c.charCodeAt(0)) };
      return { nombre: `${nombre}.pdf`, blob: pdf(hojas(d, foto), nombre, jpg) };
    }
    const bajar = async () => { const r = await hacer(); if (!r) return; if (descargar) { descargar(r.nombre, r.blob); return decir("Listo, quedó en Descargas."); } const u = URL.createObjectURL(r.blob); el("a", { href: u, download: r.nombre }).click(); setTimeout(() => URL.revokeObjectURL(u), 60000); decir("Listo, quedó en tus descargas."); };
    const mandar = async () => { const r = await hacer(); if (!r) return; const f = new File([r.blob], r.nombre, { type: "application/pdf" }); try { await navigator.share({ files: [f] }); } catch (e) { if (e.name !== "AbortError") bajar(); } };
    const puede = compartir && (() => { try { return navigator.canShare?.({ files: [new File(["x"], "a.pdf", { type: "application/pdf" })] }); } catch { return false; } })();
    const vaciar = () => { const antes = d; d = lleno({ color: d.color, forma: d.forma }); foto = null; guardar(); armar(); estado.replaceChildren("Empezaste de cero. ", btn("Volver atrás", () => { d = antes; guardar(); abrirFoto(); estado.textContent = ""; }, "chico")); };
    const abrirFoto = async () => { foto = null; if (/^data:image\/jpeg;base64,/.test(d.foto)) try { const im = new Image(); im.src = d.foto; await im.decode(); foto = im; } catch { d.foto = ""; } armar(); };
    raiz.append(el("div", { className: "cv" }, form, el("div", { className: "cv-vista" }, muestra, cuantas, el("div", { className: "cv-fila" }, btn("Bajar el PDF", bajar, "primario"), puede ? btn("Compartir", mandar) : null, btn("Empezar de cero", vaciar)), estado)));
    armar(); abrirFoto();
    return { salir() { clearTimeout(reloj); guardar(); }, datos: () => d };
  }
  return { montar, hojas, pdf, pide, ancho, renglones, limpio, dibujar };
})();

if (typeof Vistas !== "undefined") Vistas.curriculum = {
  montar(raiz) {
    const llega = app.cvLlega; app.cvLlega = null;
    raiz.append(cabecera("Currículum", "Completalo, mirá cómo queda y bajalo en PDF. Tus datos quedan en este aparato: no se mandan a ningún lado."));
    return Curriculum.montar(raiz, { descargar, compartir: !!app.celular, nunca: llega?.nunca });
  },
};
else if (document.getElementById("cv")) Curriculum.montar(document.getElementById("cv"), { compartir: /Android|iPhone|iPad/.test(navigator.userAgent) });
