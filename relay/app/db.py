"""Base de datos del relay (SQLAlchemy Core).

- En Render: variable DATABASE_URL con un Postgres (Neon o Supabase gratis, que no se borran).
- En tu PC: si no hay DATABASE_URL usa SQLite (relay.db).
"""

import os
import time

from sqlalchemy import (Boolean, Column, Float, Integer, MetaData, String, Table, Text, create_engine,
                        delete, func, insert, select, update)

def _cargar_env_local():
    """En la PC, `neon deploy` deja DATABASE_URL en .env.local: lo leemos si no vino por el entorno."""
    from pathlib import Path
    raiz = Path(__file__).resolve().parent.parent
    for nombre in (".env.local", ".env"):
        archivo = raiz / nombre
        if archivo.exists():
            for linea in archivo.read_text(encoding="utf-8").splitlines():
                if "=" in linea and not linea.lstrip().startswith("#"):
                    clave, valor = linea.split("=", 1)
                    os.environ.setdefault(clave.strip(), valor.strip().strip('"').strip("'"))


if "DATABASE_URL" not in os.environ:
    _cargar_env_local()

URL = os.environ.get("DATABASE_URL", "sqlite:///relay.db")

def _normalizar(url):
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


def _motor(url):
    if url.startswith("sqlite"):
        return create_engine(url, future=True, connect_args={"check_same_thread": False})
    # Neon apaga la base cuando no se usa (scale to zero): pool_pre_ping revive conexiones muertas y
    # pool_recycle evita usar conexiones viejas. La URL "pooled" (-pooler) pasa por PgBouncer en modo
    # transacción: desactivamos las sentencias preparadas automáticas de psycopg (prepare_threshold=None).
    return create_engine(url, pool_pre_ping=True, pool_recycle=300, pool_size=5, max_overflow=5, future=True,
                         connect_args={"prepare_threshold": None})


# App: conexión pooled (DATABASE_URL). Crear tablas (DDL): conexión directa (DATABASE_URL_UNPOOLED) si existe.
URL = _normalizar(URL)
URL_DIRECTA = _normalizar(os.environ.get("DATABASE_URL_UNPOOLED") or URL)
motor = _motor(URL)
meta = MetaData()

usuarios = Table(
    "usuarios", meta,
    Column("id", Integer, primary_key=True),
    Column("email", String(200), unique=True, nullable=False),
    Column("clave_hash", String(300), nullable=False),
    Column("creado_en", Float, nullable=False),
    Column("pagado_hasta", String(10)),          # AAAA-MM-DD
    Column("es_admin", Boolean, default=False, nullable=False),
    Column("aviso_enviado_para", String(10)),    # vencimiento por el que ya se avisó
    Column("ultimo_acceso", Float),
)

sesiones = Table(
    "sesiones", meta,
    Column("token_hash", String(64), primary_key=True),
    Column("usuario_id", Integer, nullable=False, index=True),
    Column("creado_en", Float, nullable=False),
)

equipos = Table(
    "equipos", meta,
    Column("id", Integer, primary_key=True),
    Column("usuario_id", Integer, nullable=False, index=True),
    Column("nombre", String(100), nullable=False),
    Column("token_hash", String(64), unique=True, nullable=False),
    Column("creado_en", Float, nullable=False),
    Column("ultimo_contacto", Float),
)

suscripciones = Table(
    "suscripciones_push", meta,
    Column("id", Integer, primary_key=True),
    Column("usuario_id", Integer, nullable=False, index=True),
    Column("endpoint", Text, nullable=False),
    Column("datos", Text, nullable=False),
    Column("creado_en", Float, nullable=False),
)

visitas = Table(
    "visitas", meta,                             # analítica de timaitec.com (solo con cookies aceptadas)
    Column("id", Integer, primary_key=True),
    Column("creado_en", Float, nullable=False, index=True),
    Column("visitante", String(40), index=True),  # id al azar de la cookie timai_vid
    Column("pagina", String(200)),
    Column("referencia", String(300)),
    Column("zona", String(60)),                  # zona horaria del navegador, ej. America/Montevideo
    Column("idioma", String(20)),
    Column("dispositivo", String(20)),           # celular / tablet / compu
    Column("navegador", String(40)),
    Column("pantalla", String(20)),
    Column("campania", String(120)),             # utm_source/utm_campaign
)

ideas = Table(
    "ideas", meta,                               # buzón de ideas de timaitec.com
    Column("id", Integer, primary_key=True),
    Column("creado_en", Float, nullable=False, index=True),
    Column("tema", String(80)),
    Column("idea", Text, nullable=False),
    Column("nombre", String(80)),
    Column("email", String(120)),
    Column("pagina", String(200)),
    Column("leida", Integer, nullable=False, default=0),
)

