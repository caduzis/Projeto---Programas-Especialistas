"""Módulo de explicação: responde "por quê?" (por que perguntar isto) e "como?" (como chegou à conclusão)."""
from __future__ import annotations

from typing import Dict, List, Optional

from ..conhecimento import BaseConhecimento
from .motor import Resultado


def _brl(v: float) -> str:
    return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def evidencias_da_causa(base: BaseConhecimento, resultado: Resultado, causa_chave: str) -> List[dict]:
    """Regras de evidência que dispararam para uma causa, com o peso de cada uma."""
    saida = []
    for d in resultado.disparos:
        if d.tipo != "evidencia":
            continue
        regra = next(r for r in base.regras if r.id == d.regra_id)
        acao = regra.entao[0]
        if acao["chave"] == "pontos." + causa_chave:
            saida.append({"regra": d.regra_id, "evidencia": base.rotulo(regra.se[0]["fato"], regra.se[0]["valor"]), "peso": acao["valor"]})
    return sorted(saida, key=lambda e: -e["peso"])


def como(base: BaseConhecimento, resultado: Resultado) -> List[str]:
    """Explicação "como": linhas em Markdown contando o raciocínio que levou à conclusão."""
    if resultado.ramo == "compra":
        return _como_compra(base, resultado)
    d = resultado.decisao
    if d is None:
        return ["Ainda não há conclusão."]
    linhas: List[str] = []
    if d.tipo == "confirmada":
        for chave in [d.causa_principal] + d.causas_secundarias:
            c = base.causa_por_chave[chave]
            papel = "Causa principal" if chave == d.causa_principal else "Também confirmada"
            linhas.append(f"**{papel}: {c.nome}** — pontuação {resultado.pontuacoes[chave]:g} (limiar de confirmação {c.limiar:g}).")
            for e in evidencias_da_causa(base, resultado, chave):
                linhas.append(f"- {e['evidencia']}: **{e['peso']:+g}** (regra {e['regra']})")
        p = base.causa_por_chave[d.causa_principal]
        linhas.append(f"**Serviço e produto:** como '{p.nome}' foi confirmada, a base indica o serviço "
                      f"'{base.servicos[p.servico]['nome']}' e o produto '{base.pecas[p.produto]['nome']}'.")
        if d.causas_secundarias:
            linhas.append(f"**Por que '{p.nome}' vem primeiro:** quando mais de uma causa é confirmada, trata-se a de maior urgência "
                          f"({p.urgencia}); em empate, a de maior pontuação.")
    elif d.tipo == "suspeita":
        linhas.append("Nenhuma causa atingiu o limiar de confirmação, mas há suspeitas que merecem teste em bancada:")
        for chave in d.suspeitas:
            c = base.causa_por_chave[chave]
            linhas.append(f"**{c.nome}** — {resultado.pontuacoes[chave]:g} pontos (confirma com {c.limiar:g}).")
            for e in evidencias_da_causa(base, resultado, chave):
                linhas.append(f"- {e['evidencia']}: **{e['peso']:+g}** (regra {e['regra']})")
    else:
        linhas.append("Nenhuma causa atingiu pontuação suficiente nem ficou suspeita. Com as respostas dadas, o sistema não consegue "
                      "indicar a causa: o equipamento deve ser avaliado por um técnico.")
    descartes = [(c, e) for c in base.causas for e in evidencias_da_causa(base, resultado, c.chave) if e["peso"] < 0]
    if descartes:
        linhas.append("**Causas afastadas por evidência contrária:** " + "; ".join(
            f"{c.nome} ({e['evidencia']}: {e['peso']:+g})" for c, e in descartes[:6]))
    return linhas


def _como_compra(base: BaseConhecimento, resultado: Resultado) -> List[str]:
    linhas = []
    for dsp in resultado.disparos:
        if dsp.tipo == "perfil":
            linhas.append(f"**Perfil:** {dsp.descricao} (regra {dsp.regra_id}). Condições verificadas: " + "; ".join(dsp.condicoes) + ".")
        elif dsp.tipo == "recomendacao":
            linhas.append(f"**Recomendação:** {dsp.descricao} (regra {dsp.regra_id}).")
    rec = resultado.recomendacao
    if rec and rec["maquinas"]:
        linhas.append("As máquinas foram ordenadas da mais cara para a mais barata dentro do orçamento, para entregar o máximo de configuração possível.")
    return linhas


def por_que(base: BaseConhecimento, fato: str, pontuacoes: Dict[str, float], respostas: Dict[str, str]) -> str:
    """Explicação "por quê": justifica uma pergunta antes de o cliente respondê-la."""
    f = base.fatos[fato]
    partes: List[str] = []
    ativos = [(c, v) for c, v in f.condicao_ou if respostas.get(c) == v]
    if ativos:
        c, v = ativos[0]
        partes.append(f"Só pergunto isto porque você respondeu que **{base.rotulo(c, v)}**.")
    pesos = [(base.nome_causa(c), v, p) for c, v, p in base.pesos_por_fato.get(fato, []) if p > 0]
    if pesos:
        pesos.sort(key=lambda x: -x[2])
        itens = ", ".join(f"{n} (+{p:g})" for n, _, p in pesos[:5])
        valor = pesos[0][1]
        partes.append(f"Se a resposta for **{'sim' if valor == 'sim' else 'não'}**, a resposta soma pontos a: {itens}.")
    negativos = [(base.nome_causa(c), p) for c, v, p in base.pesos_por_fato.get(fato, []) if p < 0]
    if negativos:
        partes.append("Também ajuda a afastar: " + ", ".join(f"{n} ({p:+g})" for n, p in negativos[:4]) + ".")
    lideres = sorted(((p, c) for c, p in pontuacoes.items() if p > 0), reverse=True)[:3]
    if lideres:
        partes.append("Hipóteses mais fortes até agora: " + ", ".join(f"{base.nome_causa(c)} ({p:g})" for p, c in lideres) + ".")
    return " ".join(partes) or "Esta pergunta ajuda a separar as causas possíveis."


def tabela_rastro(resultado: Resultado) -> List[dict]:
    """Rastro completo das regras disparadas, pronto para exibir em tabela."""
    return [{"Ordem": i + 1, "Fase": d.fase, "Regra": d.regra_id, "Tipo": d.tipo, "Descrição": d.descricao,
             "Condições verificadas": " e ".join(d.condicoes), "Efeito": "; ".join(d.acoes)} for i, d in enumerate(resultado.disparos)]
