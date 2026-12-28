"use strict";
// «Haceme el menú», «armame una historia de la torta»: si Timai ya tiene cómo hacerlo, lo abre en vez de mandarlo al chat. No gasta IA.

/** Qué pide hacer: {que, medida, de} o null. «de» es de qué lo quiere. */
function pideHacer(texto) {
  const t = texto.trim().replace(/\s+/g, " ").replace(/[.!]+$/, ""), m = /^(?:por favor,? )?(?:hac[eé](?:me|r)?|hagamos|arm[aá](?:me|r)?|cre[aá](?:me|r)?|prepar[aá](?:me|r)?|quiero(?: hacer| armar)?|necesito)\s+(?:un |una |el |la |mi )?(.+)$/iu.exec(t);
  if (!m || t.length > 90 || /\d/.test(t)) return null;
  const r = m[1], ya = "(?: (?:nuev[oa]|para imprimir|con (?:los )?precios|(?:de|para|del) (?:(?:mi|el) )?(?:negocio|local)|para mis clientes|para (?:mandar|compartir)(?: por whatsapp)?))*$";
  if (new RegExp("^(?:men[uú]|carta|lista de precios|cat[aá]logo(?: de (?:mis )?productos)?)" + ya, "i").test(r)) return { que: "lista" };
  if (new RegExp("^(?:p[aá]gina(?: web)?|web|sitio(?: web)?)" + ya, "i").test(r)) return { que: "pagina" };
  if (new RegExp("^(?:promo|promoci[oó]n|combo)" + ya, "i").test(r)) return { que: "promo" };
  const x = /^(post|posteo|publicaci[oó]n|imagen|historia|placa|flyer|folleto|estado)(?: para (?:el |la |las |mi |mis )?(?:instagram|insta|ig|facebook|redes(?: sociales)?|whatsapp|estados?|historias?))?(?:(?: de| con| para| sobre) (?:mi |mis |el |la |los |las |un |una )?(.+?))?(?: para (?:el |la |las |mi )?(?:instagram|insta|ig|facebook|redes(?: sociales)?|whatsapp|estados?|historias?))?$/iu.exec(r);
  if (!x || /^(?:negocio|marca|vida)$/i.test(x[2] || "") && /^historia$/i.test(x[1])) return null;   // «la historia de mi negocio» es para escribirla
  return { que: "placa", medida: /^(?:historia|estado)$/i.test(x[1]) ? "historia" : "post", de: /^(?:negocio|local|productos?)$/i.test(x[2] || "") ? "" : x[2] || "" };
}

/** Lo abre. false si nombró algo que no está en Productos: eso lo contesta mejor el chat. */
function abrirHacer(h, d) {
  if (h.que === "lista") return listaPrecios(d), true;
  if (h.que === "pagina") return paginaDe(d), true;
  if (h.que === "promo") return armarPromo(d), true;
  const [con] = deQueVideo(h.de.replace(/\bprecios?\b|\blista\b/gi, ""), d);
  if (h.de && con === d) return false;
  return placaRedes(con, null, "", false, h.medida), true;
}
