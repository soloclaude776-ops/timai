"use strict";
// Códigos QR hechos acá, sin internet: el enlace no pasa por ningún servicio. Modo byte, corrección M, versiones 1 a 10.
// [bytes de corrección por bloque, [bloques, datos de cada uno]…]
const BLOQUES_QR = [null, [10, [1, 16]], [16, [1, 28]], [26, [1, 44]], [18, [2, 32]], [24, [2, 43]], [16, [4, 27]], [18, [4, 31]], [22, [2, 38], [2, 39]], [22, [3, 36], [2, 37]], [26, [4, 43], [1, 44]]];
const CENTROS_QR = [null, [], [6, 18], [6, 22], [6, 26], [6, 30], [6, 34], [6, 22, 38], [6, 24, 42], [6, 26, 46], [6, 28, 50]];
const MASCARAS_QR = [(f, c) => (f + c) % 2, (f) => f % 2, (f, c) => c % 3, (f, c) => (f + c) % 3, (f, c) => ((f >> 1) + Math.floor(c / 3)) % 2, (f, c) => ((f * c) % 2) + ((f * c) % 3), (f, c) => (((f * c) % 2) + ((f * c) % 3)) % 2, (f, c) => (((f + c) % 2) + ((f * c) % 3)) % 2];

const porGF = (a, b) => { let r = 0; for (; b; b >>= 1, a = (a << 1) ^ (a & 128 ? 0x11d : 0)) if (b & 1) r ^= a; return r; };
function correccionQR(datos, n) {
  let g = [1];   // el polinomio generador: (x-1)(x-2)(x-4)…
  for (let i = 0, r = 1; i < n; i++, r = porGF(r, 2)) { const s = [...g, 0]; g.forEach((v, j) => { s[j + 1] ^= porGF(v, r); }); g = s; }
  const resto = [...datos, ...Array(n).fill(0)];
  for (let i = 0; i < datos.length; i++) { const k = resto[i]; if (k) g.forEach((v, j) => { resto[i + j] ^= porGF(v, k); }); }
  return resto.slice(datos.length);
}

