"use strict";
const $ = (s) => document.querySelector(s);
const el = (tag, props = {}, ...hijos) => { const n = Object.assign(document.createElement(tag), props); for (const h of hijos) if (h != null) n.append(h); return n; };
let token = null;
try { token = localStorage.getItem("token"); } catch (e) {}
let datos = null;

async function api(ruta, opciones = {}) {
  const r = await fetch(ruta, { ...opciones, headers: { ...(opciones.headers || {}), Authorization: `Bearer ${token}`, "Content-Type": "application/json" } });
  const j = await r.json().catch(() => ({}));
  if (r.status === 401) { pedirEntrar("Tu sesión venció. Entrá de nuevo."); throw new Error("Tu sesión venció."); }
  if (!r.ok) throw Object.assign(new Error(typeof j.detail === "string" ? j.detail : "No se pudo. Probá de nuevo."), { codigo: r.status });
  return j;
}

// ---------------------------------------------------------------- entrar
function pedirEntrar(msg = "") {
  token = null;
  try { localStorage.removeItem("token"); } catch (e) {}
  $("#panel").hidden = $("#salir").hidden = true; $("#entrar").hidden = false;
  $("#e-error").textContent = msg; $("#e-email").focus();
}
$("#f-entrar").onsubmit = async (ev) => {
  ev.preventDefault();
  const b = $("#f-entrar .btn"); b.disabled = true; $("#e-error").textContent = "";
  try {
    const r = await fetch("/api/login", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ email: $("#e-email").value, clave: $("#e-clave").value }) });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(typeof j.detail === "string" ? j.detail : "Muchos intentos seguidos. Esperá un minuto.");
    token = j.token; $("#e-clave").value = "";
    try { localStorage.setItem("token", token); } catch (e) {}
    await cargar();
  } catch (e) { $("#e-error").textContent = e.message; }
  b.disabled = false;
};
$("#salir").onclick = async () => { try { await api("/api/logout", { method: "POST" }); } catch (e) {} pedirEntrar(); };
function aviso(t, n = "ok") { const a = el("div", { className: `aviso ${n}`, textContent: t }); $("#avisos").append(a); setTimeout(() => a.remove(), 4000); }

const fecha = (ts) => (ts ? new Date(ts * 1000).toLocaleDateString("es-AR") : "—");
function sumarDias(iso, dias) {
  const hoy = new Date(); hoy.setHours(0, 0, 0, 0);
  let base = iso ? new Date(iso + "T00:00:00") : hoy;
  if (base < hoy) base = hoy;
  base.setDate(base.getDate() + dias);
  return base.toISOString().slice(0, 10);
}

function pintar() {
  const a = datos.ajustes;
  $("#modo-actual").textContent = a.modo === "pago" ? "Modo pago" : "Beta gratis";
  $("#b-beta").className = "btn" + (a.modo === "beta" ? " primario" : "");
  $("#b-pago").className = "btn" + (a.modo === "pago" ? " primario" : "");
  $("#modo-explica").textContent = a.modo === "pago"
    ? "Solo usan la app quienes tienen el pago al día. Al resto les aparece la pantalla para transferir y mandar el comprobante por WhatsApp. A 3 días del vencimiento se les avisa solo."
    : "Todos los usuarios registrados usan todo gratis. Podés ir marcando pagos igual: cuenta desde que pases a modo pago.";
  $("#a-precio").value = a.precio; $("#a-moneda").value = a.moneda; $("#a-datos").value = a.datos_bancarios; $("#a-whatsapp").value = a.whatsapp;
  pintarUsuarios();
}

