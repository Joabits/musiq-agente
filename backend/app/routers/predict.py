"""POST /api/predict: identifica la canción de un fragmento, o de varios desde un archivo."""

import csv
import io
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, HTTPException, UploadFile, status
from pydantic import BaseModel

from backend.app.prediccion import PredictorCargado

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


class FilaArchivo(BaseModel):
    fila: int
    texto: str
    titulo: str | None = None
    artista: str | None = None
    probabilidad: float | None = None
    estado: Literal["encontrada", "confianza_baja", "error"]
    error: str | None = None


class ResultadoArchivo(BaseModel):
    archivo: str
    total: int
    encontradas: int
    con_error: int
    filas: list[FilaArchivo]


@router.post("/predict", response_model=Prediccion)
def predecir(consulta: Consulta, predictor: PredictorCargado) -> dict:
    return predictor.predecir(consulta.texto)


def leer_fragmentos(nombre: str, contenido: bytes) -> list[str]:
    """Un fragmento por línea en un .txt, o la columna «texto» de un .csv."""
    texto = contenido.decode("utf-8-sig")
    if Path(nombre).suffix.lower() == ".csv":
        lector = csv.DictReader(io.StringIO(texto))
        if "texto" not in (lector.fieldnames or []):
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT, "El .csv necesita una columna «texto»"
            )
        return [fila["texto"] or "" for fila in lector]
    return texto.splitlines()


@router.post("/predict/batch", response_model=ResultadoArchivo)
def predecir_archivo(archivo: UploadFile, predictor: PredictorCargado) -> dict:
    """Busca cada fragmento del archivo. Una fila con error no detiene a las demás."""
    filas = []
    for numero, fragmento in enumerate(leer_fragmentos(archivo.filename, archivo.file.read()), 1):
        fragmento = fragmento.strip()
        if not fragmento:
            filas.append({"fila": numero, "texto": "", "estado": "error", "error": "Fila vacía"})
            continue
        resultado = predictor.predecir(fragmento)
        filas.append({
            "fila": numero,
            "texto": fragmento,
            "titulo": resultado["titulo"],
            "artista": resultado["artista"],
            "probabilidad": resultado["probabilidad"],
            "estado": "confianza_baja" if resultado["confianza_baja"] else "encontrada",
        })
    con_error = sum(f["estado"] == "error" for f in filas)
    return {
        "archivo": archivo.filename,
        "total": len(filas),
        "encontradas": len(filas) - con_error,
        "con_error": con_error,
        "filas": filas,
    }
