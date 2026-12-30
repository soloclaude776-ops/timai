"use strict";
// Voz de Timai: escuchar (el servidor de Timai o el navegador) y hablar (las voces del sistema). La usan la PC y el celular.
//
// - Voz.escuchar()             una frase → texto
// - Voz.hablar(texto, entero)  lee en voz alta (un resumen, o el texto entero); Voz.callar() lo corta
// - Voz.enVivo()               habla mientras la respuesta se va escribiendo
// - Voz.manosLibres(true)      escucha siempre y reacciona cuando decís la palabra clave («Timai…»)

const Voz = (() => {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  const cfg = { motor: "auto", servidor: false, responder_hablando: true, palabra_clave: "timai", nombre: "", velocidad: 1, seguir: true };
  let hablando = false, alHablar = null, alSonar = null, soltar = null;   // soltar(): deja de escuchar ya mismo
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
  let vozElegida = null, turno = 0, cortar = () => {};
  const diciendo = new Set();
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
    let t = Mate.limpiar(texto || "", true)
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
  // En trozos largos que terminan en un punto: entre trozo y trozo la voz hace un hueco, así que cuantos menos, mejor.
  // El primero es corto para empezar a hablar enseguida.
  function enTrozos(t, primero = true) {
    const r = [];
    for (const f of t.match(/[^.!?…]+[.!?…]*\s*|\S+/g) || []) {
      const tope = primero && r.length < 2 ? 140 : 420;
      if (r.length && r[r.length - 1].length + f.length <= tope) r[r.length - 1] += f;
      else r.push(...(f.length > 440 ? f.match(/.{1,400}(\s|$)|\S{400,}/g) : [f]));
    }
    return r.filter((x) => /[\p{L}\p{N}]/u.test(x));
  }
  const quieto = () => { hablando = false; alEstado(fondoActivo ? "esperando" : "apagado"); };

  // La cola: siempre hay un trozo sonando y el siguiente ya pedido, así no se queda esperando a internet en el medio.
  function cola() {
    const mio = ++turno, faltan = [];
    let sonando = 0, cerrada = false, avisar;
    const fin = new Promise((ok) => (avisar = ok));
    speechSynthesis.cancel();
    hablando = true; alEstado("hablando"); alHablar?.();
    const vivo = () => mio === turno;
    function empujar() {
      while (vivo() && sonando < 2 && faltan.length) {
        const frase = faltan.shift(), u = new SpeechSynthesisUtterance(frase);
        diciendo.add(u);   // sin esto el navegador a veces lo olvida y nunca avisa que terminó
        if (vozElegida) { u.voice = vozElegida; u.lang = vozElegida.lang; } else u.lang = "es-AR";
        u.rate = Number(cfg.velocidad) || 1;
        let reloj = 0;
        const listo = () => { if (!diciendo.delete(u)) return; clearTimeout(reloj); sonando--; empujar(); };
        const vigilar = (ms) => { clearTimeout(reloj); reloj = setTimeout(() => { if (vivo() && diciendo.has(u)) { speechSynthesis.cancel(); listo(); } }, ms); };
        u.onstart = () => { despierta = performance.now(); alSonar?.(); vigilar(5000 + frase.length * 130 / u.rate); };
        u.onend = u.onerror = listo;
        sonando++;
        if (sonando === 1) vigilar(12000 + frase.length * 130);   // si la voz se cuelga, sigue con lo que queda
        speechSynthesis.speak(u);
      }
      if (!vivo()) avisar(false);
      else if (cerrada && !sonando && !faltan.length) avisar(true);
    }
    cortar = () => avisar(false);
    return {
      vivo,
      decir(t) { faltan.push(...t); empujar(); },
      async cerrar() {
        cerrada = true; empujar();
        if (await fin && vivo()) { quieto(); await new Promise((ok) => setTimeout(ok, 250)); }
      },
    };
  }
  async function hablar(texto, entero = false) {
    if (!("speechSynthesis" in window) || !texto) return;
    const c = cola();
    c.decir(enTrozos(paraVoz(texto, entero)));
    await c.cerrar();
  }
  // Habla mientras la respuesta se va escribiendo. `sigue` recibe todo lo escrito hasta ahora; `fin`, el texto terminado.
  function enVivo(tope = 600) {
    let hasta = 0, dichas = 0, c = null, basta = false;
    const decir = (t) => {
      const limpio = paraVoz(t, true);
      if (!/[\p{L}\p{N}]/u.test(limpio)) return;
      c = c || cola();
      if (!c.vivo()) { basta = true; return; }
      c.decir(enTrozos(limpio, !dichas));
      dichas += limpio.length;
      if (dichas > tope) { basta = true; c.decir(["El resto te lo dejé escrito."]); }
    };
    // Hasta dónde se puede leer sin cortar una frase, un bloque de código ni una marca «[accion:…]».
    function corte(t) {
      let limite = t.length;
      const vallas = [...t.matchAll(/^```/gm)];
      if (vallas.length % 2) limite = vallas.at(-1).index;
      const marca = t.lastIndexOf("[", limite);
      if (marca > t.lastIndexOf("]", limite) && limite - marca < 420) limite = marca;
      const trozo = t.slice(0, limite), m = [...trozo.matchAll(/[.!?…:](?=\s)|\n/g)].at(-1);
      return m ? m.index + 1 : 0;
    }
    return {
      sigue(t) {
        if (basta || !("speechSynthesis" in window)) return;
        const h = hasta + corte(t.slice(hasta));
        if (h - hasta < (dichas ? 120 : 25)) return;
        const parte = t.slice(hasta, h);
        hasta = h; decir(parte);
      },
      get empezo() { return !!c; },
      async fin(t) {
        if (!basta && t.length > hasta) decir(t.slice(hasta));
        if (c) await c.cerrar();
      },
    };
  }
  // La primera vez, la voz natural tarda unos dos segundos en conectarse. Se la despierta sin sonido mientras la persona habla.
  let despierta = -1e9;
  function calentar() {
    if (hablando || !/natural|online/i.test(vozElegida?.name || "") || performance.now() - despierta < 45000) return;
    despierta = performance.now();
    const u = new SpeechSynthesisUtterance("a");
    u.voice = vozElegida; u.lang = vozElegida.lang; u.volume = 0;
    speechSynthesis.speak(u);
  }
  function callar() { turno++; cortar(); if ("speechSynthesis" in window) speechSynthesis.cancel(); diciendo.clear(); quieto(); }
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
      soltar = () => { if (!listo) { listo = true; ok(""); } try { r.abort(); } catch (e) {} };
      r.start();
    });
  }

  // Graba hasta que dejás de hablar y lo pasa a texto en el servidor.
  async function escucharServidor(segundosMax = 25) {
    const flujo = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
    let ctx, grabador, hubVoz = false, dejar = false;
    soltar = () => { dejar = true; };
    const trozos = [];
    try {
      ctx = new AudioContext();
      const analizador = ctx.createAnalyser();
      analizador.fftSize = 1024;
      ctx.createMediaStreamSource(flujo).connect(analizador);
      const datos = new Uint8Array(analizador.fftSize), tipo = ["audio/webm;codecs=opus", "audio/mp4"].find((t) => MediaRecorder.isTypeSupported(t));
      grabador = new MediaRecorder(flujo, tipo ? { mimeType: tipo, audioBitsPerSecond: 32000 } : {});
      grabador.ondataavailable = (e) => e.data.size && trozos.push(e.data);
      const terminado = new Promise((ok) => (grabador.onstop = ok));
      grabador.start(250);
      const inicio = performance.now();
      let ruido = 3, ultimoSonido = inicio, seguidos = 0;
      await new Promise((ok) => {
        // Con setInterval y no con cada dibujo: si la ventana está tapada, tiene que seguir escuchando.
        const reloj = setInterval(() => {
          analizador.getByteTimeDomainData(datos);
          let suma = 0;
          for (const v of datos) suma += (v - 128) ** 2;
          const rms = Math.sqrt(suma / datos.length), ahora = performance.now();
          // Se acomoda al ruido de cada lugar: un ventilador no cuenta como voz.
          const fuerte = rms > Math.max(2.2, ruido * 2.2);
          if (!fuerte) ruido += (Math.min(rms, 8) - ruido) * 0.08;
          seguidos = fuerte ? seguidos + 1 : 0;
          if (seguidos >= 3) hubVoz = true;
          if (fuerte) ultimoSonido = ahora;
          const silencio = ahora - ultimoSonido;
          if (dejar || (hubVoz && silencio > 800) || (!hubVoz && ahora - inicio > 6000) || ahora - inicio > segundosMax * 1000) { clearInterval(reloj); ok(); }
        }, 40);
      });
      grabador.stop();
      await terminado;
    } finally {
      flujo.getTracks().forEach((t) => t.stop());
      ctx?.close();
    }
    if (!hubVoz || dejar) return "";
    alEstado("pensando");
    const audio = new Blob(trozos, { type: grabador.mimeType || "audio/webm" });
    const j = await api("/api/voz/transcribir", { method: "POST", headers: { "Content-Type": audio.type }, body: audio });
    if (j.ok === false) throw new Error(j.error || "No pude entender el audio.");
    return j.texto;
  }

  async function escuchar() {
    pausarFondo();
    alEstado("escuchando");
    calentar();
    try {
      const conServidor = cfg.motor === "groq" || (cfg.motor !== "navegador" && cfg.servidor && navigator.mediaDevices && window.MediaRecorder);
      if (!conServidor) return await escucharNavegador(15);
      try { return await escucharServidor(); } catch (e) {
        if (e.name === "NotAllowedError" || e.name === "NotFoundError") throw new Error(errorVoz(e.name === "NotFoundError" ? "audio-capture" : "not-allowed"));
        if (!SR || cfg.motor === "groq") throw e;
        cfg.servidor = false; setTimeout(() => (cfg.servidor = true), 120000);   // por un rato, con la del navegador
        throw new Error("No te pude escuchar bien. Decímelo de nuevo.");
      }
    } finally {
      soltar = null;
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
    hablar, enVivo, callar, calentar, activarHabla, escuchar, manosLibres,
    soltarMicrofono() { soltar?.(); },
    set alHablar(fn) { alHablar = fn; },
    set alSonar(fn) { alSonar = fn; },   // cuando de verdad se empieza a oír
    alOrden(fn) { alOrden = fn; },
    alEstado(fn) { alEstado = fn; },
    alError(fn) { alError = fn; },
    // Solo respuestas cortas y claras: con esto se cancela o se empieza una impresión.
    esSi: (t) => /^(si+|dale|ok|okey|de una|confirmo|hacelo|sacala|obvio|claro)\b/.test(sinTildes(t || "").trim()) && !/\bno\b/.test(sinTildes(t)) && t.trim().split(/\s+/).length <= 4,
    esNo: (t) => /^(no|nop|cancela|deja|para|todavia no|ahora no)\b/.test(sinTildes(t || "").trim()),
  };
})();
