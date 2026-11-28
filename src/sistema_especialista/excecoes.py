"""Exceções do sistema especialista."""
from __future__ import annotations


class ErroSistema(Exception):
    """Classe base de todos os erros previstos do sistema."""


class ErroBaseConhecimento(ErroSistema):
    """A base de conhecimento está ausente, malformada ou inconsistente."""


class ErroEntradaInvalida(ErroSistema):
    """O dado informado pelo usuário não é aceito pela base de conhecimento."""


class ErroOrcamentoInvalido(ErroEntradaInvalida):
    """O orçamento informado não é um valor utilizável."""


class ErroMotor(ErroSistema):
    """Falha durante a execução do motor de inferência."""
