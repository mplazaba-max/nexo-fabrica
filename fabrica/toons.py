"""Así Pasa Toons: dibujos de la vida cotidiana, hechos 100% con código (sin costo).

Estilo: caras redondas blancas, contorno negro grueso, ojos de punto, colores planos.
Cada personaje se dibuja una vez en varias poses (boca cerrada/abierta, ojos abiertos/cerrados, emoción)
y luego se componen los cuadros sobre el escenario, con la boca moviéndose según el volumen de la voz.
"""
import math
import os
import subprocess

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from .fuentes import mont

W, H = 1080, 1920
NEGRO = (22, 20, 24)
PIEL = (255, 250, 244)
S = 2  # se dibuja al doble y se reduce: bordes suaves

# ---------------------------------------------------------------- elenco fijo
ELENCO = {
    "pepe": dict(nombre="Pepe", genero="m", pelo="puntas", color_pelo=(178, 92, 48), ropa=(64, 44, 96), tipo_ropa="buzo",
                 bigote=True, barba=True, lentes=False, voz="es-US-Chirp3-HD-Puck",
                 rol="el de sistemas: buena gente, siempre de turno, le llaman por todo"),
    "lucia": dict(nombre="Lucía", genero="f", pelo="largo", color_pelo=(242, 214, 140), ropa=(132, 86, 62), tipo_ropa="blusa",
                  bigote=False, barba=False, lentes=False, voz="es-US-Chirp3-HD-Kore",
                  rol="pareja de Pepe: práctica, sarcástica y cariñosa"),
    "don_ramiro": dict(nombre="Don Ramiro", genero="m", pelo="calvo", color_pelo=(200, 200, 205), ropa=(40, 70, 120), tipo_ropa="camisa",
                       bigote=True, barba=False, lentes=True, voz="es-US-Chirp3-HD-Charon",
                       rol="el jefe: exigente, despistado con la tecnología, todo lo quiere para ayer"),
    "carla": dict(nombre="Carla", genero="f", pelo="moño", color_pelo=(60, 40, 34), ropa=(210, 70, 90), tipo_ropa="blusa",
                  bigote=False, barba=False, lentes=True, voz="es-US-Chirp3-HD-Aoede",
                  rol="compañera de oficina y emprendedora: vende de todo por WhatsApp"),
    "mama_rosa": dict(nombre="Mamá Rosa", genero="f", pelo="corto", color_pelo=(150, 150, 158), ropa=(96, 140, 90), tipo_ropa="blusa",
                      bigote=False, barba=False, lentes=True, voz="es-US-Chirp3-HD-Leda",
                      rol="la mamá: ama los audios de WhatsApp, las cadenas y preguntar si ya comiste"),
    "kevin": dict(nombre="Kevin", genero="m", pelo="corto", color_pelo=(36, 30, 28), ropa=(230, 150, 40), tipo_ropa="buzo",
                  bigote=False, barba=False, lentes=False, voz="es-US-Chirp3-HD-Fenrir",
                  rol="el cliente/vecino: pide descuentos, fiado y todo 'para ahorita'"),
}


def _contorno(d, forma, xy, fill, ancho=7, **kw):
    getattr(d, forma)(xy, fill=fill, outline=NEGRO, width=ancho * S, **kw)


