import pytest

from sistema_especialista.aplicacao import Atendimento
from sistema_especialista.excecoes import ErroEntradaInvalida

from conftest import conversa


def test_cenarios_de_triagem(base):
    casos = [
        ("causa_fonte", {"pc_liga_nao", "cheiro_queimado", "luz_placa_apagada"}, "nao_sei", "nao"),
        ("causa_ram", {"video_nao", "bipes_repetidos"}, "nao_sei", "nao"),
        ("causa_bateria_notebook", {"bateria_inchada", "bateria_descarrega_rapido"}, "notebook_energia", "sim"),
        ("causa_superaquecimento", {"desliga_sozinho", "ventoinha_barulhenta", "chassi_quente"}, "desempenho", "nao"),
        ("causa_tela_notebook", {"video_nao", "outro_monitor_funciona", "tela_rachada"}, "nao_sei", "sim"),
        ("causa_malware", {"popups_anuncios", "antivirus_desativado", "pc_lento"}, "disco_virus", "nao"),
        ("causa_placa_rede", {"sem_internet", "wifi_nao_lista_redes"}, "rede_som", "nao"),
        ("causa_teclado", {"teclas_nao_respondem", "teclado_externo_funciona", "teclado_liquido"}, "usb_teclado_mouse", "nao"),
        ("causa_disco_ssd", {"barulho_disco", "disco_nao_detectado", "pc_lento"}, "disco_virus", "nao"),
        ("causa_mouse_touchpad", {"cursor_nao_move", "mouse_falha_em_outro_pc"}, "usb_teclado_mouse", "nao"),
        ("causa_bateria_cmos", {"aviso_cmos", "data_hora_resetando"}, "energia", "nao"),
    ]
    for esperada, sim, area, nb in casos:
        a, feitas = conversa(base, sim, area, nb)
        d = a.resultado().decisao
        assert d.tipo == "confirmada" and d.causa_principal == esperada, (esperada, d, feitas)
        assert len(feitas) <= 15


def test_primeiras_perguntas_e_area(base):
    a, feitas = conversa(base, {"bateria_inchada"}, "notebook_energia", "sim")
    assert feitas[:4] == ["e_notebook", "pc_liga", "video_aparece", "area_problema"]


def test_pc_liga_nao_dispensa_pergunta_de_area(base):
    a, feitas = conversa(base, {"pc_liga_nao", "cheiro_queimado"})
    assert "area_problema" not in feitas and "video_aparece" not in feitas


def test_nao_pergunta_bateria_se_nao_e_notebook(base):
    a, feitas = conversa(base, set(), notebook="nao")
    assert not any(f in feitas for f in ("bateria_inchada", "notebook_nao_carrega", "carga_intermitente"))


def test_pergunta_condicionada_so_aparece_apos_a_condicao(base):
    a, feitas = conversa(base, {"usb_nao_reconhece"}, "usb_teclado_mouse")
    if "usb_outra_porta_funciona" in feitas:
        assert feitas.index("usb_nao_reconhece") < feitas.index("usb_outra_porta_funciona")


def test_encerra_cedo_quando_confirmada(base):
    a, feitas = conversa(base, {"pc_liga_nao", "cheiro_queimado"})
    assert len(feitas) <= 4


def test_limite_de_perguntas(base):
    a, feitas = conversa(base, set())
    assert len(feitas) <= 15
    assert a.resultado().decisao.tipo == "inconclusivo"


def test_desfazer(base):
    a = Atendimento(base)
    a.definir_objetivo("problema")
    a.responder("e_notebook", "nao")
    a.responder("pc_liga", "nao")
    assert a.desfazer() == "pc_liga"
    assert a.proxima_pergunta().fato == "pc_liga"
    assert a.objetivo == "problema"


def test_erros_de_entrada(base):
    a = Atendimento(base)
    with pytest.raises(ErroEntradaInvalida):
        a.responder("pc_liga", "sim")  # objetivo ainda não escolhido
    a.definir_objetivo("problema")
    with pytest.raises(ErroEntradaInvalida, match="não é permitido"):
        a.responder("pc_liga", "talvez")
    with pytest.raises(ErroEntradaInvalida, match="desconhecido"):
        a.responder("fato_inventado", "sim")
    with pytest.raises(ErroEntradaInvalida):
        a.definir_objetivo("passear")


def test_por_que_explica_pergunta(base):
    a = Atendimento(base)
    a.definir_objetivo("problema")
    a.responder("e_notebook", "nao")
    a.responder("pc_liga", "nao")
    txt = a.por_que("cheiro_queimado")
    assert "Fonte defeituosa" in txt and "+10" in txt
    a.responder("cheiro_queimado", "nao")
    assert "Só pergunto isto porque você respondeu que **PC não liga**" in a.por_que("luz_placa_apagada")
