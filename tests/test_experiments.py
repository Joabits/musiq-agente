"""GridSearchCV sobre las 8 variantes y los 2 modelos, con las canciones de ejemplo."""

import copy

import pytest

from src.config import cargar_params
from src.modelo_provisional import CANCIONES
from src.models.experiments import experimentar, pipeline_ganador


@pytest.fixture(scope="module")
def datos():
    fragmentos = [f for _, _, partes in CANCIONES for f in partes]
    etiquetas = [titulo for titulo, _, partes in CANCIONES for _ in partes]
    return fragmentos, etiquetas


@pytest.fixture(scope="module")
def params():
    # Con 4 fragmentos por canción: 2 particiones, k chico y sin recortar vocabulario.
    p = copy.deepcopy(cargar_params())
    p["experimentos"]["cv"] = 2
    p["modelos"]["knn"]["k"] = [1, 2]
    p["vectorizador"]["max_df"] = 1.0
    return p


@pytest.fixture(scope="module")
def resultados(datos, params):
    return experimentar(*datos, params=params, n_jobs=1)


def test_compara_8_variantes_por_modelo(resultados):
    assert len(resultados) == 16
    assert resultados.groupby("modelo").size().to_dict() == {"knn": 8, "naive_bayes": 8}
    variantes = resultados[["reduccion", "stopwords", "ngram_range"]].drop_duplicates()
    assert len(variantes) == 8


def test_ordena_por_acierto_top1(resultados):
    aciertos = resultados["top1_cv"].tolist()
    assert aciertos == sorted(aciertos, reverse=True)
    assert all(0 <= a <= 1 for a in aciertos)


def test_pipeline_ganador_se_entrena_y_predice(resultados, datos, params):
    pipeline = pipeline_ganador(resultados, params).fit(*datos)
    assert list(pipeline.named_steps) == ["prep", "tfidf", "modelo"]
    assert pipeline.predict(["guardé tu risa en una caja azul"])[0] == "Ventana Azul"
