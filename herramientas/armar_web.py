"""Arma el sitio timaitec.com (carpeta web/) con un menú y un pie comunes.

    ..\\escritorio\\.venv\\Scripts\\python.exe armar_web.py

Cada página se escribe completa en web/<nombre>.html. Editar acá, no en los .html.
"""

from pathlib import Path

WEB = Path(__file__).resolve().parent.parent / "web"
APP = "https://timai-print.onrender.com"
CONTACTO = "privacidad@timaitec.com"
V = "3"  # versión de estilo.css / sitio.js (subir al cambiarlos)

PRODUCTOS = [
    ("tech", "Timai Tech", "tech.html"),
    ("glasses", "Glasses", "glasses.html"),
    ("desktop", "Desktop", "desktop.html"),
    ("print", "Print", "print.html"),
]


def pagina(nombre, titulo, descripcion, cuerpo, activo="", imagen="img/hero.webp"):
    links = "\n".join(
        f'    <a href="{url}"{" class=\"activo\" aria-current=\"page\"" if clave == activo else ""}>{texto}</a>'
        for clave, texto, url in PRODUCTOS)
    html = f"""<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{titulo}</title>
  <meta name="description" content="{descripcion}">
  <meta name="theme-color" content="#141619">
  <link rel="icon" href="icono.svg?v=5" type="image/svg+xml">
  <meta property="og:title" content="{titulo}">
  <meta property="og:description" content="{descripcion}">
  <meta property="og:image" content="https://timaitec.com/{imagen}">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;700&family=Inter:wght@400;500;600&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="estilo.css?v={V}">
</head>
<body>

<header class="nav">
  <a class="marca" href="index.html" aria-label="Timai Tec, inicio">
    <img data-vivo src="icono.svg?v=5" alt="Timai" width="34" height="34">
    <span>timai tec</span>
  </a>
  <nav class="links" aria-label="Productos">
{links}
  </nav>
  <a class="pastilla entrar" href="{APP}">Entrar</a>
</header>

<main>
{cuerpo}
</main>

<footer class="pie">
  <div class="pie-col">
    <div class="marca"><img data-vivo src="icono.svg?v=5" alt="Timai" width="24" height="24"><span>timai tec</span></div>
    <p>Asistentes con carita, hechos en Uruguay.</p>
  </div>
  <div class="pie-col">
    <b>Productos</b>
    <a href="tech.html">Timai Tech</a><a href="glasses.html">Timai Glasses</a>
    <a href="desktop.html">Timai Desktop</a><a href="print.html">Timai Print</a>
  </div>
  <div class="pie-col">
    <b>Legal</b>
    <a href="privacidad.html">Política de privacidad</a><a href="cookies.html">Política de cookies</a>
    <a href="mailto:{CONTACTO}">{CONTACTO}</a>
  </div>
  <span class="pie-copy">© 2026 Timai Tec</span>
</footer>

<script src="ojos.js?v=1"></script>
<script src="sitio.js?v={V}"></script>
</body>
</html>
"""
    (WEB / f"{nombre}.html").write_text(html, encoding="utf-8")
    print("escrita", nombre)


# ---------------------------------------------------------------- piezas comunes
def ficha(filas):
    return '<dl class="ficha">' + "".join(f"<div><dt>{k}</dt><dd>{v}</dd></div>" for k, v in filas) + "</dl>"


def funciones(items):
    return '<div class="funciones">' + "".join(
        f'<div class="funcion"><h3>{t}</h3><p>{p}</p></div>' for t, p in items) + "</div>"


def preguntas(items):
    return '<div class="preguntas">' + "".join(
        f"<details><summary>{q}</summary><p>{a}</p></details>" for q, a in items) + "</div>"


def portada_producto(nombre, lema, bajada, imagen, alt, estado, acciones=""):
    return f"""  <section class="prod-hero">
    <div class="prod-texto">
      <span class="etiqueta acento">{estado}</span>
      <h1>{nombre}</h1>
      <p class="lema">{lema}</p>
      <p class="bajada">{bajada}</p>
      {acciones}
    </div>
    <figure class="prod-foto"><img src="{imagen}" alt="{alt}" width="1168" height="880"></figure>
  </section>"""


def bloque_privacidad(ancla, puntos):
    lis = "".join(f"<li>{p}</li>" for p in puntos)
    return f"""  <section class="seccion">
    <h2 class="titulo">Privacidad</h2>
    <ul class="lista-check">{lis}</ul>
    <p class="mas"><a href="privacidad.html#{ancla}">Leé la política de privacidad completa de este producto →</a></p>
  </section>"""


AVISO_SPECS = '<p class="nota-specs">Especificaciones preliminares del diseño final. Pueden cambiar antes del lanzamiento.</p>'


