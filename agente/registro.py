"""Registro de cada atención: ruta, llamadas al modelo, herramientas, resultados y errores.

Cada atención es una línea JSON en agente/registros/agente.jsonl. Con ese archivo se
reproduce la demostración y se llena la matriz de pruebas del informe.
"""

from __future__ import annotations

import json
import threading
import time
import uuid
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from agente.llm import Uso


class TopeAlcanzado(Exception):
    """Se intentó una llamada más de las permitidas por mensaje."""


class Traza:
    """Lo que pasó al atender un mensaje, en orden. También se devuelve a la web."""

    def __init__(self, mensaje: str, max_llm: int, max_herramientas: int) -> None:
        self.id = uuid.uuid4().hex[:12]
        self.fecha = datetime.now(UTC).isoformat(timespec="seconds")
        self.mensaje = mensaje
        self.max_llm = max_llm
        self.max_herramientas = max_herramientas
        self.ruta: dict | None = None
        self.pasos: list[dict] = []
        self.errores: list[dict] = []
        self.llamadas_llm = 0
        self.llamadas_herramientas = 0
        self._inicio = time.perf_counter()

    # --- Límites: se cuentan antes de llamar, así nunca se pasa del tope. ---
    def gastar_llm(self) -> None:
        if self.llamadas_llm >= self.max_llm:
            raise TopeAlcanzado(f"tope de {self.max_llm} llamadas al modelo")
        self.llamadas_llm += 1

    def gastar_herramienta(self) -> None:
        if self.llamadas_herramientas >= self.max_herramientas:
            raise TopeAlcanzado(f"tope de {self.max_herramientas} herramientas")
        self.llamadas_herramientas += 1

    # --- Pasos ---
    def llm(self, paso: str, uso: Uso, salida: dict) -> None:
        self.pasos.append({"tipo": "llm", "nombre": paso, "uso": asdict(uso), "salida": salida})

    def herramienta(
        self, nombre: str, argumentos: dict, resultado: dict | None, ms: int, error: str = ""
    ) -> None:
        paso = {"tipo": "herramienta", "nombre": nombre, "argumentos": argumentos, "ms": ms}
        if error:
            paso["error"] = error
        else:
            paso["resultado"] = resultado
        self.pasos.append(paso)

    def verificacion(self, nombre: str, ok: bool, detalle: str) -> None:
        self.pasos.append({"tipo": "verificacion", "nombre": nombre, "ok": ok, "detalle": detalle})

    def error(self, donde: str, mensaje: str) -> None:
        self.errores.append({"donde": donde, "mensaje": mensaje})

    def como_dict(self) -> dict:
        return {
            "id": self.id,
            "fecha": self.fecha,
            "ruta": self.ruta,
            "pasos": self.pasos,
            "errores": self.errores,
            "llamadas_llm": self.llamadas_llm,
            "llamadas_herramientas": self.llamadas_herramientas,
            "duracion_ms": int((time.perf_counter() - self._inicio) * 1000),
        }


class Registro:
    """Agrega una línea JSON por atención. Un candado evita mezclar líneas de dos pedidos."""

    def __init__(self, ruta: Path | str) -> None:
        self.ruta = Path(ruta)
        self._candado = threading.Lock()

    def guardar(self, traza: Traza, salida: dict) -> None:
        linea = {
            **traza.como_dict(),
            "mensaje": traza.mensaje,
            "tipo": salida["tipo"],
            "respuesta": salida["respuesta"],
        }
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        with self._candado, self.ruta.open("a", encoding="utf-8") as archivo:
            archivo.write(json.dumps(linea, ensure_ascii=False) + "\n")
