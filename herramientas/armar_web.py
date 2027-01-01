"""Arma el sitio timaitec.com (carpeta web/) con un menú y un pie comunes.

    ..\\escritorio\\.venv\\Scripts\\python.exe armar_web.py

Cada página se escribe completa en web/<nombre>.html. Editar acá, no en los .html.
"""

from pathlib import Path

WEB = Path(__file__).resolve().parent.parent / "web"
APP = "https://timai.5-189-168-144.sslip.io"
CONTACTO = "privacidad@timaitec.com"
SITIO = "https://timaitec.com"
V = "25"  # versión de estilo.css / sitio.js (subir al cambiarlos)

PRODUCTOS = [
    ("tech", "Tech", "/tech"),
    ("glasses", "Glasses", "/glasses"),
    ("module", "Module", "/module"),
    ("desktop", "Desktop", "/desktop"),
    ("print", "Print", "/print"),
    ("cam", "Cam", "/cam"),
    ("ecosistema", "Ecosistema", "/ecosistema"),
    ("ideas", "Ideas", "/ideas"),
]
MODEL_VIEWER = '<script type="module" src="https://ajax.googleapis.com/ajax/libs/model-viewer/3.5.0/model-viewer.min.js"></script>'



def datos_para_buscadores(*cosas):
    """Lo que leen Google y otros buscadores para saber qué es Timai (schema.org). Solo cosas ciertas."""
    import json
    return '\n  <script type="application/ld+json">' + json.dumps({"@context": "https://schema.org", "@graph": list(cosas)}, ensure_ascii=False) + "</script>"


ORGANIZACION = {"@type": "Organization", "@id": f"{SITIO}/#timai", "name": "Timai Tec", "alternateName": ["Timai", "TimAI", "TimAI Tec", "TimAI Tech"], "sameAs": ["https://www.instagram.com/timai_tec/"], "url": f"{SITIO}/", "logo": f"{SITIO}/img/conector.png",
                "description": "Timai es un agente de inteligencia artificial hecho en Uruguay por uruguayos, en español rioplatense.",
                "foundingLocation": {"@type": "Country", "name": "Uruguay"}, "areaServed": ["UY", "AR"], "knowsLanguage": "es-UY"}
APLICACION = {"@type": "SoftwareApplication", "@id": f"{SITIO}/desktop#app", "name": "Timai Desktop", "url": f"{SITIO}/desktop", "image": f"{SITIO}/img/app-pagina.webp",
              "description": "Agente de IA para Windows hecho en Uruguay: chat, programación, diseño, tareas, recordatorios y voz, en español rioplatense.",
              "applicationCategory": "DeveloperApplication", "operatingSystem": "Windows 10, Windows 11", "inLanguage": "es-UY",
              "downloadUrl": "https://apps.microsoft.com/detail/9P9FJLK5NHVQ", "installUrl": "https://apps.microsoft.com/detail/9P9FJLK5NHVQ",
              "offers": {"@type": "Offer", "price": "0", "priceCurrency": "UYU"}, "publisher": {"@id": f"{SITIO}/#timai"}}
TIENDA = "https://apps.microsoft.com/detail/9P9FJLK5NHVQ"   # aprobada el 24/12/2026
PAGINAS = []   # las que van al mapa del sitio


def pagina(nombre, titulo, descripcion, cuerpo, activo="", imagen="img/hero.webp", ojos=False, extra_head=""):
    url = f"{SITIO}/" if nombre == "index" else f"{SITIO}/{nombre}"
    PAGINAS.append(url)
    links = "\n".join(
        f'    <a href="{url}"{" class=\"activo\" aria-current=\"page\"" if clave == activo else ""}>{texto}</a>'
        for clave, texto, url in PRODUCTOS)
    # En «Mi cuenta» no va: al lado del formulario parecía el botón para entrar y solo recargaba la página.
    entrar = "" if nombre == "cuenta" else '  <a class="pastilla entrar" href="/cuenta">Entrar</a>'
    html = f"""<!doctype html>
<html lang="es-UY">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{titulo}</title>
  <meta name="description" content="{descripcion}">
  <link rel="canonical" href="{url}">
  <meta name="theme-color" content="#141619">
  <link rel="icon" href="favicon.ico" sizes="32x32">
  <link rel="icon" href="icono.svg?v=5" type="image/svg+xml">
  <link rel="icon" href="icono-192.png" type="image/png" sizes="192x192">
  <link rel="apple-touch-icon" href="icono-192.png">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="Timai">
  <meta property="og:locale" content="es_UY">
  <meta property="og:url" content="{url}">
  <meta name="twitter:card" content="summary_large_image">
  <meta property="og:title" content="{titulo}">
  <meta property="og:description" content="{descripcion}">
  <meta property="og:image" content="https://timaitec.com/{imagen}">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;700&family=Inter:wght@400;500;600&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="estilo.css?v={V}">{chr(10) + '  <link rel="stylesheet" href="curriculum.css?v=' + V + '">' if nombre == "curriculum" else ""}{extra_head}
</head>
<body>

<header class="nav">
  <a class="marca" href="/" aria-label="Timai Tec, inicio">
    <img data-vivo src="icono.svg?v=5" alt="Timai" width="34" height="34">
    <span>timai tec</span>
  </a>
  <nav class="links" aria-label="Productos">
{links}
  </nav>
{entrar}
</header>

<main>
{cuerpo}
</main>

<footer class="pie">
  <div class="pie-col">
    <div class="marca"><img data-vivo src="icono.svg?v=5" alt="Timai" width="24" height="24"><span>timai tec</span></div>
    <p>El agente de IA hecho en Uruguay, por uruguayos. 100% rioplatense.</p>
  </div>
  <div class="pie-col">
    <b>Productos</b>
    <a href="/tech">Timai Tech</a><a href="/glasses">Timai Glasses</a><a href="/module">Timai Module</a>
    <a href="/desktop">Timai Desktop</a><a href="/print">Timai Print</a>
    <a href="/cam">Timai Cam</a><a href="/ecosistema">Plug · Sense · Button</a>
    <a href="/ideas">Proponé una idea</a>
  </div>
  <div class="pie-col">
    <b>Conocé más</b>
    <a href="/caja">Tu caja en el celular</a><a href="/demo">Probalo en tu negocio</a><a href="/herramientas">Herramientas gratis</a><a href="/agente">Qué es Timai</a><a href="/programar">Programar con Timai</a><a href="/aprender">Aprender a programar</a><a href="/ia-para-pc">IA para tu PC: guía</a>
  </div>
  <div class="pie-col">
    <b>Legal</b>
    <a href="/privacidad">Política de privacidad</a><a href="/cookies">Política de cookies</a>
    <a href="/cookies" data-cookies>Configurar cookies</a>
    <a href="https://www.instagram.com/timai_tec/" target="_blank" rel="noopener">Instagram</a>
    <a href="mailto:{CONTACTO}">{CONTACTO}</a>
  </div>
  <span class="pie-copy">© 2026 Timai Tec</span>
</footer>

<script src="ojos.js?v=1"></script>
<script src="sitio.js?v={V}"></script>
<script src="movimiento.js?v={V}"></script>{'<script src="curriculum.js?v=' + V + '"></script>' if nombre == "curriculum" else ""}{'<script src="probar3d.js?v=' + V + '"></script>' if 'id="probar3d"' in cuerpo else ''}{'<script src="demo.js?v=' + V + '"></script>' if nombre == 'demo' else ''}{'<script src="gratis.js?v=' + V + '"></script>' if 'data-gratis=' in cuerpo else ''}{'<script src="enlacetarjetas.js?v=' + V + '"></script><script src="tarjetas.js?v=' + V + '"></script>' if 'data-tarjetas' in cuerpo else ''}{'<script src="cuenta.js?v=' + V + '"></script>' if nombre == 'cuenta' else ''}{'''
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


def portada_producto(nombre, lema, bajada, imagen, alt, estado, acciones="", ojos=False, pantalla=""):
    clase = "prod-foto ojos-foto" if ojos else "prod-foto"
    datos = f' data-pantalla="{pantalla}"' if pantalla else ""
    pista = '<figcaption>Mové el mouse: te sigue con la mirada.</figcaption>' if ojos else ""
    return f"""  <section class="prod-hero">
    <div class="prod-texto">
      <span class="etiqueta acento">{estado}</span>
      <h1>{nombre}</h1>
      <p class="lema">{lema}</p>
      <p class="bajada">{bajada}</p>
      {acciones}
    </div>
    <figure class="{clase}"{datos}><img src="{imagen}" alt="{alt}" width="1168" height="880">{pista}</figure>
  </section>"""


def galeria(fotos, titulo="Mirálo de cerca", clase=""):
    """fotos: [(img, alt, pie)]"""
    items = "".join(
        f'<figure><img src="{i}" alt="{a}" loading="lazy" width="1168" height="880"><figcaption>{p}</figcaption></figure>'
        for i, a, p in fotos)
    return f"""  <section class="seccion">
    <h2 class="titulo">{titulo}</h2>
    <div class="galeria{clase}">{items}</div>
  </section>"""


def banda_module(texto):
    return f"""  <section class="seccion">
    <a class="banda" href="/module">
      <img src="img/module.webp" alt="Timai Module: el núcleo intercambiable" loading="lazy">
      <div><span class="etiqueta acento">Funciona con Timai Module</span>
        <h2>Un cerebro, dos carcasas.</h2><p>{texto}</p><span class="ver">Conocé Timai Module →</span></div>
    </a>
  </section>"""


def bloque_privacidad(ancla, puntos):
    lis = "".join(f"<li>{p}</li>" for p in puntos)
    return f"""  <section class="seccion">
    <h2 class="titulo">Privacidad</h2>
    <ul class="lista-check">{lis}</ul>
    <p class="mas"><a href="/privacidad#{ancla}">Leé la política de privacidad completa de este producto →</a></p>
  </section>"""


def probar_3d(titulo="Probalo acá: poné tu nombre", piezas="", h="h2"):
    """La pieza que se puede tocar: usa el mismo motor que la app (se copia de ahí)."""
    for n in ("pieza3d.js", "visor3d.js", "piezas-listas.js"):
        (WEB / n).write_bytes((WEB.parent / "escritorio" / "timai_print" / "web" / n).read_bytes())
    return f"""
  <section id="probar3d" class="seccion"{f' data-piezas="{piezas}"' if piezas else ""}>
    <{h} class="titulo">{titulo}</{h}>
    <div class="p3">
      <div class="p3-marco cargando"><canvas></canvas><small class="p3-estado" role="status"></small></div>
      <div class="p3-lado">
        <p class="bajada">Movés una medida y la pieza cambia. Girala con el mouse o con el dedo.</p>
        <div class="p3-elegir" role="group" aria-label="Elegí una pieza"></div>
        <div class="p3-panel"></div>
        <div class="acciones">
          <a class="boton principal" href="/desktop">Pedile la tuya a Timai</a>
          <button type="button" class="boton p3-bajar">Bajar para imprimir</button>
        </div>
        <p class="nota">Esto es Piezas 3D, una parte de Timai Desktop: le decís qué necesitás y te la arma. Es gratis.</p>
      </div>
    </div>
  </section>
"""


def visor_3d(modelos, titulo="Miralo en 3D"):
    """modelos: [(archivo .glb, alt, pie)] — se gira con el mouse o el dedo."""
    items = "".join(
        f'<figure class="visor3d"><model-viewer src="{m}" alt="{a}" camera-controls auto-rotate auto-rotate-delay="0" '
        f'rotation-per-second="18deg" interaction-prompt="none" exposure="1.25" shadow-intensity="0.8" environment-image="neutral" '
        f'touch-action="pan-y" loading="lazy"></model-viewer><figcaption>{p}</figcaption></figure>'
        for m, a, p in modelos)
    clase = "modelos3d" if len(modelos) > 1 else ""
    return f"""  <section class="seccion">
    <h2 class="titulo">{titulo}</h2>
    <p class="bajada">Arrastrá para girarlo. Es un modelo preliminar del diseño.</p>
    <div class="{clase}">{items}</div>
  </section>"""


AVISO_SPECS = '<p class="nota-specs">Especificaciones preliminares del diseño final. Pueden cambiar antes del lanzamiento.</p>'


# ---------------------------------------------------------------- inicio
def inicio():
    tarjetas = [
        ("/glasses", "img/glasses.webp", "Timai Glasses: lentes inteligentes negros con su estuche", "Timai Glasses",
         "Timai en tus lentes: te escucha, mira lo que vos mirás y te responde al oído.", "En desarrollo"),
        ("/module", "img/module.webp", "Timai Module: núcleo verde chiquito con contactos dorados, delante de Timai Tech y Timai Glasses", "Timai Module",
         "Todo el cerebro de Timai en una pieza. Tech y Glasses son las carcasas: lo pasás de una a otra.", "En desarrollo"),
        ("/desktop", "img/desktop.webp", "Timai Desktop: la paleta flotante de Timai en un monitor", "Timai Desktop",
         "El asistente que vive arriba de tu pantalla. Le hablás, crea con vos y te lleva las cuentas del negocio.", "Beta"),
        ("/print", "img/print.webp", "Timai Print: impresora 3D imprimiendo de noche en un taller", "Timai Print",
         "Tu impresora 3D, a un mensaje: cámara, avisos y control desde donde estés.", "Beta"),
        ("/cam", "img/cam-estante.webp", "Timai Cam: cámara verde chiquita en una biblioteca del living", "Timai Cam",
         "Una cámara chiquita que ponés donde la necesites: el living, la entrada, las plantas o el taller.", "En desarrollo"),
        ("/ecosistema#plug", "img/plug.webp", "Timai Plug: enchufe inteligente verde con el cable de una impresora 3D", "Timai Plug",
         "Corta la corriente sola si algo anda mal y apaga la impresora cuando termina.", "En desarrollo"),
        ("/ecosistema#sense", "img/sense.webp", "Timai Sense: sensor redondo verde dentro de un gabinete de impresora", "Timai Sense",
         "Huele el humo, mide la temperatura y te avisa antes de que sea un problema.", "En desarrollo"),
        ("/ecosistema#button", "img/button.webp", "Timai Button: botón redondo verde junto a un teclado", "Timai Button",
         "Un botón físico para Timai: «sí, sacala», pausar o lo que vos quieras.", "En desarrollo"),
    ]
    html_t = f"""    <a class="prod grande" href="/tech">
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
    html_t += """    <a class="prod prod-idea" href="/ideas">
      <div class="prod-pie"><h2>¿Qué hacemos ahora?</h2><p>El próximo producto lo podés pensar vos. Contanos qué te falta en tu casa, tu estudio o tu negocio.</p><span class="ver">Proponé una idea →</span></div>
    </a>
"""
    cuerpo = f"""  <section class="hero-tec">
    <div class="hero-tec-texto">
      <h1>Conocé a <span class="acento-txt">Timai</span>.</h1>
      <p class="bajada"><b>El agente de IA hecho en Uruguay, por uruguayos.</b> Habla rioplatense, programa, diseña, navega,
      te recuerda las cosas y cuida tus datos. Hoy en tu PC y tu celular; mañana, también en tu escritorio y en tus lentes.</p>
      <div class="acciones">
        <a class="boton principal solo-pc" href="/desktop">Usalo gratis en tu PC</a><a class="boton principal solo-cel" href="{APP}">Usalo gratis en tu celular</a>
        <a class="boton" href="#productos">Todos los productos ↓</a>
      </div>
    </div>
    <figure class="hero-tec-foto"><img src="img/hero.webp" alt="Timai Tech sobre un escritorio, junto a Timai Glasses y una laptop" width="1344" height="752"></figure>
  </section>

  <a class="despertalo" id="despertalo" href="/robot">
    <img src="img/robot/portada.webp" alt="Timai dormido sobre un escritorio, de noche" width="1180" height="940">
    <span><b>No lo despiertes.</b><i>Timai está durmiendo. Tocalo y fijate cuánto te cuesta.</i><em>Ir a molestarlo</em><small>Escena creada con IA. El robot está en desarrollo.</small></span>
  </a>

  <section class="cifras">
    <div><b>9</b><span>productos, un mismo Timai</span></div>
    <div><b>1</b><span>cuenta para todo</span></div>
    <div><b>100%</b><span>en español rioplatense</span></div>
    <div><b>0</b><span>cookies sin tu permiso</span></div>
  </section>

{probar_3d()}
  <section class="seccion">
    <h2 class="titulo">Un agente de IA, pero de acá</h2>
    {funciones([
        ("Hecho en Uruguay", 'Lo pensamos y lo desarrollamos uruguayos, en Uruguay. <a href="/agente">Conocé qué es Timai →</a>'),
        ("Totalmente rioplatense", "Te habla de vos y te entiende el «ta», el «bo» y el «che». No hace falta hablarle en neutro."),
        ("Te ayuda a programar", 'Escribe el código, te muestra cada cambio y lo probás al lado. <a href="/programar">Programar con Timai →</a>'),
    ])}
  </section>

  <section id="productos" class="seccion">
    <h2 class="titulo">Un Timai para cada lugar</h2>
    <div class="productos">
{html_t}    </div>
  </section>

  <section class="seccion">
    <h2 class="titulo">Un cerebro, dos carcasas</h2>
    <div class="dos-col">
      <div>
        <p class="bajada">Todo lo que piensa está en <b>Timai Module</b>: procesador, micrófonos, memoria, conexión y batería.
        Timai Tech y Timai Glasses son las carcasas. Sacás el Module de una y lo ponés en la otra en segundos.</p>
        <ul class="lista-check">
          <li>Comprás un solo Module y lo usás en las dos carcasas.</li>
          <li>Funciona en una a la vez: la que tenga el Module puesto es la que está activa.</li>
          <li>Tu Timai sigue siendo el mismo: recuerda tu cuenta, tus preferencias y cómo hablás.</li>
        </ul>
        <p class="mas"><a href="/module">Cómo funciona Timai Module →</a></p>
      </div>
      <div class="galeria dos">
        <figure><img src="img/module-tech.webp" alt="Mano metiendo Timai Module en la ranura de atrás de Timai Tech" loading="lazy"><figcaption>En Timai Tech</figcaption></figure>
        <figure><img src="img/module-glasses.webp" alt="Dedos encastrando Timai Module en la patilla derecha de Timai Glasses" loading="lazy"><figcaption>En Timai Glasses</figcaption></figure>
      </div>
    </div>
  </section>

{visor_3d([("modelos/tech.glb", "Modelo 3D de Timai Tech", "Timai Tech"), ("modelos/glasses.glb", "Modelo 3D de Timai Glasses", "Timai Glasses")])}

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
      <div class="nodo"><b>Print · Cam · Plug · Sense</b><span>tu casa y tu taller</span></div>
      <div class="flecha">internet</div>
      <div class="nodo"><b>Tu celular</b><span>desde donde estés</span></div>
    </div>
  </section>

  <section class="seccion">
    <h2 class="titulo">Gratis, para usar ahora</h2>
    {lista_gratis()}
  </section>

  <section class="seccion">
    <div class="precio">
      <div>
        <span class="etiqueta acento">Buzón de ideas</span>
        <h2 class="titulo">¿Qué le agregarías a Timai?</h2>
        <p>«Estaría bueno que hagan…». Contanos qué producto o función te gustaría y lo leemos todo.</p>
      </div>
      <a class="boton principal" href="/ideas">Proponer una idea</a>
    </div>
  </section>

  <section class="seccion">
    <div class="precio">
      <div>
        <span class="etiqueta acento">Beta abierta</span>
        <h2 class="titulo">Timai Desktop y Timai Print ya se pueden usar</h2>
        <p>Gratis mientras dure la beta. Los demás productos están en desarrollo: dejá tu cuenta creada y te avisamos primero.</p>
      </div>
      <a class="boton principal" href="/cuenta">Crear mi cuenta</a>
    </div>
  </section>"""
    pagina("index", "Timai: agente de IA hecho en Uruguay, 100% rioplatense", "Timai es un agente de inteligencia artificial hecho en Uruguay por uruguayos. Habla rioplatense, programa, diseña, navega y te recuerda las cosas. Gratis en la beta.", cuerpo, extra_head=MODEL_VIEWER + datos_para_buscadores(ORGANIZACION, {"@type": "WebSite", "@id": f"{SITIO}/#web", "name": "Timai", "alternateName": ["Timai Tec", "TimAI Tec", "TimAI Tech"], "url": f"{SITIO}/", "inLanguage": "es-UY", "publisher": {"@id": f"{SITIO}/#timai"}}))


