"""Cliente de la API central de Nexo Fabrica (Supabase edge function fabrica-api)."""
import base64
import os

import requests

URL = os.environ.get("FABRICA_URL", "https://mgznfdccbhamwbosetmp.supabase.co/functions/v1/fabrica-api")


def llamar(accion: str, **datos):
    token = os.environ["FABRICA_TOKEN"]
    r = requests.post(URL, json={"accion": accion, **datos}, headers={"x-fabrica-token": token}, timeout=170)
    try:
        d = r.json()
    except ValueError:
        raise RuntimeError(f"{accion}: respuesta no JSON ({r.status_code})")
    if r.status_code != 200:
        raise RuntimeError(f"{accion}: {d.get('error', r.status_code)}")
    return d


URL_BANCO = os.environ.get("FABRICA_BANCO_URL", "https://mgznfdccbhamwbosetmp.supabase.co/functions/v1/fabrica-banco")


def banco(**datos):
    """Banco de imágenes propias (Google Flow) — mismo token de la fábrica."""
    r = requests.post(URL_BANCO, json={"accion": "buscar", **datos},
                      headers={"x-fabrica-token": os.environ["FABRICA_TOKEN"]}, timeout=60)
    r.raise_for_status()
    return r.json()


def tts_a_archivo(texto: str, ruta: str, voz: str | None = None, velocidad: float | None = None) -> str:
    """Genera la narración con Google TTS (vía la API) y la guarda como MP3."""
    if os.environ.get("TTS_LOCAL"):  # solo para pruebas fuera de GitHub
        from .tts_local import sintetizar
        return sintetizar(texto, ruta)
    d = llamar("tts", texto=texto, **({"voz": voz} if voz else {}), **({"velocidad": velocidad} if velocidad else {}))
    with open(ruta, "wb") as f:
        f.write(base64.b64decode(d["audio_b64"]))
    return d["voz"]


def banco_accion(accion: str, **datos):
    """Otras acciones de la función fabrica-banco (miniaturas, estadísticas)."""
    r = requests.post(URL_BANCO, json={"accion": accion, **datos},
                      headers={"x-fabrica-token": os.environ["FABRICA_TOKEN"]}, timeout=120)
    d = r.json()
    if r.status_code != 200:
        raise RuntimeError(f"{accion}: {d.get('error', r.status_code)}")
    return d
