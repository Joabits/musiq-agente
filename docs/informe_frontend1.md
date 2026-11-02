# Informe técnico — Frontend 1

**Integrante:** Daniel · **Ramas:** `frontend1-daniel` (aplicación), `frontend1-daniel-modelo` (modelo), `frontend1-daniel-informe` (informe) y `frontend1-daniel-correcciones` (correcciones)

| Área | Tarea |
|---|---|
| NLP | Vectorizador TF-IDF con n-gramas de palabras y de caracteres; ruido simulado |
| Machine learning | Naive Bayes multinomial; análisis de errores del modelo final |
| Aplicación | Búsqueda por texto y por voz, resultado, «¿Era esta?», carga por archivo, base de React y diseño para todos los tamaños de pantalla |

> **Con qué datos están medidos los resultados.** El catálogo real todavía no existe. Todo se
> midió con las 10 canciones inventadas de `data/ejemplo/letras_ejemplo.csv`: 104 fragmentos
> para entrenar y 26 para probar, con la división de `docs/informe_backend1.md` (sección 6.3).
> Cada fragmento de prueba vale casi 4 puntos, así que las diferencias pequeñas no significan
> nada. Estas cifras indican qué revisar, no cómo se comportará el modelo con canciones
> reales. Hay que repetirlas con el catálogo real.

---

## 1. NLP: vectorizador TF-IDF

Código: `src/nlp/vectorizador.py`. Parámetros: `params.yaml`. Pruebas: `tests/test_vectorizador.py`.

### 1.1 Cómo funciona

1. **TF (frecuencia en el fragmento):** cuántas veces aparece cada n-grama.
2. **IDF (rareza en el catálogo):** un n-grama de pocos fragmentos pesa más que uno de casi
   todos. Así «caja azul» señala una canción y «mi amor» casi ninguna.
3. **Vector de largo 1:** cada fragmento se normaliza para que los cortos y los largos sean
   comparables.

### 1.2 Parámetros

| Parámetro | Valor | Qué hace y por qué |
|---|---|---|
| `analyzer` | `word` | Corta en palabras. `char_wb` corta en caracteres dentro de cada palabra. |
| `ngram_range` | `[1, 2]` | Palabras sueltas y pares de palabras. Con `char_wb`, `[3, 5]`. |
| `max_features` | 20000 | Tamaño máximo del vocabulario. Con los datos de ejemplo no influye: el vocabulario llega a 193 n-gramas con palabras 1, 527 con palabras 1–2 y 1.874 con caracteres 3–5. Hay que revisarlo con el catálogo real, sobre todo con caracteres. |
| `min_df` | 1 | Frecuencia mínima. Basta un fragmento, porque una frase puede salir una sola vez en una canción y ser justo la que la identifica. |
| `max_df` | 0,5 | Frecuencia máxima. Quita lo que está en más de la mitad de los fragmentos. Con lematización, «la», «los» y «las» se vuelven «el», y esa es la única palabra que quita en los datos de ejemplo. |
| `sublinear_tf` | `true` | Usa 1 + log(tf): repetir una palabra 5 veces no vale 5 veces más. |

Las palabras de una letra («y», «a», «o») no entran al vocabulario de palabras: es el
comportamiento por defecto de `TfidfVectorizer`, y no se cambió.

### 1.3 Qué n-gramas se comparan

| Variante | Ejemplo con «caja azul» | A favor | En contra |
|---|---|---|---|
| Palabras 1 | `caja`, `azul` | Simple, vocabulario pequeño | Pierde el orden de las palabras |
| Palabras 1–2 | además `caja azul` | Conserva el orden | Vocabulario más grande |
| Caracteres 3–5 | ` ca`, `caj`, `aja`, `azu`, `zul`… | Si una letra está mal, solo se pierden algunos pedazos de la palabra | Vocabulario mucho más grande; no distingue tan bien las frases |

El enunciado pide comparar al menos unigramas contra unigramas + bigramas. Los caracteres se
agregaron porque la aplicación recibe texto dictado o escrito de memoria, con errores. Los
experimentos (`src/models/experiments.py`) comparan ahora **12 variantes por modelo**: reducción
(2) × stop words (2) × n-gramas (3).