# ---------------------------------------------------------------- inicio
def inicio():
    tarjetas = [
        ("tech.html", "img/tech.webp", "Timai Tech: robot de escritorio verde con pantalla y dos ojos", "Timai Tech",
         "El compañero de escritorio con carita. Te habla, te avisa y te acompaña.", "En desarrollo", True),
        ("glasses.html", "img/glasses.webp", "Timai Glasses: lentes inteligentes negros con su estuche", "Timai Glasses",
         "Timai en tus lentes: te escucha, mira lo que vos mirás y te responde al oído.", "En desarrollo", False),
        ("desktop.html", "img/desktop.webp", "Timai Desktop: la paleta flotante de Timai en un monitor", "Timai Desktop",
         "El asistente que vive arriba de tu pantalla. Pasale el mouse y hablale.", "Beta", False),
        ("print.html", "img/print.webp", "Timai Print: impresora 3D imprimiendo y un celular con la cámara en vivo", "Timai Print",
         "Tu impresora 3D, a un mensaje: cámara, avisos y control desde donde estés.", "Beta", False),
    ]
    html_t = ""
    for url, img, alt, nom, txt, est, grande in tarjetas:
        html_t += f"""    <a class="prod{' grande' if grande else ''}" href="{url}">
      <div class="prod-img"><img src="{img}" alt="{alt}" loading="lazy"><span class="etiqueta">{est}</span></div>
      <div class="prod-pie"><h2>{nom}</h2><p>{txt}</p><span class="ver">Conocelo →</span></div>
    </a>
"""
    cuerpo = f"""  <section class="hero-tec">
    <div class="hero-tec-texto">
      <h1>Conocé a <span class="acento-txt">Timai</span>.</h1>
      <p class="bajada">Un asistente con carita que vive en tu escritorio, en tus lentes, en tu PC y en tu taller.
      Habla en español, entiende lo que le pedís y cuida tus datos.</p>
      <div class="acciones">
        <a class="boton principal" href="tech.html">Ver Timai Tech</a>
        <a class="boton" href="#productos">Todos los productos ↓</a>
      </div>
    </div>
    <figure class="hero-tec-foto"><img src="img/hero.webp" alt="Timai Tech sobre un escritorio, junto a Timai Glasses y una laptop" width="1344" height="752"></figure>
  </section>

  <section id="productos" class="seccion">
    <h2 class="titulo">Un Timai para cada lugar</h2>
    <div class="productos">
{html_t}    </div>
  </section>

  <section id="como" class="seccion">
    <h2 class="titulo">Cómo lo hacemos</h2>
    <div class="funciones">
      <div class="funcion"><span class="num">01</span><h3>Una sola cabeza</h3><p>Todos los productos usan el mismo Timai: lo que configurás en uno lo reconocen los demás. Le hablás igual en el escritorio, en los lentes o en la PC.</p></div>
      <div class="funcion"><span class="num">02</span><h3>Primero en tu casa</h3><p>Lo que se puede hacer en tu red, se hace en tu red. Las cámaras y los archivos van directo entre tus equipos; a internet solo sale lo necesario.</p></div>
      <div class="funcion"><span class="num">03</span><h3>Modelo propio</h3><p>Estamos entrenando nuestro propio modelo de IA para que Timai pueda pensar sin depender de servicios de afuera. Mientras tanto, la voz puede usar un servicio externo que vos elegís activar.</p></div>
      <div class="funcion"><span class="num">04</span><h3>Diseño y prototipos acá</h3><p>Diseñamos el hardware, lo imprimimos en 3D y lo probamos en uso real antes de fabricarlo. Las carcasas de los prototipos salen de nuestras propias impresoras.</p></div>
      <div class="funcion"><span class="num">05</span><h3>Abierto a enchufes</h3><p>Timai tiene un sistema de complementos: cámaras ESP32, lentes, robots y lo que venga se conectan al mismo asistente.</p></div>
      <div class="funcion"><span class="num">06</span><h3>En español, de verdad</h3><p>Pensado en rioplatense desde el primer día: entiende cómo hablamos y contesta como hablamos.</p></div>
    </div>
  </section>

  <section class="seccion">
    <div class="precio">
      <div>
        <span class="etiqueta acento">Beta abierta</span>
        <h2 class="titulo">Timai Desktop y Timai Print ya se pueden usar</h2>
        <p>Gratis mientras dure la beta. Timai Tech y Timai Glasses están en desarrollo: dejá tu cuenta creada y te avisamos primero.</p>
      </div>
      <a class="boton principal" href="{APP}">Crear mi cuenta</a>
    </div>
  </section>"""
    pagina("index", "Timai Tec — Asistentes con carita", "Timai Tec hace asistentes con IA: Timai Tech, Timai Glasses, Timai Desktop y Timai Print.", cuerpo)


