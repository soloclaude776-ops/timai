"use strict";
// Ayuda: ejemplos de lo que se le puede pedir a Timai. Tocás uno y queda escrito en el chat, listo para cambiarlo o mandarlo.
// Regla: acá va solo lo que Timai hace de verdad. `pc` = solo en la PC; `modo` = el modo del chat que necesita; `ir` = abre una sección.

const AYUDA = [
  { ico: "chispa", titulo: "Crear", nota: "Aparece andando al lado del chat. Después tocás una parte y le pedís el cambio.", lista: [
    ["Haceme una página para un taller de bicicletas, con precios y un botón de WhatsApp"], ["Haceme un juego de memoria con animales del Uruguay"],
    ["Haceme una invitación de cumpleaños con cuenta regresiva"], ["Haceme un gráfico con estos datos: enero 120, febrero 95, marzo 160"]] },
  { ico: "libro", titulo: "Estudiar", nota: "Con cuestionarios y tarjetas que se contestan ahí mismo. En historia mira la enciclopedia y te dice de dónde lo sacó.", lista: [
    ["Tengo escrito de historia, tomame la lección sobre Artigas"], ["Tomame un cuestionario de 5 preguntas sobre la Revolución Industrial", { modo: "estudiar" }], ["Explicame las fracciones con ejemplos de la vida real", { modo: "estudiar" }],
    ["Haceme tarjetas para repasar verbos irregulares en inglés", { modo: "estudiar" }]] },
  { ico: "libro", titulo: "Repasar para un escrito", nota: "Tarjetas que vuelven justo antes de que te las olvides. Quedan en tu PC.", pc: true, lista: [
    ["Hacer tarjetas para estudiar", { ir: "#/repaso/nuevo" }], ["Hacer tarjetas de un PDF o un Word", { ir: "#/repaso/nuevo" }], ["Quiero repasar"], ["Tengo escrito de historia el viernes"], ["Pasarle mis tarjetas a alguien", { ir: "#/repaso" }]] },
  { ico: "reloj", titulo: "Acordarte de las cosas", nota: "Lo decís como te salga. También podés preguntarle, moverlo o borrarlo. Los que pedís en el celular te llegan aunque la PC esté apagada.", lista: [
    ["Avisame en 20 minutos que saque la torta del horno"], ["Agendame para mañana a las 3 mirar el mail"], ["Todos los días a las 10, tomar agua"],
    ["Avisame el 1 de cada mes que pague la luz"], ["¿Qué tengo que hacer hoy?"], ["Tengo dentista el jueves a las 15, avisame una hora antes"], ["Borrá el recordatorio del agua"]] },
  { ico: "chispa", titulo: "Cuentas al instante", nota: "Te contesta enseguida, exacto y sin gastar mensajes.", lista: [
    ["¿Cuánto es 1.500 más IVA?"], ["Sacale el IVA a 1.220"], ["¿Cuánto me toca de aguinaldo si gano 40.000 por mes?"], ["12.000 en 6 cuotas"], ["¿Cuánto pone cada uno si somos 5 y gastamos 4.200?"], ["Ana puso 1.200, Juan 800 y Pedro nada. ¿Cómo quedamos?"], ["Si 3 kilos cuestan 450, ¿cuánto cuestan 5?"], ["Promedio de 7, 8 y 10"], ["De 9 a 17:30, ¿cuántas horas son?"], ["¿Cuánto aumentó de 1.000 a 1.250?"], ["¿Cuándo es el próximo feriado?"], ["Feriados de 2027"], ["¿Cuándo es Semana de Turismo?"]] },
  { ico: "reloj", titulo: "Que trabaje solo", nota: "Las tareas corren en el servidor de Timai, aunque tengas todo apagado, y te avisan.", lista: [
    ["Todos los días a las 7 decime el clima"], ["De lunes a viernes a las 8 mandame las noticias"], ["Avisame si se cae timaitec.com"], ["Todos los domingos a las 18 armame un plan de estudio"], ["¿Qué tareas programadas tengo?"], ["Dejá de mandarme las noticias"], ["Ver mis tareas", { ir: "#/tareas" }]] },
  { ico: "monitor", titulo: "Tu PC", nota: "Abre y busca. Nunca borra ni mueve archivos tuyos.", pc: true, lista: [
    ["Abrí la calculadora"], ["Abrí la carpeta descargas"], ["Buscá el archivo presupuesto"], ["¿Va a llover mañana en Colonia?"], ["¿Cuánto es 15% de 2400?"], ["¿Qué hora es en Madrid?"], ["Poné Jaime Roos en Spotify"], ["Buscá zapatillas en Mercado Libre"]] },
  { ico: "proyectos", titulo: "Tu negocio", nota: "Con el botón Empresa, arriba a la izquierda. Ahí anotás hablando y Timai saca las cuentas.", pc: true, lista: [
    ["Abrir Mi negocio y vender", { ir: "#/negocio" }], ["Ver quién me debe", { ir: "#/negocio/personas" }], ["Llevar tu caja en el celular", { ir: "#/negocio" }], ["Hacer una imagen para redes", { ir: "#/negocio/crear" }], ["Ideas y textos para vender", { ir: "#/negocio/crear" }]] },
  { ico: "globo", titulo: "Internet", nota: "Busca y te cuenta de dónde lo sacó.", lista: [
    ["¿Qué pasó hoy en Uruguay?", { modo: "internet" }], ["¿Cuándo juega Nacional?"], ["¿A cuánto está el dólar?"], ["Averiguame qué hace falta para sacar la cédula", { modo: "internet" }]] },
  { ico: "senalar", titulo: "Navegar por vos", nota: "Lo hace a la vista. Antes de mandar o aceptar algo, te pregunta. Con bancos y pagos no toca nada.", pc: true, lista: [
    ["Buscame en Wikipedia cuántos habitantes tiene Salto", { modo: "navegar" }], ["Buscame una receta de tortas fritas y pasame los ingredientes", { modo: "navegar" }]] },
  { ico: "carpeta", titulo: "Proyectos", nota: "Todo lo de un tema junto. Soltá ahí tus PDF, Word o Excel y preguntá: Timai busca en ellos y te dice de cuál lo sacó.", pc: true, lista: [
    ["Abrir Proyectos", { ir: "#/proyectos" }]] },
  { ico: "codigo", titulo: "Programar", nota: "Trabaja en una carpeta tuya. Ves cada cambio antes de aceptarlo y podés volver atrás.", pc: true, lista: [
    ["Empezar un proyecto", { ir: "#/codigo" }], ["Explicame este código línea por línea: "], ["Escribime un programa en JavaScript que ordene una lista de nombres, y corrélo"]] },
  { ico: "diseno", titulo: "Diseñar", nota: "Elegís entre varias opciones y después cambiás todo a mano. Escribí «pasalo a historia» y te hace la copia en ese tamaño. Se baja en PNG o SVG, o lo imprimís.", pc: true, lista: [
    ["Abrir Diseño", { ir: "#/diseno" }], ["Abrir Piezas 3D", { ir: "#/piezas" }], ["Ver las imágenes con IA", { ir: "#/imagenes" }]] },
  { ico: "imagen", titulo: "Tus fotos", nota: "Se hace todo en tu aparato: no se mandan a ningún lado y no gastan mensajes.", lista: [
    ["Achicar fotos para que pesen menos", { ir: "#/fotos" }], ["Juntar fotos en un PDF", { ir: "#/fotos" }], ["Pasá estas fotos a PDF", { ir: "#/" }], ["Sacarle el fondo liso a una foto", { ir: "#/fotos" }], ["Darles medida de historia o de perfil", { ir: "#/fotos" }]] },
  { ico: "texto", titulo: "Escribir", nota: "Pedile el tono: más corto, más serio, más simpático. Si corrige, te muestra palabra por palabra qué cambió.", lista: [
    ["Haceme un currículum"], ["Escribime un mensaje para avisar que llego tarde, corto y amable"], ["Corregime este texto sin cambiarle el estilo: "], ["Resumime esto en cinco renglones: "]] },
  { ico: "impresora", titulo: "Impresora 3D", nota: "Es opcional: funciona si conectás tu Bambu Lab.", impresora: true, lista: [
    ["¿Cómo va la impresión?"], ["¿Cuánto falta?"], ["Pausá la impresión"]] },
];
const TRUCOS_PC = [
  ["Ctrl + Alt + T", "Abre la barrita de Timai arriba de cualquier programa. Enter manda, Esc cierra."], ["Ctrl + K", "Busca charlas, proyectos y secciones."],
  ["Ctrl + Mayús + O", "Empieza una charla nueva."], ["La barra /", "En el cuadro del chat, abre los modos: página, estudiar, buscar y navegar."],
  ["Arrastrar un archivo", "Soltalo en la ventana y preguntale lo que quieras de él."], ["Señalar", "En una página que hizo Timai, tocá «Señalar», después una parte, y pedile el cambio."], ["Sitios favoritos", "En el navegador de Timai, tocá la estrella y el sitio queda en el inicio. Ahí también está lo último que viste: queda solo en tu PC y se borra con «Borrar lo navegado»."], ["Estudiar de una página", "Abrila en el navegador de Timai y tocá «Hacer tarjetas»: el texto pasa a Repaso."], ["Escribir", "En una página que hizo Timai, tocá «Escribir», después un texto, y poné el tuyo. En la PC también podés tocar una foto y poner una tuya. Es al instante y no gasta mensajes."], ["Mover", "En una página que hizo Timai, tocá «Mover» y después una parte: la subís, la bajás, la repetís o la sacás. En un botón también elegís a dónde lleva. No gasta mensajes."],
];
const TRUCOS_CELU = [
  ["La barra /", "En el cuadro del chat, abre los modos: página, estudiar y buscar."], ["Compartir con Timai", "Desde otra app, tocá Compartir y elegí Timai: le llega el texto, el enlace o la foto. Hay que tenerlo instalado."],
  ["Avisos", "Prendelos en «Más» y te enterás cuando termina una tarea."],
];
const PROBLEMAS = [
  ["No me contesta o dice que se llenó", "La IA incluida tiene un tope de mensajes por día, y se renueva solo. Si necesitás más, en Ajustes → IA podés sumar una clave gratis tuya.", "pc"],
  ["No me contesta o dice que se llenó", "La IA incluida tiene un tope de mensajes por día, y se renueva solo al día siguiente.", "celu"],
  ["No me escucha", "Fijate que el micrófono esté conectado y que Windows le deje usarlo a las apps: Configuración → Privacidad y seguridad → Micrófono.", "pc"],
  ["No me escucha", "El celular pide permiso la primera vez. Si dijiste que no, cambialo en los permisos del sitio, desde el navegador.", "celu"],
  ["No me sonó un recordatorio", "Suenan con la PC prendida y Timai abierto. En Tareas podés prender que te lleguen al celular si la PC está apagada.", "pc"],
  ["La página que hizo no era lo que quería", "No empieces de nuevo: decile qué cambiar. Arriba de la vista previa tenés las versiones anteriores para volver."],
  ["¿Puede equivocarse?", "Sí. Con fechas, plata, salud o tareas del liceo, revisá antes de usarlo. Si te dice de dónde lo sacó, abrí el enlace."],
];

