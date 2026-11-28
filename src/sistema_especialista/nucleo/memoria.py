"""Memória de trabalho: o conjunto de fatos conhecidos durante uma inferência."""
from __future__ import annotations

from typing import Any, Dict


class MemoriaTrabalho:
    def __init__(self, fatos_iniciais: Dict[str, Any] | None = None):
        self._fatos: Dict[str, Any] = dict(fatos_iniciais or {})

    def tem(self, chave: str) -> bool:
        return chave in self._fatos

    def obter(self, chave: str, padrao: Any = None) -> Any:
        return self._fatos.get(chave, padrao)

    def definir(self, chave: str, valor: Any) -> None:
        self._fatos[chave] = valor

    def somar(self, chave: str, valor: float) -> float:
        self._fatos[chave] = self._fatos.get(chave, 0) + valor
        return self._fatos[chave]

    def copia(self) -> Dict[str, Any]:
        return dict(self._fatos)
