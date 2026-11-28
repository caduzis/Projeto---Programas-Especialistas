"""Interface Streamlit. Só apresentação: toda decisão vem do Atendimento/motor."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from ..aplicacao import Atendimento
from ..aplicacao.entrada_livre import detectar_objetivo, interpretar_texto
from ..conhecimento import BaseConhecimento, carregar_base
from ..excecoes import ErroBaseConhecimento, ErroEntradaInvalida, ErroSistema
from ..nucleo import explicacao

USOS = {"jogos": "Jogos", "trabalho": "Trabalho (office, videoconferência)", "estudo": "Estudo",
        "uso_basico": "Uso básico (navegar, vídeos, e-mail)"}
URGENCIA = {"alta": ("🔴", "Urgência alta"), "media": ("🟠", "Urgência média"), "baixa": ("🟢", "Urgência baixa")}
ROTULO_SIM_NAO = {"sim": "Sim", "nao": "Não", "nao_sei": "Não sei"}


def brl(v: float) -> str:
    return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


@st.cache_resource(show_spinner=False)
def _base() -> BaseConhecimento:
    return carregar_base()


def _novo_atendimento() -> None:
    st.session_state.atendimento = Atendimento(_base())
    st.session_state.deteccoes = []
    st.session_state.texto_livre = ""
    st.session_state.mostrar_resultado = False


def _atendimento() -> Atendimento:
    if "atendimento" not in st.session_state:
        _novo_atendimento()
    return st.session_state.atendimento


# ---------------------------------------------------------------- callbacks
def _escolher_objetivo(objetivo: str) -> None:
    a = _atendimento()
    a.definir_objetivo(objetivo)
    if objetivo == "problema":
        confirmados = {d.fato: d.valor for d in st.session_state.deteccoes if st.session_state.get(f"det_{d.fato}", True)}
        if confirmados:
            a.responder_varios(confirmados)
    st.session_state.deteccoes = []


def _responder(fato: str, valor: str) -> None:
    try:
        _atendimento().responder(fato, valor)
    except ErroSistema as e:
        st.session_state.erro = str(e)


def _desfazer() -> None:
    _atendimento().desfazer()
    st.session_state.mostrar_resultado = False


def _ver_agora() -> None:
    st.session_state.mostrar_resultado = True


# ---------------------------------------------------------------- telas
def tela_inicio(base: BaseConhecimento) -> None:
    st.subheader("Como posso ajudar?")
    c1, c2 = st.columns(2)
    c1.button("🛠️ Meu equipamento está com problema", use_container_width=True, type="primary",
              on_click=_escolher_objetivo, args=("problema",))
    c2.button("🛒 Quero comprar um equipamento", use_container_width=True, on_click=_escolher_objetivo, args=("compra",))
    with st.expander("Prefere descrever com suas palavras? (opcional)"):
        texto = st.text_area("Conte o que está acontecendo", key="texto_livre", placeholder="Ex.: meu notebook não liga e sinto cheiro de queimado")
        if st.button("Analisar texto"):
            st.session_state.deteccoes = interpretar_texto(texto, base)
            if detectar_objetivo(texto) == "compra":
                st.info("Parece que você quer comprar um equipamento. Use o botão 'Quero comprar' acima.")
            elif not st.session_state.deteccoes:
                st.warning("Não reconheci nenhum sintoma no texto. Use os botões acima: eu faço as perguntas.")
        if st.session_state.deteccoes:
            st.write("Entendi isto. Marque o que está correto e depois clique em **Meu equipamento está com problema**:")
            for d in st.session_state.deteccoes:
                st.checkbox(f"{d.rotulo}  _(palavra: “{d.trecho}”)_", value=True, key=f"det_{d.fato}")


def _painel_hipoteses(a: Atendimento) -> None:
    itens = a.hipoteses()[:4]
    if not itens:
        return
    st.caption("Hipóteses até agora")
    for i in itens:
        c = i["causa"]
        st.progress(min(1.0, i["pontos"] / c.limiar), text=f"{c.nome}: {i['pontos']:g} de {c.limiar:g} pontos ({i['estado']})")


def _historico(a: Atendimento, base: BaseConhecimento) -> None:
    respondidas = [(k, v) for k, v in a.respostas.items() if k != "objetivo_atendimento"]
    if not respondidas:
        return
    with st.expander(f"Respostas até agora ({len(respondidas)})"):
        for k, v in respondidas:
            pergunta = base.fatos[k].pergunta
            texto = a.rotulo_area(v) if k == "area_problema" else (ROTULO_SIM_NAO.get(v) or USOS.get(v) or (brl(v) if k == "orcamento_maximo" else v))
            st.write(f"- {pergunta} **{texto}**")
        st.button("↩️ Desfazer a última resposta", on_click=_desfazer)


def tela_pergunta(a: Atendimento, base: BaseConhecimento) -> None:
    p = a.proxima_pergunta()
    if a.objetivo == "problema":
        st.progress(min(1.0, a.total_respondidas / 15), text=f"Pergunta {a.total_respondidas + 1} (no máximo 15)")
    st.subheader(p.texto)
    if p.fato == "area_problema":
        for op in p.opcoes:
            st.button(a.rotulo_area(op), key=f"op_{op}", use_container_width=True, on_click=_responder, args=(p.fato, op))
    elif p.fato == "uso_pretendido":
        for op in p.opcoes:
            st.button(USOS.get(op, op), key=f"op_{op}", use_container_width=True, on_click=_responder, args=(p.fato, op))
    elif p.fato == "orcamento_maximo":
        with st.form("form_orcamento"):
            valor = st.text_input("Orçamento máximo (R$)", placeholder="Ex.: 3500 ou 3.500,00")
            if st.form_submit_button("Continuar", type="primary"):
                _responder(p.fato, valor)
                st.rerun()
    else:
        cols = st.columns(3)
        for col, op in zip(cols, p.opcoes):
            col.button(ROTULO_SIM_NAO.get(op, op), key=f"op_{op}", use_container_width=True, on_click=_responder, args=(p.fato, op))
    if a.objetivo == "problema":
        with st.expander("🤔 Por que estou perguntando isso?"):
            st.write(a.por_que(p.fato))
        _painel_hipoteses(a)
        if a.total_respondidas >= 3:
            st.button("Ver diagnóstico agora", on_click=_ver_agora)
    _historico(a, base)


def _cartao_peca(base: BaseConhecimento, causa_chave: str) -> None:
    e = base.estimativa(causa_chave)
    c1, c2, c3 = st.columns(3)
    c1.markdown(f"**Serviço**  \n{e['servico']}  \n{brl(e['mao_de_obra'])} de mão de obra")
    c2.markdown(f"**Produto sugerido**  \n{e['peca']}  \n" + (brl(e["preco_peca"]) if e["tem_peca"] else "sem peça"))
    c3.metric("Estimativa total", brl(e["total"]), help="Mão de obra + peça. Valores de exemplo; o técnico confirma o orçamento.")
    st.caption(f"Prazo estimado: {e['prazo']}. A estimativa só vale depois da avaliação do técnico.")


def tela_resultado_problema(a: Atendimento, base: BaseConhecimento) -> None:
    r = a.resultado()
    d = r.decisao
    if d.tipo == "confirmada":
        c = base.causa_por_chave[d.causa_principal]
        icone, rotulo = URGENCIA[d.urgencia]
        st.success(f"Diagnóstico provável: **{c.nome}**")
        st.write(f"{icone} **{rotulo}**")
        _cartao_peca(base, c.chave)
        for chave in d.causas_secundarias:
            s = base.causa_por_chave[chave]
            st.info(f"Também confirmada: **{s.nome}** ({URGENCIA[s.urgencia][1].lower()}). Será tratada depois da principal.")
    elif d.tipo == "suspeita":
        st.warning("Não consegui confirmar uma causa, mas há suspeitas que precisam de teste em bancada.")
        for chave in d.suspeitas:
            c = base.causa_por_chave[chave]
            st.write(f"- **{c.nome}**: {r.pontuacoes[chave]:g} de {c.limiar:g} pontos — {base.servicos[c.servico]['nome']}")
    else:
        st.error("Com as respostas dadas não consegui indicar a causa. Traga o equipamento para avaliação de um técnico.")
    if d.tipo == "confirmada" and d.suspeitas:
        outras = [base.nome_causa(k) for k in d.suspeitas if k != d.causa_principal]
        if outras:
            st.caption("Outras suspeitas menos fortes: " + ", ".join(outras))
    with st.expander("🔍 Como cheguei a essa conclusão?", expanded=True):
        for linha in explicacao.como(base, r):
            st.markdown(linha)
    with st.expander("Pontuação de todas as causas"):
        df = pd.DataFrame({"Causa": [base.nome_causa(k) for k in r.pontuacoes], "Pontos": list(r.pontuacoes.values())}).set_index("Causa")
        st.bar_chart(df)
    with st.expander("Rastro completo das regras disparadas"):
        st.dataframe(pd.DataFrame(explicacao.tabela_rastro(r)), use_container_width=True, hide_index=True)
    _historico(a, base)


def tela_resultado_compra(a: Atendimento, base: BaseConhecimento) -> None:
    r = a.resultado()
    rec = r.recomendacao
    orc = a.respostas["orcamento_maximo"]
    if rec["maquinas"]:
        st.success(f"Encontrei {len(rec['maquinas'])} opção(ões) para o perfil **{rec['perfil'].replace('_', ' ')}** dentro de {brl(orc)}.")
        if rec["observacao"]:
            st.info(rec["observacao"])
        for m in rec["maquinas"]:
            with st.container(border=True):
                st.markdown(f"**{m['nome']}** — {brl(m['preco'])}  \n{m['tipo'].capitalize()} · {m['especificacoes']}")
                st.caption(f"Sobra do orçamento: {brl(orc - m['preco'])}")
    else:
        st.warning(rec["observacao"])
    with st.expander("🔍 Como cheguei a essa recomendação?", expanded=True):
        for linha in explicacao.como(base, r):
            st.markdown(linha)
    with st.expander("Rastro completo das regras disparadas"):
        st.dataframe(pd.DataFrame(explicacao.tabela_rastro(r)), use_container_width=True, hide_index=True)
    _historico(a, base)


def aba_base(base: BaseConhecimento) -> None:
    st.subheader("Base de conhecimento carregada")
    c = st.columns(4)
    c[0].metric("Regras", len(base.regras))
    c[1].metric("Causas", len(base.causas))
    c[2].metric("Fatos (contrato)", len(base.fatos))
    c[3].metric("Itens do catálogo", len(base.pecas) - 1 + len(base.maquinas))
    t1, t2, t3, t4 = st.tabs(["Regras", "Causas", "Fatos", "Catálogo"])
    with t1:
        col1, col2, col3 = st.columns(3)
        ramo = col1.selectbox("Ramo", ["todos", "problema", "compra"])
        tipo = col2.selectbox("Tipo", ["todos"] + sorted({r.tipo for r in base.regras}))
        busca = col3.text_input("Buscar no texto")
        linhas = [{"Regra": r.id, "Ramo": r.ramo, "Fase": r.fase, "Tipo": r.tipo, "Descrição": r.descricao,
                   "SE": " E ".join(f"{x['fato']} {x['op']} {x['valor']}" for x in r.se),
                   "ENTÃO": "; ".join(" ".join(str(v) for v in x.values()) for x in r.entao)}
                  for r in base.regras if (ramo == "todos" or r.ramo == ramo) and (tipo == "todos" or r.tipo == tipo)
                  and busca.lower() in r.descricao.lower()]
        st.caption(f"{len(linhas)} regra(s)")
        st.dataframe(pd.DataFrame(linhas), use_container_width=True, hide_index=True)
    with t2:
        st.dataframe(pd.DataFrame([{"Causa": c.nome, "Urgência": c.urgencia, "Limiar": c.limiar, "Suspeita a partir de": c.limiar_suspeita,
                                    "Serviço": base.servicos[c.servico]["nome"], "Produto": base.pecas[c.produto]["nome"],
                                    "Sintomas que apontam": c.sintomas_apontam, "Sintomas que descartam": c.sintomas_descartam}
                                   for c in base.causas]), use_container_width=True, hide_index=True)
    with t3:
        st.dataframe(pd.DataFrame([{"Chave": k, "Categoria": f.categoria, "Valores": ", ".join(f.valores) if f.e_enum else f.valores,
                                    "Pergunta": f.pergunta} for k, f in base.fatos.items()]), use_container_width=True, hide_index=True)
    with t4:
        st.dataframe(pd.DataFrame([{"Item": m["nome"], "Tipo": m["tipo"], "Preço": m["preco"], "Perfis": ", ".join(m["perfis"]),
                                    "Especificações": m["especificacoes"]} for m in base.maquinas]), use_container_width=True, hide_index=True)
        st.dataframe(pd.DataFrame([{"Chave": k, "Peça": p["nome"], "Preço": p["preco"]} for k, p in base.pecas.items() if k != "nenhum"]),
                     use_container_width=True, hide_index=True)


def aba_sobre() -> None:
    st.markdown("""
