"""Stop words: solo muletillas contra la lista de spaCy más muletillas."""

import pytest

from src.nlp.filtrado import lista_stopwords, quitar_stopwords

# Ejemplo de la propuesta: «yo», «aquí» y «para» forman parte de la frase.
FRASE = ["yo", "sigo", "aquí", "para", "verte", "yeah"]


def test_muletillas_conserva_las_palabras_de_la_frase():
    assert quitar_stopwords(FRASE, "muletillas") == ["yo", "sigo", "aquí", "para", "verte"]


def test_spacy_quita_tambien_las_palabras_funcionales():
    assert quitar_stopwords(FRASE, "spacy") == ["sigo", "verte"]


def test_spacy_incluye_las_muletillas():
    assert lista_stopwords("muletillas") <= lista_stopwords("spacy")


def test_spacy_reconoce_palabras_con_tilde():
    # Por eso el filtro va antes de quitar las tildes.
    assert quitar_stopwords(["aquí", "así"], "spacy") == []


@pytest.mark.parametrize("modo", ["muletillas", "spacy"])
def test_usa_las_muletillas_que_recibe(modo):
    assert quitar_stopwords(["amor", "uy"], modo, frozenset({"uy"})) == ["amor"]


def test_modo_desconocido_falla():
    with pytest.raises(ValueError):
        quitar_stopwords(["hola"], "otro")
