"use strict";
// El mismo diseño en otro tamaño (de publicación a historia, de afiche a miniatura) y a la impresora, sin IA.

const BLANDAS = new Set(["arco", "hoja", "rayas", "puntos", "ola", "zigzag", "boleto", "boletov"]);   // las figuras que se estiran sin deformarse feo
/** Copia de `d` para una hoja de W × H. El fondo se estira; lo que va junto se mueve y se agranda como un solo bloque, así nada se pisa ni se deforma. */
function aOtroTamano(d, W, H) {
  const w = d.ancho, h = d.alto, a = W / w, b = H / h, k = Math.min(a, b), aire = Math.min(w, h) * 0.035, x1 = (e) => e.x + e.w, y1 = (e) => e.y + e.h;
  const n = { ...structuredClone(d), ancho: W, alto: H }, sueltos = [], padres = [], borde = Math.min(w, h) * 0.006;
  const achicar = (e, q) => { for (const c of ["tam", "radio", "borde", "espacio"]) if (e[c]) e[c] = Math.round(e[c] * q * 100) / 100; };
  for (const e of n.elementos) {
    const izq = e.x <= borde, der = x1(e) >= w - borde, arr = e.y <= borde, aba = y1(e) >= h - borde, llenaX = izq && der, llenaY = arr && aba, grande = e.w * e.h > w * h * 0.45;
    const estira = !e.rot && (e.tipo === "rect" || e.tipo === "imagen" || (e.tipo === "forma" && BLANDAS.has(e.figura))), toca = izq || der || arr || aba;
    if (estira && (toca || grande)) { padres.push({ de: { ...e }, a: e, q: 0 }); Object.assign(e, { x: e.x * a, y: e.y * b, w: e.w * a, h: e.h * b }); achicar(e, k); continue; }
    if (!toca || ["texto", "carita", "linea"].includes(e.tipo)) { sueltos.push(e); continue; }
    const q = llenaX && llenaY ? Math.max(a, b) : llenaX ? a : llenaY ? b : k, nw = e.w * q, nh = e.h * q;   // adornos pegados al borde: siguen pegados al mismo
    if (!llenaX && !llenaY && !["rayos", "puntos", "anillos", "rayas"].includes(e.figura)) padres.push({ de: { ...e }, a: e, q });
    e.x = llenaX || !(izq || der) ? (e.x + e.w / 2) * a - nw / 2 : izq ? e.x * q : W - (w - x1(e)) * q - nw;
    e.y = llenaY || !(arr || aba) ? (e.y + e.h / 2) * b - nh / 2 : arr ? e.y * q : H - (h - y1(e)) * q - nh;
    e.w = nw; e.h = nh; achicar(e, q);
  }
  // Un dibujo adentro de un círculo o de un cuadro va con él, aunque tenga un texto cerca.
  const con = sueltos.filter((e) => {
    if (!(e.fuente === "Segoe UI Emoji" || e.tipo === "carita") || e.grupo) return true;
    const cx = e.x + e.w / 2, cy = e.y + e.h / 2, p = padres.filter(({ de }) => cx > de.x && cy > de.y && cx < x1(de) && cy < y1(de) && de.w * de.h < w * h * 0.45).sort((m, o) => m.de.w * m.de.h - o.de.w * o.de.h)[0];
    if (!p) return true;
    e.x = p.a.x + ((cx - p.de.x) * p.a.w) / p.de.w - (e.w * k) / 2; e.y = p.a.y + ((cy - p.de.y) * p.a.h) / p.de.h - (e.h * k) / 2; e.w *= k; e.h *= k; achicar(e, k);
    return false;
  });
  let bloques = con.map((e) => ({ x: e.x, y: e.y, x2: x1(e), y2: y1(e), g: new Set(e.grupo ? [e.grupo] : []), L: [e] }));
  for (let sigue = true; sigue;) {
    sigue = false;
    for (let i = 0; i < bloques.length && !sigue; i++) for (let j = i + 1; j < bloques.length; j++) {
      const p = bloques[i], q = bloques[j];
      if (!(p.x < q.x2 + aire && q.x < p.x2 + aire && p.y < q.y2 + aire && q.y < p.y2 + aire) && ![...p.g].some((g) => q.g.has(g))) continue;
      bloques[i] = { x: Math.min(p.x, q.x), y: Math.min(p.y, q.y), x2: Math.max(p.x2, q.x2), y2: Math.max(p.y2, q.y2), g: new Set([...p.g, ...q.g]), L: [...p.L, ...q.L] };
      bloques.splice(j, 1); sigue = true; break;
    }
  }
  for (const p of bloques) {
    // Lo que está adentro de una foto o de un círculo se queda adentro. Lo alineado a la izquierda (o a la derecha) conserva su margen, así los renglones siguen parejos.
    const cx = (p.x + p.x2) / 2, cy = (p.y + p.y2) / 2, adentro = padres.filter(({ de }) => p.x >= de.x - aire && p.y >= de.y - aire && p.x2 <= x1(de) + aire && p.y2 <= y1(de) + aire).sort((m, o) => m.de.w * m.de.h - o.de.w * o.de.h)[0];
    let nx = cx * a, ny = cy * b;
    if (adentro?.q) { nx = adentro.a.x + (cx - adentro.de.x) * adentro.q; ny = adentro.a.y + (cy - adentro.de.y) * adentro.q; }
    else {
      const { x, w: an } = adentro?.de || { x: 0, w }, izq = p.x - x, der = x + an - p.x2, lado = p.L.find((e) => e.tipo === "texto" && !e.grupo && e.fuente !== "Segoe UI Emoji")?.alin;
      if (lado === "right") nx = (x + an) * a - (x + an - cx) * k; else if (lado !== "center" && (lado || Math.abs(izq - der) > an * 0.06)) nx = izq <= der || lado ? x * a + (cx - x) * k : (x + an) * a - (x + an - cx) * k;
    }
    for (const e of p.L) { e.x = nx + (e.x - cx) * k; e.y = ny + (e.y - cy) * k; e.w *= k; e.h *= k; achicar(e, k); }
  }
  for (const e of n.elementos) { for (const c of ["x", "y", "w", "h"]) e[c] = Math.round(e[c] * 100) / 100; e.w = Math.max(1, e.w); e.h = Math.max(1, e.h); }
  return n;
}

