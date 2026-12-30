"use strict";
// Lo que en la PC hace el programa, acá lo hace el teléfono: guardar las charlas (quedan en este celular, nunca en el servidor)
// y contestar las mismas rutas que usa la ventana de la PC. Reemplaza `api` y `pedirCharla`. Va después de base.js y charla.js.

const recordado = {
  get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
  set(k, v) { try { v == null || v === "" ? localStorage.removeItem(k) : localStorage.setItem(k, v); } catch (e) {} },
};

// ------------------------------------------------------------------ dónde se guarda
// Dos cajones con los mismos métodos: el del navegador (IndexedDB) y uno en memoria, para las charlas temporales o si el
// navegador no deja guardar.
class CajonMemoria {
  constructor() { this.t = { charlas: new Map(), mensajes: new Map(), memoria: new Map() }; this.n = 1e9; }
  async leer(t, id) { return structuredClone(this.t[t].get(id)); }
  async todos(t) { return structuredClone([...this.t[t].values()]); }
  async deCharla(cid) { return (await this.todos("mensajes")).filter((m) => m.charla === cid); }
  async poner(t, f) { f.id ??= ++this.n; this.t[t].set(f.id, structuredClone(f)); return f.id; }
  async sacar(t, id) { this.t[t].delete(id); }
}
class CajonNavegador {
  constructor(nombre) { this.nombre = nombre; }
  base() {
    return (this.b ||= new Promise((ok, mal) => {
      const p = indexedDB.open(this.nombre, 1);
      p.onupgradeneeded = () => {
        p.result.createObjectStore("charlas", { keyPath: "id" });
        p.result.createObjectStore("mensajes", { keyPath: "id", autoIncrement: true }).createIndex("charla", "charla");
        p.result.createObjectStore("memoria", { keyPath: "id", autoIncrement: true });
      };
      p.onsuccess = () => { p.result.onversionchange = () => p.result.close(); ok(p.result); };
      p.onerror = () => mal(p.error);
    }));
  }
  async hacer(t, modo, fn) {
    const b = await this.base();
    return new Promise((ok, mal) => {
      const tr = b.transaction(t, modo), r = fn(tr.objectStore(t));
      tr.oncomplete = () => ok(r.result);
      tr.onabort = tr.onerror = () => mal(new Error(tr.error?.name === "QuotaExceededError" ? "Este celular no tiene más lugar para guardar. Borrá alguna charla." : "No pude guardar en este celular."));
    });
  }
  leer(t, id) { return this.hacer(t, "readonly", (s) => s.get(id)); }
  todos(t) { return this.hacer(t, "readonly", (s) => s.getAll()); }
  deCharla(cid) { return this.hacer("mensajes", "readonly", (s) => s.index("charla").getAll(cid)); }
  poner(t, f) { return this.hacer(t, "readwrite", (s) => s.put(f)); }
  sacar(t, id) { return this.hacer(t, "readwrite", (s) => s.delete(id)); }
}

