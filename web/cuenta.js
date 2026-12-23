// «Mi cuenta» de timaitec.com: entra con la cuenta de Timai (relay) y maneja la lista de espera.
(function () {
  var LOCAL = location.hostname === "127.0.0.1";  // prueba local con el relay en el puerto 8799
  var API = LOCAL ? "http://127.0.0.1:8799" : "https://timai.187-4-210-106.sslip.io";
  var APP = API + "/";
  var NOMBRES = { tech: "Timai Tech", glasses: "Timai Glasses", module: "Timai Module", cam: "Timai Cam",
                  plug: "Timai Plug", sense: "Timai Sense", dry: "Timai Dry", button: "Timai Button" };
  function $(s) { return document.querySelector(s); }
  function leerToken() { try { return localStorage.getItem("timai_token"); } catch (e) { return null; } }
  function ponerToken(t) { try { t ? localStorage.setItem("timai_token", t) : localStorage.removeItem("timai_token"); } catch (e) {} }
  var token = leerToken();
  var pedido = new URLSearchParams(location.search).get("avisar");
  if (pedido && !NOMBRES[pedido]) pedido = null;

  function api(ruta, cuerpo) {
    var op = { method: cuerpo ? "POST" : "GET", headers: {} };
    if (token) op.headers.Authorization = "Bearer " + token;
    if (cuerpo) { op.headers["Content-Type"] = "application/json"; op.body = JSON.stringify(cuerpo); }
    return fetch(API + ruta, op).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (j) {
        if (r.status === 401) { salir(true); throw new Error("Tu sesión venció. Entrá de nuevo."); }
        if (!r.ok) throw new Error(typeof j.detail === "string" ? j.detail : "No se pudo. Probá de nuevo.");
        return j;
      });
    });
  }

  function mostrarEntrar(msg) {
    $("#c-panel").hidden = true; $("#c-entrar").hidden = false;
    var e = $("#f-entrar .estado");
    if (pedido && !msg) msg = "Entrá o creá tu cuenta y te anotamos para " + NOMBRES[pedido] + ".";
    e.className = "estado"; e.textContent = msg || "";
  }

  function pintarAvisos(lista) {
    document.querySelectorAll(".c-prod").forEach(function (t) {
      var si = lista.indexOf(t.dataset.prod) >= 0;
      t.classList.toggle("anotado", si);
      var b = t.querySelector(".c-aviso");
      b.textContent = si ? "✓ Te avisamos" : "Avisame cuando salga";
      b.setAttribute("aria-pressed", si ? "true" : "false");
    });
  }

  function cargarPanel() {
    return Promise.all([api("/api/cuenta"), api("/api/cuenta/avisos")]).then(function (r) {
      var c = r[0].cuenta, eq = r[0].equipos || [];
      $("#c-email").textContent = c.email;
      $("#c-estado").textContent = c.estado === "beta" ? "Beta gratis" : c.estado === "activo" ? "Al día" : "Suscripción vencida";
      $("#c-abrir").href = APP + "#token=" + encodeURIComponent(token);
      $("#c-equipos").textContent = eq.length
        ? "Tus PCs: " + eq.map(function (e) { return e.nombre + (e.conectado ? " (conectada)" : ""); }).join(", ")
        : "Todavía no vinculaste ninguna PC. Instalá la app y entrá con esta misma cuenta.";
      $("#c-entrar").hidden = true; $("#c-panel").hidden = false;
      var lista = r[1].productos || [];
      if (pedido && lista.indexOf(pedido) < 0) {
        var p = pedido; pedido = null;
        return api("/api/cuenta/avisos", { producto: p, activo: true }).then(function (j) {
          pintarAvisos(j.productos);
          var t = document.querySelector('.c-prod[data-prod="' + p + '"]');
          if (t) t.scrollIntoView({ block: "center", behavior: "smooth" });
        });
      }
      pintarAvisos(lista);
    });
  }

  function salir(silencio) {
    if (token && !silencio) fetch(API + "/api/logout", { method: "POST", headers: { Authorization: "Bearer " + token } }).catch(function () {});
    token = null; ponerToken(null); mostrarEntrar("");
  }

  $("#f-entrar").addEventListener("submit", function (e) {
    e.preventDefault();
    var f = e.target, est = f.querySelector(".estado"), b = f.querySelector("button");
    est.className = "estado";
    if (!f.email.checkValidity() || !f.email.value) { est.className = "estado error"; est.textContent = "Escribí un email válido."; return; }
    if (f.clave.value.length < 6) { est.className = "estado error"; est.textContent = "La contraseña tiene que tener al menos 6 caracteres."; return; }
    b.disabled = true; est.textContent = "Entrando… (la primera vez puede tardar unos segundos)";
    api("/api/entrar", { email: f.email.value.trim(), clave: f.clave.value }).then(function (j) {
      token = j.token; ponerToken(token); f.clave.value = ""; est.textContent = "";
      return cargarPanel();
    }).catch(function (err) { est.className = "estado error"; est.textContent = err.message; })
      .then(function () { b.disabled = false; });
  });

  $("#c-salir").addEventListener("click", function () { salir(false); });

  document.querySelectorAll(".c-prod .c-aviso").forEach(function (b) {
    b.addEventListener("click", function () {
      var t = b.closest(".c-prod"), activo = !t.classList.contains("anotado");
      b.disabled = true;
      api("/api/cuenta/avisos", { producto: t.dataset.prod, activo: activo })
        .then(function (j) { pintarAvisos(j.productos); })
        .catch(function (err) { alert(err.message); })
        .then(function () { b.disabled = false; });
    });
  });

  if (token) cargarPanel().catch(function (err) { mostrarEntrar(err.message); });
  else mostrarEntrar("");
})();
