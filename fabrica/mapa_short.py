import re
"""Receta: Short vertical con mapas (Atlas Latino)."""
from PIL import Image, ImageDraw

from .fuentes import mont
from .mapa import VERTICAL, animar, ease, subtitulos, trozos


def render(guion, tiempos, duracion, salida, marca="ATLAS LATINO", medios=None):
    L = VERTICAL
    W = L["W"]
    escenas = guion["escenas"]
    caps = [c for e, (a, b) in zip(escenas, tiempos) for c in trozos(e["narracion"], a, b)]
    # Sin emojis: la fuente no los dibuja y salen como cuadritos
    titulo = " ".join(re.sub(r"[^\w\sáéíóúüñÁÉÍÓÚÜÑ.,;:¡!¿?«»\"'()\-–—]", "", (guion.get("titulo_pantalla") or "")).split()).upper()[:34]
    marca_txt = "   ".join(" ".join(p) for p in marca.split())
    F_TIT, F_MARCA, F_MINI = mont(46, "Black"), mont(28, "SemiBold"), mont(24, "Medium")
    dm = ImageDraw.Draw(Image.new("RGB", (8, 8)))
    fz = F_TIT if dm.textlength(titulo, font=F_TIT) < W - 80 else mont(36, "Black")

    def encima(img, d, t, i):
        d.text((W / 2 - d.textlength(marca_txt, font=F_MARCA) / 2, 140), marca_txt, font=F_MARCA, fill=(180, 210, 255, 220))
        d.text((W / 2 - d.textlength(titulo, font=fz) / 2, 194), titulo, font=fz, fill=(255, 255, 255))
        subtitulos(img, t, caps, L, dm)
        if i == len(escenas) - 1:
            A = int(255 * ease((t - tiempos[i][0]) / 0.6))
            lab, fb = "Comenta abajo", mont(40, "Black")
            d.rounded_rectangle([W / 2 - 230, 1690, W / 2 + 230, 1770], radius=40, fill=(255, 216, 110, A))
            d.text((W / 2 - d.textlength(lab, font=fb) / 2, 1708), lab, font=fb, fill=(20, 25, 40, A))
        fuente = ("Imágenes creadas con IA · Nexo Motivaciones" if marca == "NEXO MOTIVACIONES" else
                  "Mapas: Natural Earth · Imágenes: Pixabay" if medios and any(medios) else "Mapas: Natural Earth (dominio público)")
        d.text((W / 2 - d.textlength(fuente, font=F_MINI) / 2, 1820), fuente, font=F_MINI, fill=(160, 175, 200, 150))

    animar(escenas, tiempos, duracion, salida, L, encima, medios=medios)