const Local = {
  guardado: new CajonMemoria(), temporal: new CajonMemoria(), nombre: "", frenos: new Map(),
  // Cada cuenta tiene su cajón: en un celular prestado nadie ve lo del otro.
  async abrir(email) {
    const h = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(email.toLowerCase()));
    this.nombre = "timai-" + [...new Uint8Array(h)].slice(0, 8).map((x) => x.toString(16).padStart(2, "0")).join("");
    const c = new CajonNavegador(this.nombre);
    try { await c.base(); this.guardado = c; navigator.storage?.persist?.().catch(() => {}); }
    catch (e) { this.guardado = new CajonMemoria(); aviso("Este navegador no deja guardar: las charlas se pierden al cerrar.", "alerta"); }
  },
  async vaciar() {
    const b = await this.guardado.b?.catch(() => null);
    b?.close();
    this.guardado = new CajonMemoria(); this.temporal = new CajonMemoria();
    if (this.nombre) await new Promise((ok) => { const r = indexedDB.deleteDatabase(this.nombre); r.onsuccess = r.onerror = r.onblocked = ok; });
    for (const k of ["sobre_vos", "sin_memoria", "artes"]) recordado.set(`${k}:${this.nombre}`, null);
  },
  get sobreVos() { return recordado.get(`sobre_vos:${this.nombre}`) || ""; },
  set sobreVos(v) { recordado.set(`sobre_vos:${this.nombre}`, v.slice(0, 600)); },
  // Las últimas direcciones de arte, para que dos páginas seguidas no salgan iguales.
  get artes() { return (recordado.get(`artes:${this.nombre}`) || "").split(",").filter(Boolean); },
  set artes(l) { recordado.set(`artes:${this.nombre}`, l.join(",")); },
  get conMemoria() { return !recordado.get(`sin_memoria:${this.nombre}`); },
  set conMemoria(v) { recordado.set(`sin_memoria:${this.nombre}`, v ? null : "1"); },

  // ---- charlas: cada mensaje sabe cuál fue el anterior (padre) y la charla, cuál es el último (hoja). Igual que en la PC.
  async casa(cid) { return cid && (await this.temporal.leer("charlas", cid)) ? this.temporal : this.guardado; },
  async crear(casa, titulo, extra) {
    const t = Date.now() / 1000, c = { id: [...crypto.getRandomValues(new Uint8Array(6))].map((x) => x.toString(16).padStart(2, "0")).join(""), titulo: titulo.slice(0, 80), tipo: "chat", proyecto_id: null, fijada: 0, creado: t, tocado: t, hoja: null, ...extra };
    await casa.poner("charlas", c);
    return c;
  },
  async agregar(casa, charla, rol, texto, extra, padre = charla.hoja) {
    const id = await casa.poner("mensajes", { charla: charla.id, rol, texto, extra: extra || {}, creado: Date.now() / 1000, padre: padre ?? null });
    const c = await casa.leer("charlas", charla.id);
    if (!c) return id;   // la borraron mientras contestaba
    Object.assign(c, { hoja: id, tocado: Date.now() / 1000 });
    await casa.poner("charlas", c);
    charla.hoja = id;
    return id;
  },
  hermanos: (todos, m) => todos.filter((x) => x.padre === m.padre && x.rol === m.rol).map((x) => x.id).sort((a, b) => a - b),
  async mensajes(casa, charla) {
    const todos = await casa.deCharla(charla.id), por = new Map(todos.map((m) => [m.id, m])), camino = [];
    for (let m = por.get(charla.hoja); m; m = por.get(m.padre)) camino.push({ ...m, hermanos: this.hermanos(todos, m) });
    return camino.reverse();
  },
  async elegir(casa, charla, mid) {
    const todos = await casa.deCharla(charla.id);
    if (!todos.some((m) => m.id === mid)) return;
    for (let h; (h = todos.filter((m) => m.padre === mid).at(-1)); ) mid = h.id;
    charla.hoja = mid;
    await casa.poner("charlas", charla);
  },
  async borrar(casa, cid) {
    for (const m of await casa.deCharla(cid)) await casa.sacar("mensajes", m.id);
    await casa.sacar("charlas", cid);
  },
  async charlas() { return (await this.guardado.todos("charlas")).sort((a, b) => b.fijada - a.fijada || b.tocado - a.tocado); },
  // Cada charla con su última página o dibujo.
  async paginas(tope, conEjemplos) {
    const salida = [];
    for (const c of (await this.charlas()).sort((a, b) => b.tocado - a.tocado)) {
      const m = (await this.mensajes(this.guardado, c)).filter((x) => x.rol === "timai").reverse().find((x) => ultimaPagina(x.texto)?.cerrada);
      if (m && (conEjemplos || !m.texto.slice(0, 80).includes("Página de ejemplo"))) salida.push({ charla: c.id, creado: m.creado, ...ultimaPagina(m.texto) });
      if (salida.length >= tope) break;
    }
    return salida;
  },
  limpio: (t) => (t || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase(),
  pedazo(texto, busca) {
    const llano = (texto || "").replace(/\s+/g, " ").trim(), i = this.limpio(llano).indexOf(this.limpio(busca));
    if (i < 0) return "";
    const ini = Math.max(0, i - 36);
    return (ini ? "…" : "") + llano.slice(ini, ini + 110).trim() + (ini + 110 < llano.length ? "…" : "");
  },
  async buscar(q) {
    const b = this.limpio(q.trim()), salida = [];
    for (const c of await this.charlas()) {
      const m = b && (await this.guardado.deCharla(c.id)).reverse().find((x) => this.limpio(x.texto).includes(b));
      if (m || this.limpio(c.titulo).includes(b)) salida.push({ ...c, pedazo: m ? this.pedazo(m.texto, q) : "", mensaje: m?.id });
      if (salida.length >= 30) break;
    }
    return salida;
  },
  async recordar(texto) {
    texto = texto.replace(/\s+/g, " ").trim().slice(0, 300);
    if (texto && !(await this.guardado.todos("memoria")).some((m) => m.texto === texto)) await this.guardado.poner("memoria", { texto, creado: Date.now() / 1000 });
  },
  memoria: async () => (await Local.guardado.todos("memoria")).reverse(),
};

