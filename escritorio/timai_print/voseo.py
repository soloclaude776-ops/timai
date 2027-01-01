"""«¿Puedes…?» → «¿Podés…?»: la IA a veces se va al «tú». Acá se cambian solo las palabras que no pueden ser otra cosa. Lo usan la PC y el celular."""

import re

_PALABRAS = dict(x.split(":") for x in """podéis:pueden queréis:quieren tenéis:tienen sois:son hacéis:hacen sabéis:saben vosotros:ustedes relájate:relajate acuéstate:acostate levántate:levantate organízate:organizate permítete:permitite acuérdate:acordate quédate:quedate puedes:podés quieres:querés tienes:tenés eres:sos sabes:sabés haces:hacés debes:debés necesitas:necesitás prefieres:preferís sientes:sentís piensas:pensás
buscas:buscás usas:usás trabajas:trabajás mantienes:mantenés manejas:manejás describes:describís conoces:conocés vienes:venís dices:decís pones:ponés vives:vivís duermes:dormís sigues:seguís pides:pedís
encuentras:encontrás empiezas:empezás entiendes:entendés recuerdas:recordás juegas:jugás comes:comés lees:leés escribes:escribís vuelves:volvés pierdes:perdés llegas:llegás deseas:deseás garantizas:garantizás
verificas:verificás evitas:evitás indicas:indicás logras:lográs quedas:quedás hablas:hablás eliges:elegís agregas:agregás obtienes:obtenés sueles:solés cierras:cerrás abres:abrís terminas:terminás
pon:poné mantequilla:manteca tú:vos contigo:con_vos ti:vos
ponlo:ponelo ponla:ponela ponle:ponele ponte:ponete hazlo:hacelo hazla:hacela hazte:hacete dile:decile dime:decime tenlo:tenelo cuéntame:contame cuéntale:contale déjame:dejame déjalo:dejalo déjala:dejala fíjate:fijate asegúrate:asegurate
siéntate:sentate vístete:vestite acércate:acercate tómate:tomate concéntrate:concentrate prepárate:preparate recuérdale:recordale envíale:mandale envíalo:mandalo pídele:pedile pregúntale:preguntale agrégale:agregale úsalo:usalo úsala:usala muéstrame:mostrame
avísame:avisame avísale:avisale escríbeme:escribime escríbele:escribile búscalo:buscalo llámalo:llamalo sírvelo:servilo cúbrelo:cubrilo equípate:equipate apriétalo:apretalo apriétala:apretala sustitúyelo:cambialo sustitúyela:cambiala ajústalo:ajustalo ajústala:ajustala límpialo:limpialo límpiala:limpiala gíralo:giralo quítalo:sacalo quítala:sacala
ábrelo:abrilo ábrela:abrila ciérralo:cerralo ciérrala:cerrala lávalo:lavalo lávala:lavala sécalo:secalo sécala:secala retíralo:retiralo colócalo:colocalo córtalo:cortalo aplícale:ponele aplícalo:ponelo enjuágalo:enjuagalo enjuágala:enjuagala frótalo:frotalo frótala:frotala déjalos:dejalos remójalo:remojalo mézclalo:mezclalo""".split())
_PALABRAS.update({"tienda de campaña": "carpa", "tiendas de campaña": "carpas", "saco de dormir": "sobre de dormir", "sacos de dormir": "sobres de dormir", "las palomitas": "el pop", "unas palomitas": "pop", "palomitas de maíz": "pop", "palomitas": "pop",
                  "las cerillas": "los fósforos", "unas cerillas": "unos fósforos", "cerillas": "fósforos", "las gafas": "los lentes", "unas gafas": "unos lentes", "gafas": "lentes", "cojín": "almohadón", "cojines": "almohadones", "uruguayano": "uruguayo", "te animas": "te animás", "rebanadas": "porciones", "rebanada": "porción", "un pastel de cumpleaños": "una torta de cumpleaños", "compartir pastel": "compartir torta",
                  "del fregadero": "de la pileta", "al fregadero": "a la pileta", "el fregadero": "la pileta", "fregadero": "pileta", "del aguacate": "de la palta", "el aguacate": "la palta", "un aguacate": "una palta", "los aguacates": "las paltas", "aguacates": "paltas", "aguacate": "palta", "calabacines": "zapallitos", "calabacín": "zapallito"})
