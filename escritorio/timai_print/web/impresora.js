"use strict";
// Impresora 3D: cámara, estado, filamentos (AMS) e impresión.

async function accion(nombre, args) {
  return intentar(async () => { const r = await post(`/api/accion/${nombre}`, args); aviso(r.texto, r.ok ? "ok" : "error"); return r; });
}
const grados = (a, b) => (a == null ? "—" : `${Math.round(a)}°` + (b ? ` / ${Math.round(b)}°` : ""));

Vistas.impresora = {
  montar(raiz) {
    let camara = false, datos = null, nombreArchivo = "", analisis = null;
    raiz.insertAdjacentHTML("beforeend", `
<div class="tablero">
  <section class="sin-impresora" id="sin-impresora" hidden></section>
  <section class="tarjeta camara-tarjeta"><div class="tarjeta-cab"><h2>Cámara</h2><div class="fila"><button class="btn chico" id="btn-luz">Luz</button><button class="btn chico" id="btn-camara">Ver en vivo</button></div></div>
    <div class="camara"><img id="camara-img" alt="Cámara de la impresora" hidden><div class="camara-vacia" id="camara-vacia">La cámara está apagada para no gastar red.</div></div></section>
  <section class="tarjeta estado-tarjeta"><div class="tarjeta-cab"><h2>Impresora</h2><span class="etiqueta" id="est-texto">—</span></div>
    <div class="archivo" id="est-archivo">Sin impresión</div><div class="etapa" id="est-etapa"></div>
    <div class="progreso"><div id="est-barra"></div></div><div class="progreso-datos"><span id="est-pct">0%</span><span id="est-capa"></span><span id="est-resta"></span></div>
    <div class="temps"><div><small>Boquilla</small><b id="t-boq">—</b></div><div><small>Cama</small><b id="t-cama">—</b></div><div><small>Velocidad</small><b id="t-vel">—</b></div></div>
    <div class="fila"><button class="btn" id="btn-pausar">Pausar</button><button class="btn" id="btn-reanudar">Reanudar</button><button class="btn peligro" id="btn-cancelar">Cancelar</button></div>
    <div class="firmware" id="firmware"></div></section>
  <section class="tarjeta ams-tarjeta"><div class="tarjeta-cab"><h2>Filamentos (AMS)</h2></div><div class="ams" id="ams"></div></section>
  <section class="tarjeta imprimir-tarjeta"><div class="tarjeta-cab"><h2>Imprimir</h2><button class="btn chico" id="btn-archivos">Archivos de la tarjeta</button></div>
    <label class="zona" id="zona"><input type="file" id="archivo" accept=".3mf"><span><b>Elegí un .3mf laminado</b> o arrastralo acá<br><small>En Bambu Studio: Laminar → «Exportar archivo de placa laminada»</small></span></label>
    <div id="analisis" hidden><b id="an-nombre"></b><div class="fila"><label>Placa <select id="an-placa"></select></label><label class="check"><input type="checkbox" id="an-ams" checked> Usar AMS</label></div>
      <div id="an-mapeo" class="mapeo"></div><div class="fila"><button class="btn primario" id="btn-imprimir">Subir e imprimir</button><button class="btn" id="btn-solo-subir">Solo subir</button></div>
      <div class="progreso fino" id="subida" hidden><div id="subida-barra"></div></div></div>
    <ul class="lista" id="lista-archivos" hidden></ul></section>
</div>`);
    raiz.prepend(cabecera("Impresora 3D", "", el("span", { className: "pildora", id: "pildora" }, el("i"), el("span"))));
    const q = (x) => $(x, raiz);
    q("#sin-impresora").append(vacio("impresora", "Conectá tu impresora", "Con una Bambu Lab A1 en tu red ves la cámara y el progreso, cambiás filamentos e imprimís desde acá o desde el celular.",
      el("a", { className: "btn primario", href: "#/ajustes/impresora", textContent: "Conectar impresora" })));

    function pintar(e) {
      if (!e) return;
      q("#pildora").hidden = !app.hayImpresora; q("#sin-impresora").hidden = app.hayImpresora; q(".tablero").classList.toggle("sin", !app.hayImpresora);
      q("#pildora").className = `pildora ${e.conectada ? "ok" : "apagada"}`;
      q("#pildora span").textContent = e.conectada ? `A1 conectada · ${e.ip}` : e.detalle_conexion;
      const ocupada = ["RUNNING", "PAUSE", "PREPARE"].includes(e.estado), h = Math.floor(e.minutos_restantes / 60), m = e.minutos_restantes % 60;
      q("#est-texto").textContent = e.estado_texto;
      q("#est-archivo").textContent = e.archivo || (e.conectada ? "Sin impresión" : "—");
      q("#est-etapa").textContent = e.etapa || "";
      q("#est-barra").style.width = `${e.progreso}%`; q("#est-pct").textContent = `${e.progreso}%`;
      q("#est-capa").textContent = e.capas_total ? `Capa ${e.capa} / ${e.capas_total}` : "";
      q("#est-resta").textContent = ocupada && e.minutos_restantes ? `Faltan ${h ? h + " h " : ""}${m} min` : "";
      q("#t-boq").textContent = grados(e.boquilla, e.boquilla_objetivo); q("#t-cama").textContent = grados(e.cama, e.cama_objetivo); q("#t-vel").textContent = e.velocidad || "—";
      q("#btn-pausar").disabled = !(e.conectada && ["RUNNING", "PREPARE"].includes(e.estado)); q("#btn-reanudar").disabled = !(e.conectada && e.estado === "PAUSE");
      q("#btn-cancelar").disabled = !(e.conectada && ocupada); q("#btn-luz").disabled = !e.conectada; q("#btn-luz").textContent = e.luz === "on" ? "Apagar luz" : "Prender luz";
      q("#firmware").className = "firmware" + (e.firmware_nuevo ? " nuevo" : "");
      q("#firmware").textContent = e.firmware_nuevo ? `Firmware nuevo disponible: ${e.firmware_nuevo} (tenés ${e.firmware || "?"}). Actualizalo desde la impresora cuando no esté imprimiendo.` : e.firmware ? `Firmware ${e.firmware}` : "";
      q("#ams").replaceChildren(...(e.ams?.length ? e.ams.map((b) => {
        const muestra = el("span", { className: "muestra" + (b.vacia ? " vacia" : "") });
        if (b.color && !b.vacia) muestra.style.background = b.color;
        return el("div", { className: "bandeja" + (b.en_uso ? " en-uso" : ""), title: b.marca || "" }, muestra, el("div", {}, el("b", { textContent: b.vacia ? "Vacía" : b.tipo }), el("small", { textContent: b.nombre + (b.restante != null && !b.vacia ? ` · ${b.restante}%` : "") })));
      }) : [el("p", { className: "tenue", textContent: e.conectada ? "No hay datos del AMS todavía." : "Esperando datos de la impresora…" })]));
    }

    q("#btn-pausar").onclick = () => accion("pausar");
    q("#btn-reanudar").onclick = () => accion("reanudar");
    q("#btn-cancelar").onclick = async () => (await confirmar("¿Cancelar la impresión?", "No se puede deshacer.", "Cancelar impresión", true)) && accion("cancelar");
    q("#btn-luz").onclick = () => accion("luz", { prender: app.estado?.luz !== "on" });

    // --- cámara
    const img = q("#camara-img"), nada = q("#camara-vacia");
    q("#btn-camara").onclick = () => {
      camara = !camara;
      q("#btn-camara").textContent = camara ? "Apagar cámara" : "Ver en vivo";
      if (camara) { nada.textContent = "Conectando con la cámara…"; img.src = `/api/camara.mjpg?t=${Date.now()}`; img.hidden = false; nada.hidden = true; }
      else { img.removeAttribute("src"); img.hidden = true; nada.hidden = false; nada.textContent = "La cámara está apagada para no gastar red."; }
    };
    img.onerror = async () => {
      if (!camara) return;
      const { error } = await api("/api/camara/error").catch(() => ({}));
      img.hidden = true; nada.hidden = false; nada.textContent = (error || "No llega imagen de la cámara.") + " Reintento en 5 s…";
      setTimeout(() => { if (camara) { img.src = `/api/camara.mjpg?t=${Date.now()}`; img.hidden = false; } }, 5000);
    };
    img.onload = () => { nada.hidden = true; };

    // --- imprimir
    const zona = q("#zona");
    ["dragenter", "dragover"].forEach((t) => zona.addEventListener(t, (e) => { e.preventDefault(); zona.classList.add("encima"); }));
    ["dragleave", "drop"].forEach((t) => zona.addEventListener(t, (e) => { e.preventDefault(); zona.classList.remove("encima"); }));
    zona.addEventListener("drop", (e) => e.dataTransfer.files[0] && elegir(e.dataTransfer.files[0]));
    q("#archivo").onchange = (e) => e.target.files[0] && elegir(e.target.files[0]);
    const elegir = (f) => intentar(async () => {
      nombreArchivo = f.name; datos = await f.arrayBuffer(); q("#analisis").hidden = true;
      analisis = await api("/api/analizar", { method: "POST", body: datos });
      q("#an-nombre").textContent = f.name;
      q("#an-placa").replaceChildren(...analisis.placas.map((p) => el("option", { value: p, textContent: `Placa ${p}` })));
      mapeo(); q("#analisis").hidden = false; q("#subida").hidden = true;
    });
    function mapeo() {
      const mp = analisis?.mapeos?.[q("#an-placa").value], c = q("#an-mapeo");
      if (!q("#an-ams").checked) return c.replaceChildren(el("span", { className: "tenue", textContent: "Va a usar la bobina externa." }));
      if (!mp || !mp.detalle.length) return c.replaceChildren(el("span", { className: "tenue", textContent: "Sin datos de filamentos: usa la bandeja 1 del AMS." }));
      c.replaceChildren(...mp.detalle.map((d) => el("div", {}, el("span", { className: "muestra", style: { background: d.filamento.color } }), ` ${d.filamento.tipo} → `, el("span", { className: "muestra", style: { background: d.color_bandeja || "transparent" } }), ` ${d.bandeja} (${d.tipo_bandeja})`)));
    }
    q("#an-placa").onchange = q("#an-ams").onchange = mapeo;
    async function subir(solo, forzar = false) {
      if (!datos) return;
      const p = new URLSearchParams({ nombre: nombreArchivo, placa: q("#an-placa").value, usar_ams: q("#an-ams").checked, forzar, solo_subir: solo });
      q("#btn-imprimir").disabled = q("#btn-solo-subir").disabled = true; q("#subida").hidden = false; q("#subida-barra").style.width = "0";
      try {
        const r = await api(`/api/subir?${p}`, { method: "POST", body: datos });
        if (!r.ok && r.texto.startsWith("PIEZA_EN_CAMA")) { if (await confirmar("Parece que la pieza anterior sigue en la cama. ¿Ya la sacaste?", "", "Sí, ya está")) return subir(solo, true); return; }
        aviso(r.texto, r.ok ? "ok" : "error");
      } catch (e) { aviso(e.message, "error"); } finally { q("#btn-imprimir").disabled = q("#btn-solo-subir").disabled = false; }
    }
    q("#btn-imprimir").onclick = () => subir(false);
    q("#btn-solo-subir").onclick = () => subir(true);
    q("#btn-archivos").onclick = () => intentar(async () => {
      const l = q("#lista-archivos");
      if (!l.hidden) { l.hidden = true; return; }
      l.replaceChildren(el("li", { className: "tenue", textContent: "Leyendo la tarjeta…" })); l.hidden = false;
      const r = await post("/api/accion/listar_archivos");
      if (!r.ok || !r.datos.archivos.length) return l.replaceChildren(el("li", { className: "tenue", textContent: r.ok ? "No hay archivos .3mf en la tarjeta." : r.texto }));
      l.replaceChildren(...r.datos.archivos.map((nombre) => {
        const b = boton("Imprimir", async () => {
          if (!(await confirmar(`¿Imprimir «${nombre}»?`, ""))) return;
          b.disabled = true;
          const x = await ejecutarConConfirmacion("imprimir_archivo", { nombre }, (t) => confirmar(t, "")).catch((e) => ({ ok: false, texto: e.message }));
          b.disabled = false; aviso(x.texto, x.ok ? "ok" : "error");
        }, { clase: "btn chico" });
        return el("li", {}, el("span", { textContent: nombre }), b);
      }));
    });
    pintar(app.estado);
    return {
      alEvento(tipo, d) {
        if (tipo === "estado" || tipo === "hola") pintar(app.estado);
        else if (tipo === "subida") { q("#subida").hidden = false; q("#subida-barra").style.width = `${Math.round((100 * d.enviados) / d.total)}%`; }
      },
      salir() { camara = false; img.removeAttribute("src"); },
    };
  },
};
