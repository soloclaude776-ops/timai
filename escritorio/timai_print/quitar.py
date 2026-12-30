"""Sacar cosas y volver atrás, sin IA: «cancelá el turno», «borrá el alquiler», «deshacer».

Borrar pregunta antes, salvo que sea justo lo último que se anotó. Deshacer vuelve a como estaba
antes de la última frase: un aumento de precios, una corrección o algo borrado."""

import re
import time
from datetime import date, timedelta

from . import negocio as N
from . import repetir

_V = r"(?:borra(?:r|me)?|saca(?:r|me)?|elimina(?:r|me)?|anula(?:r|me)?|quita(?:r|me)?|cancela(?:r|me)?)"
_CITA = r"(?:turnos?|citas?|reservas?|clases?)"
_FECHA = rf"(?P<d>hoy|manana|pasado manana|(?:el )?(?:{'|'.join(N._DIAS)})|(?:el )?\d{{1,2}}/\d{{1,2}})"
_UNA = re.compile(rf"{_V} (?:la|el|esa|ese|esta|este) (?P<t>venta|gasto|cobro|pago|compra)")
_ESO = re.compile(r"(?:borra|saca|elimina|anula|quita|cancela)l[oa]|cancela(?:r)?|anula(?:r)?")
_NADA = re.compile(r"(?:no,? )?(?:nada|deja(?:lo|la)?(?: asi)?|olvida(?:lo|la|te)|no importa|nada mas)(?: gracias)?")
_VARIAS = re.compile(r"(?:borra|borrar|elimina|eliminar|saca|sacar|anula|anular) (?:tod[oa]s )?(?:las |los |mis )?(?:ventas|gastos|cobros|pagos|compras|cuentas)(?: (?:de |del )?(?:hoy|ayer|esta semana|este mes|mes|dia|la semana))?")
_TURNO = re.compile(rf"{_V} (?P<todos>(?:todos |todas )?(?:los |las |mis ))?(?:el |la |mi )?{_CITA}(?: (?:de |del |para )?{_FECHA})?(?: (?:de|a) las? (?P<h>\d{{1,2}}(?::\d\d)?))?")
_NO_VOY = re.compile(rf"{_FECHA} no (?:trabajo|trabajamos|atiendo|atendemos|abro|abrimos|puedo atender)|no (?:trabajo|trabajamos|atiendo|atendemos|abro|abrimos) {_FECHA.replace('?P<d>', '?P<d2>')}")
_PEDIDO = re.compile(rf"{_V} (?P<todos>(?:todos )?los |mis )?(?:el |ese |este )?(?:pedidos?|encargos?)")
_NOTA = re.compile(rf"(?:{_V} (?P<n>(?:la |el |esa )?(?:nota|anotacion|tarea|pendiente)(?: de| que dice)? )?(?:lo de )?|ya no (?:hace falta|hay que|tengo que) )(?P<q>[^?]{{3,80}})")
_FIJO = re.compile(rf"(?:{_V} (?:el gasto fijo |el fijo |los |las |el |la )?(?:de |del )?|ya no pago (?:mas )?(?:el |la |los |las )?)(?P<q>[^\d$,?]{{2,50}}?)(?: (?:de los gastos fijos|de los fijos|de todos los meses|mas))?")
_CLIENTE = re.compile(rf"{_V.replace("|cancela(?:r|me)?", "")} (?:(?:al? )?(?:el |la )?client[ea] |a )(?P<c>[^\d$,?]{{2,40}}?)(?: de (?:la lista(?: de clientes)?|(?:mis )?clientes))?")
_CONFIRMA = re.compile(r"borra (?P<que>la anotacion|el gasto fijo|el cliente) numero (?P<n>\d{1,9})")
_CORTAR = re.compile(r"cancela todos los turnos del (?P<f>\d{4}-\d\d-\d\d)")


