"""Lo que se dice después de anotar algo: «no, a las 18», «me lo debe», «¿qué me debe Marta?», «¿a qué hora tengo libre mañana?». Y los turnos de todas las semanas. Sin IA.

entender() devuelve un pedido (dict), la misma frase dicha de una forma que el resto ya entiende (str), o None."""

import re
import time
from datetime import date, timedelta

from . import negocio as N, repetir

_C = r"(?P<c>[^\d$,:?]{2,40}?)"
_NO = r"(?:(?:no|uy|ay|ah|perdon|me equivoque|mejor|al final|en realidad|digo|era|es),? )"
_DIAS = "|".join(N._DIAS)
_OTRO = re.compile(rf"{_NO}+(?P<x>(?:(?:para |a |al )?(?:las? \d|el |este |hoy|manana|pasado manana|{_DIAS})).{{0,40}})")
_DEBE = re.compile(rf"{_NO}*(?:(?:todavia )?(?:me |nos )l[oa]s? (?:debe|deben|queda debiendo|paga despues)|(?:es|era|fue|quedo) fiad[oa]|fiad[oa]|no (?:me )?l[oa]s? pago(?: todavia)?)")
_PAGO = re.compile(rf"{_NO}*(?:(?:ya )?(?:me |nos )l[oa]s? (?:pago|pagaron)|no (?:era|fue|es) fiad[oa]|(?:ya )?esta pag[oa])")
_QUE_DEBE = re.compile(rf"(?:que|por que|de que)(?: cosas?)? (?:me |nos )?debe {_C}|(?:de que|por que) es (?:la deuda|lo que (?:me )?debe)(?: de)? (?P<c2>[^\d$,:?]{{2,40}}?)")
_LIBRE = re.compile(rf"(?:(?:a )?que horas?|que horarios?|cuando) (?:tengo |hay |me queda |queda |esta |estoy )?(?:libres?|disponibles?)(?: (?:para )?(?P<d>hoy|manana|pasado manana|(?:el )?(?:{_DIAS})))?|que (?:horas|horarios) (?:libres|disponibles) (?:tengo|hay|me quedan)(?: (?:para )?(?P<d2>hoy|manana|pasado manana|(?:el )?(?:{_DIAS})))?")
_RESUMEN = re.compile(rf"(?:(?:haceme |dame |quiero |pasame |mostrame )?(?:el |un )?resumen (?:de |del )?(?P<r>.+)|cuanto (?:hice|hicimos|junte|facture) (?P<h>.+)|(?:como (?:viene|va|estuvo|fue)|cerra|cerrar|cierre de) (?:el |del )?dia(?: de hoy)?|que hice hoy)")
_CITA = r"(?P<cita>turno|cita|clase|consulta|sesion|reunion|entrenamiento|ensayo)"
_SEM = rf"(?:todos |todas )?(?:los|las) (?P<dias>(?:{_DIAS})s?(?:(?:,| y| y los) (?:{_DIAS})s?)*)"
_FIJO = [re.compile(x) for x in (
    rf"{_C} (?:tiene|viene a|reservo) (?:un |una |su )?{_CITA} {_SEM}(?:,? (?P<x>(?:de|a) las? .+))?", rf"{_SEM} (?P<x>a las? [^a-z]*(?:y media |y cuarto |de la (?:tarde|manana|noche) )?)?(?:tengo |viene )?(?:un |una )?{_CITA} (?:con|de|para) {_C}(?P<x2> a las? .+)?",
    rf"{_C} viene (?P<cita>){_SEM},? (?P<x>a las? .+)", rf"(?:anota |agenda )?{_CITA} (?:de|para|con) {_C} {_SEM}(?:,? (?P<x>a las? .+))?", rf"tengo {_CITA} (?:con|de) {_C} {_SEM}(?:,? (?P<x>a las? .+))?")]
