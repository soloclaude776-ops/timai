"""La caja del celular (timaitec.com/caja) y la de la PC: trae lo vendido en el teléfono, sin repetir lo que ya trajo. El archivo lo pasa la persona; no va a ningún servidor."""

import json
import re
import time
from datetime import datetime

from . import negocio as N

_MEDIOS = {"efectivo", "transferencia", "tarjeta", "mercado pago"}
TOPE_RENGLONES = 50_000


def _cent(v):
    n = round(float(v) * 100)
    if isinstance(v, bool) or not 0 < n <= N.TOPE:
        raise ValueError
    return n


def _leer(texto):
    """El archivo de la caja, revisado entero antes de tocar nada."""
    d = json.loads(texto)
    if d["v"] != 1 or len(d["movs"]) > TOPE_RENGLONES or len(d["prods"]) > 5000:
        raise ValueError
    prods = [(N._limpiar(str(p["n"]))[:80], _cent(p["p"])) for p in d["prods"]]
    movs = []
    for m in d["movs"]:
        if m["t"] not in ("venta", "gasto", "cobro"):
            raise ValueError
        cuando = datetime.fromisoformat(str(m["f"]).replace("Z", "+00:00")).astimezone()
        if not 2020 <= cuando.year <= 2100:
            raise ValueError
        total, quien = _cent(m["m"]), N._limpiar(str(m.get("quien") or ""))[:60]
        fiado = bool(m.get("fiado")) and m["t"] == "venta"
        if (fiado or m["t"] == "cobro") and not quien:
            raise ValueError
        medio = "" if fiado else "otro" if m.get("aparte") else str(m.get("medio") or "efectivo").lower()
        partes = [(N._limpiar(str(n))[:80], round(float(c), 3), round(float(c) * float(p) * 100)) for n, c, p in m.get("l") or []] if m["t"] == "venta" else []
        partes = [x for x in partes if x[0] and 0 < x[1] <= 9999 and x[2] > 0]
        if partes:
            dif = total - sum(x[2] for x in partes)
            if abs(dif) > len(partes) or partes[-1][2] + dif <= 0:   # no da: vale el total que cobró
                partes = []
            elif dif:
                partes[-1] = (*partes[-1][:2], partes[-1][2] + dif)
        movs.append({"clave": f"{m['f']}#{int(m['id'])}", "tipo": m["t"], "fecha": cuando.date().isoformat(), "creado": cuando.timestamp(), "quien": quien, "fiado": int(fiado), "medio": medio if not medio or medio in _MEDIOS or medio == "otro" else "efectivo",
                     "partes": partes or [(N._limpiar(str(m.get("d") or ""))[:120], None, total)]})
    return {"nombre": str(d.get("nombre") or "").strip()[:60], "prods": [p for p in prods if p[0]], "movs": movs, "tel": d.get("tel") if isinstance(d.get("tel"), dict) else {}}


