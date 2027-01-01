"use strict";
// Los cambios que no necesitan IA: «más alta», «12 cm de ancho», «de color rojo», «que diga Ana». Se hacen al instante y no tocan nada más.
// cambioDePieza(texto, doc) → {doc, dicho} con lo que cambió, o null si es un pedido para la IA. Mira la frase entera: si una parte no la entiende, no cambia nada.

const P3D_LLANO = (t) => [...t.normalize("NFC")].map((c) => { const b = c.normalize("NFD")[0].toLowerCase(); return b.length === c.length ? b : c; }).join("");
const P3D_NUMEROS = { un: 1, una: 1, dos: 2, tres: 3, cuatro: 4, cinco: 5, seis: 6, siete: 7, ocho: 8, nueve: 9, diez: 10, doce: 12, quince: 15, veinte: 20 };
const P3D_N = `(\\d+(?:[.,]\\d+)?|${Object.keys(P3D_NUMEROS).join("|")})`, P3D_U = "(mm|milimetros?|cm|centimetros?|m|metros?)";
const P3D_COLORES = { roj: ["Rojo", "#c62828"], azul: ["Azul", "#1e5fbf"], celeste: ["Celeste", "#5bb5e8"], verde: ["Verde", "#2e8b57"], amarill: ["Amarillo", "#f2c230"], naranja: ["Naranja", "#ee7d28"], violeta: ["Violeta", "#7b4fc9"], rosad: ["Rosado", "#e88bb0"], rosa: ["Rosado", "#e88bb0"], negr: ["Negro", "#26292c"], blanc: ["Blanco", "#f3f3f0"], gris: ["Gris", "#8b9196"], marron: ["Marrón", "#7a4e32"], turquesa: ["Turquesa", "#0f766e"], dorad: ["Dorado", "#c69a3a"], platead: ["Plateado", "#b8bdc2"], bordo: ["Bordó", "#7d1f2f"] };
const P3D_COMO = [[/^(?:alt[oa]|altura)$/, "alto", 1], [/^(?:baj[oa]|bajit[oa]|petis[oa])$/, "alto", -1], [/^anch[oa]$/, "ancho", 1], [/^(?:angost[oa]|estrech[oa])$/, "ancho", -1], [/^larg[oa]$/, "largo", 1], [/^cort[oa]$/, "largo", -1], [/^(?:profund[oa]|hond[oa])$/, "fondo", 1], [/^(?:grues[oa]|gord[oa])$/, "grosor", 1], [/^(?:fin[oa]|finit[oa]|delgad[oa]|flac[oa])$/, "grosor", -1], [/^(?:grande|grandes|grandota?)$/, "", 1], [/^(?:chic[oa]|chiquit[oa]|pequen[oa])$/, "", -1]];
const P3D_OTROS = { altura: "alto", anchura: "ancho", longitud: "largo", profundidad: "fondo", espesor: "grosor", gordo: "grosor" };

