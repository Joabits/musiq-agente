"""Entrenamiento del modelo con un solo comando y formato de models/model.joblib.

    python -m src.pipeline            # experimentos, modelo ganador y métricas
    python -m src.pipeline --rapido   # sin experimentos: la configuración de params.yaml

Lee los fragmentos de `entrenamiento.datos` (params.yaml). Mientras no exista ese
archivo usa las canciones inventadas de src/modelo_provisional.py.
"""

import argparse
import copy
import json
import logging
import random
from datetime import date
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.pipeline import Pipeline

from src.config import RAIZ, cargar_params
from src.data.ruido import con_ruido
from src.models.experiments import experimentar, modelos, pipeline_ganador, vectorizador
from src.models.lineas_base import BusquedaLiteral, siempre_la_misma_cancion
from src.nlp.preprocessing import TextPreprocessor

MODELO_PATH = RAIZ / "models" / "model.joblib"
METRICAS_PATH = RAIZ / "models" / "metrics.json"

log = logging.getLogger(__name__)


def empaquetar(
    pipeline: Pipeline,
    nombre: str,
    fragmentos: list[str],
    etiquetas: list[str],
    catalogo: dict[str, dict],
) -> dict:
    """Lo que guarda model.joblib y carga la API.

    El pipeline debe tener los pasos "prep", "tfidf" y "modelo". Los vectores de los
    fragmentos de entrenamiento se guardan para buscar la frase que más se parece.
    """
    return {
        "pipeline": pipeline,
        "nombre": nombre,
        "entrenado_en": date.today().isoformat(),
        "catalogo": catalogo,
        "fragmentos": fragmentos,
        "etiquetas": etiquetas,
        "vectores": pipeline[:-1].transform(fragmentos),
    }


def guardar(artefacto: dict, ruta: str | Path = MODELO_PATH) -> Path:
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(artefacto, ruta)
    return ruta


def cargar_datos(params: dict) -> tuple[pd.DataFrame, str]:
    """Fragmentos con titulo, artista, fragmento y particion ("train" o "test")."""
    ruta = RAIZ / params["entrenamiento"]["datos"]
    if ruta.exists():
        datos, origen = pd.read_csv(ruta), "reales"
    else:
        from src.modelo_provisional import datos_de_ejemplo

        log.warning("No existe %s: se entrena con las canciones de ejemplo", ruta)
        datos, origen = pd.DataFrame(datos_de_ejemplo()), "ejemplo"
    if "particion" not in datos:
        datos["particion"] = dividir_por_cancion(datos, params)
    datos["etiqueta"] = datos["titulo"] + " — " + datos["artista"]
    return datos, origen


def dividir_por_cancion(datos: pd.DataFrame, params: dict) -> list[str]:
    """80 / 20 dentro de cada canción: todas están en el catálogo y se evalúan con
    fragmentos que el modelo no vio."""
    azar = random.Random(params["datos"]["semilla"])
    particion = ["train"] * len(datos)
    for _, indices in datos.groupby(["titulo", "artista"]).groups.items():
        indices = list(indices)
        azar.shuffle(indices)
        n_test = max(1, round(len(indices) * params["datos"]["test_size"]))
        for i in indices[:n_test]:
            particion[datos.index.get_loc(i)] = "test"
    return particion


def ajustar_a_los_datos(params: dict, etiquetas: pd.Series) -> dict:
    """Con pocos fragmentos por canción, menos particiones y k que quepan en ellas."""
    params = copy.deepcopy(params)
    cv = min(params["experimentos"]["cv"], int(etiquetas.value_counts().min()))
    params["experimentos"]["cv"] = cv
    por_particion = len(etiquetas) * (cv - 1) // max(cv, 1)
    params["modelos"]["knn"]["k"] = [k for k in params["modelos"]["knn"]["k"] if k <= por_particion]
    return params


def _parecido_por_cancion(pipeline: Pipeline, textos: list[str], artefacto: dict) -> np.ndarray:
    """Coseno de cada texto con el fragmento más parecido de cada canción, como en la API."""
    etiquetas = np.asarray(artefacto["etiquetas"])
    indices = [np.flatnonzero(etiquetas == c) for c in pipeline.classes_]
    parecido = np.zeros((len(textos), len(indices)))
    for inicio in range(0, len(textos), 256):  # por lotes: la matriz densa no crece sin límite
        lote = slice(inicio, inicio + 256)
        similitudes = (pipeline[:-1].transform(textos[lote]) @ artefacto["vectores"].T).toarray()
        parecido[lote] = np.stack([similitudes[:, i].max(axis=1) for i in indices], axis=1)
    return parecido


