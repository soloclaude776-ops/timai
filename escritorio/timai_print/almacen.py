"""Todo lo que el usuario crea en Timai Desktop: charlas, proyectos, diseños, memoria y versiones de archivos.

Vive en %APPDATA%\\TimaiPrint\\timai.db (SQLite). No sale de esta PC.
"""

import json
import sqlite3
import threading
import time
import unicodedata
import uuid
from pathlib import Path

ESQUEMA = """
CREATE TABLE IF NOT EXISTS proyectos(id TEXT PRIMARY KEY, nombre TEXT NOT NULL, instrucciones TEXT DEFAULT '',
  carpeta TEXT DEFAULT '', creado REAL, tocado REAL);
CREATE TABLE IF NOT EXISTS charlas(id TEXT PRIMARY KEY, titulo TEXT, tipo TEXT DEFAULT 'chat', proyecto_id TEXT,
  fijada INTEGER DEFAULT 0, creado REAL, tocado REAL);
CREATE TABLE IF NOT EXISTS mensajes(id INTEGER PRIMARY KEY AUTOINCREMENT, charla_id TEXT NOT NULL, rol TEXT, texto TEXT,
  extra TEXT, creado REAL);
CREATE INDEX IF NOT EXISTS i_mensajes ON mensajes(charla_id, id);
CREATE TABLE IF NOT EXISTS disenos(id TEXT PRIMARY KEY, nombre TEXT, proyecto_id TEXT, datos TEXT, miniatura TEXT,
  creado REAL, tocado REAL);
CREATE TABLE IF NOT EXISTS piezas(id TEXT PRIMARY KEY, nombre TEXT, datos TEXT, miniatura TEXT, creado REAL, tocado REAL);
CREATE TABLE IF NOT EXISTS mazos(id TEXT PRIMARY KEY, nombre TEXT, datos TEXT, creado REAL, tocado REAL);
CREATE TABLE IF NOT EXISTS escritos(mazo TEXT PRIMARY KEY, dia TEXT);
CREATE TABLE IF NOT EXISTS inspiracion(id INTEGER PRIMARY KEY AUTOINCREMENT, url TEXT, datos TEXT, creado REAL);
CREATE TABLE IF NOT EXISTS sitios(url TEXT PRIMARY KEY, sitio TEXT, titulo TEXT, favorito INTEGER DEFAULT 0, visto REAL DEFAULT 0);
CREATE TABLE IF NOT EXISTS memoria(id INTEGER PRIMARY KEY AUTOINCREMENT, texto TEXT, creado REAL);
CREATE TABLE IF NOT EXISTS versiones(id INTEGER PRIMARY KEY AUTOINCREMENT, proyecto_id TEXT, ruta TEXT, contenido TEXT,
  creado REAL);
"""


# De la última respuesta para atrás: cada mensaje sabe cuál fue el anterior (padre) y la charla, cuál es el último (hoja).
# Así rehacer o editar abre otra rama y no se pierde nada.
CAMINO = """WITH RECURSIVE camino(id, padre) AS (
  SELECT id, padre FROM mensajes WHERE id=(SELECT hoja FROM charlas WHERE id=?)
  UNION ALL SELECT m.id, m.padre FROM mensajes m JOIN camino c ON m.id=c.padre)
SELECT m.*, (SELECT GROUP_CONCAT(h.id) FROM mensajes h WHERE h.charla_id=m.charla_id AND h.padre IS m.padre AND h.rol=m.rol) AS hermanos
FROM camino c JOIN mensajes m ON m.id=c.id ORDER BY m.id DESC LIMIT ?"""


def nuevo_id():
    return uuid.uuid4().hex[:12]


def _entran(args):
    """SQLite guarda hasta 64 bits: un número más grande es un id que no existe, no un error."""
    tope = 2 ** 63 - 1
    return [max(-tope, min(tope, a)) if type(a) is int else a for a in args]


class _Llanas(dict):
    """Cada letra rara, sin tilde. Se calcula una vez sola: buscar pasa por todos los mensajes."""
    def __missing__(self, n):
        self[n] = r = "".join(c for c in unicodedata.normalize("NFD", chr(n)) if not unicodedata.combining(c)).lower()
        return r


_LLANAS = _Llanas()


