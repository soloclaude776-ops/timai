"""Los que venden trabajo y no cosas: «le corté el pelo a Marta 600», «clase de guitarra a Tomás 800», «arreglé el auto de Pedro por 8000, me dio 3000».

Pasa la frase a «le vendí a Marta 1 corte de pelo por 600», que es lo que Timai ya sabe anotar.
"""

import re

from . import negocio as N

_HACER = {"corte": "corte", "cortamos": "corte", "arregle": "arreglo", "arreglamos": "arreglo", "repare": "reparación", "reparamos": "reparación", "pinte": "pintura", "pintamos": "pintura", "lave": "lavado", "lavamos": "lavado",
          "limpie": "limpieza", "limpiamos": "limpieza", "instale": "instalación", "instalamos": "instalación", "cambie": "cambio", "cambiamos": "cambio", "revise": "revisión", "depile": "depilación", "maquille": "maquillaje", "peine": "peinado",
          "planche": "planchado", "cosi": "costura", "afeite": "afeitada", "formatee": "formateo", "hice": "", "hicimos": ""}
_COSA = (r"cortes?|color|tinturas?|clases?|cursos?|cambios?|arreglos?|reparacion(?:es)?|service|lavados?|limpiezas?|fletes?|masajes?|manicuras?|pedicuras?|unas|depilacion(?:es)?|instalacion(?:es)?|consultas?|sesion(?:es)?|peinados?|brushing|"
         r"maquillajes?|pinturas?|mano de obra|afeitadas?|barbas?|revision(?:es)?|formateos?|planchados?|costuras?|turnos?")
_CANT = "|".join(N.CANT)
_NO_ES = re.compile(r"(?:el|la|los|las|un|una|unos|unas|mi|mis|su|sus|domicilio|medida|mano|mil|cuenta|nuevo|pedido|color|gas|nafta)\b")
_PLATITA = re.compile(r"(?:transferencias?|giros?|depositos?|pagos?|compras?|gastos?|descuentos?|rebajas?|prestamos?|favor|vales?|deuda|cuentas?|luz|agua)\b")
_ART = r"(?:el |la |los |las |su |sus )?"
_C = r"(?P<c>[^\d$,]{2,40}?)"
_PLATA = rf"(?:,? (?:por|a|x))? {N._N.format('v')}"
_FIN = r"(?P<fin>(?:,| (?:fiad|y |me |en efectivo|con tarjeta|por transf|hoy|ayer)).*)?"
_LE_HICE = re.compile(rf"(?P<le>les? )?(?P<hice>{'|'.join(_HACER)}) (?:(?P<n>\d{{1,3}}|{_CANT}) )?{_ART}(?P<que>[^\d$,]{{2,60}}?)(?: (?P<prep>a|al|para|de|del|en lo de) {_C})?{_PLATA}{_FIN}")
_CLASE = re.compile(rf"(?:les? )?(?:di|dimos) (?:(?P<n>\d{{1,3}}|{_CANT}) )?(?P<que>(?:clases?|cursos?|talleres|taller|masajes?|sesion(?:es)?)(?: (?:de|particular(?:es)?)[^\d$,]*?)?)(?: (?P<prep>a|al|para) {_C})?{_PLATA}(?P<cu> cada una?| c/u)?{_FIN}")
_NOMBRE = re.compile(rf"(?P<venta>vendi |vendimos )?(?:(?P<n>\d{{1,3}}|{_CANT}) )?(?P<que>(?:{_COSA})\b[^\d$,]*?) (?P<prep>a|al|para) {_C}{_PLATA}{_FIN}")
_LE_VENDI = re.compile(rf"(?P<a>les? vend(?:i|imos) (?:a|al) [^\d$,]{{2,40}}?) (?=(?:{_COSA})\b)")
_HORARIO = re.compile(r"\b(?:a las?|tipo|desde las?|el|el dia) \$?$")   # «turno para Juan mañana a las 17» no son $17
_ADELANTO = re.compile(rf"(?:le )?(?:di|pague|adelante) {N._N.format('v')} (?:de |como )?(?:adelanto|vale) (?:a|al) (?P<c>[^\d$,]{{2,40}})|(?:le )?(?:di|pague) (?:un |una |el )?(?:adelanto|vale) de {N._N.format('w')} (?:a|al) (?P<c2>[^\d$,]{{2,40}})")
_ANTES = (re.compile(r"(?i)^(?:uy,? |ah,? )?(?:me (?:hab[ií]a )?olvid(?:é|e|ado)|me falt[oó]|no) (?:de )?anot(?:ar|é|e) (?:que )?(?=(?:hoy|ayer|anteayer|el|la|le|les|vend|gast|compr|pagu|cobr)\b|[a-záéíóú]*(?:vend|gast|compr|pagu|cobr))"),)


