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


def firmar(*archivos):
    """Firma digital (necesaria para que Smart App Control de Windows no bloquee el programa).

    Se activa sola si hay un certificado configurado:
      TIMAI_CERT_PFX + TIMAI_CERT_CLAVE   → certificado .pfx (OV/EV de Certum, Sectigo, etc.)
      TIMAI_FIRMA_CMD                     → comando propio (ej. Azure Artifact Signing); {archivo} se reemplaza
    Ver FIRMAR.md. Sin certificado, el instalador se arma igual pero sin firma.
    """
    import os
    cmd = os.environ.get("TIMAI_FIRMA_CMD")
    pfx, clave = os.environ.get("TIMAI_CERT_PFX"), os.environ.get("TIMAI_CERT_CLAVE")
    signtool = shutil.which("signtool")
    if not cmd and not (pfx and signtool):
        print("(sin certificado: el .exe queda sin firmar — ver FIRMAR.md)")
        return
    for a in archivos:
        if cmd:
            subprocess.run(cmd.format(archivo=a), shell=True, check=True)
        else:
            subprocess.run([signtool, "sign", "/fd", "SHA256", "/f", pfx, "/p", clave or "",
                            "/tr", "http://timestamp.digicert.com", "/td", "SHA256", str(a)], check=True)
        print("firmado:", a)


def avisar_version():
    """timaitec.com/servidor.json dice cuál es la última: así las Timai ya instaladas avisan que hay una nueva."""
    import json
    import re
    archivo = SITIO.parent / "servidor.json"
    version = re.search(r'VERSION = "([\d.]+)"', (AQUI / "instalador.py").read_text("utf-8")).group(1)
    archivo.write_text(json.dumps({**json.loads(archivo.read_text("utf-8")), "desktop": version}) + "\n", "utf-8", newline="\n")
    print("versión publicada en servidor.json:", version)


def main():
    correr("TimaiPrint.spec")
    app = AQUI / "dist" / "TimaiPrint"
    firmar(app / "TimaiPrint.exe")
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
           "--exclude-module", "numpy", "--exclude-module", "PIL",
           "--version-file", str(AQUI / "version.txt"))
    instalador = AQUI / "dist" / "TimaiPrint-Instalador.exe"
    firmar(instalador)
    print(f"instalador: {instalador} ({instalador.stat().st_size / 1e6:.1f} MB)")
    SITIO.mkdir(parents=True, exist_ok=True)
    shutil.copy2(instalador, SITIO / instalador.name)
    print("copiado a", SITIO)
    avisar_version()


if __name__ == "__main__":
    main()
