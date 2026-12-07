"""Comparaciones de texto que hace el código (no el modelo de lenguaje)."""

from __future__ import annotations

import re
import unicodedata


def normalizar(texto: str) -> str:
    """Minúsculas, sin tildes ni signos, espacios simples: «¿Qué Pasó?» -> «que paso».

    La ñ queda como n: da igual, porque los dos lados de cada comparación pasan por aquí.
    """
    sin_tildes = unicodedata.normalize("NFKD", texto.lower())
    sin_tildes = "".join(c for c in sin_tildes if not unicodedata.combining(c))
    return " ".join(re.findall(r"[a-z0-9]+", sin_tildes))


def contar_palabras(texto: str) -> int:
    return len(normalizar(texto).split())


def esta_en(fragmento: str, mensaje: str) -> bool:
    """True si las palabras del fragmento aparecen seguidas y en orden dentro del mensaje.

    Así se comprueba que el modelo copió la letra de la persona y no la inventó ni la completó.
    """
    parte, todo = normalizar(fragmento), normalizar(mensaje)
    return bool(parte) and f" {parte} " in f" {todo} "


def coincide_artista(pista: str | None, artista: str) -> bool:
    """La pista «shakira» coincide con «Shakira» y «bad bunny» con «Bad Bunny & Drake»."""
    if not pista:
        return False
    pista_n, artista_n = normalizar(pista), normalizar(artista)
    return bool(pista_n) and (pista_n in artista_n or artista_n in pista_n)
