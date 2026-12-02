"""Render de Shorts verticales con mapas animados (receta Atlas Latino)."""
import math
import subprocess

import cairo
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from . import datos
from .fuentes import mont

W, H, FPS = 1080, 1920, 30
MAP_TOP, MAP_BOT = 285, 1420
MAP_CY, MAP_H = (MAP_TOP + MAP_BOT) / 2, MAP_BOT - MAP_TOP

PALETA = {
    "oro": (0.98, 0.78, 0.30), "coral": (0.96, 0.50, 0.38), "verde": (0.30, 0.78, 0.45),
    "azul": (0.35, 0.68, 0.98), "morado": (0.68, 0.52, 0.95), "rojo": (0.92, 0.33, 0.33),
}
BASE = (0.13, 0.17, 0.25)


def rgb255(c):
    return tuple(int(x * 255) for x in c)


def ease(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def lerp(a, b, k):
    return tuple(a[i] + (b[i] - a[i]) * k for i in range(len(a)))


def ajustar_caja(c):
    """Asegura proporción vertical razonable y un mínimo de tamaño."""
    x0, y0, x1, y1 = map(float, c)
    w, h = max(x1 - x0, 1.5) * 1.15, max(y1 - y0, 1.5) * 1.15
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    ratio = MAP_H / (W * 0.92)
    if h / w < ratio:
        h = w * ratio
    else:
        w = h / ratio
    return (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)


def trozos(texto, ini, fin):
    pal = texto.split()
    out, cur = [], []
    for p in pal:
        cur.append(p)
        if len(cur) >= 4 and (p[-1] in ",.;:?!" or len(cur) >= 5):
            out.append(" ".join(cur)); cur = []
    if cur:
        out.append(" ".join(cur))
    tot = sum(len(x) for x in out) or 1
    t, res = ini, []
    for x in out:
        dt = (fin - ini) * len(x) / tot
        res.append((x, t, t + dt)); t += dt
    return res


def wrap(texto, font, maxw, d):
    lines, cur = [], ""
    for w_ in texto.split():
        tst = (cur + " " + w_).strip()
        if d.textlength(tst, font=font) <= maxw:
            cur = tst
        else:
            lines.append(cur); cur = w_
    if cur:
        lines.append(cur)
    return lines


def render(guion, tiempos, duracion, salida, marca="ATLAS LATINO"):
    """guion: dict con escenas; tiempos: lista de (ini, fin) por escena en segundos."""
    escenas = guion["escenas"]
    P = datos.paises()
    cods = {r.get("pais") for e in escenas for r in (e.get("resaltar") or []) if r.get("provincia")}
    PR = datos.provincias({c for c in cods if c})

    def areas(e):
        out = []
        for r in e.get("resaltar") or []:
            if r.get("provincia"):
                a = PR.get((r.get("pais"), datos.normalizar(r["provincia"])))
            else:
                a = P.get(r.get("pais"))
            if a:
                out.append(a)
        return out

    AREAS = [areas(e) for e in escenas]
    COLS = [PALETA.get(e.get("color"), PALETA["oro"]) for e in escenas]
    CAJAS = [ajustar_caja(e["caja"]) for e in escenas]
    # paises vecinos dibujados: todos los anillos (simplificados al vuelo según escala)
    TODOS = list(P.items())

    F_TIT = mont(46, "Black"); F_MARCA = mont(28, "SemiBold"); F_CAP = mont(74)
    F_ET = mont(34, "Bold"); F_MK = mont(32, "Bold"); F_MINI = mont(24, "Medium")
    dm = ImageDraw.Draw(Image.new("RGB", (8, 8)))
    CAPS = [c for e, (a, b) in zip(escenas, tiempos) for c in trozos(e["narracion"], a, b)]
    idx_escena = lambda t: max([i for i, (a, _) in enumerate(tiempos) if t >= a - 0.25] or [0])

    def camara(t):
        i = idx_escena(t)
        if i == 0:
            return CAJAS[0]
        k = ease((t - (tiempos[i][0] - 0.35)) / 1.3)
        return lerp(CAJAS[i - 1], CAJAS[i], k)

    titulo = (guion.get("titulo_pantalla") or "").upper()[:34]
    marca_txt = "   ".join(" ".join(p) for p in marca.split())
    proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                             "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                             "-pix_fmt", "yuv420p", salida], stdin=subprocess.PIPE)
    for f in range(int(duracion * FPS)):
        t = f / FPS
        x0, y0, x1, y1 = camara(t)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        sc = (W * 0.92) / (x1 - x0)
        Pj = lambda lon, lat: (W / 2 + (lon - cx) * sc, MAP_CY - (lat - cy) * sc)
        vis = (x0 - 5, y0 - 5, x1 + 5, y1 + 5)
        paso = 1 if sc > 60 else (2 if sc > 20 else 4)

        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); cr = cairo.Context(surf)
        g = cairo.LinearGradient(0, 0, 0, H); g.add_color_stop_rgb(0, 0.03, 0.06, 0.13); g.add_color_stop_rgb(1, 0.05, 0.12, 0.22)
        cr.set_source(g); cr.paint()
        cr.save(); cr.rectangle(0, MAP_TOP, W, MAP_H); cr.clip()
        # cuadrícula
        grid = 10 if sc < 40 else (5 if sc < 120 else 1)
        cr.set_source_rgba(0.5, 0.7, 1, 0.08); cr.set_line_width(1)
        for lon in range(int(x0 // grid * grid), int(x1) + grid, grid):
            X, _ = Pj(lon, 0); cr.move_to(X, MAP_TOP); cr.line_to(X, MAP_BOT)
        for lat in range(int(y0 // grid * grid), int(y1) + grid, grid):
            _, Y = Pj(0, lat); cr.move_to(0, Y); cr.line_to(W, Y)
        cr.stroke()

        def trazar(anillos_):
            for r in anillos_:
                xs = [p[0] for p in r]; ys = [p[1] for p in r]
                if max(xs) < vis[0] or min(xs) > vis[2] or max(ys) < vis[1] or min(ys) > vis[3]:
                    continue
                pts = r[::paso] if len(r) > 40 else r
                for j, (lo, la) in enumerate(pts):
                    X, Y = Pj(lo, la); (cr.move_to if j == 0 else cr.line_to)(X, Y)
                cr.close_path()

        for _, an in TODOS:
            trazar(an)
        cr.set_source_rgb(*BASE); cr.fill_preserve(); cr.set_source_rgba(0.45, 0.55, 0.7, 0.55); cr.set_line_width(1.2); cr.stroke()

        i = idx_escena(t)
        pulso = 0.5 + 0.5 * math.sin(t * 4)
        for j in (i - 1, i):
            if j < 0:
                continue
            if j == i:
                alfa = ease((t - tiempos[i][0] + 0.25) / 0.7)
            else:
                alfa = 1 - ease((t - tiempos[i][0] + 0.25) / 0.7)
            if alfa <= 0.01:
                continue
            col = lerp(COLS[j], (1, 1, 1), 0.10 * pulso if j == i else 0)
            for an in AREAS[j]:
                trazar(an)
                cr.set_source_rgba(*col, 0.92 * alfa); cr.fill_preserve()
                cr.set_source_rgba(0.04, 0.07, 0.13, 0.8 * alfa); cr.set_line_width(1.4); cr.stroke()

        e = escenas[i]
        ae = ease((t - tiempos[i][0]) / 0.6)
        ln = e.get("linea")
        if ln and len(ln) >= 2:
            cr.set_source_rgba(1, 0.85, 0.4, 0.9 * ae); cr.set_line_width(4); cr.set_dash([16, 10])
            for j, (lo, la) in enumerate(ln):
                X, Y = Pj(float(lo), float(la)); (cr.move_to if j == 0 else cr.line_to)(X, Y)
            cr.stroke(); cr.set_dash([])
        cr.restore()

        buf = np.ndarray((H, W, 4), np.uint8, surf.get_data())
        img = Image.fromarray(buf[:, :, [2, 1, 0]].copy()).convert("RGBA")
        d = ImageDraw.Draw(img)
        A = int(255 * ae)

        def etiqueta(texto, lon, lat, fuente, punto=True, caja_fondo=False):
            X, Y = Pj(float(lon), float(lat))
            if not (30 < X < W - 30 and MAP_TOP + 20 < Y < MAP_BOT - 20):
                return
            if punto:
                d.ellipse([X - 9, Y - 9, X + 9, Y + 9], fill=(255, 255, 255, A), outline=(20, 25, 40, A), width=3)
            tw = d.textlength(texto, font=fuente)
            tx = min(max(X + 18, 20), W - tw - 20)
            if caja_fondo:
                d.rounded_rectangle([tx - 12, Y - 26, tx + tw + 12, Y + 20], radius=14, fill=(15, 18, 30, int(A * 0.85)))
            d.text((tx + 2, Y - 22 + 2), texto, font=fuente, fill=(0, 0, 0, int(A * 0.6)))
            d.text((tx, Y - 22), texto, font=fuente, fill=(255, 255, 255, A))

        for et in (e.get("etiquetas") or [])[:3]:
            try:
                etiqueta(str(et["texto"])[:28], et["lon"], et["lat"], F_ET)
            except (KeyError, TypeError, ValueError):
                pass
        mk = e.get("marcador")
        if mk:
            try:
                X, Y = Pj(float(mk["lon"]), float(mk["lat"]))
                s_ = 26
                d.polygon([(X, Y - s_ * 1.4), (X - s_, Y + s_ * 0.4), (X + s_, Y + s_ * 0.4)], fill=(255, 255, 255, A), outline=(30, 30, 40))
                etiqueta(str(mk["texto"])[:30], mk["lon"], mk["lat"], F_MK, punto=False, caja_fondo=True)
            except (KeyError, TypeError, ValueError):
                pass
        if ln and e.get("linea_texto"):
            try:
                etiqueta(str(e["linea_texto"])[:30], ln[0][0], ln[0][1], F_MINI, punto=False)
            except (TypeError, ValueError, IndexError):
                pass

        # encabezado
        d.text((W / 2 - d.textlength(marca_txt, font=F_MARCA) / 2, 140), marca_txt, font=F_MARCA, fill=(180, 210, 255, 220))
        fz = F_TIT if d.textlength(titulo, font=F_TIT) < W - 80 else mont(36, "Black")
        d.text((W / 2 - d.textlength(titulo, font=fz) / 2, 194), titulo, font=fz, fill=(255, 255, 255))

        # subtítulos
        for (txt, a0, b0) in CAPS:
            if a0 - 0.05 <= t <= b0 + 0.05:
                al = ease((t - a0) / 0.15)
                lines = wrap(txt, F_CAP, 940, dm); lh = 88
                top = 1540 - lh * len(lines) / 2 + 20 * (1 - al)
                lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); dl = ImageDraw.Draw(lay)
                for k, l_ in enumerate(lines):
                    xx = W / 2 - dl.textlength(l_, font=F_CAP) / 2
                    dl.text((xx + 3, top + k * lh + 5), l_, font=F_CAP, fill=(0, 0, 0, int(200 * al)))
                    dl.text((xx, top + k * lh), l_, font=F_CAP, fill=(255, 255, 255, int(255 * al)))
                img.alpha_composite(lay)
        if i == len(escenas) - 1:
            lab = "Comenta abajo"
            fb = mont(40, "Black")
            d.rounded_rectangle([W / 2 - 230, 1690, W / 2 + 230, 1770], radius=40, fill=(255, 216, 110, A))
            d.text((W / 2 - d.textlength(lab, font=fb) / 2, 1708), lab, font=fb, fill=(20, 25, 40, A))
        fuente = "Mapas: Natural Earth (dominio público)"
        d.text((W / 2 - d.textlength(fuente, font=F_MINI) / 2, 1820), fuente, font=F_MINI, fill=(160, 175, 200, 150))

        fa = min(1.0, t / 0.4, (duracion - t) / 0.6)
        out = img.convert("RGB")
        if fa < 1:
            out = Image.eval(out, lambda v: int(v * max(fa, 0)))
        proc.stdin.write(out.tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg falló al codificar el video")
