"""Muestras de voz para elegir la nueva voz de Nexo Motivaciones (Jesús en primera persona)."""
import os

from fabrica import api

TEXTO = ("Hijo mío, sé que estás cansado. Sé que has llorado en silencio y que a veces sientes que nadie te escucha. "
         "Pero yo sí te escucho. Nunca te he soltado de mi mano. Hoy te digo: no tengas miedo, porque yo estoy contigo. "
         "Si recibes esta palabra, escribe amén.")
VOCES = ["es-US-Chirp3-HD-Charon", "es-US-Chirp3-HD-Orus", "es-US-Chirp3-HD-Algenib"]

os.makedirs("muestras", exist_ok=True)
for n, v in enumerate(VOCES, 1):
    nombre = v.split("-")[-1]
    ruta = f"muestras/muestra_{n}_{nombre}.mp3"
    print(api.tts_a_archivo(TEXTO, ruta, voz=v, velocidad=0.9), "->", ruta, flush=True)
