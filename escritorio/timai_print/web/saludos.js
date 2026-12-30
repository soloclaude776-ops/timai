"use strict";
// Saludos para las fechas: «haceme una imagen de feliz año nuevo» arma la imagen con el nombre del negocio y un dibujo de la fecha. Sin IA.

// [clave, cómo se elige, qué fecha de la lista es, título, abajo, color, dibujo, cómo lo dicen]. {a}: el año que empieza.
const SALUDOS = [
  ["ano", "Año Nuevo", "Año Nuevo", "¡Feliz {a}!", "Gracias por acompañarnos. Este año seguimos juntos.", 2, "fuegos", "(?:feliz )?(?:ano nuevo|fin de ano|ano|20\\d\\d)|(?:las )?fiestas|felices fiestas"],
  ["reyes", "Reyes", "Reyes", "¡Felices Reyes!", "Que esta noche no falte el pasto para los camellos.", 0, "estrellas", "(?:(?:feliz |felices )?(?:dia de )?(?:los )?reyes(?: magos)?)"],
  ["amor", "Día de los Enamorados", "Día de los Enamorados", "Feliz Día de los Enamorados", "Para los que se quieren, de la forma que sea.", 3, "corazones", "(?:feliz )?(?:dia de )?(?:los )?(?:enamorados|san valentin)"],
  ["carnaval", "Carnaval", "Carnaval", "¡Feliz Carnaval!", "Papelitos, tablado y mucha alegría.", 5, "papelitos", "(?:feliz )?carnaval"],
  ["pascua", "Pascua", "Pascua", "¡Felices Pascuas!", "Que la pases lindo, con los tuyos.", 1, "flores", "(?:feliz |felices )?pascuas?"],
  ["madre", "Día de la Madre", "Día de la Madre", "Feliz Día de la Madre", "Gracias a todas las que cuidan.", 3, "flores", "(?:feliz )?dia de (?:la |las )?(?:madres?|mamas?)"],
  ["padre", "Día del Padre", "Día del Padre", "Feliz Día del Padre", "Gracias a todos los que están siempre.", 4, "estrellas", "(?:feliz )?dia (?:del|de los) (?:padres?|papas?)"],
  ["abuelo", "Día del Abuelo", "Día del Abuelo", "Feliz Día del Abuelo", "A los que siempre tienen una historia más para contar.", 1, "corazones", "(?:feliz )?dia (?:del?|de los|de la|de las) (?:abuel[oa]s?)"],
  ["nino", "Día del Niño", "Día del Niño", "¡Feliz Día del Niño!", "Hoy se juega. Mañana vemos.", 5, "papelitos", "(?:feliz )?dia (?:del|de los|de las) (?:nin[oa]s?|ninez)|dia de la ninez"],
  ["primavera", "Primavera", "Primavera", "¡Llegó la primavera!", "Más sol y más ganas de salir.", 1, "flores", "(?:feliz |la )?primavera"],
  ["halloween", "Halloween", "Halloween", "¡Feliz Halloween!", "Acá los sustos no se cobran.", 2, "estrellas", "(?:feliz )?halloween"],
  ["navidad", "Navidad", "Navidad", "¡Feliz Navidad!", "Que no falte la mesa larga ni la gente querida.", 0, "nieve", "(?:feliz )?(?:navidad|nochebuena)"],
  ["cumple", "Un cumpleaños", "", "¡Feliz cumpleaños{q}!", "Que lo pases lindo hoy.", 5, "papelitos", "(?:feliz )?cumple(?:anos)?"],
  ["miano", "Cómo fue mi año", "", "¡Gracias por este {b}!", "", 2, "fuegos", "(?:(?:mi|nuestro|el) (?:ano|20\\d\\d)|como (?:me|nos) fue (?:este|el) ano|resumen (?:del|de mi) ano|cierre del ano)"],
  ["gracias", "Dar las gracias", "", "¡Gracias!", "Por elegirnos y por volver.", 3, "corazones", "gracias|agradecimiento"],
];

