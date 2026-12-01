// Ojos de Timai sobre la foto real de Timai Tech: se dibujan en la pantalla plana y siguen el puntero.
// Uso: <figure class="ojos-foto" data-pantalla="izq,arriba,ancho,alto" (en % de la foto)> <img …> </figure>
(function () {
  var NS = "http://www.w3.org/2000/svg";
  var quieto = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
  // ancho, alto, giro de cada ojo (como la carita de la app)
  var ANIMOS = {
    normal: [[36, 92, 0], [36, 92, 0]],
    feliz: [[44, 30, -10], [44, 30, -10]],
    sorpresa: [[46, 104, 0], [46, 104, 0]],
    guino: [[36, 92, 0], [44, 12, 14]],
    curioso: [[32, 72, 6], [40, 100, -5]]
  };

  function crear(fig) {
    var p = (fig.getAttribute("data-pantalla") || "34,28.4,33.5,39.9").split(",").map(Number);
    var svg = document.createElementNS(NS, "svg");
    svg.setAttribute("viewBox", "0 0 392 351");
    svg.setAttribute("aria-hidden", "true");
    svg.style.cssText = "position:absolute;left:" + p[0] + "%;top:" + p[1] + "%;width:" + p[2] + "%;height:" + p[3] +
      "%;pointer-events:none;mix-blend-mode:screen;overflow:visible";
    svg.innerHTML =
      '<defs><filter id="brillo" x="-60%" y="-60%" width="220%" height="220%">' +
      '<feGaussianBlur stdDeviation="9" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>' +
      '<radialGradient id="luz" cx="50%" cy="50%" r="60%"><stop offset="0" stop-color="#2dd4bf" stop-opacity=".10"/><stop offset="1" stop-color="#2dd4bf" stop-opacity="0"/></radialGradient></defs>' +
      '<rect width="392" height="351" fill="url(#luz)"/>' +
      '<g filter="url(#brillo)" fill="#7af0d0"><rect class="o1"/><rect class="o2"/></g>';
    fig.appendChild(svg);
    var ojos = [svg.querySelector(".o1"), svg.querySelector(".o2")];
    var mira = { x: 0, y: 0 }, actual = { x: 0, y: 0 }, animo = "normal", parpado = 1;

    function dibujar() {
      actual.x += (mira.x - actual.x) * 0.12;
      actual.y += (mira.y - actual.y) * 0.12;
      var forma = ANIMOS[animo];
      [140, 252].forEach(function (cx, i) {
        var f = forma[i], w = f[0], h = Math.max(8, f[1] * parpado);
        var x = cx + actual.x * 26, y = 175 + actual.y * 20;
        var o = ojos[i];
        o.setAttribute("x", x - w / 2); o.setAttribute("y", y - h / 2);
        o.setAttribute("width", w); o.setAttribute("height", h);
        o.setAttribute("rx", Math.min(w, h) / 2);
        o.setAttribute("transform", "rotate(" + f[2] + " " + x + " " + y + ")");
      });
      if (!quieto) requestAnimationFrame(dibujar);
    }

    window.addEventListener("pointermove", function (e) {
      var r = svg.getBoundingClientRect();
      var dx = (e.clientX - (r.left + r.width / 2)) / (window.innerWidth / 2);
      var dy = (e.clientY - (r.top + r.height / 2)) / (window.innerHeight / 2);
      mira.x = Math.max(-1, Math.min(1, dx));
      mira.y = Math.max(-1, Math.min(1, dy));
      if (quieto) dibujar();
    });
    fig.addEventListener("pointerenter", function () { animo = "sorpresa"; });
    fig.addEventListener("pointerleave", function () { animo = "normal"; });
    fig.addEventListener("click", function () { animo = "feliz"; setTimeout(function () { animo = "normal"; }, 1600); });

    if (!quieto) {
      (function pestanear() {
        setTimeout(function () {
          parpado = 0.1; setTimeout(function () { parpado = 1; pestanear(); }, 130);
        }, 2500 + Math.random() * 3500);
      })();
      setInterval(function () {
        if (animo !== "normal") return;
        var otros = ["guino", "curioso", "feliz"];
        animo = otros[Math.floor(Math.random() * otros.length)];
        setTimeout(function () { animo = "normal"; }, 1400);
      }, 9000);
    }
    dibujar();
  }

  document.querySelectorAll(".ojos-foto").forEach(crear);
})();
