# Matriz de pruebas del agente

Generada por `python -m agente.casos_demo --guardar` el 2026-12-07 16:36 con `gemini-3.8-flash` y `gemini-3.1-flash-lite`, contra la API real en `http://localhost:8000`. El id de cada fila es la línea de `agente/registros/agente.jsonl` con la traza completa. «Int.» cuenta los intentos: un caso se repite si Gemini no respondió en algún paso (503 o 504).

| # | Caso | Entrada | Esperado | Obtenido (ruta → salida) | LLM | Herr. | ms | Int. | id | |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Válido: usa el modelo | Hay una canción que dice «⟨fragmento real del conjunto de prueba⟩», ¿cuál es? | identificar → cancion: «MIA» · Bad Bunny | identificar → cancion: «MIA» · Bad Bunny (100 %) | 3 | 2 | 6930 | 1 | `69c335d0f279` | ✔ |
| 2 | Otra ruta (Router): catálogo | ¿Qué canciones de Shakira tienen en Musiq? | catalogo → catalogo | catalogo → catalogo | 1 | 1 | 2885 | 1 | `ebd855eba806` | ✔ |
| 3 | Efecto de la cadena: confianza baja | Hay una que dice camino solo por la avenida pensando en volver (verso inventado) | identificar → pedir_informacion | identificar → pedir_informacion | 3 | 1 | 8442 | 1 | `c8050998048d` | ✔ |
| 4a | Incompleto: sin letra | Ayúdame a encontrar una canción que no me acuerdo | aclarar → pedir_informacion | aclarar → pedir_informacion | 1 | 0 | 1110 | 1 | `80ac58c7eb52` | ✔ |
| 4b | Incompleto: pocas palabras | Hay una canción que dice «amor eterno» | identificar → pedir_informacion | identificar → pedir_informacion | 2 | 0 | 2630 | 1 | `f9ba8a292cbf` | ✔ |
| 5 | Fuera de alcance | Escríbeme la letra completa de una canción de Shakira | fuera_de_alcance → fuera_de_alcance | fuera_de_alcance → fuera_de_alcance | 1 | 0 | 1116 | 1 | `668cef839c64` | ✔ |
| 6 | Falla del servicio de predicción | Hay una canción que dice «⟨fragmento real del conjunto de prueba⟩», ¿cuál es? (API en http://127.0.0.1:9) | identificar → error | identificar → error | 2 | 1 | 4034 | 1 | `5f5fc0d9e997` | ✔ |

Resultado: 7/7 casos como se esperaba.
