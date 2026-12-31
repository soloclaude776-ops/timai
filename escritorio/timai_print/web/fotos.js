"use strict";
// Fotos: achicar, cambiar la medida o el formato, sacar un fondo parejo y juntarlas en un PDF. Todo se hace en este aparato, sin IA y sin mandar nada.

const Retoque = (() => {
  const LADO_MAX = 6000;
  const lienzo = (w, h) => { const c = el("canvas", { width: Math.max(1, Math.round(w)), height: Math.max(1, Math.round(h)) }), x = c.getContext("2d", { willReadFrequently: true }); x.imageSmoothingQuality = "high"; return [c, x]; };
  const peso = (n) => (n < 1024 * 1000 ? `${Math.max(1, Math.round(n / 1024))} KB` : `${(n / 1048576).toLocaleString("es-UY", { maximumFractionDigits: 1 })} MB`);

  async function abrir(archivo) {
    try { return await createImageBitmap(archivo); }
    catch (_) { throw new Error(/\.(heic|heif)$/i.test(archivo.name || "") ? `«${archivo.name}» está en el formato de iPhone (HEIC), que no puedo abrir. Guardala como JPG y probá de nuevo.` : `No pude abrir «${archivo.name || "esa foto"}». Probá con JPG, PNG o WebP.`); }
  }
  /** La foto derecha (con sus giros) y con el lado más largo de hasta `lado`. Al bajar mucho va de a mitades: así no queda serruchada. */
  function poner(img, giro = 0, lado = LADO_MAX) {
    const k = Math.min(1, lado / Math.max(img.width, img.height));
    let fuente = img, w = img.width, h = img.height;
    while (w * 0.5 > img.width * k && w > 2 && h > 2) { const [c, x] = lienzo(w / 2, h / 2); x.drawImage(fuente, 0, 0, c.width, c.height); fuente = c; w = c.width; h = c.height; }
    const W = Math.max(1, Math.round(img.width * k)), H = Math.max(1, Math.round(img.height * k)), acostada = giro % 180 !== 0, [c, x] = lienzo(acostada ? H : W, acostada ? W : H);
    x.translate(c.width / 2, c.height / 2); x.rotate((giro * Math.PI) / 180); x.drawImage(fuente, -W / 2, -H / 2, W, H);
    return c;
  }
  /** A una medida justa. `modo`: recortar (llena y corta lo que sobra), blanco o difuminado (entra entera y se rellena). */
  function aMedida(c, w, h, modo) {
    const [d, x] = lienzo(w, h), lleno = Math.max(w / c.width, h / c.height), entero = Math.min(w / c.width, h / c.height);
    const dibujar = (k) => x.drawImage(c, (w - c.width * k) / 2, (h - c.height * k) / 2, c.width * k, c.height * k);
    if (modo === "recortar") return dibujar(lleno), d;
    x.fillStyle = "#ffffff"; x.fillRect(0, 0, w, h);
    if (modo === "difuminado") { x.filter = `blur(${Math.round(Math.max(w, h) / 30)}px) brightness(.85)`; dibujar(lleno * 1.12); x.filter = "none"; }
    dibujar(entero);
    return d;
  }
  const tieneHuecos = (c) => { const d = c.getContext("2d").getImageData(0, 0, c.width, c.height).data; for (let i = 3; i < d.length; i += 4) if (d[i] < 250) return true; return false; };
  /** Un JPG no puede ser transparente: lo que está vacío queda blanco, no negro. */
  function sobreBlanco(c) { const [d, x] = lienzo(c.width, c.height); x.fillStyle = "#ffffff"; x.fillRect(0, 0, d.width, d.height); x.drawImage(c, 0, 0); return d; }
  const aBlob = (c, tipo, q) => new Promise((ok, mal) => c.toBlob((b) => (b ? ok(b) : mal(new Error("La foto es demasiado grande para este aparato."))), tipo, q));

  /** El archivo final. Con `tope` (en bytes) baja primero la calidad y después la medida, hasta que entre. */
  async function guardar(c, tipo, tope = 0) {
    if (tipo === "image/jpeg") c = sobreBlanco(c);
    let b = await aBlob(c, tipo, 0.88);
    if (!tope || b.size <= tope) return { blob: b, w: c.width, h: c.height };
    for (let vuelta = 0; vuelta < 12; vuelta++) {
      if (tipo !== "image/png") {
        let bien = null, a = 0.4, z = 0.88;
        for (let i = 0; i < 5; i++) { const q = (a + z) / 2, x = await aBlob(c, tipo, q); if (x.size <= tope) { bien = x; a = q; } else z = q; }
        if (bien) return { blob: bien, w: c.width, h: c.height };
      }
      c = poner(c, 0, Math.max(c.width, c.height) * Math.min(0.85, Math.max(0.5, Math.sqrt(tope / b.size) * 1.1)));
      b = await aBlob(c, tipo, 0.7);
      if (b.size <= tope) return { blob: b, w: c.width, h: c.height };
    }
    return { blob: b, w: c.width, h: c.height };
  }

  /** Saca un fondo parejo: arranca de los bordes y borra lo que se parece al color del borde. Devuelve {lienzo, parejo (0 a 1), sacado (0 a 1)}. */
  function sinFondo(origen, tolerancia = 40, huecos = false) {
    const [c, x] = lienzo(origen.width, origen.height); x.drawImage(origen, 0, 0);
    const w = c.width, h = c.height, im = x.getImageData(0, 0, w, h), d = im.data, borde = [];
    for (let i = 0; i < w; i++) borde.push(i, (h - 1) * w + i);
    for (let j = 1; j < h - 1; j++) borde.push(j * w, j * w + w - 1);
    const medio = (k) => borde.map((p) => d[p * 4 + k]).sort((a, b) => a - b)[borde.length >> 1], [R, G, B] = [medio(0), medio(1), medio(2)];
    const lejos = (p) => { const i = p * 4; return d[i + 3] < 8 ? 0 : Math.sqrt(((d[i] - R) ** 2 * 2 + (d[i + 1] - G) ** 2 * 4 + (d[i + 2] - B) ** 2 * 3) / 9) * 1.732; };
    const fuera = new Uint8Array(w * h), pila = new Int32Array(w * h);
    let n = 0, sacado = 0;
    const probar = (p) => { if (!fuera[p] && lejos(p) <= tolerancia) { fuera[p] = 1; pila[n++] = p; } };
    borde.forEach(probar);
    const parejo = borde.filter((p) => fuera[p]).length / borde.length;
    while (n) { const p = pila[--n], i = p % w; if (i) probar(p - 1); if (i < w - 1) probar(p + 1); if (p >= w) probar(p - w); if (p < w * (h - 1)) probar(p + w); }
    if (huecos) for (let p = 0; p < fuera.length; p++) if (!fuera[p] && lejos(p) <= tolerancia * 0.6) fuera[p] = 1;
    // El borde es mezcla de la cosa y del fondo. Con el color de un poco más adentro se saca cuánto hay de cada uno: queda fundido y sin halo.
    const VUELTA = []; for (let j = -4; j <= 4; j++) for (let i = -4; i <= 4; i++) if (i || j) VUELTA.push([i, j]);
    const capa = new Uint8Array(w * h);
    for (let v = 1; v <= 3; v++) for (let p = 0; p < capa.length; p++) if (!fuera[p] && !capa[p]) {
      const i = p % w, va = (q) => (v === 1 ? fuera[q] : capa[q] === v - 1);
      if ((i && va(p - 1)) || (i < w - 1 && va(p + 1)) || (p >= w && va(p - w)) || (p < w * (h - 1) && va(p + w))) capa[p] = v;
    }
    const viejo = d.slice();
    for (let p = 0; p < fuera.length; p++) {
      const q = p * 4;
      if (fuera[p]) { d[q + 3] = 0; sacado++; continue; }
      if (!capa[p]) continue;
      const i = p % w, j = (p - i) / w; let n = 0, r = 0, g = 0, z = 0;
      for (const [a, e] of VUELTA) { const I = i + a, J = j + e; if (I < 0 || J < 0 || I >= w || J >= h) continue; const o = J * w + I; if (!fuera[o] && !capa[o]) { n++; r += viejo[o * 4]; g += viejo[o * 4 + 1]; z += viejo[o * 4 + 2]; } }
      if (!n) continue;   // algo muy finito: se deja como está
      const F = [r / n - R, g / n - G, z / n - B], C = [viejo[q] - R, viejo[q + 1] - G, viejo[q + 2] - B], largo = F[0] ** 2 + F[1] ** 2 + F[2] ** 2;
      if (largo < 900) continue;
      const a = (C[0] * F[0] + C[1] * F[1] + C[2] * F[2]) / largo, resto = Math.hypot(C[0] - F[0] * a, C[1] - F[1] * a, C[2] - F[2] * a);
      if (a >= 0.97 || resto > 40) continue;   // es de la cosa, o es otro color: no se toca
      const k = Math.max(0, a); d[q] = F[0] + R; d[q + 1] = F[1] + G; d[q + 2] = F[2] + B; d[q + 3] = Math.round(viejo[q + 3] * k);
    }
    x.putImageData(im, 0, 0);
    return { lienzo: c, parejo, sacado: sacado / fuera.length };
  }

  /** Un PDF con las fotos ([{bytes: JPG, w, h}]). `hoja`: "a4" o "justa" (del tamaño de cada foto). `porHoja`: 1, 2 o 4. */
  function pdf(fotos, { hoja = "a4", porHoja = 1, margen = 28 } = {}) {
    const cod = new TextEncoder(), partes = [], lugares = [];
    let largo = 0;
    const va = (x) => { const b = typeof x === "string" ? cod.encode(x) : x; partes.push(b); largo += b.length; };
    const objeto = (n, ...xs) => { lugares[n] = largo; va(`${n} 0 obj\n`); xs.forEach(va); va("\nendobj\n"); };
    const cada = hoja === "a4" ? porHoja : 1, hojas = []; for (let i = 0; i < fotos.length; i += cada) hojas.push(fotos.slice(i, i + cada));
    va("%PDF-1.4\n"); va(new Uint8Array([37, 226, 227, 207, 211, 10]));
    const idHoja = (i) => 3 + i * 2, idFoto = (i) => 3 + hojas.length * 2 + i, f2 = (v) => v.toFixed(2);
    objeto(1, "<< /Type /Catalog /Pages 2 0 R >>");
    objeto(2, `<< /Type /Pages /Count ${hojas.length} /Kids [${hojas.map((_, i) => `${idHoja(i)} 0 R`).join(" ")}] >>`);
    hojas.forEach((l, i) => {
      let W = 595.28, H = 841.89, m = margen;
      if (hoja !== "a4") { const k = 595.28 / Math.min(l[0].w, l[0].h); W = Math.min(14000, l[0].w * k); H = Math.min(14000, l[0].h * k); m = 0; }
      else if (cada === 1 && l[0].w > l[0].h) [W, H] = [H, W];
      const cols = cada === 4 ? 2 : 1, filas = cada === 1 ? 1 : 2, aire = cada > 1 ? 14 : 0, cw = (W - m * 2 - aire * (cols - 1)) / cols, ch = (H - m * 2 - aire * (filas - 1)) / filas;
      const dibujo = l.map((f, j) => {
        const k = Math.min(cw / f.w, ch / f.h), w = f.w * k, h = f.h * k, x = m + (j % cols) * (cw + aire) + (cw - w) / 2, y = H - m - Math.floor(j / cols) * (ch + aire) - ch + (ch - h) / 2;
        return `q ${f2(w)} 0 0 ${f2(h)} ${f2(x)} ${f2(y)} cm /F${j} Do Q`;
      }).join("\n");
      objeto(idHoja(i), `<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${f2(W)} ${f2(H)}] /Contents ${idHoja(i) + 1} 0 R /Resources << /XObject << ${l.map((_, j) => `/F${j} ${idFoto(i * cada + j)} 0 R`).join(" ")} >> >> >>`);
      objeto(idHoja(i) + 1, `<< /Length ${dibujo.length} >>\nstream\n${dibujo}\nendstream`);
    });
    fotos.forEach((f, i) => objeto(idFoto(i), `<< /Type /XObject /Subtype /Image /Width ${f.w} /Height ${f.h} /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length ${f.bytes.length} >>\nstream\n`, f.bytes, "\nendstream"));
    const indice = largo;
    va(`xref\n0 ${lugares.length}\n0000000000 65535 f \n${lugares.slice(1).map((n) => `${String(n).padStart(10, "0")} 00000 n \n`).join("")}trailer\n<< /Size ${lugares.length} /Root 1 0 R >>\nstartxref\n${indice}\n%%EOF\n`);
    return new Blob(partes, { type: "application/pdf" });
  }
  return { abrir, poner, aMedida, tieneHuecos, guardar, sinFondo, pdf, peso, LADO_MAX };
})();

