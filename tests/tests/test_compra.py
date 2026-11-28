import pytest

from sistema_especialista.aplicacao import Atendimento
from sistema_especialista.conhecimento.carregador import interpretar_orcamento
from sistema_especialista.excecoes import ErroEntradaInvalida, ErroOrcamentoInvalido


def compra(base, uso, orc, pref="nao_sei"):
    a = Atendimento(base)
    a.definir_objetivo("compra")
    a.responder("uso_pretendido", uso)
    a.responder("orcamento_maximo", orc)
    a.responder("prefere_notebook", pref)
    assert a.proxima_pergunta() is None
    return a.resultado()


@pytest.mark.parametrize("texto,esperado", [("3500", 3500), ("R$ 3.500,00", 3500), ("3.500", 3500), ("3500,50", 3500.5),
                                            ("3500.50", 3500.5), (4200, 4200), (" r$ 2000 ", 2000)])
def test_interpretar_orcamento_valido(texto, esperado):
    assert interpretar_orcamento(texto) == esperado


@pytest.mark.parametrize("texto", ["", "   ", "abc", "-100", "0", "R$ 0,00", "12abc", "nan", "inf", "9999999999", None, True])
def test_interpretar_orcamento_invalido(texto):
    with pytest.raises(ErroOrcamentoInvalido):
        interpretar_orcamento(texto)


def test_orcamento_invalido_no_atendimento(base):
    a = Atendimento(base)
    a.definir_objetivo("compra")
    with pytest.raises(ErroEntradaInvalida):
        a.responder("orcamento_maximo", "muito dinheiro")
    assert "orcamento_maximo" not in a.respostas


def test_ordem_das_perguntas_de_compra(base):
    a = Atendimento(base)
    a.definir_objetivo("compra")
    assert a.proxima_pergunta().fato == "uso_pretendido"
    a.responder("uso_pretendido", "estudo")
    assert a.proxima_pergunta().fato == "orcamento_maximo"
    a.responder("orcamento_maximo", "3000")
    assert a.proxima_pergunta().fato == "prefere_notebook"


def test_jogos_com_orcamento_medio(base):
    r = compra(base, "jogos", "5000", "nao")
    assert r.recomendacao["perfil"] == "jogos_entrada"
    assert [m["id"] for m in r.recomendacao["maquinas"]] == ["DT04"]


def test_preferencia_notebook_e_filtrada(base):
    r = compra(base, "trabalho", "4000", "sim")
    assert all(m["tipo"] == "notebook" for m in r.recomendacao["maquinas"])
    assert r.recomendacao["maquinas"][0]["id"] == "NB03"


def test_alternativa_quando_tipo_preferido_nao_cabe(base):
    r = compra(base, "jogos", "4300", "sim")  # só o desktop gamer cabe
    assert r.recomendacao["alternativa_tipo"] is True
    assert r.recomendacao["maquinas"][0]["tipo"] == "desktop"


def test_orcamento_insuficiente(base):
    r = compra(base, "jogos", "1500")
    assert r.recomendacao["perfil"] == "orcamento_insuficiente"
    assert r.recomendacao["maquinas"] == [] and r.recomendacao["mais_barata"] is not None


def test_perfil_cabe_mas_nenhuma_maquina_do_perfil_no_orcamento(base):
    r = compra(base, "jogos", "4210")  # perfil jogos_entrada, mas as máquinas começam em 4.299
    assert r.recomendacao["maquinas"] == []
    assert "mais barata" in r.recomendacao["observacao"]


def test_nenhuma_regra_de_problema_dispara_na_compra(base):
    r = compra(base, "estudo", "3000")
    assert all(d.tipo in ("perfil", "recomendacao") for d in r.disparos)
