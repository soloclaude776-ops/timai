"""Diseños de Timai: el formato del documento, su limpieza y el pedido a la IA.

Un documento es {"ancho","alto","fondo","elementos":[…]}; la ventana lo dibuja y lo edita (web/diseno.js).
"""

import json
import re

from . import voseo
from .creativo import sin_inventar

TIPOS = {"texto", "rect", "elipse", "linea", "triangulo", "estrella", "imagen", "carita", "forma"}
FIGURAS = {"arco", "medio", "cuarto", "hoja", "rombo", "hexagono", "flor", "estrella4", "corazon", "mancha", "gota", "rayo", "escudo", "nube",
           "globo", "flecha", "rayos", "anillos", "puntos", "rayas", "ola", "zigzag", "boleto", "boletov"}
FUENTES = {"Segoe UI", "Georgia", "Impact", "Consolas", "Arial Black", "Trebuchet MS", "Verdana", "Comic Sans MS", "Bahnschrift",
           "Palatino Linotype", "Constantia", "Candara", "Segoe Print", "Ink Free", "Segoe UI Emoji"}
ESTILOS = ("retro", "minimal", "grito", "editorial", "fiesta")
ANIMOS = ("alegre", "serio", "elegante", "divertido", "natural", "tecnologico", "tierno", "urgente")
COLOR = re.compile(r"#[0-9a-fA-F]{6}$")
LIMITES = {"x": (-4000, 8000, 0), "y": (-4000, 8000, 0), "w": (1, 8000, 200), "h": (1, 8000, 100), "rot": (-360, 360, 0),
           "op": (0, 1, 1), "radio": (0, 2000, 0), "borde": (0, 200, 0), "tam": (6, 1200, 48), "peso": (100, 900, 600),
           "alto_linea": (0.7, 3, 1.15), "espacio": (-60, 100, 0), "angulo": (-360, 360, 0)}

CONTENIDO = """Pensás el contenido de un diseño gráfico; otro programa lo dibuja. Respondé SOLO con un JSON válido, sin explicación:
{"idea":"","arriba":"","titulo":"","titulos":["","",""],"bajada":"","detalles":[],"boton":"","dibujo":"","animo":"","estilo":"","colores":[]}
- idea: en una frase corta, qué se le queda en la cabeza a quien lo ve. Pensala primero, a partir de un detalle propio del tema.
- titulos: tres ganchos de 1 a 6 palabras por caminos distintos: uno directo, uno que juegue con una palabra y uno que haga una pregunta o una promesa. Sin punto final. Un logo: solo el nombre.
- titulo: el mejor de los tres. Se lee desde lejos y no le sirve a cualquier otro.
- arriba: 1 a 4 palabras chiquitas antes del título, o vacío. No repite el título.
- bajada: una frase concreta de hasta 14 palabras que agregue algo nuevo, o vacía. En un logo, a qué se dedica en 2 o 3 palabras.
- detalles: hasta 3 renglones cortos con día, hora, lugar, precio o contacto. Lo que no te dijeron va entre corchetes, como "[día y hora]"; nunca inventes datos: ni teléfono, ni señas, ni color, ni horario. «Este sábado» solo si lo dijo así.
- Si se perdió una mascota o una persona, o es una despedida: serio y directo («Se perdió Toby»), los tres títulos sin juegos de palabras, y solo las señas que te dieron.
- boton: 1 a 3 palabras que inviten a hacer algo, o vacío.
- dibujo: un solo emoji; mejor un detalle del tema que el símbolo obvio.
- animo: alegre, serio, elegante, divertido, natural, tecnologico, tierno o urgente.
- estilo: retro, minimal, grito, editorial o fiesta.
- colores: hasta 4 en hexadecimal, solo si la persona los nombra; si no, lista vacía.
Español rioplatense, natural y sin exagerar, salvo que pidan otro idioma."""