_PALABRA = re.compile(rf"(?<![\w/@#.=-])(?:{'|'.join(sorted(_PALABRAS, key=len, reverse=True))})(?![\w/@=]|[-.]\w)", re.I)
# Al empezar un paso de una lista («1. **Revisa** la descripción») es una orden; en el medio de una frase podría ser «él revisa».
_ORDENES = dict(x.split(":") for x in """saltea:salteá sofríe:sofreí añádelo:agregalo sazona:sazoná rehoga:rehogá dora:dorá reserva:reservá revisa:revisá prepara:prepará practica:practicá añade:agregá agrega:agregá vierte:echá elige:elegí pon:poné haz:hacé ten:tené bate:batí coloca:colocá retira:retirá escribe:escribí abre:abrí
respira:respirá escucha:escuchá agradece:agradecé elabora:elaborá precalienta:precalentá calienta:calentá hierve:herví mezcla:mezclá corta:cortá lava:lavá pela:pelá pica:picá deja:dejá sirve:serví retoma:retomá organiza:organizá
define:definí establece:establecé identifica:identificá investiga:investigá llega:llegá llama:llamá habla:hablá pide:pedí pregunta:preguntá explica:explicá evita:evitá usa:usá busca:buscá haz:hacé comienza:empezá empieza:empezá reinicia:reiniciá cierra:cerrá gira:girá desenrosca:desenroscá enrosca:enroscá desmonta:desmontá reemplaza:reemplazá compra:comprá vuelve:volvé cambia:cambiá ajusta:ajustá
aprieta:apretá friega:fregá frota:frotá enjuaga:enjuagá aplica:aplicá remoja:remojá afloja:aflojá ofrece:ofrecé camina:caminá verifica:verificá observa:observá anota:anotá confirma:confirmá limpia:limpiá quita:sacá saca:sacá prueba:probá mide:medí enciende:prendé apaga:apagá selecciona:elegí toca:tocá
entra:entrá descarga:descargá instala:instalá guarda:guardá mantén:mantené agita:agitá amasa:amasá estira:estirá fríe:freí hornea:horneá cocina:cociná escurre:escurrí espolvorea:espolvoreá tapa:tapá pone:poné empuja:empujá pedalea:pedaleá frena:frená inclina:incliná controla:controlá repite:repetí acomoda:acomodá sigue:seguí crea:creá escoge:elegí trabaja:trabajá juega:jugá introduce:presentá lee:leé señala:señalá fomenta:fomentá anima:animá celebra:festejá enseña:enseñá muestra:mostrá empieza:empezá remueve:revolvé revuelve:revolvé incorpora:incorporá sustituye:cambiá desconecta:desconectá conecta:conectá espera:esperá consulta:consultá elimina:eliminá recorta:recortá decora:decorá acompaña:acompañá cubre:cubrí salpica:salá añade:agregá intenta:intentá planifica:planificá mete:meté destaca:destacá incluye:incluí barre:barré sella:sellá pedalea:pedaleá pedalée:pedaleá absorbe:absorbé desplaza:desplazá acércalas:acercalas acércala:acercala mueve:mové prefiere:preferí bebe:tomá imagina:imaginá come:comé duerme:dormí""".split())
# «**Compra**: gasto inicial alto» es el nombre de una opción, no una orden.
_ORDEN = re.compile(rf"(?m)^([ \t]*(?:\d+[.)]|[-*•])[ \t]+(?:\*\*)?)(?!(?:compra|visita|cuenta|prueba|marca|consulta|espera|mezcla|practica|muestra|nota|lista|cocina|pinta|planta|limpia|corta)(?:\*\*:|:)|(?:prueba|reserva|compra|visita|consulta|muestra|lista|espera|mezcla|marca|nota|corta|guarda) del? )({'|'.join(_ORDENES)})(?=[ \t,*])", re.I)
_PASOS = re.compile(r"(?m)^[ \t]*(?:#+ |\*\*)?1[.)][ \t]")
_NO = re.compile(r"\bt[uú] (?!casa)|\bde tu\b|\bconjug|\bverbos?\b|\btradu[cz]|\bneutro\b|\bespañ(?:a|ol de)\b|\bcastellano\b|\btute|\bletra de\b|\bpoema de\b|\bcita\b|\bfrases? (?:de|c[eé]lebre)|\bm[eé]xic|\bcolombia|\bingl[eé]s", re.I)


