// El movimiento de timaitec.com: una luz que sigue al mouse, tarjetas que se inclinan, fotos con profundidad y secciones que aparecen al bajar.
// Si la persona pidió menos movimiento, no hace nada. En el celular solo aparecen las secciones.
(function () {
  if (!window.matchMedia || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  var raiz = document.documentElement, mouse = matchMedia("(hover: hover) and (pointer: fine)").matches;
  var todos = function (s) { return [].slice.call(document.querySelectorAll(s)); };

  // Lo que está más abajo aparece cuando llegás. Lo que ya se ve no se toca, así la página nunca parpadea.
  if ("IntersectionObserver" in window) {
    var ver = new IntersectionObserver(function (l) {
      if (!l.some(function (e) { return e.isIntersecting; })) return;
      // también las que se pasaron de largo bajando rápido
      todos(".aparece:not(.ya)").forEach(function (e) { if (e.getBoundingClientRect().top < innerHeight * 0.95) { e.classList.add("ya"); ver.unobserve(e); } });
    }, { rootMargin: "0px 0px -8% 0px" });
    todos("main .titulo, main .prod, main .funcion, main .precio, main figure, main .cifras > div, main .nodo, main .pregunta, main .bajada").forEach(function (e) {
      if (e.getBoundingClientRect().top < innerHeight * 0.95) return;
      var h = [].indexOf.call(e.parentNode.children, e);
      e.style.setProperty("--espera", Math.min(h % 3, 2) * 70 + "ms");
      e.classList.add("aparece"); ver.observe(e);
    });
  }
  if (!mouse) return;

  // La luz del fondo
  var luz = document.createElement("div");
  luz.className = "luz-mouse"; luz.setAttribute("aria-hidden", "true"); document.body.appendChild(luz);
  var x = innerWidth * 0.7, y = innerHeight * 0.3, lx = x, ly = y, hondo = todos(".hero-tec-foto, .hero-foto, .portada figure").filter(function (f) { return !f.closest("a"); }), px = 0, py = 0, anda = 0;
  function cuadro() {
    lx += (x - lx) * 0.1; ly += (y - ly) * 0.1;
    var a = (x / innerWidth - 0.5) * 2, b = (y / innerHeight - 0.5) * 2;
    px += (a - px) * 0.07; py += (b - py) * 0.07;
    luz.style.transform = "translate3d(" + lx + "px," + ly + "px,0)";
    if (scrollY < innerHeight) hondo.forEach(function (f) { f.style.transform = "perspective(1100px) rotateY(" + px * 3.2 + "deg) rotateX(" + -py * 2.4 + "deg) translate3d(" + px * 8 + "px," + py * 6 + "px,0)"; });
    anda = Math.abs(x - lx) + Math.abs(y - ly) + (Math.abs(a - px) + Math.abs(b - py)) * 100 > 0.6 ? requestAnimationFrame(cuadro) : 0;
  }
  addEventListener("pointermove", function (e) {
    if (e.pointerType === "touch") return;
    x = e.clientX; y = e.clientY; raiz.classList.add("con-mouse");
    if (!anda) anda = requestAnimationFrame(cuadro);
  }, { passive: true });
  document.addEventListener("pointerleave", function () { raiz.classList.remove("con-mouse"); });

  // Las tarjetas miran al mouse y se iluminan donde está
  todos(".prod, .funcion, .galeria figure, .precio").forEach(function (t) {
    var pide = 0, ev = null, ancha = t.classList.contains("precio") ? 0 : t.classList.contains("grande") ? 2.5 : 5;
    t.classList.add("inclina");
    t.addEventListener("pointermove", function (e) {
      ev = e;
      if (!pide) pide = requestAnimationFrame(function () {
        pide = 0; var r = t.getBoundingClientRect(), a = (ev.clientX - r.left) / r.width, b = (ev.clientY - r.top) / r.height;
        t.style.setProperty("--mx", a * 100 + "%"); t.style.setProperty("--my", b * 100 + "%");
        t.style.setProperty("--gx", (0.5 - b) * ancha + "deg"); t.style.setProperty("--gy", (a - 0.5) * ancha + "deg");
      });
    }, { passive: true });
    t.addEventListener("pointerleave", function () { t.style.setProperty("--gx", "0deg"); t.style.setProperty("--gy", "0deg"); });
  });

  // Los botones grandes se acercan un poquito
  todos(".boton.principal").forEach(function (b) {
    b.addEventListener("pointermove", function (e) { var r = b.getBoundingClientRect(); b.style.translate = (e.clientX - r.left - r.width / 2) * 0.12 + "px " + (e.clientY - r.top - r.height / 2) * 0.2 + "px"; }, { passive: true });
    b.addEventListener("pointerleave", function () { b.style.translate = ""; });
  });
})();
