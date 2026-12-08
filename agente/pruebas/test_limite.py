"""Límite de pedidos del agente: por IP y minuto, total por día, y el 429 de la API."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from agente.limite import LimiteAlcanzado, LimitePedidos
from agente.pruebas.test_piezas import AgenteFalso


class Tiempo:
    """Reloj y fecha que la prueba mueve a mano."""

    def __init__(self) -> None:
        self.segundos = 0.0
        self.fecha = datetime(2026, 12, 8, 20, 0, tzinfo=UTC)

    def reloj(self) -> float:
        return self.segundos

    def ahora(self) -> datetime:
        return self.fecha


def limite(por_minuto: int, por_dia: int, tiempo: Tiempo) -> LimitePedidos:
    return LimitePedidos(por_minuto, por_dia, reloj=tiempo.reloj, ahora=tiempo.ahora)


def test_por_minuto_corta_a_la_misma_ip_y_no_a_otra():
    tiempo = Tiempo()
    tope = limite(3, 0, tiempo)
    for _ in range(3):
        tope.registrar("1.1.1.1")
    with pytest.raises(LimiteAlcanzado) as error:
        tope.registrar("1.1.1.1")
    assert 1 <= error.value.reintentar_en_s <= 61
    tope.registrar("2.2.2.2")  # otra persona sigue pudiendo


def test_la_ventana_se_libera_al_pasar_el_minuto():
    tiempo = Tiempo()
    tope = limite(2, 0, tiempo)
    tope.registrar("1.1.1.1")
    tiempo.segundos = 30
    tope.registrar("1.1.1.1")
    tiempo.segundos = 45
    with pytest.raises(LimiteAlcanzado) as error:
        tope.registrar("1.1.1.1")
    assert error.value.reintentar_en_s == 16  # el primero sale de la ventana en el segundo 60
    tiempo.segundos = 60
    tope.registrar("1.1.1.1")


def test_el_pedido_rechazado_no_cuenta():
    tiempo = Tiempo()
    tope = limite(1, 5, tiempo)
    tope.registrar("1.1.1.1")
    for _ in range(3):
        with pytest.raises(LimiteAlcanzado):
            tope.registrar("1.1.1.1")
    assert tope.estado()["usados_hoy"] == 1


def test_por_dia_corta_a_todos_y_vuelve_al_dia_siguiente():
    tiempo = Tiempo()
    tope = limite(0, 2, tiempo)
    tope.registrar("1.1.1.1")
    tope.registrar("2.2.2.2")
    with pytest.raises(LimiteAlcanzado) as error:
        tope.registrar("3.3.3.3")
    assert error.value.reintentar_en_s == 4 * 3600  # de las 20:00 UTC a medianoche
    tiempo.fecha = datetime(2026, 12, 9, 0, 0, 1, tzinfo=UTC)
    tope.registrar("3.3.3.3")
    assert tope.estado()["usados_hoy"] == 1


def test_con_cero_no_hay_tope():
    tiempo = Tiempo()
    tope = limite(0, 0, tiempo)
    for _ in range(50):
        tope.registrar("1.1.1.1")


def test_olvida_las_ip_inactivas(monkeypatch):
    import agente.limite as modulo

    monkeypatch.setattr(modulo, "MAX_IPS_GUARDADAS", 3)
    tiempo = Tiempo()
    tope = limite(5, 0, tiempo)
    for i in range(3):
        tope.registrar(f"10.0.0.{i}")
    tiempo.segundos = 120
    tope.registrar("10.0.0.9")
    tope.registrar("10.0.0.8")
    assert set(tope._por_ip) == {"10.0.0.9", "10.0.0.8"}


def test_la_api_responde_429_sin_llamar_al_agente(monkeypatch):
    import agente.api as api

    falso = AgenteFalso()
    monkeypatch.setattr(api, "agente", falso)
    monkeypatch.setattr(api, "limite", LimitePedidos(2, 0))
    monkeypatch.setattr(api.servicio, "salud", lambda: True)  # sin red
    http = TestClient(api.app)

    assert http.post("/api/agente", json={"mensaje": ""}).status_code == 422  # no gasta
    for _ in range(2):
        assert http.post("/api/agente", json={"mensaje": "hola"}).status_code == 200
    respuesta = http.post("/api/agente", json={"mensaje": "hola"})
    assert respuesta.status_code == 429
    assert "Espera" in respuesta.json()["detail"]
    assert int(respuesta.headers["Retry-After"]) >= 1
    assert len(falso.pedidos) == 2
    assert http.get("/api/agente/salud").json()["limites"]["usados_hoy"] == 2