function pintarUsuarios() {
  const filtro = $("#buscar").value.trim().toLowerCase();
  const lista = datos.usuarios.filter((u) => u.email.includes(filtro));
  $("#cuenta-usuarios").textContent = datos.usuarios.length;
  const tb = $("#usuarios");
  tb.replaceChildren();
  for (const u of lista) {
    const inp = el("input", { type: "date", value: sumarDias(u.pagado_hasta, 30) });
    const b = el("button", { className: "btn chico primario", textContent: "Marcar pagado" });
    b.onclick = async () => {
      if (!confirm(`¿Marcar a ${u.email} como pagado hasta el ${inp.value}?`)) return;
      try { await api(`/api/admin/usuarios/${u.id}/pagado`, { method: "POST", body: JSON.stringify({ hasta: inp.value }) }); aviso("Pago registrado."); cargar(); }
      catch (e) { aviso(e.message, "error"); }
    };
    tb.append(el("tr", {},
      el("td", {}, u.email, u.es_admin ? el("small", { className: "tenue", textContent: " (admin)" }) : null),
      el("td", {}, el("span", { className: `estado ${u.estado}`, textContent: u.estado })),
      el("td", { textContent: u.pagado_hasta || "—" }),
      el("td", { textContent: u.equipos }),
      el("td", { textContent: fecha(u.ultimo_acceso) }),
      el("td", {}, el("div", { className: "fila" }, inp, b))));
  }
}

async function guardarAjustes(cambios, msg) {
  try { const r = await api("/api/admin/ajustes", { method: "POST", body: JSON.stringify(cambios) }); datos.ajustes = r.ajustes; pintar(); aviso(msg); }
  catch (e) { aviso(e.message, "error"); }
}
$("#b-beta").onclick = () => datos.ajustes.modo !== "beta" && confirm("¿Pasar a BETA GRATIS? Todos los usuarios van a poder usar todo sin pagar.") && guardarAjustes({ modo: "beta" }, "Modo beta gratis activado.");
$("#b-pago").onclick = () => {
  if (datos.ajustes.modo === "pago") return;
  if (!cobrosListo && (!datos.ajustes.datos_bancarios || !datos.ajustes.whatsapp)) { aviso("Primero conectá Mercado Pago, o cargá los datos de pago y tu WhatsApp.", "alerta"); return; }
  if (confirm("¿Pasar a MODO PAGO? Los usuarios sin pago al día van a ver la pantalla para pagar.")) guardarAjustes({ modo: "pago" }, "Modo pago activado.");
};
$("#f-ajustes").onsubmit = (ev) => {
  ev.preventDefault();
  guardarAjustes({ precio: $("#a-precio").value, moneda: $("#a-moneda").value, datos_bancarios: $("#a-datos").value, whatsapp: $("#a-whatsapp").value }, "Datos de pago guardados.");
};
$("#buscar").oninput = pintarUsuarios;

async function cargar() {
  if (!token) return pedirEntrar();
  try { datos = await api("/api/admin"); }
  catch (e) {
    if (e.codigo === 403) return pedirEntrar("Esa cuenta no es la del administrador.");
    if (token) { $("#panel").hidden = false; $("#error").textContent = e.message; }
    return;
  }
  $("#entrar").hidden = true; $("#panel").hidden = $("#salir").hidden = false; $("#error").textContent = "";
  pintar(); cargarIA(); cargarEstudio(); cargarRedes(); cargarCobros(); cargarGoogle(); cargarVisitas(); cargarIdeas(); cargarEspera();
}


