"""Arma el sitio timaitec.com (carpeta web/) con un menú y un pie comunes.

    ..\\escritorio\\.venv\\Scripts\\python.exe armar_web.py

Cada página se escribe completa en web/<nombre>.html. Editar acá, no en los .html.
"""

from pathlib import Path

WEB = Path(__file__).resolve().parent.parent / "web"
APP = "https://timai-print.onrender.com"
CONTACTO = "privacidad@timaitec.com"
V = "5"  # versión de estilo.css / sitio.js (subir al cambiarlos)

PRODUCTOS = [
    ("tech", "Tech", "tech.html"),
    ("glasses", "Glasses", "glasses.html"),
    ("module", "Module", "module.html"),
    ("desktop", "Desktop", "desktop.html"),
    ("print", "Print", "print.html"),
    ("cam", "Cam", "cam.html"),
    ("arm", "Arm", "arm.html"),
]


def pagina(nombre, titulo, descripcion, cuerpo, activo="", imagen="img/hero.webp", ojos=False):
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
    <a href="tech.html">Timai Tech</a><a href="glasses.html">Timai Glasses</a><a href="module.html">Timai Module</a>
    <a href="desktop.html">Timai Desktop</a><a href="print.html">Timai Print</a>
    <a href="cam.html">Timai Cam</a><a href="arm.html">Timai Arm</a>
  </div>
  <div class="pie-col">
    <b>Legal</b>
    <a href="privacidad.html">Política de privacidad</a><a href="cookies.html">Política de cookies</a>
    <a href="mailto:{CONTACTO}">{CONTACTO}</a>
  </div>
  <span class="pie-copy">© 2026 Timai Tec</span>
</footer>

<script src="ojos.js?v=1"></script>
<script src="sitio.js?v={V}"></script>{'''
<script src="ojos-foto.js?v=''' + V + '''"></script>''' if ojos else ""}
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


def portada_producto(nombre, lema, bajada, imagen, alt, estado, acciones="", ojos=False):
    clase = "prod-foto ojos-foto" if ojos else "prod-foto"
    pista = '<figcaption>Mové el mouse: te sigue con la mirada.</figcaption>' if ojos else ""
    return f"""  <section class="prod-hero">
    <div class="prod-texto">
      <span class="etiqueta acento">{estado}</span>
      <h1>{nombre}</h1>
      <p class="lema">{lema}</p>
      <p class="bajada">{bajada}</p>
      {acciones}
    </div>
    <figure class="{clase}"><img src="{imagen}" alt="{alt}" width="1168" height="880">{pista}</figure>
  </section>"""


def galeria(fotos, titulo="Mirálo de cerca"):
    """fotos: [(img, alt, pie)]"""
    items = "".join(
        f'<figure><img src="{i}" alt="{a}" loading="lazy" width="1168" height="880"><figcaption>{p}</figcaption></figure>'
        for i, a, p in fotos)
    return f"""  <section class="seccion">
    <h2 class="titulo">{titulo}</h2>
    <div class="galeria">{items}</div>
  </section>"""


def banda_module(texto):
    return f"""  <section class="seccion">
    <a class="banda" href="module.html">
      <img src="img/module.webp" alt="Timai Module: el núcleo intercambiable" loading="lazy">
      <div><span class="etiqueta acento">Funciona con Timai Module</span>
        <h2>Un cerebro, dos cuerpos.</h2><p>{texto}</p><span class="ver">Conocé Timai Module →</span></div>
    </a>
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
        ("glasses.html", "img/glasses.webp", "Timai Glasses: lentes inteligentes negros con su estuche", "Timai Glasses",
         "Timai en tus lentes: te escucha, mira lo que vos mirás y te responde al oído.", "En desarrollo"),
        ("module.html", "img/module.webp", "Timai Module: núcleo verde intercambiable con contactos dorados", "Timai Module",
         "El cerebro de Timai en una pieza: lo pasás de Tech a Glasses en segundos.", "En desarrollo"),
        ("desktop.html", "img/desktop.webp", "Timai Desktop: la paleta flotante de Timai en un monitor", "Timai Desktop",
         "El asistente que vive arriba de tu pantalla. Pasale el mouse y hablale.", "Beta"),
        ("print.html", "img/print.webp", "Timai Print: impresora 3D imprimiendo y un celular con la cámara en vivo", "Timai Print",
         "Tu impresora 3D, a un mensaje: cámara, avisos y control desde donde estés.", "Beta"),
        ("cam.html", "img/cam-cerca.webp", "Timai Cam: cámara verde chiquita sujeta al marco de una impresora 3D", "Timai Cam",
         "Una cámara chiquita que se pega donde la necesites y se suma a Timai.", "En desarrollo"),
        ("arm.html", "img/arm.webp", "Timai Arm: brazo robótico verde sacando una pieza de la impresora 3D", "Timai Arm",
         "Contestá «sí, sacala» y la pieza sale sola de la cama.", "En desarrollo"),
    ]
    html_t = f"""    <a class="prod grande" href="tech.html">
      <div class="prod-img"><img src="img/tech.webp" alt="Timai Tech: robot de escritorio verde con pantalla plana y dos ojos" loading="lazy"><span class="etiqueta">En desarrollo</span></div>
      <div class="prod-pie"><h2>Timai Tech</h2><p>El compañero de escritorio con carita. Te mira, te habla, te avisa y te acompaña todo el día.</p><span class="ver">Conocelo →</span></div>
    </a>
