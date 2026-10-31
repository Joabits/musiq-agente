"""python -m src.pipeline: entrena, guarda model.joblib y escribe metrics.json."""

import copy
import json

import pandas as pd
import pytest

from backend.app.prediccion import Predictor
from src import pipeline
from src.config import cargar_params
from src.modelo_provisional import datos_de_ejemplo


@pytest.fixture
def params(tmp_path):
    p = copy.deepcopy(cargar_params())
    p["entrenamiento"]["datos"] = str(tmp_path / "no-existe.csv")
    p["vectorizador"]["max_df"] = 1.0
    return p


def test_sin_datos_reales_usa_los_de_ejemplo(params):
    datos, origen = pipeline.cargar_datos(params)
    assert origen == "ejemplo"
    assert len(datos) == len(datos_de_ejemplo())


def test_cada_cancion_tiene_fragmentos_de_prueba(params):
    datos, _ = pipeline.cargar_datos(params)
    por_cancion = datos.groupby("etiqueta")["particion"].agg(set)
    assert all(p == {"train", "test"} for p in por_cancion)


def test_respeta_la_particion_de_los_datos_reales(params, tmp_path):
    ruta = tmp_path / "fragmentos.csv"
    pd.DataFrame(datos_de_ejemplo()).assign(particion="train").to_csv(ruta, index=False)
    params["entrenamiento"]["datos"] = str(ruta)
    datos, origen = pipeline.cargar_datos(params)
    assert origen == "reales"
    assert set(datos["particion"]) == {"train"}


def test_modo_completo_compara_las_variantes(params):
    _, metricas = pipeline.entrenar(params=params)
    assert metricas["modo"] == "completo"
    assert len(metricas["variantes"]) == 16
    assert metricas["modelo"] == metricas["variantes"][0]["modelo"]


def test_main_rapido_guarda_un_modelo_que_carga_la_api(monkeypatch, tmp_path, params):
    monkeypatch.setattr(pipeline, "MODELO_PATH", tmp_path / "model.joblib")
    monkeypatch.setattr(pipeline, "METRICAS_PATH", tmp_path / "metrics.json")
    monkeypatch.setattr(pipeline, "cargar_params", lambda: params)
    pipeline.main(["--rapido"])

    metricas = json.loads((tmp_path / "metrics.json").read_text(encoding="utf-8"))
    assert (metricas["modo"], metricas["datos"], metricas["canciones"]) == ("rapido", "ejemplo", 6)
    assert set(metricas["prueba_limpia"]) == {"top1", "top5", "artista"}
    predictor = Predictor.cargar(tmp_path / "model.joblib", umbral_confianza_baja=0.3)
    assert predictor.predecir("guardé tu risa en una caja azul")["titulo"] == "Ventana Azul"
