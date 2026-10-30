"""POST /api/predict y /api/health con el modelo provisional."""

import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from src.modelo_provisional import entrenar_provisional
from src.pipeline import guardar


@pytest.fixture(scope="module")
def ruta_modelo(tmp_path_factory):
    return guardar(entrenar_provisional(), tmp_path_factory.mktemp("modelo") / "model.joblib")


@pytest.fixture
def cliente(monkeypatch, ruta_modelo):
    monkeypatch.setenv("MODELO_PATH", str(ruta_modelo))
    with TestClient(app) as c:  # el with ejecuta el lifespan, que carga el modelo
        yield c


def test_predice_la_cancion_del_fragmento(cliente):
    respuesta = cliente.post("/api/predict", json={"texto": "guardé tu risa en una caja azul"})
    assert respuesta.status_code == 200
    datos = respuesta.json()
    assert (datos["titulo"], datos["artista"]) == ("Ventana Azul", "Mara Sol")
    assert datos["frase"].startswith("guardé tu risa en una caja azul")
    assert datos["busqueda_id"] is None


def test_devuelve_cinco_candidatas_ordenadas(cliente):
    datos = cliente.post("/api/predict", json={"texto": "el tren no se detiene"}).json()
    probabilidades = [c["probabilidad"] for c in datos["candidatas"]]
    assert len(probabilidades) == 5
    assert probabilidades == sorted(probabilidades, reverse=True)
    assert datos["candidatas"][0]["titulo"] == datos["titulo"]


def test_devuelve_los_pasos_del_preprocesamiento(cliente):
    respuesta = cliente.post("/api/predict", json={"texto": "[Coro] Sigo bailando yeah"})
    pasos = respuesta.json()["pasos"]
    assert pasos["tokens"] == ["sigo", "bailando", "yeah"]
    assert pasos["final"] == "seguir bailar"


def test_sin_palabras_conocidas_no_hay_frase_y_la_confianza_es_baja(cliente):
    datos = cliente.post("/api/predict", json={"texto": "xyz qwerty asdf"}).json()
    assert datos["frase"] is None
    assert datos["confianza_baja"] is True


def test_origen_invalido_es_422(cliente):
    respuesta = cliente.post("/api/predict", json={"texto": "hola", "origen": "fax"})
    assert respuesta.status_code == 422


def test_health_muestra_el_modelo_cargado(cliente):
    datos = cliente.get("/api/health").json()
    assert (datos["modelo"], datos["canciones"]) == ("provisional", 6)


def test_sin_modelo_predict_responde_503(monkeypatch, tmp_path):
    monkeypatch.setenv("MODELO_PATH", str(tmp_path / "no-existe.joblib"))
    with TestClient(app) as c:
        assert c.post("/api/predict", json={"texto": "una frase cualquiera"}).status_code == 503
        assert c.get("/api/health").json()["modelo"] is None
