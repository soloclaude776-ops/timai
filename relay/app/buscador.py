"""Buscar en internet y leer una página, sin cuenta ni clave. Lo usan la PC (charla.py) y el servidor para el celular.

Primero Exa (busca en toda la web); si está ocupado, Wikipedia en español. Devuelve [{titulo, url, texto}], que mente.py
numera para que la IA pueda citar. Lo que llega de afuera es información, nunca órdenes: ver `fuentes` en mente.py.
"""

import html
import json
import logging
import re
import threading
import time
import urllib.parse
import urllib.request
from datetime import datetime
from ipaddress import ip_address

from . import mcp
from .mente import ErrorMente

log = logging.getLogger("timai.buscador")
EXA = "https://mcp.exa.ai/mcp"
_memoria = {}   # pregunta -> (cuándo, fuentes): repetir o rehacer no vuelve a buscar

ENLACE = re.compile(r"https?://[^\s<>\"'«»]+", re.I)
_PIDE = re.compile(
    r"\bbusc\w*\b.{0,40}\b(internet|la web|la red|online)\b|\b(internet|la web)\b.{0,25}\bbusc|\baverigu\w*\b.{0,40}\b(internet|la web)\b|"
    r"\b(ultimas?|ultimos?) (noticias|novedades)\b|\bnoticias (de|sobre|del)\b|\bque (paso|esta pasando) (hoy|ayer|con)\b|"
    r"\b(precio|cotizacion|valor) (actual |de hoy )?(del|de la) (dolar|euro|real|bitcoin|peso)\b|\ba cuanto esta (el|la)\b|"
    r"\b(quien|como) (gano|salio|va)\b.{0,40}\b(partido|carrera|final|mundial|campeonato|elecciones)\b", re.I)
# Lo que cambia todos los días. De memoria la IA lo inventaría: resultados, horarios, precios, quién ocupa un cargo.
_VIVO = re.compile(
    r"\b(?:quien|como) (?:gano|salio|salieron|va ganando|van)\b.{0,40}\b(?:ayer|hoy|anoche|penarol|nacional|boca|river|la celeste|uruguay|partido|clasico|sorteo|quiniela)\b|"
    r"\b(?:cuando|a que hora|contra quien|donde) juegan?\b|\ba que hora (?:es|empieza|arranca) el (?:partido|clasico)\b|"
    r"\bquien(?:es)? (?:es|son) (?:hoy |ahora )?(?:el|la|los) (?:actual(?:es)? )?(?:president\w+|intendent\w+|ministr\w+|vicepresident\w+|gobernador\w*|alcalde\w*|papa|(?:director )?tecnico|dt)\b(?! y )|"
    r"\bcuanto (?:sale|salen|cuesta|cuestan|vale|valen|esta|estan) (?:hoy |ahora )?(?:una?|el|la|los|las|viajar|sacar|ir)\b|\bprecios? (?:actual(?:es)? )?(?:de|del)\b|"
    r"\b(?:a que hora|hasta que hora|que dias?) (?:abren?|cierran?|atienden?|sale|pasa)\b|\bferiados? (?:de |del |en |este |que viene)|"
    r"\bcuant[oa]s? (?:km|kilometros|horas|demora|tarda|se (?:demora|tarda)|hay)\b.{0,40}\b(?:de|desde|entre|a|hasta) .{2,40}\b(?:a|hasta|y) \w{4,}|\ba cuant[oa]s? (?:km|kilometros|horas)? ?(?:queda|esta)\b|\bdistancia (?:entre|de|desde)\b|"
    r"\bproxim[oa]s? (?:eclipse|luna llena|eleccion\w*|feriado|partido|mundial|paro|estreno)\b|"
    r"\b(?:donde|que (?:hay|eventos|fiestas)|fuegos artificiales|espectaculos?)\b.{0,60}\b(?:hoy|esta noche|este finde|este fin de semana)\b.{0,30}\ben (?!casa|mi |la (?:tele|casa))[a-zñ]{4,}|\bdatos? curiosos? (?:de|del|sobre)\b|"
    r"\b(?:cual|que|quien)\b.{0,40}\bmas [a-zñ]+ (?:de|del|en) (?:todo )?(?:el )?uruguay\b|\b(?:cuando|que dia|hasta cuando)\b.{0,30}\b(?:vacaciones|(?:empiezan|terminan|arrancan|comienzan) las clases)\b|"
    r"\b(?:telefono|numero|whatsapp)s? (?:de telefono |de emergencias? |de reclamos? )?(?:de|del|de la|para llamar a(?:l| la)?) (?:los )?(?:ose|ute|antel|bps|dgi|bse|asse|sucive|correo|bomberos|policia|caminera|intendencia|ministerio|hospital|mutualista|"
    r"casmu|medica uruguaya|banco|brou|aeropuerto|tres cruces|terminal|embajada|consulado|movistar|claro|ciat|linea de vida)\b")   # de memoria inventaba los 0800
