"use strict";
// Más → Copia de tus charlas. Las charlas viven solo en este celular: acá se guardan en un archivo y se traen a otro.
// Todo se arma en el teléfono, no pasa por el servidor. Lo que viene en el archivo se revisa campo por campo: es de afuera.
const Copia = {
  async armar() {
    const casa = Local.guardado;
    return { timai: "copia", version: 1, hecha: new Date().toISOString(), sobre_vos: Local.sobreVos, memoria: (await casa.todos("memoria")).map((m) => m.texto),
      charlas: await casa.todos("charlas"), mensajes: await casa.todos("mensajes") };
  },
  async guardar() {
    const d = await this.armar();
    if (!d.charlas.length && !d.memoria.length) return aviso("Todavía no hay nada para guardar.", "alerta");
    const f = new Date(), dia = `${f.getFullYear()}-${String(f.getMonth() + 1).padStart(2, "0")}-${String(f.getDate()).padStart(2, "0")}`;
    const archivo = new File([JSON.stringify(d)], `Timai, copia del ${dia}.json`, { type: "application/json" });
    if (esIOS() && navigator.canShare?.({ files: [archivo] })) {
      try { await navigator.share({ files: [archivo] }); } catch (e) { if (e.name === "AbortError") return; throw e; }
    } else descargar(archivo.name, archivo);
    recordado.set(`copia:${Local.nombre}`, Date.now());
    aviso(`Copia lista: ${d.charlas.length} charla${d.charlas.length === 1 ? "" : "s"}.`, "ok");
  },
  // Los adjuntos y las fuentes, solo con la forma que usa la app.
  extra(x) {
    const s = {}, t = (v, n) => String(v ?? "").slice(0, n);
    if (!x || typeof x !== "object") return s;
    const adj = (Array.isArray(x.adjuntos) ? x.adjuntos : []).slice(0, 8).map((a) => /^data:image\/(png|jpeg|webp|gif);base64,[A-Za-z0-9+/=]+$/.test(a?.imagen || "") ? { nombre: t(a.nombre, 120), imagen: a.imagen } : a?.texto ? { nombre: t(a.nombre, 120), texto: t(a.texto, 120000) } : null).filter(Boolean);
    const fu = (Array.isArray(x.fuentes) ? x.fuentes : []).slice(0, 12).filter((f) => /^https?:\/\/[^/\s]/i.test(f?.url || "") && URL.canParse?.(f.url) !== false).map((f) => ({ titulo: t(f.titulo, 200), url: t(f.url, 600) }));
    if (adj.length) s.adjuntos = adj;
    if (fu.length) s.fuentes = fu;
    for (const k of ["ia", "tarea", "modo", "memoria"]) if (typeof x[k] === "string" && x[k]) s[k] = t(x[k], 300);
    if (typeof x.arte === "string" && /^[\w-]{1,40}$/.test(x.arte)) s.arte = x.arte;
    if (x.cortado === true) s.cortado = true;
    return s;
  },
  async traer(texto) {
    let d = null;
    try { d = JSON.parse(texto); } catch (e) {}
    if (d?.timai !== "copia" || !Array.isArray(d.charlas) || !Array.isArray(d.mensajes)) throw new Error("Ese archivo no es una copia de Timai.");
    if (d.version > 1) throw new Error("Esa copia es de una versión más nueva de Timai. Cerrá y volvé a abrir la app.");
    const casa = Local.guardado, ya = Date.now() / 1000, num = (v) => (Number.isFinite(v) ? Math.min(v, ya) : ya), de = new Map(), r = { nuevas: 0, puestas: 0, ya: 0 };
    for (const m of d.mensajes) if (m && ["yo", "timai"].includes(m.rol) && Number.isFinite(m.id) && typeof m.texto === "string") (de.get(m.charla) || de.set(m.charla, []).get(m.charla)).push(m);
    for (const c of d.charlas) {
      if (!c || !/^[\w-]{4,40}$/.test(c.id || "")) continue;
      const suyos = (de.get(c.id) || []).sort((a, b) => a.id - b.id), aca = await casa.leer("charlas", c.id);
      if (!suyos.length) continue;
      if (aca && aca.tocado >= num(c.tocado)) { r.ya++; continue; }   // la de este celular es igual o más nueva
      const viejos = aca ? await casa.deCharla(c.id) : [], ids = new Map(), puestos = [];
      try {
        for (const m of suyos) {   // cada mensaje toma un número nuevo; el anterior ya pasó, así que su padre se conoce
          const id = await casa.poner("mensajes", { charla: c.id, rol: m.rol, texto: m.texto, extra: this.extra(m.extra), creado: num(m.creado), padre: ids.get(m.padre) ?? null });
          ids.set(m.id, id); puestos.push(id);
        }
        await casa.poner("charlas", { id: c.id, titulo: String(c.titulo || "Charla").slice(0, 80), tipo: "chat", proyecto_id: null, fijada: c.fijada ? 1 : 0, creado: num(c.creado), tocado: num(c.tocado), hoja: ids.get(c.hoja) ?? puestos.at(-1) });
      } catch (e) { for (const id of puestos) await casa.sacar("mensajes", id).catch(() => {}); throw e; }   // sin lugar: esa charla no queda a medias
      for (const m of viejos) await casa.sacar("mensajes", m.id);
      aca ? r.puestas++ : r.nuevas++;
    }
    for (const m of (Array.isArray(d.memoria) ? d.memoria : []).slice(0, 200)) if (typeof m === "string" && m.trim()) await Local.recordar(m.trim().slice(0, 300));
    if (!Local.sobreVos && typeof d.sobre_vos === "string") Local.sobreVos = d.sobre_vos;
    return r;
  },
  elegir(listo) {
    const e = el("input", { type: "file", accept: ".json,application/json" });
    e.onchange = () => e.files[0] && intentar(async () => {
      if (e.files[0].size > 300e6) throw new Error("Ese archivo es demasiado grande para ser una copia de Timai.");
      const r = await this.traer(await e.files[0].text()), n = r.nuevas + r.puestas;
      aviso(n ? `Listo: ${n === 1 ? "traje 1 charla" : `traje ${n} charlas`}.` : "Ya tenías todo lo de esa copia.", "ok");
      listo?.();
    });
    e.click();
  },
};
function masCopia(raiz) {
  const nota = el("p", { className: "tenue" }), pintar = async () => {
    const n = (await Local.charlas()).length, u = +recordado.get(`copia:${Local.nombre}`);
    nota.textContent = `${n === 1 ? "Tenés 1 charla" : `Tenés ${n} charlas`} en este celular. ${u ? `La última copia es del ${new Date(u).toLocaleDateString("es-UY", { day: "numeric", month: "long" })}.` : "Todavía no hiciste ninguna copia."}`;
  };
  raiz.append(volverAMas(), cabecera("Copia de tus charlas", "Tus charlas y creaciones quedan solo en este celular. Con una copia no las perdés si cambiás de teléfono."), nota,
    el("div", { className: "copia-botones" }, boton("Guardar una copia", () => intentar(async () => { await Copia.guardar(); pintar(); }), { clase: "btn primario", ico: "bajar" }), boton("Traer una copia", () => Copia.elegir(pintar), { clase: "btn", ico: "archivo" })),
    el("p", { className: "tenue", textContent: "La copia es un archivo con todo lo que charlaste: guardalo donde solo lo veas vos. Traer una copia suma las charlas que faltan y no borra las que tenés." }));
  pintar();
}
