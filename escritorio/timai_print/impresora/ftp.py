"""FTP de la impresora Bambu: FTPS implícito (TLS desde el inicio) en el puerto 990.

La impresora exige que el canal de datos reutilice la sesión TLS del canal de control; ftplib no
lo hace solo, por eso esta subclase.
"""

import ftplib
import io
import json
import re
import ssl
import zipfile
from xml.etree import ElementTree


class _FTPSImplicito(ftplib.FTP_TLS):
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self._sock = None

    @property
    def sock(self):
        return self._sock

    @sock.setter
    def sock(self, valor):
        if valor is not None and not isinstance(valor, ssl.SSLSocket):
            valor = self.context.wrap_socket(valor, server_hostname=self.host)
        self._sock = valor

    def ntransfercmd(self, cmd, rest=None):
        conn, size = ftplib.FTP.ntransfercmd(self, cmd, rest)
        if self._prot_p:
            conn = self.context.wrap_socket(conn, server_hostname=self.host, session=self.sock.session)
        return conn, size

    def storbinary(self, cmd, fp, blocksize=65536, callback=None, rest=None):
        # Igual que ftplib pero sin esperar el cierre TLS ordenado (la impresora a veces no lo hace).
        self.voidcmd("TYPE I")
        conn = self.transfercmd(cmd, rest)
        try:
            while True:
                buf = fp.read(blocksize)
                if not buf:
                    break
                conn.sendall(buf)
                if callback:
                    callback(len(buf))
            try:
                conn.unwrap()
            except (OSError, ssl.SSLError):
                pass
        finally:
            conn.close()
        return self.voidresp()

    def retrbinary(self, cmd, callback, blocksize=65536, rest=None):
        self.voidcmd("TYPE I")
        conn = self.transfercmd(cmd, rest)
        try:
            while True:
                datos = conn.recv(blocksize)
                if not datos:
                    break
                callback(datos)
        finally:
            conn.close()
        return self.voidresp()


def _contexto():
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return ctx


def _abrir(ip, codigo, timeout=30):
    f = _FTPSImplicito(context=_contexto(), timeout=timeout)
    f.connect(ip, 990)
    f.login("bblp", codigo)
    f.prot_p()
    return f


def subir(ip, codigo, nombre, datos: bytes, progreso=None):
    """Sube `datos` a la raíz de la tarjeta con el nombre dado. progreso(enviados, total)."""
    total, enviados = len(datos), 0

    def cb(n):
        nonlocal enviados
        enviados += n
        if progreso:
            progreso(enviados, total)

    f = _abrir(ip, codigo, timeout=60)
    try:
        f.storbinary(f"STOR {nombre}", io.BytesIO(datos), callback=cb)
    finally:
        try:
            f.quit()
        except Exception:
            f.close()


def listar(ip, codigo):
    """Archivos .3mf de la raíz de la tarjeta (lo que se mandó a imprimir).

    La carpeta /cache es interna de la impresora (copias y gcode por placa): no se muestra.
    """
    f = _abrir(ip, codigo)
    archivos = []
    try:
        for n in f.nlst("/"):
            base = n.rsplit("/", 1)[-1]
            if base.lower().endswith(".3mf"):
                archivos.append(base)
    finally:
        try:
            f.quit()
        except Exception:
            f.close()
    return sorted(set(archivos), key=str.lower)


def descargar(ip, codigo, nombre, max_bytes=80_000_000):
    """Baja un archivo de la tarjeta (para analizar qué filamento usa)."""
    f = _abrir(ip, codigo, timeout=60)
    partes, total = [], 0
    try:
        def guardar(b):
            nonlocal total
            total += len(b)
            if total > max_bytes:
                raise ValueError("El archivo es demasiado grande para analizarlo.")
            partes.append(b)
        f.retrbinary(f"RETR {nombre}", guardar)
    finally:
        try:
            f.quit()
        except Exception:
            f.close()
    return b"".join(partes)


def nombre_seguro(nombre):
    """La impresora se lleva mal con algunos caracteres: dejamos letras, números, -, _, . y espacios."""
    base = nombre.rsplit("\\", 1)[-1].rsplit("/", 1)[-1]
    base = re.sub(r"[^\w\-. ]", "_", base, flags=re.UNICODE).strip() or "pieza.3mf"
    return base


# ---------------------------------------------------------------------- análisis del .3mf
def analizar_3mf(datos: bytes):
    """Devuelve placas laminadas y filamentos usados. Lanza ValueError si no está laminado."""
    try:
        z = zipfile.ZipFile(io.BytesIO(datos))
    except zipfile.BadZipFile:
        raise ValueError("El archivo no es un .3mf válido.")
    nombres = z.namelist()
    placas = sorted(int(m.group(1)) for n in nombres if (m := re.fullmatch(r"Metadata/plate_(\d+)\.gcode", n)))
    if not placas:
        raise ValueError("Ese .3mf no está laminado. En Bambu Studio usá «Laminar» y después "
                         "«Exportar archivo de placa laminada» (.gcode.3mf).")
    filamentos = {}
    if "Metadata/slice_info.config" in nombres:
        try:
            raiz = ElementTree.fromstring(z.read("Metadata/slice_info.config"))
            for placa in raiz.iter("plate"):
                idx = next((int(m.get("value")) for m in placa.iter("metadata") if m.get("key") == "index"), None)
                lista = []
                for fil in placa.iter("filament"):
                    lista.append({"id": int(fil.get("id")), "tipo": fil.get("type") or "",
                                  "color": (fil.get("color") or "")[:7]})
                if idx is not None:
                    filamentos[idx] = lista
        except (ElementTree.ParseError, ValueError, TypeError):
            pass
    return {"placas": placas, "filamentos": filamentos}


def _distancia_color(a, b):
    try:
        ca = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
        cb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    except (ValueError, TypeError, IndexError):
        return 10 ** 6
    return sum((x - y) ** 2 for x, y in zip(ca, cb))


def mapear_ams(filamentos, bandejas):
    """Asigna cada filamento del archivo a la bandeja del AMS más parecida (mismo tipo, color cercano).

    Devuelve (mapeo, explicacion). mapeo[i] = índice global de bandeja para el filamento i+1, -1 si no se usa.
    """
    if not filamentos:
        return None, []
    disponibles = [b for b in bandejas if not b["vacia"] and b["indice"] != 254]
    if not disponibles:
        return None, []
    mapeo = [-1] * max(f["id"] for f in filamentos)
    explicacion, usadas = [], set()
    for f in filamentos:
        candidatas = [b for b in disponibles if b["tipo"].upper() == f["tipo"].upper()] or disponibles
        libres = [b for b in candidatas if b["indice"] not in usadas] or candidatas
        mejor = min(libres, key=lambda b: _distancia_color(f["color"], b["color"] or ""))
        usadas.add(mejor["indice"])
        mapeo[f["id"] - 1] = mejor["indice"]
        explicacion.append({"filamento": f, "bandeja": mejor["nombre"], "color_bandeja": mejor["color"],
                            "tipo_bandeja": mejor["tipo"]})
    return mapeo, explicacion


if __name__ == "__main__":  # prueba rápida: python -m timai_print.impresora.ftp archivo.3mf
    import sys
    print(json.dumps(analizar_3mf(open(sys.argv[1], "rb").read()), indent=2, ensure_ascii=False))
