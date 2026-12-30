"use strict";
// El visor de piezas: girar, acercar, cortar y sacar foto. WebGL a mano, sin nada de afuera. Milímetros, z para arriba.

class Visor3D {
  constructor(lienzo, { cama = 256, quieto = false, suelto = false } = {}) {
    this.c = lienzo; this.cama = cama; this.quieto = quieto; this.suelto = suelto;   // suelto: en una página, la rueda y el dedo para arriba siguen moviendo la página
   
    this.giro = -0.62; this.alto = 0.46; this.dist = 200; this.mira = [0, 0, 20]; this.corte = null; this.elegido = null; this.cuerpos = [];
    const g = this.g = lienzo.getContext("webgl2", { antialias: true, preserveDrawingBuffer: false, alpha: true, premultipliedAlpha: true });
    if (!g) throw new Error("Esta PC no me deja mostrar cosas en 3D.");
    this.preparar();
    lienzo.addEventListener("webglcontextlost", (e) => { e.preventDefault(); });
    lienzo.addEventListener("webglcontextrestored", () => { this.preparar(); const l = this.cuerpos; this.cuerpos = []; this.poner(l.map((x) => x.origen), false); });
    if (!quieto) this.manos();
    this.mirar = new ResizeObserver(() => this.pintar());
    this.mirar.observe(lienzo);
  }
  preparar() {
    const g = this.g, hacer = (v, f) => { const p = g.createProgram(); for (const [t, s] of [[g.VERTEX_SHADER, v], [g.FRAGMENT_SHADER, f]]) { const x = g.createShader(t); g.shaderSource(x, `#version 300 es\nprecision highp float;\n${s}`); g.compileShader(x); if (!g.getShaderParameter(x, g.COMPILE_STATUS) && !g.isContextLost()) throw new Error(g.getShaderInfoLog(x)); g.attachShader(p, x); } g.linkProgram(p); return p; };
    this.pp = hacer("in vec3 p; in vec3 n; uniform mat4 m; out vec3 q; out vec3 w; void main(){ q=p; w=n; gl_Position=m*vec4(p,1.); }",
      `in vec3 q; in vec3 w; out vec4 o; uniform vec3 color; uniform vec3 ojo; uniform float corte; uniform float marca;
       void main(){ if(q.z>corte) discard; vec3 v=normalize(ojo-q);
         if(!gl_FrontFacing && corte<1e8){ float r=step(.5,fract((q.x+q.y+q.z)*.18)); o=vec4(mix(color,vec3(1.),.35+.12*r),1.); return; }
         vec3 n=normalize(w); if(dot(n,v)<0.) n=-n;
         vec3 l1=normalize(vec3(-.45,-.6,.85)), l2=normalize(vec3(.8,.35,.3));
         float d=.36+.24*n.z*.5+.12+.52*max(dot(n,l1),0.)+.16*max(dot(n,l2),0.);
         float s=pow(max(dot(n,normalize(l1+v)),0.),42.)*.16;
         vec3 c=color*d+s; c=mix(c,vec3(1.),marca*.22*(1.-abs(dot(n,v)))+marca*.1); o=vec4(pow(clamp(c,0.,1.),vec3(.95)),1.); }`);
    this.pl = hacer("in vec3 p; uniform mat4 m; out vec3 q; void main(){ q=p; gl_Position=m*vec4(p,1.); }",
      "in vec3 q; out vec4 o; uniform vec4 color; uniform float lado; void main(){ float a=color.a; if(lado>0.){ float r=length(q.xy)/lado; a*=1.-smoothstep(.5,1.3,r); } o=vec4(color.rgb*a,a); }");
    const L = [], h = this.cama / 2;
    for (let i = 0; i <= 25; i++) { const x = -h + (this.cama * i) / 25; L.push(x, -h, 0, x, h, 0, -h, x, 0, h, x, 0); }
    this.reja = this.vao(this.pl, { p: new Float32Array(L) }); this.reja.n = L.length / 3;
  }
  vao(p, datos) { const g = this.g, v = g.createVertexArray(), b = []; g.bindVertexArray(v); for (const [k, d] of Object.entries(datos)) { const x = g.createBuffer(), i = g.getAttribLocation(p, k); g.bindBuffer(g.ARRAY_BUFFER, x); g.bufferData(g.ARRAY_BUFFER, d, g.STATIC_DRAW); g.enableVertexAttribArray(i); g.vertexAttribPointer(i, 3, g.FLOAT, false, 0, 0); b.push(x); } g.bindVertexArray(null); return { v, b }; }

