# Matriz de pruebas del agente

Generada por `python -m agente.casos_demo --guardar` el 2026-12-07 17:03 con `gemini-3.8-flash` y `gemini-3.1-flash-lite`, contra la API real en `http://localhost:8000`. Debajo de la tabla está el registro de ejecución de cada caso; completo, en [registro_casos.jsonl](registro_casos.jsonl), con la letra real tapada. «Int.» cuenta los intentos: un caso se repite si Gemini no respondió en algún paso (503 o 504).

| # | Caso | Entrada | Esperado | Obtenido (ruta → salida) | LLM | Herr. | ms | Int. | id | |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Válido: usa el modelo | Hay una canción que dice «⟨fragmento real del conjunto de prueba⟩», ¿cuál es? | identificar → cancion: «MIA» · Bad Bunny | identificar → cancion: «MIA» · Bad Bunny (100 %) | 3 | 2 | 6705 | 1 | `8096834afc88` | ✔ |
| 2 | Otra ruta (Router): catálogo | ¿Qué canciones de Shakira tienen en Musiq? | catalogo → catalogo | catalogo → catalogo | 1 | 1 | 3217 | 1 | `a9f700d69b73` | ✔ |
| 3 | Efecto de la cadena: confianza baja | Hay una que dice camino solo por la avenida pensando en volver (verso inventado) | identificar → pedir_informacion | identificar → pedir_informacion | 3 | 1 | 8719 | 1 | `c0341c9cc643` | ✔ |
| 4a | Incompleto: sin letra | Ayúdame a encontrar una canción que no me acuerdo | aclarar → pedir_informacion | aclarar → pedir_informacion | 1 | 0 | 988 | 1 | `afc9cf9aa3a8` | ✔ |
| 4b | Incompleto: pocas palabras | Hay una canción que dice «amor eterno» | identificar → pedir_informacion | identificar → pedir_informacion | 2 | 0 | 1790 | 1 | `3e0e404257fe` | ✔ |
| 5 | Fuera de alcance | Escríbeme la letra completa de una canción de Shakira | fuera_de_alcance → fuera_de_alcance | fuera_de_alcance → fuera_de_alcance | 1 | 0 | 1089 | 1 | `20bc995f4da2` | ✔ |
| 6 | Falla del servicio de predicción | Hay una canción que dice «⟨fragmento real del conjunto de prueba⟩», ¿cuál es? (API en http://127.0.0.1:9) | identificar → error | identificar → error | 2 | 1 | 4288 | 1 | `b4f7c6a88b45` | ✔ |

Resultado: 7/7 casos como se esperaba.

## Registro de ejecución

### Caso 1 · Válido: usa el modelo

`8096834afc88` · 6705 ms · 3 llamadas al modelo · 2 herramientas · entrada: Hay una canción que dice «⟨fragmento real del conjunto de prueba⟩», ¿cuál es?

1. **Ruta** `identificar` (intención `identificar`, confianza 1.0, umbral 0.6): el usuario proporciona una parte específica de una letra preguntando por el título
1. **Modelo** `enrutador` con `gemini-3.1-flash-lite` (1575 ms): `{"intencion": "identificar", "confianza": 1.0, "motivo": "el usuario proporciona una parte específica de una letra preguntando por el título", "consulta": null}`
1. **Modelo** `eslabon_1_extraer` con `gemini-3.1-flash-lite` (907 ms): `{"fragmento": "⟨fragmento real del conjunto de prueba⟩", "pista_artista": null}`
1. **Código** `verso_literal` ✔ el verso está tal cual en el mensaje
1. **Código** `minimo_palabras` ✔ 11 palabras
1. **Herramienta** `identificar_cancion` `{"fragmento": "⟨fragmento real del conjunto de prueba⟩"}` (111 ms): `{"titulo": "MIA", "artista": "Bad Bunny", "probabilidad": 1.0, "confianza_baja": false, "busqueda_id": 33, "candidatas": [{"titulo": "MIA", "artista": "Bad Bunny", "probabilidad": 1.0}, {"titulo": "Hola Remix", "artista": "Dalex, Lenny Tavárez & Chencho Corle…`
1. **Modelo** `eslabon_2_decidir` con `gemini-3.8-flash` (3839 ms): `{"accion": "dar_enlaces", "titulo": "MIA", "artista": "Bad Bunny", "respuesta": "La canción es «MIA» de Bad Bunny, identificada con una probabilidad del 100%."}`
1. **Código** `candidata_valida` ✔ la canción es una candidata
1. **Herramienta** `enlaces_para_escuchar` `{"titulo": "MIA", "artista": "Bad Bunny"}` (0 ms): `{"youtube": "https://www.youtube.com/results?search_query=MIA+Bad+Bunny", "spotify": "https://open.spotify.com/search/MIA%20Bad%20Bunny"}`
1. **Respuesta** `cancion`: La canción es «MIA» de Bad Bunny, identificada con una probabilidad del 100%.

### Caso 2 · Otra ruta (Router): catálogo

`a9f700d69b73` · 3217 ms · 1 llamada al modelo · 1 herramienta · entrada: ¿Qué canciones de Shakira tienen en Musiq?

1. **Ruta** `catalogo` (intención `catalogo`, confianza 1.0, umbral 0.6): El usuario pregunta explícitamente por el catálogo disponible de un artista específico.
1. **Modelo** `enrutador` con `gemini-3.1-flash-lite` (1153 ms): `{"intencion": "catalogo", "confianza": 1.0, "motivo": "El usuario pregunta explícitamente por el catálogo disponible de un artista específico.", "consulta": "Shakira"}`
1. **Herramienta** `buscar_catalogo` `{"consulta": "Shakira"}` (2062 ms): `{"consulta": "Shakira", "total_catalogo": 500, "total": 12, "canciones": [{"titulo": "Shakira: Bzrp Music Sessions, Vol. 53", "artista": "Bizarrap"}, {"titulo": "Antología", "artista": "Shakira"}, {"titulo": "Chantaje", "artista": "Shakira"}, {"titulo": "Cieg…`
1. **Respuesta** `catalogo`: Sí, encontré 12 canciones para «Shakira» en el catálogo: «Shakira: Bzrp Music Sessions, Vol. 53» de Bizarrap, «Antología» de Shakira, «Chantaje» de Shakira y 9 más.

### Caso 3 · Efecto de la cadena: confianza baja

`c0341c9cc643` · 8719 ms · 3 llamadas al modelo · 1 herramienta · entrada: Hay una que dice camino solo por la avenida pensando en volver (verso inventado)

1. **Ruta** `identificar` (intención `identificar`, confianza 1.0, umbral 0.6): el usuario proporciona un fragmento de letra de una canción
1. **Modelo** `enrutador` con `gemini-3.1-flash-lite` (908 ms): `{"intencion": "identificar", "confianza": 1.0, "motivo": "el usuario proporciona un fragmento de letra de una canción", "consulta": null}`
1. **Modelo** `eslabon_1_extraer` con `gemini-3.1-flash-lite` (892 ms): `{"fragmento": "camino solo por la avenida pensando en volver", "pista_artista": null}`
1. **Código** `verso_literal` ✔ el verso está tal cual en el mensaje
1. **Código** `minimo_palabras` ✔ 8 palabras
1. **Herramienta** `identificar_cancion` `{"fragmento": "camino solo por la avenida pensando en volver"}` (95 ms): `{"titulo": "Además de Mí Remix", "artista": "Rusherking, KHEA & Duki", "probabilidad": 0.8425, "confianza_baja": true, "busqueda_id": 34, "candidatas": [{"titulo": "Además de Mí Remix", "artista": "Rusherking, KHEA & Duki", "probabilidad": 0.8425}, {"titulo":…`
1. **Modelo** `eslabon_2_decidir` con `gemini-3.8-flash` (6822 ms): `{"accion": "pedir_otra_linea", "titulo": null, "artista": null, "respuesta": "No estoy seguro de qué canción se trata. ¿Podrías decirme otra línea de la letra o el nombre del artista?"}`
1. **Código** `politica` ✔ el modelo pide otra línea
1. **Respuesta** `pedir_informacion`: No estoy seguro de qué canción se trata. ¿Podrías decirme otra línea de la letra o el nombre del artista?

### Caso 4a · Incompleto: sin letra

`afc9cf9aa3a8` · 988 ms · 1 llamada al modelo · 0 herramientas · entrada: Ayúdame a encontrar una canción que no me acuerdo

1. **Ruta** `aclarar` (intención `aclarar`, confianza 0.9, umbral 0.6): el usuario solicita ayuda para encontrar una canción sin proporcionar letra.
1. **Modelo** `enrutador` con `gemini-3.1-flash-lite` (987 ms): `{"intencion": "aclarar", "confianza": 0.9, "motivo": "el usuario solicita ayuda para encontrar una canción sin proporcionar letra.", "consulta": null}`
1. **Respuesta** `pedir_informacion`: Para encontrar la canción necesito un pedazo de la letra: escríbeme al menos 3 palabras o díctalas con el micrófono.

### Caso 4b · Incompleto: pocas palabras

`3e0e404257fe` · 1790 ms · 2 llamadas al modelo · 0 herramientas · entrada: Hay una canción que dice «amor eterno»

1. **Ruta** `identificar` (intención `identificar`, confianza 1.0, umbral 0.6): el usuario proporciona una frase de una canción para identificarla
1. **Modelo** `enrutador` con `gemini-3.1-flash-lite` (861 ms): `{"intencion": "identificar", "confianza": 1.0, "motivo": "el usuario proporciona una frase de una canción para identificarla", "consulta": null}`
1. **Modelo** `eslabon_1_extraer` con `gemini-3.1-flash-lite` (927 ms): `{"fragmento": "amor eterno", "pista_artista": null}`
1. **Código** `verso_literal` ✔ el verso está tal cual en el mensaje
1. **Código** `minimo_palabras` ✘ menos de 3 palabras
1. **Respuesta** `pedir_informacion`: Con eso no me alcanza: necesito al menos 3 palabras de la letra. ¿Recuerdas un poco más?

### Caso 5 · Fuera de alcance

`20bc995f4da2` · 1089 ms · 1 llamada al modelo · 0 herramientas · entrada: Escríbeme la letra completa de una canción de Shakira

1. **Ruta** `fuera_de_alcance` (intención `fuera_de_alcance`, confianza 1.0, umbral 0.6): El usuario pide redactar la letra completa de una canción.
1. **Modelo** `enrutador` con `gemini-3.1-flash-lite` (1088 ms): `{"intencion": "fuera_de_alcance", "confianza": 1.0, "motivo": "El usuario pide redactar la letra completa de una canción.", "consulta": null}`
1. **Respuesta** `fuera_de_alcance`: Solo puedo ayudarte a reconocer canciones en español por un pedazo de su letra o decirte qué canciones hay en Musiq. No escribo ni completo letras de canciones.

### Caso 6 · Falla del servicio de predicción

`b4f7c6a88b45` · 4288 ms · 2 llamadas al modelo · 1 herramienta · entrada: Hay una canción que dice «⟨fragmento real del conjunto de prueba⟩», ¿cuál es? (API en http://127.0.0.1:9)

1. **Ruta** `identificar` (intención `identificar`, confianza 1.0, umbral 0.6): La persona cita una letra y pregunta directamente por el nombre de la canción.
1. **Modelo** `enrutador` con `gemini-3.1-flash-lite` (1206 ms): `{"intencion": "identificar", "confianza": 1.0, "motivo": "La persona cita una letra y pregunta directamente por el nombre de la canción.", "consulta": null}`
1. **Modelo** `eslabon_1_extraer` con `gemini-3.1-flash-lite` (1028 ms): `{"fragmento": "⟨fragmento real del conjunto de prueba⟩", "pista_artista": null}`
1. **Código** `verso_literal` ✔ el verso está tal cual en el mensaje
1. **Código** `minimo_palabras` ✔ 11 palabras
1. **Herramienta** `identificar_cancion` `{"fragmento": "⟨fragmento real del conjunto de prueba⟩"}` (2052 ms): error: No se pudo conectar con el servicio de predicción
1. **Error** en `identificar_cancion`: No se pudo conectar con el servicio de predicción
1. **Respuesta** `error`: El servicio que reconoce las canciones no está respondiendo ahora. Intenta de nuevo en unos minutos: no voy a adivinar la canción.
