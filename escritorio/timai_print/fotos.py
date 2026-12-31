"""Las fotos que la persona pone en sus páginas. Quedan en la PC: en la página va solo la marca data-foto="mia:…", y eso es lo único que ve la IA.

vestidor.py las mete adentro de la página al mostrarla o bajarla. Cuando se borra la última charla que la usa, la foto se borra."""

import base64
import hashlib
import re
import time
from pathlib import Path

MARCA = re.compile(r"mia:([0-9a-f]{24})")
_DATOS = re.compile(r"data:image/(jpeg|png);base64,([A-Za-z0-9+/]+={0,2})")
_FIRMAS = {"jpeg": b"\xff\xd8\xff", "png": b"\x89PNG\r\n\x1a\n"}
TOPE = 7_500_000


class Fotos:
    def __init__(self, carpeta):
        self.carpeta = Path(carpeta)

    def guardar(self, datos):
        """Recibe la foto como data: y devuelve su marca. La misma foto no se guarda dos veces."""
        m = _DATOS.fullmatch(datos) if isinstance(datos, str) and len(datos) <= TOPE else None
        try:
            b = base64.b64decode(m[2], validate=True) if m else b""
        except ValueError:
            b = b""
        if not m or not b.startswith(_FIRMAS[m[1]]):
            raise ValueError("No pude usar esa foto. Probá con un JPG o un PNG.")
        fid = hashlib.sha256(b).hexdigest()[:24]
        self.carpeta.mkdir(parents=True, exist_ok=True)
        archivo = self.carpeta / f"{fid}.{'jpg' if m[1] == 'jpeg' else 'png'}"
        if archivo.exists():
            archivo.touch()   # recién usada: que la limpieza no se la lleve
        else:
            archivo.write_bytes(b)
        return f"mia:{fid}"

    def leer(self, marca):
        """(tipo, bytes) o None si ya no está."""
        m = MARCA.fullmatch(marca)
        for ext, tipo in (("jpg", "jpeg"), ("png", "png")) if m else ():
            try:
                return tipo, (self.carpeta / f"{m[1]}.{ext}").read_bytes()
            except OSError:
                continue
        return None

    def limpiar(self, textos, gracia=600):
        """Borra las que no usa ninguna página. Las recién puestas esperan: puede faltar guardar la página."""
        usadas, antes = {x for t in textos for x in MARCA.findall(t or "")}, time.time() - gracia
        for p in list(self.carpeta.glob("*.jpg")) + list(self.carpeta.glob("*.png")):
            try:
                if p.stem not in usadas and re.fullmatch(r"[0-9a-f]{24}", p.stem) and p.stat().st_mtime < antes:
                    p.unlink()
            except OSError:
                continue
