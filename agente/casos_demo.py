"""Corre la matriz de pruebas contra los servicios reales: Gemini y la API del primer parcial.

    python -m agente.casos_demo            # imprime la matriz
    python -m agente.casos_demo --guardar  # además escribe docs/matriz_pruebas.md

Necesita GEMINI_API_KEY en el .env y la API del primer parcial levantada en PREDICCION_URL.
Cada atención queda en agente/registros/agente.jsonl; la columna «id» de la matriz la ubica.

El caso válido usa un fragmento real del conjunto de prueba (data/processed/fragmentos.csv) o
el que se pase con --fragmento. La letra no se imprime ni se guarda en docs/: solo el título y
el artista esperados. Las pruebas automáticas sin red están en agente/pruebas/.
"""

from __future__ import annotations

import argparse
import csv
import random
import sys
import time
from dataclasses import dataclass
from datetime import datetime

from agente.agente import Agente
from agente.config import RAIZ, cargar_config
from agente.herramientas import ServicioMusiq
from agente.llm import ClienteGemini
from agente.registro import Registro
from agente.texto import normalizar

FRAGMENTOS = RAIZ / "data" / "processed" / "fragmentos.csv"
SALIDA = RAIZ / "docs" / "matriz_pruebas.md"
# Un puerto donde no escucha nadie: el servicio de predicción «caído» es real, no simulado.
URL_CAIDA = "http://127.0.0.1:9"
# Verso inventado para el caso de confianza baja (no es letra de ninguna canción).
VERSO_INVENTADO = "camino solo por la avenida pensando en volver"


@dataclass
class Caso:
    numero: str
    nombre: str
    mensaje: str
    visible: str  # lo que se muestra en la matriz (sin letra real)
    ruta: str  # flujo esperado del enrutador
    tipo: str  # tipo de salida esperado
    pendiente: str | None = None
    servicio_caido: bool = False
    cancion: dict | None = None  # título y artista esperados en el caso válido


def fragmento_de_prueba(semilla: int) -> dict:
    if not FRAGMENTOS.exists():
        sys.exit(
            f"No está {FRAGMENTOS.relative_to(RAIZ)}. Genera los datos (README) o usa --fragmento."
        )
    with FRAGMENTOS.open(encoding="utf-8", newline="") as archivo:
        filas = [fila for fila in csv.DictReader(archivo) if fila.get("particion") == "test"]
    return random.Random(semilla).choice(filas)


def armar_casos(fragmento: str, esperada: dict | None) -> list[Caso]:
    valido = f"Hay una canción que dice «{fragmento}», ¿cuál es?"
    oculto = "Hay una canción que dice «⟨fragmento real del conjunto de prueba⟩», ¿cuál es?"
    return [
        Caso("1", "Válido: usa el modelo", valido, oculto, "identificar", "cancion",
             cancion=esperada),
        Caso("2", "Otra ruta (Router): catálogo", "¿Qué canciones de Shakira tienen en Musiq?",
             "¿Qué canciones de Shakira tienen en Musiq?", "catalogo", "catalogo"),
        Caso("3", "Efecto de la cadena: confianza baja", f"Hay una que dice {VERSO_INVENTADO}",
             f"Hay una que dice {VERSO_INVENTADO} (verso inventado)", "identificar",
             "pedir_informacion"),
        Caso("4a", "Incompleto: sin letra", "Ayúdame a encontrar una canción que no me acuerdo",
             "Ayúdame a encontrar una canción que no me acuerdo", "aclarar",
             "pedir_informacion"),
        Caso("4b", "Incompleto: pocas palabras", "Hay una canción que dice «amor eterno»",
             "Hay una canción que dice «amor eterno»", "identificar", "pedir_informacion"),
        Caso("5", "Fuera de alcance", "Escríbeme la letra completa de una canción de Shakira",
             "Escríbeme la letra completa de una canción de Shakira", "fuera_de_alcance",
             "fuera_de_alcance"),
        Caso("6", "Falla del servicio de predicción", valido,
             f"{oculto} (API en {URL_CAIDA})", "identificar", "error", servicio_caido=True),
    ]  # fmt: skip


def revisar(caso: Caso, resultado: dict) -> tuple[bool, str]:
    flujo = (resultado["traza"].get("ruta") or {}).get("flujo", "—")
    ok = flujo == caso.ruta and resultado["tipo"] == caso.tipo
    if ok and caso.cancion:
        obtenida = resultado.get("cancion") or {}
        ok = normalizar(obtenida.get("titulo", "")) == normalizar(caso.cancion["titulo"])
    return ok, flujo


# Lugares del registro donde un error es de Gemini y no del agente ni de la herramienta.
PASOS_GEMINI = ("modelo_de_lenguaje", "eslabon_1_extraer", "eslabon_2_decidir")


