"""Carga de models/model.joblib y predicción de un fragmento."""

from pathlib import Path
from typing import Annotated

import joblib
import numpy as np
from fastapi import Depends, HTTPException, Request, status

CANDIDATAS = 5


class Predictor:
    def __init__(self, artefacto: dict, umbral_confianza_baja: float):
        self.pipeline = artefacto["pipeline"]
        self.nombre = artefacto["nombre"]
        self.entrenado_en = artefacto["entrenado_en"]
        self.catalogo = artefacto["catalogo"]
        self.fragmentos = artefacto["fragmentos"]
        self.vectores = artefacto["vectores"]
        self.umbral = umbral_confianza_baja
        etiquetas = np.asarray(artefacto["etiquetas"])
        self._indices = {e: np.flatnonzero(etiquetas == e) for e in self.catalogo}

    @classmethod
    def cargar(cls, ruta: str | Path, umbral_confianza_baja: float) -> "Predictor":
        return cls(joblib.load(ruta), umbral_confianza_baja)

    def predecir(self, texto: str) -> dict:
        pasos = self.pipeline.named_steps["prep"].procesar_con_pasos(texto)
        vector = self.pipeline.named_steps["tfidf"].transform([pasos["final"]])
        modelo = self.pipeline.named_steps["modelo"]
        probabilidades = modelo.predict_proba(vector)[0]
        # KNN da 0 a las canciones que no están entre sus vecinos: a igual probabilidad
        # van primero las de la frase más parecida, no unas al azar.
        parecido = [self._similitudes(vector, clase).max() for clase in modelo.classes_]
        orden = np.lexsort((-np.asarray(parecido), -probabilidades))[:CANDIDATAS]
        candidatas = [
            {**self.catalogo[modelo.classes_[i]], "probabilidad": float(probabilidades[i])}
            for i in orden
        ]
        mejor = modelo.classes_[orden[0]]
        return {
            **candidatas[0],
            "candidatas": candidatas,
            "frase": self._frase_mas_parecida(vector, mejor),
            "confianza_baja": candidatas[0]["probabilidad"] < self.umbral,
            "pasos": pasos,
        }

    def _similitudes(self, vector, etiqueta: str) -> np.ndarray:
        # Coseno contra los fragmentos de la canción (vectores TF-IDF ya normalizados).
        return (self.vectores[self._indices[etiqueta]] @ vector.T).toarray().ravel()

    def _frase_mas_parecida(self, vector, etiqueta: str) -> str | None:
        # Naive Bayes no da la frase: se busca el fragmento de entrenamiento más
        # cercano de la canción elegida.
        similitudes = self._similitudes(vector, etiqueta)
        if not similitudes.any():
            return None
        return self.fragmentos[self._indices[etiqueta][similitudes.argmax()]]


def predictor_cargado(request: Request) -> Predictor:
    predictor = getattr(request.app.state, "predictor", None)
    if predictor is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "El modelo no está cargado")
    return predictor


PredictorCargado = Annotated[Predictor, Depends(predictor_cargado)]
