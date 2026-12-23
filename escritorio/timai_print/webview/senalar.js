new Promise(listo => {
  // Corre en un «mundo aparte»: ve la página pero la página no lo ve ni lo puede cambiar.
  const m = document.createElement("div"), eventos = ["pointerdown", "mousedown", "pointerup", "mouseup", "click"];
  m.style.cssText = "all:initial;position:fixed;pointer-events:none;z-index:2147483647;border:3px solid #0f766e;background:#0f766e22;border-radius:6px;box-sizing:border-box";
  document.documentElement.append(m);
  let e = document.body;
  const mover = v => {
    e = document.elementFromPoint(v.clientX, v.clientY) || document.body;
    const b = e.getBoundingClientRect();
    Object.assign(m.style, { left: b.left + "px", top: b.top + "px", width: b.width + "px", height: b.height + "px" });
  };
  const fin = r => {
    m.remove(); removeEventListener("mousemove", mover, true); removeEventListener("keydown", tecla, true);
    eventos.forEach(n => removeEventListener(n, tocar, true)); listo(r);
  };
  const tecla = v => { if (v.key === "Escape") { v.preventDefault(); fin(null); } };
  const tocar = v => {
    v.preventDefault(); v.stopImmediatePropagation();
    if (v.type !== "click") return;
    mover(v);
    const s = getComputedStyle(e), b = e.getBoundingClientRect(), css = {};
    for (const [p, nada] of Object.entries({ "color": "", "background-color": "rgba(0, 0, 0, 0)", "background-image": "none", "font-family": "", "font-size": "",
      "font-weight": "400", "line-height": "normal", "letter-spacing": "normal", "padding": "0px", "border-radius": "0px", "box-shadow": "none" })) {
      const x = s.getPropertyValue(p).slice(0, 90); if (x && x !== nada) css[p] = x;
    }
    // Sin el HTML a propósito: en una página ajena puede traer datos escondidos (value, fichas de sesión). Así entra en las 700 letras de «senalado».
    fin({ etiqueta: e.tagName.toLowerCase(), texto: (e.innerText || "").trim().slice(0, 120), ancho: Math.round(b.width), alto: Math.round(b.height), css });
  };
  addEventListener("mousemove", mover, true); addEventListener("keydown", tecla, true);
  eventos.forEach(n => addEventListener(n, tocar, true));
})
