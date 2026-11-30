"""Arma el instalador de Timai Print:  ..\\.venv\\Scripts\\python.exe construir.py

1. Empaqueta la app con PyInstaller (TimaiPrint.spec) → dist\\TimaiPrint\\
2. La comprime en build\\payload.zip
3. Genera dist\\TimaiPrint-Instalador.exe (un solo archivo, con el payload adentro)
4. Copia el instalador a ..\\..\\web\\descargas\\ para la página web
"""

import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
ESCRITORIO = AQUI.parent
WEB = ESCRITORIO / "timai_print" / "web"
ICONOS_PWA = ESCRITORIO.parent / "relay" / "static"
SITIO = ESCRITORIO.parent / "web" / "descargas"
PY = sys.executable


def correr(*args):
    print(">", " ".join(map(str, args)))
    subprocess.run([PY, "-m", "PyInstaller", *args, "--noconfirm", "--log-level", "WARN"], cwd=AQUI, check=True)


def main():
    correr("TimaiPrint.spec")
    app = AQUI / "dist" / "TimaiPrint"
    build = AQUI / "build"
    build.mkdir(exist_ok=True)
    payload = build / "payload.zip"
    with zipfile.ZipFile(payload, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f in app.rglob("*"):
            if f.is_file():
                z.write(f, f.relative_to(app))
    print(f"payload: {payload.stat().st_size / 1e6:.1f} MB")
    sep = ";"
    correr("instalador.py", "--onefile", "--windowed", "--name", "TimaiPrint-Instalador",
           "--icon", str(WEB / "icono.ico"),
           "--add-data", f"{payload}{sep}.",
           "--add-data", f"{ICONOS_PWA / 'icono-192.png'}{sep}.",
           "--add-data", f"{WEB / 'icono.ico'}{sep}.",
           "--exclude-module", "numpy", "--exclude-module", "PIL")
    instalador = AQUI / "dist" / "TimaiPrint-Instalador.exe"
    print(f"instalador: {instalador} ({instalador.stat().st_size / 1e6:.1f} MB)")
    SITIO.mkdir(parents=True, exist_ok=True)
    shutil.copy2(instalador, SITIO / instalador.name)
    print("copiado a", SITIO)


if __name__ == "__main__":
    main()
