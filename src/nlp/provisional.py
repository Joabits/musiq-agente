"""Versión mínima de limpiar_marcas mientras src/nlp/limpieza.py (Frontend 2) no esté en staging.

preprocessing.py la usa solo si ese archivo no existe. Cuando esté, este archivo se borra.
"""

import re


def limpiar_marcas(texto: str) -> str:
    """Provisional de src/nlp/limpieza.py: quita [Coro], [Verso 1: …] y (x2)."""
    return re.sub(r"\[[^\]]*\]|\(x?\d+\)", " ", texto)
