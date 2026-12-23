"""Entrar desde la PC con el navegador: abre timaitec.com/cuenta y vuelve a 127.0.0.1 con un código de un solo uso.

La contraseña (o Google) queda en el navegador: acá solo llega el código, y sin el `secreto` de esta ventana no sirve.
"""

import base64
import hashlib
import hmac
import os
import secrets
import time
import webbrowser

WEB = os.environ.get("TIMAI_WEB", "https://timaitec.com")
_pedido = {}                          # el que está en curso, solo en memoria

LISTO = """<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Timai</title>
<style>body{margin:0;min-height:100vh;display:grid;place-items:center;font:17px/1.5 system-ui,sans-serif;background:#f7f6f2;color:#1c1f22;text-align:center;padding:24px;box-sizing:border-box}
h1{font-size:28px;margin:18px 0 6px}p{margin:0;color:#5d6368;max-width:36ch}@media(prefers-color-scheme:dark){body{background:#141619;color:#f4f3ef}p{color:#a0a5a9}}</style>
<main><img src="/icono.svg?v=5" width="84" height="84" alt="Timai"><h1>%s</h1><p>%s</p></main></html>"""


def huella(t):
    return base64.urlsafe_b64encode(hashlib.sha256(t.encode()).digest()).rstrip(b"=").decode()


def empezar(puerto, google=False, abrir=webbrowser.open):
    """Devuelve el enlace, por si el navegador no se abre solo."""
    _pedido.update(secreto=secrets.token_urlsafe(32), estado=secrets.token_urlsafe(16), hasta=time.time() + 600)
    url = f"{WEB}/cuenta#pc={int(puerto)}&reto={huella(_pedido['secreto'])}&estado={_pedido['estado']}{'&google=1' if google else ''}"
    abrir(url)
    return url


def secreto(estado=None):
    """`estado` es el que trae la vuelta del navegador. None: la persona escribió el código en la ventana de Timai."""
    if not _pedido or time.time() > _pedido["hasta"] or (estado is not None and not hmac.compare_digest(_pedido["estado"].encode(), estado.encode())):
        return None                   # una vuelta ajena no cancela el pedido de verdad
    return _pedido["secreto"]


def terminar():
    _pedido.clear()
