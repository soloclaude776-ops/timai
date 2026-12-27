"use strict";
// Los cumpleaños de los clientes: el saludo listo para mandar y una tarjeta con el nombre. No pasa por la IA: los nombres no salen de la PC.
const saludosCumple = (c, negocio) => {
  const n = c.nombre.split(" ")[0], firma = negocio ? `\n${negocio}` : "";
  return { "Saludar": `¡Feliz cumple, ${n}! Que tengas un día hermoso.${firma}`, "Con un regalo": `¡Feliz cumple, ${n}! Pasá esta semana, que tenemos un regalito para vos.${firma}`, "Con un descuento": `¡Feliz cumple, ${n}! Esta semana tenés 10% de descuento en lo que quieras.${firma}` };
};
const saludarCumple = (c, d) => mensajePara(`Saludar a ${c.nombre}`, c.telefono, saludosCumple(c, d.config.nombre));
const tarjetaCumple = (c, d) => placaRedes(d, { ventana: "Tarjeta de cumpleaños", forma: "marco", color: 1, titulo: `¡Feliz cumple, ${c.nombre.split(" ")[0]}!`, bajada: "Que tengas un día hermoso", pie: d.config.nombre || "" }, "frase");
const diaCumple = (g) => new Date(2000, +g.slice(0, 2) - 1, +g.slice(3)).toLocaleDateString("es-UY", { day: "numeric", month: "long" });

/** Los de hoy, cada uno con su saludo; los que vienen en tres días, en un renglón. */
function cumplesInicio(d) {
  const con = d.contactos.filter((c) => c.cumple), hoy = con.filter((c) => esCumple(c, d.hoy));
  const luego = [1, 2, 3].flatMap((n) => { const dia = sumarDias(d.hoy, n); return con.filter((c) => esCumple(c, dia)).map((c) => `${c.nombre} (${n === 1 ? "mañana" : fechaLarga(dia, { weekday: "long" })})`); });
  return [...hoy.slice(0, 5).map((c) => el("div", { className: "neg-ojo neg-cumple" }, icono("corazon", 17), el("span", { textContent: `Hoy cumple años ${c.nombre}` }), boton("Saludar", () => saludarCumple(c, d), { clase: "btn chico primario" }), boton("Hacerle una tarjeta", () => tarjetaCumple(c, d), { clase: "btn chico" }))),
    luego.length ? el("a", { className: "neg-ojo", href: "#/negocio/personas" }, icono("corazon", 17), el("span", { textContent: `Se vienen cumpleaños: ${luego.slice(0, 4).join(", ")}${luego.length > 4 ? "…" : ""}` })) : null].filter(Boolean);
}
