"use strict";
// Tema claro u oscuro. Se carga antes que nada para que la ventana no parpadee al abrir.
const Tema = (() => {
  const oscuro = matchMedia("(prefers-color-scheme: dark)");
  let elegido = "auto";
  try { elegido = localStorage.getItem("tema") || "auto"; } catch (e) {}
  const aplicar = () => { document.documentElement.dataset.tema = elegido === "auto" ? (oscuro.matches ? "oscuro" : "claro") : elegido; };
  oscuro.addEventListener("change", aplicar);
  aplicar();
  return {
    get elegido() { return elegido; },
    elegir(t) { elegido = t; try { localStorage.setItem("tema", t); } catch (e) {} aplicar(); },
  };
})();
