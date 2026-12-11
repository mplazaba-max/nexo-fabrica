"""Vista previa del estilo de mapas (sin voz): renderiza 2 Shorts de muestra y guarda cuadros PNG en vistas/."""
import os, subprocess
from fabrica import mapa_short
os.makedirs("vistas", exist_ok=True)
G = [
 {'titulo_pantalla': 'EL MÁS FUERTE: 9,5', 'escenas': [{'narracion': 'El terremoto más fuerte jamás medido no fue en Japón: fue en Chile.', 'caja': [-82, -46, -58, -14], 'resaltar': [{'pais': 'CHL'}], 'color': 'rojo', 'destacado': '9,5 GRADOS', 'etiquetas': [{'texto': 'Valdivia', 'lon': -73.24, 'lat': -39.82}]}]},
 {'titulo_pantalla': 'ECUADOR: 4 MUNDOS EN UN PAÍS', 'escenas': [{'narracion': 'Ecuador cabe cuatro veces en Perú, pero tiene costa, Andes, Amazonía y Galápagos.', 'caja': [-82, -6, -74, 3], 'resaltar': [{'pais': 'ECU'}], 'color': 'oro', 'destacado': '4 MUNDOS', 'etiquetas': [{'texto': 'Quito', 'lon': -78.5, 'lat': -0.22}, {'texto': 'Guayaquil', 'lon': -79.9, 'lat': -2.19}]}]},
]
for k, g in enumerate(G):
    mp4 = f"/tmp/v{k}.mp4"
    mapa_short.render(g, [(0.3, 1.8)], 2.0, mp4)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", "1.5", "-i", mp4, "-frames:v", "1", "-vf", "scale=540:-1", f"vistas/short_{k}.png"], check=True)
print("listo")
