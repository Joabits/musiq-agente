# Informe técnico: agente de IA para Musiq

Parcial final, individual. Autor: Daniel (Joabits). Versión base: repositorio del equipo
`Clasificador-Musica-y-letra/identificador-canciones`, etiqueta `entrega-final` (commit
`cb91055`). Todo lo posterior a esa etiqueta en este repositorio es el agente.

## 1. Caso de uso

**Tarea.** Reconocer una canción en español a partir de lo que la persona recuerda, escrito como
lo diría a un amigo, y dejarle enlaces para escucharla.

**Entrada.** Un mensaje libre de hasta 1000 caracteres desde la página **Asistente**, por ejemplo
«hay una canción que dice … y creo que era de …». Puede traer letra, el nombre de un artista,
las dos cosas o ninguna. Si el agente pidió otra línea, el fragmento anterior viaja como
`pendiente` y se junta con el nuevo.

**Resultado verificable.** Una de cinco salidas, siempre con su traza:

| Salida | Cuándo | Cómo se verifica |
|---|---|---|
| `cancion` | el modelo Naive Bayes la reconoce, o la pista del artista confirma una candidata | título, artista y probabilidad salen tal cual de `/api/predict`; enlaces de búsqueda en YouTube y Spotify |
| `pedir_informacion` | no hay letra, hay menos de 3 palabras o la confianza es baja | muestra las 3 candidatas reales y guarda lo escrito para la siguiente línea |
| `catalogo` | pregunta qué canciones hay de un artista o título | lista que sale de `/api/catalogo` |
| `fuera_de_alcance` | cualquier otro tema, o pedir que escriba o complete letras | respuesta fija, sin herramientas |
| `error` | falla Gemini o el servicio de predicción | mensaje claro, sin inventar canción |

## 2. Integración y flujo

El agente es un servicio FastAPI aparte (`agente/`, puerto 8001). La web lo llama desde la
página Asistente y él llama a la API del primer parcial (puerto 8000) por HTTP, igual que la
web. El servicio original no cambió: el agente lo usa como herramienta y trabaja con su
resultado real (`titulo`, `artista`, `probabilidad`, `confianza_baja` y las 5 candidatas). La
frase de la letra que devuelve `/api/predict` no se le pasa a Gemini.

```mermaid
flowchart TD
    W[Página Asistente] -->|POST /api/agente| V{Validación<br/>1 a 1000 caracteres}
    V -->|no| E422[422 sin gastar llamadas]
    V -->|sí| R[Router<br/>Gemini rápido]
    R -->|confianza &lt; 0.6| AC[Pedir que aclare]
    R -->|aclarar| PI1[Pedir un pedazo de la letra]
    R -->|fuera_de_alcance| FA[Respuesta fija]
    R -->|catalogo| C[buscar_catalogo<br/>GET /api/catalogo]
    R -->|identificar| E1[Eslabón 1: extraer verso y artista<br/>Gemini rápido]
    E1 --> K1{Código: el verso está en el mensaje<br/>y suma al menos 3 palabras}
    K1 -->|no| PI2[Pedir más letra]
    K1 -->|sí| T[identificar_cancion<br/>POST /api/predict · Naive Bayes]
    T -->|falla| ER[Error claro, sin adivinar]
    T --> E2[Eslabón 2: decidir con el resultado real<br/>Gemini]
    E2 --> P{Código: política<br/>¿es candidata? ¿confianza o pista?}
    P -->|no| PI3[Pedir otra línea + 3 candidatas]
    P -->|sí| L[enlaces_para_escuchar<br/>YouTube y Spotify]
    L --> OK[Canción + enlaces]
```

Cada atención deja una traza: la web la muestra en «Cómo lo decidió» y queda una línea en
`agente/registros/agente.jsonl`.

## 3. Patrones y por qué

Se combinan dos de los nueve patrones de la clase en el mismo caso de uso, sobre la base de
Tool use (patrón 1).

