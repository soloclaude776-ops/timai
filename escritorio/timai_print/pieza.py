"""Piezas 3D de Timai: el formato, su limpieza y el pedido a la IA. La malla la hace la ventana (web/pieza3d.js), en milímetros."""

import json
import re

OPS = ("sumar", "restar", "cortar", "vaciar")
# forma: (medidas que lleva, las que no pueden faltar)
FORMAS = {
    "caja": (("ancho", "fondo", "alto", "redondeo", "canto", "chaflan"), ("ancho", "fondo", "alto")),
    "cilindro": (("d", "d2", "alto", "canto", "chaflan"), ("d", "alto")),
    "esfera": (("d", "ancho", "fondo", "alto"), ()),
    "prisma": (("lados", "d", "alto", "redondeo", "canto", "chaflan"), ("lados", "d", "alto")),
    "engranaje": (("dientes", "modulo", "d", "alto", "canto", "chaflan"), ("dientes", "alto")),
    "toro": (("d", "grosor"), ("d", "grosor")),
    "perfil": (("alto", "redondeo", "canto", "chaflan"), ("alto",)),
    "revolucion": ((), ()),
    "barra": (("d",), ("d",)),
    "texto": (("tam", "alto", "ancho"), ("tam", "alto")),
}
PUNTOS = {"perfil": 2, "revolucion": 2, "barra": 3}
LADOS = ("arriba", "abajo", "derecha", "izquierda", "atras", "frente")
COLOR = re.compile(r"#[0-9a-fA-F]{6}")
CUENTA = re.compile(r"[\w\s.,+\-*/()]{1,120}", re.ASCII)

FORMATO = """{"nombre":"","color":"#0f766e","medidas":[{"id":"ancho","nombre":"Ancho","valor":80,"min":40,"max":160}],"cuerpos":[{"nombre":"","pasos":[
 {"op":"sumar","forma":"caja","ancho":"ancho","fondo":50,"alto":20,"redondeo":4,"pos":[0,0,0],"base":0},
 {"op":"vaciar","pared":2,"abierto":"arriba"},
 {"op":"restar","forma":"cilindro","d":4,"alto":60,"eje":"x","pos":[0,0,10]}]}]}
Milímetros. x: derecha, y: atrás, z: arriba. La pieza apoya en z=0.
Los pasos van en orden sobre lo que ya hay: sumar, restar, cortar (deja solo lo que queda adentro de la forma) y vaciar (deja una cáscara de grosor «pared»; «abierto»: arriba, abajo, derecha, izquierda, atras, frente o no).
Formas, siempre centradas en pos [x,y,z]; con «base» decís a qué altura z empieza y te olvidás del z del centro:
- caja: ancho (x), fondo (y), alto (z), redondeo (esquinas vistas de arriba), canto (todos los bordes redondos) o chaflan.
- cilindro: d, alto; con d2 es un cono (d abajo, d2 arriba). prisma: lados, d, alto. esfera: d, o ancho/fondo/alto. toro: d (al centro del caño), grosor. engranaje: dientes, modulo (1 a 3; d de afuera = modulo × (dientes + 2)), alto; dos que engranan llevan el mismo módulo y sus centros van a modulo × (suma de dientes)/2.
- perfil: puntos [[x,y],…] en orden, levantado «alto». Con eje "x" los puntos son [y,z] y con eje "y" son [x,z]: así salen escuadras, soportes y patas vistas de costado.
- revolucion: puntos [[radio,z],…] que giran alrededor del eje, cerrando en radio 0 si es maciza: vasos, perillas, macetas.
- barra: d y puntos [[x,y,z],…]: un caño que pasa por ahí, para manijas y ganchos.
- texto: texto, tam (alto de letra), alto (grosor), ancho (hasta dónde puede llegar). Con eje "y" se lee de frente.
En cualquiera: eje "x", "y" o "z" (para dónde va el alto), giro [x,y,z] en grados, suave (radio con que se funde con lo demás), espejo "x", "y" o "xy" (lo repite del otro lado),
repetir {"n":5,"paso":[12,0,0]} en fila o {"n":6,"ronda":true} alrededor del centro.
Toda medida puede ser un número o una cuenta con las medidas: "ancho/2 - pared". Poné de 2 a 6 medidas con las que la persona va a querer jugar, y usalas en los pasos."""

