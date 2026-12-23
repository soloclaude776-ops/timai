// «Mi cuenta» de timaitec.com. Es la única puerta de Timai: por acá entran también la PC y el celular, que vuelven con un código de un solo uso.
// No carga nada de Google: solo lleva a la página de Google y lee lo que trae al volver.
(function () {
  "use strict";
  var LOCAL = location.hostname === "127.0.0.1";  // prueba local con el relay en el puerto 8791
  var API = LOCAL ? "http://127.0.0.1:8791" : "https://timai.187-4-210-106.sslip.io";
  var APP = API + "/", AQUI = location.origin + "/cuenta";
  var NOMBRES = { tech: "Timai Tech", glasses: "Timai Glasses", module: "Timai Module", cam: "Timai Cam",
                  plug: "Timai Plug", sense: "Timai Sense", dry: "Timai Dry", button: "Timai Button" };
  function $(s) { return document.querySelector(s); }
  function leer(caja, k) { try { return caja.getItem(k); } catch (e) { return null; } }
  function poner(caja, k, v) { try { v ? caja.setItem(k, v) : caja.removeItem(k); } catch (e) {} }
  var token = leer(localStorage, "timai_token"), google = "", yo = null;
  function ponerToken(t) { token = t; poner(localStorage, "timai_token", t); }
  var avisar = new URLSearchParams(location.search).get("avisar");
  if (avisar && !NOMBRES[avisar]) avisar = null;

  async function api(ruta, cuerpo) {
    var op = { method: cuerpo ? "POST" : "GET", headers: {} };
    if (token) op.headers.Authorization = "Bearer " + token;
    if (cuerpo) { op.headers["Content-Type"] = "application/json"; op.body = JSON.stringify(cuerpo); }
    var r;
    try { r = await fetch(API + ruta, op); } catch (e) { throw new Error("No llego al servidor. ¿Hay internet?"); }
    var j = await r.json().catch(function () { return {}; });
    if (r.status === 401) { ponerToken(null); mostrarEntrar(""); throw new Error("Tu sesión venció. Entrá de nuevo."); }
    if (!r.ok) throw new Error(typeof j.detail === "string" ? j.detail : "No se pudo. Probá de nuevo.");
    return j;
  }

  // ---------------------------------------------------------------- claves de un solo uso
  function b64(b) { return btoa(String.fromCharCode.apply(null, new Uint8Array(b))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, ""); }
  function azar() { return b64(crypto.getRandomValues(new Uint8Array(32))); }
  async function huella(t) { return b64(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(t))); }
  function limpiarBarra() { history.replaceState(null, "", location.pathname + location.search); }

  // Viene de la PC (#pc=8765&reto=…&estado=…) o del celular (#celular=1&…). Solo números y huellas: nunca una dirección.
  function leerPedido() {
    var r = new URLSearchParams(location.hash.slice(1)), puerto = Number(r.get("pc")), cel = r.get("celular") === "1";
    if (!cel && (!Number.isInteger(puerto) || puerto < 1024 || puerto > 65535)) return null;
    if (!/^[\w-]{43}$/.test(r.get("reto") || "") || !/^[\w-]{22,43}$/.test(r.get("estado") || "")) return null;
    limpiarBarra();
    var p = { para: cel ? "celular" : "pc", puerto: puerto, reto: r.get("reto"), estado: r.get("estado"), google: r.get("google") === "1", hasta: Date.now() + 600000 };
    poner(sessionStorage, "timai_pedido", JSON.stringify(p));
    return p;
  }
  function pedidoGuardado() {
    var p = JSON.parse(leer(sessionStorage, "timai_pedido") || "null");
    return p && Date.now() < p.hasta ? p : null;
  }
  async function seguirPedido(p) {
    var r = await api("/api/pc/codigo", { reto: p.reto, para: p.para });
    poner(sessionStorage, "timai_pedido", null); pedido = null;
    var vuelta = new URLSearchParams({ codigo: r.codigo, estado: p.estado });
    if (p.para === "celular") return location.assign(APP + "?" + vuelta);
    $("#c-codigo").textContent = r.codigo.slice(0, 3) + " " + r.codigo.slice(3);
    $("#c-si").hidden = true; $("#c-vuelta").hidden = false;
    location.assign("http://127.0.0.1:" + p.puerto + "/entrar/vuelta?" + vuelta);   // navegando: los navegadores no dejan otra forma
  }

  // ---------------------------------------------------------------- Google
  async function irAGoogle(para) {
    var g = { secreto: azar(), estado: azar(), para: para, hasta: Date.now() + 600000 };
    poner(sessionStorage, "timai_google", JSON.stringify(g));
    location.assign("https://accounts.google.com/o/oauth2/v2/auth?" + new URLSearchParams({
      client_id: google, redirect_uri: AQUI, response_type: "id_token", scope: "openid email profile",
      nonce: await huella(g.secreto), state: g.estado, prompt: "select_account" }));
  }
  function volverDeGoogle() {
    var r = new URLSearchParams(location.hash.slice(1));
    if (!r.has("state")) return null;
    limpiarBarra();                                  // lo que trae Google sale de la barra y del historial
    var g = JSON.parse(leer(sessionStorage, "timai_google") || "null");
    poner(sessionStorage, "timai_google", null);
    if (!g || g.estado !== r.get("state") || Date.now() > g.hasta) throw new Error("Pasó mucho tiempo. Tocá «Continuar con Google» de nuevo.");
    if (!r.get("id_token")) throw new Error("No se completó la entrada con Google. Probá de nuevo.");
    return { para: g.para, datos: { id_token: r.get("id_token"), secreto: g.secreto } };
  }

  // ---------------------------------------------------------------- pantallas
  function ver(cual) { ["entrar", "panel", "seguir"].forEach(function (x) { $("#c-" + x).hidden = x !== cual; }); }
  function decir(texto, mal) { var e = $("#f-entrar .estado"); e.className = "estado" + (mal ? " error" : ""); e.textContent = texto || ""; }
  function mostrarEntrar(msg, mal) {
    ver("entrar"); $("#c-nueva").hidden = true;
    if (avisar && !msg) msg = "Entrá o creá tu cuenta y te anotamos para " + NOMBRES[avisar] + ".";
    decir(msg, mal);
    if (pedido) $("#c-para").textContent = pedido.para === "pc" ? "Entrá y seguís en Timai Desktop, en tu PC." : "Entrá y seguís en Timai, en tu celular.";
  }
  function pintarAvisos(lista) {
    document.querySelectorAll(".c-prod").forEach(function (t) {
      var si = lista.indexOf(t.dataset.prod) >= 0, b = t.querySelector(".c-aviso");
      t.classList.toggle("anotado", si);
      b.textContent = si ? "✓ Te avisamos" : "Avisame cuando salga";
      b.setAttribute("aria-pressed", si ? "true" : "false");
    });
  }
  async function cargarPanel() {
    yo = await api("/api/cuenta");
    if (pedido) {
      if (pedido.para === "celular") return seguirPedido(pedido);
      $("#c-quien").textContent = yo.cuenta.email; $("#c-si").hidden = false; $("#c-vuelta").hidden = true;
      return ver("seguir");
    }
    var c = yo.cuenta, eq = yo.equipos || [], con = yo.entra_con || { clave: true, google: false };
    $("#c-email").textContent = c.email;
    $("#c-estado").textContent = c.estado === "beta" ? "Beta gratis" : c.estado === "activo" ? "Al día" : "Suscripción vencida";
    $("#c-equipos").textContent = eq.length ? "Tus PCs: " + eq.map(function (e) { return e.nombre + (e.conectado ? " (conectada)" : ""); }).join(", ")
      : "Todavía no usaste Timai en ninguna PC. Instalá la app y entrá con esta misma cuenta.";
    $("#c-unir").hidden = !google || con.google;
    $("#c-con").textContent = con.google && con.clave ? "Entrás con Google o con tu contraseña." : con.google ? "Entrás con Google." : "Entrás con tu contraseña.";
    $("#f-clave").vieja.closest("label").hidden = !con.clave;
    $("#f-clave").querySelector("button").textContent = con.clave ? "Cambiar la contraseña" : "Poner una contraseña";
    $("#c-clave-google").hidden = con.clave;
    $("#c-borrar").hidden = c.es_admin;
    ver("panel");
    var lista = (await api("/api/cuenta/avisos")).productos || [];
    if (avisar && lista.indexOf(avisar) < 0) {
      var p = avisar; avisar = null;
      lista = (await api("/api/cuenta/avisos", { producto: p, activo: true })).productos;
      var t = document.querySelector('.c-prod[data-prod="' + p + '"]');
      if (t) t.scrollIntoView({ block: "center", behavior: "smooth" });
    }
    pintarAvisos(lista);
  }
  // Hace algo con un botón apagado y muestra cómo salió al lado.
  function con(boton, donde, fn) {
    return async function (e) {
      if (e) e.preventDefault();
      boton.disabled = true; donde.className = "estado"; donde.textContent = "";
      try { var t = await fn(); if (t) donde.textContent = t; } catch (x) { donde.className = "estado error"; donde.textContent = x.message; }
      boton.disabled = false;
    };
  }

  // ---------------------------------------------------------------- entrar
  var f = $("#f-entrar"), estado = f.querySelector(".estado");
  async function entrar(crear) {
    var email = f.email.value.trim();
    if (!f.email.checkValidity() || !email) throw new Error("Escribí un email válido.");
    if (!f.clave.value) throw new Error("Escribí tu contraseña.");
    estado.textContent = "Entrando…";
    try {
      var j = await api("/api/entrar", { email: email, clave: f.clave.value, preguntar: !crear });
      ponerToken(j.token); f.clave.value = ""; estado.textContent = "";
      await cargarPanel();
    } catch (e) {
      if (e.message !== "NUEVA") throw e;
      estado.textContent = ""; $("#c-nueva-email").textContent = email; $("#c-nueva").hidden = false; $("#c-crear").focus();
    }
  }
  f.addEventListener("submit", con(f.querySelector("button[type=submit]"), estado, function () { $("#c-nueva").hidden = true; return entrar(false); }));
  $("#c-crear").addEventListener("click", con($("#c-crear"), estado, function () { $("#c-nueva").hidden = true; return entrar(true); }));
  $("#c-corregir").addEventListener("click", function () { $("#c-nueva").hidden = true; f.email.focus(); });
  $("#c-ver").addEventListener("change", function (e) { f.clave.type = e.target.checked ? "text" : "password"; });
  $("#c-google").addEventListener("click", function () { irAGoogle("entrar"); });
  $("#c-olvide").addEventListener("click", function () { $("#c-ayuda").hidden = !$("#c-ayuda").hidden; });

  // ---------------------------------------------------------------- seguir en la PC
  $("#c-si").addEventListener("click", con($("#c-si"), $("#c-seguir .estado"), function () { return seguirPedido(pedido); }));
  $("#c-otra").addEventListener("click", function () { ponerToken(null); mostrarEntrar(""); });

  // ---------------------------------------------------------------- mi cuenta
  function salir() {
    if (token) fetch(API + "/api/logout", { method: "POST", headers: { Authorization: "Bearer " + token } }).catch(function () {});
    ponerToken(null); mostrarEntrar("");
  }
  $("#c-salir").addEventListener("click", salir);
  $("#c-abrir").href = APP + "#entrar=1";   // la app pide su propio código: así la llave de la cuenta nunca viaja en un enlace
  $("#c-unir").addEventListener("click", function () { irAGoogle("unir"); });
  $("#c-clave-google").addEventListener("click", function () { poner(sessionStorage, "timai_nueva", $("#f-clave").nueva.value); irAGoogle("clave"); });
  var fc = $("#f-clave");
  fc.addEventListener("submit", con(fc.querySelector("button"), fc.querySelector(".estado"), async function () {
    if (!yo.entra_con.clave) { if (fc.nueva.value.length < 8) throw new Error("Poné 8 letras o más."); return $("#c-clave-google").click(); }
    await api("/api/cuenta/clave", { clave: fc.vieja.value, nueva: fc.nueva.value });
    fc.reset(); return "Listo. En las otras PCs y celulares vas a tener que entrar de nuevo.";
  }));
  var ec = $("#c-gestion .estado");
  $("#c-cerrar").addEventListener("click", con($("#c-cerrar"), ec, async function () {
    if (!confirm("¿Cerrar tu sesión en las demás PCs y celulares?")) return;
    await api("/api/sesiones/cerrar", {}); await cargarPanel(); return "Listo, quedó abierta solo acá.";
  }));
  $("#c-datos").addEventListener("click", con($("#c-datos"), ec, async function () {
    var d = await api("/api/cuenta/datos"), a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([JSON.stringify(d, null, 2)], { type: "application/json" })); a.download = "mis-datos-timai.json"; a.click();
    return "Listo, quedó en Descargas.";
  }));
  async function borrar(prueba) {
    await api("/api/cuenta/borrar", prueba);
    ponerToken(null); mostrarEntrar("Tu cuenta y tus datos se borraron.");
  }
  var fb = $("#f-borrar");
  $("#c-borrar").addEventListener("click", function () { fb.hidden = !fb.hidden; fb.clave.closest("label").hidden = !yo.entra_con.clave; });
  fb.addEventListener("submit", con(fb.querySelector("button"), fb.querySelector(".estado"), function () {
    if (!confirm("¿Borrar tu cuenta para siempre? No se puede recuperar.")) return;
    return yo.entra_con.clave ? borrar({ clave: fb.clave.value }) : irAGoogle("borrar");
  }));
  document.querySelectorAll(".c-prod .c-aviso").forEach(function (b) {
    b.addEventListener("click", async function () {
      var t = b.closest(".c-prod"), activo = !t.classList.contains("anotado");
      b.disabled = true;
      try { pintarAvisos((await api("/api/cuenta/avisos", { producto: t.dataset.prod, activo: activo })).productos); } catch (e) { ec.textContent = e.message; }
      b.disabled = false;
    });
  });

  // ---------------------------------------------------------------- arranque
  var vieneDeGoogle = null, error = "", pedido = leerPedido() || pedidoGuardado();
  try { vieneDeGoogle = volverDeGoogle(); } catch (e) { error = e.message; }
  (async function () {
    try { google = (await api("/api/entrar/opciones")).google || ""; } catch (e) {}
    $("#c-con-google").hidden = !google; $("#c-ayuda-google").hidden = !google;
    try {
      if (vieneDeGoogle) {
        var g = vieneDeGoogle;
        if (g.para === "entrar") {
          var j = await api("/api/google", g.datos);
          ponerToken(j.token);
        } else if (g.para === "unir") { await api("/api/google/unir", g.datos); }
        else if (g.para === "borrar") return await borrar(g.datos);
        else if (g.para === "clave") {
          var nueva = leer(sessionStorage, "timai_nueva"); poner(sessionStorage, "timai_nueva", null);
          await api("/api/cuenta/clave", Object.assign({ nueva: nueva }, g.datos));
        }
      } else if (!token && pedido && pedido.google && google && !error) return irAGoogle("entrar");
      if (token) await cargarPanel(); else mostrarEntrar(error, !!error);
    } catch (e) {
      if (token) { await cargarPanel().catch(function () { mostrarEntrar(e.message, true); }); ec.className = "estado error"; ec.textContent = e.message; }
      else mostrarEntrar(e.message, true);
    }
  })();
})();