def _falta(t, *opciones):
    return {"que": "falta", "texto": t, **({"opciones": [{"texto": a, "frase": b} for a, b in opciones]} if opciones else {})}


def _dia(t, hoy):
    if m := re.fullmatch(r"(?:el )?(\d{1,2})/(\d{1,2})", t):
        try:
            f = date(hoy.year, int(m[2]), int(m[1]))
            return (f if f >= hoy else f.replace(year=hoy.year + 1)).isoformat()
        except ValueError:
            return ""
    t = t.removeprefix("el ")
    fijo = {"hoy": 0, "manana": 1, "pasado manana": 2}.get(t)
    if fijo is None:
        fijo = (next(i for i, d in enumerate(N._DIAS) if d == t) % 7 - hoy.weekday()) % 7
    return (hoy + timedelta(days=fijo)).isoformat()


def _corto(x):
    return x["texto"].split("\n")[0][:70]


def _turnos(neg):
    return [x for x in neg.notas() if not x["hecha"] and x["para"] and re.match(r"(?:turno|cita|reserva|clase|sesion|reunion|visita)\b", N.llano(x["texto"]))]


def _que_es(x, neg):
    return f"{N._LA.get(x['tipo'], 'el ' + x['tipo'])} de {neg.plata(x['monto'])}" + (f" («{x['que']}»)" if x["que"] else "")


def _cuando(x):
    return N.dia_dicho(x["para"]) + (f" a las {x['hora']}" if x["hora"] else "")


def _por_dia(neg, l, dia):
    cual = N.dia_dicho(dia)
    if not l:
        return {"que": "dice", "texto": f"No hay turnos para {cual}."}
    return _falta(f"Para {cual} tenés:\n" + "\n".join(f"• {_corto(x)}{', ' + x['hora'] if x['hora'] else ''}" for x in l[:12]) + "\n¿Los cancelo? A tus clientes avisales vos.",
                  ("Sí, cancelalos" if len(l) > 1 else "Sí, cancelalo", f"cancelá todos los turnos del {dia}"))