def evaluar(
    pipeline: Pipeline,
    prueba: pd.DataFrame,
    catalogo: dict[str, dict],
    artefacto: dict | None = None,
) -> dict:
    """Acierto top-1, top-5 y de artista sobre los fragmentos de prueba.

    Las candidatas se ordenan como en la API: a igual probabilidad, primero la canción con
    la frase más parecida (necesita `artefacto`). Sin él, como en las líneas base, una
    canción con probabilidad 0 no cuenta como candidata.
    """
    textos = prueba["fragmento"].tolist()
    probabilidades = pipeline.predict_proba(textos)
    if artefacto is not None:
        desempate, validas = _parecido_por_cancion(pipeline, textos, artefacto), True
    else:
        desempate, validas = np.zeros_like(probabilidades), probabilidades > 0
    orden = np.lexsort((-desempate, -probabilidades), axis=1)[:, :5]
    top5 = pipeline.classes_[orden]
    candidatas = np.broadcast_to(validas, probabilidades.shape)[
        np.arange(len(textos))[:, None], orden
    ]
    reales = prueba["etiqueta"].to_numpy()[:, None]
    artista = [catalogo[p]["artista"] for p in top5[:, 0]]
    return {
        "top1": float(np.mean(top5[:, 0] == reales[:, 0])),
        "top5": float(np.mean(((top5 == reales) & candidatas).any(axis=1))),
        "artista": float(np.mean(np.asarray(artista) == prueba["artista"].to_numpy())),
    }


def medir_lineas_base(
    train: pd.DataFrame, test: pd.DataFrame, catalogo: dict[str, dict]
) -> dict[str, dict]:
    """Las líneas base con la misma prueba y las mismas métricas que el modelo."""
    x, y = train["fragmento"].tolist(), train["etiqueta"].tolist()
    return {
        "siempre_la_misma": evaluar(siempre_la_misma_cancion().fit(x, y), test, catalogo),
        "busqueda_literal": evaluar(BusquedaLiteral().fit(x, y), test, catalogo),
    }


def entrenar(rapido: bool = False, params: dict | None = None) -> tuple[dict, dict]:
    """Devuelve (artefacto para model.joblib, métricas para metrics.json)."""
    params = params or cargar_params()
    datos, origen = cargar_datos(params)
    train, test = datos[datos["particion"] == "train"], datos[datos["particion"] == "test"]
    params = ajustar_a_los_datos(params, train["etiqueta"])
    catalogo = {
        fila.etiqueta: {"titulo": fila.titulo, "artista": fila.artista}
        for fila in datos.drop_duplicates("etiqueta").itertuples()
    }

    variantes = []
    if rapido or params["experimentos"]["cv"] < 2:
        config = params["entrenamiento"]["rapido"]
        modelo = modelos(params)[config["modelo"]][0].set_params(**config["parametros"])
        pipeline = Pipeline([
            ("prep", TextPreprocessor(params["nlp"]["reduccion"], params["nlp"]["stopwords"])),
            ("tfidf", vectorizador(params).set_params(
                ngram_range=tuple(params["vectorizador"]["ngram_range"]))),
            ("modelo", modelo),
        ])
        nombre = config["modelo"]
    else:
        resultados = experimentar(train["fragmento"].tolist(), train["etiqueta"].tolist(), params)
        variantes = json.loads(resultados.to_json(orient="records"))
        pipeline = pipeline_ganador(resultados, params)
        nombre = resultados.iloc[0]["modelo"]

    pipeline.fit(train["fragmento"].tolist(), train["etiqueta"].tolist())
    artefacto = empaquetar(
        pipeline, nombre, train["fragmento"].tolist(), train["etiqueta"].tolist(), catalogo
    )
    metricas = {
        "modelo": nombre,
        "entrenado_en": artefacto["entrenado_en"],
        "modo": "rapido" if not variantes else "completo",
        "datos": origen,
        "canciones": len(catalogo),
        "fragmentos": {"train": len(train), "test": len(test)},
        "prueba_limpia": evaluar(pipeline, test, catalogo, artefacto),
        "lineas_base": medir_lineas_base(train, test, catalogo),
        "prueba_con_errores": evaluar(
            pipeline,
            test.assign(fragmento=con_ruido(test["fragmento"].tolist(), params)),
            catalogo,
            artefacto,
        ),
        "variantes": variantes,
    }
    return artefacto, metricas


def main(argumentos: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Entrena el modelo y escribe sus métricas.")
    parser.add_argument("--rapido", action="store_true", help="sin experimentos (segundos)")
    args = parser.parse_args(argumentos)

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    artefacto, metricas = entrenar(rapido=args.rapido)
    ruta_modelo = guardar(artefacto, Path(MODELO_PATH))
    ruta_metricas = Path(METRICAS_PATH)
    ruta_metricas.write_text(json.dumps(metricas, ensure_ascii=False, indent=2), encoding="utf-8")
    prueba = metricas["prueba_limpia"]
    log.info(
        "Modelo %s (%s, datos %s): top-1 %.0f %%, top-5 %.0f %%, artista %.0f %%",
        metricas["modelo"], metricas["modo"], metricas["datos"],
        100 * prueba["top1"], 100 * prueba["top5"], 100 * prueba["artista"],
    )
    log.info("Guardado en %s y %s", ruta_modelo, ruta_metricas)


if __name__ == "__main__":
    main()