INSTRUCCIONES = """Sos un diseñador gráfico excelente. Respondé SOLO con un JSON válido, sin explicación, con esta forma:
{"ancho":1080,"alto":1080,"fondo":"#0f766e","elementos":[
 {"tipo":"rect","x":80,"y":80,"w":400,"h":200,"color":"#ffffff","radio":24,"op":1,"rot":0},
 {"tipo":"texto","x":80,"y":320,"w":920,"h":220,"texto":"Hola","color":"#ffffff","tam":96,"peso":800,"alin":"left","fuente":"Segoe UI"}]}
Tipos: rect, elipse, linea, triangulo, estrella, texto, carita (el logo de Timai) y forma, que lleva "figura": arco, medio, cuarto,
hoja, rombo, hexagono, flor, estrella4, corazon, mancha, gota, rayo, escudo, nube, globo, flecha, rayos, anillos, puntos, rayas, ola o zigzag.
x,y es la esquina de arriba a la izquierda. Para un degradé agregá "color2" y "angulo". Un emoji grande se pone como texto con fuente "Segoe UI Emoji".
alin: left, center o right. fuente: Segoe UI, Georgia, Impact, Arial Black, Bahnschrift, Trebuchet MS, Palatino Linotype, Segoe Print o Consolas.
Reglas de buen diseño: un solo mensaje principal bien grande, jerarquía clara (título, apoyo, detalle), mucho aire y
márgenes de al menos 7% del ancho, como mucho 3 colores con buen contraste, formas simples alineadas entre sí, y que ningún
texto se salga ni se pise (cada letra mide de ancho más o menos 0.55 × tam; calculá las líneas y dale a h el alto justo).
El orden de la lista es de atrás hacia adelante. Entre 4 y 16 elementos. Textos en español rioplatense, sin datos inventados
(precios, teléfonos, fechas): si faltan, dejá un ejemplo entre corchetes."""


def mensajes(pedido, documento, contexto):
    usuario = pedido
    if documento:
        doc = limpiar(documento)
        for e in doc["elementos"]:
            if e["tipo"] == "imagen":
                e["src"] = "(foto del usuario)"
        texto = json.dumps(doc, ensure_ascii=False, separators=(",", ":"))
        if doc["elementos"] and len(texto) < contexto * 0.6:
            usuario = (f"Este es el diseño actual:\n{texto}\n\nCambialo según este pedido y devolvé el JSON completo "
                       f"(conservá los id y lo que no te pidan cambiar): {pedido}")
        else:
            usuario = f"Tamaño: {doc['ancho']}x{doc['alto']}. Pedido: {pedido}"
    return [{"role": "system", "content": INSTRUCCIONES}, {"role": "user", "content": usuario}]


def leer_contenido(crudo):
    a, b = crudo.find("{"), crudo.rfind("}")
    try:
        d = json.loads(crudo[a:b + 1])
        assert isinstance(d, dict) and str(d.get("titulo") or "").strip()
    except (ValueError, AssertionError):
        raise ValueError("falta el título")
    return limpiar_contenido(d)


def cuidar(d, dicho):
    """Lo mismo, en todos los textos de un contenido o de un diseño entero."""
    if isinstance(d, str):
        t = sin_inventar(d, dicho)
        return voseo.de_vos(t) if voseo.hace_falta(dicho, "texto") else t
    if isinstance(d, list):
        return [cuidar(x, dicho) for x in d]
    return {k: cuidar(v, dicho) if k in ("arriba", "titulo", "titulos", "bajada", "detalles", "boton", "elementos", "texto") else v for k, v in d.items()} if isinstance(d, dict) else d


def limpiar_contenido(d):
    def texto(clave, tope):
        return re.sub(r"\s+", " ", str(d.get(clave) or "")).strip()[:tope]
    detalles = d.get("detalles") if isinstance(d.get("detalles"), list) else [d.get("detalles")]
    animo = str(d.get("animo") or "").lower().replace("ó", "o")
    return {"arriba": texto("arriba", 60), "titulo": texto("titulo", 90).rstrip("."), "bajada": texto("bajada", 160), "boton": texto("boton", 30),
            "detalles": [str(x).strip()[:70] for x in detalles if x and str(x).strip()][:5],
            "dibujo": (texto("dibujo", 12).split() or ["✨"])[0], "animo": animo if animo in ANIMOS else "alegre", **_ganas(d)}


def _ganas(d):
    """Lo que ayuda a variar: otros títulos, el estilo y los colores que haya nombrado la persona."""
    lista = lambda k: [str(x).strip() for x in d.get(k) if str(x).strip()] if isinstance(d.get(k), list) else []
    r = {"titulos": [x[:90].rstrip(".") for x in lista("titulos")][:3], "colores": [x.lower() for x in lista("colores") if COLOR.match(x)][:4],
         "estilo": str(d.get("estilo") or "").lower() if str(d.get("estilo") or "").lower() in ESTILOS else ""}
    return {k: v for k, v in r.items() if v}


