"""Herramientas del agente: un contrato (qué ve el modelo) y una función (qué hace el código).

El modelo de lenguaje nunca ejecuta nada. Produce los argumentos (el verso, el artista, la
canción elegida) y el código llama a la herramienta, valida y devuelve el resultado.

- identificar_cancion: el servicio del primer parcial (POST /api/predict, Naive Bayes).
- buscar_catalogo: las canciones que el modelo conoce (GET /api/catalogo).
- enlaces_para_escuchar: arma enlaces de búsqueda; no consulta ninguna API.
"""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import quote, quote_plus

import httpx

from agente.texto import normalizar


@dataclass(frozen=True)
class Herramienta:
    nombre: str
    descripcion: str
    argumentos: dict[str, str]


IDENTIFICAR = Herramienta(
    nombre="identificar_cancion",
    descripcion=(
        "Envía un pedazo de letra al modelo Naive Bayes de Musiq (POST /api/predict) y devuelve "
        "la canción más probable, su probabilidad, las 5 candidatas y si la confianza es baja. "
        "Solo con palabras que escribió la persona: nunca con letra inventada o completada."
    ),
    argumentos={"fragmento": "palabras de la letra, mínimo 3"},
)
CATALOGO = Herramienta(
    nombre="buscar_catalogo",
    descripcion=(
        "Busca en el catálogo de Musiq (GET /api/catalogo) las canciones cuyo artista o título "
        "contiene la consulta. Sirve para saber si una canción o un artista se puede reconocer."
    ),
    argumentos={"consulta": "artista o título"},
)
ENLACES = Herramienta(
    nombre="enlaces_para_escuchar",
    descripcion=(
        "Arma enlaces de búsqueda en YouTube y Spotify para una canción ya identificada por "
        "identificar_cancion. Solo se permite con una de sus candidatas."
    ),
    argumentos={"titulo": "título exacto de una candidata", "artista": "su artista exacto"},
)
HERRAMIENTAS = (IDENTIFICAR, CATALOGO, ENLACES)

MAX_RESULTADOS_CATALOGO = 10


class ErrorServicio(Exception):
    """El servicio de predicción no respondió o falló: se avisa, nunca se inventa una canción."""


class ErrorEntrada(Exception):
    """El servicio rechazó el texto (422). Su mensaje se puede mostrar tal cual a la persona."""


class ServicioMusiq:
    """Cliente HTTP de la API del primer parcial."""

    def __init__(
        self, url_base: str, timeout_s: float, transporte: httpx.BaseTransport | None = None
    ) -> None:
        self.url_base = url_base
        self._http = httpx.Client(base_url=url_base, timeout=timeout_s, transport=transporte)

    def _pedir(self, metodo: str, ruta: str, token: str | None = None, **kwargs) -> httpx.Response:
        cabeceras = {"Authorization": f"Bearer {token}"} if token else {}
        try:
            respuesta = self._http.request(metodo, ruta, headers=cabeceras, **kwargs)
        except httpx.TimeoutException as e:
            raise ErrorServicio("El servicio de predicción tardó demasiado en responder") from e
        except httpx.HTTPError as e:
            raise ErrorServicio("No se pudo conectar con el servicio de predicción") from e
        # Con una sesión vencida la búsqueda igual se puede hacer, solo que sin historial.
        if respuesta.status_code == 401 and token:
            return self._pedir(metodo, ruta, None, **kwargs)
        return respuesta

    def identificar_cancion(self, fragmento: str, token: str | None = None) -> dict:
        respuesta = self._pedir(
            "POST", "/api/predict", token, json={"texto": fragmento, "origen": "texto"}
        )
        if respuesta.status_code == 422:
            detalle = _detalle(respuesta)
            raise ErrorEntrada(detalle if isinstance(detalle, str) else "El texto no es válido")
        if respuesta.status_code != 200:
            raise ErrorServicio(f"El servicio de predicción respondió {respuesta.status_code}")
        datos = respuesta.json()
        # Solo lo que el agente necesita: sin la frase del catálogo (es letra con derechos).
        return {
            "titulo": datos["titulo"],
            "artista": datos["artista"],
            "probabilidad": round(float(datos["probabilidad"]), 4),
            "confianza_baja": bool(datos["confianza_baja"]),
            "busqueda_id": datos.get("busqueda_id"),
            "candidatas": [
                {
                    "titulo": c["titulo"],
                    "artista": c["artista"],
                    "probabilidad": round(float(c["probabilidad"]), 4),
                }
                for c in datos["candidatas"]
            ],
        }

    def buscar_catalogo(self, consulta: str) -> dict:
        respuesta = self._pedir("GET", "/api/catalogo")
        if respuesta.status_code != 200:
            raise ErrorServicio(f"El servicio de predicción respondió {respuesta.status_code}")
        canciones = respuesta.json()["canciones"]
        buscada = normalizar(consulta)
        encontradas = [
            c
            for c in canciones
            if buscada
            and (buscada in normalizar(c["artista"]) or buscada in normalizar(c["titulo"]))
        ]
        return {
            "consulta": consulta,
            "total_catalogo": len(canciones),
            "total": len(encontradas),
            "canciones": encontradas[:MAX_RESULTADOS_CATALOGO],
        }

    def salud(self) -> bool:
        try:
            return self._http.get("/api/health").status_code == 200
        except httpx.HTTPError:
            return False


def enlaces_para_escuchar(titulo: str, artista: str) -> dict:
    """Los arma el código: un modelo inventaría IDs de video que parecen reales y no existen."""
    busqueda = f"{titulo} {artista}"
    return {
        "youtube": f"https://www.youtube.com/results?search_query={quote_plus(busqueda)}",
        "spotify": f"https://open.spotify.com/search/{quote(busqueda, safe='')}",
    }


def _detalle(respuesta: httpx.Response):
    try:
        return respuesta.json().get("detail")
    except ValueError:
        return None
