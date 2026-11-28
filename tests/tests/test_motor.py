from sistema_especialista.nucleo import explicacao


def inferir(motor, **fatos):
    fatos.setdefault("objetivo_atendimento", "problema")
    return motor.inferir(fatos)


def test_fonte_confirmada_por_evidencia_forte(motor):
    r = inferir(motor, cheiro_queimado="sim", pc_liga="nao")
    assert r.pontuacoes["causa_fonte"] == 16
    assert r.estados["causa_fonte"] == "confirmada"
    assert r.decisao.tipo == "confirmada" and r.decisao.causa_principal == "causa_fonte"
    assert (r.decisao.servico, r.decisao.produto, r.decisao.urgencia) == ("troca_peca", "fonte", "alta")


def test_estados_confirmada_suspeita_fraca(motor):
    r = inferir(motor, desliga_sozinho="sim")  # superaquecimento 8: suspeita (5 <= 8 < 10)
    assert r.estados["causa_superaquecimento"] == "suspeita"
    assert r.estados["causa_fonte"] == "fraca"
    assert r.decisao.tipo == "suspeita" and r.decisao.causa_principal is None


def test_nada_confirmado_nem_suspeito_e_inconclusivo(motor):
    r = inferir(motor, funciona_normal="sim")
    assert r.decisao.tipo == "inconclusivo"


def test_peso_negativo_descarta(motor):
    r = inferir(motor, pc_liga="nao", barulho_disco="sim")  # disco 10 - 8
    assert r.pontuacoes["causa_disco_ssd"] == 2
    assert r.estados["causa_disco_ssd"] == "fraca"


def test_nao_sei_vale_zero(motor):
    r = inferir(motor, cheiro_queimado="nao_sei", bipes_repetidos="nao")
    assert all(v == 0 for v in r.pontuacoes.values())


def test_desempate_por_urgencia(motor):
    # Fonte (alta) e RAM (média) confirmadas ao mesmo tempo: a fonte vem primeiro
    r = inferir(motor, cheiro_queimado="sim", bipes_repetidos="sim", pc_liga="sim", video_aparece="nao")
    assert r.estados["causa_fonte"] == "confirmada"
    assert r.estados["causa_ram"] == "confirmada"
    assert r.decisao.causa_principal == "causa_fonte"
    assert "causa_ram" in r.decisao.causas_secundarias


def test_cada_regra_dispara_no_maximo_uma_vez(motor):
    r = inferir(motor, cheiro_queimado="sim", pc_liga="nao", bipes_repetidos="sim")
    ids = [d.regra_id for d in r.disparos]
    assert len(ids) == len(set(ids))


def test_fases_disparam_em_ordem(motor):
    r = inferir(motor, cheiro_queimado="sim", pc_liga="nao")
    fases = [d.fase for d in r.disparos]
    assert fases == sorted(fases)
    assert {1, 2, 3, 4} <= set(fases)


def test_encadeamento_regra_so_dispara_depois_do_que_ela_depende(motor):
    r = inferir(motor, cheiro_queimado="sim", pc_liga="nao")
    pos = {d.regra_id: i for i, d in enumerate(r.disparos)}
    evid = next(d for d in r.disparos if d.tipo == "evidencia")
    classif = next(d for d in r.disparos if d.tipo == "classificacao" and "confirmada" in d.acoes[0])
    assert pos[evid.regra_id] < pos[classif.regra_id]


def test_explicacao_como_lista_evidencias(base, motor):
    r = inferir(motor, cheiro_queimado="sim", pc_liga="nao")
    texto = "\n".join(explicacao.como(base, r))
    assert "Fonte defeituosa" in texto and "cheiro de queimado" in texto and "+10" in texto


def test_sem_objetivo_assume_problema(motor):
    r = motor.inferir({"cheiro_queimado": "sim"})
    assert r.ramo == "problema"


def test_rastro_tem_uma_linha_por_disparo(motor):
    r = inferir(motor, cheiro_queimado="sim")
    assert len(explicacao.tabela_rastro(r)) == len(r.disparos)
