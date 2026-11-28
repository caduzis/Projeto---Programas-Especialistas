"""Motor de inferência com encadeamento para frente (forward chaining).

Ciclo reconhecer-agir:
  1. Conjunto de conflito = regras ainda não disparadas cujas condições são verdadeiras na memória.
  2. Resolução de conflito = dispara primeiro as regras da MENOR fase (1 evidência, 2 classificação,
     3 indicação, 4 decisão); dentro da fase, por ordem de id.
  3. Cada regra dispara no máximo uma vez. Repete até o conjunto de conflito ficar vazio.
O motor não conhece nenhum sintoma: tudo vem das regras da base de conhecimento.
"""
from __future__ import annotations

import operator
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from ..conhecimento import BaseConhecimento, Regra
from ..excecoes import ErroMotor
from .memoria import MemoriaTrabalho

OPS = {"==": operator.eq, "!=": operator.ne, ">": operator.gt, ">=": operator.ge, "<": operator.lt, "<=": operator.le,
       "in": lambda a, b: a in b}


@dataclass
class Disparo:
    regra_id: str
    fase: int
    tipo: str
    descricao: str
    condicoes: List[str]
    acoes: List[str]


@dataclass
class Decisao:
    tipo: str  # confirmada | suspeita | inconclusivo
    causa_principal: Optional[str] = None
    causas_secundarias: List[str] = field(default_factory=list)
    suspeitas: List[str] = field(default_factory=list)
    servico: Optional[str] = None
    produto: Optional[str] = None
    urgencia: Optional[str] = None


@dataclass
class Resultado:
    ramo: str
    memoria: Dict[str, Any]
    pontuacoes: Dict[str, float]
    estados: Dict[str, str]
    disparos: List[Disparo]
    decisao: Optional[Decisao] = None
    recomendacao: Optional[dict] = None


