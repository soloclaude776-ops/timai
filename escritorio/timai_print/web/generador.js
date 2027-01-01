"use strict";
// Generador de diseños: con el contenido (título, bajada, datos, dibujo) arma láminas completas, con distinta composición, colores y letras.
// No usa IA para dibujar: la IA solo escribe el contenido, y sin IA se escribe a mano. Todo sale como un documento común y se edita igual.

// [nombre, fondo, tinta, fuerte, suave, ánimos]. La tinta se lee sobre el fondo y sobre el suave.
const PALETAS = [
  ["Sol", "#ffc93c", "#1b1a17", "#e4432d", "#ffdc7d", "alegre divertido"], ["Papel", "#f5efe3", "#1f1b16", "#d7402b", "#e6dac3", "elegante serio"],
  ["Noche", "#101433", "#f7f3e8", "#ff7a59", "#272e63", "tecnologico elegante"], ["Bosque", "#173f35", "#f5ecd9", "#f2a541", "#23594b", "natural elegante"],
  ["Cielo", "#2456e6", "#ffffff", "#ffe14d", "#1a43bd", "alegre tecnologico"], ["Rosa", "#ffc6d6", "#3a0d24", "#d81b60", "#ffdde7", "tierno divertido"],
  ["Neón", "#121212", "#f5f5f0", "#c6ff3d", "#2b2b2b", "tecnologico urgente"], ["Menta", "#c4eedb", "#0d2b23", "#0f766e", "#a5dfc6", "natural tierno"],
  ["Tomate", "#cf2f23", "#fff6e9", "#ffd23f", "#b7281c", "urgente alegre"], ["Uva", "#3d1e6d", "#fbf3ff", "#ffb627", "#543092", "divertido elegante"],
  ["Mar", "#dcecf5", "#0c2d48", "#e85d3a", "#c0dcec", "natural serio"], ["Arcilla", "#a84a24", "#fff3e4", "#ffcf87", "#8d3b1a", "natural elegante"],
  ["Limpio", "#ffffff", "#14171a", "#2b59ff", "#e9eef8", "serio tecnologico"], ["Timai", "#0f766e", "#f4f3ef", "#5eead4", "#0b5c56", "tecnologico natural"],
].map(([nombre, fondo, tinta, fuerte, suave, animos]) => ({ nombre, fondo, tinta, fuerte, suave, animos }));
// [título, peso, texto, espacio entre letras (en cuadratines), renglón, mayúsculas, ánimos]
const LETRAS = [
  ["Segoe UI", 900, "Segoe UI", -0.03, 0.98, false, "alegre serio tecnologico"], ["Georgia", 700, "Segoe UI", -0.025, 1.02, false, "elegante natural serio"], ["Bahnschrift", 700, "Bahnschrift", -0.02, 1, false, "tecnologico serio urgente"],
  ["Impact", 400, "Segoe UI", 0.005, 1.04, true, "urgente alegre divertido"], ["Arial Black", 900, "Segoe UI", -0.05, 0.98, false, "alegre divertido urgente"], ["Palatino Linotype", 700, "Palatino Linotype", -0.02, 1.02, false, "elegante natural tierno"],
  ["Trebuchet MS", 700, "Trebuchet MS", -0.03, 1, false, "tierno divertido natural"], ["Segoe Print", 700, "Segoe UI", -0.03, 1.12, false, "tierno divertido"], ["Constantia", 700, "Candara", -0.015, 1.04, false, "elegante tierno"],
].map(([fuente, peso, cuerpo, esp, alto_linea, may, animos]) => ({ fuente, peso, cuerpo, esp, alto_linea, may, animos }));