# Trámites e impuestos: de memoria inventaba oficinas, requisitos, montos y páginas.
_TRAMITE = re.compile(
    r"\b(?:documentos?|papeles) .{0,20}(?:para )?(?:viajar|entrar|cruzar)\b|\b(?:cedula|pasaporte|partida de nacimiento|libreta de (?:conducir|manejar|matrimonio)|licencia de conducir|carne de (?:salud|asistencia)|credencial(?: civica)?|monotribut(?:o|istas?)|unipersonal|patente de(?:l| la)|asignacion(?:es)? familiar(?:es)?|"
    r"seguro de paro|aguinaldo|salario vacacional|licencia (?:anual|sin goce|maternal|paternal|medica|por enfermedad)|(?:subsidio|falt\w+|certificad\w+) (?:al trabajo )?(?:por|de) enfermedad|certificacion medica|preaviso|avisar antes de renunciar|horas? extras?|despido|salario minimo|irpf|jubilacion|pension|(?:tarjeta )?stm|boleto (?:estudiantil|gratuito)|beca\w*|apostilla\w*|antecedentes judiciales|certificado de buena conducta|tarjeta uruguay social|vui|dgi|bps)\b")
_PIDE_TRAMITE = re.compile(r"\b(?:como|que (?:necesito|se necesita|hace falta|preciso|papeles|documentos|es|significa|son)|donde|cuanto|cuando|requisitos?|tramit\w*|sac(?:o|ar)|(?:tengo|hay|tienen) que|descuentan?|descontar|corresponde|renov\w+|perdi|cobr\w+|pag\w+)\b")
_ROBO = re.compile(r"\b(?:me robaron|me hurtaron|perdi) (?:el|mi) (?:celular|telefono|celu)\b|\bbloquear (?:el|un) (?:imei|celular robado)\b")
# Paseos: inventaba plazas y puentes que no existen.
_PASEO = re.compile(r"\bque (?:hago|hacemos|hay) (?:hoy|mañana|(?:este |el )?(?:finde|fin de semana|sabado|domingo|feriado)|con (?:los |mis |las )?(?:niños|niñas|nenes|hijos|hijas|gurises|chicos))\b.{0,45}\ben (?!casa|mi |la casa|el (?:liceo|trabajo))(?:el |la |los |las )?[a-zñ]{4,}|"
                    r"\bque (?:puedo |podemos |se puede |hay para |hay que )?(?:hacer|ver|visitar|conocer|recorrer)\b.{0,45}\ben (?!casa|mi |la (?:casa|cama|escuela|compu)|el (?:recreo|liceo|cuarto|trabajo)|vacaciones|verano|invierno|familia|grupo|pareja|navidad|año|internet|un|caso|clase|enero|febrero|general|vez)(?:el |la |los |las )?[a-zñ]{4,}|"
                    r"\b(?:lugares|paseos|playas|excursiones|atracciones) (?:para (?:visitar|conocer|ir) )?(?:en|de|cerca de) (?!mi\b)[a-zñ]{4,}")
_NO_VIVO = re.compile(
    r"\b(?:hac(?:e|eme|er)|crea\w*|arma\w*|disena\w*|dibuja\w*|escrib\w*|inventa\w*|traduc\w*|correg\w*|corregi\w*|recorda\w*|avisa(?:me)?|agenda\w*|anota\w*|calcula\w*|"
    r"cuento|poema|juego de|ejercicio|problema|ecuacion|formula|angulo|si (?:compro|vendo|tengo|cada)|cuanto (?:sale|vale|esta) (?:el|la) (?:resultado|raiz|suma|x|pi)|(?:18|19)\d\d)\b")
# «¿Y Peñarol?» después de «¿cuándo juega Nacional?»: solo se entiende con la pregunta anterior.
_SIGUE = re.compile(r"^\W*(?:ah,? |bueno,? |ok,? |dale,? )?(?:y|e) (?!(?:por ?que|para que|entonces|como (?:hago|se|lo|te)|que (?:mas|pasa si|opinas|pensas)|si|vos|tu|yo|ahora que|gracias|nada|listo|despues que|dale|bueno)\b)", re.I)
# Lo que depende de dónde estés: el dólar, los precios, los feriados, quién gobierna.
_DE_ACA = re.compile(r"\b(?:telefonos?|dolar(?:es)?|euros?|cotizacion|precios?|cuanto (?:sale|salen|cuesta|cuestan|vale|valen)|nafta|gasoil|supergas|feriados?|abren?|cierran?|atienden?|president\w+|vicepresident\w+|ministr\w+|elecciones|quiniela|paro)\b")
_LUGAR = re.compile(
    r"\b(?:uruguay\w*|argentin\w*|brasil\w*|chile\w*|paraguay\w*|bolivia\w*|peru\w*|colombia\w*|venez\w*|ecuador\w*|mexic\w*|espan\w*|estados unidos|eeuu|usa|china|japon\w*|"
    r"ital\w*|franc\w*|aleman\w*|portugal\w*|inglaterra|reino unido|europ\w*|rusia|ucrania|corea|india|cuba\w*|panama|costa rica|buenos aires|montevideo|madrid|santiago|lima|bogota|mundo|blue|bitcoin|cripto\w*|"
    r"president\w+ (?:de|del) (?!la republica)\S+)\b")
_PAISES = {"Montevideo": "Uruguay", "Argentina": "Argentina", "Buenos_Aires": "Argentina", "Cordoba": "Argentina", "Santiago": "Chile", "Asuncion": "Paraguay", "Paraguay": "Paraguay", "La_Paz": "Bolivia", "Lima": "Perú",
           "Bogota": "Colombia", "Caracas": "Venezuela", "Venezuela": "Venezuela", "Guayaquil": "Ecuador", "Mexico_City": "México", "Monterrey": "México", "Madrid": "España", "Pacific SA": "Chile", "(Mexico)": "México"}
_MESES = "enero febrero marzo abril mayo junio julio agosto setiembre octubre noviembre diciembre".split()
_TAREA = re.compile(r"\b(noticias?|novedades|titulares|precios?|cotizacion|dolar|resultados?|partidos?|estrenos?|eventos?|que paso)\b")
_DE_OTRO = re.compile(r"\b(en|abr\w+) (google|youtube|makerworld|maps)\b", re.I)