/** El año que se saluda: hasta enero es el que corre o acaba de empezar; después, el que viene. */
const anoSaludo = (hoy) => +hoy.slice(0, 4) + (+hoy.slice(5, 7) > 2 ? 1 : 0);
/** Lo del año que se puede contar: ventas, gente y lo que más salió. Sin plata y sin nombres. */
function bajadaAno(a) {
  const n = (x) => x.toLocaleString("es-UY"), l = [a?.ventas > 1 ? `${n(a.ventas)} ventas` : "", a?.clientes > 2 ? `${n(a.clientes)} clientes` : ""].filter(Boolean).join(" y ");
  return `${l ? `Fueron ${l}. ` : ""}${a?.producto ? `Lo que más salió: ${a.producto}. ` : ""}${l || a?.producto ? "¡Nos vemos el año que viene!" : "Gracias por acompañarnos. ¡Nos vemos el año que viene!"}`;
}
/** Lo que va en la imagen. `quien` es para el cumpleaños; `a`, los números del año. */
function saludoDe(clave, hoy, quien = "", a = null) {
  const [k, , , titulo, bajada, color, adorno] = SALUDOS.find((x) => x[0] === clave) || SALUDOS.at(-1);
  return { tipo: "frase", saludo: k, titulo: titulo.replace("{a}", anoSaludo(hoy)).replace("{b}", a?.ano || anoSaludo(hoy) - 1).replace("{q}", quien ? `, ${quien}` : ""), bajada: k === "miano" ? bajadaAno(a) : bajada, color, adorno };
}
/** La fecha más cerca de las que vienen; si ninguna está en la lista, las gracias. */
const saludoCerca = (d) => (d.fechas || []).map(([f]) => SALUDOS.find((x) => x[2] && f.startsWith(x[2]))?.[0]).find(Boolean) || "gracias";

/** «Haceme un saludo de navidad para instagram» → {clave, medida, movida, quien}, o null si no pide un saludo. */
function pideSaludo(texto) {
  const t = texto.trim().replace(/\s+/g, " ").replace(/[.!¡]+/g, ""), liso = t.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
  if (t.length > 110 || liso.length !== t.normalize("NFC").length) return null;
  const m = /^(?:por favor,? )?(?:(?:hace(?:me|r)?|hagamos|arma(?:me|r)?|crea(?:me|r)?|prepara(?:me|r)?|quiero(?: hacer| armar)?|necesito) )(?:un |una |el |la )?(imagen|post|posteo|publicacion|historia|placa|flyer|estado|saludo|video|videito|reel|tarjeta|tarjetita)(?: (.+))?$/.exec(liso);
  if (!m) return null;
  let r = ` ${m[2] || ""} `;
  const redes = / (?:para|en) (?:el |la |las |los |mi |mis )?(?:instagram|insta|ig|facebook|redes(?: sociales)?|whatsapp|estados?|historias?|clientes|negocio|local)(?= )/g;
  const historia = /^(?:historia|estado)$/.test(m[1]) || / (?:para|en) (?:el |la |las |los |mi |mis )?(?:historias?|estados?)(?= )/.test(r);
  r = r.replace(redes, "").replace(/ de (?:mi |el )?(?:negocio|local)(?= )/g, "").trim().replace(/^(?:(?:para|de|del|por|con|que diga|que diga:|saludando|saludo|deseando|un|una|el|la|las|los) )+/, "").trim();
  if (!r) return m[1] === "saludo" ? { clave: "", medida: "post", movida: false, quien: "" } : null;
  const base = { medida: historia ? "historia" : "post", movida: /^(?:video|videito|reel)$/.test(m[1]) };
  for (const x of SALUDOS) {
    const c = new RegExp(`^(?:${x[7]})${x[0] === "cumple" ? "(?:,? (?:a |de |para )?([a-zñ]{2,20}(?: [a-zñ]{2,20})?))?" : ""}$`).exec(r);
    if (!c) continue;
    if (x[0] !== "cumple" || !c[1]) return { ...base, clave: x[0], quien: "" };
    const i = liso.lastIndexOf(c[1]), n = t.normalize("NFC").slice(i, i + c[1].length);   // el nombre como lo escribió, con sus tildes
    return /^(?:infantil|tematic|sorpresa|mi|mis|tu|un|una|el|la|los|las)\b/.test(c[1]) ? null : { ...base, clave: "cumple", quien: n.replace(/(^| )\p{L}/gu, (l) => l.toUpperCase()) };
  }
  return null;
}
function abrirSaludo(d, s = {}) {
  return placaRedes(d, saludoDe(s.clave || saludoCerca(d), d.hoy, s.quien, d.ano), "", !!s.movida, s.medida || "");
}

