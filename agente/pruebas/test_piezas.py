"""Piezas sueltas: texto, enlaces, límites, registro y la API HTTP del agente."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from google.genai import errors

from agente.casos_demo import OCULTO, tapar_letra
from agente.enrutador import Ruta
from agente.herramientas import enlaces_para_escuchar
from agente.llm import ClienteGemini, ErrorModelo, Uso
from agente.registro import TopeAlcanzado, Traza
from agente.texto import coincide_artista, contar_palabras, esta_en, normalizar


def test_normalizar_quita_tildes_signos_y_mayusculas():
    assert normalizar("¿Qué  PASÓ, Corazón?") == "que paso corazon"


def test_esta_en_exige_palabras_seguidas_y_en_orden():
    mensaje = "Hay una canción que dice: Luna de papel, sobre el mar"
    assert esta_en("luna de papel sobre el mar", mensaje)
    assert not esta_en("papel luna", mensaje)
    assert not esta_en("luna de papel sobre el mar azul", mensaje)
    assert not esta_en("", mensaje)
    assert not esta_en("una", "lunas")  # palabras enteras, no pedazos


def test_coincide_artista():
    assert coincide_artista("shakira", "Shakira")
    assert coincide_artista("bad bunny", "Bad Bunny & Drake")
    assert not coincide_artista(None, "Shakira")
    assert not coincide_artista("juanes", "Shakira")


def test_contar_palabras_ignora_signos():
    assert contar_palabras("¡¡ hola , mundo !!") == 2


def test_enlaces_codifican_la_busqueda():
    enlaces = enlaces_para_escuchar("Tú y Yo", "Grupo & Co")
    assert enlaces["youtube"] == (
        "https://www.youtube.com/results?search_query=T%C3%BA+y+Yo+Grupo+%26+Co"
    )
    assert (
        enlaces["spotify"] == "https://open.spotify.com/search/T%C3%BA%20y%20Yo%20Grupo%20%26%20Co"
    )


def test_traza_corta_al_llegar_al_tope():
    traza = Traza("hola", max_llm=1, max_herramientas=1)
    traza.gastar_llm()
    traza.gastar_herramienta()
    with pytest.raises(TopeAlcanzado):
        traza.gastar_llm()
    with pytest.raises(TopeAlcanzado):
        traza.gastar_herramienta()
    traza.llm("x", Uso(modelo="m"), {})
    assert traza.como_dict()["pasos"][0]["uso"]["modelo"] == "m"


class AgenteFalso:
    def __init__(self):
        self.pedidos = []

    def atender(self, mensaje, pendiente=None, token=None):
        self.pedidos.append((mensaje, pendiente, token))
        return {
            "tipo": "fuera_de_alcance",
            "respuesta": "ok",
            "cancion": None,
            "candidatas": None,
            "enlaces": None,
            "catalogo": None,
            "pendiente": None,
            "traza": {},
        }


@pytest.fixture
def cliente(monkeypatch):
    import agente.api as api

    falso = AgenteFalso()
    monkeypatch.setattr(api, "agente", falso)
    return TestClient(api.app), falso


def test_api_valida_el_mensaje_antes_de_gastar_llamadas(cliente):
    http, falso = cliente
    assert http.post("/api/agente", json={"mensaje": ""}).status_code == 422
    assert http.post("/api/agente", json={"mensaje": "   "}).status_code == 422
    assert http.post("/api/agente", json={"mensaje": "a" * 1001}).status_code == 422
    assert falso.pedidos == []


def test_api_pasa_el_token_y_lo_pendiente(cliente):
    http, falso = cliente
    respuesta = http.post(
        "/api/agente",
        json={"mensaje": "otra línea", "pendiente": "luna de"},
        headers={"Authorization": "Bearer xyz"},
    )
    assert respuesta.status_code == 200
    assert falso.pedidos == [("otra línea", "luna de", "xyz")]


class SdkFalso:
    """Imita `client.models.generate_content`: por modelo, un error o un texto JSON."""

    def __init__(self, **respuestas):
        self.respuestas = respuestas
        self.modelos: list[str] = []
        self.models = self

    def generate_content(self, *, model, contents, config):
        self.modelos.append(model)
        respuesta = self.respuestas[model]
        if isinstance(respuesta, Exception):
            raise respuesta
        meta = SimpleNamespace(
            prompt_token_count=10, candidates_token_count=5, thoughts_token_count=None
        )
        return SimpleNamespace(text=respuesta, usage_metadata=meta)


RUTA_JSON = '{"intencion": "catalogo", "confianza": 0.9, "motivo": "x", "consulta": "Shakira"}'


def saturado(codigo=503):
    return errors.APIError(codigo, {"error": {"code": codigo, "message": "alta demanda"}})


def gemini_con(sdk):
    gemini = ClienteGemini("llave", "principal", "rapido", 5)
    gemini._cliente = sdk
    return gemini


@pytest.mark.parametrize("codigo", [503, 429])
def test_principal_saturado_usa_el_rapido_y_lo_anota(codigo):
    sdk = SdkFalso(principal=saturado(codigo), rapido=RUTA_JSON)
    ruta, uso = gemini_con(sdk).estructurado(Ruta, "x", sistema="s", rapido=False)

    assert ruta.consulta == "Shakira"
    assert sdk.modelos == ["principal", "rapido"]
    assert uso.modelo == "rapido"
    assert uso.extra == {"respaldo_de": "principal", "motivo": str(codigo)}


def test_otros_errores_y_el_modelo_rapido_no_tienen_respaldo():
    sdk = SdkFalso(principal=saturado(400), rapido=saturado(503))
    with pytest.raises(ErrorModelo, match="400"):
        gemini_con(sdk).estructurado(Ruta, "x", sistema="s", rapido=False)
    with pytest.raises(ErrorModelo, match="503"):
        gemini_con(sdk).estructurado(Ruta, "x", sistema="s", rapido=True)
    assert sdk.modelos == ["principal", "rapido"]  # una llamada cada uno, sin reintentos


def test_el_registro_que_va_a_docs_no_lleva_la_letra():
    verso = "Luna de papel\nsobre el mar azul de la bahía"  # inventado, en dos líneas
    entrada = {
        "mensaje": f"Hay una que dice «{verso}», ¿cuál es?",
        "pasos": [
            {"salida": {"fragmento": "luna de papel sobre el mar azul de la bahía"}},
            {"argumentos": {"fragmento": "sobre el mar azul de la"}},
            {"salida": {"respuesta": "Es «Bahía» de Los Faros, probabilidad 91 %."}},
        ],
        "llamadas_llm": 3,
    }
    tapada = tapar_letra(entrada, verso)
    assert "papel" not in str(tapada) and "bahía de" not in str(tapada)
    assert OCULTO in tapada["mensaje"]
    assert tapada["pasos"][0]["salida"]["fragmento"] == OCULTO  # cambian espacios y mayúsculas
    assert tapada["pasos"][1]["argumentos"]["fragmento"] == OCULTO  # un pedazo
    assert tapada["pasos"][2] == entrada["pasos"][2]  # lo demás queda igual
    assert tapada["llamadas_llm"] == 3
