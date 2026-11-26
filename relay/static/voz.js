"use strict";
// Voz en el celular: escuchar una frase (reconocimiento del navegador) y responder hablando.
const Voz = (() => {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  let alEstado = () => {};
  let activo = false; // se activa la primera vez que usás el micrófono: desde ahí Timai también habla los avisos
  const sinTildes = (t) => t.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

  let voz = null;
  function elegirVoz() {
    const voces = speechSynthesis.getVoices().filter((v) => v.lang.toLowerCase().startsWith("es"));
    const p = (v) => (v.lang.toLowerCase() === "es-ar" ? 50 : /es-(uy|cl|mx|us|419)/i.test(v.lang) ? 30 : 10) + (/natural|online|neural|google/i.test(v.name) ? 20 : 0);
    voz = voces.sort((a, b) => p(b) - p(a))[0] || null;
  }
  if ("speechSynthesis" in window) { elegirVoz(); speechSynthesis.onvoiceschanged = elegirVoz; }

  function paraVoz(t) {
    t = (t || "").replace(/^PIEZA_EN_CAMA: |^FILAMENTO: /, "").replace(/[«»"]/g, "").replace(/(\d+)\s*°C?/g, "$1 grados")
      .replace(/(\d+)%/g, "$1 por ciento").replace(/\.gcode\.3mf|\.3mf/g, "").replace(/_/g, " ").replace(/·/g, ",");
    const l = t.split("\n").map((x) => x.replace(/^[•\-]\s*/, "").trim()).filter(Boolean);
    t = l.length > 6 ? l.slice(0, 6).join(". ") + `. Y ${l.length - 6} más.` : l.join(". ");
    return t.slice(0, 400);
  }

  function hablar(texto) {
    return new Promise((ok) => {
      if (!("speechSynthesis" in window) || !texto) return ok();
      speechSynthesis.cancel();
      const u = new SpeechSynthesisUtterance(paraVoz(texto));
      if (voz) { u.voice = voz; u.lang = voz.lang; } else u.lang = "es-AR";
      alEstado("hablando");
      u.onend = u.onerror = () => { alEstado("apagado"); setTimeout(ok, 200); };
      speechSynthesis.speak(u);
    });
  }

  // En iPhone hay que "destrabar" la voz dentro de un toque del usuario.
  function activarHabla() {
    activo = true;
    if ("speechSynthesis" in window) { const u = new SpeechSynthesisUtterance(" "); u.volume = 0; speechSynthesis.speak(u); }
  }

  function escuchar(segundos = 8) {
    return new Promise((ok, mal) => {
      if (!SR) return mal(new Error("Este navegador no reconoce voz. En Android usá Chrome; en iPhone, Safari actualizado."));
      const r = new SR();
      r.lang = "es-AR"; r.interimResults = false; r.maxAlternatives = 1;
      let listo = false;
      const corte = setTimeout(() => { try { r.stop(); } catch (e) {} }, segundos * 1000);
      alEstado("escuchando");
      const fin = (f) => { if (listo) return; listo = true; clearTimeout(corte); alEstado("apagado"); f(); };
      r.onresult = (ev) => fin(() => ok(ev.results[0][0].transcript.trim()));
      r.onerror = (ev) => fin(() => (ev.error === "no-speech" ? ok("") :
        mal(new Error(ev.error === "not-allowed" ? "Permití el micrófono para esta página." : `Error de voz: ${ev.error}`))));
      r.onend = () => fin(() => ok(""));
      r.start();
    });
  }

  return {
    hablar, escuchar, activarHabla,
    get activo() { return activo; },
    alEstado(fn) { alEstado = fn; },
    esSi: (t) => /^(si+|dale|ok|okey|de una|confirmo|hacelo|sacala|obvio|claro)\b/i.test(sinTildes(t || "").trim()),
  };
})();
