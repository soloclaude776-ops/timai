"""Núcleo de Timai Print: une impresora, cámara, cerebro, plugins y el flujo «¿la saco?».

Todas las órdenes (de la interfaz de escritorio, del chat y, más adelante, del celular vía relay)
pasan por `Nucleo.ejecutar(accion, args)`. Así hay un solo lugar donde se decide qué se puede hacer.
"""

import logging
import threading
import time

from . import groq, makerworld
from .cerebro import crear_cerebro
from .cerebro.comandos import AYUDA
from .eventos import Eventos
from .impresora import ftp
from .impresora.bambu import ImpresoraBambu
from .impresora.camara import CamaraBambu
from .plugins import GestorPlugins
from .retiro import Retiro

log = logging.getLogger("timai.nucleo")

OCUPADA = ("RUNNING", "PAUSE", "PREPARE", "SLICING")


class ErrorAccion(Exception):
    pass


class Nucleo:
    def __init__(self, config):
        self.config = config
        self.eventos = Eventos()
        self.impresora = ImpresoraBambu(self.eventos)
        self.camara = CamaraBambu()
        self.acciones_plugins = {}
        self.camaras_extra = {}
        self.cerebro = crear_cerebro(config.get("cerebro"), config.get("groq"), self._guardar_modelo_groq)
        self.retiro = Retiro(self)
        self.plugins = GestorPlugins(self)
        self.archivos = []
        self.historial = []
        self.eventos.suscribir(self._avisos, ["impresion_fin", "firmware_nuevo"])
        from .relay_cliente import ClienteRelay
        self.relay = ClienteRelay(self)

    # ------------------------------------------------------------------ arranque / config
    def arrancar(self):
        self.plugins.descubrir()
        self.plugins.aplicar(self.config.get("plugins").get("habilitados", []))
        self.aplicar_impresora()
        self.relay.aplicar_config()
        threading.Thread(target=self._buscar_si_se_mueve, daemon=True, name="relocalizar").start()

    def bloqueo(self):
        """Motivo por el que la app no se puede usar (cuenta sin vincular o pago vencido), o None."""
        r = self.config.get("relay")
        if r.get("url") and not r.get("token"):
            return "Iniciá sesión con tu cuenta de Timai Print (Configuración → Cuenta)."
        c = self.relay.cuenta
        if c and not c.get("puede_usar", True):
            return "Tu suscripción de Timai Print venció. Renovala para seguir usándola."
        return None

    def aplicar_impresora(self):
        imp = self.config.get("impresora")
        self.impresora.configurar(imp["ip"], imp["serie"], imp["codigo_acceso"], imp.get("url_archivo"))
        self.camara.configurar(imp["ip"], imp["codigo_acceso"])
        threading.Thread(target=self._conectar, daemon=True, name="conectar").start()

    def _conectar(self):
        ok = self.impresora.conectar()
        # Si leímos la serie del certificado, la guardamos para la próxima.
        if ok and self.impresora.serie and self.impresora.serie != self.config.get("impresora").get("serie"):
            self.config.actualizar({"impresora": {"serie": self.impresora.serie}})

    def _buscar_si_se_mueve(self):
        """Si la impresora no responde en su IP (el router le dio otra, o cambiaste de red),
        la busca por número de serie y se reconecta sola."""
        from .impresora.descubrir import localizar
        desde, espera = None, 30
        while True:
            time.sleep(10)
            imp = self.config.get("impresora")
            if self.impresora.conectada or not (imp.get("serie") and imp.get("codigo_acceso")):
                desde, espera = None, 30
                continue
            desde = desde or time.time()
            if time.time() - desde < espera:
                continue
            log.info("La impresora no responde en %s: la busco por número de serie", imp.get("ip"))
            try:
                ip = localizar(imp["serie"], imp.get("ip", ""))
            except Exception:
                log.exception("Falló la búsqueda de la impresora")
                ip = None
            if ip and not self.impresora.conectada:
                log.info("Impresora encontrada en %s", ip)
                self.config.actualizar({"impresora": {"ip": ip}})
                self.aplicar_impresora()
                desde, espera = None, 30
            else:
                desde, espera = time.time(), min(espera * 2, 300)

    def aplicar_cerebro(self):
        self.cerebro = crear_cerebro(self.config.get("cerebro"), self.config.get("groq"), self._guardar_modelo_groq)

    def _guardar_modelo_groq(self, modelo):
        self.config.actualizar({"groq": {"modelo_chat": modelo}})
        self.eventos.aviso(f"Groq cambió de modelo: ahora uso {modelo}.")

    def transcribir(self, audio, mime):
        g = self.config.get("groq")
        return groq.transcribir(audio, mime, g.get("clave", ""), g.get("modelo_voz") or "whisper-large-v3-turbo")

    def aplicar_plugins(self):
        self.plugins.aplicar(self.config.get("plugins").get("habilitados", []))

    def detener(self):
        self.relay.detener()
        self.plugins.detener_todos()
        self.impresora.desconectar()

    def _avisos(self, tipo, datos):
        if tipo == "impresion_fin":
            textos = {"ok": ("ok", "¡Tu pieza «{n}» terminó!"),
                      "fallo": ("error", "La impresión «{n}» falló. Revisá la impresora."),
                      "cancelada": ("alerta", "La impresión «{n}» se canceló.")}
            nivel, texto = textos.get(datos.get("resultado"), textos["ok"])
            self.eventos.aviso(texto.format(n=datos.get("nombre", "")), nivel)
        elif tipo == "firmware_nuevo":
            self.eventos.aviso(f"Hay firmware nuevo para tu impresora: {datos['nueva']} "
                               f"(tenés {datos.get('actual') or '?'}). Actualizalo desde la pantalla de la "
                               "impresora o Bambu Handy cuando no esté imprimiendo.", "alerta")

    # ------------------------------------------------------------------ chat
    def chat(self, texto):
        motivo = self.bloqueo()
        if motivo:
            return {"ok": False, "texto": motivo, "datos": None, "confirmar": None, "bloqueo": True}
        contexto = {"estado": self.impresora.estado(), "archivos": self.archivos,
                    "pregunta_retiro": self.retiro.pregunta, "historial": self.historial}
        r = self.cerebro.interpretar(texto, contexto)
        salida = {"texto": r.texto, "datos": None, "confirmar": None}
        if r.accion and r.confirmar:
            salida["confirmar"] = {"accion": r.accion, "args": r.args}
        elif r.accion:
            res = self.ejecutar(r.accion, r.args)
            salida["texto"] = "\n".join(t for t in (r.texto, res.get("texto")) if t)
            salida["datos"] = res.get("datos")
            salida["accion"] = r.accion
        self.historial += [{"role": "user", "content": texto}, {"role": "assistant", "content": salida["texto"]}]
        self.historial = self.historial[-20:]
        return salida

    # ------------------------------------------------------------------ acciones
    def ejecutar(self, accion, args=None):
        args = args or {}
        motivo = self.bloqueo()
        if motivo and accion not in ("estado", "ayuda"):
            return {"ok": False, "texto": motivo, "bloqueo": True}
        try:
            metodo = getattr(self, f"_a_{accion}", None)
            if metodo:
                return metodo(**args)
            if accion in self.acciones_plugins:
                r = self.acciones_plugins[accion][1](**args)
                return r if isinstance(r, dict) else {"ok": True, "texto": str(r or "")}
            raise ErrorAccion(f"No conozco la acción «{accion}».")
        except ErrorAccion as e:
            return {"ok": False, "texto": str(e)}
        except ConnectionError as e:
            return {"ok": False, "texto": f"{e}. Revisá la conexión en Configuración."}
        except TypeError as e:
            return {"ok": False, "texto": f"Datos incorrectos para «{accion}»: {e}"}
        except Exception as e:
            log.exception("Error ejecutando %s", accion)
            return {"ok": False, "texto": f"Algo salió mal: {e}"}

    def _a_ayuda(self):
        return {"ok": True, "texto": AYUDA}

    def _a_estado(self):
        e = self.impresora.estado()
        if not e["conectada"]:
            return {"ok": False, "texto": f"La impresora no está conectada ({e['detalle_conexion']})."}
        partes = [f"Estado: {e['estado_texto']}" + (f" — {e['etapa']}" if e["etapa"] else "")]
        if e["estado"] in OCUPADA:
            h, m = divmod(e["minutos_restantes"], 60)
            partes.append(f"«{e['archivo']}»: {e['progreso']}% · capa {e['capa']}/{e['capas_total']} · "
                          f"faltan {f'{h} h ' if h else ''}{m} min")
        partes.append(f"Boquilla {e['boquilla'] or 0:.0f}/{e['boquilla_objetivo'] or 0:.0f} °C · "
                      f"Cama {e['cama'] or 0:.0f}/{e['cama_objetivo'] or 0:.0f} °C")
        return {"ok": True, "texto": "\n".join(partes), "datos": {"estado": e}}

    def _a_pausar(self):
        if self.impresora.estado()["estado"] not in ("RUNNING", "PREPARE"):
            raise ErrorAccion("No hay ninguna impresión en curso para pausar.")
        self.impresora.pausar()
        return {"ok": True, "texto": "Pausa enviada."}

    def _a_reanudar(self):
        if self.impresora.estado()["estado"] != "PAUSE":
            raise ErrorAccion("La impresión no está en pausa.")
        self.impresora.reanudar()
        return {"ok": True, "texto": "Reanudando."}

    def _a_cancelar(self):
        if self.impresora.estado()["estado"] not in OCUPADA:
            raise ErrorAccion("No hay ninguna impresión para cancelar.")
        self.impresora.cancelar()
        return {"ok": True, "texto": "Impresión cancelada."}

    def _a_luz(self, prender=True):
        self.impresora.luz(bool(prender))
        return {"ok": True, "texto": "Luz " + ("prendida." if prender else "apagada.")}

    def _a_ams(self):
        bandejas = self.impresora.estado()["ams"]
        if not bandejas:
            return {"ok": False, "texto": "Todavía no recibí datos del AMS."}
        lineas = []
        for b in bandejas:
            if b["vacia"]:
                lineas.append(f"• {b['nombre']}: vacía")
            else:
                extra = f" · {b['restante']}%" if b["restante"] is not None else ""
                lineas.append(f"• {b['nombre']}: {b['tipo']} {b['marca']} {b['color'] or ''}{extra}"
                              + (" ← en uso" if b["en_uso"] else ""))
        return {"ok": True, "texto": "Filamentos cargados:\n" + "\n".join(lineas), "datos": {"ams": bandejas}}

    def _a_buscar_modelos(self, texto=""):
        if not texto.strip():
            raise ErrorAccion("Decime qué querés buscar.")
        r = makerworld.buscar(texto)
        n = len(r["modelos"])
        msg = f"Encontré {n} modelos para «{texto}»." if n else (r["nota"] or "No encontré resultados.")
        return {"ok": True, "texto": msg, "datos": {"makerworld": r}}

    def _a_listar_archivos(self):
        imp = self.config.get("impresora")
        if not self.impresora.conectada:
            raise ConnectionError("La impresora no está conectada")
        self.archivos = ftp.listar(imp["ip"], imp["codigo_acceso"])
        texto = ("Archivos en la tarjeta:\n" + "\n".join(f"• {a}" for a in self.archivos)) if self.archivos \
            else "No hay archivos .3mf en la tarjeta."
        return {"ok": True, "texto": texto, "datos": {"archivos": self.archivos}}

    def _a_firmware(self):
        e = self.impresora.estado()
        if e["firmware_nuevo"]:
            texto = (f"Firmware actual: {e['firmware'] or '?'}. Hay una versión nueva: {e['firmware_nuevo']}. "
                     "No la instalo sola: actualizala desde la impresora o Bambu Handy cuando no esté imprimiendo.")
        else:
            texto = (f"Firmware actual: {e['firmware'] or 'todavía no lo sé'}. No hay aviso de versión nueva. "
                     "(En modo «solo LAN» la impresora no consulta la nube, así que puede no enterarse.)")
        return {"ok": True, "texto": texto}

    def _a_retiro(self, respuesta="si", minutos=None):
        return {"ok": True, "texto": self.retiro.responder(respuesta, minutos)}

    def _a_imprimir_archivo(self, nombre, placa=None, usar_ams=True, forzar=False, forzar_filamento=False):
        self._puede_imprimir(forzar)
        imp = self.config.get("impresora")
        info = self.analizar(ftp.descargar(imp["ip"], imp["codigo_acceso"], nombre))
        placa = int(placa or info["placas"][0])
        if placa not in info["placas"]:
            raise ErrorAccion(f"«{nombre}» no tiene la placa {placa} laminada (tiene {info['placas']}).")
        usar_ams, mapeo, aviso = self._plan_filamento(info, placa, usar_ams)
        if aviso and not forzar_filamento:
            raise ErrorAccion("FILAMENTO: " + aviso)
        self.impresora.imprimir(nombre, placa=placa, usar_ams=usar_ams, mapeo_ams=mapeo)
        origen = "el AMS" if usar_ams else "la bobina externa"
        return {"ok": True, "texto": f"Mandé a imprimir «{nombre}» (placa {placa}) con {origen}."}

    def _plan_filamento(self, info, placa, usar_ams):
        """Decide AMS o bobina externa y avisa si el filamento cargado no coincide con el del archivo."""
        bandejas = self.impresora.estado()["ams"]
        en_ams = [b for b in bandejas if not b["vacia"] and b["indice"] != 254]
        externa = next((b for b in bandejas if b["indice"] == 254 and not b["vacia"]), None)
        filamentos = info["filamentos"].get(placa, [])
        tipos = sorted({f["tipo"].upper() for f in filamentos if f["tipo"]})
        if usar_ams and en_ams:
            mapeo = info["mapeos"].get(placa, {}).get("mapeo")
            faltan = [t for t in tipos if t not in {b["tipo"].upper() for b in en_ams}]
            aviso = (f"El archivo usa {', '.join(faltan)} y no hay ese filamento en el AMS."
                     if faltan else None)
            return True, mapeo, aviso
        # Sin AMS cargado (o pedido sin AMS): bobina externa.
        aviso = None
        if len(filamentos) > 1:
            aviso = (f"El archivo usa {len(filamentos)} filamentos y el AMS está vacío: con la bobina externa "
                     "sale todo de un color (o se pausa para cambiar).")
        elif externa and tipos and externa["tipo"].upper() not in tipos:
            aviso = (f"El archivo está laminado para {', '.join(tipos)} pero la bobina externa está configurada "
                     f"como {externa['tipo']}. Revisá qué filamento tenés puesto.")
        elif not externa:
            aviso = "No hay filamento cargado ni en el AMS ni en la bobina externa."
        return False, None, aviso

    def _puede_imprimir(self, forzar):
        e = self.impresora.estado()
        if not e["conectada"]:
            raise ConnectionError("La impresora no está conectada")
        if e["estado"] in OCUPADA:
            raise ErrorAccion("La impresora está ocupada con otra impresión.")
        if self.retiro.pieza_en_cama and not forzar:
            raise ErrorAccion("PIEZA_EN_CAMA: Parece que la pieza anterior sigue en la cama. ¿Ya la sacaste?")

    # ------------------------------------------------------------------ subir e imprimir
    def analizar(self, datos):
        info = ftp.analizar_3mf(datos)
        bandejas = self.impresora.estado()["ams"]
        info["mapeos"] = {}
        for placa in info["placas"]:
            mapeo, explicacion = ftp.mapear_ams(info["filamentos"].get(placa, []), bandejas)
            info["mapeos"][placa] = {"mapeo": mapeo, "detalle": explicacion}
        return info

    def subir_e_imprimir(self, nombre, datos, placa=1, usar_ams=True, forzar=False, solo_subir=False):
        motivo = self.bloqueo()
        if motivo:
            return {"ok": False, "texto": motivo, "bloqueo": True}
        try:
            info = self.analizar(datos)
            if placa not in info["placas"]:
                raise ErrorAccion(f"El archivo no tiene la placa {placa} laminada (tiene {info['placas']}).")
            if not solo_subir:
                self._puede_imprimir(forzar)
            nombre = ftp.nombre_seguro(nombre)
            if not nombre.lower().endswith(".3mf"):
                nombre += ".3mf"
            imp = self.config.get("impresora")

            def progreso(enviados, total):
                self.eventos.publicar("subida", {"nombre": nombre, "enviados": enviados, "total": total})

            self.eventos.aviso(f"Subiendo «{nombre}» a la impresora…")
            ftp.subir(imp["ip"], imp["codigo_acceso"], nombre, datos, progreso)
            if nombre not in self.archivos:
                self.archivos.append(nombre)
            if solo_subir:
                return {"ok": True, "texto": f"«{nombre}» quedó guardado en la tarjeta."}
            usar_ams, mapeo, _ = self._plan_filamento(info, placa, usar_ams)
            self.impresora.imprimir(nombre, placa=placa, usar_ams=usar_ams, mapeo_ams=mapeo)
            origen = "el AMS" if usar_ams else "la bobina externa"
            return {"ok": True, "texto": f"«{nombre}» subido y enviado a imprimir con {origen}.",
                    "datos": {"mapeo": mapeo}}
        except ValueError as e:
            return {"ok": False, "texto": str(e)}
        except ErrorAccion as e:
            return {"ok": False, "texto": str(e)}
        except ConnectionError as e:
            return {"ok": False, "texto": f"{e}."}
        except Exception as e:
            log.exception("Falló la subida")
            return {"ok": False, "texto": f"No pude subir el archivo: {e}"}
