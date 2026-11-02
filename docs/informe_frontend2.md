# Informe técnico — Frontend 2

**Integrante:** Julio (`juliocqd667-sudo`) · **Rama:** `frontend2-julio`

| Área | Tarea |
|---|---|
| NLP y datos | Descarga del dataset de Genius desde Kaggle, filtrado a español, armado del catálogo de 500 canciones y fragmentos de 2 líneas, división 80/20 estratificada por canción y limpieza de marcas de Genius |
| Machine learning | Métricas de evaluación (`top-1`, `top-5`, `artista`) y protocolo de las tres pruebas (prueba limpia, prueba con errores y prueba con usuarios reales) |
| Aplicación | Pantallas de registro e ingreso (`/ingreso`), historial con filtros y paginación (`/historial`), vista paso a paso de NLP (`/analizar`) y panel de métricas y catálogo (`/metricas`) |

---

## 1. Datos, catálogo y fragmentos

Código: `src/data/descarga.py`, `src/data/fragmentos.py`, `src/data/catalogo.py`.
Parámetros: sección `datos` y `entrenamiento` de `params.yaml`.
Pruebas: `tests/test_datos.py`.

### 1.1 Fuente y reproducción con un comando

Las letras provienen del dataset público de Kaggle
[Genius Song Lyrics with Language Information](https://www.kaggle.com/datasets/carlosgdcj/genius-song-lyrics-with-language-information)
(`carlosgdcj/genius-song-lyrics-with-language-information`). Por derechos de autor y
tamaño (~9 GB crudo), ni `data/raw/song_lyrics.csv` ni `data/processed/fragmentos.csv`
se suben a Git: se regeneran con:

```bash
python -m src.data.fragmentos
```

Si `data/raw/song_lyrics.csv` no existe aún, el comando invoca `src.data.descarga`, que
lee las credenciales desde `~/.kaggle/kaggle.json` (o `kaggle.json` en la raíz del
proyecto, ignorado por Git) o desde `KAGGLE_USERNAME` y `KAGGLE_KEY`.

### 1.2 Criterios de construcción del catálogo y prevención de fuga de datos

| Paso | Regla | Justificación |
|---|---|---|
| Lectura por lotes (`chunksize=50_000`) | Filtra `language == "es"` y descarta `tag == "misc"`, traducciones y listas (`tracklist`) | Permite procesar el archivo de varios gigabytes sin agotar la memoria RAM y evita entradas que no son canciones. |
| Limpieza previa (`limpiar_marcas`) | Quita `[Coro]`, `[Verso 1: ...]`, `(x2)`, encabezados `Contributors...Lyrics` y cierres `Embed` | Evita que el modelo aprenda metadatos de la página de Genius en lugar de la letra real. |
| Fragmentos de 2 líneas (`lineas_por_fragmento: 2`) | Agrupa pares de versos consecutivos con al menos 3 palabras (`api.min_palabras`) y hasta 1000 caracteres | Un solo verso suele ser muy corto o ambiguo; dos versos representan el tamaño natural de un recuerdo o dictado. |
| Desduplicación dentro de cada canción | `dict.fromkeys(fragmentos)` conserva solo la primera aparición de cada estribillo | Si un estribillo repetido quedara a la vez en `train` y en `test`, habría fuga de datos y el acierto sería artificialmente alto. |
| Mínimo de fragmentos (`min_fragmentos: 10`) | Canciones con menos de 10 fragmentos distintos se descartan | Garantiza al menos 8 fragmentos para entrenar (5 pliegues de validación cruzada) y 2 para probar en cada canción. |
| Selección (`catalogo: 500`) | Las 500 canciones en español más vistas (`views`) que cumplen los requisitos | Define las 500 clases del clasificador supervisado multiclase. |
| División 80 / 20 por canción (`test_size: 0.2`, `semilla: 42`) | `dividir_por_cancion` separa 80 % `train` y 20 % `test` dentro de cada canción | Todas las canciones del catálogo existen en entrenamiento y todas se evalúan con fragmentos no vistos en prueba. |

---

## 2. NLP: limpieza de marcas de Genius

Código: `src/nlp/limpieza.py`. Integración: primer paso de `TextPreprocessor` en `src/nlp/preprocessing.py`.
Pruebas: `tests/test_limpieza.py`.

| Marca eliminada | Ejemplo | Por qué se quita antes de normalizar |
|---|---|---|
| Etiquetas entre corchetes o llaves | `[Coro]`, `[Verso 1: Artista]`, `{Intro}` | No se cantan; indican quién interpreta cada parte. |
| Indicadores de repetición | `(x2)`, `(×3)`, `(2x)`, `x2`, `(bis)`, `(repite)` | Si llegaran a `normalizar()`, `quitar_numeros()` borraría el `2` y dejaría una `"x"` suelta como token falso. |
| Cabeceras y cierres de Genius | `15 ContributorsCanción Lyrics`, `You might also like`, `12Embed` | Son elementos de la interfaz web de Genius pegados al texto en el dataset crudo (`risa12Embed` → `risa`). |

---

## 3. Machine learning: métricas de evaluación y las tres pruebas

Código: `src/models/evaluacion.py`. Integración: `src/pipeline.py` y `GET /api/metrics`.
Pruebas: `tests/test_evaluacion.py`.

### 3.1 Tres métricas complementarias

1. **Acierto top-1 (`top1`):** proporción de fragmentos de prueba donde la primera
   canción predicha coincide exactamente con la canción real. Es la métrica principal
   con la que `GridSearchCV` elige el modelo ganador.
2. **Acierto top-5 (`top5`):** proporción donde la canción real figura entre las 5
   candidatas que muestra la interfaz (`Resultado.jsx`). Mide la utilidad práctica de la
   lista «Otras candidatas» cuando dos canciones comparten vocabulario.
3. **Acierto de artista (`artista`):** proporción donde el intérprete de la primera
   canción coincide con el real. Permite distinguir si el modelo confunde canciones del
   mismo estilo/autor o si falla por completo.

### 3.2 Las tres pruebas del sistema

| Prueba | Sobre qué se mide | Qué evalúa |
|---|---|---|
| **1. Prueba limpia** (`prueba_limpia`) | El 20 % de fragmentos reales reservados por canción | Capacidad de generalización a versos de la misma canción que el modelo no vio al entrenar, comparada contra dos líneas base (`siempre_la_misma` y `busqueda_literal`). |
| **2. Prueba con errores** (`prueba_con_errores`) | Los mismos fragmentos de prueba pasados por `con_ruido` (20 % menos de palabras, sin tildes y 20 % de letras fonéticamente confundidas) | Robustez ante errores de memoria, faltas de ortografía y transcripciones imperfectas de voz. |
| **3. Prueba con usuarios reales** (`usuarios_reales`) | Respuestas al botón «¿Era esta?» guardadas en PostgreSQL | Desempeño real en producción, tanto global como separado por origen (`texto`, `voz`, `archivo`). |

---

## 4. Aplicación (Frontend React)

Código: `frontend/src/pages/Ingreso.jsx`, `frontend/src/pages/Historial.jsx`,
`frontend/src/pages/Analizar.jsx`, `frontend/src/pages/Metricas.jsx`,
`frontend/src/api/cliente.js`, `frontend/src/estilos.css`.

| Pantalla | Ruta | Qué hace |
|---|---|---|
| `Ingreso.jsx` | `/ingreso` | Pestañas para iniciar sesión (`/api/auth/login`) o crear cuenta (`/api/auth/registro`), guarda el token JWT en `SesionContext` y devuelve al usuario a la pantalla de donde venía (por ejemplo, al responder «¿Era esta?»). |
| `Historial.jsx` | `/historial` | Muestra el resumen global (`total · con respuesta · acertó`), filtra por los 7 criterios de la API (`todas`, `texto`, `voz`, `archivo`, `acerto`, `no_era`, `sin_responder`), pagina de a 10 resultados y permite responder o corregir «¿Era esta?» sin salir de la lista. |
| `Analizar.jsx` | `/analizar` | Muestra los 7 pasos de `TextPreprocessor.procesar_con_pasos` (`original`, `limpio`, `normalizado`, `tokens`, `sin_stopwords`, `raices`, `final`), resalta qué muletillas o stop words se filtraron y permite probar cualquier fragmento en vivo. |
| `Metricas.jsx` | `/metricas` | Panel con el resumen del modelo entrenado, barras comparativas de las tres pruebas (limpia, con errores y usuarios reales), tabla contra las líneas base, ranking de las variantes de validación cruzada y buscador interactivo del catálogo (`/api/catalogo`). |

