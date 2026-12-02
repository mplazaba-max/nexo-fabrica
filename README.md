# Nexo Fabrica

Fábrica automática de videos para los canales de YouTube de INNOVA SERVICES (Atlas Latino, Nexo Motivaciones…).

**Cómo funciona**
1. La API central (Supabase `fabrica-api`) elige el siguiente tema de la cola, escribe el guion con IA y lo verifica.
2. Este repositorio (GitHub Actions) genera la voz, dibuja el mapa animado, arma el video y lo sube a YouTube.
3. El resultado se registra en la base de datos y se avisa por Telegram.

**Archivos**
- `fabrica/run.py` — orquestador (`python -m fabrica.run --canal atlas --formato S`)
- `fabrica/mapa_short.py` — receta visual de Shorts con mapas (Atlas Latino)
- `fabrica/audio.py` — narración + música de fondo generada (sin derechos de autor)
- `fabrica/youtube.py` — subida a YouTube
- `.github/workflows/` — horarios de publicación

Las claves no están en este código: viven cifradas en Supabase y en los *secrets* de GitHub.
Mapas: Natural Earth (dominio público). Tipografía: Montserrat (OFL).
