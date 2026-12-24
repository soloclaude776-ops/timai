"use strict";
// Correr código acá mismo, siempre con un toque de la persona. Corre encerrado: un «worker» adentro de un marco aislado y sin internet.
// No ve archivos, ni la app, ni la cuenta; y si se cuelga, se corta solo.
const Correr = (() => {
  const SEGUNDOS = 15, RENGLONES = 400;
  // Lo que hay adentro del encierro: una consola que manda lo que se imprime.
  function adentro() {
    let pendientes = 0, listo = false, renglones = 0;
    const ver = (v, hondo = 0) => {
      if (typeof v === "string") return hondo ? JSON.stringify(v) : v;
      if (typeof v === "function") return `[función ${v.name || "sin nombre"}]`;
      if (v instanceof Error) return `${v.name}: ${v.message}`;
      if (v === null || typeof v !== "object") return typeof v === "bigint" ? `${v}n` : String(v);
      if (hondo > 3) return Array.isArray(v) ? "[…]" : "{…}";
      if (v instanceof Map) return `Map {${[...v].slice(0, 50).map(([a, b]) => `${ver(a, hondo + 1)} → ${ver(b, hondo + 1)}`).join(", ")}}`;
      if (v instanceof Set) return `Set {${[...v].slice(0, 50).map((a) => ver(a, hondo + 1)).join(", ")}}`;
      if (v instanceof Date) return v.toLocaleString("es-UY");
      if (Array.isArray(v) || ArrayBuffer.isView(v)) return `[${Array.from(v).slice(0, 100).map((a) => ver(a, hondo + 1)).join(", ")}${v.length > 100 ? ", …" : ""}]`;
      return `{${Object.entries(v).slice(0, 50).map(([k, a]) => `${k}: ${ver(a, hondo + 1)}`).join(", ")}}`;
    };
    const mandar = (tipo, xs) => { if (renglones++ < MAX) postMessage({ tipo, texto: xs.map((x) => ver(x)).join(" ").slice(0, 8000) }); };
    const acabar = () => { if (listo && pendientes <= 0) postMessage({ tipo: "fin" }); };
    const fallo = (e) => {
      const n = /<anonymous>:(\d+):\d+/.exec(e?.stack || "");
      postMessage({ tipo: "mal", texto: `${ver(e)}${n && n[1] > 2 ? ` (renglón ${n[1] - 2})` : ""}` }); postMessage({ tipo: "fin", mal: true });
    };
    for (const k of ["log", "info", "debug"]) console[k] = (...x) => mandar("log", x);
    console.warn = (...x) => mandar("ojo", x); console.error = (...x) => mandar("mal", x);
    console.table = (t) => (Array.isArray(t) ? t : Object.entries(t || {})).slice(0, 100).forEach((f) => mandar("log", [f]));
    const st = self.setTimeout.bind(self), ct = self.clearTimeout.bind(self), vivos = new Set();
    self.setTimeout = (f, ms, ...a) => { pendientes++; const id = st(() => { vivos.delete(id); try { f(...a); } catch (e) { fallo(e); } pendientes--; acabar(); }, ms); vivos.add(id); return id; };
    self.clearTimeout = (id) => { if (vivos.delete(id)) { pendientes--; acabar(); } ct(id); };
    const si = self.setInterval.bind(self), ci = self.clearInterval.bind(self), series = new Set();
    self.setInterval = (f, ms, ...a) => { pendientes++; const id = si(() => { try { f(...a); } catch (e) { ci(id); fallo(e); } }, ms); series.add(id); return id; };
    self.clearInterval = (id) => { if (series.delete(id)) { pendientes--; acabar(); } ci(id); };
    self.alert = (x) => mandar("log", [x]);
    self.require = (n) => { throw new Error(`«${n}» es un paquete de Node y acá no está. Pedime que lo haga sin paquetes.`); };
    self.prompt = () => { throw new Error("Acá no se puede preguntar mientras corre. Poné el dato directo en el código."); };
    self.addEventListener("unhandledrejection", (e) => fallo(e.reason));
    self.onmessage = async ({ data }) => {
      const Hacer = Object.getPrototypeOf(async function () {}).constructor;
      let f;
      try { f = new Hacer(data); } catch (e) { return fallo(e); }
      try { const r = await f(); if (r !== undefined) mandar("log", [r]); } catch (e) { return fallo(e); }
      listo = true; acabar();
    };
  }
  const MARCO = `<!doctype html><meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline' 'unsafe-eval' blob:; worker-src blob:"><script>
let w;onmessage=(e)=>{if(e.source!==parent||w)return;w=new Worker(URL.createObjectURL(new Blob([e.data.motor])));w.onmessage=(m)=>parent.postMessage({correr:m.data},"*");w.onerror=(x)=>parent.postMessage({correr:{tipo:"mal",texto:x.message||"No pude correrlo."}},"*");w.postMessage(e.data.codigo)};
parent.postMessage({correr:{tipo:"listo"}},"*")</` + "script>";

  // Corre `codigo` y va llamando a alSalir({tipo, texto}). Devuelve {fin: promesa, frenar}.
  function js(codigo, alSalir) {
    const f = document.createElement("iframe");
    f.setAttribute("sandbox", "allow-scripts"); f.hidden = true; f.title = "";
    let terminar;
    const fin = new Promise((ok) => (terminar = ok));
    const cerrar = (como) => { removeEventListener("message", oir); clearTimeout(reloj); f.remove(); terminar(como); };
    const oir = (e) => {
      const x = e.source === f.contentWindow && e.data?.correr;
      if (!x) return;
      if (x.tipo === "listo") f.contentWindow.postMessage({ codigo, motor: `const MAX=${RENGLONES};(${adentro})()` }, "*");
      else if (x.tipo === "fin") cerrar(x.mal ? "mal" : "bien");
      else alSalir({ tipo: x.tipo, texto: String(x.texto).slice(0, 8000) });
    };
    addEventListener("message", oir);
    const reloj = setTimeout(() => cerrar("tiempo"), SEGUNDOS * 1000);
    f.srcdoc = MARCO;
    document.body.append(f);
    return { fin, frenar: () => cerrar("frenado") };
  }

  const sabe = (lengua) => /^(js|javascript|mjs|node)$/i.test(lengua || "");
  // La consola que aparece abajo del código. Los botones le hablan a la charla con el evento «correr».
  function consola(codigo, alPedir) {
    const salida = el("pre", { className: "consola-salida", tabIndex: 0, role: "log", "aria-label": "Lo que imprimió" }), estado = el("small", { className: "tenue", role: "status", textContent: "Corriendo…" }), pie = el("div", { className: "fila" });
    const bFrenar = boton("Frenar", () => corrida.frenar(), { ico: "frenar", clase: "btn chico" });
    const nodo = el("div", { className: "consola" }, el("div", { className: "consola-cab" }, estado, el("span", { className: "espacio" }), bFrenar, botonIcono("cerrar", "Cerrar", () => { corrida.frenar(); nodo.remove(); })), salida, pie);
    let todo = "", error = "";
    const t0 = performance.now(), corrida = js(codigo, ({ tipo, texto }) => {
      if (tipo === "mal") error = texto;
      todo += texto + "\n";
      salida.append(el("span", { className: tipo, textContent: texto + "\n" }));
      salida.scrollTop = salida.scrollHeight;
    });
    corrida.fin.then((como) => {
      bFrenar.remove();
      const seg = ((performance.now() - t0) / 1000).toLocaleString("es-UY", { maximumFractionDigits: 1 });
      estado.textContent = { bien: todo ? `Listo en ${seg} s` : "Corrió bien y no imprimió nada", mal: "Falló", tiempo: `Lo corté a los ${SEGUNDOS} segundos`, frenado: "Frenado" }[como];
      if (!nodo.isConnected || !(alPedir || nodo.closest(".hilo"))) return;
      const pedir = (texto) => alPedir ? alPedir(texto) : nodo.dispatchEvent(new CustomEvent("correr", { bubbles: true, detail: texto }));
      if (error) pie.append(boton("Que Timai lo arregle", () => pedir(`Corrí el código y falló:\n\n\`\`\`\n${error.slice(0, 1200)}\n\`\`\`\n\nArreglalo.`), { ico: "chispa", clase: "btn chico" }));
      else if (todo) pie.append(boton("Contáselo a Timai", () => pedir(`Corrí el código y dio esto:\n\n\`\`\`\n${todo.slice(0, 2500)}\n\`\`\`\n\n¿Está bien? Explicame el resultado.`), { ico: "chispa", clase: "btn chico" }));
    });
    return nodo;
  }
  return { js, sabe, consola };
})();
