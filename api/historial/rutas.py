"""Endpoints del historial y de la respuesta a "¿Era esta?". Requieren cuenta.

Para activarlos, en la app de FastAPI:
    from api.historial.rutas import router as historial_router
    app.include_router(historial_router)
"""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from api.auth.dependencias import usuario_actual
from api.db.conexion import obtener_sesion
from api.db.modelos import Usuario
from api.historial import servicio
from api.historial.esquemas import BusquedaPublica, Historial, Respuesta

router = APIRouter(prefix="/api/historial", tags=["Historial"])

Filtro = Literal[servicio.FILTROS]


@router.get("", response_model=Historial)
def ver_historial(
    filtro: Filtro = "todas",
    limite: int = Query(20, ge=1, le=100),
    desde: int = Query(0, ge=0),
    usuario: Usuario = Depends(usuario_actual),
    db: Session = Depends(obtener_sesion),
):
    """Búsquedas del usuario, de la más reciente a la más antigua."""
    busquedas, total = servicio.listar_historial(db, usuario, filtro, limite, desde)
    return Historial(
        resumen=servicio.resumen_historial(db, usuario),
        total_filtrado=total,
        busquedas=busquedas,
    )


@router.put("/{busqueda_id}/respuesta", response_model=BusquedaPublica)
def responder_era_esta(
    busqueda_id: int,
    datos: Respuesta,
    usuario: Usuario = Depends(usuario_actual),
    db: Session = Depends(obtener_sesion),
):
    """Guarda "Sí, era esta" (true) o "No" (false). PUT porque responder de
    nuevo reemplaza la respuesta anterior en vez de agregar otra."""
    busqueda = servicio.responder(db, usuario, busqueda_id, datos.era_esta)
    if busqueda is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No existe esa búsqueda en tu historial")
    return busqueda
