"use strict";
// Voz de Timai: escuchar (navegador o Whisper de Groq) y hablar (las voces del sistema). La usan la PC y el celular.
//
// - Voz.escuchar()             una frase → texto
// - Voz.hablar(texto, entero)  lee en voz alta (un resumen, o el texto entero); Voz.callar() lo corta
// - Voz.manosLibres(true)      escucha siempre y reacciona cuando decís la palabra clave («Timai…»)

const Voz = (() => {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  const cfg = { motor: "navegador", responder_hablando: true, palabra_clave: "timai", nombre: "", velocidad: 1.05, seguir: true };
  let hablando = false;
  let reconocedorFondo = null;
  let fondoActivo = false;
  let ocupado = false;          // atendiendo una orden: el fondo no dispara
  let sigueHasta = 0;           // después de contestar, unos segundos en los que no hace falta decir «Timai»
  let alOrden = null;           // callback(texto) cuando se dice la palabra clave + orden
  let alEstado = () => {};      // callback(estado) para la interfaz: "apagado" | "esperando" | "escuchando" | "pensando" | "hablando"

  const sinTildes = (t) => t.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

  function patronClave() {
    const base = sinTildes(cfg.palabra_clave || "timai").replace(/[^a-z]/g, "");
    // Variantes con las que el reconocedor suele escribir «Timai».
    const variantes = new Set([base, "timai", "timay", "tim ai", "tim ay", "ti mai", "taimai", "timei", "timaí", "tima i"]);
    return new RegExp(`\\b(oye |che |hola )?(${[...variantes].map((v) => v.replace(/ /g, "\\s*")).join("|")})\\b[,.!¡¿?\\s]*`, "i");
  }

  // ------------------------------------------------------------------ hablar
  let vozElegida = null, turno = 0, diciendo = null;
  const voces = () => ("speechSynthesis" in window ? speechSynthesis.getVoices().filter((v) => v.lang.toLowerCase().startsWith("es")) : []);
  function elegirVoz() {
    const puntaje = (v) => {
      let p = 0;
      const l = v.lang.toLowerCase();
      if (l === "es-ar") p += 50; else if (["es-uy", "es-cl"].includes(l)) p += 40;
      else if (["es-mx", "es-us", "es-419", "es-co"].includes(l)) p += 30; else p += 10;
      if (/natural|online|neural/i.test(v.name)) p += 25;
      return p;
    };
    vozElegida = voces().find((v) => v.name === cfg.nombre) || voces().sort((a, b) => puntaje(b) - puntaje(a))[0] || null;
  }
  if ("speechSynthesis" in window) {
    elegirVoz();
    speechSynthesis.onvoiceschanged = elegirVoz;
  }

  function paraVoz(texto, entero) {
    let t = (texto || "")
      .replace(/```(visual|html|svg)[\s\S]*?(```|$)/g, " Te lo dejé en la pantalla. ")
      .replace(/```[\s\S]*?(```|$)/g, " Te dejé el código en la pantalla. ")
      .replace(/\[([^\]]+)\]\([^)]*\)/g, "$1")
      .replace(/https?:\/\/\S+/g, "")
      .replace(/^#{1,6}\s+|[*`|]|^[-:| ]+$/gm, "")
      .replace(/^PIEZA_EN_CAMA: |^FILAMENTO: /, "")
      .replace(/[«»"]/g, "")
      .replace(/(\d+)\s*°C?/g, "$1 grados")
      .replace(/(\d+)%/g, "$1 por ciento")
      .replace(/\.gcode\.3mf|\.3mf/g, "")
      .replace(/[_]/g, " ")
      .replace(/·/g, ",")
      .replace(/\(.*?\)/g, "");
    const lineas = t.split("\n").map((l) => l.replace(/^[•\-]\s*/, "").trim()).filter(Boolean);
    const juntas = (l) => l.map((x) => (/[.:;!?…]$/.test(x) ? x : x + ".")).join(" ");
    if (entero) return juntas(lineas);
    t = lineas.length > 6 ? `${juntas(lineas.slice(0, 6))} Y ${lineas.length - 6} más.` : juntas(lineas);
    return t.length > 400 ? t.slice(0, 400) + "…" : t;
  }
  // De a frases: las voces de internet se cortan solas con textos largos.
  function enFrases(t) {
    const r = [];
    for (const f of t.match(/[^.!?…]+[.!?…]*\s*|\S+/g) || []) {
      if (r.length && r[r.length - 1].length + f.length < 200) r[r.length - 1] += f;
      else r.push(...(f.length > 240 ? f.match(/.{1,220}(\s|$)|\S{220,}/g) : [f]));
    }
    return r;
  }
  const quieto = () => { hablando = false; alEstado(fondoActivo ? "esperando" : "apagado"); };
  async function hablar(texto, entero = false) {
    if (!("speechSynthesis" in window) || !texto) return;
    const mio = ++turno;
    speechSynthesis.cancel();
    hablando = true; alEstado("hablando");
    for (const frase of enFrases(paraVoz(texto, entero))) {
      await new Promise((ok) => {
        const u = diciendo = new SpeechSynthesisUtterance(frase);
        if (vozElegida) { u.voice = vozElegida; u.lang = vozElegida.lang; } else u.lang = "es-AR";
        u.rate = Number(cfg.velocidad) || 1.05;
        u.onend = u.onerror = ok;
        speechSynthesis.speak(u);
      });
      if (mio !== turno) return;   // lo callaron, o empezó a decir otra cosa
    }
    quieto();
    await new Promise((ok) => setTimeout(ok, 250));
  }
  function callar() { turno++; if ("speechSynthesis" in window) speechSynthesis.cancel(); quieto(); }
  // El iPhone solo deja hablar si la primera vez fue adentro de un toque: esto lo habilita sin que se oiga nada.
  function activarHabla() {
    if (!("speechSynthesis" in window)) return;
    const u = new SpeechSynthesisUtterance(" ");
    u.volume = 0;
    speechSynthesis.speak(u);
  }

  // ------------------------------------------------------------------ escuchar una frase
  function escucharNavegador(segundos = 8) {
    return new Promise((ok, mal) => {
      if (!SR) return mal(new Error("Este navegador no entiende la voz. Probá con Chrome, Edge o Safari."));
      const r = new SR();
      r.lang = "es-AR"; r.interimResults = false; r.maxAlternatives = 1; r.continuous = false;
      let listo = false;
      const corte = setTimeout(() => { try { r.stop(); } catch (e) {} }, segundos * 1000);
      r.onresult = (ev) => { listo = true; clearTimeout(corte); ok(ev.results[0][0].transcript.trim()); };
      r.onerror = (ev) => { clearTimeout(corte); if (!listo) { listo = true; ev.error === "no-speech" ? ok("") : mal(new Error(errorVoz(ev.error))); } };
      r.onend = () => { clearTimeout(corte); if (!listo) ok(""); };
      r.start();
    });
  }

  async function escucharGroq(segundosMax = 9) {
    const flujo = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
    const ctx = new AudioContext();
    const fuente = ctx.createMediaStreamSource(flujo);
    const analizador = ctx.createAnalyser();
    analizador.fftSize = 1024;
    fuente.connect(analizador);
    const datos = new Uint8Array(analizador.fftSize);
    const grabador = new MediaRecorder(flujo, { mimeType: MediaRecorder.isTypeSupported("audio/webm;codecs=opus") ? "audio/webm;codecs=opus" : "" });
    const trozos = [];
    grabador.ondataavailable = (e) => e.data.size && trozos.push(e.data);
    const terminado = new Promise((ok) => (grabador.onstop = ok));
    grabador.start(250);
    const inicio = performance.now();
    let hubVoz = false, ultimoSonido = performance.now();
    await new Promise((ok) => {
      const mirar = () => {
        analizador.getByteTimeDomainData(datos);
        let suma = 0;
        for (const v of datos) suma += (v - 128) ** 2;
        const rms = Math.sqrt(suma / datos.length);
        const ahora = performance.now();
        if (rms > 6) { hubVoz = true; ultimoSonido = ahora; }
        const silencio = ahora - ultimoSonido;
        if ((hubVoz && silencio > 1200) || (!hubVoz && ahora - inicio > 5000) || ahora - inicio > segundosMax * 1000) return ok();
        requestAnimationFrame(mirar);
      };
      mirar();
    });
    grabador.stop();
    await terminado;
    flujo.getTracks().forEach((t) => t.stop());
    ctx.close();
    if (!hubVoz) return "";
    const audio = new Blob(trozos, { type: grabador.mimeType || "audio/webm" });
    const r = await fetch("/api/voz/transcribir", { method: "POST", headers: { "Content-Type": audio.type }, body: audio });
    const j = await r.json();
    if (!j.ok) throw new Error(j.error || "No pude transcribir.");
    return j.texto;
  }

  async function escuchar() {
    pausarFondo();
    alEstado("escuchando");
    try {
      return cfg.motor === "groq" ? await escucharGroq() : await escucharNavegador();
    } finally {
      alEstado(fondoActivo ? "esperando" : "apagado");
      reanudarFondo();
    }
  }

  // ------------------------------------------------------------------ manos libres
  function errorVoz(codigo) {
    return {
      "not-allowed": "No tengo permiso para usar el micrófono. Permitilo en el candado de la barra de la ventana.",
      "audio-capture": "No encuentro un micrófono conectado.",
      network: "El reconocimiento de voz del navegador necesita internet.",
      "service-not-allowed": "El reconocimiento de voz no está disponible acá.",
    }[codigo] || `Error de voz: ${codigo}`;
  }

  let sinRed = 0;
  function crearFondo() {
    const r = new SR();
    r.lang = "es-AR"; r.continuous = true; r.interimResults = false;
    r.onresult = async (ev) => {
      sinRed = 0;
      if (hablando || ocupado) return;
      const frase = ev.results[ev.results.length - 1][0].transcript.trim();
      const m = sinTildes(frase).match(patronClave());
      if (!m && performance.now() > sigueHasta) return;
      // Lo que viene después de «Timai» en la misma frase es la orden.
      const resto = m ? frase.slice(m.index + m[0].length).trim() : frase;
      ocupado = true;
      try { await alOrden?.(resto); } finally {
        ocupado = false;
        if (cfg.seguir && fondoActivo) { sigueHasta = performance.now() + 7000; alEstado("siguiendo"); setTimeout(() => { if (fondoActivo && !ocupado && !hablando) alEstado("esperando"); }, 7000); }
      }
    };
    r.onerror = (ev) => {
      if (["not-allowed", "service-not-allowed", "audio-capture"].includes(ev.error)) {
        fondoActivo = false; alEstado("apagado");
        alError?.(errorVoz(ev.error));
      } else if (ev.error === "network" && ++sinRed >= 3) { sinRed = 0; manosLibres(false); alError?.("Apagué manos libres: no hay conexión para entender la voz. Prendelo de nuevo cuando vuelva internet."); }
    };
    r.onend = () => { if (fondoActivo && !pausado) setTimeout(() => { try { r.start(); } catch (e) {} }, 300); };
    return r;
  }
  let pausado = false;
  let alError = null;
  function pausarFondo() { if (reconocedorFondo && fondoActivo) { pausado = true; try { reconocedorFondo.abort(); } catch (e) {} } }
  function reanudarFondo() { if (reconocedorFondo && fondoActivo && pausado) { pausado = false; try { reconocedorFondo.start(); } catch (e) {} } }

  function manosLibres(activar) {
    if (activar && !SR) { alError?.("Este navegador no puede escuchar siempre. Usá la ventana de Timai Desktop (Edge)."); return false; }
    fondoActivo = activar;
    if (activar) {
      reconocedorFondo = reconocedorFondo || crearFondo();
      pausado = false;
      try { reconocedorFondo.start(); } catch (e) {}
      alEstado("esperando");
    } else {
      if (reconocedorFondo) try { reconocedorFondo.abort(); } catch (e) {}
      alEstado("apagado");
    }
    return activar;
  }

  return {
    config(c) { Object.assign(cfg, c || {}); elegirVoz(); },
    get cfg() { return cfg; },
    get activo() { return fondoActivo; },
    get hablando() { return hablando; },
    get voces() { return voces(); },
    disponible: !!SR || !!navigator.mediaDevices,
    hablar, callar, activarHabla, escuchar, manosLibres,
    alOrden(fn) { alOrden = fn; },
    alEstado(fn) { alEstado = fn; },
    alError(fn) { alError = fn; },
    // Solo respuestas cortas y claras: con esto se cancela o se empieza una impresión.
    esSi: (t) => /^(si+|dale|ok|okey|de una|confirmo|hacelo|sacala|obvio|claro)\b/.test(sinTildes(t || "").trim()) && !/\bno\b/.test(sinTildes(t)) && t.trim().split(/\s+/).length <= 4,
    esNo: (t) => /^(no|nop|cancela|deja|para|todavia no|ahora no)\b/.test(sinTildes(t || "").trim()),
  };
})();