function cambioDePieza(texto, original) {
  const crudo = texto.normalize("NFC").trim().replace(/[.!¡]+$/, ""), doc = structuredClone(original), dicho = [];
  if (!crudo || crudo.length > 140 || /[?¿\n]/.test(crudo)) return null;
  const nombreDe = (m) => P3D_LLANO(m.nombre).trim(), num = (x) => P3D_NUMEROS[x] ?? Number(x.replace(",", "."));
  const enMm = (x, u) => num(x) * (!u || /^mi|^mm/.test(u) ? 1 : /^c/.test(u) ? 10 : 1000), corto = (v) => String(Math.round(v * 10) / 10).replace(".", ",");
  const medida = (q) => {
    q = P3D_OTROS[q] || q;
    const iguales = doc.medidas.filter((m) => nombreDe(m) === q);
    if (iguales.length) return iguales.length === 1 ? iguales[0] : null;
    const pide = q.split(/\s+/).filter((x) => !/^(?:del?|la|el|los|las)$/.test(x)), hay = pide.length ? doc.medidas.filter((m) => { const n = nombreDe(m).split(/\s+/); return pide.every((x) => n.includes(x)); }) : [];
    if (hay.length === 1) return hay[0];
    return !hay.length && q === "grosor" ? medida("pared") : null;
  };
  const poner = (m, v) => {
    v = m.paso === 1 ? Math.round(v) : Math.round(v * 10) / 10;
    if (!(v > 0 && v < 2000) || v > m.max * 4 || v < m.min / 4) return false;   // «pared 300» en una caja de 5 cm: eso no es un cambio de medida
    if (v !== m.valor) dicho.push(`${m.nombre}: de ${corto(m.valor)} a ${corto(v)}${m.paso === 1 ? "" : " mm"}`); else dicho.push(`${m.nombre}: ya era ${corto(v)}${m.paso === 1 ? "" : " mm"}`);
    m.valor = v; m.min = Math.min(m.min, v); m.max = Math.max(m.max, v);
    return true;
  };
  // «grande» son las medidas de afuera; los agujeros, las paredes y lo que tiene que encajar quedan como están
  const deAfuera = () => doc.medidas.filter((m) => m.paso !== 1 && /^(?:ancho|largo|alto|fondo|diametro|lado|radio)\b/.test(nombreDe(m)) && !/agujero|tornillo|eje|cable|hueco|ranura|interior|adentro|celular|dedo/.test(nombreDe(m)));
  const crecer = (como, hacer) => {
    const c = P3D_COMO.find(([r]) => r.test(como));
    if (!c) return false;
    const l = c[1] ? [medida(c[1])] : deAfuera();
    return !!l.length && l.every((m) => m && m.paso !== 1 && poner(m, hacer(m.valor, c[2])));
  };
  const parte = (p) => {
    p = p.trim();
    for (let antes = null; antes !== p;) { antes = p; p = p.replace(/^(?:y|timai|por favor|che|dale|ahora|quiero|quisiera|necesito|hace(?:la|lo|me|mela|melo)?|pone(?:la|lo|le|me)?|deja(?:la|lo|me)?|cambia(?:la|lo|le|me)?|pinta(?:la|lo|me)?|que(?: la pieza)?(?: sea| mida| tenga| quede| este)|con|en|de|el|la|los|las|un color|color)(?=\s)\s+/, ""); }
    p = p.replace(/\s+por favor$/, "").trim();
    let m;
    if ((m = p.match(new RegExp(`^${P3D_N} ?${P3D_U}? ?(?:x|por) ?${P3D_N} ?${P3D_U}?(?: ?(?:x|por) ?${P3D_N} ?${P3D_U}?)?$`)))) {   // «10 x 8 x 5 cm»
      const u = m[6] || m[4] || m[2], l = [[m[1], m[2]], [m[3], m[4]], [m[5], m[6]]].filter(([x]) => x).map(([x, y]) => enMm(x, y || u));
      const van = l.length === 3 ? ["ancho", "fondo", "alto"].map(medida) : [medida("ancho") || medida("largo"), medida("largo") && medida("ancho") ? medida("largo") : medida("fondo") || medida("alto")];
      return new Set(van).size === l.length && van.every((x, i) => x && poner(x, l[i]));
    }
    if ((m = p.match(new RegExp(`^(?:${P3D_N} ?${P3D_U}|(un poco|un poquito|un toque|apenas|bastante|mucho))? ?(mas|menos) ([a-z]+)(?: (un poco|un poquito|bastante|mucho)| (?:en |por )?${P3D_N} ?${P3D_U})?$`)))) {   // «más alta», «2 cm más ancha»
      const cuanto = m[1] ? enMm(m[1], m[2]) : m[7] ? enMm(m[7], m[8]) : 0, k = /poc|poqu|toque|apenas/.test(m[3] || m[6] || "") ? 1.1 : /bastante|mucho/.test(m[3] || m[6] || "") ? 1.5 : 1.25, menos = m[4] === "menos" ? -1 : 1;
      return crecer(m[5], (v, s) => (cuanto ? v + cuanto * s * menos : s * menos > 0 ? v * k : v / k));
    }
    if ((m = p.match(/^(?:(doble|triple|mitad) de|al (doble|triple) de|a (?:la )?(mitad) de) ([a-z]+)$/))) { const k = { doble: 2, triple: 3, mitad: 0.5 }[m[1] || m[2] || m[3]]; return P3D_COMO.find(([r, , s]) => r.test(m[4]) && s > 0) ? crecer(m[4], (v) => v * k) : false; }
    if ((m = p.match(/^(agranda|achica|alarga|acorta|ensancha|angosta|engrosa|afina)(?:la|lo|me|mela|melo|r)?(?: (un poco|un poquito|bastante|mucho))?$/))) return parte(`${m[2] ? `${m[2]} ` : ""}mas ${{ agranda: "grande", achica: "chica", alarga: "larga", acorta: "corta", ensancha: "ancha", angosta: "angosta", engrosa: "gruesa", afina: "fina" }[m[1]]}`);
    if ((m = p.match(new RegExp(`^${P3D_N} ?${P3D_U} (?:de |del )?(?:el |la )?([a-z][a-z ]{2,30})$`)))) { const x = medida(m[3].trim()); return !!x && x.paso !== 1 && poner(x, enMm(m[1], m[2])); }   // «12 cm de ancho»
    if ((m = p.match(new RegExp(`^(?:sub[ei](?:le)?|baja(?:le)?)? ?(?:el |la |los |las )?([a-z][a-z ]{2,30}?)(?: (?:de|a|en|que sea de)| ?[:=])? ${P3D_N} ?${P3D_U}?$`)))) {   // «ancho 120», «el alto a 5 cm»
      const x = medida(m[1].trim());
      if (x && !(x.paso === 1 && m[3])) return poner(x, enMm(m[2], m[3]));
    }
    if ((m = p.match(new RegExp(`^${P3D_N} ([a-z]+)$`)))) { const x = medida(m[2]) || medida(m[2].replace(/e?s$/, "")); return !!x && x.paso === 1 && poner(x, num(m[1])); }   // «7 cables»
    const c = p.match(/^([a-z]+?)(?:[oa]?)$/) && Object.keys(P3D_COLORES).find((k) => p === k || p === k + "o" || p === k + "a");
    if (c) { const [n, hex] = P3D_COLORES[c]; doc.color = hex; doc.cuerpos.forEach((x) => { x.color = hex; }); dicho.push(`Color: ${n.toLowerCase()}`); return true; }
    return false;
  };
  let l = P3D_LLANO(crudo), resto = l;
  const t = l.match(/(?:^|[\s,]+)(?:(?:y )?que (?:diga|ponga)|que lleve escrito|con (?:el |un )?(?:nombre|texto)(?: de)?|(?:cambia(?:le|r)? |pone(?:le)? )(?:el )?(?:nombre|texto) (?:a|por|de)?|escribi(?:le)?)\s*:?\s+(.+)$/);
  if (t) {
    const donde = crudo.length - t[1].length, dice = crudo.slice(donde).replace(/^["«“']|["»”']$/g, "").trim();
    if (!dice || dice.length > 40 || /\bmas [a-z]+|\d ?(?:cm|mm)\b|\bcolor\b|\by (?:que|con|de)\b|, /.test(t[1])) return null;
    if (doc.textos?.length === 1) { doc.textos[0].valor = dice; } else {
      const pasos = doc.cuerpos.flatMap((c) => c.pasos).filter((p) => p.forma === "texto");
      if (doc.textos?.length || pasos.length !== 1) return null;
      pasos[0].texto = dice;
    }
    dicho.push(`Dice «${dice}»`); resto = l.slice(0, t.index).trim().replace(/^(?:(?:por favor|quiero|pone(?:la|le|lo)?|hace(?:la|lo|me)?|cambia(?:la|lo)?|y)\s*)+$/, "");
  }
  if (resto && !resto.split(/\s*(?:,(?!\d)|;|\sy\s|\spero\s)\s*/).filter(Boolean).every(parte)) return null;
  return dicho.length ? { doc, dicho: dicho.join(" · ") } : null;
}

// «una caja con tapa de 10 x 8 x 5 cm», «un llavero que diga Ana»: una de las que ya vienen, con lo que pidió. null si pide algo más.
const P3D_HECHAS = [["Soporte para celular", "(?:soporte|base|apoyo|stand) (?:para|de) (?:el |mi )?(?:celular|celu|telefono)"], ["Llavero con nombre", "llavero(?= que diga| con (?:el )?nombre)|llavero con nombre"], ["Maceta con plato", "maceta(?: con plato)?"], ["Gancho en S", "gancho en (?:forma de )?s"], ["Lapicero", "lapicero|portalapices"], ["Escuadra para estante", "escuadra (?:para|de) (?:un |el )?(?:estante|repisa)"], ["Organizador de cables", "organizador de cables"], ["Posavasos", "posa ?vasos?"], ["Cartel de escritorio", "cartel (?:de|para) (?:el |mi )?escritorio"], ["Par de engranajes", "par de engranajes"], ["Caja con tapa", "caj(?:a|ita) con tapa|caj(?:a|ita)(?: para (?:los |las |mis |guardar )?[a-zñ]{3,20})?(?= de \\d+(?:[.,]\\d+)? ?(?:cm|mm)? ?(?:x|por))"]];
function piezaHecha(texto, listas) {
  const crudo = texto.normalize("NFC").trim().replace(/[.!¡]+$/, ""), l = P3D_LLANO(crudo);
  for (const [nombre, r] of P3D_HECHAS) {
    const m = l.match(new RegExp(`^(?:(?:por favor|timai|quiero|necesito|haceme|hace|armame|arma|disename|creame)[, ]+)*(?:una?|el|la)?\\s*(?:${r})\\b[\\s,]*`)), base = m && listas.find((p) => p.nombre === nombre);
    if (!base) continue;
    let resto = crudo.slice(m[0].length);
    if (new RegExp(`^(?:de )?${P3D_N} ?${P3D_U}$`, "i").test(resto) && base.medidas.some((x) => x.nombre === "Diámetro")) resto += " de diámetro";   // «una maceta de 12 cm»
    if (!resto) return { doc: structuredClone(base), dicho: "" };
    const c = cambioDePieza(resto, base);
    return c && { ...c, dicho: c.dicho };
  }
  return null;
}
if (typeof module !== "undefined") module.exports = { cambioDePieza, piezaHecha };