def dibujar(pid, boca=0.0, ojos=1.0, emocion="normal"):
    """Personaje de medio cuerpo, 560x900, fondo transparente.
    boca: 0 cerrada .. 1 abierta; ojos: 1 abiertos .. 0 cerrados; emocion: normal, feliz, sorpresa, enojo, triste."""
    p = ELENCO[pid]
    w, h = 560 * S, 900 * S
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx = w // 2
    # cabeza
    hr, hy = 205 * S, 300 * S
    cab = (cx - hr, hy - int(hr * 1.02), cx + hr, hy + int(hr * 1.02))
    pelo = p["color_pelo"]
    # pelo de atrás (largo)
    if p["pelo"] == "largo":
        _contorno(d, "rounded_rectangle", (cx - hr - 28 * S, hy - hr - 10 * S, cx + hr + 28 * S, hy + int(hr * 1.9)), pelo, radius=170 * S)
    if p["pelo"] == "moño":
        _contorno(d, "ellipse", (cx - 70 * S, hy - hr - 120 * S, cx + 70 * S, hy - hr + 20 * S), pelo)
    # cuerpo
    cy0 = hy + int(hr * 0.88)
    ropa = p["ropa"]
    cuerpo = [(cx - 150 * S, cy0), (cx + 150 * S, cy0), (cx + 245 * S, h + 20), (cx - 245 * S, h + 20)]
    d.polygon(cuerpo, fill=ropa, outline=NEGRO)
    d.line(cuerpo + [cuerpo[0]], fill=NEGRO, width=7 * S, joint="curve")
    # cuello
    _contorno(d, "rectangle", (cx - 42 * S, cy0 - 30 * S, cx + 42 * S, cy0 + 26 * S), PIEL)
    if p["tipo_ropa"] == "buzo":
        d.line([(cx, cy0 + 30 * S), (cx, h)], fill=NEGRO, width=5 * S)
    if pid == "pepe":
        _contorno(d, "rounded_rectangle", (cx - 120 * S, cy0 + 70 * S, cx - 8 * S, cy0 + 170 * S), (236, 238, 240), radius=12 * S, ancho=0)
        d.text((cx - 100 * S, cy0 + 82 * S), "TI", font=mont(64 * S, "Black"), fill=(50, 190, 220))
    if p["tipo_ropa"] == "camisa":
        d.polygon([(cx - 45 * S, cy0), (cx, cy0 + 70 * S), (cx + 45 * S, cy0)], fill=(245, 245, 245), outline=NEGRO)
        d.polygon([(cx - 14 * S, cy0 + 30 * S), (cx + 14 * S, cy0 + 30 * S), (cx + 22 * S, cy0 + 190 * S), (cx, cy0 + 215 * S),
                   (cx - 22 * S, cy0 + 190 * S)], fill=(190, 40, 50), outline=NEGRO)
    elif p["tipo_ropa"] == "blusa":
        d.arc((cx - 80 * S, cy0 - 50 * S, cx + 80 * S, cy0 + 70 * S), 20, 160, fill=NEGRO, width=6 * S)
    # cabeza
    _contorno(d, "ellipse", cab, PIEL)
    # pelo de arriba
    if p["pelo"] == "puntas":
        pts = [(cx - hr - 6 * S, hy - 40 * S)]
        for k in range(9):
            a = math.pi * (1 - k / 8)
            r1, r2 = hr * 1.02, hr * 1.22
            pts.append((cx + r2 * math.cos(a - .08), hy - 60 * S - r2 * math.sin(a - .08)))
            pts.append((cx + r1 * math.cos(a - .19), hy - 40 * S - r1 * math.sin(a - .19) * 0.95))
        pts += [(cx + hr + 6 * S, hy - 40 * S), (cx + hr * .55, hy - hr * .62), (cx - hr * .55, hy - hr * .55)]
        d.polygon(pts, fill=pelo)
        d.line(pts + [pts[0]], fill=NEGRO, width=6 * S, joint="curve")
    elif p["pelo"] in ("largo", "corto", "moño"):
        d.chord((cx - hr - 8 * S, hy - hr - 18 * S, cx + hr + 8 * S, hy + hr * 0.55), 180, 360, fill=pelo, outline=NEGRO, width=7 * S)
        if p["pelo"] == "largo":
            d.chord((cx - hr + 40 * S, hy - hr * .8, cx + 30 * S, hy + 40 * S), 190, 300, fill=PIEL)
        else:
            d.chord((cx - hr * .7, hy - hr * .55, cx + hr * .7, hy + hr * .25), 200, 340, fill=PIEL)
    elif p["pelo"] == "calvo":
        for lado in (-1, 1):
            _contorno(d, "ellipse", (cx + lado * hr - 40 * S, hy - 40 * S, cx + lado * hr + 40 * S, hy + 70 * S), pelo, ancho=5)
    # ojos
    ex, ey = 78 * S, hy - 10 * S
    alto = max(4 * S, int(46 * S * ojos))
    for lado in (-1, 1):
        x = cx + lado * ex
        if emocion == "sorpresa":
            _contorno(d, "ellipse", (x - 34 * S, ey - 40 * S, x + 34 * S, ey + 40 * S), (255, 255, 255), ancho=4)
            d.ellipse((x - 14 * S, ey - 16 * S, x + 14 * S, ey + 16 * S), fill=NEGRO)
        elif emocion == "feliz" and ojos > .5:
            d.arc((x - 26 * S, ey - 10 * S, x + 26 * S, ey + 34 * S), 200, 340, fill=NEGRO, width=8 * S)
        else:
            d.ellipse((x - 17 * S, ey - alto // 2, x + 17 * S, ey + alto // 2), fill=NEGRO)
        # cejas
        inc = {"enojo": 18, "triste": -14}.get(emocion, 0) * S * lado
        d.line([(x - 34 * S, ey - 66 * S + inc), (x + 34 * S, ey - 66 * S - inc)], fill=NEGRO, width=8 * S)
    if p["lentes"]:
        for lado in (-1, 1):
            x = cx + lado * ex
            d.rounded_rectangle((x - 50 * S, ey - 42 * S, x + 50 * S, ey + 40 * S), radius=18 * S, outline=NEGRO, width=6 * S)
        d.line([(cx - ex + 50 * S, ey), (cx + ex - 50 * S, ey)], fill=NEGRO, width=6 * S)
    # boca
    my = hy + 95 * S
    if p["bigote"]:
        d.chord((cx - 70 * S, my - 50 * S, cx + 70 * S, my + 8 * S), 180, 360, fill=pelo if p["pelo"] != "calvo" else (90, 70, 60))
    abre = max(0.0, min(1.0, boca))
    if abre > 0.08:
        bh = int((18 + 62 * abre) * S)
        _contorno(d, "ellipse", (cx - 40 * S, my - 6 * S, cx + 40 * S, my + bh), (120, 30, 40), ancho=5)
        d.ellipse((cx - 22 * S, my + bh - 26 * S, cx + 22 * S, my + bh - 6 * S), fill=(230, 100, 110))
    elif emocion in ("feliz", "normal"):
        d.arc((cx - 52 * S, my - 40 * S, cx + 52 * S, my + 30 * S), 25, 155, fill=NEGRO, width=7 * S)
    elif emocion == "triste" or emocion == "enojo":
        d.arc((cx - 46 * S, my + 6 * S, cx + 46 * S, my + 60 * S), 205, 335, fill=NEGRO, width=7 * S)
    else:
        d.ellipse((cx - 16 * S, my, cx + 16 * S, my + 26 * S), fill=NEGRO)
    if p["barba"]:
        d.polygon([(cx - 26 * S, my + 52 * S), (cx + 26 * S, my + 52 * S), (cx, my + 98 * S)], fill=pelo, outline=NEGRO)
    # mejillas
    if emocion in ("feliz", "sorpresa"):
        for lado in (-1, 1):
            d.ellipse((cx + lado * 130 * S - 26 * S, my - 34 * S, cx + lado * 130 * S + 26 * S, my - 6 * S), fill=(255, 190, 190))
    return im.resize((w // S, h // S), Image.LANCZOS)


# ---------------------------------------------------------------- escenarios
def escenario(nombre):
    im = Image.new("RGB", (W * S, H * S), (238, 230, 224))
    d = ImageDraw.Draw(im)

    def caja(xy, fill, r=10):
        d.rounded_rectangle([v * S for v in xy], radius=r * S, fill=fill, outline=NEGRO, width=6 * S)

    if nombre == "dormitorio":
        d.rectangle((0, 0, W * S, H * S), fill=(236, 226, 220))
        caja((120, 520, 400, 900), (220, 200, 180)); caja((150, 550, 370, 870), (246, 242, 236)); caja((200, 600, 320, 820), (200, 190, 180), 6)
        caja((60, 1180, 300, 1500), (196, 150, 108)); caja((120, 1000, 250, 1180), (240, 236, 230), 20)
        caja((250, 1150, 1080, 1500), (226, 210, 196), 40)
        caja((0, 1500, 1080, 1920), (204, 204, 212), 0)
    elif nombre == "oficina":
        d.rectangle((0, 0, W * S, H * S), fill=(214, 228, 238))
        caja((90, 300, 990, 760), (180, 214, 236)); d.line([(540 * S, 300 * S), (540 * S, 760 * S)], fill=NEGRO, width=6 * S)
        caja((760, 900, 1000, 1180), (60, 70, 90)); caja((780, 920, 980, 1100), (120, 200, 240), 6)
        caja((0, 1450, 1080, 1560), (170, 120, 80), 0); caja((0, 1560, 1080, 1920), (120, 120, 132), 0)
    elif nombre == "cocina":
        d.rectangle((0, 0, W * S, H * S), fill=(250, 240, 214))
        for y in range(0, 1300, 90):
            d.line([(0, y * S), (W * S, y * S)], fill=(230, 218, 190), width=3 * S)
        caja((60, 200, 500, 560), (120, 170, 150)); caja((580, 200, 1020, 560), (120, 170, 150))
        caja((0, 1400, 1080, 1520), (220, 220, 225), 0); caja((0, 1520, 1080, 1920), (150, 110, 80), 0)
    elif nombre == "tienda":
        d.rectangle((0, 0, W * S, H * S), fill=(255, 236, 200))
        for k, c in enumerate([(220, 70, 70), (70, 150, 220), (90, 180, 110), (240, 190, 60)]):
            caja((70 + k * 240, 300, 270 + k * 240, 340), (150, 110, 80), 4)
            for j in range(3):
                caja((80 + k * 240 + j * 62, 230, 130 + k * 240 + j * 62, 300), c, 8)
        caja((0, 1380, 1080, 1560), (180, 120, 70), 0); caja((0, 1560, 1080, 1920), (130, 90, 60), 0)
    else:  # sala
        d.rectangle((0, 0, W * S, H * S), fill=(230, 236, 222))
        caja((380, 420, 700, 640), (60, 60, 70)); caja((400, 440, 680, 620), (110, 150, 200), 6)
        caja((60, 1250, 1020, 1520), (170, 100, 90), 50); caja((0, 1520, 1080, 1920), (190, 170, 150), 0)
    return im.resize((W, H), Image.LANCZOS).convert("RGBA")


# ---------------------------------------------------------------- textos en pantalla
def cartel(img, texto):
    d = ImageDraw.Draw(img)
    lineas = [l.strip() for l in texto.replace("\\n", "\n").upper().split("\n") if l.strip()][:2]
    F = mont(66, "Black")
    tw = max(d.textlength(l, font=F) for l in lineas)
    x0, y0 = (W - tw) / 2 - 50, 120
    d.rounded_rectangle((x0, y0, x0 + tw + 100, y0 + 40 + 78 * len(lineas)), radius=22, fill=(22, 22, 26))
    for i, l in enumerate(lineas):
        d.text(((W - d.textlength(l, font=F)) / 2, y0 + 20 + 78 * i), l, font=F, fill=(255, 255, 255))


def subtitulo(img, palabra):
    d = ImageDraw.Draw(img)
    F = mont(84, "Black")
    tw = d.textlength(palabra, font=F)
    d.text(((W - tw) / 2, 1300), palabra, font=F, fill=(255, 255, 255), stroke_width=10, stroke_fill=NEGRO)


# ---------------------------------------------------------------- video
def _amplitud(ruta, fps):
    from .audio import leer, SR
    s = leer(ruta)
    paso = SR // fps
    n = len(s) // paso + 1
    a = np.array([np.sqrt(np.mean(s[i * paso:(i + 1) * paso] ** 2)) if i * paso < len(s) else 0 for i in range(n)])
    return np.clip(a / (a.max() or 1) * 1.4, 0, 1), len(s) / SR


def render(guion, salida_mp4, carpeta, fps=30):
    """guion: {cartel, escenario, personajes:[id,id], lineas:[{quien, texto, emocion}]}"""
    from . import api, audio
    os.makedirs(carpeta, exist_ok=True)
    elenco = guion["personajes"][:2]
    # audio por línea
    rutas, amps, durs = [], [], []
    for i, ln in enumerate(guion["lineas"]):
        r = os.path.join(carpeta, f"l{i}.mp3")
        api.tts_a_archivo(ln["texto"], r, voz=ELENCO[ln["quien"]]["voz"])
        a, dur = _amplitud(r, fps)
        rutas.append(r); amps.append(a); durs.append(dur)
    señal, tiempos, total = audio.narracion(rutas, inicio=0.6, pausa=0.35, final=1.6)
    wav = os.path.join(carpeta, "mezcla.wav")
    audio.mezclar(señal, total, wav, semilla=7)
    # poses cacheadas
    cache = {}

    def pose(pid, b, o, e):
        k = (pid, round(b * 4) / 4, round(o), e)
        if k not in cache:
            cache[k] = dibujar(pid, boca=k[1], ojos=k[2], emocion=e)
        return cache[k]

    fondo = escenario(guion.get("escenario", "sala"))
    pos = {elenco[0]: (W // 2 - 520, 610)}
    if len(elenco) > 1:
        pos[elenco[1]] = (W // 2 - 40, 560)
    emo = {p: "normal" for p in elenco}
    n = int(total * fps)
    proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                             "-r", str(fps), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                             "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-shortest", salida_mp4], stdin=subprocess.PIPE)
    for f in range(n):
        t = f / fps
        cuadro = fondo.copy()
        hablando, palabra, k_ln = None, "", None
        for i, (t0, t1) in enumerate(tiempos):
            if t0 <= t <= t1:
                hablando, k_ln = guion["lineas"][i]["quien"], i
                emo[hablando] = guion["lineas"][i].get("emocion", "normal")
                pals = guion["lineas"][i]["texto"].split()
                palabra = pals[min(len(pals) - 1, int((t - t0) / (t1 - t0) * len(pals)))]
            elif t > t1 and i == len(tiempos) - 1:
                pass
        # reacción del que escucha: copia la emoción de la última línea del otro si es sorpresa/enojo
        for pid in elenco:
            b = 0.0
            if pid == hablando:
                fi = int((t - tiempos[k_ln][0]) * fps)
                b = float(amps[k_ln][min(fi, len(amps[k_ln]) - 1)])
            parp = 0.0 if (int(t * 10) + hash(pid) % 37) % 41 == 0 else 1.0
            sprite = pose(pid, b, parp, emo[pid])
            x, y = pos[pid]
            bob = int(6 * math.sin(t * 2.2 + hash(pid) % 7)) + (int(-8 * abs(math.sin(t * 9))) if pid == hablando else 0)
            cuadro.alpha_composite(sprite, (x, y + bob))
        # tapa de cama/mesa delante (da profundidad)
        frente = {"dormitorio": (200, 200, 210), "oficina": (170, 120, 80), "cocina": (150, 110, 80), "tienda": (180, 120, 70)}.get(guion.get("escenario"))
        if frente:
            d = ImageDraw.Draw(cuadro)
            d.rounded_rectangle((-20, 1400, W + 20, H + 20), radius=50, fill=frente, outline=NEGRO, width=6)
        if guion.get("cartel"):
            cartel(cuadro, guion["cartel"])
        if palabra:
            subtitulo(cuadro, palabra.strip(".,¡!¿?").upper() if len(palabra) > 1 else palabra.upper())
        proc.stdin.write(cuadro.convert("RGB").tobytes())
    proc.stdin.close(); proc.wait()
    return salida_mp4
