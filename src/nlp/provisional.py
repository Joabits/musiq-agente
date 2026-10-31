"""Versiones mínimas de los pasos de otros integrantes, mientras no estén en staging.

preprocessing.py las usa solo si falla el import del archivo real. Cuando
limpieza.py, normalizacion.py y tokenizacion.py estén en staging, este archivo
se borra.
"""

import re
import unicodedata

_PALABRA = re.compile(r"[a-záéíóúüñ]+")


def limpiar_marcas(texto: str) -> str:
    """Provisional de src/nlp/limpieza.py (Frontend 2): quita [Coro], [Verso 1: …]."""
    return re.sub(r"\[[^\]]*\]", " ", texto)


def normalizar(texto: str, tildes: bool = True) -> str:
    """Provisional de src/nlp/normalizacion.py (Backend 1): minúsculas y espacios."""
    texto = " ".join(texto.lower().split())
    return texto if tildes else quitar_tildes(texto)


def quitar_tildes(texto: str) -> str:
    """Provisional de src/nlp/normalizacion.py (Backend 1): quita tildes, conserva la ñ."""
    texto = texto.replace("ñ", "\0")
    sin_tildes = "".join(
        c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn"
    )
    return sin_tildes.replace("\0", "ñ")


def tokenizar(texto_normalizado: str) -> list[str]:
    """Provisional de src/nlp/tokenizacion.py (Backend 1): palabras del español."""
    return _PALABRA.findall(texto_normalizado)