"""
    for url, img, alt, nom, txt, est in tarjetas:
        html_t += f"""    <a class="prod" href="{url}">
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

  <section class="cifras">
    <div><b>7</b><span>productos, un mismo Timai</span></div>
    <div><b>1</b><span>cuenta para todo</span></div>
    <div><b>100%</b><span>en español rioplatense</span></div>
    <div><b>0</b><span>cookies de seguimiento</span></div>
  </section>

  <section id="productos" class="seccion">
    <h2 class="titulo">Un Timai para cada lugar</h2>
    <div class="productos">
{html_t}    </div>
  </section>

  <section class="seccion">
    <h2 class="titulo">Un cerebro, muchos cuerpos</h2>
    <div class="dos-col">
      <div>
        <p class="bajada">El corazón de Timai Tech y de Timai Glasses es el mismo: <b>Timai Module</b>. Tiene el procesador,
        los micrófonos, la memoria y la conexión. Lo sacás de uno y lo ponés en el otro en segundos.</p>
        <ul class="lista-check">
          <li>Comprás un solo Module y lo usás en los dos.</li>
          <li>Funciona en uno a la vez: el que tenga el Module puesto es el que está activo.</li>
          <li>Tu Timai sigue siendo el mismo: recuerda tu cuenta, tus preferencias y cómo hablás.</li>
        </ul>
        <p class="mas"><a href="module.html">Cómo funciona Timai Module →</a></p>
      </div>
      <div class="galeria dos">
        <figure><img src="img/module-tech.webp" alt="Mano metiendo Timai Module en la parte de atrás de Timai Tech" loading="lazy"><figcaption>En Timai Tech</figcaption></figure>
        <figure><img src="img/module-glasses.webp" alt="Dedos encastrando Timai Module en la patilla de Timai Glasses" loading="lazy"><figcaption>En Timai Glasses</figcaption></figure>
      </div>
    </div>
  </section>

  <section id="como" class="seccion">
    <h2 class="titulo">Cómo lo hacemos</h2>
    <div class="funciones">
      <div class="funcion"><span class="num">01</span><h3>Una sola cabeza</h3><p>Todos los productos usan el mismo Timai: lo que configurás en uno lo reconocen los demás. Le hablás igual en el escritorio, en los lentes o en la PC.</p></div>
      <div class="funcion"><span class="num">02</span><h3>Primero en tu casa</h3><p>Lo que se puede hacer en tu red, se hace en tu red. Las cámaras y los archivos van directo entre tus equipos; a internet solo sale lo necesario.</p></div>
      <div class="funcion"><span class="num">03</span><h3>Modelo propio</h3><p>Estamos entrenando nuestro propio modelo de IA para que Timai pueda pensar sin depender de servicios de afuera. Mientras tanto, la voz puede usar un servicio externo que vos elegís activar.</p></div>
      <div class="funcion"><span class="num">04</span><h3>Diseño y prototipos acá</h3><p>Diseñamos el hardware, lo imprimimos en 3D y lo probamos en uso real antes de fabricarlo. Las carcasas de los prototipos salen de nuestras propias impresoras.</p></div>
      <div class="funcion"><span class="num">05</span><h3>Piezas que se reusan</h3><p>Timai Module va en más de un producto. Menos aparatos repetidos, menos gasto y menos basura electrónica.</p></div>
      <div class="funcion"><span class="num">06</span><h3>En español, de verdad</h3><p>Pensado en rioplatense desde el primer día: entiende cómo hablamos y contesta como hablamos.</p></div>
    </div>
  </section>

  <section class="seccion">
    <h2 class="titulo">Así se conectan</h2>
    <div class="flujo">
      <div class="nodo"><b>Tech · Glasses</b><span>con Timai Module</span></div>
      <div class="flecha">Wi-Fi / BT</div>
      <div class="nodo acento"><b>Timai Desktop</b><span>el centro, en tu PC</span></div>
      <div class="flecha">LAN</div>
      <div class="nodo"><b>Print · Cam · Arm</b><span>tu taller</span></div>
      <div class="flecha">internet</div>
      <div class="nodo"><b>Tu celular</b><span>desde donde estés</span></div>
    </div>
  </section>

  <section class="seccion">
    <div class="precio">
      <div>
        <span class="etiqueta acento">Beta abierta</span>
        <h2 class="titulo">Timai Desktop y Timai Print ya se pueden usar</h2>
        <p>Gratis mientras dure la beta. Los demás productos están en desarrollo: dejá tu cuenta creada y te avisamos primero.</p>
      </div>
      <a class="boton principal" href="{APP}">Crear mi cuenta</a>
    </div>
  </section>"""
    pagina("index", "Timai Tec — Asistentes con carita", "Timai Tec hace asistentes con IA: Timai Tech, Glasses, Module, Desktop, Print, Cam y Arm.", cuerpo)


# ---------------------------------------------------------------- Timai Tech
def tech():
    cuerpo = portada_producto(
        "Timai Tech", "Tu compañero de escritorio.",
        "Un robot chiquito con pantalla plana y carita que vive al lado de tu computadora. Te mira, te escucha, te contesta "
        "hablando, te avisa lo importante y cambia de cara según cómo viene el día.",
        "img/tech-frente.webp", "Timai Tech de frente: robot de escritorio verde con pantalla plana", "En desarrollo",
        f'<div class="acciones"><a class="boton principal" href="{APP}">Avisame cuando salga</a><a class="boton" href="#specs">Especificaciones ↓</a></div>',
        ojos=True)
    cuerpo += f"""
  <section class="seccion">
    <h2 class="titulo">Lo que hace</h2>
    {funciones([
        ("Te mira y te sigue", "Un sensor de presencia le dice dónde estás y los ojos te siguen. La carita cambia: contento, curioso, sorprendido o dormido cuando no hay nada que hacer."),
        ("Le hablás y te contesta", "Decile «Timai» y pedile lo que necesites: la hora, un recordatorio, una cuenta, o que te lea un aviso."),
        ("Avisos de tus cosas", "Muestra en la pantalla lo que pasa en tus otros Timai: la impresión que terminó, un mensaje de la PC o un recordatorio."),
        ("Botón de silencio físico", "Un botón arriba corta el micrófono por hardware. Cuando está apagado, la luz lo muestra y no hay forma de escuchar."),
        ("Pantalla plana de verdad", "Un panel plano de 3,5 pulgadas detrás de vidrio, con marco. Se ve bien de frente y de costado, y se cambia fácil si se rompe."),
        ("Cerebro intercambiable", "Funciona con Timai Module, que se saca por atrás. El mismo Module te sirve para Timai Glasses."),
        ("Temporizadores y rutinas", "«Timai, avisame en 20 minutos», «poné la rutina de la mañana». Te lo muestra en la carita y te lo dice."),
        ("Conectado a tu PC", "Se empareja con Timai Desktop y usa la misma cuenta. Lo que le enseñás a uno lo sabe el otro."),
        ("Complementos", "Se le pueden sumar funciones nuevas con complementos, igual que a los demás Timai."),
    ])}
  </section>

