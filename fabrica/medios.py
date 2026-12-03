"""Videos y fotos de stock (Pixabay, licencia libre sin atribución) para mezclar con los mapas.

La API central busca en Pixabay (la clave queda en el servidor); aquí se descargan los archivos
y se convierten en cuadros del tamaño del video.
"""
import hashlib
import math
import os
import subprocess

import numpy as np
import requests
from PIL import Image, ImageDraw, ImageFilter

from . import api

CACHE = os.path.expanduser("~/.cache/nexo-fabrica/medios")


def preparar(escenas, vertical=True):
    """Para cada escena con "visual" de stock, busca y descarga el medio. Devuelve lista paralela (ruta, tipo) o None."""
    os.makedirs(CACHE, exist_ok=True)
    usados, salida = set(), []
    for e in escenas:
        v = e.get("visual") or {}
        q = (v.get("buscar") or "").strip() if isinstance(v, dict) else ""
        if not q:
            salida.append(None)
            continue
        tipo = "foto" if v.get("tipo") == "foto" else "video"
        res = None
        try:
            r = api.llamar("media", buscar=q, tipo=tipo, vertical=vertical)
            for m in r.get("resultados", []):
                if m["url"] in usados:
                    continue
                ext = ".mp4" if m["tipo"] == "video" else ".jpg"
                ruta = os.path.join(CACHE, hashlib.md5(m["url"].encode()).hexdigest() + ext)
                if not os.path.exists(ruta):
                    d = requests.get(m["url"], timeout=120)
                    d.raise_for_status()
                    with open(ruta, "wb") as f:
                        f.write(d.content)
                usados.add(m["url"])
                res = (ruta, m["tipo"])
                break
        except Exception as ex:  # sin medio: la escena se queda con el mapa
            print(f"Sin medio para '{q}': {ex}", flush=True)
        salida.append(res)
    n = sum(1 for s in salida if s)
    print(f"Medios de stock: {n}/{len(escenas)} escenas", flush=True)
    return salida


class Fuente:
    """Entrega cuadros RGBA (W×H) de un video o foto, recortados al formato del video."""

    def __init__(self, ruta, tipo, W, H, fps):
        self.W, self.H, self.tipo = W, H, tipo
        if tipo == "video":
            self.p = subprocess.Popen(
                ["ffmpeg", "-loglevel", "error", "-stream_loop", "-1", "-i", ruta, "-an",
                 "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={fps},eq=saturation=1.05",
                 "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
        else:
            im = Image.open(ruta).convert("RGB")
            # 12% más grande para el movimiento lento (efecto Ken Burns)
            s = max(W * 1.12 / im.width, H * 1.12 / im.height)
            self.foto = im.resize((int(im.width * s) + 1, int(im.height * s) + 1), Image.LANCZOS)

    def cuadro(self, u):
        """u = avance 0..1 dentro de la escena."""
        W, H = self.W, self.H
        if self.tipo == "video":
            raw = self.p.stdout.read(W * H * 3)
            if len(raw) < W * H * 3:
                return Image.new("RGBA", (W, H), (10, 14, 26, 255))
            return Image.frombuffer("RGB", (W, H), raw, "raw", "RGB", 0, 1).convert("RGBA")
        f = self.foto
        z = 1.0 + 0.10 * u
        cw, ch = W * 1.12 / z, H * 1.12 / z
        cx, cy = f.width / 2 + (u - 0.5) * (f.width - cw) * 0.5, f.height / 2
        caja = (cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2)
        return f.resize((W, H), Image.BILINEAR, box=caja).convert("RGBA")

    def cerrar(self):
        if self.tipo == "video":
            self.p.kill()


_velos = {}


def velo(W, H):
    """Degradado oscuro arriba y abajo para que se lean títulos y subtítulos sobre la imagen."""
    if (W, H) not in _velos:
        a = np.zeros((H, 1), dtype=np.float32)
        y = np.linspace(0, 1, H)
        a[:, 0] = np.clip(0.70 - y * 2.2, 0, 1) * 255 * 0.9 + np.clip((y - 0.55) * 2.0, 0, 1) * 255 * 0.85
        al = np.repeat(np.clip(a, 0, 235).astype(np.uint8), W, axis=1)
        capa = np.zeros((H, W, 4), dtype=np.uint8)
        capa[..., 0:3] = (6, 10, 22)
        capa[..., 3] = al
        _velos[(W, H)] = Image.fromarray(capa, "RGBA")
    return _velos[(W, H)]


def destacado(img, texto, W, H, alfa, y):
    """Tarjeta con una frase o cifra clave, encima de la imagen."""
    from .fuentes import mont
    if not texto:
        return
    d = ImageDraw.Draw(img)
    F = mont(64 if W < H else 72, "Black")
    texto = texto.upper()[:40]
    while d.textlength(texto, font=F) > W - 160 and F.size > 34:
        F = mont(F.size - 4, "Black")
    tw = d.textlength(texto, font=F)
    sube = 20 * (1 - alfa)
    A = int(255 * alfa)
    d.rounded_rectangle([W / 2 - tw / 2 - 36, y - 18 + sube, W / 2 + tw / 2 + 36, y + F.size + 26 + sube], radius=26,
                        fill=(255, 216, 110, A))
    d.text((W / 2 - tw / 2, y + sube), texto, font=F, fill=(20, 25, 40, A))
