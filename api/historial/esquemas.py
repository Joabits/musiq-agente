"""Formato de las respuestas del historial."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class Candidata(BaseModel):
    cancion: str
    artista: str
    probabilidad: float


class BusquedaPublica(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    fragmento: str
    origen: str
    cancion: str
    artista: str
    probabilidad: float
    frase_coincidente: str | None
    candidatas: list[Candidata]
    modelo: str
    veredicto: str | None
    respuesta: bool | None  # True = acertó, False = no era, None = sin responder
    respondida_en: datetime | None
    creado_en: datetime


class Resumen(BaseModel):
    total: int
    con_respuesta: int
    acertadas: int


class Historial(BaseModel):
    resumen: Resumen
    total_filtrado: int  # cuántas cumplen el filtro, para paginar
    busquedas: list[BusquedaPublica]


class Respuesta(BaseModel):
    era_esta: bool
