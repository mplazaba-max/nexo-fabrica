"""Subida de videos a YouTube (API de datos v3, subida reanudable)."""
import json
import os

import requests


def subir(ruta, access_token, titulo, descripcion, etiquetas, privacidad="private", categoria="27", idioma="es", sintetico=False):
    meta = {
        "snippet": {
            "title": titulo[:100],
            "description": descripcion[:4900],
            "tags": [t[:60] for t in (etiquetas or [])][:20],
            "categoryId": categoria,
            "defaultLanguage": idioma,
            "defaultAudioLanguage": idioma,
        },
        "status": {"privacyStatus": privacidad, "selfDeclaredMadeForKids": False, "embeddable": True,
                   **({"containsSyntheticMedia": True} if sintetico else {})},  # aviso de contenido realista hecho con IA
    }
    tam = os.path.getsize(ruta)
    r = requests.post(
        "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
        headers={"Authorization": f"Bearer {access_token}", "Content-Type": "application/json; charset=UTF-8",
                 "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(tam)},
        data=json.dumps(meta), timeout=60,
    )
    if r.status_code != 200:
        raise RuntimeError(f"YouTube inicio {r.status_code}: {r.text[:300]}")
    destino = r.headers["Location"]
    with open(ruta, "rb") as f:
        r2 = requests.put(destino, data=f, headers={"Authorization": f"Bearer {access_token}", "Content-Type": "video/mp4"}, timeout=1800)
    if r2.status_code not in (200, 201):
        raise RuntimeError(f"YouTube subida {r2.status_code}: {r2.text[:300]}")
    v = r2.json()
    return v["id"], v.get("status", {}).get("privacyStatus")


def miniatura(video_id, ruta_png, access_token):
    with open(ruta_png, "rb") as f:
        r = requests.post(f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={video_id}",
                          headers={"Authorization": f"Bearer {access_token}",
                                   "Content-Type": "image/jpeg" if ruta_png.lower().endswith((".jpg", ".jpeg")) else "image/png"}, data=f, timeout=120)
    if r.status_code != 200:
        raise RuntimeError(f"{r.status_code}: {r.text[:200]}")
