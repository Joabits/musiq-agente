# Musiq completo en Docker

Para correr y presentar Musiq en la PC sin abrir cuatro terminales: la web, la API de
predicción, el agente y PostgreSQL quedan en Docker y se abren en **http://localhost**.

```
Navegador ──► http://localhost ──► web (Caddy, puerto 80)
                                    ├─ /api/agente…  ──► agente :8001 ──► Gemini
                                    │                        └─────────► api :8000 (herramienta)
                                    ├─ /api/…        ──► api :8000 ──► PostgreSQL
                                    └─ el resto      ──► la web de React
```

La web y las APIs comparten el mismo origen, así que la web pide `/api/...` a su propio
servidor y no hace falta CORS. Solo se abre el puerto 80; la base, la API y el agente se ven
únicamente dentro de Docker, y no chocan con los servidores de desarrollo (5173, 8000, 8001 y
la base en 5433).

## Qué hace falta

- **Docker Desktop** con al menos 2 GB de memoria para Docker (es lo que trae por defecto). El
  modelo ocupa unos 650 MB al cargarse y todo junto usa unos 800 MB.
- **El modelo entrenado** en `models/model.joblib` y `models/metrics.json`. No está en GitHub
  porque lleva fragmentos de letras.
- **El `.env`** en la raíz, con las claves de PostgreSQL, `JWT_SECRET` y `GEMINI_API_KEY` (ver
  `.env.example`). Es el mismo `.env` del desarrollo.

## Iniciar y detener

| Qué | Cómo |
|---|---|
| La primera vez | Con Docker Desktop abierto, desde la raíz: `docker compose -f docker-compose.completo.yml up -d --build --wait`. Construye las imágenes, levanta todo y espera a que esté sano; después se abre http://localhost. La primera vez tarda varios minutos; las siguientes, unos 30 segundos. |
| Iniciar y detener | En Docker Desktop, en **Containers**, aparece el proyecto **musiq**: el botón de inicio lo levanta y el de detener lo apaga. Las cuentas, el historial y el registro del agente se quedan. Al iniciar, la API tarda unos 20 segundos en cargar el modelo: si la web muestra un error al principio, espera y recarga. |
| Después de cambiar código | El botón no reconstruye: vuelve a correr el comando de la primera vez. |
| Al abrir Docker Desktop | Si Musiq estaba corriendo cuando se cerró Docker, vuelve a arrancar solo (`restart: unless-stopped`). Si se detuvo, se queda detenido. |

Los mismos pasos con comandos, desde la raíz:

```bash
docker compose -f docker-compose.completo.yml up -d --build --wait   # construir e iniciar
docker compose -f docker-compose.completo.yml start                  # iniciar (como el botón)
docker compose -f docker-compose.completo.yml stop                   # detener
docker compose -f docker-compose.completo.yml ps                     # estado
docker compose -f docker-compose.completo.yml logs -f agente         # registro en vivo
docker compose -f docker-compose.completo.yml exec agente tail -n 5 agente/registros/agente.jsonl
```

`down -v` borra los contenedores **y** los volúmenes: la base de datos (cuentas e historial) y el
registro del agente.

## Comprobar que anda

- La web: http://localhost (el Asistente está en http://localhost/asistente)
- La API de predicción: http://localhost/api/health
- El agente, su herramienta, la llave y los límites: http://localhost/api/agente/salud
- Documentación Swagger: http://localhost/api/docs y http://localhost/api/agente/docs

## Detalles

- **Puerto ocupado.** Si otro programa usa el 80, pon `PUERTO_WEB=8080` en el `.env` y abre
  http://localhost:8080.
- **Micrófono.** `http://localhost` cuenta como sitio seguro, así que dictar funciona sin
  certificado. Desde otra computadora de la red (por la IP) el navegador lo bloquea.
- **Llave de Gemini.** Solo la recibe el contenedor del agente y nunca entra a una imagen:
  `.dockerignore` deja fuera todos los `.env`.
- **Límite de mensajes** (`agente/limite.py`): 10 por minuto desde la misma IP y 500 al día en
  total (`AGENTE_LIMITE_MINUTO` y `AGENTE_LIMITE_DIA`). Al pasarse, la API responde 429 y la web
  dice cuánto esperar. Para la presentación sobra; con 0 se apaga.

## Archivos

| Archivo | Qué hace |
|---|---|
| [docker-compose.completo.yml](../docker-compose.completo.yml) | Los cuatro servicios, sus variables, los volúmenes y el orden de arranque: la base sana, luego la API sana, luego el agente. |
| [Dockerfile](../Dockerfile) | Dos imágenes de Python: `api` (modelo, spaCy, cuentas) y `agente` (solo FastAPI, httpx y el SDK de Gemini, con las versiones de `requirements.txt`). |
| [docker/web.Dockerfile](../docker/web.Dockerfile) | Construye la web con Node y la sirve con Caddy. |
| [docker/Caddyfile](../docker/Caddyfile) | Reparte las rutas y sirve la web con `try_files`, para que las rutas de React funcionen al recargar. |
| [.dockerignore](../.dockerignore) | Deja fuera secretos, entornos locales, datos y el modelo. |

El `docker-compose.yml` de siempre sigue siendo el de desarrollo: solo levanta PostgreSQL en el
puerto 5433.
