"use strict";
// Logo vivo de Timai: convierte cada <img data-vivo src="icono.svg"> en la carita animada.
// Los ojos siguen el puntero, parpadean y cada tanto cambian de personalidad.
// Los íconos estáticos (favicon, ícono de la app) no se tocan.
(() => {
  const NS = "http://www.w3.org/2000/svg";
  const BASE = [{ cx: 190, cy: 236 }, { cx: 322, cy: 236 }];
  // Personalidades: forma de cada ojo (ancho, alto, desplazamiento vertical) y si sigue el puntero.
  const ANIMOS = {
    normal:    { ojos: [[60, 124, 0], [60, 124, 0]], mira: 1 },
    feliz:     { ojos: [[72, 38, -12], [72, 38, -12]], mira: 0.6 },
    sorpresa:  { ojos: [[80, 142, -4], [80, 142, -4]], mira: 0.4 },
    guino:     { ojos: [[60, 124, 0], [74, 14, 18]], mira: 0.8 },
    curioso:   { ojos: [[52, 98, 8], [68, 136, -6]], mira: 1 },
    picaro:    { ojos: [[68, 56, 14], [68, 56, 14]], mira: 1.2 },
    dormido:   { ojos: [[72, 12, 34], [72, 12, 34]], mira: 0 },
  };
  const SORTEO = ["feliz", "sorpresa", "guino", "curioso", "picaro", "dormido", "feliz", "curioso"];
  const quieto = matchMedia("(prefers-reduced-motion: reduce)").matches;

  const logos = [];
  let puntero = null;           // {x, y} en pantalla
  let ultimoMovimiento = 0;

  function crear(img) {
    const svg = document.createElementNS(NS, "svg");
    svg.setAttribute("viewBox", "0 0 512 512");
    svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", img.alt || "Timai");
    svg.setAttribute("class", (img.getAttribute("class") || "") + " logo-vivo");
    for (const a of ["width", "height", "style"]) if (img.getAttribute(a)) svg.setAttribute(a, img.getAttribute(a));
    const r = (x, y, w, h, rx, fill) => {
      const e = document.createElementNS(NS, "rect");
      Object.entries({ x, y, width: w, height: h, rx, fill }).forEach(([k, v]) => e.setAttribute(k, v));
      svg.append(e);
      return e;
    };
    r(10, 10, 492, 492, 150, "#0f766e");
    r(61, 92, 390, 288, 82, "#051a18");
    const ojos = BASE.map(() => r(0, 0, 0, 0, 0, "#5eead4"));
    img.replaceWith(svg);
    const estado = {
      svg, ojos,
      act: BASE.map(() => ({ w: 60, h: 124, dy: 0, gx: 0, gy: 0 })),
      animo: "normal", animoHasta: 0,
      proxAnimo: performance.now() + 4000 + Math.random() * 6000,
      proxParpadeo: performance.now() + 1500 + Math.random() * 3000, parpadeo: -1,
      proxMirada: 0, mirada: [0, 0],
    };
    svg.addEventListener("pointerenter", () => cambiar(estado, Math.random() < 0.5 ? "sorpresa" : "feliz", 1600));
    svg.addEventListener("click", () => cambiar(estado, "feliz", 2000));
    logos.push(estado);
  }

  function cambiar(e, animo, duracion) {
    e.animo = animo;
    e.animoHasta = performance.now() + duracion;
  }

  addEventListener("pointermove", (ev) => { puntero = { x: ev.clientX, y: ev.clientY }; ultimoMovimiento = performance.now(); }, { passive: true });

  function cuadro(t) {
    for (let i = logos.length - 1; i >= 0; i--) if (!logos[i].svg.isConnected) logos.splice(i, 1);
    for (const e of logos) {
      const caja = e.svg.getBoundingClientRect();
      if (caja.bottom < 0 || caja.top > innerHeight) continue;       // fuera de pantalla: no gasta
      // personalidad: cada tanto cambia sola
      if (e.animo !== "normal" && t > e.animoHasta) e.animo = "normal";
      if (!quieto && t > e.proxAnimo) {
        cambiar(e, SORTEO[Math.floor(Math.random() * SORTEO.length)], 2500 + Math.random() * 2500);
        e.proxAnimo = t + 8000 + Math.random() * 8000;
      }
      const animo = ANIMOS[e.animo];
      // mirada: al puntero si se movió hace poco; si no, vistazos al azar
      let gx, gy;
      if (puntero && t - ultimoMovimiento < 4000) {
        const cx = caja.left + caja.width / 2, cy = caja.top + caja.height / 2;
        const dx = puntero.x - cx, dy = puntero.y - cy, d = Math.hypot(dx, dy) || 1;
        const f = Math.min(1, d / 260);
        gx = (dx / d) * f; gy = (dy / d) * f;
      } else {
        if (t > e.proxMirada) {
          e.mirada = Math.random() < 0.35 ? [0, 0] : [Math.random() * 2 - 1, Math.random() * 1.4 - 0.7];
          e.proxMirada = t + 1400 + Math.random() * 2600;
        }
        [gx, gy] = e.mirada;
      }
      if (quieto) { gx = 0; gy = 0; }
      // parpadeo
      if (!quieto && t > e.proxParpadeo && e.animo !== "dormido") {
        e.parpadeo = t;
        e.proxParpadeo = t + 2200 + Math.random() * 4200 + (Math.random() < 0.2 ? -1800 : 0);
      }
      const fase = (t - e.parpadeo) / 150;
      const cierre = fase >= 0 && fase < 1 ? Math.max(0.08, Math.abs(Math.cos(fase * Math.PI))) : 1;
      e.ojos.forEach((ojo, i) => {
        const [w, h, dy] = animo.ojos[i];
        const a = e.act[i];
        const suave = quieto ? 1 : 0.18;
        a.w += (w - a.w) * suave;
        a.h += (h * cierre - a.h) * (cierre < 1 ? 0.6 : suave);
        a.dy += (dy - a.dy) * suave;
        a.gx += (gx * 42 * animo.mira - a.gx) * 0.2;
        a.gy += (gy * 30 * animo.mira - a.gy) * 0.2;
        const cx = BASE[i].cx + a.gx, cy = BASE[i].cy + a.dy + a.gy;
        const hh = Math.max(8, a.h);
        ojo.setAttribute("x", (cx - a.w / 2).toFixed(1));
        ojo.setAttribute("y", (cy - hh / 2).toFixed(1));
        ojo.setAttribute("width", a.w.toFixed(1));
        ojo.setAttribute("height", hh.toFixed(1));
        ojo.setAttribute("rx", (Math.min(a.w, hh) / 2).toFixed(1));
      });
    }
    requestAnimationFrame(cuadro);
  }

  function iniciar() {
    document.querySelectorAll("img[data-vivo]").forEach(crear);
    requestAnimationFrame(cuadro);
  }
  window.TimaiOjos = { iniciar, agregar: crear };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", iniciar);
  else iniciar();
})();