{galeria([
    ("img/tech.webp", "Timai Tech en un escritorio con taza y laptop, ojos encendidos", "Al lado de tu compu, siempre atento."),
    ("img/module-tech.webp", "Timai Module entrando en la ranura de atrás de Timai Tech", "Atrás: ranura para Timai Module y USB-C."),
    ("img/hero.webp", "Timai Tech y Timai Glasses sobre un escritorio con luz de mañana", "Con Timai Glasses, comparten el mismo Module."),
])}

  <section class="seccion">
    <h2 class="titulo">Sus caras</h2>
    <div class="caras">
      <div><span class="cara c-normal"><i></i><i></i></span><b>Atento</b><p>Te está escuchando o esperando.</p></div>
      <div><span class="cara c-feliz"><i></i><i></i></span><b>Contento</b><p>Algo salió bien: terminó la impresión o cumpliste una tarea.</p></div>
      <div><span class="cara c-sorpresa"><i></i><i></i></span><b>Sorprendido</b><p>Te escuchó decir «Timai».</p></div>
      <div><span class="cara c-guino"><i></i><i></i></span><b>Pícaro</b><p>Te hace un guiño cada tanto, porque sí.</p></div>
      <div><span class="cara c-dormido"><i></i><i></i></span><b>Dormido</b><p>No hay nadie cerca: baja el brillo y descansa.</p></div>
    </div>
  </section>

  <section id="specs" class="seccion dos-col">
    <div>
      <h2 class="titulo">Especificaciones</h2>
      {ficha([
        ("Tamaño", "11 × 11 × 10 cm"), ("Peso", "≈ 320 g (con Module)"),
        ("Pantalla", "3,5″ IPS plana, 480 × 320, vidrio frontal y marco"), ("Cerebro", "Timai Module (se vende aparte o en combo)"),
        ("Micrófonos", "En el Module, con corte físico en el cuerpo"), ("Parlante", "3 W, rango completo, en el cuerpo"),
        ("Sensores", "Presencia y luz ambiente"), ("Conexión", "Wi-Fi 2,4 GHz y Bluetooth 5 (por el Module)"),
        ("Alimentación", "USB-C, 5 V / 2 A"), ("Batería", "No: va siempre enchufado"),
        ("Carcasa", "Plástico mate, verde Timai o carbón"), ("Idioma", "Español rioplatense"),
      ])}
      {AVISO_SPECS}
    </div>
    <div>
      <h2 class="titulo">En la caja</h2>
      <ul class="lista-check">
        <li>Timai Tech (cuerpo con pantalla y parlante)</li><li>Timai Module, en el combo</li>
        <li>Cable USB-C de 1,5 m</li><li>Guía rápida en español</li>
      </ul>
      <h2 class="titulo espacio">Qué necesitás</h2>
      <ul class="lista-check">
        <li>Wi-Fi de 2,4 GHz en tu casa u oficina.</li>
        <li>Un Timai Module (si ya tenés uno de tus Glasses, te sirve).</li>
        <li>Una cuenta de Timai (gratis).</li>
        <li>Para todas las funciones: Timai Desktop en una PC con Windows.</li>
      </ul>
    </div>
  </section>

