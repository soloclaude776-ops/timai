"use strict";
// La misma imagen para redes, pero en movimiento: cada parte entra a su tiempo y al final cierra con el nombre del negocio.
// El MP4 se arma acá, en la PC: no gasta IA ni manda nada a ningún lado.

const CUADROS_VIDEO = 30, CIERRE_VIDEO = 2.4;
const suaveVideo = (k) => 1 - (1 - k) ** 3, rebotaVideo = (k) => 1 + 2.4 * (k - 1) ** 3 + 1.4 * (k - 1) ** 2;
const hastaVideo = (v) => Math.min(1, Math.max(0, v));

/** Cuánto dura la parte principal y, si hay nombre, el cierre. En segundos. */
function duracionVideo(p) {
  const uno = p.tipo === "lista" ? 2.6 + 0.24 * Math.min(p.lista.length, 12) + 1 : p.tipo === "frase" ? 3.8 : 4.6;
  return { uno, todo: uno + (p.negocio?.nombre ? CIERRE_VIDEO : 0) };
}

/** Dibuja cómo se ve el video en el segundo `t`. */
function dibujarMomento(lienzo, p, t) {
  const x = lienzo.getContext("2d"), { uno } = duracionVideo(p), filas = Math.min(p.lista?.length || 0, 12);
  const empieza = (n, i) => ({ foto: 0, forma: 0, titulo: i * 0.13, bajada: 0.95 + i * 0.1, precio: 1.25, fila: 0.6 + i * 0.24, adorno: 0.2 + (i % 9) * 0.13 }[n] ?? (filas ? 0.8 + filas * 0.24 : 1.6));
  const capa = (n, i, cx, cy, dibujar) => {
    const s = t - empieza(n, i), k = hastaVideo(s / (n === "precio" ? 0.5 : 0.6));
    if (n === "titulo") { const e = 0.88 + 0.12 * suaveVideo(k); x.save(); x.translate(cx, cy); x.scale(e, e); x.translate(-cx, -cy); dibujar(); x.restore(); return; }   // el primer cuadro es la portada: ya se lee
    if (k <= 0) return;
    x.save(); x.globalAlpha = n === "foto" ? 1 : Math.min(1, k * 1.8);
    if (n === "precio") { const e = rebotaVideo(k) * (1 + 0.025 * Math.sin(Math.max(0, s - 0.5) * 4.2)); x.translate(cx, cy); x.scale(e, e); x.translate(-cx, -cy); }
    else if (n === "adorno") { const e = rebotaVideo(k) * (1 + 0.05 * Math.sin(Math.max(0, s - 0.6) * 3 + i)); x.translate(cx, cy); x.scale(e, e); x.translate(-cx, -cy); }
    else if (n === "forma") x.translate(0, (suaveVideo(k) - 1) * 200);
    else if (n === "fila") x.translate((suaveVideo(k) - 1) * 160, 0);
    else if (n !== "foto") x.translate(0, (1 - suaveVideo(k)) * 70);
    dibujar(); x.restore();
  };
  dibujarPlaca(lienzo, { ...p, capa, zoom: 1.16 - 0.16 * suaveVideo(hastaVideo(t / uno)) });
  if (t <= uno || !p.negocio?.nombre) return;
  // El cierre: el color del detalle tapa todo desde abajo y queda el nombre, con cómo pedir.
  const [w, h] = TAMANOS_PLACA[p.medida], [, , , detalle, sobre] = COLORES_PLACA[p.color], s = t - uno, A = w - 200;
  x.fillStyle = detalle; x.beginPath(); x.arc(w / 2, h * 0.8, Math.hypot(w, h) * suaveVideo(hastaVideo(s / 0.6)), 0, Math.PI * 2); x.fill();
  const n = encajarTexto(x, juntarChicas(p.negocio.nombre), A, h * 0.32, 150, 44, 800, 1.08), b = p.negocio.whatsapp ? encajarTexto(x, `Pedinos por WhatsApp\n${p.negocio.whatsapp}`, A, 220, 60, 30, 550, 1.35) : null;
  let y = (h - n.alto - (b ? b.alto + 50 : 0)) / 2;
  for (const [e, desde] of [[n, 0.35], [b, 0.6]]) {
    const k = hastaVideo((s - desde) / 0.5);
    if (e && k > 0) { x.save(); x.globalAlpha = k; escribirPlaca(x, e, w / 2, y + (1 - suaveVideo(k)) * 50, sobre, "center"); x.restore(); }
    y += n.alto + 50;
  }
}