// ------------------------------------------------------------------ las rutas que en la PC contesta el programa
const RUTAS = [
  [/^\/api\/charlas$/, async (_, d, q) => ({ charlas: (await Local.charlas()).slice(0, +q.get("limite") || 60) })],
  [/^\/api\/buscar$/, async (_, d, q) => ({ charlas: await Local.buscar(q.get("q") || ""), proyectos: [], disenos: [] })],
  [/^\/api\/paginas$/, async (_, d, q) => ({ paginas: await Local.paginas(+q.get("limite") || 3, q.has("limite")) })],
  [/^\/api\/charla\/(\w+)\/frenar$/, async ([, cid]) => { Local.frenos.get(cid)?.abort(); return { ok: true }; }],
  [/^\/api\/charla\/(\w+)$/, async ([, cid], d) => {
    const casa = await Local.casa(cid), c = await casa.leer("charlas", cid);
    if (!c) throw new Error("Esa charla ya no está en este celular.");
    if (!d) return { charla: { ...c, temporal: casa === Local.temporal }, mensajes: await Local.mensajes(casa, c) };
    if (d.borrar) { Local.frenos.get(cid)?.abort(); await Local.borrar(casa, cid); return { ok: true }; }
    if (d.version) await Local.elegir(casa, c, +d.version);
    if (d.pagina) {
      await Local.agregar(casa, c, "yo", (d.dije || "Cambié la página.").slice(0, 300));
      await Local.agregar(casa, c, "timai", `Listo.\n\n\`\`\`html\n${d.pagina.trim()}\n\`\`\``, { a_mano: true });
      return { charla: await casa.leer("charlas", cid) };
    }
    if (d.titulo) c.titulo = d.titulo.slice(0, 80);
    if (d.fijada != null) c.fijada = d.fijada ? 1 : 0;
    await casa.poner("charlas", c);
    return { charla: c };
  }],
  [/^\/api\/ejemplos\/([\w-]+)$/, async ([, id]) => {
    const [lista, codigo] = await Promise.all([fetch("ejemplos/lista.json").then((r) => r.json()), fetch(`ejemplos/${id}.html`).then((r) => { if (!r.ok) throw new Error("No pude abrir ese ejemplo."); return r.text(); })]);
    const x = lista[id], c = await Local.crear(Local.guardado, x.titulo);
    await Local.agregar(Local.guardado, c, "yo", x.pedido);
    await Local.agregar(Local.guardado, c, "timai", `Página de ejemplo: ya funciona. Tocala para abrirla y pedime cualquier cambio.\n\n\`\`\`html\n${codigo.trim()}\n\`\`\``);
    return { charla: c.id };
  }],
  [/^\/api\/memoria$/, async (_, d) => {
    if (d?.olvidar) await Local.guardado.sacar("memoria", +d.olvidar); else if (d?.texto) await Local.recordar(d.texto);
    return { memoria: await Local.memoria() };
  }],
  [/^\/api\/reportar$/, async (_, d) => { await enviarAlServidor("/api/idea", { method: "POST", body: JSON.stringify({ tema: "Reporte de respuesta de IA", idea: `Motivo: ${d.motivo.slice(0, 300)}\n\nRespuesta de la IA:\n${d.texto.slice(0, 1500)}`, pagina: "Timai en el celular" }) }); return { ok: true }; }],
  [/^\/api\/accion\/(\w+)$/, async ([, nombre], d) => comando(nombre, d || {})],
];

