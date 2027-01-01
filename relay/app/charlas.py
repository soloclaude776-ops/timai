"""El chat del celular. Las charlas viven en el teléfono: acá llega lo necesario para contestar y no se guarda nada.

Cómo se le habla a la IA (y cómo se lee lo que contesta) está en mente.py, que es el mismo archivo que usa la PC.
"""

import logging
import re
import time
from datetime import datetime

from . import alinstante, agendar, buscador, chistes, crisis, estudio, ia, mente, tareas

log = logging.getLogger("relay.charlas")
MAX_LETRAS = 200_000
BUSQUEDAS = 10   # por cuenta y por día: el buscador es gratis y lo comparten todos
_buscaron = {}  # (cuenta, día) -> cuántas


class IaServidor:
    """La IA de Timai, con la forma que espera mente.py."""
    tipo, etiqueta, contexto = "nube", "IA de Timai", 18000
    imagenes = property(lambda self: estudio.listo())

    def __init__(self, u):
        self.u, self.fin, self.restan = u, "", None

    def transmitir(self, mensajes, max_tokens=None, pensar=False, parar=None, tarea=""):
        self.fin = ""
        for t in ia.charlar(self.u, mensajes, max_tokens, pensar, tarea):
            if t.get("v"):
                yield t["v"]
            elif t.get("error"):
                raise ia.ErrorIA(t["error"])
            else:
                self.fin, self.restan = t.get("fin") or "", t.get("restan")

    def completar(self, mensajes, max_tokens=1200, parar=None, tarea=""):
        return ia.completar(mensajes, max_tokens, self.u, tarea)


def _texto(v, tope):
    return str(v or "")[:tope]


def _historia(lista):
    """Los mensajes que manda el teléfono, revisados uno por uno."""
    salida, libre, fotos = [], MAX_LETRAS, 3   # solo viajan las últimas fotos
    for m in reversed((lista if isinstance(lista, list) else [])[-40:]):
        if not isinstance(m, dict) or m.get("rol") not in ("yo", "timai"):
            continue
        texto = _texto(m.get("texto"), min(60_000, libre))
        libre -= len(texto)
        adjuntos = []
        extra = m.get("extra") if isinstance(m.get("extra"), dict) else {}
        for a in (extra.get("adjuntos") if isinstance(extra.get("adjuntos"), list) else [])[:8]:
            if isinstance(a, dict) and a.get("texto"):
                t = _texto(a["texto"], min(120_000, libre))
                libre -= len(t)
                adjuntos.append({"nombre": _texto(a.get("nombre"), 120), "texto": t})
            elif isinstance(a, dict) and fotos and ia.FOTO.match(str(a.get("imagen") or "")[:40]) and len(a["imagen"]) <= 4_000_000:
                fotos -= 1
                adjuntos.append({"nombre": _texto(a.get("nombre"), 120), "imagen": a["imagen"]})
        salida.append({"rol": m["rol"], "texto": texto, "extra": {**({"adjuntos": adjuntos} if adjuntos else {}), **({"arte": extra["arte"][:40]} if isinstance(extra.get("arte"), str) else {})}})
        if libre <= 0:
            break
    salida.reverse()
    return salida


def _clima(ciudad, manana=False):
    try:
        return tareas.clima(ciudad[:80] or "Montevideo", manana)
    except Exception as e:
        log.info("Clima: %s", e)
        return str(e) if isinstance(e, tareas.ErrorTarea) else "No pude averiguar el clima ahora."


