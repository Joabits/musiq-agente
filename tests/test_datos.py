"""Pruebas del armado de catálogo, extracción de fragmentos, división 80/20 y descarga."""

import copy
import io
import json

import pandas as pd
import pytest

from src.config import cargar_params
from src.data import descarga
from src.data.catalogo import resumen_del_catalogo
from src.data.descarga import cargar_credenciales
from src.data.fragmentos import (
    construir_dataset,
    es_cancion_valida,
    extraer_fragmentos_de_letra,
)


def _letra_de_prueba(prefijo: str, n_fragmentos: int = 12) -> str:
    versos = [
        f"[Verso {i}]"
        f"\n{prefijo} verso número {i} bajo la luna brillante (x2)"
        f"\ncaminando por la playa con el viento del mar {i}"
        for i in range(n_fragmentos)
    ]
    return "12 ContributorsCanción Lyrics\n" + "\n".join(versos) + "5Embed"


def test_extraer_fragmentos_limpia_marcas_y_agrupa_de_a_dos_lineas():
    letra = (
        "[Intro]\n"
        "Guardé tu risa en una caja azul (x2)\n"
        "y la escondí debajo de la cuna\n"
        "[Coro]\n"
        "abro la ventana azul para escuchar\n"
        "los tambores lejanos de la lunaEmbed"
    )
    fragmentos = extraer_fragmentos_de_letra(letra, lineas_por_fragmento=2, min_palabras=3)
    assert len(fragmentos) == 2
    assert fragmentos[0] == "Guardé tu risa en una caja azul\ny la escondí debajo de la cuna"
    assert "[Coro]" not in fragmentos[1]
    assert "Embed" not in fragmentos[1]


def test_extraer_fragmentos_elimina_estribillos_duplicados():
    estribillo_1 = "¡Y aunque se apague la noche, yo sigo bailando!\nLas estrellas se van a dormir."
    estribillo_2 = "y aunque se apague la noche yo sigo bailando\nlas estrellas se van a dormir"
    letra = f"[Coro]\n{estribillo_1}\n[Coro]\n{estribillo_2}"
    fragmentos = extraer_fragmentos_de_letra(letra, lineas_por_fragmento=2)
    assert fragmentos == [estribillo_1]


def test_es_cancion_valida_descarta_traducciones_y_tracklists():
    assert es_cancion_valida("Ventana Azul", "Mara Sol") is True
    assert es_cancion_valida(" Song - Traducción al Español", "Genius Traducciones") is False
    assert es_cancion_valida("Álbum Tracklist", "Varios") is False
    assert es_cancion_valida("", "Artista") is False


def test_construir_dataset_filtra_espanol_min_fragmentos_y_divide_80_20(tmp_path):
    params = copy.deepcopy(cargar_params())
    params["datos"]["catalogo"] = 2
    params["datos"]["min_fragmentos"] = 10
    params["entrenamiento"]["datos"] = str(tmp_path / "fragmentos.csv")

    crudo = tmp_path / "song_lyrics.csv"
    pd.DataFrame([
        {
            "title": "Canción Popular",
            "artist": "Artista Uno",
            "views": 50000,
            "year": 2023,
            "language": "es",
            "tag": "pop",
            "lyrics": _letra_de_prueba("primera", 12),
        },
        {
            "title": "En Inglés",
            "artist": "Artist Two",
            "views": 90000,
            "year": 2023,
            "language": "en",
            "tag": "pop",
            "lyrics": _letra_de_prueba("english", 12),
        },
        {
            "title": "Muy Corta",
            "artist": "Artista Tres",
            "views": 80000,
            "year": 2022,
            "language": "es",
            "tag": "pop",
            "lyrics": _letra_de_prueba("corta", 4),
        },
        {
            "title": "Segunda Canción",
            "artist": "Artista Uno",
            "views": 40000,
            "year": 2024,
            "language": "es",
            "tag": "urbano",
            "lyrics": _letra_de_prueba("segunda", 10),
        },
        {
            "title": "Tercera Canción",
            "artist": "Artista Cuatro",
            "views": 10000,
            "year": 2021,
            "language": "es",
            "tag": "rock",
            "lyrics": _letra_de_prueba("tercera", 10),
        },
    ]).to_csv(crudo, index=False)

    fragmentos, catalogo = construir_dataset(
        ruta_cruda=crudo,
        params=params,
        ruta_salida=tmp_path / "fragmentos.csv",
        ruta_catalogo=tmp_path / "catalogo.csv",
    )

    assert list(catalogo["titulo"]) == ["Canción Popular", "Segunda Canción"]
    assert set(fragmentos.columns) == {"titulo", "artista", "fragmento", "particion"}
    por_cancion = fragmentos.groupby("titulo")["particion"].value_counts().unstack(fill_value=0)
    assert por_cancion.loc["Segunda Canción", "train"] == 8
    assert por_cancion.loc["Segunda Canción", "test"] == 2

    resumen = resumen_del_catalogo(fragmentos)
    assert resumen["canciones"] == 2
    assert resumen["min_fragmentos_por_cancion"] == 10


def test_cargar_credenciales_lee_kaggle_json(tmp_path, monkeypatch):
    monkeypatch.delenv("KAGGLE_USERNAME", raising=False)
    monkeypatch.delenv("KAGGLE_KEY", raising=False)
    ruta = tmp_path / "kaggle.json"
    ruta.write_text('{"username": "julio", "key": "secreto123"}', encoding="utf-8")
    assert cargar_credenciales(ruta) == ("julio", "secreto123")



def _espejo_falso(monkeypatch, responde):
    """Reemplaza HuggingFace: `responde(url)` da las filas de la página o lanza un error."""

    def urlopen(url, timeout=None):
        filas = [{"row": {"language": "es", "lyrics": "letra"}} for _ in range(responde(url))]
        return io.BytesIO(json.dumps({"rows": filas}).encode())

    monkeypatch.setattr(descarga.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(descarga.time, "sleep", lambda _: None)


def test_espejo_guarda_las_canciones_si_llega_al_minimo(monkeypatch, tmp_path):
    _espejo_falso(monkeypatch, lambda _: 100)
    destino = descarga._descargar_desde_espejo_hf(tmp_path / "crudo.csv", min_canciones_es=150)
    assert len(pd.read_csv(destino)) >= 150


def test_espejo_reintenta_una_pagina_limitada(monkeypatch, tmp_path):
    intentos = []

    def responde(url):
        intentos.append(url)
        if intentos.count(url) == 1:
            raise OSError("HTTP 429")
        return 100

    _espejo_falso(monkeypatch, responde)
    destino = descarga._descargar_desde_espejo_hf(tmp_path / "crudo.csv", min_canciones_es=150)
    assert len(pd.read_csv(destino)) >= 150


def test_espejo_limitado_falla_sin_dejar_un_archivo_a_medias(monkeypatch, tmp_path):
    def responde(_):
        raise OSError("HTTP 429")

    _espejo_falso(monkeypatch, responde)
    destino = tmp_path / "crudo.csv"
    with pytest.raises(RuntimeError, match="entregó 0 de 150 canciones"):
        descarga._descargar_desde_espejo_hf(destino, min_canciones_es=150)
    assert not destino.exists()