/** Los dibujos: [x, y, tamaño, giro] de 0 a 1 dentro de la franja. Siempre los mismos, para que la imagen no cambie sola. */
const LUGARES_SALUDO = {
  fuegos: [[0.2, 0.42, 1, 0], [0.55, 0.3, 0.72, 0.3], [0.83, 0.58, 0.92, 0.6], [0.41, 0.8, 0.42, 0.9], [0.62, 0.84, 0.34, 0.2]],
  estrellas: [[0.12, 0.55, 0.62, 0.2], [0.31, 0.24, 0.36, 0.5], [0.5, 0.52, 1, 0], [0.7, 0.2, 0.42, 0.4], [0.88, 0.56, 0.62, 0.1], [0.3, 0.84, 0.26, 0.6], [0.72, 0.86, 0.3, 0.3]],
  corazones: [[0.14, 0.6, 0.6, -0.25], [0.33, 0.28, 0.4, 0.2], [0.52, 0.55, 1, 0], [0.74, 0.26, 0.44, -0.2], [0.89, 0.62, 0.62, 0.25]],
  flores: [[0.13, 0.5, 0.72, 0.1], [0.36, 0.28, 0.48, 0.4], [0.55, 0.62, 0.95, 0.2], [0.76, 0.26, 0.5, 0], [0.9, 0.66, 0.68, 0.5]],
  nieve: [[0.13, 0.4, 0.66, 0.1], [0.32, 0.74, 0.42, 0.3], [0.51, 0.4, 1, 0], [0.72, 0.76, 0.46, 0.2], [0.88, 0.36, 0.64, 0.4]],
  papelitos: Array.from({ length: 34 }, (_, i) => [0.03 + ((i * 0.618) % 0.94), 0.06 + ((i * 0.377 + 0.13) % 0.86), 0.5 + (i % 4) * 0.17, i * 0.9]),
};
function dibujoSaludo(x, que, r) {
  const dar = (n, f) => { for (let i = 0; i < n; i++) { x.save(); x.rotate((i * 2 * Math.PI) / n); f(i); x.restore(); } };
  x.lineCap = "round";
  if (que === "fuegos") dar(14, (i) => { const l = i % 2 ? 0.72 : 1; x.lineWidth = r * 0.055; x.beginPath(); x.moveTo(r * 0.26, 0); x.lineTo(r * l * 0.84, 0); x.stroke(); x.beginPath(); x.arc(r * l * 0.95, 0, r * 0.05, 0, 7); x.fill(); });
  else if (que === "nieve") dar(6, () => { x.lineWidth = r * 0.07; x.beginPath(); x.moveTo(0, 0); x.lineTo(r * 0.93, 0); for (const [a, b] of [[0.45, 0.24], [0.7, 0.18]]) { x.moveTo(r * a, 0); x.lineTo(r * (a + b), r * b); x.moveTo(r * a, 0); x.lineTo(r * (a + b), -r * b); } x.stroke(); });
  else if (que === "flores") { dar(6, () => { x.beginPath(); x.ellipse(r * 0.56, 0, r * 0.4, r * 0.24, 0, 0, 7); x.fill(); }); x.beginPath(); x.arc(0, 0, r * 0.13, 0, 7); x.fill(); }
  else if (que === "estrellas") { x.beginPath(); for (let i = 0; i < 10; i++) { const a = (i * Math.PI) / 5 - Math.PI / 2, l = i % 2 ? r * 0.42 : r; x[i ? "lineTo" : "moveTo"](Math.cos(a) * l, Math.sin(a) * l); } x.closePath(); x.fill(); }
  else if (que === "corazones") { x.beginPath(); x.moveTo(0, r * 0.85); x.bezierCurveTo(-r * 1.35, -r * 0.05, -r * 0.7, -r * 1.05, 0, -r * 0.38); x.bezierCurveTo(r * 0.7, -r * 1.05, r * 1.35, -r * 0.05, 0, r * 0.85); x.fill(); }
  else x.fillRect(-r * 0.5, -r * 0.2, r, r * 0.4);
}
/** La franja de dibujos: de `arriba` hasta `arriba + alto`, sin tocar los bordes ni el texto. */
function dibujarAdorno(x, que, izq, arriba, ancho, alto, color, capa) {
  const grande = que === "papelitos" ? alto * 0.085 : Math.min(alto * 0.4, ancho * 0.17);
  (LUGARES_SALUDO[que] || []).forEach(([a, b, k, giro], i) => {
    const r = grande * k, cx = Math.min(izq + ancho - r, Math.max(izq + r, izq + a * ancho)), cy = Math.min(arriba + alto - r, Math.max(arriba + r, arriba + b * alto));
    capa("adorno", i, cx, cy, () => { x.save(); x.translate(cx, cy); x.rotate(giro); x.fillStyle = x.strokeStyle = color; dibujoSaludo(x, que, r); x.restore(); });
  });
}
