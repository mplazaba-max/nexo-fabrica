"""Voz local solo para pruebas fuera de GitHub (Kokoro). En producción se usa Google TTS."""
import os

_k = None


def sintetizar(texto, ruta):
    global _k
    import soundfile as sf
    from kokoro_onnx import Kokoro
    if _k is None:
        m = os.environ["KOKORO_DIR"]
        _k = Kokoro(os.path.join(m, "kokoro.onnx"), os.path.join(m, "voices.bin"))
    s, sr = _k.create(texto, voice="em_alex", speed=1.0, lang="es")
    wav = ruta.rsplit(".", 1)[0] + ".wav"
    sf.write(wav, s, sr)
    os.replace(wav, ruta) if ruta.endswith(".wav") else os.system(f'ffmpeg -y -loglevel error -i "{wav}" "{ruta}"')
    return "local-kokoro"