{banda_module("Si ya tenés Timai Glasses, comprá solo el cuerpo de Timai Tech y usá el mismo Module. Te sale más barato.")}

{bloque_privacidad("tech", [
    "El micrófono tiene corte físico: con el botón apagado no puede escuchar.",
    "Solo empieza a mandar tu voz después de oír «Timai». Antes de eso, todo queda en el aparato.",
    "No tiene cámara. El sensor de presencia no saca fotos ni identifica a nadie.",
    "No guardamos grabaciones de tu voz.",
])}

  <section class="seccion">
    <h2 class="titulo">Preguntas</h2>
    {preguntas([
        ("¿Cuándo sale?", "Está en desarrollo, con prototipos en prueba. Creá tu cuenta y te avisamos antes que a nadie."),
        ("¿Cuánto va a costar?", "Todavía no tiene precio definido. Va a haber dos opciones: el combo con Module, o solo el cuerpo para quien ya tenga un Module."),
        ("¿Funciona sin la PC?", "Sí, para hablarle, recordatorios y su carita. Los avisos de tus otros Timai necesitan Timai Desktop."),
        ("¿Escucha todo el tiempo?", "Espera a oír «Timai» y recién ahí empieza a mandar lo que decís. Con el botón de silencio el micrófono queda cortado por hardware."),
        ("¿Por qué la pantalla es plana?", "Porque es más resistente, más barata de reponer y se ve igual de bien. Preferimos algo que dure."),
    ])}
  </section>"""
    pagina("tech", "Timai Tech — Tu compañero de escritorio", "Timai Tech: robot de escritorio con pantalla plana y carita que te mira, te escucha y te avisa.", cuerpo, "tech", "img/tech.webp", ojos=True)


# ---------------------------------------------------------------- Timai Glasses
def glasses():
    cuerpo = portada_producto(
        "Timai Glasses", "Timai, a la altura de tus ojos.",
        "Lentes livianos con parlantes al oído y una cámara chiquita. Le preguntás algo a Timai y te contesta "
        "sin sacar el celular; si querés, le mostrás lo que estás mirando.",
        "img/glasses.webp", "Timai Glasses: lentes inteligentes negros con detalle verde y su estuche de carga", "En desarrollo",
        f'<div class="acciones"><a class="boton principal" href="{APP}">Avisame cuando salga</a><a class="boton" href="#specs">Especificaciones ↓</a></div>')
    cuerpo += f"""
  <section class="seccion">
    <h2 class="titulo">Lo que hace</h2>
    {funciones([
        ("Preguntale lo que sea", "«Timai, ¿qué tengo hoy?», «¿cuánto es en dólares?». Te contesta al oído, sin que nadie más escuche."),
        ("Mirá y preguntá", "Tocás la patilla y Timai mira por un momento lo que tenés adelante: te lee un cartel, te explica una pieza o te dice qué es."),
        ("Avisos discretos", "Te susurra lo importante: que terminó la impresión, un recordatorio o un mensaje de tu PC."),
        ("Música y llamadas", "Funcionan como auriculares abiertos para el celular, sin taparte los oídos."),
        ("Con receta", "El frente admite lentes graduados, de sol o transparentes."),
        ("Cerebro intercambiable", "El Timai Module se encastra en la patilla derecha. Es el mismo que usa Timai Tech."),
        ("Estuche que carga", "El estuche carga los lentes y el Module a la vez, y guarda energía para varios días."),
        ("Traducción al oído", "Pedile que te traduzca lo que te dicen y te lo dice en español (función prevista)."),
        ("Livianos", "Pensados para usar todo el día: el peso va repartido entre las dos patillas."),
    ])}
  </section>