def traer(neg, texto):
    try:
        d = _leer(texto)
    except (ValueError, KeyError, TypeError, AttributeError, OverflowError, RecursionError, OSError):
        raise N.ErrorNegocio("Ese archivo no es de la caja del celular, o está dañado. No cambié nada.")
    a = neg.a
    with a._lock:
        ya = {f["clave"] for f in a._leer("SELECT DISTINCT clave FROM neg_traidos")}
        nuevos, vistos = [], set()
        for m in d["movs"]:
            if m["clave"] not in ya and m["clave"] not in vistos:
                vistos.add(m["clave"])
                nuevos.append(m)
        por_nombre, faltan = {neg._raiz(p["nombre"]): p["id"] for p in neg.productos()}, []
        for n, p in d["prods"]:
            if (r := neg._raiz(n)) and r not in por_nombre:
                por_nombre[r] = None
                faltan.append((n, p, r))
        gente, sin_ficha = {N.llano(c["nombre"]): c["id"] for c in neg.contactos()}, {}
        for m in nuevos:
            if m["quien"] and (k := N.llano(m["quien"])) not in gente:
                sin_ficha.setdefault(k, m["quien"])
        lote, ahora, n = int(time.time() * 1000), time.time(), 0
        with a._db:   # entra todo o no entra nada
            for nombre, precio, r in faltan:
                por_nombre[r] = a._db.execute("INSERT INTO neg_productos(nombre, precio, creado) VALUES(?,?,?)", (nombre, precio, ahora)).lastrowid
            for k, quien in sin_ficha.items():
                gente[k] = a._db.execute("INSERT INTO neg_contactos(nombre, creado) VALUES(?,?)", (N._nombre(quien), ahora)).lastrowid
            for k, tel in d["tel"].items():
                if (cid := gente.get(N.llano(str(k)))) and (t := re.sub(r"[^\d+ ()-]", "", str(tel))[:30]):
                    a._db.execute("UPDATE neg_contactos SET telefono=? WHERE id=? AND COALESCE(telefono,'')=''", (t, cid))
            for m in nuevos:
                for que, cuantos, monto in m["partes"]:
                    prod = por_nombre.get(neg._raiz(que)) if cuantos else None
                    mid = a._db.execute("INSERT INTO neg_movimientos(tipo, monto, que, cantidad, unidades, contacto_id, producto_id, fiado, fecha, creado, medio) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                                        (m["tipo"], monto, que, cuantos, cuantos if prod else 0, gente.get(N.llano(m["quien"])) if m["quien"] else None, prod, m["fiado"], m["fecha"], m["creado"], m["medio"])).lastrowid
                    a._db.execute("INSERT INTO neg_traidos(clave, movimiento_id, lote) VALUES(?,?,?)", (m["clave"], mid, lote))
                    if prod:
                        a._db.execute("UPDATE neg_productos SET stock=ROUND(stock-?,3) WHERE id=? AND stock IS NOT NULL", (cuantos, prod))
                    n += 1
    if d["nombre"] and not str(neg.config.get("negocio").get("nombre") or "").strip():
        neg.config.actualizar({"negocio": {"nombre": d["nombre"]}})
    neg._cambio()
    vendido = sum(p[2] for m in nuevos if m["tipo"] == "venta" for p in m["partes"])
    cuantas = {t: sum(m["tipo"] == t for m in nuevos) for t in ("venta", "gasto", "cobro")}
    dicho = [f"{c} {uno if c == 1 else varios}" for t, uno, varios in (("venta", "venta", "ventas"), ("gasto", "gasto", "gastos"), ("cobro", "pago de fiado", "pagos de fiado")) if (c := cuantas[t])]
    if faltan:
        dicho.append(f"{len(faltan)} {'producto nuevo' if len(faltan) == 1 else 'productos nuevos'}")
    if not dicho:
        return {"texto": "Ya tenía todo eso: no había nada nuevo.", "nuevos": 0, "lote": 0}
    t = f"Traje {', '.join(dicho[:-1]) + ' y ' + dicho[-1] if len(dicho) > 1 else dicho[0]}."
    if vendido:
        t += f" Vendiste {neg.plata(vendido)} desde el celular."
    if nuevos and len(d["movs"]) > len(nuevos):
        t += " Lo que ya habías traído no se repitió."
    return {"texto": t, "nuevos": len(nuevos), "lote": lote if n else 0}


def deshacer(neg, lote):
    """Saca lo de una pasada y se olvida de que lo trajo: se puede volver a traer."""
    a = neg.a
    with a._lock:
        l = a._leer("SELECT m.* FROM neg_traidos t JOIN neg_movimientos m ON m.id=t.movimiento_id WHERE t.lote=?", int(lote))
        with a._db:
            for m in l:
                a._db.execute("DELETE FROM neg_movimientos WHERE id=?", (m["id"],))
                a._db.execute("DELETE FROM neg_cuotas WHERE movimiento_id=?", (m["id"],))
                if m["producto_id"] and m["unidades"]:
                    a._db.execute("UPDATE neg_productos SET stock=ROUND(stock+?,3) WHERE id=? AND stock IS NOT NULL", (m["unidades"], m["producto_id"]))
            a._db.execute("DELETE FROM neg_traidos WHERE lote=?", (int(lote),))
    neg._cambio()
    return {"cuantos": len(l)}
