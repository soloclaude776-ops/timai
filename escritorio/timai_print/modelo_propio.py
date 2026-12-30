"""El modelo de lenguaje propio de Timai, que se entrena desde cero. Tiene su lugar aparte (Laboratorio → Mi modelo).

Todavía está aprendiendo, así que no contesta en el chat de siempre: acá se lo puede probar y ver cómo mejora.
En las PC donde no está la carpeta del entrenamiento, la pantalla explica qué es y nada más.
"""

import csv
import ctypes
import subprocess
import urllib.request
from pathlib import Path

from .ia import ErrorIA, desde_config

_servidor = _soga = None


def _atar(proceso):
    """Ata el proceso a esta app: si Timai se cierra (o se cuelga), Windows lo cierra también y no queda gastando memoria."""
    global _soga
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateJobObjectW.restype = ctypes.c_void_p
    k.SetInformationJobObject.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32]
    k.AssignProcessToJobObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    _soga = _soga or k.CreateJobObjectW(None, None)
    limites = (ctypes.c_uint32 * 36)()              # JOBOBJECT_EXTENDED_LIMIT_INFORMATION, 144 bytes en 64 bits
    limites[4] = 0x2000                             # KILL_ON_JOB_CLOSE
    k.SetInformationJobObject(_soga, 9, limites, ctypes.sizeof(limites))
    k.AssignProcessToJobObject(_soga, int(proceso._handle))


def carpeta(config):
    c = Path(config.get("cerebro").get("carpeta") or Path.home() / "TimAI" / "modelo")
    return c if (c / "servidor.py").is_file() else None


def _responde(url):
    try:
        with urllib.request.urlopen(f"{url}/api/tags", timeout=1.5):
            return True
    except OSError:
        return False


def etapa(error):
    """En palabras, qué tan bien escribe según su error."""
    for tope, texto in ((3.0, "Arma oraciones que se entienden"), (3.5, "Escribe con gramática, pero se va de tema"),
                        (4.5, "Junta palabras de verdad"), (99, "Está aprendiendo las letras")):
        if error <= tope:
            return texto


def estado(config):
    p, donde = desde_config(config, tipo="timai"), carpeta(config)
    d = {"responde": _responde(p.url), "aca": bool(donde), "curva": [], "horas": 0, "textos": 0, "etapa": "", "fecha": ""}
    try:
        with open(donde / "registro.csv", encoding="utf-8") as f:
            filas = list(csv.DictReader(f))
    except (OSError, TypeError):
        return d
    if filas:
        paso = max(1, len(filas) // 36)
        elegidas = filas[::paso] + ([filas[-1]] if (len(filas) - 1) % paso else [])
        ultima = filas[-1]
        d.update(curva=[[round(float(x["horas"])), round(float(x["loss_val_chat"]), 2)] for x in elegidas], fecha=ultima["fecha"][:16],
                 horas=round(float(ultima["horas"])), textos=int(ultima["tokens"]), etapa=etapa(float(ultima["loss_val_chat"])))
    return d


def prender(config):
    global _servidor
    donde = carpeta(config)
    if not donde:
        raise ErrorIA("El modelo no está en esta PC.")
    if _servidor is None or _servidor.poll() is not None:
        python = donde / "entorno" / "Scripts" / "python.exe"
        if not python.is_file():
            raise ErrorIA("Falta la carpeta «entorno» del modelo.")
        _servidor = subprocess.Popen([str(python), "servidor.py", "--puerto", "11435"], cwd=donde, creationflags=0x08000000,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
        _atar(_servidor)


def charlar(config, mensajes):
    limpios = [{"role": "assistant" if m.get("rol") == "timai" else "user", "content": str(m.get("texto") or "")[:800]} for m in mensajes[-6:] if isinstance(m, dict)]
    if not limpios:
        raise ErrorIA("Escribí algo primero.")
    return desde_config(config, tipo="timai").completar(limpios, max_tokens=220).strip() or "(no le salió nada)"