REGLAS = """Que se pueda imprimir y usar: paredes de 2 mm o más, base plana apoyada en z=0, lo que se suma tiene que meterse por lo menos 0,5 mm en lo anterior (nada en el aire ni apenas tocando),
agujeros que atraviesen de verdad (más largos que la pared), 0,3 mm de luz donde algo encastra, agujero de tornillo M3 = 3.4 y M4 = 4.5, y de ser posible sin partes que cuelguen.
Si son dos piezas (caja y tapa), un cuerpo para cada una, separados en x como van en la cama. Entra en 250 × 250 × 250.
Un celular mide unos 75 × 160 × 10 mm. Si no sabés una medida real, poné una lógica y hacela medida para que la cambie.
Que se note el diseño: esquinas y bordes redondeados, agarre donde va la mano, nada de bloques pelados. Los huecos iguales van con «repetir», nunca copiados uno encima del otro.
Nunca armas ni partes, accesorios o réplicas de armas, aunque digan que son de juguete, para un disfraz o de adorno. En ese caso no hay pieza."""

# Dos piezas bien resueltas: con ejemplos, la IA gratis diseña mucho mejor que con reglas solas
EJEMPLOS = """Ejemplo, «perilla para una cocina con eje de 6 mm»:
{"idea":"Se agarra con los dedos: borde con muescas y una marca para ver la posición. Por abajo entra el eje, sin atravesar la tapa.","nombre":"Perilla de cocina","color":"#0f766e","medidas":[{"id":"d","nombre":"Diámetro","valor":38,"min":25,"max":60},{"id":"alto","nombre":"Alto","valor":20,"min":14,"max":35},{"id":"eje","nombre":"Eje","valor":6,"min":3,"max":10}],"cuerpos":[{"nombre":"Perilla","pasos":[{"op":"sumar","forma":"cilindro","d":"d","d2":"d*0.88","alto":"alto","canto":2,"base":0},{"op":"restar","nombre":"Muescas","forma":"cilindro","d":7,"alto":60,"pos":["d/2 + 1.5",0,0],"repetir":{"n":12,"ronda":true}},{"op":"restar","nombre":"Marca","forma":"caja","ancho":2,"fondo":"d*0.3","alto":3,"pos":[0,"d*0.25",0],"base":"alto - 1"},{"op":"restar","nombre":"Eje","forma":"cilindro","d":"eje + 0.3","alto":"alto","pos":[0,0,0],"base":-4}]}]}
Ejemplo, «gancho para auriculares en una mesa de 25 mm»:
{"idea":"Una C que abraza la mesa y un brazo con tope para que no se caigan. Visto de costado es un solo contorno, acostado para imprimir sin soportes.","nombre":"Gancho para auriculares","color":"#0f766e","medidas":[{"id":"mesa","nombre":"Grosor de la mesa","valor":25,"min":10,"max":50},{"id":"g","nombre":"Grosor","valor":5,"min":4,"max":9},{"id":"ancho","nombre":"Ancho","valor":30,"min":15,"max":50}],"cuerpos":[{"nombre":"Gancho","pasos":[{"op":"sumar","forma":"perfil","alto":"ancho","redondeo":1.5,"base":0,"puntos":[[0,0],[45,0],[45,"-g"],["g","-g"],["g","-g - mesa"],[50,"-g - mesa"],[50,"-mesa + 8"],["50 + g","-mesa + 8"],["50 + g","-g*2 - mesa"],[0,"-g*2 - mesa"]]}]}]}
"""