avisos = Table(
    "avisos", meta,                              # «avisame cuando salga»: qué productos le interesan a cada cuenta
    Column("id", Integer, primary_key=True),
    Column("usuario_id", Integer, nullable=False, index=True),
    Column("producto", String(30), nullable=False),
    Column("creado_en", Float, nullable=False),
)

tareas = Table(
    "tareas", meta,                              # tareas programadas de Timai Desktop (ver tareas.py)
    Column("id", Integer, primary_key=True),
    Column("usuario_id", Integer, nullable=False, index=True),
    Column("nombre", String(80), nullable=False),
    Column("tipo", String(20), nullable=False),
    Column("datos", Text, nullable=False),
    Column("cuando", Text, nullable=False),
    Column("zona", String(60)),
    Column("activa", Boolean, nullable=False, default=True),
    Column("proxima", Float, index=True),
    Column("ultima", Float),
    Column("memoria", Text),                     # lo que recuerda entre una vez y otra (ej. si la web estaba caída)
    Column("creado_en", Float, nullable=False),
)

resultados = Table(
    "tareas_resultados", meta,
    Column("id", Integer, primary_key=True),
    Column("tarea_id", Integer, nullable=False, index=True),
    Column("usuario_id", Integer, nullable=False, index=True),
    Column("nombre", String(80)),
    Column("ok", Boolean, nullable=False, default=True),
    Column("texto", Text),
    Column("leido", Boolean, nullable=False, default=False),
    Column("pendiente", Boolean, nullable=False, default=False),   # espera a que se prenda la PC del usuario
    Column("creado_en", Float, nullable=False),
)

respaldos = Table(
    "recordatorios_respaldo", meta,              # recordatorios de una PC, para avisar al celular si está apagada (ver respaldo.py)
    Column("id", Integer, primary_key=True),
    Column("usuario_id", Integer, nullable=False, index=True),
    Column("equipo_id", Integer, nullable=False, index=True),
    Column("cuando", Float, nullable=False, index=True),
    Column("texto", String(200), nullable=False, default=""),
    Column("alarma", Boolean, nullable=False, default=False),
)

ia_uso = Table(
    "ia_uso", meta,                              # cuánto usa cada cuenta la IA de Timai, por día (ver ia.py)
    Column("dia", String(10), primary_key=True),
    Column("usuario_id", Integer, primary_key=True),
    Column("pedidos", Integer, nullable=False, default=0),
    Column("tokens", Integer, nullable=False, default=0),
)

ajustes = Table(
    "ajustes", meta,
    Column("clave", String(100), primary_key=True),
    Column("valor", Text),
)

# Pagos confirmados por Mercado Pago (ver cobros.py). La clave es el número del pago: así ninguno cuenta dos veces.
pagos = Table(
    "pagos", meta,
    Column("id", String(40), primary_key=True),
    Column("usuario_id", Integer, index=True),
    Column("monto", String(20)),
    Column("moneda", String(5)),
    Column("creado_en", Float),
)

AJUSTES_POR_DEFECTO = {
    "modo": "beta",               # "beta" (todo gratis) o "pago"
    "precio": "20",
    "moneda": "USD",
    "datos_bancarios": "",
    "whatsapp": "",               # con código de país, solo números (ej. 59899123456)
}


def crear_tablas():
    directo = _motor(URL_DIRECTA) if URL_DIRECTA != URL else motor
    meta.create_all(directo)
    if directo is not motor:
        directo.dispose()


def ajuste(clave):
    with motor.connect() as c:
        v = c.execute(select(ajustes.c.valor).where(ajustes.c.clave == clave)).scalar()
    return AJUSTES_POR_DEFECTO.get(clave) if v is None else v


def todos_los_ajustes():
    with motor.connect() as c:
        filas = dict(c.execute(select(ajustes.c.clave, ajustes.c.valor)).all())
    return {**AJUSTES_POR_DEFECTO, **{k: v for k, v in filas.items() if k in AJUSTES_POR_DEFECTO or k.startswith("_")}}


def guardar_ajuste(clave, valor):
    with motor.begin() as c:
        if c.execute(select(ajustes.c.clave).where(ajustes.c.clave == clave)).first():
            c.execute(update(ajustes).where(ajustes.c.clave == clave).values(valor=valor))
        else:
            c.execute(insert(ajustes).values(clave=clave, valor=valor))


def ahora():
    return time.time()


__all__ = ["motor", "usuarios", "sesiones", "equipos", "suscripciones", "visitas", "ideas", "avisos", "ajustes", "tareas", "resultados", "respaldos", "ia_uso", "pagos", "func", "crear_tablas", "ajuste",
           "todos_los_ajustes", "guardar_ajuste", "ahora", "select", "insert", "update", "delete"]
