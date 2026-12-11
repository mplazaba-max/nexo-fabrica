"""Videos y fotos de stock (Pixabay, licencia libre sin atribución) para mezclar con los mapas.

La API central busca en Pixabay (la clave queda en el servidor); aquí se descargan los archivos
y se convierten en cuadros del tamaño del video.
"""
import hashlib
import math
import os
import re
import subprocess

import numpy as np
import requests
from PIL import Image, ImageDraw, ImageFilter

from . import api

CACHE = os.path.expanduser("~/.cache/nexo-fabrica/medios")


RELLENO = ["jesus christ", "cross sunset", "bible reading candle", "praying hands bible", "shepherd with sheep",
           "jerusalem old city", "church cross light", "jesus praying", "light through clouds", "sea of galilee"]

# Canales con banco de imágenes propias (Google Flow) en Supabase: tabla fabrica_banco
CANALES_BANCO = {"motivaciones"}
# Canales con mapas que mezclan imágenes propias (próceres, escenas históricas hechas en Flow) cuando la narración las nombra
CANALES_BANCO_MIXTO = {"atlas"}


def _sin_tildes(t):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", t or "") if unicodedata.category(c) != "Mn")


def _del_banco(q, vertical, usados, canal, min_score=1):
    """Imagen propia del banco (Google Flow) que calce con la búsqueda; None si no hay."""
    q = _sin_tildes(q)
    try:
        r = api.banco(canal=canal, buscar=q, vertical=vertical, excluir=sorted(usados))
    except Exception as ex:
        print(f"Banco no disponible: {ex}", flush=True)
        return None
    for m in r.get("resultados", []):
        if m["url"] in usados or m.get("score", 1) < min_score:
            continue
        ruta = os.path.join(CACHE, hashlib.md5(m["url"].encode()).hexdigest() + ".jpg")
        try:
            if not os.path.exists(ruta):
                d = requests.get(m["url"], timeout=120)
                d.raise_for_status()
                with open(ruta, "wb") as f:
                    f.write(d.content)
            usados.add(m["url"])
            return (ruta, "foto")
        except Exception as ex:
            print(f"Banco: no se pudo bajar {m['url']}: {ex}", flush=True)
    return None


def preparar(escenas, vertical=True, sin_mapa=False, canal=None):
    """Para cada escena con "visual" de stock, busca y descarga el medio. Devuelve lista paralela (ruta, tipo) o None.
    sin_mapa=True (canales sin mapas, ej. motivaciones): toda escena queda con imagen; si falta, se usa un paisaje sereno.
    Si el canal tiene banco propio (imágenes de Jesús hechas en Google Flow), se usan primero; Pixabay queda de respaldo."""
    os.makedirs(CACHE, exist_ok=True)
    usados, salida = set(), []
    banco_n = 0
    for e in escenas:
        v0 = e.get("visual") or {}
        q0 = (v0.get("buscar") or "").strip() if isinstance(v0, dict) else ""
        if canal in CANALES_BANCO:
            propio = _del_banco(q0 or RELLENO[len(salida) % len(RELLENO)], vertical, usados, canal)
            if propio:
                salida.append(propio)
                banco_n += 1
                continue
        if canal in CANALES_BANCO_MIXTO:
            # Mezcla: imagen propia si la escena la pide o si la narración nombra a un personaje/escena del banco,
            # sin dos imágenes seguidas y sin pasar del 45% de las escenas (el mapa sigue siendo protagonista)
            prev_img = bool(salida) and salida[-1] is not None
            if not prev_img and banco_n < 0.45 * len(escenas):
                texto = f"{q0} {e.get('narracion', '')} {e.get('destacado') or ''}"
                propio = _del_banco(texto, vertical, usados, canal, min_score=3)
                if propio:
                    salida.append(propio)
                    banco_n += 1
                    continue
        v = e.get("visual") or {}
        q = (v.get("buscar") or "").strip() if isinstance(v, dict) else ""
        if not q and sin_mapa:
            q = RELLENO[len(salida) % len(RELLENO)]
            v = {"buscar": q, "tipo": "video"}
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
    if sin_mapa:  # sin mapa de respaldo: repetir el medio más cercano
        validos = [x for x in salida if x]
        for i, x in enumerate(salida):
            if not x and validos:
                salida[i] = next((salida[j] for j in range(i - 1, -1, -1) if salida[j]), validos[0])
    n = sum(1 for s in salida if s)
    print(f"Medios: {n}/{len(escenas)} escenas ({banco_n} del banco propio)", flush=True)
    return salida