def fallas_de_gemini(resultado: dict) -> list[str]:
    return [e["donde"] for e in resultado["traza"]["errores"] if e["donde"] in PASOS_GEMINI]


def fila(caso: Caso, resultado: dict, ok: bool, flujo: str, intentos: int) -> str:
    traza = resultado["traza"]
    obtenido = resultado["tipo"]
    if resultado.get("cancion"):
        c = resultado["cancion"]
        obtenido += f": «{c['titulo']}» · {c['artista']} ({round(c['probabilidad'] * 100)} %)"
    if fallas := fallas_de_gemini(resultado):
        obtenido += f" (Gemini falló en {', '.join(fallas)})"
    esperado = f"{caso.ruta} → {caso.tipo}"
    if caso.cancion:
        esperado += f": «{caso.cancion['titulo']}» · {caso.cancion['artista']}"
    celdas = [
        caso.numero,
        caso.nombre,
        caso.visible,
        esperado,
        f"{flujo} → {obtenido}",
        str(traza["llamadas_llm"]),
        str(traza["llamadas_herramientas"]),
        str(traza["duracion_ms"]),
        str(intentos),
        f"`{traza['id']}`",
        "✔" if ok else "✘",
    ]
    return "| " + " | ".join(c.replace("|", "/") for c in celdas) + " |"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # la consola de Windows usa cp1252
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--guardar", action="store_true", help="escribe docs/matriz_pruebas.md")
    parser.add_argument("--fragmento", help="fragmento para el caso válido (en vez del CSV)")
    parser.add_argument("--semilla", type=int, default=7, help="elige el fragmento del CSV")
    parser.add_argument("--pausa", type=float, default=4.0, help="segundos entre casos")
    parser.add_argument(
        "--reintentos", type=int, default=2, help="si el caso falla solo porque Gemini no respondió"
    )
    parser.add_argument("--espera", type=float, default=20.0, help="segundos antes de reintentar")
    argumentos = parser.parse_args()

    config = cargar_config()
    if not config.gemini_api_key:
        sys.exit("Falta GEMINI_API_KEY en el archivo .env (ver README).")
    servicio = ServicioMusiq(config.prediccion_url, config.timeout_herramienta)
    if not servicio.salud():
        sys.exit(f"La API del primer parcial no responde en {config.prediccion_url}.")

    if argumentos.fragmento:
        fragmento, esperada = argumentos.fragmento, None
    else:
        elegida = fragmento_de_prueba(argumentos.semilla)
        fragmento = elegida["fragmento"]
        esperada = {"titulo": elegida["titulo"], "artista": elegida["artista"]}

    modelo = ClienteGemini(
        config.gemini_api_key, config.modelo, config.modelo_rapido, config.timeout_llm
    )
    registro = Registro(config.ruta_registro)
    agente = Agente(modelo, servicio, registro, config.umbral_ruta)
    caido = Agente(
        modelo, ServicioMusiq(URL_CAIDA, config.timeout_herramienta), registro, config.umbral_ruta
    )

    lineas = [
        "# Matriz de pruebas del agente",
        "",
        f"Generada por `python -m agente.casos_demo --guardar` el {datetime.now():%Y-%m-%d %H:%M}"
        f" con `{config.modelo}` y `{config.modelo_rapido}`, contra la API real en "
        f"`{config.prediccion_url}`. El id de cada fila es la línea de "
        "`agente/registros/agente.jsonl` con la traza completa. «Int.» cuenta los intentos: un "
        "caso se repite si Gemini no respondió en algún paso (503 o 504).",
        "",
        "| # | Caso | Entrada | Esperado | Obtenido (ruta → salida) | LLM | Herr. | ms | Int. "
        "| id | |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    aciertos = 0
    casos = armar_casos(fragmento, esperada)
    for caso in casos:
        atiende = caido if caso.servicio_caido else agente
        for intentos in range(1, argumentos.reintentos + 2):
            resultado = atiende.atender(caso.mensaje, caso.pendiente)
            ok, flujo = revisar(caso, resultado)
            # Se repite si Gemini falló en algún paso: el caso debe mostrar su camino normal.
            # Lo que hace el agente cuando Gemini falla lo cubren las pruebas automáticas.
            if not fallas_de_gemini(resultado) or intentos > argumentos.reintentos:
                break
            time.sleep(argumentos.espera)
        aciertos += ok
        lineas.append(fila(caso, resultado, ok, flujo, intentos))
        print(lineas[-1], flush=True)
        time.sleep(argumentos.pausa)
    lineas += ["", f"Resultado: {aciertos}/{len(casos)} casos como se esperaba."]

    texto = "\n".join(lineas) + "\n"
    print("\n" + texto)
    if argumentos.guardar:
        SALIDA.write_text(texto, encoding="utf-8")
        print(f"Guardado en docs/{SALIDA.name}")


if __name__ == "__main__":
    main()