// ---- el archivo MP4: las cajas justas para un video H.264 sin sonido
const bytesMp4 = (...partes) => {
  const l = partes.map((v) => (typeof v === "string" ? new TextEncoder().encode(v) : v instanceof Uint8Array ? v : Array.isArray(v) ? Uint8Array.from(v) : v)), r = new Uint8Array(l.reduce((a, v) => a + v.length, 0));
  let i = 0; for (const v of l) { r.set(v, i); i += v.length; }
  return r;
};
const n32Mp4 = (...l) => { const r = new DataView(new ArrayBuffer(l.length * 4)); l.forEach((v, i) => r.setUint32(i * 4, v >>> 0)); return new Uint8Array(r.buffer); };
const n16Mp4 = (...l) => Uint8Array.from(l.flatMap((v) => [(v >> 8) & 255, v & 255]));
const cajaMp4 = (tipo, ...dentro) => { const c = bytesMp4(...dentro); return bytesMp4(n32Mp4(c.length + 8), tipo, c); };

/** trozos: [{datos, clave, ts}] en el orden en que salieron; avcC: la descripción que da el codificador. */
function armarMp4(trozos, ancho, alto, avcC, color) {
  const paso = 1000, escala = CUADROS_VIDEO * paso, total = trozos.length * paso, plano = n32Mp4(0x10000, 0, 0, 0, 0x10000, 0, 0, 0, 0x40000000);
  const corrido = trozos.map((c, i) => Math.round(c.ts * escala / 1e6) - i * paso), claves = trozos.flatMap((c, i) => (c.clave ? [i + 1] : []));
  const nclx = { bt709: 1, smpte170m: 6, bt470bg: 5, "iec61966-2-1": 13, rgb: 0 }, col = color?.matrix ? cajaMp4("colr", "nclx", n16Mp4(nclx[color.primaries] ?? 1, nclx[color.transfer] ?? 1, nclx[color.matrix] ?? 1), [color.fullRange ? 128 : 0]) : [];
  const avc1 = cajaMp4("avc1", n32Mp4(0), n16Mp4(0, 1), n32Mp4(0, 0, 0, 0), n16Mp4(ancho, alto), n32Mp4(0x480000, 0x480000, 0), n16Mp4(1), new Uint8Array(32), n16Mp4(24, 0xffff), cajaMp4("avcC", avcC), col);
  const armar = (donde) => {
    const stbl = cajaMp4("stbl", cajaMp4("stsd", n32Mp4(0, 1), avc1), cajaMp4("stts", n32Mp4(0, 1, trozos.length, paso)), corrido.some(Boolean) ? cajaMp4("ctts", n32Mp4(0x1000000, corrido.length, ...corrido.flatMap((v) => [1, v]))) : [],
      cajaMp4("stss", n32Mp4(0, claves.length, ...claves)), cajaMp4("stsc", n32Mp4(0, 1, 1, trozos.length, 1)), cajaMp4("stsz", n32Mp4(0, 0, trozos.length, ...trozos.map((c) => c.datos.length))), cajaMp4("stco", n32Mp4(0, 1, donde)));
    const minf = cajaMp4("minf", cajaMp4("vmhd", n32Mp4(1, 0, 0)), cajaMp4("dinf", cajaMp4("dref", n32Mp4(0, 1), cajaMp4("url ", n32Mp4(1)))), stbl);
    const mdia = cajaMp4("mdia", cajaMp4("mdhd", n32Mp4(0, 0, 0, escala, total), n16Mp4(0x55c4, 0)), cajaMp4("hdlr", n32Mp4(0, 0), "vide", n32Mp4(0, 0, 0), "Timai\0"), minf);
    const trak = cajaMp4("trak", cajaMp4("tkhd", n32Mp4(3, 0, 0, 1, 0, total, 0, 0), n16Mp4(0, 0, 0, 0), plano, n32Mp4(ancho * 65536, alto * 65536)), mdia);
    return cajaMp4("moov", cajaMp4("mvhd", n32Mp4(0, 0, 0, escala, total, 0x10000), n16Mp4(0x100, 0), n32Mp4(0, 0), plano, new Uint8Array(24), n32Mp4(2)), trak);
  };
  const ftyp = cajaMp4("ftyp", "isom", n32Mp4(512), "isomiso2avc1mp41"), donde = ftyp.length + armar(0).length + 8;
  return new Blob([ftyp, armar(donde), n32Mp4(8 + trozos.reduce((a, c) => a + c.datos.length, 0)), "mdat", ...trozos.map((c) => c.datos)], { type: "video/mp4" });
}

