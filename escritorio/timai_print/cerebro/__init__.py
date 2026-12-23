"""Cerebros intercambiables. Se elige con config → cerebro.tipo ("comandos", "timai" o "groq")."""

from .base import Cerebro, Respuesta
from .comandos import CerebroComandos
from .timai import CerebroGroq, CerebroIA, CerebroTimai


def crear_cerebro(cfg: dict, cfg_groq: dict | None = None, al_cambiar_modelo=None) -> Cerebro:
    tipo = (cfg or {}).get("tipo", "comandos")
    if tipo == "timai":
        return CerebroTimai(cfg.get("url", "http://127.0.0.1:11435"), cfg.get("modelo", "timai"),
                            int(cfg.get("tiempo_max_seg", 60)))
    if tipo == "groq":
        g = cfg_groq or {}
        return CerebroGroq(g.get("clave", ""), g.get("modelo_chat") or "openai/gpt-oss-120b", al_cambiar_modelo)
    return CerebroComandos()


__all__ = ["Cerebro", "Respuesta", "CerebroComandos", "CerebroTimai", "CerebroGroq", "CerebroIA", "crear_cerebro"]