const sesion = { token: recordado.get("token") };
async function enviarAlServidor(ruta, opciones = {}) {
  let r;
  try { r = await fetch(ruta, { ...opciones, headers: { ...opciones.headers, ...(sesion.token ? { Authorization: `Bearer ${sesion.token}` } : {}) } }); }
  catch (e) { if (e.name === "AbortError") throw e; throw new Error("No hay internet."); }
  if (r.status === 401 && sesion.token) { sesionVencida(); throw new Error("Tu sesión venció. Volvé a entrar."); }
  if (!r.ok) { const j = await r.json().catch(() => ({})); throw Object.assign(new Error(typeof j.detail === "string" ? j.detail : j.texto || (r.status >= 500 ? "El servidor de Timai no contestó. Probá en un rato." : `Algo falló (${r.status}).`)), { codigo: r.status }); }
  return r;
}
async function api(ruta, opciones = {}) {
  const u = new URL(ruta, location.origin);
  for (const [re, fn] of RUTAS) {
    const m = u.pathname.match(re);
    if (m) return fn(m, opciones.method === "POST" ? JSON.parse(opciones.body || "{}") : null, u.searchParams);
  }
  const r = await enviarAlServidor(ruta, opciones);
  return r.status === 204 ? {} : (r.headers.get("content-type") || "").includes("json") ? r.json() : r.text();
}

