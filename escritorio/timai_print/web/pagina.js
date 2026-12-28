"use strict";
// La página del negocio. Se arma acá, en la PC, con lo que ya está cargado: sale siempre prolija, sin gastar IA y sin mostrar nunca los costos.
// El cliente elige cuánto quiere de cada cosa y el pedido se abre escrito en WhatsApp. Los colores son los de las imágenes (placas.js).

const ESTILOS_PAGINA = [["toldo", "Toldo"], ["vidriera", "Vidriera"], ["carta", "Carta"]];

const CSS_PAGINA = `*{box-sizing:border-box}html{-webkit-text-size-adjust:100%}body{margin:0;background:var(--fondo);color:var(--tinta);font:17px/1.5 "Segoe UI",system-ui,-apple-system,Roboto,sans-serif;padding-bottom:110px}
h1,h2,p,ul{margin:0;padding:0}ul{list-style:none}main,header{width:min(100% - 40px,980px);margin-inline:auto}h1{line-height:1.02;letter-spacing:-.02em;text-wrap:balance;overflow-wrap:anywhere}
.frase{text-wrap:pretty}.foto{display:block;width:100%;object-fit:cover}li b,.precio{font-weight:700}.precio{white-space:nowrap}.trato{display:inline-block;margin-left:10px;padding:2px 9px;border-radius:99px;background:var(--detalle);color:var(--sobre);font:700 13px/1.5 "Segoe UI",system-ui,sans-serif;white-space:nowrap}
.cant{display:inline-flex;align-items:center;gap:4px}.cant button{width:44px;height:44px;border-radius:50%;border:2px solid currentColor;background:none;color:inherit;font-family:inherit;font-size:26px;font-weight:600;line-height:1;padding:0 0 3px;cursor:pointer;touch-action:manipulation}.cant output{min-width:30px;text-align:center;font-weight:700}.cant [data-d="-1"]:disabled{opacity:.3;cursor:default}
.pedir{position:fixed;left:50%;bottom:18px;transform:translateX(-50%);width:max-content;max-width:calc(100% - 32px);padding:16px 26px;border-radius:40px;background:var(--detalle);color:var(--sobre);font-weight:700;font-size:18px;text-align:center;text-decoration:none;box-shadow:0 0 0 4px var(--fondo),0 10px 30px rgba(0,0,0,.28)}
button:focus-visible,a:focus-visible{outline:3px solid var(--tinta);outline-offset:3px}footer{width:min(100% - 40px,980px);margin:44px auto 0;font-size:15px}
.toldo header{text-align:center;padding:34px 0 30px}.toldo::before{content:"";display:block;height:86px;background:repeating-linear-gradient(90deg,var(--detalle) 0 44px,var(--tinta) 44px 88px);-webkit-mask:radial-gradient(circle 22px at 22px 64px,#000 98%,transparent) 0 0/44px 100% repeat-x,linear-gradient(#000 0 0) 0 0/100% 64px no-repeat;mask:radial-gradient(circle 22px at 22px 64px,#000 98%,transparent) 0 0/44px 100% repeat-x,linear-gradient(#000 0 0) 0 0/100% 64px no-repeat}
.toldo h1{font-size:clamp(46px,13vw,104px);font-weight:800}.toldo .frase{font-size:20px;margin-top:14px}.toldo .foto{height:min(52vh,420px);border-radius:20px;margin-bottom:30px}.toldo ul{display:grid;gap:0;border-top:3px solid var(--tinta)}.toldo li{display:grid;grid-template-columns:1fr auto;gap:4px 18px;align-items:center;padding:16px 0;border-bottom:3px solid var(--tinta)}.toldo li b{font-size:21px;line-height:1.2}.toldo .precio{font-size:21px;background:var(--detalle);color:var(--sobre);padding:4px 14px;border-radius:30px;justify-self:end}.toldo .cant{grid-column:1/-1}.toldo footer{text-align:center}
.vidriera header{padding:clamp(30px,8vw,84px) 0 clamp(26px,5vw,48px)}.vidriera h1{font-size:clamp(44px,11vw,112px);font-weight:800;max-width:10ch}.vidriera .frase{font-size:clamp(19px,2.6vw,25px);max-width:32ch;margin-top:18px}.vidriera .foto{height:min(56vh,480px);margin-bottom:22px}.vidriera ul{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,250px),1fr));gap:14px}.vidriera li{background:var(--tinta);color:var(--fondo);padding:22px;min-height:172px;display:flex;flex-direction:column;border-radius:4px}.vidriera li b{font-size:23px;line-height:1.15;margin-bottom:auto;padding-bottom:20px}.vidriera .precio{font-size:27px}.vidriera .cant{margin-top:12px}
.carta main,.carta header,.carta footer{width:min(100% - 52px,640px)}.carta header{text-align:center;padding:clamp(40px,9vw,76px) 0 34px}.carta h1,.carta h2,.carta li b,.carta .precio{font-family:Georgia,"Times New Roman",serif}.carta h1{font-size:clamp(42px,10vw,76px);font-weight:400}.carta .frase{font-style:italic;font-family:Georgia,"Times New Roman",serif;font-size:20px;margin-top:14px}.carta header::after{content:"";display:block;width:74px;height:6px;background:var(--detalle);margin:26px auto 0}.carta .foto{height:min(46vh,340px);margin-bottom:26px}.carta li{display:flex;flex-wrap:wrap;align-items:baseline;gap:0 10px;padding:12px 0}.carta li b{font-size:21px;font-weight:400;max-width:68%}.carta li i{flex:1;border-bottom:2px dotted;opacity:.55;min-width:20px}.carta .precio{font-size:21px}.carta .cant{flex-basis:100%}.carta footer{text-align:center}
@media print{.pedir,.cant{display:none}}`;