def responder(u, d, impresora=None, al_agendar=lambda: None):
    """Generador de renglones para el teléfono: {"t": "texto" | "estado" | "fin" | "error"}. `impresora` es su estado, si hay."""
    motor = IaServidor(u)
    try:
        if d.get("seguir"):
            s = d["seguir"] if isinstance(d["seguir"], dict) else {}
            completo = yield from mente.seguir(motor, _texto(s.get("pedido"), 2000), _texto(s.get("previo"), MAX_LETRAS))
            yield {"t": "fin", **mente.leer(completo, motor.fin == "length"), "ia": motor.etiqueta, "restan": motor.restan}
            return
        mensajes = _historia(d.get("historia"))
        if not mensajes or mensajes[-1]["rol"] != "yo":
            yield {"t": "error", "texto": "Escribí algo primero."}
            return
        if texto := crisis.contestar(alinstante.llano(mensajes[-1]["texto"]), buscador.pais(_texto(d.get("zona"), 60) or "UTC")):   # antes que nada y en cualquier modo
            yield {"t": "texto", "v": texto}
            yield {"t": "fin", "texto": texto, "cortado": False, "memoria": "", "acciones": [], "ia": "", "restan": None, "tarea": "saludo", "arte": None}
            return
        if _texto(d.get("modo"), 20) in ("", "hablada"):   # los recordatorios no gastan IA
            texto = agendar.atender(u["id"], mensajes, _texto(d.get("zona"), 60))
            if texto is not None:
                al_agendar()
                yield {"t": "texto", "v": texto}
                yield {"t": "fin", "texto": texto, "cortado": False, "memoria": "", "acciones": [], "ia": "", "restan": None, "tarea": "saludo", "arte": None}
                return
            pregunto = len(mensajes) > 1 and mensajes[-2]["texto"] not in chistes.CHISTES and mensajes[-2]["texto"].rstrip(" *_").endswith("?") and not re.search(r"\?|cu[aá]nt|=\s*$", mensajes[-1]["texto"])
            if not mensajes[-1]["extra"].get("adjuntos") and not pregunto and (texto := alinstante.contestar(mensajes[-1]["texto"], datetime.now(tareas.zona(_texto(d.get("zona"), 60))), pais=buscador.pais(_texto(d.get("zona"), 60) or "UTC"), dichos=[m["texto"] for m in mensajes if m["rol"] == "timai"])):
                yield {"t": "texto", "v": texto}   # una cuenta o una fecha: exacta y sin gastar un mensaje
                yield {"t": "fin", "texto": texto, "cortado": False, "memoria": "", "acciones": [], "ia": "", "restan": None, "tarea": "saludo", "arte": None}
                return
            if not mensajes[-1]["extra"].get("adjuntos") and (c := buscador.clima(mensajes[-1]["texto"], [m["texto"] for m in mensajes[:-1] if m["rol"] == "yo"])) is not None:
                texto = _clima(c["ciudad"], c["manana"])   # tampoco: el dato es exacto y la IA a veces dice que no lo tiene
                yield {"t": "texto", "v": texto}
                yield {"t": "fin", "texto": texto, "cortado": False, "memoria": "", "acciones": [], "ia": "", "restan": None, "tarea": "saludo", "arte": None}
                return
        extra = mente.IMPRESORA + mente.resumen_impresora({"estado": impresora}) if impresora else ""
        memoria = [_texto(x, 300) for x in (d.get("memoria") if isinstance(d.get("memoria"), list) else [])[:40]]
        fuentes, aviso = yield from _fuentes(u, d, mensajes)
        extra = "\n\n".join(x for x in (extra, aviso) if x)
        recientes = [_texto(x, 40) for x in (d.get("recientes") if isinstance(d.get("recientes"), list) else [])[:6]]
        r = yield from mente.charlar(
            motor, mensajes, extra, memoria, _texto(d.get("senalado"), 700), bool(d.get("pagina")), bool(d.get("pensar")),
            pc="Si pregunta cómo está el clima: [accion:clima ciudad].", sobre_vos=_texto(d.get("sobre_vos"), 600),
            modo=_texto(d.get("modo"), 20), fuentes=fuentes,
            recientes=recientes, mirando=_texto(d.get("mirando"), MAX_LETRAS),
            ahora=datetime.now(tareas.zona(_texto(d.get("zona"), 60))))   # el servidor está en hora universal
        for nombre, arg in list(r["acciones"]):
            if nombre == "clima":   # esto lo resuelve el servidor; lo demás se lo pide el teléfono a la PC
                r["acciones"].remove((nombre, arg))
                r["texto"] = "\n\n".join(t for t in (r["texto"] if r["texto"] != "Listo." else "", _clima(arg, bool(re.search(r"(?<!esta )(?<!la )\bma[ñn]ana\b", mensajes[-1]["texto"], re.I)))) if t)
        yield {"t": "fin", **r}
    except (ia.ErrorIA, mente.ErrorMente) as e:
        yield {"t": "error", "texto": str(e), "ia": isinstance(e, ia.ErrorIA)}
    except GeneratorExit:
        raise
    except Exception:
        log.exception("Falló una charla del celular")
        yield {"t": "error", "texto": "Algo salió mal de mi lado. Probá de nuevo en un rato."}


def _fuentes(u, d, mensajes):
    """Si el pedido necesita internet, primero se busca. Es un generador para poder ir contando qué hace."""
    modo, zona, clave = _texto(d.get("modo"), 20), _texto(d.get("zona"), 60), (u["id"], time.strftime("%Y-%m-%d"))
    antes = [m["texto"] for m in mensajes[:-1] if m["rol"] == "yo"]
    pedido = buscador.completo(mensajes[-1]["texto"], antes, modo)
    if modo != "internet" and (not buscador.hace_falta(pedido) or mente.del_archivo(mensajes)):
        return ([], "") if modo == "internet" or mente.del_archivo(mensajes) else ((yield from buscador.para(pedido, modo, antes, zona or "UTC")))   # un tema de estudio: enciclopedia, no cuenta como búsqueda
    for k in [k for k in _buscaron if k[1] != clave[1]]:
        _buscaron.pop(k, None)
    if _buscaron.get(clave, 0) >= BUSQUEDAS and not u["es_admin"]:
        if modo == "internet":
            raise mente.ErrorMente(f"Ya usaste tus {BUSQUEDAS} búsquedas de hoy desde el celular. En la compu podés seguir buscando.")
        return [], "Para esto haría falta buscar en internet y hoy ya no quedan búsquedas en el celular: decilo en una frase y ayudá con lo que sepas."
    _buscaron[clave] = _buscaron.get(clave, 0) + 1
    return (yield from buscador.para(pedido, modo, (), zona or "UTC", datetime.now(tareas.zona(zona))))
