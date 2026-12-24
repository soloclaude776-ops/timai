"""Dibuja las publicaciones de Timai para redes y deja el calendario que lee el servidor (relay/app/redes.py).

    ..\\escritorio\\.venv\\Scripts\\python.exe armar_redes.py

Salen en web/redes/NN.jpg (1080×1350, lo que pide Instagram) y relay/app/redes.json. Para sumar una, agregala al final de
POSTS: el orden es el de publicación. No usa IA ni servicios: solo Pillow, las fotos de la web y la carita.
"""

import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

RAIZ = Path(__file__).resolve().parent.parent
IMG, SALIDA = RAIZ / "web" / "img", RAIZ / "web" / "redes"
LOGO = RAIZ / "relay" / "static" / "icono-512.png"
W, H, M = 1080, 1350, 72
FONDO, SUPERFICIE, BORDE = (20, 22, 25), (35, 39, 43), (52, 58, 63)
CREMA, TENUE, ACENTO, CARBON = (244, 243, 239), (168, 173, 177), (45, 212, 191), (20, 22, 25)
F = "C:/Windows/Fonts/"
FIN = "\n\nTimai es un agente de IA hecho en Uruguay. Gratis durante la beta: timaitec.com"

# (tipo, etiqueta, título, título en color, contenido, texto de la publicación, hashtags)
#   charla: [(quién, texto)…] · puntos: [texto…] · codigo: «líneas» · foto: (archivo, epígrafe)
POSTS = [
    ("charla", "Hecho en Uruguay", "Un agente de IA", "que habla como vos.", [("yo", "Che, ¿me das una mano con la compu?"), ("timai", "Dale. Contame qué necesitás y lo vemos.")],
     "Timai es un agente de IA hecho en Uruguay, por uruguayos. Le hablás como le hablás a cualquiera y te contesta igual: de vos, claro y sin vueltas.\n\nCharla, programa, diseña y te recuerda las cosas, en la PC y en el celular.", "#HechoEnUruguay #InteligenciaArtificial #Uruguay"),
    ("charla", "Recordatorios", "Decíselo", "y olvidate.", [("yo", "Timai, agendame para mañana a las 3 que tengo que mirar el mail"), ("timai", "Listo, te aviso mañana a las 15:00: mirar el mail.")],
     "¿Cuántas cosas se te pasan por no anotarlas? A Timai se lo decís y te avisa a la hora, arriba de todo lo que tengas abierto en la PC.", "#Productividad #Organizacion #Uruguay"),
    ("puntos", "Aprender a programar", "¿Qué es una", "variable?", ["Es una caja con nombre.", "Adentro guardás un dato: un número, un texto.", "Cuando lo necesitás, llamás a la caja por su nombre.", "Si cambiás lo de adentro, el nombre sigue igual."],
     "Lo primero que se aprende al programar, sin vueltas: una variable es una caja con nombre.\n\nGuardá esta publicación si estás arrancando.", "#Programacion #AprenderAProgramar #JavaScript"),
    ("foto", "Código", "Pedís una página", "y la ves andando.", ("app-pagina.webp", "Hecha con un pedido, en Timai Desktop"),
     "Escribís «haceme un sistema solar que se mueva» y aparece andando al lado de la charla. Tocás una parte y pedís el cambio.\n\n¿Qué página le pedirías?", "#Programacion #DesarrolloWeb #IA"),
    ("charla", "Todos los días", "El vaso de agua", "que siempre olvidás.", [("yo", "Recordame todos los días a las 10 tomar agua"), ("timai", "Listo, te aviso todos los días a las 10:00: tomar agua.")],
     "Se lo pedís una vez y queda para siempre. También entiende «cada dos horas», «los martes y jueves» o «de lunes a viernes».", "#Habitos #Salud #Organizacion"),
    ("puntos", "Pedir mejor", "Tres datos que", "mejoran la respuesta.", ["Para quién es: «para mi hermano de 10 años».", "Cómo lo querés: «en cinco renglones».", "Un ejemplo de lo que te gusta."],
     "La IA no adivina. Con estos tres datos la respuesta cambia muchísimo, en Timai y en cualquier otra.\n\nProbalo con tu próximo pedido.", "#InteligenciaArtificial #Tips #IA"),
    ("foto", "Diseño", "Nueve afiches", "para elegir.", ("app-diseno.webp", "Diseño, en Timai Desktop"),
     "Decís para qué es, ponés tus textos y elegís entre nueve opciones ya armadas. Después cambiás colores, letras y fotos a mano.", "#DisenoGrafico #Afiches #Emprendedores"),
    ("codigo", "Aprender a programar", "Tu primer", "programa.", ["let nombre = \"Ana\";", "", "console.log(\"Hola, \" + nombre);", "", "// Hola, Ana"],
     "Tres renglones y ya programaste. Copialo, cambiá el nombre por el tuyo y corré.\n\nEn Timai hay un botón «Correr» para probarlo ahí mismo.", "#JavaScript #AprenderAProgramar #Programacion"),
    ("charla", "Navega por vos", "Lo busca", "y te cuenta.", [("yo", "Fijate cuánto sale un rollo de filamento PLA de un kilo"), ("timai", "Lo busco. Vas a ver cada paso en el navegador.")],
     "Le decís qué buscar y navega a la vista: abre páginas, busca y te cuenta lo que encontró. Antes de comprar, mandar o aceptar algo, te pregunta. Y nunca escribe tus contraseñas.", "#AgenteDeIA #InteligenciaArtificial #Tecnologia"),
    ("puntos", "Seguridad", "Lo que nunca le", "cuentes a una IA.", ["Contraseñas y códigos que te llegan por SMS.", "Números de tarjeta.", "Fotos de documentos.", "Secretos de otra persona."],
     "Vale para todas, también para Timai. Si un dato no se lo darías a un desconocido, no lo escribas en un chat.", "#Ciberseguridad #Privacidad #Consejos"),
    ("foto", "Timai Print", "Tu impresora 3D,", "a un mensaje.", ("print.webp", "Timai Print, en beta"),
     "Mirá cómo va por la cámara, recibí un aviso cuando termina y pedile que pause, desde el celular. Hoy anda con la Bambu Lab A1.\n\nImagen ilustrativa hecha con IA.", "#Impresion3D #BambuLab #Maker"),
    ("charla", "Para estudiar", "Explicámelo", "como si tuviera 10.", [("yo", "Explicame la fotosíntesis fácil"), ("timai", "La planta cocina su comida: junta luz, agua y aire, y le sobra oxígeno.")],
     "Pedile que te lo explique fácil, que te tome una prueba o que te arme un cuestionario. Y si algo no cierra, repreguntale.\n\nOjo: revisá los datos importantes con tu libro o tu profe.", "#Estudiar #Liceo #Educacion"),
    ("puntos", "Aprender a programar", "¿Qué es un", "bucle?", ["Es repetir sin escribir lo mismo mil veces.", "«Mientras haya platos, lavá uno».", "Siempre tiene que tener un final.", "Si no lo tiene, el programa se cuelga."],
     "Un bucle repite una tarea hasta que algo se cumple. Si alguna vez se te colgó un programa, capaz que fue un bucle sin final.", "#Programacion #AprenderAProgramar #Codigo"),
    ("charla", "Rioplatense", "Entiende el", "«ta» y el «bo».", [("yo", "Bo, ta, dejalo así nomás"), ("timai", "Ta, queda así.")],
     "Lo pensamos en rioplatense desde el primer día. No hace falta hablarle en neutro.\n\n¿Qué palabra bien uruguaya le probarías?", "#Uruguay #Rioplatense #HechoEnUruguay"),
    ("foto", "Código", "Cada cambio,", "antes de aceptarlo.", ("app-codigo.webp", "Código, en Timai Desktop"),
     "Timai cambia los archivos de tu carpeta, pero primero te muestra qué va a tocar. Lo probás al lado y, si no te gusta, volvés atrás.", "#Programacion #Desarrollo #IA"),
    ("puntos", "Emprender", "Un afiche que", "se entiende.", ["Una sola idea, bien grande.", "Cuándo, dónde y cuánto.", "Dos colores alcanzan.", "Miralo de lejos: ¿se lee?"],
     "Cuatro cosas para revisar antes de publicar el afiche de tu feria, tu negocio o tu toque.", "#Emprendedores #Diseno #Marketing"),
    ("charla", "Manos libres", "Decí «Timai»", "y aparece.", [("yo", "Timai"), ("timai", "Te escucho.")],
     "Vive arriba de tu pantalla. Si te molesta, la sacás. Cuando la necesitás, decís «Timai» y vuelve.\n\nEspera su nombre en tu PC: hasta que la nombrás, no manda nada a internet.", "#AsistenteVirtual #Windows #IA"),
    ("codigo", "Aprender a programar", "Que la compu", "decida.", ["let hora = 22;", "", "if (hora >= 21) {", "  console.log(\"A dormir\");", "} else {", "  console.log(\"Todavía no\");", "}"],
     "«Si pasa esto, hacé aquello». Con un «if» tu programa empieza a tomar decisiones.\n\nCambiá la hora y mirá qué contesta.", "#JavaScript #Programacion #AprenderAProgramar"),
    ("puntos", "Inteligencia artificial", "¿Qué es un", "agente de IA?", ["Un chat te contesta.", "Un agente, además, hace: abre, busca, programa, avisa.", "Trabaja por pasos.", "Uno bueno te pregunta antes de lo importante."],
     "Se habla mucho de agentes. La diferencia es simple: el chat te dice cómo; el agente lo hace con vos.\n\nTimai es un agente, y siempre pregunta antes de lo importante.", "#AgenteDeIA #InteligenciaArtificial #Tecnologia"),
    ("foto", "Diseño", "Y lo terminás", "a tu gusto.", ("app-editor.webp", "El editor de Diseño"),
     "Colores, formas, capas y letras. Lo bajás listo para imprimir o para subir a las redes.", "#DisenoGrafico #Emprendedores #Creatividad"),
    ("charla", "Conectores", "Con lo que", "ya usás.", [("yo", "¿Qué tengo pendiente en Trello?"), ("timai", "Lo miro. Si hay que cambiar algo, primero te pregunto.")],
     "Notion, Trello, GitHub y muchos más. Ves qué puede hacer cada conector y lo desconectás cuando quieras.", "#Productividad #Trello #Notion"),
    ("puntos", "Aprender a programar", "Cuando", "no anda.", ["Leé el error: casi siempre dice el renglón.", "Deshacé lo último que cambiaste.", "Probá un pedacito por vez.", "Explicáselo a alguien, aunque sea a un pato de goma."],
     "A todos nos pasa. Lo del pato de goma es en serio: al explicarlo en voz alta, muchas veces encontrás el error solo.", "#Programacion #Debugging #Codigo"),
    ("charla", "Tareas", "Que te avise", "si se cae tu página.", [("yo", "Avisame si mi página deja de andar"), ("timai", "La reviso cada tanto y te aviso al celular.")],
     "Las tareas programadas corren en nuestro servidor, así que andan con tu PC apagada. También: el clima cada mañana o las noticias de un tema.", "#Automatizacion #Web #Emprendedores"),
    ("puntos", "Privacidad", "Tus charlas", "quedan en tu PC.", ["No las guardamos en nuestro servidor.", "Las claves van cifradas.", "No vendemos tus datos.", "En la web decimos qué empresas procesan qué."],
     "La IA necesita leer lo que le escribís para contestarte, y en nuestra página de Privacidad está dicho con nombre y apellido quién lo recibe. Sin letra chica.", "#Privacidad #DatosPersonales #Tecnologia"),
    ("foto", "En desarrollo", "Un día va a tener", "cuerpo.", ("tech.webp", "Timai Tech, en desarrollo"),
     "Estamos trabajando en Timai Tech: el mismo Timai, con carita, arriba de tu escritorio. Todavía no está a la venta.\n\n¿Qué te gustaría que hiciera?\n\nImagen ilustrativa hecha con IA.", "#Robotica #HechoEnUruguay #Tecnologia"),
    ("codigo", "Aprender a programar", "Contar hasta 5", "sin cansarse.", ["for (let i = 1; i <= 5; i++) {", "  console.log(\"Vuelta \" + i);", "}", "", "// Vuelta 1 … Vuelta 5"],
     "Un «for» repite y cuenta al mismo tiempo. Cambiá el 5 por 100: la compu no se queja.", "#JavaScript #AprenderAProgramar #Codigo"),
    ("puntos", "Inteligencia artificial", "La IA también", "se equivoca.", ["Puede inventar un dato y decirlo convencida.", "Pedile de dónde lo sacó.", "Compará con otra fuente.", "Lo importante lo decidís vos."],
     "Timai también se puede equivocar. Usala para avanzar más rápido, y revisá lo que importa.", "#InteligenciaArtificial #PensamientoCritico #Educacion"),
    ("charla", "Correr código", "Lo prueba", "ahí mismo.", [("yo", "Haceme un programa que sortee un nombre de esta lista"), ("timai", "Listo. Tocá «Correr» y mirá quién sale.")],
     "Timai escribe el programa y vos lo corrés sin instalar nada, aislado del resto de tu PC. Si falla, lo arregla.", "#Programacion #JavaScript #IA"),
    ("puntos", "Organizarte", "Arrancar la semana", "en 5 minutos.", ["Anotá todo lo que tenés en la cabeza.", "Elegí tres cosas, no diez.", "Poneles día y hora.", "Lo demás puede esperar."],
     "Y para el tercer punto: «Timai, agendame el martes a las 6 ir al gimnasio».", "#Organizacion #Productividad #Habitos"),
    ("charla", "Ideas", "¿Qué le falta", "a Timai?", [("timai", "Me hacen acá, en Uruguay, y todavía estoy aprendiendo. ¿Qué te gustaría que hiciera?")],
     "Leemos todas las ideas. Dejala en los comentarios o en timaitec.com/ideas", "#HechoEnUruguay #Uruguay #Ideas"),
    ("puntos", "Aprender a programar", "¿Qué es una", "función?", ["Es una receta con nombre.", "Le das los ingredientes.", "Te devuelve el plato hecho.", "La escribís una vez y la usás mil."],
     "Si copiaste el mismo código tres veces, ahí va una función. Una receta, un nombre, y listo.", "#Programacion #AprenderAProgramar #Codigo"),
    ("charla", "Para estudiar", "Que te tome", "la lección.", [("yo", "Haceme cinco preguntas de la Revolución Industrial"), ("timai", "Dale. Primera: ¿en qué país empezó?")],
     "Leer el resumen diez veces engaña: parece que lo sabés. Que te pregunten es otra cosa.\n\nRevisá siempre los datos con tu libro o tu profe.", "#Estudiar #Liceo #Educacion"),
    ("puntos", "Seguridad", "Una contraseña", "que aguante.", ["Larga le gana a rara.", "Cuatro palabras sueltas funcionan bien.", "Una distinta para cada cuenta.", "Activá la verificación en dos pasos."],
     "Y si te cuesta recordarlas, usá un administrador de contraseñas. A Timai no se las cuentes: no las necesita.", "#Ciberseguridad #Consejos #Tecnologia"),
    ("codigo", "Aprender a programar", "Tirar un dado", "con un renglón.", ["let dado = Math.floor(Math.random() * 6) + 1;", "", "console.log(\"Salió el \" + dado);", "", "// Salió el 4"],
     "Math.random() da un número entre 0 y 1. Lo multiplicás por 6, le sacás los decimales y le sumás 1. Dado listo.\n\n¿Cómo harías para tirar dos?", "#JavaScript #AprenderAProgramar #Programacion"),
    ("charla", "Recordatorios", "Cada dos horas,", "levantarte.", [("yo", "Avisame cada dos horas que me levante de la silla"), ("timai", "Listo, te aviso cada dos horas.")],
     "Un estirón cada tanto y la espalda lo agradece. Timai te avisa arriba de lo que estés haciendo, con la PC prendida.", "#Salud #Habitos #Productividad"),
    ("puntos", "Pedir mejor", "Si la respuesta", "no te sirve.", ["Decile qué parte está mal.", "Pedile otra más corta.", "Mostrale un ejemplo tuyo.", "Empezá una charla nueva."],
     "La primera respuesta casi nunca es la mejor. Corregila como corregirías a una persona: concreto y sin vueltas.", "#InteligenciaArtificial #Tips #IA"),
    ("puntos", "Diseño", "Elegir colores", "sin sufrir.", ["Uno para el fondo.", "Uno para el texto, bien distinto.", "Uno solo para llamar la atención.", "Si dudás, sacá uno."],
     "Tres colores alcanzan para casi todo. El tercero usalo poco: por eso llama la atención.", "#DisenoGrafico #Diseno #Emprendedores"),
    ("charla", "Código", "Pedilo como", "te salga.", [("yo", "El botón ese quedó horrible, hacelo más grande y redondo"), ("timai", "Lo agrando y le redondeo las puntas. Mirá cómo queda.")],
     "No hace falta saber los nombres técnicos. Señalás qué no te gusta y ves el cambio al lado de la charla.", "#DesarrolloWeb #Programacion #IA"),
    ("puntos", "Aprender a programar", "Front y back,", "en criollo.", ["Front: lo que ves y tocás.", "Back: la cocina, lo que no se ve.", "Base de datos: la heladera.", "Los tres se hablan todo el tiempo."],
     "La próxima vez que abras una app, pensá en un restaurante: el salón, la cocina y la heladera.", "#DesarrolloWeb #Programacion #AprenderAProgramar"),
    ("charla", "Emprender", "¿Qué le contesto", "a este cliente?", [("yo", "Me piden rebaja y no puedo. ¿Cómo se lo digo bien?"), ("timai", "«Gracias por escribir. El precio ya es el más bajo que puedo, pero te lo tengo listo para el viernes.»")],
     "Pegás el mensaje, contás la situación y te ayuda a escribir la respuesta. Vos la revisás y la mandás.", "#Emprendedores #AtencionAlCliente #Uruguay"),
    ("codigo", "Aprender a programar", "Una lista", "de compras.", ["let lista = [\"yerba\", \"pan\"];", "", "lista.push(\"queso\");", "", "console.log(lista.length);", "", "// 3"],
     "Una lista guarda muchas cosas en una sola variable. Con push agregás y con length sabés cuántas hay.", "#JavaScript #Programacion #AprenderAProgramar"),
    ("puntos", "Inteligencia artificial", "Palabras de IA,", "traducidas.", ["Modelo: el que piensa la respuesta.", "Prompt: lo que vos le pedís.", "Agente: además de contestar, hace.", "Alucinar: inventar con cara de seguro."],
     "Cuatro palabras que vas a escuchar todo el tiempo. ¿Cuál otra te gustaría que explicáramos?", "#InteligenciaArtificial #IA #Tecnologia"),
    ("charla", "Ordenar ideas", "Tenés la idea.", "Falta el plan.", [("yo", "Quiero vender llaveros en 3D y no sé por dónde arrancar"), ("timai", "Empezá con un solo modelo, sacale el costo y mostráselo a diez personas.")],
     "Contale la idea como te salga y te la devuelve en pasos. El primero, siempre uno que puedas hacer hoy.", "#Emprendedores #Ideas #Impresion3D"),
    ("puntos", "Seguridad", "¿Es una", "estafa?", ["Te apuran: «solo por hoy».", "Te piden un código o una clave.", "El enlace se parece, pero no es.", "Ante la duda, cortá y llamá vos."],
     "Guardala y mandásela a alguien de tu familia. Ningún banco te pide la clave por mensaje.", "#Ciberseguridad #Estafas #Uruguay"),
    ("charla", "Conversar", "También se", "puede hablar.", [("yo", "¿Podemos charlar en vez de escribir?"), ("timai", "Claro. Hablame y te contesto en voz alta.")],
     "Tocás el micrófono y charlás. Sirve para repasar, para pensar en voz alta o para cuando tenés las manos ocupadas.", "#AsistenteVirtual #Voz #IA"),
    ("puntos", "Impresión 3D", "La primera capa", "manda.", ["Limpiá la cama con alcohol.", "Esperá a que llegue a temperatura.", "Mirá el primer minuto completo.", "Si se despega, pará y empezá de nuevo."],
     "La mayoría de las impresiones que salen mal ya venían mal desde el principio. Un minuto mirando ahorra horas.", "#Impresion3D #Maker #BambuLab"),
    ("codigo", "Aprender a programar", "Tu primera", "función.", ["function saludar(nombre) {", "  return \"Buenas, \" + nombre;", "}", "", "console.log(saludar(\"Ana\"));", "", "// Buenas, Ana"],
     "Le pasás un nombre y te devuelve el saludo. Copiala, cambiá «Buenas» por lo que quieras y mostrásela a alguien.", "#JavaScript #Programacion #AprenderAProgramar"),
    ("charla", "Textos", "Más corto", "y más claro.", [("yo", "Acortame este mail, que parece un testamento"), ("timai", "Quedó en cuatro renglones. Lo importante va primero.")],
     "Si el mail es largo, no lo leen. Pegalo, pedile que lo acorte y fijate que siga diciendo lo que querías decir.", "#Productividad #Trabajo #Tips"),
    ("puntos", "Empezar", "Tres cosas para", "probar hoy.", ["Agendá algo hablando.", "Pedile una página sencilla.", "Hacé un afiche para algo tuyo.", "Contanos cómo te fue."],
     "Si recién bajaste Timai Desktop, arrancá por acá. Son cinco minutos.", "#Windows #IA #HechoEnUruguay"),
    ("charla", "Gracias", "Esto recién", "empieza.", [("timai", "Gracias por acompañarme. Estoy en beta: si algo falla, contame y lo arreglamos.")],
     "Cada error que nos cuentan mejora la versión que viene. Podés escribirnos acá o en timaitec.com/ideas", "#HechoEnUruguay #Uruguay #Emprendedores"),
    ("puntos", "Ya disponible", "Timai está en", "Microsoft Store.", ["Buscá «Timai Desktop» en la Store.", "Se instala con un toque.", "Es gratis durante la beta.", "Para Windows 10 y 11."],
     "Llegamos: Timai Desktop ya se puede instalar desde Microsoft Store.\n\nBuscalo en la tienda de tu PC, entrá con tu cuenta y pedile lo primero que se te ocurra. ¿Qué le vas a pedir?", "#MicrosoftStore #HechoEnUruguay #InteligenciaArtificial"),
]


