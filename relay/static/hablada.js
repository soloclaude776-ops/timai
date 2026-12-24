"use strict";
// Charla hablada: conversar de corrido con la carita. Escucha, contesta en voz alta y vuelve a escuchar, sin tocar nada.
// Lo que se dijo queda escrito en la charla. La usan la PC y el celular.

class Hablada {
  static abierta = null;
  static async abrir(hilo) {
    if (Hablada.abierta) return;
    if (!Voz.disponible || !("speechSynthesis" in window)) return aviso("Este navegador no puede hablar. Probá con Chrome, Edge o Safari.", "alerta");
    if (hilo.flujo) return aviso("Esperá a que termine de responder.", "alerta");
    Voz.activarHabla();
    Hablada.abierta = new Hablada(hilo);
    await Hablada.abierta.correr();
  }
  constructor(hilo) {
    this.hilo = hilo; this.viva = true; this.parada = false; this.antes = Voz.cfg.responder_hablando;
    Voz.cfg.responder_hablando = true;
    const cara = el("img", { src: "icono.svg?v=5", alt: "" });
    this.estado = el("p", { className: "hablada-estado", role: "status" });
    this.dicho = el("p", { className: "hablada-dicho" });
    this.toque = el("button", { type: "button", className: "hablada-cara", "aria-label": "Interrumpir o seguir hablando", onclick: () => this.tocar() }, cara);
    this.nodo = el("dialog", { className: "hablada", "aria-label": "Charla hablada" }, this.toque, this.estado, this.dicho,
      el("button", { type: "button", className: "btn", onclick: () => this.cerrar() }, icono("cerrar", 17), "Terminar"));
    this.nodo.addEventListener("cancel", (e) => { e.preventDefault(); this.cerrar(); });
    document.body.append(this.nodo);
    TimaiOjos.agregar(cara);
    this.nodo.showModal(); this.toque.focus();
    this.cambio = () => { if (!/^#\/?(chat|$)/.test(location.hash)) this.cerrar(); };
    addEventListener("hashchange", this.cambio);
    // Con la pantalla apagada no puede escuchar: pide que no se apague mientras charlan.
    navigator.wakeLock?.request("screen").then((w) => { if (this.viva) this.pantalla = w; else w.release(); }).catch(() => {});
  }
  poner(estado, texto) { this.nodo.dataset.estado = estado; this.estado.textContent = texto; }
  // Tocar la carita: si está hablando la corta y te escucha; si está en pausa, sigue.
  tocar() {
    if (Voz.hablando) Voz.callar();
    else if (this.parada) { this.parada = false; this.seguir?.(); }
  }
  pausa(texto) { this.parada = true; this.poner("pausa", texto); return new Promise((ok) => { this.seguir = ok; }); }
  async correr() {
    let callado = 0;
    while (this.viva) {
      this.poner("escuchando", "Te escucho");
      let t = "";
      try { t = await Voz.escuchar(); } catch (e) { if (this.viva) await this.pausa(`${e.message} Tocame para probar otra vez.`); continue; }
      if (!this.viva) break;
      if (!t) { if (++callado >= 2) { callado = 0; await this.pausa("Tocame cuando quieras seguir."); } continue; }
      callado = 0;
      this.dicho.textContent = `«${t}»`;
      if (/^(chau|adi[oó]s|nos vemos|termin[aá]|cort[aá])( timai| la charla)?[.!]*$/i.test(t.trim())) { await Voz.hablar("Chau."); break; }
      this.poner("pensando", "Pensando…");
      Voz.alHablar = () => { if (this.viva) this.poner("hablando", "Tocame para interrumpir"); };
      const x = await this.hilo.enviar(t, { voz: true, modo: "hablada" });
      Voz.alHablar = null;
      if (!this.viva) break;
      if (!x || x.t === "error") { await this.pausa(`${x?.texto || "No pude contestar."} Tocame para seguir.`); continue; }
      if (x.confirmar) await this.confirmar(x);
    }
    this.cerrar();
  }
  async confirmar(x) {
    this.poner("hablando", "Decime sí o no");
    await Voz.hablar(x.texto.split("\n\n").pop());
    if (!this.viva) return;
    this.poner("escuchando", "¿Sí o no?");
    const t = await Voz.escuchar().catch(() => ""), fila = $$(".msj .fila", this.hilo.lista).find((f) => f.responder && !$("button", f).disabled);
    if (this.viva && fila && (Voz.esSi(t) || Voz.esNo(t))) await fila.responder(Voz.esSi(t));
  }
  cerrar() {
    if (!this.viva) return;
    this.viva = false; Hablada.abierta = null; Voz.alHablar = null;
    Voz.callar(); Voz.soltarMicrofono();
    Voz.cfg.responder_hablando = this.antes;
    removeEventListener("hashchange", this.cambio);
    this.seguir?.(); this.pantalla?.release().catch(() => {});
    this.nodo.close(); this.nodo.remove();
  }
}
