"use strict";
// El motor de las piezas 3D. Una pieza es una lista de pasos con medidas; acá se vuelve una malla cerrada, se revisa y se guarda como 3MF o STL.
// Cada forma es una función que dice a qué distancia está un punto de su borde (negativo = adentro): sumar y restar es sacar el menor o el mayor.
// Corre igual en la ventana y en un hilo aparte (new Worker("pieza3d.js")). Mismo formato que pieza.py. Milímetros; z es para arriba.

const Pieza3D = (() => {
  const { min, max, abs, sqrt, hypot, sin, cos, PI, floor, ceil, round } = Math, INF = Infinity;

  // ---------------------------------------------------------------- medidas: un número o una cuenta («ancho/2 - pared»)
  function cuenta(v, medidas) {
    if (typeof v === "number") return v;
    const t = String(v ?? "").match(/\d+(?:\.\d+)?|[a-z_][a-z0-9_]*|[-+*/(),]/gi) || [];
    let i = 0;
    const mal = () => { throw new Error(`No entiendo la medida «${v}».`); };
    const suma = () => { let a = prod(); while (t[i] === "+" || t[i] === "-") a = t[i++] === "+" ? a + prod() : a - prod(); return a; };
    const prod = () => { let a = uno(); while (t[i] === "*" || t[i] === "/") a = t[i++] === "*" ? a * uno() : a / uno(); return a; };
    const uno = () => {
      const x = t[i++];
      if (x === "-") return -uno();
      if (x === "+") return uno();
      if (x === "(") { const a = suma(); if (t[i++] !== ")") mal(); return a; }
      if (/^\d/.test(x || "")) return Number(x);
      if ((x === "min" || x === "max") && t[i] === "(") { i++; const l = [suma()]; while (t[i] === ",") { i++; l.push(suma()); } if (t[i++] !== ")") mal(); return Math[x](...l); }
      if (x && Object.hasOwn(medidas, x)) return medidas[x];
      return mal();
    };
    const r = suma();
    if (i < t.length || !Number.isFinite(r)) mal();
    return r;
  }
  const valores = (doc) => Object.fromEntries((doc.medidas || []).map((m) => [m.id, Number(m.valor)]));

  // ---------------------------------------------------------------- formas
  // Un dibujo plano (distancia d2) levantado hasta medio alto h, con el canto redondeado (c) o en chaflán (ch).
  const levantar = (d2, z, h, c, ch) => {
    const dz = abs(z) - h;
    if (ch) return max(d2, dz, (d2 + dz + ch) * Math.SQRT1_2);
    const a = d2 + c, b = dz + c;
    return min(max(a, b), 0) + hypot(max(a, 0), max(b, 0)) - c;
  };
  const enCaja = (x, y, a, b, r) => { const u = abs(x) - a + r, v = abs(y) - b + r; return min(max(u, v), 0) + hypot(max(u, 0), max(v, 0)) - r; };
  function poligono(p, eje) {   // con eje = true no cuenta el lado que va por el eje de giro
    const n = p.length, L = [];
    for (let i = 0; i < n; i++) { const [ax, ay] = p[i], [bx, by] = p[(i + 1) % n], dx = bx - ax, dy = by - ay; L.push([ax, ay, by, dx, dy, dx * dx + dy * dy || 1e-9, eje && ax <= 1e-6 && bx <= 1e-6]); }
    return (x, y) => {
      let d = INF, dentro = false;
      for (const [ax, ay, by, dx, dy, l, no] of L) {
        const wx = x - ax, wy = y - ay;
        if (!no) { const t = max(0, min(1, (wx * dx + wy * dy) / l)), ex = wx - dx * t, ey = wy - dy * t; d = min(d, ex * ex + ey * ey); }
        if (ay > y !== by > y && wx < (dx * wy) / dy) dentro = !dentro;
      }
      return dentro ? -sqrt(d) : sqrt(d);
    };
  }
  const areaDe = (p) => p.reduce((s, [x, y], i) => { const [a, b] = p[(i + 1) % p.length]; return s + x * b - a * y; }, 0) / 2;

  // Letras: se dibujan grandes y de ahí se saca la distancia al borde.
  const letras = new Map();
  function campoTexto(texto, fuente, gruesa) {
    const clave = `${gruesa}|${fuente}|${texto}`;
    if (letras.has(clave)) return letras.get(clave);
    const T = min(150, 6000 / max(8, texto.length)), M = 24, f = `${gruesa ? 800 : 500} ${T}px "${fuente}", "Segoe UI", sans-serif`, c = new OffscreenCanvas(8, 8);
    let x = c.getContext("2d", { willReadFrequently: true });
    x.font = f;
    const m = x.measureText(texto), izq = ceil(m.actualBoundingBoxLeft), arr = ceil(m.actualBoundingBoxAscent), w = izq + ceil(m.actualBoundingBoxRight) + 2 * M, h = arr + ceil(m.actualBoundingBoxDescent) + 2 * M;
    if (w <= 2 * M || h <= 2 * M) throw new Error("El texto está vacío.");
    c.width = w; c.height = h; x = c.getContext("2d", { willReadFrequently: true });
    x.font = f; x.fillText(texto, M + izq, M + arr);
    const px = x.getImageData(0, 0, w, h).data, G = 1e12, a = new Float64Array(w * h), b = new Float64Array(w * h);
    for (let i = 0; i < a.length; i++) { const v = px[i * 4 + 3] / 255; a[i] = v >= 1 ? 0 : v <= 0 ? G : max(0, 0.5 - v) ** 2; b[i] = v <= 0 ? 0 : v >= 1 ? G : max(0, v - 0.5) ** 2; }
    const largo = max(w, h), v = new Int32Array(largo), z = new Float64Array(largo + 1), g = new Float64Array(largo);
    const tira = (A, o, paso, n) => {
      for (let q = 0; q < n; q++) g[q] = A[o + q * paso];
      let k = 0; v[0] = 0; z[0] = -INF; z[1] = INF;
      for (let q = 1; q < n; q++) { let s; do { const r = v[k]; s = (g[q] - g[r] + q * q - r * r) / (2 * (q - r)); } while (s <= z[k] && --k > -1); k++; v[k] = q; z[k] = s; z[k + 1] = INF; }
      k = 0;
      for (let q = 0; q < n; q++) { while (z[k + 1] < q) k++; A[o + q * paso] = g[v[k]] + (q - v[k]) ** 2; }
    };
    for (const A of [a, b]) { for (let i = 0; i < w; i++) tira(A, i, w, h); for (let j = 0; j < h; j++) tira(A, j * w, 1, w); }
    const d = new Float32Array(w * h);
    for (let i = 0; i < d.length; i++) d[i] = sqrt(a[i]) - sqrt(b[i]);
    const r = { d, w, h, M, alto: h - 2 * M, ancho: w - 2 * M };
    if (letras.size > 40) letras.clear();
    letras.set(clave, r);
    return r;
  }

  // Cada una: { f(x, y, z), b: medio tamaño en cada eje }, centrada en el cero.
  const pos = (v, que) => { if (!(v > 0)) throw new Error(`${que} tiene que ser mayor que cero.`); return v; };
  const FORMAS = {
    caja(p, n) {
      const a = pos(n(p.ancho), "El ancho") / 2, b = pos(n(p.fondo), "El fondo") / 2, h = pos(n(p.alto), "El alto") / 2, tope = min(a, b), c = min(n(p.canto), tope, h), r = min(max(n(p.redondeo), c), tope), ch = min(n(p.chaflan), tope, h);
      return { b: [a, b, h], f: (x, y, z) => levantar(enCaja(x, y, a, b, r), z, h, c, ch) };
    },
    cilindro(p, n) {
      const r = pos(n(p.d), "El diámetro") / 2, h = pos(n(p.alto), "El alto") / 2, r2 = p.d2 == null ? r : max(0, n(p.d2)) / 2;
      if (abs(r - r2) > 1e-6) { const g = poligono([[0, -h], [r, -h], [r2, h], [0, h]], true); return { b: [max(r, r2), max(r, r2), h], f: (x, y, z) => g(hypot(x, y), z) }; }
      const c = min(n(p.canto), r, h), ch = min(n(p.chaflan), r, h);
      return { b: [r, r, h], f: (x, y, z) => levantar(hypot(x, y) - r, z, h, c, ch) };
    },
    esfera(p, n) {
      const d = p.d == null ? 0 : n(p.d), a = pos(p.ancho == null ? d : n(p.ancho), "El tamaño") / 2, b = pos(p.fondo == null ? d || 2 * a : n(p.fondo), "El tamaño") / 2, c = pos(p.alto == null ? d || 2 * a : n(p.alto), "El tamaño") / 2, m = min(a, b, c);
      return { b: [a, b, c], f: a === b && b === c ? (x, y, z) => hypot(x, y, z) - a : (x, y, z) => (hypot(x / a, y / b, z / c) - 1) * m };
    },
    prisma(p, n) {
      const l = max(3, min(24, round(n(p.lados)))), r = pos(n(p.d), "El diámetro") / 2, pts = Array.from({ length: l }, (_, i) => { const t = PI / 2 + (2 * PI * i) / l; return [r * cos(t), r * sin(t)]; });
      return FORMAS.perfil({ ...p, puntos: pts }, n);
    },
    engranaje(p, n) {   // dientes de evolvente a 20°, los comunes: dos con el mismo módulo engranan entre sí
      const z = max(6, min(120, round(n(p.dientes)))), mod = p.modulo == null ? pos(n(p.d), "El diámetro") / (z + 2) : pos(n(p.modulo), "El módulo"), h = pos(n(p.alto), "El alto") / 2;
      const rp = (mod * z) / 2, rb = rp * cos((20 * PI) / 180), ra = rp + mod, rf = max(rp - 1.25 * mod, mod * 0.5), inv = (a) => Math.tan(a) - a, medio = (r) => PI / (2 * z) - 0.03 / z + inv((20 * PI) / 180) - inv(Math.acos(min(1, rb / r)));
      const lado = [[rf, medio(max(rf, rb))]]; for (let i = 0; i <= 5; i++) { const r = max(rf, rb) + ((ra - max(rf, rb)) * i) / 5; lado.push([r, max(0.02 / z, medio(r))]); }
      const L = []; for (const k of [-1, 0, 1]) for (const [r, a] of [...lado.map(([r, a]) => [r, -a]), ...[...lado].reverse()]) { const t = (2 * PI * k) / z + a; L.push([r * cos(t), r * sin(t)]); }
      const S = L.slice(1).map((b, i) => { const a = L[i], dx = b[0] - a[0], dy = b[1] - a[1]; return [a[0], a[1], dx, dy, dx * dx + dy * dy || 1e-9]; }), W = [[0, 0], ...L], c = min(n(p.canto), h), ch = min(n(p.chaflan), h);
      const g = (x, y) => {
        const R = hypot(x, y), t = Math.atan2(y, x), a = t - round((t * z) / (2 * PI)) * ((2 * PI) / z), u = R * cos(a), v = R * sin(a); let m = INF, dentro = false;
        for (const [ax, ay, dx, dy, l] of S) { const k = max(0, min(1, ((u - ax) * dx + (v - ay) * dy) / l)); m = min(m, (u - ax - dx * k) ** 2 + (v - ay - dy * k) ** 2); }
        for (let i = 0, j = W.length - 1; i < W.length; j = i++) if (W[i][1] > v !== W[j][1] > v && u < ((W[j][0] - W[i][0]) * (v - W[i][1])) / (W[j][1] - W[i][1]) + W[i][0]) dentro = !dentro;
        return dentro || R < rf * 0.9 ? -sqrt(m) : sqrt(m);
      };
      return { b: [ra, ra, h], f: (x, y, z) => levantar(g(x, y), z, h, c, ch) };
    },
    toro(p, n) {
      const R = pos(n(p.d), "El diámetro") / 2, r = pos(n(p.grosor), "El grosor") / 2;
      return { b: [R + r, R + r, r], f: (x, y, z) => hypot(hypot(x, y) - R, z) - r };
    },
    perfil(p, n) {   // un contorno dibujado con puntos [x, y], levantado
      const r = max(0, n(p.redondeo)), h = pos(n(p.alto), "El alto") / 2;
      let q = p.puntos.map(([x, y]) => [n(x), n(y)]);
      if (q.length < 3 || abs(areaDe(q)) < 1e-6) throw new Error("El contorno necesita al menos tres puntos que encierren algo.");
      const xs = q.map((a) => a[0]), ys = q.map((a) => a[1]), cx = (max(...xs) + min(...xs)) / 2, cy = (max(...ys) + min(...ys)) / 2, a = (max(...xs) - min(...xs)) / 2, b = (max(...ys) - min(...ys)) / 2;
      if (r) q = achicar(q, min(r, a * 0.9, b * 0.9));
      const g = poligono(q), k = r ? min(r, a * 0.9, b * 0.9) : 0, c = min(n(p.canto), a, b, h), ch = min(n(p.chaflan), a, b, h);
      return { b: [a, b, h], c: [cx, cy, 0], f: (x, y, z) => levantar(g(x, y) - k, z, h, c, ch) };
    },
    revolucion(p, n) {   // un perfil de puntos [radio, z] que gira alrededor del eje
      const q = p.puntos.map(([r, z]) => [max(0, n(r)), n(z)]), zs = q.map((a) => a[1]), R = max(...q.map((a) => a[0]));
      if (q.length < 3 || abs(areaDe(q)) < 1e-6) throw new Error("El perfil necesita al menos tres puntos que encierren algo.");
      const g = poligono(q, true), c = (max(...zs) + min(...zs)) / 2;
      return { b: [R, R, (max(...zs) - min(...zs)) / 2], c: [0, 0, c], f: (x, y, z) => g(hypot(x, y), z) };
    },
    barra(p, n) {   // un caño macizo que pasa por varios puntos [x, y, z]
      const r = pos(n(p.d), "El diámetro") / 2, q = p.puntos.map((a) => a.map(n)), eje = (i) => q.map((a) => a[i]);
      if (q.length < 2) throw new Error("La barra necesita por lo menos dos puntos.");
      const T = q.slice(1).map((b, i) => { const a = q[i], d = [b[0] - a[0], b[1] - a[1], b[2] - a[2]]; return [a, d, d[0] ** 2 + d[1] ** 2 + d[2] ** 2 || 1e-9]; });
      return { b: [0, 1, 2].map((i) => (max(...eje(i)) - min(...eje(i))) / 2 + r), c: [0, 1, 2].map((i) => (max(...eje(i)) + min(...eje(i))) / 2), f: (x, y, z) => { let m = INF; for (const [a, d, l] of T) { const u = x - a[0], v = y - a[1], w = z - a[2], t = max(0, min(1, (u * d[0] + v * d[1] + w * d[2]) / l)); m = min(m, (u - d[0] * t) ** 2 + (v - d[1] * t) ** 2 + (w - d[2] * t) ** 2); } return sqrt(m) - r; } };
    },
    texto(p, n) {
      const g = campoTexto(String(p.texto || "").slice(0, 60), p.fuente || "Segoe UI", p.gruesa !== false), h = pos(n(p.alto), "El alto") / 2, k = pos(n(p.tam), "El tamaño de la letra") / 108 * (108 / g.alto), W = g.w, H = g.h;
      const ancho = p.ancho == null ? 0 : n(p.ancho), e = ancho > 0 ? min(k, ancho / g.ancho) : k;   // «ancho»: hasta dónde puede llegar
      return { b: [(g.ancho * e) / 2, (g.alto * e) / 2, h], f: (x, y, z) => {
        const u = x / e + W / 2 - 0.5, v = H / 2 - 0.5 - y / e, a = max(0, min(W - 1.001, u)), b = max(0, min(H - 1.001, v)), i = floor(a), j = floor(b), s = a - i, t = b - j, o = j * W + i, d = g.d;
        return levantar(((d[o] * (1 - s) + d[o + 1] * s) * (1 - t) + (d[o + W] * (1 - s) + d[o + W + 1] * s) * t + hypot(u - a, v - b)) * e, z, h, 0, 0);
      } };
    },
  };
  // Mete el contorno para adentro r; después se infla otra vez y las puntas quedan redondas.
  function achicar(q, r) {
    const s = areaDe(q) > 0 ? 1 : -1, n = q.length;
    return q.map((b, i) => {
      const a = q[(i + n - 1) % n], c = q[(i + 1) % n], l1 = hypot(b[0] - a[0], b[1] - a[1]) || 1, l2 = hypot(c[0] - b[0], c[1] - b[1]) || 1, n1 = [(-(b[1] - a[1]) / l1) * s, ((b[0] - a[0]) / l1) * s], n2 = [(-(c[1] - b[1]) / l2) * s, ((c[0] - b[0]) / l2) * s], k = r / max(0.25, 1 + n1[0] * n2[0] + n1[1] * n2[1]);
      return [b[0] + (n1[0] + n2[0]) * k, b[1] + (n1[1] + n2[1]) * k];
    });
  }

  // ---------------------------------------------------------------- de los pasos a una sola función
  const por = (A, B) => { const r = new Array(9); for (let i = 0; i < 3; i++) for (let j = 0; j < 3; j++) r[i * 3 + j] = A[i * 3] * B[j] + A[i * 3 + 1] * B[3 + j] + A[i * 3 + 2] * B[6 + j]; return r; };
  function giro(x, y, z) {
    const g = PI / 180, [a, b, c, d, e, f] = [cos(x * g), sin(x * g), cos(y * g), sin(y * g), cos(z * g), sin(z * g)];
    return por([e, -f, 0, f, e, 0, 0, 0, 1], por([c, 0, d, 0, 1, 0, -d, 0, c], [1, 0, 0, 0, a, -b, 0, b, a]));
  }
  const DIR = { arriba: [2, 1], abajo: [2, -1], derecha: [0, 1], izquierda: [0, -1], atras: [1, 1], frente: [1, -1] };

  function armarCuerpo(cuerpo, medidas) {
    const n = (v) => (v == null || v === "" ? 0 : cuenta(v, medidas)), P = [];
    let caja = null;   // [x0, y0, z0, x1, y1, z1] de lo que hay hasta ahora
    for (const [k, p] of (cuerpo.pasos || []).entries()) {
      try {
        if (p.op === "vaciar") {
          if (!caja) throw new Error("no hay nada para vaciar.");
          const pared = pos(n(p.pared), "La pared"), dir = DIR[p.abierto] || null, corte = dir ? (dir[1] > 0 ? caja[3 + dir[0]] - pared - 0.01 : caja[dir[0]] + pared + 0.01) : 0;
          P.push({ op: 3, pared, dir, corte });
          continue;
        }
        if (!Object.hasOwn(FORMAS, p.forma)) throw new Error(`no conozco la forma «${p.forma}».`);
        const s = FORMAS[p.forma](p, n), c = s.c || [0, 0, 0], g = (p.giro || [0, 0, 0]).map(n), q = (p.pos || [0, 0, 0]).map(n), op = { sumar: 0, restar: 1, cortar: 2 }[p.op] ?? 0, suave = max(0, n(p.suave));
        let R = giro(...g);
        // Un dibujo plano se para derecho: con eje x sus puntos son [y, z]; con eje y son [x, z] y se lee de frente.
        const plano = p.forma === "perfil" || p.forma === "texto";
        if (p.eje === "x") R = por(R, plano ? [0, 0, 1, 1, 0, 0, 0, 1, 0] : giro(0, 90, 0)); else if (p.eje === "y") R = por(R, giro(plano ? 90 : -90, 0, 0));
        const medio = (M) => [0, 1, 2].map((i) => abs(M[i * 3]) * s.b[0] + abs(M[i * 3 + 1]) * s.b[1] + abs(M[i * 3 + 2]) * s.b[2]);
        const centro = (M) => [0, 1, 2].map((i) => M[i * 3] * c[0] + M[i * 3 + 1] * c[1] + M[i * 3 + 2] * c[2]);
        if (p.base != null) q[2] = n(p.base) + medio(R)[2] - centro(R)[2];
        // copias: en fila, en ronda alrededor del cero, o en espejo
        let T = [[R, q]];
        const rep = p.repetir;
        if (rep) {
          const N = max(1, min(120, round(n(rep.n)))), paso = (rep.paso || [0, 0, 0]).map(n);
          T = Array.from({ length: N }, (_, i) => { if (!rep.ronda) return [R, [q[0] + paso[0] * i, q[1] + paso[1] * i, q[2] + paso[2] * i]]; const G = giro(0, 0, (360 * i) / N); return [por(G, R), [G[0] * q[0] + G[1] * q[1], G[3] * q[0] + G[4] * q[1], q[2]]]; });
        }
        const copias = T.map(([M, t]) => ({ M, t, e: [1, 1] }));
        for (const [i, eje] of ["x", "y"].entries()) if (String(p.espejo || "").includes(eje)) copias.push(...copias.map((x) => ({ ...x, e: i ? [x.e[0], -1] : [-1, x.e[1]] })));
        if (copias.length > 480) throw new Error("son demasiadas copias.");
        for (const x of copias) {
          const h = medio(x.M), o = centro(x.M), w = [0, 1, 2].map((i) => (o[i] + x.t[i]) * (x.e[i] ?? 1)), b = [w[0] - h[0], w[1] - h[1], w[2] - h[2], w[0] + h[0], w[1] + h[1], w[2] + h[2]];
          if (!op) caja = caja ? caja.map((v, i) => (i < 3 ? min : max)(v, b[i])) : b;
          Object.assign(x, { c: w, h });
        }
        if (op === 2 && caja) { const u = [0, 1, 2, 3, 4, 5].map((i) => (i < 3 ? min(...copias.map((x) => x.c[i] - x.h[i])) : max(...copias.map((x) => x.c[i - 3] + x.h[i - 3])))); caja = caja.map((v, i) => (i < 3 ? max : min)(v, u[i])); }
        P.push({ op, suave, f: s.f, copias, piso: op || !suave ? -INF : caja[2] });   // fundir no puede abultar la base para abajo
      } catch (e) { throw new Error(`Paso ${k + 1}${p.nombre ? ` (${p.nombre})` : ""}: ${e.message}`); }
    }
    if (!caja || !P.some((p) => p.op === 0)) throw new Error(`«${cuerpo.nombre || "La pieza"}» todavía no tiene nada sumado.`);
    const una = (p, x, y, z, tope) => {
      let m = INF;
      for (const { M, t, e, c, h } of p.copias) {
        const lejos = hypot(max(abs(x - c[0]) - h[0], 0), max(abs(y - c[1]) - h[1], 0), max(abs(z - c[2]) - h[2], 0));
        if (lejos > tope || lejos > m) { m = min(m, max(lejos, 1e-6)); continue; }   // está más lejos de lo que importa
        const u = x * e[0] - t[0], v = y * e[1] - t[1], w = z - t[2];
        m = min(m, p.f(M[0] * u + M[3] * v + M[6] * w, M[1] * u + M[4] * v + M[7] * w, M[2] * u + M[5] * v + M[8] * w));
      }
      return m;
    };
    const hasta = (k, x, y, z) => {
      let d = INF;
      for (let i = 0; i < k; i++) {
        const p = P[i];
        if (p.op === 3) {
          let q = d;
          if (p.dir) { const [e, s] = p.dir, v = [x, y, z]; if (s > 0 ? v[e] > p.corte : v[e] < p.corte) { v[e] = p.corte; q = hasta(i, v[0], v[1], v[2]); } }
          d = max(d, -(q + p.pared));
          continue;
        }
        const s = p.suave;
        if (p.op === 0) { const a = una(p, x, y, z, d + 2 * s); if (s && d < INF) { const t = max(s - abs(d - a), 0) / s; d = max(min(d, a) - t * t * s * 0.25, p.piso - z); } else d = min(d, a); }
        else if (p.op === 1) { const a = -una(p, x, y, z, s - d + s); if (s) { const t = max(s - abs(d - a), 0) / s; d = max(d, a) + t * t * s * 0.25; } else d = max(d, a); }
        else d = max(d, una(p, x, y, z, INF));
      }
      return d;
    };
    const holgura = max(0, ...P.map((p) => (p.suave || 0) / 4));
    return { f: (x, y, z) => hasta(P.length, x, y, z), caja: caja.map((v, i) => (i < 3 ? v - holgura : v + holgura)) };
  }

  // ---------------------------------------------------------------- la malla: un vértice por hoja de superficie en cada cubito («dual contouring»), cerrada
  const ESQ = [0, 1, 2, 3, 4, 5, 6, 7].map((i) => [i & 1, (i >> 1) & 1, i >> 2]);
  const ARI = []; for (let e = 0; e < 3; e++) for (let i = 0; i < 8; i++) if (!((i >> e) & 1)) ARI.push([i, i | (1 << e), e]);
  const CARAS = []; for (let e = 0; e < 3; e++) for (const l of [0, 1]) { const u = 1 << ((e + 1) % 3), v = 1 << ((e + 2) % 3), o = l << e; CARAS.push([o, o | u, o | u | v, o | v]); }
  const ariDe = (a, b) => ARI.findIndex(([p, q]) => (p === a && q === b) || (p === b && q === a));
  // Para cada una de las 256 maneras de estar adentro o afuera: a qué hoja va cada arista.
  const HOJAS = Array.from({ length: 256 }, (_, m) => {
    const dentro = (i) => (m >> i) & 1, p = ARI.map((_, i) => i), raiz = (i) => (p[i] === i ? i : raiz(p[i])), junta = (a, b) => { p[raiz(a)] = raiz(b); };
    for (const c of CARAS) {
      const cruza = c.map((a, i) => (dentro(a) !== dentro(c[(i + 1) % 4]) ? ariDe(a, c[(i + 1) % 4]) : -1)), cuales = cruza.filter((x) => x >= 0);
      if (cuales.length === 2) junta(...cuales);
      else if (cuales.length === 4) c.forEach((a, i) => { if (dentro(a)) junta(cruza[i], cruza[(i + 3) % 4]); });
    }
    const orden = [], r = ARI.map(([a, b], i) => { if (dentro(a) === dentro(b)) return -1; const x = raiz(i); if (!orden.includes(x)) orden.push(x); return orden.indexOf(x); });
    return { de: r, n: orden.length };
  });

  function mallar(f, caja, h) {
    const B = 8, o = [0, 1, 2].map((i) => caja[i] - h * (1.37 + i * 0.11)), N = [0, 1, 2].map((i) => ceil(((caja[i + 3] - o[i]) / h + 1.5) / B)), R = (h * B * sqrt(3)) / 2, S = B + 1;
    const [NX, NY] = [N[0] * B + 1, N[1] * B + 1], id = (i, j, k) => (k * NY + j) * NX + i, bloques = [];
    for (let c = 0; c < N[2]; c++) for (let b = 0; b < N[1]; b++) for (let a = 0; a < N[0]; a++) if (abs(f(o[0] + (a + 0.5) * B * h, o[1] + (b + 0.5) * B * h, o[2] + (c + 0.5) * B * h)) <= R * 1.02) bloques.push([a * B, b * B, c * B]);
    const cruces = new Map(), V = [], celdas = new Map(), val = new Float64Array(S * S * S), g = h * 0.02;
    const cruce = (i, j, k, e, va, vb) => {   // dónde corta la superficie esta arista, y para dónde mira
      const clave = id(i, j, k) * 3 + e;
      let c = cruces.get(clave);
      if (c) return c;
      const p = [o[0] + i * h, o[1] + j * h, o[2] + k * h], en = (t) => f(p[0] + (e === 0 ? t * h : 0), p[1] + (e === 1 ? t * h : 0), p[2] + (e === 2 ? t * h : 0));
      let a = 0, b = 1, t = va / (va - vb);
      for (let q = 0; q < 14; q++) {
        t = min(b - (b - a) * 0.02, max(a + (b - a) * 0.02, t));
        const v = en(t);
        if (abs(v) < 1e-5) break;
        if (v < 0 === va < 0) { a = t; va = v; } else { b = t; vb = v; }
        t = q % 3 === 2 ? (a + b) / 2 : a + ((b - a) * va) / (va - vb);
        if (b - a < 1e-5) break;
      }
      p[e] += t * h;
      let nx = f(p[0] + g, p[1], p[2]) - f(p[0] - g, p[1], p[2]), ny = f(p[0], p[1] + g, p[2]) - f(p[0], p[1] - g, p[2]), nz = f(p[0], p[1], p[2] + g) - f(p[0], p[1], p[2] - g);
      const l = hypot(nx, ny, nz) || 1;
      c = [p[0], p[1], p[2], nx / l, ny / l, nz / l, 0, i, j, k, e];
      cruces.set(clave, c);
      return c;
    };
    for (const [bi, bj, bk] of bloques) {
      let hay = 0;
      for (let k = 0, q = 0; k < S; k++) for (let j = 0; j < S; j++) for (let i = 0; i < S; i++, q++) { const v = f(o[0] + (bi + i) * h, o[1] + (bj + j) * h, o[2] + (bk + k) * h); val[q] = v; hay |= v < 0 ? 1 : 2; }
      if (hay !== 3) continue;
      for (let k = 0; k < B; k++) for (let j = 0; j < B; j++) for (let i = 0; i < B; i++) {
        let m = 0;
        for (let q = 0; q < 8; q++) if (val[((k + ESQ[q][2]) * S + j + ESQ[q][1]) * S + i + ESQ[q][0]] < 0) m |= 1 << q;
        if (!m || m === 255) continue;
        const H = HOJAS[m], grupos = Array.from({ length: H.n }, () => []), ci = bi + i, cj = bj + j, ck = bk + k;
        for (let q = 0; q < 12; q++) {
          if (H.de[q] < 0) continue;
          const [a, b, e] = ARI[q], A = ESQ[a], C = ESQ[b];
          grupos[H.de[q]].push(cruce(ci + A[0], cj + A[1], ck + A[2], e, val[((k + A[2]) * S + j + A[1]) * S + i + A[0]], val[((k + C[2]) * S + j + C[1]) * S + i + C[0]]));
        }
        celdas.set(id(ci, cj, ck), [H, V.length / 3]);
        for (const G of grupos) V.push(...esquina(G, o[0] + ci * h, o[1] + cj * h, o[2] + ck * h, h));
      }
    }
    // cada arista cortada une los cuatro cubitos que la rodean
    const F = [], cual = (i, j, k, q) => { const c = celdas.get(id(i, j, k)); return c ? c[1] + c[0].de[q] : -1; };
    const VEC = [0, 1, 2].map((e) => { const u = (e + 1) % 3, v = (e + 2) % 3; return [[0, 0], [1, 0], [1, 1], [0, 1]].map(([a, b]) => { const d = [0, 0, 0]; d[u] = -a; d[v] = -b; const esq = (a << u) | (b << v); return [...d, ariDe(esq, esq | (1 << e))]; }); });
    const lejos = (a, b, c, d) => {   // cuánto se parecen los dos triángulos si se corta por a-c
      const n1 = normal(V, a, b, c), n2 = normal(V, a, c, d); return n1[0] * n2[0] + n1[1] * n2[1] + n1[2] * n2[2];
    };
    for (const c of cruces.values()) {
      const [i, j, k, e] = [c[7], c[8], c[9], c[10]], q = VEC[e].map(([x, y, z, a]) => cual(i + x, j + y, k + z, a));
      if (q.some((v) => v < 0)) continue;
      const adentro = c[3 + e] > 0;   // la normal mira para donde crece la distancia
      const [a, b, d, w] = adentro ? q : [q[3], q[2], q[1], q[0]];
      if (lejos(a, b, d, w) >= lejos(b, d, w, a) - 1e-6) F.push(a, b, d, a, d, w); else F.push(b, d, w, b, w, a);
    }
    return { v: Float64Array.from(V), t: Uint32Array.from(F) };
  }
  const normal = (V, a, b, c) => {
    const ax = V[a * 3], ay = V[a * 3 + 1], az = V[a * 3 + 2], ux = V[b * 3] - ax, uy = V[b * 3 + 1] - ay, uz = V[b * 3 + 2] - az, vx = V[c * 3] - ax, vy = V[c * 3 + 1] - ay, vz = V[c * 3 + 2] - az, x = uy * vz - uz * vy, y = uz * vx - ux * vz, z = ux * vy - uy * vx, l = hypot(x, y, z);
    return l > 1e-14 ? [x / l, y / l, z / l, l / 2] : [0, 0, 0, 0];
  };
  // El punto que mejor toca todos los planos del grupo: así los filos quedan filosos.
  function esquina(G, x0, y0, z0, h) {
    let mx = 0, my = 0, mz = 0;
    for (const c of G) { mx += c[0]; my += c[1]; mz += c[2]; }
    mx /= G.length; my /= G.length; mz /= G.length;
    let a = 0, b = 0, c = 0, d = 0, e = 0, f = 0, p = 0, q = 0, r = 0;
    for (const [x, y, z, nx, ny, nz] of G) { const t = nx * (x - mx) + ny * (y - my) + nz * (z - mz); a += nx * nx; b += nx * ny; c += nx * nz; d += ny * ny; e += ny * nz; f += nz * nz; p += nx * t; q += ny * t; r += nz * t; }
    const M = [[a, b, c], [b, d, e], [c, e, f]], U = [[1, 0, 0], [0, 1, 0], [0, 0, 1]];
    for (let n = 0; n < 12; n++) {   // Jacobi
      let i = 0, j = 1;
      if (abs(M[0][2]) > abs(M[i][j])) { i = 0; j = 2; }
      if (abs(M[1][2]) > abs(M[i][j])) { i = 1; j = 2; }
      if (abs(M[i][j]) < 1e-10) break;
      const t = (M[j][j] - M[i][i]) / (2 * M[i][j]), k = (t >= 0 ? 1 : -1) / (abs(t) + sqrt(t * t + 1)), C = 1 / sqrt(k * k + 1), S = k * C;
      for (let w = 0; w < 3; w++) { const u = M[w][i], v = M[w][j]; M[w][i] = C * u - S * v; M[w][j] = S * u + C * v; }
      for (let w = 0; w < 3; w++) { const u = M[i][w], v = M[j][w]; M[i][w] = C * u - S * v; M[j][w] = S * u + C * v; }
      for (let w = 0; w < 3; w++) { const u = U[w][i], v = U[w][j]; U[w][i] = C * u - S * v; U[w][j] = S * u + C * v; }
    }
    const mayor = max(M[0][0], M[1][1], M[2][2]);
    let sx = 0, sy = 0, sz = 0;
    for (let i = 0; i < 3; i++) if (M[i][i] > mayor * 0.05) { const k = (U[0][i] * p + U[1][i] * q + U[2][i] * r) / M[i][i]; sx += U[0][i] * k; sy += U[1][i] * k; sz += U[2][i] * k; }
    const x = mx + sx, y = my + sy, z = mz + sz, t = h * 0.02, dentro = (v, o) => v >= o - t && v <= o + h + t;
    return dentro(x, x0) && dentro(y, y0) && dentro(z, z0) ? [x, y, z] : [max(x0, min(x0 + h, x)), max(y0, min(y0 + h, y)), max(z0, min(z0 + h, z))];
  }

  // Saca los triángulos que sobran en las partes planas: la forma no cambia más que «tol» milímetros.
  function aliviar({ v, t }, tol = 0.008) {
    const nv = v.length / 3, T = Array.from(t), de = Array.from({ length: nv }, () => []), viva = new Uint8Array(T.length / 3).fill(1), error = new Float32Array(nv);
    for (let i = 0; i < T.length; i++) de[T[i]].push(floor(i / 3));
    const vecinos = (a) => { const s = new Set(); for (const f of de[a]) if (viva[f]) for (let k = 0; k < 3; k++) if (T[f * 3 + k] !== a) s.add(T[f * 3 + k]); return s; };
    let quedan = nv;
    for (let vuelta = 0; vuelta < 14; vuelta++) {
      let hechos = 0;
      const ancho = quedan < 4000 ? 400 : 14;   // al principio, sin vértices con demasiados vecinos: se pone lentísimo
      for (let a = 0; a < nv; a++) {
        const caras = de[a] = de[a].filter((f) => viva[f]);
        if (!caras.length) continue;
        const N = caras.map((f) => normal(v, T[f * 3], T[f * 3 + 1], T[f * 3 + 2])), va = vecinos(a);
        if (va.size !== caras.length) continue;
        let mejor = -1, costo = tol - error[a];
        for (const b of va) {
          if (de[b].length > ancho * 2 && (de[b] = de[b].filter((f) => viva[f])).length > ancho) continue;
          const dx = v[b * 3] - v[a * 3], dy = v[b * 3 + 1] - v[a * 3 + 1], dz = v[b * 3 + 2] - v[a * 3 + 2];
          let m = 0;
          for (const n of N) { m = max(m, abs(dx * n[0] + dy * n[1] + dz * n[2])); if (m >= costo) break; }
          if (m >= costo) continue;
          let bien = true, comunes = 0;
          for (const x of vecinos(b)) if (va.has(x)) comunes++;
          if (comunes !== 2) continue;
          for (let q = 0; q < caras.length && bien; q++) {
            const f = caras[q] * 3;
            if (T[f] === b || T[f + 1] === b || T[f + 2] === b) continue;
            const w = normal(v, T[f] === a ? b : T[f], T[f + 1] === a ? b : T[f + 1], T[f + 2] === a ? b : T[f + 2]), n = N[q];
            if (w[3] < 1e-7 || (n[3] > 1e-7 && w[0] * n[0] + w[1] * n[1] + w[2] * n[2] < 0.99)) bien = false;
          }
          if (bien) { mejor = b; costo = max(m, 1e-9); }
        }
        if (mejor < 0) continue;
        error[mejor] = max(error[mejor], error[a] + costo);
        for (const f of caras) { const k = f * 3; if (T[k] === mejor || T[k + 1] === mejor || T[k + 2] === mejor) { viva[f] = 0; continue; } for (let q = 0; q < 3; q++) if (T[k + q] === a) T[k + q] = mejor; de[mejor].push(f); }
        de[a] = []; hechos++;
      }
      quedan -= hechos;
      if (hechos < quedan * 0.02 && ancho > 14) break;
      if (hechos < quedan * 0.02) { if (quedan < 60000) quedan = min(quedan, 3999); else break; }
    }
    const nuevo = new Int32Array(nv).fill(-1), V = [], F = [];
    for (let f = 0; f < viva.length; f++) if (viva[f]) for (let k = 0; k < 3; k++) { const a = T[f * 3 + k]; if (nuevo[a] < 0) { nuevo[a] = V.length / 3; V.push(v[a * 3], v[a * 3 + 1], v[a * 3 + 2]); } F.push(nuevo[a]); }
    return { v: Float64Array.from(V), t: Uint32Array.from(F) };
  }

  // ---------------------------------------------------------------- revisar
  function revisar({ v, t }, f) {
    let vol = 0, area = 0, apoyo = 0, colgando = 0, cx = 0, cy = 0, cz = 0;
    const c = [INF, INF, INF, -INF, -INF, -INF], lados = new Map(), nv = v.length / 3, p = new Int32Array(nv).map((_, i) => i), raiz = (i) => { while (p[i] !== i) i = p[i] = p[p[i]]; return i; };
    for (let i = 0; i < v.length; i++) { const e = i % 3; c[e] = min(c[e], v[i]); c[e + 3] = max(c[e + 3], v[i]); }
    const pie = [];
    for (let i = 0; i < t.length; i += 3) {
      const [a, b, d] = [t[i], t[i + 1], t[i + 2]], [x1, y1, z1, x2, y2, z2, x3, y3, z3] = [v[a * 3], v[a * 3 + 1], v[a * 3 + 2], v[b * 3], v[b * 3 + 1], v[b * 3 + 2], v[d * 3], v[d * 3 + 1], v[d * 3 + 2]], w = (x1 * (y2 * z3 - y3 * z2) - x2 * (y1 * z3 - y3 * z1) + x3 * (y1 * z2 - y2 * z1)) / 6, n = normal(v, a, b, d);
      vol += w; area += n[3]; cx += (w * (x1 + x2 + x3)) / 4; cy += (w * (y1 + y2 + y3)) / 4; cz += (w * (z1 + z2 + z3)) / 4;
      const z = min(z1, z2, z3), zt = max(z1, z2, z3);
      if (n[2] < -0.98 && zt < c[2] + 0.06) { apoyo += n[3]; pie.push([x1, y1], [x2, y2], [x3, y3]); } else if (n[2] < -0.72 && z > c[2] + 0.3) colgando += n[3];
      for (const [x, y] of [[a, b], [b, d], [d, a]]) { const k = x < y ? x * nv + y : y * nv + x; lados.set(k, (lados.get(k) || 0) + 1); }
      p[raiz(a)] = raiz(b); p[raiz(b)] = raiz(d);
    }
    let abiertos = 0;
    for (const n of lados.values()) if (n !== 2) abiertos++;
    // pedazos: solo cuentan los cascarones de afuera (un hueco cerrado adentro también es un cascarón, pero con volumen negativo)
    const cascaras = new Map();
    for (let i = 0; i < t.length; i += 3) { const r = raiz(t[i]), [a, b, d] = [t[i] * 3, t[i + 1] * 3, t[i + 2] * 3]; const s = cascaras.get(r) || [0, INF]; s[0] += (v[a] * (v[b + 1] * v[d + 2] - v[d + 1] * v[b + 2]) - v[b] * (v[a + 1] * v[d + 2] - v[d + 1] * v[a + 2]) + v[d] * (v[a + 1] * v[b + 2] - v[b + 1] * v[a + 2])) / 6; s[1] = min(s[1], v[a + 2], v[b + 2], v[d + 2]); cascaras.set(r, s); }
    const sueltos = [...cascaras.values()].filter((s) => s[0] > 0.01), flotan = sueltos.filter((s) => s[1] > c[2] + 0.3).length;
    // pared más fina: desde la superficie para adentro, hasta salir del otro lado
    let fina = INF;
    if (f) {
      const muestras = [], cada = max(3, floor(t.length / 3 / 900) * 3);
      for (let i = 0; i < t.length; i += cada) {
        const n = normal(v, t[i], t[i + 1], t[i + 2]);
        if (n[3] < 1e-4) continue;
        const q = [0, 1, 2].map((e) => (v[t[i] * 3 + e] + v[t[i + 1] * 3 + e] + v[t[i + 2] * 3 + e]) / 3);
        let s = 0.08;
        for (; s < 6; s += 0.08) if (f(q[0] - n[0] * s, q[1] - n[1] * s, q[2] - n[2] * s) > 0) break;
        if (s >= 6 || s <= 0.1) continue;
        // una pared tiene del otro lado una cara enfrentada; en un filo, la de al lado viene cruzada y no cuenta
        const [x, y, z] = [0, 1, 2].map((e) => q[e] - n[e] * s), o = [f(x + 0.02, y, z) - f(x - 0.02, y, z), f(x, y + 0.02, z) - f(x, y - 0.02, z), f(x, y, z + 0.02) - f(x, y, z - 0.02)], l = hypot(...o) || 1;
        if ((o[0] * n[0] + o[1] * n[1] + o[2] * n[2]) / l < -0.8) muestras.push(s);
      }
      muestras.sort((a, b) => a - b);
      if (muestras.length > 5) fina = muestras[floor(muestras.length * 0.03)];   // no la punta de un filo: algo que se repite
    }
    cx /= vol; cy /= vol; cz /= vol;
    return { caja: c, tam: [c[3] - c[0], c[4] - c[1], c[5] - c[2]], volumen: vol, area, apoyo, colgando, abiertos, pedazos: sueltos.length, flotan, pared: fina, centro: [cx, cy, cz], firme: parada(pie, cx, cy, cz - c[2]) };
  }
  // ¿El peso cae bien adentro del apoyo?
  function parada(pts, x, y, alto) {
    if (pts.length < 3) return false;
    pts = pts.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
    const cruz = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]), medio = (l) => { const h = []; for (const p of l) { while (h.length > 1 && cruz(h.at(-2), h.at(-1), p) <= 0) h.pop(); h.push(p); } h.pop(); return h; };
    const H = [...medio(pts), ...medio([...pts].reverse())];
    return H.length > 2 && H.every((a, i) => { const b = H[(i + 1) % H.length]; return cruz(a, b, [x, y]) / (hypot(b[0] - a[0], b[1] - a[1]) || 1) > alto * 0.05; });
  }

  // ---------------------------------------------------------------- todo junto
  // fino: true para imprimir, false para mirar y "boceto" mientras se arrastra una medida (unas tres veces más rápido)
  function hacer(doc, fino = false) {
    const boceto = fino === "boceto"; if (boceto) fino = false;
    const m = valores(doc), cuerpos = [], C = (doc.cuerpos || []).map((c) => ({ c, ...armarCuerpo(c, m) }));
    if (!C.length) throw new Error("La pieza está vacía.");
    for (const { c, f, caja } of C) {
      const lado = max(caja[3] - caja[0], caja[4] - caja[1], caja[5] - caja[2]);
      if (lado > 1200) throw new Error("Es demasiado grande: hasta 1,2 metros por lado.");
      const corto = max(0.2, min(caja[3] - caja[0], caja[4] - caja[1], caja[5] - caja[2]));
      let h = max(lado / (fino ? 260 : boceto ? 72 : 130), fino ? 0.18 : 0.3);
      h = min(h, max(corto / (fino ? 5 : boceto ? 2 : 3), lado / (boceto ? 110 : 340)));
      const cruda = mallar(f, caja, h), malla = aliviar(cruda, fino ? 0.006 : 0.015);
      if (!malla.t.length) throw new Error(`«${c.nombre || "La pieza"}» quedó vacía: se le restó todo.`);
      cuerpos.push({ id: c.id, nombre: c.nombre, color: c.color || doc.color, malla, info: revisar(malla, f), grano: h });
    }
    return cuerpos;
  }

  // ---------------------------------------------------------------- archivos
  function stl(cuerpos) {
    const n = cuerpos.reduce((s, c) => s + c.malla.t.length / 3, 0), b = new ArrayBuffer(84 + n * 50), d = new DataView(b);
    new Uint8Array(b).set(new TextEncoder().encode("Pieza hecha con Timai Desktop"));
    d.setUint32(80, n, true);
    let o = 84;
    for (const { malla: { v, t } } of cuerpos) for (let i = 0; i < t.length; i += 3, o += 50) {
      const q = normal(v, t[i], t[i + 1], t[i + 2]);
      for (let k = 0; k < 3; k++) { d.setFloat32(o + k * 4, q[k], true); for (let e = 0; e < 3; e++) d.setFloat32(o + 12 + k * 12 + e * 4, v[t[i + k] * 3 + e], true); }
    }
    return new Uint8Array(b);
  }
  const limpio = (t) => String(t || "").replace(/[\u0000-\u001f\ufffe\uffff]/g, " ").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  async function tresmf(cuerpos, nombre) {
    const z = min(...cuerpos.map((c) => c.info.caja[2])), partes = [];   // apoyada en la cama
    const colores = [...new Set(cuerpos.map((c) => c.color || "#0f766e"))];
    partes.push(`<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="es" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02"><metadata name="Title">${limpio(nombre)}</metadata><metadata name="Application">Timai Desktop</metadata><resources><basematerials id="1">${colores.map((c, i) => `<base name="Color ${i + 1}" displaycolor="${/^#[0-9a-f]{6}$/i.test(c) ? c.toUpperCase() : "#0F766E"}"/>`).join("")}</basematerials>`);
    cuerpos.forEach((c, i) => {
      const { v, t } = c.malla, l = [`<object id="${i + 2}" type="model" name="${limpio(c.nombre || nombre)}" pid="1" pindex="${colores.indexOf(c.color || "#0f766e")}"><mesh><vertices>`];
      for (let k = 0; k < v.length; k += 3) l.push(`<vertex x="${+v[k].toFixed(4)}" y="${+v[k + 1].toFixed(4)}" z="${+(v[k + 2] - z).toFixed(4)}"/>`);
      l.push("</vertices><triangles>");
      for (let k = 0; k < t.length; k += 3) l.push(`<triangle v1="${t[k]}" v2="${t[k + 1]}" v3="${t[k + 2]}"/>`);
      l.push("</triangles></mesh></object>");
      partes.push(l.join(""));
    });
    partes.push(`</resources><build>${cuerpos.map((_, i) => `<item objectid="${i + 2}"/>`).join("")}</build></model>`);
    return zip({
      "[Content_Types].xml": '<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>',
      "_rels/.rels": '<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>',
      "3D/3dmodel.model": partes.join(""),
    });
  }
  const CRC = Array.from({ length: 256 }, (_, n) => { for (let k = 0; k < 8; k++) n = n & 1 ? 0xedb88320 ^ (n >>> 1) : n >>> 1; return n >>> 0; });
  async function zip(archivos) {
    const cod = new TextEncoder(), P = [], I = [];
    let o = 0;
    const num = (...l) => { const d = new DataView(new ArrayBuffer(l.reduce((s, x) => s + x[1], 0))); let i = 0; for (const [x, t] of l) { t === 2 ? d.setUint16(i, x, true) : d.setUint32(i, x, true); i += t; } return new Uint8Array(d.buffer); };
    for (const [ruta, texto] of Object.entries(archivos)) {
      const n = cod.encode(ruta), crudo = cod.encode(texto), chico = new Uint8Array(await new Response(new Blob([crudo]).stream().pipeThrough(new CompressionStream("deflate-raw"))).arrayBuffer());
      let c = ~0;
      for (let i = 0; i < crudo.length; i++) c = CRC[(c ^ crudo[i]) & 255] ^ (c >>> 8);
      const comun = [[20, 2], [0x0800, 2], [8, 2], [0, 2], [0x5a21, 2], [~c >>> 0, 4], [chico.length, 4], [crudo.length, 4], [n.length, 2], [0, 2]], cab = num([0x04034b50, 4], ...comun);
      I.push(num([0x02014b50, 4], [20, 2], ...comun, [0, 2], [0, 2], [0, 2], [0, 4], [o, 4]), n);
      P.push(cab, n, chico); o += cab.length + n.length + chico.length;
    }
    const largo = I.reduce((s, x) => s + x.length, 0), k = I.length / 2, todo = [...P, ...I, num([0x06054b50, 4], [0, 2], [0, 2], [k, 2], [k, 2], [largo, 4], [o, 4], [0, 2])], r = new Uint8Array(todo.reduce((s, x) => s + x.length, 0));
    let i = 0;
    for (const x of todo) { r.set(x, i); i += x.length; }
    return r;
  }
  return { cuenta, valores, armarCuerpo, mallar, aliviar, revisar, hacer, stl, tresmf, normal, FORMAS };
})();

// En el hilo aparte: llega { n, doc, fino, como } y vuelve la malla o el archivo.
if (typeof WorkerGlobalScope !== "undefined" && self instanceof WorkerGlobalScope) {
  self.onmessage = async ({ data: { n, doc, fino, como, nombre } }) => {
    try {
      const cuerpos = Pieza3D.hacer(doc, fino);
      const archivo = como === "stl" ? Pieza3D.stl(cuerpos) : como === "3mf" ? await Pieza3D.tresmf(cuerpos, nombre) : null;
      self.postMessage({ n, cuerpos: archivo ? cuerpos.map((c) => ({ ...c, malla: null })) : cuerpos, archivo });
    } catch (e) { self.postMessage({ n, error: e.message }); }
  };
}
if (typeof module !== "undefined") module.exports = Pieza3D;