def leer(crudo, anterior=None):
    a, b = crudo.find("{"), crudo.rfind("}")
    if a < 0 or b < a:
        raise ValueError("no hay JSON")
    try:
        d = json.loads(crudo[a:b + 1])
    except ValueError:
        raise ValueError("el JSON está mal escrito o cortado")
    if not isinstance(d, dict) or not isinstance(d.get("elementos"), list) or not d["elementos"]:
        raise ValueError("falta la lista de elementos")
    fotos = {e.get("id"): e.get("src") for e in (anterior or {}).get("elementos", []) if e.get("tipo") == "imagen"}
    for e in d["elementos"]:
        if isinstance(e, dict) and e.get("tipo") == "imagen":
            e["src"] = fotos.get(str(e.get("id")), "")
    limpio = limpiar(d)
    if anterior:
        antes = limpiar(anterior)
        limpio.update({k: antes[k] for k in ("ancho", "alto", "contenido", "paleta") if k in antes})
    return limpio


def _num(v, minimo, maximo, defecto):
    try:
        v = float(v)
    except (TypeError, ValueError, OverflowError):
        return defecto
    return defecto if v != v else round(min(max(v, minimo), maximo), 2)


def _color(v, defecto):
    v = str(v or "")
    if re.fullmatch(r"#[0-9a-fA-F]{3}", v):
        v = "#" + "".join(c * 2 for c in v[1:])
    return v.lower() if COLOR.match(v) else ("none" if v in ("none", "transparent") else defecto)


def limpiar(d):
    """Deja solo campos conocidos y con valores posibles (la IA o un archivo pueden traer cualquier cosa)."""
    d, elementos = d if isinstance(d, dict) else {}, []
    for i, e in enumerate(d["elementos"][:300] if isinstance(d.get("elementos"), list) else []):
        e = {k: v for k, v in e.items() if isinstance(v, (str, int, float))} if isinstance(e, dict) else {}
        if e.get("tipo") not in TIPOS:
            continue
        n = {"id": re.sub(r"\W", "", str(e.get("id") or ""))[:20] or f"e{i}", "tipo": e["tipo"]}
        for clave, (a, b, defecto) in LIMITES.items():
            if clave in ("x", "y", "w", "h", "rot", "op") or clave in e:
                n[clave] = _num(e.get(clave), a, b, defecto)
        n["color"] = _color(e.get("color"), "#0f766e")
        if e.get("color2"):
            n["color2"] = _color(e["color2"], n["color"])
        if n["tipo"] == "imagen" and e.get("figura") in FIGURAS:
            n["figura"] = e["figura"]
        if n["tipo"] == "forma":
            n["figura"] = e.get("figura") if e.get("figura") in FIGURAS else "rombo"
        if e.get("color_borde"):
            n["color_borde"] = _color(e["color_borde"], "#000000")
        if n["tipo"] == "texto":
            n.setdefault("tam", 48)
            n.setdefault("peso", 600)
            n["texto"] = str(e.get("texto") or "")[:2000]
            n["fuente"] = e.get("fuente") if e.get("fuente") in FUENTES else "Segoe UI"
            n["alin"] = e.get("alin") if e.get("alin") in ("left", "center", "right") else "left"
            n["cursiva"] = bool(e.get("cursiva"))
        if n["tipo"] == "imagen":
            src = str(e.get("src") or "")
            n["src"] = src if re.match(r"data:image/(png|jpeg|webp|gif);base64,", src) and len(src) < 8_000_000 else ""
        if e.get("grupo"):
            n["grupo"] = re.sub(r"\W", "", str(e["grupo"]))[:20]
        if e.get("fijo"):
            n["fijo"] = True
        elementos.append(n)
    vistos = set()
    for i, e in enumerate(elementos):       # ids sin repetir
        if e["id"] in vistos:
            e["id"] = f"{e['id'][:14]}x{i}"
        vistos.add(e["id"])
    doc = {"ancho": int(_num(d.get("ancho"), 16, 6000, 1080)), "alto": int(_num(d.get("alto"), 16, 6000, 1080)),
           "fondo": _color(d.get("fondo"), "#ffffff"), "elementos": elementos}
    if d.get("fondo2") and doc["fondo"] != "none":
        doc.update(fondo2=_color(d["fondo2"], doc["fondo"]), angulo=_num(d.get("angulo"), -360, 360, 0))
    if isinstance(d.get("contenido"), dict):
        doc["contenido"] = limpiar_contenido(d["contenido"])
    if isinstance(d.get("paleta"), list):
        doc["paleta"] = [_color(c, "#000000") for c in d["paleta"][:6]]
    return doc
