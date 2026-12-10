"""Así Pasa Toons: pide el próximo sketch, lo dibuja, lo sube a YouTube y avisa."""
import argparse
import os
import traceback

import requests

from . import api, toons, youtube

URL = "https://mgznfdccbhamwbosetmp.supabase.co/functions/v1/toons-api"


def siguiente(tema_id=None):
    r = requests.post(URL, json={"accion": "siguiente", **({"tema_id": tema_id} if tema_id else {})},
                      headers={"x-fabrica-token": os.environ["FABRICA_TOKEN"]}, timeout=170)
    d = r.json()
    if r.status_code != 200:
        raise RuntimeError(d.get("error"))
    return d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tema-id", type=int)
    ap.add_argument("--privacidad", default=os.environ.get("PRIVACIDAD", "public"))
    ap.add_argument("--salida", default="salida")
    a = ap.parse_args()
    os.makedirs(a.salida, exist_ok=True)
    d = siguiente(a.tema_id)
    if d.get("vacio"):
        print("Sin temas"); return
    tema, g = d["tema"], d["guion"]
    print(f"Tema #{tema['id']}: {tema['titulo']}", flush=True)
    try:
        final = os.path.join(a.salida, f"toons_{tema['id']}.mp4")
        toons.render(g, final, os.path.join(a.salida, "tmp"))
        desc = f"{g.get('descripcion', '')}\n\nAsí Pasa Toons: situaciones de la vida diaria en dibujos. ¡Suscríbete para reírte todos los días!"
        tok = api.llamar("token", canal="toons")
        vid, priv = youtube.subir(final, tok["access_token"], g.get("titulo_youtube") or tema["titulo"], desc,
                                  g.get("etiquetas"), privacidad=a.privacidad, categoria="23")
        print(f"Subido: https://youtu.be/{vid} ({priv})", flush=True)
        api.llamar("reportar", tema_id=tema["id"], ok=True, video_id=vid, privado=(priv != "public"))
    except Exception as ex:
        traceback.print_exc()
        api.llamar("reportar", tema_id=tema["id"], ok=False, error=str(ex)[:500])
        raise


if __name__ == "__main__":
    main()
