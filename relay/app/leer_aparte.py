"""Lee un documento en un proceso aparte, con tope de memoria y de tiempo: un archivo tramposo no puede trabar al servidor.

Lo llama principal.py. Entra el archivo por la entrada estándar y sale un JSON: {"texto","nota"} o {"error"}.
"""

import json
import subprocess
import sys

from . import lectura


def leer(nombre, datos, segundos=30):
    try:
        r = subprocess.run([sys.executable, "-m", "app.leer_aparte", nombre], input=datos, capture_output=True, timeout=segundos,
                           env={"PATH": "/usr/bin:/bin", "PYTHONUTF8": "1", **({"SYSTEMROOT": _raiz()} if sys.platform == "win32" else {})}, cwd=_casa())
        d = json.loads(r.stdout)
    except subprocess.TimeoutExpired:
        raise lectura.ErrorLectura(f"«{nombre}» tarda demasiado en leerse. Probá con una parte del documento.")
    except ValueError:
        raise lectura.ErrorLectura(f"«{nombre}» es demasiado pesado por dentro para leerlo acá.")
    if d.get("error"):
        raise lectura.ErrorLectura(d["error"])
    return d["texto"], d["nota"]


def _raiz():
    import os
    return os.environ.get("SYSTEMROOT", r"C:\Windows")


def _casa():
    from pathlib import Path
    return Path(__file__).resolve().parent.parent


if __name__ == "__main__":
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (600_000_000, 600_000_000))
        resource.setrlimit(resource.RLIMIT_CPU, (28, 28))
    except ImportError:   # Windows, solo al probar
        pass
    try:
        texto, nota = lectura.leer(sys.argv[1], sys.stdin.buffer.read())
        salida = {"texto": texto, "nota": nota}
    except lectura.ErrorLectura as e:
        salida = {"error": str(e)}
    except MemoryError:
        salida = {"error": f"«{sys.argv[1]}» es demasiado pesado por dentro para leerlo acá."}
    sys.stdout.write(json.dumps(salida))
