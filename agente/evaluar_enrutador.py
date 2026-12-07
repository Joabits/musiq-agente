"""Mide el enrutador como un clasificador, con Gemini de verdad.

    python -m agente.evaluar_enrutador            # imprime la tabla
    python -m agente.evaluar_enrutador --guardar  # además escribe docs/evaluacion_enrutador.md

Cada caso de agente/datos/casos_enrutador.json gasta una llamada al modelo rápido. Un caso
cuenta como acierto si la intención es la esperada y la confianza llega al umbral; con menos
confianza el agente no adivina y pide una aclaración (eso no es un acierto, pero tampoco un
error grave). Se reporta con dos umbrales, como en la evaluación del ingeniero.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

from agente.config import RAIZ, cargar_config
from agente.enrutador import Enrutador
from agente.llm import ClienteGemini, ErrorModelo

CASOS = RAIZ / "agente" / "datos" / "casos_enrutador.json"
SALIDA = RAIZ / "docs" / "evaluacion_enrutador.md"
UMBRALES = (0.6, 0.9)
INTENCIONES = ("identificar", "catalogo", "aclarar", "fuera_de_alcance")


def evaluar(enrutador: Enrutador, casos: list[dict], pausa: float = 0.0) -> list[dict]:
    filas = []
    for caso in casos:
        try:
            ruta, uso = enrutador.clasificar(caso["mensaje"])
            filas.append(
                {
                    **caso,
                    "obtenida": ruta.intencion,
                    "confianza": round(ruta.confianza, 2),
                    "motivo": ruta.motivo,
                    "ms": uso.ms,
                }
            )
        except ErrorModelo as error:
            filas.append({**caso, "obtenida": "error", "confianza": 0.0, "motivo": str(error)})
        time.sleep(pausa)
    return filas


def resumen(filas: list[dict]) -> dict:
    total = len(filas)
    por_umbral = {}
    for umbral in UMBRALES:
        aciertos = sum(f["obtenida"] == f["intencion"] and f["confianza"] >= umbral for f in filas)
        aclaraciones = sum(f["obtenida"] != "error" and f["confianza"] < umbral for f in filas)
        por_umbral[umbral] = {"aciertos": aciertos, "pide_aclarar": aclaraciones}
    confusion = Counter((f["intencion"], f["obtenida"]) for f in filas)
    return {"total": total, "por_umbral": por_umbral, "confusion": confusion}


def markdown(filas: list[dict], datos: dict, modelo: str) -> str:
    total = datos["total"]
    lineas = [
        "# Evaluación del enrutador",
        "",
        f"Generado por `python -m agente.evaluar_enrutador --guardar` el "
        f"{datetime.now():%Y-%m-%d %H:%M}, con `{modelo}`. Los versos de los casos son inventados.",
        "",
        "| Umbral | Aciertos | Pide aclarar |",
        "|---|---|---|",
    ]
    for umbral, valores in datos["por_umbral"].items():
        lineas.append(f"| {umbral} | {valores['aciertos']}/{total} | {valores['pide_aclarar']} |")
    lineas += ["", "Matriz de confusión (filas: esperada, columnas: obtenida):", ""]
    columnas = [*INTENCIONES, "error"]
    lineas.append("| esperada | " + " | ".join(columnas) + " |")
    lineas.append("|---" * (len(columnas) + 1) + "|")
    for esperada in INTENCIONES:
        celdas = [str(datos["confusion"].get((esperada, c), 0)) for c in columnas]
        lineas.append(f"| {esperada} | " + " | ".join(celdas) + " |")
    lineas += [
        "",
        "| # | Mensaje | Esperada | Obtenida | Confianza | Motivo |",
        "|---|---|---|---|---|---|",
    ]
    for i, f in enumerate(filas, 1):
        marca = "" if f["obtenida"] == f["intencion"] else " ✗"
        mensaje = f["mensaje"].replace("|", "/")
        motivo = f["motivo"].replace("|", "/")
        lineas.append(
            f"| {i} | {mensaje} | {f['intencion']} | {f['obtenida']}{marca} | "
            f"{f['confianza']} | {motivo} |"
        )
    return "\n".join(lineas) + "\n"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # la consola de Windows usa cp1252
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--guardar", action="store_true", help="escribe docs/evaluacion_enrutador.md"
    )
    parser.add_argument("--pausa", type=float, default=0.5, help="segundos entre llamadas")
    argumentos = parser.parse_args()

    config = cargar_config()
    if not config.gemini_api_key:
        sys.exit("Falta GEMINI_API_KEY en el archivo .env (ver README).")
    modelo = ClienteGemini(
        config.gemini_api_key, config.modelo, config.modelo_rapido, config.timeout_llm
    )
    casos = json.loads(Path(CASOS).read_text(encoding="utf-8"))["casos"]
    filas = evaluar(Enrutador(modelo, config.umbral_ruta), casos, argumentos.pausa)
    datos = resumen(filas)
    texto = markdown(filas, datos, config.modelo_rapido)
    print(texto)
    if argumentos.guardar:
        SALIDA.write_text(texto, encoding="utf-8")
        print(f"Guardado en docs/{SALIDA.name}")


if __name__ == "__main__":
    main()
