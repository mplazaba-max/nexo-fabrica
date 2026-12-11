"""Motor de mapas animados (vertical para Shorts, horizontal para videos largos)."""
import math
import subprocess

import cairo
import numpy as np
from PIL import Image, ImageDraw

from . import datos
from .fuentes import mont

PALETA = {
    "oro": (0.98, 0.78, 0.30), "coral": (0.96, 0.50, 0.38), "verde": (0.30, 0.78, 0.45),
    "azul": (0.35, 0.68, 0.98), "morado": (0.68, 0.52, 0.95), "rojo": (0.92, 0.33, 0.33),
}
BASE = (0.13, 0.17, 0.25)

VERTICAL = dict(W=1080, H=1920, FPS=30, top=285, bot=1420, wfrac=0.92, cap_y=1540, cap_tam=74, cap_maxw=940,
                cap_lh=88, cap_fondo=False, orient="v", et_tam=34)
HORIZONTAL = dict(W=1920, H=1080, FPS=25, top=0, bot=1080, wfrac=0.80, cap_y=955, cap_tam=50, cap_maxw=1500,
                  cap_lh=62, cap_fondo=True, orient="h", et_tam=30)


def ease(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def lerp(a, b, k):
    return tuple(a[i] + (b[i] - a[i]) * k for i in range(len(a)))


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


def trozos(texto, ini, fin, max_pal=5):
    out, cur = [], []
    for p in texto.split():
        cur.append(p)
        if len(cur) >= max_pal - 1 and (p[-1] in ",.;:?!" or len(cur) >= max_pal):
            out.append(" ".join(cur)); cur = []
    if cur:
        out.append(" ".join(cur))
    tot = sum(len(x) for x in out) or 1
    t, res = ini, []
    for x in out:
        dt = (fin - ini) * len(x) / tot
        res.append((x, t, t + dt)); t += dt
    return res


class Mapa:
    def __init__(self, escenas, L):
        self.L = L
        self.W, self.H = L["W"], L["H"]
        self.map_h = L["bot"] - L["top"]
        self.map_cy = (L["top"] + L["bot"]) / 2
        self.P = datos.paises()
        cods = {r.get("pais") for e in escenas for r in (e.get("resaltar") or []) if r.get("provincia")}
        self.PR = datos.provincias({c for c in cods if c})
        self.TODOS = list(self.P.values())

    def ajustar(self, c):
        x0, y0, x1, y1 = map(float, c)
        w, h = max(x1 - x0, 1.5) * 1.15, max(y1 - y0, 1.5) * 1.15
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        ratio = self.map_h / (self.W * self.L["wfrac"])
        if h / w < ratio:
            h = w * ratio
        else:
            w = h / ratio
        return (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)

    def areas(self, e):
        out = []
        for r in e.get("resaltar") or []:
            a = self.PR.get((r.get("pais"), datos.normalizar(r["provincia"]))) if r.get("provincia") else self.P.get(r.get("pais"))
            if a:
                out.append(a)
        return out

    def dibujar(self, caja, capas, extras=None, t=0.0):
        """caja: vista actual. capas: [(areas, color_rgb, alfa)]. extras: dict(etiquetas, marcador, linea, linea_texto, alfa).
        Devuelve (imagen RGBA, funcion proyeccion)."""
        W, H, L = self.W, self.H, self.L
        x0, y0, x1, y1 = caja
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        sc = (W * L["wfrac"]) / (x1 - x0)
        Pj = lambda lon, lat: (W / 2 + (lon - cx) * sc, self.map_cy - (lat - cy) * sc)
        izq = cx - (W / 2) / sc; der = cx + (W / 2) / sc
        arr = cy + (self.map_cy - L["top"]) / sc; aba = cy - (L["bot"] - self.map_cy) / sc
        vis = (izq - 3, aba - 3, der + 3, arr + 3)
        paso = 1 if sc > 60 else (2 if sc > 20 else 4)

        rel = datos.relieve()
        if rel is not None:
            # Fondo tipo satélite: relieve sombreado de Natural Earth (misma proyección lon/lat que el mapa), a pantalla completa
            ppd = rel.width / 360.0
            lon_a = cx - (W / 2) / sc; lon_b = cx + (W / 2) / sc
            lat_a = cy + self.map_cy / sc; lat_b = cy - (H - self.map_cy) / sc
            box = ((lon_a + 180) * ppd, (90 - lat_a) * ppd, (lon_b + 180) * ppd, (90 - lat_b) * ppd)
            # recorte dentro de la imagen; lo que caiga fuera del mundo queda color océano
            cb = (max(0.0, box[0]), max(0.0, box[1]), min(float(rel.width), box[2]), min(float(rel.height), box[3]))
            fondo = Image.new("RGB", (W, H), (70, 96, 120))
            if cb[2] > cb[0] + 1 and cb[3] > cb[1] + 1:
                fx = W / (box[2] - box[0]); fy = H / (box[3] - box[1])
                dx0, dy0 = int(round((cb[0] - box[0]) * fx)), int(round((cb[1] - box[1]) * fy))
                dw, dh = max(1, int(round((cb[2] - cb[0]) * fx))), max(1, int(round((cb[3] - cb[1]) * fy)))
                fondo.paste(rel.resize((dw, dh), Image.BILINEAR, box=cb), (dx0, dy0))
            fondo = Image.eval(fondo, lambda v: int(v * 0.82))
            arr = np.dstack([np.asarray(fondo)[:, :, ::-1], np.full((H, W), 255, np.uint8)]).copy()
            surf = cairo.ImageSurface.create_for_data(memoryview(arr), cairo.FORMAT_ARGB32, W, H)
            self._arr_ref = arr
        else:
            surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        cr = cairo.Context(surf)
        if rel is None:
            g = cairo.LinearGradient(0, 0, 0, H); g.add_color_stop_rgb(0, 0.03, 0.06, 0.13); g.add_color_stop_rgb(1, 0.05, 0.12, 0.22)
            cr.set_source(g); cr.paint()
        cr.save()
        if rel is None:
            cr.rectangle(0, L["top"], W, self.map_h); cr.clip()
        grid = 10 if sc < 40 else (5 if sc < 120 else 1)
        cr.set_source_rgba(0.5, 0.7, 1, 0.08); cr.set_line_width(1)
        for lon in range(int(vis[0] // grid * grid), int(vis[2]) + grid, grid):
            X, _ = Pj(lon, 0); cr.move_to(X, L["top"]); cr.line_to(X, L["bot"])
        for lat in range(int(vis[1] // grid * grid), int(vis[3]) + grid, grid):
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

        for an in self.TODOS:
            trazar(an)
        if rel is None:
            cr.set_source_rgb(*BASE); cr.fill_preserve(); cr.set_source_rgba(0.45, 0.55, 0.7, 0.55); cr.set_line_width(1.2); cr.stroke()
        else:  # sobre el relieve solo las fronteras, finas y claras
            cr.set_source_rgba(1, 1, 1, 0.55); cr.set_line_width(1.6); cr.stroke()
        for areas_, col, alfa in capas:
            if alfa <= 0.01:
                continue
            for an in areas_:
                trazar(an)
                if rel is None:
                    cr.set_source_rgba(*col, 0.92 * alfa); cr.fill_preserve()
                    cr.set_source_rgba(0.04, 0.07, 0.13, 0.8 * alfa); cr.set_line_width(1.4); cr.stroke()
                else:  # resaltado translúcido con borde brillante (se ve el relieve debajo)
                    cr.set_source_rgba(*col, 0.55 * alfa); cr.fill_preserve()
                    cr.set_source_rgba(*col, 0.35 * alfa); cr.set_line_width(14); cr.stroke_preserve()
                    cr.set_source_rgba(1, 1, 1, 0.95 * alfa); cr.set_line_width(3.2); cr.stroke()
        ex = extras or {}
        ae = ex.get("alfa", 1.0)
        ln = ex.get("linea")
        if ln and len(ln) >= 2:
            try:
                cr.set_source_rgba(1, 0.85, 0.4, 0.9 * ae); cr.set_line_width(4); cr.set_dash([16, 10])
                for j, (lo, la) in enumerate(ln):
                    X, Y = Pj(float(lo), float(la)); (cr.move_to if j == 0 else cr.line_to)(X, Y)
                cr.stroke(); cr.set_dash([])
            except (TypeError, ValueError):
                pass
        cr.restore()
        buf = np.ndarray((H, W, 4), np.uint8, surf.get_data())
        img = Image.fromarray(buf[:, :, [2, 1, 0]].copy()).convert("RGBA")
        d = ImageDraw.Draw(img)
        A = int(255 * ae)
        F_ET = mont(L["et_tam"], "Bold")

        def etiqueta(texto, lon, lat, fuente, punto=True, caja_fondo=False):
            X, Y = Pj(float(lon), float(lat))
            if not (30 < X < W - 30 and L["top"] + 20 < Y < L["bot"] - 20):
                return
            if punto:
                d.ellipse([X - 9, Y - 9, X + 9, Y + 9], fill=(255, 255, 255, A), outline=(20, 25, 40, A), width=3)
            tw = d.textlength(texto, font=fuente)
            tx = min(max(X + 18, 20), W - tw - 20)
            if caja_fondo:
                d.rounded_rectangle([tx - 12, Y - 26, tx + tw + 12, Y + 20], radius=14, fill=(15, 18, 30, int(A * 0.85)))
            d.text((tx + 2, Y - 20), texto, font=fuente, fill=(0, 0, 0, int(A * 0.6)))
            d.text((tx, Y - 22), texto, font=fuente, fill=(255, 255, 255, A))

        for et in (ex.get("etiquetas") or [])[:4]:
            try:
                etiqueta(str(et["texto"])[:28], et["lon"], et["lat"], F_ET)
            except (KeyError, TypeError, ValueError):
                pass
        mk = ex.get("marcador")
        if mk:
            try:
                X, Y = Pj(float(mk["lon"]), float(mk["lat"]))
                s_ = 26
                d.polygon([(X, Y - s_ * 1.4), (X - s_, Y + s_ * 0.4), (X + s_, Y + s_ * 0.4)], fill=(255, 255, 255, A), outline=(30, 30, 40))
                etiqueta(str(mk["texto"])[:30], mk["lon"], mk["lat"], mont(L["et_tam"] - 2, "Bold"), punto=False, caja_fondo=True)
            except (KeyError, TypeError, ValueError):
                pass
        if ln and ex.get("linea_texto"):
            try:
                etiqueta(str(ex["linea_texto"])[:30], ln[0][0], ln[0][1], mont(24, "Medium"), punto=False)
            except (TypeError, ValueError, IndexError):
                pass
        return img, d


def animar(escenas, tiempos, duracion, salida, L, dibujar_encima, medios=None):
    """Genera el video: cámara entre escenas + resaltados. dibujar_encima(img, d, t, i) agrega textos propios.
    medios: lista paralela a escenas con (ruta, tipo) de stock o None (la escena usa el mapa)."""
    from . import medios as MED
    medios = medios or [None] * len(escenas)
    fuentes = {}
    previo = {"img": None, "i": -1, "ultimo": None}
    M = Mapa(escenas, L)
    AREAS = [M.areas(e) for e in escenas]
    COLS = [PALETA.get(e.get("color"), PALETA["oro"]) for e in escenas]
    CAJAS = [M.ajustar(e["caja"]) for e in escenas]
    idx = lambda t: max([i for i, (a, _) in enumerate(tiempos) if t >= a - 0.25] or [0])

    def camara(t):
        i = idx(t)
        if i == 0:
            return CAJAS[0]
        return lerp(CAJAS[i - 1], CAJAS[i], ease((t - (tiempos[i][0] - 0.35)) / 1.3))

    W, H, FPS = L["W"], L["H"], L["FPS"]
    proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                             "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
                             "-pix_fmt", "yuv420p", salida], stdin=subprocess.PIPE)
    for f in range(int(duracion * FPS)):
        t = f / FPS
        i = idx(t)
        pulso = 0.5 + 0.5 * math.sin(t * 4)
        capas = []
        if i > 0:
            capas.append((AREAS[i - 1], COLS[i - 1], 1 - ease((t - tiempos[i][0] + 0.25) / 0.7)))
        capas.append((AREAS[i], lerp(COLS[i], (1, 1, 1), 0.10 * pulso), ease((t - tiempos[i][0] + 0.25) / 0.7)))
        e = escenas[i]
        a0, b0 = tiempos[i]
        if medios[i]:
            if i not in fuentes:
                fuentes[i] = MED.Fuente(medios[i][0], medios[i][1], W, H, FPS)
            u = min(max((t - a0) / max(b0 - a0, 0.1), 0), 1)
            img = fuentes[i].cuadro(u)
            img.alpha_composite(MED.velo(W, H))
            d = ImageDraw.Draw(img)
        else:
            img, d = M.dibujar(camara(t), capas, dict(etiquetas=e.get("etiquetas"), marcador=e.get("marcador"), linea=e.get("linea"),
                                                      linea_texto=e.get("linea_texto"), alfa=ease((t - a0) / 0.6)), t)
        if e.get("destacado"):
            # Sobre mapas va arriba; sobre imágenes (rostro de Jesús, personas) va abajo, encima de los subtítulos,
            # para no tapar nunca la cara
            y_dest = (H * (0.69 if H > W else 0.70)) if medios[i] else (H * (0.205 if H > W else 0.24))
            MED.destacado(img, str(e["destacado"]), W, H, ease((t - a0 - 0.3) / 0.5), int(y_dest))
            d = ImageDraw.Draw(img)
        # fundido al cambiar entre mapa e imagen
        if previo["i"] != i:
            if previo["i"] >= 0 and (medios[i] or medios[previo["i"]]):
                previo["img"] = previo["ultimo"]
            else:
                previo["img"] = None
            if previo["i"] in fuentes and previo["i"] != i:
                fuentes.pop(previo["i"]).cerrar()
            previo["i"] = i
        if previo["img"] is not None:
            k = ease((t - (a0 - 0.25)) / 0.45)
            if k < 1:
                img = Image.blend(previo["img"], img, k)
                d = ImageDraw.Draw(img)
        previo["ultimo"] = img.copy()
        dibujar_encima(img, d, t, i)
        fa = min(1.0, t / 0.4, (duracion - t) / 0.6)
        out = img.convert("RGB")
        if fa < 1:
            out = Image.eval(out, lambda v: int(v * max(fa, 0)))
        proc.stdin.write(out.tobytes())
    proc.stdin.close()
    for fu in fuentes.values():
        fu.cerrar()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg falló al codificar el video")


def subtitulos(img, t, caps, L, dm):
    W, H = L["W"], L["H"]
    F = mont(L["cap_tam"])
    for (txt, a0, b0) in caps:
        if a0 - 0.05 <= t <= b0 + 0.05:
            al = ease((t - a0) / 0.15)
            lines = wrap(txt, F, L["cap_maxw"], dm); lh = L["cap_lh"]
            top = L["cap_y"] - lh * len(lines) / 2 + 14 * (1 - al)
            lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); dl = ImageDraw.Draw(lay)
            if L["cap_fondo"]:
                anchos = [dl.textlength(l_, font=F) for l_ in lines]
                mw = max(anchos) if anchos else 0
                dl.rounded_rectangle([W / 2 - mw / 2 - 28, top - 14, W / 2 + mw / 2 + 28, top + lh * len(lines) + 6], radius=18,
                                     fill=(8, 12, 24, int(170 * al)))
            for k, l_ in enumerate(lines):
                xx = W / 2 - dl.textlength(l_, font=F) / 2
                dl.text((xx + 3, top + k * lh + 4), l_, font=F, fill=(0, 0, 0, int(200 * al)))
                dl.text((xx, top + k * lh), l_, font=F, fill=(255, 255, 255, int(255 * al)),
                        stroke_width=0 if L["cap_fondo"] else 6, stroke_fill=(5, 6, 12, int(255 * al)))
            img.alpha_composite(lay)