# ---------------------------------------------------------------- Timai Tech
def tech():
    cuerpo = portada_producto(
        "Timai Tech", "Tu compañero de escritorio.",
        "Un robot chiquito con pantalla y carita que vive al lado de tu computadora. Te escucha, te contesta hablando, "
        "te avisa lo importante y cambia de cara según cómo viene el día.",
        "img/tech.webp", "Timai Tech: robot de escritorio verde con pantalla negra y dos ojos verdes", "En desarrollo",
        f'<div class="acciones"><a class="boton principal" href="{APP}">Avisame cuando salga</a></div>')
    cuerpo += f"""
  <section class="seccion">
    <h2 class="titulo">Lo que hace</h2>
    {funciones([
        ("Te mira y te sigue", "Los ojos siguen tu movimiento y la carita cambia: contento, curioso, sorprendido o dormido cuando no hay nada que hacer."),
        ("Le hablás y te contesta", "Decile «Timai» y pedile lo que necesites: la hora, un recordatorio, una cuenta, o que te lea un aviso."),
        ("Avisos de tus cosas", "Muestra en la carita lo que pasa en tus otros Timai: la impresión que terminó, un mensaje de la PC o un recordatorio."),
        ("Botón de silencio físico", "Un botón arriba corta el micrófono por hardware. Cuando está apagado, la luz lo muestra y no hay forma de escuchar."),
        ("Conectado a tu PC", "Se empareja con Timai Desktop y usa la misma cuenta. Lo que le enseñás a uno lo sabe el otro."),
        ("Complementos", "Se le pueden sumar funciones nuevas con complementos, igual que a los demás Timai."),
    ])}
  </section>

  <section class="seccion dos-col">
    <div>
      <h2 class="titulo">Especificaciones</h2>
      {ficha([
        ("Tamaño", "11 × 11 × 10 cm"), ("Peso", "≈ 320 g"),
        ("Pantalla", "3,5″ IPS, 480 × 320, vidrio frontal"), ("Procesador", "ESP32-S3 doble núcleo, 8 MB PSRAM"),
        ("Micrófonos", "2, con corte físico"), ("Parlante", "3 W, rango completo"),
        ("Conexión", "Wi-Fi 2,4 GHz y Bluetooth 5"), ("Alimentación", "USB-C, 5 V"),
        ("Batería", "Opcional, 2000 mAh (≈ 6 h)"), ("Carcasa", "Plástico mate, verde Timai o carbón"),
        ("Sensores", "Luz ambiente y presencia"), ("Idioma", "Español rioplatense"),
      ])}
      {AVISO_SPECS}
    </div>
    <div>
      <h2 class="titulo">En la caja</h2>
      <ul class="lista-check">
        <li>Timai Tech</li><li>Cable USB-C de 1,5 m</li><li>Guía rápida en español</li>
      </ul>
      <h2 class="titulo espacio">Qué necesitás</h2>
      <ul class="lista-check">
        <li>Wi-Fi de 2,4 GHz en tu casa u oficina.</li>
        <li>Una cuenta de Timai (gratis).</li>
        <li>Para todas las funciones: Timai Desktop en una PC con Windows.</li>
      </ul>
    </div>
  </section>

{bloque_privacidad("tech", [
    "El micrófono tiene corte físico: con el botón apagado no puede escuchar.",
    "Solo empieza a mandar tu voz después de oír «Timai». Antes de eso, todo queda en el aparato.",
    "No tiene cámara.",
    "No guardamos grabaciones de tu voz.",
])}

  <section class="seccion">
    <h2 class="titulo">Preguntas</h2>
    {preguntas([
        ("¿Cuándo sale?", "Está en desarrollo, con prototipos en prueba. Creá tu cuenta y te avisamos antes que a nadie."),
        ("¿Cuánto va a costar?", "Todavía no tiene precio definido. Lo vamos a anunciar junto con la preventa."),
        ("¿Funciona sin la PC?", "Sí, para hablarle, recordatorios y su carita. Los avisos de tus otros Timai necesitan Timai Desktop."),
        ("¿Escucha todo el tiempo?", "Espera a oír «Timai» y recién ahí empieza a mandar lo que decís. Con el botón de silencio el micrófono queda cortado por hardware."),
    ])}
  </section>"""
    pagina("tech", "Timai Tech — Tu compañero de escritorio", "Timai Tech: robot de escritorio con pantalla y carita que te escucha, te habla y te avisa.", cuerpo, "tech", "img/tech.webp")


