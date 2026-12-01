// Aviso de cookies (informativo: el sitio no usa cookies). Se recuerda en el navegador.
(function () {
  var CLAVE = "timai-aviso-cookies";
  try { if (localStorage.getItem(CLAVE)) return; } catch (e) {}
  var d = document.createElement("div");
  d.className = "aviso-cookies";
  d.setAttribute("role", "region");
  d.setAttribute("aria-label", "Aviso de cookies");
  d.innerHTML = '<span>Este sitio no usa cookies de seguimiento. <a href="cookies.html">Más info</a></span>' +
    '<button type="button">Entendido</button>';
  d.querySelector("button").onclick = function () {
    try { localStorage.setItem(CLAVE, "1"); } catch (e) {}
    d.remove();
  };
  document.body.appendChild(d);
})();
