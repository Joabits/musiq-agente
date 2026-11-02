"""Métricas de evaluación del identificador de canciones y protocolo de las tres pruebas.

Por qué tres métricas:
- `top1`: proporción de fragmentos donde la primera canción sugerida es la correcta.
- `top5`: proporción donde la canción correcta aparece entre las 5 candidatas que
  muestra la pantalla de resultado (útil cuando dos canciones comparten frases).
- `artista`: proporción donde el artista de la primera sugerencia coincide con el real,
  aunque se confunda otra canción del mismo intérprete.

Por qué tres pruebas:
1. `prueba_limpia`: el 20 % de los fragmentos de cada canción reservados para prueba
   (sin solapamiento con el 80 % de entrenamiento).
2. `prueba_con_errores`: esos mismos fragmentos deteriorados con `con_ruido` (palabras
   de menos, sin tildes y letras cambiadas) para simular memoria imperfecta o dictado.
3. `usuarios_reales`: el porcentaje de respuestas «Sí, era esta» registradas en uso
   real, desglosado por origen (`texto`, `voz`, `archivo`).
"""

import numpy as np
import pandas as pd
from sklearn.pipeline import Pipeline

from src.config import cargar_params
from src.data.ruido import con_ruido
from src.models.lineas_base import BusquedaLiteral, siempre_la_misma_cancion


def evaluar(pipeline: Pipeline, prueba: pd.DataFrame, catalogo: dict[str, dict]) -> dict:
    """Acierto top-1, top-5 y de artista sobre un conjunto de fragmentos de prueba."""
    probabilidades = pipeline.predict_proba(prueba["fragmento"].tolist())
    clases = pipeline.classes_
    top5 = clases[np.argsort(probabilidades, axis=1)[:, ::-1][:, :5]]
    reales = prueba["etiqueta"].to_numpy()
    artista = [catalogo[p]["artista"] for p in top5[:, 0]]
    return {
        "top1": float(np.mean(top5[:, 0] == reales)),
        "top5": float(np.mean([r in fila for r, fila in zip(reales, top5, strict=True)])),
        "artista": float(np.mean(np.asarray(artista) == prueba["artista"].to_numpy())),
    }


def medir_lineas_base(
    train: pd.DataFrame, test: pd.DataFrame, catalogo: dict[str, dict]
) -> dict[str, dict]:
    """Evalúa las dos líneas base sobre la misma prueba y con las mismas tres métricas."""
    x, y = train["fragmento"].tolist(), train["etiqueta"].tolist()
    return {
        "siempre_la_misma": evaluar(siempre_la_misma_cancion().fit(x, y), test, catalogo),
        "busqueda_literal": evaluar(BusquedaLiteral().fit(x, y), test, catalogo),
    }


def evaluar_tres_pruebas(
    pipeline: Pipeline,
    train: pd.DataFrame,
    test: pd.DataFrame,
    catalogo: dict[str, dict],
    params: dict | None = None,
    usuarios_reales: dict | None = None,
) -> dict:
    """Ejecuta la prueba limpia, la prueba con errores, las líneas base y une usuarios reales."""
    params = params or cargar_params()
    test_con_errores = test.assign(fragmento=con_ruido(test["fragmento"].tolist(), params))
    resultado = {
        "prueba_limpia": evaluar(pipeline, test, catalogo),
        "prueba_con_errores": evaluar(pipeline, test_con_errores, catalogo),
        "lineas_base": medir_lineas_base(train, test, catalogo),
    }
    if usuarios_reales is not None:
        resultado["usuarios_reales"] = usuarios_reales
    return resultado


def tabla_comparativa_pruebas(metricas: dict) -> pd.DataFrame:
    """Resume en una tabla (en porcentaje) las pruebas y líneas base de `metrics.json`."""
    filas = []
    bloques = [
        ("Modelo (prueba limpia)", metricas.get("prueba_limpia")),
        ("Modelo (prueba con errores)", metricas.get("prueba_con_errores")),
        (
            "Línea base: búsqueda literal",
            metricas.get("lineas_base", {}).get("busqueda_literal"),
        ),
        (
            "Línea base: siempre la misma",
            metricas.get("lineas_base", {}).get("siempre_la_misma"),
        ),
    ]
    for nombre, valores in bloques:
        if valores:
            filas.append({
                "evaluacion": nombre,
                "top1": round(100 * valores["top1"], 1),
                "top5": round(100 * valores["top5"], 1),
                "artista": round(100 * valores["artista"], 1),
            })
    return pd.DataFrame(filas)

