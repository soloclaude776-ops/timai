"""Las publicaciones con la app a la vista (web/redes/app-N.jpg) y el armado de todos los textos de Instagram.

El enlace va SIEMPRE en el primer renglón: Instagram corta el texto y lo de abajo queda escondido atrás de «más».
"""
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ENLACE = "Probalo gratis en timaitec.com"
FIN = "\n\nTimai es un agente de IA hecho en Uruguay. Gratis durante la beta."


def armar(texto, marcas):
    return f"{ENLACE}\n\n{texto}{FIN}\n\n#Timai {marcas}"


# (título, texto, etiquetas, qué se ve)
APP = [
    ("¿Quién te debe plata?", "Le preguntás «¿quién me debe?» y te dice quién y cuánto. Nada de buscar en el cuaderno ni en los chats.\n\nLo que anotás queda en tu computadora.",
     "#Emprendedores #Uruguay #Negocios", "La app Timai contesta: te deben 2.990 pesos, Ana 1.780, Carla 890 y Bruno 320."),
    ("Dejá el cuaderno.", "Escribís «le vendí 2 tortas a Ana, fiado» y listo: Timai busca el precio, hace la cuenta y lo anota.\n\n¿Te equivocaste? Tocás Deshacer.",
     "#Emprendedores #Uruguay #Ventas", "La app Timai anota una venta: Ana te debe 1.780 pesos."),
    ("¿La caja no te da?", "Contás la plata, ponés el número y Timai te dice si falta, si sobra y cuánto.\n\nTambién podés contar por billetes.",
     "#Emprendedores #Uruguay #Negocios", "La app Timai cuenta la caja: faltan 150 pesos."),
    ("¿Cuánto te cuesta hacer esa torta?", "Ponés qué lleva, cuánto te lleva hacerla y cuánto vale tu hora. Timai te dice lo que te cuesta y lo que te deja.\n\nCapaz que la estás vendiendo barata.",
     "#Emprendedores #Pasteleria #Uruguay", "La app Timai calcula: la torta cuesta 566 pesos y vendida a 890 deja 324."),
    ("Un sorteo, en un minuto.", "Pegás los nombres, tocás Sortear y ya tenés quién ganó, un suplente y la imagen para publicar.\n\n¿Qué sortearías vos?",
     "#Sorteo #Emprendedores #Uruguay", "La app Timai muestra quién ganó un sorteo: Elena Castro."),
    ("¿No sabés qué publicar?", "Timai te da tres ideas para la semana con lo que vos vendés, y el texto ya empezado.\n\nVos ponés la foto.",
     "#Emprendedores #RedesSociales #Uruguay", "La app Timai propone tres ideas para publicar en la semana."),
    ("Tu imagen para vender, sin diseñar.", "Elegís el producto y sale la imagen con el nombre, el precio y tu marca. ¿No te gusta? Tocás Otra idea.\n\nTe la bajás y la publicás.",
     "#Emprendedores #Diseño #Uruguay", "Tres imágenes de alfajores a 95 pesos hechas con Timai."),
    ("Un cartel y ya te encuentran.", "Un cartel con código QR para el mostrador, la vidriera o el paquete. Lo escanean y te escriben.\n\nProbá con este: te lleva a nuestra página.",
     "#Emprendedores #QR #Uruguay", "Un cartel con código QR que lleva a timaitec.com."),
]
VIDEO = ("¿Vendés algo? Mirá esto.", armar("Anotás las ventas como hablás, sabés quién te debe, te arma la imagen para vender y hasta te hace el sorteo.\n\nTodo lo que ves es la app andando.\n\n¿Qué le agregarías?",
                                          "#Emprendedores #Uruguay #Negocios #InteligenciaArtificial"))

if __name__ == "__main__":
    lista = [{"id": f"app-{n}", "imagen": f"/redes/app-{n}.jpg", "titulo": t, "texto": armar(x, m), "alt": f"{t} {a}"} for n, (t, x, m, a) in enumerate(APP, 1)]
    lista.append({"id": "video-1", "imagen": "", "titulo": VIDEO[0], "texto": VIDEO[1], "alt": ""})
    (RAIZ / "web" / "redes" / "app.json").write_text(json.dumps(lista, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(len(lista), "textos")
