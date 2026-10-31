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
problema.

Por qué distancia coseno: compara la dirección de los vectores y no su largo,
así un fragmento de 4 palabras puede parecerse a uno de 6.

El pipeline tiene los pasos "prep", "tfidf" y "modelo" que espera model.joblib, y
todos sus parámetros salen de params.yaml. El preprocesamiento es TextPreprocessor,
el mismo del entrenamiento y de la API.
"""

import numpy as np
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.pipeline import Pipeline

from src.config import cargar_params
from src.models.experiments import modelos, vectorizador
from src.nlp.preprocessing import TextPreprocessor


def crear_knn(
    params: dict | None = None,
    k: int = 5,
    pesos: str = "distance",
    ngramas: tuple[int, int] | None = None,
) -> Pipeline:
    """Pipeline sin entrenar. Los n-gramas salen de params.yaml si no se indican."""
    params = params or cargar_params()
    nlp = params["nlp"]
    return Pipeline([
        ("prep", TextPreprocessor(nlp["reduccion"], nlp["stopwords"])),
        ("tfidf", vectorizador(params).set_params(
            ngram_range=ngramas or tuple(params["vectorizador"]["ngram_range"])
        )),
        ("modelo", modelos(params)["knn"][0].set_params(n_neighbors=k, weights=pesos)),
    ])


def buscar_hiperparametros(fragmentos, etiquetas, params: dict | None = None) -> dict:
    """Ajusta k, los pesos y los n-gramas con validación cruzada estratificada.

    Estratificada: cada pliegue tiene fragmentos de todas las canciones.
    Solo se usa el conjunto de entrenamiento; la prueba no se toca. Devuelve el
    pipeline entrenado con los mejores parámetros y su acierto en validación.
    """
    params = params or cargar_params()
    exp = params["experimentos"]
    base = crear_knn(params)
    # spaCy es lento: el texto se preprocesa una sola vez, fuera del grid.
    textos = base.named_steps["prep"].fit(fragmentos).transform(fragmentos)
    busqueda = GridSearchCV(
        Pipeline(base.steps[1:]),
        {
            "tfidf__ngram_range": [tuple(r) for r in exp["ngram_ranges"]],
            **modelos(params)["knn"][1],
        },
        cv=StratifiedKFold(exp["cv"], shuffle=True, random_state=params["datos"]["semilla"]),
        scoring=exp["scoring"],
    ).fit(textos, etiquetas)
    mejor = busqueda.best_params_
    pipeline = crear_knn(
        params,
        k=mejor["modelo__n_neighbors"],
        pesos=mejor["modelo__weights"],
        ngramas=mejor["tfidf__ngram_range"],
    ).fit(fragmentos, etiquetas)
    return {"pipeline": pipeline, "parametros": mejor, "top1_cv": busqueda.best_score_}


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
    vectores = modelo[:-1].transform(textos)
    knn = modelo.named_steps["modelo"]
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