_MUDA = re.compile(rf"(?:pasa|pasame|cambia|cambiame|move) (?:todos )?los turnos de {_C} (?:para |a )?(?:todos )?los (?P<dias>(?:{_DIAS})(?:(?:,| y| y los) (?:{_DIAS}))*)(?P<x>,? a las? .+)?")
_CORTA_UNO = re.compile(rf"(?:cancela|cancelame|cancelar|saca|sacame|borra|borrame) (?:el |la )?(?:turno|cita|clase) (?:de|con) {_C}(?: del? (?P<d>\d{{1,2}}/\d{{1,2}}))?|(?P<c2>[^\d$,:?]{{2,40}}?) (?:cancelo|me cancelo|no puede venir(?: al?)?|falta(?: al?)?) (?:el |la )?(?:turno|cita|clase)|(?P<c3>[^\d$,:?]{{2,40}}?) (?:al final )?no (?:viene|va a venir|puede venir)(?: nada)?")
_CORTA = re.compile(r"(?:cancela|cancelame|cancelar|saca|sacame|borra|borrame) (?:todos )?los turnos de (?P<c>[^\d$,:?]{2,40})")


def _ultimos(neg):
    """Lo último que se anotó en la caja (todo lo de esa frase), si fue hace poco y después no se anotó otra cosa."""
    l = neg.a._leer("SELECT * FROM neg_movimientos ORDER BY id DESC LIMIT 12")
    nota = (neg.a._uno("SELECT MAX(creado) AS c FROM neg_notas") or {}).get("c") or 0
    if not l or time.time() - (l[0]["creado"] or 0) > 43200 or nota > (l[0]["creado"] or 0):
        return []
    r = [l[0]]
    for x in l[1:]:
        if (r[-1]["creado"] or 0) - (x["creado"] or 0) > 0.5:
            break
        r.append(x)
    return r


def _ultima_nota(neg):
    """La anotación con fecha que se acaba de guardar, para «no, a las 18»."""
    x = neg.a._uno("SELECT * FROM neg_notas ORDER BY id DESC LIMIT 1")
    mov = (neg.a._uno("SELECT MAX(creado) AS c FROM neg_movimientos") or {}).get("c") or 0
    return x if x and x["para"] and not x["hecha"] and time.time() - (x["creado"] or 0) < 3600 and mov < (x["creado"] or 0) else None


def _debe_por(neg, c):
    """Lo que se llevó y pagó desde la última vez que estuvo al día."""
    l, saldo = [], 0
    for m in neg.a._leer("SELECT * FROM neg_movimientos WHERE contacto_id=? AND tipo IN ('venta','retiro','cobro','devolucion') ORDER BY id", c["id"]):
        if m["tipo"] in ("venta", "retiro") and not m["fiado"] or m["tipo"] == "devolucion" and not m["fiado"]:
            continue
        v = m["monto"] if m["tipo"] in ("venta", "retiro") else -m["monto"]
        saldo += v
        l.append((m, v))
        if saldo <= 0:
            l = []
    return l