Acierto top-1 en validación cruzada de 5 particiones, solo sobre entrenamiento. Cada celda es la
mejor de las 4 combinaciones de reducción y stop words:

| Modelo | Palabras 1 | Palabras 1–2 | Caracteres 3–5 |
|---|---|---|---|
| KNN | **70,3 %** | 68,4 % | 68,3 % |
| Naive Bayes | 65,4 % | 66,4 % | 66,5 % |

Las diferencias son de muy pocos fragmentos: no permiten afirmar que una variante sea mejor. La
elección final debe salir de estos mismos experimentos con el catálogo real.

### 1.4 Cómo cambiar los n-gramas

En `params.yaml`, cambia `vectorizador.ngram_range` (con `analyzer: char_wb`, usa `[3, 5]`) y
reentrena:

```bash
python -m src.pipeline --rapido
```

---

## 2. NLP: ruido simulado

Código: `src/data/ruido.py`. Parámetros: sección `ruido` de `params.yaml`. Pruebas: `tests/test_ruido.py`.

En la aplicación nadie escribe la letra exacta. Medir solo con fragmentos limpios daría una idea
demasiado optimista, así que la **prueba con errores** usa los mismos fragmentos de prueba,
estropeados a propósito.

| Error | Qué simula | Cantidad |
|---|---|---|
| `quitar_palabras` | Se recuerda el verso a medias. Nunca baja de 3 palabras, el mínimo de la API. | 20 % de las palabras |
| `borrar_tildes` | Casi nadie las escribe. Conserva la «ñ». | Todas |
| `cambiar_letras` | Faltas de ortografía y errores al dictar: b↔v, c→s, s→z, z→s, g↔j, y↔i. | 20 % de esas letras |

Ejemplos reales:

| Original | Con errores |
|---|---|
| guardé tu risa en una caja azul | juarde tu risa en una azul |
| el tren de medianoche no se detiene | tren de medianoche no ze detiene |
| Las luces del puerto me hablan de ti | Laz del me hablan de ti |

| Decisión | Justificación |
|---|---|
| Letras que suenan parecido, no al azar | Se parece más a los errores reales en español. |
| Semilla fija (`datos.semilla`) | La prueba estropea siempre igual los mismos fragmentos, así dos entrenamientos se pueden comparar. |
| `prueba_con_errores` en `metrics.json` | Tiene las mismas métricas que `prueba_limpia`, para poder compararlas. |

**Limitaciones:** la tabla de letras es simple, por ejemplo cambia la «c» por «s» también donde
suena /k/. Además, el ruido simulado no reemplaza la prueba con micrófono real, que sigue pendiente.

---

## 3. Machine learning: Naive Bayes

Código: `src/models/nb.py`. Pruebas: `tests/test_nb.py`. Reproducir: `python -m src.models.nb`.

### 3.1 Cómo funciona por dentro

1. **Al entrenar**, por cada canción suma los pesos TF-IDF de cada n-grama en sus fragmentos y
   los convierte en probabilidades: qué tan típico es ese n-grama de esa canción.
2. **Para un fragmento nuevo**, cada canción parte de su probabilidad inicial (la proporción de
   fragmentos que tiene) y suma, por cada n-grama del fragmento, su peso TF-IDF por el logaritmo
   de su probabilidad en esa canción. Se usan logaritmos porque multiplicar muchas
   probabilidades chicas da un número casi cero.
3. **Gana la canción con el mayor total.** `predict_proba` convierte los totales en
   probabilidades que suman 1.

**Por qué «ingenuo»:** supone que los n-gramas son independientes entre sí. En una letra no es
cierto, pero alcanza para decidir qué canción es la más probable.

**Por qué multinomial:** está hecho para conteos, y TF-IDF son conteos con peso.

**Por qué es adecuado aquí:** cada canción es una clase con palabras propias. Da una probabilidad
a todas las canciones, así que las 5 candidatas salen directamente. Además, no compara contra
cada fragmento del catálogo al predecir, como KNN, sino que usa una tabla por canción.