# ---------------------------------------------------------------- Timai Tech
def tech():
    cuerpo = portada_producto(
        "Timai Tech", "Tu compañero de escritorio.",
        "Un robot chiquito con pantalla plana y carita que vive al lado de tu computadora. Te mira, te escucha, te contesta "
        "hablando, te avisa lo importante y cambia de cara según cómo viene el día.",
        "img/tech-frente.webp", "Timai Tech de frente: robot de escritorio verde con pantalla plana", "En desarrollo",
        f'<div class="acciones"><a class="boton principal" href="/cuenta?avisar=tech">Avisame cuando salga</a><a class="boton" href="#specs">Especificaciones ↓</a></div>',
        ojos=True, pantalla="32.8,27.4,37.8,43.6")
    cuerpo += f"""
  <section class="seccion">
    <h2 class="titulo">Lo que hace</h2>
    {funciones([
        ("Te mira y te sigue", "Un sensor de presencia le dice dónde estás y los ojos te siguen. La carita cambia: contento, curioso, sorprendido o dormido cuando no hay nada que hacer."),
        ("Le hablás y te contesta", "Decile «Timai» y pedile lo que necesites: la hora, un recordatorio, una cuenta, o que te lea un aviso."),
        ("Avisos de tus cosas", "Muestra en la pantalla lo que pasa en tus otros Timai: la impresión que terminó, un mensaje de la PC o un recordatorio."),
        ("Botón de silencio físico", "Un botón arriba corta el micrófono por hardware. Cuando está apagado, la luz lo muestra y no hay forma de escuchar."),
        ("Pantalla plana de verdad", "Un panel plano de 3,5 pulgadas detrás de vidrio, con marco. Se ve bien de frente y de costado, y se cambia fácil si se rompe."),
        ("Cerebro intercambiable", "Timai Tech es la carcasa: el cerebro es Timai Module, que entra por la ranura de atrás. El mismo Module te sirve para Timai Glasses."),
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

{visor_3d([("modelos/tech.glb", "Modelo 3D de Timai Tech", "Timai Tech")])}

  <section class="seccion">
    <h2 class="titulo">Sus caras</h2>
    <div class="caras">
      <div><span class="cara c-normal"><i></i><i></i></span><b>Atento</b><p>Te está escuchando o esperando.</p></div>
      <div><span class="cara c-feliz"><i></i><i></i></span><b>Contento</b><p>Algo salió bien: terminó la impresión o cumpliste una tarea.</p></div>
      <div><span class="cara c-sorpresa"><i></i><i></i></span><b>Sorprendido</b><p>Te escuchó decir «Timai».</p></div>
      <div><span class="cara c-guino"><i></i><i></i></span><b>Pícaro</b><p>Te hace un guiño cada tanto, porque sí.</p></div>
      <div><span class="cara c-dormido" aria-label="zzz"><i></i><i></i></span><b>Dormido</b><p>No hay nadie cerca: baja el brillo y descansa.</p></div>
    </div>
  </section>

  <section id="specs" class="seccion dos-col">
    <div>
      <h2 class="titulo">Especificaciones</h2>
      {ficha([
        ("Tamaño", "11 × 11 × 10 cm"), ("Peso", "≈ 320 g (con Module)"),
        ("Pantalla", "3,5″ IPS plana, 480 × 320, vidrio frontal y marco"), ("Cerebro", "Timai Module (se vende aparte o en combo)"),
        ("Micrófonos", "En el Module, con corte físico en la carcasa"), ("Parlante", "3 W, rango completo, en la carcasa"),
        ("Sensores", "Presencia y luz ambiente"), ("Conexión", "Wi-Fi 2,4 GHz y Bluetooth 5 (por el Module)"),
        ("Alimentación", "USB-C, 5 V / 2 A"), ("Batería", "No: va siempre enchufado"),
        ("Carcasa", "Plástico mate, verde Timai o carbón"), ("Idioma", "Español rioplatense"),
      ])}
      {AVISO_SPECS}
    </div>
    <div>
      <h2 class="titulo">En la caja</h2>
      <ul class="lista-check">
        <li>Timai Tech (carcasa con pantalla y parlante)</li><li>Timai Module, en el combo</li>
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

{banda_module("Si ya tenés Timai Glasses, comprá solo la carcasa de Timai Tech y usá el mismo Module. Te sale más barato.")}

{bloque_privacidad("tech", [
    "El micrófono tiene corte físico: con el botón apagado no puede escuchar.",
    "Solo empieza a mandar tu voz después de oír «Timai». Antes de eso, todo queda en el aparato.",
    "No tiene cámara. El sensor de presencia no saca fotos ni identifica a nadie.",
    "No guardamos grabaciones de tu voz.",
])}

  <section class="seccion">
    <h2 class="titulo">Preguntas</h2>
    {preguntas([
        ("¿Cuándo sale?", "Está en desarrollo: estamos armando la primera versión. Creá tu cuenta y te avisamos antes que a nadie."),
        ("¿Cuánto va a costar?", "Todavía no tiene precio definido. Va a haber dos opciones: el combo con Module, o solo la carcasa para quien ya tenga un Module."),
        ("¿Funciona sin la PC?", "Sí, para hablarle, recordatorios y su carita. Los avisos de tus otros Timai necesitan Timai Desktop."),
        ("¿Escucha todo el tiempo?", "Espera a oír «Timai» y recién ahí empieza a mandar lo que decís. Con el botón de silencio el micrófono queda cortado por hardware."),
        ("¿Por qué la pantalla es plana?", "Porque es más resistente, más barata de reponer y se ve igual de bien. Preferimos algo que dure."),
    ])}
  </section>"""
    pagina("tech", "Timai Tech — Tu compañero de escritorio", "Timai Tech: robot de escritorio con pantalla plana y carita que te mira, te escucha y te avisa.", cuerpo, "tech", "img/tech.webp", ojos=True, extra_head=MODEL_VIEWER)


