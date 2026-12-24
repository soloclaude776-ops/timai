"""Recordatorios de la PC que llegan al celular cuando la PC está apagada (hay que prenderlo en Timai Desktop, en Tareas).

La PC manda sus próximos momentos ya calculados (hasta 7 días) y acá se guardan tal cual, uno por fila. A la hora de cada uno:
si esa PC está conectada, avisa ella; si no, sale el aviso al celular. Después se borra.
"""

import asyncio
import logging
import time

from . import db

log = logging.getLogger("relay.respaldo")
TOPE, DIAS = 300, 7


def guardar(eq, lista):
    """Reemplaza todo lo de esa PC. Devuelve cuántos quedaron."""
    t, ahora, filas = db.respaldos, time.time(), []
    for r in (lista if isinstance(lista, list) else [])[:TOPE]:
        try:
            cuando = float(r["cuando"])
        except (TypeError, KeyError, ValueError):
            continue
        if ahora < cuando < ahora + (DIAS + 1) * 86400:   # también deja afuera nan e infinito
            filas.append({"usuario_id": eq["usuario_id"], "equipo_id": eq["id"], "cuando": cuando,
                          "texto": " ".join(str(r.get("texto") or "").split())[:200], "alarma": r.get("tipo") == "alarma"})
    with db.motor.begin() as c:
        c.execute(db.delete(t).where(t.c.equipo_id == eq["id"]))
        if filas:
            c.execute(db.insert(t), filas)
    return len(filas)


def celulares(uid):
    t = db.suscripciones
    with db.motor.connect() as c:
        return c.execute(db.select(db.func.count()).select_from(t).where(t.c.usuario_id == uid)).scalar()


def vencidos(ahora):
    """Los que ya tocan. Se borran antes de avisar, así ninguno sale dos veces."""
    t = db.respaldos
    with db.motor.begin() as c:
        filas = [dict(f) for f in c.execute(db.select(t).where(t.c.cuando <= ahora).order_by(t.c.cuando).limit(200)).mappings()]
        if filas:
            c.execute(db.delete(t).where(t.c.id.in_([f["id"] for f in filas])))
    return filas


def el_proximo():
    with db.motor.connect() as c:
        return c.execute(db.select(db.func.min(db.respaldos.c.cuando))).scalar()


class Reloj:
    """Duerme hasta el próximo. `conectada(equipo_id)` y `avisar(fila)` los da principal.py."""

    def __init__(self, conectada, avisar):
        self.conectada, self.avisar = conectada, avisar
        self._cambio = asyncio.Event()

    def despertar(self):
        self._cambio.set()

    async def pasar(self, ahora):
        for f in await asyncio.to_thread(vencidos, ahora):
            # si el servidor estuvo caído más de una hora, ya no es un recordatorio
            if ahora - f["cuando"] < 3600 and not self.conectada(f["equipo_id"]):
                try:
                    await self.avisar(f)
                except Exception:
                    log.exception("No salió un recordatorio")

    async def girar(self):
        while True:
            self._cambio.clear()
            try:
                await self.pasar(time.time())
                prox = await asyncio.to_thread(el_proximo)
                espera = min(max(0.5, prox - time.time()), 6 * 3600) if prox else 6 * 3600
            except Exception:
                log.exception("Falló el reloj de recordatorios")
                espera = 60
            try:
                await asyncio.wait_for(self._cambio.wait(), espera)
            except asyncio.TimeoutError:
                pass