**Router y especialistas (patrón 7).** Los mensajes de un chat son de tipos distintos: letra
para reconocer, preguntas por el catálogo, pedidos sin letra y temas ajenos. Una llamada barata
al modelo rápido (`agente/enrutador.py`) clasifica la intención con una confianza; con menos de
0.6 no adivina y pide que la persona aclare. Cada especialista usa solo sus herramientas: el de
catálogo nunca llama al clasificador y fuera de alcance no usa ninguna. Como es un clasificador,
se mide como tal (`python -m agente.evaluar_enrutador`, 23 casos etiquetados con versos
inventados, umbrales 0.6 y 0.9).

**Prompt chaining (patrón 4).** Para identificar, el camino es conocido y siempre es el mismo,
así que no hace falta que el modelo planifique (`agente/cadena.py`). Son dos eslabones con una
compuerta de código entre cada paso:

1. El modelo rápido separa el verso de la conversación y anota la pista del artista.
2. El código verifica que el verso esté tal cual en el mensaje (si el modelo lo inventa, se usa
   el mensaje completo) y que haya al menos 3 palabras.
3. La herramienta `identificar_cancion` consulta el modelo Naive Bayes.
4. El modelo principal lee el resultado real y decide entre dar enlaces o pedir otra línea.
5. El código tiene la última palabra: la canción debe ser una de las 5 candidatas y, con
   confianza baja, solo hay enlaces si la pista del artista coincide.

Las salidas del modelo son JSON con esquema (Pydantic), así cada eslabón recibe datos y no
texto libre.

**Lo que decide el modelo en tiempo de ejecución.** Si pide información (aclarar, otra línea),
si ejecuta una operación permitida (identificar o buscar en el catálogo) o si responde
directamente (fuera de alcance). Lo que no decide: qué canción existe, la probabilidad ni los
enlaces, que salen de la herramienta y del código.

**Patrones descartados.**

| Patrón | Por qué no aquí |
|---|---|
| 2 Planning, 5 Plan-and-Execute | el camino ya es conocido; está escrito en el código |
| 3 ReAct | no hay nada que explorar: con un bucle libre el modelo podría llamar al clasificador varias veces y gastar más |
| 6 CodeAct | no hay cálculos que escribir; ejecutar código del modelo agrega riesgo |
| 8 Paralelización | los pasos dependen uno del otro |
| 9 Human in the loop | no hay acciones irreversibles: el agente solo lee y arma enlaces de búsqueda |

**Enlaces.** Son URLs de búsqueda armadas en código (`enlaces_para_escuchar`), no inventadas
por el modelo ni sacadas de otra API. No es un patrón aparte: es una herramienta más dentro de
la cadena. Llevan a una búsqueda, no a un video exacto; esa es su limitación.

## 4. Límites y registro

| Límite | Valor | Dónde |
|---|---|---|
| Largo del mensaje | 1 a 1000 caracteres, no solo espacios (422 si no) | `agente/api.py` |
| Palabras de letra | mínimo 3, antes de llamar al clasificador | `agente/cadena.py` |
| Llamadas a Gemini por mensaje | 3 como máximo (router + 2 eslabones) | `MAX_LLAMADAS_LLM` |
| Herramientas por mensaje | 2 como máximo | `MAX_HERRAMIENTAS` |
| Espera | 8 s la herramienta, 30 s Gemini | `.env` |
| Respuesta del modelo | 500 caracteres como máximo | `agente/cadena.py` |

Pasar un tope corta la atención con un error. El registro guarda por cada atención: id, fecha,
mensaje, ruta elegida con confianza y motivo, cada llamada al modelo (modelo, tokens de
entrada y salida, milisegundos, salida), cada herramienta (argumentos, resultado o error,
milisegundos), cada verificación del código, los errores y la respuesta final.

## 5. Matriz de pruebas

**Automáticas y reproducibles, sin red ni llave** (`pytest agente/pruebas`, 24 pruebas). Gemini
se reemplaza por un modelo con salidas fijas y la API por un transporte HTTP falso:

