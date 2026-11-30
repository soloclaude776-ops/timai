"""Búsqueda automática de impresoras Bambu en la red local.

1) Escucha los anuncios SSDP que mandan las Bambu (UDP 2021) cada pocos segundos.
2) Si no aparece nada, prueba qué equipos de la red tienen abierto el puerto MQTT de Bambu (8883).
"""

import socket
import struct
import time
from concurrent.futures import ThreadPoolExecutor

MODELOS = {"N2S": "A1", "N1": "A1 mini", "C11": "P1P", "C12": "P1S", "BL-P001": "X1C", "C13": "X1E",
           "O1D": "H2D", "N6": "A1"}


def _ips_locales():
    ips = set()
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))  # no manda nada: solo elige la interfaz principal
            ips.add(s.getsockname()[0])
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.add(info[4][0])
    except OSError:
        pass
    return [ip for ip in ips if not ip.startswith(("127.", "169.254."))]


def _ssdp(segundos):
    encontradas = {}
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    try:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(("", 2021))
        try:
            mreq = struct.pack("4sl", socket.inet_aton("239.255.255.250"), socket.INADDR_ANY)
            s.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, mreq)
        except OSError:
            pass
        s.settimeout(0.5)
        fin = time.time() + segundos
        while time.time() < fin:
            try:
                datos, (ip, _) = s.recvfrom(4096)
            except socket.timeout:
                continue
            cab = {}
            for linea in datos.decode(errors="replace").splitlines():
                if ":" in linea:
                    k, v = linea.split(":", 1)
                    cab[k.strip().lower()] = v.strip()
            if "devmodel.bambu.com" not in cab:
                continue
            codigo = cab.get("devmodel.bambu.com", "")
            encontradas[ip] = {
                "ip": cab.get("location", ip) or ip,
                "serie": cab.get("usn", ""),
                "nombre": cab.get("devname.bambu.com", ""),
                "modelo": MODELOS.get(codigo, codigo),
                "modo": cab.get("devconnect.bambu.com", ""),
            }
    except OSError:
        pass
    finally:
        s.close()
    return list(encontradas.values())


def _escanear():
    candidatas = []
    for ip in _ips_locales():
        base = ip.rsplit(".", 1)[0]
        candidatas += [f"{base}.{i}" for i in range(1, 255) if f"{base}.{i}" != ip]

    def probar(ip):
        with socket.socket() as s:
            s.settimeout(0.7)
            return ip if s.connect_ex((ip, 8883)) == 0 else None

    with ThreadPoolExecutor(64) as ex:
        return [{"ip": ip, "serie": "", "nombre": "", "modelo": "Bambu Lab (puerto 8883)", "modo": ""}
                for ip in ex.map(probar, candidatas) if ip]


def buscar(segundos=6):
    encontradas = _ssdp(segundos)
    if not encontradas:
        encontradas = _escanear()
    return encontradas


def localizar(serie, ip_vieja=""):
    """Busca en la red la impresora con este número de serie (por si el router le cambió la IP).

    Sirve en cualquier red (también en las marcadas como «Pública» en Windows o con muchos equipos):
    primero escucha los anuncios SSDP y, si no llegan, prueba el puerto 8883 de toda la subred y
    confirma la identidad leyendo el certificado de cada candidata.
    """
    from .bambu import serie_desde_certificado
    serie = (serie or "").strip().upper()
    if not serie:
        return None
    for imp in _ssdp(4):
        if imp.get("serie", "").upper() == serie and imp["ip"] != ip_vieja:
            return imp["ip"]

    def coincide(ip):
        try:
            return ip if (serie_desde_certificado(ip, timeout=3) or "").upper() == serie else None
        except OSError:
            return None

    candidatas = [c["ip"] for c in _escanear() if c["ip"] != ip_vieja]
    with ThreadPoolExecutor(16) as ex:
        for ip in ex.map(coincide, candidatas):
            if ip:
                return ip
    return None
