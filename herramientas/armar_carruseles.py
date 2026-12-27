"""Dibuja los carruseles de Instagram de Timai: web/redes/carrusel-N/1.jpg…, y sus textos en web/redes/carruseles.json.

    ..\\escritorio\\.venv\\Scripts\\python.exe armar_carruseles.py

Cada uno: tapa, una idea por imagen y un cierre. Mismas letras y colores que armar_redes.py. No usa IA ni servicios.
"""

import json

from PIL import Image, ImageDraw, ImageFont

from armar_redes import ACENTO, BORDE, CARBON, CREMA, F, FONDO, H, LOGO, M, SALIDA, SUPERFICIE, TENUE, W, _lineas, _texto, _titulo
from textos_redes import armar

VERDE = (15, 118, 110)
# etiqueta, tapa, bajada, [(título, texto o [líneas de código])], cierre, texto de la publicación, hashtags
CARRUSELES = [
    ("Probalo hoy", "5 pedidos para hacerle a una IA", "Copialos tal cual y cambiá lo tuyo.",
     [("Que te ordene el día", "«Tengo que hacer esto hoy: … Ordenamelo por importancia y decime por dónde arranco»."),
      ("Que te explique un papel", "«Explicame esto en palabras simples y decime qué tengo que hacer yo»."),
      ("Que te busque los errores", "«Leé este texto y marcame qué no se entiende. No lo escribas de nuevo»."),
      ("Que te tome la lección", "«Haceme cinco preguntas de este tema, de a una, y corregime»."),
      ("Que te diga lo malo", "«Esta es mi idea. Decime tres cosas que pueden salir mal».")],
     "¿Cuál vas a probar primero?", "Cinco pedidos que sirven con cualquier IA. Guardalo para cuando no sepas qué escribir.\n\n¿Cuál usás vos? Contanos en los comentarios.", "#InteligenciaArtificial #Tips #Productividad"),
    ("Jugá con nosotros", "¿Qué muestra este código?", "Pensalo antes de pasar de imagen.",
     [("Primero, fácil", ["let a = 5;", "let b = 2;", "", "console.log(a + b);"]),
      ("Muestra 7", "Suma dos números. Hasta acá, tranquilo."),
      ("Ahora con trampa", ["let a = \"5\";", "let b = 2;", "", "console.log(a + b);"]),
      ("Muestra 52", "El 5 está entre comillas: es un texto. En JavaScript, texto más número se pega, no se suma."),
      ("¿Cómo se arregla?", ["let a = Number(\"5\");", "let b = 2;", "", "console.log(a + b);", "// 7"])],
     "¿Cuántas acertaste?", "La segunda agarra a casi todo el mundo la primera vez. ¿Vos qué dijiste?\n\nMandásela a alguien que esté aprendiendo a programar.", "#JavaScript #Programacion #AprenderAProgramar"),
    ("Hecho en Uruguay", "Diccionario uruguayo para robots", "Por si una IA te mira raro.",
     [("Ta", "Significa sí, listo, entendí, basta y también «¿ta?». Todo según el tono."),
      ("Championes", "Los que usás para correr. No, no son los campeones."),
      ("Al toque", "Ya mismo. O en un rato. Depende de quién lo diga."),
      ("Bo", "Sirve para llamar a alguien, para enojarse y para empezar cualquier frase."),
      ("De más", "Que está buenísimo. «Quedó de más» es un elogio.")],
     "¿Qué palabra falta?", "Timai se hizo acá, así que no hace falta hablarle en neutro.\n\n¿Qué palabra bien uruguaya agregarías? La mejor va para la segunda parte.", "#Uruguay #HechoEnUruguay #Rioplatense"),
    ("Inteligencia artificial", "¿Cómo hace una IA para contestar?", "Sin matemática, en cinco pasos.",
     [("Leyó muchísimo", "Antes de hablar con vos, se entrenó con una cantidad enorme de textos."),
      ("Corta tu mensaje", "Lo divide en pedacitos: palabras o partes de palabras."),
      ("Calcula qué sigue", "Con todo lo que escribiste, calcula qué pedacito es el más probable después."),
      ("Repite", "Agrega ese pedacito y vuelve a empezar, hasta terminar la respuesta."),
      ("Por eso se equivoca", "Busca lo que suena bien, y no siempre es lo cierto. Lo importante, revisalo.")],
     "¿Te lo imaginabas así?", "Así funcionan los chats de IA, contado simple. Guardalo para la próxima vez que alguien pregunte.", "#InteligenciaArtificial #IA #Educacion"),
    ("Para estudiar", "Un escrito en 5 días, sin locura", "Un ratito por día le gana a una noche entera.",
     [("Día 1: juntá todo", "Apuntes, libro y qué temas entran. Marcá los que menos sabés."),
      ("Día 2: lo difícil", "Empezá por lo que más te cuesta, con la cabeza fresca."),
      ("Día 3: explicalo", "Contáselo a alguien en voz alta. Donde te trabás, ahí hay que volver."),
      ("Día 4: preguntas", "Que te tomen la lección, sin mirar los apuntes."),
      ("Día 5: repaso corto", "Un resumen de una hoja y a dormir. Dormir también ayuda a recordar.")],
     "Guardalo para el próximo", "Mandáselo a alguien que deja todo para la noche anterior.\n\nTimai te puede tomar la lección. Los datos, revisalos siempre con tu libro o tu profe.", "#Estudiar #Liceo #Educacion"),
    ("Internet", "¿Esta foto es de verdad o de IA?", "Cinco cosas para mirar con lupa.",
     [("Los textos", "Carteles y etiquetas con letras inventadas o torcidas."),
      ("Las manos y los objetos", "Dedos de más, anteojos raros, cosas que se funden entre sí."),
      ("La luz", "Sombras que apuntan para lados distintos."),
      ("El fondo", "Caras borrosas, ventanas que no coinciden, patrones que se rompen."),
      ("De dónde salió", "La más importante. Buscá quién la publicó primero y si otros la confirman.")],
     "Ante la duda, no la compartas", "Ojo: las imágenes de IA mejoran todo el tiempo y ninguna señal es segura. Por eso, lo que más sirve es buscar de dónde salió.", "#InteligenciaArtificial #PensamientoCritico #Internet"),
    ("Aprender a programar", "Tu primera página web, paso a paso", "Con el Bloc de notas alcanza.",
     [("Abrí el Bloc de notas", "Un archivo nuevo, vacío. No hay que instalar nada."),
      ("Escribí esto", ["<h1>Hola, soy yo</h1>", "", "<p>Esta es mi", "primera página.</p>"]),
      ("Guardala bien", "Con el nombre pagina.html. En «Tipo», elegí «Todos los archivos»."),
      ("Abrila", "Doble clic y se abre en tu navegador. Ya hiciste una página."),
      ("Cambiá algo", "Poné tu nombre, guardá y actualizá con F5. Así se aprende: probando.")],
     "Mostrá cómo te quedó", "Cinco minutos y tenés tu primera página en tu compu. Si te trabás en un paso, preguntá en los comentarios.", "#HTML #DesarrolloWeb #AprenderAProgramar"),
    ("Emprender", "Antes de publicar, mirá esto", "Una lista corta para tu negocio.",
     [("¿Se entiende en 3 segundos?", "Mostráselo a alguien y sacáselo. ¿Qué se acuerda?"),
      ("¿Dice cuánto sale?", "O por lo menos cómo averiguarlo. Que no haya que adivinar."),
      ("¿Dice qué hacer?", "«Escribinos», «Pasá por el local». Una sola cosa."),
      ("¿Se lee en el celular?", "Achicá la imagen en la pantalla. Si no se lee, agrandá la letra."),
      ("¿Está bien escrito?", "Leelo en voz alta. Los errores aparecen solos.")],
     "Guardala para tu próximo posteo", "Cinco preguntas antes de tocar «Compartir». ¿Cuál se te pasa siempre?", "#Emprendedores #Marketing #Uruguay"),
]


