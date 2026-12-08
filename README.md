# Musiq

Identificador de canciones por letra: escribe o canta un fragmento de una canción en
español y el sistema dice cómo se llama y quién la canta.

Proyecto integrador de **Tópicos y Programación Avanzada**. La tarea es una
clasificación de texto supervisada multiclase: cada canción del catálogo es una clase.
El fragmento pasa por un pipeline de NLP (limpieza, normalización, stop words,
stemming o lematización, n-gramas y TF-IDF) y lo clasifica un modelo KNN o Naive Bayes.

## Agente de IA (parcial final, individual)

Este repositorio es la versión individual de Daniel (Joabits) para el parcial final: le suma a
Musiq un **agente de IA** que se usa desde la página **Asistente** de la web. La persona escribe
como habla («hay una canción que dice… y creo que era de…») y el agente decide qué hacer: separa
la letra, llama al modelo Naive Bayes del primer parcial como herramienta, revisa el resultado y
responde con la canción y enlaces de búsqueda en YouTube y Spotify, o pide otra línea.

- **Versión base:** repositorio del equipo
  [Clasificador-Musica-y-letra/identificador-canciones](https://github.com/Clasificador-Musica-y-letra/identificador-canciones),
  etiqueta `entrega-final` (commit `cb91055`). Todo lo anterior a esa etiqueta es trabajo del
  equipo; lo posterior es del agente.
- **Patrones:** Router y especialistas + Prompt chaining, sobre Tool use.
- **Modelo de lenguaje:** Gemini (API de Google AI Studio).
- **Código:** [agente/](agente/) (servicio en el puerto 8001) y
  [frontend/src/pages/Asistente.jsx](frontend/src/pages/Asistente.jsx).
- **Informe técnico:** [docs/informe_agente_ia.pdf](docs/informe_agente_ia.pdf) (con carátula;
  también en [Word](docs/informe_agente_ia.docx)) y su versión en Markdown,
  [docs/informe_agente.md](docs/informe_agente.md), con los diagramas del flujo, los patrones y
  la matriz de pruebas.
- **Pruebas y evidencias:** [docs/matriz_pruebas.md](docs/matriz_pruebas.md) (7 casos en vivo
  con su registro de ejecución) y [docs/evaluacion_enrutador.md](docs/evaluacion_enrutador.md).
- **Todo en Docker:** un comando levanta la web, las dos APIs y la base en http://localhost
  ([docs/docker.md](docs/docker.md)).

## Arquitectura

```
Entrenamiento:  dataset de Genius y LRCLIB → python -m src.pipeline → models/model.joblib
Uso:            navegador → frontend (React + Vite) → API (FastAPI) → model.joblib
                                                               └→ PostgreSQL (historial)
Agente:         página Asistente → API del agente (8001) → Gemini (enrutar, extraer, decidir)
                                                        └→ API del primer parcial (8000) como herramienta
```

El backend carga el pipeline guardado y nunca reimplementa el preprocesamiento:
el entrenamiento y la API ejecutan exactamente el mismo código.

## Estructura del repositorio

```
src/                    Modelo
  data/                 descarga, catálogo, fragmentos, ruido simulado
  nlp/                  limpieza, normalización, filtrado, vectorización, preprocesador
  models/               KNN, Naive Bayes, líneas base, evaluación, experimentos
  pipeline.py           entrenamiento con un solo comando
backend/                API REST
  app/                  aplicación FastAPI y routers
  tests/                pruebas de la API
agente/                 agente de IA del parcial final (puerto 8001)
  enrutador.py          Router: elige el flujo con el modelo rápido de Gemini
  cadena.py             Prompt chaining: extraer verso → herramienta → decidir → política
  herramientas.py       identificar_cancion y buscar_catalogo (API del primer parcial) y enlaces
  registro.py           traza de cada atención y límites de llamadas
  pruebas/              pruebas sin red; datos/ tiene los casos del enrutador
frontend/               interfaz en React + Vite (página Asistente para el agente)
tests/                  pruebas del modelo y del NLP
notebooks/              análisis exploratorio y de errores
data/                   datos crudos y procesados (no se suben a Git)
models/                 modelo entrenado (no se sube a Git)
docs/                   informe técnico y documentación de la API
params.yaml             todos los parámetros del modelo y del NLP
```

## Requisitos

- Python **3.12** (spaCy todavía no garantiza versiones más nuevas)
- Node.js 20.19 o superior, para el frontend
- Docker Desktop, para PostgreSQL
- Git

## Instalación

### Windows (PowerShell)

```powershell
git clone https://github.com/Joabits/musiq-agente.git
cd musiq-agente
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
pip install -e .
```

Si PowerShell bloquea la activación del entorno, ejecuta una sola vez:
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

### Linux y macOS

```bash
git clone https://github.com/Joabits/musiq-agente.git
cd musiq-agente
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
pip install -e .
```

`pip install -e .` hace que `src` y `backend` se puedan importar desde cualquier
carpeta. Sin ese paso, la API no puede cargar `model.joblib`.

## Comprobar que todo está bien

```bash
ruff check .
pytest
```

## Descargar datos y armar el catálogo

`python -m src.pipeline` lo hace solo si falta `data/processed/fragmentos.csv`. Para hacerlo
por separado, o para rehacer el catálogo si ya existe:

```bash
python -m src.data.fragmentos
```

Necesita internet y hace esto:

1. Baja de [LRCLIB](https://lrclib.net) la letra de las canciones de `canciones_demo` en
   `params.yaml` a `data/raw/canciones_demo.csv`. Son unas 300: LRCLIB limita los pedidos
   seguidos, así que la primera vez puede tardar cerca de una hora. Para sumar una canción al
   catálogo, agrega su título y artista a esa lista.
2. Baja el dataset de Genius a `data/raw/song_lyrics.csv`: completo desde Kaggle si tienes
   `~/.kaggle/kaggle.json` (o `kaggle.json` en la raíz del proyecto, sin subirlo a Git) y, si
   no, las 1000 canciones en español más vistas del espejo público en HuggingFace. Ese espejo
   pesa 9 GB, pero solo se baja lo necesario: revisa sus 32 archivos y luego pide esas letras.
   Tarda unos 20 minutos.
3. Filtra las canciones en español, limpia las marcas de Genius y escribe el catálogo de 500
   canciones (`datos.catalogo`): primero las de `canciones_demo` y después las más vistas, sin
   remixes ni versiones que repitan más de una quinta parte de los versos de otra. Con ellas
   escribe sus fragmentos de 2 líneas y la división 80 / 20 en `data/processed/fragmentos.csv`.

Si LRCLIB no responde, avisa qué canciones faltaron y sigue sin ellas: al volver a correrlo solo
pide esas, porque las letras ya descargadas no se vuelven a pedir. Si HuggingFace no responde,
el comando falla con un mensaje y `python -m src.data.fragmentos --solo-demo` arma el catálogo
únicamente con las canciones de `canciones_demo`.

Las letras y el modelo no se suben a Git. Para no depender de internet el día de una
demostración, guarda una copia de `data/` y `models/` y pégala en el clon antes de empezar.

## Notebooks

`notebooks/01_exploracion.ipynb` explora el catálogo, la limpieza de Genius y las tres pruebas;
`notebooks/02_errores.ipynb` analiza dónde falla el modelo final y por qué. Ábrelos en VS Code
o vuelve a ejecutarlos con:

```bash
jupyter nbconvert --to notebook --execute --inplace notebooks/01_exploracion.ipynb
jupyter nbconvert --to notebook --execute --inplace notebooks/02_errores.ipynb
```

Usa el catálogo real si existe `data/processed/fragmentos.csv`; si no, las canciones
inventadas de `data/ejemplo/`.

## Levantar la API

Desde la raíz del repositorio, con el entorno activado:

```bash
cp .env.example .env              # la primera vez: completa POSTGRES_PASSWORD y JWT_SECRET
docker compose up -d              # PostgreSQL, para las cuentas y el historial
python -m src.pipeline --rapido   # sin --rapido corre los experimentos; la primera vez descarga los datos
uvicorn backend.app.main:app --reload
```

Para probar sin internet, `python -m src.pipeline --rapido --sin-descargar` entrena en segundos
con canciones inventadas.

Si el puerto 5433 está ocupado en tu PC, cambia `POSTGRES_PORT` en `.env`.

La API carga `models/model.joblib` al iniciar (otra ruta con `MODELO_PATH`). Sin modelo,
arranca igual y `/api/predict` responde 503.

- Estado: http://localhost:8000/api/health
- Documentación Swagger: http://localhost:8000/api/docs

Por defecto la API acepta peticiones del frontend en `http://localhost:5173`. Para otros
orígenes, define `CORS_ORIGINS` separados por comas.

## Levantar el agente

El agente es otro servicio. Necesita la API del primer parcial corriendo (sección anterior) y
una llave de Gemini:

1. Crea la llave en [Google AI Studio](https://aistudio.google.com/apikey) con tu cuenta de
   Google. Para que `gemini-3.8-flash` responda sin cortes, el proyecto de Google Cloud de la
   llave necesita facturación activa:
   `gcloud billing projects link <proyecto> --billing-account=<cuenta>`. Sin facturación
   funciona en el nivel gratuito, más lento y con el respaldo al modelo rápido; en ese nivel
   Google puede usar los mensajes para mejorar sus productos, así que no escribas datos
   personales en el chat.
2. Pégala en tu `.env` (nunca en el código ni en Git): `GEMINI_API_KEY=...`. Las demás
   variables `AGENTE_*` de `.env.example` tienen valores por defecto.
3. En otra terminal, con el entorno activado:

```bash
uvicorn agente.api:app --port 8001
```

- Estado del agente, de la herramienta y de la llave: http://localhost:8001/api/agente/salud
- Documentación Swagger: http://localhost:8001/api/agente/docs
- Cada atención queda en `agente/registros/agente.jsonl` (no se sube a Git): ruta elegida,
  llamadas al modelo con tokens y milisegundos, herramientas con sus argumentos y resultados,
  verificaciones del código y errores.
- Para cuidar la llave hay un tope de mensajes: `AGENTE_LIMITE_MINUTO` por persona (IP) y por
  minuto, y `AGENTE_LIMITE_DIA` en total por día. Al pasarse responde 429 y la web lo avisa.

Pruebas y evaluación:

```bash
pytest agente/pruebas                        # sin red ni llave: Gemini y la API son falsos
python -m agente.evaluar_enrutador --guardar # enrutador con Gemini real → docs/evaluacion_enrutador.md
python -m agente.casos_demo --guardar        # matriz en vivo y registro → docs/matriz_pruebas.md
```

`casos_demo` usa un fragmento del conjunto de prueba (`data/processed/fragmentos.csv`) para el
caso válido, sin imprimir la letra, y apunta a un puerto cerrado para el caso del servicio caído.

## Levantar el frontend

En otra terminal, con la API corriendo:

```bash
cd frontend
npm install
npm run dev
```

Se abre en http://localhost:5173. Usa la API en `http://localhost:8000` y el agente en
`http://localhost:8001`; para otras direcciones, define `VITE_API_URL` y `VITE_AGENTE_URL` en
`frontend/.env` (plantilla en `frontend/.env.example`). El agente está en el menú **Asistente**.

La búsqueda por voz usa la Web Speech API del navegador: funciona en Chrome y Edge, con
internet, y necesita permiso para usar el micrófono.

## Todo en Docker

Para presentar sin abrir cuatro terminales: web, API, agente y PostgreSQL en Docker, en
http://localhost. Con Docker Desktop abierto, el modelo en `models/` y el `.env` lleno:

```bash
docker compose -f docker-compose.completo.yml up -d --build --wait
```

Ese comando hace falta la primera vez y después de cambiar código. Las demás veces basta el
botón de inicio del proyecto **musiq** en Docker Desktop, que también lo detiene. Detalles,
puertos y archivos: [docs/docker.md](docs/docker.md).

## Flujo de trabajo

1. Actualiza `main` y crea una rama por tarea:
   `git switch main && git pull && git switch -c feat/knn-coseno`
2. Haz commits pequeños con [Conventional Commits](https://www.conventionalcommits.org/es/)
   en español: `feat(models): KNN con distancia coseno`.
   Tipos: `feat`, `fix`, `chore`, `docs`, `test`, `refactor`.
   Ámbitos: `data`, `nlp`, `models`, `pipeline`, `back`, `front`, `db`, `docs`.
3. Sube la rama y abre un pull request hacia `main` usando la plantilla.
4. Revisión: en la aplicación revisa la pareja; en el modelo, alguien del otro par.
5. Sin `force push` a `main` ni squash de todo el proyecto: se pierde la autoría.

Cada integrante configura su identidad una sola vez, con el mismo correo de su cuenta
de GitHub para que los commits se le atribuyan:

```bash
git config --global user.name "Tu Nombre"
git config --global user.email "tu-correo-de-github@ejemplo.com"
```

## Datos y derechos de autor

Las letras vienen del dataset público
[Genius Song Lyrics with Language Information](https://www.kaggle.com/datasets/carlosgdcj/genius-song-lyrics-with-language-information)
y, las de la demostración, de [LRCLIB](https://lrclib.net). Tienen derechos de autor. Por eso
el repositorio es privado, los datos crudos no se suben a Git (se descargan con un script), la
aplicación nunca muestra la letra completa y el uso es solo académico.

## Equipo

Ver [CONTRIBUCIONES.md](CONTRIBUCIONES.md).
