"""Cámara de la A1 / A1 mini / P1: flujo de JPEG por TLS en el puerto 6000.

En la impresora tiene que estar activado «LAN Mode Liveview» (Ajustes > Red / LAN).
La conexión se abre solo mientras alguien mira y se cierra sola a los 20 s sin espectadores
(la impresora acepta pocas conexiones de cámara a la vez).
"""

import logging
import socket
import ssl
import struct
import threading
import time

log = logging.getLogger("timai.camara")


class CamaraBambu:
    def __init__(self):
        self.ip = self.codigo = ""
        self._cuadro = None
        self._numero = 0
        self._cond = threading.Condition()
        self._hilo = None
        self._ultimo_pedido = 0
        self.error = None

    def configurar(self, ip, codigo):
        self.ip, self.codigo = ip, codigo

    # ---------------------------------------------------------------- consumo
    def cuadro(self, espera=8.0):
        """Último JPEG (bytes) o None. Arranca la cámara si estaba apagada."""
        self._asegurar()
        with self._cond:
            if self._cuadro is None:
                self._cond.wait(espera)
            return self._cuadro

    def flujo(self):
        """Generador de JPEG nuevos (para MJPEG)."""
        visto = -1
        while True:
            self._asegurar()
            with self._cond:
                self._cond.wait_for(lambda: self._numero != visto, timeout=10)
                if self._numero == visto:
                    if self.error:
                        return
                    continue
                visto, cuadro = self._numero, self._cuadro
            if cuadro:
                yield cuadro

    def _asegurar(self):
        self._ultimo_pedido = time.time()
        if not (self.ip and self.codigo):
            self.error = "La impresora no está configurada"
            return
        if self._hilo is None or not self._hilo.is_alive():
            self.error = None
            self._hilo = threading.Thread(target=self._bucle, daemon=True, name="camara")
            self._hilo.start()

    # ---------------------------------------------------------------- lectura
    def _bucle(self):
        while time.time() - self._ultimo_pedido < 20:
            try:
                self._leer()
            except (OSError, ssl.SSLError, ConnectionError) as e:
                self.error = f"Cámara: {e}"
                log.warning(self.error)
                with self._cond:
                    self._cond.notify_all()
                time.sleep(3)
        with self._cond:
            self._cuadro = None

    def _leer(self):
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        auth = struct.pack("<IIII", 0x40, 0x3000, 0, 0)
        auth += b"bblp".ljust(32, b"\0") + self.codigo.encode().ljust(32, b"\0")
        with socket.create_connection((self.ip, 6000), timeout=10) as crudo:
            with ctx.wrap_socket(crudo, server_hostname=self.ip) as s:
                s.sendall(auth)
                while time.time() - self._ultimo_pedido < 20:
                    cabecera = self._recibir(s, 16)
                    largo = int.from_bytes(cabecera[0:3], "little")
                    if not 0 < largo < 5_000_000:
                        raise ConnectionError("respuesta inesperada (¿está activado LAN Mode Liveview?)")
                    jpeg = self._recibir(s, largo)
                    if jpeg[:2] != b"\xff\xd8":
                        continue
                    with self._cond:
                        self._cuadro = jpeg
                        self._numero += 1
                        self.error = None
                        self._cond.notify_all()

    @staticmethod
    def _recibir(s, n):
        partes, falta = [], n
        while falta:
            b = s.recv(falta)
            if not b:
                raise ConnectionError("la impresora cerró la cámara (¿código incorrecto o LAN Liveview apagado?)")
            partes.append(b)
            falta -= len(b)
        return b"".join(partes)
