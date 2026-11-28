"""Controlador do atendimento: guarda as respostas, escolhe a próxima pergunta e chama o motor.

Escolha da próxima pergunta (ramo "problema"): perguntas iniciais fixas (é notebook? o PC liga?) e depois a pergunta
aplicável de maior valor, isto é, a que mais pode pontuar causas ainda vivas, ponderando pela pontuação atual da causa.
O atendimento encerra quando há causa confirmada e nenhuma outra de urgência igual ou maior ainda pode se confirmar,
quando as perguntas acabam ou quando o limite de perguntas é atingido.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from ..conhecimento import BaseConhecimento, Causa, Fato
from ..excecoes import ErroEntradaInvalida
from ..nucleo import MotorInferencia, Resultado
from ..nucleo.explicacao import por_que as _por_que

PERGUNTAS_INICIAIS = ("e_notebook", "pc_liga")
MAX_PERGUNTAS = 15
ORDEM_COMPRA = ("uso_pretendido", "orcamento_maximo", "prefere_notebook")


@dataclass(frozen=True)
class Pergunta:
    fato: str
    texto: str
    opcoes: List[str]  # vazio = valor livre (número)


class Atendimento:
    def __init__(self, base: BaseConhecimento, motor: Optional[MotorInferencia] = None):
        self.base = base
        self.motor = motor or MotorInferencia(base)
        self.respostas: Dict[str, Any] = {}
        self.objetivo: Optional[str] = None

    # ------------------------------------------------------------ entrada
    def definir_objetivo(self, objetivo: str) -> None:
        self.respostas["objetivo_atendimento"] = self.base.validar_resposta("objetivo_atendimento", objetivo)
        self.objetivo = objetivo

    def responder(self, fato: str, valor: Any) -> None:
        if self.objetivo is None:
            raise ErroEntradaInvalida("Antes de responder, escolha se o atendimento é um problema ou uma compra.")
        self.respostas[fato] = self.base.validar_resposta(fato, valor)

    def responder_varios(self, respostas: Dict[str, str]) -> None:
        for fato, valor in respostas.items():
            self.responder(fato, valor)

    def desfazer(self) -> Optional[str]:
        """Remove a última resposta dada (exceto o objetivo). Retorna o fato removido."""
        chaves = [k for k in self.respostas if k != "objetivo_atendimento"]
        if not chaves:
            return None
        ultimo = chaves[-1]
        del self.respostas[ultimo]
        return ultimo

    # ------------------------------------------------------------ estado
    def resultado(self) -> Resultado:
        return self.motor.inferir(self.respostas)

    @property
    def total_respondidas(self) -> int:
        return len([k for k in self.respostas if k != "objetivo_atendimento"])

    def _condicao_ok(self, f: Fato) -> bool:
        return not f.condicao_ou or any(self.respostas.get(c) == v for c, v in f.condicao_ou)

    def _aplicaveis(self) -> List[Fato]:
        saida = []
        for chave, f in self.base.fatos.items():
            if chave in self.respostas:
                continue
            if f.categoria != "Entrada (Sintoma)" and chave != "e_notebook":
                continue
            if self._condicao_ok(f):
                saida.append(f)
        return saida

    def hipoteses(self) -> List[dict]:
        """Causas com pontuação positiva, da mais forte para a mais fraca."""
        if self.objetivo != "problema":
            return []
        r = self.resultado()
        itens = [{"causa": c, "pontos": r.pontuacoes[c.chave], "estado": r.estados[c.chave]}
                 for c in self.base.causas if r.pontuacoes[c.chave] > 0]
        return sorted(itens, key=lambda i: -i["pontos"])

    def _potenciais(self, r: Resultado, restantes: List[Fato]) -> Dict[str, float]:
        pot = dict(r.pontuacoes)
        for f in restantes:
            melhor: Dict[str, float] = {}
            for causa, _, peso in self.base.pesos_por_fato.get(f.chave, []):
                if peso > 0:
                    melhor[causa] = max(melhor.get(causa, 0), peso)
            for causa, peso in melhor.items():
                pot[causa] += peso
        return pot

    def _pode_encerrar(self, r: Resultado, restantes: List[Fato]) -> bool:
        """Encerra quando há causa confirmada e nenhuma outra de urgência igual ou maior está sequer suspeita."""
        confirmadas = [c for c in self.base.causas if r.estados[c.chave] == "confirmada"]
        if not confirmadas:
            return False
        topo = max(confirmadas, key=lambda c: (c.nivel_urgencia, r.pontuacoes[c.chave]))
        for c in self.base.causas:
            if c.chave != topo.chave and c.nivel_urgencia >= topo.nivel_urgencia and r.estados[c.chave] == "suspeita":
                return False
        return True

    # ------------------------------------------------------------ próxima pergunta
    def proxima_pergunta(self) -> Optional[Pergunta]:
        if self.objetivo is None:
            return None
        if self.objetivo == "compra":
            for chave in ORDEM_COMPRA:
                if chave not in self.respostas:
                    return self._pergunta(self.base.fatos[chave])
            return None
        for chave in PERGUNTAS_INICIAIS:
            if chave not in self.respostas:
                return self._pergunta(self.base.fatos[chave])
        if self.respostas.get("pc_liga") == "sim" and "video_aparece" not in self.respostas:
            return self._pergunta(self.base.fatos["video_aparece"])
        if self.area_atual() is None and "area_problema" not in self.respostas:
            return self._pergunta(self.base.fatos["area_problema"])
        if self.total_respondidas >= MAX_PERGUNTAS:
            return None
        restantes = self._aplicaveis()
        if not restantes:
            return None
        r = self.resultado()
        if self._pode_encerrar(r, restantes):
            return None
        pot = self._potenciais(r, restantes)
        vivas = {c.chave for c in self.base.causas if pot[c.chave] >= c.limiar}

        area = self.area_atual()
        foco = set(self.base.areas.get(area, {}).get("fatos", [])) if area else set()
        limiar = {c.chave: c.limiar for c in self.base.causas}

        def valor(f: Fato) -> float:
            v = sum((p / limiar[c]) * (1 + max(0, r.pontuacoes[c]) / limiar[c])
                    for c, _, p in self.base.pesos_por_fato.get(f.chave, []) if p > 0 and c in vivas)
            return v * (4 if f.chave in foco else 1)

        ordem = {k: i for i, k in enumerate(self.base.fatos)}
        melhor = max(restantes, key=lambda f: (valor(f), -ordem[f.chave]))
        if valor(melhor) == 0:
            return None
        return self._pergunta(melhor)

    def area_atual(self) -> Optional[str]:
        """Área do problema: dada pelo cliente ou deduzida das duas primeiras respostas."""
        if self.respostas.get("pc_liga") == "nao":
            return "energia"
        if self.respostas.get("video_aparece") == "nao":
            return "imagem"
        area = self.respostas.get("area_problema")
        return area if area in self.base.areas else None

    def rotulo_area(self, area: str) -> str:
        return self.base.areas[area]["rotulo"] if area in self.base.areas else "Não sei / outro"

    def _pergunta(self, f: Fato) -> Pergunta:
        opcoes = list(f.valores) if f.e_enum else []
        if f.chave == "area_problema" and self.respostas.get("e_notebook") != "sim":
            opcoes = [o for o in opcoes if o != "notebook_energia"]
        return Pergunta(f.chave, f.pergunta, opcoes)

    @property
    def finalizado(self) -> bool:
        return self.objetivo is not None and self.proxima_pergunta() is None

    def por_que(self, fato: str) -> str:
        r = self.resultado() if self.objetivo == "problema" else None
        return _por_que(self.base, fato, r.pontuacoes if r else {}, {k: v for k, v in self.respostas.items()})