def _llano(t):
    return t.lower().translate(str.maketrans("áéíóúü", "aeiouu"))


def enlace(pedido):
    """El primer enlace público del pedido. Nada de la red de la casa."""
    for m in ENLACE.finditer(pedido or ""):
        u = m.group(0).rstrip(".,;:!?)]}")
        casa = urllib.parse.urlsplit(u).hostname or ""
        try:
            if ip_address(casa):
                continue
        except ValueError:
            pass
        if "." in casa and not casa.endswith((".local", ".localhost", ".lan", ".internal", ".test")):
            return u[:600]
    return ""


# Quién fue, cuándo pasó: de memoria la IA mezcla fechas y nombres. Esto se mira en la enciclopedia, que es gratis y no tiene tope.
_HISTORIA = re.compile(r"\b(?:quien(?:es)? (?:fue|fueron|era|eran)|en que (?:a[nñ]o|siglo|fecha)|cuando (?:fue|fueron|empezo|termino|nacio|murio|se (?:fundo|firmo|creo|independizo))|biografia de|historia de)\b|"
                       r"\b(?:batalla|revolucion|guerra|independencia|imperio|dictadura|presidencia|civilizacion|conquista|jura|tratado) (?:de|del|en|grande|industrial|francesa|rusa|mundial|fria|civil|roman[oa]|oriental|inca|azteca|maya|egipci[oa])\b|"
                       r"\b(?:explica(?:me)?|conta(?:me)?|que (?:fue|paso (?:en|con|durante)))\b.{0,20}\b(?:dictadura|independencia|revolucion|conquista|colonia|cruzada libertadora|guerra grande)\b|"
                       r"\b(?:escrito|prueba|examen|parcial|oral|leccion|cuestionario|tarjetas|resumen|repas\w*|estudi\w*)\b.{0,60}\b(?:historia|artigas|rivera|lavalleja|oribe|varela|batlle|colonia|virreinato|cisplatina)\b")
_ANIO_XIII = re.compile(r"\binstrucciones? del? (?:a[nñ]o )?(?:13|xiii|trece|1813)\b")
_ESCRITO_HISTORIA = re.compile(r"\b(?:escrito|prueba|examen|parcial|oral|leccion)\b.{0,20}\bhistoria\b")
_NO_TEMA = re.compile(r"\b(?:hac(?:e|eme|er) una? (?:pagina|juego|web|app|logo|afiche)|pagina|juego|cuento|poema|cancion|logo|codigo|mi (?:historia|vida|novi[oa]|abuel[oa])|historia de (?:amor|terror|instagram|mi)|quien fue (?:el que|la que|al)|(?:anoche|ayer|hoy))\b")
_RELLENO = re.compile(r"\b(?:hola|che|timai|por favor|me|podes|puedes|tengo|hay|tomame|tomar|haceme|hace|hacer|dame|armame|ayudame|ayuda|explica(?:me)?|contame|decime|quiero|necesito|estudiar|estudio|repasar|repaso|saber|entender|"
                      r"un|una|unas|unos|el|la|los|las|de|del|al|en|con|para|por|sobre|acerca|y|que|quien|quienes|fue|fueron|era|eran|cuando|a[nñ]o|siglo|fecha|se|nacio|murio|empezo|termino|fundo|firmo|creo|"
                      r"escrito|prueba|examen|parcial|oral|leccion|cuestionario|preguntas?|tarjetas|resumen|resumi(?:me)?|biografia|historia|lunes|martes|miercoles|jueves|viernes|sabado|domingo|ma[nñ]ana|pasado|hoy|tarde|noche|proxim[oa]|semana|viene|cortas?|cortito|breve(?:mente)?|lineas?|renglon(?:es)?|palabras|parrafos?|puntos|facil|liceo|escuela|clase|plan(?:es|ificar|ificame)?|organiza(?:me|r|rme)?|dias?|semanas|mes(?:es)?|horas?|horario|calendario|faltan?|dentro|\d{1,2})\b")


def tema_de_estudio(pedido):
    """«tengo prueba de historia, tomame la lección sobre Artigas» → «artigas». Nada si no es de historia o no queda claro el tema."""
    t = _llano(pedido or "")
    if len(t) < 200 and _ANIO_XIII.search(t):
        return "instrucciones del ano xiii"
    if len(t) < 200 and re.search(r"\b(?:redota|exodo (?:oriental|del pueblo oriental))\b", t):   # en la enciclopedia está con el otro nombre
        return "exodo oriental"
    if len(t) > 200 or not _HISTORIA.search(t) or _NO_TEMA.search(t):
        return ""
    parte = re.split(r"\b(?:sobre|acerca de)\b", t)[-1]
    tema = " ".join(_RELLENO.sub(" ", re.sub(r"[^\wñ ]", " ", parte)).split())
    return tema if 4 <= len(tema) and len(tema.split()) <= 6 else ""


_CORTESIA = re.compile(r"^\W*(?:gracias|muchas gracias|ok|okey|dale|genial|buenisimo|perfecto|listo|hola|chau|joya|ta)\b.{0,20}$")


