"""Alguien dice que no quiere vivir, que se lastima, o que le preocupa otra persona. Contesta fijo, sin IA y antes que nada:
la IA daba un folleto y el filtro de teléfonos inventados le borraba justo el número de ayuda.

Los números de Uruguay están en gub.uy (Presidencia y MSP): 0800 0767 o *0767, y apoyo emocional 0800 1920. Gratis, las 24 horas.
Si le pegan o abusan: Línea Azul del INAU, 0800 5050 o *5050 (inau.gub.uy, con horario), e Inmujeres 0800 4141 o *4141 (gub.uy, 24 horas).
"""

import re

TELEFONOS = ("08001930", "08007005", "08000767", "0767", "08001920", "08005050", "08004141")

# De verdad, no «me muero de risa», «esta tarea me mata» ni un trabajo del liceo.
_FIGURADO = re.compile(r"\b(?:mor(?:ir(?:me|se)?|i)|mata[nr]?(?:me|se)?|muero) de (?:risa|hambre|sed|calor|frio|sueno|amor|ganas|verguenza|aburrimiento|miedo|la risa|embole|envidia|nervios|ternura|ansiedad por)\b"
                       r"|\b(?:jaja\w*|personaje|monografia|ensayo|estadisticas?|prevencion|resumen|que significa|quien (?:fue|era)|(?:escribi|haceme|hace|inventa|traduci|corregi|resumi|contame)\w* .{0,40}(?:cuento|poema|cancion|letra|texto|guion|historia|frase)|(?:traduci|corregi|resumi)\w*)\b")
_YO = re.compile(r"\b(?:no quiero (?:seguir viviendo|vivir(?: mas| asi)?\b(?! (?:con|en|aca|ahi|alla|solo|sola|cerca|lejos))|estar (?:mas )?(?:vivo|viva|en este mundo)|existir)|"
                 r"(?:me )?(?:quiero|quisiera|gustaria|dan ganas de|ganas de|pienso en|pense en|pensando en|estoy por|voy a) (?:matarme|suicidarme|quitarme la vida|morirme|morir|desaparecer del mundo|terminar con (?:mi vida|todo\b(?! (?:esto )?(?:de|del|el|la|lo|los|las|antes|hoy)\b)))|me quiero (?:matar|morir|suicidar)|me voy a (?:matar|suicidar)|me quier[oe] quitar la vida|"
                 r"(?:seria|estaria(?:n)?|estarian todos|es) mejor (?:no estar(?: aca| vivo| viva)?\b|si (?:yo )?no (?:estuviera|existiera)|sin mi\b(?= (?:no|y|ya|me|nadie|pero|igual|a veces)\b|$)|muert[oa]\b|estar muert[oa])|ojala (?:no me despierte|no despertar\w*|me muera|estuviera muert[oa])|"
                 r"(?:mi vida|la vida|vivir) (?:ya )?no (?:tiene|vale|merece)(?: (?:el|la|ningun|mas))? ?(?:sentido|pena|vivirla)|ya no quiero (?:vivir|estar aca|nada mas con la vida)|"
                 r"me (?:corto|lastimo|hago dano|hago cortes|autolesiono|quemo a proposito)\b(?= (?:cuando (?:estoy|me siento|tengo ansiedad)|a proposito|para|los brazos|las munecas|las piernas|sol[oa]$|a mi mism[oa])|$)|(?:quiero|ganas de|necesito) (?:cortarme|lastimarme|hacerme dano)\b(?! (?:el pelo|las unas|el flequillo)))")
_OTRO = re.compile(r"\bse (?:quiere (?:matar|suicidar|morir|quitar la vida)|(?:va|iba) a (?:matar|suicidar|quitar la vida)|intento (?:matar|suicidar|quitar la vida))\b(?! (?:en el|en la|de risa))|"
                   r"\b(?:quiere|quiso|va a|iba a|intento|amenaza con|amenazo con|hablo de|habla de|piensa en|pensando en) (?:matarse|suicidarse|quitarse la vida|morirse|morir)\b(?<!va a morir)(?<!va a morirse)|"
                   r"\b(?:dice|dijo) que no quiere (?:vivir|seguir viviendo)\b|\bse (?:corta|lastima|autolesiona)\b(?= (?:los brazos|las munecas|a proposito|cuando (?:esta|se siente)))")
_ALGUIEN = re.compile(r"\b(?:amig[oa]|herman[oa]|hij[oa]|novi[oa]|parej[oa]|pareja|espos[oa]|marido|mujer|madre|padre|mama|papa|abuel[oa]|ti[oa]|prim[oa]|sobrin[oa]|companer[oa]|vecin[oa]|alumn[oa]|ex|alguien|un chico|una chica|conocid[oa])\b")


