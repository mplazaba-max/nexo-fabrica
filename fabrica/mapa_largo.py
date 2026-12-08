"""Receta: video largo horizontal con capítulos (Atlas Latino)."""
from PIL import Image, ImageDraw, ImageFilter

from .fuentes import mont
from .mapa import HORIZONTAL, PALETA, Mapa, animar, ease, subtitulos, trozos, wrap

PAUSA_CAPITULO = 2.6  # segundos de tarjeta de capítulo antes de que empiece a hablar


def aplanar(guion):
    """Devuelve (escenas, lista de índices de escena donde empieza cada capítulo)."""
    escenas, inicios = [], []
    for n, cap in enumerate(guion["capitulos"]):
        inicios.append(len(escenas))
        for e in cap.get("escenas") or []:
            escenas.append({**e, "_cap": n})
    return escenas, inicios


def pausas(escenas, inicios):
    return [PAUSA_CAPITULO if (i in inicios and i > 0) else 0.0 for i in range(len(escenas))]


def capitulos_descripcion(guion, tiempos, inicios):
    def fmt(s):
        s = int(max(0, s)); return f"{s // 60}:{s % 60:02d}"
    lineas = []
    for n, i in enumerate(inicios):
        t = 0 if n == 0 else tiempos[i][0] - PAUSA_CAPITULO
        lineas.append(f"{fmt(t)} {guion['capitulos'][n]['titulo']}")
    return "\n".join(lineas)


def render(guion, tiempos, duracion, salida, marca="ATLAS LATINO", medios=None):
    L = HORIZONTAL
    W, H = L["W"], L["H"]
    escenas, inicios = aplanar(guion)
    caps = [c for e, (a, b) in zip(escenas, tiempos) for c in trozos(e["narracion"], a, b, max_pal=8)]
    caps_titulos = [c["titulo"] for c in guion["capitulos"]]
    dm = ImageDraw.Draw(Image.new("RGB", (8, 8)))
    F_MARCA, F_CAPN, F_CAPT = mont(24, "SemiBold"), mont(34, "Bold"), mont(84, "Black")
    F_ANIO, F_HDR, F_MINI = mont(64, "Black"), mont(30, "Bold"), mont(20, "Medium")
    marca_txt = "   ".join(" ".join(p) for p in marca.split())

    def encima(img, d, t, i):
        n = escenas[i]["_cap"]
        # cabecera: marca + capítulo actual
        d.text((48, 36), marca_txt, font=F_MARCA, fill=(180, 210, 255, 220))
        d.text((48, 70), f"{n + 1}. {caps_titulos[n]}"[:60], font=F_HDR, fill=(255, 255, 255, 235))
        # año
        anio = str(escenas[i].get("anio") or "").strip()
        if anio:
            a = ease((t - tiempos[i][0] + 0.3) / 0.6)
            tw = d.textlength(anio, font=F_ANIO)
            d.rounded_rectangle([W - tw - 96, 34, W - 40, 124], radius=22, fill=(255, 216, 110, int(235 * a)))
            d.text((W - tw - 68, 40), anio, font=F_ANIO, fill=(20, 25, 40, int(255 * a)))
        subtitulos(img, t, caps, L, dm)
        cred = ("Imágenes creadas con IA · Nexo Motivaciones" if marca == "NEXO MOTIVACIONES" else
                "Mapas: Natural Earth · Imágenes: Pixabay" if medios and any(medios) else "Mapas: Natural Earth (dominio público)")
        d.text((W - 40 - d.textlength(cred, font=F_MINI), H - 32), cred, font=F_MINI, fill=(160, 175, 200, 140))
        # tarjeta de capítulo
        for k, j in enumerate(inicios):
            ini = (tiempos[j][0] - PAUSA_CAPITULO) if k > 0 else 0.0
            fin = tiempos[j][0] + 0.4
            if ini <= t <= fin:
                a = min(ease((t - ini) / 0.3), 1 - ease((t - (fin - 0.6)) / 0.6))
                velo = Image.new("RGBA", (W, H), (5, 9, 20, int(228 * a)))
                img.alpha_composite(velo)
                d2 = ImageDraw.Draw(img)
                et = f"CAPÍTULO {k + 1}"
                d2.text((W / 2 - d2.textlength(et, font=F_CAPN) / 2, H / 2 - 120), et, font=F_CAPN, fill=(255, 216, 110, int(255 * a)))
                lines = wrap(caps_titulos[k].upper(), F_CAPT, W - 300, d2)
                for m, l_ in enumerate(lines[:2]):
                    d2.text((W / 2 - d2.textlength(l_, font=F_CAPT) / 2, H / 2 - 60 + m * 96), l_, font=F_CAPT, fill=(255, 255, 255, int(255 * a)))
        # cierre
        if t > tiempos[-1][1] + 0.2:
            a = ease((t - tiempos[-1][1] - 0.2) / 0.5)
            lab, fb = "Suscríbete a Atlas Latino", mont(46, "Black")
            tw = d.textlength(lab, font=fb)
            d.rounded_rectangle([W / 2 - tw / 2 - 40, H / 2 - 50, W / 2 + tw / 2 + 40, H / 2 + 40], radius=44, fill=(255, 216, 110, int(240 * a)))
            d.text((W / 2 - tw / 2, H / 2 - 34), lab, font=fb, fill=(20, 25, 40, int(255 * a)))

    animar(escenas, tiempos, duracion, salida, L, encima, medios=medios)


