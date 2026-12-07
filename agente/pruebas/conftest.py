import pytest

from agente.registro import Registro


@pytest.fixture
def registro(tmp_path) -> Registro:
    return Registro(tmp_path / "agente.jsonl")
