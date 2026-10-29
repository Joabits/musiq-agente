"""Aplicación FastAPI: CORS, /api/health y documentación Swagger en /api/docs.

Se levanta desde la raíz del repositorio con:
    uvicorn backend.app.main:app --reload
"""

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

VERSION = "0.1.0"

# Orígenes del frontend separados por comas; por defecto el servidor de Vite.
CORS_ORIGINS = [
    origen.strip()
    for origen in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
    if origen.strip()
]

app = FastAPI(
    title="Identificador de canciones",
    description="Identifica una canción en español a partir de un fragmento de su letra.",
    version=VERSION,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health", tags=["estado"])
def health() -> dict:
    """Estado del servicio. La versión del modelo y el tamaño del catálogo llegan con la
    carga de model.joblib."""
    return {"estado": "ok", "version": VERSION}