### 3.2 Ajuste de `alpha`

`alpha` es el suavizado: se suma a cada n-grama de cada canción, como si lo hubiéramos visto
alguna vez. Sin eso, una sola palabra que nunca salió en una canción dejaría su probabilidad en
cero. Con `alpha` chico el modelo confía más en lo que vio; con `alpha` grande las canciones se
parecen más entre sí.

Validación cruzada de 5 particiones sobre entrenamiento, con lematización y solo muletillas
(`params.yaml`):

| N-gramas | α = 0,01 | α = 0,1 | α = 0,5 | α = 1 |
|---|---|---|---|---|
| Palabras 1 | 65,4 % | 62,6 % | 55,9 % | 47,2 % |
| Palabras 1–2 | **66,4 %** | 65,5 % | 64,5 % | 50,1 % |
| Caracteres 3–5 | 65,4 % | 64,5 % | 59,7 % | 53,0 % |

Con `alpha` grande el acierto baja en todas las variantes. El mejor es 0,01, el más chico de la
grilla, así que con el catálogo real conviene probar también valores menores.

Con esa combinación, en prueba: **top-1 69,2 %, top-5 80,8 %, artista 73,1 %**.

### 3.3 Comparación con el resto

Mejor combinación de cada modelo según la validación cruzada. Con errores es el promedio de 20
pasadas con distinta semilla.

| Modelo | Top-1 | Top-5 | Artista | Top-1 con errores | Top-5 con errores |
|---|---|---|---|---|---|
| **KNN** (k = 1, stem, muletillas, palabras 1): el que eligen los experimentos | **69,2 %** | 84,6 % | 73,1 % | **63,1 %** | 86,5 % |
| Naive Bayes (α = 0,01, lema, lista de spaCy, caracteres 3–5) | 53,8 % | 88,5 % | 61,5 % | 50,6 % | 80,4 % |
| Búsqueda literal | 73,1 % | 84,6 % | 76,9 % | 58,1 % | 85,2 % |
| Siempre la misma canción | 15,4 % | 61,5 % | 26,9 % | 15,4 % | 61,5 % |

- **Naive Bayes y la selección:** la variante con mejor validación cruzada (66,5 %) acierta 53,8 %
  en prueba, mientras que con palabras llega a 69,2 %. Con tan pocos datos, la validación cruzada
  no separa bien las variantes.
- **Búsqueda literal:** con texto limpio gana por un fragmento, lo que no permite concluir nada.
  Con errores se invierte. Era la hipótesis pendiente en `docs/informe_backend1.md` (sección 6.4),
  y hay que confirmarla con el catálogo real.

---

## 4. Machine learning: análisis de errores

Código: `notebooks/02_errores.ipynb`, `src/models/errores.py`. Pruebas: `tests/test_errores.py`.

El notebook entrena el modelo que eligen los experimentos, y usa el catálogo real por sí solo en
cuanto exista `data/processed/fragmentos.csv`.

### 4.1 Dónde falla

El modelo final falla en **8 de los 26** fragmentos de prueba:

- Todos los errores caen en 5 de las 10 canciones.
- En 4 de los 8, la canción correcta sí está entre las 5 candidatas.
- Con menos palabras acierta menos: 50,0 % con 3 palabras contra 69,2 % con 6.

### 4.2 Por qué falla

Se comparó lo que vio el modelo (el texto después del NLP) con el fragmento más parecido de cada
canción.