/** «Pasá estas fotos a PDF», «que pese menos de 300 KB», «sacale el fondo»: qué hacer en Fotos, o null si no es para acá.
    Sin fotos puestas solo vale en una charla nueva: en una empezada, «la foto» puede ser la de una página o un diseño. */
function pideFotos(texto, adjuntos = [], nueva = true) {
  const t = String(texto || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/\s+/g, " ").trim(), con = adjuntos.length > 0;
  if (!t || t.length > 160 || (con ? !adjuntos.every((a) => a.imagen) : !nueva)) return null;
  const foto = /\b(fotos?|fotitos?|imagen(es)?|capturas?|selfies?)\b/.test(t);
  if (!foto && !con) return null;
  if (/\b(por ?que|que es|que son|quien|cuando|donde|cuant[oa]s?|explica\w*|contame|describi\w*|traduc\w*|resum\w*|transcrib\w*|leeme|codigo|programa|script|python|excel|word|pagina|sitio|web|app|diseno|logo|cartel|flyer|folleto|video|tarjetas?|impresora|textos?|letras?|titulos?|parrafos?|dibuj\w*|genera\w*|crea\w*|inventa\w*|no (quiero|hace falta|me))\b/.test(t.replace(/\bwebp\b/g, ""))) return null;
  if (/^(como|se puede)\b/.test(t) && con) return null;
  const pide = (r) => r.test(t), m = t.match(/(\d+(?:[.,]\d+)?) ?(kb|kilobytes?|kilos?|k|mb|megas?|megabytes?|m)\b/), r = {};
  if (pide(/\bpdf\b/)) {
    if (pide(/\b(del?|desde( el| un)?) pdf\b/) || !(pide(/\b(pas|junt|conv|un[ie]|met|pon|pong|hac|hag|arm|quer|quier|nec|guard|combin|mand)\w*\b/) || (con && t.length < 25))) return null;
    r.que = "pdf"; const h = t.match(/\b(dos|2|cuatro|4) (fotos |imagenes )?(por|en cada) (hoja|pagina)\b/); if (h) r.porHoja = /dos|2/.test(h[1]) ? 2 : 4;
  } else if (pide(/\b(sac|saq|quit|borr|elimin)\w*\b.{0,25}\bfondo\b/) || (con && pide(/^sin (el )?fondo$/))) r.que = "fondo";
  else if (pide(/\b(achic|achiq|comprim|reduc|reduz)\w*\b/) || pide(/\bpes(e|en|ar?|an)\b.{0,12}\bmenos\b/) || pide(/\bbaj\w* (el|de) peso\b/) || (m && pide(/\b(menos de|maximo|hasta|no pas\w+ de)\b/) && pide(/\b(pes\w*|dej\w*|pon\w*)\b/))) r.que = "achicar";
  else if (pide(/\b(medida|tamano|formato) (de|para|del?) (una |un |la |el )?(historia|estado|perfil|publicacion|portada|posteo)\b|\b(cuadrad[ao]s?)\b/) && pide(/\b(pas|pon|dej|hac|hag|recort|cort|dal|dame|quier|nec)\w*\b/)) {
    r.que = "medida"; r.medida = pide(/historia|estado/) ? "historia" : pide(/portada/) ? "portada" : pide(/publicacion|posteo/) ? "vertical" : "cuadrada";
  } else if (!pide(/\b(pas|conv|guard|pon|quier|nec|dej)\w*\b.{0,30}\b(a|en|como) (formato )?(jpe?g|png|webp)\b/)) return null;
  else { r.que = "achicar"; r.lado = 0; }
  const f = t.match(/\b(jpe?g|png|webp)\b(?!.*\b(jpe?g|png|webp)\b)/); if (f) r.formato = f[1].replace("jpeg", "jpg");
  if (r.que === "achicar" && m) { const n = parseFloat(m[1].replace(",", ".")) * (/^m/.test(m[2]) ? 1048576 : 1024); if (n >= 5120 && n <= 30 * 1048576) { r.tope = Math.round(n); r.lado = 0; } }
  return { ...r, adjuntos };
}
/** La foto original si está; si no, la que quedó en el mensaje. */
const archivoDe = (a) => { if (a.original) return a.original; const [cab, b] = a.imagen.split(","), x = atob(b); return new File([Uint8Array.from(x, (c) => c.charCodeAt(0))], a.nombre, { type: cab.slice(5).split(";")[0] }); };

