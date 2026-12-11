"""Vista previa del estilo (sin voz): cuadros PNG en la rama vistas."""
import os, subprocess, requests
from fabrica import mapa_short, medios as M
from PIL import Image
os.makedirs("vistas", exist_ok=True)
fotos = {"bolivar": "https://mgznfdccbhamwbosetmp.supabase.co/storage/v1/object/public/fabrica-banco/atlas/vertical/bolivar-1796880657115-d56c80f3.webp",
         "manuela": "https://mgznfdccbhamwbosetmp.supabase.co/storage/v1/object/public/fabrica-banco/atlas/vertical/manuela-1796880725838-bff08018.webp"}
for k, (n, u) in enumerate(fotos.items()):
    ruta = f"/tmp/{n}.webp"; open(ruta, "wb").write(requests.get(u, timeout=60).content)
    print(n, "cara:", M.cara(Image.open(ruta).convert("RGB")))
    g = {"titulo_pantalla": "¿POR QUÉ BOLIVIA SE LLAMA ASÍ?", "escenas": [{"narracion": "Este hombre liberó cinco países y uno lleva su nombre.", "caja": [-80, -25, -55, 12], "resaltar": [{"pais": "BOL"}], "destacado": "5 PAÍSES LIBRES"}]}
    mp4 = f"/tmp/f{k}.mp4"
    mapa_short.render(g, [(0.3, 1.8)], 2.0, mp4, medios=[(ruta, "foto")])
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", "1.5", "-i", mp4, "-frames:v", "1", "-vf", "scale=540:-1", f"vistas/foto_{k}.png"], check=True)
print("listo")