def miniatura(guion, ruta, marca="ATLAS LATINO"):
    """Miniatura 1280x720: mapa + resaltado + título grande."""
    L = dict(HORIZONTAL, W=1280, H=720, top=0, bot=720, wfrac=0.62, et_tam=26)
    escenas, _ = aplanar(guion)
    caja = guion.get("caja_miniatura") or (escenas[0]["caja"] if escenas else [-90, -30, -60, 15])
    res = guion.get("resaltar_miniatura") or (escenas[0].get("resaltar") if escenas else [])
    M = Mapa([{"resaltar": res}], L)
    caja_aj = M.ajustar(caja)
    # desplazar el mapa a la derecha para dejar el texto a la izquierda
    ancho = caja_aj[2] - caja_aj[0]
    caja_aj = (caja_aj[0] - ancho * 0.28, caja_aj[1], caja_aj[2] - ancho * 0.28, caja_aj[3])
    img, d = M.dibujar(caja_aj, [(M.areas({"resaltar": res}), PALETA["oro"], 1.0)])
    sombra = Image.new("RGBA", img.size, (0, 0, 0, 0)); ds = ImageDraw.Draw(sombra)
    for x in range(0, 760, 4):
        ds.rectangle([x, 0, x + 4, 720], fill=(4, 8, 18, int(230 * (1 - x / 760))))
    img.alpha_composite(sombra)
    d = ImageDraw.Draw(img)
    titulo = (guion.get("titulo_miniatura") or "").upper()
    F = mont(92, "Black")
    lines = wrap(titulo, F, 640, d)
    while len(lines) > 3 and F.size > 60:
        F = mont(F.size - 8, "Black"); lines = wrap(titulo, F, 640, d)
    y = 360 - len(lines) * F.size * 0.55
    for l_ in lines[:4]:
        for dx, dy in ((4, 4), (-2, 2)):
            d.text((60 + dx, y + dy), l_, font=F, fill=(0, 0, 0, 200))
        d.text((60, y), l_, font=F, fill=(255, 255, 255))
        y += F.size * 1.08
    d.rounded_rectangle([60, 600, 60 + d.textlength(marca, font=mont(28, "Bold")) + 40, 652], radius=24, fill=(255, 216, 110))
    d.text((80, 609), marca, font=mont(28, "Bold"), fill=(20, 25, 40))
    img.convert("RGB").save(ruta, "PNG")
