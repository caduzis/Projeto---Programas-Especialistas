import json

import pytest

from sistema_especialista.conhecimento import carregar_base
from sistema_especialista.excecoes import ErroBaseConhecimento


def test_base_tem_requisitos_minimos(base):
    assert len(base.regras) >= 20
    assert len(base.causas) >= 20
    assert len({r.id for r in base.regras}) == len(base.regras)


def test_toda_causa_tem_servico_e_produto_no_catalogo(base):
    for c in base.causas:
        assert c.servico in base.servicos
        assert c.produto in base.pecas
        assert c.pontuacao_maxima >= c.limiar


def test_todo_sintoma_pertence_a_alguma_area(base):
    sintomas = {k for k, f in base.fatos.items() if f.categoria == "Entrada (Sintoma)"} - {"pc_liga", "video_aparece"}
    em_areas = {f for a in base.areas.values() for f in a["fatos"]}
    assert sintomas <= em_areas


def test_arquivo_ausente(pasta_base_copia):
    (pasta_base_copia / "regras.json").unlink()
    with pytest.raises(ErroBaseConhecimento, match="não encontrado"):
        carregar_base(pasta_base_copia)


def test_json_invalido(pasta_base_copia):
    (pasta_base_copia / "causas.json").write_text("{ isto nao e json", encoding="utf-8")
    with pytest.raises(ErroBaseConhecimento, match="JSON inválido"):
        carregar_base(pasta_base_copia)


def test_regra_com_fato_inexistente(pasta_base_copia):
    arq = pasta_base_copia / "regras.json"
    dados = json.loads(arq.read_text(encoding="utf-8"))
    dados["regras"][0]["se"][0]["fato"] = "fato_que_nao_existe"
    arq.write_text(json.dumps(dados), encoding="utf-8")
    with pytest.raises(ErroBaseConhecimento, match="fato_que_nao_existe"):
        carregar_base(pasta_base_copia)


def test_estrutura_invalida(pasta_base_copia):
    (pasta_base_copia / "catalogo.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ErroBaseConhecimento, match="estrutura inválida"):
        carregar_base(pasta_base_copia)