| Fragmento | Eligió | Qué pasó |
|---|---|---|
| contando las olas que no van | Bailando Contigo | «olas» no aparece en entrenamiento; gana por «van» y «las» |
| olas que no van a volver | Bailando Contigo | «olas» tampoco; gana por «van» |
| la escondí debajo de mi cama | Calle de Arena | «debajo» y «cama» son desconocidas; «escondí» y «se esconde» dan la misma raíz |
| y un plato de pescado para | Ventanas Abiertas | «plato» y «pescado» son desconocidas; el stem convierte «para» en «par», como en «de par en par» |
| me espera con la mesa servida | Río Abajo | Casi un empate: 0,72 con su canción y 0,74 con «en la orilla me esperan con» |
| lleva tu nombre pintado en el | Domingo Gris (mismo artista) | Parecido 0,00 con los fragmentos de su canción |
| la abro despacio y vuelve la | Corazón de Tren | «abro» y «despacio» son desconocidas; casi un empate: 0,35 contra 0,38 |
| pero hoy me quedo pensando en | Luna Tardía | «pensando» es desconocida; quedan palabras comunes como «hoy» |

Las causas, de mayor a menor peso:

1. **Las palabras que identifican la canción no están en entrenamiento.** Los 8 errores tienen
   palabras fuera del vocabulario. Con más fragmentos por canción debería bajar; hay que comprobarlo.
2. **Sin esas palabras deciden las comunes**, como «van» o «las».
3. **Hay frases que dos canciones casi comparten.**
4. **El stem a veces junta palabras distintas**, como «para» y «par».

### 4.3 El aviso de confianza baja no funciona

La aplicación avisa «No la reconozco con seguridad» si la probabilidad queda por debajo de 30 %
(`umbral_confianza_baja`). En esta prueba, ningún error da el aviso:

| Señal | En aciertos | En errores | Errores con aviso |
|---|---|---|---|
| Probabilidad con KNN k = 1 | 100 % | 100 % | 0 de 8 |
| Probabilidad con Naive Bayes | 98 % | 83 % | 0 de 12 |
| Parecido con el catálogo (KNN), promedio | 0,71 | 0,51 | 7 de 8 si se avisa por debajo de 0,6, a costa de 3 de los 18 aciertos |

### 4.4 Con los errores del usuario

| Prueba | KNN, palabras 1 | KNN, caracteres 3–5 | Naive Bayes, palabras 1 | Naive Bayes, caracteres 3–5 |
|---|---|---|---|---|
| Sin errores | 69,2 % | 69,2 % | 69,2 % | 53,8 % |
| Palabras de menos | 67,7 % | 64,6 % | 64,6 % | 55,2 % |
| Sin tildes | 69,2 % | 69,2 % | 65,4 % | 50,0 % |
| Letras cambiadas | 64,8 % | 68,1 % | 58,7 % | 52,3 % |
| Todos a la vez | 63,1 % | 62,9 % | 51,7 % | 50,6 % |

- **Lo que más pesa en el modelo final son las letras cambiadas.**
- **Los caracteres toleran mejor las letras cambiadas**, pero no siempre ganan: con todo junto
  empatan en KNN. En Naive Bayes pierden mucho menos, pero parten más abajo.
- **Las tildes importan según la reducción.** Con stem no cambian el acierto del modelo final. Con
  lema, Naive Bayes baja, porque spaCy las necesita: «está» da «estar», pero «esta» da «este».

### 4.5 Qué conviene hacer

1. Volver a ejecutar el notebook con el catálogo real y reescribir sus conclusiones.
2. Basar `confianza_baja` en el parecido, no en la probabilidad (`backend/app/prediccion.py`), y
   ajustar el corte con datos reales. Si queda KNN con k = 1, hoy ese aviso no funciona.
3. Mirar también `prueba_con_errores` al elegir el modelo: los experimentos eligen solo con texto limpio.
4. Mantener las 5 candidatas y pedir fragmentos largos, como ya hace la pantalla de resultado.

---

## 5. Aplicación

Código: `frontend/`. React 19, React Router 7 y Vite 8, con versiones fijas en `package.json`.

| Pantalla o pieza | Qué hace |
|---|---|
| `pages/Buscar.jsx`, `components/Microfono.jsx` | Micrófono y campo de texto en una sola vista; lo dictado se escribe solo en el campo |
| `pages/Resultado.jsx` | Canción, artista, probabilidad, otras candidatas, frase que coincide y aviso de confianza baja |
| `components/EraEsta.jsx` | Responder si era la canción, con sesión |
| `components/UltimasBusquedas.jsx` | Las 3 búsquedas más recientes del usuario |
| `pages/Archivo.jsx` | Subir un .csv o .txt, ver los resultados y descargarlos en CSV |
| `App.jsx`, `api/cliente.js`, `sesion/`, `tema/` | Rutas, cliente de la API, sesión y tema claro y oscuro |