// ------------------------------------------------------------------ una vuelta de charla
const SOLO_MUESTRAN = ["estado", "ams", "listar_archivos", "firmware", "buscar_modelos"];
const PREGUNTAR_ANTES = { cancelar: "cancelar la impresión", pausar: "pausar la impresión", reanudar: "seguir con la impresión" };
const sinEtiquetas = (t) => { t = t.replace(/\[(accion|memoria|ideas):[^\]\n]*\]?/g, "").trim(); return (t.match(/^```/gm) || []).length % 2 ? `${t}\n\`\`\`` : t; };

async function* pedirCharla(d) {
  const freno = new AbortController();
  let casa, charla, propio, antes, rehacer = false, seguido = null, listo = false, recibido = d.seguir ? "" : null;
  try {
    if (d.seguir) {
      casa = await Local.casa(d.charla); charla = await casa.leer("charlas", d.charla);
      const ms = await Local.mensajes(casa, charla);
      seguido = ms.at(-1);
      if (seguido?.id !== d.seguir || !seguido.extra?.cortado) { yield { t: "error", texto: "Esa respuesta ya no se puede seguir. Pedímelo de nuevo." }; return; }
      propio = ms.findLast((m) => m.rol === "yo");
      yield { t: "inicio", charla, mensaje: seguido.id, texto: seguido.texto };
    } else {
      casa = d.temporal ? Local.temporal : await Local.casa(d.charla);
      charla = (d.charla && (await casa.leer("charlas", d.charla))) || (await Local.crear(casa, tituloCorto(d.texto || d.adjuntos[0]?.nombre || ""), d.temporal ? { temporal: true } : {}));
      antes = charla.hoja;
      const viejo = d.desde && (await casa.leer("mensajes", d.desde)), adjuntos = d.adjuntos || [];
      rehacer = !!viejo && viejo.rol === "yo" && viejo.texto === d.texto && JSON.stringify(viejo.extra?.adjuntos || []) === JSON.stringify(adjuntos);
      let mid;
      if (rehacer) { mid = viejo.id; charla.hoja = mid; await casa.poner("charlas", charla); }
      else mid = await Local.agregar(casa, charla, "yo", d.texto, { ...(adjuntos.length ? { adjuntos } : {}), ...(d.modo ? { modo: d.modo } : {}) }, viejo ? viejo.padre : antes);
      const todos = await casa.deCharla(charla.id);
      yield { t: "inicio", charla, mensaje: mid, hermanos: Local.hermanos(todos, todos.find((m) => m.id === mid)) };
    }
    Local.frenos.set(charla.id, freno);
    const temporal = casa === Local.temporal, previos = seguido ? null : await Local.mensajes(casa, charla);
    const cuerpo = seguido ? { seguir: { pedido: propio?.texto || "", previo: seguido.texto } } : {
      historia: previos.slice(-40).map((m, i, l) => ({ rol: m.rol, texto: m.texto, extra: { adjuntos: (m.extra?.adjuntos || []).map((a) => (a.imagen && i < l.length - 3 ? { nombre: a.nombre } : a)), arte: m.extra?.arte } })),
      pagina: !!d.pagina, senalado: d.senalado, mirando: d.mirando, recientes: Local.artes, zona: ZONA, pensar: d.pensar, modo: d.modo, sobre_vos: Local.sobreVos,
      memoria: temporal || !Local.conMemoria ? [] : (await Local.memoria()).slice(0, 40).map((m) => m.texto),
    };
    const r = await enviarAlServidor("/api/ia/charla", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(cuerpo), signal: freno.signal });
    recibido = "";
    for await (const x of porRenglon(r)) {
      if (x.t === "texto") recibido += x.v;
      if (x.t === "error") { if (rehacer) x.volver = true; yield x; return; }
      if (x.t !== "fin") { yield x; continue; }
      yield await terminar(x, { casa, charla, seguido, temporal, previos });
      listo = true;
    }
    if (!listo) throw new Error("Se cortó la conexión en el medio. Probá de nuevo.");
  } catch (e) {
    if (freno.signal.aborted) {
      const texto = sinEtiquetas((seguido?.texto || "") + (recibido || "")) || "Lo frené antes de empezar.";
      listo = true;
      yield await terminar({ t: "fin", texto, cortado: false, memoria: "", acciones: [], ia: "IA de Timai" }, { casa, charla, seguido, temporal: true, previos: [] });
    } else yield { t: "error", texto: e.message, volver: rehacer };
  } finally {
    if (charla && Local.frenos.get(charla.id) === freno) Local.frenos.delete(charla.id);
    if (rehacer && !listo) { charla.hoja = antes; await casa.poner("charlas", charla); }
  }
}
// Cumple lo que la respuesta pide (recordar algo, mirar la impresora) y la guarda.
async function terminar(x, { casa, charla, seguido, temporal, previos }) {
  const f = { ...x, datos: null, confirmar: null }, acciones = f.acciones || [];
  delete f.acciones;
  const ajeno = !previos || x.fuentes?.length || previos.some((m) => m.extra?.adjuntos?.length || m.extra?.fuentes?.length);
  if (f.memoria && !temporal && !ajeno && Local.conMemoria) await Local.recordar(f.memoria); else f.memoria = "";
  const [nombre, arg] = acciones.find(([n]) => SOLO_MUESTRAN.includes(n) || PREGUNTAR_ANTES[n]) || [];
  if (PREGUNTAR_ANTES[nombre]) {
    f.confirmar = { accion: nombre, args: {} };
    f.texto = `${f.texto === "Listo." ? "" : `${f.texto}\n\n`}¿Querés **${PREGUNTAR_ANTES[nombre]}**?`;
  } else if (nombre) {
    const r = await comando(nombre, nombre === "buscar_modelos" ? { texto: arg } : {});
    f.texto = [f.texto === "Listo." ? "" : f.texto, r.texto].filter(Boolean).join("\n\n");
    f.datos = r.datos || null;
  }
  const extra = Object.fromEntries(["datos", "ia", "memoria", "cortado", "fuentes", "arte", "tarea"].filter((k) => (Array.isArray(f[k]) ? f[k].length : f[k])).map((k) => [k, f[k]]));
  if (f.arte) Local.artes = [f.arte, ...Local.artes.filter((a) => a !== f.arte)].slice(0, 6);
  if (seguido) {
    await casa.poner("mensajes", { id: seguido.id, charla: charla.id, rol: "timai", texto: f.texto, extra, creado: seguido.creado, padre: seguido.padre });
    return { ...f, mensaje: seguido.id };
  }
  const id = await Local.agregar(casa, charla, "timai", f.texto, extra), todos = await casa.deCharla(charla.id);
  return { ...f, mensaje: id, hermanos: Local.hermanos(todos, todos.find((m) => m.id === id) || { padre: null, rol: "" }) };
}
function tituloCorto(t) {
  t = t.replace(/[#*`>]/g, "").replace(/\s+/g, " ").trim();
  t = t.charAt(0).toUpperCase() + t.slice(1);
  return t.length > 48 ? t.slice(0, 46).replace(/\s\S*$/, "") + "…" : t || "Charla nueva";
}