// ---------------------------------------------------------------- IA de Timai
let ia = null;
async function cargarIA() { try { pintarIA(await api("/api/admin/ia")); } catch (e) { $("#ia-explica").textContent = e.message; } }
function pintarIA(d) {
  ia = d;
  const anda = d.conectada && d.activa;
  $("#ia-estado").className = "estado-ia " + (anda ? "bien" : "mal");
  $("#ia-estado").textContent = anda ? "Funcionando" : d.conectada ? "En pausa" : d.a_mano ? "Conectada desde el servidor" : "Sin conectar";
  $("#ia-explica").textContent = d.conectada ? `Todas las cuentas de Timai usan tu clave (termina en ${d.final}). Está guardada cifrada y nadie la puede ver.`
    : d.ilegible ? "Hay una clave guardada, pero este servidor no la puede abrir. Pegala de nuevo."
    : "Pegá tu clave de Groq y todos los que usen Timai van a tener la IA incluida, sin configurar nada.";
  $("#f-ia .btn").textContent = d.conectada ? "Cambiar la clave" : "Conectar";
  $("#ia-pasos").open = !d.conectada; $("#ia-uso").hidden = !d.conectada;
  if (!d.conectada) return;
  $("#ia-pausa").textContent = d.activa ? "Pausar" : "Volver a prender";
  $("#ia-tope").value = d.diario;
  const numero = (n, t, medida) => el("div", {}, el("b", { textContent: n }), el("small", { textContent: t }), medida == null ? null : el("div", { className: "medidor" }, el("i", { style: `width:${medida}%` })));
  $("#ia-numeros").replaceChildren(numero(d.hoy.pedidos, "mensajes hoy"), numero(d.hoy.personas, d.hoy.personas === 1 ? "persona hoy" : "personas hoy"),
    ...d.modelos.map((m) => (m.restan == null ? numero("—", `${m.nombre}: se ve después del primer mensaje`) : numero(m.restan, `pedidos gratis le quedan a ${m.nombre}` + (m.tope ? `, de ${m.tope} por día` : ""), m.tope ? (m.restan / m.tope) * 100 : null))));
  const max = Math.max(1, ...d.dias.map((x) => x[1]));
  $("#ia-dias").replaceChildren(...d.dias.map(([dia, n], i) => el("div", { title: `${dia.split("-").reverse().slice(0, 2).join("/")}: ${n} mensajes` },
    n && (n === max || i === d.dias.length - 1) ? el("b", { textContent: n }) : null, el("i", { style: `height:${n ? Math.max(3, (n / max) * 92) : 0}px` }),
    i % 3 === 1 ? el("small", { textContent: i === d.dias.length - 1 ? "hoy" : dia.split("-").reverse().slice(0, 2).join("/") }) : null)));
  $("#ia-quienes").replaceChildren(...(d.quienes.length ? d.quienes : [["Nadie todavía", ""]]).map(([q, n]) => el("li", {}, el("span", { textContent: q, title: q }), el("b", { textContent: n }))));
}
async function cambiarIA(cuerpo, msg) { const d = await api("/api/admin/ia", { method: "POST", body: JSON.stringify(cuerpo) }); pintarIA(d); aviso(msg); }
async function probarIA() {
  const r = $("#ia-respuesta"); r.hidden = false; r.textContent = "Preguntándole…";
  try { const d = await api("/api/admin/ia/probar", { method: "POST" }); r.textContent = `${d.texto.replace(/\[ideas:[^\]]*\]?/gi, "").replace(/\*\*/g, "").trim()}\n(contestó en ${d.segundos} s)`; cargarIA(); } catch (e) { r.textContent = e.message; }
}
const conBoton = (b, fn) => async (ev) => { ev?.preventDefault(); b.disabled = true; try { await fn(); } catch (e) { aviso(e.message, "error"); } b.disabled = false; };
$("#f-ia").onsubmit = conBoton($("#f-ia .btn"), async () => {
  const clave = $("#ia-clave").value.trim();
  if (!clave) throw new Error("Pegá primero la clave.");
  await cambiarIA({ clave }, "¡Conectada! Ya la usan todos.");
  $("#ia-clave").value = "";
  await probarIA();
});
$("#f-tope").onsubmit = conBoton($("#f-tope .btn"), () => cambiarIA({ diario: $("#ia-tope").value }, "Tope guardado."));
$("#ia-probar").onclick = conBoton($("#ia-probar"), probarIA);
$("#ia-pausa").onclick = conBoton($("#ia-pausa"), () => cambiarIA({ activa: !ia.activa }, ia.activa ? "IA en pausa." : "IA prendida."));
$("#ia-borrar").onclick = conBoton($("#ia-borrar"), async () => { if (confirm("¿Quitar la clave? Todos se quedan sin la IA incluida hasta que pongas otra.")) { await cambiarIA({ borrar: true }, "Clave quitada."); $("#ia-respuesta").hidden = true; } });


