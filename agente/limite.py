"""Límite de pedidos: protege la llave de Gemini cuando el agente está publicado en internet.

Dos topes, contados en la memoria del proceso:

- por IP y por minuto (ventana de 60 s): una sola persona no puede gastar la llave;
- total por día (UTC): un techo de gasto aunque los pedidos lleguen desde muchas IP.

Con 0 el tope queda apagado. Si el servicio se reinicia, los contadores vuelven a cero.
Cada mensaje gasta como máximo 3 llamadas a Gemini, así que 500 mensajes al día son a lo sumo
1500 llamadas.
"""

from __future__ import annotations

import threading
import time
from collections import deque
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta

VENTANA_S = 60
# Pasadas estas IP guardadas se borran las que no pidieron nada en el último minuto.
MAX_IPS_GUARDADAS = 1000


class LimiteAlcanzado(Exception):
    """Se pasó un tope. El mensaje se puede mostrar tal cual a la persona."""

    def __init__(self, mensaje: str, reintentar_en_s: int) -> None:
        super().__init__(mensaje)
        self.reintentar_en_s = reintentar_en_s


class LimitePedidos:
    def __init__(
        self,
        por_minuto: int,
        por_dia: int,
        *,
        reloj: Callable[[], float] = time.monotonic,
        ahora: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self.por_minuto = max(por_minuto, 0)
        self.por_dia = max(por_dia, 0)
        self._reloj = reloj
        self._ahora = ahora
        self._por_ip: dict[str, deque[float]] = {}
        self._dia: date | None = None
        self._usados_hoy = 0
        self._candado = threading.Lock()

    def registrar(self, ip: str) -> None:
        """Cuenta un mensaje de esta IP, o lanza LimiteAlcanzado sin contarlo."""
        with self._candado:
            momento = self._reloj()
            ahora = self._ahora()
            if ahora.date() != self._dia:
                self._dia, self._usados_hoy = ahora.date(), 0

            if self.por_dia and self._usados_hoy >= self.por_dia:
                manana = datetime.combine(self._dia + timedelta(days=1), datetime.min.time(), UTC)
                raise LimiteAlcanzado(
                    "El asistente llegó a su límite de mensajes por hoy. Mientras tanto puedes "
                    "usar el buscador de la página Buscar.",
                    max(int((manana - ahora).total_seconds()), 1),
                )

            if self.por_minuto:
                marcas = self._por_ip.setdefault(ip, deque())
                while marcas and momento - marcas[0] >= VENTANA_S:
                    marcas.popleft()
                if len(marcas) >= self.por_minuto:
                    espera = max(int(VENTANA_S - (momento - marcas[0])) + 1, 1)
                    raise LimiteAlcanzado(
                        f"Enviaste muchos mensajes seguidos. Espera {espera} segundos y vuelve "
                        "a intentarlo.",
                        espera,
                    )
                marcas.append(momento)
                if len(self._por_ip) > MAX_IPS_GUARDADAS:
                    self._olvidar_inactivas(momento)

            self._usados_hoy += 1

    def estado(self) -> dict:
        with self._candado:
            hoy = self._ahora().date()
            return {
                "por_minuto_por_ip": self.por_minuto,
                "por_dia": self.por_dia,
                "usados_hoy": self._usados_hoy if hoy == self._dia else 0,
            }

    def _olvidar_inactivas(self, momento: float) -> None:
        for ip in [ip for ip, m in self._por_ip.items() if not m or momento - m[-1] >= VENTANA_S]:
            del self._por_ip[ip]
