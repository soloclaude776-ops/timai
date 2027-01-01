"""Preguntas de todos los días sobre las cuentas, contestadas con lo anotado y sin IA:
«¿cuánto vendí en los últimos 7 días?», «¿cuántas ventas hice?», «¿ya pagué el alquiler?», «¿quién compró tortas?»."""

import re
import time
from datetime import date, timedelta

from . import negocio as N
from . import pedidos

_D = "|".join(N._DIAS)
_PER = rf"(?: {N._PERIODO})?"
_K = rf"(?:\d{{1,3}}|{'|'.join(N.CANT)})"
_ULTIMOS = re.compile(rf"(?:en |de |durante )?(?:l[oa]s? |el |estos |estas )?ultim[oa]s? (?:(?P<n>{_K}) )?(?P<u>dias?|semanas?|quincenas?|mes(?:es)?|anos?)(?! (?:vez|que))")
_EXTREMO = rf"(?:hoy|ayer|anteayer|(?:el )?(?:{_D})|(?:el )?\d{{1,2}}(?: de (?:{'|'.join(N._MESES)}))?)"
_DESDE = re.compile(rf"(?:entre|desde|del?) (?P<a>{_EXTREMO})(?: (?:y|a|al|hasta) (?:el )?(?P<b>{_EXTREMO}))?")
_FINDE = re.compile(r"(?:en |de )?(?:el |este )?(?:finde|fin de semana)(?: pasado| que paso)?")
_VENTAS = re.compile(rf"cuant[oa]s (?P<t>ventas|gastos) (?:(?:llevo|he) )?(?:hice|hicimos|hechas|hechos|tuve|tuvimos|hubo|van|llevo|anote|tengo){_PER}|(?:cuanto es (?:el )?|cual es (?:mi |el )?)?(?P<m>promedio (?:por|de cada) venta|ticket promedio|venta promedio|promedio por cliente){_PER.replace('?P<per>', '?P<per2>')}|cuanto (?P<m2>me (?:gastan?|compran?) (?:en promedio )?(?:cada cliente|por venta|los clientes))(?: en promedio)?")
_GENTE = re.compile(rf"(?:a )?cuant[oa]s (?:clientes|personas) (?:distint[oa]s )?(?:atendi|atendimos|vinieron|tuve|me compraron|compraron|hubo){_PER}")
_PLATA = re.compile(rf"cuant[oa] (?:plata |dinero )?(?P<t>salio|sali|se fue){_PER}")
_DEBE = re.compile(r"(?P<c>[^\d$,?]{2,40}?) (?:me|nos) debe (?:algo|plata|todavia)|(?:me|nos) debe (?:algo|plata) (?P<c2>[^\d$,?]{2,40})")
_DEBO = re.compile(r"(?:tengo (?:alguna )?deudas?|debo (?:algo|plata)(?: a alguien)?|le debo (?:algo |plata )?a alguien)")
_LE_DEBO = re.compile(r"le debo (?:algo|plata) (?:a |al )(?P<c>[^\d$,?]{2,40})")
_ULTIMA = re.compile(r"(?:cuando|cual|a que hora|que) (?:fue|es|hice)(?: (?:la|el|mi))? ultim[oa] (?P<t>venta|gasto|cobro|compra|pago|cosa que anote|movimiento)")
_ANOTE = re.compile(r"(?:decime |mostrame )?que (?:cosas )?(?:anote|anotamos|cargue) (?P<d>hoy|ayer)")
_QUIEN = re.compile(rf"(?:a )?quien(?:es)? (?:(?:me |nos )?(?:compro|compraron|llevo|llevaron|se llevo)|le vendi) (?P<q>[^\d$,]{{2,50}}?){_PER}")
_ATIENDO = re.compile(rf"(?:a )?(?:quien(?:es)?|que clientes) (?:atiendo|atendemos|viene|vienen|tengo|me toca|tiene turno|tienen turno) (?P<d>hoy|manana|pasado manana|(?:el )?(?:{_D}))")
_FIJO = re.compile(r"(?:cuanto (?:pago|es|sale|me sale|cuesta|tengo que pagar)(?: por mes)?(?: de| por)?|(?P<v>cuando (?:vence|tengo que pagar|pago|hay que pagar)|que dia (?:vence|pago|tengo que pagar))|(?P<y>(?:ya )?(?:pague|pagamos|esta pag[oa]|tengo pag[oa])|(?:me )?falta pagar)) (?:el |la |los |las )?(?P<q>[^\d$,?]{2,40}?)(?: por mes| este mes| del mes)?")
_PARA_PAGAR = re.compile(r"cuanto (?:necesito|tengo que|me falta|hay que|falta)(?: vender| ganar| juntar)? para pagar (?:el |la |los |las )?(?P<q>[^\d$,?]{2,40})")
_PAGO = re.compile(rf"cuanto (?:me |nos )(?:pago|dio|lleva pagado|ha pagado) (?P<c>[^\d$,?]{{2,40}}?){_PER}")
_CARO = re.compile(r"(?:cual|que) (?:es )?(?:el |mi )?(?:producto |servicio )?(?:es (?:el )?)?(?:mas (?P<t>car[oa]|barat[oa])|que (?:mas|menos) (?P<t2>vale|sale|cuesta))(?: (?:que )?(?:tengo|vendo))?|(?:cual|que) es lo mas (?P<t3>caro|barato)(?: que (?:tengo|vendo))?")
_INICIO = re.compile(r"(?:decime |mostrame |a |en |con )?(?:cuant[oa]s?|que|quien(?:es)?|cual(?:es)?|como|promedio|ticket) ")


