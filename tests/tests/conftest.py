import shutil
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

from sistema_especialista.conhecimento import carregar_base  # noqa: E402
from sistema_especialista.aplicacao import Atendimento  # noqa: E402
from sistema_especialista.nucleo import MotorInferencia  # noqa: E402


@pytest.fixture(scope="session")
def base():
    return carregar_base()


@pytest.fixture()
def motor(base):
    return MotorInferencia(base)


@pytest.fixture()
def pasta_base_copia(tmp_path):
    destino = tmp_path / "conhecimento"
    shutil.copytree(RAIZ / "conhecimento", destino)
    return destino


def conversa(base, sim=(), area="nao_sei", notebook="nao", objetivo="problema"):
    """Simula um cliente: responde 'sim' aos fatos em `sim` e 'nao' ao resto. Retorna (atendimento, perguntas feitas)."""
    a = Atendimento(base)
    a.definir_objetivo(objetivo)
    feitas = []
    while True:
        p = a.proxima_pergunta()
        if p is None:
            break
        if p.fato == "area_problema":
            v = area
        elif p.fato == "e_notebook":
            v = notebook
        elif p.fato == "pc_liga":
            v = "nao" if "pc_liga_nao" in sim else "sim"
        elif p.fato == "video_aparece":
            v = "nao" if "video_nao" in sim else "sim"
        else:
            v = "sim" if p.fato in sim else "nao"
        a.responder(p.fato, v)
        feitas.append(p.fato)
    return a, feitas
