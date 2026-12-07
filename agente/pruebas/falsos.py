"""Piezas falsas para probar el agente sin red y sin llave de Gemini."""

from __future__ import annotations

import json

import httpx

from agente.agente import Agente
from agente.herramientas import ServicioMusiq
from agente.llm import Uso
from agente.registro import Registro

CANDIDATAS = [
    {"titulo": "Canción Uno", "artista": "Artista Uno", "probabilidad": 0.91},
    {"titulo": "Canción Dos", "artista": "Shakira", "probabilidad": 0.04},
    {"titulo": "Canción Tres", "artista": "Bad Bunny", "probabilidad": 0.02},
    {"titulo": "Canción Cuatro", "artista": "Juanes", "probabilidad": 0.02},
    {"titulo": "Canción Cinco", "artista": "Karol G", "probabilidad": 0.01},
]
CATALOGO = [
    {"titulo": "Canción Dos", "artista": "Shakira"},
    {"titulo": "Otra de Ella", "artista": "Shakira"},
    {"titulo": "Canción Tres", "artista": "Bad Bunny"},
]


class ModeloFalso:
    """Devuelve, en orden, las salidas guardadas para cada esquema (Ruta, Extraccion, Decision).

    Una salida que es una excepción se lanza, para simular que Gemini falló.
    """

    def __init__(self, **salidas: list) -> None:
        self.salidas = {nombre: list(lista) for nombre, lista in salidas.items()}
        self.pedidos: list[tuple[str, str, bool]] = []

    def estructurado(self, esquema, texto, *, sistema, rapido):
        self.pedidos.append((esquema.__name__, texto, rapido))
        pendientes = self.salidas.get(esquema.__name__) or []
        if not pendientes:
            raise AssertionError(f"el modelo falso no tiene salida para {esquema.__name__}")
        siguiente = pendientes.pop(0)
        if isinstance(siguiente, Exception):
            raise siguiente
        uso = Uso(modelo="falso-rapido" if rapido else "falso", tokens_entrada=10, tokens_salida=5)
        return esquema.model_validate(siguiente), uso


def ruta(intencion: str, confianza: float = 0.95, consulta: str | None = None) -> dict:
    return {
        "intencion": intencion,
        "confianza": confianza,
        "motivo": "prueba",
        "consulta": consulta,
    }


class ApiFalsa:
    """Simula la API del primer parcial y anota lo que le piden."""

    def __init__(
        self, confianza_baja: bool = False, estado_predict: int = 200, caida: bool = False
    ):
        self.confianza_baja = confianza_baja
        self.estado_predict = estado_predict
        self.caida = caida
        self.textos: list[str] = []
        self.cabeceras: list[str | None] = []

    def __call__(self, pedido: httpx.Request) -> httpx.Response:
        if self.caida:
            raise httpx.ConnectError("conexión rechazada", request=pedido)
        if pedido.url.path == "/api/predict":
            cuerpo = json.loads(pedido.content)
            self.textos.append(cuerpo["texto"])
            self.cabeceras.append(pedido.headers.get("authorization"))
            if self.estado_predict == 422:
                return httpx.Response(422, json={"detail": "Escribe al menos 3 palabras"})
            if self.estado_predict != 200:
                return httpx.Response(self.estado_predict, json={"detail": "falla"})
            return httpx.Response(
                200,
                json={
                    **CANDIDATAS[0],
                    "busqueda_id": 7,
                    "candidatas": CANDIDATAS,
                    "frase": "no debe llegar al agente",
                    "confianza_baja": self.confianza_baja,
                    "pasos": {},
                },
            )
        if pedido.url.path == "/api/catalogo":
            return httpx.Response(200, json={"total": len(CATALOGO), "canciones": CATALOGO})
        if pedido.url.path == "/api/health":
            return httpx.Response(200, json={"estado": "ok"})
        return httpx.Response(404)


def armar(modelo: ModeloFalso, api: ApiFalsa, registro: Registro | None = None) -> Agente:
    servicio = ServicioMusiq("http://api-falsa", 2, transporte=httpx.MockTransport(api))
    return Agente(modelo, servicio, registro)