def _base(claro=False):
    im = Image.new("RGB", (W, H), CREMA if claro else FONDO)
    d = ImageDraw.Draw(im)
    logo = Image.open(LOGO).convert("RGBA").resize((60, 60), Image.LANCZOS)
    im.paste(logo, (M, 64), logo)
    d.text((M + 78, 94), "timai", font=_titulo(40), fill=CARBON if claro else CREMA, anchor="lm")
    return im, d


def _entra(txt, tam, ancho, alto, paso=4):
    while True:
        ls = _lineas(txt, _titulo(tam), ancho)
        if max(_titulo(tam).getlength(x) for x in ls) <= ancho and len(ls) * tam * 1.08 <= alto:
            return ls, tam
        tam -= paso


def tapa(etiqueta, titulo, bajada, total):
    im, d = _base(True)
    f = _texto(27, True)
    d.rounded_rectangle((M, 200, M + f.getlength(etiqueta.upper()) + 48, 254), 27, fill=VERDE)
    d.text((M + 24, 227), etiqueta.upper(), font=f, fill=CREMA, anchor="lm")
    ls, tam = _entra(titulo, 132, W - 2 * M, 580)
    y = 296
    for x in ls:
        d.text((M, y), x, font=_titulo(tam), fill=CARBON)
        y += tam * 1.08
    y += 30
    for x in _lineas(bajada, _texto(44), W - 2 * M):
        d.text((M, y), x, font=_texto(44), fill=(84, 90, 95))
        y += 58
    cara = Image.open(LOGO).convert("RGBA").resize((260, 260), Image.LANCZOS)
    im.paste(cara, (M, H - 72 - 260), cara)
    d.text((W - M, H - 108), "Deslizá", font=_titulo(52), fill=VERDE, anchor="rm") if total else None
    x, y = W - M, H - 200
    d.line((x - 150, y, x - 8, y), fill=VERDE, width=12)
    d.line((x - 48, y - 40, x - 6, y, x - 48, y + 40), fill=VERDE, width=12, joint="curve")
    return im


