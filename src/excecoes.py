"""Exceções do sistema. A interface captura ErroSistema e mostra a mensagem em linguagem simples."""


class ErroSistema(Exception):
    """Base de todos os erros previstos do sistema."""


class ErroBaseConhecimento(ErroSistema):
    """Arquivo da base ausente, JSON inválido ou regra que referencia algo inexistente."""


class ErroEntradaInvalida(ErroSistema):
    """O usuário (ou o código chamador) informou um fato ou valor que o contrato não permite."""


class ErroOrcamentoInvalido(ErroEntradaInvalida):
    """Orçamento vazio, não numérico, zero, negativo ou absurdamente alto."""


class ErroMotor(ErroSistema):
    """Falha interna do motor de inferência (por exemplo, ciclo que não termina)."""
