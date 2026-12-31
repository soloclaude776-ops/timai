"""Sube la carpeta web/ a timaitec.com (servidor de Contabo, desde el 31-12-2026).

    ..\\escritorio\\.venv\\Scripts\\python.exe publicar_web.py

El push a GitHub ya no publica el sitio: hay que correr esto. Lo que se borra de web/ también se borra del sitio.
"""

import io
import json
import socket
import ssl
import subprocess
import tarfile
from pathlib import Path

WEB = Path(__file__).resolve().parent.parent / "web"
IP = "5.189.168.144"
SSH = ["ssh", "-i", str(Path.home() / ".ssh" / "tima_vps"), "-o", "BatchMode=yes", "-o", "IdentitiesOnly=yes", f"root@{IP}"]
# Se arma aparte y recién se copia si llegó entero.
REMOTO = ("set -e; T=$(mktemp -d); trap 'rm -rf \"$T\"' EXIT; tar -xzf - -C \"$T\"; test -s \"$T/index.html\"; test -s \"$T/servidor.json\"; "
          "chmod -R a+rX \"$T\"; rsync -rlptc --delete --chown=root:root \"$T/\" /var/www/timaitec/; find /var/www/timaitec -type f | wc -l")


def main():
    local = json.loads((WEB / "servidor.json").read_text("utf-8"))
    paquete = io.BytesIO()
    with tarfile.open(fileobj=paquete, mode="w:gz") as t:
        t.add(WEB, ".")
    r = subprocess.run(SSH + [REMOTO], input=paquete.getvalue(), stdout=subprocess.PIPE, check=True)
    print("archivos en el sitio:", r.stdout.decode().strip())
    # Se le pregunta directo al servidor: la PC puede recordar un rato una dirección anterior del dominio.
    with socket.create_connection((IP, 443), timeout=20) as c, ssl.create_default_context().wrap_socket(c, server_hostname="timaitec.com") as s:
        s.sendall(b"GET /servidor.json HTTP/1.0\r\nHost: timaitec.com\r\n\r\n")
        publicado = json.loads(s.makefile("rb").read().split(b"\r\n\r\n", 1)[1])
    if publicado != local:
        raise SystemExit(f"OJO: timaitec.com muestra {publicado} y acá hay {local}")
    print("publicado:", publicado)


if __name__ == "__main__":
    main()
