"""Entrenamiento del modelo y formato de models/model.joblib."""

from datetime import date
from pathlib import Path

import joblib
from sklearn.pipeline import Pipeline

from src.config import RAIZ

MODELO_PATH = RAIZ / "models" / "model.joblib"
METRICAS_PATH = RAIZ / "models" / "metrics.json"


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