def entender(p, o, neg, pregunta, hoy=None):
    hoy = hoy or date.today()
    de = lambda m, g: o[m.start(g):m.end(g)] if m[g] else ""
    if m := _QUE_DEBE.fullmatch(p):
        c = neg.contacto(de(m, "c") or de(m, "c2"))
        if not c:
            return None
        if c["me_debe"] <= 0:
            return {"que": "dice", "texto": f"{c['nombre']} no te debe nada."}
        dia = lambda f: f"{int(f[8:])}/{int(f[5:7])}"
        filas = [f"• {dia(x['fecha'])}: " + (f"pagó {neg.plata(-v)}" if x["tipo"] == "cobro" else f"devolvió {neg.plata(-v)}" if v < 0 else f"{N.corto(x['cantidad']) + ' ' if x['cantidad'] and x['que'] else ''}{x['que'] or ('un préstamo' if x['tipo'] == 'retiro' else 'una cuenta')}, {neg.plata(v)}") for x, v in _debe_por(neg, c)]
        return {"que": "dice", "texto": f"{c['nombre']} te debe {neg.plata(c['me_debe'])}:\n" + "\n".join(filas[-15:])}
    if m := _LIBRE.fullmatch(p):
        d = m["d"] or m["d2"] or "hoy"
        dia = N.para_cuando("para " + (d if d in ("hoy", "manana", "pasado manana") or d.startswith("el ") else "el " + d)) or hoy.isoformat()
        l = sorted((x["hora"], x["texto"].split("\n")[0]) for x in neg.notas() if not x["hecha"] and x["para"] == dia and x["hora"])
        cual = N.dia_dicho(dia)
        cual = cual[:1].upper() + cual[1:]
        return {"que": "dice", "texto": f"{cual} tenés ocupado:\n" + "\n".join(f"• {h}: {t[:80]}" for h, t in l[:20]) + "\nLo demás está libre." if l else f"{cual} no tenés nada con hora: está todo libre."}
    if m := _RESUMEN.fullmatch(p):
        t = m["r"] or m["h"] or "hoy"
        t = "hoy" if t in ("dia", "dia de hoy") else t
        if re.fullmatch(N._PERIODO, re.sub(r"^(?:mes|semana)$", lambda x: f"est{'e' if x[0] == 'mes' else 'a'} {x[0]}", t)):
            return {"que": "resumen", "periodo": N._periodo_dicho(re.sub(r"^(?:mes|semana)$", lambda x: f"est{'e' if x[0] == 'mes' else 'a'} {x[0]}", t))}
        return None
    if pregunta:
        return None
    # ---- lo que se corrige enseguida
    if (m := _OTRO.fullmatch(p)) and (x := _ultima_nota(neg)):
        t = re.sub(r"^(?:para |al )", "", m["x"])
        t = "el " + t if re.match(rf"(?:{_DIAS})\b", t) else t
        t = "a " + t if re.match(r"las? \d", t) else t
        hora, dia = N.una_hora(t), N.para_cuando("para " + t)
        if hora or dia:
            return {"que": "conversa", "hace": "mover", "nota": x["id"], "dia": dia or x["para"], "hora": hora or x["hora"] or ""}
    for forma, fiado in ((_DEBE, 1), (_PAGO, 0)):
        if forma.fullmatch(p) and (l := _ultimos(neg)) and all(x["tipo"] == "venta" for x in l):
            if all(x["fiado"] == fiado for x in l):
                return {"que": "dice", "texto": "Ya estaba anotado así."}
            if not l[0]["contacto_id"]:
                return {"que": "falta", "texto": "¿Quién te lo debe? Escribí primero de quién es, por ejemplo: «fue a Ana». Después decime «me lo debe»."}
            return {"que": "conversa", "hace": "fiado", "ids": [x["id"] for x in l], "fiado": fiado}
    # ---- todas las semanas
    if m := _CORTA_UNO.fullmatch(p):
        quien = N._nombre(de(m, "c" if m["c"] else "c2" if m["c2"] else "c3"))
        l = sorted((x for x in neg._turnos_de(quien) if x["para"]), key=lambda x: x["para"])
        if m["c3"] and not l:   # «Carla no viene», sin turno: es una anotación
            return None
        if m["c3"] and len(l) == 1:
            return {"que": "conversa", "hace": "cortar", "de": quien, "ids": [l[0]["id"]]}
        corta = lambda x: f"{int(x['para'][8:])}/{int(x['para'][5:7])}"
        if m["d"]:
            uno = [x for x in l if corta(x) == "/".join(str(int(k)) for k in m["d"].split("/"))]
            return {"que": "conversa", "hace": "cortar", "de": quien, "ids": [uno[0]["id"]]} if uno else {"que": "falta", "texto": f"{quien} no tiene turno el {m['d']}."}
        if len(l) > 1:
            return {"que": "falta", "texto": f"{quien} tiene {len(l)} turnos. ¿Cuál cancelo?", "opciones": [{"texto": f"El {N.dia_dicho(x['para']).removeprefix('el ')}", "frase": f"cancelá el turno de {quien} del {corta(x)}"} for x in l[:3]] + [{"texto": "Todos", "frase": f"cancelá los turnos de {quien}"}]}
    if m := _CORTA.fullmatch(p):
        return {"que": "conversa", "hace": "cortar", "de": N._nombre(de(m, "c"))}
    if (m := _MUDA.fullmatch(p)) and (l := neg._turnos_de(N._nombre(de(m, "c")))):
        hora = N.una_hora(m["x"] or "") or l[0]["hora"]
        r = entender(f"{N.llano(de(m, 'c'))} viene los {m['dias']} a las {hora}", f"{de(m, 'c')} viene los {m['dias']} a las {hora}", neg, False, hoy) if hora else None
        return {**r, "antes": N._nombre(de(m, "c"))} if r else None
    for r in _FIJO:
        if m := r.fullmatch(p):
            hora = N.una_hora((m["x"] or m.groupdict().get("x2") or "").strip())
            if not hora:
                return {"que": "falta", "texto": "¿A qué hora? Escribilo, por ejemplo: «Ana tiene turno todos los martes a las 18»."}
            dias = sorted({next(i for i, d in enumerate(N._DIAS) if d.rstrip("s") == t.rstrip("s")) for t in re.findall(rf"(?:{_DIAS})s?", m["dias"])})
            cita = {"sesion": "Sesión", "reunion": "Reunión"}.get(m["cita"], (m["cita"] or "turno").capitalize())
            return {"que": "conversa", "hace": "semanal", "texto": f"{cita} {'de' if (m['cita'] or 'turno') in ('turno', 'cita') else 'con'} {N._nombre(de(m, 'c'))}", "dias": dias, "hora": hora}
    return None