// ---------------------------------------------------------------- imágenes y chat de respaldo
// Instagram: calendario ya hecho; se prende y se apaga acá
let redes = null;
const mandarRedes = async (d, dice) => { pintarRedes(await api("/api/admin/redes", { method: "POST", body: JSON.stringify(d) })); if (dice) aviso(dice); };
function pintarRedes(d) {
  redes = d;
  const cuando = (s) => new Date(s * 1000).toLocaleString("es-UY", { weekday: "long", day: "numeric", month: "long", hour: "2-digit", minute: "2-digit", hour12: false });
  $("#r-estado").textContent = d.ilegible ? "Hay que conectarlo de nuevo" : !d.conectado ? "Sin conectar" : d.prendido ? "Publicando solo" : "Apagado";
  $("#r-pasos").hidden = d.conectado; $("#r-manejo").hidden = !d.conectado; $("#r-borrar").hidden = !d.conectado && !d.ilegible;
  $("#r-clave").value = ""; $("#r-clave").placeholder = d.conectado ? `Conectado: @${d.usuario}` : "";
  $("#r-prender").textContent = d.prendido ? "Apagar" : "Prender"; $("#r-hora").value = d.hora;
  $("#r-dias").replaceChildren(...["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"].map((n, i) => { const b = document.createElement("button"); b.type = "button"; b.className = "btn" + (d.dias.includes(i) ? " primario" : ""); b.textContent = n; b.setAttribute("aria-pressed", d.dias.includes(i)); b.onclick = conBoton(b, () => mandarRedes({ dias: d.dias.includes(i) ? d.dias.filter((x) => x !== i) : [...d.dias, i] })); return b; }));
  const ult = d.hechas[d.hechas.length - 1];
  $("#r-nota").textContent = [d.error && `Última falla: ${d.error}`, d.proxima && `La próxima sale el ${cuando(d.proxima)}.`, ult && `La última fue «${ult.titulo}», el ${cuando(ult.cuando)}.`, `Son ${d.posts.length}: al terminar, vuelve a empezar.`].filter(Boolean).join(" ");
  $("#r-posts").replaceChildren(...d.posts.map((p, i) => { const f = document.createElement("figure"), m = document.createElement("img"), t = document.createElement("figcaption"); f.className = i === d.siguiente ? "sigue" : ""; m.src = p.imagen; m.alt = p.titulo; m.loading = "lazy"; m.width = 150; t.textContent = `${i === d.siguiente ? "Sigue · " : ""}${p.titulo}`; f.title = p.texto; f.append(m, t); return f; }));
}
async function cargarRedes() { try { pintarRedes(await api("/api/admin/redes")); } catch (e) { $("#r-estado").textContent = "sin datos"; } }
$("#f-redes").onsubmit = conBoton($("#f-redes .btn"), () => mandarRedes({ clave: $("#r-clave").value }, "Instagram quedó conectado. Todavía no publica: tocá «Prender»."));
$("#r-borrar").onclick = conBoton($("#r-borrar"), async () => { if (confirm("¿Quitar Instagram? Timai deja de publicar.")) await mandarRedes({ borrar: true }); });
$("#r-prender").onclick = conBoton($("#r-prender"), () => mandarRedes({ prendido: !redes.prendido }, redes.prendido ? "Apagado. No sale nada más." : "Prendido. Timai publica solo."));
$("#r-hora").onchange = () => mandarRedes({ hora: $("#r-hora").value }, "Hora guardada.").catch((e) => aviso(e.message, "alerta"));
$("#r-saltar").onclick = conBoton($("#r-saltar"), () => mandarRedes({ saltar: true }));
$("#r-ya").onclick = conBoton($("#r-ya"), async () => { if (confirm(`¿Publicar ahora «${redes.posts[redes.siguiente].titulo}» en @${redes.usuario}?`)) await mandarRedes({ ya: true }, "Publicada."); });

