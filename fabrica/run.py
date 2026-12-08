"""Nexo Fabrica — produce y sube un video.

Uso:  python -m fabrica.run --canal atlas --formato S|L [--tema-id 5] [--privacidad private] [--sin-subir]
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import traceback

from . import api, audio, youtube
from . import mapa_largo, mapa_short

MARCAS = {"atlas": "ATLAS LATINO", "negocios": "FERNANDO PLAZA", "motivaciones": "NEXO MOTIVACIONES"}
SIN_MAPA = {"motivaciones"}
VELOCIDAD = {"motivaciones": 0.9}   # voz más pausada
PAUSA = {"motivaciones": 0.9}       # silencio entre frases (seg)
PAUSA_SHORT = {"motivaciones": 0.55}  # en Shorts, menos silencio: los Shorts más vistos duran 11 a 51 s
REELS_FACEBOOK = {"motivaciones"}  # sus Shorts también se publican como Reels en Facebook


def preparar_guion_largo(tema, guion, local):
    """Pide a la API los capítulos que falten (cada uno se escribe y verifica por separado)."""
    for n, cap in enumerate(guion["capitulos"]):
        if not cap.get("escenas"):
            if local:
                raise RuntimeError("guion local incompleto")
            print(f"  escribiendo capítulo {n + 1}/{len(guion['capitulos'])}: {cap['titulo']}", flush=True)
            for intento in range(3):
                try:
                    guion["capitulos"][n] = api.llamar("capitulo", tema_id=tema["id"], n=n)["capitulo"]
                    break
                except RuntimeError as ex:
                    print(f"  reintento {intento + 1}: {ex}", flush=True)
                    if intento == 2:
                        raise
    return guion


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--canal", default="atlas")
    ap.add_argument("--formato", default="S")
    ap.add_argument("--tema-id", type=int)
    ap.add_argument("--privacidad", default=os.environ.get("PRIVACIDAD", "private"))
    ap.add_argument("--sin-subir", action="store_true")
    ap.add_argument("--guion-local", help="JSON de guion para pruebas sin API")
    ap.add_argument("--salida", default="salida")
    a = ap.parse_args()
    os.makedirs(a.salida, exist_ok=True)
    largo = a.formato == "L"

    if a.guion_local:
        paquete = {"tema": {"id": 0, "titulo": "prueba"}, "guion": json.load(open(a.guion_local, encoding="utf-8"))}
    else:
        paquete = api.llamar("siguiente", canal=a.canal, formato=a.formato, **({"tema_id": a.tema_id} if a.tema_id else {}))
        if paquete.get("vacio"):
            print(paquete["mensaje"]); return
    tema, guion = paquete["tema"], paquete["guion"]
    print(f"Tema #{tema['id']}: {tema['titulo']}", flush=True)

    try:
        if largo:
            guion = preparar_guion_largo(tema, guion, bool(a.guion_local))
            escenas, inicios = mapa_largo.aplanar(guion)
            previas = mapa_largo.pausas(escenas, inicios)
        else:
            escenas, previas = guion["escenas"], None
        tmp = tempfile.mkdtemp()
        rutas, voz = [], ""
        for i, e in enumerate(escenas):
            r = os.path.join(tmp, f"voz_{i:03d}.mp3")
            voz = api.tts_a_archivo(e["narracion"], r, velocidad=VELOCIDAD.get(a.canal))
            rutas.append(r)
        print(f"Voz: {voz} · {len(rutas)} escenas", flush=True)
        señal, tiempos, dur = audio.narracion(rutas, pausa=(PAUSA.get(a.canal, 0.35) if largo else PAUSA_SHORT.get(a.canal, PAUSA.get(a.canal, 0.35))), previas=previas, final=4.5 if largo else 1.4)
        wav = os.path.join(tmp, "audio.wav")
        audio.mezclar(señal, dur, wav, semilla=tema["id"])

        mudo = os.path.join(tmp, "mudo.mp4")
        marca = MARCAS.get(a.canal, a.canal.upper())
        from . import medios as MED
        lista_medios = MED.preparar(escenas, vertical=not largo, sin_mapa=a.canal in SIN_MAPA, canal=a.canal)
        (mapa_largo.render if largo else mapa_short.render)(guion, tiempos, dur, mudo, marca=marca, medios=lista_medios)
        final = os.path.join(a.salida, f"{a.canal}_{a.formato}_{tema['id']}.mp4")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", mudo, "-i", wav, "-map", "0:v", "-map", "1:a",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", final], check=True)
        print(f"Video: {final} ({dur / 60:.1f} min)", flush=True)

        desc = guion.get("descripcion", "")
        mini = None
        if largo:
            desc = f"{desc}\n\nCapítulos:\n{mapa_largo.capitulos_descripcion(guion, tiempos, inicios)}"
            # Seguro: canales sin verificación por teléfono no aceptan más de 15 min
            if dur > 880:
                k = min(dur / 870, 1.18)
                rapido = final.replace(".mp4", "_r.mp4")
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", final, "-filter_complex",
                                f"[0:v]setpts=PTS/{k:.4f}[v];[0:a]atempo={k:.4f}[a]", "-map", "[v]", "-map", "[a]",
                                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                                "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", rapido], check=True)
                os.replace(rapido, final)

                def _aj(m):
                    seg = int(round((int(m.group(1)) * 60 + int(m.group(2))) / k))
                    return f"{seg // 60}:{seg % 60:02d}"
                desc = re.sub(r"(?m)^(\d+):(\d{2})(?= )", _aj, desc)
                print(f"Acelerado x{k:.3f} para quedar bajo 15 min", flush=True)
            mini = os.path.join(a.salida, f"{a.canal}_{tema['id']}_miniatura.png")
            if a.canal in SIN_MAPA:
                MED.miniatura_banco(guion, guion.get("titulo_miniatura") or guion.get("titulo_youtube") or tema["titulo"], marca, mini,
                                    canal=a.canal, video=final)
            else:
                mapa_largo.miniatura(guion, mini, marca=marca)
        if not largo and a.canal in REELS_FACEBOOK:
            # Deja el video y su texto listos para la tarea que lo publica como Reel en Facebook
            import json as _json
            with open(os.path.join(a.salida, "reel.json"), "w", encoding="utf-8") as f:
                _json.dump({"tema_id": tema["id"], "canal": a.canal, "video": os.path.basename(final),
                            "titulo": guion.get("titulo_youtube") or tema["titulo"], "descripcion": desc,
                            "etiquetas": guion.get("etiquetas") or []}, f, ensure_ascii=False)
        if a.sin_subir or a.guion_local:
            # Modo entrega: deja título, descripción y etiquetas listos para copiar al subir a mano
            with open(os.path.join(a.salida, "descripcion.txt"), "w", encoding="utf-8") as f:
                f.write(f"TÍTULO:\n{guion.get('titulo_youtube') or tema['titulo']}\n\nDESCRIPCIÓN:\n{desc}\n\n"
                        f"ETIQUETAS:\n{', '.join(guion.get('etiquetas') or [])}\n")
            with open(os.path.join(a.salida, "tema_id.txt"), "w") as f:
                f.write(str(tema["id"]))
            print(desc); return

        tok = api.llamar("token", canal=a.canal)
        vid, priv = youtube.subir(final, tok["access_token"], guion.get("titulo_youtube") or tema["titulo"], desc,
                                  guion.get("etiquetas"), privacidad=a.privacidad,
                                  sintetico=a.canal in SIN_MAPA)
        print(f"Subido: https://youtu.be/{vid} ({priv})", flush=True)
        if mini:
            try:
                youtube.miniatura(vid, mini, tok["access_token"])
                print("Miniatura subida")
                if a.canal in SIN_MAPA:  # ya tiene la miniatura diseñada: la renovación no la vuelve a tocar
                    api.banco_accion("marcar_miniatura", video_id=vid, canal=a.canal, titulo=guion.get("titulo_youtube") or tema["titulo"],
                                     texto=guion.get("titulo_miniatura") or "")
            except Exception as ex:  # requiere canal verificado por teléfono
                print(f"Miniatura no subida: {ex}")
        api.llamar("reportar", tema_id=tema["id"], ok=True, video_id=vid, privado=(priv != "public"))
    except Exception as ex:
        traceback.print_exc()
        if not a.guion_local:
            try:
                api.llamar("reportar", tema_id=tema["id"], ok=False, error=f"{type(ex).__name__}: {ex}")
            except Exception:
                pass
        sys.exit(1)


if __name__ == "__main__":
    main()
