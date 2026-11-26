"""Base de datos del relay (SQLAlchemy Core).

- En Render: variable DATABASE_URL con un Postgres (Neon o Supabase gratis, que no se borran).
- En tu PC: si no hay DATABASE_URL usa SQLite (relay.db).
"""

import os
import time

from sqlalchemy import (Boolean, Column, Float, Integer, MetaData, String, Table, Text, create_engine,
                        delete, insert, select, update)

URL = os.environ.get("DATABASE_URL", "sqlite:///relay.db")
if URL.startswith("postgres://"):  # formato viejo de algunos proveedores
    URL = "postgresql://" + URL[len("postgres://"):]
if URL.startswith("postgresql://"):
    URL = "postgresql+psycopg://" + URL[len("postgresql://"):]

motor = create_engine(URL, pool_pre_ping=True, future=True,
                      connect_args={"check_same_thread": False} if URL.startswith("sqlite") else {})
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

ajustes = Table(
    "ajustes", meta,
    Column("clave", String(100), primary_key=True),
    Column("valor", Text),
)

AJUSTES_POR_DEFECTO = {
    "modo": "beta",               # "beta" (todo gratis) o "pago"
    "precio": "20",
    "moneda": "USD",
    "datos_bancarios": "",
    "whatsapp": "",               # con código de país, solo números (ej. 59899123456)
}


def crear_tablas():
    meta.create_all(motor)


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


__all__ = ["motor", "usuarios", "sesiones", "equipos", "suscripciones", "ajustes", "crear_tablas", "ajuste",
           "todos_los_ajustes", "guardar_ajuste", "ahora", "select", "insert", "update", "delete"]
