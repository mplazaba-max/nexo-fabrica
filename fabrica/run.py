"""Nexo Fabrica — produce y sube un video.

Uso:  python -m fabrica.run --canal atlas --formato S [--tema-id 5] [--privacidad private] [--sin-subir]
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import traceback

from . import api, audio, youtube
from .mapa_short import render as render_mapa

RECETAS = {("atlas", "S"): render_mapa}
MARCAS = {"atlas": "ATLAS LATINO"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--canal", default="atlas")
    ap.add_argument("--formato", default="S")
    ap.add_argument("--tema-id", type=int)
    ap.add_argument("--privacidad", default=os.environ.get("PRIVACIDAD", "private"))
    ap.add_argument("--sin-subir", action="store_true")
    ap.add_argument("--guion-local", help="JSON de guion para pruebas sin API")
    ap.add_argument("--salida", default="salida")
    a = ap.parse_args()
    os.makedirs(a.salida, exist_ok=True)

    if a.guion_local:
        paquete = {"tema": {"id": 0, "titulo": "prueba"}, "guion": json.load(open(a.guion_local, encoding="utf-8"))}
    else:
        paquete = api.llamar("siguiente", canal=a.canal, formato=a.formato, **({"tema_id": a.tema_id} if a.tema_id else {}))
        if paquete.get("vacio"):
            print(paquete["mensaje"]); return
    tema, guion = paquete["tema"], paquete["guion"]
    print(f"Tema #{tema['id']}: {tema['titulo']}")

    try:
        tmp = tempfile.mkdtemp()
        rutas = []
        for i, e in enumerate(guion["escenas"]):
            r = os.path.join(tmp, f"voz_{i:02d}.mp3")
            voz = api.tts_a_archivo(e["narracion"], r)
            rutas.append(r)
        print(f"Voz: {voz} · {len(rutas)} escenas")
        señal, tiempos, dur = audio.narracion(rutas)
        wav = os.path.join(tmp, "audio.wav")
        audio.mezclar(señal, dur, wav, semilla=tema["id"])

        mudo = os.path.join(tmp, "mudo.mp4")
        RECETAS[(a.canal, a.formato)](guion, tiempos, dur, mudo, marca=MARCAS.get(a.canal, a.canal.upper()))
        final = os.path.join(a.salida, f"{a.canal}_{tema['id']}.mp4")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", mudo, "-i", wav, "-map", "0:v", "-map", "1:a",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", final], check=True)
        print(f"Video: {final} ({dur:.1f} s)")

        if a.sin_subir or a.guion_local:
            return
        tok = api.llamar("token", canal=a.canal)
        desc = guion.get("descripcion", "")
        vid, priv = youtube.subir(final, tok["access_token"], guion.get("titulo_youtube") or tema["titulo"], desc,
                                  guion.get("etiquetas"), privacidad=a.privacidad)
        print(f"Subido: https://youtu.be/{vid} ({priv})")
        api.llamar("reportar", tema_id=tema["id"], ok=True, video_id=vid, privado=(priv != "public"))
    except Exception as ex:
        traceback.print_exc()
        if not a.guion_local:
            try:
                api.llamar("reportar", tema_id=tema["id"], ok=False, error=f"{type(ex).__name__}: {ex}")
            except Exception:
                pass
        sys.exit(1)


if __name__ == "__main__":
    main()
