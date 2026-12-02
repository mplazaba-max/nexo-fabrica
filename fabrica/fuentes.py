"""Tipografías (Montserrat, licencia OFL) con descarga automática."""
import os

import requests
from PIL import ImageFont

URL = "https://github.com/google/fonts/raw/main/ofl/montserrat/Montserrat%5Bwght%5D.ttf"
LOCAL = "/usr/share/fonts/truetype/google-fonts/ofl/montserrat/Montserrat[wght].ttf"
CACHE = os.path.expanduser("~/.cache/nexo-fabrica/Montserrat.ttf")


def _ruta():
    if os.path.exists(LOCAL):
        return LOCAL
    if not os.path.exists(CACHE):
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        r = requests.get(URL, timeout=120)
        r.raise_for_status()
        open(CACHE, "wb").write(r.content)
    return CACHE


_cache = {}


def mont(tam, peso="ExtraBold"):
    k = (tam, peso)
    if k not in _cache:
        f = ImageFont.truetype(_ruta(), tam)
        f.set_variation_by_name(peso)
        _cache[k] = f
    return _cache[k]
