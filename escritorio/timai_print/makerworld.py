"""Búsqueda de modelos en MakerWorld por descripción.

Intenta la API pública del buscador; si MakerWorld la bloquea o cambia, devuelve igual el enlace
a la búsqueda para abrirla en el navegador.
"""

import json
import urllib.parse
import urllib.request

API = "https://makerworld.com/api/v1/search-service/select/design2?keyword={q}&limit={n}&offset=0"
WEB = "https://makerworld.com/es/search/models?keyword={q}"


def buscar(texto, cantidad=12):
    q = urllib.parse.quote(texto.strip())
    resultado = {"consulta": texto, "enlace": WEB.format(q=q), "modelos": [], "nota": ""}
    try:
        req = urllib.request.Request(API.format(q=q, n=cantidad), headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) TimaiPrint/0.1",
            "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=10) as r:
            datos = json.loads(r.read())
        for h in (datos.get("hits") or [])[:cantidad]:
            mid = h.get("id")
            resultado["modelos"].append({
                "titulo": h.get("title") or "",
                "imagen": h.get("cover") or "",
                "autor": (h.get("designCreator") or {}).get("name", ""),
                "descargas": h.get("downloadCount") or 0,
                "me_gusta": h.get("likeCount") or 0,
                "enlace": f"https://makerworld.com/es/models/{mid}" if mid else resultado["enlace"],
            })
    except Exception as e:
        resultado["nota"] = f"No pude traer los resultados directamente ({type(e).__name__}); abrí la búsqueda en MakerWorld."
    return resultado
