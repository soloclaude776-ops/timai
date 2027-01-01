"use strict";
// timaitec.com/robot: Timai durmiendo en el escritorio. Lo tocás y se despierta. No manda nada a ningún lado.
(() => {
  const $ = i => document.getElementById(i), lim = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const calmo = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const PANTALLA = [326, 683, 580, 631, 594, 905, 344, 979];          // las cuatro puntas de la pantalla en la foto
  const ZONAS = { tocar: [135, 525, 490, 555], lampara: [0, 90, 245, 330], compu: [245, 60, 220, 330], globo: [628, 455, 236, 510], cuaderno: [90, 1080, 774, 300] };
  const c = $("cara").getContext("2d");

  // ---- acomodar la foto: en el celular llena la pantalla; en la PC queda al medio
  let esc = 1, ox = 0, oy = 0;
  function acomodar() {
    const w = innerWidth, h = innerHeight;
    esc = w < h ? Math.max(w / 864, h / 1536) : Math.max(h / 1180, .42);
    ox = (w - 864 * esc) / 2 + (w < h ? -0 : 0);
    oy = w < h ? (h - 1536 * esc) / 2 : h * .55 - 800 * esc;
    $("escena").style.transform = `translate(${ox}px,${oy}px) scale(${esc})`;
    $("escena").style.webkitMaskImage = $("escena").style.maskImage = w < h ? "none" : "linear-gradient(90deg,#0000,#000 18%,#000 82%,#0000)";
    for (const [id, [x, y, a, b]] of Object.entries(ZONAS)) Object.assign($(id).style, { left: ox + x * esc + "px", top: oy + y * esc + "px", width: a * esc + "px", height: b * esc + "px" });
  }
  function matriz(q, n) {
    const [x0, y0, x1, y1, x2, y2, x3, y3] = q, dx1 = x1 - x2, dx2 = x3 - x2, sx = x0 - x1 + x2 - x3, dy1 = y1 - y2, dy2 = y3 - y2, sy = y0 - y1 + y2 - y3, z = dx1 * dy2 - dx2 * dy1, g = (sx * dy2 - dx2 * sy) / z, h = (dx1 * sy - sx * dy1) / z;
    return `matrix3d(${[(x1 - x0 + g * x1) / n, (y1 - y0 + g * y1) / n, 0, g / n, (x3 - x0 + h * x3) / n, (y3 - y0 + h * y3) / n, 0, h / n, 0, 0, 1, 0, x0, y0, 0, 1].join(",")})`;
  }
  $("cara").style.transform = matriz(PANTALLA, 300);

  // ---- estado
  const hace = () => performance.now() / 1000;
  let despierto = false, toques = 0, faltan = 3 + Math.floor(Math.random() * 4), luz = .24, luzVa = .24;
  let ab = [0, 0], abVa = [.02, .02], mira = [0, 0], miraVa = [0, 0], animo = "", animoHasta = 0, salta = -9, alto = 0, tiembla = -9, marea = -9, pestaneo = 3, ultimo = hace(), rapidos = [];
  const vistos = new Set();

  function dibujar(T) {
    c.clearRect(0, 0, 300, 300);
    const f = c.createRadialGradient(150, 150, 20, 150, 150, 220), b = despierto ? .7 : .34;
    f.addColorStop(0, `rgba(62,88,84,${b})`); f.addColorStop(1, `rgba(30,42,44,${b * .8})`);
    c.fillStyle = f; c.beginPath(); c.roundRect(2, 2, 296, 296, 6); c.fill();
    c.fillStyle = c.strokeStyle = "#a6ffe6"; c.shadowColor = "#3df0bf"; c.lineCap = "round";
    const feliz = animo === "feliz" && T < animoHasta, susto = animo === "susto" && T < animoHasta, loco = T < marea;
    for (let v = 0; v < 2; v++) {
      c.shadowBlur = v ? 8 : 30;
      [-1, 1].forEach((s, i) => {
        const x = 150 + s * 44 + mira[0] * 30, y = 150 + mira[1] * 26 + (despierto ? 0 : 20);
        c.lineWidth = loco ? 8 : 15; c.beginPath();
        if (loco) { for (let a = 0; a < 15; a += .3) { const r = 2 + a * 1.9, t = a + T * 7 * s; c.lineTo(x + r * Math.cos(t), y + r * Math.sin(t)); } c.stroke(); }
        else if (feliz) { c.arc(x, y + 13, 23, Math.PI * 1.08, Math.PI * 1.92); c.stroke(); }
        else { const h = Math.max(8, (susto ? 94 : 75) * ab[i]), w = 31 * (1 + .12 * (1 - ab[i])); c.roundRect(x - w / 2, y - h / 2, w, h, Math.min(h, w) / 2); c.fill(); }
      });
    }
    c.shadowBlur = 0;
  }
  let antes = hace(), zeta = 0;
  function cuadro() {
    requestAnimationFrame(cuadro);
    if (document.hidden) { antes = hace(); return; }
    const T = hace(), d = Math.min(.05, T - antes); antes = T;
    const ir = (a, b, k) => a + (b - a) * (1 - Math.exp(-k * d));
    if (despierto && T > pestaneo + .13) pestaneo = T + 1.8 + Math.random() * 3.4;
    const cierra = despierto && T > pestaneo ? .08 : 1;
    ab = ab.map((v, i) => ir(v, abVa[i] * cierra, 26)); mira = mira.map((v, i) => ir(v, miraVa[i], 9)); luz = ir(luz, luzVa, 14);
    if (despierto && T - ultimo > 3 && Math.floor(T / 2.4) % 2) miraVa = [Math.sin(T * 1.1) * .8, Math.sin(T * .7) * .3];
    const u = (T - salta) / .42, y = u > 0 && u < 1 ? -4 * alto * u * (1 - u) : 0, q = T - salta - .42, rebote = q > 0 && q < 1 ? Math.exp(-11 * q) * Math.sin(26 * q) * .07 : 0;
    const tem = T < tiembla ? Math.sin(T * 62) * 4 : 0, mar = T < marea ? Math.sin(T * 9) * 5 : 0, resp = despierto ? 0 : Math.sin(T * 1.9) * .008;
    const giro = (despierto ? mira[0] * 2.2 : 3.2) + mar + (u > 0 && u < 1 ? Math.sin(u * 6.28) * 3 : 0), k = calmo ? .35 : 1;
    $("robot").style.transform = `translate(${tem * k}px,${y * k}px) rotate(${giro * k}deg) scale(${1 + rebote * k},${1 - rebote * k + resp})`;
    $("sombra").style.opacity = lim(.9 + y / 170, .2); $("sombra").style.transform = `scale(${1 + y * .0012})`;
    $("mesa").style.filter = `brightness(${luz}) saturate(${.5 + luz / 2})`; $("robot").firstElementChild.style.filter = `brightness(${.18 + luz * .84})`;
    $("fondo").style.setProperty("--luz", luz * .6); $("brillo").style.opacity = despierto ? .5 : .8;
    dibujar(T);
    if (!despierto && T > zeta) { zeta = T + 1.1; letra("z", 560, 640); }
  }
  function letra(t, x, y) { const s = document.createElement("span"); s.textContent = t; s.style.cssText = `left:${x}px;top:${y}px;font-size:${60 + Math.random() * 34}px`; $("letras").append(s); setTimeout(() => s.remove(), 2800); }

  // ---- sonido (apagado hasta que lo prendan)
  let aud = null, suena = false;
  function bip(notas) {
    if (!suena) return;
    try {
      aud = aud || new (window.AudioContext || window.webkitAudioContext)(); aud.resume();
      notas.forEach(([f, cuando, largo = .12]) => { const o = aud.createOscillator(), g = aud.createGain(), t = aud.currentTime + cuando; o.type = "triangle"; o.frequency.value = f; g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(.16, t + .015); g.gain.exponentialRampToValueAtTime(.001, t + largo); o.connect(g).connect(aud.destination); o.start(t); o.stop(t + largo + .02); });
    } catch (e) {}
  }
  $("sonido").onclick = () => { suena = !suena; $("sonido").textContent = "Sonido: " + (suena ? "sí" : "no"); $("sonido").setAttribute("aria-pressed", suena); bip([[660, 0], [880, .1]]); };

  // ---- lo que dice
  const decir = (a, b) => { if (a !== null) $("titulo").textContent = a; $("dice").textContent = b; };
  const poner = (...cosas) => { const o = $("opciones"); o.textContent = ""; for (const x of cosas) { const e = document.createElement(x.va ? "a" : "button"); if (x.va) { e.href = x.va; e.className = "ancho"; const s = document.createElement("small"); s.textContent = x.chico; e.append(x.dice, s); } else { e.type = "button"; e.textContent = x.dice; e.onclick = x.hace; if (x.si) e.className = "si"; } o.append(e); } };
  const saltar = a => { salta = hace(); alto = a; }, sentir = (a, s) => { animo = a; animoHasta = hace() + s; };
  const DORMIDO = ["Mmm… cinco minutos más.", "No hay nadie.", "Zzz… vendí dos tortas… zzz…", "Te escuché. Hacete el que no viste nada.", "¿Ya es lunes?", "Está desenchufado. Andate."];
  let orden = DORMIDO.slice().sort(() => Math.random() - .5);
  const retado = (() => { const n = Number(new URLSearchParams(location.search).get("t")); return Number.isInteger(n) && n > 0 && n < 100 ? n : 0; })();
  if (retado) $("dice").textContent = `A quien te lo pasó le llevó ${retado} ${retado === 1 ? "toque" : "toques"}. ¿Y a vos?`;

  function hora() {
    const d = new Date(), h = d.getHours(), t = `${h}:${String(d.getMinutes()).padStart(2, "0")}`, son = h === 1 ? "Es la" : "Son las";
    if (h < 6) return `${son} ${t} y vos acá, despertando robots.`;
    if (h < 12) return `${son} ${t}. Buen día, supongo.`;
    if (h < 20) return `${son} ${t}. Estaba en lo mejor de la siesta.`;
    return `${son} ${t}. Ahora no me duermo más.`;
  }
  function despertar() {
    despierto = true; document.body.classList.add("despierto"); abVa = [1, 1]; pestaneo = hace() + 1.6; ultimo = hace();
    sentir("susto", 1.1); saltar(130); tiembla = hace() + 1; bip([[523, 0], [784, .09], [1047, .18, .22]]);
    if (calmo) luzVa = 1; else [.8, .15, 1].forEach((v, i) => setTimeout(() => { if (despierto) luzVa = luz = v; }, i * 80));
    $("tocar").setAttribute("aria-label", "Hacerle cosquillas a Timai");
    decir("¡Lo despertaste!", hora()); $("abajo").hidden = false; contar(); menu();
    setTimeout(cookies, 9000);
  }
  function dormir() {
    despierto = false; toques = 0; faltan = 3 + Math.floor(Math.random() * 4); orden = DORMIDO.slice().sort(() => Math.random() - .5); document.body.classList.remove("despierto");
    abVa = [.02, .02]; miraVa = [0, 0]; luzVa = .24; animoHasta = marea = tiembla = 0; $("abajo").hidden = true; $("tocar").setAttribute("aria-label", "Tocar a Timai");
    decir("Se durmió otra vez.", "Le apagaste la luz. ¿Lo despertás de nuevo?"); bip([[523, 0], [392, .12], [262, .24, .3]]);
  }
  let llevo = 0;
  function tocar() {
    const T = hace(); ultimo = T;
    if (!despierto) {
      toques++; saltar(16); bip([[196, 0, .09]]);
      if (toques >= faltan) { llevo = toques; return despertar(); }
      const ojo = toques % 2; abVa = ojo ? [.02, .5] : [.42, .02]; setTimeout(() => { if (!despierto) abVa = [.02, .02]; }, 750);
      return decir(toques === 1 ? "Shhh." : toques === 2 ? "Dije que no." : "Bueno, seguí.", orden[(toques - 1) % orden.length]);
    }
    rapidos = rapidos.filter(t => T - t < 2).concat(T);
    if (rapidos.length >= 6) { rapidos = []; marea = T + 2.6; bip([[300, 0], [260, .1], [220, .2, .3]]); return decir("Pará, pará.", "Ahora me da vueltas la mesa."); }
    if (T < marea) return;
    sentir("feliz", 1.3); saltar(54); bip([[784, 0], [988, .08]]); decir("Ja, ja.", "Ahí tengo cosquillas. Probá con las cosas de la mesa.");
  }

  // ---- las cuatro cosas de la mesa
  const COSAS = {
    globo: ["Uruguay está de ese lado.", "Me hicieron ahí. Por eso digo «ta» y no «vale».", [.95, -.2]],
    compu: ["Ahí vivo yo.", "Lo de la mesa es el cuerpo que estamos armando. La app ya existe y es gratis.", [-.8, -1]],
    cuaderno: ["Ese cuaderno ya no lo uso.", "Me decís «vendí dos tortas a 300» y la cuenta la hago yo: 600.", [.2, 1]],
  };
  const contar = () => $("cuenta").textContent = vistos.size < 4 ? `Encontraste ${vistos.size} de las 4 cosas que se pueden tocar` : "Encontraste todo. Casi nadie prueba con la lámpara.";
  for (const id of Object.keys(COSAS)) $(id).onclick = () => { if (!despierto) return; const [a, b, m] = COSAS[id]; ultimo = hace(); vistos.add(id); miraVa = m; saltar(26); bip([[659, 0], [880, .09]]); decir(a, b); contar(); };
  $("lampara").onclick = () => { if (despierto) { vistos.add("lampara"); dormir(); } };

  // ---- charla corta: respuestas escritas a mano, para que salgan al toque
  const CHISTES = [["¿Qué le dice un robot a otro?", "Nada, no hay wifi."], ["Fui al médico.", "Me dijo que me apague y me vuelva a prender."], ["Quise hacer dieta.", "Pero me encantan las galletitas del navegador."]];
  let ch = 0;
  function menu() {
    poner({ dice: "Un chiste", hace: () => { const [a, b] = CHISTES[ch++ % CHISTES.length]; sentir("feliz", 2.4); saltar(40); bip([[587, 0], [740, .1], [880, .2]]); decir(a, b); } },
      { dice: "¿Para qué servís?", si: true, hace: sirve },
      { dice: "Pasalo", hace: compartir });
  }
  function sirve() {
    ultimo = hace(); miraVa = [0, .9]; decir("¿Qué te hace falta hoy?", "Se usa acá mismo, gratis y sin registrarte."); $("cuenta").textContent = "";
    poner({ dice: "Vendo cosas", chico: "Una caja para el celular: ventas, gastos y fiado", va: "/caja?utm_source=robot" },
      { dice: "Tengo que estudiar", chico: "Cargás preguntas y respuestas, y te toma la lección", va: "/tarjetas-para-estudiar?utm_source=robot" },
      { dice: "Busco trabajo", chico: "Un currículum en PDF, también si nunca trabajaste", va: "/curriculum?utm_source=robot" },
      { dice: "Volver a la mesa", hace: () => { decir("Acá estoy.", "Probá con las cosas de la mesa."); contar(); menu(); } });
  }
  async function compartir() {
    const url = `https://timaitec.com/robot?t=${llevo}`, text = `Me llevó ${llevo} ${llevo === 1 ? "toque" : "toques"} despertarlo. ¿Y a vos?`;
    try { if (navigator.share) { await navigator.share({ text, url }); return; } } catch (e) { if (e.name === "AbortError") return; }
    try { await navigator.clipboard.writeText(text + " " + url); decir("Copiado.", "Pegalo en el chat de quien quieras."); } catch (e) { decir("Pasale este enlace:", url.replace("https://", "")); }
  }
  // El aviso de cookies espera: hasta que alguien elige, no se guarda ni se cuenta nada.
  let pedido = false;
  function cookies() { if (pedido) return; pedido = true; const s = document.createElement("script"); s.src = "sitio.js?v=25"; document.body.append(s); }
  if (/(?:^|; )timai_consent=/.test(document.cookie)) cookies();

  addEventListener("pointermove", e => { if (!despierto) return; ultimo = hace(); const x = ox + 460 * esc, y = oy + 800 * esc; miraVa = [lim((e.clientX - x) / (innerWidth * .45), -1, 1), lim((e.clientY - y) / (innerHeight * .4), -1, 1)]; });
  $("tocar").onclick = tocar; addEventListener("resize", acomodar); acomodar(); cuadro();
})();
