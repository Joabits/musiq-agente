"""Compara KNN contra las líneas base.

Uso (desde la raíz del proyecto):
    python -m src.models.comparar_knn

1. División entrenamiento / prueba estratificada con la semilla y el tamaño de
   params.yaml.
2. Ajuste de k, pesos y n-gramas de KNN con validación cruzada SOLO sobre
   entrenamiento.
3. Evaluación de los tres modelos sobre prueba: acierto top-1, top-5 y de
   artista. Guarda los resultados en resultados/knn_vs_lineas_base.json.
"""

import json
from pathlib import Path

from sklearn.model_selection import train_test_split

from src.config import cargar_params
from src.models import knn as modelo_knn
from src.models import lineas_base
from src.models.datos_ejemplo import cargar_fragmentos, separar_etiqueta
from src.models.knn import buscar_hiperparametros
from src.models.lineas_base import BusquedaLiteral, siempre_la_misma_cancion

RUTA_RESULTADOS = Path(__file__).resolve().parents[2] / "resultados" / "knn_vs_lineas_base.json"


def evaluar(modelo, textos, etiquetas, top_k=lineas_base.top_k) -> dict:
    """Acierto top-1, top-5 y de artista, en porcentaje.

    `top_k` es la función que arma las 5 candidatas de ese modelo.
    """
    candidatas = top_k(modelo, textos, k=5)
    n = len(etiquetas)
    pares = list(zip(candidatas, etiquetas, strict=True))
    top1 = sum(c[0][0] == e for c, e in pares)
    top5 = sum(e in [cl for cl, _ in c] for c, e in pares)
    artista = sum(separar_etiqueta(c[0][0])[1] == separar_etiqueta(e)[1] for c, e in pares)
    return {
        "top1": round(100 * top1 / n, 1),
        "top5": round(100 * top5 / n, 1),
        "artista": round(100 * artista / n, 1),
    }


def errores(modelo, textos, etiquetas) -> list[dict]:
    """Todos los fragmentos donde el modelo falla, para el análisis de errores."""
    predichas = modelo.predict(textos)
    return [
        {"fragmento": t, "real": e, "predicha": p}
        for t, e, p in zip(textos, etiquetas, predichas, strict=True) if p != e
    ]


def main() -> dict:
    datos = cargar_params()["datos"]
    fragmentos, etiquetas, _ = cargar_fragmentos()
    x_ent, x_pru, y_ent, y_pru = train_test_split(
        fragmentos,
        etiquetas,
        test_size=datos["test_size"],
        stratify=etiquetas,
        random_state=datos["semilla"],
    )

    busqueda = buscar_hiperparametros(x_ent, y_ent)
    knn = busqueda["pipeline"]
    modelos = {
        "Siempre la misma canción": (
            siempre_la_misma_cancion().fit(x_ent, y_ent), lineas_base.top_k
        ),
        "Búsqueda literal": (BusquedaLiteral().fit(x_ent, y_ent), lineas_base.top_k),
        "KNN": (knn, modelo_knn.top_k),
    }
    resultados = {
        "datos": {
            "canciones": len(set(etiquetas)),
            "entrenamiento": len(x_ent),
            "prueba": len(x_pru),
        },
        "knn_mejores_parametros": {k: str(v) for k, v in busqueda["parametros"].items()},
        "knn_acierto_validacion_cruzada": round(100 * busqueda["top1_cv"], 1),
        "prueba": {nombre: evaluar(m, x_pru, y_pru, f) for nombre, (m, f) in modelos.items()},
        "errores_knn": errores(knn, x_pru, y_pru),
    }

    RUTA_RESULTADOS.parent.mkdir(exist_ok=True)
    texto = json.dumps(resultados, ensure_ascii=False, indent=2)
    RUTA_RESULTADOS.write_text(texto, encoding="utf-8")

    print(f"Mejores parámetros de KNN: {resultados['knn_mejores_parametros']}")
    print(f"Acierto en validación cruzada: {resultados['knn_acierto_validacion_cruzada']} %\n")
    print(f"{'Modelo':<26}{'Top-1':>8}{'Top-5':>8}{'Artista':>9}")
    for nombre, m in resultados["prueba"].items():
        print(f"{nombre:<26}{m['top1']:>7}%{m['top5']:>7}%{m['artista']:>8}%")
    errores_knn = len(resultados["errores_knn"])
    print(f"\nErrores de KNN en prueba: {errores_knn} (ver {RUTA_RESULTADOS.name})")
    return resultados


if __name__ == "__main__":
    main()