def entender(p, o, neg, pregunta, hoy=None):
    hoy = hoy or date.today()
    if pregunta:
        return None
    if m := _CONFIRMA.fullmatch(p):
        return {"que": "quitar", "cosa": m["que"], "id": int(m["n"])}
    if m := _CORTAR.fullmatch(p):
        return {"que": "quitar", "cosa": "turnos", "dia": m["f"]}
    if _NADA.fullmatch(p):
        return {"que": "dice", "texto": "Dale, no anoté nada. Si querés sacar lo último que anotaste, escribí «deshacer»."}
    if re.fullmatch(r"(?:hoy )?no (?:abri|abrimos|trabaje|trabajamos)(?: hoy)?", p):
        return {"que": "dice", "texto": "Está bien, hoy queda en cero. No hace falta anotar nada."}
    if m := re.fullmatch(r"(?P<v>baja|bajar|bajame) (?:todos )?(?:los |mis )?precios a la mitad", p):
        return "bajá los precios un 50%"
    if _VARIAS.fullmatch(p):
        return _falta("Muchas juntas no las borro, por si acaso. En Caja, tocá los tres puntitos de cada una que esté mal. Si fue la última, escribí «borrá lo último».")
    if _ESO.fullmatch(p):
        x = neg.a._uno("SELECT * FROM neg_movimientos ORDER BY id DESC LIMIT 1")
        n = neg.a._uno("SELECT * FROM neg_notas ORDER BY id DESC LIMIT 1")
        if not x and not n:
            return {"que": "dice", "texto": "No hay nada para borrar."}
        if neg.vuelta and neg.vuelta[-1]["cambia"]:
            return _falta(f"¿Vuelvo atrás lo último, «{neg.vuelta[-1]['dicho'][:80]}»?", ("Sí, volvé atrás", "deshacer"))
        nota = n and n["creado"] and (not x or n["creado"] > (x["creado"] or 0))
        return _falta(f"¿Borro lo último que anotaste, {'«' + _corto(n) + '»' if nota else _que_es(x, neg)}?", ("Sí, borralo", "borrá lo último"))
    if m := _UNA.fullmatch(p):
        tipos = {"venta": ("venta",), "cobro": ("cobro",), "pago": ("cobro", "pago"), "gasto": ("gasto",), "compra": ("gasto",)}[m["t"]]
        x = neg.a._uno(f"SELECT * FROM neg_movimientos WHERE tipo IN ({','.join('?' * len(tipos))}) ORDER BY id DESC LIMIT 1", *tipos)
        if not x:
            return {"que": "dice", "texto": f"No hay {'ninguna' if m['t'] in ('venta', 'compra') else 'ningún'} {m['t']} para borrar."}
        return _falta(f"¿Borro {_que_es(x, neg)}? Es {'la última' if x['tipo'] in N._LA else 'el último'} que anotaste.", ("Sí, borrala" if x["tipo"] in N._LA else "Sí, borralo", f"borrá la cuenta número {x['id']}"))
    if m := _TURNO.fullmatch(p):
        dia, l = _dia(m["d"], hoy) if m["d"] else "", _turnos(neg)
        if m["h"]:
            h = N.una_hora("a las " + m["h"]) or ""
            l = [x for x in l if x["hora"] and h and int(x["hora"][:2]) % 12 == int(h[:2]) % 12 and x["hora"][3:] == h[3:]]
        if m["todos"] and dia:
            return _por_dia(neg, [x for x in l if x["para"] == dia], dia)
        l = [x for x in l if (x["para"] == dia if dia else x["para"] >= hoy.isoformat())]
        if not l:
            return {"que": "dice", "texto": "No encontré ningún turno" + (f" para {N.dia_dicho(dia)}" if dia else "") + (f" a las {m['h']}" if m["h"] else "") + "."}
        if len(l) == 1 and not m["todos"]:
            return _falta(f"¿Cancelo «{_corto(l[0])}», {_cuando(l[0])}?", ("Sí, cancelalo", f"borrá la anotación número {l[0]['id']}"))
        return _falta(f"Tenés {len(l)} turnos. ¿Cuál cancelo?" if len(l) > 1 else "Tenés este turno:", *((f"{_corto(x)}, {_cuando(x)}", f"borrá la anotación número {x['id']}") for x in l[:6]))
    if m := _NO_VOY.fullmatch(p):
        dia = _dia(m["d"] or m["d2"], hoy)
        l = [x for x in _turnos(neg) if x["para"] == dia]
        return _por_dia(neg, l, dia) if l else None
    if m := _PEDIDO.fullmatch(p):
        l = [x for x in neg.notas() if not x["hecha"] and re.match(r"(?:pedido|encargo)\b", N.llano(x["texto"]))]
        if not l:
            return {"que": "dice", "texto": "No hay pedidos sin entregar."}
        cual = lambda x: _corto(x) + (f", {_cuando(x)}" if x["para"] else "")
        if len(l) == 1:
            return _falta(f"¿Cancelo «{cual(l[0])}»?", ("Sí, cancelalo", f"borrá la anotación número {l[0]['id']}"))
        return _falta(f"Hay {len(l)} pedidos sin entregar. ¿Cuál cancelo?", *((cual(x), f"borrá la anotación número {x['id']}") for x in l[:6]))
    if (m := _FIJO.fullmatch(p)) and (f := neg.fijo(o[m.start("q"):m.end("q")])) and not neg.del_pedido(m["q"])[0]:
        return _falta(f"¿Saco «{f['que']}» ({neg.plata(f['monto'])} por mes) de los gastos fijos? Lo que ya pagaste queda anotado.", ("Sí, sacalo", f"borrá el gasto fijo número {f['id']}"))
    if m := _CLIENTE.fullmatch(p):
        c = next((c for c in neg.contactos() if N.llano(c["nombre"]) == m["c"]), None)
        if c and (c["me_debe"] or c["le_debo"]):
            return {"que": "dice", "texto": f"Con {c['nombre']} hay una cuenta sin cerrar: " + (f"te debe {neg.plata(c['me_debe'])}" if c["me_debe"] else f"le debés {neg.plata(c['le_debo'])}") + ". Primero anotá el pago."}
        if c:
            return _falta(f"¿Saco a {c['nombre']} de Clientes? Sus cuentas quedan anotadas, pero sin su nombre.", (f"Sí, sacá a {c['nombre']}", f"borrá el cliente número {c['id']}"))
    if m := _NOTA.fullmatch(p):
        l = [x for x in neg.notas() if not x["hecha"]]
        q = m["q"].strip()
        l = [x for x in l if N.llano(_corto(x)) == q] or ([x for x in l if re.search(rf"(?<!\w){re.escape(q)}(?!\w)", N.llano(x["texto"]))] if m["n"] or len(q) > 7 else [])
        if len(l) == 1:
            return _falta(f"¿Borro la anotación «{_corto(l[0])}»?", ("Sí, borrala", f"borrá la anotación número {l[0]['id']}"))
        if l:
            return _falta(f"Hay {len(l)} anotaciones con eso. ¿Cuál borro?", *((_corto(x) + (f", {_cuando(x)}" if x["para"] else ""), f"borrá la anotación número {x['id']}") for x in l[:6]))
        if m["n"]:
            return {"que": "dice", "texto": f"No encontré ninguna anotación con «{q}»."}
    if re.fullmatch(rf"{_V} (?:la |esa )?(?:nota|anotacion|tarea)", p) and (n := neg.a._uno("SELECT * FROM neg_notas WHERE hecha=0 ORDER BY id DESC LIMIT 1")):
        return _falta(f"¿Borro la última anotación, «{_corto(n)}»?", ("Sí, borrala", f"borrá la anotación número {n['id']}"))
    return None