def miniatura_de_video(video, titulo, marca, ruta):
    """Miniatura 1280x720 a partir de un cuadro del video (canales sin mapa)."""
    from .fuentes import mont
    tmp = ruta + ".frame.jpg"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "20", "-i", video, "-frames:v", "1", "-vf", "scale=1280:720", tmp], check=True)
    img = Image.open(tmp).convert("RGBA").filter(ImageFilter.GaussianBlur(1.2))
    capa = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(capa)
    for y in range(720):
        d.line([(0, y), (1280, y)], fill=(8, 10, 20, int(200 * max(0, (y - 250) / 470))))
    img.alpha_composite(capa)
    d = ImageDraw.Draw(img)
    palabras = titulo.upper().split()
    for tam in (92, 80, 70, 62, 54):
        F = mont(tam, "Black")
        lineas, act = [], ""
        for w in palabras:
            if act and d.textlength(f"{act} {w}", font=F) > 1160:
                lineas.append(act); act = w
            else:
                act = f"{act} {w}".strip()
        lineas.append(act)
        if len(lineas) <= 3:
            break
    paso = int(tam * 1.1)
    y = 680 - paso * len(lineas)
    for ln in lineas:
        d.text((60, y), ln, font=F, fill=(255, 226, 140), stroke_width=4, stroke_fill=(10, 10, 20))
        y += paso
    d.text((60, 40), marca, font=mont(34, "Bold"), fill=(255, 255, 255))
    img.convert("RGB").save(ruta, quality=92)
    os.remove(tmp)


