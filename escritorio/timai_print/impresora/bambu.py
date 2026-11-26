"""Bambu Lab A1 / A1 Combo en modo LAN: estado y comandos por MQTT (TLS, puerto 8883).

Usuario MQTT: "bblp", contraseña: el código de acceso que muestra la impresora.
Tópicos: device/<SERIE>/report (la impresora informa) y device/<SERIE>/request (le mandamos órdenes).
"""

import json
import logging
import socket
import ssl
import threading
import time

import paho.mqtt.client as mqtt

log = logging.getLogger("timai.bambu")

ESTADOS = {
    "IDLE": "Lista",
    "INIT": "Iniciando",
    "SLICING": "Laminando",
    "PREPARE": "Preparando",
    "RUNNING": "Imprimiendo",
    "PAUSE": "En pausa",
    "FINISH": "Terminada",
    "FAILED": "Falló / cancelada",
    "OFFLINE": "Desconectada",
}

# Etapa actual (campo stg_cur). Aproximado: sirve para mostrar qué está haciendo.
ETAPAS = {
    1: "Nivelando la cama", 2: "Calentando la cama", 3: "Compensación de vibraciones",
    4: "Cambiando filamento", 5: "Pausa (M400)", 6: "Pausa: se acabó el filamento",
    7: "Calentando la boquilla", 8: "Calibrando extrusión", 9: "Escaneando la cama",
    10: "Revisando la primera capa", 11: "Identificando la placa", 12: "Calibrando micro lidar",
    13: "Haciendo home", 14: "Limpiando la boquilla", 15: "Verificando temperatura",
    16: "Pausada por el usuario", 17: "Pausa: tapa frontal", 18: "Calibrando micro lidar",
    19: "Calibrando flujo", 20: "Pausa: temperatura de boquilla", 21: "Pausa: temperatura de cama",
    22: "Descargando filamento", 23: "Pausa: patinamiento del filamento", 24: "Cargando filamento",
    25: "Calibrando motor", 26: "Pausa: AMS perdido", 27: "Pausa: velocidad baja del ventilador",
}

ERROR_CANCELADA = 50348044  # print_error cuando el usuario cancela


def _mezclar(base, nuevo):
    for k, v in nuevo.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            _mezclar(base[k], v)
        else:
            base[k] = v
    return base


def _num(valor, defecto=None):
    try:
        return float(valor)
    except (TypeError, ValueError):
        return defecto


def serie_desde_certificado(ip, puerto=8883, timeout=5):
    """La impresora presenta un certificado cuyo Common Name es su número de serie.

    Así el usuario solo necesita cargar la IP y el código de acceso.
    """
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    with socket.create_connection((ip, puerto), timeout=timeout) as s:
        with ctx.wrap_socket(s, server_hostname=ip) as t:
            der = t.getpeercert(binary_form=True)
    # Buscamos el último atributo CN (OID 2.5.4.3 = 55 04 03): el del sujeto va después del emisor.
    serie, i = None, 0
    while True:
        i = der.find(b"\x55\x04\x03", i)
        if i < 0:
            break
        largo = der[i + 4]
        valor = der[i + 5:i + 5 + largo]
        try:
            texto = valor.decode("ascii")
            if texto.isalnum() and 8 <= len(texto) <= 20:
                serie = texto
        except UnicodeDecodeError:
            pass
        i += 3
    return serie