| # | Caso del enunciado | Prueba | Se espera |
|---|---|---|---|
| 1 | Solicitud válida que usa el modelo | `test_1_solicitud_valida_usa_el_modelo_del_primer_parcial` | `cancion`, enlaces, 3 llamadas, 2 herramientas; la frase de la letra no llega a Gemini |
| 2 | Ruta distinta / efecto de otro patrón | `test_2_ruta_distinta_catalogo_sin_usar_el_clasificador` | el router manda a catálogo; `/api/predict` no se llama |
| 2b | Efecto de la cadena | `test_confianza_baja_pide_otra_linea_y_la_junta_con_la_anterior`, `test_politica_no_da_enlaces_con_confianza_baja_sin_pista` | con confianza baja pide otra línea; la siguiente se junta con la anterior |
| 3 | Solicitud incompleta | `test_3_solicitud_incompleta_pide_informacion`, `test_menos_de_tres_palabras_pide_mas_sin_llamar_al_servicio` | `pedir_informacion` sin llamar al clasificador |
| 4 | Fuera de alcance | `test_4_fuera_de_alcance_no_usa_herramientas` | respuesta fija, 0 herramientas |
| 5 | Falla del servicio de predicción | `test_5_servicio_de_prediccion_caido_responde_claro_sin_inventar` | `error` claro, sin canción |

Otras pruebas cubren: canción elegida que no es candidata, verso inventado por el modelo,
enrutador con poca confianza, 422 del servicio, Gemini caído en el router o en el eslabón 2
(decide la política del código), el token de sesión que llega al servicio y los topes.

**En vivo, con Gemini y la API reales** (`python -m agente.casos_demo --guardar`): corre 7
casos y escribe [matriz_pruebas.md](matriz_pruebas.md) con la ruta, la salida, las llamadas,
la duración y el id de la traza en el registro. El caso de falla apunta a un puerto cerrado, así
que la caída es real.

## 6. Modelo de lenguaje

Gemini, por la API de Google AI Studio: el nivel gratuito alcanza para el parcial y la API
devuelve JSON que cumple un esquema. Se usan dos modelos: `gemini-3.5-flash-lite` (rápido y
barato) para el router y el eslabón 1, y `gemini-3.8-flash` para el eslabón 2. Se cambian con
`AGENTE_MODELO` y `AGENTE_MODELO_RAPIDO`. La llave va solo en `.env`. En el nivel gratuito
Google puede usar los mensajes para mejorar sus productos: el chat no pide datos personales.

## 7. Limitaciones

- El caso válido es el fácil: usa un fragmento del conjunto de prueba escrito tal como está en
  la letra. Con frases que la persona recuerda mal, la confianza baja y el agente pide otra
  línea.
- El catálogo tiene 500 canciones; lo que no está ahí no se puede reconocer.
- La confianza del router la declara el propio modelo; por eso se mide con casos etiquetados.
- Los enlaces llevan a una búsqueda, no a la canción exacta.

## 8. Declaración de uso de IA

- **En el desarrollo:** Claude (Anthropic) me ayudó a elegir los patrones, a escribir el código
  del agente, las pruebas, la página Asistente y esta documentación. Revisé el código, corrí las
  pruebas y la aplicación, y respondo por todo lo entregado.
- **En tiempo de ejecución:** Gemini es el modelo de lenguaje del agente (router y dos
  eslabones). La identificación de la canción la hace el modelo Naive Bayes del primer parcial.
- Los versos de las pruebas y de la evaluación del router son inventados; no se copiaron letras.

## 9. Cómo reproducir

Instalación y arranque en el [README](../README.md#levantar-el-agente). Resumen:

```bash
pip install -r requirements-dev.txt && pip install -e .
uvicorn backend.app.main:app --port 8000     # API del primer parcial (necesita models/model.joblib)
uvicorn agente.api:app --port 8001           # agente (GEMINI_API_KEY en .env)
cd frontend && npm install && npm run dev    # web → menú Asistente
pytest agente/pruebas
python -m agente.evaluar_enrutador --guardar
python -m agente.casos_demo --guardar
```
