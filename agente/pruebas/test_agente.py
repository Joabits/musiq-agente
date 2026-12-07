"""El agente completo con un modelo falso y la API del primer parcial simulada.

Las cinco primeras pruebas son los cinco escenarios que pide el enunciado.
"""

from __future__ import annotations

import json

from agente.agente import (
    RESPUESTA_ACLARAR,
    RESPUESTA_FUERA_DE_ALCANCE,
    RESPUESTA_MODELO_CAIDO,
    RESPUESTA_NO_ENTENDI,
)
from agente.cadena import RESPUESTA_OTRA_LINEA, RESPUESTA_SERVICIO_CAIDO
from agente.llm import ErrorModelo
from agente.pruebas.falsos import CANDIDATAS, ApiFalsa, ModeloFalso, armar, ruta

MENSAJE = "hay una canción que dice luna de papel sobre el mar pero no sé de quién es"
VERSO = "luna de papel sobre el mar"


def decision(accion="dar_enlaces", titulo="Canción Uno", artista="Artista Uno", texto="Es esa."):
    return {"accion": accion, "titulo": titulo, "artista": artista, "respuesta": texto}


def nombres_de_pasos(salida: dict) -> list[str]:
    return [p["nombre"] for p in salida["traza"]["pasos"]]


# --- Los cinco escenarios del enunciado ---


def test_1_solicitud_valida_usa_el_modelo_del_primer_parcial(registro):
    modelo = ModeloFalso(
        Ruta=[ruta("identificar")],
        Extraccion=[{"fragmento": VERSO, "pista_artista": None}],
        Decision=[decision(texto="Es «Canción Uno» de Artista Uno (91 %).")],
    )
    api = ApiFalsa()
    salida = armar(modelo, api, registro).atender(MENSAJE)

    assert salida["tipo"] == "cancion"
    assert api.textos == [VERSO]  # al modelo NB le llega solo el verso
    assert salida["cancion"]["titulo"] == "Canción Uno"
    assert salida["cancion"]["busqueda_id"] == 7
    assert salida["enlaces"]["youtube"].startswith("https://www.youtube.com/results?search_query=")
    assert nombres_de_pasos(salida) == [
        "enrutador",
        "eslabon_1_extraer",
        "verso_literal",
        "minimo_palabras",
        "identificar_cancion",
        "eslabon_2_decidir",
        "candidata_valida",
        "enlaces_para_escuchar",
    ]
    assert salida["traza"]["llamadas_llm"] == 3
    assert salida["traza"]["llamadas_herramientas"] == 2
    # La frase del catálogo (letra) no pasa al modelo de lenguaje.
    assert "no debe llegar" not in modelo.pedidos[2][1]
    linea = json.loads(registro.ruta.read_text(encoding="utf-8").splitlines()[0])
    assert linea["ruta"]["flujo"] == "identificar" and linea["tipo"] == "cancion"


def test_2_ruta_distinta_catalogo_sin_usar_el_clasificador():
    modelo = ModeloFalso(Ruta=[ruta("catalogo", consulta="shakira")])
    api = ApiFalsa()
    salida = armar(modelo, api).atender("¿tienen canciones de Shakira?")

    assert salida["tipo"] == "catalogo"
    assert salida["catalogo"]["total"] == 2
    assert "2 canciones" in salida["respuesta"]
    assert api.textos == []  # no se llamó a /api/predict
    assert nombres_de_pasos(salida) == ["enrutador", "buscar_catalogo"]


def test_3_solicitud_incompleta_pide_informacion():
    modelo = ModeloFalso(Ruta=[ruta("aclarar")])
    api = ApiFalsa()
    salida = armar(modelo, api).atender("ayúdame a encontrar una canción que no me acuerdo")

    assert salida["tipo"] == "pedir_informacion"
    assert salida["respuesta"] == RESPUESTA_ACLARAR
    assert salida["traza"]["llamadas_herramientas"] == 0