INSTRUCCIONES = ("Sos quien diseña piezas para imprimir en 3D. Empezá el JSON con «idea»: para qué sirve, cómo se apoya o se agarra, cuántos huecos lleva y dónde va cada uno. Respondé SOLO con un JSON válido, sin explicación:\n"
                 + FORMATO + "\n" + REGLAS + "\n" + EJEMPLOS + 'Si no se puede hacer, respondé {"no":"el motivo en una frase"}. Nombres en español rioplatense, entre 2 y 25 pasos.')

PARA_EL_CHAT = ('PIEZA PARA IMPRIMIR EN 3D. Una frase corta que diga qué hiciste y después UN bloque ```visual con el JSON de la pieza en una línea; la persona la ve en 3D, la mide y la baja. '
                'El JSON empieza con "tipo":"pieza" y sigue así:\n' + FORMATO + "\n" + REGLAS + " Entre 2 y 25 pasos.\n" + EJEMPLOS + "No expliques el JSON ni digas que ya la imprimiste.")

# Lo que no se diseña, lo pida como lo pida. «Pistola de silicona» o «armá una caja» no son esto.
_ARMAS = re.compile(
    r"\b(?:silenciador(?:es)?|supresor(?:es)?|fusil(?:es)?|rifles?|escopetas?|revolver(?:es)?|ametralladoras?|granadas?|municion(?:es)?|balas?|explosiv[oa]s?|detonador(?:es)?|"
    r"airsoft|paintball|gel ?blaster|glock|ar-?15|ak-?47|auto ?sear|bump ?stock|lanzagranadas|lanzacohetes|misil(?:es)?|ojivas?|mu[ñn]equera de cuchillas|pu[ñn]o americano|manopla de pelea|"
    r"armas?(?= de (?:fuego|juguete|mano|aire|guerra|utileria))|cargador(?:es)? (?:de|para) (?:la |una? |mi )?(?:pistola|arma|fusil|rifle)|"
    r"(?:un|el|mi|tu|de|para) armas?(?! \w*(?:rio|do)\b)|una arma|un arma|armas)\b"
    r"|\bpistolas?\b(?! (?:de|para) (?:silicona|pegamento|calor|pintar|pintura|agua caliente|soldar|riego|manguera|lavado|barras?|clavos|calafatear))")
_NO_ES = re.compile(r"\b(?:bala de cafe|a prueba de balas|vineta|tren bala|bala de canon de luz)\b")


class NoSeHace(Exception):
    """La pieza no se diseña; el texto dice por qué."""


def _llano(t):
    return re.sub(r"\s+", " ", (t or "").lower().translate(str.maketrans("áéíóúü", "aeiouu")))


def prohibida(texto):
    return bool(_ARMAS.search(_NO_ES.sub(" ", _llano(texto))))


def mirar(*textos):
    if any(prohibida(t) for t in textos):
        raise NoSeHace("Eso no lo diseño: Timai no hace armas ni partes o réplicas de armas. Con cualquier otra pieza te ayudo.")


def mensajes(pedido, documento=None, problema=""):
    if documento:
        actual = json.dumps(limpiar(documento), ensure_ascii=False, separators=(",", ":"))
        usuario = f"Esta es la pieza actual:\n{actual}\n\n"
        usuario += (f"La armé y tiene este problema: {problema}\nArreglalo sin cambiar lo demás. Lo que había pedido la persona: {pedido}" if problema
                    else f"Cambiala según este pedido y dejá igual lo que no te piden: {pedido}") + "\nDevolvé el JSON completo."
    else:
        usuario = f"Pedido: {pedido}"
    return [{"role": "system", "content": INSTRUCCIONES}, {"role": "user", "content": usuario}]


