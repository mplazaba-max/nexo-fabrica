"""Pone en privado los videos de un canal cuyo título coincide exactamente con alguno de la lista.

Uso: python -m fabrica.ocultar --canal atlas --titulos "Video" "Intro Medoc"
"""
import argparse

import requests

from . import api

YT = "https://www.googleapis.com/youtube/v3"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--canal", default="atlas")
    ap.add_argument("--titulos", nargs="+", required=True)
    a = ap.parse_args()
    objetivo = {t.strip().lower() for t in a.titulos}
    tok = api.llamar("token", canal=a.canal)
    h = {"Authorization": f"Bearer {tok['access_token']}"}
    ch = requests.get(f"{YT}/channels", params={"part": "contentDetails", "mine": "true"}, headers=h, timeout=30).json()
    subidas = ch["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
    pagina, encontrados = None, []
    while True:
        p = {"part": "snippet,status", "playlistId": subidas, "maxResults": 50}
        if pagina:
            p["pageToken"] = pagina
        r = requests.get(f"{YT}/playlistItems", params=p, headers=h, timeout=30).json()
        for it in r.get("items", []):
            t = it["snippet"]["title"].strip().lower()
            if t in objetivo:
                encontrados.append(it["snippet"]["resourceId"]["videoId"])
        pagina = r.get("nextPageToken")
        if not pagina:
            break
    for vid in encontrados:
        v = requests.get(f"{YT}/videos", params={"part": "status", "id": vid}, headers=h, timeout=30).json()["items"][0]
        st = v["status"]
        st["privacyStatus"] = "private"
        st.pop("publishAt", None)
        u = requests.put(f"{YT}/videos", params={"part": "status"}, headers=h, json={"id": vid, "status": st}, timeout=30)
        print(vid, "privado" if u.ok else f"error {u.status_code} {u.text[:200]}")
    print(f"Videos ocultados: {len(encontrados)}")


if __name__ == "__main__":
    main()
