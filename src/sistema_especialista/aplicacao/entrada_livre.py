"""Entrada livre opcional: lê o texto do cliente, acha palavras-chave e PROPÕE fatos.

O texto nunca decide nada sozinho: cada fato detectado é mostrado ao cliente para confirmar
(a interface exibe caixas de seleção). Sem palavra-chave reconhecida, o fluxo normal por botões segue.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import List, Optional

from ..conhecimento import BaseConhecimento

NEGADORES = {"nao", "nunca", "nem", "sem"}
PALAVRAS_COMPRA = ["quero comprar", "preciso comprar", "gostaria de comprar", "quero um notebook novo", "quero um computador novo",
                   "preciso de um notebook", "preciso de um computador novo", "indicar um notebook", "indicar um computador",
                   "qual notebook", "qual computador comprar", "orcamento para comprar", "quero trocar de computador"]
USO_PALAVRAS = {"jogos": ["jogar", "jogos", "gamer"], "trabalho": ["trabalho", "trabalhar", "home office", "escritorio"],
                "estudo": ["estudar", "faculdade", "estudo", "aulas"], "uso_basico": ["uso basico", "navegar", "assistir", "internet e e-mail"]}


@dataclass(frozen=True)
class Deteccao:
    fato: str
    valor: str
    trecho: str
    rotulo: str


def normalizar(texto: str) -> str:
    s = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"\s+", " ", s).strip()


def _negado(texto: str, inicio: int) -> bool:
    antes = texto[:inicio].split()[-2:]
    return any(p in NEGADORES for p in antes)


def detectar_objetivo(texto: str) -> Optional[str]:
    t = normalizar(texto)
    if any(re.search(r"\b" + re.escape(p) + r"\b", t) for p in PALAVRAS_COMPRA):
        return "compra"
    return None


def detectar_uso(texto: str) -> Optional[str]:
    t = normalizar(texto)
    for uso, palavras in USO_PALAVRAS.items():
        if any(re.search(r"\b" + re.escape(p) + r"\b", t) for p in palavras):
            return uso
    return None


def interpretar_texto(texto: str, base: BaseConhecimento, limite: int = 12) -> List[Deteccao]:
    """Retorna os fatos de sintoma detectados no texto (sem repetir o mesmo fato)."""
    t = normalizar(texto)
    if not t:
        return []
    achados = {}
    for fato, por_valor in base.palavras_chave.items():
        if fato not in base.fatos:
            continue
        for valor, palavras in por_valor.items():
            for p in palavras:
                m = re.search(r"\b" + re.escape(p) + r"\b", t)
                if not m:
                    continue
                if valor == "sim" and not p.startswith(("nao", "sem")) and _negado(t, m.start()):
                    continue  # "não tem cheiro de queimado" não pode virar cheiro_queimado = sim
                achados.setdefault(fato, Deteccao(fato, valor, p, base.rotulo(fato, valor)))
    return list(achados.values())[:limite]
