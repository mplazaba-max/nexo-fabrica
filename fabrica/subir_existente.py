"""Sube a YouTube un video ya producido (carpeta con .mp4, miniatura .png y descripcion.txt).

Uso: python -m fabrica.subir_existente --canal atlas --tema-id 21 --carpeta entrega [--privacidad private]
"""
import argparse
import glob
import os
import re
import subprocess

from . import api, youtube


def leer_descripcion(ruta):
    txt = open(ruta, encoding="utf-8").read()
    partes = {}
    actual = None
    for linea in txt.splitlines():
        if linea.rstrip(":") in ("TÍTULO", "DESCRIPCIÓN", "ETIQUETAS") and linea.endswith(":"):
            actual = linea.rstrip(":")
            partes[actual] = []
        elif actual:
            partes[actual].append(linea)
    titulo = "\n".join(partes.get("TÍTULO", [])).strip()
    desc = "\n".join(partes.get("DESCRIPCIÓN", [])).strip()
    etiquetas = [e.strip() for e in "\n".join(partes.get("ETIQUETAS", [])).split(",") if e.strip()]
    return titulo, desc, etiquetas


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--canal", default="atlas")
    ap.add_argument("--tema-id", type=int, required=True)
    ap.add_argument("--carpeta", default="entrega")
    ap.add_argument("--privacidad", default=os.environ.get("PRIVACIDAD", "private"))
    ap.add_argument("--acelerar", type=float, default=1.0, help="factor de velocidad (ej. 1.12) para bajar de 15 min")
    a = ap.parse_args()
    video = glob.glob(os.path.join(a.carpeta, "*.mp4"))[0]
    minis = glob.glob(os.path.join(a.carpeta, "*.png"))
    titulo, desc, etiquetas = leer_descripcion(os.path.join(a.carpeta, "descripcion.txt"))
    if a.acelerar and a.acelerar != 1.0:
        k = a.acelerar
        rapido = os.path.join(a.carpeta, "acelerado.mp4")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", video, "-filter_complex",
                        f"[0:v]setpts=PTS/{k}[v];[0:a]atempo={k}[a]", "-map", "[v]", "-map", "[a]",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", rapido], check=True)
        video = rapido

        def ajustar(m):
            seg = int(round((int(m.group(1)) * 60 + int(m.group(2))) / k))
            return f"{seg // 60}:{seg % 60:02d}"
        desc = re.sub(r"(?m)^(\d+):(\d{2})(?= )", ajustar, desc)
        print(desc[-400:], flush=True)
    tok = api.llamar("token", canal=a.canal)
    vid, priv = youtube.subir(video, tok["access_token"], titulo, desc, etiquetas, privacidad=a.privacidad)
    print(f"Subido: https://youtu.be/{vid} ({priv})", flush=True)
    if minis:
        try:
            youtube.miniatura(vid, minis[0], tok["access_token"])
            print("Miniatura subida")
        except Exception as ex:
            print(f"Miniatura no subida: {ex}")
    api.llamar("reportar", tema_id=a.tema_id, ok=True, video_id=vid, privado=(priv != "public"))


if __name__ == "__main__":
    main()
