// Direcciones limpias: si alguien entra por un link viejo (/tech.html), la barra muestra /tech
(function () {
  if (/\.html$/.test(location.pathname) && history.replaceState) {
    var limpio = location.pathname.replace(/(^|\/)index\.html$/, "$1").replace(/\.html$/, "");
    history.replaceState(null, "", limpio + location.search + location.hash);
  }
})();

// Quien llega desde Instagram viene a ver el robot: se lo mostramos primero
(function () {
  var b = document.getElementById("despertalo"), ig = /[?&]utm_source=(ig|instagram)\b/.test(location.search);
  try { ig = ig || /(^|\.)instagram\.com$/.test(new URL(document.referrer).hostname); } catch (e) {}
  if (b && ig) { b.parentNode.insertBefore(b, b.parentNode.firstChild); b.classList.add("primero"); }
})();

// Cookies de timaitec.com: pide consentimiento y, solo si lo aceptan, cuenta la visita.
// timai_consent = "si" | "no" (necesaria, recuerda la elección)   timai_vid = id al azar del visitante (analítica)
(function () {
  var RELAY = "https://timai.5-189-168-144.sslip.io/api/visita";
  var ANIO = 60 * 60 * 24 * 395;

  function leer(n) {
    var m = document.cookie.match(new RegExp("(?:^|; )" + n + "=([^;]*)"));
    return m ? decodeURIComponent(m[1]) : "";
  }
  function poner(n, v, seg) {
    document.cookie = n + "=" + encodeURIComponent(v) + "; Max-Age=" + seg + "; Path=/; SameSite=Lax" +
      (location.protocol === "https:" ? "; Secure" : "");
  }
  function idNuevo() {
    try { return crypto.randomUUID(); } catch (e) {}
    return Date.now().toString(36) + "-" + Math.random().toString(36).slice(2, 12);
  }

  function contar() {
    var vid = leer("timai_vid") || idNuevo();
    poner("timai_vid", vid, ANIO);  // se renueva en cada visita
    var q = new URLSearchParams(location.search);
    var camp = [q.get("utm_source"), q.get("utm_campaign")].filter(Boolean).join(" / ");
    var ref = "";
    try { if (document.referrer && new URL(document.referrer).host !== location.host) ref = new URL(document.referrer).host; } catch (e) {}
    var zona = "";
    try { zona = Intl.DateTimeFormat().resolvedOptions().timeZone || ""; } catch (e) {}
    var datos = JSON.stringify({
      v: vid, p: location.pathname.replace(/\.html$/, "") || "/", r: ref, z: zona,
      i: navigator.language || "", s: screen.width + "x" + screen.height, c: camp
    });
    try {
      if (!navigator.sendBeacon || !navigator.sendBeacon(RELAY, new Blob([datos], { type: "text/plain" })))
        fetch(RELAY, { method: "POST", body: datos, keepalive: true, mode: "no-cors" });
    } catch (e) {}
  }

  function borrarAnalitica() { poner("timai_vid", "", 0); }

  function mostrar() {
    var viejo = document.querySelector(".aviso-cookies");
    if (viejo) viejo.remove();
    var d = document.createElement("div");
    d.className = "aviso-cookies";
    d.setAttribute("role", "dialog");
    d.setAttribute("aria-label", "Cookies");
    d.innerHTML = '<span>¿Nos dejás contar tu visita? Usamos cookies de analítica: qué páginas se miran y desde qué zona. ' +
      'Nada de publicidad. <a href="/cookies">Más info</a></span>' +
      '<div class="aviso-botones"><button type="button" class="no">Rechazar</button><button type="button" class="si">Aceptar</button></div>';
    d.querySelector(".si").onclick = function () { poner("timai_consent", "si", ANIO); d.remove(); contar(); };
    d.querySelector(".no").onclick = function () { poner("timai_consent", "no", ANIO); borrarAnalitica(); d.remove(); };
    document.body.appendChild(d);
  }

  var eleccion = leer("timai_consent");
  if (eleccion === "si") contar();
  else if (eleccion !== "no") mostrar();

  // enlace «Configurar cookies» del pie
  document.addEventListener("click", function (e) {
    var a = e.target.closest && e.target.closest("[data-cookies]");
    if (a) { e.preventDefault(); mostrar(); }
  });
})();

// Buzón de ideas (/ideas)
(function () {
  var f = document.getElementById("form-idea");
  if (!f) return;
  var estado = f.querySelector(".estado"), boton = f.querySelector("button");
  f.addEventListener("submit", function (e) {
    e.preventDefault();
    var idea = f.idea.value.trim();
    estado.className = "estado";
    if (idea.length < 5) { estado.className = "estado error"; estado.textContent = "Escribí tu idea (al menos unas palabras)."; f.idea.focus(); return; }
    if (f.email.value && !f.email.checkValidity()) { estado.className = "estado error"; estado.textContent = "Revisá el email, o dejalo vacío."; f.email.focus(); return; }
    boton.disabled = true; estado.textContent = "Mandando…";
    fetch("https://timai.5-189-168-144.sslip.io/api/idea", {
      method: "POST", headers: { "Content-Type": "text/plain" },
      body: JSON.stringify({ tema: f.tema.value, idea: idea, nombre: f.nombre.value.trim(), email: f.email.value.trim(),
        web: f.web.value, pagina: document.referrer && new URL(document.referrer).host === location.host ? new URL(document.referrer).pathname : "" })
    }).then(function (r) {
      if (!r.ok) throw new Error(r.status === 429 ? "Mandaste varias ideas seguidas. Probá de nuevo en unos minutos." : "No se pudo mandar.");
      f.reset(); estado.textContent = "¡Gracias! Tu idea nos llegó.";
    }).catch(function (err) {
      estado.className = "estado error";
      estado.textContent = (err && err.message && err.message.indexOf("seguidas") > 0 ? err.message : "No se pudo mandar. Probá de nuevo en un rato.");
    }).then(function () { boton.disabled = false; });
  });
})();
