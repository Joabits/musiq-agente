"""Descarga del dataset de letras de Genius desde Kaggle.

Dataset público:
    carlosgdcj/genius-song-lyrics-with-language-information

Requiere credenciales de Kaggle en `~/.kaggle/kaggle.json` o en las variables de
entorno `KAGGLE_USERNAME` y `KAGGLE_KEY` (nunca se suben a Git).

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
from pathlib import Path

from src.config import RAIZ

DATASET_KAGGLE = "carlosgdcj/genius-song-lyrics-with-language-information"
ARCHIVO_CRUDO = RAIZ / "data" / "raw" / "song_lyrics.csv"
RUTA_KAGGLE_JSON = Path.home() / ".kaggle" / "kaggle.json"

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

    usuario, clave = cargar_credenciales(ruta_kaggle_json)
    os.environ["KAGGLE_USERNAME"] = usuario
    os.environ["KAGGLE_KEY"] = clave

    destino.parent.mkdir(parents=True, exist_ok=True)
    zip_temporal = destino.parent / "genius-song-lyrics.zip"

    # Si está instalado el CLI oficial de Kaggle lo usa; si no, descarga por HTTPS directo
    # de la API v1 de Kaggle con autenticación básica (sin depender de paquetes extra).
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

