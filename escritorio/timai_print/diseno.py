"""Diseños de Timai: el formato del documento, su limpieza y el pedido a la IA.

Un documento es {"ancho","alto","fondo","elementos":[…]}; la ventana lo dibuja y lo edita (web/diseno.js).
"""

import json
import re

TIPOS = {"texto", "rect", "elipse", "linea", "triangulo", "estrella", "imagen", "carita"}
FUENTES = {"Segoe UI", "Georgia", "Impact", "Consolas", "Arial Black", "Trebuchet MS", "Verdana", "Comic Sans MS"}
COLOR = re.compile(r"#[0-9a-fA-F]{6}$")
LIMITES = {"x": (-4000, 8000, 0), "y": (-4000, 8000, 0), "w": (1, 8000, 200), "h": (1, 8000, 100), "rot": (-360, 360, 0),
           "op": (0, 1, 1), "radio": (0, 2000, 0), "borde": (0, 200, 0), "tam": (6, 1200, 48), "peso": (100, 900, 600),
           "alto_linea": (0.7, 3, 1.15), "espacio": (-20, 100, 0)}

INSTRUCCIONES = """Sos un diseñador gráfico excelente. Respondé SOLO con un JSON válido, sin explicación, con esta forma:
{"ancho":1080,"alto":1080,"fondo":"#0f766e","elementos":[
 {"tipo":"rect","x":80,"y":80,"w":400,"h":200,"color":"#ffffff","radio":24,"op":1,"rot":0},
 {"tipo":"texto","x":80,"y":320,"w":920,"h":220,"texto":"Hola","color":"#ffffff","tam":96,"peso":800,"alin":"left","fuente":"Segoe UI"}]}
Tipos: rect, elipse, linea, triangulo, estrella, texto y carita (el logo de Timai). x,y es la esquina de arriba a la izquierda.
alin: left, center o right. fuente: Segoe UI, Georgia, Impact, Consolas, Arial Black, Trebuchet MS o Verdana.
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
            e["src"] = fotos.get(e.get("id"), "")
    limpio = limpiar(d)
    if anterior:
        limpio["ancho"], limpio["alto"] = limpiar(anterior)["ancho"], limpiar(anterior)["alto"]
    return limpio


def _num(v, minimo, maximo, defecto):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return defecto
    return defecto if v != v else round(min(max(v, minimo), maximo), 2)


def _color(v, defecto):
    v = str(v or "")
    if re.fullmatch(r"#[0-9a-fA-F]{3}", v):
        v = "#" + "".join(c * 2 for c in v[1:])
    return v.lower() if COLOR.match(v) else ("none" if v in ("none", "transparent") else defecto)


def limpiar(d):
    """Deja solo campos conocidos y con valores posibles (la IA o un archivo pueden traer cualquier cosa)."""
    elementos = []
    for i, e in enumerate((d.get("elementos") or [])[:300]):
        if not isinstance(e, dict) or e.get("tipo") not in TIPOS:
            continue
        n = {"id": re.sub(r"\W", "", str(e.get("id") or ""))[:20] or f"e{i}", "tipo": e["tipo"]}
        for clave, (a, b, defecto) in LIMITES.items():
            if clave in ("x", "y", "w", "h", "rot", "op") or clave in e:
                n[clave] = _num(e.get(clave), a, b, defecto)
        n["color"] = _color(e.get("color"), "#0f766e")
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
        if e.get("fijo"):
            n["fijo"] = True
        elementos.append(n)
    vistos = set()
    for i, e in enumerate(elementos):       # ids sin repetir
        if e["id"] in vistos:
            e["id"] = f"{e['id'][:14]}x{i}"
        vistos.add(e["id"])
    return {"ancho": int(_num(d.get("ancho"), 16, 6000, 1080)), "alto": int(_num(d.get("alto"), 16, 6000, 1080)),
            "fondo": _color(d.get("fondo"), "#ffffff"), "elementos": elementos}
