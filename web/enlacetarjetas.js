"use strict";
// Un mazo entero adentro de un enlace: https://timaitec.com/tarjetas-para-estudiar#t=… Lo que va después del # no se le manda al servidor.
// Lo usan Repaso (repaso.js) y la web, que se lleva una copia de este archivo.
const EnlaceTarjetas = (() => {
  const TOPE = 200, PAGINA = "https://timaitec.com/tarjetas-para-estudiar";
  const pasar = async (bytes, por) => new Uint8Array(await new Response(new Blob([bytes]).stream().pipeThrough(por)).arrayBuffer());
  const aTexto = (b) => btoa(Array.from(b, (x) => String.fromCharCode(x)).join("")).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  const aBytes = (t) => Uint8Array.from(atob(t.replace(/-/g, "+").replace(/_/g, "/")), (c) => c.charCodeAt(0));
  const plano = (t) => t.replace(/\s+/g, " ").trim();
  return {
    TOPE, PAGINA, LARGO: 7500,
    /** (nombre, [[pregunta, respuesta]]) → "#t=…" */
    async armar(nombre, T) {
      const b = new TextEncoder().encode(`${plano(nombre)}\n${T.map(([p, r]) => `${plano(p)}\t${plano(r)}`).join("\n")}`);
      return typeof CompressionStream === "undefined" ? `#t=0${aTexto(b)}` : `#t=1${aTexto(await pasar(b, new CompressionStream("deflate-raw")))}`;
    },
    /** "…#t=…" → { nombre, T }, o null si no es un enlace de tarjetas. Si llegó cortado, tira un error. */
    async abrir(h) {
      const m = /#t=([01])([\w-]{1,16000})$/.exec(h.trim()); if (!m) return null;
      let b = aBytes(m[2]);
      if (m[1] === "1") {   // se lee de a poco: un enlace tramposo no puede inflarse sin límite
        const l = new Blob([b]).stream().pipeThrough(new DecompressionStream("deflate-raw")).getReader(), partes = []; let n = 0;
        for (;;) { const { done, value } = await l.read(); if (done) break; n += value.length; if (n > 200000) { l.cancel(); throw new Error("grande"); } partes.push(value); }
        b = new Uint8Array(await new Blob(partes).arrayBuffer());
      }
      const [nombre, ...resto] = new TextDecoder().decode(b).split("\n"), T = [];
      for (const x of resto.slice(0, TOPE)) { const [p, r] = x.split("\t"); if (p?.trim() && r?.trim()) T.push([p.slice(0, 300), r.slice(0, 600)]); }
      return T.length ? { nombre: nombre.slice(0, 60), T } : null;
    },
  };
})();
