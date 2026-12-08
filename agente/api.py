"""API del agente (puerto 8001). La web la llama desde la página «Asistente».

    uvicorn agente.api:app --port 8001

Necesita la API del primer parcial levantada en PREDICCION_URL (por defecto el puerto 8000).
Detrás de un proxy (Caddy en docker-compose.completo.yml) se levanta con --proxy-headers para que
el límite de pedidos vea la IP de la persona y no la del proxy.
"""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from agente.agente import MAX_CARACTERES, Agente
from agente.config import cargar_config
from agente.herramientas import HERRAMIENTAS, ServicioMusiq
from agente.limite import LimiteAlcanzado, LimitePedidos
from agente.llm import ClienteGemini
from agente.registro import Registro

config = cargar_config()
servicio = ServicioMusiq(config.prediccion_url, config.timeout_herramienta)
modelo = ClienteGemini(
    config.gemini_api_key, config.modelo, config.modelo_rapido, config.timeout_llm
)
agente = Agente(modelo, servicio, Registro(config.ruta_registro), config.umbral_ruta)
limite = LimitePedidos(config.limite_por_minuto, config.limite_por_dia)

app = FastAPI(
    title="Musiq · Agente",
    description="Router y especialistas + Prompt chaining sobre el servicio de predicción.",
    docs_url="/api/agente/docs",
    openapi_url="/api/agente/openapi.json",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.cors_origins,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)


class Pedido(BaseModel):
    # Los límites se validan antes de gastar una llamada al modelo (422 si no se cumplen).
    mensaje: str = Field(min_length=1, max_length=MAX_CARACTERES, pattern=r"\S")
    pendiente: str | None = Field(default=None, max_length=MAX_CARACTERES)


class Respuesta(BaseModel):
    tipo: Literal["cancion", "pedir_informacion", "catalogo", "fuera_de_alcance", "error"]
    respuesta: str
    cancion: dict | None
    candidatas: list[dict] | None
    enlaces: dict | None
    catalogo: dict | None
    pendiente: str | None
    traza: dict


@app.post(
    "/api/agente",
    response_model=Respuesta,
    responses={429: {"description": "Se pasó el límite de mensajes por minuto o por día."}},
)
def conversar(
    pedido: Pedido, request: Request, authorization: Annotated[str | None, Header()] = None
) -> dict:
    # El tope se cuenta después de validar el mensaje (un 422 no gasta) y antes de Gemini.
    ip = request.client.host if request.client else "desconocida"
    try:
        limite.registrar(ip)
    except LimiteAlcanzado as e:
        raise HTTPException(
            status_code=429, detail=str(e), headers={"Retry-After": str(e.reintentar_en_s)}
        ) from e
    # Si la persona inició sesión, la búsqueda queda en su historial como en el buscador.
    token = authorization.removeprefix("Bearer ").strip() if authorization else None
    return agente.atender(pedido.mensaje, pedido.pendiente, token)


@app.get("/api/agente/salud")
def salud() -> dict:
    return {
        "agente": "ok",
        "servicio_prediccion": "ok" if servicio.salud() else "sin respuesta",
        "llave_gemini": bool(config.gemini_api_key),
        "modelos": {"principal": config.modelo, "rapido": config.modelo_rapido},
        "herramientas": [h.nombre for h in HERRAMIENTAS],
        "limites": limite.estado(),
    }
