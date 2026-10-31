"""GET /api/metrics: resultados del entrenamiento para el panel de métricas."""

import json
import os
from pathlib import Path

from fastapi import APIRouter, HTTPException, status

from src.pipeline import METRICAS_PATH

router = APIRouter(prefix="/api", tags=["Métricas"])


@router.get("/metrics")
def ver_metricas() -> dict:
    """Contenido de models/metrics.json, que escribe el entrenamiento.

    El acierto con usuarios reales sale de las respuestas «¿Era esta?» guardadas en
    la base de datos; queda en null hasta conectar el historial.
    """
    ruta = Path(os.getenv("METRICAS_PATH", METRICAS_PATH))
    if not ruta.exists():
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Todavía no hay métricas: entrena el modelo con python -m src.pipeline",
        )
    metricas = json.loads(ruta.read_text(encoding="utf-8"))
    return {**metricas, "usuarios_reales": None}