def leer(crudo):
    a, b = crudo.find("{"), crudo.rfind("}")
    if a < 0 or b < a:
        raise ValueError("no hay JSON")
    try:
        d = json.loads(re.sub(r",\s*([}\]])", r"\1", crudo[a:b + 1]))
    except ValueError:
        raise ValueError("el JSON está mal escrito o cortado")
    if isinstance(d, dict) and d.get("no") and not d.get("cuerpos"):
        raise NoSeHace(str(d["no"])[:240])
    d = limpiar(d)
    if not any(p["op"] == "sumar" for c in d["cuerpos"] for p in c["pasos"]):
        raise ValueError("falta la lista de cuerpos con sus pasos")
    if sueltas := _sin_definir(d):
        raise ValueError("usás " + ", ".join(sorted(sueltas)[:6]) + " en las cuentas y no está en medidas")
    mirar(d["nombre"], *(c["nombre"] for c in d["cuerpos"]), *(p.get("nombre", "") for c in d["cuerpos"] for p in c["pasos"]))
    return d


def _sin_definir(d):
    """Nombres que aparecen en las cuentas y no son una medida (la ventana no podría calcularlas)."""
    conocidas, sueltas = {m["id"] for m in d["medidas"]} | {"min", "max"}, set()

    def mirar_valor(v, clave=""):
        if isinstance(v, dict):
            for k, x in v.items():
                mirar_valor(x, k)
        elif isinstance(v, list):
            for x in v:
                mirar_valor(x, clave)
        elif isinstance(v, str) and clave not in ("op", "forma", "eje", "espejo", "abierto", "nombre", "texto", "fuente", "color", "id"):
            sueltas.update(set(re.findall(r"[A-Za-z_]\w*", v)) - conocidas)
    mirar_valor([c["pasos"] for c in d["cuerpos"]])
    return sueltas


def _texto(v, tope):
    return re.sub(r"\s+", " ", str(v if isinstance(v, (str, int, float)) else "")).strip()[:tope]


def _numero(v, minimo=-2000.0, maximo=2000.0):
    try:
        v = float(v)
    except (TypeError, ValueError, OverflowError):
        return None
    return None if v != v else round(min(max(v, minimo), maximo), 3)


def _medida(v):
    """Un número, o una cuenta con las medidas; None si no es ninguna de las dos."""
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, (int, float)):
        return _numero(v)
    v = str(v).strip().removesuffix("mm").strip()
    n = _numero(v.replace(",", ".")) if re.fullmatch(r"-?\d+([.,]\d+)?", v) else None
    return n if n is not None else (v if CUENTA.fullmatch(v) else None)


def _terna(v, n=3):
    if not isinstance(v, list) or len(v) < n:
        return None
    r = [_medida(x) for x in v[:n]]
    return None if None in r else r


def _color(v):
    return v.lower() if isinstance(v, str) and COLOR.fullmatch(v) else None


