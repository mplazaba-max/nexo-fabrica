"""Armado de la pista de audio: narración por escenas + música de fondo generada (sin derechos)."""
import subprocess

import numpy as np

SR = 44100


def leer(ruta):
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", ruta, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                         check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.float32)


def narracion(rutas, inicio=0.5, pausa=0.35, final=1.4, previas=None):
    """Devuelve (señal, [(ini, fin) por escena], duración total). previas: silencio extra antes de cada escena."""
    partes, tiempos, t = [np.zeros(int(SR * inicio), np.float32)], [], inicio
    for k, r in enumerate(rutas):
        extra = (previas or [0] * len(rutas))[k]
        if extra:
            partes.append(np.zeros(int(SR * extra), np.float32)); t += extra
        s = leer(r)
        d = len(s) / SR
        tiempos.append((t, t + d))
        partes += [s, np.zeros(int(SR * pausa), np.float32)]
        t += d + pausa
    partes.append(np.zeros(int(SR * final), np.float32))
    señal = np.concatenate(partes)
    return señal, tiempos, len(señal) / SR


def musica(dur, semilla=0, volumen=0.07):
    """Colchón ambiental tipo documental: acordes suaves + pulso grave. Generado, sin derechos."""
    rng = np.random.default_rng(semilla)
    t = np.arange(int(SR * dur)) / SR
    progresiones = [
        [[146.83, 220, 293.66], [130.81, 196, 261.63], [116.54, 174.61, 233.08], [130.81, 196, 261.63]],
        [[110, 164.81, 220], [130.81, 164.81, 196], [98, 146.83, 196], [110, 164.81, 220]],
        [[123.47, 185, 246.94], [110, 164.81, 220], [98, 146.83, 196], [110, 164.81, 220]],
    ]
    ch = progresiones[int(rng.integers(len(progresiones)))]
    out = np.zeros_like(t)
    seg = max(dur / 8, 3.0)
    n = int(np.ceil(dur / seg))
    for i in range(n):
        env = np.clip(np.minimum((t - i * seg) / 1.5, (i * seg + seg + 1.5 - t) / 1.5), 0, 1)
        out += env * sum(sum(a * np.sin(2 * np.pi * f * h * t) for h, a in [(1, 1), (2, .35), (3, .15)]) for f in ch[i % 4])
    out = out / (np.abs(out).max() or 1)
    out += 0.25 * (0.6 + 0.4 * np.sin(2 * np.pi * 1.6 * t)) * np.sin(2 * np.pi * ch[0][0] / 2 * t)
    out = out / (np.abs(out).max() or 1) * np.clip(np.minimum(t / 2, (dur - t) / 2), 0, 1)
    return (out * volumen).astype(np.float32)


def mezclar(voz, dur, ruta_wav, semilla=0):
    m = musica(dur, semilla)
    n = min(len(voz), len(m))
    mezcla = voz[:n] * 1.4 + m[:n]
    mezcla = mezcla / max(1.0, float(np.abs(mezcla).max()) / 0.95)
    pcm = (mezcla * 32767).astype("<i2").tobytes()
    import wave
    with wave.open(ruta_wav, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm)