class ImpresoraBambu:
    def __init__(self, eventos):
        self.eventos = eventos
        self.ip = self.serie = self.codigo = ""
        self.url_archivo = "file:///sdcard/{nombre}"
        self._cliente = None
        self._lock = threading.Lock()
        self._crudo = {}  # último "print" completo (las actualizaciones llegan parciales)
        self._info = {}
        self._seq = 0
        self.conectada = False
        self.detalle_conexion = "Sin configurar"
        self._ultimo_pushall = 0
        self._ultimo_estado_publicado = None
        self._estado_previo = None
        self._firmware_avisado = None
        self._vigia = None
        self._activo = False

    # ------------------------------------------------------------------ conexión
    def configurar(self, ip, serie, codigo, url_archivo=None):
        self.ip, self.serie, self.codigo = (ip or "").strip(), (serie or "").strip(), (codigo or "").strip()
        if url_archivo:
            self.url_archivo = url_archivo

    def conectar(self):
        self.desconectar()
        if not (self.ip and self.codigo):
            self._set_conexion(False, "Falta la IP o el código de acceso")
            return False
        if not self.serie:
            try:
                self.serie = serie_desde_certificado(self.ip) or ""
            except OSError as e:
                self._set_conexion(False, f"No llego a la impresora en {self.ip} ({e})")
                return False
            if not self.serie:
                self._set_conexion(False, "No pude leer el número de serie: cargalo a mano")
                return False

        c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"timai-print-{int(time.time())}",
                        protocol=mqtt.MQTTv311)
        c.username_pw_set("bblp", self.codigo)
        c.tls_set(cert_reqs=ssl.CERT_NONE)
        c.tls_insecure_set(True)
        c.reconnect_delay_set(2, 30)
        c.on_connect = self._al_conectar
        c.on_disconnect = self._al_desconectar
        c.on_message = self._al_mensaje
        self._cliente = c
        self._activo = True
        self._set_conexion(False, f"Conectando a {self.ip}…")
        c.connect_async(self.ip, 8883, keepalive=30)
        c.loop_start()
        self._vigia = threading.Thread(target=self._vigilar, daemon=True, name="bambu-vigia")
        self._vigia.start()
        return True

    def desconectar(self):
        self._activo = False
        c, self._cliente = self._cliente, None
        if c:
            try:
                c.disconnect()
                c.loop_stop()
            except Exception:
                pass
        self.conectada = False

    def _vigilar(self):
        """Pide el estado completo cada 5 minutos (más seguido no se recomienda en P1/A1)."""
        while self._activo:
            time.sleep(5)
            if self.conectada and time.time() - self._ultimo_pushall > 300:
                self.pedir_todo()

    def _set_conexion(self, conectada, detalle):
        self.conectada, self.detalle_conexion = conectada, detalle
        self.eventos.publicar("conexion", {"conectada": conectada, "detalle": detalle})
        self._publicar_estado(forzar=True)

    def _al_conectar(self, cliente, userdata, flags, reason_code, properties=None):
        if reason_code.is_failure:
            texto = str(reason_code)
            if "authorized" in texto.lower() or "password" in texto.lower():
                texto = "Código de acceso incorrecto"
                self._activo = False  # no tiene sentido reintentar con un código malo
                cliente.disconnect()
            self._set_conexion(False, f"La impresora rechazó la conexión: {texto}")
            return
        cliente.subscribe(f"device/{self.serie}/report")
        self._set_conexion(True, f"Conectada por LAN a {self.ip}")
        self.pedir_todo()
        self._enviar({"info": {"command": "get_version"}})

    def _al_desconectar(self, cliente, userdata, flags, reason_code, properties=None):
        if self._activo:
            self._set_conexion(False, "Se cortó la conexión, reintentando…")

    def _al_mensaje(self, cliente, userdata, msg):
        try:
            datos = json.loads(msg.payload)
        except (ValueError, UnicodeDecodeError):
            return
        if "print" in datos:
            with self._lock:
                _mezclar(self._crudo, datos["print"])
            self._revisar_transiciones()
            self._revisar_firmware()
            self._publicar_estado()
        if "info" in datos and datos["info"].get("command") == "get_version":
            with self._lock:
                self._info = datos["info"]
            self._publicar_estado(forzar=True)

    # ------------------------------------------------------------------ comandos
    def _enviar(self, carga):
        if not (self._cliente and self.conectada):
            raise ConnectionError("La impresora no está conectada")
        for v in carga.values():
            self._seq += 1
            v.setdefault("sequence_id", str(self._seq))
        info = self._cliente.publish(f"device/{self.serie}/request", json.dumps(carga), qos=1)
        return info.rc == mqtt.MQTT_ERR_SUCCESS

    def pedir_todo(self):
        self._ultimo_pushall = time.time()
        try:
            self._enviar({"pushing": {"command": "pushall", "version": 1, "push_target": 1}})
        except ConnectionError:
            pass

    def pausar(self):
        return self._enviar({"print": {"command": "pause"}})

    def reanudar(self):
        return self._enviar({"print": {"command": "resume"}})

    def cancelar(self):
        return self._enviar({"print": {"command": "stop"}})

    def luz(self, prender: bool):
        return self._enviar({"system": {
            "command": "ledctrl", "led_node": "chamber_light", "led_mode": "on" if prender else "off",
            "led_on_time": 500, "led_off_time": 500, "loop_times": 0, "interval_time": 0}})

    def imprimir(self, nombre, placa=1, usar_ams=True, mapeo_ams=None, nivelar=True, timelapse=False):
        """Arranca la impresión de un .3mf laminado que ya está en la tarjeta (subido por FTP)."""
        orden = {"print": {
            "command": "project_file",
            "param": f"Metadata/plate_{int(placa)}.gcode",
            "url": self.url_archivo.format(nombre=nombre),
            "file": nombre,
            "subtask_name": nombre.rsplit(".", 1)[0],
            "md5": "",
            "project_id": "0", "profile_id": "0", "task_id": "0", "subtask_id": "0",
            "bed_type": "auto",
            "timelapse": bool(timelapse),
            "bed_leveling": bool(nivelar), "bed_levelling": bool(nivelar),
            "flow_cali": False,
            "vibration_cali": True,
            "layer_inspect": False,
            "use_ams": bool(usar_ams),
        }}
        if usar_ams:  # con bobina externa no se manda mapeo
            orden["print"]["ams_mapping"] = mapeo_ams or [0]
        return self._enviar(orden)

    # ------------------------------------------------------------------ estado
    def _revisar_transiciones(self):
        with self._lock:
            ahora = self._crudo.get("gcode_state")
            nombre = self._crudo.get("subtask_name") or self._crudo.get("gcode_file") or ""
            error = self._crudo.get("print_error")
        previo, self._estado_previo = self._estado_previo, ahora
        if previo is None or previo == ahora:
            return
        activos = ("RUNNING", "PAUSE", "PREPARE", "SLICING")
        if ahora in ("RUNNING", "PREPARE") and previo not in activos:
            self.eventos.publicar("impresion_inicio", {"nombre": nombre})
        elif previo in activos and ahora in ("FINISH", "FAILED", "IDLE"):
            if ahora == "FINISH":
                resultado = "ok"
            elif ahora == "FAILED" and error != ERROR_CANCELADA:
                resultado = "fallo"
            else:
                resultado = "cancelada"
            self.eventos.publicar("impresion_fin", {"nombre": nombre, "resultado": resultado})

    def _revisar_firmware(self):
        with self._lock:
            up = dict(self._crudo.get("upgrade_state") or {})
        nueva = up.get("ota_new_version_number") or next(
            (m.get("new_ver") for m in up.get("new_ver_list") or [] if m.get("name") == "ota"), None)
        if up.get("new_version_state") == 1 and nueva and nueva != self._firmware_avisado:
            self._firmware_avisado = nueva
            self.eventos.publicar("firmware_nuevo", {"actual": self.version_firmware(), "nueva": nueva})

    def version_firmware(self):
        with self._lock:
            modulos = list(self._info.get("module") or [])
        for m in modulos:
            if m.get("name") == "ota":
                return m.get("sw_ver")
        return None

    def _publicar_estado(self, forzar=False):
        e = self.estado()
        clave = json.dumps(e, sort_keys=True, default=str)
        if forzar or clave != self._ultimo_estado_publicado:
            self._ultimo_estado_publicado = clave
            self.eventos.publicar("estado", e)

    def estado(self):
        with self._lock:
            p = json.loads(json.dumps(self._crudo))
        codigo = p.get("gcode_state") or ("OFFLINE" if not self.conectada else "IDLE")
        etapa = p.get("stg_cur")
        luces = {l.get("node"): l.get("mode") for l in p.get("lights_report") or []}
        up = p.get("upgrade_state") or {}
        return {
            "conectada": self.conectada,
            "detalle_conexion": self.detalle_conexion,
            "ip": self.ip,
            "serie": self.serie,
            "estado": codigo,
            "estado_texto": ESTADOS.get(codigo, codigo.title()),
            "etapa": ETAPAS.get(etapa) if isinstance(etapa, int) and etapa >= 0 and codigo in ("RUNNING", "PREPARE", "PAUSE") else None,
            "progreso": int(p.get("mc_percent") or 0),
            "minutos_restantes": int(p.get("mc_remaining_time") or 0),
            "capa": int(p.get("layer_num") or 0),
            "capas_total": int(p.get("total_layer_num") or 0),
            "archivo": p.get("subtask_name") or p.get("gcode_file") or "",
            "boquilla": _num(p.get("nozzle_temper")),
            "boquilla_objetivo": _num(p.get("nozzle_target_temper")),
            "cama": _num(p.get("bed_temper")),
            "cama_objetivo": _num(p.get("bed_target_temper")),
            "velocidad": {1: "Silenciosa", 2: "Estándar", 3: "Sport", 4: "Ludicrous"}.get(p.get("spd_lvl")),
            "wifi": p.get("wifi_signal"),
            "luz": luces.get("chamber_light"),
            "error": p.get("print_error") or 0,
            "hms": p.get("hms") or [],
            "ams": self._ams(p),
            "firmware": self.version_firmware(),
            "firmware_nuevo": (up.get("ota_new_version_number") if up.get("new_version_state") == 1 else None),
        }

    @staticmethod
    def _ams(p):
        ams = p.get("ams") or {}
        actual = str(ams.get("tray_now", "255"))
        bandejas = []
        for unidad in ams.get("ams") or []:
            aid = int(unidad.get("id", 0))
            for t in unidad.get("tray") or []:
                tid = int(t.get("id", 0))
                color = (t.get("tray_color") or "")[:6]
                indice = aid * 4 + tid
                bandejas.append({
                    "indice": indice, "ams": aid, "bandeja": tid,
                    "nombre": f"AMS {aid + 1} · {tid + 1}",
                    "tipo": t.get("tray_type") or "",
                    "marca": t.get("tray_sub_brands") or "",
                    "color": f"#{color}" if len(color) == 6 else None,
                    "vacia": not t.get("tray_type"),
                    "restante": t.get("remain") if (t.get("remain") or -1) >= 0 else None,
                    "en_uso": actual == str(indice),
                })
        vt = p.get("vt_tray") or {}
        if vt:
            color = (vt.get("tray_color") or "")[:6]
            bandejas.append({
                "indice": 254, "ams": None, "bandeja": None, "nombre": "Bobina externa",
                "tipo": vt.get("tray_type") or "", "marca": vt.get("tray_sub_brands") or "",
                "color": f"#{color}" if len(color) == 6 else None,
                "vacia": not vt.get("tray_type"), "restante": None, "en_uso": actual == "254",
            })
        return bandejas