**Como funciona**

1. Você responde perguntas (ou descreve o caso com suas palavras).
2. O **motor de inferência** (encadeamento para frente) aplica as regras da base: cada resposta soma ou subtrai pontos de causas.
3. Uma causa é **confirmada** ao atingir o limiar, fica **suspeita** com metade dele e **fraca** abaixo disso.
4. Se mais de uma causa for confirmada, trata-se primeiro a mais urgente.
5. O módulo de **explicação** mostra *por que* cada pergunta foi feita e *como* a conclusão foi alcançada.

No ramo de compra, o uso e o orçamento definem um perfil de máquina, e o catálogo é filtrado por esse perfil.

Valores e preços do catálogo são exemplos. Este sistema orienta o atendimento; o diagnóstico final é do técnico.
""")


def executar() -> None:
    st.set_page_config(page_title="Assistente de Triagem e Compra", page_icon="🖥️", layout="wide")
    st.title("🖥️ Assistente de Triagem e Recomendação")
    st.caption("Sistema especialista para loja de informática")
    try:
        base = _base()
    except ErroBaseConhecimento as e:
        st.error("Não foi possível carregar a base de conhecimento.")
        st.code(str(e))
        st.stop()
    a = _atendimento()
    with st.sidebar:
        st.header("Atendimento")
        if st.button("🔄 Novo atendimento", use_container_width=True):
            _novo_atendimento()
            st.rerun()
        st.caption(f"Base: {len(base.regras)} regras · {len(base.causas)} causas")
    if "erro" in st.session_state:
        st.error(st.session_state.pop("erro"))
    tab_atend, tab_base, tab_sobre = st.tabs(["Atendimento", "Base de conhecimento", "Sobre"])
    with tab_atend:
        try:
            if a.objetivo is None:
                tela_inicio(base)
            elif a.objetivo == "problema":
                if st.session_state.get("mostrar_resultado") or a.finalizado:
                    tela_resultado_problema(a, base)
                else:
                    tela_pergunta(a, base)
            else:
                if a.finalizado:
                    tela_resultado_compra(a, base)
                else:
                    tela_pergunta(a, base)
        except ErroEntradaInvalida as e:
            st.error(str(e))
        except ErroSistema as e:
            st.error(f"Ocorreu um problema interno: {e}")
    with tab_base:
        aba_base(base)
    with tab_sobre:
        aba_sobre()
