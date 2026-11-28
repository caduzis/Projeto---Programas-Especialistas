from sistema_especialista.aplicacao.entrada_livre import detectar_objetivo, interpretar_texto


def fatos(base, texto):
    return {(d.fato, d.valor) for d in interpretar_texto(texto, base)}


def test_detecta_sintomas(base):
    f = fatos(base, "Meu notebook não liga e sinto cheiro de queimado!")
    assert ("pc_liga", "nao") in f and ("cheiro_queimado", "sim") in f


def test_acentos_e_maiusculas(base):
    assert ("tela_azul", "sim") in fatos(base, "Apareceu TELA AZUL ontem")


def test_negacao_nao_vira_sintoma(base):
    assert ("cheiro_queimado", "sim") not in fatos(base, "não tem cheiro de queimado")
    assert ("cheiro_queimado", "sim") not in fatos(base, "sem cheiro de queimado nenhum")


def test_texto_vazio_ou_sem_palavras(base):
    assert interpretar_texto("", base) == []
    assert interpretar_texto("bom dia, tudo bem?", base) == []
    assert interpretar_texto(None, base) == []


def test_nao_repete_fato(base):
    d = interpretar_texto("bipes bipes bipe bipe", base)
    assert len([x for x in d if x.fato == "bipes_repetidos"]) == 1


def test_objetivo_compra():
    assert detectar_objetivo("quero comprar um notebook para estudar") == "compra"
    assert detectar_objetivo("meu pc não liga") is None