let cobrosListo = false;
function pintarCobros(d) {
  cobrosListo = d.conectado;
  $("#c-estado").textContent = d.conectado ? (d.prueba ? "Conectado (de prueba)" : "Conectado") : d.ilegible ? "Hay que cargarlo de nuevo" : "Sin conectar";
  $("#c-aviso").textContent = `${location.origin}/api/cobros/aviso`;
  $("#c-borrar").hidden = !d.conectado && !d.ilegible; $("#c-clave").value = $("#c-firma").value = ""; $("#c-clave").placeholder = d.conectado ? `Guardado, termina en ${d.final}` : "APP_USR-…";
  $("#c-nota").textContent = d.conectado && d.moneda ? `Esta cuenta cobra en ${d.moneda}: poné el precio en esa moneda, arriba en «Datos de pago».` : "";
}
async function cargarCobros() { try { pintarCobros(await api("/api/admin/cobros")); } catch (e) { $("#c-estado").textContent = "sin datos"; } }
$("#f-cobros").onsubmit = conBoton($("#f-cobros .btn"), async () => {
  pintarCobros(await api("/api/admin/cobros", { method: "POST", body: JSON.stringify({ clave: $("#c-clave").value, firma: $("#c-firma").value }) }));
  aviso("Mercado Pago quedó conectado. Todavía no cobra: eso lo prende «Modo pago».");
});
$("#c-borrar").onclick = conBoton($("#c-borrar"), async () => { if (confirm("¿Quitar Mercado Pago? La gente va a tener que transferir y mandar el comprobante.")) pintarCobros(await api("/api/admin/cobros", { method: "POST", body: JSON.stringify({ borrar: true }) })); });
function pintarEstudio(d) {
  $("#s-estado").className = "estado-ia " + (d.conectada ? "bien" : "mal"); $("#s-estado").textContent = d.conectada ? (d.descansa ? "Llegó al tope de hoy" : "Funcionando") : "Sin conectar";
  $("#s-explica").textContent = d.conectada ? `Todos pueden dibujar con Timai, y el chat tiene respaldo si la otra IA llega a su tope. La clave termina en ${d.final} y está cifrada.`
    : d.ilegible ? "Hay una clave guardada, pero este servidor no la puede abrir. Pegala de nuevo."
    : "Una segunda IA gratis: dibuja imágenes y contesta el chat cuando la otra llega a su tope.";
  $("#s-pasos").open = !d.conectada; $("#s-botones").hidden = !d.conectada;
}
async function cargarEstudio() { try { pintarEstudio(await api("/api/admin/estudio")); } catch (e) { $("#s-estado").textContent = "sin datos"; } }
$("#f-estudio").onsubmit = conBoton($("#f-estudio .btn"), async () => {
  pintarEstudio(await api("/api/admin/estudio", { method: "POST", body: JSON.stringify({ cuenta: $("#s-cuenta").value, clave: $("#s-clave").value }) }));
  $("#s-clave").value = ""; aviso("¡Conectada! Tocá «Probar un dibujo».");
});
$("#s-probar").onclick = conBoton($("#s-probar"), async () => { const d = await api("/api/admin/estudio/probar", { method: "POST" }); $("#s-imagen").src = d.imagen; $("#s-imagen").hidden = false; });
$("#s-borrar").onclick = conBoton($("#s-borrar"), async () => { if (confirm("¿Quitar la clave? Se apagan los dibujos y el respaldo del chat.")) { pintarEstudio(await api("/api/admin/estudio", { method: "POST", body: JSON.stringify({ borrar: true }) })); $("#s-imagen").hidden = true; } });

// ---------------------------------------------------------------- entrar con Google
function pintarGoogle(d) {
  $("#g-estado").className = "estado-ia " + (d.cliente ? "bien" : "mal"); $("#g-estado").textContent = d.cliente ? "Prendido" : "Sin conectar";
  $("#g-cliente").value = d.cliente; $("#g-vuelta").textContent = d.vuelta; $("#g-pasos").open = !d.cliente;
}
async function cargarGoogle() { try { pintarGoogle(await api("/api/admin/google")); } catch (e) { $("#g-estado").textContent = "sin datos"; } }
$("#f-google").onsubmit = conBoton($("#f-google .btn"), async () => { const d = await api("/api/admin/google", { method: "POST", body: JSON.stringify({ cliente: $("#g-cliente").value }) }); pintarGoogle(d); aviso(d.cliente ? "Listo, ya se puede entrar con Google." : "Se quitó la entrada con Google."); });