# ---------------------------------------------------------------- Timai Glasses
def glasses():
    cuerpo = portada_producto(
        "Timai Glasses", "Timai, a la altura de tus ojos.",
        "Lentes livianos con micrófonos, parlantes al oído y una cámara chiquita. Le preguntás algo a Timai y te contesta "
        "sin sacar el celular; si querés, le mostrás lo que estás mirando.",
        "img/glasses.webp", "Timai Glasses: lentes inteligentes negros con detalle verde y su estuche de carga", "En desarrollo",
        f'<div class="acciones"><a class="boton principal" href="{APP}">Avisame cuando salga</a></div>')
    cuerpo += f"""
  <section class="seccion">
    <h2 class="titulo">Lo que hace</h2>
    {funciones([
        ("Preguntale lo que sea", "«Timai, ¿qué tengo hoy?», «¿cuánto es en dólares?». Te contesta al oído, sin que nadie más escuche."),
        ("Mirá y preguntá", "Tocás la patilla y Timai mira por un momento lo que tenés adelante: te lee un cartel, te explica una pieza o te dice qué es."),
        ("Avisos discretos", "Te susurra lo importante: que terminó la impresión, un recordatorio o un mensaje de tu PC."),
        ("Música y llamadas", "Funcionan como auriculares abiertos para el celular, sin taparte los oídos."),
        ("Con receta", "El frente admite lentes graduados, de sol o transparentes."),
        ("Estuche que carga", "El estuche guarda carga para varios días de uso."),
    ])}
  </section>

  <section class="seccion dos-col">
    <div>
      <h2 class="titulo">Especificaciones</h2>
      {ficha([
        ("Peso", "≈ 45 g"), ("Cámara", "8 MP, foto y video corto, con luz testigo"),
        ("Micrófonos", "3, con reducción de ruido"), ("Audio", "Parlantes abiertos en las patillas"),
        ("Conexión", "Bluetooth 5.3 y Wi-Fi"), ("Batería", "≈ 4 h de uso mixto"),
        ("Estuche", "Carga USB-C, ≈ 3 recargas completas"), ("Controles", "Toque y deslizamiento en la patilla"),
        ("Resistencia", "Salpicaduras y sudor (IPX4)"), ("Lentes", "Intercambiables, admite graduación"),
        ("Compatible", "Android, iPhone y Timai Desktop"), ("Idioma", "Español rioplatense"),
      ])}
      {AVISO_SPECS}
    </div>
    <div>
      <h2 class="titulo">En la caja</h2>
      <ul class="lista-check">
        <li>Timai Glasses</li><li>Estuche de carga</li><li>Cable USB-C</li><li>Paño de limpieza y guía rápida</li>
      </ul>
      <h2 class="titulo espacio">Qué necesitás</h2>
      <ul class="lista-check">
        <li>Un celular con Android o iPhone y la app de Timai.</li>
        <li>Una cuenta de Timai (gratis).</li>
      </ul>
    </div>
  </section>

{bloque_privacidad("glasses", [
    "La cámara nunca filma sola: solo cuando vos tocás la patilla o se lo pedís.",
    "Mientras la cámara está activa, una luz al frente lo avisa a quien tengas adelante. No se puede apagar.",
    "Las fotos que usa Timai para contestarte no se guardan, salvo que vos pidas guardarlas.",
    "No guardamos grabaciones de tu voz.",
])}

  <section class="seccion">
    <h2 class="titulo">Preguntas</h2>
    {preguntas([
        ("¿Cuándo salen?", "Están en desarrollo. Creá tu cuenta y te avisamos cuando abra la preventa."),
        ("¿Se nota que tienen cámara?", "La cámara es chiquita, pero cada vez que se usa se prende una luz que se ve de frente. Así cualquiera sabe cuándo está activa."),
        ("¿Sirven con receta?", "Sí. El frente acepta lentes graduados de cualquier óptica."),
        ("¿Necesito el celular?", "Para usarlas fuera de casa sí: se conectan a internet a través del celular."),
    ])}
  </section>"""
    pagina("glasses", "Timai Glasses — Timai a la altura de tus ojos", "Timai Glasses: lentes inteligentes con Timai, cámara con luz testigo y audio al oído.", cuerpo, "glasses", "img/glasses.webp")