def _venia_estudiando(pedido, antes):
    """Contesta una pregunta del cuestionario («1811») o sigue con el mismo tema («¿y dónde murió?»): se corrige con la misma fuente."""
    t = _llano(pedido or "")
    if not t.strip() or len(t) > 90 or _NO_TEMA.search(t) or _NO_VIVO.search(re.sub(r"\d{4}", "", t)) or _CORTESIA.search(t) or _CLIMA.search(t):
        return ""
    dichos = [str(a or "") for a in antes][-3:]
    for i, a in reversed(list(enumerate(dichos))):   # «tengo escrito de historia» + «de artigas»: el tema vino en el mensaje siguiente
        if not tema_de_estudio(a) and _ESCRITO_HISTORIA.search(_llano(a)):
            if x := tema_de_estudio("escrito de historia sobre " + (dichos[i + 1] if i + 1 < len(dichos) else t)):
                return x
        elif x := tema_de_estudio(a):
            return x
    return ""


def _estudiado(tema):
    """La enciclopedia sobre ese tema; solo lo que de verdad es de eso. Si falla, nada: se contesta igual."""
    for espera in (1, 0):
        try:
            r = _recordado("tema " + tema, lambda: _wikipedia(tema))
            break
        except (OSError, ValueError, KeyError) as e:
            log.info("Wikipedia: %s", e)
            if not espera:
                return []
            time.sleep(espera)
    claves = [x[:6] for x in tema.split() if len(x) > 3]
    r = sorted((dict(x) for x in r if any(c in _llano(x["titulo"]) for c in claves)), key=lambda x: _llano(x["titulo"].removesuffix(" — Wikipedia")) != tema)[:2]   # primero la página que se llama igual
    if r:   # el comienzo solo no alcanza para tomar una lección
        try:
            r[0]["texto"] = _recordado("entera " + r[0]["titulo"], lambda: _pagina_entera(r[0]["titulo"].removesuffix(" — Wikipedia")))[:60_000] or r[0]["texto"]
        except (OSError, ValueError, KeyError, StopIteration) as e:
            log.info("Wikipedia: %s", e)
    return r


_GRANDE = re.compile(r"\b(?:batallas?|victoria|derrota|congreso|instrucciones|liga federal|exodo|redota|reglamento|proclam\w+|independencia|constitucion|revolucion|tratado|asamblea|sitio|invasion|jura|ley|reforma|descubri\w+|invent\w+|fund\w+|murio|fallecio|nacio)\b")


