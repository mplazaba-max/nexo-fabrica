"""Renueva las miniaturas de los videos LARGOS ya publicados de un canal con el diseño nuevo
(imagen propia del banco + 2 a 4 palabras grandes). Revive videos viejos sin volver a subirlos.
Uso: python -m fabrica.renovar_miniaturas --canal motivaciones --max 15 [--video ID]"""
import argparse
import os
import re

import requests

from . import api, medios as MED, youtube

MARCAS = {"motivaciones": "NEXO MOTIVACIONES", "atlas": "ATLAS LATINO"}


def segundos(d):
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", d or "")
    return sum(int(x or 0) * k for x, k in zip(m.groups(), (3600, 60, 1))) if m else 0


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--canal", default="motivaciones")
    p.add_argument("--max", type=int, default=15)
    p.add_argument("--video", default="")
    a = p.parse_args()
    tok = api.llamar("token", canal=a.canal)["access_token"]
    H = {"Authorization": f"Bearer {tok}"}
    g = lambda u: requests.get(u, headers=H, timeout=60).json()

    up = g("https://www.googleapis.com/youtube/v3/channels?part=contentDetails&mine=true")["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
    ids, pagina = [], ""
    while len(ids) < 300:
        pl = g(f"https://www.googleapis.com/youtube/v3/playlistItems?part=contentDetails&maxResults=50&playlistId={up}{pagina}")
        ids += [x["contentDetails"]["videoId"] for x in pl.get("items", [])]
        if not pl.get("nextPageToken"):
            break
        pagina = f"&pageToken={pl['nextPageToken']}"
    ids = list(dict.fromkeys(ids))  # sin repetidos
    if a.video:
        ids = [a.video]
    hechas = set(api.banco_accion("miniaturas_hechas", canal=a.canal)["ids"])

    videos = []
    for i in range(0, len(ids), 50):
        vv = g(f"https://www.googleapis.com/youtube/v3/videos?part=snippet,contentDetails,status,statistics&id={','.join(ids[i:i + 50])}")
        videos += vv.get("items", [])
    pendientes = [v for v in videos if (a.video or v["id"] not in hechas) and v["status"]["privacyStatus"] == "public"
                  and segundos(v["contentDetails"]["duration"]) > 180]
    # Primero los que más vistas tienen: ahí una mejor miniatura rinde más
    pendientes.sort(key=lambda v: -int(v.get("statistics", {}).get("viewCount", 0)))
    print(f"Videos largos públicos: {len([v for v in videos if segundos(v['contentDetails']['duration']) > 180])} · por renovar: {len(pendientes)}", flush=True)

    os.makedirs("salida", exist_ok=True)
    hechos = 0
    for v in pendientes[: a.max]:
        sn = v["snippet"]
        try:
            t = api.banco_accion("miniatura_texto", canal=a.canal, titulo=sn["title"], descripcion=sn.get("description", ""))
            ruta = f"salida/mini_{v['id']}.jpg"  # JPG: YouTube acepta hasta 2 MB
            MED.miniatura_banco({"visual_miniatura": t["buscar"]}, t["texto"], MARCAS.get(a.canal, "NEXO"), ruta, canal=a.canal)
            if not os.path.exists(ruta):
                raise RuntimeError("no se pudo armar la miniatura (banco vacío)")
            youtube.miniatura(v["id"], ruta, tok)
            api.banco_accion("marcar_miniatura", video_id=v["id"], canal=a.canal, titulo=sn["title"], texto=t["texto"], buscar=t["buscar"])
            hechos += 1
            print(f"OK {v['id']} · {t['texto']} · {sn['title'][:60]}", flush=True)
        except Exception as ex:
            print(f"Falló {v['id']}: {ex}", flush=True)
    print(f"Miniaturas renovadas: {hechos}", flush=True)


if __name__ == "__main__":
    main()