def test_4_fuera_de_alcance_no_usa_herramientas():
    modelo = ModeloFalso(Ruta=[ruta("fuera_de_alcance")])
    api = ApiFalsa()
    salida = armar(modelo, api).atender("¿me pasas una receta de salteñas?")

    assert salida["tipo"] == "fuera_de_alcance"
    assert salida["respuesta"] == RESPUESTA_FUERA_DE_ALCANCE
    assert salida["traza"]["llamadas_llm"] == 1
    assert salida["traza"]["llamadas_herramientas"] == 0


def test_5_servicio_de_prediccion_caido_responde_claro_sin_inventar(registro):
    modelo = ModeloFalso(
        Ruta=[ruta("identificar")], Extraccion=[{"fragmento": VERSO, "pista_artista": None}]
    )
    salida = armar(modelo, ApiFalsa(caida=True), registro).atender(MENSAJE)

    assert salida["tipo"] == "error"
    assert salida["respuesta"] == RESPUESTA_SERVICIO_CAIDO
    assert salida["cancion"] is None and salida["enlaces"] is None
    assert salida["traza"]["errores"][0]["donde"] == "identificar_cancion"
    assert salida["pendiente"] == VERSO  # se puede reintentar sin volver a escribir
    assert json.loads(registro.ruta.read_text(encoding="utf-8"))["errores"]


# --- Decisiones con el resultado de la herramienta ---


def test_confianza_baja_pide_otra_linea_y_la_junta_con_la_anterior():
    api = ApiFalsa(confianza_baja=True)
    modelo = ModeloFalso(
        Ruta=[ruta("identificar"), ruta("identificar")],
        Extraccion=[
            {"fragmento": VERSO, "pista_artista": None},
            {"fragmento": "y la noche se fue", "pista_artista": None},
        ],
        Decision=[
            decision("pedir_otra_linea", None, None, "No estoy seguro, ¿otra línea?"),
            decision("pedir_otra_linea", None, None, "Sigo sin saber."),
        ],
    )
    agente = armar(modelo, api)
    primera = agente.atender(MENSAJE)
    assert primera["tipo"] == "pedir_informacion"
    assert primera["pendiente"] == VERSO
    assert len(primera["candidatas"]) == 3

    agente.atender("y la noche se fue", pendiente=primera["pendiente"])
    assert api.textos[-1] == f"{VERSO} y la noche se fue"


def test_politica_no_da_enlaces_con_confianza_baja_sin_pista():
    modelo = ModeloFalso(
        Ruta=[ruta("identificar")],
        Extraccion=[{"fragmento": VERSO, "pista_artista": None}],
        Decision=[decision("dar_enlaces")],  # el modelo se equivoca y quiere dar enlaces
    )
    salida = armar(modelo, ApiFalsa(confianza_baja=True)).atender(MENSAJE)

    assert salida["tipo"] == "pedir_informacion"
    assert salida["respuesta"] == RESPUESTA_OTRA_LINEA
    assert salida["enlaces"] is None
    assert "politica" in nombres_de_pasos(salida)


def test_pista_del_artista_elige_otra_candidata_aunque_la_confianza_sea_baja():
    modelo = ModeloFalso(
        Ruta=[ruta("identificar")],
        Extraccion=[{"fragmento": VERSO, "pista_artista": "shakira"}],
        Decision=[decision("dar_enlaces", "Canción Dos", "Shakira", "Es «Canción Dos».")],
    )
    salida = armar(modelo, ApiFalsa(confianza_baja=True)).atender(
        f"{MENSAJE}, creo que era de shakira"
    )

    assert salida["tipo"] == "cancion"
    assert salida["cancion"]["artista"] == "Shakira"
    assert "Shakira" in salida["enlaces"]["spotify"]
    politica = [p for p in salida["traza"]["pasos"] if p["nombre"] == "politica"]
    assert politica and politica[0]["ok"] is True


def test_cancion_que_no_es_candidata_se_reemplaza_por_la_politica():
    modelo = ModeloFalso(
        Ruta=[ruta("identificar")],
        Extraccion=[{"fragmento": VERSO, "pista_artista": None}],
        Decision=[decision("dar_enlaces", "Inventada", "Nadie")],
    )
    salida = armar(modelo, ApiFalsa()).atender(MENSAJE)

    assert salida["cancion"]["titulo"] == CANDIDATAS[0]["titulo"]
    assert "91 %" in salida["respuesta"]


