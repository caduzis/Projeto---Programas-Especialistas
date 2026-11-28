"""Testes de fumaça da interface Streamlit (sem abrir navegador)."""
from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

APP = str(Path(__file__).resolve().parent.parent / "app.py")


def novo():
    at = AppTest.from_file(APP, default_timeout=30)
    at.run()
    assert not at.exception
    return at


def clicar(at, rotulo):
    botoes = [b for b in at.button if rotulo in b.label]
    assert botoes, f"botão '{rotulo}' não encontrado: {[b.label for b in at.button]}"
    botoes[0].click().run()
    assert not at.exception, at.exception


def test_tela_inicial():
    at = novo()
    rotulos = [b.label for b in at.button]
    assert any("problema" in r for r in rotulos) and any("comprar" in r for r in rotulos)


def test_fluxo_triagem_ate_diagnostico():
    at = novo()
    clicar(at, "com problema")
    clicar(at, "Não")      # e_notebook
    clicar(at, "Não")      # pc_liga = nao
    # próxima pergunta é de energia; responde sim até concluir
    for _ in range(6):
        sucesso = [s for s in at.success]
        if sucesso:
            break
        clicar(at, "Sim")
    assert at.success, "o diagnóstico deveria aparecer"
    assert "Fonte defeituosa" in at.success[0].value


def test_fluxo_compra():
    at = novo()
    clicar(at, "comprar")
    clicar(at, "Estudo")
    at.text_input[0].set_value("3.500,00")
    at.button[[b.label for b in at.button].index("Continuar")].click().run()
    assert not at.exception
    clicar(at, "Não sei")
    assert at.success and "opção" in at.success[0].value


def test_orcamento_invalido_mostra_erro_amigavel():
    at = novo()
    clicar(at, "comprar")
    clicar(at, "Estudo")
    at.text_input[0].set_value("abc")
    at.button[[b.label for b in at.button].index("Continuar")].click().run()
    assert not at.exception
    assert any("números" in e.value for e in at.error)


def test_novo_atendimento_reinicia():
    at = novo()
    clicar(at, "com problema")
    clicar(at, "Novo atendimento")
    assert any("problema" in b.label for b in at.button)