def _titulo(t):
    f = ImageFont.truetype(F + "bahnschrift.ttf", t)
    f.set_variation_by_name("Bold")
    return f


def _texto(t, negrita=False):
    return ImageFont.truetype(F + ("segoeuib.ttf" if negrita else "segoeui.ttf"), t)


def _lineas(txt, f, ancho):
    salida, actual = [], ""
    for p in txt.split():
        prueba = f"{actual} {p}".strip()
        if f.getlength(prueba) <= ancho or not actual:
            actual = prueba
        else:
            salida.append(actual)
            actual = p
    return salida + [actual]


def _redonda(im, w, h, radio):
    r = max(w / im.width, h / im.height)
    im = im.convert("RGB").resize((round(im.width * r), round(im.height * r)), Image.LANCZOS)
    x, y = (im.width - w) // 2, (im.height - h) // 2
    mascara = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mascara).rounded_rectangle((0, 0, w - 1, h - 1), radio, fill=255)
    return im.crop((x, y, x + w, y + h)), mascara


def dibujar(tipo, etiqueta, a, b, contenido):
    im = Image.new("RGB", (W, H), FONDO)
    d = ImageDraw.Draw(im)
    logo = Image.open(LOGO).convert("RGBA").resize((60, 60), Image.LANCZOS)
    im.paste(logo, (M, 64), logo)
    d.text((M + 78, 94), "timai", font=_titulo(40), fill=CREMA, anchor="lm")
    f = _texto(25, True)
    w = f.getlength(etiqueta.upper())
    d.rounded_rectangle((M, 178, M + w + 44, 228), 25, fill=(18, 60, 55))
    d.text((M + 22, 203), etiqueta.upper(), font=f, fill=ACENTO, anchor="lm")
    tam = 98
    while max(_titulo(tam).getlength(x) for x in (a, b)) > W - 2 * M:
        tam -= 2
    d.text((M, 262), a, font=_titulo(tam), fill=CREMA)
    d.text((M, 262 + tam * 1.06), b, font=_titulo(tam), fill=ACENTO)
    y0, y1 = int(262 + tam * 2.12 + 60), H - 130
    if tipo == "foto":
        archivo, epigrafe = contenido
        foto = Image.open(IMG / archivo)
        ancho = W - 2 * M
        alto = min(y1 - y0 - 60, int(ancho * foto.height / foto.width)) if archivo.startswith("app-") else y1 - y0 - 60
        y0 += max(0, (y1 - y0 - 60 - alto) // 2)
        recorte, mascara = _redonda(foto, ancho, alto, 28)
        im.paste(recorte, (M, y0), mascara)
        d.rounded_rectangle((M, y0, M + ancho, y0 + alto), 28, outline=BORDE, width=2)
        d.text((M, y0 + alto + 22), epigrafe, font=_texto(28), fill=TENUE)
    elif tipo == "charla":
        f, alto_l = _texto(42), 56
        globos = [(q, _lineas(t, f, 660)) for q, t in contenido]
        total = sum(len(ls) * alto_l + 60 for _, ls in globos) + 40 * (len(globos) - 1)
        y = y0 + max(0, (y1 - y0 - total) // 2)
        for q, ls in globos:
            w, h = max(f.getlength(x) for x in ls) + 72, len(ls) * alto_l + 60
            x = W - M - w if q == "yo" else M + 92
            d.rounded_rectangle((x, y, x + w, y + h), 34, fill=ACENTO if q == "yo" else SUPERFICIE)
            if q != "yo":
                chico = Image.open(LOGO).convert("RGBA").resize((68, 68), Image.LANCZOS)
                im.paste(chico, (M, int(y + h - 68)), chico)
            for i, linea in enumerate(ls):
                d.text((x + 36, y + 28 + i * alto_l), linea, font=f, fill=CARBON if q == "yo" else CREMA)
            y += h + 40
    elif tipo == "puntos":
        f, alto_l = _texto(42), 56
        filas = [_lineas(t, f, W - 2 * M - 92) for t in contenido]
        total = sum(len(ls) * alto_l for ls in filas)
        aire = min(52, (y1 - y0 - total) // max(1, len(filas) - 1))
        y = y0 + max(0, (y1 - y0 - total - aire * (len(filas) - 1)) // 2)
        for n, ls in enumerate(filas, 1):
            d.ellipse((M, y + 2, M + 56, y + 58), fill=(18, 60, 55))
            d.text((M + 28, y + 30), str(n), font=_titulo(32), fill=ACENTO, anchor="mm")
            for linea in ls:
                d.text((M + 92, y), linea, font=f, fill=CREMA)
                y += alto_l
            y += aire
    else:
        tam = 42
        while max(ImageFont.truetype(F + "consola.ttf", tam).getlength(x) for x in contenido) > W - 2 * M - 88:
            tam -= 1
        f, alto_l = ImageFont.truetype(F + "consola.ttf", tam), int(tam * 1.5)
        h = len(contenido) * alto_l + 96
        y = y0 + max(0, (y1 - y0 - h) // 2)
        d.rounded_rectangle((M, y, W - M, y + h), 30, fill=SUPERFICIE, outline=BORDE, width=2)
        for i, linea in enumerate(contenido):
            d.text((M + 44, y + 46 + i * alto_l), linea, font=f, fill=TENUE if linea.startswith("//") else CREMA)
    d.text((M, H - 84), "timaitec.com", font=_texto(30, True), fill=CREMA)
    d.text((W - M, H - 84), "Hecho en Uruguay", font=_texto(30), fill=TENUE, anchor="ra")
    return im


def main():
    SALIDA.mkdir(exist_ok=True)
    lista = []
    for n, (tipo, etiqueta, a, b, contenido, texto, marcas) in enumerate(POSTS, 1):
        dibujar(tipo, etiqueta, a, b, contenido).save(SALIDA / f"{n:02d}.jpg", quality=88, optimize=True)
        dice = " ".join(x[1] for x in contenido) if tipo == "charla" else contenido[1] if tipo == "foto" else " ".join(x for x in contenido if x)
        lista.append({"id": n, "imagen": f"/redes/{n:02d}.jpg", "titulo": f"{a} {b}", "texto": f"{texto}{FIN}\n\n#Timai {marcas}", "alt": f"{a} {b} {dice}"[:900]})
    (RAIZ / "relay" / "app" / "redes.json").write_text(json.dumps(lista, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(len(lista), "publicaciones,", sum(x.stat().st_size for x in SALIDA.glob("*.jpg")) // 1024, "KB")


if __name__ == "__main__":
    sys.exit(main())