# ---------------------------------------------------------------- Timai Desktop
def desktop():
    cuerpo = portada_producto(
        "Timai Desktop", "Timai, arriba de tu pantalla.",
        "Una paleta de vidrio con la carita de Timai que flota sobre tus ventanas. Pasale el mouse y se abre; "
        "escribile o hablale y te contesta. Es el centro que conecta a todos tus Timai.",
        "img/desktop.webp", "Timai Desktop: la paleta flotante de Timai en la esquina de un monitor", "Beta",
        f'<div class="acciones"><a class="boton principal" href="{APP}">Crear mi cuenta</a><a class="boton" href="print.html">Usalo con tu impresora →</a></div>')
    cuerpo += f"""
  <section class="seccion">
    <h2 class="titulo">Lo que hace</h2>
    {funciones([
        ("Siempre a mano", "Vive arriba de todo, chiquita, y se abre sola cuando le pasás el mouse. Ctrl + Alt + T la abre desde cualquier lado."),
        ("Se adapta a tu fondo", "El vidrio toma los tonos de lo que hay detrás, así no molesta sobre ninguna ventana."),
        ("Le hablás", "Con un micrófono o auriculares le pedís cosas en voz alta y te contesta hablando."),
        ("Cerebro intercambiable", "Funciona con órdenes fijas, con el modelo propio de Timai en tu PC o con un servicio de IA externo que vos activás."),
        ("Centro de tus Timai", "Desde acá se conectan Timai Print, Timai Tech, Timai Glasses y los complementos."),
        ("Tu cuenta en todos lados", "Entrás una vez con tu email y queda guardado. La misma cuenta sirve en el celular."),
    ])}
  </section>

  <section class="seccion dos-col">
    <div>
      <h2 class="titulo">Especificaciones</h2>
      {ficha([
        ("Sistema", "Windows 10 y 11 (64 bits)"), ("Memoria", "4 GB mínimo, 8 GB recomendado"),
        ("Espacio", "≈ 150 MB"), ("Modelo propio", "Corre en el procesador, sin placa de video"),
        ("Voz", "Micrófono o auriculares con micrófono"), ("Atajo", "Ctrl + Alt + T"),
        ("Inicio", "Arranca con Windows (se puede desactivar)"), ("Permisos", "No pide administrador"),
        ("Idioma", "Español rioplatense"), ("Precio", "Gratis durante la beta"),
      ])}
    </div>
    <div>
      <h2 class="titulo">Qué necesitás</h2>
      <ul class="lista-check">
        <li>Una PC con Windows 10 u 11.</li>
        <li>Una cuenta de Timai (se crea sola al entrar).</li>
        <li>Para hablarle: micrófono o auriculares con micrófono.</li>
        <li>Para la voz con IA externa: conexión a internet.</li>
      </ul>
    </div>
  </section>

{bloque_privacidad("desktop", [
    "Las conversaciones quedan guardadas en tu PC, no en nuestros servidores.",
    "Las claves y códigos que cargás se guardan cifrados con la protección de Windows.",
    "Si activás la IA externa, solo se manda el texto o el audio de lo que le pedís, en ese momento.",
    "Con el modelo propio, todo se procesa en tu PC.",
])}

  <section class="seccion">
    <h2 class="titulo">Preguntas</h2>
    {preguntas([
        ("¿Está disponible?", "Sí, en beta. Por ahora la instalamos junto con vos mientras terminamos la firma digital del instalador para Windows."),
        ("¿Funciona sin internet?", "Con el modelo propio de Timai sí. La cuenta, el celular y la IA externa necesitan internet."),
        ("¿Me cambia algo en la PC?", "No. Se instala en tu usuario, sin permisos de administrador, y se desinstala desde la configuración de Windows."),
    ])}
  </section>"""
    pagina("desktop", "Timai Desktop — Timai arriba de tu pantalla", "Timai Desktop: asistente flotante para Windows, con voz y la carita de Timai.", cuerpo, "desktop", "img/desktop.webp")


