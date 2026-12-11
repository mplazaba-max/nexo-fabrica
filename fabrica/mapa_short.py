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

    # Cabecera fija y enorme (como los Shorts que explotan): cualquier cuadro sirve de miniatura en el feed
    F_CAB = mont(78, "Black")
    pal, lineas, act = titulo.split(), [], ""
    for tam in (84, 76, 68, 60):
        F_CAB = mont(tam, "Black"); lineas, act = [], ""
        for w in pal:
            if act and dm.textlength(f"{act} {w}", font=F_CAB) > W - 90:
                lineas.append(act); act = w
            else:
                act = f"{act} {w}".strip()
        if act:
            lineas.append(act)
        if len(lineas) <= 2:
            break

    def encima(img, d, t, i):
        d.text((W / 2 - d.textlength(marca_txt, font=F_MINI) / 2, 92), marca_txt, font=F_MINI, fill=(255, 255, 255, 200))
        y = 140
        for k, ln in enumerate(lineas[:2]):
            col = (255, 214, 60) if k == len(lineas[:2]) - 1 else (255, 255, 255)
            d.text((W / 2 - d.textlength(ln, font=F_CAB) / 2, y), ln, font=F_CAB, fill=col, stroke_width=7, stroke_fill=(8, 10, 18))
            y += int(F_CAB.size * 1.08)
        subtitulos(img, t, caps, L, dm)
        if i == len(escenas) - 1:
            A = int(255 * ease((t - tiempos[i][0]) / 0.6))
            lab, fb = "Comenta abajo", mont(40, "Black")
            d.rounded_rectangle([W / 2 - 230, 1690, W / 2 + 230, 1770], radius=40, fill=(255, 216, 110, A))
            d.text((W / 2 - d.textlength(lab, font=fb) / 2, 1708), lab, font=fb, fill=(20, 25, 40, A))
        fuente = ("Imágenes creadas con IA · Nexo Motivaciones" if marca == "NEXO MOTIVACIONES" else
                  "Mapas: Natural Earth · Imágenes: Pixabay e IA" if medios and any(medios) else "Mapas: Natural Earth (dominio público)")
        d.text((W / 2 - d.textlength(fuente, font=F_MINI) / 2, 1820), fuente, font=F_MINI, fill=(160, 175, 200, 150))

    animar(escenas, tiempos, duracion, salida, L, encima, medios=medios)