{galeria([
    ("img/module-glasses.webp", "Dedos encastrando Timai Module en la patilla derecha de Timai Glasses", "El Module va en la patilla derecha, a ras."),
    ("img/hero.webp", "Timai Glasses junto a Timai Tech en un escritorio", "Junto a Timai Tech: mismo Module, distinto cuerpo."),
])}

  <section id="specs" class="seccion dos-col">
    <div>
      <h2 class="titulo">Especificaciones</h2>
      {ficha([
        ("Peso", "≈ 48 g con Module"), ("Cámara", "8 MP en el frente, con luz testigo"),
        ("Cerebro", "Timai Module en la patilla derecha"), ("Micrófonos", "En el Module, con reducción de ruido"),
        ("Audio", "Parlantes abiertos en las patillas"), ("Conexión", "Bluetooth 5.3 y Wi-Fi (por el Module)"),
        ("Batería", "≈ 4 h de uso mixto"), ("Estuche", "Carga USB-C, ≈ 3 recargas completas"),
        ("Controles", "Toque y deslizamiento en la patilla"), ("Resistencia", "Salpicaduras y sudor (IPX4)"),
        ("Lentes", "Intercambiables, admite graduación"), ("Compatible", "Android, iPhone y Timai Desktop"),
      ])}
      {AVISO_SPECS}
    </div>
    <div>
      <h2 class="titulo">En la caja</h2>
      <ul class="lista-check">
        <li>Timai Glasses</li><li>Timai Module, en el combo</li><li>Estuche de carga</li><li>Cable USB-C</li><li>Paño de limpieza y guía rápida</li>
      </ul>
      <h2 class="titulo espacio">Qué necesitás</h2>
      <ul class="lista-check">
        <li>Un Timai Module (si ya tenés uno de tu Timai Tech, te sirve).</li>
        <li>Un celular con Android o iPhone y la app de Timai.</li>
        <li>Una cuenta de Timai (gratis).</li>
      </ul>
    </div>
  </section>

