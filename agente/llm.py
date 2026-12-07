"""El modelo de lenguaje (Gemini) detrás de una sola operación: pedir una respuesta con esquema.

Todos los pasos del agente que usan el modelo (enrutar, extraer, decidir) piden JSON que
cumple un modelo de Pydantic. Así el código valida cada salida antes de usarla.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Protocol, TypeVar

from pydantic import BaseModel, ValidationError

T = TypeVar("T", bound=BaseModel)

# Errores con los que el modelo principal cede el paso al rápido: saturado o sin cuota.
CODIGOS_RESPALDO = (429, 503)


class ErrorModelo(Exception):
    """El modelo de lenguaje no respondió, respondió un error o un JSON que no cumple el esquema."""


@dataclass
class Uso:
    """Lo que costó una llamada: modelo, tokens y milisegundos (va al registro)."""

    modelo: str
    tokens_entrada: int = 0
    tokens_salida: int = 0
    ms: int = 0
    extra: dict = field(default_factory=dict)


def esquema_para_gemini(esquema: type[BaseModel]) -> dict:
    """El JSON Schema de Pydantic sin «default»: Gemini acepta solo una parte de JSON Schema."""

    def limpiar(nodo):
        if isinstance(nodo, dict):
            return {k: limpiar(v) for k, v in nodo.items() if k != "default"}
        if isinstance(nodo, list):
            return [limpiar(v) for v in nodo]
        return nodo

    return limpiar(esquema.model_json_schema())


class ModeloLenguaje(Protocol):
    def estructurado(
        self, esquema: type[T], texto: str, *, sistema: str, rapido: bool
    ) -> tuple[T, Uso]: ...


class ClienteGemini:
    """Llama a la API de Gemini con el SDK oficial `google-genai`."""

    def __init__(self, api_key: str, modelo: str, modelo_rapido: str, timeout_s: float) -> None:
        self.modelo = modelo
        self.modelo_rapido = modelo_rapido
        self._api_key = api_key
        self._timeout_ms = int(timeout_s * 1000)
        self._cliente = None  # se crea en la primera llamada: sin llave, la API igual arranca

    def _sdk(self):
        if self._cliente is None:
            if not self._api_key:
                raise ErrorModelo("Falta GEMINI_API_KEY en el archivo .env")
            from google import genai
            from google.genai import types

            self._cliente = genai.Client(
                api_key=self._api_key, http_options=types.HttpOptions(timeout=self._timeout_ms)
            )
        return self._cliente

    def estructurado(
        self, esquema: type[T], texto: str, *, sistema: str, rapido: bool
    ) -> tuple[T, Uso]:
        from google.genai import errors, types

        modelo = self.modelo_rapido if rapido else self.modelo
        config = types.GenerateContentConfig(
            system_instruction=sistema,
            response_mime_type="application/json",
            response_json_schema=esquema_para_gemini(esquema),
        )
        extra: dict = {}
        inicio = time.perf_counter()
        try:
            try:
                respuesta = self._sdk().models.generate_content(
                    model=modelo, contents=texto, config=config
                )
            except errors.APIError as e:
                # El principal saturado (503) o sin cuota (429) rechaza al instante: el mismo paso
                # se intenta una vez con el modelo rápido, y el registro lo dice.
                if rapido or e.code not in CODIGOS_RESPALDO or modelo == self.modelo_rapido:
                    raise
                extra = {"respaldo_de": modelo, "motivo": f"{e.code}"}
                modelo = self.modelo_rapido
                respuesta = self._sdk().models.generate_content(
                    model=modelo, contents=texto, config=config
                )
        except errors.APIError as e:
            raise ErrorModelo(f"Gemini respondió {e.code}: {e.message}") from e
        except ErrorModelo:
            raise
        except Exception as e:  # red caída, tiempo agotado, DNS...
            raise ErrorModelo(f"No se pudo hablar con Gemini ({type(e).__name__})") from e
        ms = int((time.perf_counter() - inicio) * 1000)

        meta = respuesta.usage_metadata
        uso = Uso(
            modelo=modelo,
            tokens_entrada=(meta.prompt_token_count or 0) if meta else 0,
            tokens_salida=((meta.candidates_token_count or 0) + (meta.thoughts_token_count or 0))
            if meta
            else 0,
            ms=ms,
            extra=extra,
        )
        try:
            return esquema.model_validate_json(respuesta.text or ""), uso
        except ValidationError as e:
            raise ErrorModelo(f"Gemini devolvió un JSON que no cumple {esquema.__name__}") from e
