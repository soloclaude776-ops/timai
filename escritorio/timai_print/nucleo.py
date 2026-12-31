"""Núcleo de Timai Desktop: une impresora, cámara, cerebro, plugins y el flujo «¿la saco?».

Todas las órdenes (de la interfaz de escritorio, del chat y, más adelante, del celular vía relay)
pasan por `Nucleo.ejecutar(accion, args)`. Así hay un solo lugar donde se decide qué se puede hacer.
"""

import logging
import threading
import time
from datetime import datetime

from . import buscador, encargos, groq, ia, makerworld
from .almacen import Almacen
from .asistente import Asistente, ErrorAsistente, calcular
from .cerebro import CerebroIA, crear_cerebro
from .cerebro.comandos import AYUDA
from .charla import Charlas
from .conectores import Conectores
from .navegador import Lanzador
from .config import CARPETA
from .eventos import Eventos
from .impresora import ftp
from .impresora.bambu import ImpresoraBambu
from .impresora.camara import CamaraBambu
from .mente import ErrorMente, programada, resumen_impresora
from .negocio import ErrorNegocio, Negocio, entender as entender_negocio
from . import quitar
from .plugins import GestorPlugins
from .relay_cliente import ErrorRelay
from .retiro import Retiro
from .taller import Taller
from .fotos import Fotos
from .vestidor import Vestidor
from . import manos_pc
from .vocero import vocero

log = logging.getLogger("timai.nucleo")

# Abren cosas o muestran archivos de esta PC: solo se aceptan desde la PC, nunca desde el celular.
SOLO_LOCAL = {"pc", "abrir", "abrir_archivo", "buscar_archivos", "buscar_web", "conector", "negocio"}

# Windows nombra las zonas horarias a su manera; el servidor usa los nombres comunes
_ZONAS = {"Montevideo Standard Time": "America/Montevideo", "Argentina Standard Time": "America/Argentina/Buenos_Aires", "Paraguay Standard Time": "America/Asuncion",
          "Pacific SA Standard Time": "America/Santiago", "E. South America Standard Time": "America/Sao_Paulo", "SA Pacific Standard Time": "America/Bogota",
          "SA Western Standard Time": "America/La_Paz", "Venezuela Standard Time": "America/Caracas", "Central Standard Time (Mexico)": "America/Mexico_City",
          "Romance Standard Time": "Europe/Madrid"}


