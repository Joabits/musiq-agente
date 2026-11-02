# Musiq

Identificador de canciones por letra: escribe o canta un fragmento de una canción en
español y el sistema dice cómo se llama y quién la canta.

Proyecto integrador de **Tópicos y Programación Avanzada**. La tarea es una
clasificación de texto supervisada multiclase: cada canción del catálogo es una clase.
El fragmento pasa por un pipeline de NLP (limpieza, normalización, stop words,
stemming o lematización, n-gramas y TF-IDF) y lo clasifica un modelo KNN o Naive Bayes.

## Arquitectura

```
Entrenamiento:  dataset de Kaggle → python -m src.pipeline → models/model.joblib
Uso:            navegador → frontend (React + Vite) → API (FastAPI) → model.joblib
                                                               └→ PostgreSQL (historial)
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
frontend/               interfaz en React + Vite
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
git clone https://github.com/Clasificador-Musica-y-letra/identificador-canciones.git
cd identificador-canciones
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
git clone https://github.com/Clasificador-Musica-y-letra/identificador-canciones.git
cd identificador-canciones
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

Con tu archivo `~/.kaggle/kaggle.json` (o `kaggle.json` en la raíz del proyecto, sin subirlo a Git):

```bash
python -m src.data.fragmentos
```

Descarga el dataset de Genius desde Kaggle en `data/raw/song_lyrics.csv`, filtra las
canciones en español, limpia las marcas de Genius y escribe el catálogo de 500 canciones
con sus fragmentos de 2 líneas y división 80 / 20 en `data/processed/fragmentos.csv`.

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
python -m src.pipeline --rapido   # entrena en segundos; sin --rapido corre los experimentos
uvicorn backend.app.main:app --reload
```

Si el puerto 5433 está ocupado en tu PC, cambia `POSTGRES_PORT` en `.env`.

La API carga `models/model.joblib` al iniciar (otra ruta con `MODELO_PATH`). Sin modelo,
arranca igual y `/api/predict` responde 503.

- Estado: http://localhost:8000/api/health
- Documentación Swagger: http://localhost:8000/api/docs

Por defecto la API acepta peticiones del frontend en `http://localhost:5173`. Para otros
orígenes, define `CORS_ORIGINS` separados por comas.

## Levantar el frontend

En otra terminal, con la API corriendo:

```bash
cd frontend
npm install
npm run dev
```

Se abre en http://localhost:5173. Usa la API en `http://localhost:8000`; para otra dirección,
define `VITE_API_URL` en `frontend/.env` (plantilla en `frontend/.env.example`).

La búsqueda por voz usa la Web Speech API del navegador: funciona en Chrome y Edge, con
internet, y necesita permiso para usar el micrófono.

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
y tienen derechos de autor. Por eso el repositorio es privado, los datos crudos no se
suben a Git (se descargan con un script), la aplicación nunca muestra la letra completa
y el uso es solo académico.

## Equipo

Ver [CONTRIBUCIONES.md](CONTRIBUCIONES.md).
