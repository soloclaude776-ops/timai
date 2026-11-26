"""Cliente mínimo de Groq (API compatible con OpenAI): voz a texto (Whisper) y chat.

La clave se crea gratis en https://console.groq.com/keys y se carga en Configuración.
"""

import json
import urllib.error
import urllib.request
import uuid

BASE = "https://api.groq.com/openai/v1"
AGENTE = "TimaiPrint/0.1"


class ErrorGroq(Exception):
    pass


class ModeloNoDisponible(ErrorGroq):
    pass


# Preferencias para charlar, de mejor a peor. Nunca se usa Qwen (pedido del usuario).
PREFERIDOS = ["openai/gpt-oss-120b", "llama-3.3-70b-versatile", "meta-llama/llama-4-maverick-17b-128e-instruct",
              "openai/gpt-oss-20b", "llama-3.1-8b-instant"]
EXCLUIR = ("qwen", "whisper", "guard", "orpheus", "allam", "safeguard", "tts", "playai", "compound")


def _pedir(req, timeout):
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        try:
            detalle = json.loads(e.read()).get("error", {}).get("message", "")
        except Exception:
            detalle = ""
        if e.code == 401:
            raise ErrorGroq("La clave de Groq no es válida.")
        if e.code == 429:
            raise ErrorGroq("Groq dice que llegaste al límite gratis por ahora; probá en un rato.")
        if e.code == 404 or "does not exist" in detalle or "decommissioned" in detalle:
            raise ModeloNoDisponible(detalle or "El modelo ya no existe en Groq.")
        raise ErrorGroq(f"Groq respondió {e.code}: {detalle or e.reason}")
    except urllib.error.URLError as e:
        raise ErrorGroq(f"No pude llegar a Groq ({e.reason}). ¿Hay internet?")


def transcribir(audio: bytes, mime: str, clave: str, modelo="whisper-large-v3-turbo", idioma="es"):
    if not clave:
        raise ErrorGroq("Falta la clave de Groq.")
    ext = {"audio/webm": "webm", "audio/ogg": "ogg", "audio/wav": "wav", "audio/mp4": "m4a"}.get(
        (mime or "").split(";")[0], "webm")
    limite = uuid.uuid4().hex
    partes = []
    for nombre, valor in (("model", modelo), ("language", idioma), ("response_format", "json"),
                          ("prompt", "Órdenes para una impresora 3D Bambu Lab: Timai, pausá, seguí, cancelá, "
                                     "¿cómo va?, buscá en MakerWorld, sí, sacala, en diez minutos.")):
        partes.append(f'--{limite}\r\nContent-Disposition: form-data; name="{nombre}"\r\n\r\n{valor}\r\n'.encode())
    partes.append(f'--{limite}\r\nContent-Disposition: form-data; name="file"; filename="voz.{ext}"\r\n'
                  f"Content-Type: {mime or 'audio/webm'}\r\n\r\n".encode() + audio + b"\r\n")
    partes.append(f"--{limite}--\r\n".encode())
    req = urllib.request.Request(f"{BASE}/audio/transcriptions", data=b"".join(partes), headers={
        "Authorization": f"Bearer {clave}", "User-Agent": AGENTE,
        "Content-Type": f"multipart/form-data; boundary={limite}"})
    return (_pedir(req, 30).get("text") or "").strip()


def modelos(clave):
    req = urllib.request.Request(f"{BASE}/models", headers={"Authorization": f"Bearer {clave}", "User-Agent": AGENTE})
    return [m["id"] for m in _pedir(req, 20).get("data", []) if m.get("active", True)]


def elegir_modelo(clave):
    """El mejor modelo de chat que tu cuenta de Groq tenga disponible hoy."""
    disponibles = modelos(clave)
    for preferido in PREFERIDOS:
        if preferido in disponibles:
            return preferido
    candidatos = [m for m in disponibles if not any(x in m.lower() for x in EXCLUIR)]
    if not candidatos:
        raise ErrorGroq("Tu cuenta de Groq no tiene modelos de chat disponibles.")
    return sorted(candidatos)[-1]


def chat(mensajes, clave, modelo="openai/gpt-oss-120b", max_tokens=400, temperatura=0.5, timeout=30):
    if not clave:
        raise ErrorGroq("Falta la clave de Groq.")
    cuerpo = {"model": modelo, "messages": mensajes, "max_tokens": max_tokens, "temperature": temperatura}
    if "gpt-oss" in modelo:
        cuerpo["reasoning_effort"] = "low"   # piensa poco: responde rápido
        cuerpo["max_tokens"] = max(max_tokens, 1200)  # el razonamiento también cuenta tokens
    req = urllib.request.Request(f"{BASE}/chat/completions", data=json.dumps(cuerpo).encode(), headers={
        "Authorization": f"Bearer {clave}", "User-Agent": AGENTE, "Content-Type": "application/json"})
    return (_pedir(req, timeout)["choices"][0]["message"].get("content") or "").strip()


def probar(clave, modelo):
    return chat([{"role": "user", "content": "Decí solo: listo"}], clave, modelo, max_tokens=20)