Vistas.ayuda = {
  montar(raiz) {
    const celu = !!app.celular, campo = el("input", { type: "search", placeholder: "¿Qué querés hacer?", "aria-label": "Buscar en la ayuda" }), cuerpo = el("div", { className: "ayuda" });
    const llano = (x) => x.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
    const usar = (texto, o = {}) => { if (o.ir) return ir(o.ir); app.paraChat = { texto, modo: o.modo || "" }; ir("#/"); };
    const ejemplo = ([texto, o]) => el("button", { type: "button", onclick: () => usar(texto, o) }, el("span", { textContent: o?.ir ? texto : texto.trim().replace(/:$/, "…") }), icono(o?.ir ? "adelante" : "lapiz", 15));
    const pinta = () => {
      const palabras = llano(campo.value).split(/\s+/).filter((p) => p.length > 1), pasa = (t) => { const x = llano(t); return palabras.every((p) => x.includes(p)); };
      const sirve = (g) => !(g.pc && celu) && !(g.impresora && !app.hayImpresora && !palabras.length);
      const grupos = AYUDA.filter(sirve).map((g) => ({ ...g, lista: pasa(g.titulo + " " + g.nota) ? g.lista : g.lista.filter(([t]) => pasa(t)) })).filter((g) => g.lista.length && !(celu && g.impresora));
      const trucos = (celu ? TRUCOS_CELU : TRUCOS_PC).filter((t) => pasa(t.join(" "))), males = PROBLEMAS.filter(([t, d, solo]) => solo !== (celu ? "pc" : "celu") && pasa(`${t} ${d}`));
      cuerpo.replaceChildren(...[
        grupos.length && el("div", { className: "ayuda-grupos" }, grupos.map((g) => el("section", { className: "tarjeta" }, el("h2", {}, icono(g.ico, 19), el("span", { textContent: g.titulo })), el("p", { className: "tenue", textContent: g.nota }), el("div", { className: "ayuda-lista" }, g.lista.map(ejemplo))))),
        trucos.length && el("section", {}, el("h2", { textContent: celu ? "Trucos" : "Atajos y trucos" }), el("dl", { className: "ayuda-trucos" }, trucos.flatMap(([t, d]) => [el("dt", { textContent: t }), el("dd", { textContent: d })]))),
        males.length && el("section", {}, el("h2", { textContent: "Si algo no sale" }), el("div", { className: "ayuda-males" }, males.map(([t, d]) => el("details", { open: palabras.length > 0 }, el("summary", { textContent: t }), el("p", { className: "tenue", textContent: d }))))),
      ].filter(Boolean));
      if (!cuerpo.childElementCount) cuerpo.append(vacio("lupa", "No está en la ayuda", "Preguntáselo a Timai con tus palabras.", boton("Preguntar en el chat", () => usar(campo.value.trim()), { ico: "chat", clase: "btn primario" })));
    };
    campo.oninput = pinta;
    raiz.append(celu ? volverAMas() : "", cabecera("Ayuda", "Tocá un ejemplo: queda escrito en el chat para que lo cambies o lo mandes."), el("div", { className: "ayuda-campo" }, icono("lupa", 17), campo), cuerpo);
    pinta();
    return { alEvento(tipo) { if (tipo === "hola" && !campo.value) pinta(); } };
  },
};
