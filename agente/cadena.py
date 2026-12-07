"""Patrón 4, Prompt chaining: el especialista «identificar» encadena dos llamadas al modelo.

    eslabón 1 (modelo rápido)  extrae el verso y la pista del artista
    verificación (código)      el verso está en el mensaje y tiene al menos 3 palabras
    herramienta                identificar_cancion -> POST /api/predict (Naive Bayes)
    eslabón 2 (modelo)         con el resultado real decide: dar enlaces o pedir otra línea
    política (código)          la canción elegida es una candidata y los enlaces están permitidos
    herramienta                enlaces_para_escuchar

La salida de cada paso es la entrada del siguiente, y el código revisa cada una. Si un eslabón
falla, la cadena no se corta: sin el 1 se busca el mensaje entero; sin el 2 decide la política.
"""

from __future__ import annotations

import json
import time
from typing import Literal

from pydantic import BaseModel, Field

from agente.herramientas import (
    ENLACES,
    IDENTIFICAR,
    ErrorEntrada,
    ErrorServicio,
    ServicioMusiq,
    enlaces_para_escuchar,
)
from agente.llm import ErrorModelo, ModeloLenguaje
from agente.registro import Traza
from agente.texto import coincide_artista, contar_palabras, esta_en, normalizar

MIN_PALABRAS = 3
MAX_LARGO_RESPUESTA = 500

SISTEMA_EXTRAER = """Eres el primer paso de una cadena que identifica canciones en español. \
Del mensaje de la persona, separa las palabras de la letra y la pista del artista.

Reglas:
- fragmento: copia literal de las palabras de la letra, tal como las escribió la persona y en \
el mismo orden. No agregues, completes, corrijas ni traduzcas nada. Quita solo lo que no es \
letra, como «hay una canción que dice», «creo que era de…» o «¿cuál es?».
- Si el mensaje no tiene palabras de la letra, deja fragmento vacío.
- pista_artista: el artista o grupo que menciona la persona, tal como lo escribió. null si no \
menciona ninguno."""

SISTEMA_DECIDIR = """Eres el último paso de una cadena que identifica canciones. Recibes en \
JSON el resultado real de la herramienta identificar_cancion (el modelo Naive Bayes de Musiq) \
y decides qué hacer.

Acciones:
- dar_enlaces: la canción quedó identificada. Elige una de las candidatas y copia su título y \
su artista exactos. Elígela si confianza_baja es false (normalmente la primera), o si \
pista_artista coincide con el artista de una candidata (elige esa).
- pedir_otra_linea: confianza_baja es true y la pista no coincide con ninguna candidata. Pide \
otra línea de la letra o el nombre del artista.

respuesta: una o dos frases en español para la persona. Si das enlaces, nombra la canción \
entre comillas «» con su artista y di la probabilidad en porcentaje. Nunca escribas versos ni \
letras de canciones. No inventes datos que no estén en el JSON."""

RESPUESTA_SIN_LETRA = (
    "No encontré palabras de la letra en tu mensaje. Escríbeme al menos 3 palabras de la "
    "canción y te digo cuál es."
)
RESPUESTA_POCAS_PALABRAS = (
    "Con eso no me alcanza: necesito al menos 3 palabras de la letra. ¿Recuerdas un poco más?"
)
RESPUESTA_SERVICIO_CAIDO = (
    "El servicio que reconoce las canciones no está respondiendo ahora. Intenta de nuevo en "
    "unos minutos: no voy a adivinar la canción."
)
RESPUESTA_OTRA_LINEA = (
    "No estoy seguro de qué canción es. ¿Me escribes otra línea de la letra o el nombre del "
    "artista?"
)


class Extraccion(BaseModel):
    """Salida del eslabón 1."""

    fragmento: str = Field(description="Copia literal de las palabras de la letra, o vacío.")
    pista_artista: str | None = Field(default=None, description="Artista mencionado, o null.")