def acomodar(o, neg):
    for x in _ANTES:
        o = x.sub("", o)
    p = N.llano(o)
    t = lambda m, k: o[m.start(k):m.end(k)]
    if m := _ADELANTO.fullmatch(p):
        k, cual = ("v", "c") if m["v"] else ("w", "c2")
        return f"gasté {t(m, k)}{' mil' if m[k + 'm'] else ''} en adelanto a {N._nombre(t(m, cual))}"
    if m := _LE_VENDI.match(p):
        return f"{o[:m.end('a')]} 1 {o[m.end():]}"
    m = _CLASE.fullmatch(p)
    if m and (not m["c"] or not _NO_ES.match(m["c"])):
        return _vender(m, t, t(m, "que"), t(m, "c") if m["c"] else "", neg)
    if m := _LE_HICE.fullmatch(p):
        c = t(m, "c") if m["c"] else ""
        debe = bool(re.search(r"fiad|deb|me (?:dio|pago|dejo)", m["fin"] or ""))
        seguro = c and not _PLATITA.match(m["que"]) and not re.search(r" (?:de|en|a|por|con)$", m["c"]) and not _NO_ES.match(m["c"]) and (m["prep"] == "en lo de" or (m["le"] and m["prep"] in ("a", "al")) or neg.contacto(c) or c[0].isupper() or debe)
        if not seguro:
            return o
        nombre = _HACER[m["hice"]]
        return _vender(m, t, f"{nombre} de {t(m, 'que')}" if nombre and not m["n"] else f"{nombre + ' de ' if nombre else ''}{t(m, 'que')}", c, neg)
    if (m := _NOMBRE.fullmatch(p)) and not _NO_ES.match(m["c"]) and not _HORARIO.search(p[:m.start("v")]):
        c = t(m, "c")
        if m["venta"] or neg.contacto(c) or c[0].isupper() or "fiad" in (m["fin"] or ""):
            return _vender(m, t, t(m, "que"), c, neg)
    return o


_VINO = re.compile(r"(?:cuando (?:vino|vino a comprar|compro|me compro|estuvo|pidio)|(?:cuando fue )?(?:la )?ultima vez que (?:vino|compro)|(?:que|cuanto) (?:me |le )?(?:compro|llevo|cobre|cobre a|vendi|vendi a)) (?:a )?(?P<c>[^\d$,]{2,40}?)(?P<fin> (?:por ultima vez|la ultima vez|la vez pasada))?")


def entender(p, o, neg):
    """«¿Cuándo vino Marta por última vez?»"""
    m = _VINO.fullmatch(p)
    c = m and (m["fin"] or not p.startswith(("que", "cuanto"))) and neg.contacto(o[m.start("c"):m.end("c")])
    return {"que": "compras", "contacto": c["id"]} if c else None


def _vender(m, t, que, c, neg):
    if not m["n"] and re.search(r"^[^\W\d]+s$", N.llano(que).split()[0]):   # «1 uñas» no se dice
        que = f"trabajo de {que}"
    n, plata = m["n"] or "1", t(m, "v") + (" mil" if m["vm"] else "")
    cada = m["n"] and float(N.CANT.get(m["n"]) or m["n"]) > 1 and re.search(r" (?:a|x) \$?[\d.,]+", m[0][:m.end("v") - m.start()]) and not (c and re.search(rf" (?:a|al|para) {re.escape(m['c'])} \$?\d", m[0]))
    return f"{'le vendí a ' + N._nombre(c) + ' ' if c else 'vendí '}{n} {que} {'a' if cada else 'por'} {plata}{t(m, 'fin') if m['fin'] else ''}"