# ---------------------------------------------------------------- Timai Print
def print_():
    cuerpo = portada_producto(
        "Timai Print", "Tu impresora 3D. A un mensaje.",
        "Timai vigila tu Bambu Lab, te avisa cuando termina y te pregunta <em>«¿la saco?»</em>. "
        "Desde la PC, desde el celular o hablándole.",
        "img/print.webp", "Timai Print: impresora 3D imprimiendo y un celular mostrando la cámara en vivo y el progreso", "Beta",
        f'<div class="acciones"><a class="boton principal" href="{APP}">Entrar</a><a class="boton" href="#como">Cómo funciona ↓</a></div>')
    cuerpo += f"""
  <section id="funciones" class="seccion">
    <h2 class="titulo">Todo lo que hace</h2>
    {funciones([
        ("Cámara en vivo", "Mirá la cama de la impresora desde la PC o el celular. La cámara se prende solo mientras la mirás, así no gasta red."),
        ("Imprimir desde donde estés", "Mandá un .3mf laminado o elegí uno de la tarjeta. Timai asigna los colores del archivo a las bandejas del AMS por tipo y color."),
        ("«¿La saco?»", "Cuando termina una pieza te pregunta qué hacer: sí, no, o en X minutos. Preparado para conectar un robot que la retire solo."),
        ("Por voz", "«Timai, ¿cómo va?», «pausá», «prendé la luz». Te contesta hablando, en español."),
        ("Busca en MakerWorld", "Pedile un modelo con tus palabras, por ejemplo «un organizador de cables», y te muestra opciones para imprimir."),
        ("Avisos al celular", "Terminó, falló, se pausó o hay firmware nuevo: te llega la notificación aunque tengas la app cerrada."),
        ("Pausar, seguir, cancelar", "Control total de la impresión con un toque o una palabra. Para cancelar siempre te pide confirmación."),
        ("Colores del AMS", "Ves qué filamento hay en cada bandeja, el color y cuánto queda, antes de mandar a imprimir."),
        ("La encuentra sola", "Si el router le cambia la IP a la impresora, Timai la vuelve a encontrar por su número de serie."),
    ])}
  </section>

  <section id="como" class="seccion">
    <h2 class="titulo">Cómo funciona</h2>
    <div class="flujo">
      <div class="nodo"><b>Tu impresora</b><span>Bambu Lab A1 o A1 Combo</span></div>
      <div class="flecha">LAN</div>
      <div class="nodo acento"><b>Timai Desktop</b><span>la conecta por tu red, sin abrir puertos</span></div>
      <div class="flecha">internet</div>
      <div class="nodo"><b>Tu celular</b><span>desde cualquier lugar</span></div>
    </div>
    <ol class="pasos">
      <li><span><b>Instalá Timai Desktop</b> en la PC que está en la misma red que la impresora.</span></li>
      <li><span><b>Entrá con tu email</b>. Si todavía no tenés cuenta, se crea sola en el mismo paso.</span></li>
      <li><span><b>Conectá tu impresora</b> con la IP y el código de acceso que aparecen en la pantalla de la A1, o dejá que Timai la busque.</span></li>
      <li><span><b>Abrí Timai en el celular</b> con la misma cuenta y agregalo a la pantalla de inicio para recibir avisos.</span></li>
    </ol>
  </section>

  <section class="seccion dos-col">
    <div>
      <h2 class="titulo">Especificaciones</h2>
      {ficha([
        ("Impresoras", "Bambu Lab A1 y A1 Combo (AMS Lite)"), ("Conexión", "Red local (LAN), sin la nube de Bambu"),
        ("Modo de la impresora", "LAN Only + LAN Mode Liveview + Developer Mode"), ("Archivos", ".3mf laminados"),
        ("Cámara", "En vivo en PC y celular"), ("Celular", "Android y iPhone, se instala desde el navegador"),
        ("Avisos", "Notificaciones push"), ("Voz", "PC y celular, en español"),
        ("Precio", "Gratis en la beta; después USD 20 por mes"),
      ])}
    </div>
    <div>
      <h2 class="titulo">Qué necesitás</h2>
      <ul class="lista-check">
        <li>Una PC con Windows 10 u 11 y Timai Desktop, en la misma red que la impresora.</li>
        <li>Bambu Lab A1 o A1 Combo con «LAN Only», «LAN Mode Liveview» y «Developer Mode» activados.</li>
        <li>Un celular con Android o iPhone para usarlo desde afuera (opcional).</li>
        <li>Para hablarle: un micrófono o auriculares con micrófono.</li>
      </ul>
    </div>
  </section>

{bloque_privacidad("print", [
    "La impresora se controla por tu red local. El video y los archivos van directo de la PC a la impresora.",
    "El código de acceso de la impresora se guarda cifrado en tu PC y nunca sale de ella.",
    "Lo que ves desde el celular pasa por nuestro servidor en el momento y no se guarda.",
    "Tu router no se toca: la PC se conecta hacia afuera, como cualquier programa.",
])}

  <section id="precio" class="seccion">
    <div class="precio">
      <div>
        <span class="etiqueta acento">Beta</span>
        <h2 class="titulo">Gratis mientras dure la beta</h2>
        <p>Todas las funciones, sin tarjeta. Después: <b>USD 20 por mes</b>, pagando por transferencia.</p>
      </div>
      <a class="boton principal" href="{APP}">Empezar gratis</a>
    </div>
  </section>

  <section id="preguntas" class="seccion">
    <h2 class="titulo">Preguntas</h2>
    {preguntas([
        ("¿La PC tiene que quedar prendida?", "Sí. Timai vive en tu PC y desde ahí habla con la impresora. Si la apagás, el celular te va a mostrar que la PC está apagada."),
        ("¿Funciona fuera de casa?", "Sí. Desde el celular ves el estado, la cámara y los avisos estés donde estés, con datos móviles o cualquier Wi-Fi."),
        ("¿Tengo que configurar el router?", "No. No hay que abrir puertos ni instalar nada raro: la PC se conecta sola hacia afuera."),
        ("¿Qué impresoras sirven?", "Por ahora Bambu Lab A1 y A1 Combo con AMS Lite. Estamos sumando más modelos."),
        ("¿Cómo pago cuando termine la beta?", "Por transferencia bancaria. Mandás el comprobante por WhatsApp desde la misma app y se activa tu mes."),
    ])}
  </section>"""
    pagina("print", "Timai Print — Tu impresora 3D, a un mensaje", "Timai Print: asistente para impresoras 3D Bambu Lab con cámara, avisos y control desde la PC o el celular.", cuerpo, "print", "img/print.webp")