def hoja(n, total, titulo, cuerpo):
    im, d = _base()
    d.text((W - M, 94), f"{n} de {total}", font=_texto(32), fill=TENUE, anchor="rm")
    ls, tam = _entra(titulo, 104, W - 2 * M, 340)
    if isinstance(cuerpo, str):
        f, alto = _texto(58), 80
        filas = _lineas(cuerpo, f, W - 2 * M)
        y = (H - (len(ls) * tam * 1.08 + 50 + len(filas) * alto)) // 2
    else:
        ct = 54
        while max(ImageFont.truetype(F + "consola.ttf", ct).getlength(x) for x in cuerpo) > W - 2 * M - 96:
            ct -= 1
        f, alto = ImageFont.truetype(F + "consola.ttf", ct), int(ct * 1.5)
        y = (H - (len(ls) * tam * 1.08 + 60 + len(cuerpo) * alto + 104)) // 2
    for x in ls:
        d.text((M, y), x, font=_titulo(tam), fill=ACENTO)
        y += tam * 1.08
    if isinstance(cuerpo, str):
        y += 50
        for x in filas:
            d.text((M, y), x, font=f, fill=CREMA)
            y += alto
    else:
        y += 60
        d.rounded_rectangle((M, y, W - M, y + len(cuerpo) * alto + 104), 30, fill=SUPERFICIE, outline=BORDE, width=2)
        for i, x in enumerate(cuerpo):
            d.text((M + 48, y + 52 + i * alto), x, font=f, fill=TENUE if x.startswith("//") else CREMA)
    ancho = (W - 2 * M - 14 * (total - 1)) / total
    for i in range(total):   # por dónde vas
        x = M + i * (ancho + 14)
        d.rounded_rectangle((x, H - 92, x + ancho, H - 82), 5, fill=ACENTO if i < n else BORDE)
    return im


def cierre(frase):
    im = Image.new("RGB", (W, H), VERDE)
    d = ImageDraw.Draw(im)
    cara = Image.open(LOGO).convert("RGBA").resize((300, 300), Image.LANCZOS)
    im.paste(cara, (M, 190), cara)
    ls, tam = _entra(frase, 116, W - 2 * M, 400)
    y = 570
    for x in ls:
        d.text((M, y), x, font=_titulo(tam), fill=CREMA)
        y += tam * 1.08
    d.text((M, H - 170), "timaitec.com", font=_titulo(56), fill=CREMA)
    d.text((M, H - 100), "Un agente de IA hecho en Uruguay", font=_texto(36), fill=(214, 238, 234))
    return im


def main():
    lista = []
    for n, (etiqueta, titulo, bajada, hojas, fin, texto, marcas) in enumerate(CARRUSELES, 1):
        dir_ = SALIDA / f"carrusel-{n}"
        dir_.mkdir(parents=True, exist_ok=True)
        ims = [tapa(etiqueta, titulo, bajada, len(hojas)), *(hoja(i, len(hojas), *h) for i, h in enumerate(hojas, 1)), cierre(fin)]
        for i, im in enumerate(ims, 1):
            im.save(dir_ / f"{i}.jpg", quality=88, optimize=True)
        lista.append({"id": n, "imagenes": [f"/redes/carrusel-{n}/{i}.jpg" for i in range(1, len(ims) + 1)], "titulo": titulo, "texto": armar(texto, marcas)})
    (SALIDA / "carruseles.json").write_text(json.dumps(lista, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(len(lista), "carruseles")


if __name__ == "__main__":
    main()
