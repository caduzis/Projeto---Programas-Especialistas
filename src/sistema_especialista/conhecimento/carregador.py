"""Carrega e valida a base de conhecimento (arquivos JSON da pasta conhecimento/).

A base é só dado: fatos (contrato), causas, regras e catálogo. Nada daqui decide nada;
quem raciocina é o motor de inferência (pacote nucleo).
"""
from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ..excecoes import ErroBaseConhecimento, ErroEntradaInvalida, ErroOrcamentoInvalido

OPERADORES = {"==", "!=", ">", ">=", "<", "<=", "in"}
ACOES = {"somar", "definir", "decidir", "recomendar_maquinas", "orcamento_insuficiente"}
ARQUIVOS = ("fatos.json", "causas.json", "regras.json", "catalogo.json", "palavras_chave.json")
ORCAMENTO_MAXIMO_ACEITO = 1_000_000.0


@dataclass(frozen=True)
class Fato:
    chave: str
    categoria: str
    tipo: str
    pergunta: str
    valores: Any  # lista (enum) ou texto descritivo (número)
    condicao_ou: Tuple[Tuple[str, str], ...] = ()
    rotulos: Dict[str, str] = field(default_factory=dict)

    @property
    def e_enum(self) -> bool:
        return isinstance(self.valores, list)


@dataclass(frozen=True)
class Causa:
    chave: str
    nome: str
    limiar: float
    limiar_suspeita: float
    urgencia: str
    nivel_urgencia: int
    servico: str
    produto: str
    sintomas_apontam: str
    sintomas_descartam: str
    pontuacao_maxima: float


@dataclass(frozen=True)
class Regra:
    id: str
    ramo: str
    fase: int
    tipo: str
    se: Tuple[dict, ...]
    entao: Tuple[dict, ...]
    descricao: str


@dataclass
class BaseConhecimento:
    fatos: Dict[str, Fato]
    causas: List[Causa]
    regras: List[Regra]
    pecas: Dict[str, dict]
    maquinas: List[dict]
    servicos: Dict[str, dict]
    palavras_chave: Dict[str, Dict[str, List[str]]]
    fracao_suspeita: float
    areas: Dict[str, dict] = field(default_factory=dict)
    causa_por_chave: Dict[str, Causa] = field(default_factory=dict)
    pesos_por_fato: Dict[str, List[Tuple[str, str, float]]] = field(default_factory=dict)

    def __post_init__(self):
        self.causa_por_chave = {c.chave: c for c in self.causas}
        self.pesos_por_fato = {}
        for r in self.regras:
            if r.tipo == "evidencia":
                cond, acao = r.se[0], r.entao[0]
                self.pesos_por_fato.setdefault(cond["fato"], []).append(
                    (acao["chave"].split(".", 1)[1], cond["valor"], acao["valor"]))

    # ------------------------------------------------------------ consultas
    def rotulo(self, fato: str, valor: str) -> str:
        f = self.fatos.get(fato)
        if f and valor in f.rotulos:
            return f.rotulos[valor]
        return f"{fato} = {valor}"

    def nome_causa(self, chave: str) -> str:
        c = self.causa_por_chave.get(chave)
        return c.nome if c else chave

    def estimativa(self, causa_chave: str) -> dict:
        """Serviço + peça estimados para uma causa (valores de exemplo do catálogo)."""
        c = self.causa_por_chave[causa_chave]
        serv = self.servicos[c.servico]
        peca = self.pecas[c.produto]
        return {"servico": serv["nome"], "prazo": serv["prazo"], "mao_de_obra": serv["mao_de_obra"],
                "peca": peca["nome"], "preco_peca": peca["preco"], "total": serv["mao_de_obra"] + peca["preco"],
                "tem_peca": c.produto != "nenhum"}

    # ------------------------------------------------------------ validação de entrada
    def validar_resposta(self, fato: str, valor: Any) -> Any:
        """Valida (e normaliza) uma resposta contra o contrato dos fatos."""
        f = self.fatos.get(fato)
        if f is None:
            raise ErroEntradaInvalida(f"Fato desconhecido: '{fato}'.")
        if f.e_enum:
            if valor not in f.valores:
                raise ErroEntradaInvalida(f"Valor '{valor}' não é permitido para '{fato}'. Opções: {', '.join(f.valores)}.")
            return valor
        if fato == "orcamento_maximo":
            return interpretar_orcamento(valor)
        raise ErroEntradaInvalida(f"Não sei validar o fato '{fato}'.")


def interpretar_orcamento(texto: Any) -> float:
    """Converte 'R$ 3.500,00', '3500', '3.500', '3500,50' em número. Rejeita vazio, texto, zero e negativo."""
    if isinstance(texto, bool):
        raise ErroOrcamentoInvalido("Informe o orçamento em reais, por exemplo 3500.")
    if isinstance(texto, (int, float)):
        valor = float(texto)
    else:
        s = str(texto or "").strip().lower().replace("r$", "").replace(" ", "")
        if not s:
            raise ErroOrcamentoInvalido("Informe o orçamento em reais, por exemplo 3500.")
        if not re.fullmatch(r"-?[\d.,]+", s):
            raise ErroOrcamentoInvalido("O orçamento deve conter só números (exemplo: 3500 ou 3.500,00).")
        if "." in s and "," in s:
            s = s.replace(".", "").replace(",", ".")
        elif "," in s:
            s = s.replace(",", ".")
        elif re.fullmatch(r"-?\d{1,3}(\.\d{3})+", s):
            s = s.replace(".", "")
        try:
            valor = float(s)
        except ValueError:
            raise ErroOrcamentoInvalido("Não consegui entender esse valor. Use algo como 3500 ou 3.500,00.")
    if math.isnan(valor) or math.isinf(valor):
        raise ErroOrcamentoInvalido("O orçamento informado não é um número válido.")
    if valor <= 0:
        raise ErroOrcamentoInvalido("O orçamento precisa ser maior que zero.")
    if valor > ORCAMENTO_MAXIMO_ACEITO:
        raise ErroOrcamentoInvalido("Esse valor é muito alto para um atendimento no balcão. Confira se digitou certo.")
    return round(valor, 2)