def hacer(neg, d):
    if d["cosa"] == "turnos":
        l = [x for x in _turnos(neg) if x["para"] == d["dia"]]
        for x in l:
            neg.guardar_nota(id=x["id"], hecha=True)
        return {"texto": f"Listo, cancelé {len(l)} {'turno' if len(l) == 1 else 'turnos'} de {N.dia_dicho(d['dia'])}. Si te arrepentís, escribí «deshacer»." if l else "Ya no quedan turnos ese día."}
    if d["cosa"] == "la anotacion":
        x = neg.a._uno("SELECT * FROM neg_notas WHERE id=?", d["id"])
        if not x:
            return {"texto": "Esa anotación ya no está."}
        cita = re.match(r"(?:turno|cita|reserva|clase|sesion|reunion|visita)\b", N.llano(x["texto"]))
        if repetir.leer(x) and cita:   # el de esta semana, no los que siguen
            neg.guardar_nota(id=x["id"], hecha=True)
            return {"texto": f"Listo, cancelé «{_corto(x)}», {_cuando(x)}. Los que siguen quedan."}
        if repetir.leer(x):
            repetir.basta(neg, x["id"])
        neg.borrar_nota(x["id"])
        return {"texto": f"Listo, saqué «{_corto(x)}»."}
    if d["cosa"] == "el gasto fijo":
        f = next((f for f in neg.fijos() if f["id"] == d["id"]), None)
        if not f:
            return {"texto": "Ese gasto fijo ya no está."}
        neg.borrar_fijo(f["id"])
        return {"texto": f"Listo, «{f['que']}» ya no está en los gastos fijos."}
    c = next((c for c in neg.contactos() if c["id"] == d["id"]), None)
    if not c:
        return {"texto": "Esa persona ya no está en Clientes."}
    neg.borrar_contacto(c["id"])
    return {"texto": f"Listo, saqué a {c['nombre']} de Clientes."}