class MotorInferencia:
    def __init__(self, base: BaseConhecimento, max_ciclos: int = 20):
        self.base = base
        self.max_ciclos = max_ciclos

    # ------------------------------------------------------------ API
    def inferir(self, fatos: Dict[str, Any]) -> Resultado:
        base = self.base
        ramo = "compra" if fatos.get("objetivo_atendimento") == "compra" else "problema"
        mem = MemoriaTrabalho(fatos)
        if ramo == "problema":
            for c in base.causas:
                mem.definir("pontos." + c.chave, 0)
            mem.definir("n_confirmadas", 0)
            mem.definir("n_suspeitas", 0)
        regras = [r for r in base.regras if r.ramo == ramo]
        resultado = Resultado(ramo, {}, {}, {}, [])
        disparadas = set()
        for _ in range(self.max_ciclos):
            conflito = [r for r in regras if r.id not in disparadas and self._aplicavel(r, mem)]
            if not conflito:
                break
            fase = min(r.fase for r in conflito)
            for r in sorted((x for x in conflito if x.fase == fase), key=lambda x: x.id):
                if self._aplicavel(r, mem):  # reconfere: uma regra da mesma fase pode ter mudado a memória
                    condicoes = [self._descrever_condicao(c, mem) for c in r.se]
                    acoes = [self._executar(a, mem, resultado) for a in r.entao]
                    resultado.disparos.append(Disparo(r.id, r.fase, r.tipo, r.descricao, condicoes, acoes))
                disparadas.add(r.id)
        else:
            raise ErroMotor("O motor de inferência não terminou (possível ciclo nas regras).")
        resultado.memoria = mem.copia()
        resultado.pontuacoes = {c.chave: mem.obter("pontos." + c.chave, 0) for c in base.causas} if ramo == "problema" else {}
        resultado.estados = {c.chave: mem.obter(c.chave, "fraca") for c in base.causas} if ramo == "problema" else {}
        return resultado

    # ------------------------------------------------------------ condições
    def _aplicavel(self, regra: Regra, mem: MemoriaTrabalho) -> bool:
        for c in regra.se:
            if not mem.tem(c["fato"]):
                return False
            try:
                if not OPS[c["op"]](mem.obter(c["fato"]), c["valor"]):
                    return False
            except TypeError:
                return False
        return True

    def _descrever_condicao(self, c: dict, mem: MemoriaTrabalho) -> str:
        fato, valor = c["fato"], mem.obter(c["fato"])
        if fato.startswith("pontos."):
            return f"pontuação de {self.base.nome_causa(fato.split('.', 1)[1])} = {valor:g} {c['op']} {c['valor']:g}"
        if fato in self.base.causa_por_chave:
            return f"{self.base.nome_causa(fato)} está '{valor}'"
        if fato in ("n_confirmadas", "n_suspeitas"):
            return f"{'causas confirmadas' if fato == 'n_confirmadas' else 'causas suspeitas'} = {valor} {c['op']} {c['valor']}"
        if fato == "orcamento_maximo":
            return f"orçamento R$ {valor:,.2f} {c['op']} R$ {c['valor']:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        if fato in self.base.fatos and self.base.fatos[fato].e_enum and c["op"] == "==" and c["valor"] in ("sim", "nao"):
            return self.base.rotulo(fato, c["valor"])
        return f"{fato} {c['op']} {c['valor']}"

    # ------------------------------------------------------------ ações
    def _executar(self, acao: dict, mem: MemoriaTrabalho, res: Resultado) -> str:
        nome = acao["acao"]
        if nome == "somar":
            novo = mem.somar(acao["chave"], acao["valor"])
            return f"{acao['chave']} {acao['valor']:+g} → {novo:g}"
        if nome == "definir":
            mem.definir(acao["chave"], acao["valor"])
            return f"{acao['chave']} = {acao['valor']}"
        if nome == "decidir":
            res.decisao = self._decidir(acao["valor"], mem)
            return f"decisão = {acao['valor']}"
        if nome == "recomendar_maquinas":
            res.recomendacao = self._recomendar(mem)
            return f"recomendadas {len(res.recomendacao['maquinas'])} máquina(s)"
        if nome == "orcamento_insuficiente":
            res.recomendacao = self._orcamento_insuficiente(mem)
            return "orçamento abaixo do mínimo para o uso"
        raise ErroMotor(f"Ação desconhecida: {nome}")  # pragma: no cover (a base já é validada)

    def _decidir(self, tipo: str, mem: MemoriaTrabalho) -> Decisao:
        ordem = {c.chave: i for i, c in enumerate(self.base.causas)}
        pts = lambda c: mem.obter("pontos." + c.chave, 0)
        confirmadas = sorted((c for c in self.base.causas if mem.obter(c.chave) == "confirmada"),
                             key=lambda c: (-c.nivel_urgencia, -pts(c), ordem[c.chave]))
        suspeitas = sorted((c for c in self.base.causas if mem.obter(c.chave) == "suspeita"),
                           key=lambda c: (-c.nivel_urgencia, -pts(c), ordem[c.chave]))
        d = Decisao(tipo, suspeitas=[c.chave for c in suspeitas])
        if tipo == "confirmada" and confirmadas:
            p = confirmadas[0]
            d.causa_principal = p.chave
            d.causas_secundarias = [c.chave for c in confirmadas[1:]]
            d.servico = mem.obter("servico." + p.chave)
            d.produto = mem.obter("produto." + p.chave)
            d.urgencia = p.urgencia
        elif tipo == "suspeita" and suspeitas:
            d.urgencia = suspeitas[0].urgencia
        return d

    # ------------------------------------------------------------ compra
    def _perfil_base_do_uso(self, uso: str) -> Optional[str]:
        melhores = []
        for r in self.base.regras:
            if r.ramo == "compra" and r.se[0]["valor"] == uso:
                perfil = r.entao[0]["valor"]
                if perfil != "orcamento_insuficiente":
                    melhores.append((r.se[1]["valor"], perfil))
        return min(melhores)[1] if melhores else None

    def _recomendar(self, mem: MemoriaTrabalho) -> dict:
        perfil, orc = mem.obter("perfil_maquina"), mem.obter("orcamento_maximo")
        pref = mem.obter("prefere_notebook", "nao_sei")
        tipo = {"sim": "notebook", "nao": "desktop"}.get(pref)
        no_perfil = [m for m in self.base.maquinas if perfil in m["perfis"] and m["estoque"] and m["preco"] <= orc]
        dentro = [m for m in no_perfil if tipo is None or m["tipo"] == tipo]
        obs, alternativa = "", False
        if not dentro and no_perfil:
            dentro, alternativa = no_perfil, True
            obs = f"Não há {'notebook' if tipo == 'notebook' else 'computador de mesa'} desse perfil dentro do orçamento; mostrando a outra opção."
        dentro.sort(key=lambda m: -m["preco"])  # mais máquina que o orçamento permite
        if not dentro:
            acima = sorted((m for m in self.base.maquinas if perfil in m["perfis"] and m["estoque"]), key=lambda m: m["preco"])
            obs = "Nenhuma máquina desse perfil cabe no orçamento."
            if acima:
                obs += f" A mais barata custa R$ {acima[0]['preco']:,.2f}.".replace(",", "X").replace(".", ",").replace("X", ".")
            return {"perfil": perfil, "maquinas": [], "observacao": obs, "alternativa_tipo": False, "mais_barata": acima[0] if acima else None}
        return {"perfil": perfil, "maquinas": dentro[:3], "observacao": obs, "alternativa_tipo": alternativa, "mais_barata": None}

    def _orcamento_insuficiente(self, mem: MemoriaTrabalho) -> dict:
        perfil_uso = self._perfil_base_do_uso(mem.obter("uso_pretendido"))
        candidatas = sorted((m for m in self.base.maquinas if perfil_uso in m["perfis"] and m["estoque"]), key=lambda m: m["preco"])
        mais_barata = candidatas[0] if candidatas else None
        obs = "O orçamento está abaixo do mínimo para esse uso."
        if mais_barata:
            obs += f" A opção mais barata do catálogo custa R$ {mais_barata['preco']:,.2f}.".replace(",", "X").replace(".", ",").replace("X", ".")
        return {"perfil": "orcamento_insuficiente", "maquinas": [], "observacao": obs, "alternativa_tipo": False, "mais_barata": mais_barata}
