"""API de las secciones nuevas: charlas, proyectos, código, diseño, tareas y laboratorio."""

import json
import mimetypes
import re
import secrets
import urllib.error
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse

from . import diseno, laboratorio, modelo_propio, paginas, taller
from .charla import a_linea
from .ia import ErrorIA, desde_config
from .relay_cliente import ErrorRelay
from .taller import ErrorTaller

ERRORES = (ErrorIA, ErrorRelay, ErrorTaller)
FICHA_VISTA = secrets.token_urlsafe(16)   # para que solo esta ventana pueda abrir las vistas previas
# La vista previa corre aislada: no puede leer ni usar la API de Timai aunque el código del proyecto lo intente.
AISLADA = {"Content-Security-Policy": "sandbox allow-scripts allow-modals allow-forms allow-pointer-lock allow-popups",
           "Cache-Control": "no-store", "Access-Control-Allow-Origin": "*", "X-Content-Type-Options": "nosniff"}
# Le cuenta a la ventana los errores de la página que se está probando, para poder pedirle a Timai que los arregle.
# También deja señalar elementos. Va en un solo renglón para no correr los números de los errores.
VIGIA = b"<script>" + b" ".join(x.strip() for x in (Path(__file__).parent / "web" / "vigia.js").read_bytes().splitlines()) + b"</script>"
TIPOS = {".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css", ".html": "text/html", ".htm": "text/html",
         ".svg": "image/svg+xml", ".json": "application/json", ".wasm": "application/wasm", ".webp": "image/webp"}

EJEMPLOS = {
    "sistema-solar": ("Sistema solar", "Haceme un sistema solar que se mueva y me cuente de cada planeta.", ["Agregale la Luna girando a la Tierra", "Ponele un modo sin nombres para adivinar", "Hacelo con colores más fríos"]),
    "viborita": ("Viborita", "Haceme el juego de la viborita, bien lindo.", ["Agregale una fruta dorada que valga 5", "Poné obstáculos después de 10 puntos", "Cambiale los colores a violeta y naranja"]),
    "cumple": ("Invitación de cumpleaños", "Haceme una invitación de cumpleaños con confeti y cuenta regresiva.", ["Cambiá el nombre por Mateo", "Hacela de temática espacial", "Que el botón mande un WhatsApp"]),
    "mandala": ("Mandala mágico", "Haceme algo para dibujar mandalas con el mouse.", ["Agregá un botón para guardar el dibujo", "Que el pincel sea más grueso", "Sumá una paleta de colores pastel"]),
    "cafe": ("Página de un café", "Haceme la página de un café de barrio.", ["Cambiala a una heladería", "Agregá una sección con opiniones", "Poné el fondo más claro"]),
    "piano": ("Piano de colores", "Haceme un piano de colores que suene de verdad.", ["Que grabe lo que toco y lo repita", "Agregá sonido de batería abajo", "Hacé que toque el feliz cumpleaños"]),
}


def pagina_ejemplo(eid):
    return (Path(__file__).parent / "web" / "ejemplos" / f"{eid}.html").read_text("utf-8").strip()