{banda_module("Si ya tenés Timai Tech, comprá solo los lentes y pasale el Module cuando salgas. Te sale más barato.")}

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
        ("¿Puedo usar los lentes y Timai Tech a la vez?", "Con un solo Module, no: funciona el que lo tenga puesto. Si querés los dos a la vez, comprás un segundo Module."),
    ])}
  </section>"""
    pagina("glasses", "Timai Glasses — Timai a la altura de tus ojos", "Timai Glasses: lentes inteligentes con Timai, cámara con luz testigo, audio al oído y Timai Module.", cuerpo, "glasses", "img/glasses.webp")


# ---------------------------------------------------------------- Timai Module
def module():
    cuerpo = portada_producto(
        "Timai Module", "Un cerebro. Dos cuerpos.",
        "Timai Module es el núcleo de Timai: procesador, micrófonos, memoria y conexión en una pieza del tamaño de un encendedor. "
        "Se pone en Timai Tech o en Timai Glasses, y se saca en segundos. Comprás uno y lo usás en los dos.",
        "img/module.webp", "Timai Module: núcleo verde con extremos grises y contactos dorados, sobre un escritorio", "En desarrollo",
        f'<div class="acciones"><a class="boton principal" href="{APP}">Avisame cuando salga</a><a class="boton" href="#como-cambia">Cómo se cambia ↓</a></div>')
    cuerpo += f"""
  <section class="seccion">
    <h2 class="titulo">Por qué un módulo</h2>
    {funciones([
        ("Pagás una vez", "Timai Tech y Timai Glasses usan casi los mismos componentes. En vez de pagarlos dos veces, los pagás una: en el Module."),
        ("Uno a la vez", "El producto que tenga el Module puesto es el que está activo. El otro queda en reposo, esperando."),
        ("Siempre el mismo Timai", "Tu cuenta, tus preferencias y lo que le enseñaste viajan con el Module."),
        ("Se cambia sin herramientas", "Imanes lo alinean y seis contactos dorados lo conectan. Ni tornillos ni cables."),
        ("Se actualiza solo", "Cuando sale una versión nueva del software, el Module la baja por Wi-Fi."),
        ("Pensado para durar", "Si mañana sale un cuerpo nuevo de Timai, tu Module le va a servir."),
    ])}
  </section>

  <section id="como-cambia" class="seccion dos-col">
    <div>
      <h2 class="titulo">Cómo se cambia</h2>
      <ol class="pasos">
        <li><span><b>Sacalo.</b> En Timai Tech se saca tirando desde la ranura de atrás; en Glasses, empujando la patilla hacia afuera.</span></li>
        <li><span><b>Ponelo en el otro.</b> Los imanes lo acomodan solos y hace clic cuando conecta.</span></li>
        <li><span><b>Listo.</b> La luz del Module parpadea en verde y Timai te saluda en el producto nuevo. Tarda menos de 5 segundos.</span></li>
      </ol>
    </div>
    <div class="galeria dos">
      <figure><img src="img/module-tech.webp" alt="Mano metiendo Timai Module en la parte de atrás de Timai Tech" loading="lazy"><figcaption>En Timai Tech: ranura de atrás.</figcaption></figure>
      <figure><img src="img/module-glasses.webp" alt="Dedos encastrando Timai Module en la patilla de Timai Glasses" loading="lazy"><figcaption>En Timai Glasses: patilla derecha.</figcaption></figure>
    </div>
  </section>

  <section class="seccion">
    <h2 class="titulo">Qué conviene comprar</h2>
    <div class="opciones">
      <div class="opcion"><b>Solo Timai Tech</b><p>Combo Tech + Module.</p></div>
      <div class="opcion"><b>Solo Timai Glasses</b><p>Combo Glasses + Module.</p></div>
      <div class="opcion acento"><b>Los dos, uno a la vez</b><p>Un combo + el otro cuerpo solo. <span>La opción más barata.</span></p></div>
      <div class="opcion"><b>Los dos a la vez</b><p>Los dos combos, cada uno con su Module.</p></div>
    </div>
  </section>

  <section class="seccion dos-col">
    <div>
      <h2 class="titulo">Especificaciones</h2>
      {ficha([
        ("Tamaño", "48 × 22 × 11 mm"), ("Peso", "≈ 14 g"),
        ("Procesador", "ESP32-S3 doble núcleo 240 MHz, con aceleración para IA"), ("Memoria", "8 MB PSRAM + 16 MB flash"),
        ("Micrófonos", "2, con reducción de ruido"), ("Conexión", "Wi-Fi 2,4 GHz y Bluetooth 5"),
        ("Conector", "6 contactos dorados con imanes"), ("Batería", "Pequeña de respaldo (para el cambio de cuerpo)"),
        ("Luz", "LED de estado verde"), ("Compatible", "Timai Tech y Timai Glasses"),
      ])}
      {AVISO_SPECS}
    </div>
    <div>
      <h2 class="titulo">Lo que tiene cada parte</h2>
      <ul class="lista-check">
        <li><b>En el Module:</b> procesador, memoria, micrófonos, Wi-Fi y Bluetooth.</li>
        <li><b>En Timai Tech:</b> pantalla plana, parlante, sensores y botón de silencio.</li>
        <li><b>En Timai Glasses:</b> cámara, parlantes al oído, batería y controles táctiles.</li>
      </ul>
    </div>
  </section>