  // Cada esquina lleva la normal promedio de sus caras parecidas: lo curvo se ve curvo y los filos, filosos.
  static normales({ v, t }) {
    const nt = t.length / 3, N = new Float32Array(nt * 4), cuantos = new Uint32Array(v.length / 3 + 1), P = new Float32Array(nt * 9), Q = new Float32Array(nt * 9);
    for (let i = 0; i < nt; i++) { const n = Pieza3D.normal(v, t[i * 3], t[i * 3 + 1], t[i * 3 + 2]); N.set(n, i * 4); for (let k = 0; k < 3; k++) cuantos[t[i * 3 + k] + 1]++; }
    for (let i = 1; i < cuantos.length; i++) cuantos[i] += cuantos[i - 1];
    const lista = new Uint32Array(t.length), sigue = cuantos.slice();
    for (let i = 0; i < t.length; i++) lista[sigue[t[i]]++] = (i / 3) | 0;
    for (let i = 0; i < nt; i++) for (let k = 0; k < 3; k++) {
      const a = t[i * 3 + k], o = (i * 3 + k) * 3; let x = 0, y = 0, z = 0;
      for (let q = cuantos[a]; q < cuantos[a + 1]; q++) { const j = lista[q] * 4; if (N[j] * N[i * 4] + N[j + 1] * N[i * 4 + 1] + N[j + 2] * N[i * 4 + 2] > 0.85) { x += N[j] * N[j + 3]; y += N[j + 1] * N[j + 3]; z += N[j + 2] * N[j + 3]; } }
      if (!x && !y && !z) { x = N[i * 4]; y = N[i * 4 + 1]; z = N[i * 4 + 2]; }
      P[o] = v[a * 3]; P[o + 1] = v[a * 3 + 1]; P[o + 2] = v[a * 3 + 2]; Q[o] = x; Q[o + 1] = y; Q[o + 2] = z;
    }
    return { p: P, n: Q };
  }
  poner(cuerpos, encuadrar = true) {
    for (const c of this.cuerpos) { this.g.deleteVertexArray(c.v); c.b.forEach((b) => this.g.deleteBuffer(b)); }
    this.cuerpos = cuerpos.map((c) => { const d = Visor3D.normales(c.malla); return { ...this.vao(this.pp, d), n: d.p.length / 3, id: c.id, color: c.color, origen: c, caja: c.info.caja }; });
    if (encuadrar) this.encuadrar(); else this.pintar();
  }
  get caja() { return this.cuerpos.reduce((a, { caja: b }) => a.map((v, i) => (i < 3 ? Math.min : Math.max)(v, b[i])), [1e9, 1e9, 1e9, -1e9, -1e9, -1e9]); }
  encuadrar() {
    if (!this.cuerpos.length) return this.pintar();
    const b = this.caja; this.mira = [0, 1, 2].map((i) => (b[i] + b[i + 3]) / 2);
    const r = Math.hypot(b[3] - b[0], b[4] - b[1], b[5] - b[2]) / 2, k = Math.min(1, this.c.clientWidth / Math.max(1, this.c.clientHeight));
    this.dist = Math.max(8, (r / Math.sin(0.33) / Math.max(0.35, k)) * 1.02); this.pintar();
  }
  vista(cual) { [this.giro, this.alto] = { frente: [0, 0], costado: [Math.PI / 2, 0], arriba: [0, 1.5707], normal: [-0.62, 0.46] }[cual]; this.encuadrar(); }
  matriz() {
    const { giro: a, alto: b, dist: d, mira: t } = this, w = this.c.width, h = this.c.height, ojo = [t[0] + Math.sin(a) * Math.cos(b) * d, t[1] - Math.cos(a) * Math.cos(b) * d, t[2] + Math.sin(b) * d];
    const der = [Math.cos(a), Math.sin(a), 0], z = [(ojo[0] - t[0]) / d, (ojo[1] - t[1]) / d, (ojo[2] - t[2]) / d], arr = [z[1] * der[2] - z[2] * der[1], z[2] * der[0] - z[0] * der[2], z[0] * der[1] - z[1] * der[0]], f = 1 / Math.tan(0.33), cerca = d / 60, lejos = d * 12 + 800, e = (v) => -(v[0] * ojo[0] + v[1] * ojo[1] + v[2] * ojo[2]);
    const V = [der[0], arr[0], z[0], 0, der[1], arr[1], z[1], 0, der[2], arr[2], z[2], 0, e(der), e(arr), e(z), 1], P = [(f * h) / w, 0, 0, 0, 0, f, 0, 0, 0, 0, (lejos + cerca) / (cerca - lejos), -1, 0, 0, (2 * lejos * cerca) / (cerca - lejos), 0], m = new Float32Array(16);
    for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) m[i * 4 + j] = P[j] * V[i * 4] + P[4 + j] * V[i * 4 + 1] + P[8 + j] * V[i * 4 + 2] + P[12 + j] * V[i * 4 + 3];
    return { m, ojo, der, arr };
  }
  pintar() { if (!this.pide) this.pide = requestAnimationFrame(() => { this.pide = 0; if (this.c.isConnected || this.quieto) this.ya(); }); }
  ya(w, h, reja = true) {
    const g = this.g, k = Math.min(2, devicePixelRatio || 1);
    if (this.muerto || g.isContextLost()) return;
    w ||= Math.round(this.c.clientWidth * k); h ||= Math.round(this.c.clientHeight * k);
    if (!w || !h) return;
    if (this.c.width !== w || this.c.height !== h) { this.c.width = w; this.c.height = h; }
    const { m, ojo } = this.matriz(), rgb = (c) => [1, 3, 5].map((i) => parseInt((c || "#0f766e").slice(i, i + 2), 16) / 255), u = (p, n) => g.getUniformLocation(p, n);
    g.viewport(0, 0, w, h); g.clearColor(0, 0, 0, 0); g.clear(g.COLOR_BUFFER_BIT | g.DEPTH_BUFFER_BIT); g.enable(g.DEPTH_TEST);
    g.useProgram(this.pp); g.uniformMatrix4fv(u(this.pp, "m"), false, m); g.uniform3fv(u(this.pp, "ojo"), ojo); g.uniform1f(u(this.pp, "corte"), this.corte ?? 1e9);
    for (const c of this.cuerpos) { g.uniform3fv(u(this.pp, "color"), rgb(c.color)); g.uniform1f(u(this.pp, "marca"), this.elegido === c.id ? 1 : 0); g.bindVertexArray(c.v); g.drawArrays(g.TRIANGLES, 0, c.n); }
    if (reja) { const t = rgb(this.linea || "#8a9296"); g.useProgram(this.pl); g.enable(g.BLEND); g.blendFunc(g.ONE, g.ONE_MINUS_SRC_ALPHA); g.uniformMatrix4fv(u(this.pl, "m"), false, m); g.uniform4f(u(this.pl, "color"), ...t, 0.38); g.uniform1f(u(this.pl, "lado"), this.cama * 0.55); g.bindVertexArray(this.reja.v); g.drawArrays(g.LINES, 0, this.reja.n); g.disable(g.BLEND); }
    g.bindVertexArray(null);
  }
  foto(w = 420, h = 300, tipo = "image/webp") {
    const antes = [this.giro, this.alto, this.dist, this.mira, this.corte, this.elegido], c = this.c, f = document.createElement("canvas"), b = this.caja, r = Math.hypot(b[3] - b[0], b[4] - b[1], b[5] - b[2]) / 2;
    [this.giro, this.alto, this.corte, this.elegido] = [-0.62, 0.46, null, null]; this.mira = [0, 1, 2].map((i) => (b[i] + b[i + 3]) / 2); this.dist = (r / Math.sin(0.33)) * 0.98;
    this.ya(w, h, false); f.width = w; f.height = h; f.getContext("2d").drawImage(c, 0, 0);
    [this.giro, this.alto, this.dist, this.mira, this.corte, this.elegido] = antes; if (!this.quieto) this.ya();
    return f.toDataURL(tipo, 0.86);
  }
  manos() {
    const c = this.c, dedos = new Map(); let antes = null;
    const mover = (dx, dy) => { const { der, arr } = this.matriz(), k = (this.dist * 2 * Math.tan(0.33)) / c.clientHeight; this.mira = this.mira.map((v, i) => v - der[i] * dx * k + arr[i] * dy * k); };
    c.tabIndex = 0; c.setAttribute("role", "img"); c.style.touchAction = this.suelto ? "pan-y" : "none";
    c.addEventListener("contextmenu", (e) => e.preventDefault());
    c.addEventListener("pointerdown", (e) => { c.setPointerCapture(e.pointerId); dedos.set(e.pointerId, [e.clientX, e.clientY]); antes = null; });
    const soltar = (e) => { dedos.delete(e.pointerId); antes = null; };
    c.addEventListener("pointerup", soltar); c.addEventListener("pointercancel", soltar);
    c.addEventListener("pointermove", (e) => {
      const p = dedos.get(e.pointerId);
      if (!p) return;
      const dx = e.clientX - p[0], dy = e.clientY - p[1]; dedos.set(e.pointerId, [e.clientX, e.clientY]);
      if (dedos.size > 1) { const [a, b] = [...dedos.values()], l = Math.hypot(a[0] - b[0], a[1] - b[1]); if (antes) this.dist = Math.min(4000, Math.max(6, (this.dist * antes) / l)); antes = l; mover(dx / 2, dy / 2); }
      else if (e.buttons & 6 || e.shiftKey) mover(dx, dy);
      else { this.giro -= dx * 0.008; this.alto = Math.max(-1.5707, Math.min(1.5707, this.alto + dy * 0.008)); }
      this.pintar();
    });
    c.addEventListener("wheel", (e) => { if (this.suelto && !e.ctrlKey) return; e.preventDefault(); this.dist = Math.min(4000, Math.max(6, this.dist * Math.exp(Math.sign(e.deltaY) * Math.min(120, Math.abs(e.deltaY)) * 0.0012))); this.pintar(); }, { passive: false });
    c.addEventListener("dblclick", () => this.encuadrar());
    c.addEventListener("keydown", (e) => { const d = { ArrowLeft: [0.12, 0], ArrowRight: [-0.12, 0], ArrowUp: [0, 0.12], ArrowDown: [0, -0.12] }[e.key]; if (d) { this.giro += d[0]; this.alto = Math.max(-1.5707, Math.min(1.5707, this.alto + d[1])); } else if (e.key === "+" || e.key === "-") this.dist *= e.key === "+" ? 0.88 : 1.14; else return; e.preventDefault(); e.stopPropagation(); this.pintar(); });
  }
  cerrar() { this.muerto = true; this.mirar.disconnect(); cancelAnimationFrame(this.pide); this.g.getExtension("WEBGL_lose_context")?.loseContext(); }
}