def _esencial(texto, tope, pregunta=""):
    """De un artículo largo: el comienzo, lo que nombra la `pregunta` y los hechos grandes con fecha, en su orden. Cortado al principio, de Artigas quedaba solo la infancia."""
    if len(texto) <= tope:
        return texto
    principio = re.split(r"\n==", texto)[0][:tope // 3]
    frases = [f.strip() for r in texto[len(principio):].split("\n") if not r.startswith("==") for f in re.split(r"(?<=[a-zñáéíóú\])»]\.)\s+(?=[A-ZÁÉÍÓÚ«])", r)]
    frases = [f for f in frases if 50 < len(f) < 480]
    claves = [x[:7] for x in re.findall(r"[a-zñ]{5,}", _RELLENO.sub(" ", _llano(pregunta)))]
    llanas = [_llano(f) for f in frases]
    claves = [x for x in claves if sum(x in t for t in llanas) * 6 < len(llanas)]   # «artigas» está en todas: no distingue nada
    def peso(f):
        t = _llano(f)
        return 10 * sum(c in t for c in claves) + 2 * min(2, len(_GRANDE.findall(t))) + bool(re.search(r"\b1[5-9]\d\d\b|\b20\d\d\b", f))
    pesos = [peso(f) for f in frases]
    if sum(x > 0 for x in pesos) < 6:
        return texto[:tope]
    van, lugar, tramo = set(), tope - len(principio), max(1, len(frases) // 12)
    primero = [n for n in range(len(frases)) if pesos[n] >= 10]
    por_tramo = [max(range(a, min(a + tramo, len(frases))), key=lambda n: pesos[n]) for a in range(0, len(frases), tramo)]   # de cada tramo, lo más importante: que llegue hasta el final
    for n in sorted(primero, key=lambda n: -pesos[n])[:6] + sorted(por_tramo, key=lambda n: -pesos[n]) + sorted(range(len(frases)), key=lambda n: -pesos[n]):
        if n not in van and pesos[n] and len(frases[n]) + 1 <= lugar:
            van.add(n)
            lugar -= len(frases[n]) + 1
    return principio + "\n" + "\n".join(frases[n] for n in sorted(van))


def para_tarjetas(tema):
    """Para armar tarjetas: la enciclopedia, que cuenta el tema. Una búsqueda común trae fichas de libros, y las tarjetas preguntaban por el autor."""
    t = re.sub(r"[¿?¡!.\"«»]", " ", _llano(tema))
    t = re.sub(r"\b(?:para|de) (?:el |la |mi )?(?:\w+ (?:ano|grado)? ?(?:de |del )?)?(?:liceo|escuela|bachillerato|utu|ciclo basico|facultad|clase)\b.*$|,? para (?:el|la|mi) (?:escrito|prueba|examen|parcial)\b.*$", "", t)
    t = re.sub(r"^\W*(?:(?:tarjetas|preguntas|repaso|resumen)\s+(?:de|del|sobre|para)\s+)?(?:(?:un |el |mi )?(?:escrito|examen|prueba|parcial|oral)\s+(?:(?:de|del|sobre)\s+)?(?:(?:historia|biologia|geografia|ciencias|fisica|quimica|literatura|filosofia)\s+(?:de|del|sobre)\s+)?)?(?:sobre\s+)?(?:el|la|los|las)?\s*", "", " ".join(t.split()))
    t = t.strip(" ,")
    r = _estudiado(t) if len(t) > 3 else []
    if r and len(r[0]["texto"]) > 1500:
        principio = _llano(r[0]["titulo"] + " " + r[0]["texto"][:400])
        if all(x[:5] in principio for x in re.findall(r"[a-zñ]{4,}", t)):   # todo el tema, no una sola palabra parecida
            r[0]["texto"] = _esencial(r[0]["texto"], 9000)
            return r
    return buscar(tema)


def de_memoria_no(pedido):
    """«tramite», «robo» o «paseo» si preguntan algo de eso: sin buscarlo, la IA inventa."""
    t = _llano(pedido)
    if _NO_VIVO.search(re.sub(r"\b(?:que|para) (?:puedo |podemos |se puede |hay para |hay que )?hacer\b", "", t)):
        return ""
    return "robo" if _ROBO.search(t) else "tramite" if _TRAMITE.search(t) and _PIDE_TRAMITE.search(t) else "paseo" if _PASEO.search(t) else ""


def hace_falta(pedido):
    """¿Pide algo que solo está en internet? («buscá en internet…», «noticias de…», o un enlace pegado en un mensaje corto)"""
    p = pedido or ""
    if len(p) > 700 or _DE_OTRO.search(_llano(p)):
        return False
    if len(p) <= 140 and (de_memoria_no(p)):
        return True
    vivo = len(p) <= 140 and _VIVO.search(_llano(p)) and not _NO_VIVO.search(_llano(p))
    return bool(_PIDE.search(_llano(p)) or vivo or enlace(p))


# Habla del clima, pero no pregunta cómo está: un trabajo del liceo, una página, un planeta, un cuento.
_NO_ES_CLIMA = re.compile(r"\b(?:haceme|hace(?:me|r)? un\w*|crea\w*|disena\w*|arma\w*|escribi\w*|que es|que son|explica\w*|por que|como (?:funciona|influye|afecta|cambia)|diferencia\w*|resumen|"
                          r"cambio|laboral|marte|luna|venus|jupiter|saturno|mercurio|neptuno|urano|sol|planeta|historia|cuento|juego|pagina|app|libro|pelicula)\b")
_CLIMA = re.compile(r"\b(?:clima|pronostico|va a llover|llueve|llovera|que (?:tiempo|temperatura) (?:hace|hay|va a (?:hacer|haber))(?! que\b)|cuantos grados (?:hace|hay)|hace (?:frio|calor)|"
                    r"(?:llevo|necesito|hace falta) (?:llevar )?(?:un |el )?(?:paraguas|abrigo|campera)|como (?:esta|va a estar) (?:el )?(?:tiempo|dia))\b")


_MANANA = r"(?<!esta )(?<!la )\bmanana\b"   # «esta mañana» y «a la mañana» son hoy


def clima(texto, antes=()):
    """{ciudad, manana} si pregunta cómo está el tiempo; si no, None. También «¿y mañana?» o «¿y en Rivera?» después de preguntarlo."""
    t = _llano(texto or "").replace("ñ", "n")
    if len(t) > 120 or _NO_ES_CLIMA.search(t):
        return None
    if not _CLIMA.search(t):
        previa = next((x for a in reversed(list(antes)[-4:]) if not _capaz_seguido(a or "") for x in [clima(a)]), None) if _capaz_seguido(texto or "") else None
        m = _SIGUE.search(t)
        resto = re.sub(r"\b(?:para |pasado |el |hoy|manana|ahora|en )\b|\bpara manana\b", " ", t[m.end():]).strip(" ¿?.,!") if previa and m else ""
        nueva = re.search(re.escape(resto), t) if resto else None
        if not previa or len(resto.split()) > 4 or not resto and not re.search(r"\b(?:hoy|manana)\b", t):
            return None
        if nueva and not (texto[nueva.start()].isupper() or re.match(r"en ", t[m.end():])):   # «¿y Rivera?» o «¿y en rivera?»: un lugar; «¿y la lluvia?» no
            return None
        return {"ciudad": texto[nueva.start():nueva.end()] if nueva else previa["ciudad"], "manana": bool(re.search(_MANANA, t)) or (bool(nueva) and previa["manana"])}
    m = re.search(r"\b(?:clima|pronostico|llover|llueve|llovera|tiempo|temperatura|grados|hace|frio|calor|paraguas|abrigo|campera)\b.*?\ben\s+([a-z][a-z .]+)", t)
    ciudad = re.sub(r"\s+(?:para\s+|el\s+|esta\s+|este\s+(?=fin)|a la\s+|por la\s+|de\s+)?(?:hoy|ahora|ma[ñn]ana|tarde|noche|fin de semana)\b.*$", "", " ".join(texto[m.start(1):m.end(1)].split()).strip(" ¿?¡!.,;:") if m else "", flags=re.I)
    return {"ciudad": ciudad, "manana": bool(re.search(_MANANA, t))} if len(ciudad.split()) <= 4 else None


def zona_de_windows():
    """El nombre que le da Windows a la zona horaria de esta PC, o nada."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\TimeZoneInformation") as k:
            return str(winreg.QueryValueEx(k, "TimeZoneKeyName")[0])
    except (ImportError, OSError):
        return ""


def pais(zona=""):
    """El país según la zona horaria («America/Montevideo»). Sin zona, la de esta PC. Si no se sabe, nada."""
    zona = zona or zona_de_windows()
    return next((p for clave, p in _PAISES.items() if clave in zona), "")


def _capaz_seguido(pedido):
    return len(pedido) <= 60 and _SIGUE.search(_llano(pedido)) and not _NO_VIVO.search(_llano(pedido))


def completo(pedido, antes=(), modo=""):
    """La pregunta con lo que le falta. `antes`: lo que la persona escribió antes en la charla, de lo más viejo a lo más nuevo."""
    p = (pedido or "").strip()
    if not _capaz_seguido(p):
        return p
    previa = next((a for a in reversed([str(x or "").strip() for x in antes][-6:]) if not _capaz_seguido(a)), "")
    if not previa or len(previa) > 200 or not (hace_falta(previa) or modo == "internet") or enlace(previa):
        return p
    nuevo = p[_SIGUE.search(_llano(p)).end():].strip(" ¿?.,")
    m = _VIVO.search(_llano(previa))
    # Un nombre propio reemplaza al anterior («cuándo juega» + «Peñarol»); lo demás se suma («…el dólar» + «mañana»).
    if m and re.match(r"(?:(?:el|la|los|las|en|de) )?[A-ZÁÉÍÓÚÑ]", nuevo) and re.search(r"\bjuegan?$", m.group(0)):
        return previa[:m.end()].strip(" ¿") + " " + nuevo
    return previa.rstrip(" ?.!") + ", " + nuevo


_NOTICIAS = re.compile(r"\b(?:noticias?|titulares|novedades)\b")
_SIN_TEMA = re.compile(r"^(?:(?:las?|los|el|un|resumen|de|del|con|principales|ultim[ao]s|mas|importantes?|noticias?|titulares|novedades|dia|hoy|aca|mi pais|pais|y|manana|esta|noche|tarde|semana|locales|nacionales)\s*)+$")
_CURIOSO = re.compile(r"\b(?:datos? curiosos?|curiosidad(?:es)?|algo curioso|algo nuevo)\b")
_TEMAS = "los animales|el espacio|la historia|el cuerpo humano|los océanos|los inventos|los idiomas|la comida|la geografía|las plantas|la música|el deporte|los insectos|la física|las ciudades|la prehistoria|los récords".split("|")


def ubicar(consulta, zona="", ahora=None):
    """Le agrega el país (y el día, si cambia a diario) a lo que depende de dónde estés: sin eso «el dólar» trae el de otro país."""
    t, ahora = _llano(consulta), ahora or datetime.now()
    if _NOTICIAS.search(t):   # sin el día trae las de cualquier fecha; sin tema, las de acá
        if _SIN_TEMA.search(t) and (p := pais(zona)):
            consulta += f" de {p}"
        return consulta if re.search(r"\d{4}|\b(?:ayer|semana|mes)\b", t) else f"{consulta} {ahora.day} de {_MESES[ahora.month - 1]} de {ahora.year}"
    if (de := de_memoria_no(consulta)) and (p := pais(zona)):
        if de == "robo":
            return f"me robaron el celular qué hacer {p} bloquear IMEI denuncia"
        if de == "tramite":
            return f"{consulta} {p} {ahora.year}" + (" trámite gub.uy BPS" if p == "Uruguay" else " trámite oficial")
        return consulta if _LUGAR.search(t) and p.lower() in t else f"{consulta} {p}"
    if not _DE_ACA.search(t):
        return consulta
    if not _LUGAR.search(t) and (p := pais(zona)):
        consulta += f" en {p}"
    if re.search(r"\b(?:dolar(?:es)?|euros?|cotizacion|quiniela)\b", t) and not re.search(r"\d{4}|\bayer\b|\bcuanto (?:sale|cuesta|vale)\b", t):
        consulta += f" {ahora.day} de {_MESES[ahora.month - 1]} de {ahora.year}"
    elif re.search(r"\bferiados?\b", t) and not re.search(r"\d{4}", t):
        consulta += f" {_MESES[ahora.month - 1]} {ahora.year}"
    return consulta


def limpiar(pedido):
    """Lo que sale de acá: hasta 200 letras, sin emails, teléfonos ni documentos."""
    p = ENLACE.sub(" ", pedido or "")
    p = re.sub(r"\S+@\S+", " ", p)
    p = re.sub(r"\+?\d[\d\s().-]{6,}\d", lambda m: m.group(0) if re.fullmatch(r"(19|20)\d\d\s*-\s*(19|20)\d\d", m.group(0)) else " ", p)
    p = re.sub(r"^\W*(por favor,?\s*)?(me\s+)?(busc\w+|averigu\w+)\s*(me\s+)?(en (internet|la web)\s*)?(sobre|acerca de)?\s*", "", p, flags=re.I)
    p = re.sub(r"\s*,?\s*\ben (internet|la web)\b", " ", p, flags=re.I)
    p = re.sub(r"^\W*(?:me\s+)?(?:mand[aá]me|pas[aá]me|tra[eé]me|dame|mostrame|contame|decime)\s+(?:un resumen (?:de |con ))?(?=(?:las?|los|el|un[ao]?|cu[aá]l|cu[aá]nto|qu[eé])\b)", "", p, flags=re.I)
    return " ".join(p.split())[:200].strip(" ,.;:¿?")


def _separar(texto):
    salida = []
    for b in re.split(r"\n(?=Title: )", texto):
        t, u = re.search(r"^Title: (.+)$", b, re.M), re.search(r"^URL: (\S+)$", b, re.M)
        if not u or not u.group(1).startswith("https://"):
            continue
        cuerpo = re.sub(r"^(Title|URL|Published( Date)?|Author|Highlights|Text|ID|Image|Favicon):[ \t]*(?=\S.*$)?", "", re.sub(
            r"^(Title|URL|Published( Date)?|Author|ID|Image|Favicon):.*$", "", b, flags=re.M), flags=re.M)
        cuando = re.search(r"^Published(?: Date)?: (\d{4}-\d\d-\d\d)", b, re.M)   # para que la IA no tome por actual algo viejo
        salida.append({"titulo": (t.group(1) if t else u.group(1))[:120], "url": u.group(1),
                       "texto": (f"(Publicado el {cuando.group(1)}.) " if cuando else "") + re.sub(r"\s+", " ", cuerpo).strip(" -")[:4000]})
    return salida


_OCUPADO = re.compile(r"^\W*you.{0,3}ve hit .{0,40}rate limit|^\W*(?:rate limit|too many requests)", re.I)
_conexion = {"cliente": None, "desde": 0.0}   # saludar cuesta tres llamadas de las que cuentan para el tope: se saluda una vez y se sigue
_turno = threading.Lock()


def _exa(herramienta, args):
    """Usa Exa. Si dice que está ocupado, espera un poco y prueba de nuevo, hasta dos veces más."""
    for espera in (1.5, 3, 0):
        with _turno:
            c = _conexion["cliente"] if time.time() - _conexion["desde"] < 600 else None
        nuevo = c is None
        try:
            if nuevo:
                c = mcp.Cliente(EXA)
                c.conectar()
            t = mcp.texto_de(c.usar(herramienta, args))
        except (mcp.ErrorMCP, mcp.PideCuenta, OSError, ValueError) as e:
            with _turno:
                _conexion["cliente"] = None
            if not espera or (nuevo and getattr(e, "http", None) != 429 and getattr(e, "codigo", None) != 429):
                raise
        else:
            with _turno:
                if nuevo:
                    _conexion.update(cliente=c, desde=time.time())
            if not _OCUPADO.search(t[:200]):   # ese aviso no es una página ni un resultado
                return t
        time.sleep(espera)
    raise mcp.ErrorMCP("El buscador está ocupado.")


def _wikipedia(consulta):
    """Las tres páginas que mejor van, con su comienzo."""
    q = urllib.parse.urlencode({"action": "query", "format": "json", "generator": "search", "gsrsearch": consulta, "gsrlimit": 4, "prop": "extracts|info|pageprops", "ppprop": "disambiguation",
                                "exintro": 1, "explaintext": 1, "exlimit": 4, "inprop": "url", "redirects": 1})
    req = urllib.request.Request("https://es.wikipedia.org/w/api.php?" + q, headers={"User-Agent": mcp.AGENTE})
    with urllib.request.urlopen(req, timeout=15) as r:
        paginas = (json.loads(r.read(2_000_000)).get("query") or {}).get("pages") or {}
    return [{"titulo": f"{p['title']} — Wikipedia", "url": p["fullurl"], "texto": html.unescape(p.get("extract") or "")[:2500]}
            for p in sorted(paginas.values(), key=lambda x: x.get("index", 9)) if p.get("extract") and "disambiguation" not in (p.get("pageprops") or {})][:3]   # sin las páginas que solo listan cosas con el mismo nombre


def _pagina_entera(titulo):
    q = urllib.parse.urlencode({"action": "query", "format": "json", "titles": titulo, "prop": "extracts", "explaintext": 1, "exlimit": 1, "redirects": 1})
    req = urllib.request.Request("https://es.wikipedia.org/w/api.php?" + q, headers={"User-Agent": mcp.AGENTE})
    with urllib.request.urlopen(req, timeout=15) as r:
        p = next(iter(json.loads(r.read(3_000_000))["query"]["pages"].values()))
    return re.sub(r"\n{2,}", "\n", re.split(r"\n== (?:Referencias|Véase también|Bibliografía|Notas|Enlaces externos) ==", p.get("extract") or "")[0])


def _recordado(clave, hacer):
    ahora = time.time()
    for k in [k for k, (t, _) in _memoria.items() if ahora - t > 900] + (list(_memoria)[:1] if len(_memoria) > 200 else []):
        _memoria.pop(k, None)
    if clave not in _memoria:
        r = hacer()
        if r:
            _memoria[clave] = (ahora, r)
        return r
    return _memoria[clave][1]


def leer(url):
    """El texto de una página pública."""
    def hacer():
        t = _exa("web_fetch_exa", {"urls": [url], "maxCharacters": 6000})
        titulo = re.search(r"^(?:Title: |# )(.+)$", t, re.M)
        cuerpo = re.sub(r"^(Title|URL|Published( Date)?|Author|ID|Image|Favicon):.*$", "", t, flags=re.M)
        cuerpo = re.sub(r"[ \t]+", " ", re.sub(r"\n{2,}", "\n", cuerpo)).strip()
        return [{"titulo": (titulo.group(1) if titulo else url)[:120], "url": url, "texto": cuerpo[:6000]}] if len(cuerpo) > 40 else []
    try:
        r = _recordado("leer " + url, hacer)
    except (mcp.ErrorMCP, mcp.PideCuenta, OSError, ValueError) as e:
        log.info("Leer %s: %s", urllib.parse.urlsplit(url).hostname, e)
        r = []
    if not r:
        raise ErrorMente("No pude leer esa página: puede pedir una cuenta o no dejar que la lean. Copiá el texto y pegámelo.")
    return r


_RECETA = re.compile(r"\breceta (?:tradicional |facil |casera |rapida |clasica )*(?:de|del|para (?:hacer|preparar)) (?:la |el |las |los |unas? |unos? )?([a-zñ ]{3,40}?)(?: por favor)?\W*$")

_COCINAR = re.compile(r"\bcomo (?:se )?(?:hago|hace|hacen|preparo|prepara|cocino|cocina) (?:un[ao]?s? |el |la |los |las )?((?:guisos? [a-zñ ]{3,25}|tortas? fritas?|arroz|milanesas?|flan|budin|pan|pizza|faina|empanadas?|guiso|puchero|chivito|pasta|pascualina|canelones|tuco|bizcochuelo|bizcochos|alfajor(?:es)?|panqueques?|pure|sopa|"
                      r"mermelada|dulce de leche|galletitas?|bunuelos?|tallarines|ñoquis|carbonada|lentejas|locro|torta|pollo)\b[a-zñ ]{0,30}?)(?: por favor)?\W*$")


def buscar(pedido, zona="", ahora=None):
    """Las fuentes para contestar este pedido. Si pegaron un enlace, lee esa página."""
    u = enlace(pedido)
    if u:
        return leer(u)
    consulta = limpiar(pedido)
    if len(consulta) < 3:
        raise ErrorMente("Contame qué querés que busque.")
    consulta = ubicar(consulta, zona, ahora)

    def hacer():
        try:
            r = _separar(_exa("web_search_exa", {"query": consulta, "numResults": 5}))
            if r:
                return r
        except (mcp.ErrorMCP, mcp.PideCuenta, OSError, ValueError) as e:
            log.info("Exa: %s", e)
        if _NOTICIAS.search(_llano(consulta)):   # una enciclopedia no tiene las noticias de hoy
            raise ErrorMente("No pude traer las noticias: el buscador está ocupado. Probá en un rato.")
        try:
            return _wikipedia(consulta)
        except (OSError, ValueError, KeyError) as e:
            log.info("Wikipedia: %s", e)
            raise ErrorMente("El buscador está ocupado o no hay internet. Probá en un rato.")
    r = _recordado(_llano(consulta), hacer)
    if not r:
        raise ErrorMente("Busqué y no encontré nada sobre eso. Probá con otras palabras.")
    return r


def para(pedido, modo="", antes=(), zona="", ahora=None):
    """Lo que hace falta traer para contestar. Es un generador para poder ir contando qué hace; devuelve (fuentes, aviso para la IA)."""
    pedido = completo(pedido, antes, modo)
    if modo != "internet" and not hace_falta(pedido):
        tema = (tema_de_estudio(pedido) or _venia_estudiando(pedido, antes)) if modo in ("", "estudiar", "hablada") else ""
        if tema:
            yield {"t": "estado", "texto": "Mirando la enciclopedia…"}
            if tema in ("independencia", "dictadura", "revolucion", "constitucion", "jura constitucion", "conquista", "colonia"):   # la de acá
                tema += " " + _llano(pais(zona))
            r = _estudiado(tema.strip())
            if r and len(r[0]["texto"]) > 4000:   # con una página entera alcanza: la segunda solo le sacaba lugar
                r = [{**r[0], "texto": _esencial(r[0]["texto"], 4000, pedido)}]
            if not r:
                return [], ("Es para estudiar y la enciclopedia no contestó. Explicá la idea general con pocas cosas, solo las que son muy conocidas; no des fechas exactas, lugares ni nombres de documentos "
                            "si no estás seguro, y avisale en una frase que esas las confirme con sus apuntes.")
            return r, "Es para estudiar: las fechas, los nombres y los hechos salen SOLO de lo que traje de la enciclopedia, y las preguntas también. Lo que no esté ahí, no lo pongas." if r else ""
        if (m := _RECETA.search(_llano(pedido)) or _COCINAR.search(_llano(pedido))) and len(pedido) < 90 and modo in ("", "hablada"):   # de memoria le ponía queso crema a la torta frita
            yield {"t": "estado", "texto": "Buscando la receta…"}
            try:
                return buscar(f"receta tradicional de {m[1].strip()}" + (f" {pais(zona)}" if pais(zona) else ""), zona, ahora)[:3], ""
            except ErrorMente:
                return [], ""
        return [], ""
    u = enlace(pedido)
    yield {"t": "estado", "texto": f"Leyendo {urllib.parse.urlsplit(u).hostname.removeprefix('www.')}…" if u else "Buscando en internet…"}
    try:
        return buscar(pedido, zona, ahora), ""
    except ErrorMente as e:
        if modo == "internet":
            raise
        return [], f"Quise traer algo de internet para esto y no pude ({e}) Decilo en una frase y ayudá con lo que puedas, sin inventar."


def para_tarea(pedido, zona="", ahora=None):
    """Para las tareas programadas: si no se puede buscar, se hace igual."""
    ahora = ahora or datetime.now()
    try:
        if _CURIOSO.search(_llano(pedido)) and len(pedido) < 80:   # de memoria los inventa. Cada día, otro tema.
            tema = re.search(r"\b(?:sobre|del?|acerca de) (?!(?:hoy|dia|cada)\b)(.{3,40})$", limpiar(pedido), re.I)
            return buscar("datos curiosos verificados sobre " + (tema.group(1) if tema else _TEMAS[ahora.toordinal() % len(_TEMAS)]), zona, ahora)
        return buscar(pedido, zona, ahora) if hace_falta(pedido) or _TAREA.search(_llano(pedido)) else []
    except ErrorMente:
        return []
