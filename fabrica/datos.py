"""Datos geográficos de Natural Earth (dominio público), con caché local."""
import json
import os
import unicodedata

import requests

BASE = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/"
CACHE = os.environ.get("FABRICA_CACHE", os.path.expanduser("~/.cache/nexo-fabrica"))


def _bajar(nombre: str) -> str:
    os.makedirs(CACHE, exist_ok=True)
    ruta = os.path.join(CACHE, nombre)
    if not os.path.exists(ruta):
        r = requests.get(BASE + nombre, timeout=300)
        r.raise_for_status()
        with open(ruta, "wb") as f:
            f.write(r.content)
    return ruta


def normalizar(t: str) -> str:
    t = unicodedata.normalize("NFD", t or "").encode("ascii", "ignore").decode().lower()
    return " ".join(t.replace("-", " ").split())


def anillos(geom):
    if geom["type"] == "Polygon":
        return [geom["coordinates"][0]]
    if geom["type"] == "MultiPolygon":
        return [p[0] for p in geom["coordinates"]]
    return []


def paises():
    """dict ISO3 -> lista de anillos [(lon,lat),...]"""
    d = json.load(open(_bajar("ne_50m_admin_0_countries.geojson"), encoding="utf-8"))
    out = {}
    for f in d["features"]:
        p = f["properties"]
        for clave in {p.get("ADM0_A3"), p.get("ISO_A3"), p.get("SOV_A3")}:
            if clave and clave != "-99":
                out.setdefault(clave, [])
        cod = p.get("ADM0_A3")
        out[cod] = out.get(cod, []) + anillos(f["geometry"])
        if p.get("ISO_A3") not in (None, "-99", cod):
            out[p["ISO_A3"]] = out[cod]
    return {k: v for k, v in out.items() if v}


def provincias(codigos_pais: set[str]):
    """dict (ISO3, nombre_normalizado) -> anillos. Solo de los países pedidos."""
    if not codigos_pais:
        return {}
    d = json.load(open(_bajar("ne_10m_admin_1_states_provinces.geojson"), encoding="utf-8"))
    out = {}
    for f in d["features"]:
        p = f["properties"]
        if p.get("adm0_a3") in codigos_pais:
            r = anillos(f["geometry"])
            for nom in {p.get("name"), p.get("name_es"), p.get("name_en")}:
                if nom:
                    out[(p["adm0_a3"], normalizar(nom))] = r
    return out


_RELIEVE = None


def relieve():
    """Relieve sombreado a color de Natural Earth I (dominio público), 10800x5400 (30 px por grado). None si no se pudo bajar."""
    global _RELIEVE
    if _RELIEVE is not None:
        return _RELIEVE or None
    try:
        from PIL import Image
        Image.MAX_IMAGE_PIXELS = None
        ruta = os.path.join(CACHE, "ne1_50m_sr_w.jpg")
        if not os.path.exists(ruta):
            import io, zipfile
            os.makedirs(CACHE, exist_ok=True)
            r = requests.get("https://naciscdn.org/naturalearth/50m/raster/NE1_50M_SR_W.zip", timeout=600)
            r.raise_for_status()
            z = zipfile.ZipFile(io.BytesIO(r.content))
            tif = next(n for n in z.namelist() if n.lower().endswith(".tif"))
            Image.open(io.BytesIO(z.read(tif))).convert("RGB").save(ruta, quality=92)
        _RELIEVE = Image.open(ruta).convert("RGB")
    except Exception as ex:
        print(f"Relieve no disponible ({ex}); se usa el mapa plano", flush=True)
        _RELIEVE = False
    return _RELIEVE or None
