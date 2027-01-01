"""API de las secciones nuevas: charlas, proyectos, código, diseño, tareas y laboratorio."""

import json
import mimetypes
import re
import secrets
import urllib.error
from urllib.parse import parse_qsl, urlsplit, urlunsplit
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response, StreamingResponse

from . import creativo, diseno, laboratorio, lectura, modelo_propio, paginas, pieza, piloto, repaso, taller, manos_pc
from .charla import a_linea
from .ia import ErrorIA, desde_config
from .lectura import ErrorLectura
from . import mente
from .mente import ErrorMente
from . import delcelular, precios
from .negocio import ErrorNegocio
from .relay_cliente import ErrorRelay
from .taller import ErrorTaller
from .ventana import abrir_ventana

ERRORES = (ErrorIA, ErrorLectura, ErrorMente, ErrorNegocio, ErrorRelay, ErrorTaller)
FICHA_VISTA = secrets.token_urlsafe(16)   # para que solo esta ventana pueda abrir las vistas previas
# La vista previa corre aislada: no puede leer ni usar la API de Timai aunque el código del proyecto lo intente.
AISLADA = {"Content-Security-Policy": "sandbox allow-scripts allow-modals allow-forms allow-pointer-lock allow-popups; form-action 'none'",
           "Cache-Control": "no-store", "Access-Control-Allow-Origin": "*", "X-Content-Type-Options": "nosniff"}
# Le cuenta a la ventana los errores de la página que se está probando, para poder pedirle a Timai que los arregle.
# También deja señalar elementos. Va en un solo renglón para no correr los números de los errores.
VIGIA = b"<script>" + b" ".join(x.strip() for x in (Path(__file__).parent / "web" / "vigia.js").read_bytes().splitlines()) + b"</script>"
TIPOS = {".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css", ".html": "text/html", ".htm": "text/html",
         ".svg": "image/svg+xml", ".json": "application/json", ".wasm": "application/wasm", ".webp": "image/webp"}

EJEMPLOS = json.loads((Path(__file__).parent / "web" / "ejemplos" / "lista.json").read_text("utf-8"))


_LLAVES = re.compile(r"(?:^|[^a-z])(?:code|key|clave|sid|sig|pass|otp|ticket|state|e?mail|user|usuario)(?:$|[^a-z])|token|sess|passw|auth|secret|signature|apikey", re.I)


def _sitio(url):
    """(dirección para guardar, sitio). Sin usuario ni «#», y sin lo que va después del «?» si parece una llave para entrar."""
    try:
        u = urlsplit(str(url or "")[:2000])
        sitio, puerto = (u.hostname or "").removeprefix("www."), f":{u.port}" if u.port else ""
    except ValueError:
        return "", ""
    if u.scheme != "https" or "." not in sitio:
        return "", ""
    pregunta = "" if any(_LLAVES.search(k) for k, _ in parse_qsl(u.query, keep_blank_values=True)) else u.query
    return urlunsplit(("https", f"{u.hostname}{puerto}", u.path or "/", pregunta, "")), sitio


def pagina_ejemplo(eid):
    return (Path(__file__).parent / "web" / "ejemplos" / f"{eid}.html").read_text("utf-8").strip()


