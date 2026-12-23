"""IA del servidor. Está lista para conectar: alcanza con poner las variables en /etc/timai-relay/env y reiniciar.

  TIMAI_IA_URL      dirección compatible con OpenAI (ej. https://api.groq.com/openai/v1)
  TIMAI_IA_CLAVE    la clave
  TIMAI_IA_MODELO   el modelo
  TIMAI_IA_DIARIO   mensajes por cuenta y por día (40 si no se pone)
  TIMAI_IMG_URL, TIMAI_IMG_CLAVE, TIMAI_IMG_MODELO, TIMAI_IMG_DIARIO   lo mismo para imágenes

Sin esas variables la app muestra la función en el Laboratorio y nadie puede usarla.
"""

import json
import os
import time
import urllib.error
import urllib.request

_uso = {}   # (usuario, clase, día) -> cantidad; en memoria, alcanza para frenar abusos


class ErrorIA(Exception):
    pass


def _env(clase, x):
    return os.environ.get(f"TIMAI_{clase}_{x}", "").strip()


def lista(clase):
    return bool(_env(clase, "URL") and _env(clase, "CLAVE") and _env(clase, "MODELO"))


def funciones():
    return {"tareas": True, "ia_nube": lista("IA"), "imagenes": lista("IMG")}


def contar(uid, clase, defecto):
    tope, dia = int(_env(clase, "DIARIO") or defecto), time.strftime("%Y-%m-%d")
    clave = (uid, clase, dia)
    if _uso.get(clave, 0) >= tope:
        raise ErrorIA(f"Llegaste al límite de hoy ({tope}). Mañana se renueva.")
    if len(_uso) > 20000 or any(k[2] != dia for k in list(_uso)[:1]):
        for k in [k for k in _uso if k[2] != dia]:
            _uso.pop(k)
    _uso[clave] = _uso.get(clave, 0) + 1


def _abrir(clase, ruta, cuerpo, timeout):
    req = urllib.request.Request(_env(clase, "URL").rstrip("/") + ruta, data=json.dumps(cuerpo).encode(), headers={
        "Authorization": f"Bearer {_env(clase, 'CLAVE')}", "Content-Type": "application/json", "User-Agent": "Timai"})
    try:
        return urllib.request.urlopen(req, timeout=timeout)
    except urllib.error.HTTPError as e:
        raise ErrorIA("La IA de Timai está muy ocupada; probá en un rato." if e.code == 429 else f"La IA respondió {e.code}.")
    except OSError:
        raise ErrorIA("La IA de Timai no responde ahora.")


def leer_mensajes(lista_, tope=14000):
    """Solo texto, roles conocidos y un largo máximo."""
    salida, usado = [], 0
    for m in (lista_ if isinstance(lista_, list) else [])[-40:]:
        if isinstance(m, dict) and m.get("role") in ("system", "user", "assistant") and isinstance(m.get("content"), str):
            salida.append({"role": m["role"], "content": m["content"]})
            usado += len(m["content"])
    if not salida or usado > tope:
        raise ErrorIA("El mensaje es muy largo para la IA de Timai." if salida else "Falta el mensaje.")
    return salida


def _pedido(mensajes, max_tokens, transmitir):
    return _abrir("IA", "/chat/completions", {"model": _env("IA", "MODELO"), "messages": mensajes, "stream": transmitir,
                                              "max_tokens": min(int(max_tokens or 1500), 2500)}, 90)


def charlar(mensajes, max_tokens=None):
    """Abre el pedido (los errores saltan acá) y devuelve un generador con el texto."""
    r = _pedido(mensajes, max_tokens, True)

    def trozos():
        with r:
            for linea in r:
                linea = linea.decode("utf-8", "replace").strip()
                if not linea.startswith("data:") or linea.endswith("[DONE]"):
                    continue
                try:
                    v = (json.loads(linea[5:]).get("choices") or [{}])[0].get("delta", {}).get("content")
                except ValueError:
                    continue
                if v:
                    yield v.encode()
    return trozos()


def completar(mensajes, max_tokens=1200):
    with _pedido(mensajes, max_tokens, False) as r:
        return (json.loads(r.read())["choices"][0]["message"].get("content") or "").strip()


def imagen(pedido, forma):
    medidas = {"cuadrada": "1024x1024", "vertical": "1024x1536", "horizontal": "1536x1024"}
    with _abrir("IMG", "/images/generations", {"model": _env("IMG", "MODELO"), "prompt": pedido, "n": 1,
                                               "size": medidas.get(forma, "1024x1024"), "response_format": "b64_json"}, 120) as r:
        d = (json.loads(r.read()).get("data") or [{}])[0]
    if not d.get("b64_json"):
        raise ErrorIA("El motor de imágenes no devolvió nada.")
    return "data:image/png;base64," + d["b64_json"]
