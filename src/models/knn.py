"""Identificación de canciones con KNN (k vecinos más cercanos).

Cómo funciona por dentro:
1. Cada fragmento del catálogo se convierte en un vector TF-IDF.
2. Para un fragmento nuevo se calcula su vector y la distancia coseno contra
   TODOS los fragmentos del catálogo (KNN no "aprende" parámetros: guarda los
   vectores y compara al predecir).
3. Se toman los k fragmentos más cercanos y cada uno vota por su canción.
   Con weights="distance" vota más fuerte el que está más cerca.
4. La "probabilidad" de cada canción es su parte de los votos.

Por qué KNN sirve aquí: el usuario escribe un pedazo de una letra que SÍ está
en el catálogo, así que buscar el fragmento más parecido es exactamente el
problema. Además da gratis la "frase que más se parece" (el vecino más
cercano), que muestra la pantalla de resultado.

Por qué distancia coseno: compara la dirección de los vectores y no su largo,
así un fragmento de 4 palabras puede parecerse a uno de 6.
"""

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline

from src.models.datos_ejemplo import separar_etiqueta
from src.nlp.tokenizacion import normalizar_y_tokenizar

SEMILLA = 42


def crear_vectorizador(ngramas: tuple[int, int] = (1, 2)) -> TfidfVectorizer:
    """TF-IDF provisional con la normalización y tokenización de src/nlp.

    Cuando estén las stop words y la lematización (Victor) y los parámetros
    finales de TF-IDF (Daniel), se cambia aquí y KNN no cambia.
    """
    return TfidfVectorizer(
        tokenizer=normalizar_y_tokenizar,
        lowercase=False,      # normalizar ya pasa a minúsculas
        token_pattern=None,   # se usa nuestro tokenizador, no la regex de sklearn
        ngram_range=ngramas,
        sublinear_tf=True,    # 1 + log(tf): una palabra repetida no domina
    )


def crear_knn(k: int = 5, pesos: str = "distance", ngramas: tuple[int, int] = (1, 2)) -> Pipeline:
    return Pipeline([
        ("tfidf", crear_vectorizador(ngramas)),
        # brute: con distancia coseno sobre vectores dispersos es la única opción
        # exacta, y con un catálogo de miles de fragmentos es rápida.
        ("knn", KNeighborsClassifier(
            n_neighbors=k, weights=pesos, metric="cosine", algorithm="brute"
        )),
    ])


def buscar_hiperparametros(fragmentos, etiquetas, pliegues: int = 3) -> GridSearchCV:
    """Ajusta k, los pesos y los n-gramas con validación cruzada estratificada.

    Estratificada: cada pliegue tiene fragmentos de todas las canciones.
    Solo se usa el conjunto de entrenamiento; la prueba no se toca.
    """
    busqueda = GridSearchCV(
        crear_knn(),
        param_grid={
            "knn__n_neighbors": [1, 3, 5, 7, 9],
            "knn__weights": ["uniform", "distance"],
            "tfidf__ngram_range": [(1, 1), (1, 2)],
        },
        cv=StratifiedKFold(n_splits=pliegues, shuffle=True, random_state=SEMILLA),
        scoring="accuracy",
        n_jobs=1,
    )
    busqueda.fit(fragmentos, etiquetas)
    return busqueda


def top_k(modelo: Pipeline, textos, k: int = 5) -> list[list[tuple[str, float]]]:
    """Las k canciones candidatas de cada texto, de la mejor a la peor.

    KNN solo da probabilidad > 0 a las canciones de sus k vecinos: con
    n_neighbors=1 habría una sola candidata. Para completar las 5 candidatas,
    las canciones se ordenan primero por probabilidad y, a igual probabilidad
    (por ejemplo 0), por la distancia a su fragmento más cercano. Así las
    candidatas extra son las canciones más parecidas, no unas al azar.
    """
    probabilidades = modelo.predict_proba(textos)
    clases = modelo.classes_
    vectores = modelo.named_steps["tfidf"].transform(textos)
    knn = modelo.named_steps["knn"]
    # Distancia a TODOS los fragmentos del catálogo, de cerca a lejos.
    distancias, indices = knn.kneighbors(vectores, n_neighbors=knn.n_samples_fit_)
    # _y: atributo interno de sklearn con el índice de clase de cada fragmento
    # guardado (no hay uno público equivalente).
    etiqueta_de = knn._y

    resultado = []
    for fila, dist, idx in zip(probabilidades, distancias, indices, strict=True):
        mas_cercana = np.full(len(clases), np.inf)
        for d, i in zip(dist, idx, strict=True):
            c = etiqueta_de[i]
            mas_cercana[c] = min(mas_cercana[c], d)
        # lexsort ordena por la última clave primero: probabilidad desc, distancia asc.
        orden = np.lexsort((mas_cercana, -fila))[:k]
        resultado.append([(clases[i], float(fila[i])) for i in orden])
    return resultado


def predecir(modelo: Pipeline, fragmentos_catalogo: list[str], texto: str, k: int = 5) -> dict:
    """Resultado de una búsqueda con el formato que usa la API y el historial.

    `fragmentos_catalogo` son los mismos fragmentos con los que se entrenó,
    en el mismo orden: se usan para devolver la frase que más se parece.
    """
    candidatas = top_k(modelo, [texto], k)[0]
    vector = modelo.named_steps["tfidf"].transform([texto])
    distancias, indices = modelo.named_steps["knn"].kneighbors(vector, n_neighbors=1)

    mejor, probabilidad = candidatas[0]
    cancion, artista = separar_etiqueta(mejor)
    return {
        "cancion": cancion,
        "artista": artista,
        "probabilidad": round(probabilidad, 4),
        "modelo": "knn",
        "frase_coincidente": fragmentos_catalogo[indices[0][0]],
        # similitud coseno = 1 - distancia coseno (1 = idéntica). Permite mostrar
        # "la frase coincide en un 93 %" en la pantalla de resultado.
        "similitud_frase": round(1 - float(distancias[0][0]), 4),
        "candidatas": [
            {"cancion": c, "artista": a, "probabilidad": round(p, 4)}
            for c, a, p in ((*separar_etiqueta(e), p) for e, p in candidatas[1:])
        ],
    }
