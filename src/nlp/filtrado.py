"""Stop words y reducción a raíces (stemming o lematización).

Stop words: se comparan dos opciones, porque en letras de canciones no es obvio
quitarlas. Palabras como «yo», «sin» o «para» forman frases que identifican una
canción («sin ti», «otra vez»):
- "muletillas": quita solo el relleno del dominio (yeah, oh, eh...) de params.yaml.
- "spacy": la lista de stop words del español de spaCy más las muletillas.

La lista de spaCy trae palabras con tilde («aquí», «así»), por eso este paso va
antes de quitar las tildes.

Por ahora reducir devuelve los tokens sin cambios; Snowball y spaCy llegan en el
commit de stemming y lematización.
"""

from spacy.lang.es.stop_words import STOP_WORDS as STOPWORDS_SPACY

from src.config import cargar_params

MODOS_STOPWORDS = ("muletillas", "spacy")
MODOS_REDUCCION = ("lema", "stem")


def cargar_muletillas() -> frozenset[str]:
    """Muletillas de params.yaml. Se leen cada vez para ver los cambios al reentrenar."""
    return frozenset(cargar_params()["nlp"]["muletillas"])


def lista_stopwords(modo: str, muletillas: frozenset[str] | None = None) -> frozenset[str]:
    """Palabras que se quitan con `modo`. Sin `muletillas`, las lee de params.yaml."""
    if modo not in MODOS_STOPWORDS:
        raise ValueError(f"modo de stop words desconocido: {modo!r}; use {MODOS_STOPWORDS}")
    if muletillas is None:
        muletillas = cargar_muletillas()
    if modo == "spacy":
        return frozenset(STOPWORDS_SPACY) | muletillas
    return frozenset(muletillas)


def quitar_stopwords(
    tokens: list[str], modo: str = "muletillas", muletillas: frozenset[str] | None = None
) -> list[str]:
    """Quita las stop words según `modo`: "muletillas" o "spacy" (spaCy + muletillas)."""
    stopwords = lista_stopwords(modo, muletillas)
    return [t for t in tokens if t not in stopwords]


def reducir(tokens: list[str], modo: str = "lema") -> list[str]:
    """Reduce cada token a su raíz según `modo`: "lema" (spaCy) o "stem" (Snowball)."""
    if modo not in MODOS_REDUCCION:
        raise ValueError(f"modo de reducción desconocido: {modo!r}; use {MODOS_REDUCCION}")
    return list(tokens)