def zona_de_la_pc():
    """La zona horaria de esta PC, para que una tarea salga a la hora de acá. Si no está en la lista, la diferencia de horas de hoy."""
    if z := _ZONAS.get(buscador.zona_de_windows()):
        return z
    horas = round(datetime.now().astimezone().utcoffset().total_seconds() / 3600)
    return f"Etc/GMT{-horas:+d}" if horas else "UTC"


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
        self.almacen = Almacen(CARPETA / "timai.db")
        self.negocio = Negocio(self.almacen, config, self.eventos)
        self.taller = Taller(self.almacen)
        self.paleta = False          # ¿está la paleta en la pantalla?
        self.a_la_app = lambda d: False   # servidor.py: le pasa algo a la ventana grande, si está abierta
        self.para_la_app = None      # lo que espera a que se abra
        self.charlas = Charlas(self)
        self.retiro = Retiro(self)
        self.asistente = Asistente(config, self.eventos, CARPETA)
        self.plugins = GestorPlugins(self)
        self.archivos = []
        self.historial = []
        self.eventos.suscribir(self._avisos, ["impresion_fin", "firmware_nuevo"])
        from .relay_cliente import ClienteRelay
        self.relay = ClienteRelay(self)
        self.navegador = Lanzador(self.eventos)
        self.conectores = Conectores(CARPETA, self.eventos, lambda: self.relay.funciones().get("conectores_apagados") or ())
        self.fotos = Fotos(CARPETA / "fotos_mias")
        self.vestidor = Vestidor(CARPETA / "fotos_libres", propias=self.fotos)
        self.aplicar_cerebro()

    # ------------------------------------------------------------------ arranque / config
    def arrancar(self):
        self.plugins.descubrir()
        self.plugins.aplicar(self.config.get("plugins").get("habilitados", []))
        self.asistente.arrancar()
        self.negocio.arrancar()
        threading.Thread(target=self.charlas.limpiar_fotos, daemon=True, name="fotos").start()
        self.aplicar_impresora()
        self.relay.aplicar_config()
        self.relay.vigilar_version()
        threading.Thread(target=self._buscar_si_se_mueve, daemon=True, name="relocalizar").start()

    def bloqueo(self):
        """Motivo por el que la app no se puede usar (pago vencido), o None. Sin cuenta anda todo lo que corre en la PC."""
        c = self.relay.cuenta
        if c and not c.get("puede_usar", True):
            return "Tu suscripción de Timai venció. Renovala para seguir usándola."
        return None

    def hay_impresora(self):
        imp = self.config.get("impresora")
        return bool(imp.get("ip") and imp.get("codigo_acceso"))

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
        tipo = self.config.get("cerebro").get("tipo")
        self.cerebro = (CerebroIA(ia.desde_config(self.config, self.relay)) if tipo in ("auto", "groq", "gemini", "otra", "nube") else
                        crear_cerebro(self.config.get("cerebro"), self.config.get("groq"), self._guardar_modelo_groq))

    def proveedor(self):
        """La IA elegida en Ajustes (ver ia.py), o None si no hay ninguna lista para usar."""
        p = ia.desde_config(self.config, self.relay)
        return None if p is None or p.falta() else p

    def sobre_vos(self):
        return " ".join(str(self.config.get("perfil").get("sobre_vos") or "").split())[:600]

    def memoria(self):
        """Lo que Timai recuerda del usuario, si lo dejó prendido."""
        return [m["texto"] for m in self.almacen.memoria()][:40] if self.config.get("perfil").get("memoria", True) else []

    def _guardar_modelo_groq(self, modelo):
        self.config.actualizar({"groq": {"modelo_chat": modelo}})
        self.eventos.aviso(f"Groq cambió de modelo: ahora uso {modelo}.")

    def transcribir(self, audio, mime):
        """De voz a texto, con la incluida en la cuenta o con la clave propia. Si la elegida falla, prueba la otra."""
        g, formas = self.config.get("groq"), []
        if self.relay.funciones().get("voz"):
            formas.append(lambda: self.relay.transcribir(audio, mime))
        if g.get("clave"):
            formas.insert(0 if self.config.get("voz").get("motor") == "groq" else len(formas),
                          lambda: groq.transcribir(audio, mime, g["clave"], g.get("modelo_voz") or "whisper-large-v3-turbo"))
        error = groq.ErrorGroq("Para entenderte cuando hablás, entrá con tu cuenta de Timai.")
        for n, forma in enumerate(formas):
            try:
                return forma()
            except (ErrorRelay, groq.ErrorGroq) as e:
                error = error if n else groq.ErrorGroq(str(e))
        raise error

    def aplicar_plugins(self):
        self.plugins.aplicar(self.config.get("plugins").get("habilitados", []))

    def detener(self):
        vocero.apagar()
        self.negocio.detener()
        self.navegador.cerrar()
        self.asistente.detener()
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
    def contexto(self):
        return {"estado": self.impresora.estado(), "archivos": self.archivos, "hay_impresora": self.hay_impresora(),
                "pregunta_retiro": self.retiro.pregunta, "historial": self.historial}

    def resumen_impresora(self):
        return resumen_impresora(self.contexto())

    def chat(self, texto, remoto=False):
        motivo = self.bloqueo()
        if motivo:
            return {"ok": False, "texto": motivo, "datos": None, "confirmar": None, "bloqueo": True}
        if not remoto and (r := self.orden_negocio(texto)):
            return {"texto": r["texto"], "datos": None, "confirmar": None, "accion": "negocio"}
        r = self.cerebro.interpretar(self.asistente.completar(texto), self.contexto())
        salida = {"texto": r.texto, "datos": None, "confirmar": None}
        if r.accion and r.confirmar:
            salida["confirmar"] = {"accion": r.accion, "args": r.args}
        elif r.accion:
            res = self.ejecutar(r.accion, r.args, remoto)
            salida["texto"] = "\n".join(t for t in (r.texto, res.get("texto")) if t)
            salida["datos"] = res.get("datos")
            salida["accion"] = r.accion
        self.historial += [{"role": "user", "content": texto}, {"role": "assistant", "content": salida["texto"]}]
        self.historial = self.historial[-20:]
        return salida

    def orden_negocio(self, texto):
        """En modo Empresa, «vendí 3 tortas a 450» se anota sin pasar por la IA. None si no es una cuenta."""
        if not self.negocio.activo or not (pedido := entender_negocio(texto, self.negocio)):
            return None
        try:
            return quitar.recordando(self.negocio, texto, lambda: self.negocio.hacer(pedido))
        except ErrorNegocio as e:
            return {"texto": str(e)}

    # ------------------------------------------------------------------ la compu y la ventana
    def _a_pc(self, que="", **k):
        """Volumen, ventanas, escribir… (manos_pc.py). Lo de varios pasos lo lleva la paleta, que muestra cada uno y se puede frenar."""
        if que == "control":
            if not self.paleta:
                return {"ok": False, "texto": "Para manejar la compu uso la paleta que queda en la pantalla. Prendela en Ajustes → General y pedímelo de nuevo."}
            self.eventos.publicar("controlar", {"texto": k.get("texto", "")})
            return {"ok": True, "texto": "Dale. Te voy mostrando cada paso en la paleta de arriba, y ahí me podés frenar."}
        try:
            return {"ok": True, "texto": manos_pc.hacer(que, **k)}
        except manos_pc.ErrorManos as e:
            return {"ok": False, "texto": str(e)}

    # ------------------------------------------------------------------ acciones
    def ejecutar(self, accion, args=None, remoto=False):
        args = args or {}
        if remoto and accion in SOLO_LOCAL:
            return {"ok": False, "texto": "Eso solo lo puedo hacer si me lo pedís desde la PC."}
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
        except (ErrorAccion, ErrorAsistente, ErrorMente) as e:
            return {"ok": False, "texto": str(e)}
        except ConnectionError as e:
            return {"ok": False, "texto": f"{e}. Revisá la conexión en Ajustes → Impresora 3D."}
        except TypeError as e:
            return {"ok": False, "texto": f"Datos incorrectos para «{accion}»: {e}"}
        except Exception as e:
            log.exception("Error ejecutando %s", accion)
            return {"ok": False, "texto": f"Algo salió mal: {e}"}

    def _a_ayuda(self):
        return {"ok": True, "texto": AYUDA}

    def _a_ia_tarea(self, pedido=""):
        """Tarea programada con IA: el servidor avisa a la hora y esta PC la hace con la IA del usuario."""
        p = self.proveedor()
        if not p:
            raise ErrorAccion("Para esta tarea hace falta una IA conectada en Ajustes → IA.")
        try:
            return {"ok": True, "texto": programada(p, pedido, buscador.para_tarea(str(pedido)))}
        except ia.ErrorIA as e:
            raise ErrorAccion(str(e))

    def _a_conector(self, ficha=""):
        """La persona vio exactamente qué se va a hacer en su cuenta y dijo que sí (ver conectores.py)."""
        return {"ok": True, "texto": self.conectores.hacer(ficha)}

    # ---- asistente para la PC (asistente.py)
    def _a_abrir(self, nombre=""):
        return {"ok": True, "texto": self.asistente.abrir(nombre)}

    def _a_buscar_web(self, texto="", sitio="google"):
        return {"ok": True, "texto": self.asistente.buscar_web(texto, sitio)}

    def _a_buscar_archivos(self, texto=""):
        r = self.asistente.buscar_archivos(texto)
        if not r:
            return {"ok": True, "texto": f"No encontré archivos que se llamen «{texto}» en tus carpetas."}
        return {"ok": True, "texto": f"Encontré {len(r)} (los más nuevos primero):\n"
                + "\n".join(f"• {a['nombre']} — en {a['carpeta']}" for a in r), "datos": {"archivos_pc": r}}

    def _a_abrir_archivo(self, ruta=""):
        return {"ok": True, "texto": self.asistente.abrir_archivo(ruta)}

    def _a_hora(self, fecha=False, ciudad=""):
        return {"ok": True, "texto": self.asistente.hora(fecha, ciudad)}

    def _a_clima(self, ciudad="", manana=False):
        return {"ok": True, "texto": self.asistente.clima(ciudad, manana)}

    def _a_calcular(self, cuenta=""):
        return {"ok": True, "texto": f"Da {calcular(cuenta)}."}

    def _a_recordar(self, **datos):
        try:
            return {"ok": True, "texto": self.asistente.recordar(**datos)}
        except ErrorAsistente as e:
            return {"ok": False, "texto": str(e), "datos": {"pregunta": True} if datos.get("falta") else None}

    def _encargo(self, que, args):
        """Lo que hace solo, a su hora (encargos.py). Queda en la cuenta: corre en el servidor aunque la PC esté apagada."""
        self.asistente.encargo = (time.time(), args["texto"]) if args.get("falta") else None
        pedir = self.relay.pedir
        try:
            ok, texto = encargos.hacer(que, args, lambda: pedir("/api/tareas"), lambda t: pedir("/api/tareas", t), lambda i, q: pedir(f"/api/tareas/{i}/{q}", {}),
                                       zona_de_la_pc(), self.config.get("asistente").get("ciudad") or "")
        except ErrorRelay as e:
            return {"ok": False, "texto": str(e)}
        return {"ok": ok, "texto": texto, "datos": {"pregunta": True} if args.get("falta") else None}

    def _a_encargar(self, **args):
        return self._encargo("encargar", args)

    def _a_encargos(self, **args):
        return self._encargo("encargos", args)

    def _a_frenar_encargo(self, **args):
        return self._encargo("frenar_encargo", args)

    def _a_olvidar_recordatorio(self, texto="", hora="", cual=""):
        return {"ok": True, "texto": self.asistente.olvidar(texto, hora, cual)}

    def _a_posponer(self, minutos=10, sino=None):
        return {"ok": True, "texto": self.asistente.posponer(minutos, sino)}

    def _a_mover_recordatorio(self, **datos):
        return {"ok": True, "texto": self.asistente.mover(**datos)}

    def _a_recordatorios(self):
        return {"ok": True, "texto": self.asistente.recordatorios()}

    def _a_borrar_recordatorios(self):
        return {"ok": True, "texto": self.asistente.borrar_recordatorios()}

    def _a_borrar_recordatorio(self, id=""):
        return {"ok": True, "texto": self.asistente.borrar_recordatorio(id)}

    def _a_estado(self):
        if not self.hay_impresora():
            return {"ok": False, "texto": "No tenés ninguna impresora conectada. Se agrega en Ajustes → Impresora 3D."}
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
