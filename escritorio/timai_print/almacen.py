"""Todo lo que el usuario crea en Timai Desktop: charlas, proyectos, diseños, memoria y versiones de archivos.

Vive en %APPDATA%\\TimaiPrint\\timai.db (SQLite). No sale de esta PC.
"""

import json
import sqlite3
import threading
import time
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
CREATE TABLE IF NOT EXISTS memoria(id INTEGER PRIMARY KEY AUTOINCREMENT, texto TEXT, creado REAL);
CREATE TABLE IF NOT EXISTS versiones(id INTEGER PRIMARY KEY AUTOINCREMENT, proyecto_id TEXT, ruta TEXT, contenido TEXT,
  creado REAL);
"""


def nuevo_id():
    return uuid.uuid4().hex[:12]


class Almacen:
    def __init__(self, archivo: Path):
        archivo.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._db = sqlite3.connect(archivo, check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.executescript(ESQUEMA)
        self._db.commit()

    def _leer(self, sql, *args):
        with self._lock:
            return [dict(f) for f in self._db.execute(sql, args).fetchall()]

    def _uno(self, sql, *args):
        filas = self._leer(sql, *args)
        return filas[0] if filas else None

    def _hacer(self, sql, *args):
        with self._lock, self._db:
            return self._db.execute(sql, args).lastrowid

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
            b = "%" + buscar.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
            sql += (" AND (titulo LIKE ? ESCAPE '\\' OR id IN (SELECT charla_id FROM mensajes WHERE texto LIKE ? ESCAPE '\\'))")
            args += [b, b]
        return self._leer(sql + " ORDER BY fijada DESC, tocado DESC LIMIT ?", *args, limite)

    def charla(self, cid):
        return self._uno("SELECT * FROM charlas WHERE id=?", cid or "")

    def crear_charla(self, titulo, tipo="chat", proyecto_id=None):
        cid, t = nuevo_id(), time.time()
        self._hacer("INSERT INTO charlas VALUES(?,?,?,?,0,?,?)", cid, titulo[:80], tipo, proyecto_id, t, t)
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

    def mensajes(self, cid, limite=400):
        filas = self._leer("SELECT * FROM (SELECT * FROM mensajes WHERE charla_id=? ORDER BY id DESC LIMIT ?) ORDER BY id",
                           cid, limite)
        for f in filas:
            f["extra"] = json.loads(f["extra"]) if f["extra"] else {}
        return filas

    def agregar_mensaje(self, cid, rol, texto, extra=None):
        mid = self._hacer("INSERT INTO mensajes(charla_id,rol,texto,extra,creado) VALUES(?,?,?,?,?)", cid, rol, texto,
                          json.dumps(extra, ensure_ascii=False) if extra else None, time.time())
        self._hacer("UPDATE charlas SET tocado=? WHERE id=?", time.time(), cid)
        return mid

    def cambiar_mensaje(self, mid, texto, extra=None):
        self._hacer("UPDATE mensajes SET texto=?, extra=? WHERE id=?", texto, json.dumps(extra, ensure_ascii=False) if extra else None, mid)

    def con_paginas(self, limite=6):
        """Los últimos mensajes con una página o un dibujo, uno por charla."""
        return self._leer("SELECT m.charla_id AS charla, m.texto, m.creado FROM mensajes m JOIN charlas c ON c.id=m.charla_id "
                          "WHERE m.id IN (SELECT MAX(id) FROM mensajes WHERE rol='timai' AND (texto LIKE '%```html%' OR texto LIKE '%```svg%') "
                          "GROUP BY charla_id) AND c.tipo='chat' ORDER BY m.id DESC LIMIT ?", limite)

    def cortar_desde(self, cid, mid):
        """Borra un mensaje y todo lo que vino después (para rehacer o editar)."""
        self._hacer("DELETE FROM mensajes WHERE charla_id=? AND id>=?", cid, mid)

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

    # ---------------------------------------------------------------- memoria
    def memoria(self):
        return self._leer("SELECT * FROM memoria ORDER BY id DESC LIMIT 200")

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
        b = f"%{texto}%"
        return {"charlas": self.charlas(buscar=texto, limite=12),
                "proyectos": self._leer("SELECT id,nombre FROM proyectos WHERE nombre LIKE ? LIMIT 8", b),
                "disenos": self._leer("SELECT id,nombre FROM disenos WHERE nombre LIKE ? LIMIT 8", b)}