// Lo que corre en la página publicada: sumar, restar y escribir el pedido.
const JS_PAGINA = `(()=>{const D=JSON.parse(document.getElementById("datos").textContent),n=D.p.map(()=>0),a=document.querySelector(".pedir"),
$=(c)=>{const r=c%100;return D.m+(D.m==="$"?"":" ")+String(Math.floor(c/100)).replace(/\\B(?=(\\d{3})+$)/g,".")+(r?","+String(r).padStart(2,"0"):"")};
const ver=()=>{const l=D.p.map((p,i)=>[p,n[i]]).filter((x)=>x[1]),t=l.reduce((s,x)=>{const c=x[0][3]||0,k=c?Math.floor(x[1]/c):0;return s+k*(x[0][4]||0)+x[0][1]*(x[1]-k*c)},0),falta=l.some((x)=>!x[0][1]);
a.textContent=l.length?"Pedir por WhatsApp"+(t?" · "+$(t):""):"Escribinos por WhatsApp";
a.href="https://wa.me/"+D.w+"?text="+encodeURIComponent(l.length?"Hola, quiero pedir:\\n"+l.map((x)=>"• "+x[1]+" × "+x[0][0]).join("\\n")+(t?"\\n"+(falta?"Total sin contar lo que no tiene precio: ":"Total: ")+$(t):""):"Hola, quería hacer una consulta.")};
document.querySelectorAll("li").forEach((li,i)=>{const o=li.querySelector("output"),b=li.querySelectorAll("button");b.forEach((x)=>{x.onclick=()=>{n[i]=Math.min(99,Math.max(0,n[i]+Number(x.dataset.d)));o.textContent=n[i];b[0].disabled=!n[i];ver()}})});ver()})()`;

/** p: {nombre, frase, donde, productos: [[nombre, centavos]], foto (data:), color, estilo, whatsapp (cifras), moneda} */
function paginaNegocio(p) {
  const e = (t) => String(t || "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`), [, fondo, tinta, detalle, sobre] = COLORES_PLACA[p.color], quien = p.nombre || "Mi negocio";
  const cant = (n) => (p.whatsapp ? `<span class="cant"><button type="button" data-d="-1" disabled aria-label="Uno menos de ${e(n)}">−</button><output aria-label="Cantidad de ${e(n)}">0</output><button type="button" data-d="1" aria-label="Uno más de ${e(n)}">+</button></span>` : "");
  const icono = `data:image/svg+xml,${encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="14" fill="${detalle}"/><text x="32" y="45" font-family="Segoe UI,Arial" font-size="38" font-weight="700" text-anchor="middle" fill="${sobre}">${e([...quien][0].toUpperCase())}</text></svg>`)}`;
  const datos = JSON.stringify({ w: p.whatsapp, m: p.moneda, p: p.productos }).replace(/</g, "\\u003c");
  return `<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>${e(quien)}</title>
