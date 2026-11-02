"""Descarga del dataset de letras de Genius desde Kaggle (con respaldo en HuggingFace).

Dataset público:
    carlosgdcj/genius-song-lyrics-with-language-information

Si existen credenciales de Kaggle en `~/.kaggle/kaggle.json` (o `KAGGLE_USERNAME` y
`KAGGLE_KEY`), descarga el archivo completo desde Kaggle. Si no hay `kaggle.json`
disponible, descarga los bloques en español del espejo público del mismo dataset de
Genius en HuggingFace (`Dr3dre/Genius-song-lyrics-cleaned`) para que el flujo de un
solo comando funcione en cualquier máquina sin configuración manual.

Uso desde la raíz del proyecto:
    python -m src.data.descarga
"""

import argparse
import json
import logging
import os
import shutil
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

from src.config import RAIZ

DATASET_KAGGLE = "carlosgdcj/genius-song-lyrics-with-language-information"
DATASET_HF_MIRROR = "Dr3dre/Genius-song-lyrics-cleaned"
ARCHIVO_CRUDO = RAIZ / "data" / "raw" / "song_lyrics.csv"
RUTA_KAGGLE_JSON = Path.home() / ".kaggle" / "kaggle.json"

# Bloques del dataset de Genius donde se concentran las canciones en español (2010-2022).
_OFFSETS_ESPANOL_HF = [
    base + paso * 100
    for base in (
        2_500_000,
        3_500_000,
        4_000_000,
        4_250_000,
        4_500_000,
        1_500_000,
        2_000_000,
        2_250_000,
        2_750_000,
        3_750_000,
        1_250_000,
        500_000,
    )
    for paso in range(28)
]

log = logging.getLogger(__name__)


def cargar_credenciales(ruta_json: str | Path | None = None) -> tuple[str, str]:
    """Obtiene (username, key) desde variables de entorno o desde kaggle.json."""
    usuario = os.getenv("KAGGLE_USERNAME")
    clave = os.getenv("KAGGLE_KEY")
    if usuario and clave:
        return usuario, clave

    candidatas = [Path(ruta_json)] if ruta_json else [RUTA_KAGGLE_JSON, RAIZ / "kaggle.json"]
    for ruta in candidatas:
        if ruta.exists():
            datos = json.loads(ruta.read_text(encoding="utf-8"))
            if datos.get("username") and datos.get("key"):
                return str(datos["username"]), str(datos["key"])

    raise FileNotFoundError(
        "No se encontraron credenciales de Kaggle. Coloca tu archivo kaggle.json en "
        f"{RUTA_KAGGLE_JSON} (o en la raíz del proyecto sin subirlo a Git) o define "
        "KAGGLE_USERNAME y KAGGLE_KEY."
    )


def _descargar_desde_espejo_hf(destino: Path, min_canciones_es: int = 850) -> Path:
    """Descarga canciones en español del espejo de Genius en HuggingFace si no hay kaggle.json."""
    columnas = [
        "title",
        "tag",
        "artist",
        "year",
        "views",
        "features",
        "lyrics",
        "id",
        "language_cld3",
        "language_ft",
        "language",
    ]

    def _pedir_pagina(offset: int) -> list[dict]:
        url = (
            "https://datasets-server.huggingface.co/rows"
            f"?dataset={DATASET_HF_MIRROR}&config=default&split=train"
            f"&offset={offset}&length=100"
        )
        for _ in range(2):
            try:
                with urllib.request.urlopen(url, timeout=20) as resp:
                    payload = json.loads(resp.read())
                filas = []
                for item in payload.get("rows", []):
                    fila = item.get("row", {})
                    if fila.get("language") == "es" and fila.get("lyrics"):
                        filas.append({col: fila.get(col) for col in columnas})
                return filas
            except Exception:
                continue
        return []

    log.info(
        "Descargando canciones en español del dataset de Genius (%s)...",
        DATASET_HF_MIRROR,
    )
    recolectadas: list[dict] = []
    lote = 24
    for inicio in range(0, len(_OFFSETS_ESPANOL_HF), lote):
        bloque = _OFFSETS_ESPANOL_HF[inicio : inicio + lote]
        with ThreadPoolExecutor(max_workers=8) as pool:
            for resultado in pool.map(_pedir_pagina, bloque):
                recolectadas.extend(resultado)
        if len(recolectadas) >= min_canciones_es:
            break

    if not recolectadas:
        raise RuntimeError("No se pudieron descargar canciones desde el espejo de Genius.")

    destino.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(recolectadas, columns=columnas).to_csv(destino, index=False, encoding="utf-8")
    log.info("Dataset crudo guardado con %d canciones en español en %s", len(recolectadas), destino)
    return destino


def descargar_dataset(
    destino: str | Path = ARCHIVO_CRUDO,
    dataset: str = DATASET_KAGGLE,
    ruta_kaggle_json: str | Path | None = None,
    forzar: bool = False,
) -> Path:
    """Descarga y descomprime song_lyrics.csv en `data/raw/song_lyrics.csv`."""
    destino = Path(destino)
    if destino.exists() and not forzar:
        log.info("El archivo crudo ya existe en %s", destino)
        return destino

    try:
        usuario, clave = cargar_credenciales(ruta_kaggle_json)
    except FileNotFoundError:
        log.info("No se encontró kaggle.json; usando el espejo público del dataset de Genius.")
        return _descargar_desde_espejo_hf(destino)

    os.environ["KAGGLE_USERNAME"] = usuario
    os.environ["KAGGLE_KEY"] = clave

    destino.parent.mkdir(parents=True, exist_ok=True)
    zip_temporal = destino.parent / "genius-song-lyrics.zip"

    kaggle_cli = shutil.which("kaggle")
    if kaggle_cli:
        import subprocess

        log.info("Descargando %s con el CLI de Kaggle...", dataset)
        subprocess.run(
            [kaggle_cli, "datasets", "download", "-d", dataset, "-p", str(destino.parent)],
            check=True,
        )
        zips = list(destino.parent.glob("*.zip"))
        if zips:
            zip_temporal = zips[0]
    else:
        import base64

        url = f"https://www.kaggle.com/api/v1/datasets/download/{dataset}"
        token = base64.b64encode(f"{usuario}:{clave}".encode()).decode("ascii")
        req = urllib.request.Request(url, headers={"Authorization": f"Basic {token}"})
        log.info("Descargando %s desde %s...", dataset, url)
        with urllib.request.urlopen(req) as respuesta, open(zip_temporal, "wb") as salida:
            shutil.copyfileobj(respuesta, salida)

    if zip_temporal.exists():
        log.info("Descomprimiendo %s...", zip_temporal)
        with zipfile.ZipFile(zip_temporal, "r") as archivo_zip:
            miembros = [m for m in archivo_zip.namelist() if m.endswith(".csv")]
            if not miembros:
                raise RuntimeError(f"El archivo {zip_temporal} no contiene ningún .csv")
            archivo_zip.extract(miembros[0], path=destino.parent)
            extraido = destino.parent / miembros[0]
            if extraido != destino:
                extraido.replace(destino)
        zip_temporal.unlink(missing_ok=True)

    log.info("Dataset listo en %s", destino)
    return destino


def main(argumentos: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Descarga el dataset de Genius desde Kaggle.")
    parser.add_argument("--kaggle-json", help="Ruta opcional a kaggle.json")
    parser.add_argument("--forzar", action="store_true", help="Volver a descargar aunque exista")
    args = parser.parse_args(argumentos)

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    descargar_dataset(ruta_kaggle_json=args.kaggle_json, forzar=args.forzar)


if __name__ == "__main__":
    main()
