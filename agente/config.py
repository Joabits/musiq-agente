"""Configuración del agente, leída del .env de la raíz y de las variables de entorno."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent.parent

# El rápido clasifica y extrae; el principal decide y redacta. Si el principal responde 503 o
# 429, ese paso se repite con el rápido (agente/llm.py).
MODELO_POR_DEFECTO = "gemini-3.8-flash"
MODELO_RAPIDO_POR_DEFECTO = "gemini-3.1-flash-lite"


@dataclass(frozen=True)
class Config:
    gemini_api_key: str
    modelo: str
    modelo_rapido: str
    prediccion_url: str
    umbral_ruta: float
    timeout_herramienta: float
    timeout_llm: float
    ruta_registro: Path
    cors_origins: list[str]
    limite_por_minuto: int
    limite_por_dia: int


def cargar_config() -> Config:
    """Las variables ya definidas en la terminal ganan sobre las del .env."""
    load_dotenv(RAIZ / ".env", override=False)
    entorno = os.environ
    return Config(
        gemini_api_key=(
            entorno.get("GEMINI_API_KEY") or entorno.get("GOOGLE_API_KEY") or ""
        ).strip(),
        modelo=entorno.get("AGENTE_MODELO", MODELO_POR_DEFECTO),
        modelo_rapido=entorno.get("AGENTE_MODELO_RAPIDO", MODELO_RAPIDO_POR_DEFECTO),
        prediccion_url=entorno.get("PREDICCION_URL", "http://localhost:8000").rstrip("/"),
        umbral_ruta=float(entorno.get("AGENTE_UMBRAL_RUTA", "0.6")),
        timeout_herramienta=float(entorno.get("AGENTE_TIMEOUT_HERRAMIENTA", "8")),
        timeout_llm=float(entorno.get("AGENTE_TIMEOUT_LLM", "15")),
        ruta_registro=Path(
            entorno.get("AGENTE_REGISTRO", str(RAIZ / "agente" / "registros" / "agente.jsonl"))
        ),
        cors_origins=[
            origen.strip()
            for origen in entorno.get("CORS_ORIGINS", "http://localhost:5173").split(",")
            if origen.strip()
        ],
        # Topes de mensajes al agente (agente/limite.py): por IP y minuto, y en total por día.
        limite_por_minuto=int(entorno.get("AGENTE_LIMITE_MINUTO", "10")),
        limite_por_dia=int(entorno.get("AGENTE_LIMITE_DIA", "500")),
    )