// ---------------------------------------------------------------- visitas de la web
async function cargarVisitas() {
  try {
    const v = await api(`/api/admin/visitas?dias=${$("#v-dias").value}`);
    $("#v-resumen").textContent = `${v.total} visitas · ${v.visitantes} personas`;
    const max = Math.max(1, ...v.por_dia.map((d) => d[1]));
    $("#v-dia").replaceChildren(...v.por_dia.map(([dia, n]) => el("span", { title: `${dia}: ${n}`, style: `height:${(n / max) * 100}%` })));
    const grupo = (titulo, lista) => el("div", {}, el("h3", { textContent: titulo }),
      el("ul", {}, ...(lista.length ? lista : [["—", 0]]).map(([k, n]) => el("li", {}, el("span", { textContent: k, title: k }), el("b", { textContent: n })))));
    $("#v-grupos").replaceChildren(grupo("Páginas", v.paginas), grupo("De dónde", v.zonas), grupo("Vinieron de", v.referencias),
      grupo("Equipos", v.dispositivos), grupo("Navegadores", v.navegadores), grupo("Campañas", v.campanias));
    $("#v-ultimas").replaceChildren(...v.ultimas.map((f) => el("tr", {},
      el("td", { textContent: new Date(f.creado_en * 1000).toLocaleString("es-UY") }),
      el("td", { textContent: (f.visitante || "").slice(0, 8) }),
      el("td", { textContent: f.pagina }),
      el("td", { textContent: f.zona + (f.idioma ? ` · ${f.idioma}` : "") }),
      el("td", { textContent: f.referencia || "directo" }),
      el("td", { textContent: `${f.dispositivo} · ${f.navegador}` }))));
  } catch (e) { $("#v-resumen").textContent = "sin datos"; }
}
$("#v-dias").onchange = cargarVisitas;


// ---------------------------------------------------------------- buzón de ideas
async function cargarIdeas() {
  try {
    const r = await api("/api/admin/ideas");
    $("#i-resumen").textContent = `${r.ideas.length} ideas · ${r.nuevas} nuevas`;
    if (!r.ideas.length) { $("#i-lista").replaceChildren(el("p", { className: "tenue", textContent: "Todavía no llegó ninguna." })); return; }
    $("#i-lista").replaceChildren(...r.ideas.map((i) => {
      const marcar = el("button", { className: "btn", textContent: i.leida ? "Marcar como nueva" : "Marcar leída" });
      marcar.onclick = async () => { await api(`/api/admin/ideas/${i.id}`, { method: "POST", body: JSON.stringify({ leida: !i.leida }) }); cargarIdeas(); };
      const borrar = el("button", { className: "btn", textContent: "Borrar" });
      borrar.onclick = async () => { if (!confirm("¿Borrar esta idea? No se puede deshacer.")) return; await api(`/api/admin/ideas/${i.id}`, { method: "POST", body: JSON.stringify({ borrar: true }) }); cargarIdeas(); };
      const quien = i.nombre || "Anónimo";
      return el("div", { className: "i-idea" + (i.leida ? " leida" : "") },
        el("div", { className: "i-meta" }, el("b", { textContent: i.tema || "—" }), el("span", { textContent: new Date(i.creado_en * 1000).toLocaleString("es-UY") }),
          el("span", { textContent: quien }), i.email ? el("a", { href: `mailto:${i.email}`, textContent: i.email }) : null),
        el("p", { textContent: i.idea }),
        el("div", { className: "i-acciones" }, marcar, borrar));
    }));
  } catch (e) { $("#i-resumen").textContent = "sin datos"; }
}


// ---------------------------------------------------------------- lista de espera
async function cargarEspera() {
  try {
    const r = await api("/api/admin/avisos");
    const total = r.productos.reduce((n, [, l]) => n + l.length, 0);
    $("#e-resumen").textContent = `${total} pedidos`;
    if (!r.productos.length) { $("#e-lista").replaceChildren(el("p", { className: "tenue", textContent: "Nadie todavía." })); return; }
    $("#e-lista").replaceChildren(...r.productos.map(([prod, emails]) => el("div", {},
      el("h3", { textContent: `${prod} · ${emails.length}` }),
      el("ul", {}, ...emails.map((m) => el("li", {}, el("span", { textContent: m, title: m })))))));
  } catch (e) { $("#e-resumen").textContent = "sin datos"; }
}

cargar();