# ---------------------------------------------------------------- Timai Glasses
def glasses():
    cuerpo = portada_producto(
        "Timai Glasses", "Timai, a la altura de tus ojos.",
        "Un armazón liviano con parlantes al oído y una cámara chiquita al frente. El cerebro es Timai Module, que se encastra "
        "en la patilla derecha. Le preguntás algo a Timai y te contesta sin sacar el celular.",
        "img/glasses.webp", "Timai Glasses: lentes inteligentes negros con detalle verde y su estuche de carga", "En desarrollo",
        f'<div class="acciones"><a class="boton principal" href="/cuenta?avisar=glasses">Avisame cuando salga</a><a class="boton" href="#specs">Especificaciones ↓</a></div>')
    cuerpo += f"""
  <section class="seccion">
    <h2 class="titulo">Lo que hace</h2>
    {funciones([
        ("Preguntale lo que sea", "«Timai, ¿qué tengo hoy?», «¿cuánto es en dólares?». Te contesta al oído, sin que nadie más escuche."),
        ("Mirá y preguntá", "Tocás la patilla y Timai mira por un momento lo que tenés adelante: te lee un cartel, te explica una pieza o te dice qué es."),
        ("Avisos discretos", "Te susurra lo importante: que terminó la impresión, un recordatorio o un mensaje de tu PC."),
        ("Música y llamadas", "Funcionan como auriculares abiertos para el celular, sin taparte los oídos."),
        ("Con receta", "El frente admite lentes graduados, de sol o transparentes."),
        ("Cerebro intercambiable", "Los lentes son la carcasa: Timai Module se encastra a ras en la patilla derecha. Es el mismo que usa Timai Tech."),
        ("Estuche que carga", "El estuche carga los lentes y el Module a la vez, y guarda energía para varios días."),
        ("Traducción al oído", "Pedile que te traduzca lo que te dicen y te lo dice en español (función prevista)."),
        ("Livianos", "Pensados para usar todo el día: el peso va repartido entre las dos patillas."),
    ])}
  </section>

{galeria([
    ("img/module-glasses.webp", "Dedos encastrando Timai Module en la patilla derecha de Timai Glasses", "El Module va en la patilla derecha, a ras."),
    ("img/hero.webp", "Timai Glasses junto a Timai Tech en un escritorio", "Junto a Timai Tech: mismo Module, otra carcasa."),
])}

{visor_3d([("modelos/glasses.glb", "Modelo 3D de Timai Glasses", "Timai Glasses")])}

  <section id="specs" class="seccion dos-col">
    <div>
      <h2 class="titulo">Especificaciones</h2>
      {ficha([
        ("Peso", "≈ 48 g con Module"), ("Cámara", "8 MP en el frente, con luz testigo"),
        ("Cerebro", "Timai Module, a ras en la patilla derecha"), ("Micrófonos", "En el Module, con reducción de ruido"),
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

{banda_module("Si ya tenés Timai Tech, comprá solo el armazón de los lentes y pasale el Module cuando salgas. Te sale más barato.")}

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
    pagina("glasses", "Timai Glasses — Timai a la altura de tus ojos", "Timai Glasses: lentes inteligentes con Timai, cámara con luz testigo, audio al oído y Timai Module.", cuerpo, "glasses", "img/glasses.webp", extra_head=MODEL_VIEWER)


# ---------------------------------------------------------------- Timai Module
def module():
    cuerpo = portada_producto(
        "Timai Module", "Un cerebro. Dos carcasas.",
        "Timai Module tiene todo lo que piensa: procesador, micrófonos, memoria, conexión y batería, en una pieza del tamaño "
        "de un pendrive. Timai Tech y Timai Glasses son las carcasas: lo sacás de una, lo ponés en la otra y Timai sigue con vos.",
        "img/module.webp", "Timai Module: pieza verde chiquita con contactos dorados, delante de Timai Tech y Timai Glasses", "En desarrollo",
        f'<div class="acciones"><a class="boton principal" href="/cuenta?avisar=module">Avisame cuando salga</a><a class="boton" href="#como-cambia">Cómo se cambia ↓</a></div>')
    cuerpo += f"""
  <section class="seccion">
    <h2 class="titulo">Por qué un módulo</h2>
    {funciones([
        ("Pagás el cerebro una vez", "Lo caro (procesador, micrófonos, memoria, Wi-Fi y batería) está en el Module. Las carcasas solo traen lo suyo: Tech la pantalla y el parlante; Glasses el armazón, los parlantes al oído y la cámara."),
        ("Una carcasa a la vez", "La carcasa que tenga el Module puesto es la que está activa. La otra queda apagada, esperando."),
        ("Siempre el mismo Timai", "Tu cuenta, tus preferencias y lo que le enseñaste viajan con el Module."),
        ("Se cambia sin herramientas", "Entra a presión, lo alinean dos imanes y cinco contactos dorados lo conectan. Ni tornillos ni cables."),
        ("Se actualiza solo", "Cuando sale una versión nueva del software, el Module la baja por Wi-Fi."),
        ("Pensado para durar", "Si mañana sale una carcasa nueva de Timai, tu Module le va a servir."),
    ])}
  </section>

  <section id="como-cambia" class="seccion dos-col">
    <div>
      <h2 class="titulo">Cómo se cambia</h2>
      <ol class="pasos">
        <li><span><b>Sacalo.</b> En Timai Tech tirás desde la ranura de atrás; en Glasses lo empujás hacia afuera desde la patilla.</span></li>
        <li><span><b>Ponelo en la otra carcasa.</b> Entra de un solo lado, los imanes lo acomodan y hace clic cuando conecta.</span></li>
        <li><span><b>Listo.</b> La luz del Module parpadea en verde y Timai te saluda en la carcasa nueva. Tarda menos de 5 segundos.</span></li>
      </ol>
    </div>
    <div class="galeria dos">
      <figure><img src="img/module-tech.webp" alt="Mano metiendo Timai Module en la ranura de atrás de Timai Tech" loading="lazy"><figcaption>En Timai Tech: ranura de atrás.</figcaption></figure>
      <figure><img src="img/module-glasses.webp" alt="Dedos encastrando Timai Module a ras en la patilla derecha de Timai Glasses" loading="lazy"><figcaption>En Timai Glasses: a ras en la patilla derecha.</figcaption></figure>
    </div>
  </section>

  <section class="seccion">
    <h2 class="titulo">Qué conviene comprar</h2>
    <div class="opciones">
      <div class="opcion"><b>Solo Timai Tech</b><p>Carcasa Tech + Module.</p></div>
      <div class="opcion"><b>Solo Timai Glasses</b><p>Armazón Glasses + Module.</p></div>
      <div class="opcion acento"><b>Las dos, una a la vez</b><p>Un Module + las dos carcasas. <span>La opción más barata.</span></p></div>
      <div class="opcion"><b>Las dos a la vez</b><p>Dos Modules, uno en cada carcasa.</p></div>
    </div>
  </section>

  <section class="seccion dos-col">
    <div>
      <h2 class="titulo">Especificaciones</h2>
      {ficha([
        ("Tamaño", "52 × 14 × 8 mm"), ("Peso", "≈ 9 g"),
        ("Procesador", "ESP32-S3 doble núcleo 240 MHz, con aceleración para IA"), ("Memoria", "8 MB PSRAM + 16 MB flash"),
        ("Micrófonos", "2, con reducción de ruido"), ("Conexión", "Wi-Fi 2,4 GHz y Bluetooth 5"),
        ("Batería", "Integrada; en Tech se carga sola por la carcasa"), ("Conector", "5 contactos dorados + 2 imanes"),
        ("Luz", "LED de estado verde"), ("Material", "Aluminio anodizado verde Timai"),
        ("Compatible", "Timai Tech y Timai Glasses"),
      ])}
      {AVISO_SPECS}
    </div>
    <div>
      <h2 class="titulo">Lo que tiene cada parte</h2>
      <ul class="lista-check">
        <li><b>Timai Module (el cerebro):</b> procesador, memoria, micrófonos, Wi-Fi, Bluetooth y batería.</li>
        <li><b>Carcasa Timai Tech:</b> pantalla plana, parlante, sensor de presencia, botón de silencio y USB-C.</li>
        <li><b>Armazón Timai Glasses:</b> lentes, parlantes al oído, cámara chiquita y controles táctiles.</li>
      </ul>
      <p class="bajada">Sin el Module, las carcasas no hacen nada: no escuchan, no se conectan y no guardan datos.</p>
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
        ("¿Puedo usar Tech y Glasses al mismo tiempo con un Module?", "No. Funciona la carcasa que tenga el Module puesto. Para usarlas a la vez necesitás dos."),
        ("¿Se rompe de tanto sacarlo y ponerlo?", "Está pensado para miles de cambios. Los contactos son resortes dorados, como los de los relojes inteligentes."),
        ("¿Si lo pierdo, pierdo todo?", "No. Tu cuenta está a salvo: ponés un Module nuevo, entrás y recuperás tus preferencias."),
        ("¿Cuándo sale?", "Junto con Timai Tech y Timai Glasses. Creá tu cuenta y te avisamos."),
    ])}
  </section>"""
    pagina("module", "Timai Module — Un cerebro, dos carcasas", "Timai Module: el cerebro intercambiable de Timai. Tech y Glasses son las carcasas.", cuerpo, "module", "img/module.webp")


# ---------------------------------------------------------------- Timai Cam
def cam():
    cuerpo = portada_producto(
        "Timai Cam", "Ojos extra para Timai.",
        "Una cámara Wi-Fi chiquita que ponés donde la necesites: en una biblioteca, en la entrada, junto a las plantas o en el taller. "
        "Se para sola, se pega con imán o se atornilla, y la ves desde la PC o el celular.",
        "img/cam-estante.webp", "Timai Cam: cámara verde chiquita en una biblioteca, mirando el living", "En desarrollo",
        f'<div class="acciones"><a class="boton principal" href="/cuenta?avisar=cam">Avisame cuando salga</a><a class="boton" href="#lugares">Dónde ponerla ↓</a></div>')
    cuerpo += f"""
  <section id="lugares" class="seccion">
    <h2 class="titulo">Dónde ponerla</h2>
    <div class="galeria cuatro">
      <figure><img src="img/cam-estante.webp" alt="Timai Cam en una biblioteca del living" loading="lazy"><figcaption><b>En el living.</b> Mirá cómo está la casa o la mascota.</figcaption></figure>
      <figure><img src="img/cam-puerta.webp" alt="Timai Cam pegada con imán al marco metálico de una puerta" loading="lazy"><figcaption><b>En la entrada.</b> Timai te avisa cuando alguien llega.</figcaption></figure>
      <figure><img src="img/cam-ventana.webp" alt="Timai Cam en una ventana junto a plantas y almácigos" loading="lazy"><figcaption><b>Con las plantas.</b> Seguí cómo crecen y si les falta agua.</figcaption></figure>
      <figure><img src="img/cam-garage.webp" alt="Timai Cam en una estantería del garaje mirando el banco de trabajo" loading="lazy"><figcaption><b>En el taller.</b> Mirá todo el banco y la impresora de lejos.</figcaption></figure>
    </div>
  </section>

  <section class="seccion">
    <h2 class="titulo">Lo que hace</h2>
    {funciones([
        ("Va en cualquier lado", "Base propia, imán o rosca de 1/4″. El brazo corto gira para apuntar justo donde querés."),
        ("Le preguntás a Timai", "«Timai, ¿quién está en la entrada?», «¿cómo están las plantas?». Mira y te contesta (función prevista)."),
        ("Avisos útiles", "Movimiento en la entrada, la puerta abierta o la impresión que se despegó: vos elegís de qué te avisa."),
        ("En vivo desde donde estés", "La ves en Timai Desktop y en la app del celular."),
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
        ("Montaje", "Base, imán y rosca de 1/4″"), ("Luz", "LED de estado (prendido = transmitiendo)"),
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
    pagina("cam", "Timai Cam — Ojos extra para Timai", "Timai Cam: cámara Wi-Fi chiquita que se suma a Timai, para la casa, la entrada, las plantas o el taller.", cuerpo, "cam", "img/cam-estante.webp")


# ---------------------------------------------------------------- Ecosistema: Plug, Sense, Button
ECOSISTEMA = [
    ("plug", "Timai Plug", "El enchufe que cuida tu impresora.", "img/plug.webp",
     "Timai Plug: enchufe inteligente verde con el cable de una impresora 3D enchufado",
     "Un enchufe inteligente para la impresora (o cualquier aparato). Timai lo apaga cuando la impresión terminó y se enfrió, "
     "y lo corta al instante si Timai Sense detecta humo o la impresora reporta una falla.",
     [("Corte de emergencia", "Si hay humo o una temperatura rara, corta la corriente sin esperar a que contestes."),
      ("Apagado al terminar", "Espera que la cama se enfríe y apaga la impresora. Nada queda prendido de noche."),
      ("Mide el consumo", "Sabés cuánta energía gastó cada impresión y cuánto te costó."),
      ("Por voz", "«Timai, apagá la impresora». También desde el celular.")],
     [("Carga máxima", "10 A / 2200 W"), ("Medición", "Consumo en tiempo real"), ("Conexión", "Wi-Fi 2,4 GHz"),
      ("Formato", "Enchufe tipo Uruguay/Argentina (I) y Schuko (F)"), ("Botón", "Encendido manual en el frente")]),
    ("sense", "Timai Sense", "Huele el humo antes que vos.", "img/sense.webp",
     "Timai Sense: sensor redondo verde pegado dentro del gabinete acrílico de una impresora 3D",
     "Un sensor chiquito que se pega dentro del gabinete o arriba de la impresora. Mide humo, temperatura, humedad y gases "
     "de la impresión, y le avisa a Timai al instante.",
     [("Humo y fuego", "Si detecta humo, suena, te avisa al celular y le pide a Timai Plug que corte la corriente."),
      ("Aire del taller", "Mide los gases que largan algunos filamentos (ABS, ASA) y te avisa cuándo ventilar."),
      ("Temperatura y humedad", "Sabés si el gabinete está muy caliente o si el ambiente está húmedo."),
      ("Sin cables", "Funciona a pila un año, o con USB-C si lo preferís.")],
     [("Sensores", "Humo, temperatura, humedad y compuestos orgánicos volátiles"), ("Alarma", "Sirena de 85 dB"),
      ("Alimentación", "Pila (≈ 1 año) o USB-C"), ("Conexión", "Wi-Fi 2,4 GHz"), ("Montaje", "Adhesivo o imán")]),
    ("button", "Timai Button", "Un botón para Timai.", "img/button.webp",
     "Timai Button: botón redondo verde junto a un teclado sobre un escritorio de madera",
     "Un botón grande, inalámbrico, que ponés en el escritorio o en la pared. Un toque, doble toque o mantener: "
     "cada uno hace lo que vos le digas a Timai.",
     [("«Sí, sacala»", "Contestá a Timai Print sin tocar la compu."),
      ("Pausa de emergencia", "Mantenelo apretado y la impresión se pausa al instante."),
      ("Tus rutinas", "Un toque puede prender la luz, empezar la rutina de la mañana o silenciar a Timai."),
      ("Va donde quieras", "Pila de un año, imán atrás y adhesivo.")],
     [("Gestos", "Toque, doble toque y mantener"), ("Luz", "Anillo LED verde"), ("Alimentación", "Pila CR2032 (≈ 1 año)"),
      ("Conexión", "Bluetooth 5 con Timai Desktop o el Module"), ("Tamaño", "6 cm de diámetro")]),
]


def ecosistema():
    tarjetas = "".join(
        f'<a class="prod" href="#{k}"><div class="prod-img"><img src="{img}" alt="{alt}" loading="lazy"><span class="etiqueta">En desarrollo</span></div>'
        f'<div class="prod-pie"><h2>{nom}</h2><p>{lema}</p><span class="ver">Ver más ↓</span></div></a>'
        for k, nom, lema, img, alt, *_ in ECOSISTEMA)
    cuerpo = f"""  <section class="seccion">
    <span class="etiqueta acento">Ecosistema Timai</span>
    <h1 class="titulo-grande">Todo lo que rodea a Timai.</h1>
    <p class="bajada">Productos chicos que suman seguridad y comodidad, sobre todo si imprimís en 3D en casa: la impresora
    queda prendida horas y a veces no estás para contestar. Todos usan la misma cuenta y le
    hablan a Timai Desktop.</p>
    <div class="productos">{tarjetas}</div>
  </section>

  <section class="seccion">
    <h2 class="titulo">Por qué estos productos</h2>
    {funciones([
        ("Imprimir sin estar mirando", "Una impresora 3D trabaja horas con piezas a más de 200 °C. Sense y Plug hacen que sea seguro dejarla sola."),
        ("Responder sin la compu", "Button te deja contestar a Timai o pausar con un toque, aunque tengas las manos ocupadas."),
        ("Todo junto, sin apps extra", "Se suman a tu cuenta de Timai y se manejan desde la PC, el celular o hablándole."),
    ])}
  </section>
"""
    for k, nom, lema, img, alt, texto, funcs, specs in ECOSISTEMA:
        lis = "".join(f"<li><b>{t}.</b> {d}</li>" for t, d in funcs)
        cuerpo += f"""
  <section id="{k}" class="seccion dos-col eco">
    <figure class="prod-foto"><img src="{img}" alt="{alt}" loading="lazy" width="507" height="507"></figure>
    <div>
      <span class="etiqueta acento">En desarrollo</span>
      <h2 class="titulo">{nom}</h2>
      <p class="lema">{lema}</p>
      <p class="bajada">{texto}</p>
      <ul class="lista-check">{lis}</ul>
      {ficha(specs)}
    </div>
  </section>"""
    cuerpo += f"""
  <section class="seccion">{AVISO_SPECS}
    <div class="precio">
      <div><h2 class="titulo">¿Querés probarlos primero?</h2>
        <p>Creá tu cuenta de Timai: los que ya la tengan van a recibir los prototipos antes.</p></div>
      <a class="boton principal" href="/cuenta">Crear mi cuenta</a>
    </div>
  </section>

{bloque_privacidad("ecosistema", [
    "Plug, Sense y Button no tienen cámara ni micrófono.",
    "Sus datos (consumo, humo, temperatura, toques) van por tu red a Timai Desktop y quedan en tu PC.",
    "Solo sale a internet el aviso que se manda a tu celular.",
])}"""
    pagina("ecosistema", "Ecosistema Timai — Plug, Sense y Button", "Timai Plug, Sense y Button: seguridad y comodidad para tu casa y tu impresora 3D.", cuerpo, "ecosistema", "img/plug.webp")


# ---------------------------------------------------------------- Timai Desktop
def desktop():
    cuerpo = portada_producto(
        "Timai Desktop", "Chat, código, diseño y tareas. Todo en Timai.",
        "El agente de IA hecho en Uruguay, en tu PC. Pedí una página o un juego y miralo funcionar al lado mientras se escribe. Elegí entre nueve afiches con tus textos. "
        "Programá viendo cada cambio, y dejá tareas que se hacen solas aunque la PC esté apagada.",
        "img/desktop.webp", "Timai Desktop: la paleta flotante de Timai en la esquina de un monitor con Windows 11", "Beta",
        f'<div class="acciones"><a class="boton principal solo-pc" href="{TIENDA}" target="_blank" rel="noopener">Instalar desde Microsoft Store</a><a class="boton principal solo-cel" href="{APP}">Usalo en tu celular</a><a class="boton" href="/caja">Tu caja en el celular</a></div>')
    cuerpo += galeria([
        ("img/app-pagina.webp", "Un sistema solar que se mueve, abierto al lado de la charla", "Pedís una página y la ves andando"),
        ("img/app-piezas.webp", "Una caja con tapa en 3D, con sus medidas al costado para cambiarlas", "Piezas 3D: la girás, la medís y la imprimís"),
        ("img/app-repaso.webp", "Una tarjeta para estudiar biología, con la respuesta a la vista y tres botones: no la sabía, más o menos, la sabía", "Repaso: te arma las tarjetas y te toma la lección"),
        ("img/app-diseno.webp", "Nueve opciones de afiche para una feria de ciencias", "Diseño: elegís entre varias opciones"),
        ("img/app-editor.webp", "El editor de diseño con un afiche, sus colores y sus capas", "Y cambiás todo a mano"),
        ("img/app-codigo.webp", "La página de un café probándose dentro de Código", "Código: lo probás al lado"),
    ], "Miralo por dentro", " pantallas")
    cuerpo += galeria([
        ("img/app-empresa.webp", "El inicio del modo Empresa: ventas del día y del mes, lo que te deben, un gráfico y los pedidos para entregar", "Tus números de un vistazo"),
        ("img/app-agenda.webp", "La semana del negocio con turnos, entregas, pagos y vencimientos", "La semana entera, de un vistazo"),
        ("img/app-recibo.webp", "Un recibo de Timai con el nombre del negocio, el monto y lo que queda pendiente", "El recibo de un pago, listo para mandar."),
        ("img/app-receta.webp", "Qué lleva una torta: harina, huevos y chocolate, con lo que cuesta cada cosa y cuánto deja", "Lo que lleva cada producto y cuánto te deja."),
        ("img/app-etiquetas.webp", "Una hoja de etiquetas de precio lista para imprimir y cortar", "Etiquetas de precio para imprimir y cortar"),
        ("img/app-qr.webp", "Un cartel con código QR para que te encuentren, listo para imprimir", "Un cartel con QR para el mostrador"),
        ("img/app-fijos.webp", "La caja del mes con los gastos fijos, cuáles ya se pagaron y cuáles faltan", "Los gastos fijos: qué pagaste y qué falta"),
        ("img/app-caja.webp", "Contar la caja por billetes: hay $4.130 y Timai avisa que faltan $150", "Contar la caja y ver si da"),
        ("img/app-sorteo.webp", "Un sorteo con siete participantes, quién ganó y botones para hacer la imagen y copiar el texto", "Un sorteo, del anuncio a quién ganó"),
        ("img/app-semana.webp", "Tres publicaciones propuestas para la semana, cada una con qué mostrar, el texto y el día", "Qué publicar esta semana"),
        ("img/app-turnos.webp", "Anotaciones de una peluquería, con los turnos de mañana ordenados por hora", "Los turnos, ordenados por día y hora"),
        ("img/app-mes.webp", "La Caja con la meta del mes, cuánto falta, el mejor día, lo que más deja y los clientes que hace rato no compran", "Cómo venís: tu meta y lo que dicen tus números"),
        ("img/app-crear.webp", "La parte Crear del modo Empresa: posts, promos, eslogan, lista de precios, presupuesto y más", "Crear: ideas y textos para tu negocio"),
        ("img/app-mipagina.webp", "Tres estilos de página para un negocio inventado, con botones para elegir cantidades y pedir por WhatsApp", "Tu página: el cliente arma el pedido y te llega por WhatsApp"),
    ], "Modo Empresa: para llevar tu negocio", " pantallas").replace("</h2>", "</h2>\n    <p class=\"nota-empresa\">Un menú más simple, pensado para el que vende. Escribís como hablás y Timai lo anota y hace las cuentas.</p>", 1)
    cuerpo += f"""
  <section class="seccion">
    {funciones([
        ("Anotás hablando", "«Vendí 3 tortas», «gasté 900 en harina», «Ana me debe 890». Si el producto tiene precio, la cuenta la saca Timai. Y si hiciste un descuento, también."),
        ("Lo tuyo, aparte", "«Saqué 1000 para mí» sale de la caja sin mezclarse con los gastos del negocio. Así ves cuánto ganás de verdad. Las devoluciones también se restan solas."),
        ("Pedidos con aviso", "«Pedido de Ana: 2 tortas para el sábado» queda agendado. A las 9, o a la hora que elijas, Timai te dice qué entregar hoy y qué quedó atrasado. Tiene que estar abierto."),
        ("Quién te debe", "Cada cliente con lo suyo. Te deja escrito el mensaje para recordárselo, y lo mandás vos."),
        ("Cómo venís", "Ponés una meta y Timai te dice cuánto te falta y cuánto es por día. También cuál es tu mejor día, qué producto te deja más y si vas mejor que el mes pasado. Lo calcula en tu PC, sin IA."),
        ("Sorteos y rifas", "Timai te arma la imagen y el texto para anunciarlo. Pegás la lista de participantes, saca los repetidos y elige al azar, con suplentes por si alguien no contesta. Después te hace la imagen de quién ganó, con el apellido en inicial. La lista no sale de tu PC."),
        ("Qué publicar esta semana", "Tres ideas armadas con tus productos: qué mostrar, el texto y qué día. Cambian todas las semanas. Las que no te gustan las cambiás, y las que sí quedan anotadas con aviso. Las publicás vos."),
        ("Cuánto te cuesta de verdad", "Cargá qué lleva cada producto y Timai saca el costo, contando tu tiempo. ¿Subió la harina? Escribí «la harina ahora sale 90» y recalcula todo lo que la lleva. Si anotás una compra y te salió más cara, te avisa y lo actualiza con un botón. Y si preguntás «¿qué necesito para 10 tortas?», te da la lista."),
        ("El mensaje, ya escrito", "Decile «recordale a Ana» o «avisale a Bruno que ya está el pedido». Timai escribe el WhatsApp con lo que debe o su turno, y lo mandás vos."),
        ("Lo que se repite, solo", "«Juan tiene turno todos los martes a las 18» o «comprar harina todos los lunes». Lo decís una vez y Timai lo sigue anotando hasta que le digas que no va más."),
        ("Deshacer de verdad", "¿Subiste todos los precios y no era? Escribís «deshacer» y vuelven como estaban. Sirve también si corregiste mal una cuenta o cancelaste un turno. Y antes de borrar algo, te pregunta."),
        ("Contá la mercadería de una", "Escribís «stock: pan 10, coca 24, torta 2» y queda cargado. Cada venta lo descuenta sola, y si pedís «avisame cuando queden 5 panes», te avisa al vender."),
        ("Preguntale como le preguntarías a alguien", "«¿Cuánto vendí en los últimos 7 días?», «¿quién compró tortas?», «¿ya pagué el alquiler?», «¿qué anoté hoy?». Contesta con tus cuentas, sin gastar mensajes de la IA."),
        ("Seguí preguntando", "«¿Cuántas ventas hice hoy?», «¿y ayer?», «¿y esta semana?». No hace falta repetir la pregunta entera. También te dice si tenés libre una hora: «¿tengo libre mañana a las 17?»."),
        ("Hablale como te salga", "«Eh, Timai, anotame que vendí tres panes, por favor». «Turno para Marta mañana a las cinco y media de la tarde». Dictalo sin pensar cómo decirlo y queda bien anotado, con su hora y su precio."),
        ("Los que te pagan por mes", "Clases, gimnasio o abonos: decí «Sofía paga 2000 por mes el 5» y Timai te avisa ese día. Cuando te paga, «Sofía me pagó el mes». Y si preguntás «¿quién no me pagó este mes?», te da la lista con lo que falta. Los nombres quedan en tu computadora."),
        ("Para peluquería, taller o almacén", "«Hice 3 cortes», «le corté el pelo a Juan», «anotale 2 panes a Marta», «Juan pasó el turno para el sábado». Pone el precio de tu lista y queda anotado."),
        ("Un taller, con una frase", "«Ford Fiesta de Gustavo: cambio de aceite 2500». Cuando decís «el auto de Gustavo está listo», te deja escrito el aviso para mandarle, y con «Gustavo retiró el auto y pagó 2500» queda entregado y cobrado."),
        ("Presupuestos y pedidos con seña", "Si «Pablo aceptó el presupuesto», pasa solo a pedido con esos precios. Y «Marta encargó una torta para el domingo a 1500, dejó 500» guarda el pedido, la seña y lo que falta cobrar."),
        ("Cuando pasa algo de verdad", "Olor a gas, se cortó la luz solo en tu casa, te robaron el celular, no te llegó una compra o te piden la cédula por un premio: te dice qué hacer primero y a dónde llamar en Uruguay."),
        ("Cuentas entre amigos y cosas de la casa", "«3840 entre 6, uno no tomó alcohol y el alcohol salió 900»: cuánto pone cada uno, con la cuenta a la vista. También cuánto dura el pollo en la heladera, la lista de compras para los que sean o un plan para el parcial."),
        ("Gimnasio, taller y encargos", "«Cuota de Nico 1800», «Nico pagó 3 meses por adelantado», «¿a quién se le venció la cuota?». En el taller, «cambio de aceite al Corsa de Silvia 2800», y después preguntás qué le hiciste."),
        ("Quiosco, panadería y veterinaria", "«Me dio 500 y son 340» y te dice el vuelto. «Horneé 30 panes», «vinieron los de la cerveza, les pagué 4500», «control de Luna en 15 días». Y si escribís solo «fiado» o «caja», te lo muestra."),
        ("Peluquería y feria, sin vueltas", "«Le hice corte y tintura a Lucía», «vendí un cuarto de tomate», «en la feria vendí 4500». Y los precios, de corrido: «lechuga 50, tomate 80 el kilo, huevos 180 la docena»."),
        ("Se perdió tu mascota", "Escribís «cartel se perdió mi perro Toby, marrón, en Las Acacias» y sale listo para imprimir o mandar, sin cuenta. Lo que falte, como el teléfono, queda marcado para que lo pongas vos: Timai no lo inventa."),
        ("Carteles con precio y teléfono", "Escribís «cartel para vender empanadas, 3 por 200, pedidos al 099…» y elegís entre varios ya armados, con el precio bien grande."),
        ("Ropa, ofertas y clases", "«Vendí una remera talle M negra», «liquidación 20% en todo», «pasá la clase de Martín para el viernes». Cuando termina la liquidación, los precios vuelven."),
        ("Como se habla en el mostrador", "«Se llevó yerba don Carlos, me paga el viernes». «Me trajeron 24 refrescos a 70». «Mañana a las 10 voy a lo de Marta a arreglar la canilla» y, cuando terminás, «haceme un recibo para Marta»."),
        ("Entregas y cobros, como los contás", "«Carla ya retiró las tortas y me pagó», «ayer vendí 2 tortas y hoy 3», «Ana y Bruno me pagaron», «Ana me paga a fin de mes». Queda todo anotado con una frase. Y si lo que se llevaron no coincide con el pedido, te pregunta antes de tacharlo."),
        ("Tu año, en una respuesta", "Preguntá «¿cómo me fue este año?» y Timai te dice cuánto vendiste, cuánto te quedó, tu mejor mes, lo que más salió y quién más te compró. Y con un botón te arma la imagen para dar las gracias, sin mostrar plata ni nombres."),
        ("Se viene Reyes, y te avisa", "Una semana antes de Reyes, el Día de la Madre o Navidad, Timai te avisa y te cuenta cuánto vendiste esa semana la vez pasada. También le podés preguntar: «¿cuándo es el Día de la Madre?», «¿cuánto vendí para Navidad?»."),
        ("Lo que se dice a medias", "«Vendí media torta», «Ana se llevó una torta y pagó la anterior», «me pagó con un billete de 1000». Timai saca la mitad del precio, anota las dos cosas y te dice el vuelto. Si no está claro, pregunta antes de anotar."),
        ("Si algo vuelve, la cuenta también", "«Ana me devolvió la torta», «me devolvieron 500 de la harina». Timai repone lo que volvió, corrige la compra y te dice cómo quedó. También entiende «hice 10 tortas y vendí 3»: suma las que hiciste y descuenta las que se fueron."),
        ("Dos cosas en una frase", "«Vendí 3 tortas, 2 a 800 y una a 900», «le vendí 3 tortas a Ana, pagó 2», «gasté 1000 en harina pero me devolvieron 200». Timai separa cada cosa y hace la cuenta."),
        ("Las ventas enredadas también", "«Vendí una torta y un budín por 1000», «le vendí una torta a Ana y le hice 10% de descuento», «Ana me cambió la torta por 3 budines». Timai reparte el precio, descuenta lo que se fue y te dice la diferencia."),
        ("Saludá en las fechas", "«Haceme una imagen de feliz año nuevo» y sale lista, con el nombre de tu negocio y un dibujo de la fecha. Reyes, Navidad, el Día de la Madre, un cumpleaños: cambiás el texto, los colores o la hacés video."),
        ("Los pedidos cambian. Contáselo", "«Sumale un budín al pedido de Ana», «pasalo al domingo», «entregué el pedido de Bruno y me pagó». Timai corrige el pedido, saca el total de nuevo y anota la venta. Y si preguntás qué comprar para los pedidos, junta los ingredientes de todos."),
        ("Dejá la oferta programada", "Escribís «torta a 700 este finde» y listo: el sábado baja el precio, el domingo a la noche termina y vuelve solo. Y si querés anunciarla antes, te arma la imagen con los días y el precio."),
        ("Escribí como hablás", "«Luz 1500», «cargué nafta 1000», «corté el pelo a Ana, 400», «Bruno me pagó la deuda». Timai entiende las frases cortas de todos los días y las anota donde van. Si le falta un dato, te lo pregunta."),
        ("Ofertas que se terminan solas", "Escribís «la torta a 700 hasta el viernes» y el precio cambia ya. Cuando pasa el viernes, vuelve al de siempre sin que te acuerdes. Y si pedís la imagen para tus redes, sale con el precio de antes y hasta cuándo es."),
        ("Te dice qué te conviene", "Preguntale «¿qué me conviene promocionar?», «¿a qué hora vendo más?» o «quiero ganar 40% con la torta», y te contesta con los números de tu negocio. También subís todos los precios juntos, los redondeás y anotás lo que pasás al banco."),
        ("Se acuerda de tus clientes", "Escribís «Ana es alérgica al maní» o «Bruno prefiere sin azúcar» y queda en su ficha. Cuando anotás un pedido, te lo recuerda. Y si preguntás «¿qué sé de Ana?», te dice eso, cuánto te debe y qué te compró la última vez."),
        ("Lo que comprás en cuotas", "Escribís «compré un horno en 12 cuotas de 1500» y Timai lo sigue mes a mes: cuántas van, cuánto te falta y qué día vence la próxima. Cuando pagás la última, sale solo de la lista."),
        ("Carteles para tu local", "Escribís «haceme un cartel de cerrado por vacaciones» y sale listo para imprimir en A4. También horarios, ofertas, formas de pago, «Ya vuelvo», «Se busca ayudante» y el del wifi, con un código QR para que el celular se conecte solo."),
        ("Tu lista de compras", "«Tengo que comprar harina y huevos» la arma. «Agregá azúcar a la lista» la sigue. Cuando anotás «gasté 300 en harina», la harina se tacha sola. Y con «¿qué tengo que comprar?» ves la lista y lo que te está quedando poco."),
        ("Para el que compra y revende", "«Compré 20 remeras a 300»: anota el gasto, las suma a lo que te queda y te avisa si te salieron más caras. También entiende el envío, la comisión de Mercado Libre y las propinas. Y con «¿cuánto stock tengo?» ves todo lo que hay y cuánta plata es."),
        ("Carruseles para Instagram", "Escribís «haceme un carrusel de mis productos» y sale la portada, una imagen por producto con su precio y el cierre para que te escriban. También sirve para contar algo en pasos. Les ponés tus fotos, elegís colores y bajás todas juntas, con el texto listo para copiar."),
        ("Hablale como hablás", "«Vendí la última torta», «no, eran 3», «no, fue Bruno», «le llevé 2 budines a Marta, me los paga el viernes», «vendí 5 y me quedan 3». Timai lo anota o lo corrige. Y si no está seguro, te pregunta."),
        ("Tus promos se cuentan solas", "Escribís «los alfajores van 3 por 250» o «2x1 en budines» y listo: cuando anotás «vendí 7 alfajores», la cuenta sale con la promo. También aparece en tu lista de precios, en tus imágenes, en los presupuestos y en tu página. Y te dice cuánto te deja."),
        ("Te pagan de dos formas", "«Vendí una torta, 500 en efectivo y el resto por transferencia»: es una sola venta y la caja sabe cuánto entró de cada forma. Si alguien paga la mitad, anota lo que te queda debiendo."),
        ("Videos para tus redes", "Escribís «haceme un video de la torta» y sale un video corto con el nombre, el precio y cómo pedirte. Le ponés tu foto, elegís los colores y lo bajás listo para subir. Se arma en tu PC."),
        ("Señas y encargos", "«Lucía dejó 1000 de seña por un vestido de 5000»: guarda el pedido, suma la seña a la caja y te dice que faltan $4.000. Cuando se lo lleva, escribís «Lucía me pagó el resto» y listo."),
        ("Por kilo, por litro o por metro", "«Vendí 250 gramos de queso a 480 el kilo»: anota $120 y descuenta 250 gramos de lo que te queda. Entiende medio kilo, kilo y cuarto, metro y medio o los 100 gramos."),
        ("También si vendés tu trabajo", "«Le corté el pelo a Marta 600», «clase de guitarra a Tomás 800» o «le arreglé el auto a Pedro por 8000, me dio 3000». Queda a nombre de cada uno, con lo que falta pagar."),
        ("El cumple de tus clientes", "Decile «Ana cumple el 5 de marzo». Ese día te avisa y te deja el saludo escrito para mandarlo por WhatsApp. También le hacés una tarjeta con su nombre."),
        ("¿Llego a fin de mes?", "Preguntale así, como a un amigo. Mira lo que entró, lo que salió y lo que falta pagar, y te dice si alcanza o cuánto falta por día. También sabe cuántas tortas tenés que vender para ganar 5.000, cuántas salen con 3 kilos de harina y qué pasa si subís un precio."),
        ("El vuelto y la cuenta", "«Vendí 2 tortas y me pagaron con 2000»: anota la venta y te dice cuánto dar de vuelto. «¿Cuánto es 3 tortas y 6 alfajores?»: suma con tus precios. Para atender sin sacar la calculadora."),
        ("Traelos de vuelta", "Timai mira quién hace rato no te compra y qué solía llevar. Elegís si querés saludar, contar algo nuevo o hacer un regalo, y arma un mensaje distinto para cada persona, listo para WhatsApp. Lo mandás vos."),
        ("Ventas en cuotas", "Escribí «le vendí a Ana una mesa por 9000 en 3 cuotas» y Timai lleva cada una: cuánto es, qué día toca y cuáles faltan. El día que vence te avisa, y con «Ana me pagó la cuota» ya sabe cuánto sumar."),
        ("Preguntale a tu historia", "«¿Quién hace mucho que no compra?», «¿Cuál fue mi mejor mes?», «¿En qué gasto más?», «¿Vendí más que el mes pasado?». Contesta al toque con lo que anotaste, y nada de eso sale de tu PC."),
        ("La caja tiene que dar", "Contá la plata, por billetes o el total, y Timai lleva la cuenta de lo que entra y sale en efectivo. Al cerrar volvés a contar y te dice si da justo, si falta o si sobra. También podés escribir «conté 5400 en la caja»."),
        ("Anotá apurado", "Escribí «2 tortas 900», «nafta 300» o «Ana 500», sin más vueltas. Si no queda claro qué fue, Timai no inventa: te muestra los botones y elegís si lo vendiste, lo gastaste o te lo deben. También entiende la lista dictada de corrido, y si compraste en cuotas te pregunta si anota una o todo."),
        ("Recibos y cuentas claras", "Cuando te pagan, Timai te arma el recibo como imagen, con el nombre de tu negocio, para mandarlo por WhatsApp. Y si alguien te debe, le mandás su cuenta: qué llevó, qué pagó y cuánto le queda. Es un comprobante simple, no una factura."),
        ("Horas y préstamos", "Si cobrás por hora, escribí «trabajé 4 horas a 500» y después preguntá cuántas horas hiciste en el mes. Y si te prestan plata o prestás vos, queda anotado quién le debe a quién, sin mezclarse con tus ventas ni tus gastos."),
        ("Te entiende como hablás", "«Le vendí a Ana 2 tortas por 900, me pagó 500» deja anotado lo que falta. «Vendí 3 tortas el 20/12» va con esa fecha. Y si le erraste al monto, «me equivoqué, eran 600» lo corrige."),
        ("Tu semana en una pantalla", "Turnos, entregas, quién quedó en pagarte y qué te vence, día por día. Arrastrá algo para cambiarlo de día, tildalo cuando esté, o imprimí la semana para pegarla en la pared."),
        ("Etiquetas y tarjetas", "Etiquetas de precio, tarjetas personales, notitas de agradecimiento y tarjetas de sellos, de esas de «juntá 9 y la próxima va de regalo». Salen en una hoja A4, listas para imprimir y cortar."),
        ("Cartel con código QR", "Para el mostrador, la vidriera o el paquete: tus clientes lo escanean y te escriben por WhatsApp con el mensaje ya puesto. También puede llevar a tu Instagram o a tu página. Lo imprimís o lo bajás."),
        ("Gastos fijos", "Alquiler, luz, internet: los anotás una vez, «el alquiler son 12000 por mes, el 10», y Timai te avisa cuando vencen y te dice cuánto te falta pagar. Cuando pagás, escribís «pagué el alquiler» y listo."),
        ("Presupuestos en una frase", "Escribís «presupuesto para Ana: 2 tortas y 3 budines» y Timai lo arma con tus precios y el total. Lo revisás y lo copiás para WhatsApp o lo guardás en PDF."),
        ("Turnos", "Escribís «María tiene turno el martes a las 15» y Timai lo ordena por hora, te avisa media hora antes y te dice si ya tenías a alguien a esa hora. Cuando la persona viene, tocás «Cobrar» y la cuenta ya está armada. También te deja escrito el recordatorio para el cliente. Lo mandás vos."),
        ("Quién te paga y cuándo", "Escribís «Ana me debe 890 y me paga el viernes» y ese día Timai te avisa. Si no te pagó, te lo recuerda al otro día."),
        ("Vendés tocando", "La primera vez elegís a qué te dedicás y ponés tus precios. Después tocás lo que vendiste, te dice el vuelto y queda anotado."),
        ("También en el celular", "Apuntás con la cámara y te llevás tus precios. Vendés en la feria sin internet y después traés las ventas a la PC, sin que se repitan."),
        ("Cómo te pagaron", "Decile «vendí 2 tortas por transferencia» y después preguntale cuánto entró en efectivo, por transferencia, con tarjeta o por Mercado Pago."),
        ("Clientes que no volvieron", "Te muestra quién te compraba y hace más de un mes que no aparece, con un mensaje ya escrito para saludar. Lo mandás vos."),
        ("Le preguntás y contesta", "«¿Cuánto vendí en noviembre?», «¿cuánto gasté en harina?», «¿qué es lo que más vendo?». Contesta con tus números, sin usar IA."),
        ("Productos", "Precio, costo y cuántos te quedan. Te dice cuánto te deja cada venta. «Subí todos los precios 10%» y listo: si te arrepentís, vuelven como estaban."),
        ("Precios y promos", "Ponés cuánto te cuesta y Timai te saca el precio. Antes de lanzar una promo ves si ganás o perdés."),
        ("Para crear", "Posts, guion de un video, eslogan, logo, afiche y presupuestos, con los datos de tu negocio. Lo que te cuesta cada cosa no se le pasa a la IA cuando pedís algo para mostrar."),
        ("Lista de precios", "Sale prolija con lo que ya cargaste: la imprimís, la guardás en PDF, la copiás para WhatsApp o la hacés imagen. Se arma en tu PC."),
        ("Tu página, con pedidos", "Elegís estilo y colores, ponés una foto y queda lista con tus productos. Tu cliente marca cuánto quiere y el pedido te llega escrito por WhatsApp, con el total. Se arma en tu PC, sin IA."),
        ("Pegás el pedido y listo", "«Hola, ¿me guardás 2 tortas y una docena de alfajores para el sábado?» Lo copiás de WhatsApp, lo pegás en Timai y queda agendado, con la cuenta hecha. Te avisa si no te alcanza. Cuando entregás, la venta se anota con dos toques."),
        ("La respuesta, ya escrita", "Timai te deja listo el mensaje para tu cliente: el pedido confirmado con el total y el día, o el aviso de que ya está. Lo cambiás si querés y lo mandás vos."),
        ("Ideas y copias, solas", "Cada día, algo chico para probar en tu negocio. Y cada día que anotás, una copia en tus Documentos por si cambiás de PC."),
    ])}
    <p class="nota-empresa">Las cuentas, los clientes y las anotaciones quedan en tu PC. Lo que entra y lo que sale lo bajás para Excel cuando quieras. El modo Empresa es para ordenarte: no hace facturas ni reemplaza a un contador.</p>
  </section>

  <section class="seccion">
    <h2 class="titulo">Lo que hace</h2>
    {funciones([
        ("Modo Empresa", "Ventas, gastos, deudas, productos y pedidos, escribiendo como hablás. Y todo lo que necesitás para mostrar lo que hacés."),
        ("Currículum en PDF", "Lo completás, ves cómo queda y lo bajás. También si buscás tu primer trabajo y nunca trabajaste."),
        ("Cosas de todos los días", "Un trámite, un paseo, una receta, cuánta carne comprar para el asado o cuántos meses ahorrar para un celular. Lo que cambia lo busca en internet y te dice de dónde lo sacó."),
        ("Piezas 3D", "Decile «un gancho para los auriculares, la mesa tiene 25 mm» y te lo arma. Lo girás, le pedís «más alto» o «12 cm de ancho» y cambia al instante, te avisa si algo no se va a poder imprimir y lo abrís en Bambu Studio."),
        ("Repaso", "Decile qué tenés que estudiar, o soltá tus apuntes en PDF o Word, y te arma las tarjetas. Las que te cuestan vuelven enseguida; las que sabés, cada vez más tarde. Le decís «tengo escrito de historia el viernes» y te las reparte hasta ese día. También te arma un escrito para imprimir. Se las pasás a tus compañeros con un enlace, y las abren sin instalar nada."),
        ("Chat", "Contesta con gráficos, mapas, cuestionarios y tarjetas. Le decís «explicame con un dibujo el ciclo del agua» y te arma una lámina. Las páginas y los juegos aparecen andando al lado, y tocás una parte para pedir un cambio. Los textos los corregís vos, escribiendo arriba, y en la PC tocás una foto y ponés la tuya, sin gastar mensajes."),
        ("Código", "Timai escribe y cambia archivos de una carpeta tuya. Ves cada cambio antes de aceptarlo, lo probás al lado y podés volver atrás. Podés empezar de uno que ya anda."),
        ("Diseño", "Escribís qué necesitás y elegís entre nueve opciones ya armadas, con tus textos y tu foto. Después cambiás todo a mano, lo pasás de publicación a historia sin rehacerlo, y lo bajás o lo imprimís, también varias en una hoja para recortar."),
        ("Estudiar con fuente", "«Tengo escrito de historia, tomame la lección sobre Artigas»: mira la enciclopedia, te toma la lección, corrige lo que contestás y te deja el enlace de dónde lo sacó."),
        ("Corregir un texto", "Pegáselo y te lo devuelve bien escrito, con la lista de lo que cambió, palabra por palabra: «ase» → «hace», «haber» → «a ver». Sin cambiarte la forma de hablar."),
        ("Los feriados, exactos", "«¿Cuándo es el próximo feriado?», «feriados de mayo», «¿mañana es feriado?». Sabe cuáles se corren, cuáles son pagos y cuándo cae Carnaval o Turismo. No gasta mensajes."),
        ("Fotos", "Que pesen menos, que entren justo en una historia, sin el fondo liso, o todas juntas en un PDF. Se las pasás en el chat y le decís «pasalas a PDF», o entrás a Fotos. Se hace en tu aparato, sin mandarlas a ningún lado."),
        ("Tareas programadas", "Se lo decís en el chat: «todos los días a las 8 mandame las noticias» o «avisame si se cae mi página». Corre en nuestro servidor y te avisa al celular, aunque la compu esté apagada."),
        ("Navegador", "Un navegador que se abre al costado, adentro de Timai, con búsqueda segura. Resume la página, la traduce, saca sus colores o la pasa a tarjetas para estudiar. Y guarda tus sitios favoritos."),
        ("Navega por vos", "Le decís qué buscar y lo hace a la vista: abre páginas, busca y te cuenta. Antes de mandar, comprar o aceptar algo, te pregunta."),
        ("Charla hablada", "Conversás de corrido con la carita: te escucha, te contesta en voz alta y vuelve a escuchar. En la PC y en el celular."),
        ("Corre el código", "Probás un programa en JavaScript ahí mismo, aislado de tu PC. Si falla, Timai lo arregla."),
        ("Conectores", "Sumá los servicios que ya usás, como Notion o Trello. Ves qué puede hacer cada uno y te pregunta antes de cambiar algo."),
        ("Proyectos", "Soltá los PDF, Word y Excel de un tema y preguntá: Timai busca en ellos y te dice de cuál lo sacó. Junto quedan también las charlas y los diseños."),
        ("Cuentas exactas, al instante", "«El 20% de 500», «IVA de 1.500», «12.000 en 6 cuotas», «70 kilos en libras», «promedio de 7, 8 y 10», «de 9 a 17:30, ¿cuántas horas son?», «¿cuántos días faltan para Navidad?», «sorteá entre Ana, Luis y Juan». Contesta en el momento, en la PC y en el celular, sin gastar tus mensajes de la IA."),
        ("Encontrá lo que charlaste", "Escribís una palabra y Timai te lleva justo al mensaje donde lo dijiste, aunque sea de hace meses. Y podés guardar la charla entera en un archivo."),
        ("Maneja la compu si se lo pedís", "«Subí el volumen», «cerrá esta ventana», «abrí el Bloc de notas y escribí una lista de compras». Lo hace a la vista, pregunta antes de mandar, comprar o borrar, y lo frenás con Esc."),
        ("Timai siempre a mano", "La paleta de la pantalla ahora es la misma charla que la ventana grande: contesta mientras piensa, con una voz natural que elegís vos, y lo que necesita lugar lo abre en la app."),
        ("La IA, como quieras", "La de Timai, incluida con tu cuenta y con un tope de mensajes por día. O tu propia clave gratis de Google Gemini o Groq, un modelo en tu PC, o nada."),
        ("Siempre a mano", "Una barrita de vidrio vive arriba de tus ventanas. Le pasás el mouse, o Ctrl + Alt + T, y le escribís o le hablás. Si molesta, le decís «escondete»."),
        ("Decís «Timai» y aparece", "Si lo activás, espera su nombre en tu PC. Hasta que lo nombrás, no manda nada a internet."),
        ("Recordatorios", "«Agendame para mañana a las 3 que tengo que mirar el mail» o «cada 8 horas tomar el antibiótico por 7 días». También «tengo dentista el jueves a las 15, avisame una hora antes» y «el primer lunes de cada mes». Te avisa arriba de todo, con la PC prendida y Timai abierto. Si querés, con la PC apagada te llega al celular."),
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
        <li>Para la IA: conexión a internet.</li>
      </ul>
    </div>
  </section>

{bloque_privacidad("desktop", [
    "Las charlas, los proyectos y los diseños quedan guardados en tu PC, no en nuestros servidores.",
    "Las claves y códigos que cargás se guardan cifrados con la protección de Windows.",
    "Con la IA incluida, lo que escribís pasa por nuestro servidor hacia el servicio de IA que te contesta (en Privacidad decimos cuáles son). No guardamos el texto, solo cuántos mensajes usaste.",
    "Si conectás una IA con tu propia clave, recibe lo que le escribís y los archivos o fotos que le sumás, directo desde tu PC.",
    "El navegador viene apagado. Tu historial queda en tu PC y Timai lee una página solo si se lo pedís.",
    "Las tareas programadas sí se guardan en nuestro servidor, porque corren ahí. Las borrás cuando quieras.",
    "En el modo Empresa, tus cuentas, clientes y anotaciones quedan en tu PC.",
    "Con el modelo propio, todo se procesa en tu PC.",
])}

  <section class="seccion">
    <h2 class="titulo">Preguntas</h2>
    {preguntas([
        ("¿Está disponible?", "Sí, en beta y gratis. Está en Microsoft Store para Windows 10 y 11: buscá «Timai Desktop» o tocá el botón de arriba. Después entrás con tu cuenta de Timai."),
        ("¿Por qué Windows me avisa cuando bajo el instalador?", "Porque el instalador de la web todavía no tiene firma digital. La versión de Microsoft Store está revisada por Microsoft y no muestra ese aviso: es la que te conviene. Si Windows no abre el instalador, no apagues ninguna protección."),
        ("Instalé Timai desde la Store y no veo el modo Empresa. ¿Por qué?", "Porque a la Store las novedades llegan más tarde: Microsoft revisa cada versión antes de publicarla. Cuando esté, Windows la actualiza."),
        ("¿Funciona sin internet?", "Las órdenes fijas, tus proyectos y Diseño sí. La cuenta, las tareas y la IA necesitan internet, salvo que uses un modelo en tu PC."),
        ("¿Me cambia algo en la PC?", "No. Se instala en tu usuario, sin permisos de administrador, y se desinstala desde la configuración de Windows."),
    ])}
  </section>"""
    pagina("desktop", "Timai Desktop: agente de IA para Windows, hecho en Uruguay", "Agente de IA en español rioplatense para tu PC: chat, programación, diseño, tareas, voz y un modo Empresa para llevar tu negocio. Hecho en Uruguay. Gratis durante la beta.", cuerpo, "desktop", "img/desktop.webp", extra_head=datos_para_buscadores(ORGANIZACION, APLICACION))


# ---------------------------------------------------------------- Timai Print
def print_():
    cuerpo = portada_producto(
        "Timai Print", "Tu impresora 3D. A un mensaje.",
        "Timai vigila tu Bambu Lab, te avisa cuando termina y te pregunta <em>«¿la saco?»</em>. "
        "Desde la PC, desde el celular o hablándole.",
        "img/print.webp", "Impresora 3D imprimiendo de noche en un taller, con el celular al lado", "Beta",
        f'<div class="acciones"><a class="boton principal" href="/cuenta">Entrar</a><a class="boton" href="#como">Cómo funciona ↓</a></div>')
    cuerpo += f"""
  <section id="funciones" class="seccion">
    <h2 class="titulo">Todo lo que hace</h2>
    {funciones([
        ("Cámara en vivo", "Mirá la cama de la impresora desde la PC o el celular. La cámara se prende solo mientras la mirás, así no gasta red."),
        ("Imprimir desde donde estés", "Mandá un .3mf laminado o elegí uno de la tarjeta. Timai asigna los colores del archivo a las bandejas del AMS por tipo y color."),
        ("«¿La saco?»", "Cuando termina una pieza te pregunta qué hacer: sí, no, o en X minutos. Contestás desde la PC, el celular o Timai Button."),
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
      <a class="boton principal" href="/cuenta">Empezar gratis</a>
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
    <p class="nota">Última actualización: 31 de diciembre de 2026 (versión 12)</p>

    <p>En Timai Tec («nosotros») hacemos Timai Tech, Timai Glasses, Timai Module, Timai Desktop, Timai Print, Timai Cam, Timai Plug, Timai Sense y Timai Button. Esta política explica qué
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
      <li><b>Suscripción:</b> si estás en la beta o al día con el pago, y hasta qué fecha. Si pagás con Mercado Pago, también el número del pago, el monto y la fecha. Nunca vemos tu tarjeta.</li>
      <li><b>Tu voz:</b> cuando le hablás a Timai, el audio de esa frase se pasa a texto y se descarta. No guardamos grabaciones. Si activás «Aparecer cuando digo Timai» (viene apagado), el reconocimiento de voz de Windows espera esa palabra dentro de tu PC: lo que se dice sin nombrarlo no se guarda ni sale de ahí, y solo la frase que empieza con «Timai» se manda para pasarla a texto.</li>
      <li><b>Recordatorios de la PC:</b> los que le pedís a Timai Desktop («recordame a las 3…») se guardan en tu PC. Si prendés «Avisarme en el celular si la PC está apagada» (viene apagado), los de los próximos 7 días se guardan también en nuestro servidor, y cada uno se borra cuando suena. Si lo apagás, se borran todos.</li>
      <li><b>Visitas a timaitec.com</b> (solo si aceptás las cookies de analítica): un identificador al azar guardado en una cookie,
      la página que viste, de qué sitio venías, la zona horaria y el idioma de tu navegador (para saber aproximadamente desde dónde
      nos visitan), el tipo de equipo y navegador, el tamaño de pantalla, la campaña que te trajo y la fecha y hora. No guardamos tu
      dirección IP ni tu nombre, y no cruzamos estos datos con tu cuenta.</li>
      <li><b>Lista de espera:</b> los productos en desarrollo que marcaste con «Avisame cuando salga».</li>
      <li><b>Tareas programadas:</b> si las usás, qué tiene que hacer cada una (por ejemplo, la ciudad, la página o el pedido), cuándo, tu zona horaria y sus últimos resultados. Los recordatorios que pedís en el chat del celular son tareas de estas: así suenan aunque la PC esté apagada. Se guardan en nuestro servidor porque corren ahí, y se borran cuando borrás la tarea. Los de una sola vez se borran solos unos días después de sonar, cuando pedís otro.</li>
      <li><b>Uso de la IA incluida:</b> cuántos mensajes y qué cantidad de texto usó tu cuenta cada día, para repartir el tope. No guardamos lo que escribiste ni lo que te contestó.</li>
      <li><b>Respuestas que reportás:</b> si marcás que una respuesta de la IA está mal, el motivo que elegís y ese texto.</li>
      <li><b>Ideas que nos mandás</b> desde el buzón de ideas: el tema, el texto, y tu nombre y email solo si los ponés.</li>
    </ul>
    <p><b>La caja para el celular</b> (<a href="/caja">timaitec.com/caja</a>) guarda tus ventas, tus gastos, los nombres y los teléfonos que anotes solo en el navegador de tu celular. No nos llegan y no podemos verlos ni recuperarlos: si borrás los datos del navegador se pierden, así que guardá una copia desde Opciones. Si mandás un resumen o un recordatorio, va por la aplicación que elijas.</p>
    <p>No vendemos tus datos ni los usamos para publicidad. La analítica de la web es propia: no se comparte con Google, Meta ni otras redes.</p>

    <h3>Para qué los usamos</h3>
    <ul>
      <li>Para que puedas entrar a tu cuenta y usar los productos.</li>
      <li>Para conectar tus equipos entre sí (por ejemplo, tu PC con tu celular).</li>
      <li>Para mandarte los avisos que activaste.</li>
      <li>Para gestionar la beta y los pagos.</li>
      <li>Para saber cuánta gente visita la web, desde dónde y qué le interesa, y así mejorarla (solo con tu consentimiento).</li>
      <li>Para leer las ideas que nos mandás y, si dejaste tu email, responderte.</li>
      <li>Para avisarte por email cuando salga un producto que marcaste.</li>
    </ul>
    <p>La base legal es la ejecución del servicio que pediste y, para los avisos y la analítica de la web, tu consentimiento, que podés
    retirar cuando quieras desde «Configurar cookies», al pie de cada página. Los datos de visitas se guardan 13 meses. Las ideas se guardan hasta que las borramos o nos pedís que las borremos.</p>

    <h3>Con quién se comparten</h3>
    <p>Usamos estos proveedores, que tratan datos solo para prestarnos el servicio:</p>
    <ul>
      <li><b>Contabo</b> (Alemania): aloja este sitio web y el servidor que conecta tu PC con tu celular y corre tus tareas programadas y los recordatorios que elijas recibir en el celular.</li>
      <li><b>Neon</b> (Estados Unidos): guarda la base de datos de cuentas.</li>
      <li><b>Google, Apple y Mozilla</b>: entregan las notificaciones a tu celular o navegador.</li>
      <li><b>Groq</b> (Estados Unidos): hace funcionar la IA incluida de Timai Desktop. Recibe, a través de nuestro servidor, lo que le escribís, la parte de la charla que hace falta, lo que guardaste en Memoria y el texto de los archivos que sumás. Si le hablás, el audio de cada frase para pasarlo a texto. Si le pedís que navegue por vos, tu pedido y el texto de las páginas que va abriendo. No le mandamos tu nombre, tu email ni tu cuenta. No le pases datos delicados.</li>
      <li><b>Cloudflare</b> (Estados Unidos): hace los dibujos de Timai, mira las fotos que le mandás al chat y, cuando Groq llega a su tope, contesta el chat, pasa tu voz a texto o elige los pasos al navegar por vos. Recibe, a través de nuestro servidor, lo que pedís dibujar; si mandás una foto, la foto y esa charla; y, en el chat, lo mismo que recibe Groq. No le mandamos tu nombre, tu email ni tu cuenta. Según sus condiciones, no guarda esos pedidos ni entrena con ellos. Nosotros tampoco guardamos lo que pediste, el dibujo, la foto ni el audio.</li>
      <li><b>Microsoft, Google o Apple</b>, según tu navegador (Timai Desktop usa Edge, de Microsoft): si usás «Manos libres», o si nuestro servicio de voz no está disponible, el reconocimiento de voz lo hace el navegador. Algunas voces con las que Timai te contesta también las pone el navegador por internet.</li>
      <li><b>Mercado Pago</b>: cuando haya una versión paga, cobra la suscripción en su propia página. Le mandamos el precio y un número que identifica tu cuenta acá, no tu email. Hoy Timai es gratis y no se usa.</li>
      <li><b>La IA que conectes vos</b> en Timai Desktop, con tu propia clave: <b>Google Gemini</b> o <b>Groq</b> (Estados Unidos), u otro servicio que elijas. Recibe directo desde tu PC lo que le escribís o decís y los archivos o fotos que sumás, para contestarte. Se rige por las condiciones de ese servicio; en los planes gratis, algunos usan lo que les mandás para mejorar sus modelos, así que no le pases datos delicados.</li>
      <li><b>Exa y Wikipedia</b>: cuando Timai busca en la web, reciben solo lo que hay que buscar y, si depende de dónde estés (el dólar, un precio, un feriado), tu país, que sale de la zona horaria. No les mandamos tu cuenta, tu email ni la charla.</li>
      <li><b>Iconify, Wikimedia Commons, Openverse y Fontsource</b>: de ahí salen los íconos, las fotos y las letras de las páginas que hace Timai. Reciben solo la palabra que se busca.</li>
      <li><b>Google</b>, si entrás con «Continuar con Google»: nos pasa tu email y un número que identifica tu cuenta de Google. No vemos tu contraseña ni tus correos.</li>
      <li><b>Los servicios que conectes vos</b> en Conectores de Timai Desktop (por ejemplo, Notion o Trello): reciben lo que hace falta para lo que pediste, y lo que devuelven pasa por la IA para contestarte. Los permisos quedan cifrados en tu PC y podés desconectarlos cuando quieras.</li>
      <li><b>Open-Meteo</b>: recibe el nombre de la ciudad cuando pedís el clima.</li>
      <li><b>Google Fonts y Google Hosted Libraries</b>: sirven las tipografías y el visor de modelos 3D de este sitio, y reciben tu dirección IP al cargarlos.</li>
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
      <li>Funciona en tu PC. Las charlas, los proyectos, los diseños, la memoria y la configuración quedan en tu PC.</li>
      <li>Las claves que cargás (por ejemplo, la del servicio de voz) se guardan cifradas con la protección de Windows y no se mandan a nuestros servidores.</li>
      <li>Si usás la IA incluida con tu cuenta, tu pedido va de tu PC a nuestro servidor y de ahí a Groq o a Cloudflare, que lo contestan. Pasa en el momento: no guardamos el texto. Se manda lo que pedís, la parte de la charla que hace falta, lo que guardaste en Memoria y los archivos que sumaste o, en Proyectos y Código, los de la carpeta que elegiste.</li>
      <li>Si conectás una IA externa con tu propia clave (Google Gemini, Groq u otra), tu PC le manda en el momento lo que le pedís, la parte de la charla que hace falta para entenderlo, lo que guardaste en Memoria y los archivos o fotos que sumaste. En Proyectos y Código, también los archivos de la carpeta que elegiste. No pasa por nuestros servidores.</li>
      <li>Las respuestas las escribe una inteligencia artificial y pueden tener errores. Podés reportar cualquiera con la banderita que aparece debajo.</li>
      <li>Ningún archivo tuyo cambia sin que aceptes el cambio. Si sumaste archivos a la charla, Timai también te pide permiso antes de abrir programas o páginas.</li>
      <li>El navegador viene apagado y lo activás vos. Tu historial y las cookies de las páginas quedan en tu PC. La búsqueda es DuckDuckGo en modo seguro. Timai lee una página solo cuando se lo pedís, y ahí su texto va a la IA para contestarte.</li>
      <li>Si le pedís que navegue por vos, usa ese mismo navegador a la vista y podés frenarlo cuando quieras. El texto y los botones de cada página van a la IA para decidir el paso siguiente. Antes de mandar, comprar, aceptar o borrar algo te pregunta, y nunca escribe contraseñas ni tarjetas.</li>
      <li>Si le pedís que maneje la computadora, te lo consulta la primera vez. Los botones y textos de la ventana que está usando, y los títulos de las ventanas abiertas, van a la IA para decidir cada paso; no saca fotos de la pantalla. No lee tus chats ni tu correo si no se lo pedís, frena si te ponés a usar otra cosa, no lee ni escribe claves, no toca bancos ni la seguridad de Windows, y lo frenás con Esc. Lo simple, como subir el volumen, se resuelve en tu PC.</li>
      <li>El código que corrés con «Correr» funciona aislado en tu equipo, sin internet y sin ver tus archivos.</li>
      <li>El micrófono se usa cuando tocás hablar, en una charla hablada o si prendiste «Manos libres», y lo apagás cuando quieras.</li>
      <li>En Ajustes → Memoria podés apagar la memoria, bajar una copia de tus charlas o borrarlas todas.</li>
      <li>Las tareas programadas se guardan y corren en nuestro servidor. Para vigilar una página o leer noticias, el servidor entra a la dirección que pusiste.</li>
      <li>En el modo Empresa, las ventas, los gastos, las deudas, los clientes y las anotaciones quedan en tu PC. Si usás el chat en ese modo, la IA recibe el nombre del negocio, qué hacés, los productos con sus precios y cuáles se vendieron más. Los costos y los totales de ventas y gastos se mandan solo cuando preguntás por tus números (desde la versión 0.8.3; antes iban siempre). El WhatsApp que cargás en los datos del negocio no se le manda a la IA: Timai lo pone en la página en tu PC, cuando la respuesta ya llegó. La lista de clientes no se manda; si nombrás a alguien en el chat, eso sí forma parte de la charla.</li>
      <li>Con el modelo propio de Timai, todo se procesa en tu PC.</li>
      <li>Se conecta a nuestro servidor solo para tu cuenta, tus tareas programadas y para hablar con tu celular y tus otros Timai.</li>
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

    <h2 id="ecosistema">8. Timai Plug, Sense y Button</h2>
    <p>Están en desarrollo. Esta parte describe cómo van a funcionar.</p>
    <ul>
      <li>No tienen cámara ni micrófono.</li>
      <li>Sus lecturas (consumo eléctrico, humo, temperatura, humedad y toques del botón) van por tu red local a Timai Desktop y quedan en tu PC.</li>
      <li>A internet solo sale, en el momento, el aviso que te mandamos al celular.</li>
    </ul>
  </article>"""
    pagina("privacidad", "Política de privacidad — Timai Tec", "Cómo usa Timai Tec tus datos en todos sus productos.", cuerpo)


def cookies():
    cuerpo = f"""  <article class="legal">
    <h1>Política de cookies</h1>
    <p class="nota">Última actualización: 31 de diciembre de 2026 (versión 3)</p>

    <p>Las cookies y el almacenamiento local son pequeños datos que un sitio guarda en tu navegador. Esta política vale para
    timaitec.com y para la app de Timai.</p>

    <h2>En este sitio (timaitec.com)</h2>
    <p>Al entrar te preguntamos si aceptás las cookies de analítica. Si las rechazás, la web funciona igual y no contamos tu visita.</p>
    <table class="tabla">
      <thead><tr><th>Cookie</th><th>Tipo</th><th>Para qué</th><th>Duración</th></tr></thead>
      <tbody>
        <tr><td>timai_consent</td><td>Necesaria</td><td>Recordar si aceptaste o rechazaste la analítica</td><td>13 meses</td></tr>
        <tr><td>timai_token (almacenamiento local)</td><td>Necesaria (solo si entrás a «Mi cuenta»)</td><td>Mantener tu sesión abierta en la web</td><td>Hasta que cerrás sesión</td></tr>
        <tr><td>timai_tarjetas (almacenamiento local)</td><td>Necesaria (solo si escribís tarjetas para estudiar)</td><td>Que tu lista siga ahí cuando volvés. No sale de tu navegador</td><td>Hasta que la borrás</td></tr>
        <tr><td>timai_vid</td><td>Analítica (solo si aceptás)</td><td>Un número al azar para contar visitas y visitantes que vuelven: qué páginas ven, de dónde vienen, desde qué zona horaria e idioma, y con qué equipo</td><td>13 meses</td></tr>
      </tbody>
    </table>
    <ul>
      <li>La analítica es propia: los datos van a nuestro servidor y no se comparten con Google, Meta ni otras redes. No usamos cookies de publicidad.</li>
      <li>Podés cambiar tu elección cuando quieras desde <a href="#" data-cookies>Configurar cookies</a> (también al pie de cada página).</li>
      <li>Las tipografías y el visor 3D se cargan desde servidores de Google, que reciben tu dirección IP. No ponen cookies.</li>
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
    <p>Como son necesarios, no piden consentimiento. La app no usa cookies de terceros ni de seguimiento.</p>

    <h2>Cómo borrarlas</h2>
    <p>Podés borrar las cookies y el almacenamiento de cualquier sitio desde la configuración de tu navegador. Si lo hacés en la
    app, vas a tener que volver a entrar con tu email.</p>

    <h2>Contacto</h2>
    <p>Consultas: <a href="mailto:{CONTACTO}">{CONTACTO}</a>. Más información en la <a href="/privacidad">política de privacidad</a>.</p>
  </article>"""
    pagina("cookies", "Política de cookies — Timai Tec", "Qué cookies y almacenamiento usan timaitec.com y la app de Timai.", cuerpo)


CUENTA_PRODUCTOS = [  # (clave, nombre, imagen, frase) — los que todavía no salieron
    ("tech", "Timai Tech", "img/tech.webp", "El robot de escritorio con carita."),
    ("glasses", "Timai Glasses", "img/glasses.webp", "Los lentes que le hablan a Timai."),
    ("module", "Timai Module", "img/module.webp", "El cerebro que pasa del Tech a los lentes."),
    ("cam", "Timai Cam", "img/cam-estante.webp", "Una cámara para mirar desde donde estés."),
    ("plug", "Timai Plug", "img/plug.webp", "El enchufe que corta si hay peligro."),
    ("sense", "Timai Sense", "img/sense.webp", "Humo, temperatura y gases."),
    ("button", "Timai Button", "img/button.webp", "Contestale a Timai con un toque."),
]


def cuenta():
    tarjetas = "".join(
        f'<div class="c-prod" data-prod="{k}"><img src="{img}" alt="" loading="lazy"><div><b>{nom}</b><span>{frase}</span>'
        f'<button type="button" class="c-aviso">Avisame cuando salga</button></div></div>'
        for k, nom, img, frase in CUENTA_PRODUCTOS)
    cuerpo = f"""  <section class="seccion cuenta">
    <div id="c-entrar" class="c-entrar">
      <div>
        <span class="etiqueta acento">Tu cuenta de Timai</span>
        <h1 class="titulo-grande">Una cuenta para todo Timai.</h1>
        <p class="bajada" id="c-para">Con la misma cuenta usás Timai en la PC y en el celular, y te enterás primero
        cuando salgan Tech, Glasses y los demás.</p>
      </div>
      <form id="f-entrar" class="form-idea" novalidate>
        <div id="c-con-google" hidden>
          <button type="button" class="boton c-google" id="c-google"><svg width="18" height="18" viewBox="0 0 48 48" aria-hidden="true"><path fill="#EA4335" d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z"/><path fill="#4285F4" d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z"/><path fill="#FBBC05" d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z"/><path fill="#34A853" d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z"/></svg><span>Continuar con Google</span></button>
          <p class="c-o">o con tu email</p>
        </div>
        <label>Email <input name="email" type="email" autocomplete="username" required></label>
        <label>Contraseña <input name="clave" type="password" autocomplete="current-password" required></label>
        <label class="c-ver"><input type="checkbox" id="c-ver"> Mostrar la contraseña</label>
        <button class="boton principal" type="submit">Entrar</button>
        <div id="c-nueva" class="c-nueva" hidden>
          <p>Todavía no hay una cuenta con <b id="c-nueva-email"></b>. ¿Está bien escrito?</p>
          <div class="acciones"><button type="button" class="boton principal" id="c-crear">Sí, crear mi cuenta</button>
          <button type="button" class="boton" id="c-corregir">Corregir</button></div>
        </div>
        <p class="estado" role="status" aria-live="polite"></p>
        <button type="button" class="c-enlace" id="c-olvide">¿Te olvidaste la contraseña?</button>
        <p class="nota" id="c-ayuda" hidden><span id="c-ayuda-google">Si tu email es de Gmail, tocá «Continuar con Google» y entrás a la misma cuenta. Si no, escribinos</span>
        a <a href="mailto:privacidad@timaitec.com">privacidad@timaitec.com</a> desde el email de tu cuenta y te ayudamos.</p>
        <p class="nota">Es gratis. Al entrar aceptás la <a href="/privacidad">política de privacidad</a>.</p>
      </form>
    </div>

    <div id="c-seguir" class="c-seguir" hidden>
      <img data-vivo src="icono.svg?v=5" alt="Timai" width="84" height="84">
      <h1 class="titulo">Entrar en Timai Desktop</h1>
      <p class="bajada">Vas a entrar en esta PC como <b id="c-quien"></b>.</p>
      <button type="button" class="boton principal" id="c-si">Sí, entrar</button>
      <p class="estado" role="status" aria-live="polite"></p>
      <div id="c-vuelta" hidden>
        <p>¿No volvió solo? Escribí este código en la ventana de Timai:</p>
        <p class="c-num" id="c-codigo"></p>
        <p class="nota">Sirve una sola vez, por 5 minutos. No se lo pases a nadie.</p>
      </div>
      <button type="button" class="c-enlace" id="c-otra">Usar otra cuenta</button>
      <p class="nota">Si no tocaste «Entrar» en Timai Desktop hace un momento, cerrá esta página.</p>
    </div>

    <div id="c-panel" class="c-panel" hidden>
      <div class="c-cab">
        <div><span class="etiqueta acento" id="c-estado">Beta</span>
          <h1 class="titulo">Hola, <span id="c-email"></span></h1></div>
        <button type="button" class="boton" id="c-salir">Cerrar sesión</button>
      </div>

      <h2 class="c-sub">Ya disponible</h2>
      <div class="c-disponible">
        <img src="img/desktop.webp" alt="" loading="lazy">
        <div>
          <b>Timai Desktop</b>
          <p>Tu IA creativa: páginas web, juegos, diseños y código, con vista previa al instante. En la PC y en el celular.</p>
          <div class="acciones">
            <a class="boton principal" href="{TIENDA}" target="_blank" rel="noopener">Instalar desde Microsoft Store</a>
            <a class="boton" id="c-abrir" href="{APP}">Abrir en el celular</a>
          </div>
          <details class="c-baja"><summary>¿No tenés Microsoft Store?</summary>
            <p>También podés <a href="descargas/TimaiPrint-Instalador.exe" download="TimaiDesktop-Instalador.exe">bajar el instalador de Timai</a>. Sale antes con las novedades, pero todavía no tiene firma digital y Windows puede desconfiar:</p>
            <ol>
              <li><b>Quedó «Sin confirmar».</b> El archivo ya bajó, pero tu navegador espera que digas si lo querés. Abrí la lista de descargas (la flechita de arriba a la derecha), tocá el archivo y elegí conservarlo.</li>
              <li><b>Windows avisa que no lo conoce.</b> Tocá «Más información» y ahí decidís si lo ejecutás.</li>
              <li><b>Windows no lo deja abrir y no da opción.</b> Es el Control inteligente de aplicaciones. No lo apagues: instalá la de Microsoft Store.</li>
            </ol>
            <p>Bajalo siempre de timaitec.com, nunca de otra página.</p>
          </details>
          <p class="c-equipos" id="c-equipos"></p>
        </div>
      </div>

      <h2 class="c-sub">Tu cuenta</h2>
      <div class="c-gestion" id="c-gestion">
        <div class="c-caja">
          <b>Cómo entrás</b>
          <p id="c-con"></p>
          <button type="button" class="boton" id="c-unir" hidden>Unir mi cuenta de Google</button>
          <form id="f-clave" class="form-idea c-chico" novalidate>
            <label>Contraseña de ahora <input name="vieja" type="password" autocomplete="current-password"></label>
            <label>Contraseña nueva <input name="nueva" type="password" autocomplete="new-password" minlength="8"></label>
            <button class="boton">Cambiar la contraseña</button>
            <span class="nota" id="c-clave-google" hidden>Te vamos a pedir que confirmes con Google.</span>
            <p class="estado" role="status" aria-live="polite"></p>
          </form>
        </div>
        <div class="c-caja">
          <b>Tus datos</b>
          <p>Bajate una copia de todo lo que guardamos, cerrá la sesión en los otros equipos o borrá la cuenta.</p>
          <div class="acciones">
            <button type="button" class="boton" id="c-datos">Bajar mis datos</button>
            <button type="button" class="boton" id="c-cerrar">Cerrar las otras sesiones</button>
            <button type="button" class="boton c-mal" id="c-borrar">Borrar mi cuenta</button>
          </div>
          <form id="f-borrar" class="form-idea c-chico" novalidate hidden>
            <p class="nota">Se borran la cuenta, las tareas y los avisos. No se puede recuperar. Lo que está en tu PC sigue en tu PC.</p>
            <label>Tu contraseña <input name="clave" type="password" autocomplete="current-password"></label>
            <button class="boton c-mal">Borrar para siempre</button>
            <p class="estado" role="status" aria-live="polite"></p>
          </form>
          <p class="estado" role="status" aria-live="polite"></p>
        </div>
      </div>

      <h2 class="c-sub">En desarrollo</h2>
      <p class="tenue">Tocá los que te interesan y te avisamos por email cuando salgan. Los que se anotan primero prueban los prototipos.</p>
      <div class="c-prods">{tarjetas}</div>
      <p class="c-ideas">¿Se te ocurre algo que falte? <a href="/ideas">Proponé una idea →</a></p>
    </div>
  </section>
"""
    pagina("cuenta", "Mi cuenta — Timai Tec", "Entrá a tu cuenta de Timai en la PC, el celular y la web.", cuerpo)


def demo():
    """La demostración para negocios: se puede tocar, y con #n= lleva el nombre del negocio."""
    cuerpo = f"""  <section class="seccion">
    <h1 class="titulo demo-titulo">Probá Timai en tu negocio</h1>
    <p class="bajada">Escribís como hablás y Timai lleva las cuentas. Probalo acá, sin instalar ni registrarte: lo que escribas no sale de esta página.</p>
    <div id="demo" class="demo">
      <div class="d-rubros" role="group" aria-label="Elegí tu rubro"></div>
      <div class="d-caja">
        <div class="d-hilo" role="log" aria-label="Charla con Timai"></div>
        <div class="d-frases"></div>
        <form><input placeholder="vendí 2…" aria-label="Escribile a Timai" maxlength="140" autocomplete="off"><button class="boton principal">Mandar</button></form>
      </div>
      <div class="d-caja">
        <h2 class="d-nombre">Tu negocio, hoy</h2>
        <div class="d-cifras"><div><span>Vendiste</span><b class="d-ventas">$ 0</b></div><div><span>Gastaste</span><b class="d-gastos">$ 0</b></div><div><span>Te queda</span><b class="d-queda">$ 0</b></div><div><span>Te deben</span><b class="d-deben">$ 0</b></div></div>
        <div class="d-barras" aria-hidden="true"></div>
        <ul class="d-agenda"></ul>
        <div class="d-precios"></div>
      </div>
    </div>
    <p class="nota">Los precios y los días anteriores son de ejemplo.</p>
  </section>

  <section class="seccion">
    <h2 class="titulo">En la app hay mucho más</h2>
    {funciones([
        ("Tu página para recibir pedidos", "El cliente elige, arma el pedido y te llega por WhatsApp. Vos lo pegás en Timai y queda anotado."),
        ("Lo que publicás", "Posts, carruseles, carteles con precio y promos con la cuenta hecha, para que no pierdas plata."),
        ("Recibos, turnos y fiado", "El recibo de un pago, la semana ordenada y el recordatorio ya escrito para quien te debe."),
        ("Queda en tu PC", "Las cuentas, los clientes y las anotaciones se guardan en tu computadora, no en internet."),
        ("Se aprende en un rato", "No hay planillas ni menús raros. Si sabés mandar un mensaje, ya sabés usarla."),
        ("Gratis en la beta", "Se instala desde Microsoft Store en cualquier PC con Windows 10 u 11."),
    ])}
    <div class="acciones"><a class="boton principal" href="/caja">Abrir mi caja en el celular</a><a class="boton" href="{TIENDA}" target="_blank" rel="noopener">Instalar en la PC</a></div>
  </section>"""
    pagina("demo", "Probá Timai en tu negocio: demostración gratis", "Escribí «vendí 3 alfajores» y mirá cómo Timai lleva las cuentas de tu negocio. Demostración para tocar, sin instalar ni registrarte.", cuerpo, activo="desktop", imagen="img/app-empresa.webp")


def ideas():
    opciones = "".join(f'<option value="{v}">{v}</option>' for v in
        ["Un producto nuevo", "Algo para Timai Tech", "Algo para Timai Glasses", "Algo para Timai Desktop",
         "Algo para Timai Print", "Algo para Timai Cam", "Algo para Plug, Sense o Button", "La web", "Otra cosa"])
    cuerpo = f"""  <section class="seccion ideas">
    <div>
      <span class="etiqueta acento">Buzón de ideas</span>
      <h1 class="titulo-grande">Estaría bueno que Timai…</h1>
      <p class="bajada">Timai se está haciendo ahora, y queremos hacerlo con vos. Contanos qué producto te gustaría,
      qué le agregarías a uno que ya existe o qué te falta en tu casa o tu taller. Leemos todas las ideas.</p>
      <ul class="lista-check">
        <li><b>Cualquier idea sirve.</b> Grande o chica, rara o simple.</li>
        <li><b>Sin cuenta.</b> No hace falta registrarse.</li>
        <li><b>Si querés respuesta,</b> dejá tu email. Si no, mandala anónima.</li>
      </ul>
    </div>
    <form class="form-idea" id="form-idea" novalidate>
      <label>¿De qué se trata?
        <select name="tema">{opciones}</select></label>
      <label>Tu idea
        <textarea name="idea" rows="6" maxlength="2000" required placeholder="Estaría bueno que pongan…"></textarea></label>
      <label><span>Tu nombre <i>(opcional)</i></span>
        <input name="nombre" maxlength="80" autocomplete="name"></label>
      <label><span>Tu email <i>(opcional, solo para responderte)</i></span>
        <input name="email" type="email" maxlength="120" autocomplete="email"></label>
      <label class="trampa" aria-hidden="true">No completar <input name="web" tabindex="-1" autocomplete="off"></label>
      <button class="boton principal" type="submit">Mandar idea</button>
      <p class="estado" role="status" aria-live="polite"></p>
      <p class="nota">Guardamos tu idea, y tu nombre y email solo si los ponés, para leerlas y responderte. No los usamos
      para publicidad. Más info en la <a href="/privacidad">política de privacidad</a>.</p>
    </form>
  </section>
"""
    pagina("ideas", "Ideas — Timai Tec", "Proponé productos y funciones para Timai: «estaría bueno que pongan…».", cuerpo)


def admin():
    """timaitec.com/admin: atajo al panel, que vive en el servidor (web/servidor.json dice cuál es)."""
    import json
    destino = json.loads((WEB / "servidor.json").read_text(encoding="utf-8"))["relay"] + "/admin"
    (WEB / "admin.html").write_text(f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex"><meta http-equiv="refresh" content="0;url={destino}"><title>Panel de Timai</title></head>
<body><p><a href="{destino}">Abrir el panel de administrador</a></p></body></html>
""", encoding="utf-8")


def conector():
    """La tarjeta con la que Timai Desktop se presenta ante los servicios que conecta el usuario (permisos.py)."""
    import json
    import shutil
    sitio = "https://timaitec.com"
    vuelta = "8765/conectores/vuelta"
    (WEB / "conector.json").write_text(json.dumps({
        "client_id": f"{sitio}/conector.json", "client_name": "Timai", "client_uri": sitio, "logo_uri": f"{sitio}/img/conector.png",
        "policy_uri": f"{sitio}/privacidad.html", "application_type": "native",
        "redirect_uris": [f"http://127.0.0.1:{vuelta}", f"http://localhost:{vuelta}"],
        "grant_types": ["authorization_code", "refresh_token"], "response_types": ["code"], "token_endpoint_auth_method": "none"}, indent=2) + "\n", encoding="utf-8")
    shutil.copyfile(WEB.parent / "relay" / "static" / "icono-192.png", WEB / "img" / "conector.png")


# ---------------------------------------------------------------- páginas para quien nos busca
def agente():
    cuerpo = portada_producto(
        "Timai", "El agente de IA hecho en Uruguay, por uruguayos.",
        "Un chat te contesta. Un agente, además, hace: programa, diseña, navega, te recuerda las cosas y revisa lo que le pediste. "
        "Timai hace todo eso hablando como hablamos acá.",
        "img/app-pagina.webp", "Timai Desktop con una charla y un sistema solar andando al lado", "100% rioplatense",
        '<div class="acciones"><a class="boton principal" href="/desktop">Ver Timai Desktop</a><a class="boton" href="/programar">Programar con Timai</a></div>')
    cuerpo += f"""
  <section class="seccion">
    <h2 class="titulo">Por qué hacerlo acá</h2>
    {funciones([
        ("De Uruguay", "Timai se piensa, se diseña y se desarrolla en Uruguay, por uruguayos. No es la traducción de una app de afuera."),
        ("Rioplatense de verdad", "Te trata de vos, entiende «ta», «bo», «che» y «gurises», y te contesta igual de claro."),
        ("Pregunta antes", "Antes de comprar, mandar un mensaje, borrar o cambiar un archivo, te muestra qué va a hacer y espera tu sí."),
        ("Claro con tus datos", 'Tus charlas quedan en tu PC. En <a href="/privacidad">Privacidad</a> está cada empresa que recibe algo, y qué.'),
    ])}
  </section>

  <section class="seccion">
    <h2 class="titulo">Qué le podés pedir</h2>
    {funciones([
        ("Programar", "«Haceme una página para mi feria» o «arreglame este error». La ves andando al lado y pedís los cambios."),
        ("Diseñar", "«Un afiche para la feria de ciencias, sábado 14». Elegís entre nueve opciones y lo terminás a mano."),
        ("Navegar por vos", "«Fijate cuánto sale un rollo de PLA». Busca a la vista y te cuenta."),
        ("Acordarse", "«Agendame para hoy a las 3 mirar el mail» o «todos los días a las 10, tomar agua»."),
        ("Vigilar", "«Avisame si se cae mi página». Corre en nuestro servidor y te avisa al celular."),
        ("Estudiar", "«Explicame la fotosíntesis fácil», «tomame una prueba» o «quiero repasar» tus tarjetas."),
    ])}
  </section>

  <section class="seccion">
    <h2 class="titulo">Preguntas</h2>
    {preguntas([
        ("¿Timai es uruguayo?", "Sí. Lo hacemos uruguayos en Uruguay, bajo el nombre Timai Tec. Para pensar las respuestas, Timai usa modelos de IA que corren en servicios de otras empresas; en Privacidad están todas nombradas."),
        ("¿Qué diferencia hay entre un chat y un agente de IA?", "El chat te explica cómo se hace. El agente lo hace con vos: trabaja por pasos, usa herramientas y revisa el resultado."),
        ("¿Es gratis?", "Sí, durante la beta, con un tope de mensajes por día."),
        ("¿Dónde funciona?", "En PC con Windows 10 u 11, y en el celular desde el navegador con la misma cuenta."),
        ("¿Se equivoca?", "Puede pasar, como con cualquier IA. Revisá los datos importantes antes de usarlos."),
        ("¿Sirve fuera de Uruguay?", "Sí. Anda en cualquier país; en Argentina se va a sentir como en casa."),
    ])}
  </section>"""
    pagina("agente", "Timai, el agente de IA uruguayo: qué es y qué hace", "Qué es Timai: un agente de inteligencia artificial desarrollado en Uruguay por uruguayos, totalmente rioplatense. Programa, diseña, navega y te recuerda las cosas.",
           cuerpo, "", "img/app-pagina.webp", extra_head=datos_para_buscadores(ORGANIZACION, APLICACION))


def programar():
    cuerpo = portada_producto(
        "Programar con Timai", "Un agente de IA para programar, en rioplatense.",
        "Le contás qué querés hacer, como se lo contarías a un amigo que sabe. Timai escribe el código, te muestra cada cambio y lo probás al lado.",
        "img/app-codigo.webp", "Código, en Timai Desktop: la página de un café probándose al lado", "Beta gratis",
        '<div class="acciones"><a class="boton principal" href="/desktop">Ver Timai Desktop</a><a class="boton" href="/aprender">Estoy aprendiendo</a></div>')
    cuerpo += f"""
  <section class="seccion">
    <h2 class="titulo">Cómo trabaja</h2>
    {funciones([
        ("1. Elegís la carpeta", "Timai trabaja solo adentro de la carpeta que le das. También podés empezar de un proyecto que ya anda."),
        ("2. Pedís", "«Agregale un botón para cambiar el tema» o «no carga la lista, fijate por qué»."),
        ("3. Mirás los cambios", "Ves qué renglones agrega y cuáles saca, archivo por archivo, antes de aceptar."),
        ("4. Probás al lado", "La página se abre en la misma ventana. Si algo no te gusta, volvés atrás."),
    ])}
  </section>

  <section class="seccion">
    <h2 class="titulo">Para qué sirve, y para qué no</h2>
    <div class="dos-col">
      <div>
        <h3>Anda muy bien para</h3>
        <ul class="lista-check">
          <li>Páginas web, juegos chicos y herramientas para tu negocio o tu clase.</li>
          <li>Entender un código que no escribiste.</li>
          <li>Encontrar por qué falla algo y arreglarlo.</li>
          <li>Probar programas en JavaScript ahí mismo, aislados de tu PC.</li>
        </ul>
      </div>
      <div>
        <h3>Todavía no le pidas</h3>
        <ul class="lista-check">
          <li>Un sistema enorme de una sola vez: andá por partes.</li>
          <li>Que corra Python u otros lenguajes adentro de la app: los escribe, pero los corrés vos.</li>
          <li>Que decida solo en algo delicado, como pagos o datos de personas. Eso lo tiene que revisar alguien que sepa.</li>
        </ul>
      </div>
    </div>
  </section>

  <section class="seccion">
    <h2 class="titulo">Cinco pedidos para copiar</h2>
    {funciones([
        ("Una página", "«Haceme una página para una panadería de barrio, con horarios, un menú de seis productos y un botón de WhatsApp»."),
        ("Un juego", "«Haceme un juego de memoria con ocho pares, que cuente los intentos»."),
        ("Un arreglo", "«Me sale este error: (lo pegás). Explicame qué significa y arreglalo»."),
        ("Una explicación", "«Explicame este archivo renglón por renglón, como si recién empezara»."),
        ("Un repaso", "«Revisá este código y decime tres cosas para mejorar, de la más a la menos importante»."),
    ])}
  </section>

  <section class="seccion">
    <h2 class="titulo">Preguntas</h2>
    {preguntas([
        ("¿Tengo que saber programar?", 'No. Podés pedir y probar. Si querés entender lo que hace, <a href="/aprender">empezá por acá</a>.'),
        ("¿Quién ve mi código?", "Los archivos quedan en tu PC. Las partes que hacen falta para tu pedido pasan por la IA que contesta; en Privacidad decimos cuál es."),
        ("¿Puedo usar mi propia clave de IA?", "Sí: de Google Gemini o Groq, o un modelo que corra en tu PC."),
    ])}
  </section>"""
    pagina("programar", "Agente de IA para programar en español, hecho en Uruguay — Timai", "Programá con un agente de IA que habla rioplatense: escribe el código, te muestra cada cambio y lo probás al lado. Hecho en Uruguay y gratis durante la beta.",
           cuerpo, "", "img/app-codigo.webp", extra_head=datos_para_buscadores(ORGANIZACION, APLICACION))


def aprender():
    def codigo(t):
        return '<pre class="codigo"><code>' + t.replace("&", "&amp;").replace("<", "&lt;") + "</code></pre>"
    cuerpo = f"""  <article class="legal guia">
    <h1>Aprender a programar desde cero, explicado en rioplatense</h1>
    <p>Programar es darle instrucciones a la compu, en orden y sin vueltas. Con las cinco ideas de esta página ya podés hacer tu primer programa.
    Usamos JavaScript, porque anda en cualquier navegador y no tenés que instalar nada.</p>
    <p class="nota">Para probar los ejemplos: en la computadora, abrí el navegador, apretá F12, entrá a «Consola», escribilos y dale Enter. O pegalos en Timai y tocá «Correr».</p>

    <h2>1. Mostrar algo</h2>
    {codigo('console.log("Hola");')}
    <p>«console.log» es la forma de decirle a la compu «mostrame esto». Lo que va entre comillas es un texto y sale tal cual.</p>

    <h2>2. Guardar un dato: las variables</h2>
    {codigo('let nombre = "Ana";' + chr(10) + 'let edad = 12;' + chr(10) + 'console.log(nombre + " tiene " + edad + " años");')}
    <p>Una variable es una caja con nombre. Guardás algo adentro y después la llamás por el nombre. Si la edad cambia, escribís <b>edad = 13</b> y listo.</p>

    <h2>3. Decidir: si pasa esto, hacé aquello</h2>
    {codigo('let hora = 22;' + chr(10) + 'if (hora >= 21) {' + chr(10) + '  console.log("A dormir");' + chr(10) + '} else {' + chr(10) + '  console.log("Todavía no");' + chr(10) + '}')}
    <p>«if» quiere decir «si» y «else», «si no». Entre paréntesis va la pregunta; entre llaves, lo que hace en cada caso. «&gt;=» es «mayor o igual».</p>

    <h2>4. Repetir: los bucles</h2>
    {codigo('for (let i = 1; i <= 5; i++) {' + chr(10) + '  console.log("Vuelta " + i);' + chr(10) + '}')}
    <p>Se lee así: «arrancá en 1; mientras sea menor o igual a 5, seguí; y después de cada vuelta, sumá uno». Cuidado: si el final no llega nunca, el programa se cuelga.</p>

    <h2>5. Guardar una receta: las funciones</h2>
    {codigo('function saludar(quien) {' + chr(10) + '  return "Bo, " + quien + ", ¿todo bien?";' + chr(10) + '}' + chr(10) + 'console.log(saludar("Ana"));' + chr(10) + 'console.log(saludar("Tincho"));')}
    <p>Una función es una receta que escribís una vez y usás cuando querés. «quien» es el ingrediente que cambia.</p>

    <h2>Tu primer programa de verdad</h2>
    <p>Juntamos todo: adiviná el número. Copialo entero.</p>
    {codigo('let secreto = Math.floor(Math.random() * 10) + 1;' + chr(10) + 'let intentos = 0;' + chr(10) + 'let numero = 0;' + chr(10) + chr(10) + 'while (numero !== secreto && intentos < 5) {' + chr(10) + '  numero = Number(prompt("Decime un número del 1 al 10"));' + chr(10) + '  intentos = intentos + 1;' + chr(10) + '  if (numero < secreto) alert("Más alto");' + chr(10) + '  if (numero > secreto) alert("Más bajo");' + chr(10) + '}' + chr(10) + chr(10) + 'if (numero === secreto) {' + chr(10) + '  alert("¡Le pegaste en " + intentos + " intentos!");' + chr(10) + '} else {' + chr(10) + '  alert("Era el " + secreto);' + chr(10) + '}')}
    <p>Este usa ventanitas para preguntar, así que probalo en la consola del navegador. La primera vez te puede frenar el pegado: es una protección, porque en la consola solo se pega código que uno entiende. Leelo antes, renglón por renglón. Después cambialo: que sea del 1 al 100, que dé más intentos, que diga otra cosa al perder. Cambiar algo que anda es la mejor forma de aprender.</p>

    <h2>Cuando no anda</h2>
    <ul>
      <li><b>Leé el error.</b> Está en inglés, pero casi siempre dice el renglón.</li>
      <li><b>«is not defined»:</b> usaste un nombre que no existe. Fijate las mayúsculas: <b>Nombre</b> y <b>nombre</b> son distintos.</li>
      <li><b>«Unexpected token»:</b> falta o sobra una llave, un paréntesis o una comilla.</li>
      <li><b>Deshacé lo último</b> que cambiaste y volvé a probar de a un pedacito.</li>
    </ul>

    <h2>Cómo usar una IA para aprender, y no para copiar</h2>
    <ul>
      <li>Probá vos primero, aunque salga mal.</li>
      <li>Pedile una pista antes que la respuesta: «no me lo resuelvas, decime qué estoy mirando mal».</li>
      <li>Cuando te pase código, pedile que te explique el renglón que no entendés.</li>
      <li>Escribilo de nuevo sin mirar. Si te sale, lo aprendiste.</li>
    </ul>

    <p><a href="/programar">Timai, el agente de IA hecho en Uruguay</a>, te puede acompañar en todo esto, hablando como hablás vos.</p>
  </article>"""
    pagina("aprender", "Aprender a programar desde cero, en español rioplatense", "Guía gratis para aprender a programar desde cero, en rioplatense: variables, if, bucles y funciones con ejemplos en JavaScript que podés probar en el navegador.", cuerpo)


def ia_para_pc():
    dudas = [
        ("¿Hay una IA gratis en español para Windows?", "Sí, hay varias. Timai es una de ellas: se baja de Microsoft Store, habla rioplatense y es gratis durante la beta, con un tope de mensajes por día."),
        ("¿Necesito una computadora potente?", "Si la IA piensa por internet, no: alcanza con una PC común con Windows 10 u 11. Para correr un modelo entero adentro de tu PC sí conviene tener bastante memoria."),
        ("¿Una IA puede manejar mi computadora?", "Algunas sí. Fijate que muestre cada paso, que pregunte antes de mandar, comprar o borrar, y que la puedas frenar. No le des claves ni datos del banco."),
        ("¿Qué quiere decir Timai?", "Es el nombre de nuestro agente de IA, hecho en Uruguay por Timai Tec. También lo vas a ver escrito TimAI o Timai Tec."),
    ]
    cuerpo = f"""
  <article class="legal guia">
    <h1>IA para tu PC: cómo elegir una y qué pedirle</h1>
    <p>Una inteligencia artificial en la computadora sirve para bastante más que contestar preguntas. Esta guía te dice qué mirar antes de instalar una, qué pedirle el primer día y qué cosas conviene no darle nunca.</p>

    <h2>Chat, asistente o agente: no es lo mismo</h2>
    <ul>
      <li><b>Un chat</b> te contesta con texto. Vos copiás, pegás y hacés el resto.</li>
      <li><b>Un asistente</b> además cumple órdenes sueltas: pone una alarma o abre un programa.</li>
      <li><b>Un agente de IA</b> hace trabajos de varios pasos: busca, compara, escribe y revisa. Tiene que mostrarte lo que va haciendo.</li>
    </ul>

    <h2>Cinco cosas para mirar antes de instalar</h2>
    <ol>
      <li><b>De dónde se baja.</b> Mejor de Microsoft Store o de la página de quien la hace. Nunca de un enlace que te mandaron.</li>
      <li><b>Qué hace con tus datos.</b> Tiene que decir qué queda en tu PC, qué sale y a qué empresas va.</li>
      <li><b>Si pregunta antes.</b> Mandar un mensaje, comprar o borrar son cosas que tenés que aprobar vos.</li>
      <li><b>Cómo te habla.</b> Si tenés que pensar cómo escribirle, la vas a dejar de usar.</li>
      <li><b>Qué cuesta de verdad.</b> Fijate el tope de la versión gratis y si te pide la tarjeta.</li>
    </ol>

    <h2>Diez pedidos para el primer día</h2>
    <ul>
      <li>«Explicame este texto como si no supiera nada del tema.»</li>
      <li>«Tomame una prueba de historia, de a una pregunta.»</li>
      <li>«Escribime un mensaje para reclamar, corto y sin pelear.»</li>
      <li>«Haceme una página para mi feria, con precios y WhatsApp.»</li>
      <li>«¿Por qué no anda este código?»</li>
      <li>«Recordame mañana a las 3 llamar al dentista.»</li>
      <li>«Buscá cuánto sale un rollo de PLA y compará tres lugares.»</li>
      <li>«Un afiche para la rifa del sábado.»</li>
      <li>«¿Cuánto es el 22% de 1.850?»</li>
      <li>«Subí el volumen» o «abrí el Bloc de notas y escribí esta lista.»</li>
    </ul>

    <h2>Lo que no conviene darle a ninguna IA</h2>
    <ul>
      <li>Contraseñas, códigos que te llegan por mensaje, tarjetas o documentos.</li>
      <li>Datos o fotos de otras personas sin su permiso.</li>
      <li>La última palabra en salud, plata o temas legales. Puede equivocarse con mucha seguridad: revisá lo importante.</li>
    </ul>

    <h2>Cómo lo hace Timai</h2>
    <p><a href="/agente">Timai es un agente de IA hecho en Uruguay</a>, y esta guía la escribimos nosotros, así que tomalo como lo que es: nuestra propuesta. Habla rioplatense, vive en una paleta chiquita que queda en la pantalla, <a href="/programar">programa</a>, diseña y navega con vos. Tus charlas quedan en tu PC y en <a href="/privacidad">Privacidad</a> está nombrada cada empresa que recibe algo.</p>
    <p><a class="boton principal" href="{TIENDA}" target="_blank" rel="noopener">Bajar Timai gratis de Microsoft Store</a></p>

    <h2>Preguntas</h2>
    {preguntas(dudas)}
  </article>"""
    pagina("ia-para-pc", "IA para PC en español: cómo elegir una y qué pedirle", "Guía simple para usar inteligencia artificial en tu PC con Windows, en español y gratis: qué mirar antes de instalar, diez pedidos para empezar y qué datos no darle.",
           cuerpo, "", "img/app-pagina.webp", extra_head=datos_para_buscadores(ORGANIZACION, {"@type": "Article", "headline": "IA para tu PC: cómo elegir una y qué pedirle", "inLanguage": "es-UY", "datePublished": "2026-12-30", "image": f"{SITIO}/img/app-pagina.webp",
                                                                              "mainEntityOfPage": f"{SITIO}/ia-para-pc", "author": {"@id": f"{SITIO}/#timai"}, "publisher": {"@id": f"{SITIO}/#timai"}},
                                                                             {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": p, "acceptedAnswer": {"@type": "Answer", "text": r}} for p, r in dudas]}))


# ---------------------------------------------------------------- herramientas gratis: se usan sin cuenta ni instalar nada
GRATIS = [("caja", "Tu caja en el celular", "Tocás lo que vendiste y lleva las ventas, los gastos y el fiado. Anda sin internet."),
    # (dirección, nombre, qué hace)
    ("tarjetas-para-estudiar", "Tarjetas para estudiar", "Pegás tu lista de preguntas y respuestas, repasás, te ponés a prueba y se las pasás a tus compañeros."),
    ("qr-wifi", "Cartel con el QR del wifi", "Tus clientes o tus visitas apuntan con la cámara y se conectan, sin dictar la clave."),
    ("carteles", "Carteles para tu negocio", "Cerrado por vacaciones, horarios, ofertas y formas de pago. En A4, listos para imprimir."),
    ("curriculum", "Currículum en PDF", "Lo completás, ves cómo queda y lo bajás. También si nunca trabajaste."),
    ("precio-de-venta", "¿Cuánto cobro?", "Ponés lo que gastaste y tu tiempo, y te dice a qué precio venderlo para que te quede ganancia."),
    ("dividir-gastos", "Dividir los gastos", "El asado, el viaje o el regalo: quién le paga cuánto a quién, con pocos pagos."),
    ("calculadora-iva", "Calculadora de IVA", "Le sacás o le sumás el IVA a un precio, al 22 % o al 10 %."),
    ("calculadora-aguinaldo", "Calculadora de aguinaldo", "Ponés lo que cobraste cada mes y te dice cuánto te toca en junio o en diciembre."),
    ("llavero-con-nombre", "Llavero 3D con tu nombre", "Escribís el nombre, lo girás en la pantalla y bajás el archivo para imprimir."),
]


def lista_gratis(menos=""):
    return '<div class="g-lista">' + "".join(f'<a href="/{u}"><b>{n}</b><span>{q}</span></a>' for u, n, q in GRATIS if u != menos) + "</div>"


def gratis(nombre, titulo, descripcion, herramienta, pasos, dudas, cierre):
    """Una página de herramienta: primero se usa, después se explica."""
    app = {"@type": "WebApplication", "name": next(n for u, n, _ in GRATIS if u == nombre), "url": f"{SITIO}/{nombre}", "description": descripcion, "inLanguage": "es-UY", "applicationCategory": "UtilitiesApplication",
           "operatingSystem": "Cualquiera con navegador", "offers": {"@type": "Offer", "price": "0", "priceCurrency": "UYU"}, "publisher": {"@id": f"{SITIO}/#timai"}}
    faq = {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in dudas]}
    cuerpo = f"""{herramienta}
  <section class="seccion">
    <h2 class="titulo">Cómo se usa</h2>
    {funciones(pasos)}
  </section>

  <section class="seccion">
    <h2 class="titulo">Preguntas</h2>
    {preguntas(dudas)}
  </section>

  <section class="seccion">
    <h2 class="titulo">{cierre[0]}</h2>
    <p class="bajada">{cierre[1]}</p>
    <div class="acciones"><a class="boton principal" href="{TIENDA}" target="_blank" rel="noopener">Instalar Timai gratis</a><a class="boton" href="/desktop">Ver qué hace</a></div>
  </section>

  <section class="seccion">
    <h2 class="titulo">Más herramientas gratis</h2>
    {lista_gratis(nombre)}
  </section>"""
    pagina(nombre, titulo, descripcion, cuerpo, imagen=f"img/gratis-{nombre}.jpg", extra_head=datos_para_buscadores(ORGANIZACION, app, faq))


def hoja_cartel(tipo, titulo, bajada):
    return f"""  <section class="seccion">
    <h1 class="titulo">{titulo}</h1>
    <p class="bajada">{bajada}</p>
    <div class="g" data-gratis="{tipo}">
      <div class="g-elegir" role="group" aria-label="Elegí el cartel"></div>
      <div class="g-caja"><div class="g-datos"></div></div>
      <div class="g-caja g-fija">
        <div class="g-vista"><canvas width="1240" height="1754" role="img"></canvas></div>
        <div class="acciones"><button type="button" class="boton principal g-imprimir">Imprimir</button><button type="button" class="boton g-bajar">Bajar la imagen</button></div>
        <p class="g-aviso" role="status"></p>
      </div>
    </div>
  </section>
"""


def herramientas_gratis():
    for n in ("placas.js", "qr.js", "cartel.js", "enlacetarjetas.js", "curriculum.js", "curriculum.css"):   # el mismo dibujo que en la app
        (WEB / n).write_bytes((WEB.parent / "escritorio" / "timai_print" / "web" / n).read_bytes())
    sin_cuenta = ("¿Tengo que registrarme o pagar?", "No. Se usa en esta página, sin cuenta y sin pagar.")
    gratis("qr-wifi", "QR del wifi gratis: hacé el cartel e imprimilo | Timai", "Escribí el nombre de tu red y la clave, y te queda un cartel A4 con el código QR para conectarse al wifi. Gratis, sin registrarte y sin que la clave salga de tu dispositivo.",
           hoja_cartel("wifi", "El QR de tu wifi, en un cartel", "Lo pegás en el local o en tu casa. Apuntan con la cámara y se conectan. La clave no sale de esta página."),
           [("Escribí tu red", "El nombre tal cual lo muestra el celular, y la clave si tiene."), ("Elegí cómo queda", "Con la clave escrita o solo el código, parado o acostado, en blanco para gastar menos tinta."), ("Imprimilo y probalo", "Antes de pegarlo, conectate vos con el código. Así sabés que la clave está bien escrita.")],
           [("¿Alguien ve mi clave?", "Nosotros no: el código se dibuja en tu navegador y la clave no se manda a ningún servidor. Quien vea o escanee el cartel sí puede conocerla, así que conviene usar una red para visitas."),
            ("¿Funciona en cualquier celular?", "En la mayoría de los iPhone y Android actuales alcanza con abrir la cámara. En algunos más viejos hace falta una aplicación para leer códigos."),
            ("¿El código vence?", "No. Sirve mientras no cambies el nombre de la red ni la clave. Si cambiás algo, hacé otro."), sin_cuenta],
           ("¿Tenés un negocio?", "Timai Desktop también hace el QR de tu WhatsApp, tus publicaciones con precio y las cuentas del día. Le escribís como hablás."))
    gratis("carteles", "Carteles para negocios gratis, para imprimir en A4 | Timai", "Hacé un cartel de cerrado por vacaciones, horarios, oferta, formas de pago o se busca ayudante. Escribís, elegís el color y lo imprimís en A4. Gratis y sin registrarte.",
           hoja_cartel("cartel", "Carteles para tu negocio", "Elegís uno, cambiás el texto y lo imprimís. Las letras se acomodan solas para que entre todo."),
           [("Elegí el cartel", "Vacaciones, ya vuelvo, horarios, oferta, formas de pago, lo que hay hoy, se busca o uno tuyo."), ("Cambiá el texto", "Lo ves al lado mientras escribís, con el nombre de tu local si querés."), ("Imprimí o bajalo", "Sale en una hoja A4. También podés bajar la imagen y mandarla por WhatsApp.")],
           [("¿Cómo lo guardo en PDF?", "Tocá Imprimir y, donde se elige la impresora, poné «Guardar como PDF»."), ("¿Sale con marca?", "Abajo dice chiquito «Hecho gratis en timaitec.com». Si no lo querés, sacá el tilde y desaparece."), ("¿Puedo usarlo desde el celular?", "Sí. Bajá la imagen y mandala a la impresora o a donde te impriman."), sin_cuenta],
           ("Pedíselo a Timai", "En la app escribís «haceme un cartel de cerrado hasta el 10 de enero» y ya está armado. También lleva las cuentas, hace recibos y prepara lo que publicás."))
    tarjetas = """  <section class="seccion">
    <h1 class="titulo">Tarjetas para estudiar</h1>
    <p class="bajada">Pegás tu lista de preguntas y respuestas y te toma la lección. Se las podés pasar a tus compañeros con un enlace.</p>
    <div class="g" data-tarjetas>
      <div class="g-elegir" role="group" aria-label="Empezar con un ejemplo"></div>
      <div class="g-caja"><div class="g-datos"></div></div>
      <div class="g-caja g-fija">
        <div class="t-escena"></div>
        <div class="acciones t-abajo"><button type="button" class="boton t-compartir">Compartir</button><button type="button" class="boton g-imprimir">Imprimir</button></div>
        <p class="g-aviso" role="status"></p>
      </div>
    </div>
  </section>
"""
    gratis("tarjetas-para-estudiar", "Tarjetas para estudiar gratis: hacelas, repasá y compartilas | Timai", "Hacé tarjetas de estudio (flashcards) pegando una lista. Repasá, ponete a prueba con opciones, imprimilas para recortar o compartilas con un enlace. Gratis y sin registrarte.", tarjetas,
           [("Pegá tu lista", "«perro = dog», «1811: Batalla de Las Piedras» o una pregunta con la respuesta abajo. También sirven dos columnas de una planilla."), ("Repasá", "Pensás la respuesta, das vuelta la tarjeta y decís si la sabías. Las que no, vuelven enseguida."), ("Compartilas", "El enlace lleva las tarjetas adentro. Lo mandás al grupo de la clase y cada uno las abre en su celular.")],
           [("¿Dónde quedan guardadas?", "En este navegador, para que las encuentres al volver. No las mandamos a ningún servidor. Con «Vacío» se borran."), ("¿Quién ve lo que comparto?", "Quien tenga el enlace, porque las tarjetas viajan adentro. No pongas datos personales."),
            ("¿Cómo las imprimo?", "Tocá Imprimir: cada renglón trae la pregunta y la respuesta juntas. Lo cortás, lo doblás al medio y queda la tarjeta."), ("¿Cuántas entran?", "Hasta 200 por lista. Si son muchas, el enlace puede quedar demasiado largo: ahí conviene separarlas por tema."), sin_cuenta],
           ("Que las tarjetas las haga Timai", "En Timai Desktop le decís qué tenés que estudiar, o le pegás tus apuntes, y te las arma. Además se acuerda de cuáles te cuestan y te las vuelve a tomar justo antes de que te las olvides."))
    calculo = """  <section class="seccion">
    <h1 class="titulo">¿Cuánto cobro por lo que hago?</h1>
    <p class="bajada">Poné lo que gastaste y el tiempo que te lleva. Te dice a qué precio venderlo para que te quede ganancia.</p>
    <div class="g" data-gratis="precio">
      <div class="g-caja">
        <h2>Lo que usaste</h2>
        <div class="g-filas"></div>
        <div class="acciones"><button type="button" class="boton g-sumar">Sumar otro</button><button type="button" class="boton g-vaciar">Empezar de cero</button></div>
        <h2>Lo demás</h2>
        <div class="g-numeros"></div>
        <p class="nota">Lo que ves es un ejemplo: cambialo por lo tuyo. «Traía» y «Usaste» van en la misma medida: gramos con gramos, metros con metros.</p>
      </div>
      <div class="g-caja g-fija">
        <h2>Cobralo a</h2>
        <output class="g-precio">—</output>
        <dl class="g-detalle"></dl>
        <div class="acciones"><button type="button" class="boton principal g-copiar">Copiar el resultado</button></div>
        <p class="g-aviso" role="status"></p>
        <p class="nota">Está redondeado para arriba. No incluye impuestos.</p>
      </div>
    </div>
  </section>
"""
    gratis("precio-de-venta", "Calculadora de precio de venta: cuánto cobrar | Timai", "Calculá a cuánto vender tortas, artesanías o cualquier cosa que hagas: materiales, horas de trabajo, ganancia y comisión. Gratis, sin planillas y sin registrarte.", calculo,
           [("Cargá los materiales", "Cuánto pagaste el paquete, cuánto traía y cuánto usaste. La parte que corresponde la saca sola."), ("Sumá tu tiempo", "Tus horas también son un gasto. Si no las contás, estás trabajando gratis."), ("Elegí la ganancia", "Es lo que queda después de cubrir todo. Movela hasta que el precio te cierre.")],
           [("¿Qué cuenta hace?", "Suma materiales, trabajo y otros gastos, y lo divide por las unidades. A eso le agrega la ganancia que elegiste y, si hay comisión, sube el precio para que la comisión no se la coma."),
            ("¿Qué ganancia conviene poner?", "Depende de lo que vendas y de cuánto cobran cerca tuyo. Probá con dos o tres porcentajes y compará con esos precios."),
            ("¿Por qué la comisión no se suma y listo?", "Porque se cobra sobre el precio final. Con 10 % de comisión, sumarle 10 % al costo no alcanza para cubrirla."),
            ("¿Incluye los impuestos?", "No. Si facturás, preguntale a tu contador cuánto tenés que sumar."), sin_cuenta],
           ("Que la cuenta se haga sola", "En Timai Desktop escribís «vendí 3 tortas a 900» y queda anotado. Después le preguntás cuánto ganaste en el mes. Las cuentas quedan en tu PC."))
    resultado = lambda nota: f"""
      <div class="g-caja g-fija">
        <h2 class="g-que">Resultado</h2>
        <output class="g-precio g-largo">—</output>
        <dl class="g-detalle"></dl>
        <div class="acciones"><button type="button" class="boton principal g-copiar">Copiar el resultado</button></div>
        <p class="g-aviso" role="status"></p>
        <p class="nota">{nota}</p>
      </div>
    </div>
  </section>
"""
    gratis("dividir-gastos", "Dividir gastos entre amigos: quién le paga a quién | Timai", "Ponés quién gastó cuánto en el asado, el viaje o el regalo y te dice cuánto le toca a cada uno y quién le paga a quién. Gratis, sin cuenta ni app.", """  <section class="seccion">
    <h1 class="titulo">Dividir los gastos</h1>
    <p class="bajada">Poné cuánto gastó cada uno y te dice quién le paga a quién. Sin registrarse y sin que nadie baje nada.</p>
    <div class="g" data-gratis="repartir">
      <div class="g-caja">
        <h2>¿Quién puso cuánto?</h2>
        <div class="g-filas"></div>
        <div class="acciones"><button type="button" class="boton g-sumar">Sumar otra persona</button><button type="button" class="boton g-vaciar">Empezar de cero</button></div>
        <p class="nota">Lo que ves es un ejemplo: cambialo por lo de ustedes. El que no puso nada va con 0.</p>
      </div>""" + resultado("Copiá el resultado y pegalo en el grupo de WhatsApp."),
           [("Anotá a todos", "También a los que no pusieron plata: ellos son los que después pagan."), ("Poné lo que gastó cada uno", "Si alguien compró varias cosas, sumalas."), ("Pasalo al grupo", "Copiás el resultado y cada uno ve a quién le tiene que pagar.")],
           [("¿Cómo hace la cuenta?", "Suma todo lo que gastaron y lo divide entre todos. El que puso de menos le paga al que puso de más, juntando los pagos para que haya que hacer pocos."),
            ("¿Y si alguien no comió o no tomó?", "Sacá esa parte del gasto y repartila aparte entre los que sí. Por ejemplo, primero la comida entre todos y después la bebida entre los que tomaron."),
            ("¿Por qué a veces hay un centésimo de diferencia?", "Porque hay totales que no se pueden dividir justo. Ese centésimo queda del lado del que más puso."), sin_cuenta],
           ("Preguntáselo escribiendo", "En Timai Desktop escribís «Ana puso 1.200, Juan 800 y Pedro nada, ¿cómo quedamos?» y te contesta al instante."))
    gratis("curriculum", "Hacer un currículum gratis en PDF, sin registrarte | Timai", "Hacé tu currículum en español, mirá cómo queda y bajalo en PDF. Con ayuda si es tu primer trabajo. Gratis, sin cuenta, sin marca y sin mandar tus datos.", """  <section class="seccion">
    <h1 class="titulo">Hacé tu currículum</h1>
    <p class="bajada">Completás tus datos, ves cómo queda y lo bajás en PDF. Sin registrarte, sin marca y sin que tus datos salgan de esta página.</p>
    <div id="cv" style="--cv-arriba:92px"></div>
  </section>""",
           [("Completá lo tuyo", "Con el nombre, un teléfono y lo que sabés hacer ya podés empezar. Lo demás es opcional."), ("Elegí cómo se ve", "Con una franja de color o más simple, en cinco colores."), ("Bajalo en PDF", "Sirve para mandar por correo o WhatsApp, o para imprimir en A4.")],
           [("Nunca trabajé, ¿qué pongo?", "Marcá «Nunca trabajé» y contá otras cosas que hiciste: ayudar en un negocio de la familia, cuidar niños, un proyecto del liceo o un voluntariado. También suman los cursos y lo que sabés hacer."),
            ("¿Quién ve mis datos?", "Nosotros no. El currículum se arma en tu navegador y no se manda a ningún servidor. Queda guardado en este aparato para que lo sigas después; si la computadora no es tuya, tocá «Empezar de cero» al terminar."),
            ("¿Tengo que poner foto?", "No hace falta, salvo que te la pidan. Tampoco pongas la cédula ni tu dirección completa: con el barrio alcanza."),
            ("¿Cuántas hojas conviene?", "Una. Quien elige suele leer muchos, así que dejá lo que tenga que ver con ese trabajo."), sin_cuenta],
           ("Preparate para la entrevista", "En Timai Desktop escribís «haceme preguntas de una entrevista para cajero» y practicás respondiendo."))
    gratis("calculadora-iva", "Calculadora de IVA Uruguay: sacar o sumar 22 % y 10 % | Timai", "Sacale el IVA a un precio o sumáselo, con la tasa básica del 22 % o la mínima del 10 %. Ves el precio sin IVA, el impuesto y el total. Gratis y sin registrarte.", """  <section class="seccion">
    <h1 class="titulo">Calculadora de IVA</h1>
    <p class="bajada">Poné un precio y te separa el IVA, o se lo suma. Con las tasas de Uruguay.</p>
    <div class="g" data-gratis="iva">
      <div class="g-caja">
        <h2>El precio</h2>
        <div class="g-elegir g-modo" role="group" aria-label="El precio que ponés"></div>
        <div class="g-datos"></div>
        <h2>La tasa</h2>
        <div class="g-elegir g-tasa" role="group" aria-label="Tasa de IVA"></div>
      </div>""" + resultado("Es una ayuda para hacer la cuenta. Si no sabés qué tasa lleva lo que vendés, preguntale a tu contador o a la DGI."),
           [("Decí si ya tiene IVA", "Si es el precio que paga el cliente, casi siempre ya lo tiene. Si te pasaron «más IVA», no."), ("Escribí el precio", "La cuenta se hace mientras escribís."), ("Elegí la tasa", "22 % es la básica y va en la mayoría de las cosas. 10 % es la mínima.")],
           [("¿Cómo se saca el IVA de un precio?", "Se divide el precio entre 1,22 si la tasa es 22 %, o entre 1,10 si es 10 %. Por ejemplo, 1.220 pesos con IVA son 1.000 sin IVA y 220 de impuesto."),
            ("¿Por qué no alcanza con restarle el 22 %?", "Porque el 22 % se calcula sobre el precio sin IVA, que es más chico. Si a 1.220 le restás el 22 % te da 951,60, y está mal: son 1.000."),
            ("¿Qué lleva 10 %?", "Una lista cerrada, que incluye alimentos básicos y medicamentos. También hay cosas exentas, que no llevan IVA. Para tu caso, confirmalo con la DGI o con tu contador."), sin_cuenta],
           ("Las cuentas de tu negocio, hablando", "En Timai Desktop escribís «vendí 3 tortas a 900» y queda anotado. Después le preguntás cuánto ganaste en el mes. Las cuentas quedan en tu PC."))
    gratis("calculadora-aguinaldo", "Calculadora de aguinaldo Uruguay: junio y diciembre | Timai", "Calculá tu medio aguinaldo de junio o de diciembre en Uruguay: ponés lo que cobraste cada mes y sale solo. Gratis, sin registrarte y sin mandar tus datos.", """  <section class="seccion">
    <h1 class="titulo">Calculadora de aguinaldo</h1>
    <p class="bajada">Poné lo que cobraste y te dice cuánto te corresponde. Tu sueldo no sale de tu navegador.</p>
    <div class="g" data-gratis="aguinaldo">
      <div class="g-caja">
        <h2>¿Cuál?</h2>
        <div class="g-elegir g-cual" role="group" aria-label="Qué aguinaldo"></div>
        <div class="g-datos"></div>
        <h2>Si algún mes fue distinto, cambialo</h2>
        <div class="g-numeros"></div>
        <p class="nota">Si un mes no trabajaste, poné 0.</p>
      </div>""" + resultado('Es el monto antes de los descuentos: en la mano vas a recibir menos. Es una ayuda para hacer la cuenta, no reemplaza tu recibo. La definición es la del <a href="https://www.gub.uy/ministerio-trabajo-seguridad-social/politicas-y-gestion/derecho-reglamentacion-laboral/derecho-laboral-uruguayo/sueldo-anual-complementario-aguinaldo" target="_blank" rel="noopener">Ministerio de Trabajo</a>.'),
           [("Elegí junio o diciembre", "El de junio cuenta de diciembre a mayo. El de diciembre, de junio a noviembre."), ("Poné tu sueldo", "El nominal, sin descuentos. Se copia a los seis meses."), ("Corregí los meses distintos", "Si un mes cobraste horas extra o comisiones, sumalas en ese mes.")],
           [("¿Cómo se calcula el aguinaldo en Uruguay?", "Es la doceava parte de lo que te pagaron en dinero. Se suma lo cobrado en el semestre y se divide entre 12. Con 40.000 pesos por mes son 240.000 en seis meses, y el medio aguinaldo da 20.000."),
            ("Empecé hace poco, ¿me corresponde?", "Sí, en proporción. Poné 0 en los meses que no trabajaste y sumá solo lo que cobraste."),
            ("¿Tiene descuentos?", "Sí, el aguinaldo tiene descuentos jubilatorios como el sueldo. Acá no los calculamos porque dependen de cada persona: fijate en tu recibo."),
            ("¿Cuándo se paga?", "La fecha la fija el gobierno cada año. Buscá la de este año en la página del Ministerio de Trabajo."), sin_cuenta],
           ("Preguntale lo que no entiendas", "En Timai Desktop escribís la duda como te salga y te la explica con ejemplos. También arma planillas, textos y páginas."))
    gratis("llavero-con-nombre", "Llavero 3D con tu nombre: diseñalo y bajalo gratis | Timai", "Escribí un nombre, mirá el llavero en 3D y bajá el archivo 3MF para imprimirlo en Bambu Studio, Orca o Cura. Gratis, en español y sin registrarte.",
           probar_3d("Un llavero con tu nombre", "Llavero con nombre|Cartel de escritorio", "h1"),
           [("Escribí el nombre", "Aparece en relieve sobre el llavero mientras lo escribís."), ("Movés las medidas", "Largo, ancho y grosor. Giralo con el mouse o con el dedo para verlo de todos lados."), ("Bajalo e imprimí", "Es un archivo 3MF, en milímetros. Lo abrís con el programa de tu impresora.")],
           [("¿Necesito una impresora 3D?", "Para tenerlo en la mano, sí. Si no tenés, podés bajar el archivo y llevarlo a un lugar que imprima."), ("¿Con qué programa se abre?", "Con Bambu Studio, OrcaSlicer, PrusaSlicer o Cura, que son gratis."), ("¿Puedo vender los que imprima?", "Sí, los llaveros que hagas con tu texto son tuyos. Tené cuidado con marcas y nombres registrados."), sin_cuenta],
           ("Pedile la pieza que necesites", "En Timai Desktop escribís «un soporte para el celular de 8 cm» y te arma la pieza. Después la estirás hasta que quede como querés."))
    cuerpo = f"""  <section class="seccion">
    <h1 class="titulo">Herramientas gratis</h1>
    <p class="bajada">Se usan acá mismo, sin cuenta y sin instalar nada. Lo que escribís no sale de tu navegador.</p>
    {lista_gratis()}
  </section>

  <section class="seccion">
    <h2 class="titulo">Todas juntas, y muchas más, en la app</h2>
    <p class="bajada">Timai Desktop se instala en Windows y le pedís las cosas escribiendo como hablás. Es gratis durante la beta.</p>
    <div class="acciones"><a class="boton principal" href="{TIENDA}" target="_blank" rel="noopener">Instalar gratis</a><a class="boton" href="/desktop">Ver todo lo que hace</a></div>
  </section>"""
    pagina("herramientas", "Herramientas gratis: dividir gastos, IVA, aguinaldo, carteles y estudiar | Timai", "Tu caja en el celular, dividir gastos, calculadoras de IVA, aguinaldo y precio de venta, carteles, QR del wifi y tarjetas para estudiar. Gratis, sin cuenta y sin instalar nada.", cuerpo, imagen="img/gratis-carteles.jpg")


def mapa():
    """robots.txt y sitemap.xml: por acá empieza Google."""
    (WEB / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {SITIO}/sitemap.xml\n", encoding="utf-8")
    (WEB / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                     + "".join(f"  <url><loc>{u}</loc></url>\n" for u in [*PAGINAS, f"{SITIO}/caja", f"{SITIO}/robot"] if not u.endswith("/cuenta")) + "</urlset>\n", encoding="utf-8")


if __name__ == "__main__":
    admin()
    conector()
    inicio(); tech(); glasses(); module(); desktop(); print_(); cam(); ecosistema(); demo(); ideas(); cuenta(); privacidad(); cookies()
    agente(); programar(); aprender(); ia_para_pc(); herramientas_gratis(); mapa()
