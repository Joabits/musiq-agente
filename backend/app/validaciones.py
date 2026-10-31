"""Reglas del fragmento y del archivo que recibe la API."""

import csv
import io
from pathlib import Path

from src.config import cargar_params
from src.nlp.preprocessing import normalizar, tokenizar

LIMITES = cargar_params()["api"]
EXTENSIONES = (".csv", ".txt")


def error_del_texto(texto: str) -> str | None:
    """Mensaje para el usuario si el fragmento no se puede buscar, o None si está bien."""
    texto = texto.strip()
    if not texto:
        return "El texto está vacío"
    if len(texto) > LIMITES["max_caracteres"]:
        return f"El texto supera los {LIMITES['max_caracteres']} caracteres"
    # Se cuentan las palabras como las ve el modelo: «🔥 🔥 🔥» no son tres palabras.
    if len(tokenizar(normalizar(texto))) < LIMITES["min_palabras"]:
        return f"Escribe al menos {LIMITES['min_palabras']} palabras"
    return None


def error_del_archivo(nombre: str) -> str | None:
    if Path(nombre).suffix.lower() not in EXTENSIONES:
        return "El archivo debe ser .csv o .txt"
    return None


def leer_fragmentos(nombre: str, contenido: bytes) -> list[tuple[int, str]]:
    """(número de fila, fragmento). En un .txt, un fragmento por línea y se saltan las
    líneas vacías; en un .csv, la columna «texto». Lanza ValueError si el archivo no sirve.
    """
    try:
        texto = contenido.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError("El archivo debe estar en UTF-8") from None
    if Path(nombre).suffix.lower() == ".csv":
        lector = csv.DictReader(io.StringIO(texto))
        if "texto" not in (lector.fieldnames or []):
            raise ValueError("El .csv necesita una columna «texto»")
        filas = [(n, fila["texto"] or "") for n, fila in enumerate(lector, 1)]
    else:
        filas = [(n, linea) for n, linea in enumerate(texto.splitlines(), 1) if linea.strip()]
    if not filas:
        raise ValueError("El archivo no tiene fragmentos")
    if len(filas) > LIMITES["max_filas_archivo"]:
        raise ValueError(f"El archivo supera las {LIMITES['max_filas_archivo']} filas")
    return filas
