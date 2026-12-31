"""«Contame un chiste»: elegidos a mano, porque los de la IA salen sin gracia. Para todas las edades. Lo usan la PC y el celular."""

import re

_LISTA = r"""—¿Qué le dice un semáforo a otro?\n—No me mires, que me estoy cambiando.
—¿Cómo se despiden los químicos?\n—Ácido un placer.
—¿Qué hace una abeja en el gimnasio?\n—Zumba.
—¿Cuál fue el último animal que subió al arca?\n—El del fin.
—¿Qué le dice un pez a otro?\n—Nada.
—Mozo, hay una mosca en mi sopa.\n—Tranquilo, la araña del pan ya la va a agarrar.
—¿Qué le dijo el cero al ocho?\n—Lindo cinturón.
—¿Tiene pan de ayer?\n—Sí.\n—Y bueno, eso le pasa por hacer de más.
—¿Qué hace un perro con un taladro?\n—Taladrando.
—Papá, ¿qué se siente tener un hijo tan lindo?\n—No sé, preguntale a tu abuelo.
—Mamá, en la escuela me dicen distraído.\n—Nene, tu casa es la de al lado.
—¿Qué le dice una pared a la otra?\n—Nos vemos en la esquina.
Fui a comprar un libro para vencer la timidez. Me dio vergüenza pedirlo.
Hace dos semanas que empecé la dieta y ya perdí catorce días.
—¿Cuál es el café más peligroso?\n—El ex preso.
—¿Qué le dice el uno al diez?\n—Para ser como yo tenés que ser sincero.
—Profe, ¿usted me retaría por algo que no hice?\n—No, claro que no.\n—Menos mal, porque no hice los deberes.
—¿Por qué los pájaros vuelan al norte en invierno?\n—Porque caminando demoran más.
—¿Cuánto le falta al asado?\n—Diez minutos.\n—Eso dijiste hace dos horas.\n—Sí, pero son minutos de asador.
—¿Cuál es la clave del wifi?\n—Primero se saluda.\n—¿Todo junto y en minúscula?
—¿Cuál es el colmo de un electricista?\n—Que la mujer se llame Luz y los hijos le sigan la corriente.
—¿Cuál es el colmo de un jardinero?\n—Que lo dejen plantado.
—¿Qué tal el restaurante de la Luna?\n—La comida, bien. Pero no tiene atmósfera.
—Doctor, nadie me hace caso.\n—El que sigue.
—¿Qué le dice un jaguar a otro?\n—Jaguar you.
—¿Cómo se dice pañuelo en japonés?\n—Saka moko.
—Doctor, veo todo doble.\n—Siéntese.\n—¿En cuál de las dos sillas?
—¿Me presta el mate?\n—Sí, pero no lo laves.\n—¿Y al termo le hablo o también se ofende?
—¿Nivel de inglés?\n—Alto.\n—Traduzca «mirar».\n—Look.\n—Haga una frase.\n—Look, soy tu padre.
—Hola, ¿es el número de los indecisos?\n—Sí. Bueno, no. Depende."""
CHISTES = [c.replace("\\n", "\n") for c in _LISTA.split("\n")]
_PIDE = re.compile(r"(?:(?:che|timai|dale|por favor|hola)[, ]+)*(?:(?:me )?(?:contame|conta|decime|deci|tirame|tira|sabes|contas|haceme reir con|quiero|mandame)(?: me)? )?(?:un|algun|otro|algun otro) chistes?(?: (?:corto|bueno|malo|gracioso|para reirme|mas|nuevo))*(?:,? por favor)?")
_OTRO = re.compile(r"(?:(?:jaja\w*|ja|dale|bueno|muy bueno|que malo|malisimo|y)[,. ]+)*(?:(?:contame|decime|tirame|a ver|quiero) )?(?:otro|otro mas|uno mas|mas|otro (?:chiste|mejor)|uno mejor)(?:,? por favor)?")


def contestar(p, azar, dichos=()):
    """`p` en minúsculas y sin tildes; `dichos`: lo que Timai ya contestó en esta charla, del más viejo al más nuevo. None si no pide un chiste."""
    p = re.sub(r"[¿?¡!.]+", "", p).strip()
    ya = [d.strip() for d in dichos if d and d.strip() in CHISTES]
    if not _PIDE.fullmatch(p) and not (_OTRO.fullmatch(p) and dichos and (dichos[-1] or "").strip() in CHISTES):
        return None
    return azar.choice([c for c in CHISTES if c not in ya] or [c for c in CHISTES if c != ya[-1]])
