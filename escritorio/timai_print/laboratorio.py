"""El mapa del ecosistema: qué está listo, qué está en beta y qué sigue en el laboratorio.

Cada función del laboratorio ya tiene su lugar en la app. Para conectarla:
  1. Se termina la parte que falta (campo `falta`) en el servidor (relay/app/ia.py) o en la app.
  2. El servidor la anuncia en /api/funciones con su `id` en true.
  3. La app la muestra sola como «Conectada», sin publicar otra versión.
"""

# estado: "beta" (anda, se está puliendo) o "laboratorio" (la pantalla está, falta conectar el motor)
FUNCIONES = [
    {"id": "manos_libres", "nombre": "Manos libres", "estado": "beta", "icono": "mic",
     "que": "Decís «Timai…» y te contesta hablando, sin tocar nada.", "abrir": "chat"},
    {"id": "hablada", "nombre": "Charla hablada", "estado": "beta", "icono": "onda",
     "que": "Conversás de corrido con la carita. Se abre con el botón de las ondas, al lado del micrófono.", "abrir": "chat"},
    {"id": "impresora", "nombre": "Impresora 3D", "estado": "beta", "icono": "impresora",
     "que": "Cámara, progreso, filamentos e impresión para la Bambu Lab A1.", "abrir": "impresora"},
    {"id": "piezas", "nombre": "Piezas 3D", "estado": "beta", "icono": "cubo",
     "que": "Decís qué necesitás y Timai arma la pieza en 3D: la girás, le cambiás las medidas y la mandás a imprimir.", "abrir": "piezas"},
    {"id": "tareas", "nombre": "Tareas en el servidor", "estado": "beta", "icono": "reloj",
     "que": "Corren a su hora aunque la PC esté apagada, y te avisan al celular.", "abrir": "tareas"},
    {"id": "imagenes", "nombre": "Imágenes con IA", "estado": "beta", "icono": "imagen",
     "que": "Escribís lo que imaginás y Timai lo dibuja, listo para usar en Diseño.", "abrir": "imagenes"},
    {"id": "ia_nube", "nombre": "IA de Timai incluida", "estado": "laboratorio", "icono": "chispa",
     "que": "Charlar sin cargar ninguna clave: viene con tu cuenta.",
     "falta": "Que el administrador ponga la clave.", "abrir": "chat", "boton": "Abrir"},
    {"id": "modelo_propio", "nombre": "Modelo propio de Timai", "estado": "laboratorio", "icono": "cerebro",
     "que": "Una IA hecha por Timai Tec desde cero, que corre en tu PC sin internet. Todavía está aprendiendo a escribir.",
     "falta": "Que termine de entrenar.", "abrir": "modelo", "boton": "Ver cómo aprende"},
    {"id": "busqueda", "nombre": "Buscar con fuentes", "estado": "beta", "icono": "lupa",
     "que": "Timai lee páginas de internet y te contesta diciendo de dónde lo sacó.", "abrir": "chat"},
    {"id": "conectores", "nombre": "Conectores", "estado": "beta", "icono": "enchufe",
     "que": "Notion, Trello, Dropbox y muchos más, adentro de Timai.", "abrir": "conectores"},
    {"id": "terminal", "nombre": "Correr código", "estado": "beta", "icono": "terminal",
     "que": "Tocás «Correr» en un código de JavaScript y ves qué hace, aislado de tu PC. Si falla, Timai lo arregla.", "abrir": "chat"},
    {"id": "ventana_web", "nombre": "Navegador", "estado": "beta", "icono": "globo",
     "que": "Entrá a cualquier página con Timai al lado, y sacale colores e ideas para las tuyas.", "abrir": "navegador"},
    {"id": "navegador", "nombre": "Timai navega por vos", "estado": "beta", "icono": "senalar",
     "que": "Le pedís una búsqueda y la hace a la vista. Antes de mandar, comprar o aceptar algo, te pregunta.", "abrir": "navegador"},
    {"id": "memoria_compartida", "nombre": "Todo en el celular", "estado": "laboratorio", "icono": "celular",
     "que": "Tus charlas, proyectos y memoria también en el teléfono.",
     "falta": "Guardarlos cifrados en tu cuenta."},
    {"id": "robot", "nombre": "Robot que saca la pieza", "estado": "laboratorio", "icono": "robot",
     "que": "Cuando termina una impresión, un brazo la retira y sigue con la próxima.",
     "falta": "El brazo. El botón «¿La saco?» ya está listo."},
    {"id": "mac", "nombre": "Timai para Mac", "estado": "laboratorio", "icono": "monitor",
     "que": "La misma app en las compus de Apple.", "falta": "La cuenta de Apple y adaptar la ventana."},
]

DISPOSITIVOS = [
    {"id": "tech", "nombre": "Timai Tech", "que": "El compañero de escritorio con carita: te mira, te habla y te avisa.", "web": "/tech"},
    {"id": "glasses", "nombre": "Timai Glasses", "que": "Lentes inteligentes con Timai al oído.", "web": "/glasses"},
    {"id": "module", "nombre": "Timai Module", "que": "El cerebro chiquito que pasás de Tech a Glasses.", "web": "/module"},
    {"id": "cam", "nombre": "Timai Cam", "que": "Una cámara para mirar la impresora o tu casa.", "web": "/cam"},
    {"id": "plug", "nombre": "Timai Plug", "que": "Enchufe que prende, apaga y mide el consumo.", "web": "/ecosistema#plug"},
    {"id": "sense", "nombre": "Timai Sense", "que": "Temperatura y humedad donde guardás el filamento.", "web": "/ecosistema#sense"},
    {"id": "button", "nombre": "Timai Button", "que": "Un botón físico para lo que más usás.", "web": "/ecosistema#button"},
]


def mapa(conectadas=None, avisos=()):
    c = conectadas or {}
    return {"funciones": [{**f, "conectada": bool(c.get(f["id"])), "avisame": f["id"] in avisos} for f in FUNCIONES],
            "dispositivos": [{**d, "avisame": d["id"] in avisos} for d in DISPOSITIVOS]}
