(() => {
  // Colores y letras de cualquier página, sin gastar IA. Un canvas de 1x1 convierte rgb(), oklch(), color()… a #rrggbb.
  const lienzo = new OffscreenCanvas(1, 1).getContext("2d", { willReadFrequently: true }), vistos = {};
  const hex = c => {
    if (c in vistos) return vistos[c];
    lienzo.clearRect(0, 0, 1, 1); lienzo.fillStyle = "#000"; lienzo.fillStyle = c; lienzo.fillRect(0, 0, 1, 1);
    const [r, g, b, a] = lienzo.getImageData(0, 0, 1, 1).data;
    return vistos[c] = a < 128 ? "" : "#" + [r, g, b].map(n => n.toString(16).padStart(2, "0")).join("");
  };
  const fondos = {}, textos = {}, letras = {}, mas = (o, k, n) => { if (k) o[k] = (o[k] || 0) + n; };
  for (const e of [...document.querySelectorAll("body, body *")].slice(0, 4000)) {
    const r = e.getBoundingClientRect(); if (r.width < 2 || r.height < 2) continue;
    const s = getComputedStyle(e); if (s.visibility === "hidden") continue;
    mas(fondos, hex(s.backgroundColor), Math.min(r.width, innerWidth) * Math.min(r.height, innerHeight));
    const n = [...e.childNodes].reduce((t, h) => t + (h.nodeType === 3 ? h.data.trim().length : 0), 0);
    if (!n) continue;
    mas(textos, hex(s.color), n);
    const uso = /^H[1-3]$/.test(e.tagName) ? "títulos" : e.closest("button,a,[role=button]") ? "botones y enlaces" : "texto";
    mas(letras, [s.fontFamily.split(",")[0].replace(/["']/g, "").trim(), uso, Math.round(parseFloat(s.fontSize)) + "px", s.fontWeight].join("|"), n);
  }
  // Página sin fondo propio: el navegador la pinta de blanco.
  if (![document.documentElement, document.body].some(e => e && hex(getComputedStyle(e).backgroundColor))) mas(fondos, "#ffffff", innerWidth * innerHeight);
  const top = (o, n) => Object.entries(o).sort((a, b) => b[1] - a[1]).slice(0, n).map(x => x[0]);
  return { x: scrollX, y: scrollY, width: innerWidth, height: innerHeight, titulo: document.title.slice(0, 120), url: location.origin + location.pathname, fondos: top(fondos, 6), textos: top(textos, 4), letras: top(letras, 6) };
})()