# ---------------------------------------------------------------- carga e validação
def _ler(pasta: Path, nome: str) -> Any:
    caminho = pasta / nome
    if not caminho.exists():
        raise ErroBaseConhecimento(f"Arquivo da base de conhecimento não encontrado: {caminho}")
    try:
        return json.loads(caminho.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise ErroBaseConhecimento(f"JSON inválido em {nome} (linha {e.lineno}): {e.msg}") from e


def pasta_padrao() -> Path:
    return Path(__file__).resolve().parents[3] / "conhecimento"


def carregar_base(pasta: Optional[Path] = None) -> BaseConhecimento:
    pasta = Path(pasta) if pasta else pasta_padrao()
    try:
        dados_fatos = _ler(pasta, "fatos.json")
        dados_causas = _ler(pasta, "causas.json")
        dados_regras = _ler(pasta, "regras.json")
        catalogo = _ler(pasta, "catalogo.json")
        palavras = _ler(pasta, "palavras_chave.json")
        fatos = {
            k: Fato(k, v["categoria"], v["tipo"], v["pergunta"], v["valores"],
                    tuple((c["fato"], c["valor"]) for c in v.get("condicao_ou", [])), dict(v.get("rotulos", {})))
            for k, v in dados_fatos["fatos"].items()
        }
        causas = [Causa(**c) for c in dados_causas["causas"]]
        regras = [Regra(r["id"], r["ramo"], r["fase"], r["tipo"], tuple(r["se"]), tuple(r["entao"]), r["descricao"])
                  for r in dados_regras["regras"]]
        base = BaseConhecimento(fatos, causas, regras, catalogo["pecas"], catalogo["maquinas"], catalogo["servicos"],
                                palavras, float(dados_fatos["fracao_suspeita"]), dict(dados_fatos.get("areas", {})))
    except ErroBaseConhecimento:
        raise
    except (KeyError, TypeError, ValueError) as e:
        raise ErroBaseConhecimento(f"Base de conhecimento com estrutura inválida ({type(e).__name__}: {e}).") from e
    validar_base(base)
    return base


def validar_base(base: BaseConhecimento) -> None:
    """Confere se tudo que as regras citam existe. Falha cedo, com mensagem clara."""
    erros: List[str] = []
    chaves_causas = {c.chave for c in base.causas}
    internos = {"n_confirmadas", "n_suspeitas"} | {"pontos." + k for k in chaves_causas} | chaves_causas
    ids = set()
    for r in base.regras:
        if r.id in ids:
            erros.append(f"Regra duplicada: {r.id}")
        ids.add(r.id)
        for c in r.se:
            if c["op"] not in OPERADORES:
                erros.append(f"{r.id}: operador desconhecido '{c['op']}'")
            f = c["fato"]
            if f not in base.fatos and f not in internos:
                erros.append(f"{r.id}: fato '{f}' não existe no contrato")
            elif f in base.fatos and base.fatos[f].e_enum and c["op"] in ("==", "!=") and c["valor"] not in base.fatos[f].valores:
                erros.append(f"{r.id}: valor '{c['valor']}' não é permitido para '{f}'")
        for a in r.entao:
            if a["acao"] not in ACOES:
                erros.append(f"{r.id}: ação desconhecida '{a['acao']}'")
            if a["acao"] == "somar" and a["chave"] not in internos:
                erros.append(f"{r.id}: somar em chave inexistente '{a['chave']}'")
    for c in base.causas:
        if c.servico not in base.servicos:
            erros.append(f"Causa {c.chave}: serviço '{c.servico}' não está na aba Serviços")
        if c.produto not in base.pecas:
            erros.append(f"Causa {c.chave}: produto '{c.produto}' não está no catálogo")
        if c.limiar <= 0 or c.pontuacao_maxima < c.limiar:
            erros.append(f"Causa {c.chave}: limiar inalcançável ({c.pontuacao_maxima} < {c.limiar})")
        if c.chave not in base.fatos:
            erros.append(f"Causa {c.chave}: chave não existe no Contrato dos Fatos")
    for k, f in base.fatos.items():
        for fato_c, valor_c in f.condicao_ou:
            if fato_c not in base.fatos:
                erros.append(f"Fato {k}: condição depende de '{fato_c}', que não existe")
    for chave, perfis in ((m["id"], m["perfis"]) for m in base.maquinas):
        if not perfis:
            erros.append(f"Máquina {chave} sem perfis")
    for area, d in base.areas.items():
        for fato in d["fatos"]:
            if fato not in base.fatos:
                erros.append(f"Área {area}: fato '{fato}' não existe no contrato")
    if len(base.regras) < 20:
        erros.append("A base precisa ter pelo menos 20 regras")
    if erros:
        raise ErroBaseConhecimento("Base de conhecimento inconsistente:\n- " + "\n- ".join(erros[:15]))