# ---- volver atrás
def foto(neg):
    """{tabla: {id: fila cruda}}. Crudas porque se saca en cada frase y con años de cuentas armar un diccionario por fila se nota."""
    r = {}
    with neg.a._lock:
        for t in N.TABLAS:
            c = neg.a._db.cursor()
            c.row_factory = None
            r[t] = {f[0]: f for f in c.execute(f"SELECT id, * FROM {t}").fetchall()}
    return r


def recordando(neg, dicho, hace):
    """Corre `hace()` y se guarda qué cambió, para poder deshacerlo. No mira lo que se toca con botones."""
    with neg.a._lock:
        neg.volviendo = False
        antes, veces, n = foto(neg), neg.veces, len(neg.vuelta)
        r = hace()
        if neg.veces == veces or neg.volviendo:
            neg.volviendo = False
            return r
        ahora, l = foto(neg), []
        for t in N.TABLAS:
            if antes[t] != ahora[t]:
                columnas = [c["name"] for c in neg.a._leer(f"PRAGMA table_info({t})")]
                fila = lambda f: dict(zip(columnas, f[1:])) if f else None
                l += [(t, i, fila(antes[t].get(i)), fila(ahora[t].get(i))) for i in {**antes[t], **ahora[t]} if antes[t].get(i) != ahora[t].get(i)]
        # solo cosas nuevas en la caja o en las anotaciones: eso ya lo sabe borrar «lo último»
        principal = [x for x in l if x[0] in ("neg_movimientos", "neg_notas", "neg_arqueos")]
        cambia = not principal or any(x[2] for x in principal)
        del neg.vuelta[n:]
        neg.vuelta.append({"dicho": str(dicho).strip(), "cambia": cambia, "lista": l, "cuando": time.time()})
        del neg.vuelta[:-15]
        if cambia and l and isinstance(r, dict) and not any(r.get(k) for k in ("id", "ids", "nota", "fijo", "falta")):
            r["vuelta"] = True
        return r


def deshacer(neg):
    """Vuelve atrás la última frase. None si fue algo nuevo en la caja: de eso se ocupa el deshacer de siempre."""
    if not neg.vuelta:
        return None
    x = neg.vuelta[-1]
    nuevo = max((neg.a._uno(f"SELECT MAX(creado) AS c FROM {t}")["c"] or 0 for t in ("neg_movimientos", "neg_notas", "neg_arqueos")), default=0)
    if nuevo > x["cuando"]:   # después anotó algo con los botones
        neg.vuelta.clear()
        return None
    neg.vuelta.pop()
    if not x["cambia"]:
        return None
    neg.volviendo = True
    if not x["lista"]:
        return {"texto": f"Lo último fue «{x['dicho'][:80]}» y eso no lo sé deshacer solo. Para borrar una cuenta escribí «borrá la última venta» o tocá los tres puntitos en Caja.", "falta": True}
    if any(neg.a._uno(f"SELECT * FROM {t} WHERE id=?", i) != ahora for t, i, _, ahora in x["lista"]):
        return {"texto": f"Después de «{x['dicho'][:80]}» eso cambió de nuevo, así que no lo toqué. Fijate y cambialo a mano.", "falta": True}
    with neg.a._lock, neg.a._db:
        for t, i, antes, ahora in x["lista"]:
            if antes is None:
                neg.a._db.execute(f"DELETE FROM {t} WHERE id=?", (i,))
            else:
                neg.a._db.execute(f"INSERT OR REPLACE INTO {t}({','.join(antes)}) VALUES({','.join('?' * len(antes))})", tuple(antes.values()))
    neg._cambio()
    return {"texto": "Listo, volví atrás" + ("" if re.search(r" número \d|\d{4}-\d\d-\d\d", x["dicho"]) else f" «{x['dicho'][:80]}»") + ". Quedó todo como estaba."}
