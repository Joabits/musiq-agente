"""Stop words y reducción a raíces (stemming o lematización).

Por ahora es una versión provisional para que el pipeline corra de punta a punta:
- quitar_stopwords quita solo las muletillas de params.yaml en los dos modos;
  la lista de spaCy llega en el commit de stop words.
- reducir devuelve los tokens sin cambios; Snowball y spaCy llegan en el commit
  de stemming y lematización.
"""

from functools import cache

from src.config import cargar_params

MODOS_STOPWORDS = ("muletillas", "spacy")
MODOS_REDUCCION = ("lema", "stem")


@cache
def _muletillas() -> frozenset[str]:
    return frozenset(cargar_params()["nlp"]["muletillas"])


def quitar_stopwords(tokens: list[str], modo: str = "muletillas") -> list[str]:
    """Quita las stop words según `modo`: "muletillas" o "spacy" (spaCy + muletillas)."""
    if modo not in MODOS_STOPWORDS:
        raise ValueError(f"modo de stop words desconocido: {modo!r}; use {MODOS_STOPWORDS}")
    muletillas = _muletillas()
    return [t for t in tokens if t not in muletillas]


def reducir(tokens: list[str], modo: str = "lema") -> list[str]:
    """Reduce cada token a su raíz según `modo`: "lema" (spaCy) o "stem" (Snowball)."""
    if modo not in MODOS_REDUCCION:
        raise ValueError(f"modo de reducción desconocido: {modo!r}; use {MODOS_REDUCCION}")
    return list(tokens)