/** Graba el video entero, cuadro por cuadro. `avance` recibe de 0 a 1 y puede devolver false para cortar. */
async function grabarVideo(p, avance = () => true) {
  const [ancho, alto] = TAMANOS_PLACA[p.medida], base = { width: ancho, height: alto, bitrate: 7e6, framerate: CUADROS_VIDEO, avc: { format: "avc" } }, NO = "Esta PC no puede armar videos. La imagen quieta sí la podés bajar.";
  if (!window.VideoEncoder) throw new Error(NO);
  let config = null;
  for (const codec of ["avc1.640028", "avc1.4d0028", "avc1.42e028"]) for (const hardwareAcceleration of ["prefer-software", "no-preference"]) if (!config && (await VideoEncoder.isConfigSupported({ ...base, codec, hardwareAcceleration }).catch(() => null))?.supported) config = { ...base, codec, hardwareAcceleration };
  if (!config) throw new Error(NO);
  const trozos = [], lienzo = document.createElement("canvas"), cuadros = Math.round(duracionVideo(p).todo * CUADROS_VIDEO); let info = null, falla = null;
  const c = new VideoEncoder({ output: (d, m) => { if (m?.decoderConfig?.description) info = m.decoderConfig; const datos = new Uint8Array(d.byteLength); d.copyTo(datos); trozos.push({ datos, clave: d.type === "key", ts: d.timestamp }); }, error: (e) => { falla = e; } });
  c.configure(config);
  try {
    for (let i = 0; i < cuadros && !falla; i++) {
      dibujarMomento(lienzo, p, i / CUADROS_VIDEO);
      const f = new VideoFrame(lienzo, { timestamp: Math.round(i * 1e6 / CUADROS_VIDEO), duration: Math.round(1e6 / CUADROS_VIDEO) });
      c.encode(f, { keyFrame: i % 60 === 0 }); f.close();
      if (avance((i + 1) / cuadros) === false) return null;
      do await new Promise((ok) => setTimeout(ok)); while (c.encodeQueueSize > 6 && !falla);
    }
    if (!falla) await c.flush();
  } catch (e) { falla ||= e; } finally { if (c.state !== "closed") c.close(); }
  if (falla || !info || trozos.length !== cuadros) throw new Error("No pude armar el video. Probá de nuevo.");
  return armarMp4(trozos, ancho, alto, new Uint8Array(info.description.buffer || info.description, info.description.byteOffset || 0, info.description.byteLength), info.colorSpace);
}

// ---- «haceme un video de la torta»
const pideVideo = (t) => t.length < 90 && /^(?:por favor,? )?(?:(?:hac[eé](?:me|r)?|hagamos|arm[aá](?:me|r)?|cre[aá](?:me|r)?|quiero(?: hacer)?|necesito)\s+)?(?:un |el |mi )?(?:v[ií]deo|reel|videito)(?![\p{L}\d])(?!.*\d)/iu.test(t) && !/\b(?:vend[ií]|cobr[eé]|pag[oó]|pagu[eé]|gast[eé]|compr[eé]|debe|juego|llamada)\b/i.test(t);
/** Lo que hay que pasarle a placaRedes: el producto que nombró va primero; si pidió los precios, la lista. */
function deQueVideo(texto, d) {
  const liso = (s) => s.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, ""), palabras = (s) => liso(s).split(/[^a-z0-9ñ]+/).filter((v) => v.length > 2).map((v) => v.replace(/e?s$/, ""));
  const dice = new Set(palabras(texto)), puntos = (x) => palabras(x.nombre).filter((v) => dice.has(v)).length, mejor = [...d.productos].sort((a, b) => puntos(b) - puntos(a))[0];
  if (/\bprecios\b|\blista\b/i.test(texto)) return [d, null, "lista", true];
  return [mejor && puntos(mejor) ? { ...d, productos: [mejor, ...d.productos.filter((x) => x !== mejor)] } : d, null, "", true];
}