def _num(x):
    """Un número de lista que manda la ventana, o 0 si no es un número: con 0 no se borra nada."""
    return int(x) if re.fullmatch(r"\d{1,15}", str(x)) else 0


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

    @r.post("/api/leer")
    async def leer_documento(req: Request, nombre: str = "archivo"):
        """Saca el texto de un PDF, Word, Excel… que se adjunta a una charla. Se lee en esta PC."""
        datos = bytearray()
        async for trozo in req.stream():
            datos += trozo
            if len(datos) > lectura.TOPE_BYTES:
                break

        def sacar():
            texto, nota = lectura.leer(nombre[:200], bytes(datos))
            return {"texto": texto, "nota": nota}
        return await hacer(sacar)

    @r.get("/api/charlas")
    def charlas(tipo: str = "chat", proyecto: str = "", buscar: str = "", limite: int = 60):
        return {"charlas": a.charlas(tipo, proyecto or None, buscar.strip()[:80], max(1, min(limite, 1000)))}

    @r.get("/api/charla/{cid}")
    def charla(cid: str, todo: str = ""):
        """Los últimos 400 mensajes; con «todo», enteros (para ver lo de antes o guardarla en un archivo)."""
        casa = nucleo.charlas.casa(cid)
        c = casa.charla(cid)
        if not c:
            return JSONResponse({"error": "Esa charla ya no está."}, 404)
        m = casa.mensajes(cid, -1 if todo else 401)
        antes = not todo and len(m) > 400
        return {"charla": {**c, "temporal": casa is not a}, "mensajes": m[1:] if antes else m, "antes": antes}

    @r.post("/api/charla/{cid}")
    async def cambiar_charla(cid: str, req: Request):
        d, casa = await cuerpo(req), nucleo.charlas.casa(cid)
        if d.get("borrar"):
            casa.borrar_charla(cid)
            await run_in_threadpool(nucleo.charlas.limpiar_fotos)
            return {"ok": True}
        if d.get("version"):
            casa.elegir_version(cid, _num(d["version"]))
        if d.get("pagina") and casa.charla(cid):
            casa.agregar_mensaje(cid, "yo", str(d.get("dije") or "Cambié la página.")[:300])
            casa.agregar_mensaje(cid, "timai", "Listo.\n\n```html\n" + str(d["pagina"])[:2_000_000].strip() + "\n```", {"a_mano": True})
        return {"charla": casa.cambiar_charla(cid, str(d.get("titulo") or ""), d.get("fijada"), None if d.get("proyecto") is None else str(d["proyecto"]))}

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
        titulo, pedido = (EJEMPLOS[eid][k] for k in ("titulo", "pedido"))
        codigo = pagina_ejemplo(eid)
        c = a.crear_charla(titulo)
        a.agregar_mensaje(c["id"], "yo", pedido)
        a.agregar_mensaje(c["id"], "timai", f"Página de ejemplo: ya funciona. Pedime cualquier cambio, o tocá **Señalar** y mostrame qué parte.\n\n```html\n{codigo}\n```")
        return {"charla": c["id"]}

    @r.post("/api/vestir")
    async def vestir(req: Request):
        """Le pone fotos, íconos y letras de verdad a una página, para mostrarla o bajarla (ver vestidor.py)."""
        codigo = str((await cuerpo(req)).get("codigo") or "")[:2_000_000]
        return await hacer(lambda: {"codigo": nucleo.vestidor.vestir(codigo)})

    @r.post("/api/fotos")
    async def guardar_foto(req: Request):
        """Una foto de la persona para su página: queda en esta PC (ver fotos.py)."""
        foto = (await cuerpo(req)).get("foto")
        return await run_in_threadpool(con_error, lambda: {"marca": nucleo.fotos.guardar(foto)})

    @r.post("/api/reparar")
    async def reparar(req: Request):
        """Arregla una página que salió con un error (la app lo pide sola, una vez por página)."""
        d = await cuerpo(req)

        def hacerlo():
            ia = nucleo.proveedor()
            return {"codigo": mente.reparar(ia, str(d.get("codigo") or "")[:60_000], d.get("fallas") or "") if ia else ""}
        return await hacer(hacerlo)

    @r.get("/api/looks")
    def looks():
        return {"looks": creativo.looks()}

    # ------------------------------------------------------------- conectores (Notion, Trello, Dropbox…)
    @r.get("/api/conectores")
    def ver_conectores(req: Request):
        return {**nucleo.conectores.mapa(), "cuentas_aca": nucleo.conectores.sirve_en(req.url.port)}

    @r.post("/api/conectores/{cid}/{que}")
    async def usar_conector(cid: str, que: str, req: Request):
        d, con = await cuerpo(req), nucleo.conectores

        def hacerlo():
            if que == "conectar":
                if not con.sirve_en(req.url.port):
                    raise ErrorMente("Otro programa está usando el lugar de Timai en esta PC. Reiniciá la compu y probá de nuevo.")
                return con.conectar(cid)
            if que == "desconectar":
                return con.desconectar(cid)
            if que == "agregar":
                return con.agregar(d.get("nombre"), d.get("url"))
            if que == "enviar":
                return con.enviar(cid, str(d.get("titulo") or ""), str(d.get("texto") or ""))
            raise ErrorMente("No conozco esa acción.")
        return await hacer(hacerlo)

    # ------------------------------------------------------------- tus cosas: llevártelas o borrarlas
    @r.get("/api/mis-cosas")
    def mis_cosas():
        return a.todo()

    @r.post("/api/mis-cosas/borrar")
    def borrar_mis_cosas():
        a.borrar_todo()
        nucleo.charlas.limpiar_fotos()
        nucleo.eventos.publicar("charlas", {})
        return {"ok": True}

    # ------------------------------------------------------------- modo Empresa (negocio.py)
    @r.get("/api/negocio")
    def negocio(mes: str = ""):
        return nucleo.negocio.foto(mes)

    @r.get("/api/negocio/planilla")
    def negocio_planilla():
        return Response(nucleo.negocio.planilla(), media_type="text/csv; charset=utf-8", headers={"Cache-Control": "no-store"})

    @r.get("/api/negocio/copias")
    def negocio_copias():
        return nucleo.negocio.copias()

    @r.get("/api/negocio/volver")
    def negocio_volver():
        return {"volver": nucleo.negocio.quietos()}

    @r.get("/api/negocio/persona/{cid}")
    def negocio_persona(cid: int):
        return {"movimientos": nucleo.negocio.movimientos(contacto=cid)}

    @r.post("/api/negocio/{que}")
    async def negocio_hacer(que: str, req: Request):
        d, n = await cuerpo(req), nucleo.negocio
        hoja = {"escribir": lambda: n.escribir(d.get("texto")), "borrar": lambda: n.borrar(d["id"]) and {}, "cambiar": lambda: n.cambiar(**d),
                "anotar": lambda: {"id": n.anotar_ficha(**d)}, "vender": lambda: precios.vender(n, **d), "traer": lambda: delcelular.traer(n, str(d.get("texto") or "")), "destraer": lambda: delcelular.deshacer(n, d["lote"]), "precios": lambda: precios.cargar(n, d.get("lista") or ()),
                "cuotas": lambda: n.poner_cuotas(**d) and {}, "contacto": lambda: n.guardar_contacto(**d), "borrar-contacto": lambda: n.borrar_contacto(d["id"]), "producto": lambda: n.guardar_producto(**d),
                "copiar": lambda: {"ruta": n.copiar(), "error": n.error_copia}, "recuperar": lambda: {"cuantos": n.recuperar(str(d.get("texto") or ""))},
                "borrar-producto": lambda: n.borrar_producto(d["id"]), "receta": lambda: n.guardar_receta(**d), "insumo": lambda: n.guardar_insumo(**d), "insumos": lambda: n.guardar_insumos(d["lista"]), "borrar-insumo": lambda: n.borrar_insumo(d["id"]), "nota": lambda: n.anotar_pedido(d["texto"]) if d.pop("pedido", 0) else {"id": n.guardar_nota(**d)}, "completar-pedido": lambda: n.completar_pedido(**d), "mirar-pedido": lambda: n.mirar_pedido(d["id"]), "vender-pedido": lambda: n.vender_pedido(**d), "no-repetir": lambda: n.no_repetir(d["id"]), "borrar-nota": lambda: n.borrar_nota(d["id"]), "meta": lambda: n.poner_meta(d.get("monto")),
                "contar-caja": lambda: n.contar_caja(round(float(d["monto"]) * 100), bool(d.get("ajustar"))), "fijo": lambda: {"id": n.guardar_fijo(**d)}, "borrar-fijo": lambda: n.borrar_fijo(d["id"]), "presupuesto": lambda: n.presupuesto_hecho(d.get("para"), d.get("items")), "pagar-fijo": lambda: n.pagar_fijo(d["id"])}.get(que)
        if not hoja:
            return JSONResponse({"error": "No existe."}, 404)

        def correr():
            try:
                return {"ok": True, **(hoja() or {})}
            except (TypeError, KeyError, ValueError):
                raise ErrorNegocio("Falta algún dato.")
        return await hacer(correr)

    # ------------------------------------------------------------- memoria
    @r.get("/api/memoria")
    def memoria():
        return {"memoria": a.memoria()}

    @r.post("/api/memoria")
    async def cambiar_memoria(req: Request):
        d = await cuerpo(req)
        return {"memoria": a.olvidar(_num(d["olvidar"])) if d.get("olvidar") else a.recordar(str(d.get("texto") or ""))}

    # ------------------------------------------------------------- proyectos
    @r.get("/api/proyectos")
    def proyectos():
        return {"proyectos": a.proyectos(), "base": str(taller.carpeta_base())}

    @r.post("/api/proyectos")
    async def crear_proyecto(req: Request):
        d = await cuerpo(req)

        def crear():
            ejemplo = d["ejemplo"] if str(d.get("ejemplo")) in EJEMPLOS else None
            nombre = str(d.get("nombre") or "").strip() or (EJEMPLOS[ejemplo]["titulo"] if ejemplo else "")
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
        try:
            hay, cortado = nucleo.taller.arbol(pid)
            archivos, falta = [x for x in hay if not x["carpeta"]], ""
        except (ErrorTaller, OSError) as e:
            archivos, cortado, falta = [], False, str(e)
        return {"proyecto": p, "charlas": a.charlas("chat", pid), "disenos": a.disenos(pid), "archivos": archivos, "cortado": cortado, "falta": falta}

    @r.post("/api/proyectos/{pid}/sumar")
    async def sumar_archivo(pid: str, req: Request, nombre: str = "archivo"):
        """Copia a la carpeta del proyecto un archivo que se soltó en la ventana."""
        datos = bytearray()
        async for trozo in req.stream():
            datos += trozo
            if len(datos) > 100_000_000:
                return JSONResponse({"error": f"«{nombre[:80]}» es muy grande. Copialo vos a la carpeta del proyecto."}, 400)

        def copiar():
            ruta, nuevo = nucleo.taller.sumar(pid, nombre, bytes(datos))
            return {"ruta": ruta, "nuevo": nuevo}
        return await hacer(copiar)

    @r.post("/api/proyectos/{pid}")
    async def cambiar_proyecto(pid: str, req: Request):
        d = await cuerpo(req)

        def cambiar():
            if d.get("borrar"):
                a.borrar_proyecto(pid)
                return {"ok": True}
            if d.get("carpeta"):
                d["carpeta"] = taller.validar_carpeta(d["carpeta"])
            nombre = str(d.get("nombre") or "").strip() or None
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
            elif que == "rehacer":
                return {"contenido": t.rehacer(pid, ruta)}
            elif que == "renombrar":
                t.renombrar(pid, ruta, str(d.get("nueva") or ""))
            elif que == "borrar":
                t.borrar(pid, ruta)
            elif que == "carpeta":
                t.crear_carpeta(pid, ruta)
            elif que == "mostrar":
                t.mostrar(pid)
            elif que == "abrir":
                return {"ok": True, "nota": t.abrir(pid, ruta)}
            else:
                raise ErrorTaller("No conozco esa acción.")
            return {"ok": True}
        return await hacer(hacerlo)

    @r.get("/vista/{ficha}/{pid}/{ruta:path}")
    def vista(ficha: str, pid: str, ruta: str):
        if not secrets.compare_digest(ficha, FICHA_VISTA):
            return JSONResponse({"error": "no"}, 404)
        if pid == "suelta":   # una página de una charla, para verla grande en el navegador
            return HTMLResponse(sueltas[ruta], headers=AISLADA) if ruta in sueltas else JSONResponse({"error": "No existe"}, 404, headers=AISLADA)
        try:
            p = nucleo.taller.ruta(pid, ruta or "index.html")
        except ErrorTaller:
            p = None
        if not p or not p.is_file() or taller.SECRETO.search(ruta.replace("\\", "/")):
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

    # ------------------------------------------------------------- navegador (ver navegador.py)
    sueltas = {}
    para_repasar = {}

    @r.post("/api/navegador/vista")
    async def pagina_suelta(req: Request):
        d = await cuerpo(req)
        if len(sueltas) >= 8:
            sueltas.pop(next(iter(sueltas)))
        clave = secrets.token_urlsafe(9)
        sueltas[clave] = str(d.get("codigo") or "")[:8_000_000]
        return {"url": f"/vista/{FICHA_VISTA}/suelta/{clave}"}

    @r.post("/api/navegador/abrir")
    async def abrir_navegador(req: Request):
        d = await cuerpo(req)
        url = str(d.get("url") or "")[:4000]
        if url and not url.startswith(("https://", "http://", f"/vista/{FICHA_VISTA}/")):
            return JSONResponse({"error": "Esa dirección no se puede abrir."}, 400)
        if not nucleo.config.get("navegador").get("activado"):
            return JSONResponse({"error": "Primero activá el navegador."}, 403)
        return await hacer(lambda: nucleo.navegador.abrir(req.url.port, url, "claro" if d.get("tema") == "claro" else "oscuro",
                                                          str(d.get("pedido") or "")[:1500], nucleo.config.get("navegador").get("modo", "costado")) or {"ok": True})

    @r.post("/api/navegador/mudar")
    async def mudar_navegador(req: Request):
        """Lo pasa del costado a una ventana aparte, o al revés, con la página que se estaba viendo."""
        d = await cuerpo(req)
        modo, url = "aparte" if d.get("modo") == "aparte" else "costado", str(d.get("url") or "")[:4000]
        if url and not url.startswith("https://"):
            url = ""

        def mudar():
            nucleo.config.actualizar({"navegador": {"modo": modo}})
            nucleo.navegador.cerrar()
            nucleo.navegador.abrir(req.url.port, url, "claro" if d.get("tema") == "claro" else "oscuro", "", modo)
            return {"ok": True}
        return await hacer(mudar)

    @r.post("/api/navegador/pendiente")
    def navegador_pendiente():
        pedido, nucleo.navegador.pendiente = nucleo.navegador.pendiente, ""
        return {"pedido": pedido}

    @r.post("/api/navegador/paso")
    async def navegador_paso(req: Request):
        """Timai navega por vos: mira la página y elige el próximo paso (piloto.py)."""
        d = await cuerpo(req)

        def pensar():
            ia = nucleo.proveedor()
            if not ia:
                raise ErrorIA("Para esto necesito la IA: iniciá sesión con tu cuenta de Timai.")
            return piloto.paso(ia, d)
        return await hacer(pensar)

    @r.post("/api/navegador/app")
    async def volver_a_la_app(req: Request):
        """Desde la columna del navegador: abre una sección en la ventana grande."""
        hash_ = str((await cuerpo(req)).get("hash") or "")
        if re.fullmatch(r"#/[\w/-]{0,80}", hash_) or not hash_:
            if nucleo.a_la_app({"ir": hash_}):
                await run_in_threadpool(manos_pc.timai_al_frente)
                return {"ok": True}
            await run_in_threadpool(abrir_ventana, f"http://127.0.0.1:{req.url.port}/{hash_}")
        return {"ok": True}

    @r.get("/api/navegador/sitios")
    def sitios():
        return a.sitios()

    @r.post("/api/navegador/sitios")
    async def anotar_sitio(req: Request):
        d = await cuerpo(req)
        if "olvidar" in d:
            a.olvidar_sitios(d["olvidar"][:200] if isinstance(d["olvidar"], str) else "")
            return a.sitios()
        url, sitio = _sitio(d.get("url"))
        if not url:
            return JSONResponse({"error": "Esa página no se puede guardar."}, 400)
        titulo = " ".join(str(d.get("titulo") or "").split())[:120] or sitio
        if "favorito" in d:
            a.favorito(url, sitio, titulo, bool(d["favorito"]))
            return {**a.sitios(), "url": url}
        else:
            a.visitar(url, sitio, titulo)
        return a.sitios()

    @r.post("/api/navegador/estudiar")
    async def estudiar_pagina(req: Request):
        """El texto de una página, camino a las tarjetas de Repaso: lo deja la columna del navegador y lo toma la ventana grande, una sola vez."""
        d = await cuerpo(req)
        if d.get("tomar"):
            hay = dict(para_repasar)
            para_repasar.clear()
            return hay
        para_repasar.update(titulo=" ".join(str(d.get("titulo") or "").split())[:200], texto=str(d.get("texto") or "")[:100_000])
        return {"ok": True}

    @r.get("/api/navegador/inspiracion")
    def inspiracion():
        return {"guardadas": a.inspiracion()}

    @r.post("/api/navegador/inspiracion")
    async def guardar_inspiracion(req: Request):
        d = await cuerpo(req)
        if d.get("sacar"):
            a.sacar_inspiracion(_num(d["sacar"]))
        elif re.match(r"https?://[^/\s]", str(d.get("url") or "")):
            foto = str(d.get("foto") or "")
            colores = lambda k: [c for c in d.get(k) or [] if re.fullmatch(r"#[0-9a-f]{6}", str(c))][:6]   # noqa: E731
            a.guardar_inspiracion(d["url"][:2000], {
                "titulo": str(d.get("titulo") or "")[:120], "fondos": colores("fondos"), "textos": colores("textos"),
                "letras": [str(x)[:80] for x in d.get("letras") or []][:6],
                "foto": foto if len(foto) < 600_000 and re.fullmatch(r"data:image/jpeg;base64,[A-Za-z0-9+/=]+", foto) else ""})
            nucleo.eventos.publicar("inspiracion", {})
        return {"ok": True}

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
        return {"id": await run_in_threadpool(a.guardar_diseno, str(d.get("id") or ""), str(d.get("nombre") or "Diseño"),
                                              diseno.limpiar(d.get("datos") or {}), mini, str(d.get("proyecto") or ""))}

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

    # ------------------------------------------------------------- repaso: tarjetas para estudiar
    estudio = repaso.Repaso(a)

    def con_error(fn):
        try:
            return fn()
        except ValueError as e:
            return JSONResponse({"error": str(e)}, 400)

    @r.get("/api/mazos")
    def mazos():
        return {"mazos": estudio.lista()}

    @r.get("/api/mazos/{mid}")
    def un_mazo(mid: str):
        return estudio.uno(mid) or JSONResponse({"error": "Ese mazo ya no está."}, 404)

    @r.post("/api/mazos")
    async def guardar_mazo(req: Request):
        d = await cuerpo(req)
        return await run_in_threadpool(con_error, lambda: {"id": estudio.guardar(str(d.get("id") or ""), d.get("nombre"), d.get("tarjetas"))})

    @r.post("/api/mazos/escrito")
    async def entender_escrito(req: Request):
        return {"escrito": repaso.entender_escrito((await cuerpo(req)).get("texto"), estudio.hoy())}

    @r.post("/api/mazos/{mid}/escrito")
    async def poner_escrito(mid: str, req: Request):
        dia = (await cuerpo(req)).get("dia")
        return await run_in_threadpool(con_error, lambda: (estudio.escrito(mid, dia if isinstance(dia, str) else ""), {"ok": True})[1])

    @r.post("/api/mazos/leer")
    async def leer_mazo(req: Request):
        tarjetas, sueltos = repaso.leer_lista((await cuerpo(req)).get("texto"))
        return {"tarjetas": tarjetas, "sueltos": sueltos[:20]}

    @r.post("/api/mazos/pedir")
    async def pedir_mazo(req: Request):
        d = await cuerpo(req)
        n = d.get("cuantas")
        return await hacer(lambda: nucleo.charlas.tarjetas(str(d.get("tema") or ""), str(d.get("apuntes") or ""), n if type(n) is int else 12, d["ya"] if isinstance(d.get("ya"), list) else ()))

    @r.post("/api/mazos/{mid}/respuesta")
    async def responder_mazo(mid: str, req: Request):
        d = await cuerpo(req)
        return await run_in_threadpool(con_error, lambda: {"tarjeta": estudio.responder(mid, d.get("tarjeta"), d.get("nota"))})

    @r.post("/api/mazos/{mid}/borrar")
    def borrar_mazo(mid: str):
        a.borrar_mazo(mid)
        return {"ok": True}

    # ------------------------------------------------------------- piezas 3D
    @r.get("/api/piezas")
    def piezas():
        return {"piezas": a.piezas()}

    @r.get("/api/piezas/{pid}")
    def una_pieza(pid: str):
        return a.pieza(pid) or JSONResponse({"error": "Esa pieza ya no está."}, 404)

    @r.post("/api/piezas")
    async def guardar_pieza(req: Request):
        d = await cuerpo(req)
        mini = str(d.get("miniatura") or "")
        datos = pieza.limpiar(d.get("datos"))
        if not datos["cuerpos"]:
            return JSONResponse({"error": "La pieza está vacía."}, 400)
        return {"id": await run_in_threadpool(a.guardar_pieza, str(d.get("id") or ""), datos, mini if re.fullmatch(r"data:image/(?:png|jpeg|webp);base64,[A-Za-z0-9+/=]{1,400000}", mini) else "")}

    @r.post("/api/piezas/pedir")
    async def pedir_pieza(req: Request):
        d = await cuerpo(req)
        return await hacer(lambda: {"datos": nucleo.charlas.modelar(str(d.get("pedido") or ""), d.get("datos"), str(d.get("problema") or ""))})

    @r.post("/api/piezas/abrir")
    async def abrir_pieza(req: Request, nombre: str = "Pieza"):
        """Guarda el 3MF en Descargas y lo abre con el programa de la impresora que tenga la PC."""
        datos = await req.body()
        if not datos.startswith(b"PK") or len(datos) > 200_000_000:
            return JSONResponse({"error": "Ese archivo no es una pieza."}, 400)

        def abrir():
            ruta = pieza.archivo(nucleo.asistente._carpeta("Downloads") / "Piezas de Timai", nombre, datos)
            try:
                nucleo.asistente._lanzar(ruta)
            except OSError:
                return {"abierto": False, "texto": f"La guardé en Descargas, en «Piezas de Timai», como «{ruta.name}». Para abrirla hace falta Bambu Studio."}
            return {"abierto": True, "texto": f"Abriendo «{ruta.name}». También queda en Descargas, en «Piezas de Timai»."}
        return await hacer(abrir)

    @r.post("/api/piezas/{pid}/borrar")
    def borrar_pieza(pid: str):
        a.borrar_pieza(pid)
        return {"ok": True}

    # ------------------------------------------------------------- tareas programadas (viven en el servidor de Timai)
    @r.post("/api/recordatorios/celular")
    async def recordatorios_al_celular(req: Request):
        """Prende o apaga que lleguen al celular con la PC apagada. Si el servidor no contesta, queda como estaba."""
        antes, prender = bool(nucleo.config.get("asistente").get("al_celular")), bool((await cuerpo(req)).get("prender"))
        nucleo.config.actualizar({"asistente": {"al_celular": prender}})
        r = await hacer(nucleo.relay.respaldar)
        if not isinstance(r, dict):
            nucleo.config.actualizar({"asistente": {"al_celular": antes}})
            return r
        return {**r, "prendido": prender}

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
        return await hacer(lambda: {"texto": modelo_propio.charlar(nucleo.config, d["mensajes"] if isinstance(d.get("mensajes"), list) else [])})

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