# ---------------------------------------------------------------- privacidad
def privacidad():
    cuerpo = f"""  <article class="legal">
    <h1>Política de privacidad</h1>
    <p class="nota">Última actualización: 1 de diciembre de 2026</p>

    <p>En Timai Tec («nosotros») hacemos Timai Tech, Timai Glasses, Timai Desktop y Timai Print. Esta política explica qué
    datos usamos, para qué, con quién los compartimos y qué derechos tenés. Tiene una parte general, que vale para todo, y
    una parte por producto.</p>

    <h2 id="general">1. Parte general</h2>
    <h3>Quién es responsable</h3>
    <p>Timai Tec, con domicilio en Uruguay, es responsable de los datos que se tratan en este sitio, en la app de Timai y en
    nuestros servidores. Para cualquier consulta escribinos a <a href="mailto:{CONTACTO}">{CONTACTO}</a>.</p>

    <h3>Qué datos usamos</h3>
    <ul>
      <li><b>Cuenta:</b> tu email y tu contraseña. La contraseña se guarda cifrada (con un método que no permite leerla, ni siquiera a nosotros).</li>
      <li><b>Sesiones:</b> un código que te mantiene con la sesión abierta en cada equipo. En nuestros servidores guardamos solo una huella de ese código, no el código.</li>
      <li><b>Equipos:</b> el nombre que le ponés a cada PC o aparato vinculado a tu cuenta.</li>
      <li><b>Avisos:</b> si aceptás notificaciones, la dirección que nos da tu navegador para mandártelas.</li>
      <li><b>Suscripción:</b> si estás en la beta o al día con el pago, y hasta qué fecha.</li>
    </ul>
    <p>No vendemos tus datos. No los usamos para publicidad. No usamos herramientas de seguimiento ni de analítica.</p>

    <h3>Para qué los usamos</h3>
    <ul>
      <li>Para que puedas entrar a tu cuenta y usar los productos.</li>
      <li>Para conectar tus equipos entre sí (por ejemplo, tu PC con tu celular).</li>
      <li>Para mandarte los avisos que activaste.</li>
      <li>Para gestionar la beta y los pagos.</li>
    </ul>
    <p>La base legal es la ejecución del servicio que pediste y, para los avisos, tu consentimiento, que podés retirar cuando quieras.</p>

    <h3>Con quién se comparten</h3>
    <p>Usamos estos proveedores, que tratan datos solo para prestarnos el servicio:</p>
    <ul>
      <li><b>Render</b> (Estados Unidos): aloja este sitio y el servidor de la app.</li>
      <li><b>Neon</b> (Estados Unidos): guarda la base de datos de cuentas.</li>
      <li><b>Google, Apple y Mozilla</b>: entregan las notificaciones a tu celular o navegador.</li>
      <li><b>Groq</b> (Estados Unidos), solo si activás la voz o la IA externa: recibe el audio o el texto de tu pedido para contestarlo.</li>
      <li><b>Google Fonts</b>: sirve las tipografías de este sitio y recibe tu dirección IP al cargarlas.</li>
    </ul>
    <p>Algunos de estos proveedores están fuera de Uruguay. Los elegimos porque ofrecen garantías adecuadas de protección de datos.</p>

    <h3>Cuánto tiempo los guardamos</h3>
    <p>Mientras tengas la cuenta. Si la borrás, eliminamos tus datos en un plazo de 30 días, salvo lo que la ley nos obligue a conservar
    (por ejemplo, registros de pagos).</p>

    <h3>Tus derechos</h3>
    <p>Podés pedir acceso, corrección, actualización o eliminación de tus datos, y oponerte a su uso, según la Ley N.º 18.331 de
    Protección de Datos Personales de Uruguay. Escribinos a <a href="mailto:{CONTACTO}">{CONTACTO}</a> y te contestamos en un plazo
    máximo de 5 días hábiles. También podés presentar un reclamo ante la Unidad Reguladora y de Control de Datos Personales (URCDP).</p>

    <h3>Seguridad</h3>
    <p>Todo viaja cifrado (HTTPS). Las contraseñas y los códigos de sesión no se guardan en texto. En tu PC, las claves que cargás se
    guardan cifradas con la protección de Windows.</p>

    <h3>Menores</h3>
    <p>Los productos no están pensados para menores de 13 años y no les pedimos datos a sabiendas.</p>

    <h3>Cambios</h3>
    <p>Si cambiamos esta política, actualizamos la fecha de arriba. Si el cambio es importante, te avisamos por email o en la app.</p>

    <h2 id="tech">2. Timai Tech</h2>
    <p>Timai Tech está en desarrollo. Esta parte describe cómo va a funcionar y la vamos a completar antes del lanzamiento.</p>
    <ul>
      <li>El micrófono espera a escuchar «Timai». Lo que pasa antes no sale del aparato.</li>
      <li>Después de «Timai», tu pedido se procesa en tu PC (modelo propio) o, si lo activaste, en el servicio de IA externo.</li>
      <li>El botón de silencio corta el micrófono por hardware.</li>
      <li>No tiene cámara. No guardamos grabaciones de tu voz.</li>
      <li>Los sensores de luz y presencia se usan solo dentro del aparato para cambiar la carita y el brillo.</li>
    </ul>

    <h2 id="glasses">3. Timai Glasses</h2>
    <p>Timai Glasses está en desarrollo. Esta parte describe cómo va a funcionar y la vamos a completar antes del lanzamiento.</p>
    <ul>
      <li>La cámara solo se activa cuando vos la pedís (toque o voz). Nunca filma sola.</li>
      <li>Mientras la cámara está activa se prende una luz testigo al frente, que no se puede apagar.</li>
      <li>Las imágenes que usa Timai para contestarte se procesan y se descartan; no se guardan salvo que vos pidas guardarlas, y en ese caso quedan en tu celular.</li>
      <li>Sos responsable de usar la cámara respetando la privacidad de los demás y la ley.</li>
      <li>No guardamos grabaciones de tu voz.</li>
    </ul>

    <h2 id="desktop">4. Timai Desktop</h2>
    <ul>
      <li>Funciona en tu PC. Las conversaciones, la configuración y el historial quedan en tu PC.</li>
      <li>Las claves que cargás (por ejemplo, la del servicio de voz) se guardan cifradas con la protección de Windows y no se mandan a nuestros servidores.</li>
      <li>Si activás la voz o la IA externa, se manda a Groq el audio o el texto de cada pedido, en el momento.</li>
      <li>Con el modelo propio de Timai, todo se procesa en tu PC.</li>
      <li>Se conecta a nuestro servidor solo para tu cuenta y para hablar con tu celular y tus otros Timai.</li>
    </ul>

    <h2 id="print">5. Timai Print</h2>
    <ul>
      <li>La PC se conecta a tu impresora por tu red local. El código de acceso de la impresora se guarda cifrado en tu PC y nunca sale de ella.</li>
      <li>Para que veas la impresora desde el celular, la PC manda a nuestro servidor el estado de la impresión y, solo mientras la estás mirando, imágenes de la cámara. Pasan en el momento y no se guardan.</li>
      <li>Si mandás un archivo para imprimir desde el celular, queda en la memoria del servidor hasta que tu PC lo descarga (máximo 15 minutos) y después se borra.</li>
      <li>Para el pago de la suscripción guardamos el estado y la fecha de vencimiento. Los comprobantes que mandás por WhatsApp no se guardan en nuestros servidores.</li>
    </ul>
  </article>"""
    pagina("privacidad", "Política de privacidad — Timai Tec", "Cómo usa Timai Tec tus datos en Timai Tech, Glasses, Desktop y Print.", cuerpo)


