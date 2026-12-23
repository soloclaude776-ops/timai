"use strict";
// Los botones que estiran una idea. Cada uno manda un mensaje normal, que la persona ve en la charla y puede volver a escribir a su manera.

const BOTONES = {
  audaz: { ico: "chispa", texto: "Más audaz", pide: "Hacela más audaz, sin cambiar de qué se trata: agrandá mucho lo principal, que un solo color fuerte mande, rompé la grilla en un lugar y sumá un gesto que nadie espera. Que se siga leyendo bien." },
  simple: { ico: "menos", texto: "Más simple", pide: "Hacela más simple: sacá todo lo que no ayuda a entender la idea principal, dejá una sola cosa importante por pantalla, menos cajas, menos colores y más aire. No agregues nada." },
  otra: { ico: "rehacer", texto: "Otra idea", pide: "Otra idea: el mismo tema pensado de cero, con otro concepto, otra composición y la dirección de arte nueva. No repitas el título, los colores ni el orden de la anterior. Los datos que te di quedan igual." },
  tres: { ico: "foco", texto: "Dame 3 ideas", pide: "Antes de hacer nada, dame tres ideas bien distintas para esto, de una frase cada una: una linda y clara, una que juegue y una rara que igual funcione. Ponelas también en [ideas: …] para que pueda tocar la que me guste." },
};

// «Sorprendeme»: la app sortea la semilla (sin IA). Así no sale siempre el mismo reloj, clima o lista de tareas.
const COSAS = ["un paraguas", "la última galletita", "un ascensor", "una media perdida", "el ruido de la heladera", "un semáforo", "la fila del pan", "una linterna", "el eco", "un botón que no hay que tocar", "una planta que escucha", "la sombra de un perro",
  "un mapa al revés", "el silencio", "una carta sin abrir", "un caracol apurado", "los domingos a la tarde", "una valija", "la lluvia en la ventana", "un faro", "una receta mal copiada", "el primer día de clases", "un imán", "la luna cuando nadie mira",
  "una bici sin cadena", "un piano con hambre", "el fondo del mar", "una llave de no sé qué", "un gato que da consejos", "el recreo", "una nube atada con piolín", "un museo de cosas inútiles"];
const GIROS = ["pero funciona al revés", "y se maneja con una sola tecla o un dedo", "contado por el objeto", "que cambia según la hora del día", "donde lo lento gana", "que se va gastando a medida que lo usás", "con un final distinto cada vez",
  "hecho solo de círculos", "que suena", "para dos personas en la misma pantalla", "que guarda un secreto", "medido en algo que nunca se mide", "como si fuera una máquina muy seria", "que hay que cuidar un ratito", "donde equivocarse es lo más lindo", "en cámara lenta"];
const FORMAS = ["una página para mirar", "un juego de un minuto", "un juguete para tocar"];
const alAzar = (l) => l[Math.floor(Math.random() * l.length)];
/** El mensaje de «Sorprendeme». `ultimas` son las cosas que ya salieron, para no repetir. */
function sorpresa(ultimas = []) {
  const cosa = alAzar(COSAS.filter((c) => !ultimas.includes(c))) || COSAS[0];
  return { cosa, texto: `Sorprendeme: hacé ${alAzar(FORMAS)} a partir de esto: ${cosa}, ${alAzar(GIROS)}. Buscale el sentido a la mezcla, contame la idea en una frase y hacela.` };
}