<meta name="description" content="${e([p.frase, p.donde].filter(Boolean).join(". "))}"><meta property="og:title" content="${e(quien)}"><meta property="og:description" content="${e(p.frase)}"><meta name="theme-color" content="${fondo}"><link rel="icon" href="${icono}">
<style>:root{--fondo:${fondo};--tinta:${tinta};--detalle:${detalle};--sobre:${sobre}}${CSS_PAGINA}</style></head>
<body class="${p.estilo}"><header><h1>${e(quien)}</h1>${p.frase ? `<p class="frase">${e(p.frase)}</p>` : ""}</header>
<main>${p.foto ? `<img class="foto" src="${e(p.foto)}" alt="">` : ""}<ul>${p.productos.map(([n, c, por = "", , , trato = ""]) => `<li><b>${e(n)}${trato ? `<small class="trato">${e(trato)}</small>` : ""}</b>${p.estilo === "carta" ? "<i></i>" : ""}<span class="precio">${c ? e(plataNeg(c, p.moneda) + por) : "Consultar"}</span>${cant(n)}</li>`).join("")}</ul></main>
${p.donde ? `<footer>${e(p.donde)}</footer>` : ""}${p.whatsapp ? `<a class="pedir" target="_blank" rel="noopener" href="https://wa.me/${e(p.whatsapp)}">Escribinos por WhatsApp</a><script type="application/json" id="datos">${datos}</` + `script><script>${JS_PAGINA}</` + `script>` : ""}</body></html>`;
}

function paginaDe(d) {
  if (!d.productos.length) return aviso("Primero cargá lo que vendés, en Productos.", "alerta");
  let antes = {}; try { antes = JSON.parse(localStorage.getItem("timai-pagina-negocio")) || {}; } catch { /* se empieza de cero */ }
  const uno = (v, max) => (Number.isInteger(v) && v >= 0 && v < max ? v : 0), sacados = new Set(Array.isArray(antes.sacados) ? antes.sacados : []);
  const rubro = d.config.rubro || "", p = { frase: antes.frase ?? rubro.charAt(0).toUpperCase() + rubro.slice(1), donde: antes.donde ?? "", color: uno(antes.color, COLORES_PLACA.length), estilo: ESTILOS_PAGINA.some(([v]) => v === antes.estilo) ? antes.estilo : "toldo", foto: "" };
  const armada = () => paginaNegocio({ ...p, nombre: d.config.nombre, moneda: d.config.moneda, whatsapp: telefonoWa(d.config.whatsapp), productos: d.productos.filter((x) => !sacados.has(x.id)).map((x) => [x.nombre, x.antes || x.precio || 0, PRECIO_POR[x.unidad] || "", ...(promoDe(x, d.config.moneda) ? [x.promo_n, x.promo_precio, promoDe(x, d.config.moneda)] : [])]) });
  const vista = el("iframe", { className: "pagina-vista", title: "Así se ve en el celular" }); vista.setAttribute("sandbox", "allow-scripts");
  let reloj; const pintar = (ya) => { clearTimeout(reloj); reloj = setTimeout(() => { vista.srcdoc = armada(); }, ya === true ? 0 : 350); try { localStorage.setItem("timai-pagina-negocio", JSON.stringify({ frase: p.frase, donde: p.donde, color: p.color, estilo: p.estilo, sacados: [...sacados] })); } catch { /* no se guarda, nada más */ } };
  const campo = (t, k, ayuda, max) => { const i = el("input", { value: p[k], placeholder: ayuda, maxLength: max, oninput: () => { p[k] = i.value.trim(); pintar(); } }); return el("label", { className: "campo" }, el("span", { textContent: t }), i); };
  const productos = el("div", { className: "placa-prod" }, d.productos.map((x) => { const c = el("input", { type: "checkbox", checked: !sacados.has(x.id), onchange: () => { sacados[c.checked ? "delete" : "add"](x.id); pintar(true); } }); return el("label", {}, c, el("span", { textContent: x.nombre })); }));
  const archivo = el("input", { type: "file", accept: "image/*", hidden: true });
  const foto = boton("Poner una foto", () => { if (p.foto) { p.foto = ""; decir("Poner una foto"); pintar(true); } else archivo.click(); }, { ico: "imagen", clase: "btn chico" }), decir = (t) => { foto.lastChild.textContent = t; foto.setAttribute("aria-label", t); };
  archivo.onchange = () => intentar(async () => {
    const f = archivo.files[0]; archivo.value = ""; if (!f) return;
    let img; try { img = await createImageBitmap(f); } catch { throw new Error("No pude abrir esa foto. Probá con un JPG o un PNG."); }
    const k = Math.min(1, 1400 / Math.max(img.width, img.height)), l = el("canvas", { width: Math.round(img.width * k), height: Math.round(img.height * k) }), x = l.getContext("2d");
    x.fillStyle = "#fff"; x.fillRect(0, 0, l.width, l.height); x.drawImage(img, 0, 0, l.width, l.height);   // se achica y pierde los datos de dónde se sacó
    p.foto = l.toDataURL("image/jpeg", 0.82); decir("Sacar la foto"); pintar(true);
  });
  const estilos = el("div", { className: "opciones" }, ESTILOS_PAGINA.map(([v, t]) => el("button", { type: "button", textContent: t, onclick: () => { p.estilo = v; marcar(); pintar(true); } })));
  const colores = el("div", { className: "placa-colores" }, COLORES_PLACA.map(([n, f, , det], i) => { const b = el("button", { type: "button", title: n, onclick: () => { p.color = i; marcar(); pintar(true); } }); b.setAttribute("aria-label", n); b.style.background = `linear-gradient(135deg, ${f} 55%, ${det} 55%)`; return b; }));
  const marcar = () => { ESTILOS_PAGINA.forEach(([v], i) => estilos.children[i].setAttribute("aria-pressed", String(v === p.estilo))); [...colores.children].forEach((b, i) => b.setAttribute("aria-pressed", String(i === p.color))); };
  const caja = el("dialog", { className: "cuadro ancho placa" }), cerrar = () => { clearTimeout(reloj); caja.close(); caja.remove(); };
  const algo = () => { if (d.productos.every((x) => sacados.has(x.id))) { aviso("Elegí por lo menos un producto.", "alerta"); return false; } return true; };
  const publicar = () => intentar(async () => {
    if (!algo()) return;
    const r = await dialogo({ titulo: "Publicarla en internet", aceptar: "Bajarla y abrir la página", cuerpo: el("ol", { className: "detalles" }, ["Se baja el archivo de tu página.", "Se abre Netlify Drop, un servicio gratis para publicar.", "Arrastrá el archivo ahí y te da un enlace para compartir."].map((t) => el("li", { textContent: t }))), texto: `La va a poder ver cualquiera${telefonoWa(d.config.whatsapp) ? ", con el WhatsApp del negocio" : ""}. Si sos menor, mostrásela antes a un adulto.` });
    if (!r) return;
    descargar("index.html", armada(), "text/html"); open("https://app.netlify.com/drop", "_blank", "noopener");
  });
  const sinNumero = telefonoWa(d.config.whatsapp) ? null : el("p", { className: "tenue" }, "Así te pueden pedir desde la página: ", el("button", { type: "button", className: "btn chico", textContent: "Poné tu WhatsApp", onclick: () => { cerrar(); ir("#/negocio"); datosNegocio(); } }));
  caja.append(marcoNeg(el("h2", { textContent: "Tu página" }), el("div", { className: "placa-partes" }, el("div", { className: "placa-controles" }, sinNumero, campo("Una frase", "frase", "Qué hacés, dicho corto", 120), campo("Zona, horarios o lo que quieras aclarar", "donde", "Ejemplo: entregas los viernes", 160), productos, el("div", { className: "fila" }, foto, archivo), estilos, colores), vista),
    el("div", { className: "fila final" }, boton("Cerrar", cerrar), boton("Pedírsela a la IA", () => { cerrar(); alChat(PEDIDO_PAGINA); }, { ico: "chispa" }), boton("Publicarla", publicar, { ico: "nube" }), boton("Guardar", () => { if (algo()) { descargar(`${(d.config.nombre || "mi negocio").replace(/[\\/:*?"<>|]+/g, "").trim() || "mi negocio"}.html`, armada(), "text/html"); } }, { ico: "bajar", clase: "btn primario" }))));
  caja.addEventListener("cancel", (e) => { e.preventDefault(); cerrar(); });
  document.body.append(caja); marcar(); pintar(true); caja.showModal();
}