/** «pasalo a historia», «hacelo para presentación»: el formato que pide, si pide solo eso. */
function tamanoPedido(t) {
  const m = t.trim().normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[.!]+$/, "").match(/^(?:pasa|hace|converti|transforma|adapta|cambia|pone|quiero|lo quiero|la quiero)?(?:me)?(?:lo|la)?\s*(?:a|en|para|como)?\s*(?:un |una |el |la )?(?:tamano |formato )?(?:de |para )?(?:un |una )?(publicacion|post|historia|story|reel|afiche|cartel|a4|presentacion|miniatura|tarjeta)(?: (?:de|para) (?:instagram|youtube))?(?: por favor)?$/);
  if (!m) return null;
  const n = { publicacion: "Publicación", post: "Publicación", historia: "Historia", story: "Historia", reel: "Historia", afiche: "Afiche", cartel: "Afiche", a4: "Afiche", presentacion: "Presentación", miniatura: "Miniatura", tarjeta: "Tarjeta" }[m[1]];
  return FORMATOS.find((f) => f[0] === n);
}

// ------------------------------------------------------------------ a la impresora, o a un PDF
/** Cuántas entran en una A4 para recortar, y cómo: {cols, filas, ancho, alto, acostada} en mm. Las tarjetas van a su medida real, 90 mm. */
function enLaHoja(d) {
  const r = d.ancho / d.alto, tarjeta = Math.abs(r - 1.75) < 0.12 && d.ancho <= 1200, ancho = tarjeta ? 90 : r > 1.3 ? 95 : r < 0.62 ? 60 : r < 0.85 ? 90 : 90, alto = ancho / r;
  return { ancho, alto, cols: Math.max(1, Math.floor(194 / ancho)), filas: Math.max(1, Math.floor(281 / alto)) };
}
function imprimirDiseno(d, titulo, varias) {
  const src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(new XMLSerializer().serializeToString(dibujarDocumento(d)))}`.replace(/'/g, "%27"), acostada = d.ancho > d.alto;
  if (!varias) return imprimirHoja(titulo, `@page{size:A4 ${acostada ? "landscape" : "portrait"};margin:0}html,body{margin:0;height:100%}img{display:block;width:100vw;height:99.5vh;object-fit:contain}`, `<img src="${src}" alt="">`);
  const { ancho, alto, cols, filas } = enLaHoja(d);
  imprimirHoja(titulo, `@page{size:A4;margin:0}html,body{margin:0}main{display:grid;grid-template-columns:repeat(${cols},${ancho}mm);justify-content:center;align-content:center;height:296mm}img{display:block;width:${ancho}mm;height:${alto.toFixed(2)}mm;outline:.2mm dashed #aaa;outline-offset:-.1mm}`, `<main>${`<img src="${src}" alt="">`.repeat(cols * filas)}</main>`);
}