{bloque_privacidad("module", [
    "Tus datos viajan con el Module, cifrados. Si lo perdés, lo bloqueás desde tu cuenta.",
    "Al venderlo o regalarlo, un borrado de fábrica desde la app deja el Module como nuevo.",
    "El Module no guarda grabaciones de voz ni fotos.",
])}

  <section class="seccion">
    <h2 class="titulo">Preguntas</h2>
    {preguntas([
        ("¿Puedo usar Tech y Glasses al mismo tiempo con un Module?", "No. Funciona el que tenga el Module puesto. Para usarlos a la vez necesitás dos."),
        ("¿Se rompe de tanto sacarlo y ponerlo?", "Está pensado para miles de cambios. Los contactos son resortes dorados, como los de los relojes inteligentes."),
        ("¿Si lo pierdo, pierdo todo?", "No. Tu cuenta está a salvo: ponés un Module nuevo, entrás y recuperás tus preferencias."),
        ("¿Cuándo sale?", "Junto con Timai Tech y Timai Glasses. Creá tu cuenta y te avisamos."),
    ])}
  </section>"""
    pagina("module", "Timai Module — Un cerebro, dos cuerpos", "Timai Module: el núcleo intercambiable de Timai que se usa en Timai Tech y en Timai Glasses.", cuerpo, "module", "img/module.webp")


# ---------------------------------------------------------------- Timai Cam
def cam():
    cuerpo = portada_producto(
        "Timai Cam", "Ojos extra para Timai.",
        "Una cámara Wi-Fi chiquita que se pega con imán o se atornilla donde la necesites: en la impresora, en el taller "
        "o en la puerta. Se suma a Timai y la ves desde la PC o el celular.",
        "img/cam.webp", "Timai Cam: cámara verde chiquita sujeta al marco de una impresora 3D mientras imprime", "En desarrollo",
        f'<div class="acciones"><a class="boton principal" href="{APP}">Avisame cuando salga</a></div>')
    cuerpo += f"""
  <section class="seccion">
    <h2 class="titulo">Lo que hace</h2>
    {funciones([
        ("Para cualquier impresora", "Si tu impresora no tiene cámara, o la que tiene se ve mal, Timai Cam le da una vista clara de la cama."),
        ("Avisos inteligentes", "Timai mira la impresión y te avisa si parece que algo salió mal (función prevista)."),
        ("Se pone en segundos", "Imán, clip o tornillo de 1/4″. Brazo articulado para apuntar justo donde querés."),
        ("En vivo desde donde estés", "La ves en Timai Desktop y en la app del celular, igual que la cámara de la impresora."),
        ("Sin nube", "El video va por tu red a Timai Desktop. Sale a internet solo mientras lo mirás desde afuera."),
        ("Varias a la vez", "Sumá las que quieras: cada una aparece con su nombre."),
    ])}
  </section>

  <section class="seccion dos-col">
    <div>
      <h2 class="titulo">Especificaciones</h2>
      {ficha([
        ("Tamaño", "4 × 4 × 3,5 cm"), ("Peso", "≈ 40 g"),
        ("Sensor", "2 MP, 1600 × 1200"), ("Video", "Hasta 1280 × 720 a 15 cuadros"),
        ("Lente", "Gran angular, 120°"), ("Procesador", "ESP32-S3"),
        ("Conexión", "Wi-Fi 2,4 GHz"), ("Alimentación", "USB-C, 5 V"),
        ("Montaje", "Imán, clip y rosca de 1/4″"), ("Luz", "LED de estado (prendido = transmitiendo)"),
      ])}
      {AVISO_SPECS}
    </div>
    <div>
      <h2 class="titulo">Qué necesitás</h2>
      <ul class="lista-check">
        <li>Timai Desktop en una PC de la misma red.</li>
        <li>Wi-Fi de 2,4 GHz.</li>
        <li>Un cargador USB común.</li>
      </ul>
    </div>
  </section>