def _dice(t):
    return {"que": "dice", "texto": t}


def _dia(t, hoy):
    t = t.removeprefix("el ")
    if t in ("hoy", "ayer", "anteayer"):
        return hoy - timedelta(days=("hoy", "ayer", "anteayer").index(t))
    if t in N._DIAS:
        return hoy - timedelta(days=(hoy.weekday() - N._DIAS.index(t)) % 7 or 7)
    m = re.fullmatch(r"(\d{1,2})(?: de (\w+))?", t)
    mes = N._MESES.index(m[2]) + 1 if m[2] else 0
    return next((d for d in (hoy - timedelta(days=k) for k in range(366)) if d.day == int(m[1]) and mes in (0, d.month)), None)


def _entre(a, b):
    di = lambda f: f"{f.day} de {N._MESES[f.month - 1]}"
    return f"del {di(a)} al {di(b)}" if a != b else f"el {di(a)}"


def periodos(p, o, hoy=None):
    """Pasa «en los últimos 7 días» o «desde el lunes» a fechas concretas, que el resto ya entiende. None si no hay."""
    hoy = hoy or date.today()
    if not _INICIO.match(p) or len(p) != len(o):
        return None
    if m := _ULTIMOS.search(p):
        n = N.CANT.get(m["n"]) or int(m["n"] or 1)
        dias = n * {"d": 1, "s": 7, "q": 15, "m": 30, "a": 365}[m["u"][0]]
        if m["u"][0] == "m":
            k = hoy.year * 12 + hoy.month - 1 - n
            a = date(k // 12, k % 12 + 1, 1) + timedelta(days=min(hoy.day, 28))
        else:
            a = hoy - timedelta(days=dias - 1)
        if m["n"] is None and m["u"].startswith("dia") or not 0 <= (hoy - a).days < 366:
            return None
        nuevo = _entre(a, hoy)
    elif m := _FINDE.search(p):
        a = hoy - timedelta(days=(hoy.weekday() - 5) % 7)
        nuevo = _entre(a, min(hoy, a + timedelta(days=1)))
    elif (m := _DESDE.search(p)) and not re.fullmatch(N._PERIODO, m[0]) and (m["b"] or m[0].startswith("desde")):
        b = _dia(m["b"], hoy) if m["b"] else hoy
        a = _dia(m["a"], b or hoy) if m["a"] not in ("hoy", "ayer", "anteayer") else _dia(m["a"], hoy)
        if not a or not b or a > b:
            return None
        nuevo = _entre(a, b)
    else:
        return None
    return (o[:m.start()] + nuevo + o[m.end():]).strip()


def _pelada(t):
    return N._limpiar(re.sub(r"[¿?¡!]", " ", t))


def repregunta(texto, neg):
    """«¿y ayer?», «¿y Marta?», «¿y panes?»: la pregunta de recién, con eso cambiado. None si no sabe."""
    x, (antes, cuando) = _pelada(texto), neg.pregunta
    p = N.llano(x)
    if not p.startswith("y ") or not antes or time.time() - cuando > 600 or len(p) != len(x) or not 3 < len(p) < 60:
        return None
    x, p, b = x[2:].strip(), p[2:].strip(), N.llano(antes)
    if len(b) != len(antes):
        return None
    es = lambda t: re.fullmatch(N._PERIODO, t) or _ULTIMOS.fullmatch(t) or _FINDE.fullmatch(t) or _DESDE.fullmatch(t)
    trozos = [(m.start(), m.end()) for m in re.finditer(r"\S+", b)]
    tramos = [(trozos[i][0], trozos[j][1]) for n in range(min(10, len(trozos)), 0, -1) for i in range(len(trozos) - n + 1) for j in (i + n - 1,)]
    if es(p) or es("el " + p) and (p := "el " + p) and (x := "el " + x):
        i, j = next(((i, j) for i, j in tramos if es(b[i:j])), (len(b), len(b)))
        return _pelada(antes[:i] + " " + x + " " + antes[j:])
    m = re.match(r"(?:a |de |con |por |en |del |al )?(?:el |la |los |las |lo de )?", p)
    x, p = x[m.end():], p[m.end():]
    if not p:
        return None
    vale = lambda i, j: re.fullmatch(r"(?!(?:el|la|los|las|de|a|me|en|que|cuanto|quien)\b).{2,}", b[i:j])
    for busca in (neg.contacto, lambda t: neg.producto(t)[0], neg.fijo):
        if busca(p) and (t := next(((i, j) for i, j in tramos if j - i < 45 and vale(i, j) and busca(antes[i:j])), None)):
            return _pelada(antes[:t[0]] + x + antes[t[1]:])
    if m := re.fullmatch(r"((?:ya )?(?:pague|pagamos) |cuanto (?:gaste|gastamos|pague) (?:en|de) )(?:el |la |los |las )?[a-z ]{2,30}?((?: este mes| hoy| esta semana)?)", b):
        return _pelada(antes[:m.end(1)] + x + antes[m.start(2):])
    return None


def lapso_de(neg, per, si_no="mes"):
    d, h, titulo = neg.periodo(N._periodo_dicho(per, si_no))
    return neg.movimientos(d.isoformat(), h.isoformat()), titulo, d, h


def _ocupado(neg, dia, hora):
    """Lo que hay anotado a menos de media hora de esa hora."""
    mm = lambda h: int(h[:2]) * 60 + int(h[3:])
    return next((x for x in neg.notas() if not x["hecha"] and x["para"] == dia and x["hora"] and abs(mm(x["hora"]) - mm(hora)) < 30), None)


def entender(p, o, neg, pregunta, hoy=None):
    hoy, S, de = hoy or date.today(), neg.plata, lambda m, g: o[m.start(g):m.end(g)]
    if pregunta and (m := re.fullmatch(r"(?P<b>(?:cuant|quien|que |como |me |tengo ).+?),? (?:ahora|hasta ahora|por ahora|al dia de hoy|a hoy)", p)):
        return de(m, "b")
    if p == "cuanto le debo" or p == "cuanto debo todavia":
        return "a quién le debo"
    if m := re.fullmatch(rf"cuanto (?:llevo |he )?(?:retire|retirado|saque|sacado|saco)(?: para mi| del negocio| de la caja)*{_PER}", p):
        l, titulo, *_ = lapso_de(neg, m["per"])
        l = [x for x in l if x["tipo"] == "retiro" and x["que"] not in ("Al banco", "Del banco")]
        return _dice(f"{titulo} sacaste {S(sum(x['monto'] for x in l))} para vos" + (f", en {len(l)} veces." if len(l) > 1 else ".") if l else f"{titulo} no anotaste que sacaras plata para vos.")
    if pregunta and (m := re.fullmatch(r"(?P<c>[^\d$,?]{2,40}?) (?:tiene|tenia|saco) (?:un |algun )?(?:turno|cita|hora)(?: anotad[oa])?", p)) and neg.contacto(de(m, "c")):
        return "cuándo viene " + de(m, "c")
    if (m := re.fullmatch(r"(?:que huecos (?:tengo|hay|me quedan)|(?:tengo|hay|me queda) (?:algun )?(?:hueco|lugar|turno libre|turnos libres)) (?:para )?(?P<d>hoy|manana|pasado manana|(?:el )?(?:%s))" % _D, p)):
        return "qué horas libres tengo " + de(m, "d")
    if (pregunta or re.match(r"(?:tengo|estoy) (?:libre|ocupad[oa])\b", p)) and re.match(r"(?:tengo|hay|esta|estoy|queda|me queda)\b.*\b(?:libre|ocupad[oa]|lugar|hueco|disponible)\b", p) and (h := N.una_hora(o)):
        dia = re.search(rf"\b(?:hoy|pasado manana|(?<!la )manana|{_D}|\d{{1,2}}/\d{{1,2}})\b", p)
        d = N.para_cuando(o) or dia and N.para_cuando("para " + ("" if re.match("hoy|pasado|manana", dia[0]) else "el ") + dia[0]) or hoy.isoformat()
        x, cual = _ocupado(neg, d, h), N.dia_dicho(d)
        si, no = ("No", "Sí") if "ocupad" in p else ("Sí", "No")
        return _dice(f"{no}, {cual} a las {x['hora']} tenés «{x['texto'].split(chr(10))[0][:80]}»." if x else f"{si}, {cual} a las {h} no tenés nada anotado.")
    if m := re.fullmatch(r"que (?:pedidos? )?(?:tengo que entregar|hay que entregar|entrego|pedidos tengo|pedidos hay) (?:para )?(?P<d>(?:el )?(?:%s))" % _D, p):
        return "qué tengo " + de(m, "d")
    if not pregunta:
        if (m := re.fullmatch(r"(?P<c>[^\d$,]{2,40}?) (?:ya )?(?:(?:me )?termino de pagar(?:me)?|saldo (?:la |su )?(?:deuda|cuenta)|(?:me )?cancelo (?:la |su )?(?:deuda|cuenta)|(?:me )?pago lo que (?:me )?debia|quedo al dia|se puso al dia)(?: todo)?", p)) and (c := neg.contacto(de(m, "c"))):
            return f"{c['nombre']} pagó todo"
        if (m := re.fullmatch(r"(?:ya )?(?:le )?(?:entregue|lleve|di)(?: (?:el|su) pedido| todo| lo suyo)? a (?P<c>[^\d$,]{2,40})", p)) and (c := neg.contacto(de(m, "c"))) and pedidos.abiertos(neg, c["nombre"]):
            return f"entregué el pedido de {c['nombre']}"
        if m := re.fullmatch(r"(?:hoy )?(?:me |nos )?(?:tuve|regalaron|hice|dieron|junte|recibi|saque) \$?(?P<n>\d[\d.,]*)(?: pesos)? (?:de|en) propinas?(?: hoy)?", p):
            return f"me dejaron {m['n']} de propina"
        if (m := re.fullmatch(rf"(?:hoy )?(?:perdi|perdimos|(?:se )?(?:me |nos )?(?:rompieron|rompio|quemaron|quemo|cayeron|cayo|echaron a perder|vencieron|vencio)|use|usamos|me comi|comimos|regale|regalamos|tire|tiramos) (?P<n>\d{{1,4}}|{'|'.join(N.CANT)}) (?P<q>[^\d$,]{{2,40}}?)(?:,? (?:porque |que )?(?:se (?:me |nos )?(?:rompi|quem|cay|ech|venc|pas).+|(?:para|en) (?:mi|la|el|casa|nosotros|probar|muestra).*|de muestra|a la basura|venci.+|rot[oa]s?|quemad[oa]s?|pasad[oa]s?))?", p)) and (x := neg.producto(de(m, "q"))[0]) and x["stock"] is not None:
            return f"sacá {de(m, 'n')} {de(m, 'q')} del stock"

    lapso = lambda per, si_no="mes": lapso_de(neg, per, si_no)
    if re.fullmatch(rf"cuanto (?:vendi|vendimos|gaste|gastamos|gane|ganamos) (?:desde|entre|hasta) (?!.*{N._PERIODO.replace('?P<per>', '?:')}).+", p) and not re.search(r" y ", p):
        return {"que": "falta", "texto": "No entendí de qué fechas. Probá, por ejemplo: «cuánto vendí del 1 al 15», «en los últimos 7 días» o «en noviembre»."}
    if m := _VENTAS.fullmatch(p):
        l, titulo, *_ = lapso(m["per"] or m["per2"])
        tipo = "gasto" if m["t"] == "gastos" else "venta"
        l = [x for x in l if x["tipo"] == tipo]
        if not l:
            return _dice(f"{titulo} no hay {tipo}s anotad{'os' if tipo == 'gasto' else 'as'}.")
        n, t = len(l), sum(x["monto"] for x in l)
        cuantas = f"{n} {tipo}{'s' if n > 1 else ''}"
        return _dice(f"{titulo} anotaste {cuantas} por {S(t)}." + (f" Son {S(round(t / n / 100) * 100)} cada {'uno' if tipo == 'gasto' else 'una'} en promedio." if n > 1 else ""))
    if m := _GENTE.fullmatch(p):
        l, titulo, *_ = lapso(m["per"])
        l = [x for x in l if x["tipo"] == "venta"]
        con, sin = {x["contacto"] for x in l if x["contacto"]}, sum(not x["contacto"] for x in l)
        if not l:
            return _dice(f"{titulo} no hay ventas anotadas.")
        return _dice((f"{titulo} les vendiste a {len(con)} {'personas' if len(con) > 1 else 'persona'} con nombre: {', '.join(sorted(con)[:12])}{' y más' if len(con) > 12 else ''}." if con else f"{titulo} no anotaste a quién le vendiste.") + (f" Además hay {sin} {'ventas' if sin > 1 else 'venta'} sin nombre." if sin else ""))
    if m := _PLATA.fullmatch(p):
        d, h, titulo = neg.periodo(N._periodo_dicho(m["per"]))
        t = neg.totales(d.isoformat(), h.isoformat())
        return _dice(f"{titulo} salió {S(t['salio'])} y entró {S(t['entro'])}. No cuento lo que quedó debiéndose.")
    if m := _DEBE.fullmatch(p):
        return ("cuánto me debe " + de(m, "c" if m["c"] else "c2")) if neg.contacto(de(m, "c" if m["c"] else "c2")) and pregunta else None
    if pregunta and _DEBO.fullmatch(p):
        return "a quién le debo"
    if pregunta and (m := _LE_DEBO.fullmatch(p)):
        return "cuánto le debo a " + de(m, "c")
    if m := _ULTIMA.fullmatch(p):
        tipos = {"venta": ("venta",), "gasto": ("gasto",), "compra": ("gasto",), "cobro": ("cobro",), "pago": ("pago", "gasto")}.get(m["t"], N.TIPOS)
        x = neg.a._uno(f"SELECT m.*, c.nombre AS contacto FROM neg_movimientos m LEFT JOIN neg_contactos c ON c.id=m.contacto_id WHERE m.tipo IN ({','.join('?' * len(tipos))}) ORDER BY m.fecha DESC, m.id DESC LIMIT 1", *tipos)
        if not x:
            return _dice("Todavía no hay nada anotado de eso.")
        cuando = N.dia_dicho(x["fecha"])
        hora = time.strftime(" a las %H:%M", time.localtime(x["creado"])) if x["creado"] and date.fromtimestamp(x["creado"]).isoformat() == x["fecha"] else ""
        return _dice(f"Lo último fue {N._LA.get(x['tipo'], 'el ' + x['tipo'])} de {S(x['monto'])}{' («' + x['que'] + '»)' if x['que'] else ''}{', de ' + x['contacto'] if x['contacto'] else ''}: {cuando}{hora}.")
    if m := _ANOTE.fullmatch(p):
        d = hoy - timedelta(days=m["d"] == "ayer")
        es = lambda x: x["creado"] and date.fromtimestamp(x["creado"]) == d
        l = [f"{x['tipo'].capitalize().replace('Devolucion', 'Devolución')} de {S(x['monto'])}{': ' + x['que'] if x['que'] else ''}{', ' + x['contacto'] if x['contacto'] else ''}" for x in reversed(neg.movimientos("0")) if es(x)]
        l += [x["texto"].split("\n")[0][:80] for x in reversed(neg.notas()) if es(x)]
        return _dice(f"{m['d'].capitalize()} anotaste:\n" + "\n".join("• " + x for x in l[:20]) + (f"\nY {len(l) - 20} más." if len(l) > 20 else "") if l else f"{m['d'].capitalize()} no anotaste nada.")
    if (m := _ATIENDO.fullmatch(p)):
        return "qué tengo " + de(m, "d")
    if (m := _QUIEN.fullmatch(p)) and (x := neg.producto(de(m, "q"))[0]):
        l, titulo, *_ = lapso(m["per"], "ano")
        suma, sin = {}, 0
        for y in l:
            if y["producto_id"] == x["id"] and y["tipo"] == "venta":
                if y["contacto"]:
                    suma[y["contacto"]] = suma.get(y["contacto"], 0) + (y["unidades"] or 0)
                else:
                    sin += 1
        if not suma:
            return _dice(f"{titulo} no hay ventas de «{x['nombre']}» con nombre." + (f" Hay {sin} sin nombre." if sin else ""))
        return _dice(f"{titulo} te compraron «{x['nombre']}»:\n" + "\n".join(f"• {c}: {N.corto(round(n, 3))}" for c, n in sorted(suma.items(), key=lambda a: -a[1])[:15]) + (f"\nY hay {sin} {'ventas' if sin > 1 else 'venta'} sin nombre." if sin else ""))
    if (m := _PARA_PAGAR.fullmatch(p)) and (f := neg.fijo(de(m, "q"))):
        if f["pagado"]:
            return _dice(f"«{f['que']}» ya está pago este mes.")
        t = neg.totales(hoy.replace(day=1).isoformat(), hoy.isoformat())
        falta = f["monto"] - (t["entro"] - t["salio"])
        return _dice(f"«{f['que']}» son {S(f['monto'])}. Este mes entró {S(t['entro'])} y salió {S(t['salio'])}. " + (f"Te faltan juntar {S(falta)}." if falta > 0 else "Con eso ya te alcanza."))
    if pregunta and (m := _FIJO.fullmatch(p)) and (f := neg.fijo(de(m, "q"))) and not neg.del_pedido(m["q"])[0]:
        cada = f"«{f['que']}» son {S(f['monto'])} por mes" + (f", vence el {f['dia']}" if f["dia"] else "")
        if m["y"]:
            return _dice(f"Sí, «{f['que']}» ya está pago este mes." if f["pagado"] else f"Todavía no hay un pago anotado este mes. {cada}. Cuando lo pagues escribí «pagué {f['que'].lower()}».")
        return _dice(f"{cada}. " + ("Este mes ya está pago." if f["pagado"] else "Este mes todavía no lo pagaste." if f["dia"] or not m["v"] else f"No anotaste qué día vence. Decime, por ejemplo: «{f['que'].lower()} vence el 10»."))
    if not pregunta and (m := re.fullmatch(r"(?:el |la |los |las )?(?P<q>[^\d$,?]{2,40}?) (?:vencen?|se paga|lo pago|la pago) (?:los |el |todos los )?(?:dia )?(?P<n>\d{1,2})(?: de cada mes| de todos los meses)?", p)) and (f := neg.fijo(de(m, "q"))) and 1 <= int(m["n"]) <= 31 and not f["cuotas"]:
        return f"{f['que']} son {N.corto(f['monto'] / 100)} por mes, el {m['n']}"
    if pregunta and (m := re.fullmatch(r"(?:ya )?(?:pague|pagamos) (?:el |la |los |las )?(?P<q>[^\d$,?]{2,40}?)(?: este mes| del mes)?", p)) and not neg.contacto(de(m, "q")):
        raiz, (l, *_) = set(neg._raiz(m["q"]).split()), lapso("")
        l = [x for x in l if x["tipo"] == "gasto" and raiz and raiz <= set(neg._raiz(x["que"] or "").split())]
        return _dice(f"Sí: este mes anotaste {S(sum(x['monto'] for x in l))} de «{l[0]['que']}», {N.dia_dicho(l[0]['fecha'])}." if l else f"Este mes no encontré un pago de «{de(m, 'q')}». Si ya lo pagaste, escribí, por ejemplo: «pagué 800 de {de(m, 'q').lower()}».")
    if (m := _PAGO.fullmatch(p)) and (c := neg.contacto(de(m, "c"))):
        d, h, titulo = neg.periodo(N._periodo_dicho(m["per"])) if m["per"] else (date.min, date.max, "En total")
        l = [x for x in neg.movimientos(d.isoformat(), h.isoformat(), c["id"]) if x["tipo"] == "cobro" or x["tipo"] == "venta" and not x["fiado"]]
        t = sum(x["monto"] for x in l)
        return _dice(f"{titulo}, {c['nombre']} te pagó {S(t)}." + (f" Todavía te debe {S(c['me_debe'])}." if c["me_debe"] > 0 else ""))
    if m := _CARO.fullmatch(p):
        l = sorted((x for x in neg.productos() if x["precio"]), key=lambda x: x["precio"])
        if not l:
            return _dice("Todavía no hay productos con precio.")
        caro = (m["t"] or m["t3"] or "").startswith("car") or bool(m["t2"]) and "que mas" in p
        x = l[-1 if caro else 0]
        return _dice(f"Lo más {'caro' if caro else 'barato'} es «{x['nombre']}», a {S(x['precio'])}.")
    return None
