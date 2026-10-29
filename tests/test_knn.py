import pickle

import pytest

from src.models.comparar_knn import evaluar
from src.models.datos_ejemplo import cargar_fragmentos, etiqueta, fragmentar, separar_etiqueta
from src.models.knn import crear_knn, predecir, top_k


@pytest.fixture(scope="module")
def datos():
    return cargar_fragmentos()


@pytest.fixture(scope="module")
def modelo(datos):
    fragmentos, etiquetas, _ = datos
    return crear_knn(k=3).fit(fragmentos, etiquetas)


# --- Datos de ejemplo -------------------------------------------------------

def test_fragmentos_alineados_con_etiquetas(datos):
    fragmentos, etiquetas, artistas = datos
    assert len(fragmentos) == len(etiquetas) == len(artistas)
    assert len(set(etiquetas)) == 10
    assert len(set(fragmentos)) == len(fragmentos)  # sin duplicados de estribillos


def test_fragmentar_con_ventana_deslizante():
    assert fragmentar(["a b c d e f g h"], palabras=4, paso=2) == ["a b c d", "c d e f", "e f g h"]
    assert fragmentar(["verso corto"], palabras=4, paso=2) == ["verso corto"]


def test_etiqueta_ida_y_vuelta():
    assert separar_etiqueta(etiqueta("Caja Azul", "Valeria Sol")) == ("Caja Azul", "Valeria Sol")


# --- KNN --------------------------------------------------------------------

def test_fragmento_del_catalogo_encuentra_su_cancion(modelo, datos):
    fragmentos, _, _ = datos
    resultado = predecir(modelo, fragmentos, "Las luces del puerto me hablan")
    assert (resultado["cancion"], resultado["artista"]) == ("Faro de Papel", "Los Niños del Puerto")
    assert resultado["frase_coincidente"] == "Las luces del puerto me hablan"
    assert resultado["similitud_frase"] == pytest.approx(1.0)


def test_usa_la_misma_normalizacion_que_el_nlp(modelo, datos):
    fragmentos, _, _ = datos
    resultado = predecir(modelo, fragmentos, "¡¡LAS LUCES del puertooo me hablan!!")
    assert resultado["cancion"] == "Faro de Papel"


def test_formato_del_resultado_para_la_api(modelo, datos):
    fragmentos, _, _ = datos
    resultado = predecir(modelo, fragmentos, "guardé tu risa en una caja")
    assert resultado["modelo"] == "knn"
    assert 0 <= resultado["probabilidad"] <= 1
    # 5 candidatas en total: la principal y 4 más, todas canciones distintas.
    assert len(resultado["candidatas"]) == 4
    canciones = {resultado["cancion"]} | {c["cancion"] for c in resultado["candidatas"]}
    assert len(canciones) == 5


def test_top_k_completa_candidatas_aunque_k_vecinos_sea_1(datos):
    fragmentos, etiquetas, _ = datos
    knn1 = crear_knn(k=1).fit(fragmentos, etiquetas)
    candidatas = top_k(knn1, ["bailando contigo toda la noche"], k=5)[0]
    assert len(candidatas) == 5
    assert candidatas[0][1] == 1.0  # con un vecino, la primera se lleva todo el voto
    assert [p for _, p in candidatas[1:]] == [0.0] * 4


def test_modelo_se_puede_serializar(modelo, datos):
    # El entrenamiento lo guarda en disco y la API lo carga: tiene que ser picklable.
    fragmentos, _, _ = datos
    copia = pickle.loads(pickle.dumps(modelo))
    assert predecir(copia, fragmentos, "río abajo va mi barca")["cancion"] == "Río Abajo"


def test_evaluar_en_el_catalogo_completo(modelo, datos):
    fragmentos, etiquetas, _ = datos
    metricas = evaluar(modelo, fragmentos, etiquetas, top_k)
    # Sobre sus propios fragmentos KNN acierta casi siempre (distancia 0).
    assert metricas["top1"] > 95
    assert metricas["top5"] >= metricas["top1"]