{bloque_privacidad("cam", [
    "El video va por tu red local a tu PC. No se graba en nuestros servidores.",
    "La luz de la cámara se prende siempre que está transmitiendo.",
    "Usala respetando la privacidad de los demás: no la apuntes a lugares de otras personas.",
])}"""
    pagina("cam", "Timai Cam — Ojos extra para Timai", "Timai Cam: cámara Wi-Fi chiquita que se suma a Timai, ideal para impresoras 3D.", cuerpo, "cam", "img/cam.webp")


# ---------------------------------------------------------------- Timai Arm
def arm():
    cuerpo = portada_producto(
        "Timai Arm", "«¿La saco?» «Sí.» Y la saca.",
        "Un brazo robótico de escritorio que trabaja junto a tu impresora 3D. Cuando termina una pieza y le decís que sí, "
        "la despega de la cama, la deja en la bandeja y la impresora queda lista para la próxima.",
        "img/arm.webp", "Timai Arm: brazo robótico verde sacando una pieza gris de la cama de una impresora 3D", "En desarrollo",
        f'<div class="acciones"><a class="boton principal" href="{APP}">Avisame cuando salga</a><a class="boton" href="print.html">Funciona con Timai Print →</a></div>')
    cuerpo += f"""
  <section class="seccion">
    <h2 class="titulo">Lo que hace</h2>
    {funciones([
        ("Saca la pieza", "Cuando Timai Print te pregunta «¿la saco?» y contestás que sí, Timai Arm la retira de la cama."),
        ("Imprime en cadena", "Pedile varias copias: saca cada una y arranca la siguiente, sin que estés."),
        ("Espera lo justo", "Si le decís «en 10 minutos», espera a que la cama se enfríe y la pieza se despegue sola."),
        ("Seguro", "Se mueve despacio, frena si toca algo y nunca entra a la impresora mientras está imprimiendo."),
        ("Se calibra solo", "Le mostrás una vez dónde está la cama y la bandeja, y lo recuerda."),
        ("Programable", "Con complementos puede hacer otras tareas simples del taller."),
    ])}
  </section>

  <section class="seccion dos-col">
    <div>
      <h2 class="titulo">Especificaciones</h2>
      {ficha([
        ("Altura", "≈ 30 cm extendido"), ("Ejes", "4 + pinza de dos dedos"),
        ("Alcance", "≈ 28 cm"), ("Carga", "Hasta 250 g"),
        ("Precisión", "± 1 mm"), ("Motores", "Paso a paso con freno"),
        ("Conexión", "Wi-Fi 2,4 GHz y USB-C"), ("Alimentación", "Fuente 12 V incluida"),
        ("Compatible", "Bambu Lab A1 y A1 mini (más modelos, pronto)"), ("Control", "Timai Print / Timai Desktop"),
      ])}
      {AVISO_SPECS}
    </div>
    <div>
      <h2 class="titulo">Qué necesitás</h2>
      <ul class="lista-check">
        <li>Timai Print funcionando con tu impresora.</li>
        <li>Espacio al lado de la impresora (≈ 25 × 25 cm).</li>
        <li>Placa flexible en la cama, para que las piezas se despeguen fácil.</li>
      </ul>
    </div>
  </section>

{bloque_privacidad("arm", [
    "Timai Arm no tiene cámara ni micrófono.",
    "Se maneja desde tu red local: las órdenes van de Timai Desktop al brazo.",
])}"""
    pagina("arm", "Timai Arm — Saca la pieza por vos", "Timai Arm: brazo robótico de escritorio que saca las piezas de tu impresora 3D.", cuerpo, "arm", "img/arm.webp")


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

    <p>En Timai Tec («nosotros») hacemos Timai Tech, Timai Glasses, Timai Module, Timai Desktop, Timai Print, Timai Cam y Timai Arm. Esta política explica qué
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
      <li>Los sensores de luz y presencia se usan solo dentro del aparato para mover los ojos y ajustar el brillo. No sacan fotos ni identifican personas.</li>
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
    <h2 id="module">6. Timai Module</h2>
    <ul>
      <li>El Module guarda, cifrados, los datos necesarios para que Timai te reconozca (tu sesión y tus preferencias).</li>
      <li>Si lo perdés, podés bloquearlo desde tu cuenta. Con un borrado de fábrica desde la app queda sin ningún dato tuyo.</li>
      <li>No guarda grabaciones de voz ni fotos.</li>
    </ul>

    <h2 id="cam">7. Timai Cam</h2>
    <ul>
      <li>El video va por tu red local a tu PC con Timai Desktop. Solo sale a internet, en el momento, si lo mirás desde el celular, y no se guarda.</li>
      <li>La luz de la cámara se prende siempre que está transmitiendo.</li>
      <li>Sos responsable de dónde la instalás: no la apuntes a espacios de otras personas sin su permiso.</li>
    </ul>

    <h2 id="arm">8. Timai Arm</h2>
    <ul>
      <li>No tiene cámara ni micrófono. Recibe órdenes de Timai Desktop por tu red local.</li>
      <li>Solo guardamos, en tu PC, la calibración (dónde están la cama y la bandeja).</li>
    </ul>
  </article>"""
    pagina("privacidad", "Política de privacidad — Timai Tec", "Cómo usa Timai Tec tus datos en todos sus productos.", cuerpo)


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
    inicio(); tech(); glasses(); module(); desktop(); print_(); cam(); arm(); privacidad(); cookies()