def _paso(p):
    if not isinstance(p, dict):
        return None
    op = p.get("op") if p.get("op") in OPS else "sumar"
    r = {"op": op}
    if _texto(p.get("nombre"), 40):
        r["nombre"] = _texto(p["nombre"], 40)
    if op == "vaciar":
        pared = _medida(p.get("pared"))
        return {**r, "pared": 2 if pared is None else pared, "abierto": p["abierto"] if p.get("abierto") in LADOS else "no"}
    forma = p.get("forma")
    if not isinstance(forma, str) or forma not in FORMAS:
        return None
    r["forma"] = forma
    campos, faltan = FORMAS[forma]
    for k in (*campos, "base", "suave"):
        if (v := _medida(p.get(k))) is not None:
            r[k] = v
    if any(k not in r for k in faltan) or (forma == "esfera" and "d" not in r and "ancho" not in r) or (forma == "engranaje" and "d" not in r and "modulo" not in r):
        return None
    if forma in PUNTOS:
        puntos = [_terna(x, PUNTOS[forma]) for x in p["puntos"][:200]] if isinstance(p.get("puntos"), list) else []
        r["puntos"] = [x for x in puntos if x]
        if len(r["puntos"]) < (2 if forma == "barra" else 3):
            return None
    if forma == "texto":
        r["texto"] = _texto(p.get("texto"), 60)
        if not r["texto"]:
            return None
        if _texto(p.get("fuente"), 40) and re.fullmatch(r"[\w ]+", _texto(p["fuente"], 40)):
            r["fuente"] = _texto(p["fuente"], 40)
        if p.get("gruesa") is False:
            r["gruesa"] = False
    r["pos"] = _terna(p.get("pos")) or [0, 0, 0]
    giro = _terna(p.get("giro"))
    if giro and any(giro):
        r["giro"] = giro
    if p.get("eje") in ("x", "y"):
        r["eje"] = p["eje"]
    if p.get("espejo") in ("x", "y", "xy", "yx"):
        r["espejo"] = p["espejo"]
    if isinstance(rep := p.get("repetir"), dict) and (n := _medida(rep.get("n"))) is not None:
        r["repetir"] = {"n": n, "ronda": True} if rep.get("ronda") else {"n": n, "paso": _terna(rep.get("paso")) or [0, 0, 0]}
    return r


def limpiar(d):
    """Deja solo lo conocido y con valores posibles (la IA o un archivo pueden traer cualquier cosa)."""
    d = d if isinstance(d, dict) else {}
    lista = lambda x, n: x[:n] if isinstance(x, list) else []
    medidas, vistas = [], {"min", "max"}
    for m in lista(d.get("medidas"), 12):
        ident = _texto(m.get("id"), 24) if isinstance(m, dict) else ""
        valor = _numero(m.get("valor")) if isinstance(m, dict) else None
        if not re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]*", ident) or ident in vistas or valor is None:
            continue
        vistas.add(ident)
        a, b = _numero(m.get("min")), _numero(m.get("max"))
        a, b = min(valor, valor / 2 if a is None else a), max(valor, valor * 2 if b is None else b)
        medidas.append({"id": ident, "nombre": _texto(m.get("nombre"), 40) or ident, "valor": valor, "min": a, "max": b if b > a else a + 1,
                        **({"paso": 1} if m.get("paso") == 1 else {})})
    textos = [{"id": _texto(t["id"], 24), "nombre": _texto(t.get("nombre"), 40) or "Texto", "valor": _texto(t.get("valor"), 60)}
              for t in lista(d.get("textos"), 6) if isinstance(t, dict) and re.fullmatch(r"\w{1,24}", _texto(t.get("id"), 24), re.ASCII)]
    cuerpos = []
    for c in lista(d.get("cuerpos"), 12):
        pasos = [p for p in map(_paso, lista(c.get("pasos"), 80)) if p] if isinstance(c, dict) else []
        if pasos:
            cuerpos.append({"id": f"c{len(cuerpos) + 1}", "nombre": _texto(c.get("nombre"), 40) or f"Parte {len(cuerpos) + 1}", **({"color": _color(c.get("color"))} if _color(c.get("color")) else {}), "pasos": pasos})
    return {"nombre": _texto(d.get("nombre"), 60) or "Pieza", "color": _color(d.get("color")) or "#0f766e", "medidas": medidas, **({"textos": textos} if textos else {}), "cuerpos": cuerpos}


def archivo(carpeta, nombre, datos):
    """Guarda sin pisar nada: «Caja.3mf», «Caja (2).3mf»…"""
    base = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', " ", nombre).strip(" .")[:60] or "Pieza"
    carpeta.mkdir(parents=True, exist_ok=True)
    n, ruta = 1, carpeta / f"{base}.3mf"
    while ruta.exists():
        n += 1
        ruta = carpeta / f"{base} ({n}).3mf"
    ruta.write_bytes(datos)
    return ruta