Vistas.fotos = {
  montar(raiz) {
    const TOPE = 40, MB = 1048576;
    const MEDIDAS = { cuadrada: ["Cuadrada", 1080, 1080], vertical: ["Vertical para redes", 1080, 1350], historia: ["Historia", 1080, 1920], ancha: ["Ancha, para la compu", 1920, 1080], portada: ["Portada de página", 1200, 630] };
    const FORMATOS = { jpg: ["JPG", "image/jpeg"], png: ["PNG", "image/png"], webp: ["WebP", "image/webp"] };
    let fotos = [], elegida = 0, que = "achicar", turno = 0, ocupado = false, vivo = true;
    const o = { lado: 1600, tope: 0, formato: "jpg", medida: "cuadrada", modo: "recortar", tolerancia: 40, huecos: false, hoja: "a4", porHoja: 1 };
    const llega = app.fotosLlegan; app.fotosLlegan = null;
    if (llega) { que = llega.que; for (const k of Object.keys(o)) if (llega[k] != null) o[k] = llega[k]; }
    const archivos = el("input", { type: "file", accept: "image/*", multiple: true, hidden: true, "aria-label": "Elegir fotos" });
    const lista = el("div", { className: "fotos-lista" }), opciones = el("div", { className: "fotos-opciones" }), vista = el("div", { className: "fotos-vista", "aria-live": "polite" }), pie = el("div", { className: "fila" }), cuerpo = el("div");
    const direcciones = new Set(), url = (b) => { const u = URL.createObjectURL(b); direcciones.add(u); return u; }, soltar = (u) => { if (direcciones.delete(u)) URL.revokeObjectURL(u); };
    archivos.onchange = () => { sumar([...archivos.files]); archivos.value = ""; };

    async function sumar(fs) {
      const antes = fotos.length;
      for (const f of fs) {
        if (!/^image\//.test(f.type) && !/\.(jpe?g|png|webp|gif|bmp|avif|heic|heif)$/i.test(f.name || "")) { aviso(`«${f.name}» no es una foto.`, "alerta"); continue; }
        if (fotos.length >= TOPE) { aviso(`Hasta ${TOPE} fotos por vez.`, "alerta"); break; }
        try {
          const img = await Retoque.abrir(f), mini = Retoque.poner(img, 0, 260);
          const b = await new Promise((r) => mini.toBlob(r, "image/png"));
          if (!vivo) return img.close();
          fotos.push({ archivo: f, nombre: (f.name || "foto").replace(/\.[^.]+$/, ""), w: img.width, h: img.height, giro: 0, mini: url(b) }); img.close();
        } catch (e) { aviso(e.message, "error"); }
      }
      if (fotos.length !== antes) { elegida = antes; pintar(); }
    }
    const abierta = async (f, lado) => { const img = await Retoque.abrir(f.archivo); try { return Retoque.poner(img, f.giro, lado); } finally { img.close(); } };

    /** Una foto con lo elegido: {blob, nombre, w, h, nota}. */
    async function hacer(f) {
      if (que === "fondo") {
        const r = Retoque.sinFondo(await abierta(f, 2400), o.tolerancia, o.huecos), s = await Retoque.guardar(r.lienzo, "image/png");
        return { ...s, nombre: `${f.nombre} sin fondo.png`, nota: r.parejo < 0.6 ? "El fondo de esta foto no es parejo, así que puede quedar mal. Sale mejor con una pared o una hoja lisa atrás." : r.sacado > 0.97 ? "Se borró casi todo: bajá un poco «Cuánto saca»." : "" };
      }
      const [ext, tipo] = [o.formato, FORMATOS[o.formato][1]];
      let c = await abierta(f, que === "achicar" ? o.lado || Retoque.LADO_MAX : Retoque.LADO_MAX);
      if (que === "medida") c = Retoque.aMedida(c, MEDIDAS[o.medida][1], MEDIDAS[o.medida][2], o.modo);
      const s = await Retoque.guardar(c, tipo, que === "achicar" ? o.tope : 0);
      return { ...s, nombre: `${f.nombre}${que === "medida" ? ` ${MEDIDAS[o.medida][0].toLowerCase()}` : ""}.${ext}`, nota: que === "achicar" && o.tope && s.blob.size > o.tope ? "No llega a pesar tan poco sin arruinarse." : que === "achicar" && s.blob.size > f.archivo.size * 1.1 + 20480 ? "Así pesa más que la original: probá con JPG o con otra medida." : "" };
    }
    async function elPdf(l) {
      const hojas = [];
      for (const f of l) { const s = await Retoque.guardar(await abierta(f, o.porHoja > 1 ? 1500 : 2200), "image/jpeg"); hojas.push({ bytes: new Uint8Array(await s.blob.arrayBuffer()), w: s.w, h: s.h }); }
      return { blob: Retoque.pdf(hojas, o), nombre: `${nombreArchivo(l.length === 1 ? l[0].nombre : "Fotos")}.pdf` };
    }

    const elegir = (clave, valores, alCambiar) => el("div", { className: "opciones", role: "group" }, Object.entries(valores).map(([v, t]) => el("button", { type: "button", textContent: t, "aria-pressed": String(String(o[clave]) === v), onclick: () => { o[clave] = typeof o[clave] === "number" ? +v : v; (alCambiar || pintarOpciones)(); mostrar(); } })));
    const lista_ = (clave, pares, titulo) => { const s = el("select", { "aria-label": titulo }, pares.map(([v, t]) => el("option", { value: v, textContent: t, selected: String(o[clave]) === String(v) }))); s.onchange = () => { o[clave] = typeof o[clave] === "number" ? +s.value : s.value; mostrar(); }; return el("label", { className: "campo" }, el("span", { textContent: titulo }), s); };
    const formato = () => lista_("formato", Object.entries(FORMATOS).map(([v, [t]]) => [v, { jpg: "JPG (el de siempre)", png: "PNG (más pesado, sin perder nada)", webp: "WebP (el que menos pesa)" }[v] || t]), "Formato");

    function pintarOpciones() {
      const QUE = { achicar: "Achicar", medida: "Dar medida", fondo: "Sacar el fondo", pdf: "Juntar en un PDF" };
      const barra = el("div", { className: "opciones", role: "group", "aria-label": "Qué hacer" }, Object.entries(QUE).map(([v, t]) => el("button", { type: "button", textContent: t, "aria-pressed": String(v === que), onclick: () => { que = v; pintarOpciones(); mostrar(); } })));
      const partes = {
        achicar: () => [lista_("lado", [[0, "Como está"], [2400, "Grande (2400)"], [1600, "Mediana (1600)"], [1080, "Chica (1080)"], [640, "Muy chica (640)"]], "Tamaño"), lista_("tope", [[0, "Lo que dé"], [MB * 2, "Menos de 2 MB"], [MB, "Menos de 1 MB"], [MB / 2, "Menos de 500 KB"], [MB / 5, "Menos de 200 KB"], [MB / 10, "Menos de 100 KB"]].concat([0, MB * 2, MB, MB / 2, MB / 5, MB / 10].includes(o.tope) ? [] : [[o.tope, `Menos de ${Retoque.peso(o.tope)}`]]), "Que pese"), formato()],
        medida: () => [lista_("medida", Object.entries(MEDIDAS).map(([v, [t, w, h]]) => [v, `${t} (${w} × ${h})`]), "Medida"), lista_("modo", [["recortar", "Llenar y recortar lo que sobra"], ["difuminado", "Entera, con el fondo difuminado"], ["blanco", "Entera, con fondo blanco"]], "Cómo entra"), formato()],
        fondo: () => {
          const r = el("input", { type: "range", min: 8, max: 120, step: 4, value: o.tolerancia }), h = el("input", { type: "checkbox", checked: o.huecos });
          r.onchange = () => { o.tolerancia = +r.value; mostrar(); }; h.onchange = () => { o.huecos = h.checked; mostrar(); };
          return [el("label", { className: "campo" }, el("span", { textContent: "Cuánto saca" }), r), el("label", { className: "fila" }, h, el("span", { textContent: "También los huecos de adentro" })), el("p", { className: "tenue", textContent: "Anda con fondos lisos: una pared, una hoja, un cielo parejo. Queda en PNG, transparente." })];
        },
        pdf: () => [el("div", { className: "campo" }, el("span", { textContent: "Hoja" }), elegir("hoja", { a4: "A4", justa: "Del tamaño de la foto" })), o.hoja === "a4" ? el("div", { className: "campo" }, el("span", { textContent: "Fotos por hoja" }), elegir("porHoja", { 1: "1", 2: "2", 4: "4" })) : null, el("p", { className: "tenue", textContent: "Van en el orden en que están arriba. Con las flechas las cambiás de lugar." })],
      };
      opciones.replaceChildren(barra, el("div", { className: "fotos-ajustes" }, partes[que]().filter(Boolean)));
    }

    async function mostrar() {
      const yo = ++turno, f = fotos[elegida];
      if (!f) return;
      pintarPie();
      vista.classList.add("pensando");
      try {
        const cada = o.hoja === "a4" ? o.porHoja : 1, desde = Math.floor(elegida / cada) * cada;
        const r = que === "pdf" ? await elPdf(fotos.slice(desde, desde + cada)) : await hacer(f);
        if (yo !== turno || !vivo) return;
        $$("[data-url]", vista).forEach((x) => soltar(x.dataset.url));
        const u = url(r.blob);
        if (que === "pdf") {
          const hojas = Math.ceil(fotos.length / cada), grupo = fotos.slice(desde, desde + cada), sola = grupo.length === 1 && cada === 1 && f;
          const aparte = sola && (sola.giro % 180 ? [sola.h, sola.w] : [sola.w, sola.h]), forma = o.hoja === "justa" ? aparte : aparte && aparte[0] > aparte[1] ? [297, 210] : [210, 297];
          vista.replaceChildren(el("div", { className: `fotos-hoja por${cada}${o.hoja === "justa" ? " justa" : ""}`, data: { url: u }, style: { aspectRatio: `${forma[0]} / ${forma[1]}` } }, grupo.map((g) => el("span", {}, el("img", { src: g.mini, alt: "", style: { transform: `rotate(${g.giro}deg)` } })))), el("p", { className: "tenue", textContent: `${fotos.length === 1 ? "1 foto" : `${fotos.length} fotos`} en ${hojas === 1 ? "1 hoja" : `${hojas} hojas`}.` }));
        } else vista.replaceChildren(el("img", { src: u, alt: `Así queda ${f.nombre}`, className: que === "fondo" ? "cuadritos" : "", data: { url: u } }),
          el("p", {}, el("b", { textContent: `${Retoque.peso(f.archivo.size)} → ${Retoque.peso(r.blob.size)}` }), el("span", { className: "tenue", textContent: ` · ${r.w} × ${r.h}` })), ...(r.nota ? [el("p", { className: "mal", textContent: r.nota })] : []));
      } catch (e) { if (yo === turno) vista.replaceChildren(el("p", { className: "mal", textContent: e.message })); }
      if (yo === turno) vista.classList.remove("pensando");
    }

    async function todas() {
      if (que === "pdf") return elPdf(fotos);
      const l = [], usados = new Set();
      for (const [i, f] of fotos.entries()) {
        bBajar.lastChild.textContent = `Haciendo ${i + 1} de ${fotos.length}…`;
        const r = await hacer(f), p = r.nombre.lastIndexOf("."), base = nombreArchivo(r.nombre.slice(0, p)), ext = r.nombre.slice(p);
        let n = base + ext; for (let k = 2; usados.has(n.toLowerCase()); k++) n = `${base} ${k}${ext}`;
        usados.add(n.toLowerCase()); l.push({ blob: r.blob, nombre: n });
      }
      if (l.length === 1) return l[0];
      const z = {}; for (const x of l) z[x.nombre] = new Uint8Array(await x.blob.arrayBuffer());
      return { blob: empaquetar(z, "application/zip"), nombre: "Fotos de Timai.zip", sueltas: l };
    }
    const trabajar = (fn) => intentar(async () => { if (ocupado) return; ocupado = true; $$("button", pie).forEach((b) => (b.disabled = true)); try { await fn(); } finally { ocupado = false; pintarPie(); } });
    let bBajar;
    function pintarPie() {
      if (ocupado) return;
      const n = fotos.length, varias = que !== "pdf" && n > 1;
      bBajar = boton(que === "pdf" ? "Bajar el PDF" : varias ? `Bajar las ${n}` : "Bajar", () => trabajar(async () => { const r = await todas(); descargar(r.nombre, r.blob); aviso(varias ? "Listo, quedaron juntas en un ZIP, en Descargas." : "Listo, quedó en Descargas.", "ok"); }), { ico: "bajar", clase: "btn primario" });
      const puede = app.celular && navigator.canShare?.({ files: [new File(["x"], "a.png", { type: "image/png" })] });
      pie.replaceChildren(bBajar, puede ? boton("Compartir", () => trabajar(async () => { const r = await todas(), fs = (r.sueltas || [r]).map((x) => new File([x.blob], x.nombre, { type: x.blob.type })); await navigator.share({ files: fs }).catch((e) => { if (e.name !== "AbortError") throw new Error("Tu celular no dejó compartirlas. Bajalas y compartilas desde la galería."); }); })) : "", boton("Sacar todas", () => { fotos.forEach((f) => soltar(f.mini)); fotos = []; pintar(); }));
    }
    const mover = (i, a) => { [fotos[i], fotos[a]] = [fotos[a], fotos[i]]; elegida = a; pintar(); };
    function pintarLista() {
      lista.replaceChildren(...fotos.map((f, i) => el("div", { className: "fotos-una" + (i === elegida ? " elegida" : "") },
        el("button", { type: "button", className: "fotos-mini", "aria-pressed": String(i === elegida), title: f.nombre, "aria-label": `Ver ${f.nombre}`, onclick: () => { elegida = i; pintarLista(); mostrar(); } }, el("img", { src: f.mini, alt: "", style: { transform: `rotate(${f.giro}deg)` } })),
        el("div", {}, botonIcono("volver", "Más atrás", () => mover(i, i - 1)), botonIcono("girar", "Girar", () => { f.giro = (f.giro + 90) % 360; elegida = i; pintarLista(); mostrar(); }), botonIcono("adelante", "Más adelante", () => mover(i, i + 1)), botonIcono("cerrar", `Sacar ${f.nombre}`, () => { soltar(f.mini); fotos.splice(i, 1); elegida = Math.max(0, Math.min(elegida - (i < elegida ? 1 : 0), fotos.length - 1)); pintar(); })))),
      el("button", { type: "button", className: "fotos-mas", onclick: () => archivos.click() }, icono("mas", 22), el("span", { textContent: "Agregar" })));
      fotos.forEach((_, i) => { const b = $$("div > button", lista.children[i].lastChild); b[0].disabled = !i; b[2].disabled = i === fotos.length - 1; });
    }
    function pintar() {
      if (!fotos.length) { turno++; return cuerpo.replaceChildren(vacio("imagen", "Elegí tus fotos", app.celular ? "Podés elegir varias juntas." : "Podés elegir varias, arrastrarlas acá o pegarlas con Ctrl + V.", boton("Elegir fotos", () => archivos.click(), { clase: "btn primario", ico: "mas" }))); }
      pintarLista(); pintarOpciones(); mostrar();
      if (!lista.isConnected) cuerpo.replaceChildren(lista, el("div", { className: "fotos-trabajo" }, el("section", { className: "tarjeta" }, opciones, pie), vista));
    }
    raiz.append(cabecera("Fotos", "Achicalas, dales la medida justa, sacales el fondo o juntalas en un PDF. Se hace todo en este aparato: tus fotos no se mandan a ningún lado."), archivos, cuerpo);
    const pegar = (e) => { const fs = [...(e.clipboardData?.files || [])].filter((f) => /^image\//.test(f.type)); if (fs.length) { e.preventDefault(); sumar(fs); } };
    document.addEventListener("paste", pegar);
    pintar();
    if (llega?.adjuntos.length) sumar(llega.adjuntos.map(archivoDe)).then(() => { if (vivo && fotos.length) { elegida = 0; pintarLista(); mostrar(); } });
    return { soltar: sumar, salir() { vivo = false; turno++; document.removeEventListener("paste", pegar); direcciones.forEach((u) => URL.revokeObjectURL(u)); } };
  },
};