# --- Verificaciones con código ---


def test_verso_que_no_esta_en_el_mensaje_no_se_usa():
    modelo = ModeloFalso(
        Ruta=[ruta("identificar")],
        Extraccion=[
            {"fragmento": "luna de papel sobre el mar azul y profundo", "pista_artista": None}
        ],
        Decision=[decision()],
    )
    api = ApiFalsa()
    salida = armar(modelo, api).atender(MENSAJE)

    assert api.textos == [MENSAJE]  # el modelo completó la letra: se usa lo que escribió la persona
    verificacion = next(p for p in salida["traza"]["pasos"] if p["nombre"] == "verso_literal")
    assert verificacion["ok"] is False


def test_menos_de_tres_palabras_pide_mas_sin_llamar_al_servicio():
    modelo = ModeloFalso(
        Ruta=[ruta("identificar")], Extraccion=[{"fragmento": "luna de", "pista_artista": None}]
    )
    api = ApiFalsa()
    salida = armar(modelo, api).atender("decía luna de")

    assert salida["tipo"] == "pedir_informacion"
    assert salida["pendiente"] == "luna de"
    assert api.textos == []


def test_enrutador_con_poca_confianza_pide_aclaracion():
    modelo = ModeloFalso(Ruta=[ruta("identificar", confianza=0.3)])
    salida = armar(modelo, ApiFalsa()).atender("eso")

    assert salida["respuesta"] == RESPUESTA_NO_ENTENDI
    assert salida["traza"]["ruta"]["flujo"] == "aclarar"


def test_servicio_rechaza_el_texto_y_se_pide_mas():
    modelo = ModeloFalso(
        Ruta=[ruta("identificar")], Extraccion=[{"fragmento": VERSO, "pista_artista": None}]
    )
    salida = armar(modelo, ApiFalsa(estado_predict=422)).atender(MENSAJE)

    assert salida["tipo"] == "pedir_informacion"
    assert salida["respuesta"].startswith("Escribe al menos 3 palabras")


# --- Fallas del modelo de lenguaje ---


def test_gemini_caido_en_el_enrutador_responde_claro(registro):
    modelo = ModeloFalso(Ruta=[ErrorModelo("Gemini respondió 503: no disponible")])
    salida = armar(modelo, ApiFalsa(), registro).atender(MENSAJE)

    assert salida["tipo"] == "error"
    assert salida["respuesta"] == RESPUESTA_MODELO_CAIDO
    assert salida["traza"]["errores"][0]["donde"] == "modelo_de_lenguaje"


def test_gemini_caido_en_el_eslabon_1_busca_el_mensaje_entero():
    modelo = ModeloFalso(
        Ruta=[ruta("identificar")],
        Extraccion=[ErrorModelo("Gemini respondió 504: tiempo agotado")],
        Decision=[decision()],
    )
    api = ApiFalsa()
    salida = armar(modelo, api).atender(MENSAJE)

    assert salida["tipo"] == "cancion"
    assert api.textos == [MENSAJE]  # sin el eslabón 1 se busca el mensaje completo
    assert salida["traza"]["errores"][0]["donde"] == "eslabon_1_extraer"
    assert salida["traza"]["llamadas_llm"] == 3


def test_gemini_caido_en_el_eslabon_2_decide_la_politica():
    modelo = ModeloFalso(
        Ruta=[ruta("identificar")],
        Extraccion=[{"fragmento": VERSO, "pista_artista": None}],
        Decision=[ErrorModelo("tiempo agotado")],
    )
    salida = armar(modelo, ApiFalsa()).atender(MENSAJE)

    assert salida["tipo"] == "cancion"
    assert salida["traza"]["errores"][0]["donde"] == "eslabon_2_decidir"


def test_token_de_sesion_llega_al_servicio():
    modelo = ModeloFalso(
        Ruta=[ruta("identificar")],
        Extraccion=[{"fragmento": VERSO, "pista_artista": None}],
        Decision=[decision()],
    )
    api = ApiFalsa()
    armar(modelo, api).atender(MENSAJE, token="abc")
    assert api.cabeceras == ["Bearer abc"]
