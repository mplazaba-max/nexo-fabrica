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


def _foto_fondo(guion):
    """Foto real del lugar (Pixabay) para el fondo de la miniatura; None si no hay."""
    import io, requests
    from . import api
    from .medios import _sin_tildes
    # Primero el banco propio de Atlas (próceres y escenas históricas hechas en Flow)
    try:
        q = _sin_tildes(f"{guion.get('titulo_youtube', '')} {guion.get('titulo_miniatura', '')} {guion.get('visual_miniatura', '')}")
        r = api.banco(canal="atlas", buscar=q, vertical=False)
        for m in r.get("resultados", [])[:2]:
            if m.get("score", 0) >= 2:
                d = requests.get(m["url"], timeout=60)
                if d.ok:
                    return Image.open(io.BytesIO(d.content)).convert("RGB")
    except Exception as ex:
        print(f"Miniatura: banco no disponible ({ex})", flush=True)
    for q in [guion.get("visual_miniatura"), "landscape aerial view"]:
        if not q:
            continue
        try:
            r = api.llamar("media", buscar=q, tipo="foto", vertical=False)
            for m in r.get("resultados", [])[:3]:
                d = requests.get(m["url"], timeout=60)
                if d.ok:
                    return Image.open(io.BytesIO(d.content)).convert("RGB")
        except Exception as ex:
            print(f"Miniatura: sin foto de fondo ({ex})", flush=True)
    return None


def _mapa_tarjeta(guion, w, h):
    """El mapa con la zona resaltada, como tarjeta (w x h)."""
    L = dict(HORIZONTAL, W=w, H=h, top=0, bot=h, wfrac=0.9, et_tam=20)
    escenas, _ = aplanar(guion) if guion.get("capitulos") else (guion.get("escenas") or [], [])
    caja = guion.get("caja_miniatura") or (escenas[0]["caja"] if escenas else [-90, -30, -60, 15])
    res = guion.get("resaltar_miniatura") or (escenas[0].get("resaltar") if escenas else [])
    M = Mapa([{"resaltar": res}], L)
    img, _ = M.dibujar(M.ajustar(caja), [(M.areas({"resaltar": res}), PALETA["oro"], 1.0)])
    return img


def miniatura(guion, ruta, marca="ATLAS LATINO", fondo=None):
    """Miniatura 1280x720 con gancho: foto real del lugar de fondo, el mapa como tarjeta inclinada a la derecha,
    texto enorme (2 a 4 palabras) con la última línea en amarillo, y una flecha roja hacia el mapa."""
    from PIL import ImageEnhance
    W, H = 1280, 720
    foto = fondo if fondo is not None else _foto_fondo(guion)
    if foto is not None:
        s = max(W / foto.width, H / foto.height)
        foto = foto.resize((int(foto.width * s) + 1, int(foto.height * s) + 1), Image.LANCZOS)
        x0, y0 = (foto.width - W) // 2, (foto.height - H) // 2
        base = foto.crop((x0, y0, x0 + W, y0 + H))
        base = ImageEnhance.Contrast(ImageEnhance.Color(base).enhance(1.25)).enhance(1.15).convert("RGBA")
    else:
        base = _mapa_tarjeta(guion, W, H).convert("RGBA").filter(ImageFilter.GaussianBlur(3))
    # Oscurecer la izquierda para el texto
    capa = Image.new("RGBA", (W, H), (0, 0, 0, 0)); dc = ImageDraw.Draw(capa)
    for x in range(W):
        dc.line([(x, 0), (x, H)], fill=(5, 8, 18, int(225 * max(0.0, 1 - x / (W * 0.66)) ** 1.2)))
    base.alpha_composite(capa)
    # Tarjeta del mapa, inclinada, con borde blanco y sombra
    tw, th = 470, 400
    mapa = _mapa_tarjeta(guion, tw, th).convert("RGBA")
    marco = Image.new("RGBA", (tw + 16, th + 16), (255, 255, 255, 255)); marco.paste(mapa, (8, 8))
    marco = marco.rotate(-4, expand=True, resample=Image.BICUBIC)
    sombra = Image.new("RGBA", marco.size, (0, 0, 0, 0))
    sombra.paste((0, 0, 0, 170), (0, 0) + marco.size, marco.split()[3])
    sombra = sombra.filter(ImageFilter.GaussianBlur(14))
    mx, my = W - marco.width - 40, (H - marco.height) // 2 + 10
    base.alpha_composite(sombra, (mx + 10, my + 16)); base.alpha_composite(marco, (mx, my))
    d = ImageDraw.Draw(base)
    # Texto gancho
    palabras = (guion.get("titulo_miniatura") or "").upper().replace(":", "").split()
    for tam in (150, 132, 116, 102, 90, 78, 66):
        F = mont(tam, "Black")
        lineas, act = [], ""
        for w in palabras:
            if act and d.textlength(f"{act} {w}", font=F) > 640:
                lineas.append(act); act = w
            else:
                act = f"{act} {w}".strip()
        lineas.append(act)
        if len(lineas) <= 3 and all(d.textlength(l, font=F) <= 660 for l in lineas):
            break
    paso = int(tam * 1.0)
    y = (H - paso * len(lineas)) // 2
    for k, ln in enumerate(lineas):
        color = (255, 214, 60) if k == len(lineas) - 1 else (255, 255, 255)
        d.text((48, y), ln, font=F, fill=color, stroke_width=8, stroke_fill=(5, 6, 14))
        y += paso
    # Flecha roja del texto hacia el mapa
    ax0, ay, ax1 = 48 + 640 - 40, H // 2 + 150, mx + 20
    if ax1 > ax0 + 40:
        d.line([(ax0, ay), (ax1 - 30, ay - 40)], fill=(235, 40, 40), width=16)
        d.polygon([(ax1, ay - 52), (ax1 - 46, ay - 60), (ax1 - 26, ay - 18)], fill=(235, 40, 40))
    fm = mont(30, "Bold")
    d.rounded_rectangle([48, 40, 48 + d.textlength(marca, font=fm) + 40, 92], radius=24, fill=(255, 214, 60))
    d.text((68, 49), marca, font=fm, fill=(15, 18, 30))
    base.convert("RGB").save(ruta, "PNG")