const partir = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
const luz = (h) => { const [r, g, b] = partir(h).map((v) => ((v /= 255) <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
const contraste = (a, b) => { const [x, y] = [luz(a), luz(b)].sort((m, n) => n - m); return (x + 0.05) / (y + 0.05); };
const mezclar = (a, b, k) => { const x = partir(a), y = partir(b); return "#" + x.map((v, i) => Math.round(v + (y[i] - v) * k).toString(16).padStart(2, "0")).join(""); };
const seLee = (fondo, ...opciones) => opciones.sort((a, b) => contraste(fondo, b) - contraste(fondo, a))[0];
const azarDe = (semilla) => { let a = semilla >>> 0; const f = () => { a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; f.de = (l) => l[Math.floor(f() * l.length)]; f.mezcla = (l) => { const x = [...l]; for (let i = x.length - 1; i > 0; i--) { const j = Math.floor(f() * (i + 1)); [x[i], x[j]] = [x[j], x[i]]; } return x; }; return f; };

// ------------------------------------------------------------------ medir y acomodar
const F = (figura, x, y, w, h, color, mas = {}) => ({ tipo: "forma", figura, x, y, w, h, color, ...mas });
const O = (cx, cy, r, color, mas = {}) => ({ tipo: "elipse", x: cx - r, y: cy - r, w: 2 * r, h: 2 * r, color, ...mas });
const dibujo = (cx, cy, tam, que) => T(cx - tam * 0.8, cy - tam * 0.575, tam * 1.6, que, tam, { alin: "center", fuente: "Segoe UI Emoji", peso: 400, color: "#1c1f22" });
const entraPalabra = (e) => { renglones(e); return e.texto.split(/\s+/).every((p) => lapiz.measureText(p).width <= e.w); };
const anchoTexto = (e) => { renglones({ ...e, w: 1e6 }); return Math.max(...e.texto.split("\n").map((t) => lapiz.measureText(t).width)); };
/** El texto más grande que entra en la caja sin cortar palabras. */
function entrar(texto, x, y, w, h, max, mas = {}, esp = 0) {
  const e = T(x, y, w, texto, max, mas);
  for (let t = max; ; t *= 0.95) {
    e.tam = Math.max(10, Math.round(t)); e.espacio = Math.round(e.tam * esp * 10) / 10;
    e.h = renglones(e).length * altoLinea(e);
    if ((e.h <= h && entraPalabra(e)) || e.tam <= 10) return e;
  }
}
/** Empareja los renglones: que no quede una palabra sola abajo. */
function parejo(e) {
  const n = renglones(e).length;
  if (n < 2 || n > 5) return e;
  let a = e.w * 0.4, b = e.w;
  for (let i = 0; i < 9; i++) { const w = (a + b) / 2, p = { ...e, w }; if (entraPalabra(p) && renglones(p).length <= n) b = w; else a = w; }
  const w = Math.ceil(b) + 2, reparto = (q) => { const l = renglones(q).map((t) => lapiz.measureText(t).width); return Math.min(...l) / Math.max(...l); };
  if (reparto({ ...e, w }) < Math.min(0.42, reparto(e))) return e;   // mejor un renglón corto abajo que una palabrita sola arriba
  if (e.alin === "center") e.x += (e.w - w) / 2; else if (e.alin === "right") e.x += e.w - w;
  e.w = w;
  return e;
}
const correr = (E, dx, dy) => { for (const e of E) { e.x += dx; e.y += dy; } return E; };
function girar(E, cx, cy, grados) {
  const a = (grados * Math.PI) / 180;
  for (const e of E) { const x = e.x + e.w / 2 - cx, y = e.y + e.h / 2 - cy; e.x = cx + x * Math.cos(a) - y * Math.sin(a) - e.w / 2; e.y = cy + x * Math.sin(a) + y * Math.cos(a) - e.h / 2; e.rot = (e.rot || 0) + grados; }
  return E;
}
/** Apila elementos con sus separaciones: [[elemento o lista, aire de abajo], …]. Devuelve lista y alto. */
function apilar(cosas, y = 0) {
  const E = [], y0 = y;
  cosas = cosas.filter(([c]) => c && [c].flat().length);
  for (const [cosa, aire] of cosas) { const l = [cosa].flat(), alto = Math.max(...l.map((e) => e.y + e.h)) - Math.min(...l.map((e) => e.y)); correr(l, 0, y - Math.min(...l.map((e) => e.y))); E.push(...l); y += alto + aire; }
  return { E, alto: Math.max(0, y - y0 - (cosas.at(-1)?.[1] || 0)) };
}

/** Lo que comparten todas las láminas: medidas, textos ya con su letra y su color. */
function mesa(ancho, alto, c, p, f, az, foto) {
  const u = Math.min(ancho, alto) / 100, acostado = ancho / alto > 1.25, parado = alto / ancho > 1.6, k = { W: ancho, H: alto, u, m: 7.5 * u, mv: parado ? alto * 0.085 : 7.5 * u, acostado, parado, c, p, f, az, foto };
  k.sobre = seLee(p.fuerte, p.tinta, p.fondo, "#ffffff", "#14171a");
  k.may = (t) => (f.may ? t.toUpperCase() : t);
  k.titulo = (x, y, w, h, max, mas = {}) => { const e = entrar(k.may(c.titulo || "Tu título"), x, y, w, h, max * u, { peso: f.peso, fuente: f.fuente, color: p.tinta, alto_linea: f.alto_linea, ...mas }, f.esp); return mas.suelto ? e : parejo(e); };
  k.arriba = (x, y, w, mas = {}) => c.arriba && entrar(c.arriba, x, y, w, 9 * u, 3.4 * u, { peso: 700, fuente: f.cuerpo, color: p.tinta, ...mas });
  k.bajada = (x, y, w, mas = {}) => c.bajada && parejo(entrar(c.bajada, x, y, w, (esPrecio(c.bajada) ? 26 : 22) * u, (esPrecio(c.bajada) ? 8 : 4.1) * u, { peso: esPrecio(c.bajada) ? 800 : 400, fuente: f.cuerpo, color: p.tinta, alto_linea: 1.32, ...mas }));
  k.datos = (x, y, w, mas = {}) => {
    if (!c.detalles.length) return null;
    const op = { peso: 700, fuente: f.cuerpo, color: p.tinta, alto_linea: 1.38, ...mas }, junto = T(x, y, w, c.detalles.join("  ·  "), 4 * u, op);   // en un renglón si entra: deja lugar para lo demás
    return !parado && alto / ancho < 1.3 && c.detalles.length > 1 && anchoTexto(junto) < w ? Object.assign(junto, { h: altoLinea(junto) }) : entrar(c.detalles.join("\n"), x, y, w, 26 * u, 4 * u, op);
  };
  k.boton = (x, y, w, mas = {}) => {
    if (!c.boton) return null;
    const t = T(0, 0, w, c.boton, 3.5 * u, { peso: 700, fuente: f.cuerpo, alin: "center", color: k.sobre, ...mas.texto }), an = Math.min(w, anchoTexto(t) + 7.5 * u), al = 8.6 * u, bx = x + (mas.alin === "center" ? (w - an) / 2 : 0);
    return [R(bx, y, an, al, mas.color || p.fuerte, { radio: al / 2, grupo: "boton" }), { ...t, grupo: "boton", x: bx, w: an, y: y + (al - t.tam * 1.15) / 2, h: t.tam * 1.15 }];
  };
  /** Bajada, datos y botón, apoyados en `base`. */
  k.pie = (x, base, w, mas = {}, op = {}) => { const r = apilar([[k.bajada(x, 0, w, mas), 3.4 * u], [k.datos(x, 0, w, mas), 4 * u], [op.sinBoton ? null : k.boton(x, 0, w, { alin: mas.alin, ...op }), 0]]); correr(r.E, 0, base - r.alto); r.y = base - (r.E.length ? r.alto : 0); return r; };
  k.imagen = (x, y, w, h, mas = {}) => ({ tipo: "imagen", x, y, w, h, src: foto, ...mas });
  return k;
}

// ------------------------------------------------------------------ láminas
const LAMINAS = {
  gigante(k) {
    const { W, H, u, m, mv, p, c } = k, r = k.acostado ? H * 0.4 : W * 0.33, cx = k.acostado ? W * 0.84 : W * 0.83, cy = k.acostado ? H * 0.5 : Math.max(H * 0.72, H - W * 0.36), w = k.acostado ? W * 0.56 : W - 2 * m;
    const pie = k.pie(m, H - mv, k.acostado ? W * 0.5 : W * 0.43), arriba = k.arriba(m, mv, w), y0 = mv + (arriba ? arriba.h + 3 * u : 0);
    return [O(cx, cy, r, p.fuerte), k.foto ? k.imagen(cx - r, cy - r, 2 * r, 2 * r, { radio: r }) : dibujo(cx - r * 0.08, cy, r * 1.05, c.dibujo), arriba, k.titulo(m, y0, w, (k.acostado ? pie.y : cy - r) - y0 - 3 * u, 30, { suelto: true }), ...pie.E];
  },
  rayos(k) {
    const { W, H, u, m, mv, p, c } = k, a = k.acostado, cx = a ? W * 0.75 : W / 2, g = Math.hypot(W, H) * 1.25, tx = a ? m : m, tw = a ? W * 0.48 : W - 2 * m, al = a ? "left" : "center";
    const pie = k.pie(tx, H - mv, tw, { alin: al }), arriba = k.arriba(tx, mv, tw, { alin: al, color: p.tinta }), y0 = mv + (arriba ? arriba.h + 2.5 * u : 0);
    const t = k.titulo(tx, y0, tw, a ? pie.y - y0 - 5 * u : H * 0.3, 23, { alin: al }), libre = a ? H - 2 * mv : pie.y - (t.y + t.h) - 7 * u, r = Math.min(libre / 2, a ? H * 0.34 : W * 0.3); if (r < 11 * u) return null; const cy = a ? H / 2 : t.y + t.h + 3.5 * u + libre / 2;
    return [F("rayos", cx - g, cy - g, 2 * g, 2 * g, p.suave), O(cx, cy, r, p.fuerte), k.foto ? k.imagen(cx - r * 0.93, cy - r * 0.93, r * 1.86, r * 1.86, { radio: r }) : dibujo(cx, cy, r * 1.15, c.dibujo), arriba, t, ...pie.E];
  },
  marco(k) {
    const { W, H, u, m, p, c } = k, b = 4.5 * u, w = W - 2 * m - 12 * u, x = (W - w) / 2, C = { alin: "center" };
    const regla = [R(W / 2 - 13 * u, 1.2 * u, 9 * u, 0.35 * u, p.fuerte), F("rombo", W / 2 - 1.3 * u, 0, 2.6 * u, 2.6 * u, p.fuerte), R(W / 2 + 4 * u, 1.2 * u, 9 * u, 0.35 * u, p.fuerte)];
    const resto = apilar([[k.arriba(x, 0, w, { ...C, peso: 600 }), 4 * u], [regla, 5 * u], [k.bajada(x + w * 0.08, 0, w * 0.84, C), 5 * u], [k.datos(x, 0, w, C), 5 * u], [k.boton(x, 0, w, C), 0]]);
    const t = k.titulo(x, 0, w, Math.max(16 * u, H - 2 * m - 14 * u - resto.alto), k.acostado ? 17 : 20, C);
    const todo = apilar([[k.arriba(x, 0, w, { ...C, peso: 600 }), 4 * u], [t, 5 * u], [regla, 5 * u], [k.bajada(x + w * 0.08, 0, w * 0.84, C), 5 * u], [k.datos(x, 0, w, C), 5 * u], [k.boton(x, 0, w, C), 0]]);
    return [R(b, b, W - 2 * b, H - 2 * b, "none", { borde: 0.9 * u, color_borde: p.tinta, radio: 0 }), R(b + 1.8 * u, b + 1.8 * u, W - 2 * b - 3.6 * u, H - 2 * b - 3.6 * u, "none", { borde: 0.25 * u, color_borde: p.tinta }),
      ...[[b, b], [W - b, b], [b, H - b], [W - b, H - b]].map(([a, d]) => F("rombo", a - 2.2 * u, d - 2.2 * u, 4.4 * u, 4.4 * u, p.fuerte)), ...correr(todo.E, 0, (H - todo.alto) / 2)];
  },
  mosaico(k) {
    const { W, H, u, m, mv, p, c, az } = k, a = k.acostado, n = a ? 3 : 4, lado = a ? H / n : W / n, cols = a ? Math.max(2, Math.round((W * 0.42) / lado)) : n, ocupa = a ? 0 : k.pie(m, 0, W - 2 * m).y * -1 + (c.arriba ? 6 * u : 0) + 28 * u + mv, filas = a ? n : Math.max(1, Math.min(Math.floor((H - ocupa) / lado), Math.floor((H * 0.5) / lado))), x0 = a ? W - cols * lado : 0, E = [];
    const colores = [p.fuerte, p.suave, p.tinta, mezclar(p.fuerte, p.fondo, 0.45)], cara = Math.floor(az() * cols * filas);
    for (let i = 0; i < cols * filas; i++) {
      const x = x0 + (i % cols) * lado, y = Math.floor(i / cols) * lado, base = colores[(i + Math.floor(i / cols)) % 2 ? 1 : i === cara ? 0 : Math.floor(az() * 4)], otro = az.de([p.fuerte, p.tinta, p.fondo, p.suave].filter((q) => q !== base && contraste(q, base) > 1.35)) || p.fondo;
      E.push(R(x, y, lado + 0.6, lado + 0.6, base));
      if (i === cara) { E.push(k.foto ? k.imagen(x, y, lado, lado) : dibujo(x + lado / 2, y + lado / 2, lado * 0.62, c.dibujo)); continue; }
      const fig = az.de(["cuarto", "cuarto", "cuarto", "medio", "hoja", "circulo", "anillos", "rombo", "puntos"]);
      E.push(fig === "circulo" ? O(x + lado / 2, y + lado / 2, lado * 0.36, otro) : F(fig, x + (/puntos|rombo|anillos/.test(fig) ? lado * 0.12 : 0), y + (/puntos|rombo|anillos/.test(fig) ? lado * 0.12 : fig === "medio" ? lado * 0.5 : 0), /puntos|rombo|anillos/.test(fig) ? lado * 0.76 : lado, fig === "medio" ? lado * 0.5 : /puntos|rombo|anillos/.test(fig) ? lado * 0.76 : lado, otro, /cuarto|hoja/.test(fig) ? { rot: 90 * Math.floor(az() * 4) } : {}));
    }
    const w = a ? x0 - 2 * m : W - 2 * m, arr = a ? mv : filas * lado + 5.5 * u, pie = k.pie(m, H - mv, w), arriba = k.arriba(m, arr, w), y0 = arr + (arriba ? arriba.h + 2 * u : 0);
    return [...E, arriba, k.titulo(m, y0, w, Math.max(11 * u, pie.y - y0 - 4 * u), 22), ...pie.E];
  },
  entrada(k) {
    const { W, H, u, p, c } = k, a = k.acostado, w = a ? W * 0.76 : W * 0.82, h = a ? H * 0.68 : Math.min(H * (H / W < 1.15 ? 0.8 : 0.66), W * 1.12), x = (W - w) / 2, y = (H - h) / 2, i = 7 * u, corte = a ? 0.68 : 0.62, C = { alin: a ? "left" : "center" };
    const cx = a ? x + w * corte : x, tw = a ? w * corte - 2 * i : w - 2 * i, E = [F(a ? "boletov" : "boleto", x, y, w, h, p.fondo)], alto = a ? h : h * corte;
    const dos = apilar([[k.datos(0, 0, a ? w * (1 - corte) - i : tw, { alin: "center" }), 3.5 * u], [k.boton(0, 0, a ? w * (1 - corte) - i : tw, { alin: "center" }), 0]]), bajada = k.bajada(x + i, 0, tw, C), arriba = k.arriba(x + i, 0, tw, C), fijo = (bajada ? bajada.h + 3 * u : 0) + (arriba ? arriba.h + 3 * u : 0), icono = a || k.foto || alto - 1.4 * i - fijo - 18 * u < 13 * u ? null : dibujo(x + w / 2, 0, 15 * u, c.dibujo);
    const queda = alto - 1.4 * i - fijo - (icono ? 18 * u : 0), t = k.titulo(x + i, 0, tw, queda, 19, C), uno = apilar([[icono, 1.5 * u], [arriba, 3 * u], [t, 3 * u], [bajada, 0]]);
    if (queda < 10 * u || uno.alto > alto - i || dos.alto > h * (1 - corte) - 3 * u && !a) return null;
    E.push(...correr(uno.E, 0, y + (alto - uno.alto) / 2));
    const n = a ? 15 : 21; for (let j = 0; j < n; j++) E.push(a ? R(cx - 0.3 * u, y + 5 * u + (j * (h - 10 * u)) / n, 0.6 * u, ((h - 10 * u) / n) * 0.55, p.tinta, { op: 0.55 }) : R(x + 5 * u + (j * (w - 10 * u)) / n, y + h * corte - 0.3 * u, ((w - 10 * u) / n) * 0.55, 0.6 * u, p.tinta, { op: 0.55 }));
    E.push(...(a ? correr(dos.E, cx + i / 2, y + (h - dos.alto) / 2) : correr(dos.E, x + i, y + h * corte + (h * (1 - corte) - dos.alto) / 2)));
    return Object.assign([F("puntos", -4 * u, -4 * u, 40 * u, 40 * u, k.sobre, { op: 0.22 }), F("puntos", W - 36 * u, H - 36 * u, 40 * u, 40 * u, k.sobre, { op: 0.22 }), ...girar(E, W / 2, H / 2, -3.5)], { fondo: p.fuerte });
  },
  ventana(k) {
    const { W, H, u, m, mv, p, c } = k, a = H / W < 1.15, C = { alin: a ? "left" : "center" }, tw = a ? W * 0.49 : W - 2 * m;
    const pie = k.pie(m, H - mv, tw, C), arriba = k.arriba(m, 0, tw, C), aw = a ? W * 0.31 : W * 0.6, topeT = a ? H : k.parado ? H * 0.24 : H * 0.23, t = k.titulo(m, 0, tw, a ? pie.y - mv - (arriba ? arriba.h + 3 * u : 0) - 5 * u : topeT, a ? 22 : 17, C);
    let ay, ah, E = [];
    if (a) { ah = H - 2 * mv; ay = mv; E = [...apilar([[arriba, 3 * u], [t, 0]], mv).E, ...pie.E]; } else { const txt = apilar([[arriba, 2.2 * u], [t, 0]]); ay = mv; ah = pie.y - 4 * u - txt.alto - 4.5 * u - ay; correr(txt.E, 0, ay + ah + 4.5 * u); E = [...txt.E, ...pie.E]; }
    const ax = a ? W - m - aw : (W - aw) / 2;
    if (k.foto) return [F("arco", ax - 1.6 * u, ay - 1.6 * u, aw + 3.2 * u, ah + 3.2 * u, p.fuerte), k.imagen(ax, ay, aw, ah, { figura: "arco" }), ...E];
    const sol = Math.min(aw, ah) * 0.36;
    return [F("arco", ax, ay, aw, ah, p.fuerte), O(ax + aw / 2, ay + ah * 0.5, sol, p.suave), dibujo(ax + aw / 2, ay + ah * 0.5, sol * 1.3, c.dibujo), a ? null : F("estrella4", ax - 9 * u, ay + 4 * u, 8 * u, 8 * u, p.fuerte), a ? null : F("estrella4", ax + aw + 3 * u, ay + ah - 14 * u, 5.5 * u, 5.5 * u, p.fuerte), ...E];
  },
  eco(k) {
    const { W, H, u, m, mv, p, c } = k, largo = c.titulo.length <= 13 ? c.titulo : c.titulo.split(/\s+/).sort((a, b) => b.length - a.length)[0], w = W - 2 * m;
    const col = seLee(p.fuerte, p.tinta, p.fondo), pie = k.pie(m, H - mv, k.acostado ? W * 0.6 : w, { color: col }, { color: col, texto: { color: seLee(col, p.fuerte, p.tinta, p.fondo) } }), t = entrar(largo.toUpperCase(), m, mv, w, 34 * u, 60 * u, { peso: 900, fuente: k.f.may ? "Impact" : "Arial Black", color: col, alto_linea: 0.92 }, -0.03);
    const entero = largo === c.titulo ? null : k.titulo(m, 0, w, 14 * u, 8, { color: col }), y1 = pie.y - 4 * u - (entero ? entero.h + 3 * u : 0), n = Math.min(6, Math.floor((y1 - mv) / t.h)); if (n < 3) return null; const paso = (y1 - mv) / n, lleno = Math.min(n - 1, 1), E = [];
    for (let i = 0; i < n; i++) E.push({ ...t, y: mv + i * paso, ...(i === lleno ? {} : { color: "none", borde: Math.max(1.5, 0.35 * u), color_borde: col }) });
    if (entero) entero.y = pie.y - 4 * u - entero.h;
    return Object.assign([...E, entero, ...pie.E], { fondo: p.fuerte });
  },
  cinta(k) {
    const { W, H, u, m, p, c } = k, h = 9.5 * u, g = Math.hypot(W, H) * 1.1, C = { alin: "center" }, frase = ((c.arriba || c.titulo).toUpperCase() + "   ✦   ").repeat(20), E = [];
    const tira = (cy, ang, color, letra) => girar([R(W / 2 - g / 2, cy - h / 2, g, h, color), T(W / 2 - g * 2, cy - 2.2 * u, g * 4, frase.slice(0, Math.floor((g * 1.6) / (3.9 * u * 0.62))), 3.9 * u, { peso: 800, color: letra, fuente: k.f.cuerpo, alin: "center" })], W / 2, cy, ang);
    const y1 = H * (k.acostado ? 0.13 : 0.12), y2 = H * (k.acostado ? 0.88 : 0.89), w = W - 2 * m, libre = y2 - y1 - (k.acostado ? 26 : 30) * u, pie = apilar([[k.bajada(m, 0, w, C), 3 * u], [k.datos(m, 0, w, C), 3.5 * u], [k.boton(m, 0, w, C), 0]]);
    const conDibujo = !k.acostado && libre - pie.alto > 46 * u, t = k.titulo(m, 0, w, Math.max(14 * u, libre - pie.alto - (conDibujo ? 24 * u : 0)), 26, C), todo = apilar([[conDibujo ? (k.foto ? k.imagen(W / 2 - 10 * u, 0, 20 * u, 20 * u, { radio: 10 * u }) : dibujo(W / 2, 0, 17 * u, c.dibujo)) : null, 3 * u], [t, 4 * u], [pie.E, 0]]);
    return [...tira(y1 + 3 * u, 4, p.suave, p.tinta), ...tira(y1, -5, p.fuerte, k.sobre), ...tira(y2, 4, p.fuerte, k.sobre), ...correr(todo.E, 0, (y1 + y2) / 2 + 1 * u - todo.alto / 2)];
  },
  manchas(k) {
    const { W, H, u, m, p, c } = k, a = k.acostado, C = { alin: a ? "left" : "center" }, w = a ? W * 0.5 : W - 2 * m - 6 * u, x = a ? m : (W - w) / 2, d = a ? H * 0.62 : Math.min(W * 0.42, H * 0.27), g = Math.min(W, H);
    const pie = apilar([[k.bajada(x, 0, w, C), 3.2 * u], [k.datos(x, 0, w, C), 4 * u], [k.boton(x, 0, w, C), 0]]), arriba = k.arriba(x, 0, w, C), quita = pie.alto + (arriba ? arriba.h + 3 * u : 0) + (a ? 0 : d + 4 * u), t = k.titulo(x, 0, w, Math.max(14 * u, H - 2 * k.mv - quita - 8 * u), 19, C);
    const cx = a ? W * 0.76 : W / 2, medio = [F("mancha", cx - d / 2, 0, d, d, p.fuerte, { rot: 20 }), k.foto ? k.imagen(cx - d * 0.44, d * 0.06, d * 0.88, d * 0.88, { figura: "mancha", rot: 20 }) : dibujo(cx, d / 2, d * 0.56, c.dibujo)];
    const E = [F("mancha", -g * 0.3, -g * 0.32, g * 0.78, g * 0.72, p.suave), F("mancha", W - g * 0.46, H - g * 0.42, g * 0.82, g * 0.76, p.suave, { rot: 140 }), O(W - 9 * u, 10 * u, 2.4 * u, p.fuerte), O(W - 16 * u, 16 * u, 1.2 * u, p.fuerte), O(a ? W * 0.53 : 9 * u, H - 11 * u, 1.8 * u, p.fuerte)];
    if (a) { const todo = apilar([[arriba, 3 * u], [t, 4.5 * u], [pie.E, 0]]); return [...E, ...correr(medio, 0, (H - d) / 2), ...correr(todo.E, 0, (H - todo.alto) / 2)]; }
    const todo = apilar([[medio, 4 * u], [arriba, 3 * u], [t, 4 * u], [pie.E, 0]]);
    return [...E, ...correr(todo.E, 0, (H - todo.alto) / 2)];
  },
  aurora(k) {
    const { W, H, u, m, mv, p, c } = k, w = k.acostado ? W * 0.62 : W - 2 * m, g = Math.max(W, H), pie = k.pie(m, H - mv, w), t = k.titulo(m, 0, w, Math.min(H * 0.42, pie.y - mv - 22 * u), 22), arriba = k.arriba(m, mv, W * 0.6);
    t.y = pie.y - 4.5 * u - t.h;
    const d = Math.min(20 * u, t.y - mv - 6 * u);
    return Object.assign([F("anillos", W - g * 0.52, -g * 0.36, g * 0.9, g * 0.9, p.tinta, { op: 0.13 }), k.foto ? k.imagen(W - m - 24 * u, mv, 24 * u, 24 * u, { radio: 12 * u }) : d > 9 * u ? dibujo(W - m - d * 0.6, mv + d * 0.6, d, c.dibujo) : null, arriba, t, ...pie.E], { fondo2: mezclar(p.fondo, p.fuerte, 0.62), angulo: 45 });
  },
  foto(k) {
    const { W, H, u, m, mv, p } = k, blanco = "#ffffff", w = k.acostado ? W * 0.6 : W - 2 * m, pie = k.pie(m, H - mv, w, { color: blanco }), t = k.titulo(m, 0, w, H * 0.34, 21, { color: blanco }), arriba = k.arriba(m, 0, w, { color: blanco });
    t.y = pie.y - 4 * u - t.h; if (arriba) arriba.y = t.y - 2.5 * u - arriba.h;
    return Object.assign([k.imagen(0, 0, W, H), R(0, H * 0.2, W, H * 0.8 + 1, "#07090b", { color2: "none", angulo: 0, op: 0.92 }), arriba, t, ...pie.E], { fondo: "#07090b" });
  },
  polaroid(k) {
    const { W, H, u, m, mv, p } = k, a = k.acostado, l = a ? H * 0.68 : Math.min(W * 0.66, H * 0.46), x = a ? W * 0.76 - l / 2 : (W - l) / 2, y = a ? (H - l * 1.16) / 2 : mv, C = { alin: a ? "left" : "center" }, w = a ? W * 0.44 : W - 2 * m, pie = k.pie(m, H - mv, w, C), yt = a ? mv : y + l * 1.16 + 5 * u, arriba = k.arriba(m, yt, w, C), y0 = yt + (arriba ? arriba.h + 2 * u : 0);
    return [F("rayos", x + l / 2 - W * 1.3, y + l / 2 - W * 1.3, W * 2.6, W * 2.6, p.suave), ...girar([R(x, y, l, l * 1.16, "#fffdf8"), k.imagen(x + 3 * u, y + 3 * u, l - 6 * u, l * 0.92), R(x + l / 2 - 9 * u, y - 3 * u, 18 * u, 5.5 * u, p.fuerte, { op: 0.85, rot: 3 })], x + l / 2, y + l * 0.58, a ? 4 : -3.5), arriba, k.titulo(m, y0, w, Math.max(12 * u, pie.y - y0 - 3.5 * u), 18, C), ...pie.E];
  },
};
const CON_FOTO = ["foto", "polaroid"];

// ------------------------------------------------------------------ logos
const iniciales = (t) => t.split(/\s+/).filter((p, i, l) => p && (l.length < 2 || !/^(de|del|la|las|el|los|y|e|en|para|mi)$/i.test(p))).map((p) => p[0]).join("").slice(0, 2).toUpperCase() || "T";
const LOGOS = {
  sello(k) { const { W, H, u, p, f, c, az } = k, d = 46 * u, fig = az.de(["flor", "hexagono", "mancha", "arco", "escudo"]), y = H * 0.14, i = entrar(iniciales(c.titulo), W / 2 - d * 0.36, 0, d * 0.72, d * 0.6, 27 * u, { alin: "center", fuente: f.fuente, peso: f.peso, color: k.sobre, alto_linea: 1 }, f.esp); i.y = y + (d - i.h) / 2; return [F(fig, W / 2 - d / 2, y, d, d, p.fuerte), i, ...k.marca(H * 0.68)]; },
  cuadros(k) { const { W, H, u, p, az } = k, l = 21 * u, x = W / 2 - l, y = H * 0.13, C = az.mezcla([p.fuerte, p.tinta, mezclar(p.fuerte, p.fondo, 0.4), p.fuerte]); return [...[0, 1, 2, 3].map((i) => { const a = x + (i % 2) * l, b = y + (i > 1) * l, q = az.de(["cuarto", "cuarto", "hoja", "circulo"]); return q === "circulo" ? O(a + l / 2, b + l / 2, l / 2, C[i]) : F(q, a, b, l, l, C[i], { rot: 90 * Math.floor(az() * 4) }); }), ...k.marca(H * 0.68)]; },
  palabra(k) { const { W, H, u, p, f, c, az } = k, t = entrar(k.may(c.titulo), 7 * u, 0, W - 14 * u, 48 * u, 36 * u, { alin: "center", fuente: f.fuente, peso: f.peso, color: p.tinta, alto_linea: 0.95 }, f.esp - 0.01), b = k.bajada(12 * u, 0, W - 24 * u, { alin: "center" }), r = apilar([[t, 3 * u], [F(az.de(["ola", "zigzag"]), W / 2 - 14 * u, 0, 28 * u, 5 * u, p.fuerte), 4 * u], [b, 0]]); return correr(r.E, 0, (H - r.alto) / 2); },
  anillo(k) { const { W, H, u, p, f, c } = k, r = 40 * u, i = entrar(k.may(c.titulo), W / 2 - r * 0.72, 0, r * 1.44, r * 0.9, 22 * u, { alin: "center", fuente: f.fuente, peso: f.peso, color: p.tinta, alto_linea: 0.98 }, f.esp); i.y = (H - i.h) / 2; return [O(W / 2, H / 2, r, "none", { borde: 2.6 * u, color_borde: p.fuerte }), O(W / 2, H / 2, r - 3.6 * u, "none", { borde: 0.5 * u, color_borde: p.tinta }), F("estrella4", W / 2 - 3.5 * u, H / 2 - r * 0.72, 7 * u, 7 * u, p.fuerte), F("estrella4", W / 2 - 3.5 * u, H / 2 + r * 0.72 - 7 * u, 7 * u, 7 * u, p.fuerte), i]; },
  etiqueta(k) { const { W, H, u, p, f, c } = k, t = entrar(k.may(c.titulo), 16 * u, 0, W - 32 * u, 34 * u, 30 * u, { alin: "center", fuente: f.fuente, peso: f.peso, color: k.sobre, alto_linea: 1 }, f.esp), h = t.h + 13 * u; t.y = (H - t.h) / 2; return [...girar([R(8 * u, (H - h) / 2, W - 16 * u, h, p.fuerte, { radio: 6 * u }), t], W / 2, H / 2, -4)]; },
  dibujado(k) { const { W, H, u, p, c } = k, d = 48 * u, y = H * 0.13; return [O(W / 2, y + d / 2, d / 2, p.suave), k.foto ? k.imagen(W / 2 - d * 0.44, y + d * 0.06, d * 0.88, d * 0.88, { radio: d * 0.44 }) : dibujo(W / 2, y + d / 2, d * 0.62, c.dibujo), ...k.marca(H * 0.7)]; },
};

// ------------------------------------------------------------------ elegir y armar
const SUELTAS = ["gigante", "rayos", "mosaico", "marco", "ventana", "cinta", "entrada", "manchas", "eco", "aurora"];
function armarLamina({ lamina, paleta, letra, semilla = 1 }, ancho, alto, contenido, foto) {
  const p = typeof paleta === "string" ? PALETAS.find((x) => x.nombre === paleta) : paleta, f = typeof letra === "string" ? LETRAS.find((x) => x.fuente === letra) : letra, c = { arriba: "", titulo: "", bajada: "", boton: "", dibujo: "✨", ...contenido, detalles: (contenido.detalles || []).filter(Boolean) };
  const k = mesa(ancho, alto, c, p, f, azarDe(semilla), foto), logo = LOGOS[lamina];
  k.marca = (y) => { const w = ancho - 14 * k.u, t = entrar(k.may(c.titulo), 7 * k.u, y, w, 15 * k.u, 13 * k.u, { alin: "center", fuente: f.fuente, peso: f.peso, color: p.tinta, alto_linea: 1 }, f.esp), b = c.bajada && entrar(c.bajada, 7 * k.u, 0, w, 6 * k.u, 4 * k.u, { alin: "center", peso: 400, fuente: f.cuerpo, color: p.tinta }); return apilar([[t, 2 * k.u], [b, 0]], y).E; };
  const E = (logo || LAMINAS[lamina])(k);
  if (!E || foto && !logo && ![...E].some((e) => e?.tipo === "imagen")) return null;   // puso una foto: que se vea
  const n = (v) => Math.round(v * 10) / 10;
  const elementos = [...E].filter(Boolean).map((e) => ({ ...e, x: n(e.x), y: n(e.y), w: n(e.w), h: n(e.h), ...(e.radio ? { radio: n(e.radio) } : {}), ...(e.borde ? { borde: n(e.borde) } : {}), suelto: undefined }));
  return conIds({ ancho, alto, fondo: E.fondo || p.fondo, ...(E.fondo2 ? { fondo2: E.fondo2, angulo: E.angulo } : {}), elementos, contenido: c, paleta: [p.fondo, p.tinta, p.fuerte, p.suave] });
}
/** ¿Quedó bien? Ningún texto se pisa con otro, ni se sale, ni quedó ilegible de chico. */
function quedoBien(d) {
  const u = Math.min(d.ancho, d.alto) / 100, X = d.elementos.filter((e) => e.tipo === "texto" && !e.rot && e.fuente !== "Segoe UI Emoji" && e.w < d.ancho * 2).map((e) => { const w = Math.min(e.w, anchoTexto({ ...e }) || e.w), x = e.alin === "center" ? e.x + (e.w - w) / 2 : e.x; return { x, w, y: e.y + e.h * 0.06, h: e.h * 0.88, tam: e.tam }; });
  return X.every((a, i) => a.tam > 2 * u && a.x > -u && a.x + a.w < d.ancho + u && a.y > -u && a.y + a.h < d.alto + u && X.slice(i + 1).every((b) => a.x >= b.x + b.w || b.x >= a.x + a.w || a.y >= b.y + b.h || b.y >= a.y + a.h));
}
/** Una tanda de opciones distintas entre sí: composición, colores y letra. */
function combinar({ animo = "alegre", semilla, cuantas = 8, paleta = null, foto = null, logo = false }) {
  const az = azarDe(semilla), va = (l) => { const m = az.mezcla(l); return [...m.filter((x) => x.animos.includes(animo)), ...m.filter((x) => !x.animos.includes(animo))]; }, P = paleta ? [paleta] : va(PALETAS), L = va(LETRAS).slice(0, 6);
  const nombres = logo ? foto ? ["dibujado", ...az.mezcla(Object.keys(LOGOS).filter((x) => x !== "dibujado"))] : az.mezcla(Object.keys(LOGOS)) : foto ? [...CON_FOTO, ...az.mezcla(SUELTAS.filter((x) => !["eco", "entrada", "marco"].includes(x)))] : az.mezcla(SUELTAS);
  return Array.from({ length: cuantas }, (_, i) => ({ lamina: nombres[i % nombres.length], paleta: P[i % P.length], letra: L[(i + Math.floor(i / nombres.length)) % L.length], semilla: Math.floor(az() * 1e9) }));
}
/** Sin IA: saca un contenido razonable de lo que escribió la persona. */
const PISTAS = [[/\b(?:boda|casamiento|nos casamos)\b/i, "💍", "elegante"], [/\b(?:truco|conga|naipes|p[oó]ker)\b/i, "🃏", "divertido"], [/\b(?:rifa|sorteo|bingo|bono colaboraci[oó]n)\b/i, "🎟️", "divertido"], [/ajedrez/i, "♟️", "serio"], [/cumple|fiesta/i, "🎂", "divertido"], [/cienc|laborat|experim/i, "🔬", "alegre"], [/f[uú]tbol|deport|torneo|partido/i, "⚽", "urgente"], [/m[uú]sica|banda|recital|concierto/i, "🎸", "urgente"], [/perr|gat|mascot|veterin/i, "🐶", "tierno"], [/empanad/i, "🥟", "natural"], [/\btortas?\b|postre|alfajor|reposter/i, "🍰", "tierno"], [/hamburgues/i, "🍔", "urgente"], [/caf[eé]|panader|comida|restaur|pizza|\btort/i, "🍕", "natural"], [/planta|verde|ecol|recicl|jard/i, "🌱", "natural"], [/libro|escuela|liceo|clase|estudi/i, "📚", "serio"], [/viaje|playa|verano|turism/i, "🏖️", "alegre"], [/juego|gamer|minecraft|consola/i, "🎮", "tecnologico"], [/tecno|robot|\bapp\b|compu|\bia\b/i, "🤖", "tecnologico"], [/navidad/i, "🎄", "alegre"], [/amor|boda|casam|novi/i, "💍", "elegante"], [/oferta|descuento|venta|promo/i, "🛍️", "urgente"], [/cine|pel[ií]cula|teatro/i, "🎬", "elegante"], [/\barte\b|artist|dibuj|pintur/i, "🎨", "divertido"], [/beb[eé]|nacim/i, "🍼", "tierno"]];
const CUANDO = /(?:^|(?<!\b(?:la|una|cada|toda la))[\s,]+)((?:(?:el|este|esta)\s+)?(?:pr[oó]ximo\s+)?(?:(?:lunes|martes|mi[eé]rcoles|jueves|viernes|s[aá]bado|domingo|hoy|mañana)(?:\s+(?:a la\s+)?(?:mañana|tarde|noche))?(?:\s+\d{1,2}(?:\s+de\s+[a-z]+|\/\d{1,2})?)?|\d{1,2}(?:\s+de\s+(?:enero|febrero|marzo|abril|mayo|junio|julio|agosto|setiembre|septiembre|octubre|noviembre|diciembre)|\/\d{1,2}))(?:,?\s+(?:de|a las?|desde las?)\s+\d{1,2}(?:[:.]\d{2})?(?:\s*(?:a|hasta las?)\s*\d{1,2}(?:[:.]\d{2})?)?(?:\s*(?:hs?|horas))?)?)(?=$|[\s,.])/i;
const DONDE = /[\s,]+en\s+((?:la|el|los|las)\s+[^,.]{3,40}|casa de\s+[^,.]{2,30})$/i;
/** De «feria del barrio el sábado a las 10 en la plaza» saca el cuándo y el dónde, para que no queden pegados al título. */
function datosDe(t, evento) {
  let cuando = "", donde = ""; const mayus = (x) => (x[0]?.toUpperCase() || "") + x.slice(1);
  const resto = t.replace(CUANDO, (m, x) => { cuando = mayus(x.replace(/^(?:el|este|esta)\s+/i, "")); return " "; }).replace(/\s+([,.])/g, "$1").replace(/[\s,.]+$/, "").replace(DONDE, (m, x) => { if (!cuando && !evento) return m; donde = mayus(x.replace(/^(?:la|el|los|las)\s+/i, "")); return ""; }).replace(/\s+/g, " ").trim();
  return resto.length > 2 ? { resto, cuando, donde } : { resto: t, cuando: "", donde: "" };
}
/** «3 por $200»: en un cartel el precio se tiene que leer de lejos. */
const esPrecio = (t) => t.length < 26 && /^(?:desde |\d{1,2} (?:por|x) )?\$ ?\d/i.test(t);
const TELEFONO = /[\s,.;:]*(?:\b(?:(?:hac[eé] tu |hacer )?(?:pedidos?|consultas?|reservas?|contacto|informes|llam[aá](?:me|nos|r)?|escrib[ií](?:me|nos)?|whatsapp|wpp|tel[eé]fono|tel|cel(?:ular)?)[\s.:]+(?:(?:por|al?|de|tel[eé]fono|whatsapp|wpp|celular|n[uú]mero)[\s.:]+)*))?\b(0?9\d[\s-]?\d{3}[\s-]?\d{3}|[24]\d{3}[\s-]?\d{4})(?!\d)/i;
const PRECIO = /[\s,;]+(?:(?<que>inscripci[oó]n|entradas?|cada n[uú]mero|el n[uú]mero|bono)[\s:]+(?:de\s+)?)?(?:(?:a|por|desde|est[aá]n? a|cuestan?|salen?)\s+)?(\d{1,2}\s*(?:x|por)\s*\$?\s*\d{2,3}(?:\.?\d{3})*(?![\d.]*\d)|\$\s?\d{1,3}(?:\.?\d{3})*|\d{1,3}(?:\.?\d{3})*\s*pesos)(\s+(?:cada un[oa]|c\/u|la docena|la media docena|el kilo|la porci[oó]n|la hora|por mes))?(?=$|[\s,.;])/i;
/** Un cartel para vender sin el precio o sin el teléfono no sirve: se sacan antes de armar el título. */
function ventaDe(t) {
  let precio = "", tel = ""; const mayus = (x) => (x[0]?.toUpperCase() || "") + x.slice(1);
  let resto = t.replace(TELEFONO, (m, x) => { tel = `${/reserva/i.test(m) ? "Reservas" : /consulta|informe/i.test(m) ? "Consultas" : /pedido/i.test(m) ? "Pedidos" : "WhatsApp"}${/pedido|reserva|consulta|informe/i.test(m) ? " al" : ""} ${x}`; if (!/whats|wpp|^\s*[\s,.;:]*0?9/i.test(m) && tel.startsWith("WhatsApp")) tel = `Tel. ${x}`; return " "; })
    .replace(PRECIO, (m, que, x, cada) => { precio = mayus((que ? `${que} ` : "") + x.replace(/\s*pesos$/i, "").replace(/^(\d{1,2})\s*(?:x|por)\s*\$?\s*/i, "$1 por $$").replace(/^(?=\d[\d.]*$)/, "$$").replace(/\$\s+/, "$$")) + (cada || ""); return ", "; }).replace(/\s+([,.;])/g, "$1").replace(/^[\s,.;]+|[\s,.;]+$/g, "");
  return resto.length > 2 ? { resto, precio, tel } : { resto: t, precio: "", tel: "" };
}
/** «Se perdió mi perro Toby, marrón, en Las Acacias»: a quién buscan, cómo es y dónde, sin una palabra de más. */
const PERDIDO = /\bse\s+(?:me\s+|nos\s+)?(perdi[oó]|busca|escap[oó]|extravi[oó])\s+(?:a\s+)?(?:(?:mi|nuestr[oa]|una?|el|la)\s+)?((?:perr|gat|cachorr|cotorr|lor|conej|tortug|mascot|caball|yegu)[a-zñ]*)(?:\s+(?:llamad[oa]\s+|que se llama\s+|de nombre\s+)?([A-ZÁÉÍÓÚÑ][a-záéíóúñ]+))?/i;
function perdidoDe(t, tel) {
  const m = PERDIDO.exec(t); if (!m) return null;
  const mayus = (x) => (x[0]?.toUpperCase() || "") + x.slice(1), nombre = m[3] && /^[A-ZÁÉÍÓÚÑ]/.test(m[3]) ? m[3] : "";
  const { cuando } = datosDe(t, true), resto = t.replace(CUANDO, " "), sigue = PERDIDO.exec(resto) || m, cola = resto.slice(sigue.index + sigue[0].length - (sigue[3] && !nombre ? sigue[3].length : 0));
  let donde = ""; const senas = cola.replace(/(?:^|[\s,]+)(?:en|por|cerca de)\s+(?:el barrio\s+)?([^,.]{3,40})/i, (_, x) => { donde = mayus(x.trim()); return ""; }).replace(/^[\s,.;:]+|[\s,.;:]+$/g, "");
  const verbo = { p: "Se perdió", b: "Se busca", e: /^esc/i.test(m[1]) ? "Se escapó" : "Se perdió" }[m[1][0].toLowerCase()];
  return { arriba: nombre ? mayus(m[2].toLowerCase()) : "", titulo: `${verbo} ${nombre || m[2].toLowerCase()}`.slice(0, 60), bajada: mayus(senas).slice(0, 120), detalles: [cuando, donde || "[lugar]", tel || "[teléfono]"].filter(Boolean), boton: "", dibujo: /^(gat)/i.test(m[2]) ? "🐱" : /^(perr|cachorr)/i.test(m[2]) ? "🐶" : "🐾", animo: "serio" };
}
function contenidoDe(entero) {
  const { resto: pedido, precio, tel } = ventaDe(entero.trim().replace(/\s+/g, " "));
  const perdido = perdidoDe(pedido, tel); if (perdido) return perdido;
  const evento = (!precio || /^(?:inscri|entrad)/i.test(precio)) && /invitac|fiesta|feria|cumple|torneo|recital|charla|taller|bingo|bautismo/i.test(pedido), { resto, cuando, donde } = datosDe(pedido.trim().replace(/\s+/g, " "), evento);
  const t = resto.replace(/\s+/g, " "), corto = t.replace(/^(por favor[, ]*)?(haceme|hac[eé]|dise[ñn]ame|dise[ñn][aá]|quiero|necesito|me pod[eé]s hacer)\s+/i, "").replace(/^(una?|el|la)\s+/i, "").replace(/^(afiche|cartel|p[oó]ster|flyer|volante|invitaci[oó]n|publicaci[oó]n|post|historia|portada|miniatura|logo|logotipo|tarjeta|banner|presentaci[oó]n|dise[ñn]o)(\s+(personal|de presentaci[oó]n|de visita|para (instagram|facebook|whatsapp|redes)))?\s+(?:que\s+(?:diga|dice)[\s:]+|(para|de|del|sobre|con)\s+)/i, "").replace(/^(?:afiche|cartel|p[oó]ster|flyer|volante)\s+(?=(?:torneo|venta|feria|fiesta|rifa|sorteo|bingo|taller|clases?|cerrado|abierto|se|hay|no|oferta|promo|busco|alquilo|vendo|cumple)\b)/i, "").replace(/^(?:para\s+)?(?:vender|vendo|ofrecer|ofrezco|promocionar|anunciar|publicitar)\s+(?=\S{3})/i, "").replace(/^(una?|el|la|mi|los|las)\s+/i, "").split(/[,.;:]/)[0].trim(), [, dib, animo] = PISTAS.find(([r]) => r.test(t)) || [0, "✨", "alegre"];
  return { arriba: "", titulo: (corto[0]?.toUpperCase() || "") + (corto.length > 60 ? corto.slice(1, 60).replace(/\s+\S*$/, "").replace(/(\s+(de|del|la|el|los|las|en|y|a|para|con|que))+$/i, "") : corto.slice(1)), bajada: precio, detalles: [cuando || (evento ? "[día y hora]" : ""), donde || (evento ? "[lugar]" : ""), tel].filter(Boolean), boton: "", dibujo: dib, animo };
}