def cookies():
    cuerpo = f"""  <article class="legal">
    <h1>Política de cookies</h1>
    <p class="nota">Última actualización: 1 de diciembre de 2026</p>

    <p>Las cookies y el almacenamiento local son pequeños datos que un sitio guarda en tu navegador. Esta política vale para
    timaitec.com y para la app de Timai.</p>

    <h2>En este sitio (timaitec.com)</h2>
    <ul>
      <li><b>No usamos cookies.</b> Ni de publicidad, ni de analítica, ni de redes sociales.</li>
      <li>Guardamos en tu navegador solo una marca de que ya viste el aviso de cookies, para no volver a mostrártelo.</li>
      <li>Las tipografías se cargan desde Google Fonts, que recibe tu dirección IP. Google Fonts no pone cookies.</li>
    </ul>

    <h2>En la app de Timai</h2>
    <p>La app usa almacenamiento local del navegador, que es <b>estrictamente necesario</b> para funcionar:</p>
    <table class="tabla">
      <thead><tr><th>Dato</th><th>Para qué</th><th>Duración</th></tr></thead>
      <tbody>
        <tr><td>Sesión</td><td>Mantenerte con la sesión abierta</td><td>Hasta que cerrás sesión</td></tr>
        <tr><td>Preferencias</td><td>Recordar tu equipo elegido y la voz</td><td>Hasta que las borrás</td></tr>
        <tr><td>Archivos de la app</td><td>Que la app abra rápido y se pueda instalar</td><td>Hasta la próxima versión</td></tr>
      </tbody>
    </table>
    <p>Como son necesarios, no piden consentimiento. No hay cookies de terceros ni de seguimiento.</p>

    <h2>Cómo borrarlas</h2>
    <p>Podés borrar las cookies y el almacenamiento de cualquier sitio desde la configuración de tu navegador. Si lo hacés en la
    app, vas a tener que volver a entrar con tu email.</p>

    <h2>Contacto</h2>
    <p>Consultas: <a href="mailto:{CONTACTO}">{CONTACTO}</a>. Más información en la <a href="privacidad.html">política de privacidad</a>.</p>
  </article>"""
    pagina("cookies", "Política de cookies — Timai Tec", "Qué cookies y almacenamiento usan timaitec.com y la app de Timai.", cuerpo)


if __name__ == "__main__":
    inicio(); tech(); glasses(); desktop(); print_(); privacidad(); cookies()