def crear_rutas(nucleo):
    r = APIRouter()
    a = nucleo.almacen

    async def cuerpo(req):
        try:
            d = json.loads(await req.body() or b"{}")
        except ValueError:
            d = {}
        return d if isinstance(d, dict) else {}

    async def hacer(fn, *args, **kw):
        """Corre fn en un hilo y convierte los errores conocidos en un mensaje para la ventana."""
        try:
            return await run_in_threadpool(fn, *args, **kw)
        except ERRORES as e:
            return JSONResponse({"error": str(e)}, 400)
        except OSError as e:
            return JSONResponse({"error": f"Windows no me dejó: {e.strerror or e}"}, 400)

    # ------------------------------------------------------------- charlas
    @r.post("/api/charla")
    async def conversar(req: Request):
        d = await cuerpo(req)
        return StreamingResponse((a_linea(x) for x in nucleo.charlas.conversar(d)), media_type="application/x-ndjson",
                                 headers={"Cache-Control": "no-store"})

    @r.post("/api/charla/{cid}/frenar")
    def frenar(cid: str):
        return {"ok": nucleo.charlas.frenar(cid)}

    @r.get("/api/charlas")
    def charlas(tipo: str = "chat", proyecto: str = "", buscar: str = ""):
        return {"charlas": a.charlas(tipo, proyecto or None, buscar.strip()[:80])}

    @r.get("/api/charla/{cid}")
    def charla(cid: str):
        c = a.charla(cid)
        return {"charla": c, "mensajes": a.mensajes(cid)} if c else JSONResponse({"error": "Esa charla ya no está."}, 404)

    @r.post("/api/charla/{cid}")
    async def cambiar_charla(cid: str, req: Request):
        d = await cuerpo(req)
        if d.get("borrar"):
            a.borrar_charla(cid)
            return {"ok": True}
        return {"charla": a.cambiar_charla(cid, d.get("titulo"), d.get("fijada"), d.get("proyecto"))}

    @r.get("/api/buscar")
    def buscar(q: str = ""):
        return a.buscar(q.strip()[:80])

    # ------------------------------------------------------------- inicio: lo que ya hiciste y páginas listas para tocar
    @r.get("/api/paginas")
    def ultimas_paginas():
        lista = []
        for m in a.con_paginas(30):
            p = paginas.ultima(m["texto"])
            if p and "Página de ejemplo" not in m["texto"][:80] and len(lista) < 3:
                lista.append({"charla": m["charla"], "creado": m["creado"], "lengua": p[0], "codigo": p[1]})
        return {"paginas": lista}

    @r.post("/api/ejemplos/{eid}")
    def abrir_ejemplo(eid: str):
        if eid not in EJEMPLOS:
            return JSONResponse({"error": "Ese ejemplo no está."}, 404)
        titulo, pedido, ideas = EJEMPLOS[eid]
        codigo = pagina_ejemplo(eid)
        c = a.crear_charla(titulo)
        a.agregar_mensaje(c["id"], "yo", pedido)
        a.agregar_mensaje(c["id"], "timai", f"Página de ejemplo: ya funciona. Pedime cualquier cambio, o tocá **Señalar** y mostrame qué parte.\n\n```html\n{codigo}\n```", {"ideas": ideas})
        return {"charla": c["id"]}

    # ------------------------------------------------------------- memoria
    @r.get("/api/memoria")
    def memoria():
        return {"memoria": a.memoria()}

    @r.post("/api/memoria")
    async def cambiar_memoria(req: Request):
        d = await cuerpo(req)
        return {"memoria": a.olvidar(int(d["olvidar"])) if d.get("olvidar") else a.recordar(str(d.get("texto") or ""))}

    # ------------------------------------------------------------- proyectos
    @r.get("/api/proyectos")
    def proyectos():
        return {"proyectos": a.proyectos(), "base": str(taller.carpeta_base())}

    @r.post("/api/proyectos")
    async def crear_proyecto(req: Request):
        d = await cuerpo(req)

        def crear():
            ejemplo = d.get("ejemplo") if d.get("ejemplo") in EJEMPLOS else None
            nombre = str(d.get("nombre") or "").strip() or (EJEMPLOS[ejemplo][0] if ejemplo else "")
            if not nombre:
                raise ErrorTaller("Ponele un nombre al proyecto.")
            carpeta = taller.crear_carpeta(nombre) if ejemplo or not d.get("carpeta") else taller.validar_carpeta(d["carpeta"])
            p = a.crear_proyecto(nombre, str(d.get("instrucciones") or ""), carpeta)
            if ejemplo:
                nucleo.taller.guardar(p["id"], "index.html", pagina_ejemplo(ejemplo) + "\n", nuevo=True)
            return {"proyecto": p}
        return await hacer(crear)

    @r.get("/api/proyectos/{pid}")
    def proyecto(pid: str):
        p = a.proyecto(pid)
        if not p:
            return JSONResponse({"error": "Ese proyecto ya no está."}, 404)
        return {"proyecto": p, "charlas": a.charlas("chat", pid), "disenos": a.disenos(pid)}

    @r.post("/api/proyectos/{pid}")
    async def cambiar_proyecto(pid: str, req: Request):
        d = await cuerpo(req)

        def cambiar():
            if d.get("borrar"):
                a.borrar_proyecto(pid)
                return {"ok": True}
            if d.get("carpeta"):
                d["carpeta"] = taller.validar_carpeta(d["carpeta"])
            nombre = (d.get("nombre") or "").strip() or None
            return {"proyecto": a.cambiar_proyecto(pid, nombre=nombre, instrucciones=d.get("instrucciones"), carpeta=d.get("carpeta"))}
        return await hacer(cambiar)

    @r.post("/api/carpeta/elegir")
    async def elegir_carpeta():
        def elegir():
            ruta = taller.elegir_carpeta()
            return {"carpeta": taller.validar_carpeta(ruta) if ruta else ""}
        return await hacer(elegir)

    # ------------------------------------------------------------- código
    @r.get("/api/codigo/{pid}/arbol")
    async def arbol(pid: str):
        def ver():
            lista, cortado = nucleo.taller.arbol(pid)
            return {"archivos": lista, "cortado": cortado, "vista": f"/vista/{FICHA_VISTA}/{pid}/"}
        return await hacer(ver)

    @r.get("/api/codigo/{pid}/leer")
    async def leer(pid: str, ruta: str):
        return await hacer(lambda: {"ruta": ruta, "contenido": nucleo.taller.leer(pid, ruta)})

    @r.post("/api/codigo/{pid}/{que}")
    async def codigo(pid: str, que: str, req: Request):
        d, t = await cuerpo(req), nucleo.taller
        ruta = str(d.get("ruta") or "")

        def hacerlo():
            if que == "guardar":
                t.guardar(pid, ruta, str(d.get("contenido") or ""), d.get("esperado"), bool(d.get("nuevo")))
            elif que == "deshacer":
                return {"contenido": t.deshacer(pid, ruta)}
            elif que == "renombrar":
                t.renombrar(pid, ruta, str(d.get("nueva") or ""))
            elif que == "borrar":
                t.borrar(pid, ruta)
            elif que == "carpeta":
                t.crear_carpeta(pid, ruta)
            elif que == "mostrar":
                t.mostrar(pid)
            else:
                raise ErrorTaller("No conozco esa acción.")
            return {"ok": True}
        return await hacer(hacerlo)

    @r.get("/vista/{ficha}/{pid}/{ruta:path}")
    def vista(ficha: str, pid: str, ruta: str):
        if not secrets.compare_digest(ficha, FICHA_VISTA):
            return JSONResponse({"error": "no"}, 404)
        try:
            p = nucleo.taller.ruta(pid, ruta or "index.html")
        except ErrorTaller:
            p = None
        if not p or not p.is_file():
            return JSONResponse({"error": "No existe"}, 404, headers=AISLADA)
        tipo = TIPOS.get(p.suffix.lower()) or mimetypes.guess_type(p.name)[0] or "text/plain"
        if tipo == "text/html" and p.stat().st_size < 3_000_000:
            datos = p.read_bytes()
            corte = re.match(rb"(?:\xef\xbb\xbf)?\s*<!doctype[^>]*>", datos, re.I)
            corte = corte.end() if corte else 0
            # Sin «crossorigin» el navegador esconde el detalle de los errores de los .js del proyecto.
            resto = re.sub(rb"<script(?=[^>]*\ssrc\s*=\s*[\"']?(?!\s*(?:https?:)?//|data:))(?![^>]*\scrossorigin)", b"<script crossorigin", datos[corte:], flags=re.I)
            return Response(datos[:corte] + VIGIA + resto, media_type="text/html; charset=utf-8", headers=AISLADA)
        return FileResponse(p, media_type=tipo, headers=AISLADA)

    # ------------------------------------------------------------- diseño
    @r.get("/api/disenos")
    def disenos(proyecto: str = ""):
        return {"disenos": a.disenos(proyecto or None)}

    @r.get("/api/disenos/{did}")
    def un_diseno(did: str):
        d = a.diseno(did)
        return d or JSONResponse({"error": "Ese diseño ya no está."}, 404)

    @r.post("/api/disenos")
    async def guardar_diseno(req: Request):
        d = await cuerpo(req)
        mini = str(d.get("miniatura") or "")
        if not mini.startswith("data:image/") or len(mini) > 400_000:
            mini = ""
        return {"id": await run_in_threadpool(a.guardar_diseno, d.get("id"), str(d.get("nombre") or "Diseño"),
                                              diseno.limpiar(d.get("datos") or {}), mini, d.get("proyecto"))}

    @r.post("/api/disenos/pedir")
    async def pedir_diseno(req: Request):
        d = await cuerpo(req)
        return await hacer(lambda: {"datos": nucleo.charlas.disenar(str(d.get("pedido") or ""), d.get("datos"))})

    @r.post("/api/disenos/contenido")
    async def contenido_diseno(req: Request):
        d = await cuerpo(req)
        return await hacer(lambda: {"contenido": nucleo.charlas.contenido_diseno(str(d.get("pedido") or ""), str(d.get("formato") or ""))})

    @r.post("/api/disenos/{did}/borrar")
    def borrar_diseno(did: str):
        a.borrar_diseno(did)
        return {"ok": True}

    # ------------------------------------------------------------- tareas programadas (viven en el servidor de Timai)
    @r.get("/api/tareas")
    async def tareas():
        return await hacer(nucleo.relay.pedir, "/api/tareas")

    @r.post("/api/tareas")
    async def guardar_tarea(req: Request):
        return await hacer(nucleo.relay.pedir, "/api/tareas", await cuerpo(req))

    @r.post("/api/tareas/{tid}/{que}")
    async def accion_tarea(tid: int, que: str):
        if que not in ("pausar", "seguir", "correr", "borrar", "leer"):
            return JSONResponse({"error": "No conozco esa acción."}, 400)
        return await hacer(nucleo.relay.pedir, f"/api/tareas/{tid}/{que}", {})

    # ------------------------------------------------------------- ecosistema y laboratorio
    @r.get("/api/ecosistema")
    def ecosistema(refrescar: bool = False):
        avisos = []
        try:
            avisos = nucleo.relay.pedir("/api/cuenta/avisos").get("productos", [])
        except ErrorRelay:
            pass
        return laboratorio.mapa(nucleo.relay.funciones(refrescar), avisos)

    @r.post("/api/ecosistema/avisame")
    async def avisame(req: Request):
        d = await cuerpo(req)
        return await hacer(nucleo.relay.pedir, "/api/cuenta/avisos",
                           {"producto": str(d.get("id") or ""), "activo": bool(d.get("activo"))})

    # ------------------------------------------------------------- el modelo propio, que todavía aprende
    @r.get("/api/modelo")
    def ver_modelo():
        return modelo_propio.estado(nucleo.config)

    @r.post("/api/modelo/{que}")
    async def usar_modelo(que: str, req: Request):
        d = await cuerpo(req)
        if que == "prender":
            return await hacer(lambda: modelo_propio.prender(nucleo.config) or {"ok": True})
        return await hacer(lambda: {"texto": modelo_propio.charlar(nucleo.config, d.get("mensajes") or [])})

    @r.post("/api/imagenes")
    async def imagenes(req: Request):
        d = await cuerpo(req)

        def dibujar():
            if not nucleo.relay.funciones().get("imagenes"):
                raise ErrorRelay("Imágenes con IA todavía está en el laboratorio: falta conectar el motor en el servidor.")
            return nucleo.relay.pedir("/api/ia/imagen", {"pedido": str(d.get("pedido") or "")[:1000], "forma": d.get("forma")})
        return await hacer(dibujar)

    @r.post("/api/reportar")
    async def reportar(req: Request):
        """El usuario avisa que una respuesta de la IA estuvo mal. Se manda solo lo que ve en la confirmación."""
        d = await cuerpo(req)

        def mandar():
            texto = f"Motivo: {str(d.get('motivo') or '')[:300]}\n\nRespuesta de la IA:\n{str(d.get('texto') or '')[:1500]}"
            try:
                nucleo.relay.abrir("/api/idea", {"tema": "Reporte de respuesta de IA", "idea": texto,
                                                 "pagina": "Timai Desktop"}, timeout=30).close()
            except urllib.error.HTTPError as e:
                raise ErrorRelay("Ya mandaste varios seguidos; probá en un rato." if e.code == 429 else "No se pudo mandar.")
            return {"ok": True}
        return await hacer(mandar)

    @r.post("/api/ia/probar")
    async def probar_ia():
        def probar():
            p = desde_config(nucleo.config, nucleo.relay)
            ok, texto = p.probar() if p else (True, "Los comandos fijos andan siempre, sin IA.")
            return {"ok": ok, "texto": texto}
        return await hacer(probar)
    return r
