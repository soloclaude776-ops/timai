"use strict";
// Matemática: la IA escribe fórmulas en LaTeX, \( x^{2} \), y acá se vuelven fórmulas de verdad (MathML, que ya viene en el navegador),
// texto común («x² + 1») o palabras para leer en voz alta. Nunca HTML crudo: todo entra como texto.
const Mate = (() => {
  const SIGNOS = {
    times: "×", cdot: "·", div: "÷", pm: "±", mp: "∓", le: "≤", leq: "≤", leqslant: "≤", ge: "≥", geq: "≥", geqslant: "≥", ne: "≠", neq: "≠", approx: "≈", equiv: "≡", sim: "∼", simeq: "≃", cong: "≅", ll: "≪", gg: "≫",
    to: "→", rightarrow: "→", longrightarrow: "⟶", xrightarrow: "→", Rightarrow: "⇒", implies: "⟹", iff: "⇔", Leftrightarrow: "⇔", leftarrow: "←", Leftarrow: "⇐", leftrightarrow: "↔", mapsto: "↦", rightleftharpoons: "⇌", uparrow: "↑", downarrow: "↓",
    in: "∈", notin: "∉", ni: "∋", subset: "⊂", subseteq: "⊆", supset: "⊃", supseteq: "⊇", cup: "∪", cap: "∩", setminus: "∖", emptyset: "∅", varnothing: "∅", forall: "∀", exists: "∃", neg: "¬", lnot: "¬", land: "∧", wedge: "∧", lor: "∨", vee: "∨",
    partial: "∂", nabla: "∇", sum: "∑", prod: "∏", int: "∫", iint: "∬", oint: "∮", degree: "°", circ: "∘", bullet: "•", angle: "∠", triangle: "△", perp: "⊥", parallel: "∥", mid: "|", vert: "|", lvert: "|", rvert: "|", Vert: "‖", "|": "‖",
    ldots: "…", dots: "…", cdots: "⋯", vdots: "⋮", ddots: "⋱", therefore: "∴", because: "∵", prime: "′", propto: "∝", ast: "∗", star: "⋆", oplus: "⊕", otimes: "⊗", langle: "⟨", rangle: "⟩", lfloor: "⌊", rfloor: "⌋", lceil: "⌈", rceil: "⌉",
    lbrace: "{", rbrace: "}", "{": "{", "}": "}", "%": "%", "$": "$", "#": "#", "&": "&", _: "_", colon: ":", checkmark: "✓", square: "□" };
  const LETRAS = { infty: "∞", hbar: "ℏ", ell: "ℓ", alpha: "α", beta: "β", gamma: "γ", delta: "δ", epsilon: "ϵ", varepsilon: "ε", zeta: "ζ", eta: "η", theta: "θ", vartheta: "ϑ", iota: "ι", kappa: "κ", lambda: "λ", mu: "μ", nu: "ν", xi: "ξ", pi: "π", rho: "ρ",
    sigma: "σ", tau: "τ", upsilon: "υ", phi: "ϕ", varphi: "φ", chi: "χ", psi: "ψ", omega: "ω", Gamma: "Γ", Delta: "Δ", Theta: "Θ", Lambda: "Λ", Xi: "Ξ", Pi: "Π", Sigma: "Σ", Phi: "Φ", Psi: "Ψ", Omega: "Ω", Re: "ℜ", Im: "ℑ" };
  const FUNCIONES = new Set("sin cos tan sen tg cot sec csc arcsin arccos arctan arcsen sinh cosh tanh ln log exp lim max min sup inf det dim gcd mcd mcm deg arg ker".split(" "));
  const ESPACIOS = { ",": .17, ":": .22, ";": .28, " ": .28, "!": 0, quad: 1, qquad: 2, enspace: .5, thinspace: .17 };
  const LETRERO = new Set("text textrm textbf textit textsf mathrm mathbf mathit mathsf operatorname mbox bold bm boldsymbol mathcal mathscr mathfrak".split(" "));
  const NADA = new Set("displaystyle textstyle scriptstyle limits nolimits nonumber notag middle big Big bigg Bigg bigl bigr Bigl Bigr biggl biggr hline allowbreak".split(" "));
  const ENCIMA = { overline: "‾", bar: "‾", vec: "→", overrightarrow: "→", hat: "^", widehat: "^", tilde: "~", widetilde: "~", dot: "˙", ddot: "¨", overbrace: "⏞" };
  const DOBLES = { R: "ℝ", N: "ℕ", Z: "ℤ", Q: "ℚ", C: "ℂ", P: "ℙ" };
  const CERCO = { pmatrix: "()", bmatrix: "[]", Bmatrix: "{}", vmatrix: "||", Vmatrix: "‖‖", cases: "{" };
  const fila = (h) => (h.length === 1 ? h[0] : { t: "fila", h });

  function leer(s) {
    let i = 0, hondo = 0, recto = 0;
    const blanco = () => { while (/\s/.test(s[i] || "")) i++; };
    const orden = () => { const m = /^\\([A-Za-z]+\*?|[\s\S])/.exec(s.slice(i, i + 40)); if (!m) { i++; return ""; } i += m[0].length; return m[1].replace("*", ""); };
    const crudo = () => {   // lo que hay entre llaves, tal cual (para \text)
      blanco();
      if (s[i] !== "{") return s[i++] || "";
      let n = 0, j = i;
      for (; j < s.length; j++) { if (s[j] === "\\") j++; else if (s[j] === "{") n++; else if (s[j] === "}" && !--n) break; }
      const r = s.slice(i + 1, j); i = j + 1; return r;
    };
    const uno = () => { blanco(); if (s[i] === "{") { i++; const r = varios("}"); i++; return r; } return pieza() || { t: "fila", h: [] }; };
    const cerco = () => { blanco(); if (s[i] === "\\") return SIGNOS[orden()] || ""; const c = s[i++] || ""; return c === "." ? "" : c; };
    function varios(fin) {
      if (++hondo > 40) throw new Error("muy hondo");
      const h = [];
      for (;;) {
        blanco();
        if (i >= s.length || s[i] === fin) break;
        if (fin === "fin" && (s[i] === "&" || s.startsWith("\\\\", i) || s.startsWith("\\end", i))) break;
        if (fin === "right" && s.startsWith("\\right", i) && !/[a-z]/i.test(s[i + 6] || "")) break;
        const antes = i, p = pieza(h);
        if (p) h.push(p);
        if (i === antes) i++;
      }
      hondo--;
      return fila(h);
    }
    function tabla(nombre) {
      if (nombre === "array") crudo();
      const filas = [[]];
      while (i < s.length) {
        filas.at(-1).push(varios("fin"));
        if (s[i] === "&") i++;
        else if (s.startsWith("\\\\", i)) { i += 2; blanco(); if (/^\[[\d.]+\w+\]/.test(s.slice(i, i + 12))) i = s.indexOf("]", i) + 1; filas.push([]); }
        else if (s.startsWith("\\end", i)) { i += 4; crudo(); break; }
        else i++;
      }
      return { t: "tabla", nombre, filas: filas.filter((f) => f.some((c) => c.t !== "fila" || c.h.length)) };
    }
    function pieza(antes = []) {
      const c = s[i];
      if (c === "^" || c === "_" || c === "'") {
        const base = antes.pop() || { t: "fila", h: [] }, n = base.t === "alto" && !(c === "_" ? base.abajo : base.arriba) ? base : { t: "alto", base };
        i++;
        if (c === "'") { while (s[i] === "'") i++; n.arriba = { t: "signo", v: "′" }; } else n[c === "_" ? "abajo" : "arriba"] = uno();
        return n;
      }
      if (c === "{") return uno();
      if (c === "}") { i++; return null; }
      if (c === "~") { i++; return { t: "aire", v: .28 }; }
      if (c === "&") { i++; return null; }
      let m = /^\d+(?:(?:[.,]|\{,\})\d+)*/.exec(s.slice(i, i + 60));
      if (m) { i += m[0].length; return { t: "numero", v: m[0].replace(/[{}]/g, "") }; }
      if (/\p{L}/u.test(c)) { i++; return { t: "letra", v: c, recto: recto > 0 }; }
      if (c !== "\\") { i++; return { t: "signo", v: c === "-" ? "−" : c === "*" ? "·" : c }; }
      if (s.startsWith("\\\\", i)) { i += 2; return { t: "corte" }; }
      const o = orden();
      if (/^[dtc]?frac$/.test(o)) return { t: "frac", a: uno(), b: uno() };
      if (/^[dt]?binom$/.test(o)) return { t: "cerco", a: "(", b: ")", x: { t: "tabla", nombre: "matrix", filas: [[uno()], [uno()]] } };
      if (o === "sqrt") { blanco(); let n = null; if (s[i] === "[") { i++; n = varios("]"); i++; } return { t: "raiz", n, x: uno() }; }
      if (o === "left") { const a = cerco(), x = varios("right"); if (s.startsWith("\\right", i)) i += 6; return { t: "cerco", a, b: cerco(), x }; }
      if (o === "right") { cerco(); return null; }
      if (o === "begin") { const n = crudo().replace("*", ""), t = tabla(n); return CERCO[n] ? { t: "cerco", a: CERCO[n][0], b: CERCO[n][1] || "", x: t } : t; }
      if (o === "end") { crudo(); return null; }
      if (o === "mathbb") return { t: "letra", v: [...crudo()].map((x) => DOBLES[x] || x).join("") };
      if (/^(math|bold|bm)/.test(o) && LETRERO.has(o) && /^\s*\{[^{}]*[\\^_]/.test(s.slice(i, i + 400))) { recto++; const x = uno(); recto--; return x; }   // \mathrm{CH_4 + …}: adentro hay más fórmula
      if (LETRERO.has(o)) return { t: "texto", v: crudo().replace(/\\([%$#&_{} ])/g, "$1").replace(/\\[a-z]+\s*|[{}$]/gi, ""), gordo: /bf|bold|bm/.test(o) };
      if (o === "ce") return { t: "fila", h: [...crudo().matchAll(/([A-Za-z)\]])(\d+)|->|[\s\S]/g)].map((x) => x[1] ? { t: "alto", base: { t: "texto", v: x[1] }, abajo: { t: "numero", v: x[2] } } : { t: "texto", v: x[0] === "->" ? " → " : x[0] }) };
      if (ENCIMA[o]) return { t: "encima", v: ENCIMA[o], x: uno() };
      if (o === "underline" || o === "underbrace" || o === "cancel" || o === "phantom") return uno();
      if (o === "boxed" || o === "fbox") return { t: "marco", x: uno() };
      if (o === "textcolor" || o === "color") { crudo(); return null; }
      if (o === "tag" || o === "label") { crudo(); return null; }
      if (o === "not") { const x = pieza(); return x?.v === "=" ? { t: "signo", v: "≠" } : x?.v === "∈" ? { t: "signo", v: "∉" } : x; }
      if (o === "bmod" || o === "mod" || o === "pmod") return { t: "funcion", v: "mod" };
      if (o in ESPACIOS) return { t: "aire", v: ESPACIOS[o] };
      if (NADA.has(o)) return null;
      if (FUNCIONES.has(o)) return { t: "funcion", v: o };
      if (Object.hasOwn(LETRAS, o)) return { t: "letra", v: LETRAS[o] };
      if (Object.hasOwn(SIGNOS, o)) return { t: "signo", v: SIGNOS[o] };
      return { t: "texto", v: o };
    }
    return varios("");
  }

  // ---- fórmula para ver
  const m = (tag, props, ...h) => { const n = document.createElementNS("http://www.w3.org/1998/Math/MathML", tag); for (const [k, v] of Object.entries(props || {})) n.setAttribute(k, v); n.append(...h.filter((x) => x != null)); return n; };
  const DEBAJO = /^(?:∑|∏|lim|max|min|sup|inf)$/;
  function ver(n) {
    if (n.t === "fila") {
      if (n.h.some((x) => x.t === "corte")) return ver({ t: "tabla", nombre: "gathered", filas: n.h.reduce((f, x) => (x.t === "corte" ? f.push([]) : f.at(-1).push(x), f), [[]]).map((f) => [fila(f)]) });
      return m("mrow", null, ...n.h.map((x, k) => {   // el menos de «= −5» va pegado al número
        const antes = n.h.slice(0, k).findLast((y) => y.t !== "aire");
        return x.t === "signo" && /^[−+±]$/.test(x.v) && (!antes || (antes.t === "signo" && !/^[)\]}|!%′°]$/.test(antes.v))) ? m("mo", { form: "prefix", lspace: "0", rspace: "0" }, x.v) : ver(x);
      }));
    }
    if (n.t === "letra") return m("mi", n.recto ? { mathvariant: "normal" } : null, n.v);
    if (n.t === "numero") return m("mn", null, n.v);
    if (n.t === "signo") return m("mo", /^[|‖]$/.test(n.v) ? { stretchy: "false", lspace: "0", rspace: "0" } : null, n.v);
    if (n.t === "texto") return m("mtext", n.gordo ? { style: "font-weight:700" } : null, n.v.replace(/^ | $/g, "\u00a0"));
    if (n.t === "funcion") return m("mrow", null, m("mi", null, n.v), m("mspace", { width: ".14em" }));
    if (n.t === "aire") return m("mspace", { width: `${n.v}em` });
    if (n.t === "frac") return m("mfrac", null, ver(n.a), ver(n.b));
    if (n.t === "raiz") return n.n ? m("mroot", null, ver(n.x), ver(n.n)) : m("msqrt", null, ver(n.x));
    if (n.t === "encima") return m("mover", { accent: "true" }, ver(n.x), m("mo", { stretchy: String(!/[\^~˙¨]/.test(n.v)) }, n.v));
    if (n.t === "marco") return m("mrow", { class: "mate-marco" }, ver(n.x));
    if (n.t === "cerco") return m("mrow", null, n.a ? m("mo", { stretchy: "true", form: "prefix" }, n.a) : null, ver(n.x), n.b ? m("mo", { stretchy: "true", form: "postfix" }, n.b) : null);
    if (n.t === "alto") {
      const b = n.base.t === "funcion" ? m("mi", null, n.base.v) : ver(n.base), d = DEBAJO.test(n.base.v || "") ? ["munder", "mover", "munderover"] : ["msub", "msup", "msubsup"];
      return n.abajo && n.arriba ? m(d[2], null, b, ver(n.abajo), ver(n.arriba)) : n.abajo ? m(d[0], null, b, ver(n.abajo)) : m(d[1], null, b, ver(n.arriba));
    }
    if (n.t === "tabla") {
      const lado = /align|split|eqnarray/.test(n.nombre), izq = n.nombre === "cases";
      return m("mtable", { displaystyle: String(!/matrix|array/.test(n.nombre)) }, ...n.filas.map((f) => m("mtr", null, ...f.map((c, k) => m("mtd", { style: `text-align:${lado ? (k % 2 ? "left" : "-webkit-right") : izq ? "left" : "center"};${lado ? "padding-inline:0" : ""}` }, ver(c))))));
    }
    return m("mrow");
  }

  // ---- fórmula en letras: para copiar, Word y la voz
  const SUBE = Object.fromEntries([..."0123456789+-−=()ni"].map((c, k) => [c, [..."⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁻⁼⁽⁾ⁿⁱ"][k]])), BAJA = Object.fromEntries([..."0123456789+-−=()aeoxn"].map((c, k) => [c, [..."₀₁₂₃₄₅₆₇₈₉₊₋₋₌₍₎ₐₑₒₓₙ"][k]]));
  const chico = (t, mapa, marca) => { const l = [...t.replace(/ /g, "")]; return l.length && l.every((c) => mapa[c]) ? l.map((c) => mapa[c]).join("") : l.length > 1 ? `${marca}(${t})` : marca + t; };
  const solo = (t) => (/^[\p{L}\d.,√′₀-₉⁰-⁹²³¹]+$/u.test(t) ? t : `(${t})`);
  const DICHO = { "×": "por", "·": "por", "÷": "dividido", "=": "igual a", "+": "más", "−": "menos", "±": "más o menos", "≤": "menor o igual que", "≥": "mayor o igual que", "<": "menor que", ">": "mayor que", "≠": "distinto de", "≈": "aproximadamente", "→": "tiende a", "⇒": "entonces",
    "⟹": "entonces", "∞": "infinito", "∑": "la suma de", "∫": "la integral de", "∈": "pertenece a", "°": "grados", "/": "sobre", "|": ",", "(": ",", ")": ",", "[": ",", "]": ",", "{": ",", "}": "," };
  function decir(n, voz) {
    const d = (x) => decir(x, voz);
    if (n.t === "fila") return n.h.map(d).join("").replace(/ {2,}/g, " ").trim();
    if (n.t === "signo") {
      if (voz) return ` ${DICHO[n.v] ?? n.v} `;
      return /[=+−×÷±≤≥<>≠≈≡→⇒⟹⇔←↔⇌∈∪∩⊂∧∨·]/.test(n.v) ? ` ${n.v} ` : n.v === "," ? ", " : n.v;
    }
    if (n.t === "letra") return voz ? ` ${DICHO[n.v] || n.v} ` : n.v;
    if (n.t === "numero" || n.t === "texto") return n.v;
    if (n.t === "funcion") return ` ${n.v} `;
    if (n.t === "aire") return n.v ? " " : "";
    if (n.t === "corte") return "\n";
    if (n.t === "frac") return voz ? `${d(n.a)} sobre ${d(n.b)}` : `${solo(d(n.a))}/${solo(d(n.b))}`;
    if (n.t === "raiz") return voz ? ` raíz ${n.n ? `${d(n.n)} ` : ""}de ${d(n.x)}` : `${n.n ? chico(d(n.n), SUBE, "") : ""}√${solo(d(n.x))}`;
    if (n.t === "encima") return n.v === "→" && voz ? `vector ${d(n.x)}` : d(n.x);
    if (n.t === "marco") return d(n.x);
    if (n.t === "cerco") return voz ? ` ${d(n.x)} ` : `${n.a}${d(n.x)}${n.b}`;
    if (n.t === "alto") {
      const b = d(n.base).trim(), a = n.arriba && d(n.arriba).trim(), s = n.abajo && d(n.abajo).trim();
      if (voz) return `${b}${s ? ` ${n.base.v === "lim" ? "cuando" : "sub"} ${s}` : ""}${a === "2" ? " al cuadrado" : a === "3" ? " al cubo" : a === "∘" ? " grados" : a === "′" ? " prima" : a ? ` a la ${a}` : ""} `;
      return b + (s ? chico(s, BAJA, "_") : "") + (a ? (a === "∘" ? "°" : a === "′" ? "′" : chico(a, SUBE, "^")) : "");
    }
    if (n.t === "tabla") return n.filas.map((f) => f.map(d).join(/align|split|cases/.test(n.nombre) ? " " : ", ")).join(/align|split|gather|cases/.test(n.nombre) ? "\n" : "; ");
    return "";
  }

  // `$ 500 y $ 300` es plata: con un solo signo pesos hace falta que parezca una cuenta
  const cuenta = (t) => /[\\^_]/.test(t) || (/^[\w+\-*/=<>()., |]{1,60}$/.test(t) && /[a-z]/i.test(t) && !/[a-z]{3,}/i.test(t) && !/^\d[\d.,]*\s*(?:y|a|o|e|u|c|\/)?\s*[a-z]*\s*$/i.test(t));
  const RE = String.raw`\\\(([\s\S]+?)\\\)|\\\[([\s\S]+?)\\\]|\$\$([^$]+?)\$\$|(?<![\w\\$])\$(?=[^\s$])([^$\n]*[^\s$\\])\$(?![\w$])`;
  return {
    RE, cuenta,
    nodo(l, bloque) {
      try {
        const n = m("math", bloque ? { display: "block" } : null, ver(leer(l)));
        n.dataset.plano = Mate.texto(l); n.setAttribute("aria-label", decir(leer(l), true).replace(/\s+/g, " ").trim());
        return n;
      } catch { return el("code", { textContent: l }); }
    },
    texto(l, voz) { try { return decir(leer(l), voz).split("\n").map((x) => x.replace(/\s+/g, " ").replace(/\b(sin|cos|tan|sen|ln|log|exp) \(/g, "$1(").replace(/(^|[([{=+−×·÷<>≤≥≠≈±,/]) ?− /g, (_, a) => (/[=+−×·÷<>≤≥≠≈±]/.test(a) ? `${a} −` : `${a}−`)).trim()).join("\n"); } catch { return l; } },
    // cada fórmula grande en un solo renglón, para que no la parta una lista
    juntar: (t) => (/\\\[|\$\$/.test(t) ? t.split(/(```[\s\S]*?(?:```|$))/).map((p, k) => (k % 2 ? p : p.replace(/\\\[[\s\S]{1,3000}?\\\]|\$\$[^$]{1,3000}?\$\$/g, (f) => f.replace(/\s*\n\s*/g, " ")))).join("") : t),
    // cambia las fórmulas de un texto entero; el código queda como está
    limpiar(t, voz) {
      return t.split(/(```[\s\S]*?(?:```|$)|`[^`\n]+`)/).map((p, k) => (k % 2 ? p : p.replace(/^(\s*\|.*)$/gm, (r) => r.replace(/\s*<br\s*\/?>\s*/gi, " ")).replace(/[ \t]*<br\s*\/?>[ \t]*\n?/gi, "\n").replace(new RegExp(RE, "g"), (todo, a, b, c, d) => (d && !cuenta(d) ? todo : Mate.texto(a || b || c || d, voz))))).join("");
    },
  };
})();