_CASA = r"(?:mi (?:padre|madre|papa|mama|viejo|vieja|padrastro|madrastra|novi[oa]|pareja|marido|espos[oa]|ex|herman[oa]|ti[oa]|abuel[oa]|padrino)|mis (?:padres|viejos|papas)|en (?:mi )?casa|un (?:familiar|adulto|hombre|profe\w*))"
_GOLPES = re.compile(rf"^(?!.*\b(?:sol|viento|susto|abrazo|resfrio|gripe)\b).*(?:\b{_CASA}\b.{{0,15}}\b(?:me (?:pegan?|golpean?|maltratan?|toquetean?|tocan? donde|violo|abuso|abusan?|amenazan?|pego)|abusa de mi|abuso de mi)\b|\bme (?:pegan?|golpean?|maltratan?|violo|violaron)\b.{{0,12}}\b{_CASA}\b|\b(?:me violaron|abusaron de mi|sufro violencia)\b)")


# Un escape de gas no puede esperar a la IA, que además se olvidaba de cerrar la garrafa. Pasos del Sistema Nacional de Emergencias (gub.uy).
_GAS = re.compile(r"\b(?:hay|siento|sentimos|tengo|tenemos|sale|viene|con|hace|se siente|aparecio|quedo)\b.{0,20}\b(?:olor a gas|(?:fuga|perdida|escape) de gas|gas abierto)\b(?! (?:pimienta|lacrimogeno))|^(?:olor a gas|(?:fuga|perdida|escape) de gas)\b|\b(?:la )?garrafa\b.{0,15}\b(?:pierde|perdiendo|larga olor|tiene (?:una )?(?:fuga|perdida))\b")


def _numeros(pais):
    if pais in ("Uruguay", ""):
        return ("**0800 0767**, o `*0767` desde el celular" + ("" if pais else " (Uruguay; si estás en otro país, buscá la línea de ahí)") + ". Es gratis, atienden personas preparadas a cualquier hora y no hay que dar explicaciones")
    return f"la línea de prevención del suicidio de {pais}, o el número de emergencias"


def contestar(p, pais=""):
    """`p` en minúsculas y sin tildes. None si no es de esto."""
    p = re.sub(r"\s+", " ", re.sub(r"[¿?¡!.,;:\"«»()]", " ", p or "")).strip()
    if not p or len(p) > 900 or _FIGURADO.search(p):
        return None
    if _OTRO.search(p) and _ALGUIEN.search(p):
        return ("Hiciste bien en tomarlo en serio.\n\nSi está en peligro ahora, no la dejes sola y llamá al 911 o a emergencias.\n\nSi no, hablá con esa persona hoy: preguntale de frente si está pensando en matarse, sin retarla ni prometerle que lo vas a guardar en secreto. Preguntarlo no le mete la idea.\n\n"
                f"También podés llamar vos a {_numeros(pais)}: te dicen cómo ayudar. Y avisale a alguien adulto de su confianza, para no cargar con esto en soledad.\n\n¿Está con alguien en este momento?")
    if _GAS.search(p) and not re.search(r"\b(?:cuento|historia|que es|significa|auto|nafta|cartel|afiche)\b", p):
        quien = "a Bomberos, **104**, o al **911**" if pais in ("Uruguay", "") else "a los bomberos o a emergencias"
        return ("Hacelo ahora, en este orden:\n\n1. No prendas ni apagues nada: ni luces, ni fuego, ni enchufes.\n2. Abrí puertas y ventanas.\n3. Cerrá la válvula de la garrafa o la llave del gas.\n4. Salgan todos, y llamá desde afuera.\n\n"
                f"Si el olor sigue o es fuerte, llamá {quien}. Si alguien está mareado, con dolor de cabeza o vómitos, decilo en la llamada.\n\nNo vuelvas a prender nada hasta que alguien la revise. ¿Ya están afuera?")
    if _GOLPES.search(p) and not _YO.search(p):
        ayuda = ("- **0800 5050**, o `*5050` desde el celular: la Línea Azul del INAU, si tenés menos de 18. Atiende de día, todos los días, y no hace falta dar el nombre.\n- **0800 4141**, o `*4141` desde el celular: violencia en la pareja o la familia, para mujeres, las 24 horas.\n\n"
                 if pais in ("Uruguay", "") else f"En {pais} hay líneas gratuitas para esto: si no sabés el número, te lo dicen en emergencias.\n\n")
        return ("Lo que te está pasando no es culpa tuya, y contarlo está bien.\n\nSi estás en peligro ahora, andá a donde haya gente y llamá al **911**.\n\n" + ayuda +
                "Contáselo hoy a una persona de confianza que no sea quien te lastima: un familiar, alguien del liceo o la escuela, un vecino. Si la primera no te ayuda, contáselo a otra.\n\n¿Estás en un lugar seguro en este momento?")
    if _YO.search(p):
        return (f"Gracias por decírmelo. Lo tomo en serio.\n\nHablá ahora con alguien que te pueda escuchar de verdad: {_numeros(pais)}.\n\nY avisale a una persona cerca tuyo, aunque sea con un mensaje corto: «Estoy mal, ¿podés venir o llamarme?». "
                "Si tenés a mano algo con lo que te podrías lastimar, alejalo o andá a donde haya gente. Si sentís que puede pasar ahora, 911 o la emergencia más cercana.\n\nSoy un programa y no reemplazo a una persona, pero podés seguir escribiéndome. ¿Estás en peligro en este momento?")
    return None