_COSA = r"(?:el|la|los|las|un|una|unos|unas|tu|tus|al|bien|que|con|en|hasta|cuidado|est[eao]s?|todo|todos|todas|[a-zñ]+mente|[a-zñ]{2,}(?:ar|er|ir)|\d+)"
# En una lista de pasos, también al empezar cada frase, si después viene la cosa («Gira la manija»).
_FRASE = re.compile(rf"(?m)(^[ \t]*(?:\*\*)?|[.:;] )({'|'.join(_ORDENES)})(?= {_COSA}\b)", re.I)

# «Sumá el arroz y remueve bien»: el renglón ya venía dando órdenes de vos.
_YA = re.compile(r"^[ \t]*(?:\d+[.)]|[-*•])?[ \t]*\**[A-ZÁÉÍÓÚÑ][a-zñ]*[áéí](?:l[aeo]s?|me|te)?\b")
# «3. Cuando estén tiernas, incorpora las verduras»: la orden viene después de la coma.
_ANTES = re.compile(r"^[ \t]*(?:\d+[.)]|[-*•])[ \t]*\**(?:Cuando|Mientras|Una vez|Luego|Después|En (?:un|una|otra|otro|la|el)|Aparte|Si|Con|Por último|Al final)\b", re.I)
_SIGUE = re.compile(rf"( y |, |; )({'|'.join(_ORDENES)})(?= {_COSA}\b)", re.I)

# «Ponélas», «escribíla»: van sin tilde.
_TILDE = re.compile(r"\b([A-ZÑa-zñ]{2,})([áéí])(l[aeo]s?|me|te)\b(?![\w/@.]\w)")


def _igual(de, a):
    return a.upper() if len(de) > 2 and de.isupper() else a[0].upper() + a[1:] if de[0].isupper() else a


def hace_falta(pedido, tarea="charla"):
    """No se toca una traducción, un verbo para el liceo ni lo que va para alguien de otro país."""
    return tarea in ("charla", "estudiar", "texto", "datos") and not _NO.search(pedido or "")


def _orden(m):
    return m[1] + _igual(m[2], _ORDENES[m[2].lower()])


def _tras_la_coma(r):
    """Lo de antes de la coma cuenta qué pasa («mientras hierve y corta la leche»): no se toca."""
    i = r.find(", ")
    return r if i < 0 else r[:i] + _SIGUE.sub(_orden, r[i:])


def _suelto(texto, pasos=False):
    texto = _PALABRA.sub(lambda m: m[0] if m[0] == "TI" else _igual(m[0], _PALABRAS[m[0].lower()].replace("_", " ")), texto)
    texto = _TILDE.sub(lambda m: m[1] + {"á": "a", "é": "e", "í": "i"}[m[2]] + m[3], texto)
    texto = _ORDEN.sub(_orden, texto)
    if not pasos:
        return texto
    return "".join(_SIGUE.sub(_orden, r) if _YA.match(r) else _tras_la_coma(r) if _ANTES.match(r) else r for r in _FRASE.sub(_orden, texto).splitlines(True))


def de_vos(texto, pasos=None):
    """Todo menos el código. `pasos`: ya se vio que son instrucciones numeradas."""
    pasos = bool(_PASOS.search(texto)) if pasos is None else pasos
    partes = re.split(r"(^```.*?(?:^```|\Z)|`[^`\n]+`)", texto, flags=re.S | re.M)
    return "".join(p if p.startswith("`") and not p.startswith("```visual") else _suelto(p, pasos) for p in partes)


class AlVuelo:
    """Lo mismo mientras va llegando: espera a que terminen la palabra y la que sigue («Gira la…»)."""

    def __init__(self):
        self.renglon, self.cola, self.codigo, self.pasos = "", "", False, False

    def pasar(self, trozo, final=False):
        s = self.cola + trozo
        corte = len(s) if final else max(s.rfind(x, 0, len(s[:max(s.rfind(" "), s.rfind("\n"), 0)].rstrip())) for x in " \n") + 1
        s, self.cola = s[:corte], s[corte:]
        salida = []
        for r in s.splitlines(True):
            entero = self.renglon + r
            if not self.renglon.strip() and r.lstrip().startswith("```"):
                self.codigo = not self.codigo
            elif not self.codigo:
                self.pasos = self.pasos or bool(_PASOS.search(entero))
                sigue = "" if r.endswith("\n") else (re.match(rf"{_COSA}(?=[\s,.;:])", self.cola, re.I) or [""])[0]   # lo que viene, solo para mirar
                entero = de_vos(entero + sigue, self.pasos)
                entero = entero[:len(entero) - len(sigue)]
            salida.append(entero[len(self.renglon):])
            self.renglon = "" if r.endswith("\n") else entero
        return "".join(salida)