def limpio(texto):
    """Minúsculas y sin tildes, para que «cronometro» encuentre «cronómetro»."""
    t = (texto or "").lower()
    if t.isascii():
        return t
    for a, b in ("áa", "ée", "íi", "óo", "úu", "ñn"):   # casi siempre es solo esto, y así es mucho más rápido
        t = t.replace(a, b)
    return t if t.isascii() else t.translate(_LLANAS)


def _como(texto):
    """Para LIKE con ESCAPE: que «50%» o «mi_archivo» se busquen tal cual."""
    return "%" + limpio(texto).replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def pedazo(texto, busca, largo=110):
    """El renglón donde aparece lo que se buscó."""
    llano = " ".join((texto or "").split())
    i = limpio(llano).find(limpio(busca))
    if i < 0:
        return ""
    ini = max(0, i - largo // 3)
    return ("…" if ini else "") + llano[ini:ini + largo].strip() + ("…" if ini + largo < len(llano) else "")


class Almacen:
    def __init__(self, archivo: Path | None):
        """Sin archivo vive en memoria: es lo que usan las charlas temporales."""
        if archivo:
            archivo.parent.mkdir(parents=True, exist_ok=True)
        self.roto = ""
        self._lock = threading.RLock()
        try:
            self._preparar(archivo)
        except sqlite3.DatabaseError as e:
            if not archivo or isinstance(e, sqlite3.OperationalError):   # abierta por otro programa, sin permiso…: no está dañada
                raise
            try:
                self._db.close()
            except (AttributeError, sqlite3.Error):
                pass
            self.roto = f"{archivo.stem}.rota-{time.strftime('%Y%m%d-%H%M%S')}{archivo.suffix}"   # nunca se borra: queda al lado
            for cola in ("", "-wal", "-shm"):
                p = archivo.with_name(archivo.name + cola)
                if p.exists():
                    p.rename(archivo.with_name(self.roto + cola))
            self._preparar(archivo)

    def _preparar(self, archivo):
        self._db = sqlite3.connect(archivo or ":memory:", check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._db.create_function("limpio", 1, limpio, deterministic=True)
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.executescript(ESQUEMA)
        self._al_dia()
        self._db.commit()

    def _al_dia(self):
        """Agrega lo que les falta a las bases de versiones anteriores."""
        faltan = [(t, col, llenar) for t, col, llenar in (
            ("mensajes", "padre", "UPDATE mensajes SET padre=(SELECT MAX(a.id) FROM mensajes a WHERE a.charla_id=mensajes.charla_id AND a.id<mensajes.id)"),
            ("charlas", "hoja", "UPDATE charlas SET hoja=(SELECT MAX(id) FROM mensajes WHERE charla_id=charlas.id)"),
        ) if col not in {c["name"] for c in self._leer(f"PRAGMA table_info({t})")}]
        if faltan:   # todo junto: si se corta la luz en el medio, no queda por la mitad
            self._db.commit()
            self._db.execute("BEGIN IMMEDIATE")
            for tabla, columna, llenar in faltan:
                self._db.execute(f"ALTER TABLE {tabla} ADD COLUMN {columna} INTEGER")
                self._db.execute(llenar)
            self._db.commit()

    def _leer(self, sql, *args):
        with self._lock:
            return [dict(f) for f in self._db.execute(sql, _entran(args)).fetchall()]

    def _uno(self, sql, *args):
        filas = self._leer(sql, *args)
        return filas[0] if filas else None

    def _hacer(self, sql, *args):
        with self._lock, self._db:
            return self._db.execute(sql, _entran(args)).lastrowid

    # ---------------------------------------------------------------- proyectos
    def proyectos(self):
        return self._leer("SELECT p.*, (SELECT COUNT(*) FROM charlas c WHERE c.proyecto_id=p.id AND c.tipo='chat') AS charlas, "
                          "(SELECT COUNT(*) FROM disenos d WHERE d.proyecto_id=p.id) AS disenos "
                          "FROM proyectos p ORDER BY tocado DESC")

    def proyecto(self, pid):
        return self._uno("SELECT * FROM proyectos WHERE id=?", pid or "")

    def crear_proyecto(self, nombre, instrucciones="", carpeta=""):
        pid, t = nuevo_id(), time.time()
        self._hacer("INSERT INTO proyectos VALUES(?,?,?,?,?,?)", pid, nombre[:80], instrucciones[:8000], carpeta, t, t)
        return self.proyecto(pid)

    def cambiar_proyecto(self, pid, **campos):
        for clave in ("nombre", "instrucciones", "carpeta"):
            if campos.get(clave) is not None:
                self._hacer(f"UPDATE proyectos SET {clave}=?, tocado=? WHERE id=?", str(campos[clave])[:8000], time.time(), pid)
        return self.proyecto(pid)

    def tocar_proyecto(self, pid):
        self._hacer("UPDATE proyectos SET tocado=? WHERE id=?", time.time(), pid)

    def borrar_proyecto(self, pid):
        """Saca el proyecto de Timai (con sus charlas). Los archivos de la carpeta quedan donde están."""
        with self._lock, self._db:
            self._db.execute("DELETE FROM mensajes WHERE charla_id IN (SELECT id FROM charlas WHERE proyecto_id=?)", (pid,))
            self._db.execute("DELETE FROM charlas WHERE proyecto_id=?", (pid,))
            self._db.execute("UPDATE disenos SET proyecto_id=NULL WHERE proyecto_id=?", (pid,))
            self._db.execute("DELETE FROM versiones WHERE proyecto_id=?", (pid,))
            self._db.execute("DELETE FROM proyectos WHERE id=?", (pid,))

    # ---------------------------------------------------------------- charlas
    def charlas(self, tipo="chat", proyecto_id=None, buscar="", limite=60):
        sql, args = "SELECT * FROM charlas WHERE tipo=?", [tipo]
        if proyecto_id:
            sql += " AND proyecto_id=?"
            args.append(proyecto_id)
        if buscar:
            b = _como(buscar)
            sql += (" AND (limpio(titulo) LIKE ? ESCAPE '\\' OR id IN (SELECT charla_id FROM mensajes WHERE limpio(texto) LIKE ? ESCAPE '\\'))")
            args += [b, b]
        return self._leer(sql + " ORDER BY fijada DESC, tocado DESC LIMIT ?", *args, limite)

    def charla(self, cid):
        return self._uno("SELECT * FROM charlas WHERE id=?", cid or "")

    def crear_charla(self, titulo, tipo="chat", proyecto_id=None):
        cid, t = nuevo_id(), time.time()
        self._hacer("INSERT INTO charlas(id,titulo,tipo,proyecto_id,fijada,creado,tocado) VALUES(?,?,?,?,0,?,?)", cid, titulo[:80], tipo, proyecto_id, t, t)
        return self.charla(cid)

    def cambiar_charla(self, cid, titulo=None, fijada=None, proyecto_id=None):
        if titulo:
            self._hacer("UPDATE charlas SET titulo=? WHERE id=?", titulo[:80], cid)
        if fijada is not None:
            self._hacer("UPDATE charlas SET fijada=? WHERE id=?", int(bool(fijada)), cid)
        if proyecto_id is not None:
            self._hacer("UPDATE charlas SET proyecto_id=? WHERE id=?", proyecto_id or None, cid)
        return self.charla(cid)

    def borrar_charla(self, cid):
        with self._lock, self._db:
            self._db.execute("DELETE FROM mensajes WHERE charla_id=?", (cid,))
            self._db.execute("DELETE FROM charlas WHERE id=?", (cid,))

    def borrar_todo(self):
        """Todas las charlas y lo que Timai recuerda. Los proyectos y los diseños quedan."""
        with self._lock, self._db:
            for sql in ("DELETE FROM mensajes", "DELETE FROM charlas", "DELETE FROM memoria"):
                self._db.execute(sql)

    def todo(self):
        """Charlas y memoria, para que la persona se las lleve en un archivo."""
        return {"tarjetas": [{"nombre": m["nombre"], "tarjetas": [[t["p"], t["r"]] for t in m["tarjetas"]]} for m in self.mazos()], "memoria": [m["texto"] for m in self.memoria(-1)], "charlas": [
            {"titulo": c["titulo"], "creado": c["creado"], "mensajes": [{"de": "vos" if m["rol"] == "yo" else "timai", "texto": m["texto"]} for m in self._leer(
                "SELECT rol, texto FROM mensajes WHERE charla_id=? ORDER BY id", c["id"])]} for c in self._leer("SELECT * FROM charlas ORDER BY creado")]}

    @staticmethod
    def _abrir(f):
        f["extra"] = json.loads(f["extra"]) if f["extra"] else {}
        if "hermanos" in f:
            f["hermanos"] = sorted(int(x) for x in str(f["hermanos"] or f["id"]).split(","))
        return f

    def mensajes(self, cid, limite=400):
        return [self._abrir(f) for f in reversed(self._leer(CAMINO, cid or "", limite))]

    def mensaje(self, cid, mid):
        f = self._uno("SELECT * FROM mensajes WHERE id=? AND charla_id=?", mid or 0, cid)
        return self._abrir(f) if f else None

    def hermanos(self, mid):
        """Las otras versiones de un mensaje (él incluido)."""
        return [f["id"] for f in self._leer("SELECT h.id FROM mensajes h JOIN mensajes m ON h.charla_id=m.charla_id AND h.padre IS m.padre "
                                            "AND h.rol=m.rol WHERE m.id=? ORDER BY h.id", mid)]

    def agregar_mensaje(self, cid, rol, texto, extra=None, padre=-1):
        """Sin `padre`, va después del último de la charla."""
        if padre == -1:
            padre = (self.charla(cid) or {}).get("hoja")
        mid = self._hacer("INSERT INTO mensajes(charla_id,rol,texto,extra,creado,padre) VALUES(?,?,?,?,?,?)", cid, rol, texto,
                          json.dumps(extra, ensure_ascii=False) if extra else None, time.time(), padre)
        self._hacer("UPDATE charlas SET tocado=?, hoja=? WHERE id=?", time.time(), mid, cid)
        return mid

    def poner_hoja(self, cid, mid):
        self._hacer("UPDATE charlas SET hoja=? WHERE id=?", mid, cid)

    def elegir_version(self, cid, mid):
        """Muestra esa versión del mensaje, con todo lo que vino después."""
        if not self.mensaje(cid, mid):
            return
        while h := self._uno("SELECT MAX(id) AS id FROM mensajes WHERE charla_id=? AND padre=?", cid, mid)["id"]:
            mid = h
        self.poner_hoja(cid, mid)

    def cambiar_mensaje(self, mid, texto, extra=None):
        self._hacer("UPDATE mensajes SET texto=?, extra=? WHERE id=?", texto, json.dumps(extra, ensure_ascii=False) if extra else None, mid)

    def con_fotos_mias(self):
        return [m["texto"] for m in self._leer("SELECT texto FROM mensajes WHERE texto LIKE '%mia:%'")]

    def con_paginas(self, limite=6):
        """Los últimos mensajes con una página o un dibujo, uno por charla."""
        return self._leer("SELECT m.charla_id AS charla, m.texto, m.creado FROM mensajes m JOIN charlas c ON c.id=m.charla_id "
                          "WHERE m.id IN (SELECT MAX(id) FROM mensajes WHERE rol='timai' AND (texto LIKE '%```html%' OR texto LIKE '%```svg%') "
                          "GROUP BY charla_id) AND c.tipo='chat' ORDER BY m.id DESC LIMIT ?", limite)

    def artes(self, cuantas=6):
        """Las últimas direcciones de arte que salieron, para que dos páginas seguidas no se parezcan."""
        return [e["arte"] for e in (json.loads(f["extra"]) for f in self._leer(
            "SELECT extra FROM mensajes WHERE rol='timai' AND extra LIKE '%\"arte\"%' ORDER BY id DESC LIMIT ?", cuantas)) if e.get("arte")]

    # ---------------------------------------------------------------- diseños
    def disenos(self, proyecto_id=None):
        sql = "SELECT id,nombre,proyecto_id,miniatura,tocado FROM disenos"
        return self._leer(sql + (" WHERE proyecto_id=?" if proyecto_id else "") + " ORDER BY tocado DESC LIMIT 200",
                          *([proyecto_id] if proyecto_id else []))

    def diseno(self, did):
        d = self._uno("SELECT * FROM disenos WHERE id=?", did)
        if d:
            d["datos"] = json.loads(d["datos"] or "{}")
        return d

    def guardar_diseno(self, did, nombre, datos, miniatura="", proyecto_id=None):
        t, texto = time.time(), json.dumps(datos, ensure_ascii=False)
        if did and self._uno("SELECT id FROM disenos WHERE id=?", did):
            self._hacer("UPDATE disenos SET nombre=?, datos=?, miniatura=?, proyecto_id=?, tocado=? WHERE id=?",
                        nombre[:80], texto, miniatura, proyecto_id or None, t, did)
        else:
            did = nuevo_id()
            self._hacer("INSERT INTO disenos VALUES(?,?,?,?,?,?,?)", did, nombre[:80], proyecto_id or None, texto, miniatura, t, t)
        return did

    def borrar_diseno(self, did):
        self._hacer("DELETE FROM disenos WHERE id=?", did)

    # ---------------------------------------------------------------- piezas 3D
    def piezas(self):
        return self._leer("SELECT id,nombre,miniatura,tocado FROM piezas ORDER BY tocado DESC LIMIT 200")

    def pieza(self, pid):
        p = self._uno("SELECT * FROM piezas WHERE id=?", pid)
        if p:
            p["datos"] = json.loads(p["datos"] or "{}")
        return p

    def guardar_pieza(self, pid, datos, miniatura=""):
        t, texto = time.time(), json.dumps(datos, ensure_ascii=False)
        if pid and self._uno("SELECT id FROM piezas WHERE id=?", pid):
            self._hacer("UPDATE piezas SET nombre=?, datos=?, miniatura=CASE WHEN ?='' THEN miniatura ELSE ? END, tocado=? WHERE id=?", datos["nombre"], texto, miniatura, miniatura, t, pid)
        else:
            pid = nuevo_id()
            self._hacer("INSERT INTO piezas VALUES(?,?,?,?,?,?)", pid, datos["nombre"], texto, miniatura, t, t)
        return pid

    def borrar_pieza(self, pid):
        self._hacer("DELETE FROM piezas WHERE id=?", pid)

    # ---------------------------------------------------------------- repaso (repaso.py)
    def junto(self):
        """Para leer, cambiar y guardar sin que otro pedido se meta en el medio."""
        return self._lock

    @staticmethod
    def _mazo(m):
        return {**{k: m[k] for k in ("id", "nombre", "tocado")}, "escrito": m["escrito"] or "", "tarjetas": json.loads(m["datos"] or "[]")}

    def mazos(self):
        return [self._mazo(m) for m in self._leer("SELECT m.*, (SELECT dia FROM escritos WHERE mazo=m.id) AS escrito FROM mazos m ORDER BY tocado DESC LIMIT 300")]

    def mazo(self, mid):
        m = self._uno("SELECT m.*, (SELECT dia FROM escritos WHERE mazo=m.id) AS escrito FROM mazos m WHERE id=?", mid)
        return m and self._mazo(m)

    def guardar_mazo(self, mid, nombre, tarjetas):
        t, texto = time.time(), json.dumps(tarjetas, ensure_ascii=False)
        if mid and self._uno("SELECT id FROM mazos WHERE id=?", mid):
            self._hacer("UPDATE mazos SET nombre=?, datos=?, tocado=? WHERE id=?", nombre, texto, t, mid)
        else:
            mid = nuevo_id()
            self._hacer("INSERT INTO mazos VALUES(?,?,?,?,?)", mid, nombre, texto, t, t)
        return mid

    def borrar_mazo(self, mid):
        self._hacer("DELETE FROM mazos WHERE id=?", mid)
        self._hacer("DELETE FROM escritos WHERE mazo=?", mid)

    def poner_escrito(self, mid, dia):
        if dia:
            self._hacer("INSERT OR REPLACE INTO escritos VALUES(?,?)", mid, dia)
        else:
            self._hacer("DELETE FROM escritos WHERE mazo=?", mid)

    # ---------------------------------------------------------------- memoria
    def memoria(self, limite=200):
        return self._leer("SELECT * FROM memoria ORDER BY id DESC LIMIT ?", limite)

    # ---------------------------------------------------------------- páginas guardadas como inspiración (navegador)
    def inspiracion(self):
        return [{"id": f["id"], "url": f["url"], **json.loads(f["datos"])} for f in self._leer("SELECT id,url,datos FROM inspiracion ORDER BY id DESC LIMIT 60")]

    def guardar_inspiracion(self, url, datos):
        self._hacer("DELETE FROM inspiracion WHERE url=?", url)
        self._hacer("INSERT INTO inspiracion(url,datos,creado) VALUES(?,?,?)", url, json.dumps(datos, ensure_ascii=False), time.time())

    def sacar_inspiracion(self, iid):
        self._hacer("DELETE FROM inspiracion WHERE id=?", iid)

    # ---------------------------------------------------------------- favoritos y últimos sitios del navegador. Quedan solo en la PC
    def sitios(self):
        """Los favoritos, por orden de llegada, y lo último que se vio: uno por sitio, sin repetir los favoritos."""
        favoritos = self._leer("SELECT url,sitio,titulo FROM sitios WHERE favorito>0 ORDER BY favorito LIMIT 60")
        van, ultimos = {f["url"] for f in favoritos}, {}
        for f in self._leer("SELECT url,sitio,titulo FROM sitios WHERE visto>0 ORDER BY visto DESC LIMIT 200"):
            if f["url"] not in van:
                ultimos.setdefault(f["sitio"], dict(f))
        return {"favoritos": [dict(f) for f in favoritos], "ultimos": list(ultimos.values())[:8]}

    def visitar(self, url, sitio, titulo):
        self._hacer("INSERT INTO sitios(url,sitio,titulo,visto) VALUES(?,?,?,?) ON CONFLICT(url) DO UPDATE SET titulo=excluded.titulo, visto=excluded.visto", url, sitio, titulo, time.time())
        self._hacer("DELETE FROM sitios WHERE favorito=0 AND url NOT IN (SELECT url FROM sitios ORDER BY visto DESC LIMIT 200)")

    def favorito(self, url, sitio, titulo, si):
        self._hacer("INSERT INTO sitios(url,sitio,titulo,favorito) VALUES(?,?,?,?) ON CONFLICT(url) DO UPDATE SET favorito=CASE WHEN excluded.favorito=0 THEN 0 WHEN favorito>0 THEN favorito ELSE excluded.favorito END",
                    url, sitio, titulo, time.time() if si else 0)
        self._hacer("DELETE FROM sitios WHERE favorito=0 AND visto=0")

    def olvidar_sitios(self, sitio=""):
        """Lo visitado: todo, o lo de un sitio. Los favoritos quedan."""
        self._hacer("UPDATE sitios SET visto=0 WHERE sitio=? OR ?=''", sitio, sitio)
        self._hacer("DELETE FROM sitios WHERE favorito=0 AND visto=0")

    def recordar(self, texto):
        texto = " ".join(texto.split())[:300]
        if texto and not self._uno("SELECT id FROM memoria WHERE texto=?", texto):
            self._hacer("INSERT INTO memoria(texto,creado) VALUES(?,?)", texto, time.time())
        return self.memoria()

    def olvidar(self, mid):
        self._hacer("DELETE FROM memoria WHERE id=?", mid)
        return self.memoria()

    # ---------------------------------------------------------------- versiones de archivos (para deshacer)
    def guardar_version(self, pid, ruta, contenido):
        """`contenido` None = el archivo no existía."""
        self._hacer("INSERT INTO versiones(proyecto_id,ruta,contenido,creado) VALUES(?,?,?,?)", pid, ruta, contenido, time.time())
        self._hacer("DELETE FROM versiones WHERE proyecto_id=? AND id NOT IN "
                    "(SELECT id FROM versiones WHERE proyecto_id=? ORDER BY id DESC LIMIT 300)", pid, pid)

    def sacar_version(self, pid, ruta):
        v = self._uno("SELECT * FROM versiones WHERE proyecto_id=? AND ruta=? ORDER BY id DESC LIMIT 1", pid, ruta)
        if v:
            self._hacer("DELETE FROM versiones WHERE id=?", v["id"])
        return v

    def buscar(self, texto):
        b = _como(texto)
        charlas = self.charlas(buscar=texto, limite=12)
        for c in charlas:
            m = self._uno("SELECT id, texto FROM mensajes WHERE charla_id=? AND limpio(texto) LIKE ? ESCAPE '\\' ORDER BY id DESC LIMIT 1", c["id"], b)
            c["pedazo"], c["mensaje"] = (pedazo(m["texto"], texto), m["id"]) if m else ("", None)
        return {"charlas": charlas,
                "proyectos": self._leer("SELECT id,nombre FROM proyectos WHERE limpio(nombre) LIKE ? ESCAPE '\\' LIMIT 8", b),
                "disenos": self._leer("SELECT id,nombre FROM disenos WHERE limpio(nombre) LIKE ? ESCAPE '\\' LIMIT 8", b)}
