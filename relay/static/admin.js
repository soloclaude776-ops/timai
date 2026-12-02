"use strict";
const $ = (s) => document.querySelector(s);
const el = (tag, props = {}, ...hijos) => { const n = Object.assign(document.createElement(tag), props); for (const h of hijos) if (h != null) n.append(h); return n; };
let token = null;
try { token = localStorage.getItem("token"); } catch (e) {}
let datos = null;

async function api(ruta, opciones = {}) {
  const r = await fetch(ruta, { ...opciones, headers: { ...(opciones.headers || {}), Authorization: `Bearer ${token}`, "Content-Type": "application/json" } });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.detail || r.statusText);
  return j;
}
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
  if (!datos.ajustes.datos_bancarios || !datos.ajustes.whatsapp) { aviso("Primero cargá los datos de pago y tu WhatsApp.", "alerta"); return; }
  if (confirm("¿Pasar a MODO PAGO? Los usuarios sin pago al día van a ver la pantalla para pagar.")) guardarAjustes({ modo: "pago" }, "Modo pago activado.");
};
$("#f-ajustes").onsubmit = (ev) => {
  ev.preventDefault();
  guardarAjustes({ precio: $("#a-precio").value, moneda: $("#a-moneda").value, datos_bancarios: $("#a-datos").value, whatsapp: $("#a-whatsapp").value }, "Datos de pago guardados.");
};
$("#buscar").oninput = pintarUsuarios;

async function cargar() {
  if (!token) { location.href = "/"; return; }
  try { datos = await api("/api/admin"); pintar(); $("#error").textContent = ""; }
  catch (e) { $("#error").textContent = e.message + " (entrá con la cuenta de administrador)"; }
}
cargar();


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
if (token) cargarVisitas();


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
if (token) cargarIdeas();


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
if (token) cargarEspera();