La base de React le tocaba a Frontend 2, pero hacía falta para empezar.

| Decisión | Justificación |
|---|---|
| Web Speech API en el navegador, con idioma fijo `es-ES` | No necesita servidor de voz. Chrome en Latinoamérica reporta `es-419`, que no todos los servicios de reconocimiento aceptan. |
| Lo dictado se agrega al final del campo, y hay un botón «Borrar» | No se pierde lo escrito. Para repetir una toma, primero se borra. |
| El campo no se edita mientras escucha | Lo que llega del reconocimiento pisaría lo que se escribe. |
| Origen «voz» si se usó el micrófono | La base guarda el origen, y `usuarios_reales` mide el acierto por origen. |
| Las reglas del texto y del archivo las valida solo la API | Evita mantenerlas en dos lugares; la pantalla muestra el mensaje de la API. |
| La búsqueda viaja en `location.state` | El resultado sigue ahí al recargar o volver atrás, sin consultar de nuevo la API. |
| Sin sesión, «¿Era esta?» invita a ingresar y guarda el resultado | Para volver a él después de ingresar. |
| Si la búsqueda no es del usuario actual, se repite antes de responder | La API solo deja responder las búsquedas propias. |
| CSV con marca BOM | Excel lee bien las tildes. |
| Medidas en `rem`; el texto base crece desde 1920 px de ancho | En monitores grandes todo crece junto, y respeta el tamaño de letra del navegador. |
| Menú en su propia fila hasta 900 px; filas de la tabla como tarjetas | Nada obliga a mover la página de lado en tablet y celular. |
| Logo en SVG sin fondo, con la nota en `currentColor` | Se ve nítido en cualquier tamaño y cambia de color con el tema. |

**Cómo se probó:** el frontend no tiene pruebas automatizadas. Se probó en el navegador contra la
API real: búsqueda, errores de la API, resultado, archivo y tema. «¿Era esta?» se probó de punta a
punta con la pantalla de ingreso de Frontend 2: sin sesión lleva a ingresar o crear la cuenta,
vuelve al resultado, y la respuesta se puede cambiar en el historial. La voz se probó con un
reconocedor simulado. También se midió que no haya desbordes en 138 combinaciones de ancho y estado
de pantalla, de 280 a 3840 px.

**Limitaciones:**

- **El micrófono real no está probado.**
- La búsqueda por voz solo funciona en navegadores con Web Speech API, como Chrome y Edge, y con internet.
- «¿Era esta?» no deja elegir la canción correcta, como proponía el reparto, porque la API solo guarda sí o no.

---

## 6. Pruebas automatizadas

```bash
python -m pytest -q
```

| Archivo | Qué cubre |
|---|---|
| `test_vectorizador.py` | Parámetros de `params.yaml`, n-gramas de palabras y caracteres, `max_features`, `max_df`, reentrenar con otros n-gramas |
| `test_ruido.py` | Cada error, mínimo de palabras, «ñ», mayúsculas, misma salida con la misma semilla |
| `test_nb.py` | Pasos del pipeline, suavizado, efecto de `alpha`, grilla, serialización, Naive Bayes dentro de `Predictor` |
| `test_errores.py` | Tablas de errores, candidatas iguales a las de la aplicación, explicación de cada error |

---

## 7. Uso de asistentes de IA

Se usó Claude (Anthropic), con Claude Code, para proponer y escribir código, pruebas, el notebook y
este informe, y para ejecutar las comprobaciones. Los commits de los pull requests #7 y #9 llevan
la línea `Co-Authored-By: Claude`. Los de #11 (este informe) y #14 (correcciones) se hicieron con la
misma ayuda, aunque no lleven esa línea.