def cara(img):
    """Centro (x, y) del rostro más grande de la imagen, o None. OpenCV (Haar), rápido y sin internet."""
    try:
        import cv2
        g = np.asarray(img.convert("L"))
        k = 1100 / max(g.shape)
        peq = cv2.equalizeHist(cv2.resize(g, (int(g.shape[1] * k), int(g.shape[0] * k))))
        det = cv2.CascadeClassifier(os.path.join(os.path.dirname(__file__), "modelos", "haarcascade_frontalface_default.xml"))
        caras = det.detectMultiScale(peq, scaleFactor=1.08, minNeighbors=4, minSize=(28, 28))
        if len(caras) == 0:
            return None
        x, y, w, h = max(caras, key=lambda c: c[2] * c[3])
        return ((x + w / 2) / k, (y + h / 2) / k)
    except Exception as ex:
        print(f"Detector de rostros no disponible ({ex})", flush=True)
        return None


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
            # Si hay un rostro, el encuadre lo deja en la franja central libre (los textos van arriba y abajo)
            self.cara = cara(self.foto)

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
        if self.cara:
            fx, fy = self.cara
            # cara en el 46% de la altura (vertical) / 42% (horizontal), centrada a lo ancho, sin salirse de la foto
            obj = 0.46 if H > W else 0.42
            cx = min(max(fx, cw / 2), f.width - cw / 2)
            cy = min(max(fy + (0.5 - obj) * ch, ch / 2), f.height - ch / 2)
        else:
            cx, cy = f.width / 2 + (u - 0.5) * (f.width - cw) * 0.5, f.height / 2
        caja = (cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2)
        img = f.resize((W, H), Image.BILINEAR, box=caja)
        if not self.cara and H > W:
            # Sin rostro detectado (pinturas, cuerpo entero): bajar la imagen para que la cabeza no quede bajo el título;
            # arriba, la misma imagen difuminada y oscurecida
            off = int(H * 0.15)
            fondo = img.resize((W // 8, H // 8)).filter(ImageFilter.GaussianBlur(3)).resize((W, H))
            fondo = Image.eval(fondo, lambda v: int(v * 0.55))
            mascara = Image.new("L", (W, H), 255)
            dm = ImageDraw.Draw(mascara)
            for yy in range(90):  # borde superior suave, sin línea dura
                dm.line([(0, yy), (W, yy)], fill=int(255 * yy / 90))
            fondo.paste(img, (0, off), mascara)
            img = fondo
        return img.convert("RGBA")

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
    # La Reina-Valera 1909 escribe "á" y "ó" sueltas (ortografía antigua): en pantalla se ven como error
    texto = " ".join(re.sub(r"[^\w\sáéíóúüñÁÉÍÓÚÜÑ.,;:¡!¿?«»\"'()\-–—]", "", texto).split())  # sin emojis
    texto = re.sub(r"\b([ÁÓ])\b", lambda m: {"Á": "A", "Ó": "O"}[m.group(1)], texto.upper())[:40]
    while d.textlength(texto, font=F) > W - 160 and F.size > 34:
        F = mont(F.size - 4, "Black")
    tw = d.textlength(texto, font=F)
    sube = 20 * (1 - alfa)
    A = int(255 * alfa)
    d.rounded_rectangle([W / 2 - tw / 2 - 36, y - 18 + sube, W / 2 + tw / 2 + 36, y + F.size + 26 + sube], radius=26,
                        fill=(255, 216, 110, A))
    d.text((W / 2 - tw / 2, y + sube), texto, font=F, fill=(20, 25, 40, A))


def miniatura_banco(guion, titulo, marca, ruta, canal="motivaciones", video=None):
    """Miniatura 1280x720 diseñada: imagen propia del banco (Jesús de Flow) a la derecha, texto enorme de 2 a 4
    palabras a la izquierda, con contraste alto. Si el banco no responde, usa un cuadro del video."""
    from .fuentes import mont
    W, H = 1280, 720
    q = (guion.get("visual_miniatura") or "jesus portrait compassion eyes")
    img = None
    try:
        r = api.banco(canal=canal, buscar=q, vertical=False)
        for m in r.get("resultados", [])[:3]:
            d = requests.get(m["url"], timeout=60)
            if d.ok:
                import io
                img = Image.open(io.BytesIO(d.content)).convert("RGB")
                break
    except Exception as ex:
        print(f"Miniatura: banco no disponible ({ex})", flush=True)
    if img is None:
        if not video:
            return
        return miniatura_de_video(video, titulo, marca, ruta)

    # Encaje: la imagen ocupa todo; el sujeto (que en el banco suele estar al centro) se corre a la derecha
    s = max(W * 1.3 / img.width, H / img.height)
    img = img.resize((int(img.width * s) + 1, int(img.height * s) + 1), Image.LANCZOS)
    x0 = max(0, (img.width - W) // 2 - int(W * 0.26))
    y0 = int((img.height - H) * 0.22)  # las caras del banco están en el tercio superior
    base = img.crop((x0, y0, x0 + W, y0 + H)).convert("RGBA")
    # Contraste y calidez para que resalte en el feed
    from PIL import ImageEnhance
    base = ImageEnhance.Contrast(ImageEnhance.Color(base.convert("RGB")).enhance(1.15)).enhance(1.12).convert("RGBA")
    # Degradado oscuro a la izquierda para el texto
    capa = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(capa)
    for x in range(W):
        a = int(235 * max(0.0, 1 - x / (W * 0.62)) ** 1.25)
        d.line([(x, 0), (x, H)], fill=(8, 6, 14, a))
    base.alpha_composite(capa)

    d = ImageDraw.Draw(base)
    palabras = (titulo or "").upper().replace(":", "").split()
    # hasta 3 líneas, la última en dorado
    for tam in (140, 124, 110, 96, 84, 72, 62, 54):
        F = mont(tam, "Black")
        lineas, act = [], ""
        for w in palabras:
            if act and d.textlength(f"{act} {w}", font=F) > W * 0.56:
                lineas.append(act); act = w
            else:
                act = f"{act} {w}".strip()
        lineas.append(act)
        if len(lineas) <= 3 and all(d.textlength(l, font=F) <= W * 0.58 for l in lineas):
            break
    paso = int(tam * 1.02)
    y = (H - paso * len(lineas)) // 2 + 10
    for i, ln in enumerate(lineas):
        color = (255, 214, 92) if i == len(lineas) - 1 else (255, 255, 255)
        d.text((56, y), ln, font=F, fill=color, stroke_width=7, stroke_fill=(10, 8, 18))
        y += paso
    # Barra de acento y marca
    d.rounded_rectangle([56, y + 14, 56 + 190, y + 28], radius=7, fill=(255, 214, 92))
    fm = mont(30, "Bold")
    d.text((56, 40), marca, font=fm, fill=(255, 255, 255), stroke_width=3, stroke_fill=(10, 8, 18))
    base.convert("RGB").save(ruta, quality=92)
