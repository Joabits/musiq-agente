"""POST /api/predict: identifica la canción de un fragmento."""

from typing import Literal

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel

from backend.app.prediccion import Predictor

router = APIRouter(prefix="/api", tags=["Predicción"])


class Consulta(BaseModel):
    texto: str
    origen: Literal["texto", "voz"] = "texto"


class Candidata(BaseModel):
    titulo: str
    artista: str
    probabilidad: float


class Prediccion(Candidata):
    # Lo asigna el historial de Backend 1; mientras no esté conectado, es null.
    busqueda_id: int | None = None
    candidatas: list[Candidata]
    frase: str | None
    confianza_baja: bool
    pasos: dict


def predictor_cargado(request: Request) -> Predictor:
    predictor = getattr(request.app.state, "predictor", None)
    if predictor is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "El modelo no está cargado")
    return predictor


@router.post("/predict", response_model=Prediccion)
def predecir(consulta: Consulta, request: Request) -> dict:
    return predictor_cargado(request).predecir(consulta.texto)