/** La matriz del código (true = negro), o null si el texto es demasiado largo. */
function codigoQR(texto, mascara = -1) {
  const bytes = [...new TextEncoder().encode(texto)], caben = (v) => BLOQUES_QR[v].slice(1).reduce((s, [n, k]) => s + n * k, 0);
  const v = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10].find((x) => caben(x) * 8 >= 4 + (x < 10 ? 8 : 16) + bytes.length * 8);
  if (!v) return null;
  let bits = "0100" + bytes.length.toString(2).padStart(v < 10 ? 8 : 16, "0") + bytes.map((b) => b.toString(2).padStart(8, "0")).join("");
  const total = caben(v) * 8; bits += "0".repeat(Math.min(4, total - bits.length)); bits += "0".repeat((8 - (bits.length % 8)) % 8);
  for (let i = 0; bits.length < total; i++) bits += i % 2 ? "00010001" : "11101100";
  const cw = bits.match(/.{8}/g).map((b) => parseInt(b, 2)), [nc, ...grupos] = BLOQUES_QR[v], bloques = [];
  for (const [n, k] of grupos) for (let i = 0; i < n; i++) bloques.push(cw.splice(0, k));
  const ec = bloques.map((b) => correccionQR(b, nc)), final = [];
  for (let i = 0; i < Math.max(...bloques.map((b) => b.length)); i++) for (const b of bloques) if (i < b.length) final.push(b[i]);
  for (let i = 0; i < nc; i++) for (const b of ec) final.push(b[i]);

  const N = 17 + 4 * v, m = Array.from({ length: N }, () => Array(N).fill(null)), poner = (f, c, x) => { if (f >= 0 && c >= 0 && f < N && c < N) m[f][c] = !!x; };
  for (const [f0, c0] of [[0, 0], [0, N - 7], [N - 7, 0]]) for (let f = -1; f < 8; f++) for (let c = -1; c < 8; c++) { const d = Math.max(Math.abs(f - 3), Math.abs(c - 3)); poner(f0 + f, c0 + c, d < 4 && d !== 2); }
  for (const f0 of CENTROS_QR[v]) for (const c0 of CENTROS_QR[v]) if (m[f0][c0] === null) for (let f = -2; f < 3; f++) for (let c = -2; c < 3; c++) poner(f0 + f, c0 + c, Math.max(Math.abs(f), Math.abs(c)) !== 1);
  for (let i = 8; i < N - 8; i++) { if (m[6][i] === null) m[6][i] = i % 2 === 0; if (m[i][6] === null) m[i][6] = i % 2 === 0; }
  const formato = (k) => {
    let r = k; for (let i = 0; i < 10; i++) r = (r << 1) ^ ((r >> 9) * 0x537);   // corrección M = 00
    const b = ((k << 10) | r) ^ 0x5412, bit = (i) => (b >> i) & 1;
    for (let i = 0; i < 6; i++) poner(i, 8, bit(i)); poner(7, 8, bit(6)); poner(8, 8, bit(7)); poner(8, 7, bit(8)); for (let i = 9; i < 15; i++) poner(8, 14 - i, bit(i));
    for (let i = 0; i < 8; i++) poner(8, N - 1 - i, bit(i)); for (let i = 8; i < 15; i++) poner(N - 15 + i, 8, bit(i)); poner(N - 8, 8, 1);
  };
  formato(0);
  if (v > 6) { let r = v; for (let i = 0; i < 12; i++) r = (r << 1) ^ ((r >> 11) * 0x1f25); const b = (v << 12) | r; for (let i = 0; i < 18; i++) { const x = (b >> i) & 1, f = Math.floor(i / 3), c = N - 11 + (i % 3); poner(f, c, x); poner(c, f, x); } }
  const libres = []; let sube = true;
  for (let c = N - 1; c > 0; c -= 2) { if (c === 6) c--; for (let i = 0; i < N; i++) { const f = sube ? N - 1 - i : i; for (const cc of [c, c - 1]) if (m[f][cc] === null) libres.push([f, cc]); } sube = !sube; }
  const armar = (k) => { libres.forEach(([f, c], i) => { m[f][c] = !!((((final[i >> 3] || 0) >> (7 - (i & 7))) & 1) ^ (MASCARAS_QR[k](f, c) === 0 ? 1 : 0)); }); formato(k); return m.map((f) => [...f]); };
  if (mascara >= 0) return armar(mascara);
  return MASCARAS_QR.map((_, k) => armar(k)).map((x) => [feoQR(x), x]).sort((a, b) => a[0] - b[0])[0][1];
}
/** Cuánto le cuesta leerlo a una cámara: rachas, manchas, dibujos que parecen esquinas y mucho negro o blanco. */
function feoQR(m) {
  const N = m.length; let p = 0, negros = 0;
  for (const g of [m, m[0].map((_, c) => m.map((f) => f[c]))]) for (const f of g) {
    const s = f.map((x) => (x ? 1 : 0)).join("");
    for (const r of s.match(/0{5,}|1{5,}/g) || []) p += r.length - 2;
    for (const d of ["10111010000", "00001011101"]) for (let i = s.indexOf(d); i >= 0; i = s.indexOf(d, i + 1)) p += 40;
  }
  for (let f = 0; f < N; f++) for (let c = 0; c < N; c++) { negros += m[f][c]; if (f && c && m[f][c] === m[f - 1][c] && m[f][c] === m[f][c - 1] && m[f][c] === m[f - 1][c - 1]) p += 3; }
  return p + Math.floor(Math.abs((negros * 20) / (N * N) - 10)) * 10;
}
/** Lo dibuja con su margen blanco, en un cuadrado de `lado`. Cada cuadradito mide un número entero: así no queda borroso. */
function dibujarQR(x, m, izq, arriba, lado) {
  izq = Math.round(izq); arriba = Math.round(arriba);   // con medio punto quedaban rayitas entre los cuadrados
  const u = Math.floor(lado / (m.length + 8)), corre = Math.floor((lado - u * m.length) / 2);
  x.fillStyle = "#fff"; x.fillRect(izq, arriba, lado, lado); x.fillStyle = "#000";
  m.forEach((f, i) => f.forEach((n, j) => { if (n) x.fillRect(izq + corre + j * u, arriba + corre + i * u, u, u); }));
}
