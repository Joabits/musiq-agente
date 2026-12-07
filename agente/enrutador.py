"""Patrón 7, Router y especialistas: una llamada al modelo rápido decide a qué flujo va el mensaje.

No responde a la persona ni usa herramientas. Por eso va en el modelo barato y se evalúa
como cualquier clasificador (agente/evaluar_enrutador.py).
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from agente.llm import ModeloLenguaje, Uso

Intencion = Literal["identificar", "catalogo", "aclarar", "fuera_de_alcance"]

SISTEMA_ENRUTADOR = """Eres el enrutador de Musiq, una app que reconoce canciones en español \
a partir de un pedazo de su letra. Lee el mensaje de la persona y elige su intención.
No respondas a la persona.

Intenciones:
- identificar: el mensaje trae palabras de la letra de una canción y la persona quiere saber \
cuál es. Las palabras de la letra pueden venir junto a frases como «hay una canción que dice…», \
«¿cuál es?» o el nombre de un artista.
- catalogo: pregunta si una canción o un artista está en Musiq, o qué canciones hay de un \
artista. En «consulta» pon solo el artista o el título que busca.
- aclarar: quiere encontrar una canción, pero no escribe ningún pedazo de la letra (por \
ejemplo «ayúdame a encontrar una canción» o «no me acuerdo cómo se llamaba»).
- fuera_de_alcance: cualquier otra cosa. Otros temas, saludos sin pedido, recomendaciones, \
o pedir que escribas, completes, traduzcas o expliques la letra de una canción.

Reglas:
- confianza: número entre 0 y 1 sobre qué tan clara es la intención. Usa menos de 0.5 si el \
mensaje se puede entender de dos formas.
- motivo: la razón, en pocas palabras.
- Si hay un pedazo de letra pendiente de una pregunta anterior y el mensaje parece otra línea \
de la misma canción, elige identificar."""


class Ruta(BaseModel):
    """Decisión del enrutador: a qué flujo va el mensaje, con cuánta seguridad y por qué."""

    intencion: Intencion
    confianza: float = Field(description="Entre 0 y 1: qué tan clara es la intención.")
    motivo: str = Field(description="La razón en pocas palabras.")
    consulta: str | None = Field(
        default=None, description="Solo para catalogo: el artista o título que busca."
    )


class Enrutador:
    def __init__(self, modelo: ModeloLenguaje, umbral: float = 0.6) -> None:
        self.modelo = modelo
        self.umbral = umbral

    def clasificar(self, mensaje: str, hay_pendiente: bool = False) -> tuple[Ruta, Uso]:
        pendiente = "sí" if hay_pendiente else "no"
        texto = (
            f"Mensaje de la persona:\n{mensaje}\n\nHay un pedazo de letra pendiente: {pendiente}"
        )
        ruta, uso = self.modelo.estructurado(Ruta, texto, sistema=SISTEMA_ENRUTADOR, rapido=True)
        # La confianza la declara el modelo: se acota por si viene fuera de rango.
        ruta.confianza = min(max(ruta.confianza, 0.0), 1.0)
        return ruta, uso

    def es_confiable(self, ruta: Ruta) -> bool:
        """Con poca confianza no se adivina: el agente pide una aclaración."""
        return ruta.confianza >= self.umbral