class Decision(BaseModel):
    """Salida del eslabón 2: la acción que propone el modelo, que el código valida."""

    accion: Literal["dar_enlaces", "pedir_otra_linea"]
    titulo: str | None = Field(default=None, description="Título exacto de la candidata elegida.")
    artista: str | None = Field(default=None, description="Artista exacto de esa candidata.")
    respuesta: str = Field(description="Una o dos frases en español para la persona.")


def salida(tipo: str, respuesta: str, **extra) -> dict:
    base = {
        "tipo": tipo,
        "respuesta": respuesta,
        "cancion": None,
        "candidatas": None,
        "enlaces": None,
        "catalogo": None,
        "pendiente": None,
    }
    return {**base, **extra}


def _porcentaje(probabilidad: float) -> str:
    return f"{probabilidad * 100:.0f} %"


class CadenaIdentificar:
    def __init__(self, modelo: ModeloLenguaje, servicio: ServicioMusiq) -> None:
        self.modelo = modelo
        self.servicio = servicio

    def ejecutar(
        self, mensaje: str, pendiente: str | None, token: str | None, traza: Traza
    ) -> dict:
        # --- Eslabón 1: extraer el verso y la pista (modelo rápido). ---
        traza.gastar_llm()
        try:
            extraccion, uso = self.modelo.estructurado(
                Extraccion,
                f"Mensaje de la persona:\n{mensaje}",
                sistema=SISTEMA_EXTRAER,
                rapido=True,
            )
            traza.llm("eslabon_1_extraer", uso, extraccion.model_dump())
        except ErrorModelo as e:
            # Sin el eslabón 1 la cadena sigue: el router ya vio letra, se busca el mensaje entero.
            traza.error("eslabon_1_extraer", str(e))
            extraccion = None

        # --- Verificación con código: el verso salió del mensaje y alcanza para buscar. ---
        fragmento = extraccion.fragmento.strip() if extraccion else mensaje
        pista = extraccion.pista_artista if extraccion else None
        if extraccion is None:
            traza.verificacion("verso_literal", False, "sin eslabón 1: se usa el mensaje completo")
        elif not normalizar(fragmento):
            traza.verificacion("hay_letra", False, "el eslabón 1 no encontró letra")
            return salida("pedir_informacion", RESPUESTA_SIN_LETRA, pendiente=pendiente)
        elif esta_en(fragmento, mensaje):
            traza.verificacion("verso_literal", True, "el verso está tal cual en el mensaje")
        else:
            # El modelo cambió o completó palabras: no se le cree y se usa el mensaje completo.
            # Medido con el modelo real, el verso con palabras de más pierde de 1 a 2 puntos.
            traza.verificacion(
                "verso_literal", False, "el verso no está en el mensaje: se usa el mensaje completo"
            )
            fragmento = mensaje
        consulta = f"{pendiente} {fragmento}".strip() if pendiente else fragmento
        if contar_palabras(consulta) < MIN_PALABRAS:
            traza.verificacion("minimo_palabras", False, f"menos de {MIN_PALABRAS} palabras")
            return salida("pedir_informacion", RESPUESTA_POCAS_PALABRAS, pendiente=consulta)
        traza.verificacion("minimo_palabras", True, f"{contar_palabras(consulta)} palabras")

        # --- Herramienta: el servicio de predicción del primer parcial. ---
        traza.gastar_herramienta()
        inicio = time.perf_counter()
        argumentos = {"fragmento": consulta}
        try:
            resultado = self.servicio.identificar_cancion(consulta, token)
        except ErrorEntrada as e:
            traza.herramienta(IDENTIFICAR.nombre, argumentos, None, _ms(inicio), str(e))
            return salida("pedir_informacion", f"{e}. ¿Me escribes un poco más de la letra?")
        except ErrorServicio as e:
            traza.herramienta(IDENTIFICAR.nombre, argumentos, None, _ms(inicio), str(e))
            traza.error(IDENTIFICAR.nombre, str(e))
            return salida("error", RESPUESTA_SERVICIO_CAIDO, pendiente=consulta)
        traza.herramienta(IDENTIFICAR.nombre, argumentos, resultado, _ms(inicio))

        # --- Eslabón 2: con el resultado real, el modelo decide qué hacer. ---
        entrada = {
            "mensaje": mensaje,
            "fragmento_usado": consulta,
            "pista_artista": pista,
            "resultado": {k: v for k, v in resultado.items() if k != "busqueda_id"},
        }
        try:
            traza.gastar_llm()
            decision, uso = self.modelo.estructurado(
                Decision,
                json.dumps(entrada, ensure_ascii=False, indent=1),
                sistema=SISTEMA_DECIDIR,
                rapido=False,
            )
            traza.llm("eslabon_2_decidir", uso, decision.model_dump())
        except ErrorModelo as e:
            # Ya hay predicción: decide la política de abajo y el error queda en el registro.
            traza.error("eslabon_2_decidir", str(e))
            decision = None

        return self._aplicar_politica(decision, resultado, pista, consulta, traza)

    def _aplicar_politica(
        self,
        decision: Decision | None,
        resultado: dict,
        pista: str | None,
        consulta: str,
        traza: Traza,
    ) -> dict:
        """El código tiene la última palabra: qué canción se puede mostrar y cuándo hay enlaces."""
        candidatas = resultado["candidatas"]
        elegida, texto = None, None

        if decision is None:
            elegida = _por_politica(resultado, pista)
            traza.verificacion("politica", True, "sin eslabón 2: decide la política del código")
        elif decision.accion == "dar_enlaces":
            elegida = _buscar(candidatas, decision.titulo, decision.artista)
            if elegida is None:
                traza.verificacion(
                    "candidata_valida", False, "el modelo eligió una canción que no es candidata"
                )
                elegida = _por_politica(resultado, pista)
            elif resultado["confianza_baja"] and not coincide_artista(pista, elegida["artista"]):
                traza.verificacion(
                    "politica",
                    False,
                    "con confianza baja solo hay enlaces si la pista del artista coincide",
                )
                elegida = None
            else:
                traza.verificacion("candidata_valida", True, "la canción es una candidata")
                if resultado["confianza_baja"]:
                    traza.verificacion(
                        "politica", True, "confianza baja, pero la pista del artista coincide"
                    )
                texto = decision.respuesta
        else:
            traza.verificacion("politica", True, "el modelo pide otra línea")
            texto = decision.respuesta

        if elegida is None:
            return salida(
                "pedir_informacion",
                _recortar(texto) if texto else RESPUESTA_OTRA_LINEA,
                candidatas=candidatas[:3],
                pendiente=consulta,
            )

        traza.gastar_herramienta()
        inicio = time.perf_counter()
        enlaces = enlaces_para_escuchar(elegida["titulo"], elegida["artista"])
        traza.herramienta(
            ENLACES.nombre,
            {"titulo": elegida["titulo"], "artista": elegida["artista"]},
            enlaces,
            _ms(inicio),
        )
        if texto is None:
            texto = (
                f"Es «{elegida['titulo']}» de {elegida['artista']} "
                f"({_porcentaje(elegida['probabilidad'])} según el modelo). "
                "Aquí la puedes escuchar."
            )
        return salida(
            "cancion",
            _recortar(texto),
            cancion={**elegida, "busqueda_id": resultado.get("busqueda_id")},
            candidatas=candidatas,
            enlaces=enlaces,
        )


def _buscar(candidatas: list[dict], titulo: str | None, artista: str | None) -> dict | None:
    for c in candidatas:
        if normalizar(c["titulo"]) == normalizar(titulo or "") and normalizar(
            c["artista"]
        ) == normalizar(artista or ""):
            return c
    return None


def _por_politica(resultado: dict, pista: str | None) -> dict | None:
    """Lo que haría el código solo: la pista del artista manda; si no, la confianza."""
    for c in resultado["candidatas"]:
        if coincide_artista(pista, c["artista"]):
            return c
    return None if resultado["confianza_baja"] else resultado["candidatas"][0]


def _recortar(texto: str) -> str:
    texto = texto.strip()
    return texto if len(texto) <= MAX_LARGO_RESPUESTA else texto[: MAX_LARGO_RESPUESTA - 1] + "…"


def _ms(inicio: float) -> int:
    return int((time.perf_counter() - inicio) * 1000)