def hacer(neg, d, hoy=None):
    hoy, hace = hoy or date.today(), d["hace"]
    if hace == "mover":
        x = neg.a._uno("SELECT * FROM neg_notas WHERE id=?", d["nota"])
        neg.guardar_nota(x["texto"], x["id"], para=d["dia"], hora=d["hora"])
        return {"texto": f"Corregido: {x['texto'].split(chr(10))[0]}, {N.dia_dicho(d['dia'])}{' a las ' + d['hora'] if d['hora'] else ''}." + neg._choca(x["id"])}
    if hace == "fiado":
        for i in d["ids"]:
            neg.a._hacer("UPDATE neg_movimientos SET fiado=?, medio='' WHERE id=?", d["fiado"], i)
        neg._cambio()
        c = next(c for c in neg.contactos() if c["id"] == neg.a._uno("SELECT contacto_id AS c FROM neg_movimientos WHERE id=?", d["ids"][0])["c"])
        return {"texto": f"Corregido: quedó fiado. {c['nombre']} te debe {neg.plata(c['me_debe'])}." if d["fiado"] else "Corregido: quedó pago." + (f" {c['nombre']} todavía te debe {neg.plata(c['me_debe'])}." if c["me_debe"] > 0 else "")}
    if hace == "cortar":
        l = [x for x in neg._turnos_de(d["de"]) if "ids" not in d or x["id"] in d["ids"]]
        for x in l if "ids" not in d else []:
            if r := repetir.leer(x):
                neg.a._hacer("UPDATE neg_notas SET repite='' WHERE repite LIKE ?", r[0] + "|%")
        for x in l:
            neg.guardar_nota(id=x["id"], hecha=True)
        return {"texto": f"Listo, taché {len(l)} {'turno' if len(l) == 1 else 'turnos'} de {d['de']}." if l else f"{d['de']} no tiene turnos."}
    if d.get("antes"):
        hacer(neg, {"hace": "cortar", "de": d["antes"]})
    fechas = sorted(hoy + timedelta(days=(k - hoy.weekday()) % 7 + 7 * s) for k in d["dias"] for s in range(4))
    if fechas[0] == hoy and d["hora"] <= time.strftime("%H:%M"):
        fechas = sorted([*fechas[1:], fechas[0] + timedelta(days=28)])
    ya = {(x["texto"], x["para"]) for x in neg.notas() if not x["hecha"]}
    for k in d["dias"]:
        primera = next(f for f in fechas if f.weekday() == k)
        if (d["texto"], primera.isoformat()) not in ya:
            repetir.poner(neg, d["texto"], "7", primera, d["hora"], 4)
    nombres = [("lunes", "martes", "miércoles", "jueves", "viernes", "sábados", "domingos")[k] for k in d["dias"]]
    cuales = nombres[0] if len(nombres) == 1 else ", ".join(nombres[:-1]) + " y " + nombres[-1]
    return {"texto": f"Anotado: {d['texto']}, los {cuales} a las {d['hora']}. Se anotan solos, siempre 4 semanas para adelante, hasta que me digas «{d['texto'].split(' ', 2)[-1]} no viene más». Te aviso media hora antes."}
